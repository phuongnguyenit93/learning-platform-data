# Comparing Primitive Components with NaN, +0.0, and -0.0

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records became a permanent feature in Java 16. A record automatically gets `equals(Object)` and `hashCode()` based on its record components. For primitive-type components, the comparison rule depends on the primitive type. Most primitive types behave predictably; `float` and `double` in particular have two special cases that often cause confusion: `NaN` and the two signed zeros.

Point to remember: a record's default `equals` compares `float` components according to `Float.compare` semantics and `double` components according to `Double.compare` semantics. Therefore, the result is not completely identical to the primitive `==` operator.

## 1. Primitive Component Comparison Rules

A record does not compare primitive components by calling `Objects.equals` because primitives are not reference types. Semantically, the comparison corresponds to the wrapper class's `compare` method:

| Component type | Corresponding comparison | When is it considered equal? |
| --- | --- | --- |
| `boolean` | `Boolean.compare(a, b)` | Both `true` or both `false`. |
| `byte` | `Byte.compare(a, b)` | Same byte value. |
| `short` | `Short.compare(a, b)` | Same short value. |
| `char` | `Character.compare(a, b)` | Same UTF-16 character code. |
| `int` | `Integer.compare(a, b)` | Same int value. |
| `long` | `Long.compare(a, b)` | Same long value. |
| `float` | `Float.compare(a, b)` | Same value under Float rules, including special rules for NaN and signed zero. |
| `double` | `Double.compare(a, b)` | Same value under Double rules, including special rules for NaN and signed zero. |

The table describes **semantic results equivalent** to `compare(a, b) == 0`; it does not mean the compiler is required to emit exact calls to these wrapper methods.

Integral, character, and boolean primitives generally behave as expected:

```java
record Coordinates(int x, int y) {}
record SwitchState(boolean enabled) {}

System.out.println(new Coordinates(3, 5).equals(new Coordinates(3, 5))); // true
System.out.println(new Coordinates(3, 5).equals(new Coordinates(3, 6))); // false
System.out.println(new SwitchState(true).equals(new SwitchState(true))); // true
```

Notable differences center on `float` and `double`. To understand them properly, one must distinguish `Float.compare`/`Double.compare` semantics from arithmetic comparison via `==`.

## 2. `NaN`: Primitive `==` Returns False, Records Can Still Be Equal

`NaN` (Not a Number) is a special IEEE 754 floating-point value. Operations that do not produce a valid real number, such as `0.0 / 0.0`, can produce `NaN`.

Under Java's arithmetic comparison:

```java
double value = Double.NaN;

System.out.println(value == value); // false
System.out.println(value != value); // true
System.out.println(value < 1.0);     // false
System.out.println(value > 1.0);     // false
```

This differs from `Double`'s equality rule. `Double.compare` considers two `NaN` values equal; `Float.compare` does the same. Therefore, a record holding `NaN` can equal another record also holding `NaN`:

```java
record Measurement(double value) {}

Measurement first = new Measurement(Double.NaN);
Measurement second = new Measurement(Double.NaN);

System.out.println(first.value() == second.value()); // false
System.out.println(first.equals(second));            // true
```

This is not a bug in records. The `equals(Object)` method must be reflexive: an object must equal itself. If `==` were used directly on a `NaN` component, even comparing a record with itself would violate the `equals` contract. The `Float.compare` and `Double.compare` rules resolve this.

### Different Representations of NaN

IEEE 754 allows multiple bit patterns representing `NaN`. Java provides `floatToRawIntBits` and `doubleToRawLongBits` to inspect raw bit patterns; `floatToIntBits` and `doubleToLongBits` normalize NaN bit patterns to a canonical representation.

`Float.compare` and `Double.compare` treat NaNs as equal, even when their raw bit patterns differ:

```java
record DoubleValue(double value) {}

double canonicalNaN = Double.NaN;
double anotherNaN = Double.longBitsToDouble(0x7ff8_0000_0000_0001L);

System.out.println(Double.isNaN(canonicalNaN)); // true
System.out.println(Double.isNaN(anotherNaN));   // true

System.out.println(
    Double.doubleToRawLongBits(canonicalNaN)
        == Double.doubleToRawLongBits(anotherNaN)
); // false: raw bit patterns differ

System.out.println(
    new DoubleValue(canonicalNaN).equals(new DoubleValue(anotherNaN))
); // true: NaNs are considered equal
```

The same rule applies to `float` with `Float.intBitsToFloat` and `Float.floatToRawIntBits`. In business code, `Double.isNaN(value)` or `Float.isNaN(value)` is usually sufficient to detect NaN; only inspect raw bit patterns when working with low-level numeric data, binary formats, or algorithms that need to preserve NaN payloads.

## 3. Signed Zero: +0.0 and -0.0 Are Not Equal in Records

IEEE 754 has two zero representations for both `float` and `double`:

- `+0.0`: positive zero.
- `-0.0`: negative zero.

The `==` operator treats them as equal:

```java
System.out.println(+0.0 == -0.0); // true
```

However, `Double.compare` distinguishes the sign of zero. `Float.compare` does as well. Thus, two records with components `+0.0` and `-0.0` respectively are **not equal**:

```java
record Temperature(double celsius) {}

Temperature positiveZero = new Temperature(+0.0);
Temperature negativeZero = new Temperature(-0.0);

System.out.println(positiveZero.celsius() == negativeZero.celsius()); // true
System.out.println(positiveZero.equals(negativeZero));                // false
System.out.println(Double.compare(+0.0, -0.0));                       // 1
System.out.println(Double.compare(-0.0, +0.0));                       // -1
```

This distinction has practical significance. The two zero values can produce different results in operations:

```java
System.out.println(1.0 / +0.0); // Infinity
System.out.println(1.0 / -0.0); // -Infinity
```

Because the sign of zero can affect subsequent operations, keeping the two values as distinct states in `equals` makes sense. If your domain treats both zeros as the same value, normalize the sign before storing it in the record.

### Detecting the Sign of Zero

Division or bit inspection can be used to distinguish them:

```java
double positiveZero = +0.0;
double negativeZero = -0.0;

System.out.println(Double.doubleToRawLongBits(positiveZero)); // 0
System.out.println(Double.doubleToRawLongBits(negativeZero)); // Long.MIN_VALUE

System.out.println(1.0 / positiveZero); // Infinity
System.out.println(1.0 / negativeZero); // -Infinity
```

For `float`, use `Float.floatToRawIntBits`. Do not use `value == 0.0` to determine the sign, because that expression returns `true` for both `+0.0` and `-0.0`.

## 4. Quick Comparison Table Between `==` and Record `equals`

For a `double` component, the key cases produce the following results:

| Left value | Right value | Primitive `==` | `Double.compare(a, b) == 0` | Default record equal? |
| --- | --- | --- | --- | --- |
| `2.5` | `2.5` | `true` | `true` | `true` |
| `2.5` | `3.5` | `false` | `false` | `false` |
| `Double.NaN` | `Double.NaN` | `false` | `true` | `true` |
| NaN bit pattern A | NaN bit pattern B | `false` | `true` | `true` |
| `+0.0` | `-0.0` | `true` | `false` | `false` |
| `Double.POSITIVE_INFINITY` | `Double.POSITIVE_INFINITY` | `true` | `true` | `true` |
| `Double.NEGATIVE_INFINITY` | `Double.POSITIVE_INFINITY` | `false` | `false` | `false` |

`Float.compare` has analogous rules for `float` components. For primitive-type components other than `float` and `double`, equality comparison has no NaN or signed-zero edge cases.

## 5. Consequences for `hashCode` and Collections

`equals` and `hashCode` must be consistent: if two records are equal, their hash codes must be equal. `Float` and `Double` also design `equals`/`hashCode` around the same handling of NaN and signed zero:

- NaNs are considered equal and share the same hash code of the corresponding wrapper.
- `+0.0` and `-0.0` are not equal, and `Double.hashCode`/`Float.hashCode` distinguish the two forms of zero.

A record automatically generates `hashCode` consistent with its `equals` contract. Do not rely on a specific hash value or component-combining formula: the specification does not fix the record hashing algorithm. Matching hash codes also do not imply two records are equal.

The following example shows `HashSet` keeping the two forms of zero separate while retaining only one representative element for equal NaNs:

```java
import java.util.HashSet;
import java.util.Set;

record Reading(double value) {}

Set<Reading> readings = new HashSet<>();
readings.add(new Reading(Double.NaN));
readings.add(new Reading(Double.NaN));
readings.add(new Reading(+0.0));
readings.add(new Reading(-0.0));

System.out.println(readings.size()); // 3
```

The result is three elements: one NaN record, one positive-zero record, and one negative-zero record. `HashSet` uses `hashCode` to locate candidate buckets, then uses `equals` to determine duplicates; thus equality should never be inferred solely from matching hash codes.

## 6. Normalization If the Domain Treats Both Zeros as One

Not every application needs to distinguish `+0.0` and `-0.0`. For example, a statistics system that only cares about displayed temperature values may want both forms of zero to be equivalent.

You can normalize directly in the compact constructor:

```java
record NormalizedMeasurement(double value) {
    NormalizedMeasurement {
        if (value == 0.0) {
            value = 0.0; // Reassigns positive zero for both +0.0 and -0.0
        }
    }
}

System.out.println(
    new NormalizedMeasurement(+0.0)
        .equals(new NormalizedMeasurement(-0.0))
); // true
```

The condition `value == 0.0` is true for both forms of zero. The assignment `value = 0.0` stores a uniform positive zero. `NaN` is unaffected by this condition because any equality comparison between NaN and zero returns `false`.

