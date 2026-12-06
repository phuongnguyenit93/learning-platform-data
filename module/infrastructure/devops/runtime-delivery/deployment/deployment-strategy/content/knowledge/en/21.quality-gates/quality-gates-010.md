# Verifying Post-Deployment Success and Handing Off to Normal Monitoring

A completed deploy command only proves the deployment system applied the new version as configured. It does not prove users can complete business workflows, data is accurate, dependencies work properly, latency meets targets, or background jobs process normally. Therefore, after every release, a post-deployment verification gate (post-deployment quality gate) is needed before declaring success and handing responsibility from the release team over to day-to-day operations monitoring.

This lesson belongs to the **Quality Gates** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. It guides multi-layer post-deploy verification, setting promote/hold/rollback rules, observing during a soak window, recording evidence, and executing a complete handoff to operations/on-call on Kubernetes or cloud.

## 1. Distinguishing Deploy Completion From Release Success

Deploy is the act of pushing artifacts/configurations into an environment. Release success is the verified outcome meeting technical and business criteria. A wide gap can separate these two states:

- Deployment controller reports rollout complete, yet a new route returns 500.
- Pods are Ready, yet initial requests fail due to cold caches.
- Canary shows a low error rate, yet traffic volume is too small to conclude.
- Health endpoint returns 200, yet payments or order creation fail.
- APIs work, yet consumers stop draining queues, building up backlog.
- New app runs fine, yet a database migration prevents old versions from rolling back.
- Technical metrics look stable, yet alerts are not routed to the right on-call team.

A post-deploy quality gate must answer:

1. Were the exact artifact, config, and release deployed?
2. Are instances ready and is traffic routed properly?
3. Do critical business journeys work?
4. Are data, events, and side effects accurate?
5. Are errors, latency, traffic, and saturation within thresholds?
6. Are dependencies, queues, and background tasks healthy?
7. Can we stop, rollback, or roll forward if issues arise?
8. Does operations have dashboards, alerts, runbooks, and ownership details?

Only when conditions suited to the risk level pass should a release be marked successful and handed over to normal monitoring.

## 2. Lifecycle of a Post-Deployment Quality Gate

A common workflow covers these stages:

~~~text
Deploy artifact/configuration
            |
            v
Check rollout and infrastructure state
            |
            v
Verify readiness and traffic routing
            |
            v
Run smoke tests and critical journeys
            |
            v
Check data, dependencies and async work
            |
            v
Observe metrics during soak window
            |
       +----+----+
       |         |
       v         v
    Gate PASS  Gate FAIL / uncertain
       |         |
       v         v
 Handoff to    Hold / rollback /
 normal ops    roll-forward / investigate
       |
       v
 Close release watch and record evidence
~~~

Not every release requires the same soak duration or check suite. A static text change may need only route and asset checks; a checkout, payment, or data-migration release requires deeper business verification, reconciliation, and recoverability checks.

### Status Milestones to Distinguish

| Status | Meaning |
| --- | --- |
| Deployed | Artifact/configuration applied |
| Rolled out | Controller finished replacing workloads per strategy |
| Ready | Instances meet readiness conditions |
| Smoke passed | Quick checks and critical journeys succeeded |
| Observing | Monitoring metrics and business outcomes during soak window |
| Accepted | Mandatory quality gates passed, release accepted |
| Handed off | Dashboards, alerts, runbooks, and ownership transferred |
| Closed | Release watch ended, evidence saved, release record closed |

Release management systems can merge some statuses, but transition rules must stay explicit. Never apply the single label "success" to every milestone.

## 3. Defining Quality Gates Before Deployment

Gates are effective when defined prior to release, measurable, and owned. Deciding criteria only after seeing errors tempts teams to loosen thresholds to justify an unsafe release.

Each gate should define:

- **Scope:** service, route, region, cluster, tenant, or cohort checked.
- **Signal:** metric, test, log, trace, controller state, or business outcome.
- **Threshold:** pass/fail boundaries including time window and minimum samples.
- **Owner:** person/team responsible for reading results and deciding.
- **Action:** promote, hold, rollback, roll forward, or open an incident.
- **Evidence:** dashboard links, test results, release ID, and verification timestamps.

Examples:

| Gate | Illustrative Pass Condition | If Unmet |
| --- | --- | --- |
| Artifact identity | Image digest, commit, and config match release record | Halt promotion, verify pipeline/artifact |
| Workload | Desired replicas available; no prolonged Pod failures | Hold rollout, inspect scheduling/probes |
| Critical smoke | Health and critical journeys succeed | Halt candidate traffic, fix or rollback |
| Error rate | 5xx/timeouts within SLO in a sufficient-sample window | Pause or rollback by severity |
| Latency | p95/p99 within SLO and regressions within limits | Hold current traffic or rollback |
| Data correctness | No mismatches, duplicates, or invariant breaches | Halt release and trigger data remediation |
| Async processing | Queue age/lag/retries/DLQ within limits | Hold, resolve consumer/dependency |
| Operations handoff | Dashboards, alerts, runbooks, owner, and rollback plan confirmed | Do not close release watch yet |

Thresholds in the table are illustrative. Calibrate values to SLOs, baselines, traffic volume, and business criticality.

## 4. Verifying Exact Artifact and Rollout State

Before running business tests, verify the environment runs the exact release. Testing the wrong image, namespace, or region invalidates test results for the current release.

Items to cross-check:

- Release ID, commit SHA, build number, and image digest.
- Actual tag and digest on running containers.
- Helm chart, Kustomize overlay, or manifest version.
- ConfigMap, Secret references, and feature flag versions.
- Database migration version and schema compatibility.
- Updated cluster, namespace, region, and workload.
- Desired, Ready/Available replica counts, and Pod restarts.
- Service endpoints, Ingress/Gateway routes, and load balancer target health.

Kubernetes verification examples:

~~~bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout -o wide
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n checkout
kubectl get endpointslice -n checkout
~~~

These commands report current workload and endpoint state. Inspect image digests in Pod specs/statuses, rollout history, and release metadata via your environment's deployment tooling.

### Rollout Complete Is Not Enough

Rollout complete means the Deployment controller satisfied its rollout rules. It does not prove:

- Gateways/global load balancers have converged routes.
- All regions or clusters have updated.
- Real user requests can complete business workflows.
- Dependencies are free of overload.
- Queue consumers have no lag.
- Data is uncorrupted.
- SLOs still hold once traffic scales up.

Therefore, controller status is only an initial technical gate.

## 5. Verifying Readiness, Endpoints, and Traffic Routing

Post-deploy, confirm Pods enter service discovery only when truly ready and traffic reaches the right backends.

Checkpoints:

1. Startup probes complete; readiness stays steady without flapping.
2. Ready Pods appear in EndpointSlices or backend target groups.
3. NotReady/terminating Pods are removed from new request paths.
4. Service selectors, ports, targetPorts, and network policies match.
5. Ingress/Gateway routes, TLS, and host/path/header rules match.
6. Load balancer health checks and connection draining work properly.
7. Canary/Blue-Green weights or selectors match desired ratios.
8. DNS/global routing has converged if regional endpoints changed.

Test both from inside the cluster and along the actual external path users take. An internal Pod request can succeed while ingress, WAF, TLS, or gateway routing fails.

### Layer-by-Layer Route Verification

| Layer | Evidence |
| --- | --- |
| Pod | Readiness condition, container ports, and startup logs |
| Service | EndpointSlice lists healthy expected Pods/ports |
| Ingress/Gateway | Route accepted/programmed, backendRefs, and rule matching |
| Regional load balancer | Backend health, weights, and connection draining |
| Global traffic manager/DNS | Regional targets, failover policy, TTL, and traffic split |
| Client | Requests over real network paths get expected responses |

Never conclude all production routing works from a single internal `curl` command.

