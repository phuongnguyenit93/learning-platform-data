# Arranging Proactive Checks and Enhanced Monitoring When Launching a Service

When a service is newly opened to users or production traffic ramps up, waiting for customers to report failures detects issues far too late. A deployment can report success while business journeys fail to complete, dependencies begin slowing down, queues build up, or a cohort of tenants loses access. Monitoring only CPU, memory, and HTTP status codes can miss failures that directly affect business outcomes.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, proactive checks and enhanced monitoring catch issues early during go-live, verify the service behaves as expected, and provide reliable signals to decide whether to continue, pause, or roll back the rollout. Teams must design synthetic checks, business probes, health checks, dashboards, alerts, ownership, and on-call coverage aligned with the launch scope. The Operational Readiness Review (ORR) must inspect signal quality, probe safety, and actionability when signals degrade.

Enhanced monitoring does not mean creating excessive alerts. Every check must answer an operational question, carry a threshold and owner, and avoid unwanted load or side effects. Signals must reflect both technical health and user outcomes; on-call staff must know when to intervene and which actions are permitted.

## 1. Goals of Proactive Checks During Go-Live

A proactive check is a scheduled or purposefully triggered action to verify that a feature, dependency, or journey still works. It may send synthetic requests, read a test record, verify queue progress, or call health endpoints.

Primary goals:

- Detect failures before users or support tickets report them.
- Verify critical journeys work end to end.
- Validate dependencies and newly deployed regions.
- Confirm configuration, DNS, certificates, identities, and routes are accurate.
- Measure latency and errors from the user's perspective.
- Confirm alerts, paging, and runbooks can trigger properly.
- Provide evidence for each rollout wave.
- Detect regressions after ramping traffic or enabling features.

### Proactive vs. Passive

| Approach | Signal Source | Example |
|---|---|---|
| Proactive/synthetic | Purposefully generated test requests or actions | Logging in with a synthetic account, querying test order status |
| Passive/real-user | Real user traffic and behavior | Real User Monitoring, request latency, customer errors |
| Infrastructure monitoring | Metrics from compute/network/storage | CPU, memory, disk, node health |
| Application monitoring | Metrics/logs/traces from the app | Exception rates, DB pools, dependency latency |
| Business monitoring | Business outcomes and domain data | Payment success, order completion, queue age |

Signal types complement each other. Synthetic checks catch outages before real traffic arrives, yet cannot represent every tenant, device, dataset, or user behavior. Real-user telemetry reflects actual traffic yet detects slowly during low-volume periods.

## 2. Identifying Journeys and Scope to Monitor

Do not start with a list of available metrics. Start with the journeys that users and dependent systems rely on.

For each journey, document:

- Initiating user or system.
- Entry points and key endpoints.
- Traversed services and dependencies.
- Target business state to reach.
- Expected completion time.
- Side effects to verify.
- Failure modes and degraded behaviors.
- Potentially affected tenants, regions, or cohorts.
- Technical owner and business owner.

### Journey Examples

**Login:** identity provider authenticates principal, application creates scoped session/token, user accesses permitted pages and cannot access unauthorized data.

**Order creation:** API accepts request, order persists, payment processes or transitions properly to pending, event emits, and user queries final status.

**Document upload:** file persists, malware scan completes, metadata matches object, and authorized user can download it again.

**Event processing:** message arrives, consumer updates domain state, retries create no duplicates, and backlog drains.

### Prioritizing by Criticality

Prioritize flows that:

- Generate revenue or complete transactions.
- Handle authentication and authorization.
- Write, delete, or transition critical data states.
- Integrate with payments, identity, or partners.
- Run asynchronous tasks impacting business deadlines.
- Execute recovery, failover, and support flows.

A health endpoint can return green while the payment journey fails. Choose probes aligned with the outcomes the service must deliver.

## 3. Selecting Proactive Check Types

Each probe type carries distinct scope and risk. Use the simplest probe capable of proving what needs verification.

| Probe Type | Purpose | Example |
|---|---|---|
| Liveness check | Confirm process is alive and unhung | Runtime endpoint or process heartbeat |
| Readiness check | Confirm instance is eligible for traffic | Check startup, config, and mandatory dependencies |
| Dependency check | Verify connectivity or dependency health | DB ping, broker metadata, provider status |
| Synthetic transaction | Execute a representative journey | Create test transaction and verify state |
| Business probe | Check meaningful business conditions | Order completion, payment settlement, queue age |
| External availability check | Test from outside deployment region | Probe DNS, TLS, and public endpoints |
| Security control probe | Verify policies or permissions | Controlled negative authorization tests |
| Recovery probe | Verify fault recovery capability | Check replicas, restore evidence, or failover status |

