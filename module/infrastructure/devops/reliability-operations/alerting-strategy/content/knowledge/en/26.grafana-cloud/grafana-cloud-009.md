# Avoiding Duplicate Rules and Split Ownership Across Platforms

An organization may simultaneously run Prometheus and Alertmanager, Grafana Cloud, a cloud provider's monitoring service, an APM platform, and an incident management system. Each platform can ingest the same metric, evaluate the same condition, and dispatch notifications to the same on-call team. Without clear ownership boundaries, a single incident can trigger two or three identical pages; conversely, each team might assume another platform owns the alert and nobody responds.

In DEVOPS_ALERTING_STRATEGY, multiple platforms must align around one goal: actionable alerts grounded in service health, SLOs, and user impact. This lesson covers how to avoid duplicate rule definitions, establish a single source of truth per rule, standardize metadata, divide ownership between service and platform teams, design cross-system deduplication, and migrate safely across platforms. The objective is one operational condition with one accountable owner and one controlled paging stream, even when telemetry is viewed in multiple places.

## Expected Outcomes

After this lesson, you will be able to:

- Identify duplicate rules across Prometheus/Alertmanager, Grafana Cloud, and other monitoring platforms.
- Distinguish collecting or visualizing the same metric from evaluating the same alert condition.
- Select one authoritative definition source for every alert condition.
- Define rule owner, service owner, platform owner, and page recipient.
- Standardize labels, severities, routing, and correlation keys to support grouping/deduplication.
- Understand why deduplication inside one platform does not automatically suppress duplicate notifications from another platform.
- Choose the right platform per rule type and prevent two systems from paging simultaneously.
- Plan migrations, shadow mode, cutover, and controlled rollbacks.
- Verify coverage, notification delivery, and ownership after platform transitions.

## 1. Why Multiple Platforms Easily Create Duplicate Alerts

### One Signal Evaluated in Multiple Places

For example, checkout's HTTP 5xx ratio metric is scraped by Prometheus. Grafana Cloud also receives that metric via remote write or an integration. The service team creates a `CheckoutHighErrorRatio` rule in Prometheus; the observability team creates a Grafana-managed alert rule with the same threshold. Both page the Commerce on-call rotation.

When the error ratio breaches the threshold, two independent rules fire simultaneously. Each platform maintains its own fingerprint, state history, and notification policy. Alertmanager deduplicating its own notifications does not inform Grafana Cloud that the other notification was already sent.

### Common Forms of Duplication

| Form of Duplication | Example | Consequence |
|---|---|---|
| Duplicate rule | Same SLI and threshold declared in both Prometheus and Grafana Cloud | Two independent alerts fire together |
| Duplicate notification path | One alert routed to two integrations that page the same person | Responder gets multiple pages |
| Duplicate ownership | Two teams both assume they must handle an alert | Handoff confusion or duplicated work |
| Duplicate escalation | Two platforms run separate timers calling primary then secondary | Responders called repeatedly; inconsistent escalation |
| Divergent dashboard and alert logic | Dashboard shows one threshold while alert rule uses another | Responders do not know which number is authoritative |
| Migration overlap | Old rule left active after new rule starts paging | Two alert streams persist indefinitely |
| Root-cause and symptom overlap | Cloud provider flags database unavailable; service platform flags API timeouts | Multiple pages for one underlying cause |

### Having Multiple Observability Platforms Is Not Inherently Wrong

The same metric can be sent to multiple destinations for storage, querying, visualization, or long-term analysis. Dashboards in both Grafana Cloud and Prometheus can display the same SLI without issue. Risk arises when multiple systems evaluate the same condition and both hold authority to page without coordination rules.

Distinguish:

- **Multiple collection points:** may be justified for resilience, retention, or analytics.
- **Multiple visualization surfaces:** can let teams use tools suited to their workflows.
- **Multiple definitions of the same alert condition:** requires a clear owner and source of truth.
- **Multiple paging sources for one incident:** requires deduplication or a single paging authority.

## 2. Mapping Current Platforms and Alert Flows

Before changing anything, catalog the systems currently involved:

- Where metrics, logs, traces, and events are collected.
- Where recording rules or metric transformations live.
- Where alert rules are defined.
- Where alerts are grouped, routed, inhibited, or silenced.
- Where push, voice, chat, email, or ticket notifications are sent.
- Where on-call schedules, acknowledgments, and escalations are managed.
- Where incidents, postmortems, and audit history are stored.

