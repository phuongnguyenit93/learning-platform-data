# Testing Consistency Levels on a Multi-Node Cluster with Spring Data Cassandra

In Apache Cassandra, a successful `INSERT` statement **does not mean every node has stored the same value**, and a `SELECT` returning data **does not by itself prove replicas have converged**. Outcomes depend on **replication factor (RF)**, each operation's **consistency level (CL)**, node state, datacenter, timestamps, and concurrent writes.

This lesson belongs to the **Consistency** chapter in the **SPRING_DATA_CASSANDRA** module. The goal is to build a **repeatable testing workflow on a multi-node Cassandra cluster**, execute reads and writes through the Java driver and Spring infrastructure, fail one or more nodes in a test environment, and accurately explain what the results prove—and do not prove.

Examples use Spring Boot 3.x, Spring Data Cassandra, Java driver 4.x, JUnit 5, and a test cluster. Illustrative configuration commands must be adapted to your specific Cassandra version, topology, and operational rules.

## 1. Define exactly what you want to test

Before writing tests, separate different questions:

1. **Availability:** When one replica stops, do reads/writes at `ONE`, `LOCAL_QUORUM`, or `ALL` still succeed?
2. **Read-after-write capability:** After an acknowledged write, does a read at a given CL observe the newest value under the test conditions?
3. **Convergence:** Does a stopped node catch up on mutations after returning, and does the system run appropriate synchronization mechanisms?
4. **Write contention:** Do two writers updating the same key follow business rules, or just timestamp/last-write-wins?
5. **Atomic conditions:** When compare-and-set is truly required, do LWT statements properly handle `[applied]`, serial consistency, and timeouts?
6. **Multi-datacenter:** What does a `LOCAL_QUORUM` operation in DC A guarantee in DC B?

Never rely on a single "write then read back and see the right value" test and conclude the system has verified distributed cluster consistency.

| Test type | What it proves | What it does not automatically prove |
| --- | --- | --- |
| Baseline, all nodes up | RF, keyspace, driver, and CL config work. | Fault tolerance when a node stops. |
| Read/write with missing replica | Remaining replicas suffice for a specific CL. | Every record and every replica is completely identical. |
| Read-after-write | An observation matching expectations at the chosen CL. | Linearizability for all concurrent operations. |
| LWT `IF` | Condition guaranteed per LWT protocol within appropriate scope. | Multi-table/multi-partition ACID transactions. |
| Recovery and repair | Data gradually converges when the node returns. | No future errors or data loss can ever happen. |

## 2. Foundational model: RF, W, and R

**Replication factor** specifies how many logical replicas of a partition Cassandra stores in the configured topology. A request's **consistency level** determines the replica count/scope required to respond for the coordinator to return success.

With a single datacenter at **RF = 3** and all three relevant replicas live:

| CL | Read | Write | Replicas required to respond in example |
| --- | --- | --- | --- |
| `ONE` | Supported | Supported | 1 replica. |
| `LOCAL_ONE` | Supported | Supported | 1 replica in the local DC. |
| `QUORUM` | Supported | Supported | Majority of total replicas: `floor(RF / 2) + 1 = 2`. |
| `LOCAL_QUORUM` | Supported | Supported | Majority of the partition's replicas in the local DC: 2. |
| `ALL` | Supported | Supported | All 3 replicas. |
| `ANY` | Not for normal reads | Writes only (some cases) | May accept a hint before any replica stores data; **do not use to test read-after-write like `ONE`**. |

`QUORUM` and `LOCAL_QUORUM` share the threshold **2** in a single-DC example, yet **differ in semantics when a keyspace spans multiple DCs**. Likewise, `ONE` and `LOCAL_ONE` are not interchangeable labels in multi-datacenter deployments.

### 2.1. Quorum overlap rule

A common intuition:

\[
W + R > RF
\]

Where `W` is the number of replicas acknowledging writes and `R` is the number of replicas participating in reads **within the same relevant replica scope**.

With RF = 3, writing `LOCAL_QUORUM` (`W = 2`) and reading `LOCAL_QUORUM` (`R = 2`) ensures at least one replica lies in both the write set and the read set, provided both share the local DC and topology matches assumptions.

```mermaid
flowchart LR
    W["Write LOCAL_QUORUM"] --> R1["Replica A: ACK"]
    W --> R2["Replica B: ACK"]
    W -.-> R3["Replica C: may lag behind"]
    Q["Read LOCAL_QUORUM"] --> R2
    Q --> R3
    R2 --> X["Read/write sets intersect"]
```

