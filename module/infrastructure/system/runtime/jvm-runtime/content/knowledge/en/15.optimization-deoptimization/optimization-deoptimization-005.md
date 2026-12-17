# Intrinsics, Vectorization, and Hardware/JVM Dependencies

## 1. Three ways the JVM turns Java operations into efficient hardware work

A Java snippet can look very simple:

```java
for (int i = 0; i < input.length; i++) {
    output[i] = input[i] * 2 + bias;
}
```

Yet the machine code that actually runs can differ significantly from how the source is written. The JVM may replace a library call with a specialized execution path, combine multiple independent operations into a vector instruction, or keep scalar operations if hardware or data structures are unsuitable.

Three concepts to distinguish:

- **JVM intrinsic:** a well-known method recognized by the JVM compiler and replaced with a specialized node, stub, or instruction sequence.
- **Auto-vectorization:** the JIT automatically detects multiple independent scalar operations and combines them into SIMD operations over multiple elements.
- **Vector API:** a Java API allowing programmers to express vector operations explicitly; the JIT can map them down to suitable SIMD instructions.

All three mechanisms can improve performance, though none is guaranteed to be used in every situation. Results depend on the JDK, JVM implementation, compiler tier, CPU instruction set, operating system, input data, and workload.

| Mechanism | Who expresses intent? | What does the JVM do? | Example |
|---|---|---|---|
| Intrinsic | Library/JDK provides a known method | Recognizes the method and replaces the call path with a specialized implementation | `System.arraycopy`, `Math.sqrt`, `Integer.bitCount` |
| Auto-vectorization | Programmer writes scalar code | Analyzes loops and combines independent operations into vectors | Multiplying/adding elements of two arrays |
| Vector API | Programmer writes vector operations | Compiles vector operations to SIMD or suitable execution paths | `FloatVector.add()` |

Intrinsic does not mean SIMD: an intrinsic can use a scalar CPU instruction, an optimized stub, or a specialized sequence of operations. Conversely, auto-vectorization can generate SIMD without calling any intrinsic method.

The overarching principle is to write semantically correct code first, then measure and verify the execution path on the target environment. You should not infer an optimization occurred solely from an API name or a single benchmark result.

```mermaid
flowchart TD
    A["Java source"] --> B["JVM compiler and profile"]
    B --> C{"Optimization opportunity"}
    C --> D["Intrinsic method"]
    C --> E["Auto-vectorization"]
    C --> F["Vector API"]
    D --> G["CPU instruction / runtime stub"]
    E --> G
    F --> G
    G --> H["Machine code for target CPU"]
```

## 2. What is a JVM intrinsic?

### 2.1. Methods specially recognized by the JVM

Normally, a Java method call compiles to an execution flow matching that method's bytecode. For certain JDK methods, HotSpot knows their meaning in advance and can substitute an internally optimized implementation.

These methods are called **intrinsic candidates**. When the compiler recognizes the exact method and applicable conditions, it can:

- Replace the method call with a special node in the intermediate representation.
- Emit CPU-appropriate machine instructions directly.
- Call a specialized runtime stub.
- Use an optimized instruction sequence instead of the normal method body.

For example, `Math.sqrt(double)` can be mapped to the CPU's square-root instruction if supported by the JVM and hardware. `Integer.bitCount(int)` can be executed using a population count instruction when the CPU has the corresponding feature, or via another instruction sequence.

### 2.2. Intrinsics are not ordinary native calls

An ordinary native method requires transitioning from Java to native code under the JNI contract or another native runtime mechanism. An intrinsic is a compiler decision: the compiler recognizes the method and may emit no method call at all as written in source.

Therefore:

- A method may still have a Java or native implementation as a fallback path.
- The intrinsic is used only when the compiler supports the exact method and conditions.
- If the intrinsic does not apply, the JVM must still carry out Java behavior via a suitable code path.
- Intrinsics do not create a new Java API; source code calls the public method as usual.

Do not assume all JVMs have the same intrinsic list. HotSpot, OpenJ9, and other runtimes may support different method sets and implementations.

### 2.3. Intrinsics can use CPU instructions or runtime stubs

Some intrinsics map fairly directly to a CPU instruction. Others require multiple operations, condition checks, or stub calls.

