# Identifying Empty Variables, Circular Dependencies, and Expensive Variable Queries

> **Chapter:** Dashboard Variables  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

In Grafana, a dashboard can go blank simply because the **Service** selector lost a valid value; take forever to load because three variables scan overly broad label sets; or fail to update **Cluster** and **Service** as expected when **Environment** changes. This is not necessarily a PromQL, Loki, Tempo, or visualization bug—the failure can happen **before panels send queries**, during dashboard variable evaluation.

This lesson walks through diagnosing three failure classes: **empty variables**, **circular or misordered dependencies**, and **high-cost variable queries**. Using `environment → cluster → service` as a running example, we validate against Prometheus and examine nuances when panels also query Loki or open traces in Tempo.

**After this lesson, learners can:** inspect Preview values and variable queries; pinpoint whether a variable is empty due to missing data, filters, interpolation, permissions, or refresh; detect dependency cycles; rebuild chains cleanly one-way; evaluate cardinality and refresh frequency; and measure latency/load gains without compromising scope or incident triage.

## 1. Understanding the Lifecycle of a Dashboard Variable

A **dashboard variable** holds a value or set of values interpolated by Grafana into queries, titles, links, or supported settings. A **Query variable** fetches options from a data source; **Custom** or **Constant** variables define static values that downstream variables can still reference.

~~~mermaid
flowchart TD
    DS["Data source: Prometheus / Loki / other"] --> EV["environment: queries environment list"]
    EV --> CL["cluster: uses environment to filter"]
    EV --> SV["service: filters by environment and cluster"]
    CL --> SV
    EV --> P["Interpolated panel query"]
    CL --> P
    SV --> P
    P --> R["Metrics, logs, traces, or data links"]
~~~

For example, choosing `environment=staging` narrows the Cluster query. Choosing `cluster=stg-a` ensures Service lists only services **actually running in `staging/stg-a`**. Finally, panels apply all three selectors to preserve exact scope.

### Four Layers to Inspect in Order

| Layer | Question to answer | Evidence |
|---|---|---|
| **Source** | Do the data and labels genuinely exist? | Minimal Explore query; visible metadata/labels |
| **Variable definition** | Are type, data source, query, regex, refresh, and sort right? | Dashboard settings → Variables and Preview values |
| **Dependencies / state** | What is the parent selection, and did children update? | Reference diagram and toggling each control |
| **Panel / link** | Which values got interpolated into the query? | Query inspector/Inspect, panel output, and target URL |

**Never start by tweaking visualizations or adding `or vector(0)` in PromQL** when a dropdown is empty. Fix the root cause; masking gaps hides missing telemetry.

## 2. Identifying Symptoms Accurately: "Empty Variable" Means Different Things

A blank-looking dashboard can stem from very different states:

| Symptom | Initial diagnosis | Where to inspect |
|---|---|---|
| **Dropdown has zero options** | Query variable returned empty or Regex stripped everything | Variable query/Preview values, source, labels, permissions |
| **Dropdown has options, selection is blank** | Saved value became invalid or URL passed stale value | Current value/selection, refresh, URL params |
| **Dropdown has value, panel shows No data** | Panel query misses dataset or window lacks samples | Post-interpolation query, panel metric labels, Explore |
| **Dropdown shows only All** | Include All enabled despite zero underlying options | Preview values, custom all value |
| **Dropdown takes seconds to update** | Slow variable query or deep multi-tier chain | Request timing, cardinality, refresh settings |
| **Switching Environment makes Service flaky** | Missing parent filter or stale state | Dependency graph, selectors, refresh order |
| **Menu lists retired service** | Historical metadata/series linger or catalog is stale | Variable query time window and inventory source |
| **Query throws permission denied / timeout** | Query failed rather than returning empty | Data source/backend permissions and query duration |

Key distinction: **no options**, **no selected option**, and **no panel data** are three separate states. Gather evidence for each before editing.

## 3. Preparing Sample Data and Label Names

Suppose our lab has a catalog metric `service_catalog_info` with value 1 and labels `environment`, `cluster`, and `service`. This is an **illustrative metric for learning**—Grafana and Prometheus do not create it automatically.

