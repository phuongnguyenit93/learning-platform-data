# Defining Owners, Review Schedules, and Retirement Conditions

## 1. Reused Dashboards Need Accountable Owners

A Grafana dashboard may be created during an incident response, copied across environments, and used on call for years. The more it is reused, the easier it becomes an “ownerless asset”: the creator has switched teams, queries still execute yet metric labels have changed, SLO thresholds are outdated, data links point to deleted dashboards, and view permissions no longer fit.

Consider a dashboard named **Checkout – Production Health**:

- On-call SREs use it to evaluate HTTP 5xx ratio and p95.
- The application team replaces `http_requests_total` instrumentation with a new metric.
- The platform team migrates the Prometheus data source to a different UID.
- The security team separates Loki log tenants and enforces a new access policy.
- No one on the dashboard is accountable for validating those changes.

The outcome can be **No data** panels misread as “zero errors”, error ratios calculated over a different request population than before, or broken metric-to-trace links. **A dashboard still existing does not mean it is still trustworthy.**

This lesson belongs to the **Dashboard Reuse** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module teaches designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning to analyze system incidents. In that context, owners, review schedules, and retirement conditions form the **lifecycle governance mechanism** enabling reuse without distorting operational decisions.

> **Principle:** Every active dashboard must have **one clear accountable point of contact**, an executable inspection schedule, triggers for re-evaluation on change, and a safe exit path when no longer needed.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Explain why “who created the dashboard” does not equal “who is responsible for long-term operations”.
2. Distinguish **dashboard owner**, technical maintainer, service owner, data source owner, on-call, and change approver.
3. Build an **ownership record** with ID, scope, contact, criticality, data sources, links, and review dates.
4. Select a review cadence aligned with dashboard risk and adjust when system changes occur.
5. Audit query semantics, units, labels/variables, data links, related alerts, permissions, freshness, and actual accessibility.
6. Identify dashboards that are **stale, duplicated, inaccurate, ownerless, or obsolete** without jumping to conclusions from view counts alone.
7. Execute verifiable steps for **deprecate → notify → replace → archive → remove**.
8. Distinguish renaming, moving folders, editing dashboards, archiving, and permanent deletion; recognize UID, library panel, alert rule, and provisioning risks.
9. Apply review/retirement workflows to metrics, logs, and traces dashboards; record evidence and rollback paths.
10. Design a dashboard handover activity when teams, system owners, or telemetry architectures change.

## 2. Dashboards Are Operational Products with Lifecycles

### 2.1. Recommended Statuses

An organization can adopt a governance convention:

| Status | Meaning | Next Decision |
|---|---|---|
| **Draft** | Under construction, unverified | Test queries, permissions, and users |
| **Active** | Has purpose and owner, approved for use | Periodic and event-driven reviews |
| **Review required** | Due for review or semantic drift/risk detected | Verify, fix, or propose retirement |
| **Deprecated** | Replacement exists or value nearing end | Notify, link to new version, measure dependencies |
| **Archived** | No longer operational yet history retained | Preserve definition, record storage location |
| **Retired/Deleted** | Approved for removal from active flows | Verify no critical links/dependencies remain |

**Note:** These are **organization-proposed process conventions**, not built-in Grafana statuses (`Review required`, `Deprecated`, or `Archived`) across all versions. They can be managed via catalogs, issue trackers, repositories, dashboard descriptions/tags, or chosen governance tools.

### 2.2. Lifecycle Diagram

```mermaid
flowchart TD
    A[Draft<br/>Design and verify]
    B[Active<br/>Has owner and review schedule]
    C[Review required<br/>Due or change occurred]
    D{Still useful and trustworthy?}
    E[Fix, update evidence]
    F[Deprecated<br/>Notify users and point to replacement]
    G[Archived<br/>Store record/definition]
    H[Retired<br/>Safely remove from use]
    A --> B --> C --> D
    D -->|Yes, needs fixes| E --> B
    D -->|Yes, still accurate| B
    D -->|No or replaced| F
    F --> G --> H
```

Not every dashboard passes through every single stage. A newly added dashboard proven to leak sensitive data or drive wrong decisions may require **immediate access restriction** per security procedure, followed by evidence preservation and removal. Dashboards built to reconstruct a closed incident may be archived rather than deleted outright.

### 2.3. Reuse Takes Many Forms

| Form of Reuse | Example | Lifecycle Risk |
|---|---|---|
| **Copy/clone dashboard** | Cloning checkout dashboard for payment | Two copies begin diverging in queries and thresholds |
| **Template variables** | One dashboard selecting multiple services/clusters | Scope changes while title or alert context becomes stale |
| **Library panels** | One SLI panel used across multiple dashboards | Editing one panel can impact many places |
| **Dashboard provisioning/as-code** | Dashboard JSON managed in Git | UI edits vanish if subsequent config syncs overwrite |
| **Community/vendor dashboard** | Importing template written for a different metric schema | Pretty layout yet differing data/units/risks |
| **Dashboard links/playlists/wallboards** | Displaying same dashboard on TV and on call | Deleting or changing UID breaks displays/navigation |
| **Snapshot/export** | Capturing dashboard for incident review | Stale content mistaken for live data |

The greater the sharing and dependency footprint, the more careful edits or retirement must be.

## 3. Defining “Owner” by Accountability, Not Creator

### 3.1. Roles to Distinguish

| Role | Primary Responsibility | Should Not Be Assumed |
|---|---|---|
| **Dashboard owner (DRI)** | Defines purpose, accepts risk, sets review schedule, decides keep/fix/retire | Automatically the original creator |
| **Technical maintainer** | Edits JSON/queries/variables/panels, tests, deploys | Allowed to unilaterally change SLOs or business meaning |
| **Service owner** | Explains service, SLIs/SLOs, labels, and user-impact scope | Always the person configuring dashboards |
| **Data source / telemetry owner** | Prometheus/Loki/Tempo backends, retention, auth, schema, labels | Accountable for every display question |
| **On-call / dashboard consumer** | Uses dashboard, reports bugs, confirms incident utility | Granted config edit permissions |
| **Reviewer / approver** | Reviews risky changes, approves retirement | Replaces owner in running tests |
| **Platform administrator** | Folder/datasource permissions, provisioning, and backups | Automatically knows every SLI's semantics |

**DRI (Directly Responsible Individual)** is a clear point of contact who can act or delegate; organizations should tie DRIs to **durable owning teams** to avoid single-person dependency. Designate handover contacts when a DRI takes leave or changes teams.

### 3.2. Who Should Be the Owner?

Owner selection rules:

1. Pick **the team accountable for the operational outcome** supported by the dashboard;
2. Identify **one active point of contact** within the team;
3. Confirm they hold authority to request query edits, coordinate data sources, and decide retirement;
4. Designate backup/escalation paths;
5. Specify approvers for changes affecting SLIs/SLOs, permissions, or alerting;
6. Re-verify ownership whenever services or teams reorganize.

Examples:

- **Checkout – SLI** dashboard: owner can be the Checkout/SRE team accountable for checkout reliability;
- **Kubernetes – Capacity** dashboard: owner can be the Platform team;
- **Incident 2026-12 – Timeline** dashboard: owner is Incident Management during review, then transitions to a governed archive.

There is no single answer for every enterprise. What matters is an **acknowledged accountable party**, authority to act, and continuity when org structures shift.

### 3.3. Three Questions to Verify a Real Owner

Writing a name in the owner field is not enough. Ask:

1. When `http_requests_total` changes labels, **who gets notified and updates the panel**?
2. When an SLO threshold changes, **who approves the new semantics**?
3. When the dashboard must be retired, **who notifies dependents, confirms replacements, and approves removal**?

If all three questions have no respondent, the dashboard has an **ownership gap** even if the description says “maintained by SRE”.

### 3.4. Owner Differs from Editor and Permissions

Grafana provides roles, folder/dashboard permissions, data source permissions, and backend authorization depending on version/edition/configuration. **Editor rights do not define ownership**, and a title/tag saying `owned-by-team-x` grants zero permissions. Someone may have permission to edit a dashboard yet lack authority to change an SLO formula or delete an incident-critical dashboard.

