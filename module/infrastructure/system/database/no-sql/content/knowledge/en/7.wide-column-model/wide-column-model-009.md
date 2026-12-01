# Conditional Updates, Counters, and Atomicity Scopes Across Systems

In the **wide-column** model, data is organized by row key or partition key to support distributed access. Apache Cassandra, Apache HBase, and Google Cloud Bigtable all provide ways to update contended data, yet **their atomicity guarantees, conditional syntax, and counting mechanisms differ**.

Suppose only one unit of a product remains in stock. Two requests read the same value `available = 1`, both decide to sell one unit, and both write `available = 0`. The final stored data looks valid, yet the system confirmed two orders. Another bug happens when two requests both increment view count from 100 to 101: if each reads and writes back independently, one increment is lost.

Conditional updates and counters were designed to solve specific types of contention. However, **an atomic increment is not synonymous with counting exactly once when requests are retried**, and **a single-row transaction is not synonymous with a multi-row transaction**.

This lesson moves from accurately understanding atomicity to examples in Cassandra/CQL, HBase, and Bigtable, along with design decisions for inventory, analytics, orders, reservations, and multi-entity workflows. Examples must be adapted to the actual database version and driver; pseudocode is clearly marked so it is not confused with runnable APIs.

## 1. Distinguishing Atomicity, Isolation, Consistency, and Idempotency

An operation is **atomic** when it is applied completely or not applied at all within the system's guaranteed scope. For example, if changing `status` and `version` on **a single row** is atomic, a reader under committed visibility guarantees should never observe the row with only `status` changed while `version` has not changed.

**Isolation** concerns how concurrent operations interact. An atomic update does not by itself protect an entire "read → check → compute → write" sequence executed across separate requests. Other requests can interleave between the read and write steps.

**Consistency** carries multiple meanings: business rules such as "never oversell inventory"; replica read/write consistency levels; or stronger properties like linearizability of an operation. Always clarify which meaning is intended rather than vaguely saying "database strong consistency."

**Idempotency** means retrying a request produces the same business effect as executing it once. Setting a fixed value can be idempotent with respect to final state, whereas `counter = counter + 1` is not. An increment executed twice increments twice, even if each increment itself is atomic.

| Question | Property to Examine |
|---|---|
| Will two processes deducting the same item oversell? | Conditional write + isolation on the protected entity |
| Do `status` and `version` change together? | Supported row/partition-level atomicity |
| If a write succeeds and the response is lost, does retrying double-write? | Idempotency and ability to verify outcome |
| Have other replicas seen the new value yet? | Read/write consistency and replication semantics |
| Do order and inventory updates on two keys commit together? | Transaction scope or cross-entity coordination |
| How much do views increase under concurrent requests? | Atomic increments and duplicate-counting prevention |

A wide-column database does not automatically guarantee all of these properties merely because it has an "update" API.

## 2. Classic Trap: Application-Side Read-Modify-Write

Initial inventory:

~~~text
item = SKU-01
available = 1
version = 7
~~~

Two workers execute concurrently:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Database
    A->>DB: Read available=1
    B->>DB: Read available=1
    DB-->>A: 1
    DB-->>B: 1
    A->>DB: Write available=0
    B->>DB: Write available=0
    DB-->>A: Success
    DB-->>B: Success
~~~

Final inventory reads `0`, yet **two orders were confirmed**. Reading valid data at time T does not guarantee that data remains valid at write time T+1.

The solution is a conditional update, such as:

~~~text
IF version == 7
THEN SET available = 0, version = 8
ELSE return CONFLICT
~~~

If the database executes the check and write atomically within an appropriate scope, one worker wins. The other worker sees the condition no longer holds; it must re-read or reject rather than blindly overwriting based on stale data.

Key point: **the condition must reflect the invariant being protected**. If every writer updating `available` increments `version`, a version check detects contention. If any writer modifies `available` without incrementing `version`, the entire versioning contract breaks down.

## 3. Three Families of Mechanisms in Wide-Column Systems

