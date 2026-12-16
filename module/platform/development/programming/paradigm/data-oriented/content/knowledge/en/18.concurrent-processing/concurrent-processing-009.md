# Immutable Snapshots and Safe Cross-Thread Publication

In a multi-threaded application, two seemingly simple operations—one thread updating data while another reads it—can produce elusive bugs if both access mutable state without synchronization. Readers may observe fields from **different versions**, encounter half-constructed containers, or, in C++, trigger a **data race** resulting in undefined behavior.

An effective technique is creating an **immutable snapshot**: the writer builds a new version of the data in private memory, enforces all invariants, and then performs **safe publication** so readers observe a complete version. Reader threads hold onto the snapshot they received without fighting over mutations. When a subsequent update happens, a new snapshot is published; older snapshots remain valid for readers still finishing their work.

In **Data Oriented Programming (DOP)**, this strategy aligns with **separating data transformations from shared state updates**. A pure transform can take the current state plus a command and return the next state; the coordination layer handles synchronization, persistence, and lifetime management. In return, snapshots introduce copying, memory, and publication costs that must be evaluated against read/write patterns—especially in ECS, batch processing, SoA/AoSoA, and high-performance SIMD paths.

> **Core point:** *Immutability* means data is never modified after publication. *Safe publication* is the synchronization relationship ensuring reader threads see fully constructed data. **You need both**: immutable data passed via an unsynchronized pointer can still break; a pointer passed atomically to an object still being mutated concurrently can also break.

## 1. The Problem: One Logical State with Multiple Related Fields

Consider a service storing learning-progress state. Alongside a list of records, it tracks completed lesson counts and a version number:

```text
State S0:
    version        = 4
    records        = [lesson A completed, lesson B in progress]
    completedCount = 1

Update operation:
    Add lesson C completed.

Desired State S1:
    version        = 5
    records        = [A completed, B in progress, C completed]
    completedCount = 2
```

Suppose the writer thread sequentially (1) appends to `records`, (2) increments `completedCount`, and (3) increments `version`. If a reader accesses those fields concurrently without synchronization, it can observe three values from different points in time—for instance, three records yet `completedCount` still equal to `1`, even though each individual value looks plausible.

In C++, the hazard is even worse than an inconsistent report: reading a `std::vector` while another thread calls `push_back()` without synchronization is a **data race**, leaving program behavior undefined. `push_back()` can also reallocate backing memory, invalidating references or pointers to earlier elements.

The **domain requirement** is usually: a single read must observe **one self-consistent version**. Readers do not all need the absolute latest version at the exact same instant, yet no reader may ever observe a half-built version.

## 2. Distinguishing Immutability, Snapshots, and Safe Publication

| Concept | Meaning in this lesson | What it does NOT guarantee by itself |
|---|---|---|
| **Immutable** | Never mutating an object's contents or related nested data after publication. | Does not automatically synchronize two threads. |
| **Snapshot** | A consistent dataset representing a single logical version. | Does not automatically reflect the newest update. |
| **Safe publication** | Making data visible to readers via synchronization guaranteeing ordering/visibility. | Does not stop the author from mutating the object afterward. |
| **Lifetime management** | Keeping data alive as long as readers use it. | Does not resolve conflicts between multiple writers. |
| **Version atomicity** | Readers select one complete snapshot rather than mixing fields across two versions. | Does not turn out-of-process I/O operations into one transaction. |

**Deep immutability** must be understood carefully: a struct with `const` fields holding a pointer to mutable memory is not truly immutable. For example, a `const Snapshot` containing a `std::shared_ptr<MutableTable>` can still observe that child table mutated elsewhere. With snapshots, all data **reachable from the snapshot** must have properly protected ownership and immutability.

Processing flow diagram:

```mermaid
flowchart LR
    S0[Snapshot S0: complete] --> R1[Reader 1 holds S0]
    S0 --> W[Writer builds S1 in private memory]
    W --> V[Validate S1 invariants]
    V --> P[Atomic publish S1]
    P --> R2[Reader 2 holds S1]
    P --> R3[Reader 3 holds S1]
    R1 --> OLD[Continues reading S0 safely]
```

`Reader 1` can finish its work on `S0` while `Reader 2` starts on `S1`. That is **version consistency**, not a bug. Only when an application mandates that every read see a specific external timestamp do you need stronger consistency contracts or version-waiting mechanisms.

## 3. Why a Plain Pointer Variable Is Not Enough

Consider this C++ pseudocode, **intentionally broken** under multi-threading:

```cpp
// Unsafe example: do not deploy.
Snapshot* globalSnapshot = nullptr;

// Writer:
Snapshot* next = new Snapshot();
next->version = 5;
next->buildRecords();
globalSnapshot = next; // Plain unsynchronized pointer write.

// Reader on another thread:
Snapshot* seen = globalSnapshot; // Plain pointer read.
if (seen != nullptr) {
    consume(seen->records);
}
```

Even though `next` is constructed before the assignment in source order, unsynchronized concurrent reads/writes of `globalSnapshot` create a **data race**. Under the C++ memory model, this is undefined behavior; you cannot argue "a pointer is only a few bytes so assignment is safe."

Adding a plain `ready` flag or mutating subfields after assigning the pointer without proper synchronization helps no better. **`volatile` is not a thread synchronization mechanism in C++**; it does not replace `std::atomic`, mutexes, or *happens-before* relationships.

Even when the pointer itself is published atomically, this remains broken:

```cpp
// Broken in principle if readers access the same object concurrently:
auto mutableSnapshot = std::make_shared<Snapshot>();
published.store(mutableSnapshot); // Atomic pointer.
mutableSnapshot->records.push_back(newRecord); // Mutated after publish!
```

Atomics protect only publishing/swapping **the pointer**, not locking all fields of the target object. While readers iterate `records`, `push_back()` races with reads. **Finish building before publishing, and never mutate published versions.**

## 4. Happens-Before and Release/Acquire

In C++, `std::atomic` supports memory ordering rules. For a single-writer-builds-then-publishes pattern, two operations are central:

- **Release:** `store(..., std::memory_order_release)` publishes a value after the author finishes all writes constructing the data.
- **Acquire:** `load(..., std::memory_order_acquire)` loads the pointer for reading; when the load observes the value stored by a matching release store (or valid synchronization sequence under the memory model), writes prior to the release become visible through the synchronization relationship.

We depict this via *happens-before*:

```text
Writer thread                         Reader thread
----------------------------------    ---------------------------------
Build records, version, totals
Validate all invariants
store(pointer_S1, release)   ---->    load(pointer_S1, acquire)
                                        Read records, version, totals

    Writes building S1                    Uses published S1
    happen-before release.                from the acquire load.
```

Synchronization does not arise simply because two instructions execute "close in wall time." **The condition is that the acquire load observes the value from the relevant publication chain**; if the reader loads an older snapshot, it reads that older snapshot safely too. The goal is not forcing every reader to see the newest version instantly, but ensuring none ever see a half-built version.

`std::memory_order_relaxed` works for certain independent counters, yet **cannot carry initialization writes across a release/acquire publication protocol**. Defaulting to `seq_cst` makes reasoning simpler, though it never removes immutability or lifetime requirements. Choose memory orders strictly per the language memory model, not guesses about CPU hardware.

## 5. C++20 Example: Immutable Snapshots and Atomic `shared_ptr`

The example below uses `std::atomic<std::shared_ptr<const ProgressSnapshot>>`, standardized in **C++20**. Each read grabs a `shared_ptr` keeping that snapshot alive until the reader finishes. Writers construct a new version and atomically swap the published pointer.

