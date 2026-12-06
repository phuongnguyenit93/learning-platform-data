# Mapping Incidents Against SLOs and Error Budget Burn

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish SLI, SLO, SLA, error budget, burn rate, and incident severity.
- Select SLIs that accurately reflect user experience or service business outcomes.
- Define good events, bad events, eligible events, measurement windows, and data sources for each SLO.
- Calculate error budgets from SLO targets, eligible event volume, and commitment periods.
- Calculate burn rate and estimate budget consumption rate over an observation window.
- Read multi-window burn-rate alerts and distinguish sudden spikes from sustained degradation.
- Correlate timelines, impact scope, and budget consumption during an incident without over-inferring causality.
- Distinguish incident severity from burn rate or remaining budget.
- Handle multiple SLOs, cohorts, low traffic, delayed data, maintenance, and shared dependencies.
- Use SLOs/error budgets to prioritize mitigation, release decisions, and policy-driven reliability reviews.
- Document assumptions, data quality, measurement scope, and conclusion limits.
- Produce post-incident reports with numbers, decision points, residual risk, and verifiable actions.

This lesson belongs to the **Operational Metrics** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact severity classification, and Incident Command organization through investigation, mitigation, and recovery verification**, while developing **emergency communication, blameless postmortems, runbook improvement, and response drills**. This lesson helps responders place incident impact in the context of committed reliability targets, recognize how quickly error budgets are burning, and use that data to support decisions.

> **Principle:** SLOs describe the reliability target over a period; error budgets express the allowable unreliability within that period; burn rate indicates how fast that budget is being spent. These metrics inform incident decisions, yet never replace user impact assessment, severity policies, data/security risk evaluation, or Incident Command authority.

## 1. Why Map Incidents Against SLOs?

An incident may end in minutes yet burn a large share of the month's error budget. Conversely, a noisy technical alert may not affect the committed SLI at all. Looking only at alert counts, CPU, pod restarts, or bridge duration does not reveal true reliability impact.

Mapping incidents to SLOs answers:

- Which user journeys degraded?
- Which SLIs were affected and by how much?
- When did the incident start and end according to measured data?
- How much error budget was consumed in the SLO window?
- Is current burn rate elevated above baseline?
- Did the incident affect one cohort, one region, or the entire service?
- Which mitigation cuts budget burn fastest?
- Is the service nearing a policy threshold restricting releases?
- Is telemetry reliable enough to support conclusions?

SLOs create a shared language across engineering, operations, and business: instead of debating "the system feels slow", teams state "checkout success in cohort X fell below the SLO threshold in the current window". Numbers still require explanation of scope and telemetry quality.

## 2. Distinguishing SLI, SLO, SLA, and Error Budget

| Concept | Meaning | Example |
| --- | --- | --- |
| **SLI** | Indicator measuring one aspect of service experience or outcome | Request success ratio, latency, freshness |
| **SLO** | Target for an SLI over a time window | 99.9% of eligible requests succeed over 30 days |
| **SLA** | Contractual commitment with customers/partners carrying remedies | Availability commitment with service credits |
| **Error budget** | Allowable failure margin below SLO in the window | 0.1% of eligible requests may fail at 99.9% SLO |
| **Burn rate** | Speed of error budget consumption relative to sustainable average pace | 10x means consuming budget 10 times faster than steady pace |
| **Incident severity** | Severity tier based on impact and response policy | Sev1/Sev2 per internal rules |

SLI is the measurement; SLO is the goal; SLA is the contractual commitment; error budget represents allowable unreliability. Never use these terms interchangeably.

SLOs may be stricter than SLAs. An organization might set an internal 99.95% SLO as a buffer ahead of a 99.9% SLA, though exact levels stem from service requirements and governance decisions.

## 3. SLOs Must Reflect Service and User Journeys

Good SLOs start by asking what users need the service to accomplish. For a payment platform:

- Users can log in.
- Payment intents can be created.
- Transactions can be confirmed.
- Transaction state updates consistently.
- APIs respond within acceptable latency.
- Outcomes are neither lost nor duplicated.

One service may hold multiple SLOs for different capabilities. Health-endpoint availability does not prove the payment journey works. An API can return HTTP 200 with wrong business results; a transaction can time out on the client even though the backend committed.

Map critical journeys to their dependencies and place SLIs where user outcomes are captured. Internal metrics remain useful for debugging, while SLOs should anchor to meaningful experiences or outcomes.

## 4. Choosing Appropriate SLI Categories

Common SLI types:

| SLI Category | Measurement | Example |
| --- | --- | --- |
| Availability | Good events / eligible events | Eligible requests returning successful outcome |
| Latency | Good events under threshold / eligible events | 99% of requests finish under 300 ms |
| Correctness | Correct outcomes / eligible operations | Transactions preserve invariants |
| Freshness | Fresh records / eligible records or intervals | Feed updated within 5 minutes |
| Durability | Intact data / protected data | Stored objects read back intact |
| Throughput/capacity | Valid demand handled / arriving demand | Queue processes at required rate |
| Completion | Workflows finished properly / eligible workflows | Jobs complete before deadline |

Do not collapse distinct failure modes and impacts into one SLI. Availability and correctness typically warrant separate SLOs.

## 5. Defining Good Events and Eligible Events

For event-based SLIs, define both numerator and denominator.

- **Eligible event:** event within measured scope.
- **Good event:** eligible event meeting quality criteria.
- **Bad event:** eligible event failing quality criteria.

Availability SLO example:

- Eligible: user requests to checkout endpoint, excluding approved internal health probes.
- Good: requests processed successfully per business contract.
- Bad: timeouts, server errors, or invalid results per SLI rules.

