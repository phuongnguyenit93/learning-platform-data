# Distinguishing Single-Node Evidence from Multi-Node Cluster Consistency Testing in Spring Data Cassandra

A passing **Spring Data Cassandra** test on a single Cassandra container is a good sign: entities map properly, repositories issue CQL, data reads back by partition key, and basic exception handling works. Yet that result **does not prove** the application behaves properly when data spans multiple replicas, a node goes down, the coordinator changes, or two clients update concurrently through different nodes.

In the **Testing** chapter, this lesson explains how to interpret evidence boundaries, structure tests from a single node up to a multi-node cluster, build scenarios covering replication, consistency levels, LWTs, paging, and network faults, and report results with explicit scope limits. This is practical guidance tied to query-driven table design and distributed data modeling in the `SPRING_DATA_CASSANDRA` module.

## 1. What Does a Test Actually Prove?

Tests support only the conclusions matching the **system model, data, faults, and measurements** actually executed. Separate four layers:

| Test Layer | Environment | Can Prove | Cannot Yet Conclude |
| --- | --- | --- | --- |
| **Unit tests** | Mocked repositories, mappers, or services | Business rules, time boundaries, exception classification, retry branches | Whether Cassandra executes CQL/mapping/LWT accurately |
| **Single-node integration tests** | One real Cassandra instance, usually via Testcontainers; RF=1 | Table structure, key mapping, CQL, repositories, `CassandraTemplate`, basic paging, TTL, and single-node LWTs | Distributed replicas, node loss, multi-replica quorum, consensus under network faults |
| **Multi-node cluster integration tests** | Multiple real nodes in **the same cluster**, keyspace with appropriate RF | App behavior across multiple coordinators/replicas, availability under node loss, consistency behavior, contended LWTs | Automatically proving every network partition, every timing window, or untested datacenters |
| **Fault-tolerance / operational testing** | Cluster with fault injection, trace/metric observation, sufficient load and duration | App behavior under controlled faults, heavy load, recovery/reconciliation | Absolute guarantees outside the simulated topology, configuration, and faults |

**Example of an accurate statement:**

> "`ResourceRepository.findById()` reads the entity with a composite partition key accurately on single-node Cassandra, given the created schema and test record."

Never turn that result into "the repository guarantees consistent reads when a replica disconnects." Those two statements test **two different properties**.

### 1.1. Separating Direct Evidence from Inference

| Observation | Sound Conclusion | Overreach Beyond Evidence |
| --- | --- | --- |
| `save()` then `findById()` returns the same value on RF=1 | Mapping and read/write path work in this test case | The latest value is always read from every replica |
| LWT `IF version = 1` returns `[applied]=false` on a second write on one node | The CAS condition was evaluated in this environment | LWT continues working properly when a coordinator or replica fails |
| `LOCAL_QUORUM` query succeeds while all three nodes are healthy | The cluster satisfies the query with the sent CL config | The cluster stays available if two replicas disconnect |
| `LOCAL_QUORUM` succeeds when one node in the replica set is down | Sufficient replicas remain for quorum in the constructed scenario | Every operation is safe against any network fault or full-DC loss |
| Two LWTs contend on the same key via two coordinators; only one applies | Conditional writes are mutually exclusive in this concurrency case | All side effects outside Cassandra also execute exactly once |

## 2. Foundations to Understand Before Designing Cluster Tests

### 2.1. Partition Keys, Replication Factor, and Consistency Level

The partition key determines the partition and replica set storing the data. **Replication factor (RF)** is the target replica count in a datacenter for the keyspace; **consistency level (CL)** is the number of replicas or acknowledgement level required for an operation. Merely running multiple containers in Docker is **not enough**: they must join the same cluster and the keyspace must actually use the right RF.

Example of a datacenter `dc1` with **3 nodes, RF=3**:

| CL Within One DC | Typical Requirement at RF=3 | When Only Two Replicas Can Respond |
| --- | --- | --- |
| `ONE` | 1 replica response | Can succeed if an eligible replica is reachable |
| `LOCAL_QUORUM` | Majority of replicas in local DC: `floor(3/2)+1 = 2` | Can succeed |
| `ALL` | All 3 replicas | Fails if even one replica cannot respond |