### Choosing Probes by Question

- Is the process alive? Use liveness.
- Can the instance take requests? Use readiness.
- Is a dependency reachable? Use a dependency probe.
- Can users complete business tasks? Use synthetic transactions or business probes.
- Can external users reach the service? Use external probes from appropriate vantage points.
- Does the system recover from failures? Use planned recovery validation.

Never rely on a single endpoint to represent every aspect of readiness.

## 4. Designing Semantically Sound Health Checks

Health checks must distinguish process, instance, and service. A shallow check can report false health; an overly deep check can eject instances from load balancers when a minor dependency fails.

### Liveness

Liveness indicates whether the process is alive enough to continue or needs restarting. It should generally not depend on every external dependency. If the DB slows temporarily, liveness should not trigger mass pod restarts causing a restart storm.

### Readiness

Readiness indicates whether the instance is fit to receive new traffic. It may verify:

- Startup completed.
- Mandatory configuration loaded.
- Required connection pools or clients initialized.
- Instance is not draining/in maintenance.
- Critical dependencies meet minimum conditions.

Readiness should reflect degraded-mode design. If a non-critical dependency fails while the service can still serve read-only traffic, do not automatically pull every instance out of rotation.

### Startup Checks

For slow-starting applications, startup probes prevent liveness/readiness from evaluating instances prematurely. Set timeouts, periods, and failure thresholds based on actual startup timings.

### Health Checks Must Not Induce Heavy Load

Never run heavy queries, large table scans, or chains of vendor API calls every few seconds. Use lightweight checks, cache dependency status with sensible TTLs, and separate internal probes from end-to-end synthetic transactions.

## 5. Designing Safe Synthetic Transactions

Synthetic transactions simulate a business journey using dedicated test accounts, data, and endpoints. They catch issues invisible to health endpoints.

### Principles

- Use dedicated synthetic tenants/accounts.
- Use namespaced data or clear markers.
- Never trigger real payments, emails, SMS, or webhooks without sandboxes/sinks.
- Attach a unique correlation ID to every operation.
- Use idempotency keys to avoid duplicates.
- Enforce clear cleanup or TTLs.
- Limit frequency and concurrency.
- Avoid broad admin privileges if unneeded.
- Never log secrets or PII.
- Assign a probe owner and maintenance schedule.

### Steps of a Synthetic Journey

1. Prepare test principal and data.
2. Call entry endpoint like a user.
3. Track responses and correlation IDs.
4. Check business state via the authoritative source.
5. Verify required events or side effects.
6. Measure completion duration.
7. Log results and clean up test data.

### Avoiding Superficial Checks

A probe calling only `GET /health` does not prove users can log in or create orders. A probe creating an order without checking payment/fulfillment may pass while transactions stay incomplete. Define the journey endpoint and terminal state to verify.

### Read-Only vs. Write Probes

Read-only probes carry lower risk but miss write paths. Write probes test more thoroughly yet create data and side effects. Use write probes only with sandboxes, synthetic accounts, idempotency, cleanup, and approved limits.

## 6. Choosing Probe Execution Locations

Execution location shapes outcomes. An in-cluster probe may succeed while external users cannot connect; a probe in one region may miss failures isolated to another.

Vantage points:

- External internet or customer networks.
- Every critical region/edge.
- Workload cluster or subnet.
- Actual service accounts/identities.
- Partner network paths if applicable.
- Support or service desk environments where appropriate.

### Multi-Location Probing

For multi-region services, probe from multiple independent locations to distinguish:

- Global outages.
- Regional DNS or routing errors.
- Single-region failures.
- Tenant-specific identity or policy errors.
- Isolated network path failures.

Never conclude a service is globally down because one probe location failed. Cross-check multiple vantage points and real-user telemetry.

### Probe Independence

Probes must be independent enough to catch outages. If synthetic runners live in the same cluster, share the same DNS resolver, and use the same identity dependency as the service, a shared failure can blind the probe. Consider external vantage points for critical journeys.

## 7. Establishing SLIs and Baselines Before Go-Live

SLIs measure meaningful service attributes. During go-live, baselines separate normal behavior from regressions.

Common SLIs:

- Availability or success ratio.
- End-to-end completion rate.
- p50/p95/p99 latency.
- Error rates by endpoint and business outcome.
- Queue oldest message age and consumer lag.
- Payment/order success by domain state.
- Data freshness and reconciliation mismatches.
- Dependency availability/latency.
- Authentication/authorization failures.

### Selecting the Right Denominator

Success rates require explicit denominators. For example, HTTP 2xx does not always equal a successful transaction; validation rejections may be correct behavior. Define clearly:

- Which requests count in the SLI?
- Are client/input errors excluded?
- When are pending/asynchronous operations evaluated?
- How are timeouts and cancellations counted?
- Is synthetic traffic separated from real-user traffic?

### Baselines

Baselines can come from current production, pilots, load tests, or comparable systems. Record:

- Measurement window and timestamp.
- Traffic mix and cohort.
- Application and dependency versions.
- Region/environment.
- Metrics and calculation formulas.
- Variance ranges.
- Data limitations.

Never compare p99 of a small test load against production peak p99 without noting differences.

## 8. Building Go-Live Dashboards

Dashboards must help on-call answer quickly: is the service working properly, where is the issue, who is affected, and what is the next action?

### Dashboard Layers

**Executive/service overview**

- Availability and business success.
- Current traffic and rollout percentage.
- Error/latency trends.
- Incidents, tickets, and customer impact.
- Release wave and gate status.

**Application/runtime**

- Request rate, error rate, latency.
- CPU/memory, thread/connection pools.
- Restarts, crash loops, and replica health.
- GC/runtime metrics where relevant.
- Feature flag and config revisions.

**Dependency**

- Database latency, connections, locks, and errors.
- Broker lag, oldest age, and DLQs.
- Vendor API latency, quotas, and errors.
- DNS/TLS/connectivity.
- Cache hit ratios and backend fallbacks.

**Business journey**

- Login success.
- Order/payment completion.
- Upload/processing completion.
- Pending/failed workflows.
- Reconciliation mismatches.

**Operations**

- Alert/page volume.
- Acknowledgement and time-to-first-action.
- Open incidents/tickets and backlogs.
- Escalations and vendor cases.
- Hypercare owner/shift.

### Dashboard Design

- Use consistent time ranges and explicit timezones.
- Provide filters for region, tenant/cohort, release, and version.
- Link overview panels to traces/logs/runbooks.
- Annotate deployments and feature flag changes.
- Display thresholds and SLO targets.
- Avoid mixing synthetic and real-user data indiscriminately.
- Never display secrets, sensitive payloads, or unnecessary PII.

### Dashboards Are Not Standalone Evidence

Dashboard snapshots need accompanying queries, metric definitions, test runs, or incident records so reviewers can verify them. A chart lacking units, denominators, or clear timeframes easily misleads.

## 9. Designing Actionable Alerts

Good alerts signal meaningful problems, indicating severity, owner, and first response step.

Each alert should specify:

- Name and impact description.
- Metric/query and threshold.
- Evaluation window and severity.
- Service, environment, region, and cohort.
- Owner/route and escalation policy.
- Runbook link.
- First action and escalation criteria.
- Clear/resolution conditions.
- Deduplication/grouping keys.

### Symptom vs. Cause Alerts

Prioritize user-impacting symptom alerts, such as falling business success or latency breaching SLO. Cause alerts like high CPU or near-limit DB connections assist diagnosis. Alerting solely on causes without impact ties creates noise; alerting solely on symptoms can slow investigation.

### Static Thresholds vs. Dynamic Baselines

Static thresholds suit hard technical limits like full disks or quotas. Dynamic baselines help when traffic varies by hour/day. Verify dynamic alerts so normal seasonality is not paged as an incident.

### Do Not Page for Every Anomaly

- Page when immediate human action is required.
- Ticket when investigation is needed without waking on-call.
- Annotate dashboards when observation suffices.
- Fire SLO/error-budget alerts when reliability budgets are threatened.

Tune alerts during hypercare based on false positives, missed detections, and actual actions taken.

## 10. Setting Thresholds and Observation Windows

Thresholds must reflect SLOs, baselines, criticality, and time needed to intervene. A brief spike may not warrant paging; a minor sustained error can accumulate major impact.

### Factors Determining Thresholds

- SLIs/SLOs and error budgets.
- Baselines and natural variance.
- Business impact.
- Detection and remediation time.
- Queue/backlog tolerances.
- Dependency quotas and contracts.
- Self-healing capability.
- Blast radius expansion rate.

### Multi-Window Alerts

Combine short windows to detect fast burns and long windows to detect sustained degradation. Document queries, rates, denominators, and missing-data handling.

### Missing Telemetry

No data does not mean a healthy system. If probes or telemetry pipelines stop reporting, configure separate alerts for monitoring gaps. Dashboards must display "no data" instead of defaulting to 0 or green.

### Cohort-Level Thresholds

A new release might impact only a small cohort. System-wide aggregates can mask errors. Track SLIs by release, tenant/cohort, region, and version to compare against control groups where appropriate.