| System | Typical Unit of Operation | Conditional Update | Counter / Increment | Boundary to Remember |
|---|---|---|---|---|
| **Apache Cassandra** | CQL row in a partition identified by partition key | `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...` via lightweight transactions (LWT) | `counter` column type, add/subtract | LWT carries consensus cost; do not assume general cross-partition transactions |
| **Apache HBase** | Row by row key, cells within column families | `CheckAndMutate` and eligible row mutations | `Increment`, `incrementColumnValue` | Atomicity is primarily scoped to **a single row** |
| **Google Cloud Bigtable** | Row by row key, family, qualifier, and timestamp | `CheckAndMutateRow` | `ReadModifyWriteRow` with increment | Atomic single-row API operations; no automatic multi-row transactions |

Cassandra uses a CQL and partition model; HBase/Bigtable use row keys and timestamp-versioned cells. Hence, "wide-column" describes a family of storage solutions, **not a universal transaction standard**.

## 4. Cassandra: Conditional Record Creation with LWT

Using an illustrative inventory table:

~~~sql
CREATE TABLE inventory_by_item (
    tenant_id text,
    item_id text,
    available int,
    version bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, item_id))
);
~~~

In this table, `(tenant_id, item_id)` is a composite partition key. One pair pinpoints the exact row to update. This is a learning model, not automatically the best partitioning scheme for every search need.

To create a new row only if it does not yet exist:

~~~sql
INSERT INTO inventory_by_item (
    tenant_id, item_id, available, version, updated_at
)
VALUES (
    'shop-17', 'SKU-01', 12, 0, toTimestamp(now())
)
IF NOT EXISTS;
~~~

Cassandra uses a **lightweight transaction (LWT)** for conditional inserts/updates. The result typically includes an `[applied]` field: if `true`, the condition held and the mutation applied; if `false`, the condition failed. That is a normal contention outcome, not necessarily a database error.

If using a standard `INSERT` on an existing key, understand Cassandra's overwrite semantics; never rely on it to prevent duplicate entity creation.

## 5. Cassandra: Versioned Updates with `IF`

Suppose we read:

~~~text
tenant_id = shop-17
item_id = SKU-01
available = 12
version = 7
~~~

The application wants to deduct one unit, computing `available = 11` and `version = 8`:

~~~sql
UPDATE inventory_by_item
SET available = 11,
    version = 8,
    updated_at = toTimestamp(now())
WHERE tenant_id = 'shop-17'
  AND item_id = 'SKU-01'
IF version = 7;
~~~

Two business outcomes exist:

- **`[applied] = true`:** the row still had version 7 and the update was applied.
- **`[applied] = false`:** the expected state no longer holds; the request must re-read data or return a conflict error.

Processing flow:

1. Read `available` and `version`.
2. If requested quantity exceeds `available`, reject.
3. Compute the new value and next version.
4. Send a single conditional update—do not split the version check and write into two operations.
5. If applied, finish the inventory step.
6. If the condition fails, re-read and retry within a cap or return conflict.

~~~text
function reserve(itemId, quantity):
    repeat up to MAX_ATTEMPTS:
        row = read(itemId)
        if row.available < quantity:
            return OUT_OF_STOCK

        applied = compareAndSet(
            itemId = itemId,
            expectedVersion = row.version,
            nextAvailable = row.available - quantity,
            nextVersion = row.version + 1
        )

        if applied:
            return RESERVED

    return RETRYABLE_CONFLICT
~~~

This is **algorithmic pseudocode**, not a complete driver API. Use `MAX_ATTEMPTS` and suitable backoff to prevent many workers from spinning endlessly on a hot row.

### 5.1. State Machines Also Need CAS

For example, an order may only transition from `PENDING` to `PAID`:

~~~sql
CREATE TABLE order_status_by_id (
    tenant_id text,
    order_id text,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);

UPDATE order_status_by_id
SET status = 'PAID',
    version = 2
WHERE tenant_id = 'shop-17'
  AND order_id = 'ORD-7008'
IF status = 'PENDING'
   AND version = 1;
~~~

Concurrent payment and cancellation requests both starting from `PENDING` must not both succeed. Checking status and version turns the state transition into a guarded operation.

Yet a successful update on the order row **does not prove** the external payment gateway processed funds exactly once. Cross-service workflows need idempotency, business state tracking, and reconciliation.

## 6. Costs and Limits of LWT

LWT relies on consensus for conditional updates. Consequently:

- LWT typically incurs **multiple round trips** and higher latency than standard CQL writes.
- Many requests contending on the same key increase retries and latency.
- Drivers/clusters must configure the right **consistency level** and **serial consistency** for the use case.
- A timeout does not prove the operation did not apply; the client may lose the response after state already changed.
- Other writers updating the same row must obey the version/condition protocol; plain writes slipping in can break invariants the program relies on.

### 6.1. LWT Is Not a Transaction Across Arbitrary Partitions

LWT handles conditional updates within Cassandra's supported scope. It does not automatically combine these actions into a general ACID transaction:

~~~text
Deduct stock SKU-01        -> item partition
Create order ORD-7008      -> order partition
Record payment transaction -> external service
Publish event              -> broker
~~~

If one step succeeds and another fails, you need a workflow with intermediate states, controlled retries, or compensation. If strict multi-entity ACID transactions are central, another storage engine may be needed for that business domain.

### 6.2. Cassandra `BATCH` Is Not Equivalent to SQL Transactions

Cassandra supports `BEGIN BATCH ... APPLY BATCH`, yet you must not assume a multi-partition batch provides **general isolation and rollback like relational transactions**.

- Logged batches have specific eventual-execution and recovery guarantees; they do not mean every reader observes all partitions changing simultaneously.
- Multi-partition batches increase coordinator load; they are not a default bulk-load speedup tool.
- Conditional batches carry statement and partition-scope restrictions; verify against your actual Cassandra version.
- Never use batches as a substitute for business workflow design when a change spans multiple rows.

For any critical invariant, ask precisely **which row or partition each operation protects**, rather than relying on the word "batch."

## 7. Cassandra Counters: Syntax and Limits

Cassandra provides a `counter` type for additive/subtractive metrics:

~~~sql
CREATE TABLE article_views (
    article_id text PRIMARY KEY,
    views counter
);
~~~

Incrementing a view:

~~~sql
UPDATE article_views
SET views = views + 1
WHERE article_id = 'article-101';
~~~

Decrementing by one:

~~~sql
UPDATE article_views
SET views = views - 1
WHERE article_id = 'article-101';
~~~

This is a specialized counter operation, not a regular `int` column that can be read and assigned freely.

| Characteristic | Design Consequence |
|---|---|
| `counter` uses addition/subtraction | Cannot arbitrarily run `SET views = 100` like a normal value |
| Counter tables follow special schema rules | Cannot mix counter columns and non-key regular data columns in the same table |
| Counters do not support LWT `IF` like normal columns | Do not use counters for complex conditional state CAS |
| Counters do not support TTL like normal columns | Requires separate retention/re-aggregation mechanisms |
| Counter updates are not idempotent | Retries can increment/decrement multiple times |
| A very hot counter key has dedicated cost | Must measure throughput, partition skew, and retries |

### 7.1. Why Do Retries Cause Double Counting?

~~~text
T0 Client sends: views = views + 1
T1 Database applies increment
T2 Response lost on network
T3 Client hits timeout
T4 Client retries: views = views + 1
T5 Counter increments a second time
~~~

Each increment executes per database counter semantics, yet **one logical event sent two operations**. Atomicity does not solve deduplication.

Separate three questions:

- Are updates lost when many increments arrive concurrently?
- Are increments duplicated when the same event is resent?
- When the system fails, from which source data can totals be rebuilt?

If exact per-event counts must be provable, you need event IDs and deduplication design or an event source table for reconciliation—not just a counter column.

### 7.2. An Event Source Table for Recomputation

Example storing clicks by day:

~~~sql
CREATE TABLE clicks_by_day (
    day date,
    event_id uuid,
    article_id text,
    occurred_at timestamp,
    PRIMARY KEY ((day), event_id)
);
~~~

Each event having its own identifier lets the system detect redelivery of the same event under the defined key policy. If duplicate creation must be blocked, a suitable conditional insert can be used.

However, writing the event and incrementing a counter in **two separate tables/partitions** can still fail in between. You cannot simply add a dedup table and claim end-to-end exactly-once guarantees. Checkpoints, aggregation, reconciliation, and deliberate replay handling are needed.

### 7.3. When Should Counters Be Used?

