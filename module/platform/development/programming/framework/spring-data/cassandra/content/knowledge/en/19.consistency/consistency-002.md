# ONE, QUORUM, ALL, and Datacenter-Aware Consistency Levels

In Apache Cassandra, a partition's data is typically replicated across multiple nodes. A read or write operation does not necessarily have to wait for **all** copies to reply. Cassandra lets you choose a **consistency level (CL)** per request to specify how many replicas must participate in acknowledgment. Three familiar names are `ONE`, `QUORUM`, and `ALL`; for multi-datacenter systems there are also `LOCAL_ONE`, `LOCAL_QUORUM`, and `EACH_QUORUM`. Misunderstanding these levels can lead to unrealistic expectations about data freshness, fault tolerance, or cross-region latency.

This lesson belongs to the **Consistency** chapter of the `SPRING_DATA_CASSANDRA` module. We will connect Cassandra's replica model with practical operations via **Spring Data Cassandra**: repositories, `CassandraTemplate`, `QueryOptions`, `@Consistency`, prepared statements, and the Java Driver. In parallel, the lesson explains why consistency cannot replace query-driven table design, partition keys, paging, and distributed system performance control.

**Keep in mind from the start:** consistency level is a **per-request acknowledgment rule**, not the number of nodes in the cluster, not the replication factor, not the isolation level of a SQL transaction, and it does not mean that data across all replicas is already identical when the request returns.

## 1. Foundational terminology

| Term | Meaning in Cassandra | Do not confuse with |
|---|---|---|
| **Node** | A machine/Cassandra process participating in the cluster | A logical replica of every partition |
| **Partition** | A unit of data identified by the partition key | An individual row or an entire table |
| **Replica** | A node storing a copy of a partition per the replication strategy | A client-configured contact point |
| **Replication factor (RF)** | Number of copies per keyspace; with `NetworkTopologyStrategy`, configured **per datacenter** | Consistency level |
| **Coordinator** | The node receiving a request from the driver and coordinating with replicas | Always a replica or always a leader |
| **Consistency level (CL)** | Number/scope of replicas required to respond to complete a request | The actual number of existing replicas or replicas that received the mutation |
| **Datacenter (DC)** | A logical/physical group of nodes for placement, locality, and resilience | A single node or a keyspace |
| **Token** | Value computed from the partition key to determine placement | Row sequence number or write timestamp |
| **Quorum** | Majority of copies in the target RF set: `floor(RF / 2) + 1` | A fixed constant equal to 2 |

When a table is partitioned by `account_id`, all rows with the same `account_id` belong to one logical partition, regardless of how many clustering rows exist. The replication strategy determines which nodes hold that partition.

For example: a keyspace has RF=3 in `dc1`. Each partition has three target replicas in that DC. For **a single request**, `ONE` needs one replica to respond, `QUORUM` needs two, and `ALL` needs three. The coordinator can still send mutations to the remaining replicas; CL specifies the **completion threshold**, not a limit on how many nodes receive the request.

## 2. Where does consistency level appear in the read/write path?

```mermaid
flowchart LR
    A["Spring service"] --> B["Repository / CassandraTemplate / CqlSession"]
    B --> C["Java Driver selects coordinator"]
    C --> D["Coordinator"]
    D --> R1["Replica R1"]
    D --> R2["Replica R2"]
    D --> R3["Replica R3"]
    R1 --> D
    R2 --> D
    R3 --> D
    D --> E["Respond once CL is satisfied"]
    E --> A
```

At a high level:

1. The application builds a CQL statement and attaches a CL, or uses the driver/session default.
2. The driver selects a coordinator according to topology and load-balancing policy. If a routing key is available from a prepared statement, the driver can prefer a replica of the partition.
3. The coordinator identifies which replicas to contact based on the partition key, keyspace, and RF.
4. While executing the request, the coordinator waits for **enough responses per CL** or returns an error/timeout if not met.
5. Remaining replicas may continue receiving/updating data via Cassandra's mechanisms.

**There is no fixed leader per partition as in some other databases.** Any eligible node can act as coordinator; token-aware routing reduces hops, but does not automatically change CL.

The read and write paths are not identical: write acknowledgment concerns how many replicas accepted the mutation under the protocol; a read response must gather and reconcile data/digests according to Cassandra's read path. Therefore, **read CL** and **write CL** must be analyzed separately.

## 3. RF and the keyspace determine the replica set

A test keyspace in a single datacenter:

```sql
CREATE KEYSPACE IF NOT EXISTS consistency_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
```

`dc1` is an illustrative DC name and must match the cluster metadata. RF=3 only makes healthy operational sense when the DC has enough eligible nodes to store three replicas of a partition. **Do not set RF=3 on a single-node lab and expect three-replica cluster behavior.**

Illustrative table:

```sql
CREATE TABLE consistency_lab.accounts_by_id (
    account_id uuid PRIMARY KEY,
    owner_name text,
    balance_minor bigint,
    updated_at timestamp
);
```

Query path:

```sql
SELECT account_id, owner_name, balance_minor, updated_at
FROM consistency_lab.accounts_by_id
WHERE account_id = ?;
```

