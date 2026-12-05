# Combining Read and Write Levels for Data Visibility Requirements in Spring Data Cassandra

## 1. Start from the business question, not the consistency level name

Suppose a Spring Boot application uses **Spring Data Cassandra** to store order states. After the user clicks **Pay**, the API writes `state = 'PAID'` and reports success. Immediately afterward, the UI calls an API to read the order again.

The key question is: **must the next read necessarily observe the state just written?**

Two screens can have completely different requirements:

- The recently updated order details page: the user expects to see **the value they just saved**.
- A view-count statistics board: can accept values **a few seconds behind** in exchange for better latency and availability.

In **Apache Cassandra**, we choose a **consistency level (CL)** for **each read or write operation**. CL determines **how many replicas must respond successfully** before the coordinator reports the result. Therefore, when designing data visibility, you should not speak of "reading at `ONE`" or "writing at `QUORUM`" in isolation, but evaluate the **read–write level pair**, topology, and concurrent write scenarios.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_CASSANDRA** module. Its scope covers combining read and write levels in applications using entity mapping, repositories, `CassandraTemplate`, and CQL queries, while keeping in mind query-driven table design, partition keys, paging, and performance control.

**Objectives:**

1. Understand `replication factor`, replicas, coordinators, `read CL`, `write CL`, and quorum.
2. Explain the **`R + W > RF`** condition in a simple model with replicas in the same scope.
3. Choose CL pairs suited to **read-after-write**, tolerated lag, or availability during node failures.
4. Recognize the risk of reading and writing in **two different datacenters** with `LOCAL_QUORUM`.
5. Distinguish **reading an acknowledged write** from **linearizability**, optimistic concurrency, and LWT.
6. Configure CL on Java driver statements and understand the scope of control in Spring Data Cassandra.
7. Properly handle timeouts, uncertain outcomes, retries, TTL, tombstones, and testing under replica failures.

## 2. Three core concepts: RF, coordinator, and CL

### 2.1. Replication factor (RF)

**RF** indicates how many copies of each partition's data are placed according to the keyspace's replication strategy. In a datacenter with `RF = 3`, each partition typically has three replicas according to the cluster's placement scheme.

~~~mermaid
flowchart LR
    A[Spring Boot Client] --> B[Cassandra Coordinator]
    B --> C[Replica 1]
    B --> D[Replica 2]
    B --> E[Replica 3]
~~~

**RF is not the number of healthy nodes** and not the number of nodes the application connects to. A cluster can have more nodes than RF, yet a given partition is replicated according to the keyspace strategy.

### 2.2. Coordinator

The coordinator is the node receiving the CQL request from the driver and coordinating communication with the relevant replicas. It is not necessarily one of the partition's replicas. Coordinator/route selection is influenced by the driver, token metadata, and load balancing.

### 2.3. Consistency level

**Write CL** specifies the response threshold required before the coordinator reports a write operation as successful.

**Read CL** specifies the response requirement needed for the coordinator to complete a read operation.

An example with RF = 3 in **one datacenter**:

| CL | Replicas required to respond in basic model | Notes |
| --- | ---: | --- |
| `ONE` | 1 | Fewer mandatory responses; may observe stale data |
| `TWO` | 2 | Requires two responses |
| `THREE` | 3 | Requires three responses |
| `QUORUM` | 2 | Majority of RF = 3 |
| `ALL` | 3 | Does not tolerate any missing replica response |

With **multi-datacenter**, distinguish global `QUORUM`, `LOCAL_QUORUM` for the current datacenter, `EACH_QUORUM` for writes, and `LOCAL_ONE` / `ONE`. These names cannot be swapped merely because replica counts happen to coincide in an example.

**Key point:** CL is a requirement on **replica responses for a single request**, not a clause meaning "data is locked system-wide" or "every other request will instantly see the same value."

## 3. Quorum formula and overlap between read and write sets

### 3.1. Quorum of a replica group

For a group with replication factor `RF`, the majority threshold is:

\[
Q = \left\lfloor \frac{RF}{2} \right\rfloor + 1
\]

| RF | Quorum Q | If both operations require quorum, total R + W |
| ---: | ---: | ---: |
| 1 | 1 | 2 |
| 3 | 2 | 4 |
| 5 | 3 | 6 |

In a **simple model with a fixed replica set**, for every write-acknowledging replica set (size `W`) and every read-answering replica set (size `R`) to **necessarily overlap**, we need:

\[
\boxed{R + W > RF}
\]

Example with RF = 3:

- Write `W = 2` and read `R = 2`: `2 + 2 = 4 > 3`, so the two sets cannot be completely disjoint.
- Write `W = 1` and read `R = 1`: `1 + 1 = 2 \le 3`, so the read may query a replica that has not received the new write.
- Write `W = 2` and read `R = 1`: `2 + 1 = 3`, **not enough** to guarantee overlap.
- Write `W = 3` and read `R = 1`: `3 + 1 = 4 > 3`, overlap exists, but writes require every replica to reply.

