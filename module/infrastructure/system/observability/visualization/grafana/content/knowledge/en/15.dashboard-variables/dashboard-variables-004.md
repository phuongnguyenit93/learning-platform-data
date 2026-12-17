# Controlling Variable Refresh Timing and Ordering

> **Chapter:** Dashboard Variables  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Context:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on **when dashboard variable option lists refresh**, **how dependent variables are ordered**, and **how to verify that behavior in Explore, panels, links, and provisioned dashboards**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a **variable's current selection**, the **options returned by the variable query**, **variable refresh**, **dashboard/panel refresh**, and **underlying telemetry collection intervals**.
2. Explain the three common **Query variable** refresh modes—**Never**, **On dashboard load**, and **On time range change**—along with version/plugin caveats.
3. Determine when to re-query variable lists as users **switch environment, job, service, region**, or adjust the time picker.
4. Structure chained dependencies **environment → cluster → namespace → service → instance**, order them intuitively, and prevent dependency cycles.
5. Use variables in PromQL with valid label filters, choosing proper interpolation for **single-value**, **multi-value**, and **Include All**.
6. Explain the difference between **variable display order on the dashboard**, **option sort order inside a dropdown**, and **query execution dependency order**.
7. Reduce expensive variable queries, excessive options, high-cardinality labels, and stale selections that cause panels to return **No data**.
8. Verify variable behavior in Grafana by checking dropdowns, panel queries, Explore, Query Inspector, and time-range change tests.
9. Preserve variable context across data links from Prometheus to Loki/Tempo while respecting data source permissions and schema boundaries.
10. Propose auditable configurations and practice scenarios when dashboards are saved, shared, provisioned, or cloned.

**Guiding question:** "When a viewer changes a filter, which **option lists** must Grafana refresh, in what **dependency order**, and at what **moment**, so panels never display data from a stale scope?"

## 2. Framing the Problem: "Refresh" Has Multiple Meanings

A checkout operations dashboard has these dropdowns:

- **environment:** `prod`, `staging`, `lab`;
- **cluster:** clusters within the selected environment;
- **namespace:** namespaces within the cluster;
- **service:** services within the namespace;
- **instance:** currently active instances of the service.

An on-call engineer switches **environment from staging to prod**. At least three things may need to happen:

1. **Cluster options** must update to reflect clusters in `prod`.
2. Once cluster updates, **namespace, service, and instance** options depending on it must refresh.
3. **Panels** must re-run their queries with the new variable combination.

None of these three actions means **Prometheus scrapes metrics faster** or **Loki/Tempo ingests logs/traces again**.

### 2.1. Four Distinct Update Cadences

| Mechanism | What gets refreshed? | Example | What it does NOT do |
|---|---|---|---|
| **Variable query refresh** | Dropdown options from data source/query | Re-query job or service list | Does not force exporters to emit metrics |
| **Dependent variable update** | Options of a variable whose query references a parent | Pick new job → instance list updates | Does not alter data source access permissions |
| **Dashboard auto-refresh** | Panel queries re-run on the dashboard schedule | Every 30s fetch latest RPS/5xx | Does not automatically re-run every dropdown query |
| **Telemetry collection/ingestion** | Raw data ingested into the backend | Prometheus scrapes every 15s; Loki ingests logs | Not controlled by variable placement on a dashboard |

**Also separate:** Time series query step, `rate(...[5m])` window, and variable refresh timing are independent durations. Changing dashboard refresh intervals does not change scrape intervals.

## 3. Variable Types That Affect Refresh Options

Grafana supports several variable types, with exact names and UI placement varying by version. Not all types expose the same Refresh settings.

| Variable type | Options source | Use case | Key considerations |
|---|---|---|---|
| **Query** | Query to data source | Lists of jobs, services, regions, instances | Refresh policy, dependencies, query cost |
| **Custom** | Author-entered list | `environment=lab/staging/prod` | No backend query needed to refresh list |
| **Constant** | Fixed config value | Consistent org/metric prefix | Not a dynamic backend list |
| **Text box** | Viewer-entered text | Controlled filter or ID | Must validate/escape; can cause query errors |
| **Data source** | List of matching data sources | Pick Prometheus/Loki source | Source type, permissions, label schemas |
| **Interval** | Configured time intervals | Viewer-selectable window/resolution | Distinct from refresh interval |
| **Ad hoc filters** | Plugin-supported label/field filters | Filter a group of panels/dashboards | Behavior depends on data source/plugin |

**This lesson focuses on Query variables**, as their options vary across environments, labels, and time. For Custom and Constant variables, authors modify definitions in config rather than expecting backend updates.

### 3.1. Three Parts of a Query Variable

Suppose a **job** variable reads from Prometheus:

- **Variable name:** `job`.
- **Options query:** e.g., Query type `Label values`, metric `up`, label `job`.
- **Current value:** `api`, `checkout`, or a set of jobs.
- **Refresh policy:** `Never`, `On dashboard load`, or `On time range change` per UI.
- **Other settings:** sort, regex filter on results, multi-value, Include All, hide/show.

**Changing the current selection** and **re-fetching the entire options list** are separate operations. A viewer can pick from already-loaded options; picking an option does not necessarily re-query that variable itself, though it may trigger **child variables** to re-query.

## 4. Three Refresh Modes for Query Variables

Grafana's Query variable editor typically offers three modes (exact labels vary by release):

| Refresh | Purpose | Good fit | Do NOT interpret as |
|---|---|---|---|
| **Never** | Do not proactively refresh options on load or time-picker triggers | Near-static catalog or very costly query | "Child variable never updates when parent changes" |
| **On dashboard load** | Refresh options when opening/loading the dashboard | Jobs, clusters, services changing with deploys | "Re-runs every 30s during panel auto-refresh" |
| **On time range change** | Refresh when the time picker changes, while also ensuring valid options on load | Top services by traffic within the viewed window | "Auto-syncs with every newly scraped sample" |

