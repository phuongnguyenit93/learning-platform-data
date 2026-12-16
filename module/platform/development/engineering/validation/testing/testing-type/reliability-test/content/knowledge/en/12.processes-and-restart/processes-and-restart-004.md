# Startup Duration, Readiness, and Traffic Admission Timing

*Chapter: Processes and Restart*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, reliability testing must verify that a service can restart, recover necessary state, and admit traffic only when conditions for safe serving are met. A process may already be running yet still be unable to handle requests correctly: configuration has not loaded, secrets are unavailable, connection pools have not established connections, the database has not recovered, caches are cold, consumers have not restored checkpoints, or in-memory data is inconsistent with durable sources.

Therefore, distinguish **startup duration**, **readiness**, and **traffic admission timing**. Startup describes the process from when the process is created until required initialization steps complete. Readiness is the signal indicating an instance can receive a specific class of traffic per policy. Traffic admission timing is when the load balancer, gateway, service discovery, or broker actually begins sending work to the instance. These three milestones are related but not identical.

When a process restarts, tests must also verify remaining state and consistency: checkpoints, leases, locks, message offsets, in-flight transactions, caches, local files, and committed data restored per exact semantics. An instance should not report ready merely because the process is alive or a port is open. It must prove that critical serving conditions are satisfied and it can sustain the admitted load.

This lesson guides how to measure startup, design readiness gates, coordinate dependencies, recover state after restart, admit traffic incrementally, and test scenarios such as slow startup, readiness flapping, restart loops, and inconsistent recovery.

## 1. Distinguishing Startup, Readiness, and Traffic Admission

### 1.1. Startup

Startup is the sequence of activities bringing a process from not running to having completed mandatory initialization steps. Depending on architecture, this sequence may include:

- Loading binaries, runtime, and libraries.
- Reading configuration and verifying versions.
- Fetching secrets, tokens, or certificates.
- Initializing logging, metrics, and tracing.
- Establishing DNS, networking, and service discovery.
- Creating connection pools to databases or brokers.
- Checking schemas and compatibility.
- Recovering checkpoints or durable state.
- Loading caches or reference data.
- Registering consumers, schedulers, or workers.
- Running self-checks and business probes.

Not every step must finish before the process begins listening on a port. Some applications open management endpoints early so orchestrators can observe startup; business endpoints may still remain unready.

### 1.2. Readiness

Readiness is the state indicating an instance can accept work within a defined scope. Readiness may depend on:

- Valid mandatory configuration.
- Valid identity and credentials.
- Reachable hard dependencies.
- Database in the right role and capable of executing required operations.
- Schema compatible with the running build.
- State recovery completed up to the required checkpoint.
- Worker pools and connection pools meeting minimum thresholds.
- Queues/consumers able to process safely.
- Critical data invariants verified.
- Instance having remaining capacity to accept additional traffic.

Readiness should reflect real serving capability. A service may be ready for a health endpoint but not yet ready for payment flows; if the architecture supports multiple traffic classes, separate gates per function or opening routes only when required dependencies pass may be necessary.

### 1.3. Traffic Admission

Traffic admission is the decision to include the instance in the target pool receiving work. It may be controlled by a load balancer, ingress, gateway, service mesh, scheduler, or broker.

An instance may already report ready without traffic arriving yet because the endpoint is not registered, load balancer health checks have not finished, DNS or service discovery has not updated, traffic policy has not opened, canary/ramp-up has not reached that instance, or the broker has not assigned partitions / the consumer group has not rebalanced.

Conversely, traffic can arrive too early if the system does not tie admission to readiness or health state. Tests must observe both readiness signals and the exact time requests actually arrive.

### 1.4. Milestones to Record

| Milestone | Meaning |
|---|---|
| T0 | Process created or container starts running |
| T1 | Runtime and minimal configuration loaded |
| T2 | Hard dependencies connected successfully |
| T3 | State/checkpoint recovery completed |
| T4 | Startup checks completed |
| T5 | Readiness transitions to true |
| T6 | Endpoint registered in routing/service discovery |
| T7 | First traffic sent to instance |
| T8 | Instance reaches target load and stable SLIs |

We can define:
- **startup_duration = T4 - T0**
- **readiness_duration = T5 - T0**
- **admission_delay = T7 - T5**
- **time_to_first_success = timestamp of first successful business probe - T0**
- **time_to_stable_service = T8 - T0**

Exact definitions must be consistent across dashboards, runbooks, and tests. Do not compare two startup numbers if one measures until process running while the other measures until a business probe succeeds.

## 2. Process Lifecycle and Startup States

### 2.1. Basic State Machine

A process can be modeled with the following states:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Initializing
    Initializing --> RecoveringState
    RecoveringState --> CheckingDependencies
    CheckingDependencies --> Ready
    CheckingDependencies --> Degraded
    Degraded --> Ready
    Ready --> Serving
    Serving --> Draining
    Draining --> Stopped
    Initializing --> Failed
    RecoveringState --> Failed
    CheckingDependencies --> Failed
    Failed --> Restarting
    Restarting --> Initializing
    Stopped --> [*]
~~~

This is a conceptual model. A specific runtime may use different state names, yet still must separate process lifecycle, application readiness, and traffic routing.