For example, `System.arraycopy` may use a specialized copy path depending on array type, length, memory region, and write barrier requirements. When copying object references, the JVM must still preserve type checks and required GC barriers. This intrinsic cannot simply be thought of as always issuing a single SIMD copy instruction.

An intrinsic is an internal optimization contract: the JVM is free to choose a fast implementation as long as observable results and behavior conform to the Java API.

## 3. Common intrinsic examples

The list below gives representative examples in common JDK/HotSpot builds. Whether a specific intrinsic exists also depends on the JDK build, compiler, architecture, and CPU features.

| API or operation group | Applicable optimization | Typical hardware dependency |
|---|---|---|
| `System.arraycopy` | Runtime stub or specialized copy path | JVM copy optimizations and architecture |
| `Math.sqrt` | Mapped to CPU square-root operation | Instruction set supporting the operation |
| `Integer.bitCount` | Population count or bit-operation sequence | POPCNT or equivalent instruction |
| `Long.numberOfTrailingZeros` | Count trailing zero bits via suitable instruction | ISA-dependent bit scan/count instruction |
| `CRC32C` | Compute checksum with dedicated instruction or stub | SSE4.2 on some x86 CPUs, CRC extension on ARM |
| AES/GCM in crypto libraries | Accelerate cipher rounds and certain auth steps | AES-NI, VAES, or ARM crypto extensions depending on JDK |
| SHA in crypto libraries | Accelerate hashing steps | SHA extensions if supported by CPU/JVM |
| Certain `String` operations | Comparison, search, or copying via optimized routines | SIMD and encoding/CPU specifics depending on implementation |

### 3.1. Example: System.arraycopy

```java
int[] source = { 2, 4, 6, 8 };
int[] target = new int[source.length];

System.arraycopy(source, 0, target, 0, source.length);
```

This API has clear semantics regarding nulls, indices, length, array types, and overlapping source/target regions. The JVM can select a copy path faster than an ordinary Java loop, yet must still preserve the API's conditions and exceptions.

### 3.2. Example: Integer.bitCount

```java
int flags = 0b1011_0101;
int enabledCount = Integer.bitCount(flags);
```

The method returns the number of 1 bits in the binary representation of the value. If the CPU has a population count instruction and the JVM can use it, the compiler can emit that instruction. Otherwise, the JVM can still use a sequence of bit operations to produce the same result.

### 3.3. Example: CRC32C

```java
import java.util.zip.CRC32C;

public final class ChecksumExample {
    public static long checksum(byte[] data) {
        CRC32C crc = new CRC32C();
        crc.update(data, 0, data.length);
        return crc.getValue();
    }
}
```

On supported environments, the JDK can leverage dedicated CRC instructions. When running on another CPU or a JDK lacking the corresponding acceleration path, the implementation must still return the correct checksum via a fallback path.

When benchmarking checksums, use sufficiently large payloads and measure across multiple sizes. For very short inputs, object creation, method call, and setup overhead can outweigh checksum computation cost.

## 4. How do SIMD and vectorization work?

### 4.1. Scalar execution

In scalar execution, one instruction processes one value at a time:

```java
for (int i = 0; i < length; i++) {
    output[i] = left[i] + right[i];
}
```

Conceptually, the CPU loads two elements sequentially, adds them, and writes the result for each index.

### 4.2. SIMD execution

SIMD stands for **Single Instruction, Multiple Data**. One vector instruction can apply the same operation to multiple data lanes simultaneously.

If a vector has 4 32-bit integer lanes, one vector addition can compute four pairs of elements:

```text
left:   [a0, a1, a2, a3]
right:  [b0, b1, b2, b3]
             vector add
output: [a0+b0, a1+b1, a2+b2, a3+b3]
```

Vector width is typically expressed in bits. A 128-bit vector can hold 4 32-bit lanes or 2 64-bit lanes. With a 256-bit vector, lane count doubles for the same element type. The Vector API works with lanes and vector species instead of requiring programmers to manage hardware registers manually.

SIMD is especially useful when the same operation is performed independently on many elements, such as pixel processing, audio, encryption, checksums, metrics, or numeric arrays.

### 4.3. Vectorization does not speed up every workload