| environment | cluster | service |
|---|---|---|
| staging | stg-a | checkout |
| staging | stg-a | payment |
| staging | stg-b | inventory |
| production | prod-east | checkout |
| production | prod-east | payment |
| production | prod-west | search |

In real systems, pick a metric or inventory source carrying **all three labels** and verify it in Explore before adapting examples. If metrics use `env`, `k8s_cluster_name`, or `service_name`, substitute real label names **consistently across all queries**.

### Querying Data Before Touching Variables

In **Explore → Prometheus**, run:

~~~promql
service_catalog_info
~~~

To view active combinations at a point in time:

~~~promql
count by (environment, cluster, service) (
  service_catalog_info
)
~~~

Both are **standard PromQL**, unlike `label_values(...)` in the **Query variable editor**. Check label names, values, and time range. If Explore shows No data, do not expect dropdowns to show the six rows above.

With `environment=staging` in the lab, this query:

~~~promql
service_catalog_info{environment="staging"}
~~~

must return staging series at the queried timestamp. If the metric only carries `env`, selectors using `environment` will not auto-map.

## 4. A Repeatable Process for Debugging Empty Variables

### Step 1 — Find Which Variable Goes Empty First

Open **Dashboard settings → Variables** (naming varies by version) and note names, types, and sources for all three:

~~~text
environment  (Query, Prometheus)
cluster      (Query, Prometheus; parent: environment)
service      (Query, Prometheus; parents: environment, cluster)
~~~

If `environment` is empty, debugging `service` first wastes time because its upstream input is broken. If `environment` is populated while `cluster` is empty, inspect **`cluster`'s query** first.

### Step 2 — Check Preview Values and Source Query

In the variable editor, inspect **Query type**, **Metric**, **Label**, **Regex**, **Refresh**, and **Preview of values / Preview values**. Example:

~~~text
label_values(service_catalog_info, environment)
~~~

This is **Classic query syntax for Grafana Prometheus Query variables**, not raw PromQL to paste into Prometheus's expression browser. In UIs with `Query type = Label values`, fill the corresponding metric/label inputs.

If Preview is empty, inspect series in Explore and verify metric/label spelling and permissions. An empty dropdown does not automatically mean Prometheus is broken.

### Step 3 — Strip Filters Incrementally to Isolate the Culprit

Suppose `cluster` uses:

~~~text
label_values(
  service_catalog_info{environment=~"${environment:regex}"},
  cluster
)
~~~

If `cluster` is empty, test progressively in a **lab/test query**:

~~~text
label_values(service_catalog_info, cluster)
~~~

and:

~~~text
label_values(
  service_catalog_info{environment="staging"},
  cluster
)
~~~

If unfiltered works and literal `"staging"` works, yet the variable-filtered query returns empty, **suspect interpolation or parent selection** rather than missing `cluster` data.

### Step 4 — Check Post-Processing Regex on Options

The variable's **Regex** field filters or extracts values from query output. For example, if `service` values are `checkout`, a regex requiring `-api$` discards every option.

To test, **temporarily clear the Regex field** in the variable editor and check whether Preview values reappear. Variable Regex **differs** from `=~` inside PromQL: one post-processes the dropdown list, while the other filters time series at query time.

### Step 5 — Check Refresh and Saved Selections

A variable may fetch new options while retaining a stale `current` selection that breaks panels. Pick a valid value, reload, and check the URL for stale `var-environment`, `var-cluster`, or `var-service` parameters. Test variable chains across five scenarios:

1. Fresh dashboard open from default URL.
2. Switching `environment` staging → production.
3. Picking a new cluster with a different service set.
4. Reloading and reopening previously shared links.
5. Shifting time ranges on time-dependent variables.

### Step 6 — Check Permissions and Backend Health

If Preview reports 403/permission denied, timeout, parser error, or rate limit, that is a **failed query**, not a valid empty list. Inspect Grafana/data source permissions, backend endpoints, logs/metrics where authorized, and org policies.

### Step 7 — Compare Against Post-Interpolation Panel Queries

If variables look populated yet panels show No data, open **Query inspector** on the panel and inspect what replaced each placeholder:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Metric and label names are illustrative; if HTTP metrics use `env` while the catalog metric used `environment`, panels return empty even though **Query variables** populate cleanly from the catalog.

