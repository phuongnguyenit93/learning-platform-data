# Defining the Fault Catalog and Permitted Test Scope

Fault and load testing for NoSQL databases does not begin by cutting the network, stopping a node, or pushing heavy traffic into the system. First, the engineering team must know **which faults need to be verified**, **what the expected impact is**, **which actions are permitted**, **on which environment and data**, and **when to stop**.

For example, a test that slows down network traffic to MongoDB may be a reasonable experiment on an isolated replica set in staging. That same action, if mistakenly pointed at a shared cluster, can disrupt services outside the test scope. A test that increases DynamoDB read traffic needs request and consumption budgets; a Redis failover test must clearly identify which data and topology could be affected.

This lesson guides you through creating a **testable fault catalog** (*fault catalog*) and a **permitted test scope** (*test scope*). The expected outcome is a plan concrete enough for implementers to know where to inject faults, what to measure, which recovery criteria to prove, and whether they have authorization to run in the selected environment.

## 1. Distinguishing Faults, Failures, Load, and Test Scope

Several concepts need to be separated clearly:

| Concept | Meaning | NoSQL Example |
|---|---|---|
| **Fault (injected fault or failure condition)** | Abnormal cause or condition that can trigger an issue | Lost connection to a node, increased latency, throughput throttling |
| **Failure (observable failed behavior)** | The system fails to meet its guarantees | Order creation request times out, wrong data version is read |
| **Load** | Level and pattern of traffic or workload | 300 reads/sec, write burst, queries concentrated on one partition |
| **Fault injection** | Actively simulating a fault to observe the system | Blocking connections in a test-environment proxy |
| **Recovery** | Returning to healthy operation after a fault | Reconnecting, replication catching up, backlog draining |
| **Blast radius** | Number of components/users/resources that could be affected | One pod, one test collection, the entire cluster |
| **Test scope** | Set of approved boundaries for a single test run | Cluster X, namespace Y, for 10 minutes, max N requests/sec |

A single fault can cause multiple symptoms. For instance, increasing network latency between the application and database can trigger client timeouts, a spike in retries, connection pool exhaustion, and ultimately prolonged API response times. Conversely, the same HTTP 503 symptom can stem from throttling, failover, pool exhaustion, or an application bug. Therefore, the catalog must record both the **intended cause to simulate** and the **observable signals and invariants to protect**.

Fault testing and load testing also differ in purpose:

- **Fault testing:** verifies detection, isolation, handling, retries, and recovery when a component behaves abnormally.
- **Load testing:** verifies latency, throughput, resource utilization, and degradation thresholds under defined workload patterns.
- **Combined fault and load testing:** verifies whether the system preserves required properties when a fault occurs while serving traffic.

Do not combine all three into a single hard-to-trace run. Typically, you should collect a baseline without faults, test individual faults, and only then combine them with an authorized load level.

## 2. Identifying the System and Data Paths to Protect

Before listing faults, map out the actual read/write flow of a feature. Take an ordering service as an example:

```mermaid
flowchart LR
    C[Client] -->|HTTP /orders| A[Order API]
    A -->|read/write| P[(products)]
    A -->|insert/update| O[(orders)]
    A -->|committed events| Q[Outbox/Queue]
    A --> M[Logs, Metrics, Traces]
    P --- D[NoSQL cluster]
    O --- D
```

In another service, components might include an API Gateway, Redis cache, MongoDB document store, DynamoDB table, CDC stream, or search service. You must identify **which component is the primary source of truth**, **which replicas may lag**, and **which paths produce side effects**.

Document at least the following:

1. **Critical operations:** key lookups, conditional writes, inserts, multi-document updates, data scans, TTL expirations, event processing.
2. **Correctness guarantees:** unique keys, no overselling inventory, no loss of acknowledged records, no duplicate event processing, no cross-tenant data leakage.
3. **Performance guarantees:** p95/p99 latency, target throughput, acceptable error rate, queue depth limits, and recovery time window.
4. **Datastore guarantees:** single-document/item atomicity, multi-document transactions if supported, read consistency, durability/write concern, replication, failover.
5. **Infrastructure dependencies:** client pools, DNS, network, storage, region/zone, quotas, and shared resources.
6. **Existing environments:** local, CI, sandbox, staging, performance test, production; who owns them, what data they hold, and whether fault injection is permitted.

