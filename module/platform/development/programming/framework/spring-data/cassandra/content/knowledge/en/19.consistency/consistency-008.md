# Trade-offs Between Freshness, Latency, and Availability During Node Failures

In a **Spring Data Cassandra** application, a successful `repository.save(...)` does not necessarily mean **every copy** of the data has updated. And an immediate `findById(...)` afterward may not observe the new state, especially when the system spans multiple datacenters or requires only one replica to answer. This is not necessarily a repository bug: it is part of how **Apache Cassandra** distributes and replicates data.

Cassandra lets you pick a **consistency level (CL)** per read or write request. That choice affects three potentially conflicting goals:

1. **Freshness:** Do you see the recently written version, or might you still see stale data?
2. **Latency:** How many replicas must the request wait for, and how fast does the response return?
3. **Availability:** When a replica, node, or inter-datacenter link fails, can the request still meet its completion threshold?

This lesson belongs to the **Consistency** chapter and focuses on these trade-offs when using entity mapping, repositories, `CassandraTemplate`, CQL, and the Java Driver. We will compute quorums, simulate node failures, distinguish LOCAL from global consistency, handle timeouts, control concurrent writes, and practice with code.

> **Keep in mind from the start:** CL defines the **per-request replica acknowledgment threshold**; it does not turn Cassandra into a multi-partition ACID transaction database, does not guarantee every datacenter is instantaneously synchronized, and does not replace idempotency or business rules.

## 1. A story: an order just transitioned to PAID

Suppose a user just completed payment. The service writes `status = PAID`, and the detail screen immediately reloads the order. The user expects to see `PAID`.

In a cluster with three replicas, the following can occur:

```text
Before update:
  Replica A: status = PENDING
  Replica B: status = PENDING
  Replica C: status = PENDING

Right after a write acknowledged at CL ONE:
  Replica A: status = PAID       (applied)
  Replica B: status = PENDING    (not yet converged)
  Replica C: status = PENDING    (not yet converged)
```

A subsequent read at CL `ONE` may be served by a replica that has not updated yet and return `PENDING`. The coordinator still attempts to send the mutation to replicas via Cassandra's mechanisms; CL `ONE` only states **how many confirmations suffice to report success**, not a limit on how many replicas eventually receive the mutation.

If business logic cannot tolerate that case, consider a same-datacenter read/write policy with overlapping quorums or a stronger workflow, rather than merely changing the Java return type from `Order` to `Optional<Order>`.

### Three goals seen together

```mermaid
flowchart LR
    A["Read or write request"]
    B{"CL policy"}
    C["Fewer replicas must respond"]
    D["More replicas must respond"]
    E["Often lowers wait requirements"]
    F["May read stale copies"]
    G["Stronger acknowledgment constraints"]
    H["More exposed to slow or failed nodes"]
    A --> B
    B --> C --> E
    C --> F
    B --> D --> G
    D --> H
```

The diagram shows **tendencies**, not latency promises: `ONE` can still be very slow if a replica or coordinator is overloaded; `LOCAL_QUORUM` can be fast on a healthy cluster.

## 2. RF, partition key, and replicas: foundation before computing CL

A Cassandra table is partitioned by **partition key**. The replication strategy determines which nodes store copies of each partition, while **replication factor (RF)** states the desired number of replicas within the corresponding datacenter/strategy scope.

Example test keyspace with RF = 3 in `dc_hcm`:

```sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3
};
```

This is an illustrative schema. A single-node cluster does not gain three independent replicas just because RF3 is configured; fault-tolerance testing requires an appropriate topology. In production, keyspaces are usually managed by controlled migrations/DDL rather than arbitrary creation by the application.

Order lookup table by ID:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_amount decimal,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

The two columns `tenant_id` and `order_id` form a **composite partition key**; Cassandra uses that combination to compute tokens and locate replicas. Query matching the key:

```sql
SELECT tenant_id, order_id, status, total_amount, updated_at
FROM commerce_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

No extra index is needed to find a row by this full partition key.

```mermaid
flowchart TB
    App["Spring Data Cassandra service"]
    Driver["Java Driver"]
    Coord["Coordinator"]
    A["Replica A"]
    B["Replica B"]
    C["Replica C"]
    App --> Driver --> Coord
    Coord --> A
    Coord --> B
    Coord --> C
