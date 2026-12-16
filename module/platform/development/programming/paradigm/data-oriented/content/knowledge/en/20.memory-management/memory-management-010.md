# Bounding Buffers, Caches, and Intermediate Data

An application can run smoothly on 100,000 records yet run out of memory when request traffic rises, even while core business data barely grows. Often the culprit is not record count, but **unbounded work queues**, **caches that insert without evicting**, **requests retaining multiple temporary copies**, or **too many batches coexisting simultaneously**.

Three memory consumers are frequently conflated:

- **Buffers:** regions holding data before, during, or after an operation—such as file-reading chunks, message queues, network buffers, or result arrays.
- **Caches:** retained copies or precomputed results kept to serve future accesses—such as ID lookup tables, decoded images, or query results.
- **Intermediate data:** temporary datasets formed across `decode → validate → transform → group → serialize`, sometimes living only for one request yet triggering massive **memory peaks**.

None of these is inherently a bug: buffers cut I/O calls, caches avoid recomputation, and intermediate structures can keep algorithms clear. Trouble hits when **retained size lacks a budget-tied limit**, when arrival rate exceeds consumption rate, or when resources are not released at the end of their lifecycles.

This lesson belongs to the **Memory Management** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Data-oriented thinking favors explicit contracts, mutation boundaries, clear ownership, and separating processing from storage shapes, while measuring the effects of memory layout, locality, ECS, batching, and SIMD. The aim here is **designing verifiable memory bounds**, not eliminating every cache or shrinking every array blindly.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **used size**, **allocated capacity**, **item count**, **peak usage**, **allocation rate**, and **process memory**.
2. Design byte budgets for buffers, caches, intermediate data, and in-flight work, counting coexisting copies.
3. Enforce **both byte limits and item-count limits**, distinguishing soft limits/high-watermarks from hard limits.
4. Apply **backpressure**, controlled rejection, streaming, batching, cancellation, and cleanup to prevent unbounded backlogs.
5. Choose **LRU, LFU, TTL, size-aware eviction, and admission** policies for caches without confusing them with hard physical RAM caps.
6. Write JavaScript/Node.js code enforcing **retained byte budgets**, and Java code managing an **LRU cache bounded by payload bytes**.
7. Identify duplication, decoding, sorting, joining, merging, double buffering, and AoS/SoA conversion costs inside a request lifecycle.
8. Test invariants: **never exceeding logical budgets**, **never dropping data outside policy**, **no double-release**, and **no use-after-expiration**.
9. Measure heap, RSS, external memory, GC, hit rates, queue depths, and p95/p99 latency to evaluate memory–CPU–latency trade-offs.

## 2. One Piece of Data Can Appear in Multiple Places

Consider a request receiving 8 MiB of JSON data:

~~~text
Incoming request
  │
  ├── 8 MiB input bytes in socket/buffer
  │
  ├── Object graph after JSON.parse
  │
  ├── Validated domain records
  │
  ├── Columnar buffers for batch computation
  │
  ├── Intermediate index/lookup tables
  │
  └── Output JSON or response buffer
~~~

**8 MiB on the wire does not mean the request uses only 8 MiB of RAM.** Multiple representations can coexist during transitions. Strings, object headers, references, compression ratios, and runtime allocators prevent any fixed expansion multiplier.

~~~mermaid
flowchart LR
    A["Input bytes"] --> B["Parse + validate"]
    B --> C["Domain data"]
    C --> D["Processing buffers"]
    D --> E["Result projection"]
    E --> F["Output bytes"]
    B -. "Temp allocation" .-> G["Peak memory"]
    C -. "Retained live" .-> G
    D -. "Retained live" .-> G
    E -. "Retained live" .-> G
~~~

A bounded-memory design must ask **how many requests/batches can be in this phase together** and **which regions actually coexist**, rather than merely multiplying request count by input size.

### Distinguishing Size Metrics

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| **Payload bytes** | Actual element bytes in a buffer/column or encoded format. | Excludes object headers, indices, and allocators. |
| **Logical retained bytes** | Total size allowed to stay live under application policy. | If counting only payload, not a physical RAM cap. |
| **Allocated capacity** | Reserved bytes/slots; may exceed used data. | Removing items does not guarantee shrinking buffers. |
| **Live set** | Objects/buffers still reachable during a phase. | Differs from cumulative allocations over time. |
| **Allocation rate** | Bytes allocated per second or per request. | Can be high even with small live sets and constant GC. |
| **Peak memory** | Highest value during measurement window. | Often happens during layout conversion or overlapping requests. |
| **Heap used** | Portion of runtime-managed heap currently used. | Not total process RAM. |
| **RSS / process memory** | Resident pages reported by process metrics. | Includes runtime, native buffers, shared/file-backed pages; not just app data. |

**Rule:** state explicitly **which bytes** you are bounding. `maxPayloadBytes = 64 MiB` is a helpful cache constraint, yet **does not guarantee RSS rises by at most 64 MiB**.

## 3. Why Item-Count Limits Are Not Enough

Suppose a queue allows up to 1,000 messages:

~~~text
Case A:
  1,000 messages × 1 KiB ≈ 0.98 MiB payload

Case B:
  1,000 messages × 2 MiB = 2,000 MiB payload
~~~

Identical message counts differ by **2,048×** in payload. With only `queue.length <= 1000`, a handful of huge messages can exhaust RAM.

Similarly, a 10,000-entry cache can hold 10,000 200-byte results or 10,000 4-MiB decoded images. Lifetimes and item weights matter far more than bare entry counts.

### Require at Least Two Bounds

For queues or caches holding variable-sized items, enforce:

\[
N_{\text{items}}\le N_{\max},\qquad
\sum_{i\in\text{resident}}w_i\le B_{\max}.
\]

where:

- `N_items` is the number of retained items.
- `w_i` is **byte weight computed under a clearly defined rule**.
- `B_max` is the byte budget.

Adding an **oversized-item cap** (max item size) is also valuable because a single giant item can wipe out the entire budget and break fairness.

**Note:** `w_i` must use consistent units—decoded payload, allocated buffer bytes, or a principled footprint estimate. Never mix UTF-8 bytes in one place with heap object sizes in another as if they shared the same unit.

## 4. Hard Limits, Soft Limits, and High/Low Watermarks

Not all "limits" mean the same thing.

| Type | Meaning | Typical behavior |
| --- | --- | --- |
| **Hard limit** | Refuse additional work/data that would push managed usage past the cap. | Signal full, wait, or reject before allocating. |
| **Soft limit** | Operational target; may be exceeded briefly under explicit rules. | Trigger eviction, compaction, or intake throttling. |
| **High watermark** | Threshold triggering producer slowdown/pause. | When queue >= high mark, pause intake. |
| **Low watermark** | Threshold permitting intake to resume. | Resume only when queue <= low mark, preventing rapid oscillation. |
| **Per-item cap** | Upper bound on a single message/batch/object. | Reject oversized payloads before parsing. |
| **Global cap** | Shared total budget across multiple queues/caches/requests. | Partition or issue permits across subsystems. |

For instance, a queue has a 128 MiB hard cap, a 96 MiB high watermark, and a 64 MiB low watermark. Upon hitting the high mark, the producer slows or pauses; the queue resumes only when drained to the low mark. This is **hysteresis**, preventing constant on/off thrashing at the boundary.