## 6. Smoke Tests and Business Journey Verification

Smoke tests are short checks confirming core functions work post-deploy. They should run fast, stay reliable, report clear outcomes, and avoid uncontrolled side effects.

A smoke suite can include:

- Health/readiness endpoints.
- Authentication with an appropriate test identity.
- Reading prepared sample data.
- Executing a write in a test tenant/sandbox.
- Checking response schemas, status codes, and error formats.
- Calling through real gateways/ingresses.
- Checking a critical dependency.
- Verifying business results in persistent storage.

### Smoke Tests Differ From Comprehensive Tests

Smoke tests do not replace pre-deploy unit, integration, contract, regression, performance, or security testing. Their goal is catching obvious deployment errors in production or staging right after release.

Never run tests that trigger real payments, customer emails, shipments, or partner webhooks in production without approved sandbox/cleanup controls. Use clearly tagged test accounts/data, idempotency keys, or read-only flows.

### Checkout Journey Example

| Step | Check | Expected Confirmation |
| --- | --- | --- |
| 1 | Call cart API with test identity | Auth and routing work |
| 2 | Compute price and shipping fee | Currency, tax, and total match |
| 3 | Create test order with idempotency key | Exactly one order created |
| 4 | Inspect order status | Initial status accurate |
| 5 | Verify event/order records | Data and related events consistent |
| 6 | Check background worker task | Job completes or enters valid pending state |
| 7 | Run sandbox cleanup/refund if needed | No leftover test side effects |

Journeys need timeouts, expected outputs, and test-data cleanup. If writes cannot be safely cleaned up, use test modes or read-only checks.

## 7. Verifying Data and Version Compatibility

A release can run cleanly yet corrupt data or break compatibility with coexisting versions. Before accepting a release, verify:

- Schema migrations completed at the exact version.
- Old/new apps coexist safely across the rollout window.
- Record counts, monetary totals, states, and business invariants hold.
- No duplicate transactions or retry side effects occur.
- Event schemas and consumers remain compatible.
- New cache keys/formats do not break old readers.
- Rollback artifacts remain viable against current state, or a recovery plan exists.
- Backups/PITR and RPO/RTO are verified if migrations carry data risk.

For instance, changing amounts from major currency units to minor units cannot rely on HTTP 200 smoke checks alone. Verify test orders, totals, currencies, rounding, and how old versions read the records.

### Data Checks by Risk Level

| Change Scope | Suggested Checks |
| --- | --- |
| UI/text only | Display and route smoke tests |
| Additive API changes | Contract tests with old/new clients and response schemas |
| Business logic changes | Sample input/output comparisons, invariants, and workflows |
| Schema expand/backfill | Record counts, mismatches, nulls, duplicates, and backfill progress |
| Destructive migration | Backup/PITR, compatibility, rollback/roll-forward plans, and approvals |
| Payment/event side effects | Idempotency, event counts, reconciliation, and provider states |

Never mark a release successful if serious data correctness bugs exist simply because HTTP metrics remain green.

## 8. Checking Dependencies and Background Tasks

Services depend on databases, caches, message brokers, identity providers, search, storage, and external APIs. A dependency can pass isolated smoke checks yet degrade under post-rollout production load.

Check:

- Database connection pools, query latency, lock waits, and replication lag.
- Cache availability, hit ratio, evictions, and key versions.
- Broker connections, publish/consume rates, consumer counts, and lag.
- Queue backlogs, oldest message age, retries/redeliveries, and DLQs.
- Worker restarts, job completion rates, and processing durations.
- Downstream API errors, timeouts, rate limits, and circuit breakers.
- Object storage, DNS, TLS, secrets, and certificates.

For workers, verify both in-flight and acknowledged/committed messages. Rolling back consumers does not undo messages already processed or side effects already emitted.

### Post-Deploy Queue Checks

