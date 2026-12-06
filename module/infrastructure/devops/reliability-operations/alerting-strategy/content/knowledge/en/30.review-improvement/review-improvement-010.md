# Retiring Obsolete Alerts and Verifying No Detection Loss

Over time, alerting systems accumulate rules: some were superseded, some metrics were renamed, services were decommissioned, owners moved teams, or business flows stopped being used. Removing obsolete rules lowers evaluation overhead, cuts duplicate notifications, and keeps inventories manageable. Yet a rule that fires rarely is not automatically redundant. It may guard a rare but severe failure mode such as region loss, failed backups, or error budget exhaustion.

Cleanup aims to eliminate alerts without operational value while preserving or improving incident detection capability. Under **DEVOPS_ALERTING_STRATEGY**, every rule change must tie to SLIs/SLOs, user impact, owners, runbooks, and test evidence. Never judge a rule solely by how often it sent notifications.

This lesson presents the workflow for inventorying, classifying, replacing, shadow-testing, cutting over, and rolling back when retiring obsolete alerts.

## 1. Distinguishing Obsolete Alerts from Rare-Event Alerts

An alert may fire infrequently because the system is healthy, the failure mode is rare, the metric stopped being collected, or the rule is muted by silence/inhibition. Those causes mean very different things.

| State | Symptom | Handling Path |
|---|---|---|
| Obsolete | Service, endpoint, or dependency no longer exists | Verify dependencies, then retire |
| Superseded | New tested rule covers the same condition | Run in parallel, compare, then cut over |
| Duplicate | Multiple rules emit the same symptom for same owner and action | Merge after proving no scope loss |
| Noisy | Rule fires often with no action needed or bad threshold | Fix semantics, threshold, grouping, or severity |
| Rare but critical | Rule protects an uncommon, high-consequence scenario | Keep and test proactively |
| Lost observability | Metric, target, or exporter disappeared | Fix telemetry and alert on blind spots |
| Suppressed | Silence, inhibition, or route blocks notifications | Review policy; do not treat as obsolete rule |

Ninety days without firing is not sufficient grounds to delete a rule. If a rule protects against primary region loss, expired credentials, or stalled backups, test it on a schedule to confirm it still fires when needed.

## 2. Defining What Must Continue to Be Detected

Before editing or deleting a rule, write a detection contract for the scenario it protects. The contract defines:

- **Scenario:** which fault or degradation must be detected.
- **Impact:** which users, data, or SLO commitments suffer.
- **Signal:** which metrics, logs, traces, synthetic checks, or business events prove it.
- **Condition:** calculation, threshold, window, and sustained duration.
- **Scope:** service, route, region, tenant, or dependency.
- **Maximum detection latency:** time from fault onset until alert must fire.
- **Action:** who receives it, which dashboard to open, and which runbook to follow.
- **Verification:** how to reproduce or replay the scenario and expected result.

A contract lets you compare old and new rules on detection capability rather than comparing rule names or syntax alone.

### Example Detection Contract

| Attribute | Example |
|---|---|
| Scenario | Checkout returns errors for user requests above SLO allowance |
| Impact | Users cannot create orders |
| SLI | Error ratio on logical ingress requests |
| Condition | Both fast and slow burn rates cross approved thresholds |
| Scope | Production, `checkout` service, per region |
| Detection objective | Fires within at most 5 minutes once condition is met |
| Owner | Payments |
| Action | Page on-call, open checkout dashboard and availability runbook |
| Testing | Replay past incident data and inject 5xx errors in staging |

These thresholds and timings are illustrative. Use each service's real SLOs and response objectives.

## 3. Inventorying an Alert's Full Lifecycle

Do not just scan rule files. An alert traverses many components and can break at any hop:

1. Instrumentation emits metrics or events.
2. Collectors, exporters, or agents scrape/gather data.
3. Backend stores and evaluates queries.
4. Rule enters pending or firing state.
5. Alertmanager or Grafana Alerting applies grouping, inhibition, silences, and routing.
6. Contact points or receivers dispatch notifications.
7. On-call engineers receive, acknowledge, and execute the runbook.
8. Upon recovery, the alert resolves and closure notices go out if configured.

During inventory, document:

- Alert name and rule group.
- Query, metrics, and labels used.
- Data source, scrape job, or exporter involved.
- Severity, owner team, and service.
- Pending duration, evaluation interval, and recovery behavior.
- Alertmanager route, receiver, group key, and inhibition rules.
- Silences or mute timings that may apply.
- Related dashboards, runbooks, and tickets.
- Last modified date, maintainer, and deployment status.
- Test cases, firing history, and delivery evidence.

A rule may exist in a repository yet no longer be loaded; conversely, a rule may have been created in the UI outside source control. Inspect both running systems and official configuration sources.

### Sample Inventory Schema

| Field | Description |
|---|---|
| `rule_id` | Stable rule identifier |
| `alert_name` | Current alert name |
| `service / scope` | Service and scope |
| `owner` | Responsible team |
| `signal_source` | Metric, log, trace, synthetic, or event |
| `route / receiver` | Current delivery path |
| `detection_contract` | Protected scenario |
| `replacement` | Superseding rule or mechanism if any |
| `last_verified` | Date of most recent passing test |
| `decision` | Keep, tune, merge, replace, or retire |
| `evidence` | Test run, incident replay, dashboard, or change record |

Never make `last_fired` the sole decision criterion. For rare-event alerts, `last_verified` and test evidence matter far more than natural firing counts.

## 4. Classifying and Prioritizing Rules for Action

Once inventoried, assign each rule an action bucket:

- **Keep:** still needed and functioning accurately.
- **Tune:** condition holds value, yet threshold, window, or labels need refinement.
- **Merge:** overlaps in signal and action, safely combinable without losing dimensions.
- **Replace:** superseded by a better signal requiring a transition phase.
- **Retire:** service or risk no longer exists, leaving no detection contract to guard.
- **Investigate:** insufficient evidence on ownership, data, or behavior.

Prioritize reviews by risk:

1. Rules misrouting or failing delivery.
2. Disabled rules, long-lived silences, or overly broad inhibitions.
3. Rules lacking owners or runbooks.
4. Duplicate rules paging multiple times per outage.
5. Rules referencing renamed metrics or retired data sources.
6. High-cost queries or high-cardinality rules.
7. Infrequently used rules with clear detection contracts.

Never begin by mass-deleting low-firing rules. First establish what each rule protects and who owns it.

## 5. Identifying Signs a Rule Is Truly Obsolete

Signals warranting investigation:

- Service or endpoint was decommissioned and carries zero traffic.
- Metric stopped emitting with no equivalent replacement.
- Rule references old labels or metric names after a migration.
- Owner team dissolved or transferred responsibilities.
- Runbook and dashboard both point to deleted resources.
- Rule exists only in undeployed environments.
- Another rule replaced it with verified coverage and delivery.
- Alert condition no longer aligns with current risks or SLOs.

Before concluding a rule is obsolete, verify:

- Service discovery and deployment inventories.
- Live traffic and synthetic probes.
- Active metric series and scrape health.
- Whether downstream consumers still depend on it.
- Batch schedules, maintenance windows, and seasonality.
- Both service owner and alert owner.

Never treat missing metrics as proof a service is gone. Metrics often vanish due to crashed exporters, failed scrapes, or changed labels.

## 6. Building a Detection Coverage Map

A new rule replaces an old one only when it covers every scenario requiring detection. Map failure modes, signals, and alerts:

| Failure Mode | Required Signal | Current Alert | Replacement Alert | Test |
|---|---|---|---|---|
| API 5xx surge | Request error ratio | Checkout5xxHigh | CheckoutBurnRate | Replay + inject 5xx |
| Pre-app request timeout | Gateway timeout metric | GatewayTimeout | EdgeAvailability | Inject upstream timeout |
| Abnormal traffic drop | Ingress traffic, synthetic | TrafficDrop | UserJourneyUnavailable | Block staging route |
| Unscraped metrics | `up`, `absent`, or collector health | ExporterDown | TelemetryTargetMissing | Stop exporter |
| Stalled queue | Oldest message age | QueueDepthHigh | QueueAgeDeadline | Stop consumer |

The matrix must span meaningful dimensions:

- Service and operation.
- Region or availability zone.
- Critical dependencies.
- High-traffic and zero-traffic scenarios.
- Application failures and pre-application edge failures.
- Telemetry loss or evaluation failures.
- Firing, resolved, and notification delivery.