Formulas:

\[
SLI = \frac{\text{Good events}}{\text{Eligible events}}
\]

\[
Error\ ratio = \frac{\text{Bad events}}{\text{Eligible events}} = 1 - SLI
\]

Exclusion rules must be stable and public. Never exclude failing requests post-incident just to polish SLO numbers. Decide which traffic falls outside scope—and how to filter it—in advance.

## 6. Defining SLO Windows

SLOs typically use one of two window styles:

- **Rolling window:** continuously looks back over the trailing span, e.g., rolling 30 days.
- **Calendar window:** resets on fixed periods, e.g., calendar month or quarter.

Rolling windows reflect current continuous health; calendar windows align with periodic reporting or contracts. The two can disagree across period boundaries.

Specify:

- Window duration.
- Timezone and boundary handling.
- Event time vs. ingestion time.
- Late-arriving data rules.
- Handling of missing telemetry.
- Pre-approved exclusions.
- Behavior for new services or ultra-low traffic.

Never compare two burn-rate dashboards if they use different windows, denominators, or exclusion rules.

## 7. Calculating Error Budget

For an event-based SLO:

\[
Allowed\ error\ ratio = 1 - SLO
\]

\[
Error\ budget = Eligible\ events \times Allowed\ error\ ratio
\]

If availability SLO is 99.9%, allowed error ratio is 0.1%.

With 10,000,000 eligible requests in the SLO window:

- Allowed error ratio = 0.001.
- Error budget = 10,000 bad requests.
- If 6,000 bad requests occurred, 60% of budget is consumed.
- 4,000 bad requests remain in that window.

For time-based SLOs (such as uptime minutes), calculations rely on eligible time instead of request count. Never mix event-based budgets with time-based budgets without explicit conversion and explanation.

## 8. Time-Based SLO and Error Budget Example

Suppose an API has a 99.95% availability SLO over 30 days.

- Allowed error ratio = 1 - 0.9995 = 0.0005.
- 30 days = 43,200 minutes.
- Time-based error budget = 43,200 × 0.0005 = 21.6 downtime minutes, if SLI is time-based.
- An 8-minute outage on a critical journey burns roughly 8 / 21.6 = 37.0% of the time budget.

This example applies to time-based SLIs. For request-based SLOs, use actual eligible and bad request counts; an 8-minute outage does not necessarily burn 8/21.6 of budget because traffic volume varies over time.

## 9. What Is Burn Rate?

Burn rate measures how fast error budget is consumed relative to the average sustainable pace across the SLO window.

For event-based SLIs:

\[
Burn\ rate = \frac{Observed\ error\ ratio}{Allowed\ error\ ratio}
\]

If SLO is 99.9%, allowed error ratio = 0.1%.

If current error ratio is 2%:

\[
Burn\ rate = \frac{0.02}{0.001} = 20
\]

The service is burning error budget 20 times faster than the steady baseline pace. A 20x burn rate does not mean 20 times the total budget is already gone; it is a relative speed over the measured window.

Burn rate must use the exact eligible events and SLO definition. Wrong denominators, stale metrics, or unrepresentative cohorts produce misleading burn alerts.

## 10. Burn Rate and Budget Share Consumed in a Window

Assuming steady traffic and error ratio, the budget fraction consumed over an observation window can be estimated:

\[
Budget\ consumed \approx Burn\ rate \times \frac{Window\ duration}{SLO\ window\ duration}
\]

For a 30-day SLO window, a 20x burn rate sustained for 5 minutes:

- 30 days = 43,200 minutes.
- Estimated budget fraction consumed = 20 × 5 / 43,200.
- Roughly 0.231% of total budget.

If 20x burn persists for 1 hour, consumption reaches roughly 2.78% of budget.

This approximation assumes event-based definitions and constant error ratios. Under variable traffic, rolling windows, or time-based SLIs, compute consumption directly from SLI data rather than extrapolating from an instantaneous burn rate.

## 11. Burn Rate vs. Error Count

Raw error counts can climb simply because traffic grew; burn rate normalizes by eligible events and allowed error ratio.

Example:

- 100 errors in 1,000 requests = 10% error ratio.
- 100 errors in 1,000,000 requests = 0.01% error ratio.

Identical error counts create vastly different relative SLO impacts. Still, absolute error counts matter for customer impact, volume, and business loss. Never disregard absolute numbers when assessing severity.

Inspect together:

- Error count.
- Error ratio.
- Eligible event volume.
- Burn rate.
- Cohort/region distribution.
- Business transaction impact.

## 12. Multi-Window Burn-Rate Alerting

Pairing a long window with a short window complements both:

- The long window confirms degradation has persisted long enough to matter.
- The short window confirms burn is still active right now.
- Pairing prevents paging on brief self-recovering spikes.
- Simultaneously reduces the chance of missing a rapidly escalating incident.

Multi-window alerts typically fire only when burn rate breaches thresholds across both windows. Set thresholds based on acceptable budget loss, response time, and SLO window.

### 12.1. Threshold Examples

For a 30-day SLO, reference configurations commonly pair windows such as:

- 1 hour and 5 minutes with a high burn rate to catch rapid budget-burning incidents.
- 6 hours and 30 minutes with a lower burn rate to catch sustained degradation.
- 3 days and 6 hours for longer trend warnings or operational reviews.

Specific thresholds must be derived from target budget fraction, SLO window, and response capability. Never copy thresholds from another service without recalibrating.

## 13. Choosing Alert Thresholds from Budget Fraction

