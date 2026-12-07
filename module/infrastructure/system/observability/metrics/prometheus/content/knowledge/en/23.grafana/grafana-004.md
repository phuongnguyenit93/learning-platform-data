# Dashboard Variables by Service, Environment, or Instance

## 1. Problem: One Dashboard, Many Operational Contexts

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics from exporters and applications via scraping, discovery, and relabeling, and provides PromQL for system investigation, recording/alerting rules, and Grafana integration. Organizations typically run multiple environments such as `staging` and `production`, multiple services such as `checkout` and `payments`, and multiple replicas/instances per service.

If filters are hardcoded like:

```promql
up{environment="production",service="checkout",instance="checkout-a:8080"}
```

then switching to `payments` or `staging` requires editing queries or duplicating dashboards. This leads to **dashboard sprawl**, mismatched labels, and confusing production with staging data.

**Dashboard variables** (template variables) are user-selectable controls at the top of a dashboard, for example:

```text
Environment: [production ▼]
Service:     [checkout ▼]
Instance:    [All ▼]
```

A query is written with placeholders:

```promql
up{
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Grafana **interpolates variables before sending the query to Prometheus**. Prometheus receives an already-interpolated PromQL selector and has no awareness of Grafana variable names like `$environment` or `${service:regex}`.

This lesson belongs to the **Grafana** chapter and focuses on designing **a reusable dashboard** across environments, services, and instances rather than covering every Grafana feature. Examples assume a consistent label set; always check actual labels in Prometheus before applying.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the difference between a **Prometheus label** and a **Grafana variable**.
2. Create Query variables on a Prometheus data source using **Label values** for `environment`, `service`, and `instance`.
3. Build **chained variables**: `service` values depend on `environment`, and `instance` values depend on both.
4. Write PromQL that works for single selection, **Multi-value**, and **Include All**; understand `=` vs. `=~` and escaping.
5. Use variables in dashboard titles, links, panel queries, repeated panels, and handle `$__rate_interval` for counter rates.
6. Troubleshoot empty variables, mis-scoped data, stale targets remaining in dropdowns, overly broad filters, and cardinality cost.
7. Design a dashboard verification workflow before production rollout.

## 2. Baseline Data: Labels Must Exist Before Creating Variables

Suppose Prometheus contains these time series:

```text
up{job="app",environment="production",service="checkout",instance="checkout-a:8080"} 1
up{job="app",environment="production",service="checkout",instance="checkout-b:8080"} 1
up{job="app",environment="production",service="payments",instance="payments-a:8080"} 1
up{job="app",environment="staging",service="checkout",instance="checkout-stg:8080"} 1
up{job="app",environment="staging",service="payments",instance="payments-stg:8080"} 0
```

| Label | Sample Values | Purpose |
| --- | --- | --- |
| `environment` | `production`, `staging` | Operational scope |
| `service` | `checkout`, `payments` | Application component filter |
| `instance` | `checkout-a:8080`, `payments-a:8080` | Individual target selection |
| `job` | `app` | Distinguishes scrape group |
| `cluster` (if present) | `prod-eu`, `prod-ap` | Distinguishes clusters with colliding names |
| `namespace` (if present) | `shop`, `finance` | Prevents mixing Kubernetes workloads |

**Labels are data inside Prometheus; variables are selection controls in Grafana.** Creating a variable named `service` does not create a `service` label in TSDB. If an exporter only emits `job` and `instance`, a `service`-based dropdown will be empty until you normalize labels via target relabeling or instrumentation.

### 2.1. Inspecting Labels via PromQL and the HTTP API

Before opening Grafana, run:

```promql
up{job="app"}
```

to inspect the actual label set and scrape status. From a terminal, check environment values:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/environment/values' \
  --data-urlencode 'match[]=up{job="app"}'
```

And services within an environment:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/service/values' \
  --data-urlencode 'match[]=up{job="app",environment="production"}'
```

Both commands apply only when the Prometheus API is reachable at `localhost:9090` or via an authorized proxy. In production, use HTTPS/auth per infrastructure policy. Never assume `environment` always exists or is named `prod` instead of `production`.

**Important:** label/series API results may include historical label values from TSDB even after a target leaves service discovery. Thus an instance appearing in a dropdown does not prove it is currently scraped successfully. Cross-check instant `up` and the Prometheus Targets page to distinguish them.

### 2.2. Choosing Labels That Uniquely Identify a Workload

If multiple clusters share `service="checkout"` and `instance="10.0.0.5:8080"`, a selector with only `service` + `instance` can **merge data from two unrelated clusters**. In multi-cluster setups, the variable chain may look like:

```text
cluster → environment → namespace → service → instance
```

You do not always need every layer. Keep only the dimensions **genuinely required to disambiguate data** and let operators narrow from broad scope to target. More layers mean more Grafana queries to refresh child lists.

## 3. Grafana Variable Types: Choosing the Right One

Grafana supports several variable types. With Prometheus, these are the most common:

| Variable Type | Value Source | When to Use |
| --- | --- | --- |
| **Query** | Queries a data source, e.g., Prometheus label values | Environments, services, and instances that change with data |
| **Custom** | Static declared list | Small, curated list such as `production, staging` |
| **Data source** | List of data sources of a type, e.g., multiple Prometheis | Deliberately switching metrics backends |
| **Constant** | Fixed value reused in queries/links | Dashboard config not meant for viewer edits |
| **Text box** | Manual viewer text input | Filtering by an unlisted value; requires permission/scope care |
| **Interval** | Predefined time durations | Letting viewers adjust smoothing from fixed windows |
| **Filters** | Interactive label filters applied to Prometheus data source queries | Ad-hoc filtering across panels when truly needed |

This lesson uses **Query** for `environment`, `service`, and `instance`, since values change as replicas, services, or environments are deployed. If an organization wants to **strictly permit only two environments**, a **Custom** variable for `environment` can work, though the static list must be updated whenever a new environment arrives.

### 3.1. Query Variables Have Multiple Query Types

In modern Grafana Prometheus data sources, creating a **Query** variable lets you select:

- **Label names** — retrieves label names.
- **Label values** — retrieves values of a label, optionally scoped by metric/selector.
- **Metrics** — retrieves metric names.
- **Series query** — retrieves matching series.
- **Query result** — runs PromQL and extracts choices from the result.
- **Classic query** — legacy syntax like `label_values(up, instance)`, kept for compatibility but **marked deprecated by Grafana** in newer releases.

**Do not confuse** the `label_values(metric, label)` syntax of a *Grafana Classic query variable* with a **PromQL function**. Typing `label_values(...)` into the Prometheus Expression Browser will not run as standard PromQL.

References at the end point to Grafana's Prometheus template variables documentation, including Query types by version. UI button names and locations can change across Grafana upgrades; verify against your running version.

## 4. Three-Variable Chained Architecture

We will build a dashboard with the chain:

```mermaid
flowchart LR
    DS["Prometheus data source"] --> E["environment<br/>production / staging"]
    E --> S["service<br/>checkout / payments<br/>depends on environment"]
    S --> I["instance<br/>depends on environment + service"]
    E --> I
    E --> P["PromQL panels"]
    S --> P
    I --> P