Policies should combine two layers:

- **Governance:** who decides, verifies, approves, and receives notifications;
- **Technical:** who has permission to view/edit/provision or query data.

## 4. RACI: Assigning Tasks So Nothing Drops

RACI uses four roles: **R** – Responsible (executes), **A** – Accountable (final approver), **C** – Consulted, **I** – Informed.

The table below is an **assignment template** to adapt to your organization. The Dashboard owner column holds **A** for most dashboard decisions; security policy changes remain subject to security authority.

| Activity | Dashboard owner | Maintainer | Service/SLI owner | Telemetry owner | Users/on-call |
|---|---|---|---|---|---|
| Confirm dashboard question and scope | A | R | C | C | C |
| Create/edit panels, variables, data links | A | R | C | C | I |
| Confirm SLI formula/units | C | R | A | C | I |
| Scheduled review | A | R | C | C | C |
| Troubleshoot No data from datasource | I | C | I | A/R | I |
| Modify data access permissions | A/C | R | C | C | I |
| Announce deprecation | A | R | C | I | I |
| Approve dashboard retirement | A | R | C | C | C |
| Confirm alert rules are independent | A | R | C | C | I |

A RACI cell does not replace access controls, change-management workflows, or legal/policy accountability. If a model requires multiple approvers, list them explicitly in the change record.

### 4.1. Designing Intake Channels

Owner records should list **team addresses/ops channels, issue trackers, escalation paths, and review schedules**. Avoid listing only individual accounts of departed staff. If a dashboard lacks an active owner, mark it **Review required** rather than plugging in a random name to complete a form.

### 4.2. Handover When Ownership Changes

When a service moves to another team:

1. Outgoing owner lists dashboards by UID, folders, and purpose;
2. Reconcile queries/variables and datasource dependencies;
3. Incoming owner verifies view/edit rights and performs a drilldown;
4. Check alerting/runbook/incident links;
5. Set the next review date;
6. Update catalog/description/tags and repository ownership;
7. Record handover date and confirming parties.

Until the incoming owner accepts, the dashboard must not be marked “successfully handed over”.

## 5. Minimum Governance Record for a Dashboard

### 5.1. Required Fields

| Field | Example | Reason |
|---|---|---|
| **Dashboard UID** | `checkout-sli-prod` | Stable identity key, independent of URL slug |
| **Title** | Checkout – SLI – Production | Users locate the right place |
| **Folder/URL** | SRE folder / UID link | Navigation and management scope |
| **Purpose/audience** | Checkout on-call, error triage | Defines operational value |
| **Team owner / DRI** | Checkout Reliability / team on-call | Clear accountability |
| **Maintainer / backup** | Platform Observability / backup DRI | Able to fix and receive handovers |
| **Criticality** | Critical / Standard / Reference | Determines cadence and control rigor |
| **Data sources** | Prometheus UID, Loki UID, Tempo UID | Reveals dependencies and source swaps |
| **Primary definitions** | HTTP 5xx ratio, p95, traffic | Prevents semantic drift when queries change |
| **Parameters/variables** | `environment`, `service`, `cluster` | Checks Multi-value/All and scope |
| **Related SLI/SLO/runbooks** | Internal link per policy | Explains thresholds/actions |
| **Dashboard references** | Links from NOC, incidents, docs | Identifies dependents before retirement |
| **Last reviewed** | 2026-12-08 | Calculates review cycle |
| **Next review due** | 2027-01-08 | Sets clear deadline |
| **Status/retirement decision** | Active / undecided | Tracks lifecycle |
| **Evidence/issue** | Review log/PR/test record | Auditable history |

You do not have to store every field inside dashboard JSON: many fields belong in a **catalog, Git, issue tracker**, or existing governance platform. Depending on Grafana version, description and tags can hold small notes, yet never assume Grafana includes a complete audited ownership/cadence engine out of the box.

### 5.2. Example YAML Record for an *External* Catalog

This is an **example governance entry placed in a separate repository/catalog**, **not** a Grafana dashboard provisioning configuration and not a lesson-mandated YAML schema:

```yaml
dashboard_uid: checkout-sli-prod
title: "Checkout - SLI - Production"
purpose: "Truc su co checkout, theo doi 5xx, p95, traffic"
lifecycle_status: active
criticality: critical
owner_team: checkout-reliability
owner_contact: "Kenh truc on-call cua nhom"
maintainer_team: platform-observability
backup_team: sre-shared
datasource_uids:
  - prometheus-prod
  - loki-prod
  - tempo-prod
review:
  cadence: monthly
  last_reviewed: "2026-12-08"
  next_review_due: "2027-01-08"
  triggers:
    - metric_schema_change
    - slo_change
    - datasource_migration
    - team_handover
retirement:
  replacement_uid: null
  approved_by: null
  announced_at: null
```

Fields such as `lifecycle_status`, `owner_team`, or `review.cadence` here are **catalog conventions**, not API fields to copy into `dashboard.json`. Team names and UIDs in this example are hypothetical. ISO date formats simplify validation.

### 5.3. Metadata Inside Grafana

Familiar Grafana fields include dashboard **title, UID, description, tags**, and folder placement. You can adopt conventions such as:

- Title: `Checkout – SLI – Production`;
- Description: “Used on call; owner: Checkout Reliability; review: monthly; see catalog for DRI and review date”;
- Tags: `checkout`, `sre`, `production`, `critical-dashboard`;
- Link from description or a dashboard text panel to the catalog record if policy permits.

Do not use a tag like `owner:alice` as the sole source of truth if staff roles rotate. Dashboard–owner relationships must be managed and updated through formal workflows.

### 5.4. Renaming Must Not Lose the UID

`uid` is the vital identifier when links and provisioning rely on UIDs. Renaming a title or moving folders should not generate a new UID if it remains the same dashboard. If creating a replacement dashboard with genuinely different intent, assign a new UID intentionally and update references. Avoid depending solely on human-readable URL slugs.

## 6. Choosing a Review Schedule Based on Risk

### 6.1. No Single Schedule Fits Every Dashboard

A NOC wallboard used for incident decisions carries higher risk than a reference dashboard opened a few times a quarter. **Cadence is a governance decision**, not a default Grafana property.

| Suggested Tier | Example | Suggested Cadence | Rationale |
|---|---|---|---|
| **Critical / live operations** | Checkout SLI, NOC dashboard, incident response | Monthly; quick checks on major changes | Decisions affect incident response |
| **Operational / regular use** | Service troubleshooting, Kubernetes capacity | Quarterly; extra review post-migration | Depends on schema/labels and links |
| **Reference / thematic** | Benchmark dashboards, capacity planning reports | Semi-annual or per usage cycle | Used less often yet limitations must stay clear |
| **Temporary / single-incident** | Incident-specific dashboard | Right after postmortem and at defined retention expiry | Easily forgotten and duplicated |
| **Experimental / trial** | Community-imported template | Before allowing on-call use; review once adopted | Not yet meeting operational standards |

These intervals are **lesson reference baselines** to adjust per enterprise policy, SLOs, change velocity, and risk. “Critical – monthly” never means waiting a month to fix a broken dashboard.

### 6.2. Periodic Reviews vs. Event-Driven Reviews

**Periodic** reviews catch silent drift. **Event-driven** reviews address changes that can break a dashboard today:

- Metric/label schema changes or application re-instrumentation;
- Prometheus/Loki/Tempo datasource or tenant migrations;
- Transitioning from classic histograms to native histograms;
- Editing SLIs/SLOs, units, thresholds, or p95 calculation rules;
- Changing service owners/on-call rotations or permissions;
- Upgrading Grafana versions, panel plugins, or dashboard schemas;
- Updating alert rules, runbooks, dashboard links, or on-call workflows;
- Service refactoring, renaming workloads, or changing clusters;
- Detecting No data, stale telemetry, or broken data links;
- Incident/postmortem findings showing a misleading dashboard;
- Before planned archiving/deprecation/deletion.

When a major change occurs, trigger a review **at deployment or prior to cutover**, without waiting for the quarterly schedule.