You cannot properly evaluate a replica failover fault without knowing the version, topology, and connection mechanism of the cluster under test. You cannot interpret a stale read without knowing the configured consistency level.

## 3. Grouping NoSQL Faults by Source

The catalog should span multiple technical layers to avoid testing only easy-to-produce faults such as HTTP timeouts.

### 3.1. Input and Application-Layer Faults

| Category | Representative Scenario | What to Observe |
|---|---|---|
| Invalid data | Missing required field, wrong type, document size exceeding limit | Validation, consistent error response, no corrupt writes |
| Key/condition conflict | Duplicate key, CAS/version mismatch, failed conditional write | Distinguish business conflicts from transient errors |
| Duplicate retry | Client resends the same idempotency key after timeout | No duplicates created, no side effects applied twice |
| Request cancellation | Client disconnects mid-operation during a long write | Commit state is determinable or recoverable |
| Pool exhaustion | Many requests waiting concurrently for DB connections | Wait timeouts, concurrency control, no retry storm |
| Serialization/schema drift | Old and new service versions use different field structures | Read/write compatibility, informative errors, no data loss |

These scenarios can usually be verified in unit and integration tests before simulating infrastructure faults.

### 3.2. Database Faults and Consistency Behavior

| Category | Representative Scenario | Risk |
|---|---|---|
| Query/Index | Missing index, query falling back to scan, ongoing index build | High latency, CPU spike, impact on write workload |
| Throttling/Quota | Exceeding read/write capacity or rate limits | Retryable errors; growing backlog; higher cost |
| Hot key/Hot partition | Majority of requests hit the same key/partition | Part of the cluster overloads even when total load is modest |
| Replication lag | Replica falls behind primary | Stale reads; replica-read tests must uphold the consistency contract |
| Election/Failover | Primary changes or node loses connectivity | Brief disruption, retries, uncertain commit outcome |
| Transaction conflict | Multiple transactions write to shared data | Aborts/retries, increased latency, invariants must hold |
| TTL/Compaction | Batch of records expires or compaction creates resource pressure | Data disappears per policy, disk/CPU spikes |
| Capacity/Storage | Near storage quota or IOPS throttling | Slow/failed writes, increased background latency |
| Backup/Restore | Restore misses recent writes or uses wrong point in time | RPO/RTO and post-recovery consistency |

A fault may not mean the same thing across database engines. MongoDB multi-document transactions, DynamoDB conditional writes, and Redis atomic scripts have different limits and guarantees; the catalog must name the exact mechanism under test rather than using a generic "NoSQL transaction" label.

### 3.3. Network, Infrastructure, and Operational Faults

- **Connectivity:** timeouts, resets, DNS failures, connection refused, packet loss, or added latency.
- **Node/process:** an instance restarts, fails health checks, or cannot rejoin the cluster.
- **Network partition:** nodes lose connectivity to peers, or clients can reach only part of the topology.
- **AZ/region:** an availability zone suffers an outage; test only when the architecture has redundancy and the environment allows it.
- **Resources:** CPU, memory, file descriptors, connection count, or disk I/O hitting thresholds.
- **Configuration/security:** expired credentials, missing permissions, invalid TLS certificates; distinguish access denial from database unavailability.
- **External dependencies:** queues, caches, search indexes, key services, or networks to external systems failing.

This is a **menu of scenarios to consider**, not a list of operations permitted by default. Every scenario must be tied to specific authorization, risk level, and environment.

## 4. Designing a Fault Catalog Template

A useful catalog requires more than fault names. Each entry must contain enough detail for someone else to read and understand the test without guessing how to inject the fault or what to expect.

