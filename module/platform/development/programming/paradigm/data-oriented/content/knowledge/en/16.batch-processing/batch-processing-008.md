# Distributing Batches by Data Group or Operation Type

## Learning Objectives

After this lesson, you can:

- Distinguish **batching**, **grouping**, **partitioning**, and **routing** in a data pipeline.
- Select grouping keys by **tenant, entity, storage shard, data type, or operation type** based on business contracts and access patterns.
- Recognize when homogeneous operations can be batched to optimize execution versus when grouping by operation **breaks ordering or atomicity**.
- Design a batcher bounded by item count, total bytes, and wait time; handle oversized or overly tiny groups.
- Define error policies, retries, idempotency, result publication, work distribution, and load throttling per group.
- Weigh memory locality, AoS/SoA, ECS, chunked processing, and SIMD when grouping data on hot paths.
- Evaluate a batch distribution strategy across correctness, throughput, latency, load skew, and operational cost.

This lesson belongs to the **Batch Processing** chapter of **DATA_ORIENTED_PROGRAMMING**. The module emphasizes explicit contracts, minimal shared mutable state, and separating processing from data models. When dealing with multiple data kinds or operations, deciding which records belong in the same batch is part of **contract design**, not merely a speedup trick.

## 1. Why Not Put Every Record into One Batch?

Suppose a learning platform receives events:

~~~text
1. Tenant A: create enrollment E-01
2. Tenant B: update progress E-90
3. Tenant A: update progress E-01
4. Tenant A: cancel enrollment E-01
5. Tenant B: update progress E-91
~~~

A naive approach gathers any 500 events into one batch and sends it to a worker. That may run, yet it misses key properties of the data:

- Different tenants may reside on different **shards** or security boundaries.
- **Create**, **update**, and **cancel** have different persistence paths and validation rules.
- Events targeting the same enrollment may require **ordering**.
- A huge tenant can monopolize the batch, starving smaller tenants.
- One failing subset need not force retrying unrelated records.

A sound plan answers **which records may travel together, who processes them, in what order, and how outcomes are confirmed**.

### 1.1. Four Easily Confused Terms

| Concept | Question answered | Example |
|---|---|---|
| **Grouping** | Which elements share an attribute? | Group by tenant or operation |
| **Partitioning** | Which disjoint domains split the dataset? | Each entity maps to one key partition |
| **Batching** | How many elements belong in one execution unit? | Up to 200 records or 1 MiB |
| **Routing** | Which processing resource receives the batch? | Shard 2, write worker, compute worker |

These concepts are related but distinct. A partition can split into multiple batches; one worker can serve batches from multiple partitions; a group may exist solely as a reporting projection rather than a storage boundary.

Example flow:

~~~text
Input events
      |
      v
 Validate schema, IDs, permissions, and version
      |
      v
 Group by chosen key
      |
      v
 Split each group into bounded batches
      |
      v
 Route to matching worker/shard
      |
      v
 Execute, confirm, retry, and record outcomes
~~~

Implementation order varies by system—for example, routing first and batching locally inside each worker. What matters is preserving business invariants.

## 2. Start from the Business Contract Before Choosing a Grouping Key

Before writing **groupBy**, determine:

1. **Identity:** what unique ID identifies each event or record?
2. **Relationships:** which records share an entity, tenant, shard, or transaction?
3. **Ordering:** global order, per-entity order, or unordered?
4. **Atomicity:** which operations must succeed or fail together?
5. **Access control:** may data from different tenants share one batch?
6. **Resources:** which operations target the same database, table, endpoint, or kernel?
7. **Bounds:** max items, max bytes, and max wait per batch?
8. **Errors:** are outcomes confirmed per record, per batch, or per group?

Not every system answers identically. A read-only analytics pipeline might group by event type to compute stats; a transactional system must keep operations on the same account strictly ordered.

### 2.1. Three Independent Distribution Axes

**Data axis:** tenant, entity ID, course group, geographic region, or storage shard.

**Operation axis:** create, update, delete, validate, aggregate, export, or matching algorithm kind.

**Operational axis:** priority tier, CPU/GPU resource, memory limit, schema version, or load queue.

A composite grouping key might look like:

~~~text
(tenant_id, storage_partition, operation_type)
~~~

Yet every extra dimension multiplies group count. Many tiny groups struggle to fill batches; overly broad groups hurt locality or break ordering rules. Weigh **grouping granularity** carefully.

## 3. Distributing Batches by Data Group

### 3.1. By Tenant: Security, Quotas, and Ownership Boundaries

In multi-tenant systems, the tenant is often a primary logical boundary. Tenant A's requests may route to one resource pool while Tenant B's route to another.

~~~text
Input
  ├── Tenant A → queue A → worker/shard A
  └── Tenant B → queue B → worker/shard B
~~~

Benefits:

- Simplifies per-tenant quotas, rate limits, and cost tracking.
- Avoids accidentally mixing data across access scopes.
- Keeps caches, connections, or storage warm near active tenant data.

Yet **grouping by tenant does not automatically enforce security**. Still authenticate callers, check boundary permissions, scrub sensitive fields from logs, and prevent cross-tenant access.

If one tenant emits millions of events per minute, prevent it from saturating the worker pool and starving smaller tenants. Use **fairness** policies, quotas, or partitioning.

### 3.2. By Entity: Preserving Update Ordering

Operations on the same entity typically must run in contract order:

~~~text
Enrollment E-01:
  CREATE (seq=1) → UPDATE (seq=2) → DELETE (seq=3)

Enrollment E-02:
  CREATE (seq=1) → UPDATE (seq=2)
~~~

Grouping by **entity_id** lets one worker process a single entity's events sequentially while independent entities run in parallel.

However, **sharing a group key does not automatically enforce ordering**: dispatching two batches for the same entity concurrently to two workers still lets the second finish first. Use per-key ordered queues, single sequential ownership, or version/sequence checks.

When records span multiple entities (like transferring funds between two accounts), a single entity key is insufficient. Transactions, coordination, or partition schemes aligned with cross-entity constraints are required.

### 3.3. By Data Shard: Reducing Cross-Shard Traffic

When databases are sharded, placing same-shard operations in one batch cuts cross-shard connections and hops:

~~~text
Hash/lookup of routing key
     |
     +--> Shard 0: batch [A1, A4, A8]
     +--> Shard 1: batch [B2, B7]
     +--> Shard 2: batch [C3, C5, C6]
~~~

A batch can share one shard connection, transaction, or cache. Still, operations updating multiple shards need coordination; sharding does not make multi-shard writes atomic.

Never use array indices as long-lived shard keys if arrays can sort or compact. Prefer stable logical keys or versioned routing tables.

### 3.4. By Group Key for Aggregation

In analytics, records can group by **course_id** to count enrollments or by **category_id** to sum revenue.

~~~python
from collections import defaultdict

enrollments = [
    {"student_id": "U-01", "course_id": "C-01"},
    {"student_id": "U-02", "course_id": "C-02"},
    {"student_id": "U-03", "course_id": "C-01"},
]

counts = defaultdict(int)
for row in enrollments:
    counts[row["course_id"]] += 1

assert dict(counts) == {"C-01": 2, "C-02": 1}
~~~

This is **grouping for aggregation**, not an I/O batch. Group totals can accumulate across chunks without loading all records for a key into RAM upfront.

## 4. Distributing Batches by Operation Type

Different operations have different costs and interfaces:

- **CREATE:** insert records, check uniqueness and defaults.
- **UPDATE:** modify allowed fields, check versions and existence.
- **DELETE:** remove or mark inactive, handle cascading dependencies.
- **VALIDATE:** verify schema/contract without writing.
- **EXPORT/AGGREGATE:** scan and process bulk data.

Batching identical operations into **homogeneous** batches can:

1. Share prepared statement templates and execution paths.
2. Avoid frequent per-record branch switching.
3. Align data columns with a single compute kernel.
4. Cut API round-trips to target resources.
5. Match worker pools to resource types: CPU, I/O, or GPU.

Example independent pipeline for configuration tasks:

~~~text
Input events
      |
      +--> VALIDATE  → batch checker
      +--> EXPORT    → batch serializer
      +--> AGGREGATE → batch analytics
~~~

When operations are completely independent with no cross-ordering constraints, grouping by operation works well.

### 4.1. Danger: Grouping by Operation Can Invert Business Order

Consider three events for one entity:

~~~text
Ordered input:
  E-01: CREATE
  E-01: UPDATE
  E-01: DELETE
~~~

If all **CREATE**s batch together, all **DELETE**s run next, and **UPDATE**s run last (e.g., due to uneven worker speeds), the system can produce corrupt state or errors updating deleted records.

**Rule:** split operations into independent streams only when the contract permits reordering. When per-entity order is mandatory, preserve the entity sequence and batch only **contiguous runs of the same operation**, or enforce order via versions/states.

### 4.2. Homogeneous Batches Differ from Logical Grouping

For example, 300 UPDATEs may fit one batch SQL statement, yet if they span three shards, splitting by **(shard, UPDATE)** makes more sense.

Conversely, grouping by overly granular keys:

~~~text
(tenant, shard, operation, priority, schema_version, region)
~~~

creates countless groups holding only one or two items. Orchestrating thousands of tiny batches can outweigh homogeneity gains. Measure the group-size distribution.

## 5. Choosing a Distribution Key: Decision Matrix

