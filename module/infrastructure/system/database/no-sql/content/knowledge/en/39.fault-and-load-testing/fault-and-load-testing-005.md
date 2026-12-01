# Testing Failover with In-Flight Transactions or Requests

A three-replica NoSQL cluster might pass a "shut down one node and wait for cluster recovery" check, yet still fail when the fault hits **right as a transaction is committing**. For example: an Order-creation API commits in the database, then the primary loses connectivity before sending the ACK. If the application interprets the timeout as "not written" and retries with a new intent, the customer could end up with two Orders or get charged twice. Conversely, not retrying could show an error to the user even though the order was already created.

**Failover testing** must therefore answer:

1. What happens to in-flight reads, writes, and transactions when a node, link, or zone fails?
2. When does the caller know for sure an operation is **committed**, **rejected**, or **unknown**?
3. Do retries, coordinator rerouting, and leader elections preserve **business invariants**?
4. Does the service recover within its latency, availability, RPO/RTO, and consistency budgets?
5. What evidence proves data correctness rather than merely "cluster is HEALTHY again"?

This lesson belongs to the **Fault and Load Testing** chapter, **NoSQL Database** module, and guides designing tests with concurrent requests, failover, unknown outcomes, idempotency, fencing, multi-step transactions, and end-to-end measurements. Examples reference MongoDB, Cassandra/ScyllaDB, DynamoDB, Redis, and read models.

> **Principle:** A timeout after sending a write **does not prove the write failed to commit**. Retries must preserve the same business intent and protect all side effects from running twice. A success response must match the durability/consistency guaranteed to the caller.

All examples and numbers are for learning. APIs, elections, transaction capabilities, consistency, and fault injection mechanisms depend on the actual engine, version, and topology. Run fault injection only in authorized environments/scopes with rollback, appropriate synthetic data, and explicit stop conditions.

## 1. What Is Failover and Which Layers Must Be Tested?

**Failover** shifts serving responsibility from a failed or unreachable component to another component. It can take the form of:

- **Primary/leader election:** another node becomes primary/leader.
- **Replica/coordinator reroute:** client shifts requests to another node.
- **Zone/region failover:** switching zones/regions, potentially changing consistency and RPO.
- **Application failover:** a new API pod resumes/serves requests while the DB stays the same.
- **Queue/worker failover:** an in-progress job is reassigned.
- **Manual failover:** an operator intervenes after verifying conditions.

Testing must span all layers:

| Layer | Signals |
|---|---|
| Infrastructure | Node health, election/quorum, replica lag, time to new owner |
| Driver | Topology discovery, connection pools, retries, timeouts |
| API | Request statuses, deadlines, error handling, backpressure |
| Data | Acknowledged writes, lost/duplicate updates, stale reads |
| Business | Order/stock invariants, payment idempotency, outbox |
| User | Availability, p95/p99, recovery time, and read-after-write |

Electing a new primary in 15 seconds does not mean an in-flight committing request avoided creating duplicate effects.

## 2. Different Fault Types Behave Differently

| Fault | Phenomenon | Risk |
|---|---|---|
| Process/node crash | Connections close mid-write | Unknown commits, reconnect storms |
| Network partition | Both sides live but isolated | Quorum loss, split-brain depending on architecture |
| Primary step-down | Primary stops accepting writes | Transient errors, session invalidation |
| GC pause / process freeze | Node freezes then resumes | Timeouts, stale leases, delayed writes |
| Slow disk | Unusually slow commits/flushes | Tail latency, backlogs, timeouts |
| Packet loss / half-open TCP | Request arrives, response never returns | Caller cannot tell commit outcome |
| Replica lag | Replica online without recent writes | False 404s, stale reads |
| AZ/region outage | Multiple nodes/links fail together | RPO/RTO and failover boundaries |
| Stale driver topology | Client keeps targeting old node | Repeated errors, pool thrash |
| External service failure | DB commits, payment/queue stalls | Divergent workflows |

**Connection loss does not equal data loss.** If the DB committed and the ACK dropped in transit, testing based solely on HTTP status codes can draw the wrong conclusion.

## 3. Stages of a Write Operation

~~~mermaid
flowchart TD
    A["Client submits intent"] --> B["API validation and authorization"]
    B --> C["Driver sends command"]
    C --> D["DB accepts request"]
    D --> E["Commit / durable acknowledgement"]
    E --> F["DB response reaches API"]
    F --> G["HTTP response reaches client"]
~~~

Failover can strike **before, during, or after commit**. From the caller's view, distinguish:

1. **NOT_SENT:** command never left the application.
2. **REJECTED:** definitive result that preconditions failed; command did not commit.
3. **COMMITTED:** commit verified per durability contract.
4. **UNKNOWN:** request sent, response/commit status undetermined.
5. **COMMITTED_BUT_ACK_LOST:** DB actually wrote, caller saw only a timeout.
6. **FOLLOW_UP_PENDING:** DB committed, outbox/payment/notification still must complete or reconcile.

Engines and SDKs may not provide enough detail to classify every case automatically. Thus systems need **stable operation IDs, result ledgers, versioning, and reconciliation paths**.

## 4. Success, Definitive Failure, and Unknown Outcome

| What the Caller Sees | What Can Be Concluded | Action |
|---|---|---|
| Commit success per contract | Commit met chosen guarantee | Return stable result |
| Business condition rejected | Not applied due to business rule | Do not retry as network error |
| Command not sent | Safe to retry if verified unsent | Keep same intent ID |
| Timeout after sending write | May or may not have committed | Reconcile; do not mint a new intent |
| Connection lost after DB commit | Caller sees `UNKNOWN` | Idempotent lookup/retry with same key |
| Version conflict | State changed concurrently | Read current state and apply business rule |

**Timeout is a lack of outcome visibility**, not proof of rollback.

## 5. Timeline: Commit Finished, ACK Lost

~~~text
T0 Client -> API: POST /orders, idempotencyKey=K1
T1 API -> DB: create order and record K1
T2 DB commits under configured acknowledgement policy
T3 Primary crashes or response path breaks
T4 API receives timeout
T5 Client retries same K1 on new API instance
T6 New leader/coordinator processes retry
~~~

If intent `K1` is atomically bound to a durable result or protected by an equivalent protocol:

~~~text
Retry K1 -> return original Order O1001, no duplicate effect
~~~

If the API generates a new Order ID on every retry:

~~~text
Retry K1 -> might create Order O1002 in addition to O1001
~~~

Tests must track **the same business intent across failover**, not just fire random requests and count errors.

## 6. Timeline: Failure Before Commit

~~~text
T0 API sends conditional reservation K2
T1 DB begins processing
T2 Primary crashes before durable commit
T3 Driver reports transient failure/timeout
T4 Driver discovers new primary/coordinator
T5 API retries K2 with same intent/preconditions
T6 System commits once or rejects because business state changed
~~~

The retry does not have to succeed: if someone else claimed the last seat, a **business rejection** is the right answer. What must be verified is zero double reservations, zero loss of ACKed writes, and zero false success ACKs violating the durability contract.

Never assume every crash prior to an HTTP response means the database rolled back; rely on the product's actual transaction/commit semantics.

## 7. In-Flight Reads Also Experience Failover

A read may:

- Retry on a new node.
- Hit a lagging replica.
- Lose its session/snapshot/cursor.
- Switch nodes mid-pagination and see duplicate or missing rows.
- Time out on driver server-selection/pool acquisition.
- Return a false 404 right after a successful POST.
- Observe stale permissions or soft-deleted records.

| Read Operation | What to Protect |
|---|---|
| `GET` Order after `POST` | Read-your-writes/session token |
| Read stock before final reservation decision | Consistency matching invariant |
| Browse catalog | Bounded staleness if specified |
| Search | Eventual freshness and deletion propagation |
| Paginated report | Stable cursor/snapshot semantics |
| Permission lookup | Must not grant access from stale policy against contract |

**Read retries may be side-effect-free yet still not harmless to correctness.** Tie reads in tests to expected versions or business states.

