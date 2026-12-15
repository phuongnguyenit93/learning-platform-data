# Math.nextAfter and Adjacent Representable Values

## 1. Concept: Floating-Point Numbers in a Program Do Not Form a Continuous Line

Mathematically, between any two distinct real numbers there is always another real number. However, a finite type like `float` or `double` can represent only a finite set of values.

Therefore, given a specific machine value, you can ask:

> What is the closest representable number on the larger or smaller side?

`Math.nextAfter` answers this question by selecting the adjacent value in the specified direction.

Simple model:

```text
... → previous value → start → next value → ...

nextAfter(start, smaller direction) → previous value
nextAfter(start, larger direction)  → next value
```

This is **one step on the data type's number set**, not adding a fixed decimal amount, not rounding to a number of decimal places, and not jumping straight to the target value.

Both `nextAfter` overloads have existed since Java 6 and are still used in modern Java. This lesson uses JDK 17+ examples and checks against the current contract.

## 2. Two Overloads: The Type of `start` Determines the Result Set

```java
public static double nextAfter(double start, double direction)
public static float nextAfter(float start, double direction)
```

An easily overlooked detail is that the second overload accepts a `float` for `start`, while `direction` is still `double`.

| Call | Return type | Which value set is searched for the neighbor? |
| --- | --- | --- |
| `Math.nextAfter(1.0, 2.0)` | `double` | The set of `double` values |
| `Math.nextAfter(1.0f, 2.0)` | `float` | The set of `float` values |

A `float` result typically has a larger adjacent step than a `double` result around the same value because the two formats have different precisions.

Avoid accidentally changing the type of `start`:

```java
float x = 1.0f;

float a = Math.nextAfter(x, Double.POSITIVE_INFINITY);
double b = Math.nextAfter((double) x, Double.POSITIVE_INFINITY);
```

This is an illustrative snippet, not a standalone program. `a` is the next `float`; `b` is the next `double` after the `double` converted from `x`. They are not the same number.

## 3. `direction` Chooses the Side, Not the Step Length

For ordinary finite values other than NaN:

- If `direction` is greater than `start`, select the adjacent number in the larger direction.
- If `direction` is less than `start`, select the adjacent number in the smaller direction.
- If the two arguments compare equal, return `direction`; for the `float` overload, return the corresponding `float` value.

Examples:

```java
Math.nextAfter(1.0, 2.0)
Math.nextAfter(1.0, 100.0)
```

Both calls return the same result because both 2 and 100 lie on the side greater than 1. It does not return 2 or 100 just because those numbers were passed as the second parameter.

Infinity is commonly used to state the direction clearly:

```java
double higher = Math.nextAfter(x, Double.POSITIVE_INFINITY);
double lower = Math.nextAfter(x, Double.NEGATIVE_INFINITY);
```

By contrast, using:

```java
Math.nextAfter(x, 0.0)
```

moves **toward 0**, not always downward in numeric value. When `x` is positive, the result is smaller; when `x` is negative, the result is larger, aside from special cases governed by the contract.

Direction is determined by the relation between the two values, not solely by the sign of `direction`.

## 4. Why Not Use a Fixed Epsilon?

One common attempt to produce a "slightly larger" value is:

```java
double y = x + 1.0e-12;
```

However, this amount does not adapt to the magnitude of `x`:

- In one range, it may jump across many representable values.
- In a range with large `x`, it may be too small to change the result after rounding.
- In another range, it does not accurately represent the problem's tolerance requirement.

Example in the verification program:

```text
1.0e20 + 1.0e-12 > 1.0e20 → false
```

The addition is not arbitrarily ignored. The exact sum is too close to `x` relative to the spacing of representable numbers in that range, so it rounds back to the same value.

`nextAfter` answers the question of the **adjacent machine value**, whereas epsilon is used in a tolerance rule designed for a specific problem. The two tools do not replace each other for all purposes.

