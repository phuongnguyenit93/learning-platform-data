# Limiting Concurrency So Experiments Do Not Interfere with One Another

Running multiple reliability experiments simultaneously shortens test time, increases environment utilization, and fits more scenarios into CI pipelines. However, experiments can compete for CPU, memory, network, connection pools, data, queues, or hit the same dependency. One test can alter another test's conditions: unexpected background load spikes, fault injection hits wrong transactions, caches get cooled, failovers trigger during another experiment's baseline, or shared records get mutated.

A reliability test result is valid only when test conditions are controlled and explainable. If two parallel runs alter each other's load, topology, or data state, observed outcomes cannot be attributed solely to the intended scenario. Limiting concurrency is therefore part of measurement validity, not merely a way to reduce CI load.

This lesson covers identifying shared resources, setting concurrency budgets, isolating data and faults, scheduling execution, using fenced locks/leases, and stopping experiments safely. The goal is enabling parallelism where isolation holds, serializing where conflicts exist, and maintaining clear evidence to separate SUT defects from cross-experiment interference.

## 1. Why Parallel Execution Can Skew Results

Two experiments independent in source code are not necessarily independent operationally. They may share a Kubernetes cluster, database, message broker, payment sandbox, load generator, fault injector, or telemetry collector. A high-load test can raise another test's latency even when the two exercise completely different APIs.

For example, Experiment A measures read API baseline latency. Simultaneously, Experiment B runs a soak test that nearly saturates the database connection pool. A records elevated p99 latency, unable to tell whether that belongs to the API or comes from B. If A treats that run as its baseline, all subsequent conclusions skew.

Common interference modes:

- **Resource contention:** contention on CPU, memory, disk I/O, network, or thread pools.
- **Dependency contention:** multiple experiments hitting shared databases, brokers, external APIs, or services.
- **Data interference:** concurrently mutating the same record, partition, tenant, or business state.
- **Fault overlap:** one fault injector kills a node or adds latency while another experiment measures.
- **Topology interference:** autoscaling, rolling deployments, or failovers changing node counts and routing mid-run.
- **Control-plane contention:** multiple orchestrators modifying feature flags, quotas, routes, or environment configs simultaneously.
- **Observability contention:** overloaded collectors, log pipelines, or load generators dropping measurement data.
- **Timing interference:** unsynchronized background tasks, backups, compactions, or scheduled jobs running between attempts.

Under interference, tests can false-fail, false-pass, or turn inconclusive. False fails occur when another test starves resources. False passes occur when generators fall short of target load or another change accidentally neutralizes a fault. Inconclusive results occur when actual conditions inside the measurement window cannot be determined.

## 2. Defining Resource Units and Conflict Scope

Before setting concurrency caps, map every resource an experiment can consume or mutate. Never just count CI jobs; two jobs can touch vastly different resources.

A resource unit may be:

- A cluster, namespace, node pool, or deployment zone.
- A database instance, schema, database user, or connection pool.
- A broker, topic, queue, consumer group, or partition.
- A dependency endpoint, API quota, or sandbox account.
- A dataset, tenant, account, or business entity.
- A load-generator host, network segment, or source IP.
- A fault injector, chaos controller, or infrastructure control permission.
- An environment sharing feature flags, routing rules, or global configs.
- A telemetry collector, log index, or tracing backend.
- A time window during which baseline or recovery is measured.

For each resource, document its attributes:

| Attribute | Question |
|---|---|
| Owner | Which component or team owns the resource? |
| Capacity | Where are safe operating limits measured or configured? |
| Scope | Is the resource shared at process, namespace, cluster, or regional scope? |
| Mutability | Can experiments read, write, delete, restart, or reconfigure it? |
| Isolation key | Can it be split by tenant, schema, namespace, topic, or account? |
| Conflict class | Which actions cannot execute concurrently? |
| Recovery | How is the resource restored to a clean state? |
| Evidence | Which metrics or events prove usage rights and resource state? |

This map distinguishes capacity-contended resources from state-conflicting resources. CPU can be shared via budgets; a fault rule impacting an entire primary database usually must be serialized or targeted at a dedicated instance.

