# Tracking Retained Data and Leak-Causing Reference Paths

> **Chapter:** Diagnostics  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Identifying data that has outlived its business value yet remains kept alive by a reference path from garbage collection roots; tracking objects, buffers, caches, event listeners, async tasks, and ECS/SoA via heap graphs, retained size, snapshots, and regression tests.

A service may handle requests very fast right after startup, then steadily grow in memory over hours. A simulation app using SoA might allocate tiny `Uint8Array` views continuously yet see resident memory climb by hundreds of megabytes. A Java program might finish requests while request data objects stay on the heap via a `ThreadLocal`, static cache, or uncleaned queue.

**The diagnostic question is not merely "how much was allocated?", but "what data is still referenced, which reference path keeps it alive, why does that path still exist, and is the data still needed under its lifecycle contract?"**

This is directly a **Data-Oriented Programming (DOP)** problem. When separating data models from processing, using immutable snapshots at boundaries, organizing SoA/ECS columns, or batch processing, you must also design **ownership**, **lifetime**, **transient state**, and **derived indices/caches**. Optimizing cache locality accomplishes little if a forgotten reference prevents an entire chunk or large buffer from ever being freed.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **allocation**, **reachable/live objects**, **garbage**, **retained memory**, **caches**, **logical leaks**, and **native memory leaks**.
2. Read a **heap reference graph** from GC roots to a suspect object, distinguishing strong/weak edges and multiple retaining paths.
3. Explain **shallow size**, **retained size**, and **dominators** without mistakenly summing every reachable object.
4. Distinguish true live-set growth from uncollected garbage, allocator retention, fragmentation, JIT/runtime warm-up, and leaks.
5. Use heap snapshots/diffs, allocation profiles, and memory timelines to produce evidence of retaining paths.
6. Recognize leaks through global `Map`/`Set`/arrays, event listeners, intervals/timers, closures, pending Promises, queues, caches, and retry tasks.
7. Spot cases where a **small view pins a huge backing `ArrayBuffer`**; know the difference between `subarray` and `slice`.
8. Design **byte/lifetime-bounded caches**, owned copies, and deliberate cleanup.
9. Diagnose Java `static` registries, `ThreadLocal`, executor queues, and classloader/native/direct buffers appropriately.
10. Track ECS entity lifecycles, archetypes/chunks, indices, object pools, and snapshots without confusing entity IDs with dense rows.
11. Write deterministic tests for the invariant "zero entries/handles remain after cleanup" instead of waiting on non-deterministic GC timing.
12. Evaluate heap, RSS, external memory, allocation rate, GC logs, and workload profiles together.
13. Follow a repeatable diagnostic workflow that is operationally safe and avoids exposing sensitive data in heap dumps.

## 2. Three Easily Confused States: Allocated, Reachable, Needed

When code creates an object, the engine may allocate memory for it. Afterward, the object can be in one of three states:

- **Still needed:** the application still uses the data under its business or algorithmic contract.
- **Reachable but no longer needed:** code has finished the data's lifecycle, yet a `root → ... → reference` chain still holds it.
- **No longer reachable via retaining edges:** no strong-reference path remains; the memory is usually eligible for GC reclamation, though **when GC runs and whether RAM is returned to the OS are not guaranteed by code**.

A leak in a managed runtime usually falls into the second category: GC still considers the data live because valid machine-level references exist, even though in terms of **application lifetime** it should have been discarded.

### 2.1. Logical leaks differ from "forgetting `free`"

In C/C++, code can lose pointers to memory that still must be freed. In Java and JavaScript, GC reclaims objects that are **no longer kept alive**. However, GC **does not know** a request record expired by business logic if a `Map`, listener, or task still holds a reference to it.

```text
Request completes
       |
       | per business logic: request data is no longer needed
       v
Yet a singleton Map still holds requestId -> RequestContext
       |
       v
RequestContext stays reachable => GC is not allowed to reclaim it
```

### 2.2. Is an intentional cache a leak?

A cache keeping data to improve performance is not automatically a leak. Ask:

- Does the cache have a **size bound** or eviction policy?
- Is there a TTL or invalidation condition?
- Does it grow unboundedly with request count?
- Are hit rate and actual benefit measured, or is it just "saved just in case"?
- Is the data sensitive and retained longer than policy allows?
- Does the memory budget include **backing buffers, metadata, indices, and per-entry overhead**?

An unbounded cache storing every request once is an **operational leak**, even though every reference is valid at the language level.

## 3. Heap Graph: Nodes, Edges, and GC Roots

Model objects as a directed graph:

\[
G=(V,E),
\]

where:

- \(V\): objects/arrays/maps/closures/buffers or managed nodes represented by the profiler.
- \(E\): references from one node to another.
- \(R\subseteq V\): root nodes/starting anchors considered reachable by the engine (*GC roots*).

An object is kept alive by strong references if there is a **path from a root to it along retaining edges**, under the runtime's exact GC semantics.

```mermaid
flowchart TD
    R["GC Root: module/application lifetime"] --> M["Singleton cache Map"]
    M --> E["Entry: request-451"]
    E --> C["RequestContext"]
    C --> B["16 MiB buffer"]
    R --> L["Event loop / active listener registry"]
    L --> H["Handler closure"]
    H --> C
```

In this diagram, `RequestContext` has **two retaining paths**: the cache and the listener. Removing the cache entry alone is insufficient if the event handler remains registered.

### 3.1. What are GC roots in practice?

Depending on the runtime, retaining roots can include:

- Global/module-level objects and singleton state.
- References on the stack of an active thread.
- Closures/contexts held by a scheduler or active listener.
- Runtime handles, native/JNI handles, and internal engine structures.
- In Java: threads, classloaders/class metadata, and static fields reachable through them.
- Work queues, active timers, or callback registries retained by the runtime.

This is a conceptual model. **Specific root types and edge labels** depend on V8/Node/Chrome, HotSpot/JVM, and the profiler tool. Do not assume node/edge names from one heap snapshot apply identically across all runtimes.

### 3.2. Strong and weak references

A normal **strong reference** keeps an object alive. Structures like `WeakMap` (JavaScript) or `WeakReference` (Java) are interpreted differently by GC; they do not provide the same retention guarantee as a strong reference.

However:

- Not every edge labeled "weak" makes related values vanish immediately.
- JavaScript `WeakMap` tracks key reachability under ephemeron semantics, requiring attention to value references back to keys.
- `WeakRef` and `FinalizationRegistry` do not provide deterministic cleanup timing.
- Internal runtime roots/edges can complicate conclusions from a single snapshot.

**The primary fix is usually correcting lifetime, ownership, and cleanup**, not swapping every `Map` for a weak structure.

## 4. Shallow Size, Retained Size, and Dominators

A tiny object can keep a huge memory region alive.

Suppose:

```text
Root
 └── Cache (small shallow size ~ a few hundred bytes)
      └── Entry
           └── View (small shallow size)
                └── ArrayBuffer (16 MiB payload)
```

### 4.1. Shallow size

**Shallow size** is the memory occupied by an object itself as accounted by the profiler (excluding objects it references). Exact accounting varies by runtime and tool.

A `Uint8Array` view has small shallow size even when its backing `ArrayBuffer` holds a large payload. Looking only for the "largest shallow objects" can miss the small view/cache retaining them.

### 4.2. Retained size

**Retained size** generally estimates how much memory becomes unreachable if a given object and the nodes it dominates are removed, within the profiler's heap-graph model.

It is not simply the sum of shallow sizes of **all reachable descendants**. If a child object is also reachable via another path, deleting one node's reference will not free that child.

### 4.3. Dominator

In a graph with a conceptual super-root, node \(D\) **dominates** node \(X\) if **every path from the root to \(X\)** passes through \(D\).

```text
          Root
         /    \
      Cache   Listener
         \    /
         Context
            |
        BigBuffer
```

Here, `Cache` does not dominate `Context` because a path runs through `Listener`. `Listener` does not dominate `Context` either. Freeing `Context` and `BigBuffer` requires clearing **all retaining strong-reference paths**, not just the first edge discovered.

### 4.4. Why does retained size matter?

- It highlights **high-level retention hubs**: a small `Map` retaining thousands of contexts.
- It groups growth by cache/session/task rather than scattered `byte[]` or string instances.
- It frames the question: "if this reference is dropped, what actually gets freed?"
- It lets you inspect the **dominator tree** instead of wading through millions of unrelated allocation sites.

Still, retained size remains a **snapshot/model estimate**; with external/native memory, shared backing stores, and weak semantics, profiler figures may not match OS-reclaimed RSS exactly.

## 5. Do Not Conclude a Leak Just Because RSS Increases

Many causes can make a memory curve rise:

| Phenomenon | Signal | Necessarily a leak? |
|---|---|---|
| Warm-up/cache fill | Initial rise, then plateau | No |
| Allocation bursts | `heapUsed` rises then drops across GC | No |
| Heap compaction/GC schedule | Sawtooth oscillation over cycles | No |
| Live-data leak | Post-GC baseline climbs steadily with workload | Strongly suspect |
| Unbounded cache | Entries and retained graph grow with requests | Likely logical leak |
| Native/direct buffer retention | RSS/external rises while JS heap stays flat | Possibly |
| Allocator fragmentation | RSS stays high despite fewer live allocations | Not necessarily |
| Memory-mapped files | RSS reflects resident pages | Not by itself a leak |
| Queue backlog | Pending jobs grow due to slow consumer | May be overload needing backpressure |
| Intentional snapshots | Multiple versions pinned by active readers | May be valid within a bounded window |