**However, this is not a general linearizability guarantee.** Cassandra still performs reconciliation based on write timestamps, concurrent updates, deletes/tombstones, retries, and read/write conditions. Read-after-write tests should use a **dedicated key, no competing writers**, consistent timestamps, and verification that no TTL/delete interfered.

### 2.2. State hypotheses before testing

Suppose nodes `A`, `B`, `C` are all in `dc1`; the keyspace has RF = 3 in `dc1`, so each partition is replicated onto all three nodes in this three-node cluster.

| Replica status | Available replicas | `LOCAL_ONE` | `LOCAL_QUORUM` | `ALL` |
| --- | ---: | --- | --- | --- |
| A, B, C all live | 3 | Can satisfy | Can satisfy | Can satisfy |
| C stopped | 2 | Can satisfy | Can satisfy | Insufficient replicas |
| B and C stopped | 1 | Can satisfy if remaining replica is reachable | Insufficient replicas | Insufficient replicas |
| A, B, C all unreachable | 0 | No | No | No |

"Can satisfy" means **theoretically enough replicas**; requests can still fail due to timeouts, network/coordinator errors, schema/auth issues, or overload. Conversely, a failed/timed-out operation does not always prove **no replica received the mutation**.

## 3. Setting up a genuinely multi-replica test environment

### 3.1. Minimum requirements

To test the `LOCAL_QUORUM` threshold when losing one replica:

- **Three separate Cassandra nodes** in the same cluster and same `dc1`; each node has its own process, storage, and networking.
- Test keyspace using `NetworkTopologyStrategy` and **RF = 3 in `dc1`**.
- Application or test runner connects via driver with `local-datacenter = dc1`.
- Permission to **stop, restart, and observe individual nodes** in an isolated environment.
- Ensure no production data exists and never reuse keyspace/table names serving real users.

**A default `CassandraContainer` in Testcontainers runs only one Cassandra node.** It works well for mapping/repository/CQL integration tests, **but cannot demonstrate `LOCAL_QUORUM` thresholds or behavior across three distributed replicas**. Automated chaos tests require a real multi-node cluster or a distributed test environment with matching properties.

### 3.2. Inspect the cluster before creating data

On a host authorized to administer the test cluster, check topology with `nodetool status` on a node and confirm all three nodes are in the expected state (`UN` — Up/Normal) and in the right datacenter.

```text
# Run on the test environment; this is an ops CLI command.
nodetool status

# Check in cqlsh to see the local datacenter name of the connected node.
SELECT data_center FROM system.local;
```

The `SELECT` line is CQL; `nodetool status` is a shell command, not CQL. If `data_center` is not `dc1`, adapt RF/local DC to **reality** rather than changing DC names in the client to "force tests to run."

### 3.3. Create the test keyspace and table

```sql
CREATE KEYSPACE IF NOT EXISTS consistency_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;

CREATE TABLE IF NOT EXISTS consistency_lab.state_by_id (
    item_id uuid PRIMARY KEY,
    state text,
    revision int,
    changed_at timestamp
);
```

This simple schema intentionally uses `PRIMARY KEY (item_id)`. Each test uses a fresh `UUID` to avoid leftover data from prior runs.

**Testing warning:** If the keyspace already exists with a different RF, `CREATE KEYSPACE IF NOT EXISTS` does not alter its replication strategy. Verify keyspace RF via schema/metadata rather than assuming DDL success implies the new RF.

Do not add default table TTLs or manual timestamps in basic tests unless TTL/timestamps are what you are testing: they can introduce divergence unrelated to consistency.

### 3.4. Spring Boot configuration

Example test config (hostnames are illustrative):

```yaml
spring:
  cassandra:
    contact-points: node-a.test:9042,node-b.test:9042,node-c.test:9042
    local-datacenter: dc1
    keyspace-name: consistency_lab
    # If the cluster enables authentication/TLS, supply credentials
    # and trust material from a secret manager/test environment.
```

Spring Boot creates a `CqlSession` bean shared by `CassandraRepository` and `CassandraTemplate`. Use that same session for driver-level CQL tests; **do not close the injected `CqlSession` in every test**.

Listing three contact points **does not by itself prove the cluster has three nodes**: the driver uses contact points for topology discovery, while actual replica count depends on the keyspace and cluster. Always check `nodetool status`, RF, and driver connectivity together.

