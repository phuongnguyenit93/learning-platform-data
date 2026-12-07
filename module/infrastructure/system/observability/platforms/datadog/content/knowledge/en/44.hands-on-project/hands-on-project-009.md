# Building SLOs, Burn-Rate Alerts, and Incident Drills

This hands-on lab builds an SLO for a lab API, creates alerts based on error-budget burn rate, and runs an incident drill from detection through recovery. The goal is linking user experience to measurements, actionable alerts, and investigation evidence.

A monitor turning `ALERT` does not prove an SLO is well-defined. A monitor returning to `OK` does not erase errors that already happened either. You must understand the measured request population, burn-rate semantics, and response milestones.

This lab uses a request-based SLO. Do not convert failed-request ratios into downtime minutes without explicit assumptions and an appropriate model.

## 1. Lab outcomes and scope

You must deliver an SLI contract, an owned SLO, reconciled metrics, long–short burn-rate alerts, a runbook, a bounded fault scenario, and an exercise report.

Architecture:

    Lab load generator
      → request observation point
        → checkout-api
          → test dependency with fault switch

    Telemetry → Datadog metrics/SLO/monitor
    Logs and traces → investigation evidence

Identities:

    env:lab
    service:checkout-api
    team:commerce
    Route: GET /checkout
    SLO: checkout-availability-lab

Only lab traffic may experience faults. Never use production endpoints or real paging routes to test new configurations.

Record application, Agent/SDK, metric source, and dependency versions. The fault kill switch must operate independently of the tested endpoint, with a clear owner and stop conditions.

If Datadog Incident Management is available, use a lab incident under agreed routing. If not, use an equivalent incident record and document the limit.

## 2. Writing the SLI contract before creating the SLO

| Component | Lab specification |
| --- | --- |
| Eligible request | Valid request to `/checkout` within lab scope |
| Good | Successful outcome per API contract |
| Bad | Eligible request ending in service error or timeout recorded by measurement source |
| Excluded | Health checks and out-of-contract requests, defined upfront |
| Boundary | Perspective of the chosen request observation point |
| Unit | One final outcome per eligible request attempt |
| Owner | `commerce` |

In this lab, success can be HTTP 200. Do not apply one blanket 4xx/3xx rule to every API; base it on the business contract.

Never exclude failed requests from the denominator after an incident occurs. If an attempt was eligible, its failure is part of what must be measured.

Internal retries differ from user-visible attempts. Document the boundary so you neither double-count a single experience nor drop failing attempts that affected users.

Availability and latency are two distinct goals. The main lab measures availability; the extension at the end addresses latency.

## 3. Choosing a source that sees failures

If you count only after the handler returns success, crashes or prior timeouts can vanish. The measurement source must observe the final outcome of the request set.

You can use gateway/access telemetry or another suitable source. In the lab, the load generator provides ground truth for errors and timeouts.

Pseudocode:

    When an eligible request reaches its final outcome:
        if success per contract:
            emit count with sli_outcome:good
        else:
            emit count with sli_outcome:bad

    Each attempt is classified exactly once.

Illustrative metric:

    lab.checkout.sli
    Tags: env, service, sli_outcome
    Count: 1 per outcome
    sli_outcome: good or bad

Never add request ID or Trace ID to metric tags. Details belong in logs/traces; the SLI uses bounded aggregate dimensions.

Measurement sources can fail too. Monitor freshness and traffic volume; missing metrics do not mean every request succeeded.

## 4. Reconciling good/bad with a small dataset

Generate a known outcome set, such as 100 eligible requests: 98 successes, one service error, and one timeout.

    Good = 98
    Bad = 2
    Total = 100
    SLI = 98 / 100 = 98%

Verify health checks do not leak into the set and timeouts are not dropped from the denominator.

Search the metric unfiltered, then add `env`/`service`/`outcome`. Check the metric type and submission normalization. A rate at one point is not the total event count over a window.

Use a complete window and allow for ingestion latency. If counts fail to reconcile, fix the measurement source before building the SLO.

Separate application failures from telemetry failures. Both affect visibility, yet require different troubleshooting.

## 5. Creating a metric-based SLO in Datadog

Metric-based SLOs use `good` and `bad` counts to compute `good / total eligible`. Current creation docs use `good` and `bad` queries; the old total-query definition is legacy. Metrics must use an appropriate type such as `COUNT` or `RATE`. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/)

Illustrative source queries:

    Good:
    sum:lab.checkout.sli{env:lab,service:checkout-api,sli_outcome:good}

    Bad:
    sum:lab.checkout.sli{env:lab,service:checkout-api,sli_outcome:bad}

