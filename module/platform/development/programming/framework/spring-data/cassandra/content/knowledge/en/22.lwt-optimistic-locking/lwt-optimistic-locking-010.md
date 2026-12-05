# Consensus Overhead and Contention on the Same Partition

## 1. When Correctness Comes at the Cost of Distributed Coordination

**Spring Data Cassandra** lets applications interact with Apache Cassandra via `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, and the Java Driver. Most regular `INSERT`/`UPDATE` statements in Cassandra have **upsert** semantics and reconcile by write timestamp; they do not automatically check whether the value in the database still matches what the application read. When business logic requires an operation **to succeed only if a condition still holds**, Cassandra provides **lightweight transactions (LWT)** via CQL `IF` clauses.

For example, a seat at a show can only be reserved for **one** customer:

```text
Seat A12 is available.
Customer 1: wants to hold A12.
Customer 2: also wants to hold A12.

Only one request may create the initial reservation record.
The other request must learn the seat is already taken rather than silently overwriting it.
```

With `INSERT ... IF NOT EXISTS`, Cassandra runs a **Paxos**-family consensus protocol across the relevant replicas. This differs fundamentally from regular writes: the coordinator does not merely broadcast the mutation and wait for the required ACK count, it must also **coordinate conditional state and write proposals**.

The cost of that choice shows up in:

- Extra coordination work and network exchanges compared to unconditional mutations.
- Requiring responses from a replica set according to **serial consistency** in the conditional phase and normal consistency for the corresponding phase of the operation.
- Potential extra coordination rounds or retries when LWTs compete.
- Any partition receiving continuous LWTs from many clients becoming a **consensus hotspot**.
- An LWT timeout not meaning `applied=false`; the client may not know the proposal's final outcome.

```mermaid
flowchart TD
    A["Multiple requests holding the same seat"] --> B["Same partition key"]
    B --> C["LWT / Paxos coordination"]
    C --> D["One proposal may be applied"]
    C --> E["Other proposals conflict / wait / retry"]
    D --> F["Latency, CPU, network"]
    E --> F
    F --> G["p95/p99 and timeouts spike under concentrated load"]
```

**Core point:** no consistency level, Spring annotation, or timeout value turns a **real point of contention** into a cheap operation. You must understand the exact **contention domain**, then manage data keys, concurrent writers, retries, and business contracts.

## 2. Two Cost Layers: LWT Execution and LWT Contention

### 2.1. Cost Even Without Competitors

A regular write:

```sql
UPDATE shop_lab.orders_by_id
SET status = 'PAID'
WHERE order_id = ?;
```

differs from:

```sql
UPDATE shop_lab.orders_by_id
SET status = 'PAID'
WHERE order_id = ?
IF status = 'PENDING';
```

The second statement does not just write `PAID`: it must verify the `PENDING` state under Cassandra's conditional protocol. Hence, even with a single writer, it carries extra coordination overhead.

| Aspect | Unconditional Write | Write with `IF` / LWT |
| --- | --- | --- |
| Prior value condition | Not checked atomically | Checked inside conditional protocol |
| Paxos consensus | Not used for regular CQL mutations | Runs consensus coordination |
| Round trips | Typically fewer | Typically more, depending on version/optimizations |
| Confirmation result | Mutation succeeds or execution error | Returns `[applied] = true/false` on valid response |
| Latency | Depends on replicas, load, and topology | Adds conditional/consensus latency; grows under contention |
| Value provided | Fast writes per Cassandra model | Preserves "write only if condition holds" invariant |

**Do not hardcode** that LWT always takes a fixed number of network rounds, such as "four round trips." Cassandra versions and Paxos optimizations can change the actual path; the only way to know latency on your system is to **measure with your exact Cassandra distribution/version, RF, datacenter, and workload**.

### 2.2. Extra Cost When Many Proposals Contend on One Partition

Suppose 100 concurrent requests all send:

```sql
INSERT INTO reservations_by_seat (...)
VALUES (...)
IF NOT EXISTS;
```

on **the exact same primary key**. The conditional mechanism can apply only the eligible creation request; the remaining requests may see `[applied]=false`, wait, or hit errors/timeouts under heavy load.

Easy-to-confuse points:

- `applied=false` is a **valid conditional outcome**, not necessarily a Paxos error.
- A **contention timeout/error** reflects difficulty completing coordination, unlike a confirmed false condition.
- On timeout, **never assume** the proposal was not applied.
- Blind retries by all 99 losing requests amplify load even though the seat is definitely already claimed.
- Raising request timeouts only makes clients wait longer; it **does not reduce the number of contenders for the same key**.

## 3. Contention Domain: Primary Key, Partition Key, and Replicas

In Cassandra, the **partition key** determines where data is distributed; the same partition is managed by a single replica set. LWT coordinates consensus state within the scope of the relevant partition. Therefore, it is not only two updates to the exact same cell that contend: **multiple LWTs on different rows within the same partition** can also cause contention across that coordination domain.

Consider a table grouping every seat of an event into one partition:

```sql
-- Single-node local example schema; production needs proper replication.
CREATE KEYSPACE IF NOT EXISTS tickets_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS tickets_lab.seats_by_event (
    event_id uuid,
    seat_id text,
    holder_id uuid,
    state text,
    PRIMARY KEY ((event_id), seat_id)
);
```

In this table:

```text
Partition key: event_id
Clustering key: seat_id

