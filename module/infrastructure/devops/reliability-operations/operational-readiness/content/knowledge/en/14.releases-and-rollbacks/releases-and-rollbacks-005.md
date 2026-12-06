# Defining Health Checks and Traffic-Shifting Criteria

A release may deploy successfully yet still not be ready to serve users. Having a running container, a process responding to HTTP, and a deployment controller reporting `Available` is not enough to prove the application processes transactions correctly, connects reliably to dependencies, or meets SLIs/SLOs. Shifting full traffic as soon as instances boot can expose all customers to misconfigurations, migrations, cold caches, or insufficient capacity.

Health checks provide signals about the state of the application and business flows. Traffic-shifting criteria determine when a new version may receive a portion or all of the requests. Both must be designed together: health checks must measure the right things to protect; traffic policies must use those signals to decide whether to continue, pause, or roll back.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, defining health checks and traffic-shifting criteria is part of preparing for safe releases. Services need owners, SLIs/SLOs, dashboards, alerts, runbooks, and incident response processes. An Operational Readiness Review (ORR) must inspect evidence showing that a new version only receives traffic when criteria are met, rollouts can halt when adverse signals appear, and appropriate recovery paths exist.

## 1. Purpose of Health Checks During a Release

A health check is a repeatable check to evaluate whether a component meets a defined health condition. Results can be consumed by load balancers, orchestrators, service discovery, deployment controllers, or monitoring systems.

A release needs to answer three distinct questions:

1. **Has the application started enough to begin checks?** Has the runtime finished initializing, loading configuration, and opening mandatory resources?
2. **Can the instance accept new requests right now?** Does it have capacity for its assigned traffic, is it not overloaded, and is it ready for traffic?
3. **Is the application still alive and able to make progress?** Is the process hung or stuck in an unrecoverable state requiring a restart?

These three questions typically map to startup probes, readiness probes, and liveness probes. They are not interchangeable. For instance, a slow-starting application may not yet be ready while still making progress; if a liveness check fails too early, the orchestrator may continuously restart it and prevent startup from ever completing.

Health checks are also not a complete functional test suite. An endpoint returning `200 OK` may only prove the web server still responds. Validating a release requires combining signals at the process, dependency, request, and business levels.

## 2. Distinguishing Startup, Liveness, and Readiness

### 2.1. Startup Check

A startup check determines whether the application has completed its initial bootstrap phase. It is useful for applications with long startup times due to JIT compilation, permitted migrations, model loading, configuration loading, or connection pool initialization.

A startup check should verify that mandatory initialization steps have finished and the application can begin subsequent probes. It should not report success merely because the process exists. If startup depends on an external service, clarify whether that dependency is truly mandatory to boot or can be reconnected later.

### 2.2. Liveness Check

A liveness check answers whether the process is still running and able to make progress. It typically checks the event loop, main worker, internal watchdog, or basic runtime health.

Liveness should not fail simply because an external database or API is slow. If all instances restart simultaneously when a dependency experiences an outage, the system can trigger a restart storm and worsen the incident. Use liveness to trigger restarts only when restarting is likely to recover the process.

### 2.3. Readiness Check

Readiness determines whether an instance should receive new requests. An instance may be alive yet unready because:

- Startup has not completed.
- It is draining for deployment or shutdown.
- Required configuration or secrets have not been loaded.
- Connection pools or worker pools are not ready.
- A mandatory dependency is unavailable and the feature lacks a fallback.
- The instance is overloaded or lacks safe capacity headroom.
- Required warm-up or data checks have not finished.

When readiness fails, the load balancer or service discovery should stop sending new requests to the instance according to platform mechanisms. The instance does not necessarily need to restart; it can return to ready once conditions recover.

### 2.4. Comparing the Three Probe Types