Specify whether watermarks track **payload currently enqueued**, **buffer capacity**, or **real process RAM**. In a container that keeps backing capacity after popping items, enqueued payload drops immediately while RSS does not.

## 5. System-Level Memory Budgets

Before tuning a single cache, draft a **total budget** for the process. Suppose a service has 1 GiB (1,024 MiB) usable limit, with initial targets:

| Category | Illustrative budget |
| --- | ---: |
| Runtime, native memory, stacks, GC/JIT, and overhead | 220 MiB |
| Authoritative dataset/state | 300 MiB |
| Caches | 180 MiB |
| In-flight request buffers | 160 MiB |
| Intermediate data, encoding, sorting, and batches | 80 MiB |
| **Reserve headroom** | **84 MiB** |
| **Total** | **1,024 MiB** |

These numbers are a **budgeting model for learning how to calculate**, not fixed configuration advice for JVM/Node or real systems.

### Why Keep Headroom?

- Runtimes grow stacks/code caches or retain previously allocated pages.
- GC/compaction can spike peaks or vary reclamation timing.
- Individual requests can have larger payloads or expansion factors than average.
- Network buffers, native libraries, and metadata carry costs hard to derive from schemas.
- Measurements from different metrics can **overlap** or be incomplete; verify scopes to avoid mis-summing.

Never allocate 100% of RAM on paper. **A budget is a risk-control tool** that must be calibrated with memory timelines and real measurements.

## 6. Linking Per-Request Memory to Concurrent Requests

If each request can retain at most `b` managed bytes during a phase, with `c` requests in that phase concurrently:

\[
B_{\text{inflight}}\le c\times b
\]

**only if** `b` genuinely bounds the same memory class and every relevant region is counted consistently. This is not a bound on total RSS.

With a 160 MiB in-flight budget where each request may need a 6 MiB buffer:

\[
c_{\max}=\left\lfloor\frac{160}{6}\right\rfloor=26.
\]

26 requests can take 156 MiB; 27 requests take 162 MiB and breach the chosen budget. A **concurrency limiter** stops too many requests from entering the RAM-heavy phase simultaneously.

### Small and Large Requests Differ

If one request needs 200 KiB and another needs 40 MiB, a flat "max 26 requests" cap either wastes capacity or fails to protect the budget. **Byte-weighted admission control** can be much sharper:

- A 200 KiB request requests roughly a 200 KiB permit per contract.
- A 40 MiB request requests a 40 MiB permit.
- If capacity is unavailable, it waits or is rejected per policy; **never allocate first and check afterward** if you need an effective hard cap.

Estimates must cover **data expansion** and coexisting buffers. If 6 MiB of input JSON expands into 30 MiB of object graph plus 12 MiB of processing buffers, requesting a 6 MiB permit severely undercounts.

## 7. Buffers: Enforce Bounds at Ingestion Points

Buffers typically sit at I/O boundaries:

~~~text
Producer → input buffer → decoder → processing buffer → output buffer → Consumer
~~~

When producers outrun consumers, buffers fill up. Expanding buffers or enqueueing without limits turns a **speed mismatch** into **unbounded memory growth**.

### Questions to Settle Upfront

1. What is the maximum **per-item size**, measured encoded vs. decoded?
2. What are max waiting item count and max total waiting bytes?
3. When full, does the producer **wait**, **reject**, **slow down**, or **spill to other storage**?
4. If a consumer stalls, how do timeouts/cancellations work?
5. Are buffers **copied**, **ownership-transferred**, or **shared**?
6. On retry, is a **second copy** of the payload created?
7. After popping, is backing capacity reused or shrunk per policy?

A "bounded" queue accomplishes little if the producer reads an entire 2 GiB file into RAM **before** trying to enqueue.

## 8. Backpressure: Coordinating Production and Consumption Rates

Backpressure signals upstream that downstream **cannot accept more data yet**.

~~~mermaid
flowchart LR
    P["Producer / upstream"] -->|offer| Q["Queue bounded by bytes + items"]
    Q --> C["Consumer / worker"]
    C --> O["Output / commit"]
    Q -. "Full: pause, await, or reject" .-> P
    Q -. "Below low watermark: resume" .-> P
~~~

Three responses when full can each be valid depending on the contract:

**Wait and propagate backpressure.** Fits when upstream supports pause/flow control and data must be kept, such as reading files or flow-controlled sockets.

**Controlled rejection.** Fits retryable requests, e.g., returning 429/503 with valid retry semantics; requires timeouts, retry limits, and idempotency on the receiver.

**Durable spill to external storage.** Fits when events must not be lost yet RAM is insufficient. This introduces a storage design problem: disk quotas, latency, ordering, recovery, and consistency.

**Never drop data silently by default.** Drop-oldest, drop-newest, or sampling are valid only when data loss is permitted by contract—such as sampled telemetry—never silently for financial transactions or mandatory business commands.

### Bounded Concurrency Differs From Bounded Backlog

Capping **8 active workers** does not stop a waiting queue from holding **1,000,000 tasks**. Bounding memory requires considering at least:

\[
B_{\text{pending}}+B_{\text{active}}+B_{\text{results}}\le B_{\max}
\]

within the chosen memory scope. Waiting queues, running tasks, unconsumed results, and retry-held payloads can **coexist**.

## 9. JavaScript: A Byte-Reservation Gate (`ByteBudget`)

The Node.js/JavaScript example below enforces **logical capacity reservations**. It does not measure physical heap; it controls total **reserved** bytes as declared by callers.

~~~javascript
class ByteBudget {
  #limit;
  #used = 0;

  constructor(limitBytes) {
    if (!Number.isSafeInteger(limitBytes) || limitBytes < 1) {
      throw new RangeError("limitBytes must be a positive integer");
    }
    this.#limit = limitBytes;
  }

