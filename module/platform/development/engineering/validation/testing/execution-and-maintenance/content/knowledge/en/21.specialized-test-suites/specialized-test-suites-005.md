# Orchestrating Initialization and Recovery in Reliability Testing

Reliability testing does not merely verify that a system works when every dependency is healthy. It also checks how services start up, detect unready states, withstand failures, recover, and continue processing accurately after an incident ends. If tests start before the environment stabilizes or confirm recovery solely by checking that a process restarted, results are easily skewed.

A reliability test scenario needs an orchestrator with clear lifecycle management: preparing a baseline, initializing dependencies in dependency order, waiting for readiness, injecting faults within permitted scope, observing reactions, recovering, and verifying business invariants. Each step has timeouts, state transition criteria, evidence, and compensating actions on failure.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, orchestrating initialization and recovery makes reliability scenarios repeatable, recovery times measurable, and fault impacts traceable. This lesson presents how to design lifecycle orchestration for integration test environments, distributed systems, and CI/CD pipelines.

## 1. Objectives of orchestration in reliability testing

Orchestration is the management of order, state, timing, and ownership across components participating in a test scenario. It can control services, containers, databases, brokers, mock servers, fault injectors, workload generators, and evidence collectors.

An orchestrator must answer:

- Which components must start before which other components?
- When is a service genuinely ready to receive traffic?
- What conditions allow starting workloads or fault injection?
- When faults occur, what state must the system retain for investigation?
- Should recovery occur via restart, failover, rollback, or restore?
- What criteria prove the system has recovered to an acceptable state?
- If the orchestrator or runner itself fails, who cleans up leftover resources?

The ultimate goal is not merely making tests pass. Tests must prove the system meets defined targets, such as maintaining essential functions when a dependency loses connectivity, recovering within RTO limits, and not losing data beyond RPO.

## 2. Distinguishing startup, readiness, liveness, and recovery

Lifecycle signals have distinct meanings:

| Concept | Question to answer | Example |
|---|---|---|
| Startup | Has the process/container started running? | PID exists, container is in running state |
| Readiness | Can the service accept the type of traffic being tested? | API reports ready, schema has migrated |
| Liveness | Is the process still alive and making progress? | Health endpoint is not deadlocked |
| Dependency health | Are mandatory dependencies responding? | Database query, broker metadata request succeed |
| Business readiness | Is the system ready to process the business flow under test? | Can create an order and receive a valid result |
| Recovery | After an incident, have functions and data returned to an acceptable state? | Requests succeed, backlog drains, data invariants hold |

A running process does not mean the service is ready. An API may open a port before connecting to the database, warming caches, or completing migrations. Similarly, a health endpoint may return 200 while critical business flows still fail.

Kubernetes distinguishes startup, readiness, and liveness probes. Startup probes give applications time to initialize; readiness determines whether a pod should receive traffic; liveness detects containers needing restarts. Do not use liveness to react to every dependency outage, as repeated restarts can worsen incidents. Choose probes based on the exact condition they are meant to verify.

## 3. Defining objectives and pass criteria before running

A reliability test must clearly describe the simulated incident, impact scope, expected behavior, and recovery criteria.

Example database failover test scenario:

- Baseline: API creates and queries records successfully.
- Fault: primary database becomes unavailable in an isolated test environment.
- Expected behavior: application detects errors and switches to a replica/new primary per configured mechanism.
- Recovery criteria: API continues processing requests, committed data remains intact, no duplicate records outside contract occur.
- Time objective: recovery time does not exceed the defined RTO.
- Evidence: fault timestamp, health transitions, failover events, request outcomes, database role, and reconciliation report.

Do not start with "the service must self-heal." Translate requirements into observable assertions: which endpoints must work, which requests are accepted, which data must remain, which backlog must return to threshold, and from which point time is measured.

## 4. Designing a scenario lifecycle

A common lifecycle:

~~~mermaid
flowchart TD
    A["Create run and ownership metadata"] --> B["Preflight and baseline checks"]
    B --> C["Start dependencies in order"]
    C --> D["Wait for readiness gates"]
    D --> E["Run baseline workload"]
    E --> F["Capture baseline evidence"]
    F --> G["Inject bounded fault"]
    G --> H["Observe degraded behavior"]
    H --> I["Trigger or await recovery"]
    I --> J["Wait for recovery gates"]
    J --> K["Verify data and business invariants"]
    K --> L["Capture final evidence"]
    L --> M["Cleanup run-owned resources"]
    M --> N["Publish execution summary"]