(event_42, A01) -> same partition event_42
(event_42, A02) -> same partition event_42
(event_42, A03) -> same partition event_42
...
```

Even when 1,000 customers reserve **1,000 different seats**, they still hit **the same partition** for that event. With regular writes, a huge/hot partition is already a risk. When every seat also uses LWT, **concentrating the consensus domain on one partition** makes matters worse.

```mermaid
flowchart LR
    A["LWT seat A01"] --> P["Partition event_42"]
    B["LWT seat A02"] --> P
    C["LWT seat A03"] --> P
    D["LWT seat A04"] --> P
    P --> R["Same replica set / coordination state"]
```

> **Do not conflate two concepts:** *same partition key* is a distribution and coordination-domain issue; *same row/same condition* also causes logical contention because everyone wants the same resource. Redesigning partitions can reduce contention **across different seats**, but cannot eliminate competition **among customers wanting the same seat A12**.

### 3.1. Splitting Partitions by Independently Invariant Resources

If the true invariant is "at most one holder per `(event_id, seat_id)`," the schema can use both fields as a **composite partition key**:

```sql
CREATE TABLE IF NOT EXISTS tickets_lab.reservation_by_seat (
    event_id uuid,
    seat_id text,
    holder_id uuid,
    request_id uuid,
    state text,
    created_at timestamp,
    PRIMARY KEY ((event_id, seat_id))
);
```

Now each seat of each event gets **its own partition**, keeping LWTs for `A01`, `A02`, and `A03` from piling onto one partition just for sharing `event_id`. Hashing the composite partition key also spreads load across token ranges/replica sets depending on cluster topology.

**Trade-off:** if the UI wants to display the entire seat map for an event, a per-seat lookup table is not an optimal read model for fetching **all seats of an event**. You may need a separate `seats_by_event_section` table updated/reconciled independently, read-side caching, or an aggregated view; never issue cluster-wide scans to assemble the seat map on every request.

### 3.2. "Sharding Reservation Keys" Can Break Uniqueness

Suppose seat A12 is written randomly across 8 shards:

```text
reserve(event_42, A12, shard=2) -> IF NOT EXISTS: true
reserve(event_42, A12, shard=6) -> IF NOT EXISTS: true
```

If shard is part of the partition key and each client picks one randomly, two LWTs on **two different partitions** can both succeed. **Uniqueness is broken.**

Only shard if you preserve the rule: **all competing requests for the same invariant must route to the exact same condition key**, such as a shard computed **deterministically from the same resource ID**. For a single-seat problem, using `(event_id, seat_id)` directly as the partition key is much easier to prove correct.

## 4. Hands-On: CQL Seat Reservation with LWT

### 4.1. Why Not Just Use Upsert?

With:

```sql
INSERT INTO tickets_lab.reservation_by_seat
    (event_id, seat_id, holder_id, request_id, state)
VALUES (?, ?, ?, ?, 'HELD');
```

two clients writing the same `(event_id, seat_id)` can both receive write acknowledgments; the final data is reconciled by timestamp instead of honoring the single-owner rule.

Adding the condition:

```sql
INSERT INTO tickets_lab.reservation_by_seat
    (event_id, seat_id, holder_id, request_id, state)
VALUES (?, ?, ?, ?, 'HELD')
IF NOT EXISTS;
```

The result includes `[applied]`: if the row did not exist yet, one reservation is accepted; subsequent calls for the same key cannot recreate the row via `IF NOT EXISTS` while the record exists.

`IF NOT EXISTS` **protects only the key being written**; it does not prove tickets remain for the **whole event**, does not check how many tickets a user has already bought, and does not create an atomic transaction between payment and seat holding.

### 4.2. A Simple Workflow

```mermaid
sequenceDiagram
    participant U1 as Customer 1
    participant U2 as Customer 2
    participant API as ReservationService
    participant DB as Cassandra LWT
    U1->>API: Hold(event_42,A12,request_X)
    U2->>API: Hold(event_42,A12,request_Y)
    API->>DB: INSERT IF NOT EXISTS (request_X)
    API->>DB: INSERT IF NOT EXISTS (request_Y)
    DB-->>API: One request applied=true
    DB-->>API: Other request applied=false
    API-->>U1: Success or conflict, per actual outcome
    API-->>U2: Success or conflict, per actual outcome
```

The order in the diagram only illustrates **two competing requests**; it does not guarantee the customer who sent HTTP first will win. Fairness contracts, time-ordered queues, or user prioritization are **the application's responsibility**, not automatic byproducts of Paxos.

### 4.3. Expiring Holds: TTL Is Not a Complete Lock

You can apply TTL to eligible reservation columns:

```sql
INSERT INTO tickets_lab.reservation_by_seat
    (event_id, seat_id, holder_id, request_id, state)