### 2.2. Initialization

During initialization, the application loads config and creates internal components. Common errors include:

- Missing config fields or mismatched version.
- Inaccessible secrets.
- Invalid certificate chains or hostnames.
- Unresolvable dependency endpoints.
- Connection pool opening too many connections simultaneously.
- Incompatible schema migrations.
- Insufficient thread/worker pool capacity.
- Leftover local state or temporary files from a previous run.

Configuration or invalid-data errors usually cannot self-heal via infinite retries. Classify transient versus permanent errors, cap retry durations, and log explicit startup failure reasons.

### 2.3. State Recovery

After a process restart, the application may need to recover state from durable sources:

- Consumer or batch checkpoints.
- Message offsets and acknowledgement state.
- Leases or leader ownership.
- In-flight transactions or indeterminate outcomes.
- Local write-ahead logs or journals.
- Cache snapshots and versions.
- Temporary files or interrupted uploads.
- Job schedules and execution history.
- Idempotency/inbox/outbox records.

Do not load old state blindly. Each state item needs a version, owner, timestamp, and compatibility rules. If a checkpoint mismatches committed data, the service may skip events or reprocess duplicates.

### 2.4. Dependency Checks

Dependency checks should focus on conditions the instance needs to serve. A successful TCP connect does not prove the database can read/write; a successful DNS lookup does not prove certificates are valid; a successful broker connection does not prove the consumer has permissions to join a group or publish to a topic.

Checks can be divided into:
- Connectivity: are the endpoint and network path reachable?
- Authentication: are identity/credentials valid?
- Authorization: does the principal hold required permissions?
- Capability: do minimal operations needed by the service work?
- Consistency: is the dependency in the right role, epoch, or recovery point?
- Capacity: do the dependency and instance have capacity to take load?

Do not turn readiness into a continuous stream of heavy queries. Use lightweight probes with timeouts and short caching where appropriate; deeper checks can run during recovery validation before opening traffic.

## 3. Startup Probes, Liveness, and Readiness

Many orchestration platforms offer probes with distinct purposes. Exact names and semantics vary by platform, but general principles apply.

| Probe | Question | When Failing |
|---|---|---|
| Startup | Has the application completed initialization so other probes can be evaluated? | May continue waiting within budget or restart upon exceeding threshold |
| Liveness | Is the process still making progress and not hung per criteria? | Runtime may restart the instance |
| Readiness | Can the instance accept traffic within this scope? | Remove instance from traffic, keep process running to recover |

### 3.1. Startup Probe

Startup probes are useful when an application needs long startup times or state recovery. If liveness starts checking too early, the runtime may repeatedly restart the process before it gets a chance to finish recovery.

A startup probe should:
- Have timeouts and failure budgets matching measured startup durations.
- Succeed only when essential initialization steps finish.
- Avoid depending on optional dependencies if the service can start in degraded mode.
- Distinguish permanent configuration errors from transient dependency failures.
- Explicitly log reasons for incomplete startup.

Do not set an infinite budget. If startup exceeds thresholds, alert or fail in a controlled way to avoid hanging processes indefinitely.

### 3.2. Liveness Probe

Liveness detects processes that are no longer progressing or have entered a state requiring restart. It should not fail solely because an external dependency is temporarily slow, if restarting the process does not fix it and adds extra load to the dependency.

For example, a 30-second database pause does not necessarily mean the API process is deadlocked. Readiness can flip to false during that window while liveness stays true to prevent a restart storm.

Liveness should inspect meaningful internal indicators such as event loop/worker progress, deadlocks, or unrecoverable runtime state. Avoid heavy probes or deep cascades across multiple dependencies.

### 3.3. Readiness Probe

Readiness should reflect the ability to safely receive traffic. When a hard dependency drops, the instance can turn not ready and be removed from traffic; the process stays alive to retry the dependency and recover.

A good readiness check needs:
- Short, stable timeouts.
- Negligible load imposed on dependencies.
- Insulation from optional dependencies not needed for the active flow.
- Transition to true only after state recovery and compatibility checks.
- Hysteresis or thresholds to avoid flapping.
- Validation against real requests, not just a status endpoint.

### 3.4. Probes Do Not Replace Business Validation

A health/ready endpoint returning 200 may only prove certain technical preconditions. It does not automatically prove order creation, data writes, or event publishing work properly.

Combine:
- Lightweight technical probes.
- Synthetic transactions with test data.
- Assertions on data state.
- SLI metrics and error rates.
- Dependency role and replication position checks.
- Verification of real traffic after admission.

## 4. Designing Readiness Gates by Dependency

### 4.1. Classifying Dependencies

Not every dependency must be ready before an instance receives every class of traffic.

| Dependency Type | Example | Readiness Policy |
|---|---|---|
| Hard dependency | Primary database for write paths | Not ready for write traffic if unreachable |
| Conditional dependency | Payment provider needed only for payments | Can open read paths, keep payment paths degraded |
| Optional dependency | Search index for advanced search pages | Can serve other features if degraded mode is defined |
| Operational dependency | Metrics/log collector | Needs minimal observability; does not necessarily block all requests |
| Recovery dependency | Checkpoint store, KMS, or backup catalog during recovery | Must pass before completing state recovery |

