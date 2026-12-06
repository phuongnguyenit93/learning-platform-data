# Choosing Appropriate SLIs and SLOs for Alerting

An SLO-based alert must answer two questions: how far the service quality experienced by users is deviating from the target, and whether the rate of degradation requires immediate intervention from the on-call team. To answer accurately, you must first select a Service Level Indicator (SLI) that reflects the outcome users care about, set a grounded Service Level Objective (SLO), and then use error budget consumption to decide when to alert.

In `DEVOPS_ALERTING_STRATEGY`, SLIs and SLOs are the foundation for designing actionable alerts based on service health and user impact. A single infrastructure metric can help identify a root cause, but it cannot by itself prove that a service is meeting its commitments. This lesson focuses on how to select measurements, define denominators, set targets, and turn targets into alerts suited for the on-call team.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish between metrics, SLIs, SLOs, SLAs, and error budgets.
- Select SLIs based on user journeys and outcomes that matter to users.
- Consistently define good events, bad events, denominators, and exclusions.
- Choose SLO targets and evaluation windows based on data, user expectations, and operational capacity.
- Calculate error budgets and burn rates to recognize how fast the error budget is being consumed.
- Design fast-burn and slow-burn alerts using multi-length windows and link alerts to concrete actions.

## 1. Distinguishing Metrics, SLIs, SLOs, SLAs, and Error Budgets

These terms are related to one another, but each serves a distinct role.

| Concept | Meaning | Example |
|---|---|---|
| Metric | A collected technical or business measurement | CPU, request count, query duration, order count |
| SLI (Service Level Indicator) | A quantitative measure of the service quality received by users | Ratio of valid checkouts completed within the latency limit |
| SLO (Service Level Objective) | A target to achieve for an SLI over a defined window | 99.9% of valid checkouts succeed over 30 days |
| SLA (Service Level Agreement) | An agreement with customers on service levels and consequences if missed | Availability commitment with service credit clauses |
| Error budget | The portion of quality allowed to miss the target within the SLO window | For a 99.9% SLO, the bad-event budget is 0.1% |

Metrics are raw ingredients. An SLI is the interpretation of metrics into service quality. An SLO is the target for an SLI. An SLA may use an SLO as input, but it is usually a formal agreement with its own scope, measurement method, and contractual consequences. Do not assume every internal SLO is an SLA.

For an event-ratio SLO, the error budget is the allowed fraction of non-good events:

\[
\text{Error budget fraction} = 1 - \text{SLO target}
\]

For example, a 99.9% SLO allows 0.1% of valid events to miss the good condition within the window. If there are 1,000,000 valid events, the corresponding budget is 1,000 bad events. For a time-based availability SLO, 99.9% over 30 days equals roughly 43.2 minutes of unavailability, if the measurement is genuinely time-based. Do not convert an event-based error budget into minutes when the SLI is not a time-based measurement.

An error budget is a tool for managing risk and rate of change. When the budget is being consumed rapidly, the organization can prioritize reliability, slow down risky releases, or allocate time to address root causes. How this policy is applied must be agreed upon between product owners and engineering teams.

## 2. Starting from User Journeys and Outcomes

### Choosing What Users Need to Accomplish

A good SLI describes an outcome that users or consumers care about. Before selecting a metric, state the journey and success condition in business terms.

Example for a checkout service:

- Journey: validate cart, reserve inventory, confirm payment, record order, and return result.
- Core outcome: a valid order is recorded exactly once with a consistent state.
- Supporting outcome: a confirmation email is sent after the order has been recorded.

If you only measure HTTP 200 counts, the system might report healthy even when orders are not saved or payment states are inconsistent. If you only measure CPU, the system might look unhealthy even when users still complete transactions within the SLO. Choose a measurement point as close to the actual outcome as possible, backed by reliable evidence.

### Common SLI Categories

| Quality Category | Question from the User's Perspective | Example SLI |
|---|---|---|
| Availability | Does a valid operation complete? | Ratio of valid requests ending in success |
| Latency | Does the result arrive fast enough? | Ratio of transactions completing below a time threshold |
| Correctness | Is the result or data accurate? | Ratio of transactions with consistent state and no duplicate writes |
| Freshness | Is the data recent enough to use? | Ratio of records updated within the deadline |
| Durability | Is confirmed data preserved? | Ratio of confirmed writes still intact after recovery |
| Throughput / Processing Capacity | Is work processed before the deadline? | Ratio of jobs completing before the deadline |