You can back-calculate burn-rate thresholds from how much budget you are willing to lose within a window before paging:

\[
Burn\ threshold = \frac{Target\ budget\ fraction \times SLO\ window}{Alert\ window}
\]

To alert when ~2% of a 30-day SLO budget is burned in 1 hour:

- SLO window = 720 hours.
- Target fraction = 0.02.
- Alert window = 1 hour.
- Burn threshold = 0.02 × 720 / 1 = 14.4x.

The paired short window uses the same threshold to confirm ongoing burn. This formula gives an initial design; test against traffic, noise, sampling, data lag, and responder capacity.

## 14. Fast Alerts vs. Slow Warnings

Not every budget burn requires an immediate page.

- **Fast burn:** rapid budget drain; likely needs IC and immediate mitigation.
- **Sustained burn:** prolonged degradation below immediate-page levels; needs owned investigation and action within SLA.
- **Slow burn:** minor, intermittent, or single-cohort errors; track via dashboard/ticket.
- **Budget exhaustion risk:** if trends hold, the SLO may miss by window end.

Channel tiering:

| Signal Tier | Suggested Action |
| --- | --- |
| Fast burn, critical journey | Page on-call, assess incident severity |
| Sustained burn | Create ticket/owner, investigate within policy timeline |
| Slow burn | Monitor trend, inspect cohorts and regressions |
| Near budget exhaustion | Review release policy and reliability priorities |

Burn rate never dictates severity on its own. An incident can be Sev1 for data loss or security even with low availability burn; conversely, a high burn alert might stem from a telemetry bug needing verification before declaring an outage.

## 15. Mapping Incident Severity Against SLOs

Severity must rest on impact policy: users, business functions, data/security, blast radius, duration, and recovery risk. SLOs/burn rates provide critical evidence.

| Question | Severity Assessment | SLO/Error Budget |
| --- | --- | --- |
| Who is affected? | Users, tenants, regions, critical journeys | Cohort/eligible events per SLI |
| How severe is functional loss? | Business impact and policy | Good/bad event ratio |
| How long is it lasting? | Incident duration and recovery | SLO window/budget consumption |
| Is it escalating fast? | Escalation trigger | Burn rate |
| Any data/security risk? | Severity may rise even if availability holds | Needs separate SLOs; never masked by availability |
| Should releases be restricted? | Policy and risk decision | Error budget policy |

Never downgrade severity because ample error budget remains. Never upgrade severity solely on an unverified high burn rate without impact evidence.

## 16. Identifying Which SLOs an Incident Affects

One incident can hit multiple SLOs:

- Availability.
- Latency.
- Correctness.
- Freshness.
- Durability.
- Completion.
- Security-related service objectives.

For example, a database still answers requests so availability SLI looks fine, yet transaction correctness or freshness breaks. Monitoring only availability understates the incident.

Build a mapping table:

| Incident Symptom | User Outcome | Relevant SLI/SLO |
| --- | --- | --- |
| API timeout | User cannot complete task | Availability/latency |
| Wrong status in response | User receives inaccurate outcome | Correctness |
| Queue backlog grows | Workflow finishes late | Completion/freshness |
| Replica lag | Stale reads or failover risk | Freshness/durability |
| Certificate error | TLS connections fail | Availability |
| Broken alerting/paging | Slow detection and response | Operational objective if defined |

Do not invent SLOs for every internal component. Pick SLOs tied to meaningful user outcomes with clear owners.

## 17. Attribution: How Much Burn Belongs to the Incident?

Correlating incident timestamps with SLI graphs does not automatically prove every bad event in that window came from the incident.

Check:

- User-impact start time, not just when the bridge opened.
- Recovery time when user journeys returned to criteria.
- Affected service/cohort/region.
- SLI denominator and event time.
- Baseline background errors prior to the incident.
- Overlapping incidents or changes.
- Policy-approved maintenance/exclusions.
- Late data and clock skew.

Classify attribution:

- **Observed overlap:** bad events falling inside the incident interval.
- **Likely attributable:** strong evidence linking symptoms to the incident.
- **Confirmed attributable:** sufficient proof per organizational rules.
- **Unattributed/unknown:** cannot yet separate from background noise or other events.

Never dump all burn in a rolling window onto the latest incident without examining baselines and concurrent failure modes.

## 18. Aligning Incident Timelines with SLO Timelines

Two timelines serve different purposes:

- Incident timeline tracks alerts, ACKs, decisions, mitigations, recovery, and communications.
- SLO timeline tracks good/bad events, denominators, burn rates, and window boundaries.

Overlaying them shows:

- Did budget burn start before or after the alert?
- Did alerts arrive ahead of or behind user impact?
- Which mitigation actually dropped the error ratio?
- Was recovery sustained or just a brief dip?
- Did burn persist because one cohort had not recovered?
- Did ingestion delay make charts update late?

Never equate the moment the IC declares an incident with when the SLI degraded. SLO data may reflect impact earlier or later due to sampling and aggregation.

## 19. SLI Data Quality

Before acting on burn rate, check:

- Is the metric source alive?
- Do event counts match expected traffic?
- Is good/bad classification accurate?
- Did the denominator drop or spike abnormally?
- What is scrape/ingestion delay?
- Are there duplicate or missing events?
- Did sampling change?
- Did label/cardinality limits drop series?
- Which regions/tenants lack telemetry?
- Did the SLO query change version?

A denominator collapsing toward zero causes wild ratio swings. Missing data must never automatically count as good events. Define missing telemetry rules clearly—often marking `unknown` and firing separate observability alerts.

## 20. Low Traffic and Small Samples