Readiness can be split by route or capability. If only a single boolean readiness exists for the entire service, choose a clear policy and avoid placing non-essential dependencies in the gate where they unnecessarily strip service availability.

### 4.2. Dependency Graph and Readiness

Example:

~~~mermaid
flowchart TD
    A["Process created"] --> B["Config and identity loaded"]
    B --> C["Network and DNS ready"]
    C --> D["Database role and schema verified"]
    C --> E["Broker connectivity verified"]
    D --> F["Durable state reconciled"]
    E --> F
    F --> G["Worker and connection pools ready"]
    G --> H["Business self-check"]
    H --> I["Readiness true"]
    I --> J["Endpoint registration"]
    J --> K["Traffic admission"]
    K --> L["Stable SLI"]
~~~

Independent branches can run in parallel. However, state reconciliation may require both database and broker; business self-checks must wait for those steps.

### 4.3. Gates Need Explicit Timeouts and Outcomes

Each gate should define:
- Input preconditions.
- Probe or verification operation.
- Timeout.
- Retry policy.
- Success threshold.
- Error classification.
- Failure action.
- Recorded evidence.

For example, database readiness may require connecting to the right primary, authenticating successfully, and reading a check record. Do not run migrations or write business data on every probe invocation.

### 4.4. Degraded Readiness

Some services can operate in degraded mode. For example, a read API uses the database without calling search; product pages serve cache while the search index rebuilds; a consumer pauses new message intake while the read API remains up; payment routes are locked while non-payment checkouts remain allowed.

Degraded modes must be designed and published. Do not advertise full readiness if a critical capability cannot execute. Use route-level admission, feature flags, or distinct statuses for precise control.

## 5. Recovering Remaining State After Process Restart

### 5.1. Distinguishing Durable State and Ephemeral State

**Durable state** is stored where it can be recovered across process restarts, such as databases, durable logs, object stores, or broker checkpoints.

**Ephemeral state** exists only in memory or local temporary storage, such as:
- Unbacked caches.
- In-flight request contexts.
- Worker-local queues.
- In-memory locks.
- Connection state.
- Uncommitted temporary files.
- Timers or scheduled callbacks.
- Session caches.

After restart, ephemeral state is typically lost. The application must determine which state can be regenerated, which must be durably persisted, and which must be treated as unknown.

### 5.2. State Inventory

Before writing readiness gates, create an inventory:

| State | Authoritative Source | Restart Behavior | Pre-Traffic Gate |
|---|---|---|---|
| Database records | Database primary | Preserved per durability | Schema and invariants pass |
| Consumer offsets | Broker/checkpoint store | Resume from valid offset | Offset/owner verified |
| In-flight messages | Broker and inbox | Redelivery or continuation | Dedup ready |
| Leases/leaders | Coordination store | Reacquire with fencing | Exclusive ownership |
| Cache | Cache or authoritative source | Warm-up or rebuild | Do not serve stale snapshots |
| Local temp files | Local filesystem | Delete, resume, or reconcile | No dangling files corrupting data |
| Connection pool | Runtime | Recreate connections | New connections use valid credentials |
| Scheduled jobs | Durable job store | Calculate missed schedules | No duplicate execution |
| Idempotency records | Database | Preserve keys and results | Safe retries |

### 5.3. Recovering Checkpoints and Offsets

Consumers or batch workers typically store checkpoints to track progress. Distinguish:
- Message received.
- Message in processing.
- Business effect committed.
- Acknowledgement/offset committed.
- Message eligible for redelivery.

If business effects commit without saving the offset, the message may be reprocessed. The consumer needs an inbox/dedup or idempotent business operations. If the offset commits before the business effect, a process crash can lose the message.

Consumer readiness must verify checkpoints, group ownership, and safe redelivery handling before accepting partitions or messages.

### 5.4. Leases, Locks, and Leader Ownership

A process may die while holding a lease or lock. After restart:
- The old lease may still be valid for a period.
- The new worker may not yet be permitted to take over.
- An old worker may still be running on another host even though the local process restarted.
- Two workers may both believe they own the task if fencing is absent.

Use lease expiries, epochs/versions, or fencing tokens to establish the current owner. Before exclusive worker readiness flips to true, verify valid ownership and ensure old workers cannot commit with stale tokens.

### 5.5. Caches and Derived Data

Caches may be empty after restart or hold stale data if snapshotted. Determine:
- Can the cache rebuild from the source of truth?
- What is the cache's version/watermark?
- Are TTLs and invalidation events restored?
- Does warm-up place heavy load on the database?
- Can stale data be served in degraded mode?
- While the cache rebuilds, are requests rate-limited on admission?

Do not treat a warm cache as mandatory for every API. However, if a cache holds data affecting correctness or authorization, verify version and freshness before use.

### 5.6. Indeterminate Transaction Outcomes

A process may restart after sending a commit command but before receiving acknowledgement. The transaction may have committed or rolled back. Do not automatically treat it as failed.

Use transaction IDs, idempotency keys, or business references to query status. If retrying is required, preserve the same key. Readiness for workers handling pending transactions must wait for reconciliation or apply idempotent mechanisms before taking new workload.

