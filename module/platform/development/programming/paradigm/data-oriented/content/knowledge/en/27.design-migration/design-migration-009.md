# Evaluating the Cost of Synchronizing Two Representations and Avoiding Unnecessary Duplication

An engineering team has a system storing entities as an **Array of Structures (AoS)**: each entity holds position, velocity, status, and metadata. The team wants to add a **Structure of Arrays (SoA)** so physics loops read contiguous columns and gain opportunities for cache locality and SIMD. After building SoA, the kernel microbenchmark runs faster. Yet the full application slows down: every entity mutation must update **both copies**, the system retains two datasets in RAM, and bugs appear only when deleting entities, reordering rows, or processing asynchronous updates.

This cannot be solved with "SoA is faster than AoS." You must answer: **Do we truly need to keep two representations alive simultaneously? If so, is one the source of truth or can both accept writes? How much update cost, memory, synchronization, recovery, testing, and latency are we trading for read speed?**

This lesson belongs to the **Design Migration** chapter of **DATA_ORIENTED_PROGRAMMING**. Data-oriented thinking does not require every system to use SoA or ECS; it requires **explicit contracts, separating processing from representation, and bounding mutation**. We will examine safe transitions across domain models, memory layouts, read caches, materialized views, and storage formats while weighing locality, batching, and SIMD against **the cost of maintaining multiple copies**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authoritative source data (source of truth)** from **projections, caches, indexes, snapshots, materialized views**, and truly independent copies.
2. Specify **synchronization invariants** between two representations: IDs, versions, record counts, numeric units, and key relations.
3. Estimate **memory amplification, write amplification, conversion cost, invalidation, consistency, and peak memory**.
4. Choose among **convert-on-demand**, **read-through/lazy cache**, **eager dual update**, **batched delta sync**, **immutable snapshot**, and **a single canonical representation**.
5. Design ownership to prevent **two writable sources of truth**, lost updates, stale views, and swap-remove deletion bugs.
6. Write a TypeScript example converting ID-keyed state into a versioned SoA snapshot and validating outputs after inserts, updates, and deletes.
7. Understand the limits of **version counters, copy-on-write, invalidation, and atomic snapshot publication**.
8. Distinguish synchronizing **two data representations** from synchronizing **threads/transactions**; explain when both are needed.
9. Plan incremental production migrations using **shadow reads, reconciliation, backfills, cutovers, rollbacks**, and drift observability.
10. Decide based on **read/write ratios, reuse counts, structural-change frequency, locality, and end-to-end metrics**.

## 2. What Does "Two Representations" Mean?

A **representation** is how identical business information is structured at a boundary. For example, entity positions and velocities can exist as:

~~~text
AoS (each row is an object):
[
  { id: 7, x: 1.5, vx: 0.2, active: true  },
  { id: 9, x: 3.0, vx: 0.0, active: false }
]

SoA (parallel columns):
id[]     = [7, 9]
x[]      = [1.5, 3.0]
vx[]     = [0.2, 0.0]
active[] = [1, 0]
~~~

Both express **the exact same per-ID state**. Yet holding `x` inside an object and `x[]` inside an array creates an obligation: **which one is authoritative after a mutation?**

### Common Scenarios

| Two Forms of Data | Typical Relationship | Risk When Held Simultaneously |
| --- | --- | --- |
| Domain objects ↔ runtime SoA | Same state, different layout. | Both mutate positions; wrong ID→row mapping. |
| DB rows ↔ keyed cache | Cache is derived from source. | Late invalidation; reading stale data. |
| Entity components ↔ active entity list | List is a filtered index/view. | Membership inserts/deletes drift out of sync. |
| Document store ↔ search index | Search index is a query projection. | Index misses newly inserted/deleted records. |
| OLTP row store ↔ analytical column store | Transactional source and read model. | Replication lag, ordering, and backfill gaps. |
| In-memory model ↔ durable storage format | Codec between schema and runtime. | Coupling file formats to row indices, pointers, or temp layouts. |
| Current snapshot ↔ prior snapshot | Two versions at two instants. | Lifetime accounting, peak memory, torn reads across versions. |

**Keeping two structures is not always "unnecessary duplication."** A small index, reader-safe snapshot, or materialized view can deliver large wins. What matters is whether **the cost of maintaining the derived copy is smaller than its net benefit across the whole workload**.

## 3. Start from Meaning, Not Memory Layout

One representation may store rows in order `A, B, C`; another orders `C, A, B` for locality. They remain equivalent if every ID preserves its values and required attributes:

\[
\forall id\in D,\quad
\operatorname{lookup}_{A}(id)
\equiv
\operatorname{lookup}_{B}(id).
\]

Here `≡` means **contractual equivalence**, not identical byte order, memory addresses, row indices, or class/object identity.

### Five Easily Confused Kinds of Identity

- **Persistent ID:** business or entity identifier stable across layout changes.
- **Row index:** current position inside an array/chunk; changes on sorting or swap-remove.
- **Handle/generation:** runtime identifier often pairing slot and generation to detect stale references.
- **Object reference:** pointer/reference to a specific object instance; has a distinct lifetime from IDs.
- **Version/snapshot ID:** state at a logical point in time; never identifies an entity by itself.

Never sync two representations by assuming "row `i` is always the same entity" if either side can delete, merge chunks, or reorder. **Links must rely on stable keys or explicitly maintained mappings.**

## 4. Four Architectural Decisions Before Duplicating Data

Before retaining two representations, decide:

1. **Authority:** which copy settles truth during conflicts?
2. **Mutation path:** which API/command handles updates? Single owner or multiple writers?
3. **Consistency contract:** how stale may readers see derived copies? Must they read a single consistent snapshot?
4. **Lifecycle:** when are derived views built, refreshed, published, and reclaimed?

~~~mermaid
flowchart TD
    A["Authoritative source"] -->|Single-gate state mutation| B["Version / change events"]
    B --> C{"Is a second view truly needed?"}
    C -->|No| D["Read directly / on-demand adapter"]
    C -->|Yes| E["Derived view, index, or snapshot"]
    E --> F["Invalidation / rebuild / delta apply"]
    F --> G["Readers observe matching version"]
    G --> H["Measure gains vs. maintenance cost"]
~~~

A strong rule: **only one component owns semantic changes for each piece of data** within a transaction boundary. Other representations can be rebuilt from the authoritative source or event log.

This does not ban replication, CQRS, or multi-primary setups; those architectures simply require **explicit conflict-resolution and consistency protocols**, far costlier than a derived cache.

## 5. Source of Truth and Derived Views

We distinguish:

- **Canonical state:** state confirmed after successful mutations.
- **Derived representation:** deterministically derivable from canonical state.
- **Cache/index:** a derived representation optimizing reads, filters, or lookups.
- **Snapshot:** a version-pinned state view for readers needing consistency.
- **Durable schema:** long-lived serialization contract, **not** physical RAM layout.

Example:

~~~text
Domain command -> Canonical Map<entityId, Entity>
                              |
                  +-----------+------------+
                  |                        |
                  v                        v
         SoA movement snapshot      Search/read index
                  |                        |
           Simulation kernel         Query/lookup
                  |
               Result
~~~

**Both downward arrows need not update immediately on every mutation.** If a game loop reads one snapshot after applying a command batch, rebuild the snapshot **once per batch/frame**. If a search index tolerates a few seconds of lag, apply events asynchronously and monitor lag.

### When a Derived View Cannot Reconstruct the Source

Suppose SoA stores only `x` and `vx` for movement, omitting `health`, `name`, and `inventory`. It is a **lossy projection**. If canonical state is lost, **you cannot** recover the system from SoA.

Conversely, to make SoA the canonical state, you must support reads/updates for every business field, schema validation, IDs, persistence, and adapters. **Choosing the canonical source is a data-authority decision, not syntax preference.**

## 6. Three Cost Dimensions: Reads, Writes, and Live State

Keeping two representations must be measured along at least three axes:

| Axis | Components | Consequence |
| --- | --- | --- |
| **Read path** | Cache misses, conversion, indirection, scatter/gather. | Latency, throughput, cache locality. |
| **Write path** | Updating multiple copies, indexes, delta logs, invalidation, rebuilds. | Write amplification, commit latency, complexity. |
| **Memory / lifecycle** | Source, derived buffers, ID indexes, log queues, old snapshots held by readers. | Peak RAM, GC, fragmentation, backpressure. |

Plus:

- **Data correctness:** stale reads, lost updates, double-applies, ID mismatches.
- **Operations:** backfills, recovery, migrations, schema evolution.
- **Security:** whether sensitive data may be duplicated into another zone.
- **Complexity:** API surface, invariants, failure modes, rollback safety.

A benchmark showing only that `for` over `Float64Array` beats object loops **ignores the other four cost groups**.

## 7. Memory Model When Retaining Two Copies

With `N` entities and:

- `W_A`: average payload/footprint per entity in source A (profiled or estimated per runtime).
- `W_B`: column payload bytes per entity in derived B.
- `M_{\text{index}}`: ID mapping tables, metadata, spare capacity.
- `M_{\text{queue}}`: unapplied events/inputs buffered for the view.
- `M_{\text{old}}`: prior snapshots pinned by active readers.
- `M_{\text{temp}}`: temporary scratch buffers during conversion/rebuild.

Model:

\[
M_{\text{peak}}
\approx N W_A+N W_B+
M_{\text{index}}+M_{\text{queue}}+
M_{\text{old}}+M_{\text{temp}}+
M_{\text{runtime}}.
\]

This is a **budgeting model**, not an exact RSS formula. Object headers, GC, allocators, reserved capacity, backing buffers, virtual pages, and runtime caches all contribute.

### Illustrative Numerical Example

Suppose:

- `N = 2,000,000`.
- Runtime source profiled/estimated at `128 bytes/entity`, roughly **256 MB**.
- SoA stores `uint32` ID (4 bytes), four `float32` positions/velocities (16 bytes), and `uint8` active (1 byte), totaling **21 bytes/entity ≈ 42 MB**.

Both representations **coexisting** give a base payload/estimate of:

\[
256+42=298\ \text{MB}.
\]

If rebuilding builds **a new snapshot before swapping out the old one**, transition peaks hold **two SoA copies**:

\[
256+42+42=340\ \text{MB}
\]

**before** counting indexes, queues, GC, allocator overhead, or even older snapshots. With long-lived readers pinning older snapshots, peak memory rises further.

