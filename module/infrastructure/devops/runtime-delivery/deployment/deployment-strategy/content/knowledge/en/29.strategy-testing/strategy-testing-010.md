# Defining Evidence to Conclude That a Strategy Meets Readiness Goals

A deployment strategy meets readiness goals only when backed by evidence proving the system transitioned from the old version to the new version within agreed downtime, capacity, risk, and recoverability boundaries. A pipeline reporting `success`, Pods showing Ready, or load balancers reporting healthy targets confirms only part of the picture. None of these alone prove users can complete transactions, data remains consistent, traffic shifted at intended ratios, or rollbacks can finish safely.

Therefore, **objectives**, **measurements**, **evidence to archive**, and **acceptance criteria** must be defined upfront for each strategy: Recreate, Rolling Update, Blue-Green, and Canary. Evidence must span pre-release testing, traffic-shifting rehearsals, rollout observation, business verification, and rollback testing. Conclusions must rest on observed data carrying timestamps, release identities, and explicit scopes; missing data must be reported as insufficient evidence.

This lesson applies to Kubernetes and cloud environments across Pods, VMs, load balancers, functions, and workers. The focus is proving a deployment strategy achieves readiness objectives rather than merely confirming deployment commands exited cleanly.

## Learning Objectives

After completing this lesson, learners can:

1. Translate readiness goals into measurable SLIs, thresholds, and acceptance criteria.
2. Distinguish deployment evidence, health evidence, user evidence, and data evidence.
3. Design tailored test plans for Recreate, Rolling Update, Blue-Green, and Canary.
4. Verify downtime, capacity, traffic routing, health checks, and release observation.
5. Validate schema, API, message, cache, and side-effect compatibility while two versions coexist.
6. Rehearse rollback/roll-forward and measure actual recovery times.
7. Evaluate sample floors, observation windows, telemetry freshness, and representativeness.
8. Classify outcomes as Pass, Warn, Hold, Fail, or Unknown based on evidence.
9. Assemble an evidence bundle sufficient for reviewers to audit promote, pause, or rollback decisions.

## 1. Defining Readiness Goals Before Testing

### 1.1. Readiness Means Serving Requests Correctly

Readiness is more than a running process. A service can return HTTP 200 on its health endpoint yet fail to create orders due to unready database connection pools, broken permissions, or incompatible message consumers. Define readiness across layers:

- **Process/runtime:** process starts, listeners bind, no crash loops.
- **Routing:** instances join intended endpoints/pools and receive traffic per policy.
- **Service:** primary routes serve requests within SLO.
- **Dependency:** databases, caches, queues, and downstreams retain sufficient capacity.
- **Business:** transactions yield accurate outcomes without duplicates or data loss.
- **Recovery:** rollouts can pause, traffic can shift, and recovery finishes within bounds.

### 1.2. Translating Business Goals into Measurable Criteria

Before choosing a strategy, document target objectives. Example:

| Objective | Indicator | Example Acceptance Criteria |
| --- | --- | --- |
| Maintain accessibility | Availability/success rate | Never drops below committed SLO during rollout window |
| Bound downtime | Seconds lacking healthy serving endpoints | Stays within maintenance or downtime budget |
| Preserve latency | p95/p99 by route | Stays within hard threshold and regression budget |
| Preserve capacity | Healthy capacity, utilization, queue age | Retains headroom for peak demand plus one backup failure |
| Shift traffic accurately | Actual weight/target share | Variance stays within defined tolerance |
| Protect data | Business invariants, reconciliation | Zero critical discrepancies; all exceptions investigated |
| Safe rollback | Rollback duration and recovery outcome | Finishes within RTO without breaching RPO/data invariants |
| Observable release | Versioned metrics/logs/traces | Telemetry fresh, adequately sampled, and artifact-traceable |

Exact numbers must come from SLOs, SLAs, traffic history, and service risk tolerance. Never apply one universal threshold to all applications.

### 1.3. Defining Measurable Downtime

Downtime does not require all Pods or VMs to stop. Measure it by user experience or critical operations. Examples:

- Valid requests fail due to zero healthy backends.
- Success rate drops below a defined threshold over an interval.
- Critical transactions are rejected or time out.
- APIs return responses while failing to commit data properly.

Downtime can be measured as total duration violating the availability threshold:

\[
T_{downtime} = \sum \text{duration of intervals where availability < target}
\]

For multi-route services, measure critical routes separately alongside service totals. Low-traffic critical routes can easily be masked by overall success rates.

### 1.4. Defining RTO, RPO, and Rollback Objectives

- **RTO (Recovery Time Objective):** maximum acceptable time to restore service following an incident.
- **RPO (Recovery Point Objective):** maximum tolerable data loss measured by time or transaction boundaries.
- **Rollback objective:** target duration and state required when reverting to a previous version.

Application rollbacks do not automatically undo database migrations, emitted messages, or external side effects. Consequently, RPO must align with data types and workflows, not merely old Pods restarting.

### 1.5. Formulating Testable Hypotheses

Pair every objective with a clear hypothesis:

- "When draining one Pod from the Service, remaining Pods handle peak load with p99 under SLO."
- "Following Blue-Green cutover, routing shifts new requests to Green within the threshold duration."
- "Canary at 5% causes zero increase in duplicate orders or payment mismatches."
- "If candidate fails, rollback restores success rate to baseline within RTO."

Hypotheses must specify load generation, measurements, sample floors, observation windows, and pass/fail conditions.

```mermaid
flowchart TD
    A[Readiness goals and SLOs] --> B[Testable hypotheses]
    B --> C[Test plan and representative workload]
    C --> D[Deploy per strategy]
    D --> E[Health, routing, and service metrics]
    E --> F[Samples, observation window, and data checks]
    F --> G[Rollback/recovery evidence]
    G --> H{Sufficient evidence and gates pass?}
    H -->|Yes| I[Record decision and promote]
    H -->|Missing data| J[Hold and gather evidence]
    H -->|Failed| K[Pause / contain / rollback]
```

## 2. Classifying Required Evidence

### 2.1. Four Layers of Evidence

| Layer | Question Answered | Example Evidence |
| --- | --- | --- |
| Artifact/configuration | Were the exact verified version and config deployed? | Image digest, package checksum, Git commit, config revision, signatures |
| Platform/health | Did workloads start, pass readiness, and route properly? | Pod/VM state, EndpointSlices, LB target health, rollout events, probe results |
| User/service behavior | Can users complete requests within SLO? | Synthetic tests, success rate, latency percentiles, request traces |
| Data/business/recovery | Are data and side effects intact, and is rollback safe? | Reconciliation, invariant checks, migration reports, rollback drills |

No single layer substitutes for another. Pod Ready does not replace business checks; green dashboards do not prove the right artifact ran; rollout completion does not prove rollback works.

### 2.2. Bind Evidence to Release Identity

Every piece of evidence must link at minimum to:

- Service and environment.
- Release ID and version.
- Git commit/build ID.
- Immutable artifact identity such as image digest or package checksum.
- Deployment revision/ReplicaSet/VM image/template revision.
- Relevant config/feature flag/migration revisions.
- Region/zone/cohort and start/end timestamps.

If Stable and Candidate cannot be separated, aggregate metrics mask candidate defects. When image tags are mutable, record the actual running workload digests.

### 2.3. Reproducible Evidence Records

A useful evidence record captures:

| Field | Content |
| --- | --- |
| `evidenceId` | Unique identifier |
| `testName` | Test/hypothesis name |
| `releaseId` | Release under evaluation |
| `artifactDigest` | Actual digest/checksum |
| `environment` | Dev/Staging/Production or cluster/region |
| `startTime` / `endTime` | UTC timestamps |
| `inputProfile` | Workload, route, cohort, and traffic profile |
| `expected` | Predefined threshold/expected behavior |
| `observed` | Measured value |
| `result` | Pass/Warn/Hold/Fail/Unknown |
| `source` | Dashboard, query, test report, trace, or audit log |
| `owner` | Responsible individual/team |

Never alter expected thresholds after seeing results to turn Fail into Pass. Policy updates require a new version, justification, and approver.

### 2.4. Evidence Matrix by Objective

| Objective | Pre-Release Tests | In-Rollout Checks | Post-Rollout Evidence |
| --- | --- | --- | --- |
| Availability | Failure/restart rehearsals | Success rate, target health, endpoint counts | SLO across observation window |
| Downtime | Rehearsals under simulated traffic | Synthetic requests and failed intervals | Total measured downtime |
| Capacity | Load/stress tests | CPU/memory/connection/queue saturation | Headroom at peak and post-scaling |
| Traffic shift | Routing tests | Weights/target shares and access logs | Actual distribution by version |
| Data compatibility | Contract/migration tests | Mixed-version reads/writes | Reconciliation and invariant results |
| Rollback | Rollback rehearsals | Pause/rollback triggers | RTO/RPO and service recovery |
| Observability | Telemetry validation | Freshness, labels, trace coverage | Evidence bundle and audit decision |

## 3. Designing a Common Test Plan Across Strategies

### 3.1. Test Artifacts and Configuration Pre-Deploy

- Verify exact artifact digests/package checksums.
- Verify signatures/provenance if policy mandates.
- Run required unit, integration, contract, and end-to-end tests.
- Validate config schemas, secret references, and feature flag defaults.
- Verify migrations execute cleanly in planned order.
- Record release manifests and rollback artifact identities.

Test reports must bind to the final deployed artifact. Rebuilding or altering artifacts after testing invalidates prior evidence.

### 3.2. Testing Startup and Health Checks

Distinguish:

- **Startup check:** has the application completed initialization?
- **Readiness check:** can the instance safely receive new traffic?
- **Liveness check:** is the process alive and able to keep running?
- **Dependency check:** do dependencies retain serving capability?
- **Synthetic check:** do critical user workflows succeed?

Readiness must not merely check an open TCP port; it must reflect genuine serving readiness. Liveness must not fail on temporary dependency slowness when restarts will not fix it.

### 3.3. Generating Representative Workloads

Tests should represent:

- Average and peak request rates.
- Read/write ratios and payload sizes.
- Critical routes and low-traffic routes.
- Old and new client versions.
- Key regions/zones and tenants/cohorts.
- Long-running requests, streaming, or background jobs.
- Cold/warm caches, retries, and dependency latencies.

Never rely on health check endpoints as the sole workload. A rollout can pass health probes while failing real transactions.

### 3.4. Controlled Fault Testing

In safe environments, simulate:

- Candidate Pods/VMs failing to start.
- Readiness failures or slow startups.
- Targets disconnecting from the LB.
- Databases/caches/queues slowing or temporarily unavailable.
- Sudden traffic spikes.
- Zone or instance loss.
- Stale or dropped telemetry pipelines.
- Rollback commands/controllers failing.

The goal is verifying policies halt timely and systems stay safe—never causing uncontrolled production outages.

### 3.5. Verifying Pre-Rollout Baselines

Capture baselines under matching workloads and comparable windows:

- Success/error rates by route.
- p50/p95/p99 latency.
- Request rates and traffic mix.
- CPU, memory, connection pools, and dependency saturation.
- Queue depth/age and processing durations.
- Business invariants and reconciliation counters.

Compare Candidate against Stable concurrently on matching traffic classes whenever possible. If mixes diverge significantly, stratify or normalize comparisons rather than concluding regressions from unmatched aggregate metrics.

## 4. Strategy-Specific Evidence for Recreate

### 4.1. Objectives to Verify

Recreate stops old workloads before starting new ones. Prove:

- Downtime stays within approved maintenance/downtime budgets.
- Maintenance notices or failover plans execute if needed.
- New versions boot within startup timeouts.
- Health and business smoke tests pass before opening traffic.
- Rollback restores service within RTO.
- Migrations/data states allow old versions to run if rollback is required.

### 4.2. Recommended Test Cases

| Test | Execution | Evidence to Archive | Pass Condition |
| --- | --- | --- | --- |
| R-01: Baseline | Send representative traffic before stopping | Baseline dashboards/queries | Baseline within SLO |
| R-02: Planned stop | Stop old workload per runbook | Stop/start timestamps, synthetic outcomes | Downtime within budget |
| R-03: Startup | Boot candidate from pinned artifact | Startup logs, probe results | Ready before startup timeout |
| R-04: Smoke | Execute critical flows before opening traffic | Requests/traces/business results | Zero critical errors |
| R-05: Rollback | Rehearse reverting to old artifact | Rollback duration, health, data checks | Recovers within RTO |
| R-06: Data safety | Inspect data pre/post-change | Reconciliation report | Zero out-of-policy data loss/corruption |

### 4.3. Recreate Conclusion

Recreate meets goals when measured downtime fits within budget, candidate passes startup deadlines, smoke/business checks pass, and rollback rehearsals satisfy RTO/RPO. When zero downtime is required, Recreate passes only with an active failover path covering pool downtime—never infer readiness from deployment completion alone.

## 5. Strategy-Specific Evidence for Rolling Update

### 5.1. Objectives to Verify

Rolling Update replaces workloads incrementally. Prove:

- Healthy capacity never drops below minimums.
- `maxSurge`/`maxUnavailable` or batch policies operate as designed.
- New Pods/VMs receive traffic only after passing health/readiness.
- Coexisting versions remain compatible across APIs, schemas, caches, and messages.
- No error/latency spikes occur across batch swaps.
- Batch or full rollbacks work properly.

### 5.2. Recommended Test Cases

| Test | Execution | Evidence to Archive | Pass Condition |
| --- | --- | --- | --- |
| RU-01: Capacity | Drain Pod/VM batches under peak-like load | Available replicas/healthy targets, utilization | Remaining capacity covers demand + headroom |
| RU-02: Readiness gate | Induce slow startup or readiness failure | Pod conditions/LB target states | Zero traffic before Ready |
| RU-03: Mixed version | Run v1 and v2 concurrently across requests/messages | Contract results, errors/latency by version | Zero critical incompatibilities |
| RU-04: Traffic continuity | Send continuous synthetic requests across batches | Failed intervals, access logs | Downtime/error budgets respected |
| RU-05: Surge/unavailable | Test rollout config under tight capacity | Deployment events, replica counts | Stays within approved policy |
| RU-06: Batch rollback | Fail a batch and trigger pause/rollback | Controller state, revisions, recovery time | Halts later batches and recovers within RTO |

### 5.3. Inspecting Kubernetes Rollouts

Read-only commands supporting evidence collection:

```bash
kubectl -n production rollout status deployment/orders-api
kubectl -n production rollout history deployment/orders-api
kubectl -n production get deployment,replicaset,pods -l app=orders-api -o wide
kubectl -n production get events --sort-by=.lastTimestamp
kubectl -n production get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Save outputs with timestamps and release IDs. Pair with versioned metrics to confirm traffic actually shifted; Ready Pod counts alone do not prove balanced request distribution.

### 5.4. Rolling Update Conclusion

Rolling Update meets goals when healthy capacity stays above thresholds, downtime budgets hold, mixed-version tests pass, candidates take traffic only post-readiness, and rollback drills hit RTO. If capacity degrades from shared dependencies or oversized batches, the strategy fails readiness even if the rollout controller reports `Complete`.

## 6. Strategy-Specific Evidence for Blue-Green

### 6.1. Objectives to Verify

Blue-Green runs two pools, validates Green, then switches traffic. Prove:

- Green has sufficient capacity and warm-up before cutover.
- Blue and Green use proper configs/routing without cross-environment mix-ups.
- Smoke, contract, and business checks pass on Green.
- Cutover finishes within routing objectives.
- Blue retains rollback readiness throughout the rollback window.
- Data written by Green does not break Blue upon fallback.
- Dual-pool overlap costs stay within budget.

### 6.2. Recommended Test Cases

| Test | Execution | Evidence to Archive | Pass Condition |
| --- | --- | --- | --- |
| BG-01: Green isolation | Deploy Green with zero user traffic | Artifact/config identity, health, network checks | Green isolated with zero unintended traffic |
| BG-02: Pre-cutover smoke | Send synthetic tests directly to Green | Test reports, traces, business results | Critical flows pass |
| BG-03: Capacity | Load Green at expected post-cutover traffic | Load test, utilization, dependency metrics | Sufficient capacity and headroom |
| BG-04: Cutover | Shift routing per runbook | LB/route events, request distribution | Traffic shifts within objective |
| BG-05: Rollback | Switch routing back to Blue in rehearsal | Cutback duration, health, data checks | Recovers within RTO; compatible data |
| BG-06: Rollback window | Retain Blue for policy duration | Cost/health/compatibility evidence | Blue stays ready and within budget |

### 6.3. Verifying Routing Cutover

Do not verify only that load balancer configs updated. Measure real requests per target/version:

- Ratio of requests reaching Green pre/post-cutover.
- Residual requests hitting Blue post-cutover.
- How long sticky sessions or open connections linger.
- Target health and errors/latency across both pools.
- DNS/cache behavior if cutover relies on DNS.

Some clients keep reusing old connections or cached DNS entries briefly. Acceptance criteria must define "cutover complete" according to real system semantics.

### 6.4. Blue-Green Conclusion

Blue-Green meets goals when Green passes pre-cutover gates, cutover hits routing objectives, service SLOs hold steady, and Blue remains rollback-ready throughout the window. Rollback-readiness requires proof of schema compatibility, health, capacity, and routing rehearsals—leaving Blue VMs/Pods running is insufficient alone.

## 7. Strategy-Specific Evidence for Canary

### 7.1. Objectives to Verify

Canary routes a portion of traffic to candidate and ramps up gradually. Prove:

- Candidate receives its intended traffic share/cohort.
- Samples are large enough and representative across key routes/tenants/regions.
- Errors, latency, saturation, and business invariants remain within thresholds.
- Stable is unaffected via shared dependencies.
- Each promotion step includes clear observation windows and decisions.
- Rollback reduces candidate exposure safely within RTO.

### 7.2. Recommended Test Cases

| Test | Execution | Evidence to Archive | Pass Condition |
| --- | --- | --- | --- |
| C-01: Traffic split | Send traffic and verify actual distribution | LB/service mesh metrics, access logs | Candidate share within tolerance |
| C-02: Sample floor | Await sufficient requests/messages per route | Request counts, windows, traffic mixes | Sufficient and representative samples |
| C-03: Stable comparison | Compare Candidate/Stable concurrently | Errors/latency/saturation by version | Regressions within budget |
| C-04: Dependency guardrail | Monitor DB/cache/queue under candidate traffic | Dependency metrics | Zero shared saturation |
| C-05: Business invariant | Execute test transactions/reconcile aggregates | Duplicates/mismatches/reconciliation | Zero critical violations |
| C-06: Auto pause/rollback | Trip hard thresholds in tests | Analysis/controller events | Halts ramp and reduces exposure on time |

### 7.3. Sample Floor and Observation Window

A Canary stage should be evaluated only when all conditions hold:

- Minimum duration.
- Minimum request/message samples.
- Telemetry freshness/completeness.
- Route/region/cohort coverage.
- Business-cycle coverage where relevant.

Time required to reach the sample floor can be estimated:

\[
T_{samples} = \frac{N_{required}}{R_{candidate}}
\]

Where `N_required` is the required sample count and `R_candidate` is the rate of valid requests actually reaching candidate. The observation window must be at least the greater of minimum duration and sample-floor duration, plus time needed to cover business cycles. Never inflate traffic solely to hit sample floors if expanded cohorts introduce unmitigated risk.

### 7.4. Analyzing Candidate vs. Stable

Compare across identical routes, regions, client classes, and time windows wherever possible. Monitor:

- Candidate absolute error rate.
- Relative regression against Stable.
- p95/p99 latency.
- Request volume and sample counts.
- CPU/memory/connection pools/DB queries/queue lag.
- Business invariants such as duplicate orders, payment mismatches, and authorization violations.

Service-wide averages conceal candidate faults when Stable dominates traffic. Conversely, skewed traffic mixes distort raw comparisons; stratify or adjust evaluation accordingly.

### 7.5. Canary Conclusion

Canary meets goals when actual traffic shares match policy, samples/coverage suffice, candidate breaks no hard thresholds or business guardrails, shared dependencies retain headroom, and rollback is verified. Even tiny traffic shares can cause huge blast radius if candidate triggers lock contention on a shared database; never equate small traffic weights with low risk automatically.

## 8. Comparing Test Coverage Across the Four Strategies

| Evidence | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime measurement | Mandatory | Mandatory | Measure cutover and residual traffic | Measure errors/availability per stage |
| Capacity/headroom | Post-stop capacity or failover | Capacity after every batch | Green pre-cutover and Blue in rollback window | Candidate + Stable + shared dependencies |
| Health/startup | Startup and smoke pre-traffic | Readiness per instance/batch | Green health pre-cutover | Candidate health per cohort |
| Routing | Open traffic post-startup | Traffic per endpoint/instance | Blue → Green cutover | Weighted/cohort splits per stage |
| Mixed-version compatibility | Typically brief overlap, still check migrations | Critical | Blue/Green may access shared data concurrently | Critical throughout overlap |
| Observation | Once new version takes traffic | After every batch and full rollout | Pre/post-cutover | Every traffic stage |
| Rollback | Redeploy/restore old version | Roll back batch or full rollout | Switch route back to Blue | Drop weight to Stable/0% |
| Cost evidence | Downtime and recovery cost | Surge/headroom and rollout duration | Dual-pool overlap cost | Candidate capacity + telemetry/on-call |

## 9. Verifying Data Compatibility and Side Effects

### 9.1. Database Schemas

During Rolling, Blue-Green, and Canary, two versions may read/write the database concurrently. Tests must prove:

- Old code runs cleanly on expanded schemas.
- New code handles both old and new records.
- Backfills support checkpoints, retries, and reconciliation.
- Old columns/fields remain until all old consumers and rollback windows close.
- Code rollbacks never render newly written data unreadable.

Prefer expand-migrate-contract. Destructive migrations need separate gates and are typically decoupled from traffic-shifting releases.

### 9.2. API and Event Schemas

- Contract tests for old and new consumers/clients.
- Appropriate defaults/fallbacks for new enums/fields.
- Preserved support for event replay windows.
- Legacy queue messages do not crash new workers.
- Legacy workers do not ingest unparseable new payloads.
- DLQ/replays tested against exact consumer versions.

### 9.3. Caches, Sessions, and File Formats

Verify cache keys/serialization, session state, tokens, file outputs, and object metadata. When new formats break compatibility, use versioned keys, adapters, or shared representations during transitions.

### 9.4. Business Invariants

Example invariants:

| Flow | Invariant | Evidence |
| --- | --- | --- |
| Orders | One idempotency key creates at most one order | Duplicate counts and DB constraint reports |
| Payments | Amounts/currencies/order statuses match provider | Payment reconciliation |
| Inventory | Reservations never exceed stock or leak | Inventory invariant reports |
| Authorization | Zero cross-tenant access | Authorization tests/audits |
| Queues | Each message yields exact contracted side effects | Event IDs, processed logs, DLQ/replay reports |

Critical invariant failures must halt rollouts immediately per policy, even when HTTP success rates and latencies look healthy.

## 10. Testing Rollback and Recovery

### 10.1. Rollback Drills Must Actually Run

A documented runbook does not prove rollback works. Rehearse in staging or appropriate environments:

1. Deploy candidate using production procedures.
2. Inject a controlled fault or simulated rollback trigger.
3. Pause promotion and execute rollback per runbook.
4. Measure elapsed time from trigger to service recovery.
5. Verify health, routing, SLOs, and business invariants.
6. Reconcile data/messages/side effects.
7. Document manual steps, automation defects, and real durations.

### 10.2. Measuring True RTO

\[
T_{recovery} = T_{detect} + T_{decision} + T_{execute} + T_{verify}
\]

Where:

- `T_detect`: time from fault onset to detection.
- `T_decision`: time to evaluate and decide.
- `T_execute`: time to shift traffic or redeploy.
- `T_verify`: time to confirm SLOs and business outcomes recovered.

Measuring only rollback command execution while skipping detection and verification underreports true RTO.

### 10.3. Verifying Rollback Compatibility

Before rolling back, verify:

- Can old artifacts run against the current schema?
- Are newly emitted messages/events compatible with old consumers?
- Did config/secret contracts change?
- Can feature flags turn off safely?
- Did payments, emails, webhooks, or side effects already trigger?
- Do queues/workers hold active tasks or leases?
- Do Blue/Stable pools retain capacity and health?

If rollback is unsafe, contain impact and apply a roll-forward/adapter/repair plan. Never roll back binaries mechanically.

### 10.4. RPO and Reconciliation

Inspect committed data, emitted events, timed-out requests that may have succeeded, and unacknowledged tasks. Reconciliation must consult authoritative sources, idempotency keys, and provider references. Never assume a transaction failed merely because the client saw no response.

## 11. Measuring Traffic Shifting and Health Checks

### 11.1. Desired Weight vs. Actual Traffic

If Canary configures 10%, measure how many requests candidate actually handles. Load balancers and service meshes may balance by connection, request, endpoint, or hash key; observed shares can diverge from configured weights over short windows.

Required evidence:

- Desired weights and change timestamps.
- Actual request counts per version/target.
- Shares across identical request classes/cohorts.
- Pre-cutover open connections/sessions.
- Routing errors and fallback behavior.

### 11.2. Health Checks Are Not Business Checks

Health checks should remain lightweight, stable, and time-bounded technical checks. Business smoke tests validate real flows on safe data—never turn health endpoints into side-effecting write chains.

A verification suite may include:

- Startup/readiness/liveness probes.
- LB target health and endpoint registration.
- Synthetic read-only requests.
- Sandbox test transactions or controlled canary records.
- Post-test aggregate reconciliation.

### 11.3. Measuring Propagation and Connection Draining

When pulling a Pod/VM from traffic, measure time from deregistration request until zero new requests arrive. Track active connections, in-flight requests, WebSocket/gRPC streams, and worker tasks. Never assume traffic stopped just because a target state changed or an endpoint vanished from one API.

## 12. Samples, Observation Windows, and Confidence in Conclusions

### 12.1. Sample Floors

Predefine minimum samples per metric/route. For rare failure rates, small samples cannot prove low risk. If candidate receives 2 req/s and needs 3,600 requests, the sample floor alone takes 30 minutes.

### 12.2. Error Rate Uncertainty

Observing zero errors over a finite sample does not prove error probability is zero. By the approximate "rule of three," observing zero errors across \(n\) independent trials implies a 95% upper bound near \(3/n\). For example, 0 errors in 300 requests still allows an upper bound near 1%; 0 errors in 3,000 requests drops it near 0.1%.

This statistical approximation assumes independent, identically distributed samples. Real requests often correlate by user, host, region, or time window; interpret cautiously.

### 12.3. Observation Windows Must Cover Traffic Patterns

Size windows by:

- Minimum duration.
- Sample floor.
- Route/cohort/region coverage.
- Peak/low traffic variations if behavior differs.
- Cache/expiry/batch/queue cycles.
- Telemetry freshness and completeness.

When timers expire without meeting sample/coverage floors, hold. Missing telemetry is never a Pass.

### 12.4. Consecutive Windows

Requiring two or three consecutive passing windows reduces flapping, though overlapping rolling windows are not independent statistical samples. Hard thresholds or critical business violations must still trigger immediate stops.

## 13. Evidence Bundles and Conclusion Templates

### 13.1. Evidence Bundle Components

A reviewable bundle includes:

1. Release manifest: service, release ID, commit, digest, config, and migration revisions.
2. Test plan: objectives, hypotheses, workloads, expected thresholds, and owner.
3. Pre-deploy test reports: unit/integration/contract/security/performance.
4. Health/routing evidence: readiness, LB targets, EndpointSlices, traffic weights.
5. Observability snapshots: success/error, p95/p99, saturation, dependencies, and business metrics.
6. Sample/window report: request counts, durations, route/region/cohort coverage.
7. Data compatibility/reconciliation report.
8. Rollback drill: trigger, timestamps, recovery duration, RTO/RPO outcomes.
9. Cost/capacity report: surge, overlap, headroom, and observation costs.
10. Decision record: Pass/Warn/Hold/Fail, decision-maker, timestamp, and rationale.

### 13.2. Decision Record Template

```yaml
releaseDecision:
  service: orders-api
  releaseId: rel-2026-11-30-07
  strategy: canary
  artifactDigest: sha256:<verified-digest>
  environment: production
  stage: canary-10-percent
  observation:
    startedAt: "2026-11-30T08:00:00Z"
    endedAt: "2026-11-30T08:15:00Z"
    minDurationMet: true
    requestSamples: 12000
    sampleFloor: 10000
    telemetryFresh: true
  evidence:
    healthChecks: PASS
    trafficDistribution: PASS
    serviceSlo: PASS
    businessInvariants: PASS
    dataCompatibility: PASS
    rollbackDrill: PASS
    capacityHeadroom: PASS
  decision: PROMOTE
  approvedBy: release-owner
  recordedAt: "2026-11-30T08:16:00Z"