~~~

Each step needs defined inputs and outputs, an accountable owner, per-step and overall deadlines, completion conditions, failure categories, diagnostics to collect, and compensating or cleanup actions.

The orchestrator should not treat all errors as the same type. Startup timeouts, unavailable dependencies, assertion failures, recovery timeouts, and cleanup failures must be recorded separately so operators know which part of the lifecycle failed.

## 5. Defining dependency graphs and startup order

Distributed systems typically have dependency relationships. For example, API depends on database and broker; worker depends on broker; gateway depends on API; test workload depends on gateway.

Represent these relationships as a directed acyclic graph (DAG) if there are no dependency cycles:

~~~text
Database ───────┐
                ├──> API service ───> Gateway ───> Test workload
Message broker ─┘          │
                           └──> Background worker
Mock provider ────────────────────────────────┘
~~~

Start in topological order: foundational dependencies first, dependent services next, workload last. Independent dependencies can start in parallel, but move to the next step only after required readiness gates pass.

If the dependency graph contains cycles, resolve them via bootstrap mode, service discovery, delayed initialization, or an intermediate coordinator. Do not resolve cycles with long sleeps because startup order and timing remain unguaranteed.

## 6. Preflight before initialization

Preflight confirms the environment meets conditions to run the scenario and has no interfering leftover state from prior runs.

Minimum checks:

- Run ID, commit/build ID, test suite revision, and environment are assigned.
- Permissions to create/delete resources exist in the right namespace.
- Ports, volumes, schemas, queues, tenants, and test accounts are not occupied by another run.
- Images, binaries, and dependency versions match configuration.
- Secrets are provisioned from managed stores and not logged.
- Fault injector targets only the intended test environment.
- Clock/time synchronization is adequate to measure event ordering.
- Log collectors and artifact storage are ready.
- No old jobs hold locks or resources in the same namespace.

If preflight fails, stop before injecting faults. Do not automatically reset a shared environment to "clean up"; clean up only resources owned by the current run or escalate to the owner.

## 7. Creating run context and resource namespaces

Each run needs a context containing immutable identifiers and configuration:

~~~yaml
run:
  id: REL-RUN-241
  build: 4.8.0-rc2
  commit: 8f31a2c
  environment: reliability-test
  worker: worker-02
  scenario: database-primary-failover

resources:
  namespace: qa-rel-run-241
  database_schema: qa_rel_run_241
  queue_prefix: qa.rel-run-241
  artifact_prefix: reliability/REL-RUN-241

timeouts:
  startup_seconds: 120
  readiness_seconds: 90
  fault_observation_seconds: 45
  recovery_seconds: 180
  cleanup_seconds: 60
~~~

This is an illustrative configuration containing no credentials. Every created resource should carry a run ID or owner label. Configuration is captured into metadata at start so subsequent steps do not read mutable values mid-run.

Do not use namespaces based solely on branch names. Two commits or two workers on the same branch can run concurrently. Use run IDs, worker IDs, or unique CI-issued IDs.

## 8. Initializing along the dependency graph

The orchestrator should execute independent dependencies in parallel while waiting sequentially on dependent ones.

Example:

1. Create network, volumes, and namespace.
2. Start database and message broker.
3. Wait for database to accept queries and broker to accept metadata requests.
4. Run migrations/seeds at the exact version.
5. Start API service and worker.
6. Wait for API and worker readiness.
7. Start gateway, mock providers, and telemetry collectors.
8. Run a smoke transaction.
9. Allow fault injection only after the smoke transaction passes.

Do not treat a successful start command return as readiness. Start commands only confirm initialization requests were accepted. The orchestrator must verify actual dependency and service states.

If a dependency fails to initialize, stop dependent branches, retain diagnostics, and clean up allocated resources in reverse dependency order.

## 9. Multi-tier readiness gates

A readiness gate should verify all conditions needed by the next step, not just an open port.

It can be divided into tiers:

1. **Process gate:** process/container exists and is not in a restart loop.
2. **Network gate:** DNS, port, and TLS handshakes work.
3. **Dependency gate:** database, broker, cache, or providers respond.
4. **Application gate:** health endpoint reports ready and no required startup tasks remain.
5. **Business gate:** a small smoke transaction completes and data reads back accurately.
6. **Observability gate:** log/metric/event collectors receive data from the run.

