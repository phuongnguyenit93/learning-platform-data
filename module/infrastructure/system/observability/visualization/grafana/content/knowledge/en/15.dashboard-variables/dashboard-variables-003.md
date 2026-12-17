# Building a Dependency Chain Between Environment, Cluster, and Service

> **Chapter:** Dashboard Variables  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

An operational dashboard typically monitors multiple **environments** (`staging`, `production`), each containing multiple **clusters**, and each cluster running multiple **services**. If a viewer selects `staging` while the Service dropdown still lets them choose a service that only exists in production, the dashboard can easily show **No data**—or worse, display data from an unintended scope.

Grafana lets you create **dashboard variables** and wire them into a dependency chain (*chained variables*, *cascading variables*). In this lesson, selections follow the hierarchy:

~~~text
Environment  →  Cluster  →  Service
      │              │          │
      └──────────────┴──────────┴────→ Panel queries
~~~

Changing Environment refreshes the Cluster list within that new environment; changing Cluster refreshes the Service list for both Environment and Cluster. Finally, panels use **all three selections simultaneously** to query Prometheus, and can preserve the same context when opening Loki or Tempo if signal correlation is configured.

**Learning Objectives:** Learners will design three properly dependent Query variables, understand how Grafana interpolates variables in PromQL, handle Single/Multi-value/Include All, configure refresh settings, test missing-data cases, prevent accidental environment mismatches, and maintain variable chains in provisioned dashboards.

## 1. Why Use Chained Variables Instead of Three Independent Dropdowns?

Suppose an operations team has the following service catalog:

| Environment | Cluster | Services |
|---|---|---|
| `staging` | `stg-a` | `checkout`, `payment` |
| `staging` | `stg-b` | `inventory`, `search` |
| `production` | `prod-east` | `checkout`, `payment`, `inventory` |
| `production` | `prod-west` | `checkout`, `search` |

If the three variables are independent, someone can pick `Environment=staging`, `Cluster=prod-east`, and `Service=payment`. That combination does not exist, yet Grafana still sends the query; panels come back empty and can mislead the viewer into thinking the service lost telemetry.

With proper dependencies, choosing `staging` offers only `stg-a` and `stg-b`. Choosing `stg-b` narrows Service to `inventory` and `search`. Selectable values update **based on real source data**, rather than being a hardcoded organization-wide list.

### Relationship Model

~~~mermaid
flowchart TD
    ENV["Query variable: environment"] --> CL["Query variable: cluster"]
    ENV --> SVC["Query variable: service"]
    CL --> SVC
    ENV --> P["Panel queries"]
    CL --> P
    SVC --> P
    P --> MET["Prometheus: metrics"]
    P --> LOG["Loki: logs if labels match"]
    P --> TRACE["Tempo: traces via proper links/correlation"]
~~~

**One-way dependency:** `cluster` references `environment`, and `service` references both `environment` and `cluster`. Never introduce a cycle where `environment` also depends on `service`, because evaluation order and selection state would become ambiguous.

## 2. Preparing Variable Names and a Consistent Label Source

Before touching the UI, align on the **variable names** inside the dashboard and the **actual label names present in the data source**. These are two separate layers:

| Item | Name used in lesson | Origin |
|---|---|---|
| Dashboard variable 1 | `environment` | Chosen by dashboard author |
| Dashboard variable 2 | `cluster` | Chosen by dashboard author |
| Dashboard variable 3 | `service` | Chosen by dashboard author |
| Prometheus label 1 | `environment` | Actual label on metric |
| Prometheus label 2 | `cluster` | Actual label on metric |
| Prometheus label 3 | `service` | Actual label on metric |

The three label names in the last column are **lab environment assumptions only**. Production systems may use `env`, `k8s_cluster_name`, `namespace`, `service_name`, or another naming scheme. Never adapt variables to match examples before checking real labels in Explore.

### Sample Catalog Metric

To practice cascading behavior, assume Prometheus has a catalog metric:

~~~promql
service_info{environment="staging",cluster="stg-a",service="checkout"}
service_info{environment="staging",cluster="stg-a",service="payment"}
service_info{environment="staging",cluster="stg-b",service="inventory"}
service_info{environment="staging",cluster="stg-b",service="search"}
service_info{environment="production",cluster="prod-east",service="checkout"}
service_info{environment="production",cluster="prod-east",service="payment"}
service_info{environment="production",cluster="prod-east",service="inventory"}
service_info{environment="production",cluster="prod-west",service="checkout"}
service_info{environment="production",cluster="prod-west",service="search"}
~~~

