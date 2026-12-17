# Measuring Allocation Rate Alongside Execution Performance

When evaluating Java performance, the execution time of an operation is only part of the picture. One method may finish quickly while creating a huge number of objects; another method may run slightly longer while allocating almost nothing. High allocation increases pressure on the heap, TLAB refills, and garbage collection, which can impact throughput, CPU usage, and tail latency when the workload is large enough.

Proper measurement must answer two groups of questions simultaneously:

1. **Execution performance:** how long does an operation take, how many operations per second are processed, and how is latency distributed?
2. **Allocation behavior:** how many bytes does each operation allocate, what is the total allocation rate, which objects drive the allocations, and how do those allocations translate into GC?

You cannot use post-GC heap usage as a substitute for allocation rate. Heap usage is a point-in-time state; allocation rate is the volume of bytes created per unit of time. A service can maintain a steady live set while still generating gigabytes of objects per minute and collecting continuously.

This lesson belongs to the **Performance Measurement** chapter of the RUNTIME_JVM_RUNTIME module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; this lesson focuses on measuring allocation rate alongside execution performance to navigate trade-offs among CPU, allocation, GC, and latency.

After this lesson, you will be able to:

- Distinguish latency, throughput, CPU time, allocation per operation, and allocation rate.
- Read metrics such as ns/op, ops/s, B/op, MB/s, GC count, and GC time.
- Understand TLAB, fast allocation paths, refills, and slow paths at a level needed for measurement.
- Recognize how escape analysis and scalar replacement can make allocation benchmarks differ from source code.
- Write JMH benchmarks with appropriate warm-up, measurement iterations, forks, and state.
- Use the JMH GC profiler to measure bytes/op and allocation rate.
- Use JFR and allocation profiling to pinpoint classes/methods allocating heavily.
- Distinguish allocation rate from retained heap, live set, and native memory.
- Compare object reuse, pooling, and fresh allocation without creating skewed benchmarks.
- Combine benchmarks, GC logs, JFR, and production metrics to explain real-world impact.
- Report results with clear environment details, error bounds, and limitations.

## 1. Two measurement axes that must go together

Execution performance and allocation behavior are related, yet they are not the same metric.

| Metric | Question answered | Common units |
|---|---|---|
| Latency / average time | How long does an operation take? | ns/op, µs/op, ms/request |
| Throughput | How many operations complete in a given interval? | ops/s, requests/s |
| CPU time | How much CPU time does the thread/process consume? | ns, ms, CPU-seconds |
| Allocation per operation | How many bytes does one operation create? | B/op, KB/op |
| Allocation rate | How many bytes are created per second? | MB/s, GB/min |
| GC frequency | How often do collections occur, or how many occur? | collections/s, count |
| GC time | How much time does GC consume? | ms, % wall time |
| Retained/live heap | How many objects stay alive after collection? | bytes, MB, GiB |

A benchmark reporting only `120 ns/op` does not reveal whether each operation creates 16 bytes or 16 KB. Conversely, `40 B/op` does not reveal whether the operation takes 100 ns or 10 µs.

### 1.1. Allocation per operation

Allocation per operation is the average number of bytes allocated to complete one operation under a specific measurement method. In the JMH GC profiler, this metric is typically shown as `gc.alloc.rate.norm` in units of B/op.

Example:

- Benchmark A: 64 B/op.
- Benchmark B: 1,024 B/op.

If both implement the same business logic and achieve equivalent throughput, A allocates less. However, B might use temporary objects that keep the code simpler or reduce CPU work; evaluate overall results and maintainability.

### 1.2. Allocation rate

Allocation rate is the total bytes allocated per unit of time:

~~~text
allocation rate = allocated bytes / elapsed time
~~~

Given allocation per operation and throughput:

~~~text
allocation rate (B/s) = B/op × ops/s
~~~

For example, a benchmark processing 50,000 ops/s and allocating 800 B/op:

~~~text
800 B/op × 50,000 ops/s = 40,000,000 B/s
                           ≈ 38.1 MiB/s
~~~

This is the rate of object byte creation, not the growth rate of retained heap. Most objects may die quickly and be reclaimed.

### 1.3. Why both axes are needed

Suppose a change reduces execution time by 10% while increasing allocation from 100 B/op to 2 KB/op. At high throughput, allocation rate can climb sharply and add GC work. If the service is CPU-bound, the change may still pay off; if the service is already GC-bound or low on heap headroom, tail latency may worsen.

Never conclude a change is good solely from `ns/op` or `ops/s`. Read it alongside `B/op`, allocation rate, GC time, and latency distributions.

## 2. Heap allocation in HotSpot at the needed level