Not every test needs all tiers. Choose gates based on scenario goals. For instance, database failover tests need to check role/replication state before generating workload, whereas startup degradation tests may intentionally start workload while a dependency is not yet ready.

Readiness gates must be observable conditions with timeouts and clear failure messages.

## 10. Waiting for readiness with deadline-bounded polling

Fixed sleeps create two issues: waiting longer than needed when services start fast, or starting tests too early when services start slowly. Use polling with a total deadline and backoff intervals.

Pseudocode:

~~~java
long deadlineNanos = System.nanoTime() + startupTimeout.toNanos();
long delayMs = 200;

while (true) {
    long remainingNanos = deadlineNanos - System.nanoTime();

    if (remainingNanos <= 0) {
        throw new StartupTimeoutException(serviceName);
    }

    ReadinessResult result = probe.check(
        Duration.ofNanos(Math.min(
            remainingNanos, Duration.ofSeconds(3).toNanos()
        ))
    );

    if (result.isReady()) {
        return;
    }

    if (result.isPermanentFailure()) {
        throw new StartupException(result.reason());
    }

    long waitNanos = Math.min(
        TimeUnit.MILLISECONDS.toNanos(delayMs),
        Math.max(1L, deadlineNanos - System.nanoTime())
    );
    TimeUnit.NANOSECONDS.sleep(waitNanos);
    delayMs = Math.min(delayMs * 2, 2000);
}
~~~

This is Java pseudocode, assuming Duration and TimeUnit are imported. Probes must honor the passed request timeout so a single check does not exceed the deadline. Use `System.nanoTime` for elapsed time so wall-clock adjustments do not skew deadlines; if the thread is interrupted, translate that signal into phase cancellation and preserve interrupt status per runner convention. In real implementations, log each probe status, response time, and failure reason. Do not retry indefinitely or increase startup timeouts just to turn pipelines green.

## 11. Health checks in Docker Compose and Kubernetes

Docker Compose can use healthchecks to determine when a container meets check conditions; dependencies can declare **condition: service_healthy** to wait until a service is marked healthy before starting dependent services.

~~~yaml
services:
  database:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test_user -d test_db"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    build: .
    depends_on:
      database:
        condition: service_healthy
~~~

Healthchecks must verify conditions actually required by the API. **pg_isready** checks whether PostgreSQL accepts connections; it does not prove schema migrations, permissions, or seed data are ready. Those conditions require additional gates in the application/test harness.

In Kubernetes:

- Startup probes give applications time to finish initialization.
- Readiness probes determine whether pods receive traffic via Services.
- Liveness probes detect containers needing restarts when processes stop functioning properly.

Readiness should not depend on all external systems in a way that removes all pods from traffic during an outage where the application is designed to degrade gracefully. Probes must reflect the service's actual operational policy.

## 12. Baseline before fault injection

A baseline is the reference state for comparing behavior before, during, and after fault injection.

Before injecting faults:

- Send a workload representative of the functionality under test.
- Record throughput, latency, and error rate.
- Check database replication/role and broker consumer lag if relevant.
- Save record counts, checksums, or business invariants to reconcile.
- Record health status of each service.
- Confirm collectors are receiving logs, metrics, and traces.
- Confirm no setup or cleanup errors remain from prior steps.

The baseline must remain stable for a defined duration or request count. If the baseline is already failing, do not proceed with fault injection because pre-existing failures cannot be separated from fault impacts.

## 13. Planning bounded fault injection

Fault injection must be deliberate, with defined targets, duration, blast radius, and stop conditions.

Describe faults via configuration:

~~~yaml
fault:
  id: FAULT-DB-01
  type: database-primary-unavailable
  target: database-primary
  duration_seconds: 30
  scope: test-namespace-only
  expected_behavior:
    - api-degrades-with-bounded-errors
    - failover-starts
  abort_if:
    - target-outside-test-namespace
    - unrelated-service-error-rate-exceeds-threshold
    - control-plane-unreachable
~~~

Run faults only on dedicated environments or where reliable target scoping exists. Verify targets by resource ID/label before execution. Do not use generic service names if they could accidentally target production or another team's environment.

