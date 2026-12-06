# Reviewing Changes to Conditions, Urgency, and Notification Channels

A change to an alert rule can alter when an incident is detected, how many people get woken up, and which team owns the response. Tweaking a single threshold in PromQL can shift an alert from a ticket to a page; changing a `severity` label can cause Alertmanager to pick a different receiver; changing `group_by` can merge independent regions into one notification. Therefore, reviewing alerts-as-code requires inspecting end-to-end behavior from firing condition to final recipient.

In `DEVOPS_ALERTING_STRATEGY`, the goal of a review is to confirm three questions: does the new condition accurately detect real impact, is the urgency level proportional to the required action, and does the alert reach the right people via the right channel within the target response time. This lesson guides reading diffs, checking logic and thresholds, reviewing severity/urgency, evaluating routes/receivers, writing tests, deploying safely, and preparing rollbacks.

## 1. Reviewing end-to-end behavior, not just PromQL lines

An alert typically passes through multiple layers:

1. Metrics or log-derived metrics are collected.
2. Prometheus evaluates the expression and pending/firing/resolved states.
3. Alert labels and annotations are generated.
4. Alertmanager applies routing, grouping, inhibition, and silences.
5. Receivers forward notifications to paging providers, chat, email, or ticketing.
6. Paging/on-call platforms select responders and manage acknowledgements and escalation.
7. Responders triage using the runbook.

Reviewing only the PromQL expression while ignoring routes and receivers can miss dangerous changes. For example, keeping the expression unchanged while shifting `severity` from `warning` to `critical` might initiate 24/7 paging. Conversely, raising urgency without a matching route receiver might still leave the alert in a digest.

For every pull request, verify:

- Which alerts are added, modified, renamed, or deleted?
- How do firing/resolved conditions and timing change?
- Which labels affect severity, owner, grouping, or routing?
- Which receivers and notification channels are impacted?
- Who will get paged, on which schedule, and under what response objective?
- Do tests prove legacy behavior is preserved or changes are intentional?
- Is there a fast rollback path if a page storm or missed detection occurs?

## 2. Reading diffs by behavior-impacting areas

When reviewing a diff, categorize changes instead of reading isolated lines:

| Area changed | What to check | Risk if missed |
|---|---|---|
| Metric/selector | Metric name, label selectors, units, and data source | Rule stays permanently false, permanently true, or measures the wrong service |
| Aggregation | `sum`, `avg`, `max`, `by`, `without`, and vector matching | Merging unrelated regions/tenants or masking a failing slice |
| Threshold | Value, unit, baseline, and SLO | Excessive paging or late detection |
| Window | Range vector, evaluation interval, and `for` | Sensitivity to spikes or delayed alerts |
| Missing data | Absent series, scrape failure, zero traffic, `NaN` | System loses telemetry yet looks healthy |
| Alert labels | `severity`, `urgency`, `team`, `service`, `region` | Misrouting or unintended fingerprint shifts |
| Annotations | Summary, description, runbook, dashboard | Responders lack impact context and next steps |
| Alertmanager route | Matchers, ordering, `continue`, time intervals | Alerts misroute or fan out to multiple receivers |
| Grouping/inhibition | `group_by`, `group_wait`, `group_interval`, source/target | Notification storms or suppressed pages |
| Receiver/channel | Paging, chat, ticket, email, resolved behavior | Dropped notifications or unescalated pages |

If a pull request touches multiple layers, require a holistic impact summary. A filename or commit message like "tune threshold" is insufficient when the PR also modifies routing and severity.

## 3. Verifying PromQL conditions and data semantics

Before evaluating a threshold number, confirm the expression measures the right quantity:

- Is the metric a counter, gauge, or histogram component?
- Are `rate()`/`increase()` applied properly to counters?
- Could counter resets or scrape gaps distort results?
- Are units seconds, milliseconds, bytes, requests/second, or percentages?
- Can the denominator equal zero or disappear?
- Does aggregation preserve required dimensions such as service, region, and operation?
- Could vector matching mismatch or drop series?
- Can data arrive delayed or be scraped from a cache?