Under low traffic, a handful of errors sends burn rate sky-high; conversely, zero requests offers zero proof the service works.

For instance, a cohort with 20 requests in a window shows a 5% error ratio from a single error. Check absolute counts, criticality, and representativeness.

Mitigations:

- Display denominator alongside error ratio.
- Run synthetic probes on critical journeys where appropriate.
- Set minimum sample counts or confidence guards.
- Separate low-volume signals from high-volume burn alerts.
- Never suppress high-impact errors solely because sample size is small.
- Add business-transaction monitors for critical functions.
- State clearly when metrics lack sufficient data.

## 21. Latency SLOs

Latency SLIs typically measure the share of requests completing under a threshold:

\[
Latency\ SLI = \frac{Requests\ below\ threshold}{Eligible\ requests}
\]

For example, 99% of eligible requests must finish under 300 ms. Requests over 300 ms are bad events under this SLI even if they return HTTP 200.

Never inspect average latency alone, as averages hide tails. Track p50/p95/p99 for debugging, while basing event-based SLOs on well-defined thresholds and denominators.

An incident may preserve availability while pushing p99 past threshold and burning latency error budget. When journeys are latency-sensitive, treat this as real impact.

## 22. SLOs for Queues, Batches, and Workflows

For queues and batches, raw request success misses business completion.

Useful SLIs include:

- Share of messages processed successfully.
- Age of oldest pending message.
- Share of workflows finishing before deadline.
- Share of batches finishing within processing window.
- Retry/dead-letter ratio.
- Share of reconciled transactions.

Define which messages are eligible, whether retries count as new events, how poison messages are handled, and when the deadline clock starts. Never count a message as successful upon queue ACK if its business side effect has not completed.

## 23. SLOs for Dependencies and Shared Platforms

A service may rely on DNS, identity providers, databases, KMS, networks, or queues. Distinguish:

- Dependency SLO.
- Consumer service's internal SLO.
- User-facing SLO of the critical journey.

A healthy dependency SLO does not guarantee consumer SLOs; timeouts, retry storms, or pool exhaustion can still cascade. Conversely, good caching/fallbacks can keep user journeys passing during dependency errors.

Never sum dependency burn rates as if they were independent. Examine dependency maps, failure modes, correlations, and user outcomes.

## 24. Multiple SLOs and Aggregation

A service often carries multiple SLOs. Never directly add budget percentages across SLOs when denominators and criticalities differ.

Better practices:

- Display each SLO independently.
- Identify which SLOs guard critical journeys.
- Record all SLOs hit by an incident.
- Use policy to prioritize when availability, correctness, and freshness degrade together.
- Avoid composite scores that mask a failing critical SLO.
- If using an aggregate score, publish weights, denominators, and missing-data rules.

99.99% availability paired with 98% correctness can still violate business needs. Never let an easy SLO mask a broken critical one.

## 25. Cohorts, Regions, and Tenants

Service-wide aggregate SLOs hide localized failures:

- One major tenant fails while others stay green.
- One region breaks while larger regions dominate volume.
- An older client version fails.
- A rare yet critical business journey breaks.
- One user group hits a degraded network path.

Dashboards should allow drill-down along approved dimensions while avoiding sensitive labels or cardinality explosions. Use cohort tokens/pseudonymous IDs for correlation when needed. Define cohort-level SLOs when justified by business needs—without slicing so finely that overall accountability vanishes.

## 26. Maintenance, Exclusions, and Planned Work

Some SLOs permit excluding approved maintenance or policy events; exclusions must be predefined.

Specify:

- Types of maintenance eligible for exclusion.
- Approval and notification requirements.
- Exact start/end timestamps.
- Service/cohort scope.
- How SLIs behave during the window.
- Whether exclusions apply to SLAs or only internal SLOs.
- Audit and review process.

Never add post-incident exclusions to rescue SLO numbers. Planned maintenance can still cause customer impact and must follow policy. Without an approved exclusion, keep the measured data intact.

## 27. Error Budget Policy

An error budget policy dictates operational actions when budgets shrink or exhaust. Example:

- High budget burn: prioritize mitigation and reliability work.
- Budget below warning threshold: review release risk.
- Budget exhausted: freeze feature releases per policy, permitting security/critical fixes or authorized exceptions.
- Service recovery: require actions and retests before lifting restrictions.

The policy must state:

- Which SLOs govern it.
- Windows and data sources.
- Thresholds and hold durations.
- Who holds authority to trigger/pause policy.
- Which changes qualify for exceptions.
- How multiple SLOs or multi-team dependencies interact.
- Review cadence and exit criteria.

Error budget policies are not punishments. They are governance mechanisms balancing feature velocity against reliability investments based on operational evidence.

## 28. What Should a Burn-Rate Dashboard Show?

A useful dashboard covers:

- SLO target and window.
- Current SLI.
- Good/bad/eligible event counts.
- Error budget total, consumed, and remaining.
- Multi-window burn rates.
- Budget consumption trend.
- Incident/change annotations.
- Cohort/region breakdowns.
- Data freshness and missing series.
- Alert states and owners.
- Links to runbooks and decision policies.

Never show only a lone "budget remaining" gauge. Show burn speed and likely contributors. Placing an annotation does not imply every bad event in that span was caused by the incident.

## 29. Designing Actionable Burn-Rate Alerts

A good alert answers:

- Which SLO is burning?
- What is the burn rate and over which windows?
- What are the error ratio and denominator?
- Which region/cohort is impacted?
- Is telemetry fresh?
- Is the alert confirmed across multiple windows?
- Who is the owner and where is the runbook?
- What is the first safe action?
- What triggers escalation?