```

This is an illustrative schema. Production timestamps, samples, and outcomes must come from real systems; never copy template values into production evidence. `PROMOTE` is valid only once all mandatory gates pass and an authorized approver signs off.

### 13.3. Explicitly Bounded Conclusion Template

A clear conclusion states:

- Strategy and release identity tested.
- Environment, regions/cohorts, and timeframe.
- Objectives/thresholds met or missed.
- Sample counts and coverage limits.
- Data/rollback evidence.
- Observed cost/capacity.
- Decision and open conditions.

Example: "Canary 10% for digest X passed error/latency gates over 15 minutes with 12,000 requests across two regions; business invariants showed zero duplicate orders. Rollback drill achieved a 4-minute RTO. The export route lacked sufficient samples and remains Held; this conclusion does not cover export workflows."

Never declare a release "100% safe." State exact evidence scopes and unverified gaps.

## 14. Quality Gates: Pass, Warn, Hold, Fail, and Unknown

| Status | Condition | Action |
| --- | --- | --- |
| `PASS` | Sufficient samples/window/coverage; all hard and business gates met | Eligible to promote per policy |
| `WARN` | Minor regression within tolerance or signals needing watch | Hold stage or require review per policy |
| `HOLD` | Insufficient samples, short window, missed business cycle, or more evidence needed | Freeze traffic; assign owner and re-evaluation time |
| `FAIL` | Hard threshold breached, critical invariant violated, severe security/capacity event | Pause/contain/roll back per runbook |
| `UNKNOWN` | Telemetry stale, evaluator errored, version mapping broken, or untrusted source | Block promotion; restore visibility and re-evaluate |

Never combine disparate metrics into a weighted average score if healthy metrics can mask critical errors. A payment mismatch or cross-tenant leak may demand immediate halt even when every latency metric looks green.

## 15. Test Scenarios and How to Conclude

### Scenario A — Pod Ready Yet User Requests Fail

Candidate passes readiness, but order creation returns 500 due to bad database permissions.

**Evidence needed:** readiness results, application traces, DB errors, business smoke tests, and config revision.

**Conclusion:** technical readiness is insufficient; service/business gates fail. Keep candidate out of traffic or roll back/forward-fix per policy.

### Scenario B — Rolling Update Completes Yet Capacity Fails

Deployment reports `Complete`, yet CPU spikes on remaining Pods and p99 breaches SLO.

**Evidence needed:** rollout events, replica availability, CPU/memory, request distribution, p99, and dependency saturation.

**Conclusion:** controller completion does not prove readiness goals met; release failed capacity/SLO gates.

### Scenario C — Blue-Green Cutover Succeeds Yet Rollback Is Unsafe

Green wrote records using a new schema; Blue stays healthy yet cannot parse new data.

**Evidence needed:** migration reports, schema compatibility tests, data samples/reconciliation, and rollback rehearsal.

**Conclusion:** Blue staying up does not prove rollback-readiness. Build adapters/roll-forward or fix compatibility before claiming safe rollback.

### Scenario D — Canary 5% Lacks Sufficient Samples

After 10 minutes, candidate handled only 100 requests with zero errors.

**Evidence needed:** actual traffic share, request count, sample floor, route coverage, and telemetry freshness.

**Conclusion:** Hold. Never claim a 0% error rate; wait longer or run controlled supplementary tests.

### Scenario E — Canary Overloads Shared Database

Candidate gets only 5% traffic, yet its new query triggers database lock contention causing Stable to time out too.

**Evidence needed:** DB lock/query/connection metrics, versioned traces, Stable/Candidate errors, and routing share.

**Conclusion:** blast radius exceeded traffic weight; stop candidate and enforce dependency guardrails in policy.

### Scenario F — Rollback Command Finishes Yet RTO Fails

The rollback command exits in 30 seconds, yet the service takes 8 more minutes warming caches and draining queues.

**Evidence needed:** trigger, command duration, readiness, queue age, business recovery, and end-to-end timestamps.

**Conclusion:** RTO must measure through full service recovery, not command exit.

### Scenario G — Telemetry Drops Out During Observation Window

Metrics exporter stops emitting, causing dashboards to show 0% error rate.

**Evidence needed:** scrape/ingestion freshness, missing series, exporter logs, and source-of-truth request logs.

**Conclusion:** Unknown/Hold, never Pass. Restore telemetry or consult verified independent data sources.

## 16. Strategy Readiness Verification Runbook

| Step | Action | Output Evidence |
| --- | --- | --- |
| 1. Define | Record SLOs, downtime budget, RTO/RPO, and business invariants | Readiness acceptance criteria |
| 2. Identify | Pin release ID, artifact digest, config, and migration revisions | Release manifest |
| 3. Baseline | Collect metrics and workload profiles pre-rollout | Baseline snapshot |
| 4. Rehearse | Test routing, health, capacity, and failure paths in staging | Test reports and event timelines |
| 5. Rollout | Execute strategy per batch/weight/cutover policy | Controller/LB events and routing metrics |
| 6. Observe | Meet sample floors, durations, coverage, and telemetry freshness | Observation report |
| 7. Verify data | Check schemas, queues, side effects, and business invariants | Compatibility/reconciliation report |
| 8. Recover drill | Exercise pause/rollback/roll-forward per runbook | RTO/RPO evidence |
| 9. Decide | Assign Pass/Warn/Hold/Fail/Unknown per policy | Signed/recorded decision |
| 10. Close | Archive bundle and action items | Release evidence archive |

### 16.1. Rollout Stop Conditions

Halt traffic or batch progression when:

- Availability/downtime breaches budget.
- Errors/latencies breach hard thresholds.
- Healthy capacity drops below minimum.
- Dependency saturation threatens overall system stability.
- Critical business invariants break.
- Artifact/config identities cannot be verified.
- Telemetry turns stale or lacks version mapping.
- Rollback/data compatibility remains unproven where risk requires it.

### 16.2. Test Closure Conditions

Close testing only when the evidence bundle is complete, every mandatory test carries a clear status, exceptions hold owner approvals, conclusions explicitly document scope and limits, and release decisions carry timestamps. Skipped or unmeasured tests must be flagged unverified.

## 17. Strategy-Specific Evidence Checklists

### Recreate

- [ ] Downtime budget and maintenance communications defined.
- [ ] Baseline and synthetic probes run continuously across downtime.
- [ ] Startup/readiness and smoke tests pass before opening traffic.
- [ ] Migration/data compatibility and rollback artifacts verified.
- [ ] RTO/RPO measured via live rehearsal.

### Rolling Update

- [ ] Batch size and minimum healthy capacity sized for peak load.
- [ ] `maxSurge`/`maxUnavailable` or batch policy verified.
- [ ] Readiness/endpoint routing behaves properly per instance.
- [ ] Mixed-version contracts and data compatibility pass.
- [ ] Errors/latency/capacity observed after every batch.
- [ ] Batch pause/rollback functions cleanly.

### Blue-Green

- [ ] Green health, smoke, capacity, and configs verified pre-cutover.
- [ ] Actual traffic distribution matches cutover objective.
- [ ] Blue stays healthy with full capacity throughout rollback window.
- [ ] Green data/schemas do not break Blue compatibility.
- [ ] Cutback rehearsal achieves RTO and reconciliation.
- [ ] Dual-pool costs stay within budget.

### Canary

- [ ] Actual traffic share/cohorts measured by version.
- [ ] Sample floors, observation windows, and coverage met.
- [ ] Candidate/Stable compared on identical traffic classes.
- [ ] Shared dependencies and business invariants guarded.
- [ ] Hard stops/auto-pauses tested.
- [ ] Rollback shrinks exposure within RTO.

### General

- [ ] Release ID/digest/config/migration revisions recorded.
- [ ] Test reports bound to the exact final artifact.
- [ ] Telemetry fresh and queries reproducible.
- [ ] Evidence carries UTC timestamps, owners, and sources.
- [ ] Conclusions state Pass/Warn/Hold/Fail/Unknown and explicit limits.
- [ ] Exceptions carry approvers and remediation deadlines.

## 18. Practice Exercises

### Exercise 1 — Writing Acceptance Criteria

An order-creation API has a 99.9% success-rate SLO, p95 under 300 ms, and zero tolerance for duplicate orders. Write at least five measurable readiness criteria for a Canary release.

**Hint:** separate success/error rates, p95/p99, sample floors/windows, actual traffic share, dependency saturation, duplicate-order invariants, telemetry freshness, and rollback RTO. Hard business invariants cannot be offset by fast latency.

### Exercise 2 — Evaluating a Rolling Update

Deployment reports `Complete` and all Pods are Ready, yet 5xx errors doubled and healthy capacity dropped to 65% during peak demand. Identify missing evidence and make a decision.

**Hint:** inspect traffic by version/route, available replicas, CPU/DB saturation, p95/p99, and error budgets. If hard thresholds or capacity minimums broke, Fail/Pause; controller `Complete` is insufficient to promote.

### Exercise 3 — Blue-Green Rollback

Green receives 100% traffic. Blue remains running, yet a migration already contracted a column required by Blue code. List the evidence needed before declaring rollback-ready.

**Hint:** schema compatibility, migration state, data written by Green, adapter/forward-fix plans, cutback rehearsals, and reconciliation. If Blue cannot read the active schema, keeping Blue running does not mean rollback is safe.

### Exercise 4 — Canary Sample Floor

Candidate receives 4 requests/second, needs 2,400 valid requests, and has an 8-minute minimum observation duration. Calculate minimum time by sample floor and decide what to do when the 8-minute timer expires.

**Hint:** 2,400 / 4 = 600 seconds = 10 minutes. At 8 minutes only ~1,920 requests exist; Hold until samples/coverage complete or run controlled supplementary tests.

### Exercise 5 — True RTO

After an alert fires, detection/assessment takes 2 minutes, decision takes 1 minute, switching traffic back to Stable takes 40 seconds, and cache/queue recovery takes 4 minutes. Calculate total recovery time and compare against a 6-minute RTO.

**Hint:** total is ~7 minutes 40 seconds, breaching the 6-minute RTO. Optimize detection, decision speed, cache warm-up, or queue recovery; never report rollback finished at the 40-second mark.

## Key Takeaways

- Readiness must prove the service serves requests accurately, not merely that processes/Pods report Ready.
- Define SLOs, downtime budgets, capacity, data invariants, and RTO/RPO before testing.
- Bind evidence to release IDs, immutable digests, config/migration revisions, environments, and timestamps.
- Recreate requires measuring downtime/startup/recovery; Rolling requires capacity and mixed-version checks; Blue-Green requires cutover and rollback readiness; Canary requires actual exposure, samples, and Candidate-vs.-Stable comparisons.
- Health checks never replace synthetic tests or business invariants.
- Sample floors, observation duration, coverage, and telemetry freshness jointly determine evidence sufficiency.
- Rollback drills must measure through SLO and business workflow recovery, not just command duration.
- Data/schema/message compatibility determines whether rollback is safe or forward-fix is mandatory.
- Use Pass/Warn/Hold/Fail/Unknown; missing data never counts as Pass.
- Evidence bundles and decision records let reviewers audit conclusions and their limits.