This is a **list of hypothetical series**, not a nine-line PromQL query. `service_info` is not provided out of the box by Prometheus or Grafana. In a real system, choose a metric **that carries all three labels** and reflects live combinations, or use an operations-verified service inventory source.

If an application only emits `http_requests_total{service="checkout"}` without `environment`/`cluster` labels, a three-level chain **cannot be built accurately from that metric alone**. Add metadata via collector/recording rules or use another catalog source rather than guessing clusters from service names.

### Verifying Labels Before Creating Variables

In **Explore → Prometheus**, run a minimal query:

~~~promql
service_info
~~~

Inspect series and labels in Table view and verify:

1. `environment`, `cluster`, and `service` exist as non-empty strings.
2. One service can appear across multiple clusters or environments—this is normal.
3. Live combinations match inventory; retired labels/instances may still leave historical traces depending on storage and query window.
4. You have query permissions on the data source; a successful Save & test on the data source does not by itself prove telemetry exists.

If `service_info` does not exist, substitute a metric in your lab that **contains all required labels**, and document the actual metric used. Avoid mixing a catalog metric with traffic metrics that lack the same labels.

## 3. Creating the Parent Variable `environment`

Open the target dashboard → **Settings** → **Variables** (or **Dashboard settings → Variables** depending on version) and click **Add variable**. Create a **Query variable**:

| Property | Sample value | Purpose |
|---|---|---|
| **Type** | Query | Fetch options from the data source |
| **Name** | `environment` | Referenced in queries via `$environment` or `${environment}` |
| **Label** | Environment | Display name shown to users |
| **Data source** | Permitted Prometheus source | Same label source used in the lesson |
| **Query type** | Label values (or Classic query) | Enumerate values of one label |
| **Metric** | `service_info` | Constrain catalog source |
| **Label** | `environment` | Fetch only environments present in the metric |
| **Refresh** | On dashboard load | Refresh list when dashboard opens |
| **Sort** | Alphabetical, per UI | Keep menu predictable |
| **Multi-value / Include All** | Off for initial pass | Keep dependency path simple to verify |

In **Classic query** mode of the Prometheus variable editor, the equivalent expression is:

~~~text
label_values(service_info, environment)
~~~

Here `label_values(...)` is **Grafana-supported variable query syntax**, **not** a PromQL function to execute verbatim in the Prometheus Expression Browser. If your version provides structured **Query type / Metric / Label** fields, use those fields instead of pasting into a non-Classic input.

Click **Run query / Preview values** where offered by the UI. Expected output is `production` and `staging`. Set a sensible lab default such as `staging` and save.

**Note:** When environment lists vary by permissions or ingestion, "missing from the menu" may mean **no catalog data** rather than the environment not existing. Never treat a Query variable as the sole source of truth for inventory or permissions.

## 4. Creating `cluster` Dependent on `environment`

Next, create a **Query variable** named `cluster` with display label **Cluster**, using the same Prometheus data source.

In Classic query, write:

~~~text
label_values(
  service_info{environment=~"${environment:regex}"},
  cluster
)
~~~

This tells Grafana to retrieve `cluster` label values **only from `service_info` series matching the selected environment**.

| Value of `environment` | Expected `cluster` values |
|---|---|
| `staging` | `stg-a`, `stg-b` |
| `production` | `prod-east`, `prod-west` |

### Why Use `=~` Instead of `=`?

With a single value like `staging`, both `environment="staging"` and `environment=~"staging"` can match. However, if **Multi-value** or **Include All** is enabled later, Grafana may interpolate the variable into a **regular expression** representing multiple choices, such as `(staging|production)`.

Therefore, when querying against a variable that might become multi-select, use:

~~~promql
environment=~"${environment:regex}"
~~~

Avoid `environment="$environment"` across the board, as a multi-value expression can become a literal string that matches no labels.

### Meaning of `:regex`

`${environment:regex}` instructs Grafana to **format the variable value as a regex** (including escaping/combining values for multi-selection). This makes intent clear and easier to inspect during debugging. Use this only where Grafana variable syntax is supported, such as query editors; Prometheus itself does not understand `$`.

Because `environment` was created first, Grafana detects its reference in `cluster`'s query and manages the dependency automatically. **Never name variables after built-in functions** or mismatch casing between declaration and reference.

