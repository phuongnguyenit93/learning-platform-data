# Identifying Overhead from Boxing, Copying, and Representation Conversion

In a data-processing application, a function summing array elements may take only a few milliseconds, yet the pipeline containing it burns heavy CPU, allocates hundreds of megabytes of temporary data, or suffers garbage collection pauses. The root cause sometimes lies not in the addition itself, but in **boxing primitive values into objects**, **copying data repeatedly**, or **converting back and forth between representations** just to cross library, API, or storage boundaries.

For example, a Java backend may load millions of integers into `List<Long>`, convert them into `long[]` for batch processing, and build another `List<Long>` to hand back to an API. A JavaScript system may parse `ProgressRow[]` from JSON, construct SoA `TypedArray`s, run a blazingly fast kernel, and then rebuild objects for `JSON.stringify()`. In both cases, **the conversion layer's cost** can exceed the computation that was optimized.

In the **Data Oriented Programming (DOP)** track, data has clear contracts, transformations are separated from models, and mutable state is controlled. However, keeping code readable and data immutable does not mean allocating brand-new objects at every step. This lesson in the **Diagnostics** chapter shows how to **distinguish the three cost categories**, locate them via profiling/benchmarking, and decide when to keep AoS, adopt SoA/AoSoA, batch, or apply ECS or SIMD.

> **Focus:** Counting `new` calls or spread operators is not enough to understand performance. You must know **which objects are created, how many bytes are copied, who owns the data, how many representation conversions occur, and each stage's share of total pipeline time**. An optimization is valid only if outputs still satisfy the contract.

## 1. Three Cost Categories: Boxing, Copying, and Representation Conversion

Three related operations that are **not synonymous**:

| Cost category | Nature | Example | Signals to investigate |
|---|---|---|---|
| **Boxing** | Representing a primitive value as an object/wrapper or crossing an API requiring object types. | `long` → `Long` in Java; `int` → `Integer` in generic collections. | Extra objects/references, indirect reads, allocations, and GC; may also be eliminated by JIT. |
| **Unboxing** | Reading the primitive value from a wrapper object. | `Long.longValue()` when summing numbers in `List<Long>`. | Extra memory accesses, potential null errors, harder contiguous optimization. |
| **Copying** | Creating a new backing store or copying entries/bytes from an existing structure. | `array.slice()`, `new Map(existing)`, `structuredClone()`. | Bytes/operation, CPU memcpy, peak memory, GC, or write bandwidth. |
| **Representation conversion** | Changing layout/type/schema to satisfy a processing step or data boundary. | `ProgressRow[]` → `TypedArray`s, JSON → objects, `List<Long>` → `long[]`. | Requires scanning data, type checks, numeric casts, allocations, and often copying. |

A single operation **can span multiple categories**: converting `List<Long>` to `long[]` simultaneously **unboxes each element** and **writes values into a new buffer**. Converting AoS to SoA allocates columns, loads source objects, and copies/transforms each field. Conversely, creating a **view** over an existing buffer can change how data is viewed **without copying payload bytes**.

What needs measuring is not only total runtime, but **where costs originate**: which API demands wrapper objects, which step requires an independent copy, and which step converts back and forth without adding business value.

## 2. Mapping the Data Path Before Optimizing

A data-flow diagram exposes **boundaries where allocations or conversions may arise**:

```mermaid
flowchart LR
    A[JSON / DB rows] --> B[Decode into AoS objects]
    B --> C[Map / filter / copy]
    C --> D[Convert to SoA columns]
    D --> E[Batch / SIMD kernel]
    E --> F[Pack result objects]
    F --> G[Serialize / store / send]
```

At every arrow, ask:

1. **What is the source shape?** Objects, primitive arrays, `Map`, SQL rows, binary buffers, or ECS chunks?
2. **What is the target shape?** Do numeric types, bit widths, byte order, row order, or units change?
3. **Does it allocate?** Object headers, result arrays, buffer slabs, metadata, and ID lists?
4. **Does it copy payload?** Reference copy only, shallow record copy, or full byte copy?
5. **Can information be lost?** `float64` → `float32`, `bigint` → `number`, missing → null?
6. **How many times is the converted data reused?** One kernel call or dozens of scans?
7. **Who may mutate it?** Are there aliases to the source buffer or stale snapshots?

Transition steps can also carry **contract validation costs** (e.g., checking `secondsSpent` is non-negative) and **index maintenance costs**. Never drop required checks just to make a benchmark fast; measure them accurately at business boundaries.

## 3. Java: When Does Boxing Happen?

In Java, primitive types like `int`, `long`, and `double` differ from wrapper classes `Integer`, `Long`, and `Double`. Standard generic collections like `List<Long>` store **references to wrapper objects**, not a contiguous primitive `long` array.

```java
long value = 42L;
Long boxed = value;       // Autoboxing: semantically Long.valueOf(value)
long again = boxed;       // Unboxing: semantically boxed.longValue()

List<Long> numbers = new ArrayList<>();
numbers.add(42L);        // Insertion via an API requiring Long
long sum = numbers.get(0); // Fetch Long then unbox to long
```

Boxing **can** allocate objects, though you must not assume the runtime allocates a fresh object every time autoboxing appears in source:

