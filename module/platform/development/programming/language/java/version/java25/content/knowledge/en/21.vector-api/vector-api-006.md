# Incubator Compatibility Boundaries and Criteria for Keeping Scalar Computation

> **Chapter:** Vector API
>
> **Scope:** JDK 25 with JEP 508 (Tenth Incubator), placed in the context of JDK 26/JEP 529 and JDK 27/JEP 537. The Vector API remains an incubator module, not a stable Java SE API. This lesson focuses on compatibility boundaries, how to isolate the dependency, how to write a vector loop with a scalar tail, and criteria for deciding when to keep scalar computation.

## 1. What problem does the Vector API solve?

With scalar computation, the program processes one element at a time:

~~~java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
~~~

With SIMD (Single Instruction, Multiple Data), a single vector instruction can execute the same operation across multiple data lanes at once:

~~~text
Scalar:
  a[0] + b[0] -> result[0]
  a[1] + b[1] -> result[1]
  a[2] + b[2] -> result[2]
  a[3] + b[3] -> result[3]

SIMD vector:
  [a0, a1, a2, a3] + [b0, b1, b2, b3]
                 |
                 v
        [r0, r1, r2, r3]
~~~

The Vector API provides types such as IntVector, FloatVector, DoubleVector, VectorMask, and VectorSpecies to express lane-wise operations. The JIT compiler can translate these operations into SIMD instructions suited to the running CPU.

Workloads that often stand a chance of benefiting:

- Adding, multiplying, normalizing, or transforming large numeric arrays.
- Matrix, image, signal, and scientific data computations.
- Certain preprocessing steps in analytics or inference.
- Loops with contiguous data, few branches, and the same operation repeated across many elements.

The Vector API does not automatically make every program faster. For small datasets, memory-bandwidth-bound code, heavy branching, or operations that cannot be vectorized, the overhead can outweigh the benefits.

## 2. Incubator status across Java versions

The Vector API has gone through multiple incubator rounds. Status through JDK 27:

| JDK | JEP | Development round | Status |
| --- | --- | --- | --- |
| 25 | JEP 508 | Tenth Incubator | Incubator module |
| 26 | JEP 529 | Eleventh Incubator | Incubator module |
| 27 | JEP 537 | Twelfth Incubator | Incubator module |

JDK 25 brings the API into its tenth round. JDK 26 continues with the eleventh round; JDK 27 continues with the twelfth round. Recent rounds have maintained most of the existing vector programming model, so the core patterns in this lesson still work on newer JDKs. However, the API existing across multiple releases **creates no compatibility commitment**.

The Vector API is distributed in the module named jdk.incubator.vector. By incubator module convention:

- The API is not part of the Java SE Platform.
- Applications must explicitly add the module to the module graph.
- Signatures, behavior, API names, or implementations may change between JDKs.
- An incubator module may be upgraded, redesigned, or removed in a future release.

Therefore, do not treat the Vector API as a dependency with long-term source compatibility or binary compatibility guarantees. It is a tool for experimenting and exploiting SIMD within a controlled boundary.

## 3. How does incubator differ from preview?

Do not confuse an incubator module with a preview feature:

| Characteristic | Incubator module | Preview feature |
| --- | --- | --- |
| Scope | API or tool in a separate JDK module | Language, VM, or API feature previewed under the JEP 12 mechanism |
| Example | jdk.incubator.vector | Structured Concurrency in preview releases |
| How to enable | Add the module to the module graph | Use `--enable-preview` flag at compile and run time |
| Compatibility | May change or be removed while incubating | May change before final; follows the preview lifecycle |
| API location | JDK-specific namespace/module | Depends on feature; not necessarily an incubator module |

For the Vector API, the usual way to enable it is `--add-modules jdk.incubator.vector`. `--enable-preview` is not needed merely because the Vector API is being used.

This is a meaningful difference in build pipelines: a configuration that adds only `--enable-preview` while forgetting to resolve the incubator module still will not make package jdk.incubator.vector available.

## 4. Enabling the module in a classpath application

Example compiling with JDK 25:

~~~bash
javac --release 25 --add-modules jdk.incubator.vector -d out src/main/java/example/VectorAdd.java
java --add-modules jdk.incubator.vector -cp out example.VectorAdd
~~~

