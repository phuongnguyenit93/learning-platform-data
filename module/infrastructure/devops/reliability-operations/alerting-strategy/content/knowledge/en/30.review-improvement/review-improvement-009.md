# Updating Alert Rules from Post-Incident Analysis

An incident ends, yet the value of its lessons is preserved only when operational systems change. If a postmortem reveals that an alert arrived late, missed user impact, routed to the wrong team, or failed to detect a critical failure mode, those findings must turn into concrete changes across telemetry, alert rules, routing, runbooks, and tests. Leaving generic action items like "improve monitoring" invites the exact same gap in the next incident.

This lesson belongs to the **Review and Improvement** chapter of the **DEVOPS_ALERTING_STRATEGY** module—designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is turning post-incident evidence into verifiable, owned, actionable alert rules with post-deployment evaluation criteria.

After this lesson, operators can:

- Extract detection and response gaps from timelines, user impact, and verified root causes.
- Distinguish improvements to telemetry, alert rules, routing, runbooks, and response processes.
- Author rules tied to direct user signals, SLIs/SLOs, and observed failure modes.
- Select thresholds, evaluation windows, pending durations, and severities matching detection budgets.
- Add owners, annotations, dashboards, and runbooks to make alerts actionable.
- Write regression tests covering both the past incident and edge cases.
- Roll out changes safely, measure results, and manage rule lifecycles.

## 1. From Postmortem to Verifiable Change

A postmortem supplies evidence of what happened, why the system failed to prevent or detect it early, how users were affected, and how operations responded. Updating alert rules is only one of several mechanisms to close those gaps.

Translate post-incident findings into specific questions:

- Which signal changed before or during user impact?
- Was that signal collected, fresh, and granular enough?
- Did an existing rule monitor that signal?
- If the rule fired, why did the notification miss the right person or fail to drive action?
- If the rule did not fire, was a metric, condition, threshold, or scope missing?
- Which tests prove the gap is now closed?

Not every root cause warrants a new alert. A capacity shortfall may require autoscaling, quotas, or load testing, with alerting merely warning when approaching limits. A deployment error may require CI/CD guardrails and automated rollbacks, with alerting serving as a secondary safety net. An issue already caught quickly and mitigated smoothly might need only runbook refinements or knowledge sharing, not another rule.

### Classifying Postmortem Outputs

| Finding Type | Example | Appropriate Output |
|---|---|---|
| Missing signal | No metric for message age in queue | Instrumentation/exporter and dashboard |
| Signal exists without rule | Backlog grows for hours without alerting | Alert rule with threshold and pending duration |
| Rule detects too late | Alerts only after error rate spikes very high | SLI/SLO burn rate or earlier leading indicator |
| Overly sensitive rule | Brief spike pages even with zero user impact | Adjust window, threshold, denominator, or severity |
| Unclear impact | Alert reports high CPU with no service or user context | Add SLI, dashboard, and annotations |
| Misrouted | Alert hits consumer team while platform team owns it | Fix ownership metadata and routing |
| Missing guidance | On-call must hunt for commands and dashboards | Update runbook and link in alert |
| Missing tests | Old rule modified without regression tests | Add rule unit tests and routing tests |

Every action item needs an observable deliverable. "Add queue alert" is too vague. A solid action item reads: "Export oldest-message-age metric, add warning above 2 minutes sustained for 10 minutes routed to Messaging team with a consumer-lag runbook and tests for rising and falling backlog."

## 2. Reading Timelines to Locate Detection Gaps

Start from a timeline containing minimum milestones:

1. Triggering change or onset condition.
2. When the first signal appeared.
3. When users first experienced impact.
4. When the first alert fired.
5. When notification reached the right team.
6. When an on-call responder acknowledged.
7. When impact mitigation began.
8. When service recovered and the alert resolved.

Compute key intervals from these milestones:

- **Time to detect (TTD):** from impact onset or qualifying signal onset until alert firing.
- **Time to notify:** from alert firing until notification acceptance by the receiver.
- **Time to acknowledge (TTA):** from notification until responder acknowledgement.
- **Time to mitigate (TTM):** from detection until impact drops significantly.
- **Time to recover:** from incident start until service recovery.

Agree on the start milestone. TTD from user impact onset differs from TTD measured from metric state change. When exact onset lacks proof, state an estimated range rather than inventing false precision.

Example:

| Milestone | Time |
|---|---|
| Queue begins growing rapidly | 10:02 |
| Users experience slow processing results | 10:07 |
| CPU alert fires | 10:14 |
| On-call receives notification | 10:16 |
| Stuck consumer discovered | 10:21 |
| Concurrency reduced and consumer restored | 10:29 |
| Backlog returns to normal | 10:46 |