For each critical alert, trace the path from data source to recipient:

~~~text
Metric source
  -> Rule evaluator
  -> Alert aggregation / routing
  -> Notification integration
  -> On-call schedule / incident platform
  -> Responder acknowledgement
~~~

One service may have multiple paths. For example, Prometheus sends to Alertmanager and then PagerDuty; Grafana Cloud also sends directly to the same PagerDuty; the cloud provider sends via webhook to incident management. Map every path so you know which rule generates which page.

### Building an Inventory of Every Alert Condition

The inventory should capture:

| Field | Question |
|---|---|
| Canonical alert ID | What is the organization's standard identifier for this condition? |
| Alert name | What is the rule named on each platform? |
| Service / SLI | Which service objective or user journey is protected? |
| Source metrics | Which exporter, cloud integration, or event supplies the data? |
| Evaluator | Which platform actually evaluates the condition? |
| Source of truth | Which file/repository or configuration system is authoritative? |
| Paging authority | Which system is authorized to send pages? |
| Owner | Who updates the rule and who owns the service? |
| Receiver | Which team, schedule, or incident queue receives alerts? |
| Duplicate candidates | Does a similar rule exist on another platform? |
| Runbook / dashboard | Where do responders view evidence and instructions? |
| Lifecycle | `Active`, `shadow`, `migration`, `deprecated`, or `disabled`? |

Do not start by deleting rules. First understand which rules are active, where notifications go, and who is accountable.

## 3. Choosing a Source of Truth for Each Alert Condition

### One Condition Needs One Authoritative Definition

The source of truth is what the organization treats as the canonical definition of an alert condition—including its expression, threshold, confirmation duration, severity, and metadata. Other platforms may ingest data or display state, but must not independently create paging duplicates unless explicitly authorized.

Common choices:

| Definition Location | Best Suited When | Caveats |
|---|---|---|
| Git-managed Prometheus rules | Rules require code review, version control, `promtool`, and pipeline rollout | Needs a distribution pipeline to Prometheus/Alertmanager or Grafana Cloud |
| Grafana-managed alert rules | Team uses Grafana Cloud as primary evaluator and manages rules inside Grafana | Needs permission governance, provisioning, export/backup, and change review |
| Cloud-native monitoring | Alerts are tightly coupled to managed services or provider-specific metrics | Needs standardized owners, labels, and incident integration |
| Central alerting/incident platform | Platform centrally manages routing, acknowledgments, and escalations | Not necessarily the best place to compute every SLI |

No single platform fits every rule. What matters is that each condition has one canonical definition location and an owner accountable for changes.

### Separating Computation from Coordination

You can use Prometheus or Grafana Cloud to evaluate SLIs, while using a central platform to ingest, group, deduplicate, and dispatch incidents. In that model:

- The rule evaluator computes the condition.
- The alert router handles routing and suppression.
- The incident/on-call system handles acknowledgments, escalations, and ownership.
- The dashboard platform handles visualization and investigation.

One system may perform several roles, but document explicitly which roles it owns. Never assume the dashboard platform is automatically the sole alert evaluator.

### Storing Definitions in Version Control Where Appropriate

For critical rules, store configurations in Git or a versioned provisioning system. Reviews should cover:

- Protected SLI or condition.
- Threshold and evaluation window.
- Labels and annotations.
- Owner and receiver.
- Runbook and dashboard.
- Test cases and rationale for change.
- Target deployment platform and migration status.

For Grafana-managed rules, establish export/provisioning workflows or API automation to maintain history and recoverability. Implementation depends on your Grafana Cloud version and governance model.

## 4. Dividing Responsibilities Between Service and Platform Teams

### Separating Rule Ownership from Platform Operations

Service teams understand user behavior, SLIs, SLOs, dependencies, and remediation steps. Observability/platform teams understand collectors, rule evaluators, Alertmanager, integrations, access control, and notification pipelines.

Both groups must collaborate without leaving boundaries ambiguous:

| Responsibility | Service Owner | Observability/Platform Owner | On-Call Responder |
|---|---|---|---|
| Defining SLIs/SLOs | Accountable | Consulted | Consulted |
| Choosing alert conditions and thresholds | Accountable | Consulted/reviewer | Consulted |
| Operating evaluators, collectors, and Alertmanager | Consulted | Accountable | Informed |
| Standardizing the label contract | Shared | Shared | Informed |
| Technical routing and integrations | Consulted | Accountable | Consulted |
| Runbooks and remediation steps | Accountable | Consulted | Uses and improves |
| Acknowledging and resolving incidents | Supports | Supports platform | Accountable during shift |
| Retiring duplicate rules post-migration | Rule owner approves | Executes/validates | Informed |