At runtime, the JVM may print a warning stating that an incubator module is being used. This warning is a signal of API status, not a compilation error.

If using JDK 27 to check compatibility:

~~~bash
javac --release 27 --add-modules jdk.incubator.vector -d out src/main/java/example/VectorAdd.java
java --add-modules jdk.incubator.vector -cp out example.VectorAdd
~~~

Always compile and test on every JDK the product claims to support. Do not rely solely on source code compiling on a development machine.

### 4.1. Applications using named modules

In module-info.java, declare the explicit dependency:

~~~java
module example.analytics {
    requires jdk.incubator.vector;
}
~~~

Then compile and run the application on the module path like other JDK modules. When building a custom runtime image with jlink, include jdk.incubator.vector in the list of modules to package.

### 4.2. Do not enable unrelated preview flags

The Vector API is an incubator module, not a preview language feature. The minimal configuration needs only module resolution; do not add `--enable-preview` unless the application uses another preview feature.

## 5. Compatibility boundaries to plan for

While an API is still incubating, at least three compatibility layers must be managed:

| Compatibility layer | Risk | Mitigation |
| --- | --- | --- |
| Source compatibility | Source may fail to compile after API signatures or types change | Keep a small adapter, compile against every target JDK |
| Binary compatibility | Class files compiled against one module version may fail to link against another | Rebuild the application for the target JDK runtime; do not treat old binaries as a contract |
| Behavioral compatibility | Implementation, optimizations, or results for some operations may change | Test outputs, numerical error, and performance on each runtime |

Do not expose Vector, VectorSpecies, or VectorMask types in the public API of shared libraries unless necessary. A library can keep stable data types like primitive arrays, ByteBuffer, or domain objects at its boundary; vectorization stays behind an internal adapter.

Example structure:

~~~text
analytics-core
  ├── ScalarKernel          stable internal API
  ├── VectorKernel          depends on jdk.incubator.vector
  └── KernelSelector        selects implementation by configuration

application
  └── calls analytics-core using primitive arrays
~~~

If the incubator API changes later, edits remain mostly confined to VectorKernel and the build configuration. If the module is no longer provided in a runtime, the scalar implementation can still preserve core functionality.

## 6. Using preferred species instead of fixed vector sizes

Each vector has:

- Element type: lane type such as int, long, float, or double.
- Shape: total bit width of the vector.
- Species: combines element type and shape, determining the lane count.

Do not assume every CPU supports 256-bit or 512-bit vectors. The JDK provides the preferred species for the running platform:

~~~java
private static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
~~~

SPECIES_PREFERRED allows code to adapt to the shape preferred by the runtime. The lane count comes from SPECIES.length(); do not hard-code 4, 8, or 16.

Do not use custom bit-masking tricks such as:

~~~java
int bound = length & ~(SPECIES.length() - 1);
~~~

to replace the API helper. That approach works only when the lane count is a power of two; the API does not require every shape to have that property.

## 7. Keeping a scalar implementation as a reference baseline

Before vectorizing, write a simple, readable, easily testable scalar computation. This serves as the reference implementation for:

- Testing results across multiple data sizes.
- Verifying behavior on CPUs lacking suitable SIMD.
- Comparing performance against JIT auto-vectorization.
- Preserving functionality if the Vector API changes or is no longer packaged in a runtime.

Example adding two int arrays:

~~~java
static void addScalar(int[] a, int[] b, int[] result) {
    checkLengths(a, b, result);

    for (int i = 0; i < a.length; i++) {
        result[i] = a[i] + b[i];
    }
}

private static void checkLengths(int[] a, int[] b, int[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }
}
~~~

The scalar implementation is not temporary fallback code. It is the clear definition of the computation and the baseline for evaluating the vector path.

## 8. Vector loop with a scalar tail

Vectorized version of the same addition:

~~~java
package example;

import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAdd {

    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static void add(int[] a, int[] b, int[] result) {
        checkLengths(a, b, result);

        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);

            va.add(vb).intoArray(result, i);
        }

        // Process remaining elements with scalar code.
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
    }

    private static void checkLengths(int[] a, int[] b, int[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5};
        int[] b = {10, 20, 30, 40, 50};
        int[] result = new int[a.length];
        add(a, b, result);
        System.out.println(Arrays.toString(result));
    }
}
~~~