```

**Do not confuse RF with total cluster node count.** A cluster may have 12 nodes, yet each partition still has only three replicas when the DC's RF is 3. When a node fails, request impact depends on the **specific partition's replica set**.

## 3. What does consistency level confirm?

In regular operations, **read CL** is the condition on how many replicas must respond sufficiently for a read; **write CL** is the condition on how many replicas must acknowledge sufficiently for a write.

| CL | Read (RF3, single DC) | Write (RF3, single DC) | Notes |
| --- | --- | --- | --- |
| `ONE` | Needs 1 replica | Needs 1 ACK | Higher chance to respond when replicas fail; stale-read risk |
| `LOCAL_ONE` | 1 local replica | 1 local replica | Prefers the coordinator's datacenter scope |
| `TWO` | 2 replicas | 2 ACKs | Fixed count; must align with RF |
| `THREE` | 3 replicas | 3 ACKs | With RF3, sensitive to a single failed replica |
| `QUORUM` | 2 replicas | 2 ACKs | Quorum of total RF; RF3 in one DC needs 2 |
| `LOCAL_QUORUM` | 2 local replicas | 2 local ACKs | Quorum in local DC; vital for multi-DC |
| `ALL` | All 3 | All 3 | Sensitive to any required replica not responding |
| `ANY` | Not used | Write with special hint-related semantics | Does not guarantee newly ACKed data is readable |
| `EACH_QUORUM` | Not a normal read CL | Quorum in **each DC** | Used with matching write scope and supporting strategy |

`SERIAL` and `LOCAL_SERIAL` are for the **serial/Paxos phase of lightweight transactions (LWT)**, not another name for ordinary quorum reads/writes. We will examine them separately.

### ONE does not mean only one replica is written

On a CL `ONE` write, the coordinator can forward the mutation to all target replicas, while reporting success to the client once one confirmation arrives. If the other replicas are slow, data may not yet be converged when the client reads next.

### ALL does not mean reading the entire cluster

`ALL` applies to **all replicas of the specific partition** per RF, not every node in the cluster. With RF3, requiring all three replicas of the partition to respond makes requests more prone to failing when one replica lags or goes down.

## 4. Quorum formula and overlap condition

Whether RF is odd or even, quorum is calculated as:

\[
Q = \left\lfloor\frac{RF}{2}\right\rfloor + 1
\]

With RF3:

\[
Q = \left\lfloor\frac{3}{2}\right\rfloor + 1 = 2
\]

Hence `LOCAL_QUORUM` in a DC with RF3 requires two local replicas. In a stable replica-set model, if read replica count `R` and write replica count `W` satisfy:

\[
R + W > RF
\]

then **any two replica sets** used to acknowledge the write and serve the read share at least one overlapping replica.

| Write | Read | `W+R` with RF3 | Mandatory overlap? |
| --- | --- | --- | --- |
| `ONE` (1) | `ONE` (1) | 2 | No |
| `ONE` (1) | `QUORUM` (2) | 3 | Not from formula alone |
| `QUORUM` (2) | `ONE` (1) | 3 | Not from formula alone |
| `QUORUM` (2) | `QUORUM` (2) | 4 | Yes |
| `ALL` (3) | `ONE` (1) | 4 | Yes, if the ALL write completes |
| `ONE` (1) | `ALL` (3) | 4 | Yes, if the ALL read completes |

**Scopes must match.** RF3 in HCM and RF3 in Hanoi are two different local replica sets. Writing `LOCAL_QUORUM` in HCM and reading `LOCAL_QUORUM` in Hanoi **does not guarantee overlap** just because both share the same CL name.

### The R + W condition does not create absolute linearizability

It is a reasoning tool about **overlap between replica sets**, very helpful for reasoning about freshness of an acknowledged write. Yet be cautious regarding:

- Competing writes with differing timestamps or clock skew.
- Cassandra resolving cell conflicts by timestamp/semantics.
- Reads and writes across multiple partitions lacking a shared snapshot.
- Topology, transient replication, repair, timeouts, and actual replica state.
- Side effects outside Cassandra not constrained by CL.

Therefore, never claim "`QUORUM` = linearizable transactions for everything." When you need **compare-and-set**, use LWT/CAS under its own contract.

## 5. Why does ONE read stale state?

Suppose replicas A, B, and C initially hold `PENDING`. A `PAID` write is acknowledged by A at CL `ONE`. B and C have not yet received or applied it.

```mermaid
sequenceDiagram
    participant S as Service
    participant C as Coordinator
    participant A as Replica A
    participant B as Replica B
    participant D as Replica C
    S->>C: WRITE status=PAID, CL=ONE
    C->>A: Mutation
    C->>B: Mutation
    C->>D: Mutation
    A-->>C: Ack
    C-->>S: Write success
    Note over B,D: May still hold PENDING
    S->>C: READ, CL=ONE
    C->>B: Read from B
    B-->>C: status=PENDING
    C-->>S: PENDING
```

The diagram shows **one possible sequence**, not that Cassandra always picks B. Driver routing, coordinator, replica preference, and node health determine the actual path.

**The application must choose** whether this kind of stale read is acceptable. For feeds or recommendations, some lag may be fine. For payment confirmation or business-condition checks, stronger policies and possibly LWT are needed.

## 6. What do quorum reads/writes help with?

With RF3, a `LOCAL_QUORUM` write is acknowledged by two replicas, say A and B. Any two-replica local quorum read overlaps `{A, B}`:

```text
Write quorum: {A, B}

Possible read quorums:
  {A, B}  -> overlaps
  {A, C}  -> overlaps at A
  {B, C}  -> overlaps at B
```

This supports **read-after-write** within the same local DC when the write was acknowledged, no competing conflicting writes occurred, and replica/read assumptions hold.

However, quorum **does not automatically**:

- Check prior state before modifying.
- Provide optimistic locking via `updated_at`.
- Roll back a multi-partition `repository.saveAll(...)`.
- Hold a stable snapshot across two paginated fetches.
- Immediately sync every datacenter from a local write.
- Synchronize two separate read-model tables.
- Prevent the app from charging money twice on retries.

**Read data freshness** differs from **business process correctness**. Both must be addressed.

## 7. Availability when replicas fail

For **one RF3 partition in a single DC**, the numeric conditions when replicas stop responding are:

| Available replicas | `ONE/LOCAL_ONE` | `QUORUM/LOCAL_QUORUM` | `ALL` |
| --- | --- | --- | --- |
| 3 of 3 | Enough | Enough | Enough |
| 2 of 3 | Enough | Enough | Insufficient |
| 1 of 3 | Enough | Insufficient | Insufficient |
| 0 of 3 | Insufficient | Insufficient | Insufficient |

"Enough" means **theoretically enough replicas for the threshold**. Requests can still time out if surviving nodes are overloaded, the network drops packets, or the query is expensive.

### Up nodes do not mean timely responses

A node showing `UN` (Up/Normal) in `nodetool status` can still respond slowly due to:

- Disk I/O, compaction, or GC.
- Hot partitions or request queues.
- Network packet loss.
- Tombstones, oversized partitions, or queries lacking a key path.
- Driver picking a suboptimal coordinator or route.

Distinguish errors clearly:

| Error | Interpretation |
| --- | --- |
| `Unavailable` | Coordinator determines not enough replicas are available for CL or request conditions |
| `ReadTimeout` | Read did not receive enough responses within the deadline |
| `WriteTimeout` | Write did not receive enough confirmations within the deadline |
| `Overloaded`/transport failure | Node overloaded or connection path experiencing issues |
| Syntax/schema error | Unrelated to lowering CL; fix the query/schema |

**Do not raise timeouts to "fix" missing quorum replicas.** If local RF3 has only one replica left and the request needs `LOCAL_QUORUM`, the confirmation requirement remains unmet.

## 8. Count replicas per partition, not cluster-wide

Suppose a DC has nine nodes and RF3.

```text
Partition P1 has replicas: A, B, C
Partition P2 has replicas: D, E, F
Partition P3 has replicas: G, H, I
```

If A and B become unavailable:

- `P1` has only C left → `LOCAL_QUORUM` lacks enough replicas.
- `P2` still has D, E, F → `LOCAL_QUORUM` can succeed.
- `P3` still has G, H, I → `LOCAL_QUORUM` can succeed.

This is a simplified placement illustration, not the exact token-ring layout of a cluster.

Therefore, "the cluster still has 7/9 nodes" does not tell you whether every partition can satisfy a CL. Check replica placement and responsiveness for the **specific partition being queried**.

### Consequences for the application

- Some `findById` requests may succeed while others fail with unavailable.
- A `saveAll` spanning multiple entities/partitions can **partially succeed**.
- An import batch does not auto-roll back merely because a node failed.
- When handling errors, keep keys/operation IDs to reconcile uncertain outcomes.

## 9. Two datacenters change quorum math

Suppose each partition has RF3 in HCM and RF3 in Hanoi:

```sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3,
    'dc_hn': 3
};
```

Nominal total RF = 6, while per-DC RF = 3.

```mermaid
flowchart TB
    Client["Application in HCM"]
    Driver["Driver local-datacenter = dc_hcm"]
    subgraph HCM["Datacenter HCM — 3 replicas"]
        H1["H1"]
        H2["H2"]
        H3["H3"]
    end
    subgraph HN["Datacenter Hanoi — 3 replicas"]
        N1["N1"]
        N2["N2"]
        N3["N3"]
    end
    Client --> Driver
    Driver --> H1
    Driver --> H2
    Driver --> H3
    Driver -.-> N1
    Driver -.-> N2
    Driver -.-> N3
