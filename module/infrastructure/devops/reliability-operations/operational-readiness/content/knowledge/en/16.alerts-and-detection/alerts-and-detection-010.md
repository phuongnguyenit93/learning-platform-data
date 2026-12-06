# Reviewing Unactionable or Obsolete Alerts

An alert has value only when it helps a person or system make a useful decision. If recipients do not know what to check, lack permissions or tools to act, or cannot tell when the situation is resolved, that alert adds toil rather than reducing risk. Alerts that were once valuable can also grow obsolete after architecture, SLOs, dependencies, on-call rotations, or operational workflows evolve.

Alert review is a periodic and event-driven activity to determine which rules to keep, tune, downgrade, merge, convert into tickets/watches, or retire. Reviews must rely on evidence covering impact, frequency, signal quality, actionability, and service scope. Do not delete an alert merely because it fires rarely; a rare alert may guard against a catastrophic failure. Conversely, do not preserve a noisy page simply because it has existed for years or was added after a past incident.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, alert lifecycle governance is part of production operational capability. Services must prove every page has a purpose, owner, trigger condition, concrete action, and runbook; every watch/ticket has a tracking queue; and obsolete rules are updated or retired under control. Operational Readiness Reviews (ORR) should examine both rule quality and how teams maintain rules post-handoff.

## Why review alerts?

Alerts reflect architecture and operations at a single point in time. Over time, services change: dependencies are swapped out, jobs move to new platforms, SLOs shift, autoscaling absorbs former spikes, owning teams rename, or runbooks move. Unmaintained alerts begin reporting things no longer true, routing to teams no longer accountable, or instructing responders to run obsolete commands.

Periodic reviews help:

- Cut unactionable pages and unnecessary after-hours wake-ups.
- Spot rules misaligned with current architecture, SLIs/SLOs, or dependencies.
- Fix stale routing, owners, severities, dashboards, and runbooks.
- Separate noisy signals from vital risks currently measured poorly.
- Uncover detection gaps revealed by incidents that monitoring missed.
- Eliminate duplicates, cascading chains, and zero-value notifications.
- Verify alerts keep working across releases, platform upgrades, and shift changes.
- Produce governance evidence showing alerts are maintained throughout the service lifecycle.

Alert fatigue does not stem solely from high page counts. Even a rare page that consistently misroutes, lacks a runbook, or cannot be verified erodes responder trust. Quality is measured by ability to cut impact—not by how many rules exist.

## Signs an alert needs review

An alert likely needs review when exhibiting one or more of these signs:

- Responders routinely acknowledge without taking any action.
- The runbook says only "check the system," lacking verification steps or decision criteria.
- The alert fires often under normal conditions and auto-resolves without intervention.
- The alert fires routinely during maintenance windows or after an accepted architectural change.
- One root failure spawns multiple pages from related metrics or services.
- Rules route to retired teams, empty schedules, or dead paging endpoints.
- Services, endpoints, queues, databases, or dependencies named in payloads have been replaced.
- Thresholds were copied from another environment and misfit current baselines/SLOs.
- Alerts rely on uninstrumented, renamed, or wrongly labeled/high-cardinality metrics.
- Alerts measure raw resources without tying to user impact or risk.
- Nobody knows the rule's owner, intent, or approver.
- A real incident occurred without timely alert detection.
- High-severity alerts have never had firing, routing, or escalation tested.
- Alerts sit muted/silenced long-term without expiration or remediation plans.

These signs trigger a review—they do not automatically justify deletion. Frequent pages could mean bad thresholds, or an unfixed chronic operational bug. Identify root causes and detection risks before changing any rule.

## Distinguishing unactionable alerts from obsolete alerts

These categories overlap yet demand distinct responses.