This matrix is a starting template; organizations must confirm one accountable person or role per task. Never leave two teams "jointly responsible" with no final decision maker.

### Every Alert Must Have a Contactable Owner

Metadata should identify:

- Affected service or capability.
- Owning team from the organization directory.
- Severity and response type.
- Runbook.
- Paging receiver or escalation policy.

The rule owner is accountable for rule logic and alert quality. The service owner is accountable for service objectives and remediation. The platform team is accountable for alerting infrastructure. The on-call responder is accountable for handling incidents during their shift. In a small team one group may wear several hats, yet the workflow should still distinguish those roles.

### Never Use a Platform Name as the Owner

Names like `grafana`, `prometheus`, or `cloud-monitoring` describe tools, not who owns the service. The `team` label should name a real operational team; platform/source metadata belongs in annotations or the inventory.

## 5. Standardizing Metadata for Multi-Platform Coordination

### Using a Shared Label Set

A baseline contract can include:

| Label | Purpose | Example |
|---|---|---|
| `alertname` | Symptom or condition class | `CheckoutHighErrorRatio` |
| `service` | Affected service | `checkout` |
| `environment` | Environment | `production` |
| `team` | Responsible team | `commerce` |
| `severity` | Response level | `page`, `warning`, `info` |
| `region` | Regional scope | `ap-southeast-1` |
| `operation` | User journey or operation | `place-order` |

Only add labels with stable values and clear purposes. Never put request IDs, trace IDs, user IDs, timestamps, or metric values into labels. Volatile values break fingerprints and destabilize grouping.

### Using Annotations for Origin and Context

Fields such as `source_platform`, `source_rule_uid`, dashboard URL, runbook URL, threshold description, and observed values generally belong in annotations or inventory. Including `source_platform` in the deduplication key gives copies from two platforms distinct identities, preventing consolidation. Include source in the key only when you intentionally want to keep events with distinct meanings separate.

Metadata example:

~~~yaml
labels:
  alertname: CheckoutHighErrorRatio
  service: checkout
  environment: production
  team: commerce
  severity: page
  region: ap-southeast-1

annotations:
  summary: "Checkout error ratio exceeds the SLO guardrail"
  description: "5xx ratio is above 5% for the 5-minute window."
  source_platform: "prometheus"
  source_rule_uid: "checkout-error-ratio-v3"
  runbook_url: "https://runbooks.example.invalid/checkout/errors"
  dashboard_url: "https://grafana.example.invalid/d/checkout-sli"
~~~

URLs using `example.invalid` are placeholders. Replace them with real, access-controlled URLs before deployment.

### Standardizing Severity and Routing

If one platform uses `critical`, another uses `P1`, and the incident system uses `SEV1`, maintain a centrally governed mapping table. Do not map solely on similar-sounding names; align response times, acknowledgment targets, and escalations.

Example:

| Canonical Response Class | Prometheus/Grafana Label | Incident Priority | Behavior |
|---|---|---|---|
| `PAGE` | `page` | `P1`/`P2` by impact | On-call app/voice; acknowledgment mandatory |
| `WARNING` | `warning` | `P3` | Chat or ticket with an owner |
| `INFO` | `info` | `P4` or no incident | Digest/dashboard |

This table is a template. Final priority must follow your organization's incident policy and actual impact.

## 6. Cross-Platform Deduplication: What Works and What Doesn't

### In-System Dedup Is Not Org-Wide Dedup

Alertmanager groups and deduplicates alerts by labels inside the stream it manages. Grafana Cloud has its own grouping and notification policies. Yet if two systems dispatch two independent events to the same receiver, neither automatically knows the other event represents the same incident.

Never assume two alerts sharing an `alertname` will automatically merge into one notification. Differences in labels, external labels, clusters, replicas, rule UIDs, or integration payloads create two distinct events. Conversely, an overly broad dedup key can mistakenly merge two genuinely separate incidents.

### Designating One Paging Authority

A simple, safe approach is designating a single system authorized to send pages per condition or service group. Other platforms can:

- Send warnings/tickets instead of pages.
- Send alerts into a central receiver for correlation.
- Store metrics and render dashboards only.
- Run shadow rules without dispatching notifications to on-call responders.