## 6. Verifying Post-Restart Consistency

### 6.1. Defining Invariants

An invariant is a condition that must hold after the process restarts. Examples:
- No acknowledged writes lost beyond RPO.
- One operation ID does not produce multiple business effects.
- Consumer offsets do not advance past committed data.
- Lease ownership has only one valid epoch.
- Cache versions are never newer than authoritative sources unless verified.
- Completed jobs do not rerun outside semantics.
- Temporary upload files are not published as completed files.
- Balances and aggregate relationships uphold business rules.

Invariants must be expressed as queries, assertions, or business probes that can run automatically.

### 6.2. Comparing Pre- and Post-Restart State

Capture a pre-restart inventory:
- Transaction IDs and commit states.
- Business keys and record counts per partition.
- Message IDs, offsets, and checkpoints.
- Job IDs and execution statuses.
- Leases/epochs.
- Cache generations/versions.
- File/object manifests and checksums.
- Queue depth and oldest message age.

After restart, collect the same data and reconcile by key. Total record counts may match even if one record was lost and another duplicated; hence check IDs, contents, and relationships.

### 6.3. Read-After-Restart Checks

Run business probes:
- Read records committed immediately before restart.
- Read records at checkpoint boundaries.
- Resend operations with prior outcomes using the same idempotency key.
- Reprocess potentially redeliverable messages.
- Query data through replicas if the service uses read replicas.
- Verify objects referenced in the database.
- Verify permissions and tenant boundaries.

If the system uses eventual consistency, define a bounded convergence window. Do not require every projection to sync instantaneously if the contract permits lag; however, prove that lag decreases and no events are dropped.

### 6.4. Reconciliation Before Reporting Ready

Some reconciliation can run before traffic; some can continue after partially opening traffic. Classify:
- **Blocking reconciliation:** must complete before operations at risk of corrupting data.
- **Background reconciliation:** can run concurrently if data is protected and degraded mode allows it.
- **Post-recovery audit:** full verification after the service is restored.

If reconciliation detects discrepancies, the readiness policy must know which capabilities to lock. Do not open write paths when transaction outcomes or ownership are unclear.

## 7. Readiness and Traffic Admission Timing After Restart

### 7.1. Routing Lifecycle

A typical admission flow:

~~~mermaid
sequenceDiagram
    participant P as Process
    participant R as Readiness controller
    participant D as Service discovery / Load balancer
    participant C as Client
    P->>P: Initialize and recover state
    P->>R: Readiness=false
    P->>P: Verify hard dependencies and invariants
    P->>R: Readiness=true
    R->>D: Publish healthy endpoint
    D->>D: Apply health and routing policy
    C->>D: Send request
    D->>P: Route request
    P-->>C: Business response
~~~

The delay between readiness becoming true and first traffic depends on propagation mechanisms. Measure it separately to detect delays or stale endpoints.

### 7.2. Avoiding Premature Traffic

Common mistakes:
- Port opens before dependencies are ready.
- Readiness returns true immediately after process creation.
- Load balancer caches old healthy endpoints.
- DNS TTL causes clients to keep sending to unready instances.
- Gateway ignores readiness state.
- Worker pulls messages before checkpoint recovery finishes.
- Scheduler runs jobs before leader ownership is verified.

Tests must verify the real traffic path, not just direct calls to the readiness endpoint.

### 7.3. Avoiding Unnecessary Admission Delays

Overly conservative readiness can prolong outages even when the service can already serve some functions. For instance, an optional cache is still cold while the database read API can already function.

To reduce duration:
- Separate hard dependencies from optional dependencies.
- Run independent steps in parallel.
- Use bounded background cache warm-up.
- Open capabilities by route or feature.
- Pre-stage artifacts/configs/credentials before restart.
- Measure the critical path and optimize steps on the readiness decision path.

Never trade correctness to shorten startup. Remove a gate only after proving the dependency is unnecessary for the capability being opened.

### 7.4. Traffic Ramp-Up

Once an instance is ready, sending 100% traffic immediately is not always required. Ramp up in stages:
- Synthetic/internal traffic.
- A small percentage of requests.
- Gradual increase per capacity and SLIs.
- Full traffic once error rates, latency, and resources stabilize.

Ramp-up is helpful with cold caches, JIT/runtime warm-up, fresh connection pools, or newly recovered replicas. Set stop conditions to halt load increases automatically when error rates, p99, queue age, or resource saturation breach thresholds.

## 8. Readiness Flapping and Restart Loops

### 8.1. Readiness Flapping

Readiness flapping is continuous toggling between true and false. Causes may include:
- Overly short probe timeouts.
- Oscillating dependencies.
- Slow connection pool creation.
- Using a noisy metric directly as a gate.
- Probes with side effects or excessive load.
- Missing hysteresis/debounce.

Consequences:
- Endpoints continuously added/removed from routing.
- Connection churn.
- Traffic shifting onto remaining replicas.
- Rising retries.
- Reduced capacity despite processes still running.

Use stability thresholds, success/failure windows, cooldowns, or appropriate hysteresis. Avoid holding readiness true when hard dependencies are genuinely unresponsive; the goal is filtering noise, not hiding failures.

### 8.2. Restart Loops