| Field | Content to Record |
|---|---|
| `id`, `name` | Stable identifier and recognizable name |
| `system / dependency` | Service, DB, collection/table/cache, and data flow |
| `fault_model` | Fault being simulated; separate root cause from symptoms |
| `preconditions` | Data, topology, indexes, workload, and initial state |
| `injection_point` | Client layer, proxy, service, node, or provider control plane |
| `method` | Simulation via fixture, stub, proxy, failpoint, or load script |
| `expected_behavior` | Retries, rollback, fallback, error response, and final state |
| `invariants` | Properties that must always hold, even during faults |
| `observability` | Logs, traces, metrics, queries/audit, and evidence |
| `allowed_environment` | Authorized environments and resources |
| `risk / blast_radius` | Impact severity and potential reach |
| `duration / limits` | Duration, request count, concurrency, data volume, cost |
| `stop_conditions` | Thresholds to abort immediately if unexpected impact is detected |
| `recovery / cleanup` | Reversal steps, recovery verification, owner |
| `owner / approval` | Responsible owner and required sign-offs |
| `evidence` | Run ID, timestamp, configuration, charts/screenshots, and outcomes |

You can use an overview table for prioritization while keeping a detailed YAML record per scenario. Separating the two keeps the catalog readable and traceable.

### 4.1. Example Catalog for an Ordering Service

Suppose the system uses MongoDB for `orders` and `products`, alongside a Redis cache. The entries below only illustrate scope; actual permissions are confirmed by the environment owners.

| ID | Fault/Scenario | Invariant or Expectation | Suggested Environment | Risk |
|---|---|---|---|---|
| F-001 | Update with stale `version` | Do not overwrite newer update | Local/CI | Low |
| F-002 | Concurrent creation of same `orderId` | Only one durable order exists | Local/CI | Low |
| F-003 | Client timeout after commit | Retry with same key creates no duplicate | Local/CI/Sandbox | Low–medium |
| F-004 | Transaction write conflict | No partial commit, proper retry | CI/Sandbox | Medium |
| F-005 | Stale replica read | Application preserves consistency contract | Isolated staging | Medium |
| F-006 | Replica node loses connectivity | Availability and recovery match topology | Approved isolated staging | High |
| F-007 | Hot key under load | Detect saturation, latency, and throttling | Performance test | Medium–high |
| F-008 | Redis cache unresponsive | Proper fallback without overloading primary DB | Sandbox/Staging | Medium |
| F-009 | Expired DB credentials | Controlled error returned, no secret leakage | CI/Sandbox | Medium |
| F-010 | Exceeding connection limits | Backpressure, pool does not hang indefinitely | Performance test | High |
| F-011 | Data loss and restore on test copy | Meets defined RPO/RTO | Isolated recovery environment | High |
| F-012 | Large data scan or missing index | Measure latency and bound query impact | Synthetic dataset, isolated staging/perf | Medium–high |

In F-011, "data loss" is created only on a copy or disposable test resource; this is never authorization to delete data in a user-facing system.

### 4.2. Example Detailed Record

```yaml
id: F-003
name: "Client timeout after order commit"
system: order-service
dependency: mongodb-orders
category: client_network_ambiguity
objective: "Retrying with the same requestId does not create a second order or decrement stock twice"
preconditions:
  - "Isolated test cluster with transaction support"
  - "orders contains synthetic data, products.available = 2"
  - "No existing record with requestId = test-req-003"
injection_point: "Adapter between API and DB, test harness only"
method: "Allow transaction to commit, then simulate dropped response"
workload:
  request_id: test-req-003
  quantity: 1
  attempts: 2
expected_behavior:
  - "Second request retrieves the already created result"
  - "Only one order is confirmed"
invariants:
  - "orders.count(requestId) == 1"
  - "available_final == available_initial - 1"
allowed_environment: [local, ci, sandbox]
blast_radius: "One test dataset, one service instance"
limits:
  duration_seconds: 60
  concurrent_clients: 2
stop_conditions:
  - "Connection detected outside approved test resource list"
  - "Modification of any data without the test- prefix"
recovery:
  - "Stop injector"
  - "Delete synthetic run data after saving evidence"
owner: "order-service-team"
evidence:
  - "run_id, logs, traces"
  - "Before and after state of orders/products"
```