| Group key | Benefits | Key risks | When to consider |
|---|---|---|---|
| **tenant_id** | Caps load and isolates customers | Large tenants create hot partitions | Multi-tenant quotas or access boundaries |
| **entity_id** | Preserves/validates per-entity order | Many tiny groups | Stateful entity events |
| **storage_shard** | Cuts cross-shard hops | Leaves multi-shard transactions unsolved | Distributed storage |
| **operation_type** | Shares kernels/statements | Can invert same-entity operation order | Independent ops or phased barriers |
| **schema_version** | Safe, uniform decoding | Must maintain multiple handlers | Schemas evolving over time |
| **priority** | Fast-tracks critical paths | Low-priority starvation | Mixed SLA tiers |
| **(tenant, operation)** | Combines isolation and uniformity | Small groups; entity ordering can break | Independent ops or barrier-synced phases |
| **(entity, contiguous operation run)** | Preserves entity order + homogeneous batches | Batches can be small | Order-dependent entity events |

Pick the simplest key satisfying **mandatory invariants**, adding dimensions only when metrics justify them. Never start with an overly wide key just because all fields exist in the record.

## 6. Python Example: Planning Order-Preserving Per-Entity Batches

We represent events as immutable records, separating **routing rules** from **processing logic**. Goals:

- Never mix tenants or entities in one batch.
- Never reorder events of the same entity.
- Keep operations uniform within each batch.
- Stay within event count and estimated byte limits.
- Reject duplicate event IDs rather than silently overwriting.

### 6.1. Defining Data and Contract

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    event_id: str
    tenant_id: str
    entity_id: str
    operation: str
    sequence: int
    payload: str

@dataclass(frozen=True)
class Batch:
    routing_key: tuple[str, str]
    operation: str
    events: tuple[Event, ...]
    estimated_bytes: int

OPERATIONS = frozenset({"CREATE", "UPDATE", "DELETE"})

def estimated_event_bytes(event: Event) -> int:
    # Illustrative only: assumes 128-byte fixed overhead.
    return len(event.payload.encode("utf-8")) + 128
~~~

**estimated_event_bytes** is not an exact network packet measurement: it omits full ID encoding, headers, framing, and metadata. Real systems should cap by **serialized payload size** or conservative estimates checked against final bounds.

### 6.2. Grouping by Key and Preserving Per-Group Order

~~~python
def plan_batches(
    events: list[Event],
    max_items: int,
    max_bytes: int,
) -> tuple[Batch, ...]:
    if max_items <= 0 or max_bytes <= 0:
        raise ValueError("Limits must be positive")

    groups = {}
    event_ids = set()
    last_sequence = {}

    for event in events:
        if (not event.event_id or not event.tenant_id
                or not event.entity_id):
            raise ValueError("Missing ID")
        if event.operation not in OPERATIONS:
            raise ValueError("Unsupported operation")
        if event.event_id in event_ids:
            raise ValueError("Duplicate event ID")
        event_ids.add(event.event_id)

        key = (event.tenant_id, event.entity_id)
        previous = last_sequence.get(key)
        if previous is not None and event.sequence <= previous:
            raise ValueError("Sequence must strictly increase")
        last_sequence[key] = event.sequence

        groups.setdefault(key, []).append(event)

    batches = []
    for key, items in groups.items():
        current = []
        current_op = None
        current_bytes = 0

        for event in items:
            size = estimated_event_bytes(event)
            if size > max_bytes:
                raise ValueError("Single event exceeds batch limit")

            must_flush = current and (
                event.operation != current_op
                or len(current) >= max_items
                or current_bytes + size > max_bytes
            )
            if must_flush:
                batches.append(Batch(
                    key, current_op, tuple(current), current_bytes
                ))
                current = []
                current_bytes = 0

            current_op = event.operation
            current.append(event)
            current_bytes += size

        if current:
            batches.append(Batch(
                key, current_op, tuple(current), current_bytes
            ))

    return tuple(batches)
~~~

Inputs are iterated in arrival order; in Python 3.7+, dictionary insertion order is preserved. Thus events within each group enter the planner in original encounter order without sorting.

**Explicit limitations:**

- Checks that `sequence` **increases** within provided data, not that it is gapless. If missing sequence numbers must be caught, check against known prior versions.
- Does not know whether an event already ran in a prior call; cross-batch deduplication still requires persistent idempotency state.
- Collecting all groups into a dict uses **O(N)** memory. Infinite streams need bounded partition queues flushed incrementally.
- The planner orders *within* a batch group, while execution workers must still preserve **order across consecutive batches of the same key**.
- If the contract requires **global ordering across keys**, this grouping scheme does not satisfy it and must not be treated as if it did.

### 6.3. Testing with Sample Data

~~~python
events = [
    Event("EV-1", "T-A", "E-01", "CREATE", 1, "{}"),
    Event("EV-2", "T-B", "E-99", "UPDATE", 7, '{"p":1}'),
    Event("EV-3", "T-A", "E-01", "UPDATE", 2, '{"p":2}'),
    Event("EV-4", "T-A", "E-01", "UPDATE", 3, '{"p":3}'),
    Event("EV-5", "T-B", "E-99", "UPDATE", 8, '{"p":4}'),
    Event("EV-6", "T-A", "E-01", "DELETE", 4, "{}"),
]

