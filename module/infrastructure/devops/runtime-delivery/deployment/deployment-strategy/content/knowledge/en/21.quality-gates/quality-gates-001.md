# Defining Pre-Deployment, In-Deployment, and Post-Deployment Quality Gates

## 1. How Do Quality Gates Protect a Release?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. A deployment strategy describes how versions are replaced and traffic is shifted; a quality gate defines what evidence must be met before a release can proceed.

A quality gate is a verifiable condition tied to a stage and a release decision. A gate can run automatically in CI/CD, be evaluated by an observability system, or require approval from an accountable person. The goal is to detect failures before the blast radius grows, stop the rollout when bad signals appear, and confirm the release behaves properly after receiving real traffic.

A pipeline can build successfully while the artifact is not yet safe for production. Unit tests can pass while a migration is incompatible with the old version. A Pod can be Ready while business requests still fail. A Canary can have a low error rate while the sample count is too small to conclude. Therefore, release quality must be evaluated across all three stages:

- **Pre-deployment:** confirm that the artifact, tests, configuration, security, data, capacity, and recovery plan are ready.
- **In-deployment:** confirm that each rollout step, health, routing, warm-up, traffic, and metrics do not breach guardrails.
- **Post-deployment:** confirm that the release continues operating in production, business logic is correct, no residual errors remain, and the observation window can be closed.

After this lesson, learners can:

1. Explain the role of quality gates in the release process.
2. Distinguish between pre-deployment, in-deployment, and post-deployment gates.
3. Build PASS, FAIL, WAIT, and controlled exception criteria.
4. Select appropriate evidence and data sources for each gate.
5. Set thresholds based on SLOs, baselines, and risk levels.
6. Combine automated testing, canary analysis, and manual approvals.
7. Design pause, abort, rollback, or roll-forward behaviors.
8. Apply gates to Recreate, Rolling Update, Blue-Green, and Canary.
9. Record decisions, approvers, and release evidence.

## 2. What Components Should a Good Quality Gate Have?

A gate should not be just a "checked" statement. It needs clearly defined conditions, input data, evaluation timing, and actions when criteria are not met.

Each gate should describe:

| Component | Question to Answer |
|---|---|
| Objective | What type of risk does the gate prevent? |
| Scope | Which service, release, environment, or cohort does it apply to? |
| Condition | What criteria must be true? |
| Evidence source | Which test report, scan, metric, log, trace, or approval proves it? |
| Threshold | What is the quantitative threshold or qualitative criterion? |
| Evaluation window | Over how long, and with how many samples, is it measured? |
| Owner | Who owns the criteria and who decides on exceptions? |
| Result | PASS, FAIL, WAIT, or SKIP per policy? |
| Action | Continue, wait, pause, abort, rollback, or roll forward? |
| Audit | Where are the release ID, timestamp, result, and evidence stored? |

For example, a "Canary error rate" gate must specify which service and release, which candidate traffic is counted, which stable or baseline it is compared against, how long the measurement window is, what the minimum sample size is, which error threshold triggers a pause, and who is authorized to override.

### 2.1. PASS, FAIL, WAIT, and SKIP

Clear result statuses should be defined:

- **PASS:** sufficient evidence exists and all mandatory conditions are met.
- **FAIL:** evidence shows a violation of a mandatory condition.
- **WAIT:** insufficient samples, telemetry not yet ready, or a task is still running.
- **SKIP:** the gate does not apply under a defined policy and a reason is recorded.

WAIT is not PASS. A timeout while in WAIT should not automatically turn into PASS. Depending on risk level, a timeout should make the gate FAIL or hold the release in a state requiring human action.

SKIP must not be used to bypass a failing gate. For example, if a release makes no database changes, the migration gate can be marked not applicable according to release metadata. If a release includes a migration but the migration job has not run, it cannot be marked SKIP just to let the pipeline continue.

### 2.2. Hard Gates and Advisory Gates

A **hard gate** blocks the release when not met. Examples:

- Mandatory unit/integration tests fail.
- Image is unsigned or provenance is invalid per policy.
- Migration breaks compatibility with the running version.
- Critical vulnerabilities exceed the acceptable threshold.
- Canary violates the error budget or business guardrails.
- No recovery plan exists for a high-risk data change.

An **advisory gate** provides warnings or information for operators to consider. Examples:

- Coverage drops slightly but remains above the minimum threshold.
- A non-blocking warning that does not yet affect runtime.
- Release documentation is missing an optional section.

Not every warning should be turned into a hard gate. If gates are too sensitive or frequently produce false positives, teams will look for ways to bypass them. Conversely, severe risks must have clear hard gates.