VALUES (?, ?, ?, ?, 'HELD')
IF NOT EXISTS
USING TTL 300;
```

This example illustrates **a ~300-second lifetime** for the written values. TTL does not replace payment processing, seat confirmation, or ownership checks; upon expiration, Cassandra uses expiry/tombstones rather than instantly erasing bytes from every replica.

If payment sends a **late request after the hold expired and someone else already claimed the seat**, the application must enforce a conditional **request/owner/version token** to avoid confirming the wrong owner. Workflows needing strong leases/fencing must implement conditional version/token mechanisms and track real time; **never treat TTL as a full-featured distributed lock**.

## 5. Normal Consistency and Serial Consistency

LWT has two commonly confused settings:

| Type | Examples | Meaning |
| --- | --- | --- |
| **Normal consistency** | `LOCAL_ONE`, `LOCAL_QUORUM` | Response threshold for normal read/write phases in Cassandra |
| **Serial consistency** | `SERIAL`, `LOCAL_SERIAL` | Serial/Paxos coordination scope for conditional operations |

In a keyspace with RF=3 in the local DC, `LOCAL_QUORUM` is a majority of **2/3** replicas in that DC; `LOCAL_SERIAL` controls the serial phase of LWT within the local scope. Choose based on topology and consistency needs, especially in multi-datacenter deployments.

Java Driver example:

```java
BoundStatement statement = prepared.bind(
    eventId, seatId, holderId, requestId
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);
```

These two setters serve **different roles**. Never pass `LOCAL_SERIAL` into the normal CL setter as if it were a stronger `LOCAL_QUORUM`.

### 5.1. RF=1 Does Not Test Multi-Node Consensus Cost

In a single-node RF=1 local environment, conditional statements still follow LWT semantics, but there is no three-replica network path like an RF=3 cluster. Laptop benchmarks can **misjudge latency** and miss replica loss, Paxos contention, or failover behavior.

To validate production SLAs, test at minimum on a **representative topology**, matching driver config, network latency, RF, DCs, workload, and expected contention.

### 5.2. LWT Does Not Protect Writers That Bypass LWT

If seat holding uses `IF NOT EXISTS` while an admin job runs:

```sql
UPDATE tickets_lab.reservation_by_seat
SET holder_id = ?
WHERE event_id = ? AND seat_id = ?;
```

that job has **bypassed the ownership guard condition**. Normal writes with timestamps can subsequently mutate the value. You cannot put LWT on a single endpoint and claim the entire system enforces the invariant.

Every write path on the same resource must follow a **unified policy**: create, confirm, cancel, expire, import/backfill, and admin tasks. LWT is a mechanism; **domain invariants** must be upheld by the architecture.

## 6. Java Driver and Spring Data Cassandra: Measuring LWT Properly

### 6.1. Adapter Using `PreparedStatement` and `ResultSet.wasApplied()`

Java 17+ / Java Driver 4.x example, with Spring-managed `CqlSession` injected into the service:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

@Repository
public class SeatReservationDao {

    private final CqlSession session;
    private final PreparedStatement createHold;
    private final PreparedStatement findHold;

    public SeatReservationDao(CqlSession session) {
        this.session = session;
        this.createHold = session.prepare("""
            INSERT INTO tickets_lab.reservation_by_seat
                (event_id, seat_id, holder_id, request_id, state)
            VALUES (?, ?, ?, ?, 'HELD')
            IF NOT EXISTS
            """);
        this.findHold = session.prepare("""
            SELECT holder_id, request_id, state
            FROM tickets_lab.reservation_by_seat
            WHERE event_id = ? AND seat_id = ?
            """);
    }

    public HoldResult tryHold(
            UUID eventId, String seatId, UUID holderId, UUID requestId) {

        BoundStatement statement = createHold.bind(
            eventId, seatId, holderId, requestId
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        if (result.wasApplied()) {
            return HoldResult.CREATED;
        }

        // Runs only when applied=false is actually received.
        // A separate read after LWT is not an atomic snapshot.
        Row current = session.execute(
            findHold.bind(eventId, seatId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        ).one();

        if (current != null
                && requestId.equals(current.getUuid("request_id"))
                && holderId.equals(current.getUuid("holder_id"))) {
            return HoldResult.ALREADY_HELD_BY_THIS_REQUEST;
        }
        return HoldResult.CONFLICT;
    }
}

enum HoldResult {
    CREATED,
    ALREADY_HELD_BY_THIS_REQUEST,
    CONFLICT
}
```

Key characteristics:

1. Both CQL statements are **fixed templates**; `PreparedStatement` is reused while each request builds a new `BoundStatement`.
2. `tryHold(...)` inspects the **real LWT response** via `wasApplied()`.
3. `applied=false` triggers a read to classify *same request* vs. *conflict with another request*. Values may still change after the LWT because the re-read is not an extended transaction.
4. If `session.execute(...)` **throws a timeout/exception**, the method **does not convert it to `CONFLICT`**; the service must handle the unknown outcome.
5. `LOCAL_QUORUM`/`LOCAL_SERIAL` is only an **illustrative policy**; replace it with an evidence-backed policy for your real topology.

`ResultSet.wasApplied()` makes conditional results explicit with the Java Driver. With `@Query`/`@Modifying` on repositories, do not implicitly assume a `void` method conveys `[applied]` or current values; verify the contract of your Spring Data Cassandra version. When you need exact differentiation among `applied=false`, timeouts, and current data, a Driver adapter like the one above is usually easier to control.

### 6.2. Distinguishing Success, Conflict, and Unknown Outcomes

| `execute` Result | Technical Classification | Business-Layer Handling |
| --- | --- | --- |
| `wasApplied() == true` | Condition applied | Confirm hold, proceed to next step |
| `wasApplied() == false` | Condition unmet | Read current state, return held-by-self or conflict |
| Request timed out / response lost | **UNKNOWN**: unsure whether applied | Reconcile by `requestId`; never force to false |
| Insufficient replicas for consistency | `Unavailable` / availability error | Inspect cluster; return temporary error or queue |
| Driver/client overloaded | Resource or load-limit failure | Admission control, deadlines, system protection |

If the first attempt applied successfully yet the response was lost, retrying the same `IF NOT EXISTS` may receive `applied=false` **because the first request already created the row**. The application needs `requestId` to recognize *already held by this very prior submission*, rather than wrongly telling the user "another customer took the seat."

