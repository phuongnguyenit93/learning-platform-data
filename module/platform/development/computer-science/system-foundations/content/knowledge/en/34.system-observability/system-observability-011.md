# SLIs, SLOs, Error Budgets, and Alerting Tied to User Impact

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect CPU, memory, processes, networking, storage, and distributed systems to explain overall system performance and reliability. When a service runs, metrics such as CPU, memory, or request counts describe internal state. However, users care first about whether they can accomplish their task: does the page load, does the transaction succeed, is the data fresh enough, and is the wait acceptable?

SLIs, SLOs, and error budgets turn those expectations into measurable targets that guide operational decisions. Good alerts reflect risk or degradation to user experience, helping teams know when to act and with what urgency.

## 1. From Technical State to User-Perceived Reliability

A system can show CPU under 40%, spare memory, and all processes running while users still cannot check out because the payment handler is failing. Conversely, CPU can climb high during a traffic spike while the service still responds fast and completes requests normally.

This highlights the need to distinguish:

- **Internal and resource metrics:** CPU, memory, disk I/O, connection count, queue length, thread count, garbage collection cycles.
- **Service-level indicators:** request success ratio, latency, throughput, data freshness, ability to complete a transaction.
- **User impact:** unable to log in, unable to load content, failed payments, stale displayed data, or operations taking too long.

Internal metrics are invaluable for diagnosing causes and predicting incidents. SLIs and SLOs focus on the service quality users actually receive. Strong observability combines both: measure impact at service boundaries, then use internal telemetry to find causes.

## 2. SLI: Service Level Indicator

An **SLI (Service Level Indicator)** is a quantitative measure of some aspect of service quality. An SLI must be defined so it can be computed consistently from observable data.

Common SLIs include:

- **Availability:** proportion of eligible requests processed successfully.
- **Latency:** proportion of requests completing within a chosen time threshold, or the response time distribution.
- **Correctness:** proportion of results meeting business correctness criteria.
- **Freshness:** proportion of data updated within an allowed timeframe.
- **Durability:** proportion of stored data retained and recoverable upon demand.
- **Throughput:** amount of useful work completed per unit time, when throughput forms part of user experience or service contracts.

Do not pick an indicator merely because it is easy to collect. For example, requests per second measures traffic load, not whether requests succeeded or users waited too long.

### 2.1. Defining SLIs as Good Events Over Total Eligible Events

For many request/response services, an SLI can be expressed as a ratio:

\[
SLI = \frac{\text{good events}}{\text{total eligible events}}
\]

For example, in a measurement window of 100,000 eligible requests, 99,950 return successful results within the latency limit. This combined SLI is 99.95%.

Defining what constitutes a good event and what belongs in the denominator is critical. Without clear definitions, two teams computing the same-named SLI can get different numbers.

An availability SLI might treat a request as good when the service returns a valid business outcome. A latency SLI might treat a request as good when it completes within 300 ms. A combined “fast and successful” SLI counts good only when both hold. Separating availability and latency into two distinct SLIs makes it easier to tell which dimension degraded.

### 2.2. Defining Boundaries and Denominators

To construct a meaningful SLI, answer:

- Where is it measured: client, API gateway, load balancer, or application?
- What is the unit: HTTP request, business transaction, user session, or time slice?
- Which requests count as eligible?
- How are timeouts, internal errors, dependency errors, and client errors classified?
- Are retried requests counted once per user transaction or once per retry attempt?
- How are gaps treated when telemetry is missing?

For example, an API receives a request, calls three downstream services, and aggregates results. Measuring only one downstream service does not reflect whether the user received a complete final answer. Measuring at the API edge or end-to-end transaction aligns better with user experience.

Be careful when excluding client errors. A malformed request may be the caller's fault, yet if the service returns an unintelligible error or rejects valid requests, user impact still occurs. Exclusion rules must be documented based on service behavior and business semantics, not tweaked arbitrarily to make numbers look good.

### 2.3. Latency SLIs: Do Not Rely Only on Averages

Latency distributions are typically skewed: most requests are fast while a small tail is very slow. Averages conceal the cohort of users experiencing pain.

Common percentiles:

- **p50:** half of requests have latency at or below this value.
- **p95:** 95% of requests have latency at or below this value.
- **p99:** 99% of requests have latency at or below this value.

For example, p50 may be 80 ms while p99 is 2.5 seconds. Typical users see a snappy service, yet a meaningful minority suffer multi-second delays.

There are two ways to state a latency SLI:

1. By percentile, such as p99 under 500 ms over the window.
2. By ratio of good events, such as 99% of requests completing within 300 ms.