## 8. Atomicity Scope: Transaction, Batch, and Item Are Three Different Things

A NoSQL store may offer single-document/item atomic updates, conditional writes, multi-document transactions, batch APIs, or lightweight transactions. However, **batches are not all-or-nothing by default**, and transactions carry scope limits by engine, version, and topology.

Example sending 100 updates through a batch API:

~~~text
Write 1..70 accepted.
Node fails.
Caller loses response.
Write 71..100 may not have been applied.
~~~

If the API allows partial success, retrying the whole batch requires **per-entry** idempotency/versioning to prevent duplicate effects. Even when a batch transaction is guaranteed atomic by the product, **unknown commit outcomes** can still occur if the ACK is lost.

Mandatory questions before testing:

- Is the atomicity unit a key, item, partition, transaction, or cluster?
- Are there limits on object count, partitions, or transaction duration?
- Is there a status/result API to determine commit outcome?
- On a new primary/leader, does the transaction context survive or must it reopen?
- How do SDK retryable writes/transactions work and what are their limits?
- Which side effects outside the transaction could replay?

## 9. ACID, Durability, Consistency, and Availability Must Be Tested Separately

**Atomicity** governs whether operations inside a transaction commit or roll back together per protocol. **Durability** governs how well ACKed writes survive faults. **Consistency** governs what state reads may observe. **Availability** governs whether the app keeps serving during faults.

An atomic transaction can still:

- Commit and then time out on the caller.
- Lose availability during an election window.
- Serve stale reads on a lagging replica.
- Miss outbox event publishing if not coupled in the same transaction.
- Trigger duplicate external side effects when an expired app retry runs.

Never mark a test "passed because transaction rolled back cleanly" while ignoring HTTP 503 rates, session visibility, or idempotent retries.

## 10. Idempotency Keys Must Represent Business Intent

Example request:

~~~http
POST /orders
Idempotency-Key: intent-K1
Content-Type: application/json

{"sku":"SKU-A","quantity":1}
~~~

The server authenticates the user/tenant and binds that identity to the idempotency key. A logical ledger entry:

~~~json
{
  "tenantId": "t01",
  "operationId": "intent-K1",
  "fingerprint": "hash-of-canonical-request",
  "state": "COMMITTED",
  "result": {
    "orderId": "O1001",
    "state": "CONFIRMED"
  },
  "sourceVersion": 17
}
~~~

Desired semantics:

1. Same key and fingerprint → return the same committed result.
2. Same key with a different payload → reject instead of writing a new intent.
3. New key → new intent with its own preconditions.
4. Ledger and business effect must be atomic or use a non-duplicating recovery/reconciliation protocol.
5. Ledger TTL must exceed retry, failover, and reconciliation windows.
6. While state is `PENDING`/`UNKNOWN`, the API must not falsely declare definitive failure.

**A Redis cache holding dedup keys while durable Orders live in another database** can lose dedup records on cache failover. Verify the durability of the ledger store against business risk.

## 11. Fencing Tokens: Guarding Against Stale Writers When Leases Expire

A lock-holding worker can pause and wake up after its lease passed to another worker:

~~~text
Worker A has token 41 and pauses.
Lease expires.
Worker B obtains token 42 and writes.
Worker A resumes and attempts write with token 41.
Trusted commit boundary must reject stale token 41.
~~~

To stop stale actors:

- Tokens/epochs must increase monotonically within scope.
- Tokens must be enforced **where the effect happens**, not just in worker memory.
- Conditional writes/transactions or a trusted gateway must check version/token atomically.
- Audit stale attempts and ownership transitions.
- Test GC pauses/network partitions long enough for the old worker to resume.

Lease deadlines rely on clocks/timeouts, not automatic fencing. If the target datastore lacks token enforcement, choose another protocol to halt old writers, transfer ownership, or uphold invariants.

## 12. Quorum: When Does Failover Accept Reads and Writes?

In a replicated system, operation success may require acknowledgements from a specific number of replicas or a majority/quorum per protocol. **Never apply one formula across every engine**:

- In consensus-based leader election, losing majority can block electing a new leader or committing.
- In Dynamo-like replication, read/write consistency settings govern per-partition availability and visibility.
- In asynchronous replication, an ACK on the primary might not yet exist on secondaries.
- In multi-region systems, conflict resolution and write routing carry distinct semantics.

Minimum tests:

1. Fail primary while enough voting/quorum capacity remains.
2. Lose enough nodes that quorum cannot be reached.
3. Partition majority/minority or local/remote DCs.
4. Induce replica lag prior to failover.
5. Issue requests at every consistency mode the app actually uses.
6. Verify recovery after network healing: are there divergences, conflicts, or repairs needed?

When the database returns unavailable to avoid violating promised consistency/durability, the application **must never silently downgrade guarantees** and return business success.

## 13. Automated vs. Manual Failover

| Attribute | Automatic | Manual |
|---|---|---|
| Trigger | Cluster/control plane decides via failure detector | Operator confirms incident |
| Advantages | Faster reaction time | Can weigh risks, data state, and dependencies |
| Risks | Election loops, false detections, reconnect storms | Human delay, flawed runbooks |
| Evidence needed | Ownership/quorum, zero split-brain, operation outcomes | Approvals, decisions, epoch/route changes |
| Testing | Inject fault and observe automatic handoff | Tabletop + runbook rehearsal |

Just because a cluster auto-elects a primary **does not mean** the app retries properly. Also test driver configs, load balancers, API timeouts, transaction handling, and background workers.

## 14. Success Criteria: Data Safety and Service Recovery

A passing test should define beforehand:

| Test Aspect | Example Metric/Condition |
|---|---|
| **No acknowledged loss** | Every write ACKed per contract is present after recovery |
| **No duplicate effect** | One business intent creates at most one Order/charge |
| **Atomicity** | No partial transactions exposed outside allowed scope |
| **Conditional integrity** | Version/stock preconditions remain enforced |
| **Read consistency** | Read-your-writes/monotonic reads hold per contract |
| **Availability** | Error rates and outage duration stay within SLO |
| **Tail latency** | p95/p99 do not breach limits persistently |
| **Recovery** | Quorum/leader/replicas catch up; zero data divergence |
| **Security** | Zero privilege escalation or stale permission leaks |
| **Observability** | Every `UNKNOWN` outcome has an ID and reconciliation path |
| **Resource use** | Retries, connections, and queues avoid collapse |

Never treat thresholds like "20-second election" as universal rules. Derive numbers from your system's **SLOs, topology, write concern, and failure budgets**.

## 15. Defining Safe Boundaries for Chaos Experiments

Before injecting faults:

- Choose staging/load-test or a **strictly authorized** narrow production slice.
- Use synthetic data and business intents that never trigger real charges.
- Set maximum duration, traffic cap, and blast radius.
- Prepare snapshots/backups/recovery paths.
- Assign an owner, on-call contact, and kill authority.
- Isolate out-of-scope tenants from impact.
- Set guardrails on quorum, data integrity, and disk capacity.
- Avoid running risky migrations/compactions/repairs concurrently unless intentional.
- Keep procedures to revert network rules, process configs, and ownership.
- Ensure telemetry never logs secrets or PII.

**Never start by killing random nodes in production** just because you have three replicas. Safety depends on replica placement, quorum, pre-existing faults, and app behavior.

## 16. Test Workloads Must Have Active In-Flight Operations

A test that merely runs:

~~~text
Stop primary.
Wait for leader election.
Check cluster HEALTHY.
~~~

fails to test **"what happens to in-flight requests?"** Maintain continuous load before injecting the fault:

- **Foreground writes**: create Order, reserve stock, update status.
- **Conditional writes**: compare-and-set keyed on source version.
- **Read-after-write**: `GET` the same ID immediately after `POST` ACK.
- **Long-running reads**: bounded pagination, aggregation, or snapshot cursors.
- **Transactions**: multi-document/item operations if supported.
- **Background workers**: queue consumption, outbox dispatch, scheduled jobs.
- **Mixed workload**: realistic read/write ratios and hot partitions.
- **Slow operations**: transactions long enough for failover to intersect them.