```cpp
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

struct ProgressRecord {
    std::string learnerId;
    std::string lessonId;
    bool completed;
    std::uint32_t secondsSpent;
};

struct ProgressSnapshot {
    std::uint64_t version = 0;
    std::vector<ProgressRecord> records;
    std::size_t completedCount = 0;
};

class ProgressStore {
    // Readers obtain shared_ptr<const Snapshot> atomically.
    std::atomic<std::shared_ptr<const ProgressSnapshot>> published_;

    // Multiple writers must serialize to avoid lost updates.
    std::mutex writerMutex_;

public:
    ProgressStore()
        : published_(std::make_shared<const ProgressSnapshot>()) {}

    std::shared_ptr<const ProgressSnapshot> read() const {
        return published_.load(std::memory_order_acquire);
    }

    void append(ProgressRecord record) {
        std::lock_guard<std::mutex> lock(writerMutex_);

        // Capture current version and build an isolated next version.
        const auto previous = read();
        if (previous->version ==
            std::numeric_limits<std::uint64_t>::max()) {
            throw std::overflow_error("Snapshot version overflow");
        }

        ProgressSnapshot next = *previous; // Copies vector and records.
        next.version = previous->version + 1;
        if (record.completed) ++next.completedCount;
        next.records.push_back(std::move(record));

        // Retain no mutable alias to the published object.
        std::shared_ptr<const ProgressSnapshot> immutable =
            std::make_shared<const ProgressSnapshot>(std::move(next));

        // Swap pointer only after the whole snapshot is ready.
        published_.store(std::move(immutable),
                         std::memory_order_release);
    }
};

int main() {
    ProgressStore store;
    store.append({"L-01", "A", true, 300});

    // Old snapshot survives independently of subsequent writes.
    const auto before = store.read();

    std::thread reader([&store] {
        for (int i = 0; i < 500; ++i) {
            const auto snap = store.read();
            assert(snap->completedCount <= snap->records.size());
            // Read-only access through pointer to const snapshot.
        }
    });

    std::thread writer([&store] {
        for (int i = 0; i < 20; ++i) {
            store.append({"L-02", std::to_string(i), true, 10});
        }
    });

    writer.join();
    reader.join();

    const auto after = store.read();
    assert(before->version == 1);
    assert(before->records.size() == 1);
    assert(after->version == 21);
    assert(after->records.size() == 21);
    assert(after->completedCount == 21);

    std::cout << "Before: " << before->records.size()
              << ", after: " << after->records.size() << '\n';
}
```

Compile with a C++20 compiler and standard library, e.g., `g++ -std=c++20 -O2 -pthread main.cpp`. `std::atomic<std::shared_ptr<T>>` **is not guaranteed lock-free** on every standard library: implementations may use internal locks to guard pointer swaps and reference counts. Hence "readers do not lock an application mutex" **does not mean** "every read is lock-free at the library level."

### Why Is This Example Safe?

1. `append()` acquires `writerMutex_` to serialize multiple writers. Two writers cannot read the same version and overwrite each other's updates.
2. `next` is local to the writer, invisible to readers. `push_back()` and `completedCount` updates happen before publication.
3. `std::make_shared<const ProgressSnapshot>(std::move(next))` builds an object accessed strictly via `shared_ptr<const ...>`; no mutable reference is retained post-publish.
4. `store(..., release)` publishes the pointer to the finished version. `load(..., acquire)` fetches a properly synchronized `shared_ptr` to read that version.
5. `shared_ptr` manages lifetime: a reader holding `before` keeps reading the old snapshot safely after `published_` advances.

**Implicit assumption:** all data reachable from the snapshot is also immutable. `ProgressRecord` contains only value-owning strings and plain scalars—no raw pointers to mutable external buffers. Adding pointers, views, or shared buffers requires re-verifying deep immutability and lifetimes.

### What the Example Deliberately Leaves Out

This illustrates **safe publication mechanics**, not a production progress store. `append()` skips duplicate `(learnerId, lessonId)` checks, authorization, durable persistence, idempotency, checkpoints, and memory limits. If `append` throws before `store`, the prior published snapshot stays intact here; external state like logs, databases, or message brokers require separate transactions/coordination.