## 3. Classifying Experiment Isolation Levels

Experiments can be grouped into three scheduling classes:

**Parallel-safe.** Experiments use private data, private targets, make no shared topology changes, and consume resources within budgets. Example: two independent read suites in isolated namespaces within allocated quotas.

**Parallel-limited.** Experiments can share certain resources under explicit budgets and coordination rules. Example: multiple tests reading the same database with capped aggregate connections and RPS; or multiple tests in the same cluster with separate CPU/memory quotas.

**Exclusive.** Experiments mutate shared state or carry broad blast radius. Example: killing nodes in a shared cluster, failing over a database primary, altering region-wide routing, testing environment-overwriting restores, or applying incompatible schema changes. These require locking relevant resources or running in dedicated environments.

| Experiment Type | Default Level | Rationale |
|---|---|---|
| Unit tests and static config checks | Parallel-safe | No impact on shared environments |
| API read tests on isolated fixtures | Parallel-safe if quota suffices | Data and traffic can be isolated |
| Load tests in separate namespaces | Parallel-limited | May still contend on nodes/network/dependencies |
| Soak tests on shared databases | Parallel-limited or exclusive | Accumulates load and alters cache/I/O behavior |
| Fault injection per private request/tenant | Parallel-limited | Selectors must be proven not to touch other targets |
| Single pod restart in isolated namespace | Parallel-limited | Can affect node-pool capacity |
| Node loss or cluster-wide failover | Exclusive | Alters topology and traffic across many tests |
| Shared database restore | Exclusive | Can overwrite or mutate another test's data |
| Backup check on isolated clone | Parallel-safe if clone is independent | Does not impact active backup sources |

Classification must reflect actual tool blast radius. A test named "single pod failure" is still exclusive if that pod is the sole replica of a shared dependency.

## 4. Setting Concurrency Budgets from Real Capacity

A concurrency budget caps total resources concurrent experiments may consume. Never pick one flat concurrent-job number for every test type.

Start from verified safe capacity and background baseline load:

\[
B_{\text{test}} = C_{\text{safe}} - C_{\text{baseline}} - C_{\text{reserve}}
\]

Where:

- \(C_{\text{safe}}\): capacity verified safe under target conditions.
- \(C_{\text{baseline}}\): resources consumed by the system and background workloads.
- \(C_{\text{reserve}}\): reserve headroom for variance, recovery, and operational activities.
- \(B_{\text{test}}\): remaining budget allocatable to experiments.

Illustrative example: a node pool has 100 safe CPU units; background workload takes 35; operations keeps 20 in reserve. Remaining test budget is 45 units. If each load test takes up to 15 units, CPU budget alone allows up to 3 concurrent tests. However, if all three hit a database connection pool with only 40 safe connections left, the effective cap is tighter.

Compute budgets across multiple dimensions:

- CPU requests/limits and actual utilization.
- Memory working set, heap, and headroom before OOM.
- Disk IOPS, throughput, capacity, and write amplification.
- Network bandwidth, packet rates, and connection tracking.
- Database connections, query concurrency, lock contention, and IOPS.
- Broker throughput, partition concurrency, and consumer lag.
- API quotas, rate limits, and sandbox limits.
- Load-generator workers, sockets, file descriptors, and bandwidth.
- Collector ingest rates, queue depth, and spool capacity.

The overall concurrency limit is governed by the tightest shared bottleneck, not the average across dimensions. Remaining CPU headroom cannot justify adding jobs once database connections saturate.

## 5. Using Weights Instead of Uniform Job Counts

A unit test, an API smoke test, and a 30-minute load test do not consume equal resources. Assign weights or resource vectors to each job class.

Illustrative example:

| Job Type | CPU Units | DB Connection Units | Network Units | Exclusive Lock |
|---|---:|---:|---:|---|
| Smoke test | 1 | 1 | 1 | No |
| Integration read test | 2 | 3 | 2 | Per schema |
| Load test | 8 | 8 | 7 | Per dependency |
| Soak test | 6 | 7 | 5 | Per environment |
| Failover test | 5 | 6 | 4 | Cluster |
| Restore test | 8 | 9 | 6 | Target database |

