# Designing Alerts Around User Impact and Service Objectives

A system can emit thousands of alerts every day and still miss a critical incident. High CPU might simply be a normal batch run; conversely, a rising checkout failure rate can directly impact revenue even when CPU and memory stay low. Useful alerts must tell operations teams how a service is affecting users, how urgent the situation is, and what actions are needed to reduce impact.

User-impact-driven alert design starts with business workflows and service objectives (SLIs/SLOs), and only then defines signals, thresholds, evaluation windows, priority levels, and recipients. Every alert must have clear operational meaning: a person or team can take action, that action reduces impact, and the outcome can be verified.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, alerting is part of production operational capability. Services must have ownership, SLIs/SLOs, error budgets, dashboards, on-call rotations, runbooks, and incident response procedures. An Operational Readiness Review (ORR) must verify that critical alerts reflect user experience, route to the right owners, and have been tested under conditions close to real operations.

## 1. Start from user impact

The purpose of alerting is to shorten the time to detect and resolve meaningful incidents. Alerting is not a list of every metric crossing a technical threshold. A metric is worth waking up on-call only when it indicates users or service objectives are impacted, or are at high risk of imminent impact requiring immediate action.

### 1.1. Distinguish symptoms from causes

A symptom describes what users or business systems are experiencing. A cause explains why the symptom is occurring.

| Signal type | Examples | How to use |
|---|---|---|
| User-facing symptom | Checkout success rate drops, API latency breaches SLO, login fails | Typically suitable for paging when impact is large enough and immediate response is needed |
| Business outcome | Completed orders drop abnormally, payment authorization errors spike | Detects business failures that infrastructure metrics can miss |
| Dependency symptom | Database query timeouts, payment provider latency spikes | Must evaluate whether the dependency is affecting user workflows |
| Resource/cause signal | High CPU, rising memory, disk nearly full, thread pool saturation | Typically used for diagnosis or early warning; page when clear impact risk exists |
| Predictive/capacity signal | Disk projected full in 2 hours, certificate expiring soon | Create a ticket or page depending on lead time remaining and ability to intervene |

95% CPU does not automatically mean the service is broken. If latency, error rate, and throughput still meet targets, a page alert may create noise. However, sustained high CPU paired with growing queue age and low headroom can warn of an impending incident requiring action. Cause signals remain useful, but they should be tied to impact severity and concrete actions.

### 1.2. Identify journeys and critical user actions

A service often exposes many endpoints, yet users care about completing a journey:

- Logging in and authenticating.
- Searching or viewing information.
- Adding items to a cart.
- Creating an order and confirming payment.
- Tracking transaction status.
- Receiving notifications or downloading results.

An endpoint can return HTTP 200 while the business operation still fails. For example, an order-creation API succeeds, yet payment authorization never completes; or a status-read API returns stale data so users cannot tell whether their transaction processed. SLIs must be defined around business outcomes, not HTTP status codes alone.

For each journey, document:

- Where users start and what outcome they expect.
- Which steps are mandatory and which can degrade or run slower.
- What condition counts as success.
- Which failures affect one user, one tenant, one region, or the entire service.
- Acceptable impact severity and duration.
- Who owns the journey and who holds authority to coordinate mitigation.

### 1.3. Define measurable user impact

Common ways to measure impact:

- Failed request or transaction ratio.
- Number of affected users or tenants over a time interval.
- Ratio of completed transactions to initiated transactions.
- Latency at p95/p99 percentiles relative to experience targets.
- Number of rejected or timed-out requests.
- Duration during which users cannot complete a critical action.
- Number of backlogged tasks and age of the oldest task.

Not every service can identify affected users directly. In such cases, use request class, tenant, region, endpoint, or business event as a proxy, and document measurement limitations clearly.

## 2. Build SLIs and SLOs as the foundation for alerting

