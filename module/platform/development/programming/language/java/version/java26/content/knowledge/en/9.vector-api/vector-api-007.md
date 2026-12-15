# Lane-wise Operations, Comparisons, and VectorMask

## 1. Objectives and version context

The Vector API models a vector as a sequence with a fixed number of lanes. Each lane holds a primitive value of the same type; operations typically apply the same scalar operation to each pair of corresponding lanes. This execution model leverages SIMD (Single Instruction, Multiple Data) when supported by the CPU and JIT.

This lesson focuses on three operation groups:

- Lane-wise operations such as addition, subtraction, multiplication, division, and min/max.
- Lane-wise comparisons to produce a `VectorMask`.
- Using masks to combine conditions, select lanes, restrict operations, and handle trailing elements at the end of an array.

The Vector API remains incubating:

| JDK | JEP | Status |
|---|---|---|
| JDK 26 | JEP 529 | Eleventh Incubator |
| JDK 27 | JEP 537 | Twelfth Incubator |

As of 27/11/2026, JDK 27 is the newer feature release. JDK 27 continues incubating the Vector API with no significant changes compared to JDK 26. This is not a stable Java SE standard API; the module and API signatures may still change or be removed in future releases.

This lesson uses the Java 27 API as the current reference. If experimenting on JDK 26, adjust the version number in compile/run commands. Because the Vector API is an incubator module, the `jdk.incubator.vector` module must be added; `--enable-preview` is not required.

## 2. Vectors, lanes, shape, and species

### 2.1. What is a lane?

A vector consists of multiple lanes of the same data type. Illustrative example of a four-lane vector:

~~~text
Lane index:  0   1   2   3
Vector A:   10  20  30  40
Vector B:    1   2   3   4
             |   |   |   |
A + B:       11  22  33  44
~~~

Addition is applied independently to each pair of lanes:

- Lane 0: 10 + 1 = 11.
- Lane 1: 20 + 2 = 22.
- Lane 2: 30 + 3 = 33.
- Lane 3: 40 + 4 = 44.

The Vector API does not require every CPU to have exactly four lanes. The lane count depends on the element type and the chosen shape.

### 2.2. Shape and species

- **Element type** is the primitive type of each lane: `byte`, `short`, `int`, `long`, `float`, or `double`.
- **Vector shape** describes the vector capacity in bits, e.g., 128-bit, 256-bit, or 512-bit.
- **Vector length** is the number of lanes in the vector.
- **Vector species** is the combination of element type and shape, represented by `VectorSpecies<E>`.

For example, a 256-bit vector with `int` lanes has 8 lanes because each `int` is 32 bits wide. A 256-bit vector with `double` lanes has 4 lanes because each `double` is 64 bits wide.

Vectors participating in the same lane-wise operation generally must share the same species—that is, the same element type, shape, and lane count. Do not combine two vectors of different lengths and expect the API to align them automatically.

### 2.3. Choosing a platform-appropriate species

Use the runtime's preferred species for the element type:

~~~java
private static final VectorSpecies<Integer> INT_SPECIES =
        IntVector.SPECIES_PREFERRED;

private static final VectorSpecies<Float> FLOAT_SPECIES =
        FloatVector.SPECIES_PREFERRED;
~~~

`SPECIES_PREFERRED` lets the implementation select the shape suited to the current platform. Avoid assuming code must use 256-bit or 512-bit; different CPUs, JITs, and operating systems support different shapes.

Store species in a `static final` field so the runtime can optimize vector creation and usage. To inspect its properties, use:

~~~java
System.out.println(INT_SPECIES.vectorShape());
System.out.println(INT_SPECIES.vectorBitSize());
System.out.println(INT_SPECIES.length());
~~~

## 3. Lane-wise operations

### 3.1. Unary and binary vector operations

Unary operations take one vector and compute per lane, for example:

~~~java
IntVector negative = vector.neg();
IntVector absolute = vector.abs();
~~~

Binary operations take two vectors of the same species:

~~~java
IntVector sum = a.add(b);
IntVector difference = a.sub(b);
IntVector product = a.mul(b);
IntVector quotient = a.div(b);
IntVector minimum = a.min(b);
IntVector maximum = a.max(b);
~~~

For each lane N, the result is computed from lane N of the input vectors. For example, `a.mul(b)` corresponds to pairwise lane multiplication, not matrix multiplication or cross-lane multiplication.

Some operations also have overloads accepting a scalar. The scalar is broadcast to a value used for every lane:

~~~java
IntVector plusTen = a.add(10);
IntVector atLeastTen = a.max(10);
~~~

Available named methods depend on the operation kind and vector type. If an operation lacks a dedicated named overload, the API provides `lanewise(...)` methods accepting `VectorOperators`.

### 3.2. VectorOperators

`VectorOperators` provides tokens describing operations. For example:

~~~java
IntVector sum = a.lanewise(VectorOperators.ADD, b);
IntVector product = a.lanewise(VectorOperators.MUL, b);
IntVector absolute = a.lanewise(VectorOperators.ABS);
~~~

Common tokens:

| Token | Meaning |
|---|---|
| `ADD`, `SUB`, `MUL`, `DIV` | Addition, subtraction, multiplication, division |
| `MIN`, `MAX` | Select smaller/larger value |
| `NEG`, `ABS` | Negation, absolute value |
| `EQ`, `NE` | Equal, not equal |
| `LT`, `LE`, `GT`, `GE` | Less than, less than or equal, greater than, greater than or equal |
| `AND`, `OR`, `XOR` | Bitwise logical operations on integer lanes |

A token is valid only for element types that support that operation. For example, bitwise operations apply to integer types; trigonometric operations apply only to floating-point types. If a vector does not support a token, the API may throw `UnsupportedOperationException`.

### 3.3. Operations still follow primitive type semantics

The Vector API applies the corresponding primitive operation on each lane. Therefore, data type rules remain in effect:

- `int` addition can overflow and wrap around according to Java `int` semantics.
- Integer division by 0 in a selected lane throws `ArithmeticException`.
- Floating-point division can produce `Infinity` or `NaN` according to floating-point rules.
- Operations on `float`/`double` are subject to rounding and evaluation order effects.

Do not assume vectorization automatically widens arithmetic precision. If an algorithm needs to prevent overflow, choose a sufficiently wide lane type or validate data ranges prior to computation.

## 4. Lane-wise comparisons produce VectorMask

### 4.1. Comparison result is a mask

Comparing two vectors does not return a `boolean` vector. It returns a `VectorMask<E>`, where each lane is a logical bit:

~~~java
VectorMask<Integer> mask = a.compare(VectorOperators.GT, b);
~~~

The mask at lane N is set if the comparison between lane N of `a` and lane N of `b` is true.

Illustrative example:

~~~text
A:       [ 4, 12,  7, 20]
B:       [ 8, 10,  7, 15]

A > B:   [ F,  T,  F,  T]
~~~

Equivalent and often more readable shorthands:

~~~java
VectorMask<Integer> equal = a.eq(b);
VectorMask<Integer> less = a.lt(b);
VectorMask<Integer> greater = a.compare(VectorOperators.GT, b);
~~~

You can compare against a scalar:

~~~java
VectorMask<Integer> aboveLimit =
        a.compare(VectorOperators.GT, 100);
~~~

The scalar is broadcast to all lanes before comparison.

### 4.2. Comparison operators

| Token | Condition on each lane pair |
|---|---|
| `EQ` | `a == b` |
| `NE` | `a != b` |
| `LT` | `a < b` |
| `LE` | `a <= b` |
| `GT` | `a > b` |
| `GE` | `a >= b` |

For integer vectors, the API also provides unsigned comparisons for algorithms that need to interpret bits as unsigned integers. Use unsigned tokens only when the data domain and element type genuinely require unsigned semantics.

For `float` and `double`, comparisons follow Java floating-point rules. For example, comparisons with `NaN` may not match expectations if you only consider finite numbers. When filtering `NaN` or infinities, use appropriate test operators such as `IS_NAN`, `IS_FINITE`, or `IS_INFINITE`.