Inspect the preview and actual ingested data. Both sets must be mutually exclusive and cover all eligible outcomes.

Target configuration:

    Name: Checkout availability — lab
    Target: 99.9%
    Rolling window: 30 days
    Owner: commerce
    Scope: env lab, service checkout-api
    Description: boundary, eligible/good/bad/exclusions
    Tags: env:lab, service:checkout-api, team:commerce

Datadog supports targets and rolling windows alongside status and error budget tracking. Keep scope and window consistent when reading results. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

99.9% is an illustrative target to practice calculations, not a universal recommendation for every service or SLA commitment.

## 6. Calculating the error budget in matching units

    S = 0.999
    Allowed bad fraction = 1 - S = 0.001
    SLI = Good / (Good + Bad)
    Observed bad fraction = Bad / (Good + Bad)

With 100,000 eligible requests:

    Allowed bad = 100,000 × 0.001 = 100 requests

    If Bad = 40:
        Used budget = 40 / 100 = 40%
        Remaining = 60%

This calculates over counts in the evaluated window. In a rolling window, total requests and errors shift as new data enters and old data ages out.

If `Bad = 150` out of 100,000, budget consumed is 150% and remaining is -50%. Never clamp negatives to zero to hide an overrun.

A request-based SLO does not automatically tell you downtime minutes. Traffic fluctuates and units differ; only use time-based calculations when the SLI contract is genuinely time-based.

## 7. Burn rate measures speed, not total budget spent

    B_w = Bad_fraction_in_window_w / (1 - S)

For a 99.9% target:

| Bad fraction in window | Burn rate |
| --- | ---: |
| 0.05% | 0.5 |
| 0.1% | 1 |
| 1% | 10 |
| 1.44% | 14.4 |
| 20% | 200 |

`B = 200` does not mean 200% of the monthly budget was already spent right then. It describes relative burn speed within that window.

Under steady traffic and constant burn assumptions, `T / B` helps visualize how fast a period `T`'s budget would exhaust. Never treat it as an exact forecast of actual remaining budget.

Read burn rate alongside request counts and windows. A low-traffic service can show a massive burn rate from just a handful of failures.

## 8. Using long and short window pairs

Logic for one pair:

    B_long > threshold AND B_short > threshold

The long window confirms meaningful sustained impact; the short window checks whether errors are still ongoing. Never swap `AND` for `OR` within the same pair and expect equivalent behavior.