### 2.3. Gates Must Have an Owner

Each criterion needs an accountable owner:

- Engineering owner: correctness and compatibility.
- Security owner: vulnerabilities, secrets, image provenance, and policy.
- Platform/SRE: health, capacity, rollout, and observability.
- Data owner: schema, migration, backfill, and restore.
- Product/business owner: business flows and customer experience.
- Release manager or on-call responder: deployment decisions and handling exceptions within delegated authority.

Without an owner, a gate easily becomes a pipeline step no one maintains or an alert that gets ignored.

## 3. Quality Gate Architecture Across the Release Lifecycle

A release can pass through the following stages:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Pre-deployment gates"]
    B --> C{"All required gates PASS?"}
    C -->|No| X["Block / Fix / Re-run"]
    C -->|Yes| D["Deploy to initial scope"]
    D --> E["In-deployment gates"]
    E --> F{"Health and guardrails PASS?"}
    F -->|WAIT| W["Hold / Observe"]
    W --> E
    F -->|FAIL| R["Pause / Abort / Rollback"]
    F -->|PASS| G["Promote next stage"]
    G --> H["Post-deployment gates"]
    H --> I{"Stable and business-correct?"}
    I -->|No| R
    I -->|Yes| J["Release complete"]
~~~

In a real pipeline, some gates can run in parallel, but dependent steps need to be sequenced. For example, smoke tests cannot run against the candidate before the backend has registered and started receiving test traffic; a canary cannot be promoted before sufficient observation data exists.

### 3.1. Not Every Release Needs the Same Gates

Gate scope should be based on the change:

- Text-only or documentation changes can use a lighter gate set.
- Request-handling code changes need tests, security scans, and runtime health checks.
- Schema changes need compatibility, migration, and data checks.
- Network, ingress, or service mesh changes need routing checks and infrastructure rollback verification.
- Authentication/authorization changes need security and permission checks.
- Changes with a large blast radius need a canary or approval per risk policy.

Risk classification helps select appropriate gates without forcing every release through the heaviest process.

## 4. Pre-Deployment Gates: Controls Before Introducing Artifacts Into an Environment

Pre-deployment gates check what can be verified before altering production runtime. Results must be tied to an immutable artifact to avoid testing one build and deploying another.

### 4.1. Source and Change Gate

Before building or releasing:

- The pull request has been reviewed according to repository policy.
- Branch protection and required checks have passed.
- The change has an appropriate ticket/issue or release record.
- No out-of-scope files or secrets were committed.
- API contract and migration changes have been reviewed.
- Dependencies and licenses are checked against policy.

Review is not just an approval count. Reviewers need to understand the impact on APIs, databases, events, sessions, security, and operations.

### 4.2. Build and Artifact Gate

Artifacts must be built reproducibly and traceably:

- Build completes with defined toolchain and dependencies.
- No disallowed dependencies or base images are used.
- Image/package has an immutable digest.
- SBOM is generated as required.
- Artifact is signed or attestation is generated if required by policy.
- Build metadata records commit, branch, build ID, and toolchain.
- Artifact is stored in a trusted registry/repository.

Do not deploy using mutable tags like `latest` if you need to guarantee the exact tested artifact. Pipelines should promote the same digest across staging and production rather than rebuilding a different artifact in each environment.

### 4.3. Test Gate

The test suite can include:

| Test Type | Detects | Typical Gate |
|---|---|---|
| Unit test | Logic errors in small units | Hard gate for mandatory tests |
| Integration test | Interaction errors with database, queue, cache, API | Hard gate for critical flows |
| Contract test | Producer/consumer or API incompatibility | Hard gate for published contracts |
| Component test | Service behavior in an isolated environment | By risk level |
| End-to-end test | Cross-service business flows | Hard gate for critical flows |
| Regression test | Previously working behavior broken | By change scope |
| Performance test | Latency, throughput, resource regression | Hard gate when change affects performance |
| Resilience test | Timeout, retry, failover, dependency failure | By criticality |
| Migration test | Schema/data conversion and rollback/forward path | Hard gate when DB changes exist |

Do not rely solely on overall test pass rate. One failing critical test cannot be offset by thousands of unrelated passing tests. Results must clearly indicate mandatory suites, skipped tests, flaky tests, and reasons.

### 4.4. Security Gate

A security gate can check:

- SAST and high-severity code flaws.
- Dependency vulnerabilities and package provenance.
- Container image scan.
- Secret scanning.
- IaC/Kubernetes manifest policy.
- IAM/RBAC permissions and network configuration.
- SBOM and license compliance.
- Image signature and build origin.