```

Expected selections:

| User Selection | `environment` Variable | `service` Variable | `instance` Variable |
| --- | --- | --- | --- |
| Production → checkout | `production` | `checkout` | `checkout-a:8080`, `checkout-b:8080` |
| Production → payments | `production` | `payments` | `payments-a:8080` |
| Staging → checkout | `staging` | `checkout` | `checkout-stg:8080` |
| Staging → payments | `staging` | `payments` | `payments-stg:8080` |

If the dashboard allows **Multi-value**, a user can select both `checkout` and `payments` in production; `instance` will contain the union of instances across **all selected services**. This works as desired only when child variable queries use the right **regex matcher** operator.

### 4.1. Chain Design Rules

1. **Parent variables precede child variables**: `environment` → `service` → `instance`.
2. **Child variables reference parent variables in their selector**: never let `instance` pull values across all environments.
3. **Use the same label schema across queries and dashboard**: if the source uses `env`, use `env`, rather than silently renaming it in panels.
4. **Keep minimum sufficient identity**: include `cluster`/`namespace` if services or instances can collide.
5. **Define a policy for Multi-value and All**: single selection interpolates differently from multiple selections.
6. **Ensure selectors actually constrain data**: repeat parent filters in panel queries, not just in child variable dropdowns.

### 4.2. Parent Changes, Child List Updates

When a viewer switches `environment` from production to staging, Grafana re-evaluates `service` and `instance` queries based on dependencies. This is a **chained variable** (*cascading variable*), not a Prometheus JOIN. Grafana queries the data source for matching choices using the interpolated selector.

If data includes a production instance missing the `environment` label, it **will not appear under staging** when filtered strictly. Avoid loosening wildcards arbitrarily just to make old values appear: fix missing metadata at instrumentation or relabeling.

## 5. Creating the `environment` Variable

In Grafana, open the dashboard to edit, go to **Edit → Dashboard settings/options → Variables** (exact UI labels vary by version), and add a new variable:

| Property | Suggested Value |
| --- | --- |
| **Name** | `environment` |
| **Label** | `Environment` |
| **Type** | `Query` |
| **Data source** | The dashboard's Prometheus data source |
| **Query type** | `Label values` |
| **Label** | `environment` |
| **Metric** | `up{job="app"}` or chosen source metric |
| **Regex** | Leave blank initially |
| **Sort** | Alphabetical ascending |
| **Refresh** | On dashboard load |
| **Multi-value** | Off in basic lab; can enable in expansion step |
| **Include All** | Off initially to avoid querying the entire fleet by accident |

In modern Grafana, **Label values** is a query type in the variable editor UI, not a PromQL expression. Here, `up{job="app"}` scopes environment values to series from job `app`.

**Expected preview:**

```text
production
staging
```

If preview is empty, run `up{job="app"}` in Explore to verify that the `environment` label actually exists. If the label is named `deployment_environment`, use that name in queries and panels or normalize it at scrape time; a Grafana variable named `environment` **does not rename the underlying label**.

### 5.1. When Only Fixed Environments Are Needed

If the organization wants strictly two choices, use a **Custom variable** instead of Query:

```text
Name: environment
Values: production, staging
```

Pros: the list never changes when metrics expire; cons: manual updates are needed when a new environment appears. **A Custom variable does not confirm that the environment actually has metrics** in Prometheus. Choosing a value with no data leaves panels empty.

### 5.2. Which Data Source Is Used for Discovery?

A dashboard can reference multiple data sources. A Query variable **must point to the Prometheus data source** matching the right environment/tenant. If the variable queries Prometheus A while panels query Prometheus B, `service="checkout"` may exist in A and not in B, producing empty panels despite full dropdowns.

For multi-Prometheus setups, a Data source variable can sit at the top. However, **switching data sources does not rename `environment` labels** or make label schemas compatible across backends. Keep schemas consistent and verify access permissions per data source.

## 6. Creating the `service` Variable Dependent on `environment`

Add a second Query variable:

| Property | Suggested Value |
| --- | --- |
| Name | `service` |
| Label | `Service` |
| Type / Data source | Query / same Prometheus |
| Query type | Label values |
| Label | `service` |
| Metric / selector | `up{job="app",environment=~"${environment:regex}"}` |
| Regex | Leave blank |
| Refresh | On dashboard load |
| Multi-value | Enabled |
| Include All | Enabled if the dashboard supports viewing all services in an environment |

**Important:** The Query field of `service` **references** `environment`:

```text
up{job="app",environment=~"${environment:regex}"}
```

When `environment=production`, Grafana interpolates the equivalent selector:

```promql
up{job="app",environment=~"production"}
```

and Label values of `service` returns values belonging to production:

```text
checkout
payments
```

Switching to staging instructs Grafana to look up `service` in staging. In our sample data both list `checkout` and `payments`; in real systems, two environments can have **different sets of services**.

### 6.1. Why Use `=~` Instead of `=` in Child Variable Queries?

If you are certain `environment` allows only one value, the expression:

```text
up{environment="$environment"}
```

works. But once **Multi-value** or **Include All** is enabled, Grafana interpolates multiple selections into a **regular expression**—for example combining `production` and `staging` into an alternation expression. In that case:

```text
up{environment=~"${environment:regex}"}
```

is the correct form. `=` requires exact equality to **one literal string**, not a regex alternation. To stay compatible with enabling multi-value later, this lesson consistently uses `=~` for variable-driven labels.

### 6.2. Dependency Ordering When Referencing Variables

Grafana automatically detects that `service` depends on `environment` when `service`'s query references the parent variable name. For UX, place `environment` **to the left of / before** `service` in the Variables list. Changing environment refreshes dependent values in the UI.

Putting `service` ahead of `environment` confuses operators because the dropdown order contradicts the dependency order. Furthermore, each dependency layer adds requests and dashboard load latency. Keep the chain deep enough to solve the problem, not deeper just because you can.

### 6.3. Ensuring `service` Excludes Unrelated Jobs

An unscoped `up{environment=~"..."}` without `job` can pull `service` labels from any exporter, including internal tooling exporters if they happen to share a `service` label. Here, `job="app"` bounds the scope:

```text
up{job="app",environment=~"${environment:regex}"}
```

If a real system splits one service across multiple jobs (e.g., `checkout-web` and `checkout-worker`), list the permitted jobs or pick a canonical metric with reliable label coverage. **Know your service definition**: an exporter's `service` label does not always map 1:1 to inventory system names.

## 7. Creating the `instance` Variable Dependent on Environment and Service

Add a third Query variable:

| Property | Suggested Value |
| --- | --- |
| Name | `instance` |
| Label | `Instance` |
| Type / Data source | Query / same Prometheus |
| Query type | Label values |
| Label | `instance` |
| Metric / selector | `up{job="app",environment=~"${environment:regex}",service=~"${service:regex}"}` |
| Regex | Leave blank initially |
| Refresh | On dashboard load |
| Multi-value | Enabled |
| Include All | Enabled; useful by default when viewing all replicas of a service |

The child variable selector includes both parent conditions:

```text
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
```

When selecting `environment=production` and `service=checkout`, preview displays:

```text
checkout-a:8080
checkout-b:8080
```

Switching to `service=payments` changes the instance list to `payments-a:8080`. Prometheus configuration did not change: **Grafana simply re-queried label values** with a different selector.

### 7.1. With Multiple Services Selected

Suppose the operator picks both `checkout` and `payments` in production; an equivalent interpolated selector is:

```promql
up{job="app",environment=~"production",service=~"(checkout|payments)"}
```

Label values for `instance` returns the union of instances across **both services**. When the viewer picks `instance=All`, panels must still retain the `environment` and `service` filters because `instance=~".*"` alone is too broad.

### 7.2. Duplicate Instance Names Across Environments

Suppose both production and staging have `instance="10.0.0.10:8080"` in different clusters. The instance dropdown may show identical strings. That **does not uniquely identify the source**. Panel queries must retain `environment` and possibly `cluster`/`namespace`:

```promql
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

When disambiguating multiple clusters precisely, add `cluster` to the variable chain or use unique target identity labels rather than treating IP/port as a global identifier.

### 7.3. When a Selected Service Has No Instances in the Current Window

A service may exist in TSDB while having no active targets left, or all its targets may have been dropped from discovery. The `instance` variable can be:

- **Empty** if the selector matches no series in the queried range.
- **Populated with stale/old instances** if the label values API returns historical data.
- Populated with instances while the current `up` panel shows **no samples** due to staleness.

Do not confuse an empty dropdown with `up=0`. To verify whether targets are still managed or scraped successfully, check Prometheus **Targets** and instant `up`; to alert on replicas missing from discovery, use an independent **desired replicas/inventory** source.