An SLI (Service Level Indicator) measures an aspect of service quality. An SLO (Service Level Objective) is the target set for an SLI over a time window. Alerts should be based on whether a service is missing or about to miss its objectives, rather than picking arbitrary thresholds after glancing at a dashboard.

### 2.1. Choose meaningful SLIs

Common SLI categories:

| SLI category | How it is measured | Example |
|---|---|---|
| Availability | Ratio of valid events processed successfully | Checkout request success ratio |
| Latency | Ratio of requests completing under a duration threshold | 99% of order queries under 500 ms |
| Correctness | Ratio of results matching business rules | Ratio of orders without total-amount discrepancies |
| Freshness | Data lag relative to when the source changed | 99% of events processed within 2 minutes |
| Durability | Ratio of acknowledged data that remains intact and retrievable | Ratio of transaction records without loss |
| Throughput/capacity | Ability to process load within target bounds | Transactions completed per minute at target latency |

A good SLI clearly defines its numerator, denominator, filters, window, and data source. For example, an API availability SLI might exclude malformed client requests, while keeping 5xx errors caused by dependencies if users still suffer the impact.

### 2.2. Choose SLOs and evaluation windows

Examples:

- Availability: 99.9% of valid transactions succeed over 30 days.
- Latency: 95% of critical requests complete within 400 ms over 7 days.
- Freshness: 99% of messages processed within 2 minutes over 30 days.

These targets illustrate phrasing only. The Service Owner must align objectives with the Product Owner, internal customers, and dependent teams. SLOs must reflect realistic expectations, not merely levels the current system easily achieves.

Choose windows long enough to measure reliability over time alongside shorter windows to detect ongoing incidents quickly. A 30-day window suits monthly error budget management; 5-minute or 1-hour windows help detect active incidents.

### 2.3. Error budgets

An error budget is the permissible share of errors within an SLO window. If the availability SLO is 99.9%, the corresponding error budget is 0.1% of valid events in that window.

Error budgets connect operations to release decisions:

- When plenty of budget remains, teams can proceed with changes under agreed risk policies.
- When budget burns rapidly, teams must prioritize reliability, slow release velocity, or increase controls.
- When budget is exhausted, organizations may freeze non-emergency changes until reliability recovers.

Error budgets are not a metric for blaming on-call engineers. They are a mechanism for aligning stakeholders on trade-offs between change velocity and stability.

### 2.4. Do not confuse SLOs with SLAs

An SLO is an internal operational goal or agreed quality target. An SLA is a service commitment that may carry commercial penalties or contractual terms. Internal SLOs typically need a safety margin tighter than SLAs so teams have time to detect and remediate issues before breaching external commitments.

## 3. Design alerts around error budgets and burn rates

Static thresholds like "error rate greater than 5%" can miss incidents in services with very high SLOs or over-page services with different error baselines. Burn rate ties the speed of error budget consumption directly to the SLO.

### 3.1. What is burn rate?

Burn rate shows how many times faster than the SLO's allowed rate the error budget is being consumed.

~~~text
Burn rate = observed error rate / allowed error rate
~~~

With a 99.9% availability SLO, the allowed error rate is 0.1%. If the observed error rate is 1%, the burn rate is 10x. If sustained, the budget will run out far sooner than planned.

A way to estimate the budget share consumed within a window:

~~~text
Budget consumed = burn rate x (alert window / SLO period)
~~~

For example, a 6x burn rate over 6 hours on a 30-day SLO period consumes roughly 5% of the monthly error budget. This formula assumes uniform error budget allocation over time and consistent SLI computation; real-world usage must handle fluctuating traffic and valid-event definitions.

### 3.2. Why multiple time windows are needed

A short window detects incidents rapidly but is noisy during brief bursts. A long window is stabler but can delay detection. Multi-window alerts combine:

- A short window to confirm impact is currently happening.
- A long window to confirm the trend is sustained and meaningful.

For instance, page only when burn rate exceeds thresholds in both the 5-minute and 1-hour windows. Requiring both reduces pages from tiny spikes while still catching sustained incidents. Specific thresholds must match the SLO period, acceptable budget consumption before reaction, and team response speed.