For example, if `http_request_duration_seconds` is a histogram, do not compare `_bucket` directly against milliseconds. Compute quantiles from buckets or use the right metric. If a ratio divides an error counter by a request counter, check low-volume periods and missing denominators.

An expression can be syntactically valid yet yield no series when a new label appears or targets vanish. Reviews must check against real Prometheus data, not merely confirm that YAML parses.

## 4. Evaluating threshold changes with SLOs and historical data

Do not pick thresholds just because a number looks round or recent pages felt noisy. Tie alert conditions to user impact and response objectives.

For availability/error-rate alerts, verify:

- Does the error ratio share the same SLI definition as the SLO?
- Is there an appropriate volume guard?
- Do short and long windows catch both sharp drops and slow burns?
- Will the new threshold fire later than the moment action is required?
- How do false positive and missed detection rates shift when replayed on historical data?

For latency alerts, verify:

- Are you using average, p95, or p99, and why?
- Do histogram buckets provide adequate resolution around the threshold?
- Are quantiles computed after properly aggregating buckets?
- Does low traffic cause wild percentile swings?
- Does the threshold leave enough latency budget for downstream dependencies?

For saturation alerts, check whether the metric correlates with impact. High CPU during a batch job may be normal; high CPU alongside rising queue wait, latency, and error rates is a much stronger signal.

Replay old and new rules across representative historical windows: normal days, high/low traffic, deployments, real incidents, and near misses. Document how much earlier or later the alert triggers, how page volume changes, and any newly missed cases.

## 5. Reviewing time windows and alert states

Timing fields have distinct effects:

- Range vectors like `[5m]` define the data window used in calculation.
- Evaluation interval defines how often the rule runs.
- `for` requires the condition to remain true before transitioning to firing.
- `keep_firing_for` keeps an alert firing for an extra window after the condition clears, if supported by your Prometheus version.
- Alertmanager `group_wait` delays the first notification to batch related alerts.
- `group_interval` throttles update notifications for an already-notified group.
- `repeat_interval` throttles reminder notifications while a group stays firing.

Do not confuse `for` with `group_wait`: `for` delays when the alert fires; `group_wait` starts only after Alertmanager receives the firing alert. Never use `keep_firing_for` to mask a flapping condition or artificially prolong pages.

When altering timers, check:

1. New firing timing relative to SLOs and required response lead time.
2. Whether brief spikes still trigger pages.
3. Whether the alert flaps around the threshold.
4. Whether missing metrics cause unexpected state transitions.
5. Whether resolved notifications reach the right receiver.
6. Whether duration from fault onset to resolution fits operational workflows.

For example, changing `for: 1m` to `for: 10m` reduces spike-driven pages but delays incident detection by many minutes. The PR must present evidence justifying that trade-off.

## 6. Distinguishing severity, urgency, and response objectives

`severity` describes impact magnitude; `urgency` describes how fast action is needed; response objectives define target times for acknowledgement, triage, or mitigation. Changing a single label can alter on-call schedules and delivery channels.

Reference mapping example:

| Classification | Impact | Typical channel | Response expectation |
|---|---|---|---|
| Critical / Immediate | Major impact, immediate intervention required | Paging/mobile push, incident channel | Acknowledge within minutes per on-call policy |
| High / Urgent | Significant degradation, handle during active shift | Priority on-call or policy-based paging | Triage within defined short window |
| Warning / Business-hours | Risk present, can wait until work hours | Ticket or operations queue | Assigned owner and deadline in business hours |
| Info | Trend or informational signal needing no immediate action | Dashboard, digest, or chat | Reviewed on schedule |

This mapping is illustrative; organizations need a formal taxonomy and SLA/OLA. Never inflate severity just to force a receiver to page when real impact has not changed. If a channel needs to change because ownership or response targets shifted, express it explicitly via defined labels/policies.

When reviewing urgency, ask:

- What impact are users experiencing and how broad is the blast radius?
- Is there a workaround? How fast does risk escalate?
- Is waking an on-call responder after hours genuinely justified?
- Can the recipient take concrete action within the target timeframe?
- What happens if it waits until business hours?
- Does the alert carry enough evidence to page immediately, or does it need additional verification?

