# Setting Service Level Objectives (SLOs) and Measurement Windows

A service may answer requests successfully most of the time and still disappoint users if the remaining errors cluster on critical flows, peak hours, or major customer segments. Conversely, a high-CPU alert does not necessarily mean users are having trouble. To evaluate reliability in an actionable way, teams must identify which quality aspects matter to users, measure them with consistent data, and set targets over a clearly defined timeframe.

A **Service Level Objective (SLO)** is a quality target for a service within a defined measurement window. SLOs turn reliability expectations into criteria that can be tracked, discussed, and used to make release decisions. In Operational Readiness, SLOs must be defined before handover so teams know what "good enough" operation looks like, when to respond, and who is accountable when targets are threatened.

## 1. Distinguishing SLI, SLO, SLA, and Error Budget

These four concepts are related, yet serve distinct roles:

- **SLI (Service Level Indicator):** a metric measuring an aspect of service quality that users care about, such as request success rate, latency, data freshness, or on-time job completion rate.
- **SLO (Service Level Objective):** a target set for an SLI over a measurement window—for example, at least 99.9% of valid requests succeeding over the trailing 30 days.
- **SLA (Service Level Agreement):** a service agreement or commitment with customers or consumers, which may specify measurement methods, scope, exclusions, and consequences when unmet.
- **Error Budget:** the amount of failure or degradation permitted by the SLO within the measurement window. It expresses the remaining risk allowance when the target does not demand an absolute 100% quality level.

The SLI answers "how is quality measured?", the SLO answers "what quality level is the target?", the SLA answers "what was committed to consumers?", and the Error Budget answers "how much margin remains before breaching the target?".

Do not treat SLOs and SLAs as the same thing. SLOs are typically internal operational targets used to manage reliability proactively. SLAs are commitments with agreed scopes and conditions. An SLO may be stricter than an SLA to create a safety buffer, but this must be designed deliberately and must never be informally interpreted as a contractual obligation.

## 2. Starting from User Experience and Critical Business Flows

An SLO is useful when it reflects what users actually perceive. Start by identifying critical journeys rather than picking a pre-made list of infrastructure metrics.

For example, with an ordering service, users care whether they can create an order, receive confirmation, and look up order status within a reasonable time. CPU, memory, and database connection counts help diagnose causes, but do not by themselves describe whether order creation succeeded.

A process for setting objectives may include:

1. Listing user groups, business workflows, and core journeys supported by the service.
2. Defining what behavior counts as success from the user's perspective.
3. Identifying what causes significant impact: errors, slowness, stale data, backlogged work, or data loss.
4. Choosing appropriate measurement points: client, API gateway, service, queue, or wherever users receive outcomes.
5. Selecting a small number of SLIs representing the most critical quality dimensions.
6. Agreeing on target levels, measurement windows, data sources, and accountable owners.

Not every endpoint or operation needs its own SLO. Group operations that share the same user expectations and criticality. Flows with different impact—such as checkout payments versus viewing low-priority content—may require separate objectives.

## 3. Choosing SLIs Suitable for the Service Type

An SLI must have a concrete measurement definition, including what counts as a good event, a bad event, total eligible events, and measurement scope. Common SLI types:

| Dimension | Example SLI | How Good Events Are Defined |
|---|---|---|
| Availability / Success | Proportion of valid requests completing successfully | Requests handled per API contract without errors attributable to the service |
| Latency | Proportion of requests completing below a time threshold | Valid requests finishing within the set time, e.g., 300 ms |
| Freshness | Proportion of records or results within a staleness limit | Data updated within the allowed lag |
| Processing correctness | Proportion of jobs producing accurate outcomes | Jobs finishing with accurate logic without unintended loss or duplication |
| Timeliness | Proportion of jobs finishing before deadline | Jobs finishing before the committed time |
| Durability / Recovery | Integrity or recoverability verification outcomes | Data meeting defined retention and recovery conditions |

### Event-Ratio-Based SLIs

For synchronous APIs, a common SLI is the request success rate:

\[
\text{SLI}_{success} =
\frac{\text{good requests}}{\text{total valid requests}}
\times 100\%
\]

For example, in a window with 1,000,000 valid requests, 999,200 complete successfully. The success SLI is 99.92%.

Defining "valid requests" and "good requests" is essential. Mixing health checks, bots, internal requests, or test traffic into the same sample can make results unrepresentative of user experience. If dependency failures are excluded, make sure the exclusion does not conceal impact that users still experience.

### Latency SLIs

Do not rely only on average latency because a small group of very slow requests can be hidden. Use percentiles like p95/p99 to observe the distribution tail, or define the SLI as the ratio of requests below a threshold:

\[
\text{SLI}_{latency} =
\frac{\text{requests completed under threshold } T}
{\text{total valid requests}}
\times 100\%
\]

For example, a target may require at least 99% of order creation requests to finish within 500 ms. Ratio-based definitions directly measure the share of requests meeting the threshold. If using p95 or p99, pay attention to how quantiles are calculated and aggregated across instances or regions; never average individual percentiles to infer a system-wide percentile.

### SLIs for Background Processing and Data Flows

For workers or pipelines, message-receipt rates may not reflect quality if work sits in a queue for too long. Consider the age of the oldest message, percentage of jobs finishing before deadline, processing success rate, or data synchronization lag.

For asynchronous work, define measurement start and end points. For instance, a job counts as on time if it finishes within 10 minutes of being accepted into the system. Clarify handling of retries, dead-letter queues, cancellations, and cases where users actively stop processing.

## 4. Writing SLOs as Verifiable Definitions

A complete SLO should include all of the following components:

- **Target subject:** the service, endpoint, journey, user segment, or job type.
- **SLI:** indicator name and measurement formula.
- **Target:** quantitative threshold to achieve.
- **Measurement window:** time span or event set used for evaluation.
- **Data source:** telemetry, logs, traces, business events, or independent measurement system.
- **Scope and exclusions:** environments, traffic types, regions, request classes, or excluded conditions.
- **Owner:** person or team responsible for monitoring, explaining, and acting.
- **Action policy:** what happens when the SLO is threatened or the Error Budget is exhausted.

Example phrasing:

> Over every rolling 30-day window, at least 99.9% of valid production order-creation requests must be processed successfully and return responses conforming to the API contract. The SLI is measured from telemetry at the service entry point, excluding labeled health checks and test requests. The Technical Owner monitors dashboards and alerts; the Business Owner is notified when degradation affects the ordering workflow.

This example still needs to be tailored to the actual system: exact error codes, timeouts, canceled requests, internal traffic, and measurement points. A short but vague SLO leads to differing calculations across dashboards, reports, and ORR decisions.

## 5. Selecting Target Levels Based on Need and Data

A higher target is not always better. Raising an SLO from 99.9% to 99.99% shrinks the permitted error allowance tenfold, potentially demanding greater redundancy, architectural complexity, testing, and operational cost. Targets should reflect the impact of failures on users and the investment the organization is willing to commit to reliability.

Factors to consider:

1. **Business impact:** how many users, transactions, or workflows does one minute of disruption affect?
2. **User expectations:** what wait times, latency, and data freshness do users tolerate?
3. **Contractual or legal requirements:** are there commitments, support hours, or retention requirements to meet?
4. **Baseline data:** what quality level do historical SLIs show, and how does it vary by hour or season?
5. **Technical capability:** how high a target can the current architecture, dependencies, deployment regions, and recovery mechanisms support?
6. **Cost and trade-offs:** how many resources does additional reliability require, and what value does it bring?

If production data is not yet available, set an initial SLO based on testing, staging, load modeling, and business expectations. Explicitly document the confidence level of assumptions, the data collection period, and the review date. Avoid setting falsely precise targets before a measurement baseline exists.

SLOs should be ambitious enough to drive improvement, yet achievable. If a target is repeatedly breached, review the architecture, dependencies, capacity, and measurement method. If a target is consistently exceeded by a wide margin over long periods, it may not reflect real expectations or may be measuring an overly easy path.

## 6. Understanding Error Budgets and How to Calculate Them

The Error Budget is the maximum allowance of bad events corresponding to the target within the measurement window. For an SLO based on good-event ratio:

\[
\text{Error Budget Rate} = 1 - \text{SLO Target}
\]

\[
\text{Allowed Bad Events} =
\text{Total Eligible Events}
\times \text{Error Budget Rate}
\]

For example, with a 99.9% success SLO in a window containing 1,000,000 valid requests:

- The allowed error rate is 0.1%.
- The corresponding maximum number of failed requests is 1,000.
- If there are 800 bad requests, 80% of the Error Budget has been consumed.
- If there are 1,200 bad requests, the SLO has been breached in that window.

For continuous time-based availability targets, the allowed failure rate can be converted into an equivalent outage duration. In a 30-day month, a 99.9% target corresponds to roughly 43.2 minutes of unavailability. This is an illustrative conversion only; it does not replace a request-based SLI definition if the service measures request ratios.

An Error Budget is not a quota that teams are "allowed to spend on errors." It is a risk-management tool: ample remaining budget allows continued experimentation and releases within controlled limits; rapid budget depletion signals a need to prioritize reliability. Budget policies must be agreed upon beforehand rather than improvised after each incident.