| Data | Is Counter Suitable? | Conditions to Clarify |
|---|---|---|
| Page views | Often yes | Are adjustments/reconciliation on retries acceptable? |
| Hourly access statistics | Yes | Time windows, TTL, or retention mechanism |
| Campaign click counts | Yes | Event source and duplicate-counting rules |
| Available inventory quantity | Should not use unconditional counters alone | Can negative values and overselling be prevented? |
| Account balance | Should not use a standalone counter | Requires a ledger, idempotency, and proper transactions |
| Seat availability state | A total counter is insufficient | Must protect individual seats from double booking |

**Atomic addition/subtraction does not mean "deduct only if enough remains."** Two `-1` operations on a balance of `1` can still yield `-1`. For inventory, evaluate CAS or reservation mechanisms.

## 8. HBase: Single-Row Atomicity

HBase organizes data by **row key**, column family, and qualifier. Example row:

~~~text
rowKey = inventory#shop-17#SKU-01

state:available = 12
state:version   = 7
state:status    = ACTIVE

meta:updatedBy  = inventory-service
~~~

Family/qualifier names and value encodings are examples. HBase stores raw bytes, so the application must standardize encodings for integers, strings, and timestamps.

### 8.1. CheckAndMutate Protects Conditions

Business intent:

~~~text
CheckAndMutate on row "inventory#shop-17#SKU-01":
    CHECK state:version == encodeLong(7)
    THEN atomically:
        PUT state:available = encodeLong(11)
        PUT state:version   = encodeLong(8)
    ELSE:
        return condition_not_met
~~~

This is **pseudocode**. HBase's Java client offers `CheckAndMutate` APIs with version-specific variants; do not copy the pseudocode above into an HBase Shell command.

Crucial point: the condition and permitted mutations occur **on the same row**. If a step must update row `inventory#SKU-01` and row `orders#ORD-7008`, single-row atomicity does not cover both.

### 8.2. RowMutations

HBase provides a mechanism to group compatible mutations for the **same row key** into one atomic operation. For example, when changing `status`, `version`, and update metadata, the application can preserve consistency across qualifiers of a single row.

Never infer from this that distinct rows have general ACID transactions. Multi-row workflows must define partial states and recovery.

### 8.3. Increment

HBase provides APIs such as `Increment` and `incrementColumnValue` to increment a numeric cell using the expected encoding.

~~~text
INCREMENT:
    rowKey = article#101
    family = metrics
    qualifier = views
    delta = +1
~~~

Advantage: the client does not have to read the old value and write `value + 1` in two requests. Drawbacks:

- `Increment` does not know whether two requests carry the same `eventId`.
- Timeout retries can double-increment.
- Cell values must use the compatible numeric encoding.
- An ultra-hot row key can bottleneck even when the table has vast row counts.
- `Increment` does not natively enforce conditions like "increment only if the user is verified."

## 9. Google Cloud Bigtable: CheckAndMutateRow and ReadModifyWriteRow

Bigtable stores cells belonging to a row by row key and family/qualifier; cells have timestamp versions. It provides atomic operations at **single-row scope**.

### 9.1. Conditional Row Mutation

An order row:

~~~text
rowKey = order#ORD-7008
state:status = PENDING
state:version = 1
~~~

Update intent:

~~~text
CheckAndMutateRow(
    rowKey = "order#ORD-7008",
    predicate = [state:status matches "PENDING"],
    trueMutations = [
        set state:status = "PAID",
        set state:version = encodeInt64(2)
    ],
    falseMutations = []
)
~~~

This is **behavioral pseudocode**. The Bigtable API uses **row filters** to specify predicates along with corresponding true/false mutations. Configure predicates carefully for family, qualifier, value, and cell version scope; do not treat the sketch above as a client API signature.

A successful row operation does not atomically update another inventory row or a partner's transaction row.

### 9.2. Atomic Increment via Read-Modify-Write

~~~text
ReadModifyWriteRow(
    rowKey = "article#101",
    rule = increment("metrics:views", +1)
)
~~~

`ReadModifyWriteRow` supports row-scoped counter updates. Use the exact integer encoding required by the Bigtable API (such as 64-bit representation per API conventions), rather than storing decimal text and expecting addition to parse it automatically.

**Atomic read-modify-write is not idempotent**: if the operation applied but the response was lost, resending can increment a second time.

### 9.3. Bulk Mutations Do Not Automatically Form Multi-Row Transactions

Many APIs allow batching multiple mutations for transport and processing efficiency, yet grouping them in one call does not automatically create an ACID transaction across multiple row keys. Protecting an invariant spanning multiple rows or external systems still requires designing an appropriate workflow.