| Probe | Question | On Failure | Common Mistake |
|---|---|---|---|
| Startup | Has initial bootstrap completed? | Delays readiness/liveness checks per platform config | Using a timeout too short for startups that naturally take time |
| Liveness | Can the process still make progress? | May restart the instance after failure threshold | Checking every dependency and causing mass restarts on dependency faults |
| Readiness | Can the instance accept new traffic? | Removes instance from traffic-receiving endpoints | Checking only process liveness while ignoring serving state |

Exact names and behaviors depend on the platform. Read the semantics of the orchestrator and load balancer in use, particularly how timeouts, failure thresholds, initial delays, and pool removal times are handled.

## 3. Designing Health Check Endpoints and Checks

A health endpoint should be lightweight, stable, short-timeout, and avoid creating significant load. If every probe executes heavy queries, the monitoring system itself can increase load or trigger incident feedback loops.

### 3.1. Separating Endpoints by Purpose

An application can expose separate endpoints:

```text
/health/startup    Initialization completed
/health/live       Process making progress
/health/ready      Instance can accept traffic
/health/details    Access-controlled diagnostic details
```

Endpoint names are illustrative only. Do not expose internal details on unauthenticated health endpoints. Endpoints for load balancers can return a general status; detailed diagnostic endpoints must restrict network access, identity, and permissions.

### 3.2. Internal Checks and Dependency Checks

Readiness can include internal conditions such as:

- Required configuration is valid.
- Worker pools are initialized.
- Queue consumers are connected if required by functionality.
- Connection pools are not in a critical error state.
- The instance is not marked as draining.
- Required internal components can process requests.

Dependency checks must distinguish mandatory dependencies from optional dependencies. If a feature can run with a fallback, do not automatically mark the entire instance unready when that dependency drops. For example, a checkout service might continue showing carts when a recommendation service fails, yet cannot confirm payments if payment authorization is down.

Avoid calling every dependency on every high-frequency probe. Use monitored connection states, periodic lightweight checks, or very short-lived cached results. Enforce timeouts and circuit breakers so probes never hang.

### 3.3. Health Checks Must Not Cause Side Effects

Probes should read state or perform safe checks. Avoid creating orders, sending payments, sending emails, or writing real data on every health endpoint call.

If end-to-end validation is needed, use separate synthetic transactions with managed test accounts and test data. Synthetic tests can validate real business flows, but require cleanup, idempotency, rate limits, and separation from high-frequency health probes.

### 3.4. Returning Status and Diagnostic Information

Probe responses should be simple, consistent, and free of secrets. They can return status, timestamp, version, or safe component states. Never return connection strings, tokens, sensitive internal hostnames, stack traces, or detailed configs on public endpoints.

If a dependency check fails, internal logs should record component, error category, duration, and correlation ID; never log credentials or sensitive payloads. This helps on-call responders find the root cause without expanding information exposure.

## 4. Health Checks at the Request and Business Level

Process probes only show whether an instance can accept traffic. A version can still return errors on a specific endpoint or process data incorrectly while readiness remains green. Therefore, supplement them with external checks and business-flow checks.

### 4.1. Synthetic Checks

Synthetic checks simulate a request or request sequence from locations close to users or from an independent probe point. Examples:

- Calling the login endpoint with a test account.
- Reading an identified product.
- Creating a test order in a sandbox.
- Sending a test message and confirming consumer processing.
- Testing an endpoint through DNS, TLS, gateway, and load balancer like a real user.

Synthetic checks uncover routing, certificate, DNS, authentication, dependency, and configuration errors missed by internal probes. Run them at reasonable frequencies with dedicated test data without polluting real business metrics.

### 4.2. Post-Deploy Smoke Tests

Smoke tests run after a version is deployed to the target environment or pool. They verify core flows at a basic level: the application responds, configuration is right, essential dependencies are reachable, and representative business operations yield expected results.

Smoke tests often serve as a gate before shifting more traffic. If tests fail, keep the new version out of traffic or halt the rollout; never ignore failures simply because the deployment controller reports success.

### 4.3. Business-Flow SLIs

During canary or blue/green rollouts, track SLIs separately for the new and stable versions:

- Request success/error rate.
- Latency p50, p95, p99.
- Throughput and rejected request rate.
- Timeouts, retries, and circuit breaker states.
- Transaction or background task completion rates.
- Queue age, consumer lag, and processing errors.
- CPU, memory, connection, and thread pool saturation.

Metrics must be labeled by version, deployment, region, or canary cohort for accurate comparison. Do not use a single aggregated dashboard across all versions if it masks errors specific to the new version.

### 4.4. Data and Compatibility Checks

A version can be healthy at the HTTP level yet incompatible with schemas or data. For database, queue message, or API contract changes, verify:

- The new version can read data created by the old version.
- The old version still functions during a mixed rollout phase.
- Event/message schemas are compatible under the chosen strategy.
- Migrations have completed or supported intermediate states exist.
- No uncontrolled dual writes or duplicate processing occur.

Traffic shifting cannot fix a compatibility-breaking migration. For stateful changes, release plans must separate schema migrations, application rollouts, and cleanup into recoverable steps.

## 5. Defining Traffic-Shifting Criteria

Traffic shifting is the process of changing the percentage of requests routed to a new version. Shifting criteria must define start conditions, step increments, observation durations, stop conditions, and rollback conditions.

### 5.1. Preconditions Before the New Version Receives Traffic

Before routing traffic to a canary or blue environment, confirm:

- Deployment completed and new instances pass startup/readiness.
- Critical smoke tests and synthetic checks pass.
- Version, configuration, secrets, and feature flags match the environment.
- Mandatory dependencies are reachable with no compatibility errors.
- Dashboards, logs, traces, and alerts identify the new version.
- Capacity is sufficient to run in parallel or serve initial traffic shares.
- Runbooks, on-call responders, and rollback paths are ready.
- No active incident or change freeze prohibits shifting traffic.

If a critical precondition is missing, do not raise percentages merely to meet a release schedule. Document exceptions, authorized approvers, and mitigations if the organization permits proceeding with known risks.

### 5.2. Staged Traffic Shifting

An illustrative canary rollout:

| Stage | New Traffic Share | Objective |
|---|---|---|
| Shadow/dry run | 0% served requests; safe request mirroring possible | Verify behavior without affecting user responses |
| Small canary | 1-5% | Detect configuration errors or common faults at small scale |
| Expanded canary | 10-25% | Validate metrics with larger sample sizes and more diverse load |
| Majority | 50-75% | Test under the majority of real load and corresponding dependencies |
| Full rollout | 100% | Complete transition after guardrails pass |

Percentages and observation windows are illustrative examples. A low-traffic service may need longer windows to collect sufficient samples; a high-traffic service may need less time yet still must cover critical flows and relevant business cycles.

### 5.3. Defining Guardrails

Guardrails are thresholds or conditions determining whether a rollout can proceed or must halt. Guardrails should include:

- Error rate and latency of the new version compared against baseline or stable version.
- Critical service SLIs/SLOs.
- Transaction success rates and business errors.
- Dependency timeouts, retries, connection saturation, and queue lag.
- CPU, memory, restarts, and autoscaling behavior.
- Synthetic tests and smoke tests.
- Security, access permission, or data correctness errors.

Do not check only absolute thresholds. If baseline error rate is 0.1% and canary rises to 0.8%, that jump may be concerning even if the SLO permits up to 1%. Both absolute thresholds and relative regression thresholds can be used.

### 5.4. Ensuring Adequate Sample Size and Observation Duration

A handful of successful requests does not prove a version is stable. Define minimums for:

- Number of requests or transactions to observe.
- Minimum duration at each stage.
- Endpoints or flows that must appear in the sample.
- Wait time for metrics and logs to update.
- Background cycles to cover, such as batches, token refreshes, or scheduled jobs.

For low traffic, use controlled synthetic traffic or hold the canary longer. Never advance percentages solely because a timer elapsed without enough data to evaluate.

### 5.5. Accounting for Load and Capacity When Increasing Share

Canary is not merely a traffic percentage. Calculate total capacity when two versions run concurrently, including:

- CPU/memory and node/pod quotas.
- Database connections and query capacity.
- Queue consumers and message broker quotas.
- External dependency API rate limits.
- Cache footprint, warm-up, and key distribution.
- Network, load balancers, and connection tracking.

A new version may consume more memory or open more connections than the old version. When both run together, the system can exceed capacity even if each version passed load tests individually.

## 6. Choosing a Traffic-Shifting Strategy

### 6.1. Rolling Deployment

Rolling deployment replaces instances in batches. Each batch requires minimum healthy instances, readiness gates, and observation time. Ensure remaining capacity meets load while old nodes drain and new nodes boot.

The advantage is not needing to maintain a full parallel environment. The risk is that old and new versions run concurrently for some time, so APIs, schemas, and messages must remain compatible during the mixed phase.

### 6.2. Canary Release

Canary routes a small slice of traffic to the new version and gradually increases it per guardrails. It enables observing behavior under real traffic with bounded impact.

Canaries require cohort selection and traffic identification. If only one customer group or region is chosen, confirm it represents real workloads without introducing bias. Monitor new requests, retries, sessions, and background jobs alike.

### 6.3. Blue/Green Deployment

Blue/green maintains two relatively independent environments. The new version is verified in green before switching routing from blue to green. Switching can be fast, but requires capacity and proper state/data management.

Before cutover, verify:

- Green is warmed up and has sufficient capacity.
- DNS, load balancers, routes, or gateways can switch over and back.
- Sessions, cookies, caches, and connections are compatible.
- Both environments do not make conflicting writes to shared data.
- Database schemas support both old and new versions during the transition.
- Background workers process from only one side or use idempotency/leader election.

Not every blue/green setup allows instant rollback. If green has written data using schemas or semantics blue cannot understand, switching traffic back to blue can cause errors or data loss.

### 6.4. Shadow Traffic

Shadow traffic duplicates requests to the new version, but responses from the new version are discarded rather than returned to users. It helps check latency, errors, and read behavior under real traffic.

Do not blindly mirror writes or requests with side effects. Use sandbox data, mock dependencies, write-blocking, or safe replay mechanisms. Protect personal data and secrets in mirrored payloads; store only necessary information.

### 6.5. Feature Flags and Traffic Routing

Feature flags can enable a feature for a small user group without shifting the whole version. However, flags do not replace deployment health checks. A new code path can still fail even while instances remain ready.

Flags need owners, default states, scopes, expirations, and emergency kill switches. Track routing and flags separately so faults can be attributed to the new version, user cohort, or newly enabled feature.

## 7. Stop and Rollback Conditions

Rollouts must have clear stop criteria before starting. Waiting until a severe incident occurs to decide allows impact to spread further.

### 7.1. Stop Conditions

Example stop conditions:

- Error rate exceeds absolute thresholds or rises significantly above baseline.
- p95/p99 latency breaches SLO or shows sustained regression.
- Transaction completion rate drops or bad data appears.
- Dependency timeouts, retries, or circuit breakers spike abnormally.
- Database connections, queue age, CPU, or memory approach safety limits.
- Restart loops, crashes, OOMs, or readiness flapping occur.
- Critical synthetic tests fail.
- Security bugs, access permission errors, or incompatible migrations are detected.

Stop conditions may trigger a rollout pause, holding the current percentage, or rollback depending on severity. Not every alert demands immediate rollback; classify severity, signal reliability, and feature isolation options.

### 7.2. Pause, Rollback, and Roll-Forward

- **Pause:** stop increasing traffic share and hold current state to investigate when signals are unclear.
- **Traffic rollback:** route requests back to the stable version if the old version remains compatible with adequate capacity.
- **Deployment rollback:** remove the new version from the pool or restore the previous artifact.
- **Roll-forward:** release a new fix when rollback is unsafe or data state cannot be reverted.
- **Disable feature:** turn off a feature via feature flag if the bug lies in a new code path and disabling is safe.