**Never blindly sum `heapUsed + external + arrayBuffers`** in Node.js; some metrics overlap. Use heap timelines, peak RSS high-water marks, and proper buffer breakdowns.

## 8. Read Amplification and Write Amplification

To avoid vague ratios, define the scope explicitly:

**Read amplification** can be measured as:

\[
A_r=\frac{\text{bytes actually read at a measurement layer}}
{\text{bytes required by contract at the same scope}}.
\]

**Write amplification** can be measured as:

\[
A_w=\frac{\text{actual write bytes or operations generated}}
{\text{logical business update bytes or operations}}.
\]

For instance, an 8-byte position change from business input causes the system to:

- Write the position field in AoS.
- Write the corresponding slot in SoA.
- Update indexes, versions, and dirty bitmaps.
- Append a change event or WAL record.

That is **multiple operations per logical mutation**, though bytes across RAM, WAL, network, and disk must never be summed and labeled "SSD write amplification" without consistent layer units.

### Write Amplification Is More Than Byte Count

Two sync strategies both writing 8 bytes carry different overhead:

- Hash lookup for ID in `Map`.
- Resolving ID → row index.
- Acquiring locks/atomics or checking versions.
- Enqueuing events under potential backpressure.
- Dirtying cache lines and increasing coherence traffic.

Therefore measure **latency per mutation, ops/s, CPU, allocations, bytes copied, and queue lag** alongside payload sizes.

## 9. Break-Even Model: When Does SoA Start Paying Off?

Over one processing window:

- `K`: number of state reads/scans.
- `U`: number of mutations reflected into copy B.
- `T_A`: time per read pass on source A.
- `T_B`: time per read pass on copy B.
- `T_{\text{build}}`: cost to build/refresh B when needed.
- `T_{\text{update}}`: cost to sync one mutation into B.
- `T_{\text{other}}`: invalidation, checks, synchronization, and coordination overhead.

Keeping only A and scanning directly:

\[
T_{\text{single}}=K T_A.
\]

Building and maintaining B over the same window:

\[
T_{\text{dual}}
=T_{\text{build}}+K T_B+
U T_{\text{update}}+T_{\text{other}}.
\]

Maintaining B saves time in this simple model when:

\[
\boxed{K(T_A-T_B)>
T_{\text{build}}+U T_{\text{update}}+T_{\text{other}}}.
\]

### Reading the Model Properly

- If `T_A ≤ T_B`, B offers no read-kernel benefit unless solving another need.
- Large `K` and small `U` favor maintaining a derived view.
- High `U` or frequent rebuilds can wipe out scan savings.
- If B survives across windows, build cost amortizes.
- If B is a throwaway projection used once, reads may never reach break-even.

**Durations can overlap in real pipelines**, and cache/GC/concurrency vary. Use this model to formulate hypotheses; **end-to-end measurement decides**.

## 10. Break-Even Example with Hypothetical Numbers

Suppose:

| Variable | Illustrative Value |
| --- | ---: |
| One AoS scan `T_A` | 8 ms |
| One SoA scan `T_B` | 3 ms |
| Build SoA from source `T_build` | 18 ms |
| Total updates/coordination on B in window | 7 ms |

Added overhead is `18 + 7 = 25 ms`; each scan saves `8 − 3 = 5 ms`. Time breaks even when:

\[
5K>25\quad\Rightarrow\quad K>5.
\]

At **5 passes**, both tie in the model; at **6 passes**, B starts repaying its overhead—before factoring in peak memory or p95/p99 deadlines.

If higher mutation volume raises sync overhead from 7 ms to 37 ms, the threshold shifts to:

\[
5K>18+37=55\quad\Rightarrow\quad K>11.
\]

That explains why SoA shines in **read-heavy analytics** while struggling when world structure mutates continuously.

**Never treat hypothetical numbers as real benchmarks**, and never rely on averages alone when frames or transactions have strict deadlines.

## 11. Count Real Reuses, Not Fake Loop Iterations

`K` must measure **reuses of B while it stays valid**. If every mutation forces a rebuild, you cannot amortize across 60 reads per minute if the view invalidates after the third read.

An **epoch** view:

~~~text
Epoch 1:
  build view v1
  read, read, read
  mutation -> v1 stale

Epoch 2:
  build view v2
  read
  mutation -> v2 stale

Epoch 3:
  build view v3
  read, read, read, read
~~~

Total rebuilds = **3**, not 1. Track:

- `viewBuildCount` and `viewBuildMs`.
- `readsPerVersion` or `readsPerBuild`.
- `invalidationsPerSecond`.
- `mutationsPerSecond` and mutation-type breakdown.
- `viewHitRate` and `staleReadCount` per contract.

**A high cache hit rate is not enough** if hits are tiny while rebuilds dominate CPU or peak memory.

## 12. Six Strategies for Keeping—or Avoiding—a Second Representation

| Strategy | When Appropriate | Costs / Risks |
| --- | --- | --- |
| **Single canonical representation** | One layout serves most operations well, or light adapters suffice. | Some read kernels have weaker locality; complex adapters if APIs rely heavily on objects. |
| **Convert on demand and discard** | Rare reads, cheap conversion, few readers. | Pays conversion on every read; allocation spikes. |
| **Lazy derived cache + version** | Infrequent mutations, many reads between mutations. | Invalidation/rebuilds, old snapshots, stale-read policies. |
| **Eager dual update** | Low-latency reads on both shapes; simple updates with clear atomic commits. | Every write pays double cost; partial-update and index-drift bugs. |
| **Batched delta / change-log sync** | Many small updates, expensive full rebuilds, reliable change feed. | Log sequencing, idempotency, lag, replay, retention, backpressure. |
| **Independent materialized view/replica** | Very different query/report models with ops and consistency budget. | Double storage/infra, CDC/outbox, backfill, reconciliation, schema migrations. |

**Strategies are not mutually exclusive.** You might combine a canonical store, a lazy cache for a game loop, and an async search index for queries. Still, every added copy needs **clear utility, an owner, a consistency contract, and a retirement plan**.

## 13. The Most Economical Option: Do Not Duplicate When Unneeded

Before building SoA, check whether changing APIs or algorithms avoids copying:

1. **Projection on read:** extract a few fields from canonical state and compute immediately without storing a second full copy.
2. **Small indexes instead of full clones:** store `id → row`, bitmaps, or active-ID lists instead of duplicating every field.
3. **Shared backing storage + views:** two APIs reading one buffer with different accessors when layout and ownership permit.
4. **Direct columnar canonical:** if workloads are mostly columnar, make SoA canonical and wrap record facades on demand.
5. **Immutable events + derived results:** compute into scratch buffers and discard; do not retain transient state permanently.
6. **Streaming / batch fusion:** process per batch and emit outputs without materializing entire converted object trees.

### Never Confuse "Zero-Copy" with "Zero Cost"

A `TypedArray` `subarray` **shares its backing buffer**, avoiding payload copies, yet can **keep the entire huge buffer alive** while a tiny slice persists. An object facade avoids copying data while adding lookup, branch, and GC overhead.

Reducing duplication **is not automatically faster**. Proxy/getter adapters can hurt hot loops more than an independent columnar snapshot. Balance **read speed, memory retention, and consistency**.

## 14. Lazy Snapshots: Build on Demand, Invalidate by Version

With single-owner canonical state:

~~~text
Canonical v0 ──first read──> build Snapshot v0
       |                         |
       └──more reads─────────────> reuse v0

Canonical update -> v1
       |                         |
       └──next read──────────────> build Snapshot v1
                                  old v0 stays valid for old readers
~~~

A cache can compare `snapshot.version` against `canonical.version`:

~~~text
getSnapshot():
    if cache is absent OR cache.version != source.version:
        cache = buildFrom(source)
    return cache
~~~

**Core invariant:** reader snapshots must describe **one complete version**, never half v0 columns and half v1 columns.

### Cost of Lazy Rebuilds

- First read after a mutation suffers a **latency spike**.
- Repeated rebuilds occur whenever reads interleave between every write.
- During rebuilds, **old + new** snapshots coexist.
- Under concurrent reads, multiple threads can **detect staleness and rebuild simultaneously** without single-flight coordination or locking.
- If the source mutates **while iterating to build**, the snapshot represents no valid point in time.

Mitigations include **read locks / snapshot transactions**, copy-on-write canonical pages, single-threaded event-loop ownership, or bounded optimistic check-and-retry. Never just check version before/after and assume races are solved.

## 15. Eager Dual Update: Simple Reads, Hard Writes

In an eager model, commands update both A and B:

~~~text
              Command: setPosition(id=7, x=4)
                          |
                          v
                      Validate
                          |
                          v
                  Atomic boundary
                    /         \
                 AoS A       SoA B
                    \         /
                Commit version v+1
~~~

Advantage: reads never wait for rebuilds and observe fresh data immediately when properly synchronized.

Drawbacks:

- Every mutation updates two stores plus metadata.
- Mid-update failures between A and B cause **partial writes**.
- Entity ID/membership changes require syncing index maps, row counts, and generations.
- Readers can observe **new A / old B** without a shared consistency boundary.
- Incrementing version before B commits misleads readers into thinking B is fresh.

**Never equate "two setters called back-to-back" with an atomic commit.** Even in a single-threaded event loop without `await` or reentrant callbacks, an exception between steps leaves inconsistent state. Multi-threaded or multi-store systems need explicit transactions or atomic publication.

### Avoid Two Public Write Paths

A dangerous API:

~~~typescript
// Anti-pattern: two writable paths without arbitration.
domainEntity.x = 12;
soaPositions[row] = 15;
~~~

On read, which value is right? If both writers accept independent edits, you need a **conflict-resolution protocol** with ordering, precedence, or merge semantics. In most apps, the cheapest, safest design is **one mutation API** feeding a read-only derived view.

## 16. Delta Sync: When Few Rows Change, Do Not Always Copy Everything

With `N = 1,000,000` entities where only `U = 500` change per frame, rebuilding full SoA can cost far more than applying **500 deltas**. Use a change feed:

~~~text
canonical commit v101: upsert id=7, x=4
canonical commit v102: remove id=9
canonical commit v103: upsert id=12, x=8

derived view:
  appliedVersion = 100
  apply v101, v102, v103 in order
  appliedVersion = 103
~~~

### Four Invariants of a Delta Consumer