## 5. Adjacent Spacing Is Not Uniform

Around `1.0` in `double`:

```text
Value immediately below: 1 - 2^-53
Midpoint:                1
Value immediately above: 1 + 2^-52
```

The gap above is twice as large as the gap below. This is a boundary between regions with different exponents in the binary format.

Therefore, do not write a general rule claiming:

```text
nextAfter(x, any direction) always equals x ± the same fixed amount
```

The spacing between normalized numbers changes by magnitude region; in the subnormal region, the spacing structure has different characteristics.

### Relation to `ulp`

`Math.ulp(x)` describes the size of one unit in the least significant place according to the API contract. It is useful for understanding resolution around a value.

However, at a boundary such as `1.0`:

```text
Math.ulp(1.0) = 2^-52
Distance from 1.0 to the value immediately below = 2^-53
```

Therefore, `x - Math.ulp(x)` is not always the adjacent number below `x`. If the goal is the exact directional neighbor, use the appropriate `nextAfter`/`nextUp`/`nextDown` API.

There is no need to manipulate bits manually or re-derive exponent rules to perform work already specified by the API.

## 6. Special Cases You Must Know

### 6.1. Both Arguments Equal

`Math.nextAfter(1.0, 1.0)` returns `1.0`. There is no rule forcing a step when already at the exact `direction` value.

The case of the two signed zeros makes this rule especially important.

### 6.2. `+0.0` and `-0.0`

Java has two zeros with opposite signs. They compare equal under the `==` operator, yet have distinct representations and some distinct computational effects.

Therefore:

| `double` call | Result |
| --- | --- |
| `nextAfter(+0.0, -0.0)` | `-0.0` |
| `nextAfter(-0.0, +0.0)` | `+0.0` |
| `nextAfter(0.0, 1.0)` | `Double.MIN_VALUE` |
| `nextAfter(0.0, -1.0)` | `-Double.MIN_VALUE` |

The first two rows return `direction` because the arguments compare equal. The next two rows step away from zero in the chosen direction.

A check using only `result == 0.0` will not verify the sign of zero. You can inspect the bit pattern or use hex representation as in the program below.

### 6.3. `MIN_VALUE` Is Not the Smallest Negative Number

`Double.MIN_VALUE` is the smallest nonzero positive `double`; it lies in the subnormal region. The same applies to `Float.MIN_VALUE`.

When stepping from this value toward smaller magnitude:

```text
nextAfter(+Double.MIN_VALUE, 0.0) → +0.0
nextAfter(-Double.MIN_VALUE, 0.0) → -0.0
```

The sign of zero follows `start` in this case.

Do not confuse `MIN_VALUE` with `MIN_NORMAL`, which is the smallest positive normal number. The `double` set still contains positive subnormal numbers smaller than `MIN_NORMAL` before reaching `0`.

### 6.4. Infinity and Finite Limits

| Situation | Result |
| --- | --- |
| From `+MAX_VALUE` toward larger values | `+Infinity` |
| From `-MAX_VALUE` toward smaller values | `-Infinity` |
| From `+Infinity` toward a finite value | `+MAX_VALUE` |
| From `-Infinity` toward a finite value | `-MAX_VALUE` |
| From `+Infinity` toward `+Infinity` | `+Infinity` |
| From `-Infinity` toward `-Infinity` | `-Infinity` |

These results are returned as special floating-point values, not as an `ArithmeticException` for "stepping past the limit".

### 6.5. NaN

If either argument is NaN, the result is NaN.

Check using:

```java
Double.isNaN(result)
```

Do not check using `result == Double.NaN`, because NaN is not equal to itself under the arithmetic `==` operator.

Do not treat NaN as a point located before or after numbers in `nextAfter`'s direction rules.

## 7. A Subtlety of the `float` Overload: It Can Step Past `direction`

Consider:

```java
float start = 1.0f;
double direction = 1.0 + 0x1.0p-40;
float result = Math.nextAfter(start, direction);
```

`direction` is a `double` greater than 1 but very close to 1. When `direction` is cast to `float`, it rounds to `1.0f`.

However, the overload does not require casting `direction` to `float` before determining direction. It still recognizes that `direction` is greater than `start` and returns the next `float` above.

Because there is no `float` between `start` and `direction`, the result can be **greater than `direction`**.

Hence, the claim "each step moves toward `direction` and never goes past `direction`" is not generally true for the `float` overload taking a `double` direction.

What the API guarantees is selecting the neighbor of **`start` in the `float` set** on the side of `direction`. It does not guarantee that every `double` `direction` is a target `float` can hit exactly.

If `direction` was computed by an expression that already rounded to `start` beforehand, the API does not know the "mathematical intent" prior to rounding; it only sees the two argument values actually passed in.

## 8. Runnable Example with Hex Representation

File `NextAfterDemo.java`:

```java
public final class NextAfterDemo {
    private static void show(String label, double value) {
        System.out.println(label + "=" + Double.toHexString(value));
    }

    public static void main(String[] args) {
        double up = Math.nextAfter(1.0, Double.POSITIVE_INFINITY);
        double down = Math.nextAfter(1.0, Double.NEGATIVE_INFINITY);
        show("one", 1.0);
        show("up", up);
        show("down", down);
        show("gapUp", up - 1.0);
        show("gapDown", 1.0 - down);
        System.out.println("gapRatio=" + ((up - 1.0) / (1.0 - down)));
        System.out.println("sameDirection="
                + (Math.nextAfter(1.0, 2.0) == Math.nextAfter(1.0, 100.0)));
        System.out.println("fixedEpsilonMoves="
                + (1.0e20 + 1.0e-12 > 1.0e20));

        float floatUp = Math.nextAfter(1.0f, Double.POSITIVE_INFINITY);
        double doubleUp = Math.nextAfter(1.0, Double.POSITIVE_INFINITY);
        System.out.println("floatUp=" + Float.toHexString(floatUp));
        System.out.println("doubleUp=" + Double.toHexString(doubleUp));
        double closeDirection = 1.0 + 0x1.0p-40;
        System.out.println("castDirectionEqualsStart="
                + ((float) closeDirection == 1.0f));
        System.out.println("floatStillMoves="
                + (Math.nextAfter(1.0f, closeDirection) > 1.0f));

        show("zeroTowardPositive", Math.nextAfter(0.0, 1.0));
        show("zeroTowardNegative", Math.nextAfter(0.0, -1.0));
        show("positiveZeroToNegativeZero", Math.nextAfter(+0.0, -0.0));
        show("negativeZeroToPositiveZero", Math.nextAfter(-0.0, +0.0));
        show("positiveMinToZero", Math.nextAfter(Double.MIN_VALUE, 0.0));
        show("negativeMinToZero", Math.nextAfter(-Double.MIN_VALUE, 0.0));
        show("maxToInfinity",
                Math.nextAfter(Double.MAX_VALUE, Double.POSITIVE_INFINITY));
        show("infinityToZero",
                Math.nextAfter(Double.POSITIVE_INFINITY, 0.0));
        System.out.println("nanStart="
                + Double.isNaN(Math.nextAfter(Double.NaN, 0.0)));
        System.out.println("nanDirection="
                + Double.isNaN(Math.nextAfter(1.0, Double.NaN)));

        double limit = 0.3;
        double below = Math.nextAfter(limit, Double.NEGATIVE_INFINITY);
        double above = Math.nextAfter(limit, Double.POSITIVE_INFINITY);
        System.out.println("boundary="
                + (below <= limit) + "," + (limit <= limit)
                + "," + (above <= limit));
    }
}
```

Compile and run with JDK 17+:

```powershell
javac --release 17 -d out NextAfterDemo.java
java -cp out NextAfterDemo
```