### 5.1. Specify the measurement frame of reference

In Node.js:

- `heapUsed`: portion of the V8 heap currently in use at measurement time.
- `heapTotal`: size of the V8 heap currently allocated/reserved.
- `external`: memory of off-V8-heap objects managed by or bound to V8.
- `arrayBuffers`: memory tied to `ArrayBuffer` and `SharedArrayBuffer`, including Node.js Buffers per runtime mechanics; typically a **subset of external**, so do not add both as independent totals.
- `rss`: resident set size of the process, spanning more regions than the V8 heap.

Example:

```typescript
import { memoryUsage } from "node:process";

function readMemory() {
  const m = memoryUsage();

  return {
    heapUsedMiB: m.heapUsed / (1024 * 1024),
    heapTotalMiB: m.heapTotal / (1024 * 1024),
    externalMiB: m.external / (1024 * 1024),
    arrayBuffersMiB: m.arrayBuffers /
      (1024 * 1024),
    rssMiB: m.rss / (1024 * 1024),
  };
}
```

Exact fields and accounting can vary by Node/V8 version. **Never rely solely on `heapUsed` to claim there is no leak** when workloads use buffers or direct/native resources.

### 5.2. Difference between "unreachable" and "OS reclaims RAM"

After references are cleared, GC may reclaim objects, yet the allocator/runtime can keep pages for future allocations. RSS might not drop immediately or return to its initial level. That **does not disprove** that cleanup worked.

To verify, combine:

- Application-tracked live entry/handle counts.
- Live/retained objects in heap snapshots.
- GC cycles and baselines across multiple rounds.
- External/native memory metrics.
- Request throughput and job backlog over time.

## 6. Running Example: Retaining a Payload Too Long After a Request

A service receives a 16 MiB image to extract 128 bytes of metadata. Afterward, only the **128-byte metadata** needs to stay cached for a few minutes.

Desired data flow:

```text
Incoming bytes (16 MiB)
      |
      v
Decode / inspect / validate
      |
      v
Metadata 128 bytes (owned copy)
      |
      v
Bounded cache + expiry
      |
      v
Evict when lifetime ends
```

Leak-prone path:

```text
Incoming bytes (16 MiB)
      |
      v
subarray(128, 256)  // small view
      |
      v
Unbounded module-level Map or array
      |
      v
Each cache entry retains the entire 16 MiB backing store
```

This example can be diagnosed via **reference paths**, not just allocation counters.

### 6.1. Lifecycle contract

| Data | Owner | Valid lifetime |
|---|---|---|
| 16 MiB payload | Request handler | From receipt until request processing finishes |
| 128-byte metadata | Cache module | Specific TTL and byte limit |
| Hash/index by request ID | Cache module | Same lifetime as cache entry |
| Temporary handler/timer | Operation scope | Until cleanup/cancellation |
| Response DTO | Transport layer | Until response completes |
| Diagnostic snapshot | Diagnostics tooling | Per policy; must be bounded |

Each data item should have **one clear owner** and an end-of-lifetime rule; if references must be shared, define who may retain them past the request.

## 7. Obvious Leak: Unbounded Map Keyed by Request ID

Node.js/TypeScript example:

```typescript
const requestPayloads = new Map<string, Uint8Array>();

function onRequest(
  requestId: string,
  payload: Uint8Array
): void {
  // Process payload here...
  requestPayloads.set(requestId, payload);
}
```

If `requestId` is always fresh and there is no `delete`, TTL, or cap, `requestPayloads` retains `Uint8Array` instances even after requests finish.

**Retaining path:**

```text
Module environment / singleton root
  → requestPayloads Map
  → entry keyed by requestId
  → Uint8Array view
  → backing ArrayBuffer
```

### 7.1. The real fix is not "wait for GC"

Raising heap limits or calling `global.gc()` will not fix it. A strong-reference path still runs from `Map` to the payload, so GC must keep it.

Remediation:

1. **Do not store** payloads if downstream does not need them.
2. If metadata is needed, **copy only the required bytes**.
3. Bound entry count and **bound total bytes**.
4. Define TTL/invalidation/cancellation.
5. Delete secondary indices and references on eviction.
6. Check data ownership and whether other references still pin the backing store.

### 7.2. Entry count is useful but insufficient

`requestPayloads.size` growing with request count is a clear signal. Yet even with just 100 entries, if each retains a 16 MiB backing buffer, retained memory is massive.

Measure the **size of backing data actually retained**, not merely view lengths and key counts.

## 8. View Trap: `subarray` Retains the Entire Backing Buffer

`subarray` creates a **shared view over the buffer**, without copying the payload:

```typescript
function badExtractMetadata(
  input: Uint8Array
): Uint8Array {
  return input.subarray(128, 256);
}
```

If `input` points into a 16 MiB buffer, the 128-byte view still references the same `ArrayBuffer`. Retaining the view prevents the 16 MiB backing buffer from becoming garbage.

### 8.1. Fix with an owned copy

```typescript
function extractOwnedMetadata(
  input: Uint8Array
): Uint8Array {
  if (input.length < 256) {
    throw new RangeError("Payload too short");
  }

  // Create a Uint8Array owning its own backing buffer, even when
  // input is actually a Node.js Buffer (which has different slice semantics).
  return Uint8Array.from(input.subarray(128, 256));
}
```

Comparison:

```typescript
const big = new Uint8Array(16 * 1024 * 1024);
big[128] = 42;

const borrowed = big.subarray(128, 256);
const owned = big.slice(128, 256);

big[128] = 99;

console.log(borrowed[0]); // 99: shared backing store.
console.log(owned[0]);    // 42: independent copy.
```

**Caution:** `Uint8Array.prototype.slice` copies; `Uint8Array.prototype.subarray` shares. For Node.js `Buffer`, view/slice methods have Node/Buffer-specific semantics that must be checked against the exact API; **never assume identically named methods across buffer types copy**. For an explicit copy, use `Uint8Array.from(view)` or `Buffer.from(view)` per verified API and runtime version.

### 8.2. View byte length does not reflect retained backing bytes

`borrowed.byteLength === 128` does not mean the cache entry retains only 128 bytes. It may pin a 16 MiB backing store.

Thus, a cache "capping total `view.byteLength`" can still drift drastically if each view pins a distinct large buffer. **Normalizing into owned copies before inserting into the cache** aligns the memory budget with data the cache actually owns.

### 8.3. Sharing views is not always wrong

In a hot kernel, avoiding copies can be crucial. A shared view is reasonable when:

- The backing buffer's owner outlives all uses by design.
- Views are never retained past the owner's lifetime.
- Aliasing/mutation rules are explicit.
- Consumers do not unexpectedly pin an entire large pool.
- Shared ownership is accounted for in budgets and cleanup.

**Zero-copy is a lifetime and ownership tradeoff**, not proof against leaks.

## 9. Byte-Budgeted Cache with Explicit Ownership

A sound cache need not rely on weak references to "hope for GC." It can use **strong references with hard bounds and eviction**.

### 9.1. Byte-budgeted LRU

TypeScript example where the cache accepts `Uint8Array` and owns its copies:

```typescript
class ByteBudgetCache {
  private readonly entries = new Map<string, Uint8Array>();
  private bytes = 0;

  constructor(private readonly maxBytes: number) {
    if (
      !Number.isSafeInteger(maxBytes) ||
      maxBytes < 0
    ) {
      throw new RangeError("Invalid maxBytes");
    }
  }

  get size(): number {
    return this.entries.size;
  }

  get usedBytes(): number {
    return this.bytes;
  }

  set(key: string, payload: Uint8Array): boolean {
    if (typeof key !== "string") {
      throw new TypeError("key must be a string");
    }

    // Check before copying to avoid useless allocation.
    if (payload.byteLength > this.maxBytes) {
      return false;
    }
    // Create a plain owned Uint8Array copy, even for Buffer inputs.
    const copy = Uint8Array.from(payload);

    const old = this.entries.get(key);
    if (old !== undefined) {
      this.bytes -= old.byteLength;
      this.entries.delete(key);
    }

    while (
      this.bytes + copy.byteLength > this.maxBytes
    ) {
      const oldest = this.entries.keys().next().value
        as string | undefined;

      if (oldest === undefined) break;
      this.delete(oldest);
    }

    this.entries.set(key, copy);
    this.bytes += copy.byteLength;
    return true;
  }

  get(key: string): Uint8Array | undefined {
    const value = this.entries.get(key);
    if (value === undefined) return undefined;

    // Refresh recency.
    this.entries.delete(key);
    this.entries.set(key, value);

    // Caller never receives a mutable alias to cached bytes.
    return value.slice();
  }

  delete(key: string): boolean {
    const value = this.entries.get(key);
    if (value === undefined) return false;

    this.entries.delete(key);
    this.bytes -= value.byteLength;
    return true;
  }

  clear(): void {
    this.entries.clear();
    this.bytes = 0;
  }
}
```

Example:

```typescript
const cache = new ByteBudgetCache(1024);

const input = new Uint8Array(16 * 1024 * 1024);
input[128] = 7;

cache.set("req-1", input.subarray(128, 256));
console.log(cache.size);      // 1
console.log(cache.usedBytes); // 128, because set copied the bytes.
```

**Core guarantees of this example:**

- Every cached entry holds an **owned copy** detached from the caller's backing buffer.
- `get` also returns a copy, preventing mutable aliasing from corrupting cached bytes.
- `usedBytes <= maxBytes` for payload bytes owned by the cache.
- Deleting an entry removes cache references to the data.
- LRU order uses `Map` insertion order updated on `get`/`set`.