Define abort conditions independently of test assertions. If errors exceed blast radius, the orchestrator must stop fault injection and transition to emergency recovery/cleanup.

## 14. Synchronizing workload and fault injection

Faults must be injected during the right measurement window. If a fault occurs before the workload starts, tests may fail to observe degraded behavior. If the workload finishes before the fault, the scenario has no value.

A sequence:

1. Wait for readiness gates to pass.
2. Start workload and confirm steady traffic.
3. Record baseline window.
4. Mark fault start event.
5. Activate fault.
6. Continue workload during the observation window.
7. Record fault end event.
8. Trigger or await recovery.
9. Continue workload through the recovery window.
10. Stop workload and aggregate results.

Every request should carry run ID, scenario ID, and correlation ID to distinguish pre-fault, in-fault, and post-recovery requests. Use monotonic clocks to measure durations inside runners; synchronize UTC timestamps to correlate logs across services.

## 15. Distinguishing degraded mode and total outage

Not all reliability tests expect the system to keep serving full functionality. Some capabilities may be restricted when a dependency drops.

Examples:

- When cache drops, the API may query the database more slowly while still returning valid data.
- When broker drops, the API may reject commands needing event publication or write to a transactional outbox for later delivery.
- When a recommendation service drops, core checkout flows can still operate.
- When one replica drops, traffic shifts to other replicas.

Scenarios must define essential functions, degradable functions, and acceptable errors. Assertions should measure error budgets during the fault window rather than requiring every request to succeed.

Do not count a fallback as successful if it returns stale data or drops side effects required by the business contract.

## 16. Choosing recovery strategies

Recovery actions depend on failure types and system architecture.

| Recovery strategy | Impact | What to verify |
|---|---|---|
| Restart process/container | Reinitializes process | Readiness, restored state, no restart loop |
| Recreate instance | Provisions new instance | Config/volumes/identity match |
| Failover | Switches to another replica/leader | New role, replication lag, write availability |
| Rollback | Reverts to prior version/config | Compatibility and already-written data |
| Restore backup/snapshot | Recovers data from copy | RPO, consistency, and restore time |
| Replay messages/events | Reprocesses backlog | Idempotency, ordering, and duplicate handling |
| Rebuild cache/index | Regenerates derived state | Source data correctness and cache warm-up |
| Compensating action | Reverses business effect via compensation | Business invariants and audit trail |

Do not assume restart equals recovery. Restarts can lose in-memory state, trigger replays, or create duplicate side effects. Tests must verify post-recovery outcomes, not merely that a restart command succeeded.

## 17. State-machine recovery orchestration

Recovery should have explicit states and clear transition conditions:

~~~mermaid
stateDiagram-v2
    [*] --> Healthy
    Healthy --> FaultInjected
    FaultInjected --> Degraded: observe expected impact
    Degraded --> RecoveryRequested: fault removed or action triggered
    RecoveryRequested --> Recovering: recovery accepted
    Recovering --> Verifying: components report ready
    Verifying --> Recovered: business and data checks pass
    Verifying --> RecoveryFailed: invariant or deadline failed
    Recovering --> RecoveryFailed: recovery timeout
    RecoveryFailed --> ManualIntervention
    Recovered --> [*]
~~~

Every transition needs an event, timestamp, actor, and evidence reference. Never transition from Recovering to Recovered simply because a container is running. Recovery gates for dependencies, business operations, data, and backlogs must pass.

If recovery actions may be re-invoked, design them idempotently. If not idempotent, the orchestrator must check actual current state before re-issuing commands.

## 18. Post-recovery readiness differs from initial readiness

After recovery, a service may return health 200 while still holding backlogs, cold caches, unsynced replicas, or lagging workers. Recovery gates must verify both serving state and stability state.

Example gates:

- New instance is registered in service discovery.
- Readiness probes pass continuously for a specified count or duration.
- Database primary/leader holds the right role and replication lag is below threshold.
- Broker consumer groups are active and backlog drains in the expected direction.
- Caches/indexes are warmed or safely rebuildable.
- API smoke transaction completes.
- No duplicate or missing business events occur.
- Error rate and latency return within acceptable thresholds.
- No mandatory recovery tasks or migrations remain running.

Steady readiness over an observation window can be required instead of a single passing probe. Thresholds must match SLAs and system traits; do not wait for "all metrics equal 0" if that is unrealistic.

## 19. Measuring RTO and RPO

