# Avoiding Paging on Every Individual Error That Does Not Threaten Goals

A production API can log thousands of errors every day while still meeting its reliability commitments. An individual request can fail due to invalid input, client disconnect, retry, a single dependency timeout, or an already-handled edge case. If every single error generates a call or page to the on-call engineer, operations teams quickly burn out and struggle to spot real incidents impacting users.

In `DEVOPS_ALERTING_STRATEGY`, alerts must align with service health, SLIs/SLOs, and actionability. This lesson explains how to move from alerting on isolated errors to tracking meaningful aggregate signals: error ratios, affected request volumes, critical journeys, user segments, and error budget burn rates. The goal is to page only when evidence strongly indicates service goals are threatened or an exceptional event demands immediate response.

## Target Outcomes

After this lesson, you will be able to:

- Distinguish isolated errors in logs from symptoms worthy of a page.
- Choose SLIs reflecting user outcomes rather than merely counting exceptions or HTTP 5xx.
- Combine error ratios with minimum request counts to avoid paging on tiny samples.
- Segment by service, operation, region, or customer group without hiding localized impact.
- Use error budgets and multi-window burn rates to decide when to wake on-call.
- Route low-impact errors to logs, dashboards, tickets, or reports instead of paging.
- Recognize severe exceptions that still require paging even on a single occurrence.
- Test rules, grouping, and routing to reduce alert fatigue without missing incidents.

## 1. An Isolated Error Does Not Equal a Service Incident

### One Failed Request Is an Event, Not Necessarily a Pageable Issue

Production APIs routinely encounter errors such as:

- Client closes the connection before the server finishes the response.
- Request contains invalid payload or misses required fields.
- A dependency call times out, then succeeds on retry.
- User resubmits an already-completed operation and gets a valid conflict response.
- Request is rejected due to a published quota or rate limit.
- Worker skips a malformed message and sends it to a dead-letter queue by design.

These events still need logging or counting for trend analysis. Yet if they do not degrade user outcomes, consume meaningful SLO budget, or require immediate action, waking on-call for each event is inappropriate.

For example: an API handles 100,000 requests in 5 minutes and sees 20 HTTP 5xx responses. The error ratio is 0.02%. If those come from test clients or recovered retries, a page provides no useful action. Conversely, a small error rate on payment confirmation can cause severe harm if transactions are misrecorded or unreconcilable. Understand business semantics before deciding.

### Distinguishing Four Handling Tiers

| Tier | Purpose | Examples | Appropriate Channel |
|---|---|---|---|
| Event / log | Retain evidence of each request or exception | Request ID, error code, stack trace | Log search, traces, event store |
| Metric / dashboard | Track frequency and trends over time | 5xx/min, timeout ratio, errors by endpoint | Dashboards, internal metric alerts |
| Ticket / warning | Assign investigation when errors repeat or trend upward without immediate urgency | One error type rising steadily during business hours | Tickets, team chat, email digests |
| Page / wake on-call | Wake the responsible responder because impact is active or limits will breach soon | SLO fast burn, critical journey failing broadly | On-call app, push, voice per escalation policy |

Not every log needs a metric, not every metric needs an alert, and not every alert needs a page. Each tier should have clear criteria and owners.

## 2. Starting from Service Goals and User Outcomes

### Defining What Truly Needs Protection

Before writing rules, identify the journeys or outcomes the service commits to:

- Can users log in and access their accounts?
- Is a valid transaction created and confirmed accurately?
- Does the API return results within target latency?
- Are messages processed before their deadline?
- Is data persisted durably without duplication or loss?

SLIs should reflect those outcomes. For example, `checkout transaction success ratio` can be far more meaningful than total exception count across checkout pods. For an API, the SLI may be the fraction of valid requests completing successfully within the latency objective. For workers, it may be the fraction of jobs completing on time.

### Choosing the Right Denominator

An error ratio requires an appropriate denominator. If measuring 5xx ratio across requests, state clearly which requests are valid and fall within SLO scope. You may need to exclude health checks, internal traffic, test traffic, or client errors outside service responsibility, per the agreed SLI specification.