**What this example does not yet guarantee:** TTL, memory budgets for keys/Map metadata/objects, caps on zero-byte entries, pressure from many concurrent cache instances, cross-worker synchronization, encryption/PII retention policies, or when OS RSS drops. Production caches should also enforce an **entry count limit**, TTL or bounded key space, and hit/eviction metrics.

### 9.2. Bounded without TTL can still leave dangerous stale data

A byte cap stops payloads from growing forever in the example, yet an entry could live indefinitely under low traffic without a TTL. For sensitive or time-varying data, enforce expiration/invalidation by contract, not size caps alone.

### 9.3. Check key replacement accounting

When updating an existing `key`, the code subtracts the old entry's byte count before storing the new copy. Never omit that step, or `usedBytes` and eviction logic will drift even though GC tracks runtime objects properly.

## 10. Another Root Path: Event Listeners Capturing Closures

A listener registered on a long-lived emitter can retain a closure, and the closure can retain request data.

```typescript
import { EventEmitter } from "node:events";

function attachExpensiveListener(
  bus: EventEmitter,
  payload: Uint8Array
): () => void {
  const onTick = () => {
    if (payload.length > 0 && payload[0] === 255) {
      // Illustrative use of payload inside callback.
      console.log("Marker matched");
    }
  };

  bus.on("tick", onTick);

  // Caller must invoke disposer at end of lifetime.
  return () => {
    bus.off("tick", onTick);
  };
}
```

If `bus` is a singleton and each request calls `attachExpensiveListener` without calling the disposer, the listener list grows with requests and can retain old payloads.

```text
Long-lived EventEmitter
  → listener list
  → callback closure
  → captured payload
  → backing buffer
```

### 10.1. Cleaning up with explicit lifecycles

```typescript
const bus = new EventEmitter();

const dispose = attachExpensiveListener(
  bus,
  new Uint8Array(1024)
);

console.log(bus.listenerCount("tick")); // 1

dispose();

console.log(bus.listenerCount("tick")); // 0
```

This demonstrates **observable cleanup**. A listener count of 0 proves the emitter no longer holds the callback for that event; it **does not prove** every other reference to `payload` is gone.

### 10.2. `once` does not always solve lifetime

`bus.once("tick", handler)` unregisters after the event fires. Yet if the event **never fires**, the listener stays in the registry. You still need cancellation/timeout/teardown rather than waiting on an event assumed to arrive.

### 10.3. Closure retention must be measured on the real engine

V8 can optimize which variables closures capture. Do not assume "every local variable in the scope stays retained forever." When inspecting closures, examine **actual captured bindings in a heap snapshot** and real root paths. Here `onTick` intentionally reads `payload` to create a meaningful reference.

## 11. Timers, Promises, and Pending Tasks Retaining Live Data

Code that starts polling and forgets to stop can retain payloads/contexts via callbacks.

```typescript
function startPolling(
  getStatus: () => Promise<void>,
  intervalMs: number
): () => void {
  if (
    !Number.isFinite(intervalMs) ||
    intervalMs < 1
  ) {
    throw new RangeError("intervalMs");
  }

  const handle = setInterval(() => {
    void getStatus().catch(error => {
      // Log minimal error info, never raw request payloads.
      console.error("Polling failed:", error);
    });
  }, intervalMs);

  return () => clearInterval(handle);
}
```

Callers must store and invoke the disposer when the operation ends.

### 11.1. Clearing a timer does not cancel in-flight work

`clearInterval(handle)` stops future ticks, yet an already-running `getStatus()` may remain pending and retain captured state. To cancel actual I/O, use `AbortController`/cancellation APIs supported by the component, await or bound in-flight tasks, and ignore stale late results by version.

### 11.2. Unresolved Promises do not automatically mean memory leaks

A pending Promise **does not necessarily** stay alive forever if it is no longer reachable from roots and the runtime holds no active handles for it. Find the **actual retaining path**: active network requests, callback registries, queues, timers, pending tasks. Never infer a cause solely from seeing "Promise" in a histogram.

### 11.3. A queue backlog is also a retainer

```text
Root
  → executor/worker queue
  → queued task
  → captured request payload
```

If producers generate 10,000 tasks/s while consumers handle 5,000 tasks/s, the pending queue can grow unboundedly. This is an **overload/backpressure failure** rather than a simple "forgot to call `delete`" bug.

Enforce queue capacity, controlled reject/drop/retry policies, backlog metrics, and domain-level cancellation; never add workers blindly when the database/storage layer is the bottleneck.

## 12. `WeakMap`, `WeakRef`, and `FinalizationRegistry`: Using Their Semantics Properly

`WeakMap` fits attaching auxiliary metadata to **object keys** without letting the metadata registry itself keep those keys alive indefinitely.

```typescript
const metadata = new WeakMap<
  object,
  Readonly<{ lastSeen: number }>
>();

function annotate(
  target: object,
  lastSeen: number
): void {
  metadata.set(target, { lastSeen });
}
```

When `target` is no longer reachable via other strong references, weak-key semantics allow the entry not to keep `target` alive solely due to this registry.

### 12.1. Limitations

- `WeakMap` accepts only object or non-registered-symbol keys under modern JavaScript semantics; it cannot serve as a lookup cache by arbitrary string request IDs.
- You cannot enumerate keys or read `size` on a `WeakMap` as on a standard `Map`.
- Weak keys provide neither a TTL nor deterministic eviction callbacks.
- Values holding references to other objects still follow GC/ephemeron graph semantics; never assume "weak means everything cleans itself up."
- `WeakRef.deref()` can return `undefined`, yet **when the target is collected** is non-deterministic.
- `FinalizationRegistry` must never be relied upon for correctness logic, closing files/sockets, releasing locks, or enforcing memory budgets.

### 12.2. Selection rule

**When data has a deterministic business lifetime**, use explicit cleanup/`delete`/`close`/`dispose` and budgets. Weak references are a specialized supplement, not a substitute for ownership contracts.

## 13. Java: Static Registries Retaining Data Beyond Business Lifetime

Java has GC, yet strong references from a static registry can keep object graphs alive long-term.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class RequestRegistry {
    private static final Map<String, byte[]> HISTORY =
        new ConcurrentHashMap<>();

    private RequestRegistry() {}

    public static void store(
        String requestId,
        byte[] payload
    ) {
        HISTORY.put(requestId, payload);
    }

    public static int entryCount() {
        return HISTORY.size();
    }
}
```

If every request ID is unique and entries are never evicted, both `Map` and `byte[]` grow with request count.

```text
Reachable class/classloader
  → static HISTORY
  → ConcurrentHashMap entries
  → byte[] payload
```

### 13.1. Solutions

- Do not cache raw payloads if only summaries are needed.
- Design caches bounded by bytes, entries, and time.
- Remove session/request entries when their lifetime ends.
- When a cache genuinely needs longevity, monitor hit rate, eviction, and occupancy.
- Align request data retention with privacy retention policies.
- Avoid turning every static registry into a "dumping ground for temporary data."

**Do not diagnose "the static field itself is the GC root" in an absolute sense.** Usually the root path runs through live runtime/classloader/class structures to the static field; tools display these edges differently.

## 14. Java `ThreadLocal` and Thread Pools

`ThreadLocal` stores data per thread. In a thread pool, worker threads outlive individual requests. If a request sets a context and fails to remove it, the context stays pinned to that worker thread past the request.

```java
public final class RequestContextScope {
    private static final ThreadLocal<byte[]> SCRATCH =
        new ThreadLocal<>();

    private RequestContextScope() {}

    public static void process(byte[] payload) {
        SCRATCH.set(payload);
        try {
            doWork();
        } finally {
            // Clean up even when an exception is thrown.
            SCRATCH.remove();
        }
    }

    private static void doWork() {
        byte[] current = SCRATCH.get();
        if (current == null) {
            throw new IllegalStateException(
                "Missing request context"
            );
        }
        // Illustrative processing logic.
    }
}
```

### 14.1. Why `finally` matters

If code calls `remove()` only after `doWork()`:

```java
SCRATCH.set(payload);
doWork();
SCRATCH.remove(); // Skipped if doWork() throws.
```

then an exception leaves `payload` alive until the next task overwrites it or the thread dies. Pool threads are long-lived, creating a request-lifetime leak.

### 14.2. Not every `ThreadLocal` needs immediate removal

Thread-local buffers **intentionally reused** to reduce allocations can be valid, provided they have size caps, trimming/eviction, and never retain sensitive request data past its lifetime. A thread-local buffer sized to the largest request ever seen can create a high memory floor per worker.

### 14.3. `ThreadLocal` weak keys do not automatically clear values

In typical JVM implementations, `ThreadLocal`'s internal table uses weak keys, yet values can remain retained until stale entries are expunged; never rely on "weak keys" instead of calling `remove` on long-lived threads. Exact behavior depends on the JVM/version.

## 15. Java Executor Queues, Classloaders, and Native Memory

Three other categories must be distinguished by root path and memory region:

### 15.1. Executor queues

```java
// Conceptual pattern:
Runnable task = () -> process(largePayload);
executor.execute(task);
```

If the queue is unbounded and producers submit faster than workers drain, queued `Runnable` tasks retain `largePayload` indefinitely.

Measure queue depth, enqueue/dequeue rates, rejection/timeout policies, and retained sizes. Use bounded executors where appropriate; never assume every `ThreadPoolExecutor` defaults to a bounded queue.

### 15.2. Classloader leaks

An application using plugins or classloader reloads can fail to release old loaders when:

- Threads spawned by a plugin never terminate.
- Static registries in long-lived classes hold plugin classes/instances.
- Listeners or global service registries still point into the plugin.
- Thread context classloaders point to an old loader.

A retained classloader keeps its class metadata and associated object graphs alive, growing memory across reloads. Trace **GC root → ... → old classloader**, rather than merely counting classes in a histogram.

### 15.3. Direct/off-heap buffers

`ByteBuffer.allocateDirect(...)` places payloads outside the Java heap, managed/reclaimed indirectly by GC according to wrapper lifetime and runtime mechanics. A Java heap histogram may show tiny wrapper objects without reflecting the native bytes held behind them.

If RSS/native memory climbs while Java heap live set stays flat, inspect direct buffer metrics, Native Memory Tracking (when enabled), and other native allocations. **NMT tracks HotSpot's instrumented scope**, not every native allocation made by third-party libraries.

Do not use a heap dump alone to rule out direct/off-heap/native leaks.

## 16. DOP, SoA, and ECS: Data Kept Alive by Indices and Chunks

A data-oriented system uses dense arrays, component chunks, ID maps, sparse sets, and caches. These cut per-object overhead in hot loops, yet create **retaining paths that are easy to miss when reading only domain logic**.

### 16.1. ID indices and component ownership

```text
World
  → archetype registry
  → chunk array
  → Position/Velocity component columns
  → optional per-entity reference fields