### Step 8 — Document the Proven Root Cause

Write concrete findings: "Service variable was empty because its query filtered `cluster=stg-a` while Environment=production; after fixing the dependency and selecting a valid cluster, Preview values returned three services." Never write "Grafana cache bug" without concrete evidence of caching or stale responses.

## 5. Multi-Value, All, and Interpolation: Common Empty-Panel Culprits

With single-select, a selector can use:

~~~promql
environment="staging"
~~~

Once **Multi-value** or **Include All** is turned on, variables can hold multiple values. Prometheus usually needs a regex matcher:

~~~promql
environment=~"${environment:regex}"
~~~

`:regex` lets Grafana format selected values as a valid regex, escaping special characters. Using `=` with a multi-choice pattern like `(staging|production)` causes Prometheus to look for **that literal string**, usually returning empty.

### Three Questions to Ask About All

1. **Does All mean all variable options or all org data?** Depending on query filters, options may cover only a subset.
2. **Is a Custom all value configured?** Patterns like `.*` widen scope and can match missing/empty labels—keep tenant/environment filters intact.
3. **Do panels merge distinct groups?** Across multiple clusters, `sum by (service)` adds `checkout` across clusters into one line. Use `sum by (environment, cluster, service)` when separation matters.

### Bad Interpolation Example

Wrong when multi-select is active:

~~~promql
http_requests_total{service="$service"}
~~~

Proper for Multi-value in Prometheus:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

Always inspect the **interpolated query**, not just the template string. Formatters and escaping differ across Loki, SQL, URLs, and other plugins.

## 6. Detecting Dependency Cycles Between Variables

Grafana detects **referenced variables inside queries** and updates dependents when parents change. This works smoothly on a **directed acyclic graph (DAG)**.

### Valid Chain

~~~mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    E --> S["service"]
    C --> S
~~~

### Invalid Cycle

~~~mermaid
flowchart LR
    E["environment"] --> C["cluster"]
    C --> S["service"]
    S --> E
~~~

A cycle occurs when `environment` queries `service`, `service` queries `cluster`, and `cluster` queries `environment`. No independent root exists to begin evaluation.

Broken example:

~~~text
environment:
  label_values(service_catalog_info{service=~"${service:regex}"}, environment)

cluster:
  label_values(service_catalog_info{environment=~"${environment:regex}"}, cluster)

service:
  label_values(service_catalog_info{cluster=~"${cluster:regex}"}, service)
~~~

The cycle `environment → cluster → service → environment` (arrows show which variable feeds the next query) leads to unstable options, empty children, stale selections, or errors depending on version/type. **Never assume Grafana catches and blocks every cycle**—audit references yourself.

### Spotting Cycles with a Dependency Table

Map every variable:

| Variable | Referenced variables in definition | Direct dependency |
|---|---|---|
| `environment` | `$service` | `service` |
| `cluster` | `$environment` | `environment` |
| `service` | `$cluster` | `cluster` |

Trace: `environment` needs `service` → `service` needs `cluster` → `cluster` needs `environment` → **back to start**. That is a **cycle**.

Shorter cycles break just as badly: `cluster` referencing `service` while `service` references `cluster` is a 2-node cycle; a variable referencing itself is a self-cycle.

### Do Not Confuse Bidirectional Data Relations with Bidirectional Variable Queries

In live telemetry, services map to clusters and clusters map to services. **That does not mean two dropdowns should query each other.** Variable selection models a **navigation hierarchy** with an unambiguous starting point.

## 7. Breaking Cycles with a One-Way Chain

The reliable fix is designating a **root variable** and ensuring children only reference upstream parents:

| Variable | Sample variable query | Dependencies |
|---|---|---|
| `environment` | `label_values(service_catalog_info, environment)` | None |
| `cluster` | `label_values(service_catalog_info{environment=~"${environment:regex}"}, cluster)` | `environment` |
| `service` | `label_values(service_catalog_info{environment=~"${environment:regex}",cluster=~"${cluster:regex}"}, service)` | `environment`, `cluster` |

In **Grafana's Prometheus variable editor**, `label_values(...)` represents **Classic query**. If your editor uses **Query type = Label values**, enter Label, Metric, and selector fields and inspect interpolation on the live UI.