Also, `assert()` is compiled out under `NDEBUG`. Multi-threaded tests and sanitizers help catch bugs, yet **do not formally prove** future modifications cannot introduce data races.

## 6. Why an Atomic Pointer Alone Does Not Fix Concurrent Writes

Suppose writers A and B both read snapshot version 10, and each builds a version 11 with its own update. If both call `store` to swap the pointer, the final published version retains only A's update **or** B's update:

```text
                       Snapshot S10
                       /          \
                  Writer A       Writer B
                  builds S11A    builds S11B
                       \          /
                     store A; store B
                          |
                      Only S11B remains
                         published
```

That is a **lost update**, even though every pointer swap is atomic and every published snapshot is internally consistent. Preventing lost updates requires a writer protocol:

- **Writer mutex:** as in our example, serialize *read current version → compute next state → publish*.
- **Compare-and-swap (CAS):** compare current version/pointer against the one read, publishing only if unchanged; on failure, **re-read and recompute**. Handle contention, return values, and discarded copy overhead.
- **Single writer thread:** multiple producers push commands to a queue; one dedicated writer updates state and publishes snapshots.

With CAS, never apply a stale delta computed from S10 blindly onto S11B. Revalidate domain rules against the fresh version. A `version` key or snapshot ID detects stale state, though version/ABA management must match storage rules; **version numbers do not replace synchronization**.

Using a writer mutex does not block readers from reading old snapshots because readers only load the pointer atomically. This fits **read-mostly** workloads well. If writes happen continuously, full-copy and writer serialization costs grow; evaluate alternatives rather than forcing every event through full snapshots.

## 7. Old Snapshots Stay Valid: Lifetime and Memory Reclamation

Because readers may hold older snapshots for the duration of their work, writers **must not immediately destroy old versions upon publishing a new one**. With `shared_ptr`, each reader holds shared ownership; memory is reclaimed only when zero owning references remain.

```text
Time t0: published -> S10
         reader A  -> S10

Time t1: published -> S11
         reader A  -> S10  (still valid)
         reader B  -> S11

Time t2: reader A drops S10
         S10 can be freed once no other owners remain
```

This prevents **use-after-free** when readers hold older versions. However, it raises peak memory: a slow reader can pin an old version while writers publish many new versions. Reclamation schemes like read-copy-update (**RCU**), epoch-based reclamation, or hazard pointers serve the same goal of keeping objects alive long enough, with stricter contracts around protected read sections and quiescent states; never replace `shared_ptr` with raw pointers unless a proven reclamation protocol is in place.

**An important distinction:** `shared_ptr<const Snapshot>` protects *lifetime* and prevents *mutation through that const handle*, yet does not prevent another alias with mutable access from mutating the same object. Never keep mutable aliases past snapshot publication.

## 8. Copy Costs and Strategies to Reduce Memory Overhead

In the C++20 example, every `append()` runs `ProgressSnapshot next = *previous`, copying the entire `std::vector<ProgressRecord>` and all strings inside. For `n` records, a single update costs **O(n)** time and **O(n)** extra RAM, plus retained old versions.

Appending records 1 through `n` one by one via full copies scales total copied records to **O(n²)**. Thus, this example teaches safe publication and low-write-rate workloads—**it is not an optimization recommendation** for systems ingesting millions of events per second.

| Organization | Advantage | Cost and constraints |
|---|---|---|
| **Full snapshot copy** | Very easy to reason about; readers get an isolated consistent version. | O(n) per update; high peak memory. |
| **Copy-on-write / structural sharing** | Copies only changed nodes while sharing unchanged parts. | Shared nodes must be strictly immutable; more complex updates and ref management. |
| **Batched snapshot swaps** | Coalesce many updates per publish, cutting copy frequency. | Readers lag behind by batch cadence; define staleness SLA. |
| **Double buffering** | One buffer read while the other is prepared. | Never write to a buffer readers still hold; needs phases/snapshots or clear lifetime. |
| **Shared mutex (reader/writer lock)** | Updates in-place without full copies. | Readers and writers contend on locks; long readers block writers. |
| **RCU / epoch-based** | Very lightweight read paths for read-dominant loads. | Complex publication, reclamation, and read/write protocol discipline. |

