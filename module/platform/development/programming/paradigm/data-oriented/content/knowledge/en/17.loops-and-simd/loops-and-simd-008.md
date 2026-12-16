# Java Vector API and Compatibility Requirements for the Target JDK

## Learning Objectives

After this lesson, you will be able to:

- Explain how the **Java Vector API** differs from scalar loops, JIT auto-vectorization, and the Stream API.
- Understand the role of the **jdk.incubator.vector** module, its **incubator** status, and compatibility risks across JDK versions.
- Verify the JDK used at compile, run, test, and deployment stages; configure **--add-modules** accurately.
- Write a **float[]** array transformation using **FloatVector**, **VectorSpecies**, and safe remainder (tail) handling.
- Use **VectorMask** where appropriate, while knowing when a scalar loop suffices for the remainder.
- Separate domain logic from SIMD kernels, retain a **scalar fallback**, and test outputs including floating-point precision.
- Analyze when SoA, memory locality, ECS, and batching help SIMD, and when memory bandwidth becomes the limit.
- Plan JDK compatibility around your target environment instead of assuming code runs on every version or CPU.

This lesson belongs to the **Loops and SIMD** chapter of **DATA_ORIENTED_PROGRAMMING**. In this module, data-oriented design means expressing explicit data contracts, minimizing unexpected mutable state, and separating processing from storage models. The Vector API is an execution tool for appropriately organized numeric data; it never replaces clear contracts, ownership, or benchmarking.

## 1. From Scalar Loops to Multi-Element Steps

Suppose a simulation updates the x-coordinate of N entities:

\[
x_i' = x_i + v_i \times \Delta t,\qquad 0 \le i < N.
\]

With a scalar loop in Java:

~~~java
static void advanceScalar(float[] x, float[] velocity, float dt) {
    if (x.length != velocity.length) {
        throw new IllegalArgumentException("Arrays must have equal length");
    }
    for (int i = 0; i < x.length; i++) {
        x[i] = x[i] + velocity[i] * dt;
    }
}
~~~

Semantically, each iteration reads one element of `x` and `velocity`, multiplies/adds, and writes `x`. Modern CPUs have **vector registers** and execution units capable of applying the same operation across multiple data lanes in one machine instruction.

~~~text
Scalar (logical description):

  x[0] + v[0] * dt  -> x'[0]
  x[1] + v[1] * dt  -> x'[1]
  x[2] + v[2] * dt  -> x'[2]
  x[3] + v[3] * dt  -> x'[3]

Vector (logical description):

  X = [x0, x1, x2, x3]
  V = [v0, v1, v2, v3]
  D = [dt, dt, dt, dt]
  X' = X + V * D
~~~

The four-lane vector example is illustrative only. Actual lane count depends on element type, **VectorSpecies** choice, JDK version, JVM, and hardware.

### 1.1. SIMD Differs from Multithreaded Parallelism

**SIMD (Single Instruction, Multiple Data)** exploits performing one similar operation across multiple data elements. **Multithreading** uses multiple threads, potentially across multiple cores, with its own scheduling and synchronization costs.

A SIMD loop can run on a single thread. Conversely, a multithreaded program can still process elements scalarly. The two techniques combine well, yet are not synonymous.

### 1.2. Vector API Differs from Java Stream API

**java.util.stream.Stream** expresses **map/filter/reduce** pipelines at an element-API level. It does not guarantee operations compile into SIMD instructions.

**jdk.incubator.vector** supplies vector value types and per-lane operations, letting programmers explicitly express loading, computing, and storing multiple values together.

For many simple loops, the JIT can already **auto-vectorize** without the Vector API. Always measure a **JIT-optimized scalar loop** as your baseline before assuming the Vector API is faster.

## 2. API Status and JDK Compatibility Principles

The single most important rule of this lesson: **never treat the Java Vector API as a standard stable API across all JDKs simply because it uses ordinary Java syntax**.

In **JDK 17**, the Vector API is distributed as an **incubating API** inside module:

~~~text
jdk.incubator.vector
~~~

Commonly used types in examples include:

- **jdk.incubator.vector.FloatVector**
- **jdk.incubator.vector.IntVector**
- **jdk.incubator.vector.VectorSpecies**
- **jdk.incubator.vector.VectorMask**
- **jdk.incubator.vector.VectorOperators**

**Incubator** means the API was introduced into the JDK to gather feedback and evolve. **API names, methods, behavior, or even existence in another JDK release can change**; it carries no backward-compatibility guarantee like finalized Java SE APIs.

Consequently, project compatibility goals should be stated as:

> "The application is compiled, tested, and released against the exact set of JDK versions providing the `jdk.incubator.vector` module and APIs used; a scalar path exists where environments lack support."

Never state broadly "works on Java 17 and above" unless you actually verified each target JDK.

### 2.1. Incubator Is Not a Preview Feature

Two easily confused mechanisms:

| Mechanism | Purpose | Typical usage |
|---|---|---|
| **Incubating module** | Experimental API in a separate module | Enable with **--add-modules jdk.incubator.vector** on classpath |
| **Preview language/VM feature** | Experimental language or VM feature | Use **--enable-preview** with matching compile/run flags |

