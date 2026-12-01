# Reading a Product's Transaction Contract and Testing Within Its True Scope

In NoSQL systems, the question **“does this database have transactions?”** often produces overly simplistic answers. One system may allow single-document atomic updates, multi-item transactions within one logical partition, transactions across multiple shards in a cluster, or a transactional variant with distinct constraints. Another system may offer strong conditional writes while multi-statement batches lack the isolation guarantees an application expects.

If you merely read a marketing bullet saying “ACID transactions supported” and go build funds transfers, stock holds, order confirmations, or permission updates, the system can fail under concurrent writers, lagging replicas, commit timeouts, or multi-Region deployments.

The critical skill is **reading a transaction contract** as verifiable conditional statements and **testing the true guarantee boundaries** rather than running one happy-path transaction and declaring the system safe.

This lesson follows a clear workflow:

1. Identify **business invariants** and the fault model to protect against.
2. Read product documentation to clarify **atomic units, isolation, durability, partition/region scopes, and limits**.
3. Turn each promise into **assertions and test scenarios**.
4. Run **concurrency, timeouts, crashes, failovers, replica lag, and retries** in an environment whose topology matches real deployment.
5. Record evidence, exceptions, and **architectural decisions**: use transactions, atomic conditional writes, remodeled aggregates, sagas, or outboxes.

> **Lesson scope:** MongoDB, DynamoDB, Firestore, Cosmos DB, Cassandra/ScyllaDB, Redis, and transactional key–value stores are used as examples of what questions to ask. Features, quotas, error codes, sync modes, and numeric limits vary by version, SDK, edition, region, and topology. This lesson does not claim any fixed threshold holds across all releases; always check documentation and your active configuration.

## 1. What Is a “Transaction Contract”?

A transaction contract is more than an API signature like `beginTransaction()` or a checklist of ACID letters. It is the set of **conditional guarantees** an application may rely upon when executing reads and writes.

An insufficient statement:

> The system supports atomic transactions.

Missing questions:

- Does atomicity apply to **one item, multiple items in one partition, multiple shards, or the entire database**?
- Can participating items belong to **different collections, tables, or containers**?
- Can you **read and write against the same snapshot** inside a transaction?
- When two transactions run concurrently, to what degree does the engine prevent **lost updates, write skew, phantoms, and uniqueness violations**?
- Where is a **committed ACK** durably persisted: leader, replica, quorum, or memory?
- Are **multi-region writers** supported, or are commits meaningful only within one region?
- On a **timeout at commit**, could the transaction still have committed?
- Does the driver **automatically retry transaction callbacks**?
- What limits apply to **item counts, duration, bytes, partitions, indexes, operation types, and contention**?
- When product versions or settings change, does the contract change too?

A strong contract answers those questions with scoped statements backed by citations to internal and vendor documentation.

### 1.1. Turn Slogans into Conditional Statements

Unverifiable statement:

~~~text
The database supports strong transactions.
~~~

Verifiable statement:

~~~text
In deployment D, version V, and configuration C:
  - API TransactionWrite guarantees atomicity for item set S
    provided items satisfy the product's partition/topology rules.
  - When any write condition fails, none of transaction S commits.
  - After a successful commit acknowledgment with durability option W,
    the system retains results under fault model F.
  - Reads using mode R observe outcomes under consistency K.
  - The SDK may retry callbacks, so callbacks contain
    zero non-DB side effects.
~~~

Placeholders V, C, S, W, F, R, and K must be filled with verified facts. Where evidence is missing, mark **unverified**—never fill gaps from assumptions about another product.

### 1.2. Contracts Span Multiple Layers

~~~mermaid
flowchart TD
    B["Business invariants"] --> API["API / SDK contract"]
    API --> ENG["Storage engine transaction semantics"]
    ENG --> DIST["Partitioning / replication / consensus"]
    DIST --> CFG["Topology, version, durability config"]
    CFG --> FAULT["Fault model and testing"]
    FAULT --> EVID["Deployment evidence"]
~~~

An SDK call named `transaction()` is only the starting point. If callbacks auto-retry, if transactions are restricted to one partition, or if ACKs do not guarantee survival across required node losses, **the application contract** must account for those realities.

## 2. Start with Invariants, Not Database Features

An **invariant** is a condition that must hold across defined business boundaries.

Examples:

| Business Flow | Invariant | Involved Data Units |
|---|---|---|
| Reserve stock | Total allocated stock never exceeds authoritative inventory | Inventory and Reservations |
| Money transfer | Value is neither created nor destroyed in settled transfers | Accounts / ledger / transfer |
| Create username | One canonical username belongs to at most one account within scope | Username registry |
| Confirm Order | Never transition from `CANCELED` to `CONFIRMED` via stale events | Order state / version |
| Write Order + Outbox | Every committed `OrderConfirmed` has a durable event intent | Order and Outbox |
| Update multiple lines in one Order | `total` matches the snapshot of line items at commit | Order aggregate |

**Not every invariant requires a multi-record transaction.** A condition `available >= quantity` and deduction within **one authoritative item** can guard stock. Conversely, if total funds span independent accounts, per-account CAS alone may fail to protect the full transfer.

### 2.1. Specify Which States Are Observable

Never stop at “no corrupted data.” Specify:

~~~text
Before transaction:
    A.balance = 200
    B.balance = 100

Transfer 50:
    Valid committed state: A=150, B=150
    Valid rolled-back state: A=200, B=100

Invalid post-transaction states:
    A=150, B=100
    A=200, B=150
~~~

Also ask: **which states may a concurrent reader observe?** An atomic commit alone does not answer read consistency, snapshots, secondary indexes, or replica lag.

### 2.2. Distinguish Commit-Time Invariants from Eventual Progress

In a multi-service Saga, keeping an Order temporarily in `PAYMENT_PENDING` is acceptable as long as the workflow never displays `CONFIRMED` before payment clears. That is a **state-machine** invariant. If a team requires every intermediate state to be invisible, a Saga cannot satisfy that requirement; choose an appropriately scoped transaction or adjust the business model.

### 2.3. Define the Fault Model Before Testing

Each durability level maps to specific failures:

- Single request timeout.
- Process crash.
- Sudden host reboot.
- Disk failure or permanent node loss.
- Network partition between nodes.
- Slow replica and leader failover.
- Single availability-zone outage.
- Region outage.

A process-kill test **does not prove** data survives power loss or an entire Region failure.

## 3. Scope Map: Item → Partition → Cluster → Region → Service

A vendor may use the word “transaction” for a narrower scope than your application needs.

~~~mermaid
flowchart TD
    ONE["One item / document"] --> PART["Multiple items in one logical partition"]
    PART --> SHARD["Multiple partitions / shards in a cluster"]
    SHARD --> REG["Multiple regions"]
    REG --> SYS["Multiple databases or external services"]
~~~

