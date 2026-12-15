# Choosing clamp Overloads for Integer and Floating-Point Types

Java 21 adds `Math.clamp()` to clamp a value into the closed interval `[min, max]`. If `value` is less than `min`, the method returns `min`; if it is greater than `max`, the method returns `max`; if it lies within the interval, the method returns the original value.

An important point when using it is that `Math.clamp()` has four overloads with different parameter types and return types. In particular, Java does not have an `(int, int, int)` overload: three `int` arguments are handled by the `(long, int, int)` overload, and the result has type `int`. For floating-point numbers, `float` and `double` have specific rules for `NaN` and signed zero.

## 1. The Four Overloads of Math.clamp in Java 21

The signatures provided in `java.lang.Math` are:

```java
int    clamp(long value, int min, int max)
long   clamp(long value, long min, long max)
float  clamp(float value, float min, float max)
double clamp(double value, double min, double max)
```

All four overloads have been available since Java 21. The following table helps choose the method by data type:

| Overload | Return type | Common purpose |
|---|---|---|
| `clamp(long, int, int)` | `int` | Clamps a `long` value within an `int` range; useful for saturating type conversion |
| `clamp(long, long, long)` | `long` | Clamps a 64-bit integer value within a `long` range |
| `clamp(float, float, float)` | `float` | Keeps the computation and result at `float` precision |
| `clamp(double, double, double)` | `double` | Keeps the computation and result at `double` precision |

There is no `clamp(int, int, int)` method, `clamp(int, long, long)` method, or overload accepting an arbitrary mix of `float` and `double`. Java selects an overload based on the static types of the expressions at compile time, taking valid widening primitive conversions into account.

## 2. Choosing Overloads for Integers

### Three int arguments

When all three arguments are `int`, Java selects `clamp(long, int, int)`. The first argument is widened from `int` to `long`; the two bounds remain `int`; the returned result is `int`:

```java
int score = Math.clamp(125, 0, 100);
System.out.println(score); // 100

int temperature = Math.clamp(-8, 0, 50);
System.out.println(temperature); // 0
```

You can assign directly to an `int` variable because the return type of the selected overload is `int`. No cast is needed on the result.

### Using long with two int bounds for saturating conversion

The `clamp(long value, int min, int max)` overload is designed so that the `long` input value can exceed the `int` range, while the result always stays within the two `int` bounds:

```java
long importedValue = 5_000_000_000L;
int safeValue = Math.clamp(importedValue, 0, Integer.MAX_VALUE);

System.out.println(safeValue); // 2147483647
```

If `value` is less than `min`, the result is `min`; if it is greater than `max`, the result is `max`; if it lies within the range, the value is guaranteed to be representable as an `int`. This is a *saturating conversion*, unlike a regular `int` cast which can overflow and change sign.

```java
long value = 3_000_000_000L;

int wrapped = (int) value;
int saturated = Math.clamp(value, Integer.MIN_VALUE, Integer.MAX_VALUE);

System.out.println(wrapped);   // May be negative due to overflow during casting
System.out.println(saturated); // 2147483647
```

### Keeping a long result

When both bounds are `long`, Java selects the `clamp(long, long, long)` overload and returns `long`:

```java
long fileSize = 8_000_000_000L;
long maxAllowed = 10_000_000_000L;

long acceptedSize = Math.clamp(fileSize, 0L, maxAllowed);
System.out.println(acceptedSize); // 8000000000
```

The `L` suffix makes the `long` type of the literal explicit. If you need to preserve values larger than the `int` range, use `long` bounds to select the right overload and avoid narrowing the result back to `int`.

### Integer overload selection table

| Call expression | Selected overload | Result type |
|---|---|---|
| `Math.clamp(10, 0, 100)` | `clamp(long, int, int)` | `int` |
| `Math.clamp(longValue, 0, 100)` | `clamp(long, int, int)` | `int` |
| `Math.clamp(longValue, 0L, 100L)` | `clamp(long, long, long)` | `long` |
| `Math.clamp(intValue, 0L, 100L)` | `clamp(long, long, long)` | `long` |

Rule of thumb: if the bounds are `int`, the first overload can return `int` even when the input value is `long`. If you want a `long` result, pass `long` bounds.

## 3. Choosing Overloads for float and double

When all three arguments have type `float`, Java selects the `clamp(float, float, float)` overload and returns `float`:

```java
float opacity = Math.clamp(1.25f, 0.0f, 1.0f);
System.out.println(opacity); // 1.0
```

When the value or one of the bounds has type `double`, the `clamp(double, double, double)` overload is typically selected because `float` and integer arguments can be widened to `double`:

```java
double zoom = Math.clamp(1.25, 0.5, 2.0);
System.out.println(zoom); // 1.25

double mixed = Math.clamp(1.25f, 0.0, 1.0);
// The bounds are double, so the result is double.
```

Literal suffixes affect overload resolution:

| Literal | Type |
|---|---|
| `1.0f` | `float` |
| `1.0` | `double` |
| `1` | `int` |
| `1L` | `long` |

Some common mixed-type cases:

| Argument types `(value, min, max)` | Selected overload | Note |
|---|---|---|
| `(float, int, int)` | `clamp(float, float, float)` | Both integer bounds are widened to `float` |
| `(double, float, float)` | `clamp(double, double, double)` | `float` bounds are widened to `double` |
| `(long, float, float)` | `clamp(float, float, float)` | `long` is converted to `float`, which can lose precision |
| `(long, double, double)` | `clamp(double, double, double)` | `long` is converted to `double`; integers larger than double's exact representation range may be rounded |

If you want to keep computations in `float`, consistently use `float` values and bounds, usually with the `f` suffix. If you want to preserve `double` precision, use `double` for variables and bounds. Avoid unintentional type mixing because Java may pick an overload returning a wider type and change the result type.

In particular, `long` can be widened to `float`, but this conversion can lose precision because `float` cannot represent every large integer accurately. For example, `16_777_217L` cannot be represented accurately as a `float`:

```java
long measurement = 16_777_217L;

float rounded = Math.clamp(measurement, 0.0f, 20_000_000.0f);
// Float overload is selected; measurement is converted to float.
System.out.println(rounded); // 1.6777216E7

long exactInteger = Math.clamp(measurement, 0L, 20_000_000L);
// Long overload is selected; the exact integer value is preserved.
System.out.println(exactInteger); // 16777217
```

If the data has integer semantics, use integer bounds. Do not use `float` bounds just to take advantage of an overload if doing so loses precision on a `long` value.

## 4. General Rules and Bound Validity Conditions

For integer overloads, `min` and `max` define a closed interval. If `min > max`, the method throws `IllegalArgumentException`:

```java
int result = Math.clamp(50, 100, 0); // IllegalArgumentException
```

For `float` and `double` overloads, the bounds must also be valid:

- `min` or `max` is `NaN`: throws `IllegalArgumentException`.
- `min > max`: throws `IllegalArgumentException`.
- `min` is `+0.0` and `max` is `-0.0`: throws `IllegalArgumentException`.
- If `value` is `NaN` and both bounds are valid: the result is `NaN`.

The last point is crucial: `NaN` in the clamped value position differs from `NaN` in a bound position. `Math.clamp(Double.NaN, 0.0, 1.0)` returns `NaN`; `Math.clamp(0.5, Double.NaN, 1.0)` throws `IllegalArgumentException`.

## 5. NaN, Infinity, and Signed Zero

Special IEEE 754 values must be clearly understood when clamping floating-point numbers.

### NaN

If `value` is `NaN`, the method returns `NaN` when the bounds are valid. It does not automatically turn `NaN` into `min` or `max`:

```java
double result = Math.clamp(Double.NaN, 0.0, 1.0);
System.out.println(Double.isNaN(result)); // true
```

If business rules require replacing `NaN` with a default value, check separately before calling `clamp`:

```java
double input = readSensorValue();
double normalized = Double.isNaN(input)
        ? 0.0
        : Math.clamp(input, 0.0, 100.0);
```

### Infinity

With valid bounds, infinity values are brought to the nearest bound:

```java
double high = Math.clamp(Double.POSITIVE_INFINITY, 0.0, 10.0);
double low = Math.clamp(Double.NEGATIVE_INFINITY, 0.0, 10.0);

System.out.println(high); // 10.0
System.out.println(low);  // 0.0
```

If the bounds themselves are infinite and validly ordered, they can also be used. For example, the interval `[-Infinity, +Infinity]` does not restrict ordinary floating-point values.

### Negative zero and positive zero

Unlike ordinary arithmetic comparison operators, `Math.clamp` considers `-0.0` to be less than `+0.0`. Therefore:

```java
double result = Math.clamp(-0.0, +0.0, 1.0);
System.out.println(result); // 0.0
```

Here the result is positive zero because `-0.0` falls below the lower bound `+0.0`. The bound pair `min = +0.0`, `max = -0.0` is treated as an invalid interval and causes `IllegalArgumentException`, even though the regular `>` operator does not distinguish these two zero values.

If the sign of zero matters in a calculation, check with `Double.doubleToRawLongBits()` or `Float.floatToRawIntBits()` instead of merely printing the value to the console; standard display output may not reflect the sign of zero.

## 6. Practical Applications

### Clamping percentage or opacity