Run only after compilation succeeds.

Stdout:

```text
one=0x1.0p0
up=0x1.0000000000001p0
down=0x1.fffffffffffffp-1
gapUp=0x1.0p-52
gapDown=0x1.0p-53
gapRatio=2.0
sameDirection=true
fixedEpsilonMoves=false
floatUp=0x1.000002p0
doubleUp=0x1.0000000000001p0
castDirectionEqualsStart=true
floatStillMoves=true
zeroTowardPositive=0x0.0000000000001p-1022
zeroTowardNegative=-0x0.0000000000001p-1022
positiveZeroToNegativeZero=-0x0.0p0
negativeZeroToPositiveZero=0x0.0p0
positiveMinToZero=0x0.0p0
negativeMinToZero=-0x0.0p0
maxToInfinity=Infinity
infinityToZero=0x1.fffffffffffffp1023
nanStart=true
nanDirection=true
boundary=true,true,false
```

This example was compiled with `--release 17` and tested on JDK 24.0.2.

### How to Read Hex Format

In the string `0x1.0p-52`:

- `0x` denotes the digits in base 16.
- `p-52` denotes multiplying by 2 to the power -52, not 10 to the power -52.

This format makes the binary structure directly visible and prevents decimal formatting with too few digits from making two adjacent values look like the same number.

The `up`/`down` lines show the two neighbors of `1.0`. The `gap` lines show the lengths of both steps. The zero lines show zero signs and subnormal steps, while NaN is checked with `isNaN`.

## 9. Application: Generating Test Data Right at a Threshold

Suppose application code uses the condition:

```java
value <= limit
```

A useful test triplet is:

```java
double below = Math.nextAfter(limit, Double.NEGATIVE_INFINITY);
double equal = limit;
double above = Math.nextAfter(limit, Double.POSITIVE_INFINITY);
```

For an ordinary finite `limit`, we can verify:

| Input | Expected for `value <= limit` |
| --- | --- |
| `below` | `true` |
| `equal` | `true` |
| `above` | `false` |

This helps catch bugs such as using `<` instead of `<=`, mishandling values right at the threshold, or unintended intermediate rounding.

In the program, `limit` is the `double` value represented by the literal `0.3`. The triplet tests the boundary around **that `double` value**, without turning it into the exact mathematical decimal 0.3.

If a business requirement defines the threshold in an exact decimal unit, choose an appropriate representation model and calculation rules. Moving one `double` step does not solve that requirement on its own.

### Do Not Arbitrarily Loosen Thresholds to Hide Bugs

You can construct a slightly looser threshold with `nextAfter`, but only do so when the specification genuinely calls for relaxing by one representable step.

Do not use it as a generic "fix" when two floating-point computations disagree. Error may exceed one step, depend on the algorithm, or stem from an inappropriate condition. Analyze the root cause and acceptance criteria.

### Generating a Point Just Inside a Domain

In some numerical tests, you want a machine value right inside a domain with a finite boundary. You can move inward, for instance getting the point below `1.0` closest to it via `nextAfter(1.0, NEGATIVE_INFINITY)`.

However, "shifting one step to stay inside the domain" does not automatically guarantee a numerically stable algorithm. It is a tool for constructing machine-level test data or bounds, not an error proof for the entire computation.

## 10. Distinguishing Related APIs

| API / approach | Purpose |
| --- | --- |
| `nextAfter(x, direction)` | Selects the neighbor toward a directional value |
| `nextUp(x)` | Selects the neighbor toward positive infinity |
| `nextDown(x)` | Selects the neighbor toward negative infinity |
| `ulp(x)` | Finds the ulp size as defined by the API |
| `floor`/`ceil`/`rint` | Rounds to integer values according to specific rules |
| `x + epsilon` | Performs addition with a chosen epsilon; does not guarantee the neighbor |
| Decimal rounding | Applies decimal digit/unit rules; a different need |

