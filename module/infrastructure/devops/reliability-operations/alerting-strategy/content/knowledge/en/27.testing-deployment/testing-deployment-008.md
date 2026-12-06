# Progressive Rollout and Comparison Against Existing Rules

Modifying an alert rule can change alert timing, the number of alert instances, severity, or the team paged. A new expression might reduce false positives yet miss an incident previously caught. If you replace all rules at once, it becomes hard to tell which change caused a page storm, disappearing alerts, or misrouting.

In DEVOPS_ALERTING_STRATEGY, progressive rollout lets operations teams validate changes within a small scope before expanding. Existing rules act as the baseline; candidate rules are evaluated on the same data and under the same conditions, then run in staging, shadow mode, or canary. Urgent notification authority is transferred only after differences are understood and a rollback plan is in place.

This lesson belongs to the **Testing and Deployment** chapter. After this lesson, you will be able to:

- Establish a baseline from existing rules prior to editing.
- Compare old and new rules on the same data, windows, and label scopes.
- Distinguish syntax checks, unit tests, replay, shadow evaluation, and canary rollouts.
- Deploy changes in a controlled manner by service, environment, region, or alert group.
- Measure firing count, start time, duration, page volume, and incident detection capability.
- Detect duplicate alerts, lost alerts, fingerprint changes, and unintended routing.
- Transfer paging authority in phases and safely retire old rules.
- Define stop criteria, rollbacks, and decision authority.

## 1. Why Progressive Rollout Matters

Alerting is a system that drives human response. A rule does more than emit a status row; it can wake an on-call engineer, open an incident, trigger escalation, or cause a critical signal to be overlooked.
Broad one-shot changes carry several risks:

- An overly sensitive new threshold causes a sudden surge in page volume.
- An overly high new threshold prevents real incidents from firing.
- Changed labels break Alertmanager route matching.
- Changed `group_by` merges alerts across the wrong scopes.
- New inhibitions mask independent alerts.
- Altered annotations or templates deprive responders of context.
- New rules rely on metrics or labels absent in certain regions.
- Some services have not yet upgraded instrumentation while the rule is already deployed.

Progressive rollout shrinks the blast radius and allows observing real outcomes. When a step encounters issues, the team can pause within a small scope and fix the root cause before continuing.

## 2. Establishing a Baseline from Existing Rules

Before changing anything, capture how the current rule operates. A baseline is not just YAML content; it includes runtime behavior and how notifications reach responders.

For every relevant alert, record:

- Alert name and operational purpose.
- PromQL expression and dependent metrics.
- Range window, evaluation interval, and `for` duration.
- Labels used for identity, grouping, and routing.
- Annotations, runbooks, and dashboards.
- Current severity and receiver.
- Regions, services, or environments in scope.
- Firing frequency, firing duration, and page volume.
- Past incidents detected or missed.
- Relevant silences, inhibitions, or routes.
- Owner and change approver.
Collect data over a period representative of traffic and operational cycles. One week may miss monthly workloads, holidays, or batch jobs. Choose the observation window based on service cycles and incident history.

### Record Behavior, Not Just Configuration

A rule may sit in the repository without ever firing due to low traffic or wrong labels. Therefore, the baseline should combine configuration and operational evidence:

| Item | Baseline to Record |
|---|---|
| Condition | Expression, threshold, range window, `for` |
| Scope | Service, environment, region, cluster, route |
| Behavior | Firing/resolved timestamps and durations |
| Impact | Page, ticket, chat, or no notification sent |
| Quality | Known true positives, false positives, missed detections |
| Dependencies | Metrics, recording rules, routes, inhibitions, receivers |
| Ownership | Service owner, alert owner, and on-call team |

If no firing history or incidents are linked to the alert, explicitly note that the baseline lacks data. Do not assume an existing rule is healthy simply because nobody complained.

## 3. Defining Change Objectives Before Writing New Rules

A solid change needs a testable hypothesis. Examples:

- Reduce pages caused by low traffic making error ratios fluctuate.
- Detect earlier when SLO burn rate rises.
- Separate dependency alerts from service impact alerts.
- Reduce duplicate pages when multiple regions experience a shared root cause.
- Add labels to route to the right owner.
- Preserve detection of past incidents while eliminating confirmed false positives.