Restart loops happen when a process starts, fails, and gets restarted repeatedly. Causes:
- Invalid configuration or secrets.
- Overly short startup budget.
- Liveness starting too early.
- Temporary dependency error causing immediate process exit.
- Non-idempotent migrations or recovery.
- Overly low resource limits.
- Startup issuing too many requests to dependencies.

Classify:
- Permanent startup failure: wrong config/schema/permissions.
- Transient startup failure: dependency temporarily unavailable.
- Internal hang: process makes no progress.
- Resource failure: OOM, CPU starvation, or file descriptor exhaustion.

Do not repeatedly restart a process performing long recovery if restarting discards progress or adds load. You can keep the process alive but not ready within a monitored budget.

### 8.3. Restart Backoff

If restarts are needed, apply bounded backoff to avoid restart storms. Record restart counts, exit reasons, startup times, and readiness times. When thresholds are exceeded, alert and preserve clear state for operator investigation.

## 9. Measuring Startup and Readiness Under Realistic Conditions

### 9.1. Metrics to Track

| Metric | Purpose |
|---|---|
| process_start_time_seconds | Timestamp when process started |
| startup_duration_seconds | Time to complete startup |
| readiness_transition_total | Number of readiness state transitions |
| readiness_duration_seconds | Time from start to ready |
| time_to_first_success_seconds | Time to first successful business probe |
| traffic_admission_delay_seconds | Delay from ready to first traffic |
| restart_count | Number of restarts |
| startup_failures_total | Count of startup failures by type |
| dependency_ready_duration_seconds | Duration of dependency gates |
| state_recovery_duration_seconds | Time to recover state/checkpoints |
| reconciliation_failures_total | Count of invariant/reconciliation failures |
| inflight_requests_at_drain | Requests still processing at shutdown |
| queue_oldest_age_seconds | Age of oldest message after restart |

Use labels with reasonable cardinality such as service, version, instance class, and failure reason. Do not put request IDs or secret values into metric labels.

### 9.2. Percentile Analysis

Startup time can vary across instances due to caches, image pulls, node placement, database recovery, and background load. Track p50, p90, p95, p99, and max per deployment group. A good average can mask a subset of instances taking far too long to become ready.

Set startup budgets based on operational SLOs and historical data. If a small fraction of instances consistently take longer, diagnose the cause instead of globally inflating timeouts.

### 9.3. Distinguishing Startup Duration and Service Recovery Time

Service recovery time can exceed startup duration because:
- Traffic routing has not updated.
- Replicas need to catch up.
- Caches/search indexes need rebuilding.
- Consumer backlogs need draining.
- Business reconciliation must finish.
- Capacity must ramp up gradually.

Measure separately:
- Process startup.
- Readiness.
- Traffic admission.
- First successful business operation.
- Stable service.
- Fully recovered.

These milestones reveal whether optimization is needed in startup code, control plane, dependencies, data, or traffic policy.

## 10. Designing Restart and Readiness Tests

### 10.1. Formulating Hypotheses

Example:

> When a worker restarts after the business transaction commits but before message ack, the new worker reports ready only after inbox/checkpoints are loaded. Message redelivery creates no duplicate business effects, and the worker resumes processing new messages within the defined startup time limit.

Another hypothesis:

> When the database has not achieved a valid primary role, API instances are excluded from write traffic. Once the database is ready and state reconciliation finishes, readiness turns true and traffic opens within budget.

### 10.2. Baseline

Before injecting a restart, record:
- Build/config/secret versions.
- Instance and replica counts.
- Dependency health and roles.
- Database transaction inventory.
- Message offsets/checkpoints.
- Queue depth/oldest age.
- Cache generation.
- Readiness and routing membership.
- Historical startup durations.
- Latency/error rate SLIs.
- Resource usage and connection pools.

Baselines enable before-and-after restart comparison.

### 10.3. Scenarios to Cover

| ID | Fault/Scenario | What to Verify |
|---|---|---|
| START-01 | Normal cold start | Startup and readiness within budget |
| START-02 | Slow dependency | Instance stays not ready without restart storm |
| START-03 | Hard dependency unavailable | Traffic never reaches unsafe instance |
| START-04 | Optional dependency unavailable | Degraded capability works properly |
| START-05 | Process crash with in-flight requests | Transaction outcomes determined, safe retries |
| START-06 | Consumer crash after commit before ack | Redelivery produces no duplicate effects |
| START-07 | Restart with stale checkpoint | Resumes at right offset and drops no events |
| START-08 | Existing lease remains after restart | No dual owners; valid fencing |
| START-09 | Cold or stale cache | Bounded warm-up, no corrupt data served |
| START-10 | Readiness probe flapping | Routing remains stable via hysteresis |
| START-11 | Repeated startup failures from bad config | Fails clearly without infinite retries |
| START-12 | Post-restart traffic ramp-up | SLIs and capacity hold at each step |
| START-13 | Multiple replicas restarting simultaneously | Remaining capacity and dependencies not overloaded |
| START-14 | Credentials expiring during restart | Instance uses valid credentials before readiness |

### 10.4. Step-by-Step Execution