## 8. Multi-Value and Include All: The Most Common Source of Mistakes

Viewers often want to select multiple services or all instances. In Grafana, this is enabled via the **Multi-value** and **Include All** options on a variable.

| Selection Mode | Example User Selection | Recommended PromQL Selector |
| --- | --- | --- |
| Single environment | `production` | `environment="production"` works as exact match |
| Two environments | `production`, `staging` | `environment=~"(production|staging)"` |
| Two services | `checkout`, `payments` | `service=~"(checkout|payments)"` |
| All instances in scope | `All` | `instance=~"<interpolated regex>"` alongside environment/service |

**Rule of thumb:** whenever a variable allows **Multi-value** or **Include All**, use PromQL's **`=~`** operator instead of **`=`** for label matchers consuming that variable. With:

```promql
up{
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Grafana interpolates one or more values into a valid regex before querying Prometheus.

### 8.1. Anti-Pattern: Exact Matching with Multiple Values

**Error-prone:**

```promql
up{service="$service"}
```

When Multi-value selects both `checkout` and `payments`, `$service` interpolates into a regex or multi-value expression. A selector using `=` will fail to match any label value or behave unexpectedly because no actual service label equals that combined expression string.

**Correct:**

```promql
up{service=~"${service:regex}"}
```

An interpolated form has semantics equivalent to `service=~"(checkout|payments)"`. In PromQL, regex label matchers anchor against **the entire label value**, not arbitrary substrings.

### 8.2. Default All vs. Custom All Value

With **Include All** enabled, Grafana typically combines the variable's current choices into a regex representing **the set of values returned by the query variable**. For a small list:

```text
checkout
payments
```

the interpolated All value may correspond to `(checkout|payments)`. This keeps scope bounded to the dropdown list, though with thousands of services the generated regex can grow **very long** and expensive.

Grafana also allows setting a **Custom all value**, such as:

```text
.*
```

That matches any string, no longer bounded to the dropdown list. **Custom all values are not escaped like normal multi-value combinations**. Thus an All value of `.*` can scan a much broader dataset than intended.

Example:

```promql
up{
  environment=~"${environment:regex}",
  service=~".*",
  instance=~".*"
}
```

If `environment` narrows to production, the query stays scoped to production at least, yet it can still include target metrics outside the intended service set if other filters are loose.

**Subtle Prometheus pitfall:** a matcher like `service=~".*"` **matches the empty string**; under Prometheus selector semantics, it can match series **that lack a `service` label altogether**. This matters when some exporters omit the label. If the goal is "every series with a **non-empty `service` label**", `.+` fits better than `.*`, though check whether empty values are valid in your data model.

### 8.3. Using `All` Across Multiple Tiers

Suppose All is allowed for environment, service, and instance. When a user picks:

```text
Environment = All
Service     = All
Instance    = All
```

the query can scan **all data for the job**. That can work for an overview dashboard, but on a dashboard meant to triage **a single service**, it causes problems:

- Summed QPS across multiple services under a panel still titled "Checkout QPS".
- p95 latencies across different environments blended together, losing business meaning.
- Hundreds of series on one chart, increasing Prometheus load and cluttering the graph.
- Series with missing/broken labels leaking into denominators or sums.

**Recommendation:** on single-service dashboards, restrict `environment` to **one** value and `service` to one or a few within it; enabling All on `instance` suffices for most triage. On multi-service overview dashboards, allow `service` All only if aggregations retain `service` in `by(...)` and panel labels/legends clearly identify each service.

### 8.4. Escaping Labels with Special Characters

Values like `instance="10.0.1.12:9100"`, `service="api.v2"`, and `pod="checkout-76c7b9c4df-x2"` contain dots, colons, hyphens, or regex metacharacters.

With:

```promql
up{service=~"${service:regex}",instance=~"${instance:regex}"}
```

the `:regex` formatter escapes regex-significant characters in selected values and joins multiple selections into a valid regex. For example, literal `api.v2` must have `.` escaped; otherwise the regex matches `api-v2` or `apixv2` as well.

**Avoid `${service:raw}` out of habit**: the `raw` formatter bypasses data-source escaping. Use it only when intentionally passing a controlled raw expression, never for everyday user-selected service lists.

### 8.5. Custom Values and Scope Expansion Risk

If users are allowed to enter **custom values**, typing `.*` into a regex context can mean "all values" depending on formatter/escaping. With `:raw`, this scope expansion risk is even clearer.

Dashboard variables are primarily **navigation and filtering conveniences**, not an access-control boundary. To restrict access to production metrics, configure data source permissions, tenant/org isolation, and backend access controls; hiding production in a dropdown does not block direct queries.

## 9. Interpolation Syntax: `$var`, `${var}`, Formatters

Grafana substitutes variables with selected values when sending queries or building titles/links:

| Syntax | Purpose | Example |
| --- | --- | --- |
| `$service` | Short and readable at word boundaries | `service=~"$service"` |
| `${service}` | Braced when adjacent to other text | `${service}-worker` in titles or queries |
| `${service:regex}` | Formats as regex, ideal for Prometheus multi-value | `service=~"${service:regex}"` |
| `${instance:raw}` | Passes value without data-source-specific escaping | Use only with controlled inputs/semantics |
| `${service:text}` | Human-readable display text, useful in titles | `Service: ${service:text}` |
| `${service:queryparam}` | Formats URL query parameters for dashboard links | `var-service=...` |

Avoid legacy `[[service]]` syntax in new dashboards; Grafana keeps some backward compatibility, but current guidance prefers `$service` or `${service}`.

### 9.1. Readable Values in Titles

Panel title:

```text
Request rate — ${environment:text} / ${service:text}
```

When multiple services are chosen, the title shows the display text of selections rather than raw regex syntax. **The `:text` formatter fits display strings**, whereas `:regex` fits selectors.

### 9.2. Variables Inside Metric Names or Text Fragments

When placing a variable adjacent to other identifier characters, use braces:

```text
${service}-overview
```

Instead of:

```text
$service-overview
```

to prevent unexpected variable-name parsing. In real PromQL, **do not construct metric names dynamically from arbitrary variables** when label matchers solve the need; querying stable metric families with labels is far easier to manage.

### 9.3. PromQL Does Not Understand Grafana Variables

Copying directly from Grafana:

```promql
rate(http_requests_total{service=~"$service"}[$__rate_interval])
```

into the Prometheus Expression Browser or `promtool test rules` produces an expression that **is invalid or lacks variable definitions**. Before testing in Prometheus, substitute concrete values:

```promql
rate(http_requests_total{service="checkout"}[5m])
```

This is especially important for **recording rules and alerting rules**: they evaluate inside Prometheus on fixed schedules with no concept of a Grafana viewer's environment/service/instance selection.

## 10. Using Variables in Panel PromQL

Good variable design helps only if **every panel enforces the proper scope**. Suppose an HTTP counter metric:

```text
http_requests_total{
  job="app",
  environment="production",
  service="checkout",
  instance="checkout-a:8080",
  code="200",
  method="GET"
}
```

Note this metric is **illustrative**; Spring Boot/Micrometer apps may emit `http_server_requests_seconds_count` or other names/labels. Always verify actual metrics and label sets before copying.

### 10.1. Per-Instance Scrape Health Panel

```promql
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

For one environment and one service, the result covers instances in scope; `1` means the latest scrape succeeded, `0` means it failed. Non-existent series are not represented as 0 automatically.

Display suggestions:

- **Stat** for a single specific instance.
- **State timeline** or **Time series** for multiple instances.
- Set legend/Display name to `{{instance}}`, adding `{{service}}` if viewing multiple services.
- If an instance disappears from discovery, the panel may omit its row; maintain separate target-coverage charts/alerts.

### 10.2. Request Rate by Service

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Because `http_requests_total` is a counter, apply `rate()` **per series** before `sum by(...)`. This gives requests/second across selected instances. Keeping `environment` and `service` prevents merging distinct services when All is chosen.

