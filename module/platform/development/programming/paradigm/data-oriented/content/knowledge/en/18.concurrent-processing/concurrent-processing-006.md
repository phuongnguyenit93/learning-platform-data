# False Sharing: Multiple Tasks Writing to the Same Cache Line

In **DATA_ORIENTED_PROGRAMMING**, splitting data into regions where each task mutates only its own slice reduces logical conflicts and makes concurrency contracts easier to understand. However, even when **two threads write to two completely different variables**, the CPU may still repeatedly transfer ownership of a single **cache line** between cores. That phenomenon is **false sharing**: sharing occurs at the **cache-management unit**, even though the program never intended to share an updated value.

False sharing is a classic example of **logically valid code having suboptimal memory layout**. A design can be completely free of data races yet run slowly when multiple workers update state stored close together in RAM. This lesson sits in the **Concurrent Processing** chapter, connecting cache coherence to data layout, write ownership, batching, ECS, and SIMD. The goal is not sprinkling padding everywhere, but **recognizing, measuring, and eliminating unnecessary cache-line bouncing** when a workload actually suffers from it.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain cache lines and **cache coherence** conceptually, distinguishing hardware ownership of a cache line from program-level variable ownership.
- Distinguish **true sharing**, **false sharing**, **data races**, **lock contention**, and **memory bandwidth bottlenecks**.
- Describe why two workers writing distinct elements of the same array can still bounce a cache line between cores.
- Write and interpret a Java 17 experiment using two threads writing two `long[]` slots, comparing adjacent vs. separated indices.
- Propose mitigations: **local accumulation then merge**, batched write regions, conditional padding, and per-thread hot-data separation.
- Identify padding trade-offs: extra memory usage, lower cache density, and potential TLB pressure.
- Apply false-sharing awareness to columnar arrays, ECS, `SharedArrayBuffer`/`Atomics`, statistical counters, and multi-core systems.
- Design measurements that separate false sharing from synchronization overhead, JIT, GC, and true sharing.

## 2. Cache Lines: At What Granularity Do CPUs Exchange Data?

A Java `long` holds a 64-bit value—**8 bytes**. However, CPU caches do not fetch or claim write ownership of 8 isolated bytes at a time. Instead, caches operate on hardware-defined **cache lines**; **64 bytes** is common on many modern CPUs, though **not guaranteed across every architecture**.

In an illustrative 64-byte cache line model:

```text
One cache line L (64 bytes):
+---------+---------+---------+---------+-------+
| long[0] | long[1] | long[2] | long[3] | ...   |
| 8 bytes | 8 bytes | 8 bytes | 8 bytes |       |
+---------+---------+---------+---------+-------+

Core A writes long[0]          Core B writes long[1]
       │                              │
       └────── same line L? ──────────┘
```

If both `long[0]` and `long[1]` sit on the same cache line, two cores cannot simultaneously hold **exclusive write permission to that line** under standard coherence models. One core must reacquire line ownership whenever the other core writes to the line, even though the two writes modify **different offsets**.

**Adjacent addresses alone do not prove two elements share a cache line.** Two neighboring elements can straddle a line boundary. Conversely, two objects a developer considers independent can be placed close enough by an allocator to share one line. In managed languages like Java, never deduce physical addresses, alignment, or object header sizes solely from type declarations.

## 3. How Does False Sharing Happen?

Suppose data genuinely resides on the same line `L`, with Core A updating only `counterA` and Core B updating only `counterB`:

1. Core A wants to write `counterA`, so it needs a coherence state granting **write access** to line `L`.
2. Core B also wants to write `counterB`. Because `counterB` sits in the same line `L`, Core B's write request may invalidate or downgrade Core A's copy of `L`.
3. Core A writes `counterA` again; ownership transfers back.
4. As both cores write repeatedly, the **entire line** bounces back and forth even though neither thread touches the other's variable.