If you want to reject NaN or infinity instead of storing them, you can validate using current standard APIs:

```java
record FiniteMeasurement(double value) {
    FiniteMeasurement {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException("value must be finite");
        }
        if (value == 0.0) {
            value = 0.0;
        }
    }
}
```

`Double.isFinite` has existed since Java 8 and remains supported in modern Java. This condition rejects both NaN and both infinities; zero normalization further ensures only one zero representation remains.

The normalization policy must follow domain requirements. Do not arbitrarily strip NaN, infinity, or the sign of zero in scientific, financial, measurement, or numerical-computing systems where these states carry meaning.

## 7. Complete Example Runnable from Java 16

The program below gathers the key cases into a single example. Save as `RecordPrimitiveEquality.java`, compile with `javac RecordPrimitiveEquality.java`, and run with `java RecordPrimitiveEquality`.

```java
import java.util.HashSet;
import java.util.Set;

public class RecordPrimitiveEquality {
    record FloatValue(float value) {}
    record DoubleValue(double value) {}
    record Count(int value) {}

    public static void main(String[] args) {
        // NaN: primitive == false, record equals true.
        DoubleValue nan1 = new DoubleValue(Double.NaN);
        DoubleValue nan2 = new DoubleValue(
            Double.longBitsToDouble(0x7ff8_0000_0000_0001L)
        );
        System.out.println(Double.NaN == Double.NaN); // false
        System.out.println(nan1.equals(nan2));         // true

        // Signed zero: primitive == true, record equals false.
        DoubleValue plusZero = new DoubleValue(+0.0);
        DoubleValue minusZero = new DoubleValue(-0.0);
        System.out.println(+0.0 == -0.0);                // true
        System.out.println(plusZero.equals(minusZero)); // false

        // Float shares the same special rules.
        FloatValue floatNaN1 = new FloatValue(Float.NaN);
        FloatValue floatNaN2 = new FloatValue(
            Float.intBitsToFloat(0x7fc0_0001)
        );
        FloatValue floatPlusZero = new FloatValue(+0.0f);
        FloatValue floatMinusZero = new FloatValue(-0.0f);
        System.out.println(floatNaN1.equals(floatNaN2));       // true
        System.out.println(floatPlusZero.equals(floatMinusZero)); // false

        // Integral primitives still compare by ordinary value.
        System.out.println(new Count(10).equals(new Count(10))); // true

        Set<DoubleValue> values = new HashSet<>();
        values.add(nan1);
        values.add(nan2);
        values.add(plusZero);
        values.add(minusZero);
        System.out.println(values.size()); // 3
    }
}
```

These behaviors are specified and stable since Java 16, not preview features or experimental APIs.

## 8. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| `new Measurement(Double.NaN).equals(new Measurement(Double.NaN))` is `false` because NaN does not equal itself. | **False** | `Double.compare` treats two NaNs as equal. |
| Two records holding `+0.0` and `-0.0` are equal by default because `+0.0 == -0.0`. | **False** | `Double.compare` distinguishes signed zeros. |
| Two NaNs with different raw bit patterns always produce two unequal records. | **False** | NaNs are considered equal under the wrapper's compare rules. |
| Records holding `int` are equal if their int values are equal. | **True** | Integral types have no special cases like NaN. |
| `HashSet` always merges two records that share the same hash code. | **False** | The collection also checks `equals`; hash collisions can still hold distinct elements. |
| You can use `value == 0.0` to tell positive zero apart from negative zero. | **False** | Both compare equal to zero; a different check is needed. |

## 9. Checklist When Designing Records Holding Floating-Point Numbers

1. Determine whether NaN is a valid data state or should be rejected.
2. Determine whether the business logic needs to distinguish `+0.0` and `-0.0`.
3. Use `Double.isNaN`/`Float.isNaN` to test for NaN; use `Double.isFinite`/`Float.isFinite` if only finite numbers are accepted.
4. If zero normalization is desired, perform it in the constructor so every instance stores the same form.
5. Use the record's `equals` as the value equality rule; do not replace it with `==` comparisons in verification code.
6. When a record serves as a `Map` key or `Set` element, keep its components stable after object creation.

**Key Takeaway:** For `float` and `double` components, a record's default `equals` follows `Float.compare`/`Double.compare` semantics: NaNs are considered equal, whereas `+0.0` and `-0.0` are considered different. This is an important distinction from the primitive `==` operator and continues to apply in modern Java.

## Official Documentation

- [Java SE 25 API — `java.lang.Record`, `equals` and `hashCode` contracts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html).
- [Java SE 25 API — `java.lang.Double.compare` and `doubleToLongBits`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html).
- [Java SE 25 API — `java.lang.Float.compare` and `floatToIntBits`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Float.html).
- [Java Language Specification, §8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