~~~mermaid
flowchart TB
    A[RF = 3: replicas A, B, C] --> B[Write QUORUM: A + B acknowledge]
    A --> C[Read QUORUM: B + C respond]
    B --> D[Replica B is in both sets]
    C --> D
    D --> E[Read has a basis to observe the acknowledged write]
~~~

### 3.2. Limits of the formula

**`R + W > RF` is a way to reason about overlap between replicas, not a theorem guaranteeing that all Cassandra operations are linearizable.**

The formula is useful when:

1. Operations involve the **same partition/data** and the **same replica group** under consideration.
2. The write has **returned success** at level `W`.
3. The subsequent read completes at the corresponding level `R`.
4. There are no anomalies such as concurrent writes with conflicting timestamps, unsettled topology changes, or uncertain state from a timeout.

Cassandra uses timestamps and version reconciliation rules to pick values. Having a replica in both sets provides data overlap, but does not mean the application is guaranteed **a strict linear execution order across all reads and writes**. To protect competitive conditions like "update only if version is still 7," see **LWT/CAS** in a later section.

## 4. Comparison table of R/W pairs in a single datacenter with RF = 3

For comparison, assume both operations target **one partition**, within the **same datacenter with RF = 3**, with no competing writers and replicas behaving under normal conditions.

| Write CL | Read CL | W + R | Mandatory overlap? | Trade-off |
| --- | --- | ---: | --- | --- |
| `ONE` | `ONE` | 2 | **No** | Better latency/availability, may read older version |
| `ONE` | `QUORUM` | 3 | **No** | More expensive read, still insufficient for overlap |
| `QUORUM` | `ONE` | 3 | **No** | Majority write, a read can still hit a lagging replica |
| `QUORUM` | `QUORUM` | 4 | **Yes** | Common balance for read-after-write visibility in the same scope |
| `ALL` | `ONE` | 4 | **Yes** | Cheaper read, write struggles to succeed when a replica is missing |
| `ONE` | `ALL` | 4 | **Yes** | Write acknowledged more easily, read loses availability when a replica is missing |
| `ALL` | `ALL` | 6 | **Yes** | Strict response requirements, high cost/availability impact |

No pair is "best for the entire application." A statistics endpoint may tolerate lag; a "write then immediately read" endpoint may need a quorum pair; an overwrite-safe write endpoint needs **LWT in addition**, not just higher CL.

**Note:** `QUORUM + ONE` or `ONE + QUORUM` may happen to return the new value in practice, but **overlap is not guaranteed by the formula**. Do not design mandatory read-after-write requirements relying on that luck.

## 5. First requirement: tolerating stale reads

Example: an engagement summary table updated frequently, where the UI displays approximate numbers and accepts brief lag. The application may choose:

~~~text
Write: ONE
Read : ONE
RF   : 3 (single datacenter in this example)
~~~

**What you gain:**

- Requiring only one replica acknowledgment per operation generally imposes fewer response constraints than `QUORUM`.
- Some operations can still complete when too few replicas exist for quorum, depending on cluster state.

**What you must accept:**

- Reading right after writing may observe stale data.
- Two consecutive reads may observe different states if different replicas answer.
- Replication/repair helps data converge via Cassandra's mechanisms, yet **there is no guarantee every replica updates simultaneously when a ONE write returns success**.
- A client seeing a new number and then an older number can happen when reads hit unsynchronized replicas.

Therefore, the product/API must intentionally express "data may lag." If a screen **must** display the exact just-saved change, merely adding UI delay or retrying `ONE` repeatedly is not a consistency guarantee.

### 5.1. Do not pick ONE solely to reduce latency

Latency also depends on partition size, coordinator, tombstone count, networking, row count, page size, and cluster load. A broad `ALLOW FILTERING` scan at `ONE` can still be slower than a proper partition-key query at `LOCAL_QUORUM`.

## 6. Second requirement: subsequent reads must see the acknowledged write

With a single datacenter at RF = 3, the pair typically considered is:

~~~text
Write: LOCAL_QUORUM
Read : LOCAL_QUORUM
RF   : 3 in the datacenter serving both operations
~~~

Suppose a user updates a row in `orders_by_id`:

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Write API
    participant C as Cassandra
    participant R as Read API
    U->>W: Pay for order
    W->>C: Write state=PAID, LOCAL_QUORUM
    C-->>W: Success after local DC quorum
    W-->>U: Write succeeded
    U->>R: GET /orders/{id}
    R->>C: SELECT, LOCAL_QUORUM same DC
    C-->>R: Row reconciled by replica/timestamp
    R-->>U: Observed state
~~~

