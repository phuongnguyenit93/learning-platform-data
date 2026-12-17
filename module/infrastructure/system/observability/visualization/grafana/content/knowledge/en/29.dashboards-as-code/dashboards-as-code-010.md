# Reviewing Changes to Queries, Variables, Layout, and Access Permissions

## Learning Objectives

After this lesson, learners will be able to:

- Explain why reviewing a **Grafana dashboard-as-code** change cannot stop at valid JSON syntax or pretty screenshots.
- Identify the blast radius of a pull request (PR): Prometheus/Loki/Tempo queries, dashboard variables, transformations, field options, layout, data links, data source bindings, permissions, and provisioning.
- Read key elements in dashboard definitions: `uid`, panel `id`, `targets`, `templating`, `gridPos`, field configurations, and data source references; distinguish schemas across versions.
- Compare PromQL/LogQL/TraceQL **semantics** before and after edits, including units, counters/gauges, rate windows, aggregation labels, histograms, time ranges, and tenant scope.
- Verify single-value, Multi-value, All, regex interpolation, and chained variables remain accurate without unexpectedly broadening queries.
- Assess changes to panel position/size, reading order, titles, units, colors/thresholds, axes, tooltips, legends, transformations, and investigation links.
- Distinguish changes impacting **actual access permissions** from merely hiding variables/columns or altering dashboard filters.
- Establish a controlled review workflow: risk classification, JSON/schema validation, readable diffs, query checks, previews, permission testing, and test matrices.
- Describe how Grafana provisioning/GitOps, data source UIDs, dashboard/folder UIDs, ownership, and rollbacks affect deployment.
- Write evidence-backed review comments specifying test coverage and approval or change-request conditions.

## 1. Why Is Reviewing Dashboards Software Engineering Review?

An observability Grafana dashboard guides incident-response decisions: who is impacted, whether latency breaches SLOs, which instance is failing, and which logs or traces to inspect. When dashboards are stored as JSON, Jsonnet, Grafonnet, Terraform, Kubernetes custom resources, or another version-controlled format, a tiny PR edit can have major operational consequences:

- Changing `rate(...[5m])` to `increase(...[5m])` while keeping requests/s units distorts displayed numbers.
- Dropping the `environment` label from a selector mixes staging and production in one panel.
- Changing `sum by (service, instance)` to `sum by (service)` hides a single misbehaving instance.
- Enabling Include All on `service` causes Loki queries to scan huge stream volumes.
- Hiding a sensitive field in a Table while the backend still permits reading it.
- Changing dashboard `uid` breaks runbooks, alert links, and bookmarks.
- Shrinking an SLO panel below the fold causes on-call responders to miss critical signals.

Every one of these edits **passes a JSON parser**. Code review must therefore verify **correctness, clarity, performance, and operational safety**.

### 1.1. Goals of a Review

Reviews answer four questions:

1. **Queries:** do the updated metrics still measure what the panel claims?
2. **Variables:** do user selections filter accurately and safely across single/multi/All modes?
3. **Layout:** can viewers still grasp trends, blast radius, and drill-down paths?
4. **Permissions:** what data can viewers access after the change, and which policy enforces it?

### 1.2. "Merge-Ready" Criteria

A strong PR does more than "work once"—it includes a change summary, rationale, impact, before/after examples, test evidence over the right scope, and a rollback plan. Untested aspects must be explicitly marked `NOT TESTED`, never assumed PASS.

## 2. From Dashboard UI to Git-Stored Definitions

In Grafana, dashboards can be saved/exported as JSON or other formats. In the traditional dashboard JSON model, common sections include:

| Field / Group | Role | Risk When Altered |
| --- | --- | --- |
| `uid` | Stable identifier used in URLs/APIs | Breaks links if changed unintentionally |
| `title`, `tags` | Discovery and identification | Misleading name or poor searchability |
| `panels` | Panels with queries, visualizations, configs | Alters metrics, clarity, or behavior |
| `panels[].id` | Panel identifier within dashboard | Panel-ID links or references can break |
| `panels[].targets` | Queries and Ref IDs | Metrics, scope, and performance change |
| `templating.list` | Dashboard variables | Choices and query interpolation change |
| `gridPos` | Position/size in classic grid layout | Reading order, overlaps, width |
| `fieldConfig` | Units, thresholds, overrides | Can distort interpretation |
| `transformations` | Join, filter, compute, rename fields | Can double-count or hide data |
| `links` and data links | Navigation across dashboards, Explore, logs/traces | Drops variables, wrong time range, scope leaks |
| `time`, `refresh` | Default range/refresh | Can smooth away spikes or overload backends |
| Data source refs | Connections to metrics/logs/traces sources | Points to wrong prod/staging/tenant |

These are typical fields, **not the sole schema for every Grafana version**. Newer dashboard models or generators use different structures. When reviewing, confirm **the source format in use and the rendered/exported output**.

### 2.1. Source Code Differs from Deployed Artifact

If a repo uses Jsonnet, Grafonnet, Terraform, or Helm, two representations exist:

- **Source**: code/templates edited by authors.
- **Rendered artifact**: resulting dashboard JSON or applied resource.

Review both source logic and rendered output. A tiny helper/template tweak can rewrite hundreds of panels, whereas a giant JSON diff might just reflect automated key sorting.

### 2.2. Do Not Modify Unrelated Files Outside PR Scope

Team PRs should specify which dashboards change, target environments, and related resources. Avoid mixing JSON reformatting with SLO/query edits if they can be split into separate PRs; focused diffs yield far better reviews.

## 3. Four Primary Review Streams

~~~mermaid
flowchart TD
    A["Pull request: Dashboard-as-Code"] --> B["Identify changed files and rendered diff"]
    B --> Q["Queries: semantics and scope"]
    B --> V["Variables: choices, interpolation"]
    B --> L["Layout: panels, units, links"]
    B --> S["Security: permissions, data sources, tenants"]
    Q --> T["Static + query tests"]
    V --> T
    L --> P["Grafana preview + usability"]
    S --> R["Permission tests + architecture review"]
    T --> G{"Evidence complete?"}
    P --> G
    R --> G
    G -->|No| F["Request fixes or additional tests"]
    G -->|Yes| M["Merge per process and monitor deploy"]
    M --> W["Post-deploy verify / rollback if needed"]