### 4.3. Masked comparisons

You can restrict which lanes participate in a comparison:

~~~java
VectorMask<Integer> selected = a.compare(
        VectorOperators.GT,
        b,
        activeLanes
);
~~~

Equivalent to:

~~~java
VectorMask<Integer> selected =
        a.compare(VectorOperators.GT, b).and(activeLanes);
~~~

Lanes unselected in `activeLanes` will not be set in the resulting mask. This is especially useful when the final vector contains only partially valid data.

## 5. VectorMask: combining conditions and querying results

### 5.1. A mask is an immutable boolean sequence

`VectorMask<E>` represents an ordered sequence of booleans. A mask has the same lane count as compatible vectors. Each lane is called:

- **Set** when its boolean value is `true`.
- **Unset** when its boolean value is `false`.

Masks are immutable and value-based. Do not use the `==` operator to compare identity of two masks; use `equals()` when comparing mask values.

### 5.2. Combining masks

Masks support per-lane logical operations:

~~~java
VectorMask<Integer> positive = values.compare(VectorOperators.GT, 0);
VectorMask<Integer> belowLimit = values.compare(VectorOperators.LT, 100);

VectorMask<Integer> validRange = positive.and(belowLimit);
VectorMask<Integer> outsideRange = positive.not().or(belowLimit.not());
VectorMask<Integer> eitherCondition = positive.or(belowLimit);
VectorMask<Integer> difference = positive.xor(belowLimit);
~~~

| Method | Meaning |
|---|---|
| `and(mask)` | Sets lane only when both masks are set |
| `or(mask)` | Sets lane if at least one mask is set |
| `xor(mask)` | Sets lane when the two masks differ |
| `andNot(mask)` | `a & ~b`, keeps lanes set in the first mask and unset in the second |
| `not()` | Inverts the state of each lane |
| `eq(mask)` | Creates a mask for lanes where both masks have the same state |

Masks must be compatible in species/length. Do not combine masks of vectors with different element types or shapes without properly converting the mask first.

### 5.3. Querying whether any lanes satisfy a condition

Common query methods:

~~~java
if (mask.anyTrue()) {
    System.out.println("At least one lane matched");
}

if (mask.allTrue()) {
    System.out.println("All lanes matched");
}

int count = mask.trueCount();
int first = mask.firstTrue();
int last = mask.lastTrue();
~~~

- `anyTrue()`: at least one lane is set.
- `allTrue()`: all lanes are set.
- `trueCount()`: counts the number of set lanes.
- `firstTrue()`: index of the first set lane; returns `mask.length()` if no lane is set.
- `lastTrue()`: index of the last set lane; returns `-1` if no lane is set.
- `laneIsSet(i)`: checks a specific lane.

For example, after finding elements above a threshold:

~~~java
VectorMask<Integer> above = values.compare(VectorOperators.GT, threshold);

if (above.anyTrue()) {
    int firstIndexInVector = above.firstTrue();
    int numberOfMatches = above.trueCount();
}
~~~

Only treat `firstTrue()` as a valid position inside the vector after checking `anyTrue()`, or explicitly handle the case where it returns `length()`.

## 6. Using masks to select values with blend()

### 6.1. blend selects lanes from two vectors

`blend(other, mask)` creates a new vector by choosing each lane from the current vector or the `other` vector:

- If the mask lane is set, take the corresponding lane from `other`.
- If the mask lane is unset, keep the corresponding lane of the original vector.

Example:

~~~java
IntVector a = ...;
IntVector b = ...;
VectorMask<Integer> chooseB = a.compare(VectorOperators.GT, 10);

IntVector selected = a.blend(b, chooseB);
~~~

Think of it as a per-lane conditional expression:

~~~text
result[i] = mask[i] ? b[i] : a[i]
~~~

Note the order: `blend` picks values from the passed-in vector when the mask is set. Swapping the two vectors produces a different result.

### 6.2. blend with a scalar