Query dependencies like **job → instance** can cause Grafana to refresh the child variable whenever `job` changes, **regardless of the load/time-range refresh option**. Exact plugin behavior, caching, and selection re-validation can differ; always verify on your target version.

### 4.1. Never: Knowing the Risk of Stale Lists

A Custom variable `environment` (`prod/staging/lab`) is fixed and needs no backend query on load. By contrast, a Query variable `instance` populated from service discovery with Refresh = `Never` can go stale as pods roll over.

With a Query variable set to `Never`:

- The list may reflect saved options or options loaded in another session, depending on the environment.
- **There is no guarantee** options reflect current backend state upon opening the dashboard.
- If its query references a parent variable, Grafana may still refresh it when the parent changes via chained-variable logic.
- Avoid using `Never` on fast-changing lists just to save queries if it leads responders to pick deleted instances.

**Appropriate when:** the catalog is nearly immutable and verified, or users have an explicit refresh mechanism without needing automatic updates.

### 4.2. On Dashboard Load: Refreshing When the Dashboard Opens

When a viewer opens the dashboard, Grafana executes the configured options query.

For example, Prometheus `job` changes with service discovery but does not fluctuate constantly while someone watches a single dashboard session. **On dashboard load** gives a fresh starting list on every open.

Benefits:

- Reduces risk of stale options carried over from earlier sessions.
- Well suited for services, jobs, and clusters that change at deployment pace.
- Avoids re-querying options just because the viewer pans the time picker back a week, when the list is not time-dependent.

Risks:

- If a service is created **after the dashboard was loaded**, it may not appear in the dropdown without another refresh trigger.
- Deep variable chains can increase dashboard load time while waiting on sequential queries.
- Panel auto-refresh should not be assumed to re-query variable options on the same cadence.

### 4.3. On Time Range Change: Options Tied to the Viewed Window

Best suited when **options genuinely depend on the time range**, such as "top 5 services by request volume in the selected window" or "routes seen during an incident window".

Classic Prometheus variable query example (runs only if metric and labels exist):

~~~text
query_result(
  topk(
    5,
    sum by (service) (
      increase(http_requests_total{
        environment=~"${environment:regex}"
      }[$__range])
    )
  )
)
~~~

With Grafana classic variable queries, a Regex field can extract the service name from the result, e.g.:

~~~text
/service="([^"]+)"/
~~~

Meaning:

- **$__range** ties the `increase` window to the dashboard's time picker.
- Switching from **Last 1h** to **Last 24h** can change the Top 5 list.
- `environment` is the parent variable; switching `environment` should also refresh the list.
- Missing data, insufficient counter samples, or mismatched labels can leave the list empty.

**Warning:** This query is significantly heavier and more complex than reading a simple label list. Never deploy dynamic Top-N queries as default dropdowns across hundreds of dashboards/panels without evaluating backend load.

### 4.4. Important Note on "On Time Range Change"

When the time picker uses **Last 1h**, the relative window end advances with wall-clock time, yet variable refresh behavior during auto-refresh can differ from when a user **explicitly changes the time range**. Never assume "10s auto-refresh definitely re-runs every Query variable"; verify via Query Inspector, observed requests, and plugin capabilities.

## 5. Trigger Table: What Changes What?

| Action | Typical effect | What to check |
|---|---|---|
| Open dashboard | Variables with load/time policies initialize; panel queries run | Correct defaults, data source, and populated options |
| Change **job** | Dependent panel queries re-run; `instance` variable referencing `job` updates | Does child query have the right matcher? |
| Change **environment** | Dependent cluster/service/namespace lists refresh along the chain | No stale selection retained from old environment |
| Change time picker | Panels shift range; variables set to `On time range change` refresh | Are time-dependent macros/options semantically right? |
| Dashboard auto-refresh 30s | Panels re-run on the dashboard schedule | Do not assume dropdown options always re-query |
| Re-select same option | Typically no meaningful data change | Do not rely on this as a "cache reset button" |
| New pod/instance spins up | Backend gradually ingests new series/labels | Does dropdown policy pick up the change? |
| Switch data source variable | Dependent Query variables and panels use the new source | Do both sources share label schemas and permissions? |
| Save/clone dashboard | Defaults and variable configs persist per dashboard behavior | Does recipient have matching data source UID and permissions? |

These descriptions reflect **typical behavior**, not a substitute for testing on your specific Grafana version and data source. Keep an empirical observation table in your lab environment.

## 6. Variable Ordering: Three Different Kinds of "Order"

### 6.1. Display Order Across the Variable Bar

Variable order is adjusted in **Dashboard settings / Variables** (or equivalent editor).

Sensible example:

~~~text
[Environment ▼] [Cluster ▼] [Namespace ▼] [Service ▼] [Instance ▼]
~~~

Viewers read left to right: pick a broad scope, then narrow down. On smaller screens, order also matters when dropdowns wrap onto multiple rows.

**Never place Instance before Environment** if the instance list only makes sense after choosing an environment. Users might see stale instance names from another region before realizing which environment they depend on.

### 6.2. Option Order Inside a Dropdown

This is the per-variable **Sort** setting, separate from the ordering between variables.

Examples:

- `environment` displays `prod/staging/lab` in organization-defined order;
- `service` sorted alphabetically ascending;
- `instance` sorted A to Z;
- top services by traffic need **metric-based ordering**, not alphabetical sorting.

If a Query variable uses `topk(5)` to pick five services by traffic, yet the dropdown sorts alphabetically, **the Top 5 set remains accurate**, while **the display order no longer reflects traffic rank**. State sorting criteria clearly whenever ranking matters to viewers.

### 6.3. Dependency Order Among Query Variables