- `Long.valueOf()` and `Integer.valueOf()` may cache objects for certain value ranges; that range must not be assumed to cover the entire domain.
- The JIT can inline and apply escape analysis or scalar replacement to eliminate temporary objects **when provably safe**.
- When wrappers are retained long-term in collections, inspect **live objects and retaining references**; local optimizations often cannot eliminate every allocation.
- `null` is legal in `List<Long>` but cannot become `long` without an explicit handling policy.

Example:

```java
List<Long> values = Arrays.asList(10L, null, 20L);
long total = 0L;
for (Long value : values) {
    total += value; // NullPointerException when unboxing null.
}
```

This is not solely a performance issue. **Replacing `List<Long>` with `long[]` changes the contract** if `null` previously meant "unknown value." You need a separate validity column, a well-defined sentinel, or an input rejection rule prior to conversion.

## 4. Standalone Java 17 Example: Primitive vs. Wrapper Data

The code below shows **the same aggregation** over two representations while making conversion points explicit. It is a correctness example, **not a reliable single-run microbenchmark**.

```java
// BoxingDiagnostics.java — Java 17+
import java.util.ArrayList;
import java.util.List;

public final class BoxingDiagnostics {
    private BoxingDiagnostics() {}

    static long sumPrimitive(long[] values) {
        long total = 0L;
        for (long value : values) {
            total += value;
        }
        return total;
    }

    static long sumBoxed(List<Long> values) {
        long total = 0L;
        for (Long value : values) {
            if (value == null) {
                throw new IllegalArgumentException("Null is not allowed");
            }
            total += value; // Semantic element-wise unboxing.
        }
        return total;
    }

    static List<Long> toBoxed(long[] values) {
        List<Long> result = new ArrayList<>(values.length);
        for (long value : values) {
            result.add(value); // Autoboxing when adding to List<Long>.
        }
        return result;
    }

    static long[] toPrimitive(List<Long> values) {
        long[] result = new long[values.size()];
        for (int i = 0; i < result.length; i++) {
            Long value = values.get(i);
            if (value == null) {
                throw new IllegalArgumentException("null at index " + i);
            }
            result[i] = value; // Unboxing + writing into new array.
        }
        return result;
    }

    public static void main(String[] args) {
        long[] primitive = {10, 20, 30, 40};
        List<Long> boxed = toBoxed(primitive);
        long[] converted = toPrimitive(boxed);

        long a = sumPrimitive(primitive);
        long b = sumBoxed(boxed);
        long c = sumPrimitive(converted);

        if (a != 100L || b != a || c != a) {
            throw new AssertionError("Representations produced different results");
        }
        System.out.println("sum=" + a + ", rows=" + boxed.size());
    }
}
```

Run the program:

```text
javac BoxingDiagnostics.java
java BoxingDiagnostics
```

With `long[]`, the numeric payload is **8 bytes per element**. A typical `List<Long>` stores **a reference** per element and may hold distinct `Long` objects, plus object headers/alignment and collection backing overhead; actual memory depends on JVM, compressed oops, collection type, caching, and JIT optimizations. Therefore **never multiply "element count × a fixed Long size" and treat it as exact heap bytes**.

Algorithmically, `toBoxed` and `toPrimitive` visit all `n` elements, typically **O(n)** time. Sizing `new ArrayList<>(values.length)` reduces repeated backing-array growth during insertion, yet **does not eliminate** per-element processing work.

## 5. Java Streams: Does the Pipeline Use Primitive Specialization?

In Java Streams, stream type affects whether numbers pass through wrappers:

```java
long[] values = {10, 20, 30};
long a = java.util.Arrays.stream(values).sum(); // LongStream, primitive

List<Long> boxed = List.of(10L, 20L, 30L);
long b = boxed.stream()
              .mapToLong(Long::longValue) // Converts to LongStream
              .sum();

long c = boxed.stream()
              .reduce(0L, Long::sum); // Stream<Long>, boxed Long accumulator

System.out.println(a == b && b == c); // true
```

`Stream<Long>` and `reduce` via wrappers **can incur extra boxing/unboxing** relative to `LongStream`, though exact optimizations depend on the JIT, functions, hotness, data, and JVM version. Conversely, `mapToLong` still reads existing wrappers when the source is `List<Long>`; it **does not undo wrappers that were already allocated upstream**.

Never conclude from syntax alone that "Streams are always slower than `for`" or "`for` loops never box." A `for (Long x : values)` loop still unboxes; a stream pipeline over a primitive array can use primitive specialization. **Profile actual allocation events and CPU on the real data path.**

## 6. JavaScript: How `number`, Wrappers, and Intermediate Arrays Differ from Java

JavaScript has primitive `number` values and `new Number(...)` wrapper objects, yet **do not equate engine number optimization with Java `Long`**. A `number` in source does not guarantee a dedicated heap object per value; V8 and other engines represent, optimize, and specialize numbers in multiple ways.

```js
const primitive = 42;
const wrapped = new Number(42);

console.log(typeof primitive); // "number"
console.log(typeof wrapped);   // "object"
console.log(primitive === wrapped); // false
console.log(primitive === wrapped.valueOf()); // true
```