`account_id` is a single partition key. If all primary operations read/write by ID, this is a favorable access pattern. If you need "all accounts with balance greater than N," raising CL will not enable efficient filtering by `balance_minor`; you must design an appropriate table/projection or search mechanism.

**RF is distinct from the number of contact points.** The driver may be configured with only one or a few contact points to discover the cluster; RF is still determined by the keyspace and replication strategy.

## 4. ONE: prioritizing a minimal acknowledgment threshold

**`ONE`** is a standard consistency level requiring **one replica** to respond for the request to be considered successful.

### For writes

With RF=3, the coordinator may forward the mutation to all three replicas, but needs only one response to satisfy the `ONE` threshold. This often reduces latency and preserves availability when some replicas are slow or unavailable.

Consequence: after a successful `ONE` write, **there is no guarantee from that CL alone that the other two replicas have received the same value**. Another `ONE` read may hit a replica that has not converged yet, especially during network issues or reads close in time to the write.

### For reads

A `ONE` read only needs a response from one eligible replica. If that replica does not yet hold the newest update in the current system state, the application may observe a stale value.

**Example:**

- RF=3, `R1` has received the updated balance.
- `R2` and `R3` do not yet have the update.
- A `ONE` write returns success after `R1` acknowledges.
- A `ONE` read can fetch the value from a replica that has not received the update, because a threshold of one does not force the read to intersect with the write-acknowledging replica.

Therefore, **`ONE` is typically suitable when the system tolerates some convergence lag**, such as telemetry data, certain dashboards, or read-heavy workloads that do not require the next read to immediately see a just-completed write.

In multi-DC environments, `ONE` requires one replica response under global semantics; the driver preferring a local node is a **coordinator/replica selection policy**, not a locality guarantee equivalent to `LOCAL_ONE`.

## 5. QUORUM: a majority of replicas must respond

**`QUORUM`** is computed over the total RF of the keyspace across the relevant datacenters. Formula:

```text
Q = floor(N / 2) + 1

N = total RF across DCs in the keyspace (for QUORUM).
```

Example in **one DC**:

| RF | `ONE` | `QUORUM` | `ALL` |
|---:|---:|---:|---:|
| 1 | 1 | 1 | 1 |
| 2 | 1 | 2 | 2 |
| 3 | 1 | 2 | 3 |
| 4 | 1 | 3 | 4 |
| 5 | 1 | 3 | 5 |

With RF=3, `QUORUM` requires two replicas; it can complete when one replica fails to respond, **provided the remaining two replicas respond within the timeout and request conditions**.

A `QUORUM` read has the opportunity to reach at least one replica that previously acknowledged a `QUORUM` write within the same three-replica set. This overlap principle is the basis for Cassandra offering stronger consistency when appropriate R/W values are chosen. However, do not automatically claim every `QUORUM` request is a linearizable transaction: concurrency, timestamps, replica state, retries, and operation type still matter.

### Is QUORUM free?

No. Compared to `ONE`, the coordinator must wait for more replicas to reply. When one replica is slow, `QUORUM` reads/writes can experience higher tail latency. Conversely, compared to `ALL`, `QUORUM` allows some replicas to be unresponsive while requests still complete.

In a multi-DC cluster, `QUORUM` may require responses from a remote DC. This is why `QUORUM` must be clearly distinguished from `LOCAL_QUORUM` when designing multi-region services.

## 6. ALL: high acknowledgment threshold, lower availability

**`ALL`** requires **every replica in the RF set** to satisfy the request threshold.

With RF=3:

- A write at `ALL` is only acknowledged after all three replicas respond.
- A read at `ALL` requires all replicas according to its semantics.
- If one required replica is unavailable or fails to respond in time, the request can fail even though the other two replicas are healthy.

`ALL` does not mean "every node in the cluster" when the keyspace RF is smaller than the node count; it concerns **the partition's replicas**. For instance, in a 12-node cluster with RF=3, an `ALL` request does not require all 12 nodes to acknowledge.

`ALL` is usually unsuitable as the default for online services requiring high availability, since a single unresponsive replica can cause requests to fail. In multi-DC setups, waiting for all replicas across every DC can also add significant latency.

**Note:** even if `ALL` returns success, Cassandra does not thereby create cross-table ACID transactions or enforce uniqueness on regular columns. Data remains subject to the system's timestamp, conflict resolution, and concurrency rules.

## 7. Availability comparison in a single DC with RF=3

Assume a partition has three replicas `R1, R2, R3` in the same `dc1`, and networking and coordinators outside this scope are operating normally.

| Available replicas | `ONE` | `QUORUM` | `ALL` |
|---:|---|---|---|
| 3/3 | Can complete | Can complete | Can complete |
| 2/3 | Can complete | Can complete | Insufficient replicas |
| 1/3 | Can complete | Insufficient replicas | Insufficient replicas |
| 0/3 | Insufficient replicas | Insufficient replicas | Insufficient replicas |

This table describes **replica thresholds** and does not promise every request will succeed whenever enough nodes are up: coordinators, timeouts, tombstones, networking, read/write failures, and data state can still cause failures.