### 3.3. Example burn-rate thresholds

A reference model for a 30-day SLO:

| Alert level | Example burn rate | Short/long windows | Action |
|---|---:|---|---|
| Fast burn | 14.4x | 5 minutes and 1 hour | Page immediately; incident could consume ~2% of budget in 1 hour |
| High burn | 6x | 30 minutes and 6 hours | Page or high-priority alert; ~5% of budget could be lost in 6 hours |
| Moderate burn | 3x | 2 hours and 1 day | Page per policy or priority ticket; investigate before significant budget erosion |
| Slow burn | 1.5x | 6 hours and 3 days | Ticket/engineering action; prolonged trend could consume notable budget |

These levels are common illustrative examples of multi-window selection, not universal defaults. Adjust for traffic, SLO, detection latency, on-call capacity, and how much budget the organization allocates to incidents.

### 3.4. Latency alerting

A latency SLO can be expressed as the ratio of requests faster than a threshold:

~~~text
Latency SLI = requests below threshold / eligible requests
~~~

If 95% of requests must finish under 400 ms, requests exceeding the threshold are bad events under the SLI definition. Avoid alerting solely on p99 increases without looking at the share of requests affected, because p99 fluctuates wildly at small sample sizes. Conversely, a healthy p50 alongside a terrible p99 may indicate a specific user segment or workflow is degraded.

### 3.5. Minimum-sample alerting

In low-traffic services, one or two failed requests can send error rates soaring without representing a broad outage. Combine ratios with minimum sample counts, or use synthetic checks for critical paths. Do not set minimum sample counts so high that real incidents in low-traffic services never get detected.

## 4. Choosing between page, ticket, or log-only

Not every alert should wake up on-call. Classify based on urgency, impact, and required action.

### 4.1. Page

Page when:

- Users are experiencing significant impact or face imminent risk.
- Error budget is burning rapidly.
- The incident will spread without immediate intervention.
- On-call can execute a mitigating action.
- Waiting until the next business hours will worsen the situation.

A good page answers: what is broken, who is affected, when it started, how severe it is, and what the first step should be.

### 4.2. Ticket or business-hours alert

Use a ticket when:

- A degrading trend exists without significantly impacting SLOs yet.
- Capacity or certificates need handling before a deadline.
- Code investigation or fixes are needed without overnight response.
- A dependency shows risk while fallbacks and headroom remain sufficient.

Tickets need an owner, deadline, priority, and closing criteria. Without an owner or due date, tickets easily turn into unresolved backlog clutter.

### 4.3. Informational events

Record or show on a dashboard only when an event demands no immediate action—such as successful deployments, normal autoscaling, or completed scheduled jobs. Informational events remain valuable for timeline correlation, but should not share the paging channel.

### 4.4. Reference priority matrix

| Level | Impact | Response |
|---|---|---|
| SEV 1 / Critical | Entire service or critical flow unusable; severe data or safety risk | Page immediately, open incident, engage incident commander |
| SEV 2 / High | Substantial share of users/tenants/regions affected; fast SLO burn | Page on-call, investigate, and post updates on incident cadence |
| SEV 3 / Medium | Limited degradation, workaround available, or headroom sufficient | Priority ticket or page per team shift schedule |
| SEV 4 / Low | Early warning, future risk, or event with no current impact | Standard ticket or dashboard |

Severity levels must align with the organization's incident process. Do not assign SEV solely from metric or component names; the same database error might be SEV 1 for a transaction service and SEV 3 for background reporting.

## 5. Designing an actionable alert rule

An alert rule needs clear conditions, evaluation intervals, routing labels, and enough payload content for the recipient to start acting.

### 5.1. Alert components