The record above is a **test specification**, not executable syntax for MongoDB or a chaos tool. It must be mapped to a concrete fixture/harness and pass permission checks before running.

## 5. Establishing the Permitted Environment Scope

There is no blanket permission to "test in staging" for every fault type. The same staging environment may serve integration testing for multiple teams; stopping a database there can disrupt other teams' work. Every decision must be bound to a **specific action, specific target, and specific time window**.

### 5.1. Environment Tiers

| Environment | Typical Characteristics | Suitable Test Types | Key Limitations |
|---|---|---|---|
| **Local** | DB/container owned by one developer or test job | Invalid data, CAS conflicts, duplicate creation, proxy disconnects | Must not use production endpoints pulled from environment variables |
| **CI/Testcontainers** | Isolated resources recreated from scratch | Regressions, deterministic faults, transaction rollbacks | Runner time and quota; topology must match the feature under test |
| **Sandbox** | Dedicated resources for experiments | Throttling, network faults to test proxy, retries, synthetic data | Must not traverse services or shared DBs of other teams |
| **Staging** | Close to real operational configuration | Controlled failover, replication, end-to-end integration | Must know active teams, test schedule, and rollback capability |
| **Performance test** | Resources and datasets provisioned for load | Load, stress, soak, hot partition | Resource limits, cost, and traffic to downstream dependencies |
| **Production** | Serves real users | Passive observation, tiny synthetics, or explicitly approved experiments | No fault injection or stress by default; any change must go through formal operational procedures |

This is a **classification guide**, not automatic permission. For example, an "isolated staging" environment might still share a queue or payment service; you must inspect the data path before approving a fault.

### 5.2. Permission Matrix by Action

Policies should state **allowed**, **requires additional approval**, or **not permitted in current scope**. Example for a learning project:

| Action | Isolated Local/CI | Isolated Sandbox | Shared Staging | Production |
|---|---|---|---|---|
| Inject fault in mock/client adapter | Allowed | Allowed if scoped to test service | Requires approval | Disallowed by default |
| Send duplicate requests on synthetic data | Allowed | Allowed within quota | Requires tenant/dataset confirmation | Disallowed by default |
| Increase load up to approved limit | Within machine quota | Within sandbox quota | Requires approval and coordination | Disallowed by default |
| Add network latency to DB endpoint | Allowed in isolated topology | Allowed when full network path is isolated | Requires approval and blast radius cap | Disallowed by default |
| Kill/restart database node | Allowed for disposable nodes | Only on dedicated cluster with permission | Usually needs a separate operational plan | Disallowed by default |
| Alter indexes, TTL, or cluster config | Allowed on test data | Requires rollback plan | Requires approval | Disallowed by default |
| Delete data or simulate storage corruption | Disposable data only | Isolated restore copy only | Disallowed by default | Disallowed by default |

"Allowed" in this example table means *eligible for authorization within dedicated test resources*. It does not replace actual access controls, operational policies, or environment owner sign-off.

### 5.3. Defining Scope as an Execution Contract

Each test run must lock down all six dimensions:

1. **Target:** permitted project/account, cluster ID, endpoint, namespace, collection/table, cache, and service instance.
2. **Data:** tenant/test prefix, record count, synthetic data or masked copy; whether writes/deletes are allowed.
3. **Actions:** fault type, injector tool, restart permissions, config change permissions, whether load increase is allowed.
4. **Budget:** concurrency, QPS/RPS, duration, CPU/memory, service quotas, cost cap if cloud-hosted.
5. **Schedule/ownership:** execution window, environment owner, active observer, and alert channel.
6. **Stop/recovery:** abort triggers, how to disable the injector, rollback, cleanup deadline, post-recovery acceptance criteria.