1. **Ordering:** event `v+1` is never exposed as applied before everything up to `v` is applied, unless partitioned ordering is contracted.
2. **Idempotent effect:** redelivered events never double-apply non-idempotent mutations.
3. **No gaps:** sequence gaps trigger wait, replay, backfill, or rebuild—never silent skipping.
4. **Correct IDs:** updates/deletes look up by stable key rather than assuming prior row indices still hold.

### Deltas Alone Are Insufficient

A freshly started derived view still needs:

- An **initial snapshot/backfill** at a known version.
- Subsequent events after that snapshot with no missing range.
- Versioned event application.
- Reconciliation to detect drift.
- Log retention and truncation rules so lagging consumers can recover.

If the source truncates logs before a consumer catches up, the consumer must **rebuild from an authoritative snapshot** instead of continuing with missing data.

## 17. Delta Updates and Random-Access Costs

SoA excels at sequential scans, yet delta updates to random IDs require:

1. Hash lookup `id → row`.
2. Random access to `x[row]` / `vx[row]`.
3. Writing column values.
4. Maintaining metadata or dirty flags.

For small `U`, avoiding copying `N` items saves substantial work. For large scattered `U`, **random writes, cache misses, and hash lookups** can make incremental syncing slower than a sequential rebuild.

### Rebuild vs. Patch Decision Model

Let:

- `T_{\text{rebuild}}(N)`: cost to rebuild SoA from source.
- `T_{\text{patch}}(U)`: cost to apply `U` deltas, including lookups and structural work.

Choose by cost:

\[
\min\bigl(T_{\text{rebuild}}(N),\
T_{\text{patch}}(U)\bigr)
\]

subject to **identical semantics, matching snapshots/versions, and memory budgets**.

Rules of thumb like "patch when `U/N < 5%`" are **unverified heuristics until measured**. Actual crossover points depend on state size, insert/delete ratios, locality, hardware, index maintenance, vectorization, and fragmentation.

## 18. Structural Changes: Deleting a Row Is More Than Deleting One Value

In dense SoA, many engines use **swap-remove**:

~~~text
Before:
  row 0: id 7
  row 1: id 9
  row 2: id 12

Remove id 9 at row 1:
  move id 12 from row 2 into row 1
  shrink length from 3 to 2

After:
  row 0: id 7
  row 1: id 12
~~~

Removing only from `ids[]` while forgetting to move `x[]`, `vx[]`, or update `id → row` for ID 12 corrupts state even while array lengths stay equal.

### What Must Update Atomically in a Structural Mutation

- Every column aligned per entity.
- `id → row` mapping.
- Generations/handles if used.
- Entity/chunk counts and free lists.
- Secondary indexes or query memberships tied to rows.
- Dirty/change-log records so downstream stays notified.

**Never serialize a row index as a persistent ID.** Rows are mutable runtime positions; durable schemas must store stable IDs and domain values.

## 19. Consistency Contracts Between Two Representations

"In sync" can mean very different guarantees:

| Guarantee | What Readers Observe | Common Use |
| --- | --- | --- |
| **Synchronous / strong within a boundary** | After commit, conforming reads observe the committed version. | In-process snapshots or proper transactions. |
| **Snapshot consistency** | Each reader reads one complete version, even if slightly behind latest. | Rendering/physics frames, analytical snapshots. |
| **Eventual consistency** | Views may lag and converge once events apply without permanent errors. | Search indexes, read replicas. |
| **Bounded staleness** | Views lag by at most a time/version bound while healthy. | Read models with freshness SLAs. |
| **Read-your-writes** | Clients observe their own mutations per protocol. | User-facing session consistency. |

**Not every read needs "absolute latest."** A physics frame can read snapshot `v100` while command `v101` builds, as long as versions never mix. A search page can lag a few seconds, whereas a payment flow cannot.

### Representation Sync vs. Thread Sync

"A and B agree on content" is **data consistency**.

"Two threads do not race while reading/writing A and B" is **concurrency / memory-model synchronization**.

A logically sound versioning scheme can still **data race** if shared mutable arrays lack ownership or synchronization. Conversely, mutexes never prevent lost updates when two updaters omit an event.

## 20. Immutable Snapshots and Atomic Publication

For read-mostly workloads, a clean pattern is:

~~~text
Writer:
  1) Read consistent canonical state at version v.
  2) Build unpublished columns B_v.
  3) Validate IDs, counts, column lengths, checksums.
  4) Publish B_v as a single unit.
  5) Retain B_(v-1) for active readers.
  6) Reclaim B_(v-1) once zero readers hold it.

Reader:
  1) Acquire snapshot reference once.
  2) Use only that snapshot for the entire query.
~~~

In multi-threaded shared-memory languages, "publish as a single unit" requires **atomic pointer publication and proper memory ordering**; type-level `const` or `readonly` is insufficient. On a single-threaded event loop, an owner-managed property reference suffices as long as published snapshots are never mutated and reentrancy is safe.

**Benefit:** readers never observe half-updated snapshots. **Cost:** old and new copies coexist, raising peak memory—especially when readers hold snapshots long.

### Version Counters Are Not Silver Bullets

An optimistic read pattern:

~~~text
read version before
read values
read version after
if version changed: retry
~~~

works only when **write/version protocols and memory visibility** guarantee readers never see mutated payloads before seeing the new version, with no ABA/wraparound bugs. Multi-threaded code must respect the memory model using proper atomics, locks, or hazard pointers.

**Never invent a plain integer version counter and treat it as memory synchronization.**

## 21. Cross-Process: Database + Cache + Search Index

A service may write to a DB and publish a message to an indexer. Here **dual writes** become hazardous:

~~~text
1. DB commit succeeds
2. Message publish fails

=> DB is new, search index is stale.
~~~

Reversing the order:

~~~text
1. Message publish succeeds
2. DB transaction rolls back

=> Consumer observes an uncommitted change.
~~~

A standard remedy is the **transactional outbox**:

1. Within the same DB transaction, write **business rows** and **outbox events**.
2. Commit the transaction.
3. A publisher/relay reads the outbox and dispatches events.
4. Consumers apply events idempotently and persist checkpoints/versions.
5. Monitor lag, retries, dead-letter queues, and reconciliation.

**An outbox does not automatically yield end-to-end exactly-once delivery.** Messages can redeliver and consumers can crash after applying before checkpointing, making **event IDs, idempotency, and ordering** indispensable.

### CDC and Backfilling

**Change Data Capture (CDC)** streams DB log changes into read models. The pipeline must record **which log position matches the initial snapshot** so backfills neither drop nor duplicate concurrent writes.

Across distinct storage engines, never assume **atomic commits across both systems** without a true distributed transaction protocol. Usually, declare **eventual consistency** and build recovery paths.

## 22. Long-Lived Data Must Not Couple to Temporary Layouts

When migrating from AoS to SoA, two concepts are easily conflated:

- **Runtime layout:** columns, chunks, rows, and freelists tuned for locality.
- **Durable/wire schema:** fields, types, units, IDs, and versions stable across software releases.

~~~text
Durable snapshot V1:
  entities: [{id, x, vx, active}, ...]
                  |
            schema adapter
                  |
                  v
Runtime SoA:
  ids[], xs[], vxs[], activeBits[]
~~~

**Avoid serializing raw memory dumps** containing pointers, row indices, or allocator metadata unless the format specifies strict portability and versioning. When replacing SoA with AoSoA or ECS archetypes, legacy files must still decode per contract or pass verified migrations.

Keep **a single authoritative durable source** wherever feasible; avoid writing both AoS and SoA files persistently "just in case layout changes" unless justified by explicit recovery/read needs and reconciliation.

## 23. TypeScript Case Study: One Canonical Store, One SoA Snapshot

We build a minimal system managing entities with:

| Field | Type & Contract | Meaning |
| --- | --- | --- |
| `id` | Positive integer ≤ `2^32 − 1`, unique. | Persistent ID in the example. |
| `x` | Finite binary64, `|x| <= 10^6`. | X position. |
| `vx` | Finite binary64, `|vx| <= 10^6`. | Velocity. |
| `active` | Boolean. | Whether participating in motion. |

A query computes **predicted positions** after step `dt` **without mutating canonical state**:

\[
x' = x + v_x\Delta t.
\]

Only active entities appear in outputs. Source data lives in `Map<id, Particle>`, while the SoA copy builds **on demand** by version:

~~~text
ParticleStore, version v
  |
  +--- readRecords(): ID-keyed records
  |
  +--- LazySoACache.get()
                   |
                   +--- same version -> reuse
                   +--- new version  -> rebuild columns
~~~

The TypeScript snippets in sections 24–29 concatenate in order into **one file `migration-demo.ts`**. They need no external packages; execution requires a suitable TypeScript compiler/runner. The example targets **a single-threaded JS event loop / single owner**; it is **not** a concurrent shared-memory implementation with atomic publication.

## 24. Contract, Validation, and Canonical Store

~~~typescript
type Particle = Readonly<{
  id: number;
  x: number;
  vx: number;
  active: boolean;
}>;

type MoveResult = Readonly<{ id: number; nextX: number }>;

function validateParticle(p: Particle): void {
  if (!Number.isSafeInteger(p.id) ||
      p.id < 1 || p.id > 0xffffffff ||
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.vx) ||
      Math.abs(p.x) > 1_000_000 ||
      Math.abs(p.vx) > 1_000_000 ||
      typeof p.active !== "boolean") {
    throw new Error("Particle violates contract");
  }
}

function validateDt(dt: number): void {
  if (!Number.isFinite(dt) || Math.abs(dt) > 10) {
    throw new Error("dt out of valid range");
  }
}

function sameParticle(a: Particle, b: Particle): boolean {
  return a.id === b.id &&
    Object.is(a.x, b.x) &&
    Object.is(a.vx, b.vx) &&
    a.active === b.active;
}

class ParticleStore {
  private readonly byId = new Map<number, Particle>();
  private epoch = 0;

  get version(): number {
    return this.epoch;
  }

  private nextVersion(): number {
    const next = this.epoch + 1;
    if (!Number.isSafeInteger(next)) {
      throw new Error("Version exceeded safe integer range");
    }
    return next;
  }

  upsert(value: Particle): boolean {
    validateParticle(value);
    const old = this.byId.get(value.id);
    if (old !== undefined && sameParticle(old, value)) {
      return false; // No-op: avoid pointless cache invalidation.
    }
    const version = this.nextVersion();
    // Primitive fields only: shallow copy/freeze suffices for this contract.
    this.byId.set(value.id, Object.freeze({ ...value }));
    this.epoch = version;
    return true;
  }