```mermaid
sequenceDiagram
    participant A as Core A
    participant C as Coherence system
    participant B as Core B
    Note over A,B: counterA and counterB are distinct variables on the same cache line L
    A->>C: Request write ownership for line L
    C-->>A: L writable
    B->>C: Request write ownership for line L
    C-->>A: Invalidate / revoke write ownership of L
    C-->>B: L writable
    A->>C: Request write ownership for line L again
    C-->>B: Invalidate / revoke write ownership of L
    C-->>A: L writable
```

This is a **conceptual** diagram, not a mandatory trace of any specific processor. Real coherence protocols use states like `Modified`, `Exclusive`, `Shared`, `Invalid` in a MESI/MOESI family or other schemes. CPUs also employ write buffers, store coalescing, multi-level caches, and hardware optimizations. The essential point is **coherence tracks cache lines, unaware of which application variable belongs to which task**.

False sharing matters most when **two or more cores write frequently**, concurrently, to locations on the same cache line. Read-only sharing generally lets cores cache shared copies cleanly; if each worker writes only once at the end, line-transfer overhead is negligible.

## 4. True Sharing vs. False Sharing vs. Data Races

| Phenomenon | Example | Core issue | Direction to solve |
|---|---|---|---|
| **True sharing** | Two threads increment **the exact same** counter | Same logical value must be updated | Atomics/locks, logical partitioning, or merge partials |
| **False sharing** | Thread A writes `count[0]`, B writes `count[1]`, sharing a cache line | Separate values sharing a coherence unit | Thread-local accumulation, padding, separated write regions, layout change |
| **Data race** | Two threads access the same variable (with a write) lacking synchronization | Unspecified behavior under memory model | Add proper sync/atomics/ownership |
| **Lock contention** | Many threads wait on one mutex guarding a map | Waiting to enter critical section | Shrink lock scope, split locks, shard by key |
| **Bandwidth bottleneck** | Many cores scan huge separate arrays | Data transfer ceiling | Reduce bytes read, improve locality, batch, optimize algorithm |

**Zero data races does not imply zero false sharing.** Each thread may own **its own distinct element** and obey the memory model, yet hardware still bounces the shared cache line. Conversely, if two threads mutate `count[0]` unsynchronized, fix the **correctness bug** before tuning cache lines.

For instance, two threads using separate `AtomicInteger` instances get atomic update semantics, yet if both objects land on the same cache line, **atomics do not eliminate false sharing**. Update correctness and memory-layout efficiency are independent concerns.

### Do Reads Cause False Sharing?

Ordinarily, multiple cores **reading** the same cache line do not trigger repeated write-ownership bouncing like false sharing. If one core writes while another core continuously reads, coherence updates still happen, so check carefully: what data does the reader actually need—is it **true sharing**, or merely reading an unrelated field on the same line? Profile the real workload rather than labeling every multi-threaded cache miss "false sharing."

## 5. Array Layout Example and Cache-Line Boundaries

In a `long[]` on common JVMs, `long` elements are stored contiguously in the array payload at 8 bytes each. Assuming a 64-byte cache line, **eight elements** fit in 64 bytes, yet **how elements align across lines** depends on the payload's starting address:

```text
Illustrative case 1: line-aligned payload
  line L0: [0][1][2][3][4][5][6][7]
  line L1: [8][9][10][11][12][13][14][15]

Illustrative case 2: unaligned payload boundary
  line L0: ...[0][1]
  line L1: [2][3][4][5][6][7][8][9]
```

Hence `array[0]` and `array[1]` are **likely** on the same line, though not guaranteed. If `array[0]` and `array[16]` sit **128 payload bytes apart**, they cannot share a **64-byte line** regardless of array base alignment; still, that spacing might not cover an architecture with wider cache lines or different coherence units.

**Padding** adds empty space between hot write slots to reduce the chance they share a cache line. Never treat a fixed padding constant as a magic rule across all CPUs, JVMs, and compilers. For objects, field ordering, alignment, and layout compression depend on the runtime; for primitive arrays, index spacing is far easier to reason about.

## 6. Java 17 Example: Two Threads Writing Two Different Slots