With **10,000 multi-string records**, copying everything on every event is likely too expensive; for a **config table of a few hundred entries updated hourly**, it can be ideal. Measure snapshot size, update rate, concurrent readers, read latency, and old-version retention times.

### Data Freshness Is Part of the Contract

If a writer publishes only every 100 updates, readers observe state delayed by up to those events or time window. Snapshots stay consistent, yet **consistent does not mean up-to-the-millisecond latest**. Critical APIs may need version/`updatedAt` metadata, waiting for a target version, or a strongly synchronized read path.

## 9. Double Buffering and Per-Tick Snapshots in ECS

In an **Entity Component System (ECS)**, multiple systems read entity `Position` and `Velocity` while a Movement System updates coordinates. If a Render System reads `Position` while workers overwrite the same buffer unsynchronized, it risks reading mixed old/new frames.

A common solution is **double buffering**:

```text
Tick N:
    Buffer A (read-only): Position at tick start
    Buffer B (writer-owned): Position being computed for tick N+1

    Systems read A; workers write disjoint slices of B.
    When all B writes finish, verify consistency.

Sync point:
    Publish B as the new snapshot.

Tick N+1:
    New readers use B.
    Buffer A is reused only after zero readers remain on it.
```

The subtlety lies in that final line: **having two buffers does not make it safe to flip and immediately overwrite the old buffer**. If a Tick N reader is still scanning A when a writer starts using A for Tick N+2, a data race occurs. You need inter-phase barriers, lifetime/reference tracking, triple/multi-buffering when needed, or an equivalent protocol.

In AoSoA block loops, each worker writes dedicated blocks inside Buffer B without colliding on elements. Modifying `std::vector` containers (resizing, reallocation) across workers still requires coordination; disjoint element slicing never permits concurrent structural container changes.

With **SoA** (`x[]`, `y[]`, `vx[]`, `vy[]`), publish **one root snapshot bundling all aligned columns** rather than swapping individual column pointers at separate moments. Swapping `x` before `y` exposes mismatched versions. Before publishing, verify invariants: aligned columns, matching valid lengths, matching entity IDs per row/lane, and validated source inputs.

## 10. Batching, SIMD, and Locality: Snapshots Alone Do Not Optimize Everything

Snapshots can hold **AoS**, **SoA**, or **AoSoA** layouts depending on dominant operations:

- **AoS:** convenient when operations touch many fields of a single entity/record.
- **SoA:** fits kernels scanning specific numeric columns, favoring contiguous access and SIMD under proper conditions.
- **AoSoA:** packs tiled column blocks for cache locality, provided valid lane masks and entity mappings stay intact.
- **Batch processing:** computes many updates against an older version before publishing one new snapshot, lowering publish frequency at the cost of staleness and event-merge rules.

**Immutable snapshots give readers stable inputs**, making read work easy to shard across threads or run parallel analytics. Still, whether the compiler emits SIMD depends on loop independence, aliasing, data types, branching, alignment, and arithmetic rules. A snapshot consisting of a `vector` of structs containing `std::string`s does not magically become SIMD-friendly contiguous data.

Watch for **false sharing**: two threads writing separate variables on the same cache line still cause cache-coherence traffic across cores. Writing into separated blocks, aligning/padding hot slots, or staging across phases can mitigate it at the cost of extra memory—verify on real hardware. Read-only snapshots eliminate write contention among readers, yet do not eliminate cache misses, reference-counting traffic, or allocation costs.

## 11. Separating Pure Transformations from Publication