## 11. Canary and Progressive Monitoring

Canary allows observing a release on a small slice before expanding. Monitoring must compare the new cohort against baseline/control with clear wave criteria.

### Before Opening Canary

- Baseline synthetic checks pass.
- Dashboards and alerts operate properly.
- Traffic routing and cohorts are verified.
- Owners/approvers and on-call are present.
- Stop conditions and kill switches are tested.
- Test data/side effects are controlled.

### During Canary

- Monitor traffic and success per cohort.
- Compare latency/errors against control.
- Watch dependencies and queues.
- Verify business states and data integrity.
- Track tickets/pages and customer feedback.
- Log timestamps and rollout percentages.

### Deciding to Advance Waves

Advance only when:

- SLIs pass across the observation window.
- Synthetic journeys pass.
- No security/data blockers exist.
- Dependencies and capacity retain headroom.
- Support backlogs and alert volumes stay within limits.
- No unowned incidents exist.

Never advance waves automatically just because canary time expired. If traffic is not yet representative, extend the window or run supplemental tests.

### Cohort Comparison

Where possible, keep a control cohort on the old version. Compare identical timestamps, regions, and request mixes. Avoid drawing conclusions from two groups differing in size or transaction types without adjusting.

## 12. Monitoring Across Go-Live Phases

Monitoring intensity may shift across phases, while criteria and owners stay consistent.

| Phase | Key Checks | Monitoring Intensity |
|---|---|---|
| Pre-launch | Config, dependencies, synthetic baselines, alert delivery, access | Full verification before opening traffic |
| Internal pilot | Critical journeys, logs/traces, feature flags, support workflows | Continuous monitoring during pilot |
| Canary | Cohort SLIs, business success, dependencies, and tickets | Short updates per rollout gate |
| Progressive rollout | Per-wave metrics, capacity, alert noise, data integrity | Heightened at each wave |
| Full launch | SLOs, real-user signals, incidents/tickets, and dependencies | Hypercare per criticality |
| Stabilization | Trends, backlogs, error budgets, recovery readiness | Monitor until exit criteria met |
| Normal operations | Standing SLI/SLO and alert policies | Per handed-over operating model |

### Pre-Launch Verification

- Synthetic runners connect to target endpoints.
- Test accounts and data markers are accurate.
- Dashboards show fresh data.
- Test alerts route to exact primary/secondary.
- Runbook links are accessible.
- Probe failures can be distinguished from service failures.
- Probes cause no out-of-scope side effects.

## 13. Monitoring Dependencies and Third-Party Integrations

A dependency may look green on a status page while failing for your specific account, region, or endpoint. Measure from the actual integration perspective.

Monitor:

- Connection success and handshake latency.
- Request latency/errors by provider/operation.
- Quotas, rate limits, and retry-after headers.
- Timeouts, retry counts, and circuit breaker states.
- Webhook delivery/verification.
- Queue backlogs or callback age.
- Provider status and maintenance notices.
- Account-specific errors or credential expiries.

### Avoiding Probe-Induced Quota Exhaustion

Continuous provider probes can burn quotas or trigger anomaly blocks. Use lightweight endpoints, sandboxes, or provider-permitted status APIs. Document frequency and limits. Never trigger real payments or side effects to check availability.

### Dependency Health vs. Service Health

A provider may degrade while the service continues via queues or fallbacks. Dashboards must display both dependency state and business outcomes; never treat a dependency warning as an automatic service outage if degraded mode operates cleanly.

## 14. Security and Access Controls in Monitoring

Probes and monitoring agents are privileged workloads with data access. Protect them like production components.

- Use dedicated service identities per probe.
- Grant least-privilege permissions only.
- Store secrets in a secrets manager.
- Rotate credentials per policy.
- Restrict access to dashboards and logs.
- Redact tokens, passwords, PII, and sensitive payloads.
- Verify synthetic accounts lack excessive rights.
- Audit probes performing writes or privileged actions.
- Shield internal health endpoints from public exposure if unneeded.
- Verify TLS/certificates and probe origins.

### Never Turn Monitoring into a Bypass Path

A health endpoint should never leak internal data or skip authentication just because probes call it. If an internal endpoint is required, restrict network/identity access and return minimal status.

## 15. Observing the Monitoring System Itself

Monitoring pipelines can fail too. If metrics drop, alert evaluators stall, or paging integrations break, teams may mistakenly believe the service is healthy.

Verify:

- Probe runner heartbeats.
- Metric ingestion delays/drops.
- Log/trace pipeline availability.
- Alert evaluators and rule deployments.
- Notification/paging delivery.
- Dashboard refreshes and data freshness.
- Clock synchronization and timestamps.
- Telemetry storage/retention.
- On-call access permissions.
- Fallbacks when monitoring providers fail.