### Build Order in Practice

1. Create `environment` first; confirm Preview values succeed.
2. Create `cluster` next referencing `environment`; toggle both environments to verify.
3. Create `service` last referencing both `environment` and `cluster`.
4. Only wire panels after all three dropdowns work independently and together.

Never "break a cycle" by removing the `environment` filter from `service` in production if doing so lets environments mix. Keep identity scope inside **a valid one-way chain** instead of sacrificing semantic safety for extra dropdown items.

### What If Users Want to Search Starting from Service?

Build a **separate dashboard or search flow** starting at `service` and narrowing to `environment/cluster`, keeping edges strictly **one-way** from that new root. Or offer an independent `search_service` screen linking to scoped dashboards—never wire two dropdowns into mutual updates without precedence.

### Verifying Cycles Are Eliminated

Draw the **variable graph** on paper or Mermaid and verify a topological ordering where every parent precedes all children. If `environment, cluster, service` orders cleanly with no backward edges, the graph is acyclic. If any path loops back to its start, a cycle remains.

## 8. Distinguishing Dependency Cycles from Stale Refresh State

Sometimes the graph is already a valid DAG, yet child dropdowns appear stuck or empty due to refresh settings, missing data, or stale URL parameters.

| Situation | Cycle? | Verification step |
|---|---|---|
| `environment` references `service`, `service` references `environment` | **Yes** | Edit definitions to point one way |
| `cluster` references `environment`, `service` references both | **No** | Check source query, preview, and refresh |
| URL has `var-cluster=stg-a` while `environment=production` | **Not necessarily** | Re-select valid value and fix link |
| `service` empty because `cluster` holds deleted value | **Not necessarily** | Preview `cluster` options, catalog, and selection |
| Variable Regex strips all service names | **No** | Clear post-processing regex to confirm |
| Data source times out on load | **Not necessarily** | Measure query duration and inspect errors |

**Rule:** Prove cycles by inspecting **variable-to-variable references**, never merely because "the dropdown keeps going blank." A standalone variable can go blank from missing data with zero cycles.

## 9. Why Can a Query Variable Be Very Expensive?

Variable queries do not run only when someone clicks a dropdown. Depending on **Refresh**, dependencies, and interaction, they can fire on dashboard load, time-picker changes, or parent updates. In multi-tier chains, one `environment` change can cascade across `cluster`, `service`, and all panel queries.

### Cost Drivers

| Factor | Example | Consequence |
|---|---|---|
| **Overly broad scope** | `label_values(service_catalog_info, service)` across all environments | Lists irrelevant choices |
| **High-series metric** | Pulling labels from a metric split by pod, route, user, status | Expensive metadata scan and large payload |
| **High cardinality** | Variables for `request_id`, `trace_id`, `user_id` | Huge unusable dropdowns and data exposure risk |
| **Heavy `query_result`** | PromQL aggregating millions of series just for service names | Backend CPU spikes and latency |
| **Unnecessary refreshes** | Re-querying all variables on every time-range change | Wasteful backend requests |
| **Deep chains** | Environment → Cluster → Namespace → Workload → Service → Pod | Cascading query storms per change |
| **Broad Include All** | All generates regex spanning hundreds of services | Panel series counts and runtime explode |
| **Post-query Regex only** | Fetches everything from backend, then regex drops 99% | Backend still pays full metadata scan |
| **Concurrent viewers** | Auto-refreshing NOC wallboards | Multiplies backend and proxy load |

Never assume "one variable = one Prometheus query" everywhere. Plugins, metadata endpoints, caching, batching, retries, and APIs vary by version. To optimize reliably, **measure actual requests and latency**.

### Prometheus: Not All `label_values` Calls Cost the Same

Prometheus Query variables offer modes such as **Label names**, **Label values**, **Metrics**, **Query result**, and **Series query** (exact names vary by version). Some hit metadata APIs while others execute PromQL, and **Label values** behaves differently with or without a metric selector:

- `label_values(service, environment)` is not equivalent to `label_values(service_catalog_info, environment)` if `service` is not a real metric.
- Adding a **specific metric selector** clarifies semantics and often narrows the scan compared to fetching label values across all metrics.
- A post-processing Regex on options **does not guarantee** reduced metadata work inside Prometheus.
- `query_result(...)` is flexible yet runs full PromQL evaluation—avoid it as the default way to list names.

**Caveat:** narrowing with a selector reduces **returned values**, yet exact CPU/storage savings must be measured against your live backend.

## 10. Prioritized Variable Query Optimization

### 10.1. Pick a Lean Catalog Metric

Prefer an inventory metric or service catalog with **low-cardinality labels** sufficient for scoping:

~~~text
label_values(service_catalog_info, environment)
~~~

for the root variable, rather than scanning every time series across the cluster.

Verify catalog semantics: does the series stay alive while deployed or drop when traffic stops? How quickly do deleted services disappear? Making a stale catalog load faster **does not make it accurate**.

### 10.2. Filter Early Using Parent Variables

Overly broad `service` query:

~~~text
label_values(service_catalog_info, service)
~~~

Better:

~~~text
label_values(
  service_catalog_info{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}"
  },
  service
)
~~~

Confirm those selector labels **actually exist on the metric**, or the filter returns empty. In multi-tenant dashboards, enforce tenant permissions at the backend rather than relying on variable names.

### 10.3. Choose Refresh Deliberately

| Refresh | When justified | Risk if overused |
|---|---|---|
| **Never** | Nearly static options or externally controlled updates | Dropdown misses newly deployed services |
| **On dashboard load** | Environment/cluster/service catalogs changing on deploys | Fires refresh calls every time a dashboard opens |
| **On time range change** | Options genuinely depend on the viewed time window | Zooming 15m → 1h → 24h re-queries static catalogs needlessly |

Child variables **referencing parents** normally refresh when parents change via chained-variable logic. Refresh On time range change is a **separate mechanism**—never enable it just expecting dropdowns to update on Environment switches.

### 10.4. Do Not Use Query Variables for Fixed Lists

If `environment` has two stable team-governed values, a **Custom variable** (`staging,production`) saves a root metadata query. Keep `cluster` and `service` as Query variables when they change dynamically. Moving everything to Custom **trades freshness for fewer queries**, which is not always a win.

### 10.5. Curb Cardinality and Panel Series Counts

Picking `service = All` across hundreds of services causes every panel to fire huge queries. Consider:

1. Requiring **one Environment** first.
2. Defaulting to **one Cluster** on investigation dashboards.
3. Scoping services by team or namespace.
4. Separating high-level overview dashboards from deep drilldown dashboards.
5. Sizing panel counts, series counts, and auto-refresh intervals to backend capacity.

Never silently truncate services to "first 100" without stating the rule—you might hide the exact failing service. If using `Top N`, document the ranking metric and time window.

### 10.6. Leverage Caching or Provisioning Carefully

Depending on version/plugin, Grafana or backend caching lowers repeated load while introducing **TTL/staleness trade-offs**. Never skip validating new catalog entries because caching is enabled. For Git/JSON-provisioned dashboards, version-control and review variable definitions, refresh modes, `includeAll`, and defaults.

**Optimization rule:** reduce **queried scope**, cut **unnecessary refreshes**, then consider caching and UX tuning. Never swap a dynamic Query variable for a Constant just for speed if it leaves stale data.

## 11. Measure Real Cost Instead of Guessing

### Metrics to Record

| Measure | How to observe (where permitted) | Significance |
|---|---|---|
| **Preview values duration** | Run directly in variable editor | Wait time during editing |
| **Variable requests** | Permitted browser/diagnostic tools, proxy logs | Endpoint, payload, response time |
| **Backend query duration** | Prometheus/Loki query metrics/logs if configured | Cost at the storage engine |
| **Returned option count** | Preview values, post-regex dropdown | Dropdown size users must navigate |
| **Refresh frequency** | Toggle environment/time range and count requests | Load from dependencies/cadence |
| **Panel series count** | Query inspector / Inspect | Multi-value/All fan-out on panels |
| **Scope accuracy** | Check `environment/cluster/service` labels | Speed never excuses wrong scope |