1. Select the service/worker and test environment.
2. Identify hard dependencies, optional dependencies, and state to recover.
3. Capture baseline along with transaction/message inventory.
4. Run a representative workload with explicit operation IDs.
5. Inject restart or dependency fault at the selected window.
6. Observe startup phases and readiness transitions.
7. Verify dependency roles, configuration, credentials, and state recovery.
8. Verify the instance receives no traffic before gates pass.
9. Open traffic or consumer assignments per policy.
10. Check business probes, SLIs, queues, and connection pools.
11. Reconcile pre-/post-restart data.
12. Monitor until stable service and full recovery.
13. Clean up fixtures and preserve evidence.

### 10.5. Stop Conditions

Stop the test if:
- Traffic reaches an unready instance outside expected scope.
- Two instances hold exclusive lease/leader ownership simultaneously.
- Acknowledged writes are lost or duplicate effects occur.
- Database primary or broker role is ambiguous.
- Queue/backlog grows past threshold.
- Restart loop drops capacity below safe levels.
- Loss of readiness/telemetry prevents determining state.
- Routing, checkpoints, or fixtures cannot be restored.

## 11. Example: API Restarting While Database Recovers Slowly

### 11.1. Situation

An API has three replicas. One replica restarts after deployment while the database primary is failing over. The API process runs, but the database endpoint temporarily points to a node not yet ready for writes.

### 11.2. Incorrect Behavior

If readiness checks only whether the port is open:
- Load balancer adds the new replica to routing.
- Write requests hit an unready database.
- Clients retry.
- Connection pool repeatedly opens failing connections.
- Other replicas take increased load.
- Error rates and p99 climb.

### 11.3. Expected Behavior

- Process starts, but readiness remains false.
- Dependency checks verify database role and write capability using safe probes.
- Connection pool does not retry infinitely.
- Once a valid primary exists, state/schema checks complete.
- Readiness transitions to true.
- Endpoint is registered and traffic ramps up.
- Requests committed before failover read back accurately.
- No duplicate effects from client retries.

### 11.4. Assertions

| Assertion | Evidence |
|---|---|
| No write traffic before DB readiness | Ingress logs and readiness timeline |
| Correct DB role | Role/epoch/primary probe |
| Readiness reached within budget | Transition metrics |
| Connection pool stable | Pool wait/create/error |
| Business write/read succeeds | Transaction IDs and business probes |
| No data loss/duplication | Inventory and reconciliation |
| SLIs recover | Error rate, p95/p99, and throughput |

## 12. Example: Consumer Restart After Commit Before Acknowledgement

### 12.1. Situation

A consumer receives a message, writes business effects to the database, and then stops before acknowledging. The broker redelivers the message after the consumer starts up.

### 12.2. State to Recover

- Consumer group membership.
- Partition assignment.
- Offsets/checkpoints.
- Inbox records.
- Business transactions.
- Lease/worker ownership.
- Retry/dead-letter state.

### 12.3. Expected Behavior

The new consumer does not report ready to receive partitions until configuration and the inbox store are reachable. When the message is redelivered, the inbox record detects it was already committed and skips applying the business effect a second time. The consumer advances from the offset per broker semantics.

### 12.4. Assertions

- One message ID has one processed record.
- Business effect appears exactly once.
- Offset never advances past unprocessed messages per contract.
- Consumer group stabilizes after rebalance.
- Backlog drains according to capacity.
- Readiness does not flap during initialization.

## 13. Example: Cold Cache and Traffic Ramp-Up

### 13.1. Situation

All API replicas restart. In-memory caches are lost. When the load balancer admits all replicas to traffic simultaneously, cache-miss requests slam the database.

### 13.2. Hypothesis

If full traffic opens as soon as processes are ready, concurrent cache misses will exceed database capacity. If warm-up is bounded and traffic ramps up per SLIs, the service keeps error rates and latency within thresholds.

### 13.3. Scenario

- Start with empty caches.
- Generate representative workload.
- Admit traffic at a small percentage.
- Monitor cache misses, DB QPS, pool wait, CPU, and p99.
- Increase traffic in steps as metrics stabilize.
- Inject DB latency or capacity limits in a separate test run.
- Verify stop conditions halt ramp-up when thresholds breach.

### 13.4. Assertions

- DB QPS stays within capacity budget.
- Cache warm-up causes no stampede.
- p95/p99 and error rates meet targets.
- Traffic does not increase while readiness or SLIs are unstable.
- Cached data has valid versions/freshness.

## 14. Graceful Shutdown and Draining Before Restart

Readiness and startup relate directly to shutdown. A safe restart must stop accepting new work before stopping the process.

### 14.1. Drain Sequence

A general sequence:
1. Transition readiness to false.
2. Stop accepting new requests/messages/jobs.
3. Wait for routing propagation or confirm new traffic stopped.
4. Complete in-flight requests within deadline.
5. Commit/ack or save checkpoints per contract.
6. Close connection pools and flush telemetry.
7. Release leases/leader ownership.
8. Stop the process.
9. Start the new process and recover state.

If shutdown is forced before draining completes, transaction outcomes may be indeterminate and messages may redeliver. Recovery logic must still handle them safely.

### 14.2. Deadlines and Forced Termination