If a viewer picks **one specific instance**, the chart shows traffic handled by that instance. If All instances are chosen, it sums across instances in scope. **Never title the chart "Total service traffic" if the viewer can narrow it to a single instance.**

### 10.3. 5xx Error Rate by Service

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}",
    code=~"5.."
  }[$__rate_interval])
)
```

Units are **errors/second**, not percentage. If the app uses `status` instead of `code`, change the label name. Never alter operators or regexes just to make numbers appear.

### 10.4. 5xx Error Ratio (%)

```promql
100 *
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}",
    code=~"5.."
  }[$__rate_interval])
)
/
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Both sides **group by `environment,service`** so division matches identical request populations. The denominator must include all requests in the same scope; the numerator must be 5xx within that exact scope.

**Warning:** If a service has never emitted `code="5xx"`, the numerator may be absent so division yields no result element. If the denominator is 0, the result can be `NaN`. When multi-service selection is allowed, never assume no-data equals 0% errors; define an explicit zero-traffic/no-data policy.

### 10.5. p95 Latency Across Instances

Suppose classic histogram `http_request_duration_seconds_bucket` carries matching labels:

```promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(http_request_duration_seconds_bucket{
      job="app",
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval])
  )
)
```

With multiple services selected, this returns **separate p95 per environment/service**, not all services lumped together. Buckets must include `le="+Inf"` and compatible boundaries. **Never use `avg(p95_per_instance)`** for service p95: quantiles are not linear; merge buckets first, then call `histogram_quantile()`.

For **per-instance p95**:

```promql
histogram_quantile(
  0.95,
  sum by (environment, service, instance, le) (
    rate(http_request_duration_seconds_bucket{
      job="app",
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval])
  )
)
```

A `_seconds` duration metric is in **seconds**. Pick the appropriate Grafana unit (seconds with auto-formatting or multiply by 1000 and pick ms) to prevent misreading. Native histograms use different syntax and do not use `_bucket`/`le` if the source only emits native samples.

### 10.6. Per-Node CPU Does Not Automatically Match App Instances

Service dashboards often include CPU. Node Exporter provides:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[$__rate_interval])
  )
)
```

However, Node Exporter's `instance="node-a:9100"` **does not match** the application's `instance="checkout-a:8080"`. Never plug the app's `$instance` variable directly into Node Exporter metrics—it will return empty or filter the wrong host.

When you need CPU for the host running a service, use a **shared stable label** (like `node`, `cluster`, or a managed mapping) with a dedicated node variable, or use container/process metrics with matching labels. Any app ↔ node JOIN must rest on properly normalized keys, not arbitrary port-stripping regex hacks.

## 11. Time Variables in Grafana: `$__rate_interval` vs. `$__interval`

Grafana has built-in time variables. Two are frequently confused:

| Variable | Meaning | When to Use |
| --- | --- | --- |
| `$__interval` | Suggested step/resolution from time range and panel width | Aggregation/downsampling, queries needing an auto interval |
| `$__rate_interval` | Window calculated by Grafana for `rate()`/`increase()` from scrape interval and interval | **Preferred** for counter rates in Prometheus panels |
| `$__range` | Total duration currently viewed on dashboard, e.g., `1h` | Certain query_result variables or full-range analysis |
| `$__range_s` | Range length in seconds | Time-based calculations and query_result |
| `$__interval_ms` | Same as interval in milliseconds | When a query/plugin requires ms |

For Prometheus counters:

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

is usually safer than `[$__interval]`, because `$__interval` can become shorter than needed for `rate()` to capture enough scrapes. Grafana computes `$__rate_interval` from the configured scrape interval and panel resolution.

Under the Grafana Prometheus data source model, one interpretation of the window is:

```text
$__rate_interval ≈ max($__interval + scrape_interval, 4 × scrape_interval)
```

**Set the accurate scrape interval** in the Prometheus data source config or query Min step. If a target actually scrapes every 60s while Grafana thinks it is 15s, the auto window can be too short and `rate()` returns empty for lack of samples. Auto values also change when panels resize or viewers change the time range.

### 11.1. When Not to Use Built-in Ranges

Recording rules and alerting rules inside **Prometheus** do not know Grafana dashboard variables. When writing:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

in a rule, choose a fixed duration aligned with scrape/evaluation intervals. Never copy `$__rate_interval` into `prometheus.yml` or rule files, because Prometheus has no mechanism to interpolate it.

### 11.2. When to Use `Query result` Instead of `Label values`

If a variable should show only the **top 5 instances by QPS** over the dashboard time range, Label values cannot compute metric values. Grafana's **Query result** query type can run PromQL:

```text
query_result(
  topk(
    5,
    sum by (instance) (
      rate(http_requests_total{
        environment=~"${environment:regex}",
        service=~"${service:regex}"
      }[${__range_s}s])
    )
  )
)
```

Then configure the variable's Regex to **extract the `instance` value** from the result string. Set Refresh to **On time range change** if the query depends on the dashboard time span.

**Note:** `query_result(...)` is **Grafana variable query syntax**, not a standard Prometheus PromQL function. Inside the wrapper is the PromQL expression Grafana sends to the API. To test directly in Prometheus, run only the inner `topk(5,...)` expression with concrete values instead of variables.

Having a dropdown list only the top 5 instances helps triage, but carries a risk: **an instance outside the top 5 disappears from choices**, which does not mean it does not exist. For general operations dashboards, Label values is clearer; use Query result when ranking is explicitly desired.

## 12. Using Variables for Titles, Legends, and Drill-Down Links

A multi-environment dashboard must tell viewers **which scope they are looking at**. Seeing p95 = 350 ms without knowing whether it is production or staging easily causes bad decisions.

### 12.1. Dashboard and Panel Titles

Example dashboard title:

```text
Service health — ${environment:text} / ${service:text}
```

Panel title:

```text
HTTP 5xx (%) — ${service:text} / ${instance:text}
```

With Multi-value, `:text` renders human-readable selections rather than a query regex. If titles grow long when many values are selected, use a simpler title like "5xx by service" and show scope in the panel description.

### 12.2. Legends in Prometheus Panels

In Grafana, legends can interpolate series labels:

```text
{{environment}} / {{service}} / {{instance}}
```

This is a Prometheus panel series-label template, **distinct from Grafana's `$environment` variable**. If the query uses `sum by (environment,service)`, the `instance` label **has been aggregated away**, so `{{instance}}` becomes empty. Match legends to the labels preserved after `sum by(...)`.

### 12.3. Dashboard Links Preserve Selected Context

Between a "Service Overview" dashboard and an "Instance Investigation" dashboard, variables can pass via URL query parameters like:

```text
/d/<destination-uid>/<slug>?var-environment=production&var-service=checkout&var-instance=checkout-a%3A8080
```

In Grafana, **`var-<variable_name>`** sets variable values when opening a dashboard; multi-value variables can emit multiple parameters of the same name depending on link configuration. In the UI for dashboard links/data links, prefer **include current variable values** or appropriate formatters so Grafana handles URL encoding rather than concatenating strings manually.

Conceptual example:

```text
Source dashboard:
  environment=production
  service=checkout
  instance=checkout-a:8080

Destination dashboard receives:
  var-environment=production
  var-service=checkout
  var-instance=checkout-a%3A8080
