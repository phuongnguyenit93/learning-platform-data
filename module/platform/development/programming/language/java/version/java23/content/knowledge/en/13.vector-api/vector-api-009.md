# Reductions and Data Type Conversions

The Vector API represents multiple values of the same type inside a vector composed of *lanes*. Lane-wise operations process corresponding positions of vectors, whereas reductions combine multiple lanes into a single scalar value. When data must be converted from one lane type to another, the API provides conversion operations with explicit rules for input type, output type, and selecting parts of the result.

These two operation groups often appear together in numeric processing: reading a block of `int`s, converting lanes to `long` to avoid overflow, and then reducing lanes into a sum; or converting `int` to `double` before performing floating-point calculations. Understanding the exact distinction between value conversion and bit reinterpretation prevents data loss or extracting the wrong subset of lanes.

**Current status:** the Vector API remains an *incubator* API in JDK 27 under JEP 537 (twelfth incubator). The API resides in the `jdk.incubator.vector` module, which must be added via `--add-modules jdk.incubator.vector` when compiling and running. This is not a Preview feature, so `--enable-preview` is not needed. The API is not final and may change in future JDKs.

## 1. Lane-wise operations and cross-lane reductions

A vector holds a fixed number of lanes. The lane type is determined by the vector subtype:

| Vector | Lane data type |
| --- | --- |
| `ByteVector` | `byte` |
| `ShortVector` | `short` |
| `IntVector` | `int` |
| `LongVector` | `long` |
| `FloatVector` | `float` |
| `DoubleVector` | `double` |

Lane-wise operations such as `add()`, `mul()`, or `compare()` process corresponding lanes and generally return a vector or mask of the same species. For instance, `a.add(b)` adds lane 0 to lane 0, lane 1 to lane 1, and so on.

A reduction is a *cross-lane* operation: it combines multiple lanes within the same vector into a single scalar value. The API provides `reduceLanes()`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

IntVector values = IntVector.fromArray(IntVector.SPECIES_128,
        new int[] { 4, 7, 2, 9 }, 0);

int total = values.reduceLanes(VectorOperators.ADD);
int largest = values.reduceLanes(VectorOperators.MAX);

System.out.println(total);   // 22
System.out.println(largest); // 9
```

`reduceLanes(ADD)` sums the lanes of a vector; `reduceLanes(MAX)` finds the largest value. Reduction operators are passed as `VectorOperators.Associative`, such as `ADD`, `MUL`, `MIN`, `MAX`, `AND`, `OR`, `XOR`, and `FIRST_NONZERO`, depending on what the vector type supports.

`FIRST_NONZERO` is a special case: the result is the non-zero lane with the lowest index. Do not infer that every operator in the `Associative` group permits arbitrary lane reordering; read the contract of the specific operator.

`reduceLanes()` reduces only the lanes within a single vector. If data spans an array longer than the lane count, the program must loop over vector blocks, accumulate block results into an accumulator, and then process trailing elements at the end of the array.

## 2. Masked reductions

You can reduce only selected lanes using a `VectorMask`. This is useful when a condition holds only for some elements, such as summing only positive numbers or finding the maximum among valid lanes.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

IntVector values = IntVector.fromArray(IntVector.SPECIES_128,
        new int[] { -3, 5, 0, 8 }, 0);

VectorMask<Integer> positive = values.compare(VectorOperators.GT, 0);
int positiveTotal = values.reduceLanes(VectorOperators.ADD, positive);

System.out.println(positiveTotal); // 13
```

The mask does not modify the original vector. It only determines which lanes participate in the reduction. For lanes disabled by the mask, their values are excluded from the reduction.

If no lanes are selected, the API returns the *identity value* of the operator being used:

| Operator | Identity for `int` |
| --- | ---: |
| `ADD`, `XOR`, `OR`, `FIRST_NONZERO` | `0` |
| `MUL` | `1` |
| `AND` | `-1` (all bits equal to 1) |
| `MAX` | `Integer.MIN_VALUE` |
| `MIN` | `Integer.MAX_VALUE` |

For `double`, the corresponding identity of `MAX` is `Double.NEGATIVE_INFINITY`, and `MIN` is `Double.POSITIVE_INFINITY`. When using masks, be aware of these identity values because the result is not necessarily an element actually present in the data.

## 3. Reductions and floating-point associativity

`reduceLanes()` takes an associative operator so the runtime can combine lanes in an appropriate order. For integers and operators like `ADD`, `MIN`, and `MAX`, the reduction result generally does not depend on association order, provided no overflow occurs that alters business semantics.