A connection string like `mongodb://localhost` or an `APP_ENV=staging` variable is **not enough** to prove a safe target: port forwarding and DNS aliases can point it to another cluster. When supported by the platform, verify the actual cluster/account identity, database, and namespace before executing.

## 6. Setting Impact Limits and Stop Conditions

Test scope must be enforced by technical controls, not just written documentation.

### 6.1. Safeguards to Include

- **Resource allowlist:** connect only to verified cluster/account/database targets; block anything off-list.
- **Test data tagging:** use a `test-<runId>` prefix, test tenant, or isolated database/collection; never use real user data.
- **Least-privilege accounts:** dedicated test credentials; never grant cluster-wide admin rights when only writing to one collection.
- **Rate limiter:** cap generator RPS and concurrency; prevent retries from multiplying traffic beyond limits.
- **Auto-expiration:** timeouts on injectors and deadlines on tests; faults are removed when the run completes or aborts.
- **Dependency isolation:** block or stub external email/payment/event consumers if out of scope.
- **One variable at a time:** measure baseline first, enable only the registered fault, then measure recovery.
- **Traceability:** attach `runId` to logs, traces, dataset names, and workload labels.

Stopping a load generator is not enough if a queue has already accumulated thousands of retry tasks. Stop conditions must account for *aftereffects once the injector turns off*, such as growing backlogs or ongoing retry loops.

### 6.2. Illustrative Stop Thresholds

Actual thresholds must derive from SLOs, budgets, and environment stability. A test contract may specify:

| Signal | Example Stop Rule |
|---|---|
| Target | Observed cluster/namespace differs from allowlist |
| Data | Modifications occur outside the dataset tagged with `runId` |
| Health | Error rate exceeds approved threshold over a sustained window |
| Performance | p99 latency exceeds protective threshold across consecutive windows |
| Capacity | Free disk, memory, CPU, or connection count breaches risk threshold |
| Queue/retries | Backlog or retries keep growing after input load stops |
| Staffing | Active observer drops off during the run |
| Time | Authorized duration or window expires |

Avoid setting a naive "error rate > 0 -> abort" rule for a test that intentionally induces timeouts; distinguish **expected errors in the test cohort** from **errors spilling into non-test traffic**. An error counts as "expected" only if defined beforehand, bounded, and paired with clear recovery metrics.

## 7. Choosing Fault Injection Methods by Safety Level

Prefer the simulation closest to your hypothesis within the smallest scope sufficient to yield evidence:

| Injection Method | Best For | Limitations |
|---|---|---|
| **Controlled stub/mock** | Error responses, retry policies, application-side timeouts | Does not prove real driver/cluster behavior |
| **Integration test on isolated DB** | Unique indexes, CAS, transactions, schema/index behavior | Requires topology matching production |
| **Network proxy scoped to test process** | Latency, packet loss, resets, disconnects | Must verify no impact on other processes |
| **Adapter-level simulated throttling** | Backoff, circuit breakers, admission control | Does not simulate all provider-side causes |
| **Quota/capacity test on isolated env** | Hot partitions, pool exhaustion, load limits | Carries cost and saturation risk |
| **Failover on isolated replica set** | Primary election detection and connection handling | Higher risk; needs rollback/cleanup conditions |
| **Restore drill from a backup copy** | RPO/RTO, backup usability | Must isolate write paths and real namespaces |

For MongoDB, testing multi-document transactions requires a topology that supports transactions. For DynamoDB, throughput and throttling errors depend on capacity mode, quotas, and partition characteristics; verify the test table's settings. For Redis, losing a cache differs from losing a primary data store: a cache can be rebuilt, whereas primary-store Redis requires testing persistence and replication.

Do not equate adapter-level fault simulation with proof that a cluster survives failover. Label each method accurately in the catalog so readers understand the strength of the evidence.

## 8. Machine-Readable Scope Configuration

An example configuration for a test runner:

```yaml
scope_version: 1
run_id: "nosql-fault-2026-001"
environment: "sandbox"
target:
  provider: "self-managed"
  cluster_id: "mongodb-sandbox-orders-01"
  database: "orders_fault_test"
  collections: ["orders_test", "products_test"]
  required_resource_tags:
    purpose: "fault-test"
    owner: "order-service-team"
data:
  kind: "synthetic"
  namespace_prefix: "test-nosql-fault-2026-001-"
  max_documents: 10000
permissions:
  allowed_scenarios: ["F-001", "F-002", "F-003", "F-004"]
  allowed_actions: ["insert", "find", "update", "transaction"]
  destructive_cluster_operations: false
limits:
  max_duration_seconds: 600
  max_clients: 8
  max_requests_per_second: 20
  retry_max_attempts: 3
  retry_backoff_ms: 100
observability:
  run_id_label: "nosql-fault-2026-001"
  metrics: ["request_latency", "error_rate", "db_connections",
            "db_retries", "db_conflicts"]
abort:
  on_target_mismatch: true
  on_out_of_scope_write: true
  on_unexpected_dependency_error: true
recovery:
  stop_injector: true
  verify_invariants: true
  cleanup_test_namespace: true
```

**These numbers are illustrative only**, not safe load limits for every cluster. This configuration is an input to the test harness and does not grant access by itself. Validating approvers, accounts, resource tags, and actual targets must be enforced by the team's operational controls.

A simple Java guard can refuse execution if the scope is missing or invalid. Example:

```java
import java.util.Set;

public final class FaultRunGuard {
    private static final Set<String> NON_PROD = Set.of("local", "ci", "sandbox");

    private FaultRunGuard() {}

    public static void assertAllowed(
            String environment,
            String actualClusterId,
            String approvedClusterId,
            String database,
            String runId,
            boolean syntheticData) {

        if (!NON_PROD.contains(environment)) {
            throw new IllegalStateException("Environment is not permitted");
        }
        if (actualClusterId == null || approvedClusterId == null
                || !actualClusterId.equals(approvedClusterId)) {
            throw new IllegalStateException("Cluster is outside permitted scope");
        }
        if (database == null || !database.endsWith("_fault_test")) {
            throw new IllegalStateException("Database is not a test namespace");
        }
        if (runId == null || !runId.startsWith("nosql-fault-")) {
            throw new IllegalStateException("Missing test runId");
        }
        if (!syntheticData) {
            throw new IllegalStateException("Only synthetic data is allowed");
        }
    }
}
```

`actualClusterId` must come from a trustworthy environment-provided source, not simply be copied from `approvedClusterId` in the same config file. This is an **additional safeguard**: it does not replace real resource permissions, network policies, IAM boundaries, or operational approvals.

A proper test runner validates scope **before opening a connection to the target and before generating any traffic**, and continues checking the target/namespace during execution where possible.

## 9. Preparing Metrics and Acceptance Criteria for Each Fault

A catalog delivers no value if a test concludes with only "the service is still running."

### 9.1. Steady-State Metrics

Before injecting a fault, observe over a representative window:

- **Client/API side:** request rate, `2xx/4xx/5xx` ratios, timeouts, p50/p95/p99 latency, in-flight requests.
- **Driver:** connection pool in use/waiting, connection creation timeouts, retry count, routing/selection errors.
- **Database:** read/write throughput, CPU, memory, I/O, free disk, connection count, locks/conflicts, cache hit rate, replication lag, throttling.
- **Queues/dependencies:** queue depth, processing time, retry queue, duplicate message count if applicable.
- **Data:** order count, unique request IDs, inventory levels, and business invariants.

Latency and error rates must be examined across **time-bucketed windows**; averaging across the entire run can hide an error spike during a 20-second failover.

### 9.2. Defining Verifiable Expected Behavior

Example for F-003:

```text
Before fault:
  products.available = 2
  orders has no requestId "test-req-003"

Fault action:
  order creation + inventory decrement transaction commits successfully
  but simulated client never receives the response

Afterward:
  client retries with the exact same requestId and payload

Assert:
  order count for requestId == 1
  products.available == 1
  retry returns the result from the existing order
  no payment/shipping event is emitted twice
```

