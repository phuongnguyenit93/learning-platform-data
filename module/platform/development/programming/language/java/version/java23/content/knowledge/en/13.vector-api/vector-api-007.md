# Lane-Wise Operations, Comparisons, and `VectorMask`

> Updated November 29, 2026. The Vector API remains an incubating API, not yet a stable Java SE API. JDK 27 is the latest GA release and carries the Vector API in its 12th incubator round under JEP 537. JDK 28 Early Access currently still marks the `jdk.incubator.vector` module as incubating. Examples in this article use the JDK 27 API; `--enable-preview` is not needed, but the `jdk.incubator.vector` module must be added when compiling and running.

The Vector API lets you express multiple calculations on elements of the same type with a single Java-level statement. A vector consists of multiple *lanes*; each lane holds a primitive value such as `int`, `long`, `float`, or `double`. With suitable hardware and JIT support, an operation on a vector can be compiled into a SIMD (Single Instruction, Multiple Data) instruction, processing multiple lanes in one operation.

This topic focuses on three operations that commonly go together: performing lane-wise operations, comparing lanes to build selection conditions, and using `VectorMask` to combine conditions or restrict which lanes are processed.

## 1. Vector, lane, and species

`Vector<E>` is the base type of the API. Concrete classes such as `IntVector`, `LongVector`, `FloatVector`, and `DoubleVector` represent vectors whose lanes have the corresponding primitive type. The generic parameter `E` is the corresponding wrapper type; for example, `IntVector` can be viewed as `Vector<Integer>`, though the values inside the lanes remain `int`, not boxed `Integer` objects.

A vector has a fixed number of lanes. The lane count depends on the element type and vector size. The same element type can have different vector sizes depending on hardware. The pair of element type and size is represented by `VectorSpecies<E>`.

For code intended to run across multiple CPUs, choose the runtime-recommended species:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class VectorSetup {
    static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void printShape() {
        System.out.println("Lane count: " + SPECIES.length());
        System.out.println("Bit count: " + SPECIES.vectorBitSize());
    }
}
```

Do not assume a vector always has 4, 8, or 16 lanes. `SPECIES_PREFERRED` lets code adapt to the appropriate size on the running platform. Vectors participating in the same lane-wise operation must have compatible species; the simplest way is to create them from the same species.

## 2. Lane-wise operations

Most basic Vector API operations are *lane-wise*: a primitive operator is applied independently to each pair of lanes at the same index. The result is a new vector of the same species.

```java
import jdk.incubator.vector.IntVector;

class LaneArithmetic {
    static IntVector calculate(IntVector left, IntVector right) {
        // For each lane i: result[i] = (left[i] + right[i]) * 2
        return left.add(right).mul(2);
    }
}
```

If two vectors have lanes `[1, 2, 3, 4]` and `[10, 20, 30, 40]`, `add` produces `[11, 22, 33, 44]`. Next, `mul(2)` produces `[22, 44, 66, 88]`. This is a lane-wise operation; lane `i` combines only with lane `i` of the other vector.

Named methods such as `add`, `sub`, `mul`, `min`, and `max` are readable shorthands for common operations. The API also provides the general `lanewise(...)` method along with operators in `VectorOperators`, for example:

```java
import jdk.incubator.vector.VectorOperators;

IntVector sum1 = left.add(right);
IntVector sum2 = left.lanewise(VectorOperators.ADD, right);
```

The two expressions above describe the same lane-wise addition. Use named methods when available for code clarity; use `lanewise` when a general operator token is needed or when an operation has no corresponding convenience method.

## 3. Comparing lanes produces a `VectorMask`

Comparing two vectors does not produce a `Vector<Boolean>`. Instead, it returns a `VectorMask<E>`, in which each lane is a condition bit corresponding to the comparison in that lane.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

class LaneComparison {
    static VectorMask<Integer> findGreaterThan(IntVector values, int limit) {
        return values.compare(VectorOperators.GT, limit);
    }
}
```