## 4. Baseline test: LOCAL_QUORUM write followed by LOCAL_QUORUM read

In Spring Data Cassandra, consistency can be specified in two places:

1. **Driver/Spring configuration defaults:** apply to statements without overrides.
2. **Per-statement or operation options:** `InsertOptions`/`QueryOptions`, `CqlTemplate` with statements, or `CqlSession` directly.

For test clarity, we use **Java driver 4.x** on the Spring-managed `CqlSession` bean so each command's CL is explicit in the test. This is not advice to abandon `CassandraRepository`: repositories remain right for normal business code, while low-level statements help verify consistency explicitly.

### 4.1. Integration test with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CassandraConsistencyIntegrationTest {

    @Autowired
    CqlSession session;

    @Test
    void quorumWriteThenQuorumReadReturnsValueWithoutConcurrentWrites() {
        UUID id = UUID.randomUUID();

        SimpleStatement write = SimpleStatement.builder(
                "INSERT INTO consistency_lab.state_by_id " +
                "(item_id, state, revision, changed_at) " +
                "VALUES (?, ?, ?, ?)")
            .addPositionalValues(id, "READY", 1, Instant.now())
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();

        session.execute(write);

        SimpleStatement read = SimpleStatement.builder(
                "SELECT state, revision " +
                "FROM consistency_lab.state_by_id WHERE item_id = ?")
            .addPositionalValue(id)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();

        Row row = session.execute(read).one();

        assertNotNull(row);
        assertEquals("READY", row.getString("state"));
        assertEquals(1, row.getInt("revision"));
    }
}
```

This is a **baseline test**. It shows that client and cluster can execute reads/writes at `LOCAL_QUORUM` and read back the expected value under test conditions. It **does not yet prove** fault tolerance when a replica is stopped, since the test induces no node failures.

### 4.2. Why is this test meaningful?

- A fresh `item_id` with no competing writers makes read-after-write behavior straightforward to interpret.
- `LOCAL_QUORUM` is specified explicitly on both write **and** read, independent of driver defaults.
- The full partition key is present in `WHERE` so the query routes accurately.
- The read fetches the written row/fields without relying on scan order or indexes.
- Each test uses a unique ID so tests can run in parallel without interfering.

Still, `assertEquals` after one read cannot measure **convergence lag across all replicas**, nor does it reveal anything about write timeouts or missing-node thresholds.

## 5. Testing when one replica is lost: what should happen?

### 5.1. Controlled fault-injection procedure

Perform only on a **test cluster that can be stopped and restored**:

1. Verify all three nodes are Up/Normal, RF = 3 in `dc1`, and the `LOCAL_QUORUM` baseline test passes.
2. Create a dedicated ID for the node-failure test; if you need a baseline reference, write a starting value at CL `ALL` before stopping the node.
3. Stop or isolate **one** Cassandra node, say node C, using an authorized orchestration tool.
4. Wait for the driver and remaining nodes to recognize the updated topology, or set an explicit wait budget.
5. Write and read **at `LOCAL_QUORUM`**; with two reachable replicas remaining, it should still be able to serve requests in theory.
6. Use another ID to test **`ALL`**; expect it cannot satisfy all three replicas while node C remains disconnected.
7. Record returned errors, latency, coordinator, replica status, and request details.
8. Restore node C, verify cluster health returns to normal, and handle repair/hints per test operations procedures.

```mermaid
sequenceDiagram
    participant T as Test runner / Spring
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C

    Note over C: Node C is unreachable
    T->>A: WRITE LOCAL_QUORUM
    A->>B: Mutation
    B-->>A: ACK
    A-->>T: Success, two replicas met
    T->>A: READ LOCAL_QUORUM
    A->>B: Read request
    B-->>A: Replica response
    A-->>T: Quorum result
    T->>A: WRITE ALL
    Note over A,C: Not enough three replicas to complete ALL
    A-->>T: Unavailable / timeout