This is the logical structure: child variables consume parent values in their queries.

Example:

~~~mermaid
flowchart LR
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance"]
    E --> S
    C --> S
    E --> I
~~~

Grafana generally detects references to parent variables in queries and updates dependents when parents change. Still, for **readability and debuggability**, order variables visually from parent → child. Naming, services, and dependency graphs must stay aligned.

**Avoid cycles:** A depends on B, and B depends on A. That is not a valid drill-down filter. When evaluation order becomes indeterminate, dashboards suffer refresh loops, empty lists, or unsupported errors.

## 7. Designing Cycle-Free Variable Chains

A straightforward workflow:

1. Identify the **top-level variable**: `environment` or `datasource`.
2. Document actual labels present across metrics, logs, and traces.
3. Draw dependency arrows: which variable needs which variable's value.
4. Place parents **before** children in the dashboard UI.
5. Keep child variable queries **dependent only on necessary parents**; avoid tangled cross-references.
6. Set refresh policies based on **volatility** and **time-range dependence**.
7. Configure sorting and defaults per variable, then test changing parents across three cases: options present, no options, data source error.
8. Save the dashboard, reopen it, and cross-check results against Explore.

### 7.1. Multi-Service Variable Tree Example

| Variable | Type | Depends on | Options source | Suggested Refresh |
|---|---|---|---|---|
| `environment` | Custom or Query | None | `prod/staging/lab` | If Custom: static list; if Query: On dashboard load |
| `cluster` | Query | `environment` | `cluster` label within `environment` | On dashboard load; parent change triggers update where supported |
| `namespace` | Query | `environment`, `cluster` | `namespace` label within `cluster` | On dashboard load |
| `service` | Query | `environment`, `cluster`, `namespace` | Services within selected scope | On dashboard load (or On time range change if time-dependent) |
| `instance` | Query | `service` and parent scope | Active target instances | On dashboard load; consider refresh when list churns |
| `incident_service` | Query | `environment`, time range | Top failing services in window | On time range change |

Not every data source exposes every label. Use a stable inventory metric if available, or trim variables rather than writing queries against nonexistent labels.

### 7.2. Why Ordering Prevents Wrong Selections

An operator selects:

~~~text
environment=prod
cluster=cluster-a
namespace=payments
service=checkout
instance=pod-17
~~~

Then switches `environment=staging`. If `cluster/service/instance` lists fail to refresh properly, panels may query **staging + a production pod**, returning **No data**. Viewers might mistakenly think staging is experiencing an outage.

A sound design steers child selections to valid sets, surfaces an empty state when no compatible options remain, and avoids silently querying stale combinations.

## 8. Configuration Steps in Grafana

Menu paths differ by version; typically open a dashboard and navigate to **Edit / Settings / Variables** or the equivalent section.

### 8.1. Create the Parent Variable

1. Open the test dashboard and go to Variables.
2. Add variable `environment`.
3. Choose **Custom** if the standard list is `prod, staging, lab`, or **Query** to pull from the data source.
4. Set a clear display label such as **Environment**.
5. Pick a safe default—usually `lab` or `staging` in training environments.
6. Evaluate **Multi-value / Include All** intentionally; do not enable them merely because the UI offers them.

### 8.2. Create Child Variables

1. Add `job` or `cluster` matching your source labels.
2. Pick the right Prometheus data source.
3. Write the options query referencing the parent variable.
4. Pick an appropriate **Refresh** setting.
5. Configure option sort, default, and list limits if needed.
6. Add `instance` referencing `job`/`cluster`.
7. Drag/order variables parent-before-child in the UI.
8. Save, reopen the dashboard, and switch the parent to prove child lists update.

### 8.3. Verify Results Live

While editing a Query variable, Grafana usually offers **preview of values/options** or an equivalent result view. Treat that only as a preliminary check.

Also verify:

- Option sets match real labels in Prometheus.
- Options update when the parent changes.
- How panels handle the empty state when no options exist.
- Whether the variable refreshes as needed when the time range changes.
- Saved defaults remain valid upon reopening.

Do not assume every Grafana version names buttons **Preview** or **Apply** identically; the goal is performing equivalent verification.

## 9. Minimal Prometheus Practice: Job → Instance

Start with two variables very likely to exist in any lab, since Prometheus normally exposes the **up** metric with **job** and **instance** labels.

### 9.1. Prerequisites

Grafana must connect to a Prometheus data source that you have permission to query. If Prometheus has no targets, querying **up** may return empty; document the missing dependency rather than inventing jobs/instances.

In Explore:

~~~promql
up
~~~

Inspect actual **job** and **instance** labels and select a time window containing samples.

### 9.2. The `job` Variable

- **Name:** `job`.
- **Type:** Query.
- **Datasource:** lab Prometheus.
- **Query type:** Label values, metric **up**, label **job**, or Classic query if supported:

~~~text
label_values(up, job)
~~~

- **Refresh:** On dashboard load.
- **Sort:** Alphabetical ascending for easier lookup.
- **Multi-value:** Optional for practice, but requires regex matchers in child queries.

Even if the source only has the `prometheus` job, that is enough to verify dependency wiring. A single-item list does not mean the variable is broken.

### 9.3. The `instance` Variable Dependent on `job`

- **Name:** `instance`.
- **Type:** Query.
- **Datasource:** same Prometheus.
- **Query:** Label values from `up` filtered by `job`; in Classic query:

~~~text
label_values(up{job=~"${job:regex}"}, instance)
~~~

- **Refresh:** On dashboard load.
- **Sort:** By instance.
- **Display order:** place `instance` **after** `job`.

**Matcher explanation:** `=~` suits `job` when Multi-value or Include All is active; `${job:regex}` builds a safely formatted regex for selected label values via Grafana templating. If strictly single-value without regex needs, equality matching can be simpler, provided it stays aligned with Multi-value settings.