The orchestrator admits a job only when every dimension of its resource vector fits remaining budgets. Implementations can use weighted semaphores, token buckets, or resource-aware schedulers. Document units and calibration methods; illustrative weights must never be mistaken for real capacity limits.

A simple admission rule is:

\[
\sum_{i=1}^{n} r_{i,k} \leq B_k
\]

For every resource dimension \(k\), total demand across active jobs must not exceed budget \(B_k\). A job receives a slot only when every dimension satisfies the bound.

Never rely solely on container CPU limits to bound impact. A test can stay inside its CPU quota while overwhelming a shared database or external API quota.

## 6. Multi-Layer Environment Isolation

Effective isolation combines multiple layers rather than relying on namespaces alone.

### Infrastructure Layer

- Dedicated namespaces or clusters.
- Dedicated node pools or workload classes.
- CPU/memory quotas and limit ranges.
- Network policies and egress controls.
- Resource quotas for pods, PVCs, and services.
- Dedicated storage classes or volumes for heavy-write tests.

Dedicated namespaces do not guarantee full isolation. Pods can still contend for nodes, networks, control planes, storage backends, or out-of-cluster dependencies.

### Data Layer

- Dedicated schemas/databases.
- Dedicated test tenants or accounts.
- Dedicated key prefixes, partitions, or topics.
- Fixtures uniquely keyed by run ID.
- Dedicated snapshots/clones for restores and destructive tests.
- Strictly scoped access permissions.

Avoid reusing the same account or business entity across multiple mutating tests. When testing similar data types, generate private fixtures and verify cleanup.

### Configuration and Control Layer

- Per-environment or per-tenant feature flags.
- Target-scoped routing rules.
- Fault rules bound to run IDs and explicit resource selectors.
- Dedicated secrets and credentials per test identity.
- Control plane permitting only one exclusive owner for config mutations.
- Manifests recording pre- and post-test config versions.

### Observability Layer

- Dedicated run IDs and correlation IDs.
- Environment, scenario, and owner tags.
- Dashboards filterable per experiment.
- Collectors with bounded buffers and ingest caps.
- Background signals detecting external load outside the test.

The goal is ensuring one test cannot accidentally overwrite data, alter routing, or inject faults into another test's targets.

## 7. Dedicated Run IDs and Data Spaces

Every execution needs a unique identifier. The Run ID can derive namespace, schema, topic, fixture prefix, and artifact paths.

Example convention:

~~~text
run_id: rel-ci-2026-12-10-0042
namespace: test-rel-ci-2026-12-10-0042
db_schema: test_rel_ci_0042
topic_prefix: rel_ci_0042
data_prefix: run/rel-ci-2026-12-10-0042/
fault_id: fault-rel-ci-0042-01
~~~

Actual names must obey platform character limits and naming rules. Never rely on timestamps alone if two pipelines can start simultaneously; include a random suffix or orchestrator-issued sequence.

Run IDs should appear in:
- Configuration manifests.
- Test harness logs and traces.
- Created resource names.
- Fault-injection events.
- Test transaction ledgers.
- Artifacts and reports.
- Cleanup commands.

Avoid using Run IDs as high-cardinality metric labels if the metrics backend cannot handle them. Carry run IDs in logs, traces, and artifact metadata while keeping metric labels bounded (such as test type, environment, and dependency).

## 8. Managing Exclusive Resources with Locks

Locks prevent multiple experiments from running conflicting actions on shared resources. For example, only one test at a time may restart a primary database or alter cluster routing.

Locks should target specific resources rather than locking the whole system unnecessarily. Example:

~~~text
lock: cluster/staging-a/failover
lock: database/orders-primary/restore
lock: dependency/payment-sandbox/account-17
lock: network/fault-domain/zone-b
~~~

An independent read test may not need `lock: cluster/staging-a/failover`, whereas another failover test must wait. Define locks by conflicting actions, not merely environment names.

