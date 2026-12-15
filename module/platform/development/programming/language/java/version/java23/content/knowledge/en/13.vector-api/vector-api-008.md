# Handling the Tail with a Mask or a Scalar Loop

A vector has a fixed number of lanes determined by its `VectorSpecies`, whereas an array's length is often not divisible by that lane count. After processing full groups of elements, some trailing elements may remain that are insufficient to form a complete vector. This portion is called the *tail* or *remainder*.

The Vector API offers two safe ways to handle the tail: using a `VectorMask` to read, compute, and write only valid lanes; or using vectors for the divisible prefix and handling the remainder with a scalar loop. **Both approaches are current JDK 27 APIs.** The Vector API remains an incubator in JDK 27 (JEP 537), so you must enable the `jdk.incubator.vector` module; `--enable-preview` is not required.

## 1. Why must the tail be handled?

Vectors process multiple elements at once. The number of elements in a vector is determined by `VectorSpecies.length()`:

```java
VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
int lanes = species.length();
```

For example, if the current species has 8 `float` lanes, each vector iteration processes 8 elements. An array of 19 elements is split into two full groups (16 elements) and 3 remaining elements.

You cannot load a full vector at the tail position if one or more lanes go beyond the array bounds. Unmasked `FloatVector.fromArray(species, array, offset)` requires all lanes to lie inside the array; if any lane exceeds bounds, the API throws `IndexOutOfBoundsException`. Likewise, storing a full vector at the end of an array can write out of bounds.

Two APIs assist with this:

| API | Role |
|---|---|
| `species.indexInRange(offset, limit)` | Creates a mask enabling lanes whose index `offset + lane` lies in `[0, limit)` |
| `species.loopBound(length)` | Computes the largest length not exceeding `length` that is divisible by the lane count; used as the end point of an unmasked vector loop |

`limit` in `indexInRange` is an exclusive upper bound. If `offset` is the starting position of the vector and `limit` is the array length, the mask automatically turns off lanes outside the array.

## 2. Approach 1: using VectorMask for every iteration

`VectorMask` represents which lanes participate in an operation. For the tail, you can create a mask with `VectorSpecies.indexInRange()` in each iteration:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

final class MaskedMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            FloatVector product = va.mul(vb, mask);

            product.intoArray(result, i, mask);
        }
    }
}
```

In each iteration:

1. `indexInRange(i, a.length)` enables lanes whose indices fall inside the array.
2. `fromArray(..., mask)` loads only enabled lanes. Disabled lanes receive the default value of the element type, which for `float` is `+0.0f`.
3. `mul(vb, mask)` performs multiplication only on enabled lanes.
4. `intoArray(..., mask)` writes only valid lanes, leaving every position outside the mask untouched.

If the array length is divisible by the lane count, every iteration has a mask with all lanes enabled. If not divisible, only the final iteration has a partial mask. If the array is shorter than one vector, the loop still runs once with valid lanes enabled. If the array is empty, the loop body does not execute.

The mask protects both load and store operations. Masking only the arithmetic while still calling unmasked `fromArray` or `intoArray` at the tail is not safe.

## 3. Approach 2: vectors for full chunks, scalar for the tail

Another option is to run vectors only at positions where all lanes are guaranteed to lie inside the array. `VectorSpecies.loopBound(length)` returns the largest multiple of the lane count not exceeding `length`:

```java
int vectorEnd = SPECIES.loopBound(a.length);
```

Then the vector loop stops at `vectorEnd`, while a scalar loop processes elements from `vectorEnd` to `a.length - 1`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

final class ScalarTailMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int vectorEnd = SPECIES.loopBound(a.length);

        for (; i < vectorEnd; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(result, i);
        }

        // At most SPECIES.length() - 1 elements remain.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }
}
```

In the vector loop, `i` is always less than `vectorEnd`, and `vectorEnd` is a multiple of the lane count. Hence, every vector load and store has a full set of valid lanes. When the vector loop ends, `i == vectorEnd`; the scalar loop processes the remaining elements, fewer than the species's lane count.

Example with 19 elements and an 8-lane species:

| Phase | Indices | Element count |
|---|---:|---:|
| Vector iteration 1 | 0–7 | 8 |
| Vector iteration 2 | 8–15 | 8 |
| Scalar tail | 16–18 | 3 |