| Component | Details to define |
|---|---|
| Signal | SLI, metric, log-derived metric, synthetic result, or event |
| Scope | Service, environment, region, tenant class, endpoint, or journey |
| Condition | Threshold, burn rate, minimum sample count, and boolean combinations |
| Duration | How long the condition must hold before firing |
| Severity | Page, high, warning, ticket, or informational |
| Owner/route | Team and on-call schedule receiving the alert |
| Runbook | Diagnostic guide and mitigation steps |
| Context | Baseline, dashboard, release ID, dependency, and timestamp |
| Recovery | Auto-resolve condition or manual confirmation |

### 5.2. Setting hold duration

Parameters like pending duration help avoid paging on brief spikes. However, wait time must be shorter than the time it takes to cause severe impact. A fast-burn alert should not wait too long solely to reduce noise.

For immediate high-consequence events—such as losing a primary region or detecting data corruption—you may need immediate alerts via events or synthetic checks. For trends like disk growth, use hold durations and projections to avoid alarming on short fluctuations.

### 5.3. Example burn-rate rule

The YAML snippet below illustrates logical structure and is not tied to a specific rule engine:

~~~yaml
alert:
  name: CheckoutAvailabilityFastBurn
  service: checkout
  sli: successful_eligible_requests
  slo:
    target: 0.999
    period: 30d
  condition:
    burn_rate_short: 14.4
    short_window: 5m
    burn_rate_long: 14.4
    long_window: 1h
    require_both_windows: true
    minimum_request_count: 100
  severity: page
  route: checkout-oncall
  annotations:
    summary: "Checkout is consuming error budget rapidly"
    runbook: "runbooks/checkout-availability.md"
~~~

In production implementations, verify how the rule engine computes ratios, handles zero samples, missing data, counter resets, and labels. Never let division by zero produce NaN or indeterminate alert states. Also verify the rule matches the SLI's exact definition of eligible requests.

### 5.4. Illustrative PromQL example

~~~promql
(
  sum(rate(http_requests_total{service="checkout", outcome="error"}[5m]))
  /
  sum(rate(http_requests_total{service="checkout"}[5m]))
) / 0.001
~~~

This expression estimates the 5-minute burn rate for a 99.9% availability SLO, assuming metrics and labels accurately classify failed requests and total valid requests. In real systems, filter by journey/endpoint, guard against low traffic, and combine with a long-window condition before paging.

### 5.5. Missing data and telemetry failure

No data does not mean no errors. Alert rules must explicitly specify:

- No samples within the expected window: alert on telemetry gap or unknown state.
- Exporter/collector heartbeat lost: separate observability alert.
- Query backend error: distinguish query failures from zero metrics.
- One region stops reporting: do not treat the overall service as green if that region matters.
- Delayed data: use freshness/ingest lag to flag untrusted results.

Alerting systems need monitoring-of-monitoring and fallback channels to detect when the alerting pipeline itself fails.

## 6. Attaching alerts to owners and runbooks

An unowned alert usually only generates extra noise. Every alert must route to a responsible team with a backup when primary on-call does not respond.

### 6.1. Ownership

Minimum ownership information:

- Service Owner or team owning the SLI/SLO.
- On-call schedule and escalation contacts.
- Dependency owner if the alert belongs to a shared system.
- Role authorized to shift traffic, modify config, or toggle feature flags.
- Incident commander or coordination role for major incidents.

Do not route all alerts to a generic operations team if that team lacks authority or context to resolve them. A central triage desk can be used only if clear escalation rules and response SLAs exist.

### 6.2. Page content

A page should include:

- Affected service name, environment, region, and journey.
- Symptom description in operational terms.
- Current SLO state, burn rate, or threshold breach details.
- Start time and duration.
- Volume of affected requests/transactions or user segment.
- Most recent release/config change if available.
- Dashboard link and pre-filtered query for the right scope.
- Runbook link, owner, and incident channel.

Avoid putting secrets, tokens, or personal data into alert payloads. Dashboard links must work with on-call permissions; runbooks should have a copy accessible even if the primary dashboard is down.

### 6.3. Runbooks must start with action

