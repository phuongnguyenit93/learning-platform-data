# Handling Tail Elements with a Mask or Scalar Loop

## Objectives

After this lesson, you can:

- Explain why Vector API loops often leave trailing elements at the end that do not fill a full vector.
- Use `VectorSpecies.loopBound()` to process full vectors and continue with a scalar loop.
- Use `VectorSpecies.indexInRange()` together with masked load/store to handle the tail with a mask.
- Choose a tail-handling approach suited to the algorithm, readability, and benchmark results.
- Test array sizes right before, at, and right after lane multiples to catch boundary bugs.
- Distinguish the incubating Vector API from preview features when compiling and running on JDK 26.

## 1. Why is tail handling needed?

A vector has a fixed number of lanes. The lane count depends on the element type and the chosen `VectorSpecies`. Meanwhile, the input array length can be any non-negative integer.

For example, an 8-lane `FloatVector` processes 8 `float` elements at a time. If an array has 19 elements, we have:

- First vector iteration processes indices 0 to 7.
- Second vector iteration processes indices 8 to 15.
- 3 elements remain at indices 16 to 18.

These last three elements are called the *tail*. If you continue loading a full vector starting at index 16, the load operation will exceed array bounds. A safe strategy for handling the tail is required.

There are two common approaches:

1. **Vector loop + scalar tail:** use vectors for the full-block region, then process remaining elements individually with a standard Java loop.
2. **Masked vector loop:** use a mask to enable only lanes with valid indices; masked load/store handles both full vectors and the tail.

Both are valid approaches. Neither is universally faster across all CPUs and data sizes.

## 2. Determining the lane count and full-vector bound

Use `VectorSpecies` to obtain the lane count of the runtime-selected vector:

~~~java
private static final VectorSpecies<Float> SPECIES =
    FloatVector.SPECIES_PREFERRED;

int lanes = SPECIES.length();
~~~

`SPECIES_PREFERRED` selects the preferred shape for the current platform. Do not assume the lane count is always 4, 8, or 16 because it depends on CPU architecture, element type, and the Vector API implementation.

`loopBound(length)` returns the largest bound not exceeding `length` that is still a multiple of the lane count. If `length = 19` and the species has 8 lanes, `loopBound(19)` returns 16.

~~~java
int upperBound = SPECIES.loopBound(length);
~~~

Thus:

- Offsets less than `upperBound` can load a full vector.
- Indices from `upperBound` to `length - 1` form the tail.
- If `length` is divisible by the lane count, `upperBound == length` and there is no tail.
- If `length` is smaller than one vector, `upperBound == 0`; the vector loop is skipped.

Do not compute `upperBound` via bit masking like `length & ~(lanes - 1)`. That relies on assuming the lane count is a power of 2. Use `loopBound()` so the algorithm does not depend on that assumption.

## 3. Approach 1: handling the tail with a scalar loop

This approach is simple, readable, and usually a good starting point:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class MultiplyWithScalarTail {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;

        // Process the region where full vectors can be loaded.
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            FloatVector vr = va.mul(vb);
            vr.intoArray(result, i);
        }

        // Process the remaining tail using scalar code.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }
}
~~~

The vector loop runs only while at least `SPECIES.length()` elements remain. Because `upperBound` is rounded down to a multiple of the lane count, `fromArray` and `intoArray` never access outside the array.

When the vector loop finishes, `i` equals `upperBound`. The scalar loop continues from that exact index to the end of the array. No element is skipped or processed twice.

Example with 19 elements and 8 lanes:

| Stage | Indices processed | Processing method |
|---|---|---|
| Vector iteration 1 | 0–7 | 8 lanes |
| Vector iteration 2 | 8–15 | 8 lanes |
| Tail | 16–18 | Scalar element by element |

For empty arrays or arrays shorter than one vector, `upperBound` is 0 and only the scalar loop executes. This is expected behavior, not an error case.

## 4. Approach 2: handling the tail with a mask

A mask indicates which lanes are permitted to participate in an operation. On `VectorSpecies`, `indexInRange(offset, limit)` creates a mask enabling lanes whose indices fall within the range from `offset` to `limit`.

For example, with an 8-lane species, offset 16, and limit 19:

~~~text
Global index:    16  17  18  19  20  21  22  23
Mask:             1   1   1   0   0   0   0   0
                  |   |   |
                  +---+---+-- 3 valid lanes
~~~

The mask can be used throughout the entire loop:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public final class MultiplyWithMaskTail {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int lanes = SPECIES.length();

        for (int i = 0; i < a.length; i += lanes) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);

            FloatVector vr = va.mul(vb);
            vr.intoArray(result, i, mask);
        }
    }
}
~~~

