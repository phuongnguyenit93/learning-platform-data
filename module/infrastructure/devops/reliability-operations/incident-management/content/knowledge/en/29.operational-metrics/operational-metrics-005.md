# Clarifying Whether MTTR Means Repair, Recovery, or Full Resolution

In reliability reporting, one number often stands out prominently: **MTTR**. This month MTTR dropped from 52 minutes to 31 minutes; the operations team is praised for responding faster. Yet when asked closely, each group is measuring a different milestone: one counts from alert firing to deploying a hotfix, another from user impact starting to checkout returning, and another only stops the clock once backlogs drain and every transaction is reconciled.

All three numbers may be useful, yet they do not measure the same outcome. A service might receive a code fix in 12 minutes, restore the user journey in 20 minutes, and need 3 more hours to reconcile data. Calling all of these "MTTR" without definition can make a dashboard show "recovered" while users remain impacted or data remains wrong.

MTTR is an acronym used for multiple concepts: *Mean Time to Repair*, *Mean Time to Restore/Recovery*, and sometimes *Mean Time to Resolve*. Therefore, the crucial question is not "What is MTTR?" but rather **which start event, which end event, which unit, and which outcome does MTTR measure?**

This lesson belongs to the **Operational Metrics** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills.

**After completing this lesson, you will be able to:**

- Distinguish repair, restore/recovery, and resolve.
- Assign unambiguous metric names instead of relying on a generic MTTR.
- Define start/stop timestamps and clock semantics.
- Measure detection, response, containment, service recovery, and data/business recovery separately.
- Compute metrics with appropriate denominators, severities, cohorts, censoring, and sample sizes.
- Avoid optimizing MTTR by closing incidents prematurely or hiding residual impact.
- Design dashboards and governance for recovery-time metrics.

## 1. MTTR Does Not Have a Single Universal Definition

The "R" in MTTR is commonly interpreted by context. Three prevalent expansions:

| Expansion | Question Answered | Outcome |
|---|---|---|
| **Mean Time to Repair** | How long to fix the component/defect? | Technical repair deployed. |
| **Mean Time to Restore/Recovery** | How long to restore the service? | Service/user-facing function returns within threshold. |
| **Mean Time to Resolve** | How long to resolve the incident completely? | Policy criteria to end the incident are satisfied. |

No single expansion is used identically across all organizations. Some documentation uses MTTR for restore, while others use repair or resolve. Consequently, the acronym alone is insufficient as a metric contract.

### 1.1. Example: One Incident, Three Intervals

A payment provider timeout degrades checkout:

- 09:00 — user impact begins.
- 09:04 — monitoring detects.
- 09:07 — incident is declared.
- 09:15 — concurrency reduced, blast radius limited.
- 09:20 — hotfix deployed.
- 09:25 — checkout SLI returns to target.
- 12:10 — backlog and payment outcomes reconciled.
- Next day — postmortem/action plan approved.

From this timeline, several valid metrics emerge:

- Detection time: 4 minutes.
- Declaration/response delay: 3 minutes from detection to declaration.
- Containment time: 15 minutes from impact start.
- Time to repair: 20 minutes from impact start to hotfix deploy.
- Time to restore service: 25 minutes from impact start to service recovery.
- Time to recover data/business state: 190 minutes from impact start to reconciliation complete.
- Time to resolve incident: policy-dependent; may be 190 minutes or later if closure criteria require more.

Publishing only "MTTR = 25 minutes" misleads readers into thinking data and transactions were fully resolved.

### 1.2. Metrics Must State the Outcome Explicitly

Instead of:

> This month's MTTR was 31 minutes.

Write:

> Mean time from first confirmed user impact to restoration of the checkout SLI within its recovery threshold was 31 minutes for resolved SEV-1/SEV-2 incidents in the reporting period. Data reconciliation time is reported separately.

And consistently in localized reporting:

> Mean time from first confirmed user impact until the checkout SLI returned to its recovery threshold was 31 minutes for resolved SEV-1/SEV-2 incidents in the reporting period. Data reconciliation time is tracked separately.

### 1.3. Never Infer Performance From an Acronym Alone

A team can have low repair time yet high restore time if deploying is fast while validation or traffic recovery is slow. Conversely, a service can be restored quickly via failover before the root cause is repaired. Those two results reflect different capabilities.

## 2. Distinguishing Repair, Restore/Recovery, and Resolve

### 2.1. Repair — Fixing the Cause or Component

Repair focuses on technical changes:

- Rolling back a regressing release.
- Fixing configuration.
- Deploying a hotfix.
- Replacing a node/credential.
- Fixing a query/index.
- Remediating a dependency or bug.

**Repair complete** only says the technical change was applied and verified against its own criteria. It does not prove user impact ended.

For example: a code fix is deployed, yet caches are stale, traffic still hits an old version, or a backlog remains.

### 2.2. Restore/Recovery — Restoring Service Function

Restore/recovery focuses on user-facing outcomes:

- User journeys work again.
- SLIs/SLOs return within recovery thresholds.
- Capacity and dependencies are stable.
- Errors/latencies no longer breach guardrails.
- Required traffic/tenants/regions are served.

Service recovery can be achieved via mitigation, rollback, failover, or degraded mode before fixing the root cause.

### 2.3. Resolve — Resolving the Incident per Closure Criteria

Resolve can encompass:

- User-facing service has recovered.
- Backlogs/queues are cleared or have a clear owner/plan.
- Data integrity is confirmed/reconciled.
- Security/privacy assessments pass or are handed off per policy.
- Customer/support communications are completed per requirements.
- Incident Commander/service owner confirms closure.

An organization may close active incident response once the service stabilizes and hand off remaining work as tracked follow-ups. In that case, resolve must be clearly defined; it need not wait for every long-term corrective action to finish.

### 2.4. Comparison Table

| Attribute | Repair | Restore/Recovery | Resolve |
|---|---|---|---|
| Focus | Technical change | Service/user outcome | Incident closure criteria |
| Ends when | Fix/repair is verified | Service meets recovery criteria | Closure policy satisfied |
| Can occur first? | Can repair before restore | Can restore via mitigation before repair | Usually after response meets ending criteria |
| Root cause known? | Not necessarily; can workaround | Not necessarily | Policy-dependent; postmortem may follow |
| Data reconciliation? | Not automatically included | Depends on recovery objective | Must be handled or clearly handed off |
| Follow-up actions? | May remain | May remain | May continue outside incident record |

## 3. Use Explicit Metric Names Instead of Generic MTTR

A practical approach is keeping concepts explicit in metric names:

| Suggested Metric Name | Brief Definition |
|---|---|
| `time_to_detect` | Impact/signal onset → confirmed detection. |
| `time_to_acknowledge` | Alert/page → responder acknowledgement. |
| `time_to_declare` | Detection/triage → incident declaration. |
| `time_to_contain` | Impact onset → propagation/blast radius limited. |
| `time_to_mitigate` | Impact onset → mitigation takes effect. |
| `time_to_repair` | Repair work start or impact onset (must specify) → repair verified. |
| `time_to_restore_service` | Impact onset → user-facing service meets recovery criteria. |
| `time_to_recover_data` | Impact onset → data/business state recovered/reconciled. |
| `time_to_resolve_incident` | Incident start → closure criteria satisfied. |
| `time_to_close_followups` | Action created → action verified/closed. |

These names are illustrative metric contracts, not mandatory industry acronyms. What matters is not silently shifting definitions across reports.

### 3.1. When Is the Term MTTR Still Used?

If an organization has long-standing MTTR dashboards, you may keep the display label for continuity, provided you qualify it fully:

- MTTR (service restore).
- MTTR (technical repair).
- MTTR (incident resolve).

Never use a single `mttr_seconds` series for multiple outcome types.

### 3.2. One Metric — One Clock Contract

Each metric requires:

- Start event.
- Stop event.
- Clock timezone/precision.
- Scope/population.
- Inclusions/exclusions.
- Treatment of open incidents.
- Aggregation method.
- Owner and definition version.

### 3.3. Illustrating Clocks on the Same Incident

~~~mermaid
flowchart LR
    A["Impact starts"] --> B["Detected"]
    B --> C["Contained"]
    C --> D["Repair verified"]
    D --> E["Service restored"]
    E --> F["Data recovered"]
    F --> G["Incident resolved"]
    A -. "Time to detect" .-> B
    A -. "Time to contain" .-> C
    A -. "Time to repair" .-> D
    A -. "Time to restore service" .-> E
    A -. "Time to recover data" .-> F
    A -. "Time to resolve" .-> G
~~~

Milestones in the diagram are illustrative. In reality, repair and restore can invert order; for example, failover can restore service before the root cause is repaired.

## 4. Determining Start Time

Start time is usually the most debated boundary. Options include:

- Symptom onset.
- First user impact.
- First telemetry signal.
- Alert fired.
- Alert received.
- Responder acknowledged.
- Incident declared.
- First response action.

They are not interchangeable.

### 4.1. Impact Start

Measures from when user/service impact began. Fits time-to-restore or customer impact duration when the timestamp can be established.

Challenges:

- Impact may begin before any alert.
- Telemetry has sampling/ingestion delays.
- User impact can start across cohorts at different times.
- Onset may be an interval rather than a single instant.

### 4.2. Detection Start

If measuring post-detection response, start can be alert fired or alert delivered. Distinguish:

- Signal condition became true.
- Alert evaluation fired.
- Notification delivered.
- Human acknowledged.

A metric from page delivered to acknowledged does not measure detection latency.

### 4.3. Incident Declaration Start

Useful for measuring handling time once IC/incident workflow activates. However, it misses pre-declaration impact. When using it to evaluate operational process, state the purpose explicitly.

### 4.4. Work Start Should Not Be the Default

Starting the clock when an engineer opens a ticket or begins coding strips out detection, triage, and approval waits. That makes metrics look prettier while masking real delays.

### 4.5. Rules for Unclear Impact Onset

- Record `impact_start_estimated` alongside confidence/source.
- When only a range is known, store earliest/latest bounds.
- Never silently substitute alert time.
- You can report metrics under a policy start timestamp alongside sensitivity analysis.

## 5. Determining Stop Time by Outcome

Stop time must match what the metric intends to measure.

### 5.1. Repair Verified

Stop when:

- Fix is deployed to the target scope.
- Version/config is verified.
- Relevant tests/health checks pass.
- Repair reviewer confirms.

Do not stop merely because the CI/CD pipeline turned green.

### 5.2. Service Restored

Stop when:

- User-facing SLIs return to recovery thresholds.
- Conditions hold across the defined observation window.
- Required cohorts/regions are checked.
- No-data/telemetry gaps are not treated as healthy.
- Critical side effects are assessed.

### 5.3. Data Recovered

Stop when:

- Backlogs/unknown records are reconciled or handled per exception policy.
- Invariants/data consistency are verified.
- Duplicate/missing effects are identified.
- Audit trail is complete.
- Residual exceptions have owners and policy acceptance.

### 5.4. Incident Resolved

Stop when closure criteria are confirmed by IC/service owner. If long-term follow-ups remain open, they must be linked and handed off to owners.

### 5.5. Recovery Needs an Observation Window

One green minute after rollback is insufficient if metrics exhibit seasonality or delayed failures. Choose windows based on:

- Traffic/business cycles.
- Queue drain time.
- Cache/TTL behavior.
- Retry/backoff horizons.
- Batch/settlement cycles.
- Dependency recovery dynamics.

## 6. Service Recovery Does Not Equal Data Recovery

This distinction is vital for incidents in payments, orders, inventory, event processing, and data pipelines.

Example:

- API returns HTTP 200 again.
- Checkout SLI recovers.
- Yet 640 logical payment operations remain pending/unknown.
- Some provider callbacks arrive late.
- Ledger reconciliation is incomplete.

Here, the service is restored while data/business recovery is still underway.

### 6.1. Recovery Clocks

| Clock | Start | Stop |
|---|---|---|
| User-facing service restore | First confirmed user impact | User journey meets recovery SLI |
| Queue/backlog recovery | Backlog breaches recovery threshold | Queue age/depth returns within operating limits |
| Data recovery/reconciliation | First affected logical record | Records reconciled and invariants hold |
| Financial/business recovery | First affected transaction | Financial/settlement exceptions handled per policy |
| Security recovery | Exposure/detection point per policy | Containment, scope assessment, and required remediation/notification met |

Never force these clocks into a single number.

### 6.2. Defining Final State

For business operations, distinguish states:

- Accepted/received.
- In progress.
- Pending/unknown.
- Final success.
- Final failure.
- Rejected/cancelled.
- Reconciliation exception.

Never treat accepted/HTTP 202 as business success if the contract requires a final outcome.

### 6.3. Recovery by Cohort

A service may be restored for web/Region A while mobile/Region B still fails. Metrics need clear scope and can track:

- Overall service restore.
- Per-region restore.
- Per-tenant/customer cohort restore.
- Per-user-journey restore.

If a critical cohort has not been checked, do not declare full recovery.

## 7. Timeline Event Model

To compute metrics consistently, store lifecycle timestamps as event records rather than just `created_at` and `closed_at`.