Within that datacenter's group of three replicas, write quorum has at least two confirming replicas and read quorum requires at least two responses. Because the two sets **must intersect**, this combination supports **read-after-write for a successful write**, under the stated assumptions.

**Do not escalate the wording to "all operations are linearizable":** concurrent writes, timestamps that do not reflect real-time order, deletes/TTLs, applications reading and writing in two different DCs, or a timed-out write can still occur. Those cases require dedicated modeling and testing.

### 6.1. Verify both the write path and the read path

Setting `LOCAL_QUORUM` only on `save(...)` while leaving `findById(...)` at default `ONE` yields `W=2, R=1`. Then `R+W>RF` does not hold. Conversely, raising only read CL while writes remain `ONE` is also insufficient.

**Key lesson:** explicitly document the **read/write CL pair for the same business journey**; do not stop at an isolated setting.

### 6.2. Clearly define "success" and "read after"

When the requirement is "after HTTP 200 from the write command, the next read request must see the new data," verify:

- HTTP 200 is returned **only after Cassandra writes successfully** at the required CL.
- The read request **truly happens afterward** and uses the matching read CL.
- Both target the same **keyspace/table/partition** and the same datacenter scope.
- No other actor overwrote in between with a newer or anomalous timestamp.
- No cache outside Cassandra returns stale data (HTTP cache, Redis, service cache, etc.).

Cassandra CL cannot fix a stale application cache or a routing bug hitting a different table.

## 7. Third requirement: ultra-fast reads, but writes must confirm on all replicas

In a single datacenter with RF = 3, one might consider:

~~~text
Write: ALL
Read : ONE
R + W = 1 + 3 = 4 > 3
~~~

When a write **succeeds at `ALL`**, all involved replicas had to respond. A later `ONE` read generally has a basis to observe that data, assuming no competing mutations/timestamps cause divergence.

**Major trade-off:** a single unresponsive replica prevents `ALL` writes from **completing successfully**. If the business needs continuous writes during node failures, this is usually a poor choice despite the low read CL.

The reverse direction:

~~~text
Write: ONE
Read : ALL
~~~

makes writes easier to acknowledge, yet makes reads **depend on every replica**; if any replica is unavailable, reads can fail. Thus, optimizing performance purely via formulas without accounting for **availability and node failures** leads to flawed designs.

## 8. Fourth requirement: multi-datacenter and cross-region visibility

Suppose a keyspace uses `NetworkTopologyStrategy` with two datacenters:

~~~sql
-- Example for a cluster with enough eligible nodes in each DC.
CREATE KEYSPACE app_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_a': 3,
    'dc_b': 3
};
~~~

The names `dc_a`/`dc_b` and RFs are study assumptions; use real DC names and real topology. Each partition has **three replicas in DC A** and **three replicas in DC B**.

### 8.1. LOCAL_QUORUM only protects the local DC's replica set

If a service in DC A writes at `LOCAL_QUORUM`, it waits for a quorum **in DC A**, typically **two of the three A replicas**.

If an immediate read is routed to **DC B** and reads at `LOCAL_QUORUM`, it waits for **two of the three B replicas**. Those two sets are **not the same group**, so `2 + 2 > 3` cannot be used to infer overlap. DC B may not yet have received the new update as expected by the user.

~~~mermaid
flowchart TB
    W[Write API in DC A] --> A1[DC A: A1]
    W --> A2[DC A: A2]
    A1 --> ACK[Write LOCAL_QUORUM satisfied]
    A2 --> ACK
    R[Read API in DC B] --> B1[DC B: B1]
    R --> B2[DC B: B2]
    B1 --> READ[Read LOCAL_QUORUM satisfied]
    B2 --> READ
    ACK -. No mandatory overlap .-> READ
~~~

**Conclusion:** writing `LOCAL_QUORUM` in one DC + reading `LOCAL_QUORUM` in **another** DC does not automatically guarantee instant cross-DC read-after-write.

### 8.2. Three ways to handle cross-datacenter requirements

**Option A — Session affinity/read-local:** for requests that must immediately read recently written data, keep reads in the **same DC** where the write was acknowledged at `LOCAL_QUORUM`. Pay attention to failover routing, application sessions, and caches.

**Option B — Widen the acknowledgment scope:** depending on requirements and topology, an `EACH_QUORUM` write (for **writes**) requires quorum in **every suitably configured datacenter**. Then a `LOCAL_QUORUM` read in any DC has a quorum-acknowledged replica set in that very DC. In return, writes depend on **each DC's** availability, increasing latency and reducing availability during WAN/DC outages.

**Option C — Cluster-wide quorum for both reads and writes:** use `QUORUM` over the entire replica set. With total RF = 6, global quorum is **4** and `4 + 4 > 6`, so overlap exists under the global model; in return, cross-DC responses and higher latency may be incurred. **Do not** mix a global quorum write with a local quorum read and casually apply the global overlap formula: a local read queries only that DC's replicas.