batches = plan_batches(events, max_items=2, max_bytes=500)
for batch in batches:
    print(batch.routing_key, batch.operation,
          [e.event_id for e in batch.events])
~~~

Output ordered by first group encounter:

~~~text
('T-A', 'E-01') CREATE ['EV-1']
('T-A', 'E-01') UPDATE ['EV-3', 'EV-4']
('T-A', 'E-01') DELETE ['EV-6']
('T-B', 'E-99') UPDATE ['EV-2', 'EV-5']
~~~

Group **T-A/E-01** must execute in CREATE → UPDATE → DELETE order. Group **T-B/E-99** can run independently absent cross-group constraints.

Here **max_items=2** lets both UPDATEs for the same entity share one batch. Had we grouped globally by operation and run groups arbitrarily, that order could break.

## 7. Routing Batches to Workers or Shards

Once batches are formed, pick an execution target. At least two strategies exist.

### 7.1. Explicit Routing Table

~~~text
(tenant_id, entity_id) → partition_id
partition_id           → worker/shard
~~~

Routing tables help when tenants or shards migrate for operational reasons. They need versioning or atomic handoff protocols to prevent sending two batches of the same entity to unsynchronized destinations during rebalancing.

### 7.2. Stable Hashing to Pick Partitions

Illustrative Python standard-library example:

~~~python
import hashlib

def partition_for(
    tenant_id: str,
    entity_id: str,
    partition_count: int,
) -> int:
    if partition_count <= 0:
        raise ValueError("partition_count must be positive")

    key = (
        str(len(tenant_id)) + ":" + tenant_id
        + str(len(entity_id)) + ":" + entity_id
    )
    digest = hashlib.blake2b(
        key.encode("utf-8"), digest_size=8
    ).digest()
    value = int.from_bytes(digest, byteorder="big")
    return value % partition_count

assert 0 <= partition_for("T-A", "E-01", 8) < 8
~~~

This hash is **deterministic given identical input, algorithm, and partition count**. It solely assigns partitions—it is **not cryptographic authorization or access control**.

Never use Python's built-in **hash()** for persistent cross-process routing when reproducibility is needed, since hash randomization varies across runs.

**Rebalancing note:** with modulo arithmetic, changing `partition_count` from 8 to 9 remaps many keys. When ordered events are in flight, use a controlled drain/handoff protocol—via routing tables, consistent hashing, or versioned partition handoffs—rather than changing partition counts mid-flight and expecting order to survive.

### 7.3. Preserving Order at the Execution Target

One worker can receive multiple batches for the same key. To prevent reordering:

- Use ordered per-partition/per-key queues.
- Disallow concurrent execution of two batches sharing the same key when prohibited.
- Or validate **expected version/sequence** to reject, defer, or reorder late operations.
- Persist checkpoints tracking the last confirmed event.

Correct key routing helps, yet **does not replace** these target-side safeguards.

## 8. Hot Partitions, Load Skew, and Oversized Groups

Suppose 90% of events come from one giant tenant. Routing by `tenant_id` with one worker per tenant overloads one worker while others sit idle.

This is **data skew** or a **hot partition**.