Avoid bare alerts saying "SLO burn high". Include query links, service, scope, SLO definition version, and metric freshness.

### 29.1. Preventing Alert Storms

- Group alerts by incident key.
- Suppress duplicates carefully.
- Never suppress distinct SLOs with independent impact.
- Configure escalation if primary fails to ACK.
- Track alert noise and missed detections.
- Verify behavior when the metrics pipeline breaks.
- Keep observability failures as a separate signal.

## 30. Responder Workflow for Burn-Rate Alerts

1. Verify alert source, SLO definition, and metric freshness.
2. Check SLI, error ratio, denominator, and windows.
3. Inspect user/business impact by cohort/region.
4. Compare with incident/change timelines.
5. Assess severity per policy.
6. Activate IC if incident thresholds are met.
7. Assign investigation workstreams.
8. Select mitigations reducing impact/burn without introducing larger risks.
9. Monitor SLIs and business transactions post-mitigation.
10. Document decisions, evidence, uncertainty, and next update.
11. Confirm recovery against criteria.
12. Review budget consumption and post-incident actions.

Never start by editing dashboards or thresholds merely to silence the alert. Verify the signal and service first.

## 31. Using SLOs in Incident Command

ICs can use SLOs to:

- Prioritize incidents hurting critical journeys.
- Compare impact across cohorts.
- Verify whether mitigations actually improve user outcomes.
- Communicate degradation severity to stakeholders.
- Identify services nearing budget exhaustion.
- Request reliability SMEs or service owners to review actions.

ICs should not:

- Substitute burn rate for the severity matrix.
- Alter SLOs mid-incident.
- Exclude bad events without approval.
- Promise full recovery because burn rate dipped in one short window.
- Declare root cause solely from correlation between a change and burn.
- Ignore data/security impact because availability SLO still holds.

## 32. Evaluating Mitigations via SLIs

Every mitigation needs a hypothesis and before/after criteria:

- Which SLI should improve?
- Which cohort/region?
- Pre-action baseline?
- Stop conditions?
- Stabilization wait time?
- Any side effects on other SLOs?
- Sufficient traffic to evaluate?
- Independent business transaction test available?

Disabling a feature might lift availability while hurting correctness or completion of another workflow. Monitor all affected critical SLOs, not just the metric picked to declare mitigation success.

## 33. Verifying Recovery via SLOs and User Outcomes

Recovery is more than burn rate dropping below threshold. Verify:

- Critical user journeys succeed.
- SLIs return within target or policy-accepted levels.
- Error ratio stabilizes over an adequate confirmation window.
- Denominator is large enough and telemetry is fresh.
- Aggregates are not hiding broken cohorts/regions.
- Data integrity and transaction states are checked.
- Queue backlogs and freshness return to acceptable bounds.
- Monitoring/paging remain operational.
- Residual risks and degraded features are documented.

A brief window showing lower burn does not mean a rolling SLO has recovered. Separate service recovered from error budget replenished: rolling-window budgets only replenish as old bad events age out of the window.

## 34. When Budget Nears or Reaches Exhaustion

When nearing exhaustion:

- Verify SLO data and attribution.
- Review release/change risk.
- Prioritize actions cutting failure likelihood or impact.
- Review reliability work and staffing.
- Communicate trade-offs clearly with business stakeholders.

When exhausted:

- Enforce the approved error budget policy.
- Restrict releases per policy scope.
- Permit security, compliance, or reliability-critical changes via the exception process.
- Never halt incident response or critical remediation.
- Record authority, rationale, expiry, and review.
- Track updated SLOs and exit criteria for lifting freezes.

Budget exhaustion does not mean shutting down the service; it is a governance trigger per policy. Nor does it block changes needed to reduce risk or protect users.

## 35. SLOs and Release Decisions

Use error budgets to inform release governance:

- Healthy budget and stable trend: release under normal policy.
- High burn: evaluate freezing or limiting blast radius.
- Low remaining budget: prioritize reliability work, staged rollouts, and rollback readiness.
- Budget exhausted: enforce policy with documented exceptions.
- Urgent security fix: weigh risk of not deploying and invoke emergency change authority.

Avoid applying one identical budget threshold across every service; criticality, customer commitments, data risk, and rollback speed vary.

## 36. Post-Incident Analysis with SLOs and Error Budgets

Postmortems should capture:

- SLO/SLI definitions and versions at incident time.
- Pre-incident SLI baseline.
- Impact start/end from user evidence.
- Error budget consumed in rolling/calendar windows.
- Multi-window burn rates.
- Cohort/region breakdowns.
- Alert detection and ACK timeline.
- Mitigations and SLI response.
- Side effects on other SLOs.
- Data freshness and metric limitations.
- Attribution confidence.
- Actions, owners, due dates, and retests.

Never write just "incident burned 20% budget". State 20% of which SLO, which denominator/window, how attribution was determined, and whether figures were verified.

## 37. SLO-Driven Post-Incident Actions

Link actions from failure modes to SLOs:

| Finding | Action | Retest Evidence |
| --- | --- | --- |
| Aggregate SLI hides one failing region | Regional SLO dashboard | Regional synthetic drill |
| Latency SLO misses user tail experience | Refine SLI/threshold after review | Load test and trace validation |
| Late alerting | Multi-window burn alerts | Fault injection and page/ACK test |
| Queue backlog outside SLOs | Add completion/freshness SLI | Batch/queue delay drill |
| Data correctness unmeasured | Add correctness invariant SLI | Transaction reconciliation test |
| Missing denominator during telemetry outage | Data quality alert and unknown state | Metrics pipeline failure drill |
| Burn alert lacks owner/runbook | Alert enrichment and escalation | On-call simulation |
| Unclear error budget policy | Decision rights and policy thresholds | Release governance tabletop |