## 10. Reading the Capability Matrix by Requirement

| Requirement | Cassandra | HBase | Bigtable |
|---|---|---|---|
| Create only if absent | `INSERT ... IF NOT EXISTS` | Conditional mutation for absent row | `CheckAndMutateRow` with matching predicate |
| Transition only `PENDING → PAID` | `UPDATE ... IF status='PENDING'` | `CheckAndMutate` on row state | `CheckAndMutateRow` on row predicate |
| CAS by version | `UPDATE ... IF version = old` | Check version qualifier then mutate row | Version predicate then mutate row |
| Counter increment | `counter` | `Increment` | `ReadModifyWriteRow` |
| Prevents retry double-counting via increment alone | **No** | **No** | **No** |
| Default multi-row/partition atomicity like SQL | **Do not assume** | **Do not assume** | **Do not assume** |
| Hotspot to monitor | LWT contention at key/partition | Hot rows and regions | Hot rows and row-key distribution |

The mechanisms above hold within their **specific scopes and usage conditions**. Consult engine/version documentation before making a feature part of a critical business contract.

## 11. Atomicity Scope and Implications for Data Modeling

Order creation business flow:

~~~text
Order ORD-7008
  ├── Inventory row SKU-01
  ├── Order status row ORD-7008
  ├── Reservation row RES-989
  └── Payment at external provider
~~~

If each step is an atomic update **on its own row**, the overall process can still stop partway through.

Design directions:

1. **Co-locate invariants into one suitable unit:** if business rules allow and it does not create hot rows or oversized rows.
2. **Reservation/hold:** record a resource hold with a stable ID, status, and expiration; finalize or release afterward.
3. **Saga:** break work into steps with explicit states and compensating actions.
4. **Events and reconciliation:** store events with IDs, process idempotently, and repair partial states from the source of truth.
5. **Choose another technology for strong-transaction parts:** keep financial state in an appropriate transactional ledger and use wide-column storage for queries/historical projections.

Distinguish **data atomicity** from **completion of the entire business workflow**. An API returning `202 Accepted` because it durably accepted a request must not be interpreted as having completed payment or allocated a seat.

## 12. Seat Booking Example: Conditions, Hold Expiry, and the ABA Problem

Seat state before booking:

~~~text
showtimeId = ST-01
seatId = A12
status = AVAILABLE
reservationId = null
generation = 7
~~~

A request wants to hold the seat for `R1`:

~~~text
IF status == AVAILABLE AND generation == 7
THEN SET
    status = HELD
    reservationId = R1
    generation = 8
ELSE CONFLICT
~~~

In Cassandra, CAS logic can be implemented with LWT on the row. In HBase or Bigtable, use the corresponding conditional row mutation. Ensure `status` and `generation` change within the required atomic scope.

### The ABA Problem

Suppose state progressed through:

~~~text
AVAILABLE, generation=7
    -> HELD by R1, generation=8
    -> AVAILABLE, generation=9
~~~

An old request read `AVAILABLE` at generation 7, stalled, and then resumed when the seat was once again `AVAILABLE` at generation 9. Checking only the `status` string fails to recognize the seat already went through another reservation lifecycle.

**Generation/version** distinguishes two states with identical names but different histories. This matters whenever resources can be released and re-allocated.

Hold expiration also introduces rules: who may release, how payments arriving near expiration are handled, whether old requests may retry, and which `reservationId` a `HELD → SOLD` transition must verify.

## 13. Version Does Not Protect If a Write Path Bypasses It

Suppose a row has:

~~~text
status = PENDING
amount = 500000
version = 7
~~~

Client A checks `version = 7` and prepares to charge 500,000. Meanwhile, client B changes `amount` to 600,000 **without incrementing version**. When A runs CAS against version 7, it can apply a decision based on the stale amount.

Therefore, the versioning contract must include:

- Every operation modifying an invariant-covered field must increment `version`.
- `version` and protected data must update atomically together.
- No writer may use a "direct blind write" bypassing checks where CAS is required.
- Initial versions must be set uniformly on row creation.
- Deleting and recreating the same key must have generation rules strong enough to distinguish the new entity.
- If a decision depends on multiple fields, `version` must cover all relevant fields.