### 7.1. Suggested Event Timestamps

| Field/Event | Meaning |
|---|---|
| `impact_started_at` | User/service impact began (may be estimated). |
| `first_signal_at` | Earliest telemetry reflecting failure. |
| `alert_fired_at` | Alert rule transitioned to firing. |
| `alert_delivered_at` | Notification sent to channel/on-call. |
| `acknowledged_at` | Responder acknowledged. |
| `declared_at` | Incident declared/assigned severity. |
| `contained_at` | Propagation/blast radius limited. |
| `mitigated_at` | Mitigation achieved defined outcome. |
| `repair_verified_at` | Technical repair verified. |
| `service_restored_at` | User-facing service met recovery criteria. |
| `data_recovered_at` | Data/business reconciliation met criteria. |
| `resolved_at` | Incident closure criteria satisfied. |
| `closed_at` | Administrative record closure (may follow resolved). |

### 7.2. Not Every Event Exists for Every Incident

An incident may:

- Have no repair (failover/mitigation only).
- Need no data recovery.
- Reach service restored before repair.
- Be declared before impact onset is determined.
- Resolve before postmortem/follow-ups finish.

Never populate fake timestamps to avoid `NULL`. Use `not_applicable`, `unknown`, or `pending` states as appropriate.

### 7.3. Event Time vs. Ingestion Time

Store both:

- When the event actually happened (event time).
- When the system received/logged the event (ingestion/recorded time).

The gap matters when alerts/logs arrive late or clocks drift.

### 7.4. Clock Skew and Timezones

- Standardize timestamp storage in UTC.
- Preserve source timezones if needed for audit.
- Synchronize clocks across telemetry producers.
- Record precision and known clock skew.
- Never mix local time and UTC in one calculation.

### 7.5. Timestamp Corrections

If impact onset is re-estimated after investigation:

- Retain both original value and revised value.
- Record source/reason.
- Log who confirmed and edit timestamp.
- Recompute metrics under the definition version.

Never silently alter metric history.

## 8. Computing Durations Correctly

For each incident and metric definition, basic duration is:

\[
T_i = t_{\text{stop},i} - t_{\text{start},i}
\]

Units may be seconds, minutes, or hours. Store durations in a standard base unit (e.g., milliseconds or seconds) and format only for display.

### 8.1. Mean

For N qualifying incidents:

\[
\text{Mean TTR} = \frac{\sum_{i=1}^{N} T_i}{N}
\]

Mean is pulled upward by a few very long incidents. It is useful for average total time per incident, yet poorly represents a "typical incident" under skewed distributions.

### 8.2. Median and Percentiles

- **Median (p50):** half of incidents have duration at or below this value.
- **p75/p90/p95:** expose the distribution tail.
- **Maximum:** useful for spotting outliers, though sensitive to small samples.

Report mean alongside median and an appropriate percentile. Never replace mean with median while keeping the "MTTR" label unchanged.

### 8.3. Never Take the Average of Averages

If Team A has 5 incidents with mean 10 minutes and Team B has 50 incidents with mean 40 minutes, overall mean is not (10 + 40)/2. Divide total duration by total incident count:

\[
\bar{T}_{all} =
\frac{5 \times 10 + 50 \times 40}{55}
\]

If you only have team means without counts, you cannot calculate the true organization-wide mean.

### 8.4. Weight by Incident or by User Impact?

Mean per incident weights minor incidents and major outages equally. If the goal is total user exposure time, use another metric such as customer-impact minutes or affected-operation duration. Never silently weight MTTR by affected users.

## 9. Population and Denominator

A metric is more than its numerator. Define which incidents enter the denominator.

### 9.1. Inclusion Rules

Specify:

- Which severities count?
- Production incidents only, or staging too?
- Which services are in scope?
- Does a major incident count once or split per service?
- Incidents resolved in the period or started in the period?
- How are reopened incidents treated?
- Are duplicate/linked incidents merged?

### 9.2. Reporting Window: Opened or Resolved?

Two choices answer two questions:

- **Resolved in period:** incidents with a stop event in the period. Easy to compute complete durations, yet omits long ongoing incidents.
- **Started in period:** incidents that began in the period. Ongoing ones lack stop events and require censoring rules.

State the choice clearly on dashboards.

### 9.3. Severity Mix

MTTR can shift simply because the proportion of SEV-1/SEV-2/SEV-3 changes. Fewer major incidents this quarter lowers mean even if response per severity did not improve.

Segment reports by:

- Severity.
- Service/business criticality.
- Failure category.
- Region/cohort.
- Customer impact level.
- Detection source.

### 9.4. Service-Specific Clocks

A major incident can hit multiple services that recover at different times. You can measure:

- Incident-level recovery: entire incident scope meets closure/recovery.
- Service-level recovery: each service meets recovery criteria.
- Journey-level recovery: each user journey achieves outcome.

Do not count one incident three times in total incident count when computing incident-level MTTR. If computing service-level, name the metric accordingly.

## 10. Open Incidents and Right-Censoring

Incidents still unresolved at report time have incomplete durations. Dropping them biases dashboards downward.

### 10.1. Right-Censored Observations

If an incident started at 09:00 and remains open at 10:00, we know duration is at least 60 minutes, without knowing the stop time. This is a right-censored observation.

Do not record 60 minutes as if the incident ended. Neither drop it silently without reporting.

### 10.2. Reporting Open Incidents Separately

Display:

- Open count.
- Current age (elapsed so far).
- Severity.
- Oldest open incident.
- Number of incidents exceeding recovery targets.
- Incidents censored within the reporting window.

### 10.3. Survival Analysis for Deep Analysis

With large populations and many open incidents, survival analysis (e.g., Kaplan–Meier) estimates the probability an incident remains unrecovered over time, accounting for censored observations. Use analysts who understand the assumptions and cohorts; do not boil a Kaplan–Meier curve down to a simplistic MTTR number.

### 10.4. Incidents That Never Recover

If a service is decommissioned, workloads are migrated, or an incident is superseded, define terminal states. Never automatically treat administrative closure as recovery.

## 11. Reopened Incidents, Recurrence, and Duplicate Records

An incident may be marked resolved and then user impact returns.

### 11.1. Reopen

When the same failure/impact returns within a defined window:

- Reopen the same incident, or
- Create a linked incident if scope/failure mode changed.
- Log the reopen event and reason.
- Never delete the prior resolved timestamp.

Metrics should store intervals:

- Initial impact → first restore.
- Reopen → second restore.
- Total user-impact time across actual disruption intervals.

### 11.2. Flapping Services

If a service repeatedly crosses and falls below the recovery threshold, do not stop the clock on a brief 1-minute green blip. Use a sustained recovery window and log regressions.