Locks must include:
- Standardized resource key.
- Owner/run ID.
- Acquisition and expiration timestamps.
- Lease renewal for long jobs.
- Acquire/release states.
- Wait-reason visibility.
- Release mechanics upon job completion or cancellation.

Never use a local file lock on one runner to guard multi-machine shared resources unless it is properly distributed and managed consistently.

## 9. Leases, Fencing Tokens, and Hung Workers

Timed locks are usually implemented as leases. If a runner dies or disconnects, the lease expires so subsequent jobs proceed. However, lease expiration alone does not stop an old owner from acting if its paused process wakes back up.

Example:
1. Job A acquires lease token 41.
2. Job A pauses longer than the lease TTL.
3. The lease expires and Job B acquires token 42.
4. Job A resumes and still believes it owns the resource.
5. Without fencing, A and B concurrently mutate the resource.

A **fencing token** is a monotonically increasing generation number issued by the lock service. Receiving components must reject any token older than the highest token already accepted. Thus stale owners cannot write after a lease changes hands.

When resources lack native fencing, apply alternatives: verify ownership before each mutation, revoke old credentials, isolate stale processes, or route mutations through a single authoritative control plane. Checking a lease once at job start is insufficient for long runs.

Safe lease workflow:
1. Acquire lease for the resource key.
2. Store owner, expiry, and fencing token.
3. Renew before expiration.
4. Before dangerous operations, verify lease/token validity.
5. On lease loss, halt impacts and run safe cleanup.
6. Release the lock only after verifying the resource returned to a valid state.
7. If cleanup fails, quarantine the resource so the scheduler does not reassign it.

## 10. Scheduling by Conflict Class and Priority

Do not rely solely on a pipeline-wide `max-parallel` cap. An effective scheduler weighs resource demands, exclusive locks, deadlines, and priorities.

Example compatibility matrix:

| Job A | Job B | Concurrent? | Conditions |
|---|---|---|---|
| Unit tests | Staging load test | Yes | Unit tests do not touch staging |
| API read test | API read test | Limited | Separate data and quotas |
| Soak test | Smoke test | Possible | Smoke test does not perturb workload or baseline |
| Soak test | Another load test | Usually not on same target | Permitted only if budgets and objectives are isolated |
| Network fault injection | Failover test | Not in same fault domain | Both alter network/topology conditions |
| Restore test | Integration write test | Not on same database | Restore can overwrite data |
| Backup verification on clone | Other staging load test | Possible | Sufficient storage/network budget |
| Rolling deployment | Baseline latency test | Not on same service | Deployment alters topology and version |

Schedulers should prioritize:
- Jobs fitting available resource budgets.
- Long-waiting exclusive jobs to prevent starvation.
- Jobs bound by deadlines or maintenance windows.
- Baseline jobs ahead of fault scenarios.
- Recovery/cleanup before re-allocating resources.

Never let a steady stream of lightweight jobs occupy every slot and starve exclusive jobs forever. Use priority classes, aging, or reserved slots for exclusive jobs.

## 11. Orchestrating Phases of a Reliability Experiment

A reliability experiment progresses through dependent phases: preparation, baseline, fault, observation, recovery, and cleanup. Some phases parallelize; others require exclusivity.

Examples:
- Two teams preparing separate fixtures can run in parallel.
- Baseline measurement for a given SUT should run free of competing load tests.
- Fault injection and impact measurement require a reserved window.
- Recovery and data reconciliation must finish before other tests touch the same data.
- Cleanup releases locks only after confirming zero lingering faults or background tasks.

State model:

~~~text
QUEUED
  |
  v
RESOURCE_ACQUIRED
  |
  v
PREPARED
  |
  v
BASELINE
  |
  v
FAULT_ARMED
  |
  v
FAULT_CONFIRMED
  |
  v
OBSERVING
  |
  v
FAULT_REMOVED
  |
  v
RECOVERING
  |
  v
RECONCILED
  |
  v
CLEANUP_VERIFIED
  |
  v
RELEASED
~~~