### 6.3. Response SLAs for Broken Dashboards

Distinguish **review due dates** from **response SLAs when a dashboard breaks**. Illustrative policy rules:

- Critical dashboard losing data or showing wrong SLIs: handle at incident/operational urgency;
- Secondary panel broken without affecting decisions: file a time-bound ticket;
- Reference dashboard approaching scheduled date: review per plan;
- Wrong permissions or PII leak: trigger security incident workflow immediately, never wait for schedule.

Do not impose official SLAs in a lesson on behalf of an organization; owners must align priorities and escalation paths with on-call teams.

### 6.4. Calculating Review Due Dates

Due dates are anchored to the last completed review, not the last time someone opened the dashboard. Example:

| Dashboard | Last Reviewed | Cadence | Next Review | Action Needed |
|---|---|---|---|---|
| Checkout SLI | 2026-12-08 | Monthly | 2027-01-08 | Schedule owner and maintainer |
| Kubernetes Capacity | 2026-12-08 | Quarterly | 2027-03-08 | Check metrics/cluster changes |
| Incident 2026-11 | 2026-12-08 | Post-postmortem | Per review decision | Archive or retire post-handover |

Due dates should be tracked in calendars/tickets/automation; simply typing “review monthly” inside a description without tracking rarely works.

## 7. Seven-Layer Dashboard Review Workflow

### 7.1. Layer 1 – Users and Purpose

Ask:

- Do users still need this dashboard to support a specific decision?
- Does the goal in title/description still hold true?
- Does this dashboard duplicate another canonical dashboard?
- Are there still owners/on-call responders who know how to use and act on it?

Output: **keep purpose, adjust audience, consolidate, or propose retirement**. Never conclude “low views = useless” for dashboards dedicated to rare yet high-severity incidents.

### 7.2. Layer 2 – Data Sources and Freshness

For Prometheus, Loki, Tempo:

1. Does the datasource still exist and respond?
2. Are UID and tenant/environment accurate?
3. Does data exist within expected time range and retention?
4. Are scrapes/ingestion delayed or incomplete?
5. Do Grafana queries return errors, No data, or timeouts?
6. Per source, are there sampling, log-dropping, or trace-sampling limits?

**Missing data is not proof that a dashboard is unused.** It may indicate a broken telemetry pipeline—an incident requiring priority action.

### 7.3. Layer 3 – Metric Accuracy

Check:

- Do counters use `rate` or `increase` in the right context?
- Do error **ratios** have both numerator and denominator in the exact same scope?
- Is p95 computed from the right histogram format (classic/native) and `le` grouping?
- Are dashboard time range and rolling query windows documented?
- Have renamed metrics or status labels caused queries to drop series?
- Is `%` unit 0–1 or 0–100; is latency seconds or ms?
- Is CPU in cores or `%` quota; is memory RSS, working set, or heap?

A query running and drawing lines **does not equal semantic accuracy**. This is the most critical layer when reusing a dashboard from one service to another.

### 7.4. Layer 4 – Variables, Transformations, and Display

Test all combinations:

- `service=checkout`, `service=payment`;
- `environment=production`, `staging`;
- Multi-value and `All`;
- Short, long, and absolute time ranges;
- Variable returning zero results;
- Data series with missing labels or new values.

Audit transformations (join/reduce/group/filter), overrides, units, and value mappings. For example:

- `Reduce Last` cannot be titled “Daily Max”;
- A `sum` collapsing all services cannot produce per-service legends;
- No data points must not be mapped to `0` “OK” just to make a wallboard look green;
- “Checkout 5xx ratio” becomes false when variables select all services.

### 7.5. Layer 5 – Navigation and Signal Correlation Links

Verify the path:

```mermaid
flowchart LR
    A[Prometheus<br/>SLI 5xx / p95]
    B[Loki<br/>Logs matching service and time]
    C[Tempo<br/>Trace by trace_id]
    D[Runbook / response guide]
    A -->|data link| B
    B -->|trace link| C
    C --> D
```

Every link must:

- Open the right dashboard/datasource/tenant;
- Preserve time range, service, and environment where sensible;
- Pass the full trace ID when opening an exact trace;
- Not rely on deleted slugs/dashboard UIDs;
- Work under real viewer/on-call role permissions.

Do not label a link “View definitive root cause” if it merely opens raw logs or traces; links only direct responders to evidence for inspection.

### 7.6. Layer 6 – Permissions, Security, and Sharing

Inspect folder/datasource permissions, wallboard accounts, viewer roles, secrets, sensitive log attributes, and outbound links. Hiding fields via transformations does not enforce backend permissions; owner titles/tags are not ACLs.

When production, customer data, or multiple tenants are involved, verify permissions **at both Grafana and data sources**. A “read-only” dashboard does not prevent datasource queries from exposing other data if the viewer holds overly broad backend rights.

### 7.7. Layer 7 – Dependencies, Versions, and Recoverability

Check:

- Dashboard ID/UID, folder, provisioning source;
- Library panels and other dashboards reusing them;
- Alert rule references/UIDs/folders and notification workflows;
- Playlists/kiosk/NOC screens, runbooks, incident playbooks;
- Dashboard links from docs, chat, tickets;
- Export/backup and rollback capability;
- Grafana/plugin versions, query editor schemas, compatibility;
- Browser/mobile/NOC rendering and query load.

Record critical dependencies before changing UIDs, deleting panels, or retiring dashboards.

## 8. Metrics Review Examples: Does the Query Answer the Real Question?

Metric/label names in this section are **hypothetical examples only**. When practicing, verify actual metric names, histogram types, labels, units, and query permissions in your live Grafana/Prometheus environment. An old query may have been valid at creation yet become inaccurate after instrumentation changes.

### 8.1. Case 1 – HTTP 5xx Ratio

A panel is titled “Checkout 5xx Rate (%)”, yet its current query is:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    status_code=~"5.."
  }[5m])
)
```

This query returns **HTTP 5xx requests/second**, not a percentage. This is a **semantic error**, even though the panel renders data.

To calculate checkout's percentage over the same environment and window:

```promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

Notes:

- Result is multiplied by `100`, so pick Grafana Unit **Percent (0–100)**;
- `status_code` might be instrumented as `code` or `http_response_status_code` in other systems;
- Confirm both expressions measure the exact same population;
- When the denominator equals zero, never fabricate a “healthy” `0%`;
- When Multi-value/All combines services, the result is weighted by request volume, not an unweighted mean of per-service percentages.

**Review conclusion:** To keep the old query, rename the title to “HTTP 5xx requests/s”; to keep the ratio title, update the query and verify dashboard consumers agree. Owners must confirm definition changes before operational use.

### 8.2. Case 2 – p95 After Histogram Changes

Panel uses a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

If the app migrates to **native histograms** and stops emitting `_bucket` per the old schema, the query can return No data or errors. Update the query for the new histogram format rather than only swapping datasource UIDs or titles.

Review points:

1. Are classic `_bucket` series still emitted, or did it switch to native?
2. Is the query computing p95 per service, per route, or across everything?
3. `_seconds` returns seconds; do panel `ms` displays/thresholds align?
4. Do histogram buckets/sampling offer sufficient resolution for tail latency?
5. Do time range/step/`$__rate_interval` provide enough samples matching scrape intervals?

**Review conclusion:** Document verified histogram type, source, and units. Never accept “the curve looks like yesterday” as proof.

### 8.3. Case 3 – CPU Usage and Quota