**Distinction:** Panel Query inspector shows **panel queries**, not necessarily every request fetching **variable options**. To measure variables, rely on Preview and permitted network/source diagnostics. Never assume the backend got faster solely because a panel painted quicker.

### Controlled A/B Comparison

1. Record Grafana version, data source, variable count, time range, `environment/cluster/service` selections, and panel count.
2. Measure baseline load/switching several times **under identical conditions**, noting duration and request counts.
3. Change **one variable**: e.g., narrow `service` from unfiltered `label_values(metric,service)` to `environment` + `cluster` selectors.
4. Re-measure the exact same cases and confirm **all valid options remain present**—faster yet incomplete is a regression.
5. Test parent switches, page reloads, legacy URLs, and Multi-value/All.
6. Declare improvement only across repeated runs; warm/cold caches, backend load, and retries skew single measurements.

**Illustrative recording format (not a Grafana benchmark):**

| Configuration | Service options | Measured preview time in sample lab | Correct scope? |
|---|---:|---:|---|
| Unfiltered `service` label | 3,000 | 2,400 ms | No |
| Filtered by `environment` | 750 | 850 ms | Incomplete |
| Filtered by `environment` + `cluster` | 42 | 210 ms | Yes |

Never treat illustrative numbers as guaranteed timings; live results depend heavily on cardinality, endpoint type, caching, network latency, and Prometheus load.

## 12. Combined Failure Example: Empty Dropdowns and a Phantom Cycle

**Scenario:** An operator picks Production, sees Cluster go blank and then Service go blank, and suspects "a dependency cycle" because earlier Service edits seemed to change Environment.

### Initial Definitions

~~~text
environment:
  label_values(service_catalog_info, environment)

cluster:
  label_values(service_catalog_info{environment=~"${environment:regex}"}, cluster)

service:
  label_values(service_catalog_info{environment=~"${environment:regex}",cluster=~"${cluster:regex}"}, service)
~~~

**There is no cycle here.** Cluster may be empty because the catalog lacks production clusters, a stale `current` selection persisted, or `environment` interpolated a value missing from the metric.

### Verify Against Live Data

1. In Explore, check whether `service_catalog_info{environment="production"}` returns series.
2. In the variable editor, check Preview values for `environment` and `cluster`.
3. If literal `production` yields clusters while variable-interpolated does not, debug interpolation and `current` value.
4. If `cluster` has options while `service` is empty, inspect the `cluster` selector and post-processing regex.
5. Only if changing one variable causes **a parent variable's query** to reference a child variable is there a true cycle to fix.

**Conclusion:** UI state changing unexpectedly is not proof of a cycle; only **circular query references** prove a dependency cycle.

## 13. Loki, Tempo, and Multiple Data Sources

### Loki: Label Variables Can Also Be Expensive

With Loki stream labels `environment`, `cluster`, and `service`, a Query variable uses Loki's **Label values** query mode (or plugin equivalent). Conceptually, panels filter stream selectors like:

~~~logql
{environment=~"${environment:regex}",cluster=~"${cluster:regex}",service=~"${service:regex}"}
~~~

That snippet is an **illustrative LogQL panel stream selector**; Loki's variable editor uses dedicated fields (Label values, Stream selector, Label) rather than pasting a panel stream selector everywhere.

Scanning huge stream/label indexes in Loki is costly. Never create dropdown variables for high-cardinality fields like `request_id`, `trace_id`, or `session_id`, and keep sensitive fields out of menus. When logs panels show No data, inspect real Loki labels and time ranges—never assume Loki shares Prometheus's `service` label.

### Tempo: Trace Attributes Do Not Automatically Populate Prometheus Menus

Tempo uses `resource.service.name`, span names, and attributes, which do not automatically equal Prometheus's `service` label. When passing a Prometheus-backed `service` variable into **Tempo/TraceQL**, map to the right attribute and check version syntax.

Use `trace_id` links in logs to jump straight to individual traces; **never build dropdowns listing every trace ID** due to extreme cardinality and poor triage ergonomics.

### Data Source Variables and Cross-Context Risk

When dashboards also let users pick the data source via a variable, **the chosen source** alters both option lists and panel queries. Verify:

1. Which Query variables use fixed sources vs. the Data source variable?
2. Is there a reverse dependency where the Data source variable depends on a Query variable reading from itself?
3. Do sources share label names yet differ in semantics or permissions?
4. Do links to Explore or other dashboards carry the right time range, environment, and permissions?

**Variables do not grant permissions.** Hiding Production from a dropdown never prevents someone authorized on the data source from querying Production directly. Enforce permissions in Grafana/backend/tenant policies.

## 14. Systematic Diagnostic Scenarios

### Scenario A — Zero Options in Cluster

**Facts:** `environment=staging` appears in menu; `cluster` is empty.

| Check | If true | Conclusion |
|---|---|---|
| `service_catalog_info{environment="staging"}` has series in Explore | True | Data source has telemetry |
| `label_values(service_catalog_info,cluster)` returns options | True | `cluster` label exists |
| `cluster` query with literal `staging` returns options | True | Literal filter is valid |
| `cluster` query with `${environment:regex}` returns empty | True | Suspect interpolation / current value / regex |
| Clearing post-processing Regex brings options back | True | Option-filtering regex caused empty list |

Avoid rewriting the whole dashboard; isolate **the exact point** where data turns empty.

### Scenario B — Two-Node Cycle

~~~text
cluster: label_values(service_catalog_info{service=~"${service:regex}"}, cluster)
service: label_values(service_catalog_info{cluster=~"${cluster:regex}"}, service)
~~~

Both variables reference each other. Pick **`cluster` as parent**, drop the `service` reference from `cluster`, and keep `service` filtered by `cluster` (and `environment` if present). Verify the clean chain before enabling Multi-value/All.

### Scenario C — Dashboard Slows Under All

**Facts:** single-service load is fast; picking All spawns thousands of panel series.

1. Separate latency in **variable requests** from **panel queries**.
2. If variable requests lag, narrow option selectors and adjust Refresh.
3. If panel queries lag, curb selected services/clusters, tune aggregation/cardinality, relax auto-refresh, and trim panels.
4. Never swap `rate()` for an inaccurate expression or strip `environment` (mixing prod and staging) just for speed.
5. Re-measure and document real scope.

### Scenario D — Variable Has Options, Wrong Default Selected

**Facts:** `cluster` shows `prod-east` while dashboard is on `staging` after opening an old bookmark.

This is likely **selection state**, not an options query failure. Check `var-cluster` in the URL, current options, parent-change refresh, saved dashboard selection, and Grafana version. Switch to a valid cluster, inspect post-interpolation panel queries, and fix links/saved defaults if it recurs.

## 15. Lab Exercise: Evidence-Based Root Cause Analysis

**Scenario:** In a lab environment, dashboard `Service overview` has `environment`, `cluster`, and `service`, a Prometheus Time series panel, and optionally a Loki Logs panel. Edit only your practice dashboard—**never** alter production dashboards or unrelated files.

### Preparation

- A queryable Prometheus data source with a catalog metric carrying all three labels (or an equivalent live metric).
- Several verified Environment–Cluster–Service combinations.
- Permissions to edit dashboards and check Variable settings/Preview values (plus permitted request-timing diagnostics).
- If using Loki/Tempo, note label/attribute mappings for cross-signal tests.

### Part A — Diagnosing Empty Variables

1. Tabulate six real or sample lab combinations.
2. Create root `environment`, inspect Preview values, and record results.
3. Create `cluster` dependent on `environment`, verify it works, then **deliberately misspell the label name** to observe an empty dropdown.
4. Restore the real label, then apply a non-matching post-processing Regex to distinguish both empty causes.
5. Create `service` dependent on `environment/cluster`, toggle parents, and verify `service`.
6. Open a URL passing an invalid/incompatible cluster and explain the resulting state (without assuming identical behavior across all Grafana versions).

### Part B — Detecting and Breaking Cycles

7. Draw the dependency graph of the working three variables; confirm valid topological order.
8. **In a lab copy of the dashboard**, add a reference from `environment` back to `service` to form a cycle.
9. Record evidence: definitions, reference graph, and UI behavior. Do not force infinite loops; if the UI blocks the cycle, document the guard.
10. Restore the one-way design and verify all three dropdowns work across all lab combinations.

### Part C — Measuring and Optimizing Cost