After saving, return to the dashboard: switch Environment from `staging` to `production` and open the Cluster dropdown. If `stg-a` still shows under production, inspect the query, interpolation mode, and dependent variable refresh behavior.

## 5. Creating `service` Dependent on Both `environment` and `cluster`

Create the third Query variable:

| Property | Value |
|---|---|
| **Name** | `service` |
| **Label** | Service |
| **Data source** | Same Prometheus |
| **Query type** | Label values / Classic query |
| **Sort** | Alphabetical |
| **Refresh** | On dashboard load; dependent variable updates when parent changes |

In Classic query:

~~~text
label_values(
  service_info{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}"
  },
  service
)
~~~

Expected lab results:

| Environment | Cluster | Selectable Services |
|---|---|---|
| staging | stg-a | checkout, payment |
| staging | stg-b | inventory, search |
| production | prod-east | checkout, inventory, payment |
| production | prod-west | checkout, search |

`service` must reference **both parent variables**. Filtering only by `cluster` can be insufficient because organizations often **reuse cluster names** across regions, environments, or tenants. Queries should always include the full **identity scope** that distinguishes services in your system.

### Checking the Dependency Flow

~~~mermaid
flowchart TD
    A["environment = staging"] --> B["cluster: stg-a or stg-b"]
    B --> C{"Which cluster does user pick?"}
    C -->|"stg-a"| D["service: checkout, payment"]
    C -->|"stg-b"| E["service: inventory, search"]
    A2["environment = production"] --> B2["cluster: prod-east or prod-west"]
    B2 --> C2{"Which cluster does user pick?"}
    C2 -->|"prod-east"| D2["service: checkout, payment, inventory"]
    C2 -->|"prod-west"| E2["service: checkout, search"]
~~~

**Do not build all three as Custom variables** with hardcoded lists when the catalog changes regularly. Query variables reflect live data, whereas Custom variables suit small, manually governed sets. If Environment is a Custom variable, Cluster and Service can still chain off it.

## 6. Using All Three Variables Together in Panel Queries

Create an **HTTP requests/s** Time series panel backed by Prometheus. Assume the application exposes counter `http_requests_total` with **the same labels** as the catalog metric:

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

`$__rate_interval` lets Grafana pick a `rate()` window compatible with Prometheus scrape interval and resolution; it is not an environment/cluster/service value. The query aggregates `sum by (service)` to keep **one series per service** within the chosen scope; if multiple clusters containing the same service name are selected, those clusters' series are summed together.

### Avoiding Accidental Merging Across Clusters

If the dashboard allows selecting **multiple clusters**, services sharing a name across two clusters would be combined by `by (service)` alone. To view them separately:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

In Grafana, configure a matching **Legend**, such as:

~~~text
{{environment}} / {{cluster}} / {{service}}
~~~

**Semantics determine aggregation:** If the question asks for a service's total traffic across all clusters, grouping by `service` makes sense; if asking which cluster is slow or failing, **keep the `cluster` label**. Never use one aggregation for both questions without stating it clearly.

### Adding an HTTP 5xx Ratio Panel

When data includes a `status` label:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

This yields a ratio from 0 to 1 **when a valid denominator exists**; set unit **Percent (0.0–1.0)**. If no 5xx series or no traffic exists, Prometheus may return missing/null values instead of 0; never use variables or value mappings to disguise missing telemetry.

### Expected Panel Behavior

| Dashboard selection | Actual query scope | What the viewer sees |
|---|---|---|
| staging → stg-a → checkout | checkout in staging/stg-a | Traffic only for checkout in that cluster |
| staging → stg-b → inventory | inventory in staging/stg-b | Traffic for inventory |
| production → prod-west → search | search in production/prod-west | Traffic for search |
| production → prod-east → checkout + payment | Two services in the same cluster | Two clearly labeled series |

If the traffic metric lacks `cluster` or `environment` labels present in the catalog, these selectors will match nothing. Fix instrumentation/metric relabeling or data collection rather than dropping filters just to make lines appear and accidentally mixing environments.

## 7. Single-Value, Multi-Value, and Include All

Once single-select works cleanly, evaluate enabling **Multi-value** and **Include All** based on dashboard purpose.