Suppose the query is:

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="checkout"
  }[5m])
)
```

It measures approximate **CPU cores used per pod** across selected series (requiring exact container/label filters per cAdvisor/instrumentation). If the dashboard title reads “CPU quota utilization (%)”, the query lacks the quota/limit denominator, ignores pods without limits, and may include special containers or duplicate series.

**Review conclusion:** Confirm whether the panel asks for **cores** or **% of limit**. Never set Unit to Percent unless the expression computes a ratio.

### 8.4. Case 4 – Freshness and No Data

A wallboard has an `up` Stat yet lacks freshness checks. With Prometheus, sample age can be checked:

```promql
time() - timestamp(up{job="checkout"})
```

This example returns sample age at query evaluation time for series still present. **If a target disappears completely and series turn stale**, results may vanish; do not assume the query will endlessly tick upward. Dedicated logic/alerts are needed for missing series, failing exporters, `up=0`, and datasource query errors.

Critical dashboards should distinguish:

| Case | Valid Interpretation |
|---|---|
| HTTP 5xx strictly 0 with positive traffic | Zero 5xx requests recorded in measured set |
| Requests equal 0 | Zero traffic in measured set, insufficient to declare service healthy |
| No series | No data/missing telemetry, investigate |
| Query error/timeout | Status unverifiable |
| Stale samples | Telemetry not fresh enough for decisions |

## 9. Logs and Traces Review Examples During Reuse

### 9.1. Loki: Labels and Log Structure Changed

A dashboard cloned from `checkout` to `payment` contains LogQL:

```logql
{service_name="checkout", environment="production"}
  |= "timeout"
