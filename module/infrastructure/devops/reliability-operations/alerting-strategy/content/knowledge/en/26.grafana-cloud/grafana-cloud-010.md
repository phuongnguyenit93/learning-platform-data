# Mapping State Semantics Before Switching Alerting Tools

Migrating an alerting system to another tool is more than copying PromQL expressions, thresholds, and alert names. Two platforms may name states differently, evaluate missing data differently, keep alerts firing for different recovery windows, and emit notifications on different lifecycles. Simply mapping `firing` to `Alerting` or `resolved` to `Normal` can leave operations teams facing pages arriving earlier, later, duplicated, or dropped entirely during migration.

Across Prometheus, Alertmanager, and Grafana Cloud Alerting, you must distinguish three layers: **rule evaluation state**, **alert instance state**, and **notification/delivery state**. A rule can be pending with no notification yet; an alert instance can be resolved while the resolved notification failed to deliver; a query can return No Data without meaning the service is healthy or recovered. This lesson helps you build a semantic mapping table before migrating, test every state transition, and verify the new system preserves the intended operational behavior.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish rule state, alert instance state, and notification status.
- Map the Prometheus alerting rule lifecycle against Grafana Cloud Alerting.
- Distinguish Prometheus-managed rules from Grafana-managed rules.
- Handle differences across `pending`, `firing`/`alerting`, `recovering`, `resolved`/`normal`, `No Data`, and `Error`.
- Account for the effects of `for`, pending period, keep-firing/recovery behavior, and evaluation interval.
- Reconcile grouping, routing, silences/mute timings, and resolved notifications.
- Author a semantic equivalence table and test suite before production cutover.
- Run platforms in parallel, compare outcomes, and maintain a safe rollback plan.

## 1. Why Must State Semantics Be Mapped?

Two tools can display similar-looking state labels with different meanings or transition timing. For example:

- Prometheus enters `pending` when an alert condition holds true for less than the `for` duration.
- A Grafana-managed alert rule also has `Pending`, yet adds options for No Data, Error, and keeping firing active after conditions recover.
- A Prometheus alert instance transitions to `firing`; Grafana typically displays the rule/instance state as `Alerting`.
- A Prometheus alert instance no longer returned by its expression ends and Alertmanager can receive a `resolved` event.
- A Grafana rule can return to `Normal`, or pass through `Recovering` if configured to keep firing during recovery; the notification pipeline tracks `resolved` state separately.
- An empty vector returned in Prometheus usually means no alert instance exists for that expression; in Grafana, No Data may be handled by a dedicated configured policy.

These differences directly affect:

1. **Paging timing:** responders may be alerted earlier or later than expected.
2. **Reliability:** lost data or failing queries may be misinterpreted as normal health.
3. **Closure notices:** `resolved` notifications may not arrive in the same receiver/thread as `firing`.
4. **Incident counts:** `No Data` or `Error` states can generate additional standalone alerts.
5. **Comparability:** during parallel runs, differing alert counts may stem from semantics rather than broken rules.

Therefore, migration must preserve the **operational contract**: what condition is detected, after how long, what happens on missing data, who gets notified, and what counts as recovery.

## 2. Distinguishing Three State Layers

Avoid collapsing every concept into a single mapping table. First identify which layer a state belongs to.

| Layer | Question | Examples |
|---|---|---|
| Rule evaluation state | Did the current rule evaluation succeed and what data did it return? | Evaluation success, `No Data`, `Error` |
| Alert instance/rule state | What lifecycle stage is the alert condition in? | `Inactive`/`Normal`, `Pending`, `Firing`/`Alerting`, `Recovering` |
| Notification state | Was the event sent, repeated, resolved, or delivered to the receiver? | Firing notification, resolved notification, delivery success/failure |

Some platforms show state at the rule level; others show state per alert instance. One rule can generate many instances by labels. For instance, a `HighErrorRate` rule can have one `region=ap-southeast-1` instance firing while `region=eu-west-1` stays normal. Do not compare aggregate rule state against per-instance state without clarifying scope.

### 2.1. Example Across the Three Layers

Suppose a PromQL query succeeds and returns a series breaching the error-ratio threshold:

1. Rule evaluation succeeds.
2. The alert instance enters `pending`.
3. After the wait period, the alert instance begins `firing`.
4. Notification policy selects a receiver and generates a notification.
5. The receiver may succeed, fail, or retry delivery.
6. When the condition stops holding, the alert instance ends; a `resolved` notification is generated per configuration.

If step 5 fails, the alert may still be firing. A delivery failure does not mean the rule resolved. If step 1 errors, rule state may become `Error`, which never means the alert condition is normal.

## 3. Alert Lifecycle in Prometheus

In Prometheus alerting rules, the standard lifecycle is:

```text
INACTIVE
   |
   | expression returns series meeting condition
   v
PENDING
   |
   | condition holds for full `for` duration
   v
FIRING
   |
   | expression stops returning alert instance
   v
RESOLVED / INACTIVE
```

Key points to record:

- If a rule omits `for`, the alert can transition straight to `firing` on the first matching evaluation.
- With `for: 5m`, the condition must hold continuously long enough before transitioning to `firing`.
- When the expression stops returning series, the alert instance terminates per rule semantics.
- `keep_firing_for` (in supported Prometheus versions) keeps an alert firing for an extra window after the condition clears to reduce flapping.
- Alertmanager receives alert states and manages grouping, routing, inhibition, silences, and notifications.

Rule example:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: checkout_error_ratio > 0.05
        for: 5m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Checkout error ratio is high"