RTO (Recovery Time Objective) is the maximum target time to restore service after an incident. RPO (Recovery Point Objective) is the maximum acceptable data loss, often expressed as a data time window.

In tests, define measurement milestones:

- Fault start: timestamp when the fault actually applies.
- Detection time: timestamp when the system detects the fault.
- Recovery start: timestamp when recovery triggers.
- Service restored: timestamp when essential functions work again.
- Stable recovery: timestamp when the system maintains stability per gates.
- Data recovery point: latest data timestamp confirmed intact after recovery.

Example:

~~~text
fault_started_at       = 10:00:00
fault_detected_at      = 10:00:08
recovery_started_at    = 10:00:12
service_restored_at    = 10:00:47
stable_recovery_at     = 10:01:05

detection_time         = 8 s
recovery_duration      = 35 s
time_to_stable         = 65 s
~~~

Define whether RTO measures up to service restored or stable recovery. Both can be reported to avoid ambiguity. RPO is measured by reconciling records/events confirmed before the fault against data remaining after recovery; never infer RPO solely from restart duration.

## 20. Verifying data integrity after recovery

A service can be ready while data is lost, duplicated, or inconsistent. After recovery, verify business invariants:

- All transactions confirmed committed before the fault remain intact.
- Records are not duplicated beyond published semantics.
- Foreign key relationships or aggregate consistency remain valid.
- Emitted events reconcile with business state.
- No acknowledged commands lost side effects.
- Outbox/inbox holds no abnormal pending states.
- Sequences/versions did not regress or create illegal gaps.
- Checksums or counts per namespace match baseline.

With eventual consistency, wait up to a defined deadline before concluding data is missing. Record query timestamps and intermediate states. Do not extend waits indefinitely just to eventually obtain a passing result.

## 21. Recovering backlogs and asynchronous messages

After broker outages or worker restarts, messages may be redelivered, processed twice, or queued in backlogs. Recovery gates should observe:

- Queue depth or consumer lag.
- In-flight message counts.
- Redelivery counts and dead-letter counts.
- Backlog processing rate.
- Idempotency keys/event IDs.
- Ordering by partition/key if guaranteed by the system.
- Outbox/inbox and retry queue states.

Do not wait only for queue depth to hit 0 if the system continuously receives new messages. Set thresholds on lag, drain rate, or stabilization duration. Verify critical test-run messages reached terminal states with correct corresponding business state.

## 22. Failover, leader election, and split brain

In leader/primary systems, failover must verify the new node genuinely holds authority and the old node cannot continue concurrent writes.

Checks:

- One valid leader is elected per system mechanism.
- Old node is fenced or loses write authority.
- Clients update endpoints/connections to the new leader.
- Replication lag and committed data stay within bounds.
- In-flight requests during failover have clearly categorized outcomes.
- No two writers simultaneously accept writes within the same data scope.
- When the old node returns, it rejoins properly without overwriting newer data.

Do not conclude failover succeeded solely because a replica promoted. Verify client behavior and data post-switchover. Split brain is a severe bug requiring explicit assertions when architecture carries that risk.

## 23. Rollback and restore require data control

Version rollback and backup restore are distinct operations. Rollback swaps code/config; restore reverts data to a snapshot or recovery point. Both can lose changes written after a checkpoint.

Before running:

- Save snapshots or baselines per test procedure.
- Record versions/schemas and compatibility matrices.
- Identify which data may be lost per RPO.
- Ensure the restore target is the test namespace.
- Verify permissions and storage capacity.
- Save backup checksums/manifests.

After running:

- Verify schemas/versions.
- Reconcile committed data.
- Check whether migrations can continue running.
- Verify services and consumers read data accurately.
- Document which records were recovered, lost, or require replay.

Never restore snapshots into shared or production databases. Use isolated environments and verify target identity before running restore commands.

## 24. Recovery of the test harness and orchestrator itself

The orchestrator itself can crash, time out, or lose connectivity. If the entire lifecycle exists only in runner memory, losing the runner loses resource state and recovery steps.

Resilient controller design requires:

- Persisting run state and resource IDs in external storage.
- Writing events after every critical transition.
- Using leases/heartbeats for resource owners.
- Supporting resume from verified checkpoints.
- Setting deadlines for each phase and the overall run.
- Distinguishing transition retries from creating new resources.
- Having a janitor clean up orphaned resources when leases expire.
- Persisting artifacts continuously instead of waiting until run end.