## 7. Choosing Measurement Windows

The measurement window defines the data span used to evaluate the SLO. The same SLI and the same target can yield different results under different windows. Therefore, state the window and how it moves explicitly.

### Calendar Window

A calendar window has fixed boundaries, such as a calendar month or a Monday-to-Sunday week. At the end of the period, results are finalized and a new period begins.

Advantages:

- Easy to reconcile with monthly reports, contracts, financial cycles, or operational reviews.
- Easy to summarize Error Budgets per period.
- Suits governance reporting and periodic reviews.

Limitations:

- Incidents near a period boundary can see the budget reset immediately when the new period starts.
- A degradation spanning two periods may be split into two halves.
- Teams may be caught off guard when entering a new period even though the system has not truly stabilized.

### Rolling Window

A rolling window always looks back over a fixed duration from the present moment, such as the trailing 7 or 30 days. Old data gradually exits the window while new data continuously enters.

Advantages:

- Continuously reflects recent status.
- Eliminates sudden budget resets merely because a new month began.
- Useful for alerting and release decisions based on current reliability.

Limitations:

- Results change continuously as events enter and leave the window.
- Reports must clarify the query timestamp and calculation method.
- Can be harder to reconcile directly with calendar-based reporting cycles.

| Criterion | Calendar Window | Rolling Window |
|---|---|---|
| Boundaries | Fixed by week/month/period | Always looking back from current time |
| Periodic reporting | Easy to aggregate | Requires taking a snapshot at reporting time |
| Detecting new degradation | Can be masked/split by period boundaries | Continuously reflected |
| Error Budget | Typically resets at start of period | Changes only as data enters or exits the window |
| Best suited for | Periodic reporting and commitments | Operational monitoring and release decisions |

Many organizations use rolling windows for alerting and operational Error Budget management while generating calendar reports for governance needs. If using both, state the purpose of each clearly and do not compare the two numbers directly as though they shared the same data sample.

## 8. Selecting an Appropriate Window Length

No single window length suits every service. Short windows react quickly to new incidents but fluctuate heavily; long windows are more stable but can smooth over recent issues.

| Reference Window | Practical Value | Considerations |
|---|---|---|
| 5 minutes to 1 hour | Fast anomaly detection, supports alerting | Noisy under low traffic or brief spikes |
| 1 day to 7 days | Observing short-term trends and recent changes | Must account for daily/weekly cycles and seasonality |
| 28 to 30 days | Evaluating reliability targets over operational cycles | Slower to react to fresh incidents |
| 90 days or longer | Long-term trend analysis and governance reviews | Should not be used alone for immediate incident alerting |

For services with very low traffic, percentages over short windows can swing dramatically from just a few requests. Longer windows, minimum event counts, or transaction-level indicators may be needed. When there are too few events to evaluate, dashboards should show "insufficient data" instead of automatically marking the SLO as met.

For services with weekly or seasonal cycles, ensure the window is long enough to cover representative traffic patterns. A 24-hour window might miss issues that occur only on peak days or during reconciliation runs.

## 9. Measurement Windows for Event-Based vs. Time-Based SLIs

Two representations are common:

- **Event-based SLI:** calculates the ratio of good events to total valid events in the window. Suitable for APIs, jobs, messages, and transactions.
- **Time-based SLI:** calculates the proportion of time the service meets availability conditions in the window. Suitable when service health is evaluated continuously by intervals or over time.

The two approaches can produce different results. A low-traffic service might suffer a few minutes of outage that affects only a handful of requests; an event-based SLI reflects the ratio of failed requests. A time-based SLI reflects the outage duration, even if no user sent requests during that interval.

When choosing a method, ask:

- Do users perceive quality per transaction or by continuous accessibility?
- Are reliable events available to measure at the serving point?
- Can the system determine the exact start and end times of a failure state?
- Is segmentation needed by region, tenant, user group, or transaction type?
- Could measurement be skewed by telemetry loss or lost connectivity to the monitoring system?

Do not mix event-based and time-based calculations in the same formula without defining a conversion method. Two separate SLIs may be maintained if both provide necessary perspectives.

## 10. Handling Data Samples, Exclusions, and Missing Telemetry

An SLO is trustworthy only when the team knows exactly which data is counted. Rules must be documented explicitly:

- **Health checks and synthetic traffic:** usually categorized separately to avoid skewing real-experience ratios; however, synthetic checks can serve as a supplementary SLI to detect failures when live traffic is absent.
- **User-canceled requests:** distinguish intentional cancellations from timeouts or errors that cause users to abandon the flow.
- **Dependency errors:** if users cannot complete a journey because of a dependency, the journey SLI should still reflect that impact; separate component SLIs can aid diagnosis.
- **Planned maintenance:** exclude only if explicitly specified by the SLO or SLA definition. Never exclude events retroactively merely to improve scores.
- **Retries:** decide whether to measure per attempt or per logical transaction. To a user, a transaction that ultimately fails after multiple retries is still a failed experience.
- **Internal and test traffic:** label or isolate sources clearly so they do not mix with production user traffic.
- **Telemetry loss:** never automatically count intervals with missing data as successful. Establish dedicated alerts on the observability pipeline and rules for marking SLIs unknown.

If the denominator is zero, the ratio must not default to 100%. Display a "no events" or "insufficient data" state. If request volume is very small, require a minimum sample threshold or pair with synthetic monitoring.

Filtering rules must remain stable over time. Changing an SLI query can alter historical results; when updating definitions, record the version, effective timestamp, and impact on before/after comparisons.

## 11. Tracking Error Budget and Burn Rate

Knowing how much budget remains is not enough to react effectively. Teams need to know how fast the budget is being consumed (**burn rate**) to distinguish an active major incident from minor errors accumulating over a long period.

Burn rate is generally calculated as:

\[
\text{Burn Rate} =
\frac{\text{observed bad event rate}}
{\text{allowed bad event rate per SLO}}
\]

If the success target is 99.9%, the allowed error rate is 0.1%. If the observed error rate in a window is 1%, the burn rate is 10. At that pace, the entire long-window budget will be consumed ten times faster than the permitted rate.

Burn-rate alerts typically combine short and long windows:

- A short window detects an incident happening right now.
- A long window confirms consumption is significant enough to page on-call.
- Combining both avoids paging on brief noise bursts or isolated errors.

Some SRE models use burn-rate thresholds such as 14.4x over 1-hour and 5-minute windows, or 6x over 6-hour and 30-minute windows. These are reference starting points only; adjust them to the SLO window length, criticality, traffic volume, and required response time of the organization.

Do not use a single burn-rate alert rule for every SLO. A critical transactional service may require faster detection than an internal batch reporting system. Alerts must lead to concrete actions: investigation, load shedding, disabling features, halting rollouts, or escalation.

## 12. From SLOs to Release Policies

SLOs and Error Budgets provide a basis for balancing change velocity against reliability. An operational policy might state:

- When sufficient budget remains and there are no degradation signals, continue releasing per standard process.
- When burn rate rises or budget drops rapidly, increase monitoring, inspect recent changes, and prioritize remediation.
- When budget is exhausted, pause non-essential changes per agreed policy; allow only changes needed to restore reliability or reduce risk.
- Any exception requires an authorized approver, rationale, scope, mitigations, and review deadline.

This is a reference policy. Teams must agree on who holds authority to halt rollouts, who approves exceptions, and how to handle shared Error Budgets across multiple services or shared platform dependencies.

Error Budgets should never turn into an inter-team competition or a tool to punish individuals. Their purpose is to provide a signal that helps the organization prioritize work based on risk and data.

## 13. Example: Setting SLOs for an Ordering API

Suppose an ordering API serves production transactions. The team identifies two critical journeys: creating an order and looking up status. Users need order creation to succeed and respond quickly; status lookup can tolerate slightly higher latency.

An initial set of SLOs can be described as follows:

| Journey | SLI | Sample Target | Window |
|---|---|---|---|
| Order creation | Ratio of valid requests completing successfully | 99.9% | 30-day rolling |
| Order creation | Ratio of requests completing within 500 ms | 99% | 30-day rolling |
| Status lookup | Ratio of valid requests completing successfully | 99.5% | 30-day rolling |
| Background status sync | Ratio of orders updated within 2 minutes | 99% | 7-day rolling |

These figures are illustrative examples of how to structure SLOs. The team must validate them against load data, business expectations, architecture, and current commitments before applying them.

With a 99.9% order creation SLO, if there are 500,000 valid requests in the window, the corresponding Error Budget is 500 bad requests. Dashboards should display total valid requests, good requests, bad requests, SLI percentage, consumed budget, and burn rate. When errors spike after a deployment, alerts should route on-call engineers to dashboards and runbooks to inspect version, dependencies, database pools, and payment status.

For background sync, the denominator should be orders eligible for synchronization in the period. An order not yet scheduled for sync or canceled per business logic should not count as a late job. The team must define time sources, deadlines, and handling of late or duplicate events.

## 14. Integrating SLOs into the Service Profile and Operational Readiness Review