Example for a sandbox connection latency fault:

```text
Before fault:
  p95 latency, error rate, and connection count are stable

Fault action:
  proxy dedicated to test service adds latency for 60 seconds

During fault:
  requests exceeding deadline time out cleanly
  retries are bounded and do not open unbounded connections

After injector stops:
  latency and error rate return to accepted baseline thresholds
  no backlog continues growing indefinitely
  data state still satisfies invariants
```

Set measurable thresholds before running—such as "p95 returns below the SLO threshold within 2 minutes after the fault ends"—if that is the team's agreed target. Do not adjust thresholds after seeing results just to turn a failure into a "pass."

## 10. Fault and Load Execution Plan Template

A run should follow a clear sequence:

```mermaid
flowchart TD
    A[Select fault from catalog] --> B[Verify target, permissions, and scope]
    B --> C{Within scope?}
    C -->|No| X[Do not run; notify environment owner]
    C -->|Yes| D[Prepare synthetic data and observability]
    D --> E[Measure baseline at approved load]
    E --> F[Enable fault for bounded duration]
    F --> G{Stop condition breached?}
    G -->|Yes| H[Abort and recover]
    G -->|No| I[Disable fault on schedule]
    I --> J[Monitor recovery]
    H --> J
    J --> K[Verify invariants, save evidence]
    K --> L[Clean up test data and resources]
```

### 10.1. Example Session in an Isolated Sandbox

| Phase | Activity | Data to Record |
|---|---|---|
| Preflight | Verify cluster ID, environment tags, permissions, namespace, catalog entry, and stop switch | Approved scope; config snapshot |
| Warm-up | Run light load to stabilize client pools and caches | Warm-up timestamps |
| Baseline | Hold approved load with no fault injected | p95/p99, error rate, DB metrics |
| Injection | Enable only fault F-xxx with time limit | Injection start/end, injector logs |
| Recovery | Turn off injector, continue observing until deadline | Recovery timestamp, backlog, replication lag |
| Validation | Check invariants and request outcomes | Before/after data diff, logs/traces |
| Cleanup | Remove test config, delete synthetic data, verify resource health | Cleanup record and final state |

For load tests, also specify read/write ratio, key distribution, payload size, concurrency, rate, ramp-up profile, duration, and data state distribution. For example, "100 RPS" is underspecified if 99% of requests hit one partition versus spreading evenly across 1 million keys.

### 10.2. Three Testing Tiers in Logical Order

**Tier 1 — Correctness on small data:** validation errors, duplicate keys, CAS conflicts, transaction aborts, simulated retries and timeouts. Prioritize deterministic tests in local/CI.

**Tier 2 — Resilience on isolated components:** network latency, throttling, replica lag, proxy restarts, bounded connection pool exhaustion. Requires an isolated sandbox/staging environment and baseline observability.

**Tier 3 — Capacity and infrastructure recovery:** hot partitions, soak tests, failover, backup/restore, and faults combined with high load. Use only appropriate environments, datasets, quotas, and owners; recovery time and cost budgets must be explicit.

Not every system must execute all three tiers immediately. Prioritization follows business risk, incident history, and test-environment maturity.

## 11. Recording Results and Reproducibility

After each run, save a structured record:

```yaml
run_id: "nosql-fault-2026-001"
catalog_id: "F-003"
scope_revision: "scope-v1"
environment: "sandbox"
target_cluster_id: "mongodb-sandbox-orders-01"
started_at: "2026-11-14T10:00:00Z"
ended_at: "2026-11-14T10:02:00Z"
workload:
  requests: 2
  concurrent_clients: 1
injection:
  type: "drop_response_after_commit"
  duration_seconds: 1
observed:
  request_retries: 1
  committed_orders: 1
  stock_delta: -1
assertions:
  unique_request_id: "PASS"
  no_duplicate_stock_decrement: "PASS"
  recovery_within_scope: "PASS"
cleanup: "DONE"
evidence:
  logs: "artifact://example/logs"
  metrics: "artifact://example/metrics"
notes: "Illustrative data; replace with actual artifact paths"
```