```

This rule triggers above 5% and must hold for 5 minutes before firing. `for` is not the notification delivery delay; it is the wait before the alert instance becomes `firing`. Alertmanager applies separate timers such as `group_wait`, `group_interval`, and `repeat_interval`.

## 4. Alert Lifecycle in Grafana Cloud Alerting

Grafana Alerting manages rules under two primary models:

- **Grafana-managed alert rules:** Grafana evaluates the rule using datasource queries and the rule group's evaluation schedule.
- **Data source-managed alert rules:** rules are managed/evaluated by a compatible datasource such as Prometheus or Mimir; Grafana displays and may manage them depending on datasource capabilities.

These two models must not be treated as identical merely because they appear in the same Grafana UI. Before migrating, record which model each rule belongs to, where evaluation runs, where state is stored, and where notifications are processed.

Grafana-managed alerting commonly exposes rule/instance states such as:

| Grafana State | General Meaning |
|---|---|
| `Normal` | Alert condition is not active; rule evaluated cleanly |
| `Pending` | Condition is true but has not exceeded the pending period |
| `Alerting` | Condition persisted long enough and the alert is active |
| `Recovering` | Condition returned to normal, yet the rule holds alerting state during the configured recovery/keep-firing window |
| `No Data` | Evaluation returned no data as recognized by Grafana's No Data rules |
| `Error` | Query or evaluation encountered an error |

State names, No Data/Error options, and exact transitions can vary by Grafana version, rule type, and configuration. Verify on your live Grafana Cloud version and record the state history of a test rule. Never assume every state appears in all datasource-managed rule types.

### 4.1. `Pending` and Pending Period

`Pending` indicates the condition has been met but has not cleared the wait period. When migrating, compare:

- Prometheus `for` vs. Grafana pending period.
- Evaluation interval and lag between metric change and next evaluation.
- When the pending clock starts.
- Behavior if a query returns no data while pending.
- Behavior if the condition flaps and re-triggers.

Two configs both specifying "5 minutes" may still fire at different times if evaluation intervals, rule-group scheduling, or No Data handling differ.

### 4.2. `Alerting`, `Recovering`, and `Normal`

`Alerting` is the active alert state in Grafana. Once the condition clears, the rule may return directly to `Normal` or transition through `Recovering` if configured to keep firing during recovery.

Do not treat `Recovering` as a brand-new alert if its purpose is solely delaying `resolved` notifications. Verify:

- Does the firing notification remain considered active during the recovery period?
- When is the `resolved` notification emitted?
- If the condition re-triggers during the recovery period, how does state transition?
- If the query turns `No Data` or `Error` during recovery, which policy applies?

`Normal` is a rule/instance state; `resolved` is usually a notification/event state sent to a contact point. The two terms are related, not in the same layer.

## 5. Comparing Prometheus and Grafana States

The table below is an initial conceptual map. It does not replace testing against your specific version and rule type.

| Prometheus/Alertmanager | Grafana Cloud Alerting | What Must Be Verified During Migration |
|---|---|---|
| No alert instance / inactive | `Normal` | Is an empty-vector query treated as normal or `No Data`? |
| `pending` | `Pending` | Pending start time, evaluation interval, and reset behavior |
| `firing` | `Alerting` | Labels, instance identity, transition timing, and notification grouping |
| `firing` held post-recovery via `keep_firing_for` | May correspond to `Recovering` or keep-firing behavior depending on rule model | Hold duration and `resolved` trigger condition |
| Alert instance ends; Alertmanager can emit `resolved` | Rule/instance returns to `Normal`; notification may emit `resolved` | Is `resolved` sent and does it update the right incident/thread? |
| Query returns empty vector | May be `Normal` or `No Data` depending on query/rule and Grafana settings | Distinguish "no alert results" from "datasource returned no data" |
| Query/evaluation error | `Error` or configured error policy | Does Error create a separate alert, keep last state, or follow another policy? |
| Target unscrapeable, `up == 0` | Alert condition true if query receives `up=0` | Distinguish `up=0` from `up` series vanishing entirely |
| Notification delivery failure | Integration delivery error/retry | Rule state may remain `Alerting`; dedicated delivery metrics/logs needed |

### 5.1. Do Not Mechanically Map Empty Vectors to No Data

In Prometheus, `some_metric > 10` returns an empty vector when no series satisfies the condition. That is normal PromQL behavior, not necessarily missing data.

In Grafana, `No Data` typically refers to query/evaluation results lacking data according to the alert rule's detection logic. Depending on configuration, Grafana may keep last state, move the rule to `Normal`, move to `No Data`, or emit a special alert instance for datasource No Data. Inspect how the rule is configured.

For example:

- Metric exists with value `5`; condition `> 10` yields an empty vector: no alert condition.
- Metric does not exist or datasource returns empty for the raw query: may trigger `No Data` depending on rule/query model.
- Datasource timeout or query syntax error: this is `Error`, not `No Data`.

When migrating, test all three cases: normal metrics below threshold, vanished metrics/series, and datasource/query failures.

## 6. Treating No Data and Error Handling as Operational Decisions

Do not choose identical handling for every rule. For each alert, define what missing data means:

| Scenario | Possible Interpretation | Suggested Action |
|---|---|---|
| No new events, yet source heartbeat is fresh | Likely zero business activity | Do not page solely because output count is 0 |
| Critical metric vanishes unexpectedly | Instrumentation/exporter/discovery failure | Emit telemetry or `No Data` alert per policy |
| Datasource timeout | Cannot determine service health | Handle `Error`, keeping unknown state visible |
| Query returns empty because condition is false | No alert instance | `Normal`/inactive per semantics |
| One partition lacks series while inventory expects it | Partial data loss | Detect missing partition via inventory/expected series |

Grafana exposes rule-level options for `No Data` and `Error`, though option labels and exact behaviors vary by version. Options typically map to transitioning to alerting, normal, keeping last state, or surfacing explicit `No Data`/`Error` states. Record the chosen option in your migration mapping; never leave defaults unexamined.

Some configurations generate special alert instances for datasource `No Data` or datasource `Error`. When enabled, check the labels, alert names, routing, and grouping of those special instances. They can increase notification volume or hit fallback receivers if matching routes do not exist.

## 7. `for`, Pending Period, and Recovery Period

Three durations are commonly confused:

- **Evaluation interval:** how often the rule runs.
- **Pending/`for`:** how long the condition must persist before transitioning to `firing`/`alerting`.
- **Recovery/keep-firing:** how long the alert remains active after the condition returns to normal, if supported and configured.

Prometheus example:

```yaml
- alert: ApiLatencyHigh
  expr: api_latency_p95_seconds > 0.8
  for: 5m