| Category | Signs | Questions to ask | Typical resolution |
|---|---|---|---|
| Unactionable | Responders lack clear next steps, runbook, or decisions | Does this page require immediate human intervention? What mitigates impact? | Rewrite rule/runbook, downgrade to watch/ticket, or retire if zero value |
| Obsolete | Service, metric, dependency, owner, or SLO changed | Does the rule still measure a live risk and reach the right owner? | Update signal, threshold, route, severity, or retire old rule |
| Duplicate | Multiple alerts describe the same symptom or cause | Which alert provides unique, essential context? | Group, deduplicate, inhibit, or merge rules |
| Overly sensitive | Brief spikes or normal variance trigger pages | Do windows, sample floors, and thresholds reflect real impact? | Tune windows, hysteresis, baselines, or notification tier |
| Too slow | Fires long after SLOs are already breached | Is there a reliable leading indicator and mitigation? | Add burn-rate, trend, or capacity alerts |
| Unreliable | Missing metrics, tiny denominators, failed scrapes, inconsistent data | Does the rule distinguish outages from lost telemetry? | Fix instrumentation, add no-data handling, or stop relying on bad signal |
| Unowned | Broken route or unstaffed owning team | Who is accountable for receiving and resolving it? | Assign owner and test routing before continuing to page |

Unactionable alerts sometimes belong as tickets, provided delaying action does not worsen impact. Obsolete alerts often warrant retirement—only after confirming no consumers or risk paths still rely on them.

## Standards for an actionable alert

A good page tells recipients what is wrong, why immediate response matters, and the first safe step. Evaluate rules against these standards.

### 1. Concrete symptom or risk

Titles and descriptions must state what is happening, on which service or component, and in which environment/scope. `High CPU` is too vague. A helpful description reads: "orders-api is low on CPU headroom and checkout latency risks breaching SLO." Alerts need not pinpoint root causes, yet must report reliable symptoms.

### 2. Clear impact or urgency

Pages must link to user impact, data/security risks, SLOs, or imminent hard limits. Long-term trends suited for business hours belong in tickets or watches. Explain explicitly why on-call must wake up right now.

### 3. Safe, feasible actions

Runbooks must lay out verification steps and actions executable by the paged role—such as identifying bad releases, pausing rollouts, shifting traffic, shedding load, enabling degraded modes, or escalating to dependency owners. When responders lack execution rights, specify who holds them and how to engage.

### 4. Recovery and success criteria

Responders need to know when actions worked: error rates falling, queue age stabilizing, request success returning, dependencies recovering, or business invariants passing. Without clear resolve criteria, alerts risk closing merely because a metric dipped briefly below threshold.

### 5. Explicit owner and escalation path

Alerts must route to an accountable team with backup escalation if unacknowledged and a maintainer for the rule itself. A generic shared alias fails if nobody claims ownership.

### 6. Sufficient evidence and context

Link to relevant dashboards, traces, logs, SLOs, and release/config histories. Never dump sensitive payloads or giant logs into pages. Ensure on-call holds shift-time access permissions to every evidence source.

### 7. Tested and maintained

Test rules across firing, resolving, routing, and escalation. Have non-authors walk through runbooks. Set review schedules and event-driven triggers whenever architecture or processes shift.

## Evidence-based alert review workflow

Effective reviews move from inventory to decisions and verified rollouts. Never begin by deleting low-frequency rules, as trigger counts alone understate rare catastrophic risks.

### Step 1: Build an inventory and define scope

Pull active rules from monitoring platforms, alert managers, paging tools, service catalogs, and config repos. For each rule, record:

- Alert ID/name, expression, and metric/log/event source.
- Service, component, environment, region, and dependencies.
- Severity, notification route, owner, and escalation policy.
- Linked runbook, dashboard, and documentation.
- Created date, last modified date, author, and version/config revision.
- Status (`enabled`, `disabled`, `silenced`, or `deprecated`).
- Similar rules or rules sharing fingerprints/groups.

Inventories must cover pages, ticket alerts, watch signals, no-data rules, and platform-generated alerts. Inspecting only git repos misses UI-configured alerts firing in production.

### Step 2: Gather history and context

Inspect firing/resolved histories, notifications, acknowledgements, escalations, incidents, and recent changes across a timeframe representative of workload cycles. For monthly or seasonal jobs, a few days of history cannot prove a rule obsolete.

Useful data points:

- Firing counts, page counts, and notification totals.
- Firing durations and flapping counts.
- Acknowledgement rate and time to acknowledge.
- Instances where responders acted per runbook.
- Instances where pages yielded zero action or auto-resolved.
- Incidents caught or missed by the alert.
- Silence frequency, durations, and reasons.
- Changes to services, SLOs, metrics, dependencies, ownership, and schedules.

Do not equate "zero incidents" with "useless alert." Rare edge cases may simply not have occurred recently, or the alert prevented outages early. Pair history with threat/risk models, fault history, and simulated tests.

### Step 3: Assess necessity

Ask whether the underlying risk still exists. If a service migrated off an old database, connection pool alerts for that legacy database can retire once zero remaining workload is verified. Conversely, a rare, high-consequence fault alert stays valuable despite months of silence.

Evaluate:

- Which risk or user journey the rule protects.
- Criticality and impact if the rule vanished.
- Whether another signal catches the same risk faster or better.
- Whether proven self-healing removes the need to page.
- Whether the alert fills blind spots missed by other SLOs/dashboards.
- Whether the risk fits tickets, capacity reviews, or security processes instead.

Never retire critical-risk protection alerts just because they rarely prompt immediate manual fixes. Instead, adjust trigger criteria, test periodically, or keep as rare safety guards.

### Step 4: Evaluate actionability

Run a walkthrough: if this alert fired right now, what would on-call do in the first 5 minutes? Do they grasp the symptom, know which dashboard to check, hold permissions, have a runbook, and know the next move? Record every "no."

A simple assessment rubric:

| Criterion | Pass when | If failing |
|---|---|---|
| Meaning | Title/description clearly state symptom and scope | Rewrite name, description, and labels |
| Urgency | Justifies shift-time reaction | Downgrade to ticket/watch or tighten page condition |
| Action | Concrete, safe, authorized steps exist | Write runbook, fix permissions, or transfer owner |
| Owner | Service/team owner and backup route exist | Assign owner, fix routing, and test escalation |
| Evidence | Useful dashboards/logs/traces or queries linked | Add links and check permissions |
| Recovery | Clear verification and resolve criteria exist | Define recovery thresholds/hysteresis |
| Test | Rule and route tested | Add tests before re-enabling |

Composite numerical scores are unnecessary. Failing a single core item like ownership or safe actions means a page is not ready.

### Step 5: Inspect signal quality and thresholds

Confirm metrics still exist, units and labels match, queries run error-free, denominators make sense, and data stays fresh. Compare past firings against SLIs/SLOs, incidents, and real behaviors. Evaluate windows, `for` durations, thresholds, hysteresis, no-data behavior, and resolve conditions.

If an alert fires routinely during normal deploys, determine whether it represents real impact, expected transient behavior, or an instrumentation gap. If it fires only after prolonged SLO breaches, introduce burn-rate or leading indicators. Never raise thresholds purely to drop page volume without checking missed-detection risk.

### Step 6: Analyze duplicates and causal relationships

Cluster alerts by service, dependency, symptom, failure domain, and incident. Identify root symptoms vs. downstream consequences or supplemental diagnostics. Prefer grouping, deduplication, or inhibition over deleting diagnostically helpful rules.

For example, `DatabaseUnavailable` may trigger database pages, API 5xx, pool exhaustion, and worker lag. One primary page suffices to wake on-call; companion alerts bundle inside the incident for context. Yet if worker lag carries an independent business deadline, never suppress it solely because the DB alert fires.

### Step 7: Choose an action and record rationale

Assign each rule an explicit decision:

- **Keep:** still vital and actionable as configured.
- **Tune:** adjust expression, threshold, window, labels, severity, or recovery criteria.
- **Rewrite:** redesign because current signal or logic no longer fits.
- **Re-route:** update owner, paging target, or escalation.
- **Merge/group:** consolidate notifications or group related alerts.
- **Downgrade:** move from page to ticket/watch/notification when immediate response is unnecessary.
- **Retire:** decommission after confirming risks are covered elsewhere or gone.
- **Replace:** swap in a new rule while guarding against detection gaps during transition.