Never strip out errors just to make ratios look prettier. Every filter must reflect responsibility boundaries and service objectives. If a dependency error prevents users from completing a journey the service promises, it usually still belongs in that journey's SLI.

### A Rare Error Can Still Carry Major Impact

Service-wide aggregation can mask an important operation or tenant. Segment when differences matter:

- Core operations like `place-order` or `confirm-payment`.
- Regions or zones that can fail independently.
- Customer cohorts or tenants with dedicated commitments.
- High-integrity transaction types.
- Specific application or client versions.

Do not page on every label combination. Maintain only segments with distinct owners and actions. Avoid placing request IDs, user IDs, or trace IDs into labels due to high cardinality; use logs and traces to trace individual events.

## 3. Combining Error Ratio and Request Volume

### Why Ratios at Low Traffic Are Noisy

When an API receives only 2 requests in a window and 1 fails, the error ratio is 50%. The percentage looks alarming, yet the sample is too small to conclude broad service degradation. Conversely, a 0.5% error rate across millions of requests can mean thousands of affected users.

Therefore, many paging rules require checking all of:

1. Error ratio exceeds threshold.
2. Valid request volume is large enough for statistical meaning.
3. Condition persists long enough or burn rate is sufficiently high.
4. Affected operation/region/tenant scope matters to service goals.

Minimum traffic thresholds must be calibrated to real volume. On low-traffic services, a rigid minimum request count can miss real incidents; use synthetic checks, business events, or longer windows to gather enough samples instead.

### PromQL Example with a Traffic Guard

Suppose `http_requests_total` has labels `service`, `environment`, `region`, `operation`, and `code`. The rule below pages when the 5xx ratio exceeds 5% while traffic exceeds 10 requests/second in the same scope:

```yaml
groups:
  - name: checkout-page-rules
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment, region, operation) (
              rate(http_requests_total{
                service="checkout",
                code=~"5.."
              }[5m])
            )
            /
            sum by (service, environment, region, operation) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.05
          and on (service, environment, region, operation)
          sum by (service, environment, region, operation) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 10
        for: 3m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Checkout error ratio exceeds 5% with sufficient traffic"
          description: >-
            The 5xx ratio is above 5% over the last 5 minutes and request
            rate is above 10 requests/second. Check the checkout SLI dashboard.
```

This is an illustrative example; adapt metric names and labels to your actual environment. The `> 10` condition is requests/second, not total requests in the window. If a service carries lower traffic, that floor may not fit. Handle zero denominators and missing series separately; never interpret no-data as a zero error ratio.

### Being Careful with Absolute Thresholds

A rule like "page on more than 100 errors" may fit a high-volume API yet miss incidents on a low-traffic API. A ratio-only rule can be overly sensitive on small samples. Combine ratio and volume where appropriate, then test edge cases:

- Low traffic where every request fails.
- High traffic with a small error ratio yet huge affected user count.
- Critical operations with low request volume yet severe consequences.
- Traffic dropping to zero due to broken exporters or service discovery.

No single volume threshold fits every endpoint. Build thresholds from baselines, SLOs, and journey criticality.

## 4. Using SLOs and Error Budgets to Decide Pages

### Alerting When Service Goals Are Threatened

With a 99.9% successful valid requests SLO, the error budget is 0.1% of valid requests over the SLO window. An individual error may not justify a page; however, when the error rate climbs fast enough, the error budget burns rapidly and puts the goal at risk.

Burn rate is generally calculated as:

\[
\text{Burn rate} = \frac{\text{Observed bad-event ratio}}{\text{SLO allowed error ratio}}
\]

With a 99.9% SLO, the allowed error ratio is 0.1%. An observed error ratio of 1.44% yields a 14.4x burn rate. Sustaining a 14.4x burn rate for one hour on a 30-day SLO consumes roughly 2% of the entire window's error budget.

### Multi-Window Burn-Rate Alerts

A fast-burn page normally requires exceeding the threshold across both a long and a short window. The long window confirms sustained impact; the short window detects active ongoing incidents and prevents late pages after recovery.