```

A Grafana-managed rule can configure evaluation interval, pending period, and keep-firing-for in the UI or provisioning. Do not copy `5m` in isolation while ignoring evaluation interval and keep-firing behavior.

### 7.1. Plotting State Transition Timelines

Suppose evaluation runs every minute, the condition first becomes true at 10:01, and the pending period is 5 minutes:

| Time | Condition | Prometheus `for: 5m` | Grafana Pending Period 5m |
|---|---|---|---|
| 10:00 | Normal | `Inactive` | `Normal` |
| 10:01 | First crosses threshold | `Pending` | `Pending` |
| 10:03 | Still breaching | `Pending` | `Pending` |
| 10:05 | Still breaching | `Pending` (only 4m elapsed) | `Pending` (only 4m elapsed) |
| 10:06 | Still breaching | `Firing` if evaluation confirms 5m elapsed | `Alerting` if evaluation confirms pending period elapsed |
| 10:07 | Condition returns to normal | `Resolved`/`inactive` per rule semantics | `Normal` or `Recovering` depending on config |

This timeline is illustrative, assuming both platforms evaluate cleanly every minute and start their pending clocks at the same point. In practice, scheduling, evaluation lag, rule groups, and sample timestamps can shift timing. Use test fixtures or alert history to verify.

### 7.2. Hysteresis and Keep-Firing

If a metric oscillates around a threshold, two separate trigger/recovery thresholds or a keep-firing hold period can prevent flapping. When migrating, compare:

- Trigger condition.
- Recovery condition.
- State hold duration.
- State-transition count over time.
- Exact moment the `resolved` notification is sent.

If a Grafana rule uses recovery thresholds or a keep-firing period, document those semantics and test scenarios where the metric recovers briefly and spikes again during recovery.

## 8. Alert Instance Identity and Labels

Two platforms can preserve grouping and routing semantics only if alert identities and labels translate consistently.

Before migrating, map every label:

| Label | Role | Migration Requirement |
|---|---|---|
| `alertname` | Identifies alert type | Keep name stable or document explicit mapping |
| `service` | Service owner and scope | Normalized value |
| `environment` | Separates production/staging | Never let environments mix |
| `region` / `cluster` | Failure domain | Preserve when failures are isolated by region/cluster |
| `team` | Owner routing | Map accurately to team/contact point |
| `severity` | Response level | Deliberate mapping for `page`/`warning`/`ticket` |

Never put timestamps, request IDs, or volatile metric values into labels. Those mutate fingerprints continuously and create extra alert instances. Put variable details in annotations.

Grafana may add internal labels/metadata or datasource labels depending on rule type. When importing or porting rules, inspect live alert instance labels in `Alerting`, `No Data`, and `Error` states—not just the rule source config.

## 9. Comparing Grouping and Notification Policies

Prometheus Alertmanager uses a route tree, `group_by`, `group_wait`, `group_interval`, and `repeat_interval`. Grafana Alerting uses a notification policy tree, contact points, and corresponding grouping/timing settings. Names and schemas differ, so compare live behavior.

| Alertmanager | Grafana Alerting | Question to Verify |
|---|---|---|
| Receiver | Contact point | Do destination and credentials match? |
| Route tree | Notification policy tree | Do matchers and ordering/precedence preserve intent? |
| `group_by` | Group by labels | Is the same failure domain preserved? |
| `group_wait` | Group wait | Is the initial notification delayed equivalently? |
| `group_interval` | Group interval | Do group updates fire at the same cadence? |
| `repeat_interval` | Repeat interval | Do unacknowledged alerts repeat on the same policy? |
| Silence | Silence | Are matchers, durations, and scopes ported accurately? |
| Inhibition | Do not assume a 1:1 mapping across every model; check capabilities and equivalent config | Are secondary alerts suppressed within the right failure domain? |

Do not judge parity by counting receivers. Test sample alerts with representative labels, inspect created groups, verify final receivers, and read rendered notification bodies.

## 10. Silences, Mute Timings, and Closure States

Alertmanager silences and Grafana silences/mute timings may differ in UI, management, and scope. Before migrating, verify:

- Do matchers preserve `AND` semantics across conditions?
- Are regexes and label values interpreted identically?
- Are start/end times, timezones, and expirations preserved?
- How do silences apply across alert instances, notification policies, or contact points?
- Are owner, comment, and incident/change references audited?
- When a silence ends, do still-firing alerts notify according to policy?

Mute timings usually represent recurring quiet schedules; silences usually represent time-bounded label matchers for specific alerts. Do not treat them as interchangeable if scopes and lifecycles differ.

Pay special attention to `resolved` notifications. If `firing` fired before a silence/mute started, yet `resolved` occurred during the mute window, check whether responders receive the resolution update. This is a critical parity case to prevent incidents from staying open forever.

## 11. Firing, Resolved, and Delivery Status

Alert state and notification delivery status must be tracked separately.

| Event | Meaning |
|---|---|
| Alert `firing`/`Alerting` | Alert condition is active |
| Notification firing | Notification for the active alert state was generated |
| Delivery success | Integration/contact point accepted or delivered per its confirmation level |
| Delivery failure | Delivery failed; the alert may still be active |
| Alert `resolved`/`Normal` | Alert condition is no longer active per rule semantics |
| Notification `resolved` | Closure update generated/sent per configuration |

An HTTP 200 from a webhook may prove only that the endpoint accepted the request, not that an on-call responder read or acknowledged it. During migration, specify the required confirmation level: accepted, delivered, acknowledged, or incident closed.

Verify whether contact points/integrations send `resolved` updates, update the same thread/incident, and maintain stable references. If the new system posts a new message instead of updating an existing thread, responders must still be able to match the incident via `alertname`, `service`, labels, and incident ID.

## 12. Classifying Rule Sources Before Migration

Before importing or recreating rules, identify how they are managed:

| Source | Where Evaluation Runs | What to Check |
|---|---|---|
| Prometheus alerting rules | Prometheus rule engine | PromQL, `for`, `keep_firing_for`, rule group interval, and labels |
| Prometheus-compatible datasource-managed rules | Datasource such as Prometheus/Mimir | Datasource features, rule ownership, API, and state exposed to Grafana |
| Grafana-managed alert rules | Grafana alert evaluator | Query model, expressions, pending/recovery, No Data/Error behavior |
| Legacy/externally managed alerts | External source system | State mapping and where notifications are handled |

Never create a new Grafana-managed rule while an old datasource-managed rule still sends notifications without a cutover plan. Two rules can generate duplicate alerts even with identical names and queries.

If retaining datasource-managed rules, Grafana may simply act as the UI/notification layer depending on architecture. If moving to Grafana-managed, verify expressions, datasource query models, rule evaluation intervals, and how state semantics shift.

## 13. Authoring a Semantic Contract Table per Rule

Before migrating, fill out a contract table for each critical rule:

| Attribute | Current System | Target System | Required Evidence |
|---|---|---|---|
| Rule owner/source | Prometheus or Grafana-managed? | New management model | Rule inventory and config |
| Query/expression | PromQL and labels | Equivalent query/condition | Test with identical sample data |
| Evaluation interval | Current cadence | New cadence | State history timestamps |
| Pending/`for` | Duration and timing rules | Pending period | Test before/after firing mark |
| Recovery/keep firing | Enabled/disabled and duration | Equivalent config | Test resolve/flapping |
| No Data | Empty vector/missing series | `Normal`/`No Data`/`Alerting`/`Keep Last State` | Test empty data and vanished metrics |
| Error | Current rule/query error handling | New error handling | Test datasource timeout/query error |
| Alert labels | Identity and routing | New labels | Compare instance labels |
| Grouping/routing | Route/receiver | Policy/contact point | Test label sets and receivers |
| Silence/mute | Matchers and duration | New config | Test inside/outside windows |
| Resolved notification | Dispatch/update method | Dispatch/update method | Test same incident/thread |

Never mark anything "equivalent" without running a test. Where a feature lacks a 1:1 mapping, document the replacement and residual risk.

## 14. Example: Mapping an Error-Ratio Rule

Current rule in Prometheus:

```yaml
groups:
  - name: checkout-slo
    interval: 1m
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: checkout_error_ratio{environment="production"} > 0.05
        for: 5m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio above 5%"
          runbook_url: "https://runbooks.example.invalid/checkout-errors"