### 9.4. Verification Panel

Time series or Stat query:

~~~promql
up{
  job=~"${job:regex}",
  instance=~"${instance:regex}"
}
~~~

Behavior to observe:

1. Select job A; the `instance` dropdown shows only A's instances.
2. Select job B; the `instance` list updates for B.
3. If B has only one instance, the dropdown reflects that exact count.
4. When a job has no samples, distinguish missing options from query No data.
5. Reopen the dashboard to confirm defaults and refresh behavior work as expected.

**Do not assign unit requests/s to the `up` metric.** It is a target scrape-status gauge, not traffic.

## 10. Extension: Environment → Cluster → Service

Assume Prometheus has metric `http_requests_total` with consistent labels `environment`, `cluster`, and `service`. This is an **illustrative schema**, not mandatory labels across all deployments.

### 10.1. `environment` from Metric Labels

If not using Custom:

~~~text
label_values(http_requests_total, environment)
~~~

For a Query `environment` variable, pick **On dashboard load** when environments may change over time without depending on the selected time range.

### 10.2. `cluster` Dependent on `environment`

~~~text
label_values(
  http_requests_total{
    environment=~"${environment:regex}"
  },
  cluster
)
~~~

When `environment` changes, `cluster` re-queries per parent value if Grafana detects the dependency. Place `cluster` after `environment`.

### 10.3. `service` Dependent on `environment` and `cluster`

~~~text
label_values(
  http_requests_total{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}"
  },
  service
)
~~~

Place `service` after `cluster`. If `namespace` exists and metrics carry a reliable `namespace` label, you can insert `namespace` between `cluster` and `service` with corresponding parent filters.

### 10.4. Panel Using the Variable Chain

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}",
    service=~"${service:regex}"
  }[5m])
)
~~~

Meaning: requests/second (5m rate) by service within the chosen environment and cluster. When metrics, labels, or filters are missing or invalid, panels can show No data; investigate source and selections rather than calling it throughput=0.

### 10.5. Choosing the Right Metric for Option Lists

In production, pulling services solely from an HTTP request counter can **miss services with zero traffic**, background-job services, or newly deployed services awaiting samples. If a stable inventory metric or service-discovery source exists, prefer it for option lists.

Do not pick a metric merely because its name sounds intuitive; verify its actual coverage in the live environment.

## 11. Time-Dependent Variable: Top Services in the Selected Window

A different requirement from a static service list is "show only the highest-traffic services within the currently viewed time range."

### 11.1. Time-Dependent Options Query

Classic Query example in Grafana:

~~~text
query_result(
  topk(
    5,
    sum by (service) (
      increase(http_requests_total{
        environment=~"${environment:regex}"
      }[$__range])
    )
  )
)
~~~

This variable can be named `top_service`. In the Regex field, an example extracting the `service` label is:

~~~text
/service="([^"]+)"/
~~~

Verify your specific Grafana version and `query_result` output format; do not assume every backend returns identical text and label formatting.

### 11.2. Why Use "On Time Range Change"?

- The Top 5 services over Last 15m differ from Last 24h.
- A past incident may involve a service active only on that day.
- If the list fails to refresh on time range changes, viewers may inspect last week's outage using today's Top 5 services.
- Widening the query window increases `topk`/`increase` cost and series processed.

**Note:** **Refresh policy governs when options update**, whereas **the query expression governs how options are computed**. Enabling On time range change on a query lacking time-dependent logic offers no real benefit.

### 11.3. Limitations of Top-N Variables

- A metric introduced recently may lack data for older historical windows.
- Counter `increase` over very short windows may lack sufficient samples.
- Closely ranked groups can swap positions as time ranges shift.
- A Top-N list may omit **critical low-traffic services**.
- Avoid making a Top-N dropdown the only service selector if incident response requires inspecting the long tail.
- Queries can become heavy over long windows and high series counts.

**Design solution:** Provide a complete `service` variable for lookups alongside a dedicated **dynamic Top-N panel**. Use Top-N as a variable only when scoping dropdowns that way genuinely aids investigation.

## 12. Multi-Value and Include All: Bad Interpolation Empties the Whole Dashboard

A variable can allow multiple selections. When **Multi-value** or **Include All** is turned on, how Grafana interpolates values must match the query's filter operator.

### 12.1. Equality vs. Regex Matchers

With single-value `job`:

~~~promql
up{job="checkout"}
~~~

With multi-value `job`:

~~~promql
up{job=~"${job:regex}"}
~~~

`${job:regex}` produces regex interpolation tailored for label matchers, with appropriate value escaping by Grafana. Never join values with commas into `job="a,b"`, as Prometheus will not match two jobs.

### 12.2. Designing `Include All` Explicitly

Cases:

- **Default All:** Grafana generates a matcher covering currently loaded options.
- **Custom all value:** Authors may configure a specific expression such as `.*`, provided it aligns with intended semantics and scope.
- **Parent set to All:** Children depending on All must handle regex properly and avoid scanning unintended tenants.
- **All with huge option sets:** Can trigger heavy queries or excessive cardinality.

**Special caution:** When a variable with a Custom all value enters a raw expression, escaping may differ from automatic list formatting. Verify post-interpolation queries in Query Inspector or Preview before deploying.

### 12.3. Avoid Raw Formatting Unnecessarily

Variable values are strings injected into queries. With textbox inputs or unstandardized labels, using **raw** interpolation without escaping can produce syntax errors or unintended scope expansion.

- Use the formatter suited to the query language and data source.
- Never concatenate arbitrary viewer-entered LogQL/TraceQL/SQL fragments without controls.
- Never rely on dashboard filters as authorization: data source/tenant permissions must block unauthorized access.

### 12.4. Stale Selection State