SPECIES.loopBound(a.length) returns the largest bound so the vector loop processes only full-lane groups. Trailing elements not filling a whole vector are handled by the scalar tail.

Advantages:

- Does not read past array bounds.
- Needs no mask on each main loop iteration.
- Easy to compare with the scalar implementation.
- Makes no assumptions about specific lane counts.

This pattern fits linear data loops where most elements can be processed in full blocks.

## 9. Mask when data is not divisible by lane count

Another option is using VectorMask to handle the final block as well:

~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

final class MaskedVectorAdd {

    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static void addMasked(int[] a, int[] b, int[] result) {
        checkLengths(a, b, result);

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Integer> mask = SPECIES.indexInRange(i, a.length);
            IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
            IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);

            va.add(vb).intoArray(result, i, mask);
        }
    }

    private static void checkLengths(int[] a, int[] b, int[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }
}
~~~

indexInRange builds a mask enabling only lanes whose indices fall within bounds. Masked loads/stores avoid accessing elements outside the array.

Masks are useful when:

- Data has boundaries varying per block.
- Certain lanes need to be excluded conditionally.
- Trailing elements cannot be cleanly separated into a simple scalar loop.

For long arrays with only a small tail, loopBound plus scalar tail is often easier to optimize because masked operations are not executed on every iteration. Benchmark both when masking forms a significant part of the workload.

## 10. Runtime scalar fallback does not replace a scalar baseline

The Vector API Javadoc clearly notes that every operation has a default scalar implementation if the runtime cannot compile that operation into vector instructions. Thus, Vector API code can still run correctly on platforms lacking dedicated SIMD.

However, distinguish between:

1. **Runtime scalar fallback:** the JVM executes vector operations using a scalar implementation to preserve API behavior.
2. **Application scalar baseline:** separate scalar code with no dependency on the jdk.incubator.vector module.

Runtime fallback helps the Vector API run across multiple platforms, but the application still needs a scalar baseline if you want to:

- Run on JDK distributions lacking the incubator module.
- Remove the incubator dependency from the product.
- Maintain an independent implementation for result verification.
- Route workloads where the vector path provides no benefit.

Do not treat the existence of internal scalar fallback as proof that every environment can load the Vector API module.

## 11. Hardware support scope and current limitations

The JDK 27 Javadoc describes the platforms currently best optimized by the implementation:

| Platform | Optimization status described |
| --- | --- |
| Intel x64 | AVX2 through AVX-512; masking via AVX-512 mask registers is not yet directly supported in the current implementation |
| ARM AArch64 | NEON |
| ARM SVE | The API is designed to support SVE, but the current implementation does not yet provide SVE and general masking capability |
| CPUs without dedicated SIMD | Still runs correctly via scalar implementation, typically without special performance gains |

Some floating-point transcendental operations such as SIN and LOG do not currently have optimal vector instructions per the implementation notes. If a workload predominantly calls these operations, do not assume the Vector API will accelerate it.

These limitations describe the current implementation, not an immutable support list for all future JDKs. Check the Javadoc and benchmark on the exact target CPU/JDK.

## 12. Numerical accuracy and equivalence with scalar

Not every vector operation can replace a scalar loop without semantic testing.

### Integers

With lane-wise int addition, each lane's result follows int arithmetic. Still, test overflow cases, negative values, and data boundaries.

### Floating-point numbers

Floating-point operations can be sensitive to evaluation order:

- Real floating-point addition is not strictly associative due to rounding.
- A reduction may add lanes in a different order than a sequential scalar loop.
- FMA can yield different results from separate multiply and add because it rounds only once.
- NaN, signed zero, infinity, and subnormals must be tested per business requirements.

If the system requires bit-for-bit identical results to scalar, keep the scalar path or vectorize only operations proven equivalent. If error margin is acceptable, define a clear tolerance and test the worst case.

Do not enable a vector reduction solely because it is shorter. Establish mathematical ordering and error contracts first.

## 13. Comparing the Vector API with JIT auto-vectorization

HotSpot JIT can automatically vectorize some scalar loops when it recognizes a suitable pattern. Therefore, before introducing the Vector API:

1. Write a clear scalar loop, avoiding abstractions that obscure the pattern.
2. Benchmark the scalar loop on the exact target JDK and CPU.
3. Check whether the JIT already auto-vectorized it if machine code analysis tools are available.
4. Try the Vector API only when scalar code misses goals and there is a clear SIMD opportunity.