Runbooks must specify who decides, which actions are automated, which require approval, and how to verify post-rollback. Shifting traffic back to the old version does not automatically undo database migrations or side effects already executed.

### 7.3. Retaining Enough Capacity for Rollback

When shifting most traffic to the new version, the old version may have scaled down or been deleted. If rollback must restore traffic immediately, ensure the old version still has artifacts, configs, secrets, capacity, and compatible dependencies.

Blue/green must retain the blue environment during the rollback window. Canary/rolling must preserve the ability to recreate the prior version and hold capacity to absorb traffic back. Never scale down the entire old pool before the release is finalized and the defined observation window closes.

### 7.4. Hysteresis and Avoiding Oscillation

If traffic policies automatically scale up on good metrics and down on bad metrics, overly sensitive thresholds can cause continuous oscillation. Use sustained threshold durations, minimum sample counts, cooldowns, and separate recovery thresholds versus trigger thresholds when appropriate. Document transitional states and behavior when telemetry is missing.

## 8. Handling Data and Sessions During Traffic Shifting

Traffic shifting is simpler for stateless services. For sessions, caches, databases, and queues, manage shared state between old and new versions.

### 8.1. Sessions and Sticky Routing

If sessions are stored in instance memory, shifting requests to another version can drop sessions or force re-logins. Sticky sessions reduce the issue but impair even load distribution and fail when instances disappear.

Prefer shared session stores or controlled stateless tokens, ensuring both old and new versions understand the same format. If session migration is needed, execute it with versioning and a compatibility window.

### 8.2. Compatible Database Migrations

An expand-and-contract process is generally safer than breaking schema changes within a single release:

1. **Expand:** add new columns or structures while the old version keeps working.
2. **Deploy compatible code:** the new version reads/writes compatibly during transition.
3. **Migrate/backfill:** migrate data in batches with verification and resumability.
4. **Switch behavior:** transition the application to the new schema or semantics once data is ready.
5. **Contract:** drop old structures only when no version or consumer needs them and the rollback window has ended.

Do not contract too early if blue/green or rollback still depends on the old version. For irreversible migrations, require backups, validation, and an approved roll-forward decision.

### 8.3. Queues and Background Workers

When two versions run concurrently, both may read from the same queue. Ensure message schemas are compatible, consumer groups are designed properly, and processing is idempotent. For exactly-once jobs, use locks, leader election, or atomic claim mechanisms.

HTTP traffic shifting does not automatically shift background workloads. Maintain a separate plan for schedulers, crons, event consumers, and batch workers to avoid duplicate processing or missed work.

### 8.4. Caching and Warm-Up

The new version may use a different cache namespace or schema. Cold caches can spike database load as soon as traffic shifts. Warm up in batches, limit miss concurrency, and monitor source load before increasing percentages. Never flush caches globally just to ensure fresh data if doing so risks a cache avalanche.

## 9. Example Rollout and Guardrails Configuration

The following YAML illustrates a canary policy. It is not a standard schema for a specific tool; thresholds must be calibrated to SLOs, baselines, and service characteristics.

```yaml
release:
  service: checkout
  version: "2026.12.1"
  strategy: canary
  initial_traffic_percent: 5
  stages:
    - traffic_percent: 5
      minimum_duration: "15m"
      minimum_requests: 1000
    - traffic_percent: 20
      minimum_duration: "20m"
      minimum_requests: 5000
    - traffic_percent: 50
      minimum_duration: "30m"
      minimum_requests: 10000
    - traffic_percent: 100
      minimum_duration: "30m"
      minimum_requests: 20000
  preconditions:
    startup_passed: true
    readiness_passed: true
    smoke_tests_passed: true
    synthetic_checkout_passed: true
    rollback_capacity_reserved: true
  guardrails:
    error_rate_max_percent: 0.5
    p99_latency_max_ms: 900
    payment_success_rate_min_percent: 99.5
    restart_count_max: 0
    dependency_timeout_rate_max_percent: 0.2
  actions:
    on_warning: pause
    on_critical: rollback_traffic
  owners:
    release: checkout-service-owner
    operations: production-oncall
    rollback_approver: incident-commander
```