~~~

Each stream can be marked `PASS`, `FAIL`, or `NOT TESTED` based on evidence. Passing the layout stream **never substitutes** for testing queries or permissions.

### 3.1. Risk-Based Review

| Change | Typical Risk | Review Priority |
| --- | --- | --- |
| Whitespace or key-ordering edits | Diff noise | Low once output equivalence is verified |
| Display name/description tweaks | Viewer confusion | Medium |
| Unit, axis, threshold changes | Misreading severity | High on SLO/incident panels |
| PromQL/LogQL/TraceQL edits | Metrics and scope change | High |
| All/regex/refresh variable edits | Over-broad queries, No data, wrong scope | High |
| Data source UID/tenant edits | Cross-environment/unauthorized data exposure | Very high |
| Dashboard UID/folder/permission edits | Broken links or widened/broken access | Very high |
| Panel ID/data link edits | Broken drill-down | Medium–high |
| Adding public sharing or credentials | Data/secret leak | Very high |

Exact risk depends on environment and dashboard audience, rather than a rigid universal ranking.

## 4. Start Reviews with a Clear Change Summary

A helpful PR description states:

~~~text
Dashboard: HTTP Service Overview
Current UID: http-overview
Motivation: error rate missed 5xx responses from newer replicas
Change types: PromQL + variable + legend
Data sources: Prometheus production, Loki production
Scope: service checkout/payment; environment production
Before: error rate missed a status_code group
After: 5xx rate / all requests rate, matching time window
Evidence: query outputs, screenshots, test matrix
Risks: Multi-value/All, label schema of legacy service
Rollback: revert PR + redeploy; verify links via stable UID
~~~

PRs need not follow one rigid template, yet reviewers must understand **why it changed and what might break** before reading line-by-line diffs.

### 4.1. Verify Dashboard Identity

Verify UID, folder/location, owner, and target environment. A filename like `service-overview.json` does not prove which production instance runs it. Mapping from repository to Grafana instance/folder/data source must be unambiguous in the pipeline.

### 4.2. Verify Source of Truth

Dashboards provisioned via files, Terraform, operators, or API automation can get overwritten during syncs. Review changes in the authoritative source. Un-synced UI edits cause drift.

## 5. Read Semantic Diffs, Not Just Line Counts

Grafana dashboard JSON exports can reorder keys, update metadata, or reshape panel options upon saving. A thousand-line PR does not always change a thousand behaviors. Conversely, a **single-character** matcher tweak can expose far more series.

### 5.1. Classify Diff Types

- **Query diff:** Prometheus `expr`, LogQL, TraceQL; query options/Ref IDs.
- **Variable diff:** `templating.list`, default/current, query, regex, All, multi, data source.
- **Layout diff:** panel `gridPos`, type, group/row, panel ID, titles.
- **Display diff:** `fieldConfig`, transformations, thresholds, units/axes.
- **Access/config diff:** folder placement, data source bindings, permission resources, deployment/tenant configs outside dashboard JSON.

### 5.2. Reducing Noise

Team workflows can:

1. Enforce consistent JSON formatting and key ordering.
2. Diff rendered dashboards rather than raw templates alone.
3. Generate summary diffs listing `panel ID → title → query → variable dependencies`.
4. Separate generated metadata noise from logic edits **only after verifying it is harmless**.
5. Explain why regenerated JSON shifts IDs/options broadly.

Never delete unfamiliar fields arbitrarily just to make PRs look "clean," as doing so can change Grafana import behavior.

## 6. Identify Which Queries Actually Changed

A dashboard holds multiple panels, each with `targets` identified by `refId` A, B, C, optionally feeding transformations or expressions.

Reviewers should map:

| Panel | Ref ID | Data Source | Before | After | Risk |
| --- | --- | --- | --- | --- | --- |
| HTTP rate | A | Prometheus | Fixed service | Service variable | Multi/All, scope |
| Error rate | A/B | Prometheus | Error count and total | Changed status filter | Numerator/denominator, missing series |
| Logs | A | Loki | `\|= "ERROR"` | JSON parse level | Log format, parser errors |
| Traces | A | Tempo | Service filter | Added duration | Attributes/units |
| Service health | A | Prometheus | `up` per instance | `sum` by service | Lost instance visibility |

### 6.1. Check Beyond the Query String

An identical expression returns different results if you alter:

- Data source or tenant.
- Time range / default refresh.
- Instant vs. Range query mode.
- Min interval / max data points.
- Variable interpolation.
- Downstream transformations.

Hence "PromQL untouched" does not prove the panel behaves identically.

## 7. Reviewing PromQL: Metric Types, Rate Windows, and Units

The following queries use hypothetical metric `http_requests_total` with labels `service`, `environment`, `status_code`.

### 7.1. Counter or Gauge?

`http_requests_total` is a counter; normally measure rate via `rate` or total change via `increase`. Never plot raw counter values as request rates.

Example edit:

~~~diff
- sum(rate(http_requests_total{service="checkout"}[5m]))
+ sum(increase(http_requests_total{service="checkout"}[5m]))
~~~

Before is **requests/s**; after is **requests in a 5-minute window**. If the panel keeps requests/s units, the PR is semantically broken despite executing cleanly.

### 7.2. Windows and Sampling

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

`$__rate_interval` is interpolated by Grafana's Prometheus data source based on scrape/interval settings. When a PR switches `[5m]` to `[$__rate_interval]`, test **long/short ranges, scrape intervals, steps, and spike sensitivity**; never assume both are equivalent.

### 7.3. Resets, Gaps, Zero, and No Data

Check counter reset behavior on process restarts and how missing series are handled. Never silently turn `No data` into zero in panels or alerts without verifying the intent.

### 7.4. Addition and Units

PromQL lets you sum time series, yet valid syntax does not mean summing makes business sense. Never sum CPU percentages across pods with different quotas and label it "Service CPU usage %." For total CPU, sum CPU cores or normalize against a shared denominator.

## 8. Reviewing PromQL: Label Scope and Aggregation

Aggregation edits carry some of the highest risk in PRs.

### 8.1. Dropping Dimensions