```java
static float normalizeOpacity(float requested) {
    return Math.clamp(requested, 0.0f, 1.0f);
}
```

The opacity value is clamped to the range 0 to 1 and keeps the `float` type for compatibility with graphics APIs that accept float.

### Clamping result counts

```java
static int pageSize(int requested) {
    return Math.clamp(requested, 1, 100);
}
```

This example uses the `int`-returning overload, matching page size parameters that are typically declared as `int`.

### Converting values imported from external systems

```java
static int toBoundedInt(long externalId) {
    return Math.clamp(externalId, 0, Integer.MAX_VALUE);
}
```

When integrating with a component that only accepts `int`, the `(long, int, int)` overload lets you bring a `long` value into the `int` range by saturation rather than letting a cast overflow.

## 7. Do Not Confuse clamp with Input Data Validation

`Math.clamp` guarantees that the result lies within the interval when the input and bounds satisfy the contract. It does not replace business data validation.

For example, if a valid exam score must be in `[0, 100]`, clamp will turn `150` into `100`. But if `150` represents erroneous data that must be reported, clamp could hide that bug. Clearly decide between two policies:

- **Normalize/saturate:** out-of-range data is brought to the nearest bound.
- **Validate/reject:** out-of-range data is rejected or reported as an error.

Do not use clamp to silently fix values that the business contract requires to be valid up front.

In addition, clamp does not prevent overflow that occurs before the call is made. For example:

```java
long next = Math.clamp(balance + delta, 0L, maximumBalance);
```

If `balance + delta` overflows `long`, `Math.clamp` only receives the already overflowed value and cannot recover the original mathematical value. When you need to detect overflow, use `Math.addExact(balance, delta)` or an overflow-checking algorithm before clamping.

## 8. Comparison with Using Math.min and Math.max

Before Java 21, a common expression used to clamp a value was:

```java
int result = Math.max(min, Math.min(max, value));
```

For integer values and already validated bounds, this expression can produce a similar clamping result. However, `Math.clamp` directly expresses intent, provides a saturating `long`-to-`int` conversion overload, and checks `min <= max` via an exception.

For floating-point numbers, you should not treat `Math.max(min, Math.min(max, value))` as a fully equivalent replacement for `Math.clamp`: the contract for handling `NaN` bounds, the ordering of the two zeros, and invalid bound intervals must be considered separately. When you need the exact semantics of the Java 21 API, use `Math.clamp`.

## 9. Test Table of Key Cases

| Call | Result or behavior |
|---|---|
| `Math.clamp(5, 0, 10)` | `5`, return type `int` |
| `Math.clamp(-5, 0, 10)` | `0` |
| `Math.clamp(15, 0, 10)` | `10` |
| `Math.clamp(5_000_000_000L, 0, 100)` | `100`, return type `int` |
| `Math.clamp(5_000_000_000L, 0L, 10_000_000_000L)` | `5_000_000_000L`, return type `long` |
| `Math.clamp(1.5f, 0.0f, 1.0f)` | `1.0f` |
| `Math.clamp(1.5, 0.0, 2.0)` | `1.5` |
| `Math.clamp(Double.NaN, 0.0, 1.0)` | `NaN` |
| `Math.clamp(Double.POSITIVE_INFINITY, 0.0, 1.0)` | `1.0` |
| `Math.clamp(0.5, Double.NaN, 1.0)` | `IllegalArgumentException` |
| `Math.clamp(5, 10, 0)` | `IllegalArgumentException` |

## 10. Checklist for Choosing an Overload

- [ ] Determine the static types of `value`, `min`, and `max` before calling.
- [ ] With three `int` arguments, remember Java selects `clamp(long, int, int)` and returns `int`.
- [ ] Use `int` bounds when you need a saturating conversion from `long` to `int`.
- [ ] Use all three `long` arguments when you need to preserve a `long` result.
- [ ] Consistently use the `f` suffix if you need the `float` overload.
- [ ] Consistently use `double` if you need a `double` result.
- [ ] Check `min <= max`; for floating-point numbers, also exclude `NaN` in both bounds and the invalid `+0.0`/`-0.0` pair.
- [ ] Clearly decide how to handle `value` being `NaN` before using it in business logic.
- [ ] Do not use clamp to mask bad data if business rules require rejection.
- [ ] Check for overflow in expressions computing `value` before calling clamp.

## References

- [Math — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html): the four `clamp` overloads, return types, saturating conversion, NaN rules, signed zero, and exceptions on invalid bounds.
- [StrictMath — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StrictMath.html): corresponding clamp methods and specified semantics.
- [Java Language Specification, Java SE 21 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.12): overload resolution rules and type conversions at method invocation.