World
  → entityIdToLocation mapping
  → {archetype, chunk, row, generation}
```

When despawning an entity:

1. Invalidate its handle/generation.
2. Remove or reuse the row per storage rules.
3. Update mappings during swap-and-pop.
4. Clear component fields holding references to external objects.
5. Clean up secondary indices, event subscriptions, or timers bound to the entity.
6. Ensure snapshots/debuggers do not retain old chunks unboundedly.

### 16.2. Typed arrays do not guarantee zero leaks

`Float32Array` holds only numbers, so individual elements cannot retain objects. Yet **views retain backing buffers**, and a registry can retain views/chunks past their intended lifetime.

If a system allocates new chunks during archetype migration while keeping old chunks in an unbounded `retiredChunks` list, memory still climbs. If a component column is an array of object references, uncleared slots keep entire graphs alive.

### 16.3. Swap-and-pop and stale references

Suppose:

```text
Chunk rows: [E1, E2, E3, E4]
Remove E2
After:      [E1, E4, E3]
```

If `entityLocation[E4]` still points to row 3, a system can read the wrong slot or retain references to stale rows/columns. If code caches `rowIndex` in a long-lived cache, it can pin an entire chunk or break entity identity.

DOP separates **stable entity IDs** from **movable storage slots**. On structural changes, all related mappings must be updated across a clearly owned barrier/phase.

## 17. Object Pools and High-Water Retention

Object or array pools keep memory around for reuse. This helps when allocation is hot, yet can become **unbounded retention**.

Example:

```text
Frame 1: needs 10 chunks
Frame 2: needs 100 chunks
Frame 3..N: needs only 10 chunks
Pool keeps 100 chunks forever.
```

A pool can lock in the workload's "high-water mark," creating a high memory floor. That may be an intentional policy or a missing trim rule, depending on memory budgets and reuse frequency.

### 17.1. Pools need an explicit contract

- Max pooled bytes/chunks.
- Idle TTL and trim threshold.
- Grouping buffers by capacity/size class.
- Zeroing/clearing sensitive data before reuse when required.
- Never handing the same mutable buffer to two concurrent consumers.
- Tracking borrowed vs. returned counts.
- Leak detection for buffers borrowed and never returned.
- Overflow/burst policy when exceeding budget.

### 17.2. A small view can pin a large slab

Node.js Buffer pools, custom slab allocators, or memory arenas can back many slices with one shared slab. One surviving reference to a view inside a slab can keep the entire backing allocation from being freed.

**Base conclusions on actual ownership paths**, not just `slice.length`, especially when memory accounting attributes the slab/backing store to a separate node.

## 18. Why Histograms Alone Are Not Enough

A heap histogram may show:

```text
Class/Type              Count       Shallow bytes
Uint8Array               10000         small
Map                       1500         small
ArrayBuffer               10000        very large
String                    50000        ...
```

It suggests **what exists**, not **who retains it**.

10,000 live `ArrayBuffer`s could come from:

- Legitimate in-flight responses.
- A bounded cache filling up.
- A listener leak.
- Long-lived snapshots.
- Active stream queues not draining.
- Debug tools/heap snapshots holding references while profiling.
- An unbounded reusable pool.

Follow **growing object types** to **retaining paths** and the **dominator tree**, then check against logical lifetimes.

### 18.1. A retaining path is evidence, not a complete verdict

Suppose the profiler shows:

```text
root
 → Application
 → reports
 → ReportSession
 → buffer
```

If `ReportSession` is still active and its contract requires the buffer, this may be legitimate usage. Only if the session ended 3 hours ago yet was never removed from the registry do you have evidence of a logical leak.

**Reference paths answer "why does GC keep it?"; lifecycle contracts answer "should it be kept?"**

## 19. Systematic Diagnosis: From Symptom to Specific Owner

A sound workflow does not start with "add RAM/GC" or "wrap in WeakRef."

```mermaid
flowchart TD
    A["Memory grows over time"] --> B["Identify heap/external/native/RSS"]
    B --> C["Anchor workload milestones: requests, batches, entity lifecycles"]
    C --> D["Establish baseline then repeat matching workload"]
    D --> E["Compare live set, counts, cache/queue metrics"]
    E --> F{"Any objects growing continuously?"}
    F -->|No| G["Check warm-up, fragmentation, backlog, cache plateau"]
    F -->|Yes| H["Heap snapshot / object graph / dominator"]
    H --> I["Root → ... → object, inspect all strong paths"]
    I --> J["Cross-check owner/lifetime"]
    J --> K["Fix cleanup/budget/ownership"]
    K --> L["Regression test + profile on same workload"]
```

### 19.1. Criteria for each step

1. **Symptom:** p95 RSS, OOM, GC overhead, or latency rise?
2. **Memory domain:** managed heap, native, external, direct, or file mappings?
3. **Workload milestones:** after 10,000 requests? After 500 spawn/despawn cycles?
4. **Suspect data:** which object types grow linearly with requests instead of plateauing?
5. **Root path:** which registry holds the graph, and is there a second path?
6. **Lifetime:** when should the object have been disposed?
7. **Fix:** what is the minimal change breaking all invalid references?
8. **Proof:** after cleanup, do entry counts, roots, and live retained memory stabilize?
9. **Regression:** does the workload still run fast, accurately, and without losing valid data?

This turns a vague "I think there is a leak" into a **falsifiable hypothesis**.

## 20. Controlled Experiment Before Opening a Heap Dump

A large heap dump can hold millions of objects, take minutes to parse, and expose sensitive data. First run a small **reproducible experiment** to narrow hypotheses.

### 20.1. Test cycle for a suspected leak

```text
Phase A — baseline:
  start process, warm up the target behavior
  record request count, cache entries, pending jobs, heap/external/RSS

Phase B — generate workload:
  repeat N requests / events / ECS operations
  use published seed and payload sizes

Phase C — complete lifetime:
  wait for all requests to finish
  close listeners/timers, release borrowed buffers
  clear contexts required by contract

Phase D — observe:
  collect metrics after stabilization and natural GC cycles
  take heap snapshot if permitted and needed
  inspect retaining paths of suspect objects

Phase E — repeat:
  rerun identical workload/concurrency
  compare post-cleanup baseline across cycles
```

You do not need fine-grained instrumentation on every request. **Phase-based observation** separates transient in-use data from data that outlived its lifecycle.

### 20.2. Conditions held constant for comparison

- Identical input seed and payload sizes.
- Identical concurrent request count and arrival rate.
- Identical runtime/build/config/GC, heap limits, and cache policy.
- Identical "completed" milestone (never compare a freshly booted process with one mid-flight).
- Identical ECS spawn/despawn cycles or snapshot cycles.
- Do not attach a heavy profiler to only one variant when comparing performance.

### 20.3. Evidence stronger than one number

A clear investigative finding:

```text
After N requests:
  Map.size = N
  each entry references a 16 MiB payload
  all requests marked completed
  heap snapshot root path:
      Application -> Map -> entry -> payload -> buffer
```

This combines **workload-correlated growth**, **a concrete retaining path**, and **a contradiction with the lifecycle contract**. It is far stronger than "RSS looks like it's going up."

## 21. Node.js / Chrome DevTools: Investigating Retaining Paths

For Node.js/V8 applications, you can use heap snapshots with tools such as the Chrome DevTools Memory panel or compatible profilers, depending on environment.

### 21.1. Heap snapshot workflow

1. Capture a baseline at a relatively stable runtime point.
2. Run enough requests or operations to amplify growth.
3. Complete all valid work; record cache/queue/listener counts.
4. Capture a second snapshot at an equivalent milestone.
5. Use **Comparison/Diff** to find growing types/instances.
6. Select a suspect instance and inspect **Retainers / Retaining Paths**.
7. Check the **Dominator tree / retained sizes** and alternate root paths.
8. Cross-reference the owning code and lifecycle.
9. Fix cleanup, rerun the same workload, and compare.

Tab/column names vary across DevTools versions, so focus on **analysis principles** rather than rigid UI button positions.

### 21.2. Taking snapshots carries heavy impact

Node.js provides a snapshot API in some environments:

```typescript
import { writeHeapSnapshot } from "node:v8";