Example for a 99.9% SLO:

```yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutSLOFastBurn
        expr: |
          slo:checkout_error_budget_burn_rate:1h > 14.4
          and on (service, environment)
          slo:checkout_error_budget_burn_rate:5m > 14.4
        for: 2m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout is consuming error budget at a fast rate"
          description: >-
            Burn rate exceeds 14.4x in both the 1-hour and 5-minute windows.
            Verify user impact and follow the checkout SLO runbook.
```

The recording rule names here are illustrative; define them from your actual SLIs. Never copy rules without verifying SLO windows, bad-event ratios, labels, and metric semantics. Multi-window burn-rate alerts page on goal impact rather than isolated failing requests.

### Separating Pages, Tickets, and Monitoring

| Condition | Typically Appropriate Response |
|---|---|
| Fast burn across long and short windows, impacting critical journeys | Page on-call |
| Prolonged degradation with low burn rate, still within error budget | Ticket or warning with owner and deadline |
| A specific exception rising steadily while SLI stays healthy | Dashboard, log alert, or investigation ticket |
| Isolated failed request, recovered on retry, outcome unaffected | Log/trace; do not page |
| Telemetry data missing or stale | Dedicated telemetry-pipeline alert |
| Confirmed correctness failure, data loss, or critical security event | Trigger emergency workflow per policy, even at low count |

The objective is not minimizing pages at all costs. The objective is reserving pages for conditions demanding immediate synchronous action and clear steps.

## 5. Distinguishing Technical Errors from Goal-Breaking Failures

### Classifying by Final Outcome

A request can return 5xx yet succeed after a client retry. Conversely, a server can return 200 while downstream business logic fails or writes corrupted data. Therefore:

- Track request-level errors for technical diagnosis.
- Track transaction/job success to measure business outcomes.
- Track latency percentiles to catch slow experiences.
- Track correctness and durability if goals cover data accuracy.
- Clarify which retries count as attempts and which count as one user journey.

If the SLO is defined around successful transactions, do not rely solely on HTTP 5xx rates as a proxy. Keep 5xx as a causal or internal diagnostic signal while basing pages on the transaction-success SLI.

### Deciding Which Errors to Ignore vs. Escalate

| Situation | Suggested Handling | Rationale |
|---|---|---|
| Client sends invalid payload and receives 400 per contract | Log/metric, do not page | API rejected input properly per rules |
| Request times out yet retry completes without duplicate transaction | Track metric; do not page if SLI holds | User still received the final outcome |
| Scattered 5xx responses, low ratio, no SLO threat | Dashboard or trend ticket | Insufficient evidence to wake on-call |
| Error rate spikes on payment operation and transaction success drops | Page per SLO/impact | Core journey is degrading |
| Transaction risks corrupting or losing data | Escalate per critical-incident policy | Severe consequence even from one event |
| One region has high errors while global ratio stays low | Alert by region on user impact | Global aggregation can mask local blast radius |

### Exceptions Requiring a Page Even for a Single Event

Never apply "never page on one error" mechanically. A single event may still demand emergency response if it indicates:

- Potentially unrecoverable data loss or corruption.
- A misrecorded financial transaction or risk of inconsistent state.
- Confirmed security breach, data leak, or unauthorized access.
- Complete blockage of a critical journey for a customer/tenant with special commitments.
- A control-plane failure stripping the ability to manage or recover the system.

These exceptions need dedicated rules or workflows with approved owners and criteria. Never force them into generic ratio thresholds.

## 6. Designing Multi-Tiered Alerting for API Services

An API service can use three tiers:

### Tier 1 — Detailed Events for Investigation

Record individual exceptions or failed requests into logs/traces with appropriate context: service, operation, status code, dependency, version, correlation ID, and timestamp. Maintain sensible sampling and retention policies. Never page from individual log lines.

### Tier 2 — Aggregated Metrics for Trend Detection

Emit counter and histogram metrics with bounded-cardinality labels. Track:

- Request rate by service and operation.
- Error ratio by status class and operation.
- Timeout/retry rates.
- p50/p95/p99 latency.
- Transaction success or job completion ratios.
- Saturation of connection pools, workers, and queues.

Metrics allow dashboards and rules to determine whether isolated errors have formed a meaningful pattern.

### Tier 3 — Actionable Alerts

Page only when conditions threaten goals and require human action. An alert should specify:

- Affected symptom and service.
- Value, threshold, window, and scope.
- Severity and owning team.
- Dashboards, runbooks, and first actions.
- Resolution or escalation criteria.

Less urgent alerts can open tickets or send chat/email digests. When tickets are generated from rare errors, aggregate by error signature and service rather than creating one ticket per request.

## 7. Reducing Noise with Grouping, Deduplication, and Inhibition

### Grouping by Service and Symptom

Multiple pods can emit the exact same error during one incident. Group by `alertname`, `service`, `environment`, `region`, or `operation` when alerts demand the same response. Avoid grouping too broadly if operations have different owners or impact levels.

### Deduplicating Repeated Errors

For event/log alerts, use a stable error fingerprint or signature to aggregate identical errors over a window. One group can report "12,400 `PaymentGatewayTimeout` occurrences in 15 minutes" rather than sending 12,400 notifications. Attach links to representative log/trace samples for investigation.

Never use request IDs or timestamps as grouping keys when aggregating identical errors; those values change on every request. Likewise, do not merge errors with different consequences merely because they share a status code.

### Inhibition for Secondary Symptoms

If `CheckoutServiceUnavailable` is firing, you can inhibit certain latency warnings or pod-level 5xx alerts for that same service to avoid duplicate pages. Still preserve independent alerts for data integrity, security, or loss of recovery capability. Inhibition suppresses notifications via label matching; it does not alter SLIs or delete alert instances.

### Silences Are Not a Long-Term Fix

Time-bounded silences fit planned maintenance or known temporary exceptions. Never leave long-lived silences on a noisy rule without fixing its SLI, thresholds, traffic guards, or routing. If a page is unactionable, fix the condition and runbook rather than muting notifications indefinitely.

## 8. Checking Edge Cases Before Paging

Before enabling a paging rule, test:

- **Low traffic:** is the ratio dominated by one or two requests?
- **No traffic:** does zero traffic mean an idle service or broken telemetry?
- **Zero denominator:** does the expression produce NaN/Inf or drop series?
- **Client errors:** are 4xx legitimate contract rejections excluded from the service SLI?
- **Retries:** did first-attempt failures recover later, and does the SLI measure attempts or transactions?
- **Batch traffic:** do natural low/high load cycles cause ratios to swing?
- **Single tenant:** are errors drowned out in service-wide totals?
- **Critical operation:** does a rare error need a dedicated rule?
- **Telemetry failure:** can missing metrics be mistaken for zero errors?
- **Deployments:** can degradation be correlated with a new release without assuming causation?

For low-traffic APIs, synthetic checks or transaction probes often work better than minimum request-rate guards. For batch jobs, measure completion deadlines and queue age rather than applying requests/second thresholds.

## 9. Decision Example: When Not to Page?

Suppose a catalog API handles 60,000 requests in 5 minutes with 18 HTTP 5xx and 45 timeouts. Overall error ratio is 0.03%; transaction success meets target, p95 latency is normal, and synthetic checks pass.

Reasonable decision:

1. Record errors and group by error signature in logs.
2. Monitor metrics by endpoint, version, and dependency.
3. Open a ticket if one signature rises steadily or trends toward affecting the SLO.
4. Do not page solely for 18 isolated 5xx responses when goals are unaffected and no urgent action is needed.
5. Set escalation thresholds if error ratio, transaction failures, or latency start breaching targets.

Suppose later `place-order` suffers 2% failing requests over 5 minutes, synthetic checkout fails, and transaction success drops below SLO in one region. Even with fewer raw errors than catalog, this may warrant a page because a critical journey is degrading.

A third example: just one transaction shows evidence of duplicate recording or wrong payment status. That event may trigger an emergency data-integrity workflow even when overall error ratio sits near zero. The decision depends on consequence and policy, not raw error counts alone.