```

The diagram is a **conceptual model**, not a full trace of every Cassandra message. The coordinator does not have to be replica A; the driver can select another coordinator, and exact timeout/error types depend on when failure is detected.

### 5.2. Expected outcomes must be clearly distinguished

| Test while node C is down | Expectation | What else to observe |
| --- | --- | --- |
| `WRITE LOCAL_ONE` | Can succeed with one live replica. | Which replica received the write; do not claim all replicas are synced. |
| `READ LOCAL_ONE` | Can succeed. | May read stale data if the chosen replica lags behind. |
| `WRITE LOCAL_QUORUM` | Can succeed with two live replicas. | p95 latency, timeouts, availability. |
| `READ LOCAL_QUORUM` | Can succeed with two live replicas. | Returned value assuming no competing writers. |
| `WRITE ALL` | Cannot achieve three ACKs while one replica is down. | Classify the error; **do not claim all mutations rolled back**. |
| `READ ALL` | Insufficient replicas to satisfy. | `Unavailable` or timeout depending on timing. |

When a `WRITE ALL` test fails, never assert "no data was written." A mutation may already have reached one or two replicas before the client learned `ALL` could not be met. If a later test reads the same ID and sees the new value, that is not necessarily a Cassandra consistency violation.

### 5.3. Example verification commands using CQL shell

`cqlsh` supports setting consistency for an interactive session. Use only on a test cluster:

```text
CONSISTENCY LOCAL_QUORUM;

-- CQL: statements inside the shell.
INSERT INTO consistency_lab.state_by_id (item_id, state, revision)
VALUES (22222222-2222-2222-2222-222222222222, 'ONE_DOWN', 1);

SELECT state, revision FROM consistency_lab.state_by_id
WHERE item_id = 22222222-2222-2222-2222-222222222222;

CONSISTENCY ALL;

-- Switch to a different ID to avoid polluting verified results.
INSERT INTO consistency_lab.state_by_id (item_id, state, revision)
VALUES (33333333-3333-3333-3333-333333333333, 'ALL_TRY', 1);
```

`CONSISTENCY` is a `cqlsh` command, not CQL syntax sent inside a prepared statement. When `ALL` fails, record the **exception class and root cause** rather than checking for any generic exception and declaring pass.

## 6. Two replicas down: why do ONE and QUORUM differ?

In a three-replica cluster in one DC, if only **one replica** remains reachable:

- `LOCAL_ONE` can still **succeed** for partitions whose surviving replica is up.
- `LOCAL_QUORUM` needs **two** replicas, so it cannot be satisfied.
- `ALL` needs all **three**, so it also cannot be satisfied.

This illustrates the trade-off between **availability** and **consistency guarantees**. Higher CL raises required responses and lowers availability when multiple replicas fail.

**Never automatically downgrade CL from `LOCAL_QUORUM` to `LOCAL_ONE` on timeout** without business approval. Lowering CL to keep availability alters read-after-write guarantees and data visibility.

In tests, log both requested CL and actual executed CL. Switching CL for retries/fallbacks requires its own test case and business policy rather than being hidden inside a retry handler.

## 7. Stale reads: how to test without drawing false conclusions?

A common experiment:

1. Write `state='OLD'` at `ALL` while all three nodes are healthy.
2. Slow down or isolate one replica.
3. Write `state='NEW'` at `LOCAL_QUORUM` onto the two live replicas.
4. Bring the old replica back, then read at `LOCAL_ONE` multiple times.
5. Observe whether any read returns `OLD`.

**Important:** This is an experiment to **observe the possibility of stale reads**, not a deterministic test that must always produce a stale read. The driver has coordinator-selection strategies, the replica may sync via hints/read repair/repair, and recovery timing varies across runs.

Do not write:

```java
// Wrong: assuming a stale read must always occur after restoring a node.
// assertEquals("OLD", readAtConsistency(LOCAL_ONE));
```

If the experiment sees no stale reads, that **does not prove `LOCAL_ONE` always reads the latest value**. If it does see a stale read, log the exact conditions: write/read CL, live replicas, timing, coordinator node, record ID, and node recovery time.

### 7.1. Test correctness rather than chasing probabilistic staleness

More reliable assertions:

- With a new key and no competing writers: `WRITE LOCAL_QUORUM` succeeds, then `READ LOCAL_QUORUM` in the same DC returns the expected data.
- When one of three replicas is unreachable: operations requiring `ALL` **cannot complete with full replicas** once fault injection is verified.
- When only one replica remains: operations requiring `LOCAL_QUORUM` cannot meet the threshold.
- For `LOCAL_ONE`: tests **only observe the outcome**, never asserting it is always fresh or always stale.

To verify data actually exists on **each individual replica**, use controlled internal/local inspection or repair verification tools on the test cluster; merely sending multiple requests via one driver does not guarantee they hit different replicas.

## 8. Distinguishing timeouts, unavailable, and uncertain write state

One of the most serious testing mistakes is concluding **no mutation occurred** solely because the client caught an exception.

There are at least three classes of phenomena:

| Phenomenon | Interpretation | What the application should do |
| --- | --- | --- |
| Not enough live replicas to meet CL when coordinator evaluates | Typically surfaces as an unavailable error. | Check topology/RF/CL and retry/fallback policies. |
| Enough expected replicas, yet too few respond before timeout | Read/write timeout. | Check latency, load, networking; never assume no mutation occurred. |
| Client/connection drops before learning outcome | **Uncertain state**. | Reconcile state and apply idempotent retries where appropriate. |

In the Java driver, you may encounter `UnavailableException`, `ReadTimeoutException`, `WriteTimeoutException`, or other connection/driver errors. Never write `assertThrows(RuntimeException.class, ...)` and conclude it failed due to CL: **a missing table, wrong password, or CQL syntax error would also pass that assertion**.

A fault-injection test should:

1. Verify target nodes actually stopped/recovered.
2. Verify schema and baseline read/write succeed before injecting faults.
3. Catch and classify exact exceptions; if an unexpected error occurs, mark the **test failed**.
4. On failed/timed-out writes, read back per proper procedure and **accept uncertain state** if unverifiable.
5. Use fresh IDs per scenario so mutations never bleed across tests.

### 8.1. Idempotent writes and retries

`INSERT`/`UPDATE` in Cassandra is generally an upsert by primary key. Rewriting the same value to the same key can be retry-friendly in certain scenarios, yet:

- Unmanaged write timestamps can cause newer data and older versions to compete.
- Counter operations do not share safe retry semantics.
- LWTs and workflows outside Cassandra (payments, emails) need dedicated handling.
- Aggressive automatic retries can overload an already degraded cluster.

When business correctness matters, define an **idempotency key**, expected states, and reconciliation rules instead of merely counting successful CQL calls.

## 9. Testing consistency under concurrent writes

`LOCAL_QUORUM` confirms replica counts, yet does not turn read-modify-write into a concurrent transaction.

Suppose two workers both read `revision=5` and try setting different `state` values:

```text
Worker A: SELECT revision=5
Worker B: SELECT revision=5
Worker A: UPDATE state='APPROVED', revision=6
Worker B: UPDATE state='CANCELLED', revision=6
```

If both use regular `UPDATE`s:

- Both may succeed at the chosen CL.
- The winning value depends on timestamps and conflict resolution, not the business ordering the developer wanted.
- Writes across multiple partitions/tables do not become ACID transactions by picking `LOCAL_QUORUM`.

If business logic requires **only one writer allowed to transition from revision 5**, use conditional CQL and LWT:

```sql
UPDATE consistency_lab.state_by_id
SET state = 'APPROVED',
    revision = 6