## 7. Auditing labels that drive routing

Labels commonly used for routing:

```yaml
labels:
  service: checkout
  environment: production
  region: ap-southeast-1
  team: payments
  severity: critical
  urgency: immediate
```

Reviews must confirm:

- Do values fall within standard sets supported by routes?
- Is `team` the current owner?
- Does `environment` distinguish production from staging?
- Must `region` be preserved to pick teams or prevent merging scopes?
- Do label changes alter fingerprints and trigger fresh notifications?
- Do dynamic labels or request IDs inflate cardinality?
- Could new labels miss all routes and fall back to the default receiver?

Keep labels stable with bounded cardinality. Put variable descriptions, measured values, request IDs, and stack traces into annotations or access-controlled logs/traces.

## 8. Reviewing the route tree and matcher order

The Alertmanager route tree selects receivers. The root route needs a default receiver; child routes filter by matchers; `continue: true` allows evaluating subsequent sibling routes after a match.

Example:

```yaml
route:
  receiver: operations-chat
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-page
      continue: true

    - matchers:
        - urgency="immediate"
      receiver: incident-chat

    - matchers:
        - urgency="business-hours"
      receiver: work-ticket
```

Immediate alerts match the first route, dispatch to `oncall-page`, and continue to the next route to notify `incident-chat`. Omitting `continue: true` stops sibling evaluation at the first match, preventing alerts from reaching chat.

When reviewing routes:

- Check whether specific and general routes are ordered sensibly.
- Confirm `continue` is enabled only when multi-receiver fan-out is truly intended.
- Inspect nested routes and inherited settings.
- Verify the default route catches missing or invalid labels.
- Check time intervals, timezones, mute/active intervals, and after-hours behavior.
- Confirm receivers are declared and endpoints/credentials are securely managed.

Never infer routing behavior solely from receiver names. Simulate or test representative label sets to confirm exact destinations.

## 9. Evaluating channel changes

Channels vary in intrusiveness, reliability, and context retention:

| Channel | Best suited for | Review checkpoints |
|---|---|---|
| Paging/mobile push | Incidents needing immediate action | On-call schedule, acknowledgement, escalation, and fallback |
| SMS/voice | Escalation fallback or critical pages | Provider quota, cost, retries, and managed phone numbers |
| Incident chat | Incident coordination and updates | Grouping, threading, content, access controls, and followers |
| Ticket/issue tracker | Owned work with deadlines, no wake-up needed | Deduplication, priority mapping, SLA, and resolved state handling |
| Email/digest | Reports or low-urgency notices | Frequency, recipient lists, and risk of being ignored |
| Dashboard/event stream | Observation and investigation | Retention, access controls, and searchability |

When moving from chat to paging, confirm on-call schedules and escalations exist. When moving from paging to tickets, require an owner, SLA deadline, and upgrade triggers if impact worsens. When adding receivers, check for unintended fan-out and duplicate incidents.

## 10. Checking grouping, inhibition, and repeat policies

Changing `group_by` can cut notification noise yet accidentally merge two independent incidents. Verify that grouping keys separate owners, services, environments, regions, or distinct actions.

For inhibition, verify source/target matchers and `equal` labels are narrow enough. Never let a warning suppress an unrelated critical alert. Test source resolution to ensure still-firing targets get notified properly.

For `group_wait`, `group_interval`, and `repeat_interval`, confirm timings align with urgency. Never use `repeat_interval` as a substitute for a paging provider's escalation policy. If a receiver acknowledges an alert, confirm the system does not keep firing unwanted reminders.

Every suppression change must expose metrics/logs showing which alerts were grouped, inhibited, silenced, deferred, or dropped. Reject changes that sacrifice traceability.

## 11. Verifying notification content and resolved behavior

Recipients need to understand immediately:

- What is happening?
- Which service, environment, region, and scope are affected?
- What is the severity and first action to take?
- Who is the owner and what response target applies?
- Where are the runbook and dashboard?

Review annotations and templates on actual target channels. A template may look fine in email yet truncate on push notifications or break formatting in chat. Never expose secrets, tokens, personal data, or sensitive payloads in notifications.