Generate an **operation ID and expected invariant** per request so correctness can be checked after recovery. Simply blasting load without tracking expected outcomes measures p99, not duplicates or lost acknowledged writes.

## 17. Workload Model: Ratios, Concurrency, and Key Distribution

Illustrative test config:

~~~yaml
workload:
  durationMinutes: 20
  targetOperationsPerSecond: 600
  concurrentClients: 80
  operations:
    createOrder: 15
    conditionalReserve: 20
    updateOrder: 15
    getOrderAfterWrite: 25
    catalogRead: 15
    paginatedRead: 10
  keyDistribution:
    hotKeySharePercent: 30
  requestDeadlineMs: 1200
  stableOperationId: true
~~~

Ratios are **illustrative percentages**, not prescriptive for any product. Real load tests should separate **arrival rate** from **concurrency** and define pacing when servers slow down: closed-loop clients naturally throttle down, hiding outages; open-loop generators preserve offered load yet need caps to stay safe.

Include:

- Cold caches and warm caches.
- Hot keys/partitions.
- Mixed small/large documents.
- Cross-node reads/writes.
- Peak concurrency and low-volume latency-sensitive flows.
- Transaction contention.
- Connection pools near saturation.

Do not generate load beyond test-environment capacity just to provoke failures unrepresentative of production.

## 18. Fault Injection Matrix by Request Phase

A mandatory matrix:

| Injection Point | Example | Outcome to Verify |
|---|---|---|
| Before command send | Kill API pod | Zero effects; retrying same intent is safe |
| While driver sends request | Cut client→DB network | `UNKNOWN` recorded and reconciled |
| After DB receives, before commit | Crash primary | Atomicity/conditional semantics |
| After commit, before ACK | Drop response/kill leader | Zero duplicate effects on retry |
| After DB ACK, before HTTP response | Kill API pod | HTTP retry returns stable result |
| During election | Alter leader/replica network | Retry budget, server selection, no split-brain |
| While replica lags | Route read to new replica | Read-your-writes/staleness per policy |
| While transaction open | Trigger step-down/quorum loss | Proper commit outcome/retry |
| While worker holds lease | Pause worker then fail over | Old token fenced |
| While outbox publishes | Broker/worker fails | Zero lost events or duplicate effects |
| After network heals | Reconnect replicas | Zero out-of-model conflicts/corruption |
| Repeated failovers | Flapping/quorum churn | Backoff, circuit breakers, bounded queues |

**Fault timing is hard to hit deterministically with sleep timers alone.** Use hooks, observability, or fault proxies synchronized with command-sent, commit, or awaiting-ACK events when the environment supports them.

## 19. Synchronizing Fault Injection with a Specific Request

More deterministic than random sleeps:

~~~text
1. Start transaction/request K1.
2. Wait until test harness receives "command sent" event.
3. Trigger target failure according to scenario.
4. Observe driver/API response and commit evidence.
5. Allow failover/recovery.
6. Query authoritative state by operation ID.
7. Retry K1 if scenario requires.
8. Assert final count/effects/invariants.
~~~

For "after commit, before ACK," use **application-controlled response interception** or a proxy dropping ACKs *after* the harness observes commit evidence. Not every engine exposes a direct commit hook. When exact synchronization isn't possible, state **which phase likely occurred** instead of claiming you definitively tested the ACK-loss path.

Some fault-injection frameworks offer network proxies or test seams, though permissions, syntax, and side effects vary. Use test doubles for behaviors hard to trigger on real storage, paired with an integration tier measuring end-to-end failover.

## 20. Fault Injection Must Target the Right Failure Domain

| Target | Controlled Simulation | Watch Out For |
|---|---|---|
| API process | Restart an in-flight instance | Load balancer retries and duplicates |
| DB primary | Planned step-down or process kill in test cluster | Quorum, transaction recovery |
| Network path | Scoped proxy/drop/delay/partition between nodes | Stale TCP, spillover to other test clients |
| Disk | Inject latency/faults via supported environment | Data corruption, cleanup |
| Worker | Suspend then resume after lease expiry | Downstream fencing |
| Zone | Disconnect a simulated fault domain | Replica placement and majority |
| Driver | Simulate server selection timeouts, pool exhaustion | Separating driver vs. DB bugs |
| Broker/outbox | Block publish/consumer ACK | Dedup, reconciliation |

**Never kill random nodes indiscriminately and call the system resilient**: if the topology is already degraded, another fault can push the cluster into requiring a restore. Verify safe scope and stop conditions beforehand.

## 21. Instrumentation: Tracing Requests Across Failover

Each operation should log (with zero raw PII/secrets):

~~~json
{
  "traceId": "trace-opaque-7",
  "operationId": "intent-K1",
  "businessType": "RESERVE_STOCK",
  "clientAttempt": 2,
  "apiInstance": "api-3",
  "driverEndpoint": "node-B",
  "serverTopologyEpoch": "generation-8",
  "requestState": "UNKNOWN",
  "elapsedMs": 1030,
  "sourceVersion": 17,
  "retryReason": "transport-timeout"
}
~~~

Exact fields vary by system. Capture and correlate:

- `operationId` and stable idempotency key reference.
- Attempt counts: **logical intent** vs. **physical DB attempts**.
- Host/role/generation used by the driver.
- Client/server errors and deadlines.
- Commit/status/ledger lookup results.
- Transaction ID/session when safe to log.
- Exact injected fault/correlation markers.
- Event/outbox IDs when external side effects exist.

Separate **HTTP request result** from **DB commit status**. Never assume "500 errors = lost writes"; some writes may have committed.

## 22. Measuring Failover Milestones

Example:

~~~text
T0 fault starts
T1 old primary stops accepting writes
T2 election/ownership decided
T3 driver discovers new topology
T4 first new write acknowledged correctly
T5 p99 and error rate return within SLO
T6 replicas/CDC/search fully caught up
~~~

Distinct metrics:

- **Election/role transition time**: `T2−T0`.
- **Client reconnect time**: `T3−T0`.
- **Write availability recovery**: `T4−T0`.
- **User-facing recovery**: `T5−T0`.
- **Data convergence**: `T6−T0`, if required by contract.

A fast `T2` does not guarantee fast `T4`/`T5`: client pools may hold stale endpoints, retries can storm, and caches are cold. `T6` can take much longer due to replica resync/rebuild even after the API succeeds.

## 23. RPO, RTO, and Acknowledged-Write Safety in Failover

RPO and RTO inform the test, yet never replace business assertions.

- **RPO:** data loss allowed under the recovery contract.
- **RTO:** time required to restore functionality per service definition.
- **Acknowledged-write safety:** do writes that returned success under the durability contract survive failover? This can be stricter than a general RPO.
- **Data freshness:** how current are replicas/read models?
- **Availability SLO:** fraction/time window of valid requests served.
- **Correctness:** zero oversells/duplicates, valid transaction boundaries.

Suppose a team declares a 1-minute max RPO for disaster recovery, yet the **Orders API promises zero loss of ACKed payments**. You cannot invoke the 1-minute RPO to excuse losing an acknowledged payment record if the business contract forbids it.

## 24. Protecting Load Measurements from Coordinated Omission

When a system stalls for 20 seconds, a **closed-loop** generator may stop sending new requests because every client is blocked waiting. Measuring latency only on completed requests hides the outage.

Best practices:

- Record **offered request rate** and completed request rate.
- Measure latency from **scheduled start/arrival** to result, not just server execution time, when measuring user experience.
- Include timeouts, errors, and uncompleted requests in statistics.
- Document concurrency caps and queue wait times.
- Report p50/p95/p99 + max + error rate + downtime.
- Split charts into before/during/after fault rather than averaging the whole run.
- Measure traffic mix/hot-key distribution, not just total QPS.

A chart boasting "p99=100ms across 100 successful requests" is meaningless if 40% of requests timed out and were excluded.

## 25. Designing the Test Oracle: Deciding Pass/Fail from Business State