Record rationale, approver, residual risks, effective date, and rollback plan. If evidence is lacking, keep status as `review pending` and gather data rather than retiring prematurely.

### Step 8: Execute changes under control

Edit rules via managed configuration, peer review, and version control per org standards. Avoid live production UI edits un-synced with repositories or audit trails. Changes to severity, routing, or retirement require approvers and awareness of shift impact.

When replacing rules, run old and new in parallel over an observation window without double-paging—using test receivers, shadow evaluation, or non-paging modes if available. Disable legacy rules only after validating replacements with a rollback path ready.

### Step 9: Test and monitor post-change

Test firing, resolution, routing, dedup/grouping, escalation, and runbooks using test events or safe environments so uninvolved responders stay asleep. Post-rollout, monitor page volumes, false positives, incident detection, and protected risk signals.

### Step 10: Update inventory and review schedule

Record rule version, owner, next review date, and review triggers. Sync alert catalogs, service catalogs, runbooks, and ORR evidence. Every new or modified alert must keep a clear maintainer.

## Alert disposition options

### Keep

Keep alerts guarding significant risks with proper thresholds, routes, clear actions, and recent tests. Rare-firing alerts stay worth keeping when protecting severe edge cases—just document why they remain necessary.

### Tune

Tune when intent remains sound yet triggers or dispatch fall short. Common edits:

- Calibrate thresholds to SLOs, baselines, and capacity.
- Add hold durations, hysteresis, or minimum sample counts.
- Fix labels, annotations, owners, severities, and runbook URLs.
- Add no-data handling or scrape-failure checks.
- Convert pages into tickets or watches.
- Split overly broad rules by endpoint, region, or dependency.

Always weigh false-positive vs. missed-detection trade-offs. Never stretch `for` durations solely to stop flapping if doing so pushes pages past the mitigation window.

### Merge/Group

Merge when multiple rules fire redundant pages for the same symptom or failure domain, preserving diagnostic metrics and annotations inside the group. Keep grouping keys tight enough not to merge unrelated incidents.

### Downgrade

Move pages to tickets/watches when signals do not need immediate human action. Downgrades still require owners and deadlines—never dump real risks into unmonitored backlogs. Add escalation rules if conditions persist, widen, or approach limits.

### Retire

Retire rules when components or risks vanish, replacements cover them completely, metrics are deprecated, or operational value hits zero. Before retiring:

1. Confirm services/dependencies stopped or another rule covers the risk.
2. Check periodic job schedules, seasonal traffic, and rare consumers.
3. Confirm sign-off from related system owners.
4. Document rationale, retirement date, approver, and restoration steps.
5. Disable per change process, monitor, and verify zero detection gaps.
6. Clean up legacy configs/metrics only once no other consumers depend on them.

Disabling rules first and investigating later invites blind spots. High-risk guards need replacements or formal risk acceptance prior to shutdown.

## Special cases requiring caution

### Rare alerts with severe consequences

Data loss, quorum loss, backup failures, or unauthorized access alerts may stay silent for months. Low firing counts never justify retirement. Assess likelihood, impact, alternative detection, and run periodic tests—keeping the rule while sharpening tests and runbooks.

### Alerts tied to renamed metrics

Releases or new instrumentation frequently rename metrics. If queries return no data, never assume healthy state. Inspect metric discovery, scrape targets, label schemas, and evaluations, adding monitoring-gap alerts to catch lost signals.

### Long-silenced alerts

Silences are temporary tools for maintenance or known states; prolonged silences mask outages. Audit creator, rationale, matchers, expiry, and underlying firing history. Retire obsolete rules properly rather than masking them indefinitely.

### Alerts made unactionable by self-healing automation

When automation reliably heals issues, convert pages into informational events or watches. Continue monitoring automation outcomes and page when self-healing fails, loops excessively, or exhausts capacity. Never remove observability purely because automation exists.

### Long-term capacity alerts