In DOP, split the pipeline into two layers:

```text
Input command + snapshot S0
          |
          v
Pure transform: decide(S0, command)
          |
          +----> Reject if contract violated
          |
          v
Complete Snapshot S1 (unpublished)
          |
          v
Writer coordination: mutex / CAS / single writer
          |
          v
Atomic publish S1 (release)
          |
          v
Reader loads S1 (acquire) and reads read-only
```

The **transformation** layer is trivial to unit-test with pure value inputs and outputs. The **publication** layer touches shared state, requiring synchronization and lifetime management. This lets the exact same domain function run single-threaded, in simulations, in unit tests, or inside multi-threaded workers without coupling business logic to synchronization primitives.

In high-throughput systems, you do not always materialize a full object copy per operation. You can mutate an exclusively owned buffer or share unchanged subtrees structurally. The conceptual boundary *finish computing, then publish* remains valuable even when optimized code pipelines both steps over chunks with explicit sync.

**Do not confuse in-memory snapshots with database transactions:** publishing an atomic pointer does not make SQL queries, files, or message brokers atomic with that pointer. When storage and events must commit together, use transactions/outbox patterns or infrastructure protocols. Safe publication handles **in-process memory sharing**, not distributed consistency.

## 12. Consistency Guarantees Must Be Stated Explicitly

| Consumer requirement | How snapshots help | What still must be designed |
|---|---|---|
| **Self-consistent single read** | Reader holds one pointer to a complete version. | Keep all nested data immutable too. |
| **Parallel reads** | Many readers hold the same immutable snapshot. | Lifetime/reclamation and atomic load cost. |
| **No lost updates across writers** | Writer mutex or CAS with recompute retry. | Business invariants and idempotency. |
| **Read latest as of a point in time** | Load at a sync point or wait for target version. | Define "latest" relative to external events. |
| **Consistency across multiple sources** | System-level snapshots/transactions required. | One process's atomic pointer does not cover DB + cache + broker. |
| **Stay within memory budget** | Cap publish rate / retained versions. | Slow readers, huge snapshots, reclamation policies. |

One reader may observe version 10 while another sees version 11. That is normal snapshot semantics: each reader gets a **consistent version**, without forcing all readers onto the same instant. Whenever a calculation compares multiple pieces of state, **load the snapshot pointer once and reuse that handle**—never reload the global pointer field-by-field across a calculation.

## 13. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Plain pointer assignment across threads | Data race / undefined behavior in C++. | Use atomics or mutexes per publication protocol. |
| Thinking `volatile` provides memory ordering | Lacks thread synchronization guarantees. | Use `std::atomic`, mutexes, or happens-before primitives. |
| Publishing pointer then mutating object | Readers hit data races / torn construction. | Finish building before publish; keep immutable afterward. |
| `const Snapshot` pointing to mutable child data | Shallow immutability only; child data mutates. | Deep immutability or controlled ownership sharing. |
| Swapping columns/fields via separate atomics | Readers observe mixed-version fields. | Publish one consistent root snapshot. |
| Two writers using uncoordinated atomic stores | Lost updates despite atomic swaps. | Writer mutex, CAS retry, or single-writer queue. |
| Freeing old snapshot right after publish | Active readers hit use-after-free. | `shared_ptr`, epoch/RCU/hazard reclamation. |
| Assuming `shared_ptr` is always lock-free | Internal refcount locks and overhead may exist. | Benchmark on target standard library and workload. |
| Swapping two buffers and overwriting immediately | Older readers may still be reading it. | Barriers and lifetime checks before reuse. |
| Full-copy snapshot on every single event | O(n) per update, huge peak memory. | Batching, COW, structural sharing, or other sync designs. |
| Using in-memory snapshots instead of DB transactions/outbox | External persistence drifts out of sync. | Enforce transactions and events at infrastructure boundaries. |

## 14. Testing and Measuring Snapshot Designs