In HotSpot, many small objects are allocated rapidly by taking a contiguous slice from a thread-local allocation buffer (TLAB). TLAB reduces contention because each Java thread has its own allocation buffer.

The fast path can typically be optimized into checking top/end bounds and bumping a pointer. When a TLAB runs out of space or an allocation does not fit, the thread may need to refill the TLAB or go through a JVM-managed slow path.

Details such as TLAB sizing, object alignment, header size, compressed references, and allocation paths depend on JDK, architecture, and flags. Never assume one fixed number gives the overhead for all objects.

### 2.1. TLAB and fast allocation

Conceptual model:

~~~text
Thread A
  TLAB: [ object ][ object ][ free space ........ ]
                         ^
                         top

Thread B
  TLAB: [ object ][ free space .................. ]
           ^
           top
~~~

Each thread typically allocates inside its own TLAB without contending on a global heap pointer for every object. When a TLAB lacks space, the JVM can allocate a new TLAB or handle the allocation via another path.

### 2.2. Allocation is not free

Even fast allocation still requires:

- Ensuring sufficient memory space.
- Initializing object memory as required by the JVM.
- Writing object headers/metadata.
- Updating the allocation pointer.
- Potentially refilling TLABs or taking slow paths.
- Eventually collecting objects that are no longer live.

Actual cost depends on object size, alignment, TLAB state, CPU cache, GC barriers, escape analysis, and workload.

### 2.3. Object size is not just field payload

An object's heap footprint exceeds the sum of its field sizes due to object headers, alignment/padding, and layout rules. Arrays have headers and length metadata. Reference fields can take different byte counts depending on compressed oops and JVM configuration.

Therefore, do not take a C struct `sizeof` or sum Java field sizes to compute exact heap allocation. Use JOL or a suitable heap/allocation profiler if you need exact layout on a specific runtime; verify JDK, architecture, and flags.

## 3. Escape analysis and scalar replacement

The JIT compiler can analyze whether an object escapes the scope of a method/thread. If an object does not escape and optimization conditions permit, the compiler can eliminate allocation via scalar replacement or optimize object representation.

Example:

~~~java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
~~~

In an optimized context, JIT may avoid allocating a `Point` object on the heap and replace fields with scalar values. This decision depends on compilation context and JDK; never assume it is guaranteed.

### 3.1. Benchmarks may not measure the allocation suggested by source

If a benchmark creates an object and only reads a few fields, JIT may eliminate the object. Having `new` in source code does not prove the runtime actually allocates that object.

Inspect `gc.alloc.rate.norm` or allocation profiles to confirm. Do not disable all JIT optimizations just to force allocation if production also benefits from those optimizations.

### 3.2. Escape analysis is not pooling

Scalar replacement can eliminate object allocation in compiled code. Object pooling keeps real objects in memory and reuses them. The two techniques are distinct:

- Scalar replacement is a compiler optimization requiring no object lifecycle management in application code.
- Pooling is an application/library design requiring management of ownership, concurrency, state resets, and retention.

Do not add pools simply because source code has many `new` calls; measure post-JIT allocation first.

## 4. Choosing the right measurement approach

Performance measurement spans multiple levels. Pick tools according to the question:

| Goal | Suitable tool/method |
|---|---|
| Compare a method/operation at microbenchmark level | JMH |
| Measure allocation bytes/op in a benchmark | `JMH -prof gc` |
| Find classes/methods allocating in a running application | JFR allocation events or allocation profiler |
| Measure end-to-end request latency/throughput | Load tests and service metrics |
| Find retained objects after GC | Heap histogram/dump |
| Inspect GC pauses/cycles and heap before/after | GC unified logging |
| Inspect native memory | NMT and OS/container metrics; NMT does not track individual Java objects |

A microbenchmark answers narrow questions under controlled conditions. It does not replace full-application load tests, because production also has networks, databases, queueing, contention, and traffic distributions.

## 5. JMH: the standard tool for JVM microbenchmarks

JMH (Java Microbenchmark Harness) is designed to mitigate common errors when measuring JVM code: warm-up, JIT compilation, dead-code elimination, constant folding, loop unrolling, and harness overhead.

JMH runs benchmarks in separate JVM forks with warm-up and measurement iterations. Results must be interpreted according to the selected mode and units.

### 5.1. Benchmark modes

| Mode | How it measures | When useful |
|---|---|---|
| Throughput | Operations per unit of time. | Comparing operation throughput. |
| AverageTime | Average time per operation. | Comparing average execution time. |
| SampleTime | Samples operation times and distribution. | Observing latency distribution inside the harness. |
| SingleShotTime | Measures a single run/iteration per config. | Certain cold/single-execution tasks; requires careful design. |
| All | Runs JMH-supported modes per config. | Exploration, though slower and requires reading each mode separately. |