~~~diff
- sum by (service, instance) (rate(http_requests_total{environment="production"}[5m]))
+ sum by (service) (rate(http_requests_total{environment="production"}[5m]))
~~~

Both queries are valid. However, the second **drops `instance`**, hiding which instance experiences abnormal traffic or errors. If the panel is a fleet overview, this may be deliberate; if it is an instance troubleshooting panel, it is a regression.

### 8.2. Removing Environment Filters

~~~diff
- rate(http_requests_total{service="checkout",environment="production"}[5m])
+ rate(http_requests_total{service="checkout"}[5m])
~~~

The new query can blend multiple environments if they share one data source. Reviewers must verify this broadening is intentional rather than just noting "more series appeared on the chart."

### 8.3. Labels Disappearing Downstream

If a data link uses `${__field.labels.instance}` while the updated query aggregates `sum by (service)`, `instance` no longer exists. Data links lose instance context; always review queries and data links together.

### 8.4. Regexes Widening Scope

`service="checkout"` is an exact match. `service=~"checkout.*"` matches variants. When switching to variables:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

test single, multi, All, and names containing dots or special characters. Formatters escape regex syntax safely—they **do not enforce authorization**.

## 9. Reviewing Error Ratios: Numerators, Denominators, and Traffic

An error rate % query might read:

~~~promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

Reviewers must verify:

1. Numerator counts the exact errors defined by the SLI, matching status code conventions.
2. Denominator covers the exact same request population, environment, service, and window.
3. Since it multiplies by 100, panel unit must be percent (0–100), not percent (0.0–1.0).
4. When errors equal 0, check whether exporters emit zero series; absent series does not always equal zero.
5. Behavior is well-defined when the denominator is tiny or zero.
6. With multiple services selected, `sum by (service)` returns one error rate **per service**, not a fleet-wide aggregate.

### 9.1. Do Not Take Unweighted Averages of Percentages

One service has 2 errors / 10 requests (20%) and another has 10 errors / 1,000 requests (1%). Averaging the two percentages gives 10.5%, while the true combined error ratio is 12 / 1,010 ≈ 1.19%. Aggregate ratios appropriately for the question.

## 10. Reviewing p95/p99: Correct Histogram Type and Scope

For classic Prometheus histograms:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval])
  )
)
~~~

### 10.1. High-Risk Edits to Inspect

- Dropping `le` from classic bucket aggregation destroys histogram bucket semantics.
- Changing `0.95` to `0.99` while leaving the panel title as `p95`.
- Switching `_bucket` metrics to summary `_sum` or `_count` while calling it a percentile.
- Changing `by (service, le)` to `by (le)`, merging all services into one distribution.
- Aggregating across services with incompatible histogram bucket boundaries or schemas.
- Changing UI units from seconds to milliseconds without scaling by 1,000 or matching unit formatting.

### 10.2. p95 Values Cannot Be Averaged

Never take `avg` of per-instance p95s and call it the service p95. With compatible histograms, aggregate buckets across the valid population before computing quantiles. Native histograms use different query syntax; verify the actual metric type.

### 10.3. Tail Latency and Traffic Volume

A p95 computed over very few requests can be statistically noisy. Place request rate/count beside percentiles; verify after enabling `All` that sample scope remains clear.

## 11. Reviewing LogQL: Labels, Parsers, and Scan Volume

LogQL is not plain text search. Changing selectors can explode stream counts; changing parsers can drop unparseable log lines.

Example:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  | json
  | level="error"
~~~

### 11.1. Comparing Selectors Before/After

~~~diff
- {service_name="checkout",environment="production"} |= "ERROR"
+ {service_name=~".*",environment=~".*"} |= "ERROR"
~~~

The updated query scans vastly more streams, raises cost, and returns out-of-context logs. Regex matchers do not restrict tenants if the data source credential holds broad access.

### 11.2. JSON Parsers Change Result Sets

`| json | level="error"` differs from `|= "ERROR"`. One matches a parsed JSON field; the other searches raw substrings. Non-JSON logs or differing field casing (`ERROR` vs. `error`) behave differently. Check actual log formats across services and environments.

### 11.3. Log Entries Are Not Failed Requests

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${service:regex}",environment=~"${environment:regex}"}
      |= "ERROR" [5m]
  )
)
~~~

This counts **log lines containing `ERROR` per 5m**, not failed HTTP requests. If a PR renames "Log error entries" to "Failed requests" without changing instrumentation, request a fix.

### 11.4. Check Query Performance

Inspect stream selectors, time ranges, regex/JSON parsing overhead, cardinality, and query limits. Never allow `.*` across production log panels simply for `All` convenience.

## 12. Reviewing TraceQL and Tempo Links

An investigation dashboard may query Tempo for error traces or slow spans:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

or:

~~~traceql
{ resource.service.name =~ "${service:regex}" && duration > 500ms }
~~~

### 12.1. Inspect Attributes

`resource.service.name` must exist with expected values; environment attributes may differ from Prometheus label names. Never assume an `environment` variable maps directly to the same trace attribute name.

### 12.2. Span vs. Trace Semantics

One slow span does not always make the whole trace slow; parent spans include child span durations, so never sum parent + child durations. PRs modifying filters or panel titles must clarify whether they match spans or full traces.

### 12.3. Data Links Must Preserve Investigation Context

From Time series/Logs panels to Tempo trace IDs, verify target data source/tenant, URL encoding, and viewer permissions. Having a trace ID does not prove permission to read that trace.

## 13. Reviewing Variables: Names, Types, Queries, and Defaults

In traditional JSON, variables live in `templating.list`. A PR editing a variable can impact every panel even if zero query lines changed.

| Variable Property | Review Question |
| --- | --- |
| Name | Does renaming break existing queries or links? |
| Type | Are Query, Custom, Data source, Text box, or Interval still appropriate? |
| Query | Does it return right choices per environment/namespace? |
| Data source | Does the variable query target the right backend? |
| Multi-value | Do panel matchers support multiple values? |
| Include All | Could All overload queries or mix tenants? |
| Custom all value | Does it fit `=~` or accidentally pair with `=`? |
| Default/current | Does it hardcode a retired pod/service? |
| Refresh | Does it refresh properly on dependent variable or time-range changes? |
| Hide | Is hiding purely UX, or mistakenly used as access control? |
| Sort/Regex | Does it drop valid choices or match unintended ones? |