With **RF=1**, `QUORUM` arithmetically requires only **one** replica. Using `QUORUM` in a single-node test does not turn it into a distributed quorum test. Conversely, setting RF=3 when only one node is available causes quorum/`ALL` operations to fail for lacking replicas; nor is that proof that multi-node mechanics were tested.

In Cassandra, data is reconciled via timestamps and replica state, which can yield temporary divergence. With RF=3, quorum reads and writes generally overlap on a replica, yet **you should not unconditionally assume** every read linearizes cleanly ahead of every concurrent write. You must account for operation types, timestamps, network faults, repairs, and contention conditions. If *compare-and-set* on state or version is required, use LWT/optimistic locking per its protocol.

### 2.2. Two Kinds of Consistency to Separate

- **Regular read/write consistency** (`ONE`, `LOCAL_QUORUM`, `ALL`, etc.): governs how many replicas must respond and the trade-off between availability, latency, and data freshness.
- **LWT serial consistency** (`SERIAL`, `LOCAL_SERIAL`): governs the consensus protocol for `IF` conditional operations. An LWT also has a regular consistency level for its read/write phase. Configure and test both when drawing conclusions about LWTs.

Spring Data Cassandra's `@Version` can implement optimistic locking via conditional mutations. A `@Version` conflict test on a single node is useful for checking versions and exceptions, but is insufficient to evaluate Paxos failures or multi-coordinator cases. Using repositories, `CassandraTemplate`, or direct CQL must also be distinguished because each write path may use different CL settings or version-checking protocols.

## 3. Single-Node Evidence Layer: Design and Limits

### 3.1. Goals to Set for Single-Node Testcontainers

Focus on contracts **verifiable on a single node**:

1. `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, `@Column` mappings, `UUID`, `Instant`, collections, enums/converters.
2. Repositories and `CassandraTemplate` reading/writing exact keys without generating unintended partitions or queries.
3. CQL validity against real schemas; checking `INSERT`, `UPDATE`, `DELETE`, key lookups, and `IF` conditions.
4. `Slice`/`Pageable` boundaries or driver paging state, ensuring no duplicate/missing rows on a **stable dataset**.
5. TTL and timestamps: bounded expiration checks; do not demand immediate SSTable compaction of tombstones.
6. `@Version` or LWT operations failing due to stale versions and translating to appropriate domain errors.

Never use `@DataCassandraTest` with mocked repositories as proof that real Cassandra ran. A Spring slice test or `@SpringBootTest` proves real interaction only when it connects to a live Cassandra container.

### 3.2. Example Integration Test with One Real Cassandra Instance

The example below uses JUnit 5, Java Driver 4, and Testcontainers' Cassandra module. The `CassandraContainer` package can differ across Testcontainers major versions; pin dependencies to match your project stack.

```java
@Testcontainers
class SingleNodeCassandraIT {
    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>(DockerImageName.parse("cassandra:4.1"));