Thresholds should be tied to severity, exploitability, environment, and remediation deadlines. Not all CVEs carry the same risk; however, exceptions must have an owner, reason, impact scope, and expiration date. Never leave exceptions open-ended.

### 4.5. Configuration Gate

Validate environment-specific configuration before deployment:

- Required environment variables exist.
- Secret references are valid and accessible.
- Default feature flags are correct.
- Resource requests/limits and replicas are appropriate.
- Probe endpoints and timeouts are valid.
- Service selectors, ports, ingress routes, and network policies are correct.
- No unauthorized debug configurations or test endpoints exist.
- Config schema is compatible with the artifact.

Validate configuration before applying it. An application can build and pass tests cleanly yet crash-loop because of a missing secret or wrong production config.

### 4.6. Database and Data Compatibility Gate

If the release includes migrations or query changes:

- Migration has been reviewed and tested on equivalent data.
- New schema is compatible with running binaries during the mixed-version phase.
- Backfill uses batching, checkpoints, and supports resume.
- Indexes/constraints have a plan to avoid unnecessary locks.
- Migration job has concurrency control.
- Post-migration row counts, nullability, and data checks exist.
- A decision exists for code rollback, down migration, or forward fix.
- Backup/PITR is verified if risk level requires it.

Do not run destructive migrations before all readers/writers have switched over. With expand–migrate–contract, the pre-deployment gate confirms that the expand phase and compatible code are ready; contract can be held for a separate release after the rollback window closes.

### 4.7. Release Readiness Gate

Before triggering production deployment, confirm:

- Artifact and digest are exact.
- Release notes and change scope are clear.
- Owner and on-call responder are identified.
- Capacity and quota are sufficient for the rollout strategy.
- Dashboards, alerts, and logs are ready.
- Runbook, rollback, or forward-fix plan is prepared.
- Related dependencies are in an appropriate state.
- Maintenance window or change freeze is respected if applicable.
- Required manual gates are recorded.

This is a composite gate and does not replace the detailed technical checks above.

## 5. In-Deployment Gates: Controls While Rollout Is Underway

During deployment, gates need to evaluate runtime state and traffic. These conditions change over time, so clear observation windows and actions are required.

### 5.1. Deployment Progress Gate

Verify:

- New Pods/instances are created successfully.
- Image pull and container startup succeed.
- Startup probe passes.
- Warm-up completes per the readiness contract.
- Pods are Ready and endpoints are published.
- Backend registration/target health passes if applicable.
- Deployment rollout progresses within deadline.
- No abnormal Pod Pending, CrashLoopBackOff, or OOM events occur.

Do not look only at desired and available replica counts. Compare the actual release ID/digest on running Pods to confirm the right artifact.

### 5.2. Smoke Test Gate

Smoke tests verify a few essential paths once the backend is placed into the environment:

- Health endpoint over the actual network path.
- Basic authentication and authorization.
- A data read request.
- A safe write operation on test data.
- Connectivity to required database/cache/queue.
- Routing through the ingress or gateway.
- Response includes version/release metadata confirming the request hit the candidate.

Smoke tests must avoid real side effects. For write operations, use test tenants/data, idempotency keys, and controlled cleanup.

### 5.3. Traffic Routing Gate

Verify actual traffic:

- Candidate receives the configured share or cohort.
- Stable still receives its expected traffic share.
- No requests are routed to unhealthy backends.
- Tenants/users do not randomly switch cohorts.
- Session, connection, and message routing work properly.
- No unexpected traffic bypasses the gateway or policy.

Route configuration is only intent. Access logs, per-version metrics, and synthetic requests prove traffic is actually flowing to the right place.

### 5.4. Health Gate

The health gate monitors:

- Pod readiness and restart count.
- 4xx/5xx rates by route and version.
- Timeouts, connection errors, and retries.
- p50/p95/p99 latency.
- CPU, memory, throttling, and saturation.
- Database connections, query latency, and locks.
- Queue lag, retries, and DLQ.
- Cache hit/miss, evictions, and errors.
- Dependency health and circuit breaker state.

Health must be evaluated for both the candidate and the overall system. A candidate can appear healthy on its own while imposing excessive load on a shared database.

### 5.5. Canary Analysis Gate

Canary analysis compares the candidate against stable or a baseline over a defined window. Comparisons can include:

- Error rate.
- Latency distribution.
- Throughput.
- Resource usage.
- Business success rate.
- Retry and timeout rates.
- Metrics by tenant/segment/region.