JMH `SampleTime` is not equivalent to HTTP service p99 latency. Service-level latency includes queueing, scheduling, networks, and downstream waits.

### 5.2. Minimal benchmark structure

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ArithmeticBenchmark {

    @Benchmark
    public int add() {
        return 100 + 200;
    }
}
~~~

This example illustrates structure. Real benchmarks need suitable inputs and must avoid letting the compiler turn calculations into unrepresentative constants.

### 5.3. Warm-up

The JVM may start executing bytecode in the interpreter, then compile methods through JIT tiers. Warm-up allows the runtime to reach a near-steady state before collecting primary measurements.

Warm-up must be sufficient so that:

- Critical code paths execute.
- JIT has a chance to compile hot methods.
- Runtime/GC reaches a benchmark-appropriate state.
- Caches/data structures initialize per the scenario.

Do not choose warm-up iteration counts purely by habit. Watch compilation and result stability. For cold-start benchmarks, measure cold-start deliberately without mixing it into steady-state benchmarks.

### 5.4. Measurement iterations

Measurement iterations are where JMH collects scores. Use multiple iterations to observe variance and avoid concluding from one sample. If results climb or fall continuously across iterations, the benchmark may not be stable or the workload may be shifting.

### 5.5. Forks

Forking spawns a separate JVM process for the benchmark. Multiple forks reduce influence from prior JVM state, profile contamination, and compilation history.

Do not assume a single fork suffices for every benchmark. Conversely, resource-heavy benchmarks may need balancing fork count against runtime.

## 6. Writing benchmarks to measure allocation

### 6.1. Benchmark allocating and returning an object

The JMH harness consumes the benchmark's return value, preventing simple dead-code elimination:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class PayloadAllocationBenchmark {

    @Param({"64", "256", "1024"})
    public int size;

    @Benchmark
    public byte[] allocatePayload() {
        return new byte[size];
    }
}
~~~

This benchmark measures creating a byte array and returning it to the harness. `@Param` explores multiple sizes. Measure with `-prof gc` to verify bytes/op rather than guessing from source.

### 6.2. Benchmark reusing a buffer

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class BufferReuseBenchmark {

    private byte[] buffer;
    private int cursor;

    @Setup(Level.Trial)
    public void setup() {
        buffer = new byte[1024];
    }

    @Benchmark
    public int reuseBuffer() {
        cursor = (cursor + 1) % buffer.length;
        buffer[cursor] = (byte) (buffer[cursor] + 1);
        return buffer[cursor];
    }
}
~~~

Here the buffer is allocated in setup outside the measured region. The benchmark measures the reuse operation. However, this is not a fair comparison for every production workload: buffer reuse may need resetting, synchronization, ownership transfer, or data copying not modeled in the example.

### 6.3. Comparisons must preserve equivalent semantics

When comparing fresh allocation against reuse:

- Both options must perform the same meaningful work.
- Include necessary reset/copy/validation costs.
- Account for concurrency and thread safety.
- Ensure objects are not improperly shared across threads.
- Measure allocation and execution time together.

Do not compare a method that only creates a buffer against another that creates, resets, validates, and processes payloads and conclude reuse is slower.

### 6.4. State scope

| Scope | Meaning | Use when |
|---|---|---|
| `Scope.Thread` | Each benchmark thread gets its own state. | Avoiding unintended contention; measuring per-thread behavior. |
| `Scope.Benchmark` | Benchmark threads share a single state. | Measuring shared objects, contention, or concurrent data structures. |
| `Scope.Group` | State shared within a benchmark group. | Producer/consumer models or thread groups with distinct roles. |

Scope affects both correctness and results. A `Scope.Benchmark` benchmark may measure lock contention instead of pure allocation paths if multiple threads mutate shared state.

## 7. Running JMH and reading the GC profiler

Once the project configures JMH dependencies and the benchmark runner, run for example:

~~~bash
java -jar target/benchmarks.jar '.*PayloadAllocationBenchmark.*' \
  -wi 5 -i 8 -f 3 -prof gc
~~~

Options:

- `-wi 5`: 5 warm-up iterations.
- `-i 8`: 8 measurement iterations.
- `-f 3`: 3 JVM forks.
- `-prof gc`: collects GC/allocation metrics if supported by profiler/runtime.

Results can be saved:

~~~bash
java -jar target/benchmarks.jar '.*PayloadAllocationBenchmark.*' \
  -wi 5 -i 8 -f 3 -prof gc -rf json -rff allocation-results.json
~~~

File names, benchmark patterns, and build layouts depend on the project. Run `java -jar ... -h` to inspect options for your JMH version.

### 7.1. Common GC profiler metrics