An alert-linked runbook should guide:

1. Verifying the symptom and blast radius.
2. Checking SLIs/SLOs, baselines, and related dashboards.
3. Identifying recent releases, dependency issues, or changes.
4. Executing safe mitigations: pausing rollouts, shedding load, disabling features, or shifting traffic if appropriate.
5. Verifying users have recovered.
6. Expanding root-cause investigation and updating the incident.

A runbook should not just list dozens of dashboards. It must help on-call decide the next step and know when to escalate.

## 7. Reducing noise and managing alert lifecycle

Alert fatigue occurs when on-call receives too many unactionable, repetitive, or impact-unrelated notifications. The result is slower responses, missed critical pages, and lost confidence in the system.

### 7.1. Deduplication and grouping

Multiple instances may emit the same symptom. Instead of paging once per pod, group by service, region, journey, or incident fingerprint. However, do not merge independent incidents that have different owners or actions.

Grouping keys must be stable enough to deduplicate while preserving key analytical dimensions. For example, grouping by service and region may make sense; grouping across all tenants can hide a major tenant being hit specifically.

### 7.2. Inhibition and dependency suppression

If a root dependency goes down, dozens of downstream services may fire alerts. Inhibition can reduce secondary notifications once a root-cause alert is active. Retain per-service user-impact signals if they help determine blast radius and severity.

Do not suppress all downstream alerts just because a database alert fired. Perhaps the database issue affects only one flow, or one service has a fallback and needs no separate page. Suppression rules must be tested to avoid masking independent incidents.

### 7.3. Maintenance windows and silences

Silences can be used during approved maintenance, provided they have:

- An owner, reason, scope, and end time.
- Restriction to specific services/alerts.
- Automatic expiration and auditing.
- Retention of critical safety or user-impact alerts as needed.
- Verification that alerts resume post-maintenance.

Do not use indefinite silences to deal with noisy alerts. If an alert is muted repeatedly, fix the signal, threshold, or underlying system causing it.

### 7.4. Auto-resolve and recovery notifications

Alerts should auto-resolve once recovery conditions stabilize, while avoiding flapping between firing and resolved. Use recovery thresholds, stabilization periods, or hysteresis as appropriate. When an alert resolves, notify recipients and update the incident record; do not automatically close an incident if remediation work or data validation remains.

### 7.5. Periodic review

Every alert should be reviewed for:

- Has it ever fired?
- Did it lead to useful action?
- Did it false-page or miss real incidents?
- Are the owner and runbook still accurate?
- Do thresholds still match current SLOs and baselines?
- Can a page be downgraded to a ticket or removed?
- Does the alert overlap with another or suffer from misconfigured suppression?

An alert that never fires is not necessarily a good alert; the rule may be broken, the metric missing, or the condition impossible. Test under controlled conditions.

## 8. Capacity and pre-impact risk alerts

Not every alert is directly SLO-based. Some signals require early detection because waiting until users feel impact leaves no time to remediate.

Examples:

- Disk projected to fill before the next backup cycle.
- Certificate expiring before the nearest maintenance window.
- Queue age climbing steadily and projected to miss processing SLAs.
- Database connection headroom shrinking during rising traffic.
- Backup restore points approaching the RPO.
- Secrets or credentials nearing expiration.
- Low remaining error budget ahead of a high-risk scheduled release.

For predictive alerts, document the forecasting model, input data, confidence level, and lead time. An alert saying "disk will be full in 3 hours" is useful only if an owner and remediation can complete within 3 hours. If forecasts are too noisy, use trend tickets and practical capacity thresholds.

## 9. Testing alerts before production

Do not wait for a real outage to learn whether alerts work. Testing must verify the path from metric to recipient, including rules, routing, escalation, and runbooks.

### 9.1. Rule unit testing

Verify edge cases:

- Values just below, equal to, and above thresholds.
- Short window breaching while long window does not.
- Long window breaching while short window does not.
- Zero traffic or tiny sample sizes.
- Missing data, stale data, and counter resets.
- Missing labels, wrong service, or wrong environment.
- Recovery thresholds and stabilization periods.

### 9.2. Alert path integration testing

Inject canary signals or test events to verify:

1. Metrics/logs/synthetics are ingested.
2. The rule evaluator receives data and transitions state.
3. Alert manager grouping/dedup/inhibition behaves properly.
4. The notification provider receives the request.
5. The right on-call or test route receives the notification.
6. Dashboard and runbook links open under real permissions.
7. Recovery events are emitted when conditions clear.

Do not stop at verifying the provider returns "accepted." When proving on-call actually receives pages, use agreed test schedules or drills with explicit confirmation.

### 9.3. Game days and fault injection

You can simulate:

- Injecting latency into a dependency in a test environment.
- Making a subset of requests return controlled errors.
- Creating queue backlog or pausing a test consumer.
- Generating load to trigger saturation alerts.
- Disconnecting a telemetry exporter to test monitoring-of-monitoring.
- Breaking a test notification route to validate fallback channels.

Game days need defined scope, a coordinator, abort thresholds, and a recovery plan. Never inject intentional failures in production without approval and proper safeguards.

### 9.4. Acceptance criteria

A critical alert is considered ready only when:

- The signal accurately reflects user impact or service risk.
- Conditions, windows, and thresholds match SLIs/SLOs.
- Low traffic or missing data does not trigger excessive pages.
- Alerts reach the right owner within target latency.
- Payloads include context, dashboards, and runbooks.
- Recipients know the first step and hold permission to execute it.
- Recovery/resolve works properly.
- The alert pipeline has independent health checks and fallbacks.

## 10. Example: designing checkout alerts

Suppose checkout has a 99.9% 30-day availability SLO and a latency SLO requiring 95% of requests to complete under 700 ms. Critical flows include order creation and payment authorization.

**Availability SLI:** valid transactions completed successfully divided by total valid transactions initiated. Requests failing due to the payment provider still count as errors if users cannot complete transactions. Malformed input requests can be classified separately if explicitly excluded by the SLI definition.

**Latency SLI:** ratio of checkout-flow requests finishing under 700 ms. Track p95/p99 additionally for diagnosis, while basing SLO decisions on the published definition.

**Fast burn:** if the error budget burns at 14.4x the allowed rate across both 5-minute and 1-hour windows, page checkout on-call. Include burn rate, failed transaction count, region, dependency, and latest release.

**Latency regression:** if the share of requests under 700 ms drops below target over a sufficient sample window, raise a page or high-priority alert depending on severity and budget burn. If only p99 rises for a small segment while the SLI still passes, create an investigation ticket instead of paging.

**Dependency alert:** rising payment provider timeouts are a cause signal. If checkout success rate still meets targets via fallback or a secondary provider, emit a warning; if success rate drops and burn rate climbs, page on user impact.

**Capacity alert:** connection pool utilization staying above 85% alongside growing queue waits can trigger an early warning for the checkout/platform team. The 85% figure is an example only; calibrate to headroom and autoscaling behavior.

**Ownership:** the checkout service owner owns the SLO; checkout on-call handles pages; the payment integration owner supports the dependency; an incident commander coordinates if multiple regions or services are impacted.

This example shows multiple signals can describe a single incident. User-impact alerts drive response urgency; cause alerts guide remediation.

## 11. Incorporating alerting into Operational Readiness Review

ORR must verify that alerts cover major risks, have clear owners, and have been tested. A dashboard full of charts is not proof that on-call can detect and resolve incidents.

