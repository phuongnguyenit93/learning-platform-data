# Writing Multiple Representations and Handling Updates During Transition

In **SPRING_DATA_CASSANDRA**, applications access Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL. Because Cassandra is designed to serve queries by **partition key** and **clustering key**, the same business entity is often stored across multiple tables with different keys: an ID lookup table, a per-user listing table, and a daily summary table. When requirements change, introducing a new table and migrating reads and writes to the new representation is routine.

This lesson belongs to the **Evolution and Migration** chapter and answers the question: **how do you maintain multiple data representations during transition, handle concurrent or out-of-order updates, shift traffic to the new table, and remain recoverable if a step fails?** The answer is not merely "write to one more table," but designing a transition protocol with a source of truth, update identifiers, version-handling rules, backfill, reconciliation, and clear cutover gates.

The examples use Spring Data Cassandra and Java Driver 4.x for illustration. Exact syntax, libraries, and guarantees must be verified against the Spring Boot, Spring Data, and Cassandra versions you are running.

## 1. Why Does One Entity Have Multiple Representations?

Suppose an order management system initially has a table to list all orders for a customer:

```sql
CREATE TABLE orders_by_customer_v1 (
    customer_id uuid,
    created_at  timestamp,
    order_id    uuid,
    status      text,
    version     bigint,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

This table serves queries by `customer_id`, yet when a customer accumulates millions of orders, **the per-customer partition can grow too large**, hurting paging, streaming, compaction, and hotspot control. After analyzing query patterns and actual partition sizes, the team decides to move to monthly buckets:

```sql
CREATE TABLE orders_by_customer_month_v2 (
    customer_id  uuid,
    month_bucket text,
    created_at   timestamp,
    order_id     uuid,
    status       text,
    version      bigint,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

This is a **partition key change**, so it cannot be handled like `ALTER TABLE ADD` for a single column: data must be written into the new key structure. A customer's history is split into `(customer_id, month_bucket)` partitions. If a customer generates huge volume within a single month, shorter buckets or controlled sharding must still be evaluated; "monthly" is only an example.

In addition to the two history-listing tables, assume the system already has a table holding the **authoritative state** of each order:

```sql
CREATE TABLE orders_by_id (
    order_id    uuid PRIMARY KEY,
    customer_id uuid,
    created_at  timestamp,
    status      text,
    version     bigint,
    updated_at  timestamp
);
```

In this lesson, `orders_by_id` is chosen as the **authoritative source** for order state. `orders_by_customer_v1` and `orders_by_customer_month_v2` are **read representations** (*projections*) derived from the same business data. Selecting the authoritative table is an **architectural decision that must be proven**, not something Spring detects automatically.

### 1.1. Three Representations, Three Different Needs

| Table | Primary Key | Role | Transition Risk |
| --- | --- | --- | --- |
| `orders_by_id` | `(order_id)` | Source of truth; lookup and order status transitions. | Lost/overwritten state versions; concurrent updates. |
| `orders_by_customer_v1` | `((customer_id), created_at, order_id)` | Legacy API listing orders by customer. | Large partitions; must keep receiving updates while v1 reads remain. |
| `orders_by_customer_month_v2` | `((customer_id, month_bucket), created_at, order_id)` | New API reading by monthly bucket. | Backfill may arrive after newer events; projection may miss/reorder updates. |

Having the same `order_id` across multiple tables does **not** mean Cassandra automatically enforces foreign keys or syncs business copies. Every mutation through repositories, templates, or CQL must be designed so the representations converge to the same state.

### 1.2. Why Not Swap Tables All at Once?

Stopping the application, copying all data, and switching code on a large system could require hours of downtime while orders continue being created and updated. Older application versions or legacy consumers might also not upgrade simultaneously. Hence, a phase where **both representations coexist** is usually necessary:

```mermaid
flowchart LR
    A["Order status change command"] --> B["orders_by_id: source of truth"]
    B --> C["Durable update stream"]
    C --> D["Projection v1: orders_by_customer_v1"]
    C --> E["Projection v2: orders_by_customer_month_v2"]
    F["Legacy read API"] --> D
    G["New read API / shadow read"] --> E
    H["Backfill from authoritative data"] --> E
    I["Reconciliation and repair"] --> B
    I --> D
    I --> E
```

The durable update stream can be an event log with verified semantics, a CDC pipeline suited to the cluster, or an outbox mechanism with a guaranteed commit scope. This detail cannot be skipped, because **persisting state and emitting an event are two operations that can fail independently**.

## 2. Before Writing to Two Places: Define the Data Contract

A migration can only be proven correct if every data aspect has explicit rules. At a minimum, document:

1. **Source of truth:** if two representations disagree, which table or log determines the true state?
2. **Business identifier:** is `order_id` immutable across all tables, retries, and deployment phases?
3. **Version number:** does every state change carry a monotonically increasing `version` per `order_id`?
4. **Update payload:** does each event carry the **full state needed to build the projection**, or an increment/decrement that cannot be applied out of order?
5. **Routing attributes:** are `customer_id`, `created_at`, and the `month_bucket` calculation immutable or mutable?
6. **Deletes and TTL:** how are physical deletes, logical cancellations, retention, and replayability specified?
7. **Allowed lag:** how far behind the source of truth may the v2 read API lag? What UX is expected while sync catches up?
8. **Cutover/rollback criteria:** when can reads switch to v2, and how long must v1 keep receiving updates?

Sample contract:

```text
Entity: Order
Stable ID: order_id
Authoritative state: orders_by_id
Update version: strictly increasing integer per order_id
Projection event: snapshot {order_id, customer_id, created_at, status, version}
Stable projection identity: (customer_id, month_bucket, created_at, order_id)
Bucket rule: YearMonth(created_at at UTC), formatted yyyy-MM
Replay: at-least-once, possibly out of order
Projection policy: accept events with higher version; ignore older events
Deletion policy: CANCELLED/DELETED state with version, physical deletion on separate schedule
Read cutover: only when backfill + catch-up + parity + SLOs pass
```

**Important:** The "keep the highest version" rule is only valid when `version` represents the change sequence of **the same entity** and each event carries a state snapshot sufficient to apply directly. If events are deltas like "decrement inventory by 1" or "increment counter by 1," skipping older events or applying them out of order corrupts the result; those require another design such as ordered/offset event logs, idempotent deltas, or a proven commutative merge.

## 3. Common Multi-Representation Write Patterns

### 3.1. Direct Dual-Write in the Request

The simplest approach to implement is writing the old table and then the new table in the same service:

```java
@Service
class OrderProjectionService {
    private final OrderV1Repository oldRepository;
    private final OrderV2Repository newRepository;

    OrderProjectionService(
            OrderV1Repository oldRepository,
            OrderV2Repository newRepository) {
        this.oldRepository = oldRepository;
        this.newRepository = newRepository;
    }

    public void writeBoth(
            OrderByCustomerV1 oldView,
            OrderByCustomerV2 newView) {
        oldRepository.save(oldView);
        newRepository.save(newView);
    }
}
```

This snippet illustrates the code shape; `OrderV1Repository`/`OrderV2Repository` and their entities must be defined in your project. It **does not guarantee data integrity on its own**.

If Cassandra acknowledges the first write and the second times out, you can encounter:

- v1 is newer than v2;
- v2 actually succeeded while the response arrived late, leaving state uncertain;
- an HTTP retry triggers duplicate mutations;
- the application crashes between the two writes;
- the user receives success from another system while one projection is missing data.

Adding `@Transactional` on the method does not turn CQL mutations across **multiple partitions** into an ACID transaction with rollback like JDBC/JPA. A transaction manager governing another database does not manage Cassandra writes either.

**When is direct dual-write still usable?** When the business tolerates eventual consistency, has idempotency, and has a **durable compensation/reconciliation mechanism**. If a request writes both and simply ignores partial failures, the migration risks silent data loss.

### 3.2. Write Source of Truth, Then Build Projections via Events

A pattern that is usually easier to operate long-term is:

1. Apply the state change at the source of truth.
2. Ensure a corresponding **durable update signal** can be emitted or reconstructed.
3. Consumers process the signal for each v1/v2 projection.
4. Persist progress, retry failures, and route persistent errors to a reconciliation queue.
5. Rebuild projections from authoritative data if a consumer falls behind or misses events.

```mermaid
sequenceDiagram
    participant API as API
    participant SRC as orders_by_id
    participant EVT as Durable event/change stream
    participant V1 as Projection v1
    participant V2 as Projection v2
    participant REC as Reconciler

    API->>SRC: Transition Order O1, version 8
    SRC-->>API: Source-of-truth write acknowledged
    Note over SRC,EVT: Mechanism required so changes are reliably captured/replayed
    SRC-->>EVT: Change version 8
    EVT->>V1: Apply O1 v8
    EVT->>V2: Apply O1 v8
    Note over EVT,V2: On failure: retry with same event ID
    REC->>SRC: Scan/compare authoritative state
    REC->>V2: Repair missing or stale-version records
```

**Dangerous gap:** Executing `ordersByIdRepository.save(order)` followed sequentially by `kafkaTemplate.send(event)` lets the application crash after `save` and before `send`. Writing to two places without a shared commit does not guarantee "zero lost events."

Options to evaluate based on your stack:

- **Transactional outbox at the source with genuine atomic scope:** write the business mutation and the event record in the same supported commit unit. Cassandra does not allow two arbitrary partitions to be written like a rollbackable JDBC transaction; any outbox design must prove its exact atomicity boundary.
- **CDC / change stream:** capture changes from a replayable source with adequate retention. With Cassandra, verify the connector, version, offset tracking, node failures, change filtering, and pipeline pauses; CDC does not automatically solve every lost or out-of-order issue.
- **Event log as source of truth:** append a durable event first, then materialize both `orders_by_id` and projections; requires redesigning the write pipeline and consistency model.
- **Reconciliation scan from authoritative table:** provides a safety net even if some signals fail to publish. Scans must be load-throttled, checkpointed, and gentle on Cassandra.

Never promise "end-to-end exactly-once" solely because of a message broker. In practice, systems choose **at-least-once delivery + idempotent projections + repair/reconciliation**, with clearly documented bounds.

### 3.3. How Far Does CQL `BATCH` Help?

Cassandra provides `BEGIN BATCH` to group mutations. A **logged batch** uses a batch log to drive completion of mutations when some replicas/write paths fail; an **unlogged batch** lacks batch-log recovery guarantees across partitions. Atomicity, isolation, and performance boundaries still depend on whether mutations share a partition and on the Cassandra version.

Across v1 and v2 tables with different partition keys:

- A batch **does not** provide multi-partition isolation/rollback equivalent to a relational transaction.
- A client reading both tables mid-write can observe intermediate state.
- A batch cannot include external side effects like Kafka, HTTP, or payments in the same commit.
- Multi-partition batches add coordinator and batchlog overhead; never use large batches as a substitute for proper pipeline design.
- If contention control via `IF ...` is needed, do not assume distributed conditions can be combined into an arbitrary multi-partition CAS transaction.

Therefore, batches may suit tightly coupled mutations within documented version guarantees, but they **do not replace** versioning, retries, and reconciliation over a long-lived migration.

## 4. When Backfill Meets Live Updates: The Out-of-Order Problem

Suppose the source is at version 7 when the backfill job reads it. Meanwhile, the API updates the order to version 8 and the v8 event is written to v2 first. Only afterward does the backfill job write the v7 record to v2.

```text
Time       Source of Truth           Projection v2
T0         Order O1, version 7       not present
T1         Backfill reads O1 v7      not present
T2         API updates O1 v8         not present
T3         Consumer writes O1 v8     O1 version 8
T4         Backfill writes O1 v7     O1 version 7  <-- WRONG if blind overwrite
```

With unconditional `INSERT`/`UPDATE`, the older snapshot **can overwrite the newer record**, depending on mutation timestamps and Cassandra's conflict resolution rules. "Event arrived first" or "request finished later" cannot safely define business ordering. Cassandra applies timestamp semantics per cell, so reading a higher `version` does not stop another write from overwriting with old content.

### 4.1. Updates Must Carry a Monotonic Version

For a given `order_id`, suppose the source of truth only permits transitions:

```text
CREATED (v1) -> PAID (v2) -> SHIPPED (v3) -> DELIVERED (v4)
```

A projection should accept a snapshot only if its `version` is **higher** than the state it currently holds. If event v3 arrives before v2, the projection can apply v3 and later ignore v2; this is safe only when v3 carries the **complete state** needed for the projection. If events were partial diffs like "set field X" while v2 changed field Y, skipping v2 would lose Y.

To arbitrate two concurrent updates to the same order, the `orders_by_id` source must also assign versions reliably. One approach is **CQL conditional update/LWT** by `order_id`, for example:

```sql
UPDATE orders_by_id
SET status = 'SHIPPED',
    version = 3,
    updated_at = ?
WHERE order_id = ?
IF version = 2;
```

This illustrates optimistic concurrency: transition state only if the current version matches expectations. The application must inspect `[applied]` and handle conflicts and timeouts. Computing `version = old + 1` in two independent service threads without CAS or proper coordination **is not enough** to guarantee monotonic versions on the source of truth.

### 4.2. Using Conditional Writes to Block Stale Updates in the Projection

In Cassandra, a projection can use **LWT** (`INSERT ... IF NOT EXISTS`, `UPDATE ... IF version = ?`) to check and write within the contended row/partition key. Design the flow so every update for the same projection row targets the exact same primary key.

General flow:

```mermaid
flowchart TD
    A["Receive snapshot {order_id, version, state}"] --> B["Compute projection key and read current version"]
    B --> C{"Row exists?"}
    C -->|No| D["INSERT ... IF NOT EXISTS"]
    D -->|applied| E["Done"]
    D -->|not applied| B
    C -->|Yes| F{"Current version >= event version?"}
    F -->|Yes| E
    F -->|No| G["UPDATE ... IF version = observed version"]
    G -->|applied| E
    G -->|not applied| B
    G -.-> H["Timeout: outcome uncertain"]
    D -.-> H
    H --> I["Re-read, bounded retry, or send to reconciliation"]
```

If you prefer not to pay Paxos/LWT overhead on every projection write, consider stream partitioning to preserve per-key order, sequential consumer processing, deterministic write timestamps **under proven conditions and bounds**, or periodic rebuilds from source. Each choice carries its own cost and risks, especially during consumer rebalancing or broker partition count changes. **Never treat a sequence number stored in a regular column as a CAS lock**: you must actually enforce concurrency control.

## 5. Java Driver Example: v2 Projector Accepting Only Newer Versions

To make conditional write mechanics explicit, the example below uses a Spring-managed Java Driver `CqlSession`. In a project, this can sit alongside `CassandraRepository` and `CassandraTemplate`; using the driver directly fits well when you need `[applied]` and explicit consistency/serial consistency control.

This **example focuses on a single projection row with an immutable key**, where events carry a *full-state snapshot* of `status`, `version`, and key fields. Key changes, deletes, and durable event emission are covered separately in later sections.

```java
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.UUID;

public record OrderSnapshot(
        UUID orderId,
        UUID customerId,
        Instant createdAt,
        String status,
        long version) {

    public String monthBucket() {
        return YearMonth.from(createdAt.atZone(ZoneOffset.UTC)).toString();
    }
}
```

Writer for the v2 table:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

import java.util.Objects;

@Repository
public class OrderV2ProjectionWriter {

    private static final int MAX_ATTEMPTS = 6;

    private final CqlSession session;
    private final PreparedStatement select;
    private final PreparedStatement insert;
    private final PreparedStatement advance;

    public OrderV2ProjectionWriter(CqlSession session) {
        this.session = session;

        this.select = session.prepare("""
            SELECT status, version
            FROM orders_by_customer_month_v2
            WHERE customer_id = ? AND month_bucket = ?
              AND created_at = ? AND order_id = ?
            """);

        this.insert = session.prepare("""
            INSERT INTO orders_by_customer_month_v2
              (customer_id, month_bucket, created_at, order_id, status, version)
            VALUES (?, ?, ?, ?, ?, ?) IF NOT EXISTS
            """);

        this.advance = session.prepare("""
            UPDATE orders_by_customer_month_v2
            SET status = ?, version = ?
            WHERE customer_id = ? AND month_bucket = ?
              AND created_at = ? AND order_id = ?
            IF version = ?
            """);
    }

    public void project(OrderSnapshot event) {
        String bucket = event.monthBucket();

        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            Row current = session.execute(
                    select.bind(
                            event.customerId(), bucket,
                            event.createdAt(), event.orderId())
                          .setConsistencyLevel(
                                  DefaultConsistencyLevel.LOCAL_QUORUM))
                    .one();

            if (current == null) {
                BoundStatement create = insert.bind(
                        event.customerId(), bucket,
                        event.createdAt(), event.orderId(),
                        event.status(), event.version())
                    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                    .setSerialConsistencyLevel(
                            DefaultConsistencyLevel.LOCAL_SERIAL);

                if (session.execute(create).wasApplied()) {
                    return;
                }
                // Another worker created the row first: re-read.
                continue;
            }

            long observedVersion = current.getLong("version");

            if (observedVersion > event.version()) {
                return; // Late snapshot, must not overwrite.
            }

            if (observedVersion == event.version()) {
                if (!Objects.equals(
                        current.getString("status"), event.status())) {
                    throw new IllegalStateException(
                            "Same version but different payload: "
                                    + event.orderId());
                }
                return; // Duplicate delivery; outcome already persisted.
            }

            BoundStatement change = advance.bind(
                    event.status(), event.version(),
                    event.customerId(), bucket,
                    event.createdAt(), event.orderId(),
                    observedVersion)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

            if (session.execute(change).wasApplied()) {
                return;
            }
            // Lost CAS race: re-read newer version and retry.
        }

        throw new IllegalStateException(
                "Excessive projection contention; needs retry/reconciliation: "
                        + event.orderId());
    }
}
```

#### Analyzing the Example

- `PreparedStatement`s are prepared once when the writer initializes and reused across events; each event creates a `BoundStatement` binding the full partition key.
- `INSERT ... IF NOT EXISTS` creates the row only if absent; `UPDATE ... IF version = ?` advances only from the observed version. LWT arbitrates contention **within the conditioned row/partition scope**.
- If event v8 arrives before backfill v7, the v2 row already holds version 8; backfill v7 is skipped.
- If event v8 arrives twice, the second delivery sees version 8 and performs no mutation.
- If two workers both read version 7, only one conditional update conditioned on version 7 succeeds; the other re-reads and evaluates the new version.
- `LOCAL_QUORUM` and `LOCAL_SERIAL` assume a **single-datacenter** topology/RF configuration and must be tuned to your deployment. They do not guarantee atomic commits across v1 or the source.
- `MAX_ATTEMPTS` avoids infinite loops under heavy contention. Beyond this sample, add backoff, bounded retries, logging/metrics, and a durable retry queue.
- If `session.execute(...)` throws a timeout, you **cannot** assume the LWT did not apply; the caller must retain the event and retry/reconcile. The sample intentionally lets exceptions propagate so the outer pipeline handles them.
- If using Spring WebFlux/reactive stacks, never run synchronous `session.execute` on the event loop; use the corresponding async/reactive API.
- `createdAt` and `customerId` are treated here as **immutable identity attributes**. If they can change, inserting a new row does not remove the old row; a separate key-relocation workflow is required.

The final point is critical: **LWT on v2 protects update ordering only on v2**. It does not make `orders_by_id` and v1/v2 atomic; the system still needs durable events and reconciliation.

### 5.1. Additional Edge Cases to Handle

| Scenario | What Happens | Required Measure |
| --- | --- | --- |
| Event v9 arrives before v8 | v9 creates/updates v2; v8 arrives later. | Full-state snapshot with monotonic version safely discards v8. |
| Two distinct events share the same version | Version-assignment bug or conflicting duplicate payloads. | Detect conflict, alert, and reconcile from authoritative source; never silently pick one. |
| Timeout during `IF NOT EXISTS` | Row may have been created while client missed response. | Re-read same key, classify by `version`/content, retry with same event ID. |
| Worker dies after writing v1 but before v2 | Projections temporarily diverge. | Event stays replayable, or reconciler inspects v2 and backfills. |
| Version incremented in source, event permanently lost | v2 remains stuck on old state. | Verified durable event emission plus periodic source reconciliation. |
| `customerId` or `createdAt` edited | v2 key changes while old row remains in another partition. | Event carries old key/new key; safely clean old row and reconcile membership. |
| Event is a delta rather than a snapshot | Skipping an old event drops part of the state. | Use ordered/offset logs, dedup deltas, or convert to full snapshots. |

## 6. Key Changes and Deletions Must Be Handled Separately

### 6.1. A Record Moves to a Different Partition

If an order moves from customer A to customer B, the v2 row keys are:

```text
Old key: (customer_A, "2026-11", created_at, order_id)
New key: (customer_B, "2026-11", created_at, order_id)
```

Upserting at the new key **does not delete** the old key. The order could end up appearing in both A's and B's histories. The update must carry both **old key and new key**, or the system must look up the old key from the authoritative source/event history to clean it up properly.

A relocation strategy:

1. Write the authoritative state with the new version and key using proper concurrency control.
2. Emit an event describing the key-attribute change and version.
3. Create or update the row under the new key.
4. Mark/delete the row under the old key with protection against stale operations "resurrecting" data.
5. Reconcile so only the valid representation remains visible.

Steps 3 and 4 touch two partitions and can briefly diverge, so APIs or reconcilers need a policy for the transition window. LWT on the new key **does not protect** the old key from a late worker rewriting stale data.

### 6.2. Deletion Markers, TTL, and Tombstones

Suppose an order is cancelled at version 10. If you physically delete the v2 row immediately, a late v9 event could run `INSERT ... IF NOT EXISTS` and **recreate the deleted row**. To retain ordering metadata, store a **terminal state** such as `CANCELLED` or `DELETED` with `version = 10` and physically purge only on a retention schedule.

Cassandra uses **tombstones** for deletes and expired TTLs; not all tombstones live forever. If the application must block resurrection from delayed events, marker retention must exceed **the full retry, event retention, backfill, reprocessing, and recovery window**. Simply raising `gc_grace_seconds` is no substitute for lifecycle and anti-entropy repair policies.

If privacy rules force immediate data erasure, you cannot keep old payloads in a marker indefinitely. In that case, design a **data-minimized deletion ledger**, watermark, or authoritative check so deleted records are never replayed. Backups, CDC, caches, and all projections must obey the deletion policy as well.

### 6.3. Beware of Timestamps and Partial-Column Updates

Cassandra resolves standard write conflicts using **write timestamps** and cell-level reconciliation. If one consumer updates `status` while another updates `version` in a separate mutation, projection readers can observe an inconsistent combination of columns.

Never write logic like:

```java
if (event.version() > repository.findById(key).get().getVersion()) {
    repository.save(convert(event)); // Not an atomic check.
}
```

This is a **read-then-write race**; between those two lines, another worker can update the version. Use CAS, a guaranteed serialized stream, or a proven commutative write strategy. If using `USING TIMESTAMP` to force ordering, thoroughly account for every column's timestamp, tombstones, TTLs, and version conflicts; it does not create cross-partition transactions either.

## 7. Backfilling Old Data Without Blocking Writes

Backfilling reads existing source records and populates new projection rows. It can run for hours or days while the application continues creating and updating orders.

### 7.1. A Safer Transition Sequence

1. **Create v2 schema:** verify keyspace, partition key, clustering order, data types, TTLs, and compaction.
2. **Enable the new update stream:** from a defined point onward, every authoritative change must be consumable/replayable into v2; v1 continues serving.
3. **Record checkpoint/watermark:** use offsets or source markers with clear semantics, not API wall-clock time as proof of ordering.
4. **Run backfill:** read the source in bounded segments; convert to versioned full-state snapshots and apply conditionally.
5. **Continue catch-up:** consumers process all changes emitted during the scan, including retries, duplicates, and out-of-order deliveries.
6. **Independent reconciliation:** compare authoritative source and v2, repair missing/wrong rows, and measure projection lag.
7. **Shadow read / partial traffic shift:** compare v1 and v2 outputs under identical query conditions.
8. **Enable v2 reads via feature flag:** keep maintaining v1 long enough for rollback.
9. **Conclude migration:** stop v1 writes and clean up resources only once zero legacy consumers/apps remain dependent.

```mermaid
flowchart TD
    A["Create table v2"] --> B["Enable capture/update stream to v2"]
    B --> C["Take watermark and start backfill"]
    C --> D["Backfill per range + load throttling"]
    B --> E["Consume live changes / replay"]
    D --> F["Version-based conditional merge"]
    E --> F
    F --> G["Catch-up and reconciliation"]
    G --> H{"Lag, parity, and SLOs met?"}
    H -->|No| G
    H -->|Yes| I["Shadow read / canary"]
    I --> J{"Results and load healthy?"}
    J -->|No| G
    J -->|Yes| K["Switch reads to v2"]
    K --> L["Maintain v1 through rollback window"]
    L --> M["Stop v1 writes, planned cleanup"]