Version-based CAS is only as effective as **every writer's adherence to the protocol**.

## 14. Timeout Does Not Equal Condition Failed

When sending a conditional update, a client can receive three outcomes:

| Outcome | What Can Be Concluded | How to Handle |
|---|---|---|
| Condition applied | Operation succeeded per DB contract | Proceed to next business step |
| Condition false, deterministic response | Write contention or state no longer eligible | Re-read, handle conflict, or retry within bounds |
| Timeout, lost connection, no response | **Uncertain whether operation applied or not** | Inspect state, operation ID, or ledger; avoid blind retries |

If after a timeout the client resends the same CAS with the old version and receives `false`, that does not prove **this client's** prior attempt succeeded. Another writer may have advanced the version.

To distinguish them, store an **`operationId`** alongside state with a result-checking mechanism. However, keeping only `lastOperationId` may not catch a very old request replayed after many subsequent operations; define retention or an idempotency ledger.

### Appropriate Retry Behavior per Operation Type

- Data reads: generally safe to retry with timeouts/backoff and suitable consistency.
- CAS: bounded retries after re-reading fresh state and verifying business validity.
- Increments: do not retry unconditionally if exact per-event counts are required.
- Payment calls: use idempotency keys and query outcomes per external contract.
- Writing events with IDs: ensure duplicate detection on the same event so unintended double-processing does not occur.

**Exponential backoff and jitter** help tame retry storms when a cluster is busy, yet do not turn a non-idempotent operation into an idempotent one.

## 15. Hot Counters and Scaling Limits

A wide-column store can hold billions of rows and still hit a bottleneck if most operations hit one row/partition. For example:

~~~text
50,000 views/minute
       |
       v
INCREMENT article#popular:views
       |
       v
One row / partition receives huge operation rate
~~~

One way to distribute analytical counters is splitting into buckets:

~~~text
article#popular#bucket-00
article#popular#bucket-01
...
article#popular#bucket-31
~~~

Each event picks a bucket per policy and updates it; when reading totals, the application sums across buckets.

| Benefit | Trade-off |
|---|---|
| Reduces concentration on a single key | Must read multiple buckets to compute total |
| Can distribute load if keys map cleanly | Increases keys/indexes/management work |
| Useful for aggregatable statistics | Totals may lag or require a materialized view |
| Allows scaling bucket counts | Event-level retries/dedup still must be solved |

Remember that HBase and Bigtable row keys are ordered; sequential keys or shared prefixes can hotspot specific regions/tablets. In Cassandra, distinct partition keys distribute across token space, yet **a single ultra-hot partition** remains a problem. Do not assume "adding machines" automatically splits one single row.

Never arbitrarily bucket inventory or balances needing strong invariants: if buckets can deduct independently, the system must prove total supply cannot be over-allocated.

## 16. Why Are Counters Unsuitable as a Money Ledger?

Suppose transferring 100,000 VND from account A to B:

~~~text
INCREMENT A.balance BY -100000
INCREMENT B.balance BY +100000
~~~

Even if each increment is atomic on its respective row, failures can happen **between the two steps**. Retrying without deduplication can debit A twice or credit B twice.

A financial domain typically requires:

- **Ledger/transactions with unique IDs** for auditability and reconciliation.
- Checks preventing overdrafts and verifying authorization.
- Debits/credits following a transactional model or sufficiently strong orchestration.
- Retries and idempotency across every boundary.
- `PENDING / POSTED / FAILED` states and reversal policies.
- Recovery and balance verification from canonical source records.

Wide-column stores can serve transaction histories or per-account reporting very well, but never turn a raw counter into a money-conservation mechanism without full business design and storage guarantees.

## 17. Observability Suggestions for Deployment

| Metric | Why It Matters |
|---|---|
| Conditional update `applied` rate | Tracks successful operations |
| Condition-failed rate | Reflects contention or stale state |
| P95/P99 latency of LWT/CheckAndMutate | Monitors conditional overhead and hot rows |
| Timeouts, retries, retry-limit-exceeded | Highlights ambiguous outcomes and retry storms |
| Counter updates/s by key/partition | Identifies hot counters |
| Duplicate events and dedup rate | Separates one logical event from redeliveries |
| Event backlog/age | Reveals lagging aggregation pipelines |
| Business workflows awaiting reconciliation | Tracks partial failures across rows/systems |
| Node/partition/region load | Detects skew even when cluster averages look idle |