Not every service needs an SLI for every category. Pick a small set representing the most important outcomes. An SLI that is hard to interpret or disconnected from operational action increases complexity without improving decisions.

## 3. Designing SLI Measurements with Clear Denominators

### Good-Event Ratio SLIs

For many services, a simple and verifiable approach is counting good events over total valid (eligible) events:

\[
\text{SLI} = \frac{\text{Number of good events}}{\text{Total number of valid events}} \times 100\%
\]

Example: out of 10,000 valid login attempts, 9,990 successfully create a session and access protected resources. The availability SLI is 99.9%.

Defining valid events is critical. For a login API, user-entered invalid credentials may be excluded if the goal is solely to measure the ability to serve valid requests. However, authentication failures caused by database timeouts or internal errors must not be excluded just because they occur during credential verification. Those errors are service failures.

Define clearly:

- Which event starts a measurement?
- Which events count as successful?
- Which events count as failed?
- Which cases are excluded and why?
- Is the counting unit a request, a logical transaction, a user, or a job?
- Are retries counted as multiple attempts or as one final outcome of the same transaction?
- Which data source provides the denominator, and can it be reconciled?

For operations with retries, counting every attempt can make the ratio look worse or better depending on how retries are implemented. If users care about the final outcome of a transaction, consider measuring by logical transaction and also recording total completion time. If each attempt consumes resources or introduces separate risks, you may need an additional operational SLI for retry rate.

### Threshold-Based Latency SLIs

Average latency can hide a group of very slow requests. For SLOs, it is usually more useful to measure the ratio of events completing below an agreed threshold:

\[
\text{Latency SLI} = \frac{\text{Number of events completed within threshold}}{\text{Total number of valid events}} \times 100\%
\]

Example: 99% of valid searches must return results within 500 ms. Disconnected or timed-out events must be defined as bad; do not drop them from the denominator just because they lack a complete response time.

Histograms can be used to measure latency distribution and compute the ratio of requests below the threshold. You must understand how buckets are configured and ensure a bucket matches the SLO threshold. Percentiles like p95 or p99 are useful for investigation, but a target such as "p99 under 500 ms" does not map directly to a good-event ratio without defining the calculation method and window. Choose an SLI form that the team can explain, verify, and alert on consistently.

### Time-Based vs. Event-Based SLIs

- **Time-based SLI:** divides the window into good or bad time intervals, such as whether an endpoint is available in each minute.
- **Event-based SLI:** evaluates each request, transaction, or job, such as whether a checkout completes on time.

Time-based SLIs suit services with continuous availability requirements or periods without user traffic. Event-based SLIs accurately reflect the quality of individual operations and can distinguish operation types. For low-traffic services, event-based SLIs can fluctuate heavily due to small denominators; in those cases, consider synthetic checks, longer windows, or a supplementary time-based SLI.

Do not use time-based measurements to hide an incident that only affects a subset of transactions. Likewise, do not use a request ratio when there are zero requests and interpret "no errors" as 100% availability. When there is no data or no denominator, that state must be represented separately.

### Choosing Data Sources and Ensuring Integrity

Data sources for SLIs can include application metrics, business events, synthetic results, RUM, or reconciliation data. Prioritize sources that reflect the true endpoint of the journey. For critical transactions, you may need to reconcile counts across multiple steps to detect cases where an API returns success even though the final state was not recorded.

Check for the following issues:

- Are events lost, duplicated, or arriving late?
- Are clocks and timestamps consistent?
- Do all instances share the same definition and emit metrics consistently?
- Are classification labels stable across versions?
- Are any user groups, regions, or operation types being missed?
- Does data sampling make the denominator unrepresentative?
- Can the telemetry pipeline self-report when it stops receiving data?

If SLI data is unreliable, burn-rate alerts are also unreliable. Therefore, measurement source quality and collection health must be monitored as part of the alerting system.

## 4. Choosing Grounded SLO Targets

### SLOs Should Reflect Expectations and Service Capability

An SLO target set too low may allow the service to degrade frequently without producing actionable signals. A target set too high may force the team to pursue reliability more expensive than users need, or continuously burn budget without a feasible improvement plan.

To choose an SLO, combine:

1. **User expectations:** what wait times and disruption levels are still acceptable?
2. **Journey criticality:** login, payment, or notification emails carry different consequences.
3. **Historical data:** current quality, hourly/daily variations, past incidents, and trends.
4. **Technical capability:** architecture, dependencies, deployment regions, resilience, and cost.
5. **Product or contractual commitments:** requirements agreed upon with customers and stakeholders.
6. **Actionability:** can the team measure, improve, and take ownership of that target?