For large numeric datasets, a major factor is **container structure and access pattern**:

| JS representation | Meaning | Costs worth inspecting |
|---|---|---|
| `number[]` | Standard JS array; engine chooses internal backing | Element-kind transitions, array holes, conversions, GC, JIT optimizations. |
| `Array<object>` | Each row is an object with properties | Object graph, property access, allocations, cold fields. |
| `Uint32Array` / `Float32Array` | Typed contiguous numeric bytes | Buffer allocation, conversion cost, width/numeric differences. |
| `Map` / `Set` | Keyed lookup and value sets | Entry metadata, hashing, indirection, structural copies. |
| `DataView` | Explicit offset and byte-order reads/writes | Bounds checks, decoding, boundary conversions. |

Calls to `filter()` and `map()` on JS arrays **typically allocate new result arrays**; object elements inside may only be **copied by reference**, not deep-cloned. When a pipeline chains `filter → map → reduce` over millions of elements, intermediate arrays can generate significant traffic even without Java-style per-number wrapper boxing.

## 7. Shallow Copy, Deep Copy, and Payload Copy

These three expressions do not share the same semantics:

```js
const original = {
  learnerId: "L-01",
  progress: { secondsSpent: 120 }
};

const shallow = { ...original };
const deep = structuredClone(original);

console.log(shallow !== original);              // true
console.log(shallow.progress === original.progress); // true
console.log(deep.progress === original.progress);    // false
```

**Spread** allocates a new outer object while reusing references to nested objects. `structuredClone` creates a cloned graph for supported value types, incurring traversal/allocation proportional to structure and rejecting unsupported types. For `Map`:

```js
const first = new Map([
  ["L-01", { secondsSpent: 120 }],
  ["L-02", { secondsSpent: 60 }]
]);

const second = new Map(first);
console.log(second !== first); // true
console.log(second.get("L-01") === first.get("L-01")); // true
```

`new Map(first)` creates a new Map table and copies entry **references**, without deep-cloning values. For a Map of `n` entries, copying typically traverses **O(n)** entries. An immutable-state design that clones an entire huge Map after every single-key update can drive high allocation rates even when version isolation is genuinely helpful.

In DOP, balanced strategies include **selective structural path copying**, persistent collections, batching updates, or mutating a **function-owned working buffer** before publishing a fresh snapshot at the boundary. Never mutate an object still treated as immutable by another reader.

## 8. Zero-Copy Views: `subarray` vs. `slice`

A common optimization skips copying when viewing a slice of data. Yet **views share the underlying memory**, creating a different ownership contract than an independent copy.

```js
const source = Uint32Array.from([10, 20, 30, 40]);
const view = source.subarray(1, 3);
const copy = source.slice(1, 3);

console.log([...view]); // [20, 30]
console.log([...copy]); // [20, 30]

source[1] = 999;
console.log(view[0]);   // 999: shares backing buffer
console.log(copy[0]);   // 20: independent
```

`TypedArray.prototype.subarray` creates a **new view** with its own metadata without copying payload bytes. `TypedArray.prototype.slice` allocates new storage and copies elements. `Array.prototype.slice` on ordinary JS arrays also creates a new array, usually shallow-copying element references.

In Node.js, `Buffer.subarray()` also creates a view over shared storage. When decoding bytes, `DataView` and `TypedArray` must respect `byteOffset`/`byteLength`; a subarray need not start at byte 0 of the root `ArrayBuffer`.

**Zero-copy does not mean zero-cost.** Costs can still come from view creation, bounds/offset checks, type conversions, buffer pinning/lifetimes, cross-thread synchronization, hidden copies in libraries, and scattered access. If a buffer is reused before a reader finishes, zero-copy corrupts data no matter how fast the benchmark runs.

## 9. Cost Table for a Learning Pipeline

Suppose each request reads `ProgressRow[]` from JSON and sums learning time for a course. A pipeline might look like:

```text
JSON bytes
  -> JSON.parse (AoS objects + strings)
  -> rows.filter(...) (new result array)
  -> toColumns(...) (three new TypedArrays)
  -> sumColumns(...) (fast kernel)
  -> {matched, totalSeconds} (result object)
  -> JSON.stringify(...) (output string)
```

Map each stage to its cost categories:

| Stage | Possible allocations | Possible copies/conversions | Diagnostic question |
|---|---|---|---|
| `JSON.parse` | New objects/arrays/strings | JSON bytes → objects | Could SQL filter before shipping payload? |
| `filter` | New array | Copies references of selected items | Is an intermediate array needed, or just a count? |
| `toColumns` | Buffers for each column | AoS → typed numeric columns | Are columns reused across multiple operations? |
| `sumColumns` | Usually little temp data if written cleanly | Scans numeric columns | Limited by CPU, cache, or DRAM? |
| `JSON.stringify` | Output string/bytes | Objects → JSON | Must we build separate objects before encoding? |
| Retry/queue/cache | Snapshots, logs, entries | Extra copies across boundaries | Is data retained long-term or reprocessed? |

**Never simply sum allocations across all stages to estimate live set.** Objects and buffers die at different times, and some data may be shared. Moreover, compilers or native implementations may optimize certain steps. Use **real allocation profiling** to confirm where memory goes.