If the old rule catches a scenario that the new rule lacks signals for, do not retire it yet. Add metrics, synthetic checks, or a companion rule before proceeding.

## 7. Evaluating Coverage from Multiple Sources of Evidence

No single check proves your system still catches every failure. Combine:

**Incident history:** replay queries and rules against known incident data. Confirm pending/firing timings and retained labels.

**Fault injection:** trigger controlled faults in staging or test sandboxes—injecting 5xx spikes, stopping exporters, pushing queue age past deadlines, or severing dependencies.

**Synthetic checks:** run independent user journeys to catch failures when live traffic is low or never reaches application metrics.

**Unit and static validation:** validate rule syntax, queries, labels, annotations, and routing configs.

**End-to-end delivery tests:** confirm firing traverses the real receiver, notification policy, and test responder; verify resolved messages if enabled.

**No-data/error tests:** verify missing metrics or broken data sources never silently appear healthy.

**Manual review:** owners and responders confirm the alert is actionable and runbooks stay accurate.

Historical replay checks past outages, yet cannot replace fault injection. Past incidents never cover every future failure mode.

## 8. Replacing Rules via a Shadow Phase

When introducing a replacement rule, run it alongside the old rule for an adequate observation window. In shadow mode, the new rule evaluates continuously without paging production.

Shadow mode must answer:

- When does the new rule fire compared to the old rule?
- Does the old rule catch any failure mode the new rule misses?
- Does the new rule fire too early or too late?
- Are labels, severity, and owner accurate?
- Does the query return No Data or Error during normal operation?
- If both fire during one outage, will they cause duplicate pages?

Configure a dedicated shadow receiver or route to a test channel. Never merely slap a `shadow` label on a rule while letting it hit live paging receivers.

### Example Shadow Rule

~~~yaml
groups:
  - name: checkout-alert-migration
    rules:
      - alert: CheckoutBurnRateV2Shadow
        expr: |
          service:checkout_error_ratio:rate5m > 0.02
        for: 2m
        labels:
          service: checkout
          owner_team: payments
          severity: warning
          alert_migration: shadow
        annotations:
          summary: "Shadow: checkout error ratio exceeds threshold"
          runbook_url: "https://runbooks.example.invalid/checkout"
~~~

This is an illustrative example. Recording rules must exist and be validated beforehand. The `alert_migration` label must match a test route in Alertmanager or Grafana Alerting.

### Example Dedicated Shadow Route

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - alert_migration="shadow"
      receiver: shadow-test
      continue: false
~~~

Verify route ordering so parent routes or policies never forward shadow alerts to paging channels. Validate with a real test notification in an authorized environment.

## 9. Comparing Old and New Rules Under Matching Conditions

Fair comparisons require identical datasets, time ranges, and failure scenarios. Never compare an old rule in production against a new rule in staging and declare parity.

Comparison metrics:

- **Detection coverage:** critical failure modes caught.
- **Detection delay:** time from fault onset to firing.
- **Missed detection:** cases caught by the old rule yet missed by the new one.
- **False positive:** alerts firing without actionable conditions.
- **Duplicate notification:** multiple alerts driving the same action.
- **Alert cardinality:** instance counts across services, routes, and regions.
- **Query reliability:** evaluation success rate versus No Data and Error counts.
- **Delivery correctness:** accurate receiver, owner, severity, and message body.

Example replay table:

| Scenario | Old Rule | New Rule | Detection Delay | Verdict |
|---|---|---|---|---|
| 5xx rises to 5% | Firing | Firing | 2 min / 2 min | Equivalent |
| Gateway timeout pre-app | Firing | Normal | Not detected | Coverage gap |
| Metric exporter lost | Firing | No Data | 3 min / none | Add telemetry alert |
| 10-second spike | Firing | Normal | 10 sec / not firing | Evaluate against policy |

Retire the old rule only after resolving every critical gap or getting explicit risk sign-off from the owner via a change record.

## 10. Verifying Routing, Grouping, Inhibition, and Silences

A firing rule does not prove responders will be notified. During replacement, audit the entire policy chain:

- Do new labels match notification policies?
- Does the alert misroute to another team or receiver?
- Do group keys merge distinct services or regions?
- Does inhibition suppress the new alert beneath another source alert?
- Do silences match wider than expected?
- Do contact points work with valid credentials?
- Do resolved notifications dispatch per policy?