On the final iteration, the mask enables only lanes whose indices are less than the array length. Invalid lanes are neither read from input arrays nor written to the result array. Consequently, no separate scalar loop is required.

### Meaning of masked load and masked store

- `FloatVector.fromArray(SPECIES, a, i, mask)` loads elements corresponding to lanes set in the mask.
- `va.mul(vb)` performs lane-wise multiplication.
- `vr.intoArray(result, i, mask)` stores only lanes set in the mask.

The mask must belong to the exact species in use. Do not pass a mask from another shape or element type to operations on the current vector.

When a mask disables a lane, that lane's value is not valid input data for the application to rely upon. If subsequent operations run across the whole vector, ensure inactive lanes do not affect observable outputs. In this example, the masked store writes only valid lanes, so out-of-range results are never used.

## 5. Comparing the two approaches

| Criterion | Scalar tail | Mask tail |
|---|---|---|
| Structure | Vector loop and separate scalar loop | Single masked vector loop |
| Readability | Clear, easy to follow | Requires understanding masks and masked operations |
| Full-vector region | Unmasked load/store | Masked across both final and earlier iterations |
| Trailing part | Element-by-element processing | Processed via valid lanes |
| Bounds control | Based on `loopBound()` | Based on `indexInRange()` |
| Performance | Often good because the main loop avoids applying masks | Convenient for kernels with complex data domains |
| Best fit | Simple kernels, short tails | Multiple valid regions, needing per-lane conditions |

Do not conclude a masked loop is always faster merely because it avoids a scalar loop. Masks can incur mask-creation cost or CPU-dependent instruction lowering overhead. Conversely, a scalar tail is typically very short, making its cost negligible relative to the main vector body.

Benchmark both versions on realistic workloads. For most simple kernels, a scalar tail is easier to maintain; a masked loop is worth considering when masks are already required by algorithm logic or clarify boundary handling.

## 6. Testing sizes near vector boundaries

Tail bugs typically appear at lengths close to multiples of the lane count. Do not test only a single large array divisible by the lane count. Test:

| Size | Purpose |
|---:|---|
| 0 | No elements |
| 1 | Smaller than one vector |
| lanes - 1 | One lane short |
| lanes | Exactly one vector |
| lanes + 1 | One vector plus one tail element |
| 2 × lanes - 1 | One lane short of two vectors |
| 2 × lanes | Exactly two vectors |
| 2 × lanes + 1 | Two vectors plus one tail element |

You can write a verification test comparing both strategies against a scalar reference:

~~~java
static void verifyTailStrategies() {
    int lanes = SPECIES.length();

    int[] lengths = {
        0,
        1,
        Math.max(0, lanes - 1),
        lanes,
        lanes + 1,
        2 * lanes - 1,
        2 * lanes,
        2 * lanes + 1
    };

    for (int length : lengths) {
        float[] a = new float[length];
        float[] b = new float[length];
        float[] expected = new float[length];
        float[] scalarTail = new float[length];
        float[] maskTail = new float[length];

        for (int i = 0; i < length; i++) {
            a[i] = i * 0.5f - 2.0f;
            b[i] = i * 0.25f + 1.0f;
            expected[i] = a[i] * b[i];
        }

        MultiplyWithScalarTail.multiply(a, b, scalarTail);
        MultiplyWithMaskTail.multiply(a, b, maskTail);

        if (!Arrays.equals(expected, scalarTail)) {
            throw new AssertionError("Scalar tail failed at length " + length);
        }

        if (!Arrays.equals(expected, maskTail)) {
            throw new AssertionError("Mask tail failed at length " + length);
        }
    }
}
~~~

This test uses simple `float` multiplications and checks for identical results. When a kernel performs reductions or changes floating-point operation order, choose an appropriate tolerance rather than always demanding bit-for-bit equality.

In real tests, import `java.util.Arrays`. You can convert assertions to JUnit so CI reports failures clearly. Crucially, verify both correctness and absence of out-of-bounds access; a test that only runs with lengths divisible by the lane count fails to test the tail.

## 7. Common mistakes when handling the tail

### Loading a full vector at the trailing offset

~~~java
// Wrong if a.length - i is less than SPECIES.length()
FloatVector v = FloatVector.fromArray(SPECIES, a, i);
~~~

This call requires a full vector of lanes starting at `offset`. If the remaining elements are shorter than a vector, the operation may throw `IndexOutOfBoundsException`. Use a masked load or call unmasked load only when enough lanes remain.

### Forgetting the scalar tail

~~~java
int upperBound = SPECIES.loopBound(a.length);