Values like 5%, 20%, 50%, durations, request counts, and thresholds in this example are not direct recommendations. For low traffic, request counts might not be reached quickly; for rare endpoints, use synthetic tests or custom criteria. Error rate thresholds must distinguish baseline inherent errors from new version-induced errors.

### Traffic-Shifting Decision Flow

```mermaid
flowchart TD
    A[Deploy new version out of traffic] --> B[Startup and readiness checks]
    B --> C{Probes and smoke tests pass?}
    C -->|No| D[Keep traffic on stable version, investigate]
    C -->|Yes| E[Shift small canary share]
    E --> F[Observe SLIs, synthetics, dependencies, and saturation]
    F --> G{Sufficient duration and samples?}
    G -->|Not yet| F
    G -->|Yes| H{Guardrails met?}
    H -->|No| I[Pause or roll back by severity]
    H -->|Yes| J[Increment share by stage]
    J --> K{Reached 100% and stable?}
    K -->|Not yet| F
    K -->|Yes| L[Complete rollout, continue monitoring]
    I --> M[Analyze, fix, and re-release when eligible]
    D --> M
```

## 10. Step-by-Step Traffic-Shifting Procedure

A release process can be divided into the following phases:

### Before Deployment

1. Identify version, scope, rollout strategy, and decision-makers.
2. Confirm SLIs/SLOs, baseline, guardrails, and stop criteria.
3. Verify schema, API, message, session, and cache compatibility.
4. Confirm health endpoints, synthetic checks, and version-aware dashboards.
5. Verify rollback artifacts, configs, secrets, capacity, and runbooks.
6. Notify schedule, on-call responders, and dependent teams.

### After Deployment but Before Shifting Traffic

1. Wait for startup probes to complete.
2. Verify readiness on every instance or pool.
3. Run smoke tests and synthetic tests.
4. Check version/configuration, dependencies, and migration status.
5. Confirm telemetry has no gaps and alert routing works.

### During Traffic Shifting

1. Shift initial share per policy.
2. Monitor metrics separately for the new version and baseline.
3. Wait for sufficient duration and sample size at each stage.
4. Check critical business flows and dependency saturation.
5. Increment share only when guardrails pass and the accountable owner confirms per process.
6. Pause or roll back if stop conditions appear.

### After Reaching 100%

1. Continue monitoring throughout the rollback window.
2. Check batches, queues, scheduled jobs, and infrequent flows.
3. Retain the old version and rollback capacity per policy.
4. Review SLIs/SLOs, incidents, error budget, and user feedback.
5. Close the release only when stability criteria are met and evidence is saved.
6. Execute contraction/cleanup after the rollback window closes and old dependencies are retired.

## 11. Operating Health Checks and Traffic Policies

Health checks must be monitored as part of the production system. Probe flapping, timeouts, or inconsistent states can cause load balancers to continuously add/remove instances and induce traffic oscillations.

### 11.1. Metrics to Monitor

| Group | Suggested Metrics | Purpose |
|---|---|---|
| Probe | Startup/readiness/liveness pass rate, duration, timeouts | Detect instances failing to initialize or unstable readiness |
| Deployment | Available replicas, updated replicas, unavailable replicas | Track rollout progress and capacity |
| Routing | Traffic share by version, region, cohort | Confirm actual split matches policy |
| Application | Error rate, latency, throughput, rejected requests | Evaluate quality of the new version |
| Business | Checkout success, payment authorization, order completion | Detect business faults missed by HTTP health |
| Dependency | Timeouts, retries, pool saturation, circuit breakers | Identify cascading impact on dependencies |
| Resource | CPU, memory, restarts, queue age, connection count | Detect saturation or leaks while running concurrently |
| Synthetic | Success rate and duration by location/flow | Validate user experience from outside the system |