Do not confuse **live node count** with **available replicas for a specific partition**. When RF is less than the DC's node count, having three live nodes does not prove all three replicas of a specific partition are alive.

### Single-node RF=1 case

On a single-node lab with a keyspace at RF=1, `ONE`, `QUORUM`, and `ALL` all require **one** replica. Testing the three CLs on that lab **cannot measure the fault-tolerance differences** of RF=3. To study quorum and failover, you need a topology with enough replicas and a proper test environment.

## 8. The W + R > RF formula: meaning and limits

In Cassandra documentation, the well-known rule is:

```text
R = number of replicas required to reply for read CL
W = number of replicas required to acknowledge for write CL
N = replication factor within the same replica set

If R + W > N
→ any set of R read replicas will intersect with any set of W write replicas
  (assuming a stable replica set and topology).
```

With RF=3:

| Write CL | Read CL | W + R | Guaranteed replica-set overlap? |
|---|---|---:|---|
| ONE (1) | ONE (1) | 2 | No: 2 ≤ 3 |
| ONE (1) | QUORUM (2) | 3 | No: 3 ≤ 3 |
| QUORUM (2) | ONE (1) | 3 | No: 3 ≤ 3 |
| QUORUM (2) | QUORUM (2) | 4 | Yes: 4 > 3 |
| ALL (3) | ONE (1) | 4 | Yes: 4 > 3 |
| ONE (1) | ALL (3) | 4 | Yes: 4 > 3 |

For example, `QUORUM + QUORUM` at RF=3 guarantees that two groups of two replicas share **at least one common replica**. If the write finished before the read began, with no competing overwrites or abnormal replica-set changes, this provides a basis for the read to detect the written data.

**Do not over-interpret this:** the overlap rule is purely set math. Cassandra resolves conflicts using timestamps and read reconciliation. A write timeout can leave an "unknown whether written" state; concurrent writes with unexpected timestamps can lead to different business outcomes. Controlling concurrent state transitions requires conditional updates/LWT or appropriate business versioning.

In particular, **W and R must be evaluated over the same replica set/DC**. If you write at `LOCAL_QUORUM` in `dc1` but read at `LOCAL_QUORUM` in `dc2`, the two acknowledged sets do not belong to the same set of local replicas; you cannot apply `2 + 2 > 3` in DC1 and claim DC2 reads will see the write.

## 9. Why are LOCAL levels needed in multi-datacenter systems?

Suppose a keyspace has two DCs, each with three replicas:

```sql
CREATE KEYSPACE IF NOT EXISTS geo_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
```

The keyspace's total RF for a partition is **6**, yet each DC has its own replica set with RF=3. If a service runs near `dc1` and wants to avoid latency/availability dependencies on `dc2`, **LOCAL** levels are typically better suited than global ones.

```mermaid
flowchart LR
    S["Application near dc1"] --> C["Coordinator in dc1"]
    subgraph DC1["Datacenter dc1 — RF=3"]
        A["Replica A"]
        B["Replica B"]
        D["Replica C"]
    end
    subgraph DC2["Datacenter dc2 — RF=3"]
        E["Replica D"]
        F["Replica E"]
        G["Replica F"]
    end
    C --> A
    C --> B
    C --> D
    C -. "Cross-DC replication" .-> E
    C -. "Cross-DC replication" .-> F
    C -. "Cross-DC replication" .-> G
```

In this model, the coordinator may contact replicas in both DCs as part of execution, but **`LOCAL_QUORUM` waits for a quorum in the local DC** without requiring a remote DC quorum before acknowledging the request. This improves isolation when another DC has an outage, at the cost of **no guarantee that new data has been acknowledged in the other DC** when the request returns.

## 10. LOCAL_ONE and LOCAL_QUORUM

### LOCAL_ONE

`LOCAL_ONE` requires **one replica in the local datacenter** to respond. It is close to `ONE` in count when local RF > 0, but the replica scope is restricted to the local DC.

Good fit: a telemetry read service that is not overly sensitive to stale data and wants to minimize latency while avoiding responses from a distant DC. If the local DC loses all replicas of a partition, a `LOCAL_ONE` request **does not automatically fall back to a remote DC** to satisfy `LOCAL_ONE`.

### LOCAL_QUORUM

`LOCAL_QUORUM` requires a **majority of replicas in the local DC**:

```text
RF in local DC = 3
LOCAL_QUORUM = floor(3 / 2) + 1 = 2
```

With `geo_lab`, a request in `dc1` needs **two of the three replicas in dc1**. It does not need to wait for `dc2` replicas to meet this threshold, so it can keep working when the remote DC loses connectivity. This is a popular choice when an online service reads/writes in **one primary DC for the request** while still replicating data to other DCs.

**A `LOCAL_QUORUM` read in dc1 and a `LOCAL_QUORUM` write in dc1** have overlapping acknowledgment sets if both have RF=3 and there are no unusual concurrent writes. However, **a `LOCAL_QUORUM` read in dc2 immediately after a `LOCAL_QUORUM` write in dc1** can see stale data if replication to dc2 has not converged yet. If business requirements demand immediate cross-DC read-after-write, you must design the consistency policy and routing workflow accordingly rather than relying on the word `LOCAL`.