Capacity forecasts need planning review, not midnight pages. Route them to tickets or planning alerts with deadlines tied to provisioning lead time. Page only when time-to-exhaustion shrinks below remediation lead time or threatens service before the next business shift.

### Security and compliance alerts

Never downgrade or retire security alerts based solely on false-positive counts without Security owner coordination. Account for threat models, detection sources, investigative mandates, and incident workflows. Improve enrichment, correlation, and confidence instead of blinding detection.

## Measuring alert quality and review effectiveness

Fewer alerts alone do not equal higher quality. Track noise alongside detection capability and remediation outcomes together.

Useful metrics:

- **Actionable page rate:** share of pages driving meaningful investigation or action.
- **No-action page rate:** share acknowledged/resolved without action, broken down by cause.
- **False-positive rate:** share of firings not reflecting intended risk upon review.
- **Missed-detection count:** live incidents current rules failed to catch on time.
- **Duplicate page rate:** redundant pages per root cause in one incident.
- **Stale rule count:** rules overdue for review, unowned, or carrying broken runbook links.
- **Routing failure rate:** pages missing intended responders or failing escalation.
- **Detection latency:** elapsed time from condition onset to alert firing.
- **Acknowledgement/escalation time:** elapsed time to claim ownership and escalate.
- **Review completion:** percentage of rules reviewed on schedule with closed action items.
- **Coverage:** share of critical journeys/SLOs/risks covered by appropriate detection.

Standardize definitions. A page where on-call verifies safe self-healing may still prove useful; classifying causes beats raw counting. Never inflate actionable rates by cutting pages so deeply that missed detections rise.

### Balancing false positives and missed detections

False positives waste time and erode trust; missed detections let outages drag on unseen. Sensitive thresholds raise false positives; loose thresholds or long windows raise missed detections and detection latency.

Before editing any rule, ask:

- What outage scenarios could stop being detected after this change?
- Do independent signals still guard the same risk?
- Can the updated rule run in shadow mode to compare outputs?
- Which synthetic/fault-injection tests prove detection remains intact?
- Does observation cover cyclical workload peaks?
- Who accepts residual risk if downgrading or retiring?

## Review cadence and triggers

No single cadence fits all alerts. Set frequency by severity, criticality, change velocity, and historical quality.

Illustrative cadence:

- Critical-service pages: post-incident, post-major-change, and scheduled governance intervals.
- SLO-linked alerts: whenever SLOs, SLIs, traffic mix, or error budget policies change.
- Capacity/forecast alerts: alongside capacity planning cycles and growth shifts.
- Dependency alerts: when swapping dependencies or changing quotas, endpoints, or owners.
- Watches/tickets: during scheduled backlog or service reviews.
- Security alerts: per Security owner policies and cadences.

Beyond fixed schedules, trigger reviews upon:

- Deployments changing metrics, endpoints, schemas, queues, or topologies.
- Changes to team owners, schedules, paging providers, or escalation policies.
- Changes to SLOs/SLAs, business criticality, or user journeys.
- Incidents featuring missed, delayed, or flood alerts.
- Changes to autoscaling, self-healing, failover, or automation.
- Moves or renames of runbooks, dashboards, or service catalogs.
- Repeated silences or repeated unacknowledged shifts.
- Monitoring platform, metric schema, or alert manager upgrades.

Every alert needs an explicit `next_review_date` or trigger. If delayed, owners log reasons and temporary risk rather than letting rules drift out of governance.

## Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Alert owner | Maintains intent, rule, threshold, route, runbook, and review schedule |
| Service owner | Accountable for SLI/SLO coverage and service operational risk |
| On-call / SRE | Feeds back shift experience, classifies actionable vs. unactionable pages, validates runbooks |
| Observability/platform team | Runs metric pipelines, alert engines, routing platforms, and config standards |
| Security owner | Approves changes affecting security detection and escalation |
| Incident commander | Feeds back detection, correlation, and incident needs |
| Change/release owner | Assesses release impact on alerts and telemetry |
| ORR reviewer | Verifies evidence, owners, tests, and residual risks ahead of handoff |