```

| CL | Replicas/scope required to respond | Key impact |
| --- | --- | --- |
| `LOCAL_ONE` | 1 local | Does not wait on remote for local CL condition |
| `LOCAL_QUORUM` | 2 in local DC | Reduces WAN dependency, but does not guarantee remote DC saw the write |
| `QUORUM` | 4 of 6 total replicas | May require cross-DC responses |
| `EACH_QUORUM` write | 2 in HCM **and** 2 in HN | Sensitive to outages in either DC |
| `ALL` | All 6 | Very sensitive to any unresponsive node or DC |

**Do not confuse `QUORUM` with `LOCAL_QUORUM`** across multiple DCs. Total quorum for RF6 is 4, whereas local quorum for an RF3 DC is only 2.

### Cross-DC read-after-write

```text
t0: HCM service writes status=PAID with LOCAL_QUORUM
t1: Two HCM replicas acknowledge; client receives success
t2: Traffic shifts to application in HN
t3: HN application reads with LOCAL_QUORUM
t4: HN replicas may not have applied the new mutation yet
    -> client still observes status=PENDING
```

Two local quorums in **two different DCs do not automatically intersect**. If the product requires immediate reads in another DC after writing, design routing, replication expectations, global consistency policies, or workflows accounting for WAN latency. You cannot simply set `LOCAL_QUORUM` in both DCs and consider the goal met.

## 10. When connectivity between datacenters breaks

Suppose HCM and HN lose connectivity, yet each DC retains its three local replicas.

- Applications in HCM can continue reading/writing `LOCAL_QUORUM` in HCM.
- Applications in HN can continue reading/writing `LOCAL_QUORUM` in HN.
- Both sides may **temporarily diverge** if updating the same key while the inter-DC link is partitioned.
- `QUORUM` over total RF6 needs 4 replicas; three local replicas are not enough.
- `EACH_QUORUM` writes need quorum in both DCs, so they fail when the WAN partition blocks confirmation.
- When the network heals, Cassandra must converge via timestamps/repairs and related mechanisms, with no automatic business merge transaction.

### Why you shouldn't say Cassandra is "always AP" or "always CP"

CAP describes a trade-off during a **network partition**, whereas Cassandra offers **tunable consistency** per request plus dedicated capabilities for conditional mutations. During a WAN outage, **the very same cluster** can satisfy `LOCAL_ONE`/`LOCAL_QUORUM` requests in some scopes while rejecting total-RF `QUORUM` requests.

Better reasoning specifies: *which partition, which RF, which local DC, which CL, which replicas are available, and whether business logic tolerates stale reads*.

## 11. Latency: waiting for one or multiple replicas?

Illustrative latency of three replicas in the same DC:

```text
Replica A:  4 ms
Replica B:  9 ms
Replica C: 60 ms