```

**Link-sharing risk:** variable values in query strings can appear in browser history, access logs, and screenshots. Never store tokens, customer PII, or secrets in dashboard variables. If the destination uses different variable names or a different data source, the link may open the right dashboard with empty panels.

### 12.4. Data Links Using Series Labels

When a Time series panel displays p95 by service, configure a data link jumping to a detail dashboard using **the label of the clicked point/series** instead of only dashboard-wide variables.

For example, if the viewer clicks the `service="payments"` line on a multi-service chart, the destination should receive `service=payments` for that series. Passing `$service=All` would open all services instead of the one being investigated.

Keep the rule clear: **dashboard variables carry overall selected scope**, while series labels carry the clicked series identity. Test links in staging before publishing them in runbooks.

## 13. Repeating Panels or Rows by Variable

Grafana can generate **repeated panels/rows** for each value of a variable (e.g., one panel per instance) instead of crowding every series onto one dense chart.

### 13.1. When Does Repeating Fit?

Suppose production has three checkout instances. The on-call engineer wants to see:

```text
Row: checkout-a:8080    [QPS] [5xx] [p95]
Row: checkout-b:8080    [QPS] [5xx] [p95]
Row: checkout-c:8080    [QPS] [5xx] [p95]
```

Build one template row or panel using `$instance`, then set **Repeat by variable: instance**. Selecting multiple instances causes Grafana to replicate panels across selections.

Inside a repeated panel, the query might be:

```promql
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Each copy is interpolated by Grafana for its assigned instance; verify exact repeat and variable-scoping behavior in your Grafana version. **Never combine repeating across hundreds of instances with panels returning hundreds of series**, as panels × queries can grind dashboard rendering to a halt.

### 13.2. Comparing Two Display Styles

| Display Style | Pros | Cons |
| --- | --- | --- |
| One panel with multiple lines by `instance` | Easy to compare trends; fewer panels | Hard to read with many replicas |
| Repeat panel by `instance` | Dedicated area per instance; easy drill-down | More panels and more queries |
| Repeat row by `service` | Clear separation per service; helpful multi-service | Can create a very long page; bound service count |
| Per-service aggregation | Clean panels; great for SLO/service health | Can mask a single misbehaving replica |

**Suggestion:** overview dashboards should stick to **per-service** charts; investigation dashboards can repeat **per-instance** when instance counts are reasonable. Always control how far users can expand "All instances".

### 13.3. Repeating Is Not Access Control

A dashboard repeating panels for `service=checkout` does not stop a user from opening a URL selecting `payments` if the data source allows querying it. Repeating is purely a display feature. Permissions and tenant isolation must be enforced at the data source/backend or access architecture, never by hiding/selecting UI variables.

## 14. Scaling from One Prometheus to Multiple Data Sources

In some organizations, production and staging live in **separate Prometheus data sources**, not just different `environment` labels. Two designs apply:

### 14.1. One Data Source, Distinguished by Label

Assume Prometheus or the metrics backend stores both environments with accurate labels:

```promql
up{environment=~"${environment:regex}",service=~"${service:regex}"}
```

Pros: one data source; label-chained variables; easy multi-environment overviews if permitted. Cons: demands strict **label governance** and environment-level data permissions; dropdown variables do not stop users from querying another environment.

### 14.2. Data Source Variable, Each Source Holding Separate Environments

Assume data sources:

```text
prometheus-production
prometheus-staging
```

You can create a **Data source** variable of type **Prometheus**, then configure panels and Query variables to use the selected data source. Picking a data source switches backends; `service`/`instance` variables query **that selected backend**.

Here, you may not need an extra `environment` variable in PromQL if each backend holds a single environment and source identity is obvious, though dashboard titles should tell viewers which backend is active. If both backends carry `environment` labels too, keep conventions uniform and never assume the data source name matches the `environment` label value.

### 14.3. Why Regex Across Environments Is Unsafe Without Proper Permissions

If a data source lacks label/tenant access controls and is shared with a group meant to view only staging, setting `environment=staging` as the default variable **is not security**: users can write custom queries or enter custom values. When isolation is required, enforce data source permissions, multi-tenancy controls, or proxy/backend policies.

## 15. Version-Controlled Configuration

A complex dashboard with Query variables, panels, links, and layouts should be managed by **exporting dashboard JSON**, committing to version control, and reviewing changes before rollout.

### 15.1. Why Version-Control Variables?

- Prevents unrecorded manual edits to `service` queries in production.
- Makes it easy to spot what broke an instance dropdown.
- Lets reviewers check that every panel moved properly from `=` to `=~`.
- Preserves history of who enabled Multi-value/All or set Custom all value to `.*`.
- Makes rollback straightforward after rolling out a new data source.

Grafana dashboard JSON models manage variables (for instance under `templating.list` in many schemas), yet **do not hand-craft JSON templates assuming portability across all versions**. Fields like query models, datasource UIDs, current values, and schema versions change by release and query type. For real dashboards, configure variables in a compatible UI, export **the real JSON model**, store it in your repository, and validate via your CI pipeline.

### 15.2. Standardizing Names and Defaults

Use consistent variable names across related dashboards:

```text
environment
service
instance
cluster (if needed)
namespace (if needed)
```

Keep parent → child ordering, consistent UI Labels, query types, and defaults. When exporting/importing across environments, verify **data source UID mapping** and label coverage before assuming portability.

### 15.3. Minimizing Unnecessary Divergence

Do not roll out an untested template dashboard across services if exporters use different label schemas. A "reusable" dashboard depends on a **stable metric/label contract**. If `checkout` uses `status` while `payments` uses `code`, merely switching `$service` silently breaks the 5xx panel. Standardize instrumentation or write explicitly scoped queries rather than pretending one selector handles every schema.

## 16. Performance and Cardinality with Thousands of Variable Choices

Query variables are not free: Grafana calls Prometheus to fetch label values and refreshes them on dashboard load or parent change. Deep variable chains multiply requests whenever a user changes environment.

### 16.1. From Series Label Values to TSDB Cost

Suppose an environment has:

```text
20 services × 40 instances/service = 800 instance choices
```

If the `instance` variable does not filter by environment/service, Grafana fetches all 800 instances—or far more if other clusters and historical series exist. Combined with `Repeat panel by instance` and `All`, that spawns **hundreds of panels**, each running one or more PromQL queries.

Costs extend beyond a long dropdown:

- Prometheus evaluates label/series queries against the TSDB index.
- Grafana tracks template state, cascades refreshes, and interpolates every query.
- Panel queries send heavy concurrent traffic to Prometheus, risking query limits/timeouts.
- The browser renders dozens of charts, making it harder for users to spot the affected instance.
- Building an All regex from hundreds of values creates huge, hard-to-debug selectors.

**Good design** reduces **selected/displayed** series before plotting, instead of raising timeouts and query concurrency.

### 16.2. Optimization Strategies

1. **Filter parent-to-child:** environment → service → instance; never list instances across all of Prometheus.
2. **Pick lightweight metrics for Label values:** `up` typically has one series per target per job, unlike HTTP counters with thousands of `route×method×code` combinations.
3. **Avoid unnecessary dependency tiers:** each tier adds requests; keep only dimensions actually used for triage.
4. **Configure Refresh deliberately:** On dashboard load for most label variables; On time range change when a query variable depends on `$__range` or time spans.
5. **Avoid repeating All over hundreds of instances:** cap choices or use summary tables/service aggregations for drill-down.
6. **Cache choices sensibly:** avoid re-querying every second when service lists rarely change.
7. **Inspect Query Inspector and Prometheus responses:** find the slowest request instead of guessing.
8. **Normalize labels in instrumentation:** a variable driven by routes containing dynamic user IDs hurts both TSDB and the UI.
9. **Bound dashboard time spans sensibly:** multi-month p95 or rate queries generate massive point counts even with tight variables.
10. **Separate overview and detail dashboards** instead of cramming every metric of every instance onto one page.

### 16.3. Be Careful When Variable Regex Shortens Names

Grafana provides a **Regex** field in the variable editor to filter or extract display text. Given instance values:

```text
checkout-a.prod.svc:8080
checkout-b.prod.svc:8080
```

you might write a regex to extract just the host:

```regex
/^([^.:]+)/
```

However, if the regex turns the actual value sent into PromQL into `checkout-a` without host:port, `instance=~"checkout-a"` will **match no label value** in TSDB. Do not rewrite values solely to prettify names without inspecting **Preview of values** and the interpolated query.