Never assume **supporting an upper scope** automatically covers every scope below it.

### 3.1. Single Item / Document

An Order document containing bounded line items and totals can update atomically by version. No multi-document transaction is needed just to edit data inside one aggregate.

### 3.2. Logical Partition

Some partitioned document stores provide transactions strictly within **one logical partition key**. Two items sharing `tenantId` may not share a logical partition if the actual partition key also includes `orderId`. Conversely, stuffing all tenant data into one partition just to “get transactions” invites hotspots and size caps.

### 3.3. Multiple Partitions / Shards

Transactions must coordinate multiple data owners. Verify whether the engine supports it, with which commit protocol, what isolation level, and under what time/size bounds.

### 3.4. Multiple Regions

A transaction in Region A does not automatically block concurrent writes to the same logical entity in Region B. If multi-Region uses asynchronous reconciliation or last-write-wins, invariants can break even though each local request received an ACK.

### 3.5. Multiple Services

A database transaction does not automatically roll back sent emails, payment gateway charges, or object uploads. Without a genuine distributed commit protocol across those participants, use **idempotent workflows, sagas, outboxes, and reconciliation**.

## 4. Product Documentation Checklist: What to Look For

When reading official docs, record **URLs, versions, review dates, SDKs, settings, and exact evidentiary quotes** in your design doc—not marketing blurbs.

| Category | What to Search in Docs | Specific Questions |
|---|---|---|
| **API** | Transactions, batches, conditional writes | Which APIs truly provide atomic commit? |
| **Data scope** | Partition, collection, table, key restrictions | Do all feature records share the supported scope? |
| **Topology** | Standalone, replica set, sharded, serverless | Does production meet prerequisites? |
| **Atomicity** | Commit/rollback/error semantics | If one op fails, what happens to the group? |
| **Isolation** | Snapshot/serializable/conflict rules | Which anomalies can writers and readers observe? |
| **Visibility** | Read concern / read consistency | After commit, which readers see the new state? |
| **Durability** | Write concern, fsync, majority/quorum | Which node/host faults does ACK survive? |
| **Commit outcome** | Timeouts, unknown commit, commit retries | How does the client know whether it committed? |
| **SDK** | Callback retries, session/transaction objects | Can callbacks re-execute? |
| **Limits** | Counts, bytes, duration, query/index rules | Does the transaction fit with headroom? |
| **Replicas / regions** | Replication modes, conflict resolution | Is it cross-Region transactional or local only? |
| **Cost** | Capacity, billing, latency, contention | Do p99 and throughput meet SLOs? |
| **Observability** | Metrics, logs, error codes | How are contract violations detected? |

### 4.1. Keywords to Search

Relevant details do not always sit under a heading named “Transactions.” Useful search terms:

~~~text
atomicity
transaction isolation
snapshot isolation
serializable
conditional write / compare-and-set
transaction scope
logical partition key
write concern / durability
read concern / strong consistency
transaction conflict
commit retry / unknown commit result
transaction size and time limits
batch semantics
global table / multi-region conflict
SDK transaction callback retry
failover and recovery
~~~

### 4.2. Read the Qualifiers in Every Claim

Suppose a vendor states:

~~~text
Transaction X is atomic within a logical partition.
~~~

The crucial word is **within**. Map every item of your command to its actual partition key. If even one item crosses that boundary, X's atomicity claim does not apply to your workflow.

Another example:

~~~text
Committed reads are strongly consistent under option R.
~~~

Verify whether **option R is enabled across every read path, secondary index, and replica**. If a UI endpoint reads from a cache or search projection, the primary DB's guarantee does not apply there.

### 4.3. Read Caveats Before Code Samples

Statements more important than sample code:

- Cross-partition or cross-Region transactions are unsupported.
- Certain commands are disallowed inside transactions.
- Maximum duration/lifetime caps apply.
- Callbacks may retry after conflicts.
- Some queries/indexes have different consistency than the base source.
- Certain topologies, SDKs, or editions lack the feature.
- Commits can yield unknown outcomes on connection loss.

Never dismiss a caveat just because a sample “ran fine on my laptop.”

## 5. Filling Out a Contract Profile for a Workload

The profile should be a living engineering artifact updated alongside code and deployment configs.

~~~yaml
workload: checkout-order-with-stock
invariants:
  - "no oversell for one inventory authority"
  - "committed order has durable outbox intent"

deployment:
  product: "<product and service mode>"
  version: "<exact engine/API/SDK versions>"
  topology: "<standalone / replicated / sharded / regional>"
  regionMode: "<single writer / multi writer>"

transaction:
  api: "<named API>"
  scope: "<exact set of supported records>"
  isolation: "<documented level and caveats>"
  readConsistency: "<read path and mode>"
  durability: "<write concern / sync or quorum setting>"
  commitAcknowledgment: "<what ACK confirms>"
  maxItems: "<from product docs for this version>"
  maxBytes: "<from product docs for this version>"
  maxDuration: "<from product docs for this version>"
  unsupportedOperations: "<list>"
  callbackRetry: "<yes/no/conditions>"
  unknownCommitProcedure: "<documented recovery route>"

evidence:
  documentationLinks: ["<versioned product links>"]
  configSnapshot: "<saved deployment config reference>"
  testReport: "<run ID / environment / result>"
  owner: "<team>"
  reviewedAt: "<date>"
~~~

This is an **illustrative template** with placeholders; never copy placeholder strings into production as a verified contract.

### 5.1. Distinguish “Documented Promise,” “Observed in Tests,” and “Assumed”

| Profile Category | Meaning |
|---|---|
| Documented guarantee | Vendor's conditional promise |
| Configuration evidence | Deployment proof that the required mode is enabled |
| Observed behavior | What tests actually saw under a specific fault model |
| Assumption | What the team assumes without proof yet |
| Gap | What needs clarification or cannot be relied upon |

Running a test 1,000 times does not mathematically prove a distributed property. Tests provide **observational evidence and catch counterexamples**; contracts and system mechanics must still be studied together.

## 6. Turn ACID Into Testable Assertions

### 6.1. Atomicity

Assertion:

~~~text
For a transaction containing update A and update B,
across every valid commit/abort outcome of the API:
    either both A and B reflect post-transaction state,
    or neither reflects any change from the transaction.
~~~

**Test:** inject faults/aborts at supported points; once the outcome settles, read from the authoritative source and compare both values.

**Never conclude:** a two-item atomicity test proves every read replica or external email observes the state simultaneously.

### 6.2. Business-Invariant Consistency

Assertion:

~~~text
Available(stock) >= 0
Total successful reservations <= authoritative supply
One canonical username maps to at most one account
~~~

**Test:** run concurrently, inspect final state, and verify every successful command. If an individual mutation looks valid yet the business invariant breaks, the DB contract may still be intact while the bug lies in transaction scope or predicate enforcement.

### 6.3. Isolation