| Signal | Acceptance Condition |
| --- | --- |
| Arrival/completion rate | Consumers keep pace with arrivals or backlog drains on schedule |
| Oldest message age | Within business deadlines/SLOs |
| Retries/redeliveries | No abnormal post-release spike |
| DLQ | No new error bursts or critical dead-lettered messages |
| Consumer health | Replicas active, no continuous restarts, progress/offsets advancing |
| Data reconciliation | Zero dropped or duplicate work |

High queue depth is not automatically a bad release if processing a scheduled batch. Compare against baselines, deadlines, and drain times.

## 9. Evaluating the Four Golden Signals Post-Deploy

Once smoke tests pass, observe Errors, Latency, Traffic, and Saturation over the soak window. Segment metrics by service, route, region, workload class, and release version.

| Signal | Metrics | Acceptance Question |
| --- | --- | --- |
| Errors | 5xx, timeouts, business failures, retries, DLQ | Any new errors or error ratio exceeding SLO? |
| Latency | p50/p95/p99, dependency durations, queue waits | Did tail latency degrade vs. baseline? |
| Traffic | RPS, bytes, route mix, message arrivals | Does candidate get expected load and enough samples? |
| Saturation | CPU/throttling, memory, disk, network, pools, queues | Is any resource/dependency nearing limits? |

### Baseline Comparison

Baselines should come from a representative pre-release period with matching traffic conditions whenever possible. Align:

- Same route or workload class.
- Same region/tenant cohort when request mixes differ.
- Same hour/day window for cyclical traffic.
- Same metric semantics, histogram buckets, and sampling policies.
- Same exclusions for health checks/synthetic traffic.

If candidate traffic is too sparse, samples are insufficient to evaluate percentiles or error ratios. Hold current traffic share or keep observing; never conclude `PASS` just because no errors appeared yet.

## 10. Soak Time and Observation Closure Conditions

Soak time is how long a release stays at a given traffic/replica level to observe real behavior before promoting or closing the release watch.

Suitable duration depends on:

- Risk level and change scope.
- Traffic volume and load cycles.
- Job/cron/queue workflow schedules.
- Cache warm-up, token/session lifetimes, and TTLs.
- Replication or eventual consistency delays.
- Sample counts needed to evaluate SLIs.
- Time needed to detect issues occurring only at peak hours or batch windows.

A high-traffic API may gather enough samples in minutes; a nightly job requires observing at least one relevant job cycle or running proven equivalent tests. Never fix one soak duration for every release.

### Conditions to End Soak

Observation can conclude when:

1. Minimum duration for the risk tier has elapsed.
2. Request/job volume is sufficient for evaluation.
3. Error rate and latency meet thresholds.
4. Saturation and dependency loads have stabilized.
5. Queues/workers show no abnormal backlogs or DLQs.
6. No data correctness issues or new release-related incidents exist.
7. Alerts and dashboards function properly.
8. Authorized parties accept the release and ownership is handed off.

If any condition lacks data, keep status as `Observing`/`Unknown` instead of `PASS`.

## 11. Deciding PASS, HOLD, ROLLBACK, or ROLL-FORWARD

Quality gates must have explicit outcomes:

| Decision | When Used | Action |
| --- | --- | --- |
| PASS | All mandatory gates pass with sufficient evidence | Promote or hand off as planned |
| HOLD | Insufficient samples, unstable metrics, or investigation needed | Hold current traffic/replicas, do not promote |
| ROLLBACK | Candidate causes severe bugs and state remains compatible with old version | Stop new traffic, rollback per runbook, and verify |
| ROLL-FORWARD | State has moved forward or old artifact is incompatible | Fix and ship a new version compatible with current state |
| INCIDENT | User/data impact requires incident coordination | Trigger incident process with clear containment and ownership |

Rollback is not always safe. If a migration made destructive changes or the new version emitted irreversible side effects, reverting the image can worsen errors. Check state, schemas, messages, and external systems before picking recovery paths.

### Unmet Gates With Unclear Causes