To display friendly labels while filtering on raw values, use your variable type/version's text/value mapping feature, or keep raw values in queries and customize legends. Stripping suffixes can also cause two instances with the same hostname on different ports to **collide**.

### 16.4. Broad All Wildcards and Missing Labels

A query:

```promql
sum by (service) (
  rate(http_requests_total{service=~".*"}[5m])
)
```

can match series **that have no `service` label** because `.*` matches empty strings. When data lacks labels, aggregated results can show an empty-service row or include unintended traffic. To require a **non-empty label**, use `service=~".+"` if aligned with your data policy; better yet, fix labels at the source.

In multi-tenant dashboards, wildcards are just filters—not access controls. Enforce data source permissions and backend policies so users cannot read metrics outside their scope.

## 17. Runbook: Empty Variable, Empty Panel, or Wrong Environment

Troubleshoot sequentially: **actual labels → query variable → interpolation → panel PromQL → target/data source**. Do not tweak regexes blindly before locating the failing layer.

```mermaid
flowchart TD
    A["Empty dropdown or wrong panel"] --> B{"Does Prometheus have metric + right labels?"}
    B -->|No| C["Check Targets, discovery,<br/>relabeling, and exporter"]
    B -->|Yes| D{"Does variable query return choices?"}
    D -->|No| E["Check data source, Query type,<br/>Label/Metric selector, and parent"]
    D -->|Yes| F{"Do dependent variables update properly?"}
    F -->|No| G["Check order, reference names,<br/>Multi-value/All, and Refresh"]
    F -->|Yes| H{"Is panel query valid after interpolation?"}
    H -->|No| I["Use Query inspector;<br/>compare = vs =~ and regex escaping"]
    H -->|Yes| J{"Right source + scope + time range?"}
    J -->|No| K["Check data source, range,<br/>instance labels, and rate interval"]
    J -->|Yes| L["Inspect no-data, metric schema,<br/>query load, and visualization"]
```

### 17.1. Step 1 — Inspect Raw PromQL on the Right Data Source

Using the example system, open Prometheus Expression Browser or Grafana Explore:

```promql
up{job="app"}
```

Check whether `environment`, `service`, and `instance` labels appear as expected. If `service` is absent, a `service` variable cannot invent it. Check target relabeling/metadata in Prometheus.

**Verification questions:** Does `checkout-a:8080` actually carry `environment="production"`, or only `job` and `instance`? Is `environment` an example name or your real schema? Is there a `cluster` label that must be kept?

### 17.2. Step 2 — Test Each Query Variable Independently

In the Variable editor, check Preview of values:

1. `environment`: Label values query on `up{job="app"}` should list expected environments.
2. `service`: selector with `environment=~"${environment:regex}"` should list services in the selected environment.
3. `instance`: selector with both environment and service should list matching instances.

If a parent variable hasn't been created or is misspelled (e.g., referencing `$env` when the variable is `environment`), child variables return empty or query wrongly. Fix variable references and ordering.

### 17.3. Step 3 — Separate Exact vs. Multi-Value Matchers

If preview/panel works for one service but breaks when multiple are selected:

```promql
up{service="$service"}
```

change to:

```promql
up{service=~"${service:regex}"}
```

Also inspect **Include All** and Custom all value. If set to `.*`, check whether panel queries lost scope. When labels contain dots, pluses, or parentheses, use regex formatting rather than `:raw`.

### 17.4. Step 4 — Inspect the Query Actually Sent to Prometheus

In the panel, open **Query inspector** or your version's query debug view. Read the PromQL **after Grafana interpolates variables**:

```text
Expected:
  up{environment=~"production",
     service=~"checkout",
     instance=~"(checkout-a:8080|checkout-b:8080)"}

Unexpected:
  up{environment="$environment",service="$service",instance="$instance"}
```

If variables remain un-interpolated, you likely used the wrong variable name, the dashboard is missing the variable, or you pasted a template into **Prometheus UI**, which does not recognize Grafana syntax. Also inspect data source and query time range.

### 17.5. Step 5 — Variable Has Choices, Yet Panel Shows No Data

Cases to separate:

- **Metric mismatch:** variable reads `up` which has labels, while `http_requests_total` lacks `service` or has a different metric name.
- **Time mismatch:** `rate` window is too short for the scrape interval, or the dashboard time range has no samples.
- **Staleness:** label values exist historically, yet instant queries return no samples.
- **Replica mismatch:** Node Exporter `instance` differs from application `instance`.
- **Inconsistent filters:** one panel keeps `environment`, another filters only `service` and merges production/staging.
- **No traffic:** HTTP counter for a status/route has not been initialized, or error ratio lacks a numerator.
- **Data source mismatch:** variable reads Prometheus A while panel reads Prometheus B.

Run the **panel's bare metric selector** in Explore with concrete values before wrapping in `rate`/`sum`/`histogram_quantile`:

```promql
http_requests_total{
  job="app",
  environment="production",
  service="checkout",
  instance="checkout-a:8080"
}
```

If the raw vector is already empty, fix **schema/selector/source** first rather than tweaking histograms or legends.

### 17.6. Step 6 — Check Refresh and Timing

If a variable query uses `query_result(max_over_time(...[${__range_s}s]))` with Refresh set to On dashboard load, changing the time range will not update the dropdown. Set **On time range change** whenever a variable query depends on the time range.

For plain Label values, On dashboard load is usually fine for slowly changing lists. If a newly deployed service is missing, viewers may need to reload or refresh variables. **Do not set aggressive refreshes on mostly static variables** just to handle rare deployments.

### 17.7. Step 7 — Verify Access Scope

If `production` does not appear in a variable while the Prometheus API still holds production series, **do not assume Grafana blocked access**. The variable editor may filter/hide production while the user can still query the data source. Enforce real isolation via data source/backend permissions and Grafana RBAC.

### 17.8. Quick Troubleshooting Table

| Symptom | Likely Root Cause | Check / Fix |
| --- | --- | --- |
| Environment dropdown empty | Prometheus lacks `environment` label, or wrong Metric selector | Inspect raw `up`, label values API |
| Service dropdown ignores environment changes | Service query does not reference parent variable | Add environment matcher; fix variable name |
| Instance dropdown lists hosts from other services | Missing `service` filter in instance query | Add both `service` and `environment` matchers |
| Single value works; multi-value returns empty | Used `=` with regex/multi-selection | Switch to `=~"${var:regex}"` |
| All returns data from other environments | Custom All `.*` plus missing environment filter | Enforce full scope in every panel query |
| All pulls series missing the label | `service=~".*"` matches empty strings | Tighten scope; inspect label coverage |
| Instance appears in dropdown but `up` is empty | Historical series; target left discovery | Check Prometheus Targets and instant `up` |
| p95 panel wrong or empty | Wrong histogram labels/`le` or missing buckets | Check raw buckets, rate, and aggregation |
| CPU panel empty when filtered by app instance | App port differs from Node Exporter port | Use node mapping or container/process metrics |
| Grafana dashboard loads slowly | Deep chains, huge regexes, too many panels | Bound variables and reduce repeats |
| Switching services leaves title saying "Checkout" | Hardcoded title | Use `${service:text}` or a generic title |
| Link to another dashboard drops scope | Forgot to pass `var-environment`/`var-service` | Enable include current variable values in links |
| Panel accidentally merges services | `sum(...)` drops `service` | Use `sum by(service,...)` per intent |
| Variable works yet users see unauthorized data | Mistook dropdown for access control | Enforce permissions at data source/backend |
| Regex shortening instance name breaks panels | Variable value was truncated | Check Preview; keep raw label value |

## 18. Lab: Building an `environment → service → instance` Dashboard

**Objective:** Build a reusable dashboard on a Prometheus data source in Grafana with three chained dropdowns, an `up` panel, a QPS panel, and a 5xx error ratio panel. Test single and multi-instance selections without cross-environment mixing.

### Prerequisites