## 7. Optimistic Locking and `@Version` Also Suffer Contention

Spring Data Cassandra can support entity optimistic locking via `org.springframework.data.annotation.Version` on appropriate APIs/versions. When modifying a versioned entity, the framework uses a conditional check to prevent silent overwrites; fundamentally, this conditional write path also pays **LWT's cost and contention**.

```java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("inventory_by_sku")
public class Inventory {
    @PrimaryKey("sku")
    private String sku;

    private long available;

    @Version
    private Long version;

    protected Inventory() {}
    // Entity getters/setters/constructors.
}
```

Suppose 500 checkout requests concurrently modify **one SKU**:

```text
All read version = 12
   ↓
All call save(version = 12)
   ↓
One version change can apply
Remaining requests hit optimistic-lock conflicts
   ↓
If all re-read and immediately retry: conflict storm
```

An `inventory_by_sku` table keyed by `sku` **can become a hotspot** if system-wide traffic competes for inventory of one wildly popular SKU. `@Version` ensures **updates are not silently lost**, rather than scaling hot-row throughput infinitely.

**Important distinction:** an optimistic-lock error from the framework (e.g., `OptimisticLockingFailureException` on supported APIs) may reflect a **valid conflict**, not a cluster failure. Never wrap every `save` in an unbounded automatic retry `catch`.

For resources with strictly guaranteed total counts, splitting inventory across random buckets without allocation rules can cause **overselling**. If adopting allocation/escrow/bucketed capacity, prove that total allocated units never exceed true capacity and design quota transfers across buckets; sharding alone does not enforce global invariants.

## 8. Viewing Cost Across Three Load Shapes

To evaluate LWT, do not measure only requests/second. Ask **how many requests share a partition** and **how many actually compete on the same condition**.

| Hypothetical Workload | Partition Distribution | Potential Outcome |
| --- | --- | --- |
| 1,000 req/s across 1,000 distinct seats, each seat its own partition | Wide, few collisions | LWT still incurs coordination cost, yet per-partition contention is low |
| 1,000 req/s across 1,000 distinct seats, sharing partition `event_id` | One hot partition | Coordination/partition pressure rises even without contending on the same seat |
| 1,000 req/s all targeting seat A12, one partition | Same key / same condition | Many `applied=false`, waits/timeouts, or retries; a resource cannot have 1,000 owners |
| 1,000 req/s across 10 SKUs, one SKU gets 90% | Heavily skewed distribution | One SKU dictates p99; total SKU count hides the hotspot |

The RPS numbers above are **illustrative workloads only**, not Cassandra throughput benchmarks. The same total request volume with a different **key distribution** yields vastly different latency and conflict rates.

### 8.1. Relationship Between Arrival Rate and Latency

An intuitive indicator: if a hot key receives 200 LWTs/s and each request holds coordination resources for a nontrivial duration, **concurrent** in-flight requests can climb rapidly; contention further stretches service time, compounding backlog.

In a steady-state system, Little's law applies:

```text
L = λ × W

L : average number of requests currently in the system
λ : average served throughput (requests/s)
W : average time a request spends in the system (s)
```

For example, `λ = 200/s` and `W = 0.05 s` yields roughly `L = 10` in-flight requests on average. This is a **steady-state average relationship**, not a formula predicting lock wait times, Paxos round counts, winning proposals, or maximum capacity of a partition. An overloaded system with growing queues cannot be modeled mechanically with that equation.

**p99 tail latency** and client wait times are usually far more sensitive than p50 on hot partitions. A single-threaded benchmark running `INSERT IF NOT EXISTS` on random keys will completely miss an on-sale conflict storm.

## 9. Factors That Worsen Contention

### 9.1. Every Client Retries at Once

When ticket sales open, many requests hit conflicts or timeouts simultaneously. If the gateway, service, and driver **all retry automatically** without coordinating deadlines, load multiplies:

```text
1 original request
 -> gateway retries 3 times
 -> each time service retries 3 times
 -> driver retries/coordinates underneath

Actual total requests can dwarf original requests.
```

Mitigations:

- Distinguish **business conflicts** (`applied=false`) from **transient errors**.
- Do not retry `applied=false` if the condition genuinely failed and business logic has no new state to try.
- Use **exponential backoff with jitter**, a max attempt cap, and an overall deadline when retries make sense.
- Never stack unbounded retries across multiple layers; designate a **retry owner** per error category.
- For LWT timeouts, prioritize **querying receipts by request ID / reconciliation** before re-executing side effects.

Backoff reduces synchronized collision timing; it **does not create another seat A12**. Once the invariant is claimed by someone else, return a clear conflict.

### 9.2. Hot Partitions Due to Schema, Not Only LWT

A partition containing hundreds of thousands or millions of clustering rows carries its own read/write, compaction, and tombstone costs. Adding heavy LWTs there creates both a **data-model hotspot** and a **consensus hotspot**.

A small partition is not automatically cheap if all throughput hits a single key; conversely, a partition with little data updated by LWT thousands of times/s still runs hot. Measure **traffic per partition and partition size** as two independent dimensions.

### 9.3. Conditional Writes on a Global Singleton Table

Anti-pattern example:

```sql
CREATE TABLE global_counters (
    counter_name text PRIMARY KEY,
    value bigint,
    version bigint
);
```

If every request in the system runs `UPDATE ... IF version = ?` on `counter_name='orders_total'`, all requests contend on one partition. That creates a **global consensus bottleneck** that caps throughput.