Vectorization may not be beneficial when:

- The loop is too short, making setup overhead larger than saved work.
- Data is not contiguous or memory accesses lack locality.
- Operations depend on results of prior iterations.
- Conditional branches force lanes down different paths.
- The workload is already memory-bandwidth bound.
- Most time is spent in I/O, locks, or other method calls.
- The CPU/JVM lacks support for suitable vector instructions.

SIMD increases elements processed per instruction, yet does not guarantee throughput scales linearly with lane count. Limits can stem from loads/stores, caches, memory bandwidth, dependency chains, CPU frequency, and execution throughput of individual instructions.

## 5. Auto-vectorization in the JIT

### 5.1. Compiler automatically detects independent operations

Auto-vectorization lets programmers write ordinary scalar loops. The JIT analyzes data flow and can recognize operations on independent indices to merge into vector instructions.

Example:

```java
static void multiplyAdd(float[] input, float[] output, float factor, float bias) {
    for (int i = 0; i < input.length; i++) {
        output[i] = input[i] * factor + bias;
    }
}
```

Each iteration reads only `input[i]` and writes `output[i]`. Different iterations do not depend on one another as long as array references and memory regions do not alias in a way that changes outcomes. This is a loop shape with vectorization potential.

HotSpot C2 has the SuperWord optimization to pack independent scalar operations inside a basic block or suitable code region into vector operations. The name and algorithm details are implementation details; not every JVM uses SuperWord.

### 5.2. Favorable conditions for auto-vectorization

The compiler typically vectorizes more easily when:

- The loop has a clear trip count.
- Indices increment steadily and array accesses are sequential.
- Each iteration is independent of other iterations.
- Data types and operations are supported.
- No complex side effects exist inside the loop body.
- Aliasing between input and output is controlled or provably safe.
- Control flow branches are simple.
- The method is hot enough to be optimized by a suitable compiler.

Simple code that expresses invariants clearly and avoids unnecessary side effects usually helps the optimizer analyze better.

### 5.3. Factors that hinder vectorization

Example with dependency:

```java
static void prefixSum(int[] values) {
    for (int i = 1; i < values.length; i++) {
        values[i] += values[i - 1];
    }
}
```

The iteration at index `i` reads the result written in the previous iteration. This is a loop-carried dependency; the compiler cannot arbitrarily compute multiple indices independently in parallel without changing the result.

Other difficult cases:

- Array accesses with irregular strides or non-uniform indices.
- Loops containing method calls the compiler cannot inline/analyze.
- Multiple branches with differing side effects.
- Data dependencies across iterations.
- Aliasing between read and write regions altering values observed by later iterations.
- Small iteration count or a loop body too complex relative to vectorization gain.

Simply using primitive arrays does not mean the JVM will auto-vectorize. You must inspect code shape and actual compiled code.

### 5.4. Reductions and floating-point operations

A reduction combines multiple elements into one result, such as a sum or product:

```java
static long sum(int[] values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

For integers, addition modulo type width is associative under Java overflow rules, though the compiler still needs to handle data types and other conditions accurately.

For floating point, addition is not strictly associative due to rounding. Two groupings of additions can yield different results:

```text
(a + b) + c
a + (b + c)
```

Consequently, vectorizing floating-point reductions can be constrained by the requirement to preserve arithmetic semantics. Do not use relaxed-math flags or reorder operations if the application requires stable, accurate results under its current contract.

## 6. Vector API: explicit vector programming

### 6.1. When to use the Vector API?

Auto-vectorization relies on the JIT's loop-recognition capability. When you need to express vector operations explicitly or want active control over lanes, masks, and species, you can use the Vector API.

The Vector API has been developed in the `jdk.incubator.vector` module across multiple JDK releases; API status and signatures can change depending on the target JDK. It is not a guarantee that every vector operation will always map to a single hardware instruction.

Key concepts:

- **Vector species:** describes element type and vector shape/length.
- **Preferred species:** the vector shape preferred by the runtime on the current platform.
- **Lane:** a single element inside a vector.
- **Mask:** a bitmask enabling/disabling lanes for conditional operations or tail elements.
- **Vector operation:** addition, multiplication, comparison, selection, reduction, and operations supported by the API.

### 6.2. Example adding two float arrays

The following example uses the Vector API on a JDK containing the `jdk.incubator.vector` module:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void add(float[] left, float[] right, float[] output) {
        if (left.length != right.length || left.length != output.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(left.length);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector a = FloatVector.fromArray(SPECIES, left, i);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i);
            FloatVector sum = a.add(b);
            sum.intoArray(output, i);
        }

        for (; i < left.length; i++) {
            output[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        float[] left = { 1f, 2f, 3f, 4f, 5f };
        float[] right = { 10f, 20f, 30f, 40f, 50f };
        float[] output = new float[left.length];

        add(left, right, output);
        System.out.println(java.util.Arrays.toString(output));
    }
}
```