| Variable | Starting recommendation | When Multi-value is enabled | Note |
|---|---|---|---|
| `environment` | Single-value | Can compare staging and production, with clear scope warnings | Operational dashboards rarely need to mix environments |
| `cluster` | Single-value | Compare multiple clusters in one environment | Keep `cluster` in query grouping to tell them apart |
| `service` | Multi-value | Compare multiple services in the same scope | Allows multiple selections, though series count increases |

### Using `Include All` Safely

When **Include All** is enabled, Grafana adds an All option. The interpolated value represents **the selectable scope**, not necessarily a literal label value named `All`. For Prometheus, a regex selector such as:

~~~promql
service=~"${service:regex}"
~~~

allows multiple services to match. **Do not use `service="All"`** unless a real label value named `All` exists.

**Custom all value** can be set to a regex like `.*` when appropriate, though how it is applied/escaped depends on variable type and settings—always **inspect the interpolated query** in Inspector. Never assume wildcards are always safe: `.*` can match empty labels or widen scope beyond intent if other environment/cluster filters are omitted.

### Subtle Limitation of Multi-Level Multi-Value

If a viewer picks Environment = `staging,production` and Cluster = `stg-a,prod-east`, the query:

~~~promql
service_info{
  environment=~"(staging|production)",
  cluster=~"(stg-a|prod-east)"
}
~~~

filters by **two independent sets of values** without remembering that `stg-a` "belongs to" staging and `prod-east` "belongs to" production. If a cluster name is reused across environments or another filter creates cross-products, the query returns **every series matching both filters independently**, not just the chosen environment–cluster pairs.

This is not a bug—it is label-filtering semantics. If operators need to **pick exact environment/cluster pairs** rather than independent sets, constrain dashboards to a single Environment per session or design a **composite key variable** with matching data and filtering logic. Never infer pairwise coupling across two separate Multi-value variables.

## 8. Refresh and Evaluation Order of Chained Variables

Grafana detects variable references in queries and refreshes dependent Query variables when parent selections change. Still, with backend-driven catalogs, **list refresh** must be properly configured and verified.

### Common Refresh Options

| Query variable setting | Meaning | When to consider |
|---|---|---|
| **Never** | Do not proactively refresh just on dashboard load or time range change | Very stable catalog or expensive query with another update strategy |
| **On dashboard load** | Refresh when dashboard opens | Environment/cluster/service catalogs change across deployments |
| **On time range change** | Also re-query when the dashboard time picker changes | Lists depend on data within the viewed window; weigh query cost |

A variable referencing a parent typically **refreshes when the parent changes**, though exact behavior should be verified on your Grafana version and plugin. This Refresh setting does not replace parent-change dependency handling.

### Refresh Verification Workflow

1. Open the dashboard with `environment=staging`, `cluster=stg-a`, `service=checkout`.
2. Switch `environment` to `production`, and open the Cluster dropdown.
3. Confirm `stg-a` is gone and only `prod-east`, `prod-west` appear per the catalog.
4. Pick `prod-west`, open Service, and confirm only `checkout` and `search` appear.
5. Pick `search` and verify panels query `production/prod-west/search`.
6. Reload the dashboard or open a saved variable URL; confirm all three selections restore or reset to valid options.
7. Change the time range and check whether lists change; decide whether that is **desired behavior** or a side effect of time-bounded label-values queries.

**Do not rely purely on visible dropdown labels:** when a parent changes, an old child value may become invalid; verify whether the UI resets to a valid option, switches to All, or leaves an invalid selection. If panels go blank after a refresh, check child dropdown selections and Query Inspector before blaming backend data loss.

## 9. Normalizing Catalogs and Preserving Identity Keys

In Kubernetes or multi-cluster setups, label names may vary across collectors:

| Concept | Possible label names | Decision needed |
|---|---|---|
| Environment | `environment`, `env`, `deployment_environment` | One canonical dashboard key or explicit mapping |
| Cluster | `cluster`, `k8s_cluster_name`, `cluster_name` | Are names unique across regions/environments? |
| Service | `service`, `service_name`, `app` | Are values consistent across metrics, logs, and traces? |
| Namespace/tenant | `namespace`, `tenant` | Must it be added to scope to prevent mismatches? |

**Display text** might be `Production East`, while the technical value is `prod-east`. Grafana **Custom variables** support **text/value** pairs in compatible versions; standard Prometheus label-values Query variables pull values directly from the label. Never alter display text to mask an incorrect ID, because queries depend on the underlying value.

### Avoiding Merging Services Across Clusters