The second form makes error budget accounting by event count straightforward. Percentiles remain very helpful for diagnosing and inspecting distribution shape. When defining targets, specify the window, request cohort, and timeout handling.

### 2.4. SLIs by Service Type

An application does not need only a single SLI. Examples:

| Service Type | Suitable SLIs | User Impact Measured |
| --- | --- | --- |
| Transaction API | Transaction success rate, p95/p99 latency | Whether users complete actions successfully and fast |
| Website | Page load success rate, time to main content | Whether pages work and feel responsive |
| Search system | Queries returning valid results, latency | Whether users find needed information |
| Data pipeline | Data freshness, valid record processing rate | Whether dashboards or reports show fresh, accurate data |
| Storage system | Read/write success rate, recoverability | Whether users can store and retrieve data |
| Notification system | Delivery rate within deadline | Whether recipients get notifications on time |

Choose a handful of key SLIs for each critical user journey. Too many indicators scatter team focus and breed alerts that fail to improve decisions.

## 3. SLO: Service Level Objective

An **SLO (Service Level Objective)** is a target set for an SLI over a defined time window. Examples:

- 99.9% of eligible requests succeed over 30 days.
- 99% of requests complete within 300 ms over 28 days.
- 99.5% of records are processed within 5 minutes of arrival.

SLOs turn “the service should be reliable” into a measurable internal commitment. They help teams discuss target reliability, operational investment, and trade-offs with feature velocity.

### 3.1. How SLO Differs from SLA

Three terms are often paired together:

| Term | Meaning | Example |
| --- | --- | --- |
| SLI | Actual measured value | 99.92% successful requests over 30 days |
| SLO | Internal target for the SLI | Target at least 99.9% successful requests |
| SLA | Service agreement with customers, often carrying contractual terms and consequences | If service falls below the agreed threshold, customers may receive credits under contract terms |

SLOs are commonly set tighter than—or with a buffer ahead of—SLAs so teams have room to detect and fix issues before breaching external commitments. This is a governance choice, not a rigid rule across every contract.

### 3.2. Setting Grounded Targets

An SLO set too low leaves users encountering frequent errors. An SLO set too high drives up operational costs, slows releases, and forces teams to chase rare edge cases with diminishing returns.

When picking targets, weigh:

- User and business impact of incidents.
- Published expectations or customer commitments.
- Criticality of the capability.
- Technical feasibility and cost of meeting the target.
- Historical data on errors, latency, and demand.
- Exposure to external dependencies.
- Required reliability versus feature delivery speed.

Do not set an SLO merely by copying last month's best observed number. An SLO is a forward-looking choice about what quality must be maintained; historical data is just one input.

### 3.3. Measurement Windows and Aggregation

SLOs are typically evaluated over a compliance window such as 7, 28, or 30 days. Rolling windows keep targets reflecting recent quality rather than resetting artificially on calendar months.

Define clearly:

- How windows start and end.
- Whether the SLI is evaluated continuously or per event.
- Whether the denominator includes zero-traffic intervals.
- How gaps with missing telemetry are handled.
- Whether the SLO is evaluated per region, tenant, or request class, or aggregated service-wide.

For request-based SLIs, low-traffic windows let a few errors swing ratios wildly. For time-based SLIs, every minute carries equal weight even if user traffic varies drastically across minutes. Choose measurement units matching what users actually experience.

## 4. Error Budget

An **error budget** is the amount of unreliability permitted within an SLO window while still meeting the objective. If the SLO is 99.9%, the remaining 0.1% is the error budget.

\[
Error\ Budget = 1 - SLO
\]

The budget can be expressed as a percentage, failed request count, or allowed downtime minutes, depending on how the SLI is defined.

### 4.1. Example: Request-Based Error Budget

Suppose an API has a 30-day availability SLO of 99.9%, with 2,000,000 eligible requests in the window:

- Allowed error ratio: \(1 - 0.999 = 0.001 = 0.1\%\).
- Error budget: \(2,000,000 \times 0.001 = 2,000\) failed requests.
- If 1,200 requests failed, 60% of the budget has been spent.

This calculation holds only when the denominator and failure criteria are defined consistently. Counting retry attempts multiple times produces different figures than counting once per user transaction.

### 4.2. Example: Time-Based Error Budget

For a time-based availability SLO of 99.9% over 30 days:

- 30 days contain \(30 \times 24 \times 60 = 43,200\) minutes.
- Allowed non-compliant fraction is 0.1%.
- Time budget is \(43,200 \times 0.001 = 43.2\) minutes.