### Synthetic Monitoring of Monitoring

Create an exercise-labeled test alert or heartbeat verifying the end-to-end path from probe to alert manager and paging. Avoid sending unscheduled false pages to on-call; use test routes or announced drill windows.

### Monitoring Gaps Are Risks

If live telemetry cannot be confirmed, readiness lacks sufficient evidence. Log monitoring gaps, owners, start times, and alternative observation methods.

## 16. Runbooks for Responding to Go-Live Signals

Runbooks must guide on-call from alert to controlled action.

Every runbook should cover:

- Alert/symptom and impact scope.
- Dashboards/queries and verification steps.
- Initial triage steps.
- Dependencies to check.
- Conditions to pause rollout/disable features.
- Approved load-shedding actions or workarounds.
- Conditions to engage specialists/vendors.
- Stop conditions and rollback boundaries.
- How to verify recovery.
- Customer communications and escalation.
- Runbook owner and maintainers.

### Example: Synthetic Create-Order Failure

1. Check probe runner and test account.
2. Verify endpoint, DNS, and TLS.
3. Trace request using correlation ID.
4. Check API errors, DB state, and payment sandbox.
5. Verify event/consumer processing and business state.
6. Compare new cohort against control.
7. Pause rollout if failure risks user impact.
8. Page service/dependency owners per runbook.
9. Resume only when probes and real-user SLIs recover.

### Never Auto-Rollback on a Single Probe Alone

Probes can fail due to runners, networking, or test data. Verify independently before major actions, unless policy defines automatic stops for explicit criteria. For severe signals, pausing rollout is usually safer than continuing to ramp traffic while investigating.

## 17. Coordinating Alerts, Paging, and On-Call

A signal only adds value when it reaches the right person who can act.

Confirm:

- Service owner and primary/secondary on-call.
- Specialists for databases, platform, security, and dependencies.
- Incident commander or launch lead.
- Support desk/customer communications.
- Vendor escalation contacts.
- Paging policies, schedules, and fallback routes.
- Acknowledgement timeouts and escalations.
- Access to dashboards, logs, traces, and runbooks.

### Tiering Alerts by Severity

- Page immediately for severe impact or off-hours action required.
- Ticket anomalies suited for business-hours investigation.
- Annotate dashboards for changes or events to watch.
- Fire SLO alerts for error budget burn risks.

Tune signal-to-noise during hypercare. Never downgrade severity solely to cut pages if impact stays severe.

### Shift Handoffs

Record rollout state, cohorts, abnormal metrics, open incidents, ticket backlogs, vendor cases, next actions, and owners. Incoming staff must acknowledge takeover.

## 18. Safety and Guardrails for Proactive Checks

Probes generate load, write data, and trigger workflows. Enforce guardrails just like any production client.

### Guardrails

- Rate and concurrency limits.
- Timeouts and retry budgets.
- Dedicated synthetic tenants/accounts.
- Namespaces and markers for test data.
- Zero side effects sent to real users.
- Automatic cleanup or TTLs.
- Probe kill switch.
- Minimal credential scopes.
- Separation of test traffic from business metrics where needed.
- Alerts when probe runners or telemetry disconnect.

### When a Probe Causes Issues

If a probe creates abnormal load, exhausts quotas, or corrupts data:

1. Halt the probe via kill switch.
2. Identify generated requests and side effects.
3. Restore data/test fixtures per runbook.
4. Check whether live user traffic was affected.
5. Log an incident/defect and notify the owner.
6. Fix rates, logic, or permissions before re-enabling.

### Testing Probes Before Production

Run probes in staging or sandboxes to verify:

- Expected pass and fail results.
- Frequency and load footprint.
- Authentication/authorization.
- Timeouts/retries.
- Data cleanup.
- Alert routing and deduplication.
- Behavior when runners or dependencies fail.

## 19. Evaluating False Positives, False Negatives, and Alert Noise

Inaccurate probes erode on-call trust or miss real incidents.

- **False positive:** Probe alerts while service is healthy, e.g., runner lost network.
- **False negative:** Probe passes while user journeys fail, e.g., probe hits only a shallow endpoint.
- **Flapping:** Probe alternates pass/fail near a threshold.
- **Alert storm:** Repeated alerts from a single root cause.
- **Coverage gap:** Missing probe for a key tenant, region, or business path.

### Reducing False Positives

- Use multiple probe locations or independent verification.
- Separate runner health from service health.
- Set timeouts using baselines.
- Use appropriate consecutive-failure or multi-window logic.
- Deduplicate by service/dependency/incident.
- Check data freshness and clocks.