Never create SLOs just to inflate metric counts. Every new SLO needs an owner, user outcome, measurement design, and actionability.

## 38. Anti-Patterns When Using SLOs in Incidents

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Using CPU instead of user-facing SLOs | Unknown user impact | Anchor SLIs to critical journeys |
| High burn rate = automatic Sev1 | Context-blind severity | Use impact severity matrix |
| Downgrading severity due to large budget | Ignores data/security risk | Base severity on total impact |
| Watching only aggregates | Hides failing cohorts/regions | Controlled drill-down |
| Hiding the denominator | Ratios mislead | Display eligible events |
| Treating missing metrics as good | Hides telemetry failures | Mark unknown and alert observability |
| Adding post-incident exclusions | Corrupts SLOs | Pre-approve exclusions via policy |
| Relying only on calendar windows | Masks recent degradation | Add rolling burn alerts |
| Relying only on short windows | Pages on transient spikes | Multi-window confirmation |
| Ignoring side effects | Mitigation breaks another SLO | Monitor multiple critical SLIs |
| Changing SLOs mid-incident | Loss of consistency | Versioned change governance |
| Closing incident on brief burn drop | Unstable recovery | Verify journeys and stability window |

## 39. Case Study A: Fast Burn in Checkout While Service-Wide SLI Barely Dips

**Hypothetical scenario:** Checkout API has a 99.9% 30-day availability SLO. A dependency issue in Region A fails 15% of checkout requests. Read APIs remain healthy, so the aggregate service SLI drops only slightly.

### 39.1. Analysis

- Service-wide SLI carries a massive denominator that masks the checkout cohort.
- The checkout business journey likely needs its own SLO.
- Checkout-cohort burn rate is high.
- Severity must reflect business criticality and affected users.
- IC should spin up dependency and checkout workstreams.
- Mitigation monitoring must track checkout success, payment transactions, and side effects.

### 39.2. Lesson

One aggregate SLO is insufficient when a service supports distinct critical journeys. Capability-level SLOs let incident response prioritize true impact.

## 40. Case Study B: High Burn Rate from Low Denominator

**Hypothetical scenario:** An internal API handles very low off-hours volume. A single failing request pushes the 1-minute error ratio to 100%, triggering a huge burn rate. No user-facing impact is confirmed.

### 40.1. Analysis

- Check eligible event count and traffic profile.
- Confirm whether the request falls under the SLO.
- Check synthetics and dependency health.
- Never jump straight to Sev1 from burn rate alone.
- Route as a low-volume signal or verify via synthetics.
- If that single request was a critical transaction, escalate appropriately anyway.

### 40.2. Lesson

Burn rate requires denominator and criticality context. Low traffic does not mean unimportant, yet a tiny sample does not represent the entire service.

## 41. Case Study C: Availability Holds While Correctness SLO Breaks

**Hypothetical scenario:** The API returns HTTP 200 normally, yet a mapping bug corrupts transaction status for a subset of requests.

### 41.1. Analysis

- Availability SLI misses the defect.
- Correctness invariants catch the wrong outcome.
- Data integrity and customer impact exist despite green latency/availability.
- Severity follows data/business policy, not availability budget.
- Mitigation may require halting writes or running reconciliation.
- Add correctness SLOs and transaction validation if missing.

### 41.2. Lesson

SLOs measure only what is defined. A service can be "available" yet wrong. Critical outcomes require multi-dimensional SLIs.

## 42. Case Study D: Burn Alert Clears After Mitigation While Budget Remains Exhausted

**Hypothetical scenario:** A 3-hour outage consumes most of the monthly budget. Mitigation returns error ratios to normal; the burn alert clears, yet the rolling SLO remains below target.

### 42.1. Analysis

- Current burn rate has returned to low levels.
- Past bad events remain inside the rolling window.
- Remaining budget may stay near zero for the rest of the window.
- The service is recovered, yet the budget is not replenished.
- Release restrictions may still apply.
- Track residual risk and reliability actions.

### 42.2. Lesson

Alert clear, service recovered, and error budget healthy are three distinct states. Never claim the budget recovered simply because the incident ended.

## 43. Sample SLO and Burn-Rate Alert Configuration

~~~yaml
# PSEUDO-CONFIG — educational illustration, not deployable config.
service: checkout-api
slo:
  id: checkout-availability
  window: 30d
  objective: 0.999
  sli:
    type: request-based
    eligible_events: valid_checkout_requests
    good_events: successful_business_responses
    bad_events:
      - server_error
      - timeout
      - invalid_business_result
  exclusions:
    policy_version: approved-slo-policy-v1
    post_incident_exclusion: false

error_budget:
  allowed_error_ratio: 0.001
  display:
    - total
    - consumed
    - remaining
    - data_freshness

burn_alerts:
  fast:
    long_window: 1h
    short_window: 5m
    burn_rate_threshold: 14.4
    action: page_oncall_and_assess_incident
  sustained:
    long_window: 6h
    short_window: 30m
    burn_rate_threshold: 6
    action: create_owned_reliability_work
  low_volume:
    require_minimum_eligible_events: true
    fallback_signal: synthetic_business_journey

data_quality:
  stale_after: service_specific
  missing_data_state: unknown
  denominator_required: true
  query_version: checkout-slo-v3
~~~