The following program **runs on Java 17+** with zero external libraries. Each thread repeatedly writes to **only its own slot** in a `long[]`. To prevent the compiler from hoisting or coalescing writes that lack observable synchronization, the example uses `VarHandle.setVolatile` on array elements. The two threads **never write the same index**.

We compare two configurations:

- `distance = 1`: indices `0` and `1`, **likely** on the same cache line.
- `distance = 16`: indices `0` and `16`, separated by `16 × 8 = 128` payload bytes.

### 6.1. Complete Source Code

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.concurrent.CountDownLatch;

public final class FalseSharingDemo {
    private static final VarHandle LONG_ELEMENT =
        MethodHandles.arrayElementVarHandle(long[].class);

    private static final int ITERATIONS = 2_000_000;

    private static void writer(
        long[] counters,
        int index,
        int iterations,
        CountDownLatch ready,
        CountDownLatch start
    ) {
        ready.countDown();
        try {
            start.await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        }

        for (int value = 1; value <= iterations; value++) {
            // Volatile store to this thread's private slot.
            LONG_ELEMENT.setVolatile(counters, index, (long) value);
        }
    }

    private static long trial(int distance, int iterations)
        throws InterruptedException {

        long[] counters = new long[distance + 1];
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Thread a = new Thread(
            () -> writer(counters, 0, iterations, ready, start),
            "writer-A"
        );
        Thread b = new Thread(
            () -> writer(counters, distance, iterations, ready, start),
            "writer-B"
        );

        a.start();
        b.start();
        ready.await(); // Both threads reached the starting gate.

        long begin = System.nanoTime();
        start.countDown(); // Release both threads close together.
        a.join();
        b.join();
        long elapsed = System.nanoTime() - begin;

        if ((long) LONG_ELEMENT.getVolatile(counters, 0) != iterations ||
            (long) LONG_ELEMENT.getVolatile(counters, distance)
                != iterations) {
            throw new AssertionError("Incorrect final value");
        }
        return elapsed;
    }

    public static void main(String[] args)
        throws InterruptedException {

        // Warm up execution paths; do not treat as benchmark data.
        for (int i = 0; i < 3; i++) {
            trial(1, 100_000);
            trial(16, 100_000);
        }

        for (int i = 0; i < 5; i++) {
            long adjacent = trial(1, ITERATIONS);
            long separated = trial(16, ITERATIONS);

            System.out.printf(
                "Run %d: adjacent = %.3f ms, separated = %.3f ms%n",
                i + 1,
                adjacent / 1_000_000.0,
                separated / 1_000_000.0
            );
        }
    }
}
```

Save as `FalseSharingDemo.java` and run with:

```text
javac FalseSharingDemo.java
java FalseSharingDemo
```

**This is an illustrative experiment, not a rigorous benchmark.** Both variants execute the same number of volatile stores, yet timings depend on OS scheduling, core placement, hyper-threading/SMT, CPU frequency, JIT compilation, loop length, cache state, and whether the elements actually land on the same line. Even when both threads run simultaneously, adjacent slots are **not guaranteed** to share a line; a given run may not show dramatic false sharing.

### 6.2. Reading Results Without Over-Concluding

- If `distance = 1` consistently runs slower than `distance = 16` under controlled trials, **false sharing is a plausible hypothesis**, not automatic sole proof.
- If both timings look nearly identical, it does not mean the CPU "lacks cache coherence": the two elements might straddle a line boundary, threads might share a core, the loop might be too cold, or another cost dominates.
- If the separated run is slower, that does not prove padding is universally bad: cache footprint, thread placement, and measurement noise all play a role.
- `setVolatile` ensures each write remains observable under the memory model. Volatile stores carry their own cost; the experiment measures **both volatile store overhead** and potential coherence interactions rather than isolating false sharing completely.
- Numbers apply only to **the measured machine configuration**—never put them into universal performance SLAs.

To isolate bottlenecks reliably, use a harness like **JMH** with proper warm-up/measurement iterations, multiple forks, control experiments, and hardware counters when supported. Running JMH is not required during this lesson.

## 7. Separating Correctness Conditions from Layout Choices

In the example, two threads write separate variables and the main thread calls `join` before reading results. Thus the data slots have no **logical value** conflicts; volatile stores simply keep the writes observable during the experiment.

Conversely, if both threads run:

```java
// WRONG if two threads update the same slot without synchronization.
counter[0] = counter[0] + 1;
```

that is **true sharing with an unsafe read-modify-write**, losing increments and breaking concurrency invariants. Moving `counter[0]` to its own cache line **will not fix** two threads racing on one variable. You need `AtomicLong`, locks, owner partitioning, or local accumulation followed by post-sync merging.

On the other hand, if each thread writes `counter[threadId]` and all slots sit side-by-side, the program is **value-correct** while still suffering false sharing. Only then should you consider padding or changing the update pattern.

## 8. Usually the Best Fix: Accumulate Locally, Then Merge

If two workers process 1 million independent items, rather than updating a shared counter or shared slot after **every element**, each worker accumulates into a private local variable:

```text
Worker 0: localSum0 = sum of slice 0
Worker 1: localSum1 = sum of slice 1
...
Once all workers finish:
    total = localSum0 + localSum1 + ...