Graceful shutdown needs a finite deadline. If requests cannot finish, behavior must be explicit:
- Cancel and roll back if uncommitted.
- Query transactions if commit outcomes are indeterminate.
- Do not acknowledge messages when business effects have not committed.
- Allow redelivery and deduplication where needed.
- Record in-flight counts and forced termination reasons.

Do not extend shutdown indefinitely because of a single hung request. Yet do not set deadlines so short that every deployment truncates valid requests.

### 14.3. Testing Rolling Restarts

During rolling restarts, maintain enough capacity while each replica drains and is replaced. Check:
- Remaining replicas handle the load.
- Readiness of new replicas turns true only after recovery.
- No window exists where all replicas are simultaneously not ready.
- Old endpoints are removed from routing.
- In-flight requests finish or retry safely.
- No two workers simultaneously hold ownership.
- SLIs stay within thresholds throughout.

## 15. Startup Performance and Optimizing the Critical Path

### 15.1. Decomposing Startup Time

Do not look solely at total duration. Measure each phase:
- Runtime/image initialization.
- Config/secret retrieval.
- Network/DNS.
- Dependency connections.
- State recovery.
- Cache warm-up.
- Worker initialization.
- Business self-checks.
- Endpoint registration.

If total startup increases, the breakdown reveals which segment dominates the critical path.

### 15.2. Safe Parallelization

Independent steps can run in parallel:
- Loading config and initializing telemetry.
- Checking network connectivity to multiple dependencies.
- Warming independent caches per partition.
- Building bounded connection pools.
- Preparing workers before receiving messages.

Do not parallelize steps with ordering dependencies, such as migrations before schema locks are verified, consumer start before checkpoint recovery, or opening traffic before fencing.

### 15.3. Reducing Synchronous Work on the Startup Path

Improvements include:
- Pre-staging images and artifacts before deployment.
- Caching versioned and validated config/metadata.
- Using bounded connection pool warm-up.
- Running index rebuilds or cache fills in the background when degraded mode permits.
- Separating management endpoints from business readiness.
- Reducing health check query counts.
- Using small checkpoints or incremental recovery.
- Optimizing critical dependencies rather than optimizing steps off the critical path.

Every optimization must preserve invariants. Skipping state checks merely to hit a startup target can introduce harder-to-detect data corruption.

## 16. Observing Startup, Readiness, and Admission

### 16.1. Structured Logs

Each phase should log:
- Instance ID and process generation.
- Build/config version.
- Phase name.
- Start/end timestamps.
- Duration.
- Dependency references.
- Outcome and error class.
- Readiness transition reason.
- Recovered checkpoint/version.
- Admission event or first request timestamp.

Do not log secrets or sensitive payloads. Use correlation IDs for startup runs and deployment IDs.

### 16.2. Dashboards

A useful dashboard can display:
- Startup duration by version.
- Time to ready and time to first business success.
- Readiness true/false per instance.
- Endpoint count in the load balancer.
- Traffic rate per instance generation.
- Restart counts and exit reasons.
- Dependency readiness duration.
- State recovery/checkpoint duration.
- Queue lag and replication lag.
- p95/p99, error rate, throughput, and saturation.

Dashboards should clearly identify which instances are starting, which are ready without traffic yet, and which received traffic prematurely.

### 16.3. Alerts

Appropriate alerts:
- Startup duration exceeds budget.
- Instance restart loop.
- Readiness flapping.
- Service below minimum ready replicas.
- Traffic reaching unready instances.
- Admission delay exceeding threshold.
- State recovery or reconciliation failure.
- Queue/replica lag failing to drop after restart.
- Business probe failing after readiness turns true.

Alerts should include runbooks and enough context to distinguish slow startup from dependency outages.

## 17. Startup/Readiness Test Specification Template

The YAML template below describes a scenario. Replace placeholders with verified data; never mark pass without evidence.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"
  config_version: "<config-reference>"

startup:
  expected_budget: "<duration>"
  phases:
    - "initialize"
    - "load-config-and-identity"
    - "verify-hard-dependencies"
    - "recover-durable-state"
    - "reconcile-invariants"
    - "business-self-check"
  startup_probe:
    timeout: "<duration>"
    failure_budget: "<count-or-duration>"
  liveness:
    criteria: "<internal-progress-check>"
  readiness:
    hard_dependencies: ["<dependency>"]
    optional_capabilities: ["<capability>"]
    state_recovery_gate: "<checkpoint-and-invariant-check>"
    success_criteria: "<business-readiness-condition>"

state:
  checkpoint_before: "<reference>"
  transaction_inventory: "<artifact-reference>"
  message_offsets: "<artifact-reference>"
  lease_epoch: "<version>"
  cache_generation: "<version>"
  expected_invariants: ["<invariant>"]

traffic:
  admission_method: "<load-balancer-service-discovery-broker>"
  initial_share: "<percentage-or-count>"
  ramp_steps: ["<step>"]
  stop_conditions:
    - "<error-rate-or-latency-threshold>"
    - "<data-integrity-condition>"

fault:
  type: "process_restart | dependency_delay | state_recovery_delay | crash_before_ack"
  trigger: "<deterministic-trigger>"
  duration: "<bounded-duration>"
  target: "<instance-or-worker>"
  fault_id: "<unique-fault-id>"