SLOs must be linked to the service profile so the receiving team knows which objectives apply and where to find measurement sources. The profile should reference:

- SLI/SLO names and definition versions.
- Protected business flows or user groups.
- Targets and measurement windows.
- Dashboards, queries, or calculation documentation.
- Monitoring owner and escalation contacts.
- Error Budget policy and release rules.
- Effective date, last review date, and re-evaluation triggers.

In ORR, reviewers should ask for evidence rather than simply asking "do you have an SLO?":

| Review Question | Verifiable Evidence |
|---|---|
| Do SLOs reflect critical user journeys? | Mapping from business flows to SLIs and good-event definitions |
| Are SLI formulas clear and consistent? | Queries, metric definitions, filtering rules, and calculation examples |
| Are measurement windows suited to traffic and business cycles? | Traffic analysis, seasonality, and window comparisons |
| Is the data sufficiently trustworthy? | Dashboards, telemetry pipeline checks, reconciliation against event sources |
| Are alerts configured when SLOs are threatened? | Alert rules, burn-rate policies, and notification test results |
| Who acts when the Error Budget runs out? | Release policy, owners, and decision authority |
| Are targets reviewed regularly? | Review schedule, change history, and action items |

If insufficient data exists to set stable SLOs, temporary targets and a baseline-measurement plan may be recorded. The ORR must note this limitation, the accountable owner, and the review date. An SLO without a working data source must not be treated as complete readiness evidence.

## 15. Reviewing and Changing SLOs Under Control

SLOs are not permanently fixed numbers. Targets may need adjustment when user behavior, load, architecture, dependencies, criticality, or service commitments change.

Review SLOs when:

- Major changes occur in user journeys or service capabilities.
- Traffic grows, drops, or shifts distribution significantly.
- Critical dependencies are added or replaced.
- SLIs repeatedly miss targets or consistently remain far above target across multiple windows.
- Errors are discovered in formulas, denominators, filters, or telemetry pipelines.
- Customer commitments or business requirements change.
- Incidents show that current targets fail to reflect actual impact.

Every change must record the rationale, approver, effective date, and impact on historical data. Do not silently tweak queries to boost SLO attainment percentages. When fixing measurement bugs, preserve traceability and explain which historical data was recalculated.

A review cadence may include monthly SLI/SLO reviews, post-major-incident Error Budget reviews, and comprehensive quarterly reviews. Actual frequency should align with service criticality and rate of change.

## 16. Common Pitfalls

- **Setting 100% targets for every metric:** absolute targets are usually unrealistic and can lead to disproportionate costs. Determine acceptable failure levels based on actual needs.
- **Using infrastructure metrics as the only SLIs:** low CPU does not prove user journeys succeed. Measure user outcomes and use infrastructure metrics for diagnostics.
- **Not defining the denominator:** without clarity on which requests are counted, different teams will produce different results.
- **Using average latency only:** averages mask very slow requests; inspect distributions and threshold compliance ratios.
- **Choosing too short a window:** low event counts cause sharp percentage swings and noisy alerts.
- **Choosing too long a window for alerting:** new failures can be buried under good historical data.
- **Assuming missing telemetry means success:** loss of observability must be recognized as a measurement problem.
- **Excluding errors after the fact:** exclusions must be defined upfront, justified, and applied consistently.
- **Failing to connect SLOs to actions:** targets without owners, alerts, and Error Budget policies merely create more dashboards.
- **Changing targets to make reports look good:** definition changes require versioning, rationale, and traceability.

## 17. Pre-Production SLO Setup Checklist

1. Critical user journeys and business flows have been identified.
2. Each SLI has clear definitions of good events, bad events, denominators, and measurement points.
3. Targets are grounded in business impact, data, capacity, and user expectations.
4. Measurement windows clearly state calendar vs. rolling, length, and time zone or boundary rules.
5. Filtering rules for traffic, retries, cancellations, maintenance, and missing telemetry are agreed.
6. Dashboards show SLIs, targets, Error Budgets, and consumption trends.
7. Alerts have appropriate thresholds, windows, owners, and response guides.
8. Policies for low or exhausted Error Budgets are approved.
9. Business Owners and Technical Owners understand the targets, scopes, and their responsibilities.
10. A review schedule, definition versioning, and SLO change process are in place.

Well-crafted SLOs establish a clear operational agreement between user expectations and service capabilities. When SLIs measure quality accurately, measurement windows fit, and Error Budgets tie directly to concrete actions, teams can assess reliability with data, prioritize work sensibly, and make grounded deployment decisions in Operational Readiness Reviews.