For `float` and `double`, floating-point addition and multiplication are not strictly associative due to rounding. Consequently, `reduceLanes(ADD)` or `reduceLanes(MUL)` may combine lanes in different orders; results can vary slightly across runs or architectures.

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.VectorOperators;

DoubleVector samples = DoubleVector.fromArray(DoubleVector.SPECIES_256,
        new double[] { 1.0e16, 1.0, -1.0e16, 3.0 }, 0);

double sum = samples.reduceLanes(VectorOperators.ADD);
System.out.println(sum);
```

Do not require the `double` result of a SIMD reduction to match a sequential scalar loop bit for bit. If business requirements demand absolute reproducibility, pick a summation algorithm with controlled ordering or suitable numerical techniques, then test on target data and platforms.

Masked reductions follow this same rule. For `double`, `ADD` returns `+0.0` when no lane is selected; `MUL` returns `1.0`; `MAX` returns `NEGATIVE_INFINITY`; `MIN` returns `POSITIVE_INFINITY`.

## 4. Avoiding overflow when reducing `int` data

A common mistake is reducing `int` lanes directly and assigning the result to a `long`:

```java
IntVector values = ...;
long total = values.reduceLanes(VectorOperators.ADD);
```

Addition is still performed in `int`; if the lane sum exceeds `int` bounds, the result overflows before being widened to `long`.

`reduceLanesToLong()` does not solve this problem either. By API contract, its result is equivalent to calling `reduceLanes(op)` first and then casting the scalar result to `long`. To reduce with a wider value range, convert the lanes to `long` before performing the reduction.

`reduceLanesToLong()` is useful when the lane type already fits the reduction yet a scalar `long` result is desired. However, if the vector has `float` or `double` lanes, casting the result to `long` can lose precision or range just like an ordinary cast.

The example below sums an `int` array into a `long`. Each `int` vector is widened into two `long` vectors; both parts are reduced separately so no lanes are missed:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class VectorLongSum {
    static long sum(int[] values) {
        VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
        int bound = species.loopBound(values.length);
        long total = 0L;

        int i = 0;
        for (; i < bound; i += species.length()) {
            IntVector ints = IntVector.fromArray(species, values, i);

            LongVector lower = (LongVector) ints.convert(VectorOperators.I2L, 0);
            LongVector upper = (LongVector) ints.convert(VectorOperators.I2L, 1);

            total += lower.reduceLanes(VectorOperators.ADD);
            total += upper.reduceLanes(VectorOperators.ADD);
        }

        // Process the trailing elements that do not fill a whole vector.
        for (; i < values.length; i++) {
            total += values[i];
        }

        return total;
    }

    public static void main(String[] args) {
        int[] sample = {
                Integer.MAX_VALUE, Integer.MAX_VALUE, -3, 7,
                1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13
        };
        System.out.println(sum(sample));
    }
}
```

`IntVector.SPECIES_PREFERRED` selects a species suited to the current platform. `loopBound()` returns the largest length processable by full blocks; the final scalar loop handles the remaining elements. This approach does not assume the CPU always has 128-, 256-, or 512-bit vectors.

Because `int` is 32 bits and `long` is 64 bits, `I2L` logically expands the lanes into a double-width type. A 16-lane `int` vector produces 16 logical `long` values, yet each `long` vector of the same shape holds only 8 lanes. Therefore, `part = 0` is needed for the first 8 values and `part = 1` for the next 8 values. Adding both results covers the entire input vector.

## 5. Lane-wise value conversions

`Vector.convert()` performs lane-wise value conversion using a `VectorOperators.Conversion<E,F>`. `E` is the input lane type (*domain*) and `F` is the output lane type (*range*). The conversion operator's domain must match the input vector's lane type.

Several commonly used conversion operators:

| Operator | Conversion |
| --- | --- |
| `I2L` | `int` to `long` |
| `I2F` | `int` to `float` |
| `I2D` | `int` to `double` |
| `L2D` | `long` to `double` |
| `F2I` | `float` to `int` |
| `D2F` | `double` to `float` |
| `D2L` | `double` to `long` |

Example converting `int` to `double`:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

IntVector integers = IntVector.fromArray(IntVector.SPECIES_256,
        new int[] { 10, 20, 30, 40, 50, 60, 70, 80 }, 0);

DoubleVector firstPart =
        (DoubleVector) integers.convert(VectorOperators.I2D, 0);
DoubleVector secondPart =
        (DoubleVector) integers.convert(VectorOperators.I2D, 1);