When a failure occurs, state clearly **which criterion the test failed on**: SLO breach, invariant violation, blast-radius abort, or insufficient runner evidence. A run aborted due to a target mismatch proves the safeguard works, not that the database is fault-tolerant.

Results should capture application version, driver version, DB version, topology, dataset seed, and retry/timeout settings. A bug triggered only by hot partitions and write conflicts can vanish if re-run with a different key distribution.

## 12. Common Pitfalls to Avoid

| Pitfall | Why It Is Dangerous | Right Approach |
|---|---|---|
| Having credentials means chaos testing is allowed | Technical access is not approval to cause disruption | Confirm scope for each specific action and target |
| Labeled `staging`, so it must be completely safe | Staging may share real dependencies | Verify endpoints, accounts, queues, tenants, and blast radius |
| Turning on a chaos tool tests every failure mode | An injector only proves a fault was generated one specific way | Tie each case to a hypothesis, expected behavior, and evidence |
| Testing only HTTP 500 errors | Misses write conflicts, stale reads, duplicate keys, ambiguous commits | Cover driver, DB, network, replication, and business-layer faults |
| Load test specified as a single RPS number | Hides hot partitions and read/write ratio differences | Record workload mix, key distribution, payload, and duration |
| Response timeout means the DB did not write | Commit may have succeeded while the response was lost | Use idempotency keys and verify persisted state |
| Stopping the injector means recovery is done | Retry queues, caches, and replication may still be catching up | Measure until steady state returns and verify invariants |
| Using real data to "look like production" | Privacy risk and out-of-scope impact | Use synthetic data or properly sanitized copies |
| Allowing tests to run without time limits | Bugs or generators can keep pushing load indefinitely | Set deadlines, concurrency caps, and stop triggers |
| Recording only PASS/FAIL | Impossible to trace root cause or run history | Store config, timestamps, metrics, traces, and DB state |

## 13. Hands-On Exercise: Defining a Catalog and Scope for a NoSQL Service

**Context:** A shopping cart API uses Redis as a cache and MongoDB as the primary data store. The API exposes `GET /carts/{id}`, `POST /carts/{id}/items`, and `DELETE /carts/{id}/items/{itemId}`. The service must prevent lost cart updates, handle retries, and keep serving data when the cache fails.

**Tasks:**

1. Diagram the request flow from the API through the cache and datastore; indicate which operations must read the primary store and which may accept stale cache reads.
2. List at least **eight faults** across at least four layers: input/application, driver/database, network/infrastructure, and load.
3. For each fault, create a record with `id`, cause, preconditions, injection method, invariants, observed metrics, blast radius, environment, limits, and cleanup.
4. Choose two faults testable in local/CI and one fault for sandbox. Write an illustrative permission matrix per action and explain why high blast-radius faults are excluded from the current scope.
5. Pick one post-write timeout fault and one unresponsive cache fault. Describe the expected cart state, retries, fallback behavior, and signals indicating recovery.
6. Write a `scope.yml` similar to the example above with the test target, synthetic dataset, time limit, and stop conditions.
7. Prepare a run report template: baseline, injection timestamps, request outcomes, final MongoDB state, and cleanup status.

**Example acceptance criteria:** If two requests concurrently update a cart using a stale version, the system must enforce the designed conflict-control policy; if Redis is disconnected within the sandbox scope, MongoDB remains the authoritative source of truth and the system falls back only within allowed load limits; once the test ends, no injectors remain active and no test data exists outside the namespace.

The core goal of this exercise is that the operator can answer four questions with concrete evidence: *what fault are we injecting, on which resource, what must the system preserve, and how do we know all effects have ended?* A fault catalog and test scope that clearly answer these four questions form the foundation for repeatable, analyzable, and safe NoSQL fault and load testing.