Suppose a job is renamed from `checkout-v1` to `checkout-v2`. A saved dashboard stores `job=checkout-v1`, while the refreshed Query variable now returns only `checkout-v2`.

Check:

1. Does Grafana automatically re-select a valid option?
2. Does the dropdown show the stale value or turn blank?
3. Did the dependent `instance` variable refresh?
4. Which job is the panel actually filtering on after interpolation?
5. Are stale URL query parameters overriding defaults?

Never assume Grafana heals every stale value the way users expect; test option removals after deployments.

## 13. Data Source Variables: Choosing the Backend Is Also a Condition

A dashboard may let viewers switch among Prometheus data sources across environments or tenants using a **Data source** variable.

Example:

- A Prometheus data source for `lab`.
- A Prometheus data source for `staging`.
- A Prometheus data source for `production`.

When the data source variable changes:

- Panels must query the newly chosen source.
- Query variables fetching labels from that source must also be wired to use the variable selection.
- Labels and metrics across sources may not be identical.
- User permissions determine whether the target data source can be queried.

### 13.1. Where to Place the Data Source Variable

If the data source variable determines available labels, place **Data source** before `environment`/`job`/`instance` on the dropdown bar and in the dependency chain. Verify after switching sources that child dropdowns do not retain labels from the old source.

### 13.2. Do Not Treat Source Display Name as Proof of Scope

A data source named **prod** could have been pointed at the wrong URL by an admin. Verify UID, type, endpoint, and tenant where permitted in both lab and production. Never rely on display names alone to assert you are viewing production data.

### 13.3. Permission Caveat

Switching a data source from staging to production must never grant production access to a Viewer. Access must be enforced by data source configuration, org/tenant permissions, and proper authorization controls.

## 14. Sharing Variables Across Prometheus, Loki, and Tempo

In this module, learners drill down from metrics → logs → traces. A unified variable set helps maintain context, though **each backend has its own label/attribute schema**.

### 14.1. Cross-Checking Labels Before Reuse

| Concept | Prometheus example | Loki example | Tempo example |
|---|---|---|---|
| Service | `service` | `service_name` | `resource.service.name` |
| Environment | `environment` | `env` | `resource.deployment.environment` or instrumented attribute |
| Region | `region` | `region` | `resource.cloud.region` if present |
| Instance | `instance` | `pod`/`host` label | `service.instance.id` if present |
| Trace link | Exemplars/`trace_id` if instrumented | `trace_id` log field | Trace ID |

These are **common schema examples**, not a rule that all deployments use these exact names. Without standardization, if Prometheus yields `checkout` while Loki uses `checkout-service`, links can return No data.

### 14.2. Prometheus Panel

~~~promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[5m])
)
~~~

Here `service`/`environment` are assumed metric labels. The unit is requests/s.

### 14.3. Loki Explore Query

Suppose Loki log streams use labels `service_name` and `env`, with `level` as a JSON field:

~~~logql
{service_name=~"${service:regex}", env=~"${environment:regex}"}
| json
| level="error"
~~~

Do not confuse **error log count** with failed HTTP requests. Verify actual labels and filters in Explore.

### 14.4. Tempo TraceQL

Tempo queries resource/span attributes via TraceQL, e.g.:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

To interpolate a `service` variable into TraceQL, use a formatter supported by TraceQL syntax and the plugin—especially for multi-value selections. Never drop a Prometheus regex string into TraceQL equality and assume identical semantics.

**Safe workflow:** Open Tempo Explore, test real services/attributes first, then configure links/correlations with selected variables and test with live data.

### 14.5. Drilldown and Time Context

A data link from a metrics dashboard into Loki/Tempo Explore should preserve:

- Time range covering the spike;
- matching `service`/`environment`/`region`;
- `trace_id` when linked;
- target data source permissions.

**Variable refresh does not create correlation by itself.** If logs lack `trace_id` or metrics lack exemplars, filter manually or improve instrumentation rather than expecting dropdown ordering to fix it.

## 15. Distinguishing Variable Refresh from Dashboard Auto-Refresh

A frequent source of confusion when a dashboard has `refresh=30s`:

~~~text
Prometheus scrape             15s  → new metric samples
Dashboard auto-refresh        30s  → panel queries re-run
Query variable Refresh=Load        → options updated on dashboard load
Query variable Refresh=Time        → options updated on UI time-range trigger
Chained variable                   → options updated when parent changes
~~~

### 15.1. Scenario: A New Pod Appears

At 14:00, the `instance` query returns `pod-1` and `pod-2`. At 14:02, `pod-3` deploys. Dashboard 30s auto-refresh updates the service's Time series, yet the **instance dropdown** may not automatically show `pod-3` without a variable refresh event.

To monitor dynamic instance membership:

- Pick an appropriate Query variable refresh policy;
- provide a clear way for responders to reload/refresh variables;
- or build panels grouped by labels without needing every ephemeral instance listed in a dropdown.

### 15.2. Scenario: Switching to a Historical Time Range

An on-call picks Last 24h to examine an earlier outage. A **Top service** variable driven by `$__range` needs to refresh for 24h, whereas a static `environment` variable does not need re-querying simply because the time picker moved.

Avoid setting On time range change on every variable out of habit; with deep chains, every zoom action fires a storm of unnecessary option queries.

### 15.3. Faster Refresh Does Not Guarantee Newer Data

If Prometheus scrapes every 60s while dashboard auto-refresh is 5s, consecutive queries return identical samples. Likewise, Loki and Tempo may exhibit ingestion lag or sampling; refreshing a service list never brings back dropped logs or traces.

## 16. Variable Query Cost and Cardinality

A dashboard has **8 variables**, 6 of which query Prometheus across high-label dimensions with linear dependencies. Refreshing all of them on every load or time change slows dashboard startup—especially when children wait on parents.

### 16.1. Sources of Load