## 10. Process for Designing Paging Rules

1. Identify the SLO or service goal to protect.
2. Choose SLIs reflecting user or business outcomes.
3. Define valid request scope, filters, and denominators.
4. Select meaningful segments such as operation, region, or tenant.
5. Analyze historical baselines, traffic, and error distributions.
6. Pick thresholds or burn-rate windows from error budgets and response times.
7. Add traffic guards or synthetic checks when sample sizes are small.
8. Tune `for`, evaluation interval, and recovery policy to prevent flapping.
9. Route pages to the right on-call rotation; send lower-urgency items to tickets/chat/email.
10. Write runbooks, success criteria, and resolution conditions.
11. Test isolated errors, brief bursts, sustained degradation, low traffic, no-data, and per-tenant impact.
12. Track false pages, missed incidents, and responder feedback to calibrate.

Never set thresholds from a single day of data or gut feeling. Use baselines covering representative traffic cycles and seasonality, then revisit whenever traffic or user behavior shifts.

## 11. Measuring Paging Policy Quality

Fewer pages alone does not mean higher quality. Track:

- Pages per service per week.
- Fraction of pages leading to real action or incidents.
- Fraction of pages with zero user impact or requiring no action.
- Incidents impacting SLOs without timely pages.
- Time from SLI degradation to page and acknowledgment.
- Error budget burned before a page fires.
- Issues caught and resolved via tickets before escalating into pages.
- Individual errors aggregated into events/metrics instead of notifications.
- Alerts mistakenly suppressed by grouping or inhibition.

Review alongside on-call engineers and service owners. If pages drop while detection times climb or incidents slip through, thresholds are too loose. If pages stay high yet mostly unactionable, fix SLIs, conditions, or routing.

## 12. Hands-On Exercise

Pick an API logging many isolated errors. Use this sample data:

| Scenario | Valid Requests / 5m | Failed Requests | Impact |
|---|---:|---:|---|
| A | 100,000 | 25 | Retries succeeded; SLI within target |
| B | 100 | 8 | 8 payment transactions failed for a key tenant |
| C | 1,000,000 | 2,000 | 0.2% widespread errors; error budget burn rising |
| D | 0 | Unknown | Zero traffic; exporter scrape also lost |
| E | 1 | 1 | Evidence of duplicate transaction recording |

For each scenario:

1. Decide whether to log, emit metrics, ticket, warn, or page.
2. Specify the SLI, denominator, and segments to inspect.
3. Explain why raw error counts or ratios alone are insufficient.
4. Choose escalation criteria if the situation persists or spreads.
5. Identify exceptions needing a page even on a single occurrence.
6. Design a rule with a traffic guard or burn-rate window and explain its limits.

Then give an example where service-wide ratios look healthy while one operation or tenant is severely impacted. Define segmentation to catch it without paging on every isolated request.

## Pre-Paging Checklist

- [ ] Pages tie directly to SLOs, SLIs, or defined critical risks.
- [ ] Conditions measure user outcomes, not raw exception counts.
- [ ] Both ratios and volume guards are used where appropriate.
- [ ] Low traffic, no-data, and zero denominators are accounted for.
- [ ] Critical operations/regions/tenants are segmented with controlled cardinality.
- [ ] Correctness, data integrity, and security exceptions have dedicated policies.
- [ ] Hold durations, burn-rate windows, and recovery behavior are tested.
- [ ] Low-impact errors route to logs, dashboards, or tickets.
- [ ] Grouping, deduplication, and inhibition never mask independent alerts.
- [ ] Owners, runbooks, first actions, and resolution criteria are defined.
- [ ] False pages and missed incidents are tracked post-deployment.

A good alerting policy does not wake responders for every error appearing in logs. It aggregates errors into signals reflecting service outcomes, separates urgent action from routine observation, and still guards high-consequence exceptions. When every page maps to a clear goal and concrete action, responders stay focused on real incidents while the team retains visibility into rare but dangerous failures.