43.2 minutes is not universally “allowed downtime” for every SLO. It applies only when the SLI is time-based and every minute carries equal weight. For services with uneven traffic, request-based SLIs usually capture user impact more accurately.

### 4.3. Error Budgets as a Decision-Making Tool

Error budgets help teams balance reliability against release velocity. When plenty of budget remains, teams can keep shipping features under standard risk controls. When the budget burns fast, teams can prioritize bug fixes, resilience improvements, or reducing release risk.

A policy might specify:

| Budget Status | Possible Governance Action |
| --- | --- |
| Ample remaining, normal burn rate | Continue releasing via standard process |
| Fast burn or most budget consumed | Increase monitoring, evaluate rollbacks, shrink change size |
| Budget exhausted before window ends | Freeze high-risk changes, prioritize reliability work |
| Active severe user-impacting incident | Respond by impact severity immediately; do not wait for budget tallies |

An error budget is not a quota meant to be “spent to zero.” Nor is it an excuse to ignore a small incident hitting a specific user group hard. Pair global measures with breakdowns by region, tenant, platform, or critical workflow.

### 4.4. What Happens When the Budget Runs Out?

When an error budget is exhausted, governance policies typically reduce change risk until quality recovers or the rolling window replenishes budget. Actions can include:

- Pausing high-risk feature releases.
- Focusing on fixing recurring error causes.
- Adding load testing, fault-injection tests, and rollback readiness.
- Shrinking rollout blast radius or adopting canary releases.
- Strengthening redundancy, timeouts, retries, and resource caps.
- Auditing external dependencies and single points of failure.

Release freezes should define clear scope and exceptions. Security patches or fixes needed to restore service health may still roll out under controlled emergency procedures.

## 5. Error Budget Burn Rate

Knowing only how much budget has been spent does not catch fast-moving incidents soon enough. A service can burn half its monthly budget in minutes or trickle it away over days. **Burn rate** expresses the actual error rate relative to the SLO's allowed error rate.

\[
Burn\ Rate = \frac{\text{actual error rate}}{\text{SLO allowed error rate}}
\]

With a 99.9% SLO, the allowed error rate is 0.1%. If the observed error rate over a short window is 1%, the burn rate is \(1\% / 0.1\% = 10\). That means the budget is being consumed 10 times faster than the sustainable average pace.

### 5.1. Burn Rate Example

Suppose a 30-day SLO is 99.9%, giving a 0.1% error budget. Over the past 1 hour, the actual error rate is 0.5%:

\[
Burn\ Rate = \frac{0.5\%}{0.1\%} = 5
\]

If sustained continuously, the system burns budget 5 times faster than the permitted average rate. Teams should check whether the issue impacts users broadly or stems from a brief spike in one segment.

Burn rate is a dimensionless ratio, not minutes of downtime. It is meaningful when the measurement window, denominator, and allowed error rate are clearly defined.

### 5.2. Multi-Window Alerting

A very short window detects incidents rapidly yet suffers noise from a handful of failed requests. A long window is steadier yet detects outages slowly. Burn-rate alerts therefore commonly combine short and long windows.

Conceptual idea:

- The short window signals errors are surging right now.
- The long window confirms consumption is significant enough to justify paging an on-call engineer.
- The alert fires only when both conditions hold together, avoiding pages on brief transient spikes.

Thresholds and window lengths should match the SLO, traffic volume, desired detection speed, and response capacity. Do not copy thresholds verbatim from another service without checking their effect.

## 6. Alerting Tied to User Impact

A good alert answers three questions:

1. Which users or business workflows are affected?
2. How severe and fast-moving is the degradation?
3. What should the responder do next?

Symptom-based alerting focuses on outcomes users experience, such as falling transaction success rates or latency breaching the SLO. Cause-based alerting watches CPU, memory, disk queues, thread counts, or dependency states. Both are useful, yet symptom-based alerts are generally better for judging incident severity and paging responders.

### 6.1. Alerting on SLOs and Burn Rate

Common alert conditions:

- Request error rate surges and burn rate crosses thresholds across multiple windows.
- Ratio of requests finishing within the latency threshold drops below target.
- Data staleness violates the freshness SLO.
- A critical transaction fails across multiple regions.
- SLO is persistently violated or the error budget is exhausted.

Alerts should carry labels for service, environment, region, workflow, and associated SLO. Messages should state current value, threshold, window, trend, and links to dashboards or runbooks.

### 6.2. When to Page vs. Create a Ticket?

Not every alert warrants waking someone up immediately.

