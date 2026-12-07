# Linking Catalog with APM, SLOs, monitors, and incidents

A Catalog record with an owner and runbook is only a starting point. During an incident, the on-call engineer needs to move from the service to current performance, reliability targets, related alerts, and response coordination. These paths are only trustworthy when they refer to the same service, environment, and time window.

Datadog groups performance data and operational context around a service. The service page includes sections for monitors, SLOs, and incidents; Catalog also helps open investigative resources and find owners of dependencies. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/), [Improve Incident Response](https://docs.datadoghq.com/internal_developer_portal/use_cases/incident_response/)

This lesson uses the illustrative service `checkout-api` in `env:prod`. The goal is building a link chain verifiable from both ends. Metric names, URLs, and configuration values are learning examples, not resources existing in a specific Datadog account.

## 1. Understanding which question each object answers

| Object | Role in the investigation chain | What cannot be inferred from its mere presence |
|---|---|---|
| Catalog entity | Identity, ownership, documentation, and architectural relationships | That the service sends enough telemetry or is serving well |
| APM service | Performance and observed requests/resources | That the entire user experience is fully measured |
| SLO | Attainment of an SLI against a target and window | That every dependency is healthy right now |
| Monitor | Evaluates a condition and manages alert state | That an incident exists or an on-call responder has engaged |
| Incident | Tracks impact, coordination, timeline, and mitigation | That root cause is confirmed merely because a service is attached |

Linking does not merge objects into one. An SLO may be metric-based, monitor-based, or time-slice-based depending on type. A monitor may measure a resource indicator while an SLO protects a user outcome. An incident tracks the response process; it does not replace the SLI calculation.

```mermaid
flowchart LR
    C[Catalog: identity and owner] --> A[APM: performance and requests]
    C --> S[SLO: attainment and error budget]
    C --> M[Monitors: alerting conditions]
    C --> I[Incidents: impact and coordination]
    M -->|detection evidence| I
    S -->|reliability context| I
    A -->|traces and dependencies for investigation| I
```

The diagram shows navigation paths and evidence sources. It does not say every monitor automatically creates an incident, or that an incident automatically clears monitor states.

## 2. Lock down shared identity before adding links

Create a small convention table for the service:

| Location | Illustrative value |
|---|---|
| Catalog entity name | `checkout-api` |
| Display name | `Checkout API` |
| Service tag in telemetry | `service:checkout-api` |
| Protected environment | `env:prod` |
| Deployment version for investigation | `version:2026.11.29.1` |
| Responsible team | `checkout-team` |

`displayName` helps readers recognize the service, yet does not replace technical identity. Naming Catalog `checkout-service` while APM emits `service:checkout-api` can prevent the two datasets from connecting as intended.

Datadog requires the name in the entity definition to match telemetry's primary identifier to correlate automatically; for most services, that is the `service` tag value. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/)

### Use service, env, and version in their proper roles

Unified Service Tagging links telemetry using three reserved tags: `service`, `env`, and `version`. They support navigating across traces, metrics, and logs, and analyzing by environment or deployment. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

In an application using a compatible Datadog SDK, runtime configuration might include:

```text
DD_SERVICE=checkout-api
DD_ENV=prod
DD_VERSION=2026.11.29.1
```

These are illustrative values to place into the appropriate deployment mechanism, not a command to run verbatim. How variables, labels, and tags are passed depends on environment and SDK. After configuring, check what values actually arrive in data; having a variable in a manifest does not prove every log, metric, and trace source uses it.

Keep the service name stable across releases if the service's responsibility does not change. Use `version` to analyze release changes. Putting each version into the service name splits owners, SLOs, monitors, and incidents into multiple identities to maintain.

Also standardize `prod` versus `production`; they are two different values in filters. When moving from a panel to APM, verify whether the environment and time range carry over or need re-selection rather than only glancing at the service name in the header.

## 3. From Catalog to APM: connecting the right service and context

The Catalog definition for the example may contain metadata such as:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Receives order requests and returns processing status.
  owner: checkout-team
  links:
    - name: Checkout runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout
spec:
  lifecycle: production
  type: http
```

The URL uses an example domain and must be replaced with real documentation in practice. A runbook link is a navigation path. Telemetry linkage, however, relies on identity and product data; adding an APM URL to metadata does not fix a service tag mismatch.

When opening APM from a service, verify:

1. The selected service is `checkout-api`, not a similar display name of another service.
2. The environment is `prod` and the time range includes the activity to view.
3. Request rate, error rate, and duration show data consistent with real activity.
4. The resource or operation being viewed matches the relevant processing path.
5. Dependencies and traces allow drilling down into related components, rather than stopping at summary charts.

If APM data is missing, inspect at the source: is the service instrumented, still emitting data in the selected range, and carrying the right identifier? Having Catalog metadata does not imply the service must already have APM. Datadog's troubleshooting guide also notes checking environment, primary tags, and recent performance activity when an instrumented service does not appear as expected. [Troubleshooting Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/troubleshooting/)

Service Map uses the service tag to connect APM with other parts of Datadog. Even so, dependency edges and traffic on the map are observational context, not proof that the component on the right side of the diagram caused every incident. [Service Map](https://docs.datadoghq.com/tracing/services/services_map/)

## 4. Linking SLOs by service tag and checking the SLI separately

An SLO needs to connect to the service so readers can find reliability targets from operational context. Per Catalog troubleshooting guidance, Setup Guidance counts SLOs carrying a `service` tag; the tag value must match the service name in products such as APM or USM. [Troubleshooting Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/troubleshooting/)

For `checkout-api`'s availability SLO, organizational tags might be:

```text
service:checkout-api
env:prod
team:checkout-team
journey:submit-order
sli:availability
```

This list belongs to the SLO resource. It is not a full Catalog document and does not mean creating a `spec.slos` field inside the service definition.

### A linking tag does not fix an SLO's query

Two decisions must be checked separately:

| Decision | Question |
|---|---|
| Resource association | Is this SLO recognized as related to `checkout-api`? |
| Measurement scope | Do the SLO's good/bad events or time conditions truly measure `checkout-api` in production? |

Suppose the team has a custom event metric for order submission outcomes. An illustrative specification might be:

```text
Good = count of good outcome events, scope env:prod and service:checkout-api
Bad  = count of bad outcome events, same scope
SLI  = Good / (Good + Bad)
```

This is measurement notation, not an API query payload to send verbatim. The metric source must actually emit those tags and event classifications.

If an SLO carries tag `service:checkout-api` yet its query only filters `env:prod` on a system-wide shared metric, it may appear alongside checkout while counting other services too. Adding a linking tag does not narrow the denominator. Conversely, an SLO with the right query yet missing the linking tag may be hard to locate from Catalog even though its SLI value still computes per the declared query.

### Service SLOs versus journey SLOs

An order journey may cross frontend, checkout, payments, and asynchronous processing. A journey SLO may relate to `checkout-api`, yet that does not make it the dedicated availability of every checkout request.

Name and describe it so readers recognize:

- Whether it measures a service or an entire journey outcome.
- Whether the unit is requests, logical attempts, or time.
- Environment, user segment, and excluded parts.
- Target and evaluation window.
- Owner of the measurement and who acts when it degrades.

If the same SLO serves as context for multiple components, avoid interpreting the aggregate value as an independent measure of each component. Runbook or dashboard links can supplement this scope explanation.

Datadog's SLO list supports searching and grouping by service, team, and other tags. For SLOs with a service tag, the burn-rate indicator also provides a path to the service page for investigation. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

### Linking an SLO does not create operational alerting

An SLO appearing on the service page does not prove an error-budget or burn-rate monitor exists. Check the alert resource, evaluation condition, and notification method. Conversely, an SLO alert monitor referencing an SLO ID does not change what is measured merely by editing the monitor's `service` tag.

Therefore, verify the full chain: service → SLO → SLO alert monitor, and from the monitor back to the right SLO. Each step must preserve identity and explain its scope rather than merely opening a page with a similar name.

## 5. Linking monitors: association, query, and notification

Datadog associates a monitor with an APM service when `service:<SERVICE_NAME>` appears in the monitor's metadata tags, appears in the query, or the query is grouped by service. Synthetic tests can also carry a service tag to link. These are association methods described in Service Page documentation, not a requirement to use all of them simultaneously. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/)

However, for any specific monitor, separate three layers:

| Layer | Example | Effect |
|---|---|---|
| Data query | Filter `service:checkout-api,env:prod` | Selects data to evaluate |
| Monitor tags | `service:checkout-api`, `team:checkout-team` | Associates, organizes, and supports configured routing |
| Notification | Recipients, channels, or monitor policies | Determines who is notified on state transitions |

Datadog tagging documentation emphasizes that monitor tags are separate from metric tags. Tags used to filter metrics must sit inside the query scope; tags assigned to the monitor resource do not automatically act as data filters. [Using Tags](https://docs.datadoghq.com/getting_started/tagging/using_tags/)

### A query with an explicit scope

Suppose the application emits a custom COUNT metric `learning.checkout.failures`, where each event is one bad outcome per agreed convention. An illustrative monitor query counting over five minutes:

```text
sum(last_5m):sum:learning.checkout.failures{env:prod,service:checkout-api}.as_count() > 20
```

The threshold 20 illustrates structure only. This is a count of bad events, not 20% errors and not a burn rate. The metric must be emitted with the right type, unit, and tags used in the query. For services with widely varying traffic, teams need to evaluate whether an absolute count reflects what they intend to alert on.

This monitor can also carry tags:

```text
service:checkout-api
env:prod
team:checkout-team
signal:checkout-failures
```

A misleading configuration is keeping those monitor tags while omitting `service:checkout-api` from a query over a shared metric. Then the label says checkout while the query evaluates all production services. The flaw sits in the data scope, not in Catalog displaying the wrong label.

### When a query has multiple service groups

A monitor grouped by service can produce multiple status groups. When navigating from Catalog to the monitor, open the right group and time window before reading figures. Do not use another group's state to draw conclusions about checkout.

The monitor count in Setup Guidance also does not necessarily equal every monitor found in the account. Datadog notes this count excludes muted monitors and groups. When counts mismatch expectations, check visibility conditions, mute states, and linking mechanisms rather than creating duplicate monitors. [Troubleshooting Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/troubleshooting/)

You can search monitors by resource tag using search syntax, for example:

```text
tag:"service:checkout-api" tag:"env:prod"
```

This is a monitor search, different from a filter inside a metric query. Use the right query language for the right product. [Search Monitors](https://docs.datadoghq.com/monitors/manage/search/)

### Owner does not replace paging configuration

Owner in Catalog tells who is responsible; a team tag on a monitor helps organize resources. To ensure alerts reach the right people, still verify notification settings or active routing rules. A runbook link or team name on an entity does not prove an active on-call rotation and working notification channel exist.

At handoff, recipients should be able to open monitors from the service and continue to the runbook, understanding the metric, threshold, and measured scope. The goal is cutting context-lookup time, not just increasing the number of resources carrying the same tag.

## 6. Linking incidents by affected services and evidence

Catalog integrates with Datadog Incident Management to show related incidents in the Reliability section of service details. Documentation also requires attaching accurate service information to incidents so per-service data is accurate; incident data from PagerDuty requires its own configured integration. [Improve Incident Response](https://docs.datadoghq.com/internal_developer_portal/use_cases/incident_response/)

In Incident Management, **Services** is a default property. When APM is configured, this field's value list uses APM service names; **Teams** is a separate field drawn from the organization's teams. [Property Fields](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/)

For a production checkout incident, keep these details:

| Information | Illustrative content |
|---|---|
| Services | `checkout-api` as a confirmed affected service |
| Teams | Participating or responsible team per organizational process |
| Environment | Production, noted in description or agreed environment property |
| User impact | A portion of order submissions slow or lacking timely completion |
| Impact window | Start and end timestamps per evidence |
| Detection source | Related monitor or user report |
| Investigative evidence | Graphs, traces, logs, SLOs, and change milestones |

This table is a content template, not an Incident API JSON payload. The `Services` field must not be replaced by a team tag or arbitrary display name just to make fields look uniform.

### Affected service differs from root cause

If users cannot place orders on `checkout-api`, you can record checkout as an affected service as soon as evidence supports it. Seeing high latency on dependency `payments-api` is an investigation lead; it is not yet enough to claim all errors belong to the payments team.

Only add other services to the impact scope when justified by how the organization defines the field. Do not attach every service on the dependency map to an incident out of habit. That clutters incident history for minimally involved services and skews per-service reporting.

An incident affecting multiple services can have multiple Services values, yet the service name alone does not state the environment. If a service shares an identifier across prod and staging, state the environment and impact scope clearly. When opening a service page in prod, read the incident's scope rather than assuming every field on an incident is automatically filtered by APM's environment dropdown.

### A monitor alert does not automatically mean an incident exists

Datadog allows declaring incidents from monitors, graphs, events, and other sources; monitors can also be configured to create incidents automatically. Automatic creation happens only when that workflow is configured, not as a default consequence of the `service` tag. [Incident Management](https://docs.datadoghq.com/incident_response/incident_management/)

In an actual declaration workflow, open the monitor and attach relevant evidence so the incident preserves the investigative starting point. Then check Services, Teams, impact description, and timestamps; do not assume every field is populated correctly simply because creation started from a service-scoped page.

Incident investigation includes properties, impact sections, and a timeline to maintain context as investigation progresses. Update what is known and which hypotheses are under test, avoiding writing an initial suspicion as a final conclusion. [Incident Investigation](https://docs.datadoghq.com/incident_response/incident_management/investigate/)

Unresolved incidents for a service can be searched with syntax such as:

```text
services:checkout-api AND -state:resolved
```

`services` here is an incident search property; it is not a metric filter field or monitor tag syntax. [Incident Management](https://docs.datadoghq.com/incident_response/incident_management/)

## 7. Reading statuses without forcing them to be the same color

Service health aggregates product-selected signals from monitors, incidents, and Watchdog. It has its own rules for included signals, states, and scope. Thus, health status is not a mirror of every monitor or of a long-window SLO attainment percentage. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/)

For example, at one point in time you might simultaneously see:

| View | Illustrative value | Meaning |
|---|---|---|
| APM, last 5 minutes | Sharp rise in error rate | Recent bad outcomes in measured requests |
| 30-day SLO | 99.95%, above 99.9% target | Long window still meets current target |
| Short-window monitor | Alert | Monitor condition is currently breached |
| Incident | Active | Active response to recorded impact is underway |

These states can all be consistent: a newly started incident has not yet dragged a 30-day rate below target. Looking only at the green SLO and ignoring monitors and incidents uses a long historical window to answer a question about the present.

After mitigation, the opposite can also occur: monitors recover and recent APM looks better, yet the SLO error budget remains low because past errors remain in the window. Incidents also must be updated per investigation criteria and organizational impact; monitor recovery does not prove all impact or remediation is complete.

When comparing, state explicitly:

- Object type and status meaning.
- Environment, service, or group being viewed.
- Time range and data freshness.
- Unmeasured parts or exclusions from calculation.
- Source of evidence for user impact.

The number of monitors or SLOs appearing next to a service indicates configuration coverage, not a guarantee of measurement quality. Many poorly scoped resources can still populate a full-looking Catalog page while misleading investigators.

## 8. Verifying the link chain in both directions

A good link path takes users to the right resource and right context. You can check each edge in the chain for `checkout-api`:

| Path | Evidence to read at destination |
|---|---|
| Catalog → APM | Service, env, time range, and actual requests/resources |
| Catalog → SLO | Linking tag matches; SLI, target, and window match scope |
| Catalog → Monitor | Related monitor; appropriate query, group, and notification |
| Catalog → Incident | Services holds right name; impact and times described |
| SLO → Service | Reopens right service without falling back to an old identifier |
| Monitor → Service | Service info leads back to relevant investigative source |
| Incident → Evidence | Graphs, monitors, traces, or logs open within incident context |

Not every path has to be an identical native button in every UI. Some may go through the service panel or documentation links; what matters is that recipients reach the right object and understand the link's limits. Visibility also depends on data, view permissions, and products enabled in the account.

### Check at the source rather than inferring from titles

When investigating a broken or wrong link, check in order:

```text
1. Actual service name in telemetry
2. Entity name and display name in Catalog
3. Service/env tags on SLO or monitor
4. Data filters and grouping in the query
5. Services and impact scope on the incident
6. Environment, time range, and viewer permissions
```

If an SLO query is wrong, fix the query at the SLO management source; editing a Catalog description does not change the calculation. If monitor tags are wrong, update the monitor resource and recheck association. If the service tag is emitted incorrectly by the application, fix telemetry configuration through the deployment workflow and verify new data; adding a static link does not align old and new data.

With each change, save the object or relevant ID and verification timestamp. Resource names can collide; SLO ID, monitor ID, and incident ID identify exact objects in discussion, while the `service` tag carries cross-product linkage semantics.

## 9. Handling missing or wrong links by symptom

When a resource does not appear alongside a service, find the cause in the right layer before creating more new resources.

| Symptom | What to inspect | Cause-appropriate action |
|---|---|---|
| Entity exists yet no APM | Instrumentation, service name, env, time range, and telemetry freshness | Fix collection path or view scope; keep metadata in its proper role |
| SLO has right calculation yet Catalog omits it | Service tag on the SLO itself and actual service name | Add or fix association, then recheck |
| SLO appears under checkout yet measures whole system | SLI query and denominator | Narrow or re-describe measurement scope at the SLO source |
| Monitor appears under service yet alerts on another service | Query, grouping, and monitor tags | Align all layers; do not merely rename the monitor |
| Monitor appears in list yet Setup Guidance count differs | Muted state, groups, and display rules | Read the exact scope of the coverage indicator |
| Incident missing from desired service context | Services field, APM service name, and incident linking info | Adjust service scope per evidence; keep impact description clear |
| Responder opens Catalog yet cannot open target resource | View permissions and account/site of the link | Grant access per policy or fix link to right resource |
| Entity renamed yet some panels still show old name | Telemetry sources and referencing resources | List sources needing migration, then read back new data |

Do not use a hardcoded URL to mask an identity mismatch. A URL can be a handy shortcut, yet on-call responders still need to know why data sets relate. If a newly named Catalog entry opens an old-named APM service, document clearly that it is a transition period and identify which sources remain to be updated.

Also avoid slapping service tags onto every shared infrastructure resource just to make them appear on the service's page. A database or cluster may serve many services. Distinguish service-owned resources from shared dependencies, and keep queries measuring what can actually be attributed. Adding a tag does not accurately split database CPU or errors per caller if source data lacks that breakdown.

## 10. Scenario: going from a checkout alert to a well-contextualized incident

Consider an illustrative scenario. After a deployment change, a portion of production order-submission requests slows down. The team has entity `checkout-api`, an order-completion time SLO, an appropriate alert monitor, and a runbook.

**09:02 — Monitor alerts.** The on-call engineer opens the monitor resource from the notification and confirms the query or group refers to `checkout-api`, `env:prod`. Traffic is still flowing, metrics continue arriving, and bad outcomes rose in the relevant window. This confirms the signal, not yet a root-cause conclusion.

**09:04 — Open service context.** From Catalog or the service page, the responder finds the owner and runbook, then opens APM for the same timeframe. If APM opens to staging or another hour, fix the context before comparing charts.

**09:06 — Read the SLO.** The 30-day SLO remains above target yet recent burn rate rose. The responder verifies the SLI measures production order submissions rather than only checking the linking tag. Good long-term status does not deny ongoing impact.

**09:08 — Open representative traces.** Traces show wait time increasing in a downstream call. The responder inspects errors, logs, and version scope further. Having the dependency on the map guides investigation; evidence is needed to distinguish a bug in the caller, in the dependency, or on the network between them.

**09:10 — Declare incident per team policy.** Services records `checkout-api` as the confirmed affected service. The description specifies production, operation type, user scope, and start time per evidence. Monitor, SLO, graphs, and related traces are kept as investigative resources. A dependency is not yet labeled root cause merely for appearing in a slow trace.

**09:20 — Mitigation applied.** The team logs the action timestamp and inspects new data. Monitors may recover before SLO budget recovers; the incident is updated per impact status and investigative progress. These timestamps are kept separate to avoid equating alert duration with total user-impact duration.

**Post-incident — Complete relationships and docs.** If a runbook pointed wrong, an SLO lacked a tag, or ownership changed, update the right authoritative source and re-verify the path. These fixes close navigation gaps; they do not rewrite SLI data for the past incident.

Catalog's value in this scenario is getting the responder to the right data and the right people. It does not replace verifying scope, assessing impact, or proving causality.

## 11. Maintaining the link chain through changes

Service renames, service splits, owner transfers, or config-management tool migrations can all break the link chain. Before every identity change, list the objects needing review:

```text
Catalog entity and identifier name
Service/env emitted in telemetry
SLO tags and SLI source query or monitor
Monitor tags, query, grouping, and notification config
Runbooks, dashboards, and investigative links
Services convention used for new incidents
```

Do not change only `displayName` expecting all technical identifiers to follow. Conversely, if only display readability needs improvement, consider keeping the identifier unchanged so links stay stable.

For resources managed via repositories or automation tools, edit at the authoritative source. A manual UI change can be reverted by the next sync if the authoritative source retains old values. Document who owns Catalog definitions, who maintains SLOs, and who maintains monitors; these groups may collaborate without necessarily being the same person.

Hand off to operators with a short table containing real IDs and URLs verified in the organization's account:

| Handoff component | Information needed |
|---|---|
| Service | Canonical name, environment, owner, and Catalog/APM entry points |
| SLO | ID, purpose, SLI scope, target, and window |
| Monitor | ID, signal, query scope, grouping, and handling channel |
| Incident | Services selection convention, where evidence is stored, and update criteria |
| Documentation | Runbook, dashboard, and known coverage limits |

A well-maintained link chain lets anyone start from any object, trace back to the right service, and understand what each piece of data says. When measurement scope, identity, and responsibility are clear, Catalog becomes an effective entry point for investigation and coordinated response grounded in metrics, logs, and traces.