For near-real-time dashboard counts, consider **event aggregation**, bucketed metrics, or eventual consistency. When absolute real-time accuracy on a global cap is mandatory, choose a quota/allocation architecture capable of proving the invariant rather than expecting Cassandra LWT to scale horizontally with node count on one key.

### 9.4. Multiple Coordinators Do Not Eliminate Contention

Clients can spread requests across multiple coordinators; those coordinators still must coordinate with **the same partition's replica set**. Spreading load across 10 coordinators does not magically create 10 independent locks on the same seat/SKU.

Load balancing remains essential for the cluster, but does not replace **key design** and application-layer **admission control**.

## 10. Reducing Contention via Key Design and API Architecture

### 10.1. Design Around the Smallest Possible Invariant

Ask: **at what exact scope does the condition truly need atomicity?**

- "One seat held by at most one person" → partition by **one seat in one event**.
- "One idempotency key belongs to one request" → partition by **request ID**.
- "One coupon code issued to one customer" → partition by **coupon code**.
- "Each customer buys at most 2 tickets" → invariant per **customer + event**; different from per-seat invariants and may need its own source of truth/quota.
- "Whole event sells only 10,000 tickets" → **event-wide global** invariant; you cannot just split by seat and assume the total sum is automatically protected at every step.

A good partition key keeps **independent decisions** out of the same consensus domain. When an invariant truly demands a global decision, acknowledge serialization cost and design quotas/escrow/preallocation or a dedicated coordination service where appropriate.

### 10.2. Avoid Hot Keys on Steps That Do Not Need Consensus

Do not use LWT on every action just to "feel safer":

| Need | Is LWT Needed? | Typical Direction |
| --- | --- | --- |
| Write immutable telemetry with stable ID | Usually no | Keyed upsert / idempotent write |
| Add display status to a read model | Not necessarily | Async projection + retry/reconciliation |
| Create at most one claim for a seat | **Likely yes** | `INSERT IF NOT EXISTS` by seat key |
| Update uncontended description text | Depends on invariant | Regular partial update |
| Contended `PENDING → PAID` state transition | **Likely yes** | `UPDATE ... IF` or appropriate `@Version` |
| Count views on a hot item | Avoid LWT per view by default | Event stream, aggregation, bucketing |

### 10.3. Admission Control and Backpressure

Even with an ideal schema, when thousands of users compete for one seat, losing LWT attempts can still surge. An API can shed pressure early:

1. **Rate limit** by account, request ID, event, and resource.
2. **Deduplicate in-flight** requests matching `(event, seat, requestId)` per instance; remember local caches are not a cluster-wide source of truth.
3. **Queue / waiting room** for bursty sales events; publish clear fairness rules.
4. **Cap concurrency** targeting hot keys or a single event.
5. **Fast reject** when fresh state shows the resource is already claimed, while still treating Cassandra LWT as the final arbiter for granting ownership.
6. **Load shedding** with clear status codes when capacity is exceeded rather than queueing indefinitely.

Caches serve only to **filter clearly futile requests** and improve UX; caches can be stale and must never replace LWT checks when granting ownership.

## 11. Handling Retries and Unknown Outcomes by Request ID

A key LWT pitfall is:

```text
Client A:
  INSERT seat A12 IF NOT EXISTS
       ↓
  Cassandra already applied=true
       ↓
  response timed out / lost

Client A retries:
  INSERT seat A12 IF NOT EXISTS
       ↓
  applied=false
```

If the API returns "seat already taken by someone else" based on false, it is wrong: the owner may be Request A itself.

### 11.1. Keep Request IDs Stable

The `reservation_by_seat` schema includes `request_id`. After a timeout:

- Never generate a new `request_id`.
- Read state by the exact seat key with an appropriate consistency level.
- If `request_id` and `holder_id` match, the request can be treated as already holding the seat per contract.
- If they differ, return conflict; note that reading right after a timeout can still encounter races/freshness limits depending on consistency.
- If uncertain, return a **pending/unknown** state and reconcile; do not trigger extra external side effects.

### 11.2. Bounded Retries, Not an "LWT Storm"

Illustrative policy:

```text
if applied == true:
    return CREATED
if applied == false:
    verify ownership / return CONFLICT
if timeout:
    check receipt by stable requestId
    if still unknown:
        bounded retry with jitter OR return PROCESSING
if unavailable/overloaded:
    honor deadline, backpressure, surface transient error
```

This is an **orchestration guideline**, not a copy-paste-safe retry loop. Retry paths must account for Cassandra version, driver retry policy, statement idempotence, and business side effects. Retrying a conditional statement with a stable ID can yield **different results** (`true` then `false`), even while the "create at most one hold" goal is preserved; inspect request identity before inferring the final outcome.

### 11.3. Avoid Fake "Idempotence"

Never set `.setIdempotent(true)` on every LWT just so the Driver retries more aggressively. The idempotent flag is a **declaration** of safe repeatability, not proof that every business side effect is protected.

This is especially dangerous in flows like:

```text
Hold seat -> charge payment -> send email -> write audit event
```

LWT only guards the claim on the seat's partition; charge/payment/email/audit must each have **independent idempotency and state**. If a crash occurs mid-flow, the service needs an outbox/workflow or reconciliation rather than treating "LWT applied=true" as proof the entire transaction completed.

## 12. Counting and Measuring Contention Properly

Analyze three categories separately: **requests failing the condition**, **requests hitting coordination contention**, and **requests failing due to infrastructure**. Looking at a single total `errors` or `applied=false` counter is insufficient.

### 12.1. Minimal Metric Set