## 10. Node.js 20+ Example: Kernel Speed vs. Conversion Pipeline

This self-contained program uses identical logical data and produces identical outputs. It compares:

1. **AoS Kernel:** aggregates directly over existing objects.
2. **SoA Kernel:** aggregates over pre-converted columns.
3. **AoS Pipeline:** aggregates objects then serializes output.
4. **SoA Pipeline:** allocates **three fresh TypedArrays every time**, aggregates, and serializes.

```js
// diagnose.mjs — Node.js 20+, zero external dependencies.
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const n = Number(process.argv[2] ?? 200_000);
if (!Number.isSafeInteger(n) || n < 1000 || n > 2_000_000) {
  throw new Error("Usage: node diagnose.mjs <count 1000..2000000>");
}

function makeRows(count) {
  const rows = new Array(count);
  for (let i = 0; i < count; i++) {
    rows[i] = {
      courseCode: i % 12,
      completed: i % 4 === 0,
      secondsSpent: i % 2000
    };
  }
  return rows;
}

function toSoA(rows) {
  const courseCode = new Uint16Array(rows.length);  // 2 bytes/row
  const completed = new Uint8Array(rows.length);    // 1 byte/row
  const secondsSpent = new Uint32Array(rows.length); // 4 bytes/row
  for (let i = 0; i < rows.length; i++) {
    courseCode[i] = rows[i].courseCode;
    completed[i] = rows[i].completed ? 1 : 0;
    secondsSpent[i] = rows[i].secondsSpent;
  }
  return { courseCode, completed, secondsSpent };
}

function sumAoS(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;
  for (const row of rows) {
    if (row.courseCode !== 3) continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}

function sumSoA(cols) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;
  for (let i = 0; i < cols.courseCode.length; i++) {
    if (cols.courseCode[i] !== 3) continue;
    matched++;
    if (cols.completed[i] !== 0) completed++;
    totalSeconds += cols.secondsSpent[i];
  }
  return { matched, completed, totalSeconds };
}

function pipelineAoS(rows) {
  return JSON.stringify({ version: 1, summary: sumAoS(rows) });
}

function pipelineSoA(rows) {
  const cols = toSoA(rows); // Conversion cost INCLUDED in timing.
  return JSON.stringify({ version: 1, summary: sumSoA(cols) });
}

function percentile(sorted, q) {
  return sorted[Math.max(0, Math.ceil(q * sorted.length) - 1)];
}

function describe(values) {
  const s = [...values].sort((a, b) => a - b);
  return {
    samples: s.length,
    medianMs: Number(percentile(s, 0.5).toFixed(3)),
    p95Ms: Number(percentile(s, 0.95).toFixed(3)),
    minMs: Number(s[0].toFixed(3)),
    maxMs: Number(s[s.length - 1].toFixed(3))
  };
}

const rows = makeRows(n);
const cols = toSoA(rows); // Prepare columns outside microbenchmark.
const expected = sumAoS(rows);
assert.deepStrictEqual(sumSoA(cols), expected);
assert.equal(pipelineAoS(rows), pipelineSoA(rows));

const cases = [
  { name: "kernel_AoS", run: () => sumAoS(rows) },
  { name: "kernel_SoA", run: () => sumSoA(cols) },
  { name: "pipeline_AoS", run: () => pipelineAoS(rows) },
  { name: "pipeline_SoA", run: () => pipelineSoA(rows) }
];

for (let i = 0; i < 12; i++) {
  for (const testCase of cases) testCase.run(); // Warm-up.
}

const times = Object.fromEntries(cases.map(c => [c.name, []]));
let sink = 0;
for (let round = 0; round < 36; round++) {
  const order = round % 2 === 0 ? cases : [...cases].reverse();
  for (const testCase of order) {
    const start = performance.now();
    const result = testCase.run();
    times[testCase.name].push(performance.now() - start);
    sink += typeof result === "string"
      ? result.length
      : result.totalSeconds + result.completed;
  }
}

const summary = Object.fromEntries(
  cases.map(c => [c.name, describe(times[c.name])])
);
console.log(JSON.stringify({
  n, expected, payloadBytesInSoA: n * 7, summary, sink
}, null, 2));
```

Run from the directory containing the demo file:

```text
node --version
node diagnose.mjs 1000
node diagnose.mjs 200000
node diagnose.mjs 1000000
```

In this SoA model, the three columns hold **2 + 1 + 4 = 7 bytes per row** of payload, excluding `TypedArray`/`ArrayBuffer` wrappers, alignment, source objects, and engine overhead. One million rows equals **7,000,000 bytes** of column payload (~**6.68 MiB**). This is a **type-size calculation**, not an observed `heapUsed` figure.

**Reading the results correctly:** `kernel_SoA` runs on pre-built columns; `pipeline_SoA` pays buffer allocation and row-by-row conversion every time. If `kernel_SoA` is faster while `pipeline_SoA` is not, that is **evidence that conversion dominates in the single-use workload**, not a reason to deny SoA locality benefits when data already lives in columns.

The example uses identical small integers, verifies matching outputs, and consumes results at the end of every trial. Still, **36 rounds in one process are insufficient for strong statistical claims**, especially for p95/p99. Run multiple independent processes, inspect CPU/GC/JIT noise, and benchmark the real app before making rollout decisions.