This timeline shows CPU was not the best signal for detecting impact. Queue age and consumer progress shifted earlier. A new rule can detect faster, provided it verifies queue age stays elevated long enough to signal real user risk without paging during legitimate batch workloads.

### Separating Root Cause from Alert Signal

Root cause explains why the outage occurred; alert signal tells the system when human action is needed. They are related yet need not be identical.

For instance, the root cause might be connection pool exhaustion from a new version holding connections too long. Useful alert signals are request timeout rate, queue wait time, or SLO burn rate. An alert reading "version X has a bug" is overly specific and turns stale as architecture evolves. Rules should monitor stable operational conditions and impact, while version/deployment metadata aids scoping during investigation.

## 3. Selecting Failure Modes to Alert On

Do not turn every line of root-cause analysis into an alert. Before writing a rule, structure the failure mode:

- **Condition:** which component or flow is degrading?
- **Impact:** which users, SLOs, or operations suffer?
- **Signal:** which metric/event proves the condition?
- **Threshold and duration:** when is action required?
- **Owner:** which team can remediate?
- **Action:** what must the responder do upon receiving the alert?

Examples:

| Failure Mode | Impact | Preferred Signal |
|---|---|---|
| Consumer stops processing messages | Business outcomes delayed | Oldest message age, processing rate |
| Dependency timeouts rise | User requests slow or fail | Dependency error ratio, request latency |
| Certificate nearing expiration | Connections fail after expiry | Certificate expiry timestamp |
| Database connection pool exhausted | Requests queue or time out | Pool saturation, wait duration, error rate |
| Replication lag grows | Stale reads or risky failover | Replication lag and related SLO |
| Single region loses traffic abnormally | Users in that region cannot access | Regional request volume, synthetic probes |
| Retry storm | Amplified load degrades dependencies | Retry ratio, request amplification |

Prioritize signals close to user experience or SLOs. Causal signals like CPU, memory, and queue depth are valuable for diagnostics and early warnings, yet should page only when strongly linked to risk or impact. Brief high CPU alone does not automatically mean an unhealthy service.

Alerts can fall into three categories:

- **User-impact alert:** SLI/SLO shows users are actively impacted; typically the primary paging signal.
- **Early-warning alert:** early indicator of a developing failure mode; typically a warning to the owner.
- **Diagnostic alert:** aids root-cause isolation; shown on dashboards or non-paging channels.

## 4. Writing Actionable Action Items

A strong action item ties a post-incident finding to a concrete change and acceptance criteria. Use a template:

| Field | Required Content |
|---|---|
| Finding | What happened and where the evidence lives |
| Gap | Why existing alerts missed it or failed to drive action |
| Change | Which metric, rule, route, runbook, or test will change |
| Owner | Accountable person or team |
| Priority | Urgency based on impact and risk |
| Due date | Target completion date |
| Acceptance criteria | Measurable verification conditions |
| Regression test | Data or scenario that must execute |
| Rollback | How to revert if the rule creates noise or drops signals |

Example action item:

- Finding: payment queue backlog grew for 9 minutes before error rate breached threshold.
- Gap: only CPU and pod-restart alerts existed; oldest message age was unmeasured.
- Change: export `oldest-message-age`; warn above 120 seconds for 10 minutes; page critical above 300 seconds while checkout SLO burns fast.
- Owner: Messaging team with Checkout team.
- Acceptance: backlog-growth test fires accurately; recovery resolves alert; alert reaches target receiver with runbook.
- Regression: test legitimate batch windows, low traffic, missing metrics, and sustained queue age growth.
- Rollback: disable new rule if metric units fail or uncontrolled paging occurs; retain metric for diagnostics.

Never write an action item like "tune threshold" without specifying what baseline or SLO justifies the new value. Never assign an owner like generic "DevOps" when specific owning teams exist.

## 5. Designing Rules from SLIs/SLOs and Incident Signals

Every rule must answer four questions:

1. What user-meaningful condition or verified failure mode does it detect?
2. How is the threshold derived from SLOs, baselines, capacity, or recovery times?
3. How long must the condition persist to filter noise without detecting too late?
4. When firing, who acts and what action is expected?

### Prefer SLO Burn Rate for User Impact

If a postmortem shows users suffered before infrastructure metrics crossed thresholds, consider error-budget burn alerts. For a 99.9% availability SLO, the allowed error fraction is 0.1% (0.001). Burn rate is observed error ratio divided by allowed error fraction.

