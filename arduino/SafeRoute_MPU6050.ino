/*
  SafeRoute AI - Arduino Uno + MPU6050 demo transmitter
  Wiring (I2C): MPU6050 VCC->5V (or 3.3V per breakout), GND->GND,
                 SDA->A4, SCL->A5.
  Install library: Adafruit MPU6050 and Adafruit Unified Sensor.
  Serial output: one JSON object per line at 9600 baud.
  Educational prototype only. Do not use as a real crash detector.
*/
#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
Adafruit_MPU6050 mpu;
const float G_TO_MS2 = 9.80665;
float lastMag = 0;
unsigned long lastPrint = 0;

void setup() {
  Serial.begin(9600);
  Wire.begin();
  if (!mpu.begin()) {
    Serial.println("{\"error\":\"MPU6050 not found\"}");
    while (1) delay(100);
  }
  mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
  mpu.setGyroRange(MPU6050_RANGE_500_DEG);
  mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);
  delay(500);
}

void loop() {
  sensors_event_t a, g, temp;
  mpu.getEvent(&a, &g, &temp);
  float ax = a.acceleration.x / G_TO_MS2;
  float ay = a.acceleration.y / G_TO_MS2;
  float az = a.acceleration.z / G_TO_MS2;
  float magnitude = sqrt(ax*ax + ay*ay + az*az);
  float tilt = atan2(sqrt(ax*ax + ay*ay), abs(az)) * 180.0 / PI;
  float gyro = sqrt(g.gyro.x*g.gyro.x + g.gyro.y*g.gyro.y + g.gyro.z*g.gyro.z) * 180.0 / PI;
  // Simple demo features, not calibrated crash thresholds.
  float dynamicAccel = abs(magnitude - 1.0);
  float vibration = constrain(dynamicAccel * 4.0, 0.0, 10.0);
  int suddenStop = (dynamicAccel > 2.5 || gyro > 120.0) ? 1 : 0;
  if (millis() - lastPrint >= 500) {
    Serial.print("{\"acceleration\":"); Serial.print(dynamicAccel, 2);
    Serial.print(",\"vibration\":"); Serial.print(vibration, 2);
    Serial.print(",\"tilt\":"); Serial.print(tilt, 1);
    Serial.print(",\"sudden_stop\":"); Serial.print(suddenStop);
    Serial.print(",\"gyro\":"); Serial.print(gyro, 1);
    Serial.println("}");
    lastPrint = millis();
  }
  delay(20);
}