Explanation:

1. `SPECIES_PREFERRED` selects the vector species preferred by the runtime for `float`.
2. `loopBound` calculates the largest limit so the vector loop processes only full-lane chunks.
3. `fromArray` loads a vector from an array.
4. `add` adds corresponding lanes.
5. `intoArray` writes the vector result into output.
6. The final scalar loop handles remaining elements if the array length is not divisible by lane count.

The scalar tail is critical. Never read past the end of an array just to process a full vector. Another option is using masks if the API and operation suit it.

### 6.3. Compiling and running

With a JDK providing the Vector API incubator:

```bash
javac --add-modules jdk.incubator.vector VectorAdd.java
java --add-modules jdk.incubator.vector VectorAdd
```

The example includes `main` for standalone execution; sample output is `[11.0, 22.0, 33.0, 44.0, 55.0]`. Module names and APIs must match the JDK in use. When upgrading JDKs, re-check the Vector API documentation for that version because incubator APIs can change.

### 6.4. Species does not guarantee instruction width

`SPECIES_PREFERRED` indicates the vector shape preferred by the runtime. It is not a promise that every operation turns into a single AVX, NEON, or SVE instruction.

The compiler may:

- Use a suitable vector instruction.
- Split the operation into multiple instructions.
- Use a scalar sequence if the target does not support it.
- Choose a different runtime path to preserve semantics.

The Vector API offers a way to express vectors more portably than assembly, yet performance still depends on the JDK and CPU.

## 7. CPU instruction sets and vector width

### 7.1. x86-64

On x86-64, common instruction set groups include:

| Group | Common vector width | Notes |
|---|---:|---|
| SSE/SSE2 | 128 bits | Broadly supported on modern x86 CPUs |
| AVX/AVX2 | 256 bits | Adds wide vector operations and integer vector operations in AVX2 |
| AVX-512 | 512 bits | Extended instruction set; not present on every CPU and consists of multiple sub-extensions |

You cannot deduce purely from a CPU name that every extension is available. AVX features also depend on operating system support for extended register state and the JVM accurately detecting those capabilities.

### 7.2. ARM

On ARM, common vector groups include:

- **NEON/Advanced SIMD:** fixed-width 128-bit vectors on many ARM platforms.
- **SVE:** Scalable Vector Extension, with implementation-dependent vector length.
- **SVE2:** adds further vector operations on certain CPU generations.

Not every ARM CPU supports the same extensions. An ARM JVM build must detect CPU features accurately and select matching code paths.

### 7.3. Vector width and lane count

Lane count depends on both vector width and data type:

| Vector width | 32-bit lanes | 64-bit lanes |
|---:|---:|---:|
| 128 bits | 4 | 2 |
| 256 bits | 8 | 4 |
| 512 bits | 16 | 8 |

The table illustrates how many elements can pack by size. Actual lane counts supported by the API/ISA also depend on the specific data type and instruction.

### 7.4. Wider vectors are not always faster

Wider vectors can process more lanes per instruction, yet speed does not necessarily scale proportionally. Factors include:

- CPUs have varying throughput across instruction widths.
- Wide vectors can increase register pressure.
- Workloads may be memory-bandwidth bound.
- Some CPUs throttle frequency when executing heavy vector instructions.
- Tail handling and alignment can reduce gains for short arrays.
- The compiler may select a smaller vector width if more suitable.

Do not assume AVX-512 is always faster than AVX2, or that NEON delivers identical performance across chip families.

## 8. How does the JVM decide to use CPU features?