You can replace selected lanes with the same scalar:

~~~java
VectorMask<Integer> negative = values.compare(VectorOperators.LT, 0);
IntVector nonNegative = values.blend(0, negative);
~~~

As a result, negative lanes are replaced with 0; other lanes remain unchanged.

### 6.3. Masked arithmetic differs from blend

Operations have overloads accepting a mask, for example:

~~~java
IntVector updated = a.add(b, activeLanes);
~~~

On set mask lanes, addition is performed. On unset mask lanes, the operation is skipped and the result lane preserves the value from the left-hand vector (`a`).

This is an important distinction:

| Usage | Set mask lane | Unset mask lane |
|---|---|---|
| `a.add(b, mask)` | Computes `a + b` | Preserves value from `a` |
| `a.blend(b, mask)` | Selects value from `b` | Preserves value from `a` |
| `fromArray(..., mask)` | Reads array element | Lane is loaded with the type's default value, e.g., 0 for `int` |
| `intoArray(..., mask)` | Writes lane to array | Not written; array element remains unchanged |

Do not assume masked operations automatically set unselected lanes to 0. If you need to assign 0, use `blend` with a zero vector or an explicit selection.

## 7. Handling trailing array elements with VectorMask

### 7.1. The tail problem

If a species has 8 lanes yet the array has only 3 elements left in the final iteration, an unmasked vector load will read past the end of the array.

Two common approaches exist:

1. Process the divisible portion with a vector loop, then handle the remainder with a scalar loop.
2. Create a mask enabling only lanes with valid indices.

The second approach utilizes `VectorSpecies.indexInRange(offset, limit)`.

### 7.2. Creating a range mask

~~~java
VectorMask<Integer> valid =
        INT_SPECIES.indexInRange(offset, array.length);
~~~

Lane N is enabled when `offset + N` lies in `[0, array.length)`. Remaining lanes are disabled.

The same mask can be used for loading, computing, and storing:

~~~java
IntVector values = IntVector.fromArray(INT_SPECIES, array, offset, valid);
IntVector doubled = values.add(values, valid);
doubled.intoArray(output, offset, valid);
~~~

With a masked load, unselected lanes are filled with the lane type's default value. With a masked store, unselected lanes are not written to the array; those positions do not need to be within array bounds.

### 7.3. Complete tail-handling loop

~~~java
private static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;