Never silence an old rule long term and treat it as retired. Silences only mute notifications temporarily; the rule keeps evaluating and firing. Always separate rule state from notification state when assessing coverage.

Changing labels or alert names alters fingerprints, breaking existing silences, deduplication, inhibition, and incident linking. Audit label-dependent policies before cutover.

## 11. Safe Cutover Procedure

Once shadow mode and replays pass:

1. Owner signs off on the detection contract and coverage matrix.
2. Confirm the new rule is deployed to the right backend and environment.
3. Test shadow and production routes in the proper environment.
4. Promote the new rule to approved production severity, owner, and receiver.
5. Observe the new rule on a narrow scope where feasible.
6. Confirm firing, delivery, and resolution behave properly.
7. Disable the old rule under a change record; keep config and history in source control.
8. Monitor failure modes listed in the coverage matrix.
9. Remove old configuration only after the agreed rollback window passes and zero dependencies remain.
10. Update inventory, owners, dashboards, runbooks, and documentation.

For critical services, avoid disabling the old rule and launching an unverified new rule in one irreversible step. Cut over when owners are available, telemetry is visible, and rollback is ready.

## 12. Rollback When a New Rule Degrades Detection

Prepare rollback before cutover. Define:

- Rollback trigger conditions.
- Authorized decision maker.
- Previous rule version and restore method.
- Maximum allowed time to restore detection.
- Routes/receivers needing restoration.
- Verification checks for firing and delivery after rollback.

Common rollback triggers:

- A critical failure mode stops firing.
- Detection delay misses objectives.
- No Data or Error states appear on the new rule.
- Labels misroute alerts or cause unexpected inhibition.
- Notifications fail to reach receivers or responders.
- Query load degrades backend health.
- New rule yields higher false negatives than permitted.

Rollback means more than reverting a file. Confirm the rule loads, queries evaluate data, Alertmanager/Grafana routes cleanly, and notifications reach the intended destination.

## 13. Monitoring the Health of the Alerting System Itself

To verify no detection capability is lost, monitor the alerting pipeline:

- Rule evaluation failures.
- Counts of active, disabled, and unowned rules.
- Firing alerts by severity and service.
- No Data and Error states.
- Alerts suppressed by silences or inhibition.
- Notification attempts, failures, and latency.
- Contact point and receiver health.
- Synthetic alert tests and timestamp of latest pass.

Exact metric names depend on Prometheus, Alertmanager, Grafana, and deployed versions. Never assume identical metric names across backends. Inventory your system's real metrics and build dashboards accordingly.

### Useful Review Metrics

| Metric | Meaning |
|---|---|
| Active rule coverage | Share of detection contracts backed by at least one active rule |
| Verified coverage | Share of failure modes passing tests in the review cycle |
| Unowned rule count | Rules without a clear owner |
| Stale dependency count | Rules referencing retired metrics, routes, or services |
| Evaluation error rate | Share of rule evaluations failing |
| Notification delivery success | Share of notifications accepted by receivers |
| Detection delay | Time from outage onset to firing |
| Missed scenario count | Failure modes missed during replay or drills |
| Suppressed critical alerts | Critical alerts muted by silences or inhibition |

Never chase lower alert counts at any cost. A leaner rule catalog with strong coverage and verified delivery is the true win.

## 14. Review Cadence and Ownership Accountability

Alert lifecycles need clear roles:

- **Service owner:** validates user impact, SLIs/SLOs, and failure modes.
- **Alert owner:** maintains queries, thresholds, labels, and runbooks.
- **Platform/SRE:** operates rule engines, routing, receivers, and telemetry pipelines.
- **On-call:** provides feedback on actionability, latency, and noisy alerts.
- **Change reviewer:** verifies coverage, test evidence, and rollback plans.

Risk-based review cadence:

- After every incident: confirm timely detection and proper routing.
- After major deploys/migrations: verify metrics, labels, routes, and runbooks.
- Monthly or quarterly: audit owners, duplicates, stale dependencies, and long-lived silences.
- Before decommissioning a service: check dependent consumers, dashboards, alerts, and batch jobs.
- After receiver or policy changes: run end-to-end delivery tests.