The Vector API is useful when explicitly expressing lane operations, masks, shuffles, conversions, or reductions that the JIT does not reliably recognize from scalar code.

If the JIT already generates good machine code for the scalar loop, the Vector API may merely complicate the code without speeding it up.

## 14. Criteria for keeping scalar or adding a vector path

| Workload characteristic | Preferred direction |
| --- | --- |
| Small arrays, fewer elements than a few vectors | Scalar |
| Branch-heavy loops or non-contiguous data access | Scalar first; vectorize only after benchmarking |
| Workload mostly waiting on memory/cache or I/O | Scalar first; SIMD may not address the bottleneck |
| Simple arithmetic on large, contiguous arrays | Try Vector API and benchmark |
| Many lane-wise operations on the same data block | Vector API has a chance to reduce load/store and loop overhead |
| Heavy use of SIN/LOG or operations lacking optimal vector instructions | Scalar or verified specialized math libraries |
| Runtime lacks incubator module or rejects JDK-specific dependencies | Scalar |
| Requires stable public library API across multiple JDKs/vendors | Scalar at API boundary; optional internal vector adapter |
| Results must be bit-for-bit identical to scalar order | Keep scalar if vector/reduction does not guarantee identical order |

The vector path should only be selected when all three conditions are met:

1. Correctness: results satisfy business contracts and tests.
2. Benefit: benchmarks show improvement on representative workloads.
3. Operability: the organization accepts the incubator module and has a plan to track JDK changes.

## 15. Fair benchmarking with JMH

Do not measure with a single System.nanoTime call around a loop. JIT warmup, dead-code elimination, CPU frequency scaling, and caches can skew measurements.

Benchmarks should include at least two implementations:

- Scalar reference: element-by-element loop.
- Vector candidate: vector loop plus scalar tail.

Measurement design:

1. Use JMH with warmup and multiple measurement iterations.
2. Run multiple forks to avoid results depending on a single JVM startup.
3. Use multiple data sizes: small, medium, large, and sizes not divisible by lane count.
4. Use identical input data, CPU affinity/quota, and JDK build.
5. Pass results to Blackhole or inspect outputs to avoid dead-code elimination.
6. Measure throughput or latency per real goals; do not measure just a synthetic loop.
7. Compare an auto-vectorizable scalar loop against the Vector API.

Also measure:

- Startup and module loading overhead.
- Warmup/JIT compilation.
- Post-warmup throughput.
- Allocation rate if code creates extra objects.
- CPU utilization and memory bandwidth on large workloads.

Do not set one fixed speedup threshold for every application. If the difference is smaller than run-to-run variance, the complexity and compatibility risk may not be worthwhile.

## 16. Dependency isolation strategy for production

Because the module is not yet stable, two implementations can be kept behind an internal interface:

~~~java
interface IntArrayAdder {
    void add(int[] a, int[] b, int[] result);
}