### 11.3. Merge/Duplicate

Two tickets may describe one incident, or one incident may span multiple service records. Define a canonical incident ID and linked records. Avoid double-counting.

### 11.4. Recurrence After Closure

If the same root cause recurs after closure, it may be a new incident linked as a recurrence. Per-incident MTTR stays separate; recurrence rate measures prevention/learning effectiveness separately.

## 12. Wall-Clock Time, Active Work Time, and Pause Rules

In incident management, elapsed wall-clock time and human hands-on time are two different quantities.

### 12.1. Wall-Clock Elapsed

Measures actual elapsed time from start to stop, including:

- Waiting for approval.
- Waiting on vendors.
- Waiting for maintenance windows.
- Overnight/weekends.
- Shift handoffs.
- Idle periods without active edits.

This is usually the right lens for evaluating user/service recovery.

### 12.2. Active Work Time

Measures actual engineering effort, useful for capacity planning and process improvement. It never replaces wall-clock recovery time.

### 12.3. Should You Pause the Clock While Waiting on a Vendor?

Never pause the user-impact clock. Users remain impacted while waiting on a vendor.

You can track separately:

- Vendor wait duration.
- Approval wait duration.
- Maintenance-window wait.
- Internal execution time.

This exposes dependency delays without hiding user impact time.

### 12.4. Business Hours vs. 24x7

A service may have business-hours support coverage while user impact still occurs off-hours. If computing business-hours response time, name it separately and keep the elapsed clock.

### 12.5. Pausing Clocks for Planned Work

If an incident transitions into planned maintenance, record state and scope. Never pause arbitrarily to improve MTTR. Only exclude planned windows if the metric contract specifies it and report elapsed customer-impact duration alongside it.

## 13. Metrics Complementary to MTTR

MTTR does not explain the full lifecycle. Operational dashboards should combine clocks:

| Metric | Conceptual Formula | Question |
|---|---|---|
| **MTTD** | Impact/signal onset → detection | How long to recognize? |
| **MTTA** | Alert delivered → acknowledged | How long until claimed? |
| **Time to declare** | Detection → incident declared | How long to activate response structure? |
| **Time to contain** | Impact onset → blast radius limited | How long to stop propagation? |
| **Time to mitigate** | Impact onset → mitigation effective | How long to reduce impact? |
| **Time to repair** | Defined repair start → repair verified | How long for technical fix? |
| **Time to restore service** | Impact onset → service recovery | How long until user journey recovers? |
| **Time to recover data** | Affected record → data/business recovery | How long until state reconciles? |
| **Time to resolve** | Incident start → closure criteria | How long until incident meets closure criteria? |

### 13.1. Do Not Confuse MTTD and MTTA

MTTD ends when the failure is detected. MTTA ends when on-call acknowledges the alert. An alert can fire in seconds while page delivery/ack takes minutes; keep these two metrics separate.

### 13.2. Containment May Precede Mitigation or Restore

Containment limits propagation/blast radius. Mitigation reduces user impact. Restore returns service to recovery thresholds. Milestones may sit close together without being synonymous.

### 13.3. Data Recovery Is an Independent Clock

In event-driven or financial systems, service availability often recovers much faster than reconciliation. Report it separately so residual business risk is not masked.

## 14. Do Not Optimize MTTR by Encouraging Perverse Behavior

Metrics turned into targets get gamed when definitions or incentives are weak.

### 14.1. Ways MTTR Gets Inflated/Deflated Without Real Recovery

- Starting the clock at declaration instead of impact onset.
- Stopping the clock as soon as a hotfix deploys.
- Closing incidents after one green minute on the SLI.
- Moving data reconciliation to another ticket without reporting it.
- Downgrading severity so incidents vanish from major-incident metrics.
- Splitting one long incident into several small incidents.
- Pausing the clock during vendor waits while user impact continues.

### 14.2. Guardrails

- Publish clock contracts.
- Retain original timestamps and edit histories.
- Track reopened incidents.
- Report open/censored incidents.
- Segment by severity/service.
- Measure service and data recovery separately.
- Pair customer-impact minutes and recurrence.
- Review outliers, not just means.

### 14.3. Never Rank Individuals by MTTR

MTTR depends on severity, architecture, dependencies, traffic, detection quality, and customer impact. Use it to improve systems and teams—never for simplistic individual praise or punishment.

## 15. Service Recovery Criteria Must Be Predefined

Without predefined recovery criteria, stop timestamps get picked arbitrarily mid-incident.

### 15.1. Recovery Contract

A service recovery contract should state:

- User journey/SLI.
- Threshold and observation window.
- Region/tenant/client cohort.
- Minimum sample/coverage.
- Error/latency/availability conditions.
- Dependency health.
- Queue/backlog limits.
- Relevant data invariants.
- Authorized confirming owner.

### 15.2. Checkout Example

> Checkout is considered restored when logical checkout success meets its approved SLO for 15 consecutive minutes, with minimum sample count per policy, across in-scope regions and client cohorts; pending/unknown payments past deadline are not counted as success; telemetry freshness meets requirements; and no unhandled duplicate/missing payment effects remain.

Fifteen minutes is illustrative. Observation windows must reflect traffic, retry horizons, and business behavior.

### 15.3. Service Restored and Incident Resolved Can Differ

The service owner may confirm service restored while the IC keeps the incident in Monitoring until backlog/data/security checks finish. Dashboards must display both states separately.

### 15.4. Recovery Criteria Need Owners

Service owners own SLI/service outcomes; data owners verify data integrity; security owners verify security assessments when applicable; ICs coordinate closure per policy.

## 16. Severity, Impact, and Cohort Segmentation

MTTR cannot be compared fairly across incidents without understanding severity and scope.

### 16.1. Minimum Segmentation

- Severity at incident time (and final severity if changed).
- Service/critical journey.
- Failure category.
- Region/zone.
- Customer/tenant cohort.
- Detection source.
- Business hours/24x7 if measuring response coverage.
- Data/security impact flag.

### 16.2. Severity Reclassification

Severity may be upgraded or downgraded as new evidence arrives. Store:

- Initial severity.
- Severity history and timestamps.
- Final severity.
- Reason/approver.

Choose explicitly whether reports group by initial or final severity. Display both if reclassification makes historical shifts confusing.

### 16.3. Do Not Lump All Severities Under One Target

SEV-1 requires different response structure and escalation than SEV-3. An aggregate MTTR may serve portfolio reporting, yet never replaces per-severity percentiles/means.

### 16.4. Affected Cohorts

If an incident hits one large tenant, per-incident duration hides total customer impact. Add:

- Affected tenants/users.
- Affected logical operations.
- Customer-impact minutes.
- Affected regions/journeys.

Never use these figures as MTTR weights unless defined explicitly as a distinct metric.

## 17. Customer-Impact Duration and Customer-Impact Minutes

Service degradation duration and total exposure volume are not the same.

### 17.1. Incident Impact Duration

Measures from first user impact until recovery of the defined cohort/scope. If impact rolls across cohorts, there may be multiple start/stop intervals.

### 17.2. Customer-Impact Minutes

Another metric estimates exposure:

\[
\text{Customer-impact minutes} =
\sum_{c} \text{Affected customers}_{c}
\times \text{Impact minutes}_{c}
\]

This is estimated total exposure, not MTTR. An incident affecting 10,000 users for 5 minutes yields 50,000 customer-impact minutes.

### 17.3. Partial Degradation

Services do not only fail binary up/down:

- 10% of requests fail.
- One tenant suffers starvation.
- p99 latency exceeds business deadlines.
- Only mobile checkout fails.

Recovery start/stop must rely on SLI/cohort thresholds rather than simple binary up/down checks.

### 17.4. Impact Intervals

When impact rises and drops repeatedly, store individual intervals instead of one start/stop pair. Report:

- Total impacted duration.
- First impact to final sustained recovery.
- Number of regressions/reopens.

Pick the metric matching your question and avoid double-counting overlapping intervals.

## 18. Dashboard for Recovery-Time Metrics

A dashboard should reveal the full lifecycle rather than one MTTR tile.

### 18.1. Executive View

- Mean/median/p90 time to restore service.
- Time to contain.
- Time to recover data/business state.
- Open incidents and oldest age.
- Reopened incident rate.
- Customer-impact minutes.
- Severity distribution.
- Reporting window and denominator.

### 18.2. Operational View

- Detection → acknowledgement → declaration.
- Declaration → containment.
- Containment → mitigation.
- Mitigation → service restore.
- Service restore → data recovery.
- Data recovery → incident resolve.
- Active/open incidents by elapsed age.
- Vendor/approval wait durations.

### 18.3. Distribution View

Use histograms, box plots, or percentile trends to spot:

- Long-tail incidents.
- Outliers.
- Severity mix changes.
- Service cohorts with slow recovery.
- Reopens/regressions.

### 18.4. Annotate Changes

Mark:

- Severity policy changes.
- Clock definition/version changes.
- Incident tooling migrations.
- Newly included services/cohorts.
- Timestamp backfills/corrections.
- Metric instrumentation changes.

When definitions change, do not draw a continuous trend line as if points share identical semantics.

## 19. Illustrative PromQL for Repair/Restore/Recovery Clocks

Metric names below are illustrative. Instrument event durations when clocks complete; never derive durations by subtracting two gauges with mismatched semantics.

### 19.1. Mean Time to Restore Service

Assuming instrumentation emits a histogram when each incident service-scope achieves recovery:

~~~promql
sum by (severity) (
  increase(incident_time_to_restore_service_seconds_sum[30d])
)
/
clamp_min(
  sum by (severity) (
    increase(incident_time_to_restore_service_seconds_count[30d])
  ),
  1
)
~~~

This gives the mean of observations recorded over 30 days, not necessarily incidents started in those 30 days. The metric contract must specify inclusion by completion time vs. start time.

### 19.2. p90 Time to Restore Service

~~~promql
histogram_quantile(
  0.90,
  sum by (le, severity) (
    rate(incident_time_to_restore_service_seconds_bucket[30d])
  )
)
~~~

With small incident counts, 30-day `rate` can be unstable. Consider `increase` over an appropriate reporting window and display sample count.

### 19.3. Mean Time to Repair

~~~promql
sum by (service) (
  increase(incident_time_to_repair_seconds_sum[30d])
)
/
clamp_min(
  sum by (service) (
    increase(incident_time_to_repair_seconds_count[30d])
  ),
  1
)
~~~

This is only meaningful when repair start/stop are explicitly defined and incidents involving repairs are consistently instrumented.

### 19.4. Open Incident Age

~~~promql
max by (severity, service) (
  incident_open_age_seconds
)

sum by (severity, service) (
  incident_open{state="open"}
)
~~~

Age gauges must update continuously from the canonical start event. Open age is elapsed so far, not completed MTTR.

### 19.5. Recovery Backlog Age

~~~promql
max by (service, queue, region) (
  recovery_queue_oldest_age_seconds
)

sum by (service, region) (
  recovery_operations{state="unknown"}
)
~~~

This is a data/business recovery signal and should not be mixed with service restore duration.

### 19.6. No-Data Guardrails

~~~promql
absent(incident_time_to_restore_service_seconds_count)

max by (service) (
  time() - last_incident_metric_update_timestamp_seconds
)
~~~

Missing or stale metrics may stem from zero new incidents, broken instrumentation, or scrape failures. Distinguish expected inactivity from telemetry failure via pipeline heartbeats.

## 20. SQL for Duration and Distribution Calculations

Example using a hypothetical PostgreSQL schema:

- `incidents`: `incident_id`, `service`, `severity_initial`, `severity_final`, `state`, `impact_started_at`, `alert_delivered_at`, `acknowledged_at`, `contained_at`, `repair_verified_at`, `service_restored_at`, `data_recovered_at`, `resolved_at`, `closed_at`.
- `incident_events`: `incident_id`, `event_type`, `event_at`, `recorded_at`, `source`, `confidence`.

### 20.1. Mean/Median/p90 Service Restore for Incidents Resolved in Period

~~~sql
WITH completed AS (
    SELECT
        incident_id,
        service,
        COALESCE(severity_final, severity_initial) AS severity,
        EXTRACT(EPOCH FROM (service_restored_at - impact_started_at))
            AS restore_seconds
    FROM incidents
    WHERE service_restored_at >= :period_start
      AND service_restored_at < :period_end
      AND impact_started_at IS NOT NULL
      AND service_restored_at >= impact_started_at
)
SELECT
    service,
    severity,
    COUNT(*) AS incident_count,
    AVG(restore_seconds) AS mean_restore_seconds,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY restore_seconds)
        AS median_restore_seconds,
    percentile_cont(0.90) WITHIN GROUP (ORDER BY restore_seconds)
        AS p90_restore_seconds
FROM completed
GROUP BY service, severity
ORDER BY service, severity;
~~~

This cohort is filtered by `service_restored_at` in the period. For incidents started in the period, update the cohort filter and handle incidents without stop events separately.

### 20.2. Comparing Repair, Service Restore, and Data Recovery