### Per-DC quorum does not depend on total RF

If `dc1` has RF=3 and `dc2` has RF=2:

- `LOCAL_QUORUM` in `dc1` requires 2.
- `LOCAL_QUORUM` in `dc2` requires 2.
- Global `QUORUM` is calculated over RF=5, so it requires 3.

Do not apply one `RF=3` formula to every DC when the replication strategy configures different counts per DC.

## 11. QUORUM, EACH_QUORUM, and ALL with two DCs

With `geo_lab` having `dc1:3`, `dc2:3`:

| CL level | Threshold/scope | Characteristics |
|---|---|---|
| `ONE` | 1 valid replica globally | Does not enforce local DC at the CL level |
| `LOCAL_ONE` | 1 replica in the local DC | Depends only on the local DC |
| `QUORUM` | 4/6 total replicas | May require remote DC; not necessarily 2 in each DC |
| `LOCAL_QUORUM` | 2/3 replicas in the local DC | Does not wait for remote DC quorum |
| `EACH_QUORUM` | **Write**: 2/3 replicas in **each** DC | Per-DC threshold, increases cross-DC dependency |
| `ALL` | 6/6 replicas | Requires all replicas, depends on every DC |

**`EACH_QUORUM` is for writes in this Cassandra model**, not a general read CL option to "read a quorum from every DC." Ensuring a read observes the latest mutations across all DCs requires examining system requirements, read/write strategies, and synchronization techniques rather than specifying an unsupported CL name on `SELECT`.

### Example: DC2 suffers a complete outage

Suppose all three replicas in `dc2` are unresponsive while the three `dc1` replicas are healthy:

- `LOCAL_ONE` or `LOCAL_QUORUM` via a local `dc1` coordinator/path **can** succeed.
- Global `QUORUM` needs 4/6, but only 3/6 remain → **insufficient replicas**.
- An `EACH_QUORUM` write needs quorum in both `dc1` and `dc2` → **insufficient**.
- `ALL` needs 6/6 → **insufficient**.

Thus, choosing `QUORUM` instead of `LOCAL_QUORUM` for a service running in DC1 can **accidentally force requests to depend on the remote DC**, reducing availability when cross-region links drop.

### Global QUORUM does not balance replicas evenly across DCs

A 4/6 quorum could be 3 replicas in DC1 + 1 in DC2, or 2 + 2, depending on which replicas respond. It **does not require each DC to provide its own quorum**, so it cannot substitute for `EACH_QUORUM` when per-DC write acknowledgment is required.

## 12. Other levels: TWO, THREE, ANY, SERIAL, LOCAL_SERIAL

Beyond the primary levels, Cassandra has specialized options:

| Level | Meaning | Notes |
|---|---|---|
| `TWO` | Requires 2 replicas to respond | Absolute threshold; not a majority for every RF |
| `THREE` | Requires 3 replicas to respond | Useless if RF/replica set cannot satisfy it |
| `ANY` | **Write-only**: may acknowledge when the mutation is stored as a hint even if it has not reached a target replica | Cannot be used for reads; does not guarantee data is immediately readable |
| `SERIAL` | Serial consistency for the LWT consensus phase globally | Does not replace regular CL for every `SELECT` |
| `LOCAL_SERIAL` | LWT consensus phase scoped to the local DC | Suitable when LWTs are designed for locality |
| `EACH_QUORUM` | Write quorum in each DC of the keyspace | Not a regular read level |

**`ANY` differs from `ONE`.** When all target replicas of a partition are unavailable, an `ANY` write under suitable conditions can be accepted via a hint. Success at `ANY` **does not guarantee you can immediately read that data with a `ONE`/`LOCAL_ONE` read** before the replica receives the replayed mutation. Therefore, do not choose `ANY` just because you want "never to drop a request" on sensitive business operations.

**`SERIAL` and `LOCAL_SERIAL`** relate to lightweight transactions, covered in detail in section 17. They are not equivalent to `ALL`, and they do not turn a plain `SELECT` into a locking transaction.

## 13. Spring Data Cassandra: connection config is not CL

In Spring Boot with Spring Data Cassandra, connection config may look like:

```yaml
spring:
  cassandra:
    contact-points:
      - 10.20.1.11
      - 10.20.1.12
    port: 9042
    local-datacenter: dc1
    keyspace-name: consistency_lab
    schema-action: NONE
```

This is an **illustrative configuration**, not real project IPs or keyspaces. `local-datacenter` helps the driver identify the local DC and load-balancing locality. However, setting `local-datacenter: dc1` **does not automatically mean every statement uses `LOCAL_QUORUM`**; default consistency still depends on Java Driver configuration or statement-specific options.

`schema-action: NONE` keeps schema management outside startup, avoiding the risk of `RECREATE` wiping tables/data. It is **not directly related** to how many ACKs are awaited on reads/writes.

If the application needs a default CL for most requests, you can configure it via a driver execution profile and override it on critical query paths. Exact profile/property names depend on Spring Boot and Java Driver versions; do not configure multiple overlapping defaults without understanding precedence.

### Illustrative driver config

With Java Driver 4.x, a HOCON config might use:

```hocon
datastax-java-driver {
  basic.request.consistency = LOCAL_QUORUM
  basic.request.timeout = 3 seconds
}
```

Ensure this config file is **actually loaded by the active `CqlSession`**, not merely present on the classpath. If there are multiple sessions or execution profiles, verify the resolved values. Also, some workloads will need `LOCAL_ONE` or another CL depending on the use case; you do not have to force everything onto one default.

## 14. Setting CL directly on a repository method with @Consistency

Spring Data Cassandra supports the `@Consistency` annotation for repository query methods on supported versions.

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

public interface AccountRepository
        extends CassandraRepository<AccountById, UUID> {

    @Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
    @Query("SELECT * FROM accounts_by_id WHERE account_id = ?0")
    AccountById findWithLocalQuorum(UUID accountId);
}
```

In this example, `AccountById` is the entity mapped to `accounts_by_id`; full entity code must include `@Table("accounts_by_id")`, `@PrimaryKey("account_id")`, and mappings for the remaining columns. The keyspace is selected via session configuration.

Advantages of the annotation:

- The **method's** consistency policy is visible directly in the repository.
- API callers are unlikely to forget passing CL when all calls share the same requirement.
- Well-suited when the use case is stable and CL does not vary per request.

Limitation: if the same method needs different CLs depending on the read path (for example, `LOCAL_ONE` for a dashboard, `LOCAL_QUORUM` for reconciliation), hardcoding it with an annotation can be inflexible. In that case, split into two methods or use `QueryOptions` as supported by your version.

**Do not confuse a `SELECT`'s CL with the CL of other `save`/`insert` operations.** An annotation on one query method does not automatically change the default CL for the entire repository or session.

## 15. QueryOptions: choosing consistency per invocation

Spring Data Cassandra's `QueryOptions` can be passed as a **special parameter** in a repository query method; it is not a `WHERE` bind parameter.

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface AccountRepository
        extends CassandraRepository<AccountById, UUID> {

    @Query("SELECT * FROM accounts_by_id WHERE account_id = ?0")
    AccountById findByIdWithOptions(
        UUID accountId,
        QueryOptions options
    );
}
```

Example of two call styles:

```java
import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions quickRead = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .timeout(Duration.ofSeconds(2))
    .pageSize(50)
    .build();

QueryOptions verifiedRead = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .timeout(Duration.ofSeconds(3))
    .pageSize(50)
    .build();

AccountById a = repository.findByIdWithOptions(accountId, quickRead);
AccountById b = repository.findByIdWithOptions(accountId, verifiedRead);
```

`accountId` is the **partition key value**; `options` is handled by Spring Data as statement options. It does not occupy a `?1` placeholder and does not alter the table or query.

**Important:** `pageSize(50)` is the target number of rows per driver page fetch, **not CQL `LIMIT 50`**. Because this query selects a single row by single primary key, page size makes little difference here; the parameter is included in the example only to distinguish between option types.

If a method has both `@Consistency` and `QueryOptions` overriding consistency, precedence may depend on the version. The clearest way to maintain it is to **pick one source of truth for CL per use case** and verify the actual statement with an integration test.

## 16. Using CqlSession/PreparedStatement to control each statement