If canceled at any stage, the orchestrator must know which resources remain held, whether faults remain active, and what data needs reconciliation. Never jump directly from `ABORTED` to `RELEASED` without verified cleanup.

## 12. Never Run Baselines Under Interfering Load

Baselines anchor SLI/SLO comparisons and fault impact measurements. Another job altering load or system state renders the baseline unrepresentative.

Before starting a baseline:
- Confirm no conflicting jobs target the resource.
- Record background load and operational activities.
- Verify resource utilization sits within stable bounds.
- Verify versions, topology, cache state, and dependencies.
- Confirm generator capacity and telemetry freshness.
- Set a baseline window and abort thresholds for anomalies.

If another job starts mid-baseline, flag the affected window. Never silently discard data without logging the reason. Stop and restart the baseline under a new run ID if needed.

Even a test in a separate environment can interfere via shared external databases, API quotas, NAT gateways, or telemetry backends. Inspect the entire dependency path, not just namespaces.

## 13. Concurrency Limits on Load Generators

Load generators have finite capacity too. Multiple concurrent tests on one runner compete for CPU, sockets, file descriptors, and network bandwidth. Achieved rate then drops below target rate, invalidating results.

Principles:
- Dedicate workers/runners to heavy load tests when needed.
- Set CPU/memory quotas for generators.
- Track achieved rate, in-flight requests, and generator saturation.
- Avoid running distinct profiles inside one generator process if metrics cannot be cleanly separated.
- Distribute load sources by zone when objectives require it.
- Cap aggregate RPS sent to shared dependencies.
- Abort tests if the generator misses target rate beyond allowed tolerances.

Distinguish:
- Target rate: configured rate.
- Scheduled/offered rate: rate the generator intended to emit.
- Achieved/sent rate: rate actually sent.
- Gateway accepted rate: rate admitted by the system.
- Completed throughput: rate finished.

If Test A and Test B share a 1,000 RPS generator, each configured for 700 RPS while aggregate output hits only 1,000 RPS, neither test proved 700 RPS individually. Use dedicated generators or explicitly budget and report the 1,000 RPS split.

## 14. Controlling Fault Injectors and Blast Radius

Fault injection is an acute conflict source because it alters SUT operating conditions. A mis-selected packet-loss, latency, node-kill, or DNS-block rule can spill beyond intended targets.

Before permitting concurrency:
- Identify fault scope: request, pod, node, namespace, zone, dependency, or cluster-wide.
- Verify selectors include exact run ID/tenant/resource labels.
- Cap target counts and duration.
- Enforce one-shot limits, TTLs, or leases.
- Maintain independent watchdogs and kill switches.
- Log `fault_requested`, `fault_confirmed`, and `fault_removed`.
- Disallow overlapping fault rules on the same resource unless explicitly designed as a compound scenario.

For example, two tests might inject different latency values into the same dependency. Overlapping rules may add latencies together or overwrite one another depending on the injector. Both break test hypotheses unless modeled explicitly.

Fault injectors need their own concurrency policies. Independent request-scoped rules can parallelize; rules mutating nodes or zone-wide network policies require exclusive locks. Never infer safe concurrency solely from how many rules the tool technically accepts.

## 15. Test Data and Transaction Independence

Shared data is a classic interference vector. Two tests updating the same order ID, reserving the same inventory SKU, or reusing an idempotency key scramble outcomes.

Safeguards:
- Generate private fixtures per run ID.
- Use dedicated test tenants/accounts where possible.
- Partition data by key prefix or schema.
- Never reuse idempotency keys across runs.
- Record pre- and post-test state.
- Verify cleanup never touches another run's data.
- Use clones/snapshots for destructive tests.
- Reconcile pending/unknown transactions before reusing data.

When multiple tests share read-only datasets, use immutable snapshots. When writes occur, clone data or scope write permissions. Never wipe entire tables or reset shared databases to clean one test.

Under eventual consistency, Test A may await convergence while Test B mutates the same partition. Isolate partitions or attach versions/sequences identifying which run owns each record.

## 16. Controlling Shared Out-of-Cluster Resources

