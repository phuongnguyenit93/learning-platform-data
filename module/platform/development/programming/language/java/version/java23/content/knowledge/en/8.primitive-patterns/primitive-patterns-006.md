# Primitive patterns in record patterns: idioms applicable today

> Updated per OpenJDK status as of 29-11-2026. Record Patterns have been a stable feature since Java 21. OpenJDK has decided to stop development of the primitive type pattern extension and remove it from JDK 28; the draft sixth preview has been withdrawn. For new code, use `var` to extract primitive components in the record's declared type, then check or convert the value using standard Java expressions.

A record pattern checks whether an object belongs to a record type and simultaneously extracts the record's components into pattern variables. When a record component has a primitive type such as `int`, `long`, `float`, or `double`, you can still extract that value using `var` in a stable record pattern. This should be distinguished from the *primitive type patterns* extension that allowed specifying a different primitive type to test whether the component could be safely converted.

The two syntaxes look nearly identical but have different statuses:

| Syntax | Meaning | Current status |
| --- | --- | --- |
| `Reading(var value)` | Extracts the component and lets the compiler infer the component's declared type | Stable since Java 21 with Record Patterns |
| `Reading(double value)` when the component is already `double` | Extracts the component using a type matching its declared type | Explicit primitive type syntax belongs to the preview extension; should not be used in new code |
| `Reading(float value)` when the component is `double` | Attempts to match a `double` component against a `float` primitive type pattern, requiring a safe conversion | Part of the Primitive Types in Patterns preview; withdrawn from the roadmap and removed from JDK 28 |

## 1. Record patterns and primitive-typed components

Record Patterns were finalized in Java 21 under JEP 440. A record pattern consists of a record type name and a list of component patterns matching the order of component declarations. When the pattern matches, Java invokes the corresponding accessors to retrieve the values and proceeds to check each component.

```java
record SensorReading(double temperature, int batteryPercent) {}

class SensorMonitor {
    static void inspect(Object candidate) {
        if (candidate instanceof SensorReading(var temperature, var batteryPercent)) {
            // temperature has type double
            // batteryPercent has type int
            if (temperature > 80.0 && batteryPercent < 10) {
                System.out.println("Warning: device overheating and low battery");
            }
        }
    }
}
```

In the example, `var` does not turn the component into `Object` and does not box the value into a wrapper. The compiler infers `temperature` as `double` and `batteryPercent` as `int`, matching the record's declaration. You can therefore use primitive arithmetic and comparison operators directly.

This is the stable way to deconstruct records with primitive components. It works with `instanceof`, `switch` statements, and `switch` expressions when combined with Record Patterns.

## 2. Using var to infer component types

`var` inside a record pattern's component list means the pattern variable's type is inferred from the corresponding component type. Each position remains bound to the corresponding record component:

```java
record Measurement(long sequence, float voltage, boolean valid) {}

class MeasurementPrinter {
    static void printMeasurement(Object value) {
        if (value instanceof Measurement(var sequence, var voltage, var valid)) {
            // sequence: long
            // voltage: float
            // valid: boolean
            System.out.printf("#%d: %.2f V (valid=%s)%n", sequence, voltage, valid);
        }
    }
}
```

There is no need to repeat primitive types at each position. This style also keeps code less coupled to type details if a component changes from `int` to `long`: the pattern variable's type is re-inferred from the updated record declaration, while expressions using the variable remain type-checked at compile time.

If you prefer to spell out the types explicitly, you can use accessors after matching the record type:

```java
record Measurement(long sequence, float voltage, boolean valid) {}

class MeasurementAccessor {
    static void print(Object value) {
        if (value instanceof Measurement measurement) {
            long sequence = measurement.sequence();
            float voltage = measurement.voltage();
            boolean valid = measurement.valid();
            System.out.println(sequence + ": " + voltage + ", valid=" + valid);
        }
    }
}
```

A record pattern is more concise when multiple components are needed or when expanding into nested patterns. A regular type pattern is suitable when you only need to keep the whole object and call a couple of accessors.

## 3. Combining record patterns with business conditions

If you need to filter on primitive values, use `when` in a `switch` pattern or an `if` expression after extracting the component. This is the stable way to express business conditions without needing primitive type patterns.

```java
record Temperature(double celsius, int sensorId) {}

class TemperatureClassifier {
    static String classify(Object value) {
        return switch (value) {
            case null -> "No data";
            case Temperature(var celsius, var sensorId) when celsius >= 80.0 ->
                "Sensor " + sensorId + ": overheating";
            case Temperature(var celsius, var sensorId) when celsius < 0.0 ->
                "Sensor " + sensorId + ": below freezing";
            case Temperature(var celsius, var sensorId) ->
                "Sensor " + sensorId + ": " + celsius + " °C";
            default -> "Unsupported data type";
        };
    }
}
```

`when` evaluates the value after the record pattern has matched. The variable `celsius` still has type `double`, and `sensorId` has type `int`. Branches are ordered from specific to general so each case gets the intended behavior.

Record patterns can be nested. Each sub-record is further deconstructed using its own record pattern:

```java
record Coordinate(double latitude, double longitude) {}
record Device(String id, Coordinate position, int batteryPercent) {}

class DeviceLocator {
    static void locate(Object value) {
        if (value instanceof Device(
                var id,
                Coordinate(var latitude, var longitude),
                var batteryPercent)) {
            System.out.printf(
                    "%s at (%f, %f), battery %d%%%n",
                    id, latitude, longitude, batteryPercent);
        }
    }
}
```