## 11. Do Not Swap Boundaries: Kernel Speed vs. Full-Pipeline Cost

Tabulate each experiment with explicit boundaries:

| Experiment | Includes layout conversion? | Includes encoding? | Right question |
|---|---|---|---|
| `kernel_AoS` | No | No | How fast is aggregation once objects exist? |
| `kernel_SoA` | No | No | How fast is aggregation once columns exist? |
| `pipeline_AoS` | No | Yes | How long do compute + encode take on the AoS path? |
| `pipeline_SoA` | **Yes, every call** | Yes | Does converting to columns then summing pay off for single use? |
| Real API | May include decode, DB, auth, cache, queue | Yes + network | Do users get responses faster? |

Never compare `kernel_SoA` directly against `pipeline_AoS` and claim an architecture rewrite will cut latency by that ratio. Never place data construction inside the timed region of only **one** variant when both production paths bear the same construction responsibility.

A solid diagnostic habit is adding separate **timing spans** for `decode`, `convert`, `kernel`, `encode`, and `commit`, alongside measuring the **full operation**. Sequential request stages roughly sum to total time, while overlapping async stages must not be double-counted. **Stage p95s do not sum into request p95**; collect end-to-end latency directly.

## 12. When Does Conversion Pay Off? Amortization Model

Suppose one AoS-to-SoA conversion takes time `C`, the AoS kernel takes `T_A` per pass, and the SoA kernel takes `T_S` per pass. If the converted SoA data is reused **`m` times**:

```text
Total AoS:                 m × T_A
Total SoA with conversion: C + m × T_S

SoA wins if:
    C + m × T_S < m × T_A

When T_A > T_S:
    m > C / (T_A - T_S)
```

**Hypothetical numeric example**, not a benchmark: `C = 20 ms`, `T_A = 6 ms`, `T_S = 2 ms`. Then `m` must be **greater than 5**, i.e., at least **6 passes** (for integer `m`), before SoA yields lower total time in this simplified model.

In real apps, also account for **buffer memory retention, cache-miss risk, reverse-conversion cost for outputs, mutations between passes, concurrent readers, and GC**. Keeping columns natively in storage lowers `C` on the request path while raising SoA maintenance cost on writes or entity mutations. Amortization models must therefore reflect **lifecycle and read/write ratios**, not a single kernel invocation.

## 13. GC and Allocation: Separate Newly Allocated Bytes from Live Bytes

These concepts are frequently confused:

| Quantity | Meaning | Examples driving increase |
|---|---|---|
| **Allocated bytes / operation** | Memory allocated during one operation | `new Map(old)`, wrapper objects, result arrays, SoA buffers. |
| **Allocation rate** | Bytes allocated per second | Concurrent requests creating temporaries. |
| **Live set** | Memory kept alive by live references | Old snapshots, caches, queues, readers holding `subarray`. |
| **Peak memory** | Maximum footprint during the window | AoS and SoA both live simultaneously during conversion. |
| **GC pause / GC CPU** | Runtime reclamation cost | Allocation frequency and survivor characteristics. |

For instance, a pipeline may allocate `7 MiB` of SoA buffers and drop references right after returning results. **Peak memory** still spikes while AoS and SoA coexist; **long-term live set** does not rise proportionally. Another pipeline keeping every snapshot for undo can have a huge live set despite a low allocation rate.

Modern GCs do not always pause the entire app to scan the whole heap. Generational collection, concurrent marking, allocation regions, and runtime optimizations shift costs. **Never conclude "fewer objects automatically lowers p99"**: if the replacement increases CPU work, scattered accesses, or contention, tail latency can worsen.

## 14. Java: Using JFR and JMH to Find Real Allocations and Boxing

To find **which wrappers are actually allocated in the JVM**, combine:

1. **Java Flight Recorder (JFR):** captures allocation, CPU, and GC samples/events on supported runtimes. TLAB/outside-TLAB events do not necessarily count every single object; understand settings and sampling.
2. **GC logging:** tracks frequency, pauses, and heap before/after GC. On HotSpot/JDK 9+, `-Xlog:gc*` configures GC logging.
3. **Allocation/CPU profilers:** identify call paths creating wrappers, arrays, collections, or conversions.
4. **JMH:** tests isolated kernels with warm-up, measurement, forks, and blackhole/return consumption; also benchmark variants **including data conversion** if that reflects the real question.

Illustrative JDK 17+ command to run a compiled program with profiling:

```text
java -Xlog:gc -XX:StartFlightRecording=filename=diagnostics.jfr,settings=profile BoxingDiagnostics
```

This command is **illustrative for learners to run**, not data captured by the lesson. JFR config, event names, sampling rates, and analysis tools must match the actual JDK. `JMH` is an external library/harness, **not bundled in the standard JDK**; never call `System.nanoTime()` once and declare the JVM fully warmed up.

When comparing `List<Long>` and `long[]`, separate **traversal time**, **conversion time from source**, **wrapper lifetimes**, and **DTO reconstruction cost**. The JIT eliminating temporaries in a microbenchmark does not guarantee the same elimination when objects enter Maps, callbacks, or real-app collections.