In this lesson's JDK 17 Vector API examples, **--add-modules** is the directly relevant requirement. **--enable-preview does not replace --add-modules** and does not make an incubator module available.

Do not add **--enable-preview** solely for the Vector API if your program uses no preview features.

### 2.2. Variables to Lock Down Before Coding

| Condition | Verification question |
|---|---|
| JDK version | Is it an exact project-supported JDK release? |
| JDK vendor/distribution | Does the distribution include the desired module? |
| Incubator API | Do the example's class/method names exist in that exact release? |
| JVM runtime | Does the runtime have the same module capabilities as compile time? |
| Hardware | Which vector types and lane widths yield real benefits? |
| Build tools | Are module flags passed to compiler, test runner, and app? |
| Production environment | Do stripped images/containers/runtimes retain the module? |
| Maintainability | Are there regression tests and a scalar path? |

**Never infer the real JDK version from a course name or directory name.** In an active repository, confirm the JDK from the configured toolchain and runtime environment.

## 3. Verifying the JDK and Module Before Compiling

These commands identify the JDK invoked from a terminal:

~~~text
javac -version
java -version
java --list-modules
~~~

In the module list, look for exact name **jdk.incubator.vector**. Inspect details if present:

~~~text
java --describe-module jdk.incubator.vector
~~~

If the module is missing, **do not guess** that another JVM flag will install it. Switch to an appropriate JDK, adjust runtime image configuration, or choose the scalar path.

### 3.1. Avoid Running `javac` and `java` from Two Different JDKs

One machine can have multiple JDKs installed. For instance:

~~~text
Terminal / IDE / CI
  |
  +--> javac from JDK A
  +--> java from JDK B
  +--> test runner from JDK C
~~~

If two JDKs carry different incubator API versions, code can compile yet fail to link or run elsewhere. **Check both compiler and runtime**, not just your dev box.

In practice, pin a **JDK toolchain** for the project, record CI and container JDK vendors/versions, and test across all declared supported runtimes.

### 3.2. Scope of Examples in This Lesson

Complete snippets below use APIs present in **JDK 17**. Their purpose is demonstrating coding style and module configuration for one baseline release.

For any other JDK, consult its API docs and re-run compilation, tests, and benchmarks. **Do not treat JDK 17 snippets as proof of compatibility with future JDK releases.**

## 4. Complete Java 17 Example with `FloatVector`

We write a program comparing:

1. A **scalar** function updating position arrays.
2. A **vector** function updating the same data via **FloatVector**.
3. A result check confirming logic stays unchanged.

Sample file named **VectorMotionDemo.java**:

~~~java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorMotionDemo {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void advanceScalar(float[] x, float[] velocity, float dt) {
        if (x.length != velocity.length) {
            throw new IllegalArgumentException("Lengths do not match");
        }
        for (int i = 0; i < x.length; i++) {
            x[i] = x[i] + velocity[i] * dt;
        }
    }

    static void advanceVector(float[] x, float[] velocity, float dt) {
        if (x.length != velocity.length) {
            throw new IllegalArgumentException("Lengths do not match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(x.length);
        int lanes = SPECIES.length();

        // Process full-vector chunks.
        for (; i < upperBound; i += lanes) {
            FloatVector px = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vx =
                FloatVector.fromArray(SPECIES, velocity, i);
            FloatVector next = px.add(vx.mul(dt));
            next.intoArray(x, i);
        }

        // Process remainder elements shorter than one vector.
        for (; i < x.length; i++) {
            x[i] = x[i] + velocity[i] * dt;
        }
    }

    public static void main(String[] args) {
        float[] position = {
            1.0f, 2.0f, 3.0f, 4.0f, 5.0f,
            6.0f, 7.0f, 8.0f, 9.0f
        };
        float[] velocity = {
            0.5f, 1.0f, 1.5f, 2.0f, 2.5f,
            3.0f, 3.5f, 4.0f, 4.5f
        };
        float dt = 0.5f;

        float[] expected = position.clone();
        float[] actual = position.clone();
        advanceScalar(expected, velocity, dt);
        advanceVector(actual, velocity, dt);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Results do not match");
        }
        System.out.println("Lane count: " + SPECIES.length());
        System.out.println("Result: " + Arrays.toString(actual));
    }
}
~~~

**Note on comparison:** sample data uses exact binary-representable decimals and simple math, so **Arrays.equals** fits this demo. For arbitrary floats and complex kernels, define tolerance, NaN, signed zero, and determinism policies before picking comparisons.

### 4.1. Compiling on the Selected JDK

Place the source file in a working folder and run:

~~~text
javac --add-modules jdk.incubator.vector VectorMotionDemo.java
~~~

### 4.2. Running the Program

~~~text
java --add-modules jdk.incubator.vector VectorMotionDemo
~~~

Both **javac** and **java** must see the incubator module on this classpath setup. During compile or run, the JDK may print a warning about using an incubating module; that warning does not mean vector operations failed.

If the module is missing or API names mismatch your chosen JDK, verify **JDK version, available modules, toolchain paths, and source compatibility**, rather than trying random unrelated JVM flags.

### 4.3. Why Choose `SPECIES_PREFERRED`?

**FloatVector.SPECIES_PREFERRED** describes the JVM's preferred vector shape for **float** on the current runtime platform. It keeps code from hard-coding a fixed vector width.

~~~text
Illustrative examples:

128 bits / float32 = 4 lanes
256 bits / float32 = 8 lanes
512 bits / float32 = 16 lanes
~~~

That is only bit-width division, not a guarantee the machine uses those widths or achieves proportional speedups. Actual lane count comes from **SPECIES.length()**.

Larger vector sizes are not always better. RAM bandwidth, data-transfer costs, CPU architecture, frequency scaling policies, or other constraints can dominate. Measure on the target machine.

## 5. Reading the Vector Loop Closely: Load, Compute, Store

Three key operations:

~~~java
FloatVector px = FloatVector.fromArray(SPECIES, x, i);
FloatVector vx = FloatVector.fromArray(SPECIES, velocity, i);
px.add(vx.mul(dt)).intoArray(x, i);
~~~

**FloatVector.fromArray** loads lanes from a contiguous Java array region. **vx.mul(dt)** multiplies each velocity lane by shared scalar `dt`; **px.add(...)** adds corresponding lanes; **intoArray** writes lanes back to the position array.

In a vector loop, data usually follows two steps:

1. Group elements of **the same type and operation**.
2. Load each full-lane group into a **vector**, compute, and store results.

This aligns with **Structure of Arrays (SoA)**. Separating position, velocity, and other columns lets kernels read only needed fields.

### 5.1. Why Check Array Lengths Before the Loop?

Inputs **x** and **velocity** must describe the same entity set in matching order. If one array has 1,000 elements and the other 999, loading a full vector at the end can go out of bounds or update the wrong entity.

For full SoA, beyond lengths you must maintain the invariant that **x[i] and velocity[i] belong to the same ID**. Java Vector API cannot detect two equal-length arrays whose keys got desynchronized.

### 5.2. Never Equate Vector API with Thread Safety

In the example, array **x** is mutated in place. If another thread reads `x` during updates, it can observe half-updated state.

Never treat a multi-lane vector write as an **atomic transaction** over the whole array. When consistent snapshots are required, use separate output buffers, phase boundaries, or proper synchronization/publishing mechanisms.

## 6. Remainders (Tail): N Is Not Always Divisible by Lane Count

If an array has N elements and the species has L lanes, elements handled by full vectors are:

\[
\mathrm{upperBound}=\left\lfloor\frac{N}{L}\right\rfloor L.
\]

Remainder size is:

\[
r=N-\mathrm{upperBound},\qquad 0\le r<L.
\]

Example N = 10 and L = 4:

~~~text
Vector 0: elements 0..3
Vector 1: elements 4..7
Tail:     elements 8..9
~~~

**SPECIES.loopBound(N)** computes the boundary before the remainder to avoid loading a full vector past array bounds.

### 6.1. Simple Way: Scalar Loop for the Tail

~~~java
int upper = SPECIES.loopBound(x.length);
int i = 0;

for (; i < upper; i += SPECIES.length()) {
    // Load, transform, and store one full vector.
}

for (; i < x.length; ++i) {
    x[i] += velocity[i] * dt;
}
~~~

This is easy to verify and a solid starting point. For very small arrays, the entire computation simply runs through the scalar tail loop; results remain correct.

### 6.2. Alternative: Using `VectorMask`

The API also offers lane masks so only valid lanes load/store. Illustrative JDK 17 example:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

static void advanceMasked(
    float[] x,
    float[] velocity,
    float dt
) {
    if (x.length != velocity.length) {
        throw new IllegalArgumentException("Lengths do not match");
    }

    VectorSpecies<Float> species =
        FloatVector.SPECIES_PREFERRED;
    int lanes = species.length();

    for (int i = 0; i < x.length; i += lanes) {
        VectorMask<Float> mask =
            species.indexInRange(i, x.length);
        FloatVector px =
            FloatVector.fromArray(species, x, i, mask);
        FloatVector vx =
            FloatVector.fromArray(species, velocity, i, mask);
        px.add(vx.mul(dt)).intoArray(x, i, mask);
    }
}
~~~

Masked-off lanes are skipped per the masked load/store contract. **Never use an unmasked load at the final index if fewer than `lanes` elements remain.**

**Comparing both:** scalar tails are simple and avoid mask load/store at the end; masked loops keep vector-style execution through array end. Which is faster depends on machine, data size, and JIT; masked loops are not guaranteed faster.

### 6.3. Elements Excluded by Business Conditions

A boundary tail mask differs from a **business rule mask**, such as updating only active entities. Distinguish:

- **Boundary mask:** whether a lane index lies within array bounds.
- **Business mask:** whether the element is permitted to update.

When both exist, stored lanes must satisfy **both**. Another option is isolating active entities into a separate region so the compute loop stays branch-free, though active-group maintenance costs must be measured.

## 7. Floating-Point Contracts: SIMD Must Preserve Semantics

Vector operations must still satisfy the program's arithmetic rules. Issues to consider:

### 7.1. Rounding Error and Evaluation Order

For floating-point numbers, operations are not always bit-associative:

\[
(a+b)+c \ne a+(b+c)
\]

for certain values and rounding steps. A vector sum typically accumulates per-lane totals and merges them; results can differ from left-to-right scalar addition.

For **x + v × dt**, a compiler or API might emit a **fused multiply-add** under certain conditions, causing rounding differences compared to separate multiply then add. If bit-for-bit results are required, check exact operations and compilation modes used.

### 7.2. NaN, Infinity, and Signed Zero

Floating-point data may include:

- **NaN** (Not a Number).
- **+Infinity**, **-Infinity**.
- **+0.0** and **-0.0**.

Determine whether inputs allow these values. If not, validate at boundaries; if yes, test comparisons, reductions, and expected results per your arithmetic standard.

Never rely solely on simple **==** comparisons for all float kernel tests; NaN does not equal itself under standard floating-point comparisons.

### 7.3. Absolute and Relative Tolerances

When error tolerance is permitted, a check policy might be:

\[
|a-b| \le \epsilon_{\mathrm{abs}}
        + \epsilon_{\mathrm{rel}}\max(|a|,|b|).
\]

This formula works well for finite results within known ranges. **NaN, infinity, and signed zero require explicit rules**; never silently treat special values as equivalent.

### 7.4. Do Not Alter Reductions Uncontrolledly

A large sum kernel can give different answers when split across vectors, threads, or chunks. That is not necessarily a bug if contracts allow tolerance, yet it is a bug if exact sequential reproducibility is mandated.

In financial problems, using integers in smallest currency units or proper decimal types matters far more than forcing computations into float vectors.

## 8. Memory Layout: When Can the Vector API Deliver Gains?

### 8.1. Contiguous Primitive Arrays Outperform Scattered Object Graphs

The Vector API works well with homogeneous numeric data loaded/stored across lanes. Example:

~~~java
float[] x;
float[] y;
float[] vx;
float[] vy;
~~~

In an **AoS (Array of Structures)** system:

~~~text
Entity 0: [x0 | y0 | vx0 | vy0 | name0 | ...]
Entity 1: [x1 | y1 | vx1 | vy1 | name1 | ...]
Entity 2: [x2 | y2 | vx2 | vy2 | name2 | ...]
~~~

reading consecutive `x` values may stride across wide records or perform gathers. If fields live in separate heap objects, extra pointer indirection hurts cache locality.

In **SoA (Structure of Arrays)**:

~~~text
x:  [x0 x1 x2 x3 ...]
y:  [y0 y1 y2 y3 ...]
vx: [v0 v1 v2 v3 ...]
vy: [w0 w1 w2 w3 ...]
~~~

the movement kernel touches only `x/y/vx/vy`, skipping unused text or metadata fields. This is a major reason DOP cares about **access patterns**, not just class counts.

### 8.2. SoA Carries Management Costs

When columns are stored separately, enforce invariants:

- All columns share equal element counts or explicit mappings.
- Same indices represent the same entity.
- Insertions/deletions update all related columns and ID indices.
- Sorting/compacting/moving chunks updates entity-ID-to-slot mappings.

For APIs shared across systems, encapsulate structural mutations and enforce invariants at boundaries rather than scattering per-array edits everywhere.

### 8.3. Avoid Converting to SoA Before Every Call If Unnecessary

A system taking objects, converting to SoA, running one vector kernel, and converting back every frame can spend heavily on allocation/copying. Measure **the entire pipeline**, including layout conversion.

SoA pays off more clearly when kept as the primary representation across many processing passes, or when conversion cost amortizes over many calculations.

## 9. ECS, Chunks, and Update Boundaries

In an **Entity-Component-System (ECS)**:

- **Entity** is typically an ID.
- **Component** is data, such as Position or Velocity.
- **System** processes entities matching required components.

A MovementSystem can receive chunks containing Position and Velocity and apply the same kernel over each chunk's numeric arrays:

~~~text
Archetype Position + Velocity:

  Chunk 0: Position[] + Velocity[]
  Chunk 1: Position[] + Velocity[]
  Chunk 2: Position[] + Velocity[]

MovementSystem:
  for each matching chunk:
      apply vector kernel to numeric arrays
~~~

Potential benefits:

- Fewer per-entity component lookups.
- Similar data kept adjacent.
- Uniform inputs for vector kernels.
- Chunk-level work splitting when parallelizing.

However, **not all ECS designs use archetypes/chunks**, and not all component accesses are contiguous. Some ECS designs use sparse sets, index tables, or other layouts; check your concrete implementation.

### 9.1. Chunk Size and Vector Species

If a chunk holds N elements, a kernel can process:

\[
\left\lfloor\frac{N}{L}\right\rfloor
\]

full vectors of L lanes each, plus the remainder. Chunk sizes need not be exact multiples of L if tail handling exists.

Tiny chunks make kernel-call overhead relatively high; huge chunks push working sets out of cache. Size chunks from real data, cache behavior, worker counts, and ECS maintenance costs.

### 9.2. Concurrent Reads and Double Buffering

One system may write position arrays while another reads stable same-frame state. Establish a clear strategy:

~~~text
Frame R:   read buffer A
           write buffer B

After B finishes writing and no unauthorized readers remain:
           publish B

Frame R+1: read new version
~~~

Reference swapping alone does not guarantee memory safety; synchronization is required so readers never see partial writes or recycled buffers.

Data-Oriented Programming does not ban in-place updates. It demands **write ownership and publish timing be expressed explicitly**.

## 10. Design Pattern: Scalar and Vector Kernels Sharing One Contract

One way to limit exposure to incubating APIs is keeping domain logic independent of execution mechanics:

~~~java
interface MotionKernel {
    void advance(float[] position, float[] velocity, float dt);
}

final class ScalarMotionKernel implements MotionKernel {
    @Override
    public void advance(float[] position, float[] velocity, float dt) {
        if (position.length != velocity.length) {
            throw new IllegalArgumentException("Lengths do not match");
        }
        for (int i = 0; i < position.length; i++) {
            position[i] += velocity[i] * dt;
        }
    }
}
~~~

The vector path can be another implementation, e.g., **VectorMotionKernel**, using FloatVector for the same logical transform.

~~~text
Business/data layer
       |
       v
   MotionKernel interface
       |
       +--> ScalarMotionKernel (no incubator module dependency)
       |
       +--> VectorMotionKernel (requires matching JDK + module)
~~~

**Important:** merely placing two classes side by side **does not guarantee fallback** on runtimes lacking the module. If an artifact forces early linking of VectorMotionKernel, the JVM can still fail with linkage or module-resolution errors.

Practical deployment setups may:

- Keep scalar implementations in a base module/artifact with zero Vector API dependency.
- Place vector implementations in an **optional artifact or source set** tied to the target JDK.
- Load/instantiate the vector implementation only after confirming module availability and runtime compatibility.
- Explicitly test running **scalar-only** on runtimes without the incubator module.

If all environments are tightly controlled and run one JDK with the Vector API, everything can live in one module; in that case document the JDK dependency as a formal deployment requirement.

### 10.1. Verifying Outputs with a Shared Test Suite

Implementations sharing a contract should share tests:

1. Empty array.
2. Single element.
3. Array shorter than lane count.
4. Array equal to lane count.
5. Array one element longer than lane count.
6. Array length not divisible by lane count.
7. Mismatched array lengths.
8. Negative, zero, tiny, and huge values.
9. NaN/infinity if permitted by contract.
10. Comparing outputs and verifying non-mutated input states.

The goal is ensuring optimizations never alter business behavior or memory assumptions.

## 11. Project, IDE, and CI Configuration

Running directly from terminal is simplest, yet real applications build and test via build tools and IDEs.

### 11.1. Classpath vs. Module Path

For JDK 17 classpath runs, use:

~~~text
javac --add-modules jdk.incubator.vector VectorMotionDemo.java
java  --add-modules jdk.incubator.vector VectorMotionDemo
~~~

For modular Java apps with **module-info.java**, the app module can declare:

~~~java
module example.motion {
    requires jdk.incubator.vector;
}
~~~

In modular builds, how compilers/runtimes resolve dependent modules also depends on module paths and launch commands. Verify the **actual module graph** rather than copying classpath flags blindly and assuming module-path setups behave identically.

### 11.2. Compile Flags Do Not Automatically Propagate to Test/Run

Stages often run independently:

~~~text
IDE compile  ->  unit tests  ->  integration tests  ->  package  -> production
      |               |                |                  |
   pick JDK        pick JDK         pick JDK           pick JDK
   & modules       & JVM args       & JVM args         & modules
~~~

If the IDE resolves **FloatVector** imports yet the test runner omits the module flag, tests still fail. Similarly, a minimal JRE/container image lacking the module fails to start even after CI builds pass.

Verify separately:

- JDK used to **compile**.
- JDK and JVM args for **unit tests**.
- JDK and JVM args for **integration tests/benchmarks**.
- Runtime image and launch command in **production**.

### 11.3. Gradle/Maven and Java Toolchains

In Gradle or Maven projects, pin a **fixed JDK version or verified range**, passing module flags to the exact compile, test, and run tasks.

Task names and DSL syntax depend on build-tool versions, plugins, and project layout. Never claim a single Groovy/Kotlin DSL/Maven snippet works in every repository without inspecting the actual toolchain.

For this lesson, the key rule is **checking the build pipeline**, rather than blindly modifying unrelated configs or running commands against unspecified projects.

### 11.4. Be Careful with `--release`

**javac --release** helps when compiling against guaranteed Java SE APIs of a target version. However, **incubating APIs do not carry the compatibility guarantees of finalized Java SE APIs**.

Do not pass **--release 17** on a newer JDK build and assume it exposes exact JDK 17 Vector APIs or guarantees execution on every JDK 17. Check real module visibility and API signatures in your compile setup; otherwise compile directly with the verified target JDK.

### 11.5. Stripped Runtime Images

Applications are often packaged with custom runtime images built from minimal modules. If an image excludes the Vector API module, launch flags cannot conjure it into existence.

Inspect modules bundled into the image. If vectorization is optional, test the scalar path on an image built without the incubator module.

## 12. Software and Hardware Compatibility Are Different Questions

A program can achieve:

1. **Source compatibility:** compiles against existing API names and signatures.
2. **Runtime compatibility:** links and runs with the module in the deployed JVM.
3. **Architectural compatibility:** executes correctly on the target CPU or system.
4. **Performance benefit:** beats baseline for concrete data and hardware.

These four are not equivalent. Having the module and running without errors neither proves hardware SIMD instructions executed nor proves it outperformed a JIT-vectorized scalar loop.

### 12.1. `VectorSpecies` Is Not a Hardware Promise

**SPECIES_PREFERRED** picks a runtime-preferred species for the element type. Actual speed still depends on the JVM backend, CPU, operator availability, and memory access paths.

Running the same code across two machines with different vector widths changes loop counts and tail sizes. Therefore **never write business logic depending on a constant lane count of 4 or 8** when using `SPECIES_PREFERRED`.

### 12.2. Breaking Changes Across JDK Upgrades

When upgrading JDKs, expect potential changes in:

- Incubator API names or behavior.
- Specific operators, overloads, or backend lowering.
- Module lifecycle status.
- JIT optimizers or codegen changing performance.

Upgrade checklists must include **recompiling, correctness tests, runtime module checks, benchmarks, and fallback checks**, even if application logic didn't change.

### 12.3. Never Turn CPU Details Into Business Rules

Vector width is an implementation detail. Domain contracts should state:

> "Update all N valid entities, preserving order and identity."

Never state:

> "Update entities in groups of eight and ignore trailing elements fewer than eight."

Remainders and species belong inside kernels; they must never alter data semantics.

## 13. Arithmetic Intensity, Bandwidth, and Speed Limits

A loop over large float arrays can do fewer arithmetic ops than bytes read/written:

~~~text
Per element in the simple model:

  read x:        ~4 bytes
  read velocity: ~4 bytes
  write x:       ~4 bytes
  math:          one multiply, one add
~~~

This is a **minimum logical traffic model**; actual DRAM bytes depend on cache lines, write allocation, cache reuse, and memory hardware. For small cache-resident arrays, limits can look completely different.

### 13.1. Compute-Bound vs. Memory-Bound

- **Compute-bound:** arithmetic/instruction throughput is the dominant limit; SIMD can help when ops match.
- **Bandwidth-bound:** data cannot reach the CPU fast enough; reducing byte traffic, improving cache reuse, or adjusting layout matters more.
- **Latency-bound:** dependent accesses such as pointer chasing stall waiting for each address.

When a scalar loop already saturates memory bandwidth, the Vector API may bring little benefit. That does not mean SIMD is useless—only that **the current bottleneck** is not compute.

### 13.2. Necessary Measurements

When comparing scalar and vector, measure:

- Throughput in elements/second.
- Batch processing time and end-to-end time.
- Working sets smaller than, near, and larger than cache.
- CPU utilization, cache misses, and memory bandwidth when supported by tools.
- Allocation, GC, and layout conversion costs.
- p50/p95/p99 latency for services.
- Resource usage under multi-thread execution.

If vectors speed up the loop yet force `AoS → SoA → AoS` conversion on every call, net benefit may be negative.

## 14. Benchmarking Java Vector API Properly

Printing elapsed time around a single loop pass is rarely valid on the JVM. The JIT needs warmup; runtimes eliminate unused computations; memory and GC add noise.

A sound process:

1. **Validate outputs:** run identical data through scalar and vector, verify per contract.
2. **Warmup:** run enough iterations for the JVM to optimize hot code.
3. **Representative data:** match production lengths, value distributions, active ratios, and storage layouts.
4. **Consume outputs:** ensure computations are not dead-code eliminated.
5. **Fair conditions:** identical JDK, JVM args, CPU, and threading policy.
6. **Measure both kernel and pipeline:** isolated kernels are informative, yet include prep and publish costs.
7. **Check variance:** repeat runs and report spread instead of trusting a single number.

**JMH (Java Microbenchmark Harness)** is standard for JVM microbenchmarks; use a harness providing proper warmup, forks, and dead-code prevention. JMH does not prove correctness; keep separate correctness tests.

### 14.1. Common Benchmark Pitfalls

- Measuring tiny arrays when production handles millions.
- Reading cache-hot benchmark arrays when production hits cold RAM.
- Running scalar on a different JDK than vector.
- Measuring vector post-warmup vs. scalar pre-warmup.
- Allocating and populating arrays inside the timed region when measuring only the kernel.
- Omitting layout conversion costs when production pays them.
- Hard-coding lane count in benchmarks while using `SPECIES_PREFERRED` in production.
- Reporting only average throughput while ignoring p99 latency or peak memory.

### 14.2. Clear Result Reporting Format

| Metric | Scalar | Vector API | Notes |
|---|---:|---:|---|
| JDK/runtime | record version | same version | Never mix toolchains |
| Array of N elements | N | N | Identical data |
| Kernel time | measure | measure | Post-warmup |
| Layout prep time | measure | measure | Crucial if converting |
| Total time | measure | measure | Decision criterion |
| Peak memory | measure | measure | Watch intermediate buffers |
| Output correct? | baseline | vs. baseline | Include tails and edge values |

Never invent placeholder benchmark numbers and present them as real measurements. Reliable conclusions tie directly to a specific JDK/CPU environment and workload.

## 15. Compatibility Strategies When Supporting Multiple JDKs

Consider three strategies.

### 15.1. Standardize on One Verified JDK

If your team controls all servers and containers, pin a JDK release with the needed Vector API module, document deployment requirements, configure compile/test/run uniformly, and test upgrades before switching versions.

**Pros:** straightforward testing and optimization management. **Cons:** tight coupling to incubator APIs and JDK upgrade cycles.

### 15.2. Scalar Baseline Everywhere, Conditional Vector Optimization

Keep scalar kernels on stable Java APIs and isolate vector kernels in an optional component as shown earlier.

**Pros:** supports runtimes without the incubator module. **Cons:** extra packaging, tests, and module configuration; must avoid loading vector classes when the module is absent.

### 15.3. Rely on Auto-Vectorization Where Appropriate

For very simple numeric loops, the JIT may auto-vectorize without direct incubator API dependencies. However, not all loops auto-vectorize, and behavior varies across JDKs/CPUs.

**Pros:** simpler API surface. **Cons:** less direct control over vector operations and species selection.

### 15.4. Decision Comparison

| Project condition | First direction to consider |
|---|---|
| Can pin a single JDK/runtime | Try Vector API and measure |
| Multiple JDKs, limited control over runtime | Scalar or auto-vectorization baseline |
| Compute-heavy numeric kernel with contiguous data | Benchmark vector kernel on target runtime |
| Data in scattered object graphs | Address layout/locality first |
| Program bound by I/O or network | Optimize pipeline/I/O before SIMD |
| Business requires bit-for-bit results | Check arithmetic semantics and order before changing kernels |

Never choose Vector API just because "the JDK has the module so it must be faster." Adopt it when a hot kernel matters, arithmetic contracts fit, and deployment runtimes are controlled.

## 16. Common Pitfalls

### 16.1. Forgetting `--add-modules` at Runtime

Compiling successfully does not mean the runtime resolves the incubator module. Verify `javac`, test runners, and production `java` invocations—not just the IDE.

### 16.2. Using `--enable-preview` Instead of `--add-modules`

Preview features and incubating modules are separate mechanisms. JDK 17's Vector API uses module **jdk.incubator.vector** and requires resolving that module properly.

### 16.3. Compiling with One JDK and Running on Another

Incubator APIs can change across releases. Compile-time success does not guarantee binary or runtime compatibility.

### 16.4. Hard-Coding Lane Count While Using `SPECIES_PREFERRED`

Different machines prefer different species. Always query **SPECIES.length()** and handle the tail; never drop trailing elements.

### 16.5. Loading a Vector Past Array Bounds

If N is not divisible by L and code loads a final full vector anyway, bounds errors occur. Use **loopBound + scalar tail** or **masked loads/stores**.

### 16.6. Equal-Length SoA Columns with Misaligned IDs

Arithmetic stays valid while business logic corrupts if `x[i]` and `velocity[i]` refer to different entities. Guard insertions, deletions, sorting, and ID mappings.

### 16.7. Treating Vector API as Synchronization

The Vector API does not create atomic transactions over arrays. If other readers exist, enforce ownership and publish boundaries.

### 16.8. Assuming Every CPU Executes Vectors Identically

Preferred widths, JIT backends, and hardware capabilities differ. A runtime may run correctly yet show zero speedup over scalar.

### 16.9. Testing Floats Without Edge-Case Policies

Reductions, FMA, NaN, or signed zero can create differences. Test contracts must specify tolerances and special values.

### 16.10. Benchmarking Only the Kernel While Omitting Layout Conversion

A system packing/unpacking objects on every call can lose all vector kernel gains. Measure end-to-end.

## 17. Safe Adoption Workflow in a Project

1. **Pin target JDK:** record version, vendor, and production environment.
2. **Check modules:** run `java --list-modules` or `--describe-module`.
3. **Write scalar baseline:** simple, incubator-free, thoroughly tested.
4. **Clarify contracts:** IDs, order, lengths, missing states, tolerances, write ownership.
5. **Select hot data:** consider contiguous primitive arrays or SoA where justified.
6. **Write vector kernel:** use species instead of hard-coded lane constants.
7. **Handle tails:** `loopBound + scalar` or masks.
8. **Configure entire pipeline:** compiler, IDE, test runner, packaging, runtime image.
9. **Test varied sizes:** especially below, equal to, and indivisible by lane count.
10. **Measure performance:** JMH/profiler on target hardware, checking bandwidth and allocation.
11. **Verify fallbacks:** environments without the module or without measured gains.
12. **On JDK upgrades:** recompile, re-test, and re-benchmark before release.

**Semantic correctness** must be proven first. **Faster execution** can be concluded only from measurements in the concrete environment.

## 18. Practice Exercises

### Exercise 1. Why Must You Identify the JDK?

A team develops on JDK 17 but packages the app for an unverified runtime, assuming adding **--add-modules jdk.incubator.vector** is enough.

**Question:** what assumptions might fail and what must be checked?

**Hint:** the runtime might lack the module or carry a different incubator API. Check `java/javac` versions, runtime modules, images, and compile/test on the actual supported JDK.

### Exercise 2. Incubator vs. Preview

A developer adds **--enable-preview** yet still hits errors importing **FloatVector**.

**Question:** what should they check first?

**Hint:** verify **jdk.incubator.vector** exists and is resolved via **--add-modules** in the appropriate classpath/module setup. Preview flags do not enable incubator modules.

### Exercise 3. Computing Remainders

An array has **N = 29** elements and `VectorSpecies` has **L = 8** lanes.

**Question:** how many full vectors, what is `upperBound`, and how many scalar remainder elements remain?

**Answer:** \(\lfloor29/8\rfloor=3\) full vectors, **upperBound = 24**, and **5** trailing elements.

### Exercise 4. Failure Scope When Tail Handling Is Missing

A kernel runs only a vector loop up to **SPECIES.loopBound(N)** with no tail loop or mask.

**Question:** when are results wrong?

**Hint:** whenever N is not divisible by lane count, indices `upperBound..N-1` are skipped. For arrays shorter than lane count, zero elements get processed.

### Exercise 5. Layout Design

An Entity object holds position, velocity, long name, and metadata. MovementSystem uses only position and velocity across two million entities.

**Question:** propose a layout for testing the Vector API and state maintenance costs.

**Hint:** SoA/chunks with primitive `x/y/vx/vy` arrays; must keep columns equal-length, ID-aligned, handle add/remove, and account for layout conversion costs.

### Exercise 6. Preserving Float Precision

Summing millions of floats switches from scalar to vector reduction and differs by a few units in the last digit.

**Question:** is this necessarily a bug? What must the contract state?

**Hint:** not necessarily, since addition order and rounding can shift. Specify acceptable error, NaN/infinity rules, and reproducibility needs if any.

### Exercise 7. Testing Multiple Sizes

Propose array lengths to test a kernel when lane count L varies across machines.

**Hint:** 0, 1, L−1, L, L+1, 2L−1, 2L, 2L+3, and a large N not divisible by L. Read L dynamically from the actual species rather than hard-coding 4/8.

### Exercise 8. Multi-Runtime Compatibility

A library must run on environments both with and without the incubator module.

**Question:** how should code be structured?

**Hint:** keep scalar core free of incubator dependencies; put vector implementation in an optional component loaded only when environment/module checks pass; test the fallback path independently.

### Exercise 9. Compute-Bound or Memory-Bound?

A vectorized loop shows nearly unchanged time on huge arrays; profiler metrics show RAM bandwidth near saturation.

**Question:** why didn't SIMD help much and what improvements exist?

**Hint:** memory is the bottleneck. Reduce bytes read/written, skip unused fields, improve cache reuse, batching, or adjust algorithms.

### Exercise 10. CI Configuration

The IDE compiles `VectorMotionDemo`, yet unit tests and production containers fail to run.

**Question:** which configuration layers must be audited?

**Hint:** compile JDK, test JVM, runtime/container, module availability, `--add-modules`, module path/classpath, and whether custom runtime images include the module.

### Exercise 11. ECS and Ownership

MovementSystem writes `Position` arrays while RenderSystem reads them on different workers.

**Question:** does the Vector API automatically guarantee consistent snapshots? Propose a solution.

**Hint:** no. Enforce phase barriers, double buffering with reader tracking, snapshots, or proper synchronization; vectorization never replaces ownership.

### Exercise 12. Fair Benchmarking

A team reports the vector kernel is twice as fast as scalar, yet each call allocates two new arrays and converts from objects to primitive arrays.

**Question:** what else must be measured before deciding to ship?

**Hint:** measure data-conversion time, peak memory, allocations/GC, total pipeline time, and gains on production JDK/CPUs.

## Summary

The **Java Vector API** makes SIMD operations over numeric data explicit via types like **FloatVector**, **VectorSpecies**, and **VectorMask**. However, examples here rely on JDK 17's incubator module **jdk.incubator.vector**: API presence and compatibility must be verified across **compile, test, and production JDKs**. Configure modules accurately, handle tails safely, specify floating-point contracts, and retain scalar paths where needed.

In **DATA_ORIENTED_PROGRAMMING**, SIMD benefits depend on how data is organized and access ownership is managed. Start from clear problems and transformations, weigh SoA/ECS/chunks for locality, and measure real workloads. **Contract correctness first, JDK compatibility second, and claim speedups only after end-to-end benchmarks.**