Assertions depend on the specific mode:

~~~text
Under isolation mode M:
    - are dirty reads allowed?
    - is a transaction's snapshot stable?
    - can write skew occur?
    - are phantom / predicate writes guarded?
~~~

**Test:** construct explicit execution histories, use barriers so two transactions read the same initial state, and let them commit concurrently.

### 6.4. Durability

Assertion:

~~~text
After a successful ACK under setting W,
all committed changes survive failure class F
per published guarantees.
~~~

**Test:** write with `commandId` and ACK logs; trigger controlled crashes/failovers in a test environment, recover, and reconcile. Distinguish process kills, host power loss, permanent node loss, and Region outages.

## 7. Isolation Cannot Be Reduced to the Word “Transaction”

Common anomalies:

| Anomaly | Example | Question to Verify |
|---|---|---|
| Dirty read | T2 sees T1's uncommitted write, then T1 rolls back | Can read APIs expose dirty writes? |
| Non-repeatable read | T1 reads the same item twice and gets different values | Does the transaction read a fixed snapshot or fresh commits? |
| Phantom | T1 queries a set; T2 inserts matching record; T1 re-queries and sees extra row | Are predicates/ranges protected? |
| Lost update | Two writers overwrite from the same old version | Does DB detect conflicts or use last-write-wins? |
| Write skew | Two transactions edit disjoint records based on a shared condition | Is isolation serializable, or is a shared guard used? |
| Read skew | Reader observes parts of A/B from mismatched versions | How do multi-record snapshot/read APIs behave? |

### 7.1. Testing Lost Updates

Suppose `Counter = 0`:

~~~text
T1: READ counter = 0
T2: READ counter = 0
T1: WRITE counter = 1
T2: WRITE counter = 1
~~~

If every increment must count, use atomic increments/CAS or transactions with conflict detection. Two `SET 1` calls succeeding does not contradict a contract promising only last-write-wins per item.

### 7.2. Testing Write Skew

Two doctors A and B are on call. Policy requires at least one on call:

~~~text
T1: READ A=true, B=true
T2: READ A=true, B=true
T1: UPDATE A=false
T2: UPDATE B=false
T1: COMMIT
T2: COMMIT
~~~

If both commit, the invariant breaks. This can occur under forms of snapshot isolation even though each transaction atomically commits its own record.

**Tests must target the isolation level the product actually promises**, rather than assuming every product promises serializability. If it does not prevent write skew, remodel data or introduce a shared contention point.

### 7.3. Testing Phantoms and Uniqueness

Two transactions both query:

~~~text
No usernameKey = "an123" exists.
~~~

Then each creates a separate account. Without a unique index, conditional create on a shared key, or serializable predicate protection, both can succeed.

Especially in NoSQL systems with asynchronously updated read models/indexes, querying an index and getting “not found” must never serve as proof the key does not exist.

### 7.4. Testing Read Skew

A transaction transfers 50 from A to B. A reader reads A before commit, then B after commit:

~~~text
Read A = 200
Commit transfer
Read B = 150
~~~

Summing the two reads yields 350, a state the source never held. If readers need a consistent snapshot of A and B, use a read API, read transaction, or consistency mode covering both. Never accuse the write transaction of corruption based on two unsnapshot reads.

## 8. Inspect Execution Histories, Not Just Single Responses

A concurrency test should log:

~~~text
operationId
clientId
startTimestamp
endTimestamp
transactionId / commandId
readSet (keys, versions)
writeSet (keys, intended values)
commitOutcome
errorCode
readConsistency
deploymentRegion / node
observedFinalState
~~~

For sensitive data, log only IDs, hashes, and policy-compliant metadata—never raw secrets.

### 8.1. Interpret Histories Against the Contract

Example:

~~~text
T1 starts
T1 reads A=10
T2 starts
T2 writes A=20; commits
T1 writes B=15; commits
~~~

Whether this history is a violation depends on whether T1 read A on a snapshot, any invariant coupling A and B, and the promised isolation level. **Never label an anomaly solely because two transactions overlapped in wall-clock time.**

### 8.2. Wall-Clock Time Does Not Replace DB-Confirmed Ordering

Two client machines have clock skew. For linearizability analysis, track invocation/response boundaries using a trusted test-harness clock or barriers/tracing. Server-issued sequence/commit indexes or versions, when exposed, are far more reliable than arbitrary client timestamps.

### 8.3. Never Prove Serializability with a Single Sum Query

Checking final `sum(balance)` misses duplicate transactions, bad rollbacks, or transient invalid states mid-run. Test invariants, read histories, and failures across many schedules.

## 9. Designing a Scope-Accurate Test Matrix

A matrix prevents blind spots:

| Dimension | Values to Test | Why |
|---|---|---|
| Record count | 1, 2, many records | Atomicity boundaries differ |
| Partitions | Same key, different keys | Exposes same-partition requirements |
| Collections / tables | Same and different | Checks transaction scope |
| Writers | 1, 2, 10, many | Contention and throughput |
| Read paths | Primary, replica, index, cache | Visibility and lag |
| Isolation | Configured modes | Different anomalies |
| Write concern | Supported settings | Durability / ACK |
| Failure phase | Before commit, during commit, after commit | Atomicity and unknown outcomes |
| Node faults | Process, host, replica, leader | Fault tolerance |
| Regions | Single-Region, multi-Region | Cross-Region consistency |
| Payloads | Small, near quota, over quota | Size limits |
| Transaction duration | Short, near timeout, over timeout | Locks, aborts, timeouts |
| Client retries | None, retry same ID, retry wrong ID | Idempotency |

You do not need the Cartesian product of millions of tests. Prioritize **cases by invariant and risk**, grouping limit checks meaningfully. Document explicitly which dimensions remain untested.

### 9.1. Structured Test Case

~~~yaml
testId: same-partition-two-records
requirement: "atomicity for supported transaction scope"
deployment: "<version/topology/configuration>"
preconditions:
  - "A and B share the required logical partition"
  - "A=10, B=20"
actions:
  - "BEGIN transaction"
  - "write A=11"
  - "inject failure before final commit"
  - "attempt write B=21"
expected:
  - "after confirmed abort: A=10, B=20"
  - "after confirmed commit: A=11, B=21"
  - "if outcome unknown: reconcile before asserting final category"
observations:
  - "transaction response and error category"
  - "authoritative read after recovery"
  - "fault injection marker"
~~~

This is a **test specification**. Where an API does not let application code inject faults mid-step, use test-environment proxies, fault hooks, or integration test runners rather than pretending a client `sleep()` injects a storage fault.

## 10. Include Negative Controls Outside Promised Scope

A common oversight: a contract promises “transactions within one partition,” yet the team tests only two same-partition items and assumes cross-partition works too.

Design **negative controls**:

~~~text
Test A:
    Items X, Y share the same logical partition.
    Use transactional batch.
    Expect atomicity per contract.