ONE:    can complete with an early eligible response.
QUORUM: needs two responses.
ALL:    must wait for all three, including slow replica C.
```

These numbers only aid intuition, not a driver timing formula. Coordinators may prefer certain replicas, send concurrent requests, retry, use speculative execution, or be affected by other processing stages.

| Factor | Possible latency impact |
| --- | --- |
| Slow replica / GC / disk I/O | Forces `QUORUM` or `ALL` to wait longer |
| Hot partition | Increases queueing/CPU on the same replica group |
| Networking and WAN | Raises RTT, jitter, packet loss |
| High CL | Increases mandatory response count |
| Query not following partition key | Broad fan-out/filtering, potentially very expensive |
| Tombstones / oversized partitions | Read amplification |
| Driver configured with wrong local DC | Routes requests far away or picks suboptimal coordinators |
| Retries / speculative execution | Can lower tail latency while adding load |
| Java mapping | Adds CPU after `Row`s are returned |

**P95/P99 can matter more than the mean**: even one chronically slow replica can give `ALL` terrible tail latency. Still, never lower CL if the real bottleneck is a schema-mismatched query or resource exhaustion.

## 12. Concurrent writes: fresh data is not necessarily valid state

Two requests both read `PENDING` and then write:

```text
Request A: status = PAID
Request B: status = CANCELLED
```

Both can use `LOCAL_QUORUM` and still conflict. Cassandra resolves cell/mutation contention typically by **write timestamp**, without understanding business rules like "once paid, cannot be canceled."

**Last-write-wins** does not strictly mean "the HTTP request that finished last." Timestamps can come from multiple sources, and clock skew or client-supplied timestamps can influence the outcome.

Therefore:

- Do not use `LOCAL_QUORUM` in place of optimistic locking or CAS.
- Do not treat `updated_at` as an automatic concurrency version.
- Do not assume an earlier-returning request will always be overwritten by a later write in wall-clock time.
- For conditional state transitions, evaluate **LWT** or an appropriate coordination workflow.
- For financial side effects, use a separate idempotency key.

## 13. Lightweight transactions: when state conditions are required

Cassandra supports **LWT (lightweight transactions)** for conditional mutations, for example:

```sql
UPDATE commerce_ks.orders_by_id
SET status = 'PAID'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222
IF status = 'PENDING';
```

The application must inspect the **applied** outcome. If the condition is false, the mutation is not applied even though the CQL request executed validly.

| Consistency type | Role |
| --- | --- |
| Regular CL such as `LOCAL_QUORUM` | Consistency condition for the applicable read/write/commit phases |
| `SERIAL` | Serial/Paxos coordination across the supported scope |
| `LOCAL_SERIAL` | Serial/Paxos coordination scoped to the local DC with corresponding multi-DC caveats |

Do not automatically use `LOCAL_SERIAL` if conditional writes on the same key happen across multiple DCs without understanding serial scope. Do not arbitrarily mix serial policies across clients. LWT adds coordination/latency cost and **does not turn multiple partitions or tables into one SQL transaction**.

### Quorum does not replace LWT

```text
READ PENDING (LOCAL_QUORUM)
if status == PENDING:
    WRITE PAID (LOCAL_QUORUM)
```

This remains a **non-atomic read–check–write**: another writer can alter status after the read and before the write. LWT places the condition inside the mutation so Cassandra evaluates it as CAS instead of relying on the gap between two Java calls.

## 14. Timeouts mean an uncertain state, not a rollback

Suppose a service sends a write at CL `LOCAL_QUORUM`. One replica applies the mutation; a second replica may also apply it, yet its ACK is delayed or lost. The driver raises `WriteTimeout`.

```mermaid
sequenceDiagram
    participant S as Service
    participant C as Coordinator
    participant A as Replica A
    participant B as Replica B
    participant D as Replica C
    S->>C: WRITE PAID, LOCAL_QUORUM
    C->>A: mutation
    C->>B: mutation
    C->>D: mutation
    A-->>C: Ack
    B-->>C: Ack may be delayed
    Note over C,S: Client wait budget expires
    C--xS: Response never arrives
    Note over S: Outcome UNKNOWN, not a rollback
```

You cannot conclude a write timeout means "nothing was written." Some replicas may have persisted the data even though the client never received success.

### Three states to distinguish

| Application state | Meaning | Action |
| --- | --- | --- |
| **CONFIRMED** | Received success response meeting CL condition | Continue workflow per contract |
| **REJECTED** | Data/CQL/condition explicitly rejected per semantics | Fix error or handle business conflict |
| **UNKNOWN** | Timeout/disconnect leaves outcome undetermined | Reconcile, then conditionally/idempotently retry |

For instance: never **charge a card a second time** simply because updating status in Cassandra timed out. Payment gateways have independent side effects and must use a stable **payment operation ID** for reconciliation before taking any further financial action.

### Is retrying a mutation always safe?

No. Consider:

- Rewriting the same value on the same primary key may refresh timestamps/TTLs.
- Another writer may have written a newer state in the meantime.
- A counter increment is not an idempotent set.
- LWT has applied/not-applied results to interpret.
- Writing multiple read models can fail partially.
- Sending emails, charging money, or publishing external events can execute twice.

A proper retry policy has **caps, backoff, idempotency keys, and outcome reconciliation**.

## 15. Hinted handoff, read repair, and data convergence

Cassandra has multiple mechanisms supporting eventual convergence:

**Hinted handoff:** When a target replica temporarily misses a mutation, the coordinator may store a hint under suitable conditions/configs for later delivery. Hints have retention limits and do not replace repair processes. Write CL `ANY` has special hint-related semantics; a write acknowledged this way **is not guaranteed to be immediately readable at CL `ONE`**.

**Read repair:** When a read detects inconsistent data across replicas, Cassandra can reconcile/repair within bounds depending on version and configuration. Blocking details and applicability have evolved across releases, so do not claim every read repairs all replicas.

**Anti-entropy repair:** Repair operations synchronize replicas to resolve divergence missed by other mechanisms. Scheduling repairs, retaining tombstones, compaction, backups, and node recovery all require operational procedures.

**Consequence:** you cannot pick a low CL and assert "hints/read repair will instantly make every replica consistent." To know real freshness, measure replication lag/canaries per workflow and monitor cluster health.

## 16. Choosing CL by data type and user expectations

There is no single "best" CL for every feature. Analyze **write path**, **read path**, **datacenter scope**, **acceptable freshness**, and **impact when stale data appears**.

| Use case | Freshness need | Policy to evaluate | Notes |
| --- | --- | --- | --- |
| Reading payment status just confirmed in the same DC | High | `LOCAL_QUORUM` for related reads/writes | Still needs concurrency policy and idempotency |
| Viewing an activity list that can lag a few seconds | Medium | `LOCAL_ONE` reads may be acceptable | UI must tolerate missing latest events briefly |
| Writing replayable telemetry | Depends on SLA | CL matching durability/throughput | Pipeline must guard against dropped/duplicate events |
| Reading security config or resource limits | High | Quorum / authoritative data source | Stale cache can cause wrong decisions |
| Product recommendations or non-real-time stats | Lower | Can pick low local read CL | Never use to confirm money or inventory |
| Immediate read after write in another DC | Very high | Evaluate cross-DC/routing policies | Local quorums in two DCs do not auto-overlap |
| Transition `PENDING` → `PAID` only if condition still holds | Avoid races | LWT with appropriate consistency policies | Ordinary quorum is not CAS |
| Backfill/reporting jobs | Needs completeness, checkpoints | CL + checkpoint + reconciliation | CL does not create multi-page snapshots |

These are **guiding questions**, not blanket configurations. If the app has compliance or financial requirements, consistency standards must be reviewed alongside business logic.

### Example consistency contract for an operation

```text
Operation: ConfirmPaymentState
Table:     orders_by_id
Key:       (tenant_id, order_id)
Write CL:  LOCAL_QUORUM
Read CL:   LOCAL_QUORUM
DC:        Prefer same DC within confirmation window
CAS:       Yes, if state transition requires a condition
Retry:     Bounded and uses stable operation ID
Unknown:   Reconcile before retrying side effects
Latency:   Per product contract P95/P99
```

This contract is an internal service-layer agreement, not a configuration file Cassandra understands directly.

## 17. Default CL configuration with Spring Boot

Modern Spring Boot / Spring Data Cassandra configures Cassandra via the `spring.cassandra` group. Illustrative example:

```yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1:9042
    local-datacenter: dc_hcm
    keyspace-name: commerce_ks
    request:
      consistency: LOCAL_QUORUM
      timeout: 5s