Which option to pick depends on SLAs, single-DC fault tolerance, topology, degree of immediate visibility required, and concurrent write characteristics. No solution is free.

### 8.3. During failover, the read-after-write contract can change

If writes occur in DC A at `LOCAL_QUORUM` and all traffic shifts to DC B right after a WAN incident, the application must not assume DC B **has received every write DC A just acknowledged**. Explicitly define RPO/RTO, DC switchover policy, what clients observe, and reconciliation or stale-read tolerance after failover.

## 9. Consistency levels to distinguish

| CL | Applies to | Practical meaning to remember |
| --- | --- | --- |
| `ONE` | Read/write | One replica responds per CL scope rules |
| `LOCAL_ONE` | Read/write | One replica in the local datacenter |
| `TWO`, `THREE` | Read/write | Exact replica count; must fit RF/topology |
| `QUORUM` | Read/write | Quorum across the global replica set |
| `LOCAL_QUORUM` | Read/write | Quorum of the **local datacenter** |
| `EACH_QUORUM` | **Write** | Quorum in each datacenter per appropriate replication strategy |
| `ALL` | Read/write | Every involved replica must respond |
| `ANY` | **Write** | May acknowledge via an accepted hint without any target replica replying; unsuitable for immediate-read promises |
| `SERIAL`, `LOCAL_SERIAL` | **LWT serial phase** | Used for conditional operations; does not replace regular read/write CL |

### 9.1. Why is ANY frequently misunderstood?

`ANY` is a **write consistency level** and can return success via hinted handoff when target replicas have not directly received the mutation. Therefore, "ANY write succeeded" cannot be interpreted as "a normal replica already stores the data and a ONE read will immediately see it."

If business logic demands that a success response corresponds to immediately readable data, **do not use ANY to bypass visibility requirements**. Hinted handoff also has its own storage/replay/retention limits and is not a permanent durability mechanism replacing repair.

### 9.2. How does LOCAL_ONE differ from ONE?

`LOCAL_ONE` explicitly requires a response from the local datacenter. In multi-DC setups, this helps keep reads/writes close to the client under the routing policy. Even so, `LOCAL_ONE` still requires only **one replica**, providing no quorum overlap when both reads and writes use `LOCAL_ONE` at RF = 3.

## 10. Linearizability, timestamps, and "last-write-wins" are not the same thing

### 10.1. Overlap does not prevent business-level lost updates

Suppose two workers read the same order state `CREATED`:

~~~text
T0: A reads CREATED (LOCAL_QUORUM)
T1: B reads CREATED (LOCAL_QUORUM)
T2: A writes PAID (LOCAL_QUORUM) and succeeds
T3: B writes CANCELLED (LOCAL_QUORUM) and succeeds
~~~

**Both writes can report success** if they are unconditional CQL `UPDATE`s. Quorum gives each operation the required CL replica responses, but **does not stop writer B from overwriting the business state A just updated**.

To enforce "transition state only if state is still CREATED":

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?
IF state = 'CREATED';
~~~

This is a **lightweight transaction (LWT)**. It returns `[applied]` indicating whether the condition held. LWT solves a specific **consensus/compare-and-set** problem; it does not mean all regular read/write operations are linearizable.

### 10.2. Timestamps decide how competing writes reconcile

Cassandra uses cell/mutation timestamps to decide the winning value when multiple conflicting versions exist under system rules. If two clients have clock skew or supply custom timestamps out of order, a write **arriving later in wall-clock time** is not necessarily chosen as the latest value after reconciliation.

Hence, do not infer from a `LOCAL_QUORUM/LOCAL_QUORUM` pair that "the write sent later always wins" when concurrent writers or custom timestamps exist. Strategies to consider:

- Synchronize system clocks across relevant nodes/clients.
- Do not invent random or backdated timestamps without fully understanding the impact.
- Use `IF version = ?` or `IF state = ?` when business logic requires CAS.
- Separate **business state machines** from telemetry data where last-value-wins is acceptable.

### 10.3. TTL, DELETE, and read repair

A value with a TTL can expire after its duration; deletes produce tombstones. While replicas are still converging, read/reconciliation phases and repair mechanisms help determine what data is observed. **Read repair is not a guarantee that "every ONE read is always up to date,"** and exact behavior depends on Cassandra version, schema, and cluster state.

Do not assume "with QUORUM there are never tombstones, conflicts, or lagging data." Design TTLs/deletes and repairs according to operational needs.

## 11. Selecting a CL pair using a requirements matrix

Instead of starting from a number, describe the **desired level of visibility**:

| Requirement | Starting point to evaluate | What else to verify |
| --- | --- | --- |
| Dashboard tolerating lag | `ONE/ONE` or `LOCAL_ONE/LOCAL_ONE` | Stale-read tolerance, retries, replica repair |
| User reads back right after an acknowledged write in the **same DC** | `LOCAL_QUORUM/LOCAL_QUORUM` with RF = 3 in that DC | Caches, concurrent writers, timestamps, topology |
| Cheap reads, writes strictly bound to every replica | `ALL/ONE` within the same RF scope | Write availability when a node fails |
| Cheap writes, reads requiring every replica | `ONE/ALL` within the same RF scope | Read availability and latency |
| Read-after-write when traffic may shift **DCs** | Consider `EACH_QUORUM` write + per-DC `LOCAL_QUORUM` read, or global quorum for both | WAN, failover SLA, which scope quorum covers |
| Must not overwrite state changed by another writer | LWT `IF version = ?` or `IF state = ?` | `SERIAL/LOCAL_SERIAL`, contention, idempotency |
| Uniqueness by business key | Properly keyed table + `IF NOT EXISTS` | Uniqueness scope, auxiliary table operations |
| Append-only event logs, tolerant of delay | Lower CL may fit | Replay/idempotency, lost responses, resilience |

This is a **starting point for design and testing**, not a default configuration table for every cluster. In particular, clarify in team docs whether **write CL comes before read CL or vice versa**; when communicating, write `W=LOCAL_QUORUM, R=LOCAL_QUORUM` in full rather than ambiguous shorthand like "Q/Q."

## 12. Spring Data Cassandra example: model and key-based CQL

### 12.1. Table designed for finding orders by ID

~~~sql
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    total_cents bigint,
    updated_at timestamp
);
~~~

In a real system, `app_ks` and its replication strategy must be created upfront to match operational topology. This table serves queries **by a single `order_id`**, and should not be assumed suitable for queries filtering by `state` or sorting by `updated_at`.

### 12.2. Entity and repository

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("state")
    private String state;

    @Column("total_cents")
    private Long totalCents;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderRow() {}

    public OrderRow(UUID orderId, UUID customerId, String state,
                    Long totalCents, Instant updatedAt) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.state = state;
        this.totalCents = totalCents;
        this.updatedAt = updatedAt;
    }

    public UUID getOrderId() { return orderId; }
    public UUID getCustomerId() { return customerId; }
    public String getState() { return state; }
    public Long getTotalCents() { return totalCents; }
    public Instant getUpdatedAt() { return updatedAt; }
}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRow, UUID> {
    // Inherits save(...) and findById(...).
}
~~~

The repository provides key-based CRUD APIs; **it does not automatically turn `findById(...)` into "read latest data" in every topology**. Actual operations use the consistency configured at the driver/template/repository level per application version and may have per-query override options.

**Must verify:** different Spring Data Cassandra versions differ in how default CL, query options, or annotation/method-level settings apply. Never assert that an annotation overrides consistency for all `save`/`findById` paths without checking the API docs and emitted CQL/statements.

## 13. Configuring read/write levels on Java driver 4.x

When you need certainty about the CL of **each CQL statement**, Java driver 4.x lets you set it at the statement level. You can use a Spring-managed `CqlSession` and prepare queries once:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

public final class OrderCqlGateway {
    private final CqlSession session;
    private final PreparedStatement upsert;
    private final PreparedStatement select;

    public OrderCqlGateway(CqlSession session) {
        this.session = session;
        this.upsert = session.prepare(
            "INSERT INTO app_ks.orders_by_id " +
            "(order_id, customer_id, state, total_cents, updated_at) " +
            "VALUES (?, ?, ?, ?, ?)"
        );
        this.select = session.prepare(
            "SELECT order_id, customer_id, state, total_cents, updated_at " +
            "FROM app_ks.orders_by_id WHERE order_id = ?"
        );
    }

    public void save(OrderRow order) {
        session.execute(upsert.bind(
                order.getOrderId(),
                order.getCustomerId(),
                order.getState(),
                order.getTotalCents(),
                order.getUpdatedAt()
            ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM));
    }

    public Optional<OrderRow> find(UUID orderId) {
        Row row = session.execute(
            select.bind(orderId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        ).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderRow(
            row.getUuid("order_id"),
            row.getUuid("customer_id"),
            row.getString("state"),
            row.isNull("total_cents") ? null
                : row.getLong("total_cents"),
            row.getInstant("updated_at")
        ));
    }
}
~~~

Both methods use **the same CL in the same DC** and operate on `order_id`. They demonstrate explicit CL selection rather than a CAS solution. A regular `INSERT` can still upsert or face last-write-wins with competing writers.

**Notes to run successfully:**

- The example uses **Java driver 4.x**, `OrderRow` from the previous section, and the prepared schema.
- `CqlSession` must point to the right cluster/keyspace; the CQL already uses the qualified table name `app_ks.orders_by_id`.
- The driver's local datacenter name must match the actual topology.
- `PreparedStatement` is created **once** in the constructor; `BoundStatement` is a new instance per operation.
- `Row.getInstant(...)` corresponds to CQL `timestamp`. Normalize time precision to milliseconds if exact round-trip comparison is needed.
- Never close `CqlSession` after each call; let Spring or the session-owning component manage its lifecycle.