### Reducing False Negatives

- Add business assertions, not just health endpoints.
- Measure by cohort and tenant.
- Verify terminal states of async workflows.
- Cross-check synthetics against real-user telemetry.
- Test failure modes in rehearsals.
- Confirm probes traverse the same dependencies/paths as users.

### Tracking Probe Quality

Useful metrics:

- Probe success/failure rates.
- Probe execution latency.
- Runner availability.
- Time to detect in exercises.
- False positive rate.
- Missed detections in game days.
- Alert-to-acknowledge time.
- Probe coverage by journey/region/cohort.

## 20. Ending the Enhanced Monitoring Phase

Hypercare or enhanced monitoring needs a scheduled re-evaluation and exit criteria. Never exit simply because enhanced shift calendars ended.

### Exit Criteria

- Critical synthetic journeys pass stably over the defined window.
- Real-user SLIs/SLOs pass or have accepted residual risks.
- Zero unresolved blocking incidents or data integrity issues.
- Alert noise and false positives within limits.
- Probe runners and telemetry pipelines operational.
- Dependencies and quotas stable.
- Ticket/incident backlogs have owners and sit within thresholds.
- Runbooks, dashboards, and paging handed over.
- Steady-state service owner/on-call accept ownership.
- Remaining actions carry owners, deadlines, and review triggers.

### When to Extend Hypercare

- Insufficient peak/batch/settlement cycles observed.
- Unexplained intermittent errors remain.
- A region/cohort lacks representative data.
- Alerts or monitoring pipelines remain unstable.
- Dependencies/vendors still hold open incidents.
- Ticket or reconciliation backlogs are growing.

### Phased De-Escalation

Shift from continuous watching to periodic checks once metrics stabilize. Record who approves stepping down intensity and how enhanced monitoring re-activates on triggers.

## 21. Workflow for Arranging Proactive Checks Before Go-Live

### Phase A: Select Journeys and Questions

1. Identify release scope, cohorts, and regions.
2. Select critical business journeys.
3. Define expected terminal states and side effects.
4. Select appropriate health, dependency, synthetic, and business probes.
5. Define vantage points and identities.

### Phase B: Design and Test Probes

1. Provision synthetic accounts/data and namespaces.
2. Define requests, assertions, timeouts, and frequencies.
3. Build idempotency and cleanup.
4. Verify permissions, secrets, and auditing.
5. Run staging/sandbox and fault tests.
6. Verify probe runners, telemetry, and alert paths.

### Phase C: Prepare Dashboards and Alerts

1. Define SLIs/SLOs and baselines.
2. Build dashboards by service, cohort, and dependency.
3. Define thresholds, windows, and severities.
4. Link runbooks and owners.
5. Test paging, deduplication, and escalations.
6. Document monitoring gaps and limitations.

### Phase D: Operate During Rollout

1. Run pre-launch probes and capture baselines.
2. Enable canary within approved scope.
3. Watch synthetic, real-user, and business signals.
4. Compare cohorts/control and dependencies.
5. Pause, resume, or roll back per gates.
6. Record decisions and timestamps per wave.

### Phase E: Hypercare and Handoff

1. Maintain enhanced monitoring across required business cycles.
2. Triage alerts/tickets and tune noise.
3. Verify exit criteria.
4. Hand over dashboards, probe owners, runbooks, and alert routes.
5. Step down intensity upon approval.
6. Watch triggers to re-activate enhanced monitoring.

## 22. Example: Go-Live for Checkout Service

A new checkout service opens gradually across tenants. The journey covers login, order creation, payment authorization, event emission, and fulfillment updates.

**Probe design:** The team creates a synthetic tenant and payment sandbox. Probes log in, create a marked order, await sandbox payment status, and verify order state plus event consumers. Each run carries a correlation ID/idempotency key with TTL cleanup.

**Monitoring:** Dashboards separate the canary cohort from control, showing checkout completion, pending/failed payments, p95/p99 latency, provider errors, queue oldest age, and support ticket rates. External probes run from two locations checking DNS/TLS and public endpoints.

**Alerts:** Sustained drops in business success page checkout on-call; rising provider latency fires dependency warnings; missing probe runner heartbeats fire separate monitoring alerts. Every alert carries a runbook and owner.

**Canary:** The team starts with a small representative cohort. Waves advance only when synthetic journeys pass, business SLIs stabilize, payment quotas hold headroom, queues drain normally, and support backlogs stay within limits.