```

This is an **illustrative configuration** only:

- `127.0.0.1` is an example address, not for distributed production clusters.
- Set the exact datacenter name matching real topology.
- Add auth/TLS and environment-specific security settings.
- Choose timeout from SLAs and measured latency; do not copy `5s` blindly to every endpoint.
- Cross-check property names against the **Spring Boot, Spring Data Cassandra, and driver versions** pinned in your project. If using `application.conf`/driver config as well, understand precedence.

A **default CL** unifies most requests. When business groups have different needs, define valid overrides by API/version rather than hidden uncheckable settings.

### Do not extrapolate from cqlsh to Spring Boot

In `cqlsh`, you can run:

```text
CONSISTENCY LOCAL_QUORUM;
```

This is an **interactive `cqlsh` command**, not part of CQL `SELECT`. Changing `cqlsh` does not change the Java Driver's CL inside your application. Two clients can run the exact same query under completely different policies.

## 18. Java Driver 4: specifying CL explicitly per statement

Spring Data Cassandra uses the **Cassandra Java Driver** underneath. When you need fine control over a specific query and verification of its consistency choice, use `CqlSession` and prepared statements.

Example status lookup by composite partition key:

```java
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderStatusReader {

    private final CqlSession session;
    private final PreparedStatement selectStatus;

    public OrderStatusReader(CqlSession session) {
        this.session = session;
        this.selectStatus = session.prepare("""
            SELECT status
            FROM commerce_ks.orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    public Optional<String> findAtLocalQuorum(
            UUID tenantId, UUID orderId) {

        BoundStatement statement = selectStatus
            .bind(tenantId, orderId)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM
            );

        Row row = session.execute(statement).one();

        return row == null
            ? Optional.empty()
            : Optional.ofNullable(row.getString("status"));
    }
}
```

In the sample code:

1. `PreparedStatement` is prepared once and can be reused across binds.
2. `BoundStatement` carries the key values and `LOCAL_QUORUM` for that **specific request**.
3. `Row` may be absent when the query returns 0 rows.
4. The example collapses both "no row" and "row exists with null status" into `Optional.empty()`. If the application must distinguish those states, use a dedicated return type/DTO.
5. `ReadTimeout`, `Unavailable`, or permission/schema errors are **not** `Optional.empty()`. Never catch-all and return empty.

### Writing with explicit CL

```java
PreparedStatement update = session.prepare("""
    UPDATE commerce_ks.orders_by_id
    SET status = ?
    WHERE tenant_id = ? AND order_id = ?
    """);

BoundStatement statement = update.bind(
        "PAID", tenantId, orderId)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    );

session.execute(statement);
```

This snippet sits **inside a service that already has `session`, `tenantId`, and `orderId`**, not as a standalone class. It updates by key with an ordinary Cassandra mutation; it does **not** check the old status or give a payment service exactly-once guarantees.

### LWT: separating regular CL from serial CL

```java
PreparedStatement cas = session.prepare("""
    UPDATE commerce_ks.orders_by_id
    SET status = ?
    WHERE tenant_id = ? AND order_id = ?
    IF status = ?
    """);

BoundStatement statement = cas.bind(
        "PAID", tenantId, orderId, "PENDING")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    )
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL
    );

Row applied = session.execute(statement).one();

if (applied == null || !applied.getBoolean("[applied]")) {
    // Domain handles failed conditional update.
}
```

**Note:** `LOCAL_SERIAL` illustrates setting serial consistency, not a recommendation to use it by default in every multi-DC system. Paxos/serial policies must align with the writer model and concurrent update requirements. Verify APIs and behavior on your running Java Driver/Cassandra versions.

## 19. Where do Repository and CassandraTemplate get their CL?

Example:

```java
public interface OrderRepository
        extends CassandraRepository<OrderById, OrderKey> {
}
```

Service calls:

```java
OrderById order = repository.findById(key).orElseThrow();
repository.save(order.withStatus("PAID"));
```

Both requests go through Spring Data/driver. **Looking at the method name alone does not tell you which CL is used**. CL may come from default driver configuration or request/statement options applied along that call path.

Similarly:

```java
OrderById order =
    cassandraTemplate.selectOneById(key, OrderById.class);
```

is still subject to the CL and request timeout configured on the template/driver. A `@Table` entity **does not own a fixed CL**; CL is a per-request decision. The entity, repository, and `withStatus` examples assume complete declarations per your project's mapping.

### Safe practices across multiple use cases

- Set a **clear default CL** for common requests.
- Document which operations require overrides and the **business rationale**.
- If template/module APIs support statement options, use your version's exact API; do not invent methods like `repository.setConsistencyLevel(...)`.
- When maximum clarity is required for a critical statement, use `CqlSession` with explicit options as shown earlier.
- Build integration tests or instrumentation confirming **the actual CL sent**, not just the desired config value.
- Do not log personal data, tokens, or full bind values to debug CL.

## 20. Read-your-writes from a product perspective

A user edits their profile name and immediately reloads the page. If the API shows the old name, the issue may sit at several layers:

```mermaid
flowchart LR
    UI["Frontend"]
    G["Gateway / cache"]
    S["Spring service"]
    D["Java Driver"]
    C["Cassandra replicas"]
    UI --> G --> S --> D --> C
```

Before changing CL, check:

1. Is the frontend displaying a stale local cache?
2. Does the gateway or cache service have a long TTL?
3. Do write and read target the same keyspace, partition key, and table?
4. Was the write request **acknowledged successful** or did it time out?
5. Did both requests hit the same DC, or was one routed to another DC?
6. What are the read and write CLs, and do they overlap?
7. Did another writer update the same field with a different timestamp?
8. Is a denormalized read model or event pipeline lagging behind?

You can reasonably use an acknowledged write result to update the UI, yet never hide an **uncertain outcome** when a write times out.

### Stale caches cannot be fixed by quorum

If Cassandra already sees the new data at `LOCAL_QUORUM` while Redis still holds the old version, raising CL from `QUORUM` to `ALL` will not make the cache fresh. You need proper cache invalidation, versioned keys, or TTL/refresh policies.

## 21. Paging and multiple entities have no shared snapshot

A service fetches two pages of event history:

```text
Page 1: read at T1
Page 2: read at T2
Between T1 and T2: new events or deletes/TTLs occur
```

Even if both read at `LOCAL_QUORUM`, they **do not create an immutable snapshot by default**. Paging state records where to resume the query, not a multi-request transactional snapshot.

Similarly, a repository method:

```java
repository.findAllById(List.of(key1, key2, key3));
```

may read **multiple partitions** at different moments. There is no single quorum spanning the entire `List` and no multi-partition transaction merely from invoking one method.

### Two read-model tables need separate synchronization

Suppose the application writes `orders_by_id` and `orders_by_status_day` for the same order. A successful `LOCAL_QUORUM` write to the first table **does not automatically update the second table**. You need dual-writes/event propagation, retries, backfills, and contract reconciliation; Cassandra replication only copies **data within the same partition/table**, not separate denormalized records.

To read large lists efficiently, you still must design **partition keys, clustering keys, and paging** properly; high CL does not fix a broad scan query.

## 22. Should you lower CL when nodes fail?

A common idea is: if `LOCAL_QUORUM` no longer has enough replicas, automatically fall back to `LOCAL_ONE` so the API keeps returning data. That is a **change to the business contract**, not a retry with equivalent semantics.

| API | Degraded-mode suitability | Risk |
| --- | --- | --- |
| Product recommendations, non-critical content | May tolerate stale data | Temporarily lower display quality |
| Recent activity list | Depends on allowed staleness | New events may not appear yet |
| Reading payment status | Requires caution | May misreport paid/unpaid status |
| Confirming inventory or account limits | Requires high caution | Wrong business decision from stale state |
| Checking access permissions | Must follow security policy | Stale permissions can create vulnerabilities |
| End-of-day reports | Can defer and reconcile | Incomplete data if returned prematurely |

Any fallback policy must be **defined and reviewed before an incident**. Never catch all exceptions and silently downgrade CL across all repository methods.

### Example of two contrasting policies

```text
ViewRecommendations:
  - Normal read: LOCAL_ONE
  - Failure: bounded retry, may serve known-stale cache
  - UI: display according to freshness policy

ConfirmPayment:
  - Normal write: LOCAL_QUORUM and idempotency workflow
  - Failure: do not unconditionally downgrade CL
  - UNKNOWN: persist operation ID, reconcile with payment source
  - UI: return PENDING while outcome remains undetermined
```

## 23. Retries, speculative execution, and timeouts

The Cassandra Java Driver supports retry policies and may support speculative execution under certain conditions.

### Retries must know whether a request is safe to repeat

- Writing a new value to the same key can be relatively easy to retry when no competing writers exist, yet timestamps/TTL and side effects must still be evaluated.
- **Counter increments** are not equivalent to idempotent sets.
- An external payment call must never be repeated just because Cassandra timed out.
- LWT requires handling applied results and uncertain post-timeout states.
- Excessive retries add load to an already struggling cluster and can trigger timeout spirals.

Retry policies should have retry caps, total time budgets, backoff/jitter, metrics, and a reconciliation path for unknown outcomes.

### Speculative execution is not free

The driver may send an equivalent request to another coordinator when the first attempt lags, if allowed by statement/policy. This can improve tail latency while increasing load and in-flight requests.

Do not use speculative execution to cure hot partitions, bad schemas, disk saturation, or missing replica quorums. Understand **statement idempotence** before enabling it.

### Timeouts must match SLOs

| Timeout | What to align with |
| --- | --- |
| Driver request timeout | How long the driver waits for a result |
| API gateway timeout | How long the HTTP client still waits |
| Service deadline | Budget for the entire workflow |
| Retry/backoff window | Total span of retry attempts |
| Cassandra replica latency | Real P95/P99 read/write distribution |

If the driver timeout exceeds the HTTP deadline, the service may keep sending requests after the frontend has given up. If too short, healthy requests fail needlessly. Measure and align timeouts across every tier.

## 24. Diagnosing stale reads immediately after a write

An effective investigation sequence:

1. **Keys:** Do read and write share the exact `tenant_id` and `order_id`?
2. **Table:** Is the read hitting the table that was written, or an out-of-sync read model?
3. **Client:** Is there caching in the frontend, gateway, or service?
4. **Config:** What are the actual read/write CLs—any overrides?
5. **Datacenter:** Is the read in the same DC as the write, or a different DC?
6. **Write outcome:** Did it ACK successfully or time out/`UNKNOWN`?
7. **Contention:** Did another writer, timestamp, or TTL alter the value?
8. **Replicas:** Are nodes up yet experiencing timeouts, lag, or abnormal repair/hints?
9. **Query:** Does it supply the full partition key without unexpected filtering or cross-session paging?
10. **Business contract:** If state must never regress, are CAS/idempotency in place?

### Symptom and remediation table

| Symptom | Causes to inspect | First action |
| --- | --- | --- |
| `Unavailable` at `LOCAL_QUORUM` | Insufficient local replicas | Check RF, topology, and node health |
| `ReadTimeout` even though nodes are up | Slow replicas, hot partition, tombstones, networking | Measure P95/P99 and slow queries |
| `WriteTimeout` yet row changed | Mutation applied partially or ACK lost | Reconcile; do not treat timeout as rollback |
| Wrote in HCM, read in HN sees stale data | Cross-DC propagation not yet converged | Check routing and cross-DC requirements |
| `ONE` reads `PENDING` after `ONE` write `PAID` | Read replica not updated yet | Check read/write quorum, cache, and timing |
| Quorum still fails to enforce `PENDING→PAID` | Concurrent writes, missing CAS | Evaluate LWT and versioning/idempotency |
| List API drops records between pages | No snapshot; TTL/concurrent writes | Check cursors, changing data, tie-breakers |
| Raising CL does not speed up query | Bottleneck is schema/query or I/O | Measure partition size and query path |
| Spring Boot CL differs from `cqlsh` | Two clients configured independently | Inspect driver statement options |
| RF3 yet only 1 test node | Lacks topology with independent replicas | Use a real test cluster to evaluate failures |
| Service turns read errors into 404 | Overly broad exception catch | Separate infrastructure failures from not-found |

## 25. Operational observability: which metrics reveal active trade-offs?

A dashboard should combine **client metrics**, **cluster health**, and **business freshness**:

| Group | Metrics/signals to monitor |
| --- | --- |
| Request | P50, P95, P99 by operation and CL |
| Error | `Unavailable`, `ReadTimeout`, `WriteTimeout`, transport failures |
| Retry | Retry count, speculative requests, in-flight requests |
| Node | `UN/DN`, gossip, CPU, GC, network, disk I/O |
| Storage | Compaction, SSTables, partition size, tombstone pressure |
| Replication | Repair progress, hints, signs of DC divergence |
| Query | Partitions touched, bytes/row, page size, filtering |
| Business | Time from write confirmed until consumer sees new version |
| Workflow | Count of `UNKNOWN` operations, retry/reconciliation requests, backlog age |

**Node up does not guarantee CL requests will complete.** A node healthy in membership yet overloaded can still time out.

### Measuring real freshness

Applications can write an **operation ID/version** and run canary reads across DCs/CLs to estimate visibility lag for new versions. When using wall-clock timestamps, account for clock skew; never misinterpret clock drift as replication lag.

Do not log full PII or sensitive data to measure consistency metrics. Prefer normalized identifiers, counters, and histograms.

## 26. Integration testing: requires an appropriate topology

A unit test mocking a repository cannot prove quorums, replica failures, or cross-DC replication. You need a test cluster with enough nodes/RF and controlled fault injection.

### Scenario A — single DC, RF3, all replicas healthy

1. Create an RF3 test keyspace and table with a composite partition key.
2. Write a row at `LOCAL_QUORUM`.
3. Read at `LOCAL_QUORUM` and verify the value.
4. Verify the code actually sends the intended CL.
5. Also test `LOCAL_ONE` if replica lag is simulated and observe the difference.

**Goal:** Verify wiring, mapping, and request policy—never treat one happy-path test as proof of fault tolerance.

### Scenario B — one replica of the partition unavailable

With 2/3 replicas remaining:

- `LOCAL_ONE` meets replica count.
- `LOCAL_QUORUM` meets replica count.
- `ALL` does not meet replica count.
- Measure latency and exception types; surviving replicas can still be slow.

After the test, restore the node and verify convergence/repair per procedure.

### Scenario C — two replicas unavailable

With 1/3 replicas remaining:

- `LOCAL_ONE` can still be served.
- `LOCAL_QUORUM` lacks enough replicas.
- Do not assume permanent data loss; assess offline replica state and recovery workflows.
- Verify the service surfaces degraded mode or errors matching its contract.

### Scenario D — two DCs RF3 + RF3

1. Write in HCM with `LOCAL_QUORUM`.
2. Simulate disrupted connectivity between HCM and HN.
3. Read in HN with `LOCAL_QUORUM` and observe that data may be stale.
4. Verify global `QUORUM` over total RF = 6 requires four replicas.
5. After recovery, verify convergence and repair policies.

### Scenario E — timeouts and business retries

1. Send a mutation with a stable operation ID.
2. Simulate a lost response/timeout.
3. Reconcile the row and external processing state.
4. Retry conditionally, avoiding duplicate side effects.
5. Verify which steps use LWT/counters and separate policies accordingly.

**Perform fault injection only in authorized test environments**, never disrupting production outside approved procedures and data-protection plans.

## 27. Hands-on exercises

### Exercise 1 — two replicas remaining

An RF3 partition in HCM has one replica down and two healthy. Do `LOCAL_ONE`, `LOCAL_QUORUM`, and `ALL` meet their replica-count conditions?

<details>
<summary>Suggested answer</summary>

`LOCAL_ONE` requires 1 → satisfied. `LOCAL_QUORUM` requires 2 → satisfied. `ALL` requires 3 → not satisfied. These are count conditions; the two surviving replicas can still time out under load or network issues.

</details>

### Exercise 2 — reading ONE after writing ONE

A write of `status=PAID` at `ONE` succeeds, and an immediate `ONE` read returns `PENDING`. Is Spring Data Cassandra mapping necessarily broken?

<details>
<summary>Suggested answer</summary>

No. RF3 with `W=1, R=1` does not guarantee overlap. The read replica may not have received the mutation yet. Check read/write CLs, caches, routing, and concurrent writes before blaming the mapper.

</details>

### Exercise 3 — calculating RF5

A DC has RF5, and two replicas stop responding. What is quorum, and are enough replicas left?

<details>
<summary>Suggested answer</summary>

`floor(5/2)+1=3`. With three replicas remaining, `LOCAL_QUORUM` still meets the count condition provided they can actually serve requests.

</details>

### Exercise 4 — two DCs RF3 + RF3

Write in HCM with `LOCAL_QUORUM`, then read in Hanoi with `LOCAL_QUORUM`. Is the overlap condition guaranteed?

<details>
<summary>Suggested answer</summary>

No, because the two local quorums belong to two different replica sets. Hanoi may not have received the new mutation yet. Clear cross-DC/routing policies and replication SLAs are required.

</details>

### Exercise 5 — QUORUM vs. LOCAL_QUORUM

With RF3 in HCM and RF3 in Hanoi, how many replicas does `QUORUM` require? How many does `LOCAL_QUORUM` in HCM require?

<details>
<summary>Suggested answer</summary>

Global `QUORUM` over total RF6 requires `floor(6/2)+1=4` replicas. `LOCAL_QUORUM` in RF3 HCM requires 2 local replicas. Thus, their scopes and WAN dependencies differ.

</details>

### Exercise 6 — payment timeout

An API writes `PAID` at `LOCAL_QUORUM` yet receives `WriteTimeout`. Should it call the payment gateway to charge again?

<details>
<summary>Suggested answer</summary>

Never blindly retry financial side effects. A write timeout does not mean no replica wrote. Reconcile using the operation/payment ID and enforce idempotency across the workflow.

</details>

### Exercise 7 — does quorum replace CAS?

Two services both read `PENDING` at `LOCAL_QUORUM` and then write `PAID` and `CANCELLED`. Does setting a high CL guarantee a valid state?

<details>
<summary>Suggested answer</summary>

No. Two ordinary writes can still race. If the rule mandates "transition from `PENDING` only if still `PENDING`," you need LWT/conditional updates or equivalent coordination.

</details>

### Exercise 8 — wrong-key query

A `findByStatus("PAID")` query on a table partitioned by `(tenant_id,order_id)` uses `ALLOW FILTERING` and has very high P99. Will lowering CL from `QUORUM` to `ONE` fix the root cause?

<details>
<summary>Suggested answer</summary>

No. The query still lacks a key-based access path and may scan/filter huge amounts of data. Design a read model by status/day or an appropriately benchmarked index. Lowering CL affects latency/freshness but does not fix query shape.

</details>

### Exercise 9 — node Up yet timing out

All three replicas show `UN` in `nodetool status`, yet many `LOCAL_QUORUM` reads time out. What should you inspect?

<details>
<summary>Suggested answer</summary>

`UN` does not mean nodes respond quickly. Check CPU/GC/disk, compaction, tombstones, hot partitions, network, driver timeouts, request queues, and actual latencies.

</details>

### Exercise 10 — does paging create a snapshot?

A service reads Slice 1 and Slice 2 at `LOCAL_QUORUM`, with new events arriving in between. Do the two pages form a fixed snapshot?

<details>
<summary>Suggested answer</summary>

No. CL controls replica response thresholds for each individual read. Paging state does not create a multi-page transactional snapshot. If fixed data is needed, design a cutoff/watermark or snapshot pipeline.

</details>

## 28. Checklist for choosing consistency in production

- [ ] Know keyspace RF and **replica counts per datacenter**.
- [ ] Know the driver's local DC and request routing policy.
- [ ] Distinguish `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, and `ALL`.
- [ ] Do not confuse `ANY` with read consistency or `EACH_QUORUM` with ordinary reads.
- [ ] Understand the distinct role of `SERIAL`/`LOCAL_SERIAL` for LWT.
- [ ] Compute quorum over the **exact RF/scope**, not arbitrarily over total cluster nodes.
- [ ] Understand `R+W>RF` along with replica scope and the limits of overlap reasoning.
- [ ] Define acceptable freshness per operation.
- [ ] Have policies for read-after-write within the same DC and across DCs.
- [ ] Never treat ordinary quorum as optimistic locking or multi-partition ACID transactions.
- [ ] Use LWT/conditional mutations when state transitions require conditions.
- [ ] Treat `WriteTimeout` as a potentially uncertain outcome, never an automatic rollback.
- [ ] Have idempotency and reconciliation before retrying side effects.
- [ ] Do not auto-downgrade critical workflow CL during replica outages without an approved policy.
- [ ] Bound retries, speculative execution, and timeouts to SLOs.
- [ ] Never use high CL to fix queries missing a partition key or over-fetching.
- [ ] Verify generated CQL and actual CL from repositories/templates/driver.
- [ ] Account for caches, denormalized read models, TTL, and concurrent updates.
- [ ] Have processes to monitor hints, repairs, tombstones, and replication health.
- [ ] Measure P95/P99, timeout/unavailable counts, and visibility lag for new versions.
- [ ] Test replica failures on a test cluster with adequate RF/topology.
- [ ] Test inter-DC disconnects if the system is genuinely multi-DC.
- [ ] Provide UI messaging and degraded modes for stale data.
- [ ] Never run fault injection in production outside approved procedures.

**Conclusion:** **Consistency level** determines how many replicas must respond for a request to be acknowledged. `LOCAL_ONE` can favor availability and latency when few replicas remain, at the cost of higher stale-read risk. `LOCAL_QUORUM` enables read/write overlap within a suitably replicated DC and often balances freshness with surviving a single replica outage. `ALL` demands every replica and is therefore more fragile to failures. With **Spring Data Cassandra**, select CL **per business requirement and datacenter scope**, rely on partition keys for efficient queries, and add LWT, idempotency, bounded retries, and reconciliation whenever ordinary reads/writes cannot guarantee what the workflow requires.