| Metric | Meaning |
|---|---|
| `gc.alloc.rate` | Average allocation rate over time, typically shown in MB/s. |
| `gc.alloc.rate.norm` | Allocation normalized per operation, typically B/op. |
| `gc.count` | Number of collections in the measurement window per collector/runtime profiler. |
| `gc.time` | Total GC time recorded in the measurement window. |
| `gc.churn.*` | Some profiler versions may provide per-generation churn. |

Exact names/units depend on JMH, JDK, and the GC profiler. Read actual output and documentation for the version being run.

### 7.2. Illustrative example results

| Benchmark | Average time | Approximate equivalent throughput | B/op | Allocation rate |
|---|---:|---:|---:|---:|
| allocate64 | 80 ns/op | 12.5 M ops/s | 80 B/op | ~1.0 GB/s |
| allocate1024 | 150 ns/op | 6.67 M ops/s | 1,040 B/op | ~6.9 GB/s |
| reuse1024 | 12 ns/op | 83.3 M ops/s | ~0 B/op | ~0 in operation |

These are synthetic numbers for practice reading output, not real benchmarks or predictions for any JVM. Equivalent throughput derived from average time holds only approximately under sequential single-operation execution; concurrent benchmarks may behave differently.

### 7.3. Why `gc.alloc.rate.norm` can differ from payload size

If a benchmark allocates `new byte[1024]`, B/op can exceed 1,024 due to array headers/alignment. Additional allocations may also come from harness code, boxing, iterators, or benchmark code. Conversely, JIT optimizations can eliminate or alter allocations.

Do not expect B/op to match payload length byte-for-byte. Compare deltas across benchmarks and check allocation profiles.

## 8. Avoiding flawed benchmarks

### 8.1. Do not replace JMH with handwritten loops

Error-prone pattern:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    work();
}
long elapsed = System.nanoTime() - start;
~~~

A large loop can be unrolled, vectorized, hoisted, or optimized by JIT differently from real operations. It also fails to control warm-up, forks, dead-code elimination, and environmental noise. Use JMH for microbenchmarks.

### 8.2. Do not let results be eliminated

If a benchmark computes a value without using it, JIT may delete the work. Return the result or use `Blackhole`:

~~~java
@Benchmark
public void calculate(Blackhole blackhole) {
    blackhole.consume(compute());
}
~~~

Do not use `Blackhole` mechanically if the benchmark can naturally return a result. The harness consumes return values.

### 8.3. Avoid constant folding

If inputs are constants and outputs are precomputable, JIT can replace computation with constants. Use appropriate state and `@Param` to model varying data. However, do not introduce heavy randomness inside the measured region if production does not do so.

### 8.4. Avoid including unnecessary setup inside the measured region

Initialize large datasets in `Setup(Level.Trial)` if that precondition lies outside the operation to measure. If initialization is part of the use case, measure a dedicated setup/cold-start benchmark intentionally.

`Setup(Level.Invocation)` runs before every invocation and has substantial overhead; use it only when semantics require it and you understand how JMH accounts for time. Never put heavy work there assuming it is free.

### 8.5. Do not call `System.gc()` to clean up between operations

`System.gc()` triggers unrepresentative collections, alters heap state, and causes large pauses. Let JMH and GC run according to the workload; if you need to investigate a full-GC scenario, design a separate benchmark and explicitly document it as a special scenario.

### 8.6. Do not benchmark once and conclude

Results are affected by:

- JIT warm-up and compilation state.
- CPU frequency scaling/turbo.
- Thermal throttling.
- Container CPU quota.
- Background processes and noisy neighbors.
- GC state, heap sizing, and collector.
- Memory bandwidth/cache effects.
- Fork count and iteration duration.

Run multiple forks, inspect variance/error, and repeat in a controlled environment. If results overlap within error bounds, do not claim a clear improvement.

## 9. Allocation profiling with JFR

JFR (Java Flight Recorder) helps observe allocations in running applications or benchmarks. It can record allocation, GC, thread, CPU, and runtime activity events depending on JDK/profile.

### 9.1. Recording a session

~~~bash
jcmd <pid> JFR.start name=allocation settings=profile duration=120s filename=allocation.jfr
jfr summary allocation.jfr
jfr metadata allocation.jfr
~~~

`settings=profile` is a general-purpose profile; production should pick settings matching its overhead budget and needs. Inspect metadata to see which events exist in the recording and their field names on that JDK.

### 9.2. Allocation events

Some JDKs include events such as:

- `jdk.ObjectAllocationInNewTLAB`: allocation associated with TLAB allocation/refill per JDK event semantics.
- `jdk.ObjectAllocationOutsideTLAB`: allocation outside TLABs.
- `jdk.ObjectAllocationSample`: sampled allocation events on supported runtimes.
- `jdk.ThreadAllocationStatistics`: per-thread allocation statistics when provided/enabled.