### 13.1. Service bean without owning a shared session

In a Spring application, you can register the gateway as a bean:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderCqlGatewayConfig {
    @Bean
    OrderCqlGateway orderCqlGateway(CqlSession session) {
        return new OrderCqlGateway(session);
    }
}
~~~

**Do not create another session** if Spring Boot already provides the corresponding `CqlSession` bean. If the application has multiple sessions/keyspaces, use `@Qualifier` so gateways and repositories target the right cluster/keyspace. Even a valid CL pair is an architectural bug if writes go to `catalogSession` and reads go to `billingSession`.

### 13.2. Default CL and per-statement overrides

The driver supports configuring a **default consistency** and overriding it per statement. When an operation requires a stricter level than the default, calling `setConsistencyLevel(...)` on the **executed bound statement** is easy to observe in examples.

Do not rewrite every query down to the driver layer just to change CL. When using `CassandraRepository`/`CassandraTemplate`, prefer the query options/consistency mechanisms supported by your **exact Spring Data Cassandra version**, then verify with integration tests or statement option inspection. When ultra-specific control is needed, an explicit CQL gateway can be used.

## 14. Scenario: write timeout and uncertain outcome state

A common mistake is treating `WriteTimeout` as proof that the write **definitely did not happen**:

~~~text
Client sends write at LOCAL_QUORUM
     |
Coordinator sends to replicas
     |
Replicas may have applied part/all of the mutation
     |
Client times out without receiving enough ACKs
     |
Client DOES NOT know for sure how far the write actually got
~~~

**A timeout can leave an uncertain state on the client side.** Write CL only defines the **condition to return success**; lacking a success response does not imply no replica received anything.

### 14.1. Three distinct handling branches

~~~mermaid
flowchart TD
    A[Execute write at chosen CL] --> B{Result?}
    B -->|Success| C[Write confirmation level W reached]
    B -->|Timeout/Unavailable| D[No guarantee of success]
    D --> E[Investigate, re-check, and handle retry]
    B -->|Conditional false| F[LWT: condition not satisfied]
    C --> G[Allow reads at matching CL]
~~~

The `Conditional false` branch **applies only to conditional writes/LWT** when the server returns `[applied] = false`, not to regular `INSERT` statements.

### 14.2. Retries must be tied to idempotency

Order-state write example:

- Retrying a mutation that writes the **same value and key** under a stable timestamp policy may be easier to reason about.
- If the first request may have written and another request updated afterward, an unconditional retry with a newer timestamp could **overwrite valid data**.
- For counters or business actions with side effects, retries can cause **duplicate effects** without an idempotency design.

Therefore, use **idempotency keys**, versioning/CAS, or workflow states when needed; never write an unbounded `catch (Exception) { retry }` loop.

**Reads after a timeout** must also be interpreted carefully: when you do not know what CL the previous write reached, a `LOCAL_QUORUM` read cannot by itself turn an earlier timeout into a proven successful transaction. Idempotency reconciliation or versioned state checks may be required.

## 15. LWT and serial consistency solve a different problem

If the requirement is:

> "Set `state = PAID` only if the row still has `version = 7`."

then this is a **compare-and-set** problem, not merely read-after-write. Conditional CQL:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, updated_at = ?
WHERE order_id = ?
IF state = 'CREATED';
~~~