**Failure scenario:** During rehearsal, the provider accepts payment but the response drops. Probes confirm the operation enters pending/unknown, retries avoid duplicate charges, and reconciliation queries by operation ID. When the broker pauses, the service avoids reporting false fulfillment completion.

**Hypercare:** The launch lead monitors through peak windows and settlement cycles. Once alert noise is tuned, tickets have owners, dashboards/runbooks are handed over, and SLIs stabilize, the service owner approves ending enhanced monitoring.

This example shows synthetic journeys must verify terminal states and side effects. An API 200 response alone does not prove checkout completed.

## 23. Sample Proactive Check Plan

This YAML template outlines journeys, probes, identities, frequencies, assertions, and guardrails. Bracketed values must be populated per service.

~~~yaml
proactive_check_plan:
  service: "checkout-service"
  release_id: "[release ID]"
  owner: "[probe owner]"
  scope:
    environment: "production"
    regions:
      - "[region-a]"
      - "[region-b]"
    cohort: "[synthetic tenant/cohort]"
  journeys:
    - name: "checkout-completion"
      type: "synthetic-transaction"
      entrypoint: "[approved endpoint]"
      identity_reference: "[synthetic identity]"
      data_namespace: "[test data marker]"
      frequency_seconds: "[approved interval]"
      timeout_seconds: "[approved timeout]"
      assertions:
        - "order state reaches expected terminal state"
        - "payment state matches sandbox result"
        - "event is processed without duplicate side effect"
      cleanup:
        method: "[cleanup job or TTL]"
        owner: "[data/probe owner]"
  guardrails:
    max_concurrency: "[approved limit]"
    retry_budget: "[approved retry policy]"
    kill_switch: "[control reference]"
    external_side_effects: "disabled"
  telemetry:
    correlation_id: "required"
    dashboard: "[dashboard reference]"
    alert_policy: "[alert policy reference]"
  validation:
    staging_test: "pending"
    permission_review: "pending"
    cleanup_test: "pending"
    alert_route_test: "pending"
~~~

## 24. Sample Enhanced Monitoring and Go-Live Gate

~~~yaml
go_live_monitoring:
  release_id: "[release ID]"
  launch_lead: "[role/reference]"
  observation:
    start: "[timestamp]"
    planned_end: "[timestamp]"
    timezone: "[timezone]"
    stability_window: "[approved duration]"
  signals:
    business_success:
      source: "[SLI query]"
      threshold: "[approved threshold]"
      window: "[evaluation window]"
    latency_p95:
      source: "[metric query]"
      threshold: "[approved threshold]"
    error_rate:
      source: "[metric query]"
      threshold: "[approved threshold]"
    dependency_health:
      source: "[dependency dashboard]"
      threshold: "[approved condition]"
    support_demand:
      source: "[ticket/page dashboard]"
      threshold: "[approved threshold]"
  alerting:
    primary_oncall: "[schedule reference]"
    secondary_oncall: "[schedule reference]"
    runbook: "[runbook reference]"
    escalation_policy: "[policy reference]"
  rollout:
    current_wave: "[wave]"
    traffic_share: "[approved percentage]"
    next_wave_gate: "[gate reference]"
    stop_conditions: "[approved stop conditions]"
  hypercare:
    exit_criteria: "[criteria reference]"
    handoff_owner: "[operations owner]"
  decision:
    status: "pending"
    approver: "[decision authority]"
~~~

Both templates are illustrative structures only. Never place tokens, passwords, private keys, or production data into YAML. Thresholds and schedules must rely on SLIs/SLOs, baselines, and service owner approvals.

## 25. Evidence Required in Operational Readiness Review

ORR must verify that proactive checks and monitoring detect major issues, give sufficient context to act, and introduce no new risks.

| Topic | Evidence to Review | Review Question |
|---|---|---|
| Journey coverage | Journey maps, criticality, and probe mapping | Are critical journeys covered? |
| Health semantics | Liveness/readiness/startup definitions | Do probes distinguish process, instance, and service? |
| Synthetic transactions | Scripts, identities, data markers, assertions, and cleanup | Are terminal states and side effects checked? |
| Probe locations | Vantage points, regions, and network paths | Are regional or user-perspective failures caught? |
| SLI/SLO baselines | Metric definitions, denominators, baselines, and thresholds | Are thresholds grounded and measuring business outcomes? |
| Dashboards | Service, dependency, business, and support dashboards | Can on-call isolate impact and root cause? |
| Alerts | Rules, severities, routes, runbooks, and delivery tests | Are alerts actionable and reaching the right owners? |
| Canary | Cohorts, control, gates, and wave evidence | Are signals sufficient to advance or stop rollout? |
| Dependencies | Provider latency, quotas, health, and fallbacks | Are dependencies observed from live integrations? |
| Security | Probe identities, least privilege, secrets, and audits | Are probes safe without bypassing policies? |
| Monitoring health | Runner heartbeats, ingestion, evaluators, and paging | Are failures in monitoring itself detected? |
| Safety | Rate limits, timeouts, retries, kill switches, and cleanup | Could probes cause unwanted load or side effects? |
| Operations | Rosters, escalation, runbooks, and handoffs | Can on-call act when alerts fire? |
| Hypercare | Observation windows, exit criteria, and owners | Are criteria clear for stepping down enhanced monitoring? |
| Evidence | Test runs, dashboard queries, timestamps, and decision records | Can evidence be traced per release/wave? |