Explicitly state what must improve and what must not regress. Example:
    Objective:
    - Reduce non-actionable pages caused by overly small request denominators.
    - Keep detecting when error ratio exceeds threshold under sufficient traffic.
    - Do not increase P1 incident detection latency.
    - Do not change the alert's receiving team.

    Scope:
    - Service: checkout
    - Environment: production
    - Region: ap-southeast-1 first, then expand

    Acceptance criteria:
    - Unit tests for low traffic and normal traffic pass.
    - Shadow comparison shows no missed known cases.
    - Page volume does not grow beyond agreed limits.
    - Runbook and routing preserve the right owner.

Objectives need measurable metrics or testable scenarios. Avoid vague goals like "make alerts better" without specifying desired behavior.

## 4. Fair Comparison Between Old and New Rules

Old and new rules must be evaluated against the same data source, timestamps, and scope. If the old rule uses metric A while the new rule uses metric B with a different scrape interval, differences may come from the data rather than rule logic.

When comparing, try to hold constant:

- Time range and evaluation timestamps.
- Input series or identical historical dataset.
- Label scope: service, environment, region, and route.
- Evaluation interval.
- Dependent recording rules.
- Missing-data and zero-traffic handling.
- `for` duration, or explicitly document that `for` is the variable under evaluation.
- How outputs map to alert instances.

If multiple factors change simultaneously, split them into smaller steps or design tests to isolate which factor caused each difference.

### Comparing Expressions on Identical Data

Suppose the old rule alerts when error ratio exceeds 5%:
    sum by (service, region) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service, region) (
      rate(http_requests_total[5m])
    ) > 0.05

The new rule requires minimum traffic and uses a longer window:

    (
      sum by (service, region) (
        rate(http_requests_total{code=~"5.."}[10m])
      )
      /
      sum by (service, region) (
        rate(http_requests_total[10m])
      )
    ) > 0.05
    and on (service, region)
    (
      sum by (service, region) (
        rate(http_requests_total[10m])
      ) > 1
    )

This is an illustrative example. Metric labels, requests-per-second units, and thresholds must be verified in the real system. When comparing, run both expressions over the same historical interval and store outputs at matching evaluation timestamps.

If the new rule uses 10 minutes instead of 5 minutes, it will react more slowly to brief spikes. This trade-off must be evaluated against known incidents or test cases, not merely by counting fewer false positives.

## 5. Comparing Firing Outcomes Over Time

Do not merely count how many times alerts fired. Compare start times, end times, durations, and scopes of individual alert instances.

| Comparison Metric | Question to Answer |
|---|---|
| First firing time | Does the new rule detect earlier or later? |
| Last firing time | Does the new rule resolve sooner or stay active longer? |
| Firing duration | How do `for` and the range window alter duration? |
| Alert instance count | Did affected services/regions/routes change? |
| Page count | How many pages do responders receive from each rule? |
| Duplicate count | Do two rules page simultaneously for one root cause? |
| Missing cases | Were there past incidents the new rule missed? |
| New cases | Does the new rule catch scenarios the old rule missed? |
| Routing result | Does the alert reach the right receiver and escalation policy? |

Normalize alert instances by operationally meaningful labels. If the new rule changes `alertname` or label sets, fingerprints will differ; you cannot simply compare raw fingerprint strings and assume a new incident occurred.
Create a mapping table between old and new rules: which alert replaces which, which labels changed, and where one alert was intentionally split into multiple alerts.

## 6. Classifying Differences: Equivalent, Improvement, or Regression

Every difference between old and new rules must be classified:
- Equivalent: both detect the same condition within a comparable timeframe.
- Improvement: detects more accurately, earlier, or with less noise without losing actionable cases.
- Regression: misses incidents, detects too slowly, causes duplicate pages, or misroutes.
Example matrix:

| Situation | Old Rule | New Rule | Assessment |
|---|---|---|---|
| High error ratio, normal traffic | Firing | Firing | Equivalent |
| High error ratio during very low traffic | Firing | Not firing | Potential improvement; verify no real faults missed |
| Short error spike under 2 minutes | Firing | Not firing | Evaluate against SLOs and impact |
| Sustained 10-minute error | Firing | Fires past threshold | Acceptable if detection time remains within target |
| One region missing metrics | Unclear non-firing | No series | Unsafe; must handle missing telemetry |
| `team` label changed | Old route right | Default receiver | Routing regression |

Do not label a reduction in alert count as an "improvement" automatically. Every case where the new rule does not fire must be cross-checked against user impact or incident history.

## 7. Pre-Rollout Verification Layers

Progressive rollout should span multiple verification layers. Each layer catches a different class of bugs.