A **test oracle** is the set of rules verifying final state, not just HTTP 200/500 counts:

~~~text
Observed:
  1,000 submitted business intent IDs.
  965 HTTP success responses.
  35 timeouts.
  980 distinct committed intents in authoritative ledger.
  1,000 client final states reconciled.

Oracle must ask:
  Are all 965 acknowledged intents present?
  Are there any duplicate effects for one intent?
  Which 35 timeouts actually committed?
  Are any committed intents missing a durable result?
  Do stock/order/payment invariants hold?
~~~

A test may tolerate 35 timeouts during the failover window while **forbidding any lost ACKed write or duplicate effect per intent**. Separate **service availability acceptance** from **data safety acceptance**.

Reconciliation requires:

- Expected intent set stored by the generator outside the system under test.
- Attempt counts and HTTP outcomes per intent.
- Durable status/result ledger in the authoritative store.
- Actual resource versions, IDs, and balances.
- External side effects if present.
- Read-after-write checks after replica convergence.
- List of unresolved `UNKNOWN`s rather than blindly treating them as `FAILED`.

## 26. Java: Structuring a Failover Testing Interface

The pattern below uses interfaces to separate workload, injection, and verification; **it is not a runnable suite** without engine-specific adapters, infra controls, and implementations:

~~~java
import java.time.Duration;
import java.util.List;

public record Intent(
    String operationId,
    String tenantId,
    String targetKey,
    long expectedVersion,
    long delta) {}

public enum CallStatus {
    ACKNOWLEDGED, REJECTED, UNKNOWN
}

public record AttemptResult(
    String operationId,
    int attemptNumber,
    CallStatus status,
    String errorCode,
    Duration elapsed) {}

public interface NoSqlWorkload {
    AttemptResult submit(Intent intent, int attemptNo);
    List<AttemptResult> observedAttempts();
}

public interface FaultController {
    void injectAt(FaultPoint point) throws Exception;
    void recover() throws Exception;
}

public enum FaultPoint {
    BEFORE_SEND,
    REQUEST_IN_FLIGHT,
    AFTER_COMMIT_BEFORE_ACK,
    DURING_FAILOVER,
    AFTER_LEADER_ELECTION
}

public interface ConsistencyOracle {
    void verifyAcknowledgedIntentsExist(
        List<AttemptResult> results) throws Exception;

    void verifyNoDuplicateBusinessEffect(
        List<Intent> intents) throws Exception;

    void verifyBusinessInvariants() throws Exception;
}
~~~

In real implementations, `FaultController` needs **scope, safety budgets, and stop conditions**; `ConsistencyOracle` must read with appropriate consistency rather than querying a lagging replica mid-failover. Every scenario must verify fault cleanup and environment reusability.

## 27. Java: Retry Logic Preserving Business Intent

Illustrative model:

~~~java
public interface OperationGateway {
    CommitResult executeWithIdempotencyKey(
        String operationId,
        byte[] canonicalPayload) throws Exception;

    CommitResult lookupCommittedResult(
        String operationId) throws Exception;
}

public record CommitResult(
    String operationId,
    String businessObjectId,
    boolean committed) {}

public final class IntentExecutor {
    private final OperationGateway gateway;

    public IntentExecutor(OperationGateway gateway) {
        this.gateway = gateway;
    }

    public CommitResult submit(String operationId, byte[] payload)
            throws Exception {
        try {
            return gateway.executeWithIdempotencyKey(
                operationId, payload);
        } catch (TransientTransportException ambiguous) {
            // Timeout is not a definitive rollback.
            CommitResult existing =
                gateway.lookupCommittedResult(operationId);
            if (existing != null && existing.committed()) {
                return existing;
            }
            // Only retry if the gateway enforces the same
            // idempotency identity atomically with the write.
            return gateway.executeWithIdempotencyKey(
                operationId, payload);
        }
    }
}
~~~

This is **Java pseudocode**, with `TransientTransportException` as an undeclared illustrative type. In practice:

- A "not found" lookup from a stale replica **does not prove the write failed to commit**.
- `PENDING`/`UNKNOWN` states and bounded reconciliation may be needed.
- Retries must carry the **same `operationId`/fingerprint**.
- Never retry infinitely; obey request deadlines and throttle budgets.
- Business conflicts and authorization failures are not transient transport errors.
- Engines supporting transactions/retryable writes have specific semantics you must follow.

If the ledger is not atomically coupled with the effect, this code gives no real idempotency guarantee despite convincing method names.

## 28. Java: Storing Outcomes and Verifying State Post-Incident

A test design:

~~~java
public record TestExpectation(
    String operationId,
    String expectedBusinessKey,
    long maximumAllowedEffects) {}

public interface ResultRepository {
    long countEffectsForIntent(String operationId)
            throws Exception;
    boolean acknowledgedRecordExists(String operationId)
            throws Exception;
}

public final class FailoverAssertions {
    private final ResultRepository repository;

    public FailoverAssertions(ResultRepository repository) {
        this.repository = repository;
    }

    public void assertAfterRecovery(
            TestExpectation expected,
            boolean wasAcknowledged) throws Exception {
        long effects = repository.countEffectsForIntent(
            expected.operationId());

        if (effects > expected.maximumAllowedEffects()) {
            throw new AssertionError("Duplicate business effect");
        }

        if (wasAcknowledged &&
                !repository.acknowledgedRecordExists(
                    expected.operationId())) {
            throw new AssertionError("Acknowledged write missing");
        }
    }
}
~~~

This emphasizes how to structure assertions: **count effects per intent**, not per client call. For checkout, the oracle must also verify `stock >= 0`, single owner per reservation, reconciled payment state, and zero untracked events.

**Read the authoritative source knowing the cluster state and consistency contract**, rather than relying on an immediate stale read to claim data loss.

## 29. The Fault-Injection Controller Must Not Become a New Risk

A test orchestration flow needs:

~~~text
SETUP:
  capture baseline and verify target topology
  register fault scope and deadline
  create synthetic business intents

RUN:
  start bounded concurrent load
  wait for selected event
  inject one fault
  record exact timestamps and client/server responses
  recover fault and await cluster readiness

VERIFY:
  stop new load
  reconcile intent/result ledger
  verify business and consistency invariants
  measure SLI and recovery
  release locks, network rules, test data
~~~

Required controls:

- TTL on `iptables`/proxy/network faults.
- Recovery inside `finally` or an independent cleanup watchdog.
- Explicit allowlist of target nodes/processes.
- Avoid injecting multiple unplanned faults simultaneously.
- Safety abort if quorum degrades further or unknown effects spike abnormally.
- Separate test-runner permissions from application DB superuser where possible.
- Never run destructive disk corruption against production data.

Stopping the fault does not mean every node has caught up. **Cleanup is complete only after topology, traffic, and safety signals are verified.**

## 30. Test Phases: Baseline, Fault, Recovery, Steady State

~~~mermaid
flowchart LR
    B["Baseline under load"] --> F["Fault window"]
    F --> R["Failover recovery"]
    R --> S["Steady-state observation"]
    S --> V["Business result reconciliation"]
~~~

What to measure in each phase:

| Phase | Focus |
|---|---|
| Baseline | Stable p99/errors, source/replica health, representative load |
| Fault window | `UNKNOWN` outcomes, request timeouts, rejected writes |
| Recovery | Leader election, reconnects, retry storms, queue backlogs |
| Steady state | Quorum/replication/CDC, throughput, tail latency |
| Reconciliation | Zero lost acknowledged intents, zero duplicates, business invariants |

Measuring only until the election completes misses **post-failover thundering herds** and cold-cache/resource pressure. Measuring only steady state misses business drift when ACKs dropped.

## 31. Connection Pools and Retry Storms After Leader Changes

Suppose:

~~~text
20 API pods
100 max DB connections/pod
3 retries per logical request
Database leader changes
All pods reconnect nearly simultaneously
~~~

Potential connections can reach 2,000; physical attempts can multiply logical requests severalfold if retries fire simultaneously. Not every connection stays active at once, yet **connection churn + TLS handshakes + queue amplification** is a real hazard.