  remove(id: number): boolean {
    if (!Number.isSafeInteger(id) ||
        id < 1 || id > 0xffffffff) {
      throw new Error("Invalid ID");
    }
    if (!this.byId.has(id)) return false;
    const version = this.nextVersion();
    this.byId.delete(id);
    this.epoch = version;
    return true;
  }

  rowsById(): readonly Particle[] {
    // Returns fresh array; each Particle is frozen and primitive-only.
    return [...this.byId.values()]
      .sort((a, b) => a.id - b.id);
  }

  get size(): number {
    return this.byId.size;
  }
}
~~~

### Narrowed Write Authority

Only `upsert` and `remove` may modify canonical state. They **validate before committing** and store immutable records of primitive fields. No public setter mutates SoA directly.

**Important limitation:** incrementing `epoch` follows Map mutations inside a synchronous method. This is **not** an atomic cross-process transaction, nor does it guard against races if another worker thread touches the same state.

### Why Check for No-Ops?

If a command sets `x` to its existing value with all else unchanged, snapshot invalidation is unnecessary. Still, "unchanged" must match the contract:

- Here `Object.is` checks binary64 values, distinguishing `0` from `-0`.
- `NaN` is rejected during validation.
- If production audits even no-op commands, skipping events can alter semantics; never copy blindly.

## 25. Building a Versioned SoA Snapshot from Source

~~~typescript
type SoASnapshot = Readonly<{
  version: number;
  ids: Uint32Array;
  x: Float64Array;
  vx: Float64Array;
  active: Uint8Array;
}>;

function buildSnapshot(store: ParticleStore): SoASnapshot {
  const version = store.version;
  const rows = store.rowsById();
  const ids = new Uint32Array(rows.length);
  const x = new Float64Array(rows.length);
  const vx = new Float64Array(rows.length);
  const active = new Uint8Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    ids[i] = row.id;
    x[i] = row.x;
    vx[i] = row.vx;
    active[i] = row.active ? 1 : 0;
  }

  // In this single-owner sync demo, store cannot mutate mid-function.
  if (store.version !== version) {
    throw new Error("Canonical state changed mid-build");
  }
  return { version, ids, x, vx, active };
}

function checkSnapshot(snapshot: SoASnapshot): void {
  const n = snapshot.ids.length;
  if (snapshot.x.length !== n ||
      snapshot.vx.length !== n ||
      snapshot.active.length !== n) {
    throw new Error("Column lengths do not match");
  }

  let lastId = 0;
  for (let i = 0; i < n; i++) {
    const id = snapshot.ids[i];
    if (id <= lastId ||
        !Number.isFinite(snapshot.x[i]) ||
        !Number.isFinite(snapshot.vx[i]) ||
        snapshot.active[i] > 1) {
      throw new Error("Invalid snapshot ID/value/mask");
    }
    lastId = id;
  }
}

class LazySoACache {
  private cached: SoASnapshot | undefined;
  buildCount = 0;

  constructor(private readonly source: ParticleStore) {}

  get(): SoASnapshot {
    if (this.cached === undefined ||
        this.cached.version !== this.source.version) {
      const next = buildSnapshot(this.source);
      checkSnapshot(next);
      this.cached = next;
      this.buildCount++;
    }
    return this.cached;
  }
}
~~~

**Invariant:** all columns in `SoASnapshot` share equal length, IDs are strictly ascending and unique, and `version` equals the source version at build time.

### `Readonly<SoASnapshot>` Does Not Make `TypedArray`s Immutable

`Readonly` prevents reassigning property references in TypeScript, **not** mutating elements at runtime:

~~~typescript
// DO NOT DO THIS: breaks the read-only contract of derived snapshots.
const unsafeStore = new ParticleStore();
unsafeStore.upsert({ id: 1, x: 2, vx: 1, active: true });
const unsafeSnapshot = buildSnapshot(unsafeStore);
unsafeSnapshot.x[0] = 123; // Actually mutates the snapshot buffer.
~~~

If exposing snapshots to untrusted callers, enforce **read-only encapsulation/accessors, defensive copies, or runtime ownership controls**. `Object.freeze` on the wrapper gives no deep protection for typed arrays and can even throw on non-empty typed arrays depending on runtime. Here snapshots pass solely to **trusted read kernels** and are immutable by private convention.

**Never let a worker write into `snapshot.x` while another reader assumes it is an immutable snapshot.** Allocate a fresh output buffer or transfer ownership per protocol.

## 26. Identical Queries Across AoS and SoA

~~~typescript
function queryRecords(
  records: readonly Particle[],
  dt: number
): readonly MoveResult[] {
  validateDt(dt);
  const out: MoveResult[] = [];
  for (const p of records) {
    if (!p.active) continue;
    out.push({ id: p.id, nextX: p.x + p.vx * dt });
  }
  return out;
}

function querySnapshot(
  snapshot: SoASnapshot,
  dt: number
): readonly MoveResult[] {
  validateDt(dt);
  const out: MoveResult[] = [];
  for (let i = 0; i < snapshot.ids.length; i++) {
    if (snapshot.active[i] === 0) continue;
    out.push({
      id: snapshot.ids[i],
      nextX: snapshot.x[i] + snapshot.vx[i] * dt
    });
  }
  return out;
}

function assertSameResults(
  expected: readonly MoveResult[],
  actual: readonly MoveResult[]
): void {
  if (expected.length !== actual.length) {
    throw new Error("Active entity count mismatch");
  }
  for (let i = 0; i < expected.length; i++) {
    const a = expected[i];
    const b = actual[i];
    const tolerance = 1e-12 * Math.max(
      1, Math.abs(a.nextX), Math.abs(b.nextX)
    );
    if (a.id !== b.id ||
        !Number.isFinite(a.nextX) ||
        !Number.isFinite(b.nextX) ||
        Math.abs(a.nextX - b.nextX) > tolerance) {
      throw new Error("Wrong result for entity " + a.id);
    }
  }
}
~~~

Both paths use identical arithmetic and ascending ID order for direct comparison. Systems switching to `float32` or different reduction orders must define business-appropriate **tolerances and reproducibility rules**.

### Why Compare Per-ID Instead of One Sum?

If two entities A and B swap velocities while building SoA, the predicted sum:

\[
\sum_i(x_i+v_i\Delta t)
\]

**can remain unchanged** even though every ID's result is wrong. A global checksum misses mapping bugs; comparing full results per persistent ID catches them.

## 27. Self-Testing Invalidation and Old Snapshots

~~~typescript
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const store = new ParticleStore();
store.upsert({ id: 7, x: 1.5, vx: 0.25, active: true });
store.upsert({ id: 9, x: 3.0, vx: 0, active: false });

const cache = new LazySoACache(store);
const s0 = cache.get();
checkSnapshot(s0);

// No mutation -> exact same snapshot reference, zero rebuilds.
assert(cache.get() === s0, "Cache should not rebuild while fresh");
assert(cache.buildCount === 1, "Build count must be 1");
assertSameResults(
  queryRecords(store.rowsById(), 0.5),
  querySnapshot(s0, 0.5)
);

// Successful update -> new version.
const oldX = s0.x[0];
assert(store.upsert({
  id: 7, x: 4.0, vx: 0.25, active: true
}), "Mutation must be recorded");

const s1 = cache.get();
assert(s1 !== s0, "Must build new snapshot after mutation");
assert(s1.version === store.version, "View version must match source");
assert(s0.x[0] === oldX, "Old snapshot must not mutate");
assertSameResults(
  queryRecords(store.rowsById(), 0.5),
  querySnapshot(s1, 0.5)
);

// Remove ID 9, add ID 12.
assert(store.remove(9), "ID 9 must exist");
store.upsert({ id: 12, x: -2, vx: 1, active: true });

const s2 = cache.get();
assert(s2.ids.length === store.size, "ID count must match");
assertSameResults(
  queryRecords(store.rowsById(), 0.5),
  querySnapshot(s2, 0.5)
);
assert(cache.buildCount === 3, "Must have built three times total");

// No-op -> no version bump and no rebuild.
const v = store.version;
assert(!store.upsert({
  id: 12, x: -2, vx: 1, active: true
}), "Identical upsert must be a no-op");
assert(store.version === v, "No-op must not change version");
assert(cache.get() === s2, "Must not rebuild after no-op");

console.log("Snapshot version:", store.version);
console.log("Build count:", cache.buildCount);
~~~

**Note on old snapshots:** `s0` retains `v0` data after the source updates. That is right for an **immutable snapshot**: old readers see a consistent state, yet cannot treat `s0` as **latest data** without checking versions. When thousands of readers pin old snapshots too long, memory retention climbs.

### Concurrency Premise

This example runs on a single synchronous event loop with no shared-memory writer interleaving between `rowsById` and column building. Checking `version` after building **does not make an algorithm thread-safe**. Multi-threaded systems require owners/locks or visibility-guaranteed snapshots; the version check here is an **extra invariant**, not memory ordering.

## 28. Testing with Seeded Random Mutation Sequences

A sequence with two upserts rarely catches bugs like:

- Deleting and recreating the same ID.
- Consecutive upserts toggling only `active`.
- No-op updates unnecessarily bumping versions.
- Deleting nonexistent IDs.
- Row reordering after compaction.
- Stale caches caused by a write path forgetting to bump versions.

We use a deterministic PRNG to run **many operation sequences**, verifying every step against the canonical query path. This continues from `ParticleStore`, `LazySoACache`, and `assertSameResults` above.

~~~typescript
class TestRng {
  private state: number;
  constructor(seed: number) {
    this.state = (seed >>> 0) || 0x9e37_79b9;
  }
  next(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state;
  }
  int(min: number, max: number): number {
    return min + this.next() % (max - min + 1);
  }
}

const random = new TestRng(0x13579bdf);
const randomStore = new ParticleStore();
const randomCache = new LazySoACache(randomStore);
const testDt = 0.5;

for (let step = 0; step < 1000; step++) {
  const id = random.int(1, 30); // Intentional ID reuse.
  if (random.int(0, 4) === 0) {
    randomStore.remove(id);
  } else {
    randomStore.upsert({
      id,
      x: random.int(-200, 200) / 4,
      vx: random.int(-20, 20) / 4,
      active: random.int(0, 1) === 1
    });
  }

  const view = randomCache.get();
  checkSnapshot(view);
  assert(view.version === randomStore.version,
         "View must reflect canonical version");
  assert(view.ids.length === randomStore.size,
         "View must not drop or duplicate entities");
  assertSameResults(
    queryRecords(randomStore.rowsById(), testDt),
    querySnapshot(view, testDt)
  );
}
console.log("Property sequence passed; seed=0x13579bdf");
~~~