## 15. JavaScript: Profilers, Memory Counters, and Measurement Limits

In Node.js, use CPU profiles, heap snapshots, or allocation timelines to find **which objects and TypedArrays are created**. `process.memoryUsage()` gives point-in-time metrics, with caveats:

- `heapUsed` does not account for all `ArrayBuffer`/TypedArray backing storage identically across versions; inspect `arrayBuffers`, `external`, and `rss` per published definitions.
- `heapUsed_after - heapUsed_before` **is not** total bytes allocated during execution: GC may run in between, erasing transient allocations from the delta.
- Triggering manual GC between benchmark rounds alters runtime behavior, polishing a metric while failing to reflect real load.
- Heap snapshots carry heavy overhead and pause execution; choose capture timing carefully, especially on live services.

Useful observation table:

| Observation source | Question | Evidence type |
|---|---|---|
| CPU profile | Is time in `toSoA`, `JSON.parse`, or `sumSoA`? | Sampled stacks and CPU shares. |
| Allocation profile | Which objects/buffers are allocated heavily? | Sampled or instrumented allocation stats. |
| Memory timeline | Are new columns retained across requests? | Heap, buffer, RSS, and snapshot curves. |
| GC logs/traces | Do pauses coincide with slow requests? | GC events and latency distributions. |
| End-to-end tracing | What fraction of API time goes to layout conversion? | Conversion, kernel, encode, DB spans. |

**Establish causality via controlled experiments:** if the hypothesis is that `toSoA` allocates too many buffers, test safe-ownership buffer reuse or long-lived column storage, then re-measure both allocations and p95. Simply spotting `ArrayBuffer` on the heap does not prove it is the bottleneck.

## 16. Diagnosing Unnecessary Copies at Immutability Boundaries

DOP encourages **preventing uncontrolled mutation**, with several implementation levels:

| Strategy | Advantage | Costs to measure |
|---|---|---|
| Deep-clone entire state per command | Strong isolation across branches | O(n) copies, peak RAM, GC, huge payloads. |
| Shallow-clone modified path | Preserves old versions at boundaries | Maps/arrays still copy entries at modified tiers. |
| Persistent structures / structural sharing | Reuses unchanged branches | Intermediate nodes, pointer chasing, locality, old-version retention. |
| Local mutable accumulator | Zero new objects per addition | Must prove no mutable alias leaks on publish. |
| Chunk-level copy-on-write | Copies only mutated chunks | Chunk clone cost, metadata, snapshot lifetimes. |
| Double buffering | Writer edits private buffer, readers read published buffer | Two buffer sets, synchronization, reuse rules. |

A key optimization is **eliminating repeated copies inside hot loops**: instead of calling `new Map(old)` per event, batch related events onto a privately owned working structure and publish one snapshot at commit. Note this changes **publication granularity**. If each command must emit its own revision or event, batching indiscriminately violates semantics.

When using shallow copies containing mutable child objects, two snapshots can still corrupt each other through aliases. **Remove a copy only after proving ownership, immutability, or synchronization**, never just because a small single-threaded test happened to pass.

## 17. AoS, SoA, AoSoA, and Real Access Costs

In simulations or analytics engines, layout dictates how much data gets touched:

| Layout | Potential advantage | Costs not to overlook |
|---|---|---|
| **AoS** (`Particle[]`) | Convenient multi-field reads per entity; natural object APIs. | Object/header/reference RAM overhead and cache misses. |
| **SoA** (`x[]`, `vx[]` arrays) | Contiguous numeric column scans, batch-friendly, vectorizable. | Column construction/conversion, length sync, entity ID mapping. |
| **AoSoA** (columns inside small chunks) | Block-sized working sets matching fixed systems. | Chunk metadata, tail lanes, entity migration. |
| **ECS archetype/chunk** | Scans only components a system needs; high locality. | Queries, structural changes, mapping updates, scheduling. |

If `MovementSystem` reads only `Position` and `Velocity`, SoA/AoSoA cuts cold-field loads. Yet if every frame ingests JSON objects, converts to columns, runs one pass, and rebuilds objects, **conversion cost can overwhelm kernel gains**.

When ECS deletes entities via **swap-and-pop**, the last element shifts physical slot. Every `entity ID → slot` map must update; external indices may need versions/generations to catch stale handles. A benchmark measuring only `x[i] += vx[i] * dt` hides the **full-tick cost** of entity creation/deletion, queries, synchronization, and snapshot/rendering.

## 18. SIMD and Narrowing Numeric Widths: Does Faster Preserve Meaning?

Converting `number[]` or `double[]` into `Float32Array`/`float[]` halves payload bytes and unlocks wider SIMD lanes. Yet this **changes more than layout**: `float32` has fewer precision bits than `float64`, rounding values immediately on write.

```js
const precise = 16_777_217;
const narrow = Float32Array.of(precise);

console.log(narrow[0]); // 16777216 (float32 cannot represent this exact integer)
console.log(narrow[0] === precise); // false
```

If contracts cover IDs, money, byte offsets, or exact timestamps, never switch to `float32` to cut traffic without validating numeric ranges. For simulation coordinates tolerant of approximation, `float32` may work; tests must enforce explicit **tolerances** or bit-level requirements.