Test B:
    Items X, Y reside in different logical partitions.
    Attempt the same API.
    Expect API rejection / unsupported error per contract,
    NEVER assume an atomic commit.
~~~

When the API rejects Test B, that confirms expected behavior. Never “fix” the test to pass by splitting into two batches while still calling the operation a single transaction.

### 10.1. Negative Controls Differ from Breaking Production Limits

The goal is verifying a documented boundary. Never stress or break production to test limits; use test environments with appropriate quotas, permissions, and fault injection.

### 10.2. Never Equate “Unsupported” with “Tested and Safe”

If an API forbids cross-partition transactions, the conclusion is **this API cannot protect cross-partition invariants**. Even if two separate writes both “succeeded” in a test, they share no atomic contract.

## 11. Testing Commits, Aborts, and Unknown Outcomes

Classic failure:

~~~text
Client -> COMMIT
Database commits
Network drops ACK
Client sees timeout
~~~

The client cannot tell whether commit occurred. **Timeout is not rollback.**

### 11.1. Classifying Outcomes

| Outcome | What Can Be Asserted? | Action |
|---|---|---|
| Successful commit ACK | Commit succeeded per API/config contract | Return result and version/ID |
| Confirmed abort | Transaction did not commit | Safe to re-evaluate |
| Business precondition failure | Business predicate unmet | Do not retry unconditionally |
| Serialization conflict | Engine rejected competing schedule | Retry from fresh state if safe |
| Retryable infrastructure error | Transient failure classified by API | Bounded retry with backoff |
| Unknown commit result | Unsure whether committed or aborted | Query / idempotency / retry commit per product protocol |

### 11.2. Business `commandId`

A checkout:

~~~json
{
  "commandId": "checkout-7281",
  "orderId": "O-100",
  "sku": "SKU-A",
  "quantity": 2
}
~~~

If the transaction commits yet the HTTP response drops, retrying with the same `commandId` must return the original outcome. Some APIs offer client transaction tokens, yet **token lifetimes/scopes may be limited**; long-lived business idempotency requires dedicated design.

### 11.3. Avoid Duplicate Side Effects

Never call payment gateways, send emails, or emit non-idempotent webhooks inside transaction callbacks that can auto-retry. Re-running a callback can execute side effects multiple times even though the DB commits only once.

### 11.4. Testing Connection Cut Points

A test suite should cover:

1. Timeout **before the request reaches the server**.
2. Timeout after the server receives it but **before commit**.
3. Timeout after **commit occurred**, before ACK arrives.
4. Client retries with the same `commandId`.
5. Client submits a new `commandId` for the same intent (negative case).

Exact API behavior varies, yet the application must **never duplicate business effects** merely because a commit outcome was unknown.

## 12. Java Skeleton for Multi-Writer Contract Tests

To decouple domain invariants from specific SDKs, define an adapter. This is a **test harness skeleton**: implement the adapter for the target database rather than using it directly as a NoSQL engine.

~~~java
public interface InventoryTransactionAdapter {

    void reset(String sku, int available);

    // Return RESERVED if reservation committed,
    // INSUFFICIENT if predicate failed,
    // UNKNOWN when commit outcome cannot be determined.
    ReserveOutcome reserve(
        String sku,
        String reservationId,
        int quantity
    );

    int availableFromAuthoritativeRead(String sku);

    int totalCommittedReservations(String sku);
}

public enum ReserveOutcome {
    RESERVED,
    INSUFFICIENT,
    UNKNOWN
}
~~~

### 12.1. Contention Testing with a Barrier