// Run only inside an approved diagnostic procedure.
// Syntax example only; NOT executed by this lesson.
const outputPath = writeHeapSnapshot();
console.log("Snapshot path:", outputPath);
```

**Operational warnings:**

- Heap snapshots can pause execution and consume substantial extra memory, risking OOM on processes already near limits.
- Snapshot files can contain strings, tokens, PII, and application payloads.
- Never expose inspector debug ports publicly on untrusted networks.
- Prefer staging/replicas or an isolated reproducer process over impacting production directly.
- Enforce permissions, retention limits, encryption, and deletion per policy.

### 21.3. Allocation timelines and heap snapshots answer different questions

- **Allocation profiling:** which code creates many objects? Needed to reduce allocation churn/GC.
- **Heap snapshot:** which objects remain alive at capture time, and who holds them? Needed for retaining paths.
- **Memory timeline:** how does memory evolve across time and workload?
- **GC telemetry:** is heap reclaimed, and how are pauses/old-gen pressure behaving?

A function allocating heavily may not leak if objects die fast. A registry allocating very little yet **keeping every object it receives** causes a major leak.

## 22. Java/HotSpot: Heap Dumps, JFR, MAT, and Native Metrics

For Java, tools include Java Flight Recorder (JFR), Java Mission Control (JMC), heap dumps, Eclipse Memory Analyzer (MAT), and compatible JDK CLI tools.

### 22.1. Heap dumps and retained graphs

Typical syntax where `jcmd` is supported:

```text
jcmd <pid> GC.heap_dump <secure-output-file.hprof>
```

This is an **illustrative command**, not advice to run casually in production. Option names, behavior, and pauses vary by JDK and process state. Heap dumps can trigger safepoint pauses, heavy I/O, disk exhaustion, and expose sensitive data.

In MAT, inspect:

- Histogram by class.
- Dominator tree.
- Paths to GC roots.
- Leak suspects reports (must be verified manually).
- Retained heap and classloader references.
- Instances retained by threads, static registries, or queues.

### 22.2. JFR and allocation sampling

JFR helps observe allocations, GC, threads, locks, and runtime events per configuration. It is useful when heap grows with workload and you do not yet know **which code path creates those objects**.

Allocation profiling points to creation sites; heap dumps are better suited to asking **why specific instances failed to die**.

### 22.3. Native Memory Tracking

Example inspection when HotSpot has Native Memory Tracking (NMT) enabled appropriately:

```text
jcmd <pid> VM.native_memory summary
```

NMT adds overhead, has a specific tracking scope, and must be configured upfront. It does not prove every allocation made by native libraries or `mmap` is fully tracked.

### 22.4. Comparing Java heap with RSS

If live heap stays roughly flat while RSS climbs, investigate direct buffers, native allocations, thread stacks, code cache, memory-mapped pages, and allocator behavior. If live heap climbs, heap dumps/retained graphs are the more direct diagnostic route.

**Never rely on one heap snapshot to diagnose every process memory region.**

## 23. Comparing Two Heap Snapshots Without Fooling Yourself

Suppose you have two snapshots A and B:

```text
A: warmed-up process, workload #1 completed
B: warmed-up process, equivalent workload #2 completed
```

Compare:

- Which classes/types grew in instance count?
- Which owners grew in retained size?
- Do instances created in A still survive in B?
- Do root paths converge on a specific registry or queue?
- Do metrics for active sessions/jobs match expectations?
- Did native/external memory change correspondingly?

### 23.1. Why instance-count diffs can mislead

Two snapshots can differ due to:

- Timing of GC runs.
- Warm-up/JIT/runtime internals.
- Profiling tools or source maps.
- Legitimate requests still in flight during B.
- Intentional caches filling toward steady state.
- Scheduler/queue bursts.

Compare at **identical workload phases and completion states**, ideally across multiple cycles rather than one arbitrary snapshot pair.

### 23.2. Snapshots themselves affect the process

Taking a snapshot can force GC, materialize metadata, and spike memory usage. Never treat snapshots as zero-interference observation. Examining objects in a debugger/REPL can also keep temporary debug handles alive; verify independently.

### 23.3. Setting reasonable acceptance criteria

Do not demand "`heapUsed` must drop back to 0 after every request." Instead:

```text
After each completed workload cycle:
- pendingRequests = 0
- activeListenersForCycle = 0
- borrowedBuffersOutstanding = 0
- cacheEntries <= configuredMaxEntries
- cachePayloadBytes <= configuredMaxBytes
- no monotonic growth in same-class retained objects over many cycles
```

Ownership counters give **deterministic** results compared to forcing GC at an exact instant. Supplement with heap inspection to catch uninstrumented references.

## 24. Do Not Stop at the Shortest Path to GC Root

A profiler may show the "shortest path to GC root," yet the shortest path **is not the only path**.

```text
GC Root
  ├─ Cache Map → payload
  ├─ Listener list → closure → payload
  └─ Task queue → runnable → payload
```

Deleting the cache entry still leaves two retaining paths. Fixing only the first path fixes half the bug while memory keeps growing.

### 24.1. Analyzing by owner

Ask:

1. Which path belongs to the data's **primary owner**?
2. Which paths are merely **derived indices / secondary caches**?
3. Which paths are **subscriptions or async tasks**?
4. Are there references from **pools/snapshots/debuggers**?
5. When the owner finishes, every place that must run cleanup?
6. Is cleanup atomic/ordered with concurrent workers?

### 24.2. High-retained-size nodes still require dependency review

A node with large retained size in a snapshot may simply be a legitimate shared hub for valid objects. Rather than deleting it blindly, inspect **what data it holds**, why, and whether lifetimes can be shortened without breaking behavior.

### 24.3. Understand tool-specific weak/native edges

Heap graph profilers may label internal/weak edges or ephemeron links. Never assume every drawn arrow is a language-level strong reference, or that every native-memory link is fully represented.

## 25. Allocation Churn, GC Pressure, and Retention Leaks Differ

One service can:

- Allocate 5 GB of temporary objects per minute.
- Keep only 100 MB of live objects.
- Trigger frequent GC and burn CPU, yet have no leak.

Another service can:

- Allocate 50 MB/min.
- Retain an extra 10 MB per minute in a singleton Map.
- OOM after a few hours despite a low allocation rate.

### 25.1. Distinct metrics

| Metric | What it tells you | What it does not prove |
|---|---|---|
| Allocation bytes/s | Rate of new object/buffer creation | A leak |
| Live heap after collections | Trend of reachable objects | Whether ownership is right or wrong |
| RSS | Process resident memory | Bug inside JS/Java heap |
| External/direct bytes | Data outside managed heap | Specific lifetime or GC root |
| GC pause/time | Collection cost | Who retains objects |
| Cache entries/bytes | Data held by cache | Whether it should be held |
| Queue depth | Queued work units | Why it is waiting |
| Handles/listeners | Registered resources | Contents of retained graph |
| Heap dominator retained size | Reachable subgraph dominated by an owner | Immediate OS RAM reclamation |

### 25.2. How to choose investigation direction

- **High allocation rate, stable live set:** inspect allocation hotspots, bounded object reuse, and GC tuning if needed.
- **Live set grows with request count:** inspect retaining paths, registries, tasks, and caches.
- **External grows while heap stays flat:** inspect `ArrayBuffer`/direct/off-heap/pools.
- **Queue grows with arrival rate:** inspect backpressure, consumer throughput, and task lifetimes.
- **RSS stays high after retained set drops:** inspect allocator/fragmentation, heap sizing, and OS accounting.

Never apply an allocation micro-optimization to "fix a leak" when references still keep the data alive.

## 26. Instrumenting Lifetimes: Counting What Should Vanish

A powerful technique is placing metrics at **lifetime open and close points**, instead of repeatedly taking heavy heap snapshots.

### 26.1. Scope counter with an invariant

```typescript
class ActiveScopeCounter {
  private active = 0;

  get count(): number {
    return this.active;
  }

  async run<T>(action: () => Promise<T>): Promise<T> {
    this.active++;

    try {
      return await action();
    } finally {
      this.active--;
    }
  }
}
```

Example:

```typescript
const scopes = new ActiveScopeCounter();

async function handleRequest(
  payload: Uint8Array
): Promise<number> {
  return scopes.run(async () => {
    return extractOwnedMetadata(payload).length;
  });
}
```

Once all requests complete, `scopes.count === 0` is a deterministic invariant. Yet it only tracks `run` scopes; it **does not prove all listeners/Maps/snapshots were cleaned up**. Verify those directly in each registry/pool or via retaining graphs.

### 26.2. Borrowed resource counters

A buffer pool can track:

```text
borrowed = 0 at start
borrowed += 1 on acquire
borrowed -= 1 on release
assert borrowed = 0 after completion phase
```

If a caller releases twice, the counter can go negative — enforce protocol checks instead of decrementing blindly. Unique lease IDs/generation tokens and an `ACQUIRED→RELEASED` state machine prevent double release and use-after-release.

### 26.3. Minimizing telemetry overhead

Do not emit a huge log entry for every allocation just to track leaks; logging itself creates memory pressure. Use counters, bounded-cardinality histograms, sampling, and phase-scoped process metrics.

**Never attach arbitrary `requestId`/PII as time-series metric labels**, as unbounded cardinality explodes memory and leaks sensitive info.

## 27. Deterministic Tests for Bounded Caches and Owned Views

A good unit test verifies:

- The cache retains no aliases to caller buffers.
- Cached data cannot be mutated through `get` outputs.
- Used bytes never exceed budget.
- Eviction drops logical references.
- `clear` resets counters to 0.

### 27.1. TypeScript test

```typescript
import { strict as assert } from "node:assert";