A minimum sample size is mandatory. If the candidate receives only 10 requests, 0 errors is not enough to conclude it is safe. When traffic is low, extend the window or use appropriate synthetic tests, but do not pretend sufficient evidence exists.

Canary analysis should not rely on a single aggregate metric. A bug affecting only one large tenant or one critical route can be masked by healthy traffic elsewhere.

### 5.6. Capacity Gate

When rollout increases Pod count or candidate traffic:

- Total CPU/memory remains within capacity.
- Nodes have enough resources for maxSurge.
- Database connection pools stay within limits.
- Redis, brokers, and downstream services are not overloaded.
- Autoscalers can react within the required time.
- Headroom remains for single-zone or single-node failure.
- Warm-up does not cause threshold-breaching spikes.

A rollout can temporarily increase resource consumption significantly. Evaluate both steady-state and surge capacity.

## 6. Post-Deployment Gates: Verification After Traffic Has Shifted

Post-deployment gates verify the release continues operating properly after rollout completes. A release should not be marked successful simply because the Deployment reports Available.

### 6.1. Stability Window

Set an observation window after promotion. Duration depends on:

- Request frequency.
- Business cycles.
- Background job processing times.
- Batch schedules.
- Event/queue latency.
- Service criticality.

A high-traffic API may gather enough samples in a few minutes. A daily batch job requires a longer window or equivalent testing. Never choose a fixed short duration merely because the pipeline needs to finish fast.

### 6.2. Business Correctness Gate

Monitor business outcomes, for example:

- Checkout completion rate.
- Payment success rate.
- Order creation and processing rate.
- Invoice accuracy.
- Number of duplicate or dropped transactions.
- Workflow completion rate.
- Read model update lag.
- Number of release-related tickets or complaints.

A release with low 5xx rates can still be functionally wrong if it returns HTTP 200 while miscalculating money or writing incorrect state. Business gates must inspect data and outcomes, not just status codes.

### 6.3. Data Integrity Gate

After deployment, verify:

- Whether row counts or record counts show anomalies.
- Whether totals or business invariants still hold.
- No unexpected orphan records exist.
- Migration/backfill completed and can be reconciled.
- Events are published/consumed in the right quantities.
- No increase in duplicates, missing events, or DLQ messages.
- Reads/writes between old and new versions cause no divergence.

For large datasets, use sampling, checksums, batch reconciliation, or invariant queries instead of scanning all production data during peak hours.

### 6.4. Security and Access Gate

Verify after rollout:

- Authentication and authorization function properly.
- No unauthorized access or tenant data leakage occurs.
- Secrets and tokens do not appear in logs.
- Audit events are recorded.
- Rate limits and abuse protection remain effective.
- No debug endpoints or temporary permissions were left open unintentionally.

### 6.5. Release Closure Gate

Only close the release when:

- Required rings/cohorts have been promoted.
- Stability window passes.
- Business/data integrity passes.
- No unresolved critical alerts remain.
- Background jobs and queues have stabilized.
- Runbooks and release records are updated.
- Old artifacts are retained per required retention policy.
- Rollback window and resource cleanup conditions are defined.

Release closure does not necessarily mean immediately deleting the old version. Blue-Green may need to keep the old pool for the rollback window; old schemas/sessions may need longer retention.

## 7. Setting Grounded Thresholds

Gates are only useful when thresholds reflect real risk. Overly loose thresholds let bugs slip through; overly tight thresholds cause false positives and block healthy releases.

### 7.1. Based on SLOs and Error Budgets

If a service has an availability SLO, gates can check candidate error rate and overall system impact against the error budget. Avoid applying one universal number to all services. Payment APIs, internal portals, and batch analytics have different criticality levels.

You can define:

- Hard threshold: breaching triggers pause/abort.
- Warning threshold: requires observation or further review.
- Recovery threshold: condition to resume after a pause.

Thresholds must have an owner and review schedule. When SLOs change, gate policies must be updated accordingly.

### 7.2. Comparing Against a Baseline

The candidate should be compared with stable over the same time interval and same traffic type whenever possible. Account for:

- Day of week and peak hours.
- Tenant/segment.
- Route and request type.
- Region and dependencies.
- Traffic volume and mix.
- Ongoing batches or campaigns.

Comparing p95 between two groups with different request mixes can lead to wrong conclusions. If the candidate only receives lightweight requests, low latency does not prove it can handle real load.

### 7.3. Minimum Sample and Confidence

A percentage without a denominator can be misleading. 1 error in 10 requests is 10%; 100 errors in 100,000 requests is 0.1%. Practical impact and certainty differ.

Gates must define:

- Minimum request count or transaction count.
- Minimum duration.
- Segmentation by critical route/tenant/region.
- How to handle low traffic.
- When to use confidence intervals or statistical methods.
- When data is insufficient to decide.

Do not promote simply because time elapsed if minimum samples are not met. The right result then is WAIT.

### 7.4. Illustrative Threshold Examples

| Metric | Warning | Illustrative Hard Gate | Notes |
|---|---|---|---|
| Candidate 5xx | 10% relative increase | Exceeds 2% with sufficient samples | Compare against baseline on same route |
| p95 latency | 10% increase | Sustained 25% increase | Do not use if sample count is too low |
| Pod restarts | New restarts observed | Crash loop or repeated restarts | Analyze root cause and scope |
| Queue lag | Slight increase | Exceeds processing SLA | Consider growth rate and drain capability |
| Business success | Slight drop | Drops beyond business threshold | Prioritize critical metrics |
| DB saturation | Headroom shrinks | Exceeds safe capacity limit | Include both stable and candidate |

These numbers only illustrate how to write policy. Each service must set thresholds based on its SLO, history, and risk level rather than copying them verbatim.

## 8. Gates by Deployment Strategy

The same gate can apply across multiple strategies, but actions and scope differ.

| Strategy | Pre-Deployment Gates | In-Rollout Gates | Post-Deployment Gates |
|---|---|---|---|
| Recreate | Artifact, migration, downtime plan, backup | Startup/readiness, smoke test, capacity | Stability and business correctness |
| Rolling Update | Mixed-version compatibility, maxSurge capacity | Per-batch Pod Ready, health, error rate | All replicas on exact digest and stable |
| Blue-Green | Green warm-up, target registration, data compatibility | Synthetic test, route switch, LB health | Green stable; Blue kept ready for rollback |
| Canary | Candidate readiness, cohort/traffic policy, baseline | Sample size, canary analysis, guardrails | Full scope promotion and stability window |

### 8.1. Recreate

Recreate can cause downtime when stopping the old version before the new version is ready. Gates must verify:

- Downtime is accepted and communicated.
- A maintenance window is active if required.
- Database migrations are compatible with recovery states.
- Backup/restore or forward-fix plan is appropriate.
- New version warms up and passes health checks before opening traffic.
- After opening, smoke tests and business checks pass.

### 8.2. Rolling Update

Rolling Update needs gates per batch:

- New Pods stay Ready and Available for sufficient time.
- Capacity does not drop below safe levels.
- Old Pods drain properly.
- Error rate/latency does not increase past thresholds.
- No mixed-version incompatibility in APIs, events, sessions, or database.
- Rollout does not exceed progress deadline.

If a batch fails, pause the rollout to investigate. Do not continue creating new Pods simply because the controller still has room to progress.

### 8.3. Blue-Green

Blue-Green can switch traffic rapidly, making pre-cutover gates critical:

- Green has sufficient replicas and resources.
- Warm-up and target registration complete.
- Synthetic tests succeed over the actual routing path.
- Schemas and sessions are compatible.
- Metrics distinguish Blue from Green.
- Rollback routing back to Blue has been tested.

After cutover, keep Blue during the rollback window. Only clean up Blue once the release closure gate passes and data/sessions no longer depend on it.

### 8.4. Canary

Canary needs gates by traffic share and cohort:

- Candidate is healthy before receiving traffic.
- Assignment is stable.
- Minimum samples are met.
- Comparisons are within the same route and segment.
- Hard guardrails exist for reliability and business outcomes.
- Traffic ramp steps and observation windows are clearly defined.
- Automatic pause/abort triggers on violation.

Do not jump from 1% to 100% merely because the candidate had few errors. Each step needs sufficient samples and capacity.

## 9. Automated Gates and Manual Approvals

### 9.1. Automated Gates

Automation fits measurable, repeatable conditions:

- Test pass/fail.
- Artifact signature/provenance.
- Vulnerability thresholds.
- Manifest policies.
- Migration compatibility.
- Pod readiness and target health.
- Canary metrics and sample size.
- SLO/error budget.
- Data reconciliation against defined invariants.

Automated gates need timeouts, retry policies, and reliable data sources. If Prometheus or the telemetry backend loses connectivity, queries returning empty series could be misinterpreted as zero errors. Gates must distinguish zero errors from missing data.

### 9.2. Manual Approval

Manual approval fits decisions requiring context or accountability:

- High-risk releases.
- Irreversible data changes.
- Security exceptions.
- Expanding to critical tenants or regions.
- Executing cutover or restore.
- Closing the rollback window.

Approvals must be tied to release ID, approver, timestamp, reason, and evidence. Do not use a generic "Approve" button without clarifying what risk the approver is accepting.