Event sets, names, and fields can vary across JDKs. Some allocation events are sampled or emitted conditionally; a recording does not necessarily list every allocated object.

### 9.3. Using JFR to find allocation hot spots

When analyzing, group by:

- Allocated class.
- Allocation stack trace/call site.
- Thread.
- Time or workload phase.
- Total bytes/count if provided by events or computed by tools.

Example hypotheses:

- Large `byte[]` appearing in a parser.
- `String` and backing arrays growing due to formatting/logging.
- `HashMap$Node` rising from temporary maps.
- Boxing wrappers rising from primitive-to-object conversion.
- Buffer objects rising from copying payloads across layers.

Do not look only at class names; stack traces reveal the call sites creating allocations. A heavily allocated class can be completely reasonable if each instance is tiny and dies quickly.

### 9.4. JFR sampling and limitations

Allocation sampling lowers overhead compared to recording every allocation, though numbers are samples and may need weighting/interpretation. Do not treat sampled event counts as exact object counts if event semantics do not guarantee it.

If you need accurate bytes/op in a small benchmark, use the JMH GC profiler. If you need hot allocation paths in production, JFR is usually a better fit. Choose recording level and duration within your overhead budget.

## 10. Allocation rate, GC, and retained heap

Three concepts to distinguish:

| Concept | Description | Observation tools |
|---|---|---|
| Allocation rate | Bytes created over time. | JMH GC profiler, JFR allocation events, allocation profilers. |
| GC activity | Collection count, pause/cycle time, reclaimed bytes. | GC logs, JFR GC events. |
| Retained/live heap | Objects still reachable holding memory after collection. | Heap histogram/dump, dominator tree, post-GC metrics. |

### 10.1. High allocation but low live set

A parser can allocate many temporary objects like tokens, `StringBuilder`, and byte arrays, then discard them after each request. Allocation rate is high while post-GC live set stays flat.

This is not automatically a leak. It may increase GC frequency and CPU usage, so measure its impact on throughput/latency before optimizing.

### 10.2. Low allocation but growing live set

A cache may allocate few new objects yet hold objects longer via maps/static references. A low allocation rate does not rule out memory leaks or retention growth.

### 10.3. GC reclaim does not equal allocation

Over a time window, bytes allocated can far exceed heap capacity because dead objects are reclaimed and regions are reused. Heap size does not have to grow in proportion to total allocated bytes.

### 10.4. Native memory is a separate domain

The JMH GC profiler measures Java heap allocation according to profiler capabilities. Direct buffers, JNI `malloc`, native library allocations, thread stacks, and metaspace require different tools. NMT tracks certain HotSpot native memory categories, but is not a general profiler for every allocator inside native libraries.

## 11. Calculating an allocation budget for a workload

Allocation per operation can estimate an allocation budget under traffic.

Suppose a service has:

- 12,000 requests/s.
- 3.5 KB allocation/request.

Approximate allocation rate:

~~~text
12,000 × 3.5 KB = 42,000 KB/s ≈ 41 MiB/s
~~~

If traffic doubles and behavior stays unchanged, allocation rate roughly doubles. This is an initial estimate; request mix, cache hits, payload sizes, and concurrency can change B/op.

### 11.1. Allocation budget is not heap size

Heap size is chosen based on live set, allocation bursts, GC behavior, latency objectives, and headroom. Do not set `Xmx` equal to allocation rate multiplied by some number of seconds. Allocated bytes are continuously reused after GC; the heap needs room for live objects, allocation buffers, and working headroom.

### 11.2. Estimating GC pressure

High allocation rate can trigger young collections more frequently. Yet GC cost also depends on:

- Object lifetime distribution.
- Survival rate of objects.
- Object sizes/graph shapes.
- Collector and heap configuration.
- CPU capacity and container throttling.
- Concurrent workload and memory bandwidth.

Two workloads with identical MB/s allocation can have very different GC costs if one creates short-lived garbage while the other promotes many live objects across collections.

## 12. Concurrency and allocation

Allocation is generally cheap inside TLABs, yet allocation throughput does not always scale linearly with thread count. As concurrency rises:

- Each thread may need its own TLAB.
- TLAB refill frequency can increase.
- Heap pressure and GC work increase.
- Shared caches/pools can cause contention.
- CPU quota or memory bandwidth can become a bottleneck.

### 12.1. Per-thread vs. shared-state benchmarks

`Scope.Thread` gives each benchmark thread private state. It helps measure allocation paths free of shared-state contention.

`Scope.Benchmark` models shared state. If multiple threads mutate shared objects, results can reflect lock/cache-line contention rather than pure allocation cost.