`VectorOperators.GT` is the greater-than operator (`>`). Given vector `[4, 12, 7, 20]` and `limit = 10`, the resulting mask is `[false, true, false, true]`. Other common comparison operators include `LT`, `LE`, `EQ`, `NE`, and `GE`.

Some common comparisons also have convenience methods such as `lt(...)` and `eq(...)`. The `compare(...)` method is useful when choosing an operator via `VectorOperators.Comparison` or when a masked overload is needed.

```java
VectorMask<Integer> greater = values.compare(VectorOperators.GT, 10);
VectorMask<Integer> equal = values.compare(VectorOperators.EQ, 10);
VectorMask<Integer> less = values.lt(10);
```

The variables `greater`, `equal`, and `less` are separate masks. They have the same lane count as the source vector, and each position reflects the test result for the corresponding lane.

## 4. What is `VectorMask`?

`VectorMask<E>` is an immutable sequence of boolean values compatible with vectors of the same element type and shape. A lane is called *set* when its value is `true`; an *unset* lane has the value `false`.

A mask can be created from a comparison, from a boolean array, from explicit boolean values, or from a `long` bit mask:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

class MaskCreation {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static VectorMask<Integer> fromArray(boolean[] flags) {
        return VectorMask.fromArray(SPECIES, flags, 0);
    }

    static VectorMask<Integer> fromValues() {
        boolean[] flags = new boolean[SPECIES.length()];
        flags[0] = true;
        return VectorMask.fromValues(SPECIES, flags);
    }
}
```

With `fromValues`, the number of booleans passed must equal `SPECIES.length()`. Because the lane count of `SPECIES_PREFERRED` depends on the CPU, do not hard-code a list of four or eight booleans in cross-platform code. In real applications, masks should usually be created from comparison results or from `SPECIES.indexInRange(...)`.

### Combining mask conditions

`VectorMask` supports lane-wise logical operations:

| Method | Meaning |
| --- | --- |
| `and(mask)` | Both masks are set at that lane |
| `or(mask)` | At least one mask is set at that lane |
| `xor(mask)` | The two masks have different states at that lane |
| `not()` | Inverts set to unset and vice versa |
| `andNot(mask)` | `a & ~b` lane by lane |
| `eq(mask)` | Checks whether both masks have the same state at each lane |

Example selecting values within the range 10 to 100:

```java
VectorMask<Integer> atLeastTen = values.compare(VectorOperators.GE, 10);
VectorMask<Integer> atMostHundred = values.compare(VectorOperators.LE, 100);
VectorMask<Integer> inRange = atLeastTen.and(atMostHundred);
```

If `values` contains `[4, 12, 70, 120]`, `inRange` has lanes `[false, true, true, false]`. The `and` operation combines the two conditions at the same lane index, never pairing lanes at different positions.

### Reading mask state

Once you have a mask, you can inspect conditions quickly without converting the entire mask into an array:

```java
boolean hasMatch = inRange.anyTrue();
boolean everyLaneMatches = inRange.allTrue();
int matchedLanes = inRange.trueCount();
int firstMatch = inRange.firstTrue();
int lastMatch = inRange.lastTrue();
```

- `anyTrue()` returns `true` if at least one lane is set.
- `allTrue()` returns `true` if every lane is set.
- `trueCount()` counts the number of set lanes.
- `firstTrue()` returns the index of the first set lane; if none are set, returns `mask.length()`.
- `lastTrue()` returns the index of the last set lane; if none are set, returns `-1`.
- `laneIsSet(i)` checks a single lane individually.

Do not compare masks with `==`. `VectorMask` is a value-based class; if value comparison is needed, use `equals(...)` or the appropriate mask logical operations.

## 5. Using masks to select and replace lanes with `blend`

`blend` chooses values from a second vector or a scalar at lanes set in the mask. Unset lanes retain the values from the receiver vector.

```java
IntVector values = ...;
VectorMask<Integer> negative = values.compare(VectorOperators.LT, 0);