Tests should track:

- Active/idle/waiting pool connections.
- Time to discover the new primary/coordinator.
- Connection creation/handshake errors.
- Attempts per logical intent.
- Backoff/jitter/total request deadlines.
- CPU/network and throttling on the new server.
- Retry amplification across app, SDK, service mesh, and load balancer.
- Cancellation: when a client times out, does the server keep working?
- Does queued work exceed concurrency budgets?

**Multiple layers retrying together** can amplify load while each layer believes it "only retries a couple of times." Evaluate retry budgets end-to-end and never weaken consistency reflexively to shrink queues.

## 32. Circuit Breakers and Backpressure During Failover

A circuit breaker can shield the API and DB from retry storms, yet if misconfigured it can hold the system open long after the cluster has recovered.

Questions:

1. Which signals trip the breaker: timeouts, connection errors, throttles?
2. Does it distinguish business rejections from transient failures?
3. Do open/half-open durations fit the failover window?
4. Can half-open probes overload a fresh leader?
5. Are queues bounded in size and age?
6. Do callers receive unambiguous status rather than false ACKs?
7. How are writes with `UNKNOWN` outcomes handled while the breaker is open?
8. Do read-only degraded paths preserve authorization and freshness?

A circuit breaker **does not fix already-duplicated data**; it limits further availability/load damage. Idempotency and conditional writes remain mandatory.

## 33. MongoDB: Replica Set Elections and In-Flight Writes

In a MongoDB replica set, the primary may step down or lose connectivity, forcing the driver to locate a new primary. Depending on write concern/read concern, topology, and engine/driver version:

- In-flight writes to the old primary may hit network or server-selection errors.
- Drivers may support **retryable writes** for eligible operations under specific conditions; not every command shares the same guarantee.
- Multi-document transactions have distinct session/commit semantics.
- Writes ACKed under weaker durability may behave differently on visibility after failover.
- Secondary reads may be stale.
- Cursors, long-running queries, and transactions may abort.
- Change streams may need resuming via resume tokens within the oplog window.

| Scenario | Assertion |
|---|---|
| Primary step-down during Order creation | One intent creates at most one Order |
| Crash after write ACKed at proper level | Record survives on new primary |
| Timeout during transaction commit | Zero duplicate effects created |
| Secondary lag, `GET` after `POST` | Read-your-writes preserved per contract |
| Repeated elections | Bounded retries, reconnects, no split-brain |
| Old primary returns | Never two authoritative primaries |

### 33.1. Retrying Transactions vs. Retrying Commits

Some MongoDB drivers tag transaction errors with labels related to **transient transaction errors** or **unknown transaction commit results**. Depending on driver/version, you may retry the transaction callback or retry/resolve the commit result. Never open a brand-new transaction to recreate the Order while the previous commit remains `UNKNOWN`.

~~~text
Begin transaction.
Write Order + durable idempotency record.
Attempt commit.

If commit SUCCESS:
  return stored result.

If retryable transaction error per driver contract:
  retry transaction safely with same intent.

If commit outcome UNKNOWN:
  resolve/retry commit per driver protocol;
  reconcile stable operation ID if necessary.
~~~

Follow your exact driver's documentation rather than copying this pseudo-flow directly into production.

### 33.2. Testing Acknowledged Writes

1. Pick the write concern matching the business durability contract.
2. Write an Order with `operationId`, receive ACK, and store source version in the harness.
3. Trigger primary failover using a supported mechanism.
4. Read from the new primary using matching read semantics.
5. Verify the ACKed record/version survived.
6. Reconcile all in-flight `UNKNOWN` operations.
7. Measure reconnects, election duration, p99, errors, and replica lag.

**Never declare a record lost just because an eventually consistent secondary read missed it.**

## 34. Cassandra/ScyllaDB: Coordinator Failover and Consistency Levels

In a wide-column cluster, a coordinator handles the request while data resides on replicas. A coordinator dying does not mean replicas failed to apply the write.

~~~text
Client -> Coordinator C1 -> Replicas R1,R2,R3
R1,R2 apply the mutation.
C1 loses network before responding.
Client retries through C2.
~~~

Areas to test:

- Actual consistency level used; local/quorum/all semantics across the topology.
- Write ACK loss even when replicas applied the update.
- Timestamp/LWW conflicts and clock skew.
- Counter/TTL/tombstone operations—do not assume every mutation is idempotent.
- Lightweight transactions/CAS and conditional conflicts.
- Driver speculative execution/retry policies.
- Hinted handoff/repair and divergence after network healing.
- Hot-partition behavior during recovery.

A `SET` on the same key/value may be relatively retry-safe in a given model, whereas increments, appends, or timestamp-sensitive mutations behave differently. **Prove idempotency for the exact statement and business effect.**

### 34.1. Testing Actual Consistency Modes

1. Map real replication factor and DC/rack placement.
2. Execute writes at the consistency level the app uses.
3. Fault the coordinator before ACK and reconcile replicas.
4. Read via another coordinator at the proper consistency level.
5. Fault replicas to make some unavailable.
6. Verify business outcomes and error classification.
7. After recovery, wait for repair/convergence per engine.
8. Compare final state/tombstones/versions against the expected oracle.

A test using weaker consistency than production just to keep QPS high **proves nothing about production behavior**.

## 35. DynamoDB: Managing Service-Level Failover Through the API

With managed DynamoDB, users cannot shut down internal storage primaries directly. Instead, test **client-visible failures**:

- Endpoint/network timeouts, request throttling, and transient errors.
- Concurrent conditional writes on the same item.
- Transaction APIs and token idempotency within supported scopes.
- Read consistency per table, index, and API call.
- Hot partitions and retry/backoff.
- Region routing when using Global Tables or multi-region architectures.
- Application retries when HTTP clients receive incomplete responses.

A provider transaction/request token can provide idempotency **for its documented window**, which may not replace a long-lived durable business ledger.

Scenario:

~~~text
1. Send conditional ReserveStock with stable operation ID.
2. Inject timeout after dispatch.
3. Retry using same identity/token under API contract.
4. Read authoritative item/version with suitable consistency.
5. Confirm exactly one reserve/decrement per intent.
6. Measure throttling, backoff, retries and total deadline.
~~~

Never invent permissions to kill DynamoDB's internal storage processes. For regional/network tests, scope faults to the application/endpoint layer your team controls.

## 36. Redis: Failover, Asynchronous Replication, and Locks

In Redis Sentinel/Cluster or any deployment using async replication, an old primary can ACK a write and fail before the replica receives it. Outcomes depend on persistence, replication mode, failover, and application contract.

Test:

- Primary fails after ACK before replica applies the write.
- Redis client keeps hitting the old endpoint.
- Sentinel/Cluster topology refresh and reconnection.
- AOF/RDB persistence/restart behavior.
- TTLs or evictions wiping idempotency keys or sessions.
- Hot keys, connection churn, and timeout storms.
- Worker lease expiration while the old worker continues applying effects.

If Redis is purely a **cache**, measure miss storms hitting the durable NoSQL source and fallback resilience. If Redis holds authoritative business state, enforce dedicated durability/recovery expectations and never assume replication preserves every ACKed write.

### 36.1. Redis Locks Do Not Replace Downstream Fencing

~~~text
A acquires lock L.
A loses connection and pauses.
Lock L expires, B acquires it.
B updates protected DB record.
A resumes and also updates the DB record.
~~~

If the downstream DB does not enforce a fencing token or conditional version, both updates can land. **Test the protected business effect itself, not merely whether key `L` exists.**

## 37. Search, Cache, and Derived Data During Source Failover

For Elasticsearch/OpenSearch, Redis caches, or custom read models:

- CDC may pause/resume after leader election.
- Consumers may redeliver events after restarts.
- Search indexes may lag behind source-ACKed records.
- Deletes/privacy erasures may arrive late.
- Caches may retain stale versions.
- Cache warm-up may trigger read QPS spikes on a recovering database.

Test flow:

1. Commit an Order in the authoritative DB and save `sourceVersion`.
2. Trigger failover right as outbox/CDC publishes.
3. Read source and projection under **their two distinct contracts**.
4. Verify duplicate events create zero duplicate effects.
5. Test deletes/tombstones and old event replays.
6. Measure freshness lag, API p99, and load hitting the source.
7. Wait for convergence within the freshness budget if promised by the service.

**Never use an eventually consistent search index as the sole decision source for money, last-seat inventory, or access control** if the data model lacks matching guarantees.

## 38. Multi-Step Transactions and Sagas Under Failure

A checkout may execute:

~~~text
1. Reserve inventory in NoSQL.
2. Create Order in NoSQL.
3. Write OutboxEvent.
4. Publish event to broker.
5. Capture payment externally.
6. Mark Order CONFIRMED and notify.
~~~

If failover strikes mid-flow, records may sit in `PENDING` or `COMPENSATING`. That is valid in a **saga** provided the workflow maintains durable state, retries/compensation, and idempotency.

| Failure Window | Possible State | Recovery Path |
|---|---|---|
| After reserve, before Order | Stock held, Order missing | Resume/compensate |
| After Order, before outbox | Missing event if non-atomic | Outbox repair |
| After publish, before mark sent | Event re-emitted | Consumer dedup |
| After payment, before DB ACK | Real charge, Order `UNKNOWN` | Provider reconciliation |
| After `CONFIRMED`, before HTTP | User sees timeout | Return stable intent result |
| Worker pauses past lease | Two workers attempt same effect | Storage fencing/CAS |

**A DB transaction does not automatically wrap external payment, broker, or email calls.** Tests must cover the full business workflow.

## 39. Outbox/Inbox and Event Delivery During Failover

~~~text
DB commits Order + OutboxEvent E1.
Dispatcher publishes E1.
Broker acknowledges E1.
Dispatcher dies before marking sent.
New dispatcher publishes E1 again.
~~~

At-least-once delivery can produce duplicate events. To protect business effects:

- Attach stable event IDs.
- Commit the outbox durably in the source transaction where feasible.
- Protect consumer dedup/inbox state alongside its effect.
- Advance offsets/checkpoints only after safe effect processing per protocol.
- Retried events must reapply idempotently or return prior results without multiplying effects.
- Reconcile `UNKNOWN` publishes and DLQs by ID.

**Exactly-once business effects** never appear automatically just because broker/SDK retries are enabled.

## 40. External Payments Do Not Roll Back on Database Failover

~~~text
DB stores Order PENDING.
Payment provider captures charge.
API crashes before saving CAPTURED.
Client retries checkout after failover.
~~~

Retrying with a different provider intent ID can double-charge the customer. Maintain a stable provider reference, durable business idempotency ledger, provider lookup/reconciliation, bounded retries, and compensation when needed.

Use payment sandboxes/synthetic providers in tests—never run real charges. Assert zero duplicate charges, zero orphaned payments, and a valid final Order state.

## 41. Test Matrix and Safety Assertions

| Scenario | May Availability Dip? | Mandatory Assertions |
|---|---|---|
| Primary crash before dispatch | Yes | Zero effect |
| Commit then lost ACK | Yes | Same intent, ≤1 effect |
| Step-down mid-transaction | Yes | Atomicity + unknown handling |
| Replica lag during read | Possible | Read contract upheld |
| Majority/quorum loss | Yes | No success ACK violating durability |
| Old worker resumes | Yes | Stale token rejected |
| Redis cache failover | Yes | Source integrity, bounded misses |
| CDC consumer restart | Possible | Zero lost events/business duplicates |
| Broker ACK lost | Yes | Idempotent publish/consume |
| Region routing change | Yes | RPO/consistency contract |
| Repeated leader elections | Yes | Bounded retries/no overload |
| Long cursor disconnect | Yes | Pagination/snapshot semantics |
| Concurrent CAS | Yes | Conditional invariant |
| TLS reconnect failure | Yes | Never bypass authentication |

Each test case should log expected intents, source events, driver/API outputs, post-reconciliation ground truth, and correlated timestamps.

## 42. Classify Errors by Semantics, Not Only HTTP Status

- **Business rejection:** precondition failed/unauthorized/invalid request → do not retry as transient.
- **Transport unavailable:** route/network timeout → bounded retries with same intent.
- **Unknown commit:** write sent, ACK lost → consult ledger/reconcile.
- **Conflict:** version changed → read current state, apply policy; never blindly retry.
- **Throttling:** jittered backoff and concurrency/rate budgets.
- **Configuration failure:** bad TLS/schema/permissions → alert/stop, never retry endlessly.

An HTTP 500 **does not mean the DB did not commit**. A 200 API response must never claim "Order durably saved" before the DB achieves the contract-required ACK level.

## 43. Runbook for Testing Failover During Active Writes

**Preflight**

1. Lock invariants, SLOs, acceptable failures, and expected durability.
2. Check cluster health, quorum, replica placement, and lag.
3. Record driver retry/timeout/pool settings and read/write configs.
4. Prepare synthetic intents with stable operation IDs.
5. Enable API/driver/DB telemetry and baseline dashboards.
6. Confirm fault scope, deadlines, rollback plan, and owners.

**Fault**

7. Run mixed reads, writes, and concurrent transactions.
8. Inject the fault at the targeted phase.
9. Record elections, reconnects, timeouts, and source commit events.
10. Never mint a new business intent when retrying `UNKNOWN`.
11. Abort if hard guardrails are breached.

**Recovery and Reconciliation**

12. Restore process/network and wait for cluster health/quorum per policy.
13. Measure first successful new write and time to recover p99.
14. Reconcile every `ACK`/`UNKNOWN` operation ID.
15. Verify business invariants, payments, outbox, and CDC state.
16. Verify read-your-writes, deleted records, and replica lag.
17. Save reports, root-cause candidates, and retry/connection metrics.
18. Clean up fault/test artifacts per policy.

A passing test requires **evidence of final data state**, not just post-restart cluster status.

## 44. Hard Stop Conditions

Stop the test immediately when:

- Quorum/replication degrades past the failure budget.
- Two leaders/writers accept commits simultaneously in violation of protocol.
- Any acknowledged business write shows signs of loss.
- Duplicate charges, oversells, or invalid states appear.
- Tenant authorization or PII violations occur.
- Backups/recovery become unavailable.
- Disk usage, repair backlogs, or memory cross safety limits.
- A retry storm spills into out-of-scope tenants or workloads.
- The fault controller fails to restore the network/process by deadline.
- Operators lose control over the blast radius.

After stopping: prevent new faults, contain impact, preserve evidence, recover, and reconcile. Never erase anomalies before collecting diagnostic evidence.

## 45. Practice Scenario A — Primary Crash Right Before Commit

**Goal:** Verify atomicity and conditional integrity when the primary drops right as a write or transaction is processing.

Setup:

~~~text
Initial:
  stock(SKU-A) = 1
  no reservation R1 exists

Requests:
  K1 reserves one unit
  K2 concurrently reserves one unit
~~~

Execution:

1. Configure the exact replication/consistency settings used in production.
2. Start `K1` and `K2` with **distinct operation IDs**.
3. Inject primary step-down/crash in the window after dispatch and before commit if test seams allow.
4. Record app/driver errors and `UNKNOWN` statuses.
5. Wait for failover and reconcile against the authoritative source.
6. Retry `K1`/`K2` per the idempotency contract if needed.
7. Read stock and reservation records with matching consistency.
8. Verify invariants.

**PASS** if at most one valid reservation confirms, stock stays non-negative, zero acknowledged writes are lost, and every `UNKNOWN` is resolved or explicitly marked pending. **FAIL** if both `K1` and `K2` confirm for one unit, or a caller gets success without the promised durable effect.

Do not mark the test "failed because the API timed out" if availability SLOs permit brief timeouts while all data-safety assertions pass; conversely, do not mark it passed solely because a new leader was elected.

## 46. Practice Scenario B — Commit Complete, ACK Lost

**Goal:** Target the gap between database reality and caller response.