| Layer | Method | What Is Verified |
|---|---|---|
| Static validation | YAML parsing, `promtool check rules`, `amtool check-config` | Valid structure and syntax |
| Unit test | `promtool test rules` with input series | Expression logic, `for`, and labels |
| Historical replay | Evaluate old/new rules on identical historical data | Differences across time and scope |
| Staging | Run with test environment telemetry | Instrumentation, labels, and integrations |
| Shadow evaluation | New rule computes results without paging | Real behavior without impacting on-call |
| Canary rollout | Enable notifications in a small scope | Routing, delivery, and on-call load |
| Progressive expansion | Expand by service/region | Behavior as scale grows |
| Full rollout | Switch entire scope | New configuration becomes primary |

Do not skip static validation or unit tests just because staging exists.
Each layer should have explicit pass/fail criteria and record the artifact or commit tested.

## 8. Shadow Evaluation: Running New Rules Without Paging

Shadow evaluation allows a new rule to be evaluated in production or on production-equivalent data while preventing results from reaching urgent paging receivers.

One implementation pattern:

- Keep the old rule actively paging.
- Load the new rule with a distinct `alertname` for differentiation.
- Attach label `rollout_stage=shadow`.
- Route shadow alerts to a test receiver or exclude them from paging routes.
- Record firing/resolved states for comparison.
- Never create broad silences that could accidentally block old alerts.

Example shadow rule:

    - alert: CheckoutHighErrorRatioCandidate
      expr: <candidate-expression>
      for: 5m
      labels:
        service: checkout
        team: checkout-oncall
        environment: production
        severity: info
        rollout_stage: shadow
      annotations:
        summary: Candidate rule for comparison
        description: This alert is evaluated for comparison and must not page.

This example shows structure only. In practice, the expression must be valid PromQL and shadow routing must be verified with tests. Do not rely on `severity=info` alone to prevent paging; configure an explicit route for `rollout_stage=shadow` to a non-urgent receiver or isolated observation system.
### Risks of Shadow Rules

- A new `alertname` yields a different fingerprint and can create separate alert series.
- The `rollout_stage` label can alter grouping or matchers.
- If the shadow route is missing, alerts may fall into the default receiver.
- Reusing the exact same `alertname` and labels can cause old and new rules to collide or become indistinguishable.
- Shadow alerts still consume evaluation and storage resources.
- If the shadow receiver is unmonitored, comparison data may be lost.

Verify shadow routes using fixtures before loading into production. Confirm notifications do not hit pagers while firing states remain observable in the comparison system.

## 9. Canary by Service, Region, or Alert Group

Once shadow results build sufficient confidence, move to canary: only a subset of scope receives the new behavior or notifications from the new rule.

Common rollout dimensions:

- One service with a representative owner and traffic.
- One region before expanding across regions.
- One lower-risk environment before production.
- One group of alerts sharing semantics.
- One ready receiver group or on-call team.

Example sequence:

    Staging
       |
       v
    Production / Region A
       |
       v
    Production / Region B
       |
       v
    Remaining services
       |
       v
    Full rollout

This sequence is illustrative. Select a canary with representative telemetry, ready owners, and independent rollback capability.
### Percentage-Based Traffic Rollout Is Not Always Possible

Prometheus rules typically evaluate over time series and label scopes. Without a stable dimension isolating 10% of a workload, you cannot simply tell a rule to apply to 10% of requests. Canaries can target regions, clusters, services, or instance groups if metric labels support them.

Do not invent random or high-cardinality labels just to slice rollout percentages. If per-instance canaries are needed, use stable bounded instance groups and confirm aggregation expressions do not strip the required dimension.

### Defining Canary Scope Clearly

Each stage should specify:

- Selector or label scope applied.
- Whether the old rule or new rule holds paging authority.
- Receiver receiving alerts.
- Person monitoring results.
- Minimum observation window.
- Stop and rollback thresholds.
- Criteria to expand to the next scope.

Never leave a service or region accidentally covered by both paging policies without explicit deduplication and ownership rules.

## 10. Managing Overlap Between Old and New Rules

During transition, old and new rules may fire at the same time. If both page, responders get duplicates. If the new rule changes `alertname` or labels, Alertmanager may treat them as two distinct alert instances.
Handling strategies:

1. **Shadow non-paging:** new rule evaluates but routes only to observation.
2. **Single paging owner:** only one rule holds paging authority per canary scope.
3. **Explicit migration mapping:** document which new alert replaces which old alert.
4. **Controlled overlap:** allow both rules to page simultaneously only when transition verification requires it, time-bounded, with receivers notified it is a test.
5. **Retire after evidence:** disable the old rule only after the new rule meets criteria and has a rollback plan.