// Negative lanes are replaced with 0; remaining lanes stay unchanged.
IntVector nonNegative = values.blend(0, negative);
```

Given vector `[-5, 8, -2, 10]`, the `negative` mask is `[true, false, true, false]` and the result `nonNegative` is `[0, 8, 0, 10]`.

You can select between two vectors using the same mask:

```java
IntVector selected = first.blend(second, condition);
```

At a set lane, the result takes the value from `second`; at an unset lane, the result keeps the value from `first`. This expresses conditional selection without looping over lanes in Java.

## 6. Masked operations and the meaning of unselected lanes

Many vector operations have an overload accepting a `VectorMask` as the last parameter. The operation executes only at set lanes. Unset lanes are ignored, expressing conditionals while preserving SIMD execution.

The behavior of unset lanes depends on the operation category:

- For masked arithmetic or logical operations such as `add(other, mask)`, unset lanes keep their original value from the receiver vector.
- For masked comparisons, the corresponding lane in the result mask is unset.
- For masked loads from an array, unset lanes do not read memory and are filled with the default value 0.
- For masked stores to an array, unset lanes do not write data; destination positions remain unchanged.

Example adding only at selected lanes:

```java
IntVector result = left.add(right, condition);
```

At set lanes, `result[i] = left[i] + right[i]`. At unset lanes, `result[i]` keeps `left[i]`. This is an important distinction when comparing masked arithmetic with `blend`: both control lanes, but the result rule for inactive lanes is defined per method.

## 7. Handling trailing array elements with `VectorMask`

An array often does not have a length divisible by the lane count. If a loop always reads a full vector per step, the final iteration may access beyond the array bounds. There are two common ways to handle the remainder:

1. Use `SPECIES.loopBound(length)` to run full vectors, then handle the tail with a scalar loop.
2. Use `SPECIES.indexInRange(offset, length)` to create a mask for the final iteration, then perform masked loads/stores only at lanes with valid indices.

The following example uses the second approach to replace negative numbers with 0 and cap numbers above 100 at 100:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class VectorMaskDemo {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void clamp(int[] source, int[] target) {
        if (source.length != target.length) {
            throw new IllegalArgumentException("Both arrays must have the same length");
        }

        for (int i = 0; i < source.length; i += SPECIES.length()) {
            VectorMask<Integer> inRange = SPECIES.indexInRange(i, source.length);

            IntVector values = IntVector.fromArray(SPECIES, source, i, inRange);
            VectorMask<Integer> belowZero =
                    values.compare(VectorOperators.LT, 0, inRange);
            VectorMask<Integer> aboveHundred =
                    values.compare(VectorOperators.GT, 100, inRange);

            IntVector result = values
                    .blend(0, belowZero)
                    .blend(100, aboveHundred);

            result.intoArray(target, i, inRange);
        }
    }

    public static void main(String[] args) {
        int[] source = {-5, 10, 150, 20, -1, 80, 120};
        int[] target = new int[source.length];

        clamp(source, target);
        System.out.println(java.util.Arrays.toString(target));
    }
}
```

Output:

```text
[0, 10, 100, 20, 0, 80, 100]
```

`inRange` has lanes set where `i + laneIndex` is less than `source.length`. On the final iteration, lanes past the array length are unset. The mask is passed to both `fromArray` and `intoArray`, so out-of-bounds positions are neither read nor written. Both comparisons also accept `inRange` so trailing lanes do not participate in the condition.

If you do not want masked loads/stores on every iteration, use `loopBound` to run vectors only over the full-vector prefix and then process the tail in scalar code:

```java
int i = 0;
int upperBound = SPECIES.loopBound(source.length);

for (; i < upperBound; i += SPECIES.length()) {
    IntVector values = IntVector.fromArray(SPECIES, source, i);
    // Perform operations on a full vector.
}

for (; i < source.length; i++) {
    // Process remaining elements using scalar Java.
}
```

Do not compute `upperBound` manually with a bit mask assuming the lane count is always a power of two. `loopBound` already computes this according to the species's `VLENGTH`.

## 8. Combining comparisons, masks, and statistics

A mask is not used solely to control operations. You can use `trueCount()` to count how many elements satisfy a condition in each vector, then accumulate the total:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

class CountAboveThreshold {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static long count(int[] values, int threshold) {
        long count = 0;
        int i = 0;