### 9.3. Avoiding Approval Fatigue

If every release requires multi-level approvals, approvers will click out of habit. Classify risk instead:

- Low risk: automated if hard gates pass.
- Medium risk: owner review or one appropriate approval.
- High risk: relevant domain experts, canary, and verified recovery plan.
- Critical/destructive: dedicated change process, data validation, and accountable owner.

Manual approval does not replace tests or telemetry.

## 10. Pause, Abort, Rollback, and Roll Forward

Gates must be tied to specific operational actions.

### 10.1. Pause

Pause holds the current scope without promoting further traffic or replicas. Use when:

- Samples are insufficient.
- Telemetry is interrupted.
- Warnings require investigation.
- A dependency has an ongoing incident.
- Candidate is unstable, yet evidence does not require immediate rollback.

During a pause, require a timeout and an owner. An indefinite pause without an assignee leads to forgotten releases.

### 10.2. Abort

Abort stops the release before further expansion. It may cancel the candidate, halt jobs, or terminate the rollout. Determine the state of migrations, messages, jobs, and side effects already executed.

Abort does not automatically revert the database to its prior state.

### 10.3. Rollback

Rollback shifts traffic or code back to the previous version when compatibility conditions allow. Before rolling back, verify:

- Can the old binary read the new schema/data?
- Are new events/messages still in queues?
- Are sessions/tokens compatible?
- Have side effects already occurred?
- Is compensation or reconciliation needed?
- Do old backends still have capacity and health?

### 10.4. Roll Forward

Roll forward deploys a subsequent fix on top of the current state. Use when schema/data have already moved forward or rollback is unsafe. Gates must verify the new migration, compatibility, and recoverability before proceeding.

### 10.5. Hard Stops and Blast Radius

Some failures require stopping immediately without waiting for an analysis window to finish:

- Data leaks or authorization flaws.
- Severe payment/transaction discrepancies.
- Data loss or corruption.
- Cascading impact on dependencies.
- Incident-level error rates.
- Untrusted artifact/provenance discovered.

Hard stops must be predefined with clear actions. Never wait for aggregate metrics to reach sample minimums when evidence of severe failure already exists.

## 11. Exceptions and Gate Bypass Mechanisms

Emergency releases may be needed when a gate cannot run or yields a false positive. Exceptions must be tightly controlled:

- Specify which gate is bypassed.
- Reason and alternative evidence.
- Release scope and environment.
- Authorized risk acceptor.
- Expiration time.
- Remediation and follow-up verification plan.
- Immutable audit trail that cannot be silently edited.

Developers should not be allowed to set environment variables to skip production hard gates. If break-glass exists, permissions must be restricted, logged, and reviewed post-incident.

Some gates can be satisfied with equivalent evidence. For example, if the integration test environment is down, tests might run in another isolated environment. Without sufficiently reliable evidence, however, the status must remain WAIT/FAIL per policy.

## 12. Release Records and Audit Evidence

A release record should store:

~~~yaml
release:
  service: orders-api
  releaseId: rel-2026-11-30-042
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:APPROVED_DIGEST
    sourceCommit: abcdef123456
  strategy: canary
  gates:
    - id: unit-tests
      stage: pre-deployment
      result: PASS
      evidence: test-report-482
    - id: migration-compatibility
      stage: pre-deployment
      result: PASS
      evidence: schema-check-119
    - id: candidate-health
      stage: in-deployment
      result: PASS
      evidence: dashboard-snapshot-77
    - id: canary-analysis
      stage: in-deployment
      result: WAIT
      reason: minimum sample not reached
  decision:
    action: HOLD
    owner: release-oncall
~~~

This structure is illustrative. Field names and storage systems vary by organization. Do not store secrets or personal data in evidence. Links to reports need appropriate access controls and retention.

Audit evidence helps answer:

- Which artifact was deployed?
- Which gates ran on that artifact?
- Who approved, and based on what evidence?
- When was traffic shifted?
- Which thresholds were used?
- Were any exceptions granted?
- Why was the release promoted, paused, or rolled back?

## 13. Three-Stage Pipeline Gate Example

A conceptual pipeline:

~~~text
PRE-DEPLOYMENT
  verify_source_and_review()
  build_immutable_artifact()
  verify_signature_and_provenance()
  run_required_tests()
  scan_dependencies_and_image()
  validate_configuration()
  check_database_compatibility()
  verify_capacity_and_recovery_plan()
  require_approval_if_risk_policy_says_so()