Do not abuse inhibition to hide duplicates arbitrarily. Inhibition depends on source-target relationships and can suppress independent alerts. Do not assume grouping guarantees two rules with different fingerprints will always merge into one notification.

### Changing Alert Names and Labels

Changing `alertname` can affect dashboards, silences, routing matchers, runbooks, alert catalogs, and incident histories. Changing labels alters fingerprints and group keys. Before migration, locate all consumers depending on those names and labels across repositories and accessible deployment systems.

In the pull request, describe:

- Old name and new name.
- Old labels and new mapping.
- Before and after receivers.
- When the old rule stops paging.
- How active silences are handled.
- How to roll back if the new alert is not equivalent.

## 11. Measuring Effectiveness During Canary

Watching firing status alone is not enough. Track both detection quality and responder impact.

Useful metrics:

- Firing alert instances by rule and scope.
- Notifications and pages by receiver.
- Duplicate page rate.
- Time from condition start to firing.
- Time from firing to acknowledgement.
- Percentage of alerts rated actionable.
- Confirmed false positives.
- Missed detections or regressions relative to known incidents.
- Percentage of alerts missing labels or annotations.
- Unexpected notifications hitting the default receiver.
- Evaluation resources and reload errors.
You can build a daily or per-incident comparison table:

| Metric | Existing Rule | Candidate Rule | Goal |
|---|---:|---:|---|
| Page count | 42 | 28 | Reduce non-actionable pages |
| Duplicate pages | 8 | 1 | Reduce duplication |
| Known incidents detected | 6/6 | 6/6 | No coverage loss |
| Median detection delay | 2 min | 3 min | Stay within target |
| Missing-label alerts | 0 | 0 | No increase in schema errors |

Numbers in the table are hypothetical examples, not default targets. Teams must set targets from SLOs, incident history, and response capacity.

### Evaluate by Incident, Not Just Averages

A rule can cut overall pages by 50% yet miss a single P1. That cannot count as an improvement. Analyze by incident severity and critical scenarios; retain test cases representing past incidents.

## 12. Criteria for Expanding, Stopping, and Rolling Back

Define decision criteria before starting a canary. Do not wait for a page storm to debate whether to roll back.

### Expansion Criteria

Expand when:

- Unit tests and static validation pass.
- Shadow comparison has no unexplained missed cases.
- New alerts carry complete labels and annotations.
- Receivers and escalation policies are verified.
- Page volume stays within agreed limits.
- No regression in detection time for critical scenarios.
- Owners and on-call teams confirm content is useful.
- Artifacts and rollback versions are ready.
### Stop or Rollback Criteria

Halt the rollout if:

- Known P1/P2 alerts stop firing.
- Notifications hit the wrong team or default receiver unexpectedly.
- Page volume climbs beyond control thresholds.
- Unexplained divergences appear between shadow and canary.
- Metrics are missing or label scope is incomplete.
- Rule evaluation or reload fails.
- Inhibition masks independent alerts.
- Templates lack actionable context.
- Responders cannot acknowledge or handle new notifications.

Rollback may involve restoring the old rule, disabling candidate paging, restoring prior routes or templates, and confirming delivery. Do not merely revert a file; verify the configuration reloaded and the alert path is working again.

## 13. Example Rollout of a Threshold Change for Checkout

Suppose `CheckoutHighErrorRatio` currently fires when error ratio exceeds 3% over a 5-minute window with `for: 3m`. The team wants to switch to a 10-minute window and add a minimum traffic requirement to cut noise.

### Step 1: Baseline

Gather firing history, pages, incidents, and low-traffic intervals. Pick at least one real incident the old rule caught accurately and one confirmed false-positive period.

### Step 2: Test on Identical Data

Run old and candidate rules on identical input series. Verify:

- Real incidents are still detected.
- Low traffic does not produce false pages.
- Short spikes are not ignored if they cause meaningful impact.
- `service`, `region`, `team`, and `severity` labels do not change unintentionally.
- Detection time still meets targets.
### Step 3: Shadow

Load the candidate with a separate `alertname` and `rollout_stage=shadow`. Route to the observation receiver. The old rule remains the only one authorized to page.

### Step 4: Canary

Pick one region with representative traffic and owner. Switch paging authority to the candidate in that region; keep the old rule for remaining regions or keep the old rule in observation mode as designed. Never let both page for the same scope.

### Step 5: Compare

During observation, compare firing times, page volume, incident detection, and missed cases. If the candidate misses a critical incident, halt expansion and refine the expression.