### Minimum Readiness Criteria

Before opening the service or ramping traffic, prove:

- Critical journeys and terminal states to verify are defined.
- Health/readiness checks have sound semantics without inducing restart storms.
- Synthetic probes use isolated identities/data with idempotency and cleanup.
- Probe locations match required regions and network paths.
- SLIs/SLOs, denominators, baselines, and thresholds are documented.
- Dashboards cover system, dependency, business, and support signals.
- Alerts carry severity, owner, runbook, paging, and escalation.
- Canary defines cohorts, control, stability window, and stop conditions.
- Monitoring pipelines and probe runners emit dedicated health signals.
- Probes enforce rate limits, timeouts, retry budgets, and kill switches.
- Security review confirms least privilege and zero secret/PII leakage.
- Hypercare defines rosters, exit criteria, and handoffs.
- Evidence ties to release ID, wave, and timestamp.

If synthetic probes only ping endpoints without checking business outcomes, or alerts lack owners and actions, evidence is insufficient to consider proactive monitoring ready.

## 26. Common Mistakes

**Relying solely on health endpoints.** Endpoints can report healthy while business journeys fail. Add synthetic/business probes asserting terminal states.

**Using liveness to check all dependencies.** Slow dependencies can trigger mass pod restarts. Separate liveness and readiness semantically.

**Probes generating real transactions.** Can send emails, charge payments, or pollute customer data. Use sandboxes, synthetic tenants, and cleanup.

**Skipping side-effect checks.** APIs return 200 while events or workflows stall. Verify terminal states and correlation IDs.

**Probing from one location only.** Misses DNS, regional, or network-specific failures. Use multiple vantage points for key flows.

**Conflating runner failure with service failure.** Causes false positives and alert noise. Track runner heartbeats and verify independently.

**Infrastructure-only dashboards.** Green CPU does not prove transactions succeed. Add business SLIs and dependency signals.

**Alerts missing runbooks or owners.** On-call wastes time figuring out how to respond. Attach routes, owners, and initial actions.

**Ignoring cohort breakdowns.** Aggregate metrics can mask failures in the new release. Slice by version, tenant, region, and wave.

**Advancing waves on timers.** Elapsed canary time does not prove gates passed. Require metrics and support signals.

**Failing to monitor the monitoring pipeline.** Probes or paging can silently break. Add heartbeats and monitoring-gap alerts.

**Ending hypercare prematurely.** Batches, peaks, or settlements have not run yet. Size stability windows around business cycles.

## 27. Review Closure Checklist

Before ORR certifies proactive checks and enhanced monitoring ready, verify:

- Critical journeys, cohorts, and regions are defined.
- Probes fit liveness, readiness, dependency, or business questions.
- Synthetic transactions verify terminal states and side effects.
- Synthetic identities/data have namespaces, idempotency, and cleanup.
- Probe locations represent critical network paths and regions.
- SLIs/SLOs, baselines, denominators, and thresholds are clear.
- Dashboards include system, dependency, business, and support views.
- Alerts carry severities, owners, routes, runbooks, and escalations.
- Canary gates include control, stability windows, and stop conditions.
- Probe runners, telemetry ingestion, and paging have dedicated monitoring.
- Probes enforce rate limits, timeouts, retry budgets, and kill switches.
- Secrets, PII, and monitoring permissions are protected.
- Hypercare defines rosters, durations, exit criteria, and handoffs.
- False positives, false negatives, and monitoring gaps are reviewed.
- Evidence links to release ID, wave, and timestamps.
- Residual risks and actions carry owners/deadlines.

Arranging proactive checks and enhanced monitoring helps teams detect issues before impact spreads and provides objective grounds to steer each go-live step. When probes validate actual journeys, dashboards link technical signals to business outcomes, alerts reach the right owners, and rollouts have clear gates, teams can advance or halt based on evidence. A service should exit hypercare only after key signals stabilize and steady-state operations have accepted full ownership.