~~~text
T0: Send K1 create Order.
T1: DB commits K1 and stores result O1001.
T2: Fault proxy blocks response after commit.
T3: Client receives timeout.
T4: Failover selects another DB endpoint.
T5: Client retries same K1.
~~~

Measurements:

- Count of physical DB attempts vs. logical intents.
- Ledger status of `K1` in the authoritative store after failover.
- Count of Order rows/documents sharing the business intent.
- Count of payment/provider effects if part of the workflow.
- Whether the API returns `O1001` or creates `O1002`.
- Latency from timeout to stable result.

**PASS:** `K1` produces exactly one business outcome, retries keep the fingerprint unchanged, and the user receives the original result or reconcilable `PENDING` status. **FAIL:** two Orders/charges exist, or the ledger cannot determine commit status within the policy deadline.

If no fault seam intercepts the real DB ACK, an API proxy/test gateway can simulate response loss, provided you state clearly that **the test does not prove an identical storage-commit fault window**.

## 47. Practice Scenario C — Repeated Elections Under High Load

Suppose a cluster must re-elect a primary twice in a short window while the app runs at 70–90% normal capacity.

Phenomena to watch:

- Mass opening/closing of connection pools.
- Stale topology caches steering the driver to a former primary.
- Queued retries amplifying request load.
- Elevated error-budget burn even after the DB has a new leader.
- API deadlines expiring while the server finishes old work.
- Rising cache misses after reconnection.
- Background jobs competing with foreground traffic.

Procedure:

1. Record baseline offered/completed load, p99, and active connections.
2. Trigger first failover at `T0`.
3. Observe for the defined window; do not inject the second fault if safety budgets are breached.
4. Trigger second failover within approved scope.
5. Measure time-to-first-write and time-to-p99-recovery after each.
6. Track retry attempts per logical request.
7. Reconcile all ACKed/timed-out intents.
8. Wait for replica/CDC catch-up and verify health.

**PASS** is not merely "the system eventually stabilized"; it must lose zero acknowledged writes, create zero duplicates, and keep backpressure/retry budgets from cascading. If downtime breaches SLO, record an availability failure even if data correctness passed.

## 48. Practice Scenario D — Long Transactions and Multi-Page Cursors

Run a transaction or read cursor across a primary change:

~~~text
Long transaction:
  Read Order O1001.
  Update multiple related records.
  Commit after simulated delay.

Cursor:
  Page through report with stable sort key.
  Failover between page 5 and page 6.
~~~

Test questions:

- At what scope does the transaction abort or retry?
- Does the caller know the commit result or see `UNKNOWN`?
- What does the driver auto-retry, and do callbacks have side effects?
- Does the cursor stay valid after server switch?
- Can resume tokens/page keys be reused?
- Does the read snapshot preserve the same logical cut?
- Can a sort lacking a stable tie-breaker produce duplicate or missing rows?

For a reliable oracle, the harness preserves expected IDs/versions at the defined snapshot point. If the database does not support snapshot cursors across failover, **valid behavior may be failing cleanly or restarting the report**, rather than silently stitching pages from two snapshots and claiming completeness.

## 49. Practice Scenario E — Network Partition with Client on the Minority Side

A network partition splits the cluster:

~~~text
Side A: nodes N1, N2 (may have quorum)
Side B: node N3 (minority)
Client X connected to N3
Client Y connected to N1
~~~

Evaluate against engine/replication semantics:

1. Which side holds a valid leader/quorum?
2. Does `N3` grant write ACKs in violation of contract?
3. Does Client X switch endpoints or retry infinitely?
4. Are reads on `N3` stale, or blocked per policy?
5. Could an old worker still think it holds a lease?
6. When the partition heals, does data require repair/rollback?
7. Do writes acknowledged before the partition survive?
8. Do logs/audits show the ownership transition?

Never assume minority nodes reject every operation in every NoSQL store; engines vary widely in consistency options and eventual models. **Test with your real published consistency settings** and judge results against the contract.

## 50. Practice Scenario F — Worker Lease Expires While Operation Still Runs

Suppose a worker runs a shipping-fee calculation job:

~~~text
T0: Worker A gets task J, fencing token 101.
T1: A starts slow external workflow and pauses.
T2: Lease expires.
T3: Worker B receives task J, token 102.
T4: B commits final result.
T5: A resumes and attempts final result.
~~~

Test:

- Is A's downstream conditional write with token 101 rejected?
- Does B use the same job ID/idempotency key?
- Does the external provider receive a stable provider reference?
- Did an un-rollbackable external operation run twice?
- Does the job result match source version and tenant owner?
- When are queue ACKs/checkpoints recorded?
- Can an old token overwrite a newer value?

If only a Redis lock/lease exists without downstream fencing enforcement, this test catches the bug **even when the database cluster itself never fails**. That is why failover testing must include worker handoffs.

## 51. Practice Scenario G — Failover During Backups, Repairs, or Index Builds

A cluster running heavy background work has thin headroom:

- Logical backup scans consume read IOPS.
- Compaction/repair consumes disk and network.
- Index builds raise write amplification.
- CDC backfills contend with queries.
- Hot partitions sit near capacity.
- Failover cold-starts caches and triggers replica resyncs.

Scenario:

1. Run representative foreground load.
2. Start a supported, throttled background task.
3. Record baseline disk, network, CPU, and replica lag.
4. Trigger a single-member failover within permitted scope.
5. Monitor API p99, error budget, replication, and free disk.
6. Verify background job pause/resume/retry behavior.
7. Confirm backups remain unbroken and indexes stay accurate.
8. Reconcile transaction intents post-failover.
9. Abort if free space, quorum, or repair backlogs breach guardrails.

**Never try to fill the cluster disk just to "make it harder"** without an isolated recovery setup. The goal is measuring failure under realistic contention, not manufacturing unrelated outages.

## 52. Failover Experiment Report Template

~~~yaml
experimentId: failover-inflight-001
environment: isolated-staging
engine: example-nosql
topology: three-replica
scenario: drop-commit-ack-during-primary-failover
timeWindow:
  baselineStart: "T-300s"
  faultStart: "T0"
  firstNewWriteAck: "T+18s"
  stableSloRecovered: "T+31s"
workload:
  offeredOps: 12000
  acknowledgedIntents: 11600
  unknownOutcomes: 210
  businessRejections: 190
dataSafety:
  acknowledgedWritesMissing: 0
  duplicateBusinessEffects: 0
  unresolvedUnknownAfterReconcile: 0
service:
  p99MsDuringFault: 1100
  errorBudgetBurn: "measured-separately"
recovery:
  replicaLagBackToBaseline: "T+48s"
  faultCleanupVerified: true
result:
  dataCorrectness: PASS
  availability: REVIEW_AGAINST_SLO
owner: reliability-team
~~~

Values only illustrate format. A **`dataCorrectness: PASS`** run can simultaneously show **`availability: FAIL`** if SLOs were breached. Reports must retain evidence: operation IDs, commit-ledger comparisons, error classifications, telemetry, and fault markers—never just a final dashboard screenshot.

## 53. Common Misconceptions in Failover Testing