System.out.println(firstPart);  // [10.0, 20.0, 30.0, 40.0]
System.out.println(secondPart); // [50.0, 60.0, 70.0, 80.0]
```

Converting from `int` to `double` is exact because every `int` value can be represented accurately in `double`. However, not every conversion is lossless. For example, `long` to `double` can lose precision because `double` cannot represent every 64-bit integer accurately; `double` to `float` can lose precision and range; `float` to `int` follows Java casting rules.

## 6. Meaning of `part` when lane size changes

Vectors have a fixed shape, so converting lanes from a narrower type to a wider type or vice versa requires rules for selecting or placing a portion of the result. The `part` parameter controls this in shape-preserving conversions.

### Widening lanes: selecting part of the result

For example, `I2L` converts 32-bit lanes to 64-bit lanes. The number of output lanes in a vector of the same shape is halved. `part` selects which slice of the logical result is kept:

- `part = 0`: selects the first group of lanes.
- `part = 1`: selects the next group of lanes.

If a conversion widens by a larger ratio, there may be more valid `part` values. Remaining slices are absent from the current output vector; to retain all data, execute all parts and combine them according to application logic.

### Narrowing lanes: inserting results into part of a vector

When converting `long` to `int`, the output lane capacity can be twice the number of converted logical lanes. `part` selects the insertion position for the resulting lanes within the output vector; remaining lanes are zero-padded per the conversion contract.

For a 2:1 narrowing conversion, parts are typically `part = 0` or `part = -1`. The convention uses negative values to specify insertion placement, differing from part selection when widening.

Do not guess `part` from a specific CPU's lane count. You can use `VectorSpecies.partLimit()` to determine the valid part range for a species pair and operation kind.

## 7. Distinguishing `convert()`, `convertShape()`, `castShape()`, and `reinterpretShape()`

All of these methods can produce a vector with a different lane type or shape, but their semantics differ:

| Method | Meaning | When to use |
| --- | --- | --- |
| `convert(conversion, part)` | Converts each lane's value while keeping the vector's shape | Converting lane types and selecting/inserting result parts within the same shape |
| `convertShape(conversion, species, part)` | Converts each lane's value to a target species, potentially changing shape | When you need to explicitly choose both output lane type and shape |
| `castShape(species, part)` | Convenience method applying Java cast rules combined with any needed shape change | When converting using Java cast semantics and selecting a target species |
| `reinterpretShape(species, part)` | Reinterprets the raw bits under the target species without numeric value conversion | When working with bit representations, data formats, or byte packing |

If input and output have the same shape, the API documentation recommends `convert()` because it is easier to reason about than `convertShape()`. `convertShape()` is useful when the target shape must be explicitly specified, though changing shape may incur data-movement overhead depending on the platform.

### Value conversion differs from bit reinterpretation

Suppose an `int` lane has numeric value `1065353216`. Applying `I2F` produces the corresponding `float` value per Java cast rules; reinterpreting those same 32 bits as `float` yields a different floating-point value, because the bits are interpreted as an IEEE 754 representation.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

IntVector bits = IntVector.broadcast(IntVector.SPECIES_128, 1065353216);

FloatVector numericConversion =
        (FloatVector) bits.convert(VectorOperators.I2F, 0);
FloatVector bitReinterpretation = bits.viewAsFloatingLanes();

System.out.println(numericConversion);
System.out.println(bitReinterpretation);
```

`convert(I2F, 0)` converts the integer value into a floating-point number. `viewAsFloatingLanes()` keeps the bits unchanged and only changes how the lanes are interpreted. In this example, `1065353216` is reinterpreted as `1.0f` under IEEE 754 representation.

When using `reinterpretShape()`, pay attention to the API-defined little-endian byte ordering rules and lane sizes. This method operates on bit contents, not numeric Java type casting. Mistakenly using reinterpretation instead of conversion can yield completely different values even when bit widths match.

## 8. Converting to a specific target shape

When both lane type and shape need changing, build the output species with `VectorSpecies.withLanes()` or select a suitable species:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

IntVector source = IntVector.fromArray(IntVector.SPECIES_512,
        new int[] {
                1, 2, 3, 4, 5, 6, 7, 8,
                9, 10, 11, 12, 13, 14, 15, 16
        }, 0);

VectorSpecies<Double> targetSpecies =
        IntVector.SPECIES_512.withLanes(double.class);

DoubleVector first = (DoubleVector) source.convertShape(
        VectorOperators.I2D, targetSpecies, 0);
DoubleVector second = (DoubleVector) source.convertShape(
        VectorOperators.I2D, targetSpecies, 1);