JUnit 5 example using `ExecutorService` to launch two writers nearly simultaneously:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class InventoryContractTest {

    private final InventoryTransactionAdapter adapter =
        TestEnvironment.inventoryAdapter();

    @Test
    void concurrentReservationsMustNotOversell() throws Exception {
        String sku = "SKU-RACE-1";
        adapter.reset(sku, 5);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<ReserveOutcome> a = () -> {
            ready.countDown();
            start.await();
            return adapter.reserve(sku, "reserve-A", 4);
        };
        Callable<ReserveOutcome> b = () -> {
            ready.countDown();
            start.await();
            return adapter.reserve(sku, "reserve-B", 3);
        };

        try {
            Future<ReserveOutcome> fa = pool.submit(a);
            Future<ReserveOutcome> fb = pool.submit(b);

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            ReserveOutcome oa = fa.get(10, TimeUnit.SECONDS);
            ReserveOutcome ob = fb.get(10, TimeUnit.SECONDS);

            // UNKNOWN outcomes must be reconciled by reservationId,
            // never counted as definitive decisions from responses alone.
            assertNotEquals(ReserveOutcome.UNKNOWN, oa);
            assertNotEquals(ReserveOutcome.UNKNOWN, ob);

            assertEquals(1,
                (oa == ReserveOutcome.RESERVED ? 1 : 0)
                + (ob == ReserveOutcome.RESERVED ? 1 : 0));

            int reserved = adapter.totalCommittedReservations(sku);
            int remaining = adapter.availableFromAuthoritativeRead(sku);

            assertTrue(reserved <= 5);
            assertEquals(5, reserved + remaining);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

`TestEnvironment` is a **hypothetical fixture** supplied by your team with isolated test data and a real adapter. This test **proves nothing about the engine** until executed against a representative deployment where real contention actually occurs.

### 12.2. Barriers Do Not Guarantee Exact Simultaneous Commits

A latch synchronizes only when tasks start calling the adapter. Scheduling, networking, and engine internals still stagger execution. To raise defect detection:

- Run many iterations with fresh data.
- Place test hooks/barriers inside transactions after reads where the environment permits.
- Capture read/write histories.
- Vary contention levels.
- Verify invariants at the authoritative source after all outcomes reconcile.

### 12.3. Never Force `UNKNOWN` into Failure or Success

In fault injection, a timed-out response is a distinct outcome category. Look up `reservationId` or run recovery protocols before classifying as committed or aborted.

## 13. Testing Write Skew with Active Scheduling

Test design:

~~~text
Initially:
    A.onCall=true
    B.onCall=true

Transaction T1:
    read A, B
    wait at barrier
    update A=false
    commit

Transaction T2:
    read A, B
    wait at barrier
    update B=false
    commit
~~~

Evaluate outcomes **against the isolation contract**:

- If the product and mode promised **serializability** in that scope, both committing to produce `A=false, B=false` is a counterexample to investigate.
- If the product promised only snapshot isolation allowing write skew, observing both commit exposes a design defect: **placing an invariant beyond the isolation guarantee**.
- If both items sit outside a shared transaction scope, the test proves nothing about global transactions; change the data model or protocol.

### 13.1. Force Contention at the Right Moment

Placing the barrier **after both transactions read** and before they write maximizes write-skew exposure. Check whether SDK timeouts or automatic callback retries break naive barriers; align test hooks with retry semantics to avoid artificial deadlocks.

### 13.2. Serializable May Abort One Transaction

Never assert “both commands commit and the state stays valid.” A serializable engine may abort one transaction on conflict. Assert **no committed schedule violates the invariant**, not “conflicts never occur.”

## 14. Testing Atomicity When Failures Occur Mid-Transaction

Scenario:

~~~text
T1 BEGIN
T1 update A: 200 -> 150
T1 update B: 100 -> 150
T1 COMMIT
~~~

Fault injection points:

~~~text
F1: after BEGIN, before write A
F2: after write A, before write B
F3: after write B, before commit
F4: during commit
F5: after commit, before client receives ACK
~~~

Once the system settles:

| Outcome | A | B |
|---|---:|---:|
| Commit | 150 | 150 |
| Abort | 200 | 100 |
| Unknown at client | Undetermined | Must reconcile first |

Some APIs do not let application code inject `F2` cleanly at the wire level; use proxies, crash hooks, or integration test runners. Never assume pausing a client thread with `sleep()` injects a storage-engine fault mid-transaction.

### 14.1. Testing a Failing Statement Mid-Batch

If the second statement hits a constraint failure, determine whether the operation aborts all statements or only some. That distinction separates a **transactional batch** from a transport-only batch API.

### 14.2. Never Judge from a Lagging Read Replica

After commit, reading A from the leader and B from a lagging replica can show a “half-old, half-new” mix even when the source transaction was atomic. Always verify using read modes and sources matching the contract before reporting an atomicity bug.

## 15. Durability: Test Around the Exact ACK Point

A transaction can commit atomically yet still be lost under failures that the deployment never promised to survive.

### 15.1. Inspect Write Concerns and Durability Options

Document:

~~~text
When the server sends a successful commit response:
    is the mutation in RAM only?
    appended to a WAL?
    locally fsynced / journaled?
    acknowledged by how many replicas?
    durably persisted on replicas or merely received?
    committed by quorum/consensus per protocol?
~~~

Never treat `ACK=success` as proof data survives every conceivable crash forever.

### 15.2. Process-Kill Tests

Write a batch of transactions with `commandId`s. Record which ones **received ACKs**. Kill the process, restart, read from the authoritative source, and reconcile. This verifies behavior under **process crashes** only—it never replaces power-loss testing.

### 15.3. Leader-Failover Tests

On replicated clusters, commit transactions under production settings, then trigger controlled node/leader failures. After failover, verify committed transactions survive per the fault model. Never assume a local ACK survives permanent leader loss.

### 15.4. Region-Failover Tests

Run these only when the product and architecture have an **explicit cross-Region durability and RPO contract**. Under asynchronous cross-Region replication, data ACKed in Region A may not have reached Region B when A fails. State accepted data-loss bounds honestly instead of pretending it is a global synchronous transaction.

## 16. Read Consistency, Read-Your-Writes, and Projections

A committed write transaction does not mean every read API everywhere sees the result immediately.

### 16.1. Read from the Authoritative Source

In atomicity tests, read using a documented consistency/read-concern level strong enough to verify commits within the tested scope.

### 16.2. Read Replicas

Replicas can lag, so a client that just committed `Order CONFIRMED` may receive `PENDING` on a replica `GET`. That can be completely legal under that read mode. Decide whether the app needs **read-your-writes, monotonic reads, or strong reads**, and configure APIs/sessions/routing accordingly.

### 16.3. Global Secondary Indexes and Search Indexes

Indexes and projections often update via asynchronous pipelines. Never conclude a transaction failed because search missed a newly committed event immediately afterward. Instead, check index lag, outbox status, and eventual convergence against SLOs.

### 16.4. Test in Two Layers

~~~text
Layer 1: Source-of-truth transaction correctness
    -> atomicity, isolation, durability

Layer 2: Derived read-model consistency
    -> ordering, idempotency, lag, cache invalidation
~~~

Lumping both into a single “write then read UI endpoint” test makes pinpointing failures far harder.

## 17. Reading Contracts by Product Family

This table does not declare fixed numeric limits. Its purpose is highlighting **claims to verify and tests to write**.

| Product / Family | Capabilities to Check | Key Scope Tests |
|---|---|---|
| **MongoDB** | Sessions, multi-document transactions, read/write concern, topology | Two collections, multiple shards, commit timeouts, driver callback retries |
| **DynamoDB** | Transaction APIs, conditional writes, action/size limits, regions | Multi-item atomicity, contention, client tokens, Global Table boundaries |
| **Firestore** | Transaction callbacks, read-before-write, retries, security rules | Two-document conflicts, callback retries, latency/size limits |
| **Cosmos DB for NoSQL** | Transactional batches / stored procedures, logical partitions, ETags | Same-partition vs. cross-partition negative controls |
| **Couchbase** | SDK transactions, staging/cleanup, durability, topology | Aborts/retries, post-crash cleanup, multi-document updates |
| **Cassandra / ScyllaDB** | `IF`/LWT, batch semantics, partition scope | LWT contention, logged batch vs. serializable transaction |
| **Redis** | `WATCH/MULTI/EXEC`, Lua, key slots, persistence | Watch conflicts, runtime error semantics, failover/durability |
| **Transactional KV (e.g., FoundationDB)** | Read/write conflict ranges, transaction limits, retries | Serializable conflicts, ranges/predicates, size/time caps |

### 17.1. MongoDB

When docs mention multi-document transactions, verify whether your deployment topology supports them, whether participating collections/shards are eligible, your `readConcern`/`writeConcern` settings, and how your driver handles **`TransientTransactionError` / `UnknownTransactionCommitResult`**.

Tests to include:

- Update two documents in the same collection.
- Update documents across two collections and multiple shards if topology supports it.
- Concurrent updates to the same Inventory item.
- Fault after the first write before commit.
- Timeout at commit reconciled via business `commandId`.
- Callback with side effects: negative test demonstrating gateways/emails must never live there.

Never assume localhost standalone behaves identically to a replica set or sharded cluster.

### 17.2. DynamoDB

Distinguish **`UpdateItem` with `ConditionExpression`** from **`TransactWriteItems`**. A conditional single-item update does not protect `Order` and `Outbox` in other items. Transaction APIs impose action/byte limits and service scopes; multi-Region replication modes have semantics distinct from local transaction commits.

Tests:

- Update Inventory with sufficient-stock condition.
- Put Order and Outbox in one supported transaction.
- Fail one condition: verify no partial commit.
- Retry with the same request token/payload per documented rules.
- Retry after unknown outcome past token window: resolve via business `commandId`.
- Concurrent writers in two Regions: document Global Table limits explicitly.

### 17.3. Firestore

Review documentation on **re-executable transaction callbacks**, multi-document scope, read-before-write rules, security rules, and duration/size limits. Keep network side effects out of retryable callbacks.

Tests:

- Two transactions reading the same document and updating.
- Callback retries on conflict without emitting duplicate domain events.
- Reading multiple documents inside a transaction per supported API.
- Transactions near timeouts or size limits.
- Differences between transactions and batched writes.

### 17.4. Cosmos DB for NoSQL

Verify **logical partition keys** carefully for transactional batches and stored procedures. Never assume two items sharing `tenantId` share a logical partition if the actual partition key includes additional paths.

Tests:

- Two items in the same logical partition: one failure prevents the whole batch from committing.
- Two items in different logical partitions: confirm the API enforces constraints and rejects cleanly.
- `ETag`/`If-Match` when two clients edit the same item.
- Multi-Region modes: check replication contracts and writable Regions.

### 17.5. Couchbase

SDK transactions use dedicated staging, commit/cleanup, and durability mechanics. Docs may specify bucket/cluster configs and attempt-retry rules.

Tests:

- Abort after partial mutations are staged.
- Conflict between two transactions on a shared document.
- Crash during commit/cleanup and inspect recovered state.
- Driver callback re-runs without triggering external side effects.

### 17.6. Cassandra / ScyllaDB

Distinguish **logged batches**, **unlogged batches**, **`IF`/LWT**, and multi-record transactions. Logged batches do not provide serializable isolation across arbitrary partitions.

Tests:

- LWT contention on a supported key or partition.
- Batch with multiple mutations and API-level error injection.
- What state can concurrent readers observe per contract?
- Conditional batch crossing partition scope: negative control.
- Latency and throughput when LWT hits a hot partition.

### 17.7. Redis

`MULTI/EXEC` runs queued commands under Redis semantics, without SQL-style rollback of prior commands when one hits a runtime error. `WATCH` implements OCC; Lua/Functions execute atomically within supported bounds yet require explicit control of side effects and durability.

Tests:

- Two clients `WATCH` the same key; one modifies before `EXEC`.
- A command inside `MULTI` raises a runtime error: observe whether other commands still apply per contract.
- Keys spanning multiple Redis Cluster slots: verify supported vs. unsupported behavior.
- Failover after ACK under configured AOF/replication settings.
- Retrying a decrement command with an idempotency key.

### 17.8. Transactional Key–Value Stores

For multi-key/range transactional stores like FoundationDB, study **conflict ranges**, transaction time limits, size caps, retry semantics, and commit outcomes. Test write skew, read/write conflicts, and range predicates—never use “NoSQL” to assume transactions cover only single items.

## 18. Limit Testing Means Checking Behavior at Boundaries, Not Just Max Numbers

When documentation states limits, test **behavior as you approach and cross them**:

### 18.1. Too Many Items in a Transaction

Expected: the API rejects cleanly with a documented outcome. Never split into two separate transactions and claim “everything committed” when one succeeds and the other fails.

### 18.2. Oversized Total Payload

An Order with many line items, metadata, and index updates can breach transaction limits even when each individual item is valid. Test near and past thresholds in test environments.

### 18.3. Overly Long Transactions

A callback waiting 30 seconds on an external API or user input causes transaction timeouts, contention, and pinned snapshots. Separate application wait time from **server-measured transaction lifetime**.

### 18.4. Transactions on Hot Partitions

Thousands of requests hitting the same SKU: ramp load gradually and measure conflict rates, retry overhead, and p99. Even if correctness holds, the system may miss throughput SLOs.

### 18.5. Running Different Editions or Versions

Local emulators or dev clusters often omit production topologies and quotas. Record exact version, tier, feature flags, and deployment mode on every test report.

## 19. Never Run Uncontrolled Destructive Tests in Production

Fault injection includes killing nodes, dropping packets, throttling disks, and injecting commit errors. These must:

- Run in **test environments** or explicitly authorized chaos environments.
- Use synthetic data and isolated namespaces.
- Enforce resource caps and clean rollback/rebuild paths.
- Include automated kill switches if blast radius exceeds thresholds.
- Emit telemetry pinpointing exact fault triggers.

Never use live customer production databases to test “region loss” or “disk full” without specially approved operational procedures and safeguards.

### 19.1. Process Crashes Differ from Power Loss

Killing a process can leave the OS page cache intact. Power loss tests a deeper storage layer. Never claim you verified durable `fsync` solely from process kills.

### 19.2. Chaos Tests Do Not Exhaustively Prove Every Schedule

Surviving 100 failovers does not prove every possible distributed schedule is bug-free. Pair testing with protocol study, model checking or linearizability analysis where appropriate, and continuous invariant reconciliation.

## 20. Correctness When Transaction Callbacks Auto-Retry

Some SDKs offer:

~~~text
runTransaction(callback)
~~~

On a write conflict, the SDK can re-execute the callback per policy:

~~~text
callback:
    read Inventory
    update Inventory
    callPaymentGateway()  // DANGEROUS
~~~

The gateway can be invoked twice even though only one transaction attempt eventually commits.

### 20.1. What Belongs Inside the Callback

- Reading DB state inside the transaction.
- Evaluating business predicates.
- Pure deterministic computation.
- Writing items within the transaction scope.
- Writing outbox/intent records sharing the atomic boundary.

### 20.2. What Must Stay Outside

- Sending emails.
- Calling payment gateways lacking idempotency.
- Firing webhooks.
- Uploading large files.
- Writing to a second external database.
- Calling high-latency services.

Route these via durable workflows with idempotency keys, state tracking, and reconciliation.

### 20.3. Watch Out for Mutable External State in Callbacks

If a callback increments an in-memory counter or appends to an external list on each attempt, retries skew those values. Never use in-memory side effects as proof “the transaction committed.” Confirm commit outcomes from the API/database.

## 21. Testing Business-Layer Idempotency

**Transaction atomicity** and **idempotency** solve two distinct problems:

~~~text
Atomicity:
    All changes in one transaction commit, or none commit.

Idempotency:
    Resending the same intent multiple times never creates
    additional business effects.
~~~

Example:

~~~text
checkout(commandId = C-100) -> Order O-100, Payment P-100
retry checkout(commandId = C-100) -> same logical outcome
~~~

### 21.1. Duplicate Concurrent Requests

Send two concurrent requests with **the exact same `commandId`**. Expect one authoritative business outcome and consistent responses or reconcilable status for both callers.

### 21.2. Two Distinct `commandId`s

Two distinct IDs touching the same resource must still obey invariants (stock, uniqueness, etc.). Never use idempotency as a substitute for conflict detection.

### 21.3. Post-Crash Retries

Force the system into a state where the source committed without returning an ACK. Restart the client and resend the same ID. Verify no duplicate Order is created, no second charge occurs, and no fresh outbox event violates policy.

## 22. Testing Transactional Outboxes

An Order source might write:

~~~text
Transaction:
    Order.status = CONFIRMED
    Outbox(eventId = E-100, type = OrderConfirmed)
Commit
~~~

If the transaction contract covers **both Order and Outbox**, the invariant is: whenever `Order CONFIRMED` commits per workflow, its event intent is durably persisted.

### 22.1. Commit / Abort Tests

- Force Outbox insert to fail: Order must not become `CONFIRMED` if both share a real transaction.
- Force Order update to fail version check: Outbox must not record a confirmed event.
- Kill publisher after publishing yet before marking delivered: consumers must not duplicate the effect.

### 22.2. Cross-Partition Case

If Order and Outbox sit in two partitions while the DB supports only single-partition atomicity, **redesign the data layout** or pick another mechanism—never call it a “transactional outbox” merely because two writes happen in one request handler.

### 22.3. Event Ordering

Order event version 9 arrives at a consumer before version 8. Projections must never overwrite newer state with older events. Source transactions protect source consistency, while downstream ordering and deduplication require separate design and testing.

## 23. When to Use a Saga or Consolidate Invariants into One Record

If the product contract does not cover your required scope, there are three major paths:

1. **Change the data model:** consolidate the invariant into a bounded aggregate/item.
2. **Choose another transaction mechanism:** use a product/topology supporting the needed cross-record transactions.
3. **Change the business workflow:** use Sagas, reservations, outboxes, and compensation with explicit intermediate states.

### 23.1. Consolidating into One Aggregate

An Order with a small number of line items and an item-derived total fits atomically inside one document without cross-document transactions for internal invariants. Never embed unbounded history or all orders of a customer into one hot document.

### 23.2. Using a Saga

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RESERVING: Reserve Inventory
    RESERVING --> RESERVED: Succeeded
    RESERVING --> CANCELING: Failed
    RESERVED --> PAYING: Payment request
    PAYING --> CONFIRMED: Payment confirmed
    PAYING --> CANCELING: Payment failed
    CANCELING --> CANCELED: Compensation completed
    CONFIRMED --> [*]
    CANCELED --> [*]
~~~

A Saga does not physically roll back all effects: sent emails cannot be unsent, payments need stateful refunds/cancellations, and compensations can fail. Each local step must still guard its invariant via conditional writes or local transactions.

### 23.3. Never Use Eventual Consistency as an Excuse to Drop Invariants

Allowing read models to lag is one thing; allowing Inventory to sell beyond real stock is another. Even in eventual workflows, hard immediate invariants at **owning aggregates** must still be enforced.

## 24. What May a Test Report Legitimately Conclude?

A rigorous report separates:

### Permitted Conclusion

> On deployment D, version V, configuration C, for items sharing a logical partition, across N runs under fault model F, tests observed zero partial commits; observations match the documented atomicity contract.

### Forbidden Conclusion

> This database is always ACID in all cases, all regions, all services, and can never lose data.

### 24.1. When Tests Catch a Counterexample

If an invariant breaks:

1. Check whether the test used the exact API and configuration promising the guarantee.
2. Check whether records actually sat inside the supported transaction scope.
3. Check the read consistency used during verification.
4. Check whether another writer bypassed the contract.
5. Check whether driver retries and unknown outcomes were handled cleanly.
6. Only then attribute the defect to the application, test harness, or DB.

Never blame the product prematurely when the application used an API outside its documented scope.

### 24.2. When Tests Pass

Passing tests are valuable evidence, never absolute proof. Record N, environment, config, seeds, schedules, and limitations. Re-verify relevant assertions after every change to topology, version, SDK, or partitioning strategy.

## 25. Critical Tests Mapped to Real-World Failure Modes

| Test | Invariant / Property | Catches |
|---|---|---|
| Two writers with same `expectedVersion` | OCC | Lost updates / stale writes |
| Two reservations exceeding stock | Business predicate | Overselling |
| Pair A/B with mid-write fault injection | Atomicity | Partial commits |
| Two doctors both going off call | Isolation | Write skew |
| Query username then insert | Predicate uniqueness | Phantoms / duplicates |
| Reading pair A/B across snapshot | Read isolation | Read skew |
| Commit ACK dropped | Idempotency | Duplicate commands |
| Client callback retry | SDK behavior | Duplicate side effects |
| Cross-partition negative test | Transaction scope | Scope misunderstandings |
| Replica lag post-commit | Visibility | Stale reads |
| Kill leader post-ACK | Durability / failover | Lost committed writes under fault model |
| Multi-Region simultaneous writes | Region scope | Lost updates / conflict resolution |
| Batch near limits | Capacity / size | Oversize / timeouts |
| Hot-key contention | Performance | Retry storms |
| Outbox publisher crash | Event delivery | Lost / duplicate events |

## 26. Production Observability for Transactions

| Metric | Meaning |
|---|---|
| Transaction success/abort | Commit vs. abort rates |
| Serialization / condition conflicts | Contention and invariant protection |
| p95/p99 transaction duration | Long transactions or contention |
| Items/bytes per transaction | Proximity to API caps |
| Retried callbacks / attempts | Whether SDK re-runs logic |
| Unknown commit outcomes | Transactions needing reconciliation |
| Duplicate command suppression | Idempotency effectiveness |
| Hot partitions / keys | Bottleneck sources |
| Lock / snapshot / intent pressure | Resources pinned by transactions |
| Replica / index lag | Divergence between source and read paths |
| Outbox publish lag | Downstream update delay |
| Stuck Sagas / compensations | Stalled workflows |
| Invariant mismatches | Oversells, negative balances, duplicate usernames |

### 26.1. Classify Errors Instead of Counting Generic “Transaction Failed”

`INSUFFICIENT_STOCK` is a normal business rejection; `VERSION_CONFLICT` signals a needed refresh; `TRANSACTION_TOO_LARGE` is a design flaw; `THROTTLED` calls for backoff/capacity; `UNKNOWN_COMMIT` requires reconciliation. Collapsing them into one error code and retrying everything destabilizes the system.

### 26.2. Probe Beyond the Happy Path

A service with 99% transaction success where the failing 1% sits entirely on a flash-sale SKU still fails the business. Slice metrics by **key, tenant, region, payload size, isolation mode, and error class**, never relying solely on global averages.

## 27. Anti-Patterns When Reading and Testing Contracts

### “It says ACID, so that's enough”

No. ACID requires explicit scope, isolation, and durability settings.

### “Single-partition transactions work, so cross-partition will work too”

No. Run negative controls and stay strictly inside documented bounds.

### “Two writes in one request equals a transaction”

Batches do not automatically provide transactional atomicity or isolation.

### “Process-kill passed, so power loss is safe”

No. Different fault models.

### “Commit timeout means rollback”

No. Commit may have succeeded before the ACK dropped.

### “SDK callbacks run once”

Many APIs retry callbacks. Isolate external side effects outside the DB callback.

### “Snapshot isolation always blocks write skew”

No. Read the isolation contract and test that anomaly directly.

### “Reading a replica misses an item, so the transaction half-committed”

Not necessarily. Read lag/consistency explains mixed visibility.

### “Testing with a single writer is enough”

Insufficient. Transaction bugs surface under contention.

### “Passing once locally certifies production”

No. Topologies, versions, regions, and fault models differ.

### “No cross-service transaction? Just run sequential commits”

No. You need idempotency, compensation, durable workflows, and reconciliation.

### “Transactions handle duplicate requests automatically”

No. Idempotency is a separate contract for repeated submissions of the same intent.

### “The outbox is transactional even across two partitions outside transaction scope”

No. Two separate writes leave a crash gap.

### “Running more iterations proves every history correct”

Tests raise confidence and catch counterexamples, never replacing protocol and contract comprehension.

## 28. Review Process for a New Product's Transaction Contract

### Step 1: Write Invariants in Business Language

For example: `available >= 0`; unique `orderId`; committed events carry durable emission intent. Map each invariant to its owner and commit point.

### Step 2: Map the Physical Data Layout

List items/documents, partition keys, collections/tables, shards, regions, and services touched by every command—not just domain diagrams.

### Step 3: Identify the Exact API

Conditional update, transaction callback, transactional batch, stored procedure, LWT, or workflow. Explicitly list what the API does not support.

### Step 4: Check Docs for the Exact Deployed Version

Verify atomicity, isolation, durability, limits, retries, and topology. Snapshot actual production settings (excluding secrets).

### Step 5: Convert Contracts into Assertions

For example: “two same-partition items commit all-or-none”; “status never changes on a stale `expectedVersion`”; “quorum ACK under mode W survives node loss under fault model F.”

### Step 6: Design Positive and Negative Controls

Test inside promised boundaries, and explicitly test where the API rejects out-of-scope calls. Never let a negative case appear to pass because the app split it into two operations.

### Step 7: Run Concurrency Tests

Use barriers, multiple workers, history logging, final-state checks, and anomaly tests like lost updates and write skew.

### Step 8: Run Fault Injection

Test crashes and network timeouts before, during, and after commit—strictly inside authorized environments.

### Step 9: Verify Retries and Idempotency

Does the SDK retry callbacks? Does the business `commandId` survive retries? How are unknown outcomes reconciled?

### Step 10: Measure Performance and Limits

Test size/time bounds, hot keys, p99, throughput, conflicts, read consistency, and failovers.

### Step 11: Archive Test Evidence

Record product, version, SDK, config, topology, command histories, test seeds, iteration counts, observed errors, verified boundaries, and unverified gaps.

### Step 12: Choose or Adjust Architecture

If the contract does not cover an invariant, never stretch the wording. Redesign aggregates, pick a different transactional engine, or build explicit Saga/outbox/compensation workflows.

## 29. Practice Exercises

### Exercise 1 — Conditional Statements

Docs state “atomic batch within a logical partition.” Rewrite this as a scoped statement specifying version, topology, API, partition key, commit outcome, and expected evidence. List what **must not be inferred**.

### Exercise 2 — Same-Partition vs. Cross-Partition

Three documents A, B, C; A and B share a partition, while C sits in another. The DB supports only same-partition transactional batches. Design positive tests for A/B, negative tests for A/C, and how to handle the business operation if all three require atomicity.

### Exercise 3 — Write Skew

Two doctors are on call; two transactions both read the other on call and take themselves off duty. Construct the history, contrast expected outcomes under serializability versus snapshot isolation allowing write skew, and propose data-model changes if needed.

### Exercise 4 — Unknown Commit

A checkout commits successfully, yet the ACK drops. Design `commandId`, reconciliation lookup, business uniqueness, and retries avoiding duplicate orders or charges.

### Exercise 5 — SDK Retry Callbacks

Inside a Firestore or other transactional SDK callback, code sends an email right after writing the Order. Construct a conflict schedule causing the callback to re-run, and propose an outbox plus idempotent email consumer.

### Exercise 6 — Durability by Fault Model

Contrast process crashes, host power loss, permanent leader loss, and Region outages. Write the write-concern/ACK questions you must ask before declaring a transaction durable.

### Exercise 7 — DynamoDB or Equivalent

A transaction contains Update Inventory, Put Order, and Put Outbox. Design tests for one condition failure, retries with the same token, and approaching item/byte limits without hardcoding unverified thresholds.

### Exercise 8 — Cassandra Batches

A logged batch writes two accounts across two partitions. Identify the guarantees to look up and explain why it cannot be treated as a serializable transfer transaction merely because the batch is logged.

### Exercise 9 — Redis `MULTI/EXEC`

Design a test where one command inside `EXEC` hits a runtime error. How does that result distinguish Redis from SQL-style transaction rollback? Add `WATCH` conflict and failover tests.

### Exercise 10 — Read Consistency

A transaction updates A and B and commits; the UI reads A from primary and B from a lagging replica. If it sees new A and old B, can you conclude the DB broke atomicity? Design reads to verify the authoritative source.

### Exercise 11 — Outbox in Another Partition

Order and Outbox are placed in two logical partitions, yet the DB supports atomic batches only within one partition. Propose three design changes and matching tests.

### Exercise 12 — Hot SKU

Inventory `SKU-A` has 100 units left; 5,000 concurrent requests each reserve 1 unit. Measure conflicts, retries, p99, and in-flight transactions, comparing direct transactions against quotas/queues.

### Exercise 13 — Multi-Region Writers

Two Regions concurrently confirm reservations on the same SKU while replication lags. Write the contract to verify, design simultaneous-write tests, and propose single-writer or regional-quota designs if global invariants are unprotected.

### Exercise 14 — Decision Record

Draft a transaction contract record with fields for product/version/SDK, topology, isolation, durability, partition scope, limits, error classes, evidence, and open risks for a database you use. Never invent values without documentation.

### Exercise 15 — Evaluating Evidence

A report claims “we ran 50 parallel transactions on a laptop with zero errors, so the database guarantees global serializability.” Identify gaps in fault model, read consistency, topology, histories, negative controls, and valid conclusions.

---

**Conclusion:** Reading a NoSQL transaction contract means turning broad marketing claims into **concrete guarantees with explicit scopes, settings, failure modes, and limits**. A transaction labeled “ACID” does not automatically cover every item, partition, region, or external service. To apply it safely, start from **invariants**, locate **authoritative data units**, examine **atomicity, isolation, durability, and commit semantics**, and validate with **positive tests, negative controls, concurrent histories, fault injection, retries/idempotency, and reconciliation** on realistic topologies. Passing tests provide conditional evidence—not a license to stretch the product's contract. Whenever the guaranteed scope falls short, the sound fix is **remodeling aggregates, choosing a different transactional mechanism, or designing explicit workflows/sagas/outboxes**, rather than merely renaming a batch of commands a transaction.