Two series:

~~~text
service_info{environment="production",cluster="prod-east",service="checkout"}
service_info{environment="production",cluster="prod-west",service="checkout"}
~~~

share the name `checkout` but represent **two distinct deployments**. To inspect each deployment separately, keep `cluster` in:

- Query selectors.
- Legends and Table columns.
- Data links/URLs when navigating across dashboards.
- Alerts/recording rules if defined per cluster.

Never rely on `service=checkout` alone to identify a unique deployment across environments.

## 10. Using Chained Variables for Loki and Tempo Links

An observability dashboard often pairs Prometheus panels with Loki log panels or links to Tempo traces. Chained variables remain useful, though **each backend has its own label/attribute model**.

### Loki: Querying Logs in the Same Scope

If Loki stream labels actually include `environment`, `cluster`, and `service`, you can write:

~~~logql
{environment=~"${environment:regex}",cluster=~"${cluster:regex}",service=~"${service:regex}"}
  |= "error"
~~~

This query filters **log lines containing the string `error`**—it does not equal HTTP 5xx and produces no error ratio without separate counting/aggregation. If Loki uses `service_name` instead of `service`, update the label name in LogQL; the dashboard variable can stay `service` if the **values** share the same naming convention.

**Never paste PromQL selectors directly into TraceQL.** Tempo queries resource/span attributes such as `resource.service.name`, with syntax and capabilities depending on the version. Opening traces from a log line with a `trace_id` or through configured correlations is usually more reliable than searching traces without an ID.

### Preserving Context When Linking to Dashboards or Explore

When creating **Dashboard links** or **Data links** to another service dashboard, check **Include current template variable values** and **Include current time range** in the UI where supported. Built-in Grafana link variables, depending on version, include:

~~~text
${__all_variables}
${__url_time_range}
~~~

Illustrative example of a **URL query string**, not a production URL:

~~~text
?${__all_variables}&${__url_time_range}
~~~

These special variables apply only in **Grafana-supported data link/URL contexts**, not as PromQL macros. When linking to another dashboard, verify target variable names match the source; if the target uses `env` instead of `environment`, passing variables verbatim will fail silently.

For multi-value variables, URLs can contain repeated parameters of the same name. Use **Grafana's built-in link builder** instead of manually concatenating unencoded URLs. Always verify time range, timezone, environment, cluster, and target data source permissions.

## 11. Variables Are Not Authorization or Foolproof Security Filters

Dashboard variables are a **view-scoping control**, not an **authorization boundary**. Anyone permitted to query a data source can run different queries in Explore or another dashboard, regardless of whether a dropdown says `staging`.

Therefore:

- If your organization needs to block production access, enforce it via **Grafana/data source/backend permissions** and proper tenant isolation—not by hiding `production` from a dropdown.
- Avoid an overly broad **Custom All value** that could inadvertently pull data across unintended tenants or clusters.
- Do not treat an `environment` variable as guaranteed environment separation if metrics lack the label or can drop it.
- Never place tokens, passwords, or secrets in variable values, shared URLs, or Explore links.
- For SQL data sources, variable interpolation has its own escaping/formatting rules; never copy Prometheus regex syntax into SQL strings and call it safe.

**Separation of concerns:** dashboard variables drive UI filtering; backend queries define requested data; permissions and tenant policies define what data a user is allowed to retrieve.

## 12. Variable Query Cost and Optimization

Every Query variable can trigger a data source call for label values. In a three-level chain, switching `environment` can fire **multiple dependent variable queries** alongside panel refreshes.

### Ways to Avoid Slow Dashboards

1. Use a **catalog metric with selective labels** instead of scanning a massive high-cardinality metric unnecessarily.
2. Keep chains **unidirectional and short**: `environment → cluster → service`; avoid redundant variables.
3. Use **Refresh On time range change** only when options truly depend on the time window; otherwise, On dashboard load is usually enough.
4. Keep **Sort** consistent and avoid dropdowns with thousands of entries that viewers cannot effectively scan.
5. Never put `trace_id`, `request_id`, `user_id`, or rapidly churning pod UIDs into service-catalog Query variables—these have high cardinality and may carry sensitive data.
6. When Multi-value/All is enabled, recognize panel queries can fan out to **many series**; scope by cluster/service and aggregate purposefully.
7. Measure real behavior via **Query inspector**, data source latency, series count, and dashboard load time instead of guessing.
8. When stale series pollute the catalog, consider a **curated inventory source** instead of deriving all combinations from historical metrics.