### 8.1. CPU feature detection

When the JVM starts, the runtime can probe CPU capabilities and required operating system conditions. The compiler uses this information to decide which instructions it is allowed to emit.

Relevant factors:

- CPU architecture and instruction set extensions.
- OS support for vector/register state.
- JVM build and compiler backend.
- CPU features exposed by the hypervisor/container.
- Runtime flags that may restrict certain features.
- Homogeneity of CPU cores the process may run on.

An application inside a container may see a different feature set than the host machine if virtualization restricts CPU capabilities. Thus, benchmark results on a developer laptop may not represent a production container.

### 8.2. JDK and JVM implementation

Two JVMs running on the same CPU can choose different code because:

- JDK versions differ.
- HotSpot and other JVM implementations have different compilers and intrinsic sets.
- C1/C2 or compiler tiers differ.
- Compilation threshold and profile configurations differ.
- Some newer intrinsics/Vector API operations are optimized only in newer JDKs.
- Runtime flags or build options differ.

When comparing performance, record `java -version`, JVM vendor, VM flags, CPU model, and runtime environment.

### 8.3. Tiered compilation and profiles

HotSpot typically uses tiered compilation: methods may start in the interpreter, get compiled at a lower tier, and then get recompiled by a more optimizing compiler when sufficiently hot.

This implies:

- Benchmarks that are too short may measure only the interpreter or unoptimized compiled code.
- The same method may run under different compiled code versions over time.
- Input data profiles can affect inlining and vectorization decisions.
- Infrequently called methods may never reach the highest optimization tier.

Warmup is an important requirement when measuring JIT performance. Still, do not artificially stretch warmup just to chase pretty numbers; use workloads and durations representative of the real application.

### 8.4. Flags do not replace understanding the runtime

Final flags can be inspected:

```bash
java -XX:+PrintFlagsFinal -version
```

Some HotSpot builds expose flags related to vectorization or CPU features. Names and availability can change across JDKs. Use diagnostic flags only after checking they exist in the running runtime; do not copy flags from one version into every environment.

Do not force the JVM to use an ISA unsupported by the CPU/OS. The JVM must ensure it never emits illegal instructions on the target environment.

## 9. Correctness: vectorization must preserve semantics

### 9.1. Bounds and tails

Vector loops must ensure every load/store accesses only valid memory regions. For arrays whose length is not divisible by lane count, handle the remainder with a scalar tail or masked operations.

When processing multiple arrays, ensure each array has enough elements. `left.length` does not automatically prove `right.length` or `output.length` are equal.

### 9.2. Aliasing and read/write order

If input and output can point to the same array or overlapping regions, packing multiple iterations into vectors can alter read/write order relative to a scalar loop.

For instance, shifting elements within the same array may require left-to-right or right-to-left ordering. Never assume vector loads/stores are always equivalent if source and destination overlap.

Define the API's aliasing contract clearly. If overlap must be supported, use operations with matching semantics like `System.arraycopy` or implement the proper copy direction.

### 9.3. Integers and overflow

Java `int` and `long` use wraparound integer arithmetic according to type width; addition/subtraction overflow does not automatically throw exceptions. However, division, shifts, and other operations have distinct rules. When moving to the Vector API, verify operations match the desired scalar semantics.

### 9.4. Floating point

Floating-point arithmetic has details requiring attention:

- Rounding after operations.
- NaN and infinities.
- Positive zero and negative zero.
- Operation order in reductions.
- Fused multiply-add can round differently from separate multiply then add.
- Math functions have specified accuracy and special behavior.

Do not assume vector results are always bit-for-bit identical to scalar results when operation order changes or fused operations are used. If the application requires exact contract-defined results, compare outputs, define acceptable tolerances, or preserve corresponding computation order.

### 9.5. Exceptions and side effects

A vector loop must not skip required null checks, bounds behavior, or code side effects. If a scalar implementation calls a method with side effects on every iteration, replacing it with a vector operation may no longer preserve semantics.

Vectorization is best suited to pure, independent data operations with clear input contracts.

## 10. When do intrinsics and vectorization not help?