Thresholds are illustrative; calculate and tune them for your SLO window, budget policy, traffic, and response capability. Validate real queries and alerts before enabling paging.

## 44. Practice Exercise: Calculating Burn Rate and Making Decisions

### 44.1. Scenario

A payment service has a 99.9% 30-day availability SLO. In a 10-minute window, it sees 50,000 eligible requests and 1,000 bad events. Pre-incident baseline error ratio is 0.02%. The outage hits Region A; Region B is healthy. The aggregate dashboard combines both regions. Data correctness is unverified.

### 44.2. Questions

1. What is the allowed error ratio?
2. What is the error ratio in the 10-minute window?
3. Roughly what is the burn rate?
4. Why inspect denominator and regional breakdown?
5. Can you attribute all burn to this incident?
6. Can severity be determined from burn rate alone?
7. Which other SLOs must be checked?
8. Which mitigation side effects must be monitored?
9. If the burn alert clears post-mitigation, does budget recover immediately?
10. What should the status update state?

### 44.3. Suggested Answers

**1.** Allowed error ratio = 1 - 0.999 = 0.001 (0.1%).

**2.** Error ratio = 1,000 / 50,000 = 0.02 (2%).

**3.** Burn rate = 0.02 / 0.001 = 20x.

**4.** Denominator reveals request scale behind the rate; regional breakdown catches localized outages hidden by aggregates.

**5.** Not yet. Compare against the 0.02% baseline, timeline, region, changes, and evidence. Part of the bad events may be background errors.

**6.** No. Severity requires user/business impact, criticality, data/security risk, and policy.

**7.** Latency, correctness, transaction completion, and queue/freshness if part of critical journeys.

**8.** When shifting traffic, rate limiting, or degrading modes, monitor capacity, duplicate transactions, queue backlogs, and data integrity.

**9.** No. Current burn rate drops, yet historical bad events stay inside the rolling window, keeping remaining budget depleted.

**10.** State checkout in Region A, verified error rate, burn rate and window, Region B healthy, data correctness unknown, active mitigation/owner, and next update time.

### 44.4. Passing Criteria

Learners pass when they:

- Calculate allowed error ratio, error ratio, and burn rate accurately.
- Explain limits of aggregates and baselines.
- Avoid attributing all bad events to the incident without evidence.
- Never substitute burn rate for severity.
- Monitor correctness/data risk alongside availability.
- Distinguish alert clear, recovery, and remaining budget.

## 45. Drill Matrix for Mapping Incidents to SLOs

Run via tabletops, authorized data replays, staging, or controlled fault injection. Never create production outages outside formal experiment/change governance. Every scenario requires objectives, SLO definitions, time windows, denominators, observers, stop conditions, and evidence.

| ID | Scenario | Passing Criteria |
| --- | --- | --- |
| **SLO01** | Fast burn in critical checkout journey | IC verifies impact and assigns roles per policy |
| **SLO02** | Aggregate SLI hides failing region | Responder drills down to the right cohort/region |
| **SLO03** | High burn rate with tiny denominator | Notes sample limits and verifies via synthetics |
| **SLO04** | Availability holds while correctness breaks | Detects business/data impact via proper SLI |
| **SLO05** | Latency SLO breaches despite HTTP 200 | Analyzes tail latency and user journey |
| **SLO06** | Queue backlog rises while API stays healthy | Checks completion/freshness SLOs |
| **SLO07** | Metric pipeline stale | Marks unknown instead of treating missing as good |
| **SLO08** | Multi-window fast burn only in short window | Verifies spike and avoids false page |
| **SLO09** | Sustained burn across long and short windows | Triggers appropriate escalation |
| **SLO10** | Rolling-window SLO crosses day boundary | Computes windows and late data accurately |
| **SLO11** | Calendar SLO and rolling SLO diverge | Explains both calculations |
| **SLO12** | Incident starts before alert opens | Reconstructs timeline via SLI and user evidence |
| **SLO13** | Overlapping incidents | Attributes with uncertainty and evidence |
| **SLO14** | Maintenance exclusion requested post-incident | Rejects retroactive out-of-policy changes |
| **SLO15** | Planned maintenance with approved exclusion | Verifies scope, times, and audit |
| **SLO16** | Error count rises due to traffic growth | Compares error ratio and volume |
| **SLO17** | High burn rate with small absolute error count | Checks denominator, criticality, and impact |
| **SLO18** | Large absolute errors with low ratio | Evaluates business volume and user count |
| **SLO19** | SLO covers multiple critical user journeys | Prevents composite score from masking journeys |
| **SLO20** | Dependency SLO holds while consumer breaks | Investigates retries/timeouts and consumer SLI |
| **SLO21** | Dependency fails while fallback protects journey | Evaluates user-facing outcome |
| **SLO22** | Region B healthy yet lacks failover capacity | Refuses traffic shift based solely on health check |
| **SLO23** | Burn drops post-mitigation while budget stays exhausted | Separates recovery from budget replenishment |
| **SLO24** | Budget nearly exhausted before release | Applies release policy and authority |
| **SLO25** | Urgent security fix needed while budget exhausted | Weighs risk of not deploying per policy |
| **SLO26** | SLO query changes mid-review window | Versions and reconciles metric |
| **SLO27** | Denominator missing on one shard | Catches data quality issue |
| **SLO28** | Synthetic probe green while real users fail | Audits probe coverage and representativeness |
| **SLO29** | Synthetic fails while user traffic unaffected | Verifies probe path and severity |
| **SLO30** | Latency p50 good while p99 bad | Avoids hiding tail with averages |
| **SLO31** | Retries boost good responses yet cause duplicates | Checks correctness and idempotency |
| **SLO32** | Queue ACK succeeds before workflow finishes | Defines good events by business completion |
| **SLO33** | Low-volume service receives zero requests | Never treats absence of traffic as availability |
| **SLO34** | One major tenant fails while aggregate holds | Inspects cohorts and contractual criticality |
| **SLO35** | Multiple SLOs burn at differing rates | Prioritizes by criticality and policy |
| **SLO36** | Burn alert lacks runbook/owner | Enriches alert and verifies escalation |
| **SLO37** | Alert storm across multiple SLOs from one incident | Correlates group while keeping impacts distinct |
| **SLO38** | Unclear trigger authority on budget policy | Clarifies decision rights and delegation |
| **SLO39** | New service lacks baseline history | Uses tests/proxies and documents limits |
| **SLO40** | Traffic seasonality skews burn trend | Compares like-for-like period/cohort |
| **SLO41** | Ingestion delay slows alert arrival | Tracks event time and ingestion time |
| **SLO42** | Mitigation helps availability yet hurts freshness | Monitors side effects on other SLOs |
| **SLO43** | Incident recovered while SLO window stays below target | Communicates both states separately |
| **SLO44** | Postmortem blames entire budget burn on last incident | Attributes using baselines and timelines |
| **SLO45** | Post-incident SLO review and alert retest | Evidence proves queries, alerts, and policies work |