### Limitations of This Test

This is **one deterministic test sequence**, not automatic proof across all inputs or multi-threaded schedules. To strengthen coverage:

1. Run multiple seeds and explicit edge cases, including 0/1 entities and max-range IDs.
2. Add **shrinking** to minimize long failing sequences to a few steps.
3. Verify invalid inputs reject without mutating state.
4. Add an independent oracle for merges/versions beyond two functions reading shared data.
5. For swap-remove, deliberately trigger non-tail row deletions.

**Property-based testing and deterministic replay** shine in layout migrations because bugs often hide in **ID–row–version** correlations invisible in single aggregate totals.

## 29. Measuring Kernels and Derived-Build Cost Separately

This snippet continues the TypeScript file using `performance.now()` in modern Node.js (or any environment with a High Resolution Time API). Both kernels scan **pre-prepared data structures**, excluding conversion inside timed loops.

~~~typescript
function sumRows(
  records: readonly Particle[],
  dt: number
): number {
  let sum = 0;
  for (const record of records) {
    if (record.active) sum += record.x + record.vx * dt;
  }
  return sum;
}

function sumColumns(
  view: SoASnapshot,
  dt: number
): number {
  let sum = 0;
  for (let i = 0; i < view.ids.length; i++) {
    if (view.active[i] !== 0) {
      sum += view.x[i] + view.vx[i] * dt;
    }
  }
  return sum;
}

// Build identical source data, immutable throughout measurement.
const benchStore = new ParticleStore();
for (let id = 1; id <= 30_000; id++) {
  benchStore.upsert({
    id,
    x: ((id * 37) % 4001 - 2000) / 4,
    vx: ((id * 17) % 401 - 200) / 4,
    active: id % 5 !== 0
  });
}

const preparedRows = benchStore.rowsById();
const buildStart = performance.now();
const preparedView = buildSnapshot(benchStore);
const oneBuildMs = performance.now() - buildStart;

const benchDt = 0.5;
const exactA = sumRows(preparedRows, benchDt);
const exactB = sumColumns(preparedView, benchDt);
assert(exactA === exactB, "Both layouts must match");

const REPEATS = 12;
const ROUNDS = 9;
let timingSink = 0;

function sampleMsPerScan(fn: () => number): number {
  const start = performance.now();
  for (let i = 0; i < REPEATS; i++) {
    timingSink += fn();
  }
  return (performance.now() - start) / REPEATS;
}