If you need direct driver APIs or a reusable prepared statement, set CL on `BoundStatement`:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class AccountReadDao {

    private final CqlSession session;
    private final PreparedStatement find;

    public AccountReadDao(CqlSession session) {
        this.session = session;
        this.find = session.prepare(
            "SELECT account_id, owner_name, balance_minor, updated_at " +
            "FROM consistency_lab.accounts_by_id WHERE account_id = ?"
        );
    }

    public Long readBalance(UUID id) {
        if (id == null) {
            throw new IllegalArgumentException("accountId is required");
        }

        BoundStatement bound = find.bind(id)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(java.time.Duration.ofSeconds(3));

        Row row = session.execute(bound).one();
        if (row == null || row.isNull("balance_minor")) {
            return null;
        }
        return row.getLong("balance_minor");
    }
}
```

The class above is an illustrative DAO: a real application requires injection and `CqlSession` lifecycle managed by Spring Boot, the right keyspace/schema, and business handling when an account does not exist. `null` can mean either "no row" or "nullable value," so production APIs often use DTOs/`Optional` that distinguish those states.

**Java Driver 4.x `BoundStatement` is immutable-style**: `setConsistencyLevel(...)` returns a new statement; you must keep the returned value or use a builder. Do not call the setter and discard the result assuming the object is mutated in place.

This example also shows the independence of three concepts:

- `WHERE account_id = ?` selects the partition.
- Prepared metadata lets the driver choose a token-aware coordinator.
- `LOCAL_QUORUM` defines the replica response threshold within the DC; it does not change the partition key or selected columns.

For `CassandraTemplate`/`CassandraOperations`, overloads accepting appropriate options exist in supported versions. When using the mapping-level API, verify the exact option type—`QueryOptions`, `InsertOptions`, `UpdateOptions`, or `WriteOptions`—depending on the operation; **do not assume a `SELECT` option applies verbatim to every `INSERT`/`UPDATE`**.

## 17. SERIAL, LOCAL_SERIAL, and lightweight transactions

Requirements such as **"create an account only if the ID does not exist"** or **"transition status NEW → PAID only if it is still NEW"** require a consensus-backed conditional check in Cassandra.

Examples:

```sql
INSERT INTO consistency_lab.accounts_by_id (
    account_id, owner_name, balance_minor, updated_at
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

Or:

```sql
UPDATE consistency_lab.accounts_by_id
SET balance_minor = ?
WHERE account_id = ?
IF balance_minor = ?;
```

These statements use **lightweight transactions (LWT)**. In the Java Driver, you can set regular CL and serial CL via the API:

```java
BoundStatement conditional = prepared.bind(
        newBalance, accountId, oldBalance)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);
```

This snippet assumes `prepared` has prepared the `UPDATE` statement above and variables have the right CQL types. `LOCAL_SERIAL` governs the LWT consensus phase, while `LOCAL_QUORUM` is the regular CL for the corresponding request phase. Check LWT rules against your Cassandra version and replication topology, and ensure all clients touching the same key use compatible semantics.

**Do not confuse:** setting `LOCAL_SERIAL` on a query without `IF` **does not add a comparison condition**. And LWT is not a multi-row/multi-table SQL transaction with general isolation. It carries higher coordinator/consensus overhead than normal writes, so use it only when uniqueness or conditional state truly requires it.

LWT results must also be checked to see **whether the condition was applied**, rather than relying solely on no exception being thrown. In the Java Driver, conditional DML results expose application status in the first row (for example `[applied]`). With Spring Data, use the API/mapping that returns conditional write outcomes according to your version.

## 18. What CL does not guarantee

Several misconceptions cause serious bugs:

| Misconception | Accurate understanding |
|---|---|
| "A QUORUM write means all replicas already have the data." | Only a majority of the RF set is required; other replicas may not have converged yet |
| "A ONE read always sees the immediately preceding ONE write." | There is no guarantee the read set and write set intersect |
| "A QUORUM read in DC2 will definitely see a LOCAL_QUORUM write in DC1." | You cannot infer that from another DC's local quorum |
| "ALL means every node in the cluster." | Only the partition/keyspace's relevant replicas |
| "LOCAL_QUORUM means RF=2." | Quorum is a function of RF in the local DC |
| "Higher CL always means more correct business state." | Does not prevent overwrites, timestamp conflicts, read/write races, or wrong partition keys |
| "Setting consistency guarantees unique external IDs." | Uniqueness must be modeled via primary key and may require LWT |
| "Setting CL on a repository auto-syncs projection tables." | Denormalized tables require their own write/update mechanisms |
| "LOCAL_ONE automatically fails over to a remote DC when the local DC is down." | LOCAL requires replicas in the local DC; cross-region failover requires a separate strategy |
| "A QUORUM read is a snapshot read transaction." | Cassandra does not provide multi-row/multi-table snapshots by default like an RDBMS |
| "A timeout proves the write did not happen." | The mutation may have reached replicas before the timeout |

### Timestamps and write conflicts

Cassandra reconciles values using write timestamps. If two clients write the same cell with timestamps and business ordering that do not align, **last-write-wins by timestamp** can produce an outcome different from "the request sent last." CL does not resolve this by itself. In critical cases, manage timestamps/monotonic transitions and use LWT when conditions are needed.

### No atomic transactions across multiple projections

An application with two tables `orders_by_id` and `orders_by_customer_day` may update one table successfully while the other times out. Even with `LOCAL_QUORUM` on both, that does not mean a multi-table transaction committed atomically and isolated for all queries. Cassandra batches have specific semantics and limits and do not replace general RDBMS isolation/rollback.

## 19. Read repair, hinted handoff, repair: relationship to consistency

Cassandra provides mechanisms to help replicas converge or recover from failures:

- **Read reconciliation/read repair:** in applicable situations and versions, a read can detect differences among copies and participate in repairing them, with latency/behavior impacts to understand.
- **Hinted handoff:** a coordinator can store hints for temporarily unavailable replicas and replay mutations when they return. Hints have configuration, time, and reliability limits.
- **Anti-entropy repair:** an operational process to synchronize replicas, critical for data and tombstones in long-lived clusters.
- **Compaction:** merges SSTables and processes tombstones under suitable conditions; not a replacement for replication/repair.
- **Topology change/rebuild:** when adding, removing, or replacing nodes, metadata/token ownership changes and streaming/schema handling is needed.

`LOCAL_ONE` or `QUORUM` **does not eliminate the need for repair**. Systems need proper backups, repairs, and monitoring—especially with TTLs, deletes, and prolonged replica outages. Retention design and `gc_grace_seconds` must align with the repair schedule to limit the risk of deleted data resurrecting.

**Do not rely solely on "reads will repair replicas"**, especially for partitions that are rarely read. Read repair behavior also varies across Cassandra versions and table configurations.

## 20. Common errors when RF/CL are misconfigured

| Symptom | What to check | Remediation |
|---|---|---|
| `UnavailableException` | Not enough live replicas for the requested CL | Check RF, DC, node health, and choose CL matching requirements |
| `ReadTimeoutException` | Insufficient read responses within the timeout | Check replica/coordinator latency, tombstones, networking, timeouts |
| `WriteTimeoutException` | Insufficient write ACKs within the deadline | Do not blindly retry with a new ID; check idempotency |
| `ReadFailureException` / `WriteFailureException` | Replicas returned errors during execution | Investigate server cause, query error, node state |
| `LOCAL_QUORUM` fails on single-node lab | Local RF > available nodes | Use lab-appropriate RF or add real replicas |
| `QUORUM` is slow in multi-DC | Requests may depend on cross-DC round trips | Evaluate `LOCAL_QUORUM` if semantics allow |
| Immediate read-after-write is sometimes stale | R+W do not overlap, different DC, replica lag, concurrent writes | Check read/write CL on the same replica set and workflow |
| `ALL` fails frequently when a node has issues | CL depends on every replica | Use only when business goals accept the trade-off |
| LWT is slow | Serial consensus phase and contention | Limit LWT to truly necessary invariants |
| Queries remain slow after lowering CL | Missing partition key, tombstones, fan-out, or hot partitions | Fix data model, paging, and workload |
| Results differ between DCs | Replication not yet converged or differing local reads | Check repair/replica state and cross-DC consistency |

**Distinguish unavailable from timeout:** `unavailable` generally means not enough replicas were known to be alive from the outset to satisfy the threshold; `timeout` means the request did not receive enough responses in time even though it was sent according to plan. Other failures occur mid-flight due to replica errors. Retry logic and business error reporting must depend on the error type and operation idempotency.

## 21. Lab: experimenting with ONE, QUORUM, ALL

This lab must be performed only on a **dedicated test cluster** where stopping nodes will not affect real data. To observe different levels, choose **one DC with at least three nodes and a keyspace with RF=3**.

### Step 1: create keyspace and table

```sql
CREATE KEYSPACE IF NOT EXISTS consistency_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS consistency_lab.accounts_by_id (
    account_id uuid PRIMARY KEY,
    owner_name text,
    balance_minor bigint,
    updated_at timestamp
);
```

In real environments, the DC name may differ from `dc1`; verify with admin tools before creating the keyspace. If you need to change RF on an existing keyspace, follow proper replication-change/repair procedures rather than altering it and assuming data immediately has enough replicas.

### Step 2: write and read using cqlsh

In **cqlsh**, `CONSISTENCY` is a **separate cqlsh command**, not a clause appended to the end of every `SELECT`:

```sql
CONSISTENCY ONE

INSERT INTO consistency_lab.accounts_by_id (
    account_id, owner_name, balance_minor, updated_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'Minh',
    100000,
    '2026-11-25T03:00:00Z'
);

CONSISTENCY QUORUM

SELECT account_id, owner_name, balance_minor
FROM consistency_lab.accounts_by_id
WHERE account_id = 11111111-1111-1111-1111-111111111111;

CONSISTENCY ALL

SELECT account_id, owner_name, balance_minor
FROM consistency_lab.accounts_by_id
WHERE account_id = 11111111-1111-1111-1111-111111111111;
```

When all three replicas are healthy and data has converged, the reads may return the same result. That **does not prove the CLs are equivalent**; it only shows the test did not create conditions that distinguish them.

### Step 3: simulate losing one replica in the lab

1. Identify the partition's replicas using the appropriate tool; do not assume every node is a replica under different topologies/RFs.
2. Stop **one** replica node in the three-node test cluster.
3. Run the same queries with `ONE`, `QUORUM`, and `ALL`.
4. Expect `ONE` and `QUORUM` to succeed if the other two replicas respond; `ALL` lacks enough replicas.
5. Restart the node and verify repair/hints/health following proper lab procedures.
6. Never stop production nodes or inject network faults on systems with real users.

### Step 4: test multi-DC differences

In another test cluster with `dc1:3` and `dc2:3`:

- Write a value with `LOCAL_QUORUM` from `dc1`.
- Read it back with `LOCAL_QUORUM` from `dc1`.
- Read from `dc2` and discuss how remote replicas might not yet be converged during slow networks or failures.
- Simulate an unavailable remote DC **only in the lab**; compare `LOCAL_QUORUM` against `QUORUM`/`ALL`.
- Do not use an RF=1 lab to draw conclusions about cross-DC fault tolerance.

### Step 5: inspect statement options via Spring

Using the `AccountById` entity and a repository method accepting `QueryOptions`:

```java
QueryOptions one = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .build();

QueryOptions quorum = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

AccountById a = repository.findByIdWithOptions(accountId, one);
AccountById b = repository.findByIdWithOptions(accountId, quorum);
```

Verify that the generated CQL is `WHERE account_id = ?`; measure latency, timeouts, results, and actual CL on your exact Spring Data/Driver version. Merely comparing two Java objects on a completely healthy cluster is **insufficient** to evaluate CL behavior.

### Expected outcomes and what not to infer

| Test | Model expectation | Do not infer |
|---|---|---|
| RF=3, 3 healthy replicas | `ONE`/`QUORUM`/`ALL` can succeed | Different CLs are meaningless |
| RF=3, one replica unavailable | `ONE`/`QUORUM` can succeed; `ALL` insufficient | Every `QUORUM` query is guaranteed low latency |
| RF=3, two replicas unavailable | `ONE` can succeed; `QUORUM`/`ALL` insufficient | A `ONE` write already exists on every replica |
| Two DCs RF=3 each, DC2 down | DC1 `LOCAL_QUORUM` can work | Global `QUORUM` is still guaranteed |
| Write `LOCAL_QUORUM` DC1, immediate read `LOCAL_QUORUM` DC2 | May wait for replication/convergence | DC1's `W+R>RF` guarantees DC2 reads |
| LWT `IF NOT EXISTS` | Returns whether condition was applied | No exception thrown means the insert created a row |

## 22. Choosing CL by workload category

No single CL is optimal for every system. Decisions must be based on data model, stale-data tolerance, latency, and topology.

| Workload | Option to consider | Questions to answer |
|---|---|---|
| Telemetry tolerating brief lag | `LOCAL_ONE` | How stale is acceptable? |
| Recently updated order details within the same DC | `LOCAL_QUORUM` for reads/writes if RF fits | Is read-after-write needed? Are there concurrent writers? |
| Critical write when both DCs must acknowledge | `EACH_QUORUM` for writes if cross-DC is required/accepted | Is failing requests when a remote DC is down acceptable? |
| Reports requiring fresh data from multiple regions | Dedicated multi-DC read/sync strategy, possibly `QUORUM` | What global freshness is actually guaranteed? |
| Conditional state transitions | LWT with `LOCAL_SERIAL`/`SERIAL` and suitable regular CL | For which keys is linearizability required, and at what latency trade-off? |
| High-uptime, multi-region online service | Per-region `LOCAL_QUORUM`, or `LOCAL_ONE` if eventual is acceptable | How do routing/failover behave when a region fails? |

This table offers **evaluation guidelines**, not mandatory defaults. For example, a financial service cannot treat `LOCAL_QUORUM` as solving all balance and transfer requirements; invariants, atomic updates, conflict resolution, and audit trails still need dedicated design.

For queries missing a partition key or scanning many partitions, picking `LOCAL_ONE` to lower latency may not be enough. Schema changes, reducing tombstones, and managing paging typically have a far greater impact.

## 23. Design and operations checklist

1. **Replica set:** know the keyspace RF per datacenter and for the queried partition.
2. **Topology:** verify DCs/racks, node health, token map, and the driver's local DC.
3. **Read/write semantics:** define required post-write freshness and concurrent write handling.
4. **Calculations:** choose `ONE`/`QUORUM`/`ALL` by threshold; in multi-DC, distinguish `LOCAL_QUORUM`, `QUORUM`, and `EACH_QUORUM`.
5. **Overlap rule:** apply `R + W > N` only to the same replica set, understanding timestamp/concurrency limits.
6. **Failover:** determine which requests continue when losing a replica, an entire DC, or cross-region links.
7. **Java scope:** know whether CL is set at driver default, execution profile, `@Consistency`, or `QueryOptions`.
8. **Actual statement:** never assume one annotation or connection setting automatically sets CL for every API.
9. **Prepared/routing:** queries use the proper partition key and the driver has metadata to prefer replicas.
10. **Paging:** `pageSize` differs from `LIMIT`; do not materialize huge partitions unboundedly.
11. **Timeout/retry:** distinguish unavailable, timeout, and failure errors; retry only when safe/idempotent.
12. **LWT:** use `SERIAL`/`LOCAL_SERIAL` only when a conditional transaction is genuinely needed.
13. **Maintenance:** have repair, hinted handoff monitoring, backups, and tombstone handling processes.
14. **Testing:** lab with adequate nodes/RF and representative multi-DC topology; never inject faults in production.
15. **Observability:** collect p95/p99 latency, timeouts, retries, read/write CL, replica health, and hot partitions.
16. **Data model:** partition/clustering keys and query-driven tables remain the foundation for efficient queries.

**Conclusion:** `ONE` requires one replica, `QUORUM` requires a majority, and `ALL` requires all replicas of a partition per RF. In multi-datacenter systems, `LOCAL_ONE` and `LOCAL_QUORUM` confine the acknowledgment threshold to the local DC; `QUORUM` computes majority over total RF, while `EACH_QUORUM` requires a write quorum in each DC. With **Spring Data Cassandra**, these choices are applied via driver config, `@Consistency`, `QueryOptions`, or statement options, but effectiveness and correctness still depend on **query-driven table design, partition keys, concurrency, network latency, paging, and cluster operations**.

## References

- [Apache Cassandra — Configuring Data Consistency](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/consistency.html): read/write consistency principles and quorum.
- [Apache Cassandra — Replication](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html): distributed model, partitions, replicas, and consistency.
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): `CREATE KEYSPACE`, `NetworkTopologyStrategy`, and replication.
- [Apache Cassandra Java Driver — Consistency](https://apache.github.io/cassandra-java-driver/4.18.1/core/consistency/): consistency levels, statement options, and serial consistency.
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Consistency` and `QueryOptions` in repositories.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): mapped queries and data operation options.