```

If the event stream relies on CDC, make sure CDC retention/cursors last **long enough** for the entire backfill plus potential outages. If retention expires before catch-up, events are no longer available; you must perform full reconciliation or restart a backfill under a clear contract.

### 7.2. Never Scan the Entire Table with an Unbounded Request

A large token-distributed table should never be scanned with an unpartitioned, unpaginated, unthrottled `SELECT * FROM orders_by_id`. Instead, use supported tooling such as the **Spark Cassandra Connector**, token-range scan tools, or a dedicated pipeline with checkpoints and bounded concurrency.

Conceptually:

```text
for each assigned token range:
    while data remains:
        read one bounded page from source
        for each order:
            build full-state snapshot + version + stable ID
            write v2 using idempotent/conditional policy
        save checkpoint once page is durably processed
    mark range complete
```

Key precautions:

- **Distribute load:** run multiple workers with bounded concurrency to avoid hot partitions, timeouts, or hurting application p99.
- **Checkpointing:** advance checkpoints only once data or replayable work is confirmed; if a worker crashes after writing and before checkpointing, replaying is safe.
- **Paging state:** tied to a specific query/driver and has a limited lifecycle; never persist a paging token expecting to resume indefinitely across schema, topology, or version changes.
- **Concurrent modifications:** scanning multiple token ranges does not produce an atomic cluster snapshot. Combine with a live stream + version-based merge, or a snapshot source with clear semantics.
- **TTL columns:** if backfill issues fresh mutations ignoring remaining TTL/expiration, records can outlive the source; define an explicit policy.
- **Schema changes:** do not change the source/event format mid-job without versioning and compatibility controls.

### 7.3. Watermarks and Versions Solve Different Problems

A **watermark/offset** indicates how far the pipeline has progressed through an event source or segment. An **entity version** indicates whether an event is newer than the projection state **for that same order**.

You cannot pick a system-wide wall-clock timestamp and assume every node published all events prior to that instant. An event might be created earlier but published later, or one broker partition might still sit at a low offset while another is far ahead.

Before declaring "caught up," explicitly verify:

- How many event partitions/streams exist and the checkpoint of each.
- Whether any in-flight events or dead-letter/retry backlogs remain.
- Whether projection `version` matches the authoritative source across samples and the required scope.
- Whether any events were dropped due to retention expiry, disconnects, or failovers.
- How far back events generated during backfill can still be replayed.

## 8. Reconciliation Across Representations

*Reconciliation* proactively detects and repairs non-convergent data. If you only write to both tables and measure "most requests succeeded," the application can silently drop orders without anyone noticing.

### 8.1. Signals to Compare

| Case | Check | Meaning |
| --- | --- | --- |
| Missing row | `order_id` exists in authoritative source but missing in v2. | Backfill gap or retention/visibility rule issue. |
| Extra row | v2 holds a row the authoritative source no longer considers valid. | Uncleaned key relocation, unpropagated delete, or stale replay. |
| Stale version | `version_v2 < version_source`. | Pipeline lag, dropped event, or failed backfill/consumer. |
| Future/conflicting version | `version_v2 > version_source` or same version with differing payload. | Broken version-assignment invariant/event contract; investigate immediately. |
| Key mismatch | v2 bucket mismatches `created_at`/UTC rule or wrong customer. | Transformation bug or edited source key. |
| Value mismatch | Same key/version yet `status` or critical fields differ. | Converter, schema, write timestamp, or projector bug. |
| Duplicate logical entity | One `order_id` appears in multiple buckets or owners when disallowed. | Uncleaned key move or out-of-order events. |

Do not compare only **row counts**. Two tables with identical counts can still miss one record and carry an extra one. For large datasets, compare by bucket and verifiable ID/hash sets, then drill down into mismatches; reconciliation jobs must be re-runnable and support configurable repair policies.

### 8.2. Which Direction Should Reconciliation Repair?

Because `orders_by_id` is the authoritative source, when v2 lags or lacks data, the reconciler should rebuild a snapshot from the source and invoke the same idempotent projector. Never "fix the source to match v2" merely because v2 happens to have a newer write timestamp; doing so can invert business state.

Events showing a version **ahead of the source** or differing payloads for the same version should go to an investigation queue rather than being silently overwritten. That usually signals a serious bug in version generation or a source restored from an older backup.

### 8.3. Controlling Reconciler Impact

Full-table reconciliation consumes disk, network, and CPU comparable to a large scan. To keep it safe:

1. Run by bucket/token range with checkpoints and rate limits.
2. Prioritize recent or business-critical data ranges while still covering older data per policy.
3. Use lag and mismatch metrics to target deep scans.
4. Separate audit-only checks from repair writes so anomalies can be inspected before mass updates.
5. Record recurring hard-to-fix failures with anonymized sample metadata for diagnosis.
6. Support pausing whenever the application breaches SLOs, especially during heavy Cassandra repairs, backups, or compactions.

## 9. Switching Reads to v2 Without Breaking the API Contract

The v2 layout improves partition sizing, yet **changes how reads work**. In v1, a customer's entire order list sits in one partition; in v2, orders span multiple monthly buckets.

### 9.1. Comparing v1 and v2 Read Queries

v1 query:

```sql
SELECT created_at, order_id, status
FROM orders_by_customer_v1
WHERE customer_id = ?
LIMIT 50;
```

v2 query for a single month:

```sql
SELECT created_at, order_id, status, version
FROM orders_by_customer_month_v2
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 50;
```

To list the **50 newest orders across multiple months**, v2 code must choose the starting bucket, continue into prior months if fewer than 50 rows are found, preserve global ordering, and return a cursor encoding the bucket position plus appropriate paging state/next key. You cannot simply copy the v1 query and swap the table name.

### 9.2. Paging During Transition

Test these edge cases explicitly:

- Customer has exactly 50 orders in the current month and more orders in prior months.
- Two orders share the same `created_at` with different `order_id`s.
- A bucket is mid-backfill while the API runs shadow reads.
- A new order is created between page 1 and page 2.
- An order changes owner or is deleted while the user is paging.
- A legacy v1 paging state is submitted after the API switches to v2.

Never pass a raw v1 paging state directly into a v2 query. The API cursor should carry a **read-path version**, bucket, pagination key, and/or query-scoped paging state. If a client holds a v1 cursor during cutover, the API contract must define whether to keep routing to v1 within the rollback window, force restart from page 1, or translate cursors using a tested strategy.

### 9.3. Shadow Reads and Canary

Once the v2 write stream has caught up, run **shadow reads**: for a small fraction of v1 read requests, issue the v2 query out-of-band without changing the primary response and compare outputs. Avoid blindly doubling every request under peak load.

Normalize outputs before comparing:

- Identical filter conditions, time ranges, and sort orders.
- Identical rules for hiding cancelled/deleted orders.
- Identical cursor/page-size semantics.
- Account for allowed lag between authoritative source and projection.
- Compare IDs, versions, statuses, and counts; separate data mismatches from pagination differences.

After shadow reads pass, enable v2 for a **canary** slice of traffic or a stable tenant cohort. Monitor p50/p95/p99, timeouts/unavailables, buckets queried per request, partition sizes, paging errors, mismatch rates, and fallback read counts.

## 10. Cutover, Rollback, and Cleaning Up the Old Path

A cutover plan should separate distinct stages:

| Stage | Write Source | Write v1 | Write v2 | Production Reads |
| --- | --- | --- | --- | --- |
| A. Schema prep | Yes | Yes | No or test only | v1 |
| B. Enable sync | Yes | Yes | Yes, via event/bridge | v1 |
| C. Backfill + catch-up | Yes | Yes | Yes + backfill | v1; shadow v2 |
| D. Canary | Yes | Yes | Yes | Partial v2, rest v1 |
| E. Cutover | Yes | Yes | Yes | v2 |
| F. Rollback window ends | Yes | Conditionally stopped | Yes | v2 |
| G. Cleanup | Yes | Retain per policy or drop once proven safe | Yes | v2 |

### 10.1. Criteria to Permit Cutover

Never use "backfill reached 100%" as the sole gate. Verify all of the following together:

1. All required token ranges/buckets have been scanned with durable checkpoints.
2. Live events have caught up to the defined watermark with zero data gaps.
3. Reconciliation meets parity thresholds by ID/version/payload; critical discrepancies are resolved.
4. Shadow reads/canary return accurate results including pagination and filters.
5. v2 latency, throughput, and partition sizes meet SLOs under representative load.
6. A feature flag/route exists to revert to v1, and **v1 continues receiving updates** throughout the rollback window.
7. On-call, dashboards, alerts, and runbooks cover the new pipeline.

### 10.2. Rollback Means Rerouting Reads, Not Dropping v2

If the v2 canary hits bugs, the fast recovery path is **routing reads back to v1**. Do not drop v2 immediately: keep the event pipeline running, fix v2 data, and diagnose root cause. If v1 writes were already stopped or v1 was dropped, rolling back becomes much harder; therefore, retiring the old table must wait until after an approved stability observation window.

If the API introduced new behavior relying on fields present only in v2, rollback may require additional translation or may not be achievable with a single flag. Backward-compatibility contracts must be designed upfront, especially for type or field-meaning changes.

### 10.3. When Can v1 Be Deleted?

Consider cleanup only after confirming:

- No application versions or batch jobs consume v1.
- No v1 cursors/page tokens remain within the supported window.
- v2 has run stably long enough and has proven rebuild/restore procedures.
- Late events and v1-related backfill/repair jobs are finished.
- Backups/retention satisfy audit and recovery policies.
- Dropping tables or purging data is planned, reviewed, and executed separately per operational policy.

In migrations, **cleanup is a separate risky deployment**, never bundled into enabling v2 reads.

## 11. Performance and Consistency When Writing Multiple Representations

Writing to v2 is not free. Every new order or status update can trigger writes to source, v1, v2, the event pipeline, and the reconciler. Using LWT on projections adds consensus latency, CPU, and network traffic. Concurrent backfills amplify write load further.

| Cost | Cause | Mitigation |
| --- | --- | --- |
| Write amplification | One business change produces multiple mutations/copies. | Limit projection count; retire unneeded views after rollback window. |
| Paxos/LWT contention | Multiple workers updating the same key/version concurrently. | Partition key routing and bound concurrency; evaluate serialized streams. |
| Hot partitions | Heavy customer writes hit one v1 partition or v2 bucket. | Analyze partition sizes; design query-appropriate buckets/sharding. |
| Disk/compaction/tombstones | Upserts, TTLs, deletes, and backfills grow SSTables/tombstones. | Monitor compaction, TTL, and retention; avoid redundant rewrites. |
| Read amplification | v2 API queries multiple buckets instead of one partition. | Build proper cursors/bucket indexes; cap buckets per request. |
| Catch-up lag | Event ingress outpaces projector throughput. | Batch sensibly, scale workers with care, monitor queues and retries. |
| Cluster overload | Backfill competes with APIs, repairs, or backups. | Token-range throttling, quotas, separate schedules, and halt thresholds. |

Consistency levels like `LOCAL_QUORUM` control replica acknowledgment per topology, yet **do not** create a transaction spanning source, v1, and v2. Quorum also cannot stop an older event version from overwriting a newer one if writes are unconditional.

During migration, measure **source write latency** separately from **projection lag**. If an API returns success once the source write is durable while projections update asynchronously, users may briefly see stale views. If the product requires immediate "read-your-writes" after an action, build an authoritative read path, version waiting, or an explicit consistency contract—never paper over the gap with a fixed `sleep`.

## 12. Observability and Incident Handling During Transition

Attach at least `operation_id`, `order_id`, `version`, and target representation type to each mutation. Avoid logging raw keys if they contain PII; use hashed IDs or controlled sampling instead.

### 12.1. Minimum Metrics

| Metric | Question It Answers |
| --- | --- |
| `source_change_rate` | How many valid source mutations happen per minute? |
| `event_capture_lag` | How long after source write does the update signal enter the pipeline? |
| `projection_apply_success_total` by version/schema | How many mutations are v1/v2 applying? |
| `projection_stale_event_total` | How many late events are discarded by version checks? |
| `projection_cas_conflict_total` | Is contention/worker overlap driving up LWT retries? |
| `projection_apply_error_total` and retry queue | Are failed events retained and retried? |
| `projection_lag_seconds` | How far behind source are the latest/critical records in v2? |
| `backfill_ranges_completed`, `backfill_failed_ranges` | Has the full target scope been scanned? |
| `reconciliation_mismatch_total` by category | Are missing, stale, extra, and value mismatches rising or falling? |
| `shadow_read_mismatch_rate` | Do v1 and v2 API responses match contractually? |
| `read_p95/p99` and `write_p95/p99` | Are backfill, LWT, and multi-bucket reads breaching SLOs? |

These metric names are **design suggestions**, not built-in defaults exported by Spring Boot or the Java Driver. Integrate Micrometer/Actuator, worker metrics, broker metrics, and actual Cassandra metrics appropriate to your versions.

### 12.2. Failure and Recovery Matrix

| Failure | Possible State | Recovery Action |
| --- | --- | --- |
| Source write timeout | Unknown whether source mutation applied. | Read/reconcile by operation ID, version, and suitable consistency. |
| Source written, event never emitted | Projection lacks the latest change. | Outbox/CDC with verified guarantees, or source-scanning reconciler repair. |
| Duplicate event delivery | Consumer sees the same version repeatedly. | Idempotent apply; zero duplicate side effects. |
| Event v9 arrives before v8 | Projection may receive old event after new. | Version-aware conditional writes; full-state snapshots. |
| Worker crashes after writing v1 | v2 may be missing data. | Per-projection retry/replay with durable checkpoints. |
| Backfill overwrites live event | v2 row regresses in version. | Block via proven version CAS/ordering and run reconciliation. |
| Key-relocation failure | One order appears in two partitions. | Old-key cleanup, membership reconciliation, old/new key events. |
| CDC retention expires | Event segment gone before catch-up. | Re-run reconciliation scan; establish a new watermark per runbook. |
| Cutover breaks pagination | Old cursor incompatible with v2 query. | Revert reads to v1, fix cursor versioning; keep dual projections running. |
| Cluster running repair/backup | p99/timeouts/backfill lag climb. | Throttle backfill/concurrency; protect SLOs and maintenance windows. |

## 13. What Must Testing Prove?

A unit test checking that `monthBucket()` formats strings properly is only the start. When a migration involves multiple workers and real CQL, integration tests against test Cassandra are required to prove concurrency invariants.

### 13.1. Minimum Test Cases

1. **Initial dataset:** backfill v1/v2 from `orders_by_id` produces the right new keys and row counts.
2. **Normal update:** source v1 -> v2; both projections reflect the new status/version.
3. **Duplicate delivery:** send the same v8 snapshot twice; v2 stays at v8 with no duplicates.
4. **Out-of-order:** send v9 then v7/v8; projection ends at v9.
5. **Backfill race:** backfill reads v7, live v8 applies first, backfill v7 arrives later; v2 does not regress.
6. **CAS race:** two workers both read v7 and write v8/v9; retry logic converges on the higher version.
7. **Ambiguous timeout:** simulate dropped response after LWT, replay event with same ID; no doubled side effects.
8. **Partial migration:** v1 write succeeds, v2 fails; worker or reconciler repairs v2.
9. **Key relocation:** `customer_id` changes; only the row at the new key remains valid after cleanup and reconciliation.
10. **Cancellation/deletion:** stale events do not resurrect a cancelled order once terminal state is recorded.
11. **Multi-bucket paging:** correct sort order with no drops or duplicates across page/bucket boundaries.
12. **Cutover/rollback:** toggle read flag v2 -> v1 -> v2 while both projections remain maintained.
13. **Schema and compatibility:** old and new app versions coexist without misparsing fields/enums.
14. **Load and operations:** under backfill + API traffic + repair/compaction, p95/p99 and lag stay within limits.

### 13.2. Distinguishing Test Environments

| Test Type | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Pure Java unit tests | Bucket logic, version validation, read/write routing, state handling. | Cassandra LWT, mappings, CQL, and networking. |
| `@DataCassandraTest` + test Cassandra | Mapping/repository/template, CQL conditional writes, single-node behavior. | Multi-replica quorum, cross-AZ failover, production scale. |
| Integration tests with broker/CDC | Replays, duplicates, catch-up, retry queues, checkpoints. | All node-loss cases if topology is not representative. |
| Concurrency/fault-injection on test cluster | CAS contention, timeouts, coordinator failover, consistency level effects. | Production RPO/RTO if dataset is tiny. |
| Load tests and shadow-read canary | Throughput, p99, hotspots, real-query pagination. | Absolute correctness without data reconciliation. |

In tests, run destructive/backfill operations on **isolated** keyspaces and clusters. Never rely on `@Transactional` to roll back Cassandra state after each test.

### 13.3. Invariants to Assert

Express invariants to test and monitor:

```text
I1: Every order_id has one valid authoritative state.
I2: Authoritative version increases monotonically with each valid update.
I3: For an unchanged projection key,
    version_projection never decreases when processing stale/duplicate events.