    @Test
    void writesAndReadsByFullPartitionKey() {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                    cassandra.getHost(), cassandra.getMappedPort(9042)))
                .withLocalDatacenter("datacenter1")
                .build()) {

            session.execute("CREATE KEYSPACE IF NOT EXISTS evidence_one " +
                "WITH replication = {'class':'SimpleStrategy', " +
                "'replication_factor':1}");
            session.execute("CREATE TABLE IF NOT EXISTS " +
                "evidence_one.orders_by_id (" +
                "tenant_id uuid, order_id uuid, status text, " +
                "version bigint, PRIMARY KEY ((tenant_id, order_id)))");

            UUID tenantId = UUID.randomUUID();
            UUID orderId = UUID.randomUUID();
            session.execute(SimpleStatement.newInstance(
                "INSERT INTO evidence_one.orders_by_id " +
                "(tenant_id, order_id, status, version) " +
                "VALUES (?, ?, ?, ?)",
                tenantId, orderId, "PENDING", 1L));

            Row row = session.execute(SimpleStatement.newInstance(
                "SELECT status, version FROM evidence_one.orders_by_id " +
                "WHERE tenant_id = ? AND order_id = ?",
                tenantId, orderId)).one();

            assertNotNull(row);
            assertEquals("PENDING", row.getString("status"));
            assertEquals(1L, row.getLong("version"));
        }
    }
}
```

With Spring Boot, wire `spring.cassandra.contact-points`, `spring.cassandra.local-datacenter`, and the corresponding keyspace/schema via `@DynamicPropertySource` (property names depend on Spring Boot version). Then use real repositories/services to verify mapping and `@Version` behavior. When a test uses `CqlSession` directly as shown above, conclusions cover only the driver and CQL, **not directly confirming** repository mapping.

This provides evidence that *the CQL statements and data round-trip work with an RF=1 keyspace and one node*. It does not simulate replica loss, coordinator failover, gossip, hinted handoff, read repair, or failures between LWT phases across multiple replicas.

### 3.3. Single-Node LWT Tests Remain Useful

Initialize `status='PENDING', version=1` and run two conditional mutations on the same key:

```sql
UPDATE evidence_one.orders_by_id
SET status = 'CONFIRMED', version = 2
WHERE tenant_id = ? AND order_id = ?
IF status = 'PENDING' AND version = 1;