The Java driver can set **regular CL** and **serial CL** separately on a conditional statement:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement cas = preparedConditionalUpdate
    .bind("PAID", updatedAt, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet result = session.execute(cas);
boolean applied = result.wasApplied();
~~~

This snippet assumes `preparedConditionalUpdate` and `session` are available; import `BoundStatement` and `ResultSet` from the driver and ensure the matching schema exists.

Distinction:

- `LOCAL_QUORUM` here is the **regular consistency** per the appropriate topology.
- `LOCAL_SERIAL` governs the **local LWT consensus phase**; when cross-datacenter consensus is needed, another option like `SERIAL` must be evaluated.
- `wasApplied()` returns **true/false for whether the condition succeeded**, not evidence that a normal write "returned 1 row."
- LWT uses extra Paxos coordination, incurring higher cost and contention than normal writes.

LWT protects a specific condition on data/partition per CQL and Cassandra version. **Do not assume LWT creates multi-table/multi-partition ACID transactions like an RDBMS**, or that all regular reads from other paths immediately observe one global order.

## 16. How do projections, paging, and consistency relate?

CL does not determine **how many rows** are returned; it defines the replica response requirement for an operation. A valid CQL query also needs:

1. **Full partition key** to avoid unnecessary fan-out/scans.
2. Appropriate **clustering restrictions** when reading time ranges.
3. **Projections** to reduce columns sent over the network.
4. **`LIMIT`** when only N rows are needed.
5. **Paging state/page size** when reading multiple pages.

Example:

~~~sql
CREATE TABLE app_ks.events_by_customer_day (
    customer_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((customer_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

~~~sql
SELECT event_id, occurred_at, event_type
FROM app_ks.events_by_customer_day
WHERE customer_id = ? AND event_day = ?
LIMIT 20;
~~~

Replacing `ONE` with `LOCAL_QUORUM` does **not** turn `SELECT * FROM ... WHERE event_type = ?` into a valid partition-key query. Nor does it make `LIMIT 20` equivalent to page size 20 or create an immutable snapshot under concurrent writes.

Event history may tolerate **lower consistency** than order payments, yet you must still measure latency, tombstones, partition size, and read/write load for the access pattern.

## 17. Practical test: difference between ONE/ONE and QUORUM/QUORUM

### 17.1. Test environment

Use a **test cluster** with one datacenter, at least three eligible replicas, and a keyspace with RF = 3. Example:

~~~sql
-- For a test environment with enough nodes in dc1.
CREATE KEYSPACE IF NOT EXISTS consistency_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS consistency_lab.read_after_write (
    id uuid PRIMARY KEY,
    value text,
    version int
);
~~~

**`dc1` is a placeholder**—replace it with your actual DC name. With only a single-node cluster, you cannot properly test an RF = 3 quorum model across three real replicas. Do not use single-node lab results as evidence for multi-replica behavior.

### 17.2. Comparison procedure

1. Create a unique test `id`.
2. Write `value = 'A', version = 1` at `ONE`, then read at `ONE` multiple times; observe results. Seeing A on occasion **does not prove ONE/ONE guarantees read-after-write**.
3. On another `id`, write `value = 'B', version = 1` at `LOCAL_QUORUM` and wait for success acknowledgment.
4. Read at `LOCAL_QUORUM` in the **same DC**; compare against expected results with no competing writers.
5. Try the pair write `LOCAL_QUORUM`, read `LOCAL_ONE`; explain why quorum overlap **is not guaranteed**.
6. Stop one replica using an authorized tool **only on the test cluster**, then compare availability across `ONE`, `QUORUM`, and `ALL`. With RF = 3, quorum can still succeed if two replicas respond, while `ALL` cannot complete when a required replica is unavailable.
7. Restart the replica and observe convergence; do not claim a test read replaces repair/monitoring procedures.
8. Have two writers race on the same row using regular writes; observe that raising CL does not protect state-transition rules.
9. Test LWT `IF version = ?` and inspect `wasApplied()` across both writers.
10. If two DCs exist, test writing `LOCAL_QUORUM` in DC A then reading `LOCAL_QUORUM` in DC B, but **do not infer strong guarantees from a handful of successful runs**.

**Never run node failure, network partition, or stress experiments in production.** Fault-injection tests can disrupt topology and must be controlled in a lab.

### 17.3. What do unit tests alone prove?

A unit test can use a mock gateway to verify that a service selects the **right CL policy for a use case**, such as using quorum for critical orders. However, mocks cannot verify:

- How many replicas actually responded.
- Whether reads see new writes when replicas lag.
- Overlap between quorums in a real topology.
- Timeouts and partial-commit scenarios.
- Timestamp reconciliation or repair effects.

Those properties require **integration tests and cluster observability**.

## 18. Recommended API contract documentation and measuring effectiveness

A clear contract for the "pay then read back" path might read:

~~~text
Use case: read order state immediately after payment
Partition key: order_id
Topology: same datacenter, RF = 3
Write CL: LOCAL_QUORUM
Read CL : LOCAL_QUORUM
Conditions: write returned success; no concurrent updates;
            valid clock/timestamps; no stale cache
Timeout: do not assert write failed; handle uncertain state
Failover to another DC: separate data-visibility policy applies
~~~

For the "near-real-time statistics" use case:

~~~text
Use case: dashboard tolerating lagging data
Topology: same DC, RF = 3
Write CL: LOCAL_ONE
Read CL : LOCAL_ONE
Conditions: UI accepts stale reads; data has convergence mechanism
Timeout: retry/backoff and surface system status per contract
~~~

**Metrics to monitor** in operations:

| Signal | Meaning |
| --- | --- |
| P50/P95/P99 write/read latency by CL | Actual latency impact when changing consistency levels |
| Timeout, unavailable, retry rates | Availability and fault tolerance of the chosen CL |
| Unhealthy replica/node count | Precondition for a CL to remain achievable |
| Observed stale-read rate in tests/audits | Visibility relative to business SLAs |
| Write conflicts, CAS not applied | Contention level and fitness of the state machine |
| Partition size, tombstones, paging fetches | Query cost not solely caused by CL |
| Cross-DC latency, failover events | Ability to satisfy visibility requirements after DC switchover |

Do not benchmark a single query and conclude `ONE` is always faster than `QUORUM` by a fixed ratio. Cost varies with cluster, coordinator, load, network, and data patterns.

## 19. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Write QUORUM, read ONE definitely reads new data." | With RF = 3, `2 + 1 = 3`, **overlap is not guaranteed** |
| "Read QUORUM is enough; write ONE doesn't matter." | **Both R and W** must be evaluated |
| "`R + W > RF` means all Cassandra operations are linearizable." | Only an overlap condition under specific assumptions; does not stop concurrent writes/timestamp conflicts |
| "LOCAL_QUORUM in two different DCs still overlaps." | Each `LOCAL_QUORUM` operates within **its own DC** |
| "Quorum equals ALL for availability." | Quorum at RF = 3 tolerates one unresponsive replica; `ALL` does not |
| "If write ANY succeeds, read ONE sees it right away." | `ANY` may acknowledge via hint with no immediate-read guarantee |
| "WriteTimeout means no replica wrote." | The write may have applied partially or fully |
| "LWT is another way to write QUORUM." | LWT uses consensus/conditional CAS and has its own serial consistency |
| "Setting strong consistency fixes queries missing a partition key." | CL does not change schema or CQL access paths |
| "LOCAL_QUORUM refreshes data in application caches." | Caches are a separate layer requiring an invalidation policy |
| "Read repair alone keeps every ONE read always fresh." | Repair aids convergence, not an instant promise for every read |
| "Read-after-write means reading an atomic snapshot across multiple tables." | Cassandra does not provide multi-table/partition ACID transactions like an RDBMS |

## 20. Comprehensive practice lab and self-check questions

**Prompt:** a team is building an API to update order states and an event dashboard. The order API needs to observe just-written data in the same datacenter; the dashboard tolerates lag. The system plans to shift traffic to a standby datacenter during outages.

**Suggested steps:**

1. Define the two SLAs precisely for visibility, latency, and availability.
2. Choose a keyspace with RF = 3 in a single-DC lab with enough nodes; create `orders_by_id`.
3. Compare `ONE/ONE`, `QUORUM/ONE`, `ONE/QUORUM`, and `QUORUM/QUORUM` using `R + W > RF`.
4. Configure write and read statements at `LOCAL_QUORUM` in the **same DC**; verify read-after-write when writes succeed without other writers.
5. Test an unresponsive replica in the lab; compare `ONE`, `QUORUM`, and `ALL` behavior.
6. Have two writers update the same state to prove high CL **does not** replace CAS; add `IF version = ?` and inspect `[applied]`.
7. Simulate a write timeout and design returning an **uncertain** state rather than turning the exception into "write definitely failed."
8. Add the standby DC to the design diagram; explain why local quorum writes in DC A do not guarantee local quorum reads in DC B.
9. Propose failover options: affinity, `EACH_QUORUM` writes, or global quorum in both directions, along with latency/availability costs.
10. Keep queries using the partition key, projections, and appropriate `LIMIT`; show that consistency cannot fix a bad query.
11. Record latency, timeouts, Cassandra/driver versions, and topology state in each experiment.

**Self-check:**

1. What does RF = 3 mean for a partition? Is it equal to the number of live nodes?
2. When RF = 5, how many replica responses does quorum require?
3. Why is `R + W > RF` an overlap condition, and what assumptions does it rely on?
4. With RF = 3, why are write `QUORUM` and read `ONE` insufficient to guarantee overlap?
5. When can `LOCAL_QUORUM/LOCAL_QUORUM` support a read-after-write requirement?
6. Why does the answer above not automatically hold when writing in DC A and reading in DC B?
7. How do `ALL/ONE` and `ONE/ALL` differ in fault tolerance?
8. What is dangerous about `ANY` if the application requires immediately readable data?
9. Does quorum by itself stop two writers from updating the same row from an old state?
10. When must you use LWT `IF version = ?` instead of just raising consistency?
11. What different roles do regular CL and serial CL play?
12. When a write returns `WriteTimeout`, can you conclude the row was never written?
13. Why can an application-layer cache break fresh-read requirements even when Cassandra CL is chosen properly?
14. Does CL affect whether filtering on non-primary-key columns is allowed?
15. Do `LIMIT` and page size replace choosing the right partition key?
16. Which metrics should be collected to evaluate CL choices when nodes are unhealthy or after failover?

**Key takeaway:** in Cassandra, **read and write levels must be chosen as a pair based on data visibility requirements**, replication factor, and the **actual replica scope used by both operations**. `R + W > RF` explains overlap in a simple model, but does not create linearizability or solve concurrent writes, uncertain timeouts, or datacenter switchovers. With Spring Data Cassandra, clarify CL for each repository/template/CQL path, test on a real cluster, and combine properly with partition keys, paging, LWT, and distributed system operations.