If a dropdown shows thousands of services due to mislabeled metrics, changing panel colors will not fix it. Fix the labeling, service catalog structure, or variable query scope.

## 13. Common Pitfalls When Building Chained Variables

| Symptom | Possible cause | How to verify and fix |
|---|---|---|
| Cluster shows `prod-east` when Environment=staging | `cluster` query does not reference `environment` | Open definition; add `environment=~"${environment:regex}"` |
| Service still shows all services after switching cluster | `service` query filters only `environment`, missing `cluster` | Add filter from `cluster` variable |
| Preview values empty | Catalog metric missing/lacks labels or wrong data source | Test metric/labels in Explore and fix query |
| Variable has options but panel shows No data | Panel metric uses a different label name or lacks samples in time range | Inspect interpolated query and panel metric labels |
| Works for one service, empty on All | Used `=` with multi/regex value instead of `=~` | Switch to regex matcher and check interpolation |
| All treated as literal "All" | Query does not handle all value/matcher properly | Inspect Custom all value and Inspector |
| Environment changed, Cluster retains stale value | Broken dependency or unrefreshed selection state | Verify variable name, reference, reload, and preview |
| Same-named services across clusters merged | Query uses `sum by (service)` | Add `environment, cluster` to `group by` |
| Low-traffic service missing | Variable queries traffic metric instead of stable inventory | Use a catalog metric or document active-traffic scope |
| Menu shows retired environment/deleted cluster | Historical series/metadata still exist in retention/catalog | Check label source and query window; do not treat menu as live inventory |
| Query variable very slow | High-cardinality metric or frequent refreshes | Optimize selector/catalog, refresh mode, and cardinality |
| Log panel misses service | Loki uses `service_name` or different service names | Map actual label; verify LogQL in Explore |
| Link to another dashboard drops cluster | Link omits variables or target variable name differs | Enable include variables/time range; verify names/values |
| `service` query creates a cycle | Duplicate name or backward reference to child variable | Keep dependency graph strictly one-way |
| Viewer can still query production via Explore | Variables are not authorization | Enforce permissions and tenant policy at the source |
| Selecting staging + production together gives confusing results | Multi-value filters independent sets, not pairs | Restrict to single environment or design a composite key |

**Standard debugging path:** check source metrics/labels → Preview values of `environment` → Preview values of `cluster` for `environment` → Preview values of `service` for both parents → post-interpolation panel query → target permissions/time range.

## 14. Lab Exercise: From Three Variables to an Investigation-Ready Dashboard

**Scenario:** A `Service overview` dashboard covers `staging` and `production`, with two clusters each. The lab Prometheus holds a metric carrying `environment`, `cluster`, and `service` labels; Loki/Tempo are optional extensions if data exists. No interaction with real production is needed.

### Part A — Validate Input Data

1. In Explore/Prometheus, confirm a metric carries all three labels; if `service_info` is absent, pick an appropriate live metric.
2. List actual `environment–cluster–service` combinations in a table (at least four combinations across two environments).
3. Check whether any service runs in two clusters; if so, note why `cluster` must remain in scope.

### Part B — Build the Variable Chain

4. Create Query variable `environment` using Label values of `environment`, Refresh On dashboard load.
5. Create `cluster` dependent on `environment`; test `staging` and `production`.
6. Create `service` dependent on both `environment` and `cluster`; check Preview values.
7. Order controls on the dashboard as **Environment → Cluster → Service**. Do not rename variables after writing queries without updating all references.
8. Test the following sequence:

| Action | Expected menu options |
|---|---|
| Environment = staging | Cluster: stg-a, stg-b |
| Cluster = stg-a | Service: checkout, payment |
| Cluster = stg-b | Service: inventory, search |
| Environment = production | Cluster: prod-east, prod-west |
| Cluster = prod-west | Service: checkout, search |
| Switch back to staging and select stg-a | Service must not keep an invalid value from prod-west |

### Part C — Wire into Panels