- **Edit dashboard** permission in a test Grafana instance.
- Connected Prometheus data source.
- Prometheus containing series (or simulated metrics matching Section 2) with `environment`, `service`, and `instance`.
- If `http_requests_total` is unavailable, choose a real business counter and adjust `code`/`method` labels accordingly.
- Do not run load tests or modify production scrape/relabeling just to generate lab data.

### Step 1 — Inspect Data Source and Source Labels

In Grafana **Explore**, select the Prometheus data source and run:

```promql
up{job="app"}
```

Inspect at least two samples with different labels. Record:

```text
environment: production/staging or another label name?
service:     checkout/payments or another label?
instance:    hostname:port or target ID?
job:         app or a specific job name?
```

If these labels do not exist, adapt the variable plan to match your actual data rather than building a broken dashboard and blaming Grafana.

### Step 2 — Create New Dashboard and Select Data Source

Create an empty dashboard in your test Grafana instance. Name it meaningfully, e.g., "Prometheus | Service Overview". Go to **Dashboard options/settings → Variables**, add Query variable `environment` with Query type **Label values**, label `environment`, Metric `up{job="app"}`.

Confirm Preview shows `production`/`staging`. Set **Sort = Alphabetical** and **Refresh = On dashboard load**. Keep Multi-value disabled on `environment` initially to test one environment at a time.

### Step 3 — Create the `service` Variable

Add a Query variable:

```text
Name: service
Query type: Label values
Label: service
Metric:
  up{job="app",environment=~"${environment:regex}"}
Multi-value: On
Include All: On
```

Save and switch Environment between production and staging. Confirm Preview lists services belonging to each environment.

### Step 4 — Create the `instance` Variable

Add a Query variable:

```text
Name: instance
Query type: Label values
Label: instance
Metric:
  up{job="app",environment=~"${environment:regex}",service=~"${service:regex}"}
Multi-value: On
Include All: On
```

Variable ordering must be `environment → service → instance`. Verify switching `service=checkout` to `payments` updates the instance dropdown accordingly.

### Step 5 — "Scrape health" Panel

Create a Prometheus panel:

```promql
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Suggestions:

- Visualize as State timeline or Time series.
- Legend format: `{{service}} / {{instance}}`.
- Optionally add value mappings 1=UP, 0=DOWN at visualization level, remembering **missing series does not mean 0**.
- Test single instance and All selections and inspect output lines.

### Step 6 — "Request rate" Panel

Create a second panel:

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Set unit to **requests/sec** (or ops/sec depending on Grafana options). Use legend `{{environment}} / {{service}}`.

Select 2 services in the same environment and confirm **two separate series** appear (when both have data), not a single unlabeled sum. If empty, check real metric names, scrape cadence, and window rather than setting `$__rate_interval` arbitrarily high.

### Step 7 — "5xx (%)" Panel

Add a panel using the expression from Section 10.4, keeping identical environment/service/instance selectors on both sides. Verify:

- Numerator includes only HTTP 5xx.
- Denominator includes all requests in the same scope.
- `environment` and `service` labels survive aggregation on both sides.
- Unit is **percent 0–100**, because the query multiplies by 100.
- Zero traffic/no-data is distinguished from true 0% error rate.

### Step 8 — Test Multi-Value and All

Test four scenarios:

| Test | Selection | Expected Result |
| --- | --- | --- |
| A | Production / checkout / 1 instance | Panel shows only that instance |
| B | Production / checkout / All instances | QPS panel sums all checkout replicas in production |
| C | Production / checkout + payments / All | Per-service panel separates checkout and payments |
| D | Staging / checkout / All | No production series appears in panels |

If C merges both services into one QPS line, check whether `sum by(environment,service)` was accidentally simplified to `sum(...)`. If D leaks production data, inspect panel label/scope filters and Custom All values.

### Step 9 — Test Query Inspector and Stale Targets

Open Query inspector to view the interpolated expression. For example, selecting production/checkout:

```promql
up{job="app",environment=~"production",service=~"checkout",instance=~"(checkout-a:8080|checkout-b:8080)"}
```

This is a **semantically illustrative interpolation**; Grafana may emit equivalent regexes with different escaping or grouping. Verify returned data and actual labels rather than requiring character-for-character regex equality.

If an instance left discovery yet still appears in the dropdown, inspect Prometheus Targets and instant `up`. Do not strip values from the dropdown with an ad-hoc filter regex; understand whether it is **historical data**, a stale series, or a discovery issue.

### Step 10 — Save, Export JSON, and Test Links

Save the dashboard in an authorized test folder. Export the dashboard JSON for version control per organizational workflow. If adding drill-down dashboards:

- Standardize destination variable names.
- Verify environment/service/instance propagate to the target dashboard.
- Verify clicking a series in a multi-service panel passes only the clicked service.
- Test with both privileged viewers and viewers restricted from production data per backend policy.

**Lab pass criteria:** switching environment and service works without manual PromQL edits; instance dropdown contains only valid scoped choices; Multi-value/All uses `=~` without leaking scope; dashboards display accurate units and allow inspecting interpolated queries.

## 19. Applied Exercises with Answers

### Exercise 1 — Choosing the Right Variable Type

You want a `service` dropdown to automatically list new services right after deployment. Should you use **Custom** or **Query**?

**Answer:** Prefer **Query** with Prometheus **Label values** for `service` and an appropriate metric/job selector. Custom fits only manually curated lists that rarely change; it does not auto-sync new services.

### Exercise 2 — Chaining `service` to `environment`

The `environment` variable holds `production` or `staging`. Write the Metric selector for Query variable `service`, ready for Multi-value in the future.

**Answer:**

```text
Query type: Label values
Label: service
Metric: up{job="app",environment=~"${environment:regex}"}
```

When environment changes, Grafana re-queries services matching that environment label.

### Exercise 3 — Two-Tier Chaining for `instance`

Write the Metric selector for `instance` dependent on both `environment` and `service`.

**Answer:**

```text
Query type: Label values
Label: instance
Metric: up{job="app",environment=~"${environment:regex}",service=~"${service:regex}"}
```

Place it after both parent variables in the variable list for clarity and UI predictability.

### Exercise 4 — Why Doesn't Multi-Value Work with `=`?

A user selects `checkout` and `payments`, and the panel:

```promql
up{service="$service"}
```

returns no results.

**Answer:** No label value equals the combined regex string literally. Use:

```promql
up{service=~"${service:regex}"}
```

so Grafana builds a regex matcher covering multiple selections.

### Exercise 5 — Is Custom All `.*` Safe?

A dashboard uses `service=~"${service:regex}"` with Custom All = `.*`. Some series without a `service` label start showing up.

**Answer:** `.*` matches empty strings, so in Prometheus selectors it can match series missing the label. If you only want series with a non-empty `service` label, consider `.+` and verify semantics. Never default to broad wildcards on single-service triage dashboards; enforce `environment/job/cluster` scope and normalize labels at the source.

### Exercise 6 — Why Was p95 Merged Wrongly?

A panel query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}"
    }[$__rate_interval])
  )
)
```

When both `checkout` and `payments` are selected, it returns a single shared p95. Does this give **per-service** p95?