When metrics are missing, telemetry drops, or tests are inconclusive, never assume success. Keep the rollout safe, restore observability, and collect evidence. If maintaining the candidate safely is impossible, apply pre-assessed stop/rollback measures.

## 12. Quality Gates by Deployment Strategy

Each strategy has different verification checkpoints:

| Strategy | Gate Before Opening Traffic | Gate During Rollout | Gate Before Closure |
| --- | --- | --- | --- |
| Recreate | Artifact, config, migration, and dependencies ready | New instances Ready, smoke tests and routes working | SLO, data correctness, and queues stable under load |
| Rolling Update | Schema/API compatible across old and new versions | Each Pod batch Ready, no error/latency regression | All new replicas healthy, zero unexpected old Pods |
| Blue-Green | Green warm-up, smoke tests, data/config compatible | Cutover weights, backend health, and synthetic journeys | Traffic shifted cleanly; Blue kept for planned rollback window |
| Canary | Accurate candidate identity, telemetry, and routing weights | Ramp traffic via gates, sufficient samples and soak time | Full promotion or candidate rollback; verify stable health |

### Recreate

Since the old version may stop before the new version is ready, pre-deploy gates and startup checks require careful preparation. Once new instances come up, smoke tests and business checks must pass before considering service restored. If downtime occurred, measure actual client-visible outage duration.

### Rolling Update

Monitor batch by batch, not just final state. One batch can spike latency or error rates before the Deployment controller flags errors. Ensure old and new versions share schema/API compatibility throughout the overlap window.

### Blue-Green

Green must be warmed and tested before cutover. Post-switch, confirm load balancers converged and real requests hit Green. Retain Blue fallback for the defined window, while ensuring Blue remains compatible with any data Green wrote.

### Canary

Define conditional ramp steps—for instance `1% → 5% → 20% → 50% → 100%` (percentages illustrative). Each step needs sufficient volume and a soak window; halt expansion if errors, latency, saturation, or business metrics degrade. Never promote based solely on traffic percentage shifted.

## 13. Handoff From Release Team to Normal Operations

Handoff is more than sending a "deploy done" message. Operations needs sufficient context to spot issues, understand changes, and act on alerts.

A handoff package should contain:

- Release ID, service, environment, cluster/region, and deploy timestamp.
- Image digest, commit, chart/manifest, and config versions.
- Summary of business/technical changes and impact scope.
- Rollout, smoke test, data validation, and soak gate results.
- Main dashboards and release-scoped dashboards.
- New/modified alerts, thresholds, owners, and escalation routes.
- Runbooks for common failures, rollback/roll-forward, and dependencies.
- Migration/schema/event/API compatibility and rollback boundaries.
- Known issues, residual risks, workarounds, and remediation deadlines.
- Accountable owners for service, database, platform, and incident command.
- Release watch end time and ownership acceptance.

### Who Owns What?

| Role | Handoff Responsibility |
| --- | --- |
| Release owner | Confirm release identity, gate outcomes, and residual risks |
| Service owner | Own business behavior and technical decisions for the service |
| On-call/SRE | Receive dashboards, alerts, runbooks, and coordinate operational response |
| Platform/Infrastructure | Monitor clusters, networking, ingress, storage, and capacity |
| Database owner | Confirm migrations, data integrity, and backup/recovery |
| Product/Business owner | Confirm business flows, user impact, and acceptance criteria |

One person may fill multiple roles in small teams. Even then, every responsibility must name an explicit owner; never leave rollback or data recovery ownership unassigned.

## 14. Dashboards, Alerts, and Runbooks Before Handoff

Before transitioning to normal monitoring, verify:

1. Dashboards load under on-call permissions.
2. Metrics carry fresh data with no scrape gaps or wrong labels.
3. Alert rules are loaded and notification routes reach the right channel/on-call.
4. Alert tests or notification-route checks ran per procedure.
5. Runbooks list initial triage steps and mitigation actions.
6. Dashboards distinguish release/version between stable and candidate.
7. Dependency dashboards and service maps are accessible.
8. Logs/traces include correlation IDs without exposing secrets/PII.