Nor does SIMD mean every loop auto-vectorizes: loop-carried dependencies, aliasing, gather/scatter, branches, chunk tails, and reductions can block it. Wider vectors also cannot accelerate DRAM beyond bus limits. Inspect profiler/compiler diagnostics and measure both throughput and memory rather than guessing from type names.

## 19. Beware Zero-Copy at I/O and Serialization Boundaries

For binary protocols, buffer views avoid copies on hot paths. Still, enforce the **wire contract**: byte order, field widths, signedness, version, offsets, alignment, and remaining bytes.

```js
const bytes = new Uint8Array(16);
const tail = bytes.subarray(4, 12);

// Read/write the exact tail slice instead of byte 0 of the underlying buffer.
const view = new DataView(
  tail.buffer,
  tail.byteOffset,
  tail.byteLength
);
view.setUint32(0, 0x12345678, false); // Big-endian per contract.
console.log([...tail.slice(0, 4)]); // [18, 52, 86, 120]
```

`DataView` does not copy the payload, whereas `tail.slice(0, 4)` here creates a copy for printing. Nor is a `Buffer` passed to a network API automatically "zero-copy end-to-end"; libraries, OS kernels, TLS, compression, or protocols can introduce hidden copies at other layers.

Common hazard: a reader retains a view into a pooled buffer while the writer recycles that buffer, causing **silent data corruption**. Reducing copies requires matching **lifetime, ownership, and publish/synchronize** contracts; never trade away data integrity for speed.

## 20. Step-by-Step Investigation on a Real Service

A repeatable diagnostic workflow:

1. **Define problem and metrics:** high CPU, slow API p95, GC pauses, peak memory, or low batch throughput? Pick one primary metric plus guardrails for correctness, p99, and errors.
2. **Map the data path:** document input shapes and every `decode → transform → convert → encode` step, copies, allocations, and external systems.
3. **Measure end-to-end baseline:** request/job duration, volume, row count, selectivity, concurrency, runtime, heap, background load, and batch size.
4. **Profile hotspots:** CPU, allocations, GC, I/O, and tracing; verify whether conversion/boxing is a meaningful share.
5. **Write contract-faithful microbenchmarks:** two implementations on identical inputs/outputs, warm-up, multiple processes, result consumption, keeping required validation.
6. **Measure conversion separately and end-to-end:** distinguish kernels on existing data from per-request conversion.
7. **Test small interventions:** primitive specialization, loop fusion, batching, structural sharing, explicit buffer ownership, or persistent SoA storage.
8. **Verify semantic equivalence:** arithmetic, null/missing, ordering, IDs, entity mappings, tail lanes, serialization, and rollbacks/snapshots.
9. **Re-measure end-to-end under load:** latency distributions, throughput, allocations, GC, peak memory, and median/p95/p99 shifts.
10. **Decide on net value:** if gains lie within noise or maintenance cost is excessive, keep the simpler, clearer design.

Investigation loop diagram:

```mermaid
flowchart TD
    A[Observe symptom] --> B[Profile and trace data path]
    B --> C[Isolate boxing/copy/conversion]
    C --> D[Falsifiable hypothesis]
    D --> E[Microbenchmark and correctness tests]
    E --> F[Measure component / end-to-end]
    F --> G{Sufficient gain within guardrails?}
    G -->|Yes| H[Accept + monitor regressions]
    G -->|No| B
```

## 21. Diagnostic Signals and Candidate Interventions

| Observed signal | Hypothesis to test | Intervention worth trying | Guardrail |
|---|---|---|---|
| Many `Long`/`Integer` in allocation profile | Boxing via generic collections or streams | `long[]`, `LongStream`, or primitive collections matching contract | Null semantics, overflow, ordering. |
| `Array.filter/map` creates many temp arrays | Multi-pass array pipeline | Loop fusion / iterators / local accumulators | Outputs, missing-data handling, side effects. |
| Repeated `new Map(existing)` per command | Full-table clone for immutable state | Batching, persistent maps, state partitioning | Old snapshots, revision/event semantics. |
| `TypedArray`s re-created every request | AoS → SoA used only once | Keep columns long-lived or stay AoS | Update sync, peak memory, ID alignment. |
| SoA kernel fast yet API unchanged | Conversion, DB, encode, or queue dominates | Profile/optimize real hotspot | Full-request p95/p99. |
| Byte copies rise on network path | Buffers cloned across layers | Views, streaming, controlled reuse | Ownership, byte order, integrity. |
| GC pauses climb at high traffic | Rising allocation rate and live set | Cut temporaries, cap snapshots/caches | RSS, tail latency, correctness. |
| SIMD gives no speedup | Memory-bandwidth or dependency bound | Change access pattern, block size, cut traffic | Precision, tail lanes, overflow. |

**Never judge by function name alone in a profile.** A library clone consuming CPU might be the sole barrier protecting ownership across threads. Before deleting it, prove your replacement preserves consistency and data lifecycles.

## 22. Common Pitfalls