function testByteBudgetCache(): void {
  const input = new Uint8Array(16 * 1024 * 1024);
  input[128] = 7;

  const borrowed = input.subarray(128, 256);
  const cache = new ByteBudgetCache(256);

  assert.equal(cache.set("A", borrowed), true);
  assert.equal(cache.size, 1);
  assert.equal(cache.usedBytes, 128);

  const saved = cache.get("A");
  assert.ok(saved);
  assert.equal(saved.byteLength, 128);

  // Returned copy has a backing store sized to exactly 128 bytes.
  assert.equal(saved.buffer.byteLength, 128);
  assert.notEqual(saved.buffer, input.buffer);

  input[128] = 99;
  assert.equal(cache.get("A")?.[0], 7);

  // Mutating returned copy must not alter cached contents.
  saved[0] = 42;
  assert.equal(cache.get("A")?.[0], 7);

  assert.equal(
    cache.set("B", new Uint8Array(200)),
    true
  );

  // A (128 B) is evicted to keep total <= 256.
  assert.equal(cache.size, 1);
  assert.equal(cache.get("A"), undefined);
  assert.equal(cache.usedBytes, 200);

  assert.equal(
    cache.set("TooLarge", new Uint8Array(1024)),
    false
  );
  assert.equal(cache.usedBytes, 200);

  cache.clear();
  assert.equal(cache.size, 0);
  assert.equal(cache.usedBytes, 0);
}

testByteBudgetCache();
```

This test **needs no GC** and directly verifies the invariants the cache is designed to uphold.

### 27.2. Do not overclaim from the test above

- `cache.clear()` proves only that the cache dropped references to entries.
- Local variables `input`, `borrowed`, and `saved` in the test still hold their buffers until scope ends / the runtime determines they are dead.
- `saved.buffer.byteLength === 128` proves the returned copy has a small backing buffer in this example, not that OS RSS instantly drops by 16 MiB.
- The demo class has no TTL or entry-count cap; add tests for those if production needs them.

### 27.3. Post-fix regression testing

An integration scenario can:

1. Generate 10,000 simulated requests with 16 MiB payloads **without retaining 10,000 buffers simultaneously**; bound concurrency.
2. Extract 128-byte metadata per request.
3. Cache only metadata under byte/TTL limits afterward.
4. Assert `cache.usedBytes` and `cache.size` stay within policy.
5. Track memory baselines across multiple cycles.
6. If growth persists, inspect retaining paths of buffers after request scopes end.

Avoid writing tests that intentionally OOM just to prove memory can grow. Pick payload sizes and iteration counts suited to CI.

## 28. Testing Listener and Timer Cleanup

### 28.1. Listener count is a good assertion

```typescript
import { EventEmitter } from "node:events";
import { strict as assert } from "node:assert";

function testListenerCleanup(): void {
  const bus = new EventEmitter();

  const stop = attachExpensiveListener(
    bus,
    new Uint8Array(4 * 1024 * 1024)
  );

  assert.equal(bus.listenerCount("tick"), 1);

  stop();

  assert.equal(bus.listenerCount("tick"), 0);
}