final class ScalarIntArrayAdder implements IntArrayAdder {
    @Override
    public void add(int[] a, int[] b, int[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
        for (int i = 0; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
    }
}
~~~

The vector implementation resides in a separate adapter; only this module imports jdk.incubator.vector. The application sees only IntArrayAdder and primitive arrays.

Deployment options:

- If the runtime and organization accept the incubator module, select the vector adapter via configuration or dependency injection.
- If the module is unavailable in the runtime, package only the scalar implementation.
- If the module is present but the CPU lacks suitable SIMD support, the Vector API still runs correctly though it may be no faster; benchmark or select scalar via configuration.
- If a new JDK changes the API, only the adapter needs updating and compatibility testing.

Do not put VectorSpecies or Vector into DTOs, serialized formats, public method signatures, or interfaces shared across services.

## 17. Common mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Compiler cannot find package jdk.incubator.vector | Module not resolved | Add `--add-modules jdk.incubator.vector` at compile/run or `requires` in module-info.java |
| JVM reports module does not exist | JDK distribution/runtime image does not package module | Check runtime image and vendor; keep scalar build if module is absent |
| Using `--enable-preview` still fails import | Confusing incubator with preview | Resolve module via `--add-modules` |
| Vector code runs but is no faster | CPU lacks suitable SIMD, unsupported shape, or workload not compute-bound | Use preferred species, inspect machine code, and benchmark |
| Vector loop reads past array | Tail unhandled | Use SPECIES.loopBound() and scalar tail or masked load/store |
| Floating-point results diverge | Different reduction order, rounding, or FMA | Define tolerance; keep scalar when bitwise equivalence is required |
| New JDK build incompatible with old source | Incubator API changed | Compile against each target JDK and update adapter |
| Public library depends on incubator module | Internal JDK API leaked outside boundary | Hide Vector API behind primitive arrays/stable interfaces |
| Performance regression on small arrays | Vector setup overhead exceeds work | Set a benchmark-based size threshold or use scalar |
| Using Vector API for SIN/LOG without speedup | Implementation lacks optimal vectorized instructions for those operations | Measure the exact operation; choose scalar or suitable library |

## 18. Practice exercises

### Exercise A — Implement scalar reference

Write a function adding two int arrays with length validation and empty array handling.

**Passing criteria:** results are accurate for negative values, positive values, and int overflow cases.

### Exercise B — Add Vector API

Write the vector implementation using IntVector.SPECIES_PREFERRED and SPECIES.loopBound().

**Passing criteria:** output matches scalar reference for sizes 0, 1, laneCount - 1, laneCount, laneCount + 1, and multiple blocks plus tail.

### Exercise C — Compare masked tail

Write an additional implementation using VectorMask and indexInRange().

**Passing criteria:** no out-of-bounds read/write; successfully benchmarks masked loop against vector loop plus scalar tail.

### Exercise D — Verify compatibility

Compile and run the same adapter on JDK 25 and JDK 27, enabling the incubator module in both environments.

**Passing criteria:** record JDK vendor/build, module flags, any compile/runtime errors, and test results.

### Exercise E — Measure performance

Create a JMH benchmark for scalar, auto-vectorizable scalar, and explicit Vector API. Use at least three array sizes.

**Passing criteria:** explain when vector is faster, when scalar equals or outperforms vector, and why.

## 19. Deployment decision checklist

- [ ] Confirmed Vector API remains an incubator module in the target JDK.
- [ ] Accepted the risk of API changes or module removal.
- [ ] Module jdk.incubator.vector is resolved at compile and runtime.
- [ ] Not using `--enable-preview` in place of `--add-modules`.
- [ ] Vector API types are not leaked in public APIs or serialized models.
- [ ] An independent scalar implementation exists and is tested.
- [ ] Using SPECIES_PREFERRED or a platform-appropriate species.
- [ ] Using loopBound plus scalar tail or boundary-safe masked operations.
- [ ] Tested empty, small, non-divisible, and large datasets.
- [ ] Verified floating-point, reduction, overflow, and NaN differences per requirements.
- [ ] Benchmarked with JMH on exact target JDK/CPU/runtime image.
- [ ] Compared against an auto-vectorization-capable scalar loop.
- [ ] Planned adapter upgrades when migrating JDKs.
- [ ] Vector path enabled only when measured gains outweigh compatibility and operational costs.

## 20. References

1. [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): Vector API status and goals in JDK 25.
2. [Oracle Java SE 25 — Vector API package summary](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): vector lanes, species, preferred species, loopBound, masks, and scalar implementation.
3. [Oracle Java SE 25 — Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html): module name and incubator status.
4. [JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): purpose, opt-in, and lifecycle of incubator modules.
5. [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator round in JDK 26.
6. [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms Vector API is Eleventh Incubator.
7. [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): incubator round in JDK 27.
8. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Vector API remains an incubating API in JDK 27.
9. [Oracle Java SE 27 — Vector API package and hardware notes](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): shape/species, AVX2/AVX-512, AArch64 NEON, SVE, and transcendental limitations.
10. [JEP 338 — Vector API (Incubator)](https://openjdk.org/jeps/338): initial foundation of the API in JDK 16.

**Takeaway:** The Vector API is a useful SIMD option for numerical operations over large datasets, but as of JDK 27 it remains an incubator module with no long-term compatibility commitment. Keep a scalar implementation as the correctness baseline, isolate vector code behind an adapter, use preferred species, and handle tails safely. Introduce a vector path into production only when compatibility tests and benchmarks on target hardware prove clear gains.