| Item | Evidence to review | Readiness question |
|---|---|---|
| User journeys | Journey maps, critical actions, and impact definitions | Have we defined what users cannot complete? |
| SLIs/SLOs | Metric definitions, sources, windows, and targets | Do indicators truly measure experience and business outcomes? |
| Error budgets | Budget policy, burn-rate math, and review records | Is budget burn velocity known with matching operational decisions? |
| Alert rules | Rule configs, thresholds, durations, sample handling | Do alerts catch incidents early enough without noise? |
| Severity | Page/ticket/info matrix and incident policy | Do priorities reflect actual impact? |
| Ownership | Service owner, on-call schedules, escalations | Do notifications reach the right people and backups? |
| Alert content | Payloads, dashboard links, runbook links, context | Does on-call have enough information to act? |
| Noise management | Dedup, grouping, inhibition, silence audits | Is noise reduced without hiding incidents? |
| Testing | Rule tests, notification tests, game day results | Has the path from signal to on-call been verified? |
| Recovery | Resolve conditions and post-incident actions | Do alerts close cleanly while keeping open actions tracked? |
| Monitoring-of-monitoring | Heartbeats, canaries, fallback channels | Can we detect when the alert pipeline itself breaks? |

### Readiness checklist

- [ ] Critical user journeys and actions are defined.
- [ ] SLIs accurately measure journey success, latency, correctness, or freshness.
- [ ] SLOs have agreed targets, windows, data sources, and owners.
- [ ] Error budgets and burn-rate alerts are derived from real SLOs.
- [ ] Short/long windows and minimum sample counts are appropriately configured.
- [ ] Paging alerts are grounded in user impact or risks needing immediate action.
- [ ] Tickets and informational events are separated from pages.
- [ ] Severity, owners, on-call routes, and escalations are explicit.
- [ ] Alert payloads include context, dashboards, and runbooks, with no secrets.
- [ ] Grouping, deduplication, inhibition, and silences are controlled.
- [ ] Missing telemetry and alert pipeline failures have dedicated alerts.
- [ ] Rules and notification paths are tested end-to-end.
- [ ] Runbooks include mitigation actions and escalation criteria.
- [ ] Alerts are reviewed periodically using trigger history and incidents.
- [ ] Open risks have explicit owners, deadlines, and acceptance sign-offs.

Without SLIs/SLOs or owners, alerting cannot be considered complete. Record gaps and assign responsible owners to close them before handing the service over to operations.

## 12. Common mistakes

- **Paging on every elevated metric:** causes alert fatigue and obscures real impact. Start from user journeys and SLOs.
- **Monitoring only CPU/memory:** resources can look normal while business operations fail. Add business SLIs and synthetic checks.
- **Static thresholds without baselines:** a fixed number can be overly sensitive or too late. Combine SLOs, burn rates, and baseline levels.
- **Using only short windows:** brief spikes trigger nonstop pages. Pair with long windows and minimum sample counts.
- **Using only long windows:** delays detection of active incidents. Add fast-burn alerts.
- **Ignoring low traffic:** one failed request spikes ratios, or low-traffic outages go unnoticed. Use minimum samples and synthetic signals.
- **Not separating pages from tickets:** every signal wakes up on-call. Define clear actions and response times.
- **Alerts without owners or runbooks:** recipients do not know what to do. Attach ownership and first steps.
- **Overly broad root-cause suppression:** can hide independent downstream impacts. Test inhibition and keep essential user-impact alerts.
- **Non-expiring silences:** incidents can remain hidden for long periods. Enforce narrow scopes, owners, and audits.
- **Not testing notifications:** rules fire yet nobody receives them. Test through to recipients and escalations.
- **Not monitoring the alerting pipeline:** monitoring dies silently. Use heartbeats and independent channels.
- **Not reviewing alerts post-incident:** noisy or missing alerts persist. Feed alert improvements into post-incident reviews.

Designing alerts around user impact and service objectives helps operations teams prioritize the right incidents, respond proportionally to error budget burn, and shorten recovery times. When SLIs/SLOs are clear, alerts have measurable conditions, pages route to owners, and runbooks guide action, alerting becomes a reliable pillar of production operations. Evidence from rule tests, notification tests, game days, and ORR confirms that the service can detect problems before impact spreads and handle them under agreed accountability.