**Answer:** **No**. `sum by(le)` dropped `service` and merged all requests in the selector into one distribution. Fix:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}"
    }[$__rate_interval])
  )
)
```

In multi-environment setups, keep `environment` in both selector and `by(...)` per panel definition.

### Exercise 7 — Source Metric Mismatch Between Variable and Panel

The `instance` dropdown uses `up{job="app"}` yielding `checkout-a:8080`, yet the CPU panel `node_cpu_seconds_total{instance=~"${instance:regex}"}` is empty.

**Answer:** The application `instance` may be port 8080 while Node Exporter is port 9100. The two metrics do not share the same instance label identity. Use a `node/cluster` mapping or appropriate process/container metrics; never drop all host filters and call the result checkout CPU.

### Exercise 8 — Missing Label When Multi-Environment Is Allowed

A dashboard allows `environment=All`, yet the query:

```promql
sum(rate(http_requests_total{service=~"${service:regex}"}[$__rate_interval]))
```

is titled "Production checkout QPS".

**Answer:** The query never filters `environment`, so it merges production and staging. Add an `environment` matcher and aggregate by `environment,service` for multi-environment views, or disable All on `environment` and make the title reflect the selection.

### Exercise 9 — Copying a Panel Query into Prometheus Rules

A recording rule contains:

```promql
rate(http_requests_total{service=~"$service"}[$__rate_interval])
```

**Answer:** The Prometheus rule engine **does not understand** Grafana variables. Replace with fixed selectors such as `{service="checkout"}` and `[5m]`, or a per-service aggregated recording rule:

```promql
sum by (service) (
  rate(http_requests_total{job="app"}[5m])
)
```

The latter emits one output series per service and can serve multi-service dashboards.

### Exercise 10 — Query Result Variable and "Disappeared" Choices

The `instance` variable uses `query_result(topk(5,...))` instead of Label values. A sixth instance stops appearing in the dropdown even though it is UP.

**Answer:** It fell out of the **current top 5 for that expression**, not necessarily out of TSDB or discovery. When you need all instances, use Label values or a properly scoped variable; reserve top-N for ranking views.

### Exercise 11 — Choosing Refresh

Variable `instance` uses a Query result referencing `$__range`. Switching the dashboard from 1h to 24h does not update the dropdown.

**Answer:** Set Refresh to **On time range change** and verify time built-ins are used correctly. For static Label values lists, On dashboard load is usually better to avoid excess queries.

### Exercise 12 — Why Did a Dashboard Link Pass the Wrong Service?

The source dashboard allows `service=checkout,payments`. A user clicks the `payments` series, yet the destination dashboard receives both `checkout` and `payments`.

**Answer:** The link passed the **multi-value dashboard variable** instead of the **clicked series's `service` label**. For data links from a specific series, use Grafana field/series label references to pass that service only. Also check `environment` propagation and destination data source permissions.

### Exercise 13 — Why Does Selecting All Slow the Dashboard Down?

An environment has 80 services with 25 instances each. The dashboard enables All on every variable and repeats a 3-query panel by instance.

**Answer:** Numerically, the environment can have `80 × 25 = 2,000` instances. Repeating per instance with 3 queries each can trigger up to **6,000 panel queries** on a single render (illustrative count, subject to optimizations and runtime details), plus variable queries, interpolation, and browser rendering overhead. Fix this by **layering dashboards**, scoping instances to a service, limiting repeats, and using summary tables or drill-downs instead of endlessly raising timeouts.

### Exercise 14 — Choosing the Regex Formatter

A service is literally named `api.v2`. The dashboard uses `service=~"${service:raw}"` and also matches `apiXv2`.

**Answer:** Unescaped `.` means "any single character" in regex. Use `${service:regex}` so Grafana escapes selected values; if strictly single-select, exact match `service="$service"` works. Never bypass escaping when labels contain metacharacters.

### Exercise 15 — Instance Still in Dropdown While No Longer UP

`instance="checkout-old:8080"` still appears in the dropdown, yet the current `up` panel has no series for it.

**Answer:** Label values can reflect **historical series**, not only active targets. Inspect `/api/v1/targets?state=active` and instant `up`. Once a target leaves discovery, `up` does not necessarily return 0. Alerting on missing replicas requires an independent desired/expected replicas source.

## 20. Production Checklist for Dashboard Variables

| Check | Passing Criterion |
| --- | --- |
| Label contract verified? | Prometheus actually has `environment,service,instance` with exact names and meanings |
| Target identity understood? | Multi-cluster setups retain `cluster/namespace` as needed |
| Parent variable scoped? | `environment` does not scan outside authorized data sources |
| Service variable chained cleanly? | Selector uses `environment=~"${environment:regex}"` |
| Instance variable chained fully? | Selector includes both `environment` and `service` |
| Variable order logical? | Parents before children; UI labels clear |
| Modern query type used? | Prefer Label values / Query result over legacy Classic query on new dashboards |
| Multi-value/All tested? | Panels use `=~` and proper regex formatter |
| Custom All reviewed? | No broad wildcards where scope/permissions forbid them |
| Real labels preserved? | Regex/formatters do not accidentally truncate instance names |
| Panels enforce scope? | Every query filters `environment/service/instance` or documents intentional omissions |
| Aggregation matches intent? | Per-service keeps `service`; per-instance keeps `instance`; p95 merges buckets first |
| Units accurate? | QPS, errors/sec, error %, latency seconds/ms clearly distinguished |
| Rate window appropriate? | `$__rate_interval` matches backend scrape interval |
| Metric sources separated? | App instance vs. node/container identity mismatches handled |
| Refresh purposeful? | Time-range-dependent variables refresh on time range change |
| Missing data diagnosable? | Historical dropdowns, `up=0`, empty vectors, and scrape errors distinguished |
| Repeats bounded? | Cannot spawn thousands of panels via All |
| Query latency checked? | Inspected via Query inspector and request counts |
| URLs and links preserve scope? | Destinations receive intended `var-environment/service/instance` |
| Access enforced at backend? | Dropdown/hidden variables never treated as RBAC |
| Dashboard version-controlled? | JSON model and datasource UIDs reviewed before rollout |
| Rollback ready? | Prior dashboard revision saved before variable/query edits |
| Tested across services? | Production/staging and single/multi/All verified in staging |

## 21. Key Takeaways

Grafana variables let you use **one dashboard** across many services, environments, and instances without duplicating dashboards or hand-editing queries. The core flow is:

```text
Prometheus labels:
  environment, service, instance
          |
          v
Grafana Query variables:
  environment → service → instance
          |
          v
Grafana interpolation:
  ${environment:regex}
  ${service:regex}
  ${instance:regex}
          |
          v
PromQL sent to Prometheus:
  metric{environment=~"...",service=~"...",instance=~"..."}
          |
          v
Time series / Stat / Table / Dashboard link
```

**Five rules to remember:**

1. **Prometheus labels are the source data; Grafana variables are selection controls.** Without a `service` label on series, creating a variable named `service` yields no values.
2. **Chain variables from broad scope to narrow scope.** Environment → service → instance prevents selecting replicas from another environment while shrinking dropdown query payloads.
3. **Use `=~` and proper escaping for multi-selection.** With Multi-value/All, `=` rarely does what you want; Custom All `.*` can broaden queries or match label-less series.
4. **Always enforce scope inside panel PromQL and aggregations.** Dropdowns alone are not enough: dropping `environment` or `sum by(service)` in a panel merges data wrongly. Check metrics, labels, units, and windows per panel.
5. **Variables are neither an authorization layer nor a health check.** Seeing an instance in a dropdown does not prove it is active; hiding production in Grafana does not block querying production if the data source/backend grants access.

When integrated with Prometheus, service discovery, relabeling, recording/alerting rules, and Grafana, dashboard variables provide **navigation and query partitioning**, while data correctness still rests on instrumentation, labels, metric semantics, and PromQL. A dashboard can slice across every service, yet remains trustworthy only when every choice routes to **the right source, the right timeframe, and the right population**.

### Official References

- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Query variable types, Label values, Multi-value/All, and `$__rate_interval`.
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): role of variables in queries, titles, links, and panels.
- [Grafana — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): configuring Query/Custom/Data source variables, refresh, and selection.
- [Grafana — Advanced variable configurations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/advanced-variables/): chained variables, ordering, regex, and effects of deep dependency trees.
- [Grafana — Variable syntax](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/): `$var`, `${var}`, `:regex`, `:raw`, `:text`, `:queryparam`, and escaping.
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): linking dashboards and passing variable context.
- [Grafana — Configure repeating panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/#configure-repeating-panels): repeating panels and rows by variable.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label selectors and instant/range vectors.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): exact/regex matchers and `sum by(...)` aggregation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/label/.../values`, `/series`, `/targets` for verifying labels and targets.