Do not lump every **condition failed** into infrastructure errors. A failed condition can be a completely valid business outcome. Conversely, timeouts represent uncertain states and must be handled differently from conflicts.

## 18. Applied Exercises

### Exercise A — Two Workers Changing State

Order `ORD-1` has `status=PENDING, version=3`. Worker A wants `PAID`, worker B wants `CANCELLED`.

**Question:** What must be protected?

**Reasoning:** a conditional update must check the old status/version and increment version in the same operation; only one valid transition applies. The other worker handles the conflict rather than overwriting.

### Exercise B — View Count Incremented Twice After Timeout

A client calls increment, the response is lost, yet the DB already incremented. The client retries; the counter increments twice.

**Question:** Did the database lose atomicity?

**Reasoning:** no. Both individual increments can be atomic. The issue is **idempotency of one logical event** across retries.

### Exercise C — Selling When Inventory Is 1

Two requests both subtract 1 on a counter. The result can become `-1`.

**Question:** Why is an "atomic increment" insufficient?

**Reasoning:** the operation carries no "stock still sufficient" guard. You must check and write within an appropriate conditional/transactional scope.

### Exercise D — Two HBase Rows

Writing `orders#O1` succeeds; writing `inventory#SKU1` fails.

**Question:** Does single-row atomicity prevent partial states?

**Reasoning:** no. You need a stateful workflow, compensation or reconciliation, or a redesigned model placing the invariant within a supported scope.

### Exercise E — Bigtable Duplicate Delivery from Two Sources

Two consumers process the same `eventId` and both call `ReadModifyWriteRow increment +1`.

**Question:** Does the count reflect unique events?

**Reasoning:** not necessarily. You need source deduplication, an event ledger, or a rebuildable aggregation mechanism.

### Exercise F — Overly Hot Contended Row

A flash sale drives 10,000 requests/second doing CAS on a single item. Many requests hit conflicts and retry.

**Question:** Will adding 10 nodes definitely help?

**Reasoning:** no. One key/partition can remain the bottleneck. Measure contention and consider key-based coordination or reservations while preserving the no-oversell invariant.

## 19. Decision Framework for Choosing an Update Pattern

For a business requirement, walk through these steps in order:

1. **Define the invariant:** what must never be violated? Or is this adjustable statistics?
2. **Identify the source of truth:** a state row, an event log, or a ledger?
3. **Determine the scope:** one cell, one row, one partition, multiple rows, or an external service?
4. **Pick the right engine primitive:** Cassandra LWT/counter; HBase CheckAndMutate/Increment; Bigtable CheckAndMutateRow/ReadModifyWriteRow.
5. **Audit concurrent writers:** do all write paths obey the same conditions/versions?
6. **Design retries and timeouts:** how do you tell whether a timed-out request already applied?
7. **Separate atomicity from idempotency:** is an `eventId` or `operationId` needed?
8. **Assess hot load:** CAS/row contention, bucketing, retry caps, and backpressure.
9. **Design multi-row workflows:** which steps confirm, compensate, and reconcile?
10. **Test failure modes:** concurrent writers, lost responses, retries, mid-flight failures across rows, and restart recovery.

An illustrative design contract:

~~~yaml
entity: InventoryItem
businessInvariant: "available >= 0"
storageScope: "one item row or partition"
writeStrategy: "conditional update with expected version"
onConditionFailed: "re-read or return conflict"
onTimeout: "resolve outcome before repeating effects"
counterUse: "analytics only; not enforceable available stock"
idempotency: "operation ID retained for the business retry window"
crossEntityFlow: "reservation state and reconciliation"
hotKeyPolicy: "bounded retry, contention metrics, backpressure"
~~~

This YAML snippet is only a **decision-record template**, not a configuration executed automatically by Cassandra, HBase, or Bigtable.

A conditional update protects data only within the **scope of conditions and mutations that the database commits to execute atomically**. An increment helps add numbers under contention but does not automatically detect retried requests. Cassandra, HBase, and Bigtable all provide useful tools; responsible NoSQL design means choosing the tool matched to the invariant, understanding its boundaries, and building recovery workflows for work that spans beyond those boundaries.