Verify both firing and resolved paths. If `send_resolved` is enabled, does the receiver support it? Could resolving one alert member mislead responders into thinking the entire service recovered? An incident may remain open even after a metric resolves; messaging must distinguish the two states.

## 12. Testing with promtool and configuration validators

For Prometheus rule files, run syntax validation at minimum:

```bash
promtool check rules path/to/alerts.yml
```

When conditions change, write or update unit tests:

```bash
promtool test rules path/to/alerts_test.yml
```

Tests should cover:

- Normal conditions do not fire.
- Threshold just crossed and sustained crossing.
- Brief spikes do not page when policy requires `for`.
- Low traffic or zero denominators.
- Absent series, scrape failures, and counter resets.
- Correct output labels, severity, team, and annotations.
- Alerts firing and resolving at exact expected times.

For Alertmanager, validate config using version-appropriate tools, e.g.:

```bash
amtool check-config path/to/alertmanager.yml
```

Beyond parsing, test route matching with representative label sets: production critical, production warning, staging, missing team, invalid urgency, and different regions. Confirm actual receivers for each case. Route testing syntax and capabilities vary across Alertmanager versions; always run the version matching your deployment.

## 13. Rule test example for thresholds and severity

Suppose an alert should fire when the error ratio exceeds 5% continuously for 3 minutes. A test file defines sample series and expected states:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'api_requests_total{service="checkout",result="error"}'
        values: '0+10x8'
      - series: 'api_requests_total{service="checkout",result="all"}'
        values: '0+100x8'
    alert_rule_test:
      - eval_time: 5m
        alertname: ApiErrorRatioHigh
        exp_alerts: []