```

Renaming only the title to “Payment Errors” without updating the selector leaves the dashboard showing `checkout` logs. If the app adopts structured logging, `level` may live inside a JSON field instead of raw text or stream labels.

Checks:

1. Do stream label names/values match the new service?
2. Does the query search raw lines, parsed JSON fields, or rates/counts?
3. Are “log errors” defined as log entries or HTTP requests?
4. Does ingestion sampling/dropping discard some logs?
5. Are trace IDs present in logs to link to Tempo?
6. Does the log panel expose sensitive data or unreviewed new fields?

Line-counting query:

```logql
sum(
  count_over_time(
    {service_name="payment", environment="production"}
      |= "timeout" [5m]
  )
)
```

This returns **log entries** containing `timeout` over 5 minutes; never rename it “Timed-out requests” unless a 1:1 mapping is proven.

### 9.2. Tempo: Have Trace Searches and Links Changed?

Example TraceQL condition:

```traceql
{ resource.service.name = "checkout" }
```

This finds traces with matching spans/resources, **without proving traces failed or ran slow**. When a service is renamed, resource attributes can change and dashboards/links need updates.

Checks:

- Are trace datasource UID/tenant/retention still accurate?
- Are resource/service names, span attributes, and TraceQL semantics still valid?
- Does log `trace_id` link to the right Tempo datasource?
- Is the metrics-to-traces time range wide enough for ingest delay/clock skew?
- Do viewers hold permission to open traces and related span details?
- If Service Graph/Node Graph uses metrics-generator/graph processor, is that dependency still working?

### 9.3. Three-Signal Links Must Be Tested Like a Real User

A review can pick a scenario with live data:

1. Open the HTTP 5xx Time series from Prometheus;
2. Pick the exact `service`/`environment` and time range;
3. Follow the data link to Loki;
4. Pick a log with a valid trace ID (if logged by the app);
5. Open the Tempo trace by ID and inspect spans;
6. Return to the dashboard via URL/bookmark;
7. Record PASS/FAIL for each step.

Do not test solely as Admin; test with the **viewer/on-call role**. Links can work for Admins while failing for responders missing datasource permissions.

## 10. Evidence of a Satisfactory Review

### 10.1. Live-Run Checklist

| Check Group | Evidence to Store | Pass Condition |
|---|---|---|
| Purpose | Link to user journey, incident/runbook | Still answers defined question |
| Ownership | Confirmed team/DRI/backup | Accountable owner exists |
| Queries | Queries and sample results/Inspector | Right metrics, labels, units |
| Scope | Tested service/env/cluster Multi-value/All | No mixed tenants, no dropped population |
| Freshness | Timestamps, ingestion/scrape checks | Data fresh enough or clearly alerted |
| No data/error | Tested missing stream/source | Never masked as healthy |
| Presentation | Screenshots, viewport, field config | Titles, axes, legends, thresholds right |
| Links | Tested metrics → logs → traces | Right datasource/tenant/time/context |
| Permissions | Authorized role tested | No PII leaks or excessive access |
| Dependencies | List of UIDs/alerts/library/playlists | No active consumers overlooked |
| Performance | Query duration, response size | Acceptable per internal criteria |
| Governance | Date, reviewer, decision, ticket | Fully traceable |

### 10.2. Sample Review Record

```text
Dashboard UID: checkout-sli-prod
Version / commit: <fill deployed version>
Review date: 2026-12-08
Reviewer: <executor>
Owner decision: Active / Fix required / Deprecate candidate
Scope tested: production, checkout, Last 1h, Last 24h
Query semantics: PASS / FAIL + evidence
Datasource and freshness: PASS / FAIL + evidence
Variables and transformations: PASS / FAIL
Links metrics -> logs -> traces: PASS / FAIL
Viewer permissions: PASS / FAIL
Usage / dependencies: record verified sources and limits
Risks and issues: <ticket or description>
Approved by: <authorized approver>
Next review due: <date>
```

Never leave placeholder strings like `<executor>` in real records. The lesson provides only a **recording template**, not proof a review occurred.

### 10.3. PASS Is Different from “Seeing No Errors”

A dashboard review passes when the reviewer **actively tests** multiple scopes and logs evidence. Zero user complaints does not prove a panel is accurate; a query may silently miss a new service, or missing traffic may make 5xx ratios look artificially low.

## 11. Using Usage Data to Prioritize, Not Decide Mechanically

### 11.1. Useful Usage Signals

Depending on version/edition/configuration and admin rights, an organization **may** collect:

- Last dashboard access time, view counts over periods;
- Dashboards in favorites/bookmarks;
- Dashboard links and references in runbooks/tickets;
- Dashboards included in playlists/kiosk/NOC;
- Direct feedback from on-call and dependent teams;
- Edit history, issues, pull requests, and incident annotations;
- Alert links or docs pointing to the dashboard.

Never assume Grafana provides full usage analytics out of the box across every edition/version. When UI stats are absent, use approved logging/telemetry or owner surveys; avoid collecting PII contrary to policy just to count viewers.

### 11.2. Low Views Do Not Mean Unimportant

A dashboard used for **rare disasters** may sit unopened for six months yet remain vital. Conversely, a wallboard left running on a TV all day generates high request/view counts without indicating anyone **actually** uses it for decisions.

Usage evaluation must combine:

1. Purpose/criticality;
2. Confirmed real users;
3. References in alerts/runbooks/incident processes;
4. Access data (if reliable);
5. Query and security health;
6. Whether a better replacement exists.

### 11.3. Usage vs. Criticality Matrix

| | High Criticality | Low Criticality |
|---|---|---|
| **High Usage** | Prioritize reviews, operations, and dependency protection | Consider optimizing/merging if duplicated |
| **Low Usage** | Keep if essential scenario exists; confirm with on-call | Review/deprecate candidate if replacement exists |

Never use this matrix as an automated deletion algorithm. It is a tool to **prioritize questions for owners**.

## 12. When Must a Dashboard Be Flagged for Immediate Re-Review?

Outside periodic schedules, a dashboard must enter **Review required** whenever any of these key signals appear:

| Signal | Example | Action |
|---|---|---|
| Owner missing | Team renamed or DRI left org | Find new owner and confirm handover |
| Query No data | Metric renamed | Check telemetry, do not default to retire |
| Flawed SLI semantics | Error rate labeled as error ratio | Flag risk, fix before continued use |
| Datasource moved | Production Prometheus changed UID/tenant | Review queries, links, and permissions |
| SLO changed | 5xx objective shifted from 1% to another threshold | Review thresholds, labels, runbooks |
| Permissions changed | Logs moved to different tenant | Check viewer access |
| Broken link | Tempo trace panel uses old datasource | Fix UID and context |
| New canonical dashboard exists | “Checkout v2” verified | Plan deprecation of old copy |
| Duplicate dashboards | 4 copies compute same p95 differently | Pick canonical source, align or merge |
| Grafana version changed | Plugin/visualization incompatible | Test version and import/provisioning |
| Incident revealed confusion | Stat maps No data to 0 | Fix semantics/thresholds/No data immediately |
| Sensitive data exposed | Logs contain tokens/customer IDs | Restrict access, execute security remediation |

### 12.1. Serious Bugs Require “Untrusting” Before Deleting

If a critical SLI panel computes wrong numbers, **warn users that the dashboard is untrustworthy** until fixed. Still, that does not mean deleting it immediately: deletion can destroy evidence and break on-call workflows. Choose appropriate measures:

- Add a clear warning in description/banner/text panel where possible;
- Temporarily remove from wallboards/playlists if wrong numbers pose risk;
- Point to the accurate source dashboard/alert;
- Open a priority incident or ticket;
- Fix and verify before returning to Active.

If sensitive information is leaking, apply emergency access control and data remediation per policy.

## 13. Defining Retirement Conditions

### 13.1. Valid Reasons to Propose Retirement

A dashboard becomes a retirement candidate when:

1. **No remaining purpose:** service decommissioned, business flow no longer exists;
2. **Verified replacement exists:** answers the same questions with better queries and links;
3. **Risky duplication:** multiple copies perform the same function with conflicting SLI definitions;
4. **No meaningful sources remain:** telemetry/data sources sunsetted per roadmap with no reason to keep an operational board;
5. **Ownerless after formal handover attempts:** decide whether to retain under a new owner or archive;
6. **Scope ended:** temporary incident dashboard finished postmortem and archived as evidence;
7. **Maintenance cost outweighs value:** after owner and consumers evaluate, equivalent alternatives exist;
8. **Irremediable security risk or error:** per authorized risk assessment and decision.

**Having “a reason” is not enough to delete.** Verify dependencies, consumers, archival requirements, and migration paths.

### 13.2. Never Retire Solely Because of These Signals

| Signal | Why Insufficient? | What to Do First? |
|---|---|---|
| Unopened for 90 days | Rare-incident response dashboards can be critical | Ask owner/on-call and check runbooks/alerts |
| No data for a week | Ingestion or traffic may be down | Check data sources, labels, retention |
| Outdated Grafana UI | Layout can be updated or version upgraded | Try fixing/migrating rather than deleting |
| Wrong dashboard name | Does not mean queries are useless | Update title/description, keep UID |
| Similar-looking dashboard exists | May differ in SLI/tenant/time range | Compare queries and audience |
| Owner left company | Needs handover, not abandoning business need | Assign a new owner |
| Plugin deprecation warning | Visualization can be migrated | Plan update, verify compatibility |
| Slow panel | Queries can be optimized | Measure and cut cardinality instead of losing on-call view |

### 13.3. Retirement Decision Checklist

A retirement proposal should satisfy **confirmed conditions**:

- [ ] Owner/authorized team confirmed purpose ended or replacement exists;
- [ ] Affected users/on-call identified and consulted;
- [ ] Queries/SLIs worth keeping have replacements or are no longer needed;
- [ ] No critical alert rules, library-panel dependencies, playlists, runbooks, or links remain unmigrated;
- [ ] Access permissions and history/snapshot archival assessed;
- [ ] Plans exist for dashboard UID, old links, folders, and repos/provisioning;
- [ ] Sunset date, announcement, and rollback path established;
- [ ] Designated person verifies removal after the notice window.

If a key condition is unmet, **do not delete yet**. Keep Deprecated with replacement link and tracking ticket.

### 13.4. Keep / Fix / Merge / Retire Decision Table

| Assessment Outcome | Decision | Example |
|---|---|---|
| Accurate, active users, has owner | **Keep / Active** | Checkout SLI dashboard used on call |
| Valuable yet flawed queries/permissions | **Fix / Review required** | p95 uses old metric, needs migration |
| Two dashboards share question/definition | **Merge / Consolidate** | Duplicate `payment 2` and `payment overview` |
| Canonical replacement active and dependencies moved | **Deprecate → Archive/Retire** | Checkout v1 replaced by Checkout v2 |
| Service stopped yet postmortem data needed | **Archive** | Incident/system migration dashboard |
| Sensitive data leaking | **Restrict immediately + investigate** | Raw logs exposing tokens on wallboard |

Do not use `Retire` as a substitute for handling data leaks: security remediation may be needed immediately even while retaining the dashboard for forensics.

## 14. Phased Safe Retirement Workflow

### 14.1. Phase 1 – Initiate Decision

Owner opens a ticket with:

- Dashboard UID/title/folder;
- Reason for retiring/archiving;
- Affected users and on-call workflows;
- Replacement dashboard (if any) with exact UID/URL;
- Status of queries/SLIs to preserve;
- List of alerts/library panels/playlists/links;
- Deletion risks and retention rules;
- Approver and target date.

Never write just “old dashboard should be deleted” without evidence.

### 14.2. Phase 2 – Check Dependencies

Commonly overlooked places:

1. `dashboardUid` / `panelId` in alert links/annotations/runbooks;
2. Library panels shared with other dashboards;
3. Playlists running on NOC/wallboards;
4. Data links from other dashboards, table cells, log derived fields;
5. Bookmarks and URLs in tickets/chats/incident playbooks;
6. External links from portals/documentation;
7. Snapshots/exports used for reporting;
8. Provisioning repositories and multi-environment deployments.

**Important:** Never equate **Grafana alert rules** with **panels**. In Grafana Alerting, deleting a dashboard/panel does not necessarily delete alert rules; alert rules can exist independently or carry linked metadata. Conversely, alert links/annotations pointing to dashboards/panels can break. Inspect every real rule and link rather than guessing “deleting a dashboard deletes/keeps all alerts”.

### 14.3. Phase 3 – Prepare Replacement

If a new dashboard exists:

1. Confirm it answers **the same operational questions** or approved scope;
2. Compare 5xx/p95/traffic queries against the old version over the same time range;
3. Test variables, No data, permissions, deep links, and source UIDs;
4. Update related alerts/runbooks/playlists;
5. Clearly state any non-equivalent features;
6. Have an on-call responder confirm the new version works for incidents.

Do not compare screenshots alone. Two identical-looking curves can be computed from **two different traffic populations** or different rolling windows.

### 14.4. Phase 4 – Label Deprecated and Notify

Place a visible banner inside the old dashboard:

> **This dashboard is scheduled for retirement.** Please switch to “Checkout – SLI v2” via the link in the description. Runbook/NOC links will be updated before the sunset date. If this is essential to your team's on-call shift, notify the owner via the published contact channel.

Depending on Grafana version and conventions, use a Text panel, description, `deprecated` tag, separate folder, or catalog notice. A tag is only a process marker; it does not auto-redirect or execute deletions.

Notice windows might be 7/14/30 days depending on criticality, policy, and user needs; these are **examples**, not universal SLAs.

### 14.5. Phase 5 – Archive and Back Up

Before deletion:

- Export dashboard JSON from the compatible version or retain definitions in Git;
- Record UID, revision/commit, datasource UID dependencies, owner, and timestamp;
- Save review evidence and permitted screenshots/incident context;
- Store per retention/security policy without keeping unauthorized secrets or PII;
- Define restoration steps and test in an appropriate environment;
- Mark clearly as **an archive no longer guaranteed against live data**.

Dashboard JSON backups **do not store** Prometheus metrics, Loki logs, or Tempo traces; backends have their own retention. Never promise incident data recovery solely from dashboard exports.

### 14.6. Phase 6 – Remove from Operational Flows

Depending on deployment method:

- **UI-managed dashboard:** remove/hide/delete per Grafana permissions and mechanisms;
- **Provisioned dashboard:** update provisioning source and check how the system handles deletion/orphans per provider settings/version;
- **Dashboard in playlists:** remove old dashboard and test live playback;
- **Library panels:** never delete shared components still referenced by other dashboards;
- **Links/runbooks:** update target UIDs/links and test;
- **Permissions:** revoke unneeded access/data groups per policy.

Never delete JSON from Git assuming the dashboard vanishes from Grafana: behavior depends on provisioning providers and delete settings. Nor should you delete in UI when file provisioning will recreate or overwrite on the next deploy.

### 14.7. Phase 7 – Post-Retirement Verification

Verify:

- Old dashboard is off on-call/NOC paths if scheduled for removal;
- Links from alerts/runbooks/playlists reach the valid new version;
- Viewers/on-call genuinely have access to the replacement dashboard;
- No shared library panels were deleted by mistake;
- Archive copy is retrievable per policy;
- Owner, ticket, rationale, and completion date recorded;
- Rollback procedure ready if an unmigrated critical consumer surfaces.

### 14.8. Retirement Decision Diagram

```mermaid
flowchart TD
    A[Propose retiring dashboard]
    B{Confirmed owner and reason?}
    C[Move to Review required / find owner]
    D{Users, alerts, links still depend?}
    E[Migrate dependencies and test]
    F{Replacement exists or purpose ended?}
    G[Keep / fix / design new copy]
    H[Announce Deprecated]
    I[Export/Archive + check retention]
    J[Retire via deploy workflow]
    K[Check links, permissions, and rollback]
    A --> B
    B -->|Not yet| C
    B -->|Yes| D
    D -->|Yes| E --> F
    D -->|No| F
    F -->|Not yet| G
    F -->|Yes| H --> I --> J --> K