### 13.1. Checking Query Variables

In Grafana's Classic Prometheus variable editor, e.g.:

~~~text
label_values(http_requests_total{environment=~"${environment:regex}"}, service)
~~~

`label_values` is a Grafana template-variable helper, **not a valid PromQL function** for panel expressions.

### 13.2. Chained Variables

~~~mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance / pod"]
    S --> R["route"]
~~~

Renaming `environment` or breaking its dependency chain can cause `service` to list services from another environment. Test at least two environments plus a service name shared across multiple environments.

### 13.3. Hidden Variables Are Not Policies

Hiding `service` or making `environment` a Constant grants no extra security and does not restrict backend access. If a PR says "hide tenant dropdown to protect data," reject the UI workaround and require proper backend authorization.

## 14. Reviewing Multi-Value, All, and Regex Interpolation

A query written for one service:

~~~promql
http_requests_total{service="$service"}
~~~

breaks if a PR enables Multi-value/All while keeping exact `=`. A regex matcher pattern:

~~~promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
~~~

### 14.1. Cases That Must Be Tested

1. One single service.
2. Two services.
3. All within one environment.
4. All across multiple environments if intended and authorized.
5. Service names containing dots, hyphens, or regex metacharacters.
6. A service with no recent data.
7. A stale default variable after autoscaling/deployment.

### 14.2. Regex Does Not Replace Access Control

`:regex` handles regex syntax escaping safely. Wide selectors never create tenant isolation; data source permissions and backend policies control data access.

### 14.3. Include All and Repeated Panels

If a PR enables `All` alongside panel/row `repeat` on a variable, query and panel counts can multiply by dozens or hundreds. Benchmark performance and consider Top-K Tables, drilldowns, or bounded scopes instead.

## 15. Reviewing Data Source Bindings and Environments

Grafana dashboard JSON references data sources by UID or variable. Across environments, identical display names like `Prometheus` do not guarantee identical backends.

### 15.1. Risk Example

~~~diff
- "datasource": {"type": "prometheus", "uid": "prom-staging"}
+ "datasource": {"type": "prometheus", "uid": "prom-production"}
~~~

Changing a UID can make staging query production or vice versa depending on Grafana instance and permissions. Reviewers must verify UID mappings against the **target deployment**, not guess from display strings.

### 15.2. Data Source Variables Differ from Environment Variables

`environment=production` is a label filter. `ds_prom=prom-staging` is a data connection. They **do not synchronize automatically**. If one dashboard uses both, pipelines/variables must ensure valid pairings or separate deployments.

### 15.3. Mixed Data Sources

One panel can mix queries from several data sources. Review every target's `datasource` and transformations, not just the panel's top-level default.

### 15.4. Stable Data Source UIDs

Keeping consistent UIDs per environment makes GitOps predictable. Changing a UID breaks dependent queries, links, or alerts; require a migration plan and tests.

## 16. Reviewing Layout: Panel IDs, Placement, Size, and Reading Flow

Layout is not just aesthetics. On-call responders scan the top row within seconds. A PR pushing the "Error rate" panel far down the page impairs triage speed.

### 16.1. `gridPos` in Classic Grid Dashboards

Illustrative panel JSON:

~~~json
{
  "id": 7,
  "title": "HTTP Error Rate",
  "type": "timeseries",
  "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8}
}
~~~

`x`, `y` set grid coordinates and `w`/`h` set dimensions. Do not assume every Grafana version relies on identical `gridPos`; newer layout models differ.

### 16.2. Impact Review Questions

- Did a critical panel get pushed below the fold?
- Are side-by-side comparison panels still adjacent with matching time ranges?
- Did narrower widths truncate axis labels or legends?
- Do repeated rows break layout under Multi-value selections?
- What stays visible on smaller screens?
- Are there awkward overlaps or gaps?

### 16.3. Panel IDs Are Not Decorative

Panel `id` can be referenced in URLs/links, plugin configs, or embeddings. If a PR deletes and recreates a panel with a new ID, check panel-ID links and embedded dashboards.

### 16.4. JSON Array Order Does Not Guarantee Visual Order

In grid layouts, geometric coordinates decide placement. Check both `gridPos` values and live previews rather than reading `panels[]` array order alone.

## 17. Reviewing Field Config: Units, Thresholds, Axes, and Stacking

A PR leaving queries untouched can still cause wrong conclusions by changing display settings.

### 17.1. Unit Mismatches

If a query returns ratio `0.12` (12%), picking percent 0–100 displays `0.12%` instead of `12%`; conversely, multiplying by 100 while picking percent 0.0–1.0 blows `12` up into `1,200%`.

### 17.2. Thresholds

If a PR raises a CPU threshold from 80% to 95%, verify SLO/operational policy rather than treating it as a color tweak. Panel thresholds **do not alter alert rules**; audit matching alert rules separately.

### 17.3. Y-Axis Truncation

Truncating the Y-axis on Time series helps zoom into small oscillations, whereas Bar charts comparing magnitudes normally need a 0 baseline. Inspect Min/Max, Soft min/max, linear/log scales, Axis placement, and spike clipping.

### 17.4. Stacking

Never stack:

- Total requests alongside 5xx requests (double-counting).
- p50, p95, p99 latencies (quantiles are non-additive).
- Heap used, committed, and max (overlapping capacities).
- Cumulative histogram buckets.
- CPU percentages across pods with mismatched denominators.

Normal/100% stacking fits only mutually exclusive components sharing units and scope; 100% stacks need an accompanying total panel to show scale.

### 17.5. Dual-Axis

Putting CPU % and p95 latency ms on dual Y-axes can create misleading visual correlations depending on scaling. Prefer stacked small multiples sharing a time axis unless dual axes are genuinely justified.

## 18. Reviewing Transformations: Surviving Fields and Join Accuracy

Grafana transformations—Join by field, Labels to fields, Organize fields, Reduce, Merge, Add field from calculation—can alter semantics without touching raw queries.

### 18.1. Joining on the Wrong Key

Joining memory and thread metrics on `service` when multiple instances exist produces cross-joins or dropped rows. Join on an accurate composite key like `service + instance` where supported and frames align cleanly.