        for (; i < SPECIES.loopBound(values.length); i += SPECIES.length()) {
            IntVector vector = IntVector.fromArray(SPECIES, values, i);
            VectorMask<Integer> matches = vector.compare(VectorOperators.GT, threshold);
            count += matches.trueCount();
        }

        for (; i < values.length; i++) {
            if (values[i] > threshold) {
                count++;
            }
        }

        return count;
    }
}
```

The vector portion produces a mask from a comparison, and `trueCount()` counts matching lanes. The scalar tail handles elements insufficient to form a full vector. This technique is useful for counting, classifying, or quickly checking data against conditions.

## 9. Things to watch when designing lane-wise operations

- **Species must be compatible:** vectors and masks used together in an operation must have compatible element type, shape, and lane count. Creating them from the same `VectorSpecies` prevents mismatches.
- **A mask is not an ordinary boolean array:** `VectorMask` is optimized for lane-wise operations. Convert to `boolean[]` with `toArray()` only when scalar processing or interoperating with another API is genuinely needed.
- **Do not read/write the tail carelessly:** use masked load/store or `loopBound` plus a scalar tail to protect array bounds.
- **Do not rely on identity:** `Vector`, `VectorMask`, `VectorSpecies`, and `VectorShuffle` are value-based. Use `equals` when comparing values, and avoid `==` to check whether two vectors have identical contents.
- **Do not assume it is faster than scalar by default:** if the CPU lacks suitable SIMD support, the runtime may still run using a scalar implementation. Hardware-unfriendly vector widths can also negate vectorization benefits.
- **Measure on real workloads:** small data, initialization overhead, memory accesses, or operations not vectorized by the JIT can make the vector version slower than a scalar loop. Benchmark after warm-up and compare both correctness and performance.

The Vector API targets arithmetic and logical lane-wise operations. Operations that move data across lanes belong to the cross-lane category, typically using `VectorShuffle`; those are a separate topic from comparisons and masks covered here.

## 10. Enabling the Vector API module

The Vector API resides in the incubator module `jdk.incubator.vector`. This is not a preview feature, so do not use `--enable-preview`. For an ordinary classpath program, add the module at both compile time and runtime:

```bash
javac --add-modules jdk.incubator.vector VectorMaskDemo.java
java --add-modules jdk.incubator.vector VectorMaskDemo
```

For a modular application, declare the dependency in `module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

The compiler and runtime may emit a notice that the program is using an incubator module. This is a warning about the API's status, not a compilation error. When moving to another JDK, re-read the Javadoc for that exact version because incubator APIs can change.

## 11. Status across Java versions

| JDK | JEP | Vector API status |
| --- | --- | --- |
| 23 | [JEP 469](https://openjdk.org/jeps/469) | 8th Incubator |
| 24 | [JEP 489](https://openjdk.org/jeps/489) | 9th Incubator |
| 25 | [JEP 508](https://openjdk.org/jeps/508) | 10th Incubator |
| 26 | [JEP 529](https://openjdk.org/jeps/529) | 11th Incubator |
| 27 | [JEP 537](https://openjdk.org/jeps/537) | 12th Incubator; latest GA release at update date |
| 28 Early Access | — | Javadoc still marks `jdk.incubator.vector` as incubating; not yet a stable API |

The Vector API was first introduced into JDK 16 as an incubator under JEP 338. From Java 23 through Java 27, the API continued through the incubator rounds shown above. JDK 27 still does not promote the API to preview or final status; JEP 537 maintains the twelfth incubator round. JDK 28 Early Access documentation also still marks this package as incubating. Therefore, do not treat the Vector API as a stable part of Java SE or assume code compiled against one JDK will remain unchanged in later releases.

## References

- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
- [JEP 529 — Vector API (Eleventh Incubator), JDK 26](https://openjdk.org/jeps/529)
- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [JDK 27 Release Notes — Vector API (Twelfth Incubator)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JDK 28 Early Access — `jdk.incubator.vector` package](https://download.java.net/java/early_access/jdk28/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