- Label-values queries against high-cardinality metrics.
- `query_result` running `topk`, `rate`, or `increase` over long ranges.
- Multi-value All expanding selections across thousands of services/instances.
- Deep dependency chains firing sequential or concurrent queries.
- Multiple variables repeating the same metadata lookup.
- High-latency remote backend data sources.
- Unnecessary refreshes triggered by time-picker adjustments.

### 16.2. Purposeful Optimizations

1. **Use Custom variables** for near-static lists.
2. For label-driven dynamic lists, prefer **Label values** over heavy calculated expressions when sufficient.
3. Choose a stable inventory metric for services/instances instead of scanning every metric.
4. **Place narrow parent variables before children**, filtering child queries early by environment/cluster.
5. Choose **On dashboard load** for time-independent lists; reserve **On time range change** for truly time-scoped options.
6. Avoid dropdown variables for high-cardinality values like `request_id`, `trace_id`, or raw URLs.
7. Do not expose low-value controls if stable defaults/links work better.
8. Limit displayed options where appropriate, while remembering UI limits do not always mean the backend queried less.
9. Measure option-load and panel-query times before and after changes.
10. With multiple data sources, check backend rate limits and permissions.

### 16.3. Deep Chains and Latency

In `environment → cluster → namespace → service → instance`, one environment switch triggers cascading queries. Longer chains are not always better.

Consider:

- Merging variables that offer no real operational choice.
- Pinning environment/region on dedicated dashboards.
- Using dashboard links or drilldowns for rare filters.
- Splitting simple overview dashboards from deep triage dashboards.

The goal is **time to useful evidence**, not maximizing dropdown count.

## 17. Troubleshooting by Symptom

| Symptom | First hypothesis | How to check |
|---|---|---|
| Changing `environment` leaves `cluster` unchanged | `cluster` query does not reference `environment`; dependency undetected | Inspect variable query and switch parent |
| Switching `job` keeps stale `instance` list | Wrong matcher or stale selection held | Inspect interpolated query and preview |
| Dropdown empty in production | Missing label/metric, lacking permissions, wrong time range or data source | Test in Explore with real data source |
| Panel shows No data despite dropdown option | Option has no samples in time range; filter mismatch | Compare label values with panel PromQL at end |
| Dashboard lags on every time-picker zoom | Too many variables set to On time range change | Measure variable queries; refine policies |
| Panel auto-refreshes, dropdown misses new pod | Auto-refresh does not refresh variable options | Check refresh policy/triggers and reload |
| Service from old environment still selected | Chained variable/stale current selection | Switch parent back and forth; reset selection cleanly |
| Multi-value makes panel return No data | Used `=` instead of `=~`, or bad escaping | Inspect regex formatting / Query Inspector |
| All selects too many services, query times out | Excessive cardinality/time range | Filter by env, narrow scope, consider disabling All |
| Service works in Prometheus, Loki is empty | Different label names/values across sources | Check real Loki/Tempo schemas |
| Viewer misses data source seen by Admin | RBAC/permissions/tenant policy | Compare roles, data source UIDs, and policies |
| Saved dashboard loads unexpected variable value | URL params, saved current value, or fallback | Open clean URL without params and verify defaults |
| Alphabetical sort breaks Top-N ranking | Query ranking vs. option sorting are separate layers | State ranking criteria; inspect preview |
| Query variable ignores time-picker changes | Refresh not On time range change, or query lacks time logic | Inspect query/options and refresh policy |
| Variable query is slow/heavy | Broad regex or `query_result` over many series | Use label values/narrow scope, optimize backend |

**Diagnose at the right layer:** Verify variable options before blaming panels. Verify variable query data before blaming refresh. Verify permissions, labels, and time picker before blaming the data source.

## 18. Lab Exercise: Choosing Refresh Timing and Variable Order

### 18.1. Prerequisites

An environment with Grafana and a Prometheus data source you have permission to query. Loki/Tempo are optional if telemetry exists.

If checkout metrics are unavailable, practice with **up** and labels **job/instance**. Never fabricate production data or induce outages to test dropdowns.

### 18.2. Step A — Inventory via Explore

In Explore:

~~~promql
up
~~~

Pick Last 1h and note actual `job`/`instance` values. If empty, check data source, scrape jobs, and labels rather than inventing values.

### 18.3. Step B — Create the `job` Variable

- Create Query variable `job` on Prometheus.
- Use Label values: metric `up`, label `job`.
- Set Refresh **On dashboard load**.
- Sort alphabetically if multiple jobs exist.
- Save and reopen the dashboard.

**Record observations:** options on load, data source UID, default value, and whether reload changes anything.

### 18.4. Step C — Create `instance` Dependent on `job`

- Query `instance` filtered by `job`:

~~~text
label_values(up{job=~"${job:regex}"}, instance)
~~~

- Place `instance` after `job`.
- Set Refresh On dashboard load.
- Pick job A, then job B if available.
- Record the `instance` options and active value.

**Objective:** Demonstrate that child variables update when parents change, distinct from panel auto-refresh.

### 18.5. Step D — Create a Verification Panel

~~~promql
up{job=~"${job:regex}", instance=~"${instance:regex}"}
~~~

Use Table or Time series. Toggle `job` and `instance` and inspect labels/values; do not call this checkout business health.

### 18.6. Step E — Compare Three Refresh Policies

On an appropriate Query variable (e.g., `job`), test sequentially:

1. **Never**: save, reload, move the time picker, and observe whether options change.
2. **On dashboard load**: reload and note when options refresh.
3. **On time range change**: switch Last 15m → Last 24h and observe queries/options.

To clearly see time-range-driven changes, also test a **time-dependent** variable on a real metric, such as `query_result` from Section 11 if a counter exists. If the dataset is static, unchanged options **do not mean no refresh ran**; observe triggered query requests where UI diagnostics allow.