Private namespaces do not isolate external services. Examples:
- Multiple pipelines sharing one payment sandbox account.
- Tests hitting third-party APIs with credential-scoped rate limits.
- Multiple namespaces sharing one database cluster.
- Generators exiting through a shared NAT gateway.
- Collectors and tracing backends sharing ingest quotas.
- Backups and load tests contending on shared storage backends.

Establish dependency budgets and enforce limits at authoritative control points. For API quotas, use separate credentials if quotas isolate per key; if quotas are org-wide, dispense tokens via a central scheduler. For databases, separate namespaces still compete for connections, buffer pools, locks, and IOPS.

Monitor background load and external sources. If traffic cannot be separated, record uncontrolled background load and qualify result confidence accordingly.

## 17. Automating Concurrency Controls in CI

CI pipelines can enforce concurrency caps across multiple layers:

1. **Workflow-level concurrency:** limit concurrent pipelines per branch, module, or environment.
2. **Job-level max parallel:** cap concurrent jobs in a matrix.
3. **Resource semaphores:** allocate budgets per database, cluster, dependency, or generator.
4. **Exclusive locks:** serialize destructive or topology-mutating actions.
5. **Environment leases:** grant exclusive environment ownership for allocated windows.
6. **Cleanup gates:** withhold resource release until cleanup is verified.

Illustrative platform-neutral configuration:

~~~yaml
reliability_pipeline:
  max_parallel_jobs: 4

  resource_budgets:
    staging_cluster:
      cpu_units: 40
      memory_gb: 48
      max_fault_experiments: 1
    orders_database:
      max_connections_for_tests: 30
      max_write_experiments: 1
    payment_sandbox:
      requests_per_second: 20
      max_concurrent_transactions: 5
    load_generators:
      max_active_profiles: 2

  exclusive_resources:
    - cluster/staging-a/failover
    - database/orders-primary/restore

  cleanup_required_before_release: true
~~~

This is an illustrative schema, not a concrete CI platform config. Map these rules to your platform's concurrency groups, matrix caps, resource lock services, or scheduler. Budgets must be measured and approved against real environment capacity.

### Example Job Matrix

| Job | Resource Request | Parallel Policy |
|---|---|---|
| Unit tests | Small runner CPU | Broad parallelism |
| Contract tests | Mocked dependency or private sandbox | Parallel within quota |
| Integration tests | Dedicated database schema | Bounded parallelism |
| Load test | Heavy generator and target budget | One or few slots |
| Soak test | Long target window | Exclusive on target |
| Failover | Cluster/fault domain | Exclusive lock |
| Restore validation | Private database clone | Parallel on clones; exclusive on source |
| Evidence validation | Read-only artifacts | Parallel |

CI must surface why a job is waiting. A job `QUEUED` for an exclusive lock is not a test failure; however, excessive wait times signal scheduler starvation.

## 18. Handling Canceled Jobs, Timeouts, and Disconnected Runners

Canceling a pipeline does not mean all actions halted. A runner can drop offline while fault rules stay active, generators keep blasting, or leases linger.

Handling flow:
1. Log `RUN_CANCEL_REQUESTED` with run ID.
2. Stop issuing new load.
3. Remove faults in safe order or let TTL/watchdogs expire them.
4. Wait for in-flight tasks to finish or cancel by deadline.
5. Reconcile transactions and messages with unknown states.
6. Flush logs/metrics and save final artifacts.
7. Verify resources are unblocked and healthy.
8. Only then release leases/locks.

If cleanup cannot be confirmed, transition resources to `QUARANTINED`/`NEEDS_REVIEW`. Never hand a resource to another run merely because a lease expired. Fencing or verifying the prior owner halted is mandatory for long-lived side effects.

Distinguish `CANCELLED`, `TIMED_OUT`, `ABORTED`, `CLEANUP_FAILED`, and `COMPLETED`. A job timing out after tests finished yet before cleanup completed cannot be reported as normal completion.

## 19. Fairness, Queuing, and Avoiding Starvation

Overly strict concurrency limits can starve heavy jobs if lightweight jobs continually grab available slots. Schedulers must balance throughput with fairness.