| Metric / Group | Interpretation | Signal to Watch |
| --- | --- | --- |
| LWT request rate by query family | Conditional operations executed | Bursts hitting one key family |
| Applied true/false | Business condition outcome when response arrives | False climbs when many compete for scarce resources |
| p50/p95/p99 end-to-end LWT latency | Real API tail latency | p99 diverges sharply from p50 |
| Timeout / Unavailable / overload | Missing valid outcome or insufficient replicas/capacity | UNKNOWN rises; retry storm risk |
| Coordination/Paxos metrics if exposed | Coordination health | Retries/contention and backlog |
| Top partition keys / key-frequency skew | Where is traffic concentrating? | One event/SKU/seat dominates total traffic |
| In-flight requests and queue depth | Are requests piling up? | Admission control needs tightening |
| Retry count by layer | Amplification across client/gateway/driver | One original request spawning many attempts |
| Regular write vs. LWT latency | Overhead of conditions | Measured under matching topology/data |
| Divergence across read models | Source-of-truth LWT is right, views lag | Reconciliation backlog |

**Actual metric names vary by Cassandra version/distribution, Driver, Spring Boot, and monitoring stack.** Some versions expose specific CAS contention, latency, or Paxos metrics; inspect your actual runtime rather than assuming every metric in the table exists with a fixed name.

### 12.2. Do Not Confuse `applied=false` with Infrastructure Errors

On a sale day where 50,000 customers want 1,000 seats, thousands of `applied=false` responses can be the **correct result** — many customers genuinely did not get a seat. Only when p99 spikes steeply, timeouts rise, and replicas overload does that signal the system **is failing to handle the burst efficiently**.

Analyze the `applied=false` rate alongside:

- Real contention: one key or many keys?
- Idempotent replay rate of the **same request ID**.
- `applied=false` due to a seat claimed **before the request arrived** vs. lost mid-race.
- Timeouts and latency across **both true and false branches**.
- Impact of caching, fast reject, and admission control.

Do not try to optimize "so every LWT returns applied=true" when the domain inherently allocates scarce resources.

### 12.3. Protect Sensitive Data in Observability

When grouping by hot partitions, never put raw emails, phone numbers, or secret tokens into logs or metric labels. Use safe resource keys or controlled hashes, and bound label cardinality so metrics systems do not become another hotspot. Enable tracing selectively because of its overhead.

## 13. Benchmarking: Include a Contention Axis, Not Just Throughput

A useful benchmark compares:

1. Regular writes by primary key across many distributed keys.
2. LWTs across many distributed keys with minimal contention.
3. LWTs across multiple rows in **the same partition**.
4. LWTs targeting **the exact same row**.
5. Single-row LWTs with production-like retry/burst policies.

**Keys, RF, cluster topology, consistency, payloads, page size, and read/write ratios must be controlled** so results reflect the exact variable under study.

### 13.1. Illustrative Workload Matrix

| Scenario | Key Count | Distribution | Purpose |
| --- | ---: | --- | --- |
| A | 100,000 | Uniform, each key its own partition | Baseline LWT coordination with low contention |
| B | 1,000 | Uniform, each key its own partition | Impact of higher request density per key |
| C | 1,000 clustering rows | All in one partition | Measure partition-level contention domain |
| D | 1 | All traffic on one key | Stress test conflicts and hot keys |
| E | 1,000 | Zipfian, 1% of keys take most traffic | Simulate realistic hotspots |

Never hammer a single key with `INSERT IF NOT EXISTS` throughout a benchmark and conclude "Cassandra cannot handle write contention" from `applied=false` results: after the very first creation, every remaining request simply **sees the condition is already false**. To measure **real update contention**, build tests with intentional state/version transitions or controlled fresh claim rounds, distinguishing valid false outcomes from coordination errors.

### 13.2. Testing Procedure

1. Provision a Cassandra cluster representative of production RF/partitioning/DCs, seed data, and replication/consistency policies.
2. Warm up connection pools, prepared CQL, and JVM; exclude startup warmup from steady-state latency unless SLAs include cold starts.
3. Step up RPS **with bounded concurrency**, not unbounded firing.
4. Collect `applied=true`, `applied=false`, timeouts, latencies, and retry amplification.
5. Test **bursts** like sale-opening spikes rather than only flat steady loads.
6. Compare partition-by-event vs. partition-by-seat schemas under **the same invariant logic**.
7. Test load shedding, rate limits, queues, and backoff with jitter; measure completion rates within deadlines.
8. Record p99, CPU/network, participating replicas, queues, and tombstones/compaction where relevant.
9. Test failure modes: replica down, packet delay, timeouts, rolling restarts, and recovery.
10. Decide based on **SLOs and business correctness**, not merely peak client RPS.

### 13.3. What Constitutes a Good Outcome?

For an event with only 1,000 seats, "at most 1,000 valid claims, zero double bookings, clear conflict responses, and latency within SLO" is the right goal rather than "every request succeeds." Ticketing systems absorb bursts through orchestration/queues and UX rather than trying to push more LWTs onto one seat.

## 14. Testing Spring Data and LWT Under Contention

### 14.1. Simple Logic Test on Local Cassandra

With a fresh seat key:

1. Call `INSERT IF NOT EXISTS` the first time; expect `applied=true`.
2. Call a second time with a **different request ID**; expect `applied=false`.
3. Call again with the **original request ID**; expect to detect the same owner after reading the receipt.
4. Verify final `holder_id`/`request_id` was not overwritten by losing requests.
5. Clean up or isolate test keys cleanly between runs.