Multi-window rule example:

~~~yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutAvailabilityBudgetBurnFast
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{service="checkout",status=~"5.."}[5m])
            )
            /
            sum by (service) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 14.4 * 0.001
          and on (service)
          (
            sum by (service) (
              rate(http_requests_total{service="checkout",status=~"5.."}[1h])
            )
            /
            sum by (service) (
              rate(http_requests_total{service="checkout"}[1h])
            )
          ) > 14.4 * 0.001
        for: 2m
        labels:
          severity: critical
          owner_team: checkout-platform
          alert_family: slo
        annotations:
          summary: "Checkout is burning error budget too fast"
          description: "Error rate exceeded burn-rate threshold over both 5m and 1h windows. Check SLO and runbook."
          runbook_url: "REPLACE_WITH_CHECKOUT_RUNBOOK"
~~~

The 14.4 multiplier is an illustrative fast-burn factor; choose windows, detection time, and budget share consumed based on your actual SLO. Verify status labels, denominators, and traffic assumptions. At zero traffic, division produces no series; add a dedicated alert for missing telemetry or abnormal zero traffic. Do not copy this rule blindly as a default for every service.

### Alerting on Observed Failure Modes

If a postmortem reveals queue age climbed before user impact, add an early-warning rule:

~~~yaml
groups:
  - name: checkout-queue-alerts
    rules:
      - alert: CheckoutQueueOldestMessageAgeHigh
        expr: |
          max by (queue, service) (
            queue_oldest_message_age_seconds{service="checkout"}
          ) > 120
        for: 10m
        labels:
          severity: warning
          owner_team: messaging-platform
          alert_family: dependency
        annotations:
          summary: "Checkout queue oldest message age is elevated"
          description: "Oldest message age exceeded 120s continuously for 10m. Check consumer progress and backlog."
          runbook_url: "REPLACE_WITH_MESSAGING_RUNBOOK"
~~~

Metrics and labels here are illustrative; real exporters may name them differently. The 120-second threshold must reflect business SLAs, backlog growth speed, and recovery time. If batch jobs are permitted to wait longer, split queues or workload classes rather than sharing one threshold.

### Using Causal Signals as Supporting Alerts

A pool saturation rule can give owners early notice:

~~~yaml
- alert: CheckoutConnectionPoolSaturated
  expr: |
    (
      db_pool_connections_in_use{service="checkout"}
      /
      db_pool_connections_max{service="checkout"}
    ) > 0.9
  for: 10m
  labels:
    severity: warning
    owner_team: checkout-platform
    alert_family: capacity
  annotations:
    summary: "Checkout connection pool nears saturation"
    description: "Pool utilization exceeded 90% for 10m. Check wait time, timeouts, and dependency load."
    runbook_url: "REPLACE_WITH_CHECKOUT_RUNBOOK"
~~~

This works as an early warning when saturation historically precedes timeouts. If a pool runs safely at 95% without queuing, combine utilization with wait duration or timeout ratio to avoid false positives.

## 6. Setting Thresholds, Windows, and Severities from Evidence

Never pick thresholds just because they look round or memorable. Use postmortem data and baselines to establish:

- Normal values across hours, days, seasons, and workload classes.
- The point where impact begins or error budget burns rapidly.
- Lead time between early signal and user impact.
- Time responders need to intervene before conditions worsen.
- Metric volatility or low-sample behavior.

If a signal starts at 10:02 and users feel impact at 10:07, a rule with `for: 10m` guarantees late detection. Dropping `for` to `0`, however, invites false pages on short spikes. Pick windows so detection plus notification stays within the mitigation runway, pairing with SLO burn alerts when impact already occurs.

| Severity | Purpose | Example |
|---|---|---|
| Info | Record change for analysis | Mild metric anomaly needing no action |
| Warning | Owner inspects or handles during business hours | Sustained queue age growth with SLO still intact |
| Critical | Immediate on-call action required | Fast SLO burn, disrupted user flow, or failed failover |

Severity must tie to actions, response times, and escalation policies. Never promote every new rule to `critical` solely because it came from a major postmortem. Never downgrade severity to cut pages if the failure mode still risks severe impact.

## 7. Adding Metadata and Actionable Context

Every new or edited rule requires clear ownership. Minimum metadata typically includes:

- Stable `service` or `dependency` ID.
- `owner_team` matching the service catalog.
- `severity` aligned with response policy.
- `alert_family` for grouping and reviews.
- `summary` stating service and symptom.
- `description` stating threshold, window, and impact to verify.
- Valid `runbook_url` and `dashboard_url`.