If multiple evaluators must emit events, route them through an incident platform or correlation layer with a shared dedup key and tested behavior.

### Designing a Correlation Key

A dedup/correlation key should represent the same operational condition across platforms. It can be composed of:

- Canonical alert ID or condition ID.
- `service`.
- `environment`.
- `operation` or `component` if separate incidents are required.
- `region` if regional incidents are handled independently.
- Stable incident generation or fingerprint.

Example:

~~~text
condition=checkout-high-error-ratio|service=checkout|env=production|region=ap-southeast-1
~~~

Do not include `source_platform`, notification timestamps, or current metric values in the key if the goal is merging duplicates of the same condition. Store origin separately so investigators know where each event came from.

### Checking Receiver Deduplication Capabilities

Some incident platforms support dedup keys or aliases; some integrations always open a new event. Verify:

- Which field acts as the dedup key.
- Whether event updates modify the existing incident or open a new one.
- Whether a `resolved` event from one source can close an incident while another source is still firing.
- How final state is calculated if one source sends `resolved` while another stays `firing`.
- Whether the dedup key has length limits, character restrictions, or retention bounds.
- Which alert labels/annotations are retained when multiple sources merge.

If the receiver lacks reliable correlation semantics, assign a single paging authority for that condition. Never assume an integration handles undocumented semantics.

## 7. Assigning Platforms by Responsibility

Multiple platforms can participate, provided boundaries stay clear:

| Need | Suggested Assignment |
|---|---|
| Application SLIs and complex PromQL | Prometheus or Grafana Cloud evaluator per source of truth |
| Managed-service-specific metrics | Cloud-native monitoring when metrics exist only in the provider |
| Cross-service dashboards | Grafana or centralized visualization platform |
| Central grouping and routing | One designated Alertmanager or notification/correlation layer |
| On-call schedules, acknowledgments, and escalation | One authoritative incident/on-call platform |
| Rule auditing and governance | Versioned Git/provisioning repository or catalog |

Not every alert must run through the same evaluator. However, for every service and condition, it must be clear who holds paging authority and where rule changes are canonically made.

### Splitting by Signal Type

One workable division:

- Application SLOs: rules managed in Git and evaluated in Prometheus or Grafana Cloud as decided by the service owner.
- Managed database health: rules using provider-specific metrics in cloud monitoring, routed to the same database owner.
- Infrastructure telemetry: platform team owns rules and pages platform on-call.
- Incident correlation: events from sources flow into one incident system with a standard dedup key.
- Dashboards: aggregate views across sources without creating duplicate paging rules.

Boundaries should follow ownership and data semantics, not simply which tool licenses exist.

## 8. Process for Detecting Duplicate Rules

### Compare Conditions, Not Just Names

Two rules with different names can still be duplicates if they measure the same SLI, scope, threshold, and action. Two rules with identical names may not be duplicates if one is regional and the other is service-wide.

Compare:

1. Metric/SLI and good/bad event definitions.
2. PromQL or query expression.
3. Scope: service, environment, region, operation, tenant.
4. Threshold, window, `for` duration, and recovery behavior.
5. Severity and response target.
6. Owner and runbook.
7. Receiver and escalation path.
8. Deployment date and change history.

### Finding Duplicates via Inventory

A periodic audit can:

- Export rule lists from Prometheus.
- Export or fetch Grafana-managed alert rules via provisioning/API with appropriate permissions.
- Pull alert policies and receivers from cloud/APM platforms.
- Normalize metadata into canonical fields.
- Compare by SLI, scope, threshold, window, and owner.
- Flag duplicate candidates for owner confirmation.

Never auto-delete rules solely because names or expressions look similar. A rule might serve as an independent fallback, cover a different scope, or satisfy a specific compliance requirement.

### Recording Lifecycle States

Every rule in the catalog should have one lifecycle state:

- `ACTIVE`: permitted to send notifications per policy.
- `SHADOW`: evaluates and logs results without paging.
- `MIGRATING`: currently moving evaluator or receiver.
- `DEPRECATED`: retired with a scheduled removal date.
- `DISABLED`: turned off with a documented reason and owner sign-off.

Avoid vague statuses like "maybe duplicate" without an owner and resolution deadline.

## 9. Migrating Rules Between Platforms

Never enable paging on a new rule before deciding how the old rule will be handled. A safe migration follows this sequence:

1. Pick one condition and record its current source of truth, owner, scope, threshold, labels, and receiver.
2. Port the logic to the new platform while preserving SLI semantics and evaluation windows.
3. Run in shadow mode or route to a test receiver; compare firing/resolved timelines.
4. Investigate discrepancies from scrape intervals, evaluation intervals, missing data, query engines, or label mappings.
5. Verify routing, notification payload, runbook links, and acknowledgments.
6. Schedule cutover and notify the service owner/on-call rotation.
7. Transfer paging authority to the new platform.
8. Disable notifications on the old rule or move it to `shadow`/`disabled`.
9. Monitor for a defined observation window to catch duplicate pages or missed alerts.
10. Close the migration record and update the inventory.

### Never Let Both Rules Page During Shadow Mode

Shadow mode must be configured so it truly cannot hit production receivers. Merely renaming a rule or adding a `shadow` annotation will not stop pages if routing still targets production. Route to a test receiver, disable contact points, or test in staging depending on platform capabilities.

### Preserving Semantics When Changing Evaluators

Prometheus and Grafana Cloud can differ on:

- Evaluation intervals and missing/no-data handling.
- Query engines, metric labels, and external labels.
- Pending periods or `for` durations.
- Keep-firing/resolved behavior.
- Reduce expressions or multi-dimensional alert instances.
- Timezones, notification grouping, and repeat intervals.

Do not assume similar-looking expressions behave identically. Run both in parallel in shadow mode against real data and compare firing/resolved timestamps, instance counts, and scope.

### Preparing Rollback

Before cutover, document:

- Criteria that trigger rollback.
- Who holds authority to switch paging back.
- How to re-enable the old rule.
- How to disable paging on the new rule to avoid overlap.
- How to verify receivers and on-call schedules remain active.
- How to preserve incidents/events during the switchback.

Rollback must be a controlled transfer of authority, never leaving both paging paths active indefinitely.

## 10. Example: Prometheus and Grafana Cloud Both Monitoring Checkout

Suppose Prometheus currently evaluates `CheckoutHighErrorRatio` and Alertmanager pages Commerce on-call. Grafana Cloud also ingests the same metric, and the observability team creates a similar alert rule pointing to the same rotation.

### Initial State

~~~text
Prometheus rule
  -> Alertmanager
  -> Commerce on-call

Grafana Cloud rule
  -> Grafana notification policy
  -> Commerce on-call
~~~

Both systems page. Responders receive two nearly identical notifications with two different alert IDs and histories.

### Architectural Decision

The team selects the Git-managed Prometheus rule as the source of truth for this SLI. Grafana Cloud continues displaying dashboards and ingesting metrics, while the Grafana rule moves to shadow mode. Alertmanager remains the paging path for this condition. Grafana Cloud does not send independent pages.

### Standard Metadata

~~~yaml
canonical_condition:
  id: checkout-high-error-ratio
  service: checkout
  environment: production
  owner_team: commerce
  source_of_truth: git-prometheus-rules
  evaluator: prometheus
  paging_authority: alertmanager
  shadow_evaluators:
    - grafana-cloud
  receiver: commerce-oncall
  lifecycle: ACTIVE
  runbook: "https://runbooks.example.invalid/checkout/errors"
~~~

The inventory above is illustrative governance documentation, not a Grafana Cloud schema. Replace placeholder URLs and receiver names with your organization's real values.

### Post-Cutover Verification

- Only one page is generated when the condition breaches threshold.
- Grafana dashboards continue showing the SLI and metric history.
- The shadow rule allows comparison without sending pages.
- Runbook, team owner, and region labels remain consistent.
- When Prometheus/Alertmanager fails, a designed and tested fallback handles it—not a permanently running duplicate paging rule.

## 11. Handling Cases Where Two Platforms Detect Different Aspects

Sometimes two systems detect different parts of the same incident. For example, the cloud provider reports a database failover while the application SLO reports rising checkout error ratios. These are not necessarily duplicate rules: both signals contribute complementary evidence to the same incident.

Choose one approach:

- One alert serves as the primary page; the other enriches the incident with events or context.
- Both route to a correlation layer using an appropriate incident/service key.
- The root-cause alert routes to the database owner and the symptom alert routes to the service owner, while an incident commander coordinates one shared incident.

Never merge two alerts merely because they fired close in time. If they require two teams to take independent actions or have distinct blast radii, two linked incidents may be appropriate.

### Distinguishing Duplicate from Related Alerts