`latitude` and `longitude` are inferred as `double`; `batteryPercent` is `int`. The pattern structure directly mirrors the data structure and avoids chains of nested accessor calls.

## 4. Distinguishing stable var patterns from preview primitive type patterns

The Primitive Types in Patterns extension previously allowed a primitive type pattern in a component slot to check whether the component value could convert safely to the stated primitive type. The following historical example has a `double` record component, while the pattern attempts to match against `float`:

```java
// Historical example: works only with the Primitive Types in Patterns preview
record Cup(double volume) {}

class LegacyPrimitivePatternExample {
    static void inspectWithPrimitivePatterns(Object value) {
        if (value instanceof Cup(float volume)) {
            System.out.println("Can be represented exactly as float: " + volume);
        }
    }
}
```

In that preview, `Cup(float volume)` did not simply cast every `double` value to `float`. The pattern matched only when the conversion was safe under the preview's rules; for instance, values that could not convert without losing information did not match. This differed from casting `(float) value`, which may round or overflow.

Do not use this syntax in new code. Primitive type patterns existed only in preview from JDK 23 to JDK 27, and OpenJDK decided to halt development in November 2026. Draft JEP 8393282 for a sixth preview was withdrawn; OpenJDK announced the feature will be removed from JDK 28 and will no longer be usable in that release, even when `--enable-preview` is enabled. Record Patterns and `var` component patterns remain stable features.

## 5. Replacing conversion checks with explicit logic

If a program needs to know whether a `double` component can be represented exactly as `float`, extract the component with `var`, then write an explicit check according to business requirements:

```java
record Cup(double volume) {}

class CupInspector {
    static void inspectCup(Object value) {
        if (value instanceof Cup(var volume)) {
            float asFloat = (float) volume;

            boolean exactlyRepresentable = Double.isFinite(volume)
                    && Double.compare((double) asFloat, volume) == 0;

            if (exactlyRepresentable) {
                System.out.println("Exact float value: " + asFloat);
            } else {
                System.out.println("Cannot be represented exactly as float: " + volume);
            }
        }
    }
}
```

The check above converts to `float`, converts the result back to `double`, and compares it to the original value. `Double.isFinite` excludes `NaN` and infinities; `Double.compare` also distinguishes `-0.0` from `+0.0`. If the requirement is only range bounding rather than preserving every bit exactly, check the corresponding business bounds before casting.

Do not cast and then assume the result is always valid. For numeric conversions, decide explicitly how the program handles rounding, range overflow, `NaN`, and infinities.

## 6. Null and component order

A `null` value does not match a top-level record pattern. If the input object can be `null`, handle this case separately, for example with `case null` in `switch` or checking `value != null` before `instanceof`.

Components are matched strictly by their declaration order in the record, not by pattern variable names:

```java
record Range(int minimum, int maximum) {}

class RangeQuery {
    static boolean contains(Object value, int candidate) {
        return value instanceof Range(var minimum, var maximum)
                && candidate >= minimum
                && candidate <= maximum;
    }
}
```

In the example, the first position is `minimum` and the second position is `maximum`. Because both components are `int`, the compiler infers both pattern variables to have type `int`. A record pattern does not automatically verify the invariant `minimum <= maximum`; if that is a required condition, enforce it in the record's constructor or check it explicitly in the consuming logic.

## 7. Status across Java releases

| Release | Record Patterns | Primitive Types in Patterns |
| --- | --- | --- |
| Java 21 | Stable under JEP 440 | No primitive type pattern extension yet |
| Java 23 | Stable | 1st preview, JEP 455 |
| Java 24 | Stable | 2nd preview, JEP 488 |
| Java 25 | Stable | 3rd preview, JEP 507 |
| Java 26 | Stable | 4th preview, JEP 530 |
| Java 27 | Stable | 5th preview, JEP 532 |
| Java 28 | Stable | OpenJDK decided to remove the extension; draft 6th preview (JEP 8393282) withdrawn, feature will not be in JDK 28 |

In JDK 27, primitive type patterns remain in preview and testing them requires enabling preview for both compilation and execution. However, OpenJDK announced it is stopping development and removing the feature from JDK 28. The stated reason is that the definition of exact numeric conversion needs to be examined alongside Project Valhalla's direction for new numeric types; locking down current rules could be premature. Therefore, do not start new projects or design new APIs based on this preview syntax. When upgrading JDKs, code relying on primitive type patterns should migrate to record patterns using `var` and explicit checks/conversions.

For modern code, Record Patterns and `var` component patterns can be used without enabling preview on JDK 21 and later. Check the project's `--release` setting to ensure the syntax is supported by the target JDK.

## References

- [JEP 440 — Record Patterns (Java 21, stable feature)](https://openjdk.org/jeps/440)
- [Oracle Java 27 — Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html)
- [JEP 455 — Primitive Types in Patterns, instanceof, and switch (Java 23, 1st preview)](https://openjdk.org/jeps/455)
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Java 27, 5th preview)](https://openjdk.org/jeps/532)
- [OpenJDK Inside Java — Withdrawing the Primitive Patterns Preview Feature, 11-11-2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [Amber spec-experts announcement — withdrawing sixth preview and reasons related to numeric types direction](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/)