A single RF=1 Cassandra node suffices to verify **basic semantics**, but cannot test multi-replica coordination latency or Paxos failure modes.

### 14.2. Concurrent Test: Same Partition vs. Different Partitions

Pseudocode example:

```text
barrier = all workers start together
for each worker:
    result = INSERT seat A12 IF NOT EXISTS
collect:
    applied_true_count
    applied_false_count
    timeout_or_error_count
read final ownership
```

Assuming all responses are valid, the row starts empty, and no deletes/TTLs intervene, expect **exactly one** creation succeeds and no other request creates an extra owner. If timeouts occur, **client-observed** `applied=true` counts may differ from actual mutations applied; reconcile using final state/`requestId`.

Switch to 100 distinct seats:

- Schema `PRIMARY KEY ((event_id), seat_id)` so all 100 seats share one partition.
- Schema `PRIMARY KEY ((event_id, seat_id))` so seats occupy independent partitions.

Compare latency/timeout statistics and contention differences rather than merely counting final rows.

### 14.3. Testing Optimistic Locking with `@Version`

When using `@Version` entities on supported Spring Data Cassandra APIs:

1. Read two entity copies with the same key and version.
2. Have both writers attempt concurrent saves.
3. Verify only one change from the old version is accepted; the other writer receives a conflict/optimistic locking failure per contract.
4. Have the losing writer re-read, check domain rules, and decide whether to proceed.
5. Scale concurrent writers on **one SKU** and then across **multiple SKUs** to observe contention.
6. Ensure no other writers bypass `@Version` via regular CQL.

Never guess initial version numbers or exception classes across all versions; verify on your exact dependency BOM and application schema.

### 14.4. Fault-Injection and Unknown-Outcome Tests

In a multi-replica environment:

- Intentionally drop responses **after the mutation may already have applied**.
- Verify the client does not treat timeouts as `applied=false`.
- Retries keep **stable request IDs** and never double-charge or double-hold.
- Verify the service returns pending/unknown when unverified.
- Test `LOCAL_QUORUM`/`LOCAL_SERIAL` with a replica down or slow network.
- After cluster recovery, reconcile state and read models.

Never shut down replicas or inject network faults in production; run these tests in recoverable environments separate from RF=1 labs.

## 15. Boundaries Across Multiple Tables and Multiple Invariants

A real ticketing workflow typically touches:

```text
reservation_by_seat   -> who currently holds the seat?
seats_by_event_view   -> seat map displayed to users
payment_by_request    -> payment for the request
inventory_by_event    -> remaining seat count statistics
```

An LWT on `reservation_by_seat` protects only the condition on **the seat key**. It does not automatically:

- Update `seats_by_event_view` synchronously across all replicas.
- Charge or roll back a request to an external payment provider.
- Atomically decrement total remaining seats in another table.
- Enforce per-customer purchase quotas stored in another partition.
- Immediately evict the seat from indexes, search, caches, and all read models.

Therefore, the application service needs an **explicit source of truth** and workflow:

```mermaid
flowchart TD
    A["API Hold seat"] --> B["LWT reservation_by_seat"]
    B -->|"applied=true"| C["Record request/receipt"]
    B -->|"applied=false"| D["Classify held-by-self / conflict"]
    C --> E["Update read models asynchronously or under control"]
    E --> F["Reconcile and retry when a step fails"]
    C --> G["Payment step with independent idempotency"]
    G --> H["Confirm seat by owner/request token"]
```

Spring's `@Transactional` does not turn these Cassandra tables into a relational ACID transaction. Logged batches and conditional batches have specific semantics and limits; never lump independent partitions/tables into a batch assuming you got **one global consensus lock**.

If requirements involve multi-account financial invariants or exact real-time global quotas across partitions, **re-evaluate the overall architecture**, possibly using a dedicated orchestration service or storage engine supporting the required transactions; do not stretch LWT beyond its guarantees.

## 16. Common Mistakes and Investigation Steps

| Symptom / Misconception | Possible Cause | Direction to Fix |
| --- | --- | --- |
| "Adding nodes will scale one seat's TPS infinitely" | Same seat still hits the same replica/consensus domain | Throttle writers, queue, and separate independent invariants |
| "Two different seats cannot contend" | Shared partition key `event_id` | Partition by seat or use valid bucketing |
| "Random sharding removes all locks" | Same seat split across partitions breaks uniqueness | Map one resource deterministically to one key |
| "`applied=false` counted as infrastructure error" | Condition genuinely no longer held | Separate business conflicts from timeouts |
| "LWT timeout treated as nothing written" | Response lost after apply | Reconcile by request ID; return unknown outcome |
| "Immediate mass retries after conflict" | Retry storm on the same partition | Don't blindly retry false; use jitter/bounded budget |
| "`@Version` on hot SKU causes heavy conflicts" | Many writers read the same old version | Bound concurrency; re-read per domain rules |
| "LWT p99 is high even though RF1 lab was fast" | Lab benchmark lacked real topology/network | Test RF3/multi-DC matching production |
| "`LOCAL_SERIAL` treated as regular read CL" | Confused serial and normal consistency | Use the right setters/policies |
| "Using LWT for all telemetry writes" | Paying unnecessary consensus overhead | Keyed upsert/append with idempotency |
| "Using cache's 'seat available' as final decision" | Cache can be stale | LWT is the arbiter of ownership |
| "Read model still shows seat free after claim" | Two-table sync is not atomic | Source-of-truth lookup / reconciliation / projection |
| "Got `applied=true` then payment failed" | Two systems share no transaction | Receipts/workflows + proper compensation |
| "Driver retries inflate real request count" | Overlapping retries across layers | Assign retry owner, metrics, and deadlines |