  get usedBytes() { return this.#used; }
  get availableBytes() { return this.#limit - this.#used; }

  // On success returns a release function to be called once.
  // If budget is insufficient returns null without queueing.
  tryReserve(bytes) {
    if (!Number.isSafeInteger(bytes) || bytes < 1) {
      throw new RangeError("bytes must be a positive integer");
    }
    if (bytes > this.availableBytes) return null;

    this.#used += bytes;
    let active = true;

    return () => {
      if (!active) throw new Error("Released twice");
      active = false;
      this.#used -= bytes;
    };
  }
}

const budget = new ByteBudget(8 * 1024 * 1024);
const a = budget.tryReserve(3 * 1024 * 1024);
const b = budget.tryReserve(4 * 1024 * 1024);
const c = budget.tryReserve(2 * 1024 * 1024);

console.log(budget.usedBytes); // 7 MiB
console.log(c === null);       // true: insufficient for 2 MiB

if (a !== null) a();
console.log(budget.usedBytes); // 4 MiB

if (b !== null) b();
console.log(budget.usedBytes); // 0
~~~

### Invariants Guaranteed by This Example

- Never grants a permit if `used + bytes` exceeds `limit`. Comparing `bytes > limit - used` avoids addition overflow.
- `usedBytes` stays non-negative if each permit is released once.
- Returned permit is a `release` closure usable in `finally`; calling twice throws.
- The entire example runs in a **single JavaScript event loop**, so the check-and-increment in `tryReserve` runs synchronously without any intervening `await`.

### What This Example Does NOT Guarantee

- Callers could already hold huge data **before requesting a permit**; the budget cannot undo prior allocations.
- `bytes` is caller-declared and ignores object headers, backing capacity, GC, or RSS.
- Provides no waiting queue, fairness, timeouts, or persistence.
- Cannot safely share counters across worker threads/processes; distributed/multi-worker settings need a coordinator, atomic protocols, or partitioned quotas.
- Internal processing allocations might fall outside reserved amounts; contracts must specify what must be reserved.

**Key takeaway:** use permits to gate **admission** before creating or retaining large buffers—never treat a post-hoc counter after RAM has already spiked as your sole defense.

## 10. JavaScript: Tying Permit Lifetimes to a Task

A common bug is forgetting to return the budget when a task throws or aborts mid-way.

~~~javascript
async function runWithBudget(budget, reservedBytes, work) {
  const release = budget.tryReserve(reservedBytes);
  if (release === null) {
    return { accepted: false };
  }

  try {
    // work must stay within its declared limit.
    const value = await work();
    return { accepted: true, value };
  } finally {
    release();
  }
}

async function exampleWork() {
  const budget = new ByteBudget(4 * 1024 * 1024);

  const outcome = await runWithBudget(
    budget,
    2 * 1024 * 1024,
    async () => {
      // Allocate only after reservation succeeds.
      const buffer = new Uint8Array(2 * 1024 * 1024);
      buffer[0] = 42;
      // Publish only a small result, not the buffer itself.
      return buffer[0];
    }
  );

  console.log(outcome);         // { accepted: true, value: 42 }
  console.log(budget.usedBytes); // 0
}
~~~

**Critical lifetime limit:** `runWithBudget` releases the permit as soon as `work` finishes. If `work` returns the **buffer itself** to another component that retains it, the permit is released **prematurely**. Either **transfer permit ownership along with the buffer** or release only when the final consumer frees the data.

Similarly, if awaiting a Promise is abandoned while underlying work continues running, stopping waiting **does not cancel allocations**. You need true cancellation protocols and cleanup on all branches.

## 11. Weighing Items: Which Bytes Are Actually Retained?

A system might track:

~~~text
Item = {
  id: "evt-17",
  encodedBytes: Uint8Array(...),
  decodedObject: {...},
  processingColumns: ...
}
~~~

If a queue holds only **`encodedBytes`**, weight may be `encodedBytes.byteLength` plus estimated metadata. If it simultaneously retains **`decodedObject`**, counting encoded bytes alone underestimates.

### Rules for Choosing Weights

1. State explicitly **what stays alive**: buffer payload, object graph, or both.
2. For `Uint8Array`, `byteLength` measures the **view range**. When multiple views share one `ArrayBuffer`, summing all views double-counts backing storage.
3. For strings, `Buffer.byteLength(text, "utf8")` or `TextEncoder` measures **UTF-8 bytes**, not in-memory string footprint.
4. For caches retaining both compressed and uncompressed payloads together, count **both copies**.
5. For object graphs / shared references, base estimates on profilers/samples; never treat `JSON.stringify(object).length` as real RAM.
6. If guarding payload only, name it `maxPayloadBytes`—never `maxProcessMemory`.

### Bounds for Variable-Size Decoded Objects

If a 1024×1024 image decodes to four bytes per pixel, the pixel buffer alone needs:

\[
1024\times1024\times4
=4{,}194{,}304\text{ bytes}
=4\text{ MiB}.
\]

The compressed image file might be just a few hundred KiB; using **compressed-file size** to gate how many images decode concurrently can cause OOM. Reliable limits must budget **decoded dimensions**, including frames/mipmaps or scratch buffers needed by the workload.

## 12. Buffer Pools: Cut Allocations Without Unbounded Retention

A buffer pool reuses allocated memory regions:

~~~text
Borrow buffer -> process -> clear/reset -> return buffer
       ^                               |
       |_______________________________|
~~~

Potential benefits:

- Fewer memory allocation requests.
- Lower allocation rate and reduced GC/allocator pressure.
- Reuse of common buffer sizes.

Yet **a pool is also a resource cache** and must be bounded:

| Limit | Why it is needed |
| --- | --- |
| Max total idle buffer bytes | Avoid pinning unneeded RAM regions |
| Max idle buffer count | Avoid excessive tiny allocations and metadata |
| Max returnable buffer size | Prevent one anomalous request from pinning a giant buffer forever |
| Concurrent borrower cap | Avoid uncontrolled allocation spikes when pool is empty |
| Idle age and eviction | Shrink the pool when demand drops |

For example, a pool dedicated to 64 KiB buffers might cap idle count at 128: ~8 MiB max idle payload. Yet if 200 workers currently **borrow** 200 more buffers, live buffers total much more. Budget **idle + borrowed + in-transition** across ownership boundaries.

### Risks on Buffer Return

- Never return a buffer to the pool while a consumer or I/O operation still holds a reference.
- Never reissue a buffer that is still in use.
- For sensitive data, apply clearing rules before reuse per threat model.
- Returned buffers can contain old bytes; define which range is validly initialized.
- If the pool has multiple size classes, total limits must count **allocated capacity**, not just active data bytes.

**Buffer pooling is not a default solution**: pinning large RAM to save CPU can backfire under tight memory budgets.

## 13. Caches: Bound by Size, Not Just TTL

Caches intentionally keep data after work completes to speed up future reads. Therefore every cache needs a **retention and eviction policy**:

| Mechanism | What it solves | What it does NOT guarantee |
| --- | --- | --- |
| **Max entries** | Caps item count | Large entries can still blow memory |
| **Max weighted bytes** | Keeps total weight within budget | Does not equal physical heap/RSS cap if weights are incomplete |
| **LRU** | Prefers recently accessed items | Not always optimal hit rate |
| **LFU** | Prefers frequently accessed items | Needs metadata and aging so stale hot items don't squat forever |
| **TTL** | Expired entries become invalid/evictable per policy | Without timely purging, TTL is not a hard memory cap |
| **Admission policy** | Rejects oversized or low-value entries | Does not solve too many small entries without a budget |
| **Explicit invalidation** | Drops stale entries on source mutations | Does not manage total capacity |

**TTL and capacity caps are orthogonal.** One million entries with a 1-hour TTL can still exhaust RAM in seconds if ingestion is fast enough. A cache often needs **max bytes + max entries + TTL + eviction**, with clear priority rules.

### Cache Hit Rate Is Not the Only Goal

Keeping 50 giant images for a few extra cache hits can starve RAM needed for 1,000 small requests. Evaluate:

- **Byte hit rate** and **request hit rate**.
- Recomputation / miss penalty.
- Access frequency and lifetime distribution.
- Live retained memory and GC pressure.
- Tail latency, especially under concurrent misses.

An unusually large yet rarely accessed entry may be best **skipped at admission** rather than inserted and evicting dozens of valuable small entries.

## 14. Java: LRU Cache Bounded by Payload Bytes and Entry Count

This example targets Java 17 or newer as a self-contained compilable class. It stores `byte[]` by key, enforces both `maxPayloadBytes` and `maxEntries`, and uses **access-order** `LinkedHashMap` to evict least-recently-used entries.

~~~java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public final class PayloadCacheDemo {
    static final class BoundedCache {
        private final long maxPayloadBytes;
        private final int maxEntries;
        private long usedPayloadBytes;

        // Access-order: successful get marks entry as most recently used.
        private final LinkedHashMap<String, byte[]> entries =
            new LinkedHashMap<>(16, 0.75f, true);

        BoundedCache(long maxPayloadBytes, int maxEntries) {
            if (maxPayloadBytes < 1 || maxEntries < 1) {
                throw new IllegalArgumentException(
                    "Limits must be positive"
                );
            }
            this.maxPayloadBytes = maxPayloadBytes;
            this.maxEntries = maxEntries;
        }

        synchronized boolean put(String key, byte[] source) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(source, "source");
            if (source.length > maxPayloadBytes) {
                return false; // Refuse caching oversized entry.
            }

            // Prevent caller from mutating cached payload after put.
            byte[] copy = source.clone();
            byte[] previous = entries.remove(key);
            if (previous != null) {
                usedPayloadBytes -= previous.length;
            }

            // Avoid addition overflow and enforce both limits.
            while (!entries.isEmpty() &&
                   (entries.size() >= maxEntries ||
                    usedPayloadBytes >
                        maxPayloadBytes - copy.length)) {
                Iterator<Map.Entry<String, byte[]>> it =
                    entries.entrySet().iterator();
                Map.Entry<String, byte[]> oldest = it.next();
                usedPayloadBytes -= oldest.getValue().length;
                it.remove();
            }

            entries.put(key, copy);
            usedPayloadBytes += copy.length;
            return true;
        }

        synchronized byte[] get(String key) {
            byte[] value = entries.get(key);
            // Return copy so consumer cannot mutate cached payload.
            return value == null ? null : value.clone();
        }

        synchronized long usedPayloadBytes() {
            return usedPayloadBytes;
        }

        synchronized int size() {
            return entries.size();
        }
    }

    public static void main(String[] args) {
        BoundedCache cache = new BoundedCache(10, 3);

        cache.put("A", new byte[4]);
        cache.put("B", new byte[4]);
        cache.get("A"); // A is now more recent than B.
        cache.put("C", new byte[4]); // Evicts B.

        System.out.println(cache.get("B") == null); // true
        System.out.println(cache.size());            // 2
        System.out.println(cache.usedPayloadBytes()); // 8
        System.out.println(cache.put("X", new byte[11])); // false
    }
}
~~~

Compile and run:

~~~bash
javac PayloadCacheDemo.java
java PayloadCacheDemo
~~~

### Reading the Example Properly

- `synchronized` protects the map, access ordering, and counters within **one instance / one JVM process**. An access-order `LinkedHashMap` mutates structural order on `get`, so reads must not be treated as concurrency-benign.
- `usedPayloadBytes` sums only **cached `byte[]` lengths**, excluding `String` keys, entry objects, hash table buckets, headers/alignment, temporary `clone` copies, or runtime memory.
- `source.clone()` and `get().clone()` prevent aliasing mutations, yet **allocate temporary buffers**; for hard total RAM limits, factor in copy/admission paths too.
- Items with `source.length > maxPayloadBytes` are rejected without disrupting existing entries.
- If TTL, version-based invalidation, or per-tenant quotas are needed, add them explicitly; this example does **not** implement them.
- Eviction drops references; there is no guarantee RSS drops immediately since GC and allocators follow their own policies.

A production cache should be measured on realistic workloads with metrics for **entries, weighted bytes, evictions, hit/miss, load latency, and allocation rate**, rather than looking solely at `cache.size()`.

## 15. Cache Stampedes, Retries, and Incomplete Results

Suppose a key is uncached and 200 concurrent requests ask for it. If all 200 run a query needing a 20 MiB buffer, a small cache cannot stop a **200 × 20 MiB peak** of intermediate data.

This is commonly called a **cache stampede / thundering herd**. Useful mitigations:

1. **Single-flight / per-key in-flight deduplication:** multiple requests await one shared load task.
2. **Cap concurrent loads:** gate with byte permits or concurrency limits.
3. **Priority admission:** skip starting loads whose callers already timed out.
4. **Timeouts and cancellation:** define behavior when a loader hangs.
5. **Distinguish load failures from valid cache entries:** never cache errors indefinitely unless business rules allow it.
6. **TTL jitter:** prevent thousands of entries from expiring at the exact same instant where appropriate.

**Single-flight does not keep RAM down to a single copy** if every waiter immediately clones or builds a massive projection. Share **immutable results**, while controlling access rights and shared-object lifetimes.

Never leave an "in-progress" cache entry holding a Promise/task indefinitely: hung tasks pin references and leak memory. Clean up entries on success, failure, or timeout per policy.

## 16. Intermediate Data: Avoid Materializing Every Step

A readable yet memory-heavy chain:

~~~text
readAll()
  -> parseAll()
  -> filter() creating new array
  -> map() creating new array
  -> sort() creating auxiliary data
  -> group() creating huge Map
  -> serializeAll()
~~~

Each step can hold both input and output simultaneously. For large datasets and high concurrency, peaks usually come from **intermediate copies** rather than the final dataset.

### Switch to Streaming When Operations Permit

~~~mermaid
flowchart LR
    A["Chunked source"] --> B["Decode + validate 1 chunk"]
    B --> C["Filter + transform"]
    C --> D["Bounded local aggregate"]
    D --> E["Output / commit"]
    E -. "Release buffer, allow next read" .-> A
~~~

Streaming keeps simultaneous live memory low when:

- Decoders respect chunk/frame boundaries without holding the full input.
- Per-record or per-batch transforms **do not depend on future data**.
- Outputs can emit incrementally or aggregate state stays bounded.
- Backpressure propagates from output back to input.
- Failures on late chunks have sound **commit/rollback** rules.

**Not every operation streams in O(1) memory.** Global sorting, exact distinct over huge key spaces, unindexed joins, or algorithms needing global visibility may require large state, spill-to-disk, or multi-pass designs.

## 17. Node.js Example: File Copy Pipeline With Backpressure

In Node.js, `stream.pipeline` connects streams and propagates backpressure and errors between them. The following example **streams a file**, avoiding `readFile` holding the entire file in one `Buffer`.

~~~javascript
// Node.js, CommonJS module. Save example as stream-copy.cjs.
const { createReadStream, createWriteStream } = require("node:fs");
const { pipeline } = require("node:stream/promises");

async function copyFileBounded(inputPath, outputPath) {
  await pipeline(
    createReadStream(inputPath, {
      highWaterMark: 64 * 1024
    }),
    createWriteStream(outputPath, {
      highWaterMark: 64 * 1024
    })
  );
}

async function main() {
  await copyFileBounded("input.dat", "output.dat");
  console.log("Data transfer completed");
}

main().catch(error => {
  console.error("Data transfer failed:", error.message);
  process.exitCode = 1;
});
~~~

### Limitations of This Stream Demo

- `highWaterMark` is a **buffering/backpressure threshold** for the stream, **not a hard physical RSS byte cap**. Input chunks and OS/runtime buffers can raise real memory beyond one threshold.
- This is a **binary copy**; there is no whole-file `JSON.parse` or transform accumulating a giant array.
- If adding a transform stream, ensure the transform **never stores every chunk in an internal array** and handles messages split across chunk boundaries.
- When **atomic** final file output is required, write to a temp file then publish/rename or use an equivalent commit protocol; `pipeline` completing does not create a multi-resource transaction.
- With multiple pipelines running concurrently, each allocates its own buffers. Add **limits on total concurrent pipelines and in-flight bytes** under tight budgets.

Streaming solves **incremental data retention**; it does not eliminate per-item size analysis or retained aggregation outputs.

## 18. Sort, Group, and Join: Intermediate Memory Can Scale With Data

| Operation | Typical temporary data | Bounding techniques to consider |
| --- | --- | --- |
| **Sort** | Permutation buffers, auxiliary arrays, reference lists, or copies. | External run-based sort, spill-to-disk, batch limits if problem allows. |
| **Group by** | Key-to-accumulator Map, per-key metadata by cardinality. | Aggregate within memory budget, partition/spill on high cardinality. |
| **Join** | Hash table for one side; joined output may exceed input size. | Choose smaller build side, partition join, stream/probe, bound output. |
| **Deduplicate** | Set of seen keys and comparison payloads. | TTL/windows if contracted; external index or durable storage. |
| **Top-K** | Candidate heap or K-element array. | Use bounded heap instead of full sort when only K items are needed. |
| **Serialization** | Output strings/byte buffers, especially building full JSON. | Incremental encoder / chunked output with backpressure. |
| **Batch SIMD/SoA** | Packed numeric columns, indices, scatter buffers. | Reuse layouts/chunks; bound coexisting batches and copies. |

### Top-K Instead of Keeping Everything

To find the **top 100 products out of 10 million**, a min-heap of max size K keeps only `O(K)` candidates (aside from input/iterator streaming), avoiding sorting the whole dataset in RAM.

Still, define **tie-breaking**, missing values, `NaN`, and whether full records or only IDs are retained. If all sorted records must be emitted, Top-K is **not equivalent to the requirement**.

### High-Cardinality Group-By

A `Map<userId, count>` grows keys with unique users. With millions of users, counting only a few bytes for `count` misses keys, map entries, hash buckets, and object metadata dominating memory.

When exact global results are required, viable options are **partitioning to disk**, using a database, or bounding a time window per contract. Sampling, Bloom filters, and approximate distinct **introduce error/false positives**; use only when requirements allow them.

## 19. AoS/SoA/ECS: Bounding Buffers for Hot Loops

A simulation of 2 million agents might use:

~~~text
AoS:
  [{id,x,y,vx,vy,health,name,...}, ...]

SoA:
  id[], x[], y[], vx[], vy[], health[], nameRefs[]
~~~

A `Movement` loop reading only `x/y/vx/vy` benefits from contiguous numeric columns. However, **packing all AoS into SoA every frame** and scattering back to AoS creates:

- Memory for the original AoS.
- Temporary SoA columns.
- `row → id` and possibly `id → row` indices.
- Update/output buffers.
- Allocation, copying, GC, and peak memory while both representations coexist.

**A great processing layout that spawns unbounded intermediate buffers is still a poor memory management design.**

### Rules for Bounding Coexisting Representations

- Use SoA/chunk layouts as the primary representation when long-lived access fits.
- Or convert in **fixed chunks**, process, and release the source chunk.
- Copy only columns needed by the system; skip cold fields.
- Specify buffer ownership and when mutations apply.
- Whenever elements permute, **IDs and all columns must move together**; never keep a raw row index as a stable ID.

### ECS and Structural Changes

An archetype/chunk ECS groups entities with matching component sets. Yet adding/removing components moves entities across chunks, creating **temporary copies**, empty slots, command buffers, and metadata.

Set limits on:

- Retained chunks and minimum occupancy thresholds tailored to workload.
- Queued structural-change commands.
- Simultaneously retained frame snapshots.
- Events queued for downstream systems.

Never compact or relocate entities while another worker iterates over them without synchronization. **Memory bounds must preserve entity lifecycle correctness.**

## 20. In-Place, Double Buffering, and Snapshots

For the update:

\[
x_{new}[i]=x_{old}[i]+v[i]\Delta t,
\]

at least two strategies exist:

**In-place update:** a single `x[]` array where each element is overwritten once computed. Temporary memory stays low, yet concurrent readers need clear sync/snapshot boundaries to avoid torn state.

**Double buffering:** an `xOld[]` array and an `xNew[]` array; once computation finishes, publish the new array. Easy to define which version readers see, yet **nearly doubles `x` column payload** kept alive simultaneously.

With one million `float32` values:

\[
B_x=1{,}000{,}000\times4=4{,}000{,}000\text{ bytes}.
\]

Two `x` buffers of equal size need **8,000,000 bytes of payload** before metadata, allocators, and other columns.

### Snapshot Backlogs

If a renderer or writer holds an old snapshot longer than one tick, fixed two-buffer double buffering **may be insufficient**: the new tick needs a third buffer or must block waiting for readers. A versioned system must cap queued snapshots or apply backpressure; never allocate unbounded versions when consumers lag.

**Choose in-place vs. immutable snapshots by ownership contract**, never by slogans like "immutability is always optimal" or "copying is always slow." In DOP, what matters is **which version is read and who holds write rights at each instant**.

## 21. Ownership Transfer and Avoiding Accidental Copies

When moving data across workers, processes, or modules, distinguish:

1. **Copy:** both sides hold separate copies; safer against mutation, higher memory peak.
2. **Transfer/move ownership:** one party hands buffer ownership to the other and relinquishes access to the old reference per contract.
3. **Shared memory:** multiple parties view the same region; avoids copies, demands write boundaries and publication protocols.
4. **Immutable shared view:** multiple consumers read the same snapshot; requires tracking who holds references and when to release.

In JavaScript, `postMessage` can **structured-clone** data or transfer an eligible `ArrayBuffer`; transferred buffers become detached on the sender. `SharedArrayBuffer` requires environment support and proper synchronization; it does not make accesses automatically atomic.

**Never call something "zero-copy" merely because an API passes an object reference.** Measure actual backing stores, bytes copied, lifetimes, and ownership.

### Incidents When Buffers Live Longer Than Expected

A tiny `Uint8Array.subarray` can **share a giant backing `ArrayBuffer`**. Retaining a 10-byte view while a 100 MiB backing buffer remains reachable solely via that view keeps the entire 100 MiB live.

To keep a tiny slice long-term, sometimes **copying the needed slice into a tiny buffer** and dropping all references to the huge buffer is best. Copying pays a brief cost to cut long-term retained memory.

## 22. Distinguishing Logical Limits From Physical Memory Pressure

A cache tracking 100 MiB of payload does not guarantee the process uses only 100 MiB extra RAM, because of:

- Object headers, hash tables, keys, and list metadata.
- Temporary copies during `put`/`get` or decoding.
- Memory allocators and fragmentation.
- Thread stacks, JIT/code cache, native/direct memory.
- Memory used by I/O, runtime, GC, queues, or other requests.

Safe operations require **two control layers**:

**Application layer:** item/byte budgets, cache eviction, queue backpressure, request and input size caps.

**Deployment layer:** process/container memory limits, RSS/heap/native monitoring, early-warning alerts before limits hit, and overload recovery policies.

Never wait for the OS/OOM killer to terminate the process before reacting. Lowering cache targets, throttling concurrency, or shedding new load under rising pressure are viable measures—while preserving already-accepted data per commitments.

## 23. JVM and Node.js: Tracking the Right Memory Layer

| Runtime | Metric/tool | Interpretation |
| --- | --- | --- |
| **JVM** | `MemoryMXBean`: heap used/committed/max | Tracks JVM-managed heap; does not equal total resident RAM. |
| **JVM** | JFR: allocation and GC events | Evaluates object creation rates, GC pauses, and growth phases. |
| **JVM** | Heap dump + dominator tree | Finds roots pinning objects/caches/buffers and preventing reclamation. |
| **JVM** | Native Memory Tracking when available | Breaks down JVM-tracked native memory categories. |
| **Node.js** | `process.memoryUsage().heapUsed` | Used V8 heap; does not fully cover external backing stores. |
| **Node.js** | `external` and `arrayBuffers` | Tracks V8-bound memory outside heap; `arrayBuffers` is included within `external`, do not double-count. |
| **Both** | RSS / process / container memory | Operational ceiling for the whole process, affected by runtime, native, shared pages, and allocators. |

### Node.js Example: Before–After Observation of a Batch

~~~javascript
function snapshotMemory() {
  const m = process.memoryUsage();
  return {
    heapUsed: m.heapUsed,
    external: m.external,
    arrayBuffers: m.arrayBuffers,
    rss: m.rss
  };
}

console.log("before", snapshotMemory());
const chunk = new Uint8Array(4 * 1024 * 1024);
chunk[0] = 1; // Touch memory.
console.log("payload bytes", chunk.byteLength);
console.log("after", snapshotMemory());
~~~

`heapUsed`, `external`, and `rss` are **point-in-time observations**. Deltas need not equal 4 MiB due to GC, allocators, page residency, and other allocations; `chunk` itself must also stay alive for the reading to be meaningful.

### Application Metrics to Emit

~~~text
cache_entries
cache_weighted_bytes
cache_evictions_total
cache_hits_total / misses_total
queue_items / queue_payload_bytes
inflight_reservations_bytes
input_rejected_oversize_total
admission_rejected_capacity_total
buffer_pool_idle_bytes / borrowed_bytes
processing_peak_bytes_estimate
worker_active / waiting_tasks
request_latency_p50 / p95 / p99
~~~

Metric names are illustrative; real setups must bound label cardinality. Never put `entityId` or `userId` as metric labels across millions of values without a dedicated telemetry budget.

## 24. Scenario: 20,000 Requests Hitting a Cache Concurrently

Suppose an API accepts compressed user images, decodes them to generate thumbnails, and caches resulting images. Data layers:

~~~text
Request bytes → decoder → pixel buffer → resized buffer
                                      ↓
                                 output image bytes
                                      ↓
                                 result cache
~~~

**Risky design:**

- Caps only 20,000 waiting requests.
- Uses compressed file size as the RAM bound.
- Holds full-resolution decoded images per request until response completes.
- Cache has no byte cap because it relies on TTL alone.
- On cache misses for the same key, every request decodes redundantly.

**Controlled design:**

1. Cap **input size** before reading the full payload.
2. Validate image metadata and **decoded pixel dimensions**, guarding against forged/malicious inputs.
3. Require **peak-estimated permits** before decoding, bounding parallel decoders.
4. Keep each step in **minimal buffers/chunks**, returning to pools or freeing promptly.
5. Use single-flight or valid computation sharing on duplicate cache misses.
6. Cache only outputs under a **weighted byte budget** with eviction.
7. Propagate backpressure to queues and upstream; reject on overload instead of waiting forever.
8. Measure **peak RSS, external/native bytes, GC, miss latency, and p99** in load tests.

This is a **design workflow**, not a guarantee that any particular codec supports streaming. Some codecs require large internal buffers; if they cannot fit the budget, reject inputs or offload work to a separate tier.

## 25. Scenario: ECS and Batching With Too Many Snapshots

A simulation has one million entities with `Position`, `Velocity`, and `Health` columns. Each tick:

1. Read current state.
2. Compute next step into a new buffer.
3. Send snapshots to renderer and network.
4. Build a command buffer of structural edits.

If the renderer lags a few frames and the network writer is busy, snapshots can pile up.

### Limits to Enforce

- **Active snapshot count:** e.g., two or three frames per policy, never unbounded.
- **Total snapshot bytes:** count copied columns and metadata; when snapshots carry many columns, count-only caps are insufficient.
- **Command buffer:** cap command count or bytes before flush, with overflow policies.
- **Version/ownership:** which snapshot stays valid for readers, and when buffers may be reused.
- **Overload handling:** the renderer may drop stale display frames if permitted, yet critical transactional commands must never be dropped silently.

For network state, sending **deltas or changed-field projections** instead of copying the entire world can suffice. Still, deltas require versioning, packet-loss handling, and resynchronization; never shrink RAM at the cost of making receiver state unrecoverable.

This is why **batching, SoA, and ECS must pair with memory budgets**. A locality-optimized layout helps little if ten copies sit queued behind slow consumers.

## 26. Errors, Cancellation, and Partial Results

When memory is bounded, error policies become part of the contract:

| Scenario | Questions to answer |
| --- | --- |
| Item exceeds max item size | Reject before full read or stream? |
| Queue full | How long may producer wait; is there a deadline? |
| Cache load fails | How are permits/buffers freed and in-flight entries removed? |
| Consumer cancels | Who returns buffers; do background tasks still hold references? |
| Batch finishes 90/100 items | Publish partial results or roll back/reprocess? |
| Retry task | Could retries duplicate side effects; where is the idempotency key? |
| Process restarts | Are accepted items in RAM queues lost? |
| Sustained overload | Upstream backpressure, `retry-after`, or spill to disk? |

**Never confuse an in-memory queue with a durable queue.** When a process dies, items sitting only in RAM are normally lost. If the system promises "accepted items will be processed," implement acknowledgments and durable persistence per protocol; capping a queue does not create durability.

### Release on Every Exit Path

A useful pattern across languages:

~~~text
admit/reserve
try:
    create or borrow buffer
    process under ownership
    commit or publish result
finally:
    release owned resources when nobody else needs them
~~~

When ownership transfers to a consumer, **the final owner** holds release authority. An unconditional `finally` is wrong if the buffer was handed off and the consumer still uses it; express ownership explicitly in APIs.

## 27. Testing Budget and Lifecycle Invariants

| Invariant | Test cases |
| --- | --- |
| `0 <= usedBytes <= limitBytes` | Reserve exact limit, 1 byte over, full release. |
| No entry double-counting | Overwrite cache key with differently sized payload. |
| No double release | Calling release twice is rejected/handled per API. |
| No silent data loss on full queue | Producer pauses/rejects clearly without fake accepts. |
| Both byte cap and item cap hold | Many tiny items, one huge item, empty item. |
| Caller cannot mutate cached buffer after `put` | Mutate source after `put`; `get` remains intact. |
| Cache eviction updates counter | Access A then add C; verify LRU entry evicted. |
| Outputs publish only after commit | Failure on last chunk leaves no half-published state if atomicity is required. |
| No retained resources after cancellation | Timeouts, exceptions, client disconnects, worker crashes. |
| Consumer never reads post-release/transfer buffer | Lifecycle tests with reused buffers. |
| ID/version ordering preserved | Batch scatter, lagging frames/snapshots, retries. |
| No data races on distributed/concurrent counters | Concurrent reservations/releases under sync protocol. |

### Tests for `ByteBudget`

Append after the JavaScript class definition:

~~~javascript
function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const testBudget = new ByteBudget(10);
const releaseSix = testBudget.tryReserve(6);
const releaseFour = testBudget.tryReserve(4);

assert(releaseSix !== null, "6 bytes must be accepted");
assert(releaseFour !== null, "4 bytes must be accepted");
assert(testBudget.usedBytes === 10, "Must reach 10 bytes");
assert(testBudget.tryReserve(1) === null, "Must not exceed cap");

releaseSix();
assert(testBudget.availableBytes === 6, "Wrong release math");
releaseFour();
assert(testBudget.usedBytes === 0, "Not all bytes returned");

let doubleReleaseRejected = false;
try { releaseFour(); } catch { doubleReleaseRejected = true; }
assert(doubleReleaseRejected, "Must catch double release");
~~~

These tests verify **logical reservation counters**; add integration tests with queues/caches and large simulated streams to validate byte estimation, peak RSS, and cancellation paths.

### Where Property-Based Testing Shines

Generate random operation sequences:

~~~text
reserve(5), reserve(3), reject(huge), release(5),
reserve(2), release(3), release(2), ...
~~~

After every step, check counters against a reference model. For caches, check `sum(entryWeight) == usedBytes`, `entryCount <= maxEntries`, `usedBytes <= maxBytes`. For pools, assert no buffer is issued to two active borrowers at once.

Never test only **happy paths**; leaks and over-retention usually hide in retries, timeouts, and partial failures.

## 28. Benchmarking: Less Memory Does Not Always Mean Faster

Measures that lower RAM can trade into:

- More CPU to decode/decompress.
- More I/O from cache misses or disk spills.
- Longer waits from concurrency caps.
- More copying to avoid shared buffers.
- Worse locality if batches are sliced too small.
- Locking/coordination overhead on a shared budget manager.

### Metrics to Measure on Identical Workloads

| Metric | Explanation |
| --- | --- |
| Peak RSS and container memory | Did OOM risk actually drop? |
| Heap used/retained, external/native | Where does memory sit and why is it alive? |
| Cache weighted bytes and hit/miss | How many misses did shrinking memory cause? |
| Queue depth / queue bytes | Did backlogs stay bounded? |
| In-flight bytes and active counts | How much overlap drives peaks? |
| Allocation rate and GC pauses | Did buffer reuse/streaming actually cut allocations? |
| Throughput and p50/p95/p99 latency | Did backpressure protect resources at the cost of stalls? |
| Rejections, timeouts, retries, drops | Any side effects on correctness or QoS? |
| Copy/pack/scatter bytes | Did DOP layouts add extra intermediate memory? |

### Stress Scenarios

1. **Many tiny items:** inspect per-entry metadata overhead.
2. **One giant item:** confirm oversize rejection or streaming before huge allocation.
3. **Long-tailed distribution:** p99 item size far exceeds the mean.
4. **Producer faster than consumer:** queue stays bounded; upstream sees backpressure.
5. **Same-key cache miss burst:** avoid spawning hundreds of duplicate loads.
6. **Slow downstream:** output buffers/snapshots do not pile up unchecked.
7. **Errors and cancellations:** permits, references, and pooled buffers release cleanly.
8. **Bidirectional layout conversion:** measure peak while AoS and SoA coexist.
9. **Long-running steady load:** watch retained size, fragmentation, pools, and caches.
10. **Restart/recovery:** confirm accepted data is not lost against policy.

Document OS, JDK/Node version, GC, heap limits, CPU, payload sizes, codecs, and concurrency caps. Never cite benchmarks from mismatched workloads to promise RAM cuts or speedups.

## 29. Common Mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Capping only `queue.length` | A few huge payloads blow RAM. | Cap total weighted bytes and max item size. |
| Capping only active workers | Waiting tasks and unconsumed outputs still pile up. | Bound queues + active/result budgets. |
| Requesting permits after decoding | Memory peak already happened before checking. | Admit before large allocations; estimate decoded size. |
| Treating TTL as a hard cap | Unexpired entries can surge faster than expiration. | Combine max bytes/entries with eviction. |
| Treating cache `byteLength` as RSS | Misses overhead and temporary copies. | Name metrics accurately; measure heap/native/RSS. |
| Unbounded buffer pools | Saves allocations while retained memory climbs endlessly. | Max idle bytes, max buffer size, and eviction. |
| Returning buffers too early | Consumers read data already reused elsewhere. | Enforce ownership; release after final consumer finishes. |
| Skipping release on error paths | Counters never drop; queues wedge permanently. | `finally`/RAII and cancellation tests. |
| Releasing twice | Negative counters or over-budget permits granted. | Allow tokens/permits to release only once. |
| Huge cache keys or too many keys | Metadata/key memory exceeds payload estimates. | Cap counts, estimate metadata, and profile. |
| `get()` returning internal mutable arrays | Callers mutate cache or race. | Defensive copies, owned immutable views, or dedicated read APIs. |
| Assuming streaming is always O(1) memory | Grouping/sorting/decoders can retain full input. | Audit algorithm state, spill, and cardinality. |
| Building new snapshots before consumers finish | Peak scales with queued versions. | Snapshot caps, versioning, backpressure. |
| Measuring only post-GC / steady state | Misses parse/pack/merge peaks. | Capture memory timelines and concurrency stress tests. |
| Silently dropping items on full queue | Loses events / breaks processing commitments. | Drop only per contract; otherwise retry/backpressure/durable queue. |
| SoA conversion misaligns row IDs | Wrong results despite fewer bytes. | Sync columns, keep IDs, run property tests. |
| Tuning caches without watching p99 | Higher hit rate while requests wait longer. | Measure end-to-end latency and error/rejection rates. |

## 30. Practice Exercises

### Exercise 1 — Queue Count Cap vs. Byte Cap?

A queue is capped at 500 items. 490 small items are 1 KiB and 10 large items are 3 MiB. Calculate current payload.

**Answer:**

\[
490\times 1\text{ KiB} + 10\times3\text{ MiB}
=490\text{ KiB}+30\text{ MiB}
\approx30.48\text{ MiB}.
\]

If all 500 items are 3 MiB, payload reaches 1,500 MiB. **Count caps do not protect byte budgets.**

### Exercise 2 — Concurrent Request Limit

The in-flight buffer budget is 160 MiB; each request may retain up to 6 MiB during processing. At most how many requests can simultaneously hold the full 6 MiB?

**Answer:** `floor(160/6)=26`. When requests vary in size, weighted permits utilize RAM more effectively than a flat count cap.

### Exercise 3 — Does TTL Replace a Cap?

A cache has a 30-minute TTL, receiving 50,000 results/sec, each 2 KiB payload. Ignoring eviction and overhead, if retained for the full 30 minutes, what is the theoretical payload?

**Solution:** `50,000 × 1,800 = 90,000,000` entries; times `2,048` bytes gives `184,320,000,000` bytes, roughly **171.7 GiB**. TTL does not replace `maxEntries` or `maxWeightedBytes`. This models every entry staying live across the TTL without duplicate keys.

### Exercise 4 — Small Compressed Image

A 300 KiB image file decodes into a 4096×4096 RGBA buffer. Compute pixel bytes alone and explain why a 300 KiB permit is invalid.

**Answer:** `4096 × 4096 × 4 = 67,108,864 bytes = 64 MiB`, excluding source file, resize buffers, decoder state, and output. Permits must budget **decoded/processing peaks**, not just compressed input size.

### Exercise 5 — Premature Release

A function reserves a 4 MiB permit, allocates a `Uint8Array`, returns the array to the caller, and calls `release()` in `finally`. The caller keeps the array for 10 minutes.

**Question:** Which invariant is broken?

**Guidance:** The counter thinks 4 MiB was freed while the buffer stays alive. Transfer the permit with ownership or wrap it with `close/release` invoked where the final consumer finishes.

### Exercise 6 — LRU Cache

A cache holds A (4 KiB), B (3 KiB), C (3 KiB), with a 10 KiB limit. After reading A, D (5 KiB) is added. Under LRU where newly added items are most recent, which entries must be evicted to fit D?

**Answer:** After reading A, least-to-most-recent order is B, C, A. Adding D needs 5 KiB free: evict B (3 KiB), then C (3 KiB). A (4 KiB) and D (5 KiB) remain, totaling 9 KiB.

### Exercise 7 — Is Streaming Enough?

A pipeline reads a file in 64 KiB chunks yet stores all records in `Map<userId, List<Event>>` until EOF. Can you claim O(64 KiB) memory usage?

**Answer:** No. The reader buffer is small, yet the aggregation map/lists still grow with keys and events. Analyze **algorithmic state** and add partitioning/spilling or windowing if requirements allow.

### Exercise 8 — Peak During Layout Conversion

While converting AoS to SoA, the system holds 100 MiB AoS, 40 MiB new columns, 12 MiB indices, and 20 MiB input buffers—assumed independent. What is the coexisting payload/intermediate estimate?

**Answer:** `100+40+12+20 = 172 MiB`. This is not full RSS; metadata, runtime, and allocators add more.

### Exercise 9 — Backpressure and Backlog

A producer emits 1,200 events/sec while the consumer handles 1,000 events/sec. Without backpressure, roughly how many events accumulate after 5 minutes?

**Answer:** `(1200-1000)×300 = 60,000` events. At 4 KiB average payload, payload alone grows ~**234.4 MiB**; length skew and metadata can push real RAM higher.

### Exercise 10 — Testing Budgets

Add tests for `ByteBudget` and `BoundedCache`:

- Reserve exact limit, 1 byte over limit, negative bytes, and 0.
- Call release twice and check counters never go negative.
- Replace an existing cache key with smaller and larger payloads.
- Insert an entry larger than the entire budget; verify existing cache stays untouched.
- Mutate input array after `put` and returned array from `get`.
- Have two threads call `put/get` on the same Java cache; verify entry count and byte sum never exceed caps.

*Guidance:* Assert **invariants after every operation**, not merely return values. Check temporary allocations and real memory in integration tests.

### Exercise 11 — Is the Optimization Worth It?

A buffer pool cuts allocation rate by 50% yet pins 300 MiB of extra idle buffers, pushing RSS past container limits at peak load.

**Question:** Keep the pool as-is?

**Guidance:** No. Re-evaluate max idle bytes, eviction, size classes, and concurrent borrows. Cutting allocations is pointless if it raises OOM risk; measure both latency and RSS after tuning.

### Exercise 12 — Protecting Critical Data

A telemetry queue permits sampling while a payment queue forbids losing acknowledged messages. When full, may both apply the same drop-oldest policy?

**Answer:** No. Telemetry can drop/sample if contracted; payments require durable acknowledgments, backpressure/retries/idempotency, and proper error handling. **Memory caps never justify unilaterally changing data commitments.**

## 31. Design and Operations Checklist

Before shipping a buffer, cache, or pipeline to production, check:

1. **Bound of what?** Payload bytes, allocated capacity, retained heap, off-heap, or RSS?
2. **Counted all coexisting copies?** Encoded, decoded, domain, batches, outputs, caches, and retries?
3. **Is max item size explicit?** Are oversized items caught before huge allocations?
4. **Both byte cap and count cap?** For variable-length items, count caps alone fall short.
5. **Hard caps and watermarks?** What happens when full; when does intake resume?
6. **Does backpressure reach the source?** Or is only the worker pool bounded while backlogs grow unchecked?
7. **Who owns the buffer?** Copy, transfer, shared, or borrowed; who releases and when?
8. **Cache eviction/admission?** Does TTL pair with weighted byte and count limits?
9. **Are pending results bounded?** Cache miss bursts, slow consumers, and snapshot backlogs?
10. **Can intermediates stream?** Are sort/join/group states genuinely bounded?
11. **Do limits preserve correctness?** Retries, idempotency, transactions, and no uncontracted data loss?
12. **Measured the whole process?** Heap, RSS, external/native, GC, peaks, and memory timelines?
13. **Tested error paths?** Cancellation, exceptions, double release, worker crashes, and retained buffers?
14. **Balanced costs?** CPU, disk I/O, hit rate, p95/p99, throughput, and complexity after cutting RAM?

A reliable system does not merely "have enough RAM in a normal benchmark"; it exhibits **predictable behavior when data sizes, traffic, or downstream latency exceed expectations**.

## 32. Summary

- **Buffers, caches, and intermediate data all need lifecycle-aware bounds**, not bare record or task counts.
- **Byte caps and item-count caps complement each other.** Define clear weights, max item sizes, hard/soft caps, and full-queue policies.
- **Admission before allocation and upstream backpressure** matter far more than checking RAM after data is already retained. Bounded workers do not replace bounded backlogs.
- **Caches need size-aware eviction and admission.** TTL or LRU alone never guarantees a hard memory cap; cache hit rates must be weighed against RAM, GC, and latency.
- **Streaming, chunked batching, and disk spilling** reduce coexisting data, though sorting/joining/grouping still carry their own state requirements.
- **Ownership governs release timing.** Buffers passed to consumers, shared views, and snapshots can keep memory alive far past the creating function's scope.
- **AoS/SoA, ECS, pooling, and double buffering** bring locality, batching, or version-safety benefits, alongside intermediate buffer costs and memory peaks.
- **Measure the right layer and measure peaks:** logical budgets do not equal RSS; monitor heap, native/external, allocation rate, queue bytes, and end-to-end latency.
- **Correctness must never be sacrificed to save RAM:** preserve IDs, versions, ordering, accepted data, write rights, and retry/commit rules.

**Closing question:** For a system ingesting data faster than it can consume, can you specify **how many bytes may sit in every buffer/cache/batch, who owns them, whether full queues wait or reject, when memory is released, and which measurements prove peaks actually stay within budget**?