Multiple contributors can participate, yet one primary owner holds final accountability. Platform teams run alerting infrastructure, while service owners stay accountable for their service's detection criteria and operational actions.

## Example: reviewing an obsolete alert

Suppose `orders-api` has a page rule `LegacyWorkerQueueHigh` checking when an old worker queue crosses a fixed threshold. Six months ago, workers migrated to a managed queue with autoscaling consumers. The old rule keeps firing whenever the legacy exporter fails scrapes, paging a renamed team whose responders routinely acknowledge and close because dashboards show no useful data.

Rather than deleting blindly, the review team:

1. Verifies the legacy worker is decommissioned with zero active producers/consumers on the old queue.
2. Checks firing history and confirms pages stemmed from missing legacy exporter targets rather than real backlogs.
3. Confirms current queue risk is covered by `oldest_message_age`, consumer lag, and order-processing journey SLOs.
4. Verifies the replacement alerts hold owners, runbooks, routing, and firing/resolution tests.
5. Runs replacement rules in test/shadow mode across representative windows against real queue behavior.
6. Obtains retirement approval from service and platform owners.
7. Disables the legacy rule, updates inventory, cleans old routes, and watches replacement alerts.
8. Confirms zero detection gaps across related job cycles.

The legacy page retires cleanly while modern alerts focus on message age and business impact. Deleting the old rule without verifying replacement coverage could have missed real backlogs.

## Example: converting a noisy page into a ticket

`DiskUsageAbove70Percent` pages daily on a log volume. Logs enforce lifecycle policies, grow predictably, and sit days away from filling. After-hours responders take no action; platform teams handle capacity during weekly maintenance.

Review shows 70% signals no urgent threat. The team converts the 70% marker into a planning ticket while adding a page rule based on projected time-to-full falling below storage-expansion lead time. Updated runbooks cover checking growth rates, retention policies, remaining headroom, and paging conditions. Capacity stays tracked without waking staff needlessly.

## Sample alert review record

The YAML below illustrates a review record. It is not a mandatory tool schema; adapt fields to your alert catalog or change system.

```yaml
alert_review:
  alert_id: "orders-api-legacy-queue-high"
  service: "orders-api"
  owner: "commerce-platform"
  reviewed_at: "YYYY-MM-DD"
  reviewer: "oncall-and-observability"
  current_state:
    severity: "page"
    route: "legacy-team-oncall"
    runbook: "legacy-queue-runbook"
    last_firing_at: "YYYY-MM-DDTHH:MM:SSZ"
    firing_count_window: "review-window"
  assessment:
    risk_still_exists: false
    signal_valid: false
    action_clear: false
    owner_valid: false
    runbook_valid: false
    duplicate_or_related_alerts:
      - "orders-api-oldest-message-age"
  decision:
    action: "retire"
    reason: "Legacy worker and queue are no longer used"
    replacement_alert: "orders-api-oldest-message-age"
    approver: "service-owner"
    effective_date: "YYYY-MM-DD"
  verification:
    replacement_test: "passed"
    routing_test: "passed"
    coverage_gap_check: "passed"
  follow_up:
    owner: "observability-owner"
    next_review_date: "YYYY-MM-DD"
```

Names, states, and dates above are placeholders. In real records, set `risk_still_exists: false` only with evidence confirming the component or risk was removed. When replacing rules, log links and test outcomes for the replacement.

## Integrating alert reviews into Operational Readiness Review

ORR must confirm alerts are not merely created once, but actively maintained in operations. Reviewers verify:

1. Complete inventory covering page, ticket, watch, no-data, and security alerts.
2. Every page carries a clear symptom, impact, urgency, and concrete action.
3. Alerts hold active owners, routes, backup escalations, and live runbooks.
4. Zero rules point to retired services, metrics, teams, or dashboards.
5. Duplicate alerts are grouped, deduplicated, or inhibited appropriately.
6. Silences enforce owners, reasons, scopes, and expirations.
7. Histories of unactionable pages, false positives, and missed incidents are reviewed.
8. Safe downgrade, replacement, and retirement procedures exist.
9. Alert changes undergo version control, review, and testing like any production change.
10. Metrics monitor alert fatigue, routing failures, detection latency, and stale rules.
11. Review triggers follow deploys, incidents, and SLO, dependency, or ownership shifts.
12. Review findings carry owners, deadlines, and closure evidence.