### Step 6: Expand and Retire

Once criteria pass, expand region by region. When the entire scope runs steadily on the candidate, retire the old rule in a separate change, update catalogs/runbooks, and keep a deployable rollback commit.

## 14. Testing Interactions Beyond the Expression

A rule can be right in isolation yet fail when combined with the rest of the system.

Verify:

- Do alert labels match routes and inhibitions?
- Does grouping preserve region or service distinctions?
- Does the receiver have active on-call schedules and escalations?
- Do templates read new labels properly?
- Do existing silences still match after renaming alerts/labels?
- Do dashboards and runbooks still find the alert?
- Were dependent recording rules deployed ahead of the alert rule?
- Did Alertmanager reload the new configuration cleanly?
- Does the default route receive unexpected alerts?
- Do resolved notifications reach the right receiver?

End-to-end testing requires a test alert in an appropriate environment, verifying end-to-end flow from Prometheus to Alertmanager to the receiving channel. Never inject fake pages onto production schedules without an approved drill plan.
## 15. Rollback and Restoring Prior State

A clean rollback requires knowing the exact previous version and scope of changes.

Procedure:

1. Identify the commit/artifact deployed prior to the candidate.
2. Halt rollout expansion.
3. Disable or switch the candidate back to non-paging per plan.
4. Restore rules, routes, and templates known to work.
5. Verify Prometheus loaded the rules and re-evaluated alert states.
6. Verify Alertmanager reload, receivers, and notification delivery.
7. Send a synthetic alert to verify the pipeline.
8. Monitor page volume and alert coverage post-rollback.
9. Document root cause, impact scope, and decision.
10. Create a new change with added tests before retrying.

If the change created silences, inhibitions, or state tied to new labels, rollback must review those states too. Never assume reverting a commit automatically clears silences or unblocks suppressed notifications.

## 16. Common Mistakes

- **Changing all rules at once.** Impossible to tell which change caused a regression.
- **Skipping the baseline.** No basis to prove the new rule performs better.
- **Comparing across different data or time ranges.** Differences do not isolate rule logic.
- **Counting only fewer alerts.** Incidents may have been silently missed.
- **Letting both old and new rules page.** Responders get duplicates and lose clarity on the primary source.
- **Untested shadow routes.** Candidates may leak into the default pager.
- **Unrepresentative canary scope.** Results fail to predict other regions or services.
- **Ignoring label/fingerprint migrations.** Silences, routes, and dashboards break.
- **Ignoring missing data.** Candidate stops firing because telemetry vanished yet gets mistaken as healthy.
- **Lacking rollback triggers.** Decisions stall during a regression.
- **Testing only PromQL.** Routing, templates, receivers, and on-call paths may still be broken.
- **Deleting old rules too early.** No fallback remains when the candidate fails.

## 17. Self-Check
1. What information should an alert rule baseline store?
2. Why must old and new rules be compared on the same data and evaluation timestamps?
3. What distinguishes static validation, unit tests, historical replay, and shadow evaluation?
4. How must a shadow rule be routed to avoid generating pages?
5. Along which dimensions can a canary be selected when Prometheus rules evaluate over time series?
6. Why shouldn't two rules page for the same scope during migration?
7. What metrics should be tracked besides firing counts?
8. How do you distinguish an improvement from a regression when a new rule fires less often?
9. What conditions permit expanding a rollout?
10. What must be verified after rollback to be sure the alert path works again?

**Suggested answers:** A baseline includes expression, threshold, `for`, labels, annotations, receiver, firing history, page volume, incidents, and owner. Identical data and timestamps separate logic differences from traffic or telemetry differences. Static validation checks structure; unit tests verify deterministic inputs/outputs; historical replay compares past data; shadow evaluates candidates on real data without paging. Shadow rules must route to an observation receiver or separate system with tests proving they never reach pagers. Canaries can select by service, environment, region, cluster, or stable instance group. Two paging rules create duplicates and blur ownership. Track detection delay, missed cases, page volume, duplicates, routing, labels, and evaluation errors. Fewer firings count as an improvement only when critical incidents are still detected. Expand only when tests, shadow, routing, ownership, and rollback meet criteria. Post-rollback, confirm reload, rules, receivers, synthetic delivery, and coverage.

Progressive rollout turns alerting changes into a sequence of evidence-backed decisions. When existing rules serve as the baseline, candidates are compared on identical data, shadow runs produce no pages, and canaries have clear scopes and owners, teams can safely roll out changes while controlling missed alerts, duplicate notifications, and rollback readiness.