### 18.2. Reduce Can Hide Spikes

`Last` or `Mean` suits Stat panels yet hides brief incident spikes. If a PR replaces a Time series with a Stat, verify the operational question is still answered.

### 18.3. Filtering/Hiding Fields Is Not Security

A PR hiding `customer_email` in a Table via Organize fields **does not stop the backend from querying and returning it**. Sensitive fields must be stripped/blocked in queries, ingestion, or backend authorization; never approve solely because a column is hidden in the UI.

### 18.4. Data Frame Schemas

When modifying transformations, verify field names, labels, data types, nulls, and Ref IDs. Data links and field overrides often depend on field names altered by new transformations.

## 19. Reviewing Data Links, Dashboard Links, and Time Context

A dashboard is truly useful for investigation only when metrics jump straight to matching logs and traces in context.

### 19.1. Passing Variables

Illustrative URL to a logs dashboard:

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&${__url_time_range}
~~~

In Tables, row field macros such as `${__data.fields["service"]}` may be used. Macro behavior depends on visualization/data frame; always verify using **variable pickers and URL previews** in your target Grafana.

### 19.2. Preserving Time Ranges

If a PR drops `${__url_time_range}` or "Include current time range," target logs may open the last 1 hour instead of the 13:00–13:15 incident window. Never conclude "no logs exist" while inspecting the wrong time window.

### 19.3. Label Mapping

Prometheus may use `service`, Loki `service_name`, and Tempo `resource.service.name`. Review value mapping for the same logical service, not only matching variable names.

### 19.4. Paths and UIDs

Changing dashboard `uid` or link paths requires checking runbooks, bookmarks, alert annotations, and external links. Links after the PR must open the right dashboard under Viewer permissions.

### 19.5. Verify Permissions at the Destination Dashboard

A valid URL does not grant permissions in Loki/Tempo. Users might view metrics while denied raw logs/traces; review permission boundaries and denial messages.

## 20. Access Permission Changes Often Live Outside Dashboard JSON

**Important:** traditional dashboard JSON does not store all permissions for Grafana folders, users, teams, data sources, or backend tenancy. A PR touching only `panels` leaves permission resources intact; conversely, a Terraform/GitOps PR can alter **permissions** with zero diff in dashboard JSON.

### 20.1. Separating Four Layers

| Layer | Review Question | Typical Config Source |
| --- | --- | --- |
| Folder/dashboard | Who can view/edit the dashboard? | Grafana UI/API/Terraform/permission resources |
| Grafana role/RBAC | Who can query/edit/manage data sources and resources? | Org roles, RBAC assignments, edition configs |
| Data source | Which data sources can users/service accounts query? | Data source configs/permissions, access models |
| Backend | Which tenants/data can credentials read? | Auth gateways, tenant policies, backend tokens |

### 20.2. Risks of Shared Credentials

Grafana often queries backends using shared service account credentials, so the backend may not see individual Viewer identities. If that credential has broad access, a hidden variable `service=checkout` cannot protect `payment` data. Review least privilege and tenant authorization.

### 20.3. Do Not Confuse "Hide Variable" with Policy

Changing variable `hide` or hiding a Table column changes presentation only. If a PR intends to "prevent Team A from seeing Team B," require **data source/backend enforcement** plus negative tests; reject UI-only disguises as security controls.

### 20.4. Grafana Edition/Version Differences

Data source permissions, fine-grained RBAC, LBAC, and public sharing vary by version, edition, and plugins. Review against your live system rather than trusting screenshots from a different docs version.

## 21. Risks Specific to Prometheus, Loki, and Tempo

### 21.1. Metrics

Never treat dashboard-filtered `tenant`/`environment` labels as tenant authorization. Multi-tenant backends require enforcement via authenticated principals/tokens or trusted gateways.

### 21.2. Logs

Loki supports multi-tenancy (often via `X-Scope-OrgID` headers). Ensure gateways/backends never blindly trust client-supplied tenant headers. Raw logs often carry PII/tokens; hiding fields in a Logs panel is insufficient.

### 21.3. Traces

Tempo trace IDs and span attributes can hold sensitive details. Never authorize trace reads solely because someone possesses a trace ID link; backend authorization must still apply. Collector/instrumentation redaction and allowlisting remain critical defenses.

### 21.4. Data Minimization

Strip unneeded sensitive fields before ingestion or at authorized queries/backends. Never embed tokens, passwords, or PII in dashboard JSON, variables, annotations, links, or snapshots.

## 22. Provisioning and GitOps: Where Will Changes Apply?

Grafana dashboards may be managed via **file provisioning**, Terraform providers, Kubernetes operators, or API automation—each with its own source of truth and sync mechanics.

### 22.1. Conceptual File Provisioning Example

~~~yaml
apiVersion: 1
providers:
  - name: team-dashboards
    type: file
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/team
~~~

This is a **provider config** example, not dashboard JSON, and not guaranteed to match defaults in every Grafana version. Review options like `allowUiUpdates`, `disableDeletion`, `foldersFromFilesStructure`, and `updateIntervalSeconds` in your real provisioning source.

### 22.2. UI Edits Can Be Overwritten

For dashboards provisioned from files/Git, UI edits are not the source of truth. Future syncs/redeploys can overwrite or revert them. PR reviews must confirm which file actually owns the dashboard.

### 22.3. Risk of Deleting Dashboards

Renaming/moving files, removing providers, or changing UID/folder mappings can delete, relocate, or duplicate dashboards depending on provisioning flags. Review tool change plans rather than assuming "moving a JSON path" is harmless.

### 22.4. Permissions Often Live in Separate Resources

Dashboard/folder/data source permissions typically require separate automation/resources (API/Terraform/role assignments). If a PR moves a dashboard across folders without updating permissions, effective access changes. Review permission resources alongside JSON.

### 22.5. Never Embed Secrets

Keep database passwords, API tokens, and tenant credentials out of dashboard JSON and Git. Use secret managers and Grafana/backend-supported secure configs.

## 23. Building Automated CI Checks: What Can They Catch?

CI cuts repetitive mistakes, yet **cannot replace semantic review**.

### 23.1. Baseline Checks