**Suggested diagnostic steps:**

1. Verify **the CQL actually includes `IF`**, the right partition key, and the expected `CqlSession`/profile.
2. Separate **`false`** from timeouts/unavailable; never lump into one "failures" metric.
3. Inspect **request distribution by partition key**, not just aggregate traffic.
4. Trace retries across gateway, service, client, and driver using `requestId`.
5. Measure p95/p99 for **same-key** vs. **multi-key** workloads in the same environment.
6. Check replica health, local DC, RF, normal/serial consistency, and coordination metrics.
7. If the data model funnels independent decisions into one partition, fix the keys and plan read-model migrations/backfills.
8. If all clients genuinely compete for one invariant, **throttle incoming demand** and revisit the allocation architecture.

## 17. Practice Exercises

**Exercise 1 — Identify Contention Domains.** Table `seats_by_event` has `PRIMARY KEY ((event_id), seat_id)`. One thousand customers reserve 1,000 distinct seats in the same event; another 1,000 customers compete for only seat A12. Distinguish partition-level contention from same-condition conflict in both scenarios.

**Exercise 2 — Key Design.** Change the reservation table to `reservation_by_seat` with `PRIMARY KEY ((event_id, seat_id))`. Why does giving each seat its own partition distribute LWT load? If the UI needs a 20,000-seat event map, what read model should you design and what trade-offs must you accept?

**Exercise 3 — Sharding and Uniqueness.** A developer adds `randomShard(0..7)` to the key of `INSERT ... IF NOT EXISTS` to boost throughput. Demonstrate with two requests why two owners can hold the same seat. Write a deterministic key mapping instead.

**Exercise 4 — Writing a Java DAO.** Write a `PreparedStatement` for `INSERT IF NOT EXISTS`, bind `eventId`, `seatId`, `holderId`, `requestId`, set normal/serial CL, and inspect `wasApplied()`. Distinguish `CREATED`, `CONFLICT`, and `UNKNOWN` on timeout.

**Exercise 5 — Idempotency After Timeout.** The client's first seat hold succeeded, but the response was lost. The retry receives `applied=false`. Design how to recognize an already-succeeded request via `requestId` and current state lookup.

**Exercise 6 — Benchmark Comparison.** Design a test matrix for 1,000 LWT/s across (a) 1,000 distributed partitions, (b) 1,000 rows in one partition, and (c) one row. Which metrics will you collect to isolate coordination cost vs. contention?

**Exercise 7 — Retry Storm.** Gateway retries 2x, service retries 3x, and client retries 2x on a timeout. Analyze how one original request causes amplification; propose a retry owner, overall deadline, jittered backoff, and admission control.

**Exercise 8 — Hot SKU Inventory.** One SKU is purchased by 500 concurrent customers with `@Version` on the inventory entity. Why does correct optimistic locking still generate heavy conflicts? Propose a way to reduce contention while proving zero overselling.

**Exercise 9 — TTL and Late Confirmation.** A seat hold has a 300-second TTL. The payment request arrives after the hold expires and someone else claimed the seat. Why is checking `state='HELD'` alone insufficient? Add a conditional owner/request/version token.

**Exercise 10 — Multiple Read Models.** The seat-hold LWT succeeds, while updating `seats_by_event_view` fails. Describe the response, retry/idempotency, divergence between source-of-truth and stale screens, and the reconciliation workflow.

### Self-Check Questions

1. How do regular writes and LWTs differ in data coordination?
2. Why does LWT incur overhead even with zero competing writers?
3. What is a partition-key contention domain?
4. Can different clustering rows in the same partition create shared LWT pressure?
5. Why do multiple coordinators not eliminate a single-key hotspot?
6. Does an LWT returning `applied=false` mean Cassandra errored?
7. Can an LWT timeout occur after the mutation already applied?
8. Why can a second `IF NOT EXISTS` retry return false even though this very request already claimed the seat?
9. Which two consistency categories do `LOCAL_QUORUM` and `LOCAL_SERIAL` belong to?
10. How can you shard without breaking uniqueness invariants?
11. When do you need a queue/waiting room instead of adding more parallel writers?
12. `@Version` detects conflicts, yet does it automatically make hot-SKU updates faster?
13. Why can measuring total throughput without key-frequency skew lead to wrong conclusions?
14. Does an LWT on the source-of-truth table automatically synchronize payments and display tables?
15. Which tests must run on a multi-replica cluster instead of local RF=1?

## Conclusion

In **Spring Data Cassandra**, LWT enforces **atomic conditions within the scope of a properly designed key/partition** via Paxos-style coordination. Its cost includes not just a few extra checks, but also **round trips, normal/serial consistency, replica consensus state, and contention when multiple requests hit the same partition**. Requests/second alone cannot predict performance: load spread evenly across partitions behaves completely differently from load funneled into one event, SKU, or seat. Design **partition keys around the smallest possible invariant**, avoid randomly sharding one resource across keys in ways that break uniqueness, and apply **rate limits, bounded concurrency, queues, backpressure, stable request IDs, and controlled retries** for hot keys. Track `[applied]` separately from timeouts, measure p95/p99 by key distribution, and test on clusters with realistic RF/topology. LWT guards write conditions—it **does not automatically create transactions across read models and external services**; business orchestration, idempotency, and reconciliation remain the application service's responsibility.