```

## 15. Distinguishing Edit, Rename, Consolidate, Archive, and Delete

| Real Need | Least Disruptive Action | What to Verify |
|---|---|---|
| Unclear title, data still accurate | **Rename/Update** | Keep UID when purpose stays identical |
| Metric or label changed | **Repair/Migrate** | SLIs and data links accurate after fix |
| Two copies serve the same purpose | **Consolidate** | Audience, queries, variables, links |
| Dashboard serves rare incidents | **Keep + scheduled review** | Criticality does not equal view count |
| Satisfactory replacement exists | **Deprecate then archive/retire** | Owner, consumers, dependencies migrated |
| Postmortem report needs traceability | **Archive** | Retention, permissions, provenance |
| Service stopped with zero dependencies | **Approved Retire/Delete** | Backups, links, rollback |
| Sensitive data exposure discovered | **Urgently restrict/remediate** | Comply with security policy |

### 15.1. Archiving Does Not Preserve Historical Data

An exported dashboard JSON saves query definitions, variables, and visualizations, yet **does not store historical Prometheus, Loki, or Tempo data**. Once backend retention expires, an archived dashboard may fail to reconstruct an incident even though the JSON file remains intact.

For postmortems, store evidence per policy: timestamped screenshots with timezone, scope, and source; aggregated figures with provenance and archival approval. Never export raw sensitive logs/traces outside authorized boundaries just in case data expires.

### 15.2. When Should You Keep the UID?

When only renaming titles, fixing queries to restore the same SLI, changing layouts, or moving folders, consider **keeping the UID** so bookmarks and runbook links stay intact. If turning “Checkout SLI” into “Payment Capacity” with an entirely different purpose/audience, consider a **new UID** while retiring the old UID through deprecation.

UID is the identifier used in URLs and references; human-readable name slugs should not be the sole key. When migrating to a new UID, inspect and update links in alerts, runbooks, playlists, and external docs.

### 15.3. Consolidation Must Preserve Semantics

Before merging two dashboards, compare service/environment/tenant, 5xx definitions, histogram p95, units, thresholds, time ranges, variables, links, permissions, and audiences. Two dashboards serving **readers making different decisions** may belong side by side while sharing recording rules/SLI definitions.

## 16. Dashboard-as-Code and Provisioned Changes

### 16.1. Where Is the Source of Truth?

For dashboards managed via Git/provisioning, owners must know:

1. Which repository or system holds dashboard definitions;
2. Pull request reviewers;
3. JSON export/import mechanism per Grafana version;
4. Per-environment datasource UID mappings;
5. Release, rollback, and backup workflows;
6. Related library panels, alert rules, and playlists;
7. Relationship between UI edits and provisioned versions.

Never assume direct Grafana UI edits persist permanently. When provisioning runs again, dashboards may be updated/overwritten from config sources depending on provider/version/settings.

### 16.2. Pull Request Review Checklist

| Field / Component | Question to Answer |
|---|---|
| `uid` | Does it break existing URLs and references? |
| `title`, `description`, `tags` | Are purpose and owner still clear? |
| `datasource.uid` | Does it point to the environment's right source/tenant? |
| `targets` | Do PromQL/LogQL/TraceQL have right semantics? |
| `templating` | Do All/Multi-value change scope unintentionally? |
| `fieldConfig` | Do units/thresholds/value mappings match raw queries? |
| `transformations` | Do join/group/reduce drop labels or skew values? |
| `links` / data links | Do Explore/Loki/Tempo/Runbooks still work? |
| `panels` / library references | Does it affect other reusing dashboards? |
| Alert associations | Does it break alert dashboard/panel links? |

Never approve solely from screenshots. Identical-looking charts can arise from different datasets, time windows, or denominators.

### 16.3. Managing Changes per Environment

A dashboard imported from staging may still point to staging datasource UIDs in production if not mapped carefully. Test datasource UID, tenant, labels, permissions, and query states in the target environment.

When copying a dashboard from service A to service B, check every `service` selector, title, threshold, and link—not just a single variable. Include relevant reviewers on telemetry schema changes.

## 17. Turning Review Schedules into Trackable Work

### 17.1. Each Review Cycle Needs Inputs and Outputs

**Inputs:** UID, owner, purpose, data sources, review date, triggers/issues, deployed version. **Execution:** seven-layer test from Section 7. **Outputs:** PASS/FIX/DEPRECATE, evidence, approver, ticket, and next review date.

Schedules can be reminded by calendars, issue trackers, or organizational workflows. Never treat writing “review monthly” in a description as proof that reviews happen automatically.

### 17.2. Reference Governance Metrics

| Metric | How to Define | Pitfall to Avoid |
|---|---|---|
| Dashboards with confirmed owner | Dashboards with real DRI/team / total active scope | Counting names of departed staff |
| On-time reviews | Completed before due date / total due | Pushing back due dates to look good |
| Overdue dashboards | Active dashboards unreviewed past due | Mixing archived with active |
| Reviews catching semantic bugs | Bugs logged and remediated | Zero logged bugs does not prove 0 bugs |
| Unfinished deprecations | Dashboards stuck past transition deadline | Missing dependency inventory |
| Drilldown PASS | Links tested with viewer role | Testing only as admin |
| Runbook/SLI coverage | Critical workflows with valid dashboards | Many dashboards do not equal sufficient coverage |

State denominators and measurement methods clearly. Avoid turning overdue KPIs into an incentive to **delete critical dashboards** rather than addressing real risks.

### 17.3. Automation Assists, Never Replaces Approval

Automation can detect missing owner metadata in catalogs, duplicate UIDs, overdue review dates, invalid datasource UIDs, threshold-editing PRs lacking reviewers, or broken-link patterns. However, automation struggles to judge “does this dashboard still serve a rare incident?” or “is retirement safe?”. Owners and consumers must verify.

### 17.4. Event-Driven Review in Pipelines

```text
Application metric schema change
    -> List affected dashboards
    -> Notify owners and maintainers
    -> Open PR updating queries/units/labels
    -> Reconcile SLIs in staging
    -> Viewer/on-call confirms navigation
    -> Deploy and monitor
    -> Save review evidence, update next review