Multi-window, multi-burn-rate alerting balances detection speed, noise, and alert recovery time; parameters must match your traffic and team response model. [Google SRE: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

Reference pairs for a 30-day target:

| Lab response | Long | Short | Threshold |
| --- | --- | --- | ---: |
| Fast | 1 hour | 5 minutes | 14.4 |
| Slow sustained | 6 hours | 30 minutes | 6 |

This lab requires verifying the fast pair. Mark the 6-hour pair as verified only when you have a sufficiently long window and dataset.

Two monitors may fire for the same underlying cause. Routing and runbooks must share context to avoid duplicate, uncoordinated investigations.

## 9. Understanding the theoretical budget share of thresholds

Assuming uniform traffic and suitable conditions:

    Theoretical budget fraction ≈ B × Long_window / SLO_window

    14.4 × 1 hour / 720 hours = 2%
    6 × 6 hours / 720 hours = 5%

With request-based SLOs and uneven traffic, actual consumed budget must be verified against counts. Do not treat this time-based ratio as exact for arbitrary request distributions.

Thresholds sized for a 30-day horizon cannot be kept unchanged and interpreted against a 7-day budget. Target, horizon, and alert parameters must always be read together.

Budget consumed tells you how much was spent; burn rate tells you how fast you are spending it right now.

## 10. Creating a burn-rate alert

Datadog supports burn-rate alerts using long/short windows. The illustrative query below uses your real lab SLO ID and matching target. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

    burn_rate("<LAB_SLO_ID>").over("30d").long_window("1h").short_window("5m") > 14.4

Verify preview/configuration:

    Correct SLO ID and 30d target
    Overall or chosen grouped scope
    Long 1h, short 5m, threshold 14.4
    Valid historical data
    Owner and runbook
    Test notification channel
    Missing-data/evaluation settings matching monitor type

Matching display names do not identify an SLO uniquely. Never accidentally wire alerts to production assets.

Error-budget alerts fire on percentage consumed rather than burn-rate speed. You can add a budget-review alert as well, though it does not replace practicing burn windows. [Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/)

## 11. Notifications must include next steps

Template:

    [LAB] Checkout SLO fast burn
    SLO: <link>, 99.9%/30d
    Scope: env lab, service checkout-api
    Long/short: 1h/5m
    Burn values: monitor-supported template variables
    Owner: commerce

    1. Verify counts, freshness, and scope.
    2. Compare traffic/errors/latency against recent deploys.
    3. Pick sample error traces and logs.
    4. Check dependencies and lab fault switches.
    5. Mitigate impact per runbook.
    6. Verify fresh requests and stopped errors.

    Runbook: <lab link>

SLO alerts provide notification variables for short/long window burn rates. Use exact supported variables rather than leaving invented placeholders in real notifications. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Never put tokens or payloads into notifications. Verify test routing and any automations that might trigger before starting the drill.

## 12. Preparing roles and scenario

| Role | Responsibility |
| --- | --- |
| Coordinator | Scope, timing, stop conditions |
| On-call responder | Receives alert, triages, mitigates impact |
| Fault injector | Enables/disables the fault per plan |
| Scribe | Records timeline and evidence |

In a small lab, one person can cover multiple roles, provided it is always clear who turns off the fault while the responder investigates.

Scenario:

    Lab dependency fails for 20% of eligible requests.
    Only checkout-api in env lab is affected.
    Traffic is steady, bounded, and resource-checked.
    Fault runs at most 10 minutes or less per stop conditions.
    An independent switch restores the dependency to baseline.
    Load generator and telemetry serve together as evidence.

Abort immediately if scope widens, resources breach limits, the fault switch fails to turn off, or anything outside the lab is affected.

20% is an aggressive fault rate used for rapid drill testing—never permissible on real users.

## 13. Predicting the alert before running

Establish a valid baseline covering the full long window—for example, at least one hour of steady traffic before testing a `1h`/`5m` pair. You do not need to wait 30 days to start observing, though a brand-new SLO lacks history for long-term conclusions.

With steady traffic, near-zero baseline errors, and a 20% fault rate, after `d` minutes:

    Long bad fraction ≈ 0.20 × d / 60
    Long burn ≈ (0.20 × d / 60) / 0.001

    Crosses 14.4 when:
    d > 14.4 × 0.001 × 60 / 0.20
    d > 4.32 minutes

The short window must also cross the threshold. This model excludes metric cadence, flushing, evaluation intervals, data lag, and actual failure distribution.

A 2% burst lasting a few minutes may push short burn high while long burn stays below threshold. If the alert doesn't trigger, explain why using counts/windows rather than lowering thresholds afterward just to capture an `ALERT` screenshot.

## 14. Running the baseline and executing the drill

Before injecting the fault:

1. Load generator confirms outcomes.
2. `Good + Bad` matches eligible requests.
3. Scope and freshness are accurate.
4. Monitor has evaluation data.
5. Sample logs and traces are accessible.
6. Fault kill switch and notification path are verified.

During the fault, record start time, counts, traffic rate, and both burn windows. Record monitor detection, notification receipt, and responder acknowledgment separately.

Do not equate seeing `ALERT` in the UI with receiving the notification. Do not stop traffic right when the alert fires if your goal is verifying recovery with fresh good events.

If telemetry drops out, fall back to ground-truth counters and mark results uncertain; never leave the fault running indefinitely.

## 15. Triage and mitigation

Runbook:

1. Confirm lab scope, SLO, and counts.
2. Inspect errors, latency, traffic, and freshness.
3. Compare by route, version, deploy, and dependency.
4. Pick a failing or slow trace.
5. Open logs using correlation IDs.
6. Test hypotheses against evidence.
7. Apply a reversible mitigation.
8. Monitor fresh requests and short burn rate.

You do not need complete root-cause proof before turning off a known lab fault. Mitigation and deeper investigation can run in parallel per role assignment.

One sample trace forms a hypothesis; it does not prove all bad requests share that exact cause. Use aggregate counts and supporting evidence to confirm scope.

If availability looks fine while latency spikes, note the current SLO's limitation. Never rewrite the SLO definition mid-drill to legitimize a result.

## 16. Recording an incident or equivalent log

Datadog lets you declare incidents from monitors or the UI with title, severity, and commander; organizations may also attach routing/automations. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Lab template:

    [DRILL][LAB] Checkout SLO fast burn
    Scope: env lab
    Impact: per fault plan
    Commander/owner: assigned person
    Signals: monitor, counts, sample trace/log

If automation lacks a safe test scope, use an agreed drill record instead of actions that could page unintended teams. Document that limitation.

Severity follows your organization's or lab's scale—there is no universal meaning for a severity number across all companies.

Separate timestamps for: monitor `ALERT`, notification received, responder engaged, fault disabled, and fresh requests healthy.

## 17. Verifying recovery

    t_fault_end: simulated fault disabled
    t_user_recovery: fresh requests return to baseline
    t_alert_recovery: monitor returns to appropriate state
    t_verified: verification completed

After the fault ends, short burn drops as old errors leave the short window; long burn can remain elevated. Because the pair uses `AND`, the alert can recover even while consumed error budget remains high.

Never promise recovery in exactly 5 minutes. Exact timing depends on real errors, evaluation cycles, data delay, and monitor config.

Verify traffic is still flowing, fresh good outcomes arrive, fault-induced errors stopped, and telemetry is healthy. A monitor returning `OK` due to missing data is not recovery.

The rolling SLO still retains the errors that occurred. Never delete, reset, or apply status corrections to make the drill look clean. It is a lab SLO—preserve the evidence.

## 18. Low traffic and denominators

One failure among very few requests can spike burn rate dramatically. Inspect raw counts and real impact, not ratios alone.

Zero eligible requests makes the ratio undefined—not 100% success. You need traffic/telemetry health monitoring and explicit missing-data policies.

If adding a minimum-traffic threshold to curb noise, document the trade-off: small affected cohorts may be missed. Never silently drop low-traffic groups from the target.

Service-wide totals can also hide a broken route or region. Use grouped views or dedicated SLOs when needed, while avoiding unbounded or overly sparse short-term groups.

## 19. Extension branch: latency SLO

You can define a good request as both succeeding and meeting a latency threshold:

    Good = success AND duration meets threshold
    Bad = eligible - good

Do not add HTTP error counts to slow request counts if those two sets overlap. Choose mutually exclusive classifications or proper threshold counting.

Never use a window's p99 as the good-request numerator. Request-based SLIs require counts of individual events meeting criteria, which differs from tracking percentiles.

Keep availability and latency SLOs under distinct names and contracts if they serve two different goals.

## 20. Timeline, postmortem, and budget policy

Record timestamps for:

    Valid baseline established
    Fault started
    Monitor detected
    Notification received
    Responder engaged
    Incident/record opened
    Hypothesis and mitigation action
    Fresh requests recovered
    Alert recovered
    Verification completed

Compute intervals with explicit boundary definitions; never lump them into an undefined "MTTR" number.

Compare actual burn against your prediction. Gaps can come from traffic shifts, actual fault rate, scope differences, or data delay. Explain discrepancies instead of doctoring report numbers.

The report includes SLI contract, good/bad queries, count reconciliation, SLO/monitor IDs, fault plan, timeline, bad events, budget used, traces/logs, recovery, limits, and owned follow-up items.

Budget policies should specify what the team does when burn spikes or budget runs low: prioritize reliability fixes, review rollouts, or adjust plans by agreement. Never assume every deployment freezes automatically unless a policy exists.

Do not change the target afterward just to pass after a drill. If a target or contract must change, record the rationale, decision-maker, and historical impact.

## 21. Verification and self-check

| Criterion | Evidence |
| --- | --- |
| SLI | Good/bad cover the exact set without overlap |
| Source | Captures timeouts/errors; counts reconciled |
| SLO | Clear target/window/scope/owner |
| Math | No confusion between fraction, percent, and budget used |
| Alert | Right SLO, long–short `AND`, valid baseline data |
| Routing | Test channel verified or limit documented |
| Drill | Bounded, stop conditions enforced, fault disabled |
| Recovery | Fresh requests healthy, monitor state explained |
| Handoff | Budget/impact, owners, and follow-ups clear |

Do not mark alerting verified just because a config saved, or notification verified just by viewing monitor state. Stop load generators, faults/debug flags, and temporary configs per plan.

Answer:

1. Why must `good` and `bad` be mutually exclusive?
2. Why are timeouts easily lost if you count only after handler success?
3. Does a request-based SLO automatically report downtime minutes?
4. How does a burn rate of 200 differ from 200% budget used?
5. Why use `AND` inside a long/short window pair?
6. When does short burn spike while long burn stays low?
7. Does alert recovery refund spent error budget?
8. Does no traffic mean 100% success?
9. How can a service-wide total hide a small broken cohort?
10. How does monitor state differ from an actually delivered notification?

The lab is complete when you connect user experience to counts, counts to burn rate, and alerts to verified operational responses. SLOs and incident drills then support evidence-based engineering decisions.