| Situation | Why it is ineffective | How to handle |
|---|---|---|
| Very short arrays | Setup and tail cost exceed saved work | Measure size thresholds; keep scalar path if appropriate |
| Memory-bandwidth-bound workload | CPU already waits for data from RAM/cache | Improve locality, reduce data read/written |
| Loop has dependencies | Cannot process multiple iterations independently | Redesign algorithm if semantics allow |
| Many differing branches across lanes | SIMD may require masks or extra work | Measure branch distribution and vector implementation |
| Method not hot enough | JIT has not applied high-tier optimizations | Use proper workload warmup |
| CPU lacks ISA | No suitable instruction available | Use fallback; do not force unsupported features |
| I/O or locks are the bottleneck | Vectorizing small math does not change main wait time | Profile entire application and fix the real bottleneck |
| Allocation/setup dominates time | Vector computation accounts for a tiny fraction | Reduce setup, reuse data within proper lifecycle |

Amdahl's law reminds us that speeding up one code segment improves total runtime only proportionally to that segment's share of the entire workload. If vector computation is 5% of request time, accelerating that part dramatically still yields limited overall improvement.

## 11. Observing intrinsics and vector code

### 11.1. Checking JVM and CPU version

Start with:

```bash
java -version
java -XX:+PrintFlagsFinal -version
```

Record CPU model, architecture, and feature flags from the OS or deployment environment. On Linux, inspect `/proc/cpuinfo`; on Windows, use system tools or appropriate CPU diagnostic utilities.

In containers or VMs, verify the features actually visible to the process, not just physical host specs.

### 11.2. Checking compilation and inlining

HotSpot can print compilation details:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

This shows which methods are compiled and which are inlined. It does not directly prove every intrinsic or vector instruction was emitted.

### 11.3. Checking compiler logs

Compilation logging can be enabled on HotSpot:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -jar app.jar
```

Use JITWatch or compatible tools to view compilations, inlining, and some optimization decisions. Log structure and detail vary by JDK/compiler.

### 11.4. Inspecting assembly

To confirm SIMD instructions exist, inspect native assembly of the compiled method. Some environments use `hsdis` with diagnostic flags or JMH `perfasm` to display assembly.

Illustrative command on HotSpot when an appropriate disassembler is installed:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintAssembly -XX:CompileCommand=print,VectorAdd::add -jar app.jar
```

Ability to print assembly depends on the JDK build, `hsdis`, compiler, and version's `CompileCommand` syntax. Output can be massive and alter timing.

When reading assembly, look for vector instructions matching the architecture such as AVX/AVX2/AVX-512 or NEON/SVE instructions. Do not merely search for mnemonics starting with `v`: verify register widths, lane types, loads/stores, the loop body, and the code path actually executed.

### 11.5. JFR and profilers

JFR is useful for viewing runtime context such as execution samples, allocations, GC, and some compilation activity. A CPU profiler helps identify hot methods and time spent in loops.

JFR does not always record a dedicated event stating a method was vectorized. To confirm instruction-level behavior, combine compiler logs, assembly, and benchmarks.

## 12. Benchmarking vectorization fairly

### 12.1. Use JMH for microbenchmarks

JMH helps reduce common biases when measuring JIT code:

- Sufficient warmup so methods pass through needed tiers.
- Multiple measurement iterations and multiple forks.
- Inputs not constant-folded into trivially measurable results.
- Results consumed to prevent dead-code elimination.
- Data sizes representative of the workload.
- Comparing with identical JDK, flags, CPU, and collector.

Do not write your own timing loop with one `System.nanoTime()` call and conclude whether scalar or vector is faster.

### 12.2. Comparing three implementations

A useful benchmark can compare:

1. Clearly written scalar loop.
2. Scalar loop structured favorably for auto-vectorization.
3. Vector API implementation.

Keep data, semantics, output, and aliasing conditions identical. Measure across multiple input sizes, since scalar may win on small arrays while vector wins on large arrays.

### 12.3. Measure multiple metrics

Do not look only at ops/s. Look at:

- Throughput or bytes processed per second.
- Latency and variance.
- CPU utilization.
- Allocation rate if setup creates objects.
- Cache misses and memory bandwidth if supported by the profiler.
- Correctness results and numeric error.
- CPU frequency or thermal throttling effects during long runs.