WHERE item_id = 11111111-1111-1111-1111-111111111111
IF revision = 5;
```

Cassandra returns `[applied] = true/false`. **Read and assert** this flag instead of merely checking that the statement threw no exception.

### 9.1. Java driver testing LWT

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

UUID id = UUID.randomUUID();

// Assumes id does not yet exist in the test keyspace.
SimpleStatement first = SimpleStatement.builder(
        "INSERT INTO consistency_lab.state_by_id " +
        "(item_id, state, revision) VALUES (?, ?, ?) IF NOT EXISTS")
    .addPositionalValues(id, "PENDING", 1)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();

SimpleStatement second = SimpleStatement.builder(
        "INSERT INTO consistency_lab.state_by_id " +
        "(item_id, state, revision) VALUES (?, ?, ?) IF NOT EXISTS")
    .addPositionalValues(id, "DUPLICATE", 1)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();

assertTrue(session.execute(first).wasApplied());
assertFalse(session.execute(second).wasApplied());
```

This code belongs in a test context that already has `CqlSession session`; in JUnit, place it inside a `@Test` method with an injected session. `LOCAL_SERIAL` serves the conditional phase of LWT; `LOCAL_QUORUM` in the regular phase has its own semantics. For multi-DC, evaluate `SERIAL` vs. `LOCAL_SERIAL` scope and the write behavior of all other clients.

**Do not equate LWT tests with `W + R > RF` tests.** LWT has its own conditional/consensus protocol; tests must assert `wasApplied()` as well as conflict and timeout cases.

## 10. Multi-datacenter clusters: LOCAL vs. GLOBAL

Suppose a keyspace spans two datacenters:

- `dc1` has RF = 3.
- `dc2` has RF = 3.

Illustrative CQL configuration:

```sql
CREATE KEYSPACE IF NOT EXISTS consistency_multidc_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
```

**This model requires enough topology nodes to place replicas properly**; you cannot run only three nodes total, declare RF = 3 in both DCs, and expect behavior matching a six-replica cluster.

| CL | Where responses are required | Meaning in multi-DC testing |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in coordinator's local DC. | Prefers intra-region read/write paths. |
| `LOCAL_QUORUM` | Majority of replicas in the **local DC**. | 2/3 replicas in `dc1` if client uses `dc1`; does not wait for `dc2` quorum. |
| `QUORUM` | Majority across **total keyspace RF**. | With 6 replicas, threshold is typically 4; may need replicas from another DC. |
| `EACH_QUORUM` | Majority in **each DC**, for supported write CLs. | 2/3 in `dc1` **and** 2/3 in `dc2`. |
| `ALL` | All six replicas. | Low fault tolerance; latency/availability depend on every replica. |

When writing `LOCAL_QUORUM` in `dc1`, the operation does not need `dc2` quorum to return success. Therefore, an immediate `LOCAL_ONE`/`LOCAL_QUORUM` read in `dc2` **carries no cross-DC read-after-write guarantee equivalent to same-DC quorum**, especially when cross-region links lag or fail.

### 10.1. Cross-region test scenario

1. Write a new record with `LOCAL_QUORUM` in `dc1`.
2. Immediately read with `LOCAL_QUORUM` in `dc1`; verify the result.
3. Read in `dc2` using a client with `local-datacenter = dc2`; **measure** time until the new data appears rather than asserting instant visibility.
4. Sever the link between the two DCs in the test environment; verify reads/writes in each DC at local CL and observe stale reads.
5. Restore cross-region connectivity, and verify convergence, hints/repair, and final state.
6. Repeat with global or per-DC CL when business contracts truly require it, measuring added latency and error rates.

**Do not use a `CqlSession` configured with `local-datacenter=dc1` and assume a `LOCAL_QUORUM` query sent to `dc2` behaves as "client-local in dc2."** Control coordinators and client routing according to your hypothesis.

## 11. Node recovery: hints, repair, and convergence

After replica C is stopped while A and B continue processing writes:

- Node C may miss mutations written while unreachable.
- Cassandra may use **hinted handoff** to replay some missed mutations within configured downtime limits.
- **Anti-entropy repair** reconciles data across replicas per operational policies.
- Reads at suitable CL and read-repair mechanisms can affect how replicas converge, depending on Cassandra version.

**Do not test by "restarting the node and sleeping 2 seconds; surely it is synced."** Hints are not a permanent replacement for repair, have retention windows, and are not always guaranteed after every outage.

### 11.1. Recovery verification procedure

1. Bring node C back up and verify it returns to normal status.
2. Monitor stream/hint/repair errors and failed request counts.
3. Follow the test cluster's operations procedure to run necessary reconciliation/repair if the test requires proving replica convergence.
4. Re-read scenario-specific IDs using appropriate CLs.
5. If required to **prove each replica** has the data, use controlled internal verification tools rather than merely sending repeated `LOCAL_ONE` `SELECT`s.
6. Verify the service returns to normal with no unusual timeouts or large backlogs.

Never run heavy repairs in production just to demonstrate a lesson; on live clusters, repair impacts I/O, disk, and network and must follow operational runbooks.

## 12. Writing accurate and repeatable fault-injection tests

A trustworthy multi-node test should be structured in **phases**:

```mermaid
flowchart TD
    START["Verify topology/RF/schema"] --> BASE["Baseline: all nodes UP"]
    BASE --> SEED["Seed data + generate unique IDs"]
    SEED --> FAULT["Disconnect exactly one replica / link"]
    FAULT --> WAIT["Confirm fault actually took effect"]
    WAIT --> TEST["Execute CL matrix and log results"]
    TEST --> RECOVER["Restore node"]
    RECOVER --> VERIFY["Verify convergence + serviceability"]
    VERIFY --> REPORT["Save results and scope conclusions accurately"]
```

### 12.1. Test conditions to keep fixed

- **Topology:** node count, DC/racks, token map, and keyspace replication factor.
- **Versions:** Cassandra, driver, Spring Data Cassandra, and coordinator/CL configuration.
- **Dataset:** dedicated test keyspace, distinct UUIDs across scenarios.
- **Ordering:** baseline → fault injection → testing → recovery; never run uncoordinated parallel chaos.
- **Timeouts:** driver timeout and cluster node-down detection delay.
- **Recovery criteria:** node Up/Normal, healthy repair/hint state, and data verification.
- **Logging:** request ID, `item_id`, read/write CL, error class, timestamps, topology, and stopped node.