```

In this example, the output shape remains 512 bits while the lanes have type `double`, so each target vector holds half as many lanes as the source `int` vector. If you select a species with a different shape, `part` also depends on the byte-size ratio between source and target species. Check `partLimit()` or the method Javadoc rather than assuming there are always two parts.

## 9. Combining conversions and reductions in a pipeline

A SIMD pipeline typically consists of these steps:

1. Select a species suited to the platform.
2. Load a block of data into a vector.
3. Convert lanes if widening the value range or changing precision is needed.
4. Perform lane-wise operations.
5. Reduce lanes into one or more scalar values.
6. Add each vector's result into an accumulator and process the tail.

Example summing the squares of `int` values while using `long` to reduce overflow risk during multiplication and addition:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

static long sumSquares(int[] values) {
    VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
    int bound = species.loopBound(values.length);
    long total = 0L;

    int i = 0;
    for (; i < bound; i += species.length()) {
        IntVector input = IntVector.fromArray(species, values, i);

        LongVector low = (LongVector) input.convert(VectorOperators.I2L, 0);
        LongVector high = (LongVector) input.convert(VectorOperators.I2L, 1);

        LongVector lowSquares = low.mul(low);
        LongVector highSquares = high.mul(high);

        total += lowSquares.reduceLanes(VectorOperators.ADD);
        total += highSquares.reduceLanes(VectorOperators.ADD);
    }

    for (; i < values.length; i++) {
        long value = values[i];
        total += value * value;
    }

    return total;
}
```

Widening to `long` before multiplying prevents `int` overflow within each lane. However, `long` still has limits; if the sum of squares can exceed `Long.MAX_VALUE`, a different numerical strategy is required. The Vector API does not automatically detect or prevent integer overflow.

## 10. Choosing the right reduction and conversion

| Need | Approach |
| --- | --- |
| Sum lanes in a vector | `reduceLanes(VectorOperators.ADD)` |
| Reduce only lanes matching a condition | `reduceLanes(op, mask)` |
| Find min/max of a vector | `reduceLanes(MIN)` / `reduceLanes(MAX)` |
| Reduce an array longer than one vector | Loop with `SPECIES_PREFERRED`, reduce per block, handle tail |
| Avoid `int` overflow before reduction | Convert lanes to `long` first, then reduce parts |
| Convert `int` to `double` | `convert(VectorOperators.I2D, part)` |
| Convert lanes with a custom target shape | `convertShape(conversion, species, part)` |
| Cast per Java rules and change shape | `castShape(species, part)` |
| Keep bits intact and change interpretation | `reinterpretShape()` or `viewAsFloatingLanes()` / `viewAsIntegralLanes()` |

Before choosing an operation, determine the final scalar type required by the business logic, the possible range of values, valid lane counts, and the precision to preserve. For integers, check overflow risks prior to reduction. For floating-point numbers, accept that reduction order may alter rounding results. For conversions, clearly distinguish value conversion from bit reinterpretation.

## 11. Status across Java versions

The Vector API has evolved across multiple incubator rounds:

| Version | JEP | Status |
| --- | --- | --- |
| Java 16 | JEP 338 | First Incubator |
| Java 17 | JEP 414 | Second Incubator |
| Java 18 | JEP 417 | Third Incubator |
| Java 19 | JEP 426 | Fourth Incubator |
| Java 20 | JEP 438 | Fifth Incubator |
| Java 21 | JEP 448 | Sixth Incubator |
| Java 22 | JEP 460 | Seventh Incubator |
| Java 23 | JEP 469 | Eighth Incubator |
| Java 24 | JEP 489 | Ninth Incubator |
| Java 25 | JEP 508 | Tenth Incubator |
| Java 26 | JEP 529 | Eleventh Incubator |
| Java 27 | JEP 537 | Twelfth Incubator |

JDK 27 continues incubating the Vector API under JEP 537. The API remains in the `jdk.incubator.vector` module, not yet a final Java SE API. When using it, add the module at compile time and runtime:

```shell
javac --add-modules jdk.incubator.vector VectorLongSum.java
java --add-modules jdk.incubator.vector VectorLongSum
```

If the project uses the module system, declare the module dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

`--enable-preview` is not needed for the Vector API because it is an incubator module, not a Preview language feature. Because the API is not final, review the target JDK's documentation when upgrading and avoid turning an incubator API into a hard-to-change public contract of a widely used library.

## References

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — incubator status of the Vector API in Java 27.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms the Vector API remains an incubator module.
- [Package `jdk.incubator.vector` (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — overview of the Vector API, species, and vector subtypes.
- [Vector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — reductions, conversions, shapes, lanes, and reinterpretation.
- [IntVector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) and [LongVector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/LongVector.html) — reductions and lane-type operations.
- [DoubleVector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html) — floating-point reduction behavior and identity values.
- [VectorOperators.Conversion (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.Conversion.html) — domain/range types, cast conversion, and bit reinterpretation.
- [VectorSpecies (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — species, `SPECIES_PREFERRED`, `loopBound()`, `partLimit()`, and `withLanes()`.