If the array has length 16, `loopBound(16)` is 16 and the scalar loop does not run. If the array has only 5 elements, `loopBound(5)` is 0; the entire computation is handled by the scalar loop.

## 4. Comparing the two approaches

| Criterion | Mask on every iteration | Vector prefix + scalar tail |
|---|---|---|
| Loop structure | One vector loop | One vector loop and one scalar loop |
| Tail handling | Mask automatically disables out-of-bounds lanes | Scalar loop processes the remainder |
| Load and store | Uses masked load/store on every iteration | Uses full load/store in the vector loop |
| Code complexity | Concise, easy to extend across many operations | Adds a vector end bound and a scalar loop |
| Performance | May incur mask overhead even on full groups | Can be more effective for large arrays because the vector portion is unmasked |
| Suitable cases | Simple code, flexible tail, algorithms already well-optimized with masks | Large kernels, simple vector operations, wanting an unmasked vector loop |

Neither approach is universally faster. The JDK 27 Vector API documentation notes that using a mask on every iteration may not achieve optimal performance on large arrays; the `loopBound` plus scalar tail variant is an alternative implementation. However, actual performance also depends on the CPU, JIT, data size, and operation types.

Benchmark both approaches using JMH on the target JDK, CPU, and data. Benchmarks need warm-up, multiple forks, and representative array sizes. Do not draw conclusions from a single run or a single CPU. For small kernels, function call and dispatch overhead may exceed SIMD savings.

## 5. Do not compute bounds manually with bit masks

Do not replace `SPECIES.loopBound(length)` with a formula such as:

```java
int vectorEnd = length & ~(SPECIES.length() - 1);
```

That formula is valid only when the lane count is a power of two. Do not assume every `VectorSpecies` has such a length. The preferred species may depend on architecture and supported vector shapes. `loopBound()` is designed to compute the exact multiple for the active species, so prefer this API over hand-written bitwise operations.

Similarly, do not hard-code `SPECIES_128`, `SPECIES_256`, or a specific lane count just for tail calculations. Use `SPECIES_PREFERRED` when the algorithm has no fixed shape requirement; it allows the JVM to pick a species suited to the platform.

Choosing an appropriate species and handling the tail properly only guarantees the algorithm runs safely across arbitrary data lengths. It does not guarantee every operation will emit SIMD instructions on every CPU. If the runtime cannot compile the corresponding shape or operation into hardware vector instructions, the Vector API has a default scalar implementation. Therefore, measure performance on target hardware rather than inferring speed merely from using `FloatVector`.

## 6. Processing a subrange of an array

In some algorithms, only a subrange `[from, to)` needs processing instead of the whole array. In that case, `loopBound` takes the subrange length, while the vector index still starts at `from`:

```java
static void multiplyRange(
        float[] a, float[] b, float[] result, int from, int to) {
    if (from < 0 || to < from
            || to > a.length || to > b.length || to > result.length) {
        throw new IndexOutOfBoundsException("Invalid range");
    }

    int length = to - from;
    int i = from;
    int vectorEnd = from + FloatVector.SPECIES_PREFERRED.loopBound(length);
    int lanes = FloatVector.SPECIES_PREFERRED.length();

    for (; i < vectorEnd; i += lanes) {
        FloatVector va = FloatVector.fromArray(
                FloatVector.SPECIES_PREFERRED, a, i);
        FloatVector vb = FloatVector.fromArray(
                FloatVector.SPECIES_PREFERRED, b, i);
        va.mul(vb).intoArray(result, i);
    }

    for (; i < to; i++) {
        result[i] = a[i] * b[i];
    }
}
```

In real code, store `FloatVector.SPECIES_PREFERRED` in a `static final` field and use the same species for `loopBound`, `length`, loads, operations, and stores. The snippet above highlights how bounds are calculated: `vectorEnd` is `from + loopBound(to - from)`, not `loopBound(to)` when `from` is non-zero.

With the masked approach, start `i` at `from` and build the mask with `SPECIES.indexInRange(i, to)`. Because `to` is an exclusive upper bound, the mask enables only lanes with indices less than `to`.

## 7. Testing edge cases

A tail implementation should be tested with the following representative lengths:

| Length | What to verify |
|---|---|
| `0` | No vector loads/stores and no errors |
| `1` | One valid lane processed; other lanes do not read/write out of bounds |
| `lanes - 1` | Arrays shorter than one vector are still processed completely |
| `lanes` | One full vector, no scalar tail |
| `lanes + 1` | One full vector plus one scalar element or a single-lane mask |
| `2 * lanes` | Two full vectors, no tail |
| `2 * lanes + k` | Multiple full vectors and a tail of `k` elements, with `0 < k < lanes` |

You can use a small program to compare results from both approaches against the same reference scalar calculation:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public final class VectorTailExample {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private static void checkLengths(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    static void multiplyMasked(float[] a, float[] b, float[] result) {
        checkLengths(a, b, result);

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            va.mul(vb, mask).intoArray(result, i, mask);
        }
    }

    static void multiplyScalarTail(float[] a, float[] b, float[] result) {
        checkLengths(a, b, result);

        int i = 0;
        int vectorEnd = SPECIES.loopBound(a.length);

        for (; i < vectorEnd; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(result, i);
        }

        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    private static void verifyLength(int length) {
        float[] a = new float[length];
        float[] b = new float[length];
        float[] masked = new float[length];
        float[] scalarTail = new float[length];
        float[] expected = new float[length];

        for (int i = 0; i < length; i++) {
            a[i] = i + 1.25f;
            b[i] = i + 2.5f;
            expected[i] = a[i] * b[i];
        }

        multiplyMasked(a, b, masked);
        multiplyScalarTail(a, b, scalarTail);

        if (!Arrays.equals(expected, masked)
                || !Arrays.equals(expected, scalarTail)) {
            throw new AssertionError("Mismatch at length " + length);
        }
    }

    public static void main(String[] args) {
        int lanes = SPECIES.length();
        int[] lengths = {
                0,
                1,
                Math.max(0, lanes - 1),
                lanes,
                lanes + 1,
                2 * lanes,
                2 * lanes + 3
        };

        for (int length : lengths) {
            verifyLength(length);
            System.out.printf("length=%d: OK%n", length);
        }
    }
}
```

The program uses the same `SPECIES_PREFERRED` for every operation and tests lengths ranging from an empty array to multiple vectors plus a remainder. `Arrays.equals` confirms both vector results match the element-wise reference scalar multiplication.

## 8. Usage configuration on JDK 27

The Vector API remains an incubator module in JDK 27, in its twelfth round via JEP 537. Java 23 earlier used JEP 469 (eighth round). That is the evolution history of the same API; do not take an older Java version's preview status as the way to enable the current API.

For an application running on the classpath, compile and run on JDK 27 as follows:

```bash
javac --add-modules jdk.incubator.vector VectorTailExample.java
java --add-modules jdk.incubator.vector VectorTailExample
```

For a modular application, declare the dependency in `module-info.java`:

```java
module example.vector {
    requires jdk.incubator.vector;
}
```

`--enable-preview` is not needed for the Vector API. The incubator module may emit warnings when compiling or running; that reflects the API's incubator status.

## 9. Adoption guidelines

- Use `SPECIES_PREFERRED` when the algorithm does not require a fixed vector shape.
- Use `indexInRange` with masked load/store if you want a single vector loop handling both full groups and the tail.
- Use `loopBound` with a scalar tail if you want the vector loop to run only with full, unmasked groups.
- Never load or store a full vector without proving all lanes lie within array bounds.
- Do not assume the lane count is a power of two; use `loopBound` instead of a manual bit mask.
- Test empty arrays, arrays shorter than one vector, exact multiples of lane count, and arrays with a remainder.
- Measure performance on the target JDK and CPU before choosing a strategy for critical kernels.
- Keep a scalar version as a reference result to verify correctness and compare performance.

## Conclusion

A tail arises when the number of elements is not divisible by the vector lane count. With the current Vector API, you can use `VectorSpecies.indexInRange()` to build a mask for valid lanes, or use `VectorSpecies.loopBound()` to determine the full-vector prefix and then process remaining elements with a scalar loop. The masked approach is concise and handles all lengths in one loop; the scalar tail avoids masks in full-vector iterations and may suit larger kernels better. Benchmark on real workloads to choose an approach, and never read or write past array bounds.

## References

- [Java SE 27 API — package `jdk.incubator.vector`, masked tail and scalar tail examples](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java SE 27 API — `VectorSpecies.indexInRange()` and `loopBound()`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [Java SE 27 API — `FloatVector.fromArray()` and `intoArray()` with mask](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