An alert configured in code that never routes to the on-call responder remains an operational gap. Test the alert path end-to-end, not just rule syntax.

### Minimum Runbook Contents

Runbooks should document:

- Symptoms and impact severity.
- First dashboards/metrics to inspect.
- How to identify affected release, route, region, and dependencies.
- Safe inspection commands with explicit namespaces/contexts.
- Conditions to pause rollout or shift traffic.
- Conditions to rollback artifacts, roll forward, or declare an incident.
- Impacts on databases, queues, messages, and side effects.
- How to verify system recovery.
- Contacts and escalation paths.

Do not place secrets, tokens, or destructive commands in runbooks without clear warnings and permission gates. Data recovery procedures must name authorized personnel and approval requirements.

## 15. Release Watch and Criteria to Enter Normal Monitoring

Even after technical and business gates pass, a release watch period with active deployer monitoring may still be needed. Handoff to normal operations happens once the receiving team confirms it can monitor and respond independently.

A standard sequence:

1. Release owner walks through changes and verification results.
2. On-call opens dashboards and confirms alert/notification routing.
3. Both sides review known issues, rollback boundaries, and escalations.
4. On-call formally accepts ownership.
5. Release owner stays available through the agreed watch window.
6. When watch ends without open incident triggers, formally close the release.

If alerts remain open, metrics stay unstable, or data reconciliation is incomplete, never close the release watch simply because the scheduled window expired. Hand over into incident/problem follow-up with clear owners and deadlines.

## 16. Situations Requiring Keeping the Release Unaccepted

| Situation | Why Not PASS Yet | Action |
| --- | --- | --- |
| Pods Ready yet smoke tests fail | Workloads pass probes while business logic fails | Hold traffic/promotion, inspect routes and dependencies |
| Low error rate with tiny traffic | Insufficient samples to conclude | Extend soak or run appropriate synthetic tests |
| p95 passes yet p99 exceeds SLO | Tail latency still hurts a user cohort | Inspect outliers, dependencies, and request classes |
| Canary healthy yet stable saturation climbs | Candidate may strain shared dependencies | Reduce/pause candidate and assess shared dependencies |
| Queue depth drops yet DLQ spikes | Work may be falling out of normal processing | Inspect DLQ, retries, and business reconciliation |
| Migration succeeded yet old version cannot read new schema | Artifact rollback is unsafe | Hold release state and confirm roll-forward/recovery |
| Alerts fail to reach on-call | Incident detection and response unassured | Fix notification routing and re-verify |
| Dashboards miss post-deploy metrics | Observational evidence incomplete | Restore telemetry, stay in `Observing` |
| Global routing has not converged | Users in some regions still hit old/failing backends | Check DNS/load balancers and each region |
| Known issue lacks an owner | Operational risk goes unowned | Assign owner, deadline, and escalation before handoff |

## 17. Saving Release Evidence and Audit Trails

Every release needs a record enabling others to trace what shipped, how it was tested, and why it was accepted.

A release record can store:

| Field | Content |
| --- | --- |
| Release ID | Unique release identifier |
| Service/environment | Service name, namespace, cluster, and region |
| Artifact | Image digest, commit SHA, build ID |
| Configuration | Chart/manifest, config version, and feature flags |
| Strategy | Recreate, Rolling Update, Blue-Green, or Canary |
| Timeline | Start, rollout complete, smoke pass, soak start/end, handoff |
| Gate results | PASS/HOLD/FAIL and evidence links per gate |
| Metrics | Errors, latency, traffic, saturation, and business SLIs |
| Data | Migration ID, schema version, reconciliation, and compatibility |
| Recovery | Rollback/roll-forward/compensation plan and boundaries |
| Ownership | Release owner, service owner, on-call, and acceptor |
| Follow-up | Known issues, actions, owners, and due dates |