### 12.2. Avoid semantically invalid assertions

| Easy-to-write but wrong assertion | Replace with |
| --- | --- |
| "`WRITE ONE` succeeded so all 3 nodes have the data." | Conclude only that `ONE` threshold was met; test convergence separately. |
| "`READ ONE` wasn't stale so every ONE read is consistent." | Record as a single observation; do not generalize into a guarantee. |
| "`WRITE ALL` timed out so no replica wrote." | Record uncertain state; inspect actual state if needed. |
| "`LOCAL_QUORUM` succeeded so we have ACID transactions." | Conclude only that the request was acknowledged at that CL. |
| "Single-node Testcontainers ran QUORUM so we survive 1-node failure." | Build a multi-replica environment and inject real node failures. |
| "Saw new state after restart so all replicas are repaired." | Use proper runbooks/observability to verify convergence. |

### 12.3. Sample test results table

| Scenario | RF/DC | Live replicas | Write CL | Read CL | Expected | Actual result |
| --- | --- | ---: | --- | --- | --- | --- |
| Baseline | 3 / dc1 | 3 | LOCAL_QUORUM | LOCAL_QUORUM | Write/read succeed, accurate value | Fill when run |
| Lose one node | 3 / dc1 | 2 | LOCAL_QUORUM | LOCAL_QUORUM | Still serves if cluster is healthy | Fill when run |
| Lose one node | 3 / dc1 | 2 | ALL | — | Cannot satisfy ALL | Fill when run |
| Lose two nodes | 3 / dc1 | 1 | LOCAL_ONE | LOCAL_ONE | Can serve on remaining replica | Fill when run |
| Lose two nodes | 3 / dc1 | 1 | LOCAL_QUORUM | — | Insufficient quorum | Fill when run |
| After recovery | 3 / dc1 | 3 | LOCAL_QUORUM | LOCAL_QUORUM | Reads accurately without competing writes | Fill when run |

The "Actual result" column should record latency and exact error types, not just `PASS`/`FAIL`.

## 13. Monitoring performance and operational impact

Higher CL levels can affect latency, especially when one replica lags. Measure:

| Metric group | Examples |
| --- | --- |
| Client | p50/p95/p99 latency by CL, timeouts, retries, error rates. |
| Driver | Selected coordinator, failed request counts, connection health. |
| Cluster | Node Up/Down, replica availability, pending tasks, dropped messages. |
| Write/read | Success rate, `Unavailable`, read/write timeouts, load on hot partitions. |
| Recovery | Hint backlog, repair progress, time until reads converge. |
| LWT | `[applied]=false` rate, contention, serial-phase latency. |

Do not benchmark peak throughput on a healthy cluster and conclude you found the best CL. A CL strategy is a **business decision** balancing latency, availability, and observable guarantees.

Examples:

- Event logs tolerating a brief read delay → a lower CL may fit.
- Payment state requiring read-after-write confirmation within a DC → consider quorum reads/writes in that DC plus a suitable concurrency protocol.
- Creating unique resources by business key → use LWT/conditions or matching workflow design, **not merely higher CL**.

Optimizing partition keys, paging, and row limits remains essential: raising CL cannot fix a query scanning many partitions or hitting a hot partition.

## 14. Integrating consistency tests with CassandraRepository and CassandraTemplate

In business code, Spring Data Cassandra usually uses `CassandraRepository` or `CassandraTemplate`, not necessarily `CqlSession` directly. Call path:

```mermaid
flowchart LR
    S["Spring Service"] --> R["CassandraRepository / CassandraTemplate"]
    R --> M["Entity mapping, query/options"]
    M --> D["CqlSession / Java driver"]
    D --> C["Cassandra replica/coordinator"]
```

Verify consistency at the **layer where it actually applies**:

1. What is the session/driver default CL configured to?
2. Are `InsertOptions`, `QueryOptions`, or `UpdateOptions` overriding specific operations?
3. Do `@Query` methods use different statement options than CRUD methods?
4. Do repository calls share the exact same keyspace/local DC as raw driver tests?
5. Do list queries use pagination or projections that trigger multiple read requests?

Conceptual example when your Spring Data Cassandra version supports consistency level on `InsertOptions`:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.InsertOptions;
import org.springframework.data.cassandra.core.CassandraTemplate;