- Valid JSON/YAML/Jsonnet/Terraform syntax.
- Error-free rendering/generation.
- Schema validation matching target version/tooling where available.
- No unintended duplicate dashboard UIDs.
- No duplicate panel IDs within scopes requiring uniqueness.
- Complete data source references.
- Zero leaked tokens/secrets in repo.
- No hardcoded wrong-environment URLs.

### 23.2. Limits of Static Lints

A strict rule banning `.*` across all queries triggers false positives on valid fleet overview dashboards. Instead of blanket bans, require documented rationale, bounded scopes, and performance testing for broad queries.

### 23.3. Checking Queries

PromQL/LogQL/TraceQL parsers/linters catch syntax bugs, yet parsing cleanly never proves metrics exist or numerators/denominators match. Pair static linting with test queries on test backends or golden datasets.

### 23.4. Rendered Diffs

For Jsonnet/Terraform, have CI store artifacts or post rendered summaries showing reviewers exactly which panels/queries changed.

### 23.5. Permission Policy as Code

With Terraform/role assignments, CI can flag broadened grants and require explicit security/owner sign-off. Only trust scanners/rules that understand your target schema; never assume "unchanged dashboard JSON means unchanged permissions."

## 24. Functional Checks in Staging Grafana

A preview on the matching Grafana version catches issues static linters miss:

1. Dashboard renders cleanly without errors.
2. Panel titles, axes, units, and thresholds are readable.
3. Variables load cleanly and chain properly across environment/service.
4. Multi-value/All interpolate cleanly.
5. Queries return real data or representative synthetic test data.
6. No data/missing series display sensibly.
7. Time ranges and refresh rates do not overload backends.
8. Data links to logs/traces open right scopes/time ranges.
9. Repeated panels do not overflow layout.
10. Viewer/Editor permissions match expectations.

### 24.1. Staging Must Be Compatible Without Copying Production Data

Staging needs compatible metric schemas and data sources to test behavior. Use synthetic/sanitized test data and test accounts. Never copy production secrets or PII solely for dashboard screenshots.

### 24.2. Compare Identical Time Windows and Labels

When comparing before/after, use the exact same data source, service, environment, and **absolute time range**. Never compare two `Last 1h` auto-refresh screenshots taken at different times and attribute the difference to your query change.

### 24.3. Version Capabilities

Dashboard edit UIs, panel options, and plugin schemas vary by version. When a PR changes visualization types or plugin dependencies, verify on the target production Grafana version.

## 25. Minimum PR Test Matrix

| Case | Query | Variable | Layout/Links | Permission |
| --- | --- | --- | --- | --- |
| Single service, production | Accurate metrics | Selected properly | Readable | Valid Viewer |
| Single service, staging | No production leak | Selected properly | Clear title | Within permissions |
| Multi-value (2 services) | Proper grouping/units | Valid regex | Readable legend | Backend scope intact |
| All services (if supported) | No timeout/duplicates | Valid All | No unbounded panel explosion | Within tenant |
| Recently restarted instance | Sensible counters/gaps | Selector updates | Clear uptime | Permissions unchanged |
| No series | No data not called zero | Sensible dropdown | Clear message | Not confused with deny |
| High error rate | Valid numerator/denominator | Valid range | Clear thresholds | No sensitive leak |
| Log/trace drilldown | Matching service/time | Context preserved | Link opens target | Target enforces auth |

### 25.1. Recording Evidence

Each test case should log:

- Input service/environment/instance/time range.
- Data source UID and Grafana version.
- Interpolated query or Query Inspector output.
- Numeric outputs or screenshots showing units/axes.
- PASS/FAIL/NOT TESTED status and rationale.

A Time series screenshot does not prove permissions work.

## 26. Sample PR: Just Three Lines, Yet Four Risks

**Hypothetical context:** A production checkout dashboard has an error rate panel, a hidden `service` variable, a link to logs, and the panel placed in the top row.

### 26.1. Query Diff

~~~diff
- sum(rate(http_requests_total{service="checkout",environment="production",status_code=~"5.."}[5m]))
+ sum(rate(http_requests_total{service=~"${service:regex}",status_code=~"5.."}[$__rate_interval]))
~~~

Reviewer feedback:

- Dropped `environment` filter—could this query staging and production together?
- Changed rate interval; test across time ranges and scrape intervals.
- If `service` allows Multi-value/All, `sum` merges **multiple services**. Should the panel show an aggregate or per-service breakdown?
- This remains **5xx requests/s**, not **error rate %**. If titled Error Rate %, divide by total requests and multiply by 100.

### 26.2. Variable Diff

~~~diff
- "multi": false
- "includeAll": false
+ "multi": true
+ "includeAll": true
~~~

Reviewer feedback:

- Must test Single/Multi/All, defaults, and regex formatting.
- Is All restricted or safe in production?
- Do repeated panels expand on this variable, and what is the query budget?

### 26.3. Layout Diff

~~~diff
- "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8}
+ "gridPos": {"x": 0, "y": 24, "w": 6, "h": 4}
~~~

Reviewer feedback:

- Error panel got pushed down and shrunk—will on-call still spot it immediately?
- Are units/thresholds/legends truncated in viewport?
- Does reading order still serve incident detection?

### 26.4. Permission or Data Source Diff

~~~diff
- "datasource": {"type": "prometheus", "uid": "prom-tenant-checkout"}
+ "datasource": {"type": "prometheus", "uid": "prom-fleet"}
~~~

Reviewer feedback:

- Which tenants/services can `prom-fleet` read?
- Are checkout Viewers authorized to query that data source?
- Does the backend enforce checkout scope, or only a hidden variable?
- High-risk edit: requires data owner/security approval per policy.

### 26.5. Sample Review Conclusion

**Changes requested (not approved)** until environment scope is restored/explained, error rate formula is corrected if needed, Multi/All performance is tested, layout preview is inspected, and data source/backend permissions are verified. Specific reasons and actionable tests help authors fix issues far faster than vague comments like "query looks wrong."

## 27. PR Author Checklist