function median(values: readonly number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

for (let warm = 0; warm < 15; warm++) {
  assert(sumRows(preparedRows, benchDt) === exactA,
         "AoS unstable");
  assert(sumColumns(preparedView, benchDt) === exactB,
         "SoA unstable");
}

const rowSamples: number[] = [];
const colSamples: number[] = [];

for (let round = 0; round < ROUNDS; round++) {
  if (round % 2 === 0) {
    rowSamples.push(sampleMsPerScan(
      () => sumRows(preparedRows, benchDt)
    ));
    colSamples.push(sampleMsPerScan(
      () => sumColumns(preparedView, benchDt)
    ));
  } else {
    colSamples.push(sampleMsPerScan(
      () => sumColumns(preparedView, benchDt)
    ));
    rowSamples.push(sampleMsPerScan(
      () => sumRows(preparedRows, benchDt)
    ));
  }
}

console.log("AoS median ms/scan:", median(rowSamples));
console.log("SoA median ms/scan:", median(colSamples));
console.log("One build sample ms:", oneBuildMs);
console.log("Rows vs columns:", preparedRows.length,
            preparedView.ids.length);
console.log("Observed sink:", timingSink);
~~~

### What This Measures and What It Omits

- **Measures:** kernel scans over prebuilt AoS records vs. prebuilt SoA columns with identical data and arithmetic.
- **Omits:** `Map` construction, record-array building, per-request layout conversion, cache updates, GC/peak memory, or storage ingestion.
- **Includes:** one rough `oneBuildMs` sample for conversion.
- **Lacks:** statistical power to report build cost from a **single** sample.
- **Includes:** checksum consumption per invocation.
- **Lacks:** absolute proof the compiler did not elide unnecessary work or that SIMD executed.

### Why This Is Only an Illustrative Benchmark

Both kernels reduce to a single scalar sum; production may **write back positions**, run collisions, move archetypes, or serialize outputs, changing costs completely. Moreover, modulo-patterned `x`/`vx` does not represent real worlds.

Real migration decisions require **multiple processes/forks**, varied sizes and distributions, interleaved mutations, and measuring **p95 build latency, allocations, peak RSS, and end-to-end frame time**.

## 30. Incremental Synchronization via Change Logs: A Concrete Design

When data changes often yet only a small fraction of entities change, use a change log:

~~~typescript
type Change =
  | Readonly<{
      sequence: number;
      kind: "upsert";
      particle: Particle;
    }>
  | Readonly<{
      sequence: number;
      kind: "remove";
      id: number;
    }>;

type MirrorColumns = {
  ids: number[];
  x: number[];
  vx: number[];
  active: boolean[];
  rowById: Map<number, number>;
  lastApplied: number;
};

function createMirror(): MirrorColumns {
  return {
    ids: [], x: [], vx: [], active: [],
    rowById: new Map<number, number>(),
    lastApplied: 0
  };
}

function applyChange(view: MirrorColumns, change: Change): void {
  // Precondition: view is privately owned and unpublished to readers.
  const expected = view.lastApplied + 1;
  if (!Number.isSafeInteger(expected) ||
      change.sequence !== expected) {
    throw new Error("Out-of-order / missing sequence delta");
  }

  if (change.kind === "upsert") {
    const p = change.particle;
    validateParticle(p);
    let row = view.rowById.get(p.id);
    if (row === undefined) {
      row = view.ids.length;
      view.ids.push(p.id);
      view.x.push(p.x);
      view.vx.push(p.vx);
      view.active.push(p.active);
      view.rowById.set(p.id, row);
    } else {
      view.x[row] = p.x;
      view.vx[row] = p.vx;
      view.active[row] = p.active;
    }
  } else {
    const row = view.rowById.get(change.id);
    if (row !== undefined) {
      const last = view.ids.length - 1;
      if (row !== last) {
        const movedId = view.ids[last];
        view.ids[row] = movedId;
        view.x[row] = view.x[last];
        view.vx[row] = view.vx[last];
        view.active[row] = view.active[last];
        view.rowById.set(movedId, row);
      }
      view.ids.pop();
      view.x.pop();
      view.vx.pop();
      view.active.pop();
      view.rowById.delete(change.id);
    }
  }
  view.lastApplied = change.sequence;
}
~~~

This is an **in-memory single-owner model**; it does not provide crash transactions across multiple array edits. Production systems can apply deltas to a **private mutable staging view** and publish an immutable snapshot after the batch succeeds, or use transactional storage. **Never expose an in-progress swap-remove to readers.**

### Why Increment `lastApplied` Last?

The sequence signals that **the entire event applied**. Incrementing before editing columns misleads readers into assuming completion. If an operation fails mid-way, **roll back/rebuild** or discard the staging view rather than relying on an unincremented sequence to undo partial field edits.

### Duplicate Delivery Needs an Explicit Policy

This example **rejects** any non-sequential sequence, including duplicates. A production consumer may:

- Ignore `sequence <= lastApplied` **after verifying** it is an already-applied event from the same source.
- Deduplicate by event ID.
- Or replay cleanly from a trusted checkpoint.

Never silently drop an older-sequence event **carrying a conflicting payload**. Handling also depends on partitioning, ordering, transactions, and idempotency guarantees.

## 31. Invariant Checks for Incremental Mirrors

~~~typescript
function validateMirror(m: MirrorColumns): void {
  const n = m.ids.length;
  if (m.x.length !== n ||
      m.vx.length !== n ||
      m.active.length !== n ||
      m.rowById.size !== n) {
    throw new Error("Mirror column sizes out of balance");
  }
  const seen = new Set<number>();
  for (let i = 0; i < n; i++) {
    const id = m.ids[i];
    if (seen.has(id) ||
        m.rowById.get(id) !== i ||
        !Number.isFinite(m.x[i]) ||
        !Number.isFinite(m.vx[i])) {
      throw new Error("Invalid mirror mapping/values");
    }
    seen.add(id);
  }
}

const mirror = createMirror();
applyChange(mirror, {
  sequence: 1, kind: "upsert",
  particle: { id: 7, x: 1, vx: 0.25, active: true }
});
applyChange(mirror, {
  sequence: 2, kind: "upsert",
  particle: { id: 9, x: 3, vx: 0, active: false }
});
applyChange(mirror, {
  sequence: 3, kind: "remove", id: 7
});
validateMirror(mirror);
assert(mirror.ids.length === 1 && mirror.ids[0] === 9,
       "Swap-remove failed to preserve entity 9");
assert(mirror.rowById.get(9) === 0,
       "Relocated entity mapping must update");

let gapRejected = false;
try {
  applyChange(mirror, {
    sequence: 5, kind: "remove", id: 9
  });
} catch {
  gapRejected = true;
}
assert(gapRejected && mirror.lastApplied === 3,
       "Missing event sequence must be rejected");
~~~

**Additional tests needed for production:** tail and middle row removals, duplicate IDs, duplicate events, crashes after partial writes, stale handles, epoch overflow, missing events, post-restore replays, concurrent workers, and heavy component churn.

### Why Does the Mirror Use Regular Arrays Instead of `TypedArray`?

`TypedArray`s have fixed backing-buffer length. Using `number[]` supports direct `push/pop` for readability here, **without** claiming identical locality or memory footprint to tuned SoA typed arrays.

Production can use **capacity-managed typed buffers, free lists, packed dense arrays, or chunk allocators**. Growing capacity copies elements, whose cost belongs in the sync budget.

## 32. Invalidation: Whole Source vs. Field/Group Granularity?

A simple cache rebuilds everything whenever `version` changes:

~~~text
Update name of entity 7
  -> canonical version increments
  -> rebuild Position/Velocity SoA for all entities
~~~

When SoA **does not contain names**, this rebuild is wasted work. Larger systems can use **dependency-aware invalidation**:

- `movementVersion` bumps when `x`/`vx`/`active` change.
- `displayVersion` bumps when `name`/`sprite`/`color` change.
- An `activeEntities` index invalidates only on membership edits.
- Per-shard or per-archetype caches rebuild only affected chunks.

### Trade-Offs

| Granularity | Benefit | Cost / Risk |
| --- | --- | --- |
| **Single global version** | Very simple, hard to miss dependencies. | Unnecessary rebuilds when unrelated fields change. |
| **Per-field-group version** | Avoids rebuilding independent views. | Must maintain an accurate dependency graph. |
| **Per-chunk/shard version** | Rebuilds fewer bytes on localized updates. | Complex mappings; readers need consistent multi-chunk snapshots. |
| **Dirty row/index** | Patches only modified rows. | Dirty logs grow; row indices shift on structural edits. |

**Never sacrifice correctness to optimize invalidation.** Forgetting to bump `movementVersion` when `active` changes causes silent stale views. Sometimes a global version is **better** because it is trivial to verify and rebuilds are cheap enough.

### No Need to Retain Every Version Separately

If only current readers need fresh data and no slow tasks lag behind, keeping **one cached snapshot** plus the current source may suffice. Some systems use **copy-on-write pages/chunks** to share unchanged regions across snapshots, at the cost of metadata, reference counting, and write fragmentation.

Never accumulate unbounded historical snapshots merely because an API exposes versions. **Retention policy** is part of data cost.

## 33. "Two Copies" vs. "Two Views" Are Different Things

TypeScript example:

~~~typescript
const buffer = new ArrayBuffer(16);
const bytes = new Uint8Array(buffer);
const doubles = new Float64Array(buffer);

// Two views over the exact same backing buffer,
// NOT two independent copies of data.
bytes[0] = 42;
console.log(doubles.byteLength); // 16
~~~

Both views share the same bytes while **interpreting them in two ways**. Writing through one mutates what the other reads. That is **aliasing**, not synchronizing two copies.

### Never Rely on Arbitrary Reinterpret Tricks

If source data is an AoS struct with specific alignment, endianness, and field offsets, casting another view type **does not turn AoS into SoA**. Column `x` inside AoS is strided, whereas `Float64Array` walks contiguous unstrided values; you would need strided view APIs or gathers.

Across Java, C++, Rust, and native APIs, alignment, aliasing, object lifetimes, and memory-model rules differ. **Never infer zero-copy safety simply because two pointers share an address.**

### When Does a "Zero-Copy" Facade Make Sense?

A `getX(id)` facade can read canonical columns directly. When callers touch only a few entities, this avoids copying object graphs. When callers scan millions of entities, per-element getter/hash overhead grows heavy; expose **batches, iterators, or column spans** with clear ownership instead.

**Zero-copy cuts duplicate storage, not CPU or correctness costs.**

## 34. The Risk of Unknowingly Retaining Duplicate Fields

A system may start with:

~~~text
Canonical Entity Map
  ├── Array<Entity> for renderer
  ├── Float32Array for physics
  ├── ActiveEntityList
  ├── Grouped query cache
  └── Undo/redo snapshots
~~~

Over time, teams add "small caches" for local convenience. Soon the system:

- Stores `x`/`vx` in three places.
- Has two `id → row` maps updated out of sync.
- Pins an old backing buffer via a stray closure or iterator.
- Rebuilds the same projection multiple times per frame.
- Duplicates sensitive PII into logs or unmanaged search indexes.

### Maintain a Data Inventory Table

| Copy | Fields | Owner | Write Authority | Refresh Timing | TTL / Retention | Purpose |
| --- | --- | --- | --- | --- | --- | --- |
| Canonical | Full state | Domain service | Domain commands | Immediate in transaction | Durable policy | Authoritative source. |
| Movement SoA | ID, x, vx, active | Movement system | Rebuild/delta only | On version change | 1–2 snapshots | Kernel locality. |
| Active list | ID | Query index | Derived only | Membership updates | Current epoch | Skip inactive scans. |
| Search index | Key, searchable text | Indexer | CDC/outbox | Eventual | Per SLA | Text search. |

If a copy **has no owner, no clear reader, or no known reclamation trigger**, remove it or compute it on demand.

## 35. Policy Selection Driven by Read/Write Ratios

A naive read/write ratio:

\[
\rho=\frac{\text{read operations}}{\text{write operations}}.
\]

Yet one "read operation" might read one field, scan a million entities, or execute a SQL query. Thus **\rho alone is insufficient** without cost weights.

A more useful model compares:

\[
V_{\text{read saving}}
=\sum_j K_j \bigl(T_{A,j}-T_{B,j}\bigr)
\]

against:

\[
C_{\text{view}}
=C_{\text{build}}+
\sum_i U_i C_{\text{sync},i}+
C_{\text{invalidation}}+
C_{\text{memory}}+
C_{\text{risk}}.
\]

Here `j` indexes read classes and `i` indexes mutation classes; memory and risk terms map to **budget gates or utility constraints** rather than summing bytes, milliseconds, and risk scores into a unitless number.

### Preliminary Decision Matrix

| Workload | Worth Testing | Rationale |
| --- | --- | --- |
| Repeated scans of millions of values, mostly static | SoA snapshot / lazy cache. | Amortizes build across many scans. |
| Frequent per-entity updates, rare bulk scans | Single canonical representation. | Updating two copies rarely pays off. |
| Reads touch few fields of few entities | Direct lookup / projection. | Avoids copying the whole world. |
| Few mutations, reads need full object graphs | Direct AoS / canonical. | SoA offers little help. |
| Small updates reflected across heavy reads | Sequence-checked delta sync. | Avoids rebuilding `N` rows. |
| Separate search/read models allowing lag | Materialized view / CDC / outbox. | Specialized queries under freshness SLAs. |
| Consistent snapshots needed across workers | Immutable snapshot + publication. | Prevents readers seeing torn state. |
| Tight memory, source already columnar | One canonical SoA + facade. | Avoids holding a full AoS copy. |

**These are experimental directions**, not automatic rules. Even read-heavy workloads may reject mirrors when sensitive data, tight memory caps, or strict consistency forbid them.

## 36. ECS Migration: Count Archetype Move Costs, Not Just Field Updates

In ECS, updating `Position.x` writes one column cell. Yet **adding/removing a component** can migrate an entity between archetypes/chunks:

~~~text
Archetype A: Position, Velocity
        |
        | add Health
        v
Archetype B: Position, Velocity, Health
~~~

Account for:

1. Copying/moving shared components.
2. Allocating/picking a slot in the target chunk.
3. Updating `ID → chunk/row`.
4. Swap-removing from the old chunk.
5. Invalidating iterators/handles per engine rules.
6. Updating affected system/query caches.
7. Publishing the new version or flushing command buffers at barriers.

### Alternative: Active Status as Data Rather Than Archetype

If `active` flips multiple times per frame, bouncing entities between two archetypes can cost more than keeping **a boolean/mask column** and filtering inside the kernel.

Another option is a separate **active-ID index**, which itself needs sync on mutations. Measure:

- `active` toggles per frame.
- Bytes copied by structural migrations.
- Query rows/chunks skipped.
- Branch misses, cache/bandwidth, and frame times.
- Index update latency and peak memory.

**There is no universal "branchless is always faster" rule.** Structural churn and locality are two sides of the same trade-off.

## 37. Schema Evolution: How Many Copies Must a New Field Update?

Suppose you add `accelerationX`:

~~~text
Canonical v1: {id, x, vx, active}
Canonical v2: {id, x, vx, ax, active}

Movement SoA:
  old: ids, x, vx, active
  new: ids, x, vx, ax, active
~~~

If the kernel genuinely uses the new field, you must at least:

- Specify type, unit, and default/missing contracts.
- Update validation and adapters.
- Update `buildSnapshot` and incremental delta mappings.
- Update semantic-equality tests.
- Plan file/schema migrations and versioning.
- Budget added memory `N × bytes(ax)` payload plus overhead.

If the new field **is unused by movement**, movement SoA does not need it. **Narrow projections** shrink schema-evolution blast radius: derived views carry only fields with clear consumers.

### Never Spray New Fields Into Every Cache "Just in Case"

Every extra place holding a field adds **another write path, invalidation edge, serialization concern, and drift risk**. A duplication-control rule:

> **Never add a field to a derived representation unless you can name its consumer, usage frequency, and net benefit over reading from the source.**

## 38. Consistency When a Two-Step Update Fails Mid-Way

A particularly nasty failure:

~~~text
Domain transaction v500: succeeds
Mirror update v500: write x succeeds
Mirror update v500: write active fails
Mirror marks v500: ???
~~~

You **must not** mark `lastApplied=500`, misleading readers into thinking the view is synced. Yet **leaving `lastApplied=499` does not revert the half-mutated `x` value either**.

Mitigation strategies:

1. **Private staging copy:** apply the full event off to the side; on failure, discard staging and rebuild/retry.
2. **Transactional storage:** wrap multi-column/row updates in a rollback-capable transaction.
3. **Write-ahead log + recovery protocol:** log intent and replay/roll back cleanly after crashes.
4. **Rebuild from authority:** discard the broken mirror and rebuild from the canonical snapshot.
5. **Sagas / compensating actions:** across independent external systems where semantics allow, recognizing they are not atomic rollbacks.

**Matching version numbers do not prove every field committed.** Versions mean something only when write protocols enforce atomic version transitions.

## 39. Phased Migration: From One Representation to Another

Low-risk migrations move through stages with halt/rollback points:

~~~mermaid
flowchart TD
    A["Baseline and current contract"] --> B["Define layout-independent schema/identity"]
    B --> C["Build adapters + reference tests"]
    C --> D["Populate derived view via backfill/snapshot"]
    D --> E["Shadow reads, diff by ID"]
    E --> F{"Correctness & cost gates PASS?"}
    F -->|No| G["Fix/roll back, keep old source"]
    G --> D
    F -->|Yes| H["Canary read traffic to new path"]
    H --> I["Ramp traffic, monitor staleness/latency"]
    I --> J["Cut over ownership/API"]
    J --> K["Retire duplicate copies and extra write paths"]
~~~

### Phase 1 — Lock the Semantic Contract

Before introducing SoA:

- Valid ID sets, duplicate-ID handling, stable identity.
- Mandatory fields, units, and precision.
- Result ordering and tie-breaking rules.
- Mutation boundaries, session consistency, and auditing.
- Source validation and authorization.

The contract must exist **independently of layout** so both AoS and SoA can be verified against it.

### Phase 2 — Pure Adapters, Zero Cutover

Implement:

~~~text
toColumns(canonical snapshot) -> SoA
toSemanticRows(SoA) -> values keyed by stable ID
referenceKernel(canonical) -> expected
optimizedKernel(SoA) -> actual
~~~

Run golden tests, property-based random mutations, and round-trips. This catches dropped IDs, silent `float64 → float32` precision loss, and tail/batch bugs.

### Phase 3 — Backfill and Catch Up Changes

When canonical state mutates while building B:

1. Record a meaningful snapshot/log position.
2. Backfill data up to that position.
3. Apply subsequent events in order.
4. Mark the view eligible for reads only once caught up to the target version.

**Never ignore mutations occurring between scan completion and event-stream subscription.** That is a classic live-migration bug.

### Phase 4 — Shadow Reads and Diffing

During shadow execution:

- The legacy path still serves primary outputs.
- The new path executes on **the exact same snapshot/operation** without exposing outputs externally.
- Compare by ID, row count, values, and required ordering.
- Log mismatches with versions, seed/workload IDs, and error categories—never logging PII or secrets.

**Never compare outputs from two different timestamps and assume mismatches are bugs.** Two paths reading different versions make an invalid comparison.

### Phase 5 — Canary and Cutover

Shift a small percentage of reads to the new path and monitor:

- Error/mismatch rates and stale-read rates.
- p50/p95/p99 latency, throughput, and deadline misses.
- Allocations, GC, and peak RSS.
- Backfill/rebuild counts, queue lag, and write amplification.
- Database load and network volume.

Retain **feature flags and rollback paths** through a stabilization window before retiring legacy read/write paths.

### Phase 6 — Actually Remove Duplication

This is the step teams most often skip. They migrate reads to SoA yet keep the AoS copy, both indexes, and both change logs running "just in case." Once zero consumers remain and the rollback window closes, **decommission the old copy, stop its writers, and trim retention** safely.

A migration finishes not when **SoA runs**, but when **the architecture has clear single ownership with zero orphaned copies**.

## 40. Observability: What to Measure When Running Two Representations

Metrics need explicit **definitions, units, and version labels**. Never report "sync succeeded" just because a queue drained; the mirror could still hold wrong IDs.

| Category | Suggested Metrics | Purpose |
| --- | --- | --- |
| **Version / lag** | `sourceVersion`, `appliedVersion`, `versionGap` | Shows whether the mirror is caught up. |
| **Freshness delay** | `ageOfOldestUnappliedChange`, p95 sync delay | Staleness SLAs; spots backlogs. |
| **Rebuilds** | `viewBuildCount`, `viewBuildMs`, `readsPerBuild` | Spots wasteful repeated rebuilds. |
| **Deltas** | `eventsApplied`, `duplicateEvents`, `sequenceGaps` | Checks ordering and deduplication. |
| **Mutations** | Upserts, removes, structural migrations/s, changed fields | Measures true write amplification. |
| **Correctness** | `shadowMismatchRate`, missing/extra IDs, per-ID diff/checksums | Catches data drift. |
| **Read path** | AoS vs. SoA p50/p95/p99, scans/s | Confirms read gains. |
| **Memory** | Source bytes, derived payload, buffer capacity, peak RSS | Tracks duplication and snapshot retention. |
| **Queues** | Depth by items **and bytes**, retries, dead-letters, backpressure | Prevents OOM when consumers lag. |
| **Rollout** | Canary traffic %, errors, rollback counts | Cutover safety. |

### Does a Version Gap of 0 Prove Data Is Right?

No. Suppose event sequence 100 updated the checkpoint while the consumer forgot to write `vx`. `lastApplied == sourceVersion == 100`, yet the mirror is still wrong.

Therefore combine:

1. **Lag metrics** for progress.
2. **Invariant checks** for structure.
3. **Reconciliation / differential checks** for semantics.

On huge datasets, full frame-by-frame diffs can be costly. Use **sampling or periodic full reconciliation** while stating coverage bounds—never claim a sampled checksum proves zero drift.

## 41. Backpressure and Memory Bounds on Change Queues

Suppose a publisher emits 100,000 events/s while a consumer applies only 60,000 events/s. Backlog grows at roughly **40,000 events/s** during imbalance prior to throttling.

At an average 200 bytes payload per event:

\[
B_{\text{queue growth}}
\approx40{,}000\times200
=8{,}000{,}000\ \text{bytes/s}
\]

in raw payload alone, **excluding object/queue metadata, retries, serialization, and allocator overhead**.

In just one minute, payload backlog reaches roughly **480 MB** without caps or spilling. That shows how "delta sync copies fewer bytes than full rebuilds" can still destabilize a system if **lag and queue bounds are ignored**.

### Contract-Compliant Mitigations

- **Backpressure:** slow producers when consumers fall behind, if the pipeline permits.
- **Durable bounded queue + spill:** cap RAM buffers and spill overflow to managed storage.
- **Per-key coalescing:** collapse multiple `setPosition(id, x)` updates to the latest value **only when** intermediate events carry no required history.
- **Batched apply:** amortize per-event overhead while preserving ordering and transaction boundaries.
- **Rebuild from snapshot:** drop obsolete backlogs and reset from a clean snapshot/log position when appropriate.
- **Scale consumers/partitions:** parallelize by key/partition when ordering rules permit.

**Never arbitrarily coalesce** events like `Withdraw`, `Increment`, `AuditLog`, or `Damage`: order and individual occurrences carry business meaning. Coalesce only explicit **last-write-wins keyed state updates**.

## 42. Sensitive Data: Every Extra Copy Is Another Surface to Protect

Data duplication incurs costs invisible in microbenchmarks:

- PII flowing from primary DBs into caches and search indexes.
- Backups/replicas retaining records deleted from the source.
- Event logs storing sensitive fields in plaintext.
- Debug snapshots uploaded to environments lacking source access policies.
- View-reading services holding broader privileges than source permissions allow.

### Principles to Minimize Unneeded Copies

1. **Minimal projections:** include only fields consumers genuinely use.
2. **Enforce authorization at the authoritative boundary:** hiding a field from a DTO is not access control.
3. **Retention and deletion propagation:** define how caches, indexes, logs, and backups purge or mask deleted records.
4. **Encryption / access controls:** protect derived copies alongside source stores.
5. **Auditing / versioned schemas:** prove events applied and deletions propagated within contracted windows.

**Avoiding unnecessary duplication** saves more than RAM and speed; it **cuts operational, sync, authorization, and data-governance surfaces**.

## 43. Calculate Amortization and Peak Memory Before Deciding

Suppose an SoA requires 40 MB payload, and rebuilds hold **two SoA copies** concurrently while readers finish old snapshots. The source already sits at 300 MB RSS—yet `40 MB` is not the whole added cost:

~~~text
Source runtime:            300 MB (measured RSS; not payload alone)
New SoA payload:            40 MB
Old SoA during rebuild:     40 MB
Indexes/queues/metadata:     ? MB
Runtime/fragmentation:       ? MB
Peak under concurrent reads: ? MB
~~~

Never add a full-process RSS figure to raw payload estimates and claim exact final RSS. **Measure high-water RSS/heap/external buffers on the actual workload** against container/device budgets.

### Amortizing Across Multiple Reads

If building takes 20 ms, one AoS read takes 5 ms, and one SoA read takes 2 ms across `K` reads:

\[
T_{\text{AoS}}=5K,\qquad
T_{\text{SoA}}=20+2K.
\]

SoA wins on time when:

\[
20+2K<5K
\Rightarrow K>\frac{20}{3}\approx6.67.
\]

Under this model, **at least 7 reads** are required **assuming zero mutations/maintenance under identical measurement conditions**. Rebuilding every frame for just two reads **never breaks even** under those assumptions.

Add memory and operational gates:

~~~text
Time gate:     savedTime > build + sync overhead.
Memory gate:   measured peak <= allowed peak.
Correctness:   semantic mismatch = 0 within test scope.
Staleness:     view lag <= agreed SLA.
Operations:    recovery/rebuild/rollback are operable.
~~~

No "3x kernel speedup" automatically clears all five gates.

## 44. Practice Exercises

### Exercise 1 — Choosing the Authoritative Source

An app holds `Map<id, Entity>` and an SoA copy. Both the renderer and physics engine mutate the copy they read directly. When `id=7` has `x=5` in the Map and `x=8` in SoA, which wins?

**Guidance:** Layout cannot answer this; you need an **authority/conflict contract**. The clean design uses one mutation API on canonical state while derived SoA has no independent write authority.

### Exercise 2 — Calculating Two-Copy Payload

One million entities use `128 bytes/entity` in canonical object layout (profiled estimate). SoA adds `uint32` ID, `float32` `x`/`y`, and `float32` `vx`/`vy`.

**Answer:** SoA payload per entity is `4 + 4×4 = 20 bytes`, totaling **20 MB** (decimal). Source estimate is **128 MB**. Base dual-copy footprint is **148 MB** before indexes, queues, allocators, GC, and old snapshots—**never call this peak RSS**.

### Exercise 3 — Break-Even

An AoS scan takes 9 ms, SoA takes 4 ms; rebuilding SoA takes 30 ms, plus 10 ms sync overhead in the window. How many reads are needed for SoA to win in the model?

**Answer:**

\[
K(9-4)>30+10
\Rightarrow5K>40
\Rightarrow K>8.
\]

**At least 9 reads** are needed; 8 reads breaks even on time in the model.

### Exercise 4 — Mutations Shrinking Reuse

A cache is read 100 times/minute yet invalidated after **every two reads**. Can one build amortize across 100 reads?

**Answer:** No. Reuses per build are ~2; measure **actual rebuild counts** and the `readsPerVersion` distribution. Computing break-even at `K=100` yields false conclusions.

### Exercise 5 — No-Op Updates

A command calls `setPosition(id=7, x=3)` when `x` is already `3`. Why can rebuilds be skipped, and when is treating it as a no-op forbidden?

**Guidance:** If the contract tracks only state without mandatory side effects, identical state needs no version bump. If commands must emit audit logs or trigger business events, skipping changes semantics.

### Exercise 6 — Is a Stale Snapshot a Bug?

Reader A holds snapshot `v10`, writer creates `v11`, and Reader B reads `v11`. Reader A finishes its query on `v10`.

**Answer:** Potentially **valid** when snapshot consistency applies and Reader A never mixes versions. If the API guarantees every read sees `v11` immediately post-commit, another protocol is required; two concurrent versions alone do not prove a bug.

### Exercise 7 — Swap-Remove

A dense list holds `[id=5, id=8, id=13]`. Delete `id=8` via swap-remove. List every structure that must update.

**Answer:** Move **all component columns** of `id=13` into row 1, update `rowById(13)=1`, pop the last row, and delete `id=8`'s mapping. Update generations, query memberships, and handles if present.

### Exercise 8 — Can We Drop IDs from SoA?

A team says: "SoA only needs `x` and `vx`; the row index is the ID, saving 4 bytes/entity."

**Guidance:** Valid only if another stable mapping guarantees identity and APIs inside that boundary never need persistent IDs. Once sorting, compaction, or swap-remove shifts row indices, that assumption breaks; fixing mappings/correctness can outweigh saving 4 bytes.

### Exercise 9 — Delta vs. Rebuild

A snapshot has 1 million entities and 200 change positions per frame. Is delta sync guaranteed faster than a full rebuild?

**Answer:** Not guaranteed. It cuts copied bytes while adding hash lookups, random writes, and index updates. Measure `T_patch(U)`, `T_rebuild(N)`, structural-change rates, fragmentation, and write access patterns.

### Exercise 10 — Sequence Gaps

A mirror applied event `v20`, then receives `v22`. Should it set `appliedVersion=22` because "only one event is missing"?

**Answer:** No. `v21` could hold a critical mutation. Wait, replay, rebuild, or use a partitioned protocol that proves completeness separately.

### Exercise 11 — Duplicate Delivery

A consumer receives `IncrementBalance(id, +10)` twice with the same event ID. Can it apply both?

**Answer:** No, if business rules specify **one effect per event**. Enforce idempotency/deduplication or transactional checkpoints; never coalesce as last-write-wins.

### Exercise 12 — Partial Update

A three-column mirror writes `x` successfully yet fails updating `active`; version has not bumped. Can readers continue reading the mirror?

**Answer:** No, if the mirror is half-mutated and readers need consistent state. Roll back, use staging copies/atomic publication, transactions, or rebuild from source.

### Exercise 13 — One Version Counter for All Fields

Movement SoA holds only `x`/`vx`, while canonical entities frequently rename or edit metadata. Should every rename rebuild movement SoA?

**Guidance:** Safe yet potentially wasteful. Field-dependency versions can avoid unnecessary rebuilds, provided every change affecting movement reliably bumps the movement version.

### Exercise 14 — End-to-End Instead of Kernel-Only

AoS kernel = 10 ms/tick; SoA kernel = 3 ms/tick, while packing takes 9 ms/tick with zero reuse across ticks. Which is faster in raw time?

**Answer:** AoS **10 ms** beats SoA **12 ms**; the SoA kernel is faster yet the whole tick is slower, before counting GC or output copying.

### Exercise 15 — Zero-Copy Views

An API returns `smallView = hugeArray.subarray(0, 10)` and caches `smallView`. Why can peak memory stay large?

**Guidance:** The view pins the entire `hugeArray` backing buffer. Measure retained memory and copy the 10 elements if views outlive the source buffer.

### Exercise 16 — Schema Migration

A display-only `temperature` field is added. Must it be added to movement SoA?

**Answer:** No, if the movement kernel never reads it; keeping projections narrow shrinks memory, invalidation, and migration work. Expand cleanly later if real consumers require it.

### Exercise 17 — Live Backfill

An indexer backfills snapshot `S` while the DB emits update events. What happens if the indexer starts listening **after** backfill finishes with no log position?

**Guidance:** Mutations committed during backfill can be lost. Pair snapshots with log positions/CDC barriers, catch-up replay, and reconciliation.

### Exercise 18 — Shadow Compare Version Skew

Legacy returns positions at `v10`, candidate returns `v11`, and per-ID diffs appear. Can you immediately blame the candidate?

**Answer:** No. Outputs came from different snapshots. Compare matching versions or use explicit correlation/consistency contracts.

### Exercise 19 — Unbounded Delta Queue Growth

Producer = 80,000 events/s, consumer = 50,000 events/s, averaging 150 bytes payload/event. Over 60 seconds without backpressure or spilling, roughly how much payload backlog builds up?

**Answer:**

\[
(80{,}000-50{,}000)\times150\times60
=270{,}000{,}000\ \text{bytes}
\]

or roughly **270 MB decimal payload**, excluding metadata, retries, and GC. Add queue bounds or switch sync strategies.

### Exercise 20 — Removing Duplication Post-Cutover

A migration moved all reads stably onto SoA, yet the system still builds and updates full AoS projections with zero consumers. What is the final step?

**Guidance:** Confirm rollback/retention windows closed, audit consumers, and **shut down the unused projection builders/writers**. Keep durable schemas independent and monitor memory/latency afterward.

### Exercise 21 — Mutable Source vs. Immutable Snapshot

A writer mutates `snapshot.x[0]` after handing the snapshot to three worker readers. Can it still be called an immutable snapshot?

**Answer:** No. Use fresh snapshots, single-writer discipline, ownership transfer, or synchronization; TypeScript's `Readonly` **does not block runtime mutation** of `TypedArray`s.

### Exercise 22 — Designing a Full Experiment

You must decide whether to keep AoS and SoA simultaneously for a 200,000-entity simulation with 10 scans/frame and 2,000 mutations/frame.

Build a comparison matrix for:

1. AoS only.
2. Rebuilding SoA once per frame.
3. Lazy cache rebuilt on mutations.
4. Batched delta sync.
5. Canonical SoA with on-demand AoS facades.

**Guidance:** Record build/update/read times, peak memory, p95 frame time, bytes copied, version lag, live snapshot count, per-ID correctness, structural-change counts, and ops complexity. Pick the option clearing **correctness, consistency, memory, and latency gates together**, not merely the fastest kernel.

## 45. Checklist Before Retaining Two Representations in Production

1. **Same business data?** What state do both express, and which fields must never be lost?
2. **What is the canonical source?** Clearly define authority and conflict handling.
3. **Are two live copies truly needed?** Could on-demand projections, facades, or one canonical layout suffice?
4. **Can derived data be rebuilt?** Do trusted snapshots/logs and layout-independent versioned schemas exist?
5. **Who holds write authority?** Is there a single mutation API and consistent publication mechanism?
6. **Are identifiers stable?** Are IDs, generations, row indices, and handles kept distinct?
7. **Do all columns share row counts and alignment?** Are invariants intact after sorting, swap-remove, and chunk moves?
8. **What is the consistency contract?** Strong, snapshot, eventual, or bounded staleness; is read-your-writes required?
9. **When do versions increment?** Only after complete commits, never mid-update?
10. **Does lazy invalidation track exact dependencies?** Do unrelated fields trigger needless rebuilds?
11. **Are delta logs complete and ordered?** Are sequence gaps, duplicates, replays, and idempotency handled?
12. **How are mid-update failures handled?** Transactions, staging copies, rollbacks, or rebuilds?
13. **How many concurrent buffers do rebuilds need?** Do old/new snapshots, queues, and reader retention fit within peak memory?
14. **Are read/write costs measured?** `T_read,A`, `T_read,B`, `T_build`, `T_patch`, and real reuse counts?
15. **Are structural changes measured?** Bytes copied, chunk moves, mapping updates, fragmentation?
16. **Measured end-to-end?** Never rely solely on SoA/SIMD kernel speedups.
17. **Tested across mutation rates?** 0%, low, moderate, near-100%, plus hot-key skew?
18. **Are queues and lag bounded?** Backpressure, semantically valid coalescing, and log-truncation recovery?
19. **Tested semantic equality per ID?** Never rely on a single sum or weak checksum.
20. **Checked arithmetic?** Overflow, `float32`/`float64`, summation order, and tolerances published?
21. **Is migration rollback-safe?** Backfills, same-version shadow reads, canaries, cutovers?
22. **Do drift and freshness metrics exist?** Lag, mismatches, missing IDs, rebuild counts, allocations?
23. **Do copies obey access and retention rules?** Which fields sit in search indexes, logs, backups, and caches?
24. **Is there a plan to retire unneeded copies?** Post-cutover, who turns off obsolete updaters, caches, and indexes?

### Decision Rules

A derived view **should be kept** when it has clear consumers, materially accelerates an important workload, keeps memory/update costs acceptable, and verifies/recovers cleanly under its consistency contract.

A derived view **should be removed or made transient** when rarely read, cheap to recompute, costly to sync, frequently stale, or lacking an operational owner.

A derived view **is not ready for cutover** until per-ID equivalence is proven, peak RAM is measured, and partial updates, replays, and rollbacks are handled.

## 46. Summary

- **Two representations of the same state bring no automatic gain.** AoS, SoA, ECS chunks, caches, read models, and search indexes pay off only when they serve concrete read patterns better than their build and sync costs.
- **Pick the source of truth before optimizing layout.** One authoritative path handles writes; other views are rebuildable derivatives governed by explicit consistency contracts.
- **Count the full cost:** read kernels, rebuilds/conversions, incremental patches, index mappings, structural moves, queues, peak memory, snapshot retention, GC, and recovery operations.
- **Break-even formulas are starting points, not final answers:** read counts between invalidations and mutation distributions decide whether a cache pays for itself.
- **Correct sync requires versioning and publication protocols:** an integer `version`, a mutex, or an event queue alone never proves two columns or stores updated atomically and in order.
- **Never confuse row indices with persistent IDs.** Sorting, compaction, and swap-remove shift physical slots; compare and persist by meaningful identities.
- **Avoid duplication via narrow projections, lazy caches, streaming, shared-buffer views, or a single canonical layout**, always weighing aliasing, memory retention, and lookup overhead.
- **Delta sync saves work when changes are sparse**, yet demands ordering, idempotency, backpressure, checkpoints, failure recovery, and reconciliation; for dense churn, sequential rebuilds can win.
- **Migrations need safe exits:** consistent-snapshot backfills, same-version shadow reads, canaries, drift/latency/memory monitoring, and controlled cutovers.
- **The final step is removing useless duplication.** A new architecture is complete only once unconsumed copies and obsolete write paths are safely retired.

**Closing question:** Before keeping AoS and SoA (or a DB and a read model) alive together, can you prove **which is authoritative, how each mutation syncs, how many reads break even, what peak memory looks like, which versions readers observe, and when the old copy gets deleted**?