for (int i = 0; i < upperBound; i += SPECIES.length()) {
    // Vector operation
}
// Wrong if stopping here: elements from upperBound to the end are unprocessed.
~~~

The vector loop does not automatically handle the remainder. You must follow it with a scalar tail or a masked tail loop.

### Using the wrong mask

Masks are created for a specific species. If the vector is a `FloatVector`, use a `VectorMask<Float>` with the same species. Never reuse a mask from a vector with a different type or shape.

### Hard-coding bounds

Do not fix the lane count to match the development machine's CPU. Use `SPECIES_PREFERRED` and `SPECIES.length()` so code adapts to the platform. Even if selecting a fixed species for a specialized target, you must still handle the tail properly and benchmark on deployment CPUs.

### Assuming masks guarantee higher speed

A mask is a mechanism for expressing valid lanes and conditions. It is not a promise that the CPU executes masked operations at the same cost as a full vector. Measure performance before choosing.

## 8. Choosing a strategy by workload

Prefer a scalar tail when:

- The kernel has one contiguous vector region and a short remainder.
- Tail handling consists of simple scalar operations.
- You want to keep the main loop clean and easy to inspect.
- No mask is needed for other logic.

Consider a mask tail when:

- The kernel already uses masks for data conditions.
- There are multiple valid/invalid data regions.
- You want to use a single loop structure for both full blocks and the tail.
- Masks reduce code complexity while maintaining good performance on the target CPU.

In either case, ensure:

1. No out-of-bounds loads or stores occur.
2. Every valid output element is computed exactly once.
3. Data from masked-off lanes is never used to produce observable results.
4. Empty arrays, arrays shorter than a vector, and lane-divisible lengths are handled.
5. Results match the scalar reference within the algorithm's precision criteria.

## 9. Benchmarking both strategies

Use JMH to compare scalar tail and mask tail. Benchmarks should:

- Use identical inputs, identical operations, and identical outputs.
- Test small sizes, lengths around lane boundaries, and large arrays.
- Include warmup and multiple forks so the JIT reaches steady state.
- Avoid allocating new arrays inside the measured region if the goal is to measure the kernel alone.
- Feed results to a `Blackhole` or verify a checksum to prevent dead-code elimination.
- Run on the actual CPU and JDK planned for production deployment.

Include at least three baselines: plain scalar, Vector API with scalar tail, and Vector API with mask tail. Plain scalar is essential because HotSpot can auto-vectorize simple loops. The Vector API is not guaranteed by default to beat JIT auto-vectorization.

Measure both small and large sizes. For arrays smaller than a vector, a masked loop still executes a vector operation that may offer no advantage over scalar. For very large arrays, performance can become memory-bandwidth bound, in which case the two tail strategies may perform nearly identically because the tail represents a tiny fraction of total work.

Do not use results from one CPU to claim performance across all architectures. Record JDK build, CPU, species lane count, data sizes, iteration counts, and benchmark configuration.

## 10. Compiling and running on JDK 26

The Vector API in JDK 26 is the 11th incubator round under JEP 529, located in the `jdk.incubator.vector` module. To run the examples, add the module at both compile time and runtime:

~~~bash
javac --add-modules jdk.incubator.vector -d out VectorTailExample.java
java --add-modules jdk.incubator.vector -cp out VectorTailExample
~~~

If the project uses the module system, declare:

~~~java
module com.example.vector {
    requires jdk.incubator.vector;
}
~~~

Using only the Vector API does not require `--enable-preview`; the required flag here is `--add-modules jdk.incubator.vector` or a `requires` declaration. This is an incubator module, not yet a stable Java SE API. When upgrading the JDK, recompile, check incubator warnings, and re-run the tail test suite on the target JDK.

## Conclusion

A tail arises when the data length is not divisible by the vector's lane count. Use `VectorSpecies.loopBound()` to process full-width regions with vectors and continue with a scalar loop; or use `indexInRange()` with masked loads/stores to process only valid lanes. A scalar tail is usually simpler for ordinary kernels, whereas masks are helpful when an algorithm already has per-lane conditions or multiple valid regions. Test sizes adjacent to lane multiples, verify against a scalar reference, and benchmark on the target CPU before deciding. On JDK 26, the Vector API remains an incubator module requiring `--add-modules jdk.incubator.vector`.

## References

- [JEP 529: Vector API (Eleventh Incubator), JDK 26](https://openjdk.org/jeps/529)
- [Java 26 API – VectorSpecies.loopBound](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [Java 26 API – VectorSpecies.indexInRange](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [Java 26 API – FloatVector.fromArray](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [Java 26 API – FloatVector.intoArray](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [Java 26 API – VectorMask](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [Java 26 API – Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/module-summary.html)