`nextUp` has existed since Java 6, while `nextDown` was added in Java 8. All of these APIs work on JDK 17+; do not assign a single version milestone to the whole group based on one member.

If you only want to move in a fixed direction, `nextUp`/`nextDown` express the intent more concisely. If the direction depends on a target value, `nextAfter` expresses it more directly.

Do not infer from an overview description of `Math` that every method has the same approximate error bound. `nextAfter` has a specific contract to select the adjacent representable value; read the contract of the method itself.

## 11. How to Test and Common Mistakes

### Verify Neighbors with Independent Expected Values When Appropriate

Around `1.0`, you can use known binary literals or hex representations as expected values. If you only use `nextAfter` to build the expected value and then compare it against another function calling `nextAfter` the same way, the test may fail to validate its own assumption.

When testing a business condition, use `nextAfter` to generate boundary inputs, while deriving expected results from the condition's specification.

### Pay Attention to Zero Sign and NaN

- Use bit checks or appropriate representations to distinguish `+0.0`/`-0.0` when needed.
- Use `isNaN` for NaN.
- Do not use a tolerance assertion so large that it considers two neighbors "close enough" when the goal is to distinguish the neighbors themselves.

### Do Not Naively Increment Bits

Incrementing a bit pattern by 1 does not always increase the numeric value: negative numbers, zero, and NaN have distinct bit structures. The `nextAfter` API exists to express value-based stepping cleanly without forcing callers to implement every case manually.

### Do Not Turn `nextAfter` into a General Loop Step

Between two values that are close in human units, there can still be vastly many machine numbers. Iterating neighbor by neighbor can be extremely slow.

Additionally:

- If `start` and `direction` compare equal, the result stops advancing.
- At infinity in the same direction, it stops advancing.
- NaN cannot be checked for termination using ordinary equality comparisons.
- With a `double` direction not representable as `float`, a `float` loop checking equality against the target may not terminate as expected.

If you truly iterate across a range of representable numbers, enforce a step limit and a termination condition designed for the type and domain in use.

### Do Not Confuse "Adjacent" with "Visibly Different When Printed"

Printing with only a few decimal digits can make two different numbers look identical. When verifying machine-number structure, use full precision, hex format, or bit representations.

## 12. Self-Check Exercises

1. Replace `start` `1.0` with `2.0` and compute the upward and downward gaps using `nextAfter`. Explain the role of the exponent boundary rather than merely listing two decimal numbers.
2. For a negative `start`, compare moving toward `0` and moving toward negative infinity. Which direction makes the value larger? Which direction increases magnitude?
3. Check `nextAfter(+0.0,-0.0)` with `==0.0` and then with its bit representation. Which check verifies the sign of zero?
4. Construct a `double` direction greater than `1.0` but not yet reaching the next `float`. Demonstrate that the `float` result can overshoot `direction`.
5. Use the `below`/`equal`/`above` triplet to test a function accepting a closed interval `[a,b]`, where `a` and `b` are ordinary finite values. Separate the NaN/infinity cases according to the function's contract.
6. Explain why `x-Math.ulp(x)` at `x=1.0` is not the right way to get the adjacent `double` below.
7. Give a scenario that requires a domain tolerance rather than exactly one machine step. Explain why `nextAfter` is not enough to define that tolerance.

The key takeaway is that **`nextAfter` selects the exact adjacent representable value in a given direction, while the step size depends on the type and position on the number line**. It is especially helpful for exploring binary representation and creating tight boundary tests when used according to its contract.

## References

- [Math.nextAfter(double, double)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html#nextAfter(double,double)): neighbor selection rules and special cases.
- [Math.nextAfter(float, double)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html#nextAfter(float,double)): direction type and `float` result set.
- [Double](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Double.html): signed zero, NaN, limits, and hex representation.
- [Float](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Float.html): `float` precision and limits.