```

In Java, a clean way to express this:

```java
static long sumRange(long[] values, int from, int to) {
    long local = 0L;
    for (int i = from; i < to; i++) {
        local = Math.addExact(local, values[i]);
    }
    return local;
}

// Each worker computes local and writes to partial[workerId] ONCE.
// After joining all workers:
long total = 0L;
for (long partialSum : partials) {
    total = Math.addExact(total, partialSum);
}
```

This reduces shared-memory writes inside the **hot loop**, while avoiding contention on a single atomic counter. Compilers can keep `local` in a CPU register or core-local storage. A single write to `partials[workerId]` per batch is far less sensitive to false sharing than millions of repeated writes.

However:

- If **live online metrics** are needed mid-run, merging at the end may be too stale. You can flush periodically by batch and document metric lag.
- For exact integers, use a wide enough type and overflow checks; Java's `Math.addExact` throws on overflow.
- For floats, changing partial merge order alters rounding. For reproducibility, specify reduction order, numerical algorithms, and tolerances.
- For non-associative operations (e.g., order-dependent string updates or transactional writes), you cannot arbitrarily split and merge without changing semantics.

**Batching** is a data strategy, not merely a hardware trick: it clarifies inputs, per-worker outputs, publication boundaries, and error handling.

## 9. Padding, Separation, and Alignment

When a worker genuinely must update a private slot repeatedly and consumers must observe it mid-flight, padding can help:

```text
Unpadded:
  worker0 -> counters[0]
  worker1 -> counters[1]  // likely shares cache line

Spaced by slot stride:
  worker0 -> counters[0]
  worker1 -> counters[16] // 128 bytes between the two longs