11. Compare unfiltered `service` query vs. `environment` + `cluster` filtered query. Record option counts and actual wait times, even if modest.
12. Switch Refresh from `On dashboard load` to `On time range change` on a lab copy, change time ranges several times, and record extra requests if observable.
13. Enable Multi-value/All on `service` and inspect series counts and query times in Inspector to separate variable bottlenecks from panel bottlenecks.
14. Finalize a configuration with **accurate options, valid queries, and acceptable cost**—never drop valid services just to speed up menus.
15. If Loki exists, verify Logs panel uses real labels. If Tempo exists, verify a trace link respecting scope and permissions.

### Evidence Table to Submit

| Evidence | Passing criterion |
|---|---|
| Source telemetry | Confirmed live metrics/labels in the lab |
| Empty variables | Separates Preview no options, blank current value, and panel No data |
| Valid variable query | `label_values`/Label values and selectors interpolate cleanly |
| Cycle | Wrong graph drawn with loop clearly traced |
| Cycle broken | Valid `environment → cluster → service` order restored |
| Query cost | Option counts / real timings recorded (or measurement limits noted) |
| Multi-value/All | No env/cluster mixing; series counts bounded reasonably |
| Refresh | Explains `On dashboard load` vs. `On time range change` trade-offs |
| Signal links | Scope, timestamp, and permissions intact across signals |
| Conclusion | Separates proven root causes from hypotheses and unknowns |

### Self-Assessment Questions

1. The `service` dropdown is empty yet Explore shows HTTP traffic. Which layers must you check first?
2. Why does seeing options in Preview values not guarantee panels will show data?
3. Is `label_values(metric,label)` standard PromQL executed natively by Prometheus?
4. If the variable editor's Regex strips all options, will increasing scrape frequency fix it?
5. How does proving a **dependency cycle** differ from proving an **empty variable**?
6. How do you fix the cycle `environment → cluster → service → environment` by picking a root?
7. What does `service=~"${service:regex}"` do when Multi-value/All is active?
8. Why must `:regex` and `=~` be used only in matching contexts rather than pasted verbatim into SQL?
9. Can a Query variable consume backend resources even before a user opens its dropdown?
10. Does post-query Regex filtering guarantee Prometheus avoided scanning underlying metadata?
11. How do you tell whether dashboard lag comes from a Query variable or panel queries?
12. How can selecting All on `cluster` affect `sum by (service)` aggregations?
13. When a URL carries stale variables, what should you check before assuming source data vanished?
14. Why must dashboard variables never act as the fence preventing users from viewing production?

## 16. Operational Dashboard Checklist

1. **Verify sources:** catalog metrics, labels, and permissions genuinely exist.
2. **Separate three symptoms:** no options, no selection, and panel No data.
3. **Debug root to leaves:** fix `environment` before `cluster` and `service`.
4. **Check queries and Preview:** drop selectors/Regex one by one to find what emptied results.
5. **Keep dependency graphs acyclic:** every Query variable references only upstream parents.
6. **Use Multi-value/All intentionally:** verify regex interpolation and data scope.
7. **Optimize at backend scope:** filter by `environment/cluster` and query low-cardinality catalog metrics.
8. **Refresh only when justified:** avoid re-querying static catalogs on every time-range change.
9. **Measure real requests/latency:** never infer backend speed solely from a shorter menu.
10. **Separate variable cost from panel cost:** All may be cheap for a dropdown yet expensive across panel queries.
11. **Keep cross-signal accuracy:** map Loki labels and Tempo attributes, preserving time ranges and permissions.
12. **Never confuse variables with security:** enforce authorization and tenant isolation in Grafana/backend.
13. **Test changes thoroughly:** refresh, stale URLs, new/retired series, source errors, cardinality, and provisioning updates.

**Takeaway:** A healthy dashboard variable **returns valid options, sits inside an acyclic dependency chain, and refreshes at sustainable cost**. Empty variables demand tracing from source to selection; dependency cycles require redesigning one-way chains; slow queries require measurement and scope pruning. Any of the three can stall or corrupt an incident dashboard even while Prometheus, Loki, and Tempo ingest data normally.

### Official References

- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Variable syntax and advanced formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Dashboard variables overview](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