- [ ] State dashboard UID, folder, environment, owner, and change goal.
- [ ] Separate formatting-only edits from logic edits when possible.
- [ ] Render/export output matching target Grafana version and inspect diffs.
- [ ] List affected panels/queries/variables/links.
- [ ] Confirm PromQL counter/`rate`/`increase` match panel units.
- [ ] Verify aggregation labels were not dropped accidentally.
- [ ] Verify error ratio numerators/denominators and low-traffic behavior.
- [ ] Verify p95/p99 histograms match type and buckets.
- [ ] Verify LogQL selectors and JSON parsers against real schemas.
- [ ] Verify TraceQL attributes and span vs. trace semantics.
- [ ] Test variables with single, multi, All, and regex special characters.
- [ ] Confirm environment/service/instance scopes do not mix.
- [ ] Confirm data source UIDs match target environment/tenant.
- [ ] Check `fieldConfig` units, axes, thresholds, and stacking.
- [ ] Check transformations and data links after label/field edits.
- [ ] Check panel IDs, layout, and responsive readability.
- [ ] Keep credentials/secrets/PII out of JSON, variables, and links.
- [ ] Never use hidden variables/fields as access controls.
- [ ] Test Viewer role and authorized negative cases.
- [ ] Confirm provisioning/Git source of truth and rollback plan.
- [ ] Attach honest PASS/FAIL/NOT TESTED evidence.

## 28. Reviewer Checklist

- [ ] I understand what problem the PR solves and which dashboards are affected.
- [ ] I inspected the rendered diff, not just source templates.
- [ ] Updated queries still measure the same SLI, or SLI changes are justified.
- [ ] Metric types/units/windows and histogram semantics are accurate.
- [ ] Label scopes/aggregations do not mix environments or drop needed dimensions.
- [ ] Missing series, No data, resets, and low traffic have been considered.
- [ ] Variables do not alter behavior unexpectedly under Multi-value/All.
- [ ] Chained variable dependencies, defaults, and data sources are valid.
- [ ] Layout does not hide incident-critical panels or clip axes/thresholds.
- [ ] Transformations do not corrupt joins, reductions, or field semantics.
- [ ] URLs/time ranges and logs/traces links preserve exact context.
- [ ] UIDs and panel IDs stay stable unless migration is requested.
- [ ] Folder/dashboard/data source permission resources reviewed if related.
- [ ] Backend/tenant scopes not widened without approval.
- [ ] Hidden UI controls not mistaken for security controls.
- [ ] Query tests, previews, and permission checks align with change risk.
- [ ] Staging/version compatibility matches target environment.
- [ ] CI does not replace human judgment on semantics.
- [ ] Rollback and post-deploy verification steps exist.

## 29. Guided Practice Lab

**Prerequisites:** A sample repo/lab dashboard or valid Grafana export, a Prometheus data source with test HTTP metrics, and permissions to create a test dashboard. Loki/Tempo and policy tests can extend the lab if authorized. Never edit production dashboards or probe unauthorized tenants.

### Part A — Review Metadata and Layout

1. Identify dashboard UID/title/folder/data source references.
2. List panels by `id`, title, type, and coordinates.
3. Create a hypothetical diff moving the Error Rate panel out of the top row.
4. Preview and explain the incident-triage risk.
5. Check units and thresholds on error rate and p95.

### Part B — Review PromQL

6. Pick a request-rate counter query.
7. Compare `rate(...[5m])` vs. `increase(...[5m])` and note units.
8. Compare `sum by (service, instance)` vs. `sum by (service)`.
9. Modify an `environment` selector in the lab and note scope changes.
10. Build an error rate with matching numerator/denominator and test zero 5xx cases.
11. If histograms exist, verify `le` and p95 units.

### Part C — Review Variables

12. Create chained `environment` and `service` variables.
13. Test single and Multi-value in PromQL.
14. Test Include All and observe series/query counts.
15. Test a service name containing dots.
16. Confirm variable updates propagate across panels/legends/links.

### Part D — Review Drilldown and Permissions

17. Add a data link to a logs dashboard preserving service and time range.
18. If Loki exists, verify `service`/`service_name` mapping.
19. If Tempo exists, verify resource attributes and queries.
20. Use a lab Viewer account to verify granted permissions.
21. If lab has scopes A/B, run negative tests with mock data without querying unauthorized sources.
22. Demonstrate that hidden variables affect UI only, not RBAC.

### Part E — Review and Handover

23. Write a PR description matching Section 4.
24. Document a Query/Variable/Layout/Permission change table.
25. Attach validation/preview results as PASS/FAIL/NOT TESTED.
26. Write review comments targeting one semantic bug and one scope bug.
27. Document a rollback and verification plan.

### Acceptance Table

| Item | Evidence | Result |
| --- | --- | --- |
| Identity | Sensible dashboard UID/panel IDs | PASS / FAIL / NOT TESTED |
| Rendered diff | Inspected post-render output | PASS / FAIL / NOT TESTED |
| Query semantics | Rate/error rate/p95 accurate | PASS / FAIL / NOT TESTED |
| Label scope | Consistent environment/service/instance | PASS / FAIL / NOT TESTED |
| Variables | Single/Multi/All/regex tested | PASS / FAIL / NOT TESTED |
| Data source | Right environment/tenant mapping | PASS / FAIL / NOT TESTED |
| Layout | Panels/axes/legends remain legible | PASS / FAIL / NOT TESTED |
| Transformations | No broken joins/field semantics | PASS / FAIL / NOT TESTED |
| Data links | Preserves service and time range | PASS / FAIL / NOT TESTED |
| Permissions | Viewer/negative cases evidenced | PASS / FAIL / NOT TESTED |
| Performance | No overload on All or refresh | PASS / FAIL / NOT TESTED |
| Provisioning | Clear source of truth and plan | PASS / FAIL / NOT TESTED |
| Rollback | Clear revert and verification path | PASS / FAIL / NOT TESTED |

## 30. Self-Assessment Questions

### Question 1

Why is successful JSON parsing insufficient to approve a dashboard PR?

**Hint:** JSON only guarantees syntax; metrics, aggregations, permissions, and investigation UX can still fail.

### Question 2

Where is the bug in changing `rate(counter[5m])` to `increase(counter[5m])` while keeping requests/s units?

**Hint:** Rate is requests/s; increase is total requests accrued over the 5m window.

### Question 3

What is the impact of changing `sum by (service, instance)` to `sum by (service)`?

**Hint:** Loses the instance dimension and ability to isolate outlier replicas.

### Question 4