evidence:
  startup_timeline: "<artifact-reference>"
  readiness_transitions: "<metric-or-log-reference>"
  routing_events: "<artifact-reference>"
  business_probes: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"
  sli_metrics: "<dashboard-or-query-reference>"

assessment:
  startup_duration: "<observed-duration>"
  time_to_ready: "<observed-duration>"
  admission_delay: "<observed-duration>"
  time_to_first_success: "<observed-duration>"
  stable_service_time: "<observed-duration>"
  result: "pass | fail | inconclusive"
  limitations: ["<evidence-gap>"]
~~~

## 18. Common Mistakes

- **Treating process running as ready:** open ports do not prove dependencies and state are ready. Use proper readiness gates.
- **Using liveness to check external dependencies:** slow dependencies can trigger restart storms. Separate readiness and liveness.
- **Readiness returning a hardcoded 200:** fails to reflect config, roles, checkpoints, or business state. Tie probes to real conditions.
- **Putting all optional dependencies in readiness:** an auxiliary feature can take down traffic for the whole service. Classify capabilities and degraded modes.
- **Opening full traffic as soon as readiness turns true:** routing propagation or capacity warm-up may still be incomplete. Measure admission and ramp-up.
- **Ignoring post-restart state:** offsets, leases, or indeterminate transactions can lose or duplicate data. Maintain a state inventory and reconciliation.
- **Restoring checkpoints misaligned with durability boundaries:** consumers may drop events or reprocess duplicates. Reconcile business state with checkpoints.
- **Not fencing old workers:** two workers may execute exclusive tasks concurrently. Use leases and fencing tokens.
- **Warming caches simultaneously:** databases can overload. Limit warm-up and traffic ramp-up.
- **Overly heavy probes:** health checks generate load on dependencies and cause outages themselves. Use lightweight probes, reasonable timeouts, and intervals.
- **Missing hysteresis:** readiness flapping causes routing churn. Use grounded thresholds and cooldowns.
- **Restarting processes during transient dependency failures:** can lose progress and add load. Keep not ready while the process is progressing.
- **Not measuring time to first success:** startup may finish while the service still cannot serve. Use business probes.
- **Not distinguishing service restored from fully recovered:** backlogs or reconciliation may still remain. Record both milestones separately.
- **Not checking the real traffic path:** direct health endpoint checks pass while load balancers still route incorrectly. Check ingress/routing events and real requests.

## 19. Safe Startup and Readiness Verification Checklist

- [ ] Startup, readiness, traffic admission, and stable service have separate definitions.
- [ ] Startup timeline includes timestamps and phase durations.
- [ ] Hard, conditional, optional, and operational dependencies are classified.
- [ ] Startup probe has a budget and is not killed prematurely by liveness restarts.
- [ ] Liveness inspects internal progress, not overreacting to transient dependency failures.
- [ ] Readiness checks hard dependencies and truly required capabilities.
- [ ] Degraded modes and route/capability admission are defined.
- [ ] State inventory covers checkpoints, offsets, leases, transactions, caches, and jobs.
- [ ] State recovery and reconciliation finish before corresponding gates.
- [ ] Old workers are fenced before new workers receive exclusive ownership.
- [ ] In-flight requests/messages have clear shutdown/retry semantics.
- [ ] No acknowledged writes are lost or duplicated after restart.
- [ ] Traffic does not reach an instance before readiness/routing gates pass.
- [ ] Traffic ramp-up has stop conditions tied to SLIs and capacity.
- [ ] Readiness flapping and restart loops are observed/alerted.
- [ ] Startup duration, time to ready, and time to first success are measured.
- [ ] Service restored and fully recovered have separate criteria.
- [ ] Cleanup, evidence, and run IDs are preserved after tests.

## 20. Conclusion Criteria

A startup/readiness test passes when:

1. The process completes startup within the defined budget or reports an explicit error state.
2. Hard dependencies, configuration, identity, and credentials are verified before readiness.
3. Remaining post-restart state recovers per checkpoint, transaction, and ownership semantics.
4. Critical data invariants hold after restart.
5. Instances receive no traffic before readiness and admission policies allow.
6. Traffic ramp-up does not exceed SLI, capacity, or retry budgets.
7. Liveness does not trigger restart storms from transient dependency issues.
8. Readiness does not flap beyond defined thresholds.
9. In-flight requests/messages complete, retry, or reconcile safely.
10. Time to first business success, service restored, and fully recovered are recorded with evidence.

Classification:
- **PASS:** startup/readiness/admission follow the contract; post-restart state is consistent; no premature traffic, data loss, or duplicate side effects; SLIs and durations meet targets.
- **FAIL:** instances receive traffic when unsafe, state recovery is wrong, restarts cause lost/duplicate data, readiness/liveness create loops, or SLIs breach thresholds.
- **INCONCLUSIVE:** missing timeline, real routing unverified, checkpoint/transaction outcomes unclear, or insufficient telemetry to conclude.

Fast startup is meaningful only when the service is genuinely ready. When processes initialize in dependency order, state is recovered and reconciled, readiness reflects serving capability, and traffic opens according to capacity and SLIs, systems can restart routinely while maintaining correct business behavior and measurable recovery times.