If a vector benchmark is faster yet the overall application does not improve, the bottleneck may lie elsewhere or real data may differ from the benchmark.

### 12.4. Do not extrapolate conclusions from one CPU

Results on AVX-512 do not represent AVX2, ARM NEON, or SVE machines. If software runs across multiple platforms, benchmark on each target CPU family and check fallbacks.

Especially in cloud, VM, or container environments, exposed CPU features can differ from the host. Save environment metadata alongside benchmark results.

## 13. Practice: comparing a scalar loop and the Vector API

### 13.1. Scalar implementation

```java
public final class ScalarAdd {
    public static void add(float[] left, float[] right, float[] output) {
        if (left.length != right.length || left.length != output.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < left.length; i++) {
            output[i] = left[i] + right[i];
        }
    }
}
```

This is a clear baseline. The JIT may auto-vectorize this loop if the compiler recognizes the operation and suitable conditions hold.

### 13.2. Vector implementation

Use the `VectorAdd` implementation from the Vector API section. Verify:

- All inputs have the same length.
- Tails are handled properly.
- No aliasing violates the contract.
- Results are compared against the scalar baseline.
- The JDK has the required module and operations.

### 13.3. Verifying results

For simple float addition, elements can be compared under the same operation and order. For reductions or fused operations, define an error policy before comparing.

A basic verification test:

```java
static void assertSame(float[] expected, float[] actual) {
    if (expected.length != actual.length) {
        throw new AssertionError("Length mismatch");
    }

    for (int i = 0; i < expected.length; i++) {
        if (Float.floatToIntBits(expected[i])
                != Float.floatToIntBits(actual[i])) {
            throw new AssertionError("Mismatch at index " + i);
        }
    }
}
```

Bitwise tests fit when the contract requires bit-for-bit identical results. If an algorithm changes floating-point operation order, define tolerances and test `NaN`/signed zero according to business requirements.

### 13.4. Measuring across multiple sizes

Use small, medium, and large sizes, including cases not divisible by lane count. Measure warmup separately, run multiple forks, and report results on the exact target CPU/JDK.

If the Vector API is faster only on large arrays, consider dispatching by size when gains are large enough and added logic does not overcomplicate code. Keep thresholds only after stable benchmarks across supported platforms.

## 14. Choosing among intrinsics, auto-vectorization, and Vector API

| Need | Typically suitable choice | What to check |
|---|---|---|
| Use a JDK-optimized operation | Call standard APIs like `System.arraycopy`, `Math.sqrt`, `CRC32C` | Whether JDK/CPU has an intrinsic path; fallback still works |
| Simple, independent scalar loop | Let JIT attempt auto-vectorization | Loop shape, profile, and assembly |
| Explicit control of lanes/masks/operations | Vector API | JDK module/version, species, tail, and portability |
| Cryptographic or checksum semantics | Use standard library APIs | Provider/JDK/CPU acceleration and correctness |
| Code running across multiple CPUs | Keep scalar fallback and measure each platform | CPU feature detection and portable code paths |
| Bottleneck unclear | Profile first | Identify CPU, memory, lock, or I/O bottleneck |

Prefer standard library APIs when they accurately express business intent and have JDK-optimized implementations. Choose the Vector API when explicit vector control is needed or auto-vectorization falls short for the workload. Write custom native code or assembly only for very specific requirements where cross-platform maintenance costs are acceptable.

## 15. Key takeaways

JVM intrinsics, auto-vectorization, and the Vector API are three distinct mechanisms. Intrinsics let the compiler recognize a method and substitute a specialized implementation; auto-vectorization converts independent scalar operations into SIMD; the Vector API describes vector operations explicitly in Java.

Performance depends on CPU instruction set, OS support, JVM implementation, JDK version, compiler tier, runtime profile, and workload. Wider vectors are not always faster; simple loops are not guaranteed to vectorize; a familiar method name is not guaranteed to be an intrinsic on every JVM.

To verify, benchmark with JMH using warmup, multiple forks, and representative inputs; inspect compilation logs, profilers, and assembly when needed. At the same time, preserve bounds, aliasing, overflow, floating-point semantics, and exception behavior. Optimization has value only when results remain correct and metrics show gains in the real deployment environment.