```

If a change has already broken a live on-call panel, handle it at incident urgency instead of waiting for the monthly schedule.

## 18. Case Study: Three Overlapping Checkout Dashboards

### 18.1. Hypothetical Context

| Dashboard | Illustrative UID | Owner | Current State |
|---|---|---|---|
| Checkout Legacy | `checkout-legacy` | Former team member who left | Old p95 histogram, wrong 5xx label |
| Checkout SLI v2 | `checkout-sli-v2` | Checkout Reliability | Verified SLIs and links |
| Checkout NOC | `checkout-noc` | Platform SRE | Copied v1 panels, No data mapped to 0 |

Legacy is rarely opened yet still linked in runbooks. NOC stays open 24/7 on TVs yet computes flawed semantics. SLI v2 has accurate queries, though lacks a TV-friendly layout.

### 18.2. Assigning Accountability

- Checkout Reliability confirms 5xx, p95, threshold formulas, and user goals;
- Platform SRE owns layout, kiosk/playlist setup, and NOC freshness checks;
- Technical maintainer edits queries/JSON and tests;
- Service/Data source owners confirm telemetry, datasources, and auth;
- Incident/on-call consumers test the new dashboard in the exact viewer role.

### 18.3. Safe-Order Decisions

1. Immediately announce that Legacy/NOC panels miscalculate or treat No data as `0`;
2. Reconcile v2 against the SLI source of truth;
3. Reuse v2 SLI definitions to build/fix the NOC view;
4. Update links from runbooks/alerts/playlists;
5. Verify viewer rights and metric freshness;
6. Mark Legacy Deprecated with a link to v2;
7. Archive the old copy per policy and retire once conditions are met;
8. Record owners and review schedules for v2/NOC.

### 18.4. Lifecycle Conclusions

| Dashboard | Decision | When Complete? |
|---|---|---|
| Legacy | Deprecated → Archived/Retired | References migrated, consumers notified, evidence saved |
| SLI v2 | Active | Owner accepted, queries/links PASS, review schedule set |
| NOC | Fix → Active | Same SLIs, accurate No data/freshness, kiosk tested |

**Lesson:** High-view dashboards can still be untrustworthy; low-view dashboards can still be vital assets. Decide based on **utility, correctness, ownership, and dependencies**.

## 19. Adoptable Templates

### 19.1. Dashboard Ownership Card

```text
Dashboard title:
Dashboard UID:
Folder / URL:
Purpose / Audience:
Criticality:
Owner team / DRI:
Backup contact / escalation:
Technical maintainer:
Service / SLI authority:
Data source owner(s):
Datasource UIDs / tenants:
Related alerts / runbooks / library panels / playlists:
Provisioning source / commit:
Last review date:
Next review date:
Review evidence:
Lifecycle status:
Replacement UID / URL (if deprecated):
Retention / archive rule:
```

### 19.2. Review Ticket

```text
Subject: Review dashboard <UID> - <date>
Reason: Scheduled / Incident / Schema change / Handover
Owner and reviewer:
Dashboard deployed revision:
Scope and time range:
Checks:
  [ ] Query semantics and units
  [ ] Data source and freshness
  [ ] Variables, All/Multi-value, transformations
  [ ] Prometheus -> Loki -> Tempo drilldown
  [ ] Viewer-only permissions
  [ ] Alerts/library/playlist/runbook references
  [ ] Performance, provisioning and rollback