// template is a Spring-injected bean.
InsertOptions options = InsertOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

// entity must be properly mapped to the table in the test keyspace.
template.insert(entity, options);
```

**Do not assume** `repository.save(entity)` uses the same CL as a handwritten statement setting `LOCAL_QUORUM`. If production code relies on driver defaults while integration tests only test statement overrides, those are two different config paths. Test the production path too or verify actual default configuration.

With paging, each page is part of a sequence of requests and **provides no automatic snapshot**; CL does not alter constraints around data changing between pages.

## 15. Scenarios and self-check questions

### Scenario A — Losing one node

A cluster has three nodes in `dc1`, keyspace RF = 3. One node stops, leaving two healthy nodes. The team runs:

- `INSERT` at `LOCAL_QUORUM`.
- `SELECT` at `LOCAL_QUORUM`.
- A new `INSERT` at `ALL`.

Predict which requests can succeed, which cannot meet the threshold, and why a failed `INSERT ALL` does not prove no mutation occurred.

### Scenario B — ONE occasionally reads stale data

The team writes at `LOCAL_QUORUM` yet reads at `LOCAL_ONE`, occasionally observing stale state while replicas converge. Is Spring Data Cassandra mapping broken? What should be checked before increasing timeouts?

### Scenario C — Stale test does not reproduce

A test tries to demonstrate `LOCAL_ONE` can return stale data, yet 100 runs all return the new value. Can you conclude `LOCAL_ONE` guarantees reading the latest data? Why?

### Scenario D — Concurrent writes

Two workers both read `revision=3`, then each updates status and sets `revision=4` at `LOCAL_QUORUM`. What guarantees only one worker wins? If nothing does, what CQL statement is needed?

### Scenario E — Multi-DC

A keyspace has RF = 3 in `dc1` and RF = 3 in `dc2`. A `LOCAL_QUORUM` write in `dc1` succeeds. Does an immediate `LOCAL_QUORUM` read from a client in `dc2` always see that write? Distinguish `LOCAL_QUORUM`, `QUORUM`, and `EACH_QUORUM`.

### Scenario F — Write timeout

A client sends a mutation and receives `WriteTimeoutException`. The test asserts the table does not contain that record. Is this assertion sound? What verification strategy should replace it?

### Scenario G — Node recovery

Node C returns to Up/Normal status after downtime. Can a single `SELECT LOCAL_ONE` returning the right data prove node C is completely synchronized? Why?

**Suggested answers:**

1. Two replicas suffice for `LOCAL_QUORUM`, so writes/reads can succeed; `ALL` requires all three and cannot meet its threshold. A failed `ALL` write can still leave mutations on replicas that received it before erroring.
2. Not necessarily a mapping bug. Check RF, actual CLs, replicas, timestamps, concurrent writes, hints/repair, and client configuration.
3. No. The result is only a conditional observation; replicas may have converged, the driver picked a fresh replica, or timing avoided staleness.
4. `LOCAL_QUORUM` does not guarantee one writer wins by revision. Use LWT like `UPDATE ... IF revision = 3` and inspect `[applied]`.
5. There is no same-DC overlap guarantee when reading in another DC. `LOCAL_QUORUM` only waits for local DC majority; `QUORUM` spans total replicas; `EACH_QUORUM` is for writes requiring quorum in every DC.
6. No. A timeout does not prove no replica received the mutation. Reconcile using appropriate reads, state/idempotency, and controlled retry policies.
7. No. A single query might not hit node C; supported replica/repair verification procedures are required.

**Key takeaway:** Testing consistency in Cassandra must rely on **real RF, CL, topology, and fault injection**. With RF = 3 in one DC, `LOCAL_QUORUM` needs 2 replicas; `ALL` needs 3. A high-CL operation does not turn Cassandra into a relational transactional system, and a timeout does not mean rollback. In Spring Data Cassandra, verify CL is applied on the **exact target operations**, separate availability tests from read-after-write tests, control contention with LWT when business rules demand it, and measure convergence after nodes return.

### Version-specific reference documentation

- [Apache Cassandra — Consistency levels](https://cassandra.apache.org/doc/stable/cassandra/dml/dmlAboutDataConsistency.html)
- [Apache Cassandra — Data replication](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html)
- [Apache Cassandra — Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/repair.html)
- [Apache Cassandra Java Driver 4 — Consistency](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/consistency/)
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/)