I4: Once the pipeline catches up and reconciliation finishes,
    every valid order has exactly one expected representation in v2.
I5: Repeatedly processing the same operation_id produces no duplicate side effects.
I6: During the rollback window, v1 still serves queries within committed freshness.
I7: After cutover, v2 cursors/queries serve the exact expected dataset and ordering.
```

Note that I4 is a post-catch-up target, not an invariant that holds instantaneously while asynchronous projections are updating. Tests must distinguish **safety** (never regressing versions or corrupting owners) from **liveness** (missing data eventually gets repaired).

## 14. Common Mistakes in Cassandra Migrations

### 14.1. "Writing to one more table finishes the migration"

Dual-writing two projections only produces copies. Without events/replay, failover handling, and reconciliation, a brief glitch between two writes can leave one copy missing data permanently.

### 14.2. "Using `@Transactional` to roll back both tables"

Spring Data Cassandra does not turn multi-partition repository writes into rollbackable JDBC/JPA transactions. Design for eventual consistency, conditional writes, or a source system with genuine transactional guarantees.

### 14.3. "Whichever record has a newer timestamp is more accurate"

Producer and consumer wall clocks can skew. Cassandra last-write-wins on mutation timestamps is not **business versioning**. Enforce monotonic event versions and proper concurrency checks.

### 14.4. "Backfill finished means v2 has all updates"

Backfill reads across multiple points in time, not an automatic cluster-wide snapshot. Updates occurring mid-scan or delayed events must be caught up and reconciled.

### 14.5. "v1 row count equals v2 proves data matches"

Counts do not detect identical versions with different statuses, offsetting extra and missing rows, or orders placed in the wrong bucket. Verify keys, versions, and payloads across representative samples and full scopes.

### 14.6. "LWT on v2 is an ACID transaction for the whole system"

LWT only enforces conditions on mutations within its supported scope. It does not span two projections in different partitions, an event broker, or a payment API.

### 14.7. "Delete old rows right at cutover"

Users may still hold v1 cursors, older app instances may still read v1, and the rollback window has not closed. Cleanup must be a separate phase after zero dependencies are proven.

### 14.8. "Just add more workers to clear lag"

Adding consumers can amplify contention on the same order/partition, LWT retries, disk I/O, and p99 latency. Measure hot keys, duplicate rates, effective concurrency, and cluster headroom before scaling.

## 15. Decision Process When Adding a New Representation

When a team needs a schema change or new query table in Cassandra, follow this order:

1. **Clarify the reason for change.** What is the new query? Where does the old partition key fail? How are real partition sizes/hotspots, paging, and SLOs affected?
2. **Diagram all representations.** List the authoritative source, read tables, identity keys, and update flows.
3. **Lock down the change contract.** Decide on versions, full-state snapshots vs. deltas, old/new keys, deletion semantics, and event retention.
4. **Choose the update-maintenance mechanism.** Direct dual-write with retries/reconciliation; or event/CDC/outbox with verified replayability.
5. **Define ordering and idempotency.** Ensure late events cannot regress versions and retries cannot duplicate side effects.
6. **Create schema and run controlled backfill.** Execute by token range/bucket with checkpoints, rate limits, and error handling.
7. **Catch up and reconcile.** Confirm zero gaps, key/version/payload parity, and lag within SLO.
8. **Shadow read, canary, cutover.** Compare results, verify paging and performance, and shift traffic reversibly.
9. **Maintain the rollback window.** Keep updating v1, monitor errors, and support legacy cursors/consumers.
10. **Separate cleanup.** Retire the old projection only after all data, operational, and backup/retention constraints are satisfied.

### Self-Check Questions

1. Why does adding `month_bucket` to the primary key require creating a new table representation instead of just `ALTER TABLE`?
2. What bug occurs when a version 7 backfill writes after a version 8 consumer? Why do CQL timestamps not automatically guarantee business order?
3. Under what condition is "keep the highest version" valid? Why can it fail with delta events?
4. If `orders_by_id` persisted a change but the broker event was lost, what mechanism ensures v2 eventually converges?
5. Why do `@Transactional` or logged batches not solve a write pipeline spanning source + v1 + v2 + Kafka?
6. When moving `customer_id` from A to B, is upserting into partition B enough?
7. After a timeout on an LWT operation, what must retry logic do before concluding no mutation occurred?
8. Why are 100% backfill completion and matching row counts still insufficient to switch reads to v2?
9. How must an API using v1 paging state behave after reads migrate to v2 buckets?
10. When is it safe to stop writing v1 and drop the old table without losing rollback capability?

**Key takeaway:** Transitioning between Cassandra data representations must be designed as **a repeatable, reconcilable, and read-reversible synchronization process**. Spring Data Cassandra provides repository, template, and CQL access, yet does not provide cross-partition ACID transactions or automatic change replay. A clear source of truth, stable events/versions, out-of-order handling, checkpointed backfills, reconciliation, and SLO-gated cutover form the foundation for evolving schemas while preserving distributed-system correctness.