```

In low-level languages, types can specify **cache-line alignment** or place slots at controlled strides. In Java/C#/JavaScript, object layouts and byte alignments are runtime-dependent; spacing **elements in primitive arrays** is much more predictable than spacing independent objects.

Options at a glance:

| Approach | Idea | Pros | Trade-offs |
|---|---|---|---|
| **Thread-local accumulation** | Accumulate in private variable; merge at phase end | Cuts hot shared writes | Metrics are not immediately live |
| **Slot padding** | Space frequently written counters onto separate lines | Still allows live per-counter visibility | Wastes memory, grows footprint |
| **Per-worker write regions** | Worker owns private chunk/array | Clear ownership, batch-friendly | Requires merge/ownership handoff |
| **SoA or hot/cold split** | Separate columns written by different systems | Stops two systems fighting over multi-field lines | Per-record queries touch multiple columns |
| **Lower write frequency** | Coalesce updates before writing | Cuts coherence traffic | Changes metric freshness |
| **Sharded counter / LongAdder** | Multiple internal cells for one logical sum | Reduces contention on a hot sum | Needs merge, extra RAM; live reads aren't atomic snapshots |

### Padding Is Not Free

Consider **1 million counters**, each an 8-byte `long`:

- Unpadded primitive payload: `1,000,000 × 8 = 8,000,000 bytes` (decimal **8 MB**).
- Padded at **128 bytes/slot**: `1,000,000 × 128 = 128,000,000 bytes` (**128 MB**).

You inflate the payload **16x** even before allocator overhead. For large counter counts, padding pushes the working set out of cache, touches more memory pages, pressures the TLB, and slows read scans. Thus padding belongs on **a small number of super-hot write slots**, never on every domain record.

Some JVMs or libraries offer field-isolation hints such as `@Contended` in supported contexts; details depend on internal APIs and JVM flags. Never rely on a specific annotation as a portable Java guarantee—check runtime docs, activation flags, and measured layouts before using it.

## 10. Block Partitioning: Mind the Boundary Between Two Workers

Suppose a `float[] positions` array of 1 million elements is split across four workers, each mutating its own index range:

```text
Worker A: [0 ................ 249999]
Worker B: [250000 ........... 499999]
Worker C: [500000 ........... 749999]
Worker D: [750000 ........... 999999]
```

Logically, no two workers write the same element. Still, **elements on opposite sides of a boundary** can share a cache line. False sharing can occur **right at chunk borders**, especially if workers repeatedly mutate elements near those borders.

To reduce the risk:

1. Split into **large contiguous ranges**, avoiding interleaved patterns like Worker A taking even indices and Worker B taking odd indices (where both constantly hit the same cache lines).
2. Where the platform permits, consider aligning boundaries to multiples of cache-line element counts, **accounting for actual base addresses** and alignment rules.
3. Keep write ownership stable across a batch rather than bouncing elements across running workers.
4. If boundary elements are written **once per pass**, boundary false sharing is tiny; skip padding unless profiling proves a bottleneck.

**False sharing on contiguous block scans is much milder than even/odd interleaving**, because nearly all cache lines sit wholly inside one worker's slice; only a handful of border lines are shared. That is another reason contiguous range partitioning is a strong starting default.

## 11. SoA, AoS, and ECS: Layout Shapes False Sharing

In a simulation, each entity has `Position`, `Velocity`, `Health`, and `DisplayName`. Stored together in an AoS object, two different systems can mutate **different yet physically adjacent fields**:

```text
Core A / Movement: writes Position.x, Position.y
Core B / Damage:   writes Health.current
```

If those fields sit on one cache line, false sharing occurs **even though each system owns separate fields**. Splitting `Position` and `Health` into separate columns or buffers reduces false sharing between those two update patterns.

Do not jump to "SoA always eliminates false sharing," however:

- Two workers writing `positionsX[i]` and `positionsX[i+1]` can still share a line within the `x` column.
- If one system writes `x[]` and another writes `y[]` in separate arrays, line sharing drops in common layouts, though actual runtime layout/allocation still matters.
- **Archetype/chunk ECS** packs columns of a chunk for multi-component queries; how chunks are allocated and divided across workers governs which writes share lines.
- **Structural changes** can move entities between chunks or swap-remove rows, invalidating cached indices. Anti-false-sharing layouts must never corrupt `entity ID ↔ component` mappings.

Hence ECS designs need both **system read/write sets** and **chunk write-ownership rules**. Never run two systems concurrently merely because they "use two different arrays"; confirm they do not touch the same logical data or read torn state. Optimize locality and false sharing afterward.

### Suggested Phasing

```mermaid
flowchart LR
    A["Snapshot / start-of-phase data"] --> B["Partition chunks by write ownership"]
    B --> C["Workers process private regions"]
    C --> D["Per-worker partial results"]
    D --> E["Sync / reduction"]
    E --> F["Publish results for next phase"]