Multi-threaded snapshots need verification for both **correctness** and **runtime cost**.

### Data and Concurrency Tests

1. **Single-version invariants:** `completedCount` equals the count of `completed` records inside that version; `version` increments per policy.
2. **Old version stays untouched:** hold `S0`, publish `S1`, and assert every value in `S0` remains unchanged.
3. **Multiple writers:** dispatch concurrent independent updates; verify zero lost updates and monotonic version increments.
4. **Long-lived readers:** pin `S0` across many publications and verify it stays readable; release it and verify memory reclaims as expected.
5. **Consistent single-load reads:** load one pointer and assert all fields match the same version across concurrent readers and writers.
6. **Failure paths:** contract violations, allocation failures, CAS conflicts, retries, stale versions, and memory limits.
7. **Deep access:** if snapshots contain nested structures/`shared_ptr`s, verify no writer mutates child data post-publish.

In C++, **ThreadSanitizer (TSan)** or concurrency checkers help expose data races on exercised paths. They cannot prove an entire program race-free across every future edit or schedule; keep synchronization contracts explicit and test specifically for lost updates and version consistency. `assert()` in sample snippets illustrates checks rather than replacing automated test suites.

### Measuring Performance on Realistic Loads

| Metric | Why it matters |
|---|---|
| `load` latency at p50/p95/p99 | Is the read path genuinely lighter than a shared mutex? |
| Snapshot build/copy time | Does cost scale poorly with record count or object depth? |
| Writer throughput | Do mutexes/CAS become a bottleneck under write contention? |
| Peak memory and live snapshot count | Do slow readers pin too many huge versions? |
| Allocation and refcount rate | `shared_ptr`, allocator, COW, and GC overhead in target runtime. |
| Publication lag | Does batched publishing meet freshness SLAs? |
| SoA/AoSoA/SIMD cost | Do read/compute gains exceed conversion and publication costs? |

No strategy wins universally. Config tables **read constantly and updated a few times a day** suit immutable snapshots cleanly; systems **mutating every element thousands of times per second** often need phased buffers, partitioned ownership, or double buffering. Benchmark **end-to-end latency and actual resource usage**, not an isolated atomic load.

## 15. Practice Exercises

A simulation manages **1 million entities**. The Movement System computes new coordinates each tick, the Render System reads coordinates, and the Statistics System computes average speed. Position/velocity live in SoA or AoSoA layouts, while an admin thread occasionally updates a configuration table.

1. Why is Render reading `Position` directly while Movement writes in-place without sync dangerous? Which invariants break even without crashing?
2. Design double buffers A/B per tick. Specify **when** B is published and **when** A can safely be reused; why is pointer swapping alone insufficient if a reader still holds A?
3. Define `Snapshot { version, positions, velocities }`. If `positions` and `velocities` sit behind two separate column pointers, how do you prevent readers from mixing columns from different versions?
4. If two writers both read S10 and create S11A/S11B, why does an atomic store not prevent lost updates? Propose a mutex or CAS with recomputation.
5. For a config table updated hourly, compare `atomic<shared_ptr<const Config>>` against `shared_mutex`. What metrics should you measure to decide?
6. If a reader holds S5 for a long time while writers publish up to S100, how can memory grow? Which lifetime mechanism protects readers while allowing reclamation of intermediate versions?
7. If each tick mutates one small property across one million entities, does copying the whole snapshot every tick make sense? Propose batching, copy-on-write, structural sharing, or partitioned ownership and state consistency trade-offs.

**Key takeaway:** **Immutable snapshots** let multiple threads read a stable version concurrently; **safe publication** guarantees that version is fully built before readers observe it. Release/acquire or equivalent synchronization guards publication boundaries; lifetime management keeps active snapshots valid; mutexes/CAS/single writers prevent lost updates across writers. In DOP, separate pure computation from publication, keep contracts and ownership explicit, and balance copy overhead, locality, batching, and SIMD through real measurements.