DEPLOYMENT
  deploy_initial_scope()
  wait_for_startup_and_readiness()
  verify_backend_registration()
  run_smoke_tests()
  verify_routing()
  observe_health_and_capacity()
  analyze_canary()
  if WAIT: hold()
  if FAIL: pause_or_abort()
  if PASS: promote_next_stage()

POST-DEPLOYMENT
  observe_stability_window()
  verify_business_metrics()
  reconcile_critical_data()
  inspect_queue_and_background_jobs()
  verify_security_and_access()
  close_release_record()
  retain_rollback_artifacts_as_required()
~~~

These functions are pseudocode describing sequence, not a specific platform's pipeline syntax. In implementation, each step needs exit codes, timeouts, logs, and evidence references.

### 13.1. Gates by Environment

Different gate levels can apply per environment:

| Environment | Objective | Main Gates |
|---|---|---|
| Local/CI | Fast feedback | Lint, unit, static checks |
| Integration | Verify interactions | Integration, contract, migration tests |
| Staging | Production-like | E2E, performance smoke, config, deployment rehearsal |
| Pre-production | Validate release candidate | Security, capacity, backup/restore rehearsal by risk |
| Production | Protect users and data | Approval, progressive rollout, health, SLO and business gates |

Staging does not automatically prove production is safe. Differences in data, traffic, IAM, networking, and dependencies must be accounted for.

## 14. Gates and Observability Signals

### 14.1. Health Is Not Business Correctness

A health check returning 200 only proves an endpoint meets its health contract. It does not prove users can complete business workflows. Combine:

- Liveness/readiness/startup.
- Synthetic transactions.
- Error rate and latency.
- Business success metrics.
- Data integrity and reconciliation.
- Queue/worker completion.

### 14.2. Metrics Must Be Properly Segmented

When stable and candidate coexist, metrics should distinguish:

- Release ID or version.
- Route/API operation.
- Region/zone/cluster.
- Tenant segment or cohort with controlled cardinality.
- Dependency.
- Error type.

Do not use high-cardinality IDs like user ID, order ID, or session ID as metric labels. Use controlled traces/logs to investigate individual requests.

### 14.3. Do Not Let Missing Telemetry Become PASS

If the metric backend stops receiving data, queries returning empty series may be misread as zero errors. Gates must distinguish:

- Metrics exist and values are within thresholds.
- No metrics due to low traffic.
- No metrics due to broken telemetry pipeline.
- Stale metrics or query failure.

When critical data is missing, the status should be WAIT or FAIL per policy. Health checks are needed for the observability system itself.

## 15. Hands-On Lab: Building Release Gates for orders-api

### Objective

Design a pre-deployment, in-deployment, and post-deployment gate set for the `orders-api` service. The release modifies checkout handling code and adds a database field. Learners must select gates, set thresholds, simulate outcomes, and make promote/pause/rollback decisions.

### Preparation

- Stable and candidate artifacts with digests.
- Test CI/CD pipeline.
- Unit/integration/contract test suites.
- Migration adding a field via expand–migrate–contract.
- Kubernetes Deployment or equivalent cloud environment.
- Stable/candidate metric dashboard.
- Synthetic checkout test using test tenant/data.
- Simulated release record and approver.

### Step 1 — Classify Risk

Record the changes:

- Checkout code changes.
- Database adds an optional field.
- Candidate emits an additional event.
- Feature flag enabled only for a small cohort.

Classify each change by impact, likelihood, blast radius, and recoverability. Determine hard vs. advisory gates accordingly.

### Step 2 — Define Pre-Deployment Gates

Configure at minimum:

- Source review and required checks.
- Artifact digest/signature.
- Unit/integration/contract tests.
- Security scan.
- Config validation.
- Migration compatibility and backfill plan.
- Capacity for candidate and maxSurge.
- Dashboards, alerts, and rollback plan.

Record an evidence reference for each gate.

### Step 3 — Deploy Candidate

1. Deploy candidate to a small scope.
2. Wait for startup/readiness and backend registration.
3. Run smoke tests through ingress/gateway.
4. Verify actual candidate traffic.
5. Monitor Pod health, resources, and dependencies.
6. Open real traffic only when mandatory gates pass.

### Step 4 — Simulate Gate Outcomes

Test the scenarios:

- Unit test fails.
- Image scan detects a critical vulnerability.
- Migration compatibility fails.
- Candidate Ready but LB target not healthy.
- Canary has 0 errors but insufficient samples.
- Error rate breaches hard threshold.
- Metric backend loses data.
- Business success drops even though HTTP 5xx does not rise.

For each scenario, record the PASS/FAIL/WAIT/SKIP status and required action.