```

Reading an immutable snapshot and writing private output buffers also simplifies error handling and testing. When using **in-place updates**, define explicitly which consumers may read mid-update and when consistency is restored.

## 12. `Atomics` Does Not Cure False Sharing

In environments supporting `SharedArrayBuffer` and workers, JavaScript provides `Atomics` for supported atomic typed-array accesses. Two workers can write two separate indices of the same `Int32Array`:

```ts
// Shared-memory slot layout sketch passable to multiple workers.
const SLOT_STRIDE = 32; // 32 × 4 = 128 bytes between slots
const shared = new SharedArrayBuffer(
  Int32Array.BYTES_PER_ELEMENT * (SLOT_STRIDE + 1)
);
const counters = new Int32Array(shared);

// In worker A (holding reference to shared):
// Atomics.add(counters, 0, 1);

// In worker B (also holding reference to shared):
// Atomics.add(counters, SLOT_STRIDE, 1);
```

This is a **memory-layout sketch**, not a complete multi-worker script. In practice, share the same `SharedArrayBuffer` with workers via runtime APIs; in browsers, `SharedArrayBuffer` is gated by security/cross-origin isolation requirements. For atomic math, watch numeric bounds and wrap-around; `Int32Array` has signed 32-bit overflow semantics.

If `SLOT_STRIDE` were `1`, both slots would likely share a cache line. `Atomics.add` ensures **element-level atomicity**, while coherence still manages cache lines. Atomics on **two distinct slots** do not mean cores can write both concurrently without cache-line transfers.

If two workers increment **the same index**, that is true sharing; splitting them across two indices without a reduction rule **changes the data model**. Any split must pair with a merge step and a contract defining when totals are valid to read.

## 13. `LongAdder`, Atomic Counters, and Live Metrics

When many threads frequently increment **one logical counter**, a single `AtomicLong` becomes a contention hotspot. In Java, `LongAdder` is commonly used for high-contention counters by striping updates across internal cells and summing on read. It addresses **hot true sharing**—related to cache-line partitioning—without fitting every counting problem.

Caveats:

- `LongAdder.sum()` **is not an atomic snapshot across ongoing updates**. If a transaction requires a point-in-time consistent total, use proper synchronization/publication.
- Never rely on internal cell layout as an application-controlled contract; implementation details can vary.
- `AtomicLong` remains appropriate when you need single-variable atomic reads/writes and contention is modest.
- When live mid-run counts are unnecessary, **local accumulation + join + reduction** is often simpler than complex concurrent counters.

No counter class replaces **transactions** or idempotency when persisting to databases or message brokers. Do not conflate cache-line sharing with concurrent mutations to transactional business figures.

## 14. False Sharing, SIMD, and Memory Bandwidth

**SIMD** processes multiple homogeneous elements at once; contiguous `Float32Array` or `float[]` columns suit vector instructions well. Yet multiple workers executing vectorized loops over the same array still need clean write partitions:

```text
Worker A:  vector stores to elements 0..K-1
Worker B:  vector stores to elements K..N-1
```

If vector stores from A and B touch the same boundary cache line, false sharing can still occur even though vector lanes never overlap. Vector stores do not bypass cache coherence; they only widen individual store instructions.

On the flip side, if a workload mainly **reads** a huge array and writes into worker-private buffers, the bottleneck may be **DRAM bandwidth** rather than false sharing. Distinguish the symptoms:

| Observed symptom | Hypothesis to test |
|---|---|
| Adding cores drops throughput when writing adjacent counters | False sharing or coherence contention |
| Spacing slots apart raises throughput sharply | Likely false sharing; run control experiment |
| All workers scan large arrays and saturate bandwidth | Memory bandwidth bottleneck |
| Many threads block on one lock | Lock contention or guarded true sharing |
| Random array scans trigger heavy cache/TLB misses | Poor locality / oversized working set |
| SIMD is fast on 1 thread but scales poorly on many | Check bandwidth, coherence, chunking, NUMA |

**NUMA** (*Non-Uniform Memory Access*) adds another layer on multi-socket systems: where memory is allocated vs. which core runs the worker affects latency and bandwidth. NUMA is not false sharing, yet multi-core measurements can reflect both. Never tune thread affinity or NUMA allocation purely from guesses about cache lines.

## 15. Diagnosis: Proving It with Controlled Experiments

To isolate false sharing from other causes, follow a disciplined sequence:

1. **Pick a real hot path:** e.g., workers updating `processedCount[workerId]` per event or two systems writing nearby fields.
2. **Map every write:** tabulate `worker → address/logical slot → write frequency`. Confirm zero **data races or unintended true sharing** before optimizing.
3. **Create control variants:** keep operation counts and read memory identical, changing only the spacing between write slots; include a **local accumulation** variant if semantics allow.
4. **Control the benchmark protocol:** keep warm-ups, worker count, duration, inputs, partitions, JDK/runtime version, and CPU settings as stable as possible.
5. **Run multiple trials and alternate order:** avoid always running variant A on a cool CPU and variant B on a throttled warm CPU.
6. **Track metrics:** throughput, latency, CPU cycles, utilization, allocations/GC, and **coherence/HITM events** if PMU/profiling tools support them.
7. **Measure the whole pipeline:** does padding speed up writes while bloating footprint/GC/TLB and slowing reads?
8. **Re-verify correctness:** identical processed counts, zero lost updates, no misread slots, valid publication order.

Hardware PMU events tied to cache-line ownership, invalidations, and **HITM** (*Hit Modified*) can strengthen evidence of false sharing on supported CPUs. However, event names, sampling accuracy, and tooling (such as Linux cache-to-cache analysis) **depend on CPU architecture, OS, and PMU permissions**. Not every environment can directly count "false sharing events." Generic cache misses or CPU utilization alone **are not proof**.

### Recommended Benchmark Matrix

| Variant | Write target | Update frequency | Extra memory | What to measure |
|---|---|---|---|---|
| A: Adjacent slots | `counter[workerId]` | Per element | Low | Throughput, coherence, CPU |
| B: Strided slots | `counter[workerId * stride]` | Per element | Higher | Reduction in cache-line transfers |
| C: Thread-local then merge | Local var + end-of-batch store | Per batch | Low/moderate | Throughput and publication latency |
| D: Private chunk write range | Array split into contiguous slices | Per element/chunk | Layout-dependent | Boundary false sharing and locality |

Never populate tables with guessed numbers. When results vary across runs or hardware, report the spread instead of cherry-picking the prettiest run.

## 16. Testing Concurrency Contracts

Layout changes made to prevent false sharing **must never change domain results**. For multi-worker counting models, test:

| Scenario | Expected behavior |
|---|---|
| Two threads write two different slots | Neither corrupts the other's slot; post-join sum is exact |
| 1 worker instead of 2 | Same exact value; independent of padding |
| More workers than preallocated slots | Reject config or allocate enough slots; never collide on indices |
| Slot stride changed from 1 to 16 | Logical output unchanged |
| Smaller final batch | No double-counting or dropped elements |
| Empty dataset | Sum equals 0; no unnecessary update loops |
| Sum exceeds numeric range | Overflow policy triggers or wider integer type handles it |
| Retry an already committed batch | No double-counting if contract requires idempotency |
| Reader checks sum mid-run | Explicit snapshot or synchronization protocol governs reads |
| ECS moves entity/chunk mid-run | Never writes wrong entity or stale index |
| Multiple workers write same logical counter | Proper atomic/lock/reduction used; padding never replaces sync |

When validating slot data, merge only after **all workers have finished**, or use an explicitly defined synchronized read protocol. Reading partial counters while writers run can observe mixed timestamps even if each read is atomic.

A clean contract for per-worker partitioning:

```text
Input records = disjoint union of assigned partitions.
Each record has exactly one owning worker.
Each worker emits exactly one partial result per completed batch.
All partial results merge exactly once per batch key.
```

That is the **logical contract**. Padding and cache-line alignment are optimizations that may change freely without breaking any of those invariants.

## 17. Common Mistakes

1. **Assuming two distinct variables cannot contend on a cache line:** coherence operates on cache lines, not logical variables.
2. **Confusing false sharing with data races:** false sharing can happen even when every write is valid and exclusively owned; data races are correctness bugs that must be fixed first.
3. **Using padding to "fix" lost updates:** two threads incrementing the same variable still need atomics/locks or split-and-merge.
4. **Assuming cache lines are always 64 bytes on every CPU:** line size and cache geometry depend on hardware.
5. **Assuming two Java object fields always share or never share a line:** JVM layout is not byte-pinned by the language spec.
6. **Splitting arrays even/odd across two workers:** forces both cores to hammer the same lines; contiguous chunks avoid most line collisions.
7. **Padding every element:** balloons memory, cuts cache density, and increases cache/TLB misses.
8. **Measuring two threads in a single run:** scheduler jitter, JIT, SMT, and CPU frequency skew results.
9. **Blaming every throughput drop on false sharing:** lock contention, true sharing, GC, bandwidth, or NUMA may be the real bottleneck.
10. **Thinking `volatile`/atomics stop cache-line bouncing:** atomic correctness does not eliminate line-ownership transfers.
11. **Treating `LongAdder.sum()` as a transactional snapshot mid-update:** live sums may not represent an atomic point in time.
12. **Letting two workers write two ECS columns without checking read/write sets:** optimized layout never substitutes for synchronization and system contracts.
13. **Forgetting chunk boundaries:** adjacent elements across borders can share one cache line.
14. **Optimizing microbenchmarks while hurting end-to-end workflows:** cutting counter write cost while inflating allocations, GC, and scans can slow the overall system.

## 18. Practice Exercises

A simulation platform has **8 workers** processing events in batches. Each worker receives a private data slice and updates `processedCount[workerId]` after **every event**. Event volume reaches 100 million per hour. Meanwhile, a dashboard checks overall progress roughly once per second and does not need instant updates on every single event.

1. Draw a diagram assuming eight 8-byte `long`s sit in one 64-byte cache line. Explain why hardware may bounce write ownership across cores even though each worker writes its own element.
2. Distinguish false sharing, true sharing, and data races in this system. State which affect correctness vs. performance.
3. Propose three designs: **adjacent slots**, **128-byte spaced slots**, and **local accumulation + end-of-batch flush**. Specify the update contract and when the dashboard may read.
4. Using a stride of 16 `long` elements for 8 workers, counting element payload only: what is the minimum array length to hold indices `0,16,32,...,112`? Compare with 8 unpadded slots. Note the difference between minimum required elements and padded per-slot allocation.
5. With 1 million counters instead of 8, explain why 128-byte slot padding can make the program **slower**, even though it lowers cache-line collisions.
6. Based on the Java 17 demo, design a benchmark with multiple warm-ups, varied worker counts, and both stride variants. List the hardware/runtime details to report alongside results.
7. Switch the system to SoA with `positionX[]`, `positionY[]`, and `health[]`. If Movement and Damage run concurrently, determine their read/write sets and safe chunking before optimizing false sharing.
8. When padding does not improve speed, list at least four alternative hypotheses and measurements to test each.
9. If the dashboard needs an **exact total at a consistent point in time**, design a snapshot-publication or synchronization boundary instead of reading live partial counters mid-write.

**Self-check hint:** eight slots spaced 16 elements apart use indices `0` through `112`, requiring an array of at least **113 `long` elements**, or **904 payload bytes**; allocating a full 16-element region **per** worker takes `8 × 16 × 8 = 1024 bytes`. Eight adjacent slots need only **64 payload bytes**. Those two padding calculations reflect different allocation rules—state explicitly which you are computing. Whether wider spacing actually speeds things up still requires benchmarking.

**Key takeaway:** false sharing occurs when tasks modify **different logical variables** while hardware coordinates write ownership on **the same cache line**. It is primarily a **memory-layout and write-frequency** issue, not proof of a data race. Guarantee correctness first via ownership contracts and synchronization, prefer local accumulation and batched writes, add padding only on hot slots when measurements justify it, and verify the impact on throughput, cache/TLB, ECS, and the full pipeline.