Techniques:
- FIFO within priority classes.
- Aging: boost priority as wait time grows.
- Reserved slots for exclusive or recovery jobs.
- Weighted fair queuing across test categories.
- Per-team or per-project quotas.
- Deadline-aware scheduling.
- Consecutive-run caps per tenant.
- Prioritizing cleanup and recovery ahead of new jobs.

Never prioritize solely by shortest runtime. Soak and restore tests take longer yet remain essential for reliability. Track queue wait times, resource hold durations, and preemption counts to detect starvation.

If jobs can be preempted, define checkpoints and cleanup. Never preempt an active fault experiment without a safe shutdown path.

## 20. Measuring and Detecting Cross-Experiment Interference

Each run needs dedicated metrics and background signals to spot unexpected interference.

Monitor:
- Active run counts per environment/resource.
- Allocated budgets vs. actual consumption.
- Lock owners, lease ages, and fencing tokens.
- CPU, memory, I/O, network, connections, and queue depth.
- Offered/achieved load per generator.
- Active fault rules by target and run ID.
- Baseline drift and target SLIs.
- Collector lag, dropped samples, and telemetry gaps.
- Cleanup statuses and quarantined resource counts.

Raise an `interference_suspected` signal or equivalent rule when:
- Another run starts on a shared resource during the baseline window.
- Aggregate load exceeds budgets.
- A fault rule not owned by the current run hits the target.
- Topology or versions change between baseline and fault.
- Generator achieved rate drops outside bounds.
- Queue or dependency latency jumps inexplicably.

When interference is detected, do not blame the SUT automatically. Mark affected windows, record overlapping runs, and classify outcomes per criterion.

## 21. Deciding When to Parallelize vs. Serialize

Base decisions on four questions:

1. Do the two experiments share any resource or dependency?
2. Does one experiment mutate state that the other is measuring?
3. Can they be isolated via namespaces, tenants, schemas, topics, accounts, quotas, or separate targets?
4. Can metrics/events prove the two experiments do not interfere?

If they share no resources and do not mutate each other's state, parallel execution is usually safe. If they share resources separable via budgets and isolation keys, use bounded parallelism. If both mutate shared topology, fault domains, or authoritative data, serialize them or allocate separate environments.

Examples:
- Two read API tests on distinct tenants can run in parallel within quota.
- Two order-creation tests can parallelize if order IDs, inventory, and payment sandboxes are isolated.
- Two tests killing the primary database cannot run concurrently on the same cluster.
- A baseline test and a soak test on the same database should not share a measurement window.
- Backup verification on an independent clone can run alongside staging load tests if storage/network budgets allow.

There is no need to serialize the entire pipeline. Serialize only conflicting resources and actions while running independent jobs in parallel to optimize duration.

## 22. Example: Orchestrating a Reliability Test Suite

Suppose a pipeline has six jobs:
- J1: API contract test.
- J2: integration read test.
- J3: load test.
- J4: soak test.
- J5: failover test.
- J6: restore validation.

The environment contains a staging cluster, an orders database, a payment sandbox, and a cloned database for restores.

An appropriate execution schedule:

| Phase | Jobs | Policy |
|---|---|---|
| A | J1 + J2 | Parallel; J2 uses a private schema |
| B | J3 | Uses dedicated load budget; not concurrent with J4 on same target |
| C | J4 | Holds exclusive target slot for the soak window |
| D | J5 | Exclusive lock on cluster/fault domain |
| E | J6 | Parallel with others if strictly on clone and storage budget allows |
| F | Evidence/cleanup | Parallel read-only; resources release only after verified cleanup |

If J6 restores onto `orders-primary`, it must hold an exclusive lock and cannot overlap with J2/J3/J4 on that database. If J6 restores onto an independent clone, it can run alongside J3 if storage/network budgets permit.

Stage exit criteria require more than process exit code 0. Confirm artifacts are saved, faults removed, data reconciled, and resources clean before releasing the next slot.

## 23. Concurrency Control Test Matrix