### Step 5 — Promote or Rollback

- Promote one traffic step when samples and guardrails pass.
- Pause when samples are insufficient or telemetry is untrustworthy.
- Abort when hard gates are violated.
- Attempt code rollback and verify schema/event/session compatibility.
- If rollback is unsafe, create a forward-fix plan.

### Step 6 — Post-Deployment Closure

- Monitor the stability window.
- Run synthetic transactions and verify business metrics.
- Reconcile critical records/events.
- Inspect queues, workers, and DLQ.
- Confirm no critical alerts remain.
- Finalize the release record and store evidence.

### Gate Log Table

| ID | Stage | Condition | Type | Evidence | Result | Action |
|---|---|---|---|---|---|---|
| G-01 | Pre | Required tests pass | Hard |  |  |  |
| G-02 | Pre | Artifact provenance valid | Hard |  |  |  |
| G-03 | Pre | Migration compatible | Hard |  |  |  |
| G-04 | In | Candidate Ready and registered | Hard |  |  |  |
| G-05 | In | Smoke tests pass | Hard |  |  |  |
| G-06 | In | Canary sufficient samples and guardrails pass | Hard |  |  |  |
| G-07 | Post | Business metrics stable | Hard |  |  |  |
| G-08 | Post | Data integrity and queues healthy | By risk |  |  |  |
| G-09 | Post | Release record complete | Hard |  |  |  |

### Analysis Questions

- Why is a successful build not enough to allow deployment?
- When should a gate be a hard gate versus an advisory gate?
- Why is WAIT different from PASS?
- If telemetry loses connectivity, what should the pipeline do?
- How do you set minimum samples for a canary?
- Why can candidate health look good while business correctness is wrong?
- Which gates require security, data, or product owner approval?
- When rolling back code, which states do not automatically revert?
- How do you ensure evidence is bound to the exact artifact digest?
- What conditions allow closing a release and cleaning up the old version?

### Completion Criteria

- Gate map exists for all three stages.
- Every gate has an owner, threshold, evidence, and action.
- PASS/FAIL/WAIT/SKIP are clearly distinguished.
- Risk classification and hard/advisory policy exist.
- Smoke, health, canary, and business checks exist.
- Pause/abort/rollback/forward-fix plans exist.
- Release record links artifact digest and evidence.
- Simulated at least one gate fail and one gate wait.
- Post-deployment stability window and closure criteria exist.

## 16. Quality Gate Design Checklist

- [ ] Gates tie to specific risk objectives.
- [ ] Owners and applicability scopes are defined.
- [ ] Quantitative or qualitative conditions are clear.
- [ ] Evidence sources and appropriate retention exist.
- [ ] Thresholds, sample sizes, and evaluation windows exist.
- [ ] Hard gates and advisory gates are distinguished.
- [ ] PASS, FAIL, WAIT, and SKIP have clear semantics.
- [ ] Timeouts do not automatically turn WAIT into PASS.
- [ ] Pre-deployment checks source, artifact, tests, security, config, data, and capacity.
- [ ] In-deployment checks startup/readiness, registration, smoke, routing, health, and canary.
- [ ] Post-deployment checks stability, business correctness, data integrity, and security.
- [ ] Metrics are properly segmented by release/version and route.
- [ ] Missing or stale telemetry is not treated as zero error.
- [ ] Minimum samples and low-traffic handling exist.
- [ ] Pause/abort/rollback/roll-forward actions exist.
- [ ] Rollback is verified alongside schemas, events, sessions, and side effects.
- [ ] Exceptions have an approver, reason, and expiration.
- [ ] Release records store artifact digest, gate results, and approvals.
- [ ] Gates are periodically reviewed to reduce false positives and prevent bypasses.
- [ ] Release closure has a stability window and resource cleanup criteria.

## 17. Self-Assessment

Learners complete this lesson when they can design an end-to-end quality gate set across pre-deployment, in-deployment, and post-deployment. Learners must clearly state which gates block releases, which only warn, what data proves outcomes, and what actions occur when conditions fail.

**Pitfalls to avoid:** treating a green pipeline as proof production is safe; checking only Pod Ready while ignoring routing and business outcomes; using thresholds without baselines or sample sizes; treating missing telemetry as zero errors; allowing unaudited hard-gate bypasses; and closing a release as soon as the rollout controller reports complete.

The end result is an explainable and auditable release process: artifacts are verified before deployment, rollouts expand only when runtime and traffic meet guardrails, and releases close only after stability and business outcomes are confirmed. Well-designed quality gates surface risks early, limit blast radius, and produce consistent decisions across releases.