When enabling Multi-value/All, is rewriting `service="$service"` to `service=~"${service:regex}"` enough?

**Hint:** No; verify query scope, aggregations, repeated panels, performance, and backend permissions.

### Question 5

What can breaking `uid` break?

**Hint:** Links, runbooks, bookmarks, and references targeting the dashboard UID.

### Question 6

Does hiding a panel column via field overrides prove nobody can query that data?

**Hint:** No. Presentation differs from data source/backend authorization.

### Question 7

Why can folder/dashboard permissions shift when moving a dashboard even though panel JSON stayed identical?

**Hint:** Folder permissions are separate resources/rules from queries and layout.

### Question 8

Why can identical PromQL in staging and production return data from different scopes?

**Hint:** Data source UIDs, credentials, tenants, and backend mappings differ.

### Question 9

When is `No data` not an authorization error?

**Hint:** Missing metrics, wrong labels/time ranges, stale variables, or scrape gaps also yield No data.

### Question 10

Why inspect rendered artifacts when using Jsonnet/Terraform?

**Hint:** A single helper/source tweak can rewrite many panels and data sources in the output.

## 31. Common Review Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading only JSON parser results | Misses wrong SLIs | Semantic review and query tests |
| Checking only screenshots | Misses queries, permissions, links | Diff + Inspect + negative tests |
| Reviewing `expr` without data source | Silent data scope shifts | Cross-check UID/backend/tenant |
| Treating `increase` like `rate` | Wrong units | Verify counter/window |
| Dropping environment filters | Mixed environments | Enforce scope/query review |
| Dropping `instance` from `sum by` | Hides outliers | Check panel intent and labels |
| Averaging per-instance p95s | Broken latency quantiles | Aggregate buckets properly |
| Enabling All untested | Timeouts, huge scans | Test worst-case |
| Using `=` with Multi-value | No data | Proper regex interpolation |
| Treating hidden variables as ACLs | Unenforced backend access | RBAC and tenant tests |
| Hiding sensitive Table columns | Data remains queryable | Data minimization/query policy |
| Reviewing panels, skipping transforms | Corrupted joins | Review the full data frame pipeline |
| Arbitrarily changing panel IDs | Broken links | Migration/ID stability |
| Changing UID unannounced | Broken bookmarks/runbooks | UID policy and link audits |
| Unreviewed unit/threshold edits | Misread severity | Threshold/unit review |
| Arbitrary dual Y / stacking | Fake correlations or double counts | Axis/stack semantics |
| Unreviewed public links | Exposed dashboards/data | Sharing/security checklist |
| UI edits on provisioned dashboards | Unexpectedly overwritten | Edit Git/provisioning source |
| Treating No data as access denied | Wrong security conclusion | Test auth/tenancy policies |
| Missing rollback plan | Prolonged dashboard outage | Revert + verification plan |

## 32. Deployment, Post-Deploy Verification, and Rollback

Work is not done upon merge. A dashboard can render fine in staging yet fail in production due to differing data source UIDs, plugin versions, labels, or permissions.

### 32.1. Pre-Deployment

Record dashboard version/commit, target Grafana instance/folder/UID, reviewer approvals, data source mappings, and test results. With provisioning tools, inspect planned changes—especially deletes or recreates.

### 32.2. Post-Deployment

1. Open the dashboard URL via its existing UID (if kept).
2. Verify variable defaults and data sources.
3. Compare request rate, error rate, and p95 against expectations.
4. Switch service/environment and test links to logs/traces.
5. Check query errors, permissions, and performance.
6. Verify critical dashboards remain in prominent positions.
7. Record the deploy timestamp for incident correlation.

### 32.3. When Regressions Appear

Roll back via the source of truth: revert the commit/release, redeploy, or restore the previous version through managed pipelines. Also check **whether external resources** (folder permissions, data source UIDs, backend policies) need reverting, as reverting a dashboard file alone does not undo them.

### 32.4. Do Not Use UI Rollbacks to Fight GitOps

If Git/provisioning continuously syncs, manual UI fixes get overwritten. For urgent hotfixes, teams need an explicit workflow to pause sync or commit the hotfix back to source and reconcile drift, depending on system capabilities.

### 32.5. Notify On-Call Responders

When dashboard names, layouts, SLIs, or links change, share a brief changelog with SRE/on-call and update runbooks. Dashboard changes carry operational impact even when application code stays untouched.

## 33. References

- [Grafana: Provisioning dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards) — managing dashboards from files/providers.
- [Grafana: Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/) — understanding structure and key fields in dashboard definitions.
- [Grafana: Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/) — variable types, interpolation, and chaining.
- [Grafana: Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — variable queries and `$__rate_interval`.
- [Grafana: Configure transformations](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — Join, Reduce, Organize fields, and data frames.
- [Grafana: Standard options and overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, axes, field options, and presentation semantics.
- [Grafana: Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/) — macro interpolation, context preservation, and drilldown.
- [Grafana: RBAC](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/) — role/resource permissions with edition/version notes.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) and [Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — selectors, rates, histograms.
- [Loki: LogQL](https://grafana.com/docs/loki/latest/query/) — log filters, parsers, and metric queries.
- [Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — span/trace query semantics.

Doc links and menu names depend on version/edition/plugins. Queries, dashboard UIDs, file paths, and data source UIDs in this lesson are **illustrative samples**, not pre-tested configs for a specific production system.

## 34. Key Takeaways

**Dashboard-as-code must be reviewed as a behavioral change to your observability system, not merely a JSON edit.** Before merging, confirm which operational question the dashboard answers; verify queries match SLIs, units, labels, and backends; test single/multi/All variables; and verify layout, transformations, axes, thresholds, and navigation from metrics to logs/traces.

Changes to `uid`, data source bindings, folders, and permissions ripple beyond the current panel. Dashboard JSON does not automatically hold all permissions; hidden variables or hidden fields never secure backend data. **Permissions must be enforced at Grafana/data source/backend layers**, verified with test data and authorized negative tests.

A sound workflow is **review source and rendered diff → classify risk → syntax/semantic tests → Grafana preview → permission checks → controlled merge → post-deploy verify → rollback if needed**. Declare a change safe and accurate only with recorded evidence; keep untested areas explicitly flagged rather than assuming correctness from a neat-looking chart.