### 18.7. Step F — Deliberately Test Confusing Order, Then Fix It

In the lab dashboard:

1. Move **instance** before **job** on the dropdown bar.
2. Have a teammate try picking an instance without knowing the job.
3. Reorder back to **job → instance**.
4. Explain why the restored order matches decision flow and dependencies.

Never alter production code or dashboard JSON solely to reverse order for an exercise.

### 18.8. Step G — Test Multi-Value and All

1. Enable Multi-value on `job` if multiple jobs exist.
2. Use regex matchers in both panel and child variable.
3. Select two jobs and inspect `instance` results.
4. Enable Include All (if permitted) and test querying with All.
5. Compare response time and series count before and after.
6. Ensure All never widens queries across unintended organizational scope.

### 18.9. Step H — Save and Reopen Checks

- Save the dashboard in a lab folder.
- Reopen it in a clean browser/session.
- Check defaults and options after load.
- Change time picker, change parent, and verify child.
- Check links opened from other dashboards pass `var-*` URL parameters accurately.
- If provisioned, inspect the deployed config rather than overwriting managed dashboards manually.

### 18.10. Acceptance Table

| Test | What to record | Passing criterion |
|---|---|---|
| Explore `up` | Real jobs, instances | Verified data source |
| Variable `job` | Query, refresh, options | List matches data source |
| Variable `instance` | Query dependent on `job` | Changing `job` → `instance` updates |
| Dashboard order | `job` before `instance` | Matches user workflow |
| Refresh Never | Behavior after reload/time picker | Observed directly, not assumed from docs |
| Refresh On load | Behavior on dashboard open | Query/options observed |
| Refresh On time range | Behavior on time-picker change | Tested with a time-dependent query |
| Panel `up` | Post-interpolation query, labels | Filtered accurately |
| Multi/All | Regex and scope | Valid query, proper permissions |
| Data freshness | Scrape/panel refresh | Not confused with variable refresh |

**Completion criterion:** learners can explain **why each refresh policy is chosen**, identify **parent–child dependencies**, demonstrate usable ordering, and spot stale variables/options.

## 19. Case Study: A New Service Appears After Rollout

### 19.1. Scenario

A checkout dashboard has variables:

~~~text
[environment=prod] [cluster=region-a] [service=checkout-v1] [instance=pod-17]
~~~

At 14:00 an on-call opens the dashboard. At 14:05 a new release rolls out `pod-18`, and the metric's service label becomes `checkout-v2`. Dashboard auto-refresh is every 30 seconds.

At 14:08 the on-call sees RPS drop for the old service and queries for the old instance return No data; the `instance` dropdown still lists only `pod-17`.

### 19.2. What Happened?

Hypotheses to check:

- Panel auto-refresh ran, **but dropdown options did not refresh**.
- `service`/`instance` queries did not reference `environment`/`cluster` properly.
- Child variable retained an invalid stale selection.
- The new version changed `service`/version labels.
- Backend lacks new samples due to scrape/discovery delay.
- Responder is viewing a historical window or wrong data source.

Never conclude "checkout-v2 is down" solely because queries filtered to **checkout-v1/pod-17** show no data.

### 19.3. Resolution Workflow

1. Open Explore and query the metric unfiltered by service to confirm new labels.
2. Inspect `service`/`instance` variable settings: options query, refresh policy, and dependencies.
3. Keep `environment/cluster/service/instance` in logical order.
4. Refresh variables via UI-supported controls, or reload the dashboard if needed.
5. Select the valid service/instance and compare RPS, 5xx, and p95 in the same window.
6. If using Loki/Tempo, verify label/attribute schemas align with the new service.
7. Add notes or a runbook entry for label changes across rollouts.

### 19.4. Preventive Design

- Keep logical service names stable where possible; place versions in a separate label instead of changing service identity.
- Refresh rollout-sensitive lists at least on load, and provide a quick way to refresh long-lived sessions.
- Allow filtering by service/instance while keeping overview panels at service-level metrics so they do not break when one instance disappears.
- Make sample freshness and No data states explicit.
- Include dashboard variable verification in CI/CD rollout checklists whenever labels or service discovery change.

## 20. When Dashboards Are Provisioned or Shared

### 20.1. Order and Refresh Are Part of Dashboard Configuration

Dashboard JSON/provisioning stores variable definitions, display order, and refresh/sort settings. For dashboards-as-code, review changes through version control rather than editing the UI and assuming changes survive the next provisioning sync.

Management flow:

~~~text
Dashboard-as-code
  → Variable definitions (type, datasource, query, refresh, sort)
  → Ordered variable list (parent before child)
  → Panels, transformations, links
  → Review, deploy to staging/lab
  → Verify triggers and live data
~~~

Do not hand-edit internal formats or numeric refresh enums when official UI/config workflows exist; exact JSON fields/schemas can vary across versions.

### 20.2. Saved Values and URL Overrides

When saving dashboards or generating links, Grafana can persist or override **current selection** via saved state or URL parameters (depending on settings and sharing options). A link recipient may see different selections from expected defaults.

When testing:

- Open the URL without query parameters.
- Open the URL with defined variable parameters.
- Compare variables in the provisioned dashboard against manually edited versions.
- Test what happens if a URL parameter references a deleted option.
- Never assume `environment=prod` in a URL grants production access.

### 20.3. Syncing Across Different Grafana Environments

A dashboard copied from lab to prod may encounter:

- Different Prometheus data source UIDs;
- different `environment` label names;
- nonexistent jobs/instances;
- different permissions;
- different Loki/Tempo field names.

Adapt data source variables, options queries, and links per environment instead of copying JSON and marking it "working" just because it renders.

## 21. Self-Assessment Exercises

### Exercise A — Pick a Refresh Policy

Choose **Never**, **On dashboard load**, or **On time range change**:

1. Custom variable `environment` with three fixed values.
2. Query variable `job` listing active Prometheus jobs, independent of time range.
3. Query variable `top_service` computing `topk(increase(counter[$__range]))`.
4. Query variable `instance` dependent on selected `job`.
5. Cluster list updated periodically via config; needs to be current each time the dashboard opens.

**Hints:** (1) Static list needs no query refresh; (2) Load; (3) Time range; (4) Load plus dependency-trigger when `job` changes; (5) Load. Choosing `Never` for a dynamic Query variable requires clear justification.

### Exercise B — Draw the Dependency Graph

Variables currently appear in this order:

~~~text
[instance] [service] [environment] [cluster]
~~~

However, query dependencies are `environment → cluster → service → instance`.

Propose a better order, explain why cycles must be avoided, and state which lists must be checked when `environment` changes.

### Exercise C — Panel Refresh vs. Variable Refresh

A dashboard has 10s auto-refresh; Prometheus scrapes every 30s; `job` query uses On dashboard load. A new pod spawns five minutes after opening the dashboard.

1. How often do panels re-run?
2. How often do raw samples arrive?
3. Is `job`/`instance` guaranteed to include the new pod after 10s?
4. What should the on-call do to verify the updated list?

**Sample answer:** Panels ~10s; scrape 30s; variable queries are not guaranteed to refresh on auto-refresh. Check variable triggers, reload, or use UI-supported refresh controls.

### Exercise D — Multi-Value PromQL

Variable `job` has Multi-value enabled, and the user selects `api` and `checkout`. Why is:

~~~promql
up{job="api,checkout"}
~~~

not equivalent to:

~~~promql
up{job=~"${job:regex}"}
~~~

Explain regex interpolation, Include All, and overly broad query risks.

### Exercise E — Time-Dependent Query Variable

Variable `top_service` uses `increase(counter[$__range])` with Refresh = On dashboard load. The on-call switches from Last 15m to Last 24h.

- Where can option behavior go wrong?
- Which policy should be used?
- How can you verify options actually re-queried?
- Should `top_service` be the sole dropdown for hunting every failing service?

### Exercise F — Variable Order and Data Source Permissions

A dashboard has a data source variable choosing between Prometheus `lab` and `prod`. Why must the data source variable precede `job`/`instance`? Why does selecting `datasource=prod` not grant `prod` permissions? List checks when a job appears in `lab` but not in `prod`.

### Exercise G — Cross-Signal Drilldown

Prometheus uses label `service`, Loki uses `service_name`, and Tempo uses `resource.service.name`. Trace the path from a 5xx spike in `checkout` to logs and traces while preserving service/environment/time. Explain why a PromQL regex matcher cannot be pasted mechanically into TraceQL.

### Exercise H — Variable Cost

A dashboard has 10 Query variables, 6 running `query_result(topk(...))` over 30 days with Refresh = On time range change. As an on-call zooms repeatedly, the dashboard lags.

Propose at least five improvements, prioritizing semantic refresh policies, label-values/inventory metrics, early scope filtering, cardinality reduction, and moving rankings to dedicated panels instead of dropdowns.

### Exercise I — Inspecting Saved State

After saving and reopening a dashboard, `job` holds `checkout-v1` even though the data source only has `checkout-v2`. List potential sources of stale selections: default saved selection, URL parameter, stale variable options, query filter, permissions, or changed data source. Describe tests to distinguish them.

## 22. Pre-Publish Dashboard Checklist

- [ ] Every variable has a clear purpose; no dropdowns added just because "we can".
- [ ] Variable type confirmed: Query, Custom, Data source, Interval, Text box, or other.
- [ ] Query variable Refresh choice (Never / On load / On time range change) is justified.
- [ ] Variable refresh is not confused with dashboard auto-refresh, query step, or scrape interval.
- [ ] Variables using time-dependent macros refresh on time range changes.
- [ ] Loaded option sets are verified against the real data source.
- [ ] Display order flows parent → child, matching responder workflow.
- [ ] Dependency graph is acyclic and free of misspelled references.
- [ ] Dropdown option sorting is distinguished from variable bar ordering.
- [ ] Multi-value and Include All use right matchers/formatters without widening scope unintentionally.
- [ ] Child variables do not silently keep options from a previous parent environment.
- [ ] Stale selections after deployments are handled or surfaced clearly.
- [ ] Plan exists to verify new labels and sample freshness when backends evolve.
- [ ] Query variables avoid unnecessary load or high-cardinality scans.
- [ ] Data source variables precede dependent variables and respect permissions.
- [ ] Prometheus, Loki, and Tempo queries use real label/attribute schemas.
- [ ] Data links preserve time range, service/environment, and access permissions.
- [ ] URL overrides, saved selections, and defaults tested.
- [ ] Provisioned dashboards match reviewed variable definitions and ordering.
- [ ] Tested cases: options present, no options, No data, wrong filter, and restricted permissions.
- [ ] Descriptions explain the exact scope panels are querying.
- [ ] No tokens, passwords, or sensitive data placed in variables, queries, or URLs.

## 23. Takeaway

**Variable refresh** governs when Grafana re-fetches **option lists**; **changing a variable selection** updates filters and can trigger **child variable** refreshes; **dashboard auto-refresh** re-runs panel queries; **Prometheus/Loki/Tempo ingestion** belongs strictly to the data backend. None of these mechanisms replaces another.

**Variable ordering** should mirror parent → child relationships and operator decision flow. Always separate **dropdown bar order**, **option sort order**, and **query dependency order**. Design from real data and labels, set Refresh according to volatility and time-range dependence, and verify on load, on parent change, and across historical windows. A trustworthy dashboard does more than offer working dropdowns: it ensures viewers always know **which source, which scope, which time window, and whether data is fresh enough to draw conclusions**.