```

When recreating as a Grafana-managed rule, verify:

- Does the query return series grouped by the same `environment`, `service`, and `region`?
- Does the condition use the same `>` operator and ratio scale?
- Is the pending period 5 minutes and does its timer start at the same point?
- How is `No Data` handled if `checkout_error_ratio` disappears?
- How is `Error` handled when the datasource times out?
- Do `service`, `team`, and `severity` labels appear on alert instances for policy routing?
- Are `summary` annotations and runbook links preserved and rendered cleanly?
- When the query returns to normal, does the alert enter `Recovering` or `Normal`, and when is `resolved` sent?

Do not compare only rule names and the 5% threshold. Replay identical data series through both systems and compare `Pending`, `Alerting`/`Firing`, and `Normal`/`Resolved` timestamps alongside labels and notifications.

## 15. Parity Test Matrix

A migration test suite should include at least these cases:

| Scenario | Expected Parity Outcome |
|---|---|
| Normal metric | Neither system creates an active alert |
| Breaches threshold shorter than pending period | Does not fire/page |
| Breaches threshold continuously for pending period | Alert activates within agreed timing tolerance |
| Condition recovers immediately after firing | Both emit/represent `resolved` per policy |
| Recovery/keep-firing period configured | Hold duration and resolved timing match intent |
| Query returns empty vector | Not confused with datasource `No Data` if semantics differ |
| Metric/series disappears | `No Data`/absent behavior is explicitly defined |
| Datasource timeout or query error | `Error` is not misinterpreted as `Normal` |
| One region fails, another healthy | Instance labels and routing preserve the right failure domain |
| Multi-instance alert | Grouping and receiver output match expectations |
| Active silence/mute timing | Notifications suppressed within the exact scope and timeframe |
| Receiver fails then recovers | Retries/resolved updates avoid creating duplicate incidents |
| Alert re-fires during recovery period | State and notifications update per policy |

Record acceptable timing skew. Two systems running on separate evaluation cycles can skew by up to one evaluation interval; what matters is whether detection latency remains within the response SLA.

## 16. Running in Parallel and Comparing Results

A safe approach is running the old and new rules in parallel in a test environment or with production paging disabled:

1. Align data sources, timezones, scrape/evaluation intervals, and query windows.
2. Use identical labels and test datasets wherever possible.
3. Disable or isolate production receivers on the new system during shadow mode to prevent duplicate pages.
4. Collect state histories and notification previews from both platforms.
5. Compare timestamps for `pending`, `firing`/`alerting`, `recovering`, `normal`/`resolved`, and `No Data`/`Error`.
6. Compare alert instance labels, grouping keys, receivers/contact points, and message payloads.
7. Document discrepancies, classifying them by semantics, query, datasource, or integration.
8. Enable official notifications only after significant discrepancies are explained and accepted.

Never let both systems page the same team long-term without an explicit agreement. For production shadowing, use a dedicated test contact point/channel, attach `shadow=true`, or configure policies not to hit on-call channels.

## 17. Cutover and Rollback Procedure

### Before Cutover

- Complete rule inventory and semantic contracts.
- Validate queries, labels, pending/recovery, `No Data`/`Error`, and notification policies.
- Test receivers, resolved updates, silences/mute timings, and escalations.
- Pick the notification authority transfer window.
- Prepare restoration steps for the old rule/receiver and assign an accountable owner.

### During Cutover

1. Bring the new system to ready state without production paging yet.
2. Verify rule evaluation and state history.
3. Cut over routing/receivers in small batches by service group or scope.
4. Disable the corresponding legacy delivery path to prevent duplicates.
5. Monitor alert coverage, delivery success, MTTA, and resolved updates.
6. Expand in waves as parity checks pass.

### Rollback Triggers

Roll back if any of these occur:

- Critical alerts fail to fire or fire past allowed latency bounds.
- `No Data`/`Error` gets mapped to `Normal` and hides datasource failures.
- Alert instance labels shift, sending alerts to the wrong route/contact point.
- Resolved notifications fail to arrive or incidents fail to update.
- Duplicate paging spikes or notifications are dropped.
- Silences/mute timings suppress alerts outside intended scope.

On rollback, restore the legacy delivery path and rule per plan; ensure both paging paths are never active simultaneously. Record currently active alert states and reconcile any incidents opened during cutover.

## 18. Common Mistakes

- **Merely renaming `firing` to `Alerting`:** ignores pending, recovery, and notification semantics. Compare full state transitions.
- **Treating `Normal` as notification `resolved`:** rule state and notification events belong to different layers. Test resolved delivery separately.
- **Treating empty vectors as `No Data`:** can cause false positives or alter behavior. Test empty queries, missing series, and datasource errors individually.
- **Skipping `Error` handling:** query timeouts can be mistaken for zero alerts. Set an explicit Error policy per rule.
- **Keeping `for` while changing evaluation interval:** firing time may shift. Compare timelines against actual evaluation ticks.
- **Ignoring `keep_firing_for`/`Recovering`:** resolved notices arrive earlier or later than expected. Verify recovery windows.
- **Migrating rules while dropping labels:** notification policies fail to match the right team/service. Compare live instance labels.
- **Converting Prometheus-managed rules to Grafana-managed without testing:** evaluation engines and No Data behavior change. Run parity tests.
- **Leaving two paging systems active together:** responders get duplicates. Use shadow receivers and clean cutovers.
- **Skipping silence/mute timing tests:** new alerts may be blocked or resolutions missed. Test before, during, and after mute windows.

## 19. Pre-Migration Checklist

- [ ] Identified whether each rule is Prometheus-managed, datasource-managed, or Grafana-managed.
- [ ] Separated rule state, alert instance state, and notification/delivery state.
- [ ] Created mapping table for `inactive`/`normal`, `pending`, `firing`/`alerting`, `recovering`, `resolved`, `No Data`, and `Error`.
- [ ] Verified query empty vectors behave distinctly from `No Data` and `Error`.
- [ ] Compared evaluation intervals and pending periods on a concrete timeline.
- [ ] Preserved or intentionally replaced `keep_firing_for`/recovery behavior.
- [ ] Verified labels, annotations, and alert identity on live instances.
- [ ] Confirmed parity across grouping, routing, contact points, and receivers by failure domain.
- [ ] Validated silences and mute timings for matchers, expirations, and owners.
- [ ] Tested firing/resolved notifications to the right channel/thread/incident.
- [ ] Tested datasource timeouts, missing series, empty queries, and flapping alerts.
- [ ] Executed parallel shadow run without sending duplicate production pages.
- [ ] Defined cutover criteria, rollback steps, and accountable owner.
- [ ] Verified post-cutover coverage, delivery, MTTA, and incident closure.

### Practice Exercise

A Prometheus rule `CheckoutErrorRatioHigh` has `for: 5m` and fires when the error ratio exceeds 5%. Once the metric returns to normal, the alert resolves immediately. The rule is recreated as a Grafana-managed alert with a 5m pending period, `keep firing for` 3m, and `No Data` handling set to `Normal`. During testing, the datasource loses metrics for 4 minutes; Grafana transitions the rule to `Normal`. Metrics then return with an 8% error ratio.

Answer these questions:

1. Why are the two rules not equivalent despite sharing the same threshold and pending period?
2. What is the risk of setting `No Data` to `Normal` in this scenario?
3. How does `keep firing for: 3m` change the resolution timestamp?
4. Which additional tests should run before cutover?

**Suggested Answer:** The Grafana rule differs because it applies a 3-minute recovery hold whereas Prometheus resolves immediately; setting `No Data` to `Normal` masks lost metrics/datasource outages even though service health is unverified. You must distinguish valid empty queries from vanished metrics and datasource errors. When conditions recover, Grafana may hold the active state throughout the recovery period before resolving; verify exact behavior for your version and rule type. Add tests for normal metrics, empty vectors, vanished series, datasource timeouts, full 5-minute firing, recovery during the 3-minute hold, re-firing during recovery, labels/routing, and `resolved` delivery to the same incident.

## Conclusion

Migrating alerting tools must preserve operational meaning, not just copy expressions and thresholds. Separate rule evaluation, alert instances, and notification delivery; build a state mapping table; and test `pending`, `firing`/`alerting`, `recovering`, `normal`/`resolved`, `No Data`, and `Error` individually. Confirm whether rules are evaluated in Prometheus, the datasource, or Grafana; reconcile labels, grouping, routing, silences, and resolved notifications. Run in parallel against shadow receivers, test edge cases, and cut over only when discrepancies are explained, measurable, and backed by a clear rollback path.