-- Rerun the exact mutation above: the condition version = 1 is no longer true.
```

Expect `[applied]=true` first, then `[applied]=false`. This test checks basic CAS rules; it does **not** test two commands arriving from two distinct coordinators or failures mid-consensus. If you need to prove domain error mapping works, test the service layer receiving `[applied]=false` or `OptimisticLockingFailureException` and returning `409 Conflict` (or another API contract), explicitly noting this tests error translation.

## 4. Building a Multi-Node Cluster for Consistency Testing

### 4.1. Preconditions to Prove Before Running Tests

A minimal environment to test quorum within **one datacenter** has three Cassandra nodes belonging to **the same cluster**, with a keyspace using `NetworkTopologyStrategy` and RF=3 in `dc1`:

```sql
CREATE KEYSPACE consistency_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE consistency_lab.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    version bigint,
    command_id uuid,
    PRIMARY KEY ((tenant_id, order_id))
);
```

`dc1` is an example name; inspect the real datacenter name and match it across both the schema and driver config. When deploying via Docker Compose, Testcontainers, or an independent test cluster, verify:

1. **Three distinct processes, three real nodes** (not three connections to the same container).
2. Nodes share the same cluster name, proper seed discovery, and consistent snitch/datacenter declarations.
3. `nodetool status` shows all three nodes **UN (Up/Normal)** before writing and after cluster stabilization; never treat container `running` status as the sole readiness check.
4. `system_schema.keyspaces` confirms the replication strategy and RF; re-verify after schema creation.
5. The driver has received cluster topology metadata and can reach multiple coordinators; set `local-datacenter` accurately.
6. Consistency, timeout, and retry configurations are recorded alongside test outcomes. Never rely on default CL when testing properties of a specific CL.

A three-node single-DC cluster is not enough to draw conclusions about **losing an entire datacenter** or comparing `SERIAL` vs. `LOCAL_SERIAL` across datacenters. Those goals require a topology with at least two DCs and matching replication and routing.

### 4.2. Configuring Consistency on the Exact Statement Under Test

Java Driver 4 example: requesting an LWT comparing `status` and `version` on a partition while specifying both regular CL and serial CL:

```java
SimpleStatement cas = SimpleStatement.builder(
        "UPDATE consistency_lab.orders_by_id " +
        "SET status = ?, version = ?, command_id = ? " +
        "WHERE tenant_id = ? AND order_id = ? " +
        "IF status = ? AND version = ?")
    .addPositionalValues(
        "CONFIRMED", 2L, commandId, tenantId, orderId,
        "PENDING", 1L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();

Row result = session.execute(cas).one();
assertNotNull(result);
boolean applied = result.getBoolean("[applied]");
```

In tests, `expectedVersion` should come from the version actually read, not hardcoded as `1L`; the snippet above uses fixed values solely to illustrate syntax. All writers sharing an invariant must follow the same CAS/version protocol. If one service still runs unconditional `UPDATE`s, you cannot claim the invariant is protected merely because another service's LWT tests pass.

For normal reads/writes, call `setConsistencyLevel(...)` on the corresponding `SELECT`/`INSERT` statement. Inspect application code sending statements, request settings, driver outcomes, and logs/metrics; an application may use execution profiles or repository settings that differ from a manual CQL snippet.

## 5. Consistency Experiment Matrix for RF=3, Single DC

Each scenario must record **input data, injected fault, actual CL, expected outcome, and conclusion limits**. Assume the three replicas A/B/C for the tested partition all reside in `dc1`:

| Scenario | Setup and Operation | Expected Outcome | Valid Conclusion |
| --- | --- | --- | --- |
| **A. Healthy cluster** | A/B/C all UN; write then read with `LOCAL_QUORUM` | Read/write succeed | Configured CL works when cluster is healthy |
| **B. One replica down** | Stop C, wait for state detection; read/write via A/B with `LOCAL_QUORUM` | Can still succeed with 2/3 replicas alive | Quorum maintains availability under simulated single-replica loss |
| **C. `ALL` loses one replica** | C down; run operation at `ALL` | Cannot get three responses; raises unavailable or timeout | `ALL` trades off availability when a replica is missing |
| **D. Two replicas down** | Only A remains; try `LOCAL_QUORUM` and `ONE` via reachable coordinator | `LOCAL_QUORUM` lacks quorum; `ONE` can respond | Difference in required replica counts |
| **E. Two contending writers** | Two clients via different coordinators send CAS `IF version=1` on same partition | When both get deterministic replies, exactly one returns `[applied]=true` | CAS protects the invariant in the executed contention scenario |
| **F. LWT timeout** | Delay/drop connection while sending CAS | May be unable to determine if command applied | Reconciliation required; do not infer rollback from timeout |
| **G. Node recovery** | Restart C, observe state/repair and inspect data | Outcome depends on write path and sync mechanism; verify convergence | Cluster converges under observed conditions and window |

Never write a rigid assertion like "`ONE` must read stale data" without controlling which replica serves the read. Reading at `ONE` **can** hit stale data, yet if the chosen replica already received the update, the read returns fresh data. To test stale reads deterministically, control network paths/replicas receiving writes vs. serving reads, or gather concrete evidence of which replica responded.

Similarly, when an `ALL` operation times out or reports unavailable, **never treat that as proof no replica received the write**. Some replicas may already have applied the mutation before the client received an error.

### 5.1. Making Node-Failure Experiments Repeatable

For a Docker environment with explicit node names, an illustrative procedure:

```text
1. Verify A, B, C are Up/Normal and keyspace has RF=3.
2. Write initial data with LOCAL_QUORUM and check version.
3. Disconnect C (e.g., stop container cassandra-c in the lab environment).
4. Wait for the driver/topology to recognize C is unavailable.
5. Send SELECT/UPDATE with LOCAL_QUORUM; record outcomes and latency.
6. Send SELECT/UPDATE with ALL; record error types, never assume rollback.
7. Restart C, wait for cluster recovery; verify node state and data.
8. Clean up test data in a controlled manner; do not reuse results from prior runs.
```

Stopping/starting a node is not the same as an asymmetric **network partition** that isolates one direction or delays messages between coordinator and replicas. To test those faults, use fault-injection tooling capable of dropping/delaying traffic per network path and document the setup. Run infrastructure fault tests in a dedicated test cluster, never disrupting shared clusters.

### 5.2. Avoiding Flaky Wait Conditions

`Thread.sleep(5000)` does not guarantee Cassandra has propagated metadata or replicas are ready. Use bounded polling with explicit conditions:

- Before testing: wait for the expected UN node count, schema agreement, and a passing CQL probe.
- After injecting faults: wait until the driver marks the node unavailable or confirm requests to it fail as planned.
- After recovery: wait until the node returns to UN and reads at the required CL succeed; use repair/reconciliation and observe under exact configuration when needed.
- Record both **time to reach condition** and any timeout failures; never paper over failures with unbounded retries.

The goal is reproducing the exact same failure mode and measuring behavior, not making tests "occasionally green" by inflating sleep durations.

## 6. Testing LWT and `@Version` Across Multiple Coordinators

### 6.1. Creating Controlled Contention

Given a booking at `PENDING, version=7`, two clients A/B read the state and prepare mutually exclusive intents:

```text
             same snapshot: status=PENDING, version=7
                /                              \
    Client A / coordinator A        Client B / coordinator B
       Confirm (IF 7)                  Cancel (IF 7)
                \                              /
              One mutation applied successfully
              Other mutation failed the condition
```

Execution steps:

1. Create a unique record per test with `status='PENDING'`, `version=7`.
2. Have both clients **finish reading the same snapshot** before opening a synchronization gate (e.g., `CountDownLatch`), avoiding `sleep` to fake concurrency.
3. Control/constrain routing if requiring **two distinct coordinators**; verify via tracing/driver logs/topology. Simply opening two `CqlSession` instances does not prove different coordinators were picked.
4. Send two `UPDATE ... IF status='PENDING' AND version=7` statements setting `CONFIRMED` or `CANCELLED` and incrementing version to 8.
5. When both return deterministic replies, assert **exactly one `[applied]=true`** and one `[applied]=false`; read final state and confirm only one valid transition took place.
6. If a timeout occurs, transition to the **unknown outcome** branch; never classify a timeout as `[applied]=false`.

With Spring Data Cassandra's `@Version`, the same idea applies except each client holds an entity instance with the stale version, calls `repository.save()`, and asserts one succeeds while the other throws an optimistic-lock conflict. To prove multi-node behavior, run against a real cluster and verify routing for both calls; single-node repository tests check only local optimistic-locking mechanics.

### 6.2. Timeouts, Retries, and Idempotency

When an LWT times out after submission, three states are possible: not yet processed, currently in progress, or applied with a lost response. Never retry by dropping `IF` or bumping the version blindly until it "succeeds"; that breaks business state invariants.

Design tests with a stable `command_id` whenever business workflows may resend requests, read back the authoritative source by key, and check **which command** actually won. A single latest `command_id` column is not a permanent idempotency ledger if later commands overwrite it; systems needing long-term reconciliation must persist command history with defined retention.

In tests, assert three things:

- Never allow two distinct commands to both appear as winners of mutually exclusive state transitions.
- Retrying the same command creates no new business side effects when the contract defines idempotency.
- When outcomes remain undetermined, the API returns a pending/indeterminate state or triggers reconciliation; never report "definitively failed" solely due to a driver timeout.

LWT guarantees conditional updates only within its supported Cassandra scope. It does not make sending emails, charging payments, publishing messages, or updating multiple tables an atomic transaction. When tests involve side effects, add outbox, deduplication, or reconciliation mechanisms and test them separately.

## 7. Consistent Reads, Stale Data, Paging, and Query-Driven Tables

### 7.1. Never Use a Single `SELECT` to Conclude Convergence

Suppose a write at `ONE` reaches replica A while B/C lag due to network faults. One read at `ONE` might hit A and return fresh data; another might hit B and return stale data. **One successful read does not prove all replicas have converged.**

For meaningful experiments, record: tested key/partition, CL of each read/write, coordinator, replica states, data timestamps (when relevant), errors/timeouts, and convergence window. Observe enough iterations or use controlled read-path fault injection; never turn lucky timing into a design guarantee.

Convergence depends on sync mechanisms, hinted handoff, read repair/anti-entropy repair, and node outage duration. A test checking "converges within 10 seconds" is meaningful only under that exact workload and configuration; never turn a fixed second count into a universal Cassandra SLA without operational grounding.

### 7.2. Query-Driven Tables Have No Shared Transaction

An application might maintain `orders_by_id` (source of truth) and `orders_by_customer` (list projection). Updating two tables—even with `LOCAL_QUORUM`—does not automatically form an **atomic distributed transaction** across partitions or tables. When the source table write succeeds while the list-table update fails, the list UI can display lagged state.

Separate two test groups:

| Goal | Evidence Needed |
| --- | --- |
| Key lookup path in source table | Read/write with full partition key, recorded CL |
| List-table synchronization | Inject failure between the two mutations; verify retry/reconciliation and acceptable lag bounds |
| Critical actions relying on latest state | Service verifies authoritative source state before executing side effects |
| Paging a list | Static data when asserting row counts; separate tests when data mutates mid-pagination |

### 7.3. Paging Is Not a Distributed Snapshot

Driver paging state and Spring Data pagination fetch results incrementally, **not as an immutable snapshot** across multiple reads. When mutations occur between page 1 and page 2, results can differ from static-data test expectations. Test at least two patterns:

1. **Static data:** enough rows in appropriate partitions, verifying clustering-key order, page sizes, and no duplicate/missing rows per contract.
2. **Data mutating between pages:** insert/delete/update rows mid-traversal; verify which changes the UI/API tolerates, how continuation tokens behave, or whether a dedicated snapshot model is required.

Never evaluate multi-replica consistency merely by iterating all pages once on single-node Testcontainers. Query-driven tables, large partitions, tombstones, and concurrent load also need independent performance testing aligned with real cluster settings.

## 8. Building Test Suites Around Evidence Goals

A practical structure runs fast single-node checks on every change and runs cluster/fault tests in dedicated pipelines or environments with sufficient time and resources:

| Test Group | Suggested Cadence | Key PASS Criteria |
| --- | --- | --- |
| Domain / error-mapping unit tests | Every commit | Business rules, error codes, retry/idempotency per contract |
| Cassandra one-node integration | Every PR if infra permits | Basic CQL/schema/mapping/repository/query/paging/TTL/LWT |
| Multi-node RF=3 consistency | PRs changing write paths/CL, or nightly | Defined quorum, coordinator, version-contention, and replica-loss scenarios |
| Fault injection with network delay/partition | Scheduled, before major operational changes | Unknown outcomes, recovery, reconciliation, service behavior under controlled faults |
| Multi-DC tests | When app spans multiple DCs | Routing, per-DC RF, CL/serial CL, and cross-DC failover strategies |

Test names should state the **evidence actually executed**. Names like `saveAndReadWithRfOne`, `localQuorumWithOneReplicaDown`, `concurrentCasAcrossTwoCoordinators`, and `unknownOutcomeAfterCoordinatorTimeout` communicate scope far better than `cassandraConsistencyIsCorrect`.

Do not rely on random network faults appearing by chance in CI. Use deterministic data and controlled faults, unique IDs per case, post-test cleanup, fixed deadlines, and structured logs. Avoid calling `TRUNCATE` on shared tables when suites run in parallel; prefer isolated keyspaces/test IDs to prevent cross-talk.

## 9. Evidence Capture Sheet After Each Run

A consistency test report needs enough detail for others to **reproduce and critique conclusions**:

| Field | Example Values to Record |
| --- | --- |
| Build / versions | Git revision, Spring Boot/Spring Data Cassandra, Cassandra, Java Driver |
| Topology | 3 nodes, same cluster, `dc1`; UN node counts before/after test |
| Replication | `NetworkTopologyStrategy`, `dc1: 3` |
| Partition and data | Test-specific tenant/order ID; initial version, final state |
| Request | CQL or repository method, regular CL, serial CL, coordinator if identified |
| Fault | Which step stopped Node C, injected latency/block, fault duration |
| Outcome | Success, `[applied]`, exceptions, timeouts, retry counts |
| Observations | p95/p99 latency if load-measured, driver node states, Cassandra logs, traces/metrics |
| Recovery | Node back to UN, post-recovery queries, repair/reconciliation if executed |
| Conclusion scope | Single DC RF=3, single fault type, single load level; multi-DC untested |

Example of a bounded conclusion statement:

> "In a three-node cluster in `dc1` with an RF=3 keyspace, `LOCAL_QUORUM` operations continued completing when one replica was stopped prior to sending requests; `ALL` operations failed to collect sufficient responses. The test did not simulate asymmetric network partitions or simultaneous two-replica loss."

This is a useful, reproducible conclusion aligned with architecture. Never claim a broader latency SLA or fault-tolerance guarantee without measuring it.

## 10. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| "Single-node Testcontainers passed, so consistency is right" | One node has no independent replicas to test quorum or node loss | Label as one-node integration; add an RF=3 cluster |
| "Spinning up three Cassandra containers makes a three-node cluster" | Containers may form three separate clusters | Check cluster membership, datacenter, UN status, and replication |
| "CL `QUORUM` at RF=1 proves multi-replica strong consistency" | Quorum of RF=1 requires only one replica | Test with production-like RF and topology |
| "Reading at `ONE` must observe stale data after one write" | Result depends on which replica is queried and sync state | Inject faults/control routing and inspect replica logs |
| "`ALL` timed out, so the write never happened" | Some replicas may already have received the mutation | Reconcile commands and handle unknown outcomes |
| "Two `CqlSession`s guarantee two different coordinators" | The driver chooses coordinators via load balancing | Verify routing via tracing/metrics or lab configuration |
| "One CAS test on one node proves Paxos fault tolerance" | No node or network path failed | Add multi-replica contention and fault injection |
| "`@Version` protects manual CQL commands too" | Unconditional writes can bypass version checks | Standardize the protocol across all writers |
| "Paging is a fixed data snapshot" | Data can change between page fetches | Test static and mutating data states separately |
| "`Thread.sleep` long enough means the cluster is ready" | Startup and schema agreement times vary | Poll readiness with deadlines and verify schema |

## 11. Practice Exercise

**Context:** a service uses Spring Data Cassandra to store reservations by `(tenant_id, booking_id)`. Two endpoints `confirm` and `cancel` are allowed only when `status='PENDING'`. To guard against conflicts, the service uses LWT `IF status='PENDING' AND version=?`; the list table is updated after the authoritative command succeeds.

Design three evidence tiers:

1. **Single node:** prove composite key mapping, one `confirm` succeeding, and a `cancel` with an old version being rejected; the service maps it to `409` per domain rules.
2. **Three nodes, RF=3:** two clients read the same version and submit commands to two different coordinators; verify one CAS succeeds and one is not applied. Stop one replica and measure `LOCAL_QUORUM`/`ALL` per the matrix.
3. **Mid-flow failures:** induce an LWT timeout or list-table write failure; verify the API neither reports false success nor creates duplicate side effects, and provides reconciliation/source-query recovery to completion.

For each tier, write a conclusion sentence **referencing only properties actually observed**. If the third tier cannot control network faults reproducibly, state that limitation explicitly and schedule dedicated testing instead of treating one passing run as complete proof.

## 12. Checklist Before Accepting Test Results

- Test objectives specify whether mapping, business rules, consistency, LWT, availability, or recovery is under test.
- Node count, cluster membership, DC topology, RF, and UN status are actually verified.
- Regular CL and serial CL of each critical query are explicitly set, not merely inferred from defaults.
- Contention tests share the same starting snapshot/version, synchronize start timing, and verify coordinators when making multi-node claims.
- Success, conflict, unavailable/timeout, and unknown-outcome scenarios are covered; infrastructure errors are never misclassified as conflicts.
- All retries of sensitive mutations are bounded by idempotency and business state.
- Partition-key lookups, list tables, paging, and multi-table updates are tested under their respective contracts.
- Readiness and recovery rely on measurable conditions with deadlines; sufficient logs/metrics are retained for reproduction.
- Reports document cluster setup, fault scenarios, observed facts, and what has **not** yet been verified.

**Conclusion:** single-node testing of Spring Data Cassandra is an essential foundation for proving CQL, mapping, repositories, `CassandraTemplate`, and local error handling. To claim an application operates properly under replication, quorum, multiple coordinators, or distributed failures, execute those scenarios on a **multi-node cluster with controlled RF, CL, and faults**. A test's value lies in how tightly its claims match the measured evidence.