Do not pick a target simply by taking the best historical number or copying another service's SLO. A target must be an owned decision, explained and revisited when expectations or architecture change.

### Choosing the SLO Window

SLOs commonly use 7-day, 28-day, or 30-day windows, depending on governance goals and operational practices. Short windows react quickly to changes but are sensitive to variance and may lack sufficient samples. Long windows are more stable and suit tracking overall reliability, but can mask recent incidents if you only look at the end-of-window compliance rate.

Two common approaches:

- **Rolling window:** a continuously sliding window, such as the last 30 days. Suitable for alerting and continuous tracking because it updates every day.
- **Calendar window:** a fixed weekly or monthly window. Useful for periodic reporting and reconciliation, though period boundaries can cause abrupt metric shifts.

You can use multiple windows for different purposes: short windows to detect abnormal budget consumption rates and long windows to determine overall impact. Specify the time zone, start/end boundaries, and how late-arriving data is handled.

### SLOs Should Have Clear Owners and Scope

An SLO must specify the service, journey, event group, SLI, target, window, data source, exclusions, and owner. If different regions or segments have different quality levels, decide whether separate SLOs or a composite SLO is needed. Splitting into too many small SLOs increases maintenance overhead and can create duplicate alerts; aggregating too broadly can hide a specific group of impacted users.

Example SLO description:

> Over every rolling 30-day window, at least 99.9% of valid checkouts must be recorded successfully with consistent order and payment states.

The detailed specification must indicate how valid checkouts are identified, what constitutes a consistent state, how cancellations are handled, and what the authoritative event source is.

## 5. Error Budgets and Burn Rates

### Calculating the Error Budget

For a 99.9% SLO, the error budget fraction is:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

If there are 2,000,000 valid events in the window, the error budget is 2,000 bad events. Once 500 bad events have been recorded, 25% of the budget has been consumed. If quality continues to degrade, the team may need to act before the budget runs out.

### Burn Rate Indicates How Fast the Budget Is Consumed

Burn rate compares the observed bad-event ratio against the maximum bad-event ratio allowed by the SLO:

\[
\text{Burn rate} = \frac{\text{Observed bad-event ratio}}{1 - \text{SLO target}}
\]

With a 99.9% SLO, the allowed bad ratio is 0.1%. If the observed bad ratio is 1.44%, the burn rate is 14.4x. If that rate persists, the budget will be exhausted 14.4 times faster than a steady burn rate across the entire SLO window.

Burn rate does not tell you the root cause. It only indicates whether quality is consuming the budget quickly or slowly. Dashboards, traces, logs, and dependency signals are still required for investigation.

### Estimating Budget Consumed

Given an SLO window of length (W), an observation interval of length (t), and a burn rate (r), the fraction of budget consumed is approximately:

\[
\text{Budget consumed fraction} = r \times \frac{t}{W}
\]

For example, for a 30-day SLO, a 14.4x burn rate sustained for 1 hour consumes approximately:

\[
14.4 \times \frac{1}{720} = 0.02 = 2\%
\]

That is 2% of the entire 30-day window's budget. If that rate continues, the budget will be exhausted very quickly; therefore, this is typically a signal requiring immediate on-call review. The calculation assumes the bad ratio and traffic are sufficiently representative during the observation interval.

## 6. Turning SLOs into Actionable Alerts

### Do Not Alert Only When the Current SLO Rate Drops Below Target

A 30-day SLO can still read 99.9% even after the service just suffered a severe 20-minute outage. If you only alert when the aggregate end-of-window ratio drops below 99.9%, the alert may arrive too late. Conversely, a brief spike can swing the ratio in a tiny window wildly without posing a significant threat to the long-term budget.

Burn rate helps detect abnormal budget consumption speeds. You need to combine a long window to confirm the trend and a short window to ensure the incident is still ongoing.

### Multi-Window, Multi-Burn-Rate Alerting

A commonly used design pattern is **multi-window, multi-burn-rate alerting**. Each alert tier checks simultaneously:

- A longer window to confirm significant budget is being consumed.
- A shorter window to confirm the incident is still active.
- A burn-rate threshold aligned with the portion of budget acceptable to lose before acting.

Reference example for a 30-day SLO:

| Alert Goal | Long and Short Windows | Illustrative Burn Rate | Budget Consumed if Sustained Over Long Window | Reference Response |
|---|---|---:|---:|---|
| Fast burn | 1 hour and 5 minutes | 14.4x | About 2% | Page on-call, check impact immediately |
| Significant burn | 6 hours and 30 minutes | 6x | About 5% | Page or urgent notification per service policy |
| Slow but sustained burn | 1 day and 2 hours | 3x | About 10% | Create high-priority alert, investigate within defined SLA |

These thresholds are common illustrative examples showing how to derive numbers from the budget you are willing to consume. They are not mandatory settings. Adjust them based on SLO period, traffic, detection latency, criticality, and team response capacity. For SLOs other than 30 days, recalculate window ratios and budget consumption accordingly.

### Choosing Response Levels

- **Page:** high burn rate, ongoing incident that could consume a significant portion of the error budget in a short time. Requires immediate on-call intervention.
- **Ticket or priority alert:** lower but sustained burn rate that risks exhausting the budget within the period. Assign a clear owner and deadline.
- **Dashboard or report:** track normal consumption, seasonal variations, or a stable SLO. No need to wake an on-call engineer.

An SLO alert should include the SLI/SLO name, measurement windows, burn rate, portion of budget consumed, impact severity, dashboard, and runbook. Recipients need to know why they were called and what first step to take.

## 7. Prometheus Example: Measuring Bad-Event Ratio and Burn Rate

Suppose the application emits a counter `checkout_sli_events_total` with label `outcome="good"` or `outcome="bad"`. Each valid logical transaction is recorded only once upon reaching its final outcome. The example below illustrates calculating the bad-event ratio over a 5-minute window:

```promql
sum(rate(checkout_sli_events_total{outcome="bad"}[5m]))
/
sum(rate(checkout_sli_events_total[5m]))
```

With a 99.9% SLO, the allowed error ratio is 0.001. The burn rate over a 5-minute window can be computed as:

```promql
(
  sum(rate(checkout_sli_events_total{outcome="bad"}[5m]))
  /
  sum(rate(checkout_sli_events_total[5m]))
)
/ 0.001
```

Illustrative fast-burn rule using both 1-hour and 5-minute windows:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutSLOBudgetFastBurn
        expr: |
          (
            sum(rate(checkout_sli_events_total{outcome="bad"}[1h]))
            /
            sum(rate(checkout_sli_events_total[1h]))
          ) / 0.001 > 14.4
          and
          (
            sum(rate(checkout_sli_events_total{outcome="bad"}[5m]))
            /
            sum(rate(checkout_sli_events_total[5m]))
          ) / 0.001 > 14.4
        for: 2m
        labels:
          severity: page
          service: checkout
          slo: checkout-availability
        annotations:
          summary: "Checkout is burning error budget very rapidly"
          description: "Check bad transaction ratio, blast radius, and the checkout runbook."