9. Create Time series panel `HTTP requests/s` using all three variables in PromQL `rate()`; verify response labels match scope.
10. Add a Table or Time series for 5xx ratio with unit percent (0–1); check behavior when traffic or error series are absent.
11. Enable Multi-value **for Service only** first; select two services and confirm two cleanly named series appear.
12. If enabling Multi-value Cluster, change aggregation to `by (environment, cluster, service)` and verify legends distinguish deployments.
13. Test All on Service, and open Query inspector to inspect the real regex and returned series count.
14. If Loki exists, add a logs panel matching the same environment/cluster/service choices using **real label names**.
15. Create a dashboard/data link carrying current variables and time range to a detail page; open it to confirm scope.

### Part D — Boundary Testing and Handover

16. Test a service present in only one cluster; confirm it disappears when selecting another cluster.
17. Temporarily test a nonexistent service name in the lab to observe `No data`; contrast with `0 requests/s`.
18. Reload the dashboard, change time range, toggle All, and verify dependent variables and panels stay accurate.
19. Test with a user lacking production access if supported; explain why hiding production from a dropdown is insufficient for security.
20. If dashboards are managed via Git/provisioning, **export the config from your running Grafana version** and merge the variables and panels into the agreed source repo; do not modify unrelated module files.

### Evidence to Submit

| Criterion | Evidence |
|---|---|
| Valid label source | Verified metric name and three labels |
| Environment query | Contains staging, production with proper scope |
| Cluster query | References `environment` and updates menu properly |
| Service query | References both `environment` + `cluster` |
| Order and default | Environment → Cluster → Service order, valid defaults |
| Panel queries | PromQL uses all three filters, clean interpolation |
| Multi-value/All | Uses regex matcher; does not match literal "All" |
| No accidental merging | Keeps `group by cluster` when comparing deployments |
| Cross-signal links (if present) | Loki/Tempo/target dashboard preserve scope/time range |
| Error cases | Handles No data, wrong label name, and parent changes |
| Access control | Distinguishes variable filtering from authorization |

### Self-Assessment Questions

1. Why can three independent variables produce an Environment–Cluster–Service combination that does not exist?
2. Why must `service` reference both `environment` and `cluster` if cluster names can be reused?
3. Is `label_values(service_info, environment)` PromQL or Grafana variable query syntax?
4. When Multi-value is enabled, why use `=~"${service:regex}"` in a Prometheus selector?
5. What is the difference between **Refresh On dashboard load** and **On time range change**?
6. If `checkout` runs in two clusters, what does `sum by (service)` return, and how do you separate them?
7. Does All in `service` automatically mean every service across the organization? Why or why not?
8. If Loki uses `service_name` while Prometheus uses `service`, how can both share one dashboard variable?
9. When Environment switches from staging to production but the old Cluster remains visible, what should you inspect?
10. If a user is forbidden from viewing production yet has Explore/Prometheus access, is removing production from the dropdown enough?
11. When two environments and two clusters are selected together, do regex selectors preserve exact pairwise pairings?
12. When a data link opens another service dashboard, how do you verify `service` and time range were preserved?

## 15. Operational Checklist for Chained Variables

1. **Scope from business topology:** `environment → cluster → service` reflects real deployments, not just UI layout.
2. **Standardize label sources:** catalog metric carries all labels; fix missing labels in telemetry/inventory.
3. **Avoid dependency cycles:** `cluster` depends only on `environment`; `service` depends on `environment` and `cluster`.
4. **Use data-source-correct variable syntax:** `label_values(...)` in Grafana Prometheus variables, `${...:regex}` in PromQL selectors where needed.
5. **Test Single before Multi/All:** expand only when aggregation, legends, and performance remain sound.
6. **Preserve scope in queries:** filter by all three—environment, cluster, service; keep `group by cluster` when comparing deployments.
7. **Pick sensible refresh modes:** lists stay current as sources change without wasteful queries.
8. **Inspect interpolated queries:** Preview values and Query inspector separate variable issues from missing metrics.
9. **Link metrics–logs–traces with context:** verify label/attribute mapping, time range, and access permissions.
10. **Never confuse filtering with security:** enforce access control in Grafana/backend, not via dropdowns.
11. **Watch cardinality and query cost:** data volume across All or multiple clusters can spike dramatically.
12. **Maintain via tested configs:** test label renames, added clusters, removed services, variable edits, and dashboard reloads.

**Takeaway:** A well-built variable chain ensures a dashboard **offers only valid choices and keeps query context intact**. Environment scopes clusters; cluster and environment scope services; all three feed into queries. Yet variables only assist the user experience—data correctness still depends on labels, queries, and aggregations, and access control must still be enforced at the proper security boundary.

### Official References

- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Configure dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