static void doubleValues(int[] input, int[] output) {
    if (input.length != output.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int length = input.length;

    for (int i = 0; i < length; i += SPECIES.length()) {
        VectorMask<Integer> valid = SPECIES.indexInRange(i, length);

        IntVector values = IntVector.fromArray(
                SPECIES, input, i, valid
        );

        IntVector doubled = values.add(values, valid);

        doubled.intoArray(output, i, valid);
    }
}
~~~

This approach requires no separate scalar tail loop. On every iteration, the mask ensures out-of-range lanes neither read nor write invalid array elements.

## 8. Complete example: adding two arrays, filtering, and replacing values with a mask

The following program performs three steps on each lane group:

1. Add two arrays lane-wise.
2. Find lanes whose sum exceeds a threshold and count matching results.
3. Replace negative sums with 0 via `blend`, while storing results safely even in the final iteration.

Create `LaneMaskDemo.java`:

~~~java
import java.util.Arrays;

import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class LaneMaskDemo {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static void addAndClamp(
            int[] left,
            int[] right,
            int threshold,
            int[] output
    ) {
        if (left.length != right.length
                || left.length != output.length) {
            throw new IllegalArgumentException(
                    "All arrays must have the same length"
            );
        }

        int length = left.length;

        for (int i = 0; i < length; i += SPECIES.length()) {
            // Enable only lanes whose indices remain within the array.
            VectorMask<Integer> valid =
                    SPECIES.indexInRange(i, length);

            IntVector a = IntVector.fromArray(
                    SPECIES, left, i, valid
            );
            IntVector b = IntVector.fromArray(
                    SPECIES, right, i, valid
            );

            // Lane-wise addition; out-of-range lanes are not processed.
            IntVector sum = a.add(b, valid);

            // Lane-wise comparison, considering only valid lanes.
            VectorMask<Integer> aboveThreshold = sum.compare(
                    VectorOperators.GT,
                    threshold,
                    valid
            );

            if (aboveThreshold.anyTrue()) {
                int count = aboveThreshold.trueCount();
                int firstIndex = i + aboveThreshold.firstTrue();

                System.out.printf(
                        "Chunk %d: %d values above %d; first index=%d%n",
                        i,
                        count,
                        threshold,
                        firstIndex
                );
            }

            // If sum is negative, choose 0; other lanes keep their sum.
            VectorMask<Integer> negative = sum.compare(
                    VectorOperators.LT,
                    0,
                    valid
            );

            IntVector nonNegative = sum.blend(
                    SPECIES.zero(),
                    negative
            );

            // Write only valid lanes.
            nonNegative.intoArray(output, i, valid);
        }
    }

    public static void main(String[] args) {
        int[] left = {
                -4, 2, 8, 12, 7, -9, 20, 5, 14, 3,
                -2, 18, 6, 11, 0, 21, 4, 9, -5
        };

        int[] right = {
                1, 5, 7, 8, 10, 2, -3, 4, 5, 6,
                1, -4, 9, 7, 2, 3, 8, 9, 1
        };

        int[] output = new int[left.length];

        addAndClamp(left, right, 15, output);

        System.out.println("Result: " + Arrays.toString(output));
        System.out.println("Species: " + SPECIES);
        System.out.println("Lanes per vector: " + SPECIES.length());
    }
}
~~~

Resulting array after adding and clamping negative sums to 0:

~~~text
Result: [0, 7, 15, 20, 17, 0, 17, 9, 19, 9, 0, 14, 15, 18, 2, 24, 12, 18, 0]
~~~

The lane count per iteration depends on the species chosen on the running machine. Because the input has 19 elements, the program still works correctly whether vectors have 4, 8, or 16 lanes; the final iteration uses a mask to handle the remainder.

## 9. Distinguishing lane-wise operations, reductions, and cross-lane operations

Not all vector operations are independent across lanes.

| Group | How it works | Examples |
|---|---|---|
| Lane-wise | Each lane computes from the matching position in inputs | `add`, `mul`, `compare` |
| Mask operation | Executes or selects only lanes enabled in the mask | `add(v, mask)`, `blend(v, mask)` |
| Reduction | Combines multiple lanes into a single scalar value | `reduceLanes(ADD)` |
| Cross-lane | Moves or rearranges lanes across positions | `rearrange`, `slice`, `compress` |

Example reduction summing selected lanes:

~~~java
VectorMask<Integer> selected = values.compare(VectorOperators.GT, 0);

int total = values.reduceLanes(
        VectorOperators.ADD,
        selected
);
~~~

A reduction changes the result structure from vector to scalar. For `float` and `double`, addition order can change because reduction may use a different associative order; floating-point results can thus differ from a sequential scalar summation loop in the lowest bits.

Cross-lane operations such as `compress(mask)` can compact selected lanes toward the front of the vector and zero out remaining lanes. This is no longer an independent per-lane operation; it relocates data across positions.

## 10. Common errors when using VectorMask

| Error | Consequence | Resolution |
|---|---|---|
| Using a vector or mask of a different species | Cannot match corresponding lanes or API rejects it | Use the same `VectorSpecies` for vectors and masks |
| Assuming `compare` returns `boolean[]` | Wrong result type | Receive `VectorMask<E>` |
| Using an unbounded mask at the tail | Can read or write past array bounds | Create via `species.indexInRange(offset, length)` |
| Thinking unset lanes in masked addition become 0 | Wrong result data | Masked arithmetic preserves left-hand lanes; use `blend` if replacing with 0 |
| Swapping the two vectors in `blend` | Picks wrong data source | Remember set mask lanes select the vector passed to `blend` |
| Calling `firstTrue()` when no lane is set | Receives index equal to `length()`, not a valid lane | Check `anyTrue()` first |
| Comparing identity with `==` | Violates value-based semantics | Use `equals()` when comparing contents |
| Hard-coding 256/512-bit shapes | Reduces portability across CPUs | Use `SPECIES_PREFERRED` and `length()` |

Additionally, `VectorMask.toLong()` supports masks of at most 64 lanes. If code must run with species having more lanes, use `toArray()`, `trueCount()`, or mask query methods rather than assuming a mask always fits in a `long`.

## 11. Compiling and running the incubator module

The Vector API lives in the `jdk.incubator.vector` module. For classpath applications, add the module at both compilation and execution steps:

~~~bash
javac --release 27 --add-modules jdk.incubator.vector -d out LaneMaskDemo.java
java --add-modules jdk.incubator.vector -cp out LaneMaskDemo
~~~

If testing on a vendor-supported JDK 26, replace `27` with `26`:

~~~bash
javac --release 26 --add-modules jdk.incubator.vector -d out LaneMaskDemo.java
java --add-modules jdk.incubator.vector -cp out LaneMaskDemo
~~~

For modular projects, declare the module dependency in `module-info.java`:

~~~java
module example.vector {
    requires jdk.incubator.vector;
}
~~~

`--enable-preview` is not needed; this is an incubator module rather than a preview language feature. At runtime, the JDK may emit a warning that the program uses an incubator module. This signals the experimental status of the API.

## 12. When to use and how to evaluate performance

The Vector API can be useful for:

- Image, audio, and signal processing.
- Arithmetic computations over large arrays.
- Filtering, normalizing, and transforming columnar data.
- Numerical simulations or algorithms with many identical operations on independent elements.

However, vector code is not automatically faster than scalar code. Results depend on:

- Whether the CPU supports suitable vector instruction sets.
- Whether the JIT compiles the operations into efficient vector instructions.
- Whether data is large enough to offset setup and tail-handling overhead.
- Whether the algorithm is bottlenecked by memory bandwidth or data access costs.
- Whether masks and data conversions add significant overhead.

When benchmarking:

1. Write a correct, readable scalar baseline.
2. Use JMH or an appropriate benchmark harness with warmup and multiple iterations.
3. Use representative data with small, medium, and large sizes.
4. Run on the exact CPU type planned for deployment.
5. Measure throughput, latency, allocation, and run-to-run stability.
6. Verify vector and scalar results are business-equivalent.
7. Keep the vector path only when measured gains outweigh maintenance costs.

Because the API is still incubating, isolate vector code inside an internal module or adapter. Avoid exposing types like `IntVector`, `VectorMask`, or `VectorSpecies` in the public API of shared libraries. When the API changes, the scope requiring updates will remain smaller.

## 13. Conclusion

Lane-wise operations apply the same operation across corresponding lanes. Comparisons such as `EQ`, `LT`, and `GT` return a `VectorMask`, enabling you to combine conditions, count matching lanes, select data via `blend`, or execute operations only on selected lanes.

Key takeaways:

- Vectors and masks must be compatible in species and lane count.
- `VectorMask` is an immutable boolean sequence with logical operations and reductions such as `anyTrue`, `allTrue`, `trueCount`, and `firstTrue`.
- Set mask lanes in `blend` select lanes from the second vector; unset lanes keep lanes from the first vector.
- Masked arithmetic skips unselected lanes and preserves the original value of the left-hand vector.
- `indexInRange` creates a tail mask so array reads/writes stay within bounds.
- The Vector API remains incubating in JDK 27. Add the `jdk.incubator.vector` module and test performance on target CPUs; do not treat this API as a stable Java SE contract.

## Official references

- [JEP 529 — Vector API (Eleventh Incubator, JDK 26)](https://openjdk.org/jeps/529)
- [JEP 537 — Vector API (Twelfth Incubator, JDK 27)](https://openjdk.org/jeps/537)
- [JDK 27 Release Notes — Vector API](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html)
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [VectorOperators — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html)
- [Vector API package summary — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