Outcome: PASS / FIX REQUIRED / DEPRECATE CANDIDATE
Evidence and issues:
Approver:
Next review due:
```

### 19.3. Retirement Decision

```text
Dashboard UID / current owner:
Retirement reason and evidence:
Replacement UID / URL (if any):
Affected users / criticality:
Dependencies inventory: DONE / NOT DONE
Alert, runbook, playlist and library checks:
Viewer test of replacement: PASS / FAIL
Announcement and transition date:
Approved archive/backup location:
Retention/privacy review:
Approver:
Removal procedure:
Rollback procedure and owner:
Post-removal verification / date:
```

These templates are **governance documentation models**, not Grafana API schemas or promises that a review occurred. Real records must be populated with verifiable data without leaving placeholders.

## 20. Common Governance Mistakes

| Mistake | Harm | Prevention |
|---|---|---|
| “Creator = owner forever” | Ownerless once creator moves teams | Confirm team owner, DRI, and backup |
| Listing only a team name without contact | Nobody knows who to page when panel breaks | Clear contact channel and escalation |
| Reviewing every dashboard weekly | Wastes effort without prioritizing risk | Cadence per criticality and triggers |
| Waiting for quarterly review when metrics change | Dashboard broken on call | Event-driven review right on schema change |
| Deleting due to low views | Loses rare-incident response dashboard | Consider criticality and references |
| Retiring due to No data | Telemetry might simply be broken | Diagnose datasources, labels, retention |
| Editing title without editing query | Undetected SLI errors | Check title–query–unit alignment |
| Changing unit to `%` to “look nice” | Turns CPU cores into fake percentages | Verify formula and denominator |
| Testing only as admin | On-call cannot open Loki/Tempo | Test viewer role and tenant |
| Deleting JSON in repo and assuming deleted in Grafana | Provisioning may retain/recreate dashboard | Verify provider settings and deployment |
| Deleting in UI when Git is source of truth | Dashboard reappears | Apply changes via official pipeline |
| Changing UID on every rename | Breaks bookmarks and alert links | Keep UID when purpose unchanged |
| Deleting shared library panel | Breaks other dashboards | Check dependency references |
| Deleting dashboard assuming alerts get cleaned up | Alert rules/links may be independent | Check rules and dashboard/panel associations |
| Keeping archive yet forgetting data retention | Cannot reconstruct incident | Save evidence per policy |
| Marking `reviewed` in catalog only | Lacks test evidence | Review logs, query evidence, approver |
| Relying on tags to grant/restrict permissions | Out-of-scope data access | Enforce real backend/Grafana permissions |
| Hiding No data with value mapping `0` | Misleads service as healthy | Label Unknown/Stale/No data |
| Failing to announce replacement | Users keep trusting broken copy | Clear Deprecated notice and link |
| Retiring to lower “overdue review” KPIs | Loses needed assets | KPI with denominator and risk challenge |

## 21. Acceptance Checklist for Reused Dashboards

### 21.1. Ownership and Context

- [ ] Dashboard has clear UID/title/folder.
- [ ] Purpose, audience, and environment are accurately described.
- [ ] Team owner, DRI, and backup are confirmed.
- [ ] Technical maintainer and datasource owners have reachable contacts.
- [ ] Criticality is defined with rationale.
- [ ] Next review date and event-driven triggers are recorded.

### 21.2. Accuracy and Investigation

- [ ] Metric queries use right counter/rate/ratio/p95 and units.
- [ ] Source labels and population are accurate.
- [ ] Single/Multi-value/All variables behave as intended.
- [ ] Transformations, overrides, and thresholds do not distort meaning.
- [ ] No data/zero traffic/stale/error states are distinguished.
- [ ] Data links open the right Prometheus/Loki/Tempo context.
- [ ] If trace/log sampling applies, limitations are explained.
- [ ] Time range and query freshness meet goals.

### 21.3. Operations, Security, and Lifecycle

- [ ] Viewers/on-call have permissions to view required datasources.
- [ ] No credentials/PII exposed in queries, titles, exports, or links.
- [ ] Alert rules and associations have been inspected.
- [ ] Library panels, playlists, NOC screens, and runbooks are documented.
- [ ] Provisioning source and rollback path are clear.
- [ ] Replacement dashboard (if any) has been tested.
- [ ] Review evidence and approver are saved.
- [ ] Next review date and Keep/Fix/Deprecate/Retire decision are recorded.

## 22. Hands-On Exercise: Defining Ownership, Review Schedule, and Retirement Decisions

### 22.1. Scenario

An organization has six Grafana dashboards. The following data is **strictly a hypothetical exercise**:

| Dashboard | Current Owner | Last Review | Symptoms |
|---|---|---|---|
| Checkout SLI | Checkout Reliability | 5 weeks ago | Used in production on-call; `status` metric changed after deploy |
| Payment Errors | Former team dissolved | Unknown | No data, no review ticket |
| NOC Overview | Platform SRE | 2 months ago | 24/7 TV; No data displays green |
| Kubernetes Capacity | Platform SRE | 4 months ago | Cluster labels changed |
| Incident 2025-07 | Incident Management | Over 1 year | Postmortem complete, has runbook link |
| Checkout v1 | Creator left company | Over 1 year | Checkout v2 exists, yet playlists still use v1 |

Goal: never decide deletion by intuition; verify **accountable owners, data, dependencies, and transition conditions**.

### Part A – Inventory and Assignment

1. Create a list of UIDs/titles/folders/URLs for the six dashboards from the hypothetical data (assign illustrative UIDs if unspecified).
2. Fill purpose, audience, criticality, and owners into ownership cards.
3. Distinguish owner, technical maintainer, SLI owner, and datasource owner.
4. For Payment Errors and Checkout v1, describe the workflow to locate/assign new owners.
5. Designate backup/escalation contacts for critical dashboards.
6. Build a RACI for updating an SLI query and retiring the Checkout dashboard.

### Part B – Scheduling

7. Classify Critical, Operational, and Reference/Temporary with rationale.
8. Propose a cadence per tier (e.g., monthly/quarterly/post-postmortem).
9. Record next review anchored to a verified completed review.
10. Identify dashboards requiring **immediate event-driven review** instead of waiting on the schedule.
11. Draft a review ticket template with owner, due date, checklist, and evidence.

### Part C – Query and Navigation Audit

12. For Checkout SLI, identify what the `status` label changed to in the scenario; describe how to find and update the query after verification.
13. For NOC, describe a test distinguishing `No data` from an error value of `0`.
14. For Kubernetes Capacity, select how to verify new `cluster` labels and Multi-value/All.
15. Check datasource UIDs/tenants and Grafana viewer permissions.
16. Test the Prometheus metric → Loki logs → Tempo trace flow for one service and time range.
17. Record PASS/FAIL and suitable screenshots/metrics/query evidence.
18. Propose title/unit/description fixes if queries still run yet semantics are wrong.

### Part D – Keep/Fix/Merge/Archive/Retire Decisions

19. For Checkout SLI: define the metric label remediation plan, deadline, and owner.
20. For Payment Errors: why is No data **insufficient** to retire?
21. For NOC: what makes fixing it urgent despite high view counts?
22. For Incident 2025-07: evaluate archiving against evidence and runbook requirements.
23. For Checkout v1: list references needing migration to v2.
24. Draft a Deprecated → Archive/Retire proposal for Checkout v1 with approver.
25. Identify conditions blocking deletion of v1, such as unmigrated playlists or alert links.

### Part E – Simulating Handover and Retirement

26. Write a deprecation banner containing the old UID and new URL.
27. Write a checklist to test the replacement with the exact viewer role.
28. Document how to export/back up the dashboard definition and store it per policy.
29. Describe changes in the provisioning repository without deleting files carelessly.
30. Prepare a rollback plan if v2 exhibits faults during an on-call shift.
31. Verify links from runbooks/playlists/NOC screens after switching.
32. Fill “final verification date, owner, evidence” in the retirement record.

### Part F – Report

33. Present a final decision table for the six dashboards.
34. Distinguish faults caused by missing owners from faults caused by missing data or wrong metrics.
35. Propose one governance KPI with an explicit denominator.
36. Point out one danger of optimizing purely for “low-view” dashboard counts.
37. Explain why dashboards should not be auto-deleted based on creation date or last-view date.
38. Record open questions lacking evidence and next actions.

### 22.2. Guiding Answers

| Dashboard | Likely Right Handling | Key Condition |
|---|---|---|
| Checkout SLI | **Fix then Active** | Update `status` label and re-verify 5xx/p95 |
| Payment Errors | **Review required / assign owner** | Diagnose No data root cause and verify business utility |
| NOC Overview | **Fix urgently** | Stop displaying No data as healthy, add freshness |
| Kubernetes Capacity | **Review and repair** | New `cluster` labels, links, variables |
| Incident 2025-07 | **Archive candidate** | Ensure runbooks/evidence and retention |
| Checkout v1 | **Deprecated → Retire candidate** | Playlists, alerts, links, and viewers migrated to v2 |

These are **conditional answers**, not deletion commands. If the exercise adds different details, decisions may change.

## 23. Exercise Evaluation Rubric

| Competency | Points | Criterion |
|---|---:|---|
| Defining ownership/DRI/backup and RACI | 15 | Does not confuse owner with creator or Editor |
| Inventory and dependency records | 15 | UID, scope, datasources, alerts, links, runbooks |
| Review schedule and triggers | 15 | Criticality, due dates, and event-driven reviews |
| Query/SLI/No data reliability | 20 | Distinguishes wrong metric, zero, stale, missing |
| Usage/retirement assessment | 15 | Does not delete for low views; justifies Keep/Fix/Retire |
| Deprecation/backup/migration/rollback plan | 15 | Full viewer tests and dependencies covered |
| Security and evidence | 5 | Permissions, privacy, approved records |
| **Total** | **100** | Suggested pass 80 with zero skipped critical dependencies |

## 24. Self-Check Questions

1. Why is the dashboard creator not automatically the long-term owner?
2. How do dashboard owner, technical maintainer, and data source owner differ?
3. What situations do DRI and backup contacts cover?
4. Why should owner metadata tie to teams and explicit contacts?
5. How do A and R in RACI differ?
6. Why is Editor permission insufficient to approve SLO changes?
7. What minimum fields belong in a dashboard ownership card?
8. How do dashboard UID and dashboard title differ in role?
9. Why do critical dashboards need both scheduled reviews and event-driven triggers?
10. Name three changes that require reviewing a dashboard ahead of schedule.
11. Why can a query returning data still be semantically wrong?
12. How does `rate(http_requests_total[5m])` differ from a percentage error ratio?
13. Why might a threshold of `500` be wrong on a histogram p95 returning raw seconds?
14. Does a log-errors panel represent the count of failed HTTP requests?
15. When Service A is cloned to Service B, which labels/links must be reviewed?
16. Why is testing as admin insufficient to validate data links?
17. Why is No data insufficient to declare a dashboard unused?
18. Does a dashboard open 24/7 on a TV prove many people actively use it?
19. Why can rare-disaster dashboards remain critical despite low view counts?
20. What conditions prove an old dashboard has an adequate replacement?
21. Why must alert rules and panel links be checked before retiring?
22. What risk does deleting a shared library panel create?
23. Does deleting JSON from Git guarantee the dashboard disappears from Grafana?
24. Does exporting dashboard JSON preserve historical Prometheus/Loki/Tempo data?
25. Should you keep the old UID when only renaming a title? What about when completely changing purpose?
26. How does archiving differ from deleting?
27. Why should you never mark `reviewed` without evidence?
28. When an owner is missing, should you randomly assign someone just to retire the dashboard?
29. If PII leaks through a panel, what must happen before the next scheduled review?
30. After retiring, what steps must be verified so on-call shifts suffer zero disruption?

**Guiding answers:** (1) staff roles change; (2) decisions/technical edits/data backends; (3) leave/team transfers; (4) continuity and reachability; (5) A is accountable/approver, R executes; (6) technical permission differs from governance; (7) UID, purpose, owner, sources, criticality, review, links; (8) durable identifier vs. display name; (9) high risk, unexpected changes; (10) schema, SLO, datasource, owner, permissions; (11) units/aggregation/population may be wrong; (12) rate vs. percentage with denominator; (13) 500 ms = 0.5 s; (14) no; (15) service/environment/tenant/route/trace links; (16) viewers may lack permissions; (17) telemetry may be broken; (18) no, could be an unattended kiosk; (19) needed during rare emergencies; (20) same purpose/SLI/links and tested; (21) avoid broken links and false assumptions about alert lifecycles; (22) breaks multiple dashboards; (23) depends on provisioning settings; (24) no; (25) usually yes; when changing purpose consider a new UID; (26) preserving evidence vs. removing from use/deleting; (27) unsubstantiated; (28) no; (29) enforce permissions and remediate security immediately; (30) viewers, links, playlists, alerts, rollback, and records.

## 25. Key Takeaways

**Defining owners, review schedules, and retirement conditions** is the bedrock of trustworthy Grafana dashboard reuse. Every active operational dashboard needs **an owning team/DRI, technical maintainer, backup, purpose, criticality, and documented dependencies**. Review cadences must reflect risk; whenever metric schemas, datasources, SLOs, permissions, or teams change, trigger an event-driven review instead of waiting for the calendar.

Reviews must verify **query semantics, units, scope, variables, No data/staleness, data links, permissions, and provisioning**. Low view counts do not prove a dashboard is useless; No data does not prove a service is dead; active alert/dashboard links can turn deletion into an operational outage. When retiring, follow **confirm rationale → audit dependencies → test replacement → announce deprecation → archive/back up → remove from deployment → verify and keep rollback**. A dashboard is an operational asset carrying a contract with its users; ending its lifecycle is safe only when **no unmigrated dependencies remain**.