| Criterion | Duplicate | Related |
|---|---|---|
| Condition | Same SLI/condition and scope | Different signals potentially sharing a root cause |
| Action | Typically same person/team and same runbook | May require different teams or actions |
| Correlation | Can share a dedup key | Uses incident links or correlation IDs; not necessarily deduplicated |
| Notification | One primary page; other source enriches or shadows | May page different owners per policy |

## 12. Change Governance and Access Control

With multiple platforms, the risk of rules being created directly in UIs without review rises. Enforce:

- Clear rules on who may create or edit paging-capable rules.
- Role/permission separation across editors, approvers, and administrators.
- Mandatory owner and ticket/change reference for production edits.
- Change history and audit logs.
- Periodic reviews of unowned rules, dead receivers, or broken runbooks.
- Revoking access and updating routing when teams or staff change.
- An emergency-change process with mandatory post-change review.

Do not let everyone freely create rules that page production on-call schedules without naming conventions, owners, and peer review.

### Preventing Dashboard Thresholds and Production Rules from Diverging

Dashboards may show reference threshold lines, but should not become an unmanaged second definition. When dashboards display SLOs or thresholds, link them to the source of truth or sync via provisioning. Clearly label whether a line on a dashboard represents a target, a warning threshold, or a paging threshold.

## 13. Measuring Effectiveness of the Multi-Platform Model

Track:

- Count of canonical conditions and candidate duplicates.
- Percentage of alerts with an owner, runbook, and source of truth.
- Duplicate notifications per incident.
- Misrouted or unowned incidents.
- Time from firing to acknowledgment.
- Rules modified outside Git/provisioning workflows.
- Shadow alerts diverging from active alerts and reasons for divergence.
- Completed migrations vs. legacy rules still sending notifications.
- Percentage of pages leading to real action.
- Incidents missed during cutovers or due to overly broad deduplication.

Review these metrics with service owners and on-call teams. The goal is not forcing every signal onto one platform, but keeping definition ownership, paging authority, and response accountability unambiguous.

## 14. Pre-Addition Checklist for New Platforms or Rules

- [ ] Searched existing rules by SLI, service, scope, and action—not only by name.
- [ ] Designated a source of truth and owner for the condition.
- [ ] Identified the evaluator and paging authority.
- [ ] Labels and severity conform to the shared contract.
- [ ] Valid runbook, dashboard, and receiver exist.
- [ ] Decided whether the new rule is active, shadow, or dashboard-only.
- [ ] Dedup/correlation strategy defined if multiple sources emit events.
- [ ] Verified `resolved` and alert-update semantics at the receiver.
- [ ] No two independent escalation policies page the same person for the same condition.
- [ ] Migration/cutover/rollback plan prepared if replacing an existing rule.
- [ ] Audit trail, version history, and change permissions are clear.
- [ ] Someone is assigned to review the rule post-deployment.

## 15. Practice Exercise

An API service is monitored by three platforms:

- Prometheus/Alertmanager evaluates error ratio above 5% for 5 minutes and pages the API team.
- Grafana Cloud evaluates the same metric above 5% for 5 minutes and pages the same on-call schedule.
- The cloud provider sends a database connection saturation alert to Platform on-call.

During an incident, two API pages arrive simultaneously; the database alert arrives two minutes later.

Redesign this setup:

1. Determine whether the two API alerts are duplicates or differ meaningfully in scope/semantics.
2. Pick the source of truth and paging authority for the error ratio.
3. Decide whether Grafana Cloud should be an active evaluator, shadow evaluator, or dashboard-only.
4. Classify the database alert as a duplicate or related signal; who owns the database action?
5. Standardize labels and annotation fields for routing and correlation.
6. Design a dedup key for copies of the same condition; explain why `source_platform` is excluded from the key.
7. Build a migration plan with shadow mode, cutover, and rollback.
8. Define behavior if one source sends `resolved` while another remains `firing`.
9. Write a checklist proving that post-migration only one paging path exists for the API condition.

Ask one peer to play the service owner and another to play the observability owner. Can they both identify who can edit rules, who owns the SLI, who operates routing, and who receives pages? If their answers diverge, clarify the inventory and RACI before cutover.

An organization can use multiple platforms without duplicating responsibilities when every alert condition has a clear source of truth, owner, and paging authority. Standardized metadata lets systems coordinate; correlation/dedup works only when receivers support verified semantics. Migrations require controlled shadow runs, cutovers, and rollbacks so responders receive exactly one paging stream per condition while keeping essential related signals intact.