When resuming, read actual resource state before repeating create/start/restore commands. Never assume a previous command failed merely because the runner missed a response; the resource may have been created successfully.

## 25. Idempotency, ownership, and fencing in orchestration

Orchestration actions can be re-sent due to network timeouts or runner retries. Thus, create/start/stop/cleanup need clear semantics.

- Use run ID as an idempotency key for resource creation.
- Record resource IDs immediately after creation.
- Check whether a resource already exists before recreating it.
- Allow only the current owner to stop/delete resources.
- Use expiring leases so lost owners do not hold rights forever.
- Use fencing tokens/versions if stale controllers might keep writing.
- Clean up by exact ID or full labels, never broad names.
- Store action results and retry counts.

Idempotent cleanup allows retries when a runner is unsure whether deletion succeeded. However, "resource not found" counts as success only after verifying the exact target and ensuring no other resource with the same name was created by another owner.

## 26. Collecting observability across the lifecycle

A reliability run must correlate events from the orchestrator to services and dependencies.

Metadata should include:

- run_id, scenario_id, phase, and attempt.
- commit/build/image digest.
- environment and resource namespace.
- fault_id, target, and start/end timestamps.
- service instance, pod/container ID, and node.
- correlation ID, trace ID, and request ID.
- recovery action, actor, and outcome.
- readiness probe results and health transitions.
- artifact references and cleanup summary.

Collect logs, metrics, traces, and events. Key metrics can include startup duration, readiness duration, detection time, error rate, latency, restart count, failover duration, replication lag, queue lag, recovery duration, and orphan resource count.

Do not log secrets, tokens, or sensitive payloads. Redact at the collector before storing artifacts. Use UTC timestamps to correlate systems while using monotonic clocks on runners to measure elapsed duration.

## 27. Emergency stops and abort conditions

Fault injection needs abort conditions independent of test assertions. Stop faults immediately when:

- Target is no longer inside the allocated namespace.
- Control plane or fault injector loses ability to identify targets.
- Failures spill over to out-of-scope services.
- Error rate or latency exceeds defined safety thresholds.
- Data loss or corruption exceeds permitted bounds.
- Recovery fails to start within time limits.
- Signs of split brain or multiple writers appear.
- Orchestrator loses control over resources.

Abort flows should halt faults, trigger safe recovery actions, collect diagnostics, and record ABORTED or SAFETY_STOP status. Do not mark pass just because the system eventually came back online; the scenario stopped because safety conditions were violated.

## 28. Post-scenario cleanup

Cleanup must run whether tests pass, fail, time out, or abort.

Reference order:

1. Stop workload generators.
2. Remove fault injection and verify targets return to normal.
3. Wait for in-flight operations to reach terminal states or log pending ones.
4. Collect final diagnostics before deleting dependencies.
5. Close consumers, subscriptions, connections, and listeners.
6. Delete run-owned resources in reverse dependency graph order.
7. Verify resources are released.
8. Save cleanup summary and any leftover IDs.
9. Close log/trace collectors.
10. Publish execution summary.

Never delete databases or queues before collecting necessary evidence. If cleanup fails, keep the test result as primary and record the cleanup failure separately. Use TTLs/janitors to reclaim leftover resources if runners crashed.

## 29. End-to-end orchestration example

A scenario verifying worker recovery after a broker outage can run as follows:

1. Create run context, isolated broker namespace, and database schema.
2. Start database and broker; wait for readiness.
3. Start API and worker; confirm consumer subscriptions are active.
4. Send baseline commands and verify business records and corresponding events.
5. Start steady workload and record queue lag, latency, and error rate.
6. Stop broker within the test namespace per fault plan.
7. Continue sending requests per defined degraded contract; record accepted/rejected clearly.
8. Restart broker or fail over to standby node per scenario.
9. Wait for broker readiness, consumer reconnect, and backlog drain start.
10. Verify critical events processed, no committed records lost, and duplicates handled per idempotency contract.
11. Wait for lag/error rate to return to steady thresholds within recovery window.
12. Collect logs, metrics, traces, and clean up run resources.

Scenarios must distinguish commands confirmed by the API before the outage from commands rejected during the outage. Only operations accepted under contract are used to evaluate data loss. If the API returns 202, track operations to terminal states rather than treating accepted as completed.