Link to dashboards, test reports, traces, change records, and incidents if any. Never take one dashboard screenshot and treat it as complete evidence without time ranges, filters, or release identity.

## 18. Practice: Validating Checkout API Release and On-Call Handoff

**Context:** Checkout API upgrades from v1 to v2 via Canary. Candidate ramped gradually to 100%, Deployment controller reports complete, and basic smoke tests succeeded. The team must verify business logic, metrics, queues, and data before handing off to operations.

### Part A — Verify Release and Routing

1. Cross-check release ID, image digest, config, and namespace.
2. Check Ready/Available replicas, restarts, EndpointSlices, and Gateway routes.
3. Confirm production traffic reaches v2 across all expected regions.
4. Confirm no unintended candidate/stable backends remain.

### Part B — Run Critical Journeys

1. Use test identity to read cart.
2. Compute price, tax, and shipping fee; compare against expected values.
3. Create a test order using an idempotency key in an allowed environment/flow.
4. Verify order record, events, and sandbox payment state.
5. Confirm workers complete tasks without duplicates.
6. Clean up or mark test data per policy.

### Part C — Read Quality Gates During Soak Window

1. Compare 5xx/timeouts, p95/p99, and traffic mix against baseline.
2. Inspect CPU, memory, throttling, DB pools, query latency, and caches.
3. Inspect queue depth, oldest age, consumer lag, retries, and DLQ.
4. Check SLIs/SLOs and error budget.
5. Confirm duration/samples meet the risk tier; if data is missing, stay in `Observing`.

### Part D — Handoff

1. Open primary and release dashboards for on-call.
2. Confirm alerts route properly and runbooks are accessible.
3. Present migrations, compatibility, and rollback boundaries.
4. Log known issues, owners, deadlines, and escalation paths.
5. Obtain ownership acknowledgement from on-call.
6. Close release watch once zero unresolved conditions remain.

### Result Sheet

| Item | Evidence to Store |
| --- | --- |
| Release identity | Release ID, digest, commit, config, and environment |
| Rollout/routing | Replicas, readiness, endpoints, Gateway/LB, and regions |
| Smoke/business | Test runs, expected/actual results, and test data |
| Data integrity | Migration, schema, order/payment/event reconciliation |
| Errors/latency | Error ratio, p95/p99, windows, and baseline |
| Traffic/saturation | RPS/mix, CPU, memory, pools, queues, and dependencies |
| Async processing | Oldest age, lag, retries, DLQ, and completion |
| Soak | Duration, volume, gate results, and decision maker |
| Operations | Dashboards, alert routes, runbooks, and on-call acknowledgement |
| Release closure | Known issues, owners, follow-ups, and watch closure time |

## 19. Lab Completion Criteria

Learners complete the exercise when they can:

1. Distinguish deploy complete, rollout complete, smoke passed, accepted, and handed off.
2. Define quality gates with scope, signal, threshold, owner, action, and evidence.
3. Verify artifacts, configurations, workloads, endpoints, and traffic routing.
4. Design smoke tests for key business journeys without unintended side effects.
5. Verify schemas, data, events, and rollback/roll-forward viability.
6. Interpret errors, latency, traffic, saturation, and dependency/queue health.
7. Select soak times based on risk, traffic volume, and business cycles.
8. Decide `PASS`, `HOLD`, `ROLLBACK`, `ROLL-FORWARD`, or `INCIDENT`.
9. Apply appropriate gates to Recreate, Rolling Update, Blue-Green, and Canary.
10. Hand off dashboards, alerts, runbooks, known issues, and ownership to on-call.
11. Save release evidence and close release watch under clear criteria.

A release should only be accepted when evidence proves the new version works correctly across users, data, and operations. When quality gates are predefined, soak windows fit the risk, and on-call holds complete dashboards, alerts, runbooks, and ownership, teams can transition from release activities to normal monitoring while retaining fast response if post-deploy issues emerge.