Annotations must say more than "high latency." Specify which p99 or SLO breached, over what window, which service/route is affected, and which runbook link guides handling.

Never put request IDs, user IDs, tokens, personal emails, or sensitive payloads into labels. Keep labels stable and low-cardinality; detailed diagnostics belong in access-controlled traces and logs.

If a postmortem revealed misrouting, update the ownership catalog and routing alongside the rule. Never add `owner_team` to a rule and assume notifications will find the right place; verify receivers, route matchers, escalation policies, and invalid-owner fallbacks.

## 8. Updating Runbooks Alongside Rules

A new rule adds alerts without adding capability if responders do not know what to do. Check whether runbooks need updates on every rule change.

A runbook should cover:

1. Alert meaning and verified failure mode.
2. Related SLI/SLO or metric thresholds.
3. Dashboards and queries used to confirm.
4. Likely root causes and isolation order.
5. Tested impact-mitigation actions.
6. Rollback or failover triggers and authorized roles.
7. Recovery verification criteria.
8. Owner and escalation path.

For example, if a postmortem traced a stuck consumer to connection pool starvation, the runbook should guide checking active/idle connections, wait duration, retry rates, consumer lag, and recent deploys. Never just say "restart consumer" if restarting triggers a retry storm or duplicate processing.

Keep `runbook_url` stable and validate accessibility in CI or reviews. If URLs move, update rule annotations in the same change.

## 9. Regression Testing from Past Incidents

Every alert rule created or modified from a postmortem needs test cases covering both the observed failure mode and normal traffic patterns prone to false positives.

### Minimum Test Suite

| Scenario | Expected Outcome |
|---|---|
| Signal matching past incident | Rule fires within target detection window |
| Signal at normal baseline | Does not fire |
| Short spike under pending duration | No page if policy requires sustained condition |
| Low or zero traffic | No spurious ratios; missing data handled separately |
| Stale metric or dropped scrape | Telemetry alert triggers if configured |
| Consumer recovers | Alert resolves after recovery condition |
| Critical alert | Reaches target receiver and escalation |
| Invalid owner | Routes to fallback |
| Multiple failing instances | Grouping cuts duplicate pages while keeping scope |
| Single-region dependency fault | Alert does not merge with healthy regions |

Use `promtool check rules` for syntax and `promtool test rules` to assert firing/resolved states over sample series. Validate Alertmanager config with `amtool check-config` and run routing tests in staging. Rule tests alone do not prove notifications reach responders; test delivery end-to-end.

Example rule test structure:

~~~yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'queue_oldest_message_age_seconds{service="checkout",queue="payments"}'
        values: '0 30 60 130 140 150 160 170 180 190 200 210'
    alert_rule_test:
      - eval_time: 13m
        alertname: CheckoutQueueOldestMessageAgeHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              queue: payments
              severity: warning
              owner_team: messaging-platform
              alert_family: dependency
~~~

This is a skeleton illustrating test layout. Input series, `eval_time`, label sets, and sample count must align with your actual rule; validate files with the deployed `promtool` version before adding to CI.

### Negative Testing to Prevent Regressions

Do not verify only that the new rule fires on the old outage. Also verify:

- Metric or label renames cannot silently mute the rule.
- New routes do not block alerts for other services.
- Inhibition does not suppress alerts needing independent action.
- Threshold edits keep detection latency within budget.
- Old rules are intentionally retired or replaced rather than leaving two rules paging together.

## 10. Safe Deployment and Rollback

Rule changes require review, testing, and post-deploy observation:

1. Link the action item to the specific incident/postmortem and failure mode.
2. Verify metric availability, units, labels, cardinality, and freshness.
3. Author the rule with annotations, owner, and runbook.
4. Add tests for firing, resolved, normal, missing-data, and routing behavior.
5. Run linting, checks, and unit tests in CI.
6. Deploy to staging or a canary scope first.
7. Monitor alert counts, false positives, detection latency, and delivery success.
8. Widen rollout once metrics look healthy.
9. Roll back rule or route if it triggers a page storm, misroutes, or loses signals.
10. Update the postmortem action item and inventory upon completion.

Manage rule files in version control and review changes like code. Every pull request should cite the incident link, rationale, new metric/threshold, test evidence, and rollback plan.

Never delete an old rule before confirming the new one covers the same failure mode or an alternative safeguard exists. During transitions, schedule cutover explicitly and watch whether both rules fire simultaneously and create duplicate pages.

## 11. Measuring Results After Rule Updates

A change counts as effective only with evidence. Measure before and after over a representative window, inspecting both detection and noise.