## 30. Common mistakes

**Waiting only for container running:** tests start before services are ready. Use readiness gates covering dependencies and business flows.

**Using fixed sleeps:** startup time varies with load. Poll with deadlines and log probe states.

**Using liveness to check dependencies:** dependency outages trigger continuous container restarts. Separate liveness and readiness.

**Starting services before dependencies:** startup races make tests flaky. Use dependency graphs and readiness gates.

**Injecting faults before baseline:** no reference state to compare against. Verify baseline before injection.

**Unbounded fault targets:** can impact other environments. Verify namespace/owner and abort conditions.

**Treating restart as recovery:** processes restart while data or backlogs remain broken. Verify business invariants and recovery gates.

**Not measuring RTO/RPO:** cannot evaluate recovery targets. Define timing milestones and reference data before testing.

**Blindly retrying recovery actions:** creates duplicate resources or corrupts state. Check actual state and idempotency before retrying.

**Ignoring worker backlogs:** API is healthy while events remain unprocessed. Check consumer lag and business state.

**Not guarding against split brain:** old node keeps writing after failover. Check fencing and leader authority.

**Orchestrator crash loses resource IDs:** cannot clean up or resume. Store run state and resource metadata outside the process.

**Cleanup before diagnostics:** evidence is lost. Collect logs/metrics/traces before deleting resources.

## 31. Initialization and recovery orchestration checklist

**Before running**

- [ ] Reliability objectives, expected behaviors, and pass criteria defined.
- [ ] Run ID, scenario ID, commit/build, and dedicated namespace assigned.
- [ ] Dependency graph and startup order mapped.
- [ ] Startup/readiness/liveness/business gates defined.
- [ ] Per-phase timeouts and overall deadline configured.
- [ ] Fault injector target and abort conditions verified.
- [ ] Baseline data, health, latency, and error rate captured.
- [ ] Log/metric/trace collectors confirmed ready.

**During initialization and fault**

- [ ] Dependencies started in order and genuine readiness awaited.
- [ ] Smoke transaction run before fault injection.
- [ ] Fault start/end and target identity recorded.
- [ ] Blast radius bounded and abort thresholds monitored.
- [ ] Run/correlation IDs attached to requests and events.
- [ ] Degraded behavior collected during observation window.

**During recovery**

- [ ] Recovery action, actor, and start time recorded.
- [ ] Process, dependency, and business readiness verified.
- [ ] RTO measured per defined milestones.
- [ ] Data reconciled to evaluate RPO.
- [ ] Duplicates, missing events, backlogs, and replication lag checked.
- [ ] Stability awaited across recovery window.

**After running**

- [ ] Diagnostics collected before cleanup.
- [ ] Workloads stopped and faults removed.
- [ ] Owned resources cleaned up in reverse order.
- [ ] Verified no orphan processes, subscriptions, locks, or resources remain.
- [ ] Artifact manifest, recovery timeline, and cleanup summary saved.
- [ ] Startup, fault, recovery, and cleanup failures categorized separately.

## 32. Operational principles

Orchestrating initialization and recovery in reliability testing must uphold these principles:

1. **Stateful lifecycle:** every phase has inputs, outputs, owner, deadline, and transition criteria.
2. **Ordered dependencies:** start along the graph and proceed only after relevant readiness gates pass.
3. **Meaningful readiness:** distinguish process, dependency, application, and business readiness.
4. **Baseline before fault:** confirm system stability and capture reference data.
5. **Bounded faults:** target, duration, blast radius, and abort conditions are verified.
6. **Criteria-driven recovery:** restarts/failovers/restores must pass functional and data gates.
7. **Measurable RTO/RPO:** define timing milestones and data checkpoints before running.
8. **Safe resumable orchestration:** persist state, resource IDs, leases, and action results.
9. **End-to-end evidence:** logs, metrics, traces, and events link to run/scenario.
10. **Ownership-based cleanup:** collect diagnostics first, delete only run-owned resources, and verify post-cleanup.

When startup, fault injection, and recovery are orchestrated via explicit states and observable conditions, reliability tests can reproduce identical scenarios, measure recovery times, and prove data remains intact after incidents. This helps teams distinguish initialization bugs, degradation bugs, recovery bugs, and cleanup failures, enabling maintenance decisions grounded in per-run evidence.