~~~sql
SELECT
    incident_id,
    service,
    EXTRACT(EPOCH FROM (repair_verified_at - impact_started_at))
        AS time_to_repair_seconds,
    EXTRACT(EPOCH FROM (service_restored_at - impact_started_at))
        AS time_to_restore_service_seconds,
    EXTRACT(EPOCH FROM (data_recovered_at - impact_started_at))
        AS time_to_recover_data_seconds,
    EXTRACT(EPOCH FROM (resolved_at - impact_started_at))
        AS time_to_resolve_incident_seconds
FROM incidents
WHERE impact_started_at IS NOT NULL
ORDER BY impact_started_at DESC;
~~~

`NULL` may mean not applicable, unknown, or still pending; production schemas should include status/quality flags to distinguish them.

### 20.3. Listing Open Incidents and Elapsed Age

~~~sql
SELECT
    incident_id,
    service,
    severity_initial,
    state,
    impact_started_at,
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - impact_started_at))
        AS elapsed_age_seconds
FROM incidents
WHERE state IN ('open', 'monitoring')
  AND impact_started_at IS NOT NULL
ORDER BY elapsed_age_seconds DESC;
~~~

Elapsed age must never enter mean completed duration as a finished observation.

### 20.4. Reopen Events

~~~sql
SELECT
    incident_id,
    COUNT(*) FILTER (WHERE event_type = 'reopened') AS reopen_count,
    MIN(event_at) FILTER (WHERE event_type = 'reopened') AS first_reopened_at,
    MAX(event_at) FILTER (WHERE event_type = 'reopened') AS last_reopened_at
FROM incident_events
GROUP BY incident_id
HAVING COUNT(*) FILTER (WHERE event_type = 'reopened') > 0;
~~~

### 20.5. Data Recovery Gap After Service Restore

~~~sql
SELECT
    incident_id,
    service,
    EXTRACT(EPOCH FROM (data_recovered_at - service_restored_at))
        AS data_recovery_gap_seconds
FROM incidents
WHERE service_restored_at IS NOT NULL
  AND data_recovered_at IS NOT NULL
  AND data_recovered_at >= service_restored_at
ORDER BY data_recovery_gap_seconds DESC;
~~~

This gap shows how long data recovery continued after service restore; it is not total time-to-recover-data.

## 21. Data Model and Metric Contract

Separate incident records, lifecycle events, and duration observations.

### 21.1. Incident Entity

Attributes:

- Incident ID/canonical ID.
- Service(s), severity history.
- Start estimate/source/confidence.
- Impact scope/cohorts.
- Current state.
- Linked incidents/recurrences.
- Owner/IC.

### 21.2. Event Entity

Each lifecycle event:

- Incident ID.
- Event type.
- Event time.
- Recorded time.
- Actor/source.
- Scope.
- Confidence/quality.
- Correction history.

### 21.3. Duration Observation

Each duration observation requires:

- Metric name/version.
- Start event/time.
- Stop event/time.
- Duration/unit.
- Service/cohort/severity.
- Inclusion status.
- Censoring/status.
- Data quality/confidence.

### 21.4. Do Not Store Only a Single MTTR Column

A lone `mttr_minutes` column loses critical context:

- Is R repair or restore?
- Did it start at impact or declare?
- Does it include data recovery?
- Which metric definition version?
- How were open incidents excluded?

Store raw timestamps/events and derive durations via versioned contracts.

## 22. Metric Contract Template

~~~yaml
metric:
  name: time_to_restore_service
  display_name: 'Time to restore service'
  purpose: 'Measure user-facing service recovery after confirmed impact'
  unit: seconds
  start_event:
    field: impact_started_at
    definition: 'First confirmed user-facing impact in the incident scope'
    estimated_allowed: true
    confidence_required: true
  stop_event:
    field: service_restored_at
    definition: 'Recovery criteria met for the affected service/cohort'
    sustained_window: 'Defined by service recovery policy'
  population:
    severity:
      - SEV1
      - SEV2
    environment: production
    cohort: 'Incidents with service restoration completed in reporting window'
  exclusions:
    - 'Duplicate incident records merged into canonical incident'
    - 'Non-production events'
  open_incidents:
    treatment: 'Report elapsed age separately; do not treat as completed duration'
  aggregation:
    primary: mean
    additional:
      - median
      - p90
      - sample_count
  segmentation:
    - service
    - severity_final
    - region
    - failure_category
  quality:
    require_source_timestamps: true
    preserve_corrections: true
    no_data_is_zero: false
  owner: 'Reliability engineering'
  definition_version: 1
~~~

### 22.1. Metric Contracts Must Be Versioned

If you change start/stop semantics, denominator, or severity mapping, bump the definition version and annotate dashboards. Never compare periods with mismatched semantics without explanation.

### 22.2. Metric Owner

The owner is responsible for:

- Definition and business purpose.
- Data sources/quality.
- Instrumentation.
- Review cadence.
- Dashboards/alerts.
- Change log.

## 23. Case Study: MTTR Drops While Data Recovery Climbs

### 23.1. Scenario

A payment provider times out during peak traffic. Retry amplification saturates the outbound pool. The team reduces concurrency and rolls back config, restoring checkout rapidly. However, several logical payment operations were captured by the provider without the service receiving confirmation.

**Hypothetical Timeline:**

| UTC Time | Event |
|---|---|
| 09:00 | First confirmed checkout impact. |
| 09:04 | Alert fired. |
| 09:07 | Incident declared. |
| 09:15 | Concurrency reduction limits propagation. |
| 09:20 | Hotfix deployed. |
| 09:25 | Checkout SLI restored and sustained. |
| 12:10 | Payment reconciliation completed for incident cohort. |
| 13:00 | Incident closure criteria accepted. |

### 23.2. Durations

| Metric | Duration |
|---|---:|
| Time to detect | 4 minutes |
| Detection to declaration | 3 minutes |
| Time to contain | 15 minutes |
| Time to repair | 20 minutes |
| Time to restore service | 25 minutes |
| Time to recover data | 190 minutes |
| Time to resolve incident | 240 minutes |

### 23.3. What a Poor Dashboard Says

If the dashboard only reads "MTTR = 25 minutes", leadership may think everything finished. Using `resolved_at` gives MTTR = 240 minutes, hiding that checkout recovered at minute 25.

### 23.4. What a Good Dashboard Says

- Service restore: 25 minutes.
- Data recovery: 190 minutes.
- Incident resolve: 240 minutes.
- Repair verified: 20 minutes.
- Residual follow-up actions: tracked separately.

### 23.5. Governance Decisions

Do not force every team to optimize one MTTR. Identify which outcome you want to improve:

- Reduce user downtime → time to restore service.
- Reduce fix implementation time → time to repair.
- Reduce financial/data exposure → time to recover data/business state.
- Reduce incident coordination tail → time to resolve/close.

## 24. Common Mistakes When Using MTTR

| Mistake | Consequence | Fix |
|---|---|---|
| Using MTTR without clarifying R. | Teams measure different outcomes. | Use full names and metric contracts. |
| Starting clock at declaration. | Misses pre-declaration impact. | Report impact-to-restore and declare-to-response separately. |
| Stopping clock at fix deploy. | Confuses repair with recovery. | Verify user-facing SLIs. |
| Stopping after one green minute. | Hides flapping/regressions. | Use appropriate observation window. |
| Skipping data reconciliation. | Hides business/data impact. | Measure time to recover data separately. |
| Dropping open incidents. | Biases mean downward. | Report open count/elapsed age; handle censoring. |
| Mixing severities. | Severity mix hides trends. | Segment by severity/service. |
| Average of averages. | Incorrect org-wide mean. | Sum durations divided by count. |
| Pausing while waiting on vendor. | Hides user-impact elapsed time. | Measure wall-clock and wait components separately. |
| Closing early to hit targets. | Perverse incentives. | Enforce closure criteria and reopen tracking. |
| Looking only at mean. | Long tails are hidden. | Track median/p90/distributions. |
| Changing definitions unannotated. | Trends become incomparable. | Version metric contracts. |

## 25. Summary of Clock Contracts Before Adding to Dashboards

Before publishing a metric, confirm that start/stop events match the desired outcome and population. Time to repair must end at repair verification; time to restore service must end when user-facing recovery criteria are satisfied; time to recover data must end when business/data invariants are verified; time to resolve must follow closure policy.

These clocks can end at different times. Store lifecycle timestamps individually, report completed durations alongside open-incident elapsed age, segment by severity/service/cohort, and state the definition version. The next sections turn these principles into governance, dashboards, and improvement workflows.

## 26. Metric Review and Governance

Recovery-time metrics influence goals across service teams, SRE, and leadership. Manage their definitions and usage like a data product.

### 26.1. Roles

| Role | Responsibility |
|---|---|
| **Metric owner** | Defines outcome, clocks, population, and aggregation. |
| **Incident management owner** | Ensures lifecycle events are logged consistently. |
| **Service owner** | Confirms recovery criteria and service scope. |
| **Data/platform owner** | Ensures event timestamps and telemetry quality. |
| **Reliability lead** | Reviews trends, outliers, and metric interpretation. |
| **Leadership** | Uses metrics to prioritize improvements without creating gaming incentives. |

### 26.2. Review Cadence

- Monthly: sample counts, distributions, open incidents, data quality.
- Quarterly: clock definitions, severity mix, service cohorts, metric usefulness.
- After major incidents: timestamp corrections, reopen events, recovery criteria gaps.
- After tooling migrations: event mappings, backfills, comparability.

### 26.3. Definition Change Process

When changing definitions:

1. Document shortcomings of the old definition.
2. Propose new start/stop/population rules.
3. Back-test on a historical sample if feasible.
4. Compare old vs. new series and quantify impact.
5. Version the metric contract.
6. Annotate dashboards/reports.
7. Communicate to consumers.

Never alter a definition mid-period and compare before/after as the same metric.

### 26.4. Auditability

Every key duration figure should trace back to:

- Incident ID.
- Start/stop events.
- Source timestamps.
- Corrections.
- Definition version.
- Inclusion/exclusion reason.

### 26.5. Privacy and Access

Aggregate dashboards do not need to expose raw customer identifiers. Links to incident evidence must obey access policies; metric labels must not contain PII or high-cardinality identifiers.

## 27. Using Recovery-Time Metrics to Build the Right Capabilities

A long duration alone does not tell you what to fix. Inspect each clock segment.

### 27.1. If Time to Detect Is High

Inspect:

- SLI coverage.
- Alert thresholds/evaluation windows.
- Telemetry freshness/no-data checks.
- Synthetic monitoring.
- Dependence on customer reports.
- Service ownership.

### 27.2. If Time to Acknowledge Is High

Inspect:

- On-call coverage.
- Paging delivery.
- Escalation policies.
- Alert routing/ownership.
- Alert fatigue.
- Handoff/timezone coverage.

### 27.3. If Time to Contain Is High

Inspect:

- Blast-radius controls.
- Runbook action clarity.
- Permission/JIT/approval delays.
- Safe degraded modes.
- Decision rights.
- Dependency isolation.

### 27.4. If Time to Repair Is High

Inspect:

- Reproduction/debugging capability.
- Deployment/rollback pipelines.
- Change risk.
- Test environments/data.
- Code ownership.
- Vendor/third-party fix dependencies.

### 27.5. If Time to Restore Service Is High Despite Fast Repair

Inspect:

- Cache/config propagation.
- Traffic shifting.
- Queue drain/capacity.
- Dependency recovery.
- Canary/observation windows.
- User journey verification.

### 27.6. If Data Recovery Time Is High

Inspect:

- Stable operation references.
- Idempotency/replay semantics.
- Reconciliation automation.
- Ledger/provider access.
- Exception ownership.
- Manual review throughput.
- Data correctness evidence.

### 27.7. If Time to Resolve Lingers After Service Recovery

Inspect:

- Are closure criteria too vague?
- Do security/data reviews have owners and SLAs?
- Are customer communications still open?
- Is evidence/handoff missing?
- Is the incident record waiting on administrative closure?

Do not optimize by skipping mandatory steps; clarify ownership and parallelize work where safe.

## 28. Quick Runbook: Defining and Reporting MTTR

~~~text
1. NAME THE OUTCOME
   Repair, service restore, data recovery or incident resolve?

2. DEFINE THE CLOCK
   Exact start event and stop event.

3. DEFINE THE POPULATION
   Severity, service, environment, cohort and reporting window.

4. DEFINE OPEN/REOPEN RULES
   Completed, censored, reopened, merged and not-applicable.

5. PRESERVE RAW EVENTS
   Event time, recorded time, source, confidence and correction history.

6. CALCULATE DISTRIBUTION
   Mean, median, p90 and sample count; avoid average of averages.

7. SEGMENT
   Severity, service, failure category, region and data/business impact.

8. SHOW COMPLEMENTARY CLOCKS
   Detect, acknowledge, declare, contain, mitigate, repair,
   restore service, recover data and resolve.

9. EXPOSE RESIDUAL IMPACT
   Open incident age, backlog, unknown outcomes and customer-impact minutes.

10. REVIEW THE CAUSES
    Identify which lifecycle segment contributes most to elapsed time.