```

This is an illustrative skeleton showing how tests declare input series and evaluation timestamps; rule expressions, counter values, and expected labels must align with real metrics. A complete suite needs below-threshold cases, sustained breaches, breaches shorter than `for`, and resolution after recovery. Never copy sample tests without checking counter semantics and `rate()` behavior.

## 14. Reviewing multi-rule changes and shared dependencies

A PR may modify a recording rule shared by many alerts. Inspect cascading impacts:

- Which downstream rules consume this recording metric?
- Do units or label schemas change?
- Do dashboards, SLO queries, or autoscaling policies share it?
- Does evaluation order depend on group or file load order?
- Could two rule versions overlap temporarily and generate duplicate alerts?
- Do alert renames impact dashboards, silences, inhibitions, routes, or runbooks?

Renaming an alert can alter fingerprints and create new notifications. If a rename is necessary, document migration impact and rollout timing. Do not remove the old rule before checking dependent references and active silences.

## 15. Reviewing receiver security and configuration

Alerts-as-code may contain webhook URLs, secret references, credentials, or internal details. Reviews must confirm:

- No plaintext tokens, passwords, or API keys are committed.
- Secrets are referenced via a secret manager or secure environment mechanism.
- Receiver endpoints enforce TLS and required authentication.
- Notifications omit sensitive data.
- Routes never accidentally send production alerts to test or external channels.
- Changes to channel access permissions and recipient lists are reviewed.
- Retry/timeout settings cannot trigger request storms or duplicate side effects.

When changing endpoints, verify environment, authentication, timeouts, retries, and error handling. A syntactically valid receiver can still fail delivery; run live delivery tests in staging.

## 16. Controlled rollout and rollback planning

For changes impacting many responders, prepare a rollout plan:

1. Run syntax checks and unit tests prior to merge.
2. Replay historical data to compare old vs. new rules.
3. Deploy to staging or a test route using a non-production-paging receiver.
4. Verify firing, resolution, grouping, routing, and notification formatting.
5. Roll out to production within a controlled scope with active monitoring.
6. Watch page volume, actionable rate, missed detections, delivery latency, and SLO impact.
7. Roll back on page storms, misrouting, suppressed critical alerts, or unacceptable detection delays.

Rollbacks require knowing the previous rule/config versions and dependent changes. If both severity and routes changed, roll back both layers together; reverting only PromQL may fail to restore the original notification channel.

Never let a brand-new alert rule page the entire team immediately without testing. Use staging receivers or shadow routes to validate conditions first, ensuring shadow paths neither create duplicate incidents nor mask existing production alerts.

## 17. Mandatory scenarios to check before approving

For threshold/condition changes:

- Below threshold, borderline crossing, and sustained crossing.
- Short spikes, flapping, and absent metrics.
- Low traffic, zero traffic, and counter resets.
- One region/instance failing while others remain healthy.
- New labels, missing labels, and vector matches yielding empty series.

For severity/urgency changes:

- Does a critical alert genuinely warrant after-hours intervention?
- Can warnings wait until business hours with an assigned ticket owner/SLA?
- Does severity escalation immediately generate new pages?
- Does alert resolution preserve accuracy without prematurely closing incidents?

For channel/route changes:

- Do production alerts reach the right team and on-call schedule?
- How does the default route handle alerts with missing labels?
- Could `continue` cause unexpected duplicate notifications?
- Does the paging provider handle acknowledgement and escalation?
- Are receiver outages detected and covered by fallbacks?
- Do notifications show complete context on real responder devices?

## 18. Pull request review checklist

Before approving, confirm:

- [ ] PR description states the rationale and before/after behavior.
- [ ] Metrics, units, selectors, and aggregations match the SLI.
- [ ] Thresholds are grounded in SLOs, baselines, or incident evidence.
- [ ] Range windows, `for`, and other timers fit response objectives.
- [ ] Missing data, low traffic, and telemetry failures have explicit behavior.
- [ ] Labels are stable, bounded in cardinality, and carry accurate owners.
- [ ] Severity/urgency mapping matches impact and required action.
- [ ] Route tree, matchers, `continue`, and default receiver are verified.
- [ ] Target channels have active schedules, acknowledgement, escalation, and fallbacks.
- [ ] Grouping, inhibition, silences, and repeat settings do not suppress valid pages.
- [ ] Firing/resolved notifications and runbook links/content are tested.
- [ ] `promtool`/`amtool` checks and relevant test cases ran.
- [ ] Historical replay or comparison ran for significant threshold changes.
- [ ] Receiver/security configs avoid exposing secrets or cross-environment leaks.
- [ ] Rollout, post-deploy monitoring, and rollback plans are defined.

## 19. Common review mistakes

- **Inspecting only the new threshold:** missing label severity or route changes that redirect recipients.
- **Inspecting only severity:** failing to verify actual matchers and receivers.
- **Treating `promtool check rules` as sufficient:** clean parsing neither proves correct logic nor accurate paging.
- **Skipping missing-series tests:** lost metrics can cause alerts to vanish rather than fire.
- **Arbitrarily renaming alerts:** new fingerprints generate fresh notifications and break existing silences.
- **Overly broad grouping:** cuts notification counts but hides independent regions or owners.
- **Inflating warnings to pages for visibility:** degrades paging signal quality and causes responder fatigue.
- **Demoting pages to tickets without SLAs:** alerts risk going unaddressed indefinitely.
- **Skipping historical replay:** a tweak that removes one incident's false positive causes missed detections elsewhere.
- **Omitting rollback prep:** during a page storm, the team lacks a coordinated plan to revert both rules and routes.

## 20. Post-deployment verification checklist

After merging/deploying, monitor:

- Firing counts and notification counts by alert, urgency, and channel.
- Actionable vs. no-action page ratios.
- Lead time from condition true to firing, notification delivery, and acknowledgement.
- Alerts hitting default/fallback receivers.
- Notifications inhibited, silenced, deferred, or retried.
- Missed detections, incidents caught via other sources, and SLO/error-budget impact.
- Receiver delivery failure rates and unacknowledged escalations.
- On-call responder feedback during the first shifts post-change.

If results deviate from expectations, capture evidence and roll back or open an owned follow-up. Do not wait for a monthly review if critical pages are blocked or new alerts cause an immediate storm after deploy.

Reviewing changes to conditions, urgency, and notification channels ensures alerts-as-code accurately reflects operational policy. By tracing the entire pipeline from metric to receiver, verifying with tests and historical data, and monitoring post-deployment with a clear rollback path, teams can evolve alerting safely while protecting critical signals and avoiding responder overload.