| Misconception | Accurate understanding |
|---|---|
| "A JavaScript `number` is always a boxed heap object." | Primitive numbers and engine internal representations are not equivalent to `new Number()`. |
| "Every Java autoboxing guarantees a fresh heap allocation." | Wrapper caches and JIT optimizations can change actual allocations. |
| "`List<Long>` differs from `long[]` only in syntax." | Collections hold references/wrappers and have different null, identity, and API contracts. |
| "Spread performs a deep copy." | Spread creates a shallow copy of top-level properties. |
| "`subarray` copies bytes so it is safer than a view." | `subarray` shares the backing buffer; `TypedArray.slice` copies. |
| "Zero-copy has zero overhead." | View metadata, lifetime tracking, sync, byte order, and hidden copies still apply. |
| "With SoA/SIMD you don't need to measure conversion." | Conversion can outweigh kernel gains, especially on single-use paths. |
| "Fewer allocations always lowers p99." | GC, CPU, caches, contention, I/O, and live sets all interact. |
| "`Float32Array` only changes layout, not data." | Narrower float width rounds values and loses precision. |
| "Fast microbenchmarks prove fast APIs." | Measure kernel share and full end-to-end execution. |
| "Without a profiler, `heapUsed` delta is enough." | Heap delta misses transient allocations and off-heap buffers. |
| "Drop cloning because single-threaded tests pass." | Aliasing and concurrent lifetimes break under real load. |

## 23. Pre-Optimization Decision Checklist

1. **What is the input shape?** Primitive arrays, wrapper collections, AoS objects, JSON, columnar, or ECS chunks?
2. **What is the data contract?** Null/missing handling, signedness, bit width, units, IDs, ordering, and mutability?
3. **Who owns buffers and objects?** Are there mutable aliases or readers pinning snapshots?
4. **Is boxing overhead actually observed?** Do allocations/CPU profiles confirm it, rather than guessing from syntax?
5. **Where do copies occur?** Shallow/deep, `slice`/`subarray`, `new Map`, serialization, API handoffs?
6. **How often does conversion run?** Once on load, once per request, or once per batch?
7. **Is converted data reused?** How many kernels/readers share it before mutation?
8. **What share of total time is the kernel?** Verified via traces/profiles?
9. **Do gains depend on cache size and SIMD?** Tested across small/large, random, and tail sizes?
10. **Were CPU, GC, allocations, RSS, and p95/p99 measured?** Under realistic traffic?
11. **Is correctness preserved after optimization?** Tested arithmetic, concurrency, entity mappings, and serialization?
12. **Is rollback/monitoring ready?** Can you revert safely if production degrades?

## 24. Practice Exercises

A learning platform has an API analyzing 2 million progress records. Data loads as JavaScript objects, converts into three `TypedArray`s for aggregation, and serializes to JSON. A separate Java service uses `List<Long>` to sum durations and converts to `long[]` before exporting reports.

1. **Draw the data flow:** mark every boundary where boxing/unboxing, copying, or conversion can happen in both services. Identify at least one case that creates a view without copying payload bytes.
2. **Compare Java structures:** contrast `List<Long>` and `long[]` for nulls, byte footprint, and cache access. Why can you not claim every `Long` element guarantees a new allocation?
3. **Run the Java program:** verify `sumBoxed` and `sumPrimitive` match on valid data. What happens if one element of `List<Long>` is `null`?
4. **Measure both layers:** run `diagnose.mjs` with 1,000, 200,000, and 1,000,000 rows. Compare `kernel_AoS` vs. `kernel_SoA`, then `pipeline_AoS` vs. `pipeline_SoA`. Why must you not compare across those two boundaries?
5. **Calculate payloads:** for `Uint16Array courseCode`, `Uint8Array completed`, and `Uint32Array secondsSpent`, compute minimum payload bytes for 2 million rows. Name memory regions excluded from that product.
6. **Amortize conversion:** suppose conversion takes 20 ms, AoS kernel 6 ms, and SoA kernel 2 ms per pass. At least how many passes must reuse the same columns for SoA to have lower total time in the simple model?
7. **Identify semantic risk:** when storing `number` `16,777,217` into `Float32Array`, what value gets stored? How does this affect IDs or monetary amounts?
8. **Zero-copy:** write a test proving `subarray` sees mutations to the source array while `slice` does not. Propose an ownership mechanism when buffers cross to an async worker.
9. **Interpret profiles:** in an experiment, kernel CPU dropped yet GC pauses rose and API p99 degraded. Propose three follow-up measurements to check whether conversion/allocations caused it.
10. **ECS/SIMD:** a `MovementSystem` scans `Position` faster in SoA yet continuously spawns/despawns entities. Which structural change, mapping, sync, and tail-lane costs belong in a full-tick benchmark?
11. **Make a decision:** describe when to keep AoS, when to maintain long-lived SoA, and when to use a buffer pool. Write one correctness guardrail for each choice.

**Key takeaway:** **Boxing, copying, and representation conversion are distinct costs that can compound or hide inside narrow benchmarks.** In DOP, trace the data path end-to-end, measure allocations/GC alongside CPU, distinguish copies from views, and clarify ownership and reuse before moving from AoS to SoA/AoSoA, ECS, batching, or SIMD. Kernel speed is only one piece of evidence; a worthwhile optimization preserves contracts and improves real application metrics under representative workloads.