### 12.2. Allocation rate vs. concurrency

As JMH threads increase, throughput can grow while B/op stays roughly constant. Total allocation rate then climbs because ops/s climbs.

Example:

| Threads | Throughput | B/op | Allocation rate |
|---:|---:|---:|---:|
| 1 | 100k ops/s | 500 B/op | 50 MB/s |
| 2 | 180k ops/s | 500 B/op | 90 MB/s |
| 4 | 300k ops/s | 500 B/op | 150 MB/s |

Synthetic numbers. If at 8 threads throughput barely grows while throttling/GC time jumps, the system may have hit CPU or memory bandwidth limits.

### 12.3. Do not use JMH to simulate full-service concurrency

JMH measures operations inside a harness. To measure request queueing, networks, connection pools, and end-to-end p99, use load tests or controlled production traffic replay. Both can be paired: JMH isolates micro-costs; load tests verify system-level impact.

## 13. Object pooling and reuse: when does it help?

Object pooling can cut allocation for expensive resources or special lifecycles, but pooling small objects is rarely automatically faster than fresh allocation on the JVM.

### 13.1. Costs of a pool

- Acquire/release synchronization.
- Queue or free-list management.
- Resetting state and clearing stale data.
- Memory retention while the pool holds idle objects.
- Contention when multiple threads share a pool.
- Ownership bugs and use-after-return.
- Pool sizing and eviction policies.

A fresh object can be allocated very fast in a TLAB. A pool can reduce B/op while increasing execution time or retained heap.

### 13.2. When pooling usually makes sense

- Connection/socket/file handles with high creation and teardown cost.
- Large buffers needing controlled reuse.
- Native resources with expensive allocation/freeing and clear ownership.
- Libraries providing pools already designed/benchmarked for the workload.

### 13.3. When reusing small objects can backfire

Small, short-lived, thread-confined objects fit generational GC well. Pooling can extend lifetimes, increase old-generation retention, and introduce synchronization.

Measure B/op, ns/op, throughput, GC, and retained heap together before deciding.

## 14. Measuring in production without breaking the system

Microbenchmarks illuminate small operations; production profiling confirms real workloads. Choose tools and durations that fit your overhead budget.

### 14.1. JFR

JFR can record allocation, GC, CPU, thread, lock, and I/O events. Start with an appropriate profile, use time-bounded recordings, and inspect metadata before analyzing.

### 14.2. Allocation profilers

Profilers such as `async-profiler` support allocation profiling on suitable platforms/runtimes. Pick modes/options per tool version; verify overhead and sampling semantics. Do not mix results from different profilers without understanding how they account for bytes/counts.

### 14.3. GC logs

On HotSpot JDK 9+, unified logging can be enabled:

~~~bash
java -Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags -jar app.jar
~~~

When phase details are needed:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug:file=logs/gc-detail.log:time,uptime,level,tags -jar app.jar
~~~

Check available tags with `java -Xlog:help`. JDK 8 uses legacy GC logging flags; unified logging syntax does not apply to that runtime.

### 14.4. Correlate with application metrics

Correlate allocation/GC evidence with:

- Request rate and request mix.
- p50/p95/p99 latency.
- Throughput and error rate.
- Queue depth/time-in-queue.
- CPU usage and throttling.
- Heap used/committed and post-GC occupancy.
- Thread counts and pool saturation.

An allocation hot spot only matters when it measurably affects product goals or operational resources.

## 15. Designing before-and-after comparison benchmarks

A useful benchmark needs a hypothesis and one primary variable changed.

### 15.1. Example hypothesis

"Replacing string concatenation in the parser will reduce allocation from 1.8 KB/op to under 1 KB/op without increasing average time or service p99."

This hypothesis specifies:

- Allocation metric: B/op.
- Execution metric: ns/op or throughput.
- System metric: p99 latency.
- Workload condition: identical input distribution.

### 15.2. Baseline and candidate

Hold constant:

- JDK vendor/version and flags.
- CPU/OS/container quota.
- Heap size/collector.
- Input data and benchmark state.
- Warm-up/measurement/forks.
- Concurrency.

Change only the implementation under test. Changing multiple things at once makes it impossible to isolate what caused an improvement or regression.

### 15.3. Reporting error bounds

Record the mean/error or confidence interval provided by JMH, cross-fork variance, and run conditions. If differences are smaller than noise, report the result as inconclusive rather than claiming a clear speedup.

### 15.4. Do not optimize B/op alone

A candidate may lower B/op while raising CPU time due to copying or resetting. Another candidate may raise allocation slightly while lowering lock contention and improving throughput. Decide based on goals: latency, throughput, CPU budget, GC headroom, and code complexity.

## 16. Process for measuring allocation alongside execution performance