Attach `release_id`, `version`, `deployment`, `region`, and canary cohort labels as needed. Avoid high-cardinality labels like user ID or request ID.

### 11.2. Rollout Alerts

Alerts should clearly specify:

- Affected release ID and version.
- Current stage and traffic share.
- Which guardrail was breached, for how long, and over how many samples.
- Baseline or stable version metrics for comparison.
- Automated action already taken: pause, reduce traffic, or roll back.
- Owner, on-call route, and runbook.

If rollout pauses automatically, notify on-call personnel and save an audit event. If rolling back automatically, ensure rollback conditions are safe and verification mechanisms exist. Never allow automated traffic shifts without decision logs.

### 11.3. Runbook for Failed Probes

When readiness fails, inspect startup, config, secrets, dependencies, pools, and draining status. When liveness fails, determine whether the process is genuinely hung or merely facing a slow dependency; inspect restart counts and logs before increasing restarts. When probes flap, inspect timeouts, thresholds, CPU load, networking, and whether the probe endpoint runs heavy queries.

Do not tweak probe thresholds mid-release just to turn a deployment green without understanding the root cause. Changing thresholds can mask faults or allow unhealthy instances to receive traffic.

### 11.4. Runbook for Canary Regression

When a canary exhibits error/latency regression:

1. Pause traffic expansion and record stage, traffic share, and version.
2. Verify metrics by version, endpoint, and cohort; rule out telemetry faults.
3. Inspect deployment diffs, configs, feature flags, migrations, and dependencies.
4. Assess whether the fault affects data or side effects.
5. Choose traffic rollback, feature disable, or roll-forward per runbook.
6. Verify traffic returned to the stable pool and SLIs/SLOs recovered.
7. Record the incident/change record and decision evidence.

## 12. Example: Shifting Traffic for a New Checkout Version

Suppose checkout releases a new version modifying payment provider calls and optimizing order queries. The Service Owner defines transaction SLOs, Development prepares smoke tests and compatible migrations, Operations coordinates the canary, and Platform ensures dual-version capacity.

**Preparation:** the new version deploys with 0% traffic. Startup probes confirm runtime initialization; readiness confirms config, pools, and mandatory components are ready. Liveness checks only process progress. Synthetic tests run sandbox transactions and verify responses without creating real payments.

**5% Canary:** the router directs a small slice of requests to the new version. Dashboards separate error rate, p99 latency, payment success, database connections, and restarts by version. The team waits for sufficient requests and observation time while verifying cart view, order creation, and status lookup flows.

**Scaling to 20% and 50%:** advance only when guardrails pass. If payment timeouts rise, the team pauses and checks dependencies, retries, and connection pools. If the fault lies in the new version, roll back traffic to the stable version; if a single feature flag causes the fault and disabling it is safe, disable the feature.

**Completion:** once 100% traffic shifts to the new version, retain the old version and capacity throughout the rollback window. Continue monitoring queues, reconciliation jobs, and infrequent flows. Once SLIs/SLOs stabilize, no unresolved errors remain, and teams sign off, close the release; old schema elements are removed in a separate change after dependencies retire.

This example illustrates how health checks, synthetic tests, business SLIs, and traffic policies complement one another. Instances may be ready while the canary still fails due to transaction errors; conversely, an optional dependency failure need not pull entire instances from traffic if core functionality remains safe.

## 13. Evidence in Operational Readiness Review

ORR must verify that traffic-shifting decisions are grounded, repeatable, and assigned accountable owners. Evidence should include:

| Item | Evidence to Inspect | Readiness Question |
|---|---|---|
| Probe design | Startup/liveness/readiness semantics, endpoints, and timeouts | Do probes measure the right state and avoid restart storms? |
| Dependency policy | List of mandatory/optional dependencies, fallbacks | Could dependency failures drop traffic too broadly? |
| Synthetic/smoke | Test cases, test data, results by version | Are critical flows verified post-deploy? |
| SLI/SLO | Baselines, error budgets, latency/error/business metrics | Do guardrails reflect user quality? |
| Traffic policy | Stages, percentages, durations, minimum samples, and thresholds | Are conditions clear for advancing, pausing, and rolling back? |
| Capacity | Parallel execution calculations, dependency quotas, and rollback headroom | Are resources adequate at every stage? |
| Compatibility | Migration plans, API/message schemas, and session strategies | Can old and new versions operate concurrently? |
| Observability | Versioned dashboards, alerts, and audit events | Are traffic share and regressions visible? |
| Rollback | Artifacts, routing, configs, data compatibility, and runbooks | Can the service revert without corrupting data? |
| Ownership | Release owner, on-call, approver, and incident commander | Who decides when guardrails breach? |
| Release evidence | Deployment ID, stage history, decision log, and final outcome | Is it traceable why traffic was shifted? |

### Pre-Traffic-Shift Readiness Checklist

- [ ] Startup, liveness, and readiness are separated according to purpose.
- [ ] Probes have appropriate timeouts, thresholds, and frequencies without creating heavy load.
- [ ] Mandatory and optional dependencies are classified.
- [ ] Synthetic tests and smoke tests cover critical business flows.
- [ ] Dashboards separate metrics by version, release, and traffic cohort.
- [ ] SLIs/SLOs, baselines, guardrails, and stop conditions are agreed upfront.
- [ ] Each stage has minimum observation duration and sample count.
- [ ] Capacity suffices for old and new versions running concurrently.
- [ ] Sessions, databases, queues, caches, and background jobs are compatible during rollout.
- [ ] Actual traffic routing is verified after each percentage increase.
- [ ] On-call responders, approvers, and pause/rollback runbooks are in place.
- [ ] Rollback artifacts, configs, secrets, and capacity remain ready.
- [ ] A rollback window and release closure criteria exist.
- [ ] Decision evidence and outcomes are recorded by release ID.

If a critical condition is unmet, record the risk, owner, and mitigations. Never treat a green deployment status as sole proof of readiness.

## 14. Common Mistakes

- **Using one endpoint for all probes:** liveness checks the database and triggers mass restarts on database outages. Separate purposes and dependency policies.
- **Readiness checking only the process:** instances lacking config or pools still receive traffic. Verify actual serving conditions.
- **Overly heavy probes:** each health check executes deep queries and amplifies load. Use lightweight checks with appropriate timeouts and intervals.
- **Shifting 100% immediately after deploy:** misses bugs that appear only under real traffic. Use stages and guardrails.
- **Advancing percentages with insufficient samples:** a few successful requests are unrepresentative. Enforce minimum duration and sample counts.
- **Tracking only aggregate metrics:** canary errors are masked by the stable version. Segment metrics by version/cohort.
- **Relying solely on HTTP success:** business transactions can fail even when APIs return 200. Track business SLIs and synthetic flows.
- **Omitting parallel capacity calculations:** two versions running concurrently can exceed database or dependency quotas. Calculate total capacity and headroom.
- **Ignoring background jobs:** HTTP traffic shifts while old and new consumers still process messages. Manage workers/schedulers separately.
- **Rolling back without considering data:** old versions may fail to read new schemas or undo side effects. Use compatible migrations and roll-forward when needed.
- **Disabling probes or loosening thresholds to push rollouts forward:** masks unhealthy states. Investigate root causes and change policies through review.
- **Not retaining rollback capacity:** the old version cannot absorb traffic back when needed. Maintain artifacts, configs, and resources during the rollback window.
- **Not recording traffic-shifting decisions:** hard to trace who raised percentages and based on which metrics. Log audit events and release history.

Health checks and traffic-shifting criteria form a release control mechanism from application startup until receiving full traffic. When probes measure the right state, synthetic tests validate business flows, guardrails rest on SLIs/SLOs, and every stage has clear advance or stop criteria, the team can bound fault impact and execute controlled rollbacks. Evidence from dashboards, rollout histories, runbooks, and owner decisions enables ORR to confirm the service is ready to receive production traffic.