11. GOVERN THE DEFINITION
    Version contract, annotate changes and assign an owner.
~~~

### Pre-Publication Checklist

- [ ] Has MTTR been explicitly expanded to repair/restore/resolve?
- [ ] Does the start event fit the outcome?
- [ ] Does the stop event have recovery/closure criteria?
- [ ] Is impact onset uncertainty preserved?
- [ ] Are wall-clock and active work time separated?
- [ ] Are open incidents/censoring reported?
- [ ] Are rules defined for reopened/merged incidents?
- [ ] Are severities/services/cohorts segmented?
- [ ] Is mean paired with median/p90/sample count?
- [ ] Is average of averages avoided?
- [ ] Is data recovery measured separately when needed?
- [ ] Are no-data and missing timestamps kept distinct from zero?
- [ ] Is metric definition/version traceable?

## 29. Self-Check Exercises and Answers

### Exercise 1 — What Is MTTR?

A dashboard shows MTTR = 24 minutes without stating what R stands for. Is that enough to evaluate reliability?

**Answer:** No. You need to know whether it is repair, restore/recovery, or resolve; start/stop events, population, and outcome.

### Exercise 2 — Repair vs. Restore

A hotfix deploys in 10 minutes, yet checkout SLI returns to target after 25 minutes. Which two metrics should be logged?

**Answer:** Time to repair and time to restore service. Do not stop the restore clock at deployment time.

### Exercise 3 — Service vs. Data Recovery

The API is healthy, yet 500 payment operations remain pending/unknown. Does service restored mean incident resolved?

**Answer:** Not necessarily. Service restore and data/business recovery are separate clocks; closure policy governs resolve.

### Exercise 4 — Start Time

User impact starts at 09:00, alert fires at 09:05, incident declared at 09:10. Where should time to restore service start?

**Answer:** At first confirmed user impact if measuring user-facing recovery. Detection/declaration delays are measured separately.

### Exercise 5 — Stop Time

A pipeline deploys a fix successfully, yet the backlog has not drained. Can you stop time to restore service?

**Answer:** Only if service recovery criteria exclude backlog and user journeys pass. If backlog still harms user/business outcomes, criteria are unmet.

### Exercise 6 — Vendor Wait

An incident waits 2 hours on a vendor. Should the elapsed user-impact clock be paused?

**Answer:** No. Report wall-clock elapsed duration and track the vendor-wait component separately.

### Exercise 7 — Mean of Means

Team A has 2 incidents, mean 10 minutes; Team B has 8 incidents, mean 30 minutes. Overall mean?

**Answer:** (2×10 + 8×30) / 10 = 26 minutes, not 20 minutes.

### Exercise 8 — Severity Mix

Company-wide MTTR fell because there were no SEV-1s this quarter. Can you conclude response improved?

**Answer:** Not yet. Compare within severities/services and inspect population mix.

### Exercise 9 — Open Incident

An incident has been open 90 minutes and has not restored. Should 90 minutes enter mean completed MTTR?

**Answer:** No, do not treat it as a completed observation. Report elapsed age and right-censored status separately.

### Exercise 10 — Reopen

An incident resolves and impact returns 5 minutes later. Should the old resolved timestamp be deleted?

**Answer:** No. Log a reopen event, preserve history, and apply reopen/linked-incident rules consistently.

### Exercise 11 — Median

One 20-hour incident spikes the mean while the median barely moves. What does this tell you?

**Answer:** The distribution has a long tail/outlier. Report both mean and median/p90 and investigate the long incident; never drop outliers arbitrarily.

### Exercise 12 — MTTA vs. MTTD

An alert fires in 1 minute, yet on-call acknowledges 8 minutes later. Which metric is long?

**Answer:** Detection time is ~1 minute under suitable start semantics; acknowledgement time from delivery to ack is 8 minutes. Keep both clocks separate.

### Exercise 13 — Containment

Blast radius is limited at minute 12; service restores at minute 25. Are containment time and restore time equal?

**Answer:** No. Containment limits propagation; restore is user-facing recovery.

### Exercise 14 — Uncertain Impact Onset

Telemetry only proves impact started in 09:00–09:05. What start time should be recorded?

**Answer:** Log estimated onset/range, source/confidence, and the calculation point-selection policy; retain uncertainty for sensitivity analysis.

### Exercise 15 — Administrative Close

An incident record closes at 17:00, while service restored at 10:00 and resolve criteria passed at 11:00. What is time to resolve?

**Answer:** On the resolve clock, from start to 11:00. 17:00 is administrative close time, reported separately.

### Exercise 16 — Customer Impact

Incident A impacts 10,000 users for 5 minutes; Incident B impacts 100 users for 60 minutes. What are per-incident MTTR and exposure?

**Answer:** Durations are 5 and 60 minutes respectively; customer-impact minutes are 50,000 and 6,000 respectively, tracked as a separate exposure metric.

### Exercise 17 — No-Data

A dashboard shows zero recovery observations this month. Can you report MTTR = 0?

**Answer:** No. There may have been zero qualifying incidents or broken instrumentation. Report no observations/no-data and check the pipeline.

### Exercise 18 — Definition Change

Starting this month, start time moves from incident declared to impact onset. Can you compare the trend directly with last month?

**Answer:** Not without annotating or recomputing. Version the contract, run parallel calculations, or mark the break in series.

### Exercise 19 — Data Recovery Gap

Service restores at minute 20; data recovers at minute 200. How long is the post-restore data recovery gap?

**Answer:** 180 minutes. Total time to recover data from impact onset is 200 minutes.

### Exercise 20 — Choosing a Metric for an Objective

Leadership wants to cut the time users cannot complete checkout. Should you track repair time or service restore time?

**Answer:** Time to restore service from first confirmed user impact to recovery criteria. Repair time is a supporting metric for technical fix progress.

## 30. Conclusion

MTTR only has meaning when you know whether R means repair, service restore/recovery, or incident resolve. An incident can be technically repaired before user journeys recover, services can recover before data reconciles, and active incident response can resolve before long-term corrective actions finish if those actions are properly handed off.

Define clock contracts with start events, stop events, scope, population, denominator, open-incident handling, and aggregation. Store lifecycle timestamps rather than a single MTTR column; report mean alongside median/p90 and sample counts; segment by severity/service/cohort; keep open incidents and reopen events visible. Never pause wall-clock user impact for vendor waits, never treat no-data as recovery, and never stop the clock on a single green minute.

Measure time to detect, acknowledge, contain, repair, restore service, recover data, and resolve incidents as complementary outcomes. When dashboards clearly expose each clock and residual impact, organizations can strengthen the exact capability that is weak instead of gaming an ambiguous MTTR number.