Evidence includes alert inventories, review records, firing histories, incident links, actionability assessments, runbook/routing tests, change diffs, approvals, and alert-quality dashboards—tied to service, environment, timestamp, and rule version.

Pages lacking actions, owners, or delivery paths represent readiness gaps. Retiring old alerts requires proving the risk ended or moved to verified coverage. Never pass readiness solely because total alert counts fell.

## Review and decision checklist

- [ ] Inventory spans page, ticket, watch, no-data, security, and alerts configured outside repos.
- [ ] Every alert defines purpose, service, owner, severity, route, and runbook.
- [ ] Firing, ack, action, incident, silence, and escalation histories have been examined.
- [ ] Review windows span relevant workload and job cycles.
- [ ] Protected risks still exist or hold verified replacement coverage.
- [ ] Pages state clear symptoms, impacts, urgency, and safe actions.
- [ ] Signals, metrics, labels, thresholds, windows, and no-data behavior remain valid.
- [ ] Duplicate or related alerts group/deduplicate/inhibit cleanly.
- [ ] Watches/tickets carry owners, deadlines, review schedules, and escalation conditions.
- [ ] Silences enforce reasons, scopes, owners, and expirations without substituting for retirement.
- [ ] Keep/tune/rewrite/re-route/merge/downgrade/retire decisions record rationale and approvers.
- [ ] Replacement rules were tested before disabling old rules.
- [ ] Firing, resolution, routing, escalation, and runbooks are tested.
- [ ] Changes sit under version control with rollback procedures ready.
- [ ] Alert catalogs, runbooks, service catalogs, and ORR evidence are updated.
- [ ] Findings carry owners, deadlines, risk ratings, and closure criteria.

Note rationale for any non-applicable item. Passing items require concrete evidence. When data is insufficient to judge rare alerts, keep rules or schedule tests rather than retiring based on low frequency. Coverage-reducing changes require authorized risk acceptance.

## Common mistakes

- **Deleting rarely firing alerts:** sacrifices detection of rare yet severe failures. Assess risk, workload cycles, and test before retiring.
- **Keeping alerts out of habit:** drifted architecture and owners turn old rules into noise. Review on change events and refresh inventories.
- **Counting pages without checking actions:** lower page counts do not prove better quality. Track actionability and missed detections together.
- **Lowering severity just to cut fatigue:** delays response to real outages. Ground route changes in impact and response SLAs.
- **Disabling old rules before testing replacements:** creates blind spots. Run in parallel/shadow or test replacements before retiring.
- **Inspecting repositories only:** misses rules configured directly in platform UIs. Reconcile inventories across all active paging sources.
- **Skipping route and runbook checks:** valid rules still fail if responders cannot act. Test end-to-end with on-call staff.
- **Unexpiring silences:** masks outages without fixing causes. Enforce owners, TTLs, and silence audits.
- **Over-broad grouping:** hides unrelated outages with different impacts. Design group keys by failure domain while preserving independent signals.
- **Optimizing solely against false positives:** pushes thresholds too high and increases missed detections. Balance precision, detection latency, and coverage.
- **Forgetting owner updates after org shifts:** pages route to teams no longer responsible. Sync service catalogs and schedules.
- **Deleting shared metrics while retiring alerts:** breaks other dashboards or rules. Audit consumers before dropping instrumentation.
- **Closing reviews without follow-ups:** logged flaws remain unfixed. Assign owners, deadlines, and verification criteria.

Alert quality review is ongoing risk governance. Every page needs a valid reason to wake on-call, a feasible action, and recovery verification; every watch signal needs an owner and review cadence. When rules grow obsolete, replace or retire them through evidence-backed workflows that protect coverage—keeping alerting sharp without overwhelming responders with unactionable noise.