Never auto-delete an unowned rule. Assign a temporary owner and decide whether to Keep, Tune, Replace, or Retire.

## 15. Example Decision to Retire an Alert

A system runs two rules:

- `Checkout5xxHigh`: tracks application 5xx ratio.
- `CheckoutUserAvailabilityBurn`: tracks error budget burn from ingress metrics, including pre-application timeouts.

The new rule appears to cover the old one, yet requires checks:

1. Do both cover the exact same environment and logical request scope?
2. Does the new rule detect gateway timeouts before requests reach the app?
3. Are regional and per-operation routes preserved?
4. Are zero-traffic and missing-telemetry cases handled?
5. Does detection delay satisfy objectives?
6. Does the new rule reach the right owner and receiver?
7. Were historical incidents replayed and detected?
8. Did fault injection verify pre-app timeouts?

If the new rule reads only application 5xx, it cannot fully replace an edge rule covering gateway timeouts or key routes. Keep both, merge the queries, or add edge SLIs before retiring.

## 16. Pre-Retirement and Disable Checklist

### Understanding Purpose

- [ ] Rule has a detection contract and owner.
- [ ] Failure mode and user impact are clear.
- [ ] Existing services, metrics, routes, and consumers have been checked.
- [ ] Infrequent firing is distinguished from true obsolescence.
- [ ] Silences, inhibitions, and routing blocks are not mistaken for dead rules.

### Proving Coverage

- [ ] Failure-mode matrix and replacement signals exist.
- [ ] Historical incident replays passed.
- [ ] Fault injection tests passed for key scenarios.
- [ ] No Data, Error, and telemetry loss were tested.
- [ ] Detection delay stays within objective.
- [ ] Labels, severity, owner, and runbook are accurate.
- [ ] Firing, notification, and resolution were verified.

### Cutover and Rollback

- [ ] Replacement rule ran in shadow mode and passed review.
- [ ] Shadow receiver cannot accidentally page production.
- [ ] Notification policies, grouping, and inhibition were tested.
- [ ] Change record, approver, and cutover timestamp exist.
- [ ] Rollback plan and previous rule version are ready.
- [ ] Inventory and documentation are updated.
- [ ] Old rule deleted only after rollback period expires with zero remaining dependencies.

## 17. Self-Check Exercise

An ops team wants to delete `QueueDepthHigh` because it has not fired in 120 days. The queue still handles notification jobs. A new dashboard tracks oldest message age, and `QueueOldestAgeSLO` is in shadow mode. In replay, the new rule detects a stuck queue after 4 minutes; the old rule detected it after 2 minutes. Both route to the Platform team.

**Question 1:** Can `QueueDepthHigh` be deleted merely because it did not fire for 120 days?

**Suggested Answer:** No. You must confirm which failure mode it protects and whether queue depth catches scenarios oldest age misses. Zero firings never proves a rule useless.

**Question 2:** Has the new rule proven it can replace the old one?

**Suggested Answer:** Not yet. The new rule lagged by 2 minutes in replay. Compare against detection objectives and test other failure modes—for example, rapid queue buildup before oldest age crosses threshold.

**Question 3:** What must happen before cutover?

**Suggested Answer:** Run shadow mode for a full cycle, replay additional incidents, inject both queue depth surges and stopped consumers, test routing/delivery, and either tune thresholds or retain the old rule if parity is not met.

**Question 4:** If the new rule fires yet the test receiver never gets the alert, is coverage complete?

**Suggested Answer:** No. Detection and delivery are separate stages. Fix the receiver or routing and re-run end-to-end delivery tests.

**Question 5:** When can the old configuration finally be deleted?

**Suggested Answer:** After the owner approves the detection contract, coverage matrix passes, replays/fault injections succeed, production routing and delivery work, the rollback period closes, and zero consumer dependencies remain.

## Key Takeaways

Retiring obsolete alerts is a coverage change, not mere housekeeping. Inventory rules alongside metrics, routes, receivers, owners, and runbooks; document protected failure modes; and prove replacement parity with coverage matrices, replays, and fault injection. Shadow-test first, validate No Data/Error, grouping, inhibition, and delivery before cutover, keep rollback history intact, and delete old rules only after confirming zero gaps or dependencies remain. Monitor the alerting pipeline itself and review periodically to keep catalogs lean without creating blind spots.