testListenerCleanup();
```

This proves the handler is removed from this event's listener list. Add checks for other retaining paths if the same request context is also placed into caches or tasks.

### 28.2. Cleanup on failure

```typescript
async function withAttachedListener<T>(
  bus: EventEmitter,
  payload: Uint8Array,
  action: () => Promise<T>
): Promise<T> {
  const dispose = attachExpensiveListener(bus, payload);

  try {
    return await action();
  } finally {
    dispose();
  }
}
```

`finally` guarantees cleanup if `action()` throws or rejects. Yet if callers **fail to await the returned Promise** or the process is killed, higher-level lifecycle/cancellation handling is still needed. A callback might invoke `dispose` twice; Node's `off` simply finds no listener on the second call, whereas **other resource pools may forbid double release**, so obey the pool's contract.

### 28.3. Canceling requests with `AbortController`

```typescript
async function fetchWithTimeout(
  url: string,
  timeoutMs: number
): Promise<Response> {
  if (
    !Number.isFinite(timeoutMs) ||
    timeoutMs <= 0
  ) {
    throw new RangeError("timeoutMs");
  }

  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(),
    timeoutMs
  );

  try {
    return await fetch(url, {
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}
```

This illustrates aborting `fetch` while awaiting response headers per the Fetch API. **Manage the response body and consumer lifetime separately**: `fetch` can resolve a `Response` before its body is consumed, and `finally` here clears the timer as soon as headers arrive. If the deadline must cover full body streaming, keep the signal/abort active until the body finishes or cancels.

**A `Promise.race` timeout that does not actually abort I/O** merely stops waiting at the caller while background tasks and captured data stay alive.

## 29. Testing GC with `WeakRef`: Useful Yet Non-Deterministic

`WeakRef` can observe whether an object **can** be reclaimed under suitable conditions, but pass/fail assertions must not depend on a single GC run.

Example:

```typescript
let sample: object | null = { value: "metadata" };
const ref = new WeakRef(sample);

sample = null;

// Invalid to assert immediately that ref.deref() === undefined.
// GC has no guaranteed schedule allowing this check.
```

### 29.1. Why a "wait 100 ms for GC" test is flaky

- The engine may have no need to run GC yet.
- The object may remain pinned through the current turn/job.
- Optimizers/runtimes keep internal roots/handles.
- WeakRefs follow turn/job-level liveness rules.
- `global.gc` exists only when explicitly enabled and calling it does not guarantee native memory or RSS returns.

Instead of:

```typescript
// DO NOT treat this as a correctness test:
await sleep(100);
assert.equal(ref.deref(), undefined);
```

assert **deterministic** invariants such as `Map.size === 0`, `listenerCount === 0`, and `borrowed === 0`. Use `WeakRef`/heap snapshots in **diagnostic integration tests tolerant of non-determinism** when needed, never gating every CI run on GC timing.

## 30. Native/Off-Heap, Direct Buffers, and RSS

Not every memory leak shows up in `heapUsed`.

### 30.1. Memory breakdown of a process

```text
Process RSS
├── Managed heap (JS objects / Java objects)
├── External / direct / native buffers
├── Thread stacks
├── JIT code / runtime metadata / class metadata
├── Memory-mapped / file-backed resident pages
└── Other native allocator / runtime regions
```

This is a conceptual diagram; OS/container accounting and shared pages across processes have platform-specific details.

### 30.2. Retaining paths through small wrappers

JS example:

```text
Module Map
  → Uint8Array (small wrapper)
  → large ArrayBuffer backing store
```

Java example:

```text
Thread/registry
  → DirectByteBuffer wrapper
  → native allocation
```

A snapshot showing small shallow heap size on the wrapper does not prove retained native bytes are small.

### 30.3. When no root path appears in a heap dump

If memory resides in a native library outside managed-heap visibility or unrepresented by heap tools, use:

- Runtime-specific native memory metrics.
- OS process/container RSS/cgroup accounting.
- Approved native allocators/profilers.
- Direct buffer pool metrics where applicable.
- Resource counters and explicit close/release instrumentation.
- Logs/traces around the corresponding allocation boundaries.

Calling `close` on a file/stream releases descriptors/native resources per API, whereas GC is not a deterministic way to close those resources.

### 30.4. Do not confuse leaks with fragmentation

RSS can stay elevated after objects are freed because the allocator retains pages, has fragmentation, or keeps arenas for reuse. When live allocations and resource counters plateau or drop, evaluate allocator behavior before labeling it a leak.

## 31. Async, Concurrency, and Snapshot Lifetimes

When handling concurrent requests or ECS systems, data may be **validly pinned by a reader** while a writer wants to free it.

### 31.1. A snapshot has an owner and reader count

```text
Mutable state version N
    |
  snapshot() -> immutable version N
    |
    +-- reader A not yet finished
    +-- reader B not yet finished
    |
    v
Writer advances to version N+1
    |
    v
Version N must live until A and B release
```

If snapshot version N is freed the moment the writer commits N+1, readers in native/shared-memory models can read invalid/dangling data. If version N is **never freed**, heap grows with version count.

Use a lease/reference-counting/epoch-reclamation lifecycle or garbage collection **with bounded snapshot count**.

### 31.2. Cancellation must also release snapshots

A reader that times out or cancels mid-way must still release its lease in `finally` or equivalent teardown. Never let failed tasks leave snapshots pinned forever.

### 31.3. Avoid "fixing a leak" by freeing shared state with active readers

A fix that stops retention yet violates concurrency causes use-after-release or corrupted outputs. Every cleanup must check:

- Who currently holds valid references?
- Is there a barrier/wait for readers?
- Is there a generation/version preventing stale handle reuse?
- Is an atomic transition needed between live/retired/free?
- Which snapshot are outputs published against?

**Leak diagnosis and concurrency correctness must be verified together**, especially with custom off-heap pools and ECS.

## 32. Two Indices Retaining the Same Object: Cleaning One Is Not Enough

A service often maintains:

```text
byId:      Map<id, Session>
byTenant:  Map<tenant, Set<Session>>
pending:   Set<Session>
```

If ending a session only runs `byId.delete(id)`, `byTenant` and `pending` can still keep the object alive.

### 32.1. Ownership and derived indices

Designate an **authoritative owner**:

- `byId` is the authoritative source.
- `byTenant` is strictly a derived index updated synchronously alongside it.
- `pending` tracks sessions with unfinished tasks and must clear on completion/cancellation.
- Each session knows its ID/tenant for O(1) key removal.

### 32.2. Removing all paths within one lifecycle

```typescript
type Session = Readonly<{
  id: string;
  tenantId: string;
  payload: Uint8Array;
}>;

class SessionRegistry {
  private readonly byId = new Map<string, Session>();
  private readonly byTenant =
    new Map<string, Set<Session>>();

  add(s: Session): void {
    if (this.byId.has(s.id)) {
      throw new Error("Duplicate session ID");
    }

    this.byId.set(s.id, s);

    let group = this.byTenant.get(s.tenantId);
    if (group === undefined) {
      group = new Set<Session>();
      this.byTenant.set(s.tenantId, group);
    }
    group.add(s);
  }

  delete(id: string): boolean {
    const s = this.byId.get(id);
    if (s === undefined) return false;

    this.byId.delete(id);

    const group = this.byTenant.get(s.tenantId);
    if (group !== undefined) {
      group.delete(s);

      if (group.size === 0) {
        this.byTenant.delete(s.tenantId);
      }
    }

    return true;
  }

  get size(): number {
    return this.byId.size;
  }

  get tenantGroups(): number {
    return this.byTenant.size;
  }
}
```

In typical single-threaded JavaScript access, these synchronous methods have no `await` between updating the two indices. If workers/processes share state through a backend, proper transactional/locking semantics are required.

**Limitations:** this class does not handle pending async tasks, TTL, session updates/tenant transfers, or ownership of `payload`; complete cleanup requires additional tracking or a lifecycle coordinator.

### 32.3. Concrete test

```typescript
import { strict as assert } from "node:assert";

const registry = new SessionRegistry();

registry.add({
  id: "S1",
  tenantId: "T1",
  payload: new Uint8Array(100),
});

registry.add({
  id: "S2",
  tenantId: "T1",
  payload: new Uint8Array(200),
});

assert.equal(registry.size, 2);
assert.equal(registry.tenantGroups, 1);

assert.equal(registry.delete("S1"), true);
assert.equal(registry.delete("S2"), true);
assert.equal(registry.size, 0);
assert.equal(registry.tenantGroups, 0);
```

This guarantees cleanup through **explicit state and reference removal**; memory profilers can then confirm no external root paths still hold those sessions.

## 33. Four Diagnostic Scenarios by Retaining Path

### 33.1. Case A: RSS climbs with image size

**Symptom:** each request caches only 128 bytes of metadata, yet `arrayBuffers`/RSS grows proportionally to full image payloads.

**Suspect path:**

```text
Global metadata cache
  → Uint8Array.subarray(128,256)
  → ArrayBuffer 16 MiB
```

**Diagnosis:** inspect backing buffers; compare input `byteLength` vs. view `byteLength` vs. `buffer.byteLength`; trace roots in a snapshot.

**Fix:** copy metadata into a small owned buffer, enforce budgets and eviction; assert `saved.buffer.byteLength === 128`.

**Avoid overclaiming:** RSS may stay elevated if the allocator keeps pages, even after stale references vanish.

### 33.2. Case B: Java worker pool OOMs after long uptime

**Symptom:** after millions of requests, Java live heap climbs with many `byte[]` or contexts from old requests.

**Suspect path:**

```text
Live worker thread
  → ThreadLocal map / worker state
  → last request context
  → payload graph
```

**Diagnosis:** MAT paths to GC roots; inspect `ThreadLocal.set/remove` timing; test requests that throw exceptions.

**Fix:** `try/finally { remove(); }` scoped properly; if thread-local buffers are intentionally reused, cap size and scrub sensitive data.

### 33.3. Case C: ECS memory grows across spawn/despawn cycles

**Symptom:** active entity count fluctuates around a steady level, yet chunk or buffer counts climb each frame.

**Suspect path:**

```text
World
  → retiredChunkHistory
  → old chunks / component arrays
```

Or:

```text
Diagnostic event log
  → per-frame snapshot
  → chunk references
```

**Diagnosis:** track `activeEntities`, `allocatedChunks`, `retiredChunks`, `borrowedViews`, and snapshot generations; inspect chunk occupancy and root paths.

**Fix:** bound snapshot history, release after reader barriers, update ID mappings, and clear reference-bearing component slots.

### 33.4. Case D: Heap looks flat yet container OOMs

**Symptom:** `heapUsed` is stable while RSS/external/native grows.

**Suspect path:** direct/off-heap buffers, pool slabs, native library allocations, memory mappings, or allocator fragmentation.

**Diagnosis:** process/container metrics, external/direct/native tracking, borrowed-vs-returned counters. Do not rely only on Java/JS heap histograms.

**Fix:** explicit API release/close, bounded pools, fewer outstanding buffers, cleanup on cancellation/failure, and native leak checks if needed.

## 34. Memory Budget and Retention Time Model

A simple model for retained data under steady workload:

\[
L \approx \lambda \cdot \tau \cdot s,
\]

where:

- \(L\): amount of data retained simultaneously.
- \(\lambda\): record creation rate (records/s).
- \(\tau\): average lifetime in seconds.
- \(s\): average bytes retained per record.

Suppose 500 requests/s, 128 bytes of metadata each, cached for 60 seconds:

\[
L \approx 500\times60\times128
  =3{,}840{,}000\text{ bytes}
  \approx3.84\text{ MB (decimal)}.
\]

That is **modeled payload bytes**, excluding keys, Map metadata, indices, bursts, GC, and other allocations. If instead of copying 128 bytes each entry pins a **16 MiB backing buffer**:

\[
500\times60\times16\,777\,216
\]

bytes exceeds 500 GB of retained payloads if every request creates an independent backing buffer with no eviction — an impossible budget for most services.

### 34.1. When does this formula fail?

- Bursty arrivals and highly skewed request concurrency.
- Lifetime correlated with record size.
- Shared backing buffers (never double-count).
- Entries retained by multiple indices until all drop references.
- Budget-driven cache eviction rather than pure TTL.
- Pooling/high-water memory or data compression.
- Metadata/index/object overhead dominating payload size.

Use the formula to **spot order-of-magnitude absurdities and set initial budgets**, then measure actual live retained size and overhead.

### 34.2. Live item count via Little's Law

In steady state, average live work units approximate:

\[
N \approx \lambda \tau.
\]

When data is retained across async tasks, reducing latency / raising consumer throughput or applying backpressure lowers \(N\). This formula does not hold when queues grow unboundedly; under overload, lifetime climbs alongside queue backlog.

## 35. Common Misconceptions

**"With GC, leaks are impossible."** False. GC must keep any object reachable through strong references.

**"One `heapUsed` increase means a leak."** No. It can be warm-up, cache fill, or legitimate processing.

**"RSS didn't drop after `delete`, so `delete` did nothing."** No. GC/allocators may retain freed memory for reuse.

**"Allocation profiles tell you which objects are retained."** Not enough. Allocation shows where objects were created; retaining paths show why they survive.

**"Small shallow size means harmless."** No. A small view or cache entry can pin a huge backing store.

**"Retained size equals the sum of all reachable objects."** No. Account for dominators and alternate root paths.

**"Removing any edge to an object lets GC collect it."** No if other strong-reference paths remain.

**"The shortest path to a GC root is the only cause."** No. Listeners, queues, and caches can retain the object simultaneously.

**"`subarray` copies bytes because its length is smaller."** No. It creates a view sharing the backing buffer.

**"Measuring cache memory via `view.byteLength` is always accurate."** Not if views pin large slabs or backing stores.

**"`Uint8Array.slice` and Node `Buffer.slice` always share identical copy semantics."** Never assume so; check exact API/version semantics and copy explicitly when needed.

**"Switching all Maps to WeakMap fixes every leak."** No. WeakMap requires suitable key types, lacks TTL/budgets, and leaves other reference paths intact.

**"Use `FinalizationRegistry` to close resources on time."** No. Finalization timing has no guarantees.

**"A pending Promise always leaks."** No; prove a retaining path from roots/runtime.

**"`clearInterval` cancels all running I/O."** No. Already-started async tasks retain their own lifecycles.

**"Java `ThreadLocal` clears itself after every request."** Not on long-lived worker threads without `remove`/reset.

**"Classloader leaks are caused by the classloader itself."** Trace the root — threads, static registries, or listeners — holding the classloader.

**"A Java heap dump explains all native memory."** No. Direct buffers and native allocations live outside the heap.

**"Typed arrays/SoA contain no objects so they cannot leak memory."** Views still retain backing buffers, and chunk registries still retain allocations.

**"ECS despawn frees all entity memory immediately."** Not if snapshots, secondary indices, listeners, or retired chunks still retain data.

**"An object pool keeping every buffer forever always helps performance."** Not if high-water marks blow budgets or retain sensitive data.

**"Running tests with `global.gc` makes results deterministic."** No. GC scheduling and RSS are not application contracts.

**"A single snapshot proves a leak."** No. You need lifecycle context, workload matching, and multi-milestone trends.

**"Seeing many objects means delete all of them."** No. Some data is legitimately retained for business logic, caches, or active readers.

**"Raising the heap limit fixes a leak."** No. It usually only postpones OOM.

**"Memory leaks are only a performance issue."** No. They can also extend PII/secret lifetimes, raise operational costs, and cause correctness bugs with stale data.

## 36. Reference-Path Investigation Checklist

| Group | Questions |
|---|---|
| **Symptom** | Are OOM, GC pressure, RSS, external memory, or latency increasing? |
| **Reproducibility** | Are workload, seed, concurrency, and cycle counts fixed? |
| **Measurement phase** | Have requests/workers/snapshots reached identical completion states? |
| **Memory region** | Managed heap, backing buffers, native, direct, or mapped? |
| **Trend** | Is live set/baseline climbing, or is it allocation/cache warm-up? |
| **Allocation** | Which code paths create the objects? |
| **Retention** | Where is `Root → ... → object` along retaining edges? |
| **Multiple paths** | Do registries, listeners, queues, or snapshots also hold the object? |
| **Shallow/retained** | Which small nodes dominate large backing data? |
| **Ownership** | Is the data's owner clear? |
| **Lifetime** | Until which event, time, or phase must the data survive? |
| **Cleanup** | Are `finally`/dispose/delete/close/cancel/evict in place? |
| **Cache** | Byte budget, entry limit, TTL, PII retention? |
| **Buffers** | View vs. copy, slabs, pools, borrowed/returned tracking? |
| **ECS/SoA** | Entity ID/generation, retired chunks, column refs, barriers? |
| **Java** | `ThreadLocal`, static registries, classloaders, executor queues? |
| **Async** | Timers, pending tasks, aborts, late results, backpressure? |
| **Observability** | Counts, queue depth, GC, heap/external/RSS by phase? |
| **Profiler safety** | Does a heap dump expose PII? Is production impact authorized? |
| **Regression** | Are cleanup invariants asserted without relying on GC timing? |
| **Performance** | Does bounded cleanup preserve throughput and SLOs? |

## 37. Practice Exercises

### Exercise 1: Reading a reference graph

Given:

```text
Root → Map → Context → Buffer
Root → Emitter → Handler → Context
```

**Task:** If you only call `Map.delete(id)`, will `Buffer` definitely be reclaimed? Why or why not?

**Hint:** Not yet; a path remains via `Emitter → Handler`.

### Exercise 2: Shallow vs. retained size

A view has small shallow size yet retains a 16 MiB backing `ArrayBuffer`.

**Task:** Distinguish the view's shallow size from retained backing memory. When does the view truly dominate the buffer?

**Hint:** Only if every retaining path to the buffer passes through that view in the measured heap graph; if another alias exists, it does not.

### Exercise 3: `subarray` and `slice`

Create a 16 MiB `Uint8Array` and extract 128 bytes of metadata with both methods.

**Task:** Mutate the source array, check which result changes, and inspect `buffer.byteLength` on both results.

**Hint:** `subarray` shares the backing store; `Uint8Array.slice` copies.

### Exercise 4: Cache budget

A 256-byte LRU cache holds entry A=128, then inserts B=200.

**Task:** Which entry is evicted? What is the final byte counter? Write a unit test.

**Hint:** A is evicted; 200 bytes of cached payload per the code.

### Exercise 5: Multiple aliases

A session resides in `byId`, `byTenant`, and a `pending` set.

**Task:** Design a `dispose` function clearing all strong-reference paths. If a pending task is still running, what extra condition is needed?

**Hint:** Cancel/await/release the task by owner and generation/version.

### Exercise 6: Java `ThreadLocal`

A thread pool keeps 16 threads, each able to hold the largest payload seen so far.

**Task:** Explain the leak risk when forgetting `remove`, how to test throwing requests, and the tradeoff of reusable thread-local buffers.

**Hint:** `try/finally`; reuse can create a high-water memory floor.

### Exercise 7: Listener leak

A singleton emitter adds a listener per request, yet the event never fires.

**Task:** Why is `once` insufficient? Write a test checking `listenerCount` after teardown.

**Hint:** Must explicitly `off`/remove or cancel by lifetime.

### Exercise 8: Timers and async I/O

An interval polls an API every 1 second; the API typically takes 5 seconds.

**Task:** Which tasks can pile up? Why is `clearInterval` alone insufficient?

**Hint:** Need an in-flight cap, abort/cancellation, and late-response handling.

### Exercise 9: `heapUsed` vs. RSS

After 100,000 requests, `heapUsed` is nearly flat while `rss` and `arrayBuffers` climb.

**Task:** Propose three investigation directions and explain why a JS object heap snapshot alone may not suffice.

**Hint:** Backing buffers, native allocations, slabs/pools, and alias retention.

### Exercise 10: Object pools

A pool grows to 1,000 chunks during a burst, then steady workload needs only 100.

**Task:** Define max pooled bytes and a trim policy; name two risks of trimming immediately while readers are active.

**Hint:** Wait for leases/barriers; avoid use-after-release and corrupted snapshots.

### Exercise 11: ECS snapshots

A world keeps 1,000 active entities, yet after 10,000 spawn/despawn cycles memory grows linearly.

**Task:** Design metrics and retaining-path hypotheses for `retiredChunks`, snapshot history, and component refs.

**Hint:** Track active entities, allocated/retired chunks, borrowed views, and generations.

### Exercise 12: Dominator with two paths

`Root → A → X` and `Root → B → X`.

**Task:** Does A dominate X? If A is deleted, will X definitely be collected?

**Hint:** No; B still holds a path to X.

### Exercise 13: Allocation vs. retention

Service A creates 1 million objects/s with a stable live set across GCs; Service B creates 10,000 objects/s while its live set grows 100 MB/hour.

**Task:** Pick profiler/metric types to distinguish GC churn from a leak.

**Hint:** Allocation sampling vs. heap-snapshot retaining paths + post-GC baselines.

### Exercise 14: Flaky `WeakRef` test

A unit test asserts `ref.deref() === undefined` after `setTimeout(..., 100)`.

**Task:** Explain why the test is unreliable and which cleanup invariants should replace it.

**Hint:** GC is not a timer with a deadline; assert Map/queue/listener/resource counts.

### Exercise 15: Memory budget by workload

500 requests/s, cache TTL 60 s, 128 bytes per entry — vs. each entry retaining a 16 MiB backing buffer.

**Task:** Compute modeled retained payload and state the key assumptions.

**Hint:** 3.84 MB for small owned copies; 16 MiB backing stores explode footprint enormously if buffers are independent.

### Exercise 16: Heap dump privacy

A team wants a production heap dump to debug memory, yet the process holds tokens and PII.

**Task:** Design a safer workflow: staging reproduction, permissions, encryption, retention, and redaction.

**Hint:** Heap dumps contain sensitive data; never upload them to public tools.

### Exercise 17: Diagnosing classloader leaks

After each Java plugin reload, loaded classes/metadata grow.

**Task:** Name three retaining paths that can hold an old classloader and how to check them.

**Hint:** Threads, listener/static registries, and context classloaders.

### Exercise 18: End-to-end regression test

A fix changes a cache from unbounded to bounded and copies 128-byte metadata.

**Task:** Design a 10-cycle workload test checking metadata correctness, `usedBytes`, listener/queue counts, allocations/GC, and live retained trend.

**Hint:** Deterministic tests for ownership, profilers for retained memory, and benchmarks for copy overhead.

### Exercise 19: Pending queues

A producer emits 10,000 jobs/s; workers finish 8,000 jobs/s for 30 seconds.

**Task:** Calculate the ideal backlog without drops/retries, and explain why queue capacity/backpressure is a data-lifecycle policy.

**Hint:** Backlog is roughly \((10\,000-8\,000)\times30=60\,000\) jobs; if each job retains data, compute corresponding memory cost.

### Exercise 20: Finding multiple root paths

A profiler shows `OrderSnapshot` retained by both a cache Map and an async response task. The task finished, yet its Promise callback chain still sits in a queue.

**Task:** List steps to diagnose all root paths, prove task completion/cleanup, and distinguish a leak from scheduler delay.

**Hint:** Align workload milestones, pending queue metrics, lifecycle contracts, and repeat across multiple cycles.

## 38. Key Takeaways

**Tracking retained data means tracking the gap between "GC still sees a reference" and "the application still needs the data."** Code can be completely type-safe with zero invalid memory accesses and still leak gigabytes because a Map, listener, `ThreadLocal`, async queue, or snapshot history outlives its business scope.

Essential principles:

- **Walk from roots to data:** heap graphs and retaining paths explain why objects stay alive.
- **Do not confuse shallow with retained size:** tiny wrappers can pin huge backing stores; dominators identify what frees up when specific references are cut.
- **Find all strong-reference paths:** caches, listeners, tasks, indices, and snapshots can pin the same graph simultaneously.
- **Measure the right memory region:** managed heap, external/direct/native, RSS, GC, and allocator accounting measure different things.
- **Prove lifetimes with deterministic invariants:** listener counts, Map sizes, queue depths, leases, and cache budgets — never relying on when GC happens to run.
- **Enforce clear ownership:** copy at boundaries when independence is needed, bound TTL/bytes/entries, and enforce explicit cleanup and cancellation.
- **Watch shared views:** `subarray`/slab views and retained chunk buffers make footprint diverge from view length.
- **Respect concurrency:** cleaning too early risks use-after-release; cleaning too late pins entire snapshots.
- **Protect security while profiling:** heap dumps carry sensitive data, and taking them can pause the process and spike RAM.
- **Test with representative workloads:** request counts, payload sizes, ECS churn, hot keys, and async backlogs determine whether leaks surface.

In **DATA_ORIENTED_PROGRAMMING**, minimizing mutable state and separating processing from data models does more than improve testability and locality. It lets you **bind every piece of data to an explicit owner, lifetime, handoff contract, and release condition**. Once those boundaries are designed and observable, memory growth becomes diagnosable through evidence: **which data is retained, along which reference path, past which lifetime, where to fix it, and which test confirms it**.