| Metric | Measurement | Desired Direction |
|---|---|---|
| Detection latency | Time from signal/impact to firing | Detects within mitigation runway |
| Notification latency | Firing to receiver acceptance | Meets severity target |
| Actionable rate | Actionable episodes / reviewed episodes | Alerts drive useful action |
| False positive rate | False positive episodes / reviewed episodes | Reduced false alerts |
| Duplicate notification ratio | Duplicate notifications / total notifications | Reduced uninformative repeats |
| Owner coverage | Production rules with valid owner / total rules | Zero orphaned alerts |
| Runbook success | Incidents successfully using runbook / incidents needing it | Guidance works in practice |
| Missed detection | Fault tests or incidents lacking matching alerts | Fewer detection gaps |

Never optimize a single metric in isolation. Lower false positive rates paired with rising missed detections mean worse reliability. Fewer notifications paired with higher latency or dropped alerts is also not an improvement.

Record the pre-change baseline. If none exists, instrument measurement first before setting numeric targets. Segment by severity, service, region, and alert family so high warning counts do not mask poor critical page quality.

Custom review metrics can track episodes by disposition:

~~~promql
sum(increase(alert_review_events_total{disposition="false_positive"}[30d]))
/
sum(increase(alert_review_events_total[30d]))
~~~

`alert_review_events_total` in this example is a custom organization-instrumented metric, not a default Prometheus metric. Its denominator covers reviewed episodes only; always publish review coverage and sampling methodology.

## 12. Lifecycle Management and Avoiding Stale Rules

A post-incident rule may prove valuable for a period and then lose relevance as architecture, SLOs, or workloads evolve. Assign every rule an owner and review it periodically.

Review whenever:

- A service changes SLOs, endpoints, dependencies, or traffic profiles.
- Metrics are renamed or instrumentation changes.
- Owning teams or escalation policies change.
- An alert stays chronically unactionable or silent for long stretches.
- A later postmortem shows the rule no longer catches the failure mode.
- A newer rule supersedes it.

Never delete an alert solely for infrequent firing. Check which failure mode it guards, its risk level, and test coverage. When retiring a rule, document the retirement decision, approver, replacement, and effective date.

Maintain an alert rule registry tracking rule name, detection goal, owner, severity, linked SLI/SLO, runbook, originating incident, test file, and last review date.

## 13. Common Mistakes When Turning Postmortems into Alerts

- **Creating a rule for every root cause:** grows alert counts without adding actionability. Focus on failure modes and observable signals.
- **Watching only infrastructure metrics:** misses user impact. Add SLIs/SLOs and business signals.
- **Picking arbitrary thresholds:** produces noisy or late rules. Ground values in baselines, timelines, and detection budgets.
- **Ignoring missing data:** silence gets mistaken for health. Add dedicated freshness and telemetry checks.
- **Omitting owners:** new alerts sit unhandled. Verify catalog, routes, and fallbacks.
- **Skipping runbook updates:** on-call gets extra pages with no guidance. Update runbooks alongside rules.
- **Testing firing only:** misses false positives, bad resolutions, or broken routes. Test normal, missing, recovery, and routing states.
- **Skipping post-rollout measurement:** leaves teams blind to noise or detection impact. Compare baseline against post-deploy results.
- **Leaving old and new rules active carelessly:** causes duplicate pages or conflicting severities. Plan replacement and cutover windows.
- **Closing actions on PR merge:** merged code is not verified production behavior. Close only after testing, live operation, and post-change metrics confirm success.

## 14. Checklist for Completing a Postmortem Action Item

- [ ] Finding includes clear evidence and timeline.
- [ ] Failure mode and user impact are documented.
- [ ] Gap is isolated to telemetry, rule, route, runbook, or response process.
- [ ] Metrics have valid units, labels, freshness, and bounded cardinality.
- [ ] Threshold/window/`for` derive from SLOs, baselines, or recovery times.
- [ ] Severity ties to concrete action and response times.
- [ ] Rule includes owner, summary, description, dashboard, and runbook.
- [ ] Tests cover the past failure mode, normal baseline, missing data, and recovery.
- [ ] Routes, grouping, inhibition, and fallbacks are verified.
- [ ] Change goes through review, version control, rollout, and rollback planning.
- [ ] Baseline and post-deploy measurements exist.
- [ ] Action closes only after acceptance evidence is archived.

Post-incident analysis produces real improvement only when a concrete gap becomes a signal, a rule, an accountable owner, and a repeatable test. When every alert change links to evidence, carries acceptance criteria, and gets measured post-deploy, the alerting system learns from outages without accumulating purposeless rules.