| Misconception | Why It Is Wrong | Right Approach |
|---|---|---|
| "New leader is up so test passes" | In-flight writes may remain unreconciled | Use business oracle |
| "Timeout means uncommitted" | ACK may drop after commit | `UNKNOWN` + reconciliation |
| "Retrying means sending a new ID" | Can duplicate effects | Stable intent ID/fingerprint |
| "Batches are always atomic" | Partial success occurs | Verify atomicity scope |
| "Transactions ensure caller knows commit" | Commit response can drop | Commit-outcome protocol |
| "Secondary reads are always fresh" | Replica lag | Read consistency checks |
| "Quorum works identically across NoSQL" | Engines, topologies, policies differ | Test actual consistency mode |
| "All CQL statements are idempotent" | Counters/timestamps differ | Evaluate statement and effect |
| "Managed NoSQL never sees transient errors" | Network/throttling/timeouts still occur | Client-visible fault tests |
| "Redis replication always keeps ACKed writes" | Async replica lag | Enforce durability contract |
| "Redis lock blocks stale workers" | Old worker can still run | Downstream fencing |
| "Retrying transaction callbacks is always safe" | Callback may call external providers | Isolate external effects |
| "At-least-once means zero duplicates" | Consumers can redeliver | Inbox/idempotent effects |
| "HTTP 500 means DB did not write" | DB may have committed | Ledger lookup |
| "Low p99 means high availability" | Timed-out requests may be excluded | Offered load + errors |
| "Harder chaos is always better" | Unintended blast radius | Bounded failure budget |
| "More retries boost reliability" | Retry storms | Bounded backoff/jitter |
| "Election time equals RTO" | App/clients still recovering | Time to usable service |
| "Checking record counts suffices" | Misses duplicates/side effects | Business invariants |
| "Failover reads don't affect security" | Stale permissions/deletes | Security freshness |
| "One green test suffices" | Drivers, topologies, configs change | Regression suite |

## 54. Exercise A — Last Seat and Primary Failover

Given:

~~~text
Available seats = 1
Customer A: reserve 1, operation K1
Customer B: reserve 1, operation K2
Both requests overlap.
Primary fails while operations are in flight.
Driver retries K1 after failover.
~~~

Requirements:

1. Select a conditional update/transaction protecting stock.
2. Assign distinct idempotency keys for `K1` and `K2`.
3. Distinguish sold-out conflicts from system timeouts.
4. Design fault injections before commit and after-commit/before-ACK.
5. Measure election, reconnects, retries, and API p99.
6. Build an oracle verifying non-negative stock and at most one reservation.
7. If `K1` committed before ACK loss, what must its retry return?
8. When reading from a lagging replica via `GET`, what read condition does the test need?
9. List hard stop conditions.
10. Report `PASS`/`FAIL` separately for data correctness and availability.

## 55. Exercise B — DB Failover and Payment Provider

Scenario:

~~~text
1. Order CREATED in NoSQL.
2. Payment capture request sent with provider reference P1.
3. Payment provider returns SUCCESS.
4. API crashes before recording CAPTURED.
5. Database primary fails over.
6. Client retries checkout.
~~~

Tasks:

1. Identify the business intent ID that must survive restarts.
2. Explain why retrying with payment reference `P2` causes errors.
3. State when to query the provider instead of re-invoking capture.
4. Design a state machine for `PENDING`/`CAPTURED`/`UNKNOWN`/`REFUND_PENDING`.
5. Which steps benefit from outbox/inbox patterns?
6. Specify how to reconcile external outcomes with the NoSQL ledger.
7. Test a worker crash after publish but before event checkpointing.
8. Verify real charge counts, Orders, and compensations.
9. Define the API response while provider outcome remains uncertain.
10. Design the test using a provider sandbox instead of real money.

## 56. Exercise C — Interpreting a Failover Report

Given:

| Metric | Observed |
|---|---|
| Submitted intents | 10,000 |
| HTTP 2xx | 9,400 |
| Business conflicts | 200 |
| Timeouts/5xx | 400 |
| Distinct committed intent IDs | 9,560 |
| Duplicate business effects | 4 |
| ACKed intents missing after recovery | 1 |
| Unresolved `UNKNOWN` | 20 |
| Election duration | 12 seconds |
| Time to first valid new write | 19 seconds |
| Time for p99 to return to SLO | 53 seconds |

Tasks:

1. Can you declare data correctness `PASS`?
2. Why does a 12-second election not equal 12-second user recovery?
3. Out of the 400 timeouts, how many may have committed?
4. Could the 1 missing ACKed intent be a stale read? How do you verify?
5. What should be investigated for the 4 duplicate business effects?
6. Should the 200 `409` conflicts be counted like transient errors?
7. If the SLO allows 30 seconds degraded, what does 53 seconds represent?
8. How should the 20 unresolved `UNKNOWN`s be stored, alerted on, and assigned to owners?
9. What additional metrics are needed for replica lag, retries, outbox, and payments?
10. Propose a report splitting data safety status from availability status.

**Any suspected loss of an acknowledged write or duplicate business effect is a hard blocker on data safety**, even when the cluster recovered quickly.

## 57. Self-Check Questions

1. How does primary failover differ from coordinator rerouting?
2. Why doesn't a `HEALTHY` cluster prove the API is safe?
3. Which moments produce an `UNKNOWN` commit outcome?
4. Does a timeout equal a transaction rollback?
5. How do an acknowledged write and an HTTP response differ?
6. Should an unsent request and a lost-ACK request be retried identically?
7. Does an idempotency key belong to an attempt or to a business intent?
8. What does an intent fingerprint protect against?
9. Why must the operation ledger be sufficiently durable?
10. Where can retries duplicate side effects outside the DB?
11. How do conditional writes uphold invariants?
12. Are batch APIs always all-or-nothing?
13. Do atomic transactions eliminate unknown commit outcomes?
14. How does durability differ from read visibility?
15. How can replica lag cause false 404s?
16. What routing, tokens, or consistency do read-your-writes require?
17. How do pagination cursors behave across failover?
18. Why can quorum loss make writes unavailable?
19. Which contract can lowering consistency break?
20. What risk does a paused old worker pose?
21. Where must a fencing token be verified?
22. How do driver retries differ from business retries?
23. What do bounded retries and jitter accomplish?
24. Can a circuit breaker fix already-duplicated writes?
25. How do open-loop and closed-loop load generators differ?
26. How does coordinated omission distort reported p99?
27. Which events should fault timing synchronize with?
28. What data does a test oracle need beyond HTTP responses?
29. How does acknowledged-write safety differ from general RPO?
30. How does election duration differ from time-to-usable-service?
31. How should MongoDB unknown transaction commit results be handled?
32. Does a Cassandra coordinator crash mean replicas failed to write?
33. How do LWT/CAS prevent double reservations?
34. Which client-visible faults must still be tested on managed DynamoDB?
35. Why doesn't a Redis lock replace fencing?
36. What happens when an outbox publisher dies right after publishing?
37. How do consumer dedup/inbox tables protect business effects?
38. Does DB failover roll back a payment capture?
39. How can cache failover spark a source read storm?
40. Which signals require halting a test immediately?
41. Why must post-failover reconciliation read from an authoritative source?
42. Can you prove data loss via a stale replica read?
43. Why must fault injection define cleanup and owners?
44. When must the regression test suite be re-run?
45. Why can data correctness `PASS` while SLOs `FAIL`?

## 58. Summary: Failover Must Protect Business Outcomes

**Failover tests both liveness and safety.** A cluster may elect a new primary rapidly while in-flight requests land in unknown states, driver retries trigger connection storms, replicas serve stale reads, or events and payments execute twice. Tests must cover **commit boundaries, network ACKs, client retries, replica visibility, worker leases, and side effects outside NoSQL**.

Practical workflow:

~~~text
1. Document business invariants and durability/consistency contracts.
2. Map topology, quorum, read/write modes, and failure domains.
3. Generate mixed workloads with stable intent IDs and in-flight operations.
4. Inject faults before, during, and after commit/ACK.
5. Bound blast radius, duration, load, and hard stop conditions.
6. Correlate timelines across API, driver, DB, nodes, and replicas.
7. Apply idempotency, conditional writes, and fencing at the right boundaries.
8. Test retries, connection pools, circuit breakers, and backpressure.
9. Handle UNKNOWN via durable ledgers and reconciliation.
10. Test read-your-writes, transaction atomicity, and external effects.
11. Measure election, reconnects, API SLOs, and data convergence separately.
12. Post-recovery, verify acknowledged writes, duplicates, and invariants.
13. Retain evidence and report data safety separately from availability.
14. Re-test whenever drivers, topologies, schemas, or retry policies change.
~~~

**Core principle:** *Failover is safe only when every acknowledged request preserves its contractual business outcome, uncertain requests reconcile without duplicating effects, and the service recovers within committed bounds.* The decisive proof lies in the post-recovery data state, not merely in seeing a new node come up.