```

In this example, `0.001` is the error budget fraction for a 99.9% SLO. Both the 1-hour and 5-minute windows must exceed the threshold to reduce alerts caused by very short spikes. `for: 2m` adds an extra stabilization layer; this duration must be factored into your detection budget and should not be added mechanically if it slows down response.

These expressions are illustrative. In production, handle cases where the denominator is 0 or data is missing, segment appropriately by service/operation, and verify that the metric counts valid events exactly once. If the metric does not have an `outcome="bad"` series when there are no errors, design the query so that an absent series does not produce incorrect results. Separate rules are needed to detect missing telemetry and targets that are no longer being scraped.

## 8. Examples of Selecting SLIs and SLOs for Three Service Types

### Checkout API

| Component | Design |
|---|---|
| User outcome | Valid orders are recorded exactly once with consistent state |
| Availability SLI | Ratio of valid checkout transactions recorded successfully |
| Latency SLI | Ratio of transactions completed within the agreed time limit |
| Illustrative SLO | 99.9% of valid transactions succeed over a rolling 30-day window |
| Alerting | High burn rate on availability or latency SLI; page when budget consumption speed is high enough |

### Data Synchronization Pipeline

| Component | Design |
|---|---|
| User outcome | Source data is reflected at the destination before the business deadline |
| SLI | Ratio of batches or records synchronized within the freshness limit |
| Illustrative SLO | 99% of critical data batches complete before deadline over 7 days |
| Alerting | Rising late-batch ratio and data age; prioritize alerting when data exceeds usability deadline |

### Notification Service

| Component | Design |
|---|---|
| User outcome | Critical notifications are accepted by the provider or reach the destination within the committed time |
| SLI | Ratio of valid notifications successfully handed off within the time limit |
| Illustrative SLO | 99% of critical notifications handed off within 5 minutes over a 30-day window |
| Alerting | Rising burn rate, oldest message age exceeding threshold, or sustained dead-letter queue growth |

The targets in these tables are only for illustrating the thought process. Real SLOs must be validated with product owners and operational data. Do not apply the same percentage across checkout, data sync, and notifications if the consequences of delay or failure differ.

## 9. Common Mistakes

- **Using infrastructure metrics as the sole SLI:** low CPU does not prove users are completing transactions. Measure outcomes at the service boundary.
- **Not defining the denominator:** error ratios can shift just because requests or retries are counted differently. Clearly document valid events and counting units.
- **Excluding service errors:** dropping timeouts or dependency failures from the denominator artificially inflates the SLI. Exclude only agreed-upon out-of-scope cases.
- **Using averages for latency:** averages hide the distribution tail. Choose a completion-under-threshold ratio or a precisely defined percentile measurement.
- **Picking SLOs for nice round numbers:** targets without historical grounding or user expectation backing are hard to operate. Tie targets to data and owners.
- **Alerting right when the end-of-period SLO breaches:** this can detect issues too late. Track burn rates across multiple windows to catch budget consumption speed.
- **Using only a short window:** ratios swing wildly with small samples. Combine a long window to confirm the trend and a short window to confirm the incident is ongoing.
- **Ignoring no-data:** zero samples does not mean zero errors. Monitor pipeline health and denominator status.
- **Failing to link alerts to actions:** on-call engineers see a burn rate but do not know where to look. Include dashboards, runbooks, owning teams, and escalation criteria.

## 10. Process for Selecting SLIs, SLOs, and Alerts

For a new service or an SLO needing redesign, follow this order:

1. Select a critical journey and describe the outcome users need.
2. Define valid events, good events, bad events, and exclusions.
3. Choose measurement methods and data sources; verify reconcilability, completeness, and telemetry latency.
4. Define the SLO, window, and owner with stakeholders.
5. Calculate the error budget and check historical consumption.
6. Select burn rates and long/short window pairs based on acceptable budget loss before intervention.
7. Tier pages, tickets, and dashboards; bind each alert to a recipient and action.
8. Drill short spikes, sustained incidents, low traffic, missing data, and recovery.
9. Review false positives, missed incidents, detection latency, and actionability after each period.

## 11. Practice Exercise

Pick a service you know well, such as login, checkout, data sync, or notifications. Create a brief SLI/SLO design:

1. Write one sentence describing the most important outcome for users.
2. Define valid events, good events, and bad events. Specify how retries, timeouts, and missing data are handled.
3. Choose one availability or correctness SLI and one latency or freshness SLI. Note data sources and denominators.
4. Propose an SLO and window; justify it with historical data and user expectations.
5. Calculate the error budget fraction and an example count of allowed bad events in one window.
6. Choose one fast-burn scenario and one slow-burn scenario. Calculate the budget consumed and propose paging or ticketing.
7. Write an alert payload containing SLO name, burn rate, windows, impact, owning team, dashboard, and runbook.

Have someone else check whether they can recompute the SLI from your definition, know which cases count as failures, and understand why the alert should fire at that level. If two people produce different results, the SLI definition or window is not clear enough.

## Template for Documenting SLIs and SLOs

The YAML template below is for discussing and managing definitions. It is not a mandatory configuration schema for a specific monitoring platform.

```yaml
service: checkout
owner_team: commerce

slo:
  name: checkout-availability
  journey: place_order
  window: rolling_30d
  target: 0.999
  sli:
    type: event_ratio
    good_event: valid transaction recorded exactly once
    bad_event: valid transaction failed or in inconsistent state
    denominator: total valid checkout transactions with final outcome
    source: checkout_sli_events_total
    exclusions:
      - invalid requests rejected per API contract
  alerting:
    fast_burn:
      burn_rate: 14.4
      long_window: 1h
      short_window: 5m
      response: page
    slow_burn:
      burn_rate: 3
      long_window: 1d
      short_window: 2h
      response: ticket_priority_high
    runbook: runbook-checkout
```

When putting the template into operation, verify metric sources, event emission, and exclusions with the service owner. SLO targets and alert thresholds must be revisited whenever journeys, traffic, architecture, or user expectations change.