1. **Define the operation:** describe inputs/outputs and workload distribution.
2. **Choose execution metrics:** average time, throughput, or sample time.
3. **Choose allocation metrics:** B/op and bytes/second.
4. **Design JMH state:** select `Scope.Thread`/`Benchmark`/`Group` per semantics.
5. **Set warm-up/measurement/forks:** sufficient to observe stability and JIT compilation.
6. **Avoid benchmark artifacts:** dead-code elimination, constant folding, loop distortion, and setup leakage.
7. **Run GC profiler:** record B/op, allocation rate, GC count/time.
8. **Check JIT effects:** verify whether objects were scalar-replaced or otherwise optimized.
9. **Profile allocation hot spots:** use JFR or an allocation profiler on a representative workload.
10. **Cross-check GC/heap:** distinguish allocation rate from retained/live heap.
11. **Measure concurrency:** inspect throughput scaling, B/op, and quota/CPU pressure.
12. **Verify end-to-end:** run load tests or canary to measure p95/p99 and error rates.
13. **Report limitations:** record runtime, hardware, flags, inputs, forks, and error margins.
14. **Decide by trade-offs:** optimize allocation when evidence shows it impacts goals.

## 17. Example result analysis

Suppose a parser has two versions:

| Metric | Baseline | Candidate |
|---|---:|---:|
| Average time | 2.4 µs/op | 2.2 µs/op |
| Throughput | 416k ops/s | 455k ops/s |
| Allocation | 2.4 KB/op | 1.1 KB/op |
| GC time in benchmark window | 120 ms | 70 ms |
| Post-GC live heap | Nearly flat | Nearly flat |

The numbers above are synthetic. The candidate looks better in both execution time and allocation. Still, ask:

1. Do multiple forks point in the same direction?
2. Is JMH error/variance smaller than the difference?
3. Does the input mix resemble production?
4. Does an allocation profiler confirm the call site reduced allocations?
5. Does a load test improve p95/p99?
6. Did CPU quota, heap, or JDK change between runs?

If the load test does not improve latency, the parser may not be the end-to-end bottleneck or downstream waits may dominate. If throughput increases while p99 worsens due to concurrency/queueing, re-evaluate.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Low heap usage means low allocation rate. | Live heap and allocation rate are two distinct quantities. |
| `new` in source means the object is definitely allocated. | JIT can eliminate allocations via escape analysis/scalar replacement. |
| B/op equals payload size. | Object headers, array headers, alignment, and auxiliary allocations can make it larger. |
| Reducing B/op always makes code faster. | Reuse/reset/pooling can raise CPU or contention. |
| JMH average time is HTTP p99 latency. | JMH microbenchmarks do not fully model queueing/network/downstream waits. |
| One fork suffices for every benchmark. | Multiple forks reduce influence from compilation/profile state. |
| Calling `System.gc()` before every iteration gives cleaner results. | It injects artificial GC work and can skew results. |
| JFR allocation samples count every single object accurately. | Events can be sampled; read semantics and metadata. |
| NMT measures individual Java object allocations. | NMT tracks certain HotSpot native memory categories, not Java object profiling. |
| High allocation rate proves a memory leak. | Objects may die quickly; heap retention evidence is needed to find leaks. |
| Stable retained heap means no GC pressure. | Allocation churn can still be high even with a stable live set. |
| Reuse and allocate benchmarks can use different inputs. | Equivalent semantics/workloads must be preserved for meaningful comparison. |

## 19. Benchmark review checklist

- Does the benchmark measure the exact operation under investigation?
- Are execution metrics and allocation metrics separated?
- Are JMH version, JDK vendor/version, and flags recorded?
- Are warm-up, measurement iterations, and forks appropriate?
- Does state scope reflect the concurrency being measured?
- Are results consumed to prevent dead-code elimination?
- Do inputs vary appropriately to prevent constant folding?
- Is setup accidentally included inside the measured operation?
- Was `-prof gc` used to verify B/op and allocation rate?
- Was JIT/escape analysis checked for eliminated allocations?
- Were allocation hot spots profiled on a representative workload?
- Is allocation rate distinguished from live/retained heap?
- Are GC count/time correlated with application latency?
- Are CPU quota, CPU throttling, and background load controlled?
- Were multiple forks/runs executed and error margins reported?
- Does the candidate preserve identical semantics to the baseline?
- Was it verified with a load test/canary before deployment?

## 20. Hands-on exercise: measuring allocation and time of a small parser

The goal is comparing an implementation that creates many temporary objects against an implementation that reduces allocations while preserving identical processing output.

### 20.1. Create the benchmark project

Create a JMH project per the instructions for your JMH version. Add benchmark sources to the appropriate source set and build an executable benchmark JAR. Never ship the benchmark harness inside production artifacts.