| Notification Type | Suitable Conditions | Response |
| --- | --- | --- |
| Page — urgent | Significant, ongoing user impact requiring immediate human action | Wake on-call engineer and start incident response |
| Ticket — actionable | Degrading trend or growing risk not yet needing immediate response | Create work for the owning team during business hours |
| Dashboard — monitor | Diagnostic or operational metrics needing no immediate action | Observe on dashboards and review periodically |
| Informational notice | Expected operational events or non-impacting state changes | Log or notify as appropriate |

A paging alert must have clear ownership, actionable steps, and genuine urgency. Pages that fire repeatedly when no action is needed cause alert fatigue and dull response to real emergencies.

### 6.3. Tying Resource Alerts to Symptoms

90% CPU does not necessarily mean users are seeing errors. If the service still meets its SLO with adequate headroom, it may be a capacity signal to track or optimize rather than a page.

Conversely, rising latency and timeouts are clear symptoms. In that moment, high CPU, growing queues, or exhausted connection pools supply the diagnostic clues.

Resource alerts can warn of approaching risk, provided they are tied to:

- Shifts in latency, error rate, or throughput.
- Sustained saturation and upward trends.
- Risk of exhausting headroom before the next expected traffic peak.
- Scope of affected components and services.
- Concrete operational actions, such as scaling capacity or shedding load.

## 7. Designing Actionable Alerts

Treat every alert as an intentional operational signal. An alert payload should include:

- **Alert name:** concise, symptom-focused.
- **Service and environment:** clearly state production, staging, or region.
- **Related SLI/SLO:** which target is threatened.
- **Value and window:** error rate, latency, burn rate, or budget consumed.
- **Blast radius:** all users or a specific tenant, region, or request type.
- **Severity:** page, ticket, or informational.
- **First action:** inspect dashboard, roll back, shed load, or follow runbook.
- **Supporting links:** dashboards, traces, log queries, and runbooks.

Example of a well-structured notification:

~~~text
ALERT: checkout-api high SLO burn rate
Environment: production / region-a
SLI: successful checkout transactions ratio
SLO: 99.9% over 30 days
Burn rate: 8x across short and long windows
Impact: checkout failure rate rising across multiple user cohorts
First action: inspect recent release and payment dependency
Dashboard: [dashboard link]
Runbook: [runbook link]
~~~

This alert tells the on-call engineer why action is required and where to start investigating. Links in the example are placeholders for internal organizational resources, not live URLs.

### 7.1. Avoiding Duplicate and Noisy Alerts

If a single failure pushes multiple metrics past thresholds, systems can emit dozens of alerts for one root cause. Group alerts by service, region, SLO, or incident; apply controlled suppression for downstream symptoms; and preserve underlying signals for diagnostics.

Do not delete alerts simply because they are annoying. Review instead:

- Does the alert reflect real impact or noise?
- Do thresholds and windows fit workload characteristics?
- Can it be consolidated into a higher-level symptom alert?
- Do recipients have the permissions and ability to act?
- Is there a runbook or clear initial triage step?
- Does it fire too often during normal operations?

The goal is eliminating unactionable noise while keeping sensitivity to real user-impacting incidents.

## 8. Collecting Data for SLIs and SLO Operations

SLIs demand reliable, consistent telemetry. Common sources include:

- **Metrics:** request counters, error counters, latency histograms, successful transaction counts, data freshness gauges.
- **Logs:** event details, error codes, business context, and component-level causes.
- **Traces:** request paths across services, per-span durations, and slow dependencies.
- **Synthetic monitoring:** active probes simulating user journeys externally or across regions.
- **Real User Monitoring (RUM):** telemetry captured directly from user browsers or client apps.

Metrics fit aggregate SLI calculations and alerting well. Logs and traces explain causes. Synthetic monitoring detects outages even when real user traffic is absent; RUM captures device, network, and geographic diversity.

### 8.1. Choosing the Right Measurement Point

Measuring at the server may show fast backend responses while users experience slow pages. Browsers still have to fetch assets, execute JavaScript, hit CDNs, and render content.

For APIs, measuring at the gateway or server may suffice when that boundary closely matches what callers experience. For multi-step workflows, client-side measurements or end-to-end business transaction SLIs may be necessary.

Do not simply sum durations of all spans in a trace because spans can execute in parallel or overlap. End-to-end latency is elapsed wall time from start to finish at the chosen boundary; traces break that interval down for diagnostics.

### 8.2. Controlling Measurement Data Quality

An SLI can mislead if metrics drop, double-count, or diverge across application versions. Verify:

- Do all instances share consistent labels and error definitions?
- Do counters reset cleanly on process restarts without skewing rates?
- Do histograms share compatible buckets or aggregation rules?
- Do retries inflate request counts and skew the denominator?
- Does telemetry get sampled or dropped under peak load?
- Are clocks across hosts synchronized closely enough for required measurements?
- Are missing-data intervals distinguished from zero-error intervals?

Never assume missing telemetry equals a completely healthy service. For critical SLIs, combine measurements from multiple vantage points or use independent synthetic checks to catch observability blind spots.

## 9. Comprehensive Example: SLO for a Payment API

An e-commerce platform operates a payment API. Users care that transactions complete accurately and quickly enough. Operations defines two primary SLIs:

- **Availability:** proportion of eligible transactions receiving a valid business response within the deadline. Either a valid approval or a valid decline counts as handled; timeouts, server errors, or malformed responses count as bad.
- **Latency:** proportion of eligible transactions receiving a final response within 2 seconds.

30-day SLO targets:

| SLI | SLO | Good Event Criteria |
| --- | ---: | --- |
| Availability | 99.9% | Eligible transaction receives a valid business response within deadline |
| Latency | 99% | Eligible transaction receives a final response within 2 seconds |

With 500,000 eligible transactions in the window, the availability error budget is:

\[
500,000 \times (1 - 0.999) = 500
\]

If 350 transactions fail, the team has spent 70% of its availability budget. If error rates surge over the past 10 minutes and remain elevated over a longer window, a burn-rate alert pages on-call.

Upon paging, the responder checks:

1. Is impact global or isolated to one region?
2. Did errors begin after a specific deployment?
3. Do traces place the wait inside the payment API or an external payment provider?
4. Are retries amplifying load or creating duplicate attempts?
5. Does rolling back, shifting traffic, or shedding load reduce impact?

Even if failures originate in an external payment provider, the team still measures user impact at its own API. A “provider is slow” metric explains the cause, while the checkout SLI measures whether users can actually complete transactions.

When error budgets burn fast, teams can defer non-urgent feature releases and prioritize timeouts, circuit breakers, bounded retries, idempotency handling, or fallback providers. Decisions must reflect actual root causes and user impact, not just a budget number alone.

## 10. Workflow for Building SLIs, SLOs, and Alerts

A practical step-by-step workflow:

1. **Identify critical journeys:** select tasks users depend on, such as login, search, or checkout.
2. **Select SLIs:** measure success, latency, correctness, or freshness at appropriate boundaries.
3. **Define events:** specify denominators, good criteria, error criteria, timeouts, retries, and exclusions.
4. **Set SLOs:** choose targets and windows grounded in user expectations, criticality, and real data.
5. **Compute error budgets:** translate allowed failure margins into request counts, transactions, or minutes per SLI.
6. **Design alerts:** use burn rates and user-impact symptoms to separate pages, tickets, and dashboards.
7. **Wire up diagnostics:** link alerts to metrics, logs, traces, dashboards, and runbooks.
8. **Review periodically:** revisit SLIs, SLOs, budget consumption, false alerts, and real incidents.
9. **Update release policies:** use budget status to balance product changes with reliability engineering.

Treat SLOs as living operational agreements. As products evolve, traffic grows, or new journeys become critical, re-evaluate metrics and targets. Never quietly redefine an SLI after numbers turn bad; any change needs clear rationale, versioning, and an effective date.

## 11. Key Points to Remember

An SLI is a service quality measurement, an SLO is a target placed on that measurement over a window, and an SLA is a customer agreement that may carry contractual consequences. An error budget is the allowed degradation margin under the SLO; burn rate measures how fast that budget is being consumed.

Useful alerts tie directly to symptoms and user impact, carry appropriate severity, have clear ownership, and specify actionable steps. CPU, memory, and queue metrics remain crucial for diagnostics, yet should not automatically trigger user-incident pages while the service still meets its targets. Combining SLIs/SLOs, error budgets, telemetry, and response workflows gives teams a clear basis to balance reliability and development velocity.

### Self-Check Questions

1. How does an SLI differ from an SLO and an SLA?
2. Why must good events and denominators be clearly defined when calculating an SLI?
3. How does a ratio-based latency SLI (share of requests below a threshold) differ from p99?
4. With a 99.9% availability SLO, what percentage is the error budget?
5. Why can a request-based error budget differ from a time-based budget?
6. What does a burn rate of 5 mean when the allowed error rate is 0.1%?
7. Why is alerting on user impact usually better than paging solely on high CPU?
8. When should you page, file a ticket, or simply monitor on a dashboard?
9. Why should missing telemetry never be assumed to mean zero errors?