~~~text
Worker 0: Big tenant     [####################] 90%
Worker 1: Small tenant   [#]                     4%
Worker 2: Small tenant   [#]                     3%
Worker 3: Small tenant   [#]                     3%
~~~

Mitigations depend on invariants:

1. **Sub-partition large tenants by `entity_id`** when entities are independent.
2. Use finer sub-partitions preserving order per smaller key.
3. Let workers pull from multiple partitions as capacity frees up.
4. Isolate dedicated resources/quotas for heavy tenants to protect smaller ones.
5. Aggregate locally and merge when operations permit.

Yet if every operation for the giant tenant demands **strict global ordering**, it cannot split arbitrarily without changing semantics. Either build a dedicated ordering point or revisit business requirements.

### 8.1. Tiny Groups Are Also Expensive

Conversely, grouping on too many attributes generates thousands of 1–2 item batches:

- High per-element scheduling and request overhead.
- Many buffers and timers to manage.
- Poor cache and connection reuse.
- Low-rate groups wait out timeouts before flushing.

Avoid this using coarser **routing partitions** where many independent keys share a queue. Still ensure any physical batch satisfies access control, ordering, and target limits.

## 9. Batch Bounds and Flushing Mechanisms

Usually multiple flush triggers work together:

~~~text
Flush a group when the first condition triggers:
  200 events accumulated
  OR 1 MiB payload
  OR oldest event waited 100 ms
  OR session/transaction close requested
~~~

These numbers are examples, not universal defaults.

### 9.1. Why Bound by Bytes?

Two 200-item batches can differ by orders of magnitude in bytes when payloads hold names, descriptions, or blobs. Count-only bounds risk oversized requests or OOMs.

### 9.2. Why Bound by Time?

Low-traffic groups may never hit 200 events. Without a timeout, callers wait indefinitely. Timeouts cap accumulation delay.

### 9.3. Cost Trade-Off Between Large and Small Batches

Simple model:

\[
T \approx N t + \left\lceil\frac{N}{B}\right\rceil c
       + T_{\mathrm{queue}} + T_{\mathrm{retry}},
\]

where:

- **N**: element count.
- **t**: useful work per element.
- **B**: batch size.
- **c**: fixed cost per batch.
- **T_queue**: batching/scheduling wait.
- **T_retry**: rework on failures.

Increasing B reduces the **c** term while potentially raising wait times, memory, and retry scope. Measure **throughput, p95/p99 latency, peak buffer bytes, and transaction duration**, not just request counts.

### 9.4. Producer Faster Than Consumer

If ingress emits 30,000 events/s while the target handles 10,000 events/s, queues swell by 20,000 events/s unless throttled.

**Backpressure** must specify:

- Queue limits by item count and bytes.
- When full: slow producer, reject, spill to disk, or drop per contract?
- Fair sharing across tenants/priorities?
- Does one overloaded group stall unrelated groups?

Increasing batch size alone cannot cure a capacity deficit when target resources are saturated.

## 10. Transactions and Consistency at Group Boundaries

A grouping unit is not automatically a transaction unit.

Examples:

- A batch of 500 independent UPDATEs may return **partial success**.
- A group of three changes preserving one valid order may require **all-or-nothing**.
- Writes spanning two shards do not become atomic just by sharing one batch.

### 10.1. Partial Success

An API might return:

~~~json
{
  "batchId": "B-204",
  "results": [
    {"eventId": "EV-21", "status": "ok"},
    {"eventId": "EV-22", "status": "invalid"},
    {"eventId": "EV-23", "status": "ok"}
  ]
}
~~~

Senders can retry failed items, distinguishing **permanent** errors (bad schema, forbidden, invalid ID) from **transient** errors (timeouts, throttling).

### 10.2. All-or-Nothing

If an entire batch must commit together, the underlying store or execution engine must genuinely support transactions/rollbacks across that scope. Grouping by entity or operation never creates transactions by itself.

Transactions spanning shards require distributed transaction protocols, orchestration sagas, or compensating actions per contract—never pretend a grouping key makes multi-shard writes atomic.

### 10.3. Publishing a Complete Data Revision

In memory, construct a batched revision inside single-worker ownership:

~~~text
Version R
    |
    v
Validate → group → transform in owned buffers
    |
    v
Check invariants / group consistency
    |
    v
Publish version R+1
~~~

With multiple readers, publishing and retiring old versions require proper synchronization. An **unmodifiable view** over a mutating source is not a consistent snapshot.

## 11. Retries, Idempotency, and Duplicate Handling

Suppose a 100-event batch is sent and the connection drops before response arrival. The server may have processed 70 events.

Resending the entire batch without operation identifiers risks duplicating side effects.

Contracts usually require:

1. Stable **`event_id`** or idempotency key.
2. Persisted execution results keyed by ID for an appropriate window.
3. Status lookup for uncertain events.
4. Per-key ordering when operations depend on prior state.
5. Bounded retries with backoff to prevent overload.
6. Handling for unprocessable events, such as a **dead-letter queue** with security and retention rules.

### 11.1. Idempotency Is Not Exactly-Once Delivery

Messages may deliver multiple times. **Idempotency** ensures re-running the same operation produces no extra unintended state changes.

Setting status to `active` is typically idempotent for a matching version; adding `100` reward points is not idempotent without deduplication keys and stored execution state.

Never assume networks or queues provide end-to-end "exactly-once" by magic. Define commit points, transactions, and dedup storage explicitly.

### 11.2. Retrying at Which Granularity?

- **Per-item retry:** when the API reports per-item outcomes and items are independent.
- **Batch retry:** when batches are atomic or must resend intact; requires deduplication.
- **Per-key retry:** when ordering prevents skipping past a failing event.

If E-01/seq=2 fails transiently, never advance E-01/seq=3 as if seq=2 succeeded when strict ordering applies. Block key E-01 specifically without stalling unrelated keys.

## 12. Guaranteeing Ordering and Fairness

### 12.1. Global Ordering vs. Per-Key Ordering

**Global ordering** forces all events through one sequence, limiting parallelism.

**Per-key ordering** serializes only events for the same entity or account; distinct keys run concurrently.

If business rules do not need global order, avoid global barriers that crush throughput.

### 12.2. Head-of-Line Blocking

When a slow batch sits at the front of a shared queue, unrelated independent groups wait behind it: **head-of-line blocking**.

Mitigations:

- Dedicated queues or partitions for hot groups.
- Worker pools processing independent keys concurrently.
- Bounding work pulled per group on each turn.
- Round-robin or weighted fair scheduling across tenants/priorities.

Never reorder *within* the same key if prohibited by contract.

### 12.3. Fairness Policies

Schedulers may use **round-robin** so groups take turns, or **weighted fair queueing** so high-priority groups receive higher shares.

Pair schedulers with bounds on queue depth, oldest event age, and max wait time. Never maximize aggregate throughput at the expense of starving small tenants.

## 13. Relationship to AoS, SoA, ECS, and SIMD

Batch distribution by **operation type** connects directly to memory layout.

### 13.1. AoS: Convenient for Full-Record Work

~~~cpp
struct Entity {
    float x, y;
    float vx, vy;
    int id;
    int health;
};

std::vector<Entity> entities;
~~~

**AoS (Array of Structures)** works well when an operation accesses most fields of an entity. A C++ `std::vector` of structs already stores records contiguously; not every AoS allocates heap objects per entity.

### 13.2. SoA: Grouping by Fields Needed per Kernel

~~~cpp
struct Motion {
    std::vector<float> x, y, vx, vy;
};

void advance(Motion& m, float dt) {
    for (std::size_t i = 0; i < m.x.size(); ++i) {
        m.x[i] += m.vx[i] * dt;
        m.y[i] += m.vy[i] * dt;
    }
}
~~~

Here **SoA (Structure of Arrays)** separates numeric motion columns from IDs or render fields. Execution contracts must confirm equal column lengths beforehand; the snippet assumes producers enforce that invariant.

With multiple operation kinds, homogeneous batches help:

~~~text
MOVE batch   → Position + Velocity → motion kernel
DAMAGE batch → Health + Damage     → health kernel
RENDER batch → Position + Sprite   → render kernel
~~~

Grouping by kernel avoids loading unused fields and promotes uniform loops. Yet if MOVE and DAMAGE on the same entity have temporal or cross-effect dependencies, never reorder phases arbitrarily.

### 13.3. ECS: Routing by Component Archetype

In **Entity-Component-System (ECS)**:

- Entity is typically an ID.
- Component holds data.
- System transforms entities possessing matching components.

An archetype/chunk ECS groups entities with matching component sets so MovementSystem sweeps Position + Velocity chunks sequentially:

~~~text
Archetype Position + Velocity
    |
    +--> Chunk 0: Position[] + Velocity[]
    +--> Chunk 1: Position[] + Velocity[]

Archetype Position + Velocity + Health
    |
    +--> Chunk 2: Position[] + Velocity[] + Health[]
~~~

This distributes data by **structural homogeneity**. Adding or removing components moves entities across archetypes/chunks, incurring copy overhead and `ID → position` updates.

### 13.4. SIMD Is Not Automatic from Batching

**SIMD** executes one instruction across multiple lanes. Homogeneous batches and contiguous numeric arrays favor vectorization, yet:

- Heterogeneous branching hinders vectorization.
- Datasets that are too small fail to amortize setup.
- Random access or pointer chasing bottlenecks throughput.
- When RAM bandwidth saturates, faster math yields minimal total gain.

Never route into homogeneous batches chasing SIMD if grouping, layout conversion, and reassembly cost more than measured gains.

## 14. Designing Multi-Stage Pipelines

Real systems often combine strategies across stages:

~~~text
                          +---------------------+
Input events ------------>| Parse & validate    |
                          +----------+----------+
                                     |
                                     v
                           Route by tenant/key
                                     |
                 +-------------------+-------------------+
                 |                                       |
             Partition A                             Partition B
                 |                                       |
       Keep per-key order                      Keep per-key order
                 |                                       |
       Build bounded batches                    Build bounded batches
                 |                                       |
      Homogeneous operation runs              Independent event groups
                 |                                       |
           Writer workers                         CPU workers
                 |                                       |
                 +-------------------+-------------------+
                                     |
                             Result / checkpoint
~~~

This keeps per-key ordering at the partition level while exploiting homogeneous batches where safe. Every layer needs a contract:

- **Parser:** which schemas/versions are accepted?
- **Router:** which key and routing version determine partitions?
- **Batcher:** item/byte/time bounds and flush rules?
- **Worker:** must same-key batches run sequentially?
- **Writer:** partial success or atomic transactions?
- **Checkpoint:** when is an event officially complete?

### 14.1. Routing by Resource Type

Not every operation belongs on the same worker:

| Work type | Candidate execution path | What to measure |
|---|---|---|
| Bulk writes on one shard | Batch database writer | Round-trips, transaction time, locks |
| Homogeneous numeric compute | CPU/SIMD or GPU kernel | Throughput, bytes/s, copy cost |
| Large file export | Chunk serializer and I/O stream | Peak buffers, I/O time, backpressure |
| Complex schema checks | CPU validation workers | CPU time, per-record errors |
| Entity state updates | Keyed ordered queue | Per-key lag, ordering, retries |

GPUs execute homogeneous kernels fast yet pay CPU–GPU transfer overhead; small batches can run slower on GPU than CPU. Choose based on measured end-to-end totals.

## 15. Measuring Batch Distribution Quality

High throughput alongside growing backlogs or data corruption is a failed design. Measure at minimum:

**Performance:**

- Events/s, bytes/s, batches/s.
- Batch processing time and pre-flush wait time.
- End-to-end latency p50, p95, p99.
- Setup/request/transaction overhead avoided.
- CPU, GC, peak memory, cache misses, and bandwidth where supported.

**Group distribution:**

- Active group count.
- Mean, median, p95 batch sizes; percentage of 1-item batches.
- Partition size skew and hottest group.
- Oldest event age and backlog per tenant/priority.
- Idle vs. overloaded worker ratio.

**Correctness and reliability:**

- Duplicate, late, or sequence-gap event counts.
- Partial failure, retry, and dead-letter rates.
- Transaction rollbacks and lock-hold times.
- Wrong-outcome rates from version mixing or reordering.
- Misrouted shards or routing-version mismatches.

### 15.1. A Fair Comparison Experiment

Given the same event stream, compare:

1. One shared FIFO queue, count-based batching.
2. Grouped by tenant, identical batch bounds.
3. Grouped by entity when order is required.
4. Grouped by operation within verified independent scopes.

Hold **processing logic, data, resources, and error policies** as constant as possible. Verify identical business outcomes before comparing speed. Any variant violating mandatory ordering is disqualified, not "faster."

## 16. Common Mistakes

### 16.1. Grouping by Operation and Inverting Create/Update/Delete

With dependent entity steps, splitting CREATE and DELETE into separate queues corrupts state. Enforce per-key ordering or phase barriers where required.

### 16.2. Batching Multiple Tenants Without Authorization Checks

Grouping by tenant ID does not replace authentication/authorization. Validate data scope at read and write boundaries, especially when reusing workers or buffers.

### 16.3. Too Many Fields in the Grouping Key

Overly fine keys fragment traffic into tiny batches with high setup and scheduling overhead. Measure group fragmentation before adding dimensions.

### 16.4. Non-Deterministic Process Hashing for Routing

Language default hashes may vary across runs. Use specified routing algorithms, partition counts, and versions to support safe rebalancing.

### 16.5. Changing Partition Counts While Old Batches Are Running

Keys can migrate to new workers before old workers finish. When per-key order matters, coordinate ownership handoff and checkpoints.

### 16.6. Huge Batches Without Byte Caps

Long payloads overflow buffers or breach request caps even at low record counts. Bound by bytes and time too.

### 16.7. Retrying Whole Batches Without Deduplication

Timeouts do not prove failure of every element. Use event IDs, idempotency, and per-element status queries.

### 16.8. Assuming Homogeneous Batches Mean Good Memory Layout

A list of 1,000 pointers to scattered objects still causes random memory access. For numeric hot paths, consider SoA/chunks and measure conversion cost.

### 16.9. Measuring Average Throughput Alone

One hot partition can lag badly while aggregate throughput looks great. Track lag, p99, and per-group fairness.

## 17. Distribution Strategy Selection Workflow

When designing a new pipeline, follow this sequence:

1. **Write business invariants:** keys, versions, ordering, transactions.
2. **Profile input distributions:** tenants, entities, operations, payload sizes.
3. **Pick the safest grouping key:** typically matching mandatory ownership/ordering boundaries.
4. **Pick batch units:** item count, byte cap, timeout.
5. **Select workers and target resources:** based on shards, compute types, and quotas.
6. **Design error policies:** partial/atomic, retries, idempotency, checkpoints.
7. **Handle hot partitions:** fairness, sub-partitioning, worker allocation.
8. **Optimize layouts:** AoS/SoA/chunks where homogeneous processing benefits.
9. **Test semantics:** ordering, duplicates/losses, shard moves, mid-batch errors.
10. **Benchmark end-to-end:** measure grouping, transfer, execution, retries, and latency.

Do not over-optimize routing when the real bottleneck sits in the database or network. Good distribution sends the right data to the right handler, yet end-to-end pipeline behavior dictates real performance.

## 18. Applied Exercises

### Exercise 1. Choosing a Grouping Key for a Learning Platform

A multi-tenant platform updates learner progress. Updates for the same learner must stay ordered, while distinct learners are independent.

**Question:** Which routing key should be chosen? What can parallelize?

**Hint:** Use composite key **(tenant_id, student_id)** for ordering domains; distinct students parallelize. Workers/queues must preserve same-key order.

### Exercise 2. Catching an Operation-Grouping Bug

Events arrive as CREATE(E-1), UPDATE(E-1), DELETE(E-1). A system sends all UPDATEs to its fastest worker while CREATE sits in a slow queue.

**Question:** What can go wrong, and how do you fix it?

**Hint:** UPDATE running before CREATE fails or produces invalid state. Keep per-entity ordering, enforce sequence/version checks, or barrier-sync dependent steps.

### Exercise 3. Count and Byte Bounds

Batches allow up to 100 records and 256 KiB. There are 40 records, each 10 KiB serialized.

**Question:** Without splitting records, what is the minimum number of batches needed?

**Answer:** Total 400 KiB; each batch holds at most 25 records under the 256 KiB cap. At least **2 batches** (25 and 15) are needed, accounting also for framing overhead if limits cover the entire request.

### Exercise 4. Analyzing Load Skew

Four workers exist; Tenant A sends 90% of events. Each tenant routes exclusively to one worker.

**Question:** Why won't adding more workers cut latency for A? Propose a safe split.

**Hint:** A is a hot partition. Sub-partition by entity within Tenant A if entities are independent while preserving per-entity order.

### Exercise 5. Distinguishing Transactions from Batches

A 100-write batch commits 60 writes before failing, returning HTTP 500.

**Question:** Can you assume the entire batch rolled back? What information is needed?

**Hint:** No. Check atomicity contract and per-item outcomes; use IDs to reconcile, retry safely, and use transactions if all-or-nothing is mandatory.

### Exercise 6. Changing Partition Count

A system hashes keys modulo 8. After scaling to 9 partitions, the same entity routes to a new partition while old batches still run.

**Question:** Risks and fix?

**Hint:** Order can invert. Use routing versions, drain/handoff keys, checkpoints, and controlled rebalancing.

### Exercise 7. Homogeneous Batches and SoA

MovementSystem needs only Position and Velocity across one million entities. Another system updates Health.

**Question:** Why does grouping by system/component help over mixing all operation types? When can phase splitting be wrong?

**Hint:** Homogeneous batches leverage contiguous numeric arrays and avoid cold fields, yet cross-dependent phases cannot reorder arbitrarily.

### Exercise 8. Backpressure

A source emits 30,000 events/s while consumers process 10,000 events/s. The queue is unbounded.

**Question:** How big does the backlog grow in 60 seconds? Give two throttling strategies.

**Answer:** Grows by **1,200,000 events** at steady rates. Bound the queue and throttle producers, or spill durably / scale capacity; never drop data when forbidden.

### Exercise 9. Designing Ordered Retries

E-1 seq=7 fails transiently while seq=8 is already queued; E-2 has independent events.

**Question:** Should all groups stall when E-1 fails?

**Hint:** If ordering is per-entity, pause/retry within E-1's key while letting E-2 continue. Pair with idempotency, bounded retries, and persistent-error policies.

### Exercise 10. Minimalist Grouping Keys

A team routes by `(tenant, region, shard, operation, priority, schema_version)`. Most batches hold just one element.

**Question:** What should you measure and adjust?

**Hint:** Measure group counts, batch sizes, queue ages, and truly mandatory constraints. Collapse optional dimensions; split only when access, ordering, schema, or resource needs demand it.

### Exercise 11. Whole-Set vs. Per-Chunk Grouping

A system computes per-SKU revenue across millions of lines by summing per chunk and merging by SKU.

**Question:** How do the logical unit and execution unit differ?

**Hint:** Revenue per SKU is logically whole-set per SKU; execution uses chunks/batches and reductions. Preserve exact SKU keys when merging.

### Exercise 12. Designing Invariant Tests

Propose a minimal test suite for a batch router grouping by `(tenant_id, entity_id)` with uniform operations and ordering preserved.

**Hint:** Verify no cross-tenant/entity mixing; every event appears once; per-key sequences stay ordered; batches obey item/byte limits; operations within a batch match; oversized events fail; retries create no duplicate side effects; routing version shifts preserve order during key handoff.

## Summary

**Distributing batches by data group or operation type** shapes both **data semantics** and **execution cost**. Grouping by tenant, entity, or shard clarifies ownership, ordering domains, and storage affinity; grouping by operation leverages homogeneous kernels and statements. Poor grouping, however, can invert ordering, fracture transactions, overload hot partitions, or spawn excessive tiny batches.

In **DATA_ORIENTED_PROGRAMMING**, start with contracts covering IDs, ordering, atomicity, write ownership, and retries. Pick distribution keys, cap batches by count/bytes/time, enforce backpressure, and isolate hot fields for AoS/SoA, ECS, or SIMD where beneficial. **Correctness is the prerequisite; performance must be confirmed by end-to-end measurements across realistic load distributions.**