### 20.2. Define the workload

Pick an input set containing:

- Small, medium, and large payloads.
- ASCII and Unicode if the parser handles text.
- Valid inputs and edge cases matching the use case.
- A distribution close to live traffic.

Do not use a single constant string if production receives diverse data.

### 20.3. Write two benchmarks

One benchmark can invoke the baseline implementation, the other the candidate. Both must return identical outputs or consume identical results and use the same input state.

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {

    @Param({"small", "medium", "large"})
    public String profile;

    private String input;
    private final Parser parser = new Parser();

    @Setup(Level.Trial)
    public void setup() {
        input = InputFixtures.forProfile(profile);
    }

    @Benchmark
    public Parsed baseline() {
        return parser.parseWithTemporaryObjects(input);
    }

    @Benchmark
    public Parsed candidate() {
        return parser.parseWithFewerAllocations(input);
    }
}
~~~

`Parser`, `Parsed`, and `InputFixtures` are hypothetical classes for the exercise. In a real project, verify both methods preserve identical semantics and `Parser` has thread-safety matching `Scope.Thread`.

### 20.4. Run with the GC profiler

~~~bash
java -jar target/benchmarks.jar '.*ParserBenchmark.*' \
  -wi 5 -i 8 -f 3 -prof gc -rf json -rff parser-results.json
~~~

Record average time, throughput if running throughput mode, `gc.alloc.rate.norm`, `gc.alloc.rate`, `gc.count`, and `gc.time`.

### 20.5. Profile allocation hot spots

Run a representative workload under a JFR recording or allocation profiler. Identify the classes and call sites creating the most objects. Check whether allocations stem from the parser, input conversion, logging, collection growth, or framework code.

### 20.6. Compare and report

Write a report covering:

- Hypothesis.
- JDK/OS/CPU/container limits.
- Heap/GC flags.
- JMH warm-up, measurement, and forks.
- Input profiles.
- Execution metrics.
- Allocation metrics.
- GC metrics.
- Error/variance.
- Load test results if available.
- Trade-offs and limitations.

Do not draw conclusions if the candidate was faster in only one fork or if inputs were unrepresentative.

## 21. Self-check

**Scenario 1:** A benchmark has throughput 100,000 ops/s and allocation 600 B/op. Roughly what is the allocation rate?

**Hint:** 60,000,000 B/s, roughly 57.2 MiB/s.

**Scenario 2:** Post-GC heap used is stable, yet JMH/JFR shows high allocation rate. Is there a contradiction?

**Hint:** No. Objects are created, die quickly, and are reclaimed; a stable live set can still accompany high allocation churn.

**Scenario 3:** Source creates `new Point(...)`, yet JMH reports near 0 B/op. What could cause this?

**Hint:** JIT may optimize the object away via escape analysis/scalar replacement if it does not escape and context permits.

**Scenario 4:** Candidate reduces B/op while increasing average time. Should you adopt the candidate?

**Hint:** Not enough information yet. Check latency/throughput goals, GC pressure, CPU budget, retained memory, and end-to-end behavior.

**Scenario 5:** JFR contains only a handful of allocation samples. Can you conclude those are all allocations?

**Hint:** No. Events may be sampled; read metadata and semantics, and use the JMH GC profiler when B/op is needed for a benchmark.

**Scenario 6:** Why shouldn't you call `System.gc()` between every benchmark iteration?

**Hint:** It creates artificial collections, alters heap/GC behavior, and does not reflect production workloads.

**Scenario 7:** A pool lowers B/op yet lowers throughput as well. What could be the cause?

**Hint:** Acquire/release contention, reset cost, synchronization, or retained pool memory may exceed TLAB allocation cost.

**Scenario 8:** JMH average time improves, yet service p99 latency does not change. What might explain this?

**Hint:** The benchmarked operation may not be the bottleneck; queueing, network, database, CPU throttling, or concurrency may dominate end-to-end latency.

## Conclusion

Measuring allocation rate alongside execution performance requires two metric groups: operation time/throughput and bytes allocated per operation or per second. JMH provides controlled microbenchmarks; `-prof gc` provides B/op, allocation rate, and GC metrics; JFR/allocation profilers locate allocating classes and call sites in real workloads. TLABs make many small allocations very cheap, and escape analysis can eliminate allocations shown in source code. Therefore, confirm actual allocations rather than inferring from `new` counts. High allocation rate does not equate to growing live heap; low retained heap does not rule out GC churn. Compare fresh allocation, reuse, and pooling under identical semantics, runtime, and workload, and cross-check GC, CPU, latency distribution, and load tests before selecting an optimization. A good optimization improves system goals without trading them away for contention, retention, or unnecessary complexity.