| Scenario | Test Action | Expected Outcome |
|---|---|---|
| CPU budget exceeded | Enqueue another heavy job | Scheduler keeps job `QUEUED` or denies slot |
| DB connection budget exceeded | Multiple tests request concurrent connections | Total test connections stay within budget |
| Two jobs need exclusive lock | Submit two requests for same resource key | Only one owner receives the lock |
| Owner loses heartbeat | Kill runner while holding lease | Lease expiry triggers recovery; stale owner is fenced |
| Overlapping fault rules | Two runs hit same target and fault domain | Scheduler blocks or requires explicit coordinated config |
| Cleanup fails | Prevent injector from removing rule | Resource quarantined, withheld from new runs |
| Baseline disturbed by other test | Start load test mid-baseline | Interference detected and baseline flagged |
| Generator saturated | Run multiple profiles on one host | Achieved rate drop detected; test does not claim target rate |
| Shared data collision | Two runs update same fixture | Isolation prevents conflict or test catches collision |
| Long-waiting exclusive job | Continuously enqueue light jobs | Aging/reserved slots prevent starvation |
| Runner canceled | Cancel mid-active fault | Load stops, cleanup runs, verified before release |
| Concurrent job exits | Simultaneous cleanups | No cross-deletion of other runs' resources or artifacts |

A concurrency-control suite passes when the scheduler allocates resources accurately, prevents conflicting actions, fences stale owners, quarantines resources after cleanup failures, and proves actual per-run load.

## 24. Reporting and Conclusion Limits

Reliability experiment reports must document concurrency conditions so readers understand result confidence.

Include:
- Run ID, scenario ID, pipeline/job ID, and owner.
- Environment, namespace, target, and dependencies.
- Resource requests, granted budgets, and actual consumption.
- Other runs sharing resources during the measurement window.
- Lock/lease owners, fencing tokens, and acquire/release timestamps.
- Target load vs. achieved load.
- Active fault rules, targets, and active windows.
- Baseline, fault, recovery, and cleanup timelines.
- Telemetry gaps, interference flags, and quarantined resources.
- Per-objective `PASS`/`FAIL`/`INCONCLUSIVE` classifications.

If a run suffered uncontrolled interference, qualify conclusions accordingly. Independent, unaffected metrics may remain valid; interfered criteria must be marked `inconclusive` or re-run.

Never compare latency between an isolated run and a run sharing heavy concurrent tests without documenting conditions. Never publish maximum SUT capacity from a run where generators or dependency budgets saturated before the SUT.

## 25. Pre-Enablement Checklist for Parallel Execution

- [ ] Resources, dependencies, and fault scopes are mapped.
- [ ] Jobs are classified as parallel-safe, parallel-limited, or exclusive.
- [ ] Safe capacity, background load, and reserve capacity are measured.
- [ ] Separate budgets exist for CPU, memory, DB, network, broker, API quotas, and telemetry.
- [ ] Resource vectors or weights are assigned per job type.
- [ ] Namespaces, schemas, tenants, topics, accounts, and fixtures are isolated as needed.
- [ ] Every run has a unique ID and separate manifest.
- [ ] Exclusive actions use locks/leases with expiration and fencing.
- [ ] Fault injectors enforce scopes, TTLs, watchdogs, and cleanup.
- [ ] Baselines are protected from load or topology changes by other runs.
- [ ] Load generators are monitored for achieved rate and local saturation.
- [ ] CI enforces concurrency limits, semaphores, and exclusive resource gates.
- [ ] Canceled/timed-out jobs follow stop and cleanup workflows.
- [ ] Resources release only after verified cleanup.
- [ ] Mechanisms detect interference, starvation, and telemetry gaps.
- [ ] Reports document co-running jobs sharing resources and conclusion limits.

Limiting concurrency effectively does not mean setting every limit to one. It means knowing which resources can be shared, which require budgets, and which actions must be exclusive. When each run has its own ID, budget, data, and fault scope; when schedulers use fenced locks/leases; and when cleanup is verified before releasing resources, multiple experiments can run efficiently while preserving reliable evidence.