### 45.1. Evidence to Retain

- Scenario ID, service, environment, and SLO ID/version.
- SLI definition, good/bad/eligible events, and exclusion policy.
- SLO window, time boundaries, and timezone.
- Denominator, error ratio, burn rate, and budget consumed.
- Data freshness, missing series, and query version.
- Incident timeline, user impact, and attribution confidence.
- Severity rationale and decision log.
- Mitigations, before/after SLIs, and side effects.
- Alert events, routing, ACKs, and runbooks.
- Recovery criteria and residual budget.
- Observer results, findings, owners, and retest evidence.

## 46. Measurement Quality Metrics

| Metric | Purpose | Limitation |
| --- | --- | --- |
| SLO attainment | Tracks target achievement in window | Does not identify causes |
| Error budget consumed | Quantifies spent budget | Depends on denominator and window |
| Burn rate | Measures spend velocity | Spikes/low volume add noise |
| Time to detect | Measures impact recognition speed | Depends on telemetry coverage |
| Time to acknowledge | Tracks responder ACK | Does not measure decision quality |
| Time to mitigate | Measures impact-reduction speed | Does not prove full recovery |
| Time to verified recovery | Measures time to user/data criteria | Requires explicit criteria |
| SLO data freshness | Monitors telemetry delay | Does not replace completeness |
| Eligible event coverage | Measures denominator completeness | High coverage does not guarantee correctness |
| False-positive/negative rate | Evaluates alert quality | Requires representative tests |
| Cohort SLO coverage | Exposes subgroup blind spots | Requires privacy/cardinality controls |
| Budget policy compliance | Tracks governance execution | Should not devolve into box-ticking |
| Multi-window alert precision | Evaluates alert actionability | Must pair with missed detections |
| Post-incident attribution quality | Evaluates burn-to-incident evidence | Attribution may remain uncertain |
| SLO action retest rate | Tracks verified improvements | Ticket closed is not proof |

## 47. Checklist for Mapping Incidents to SLOs

### Definitions and Data

- [ ] SLO/SLI matches service, capability, and version.
- [ ] Good, bad, and eligible events are defined.
- [ ] Window, timezone, and late-data policies are clear.
- [ ] Denominator, freshness, and missing data are checked.
- [ ] Cohort/region/tenant alignment matches impact.
- [ ] Exclusions are pre-approved by policy.

### Incidents and Burn Rate

- [ ] Incident timeline is aligned against SLI timeline.
- [ ] Error ratio, burn rate, and budget consumed are calculated accurately.
- [ ] Long/short windows are interpreted together.
- [ ] Severity rests on user/business/data/security impact.
- [ ] Attribution states confidence level and evidence.
- [ ] Low-volume and overlapping incidents are handled explicitly.

### Mitigation and Recovery

- [ ] Mitigations state expected SLI impact hypothesis.
- [ ] Side effects on other SLOs are monitored.
- [ ] Recovery is confirmed against critical user journeys.
- [ ] Data correctness/freshness are checked where applicable.
- [ ] Burn alert clear is not confused with healthy budget.
- [ ] Residual budget and release policy impact are documented.

### Post-Incident

- [ ] Postmortem lists SLO ID, window, and denominator.
- [ ] Entire budget burn is not blamed without attribution.
- [ ] Findings have owners, deadlines, and retests.
- [ ] SLO/alert queries have versions and review owners.
- [ ] Error budget policies are enforced consistently.
- [ ] Improvement actions carry measurable evidence.

## Summary

Mapping incidents against SLOs translates reliability impact into the language of users and service commitments. SLIs measure outcomes; SLOs set targets; error budgets quantify allowable failures; burn rates measure spending speed. During an incident, responders must verify SLI definitions, denominators, windows, freshness, cohorts, and attribution before acting on the numbers.

An effective practice chain is **confirm user impact → identify relevant SLOs/SLIs → verify data and denominators → calculate error ratio/burn rate/budget consumed → assess severity per policy → coordinate mitigation → verify user/data recovery → review residual budget and release policy → postmortem/action/retest**. Burn rate informs priority without replacing severity; clearing alerts does not replenish budgets; and aggregate SLOs must never conceal a failing critical journey.
