# Using Ad Hoc Filters According to Data Source Capabilities

## 1. Scenario: One Dashboard with Multiple Filtering Mechanisms of Different Semantics

An SRE team monitors `checkout` in Grafana using a dashboard with:

- **Prometheus:** RPS, HTTP 5xx ratio, and p95 latency by `service`, `namespace`, `instance`.
- **Loki:** timeout log lines with stream labels `service`, `namespace`, `environment`.
- **Tempo:** traces carrying attributes `resource.service.name` and `resource.deployment.environment`.

During an incident in namespace `team-a`, an on-call engineer wants to pick **`namespace = team-a`** once so relevant panels narrow together instead of editing every query by hand. Other times, they need to quickly filter an instance, exclude an environment, or switch from an aggregate view to groups by `service`.

Grafana provides **key–operator–value dynamic filters**, historically called **Ad hoc filters** in earlier versions and documentation; newer releases expand this into **Filter and Group by**. However, not every data source supports the same filtering, operators, or grouping capabilities.

For example, Prometheus uses **PromQL labels**; Loki distinguishes **stream labels** from **parsed LogQL fields**; Tempo uses **TraceQL attributes** and does not automatically honor the same ad hoc control. Creating one `service` filter and assuming metrics, logs, and traces all interpret it identically can yield `No data` or mismatched datasets.

This lesson belongs to the **Dashboard Variables** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module, which covers designing Grafana dashboards for Prometheus, Loki, Tempo, or compatible sources using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

After this lesson, learners can:

1. Distinguish **Ad hoc filters / Filter and Group by** from **Query, Custom, Textbox, and Data source variables**.
2. Configure `key – operator – value` filters for supported sources and understand which panels they affect.
3. Explain why Prometheus, Loki, Tempo, and other sources have **different capabilities**.
4. Use or work around **Group by** depending on Grafana version and data source support.
5. Verify executed queries, labels/fields, and time ranges rather than trusting the filter UI blindly.
6. Handle filter conflicts, `No data`, cardinality, query cost, authorization, and URL sharing.
7. Build a dashboard with a reliable metrics → logs → traces path when troubleshooting `checkout`.

> **Key takeaway:** Dynamic filters are trustworthy only when the designer knows **which source receives the filter**, **which field the filter targets**, **which panels are affected**, and **which conditions have not carried over to other sources**.

## 2. What Is an "Ad Hoc Filter" in Grafana?

An ad hoc filter lets viewers add one or more conditions directly from the dashboard bar, e.g.:

```text
namespace  =   team-a
service    =   checkout
instance   !=  checkout-02
```

Instead of typing `namespace="team-a"` into every query, Grafana **injects the conditions via a supporting data source plugin** into queries targeting **the data source bound to that control**.

Concepts to distinguish:

| Component | Effect | Automatically modifies all dashboard queries? |
| --- | --- | --- |
| **Ad hoc filters / Filters** | Flexibly picks key, operator, value pairs from source dimensions | **Can apply automatically** to queries using the chosen data source |
| **Filter and Group by** | Extends filters with dimension grouping on supported sources | Applies filtering/grouping per version and source support |
| **Query variable** | Populates dropdown options via a query (e.g. service list) | **No**; panel queries must reference the variable |
| **Custom variable** | Predefined list of values | **No**; must reference the variable in queries |
| **Textbox variable** | User-entered text or value | **No**; must interpolate properly per source grammar |
| **Data source variable** | Switches the data source used by configured panels | Does not add label filters; swaps query backend |
| **Time picker** | Picks From/To window | Not a label or field filter |
| **Panel/Explore filter** | Local filter or interactive exploration control | Depends on panel, plugin, and linking capabilities |

### 2.1. A Filter Control Is Not a Typical Placeholder

With a Query variable `service`, you normally write:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

When a user picks a service, Grafana substitutes it into the expression.

With an **Ad hoc filter**, authors **do not type `$filters` into every PromQL query**. The control leverages the Prometheus data source plugin to inject label matchers into applicable queries. It is a **data-source-level automatic injection mechanism**, distinct from normal template variable interpolation.

### 2.2. Not Every Filter Shares the Same Scope

Suppose a dashboard has four panels:

| Panel | Data source | Affected by control bound to Prometheus A? |
| --- | --- | --- |
| RPS — checkout | **Prometheus A** | Yes, where queries/source support it |
| HTTP 5xx ratio | **Prometheus A** | Yes, on applicable selectors |
| Logs timeout | **Loki A** | Not automatically; different data source |
| Checkout p95 from Prometheus B | **Prometheus B** | Never assume so, even though both are Prometheus |

The control typically scopes **to the selected data source instance**, not just the plugin type. When a panel uses the **Mixed** data source with multiple targets, check **each query target** individually.

An important consequence: in standard ad hoc filtering, you **cannot apply the filter to one Prometheus panel and exempt another panel using the exact same Prometheus instance** simply by omitting a variable placeholder. To keep an unfiltered baseline panel, design dashboard layout intentionally, use a properly managed second data source, or use explicit template variables.

## 3. Check Source Capabilities Before Adding a Filter

No single query standard applies across all backends. An intelligent filter must be **translated** into syntax and operations understood by each data source.

| Source | Native filter mechanism | Ad hoc / Filter control | What to verify |
| --- | --- | --- | --- |
| **Prometheus / PromQL-compatible** | Label matchers `=`, `!=`, `=~`, `!~` | Supported in Prometheus plugin | Labels exist and queries return compatible series |
| **Loki** | Stream-label matchers in LogQL | Supported | Do not confuse indexed stream labels with JSON parsed fields |
| **Elasticsearch** | Field filters per backend/query mode | Supported per plugin/mode | Field mappings, indexed fields, data types |
| **OpenSearch** | Field filters per plugin and backend support | Supported per plugin/mode | Plugin version, field types, query mode |
| **InfluxDB** | Tags/keys, syntax varies by query language | **Version/mode-dependent**; InfluxDB docs state ad hoc works with **InfluxQL** | Never assume Flux or SQL mode behaves like InfluxQL |
| **Tempo** | TraceQL over resource/span/trace attributes | **Not listed as a native source for Filter controls in current references** | Use template variables in TraceQL or dedicated search |
| **SQL / other plugins** | `WHERE` / source-specific syntax | Do not assume automatic support | Use Query/Custom variables or another pattern |
| **Special Dashboard data source** | Filters data frames referenced from a source panel | Supported fallback in compatible versions | Filters **after data retrieval**, does not alter backend queries |

This table **does not replace documentation for your specific installed Grafana and plugin versions**. For instance, Grafana 13.x introduces **Filter and Group by**, adding Group by for Prometheus and Loki, while older versions show **Ad hoc filters**. Even when the UI label changes, dashboard JSON may still use `AdhocVariable`.

### 3.1. Three-Layer Verification Model

Before adding a filter, answer:

1. **Data source type/plugin:** does it support automatic filtering?
2. **Actual data:** does the dimension exist with the right type?
3. **Actual query:** can the filter inject conditions in the right place without corrupting query semantics?

For instance, Loki supports ad hoc filters, yet a `trace_id` sitting only inside JSON log payloads is **not** automatically an indexed stream label usable by the filter control—a distinction **within the same data source**.

## 4. The Key – Operator – Value Model and Operators

A filter normally consists of:

```text
key        operator    value
namespace  =           team-a
service    =~          checkout|payment
instance   !=          checkout-02
```

In Prometheus and Loki label matchers, familiar operators are:

| Operator | Meaning | Example |
| --- | --- | --- |
| `=` | Exact value match | `service = checkout` |
| `!=` | Exclude exact value | `instance != checkout-02` |
| `=~` | Regex match | `service =~ checkout|payment` |
| `!~` | Regex non-match | `instance !~ test-.*` |

Other sources may support different operators, field types, and escaping rules. Never assume regex works merely because an input accepts free text; verify the running source interprets regex.

### 4.1. Multiple Filters Normally Narrow via AND

In Prometheus, two conditions:

```text
namespace = team-a
service   = checkout
```

translate semantically into label conditions like:

```promql
http_requests_total{namespace="team-a", service="checkout"}
```

This **illustrates the filter's intended effect**, not a promise that Grafana rewrites every complex query via simple string replacement.

Adding a third condition for a label that has no matching series causes the query to return **No data**. Never read "No data" as "0 failed requests".

### 4.2. Regexes and Special Characters

Suppose you want `checkout|payment`:

- `=` looks for **the literal string containing a `|` character**, not two services.
- `=~` with a valid pattern matches both services.
- Characters `.`, `*`, `+`, `(`, `)` carry regex meaning and require escaping when meant literally.

**Never copy unchecked label values** into a regex expecting every source to escape them identically. With Multi-value Prometheus/Loki Query variables, `${service:regex}` handles regex formatting; that is **template variable interpolation**, distinct from ad hoc controls.

### 4.3. Exclusion Filters and Missing Labels

Negation matchers in Prometheus's label model can behave non-intuitively on **series missing the label**. Do not assume `!=` always means "the label exists with another value". If a condition requires the label to be present, check the backend's matcher semantics and add an explicit existence constraint.

When results surprise you, inspect series labels in Explore and check actual queries in Inspector rather than guessing operator semantics.

## 5. Preparing a Dashboard Before Applying Ad Hoc Filters

**Lab scenario:** Prometheus exposes counter `http_requests_total` with labels `namespace`, `service`, `environment`, and `status`. Loki has logs with corresponding stream labels. These are lab assumptions; verify actual metric and label names, since **Grafana does not generate them automatically**.

### Step 1 — Inventory Panels and Sources

| Panel | Base query | Data source | Verification status |
| --- | --- | --- | --- |
| RPS | PromQL rate by service | Prometheus production | Query returns data |
| HTTP 5xx (%) | PromQL numerator / denominator | Prometheus production | Valid denominator |
| p95 | Histogram query by service | Prometheus production | Unit in seconds |
| Timeout logs | LogQL stream selector | Loki production | Logs exist in window |
| Trace search | TraceQL service filter | Tempo production | Trace query permissions |

### Step 2 — Check Labels and Fields

In **Explore**, run queries on each source over the same time window:

- Prometheus: confirm `namespace`, `service`, `status`, `instance` exist on the target metrics.
- Loki: identify which **stream labels** are indexed vs. fields extracted via `| json`.
- Tempo: check actual resource/span attributes (e.g., `resource.service.name`) rather than assuming Prometheus's `service` label carries over verbatim.

### Step 3 — Establish an Unfiltered Baseline

Record unfiltered baseline figures for comparison:

- Total RPS across all namespaces?
- Which series appear when grouped by `service`?
- Does HTTP 5xx ratio have a clear denominator and right unit?
- Which timeout log lines exist in Loki in that window?
- Can Tempo find traces in that investigation window?

Without a baseline, it is hard to tell whether "filtering shows less data" means the filter worked or every query returned `No data`.

## 6. Creating Ad Hoc Filters / Filter and Group By Across Grafana Versions

**UI names vary.** Earlier Grafana versions place **Ad hoc filters** under dashboard settings / Variables. Newer UIs in Grafana 13.x offer **Edit dashboard → Add new element → Filter and Group by**. Never assume a dashboard is broken merely because the UI uses the older or newer name.

### 6.1. General Workflow

1. Open a dashboard with edit permissions.
2. Enter **Edit** mode for your version.
3. Add an **Ad hoc filters**, **Filters**, or **Filter and Group by** control.
4. Give it a clear **Name** like `metrics_filter` and display **Label** like **Metrics Filter**.
5. Pick the exact **Data source** instance (`Prometheus production`) used by the RPS/5xx/p95 panels.
6. If the UI supports **Default filters**, you may set `environment = prod` as a starting helper—remember this is not a security barrier.
7. Where supported, evaluate **Static key dimensions**, **Allow custom values**, and **Enable group by** intentionally rather than enabling everything blindly.
8. Save the control/dashboard and switch to view mode.
9. In the filter bar, pick key, operator, and value—e.g., `namespace = team-a`.
10. Verify Prometheus panels refresh and narrow their data properly.

### 6.2. Option Meanings

| Option | Effect | When to be cautious |
| --- | --- | --- |
| **Name / Label** | Control identifier and visible label | Technical name is not metric data |
| **Data source** | Source targeted by the filter | Wrong UID means panels never update |
| **Default filters** | Initial filters on dashboard load | Viewers can remove them if allowed; not an ACL |
| **Static key dimensions** | Curates/fixes suggested keys instead of discovering all keys | Some keys may not exist on every metric |
| **Allow custom values** | Lets users type unlisted values | Flexible, yet risks typos or costly regexes |
| **Enable group by** | Enables dynamic grouping where source/version supports it | Alters series counts and query cost |
| **Default group by** | Initial grouping dimension | Must confirm queries/visualizations have valid grouping semantics |

**Verify against the live UI:** exact options vary across Grafana versions, plugins, and governance policies. Never treat "click button X at position Y" as immutable.

### 6.3. Filter Applies to All Queries on the Same Data Source

Suppose **RPS** and **HTTP 5xx (%)** share Prometheus production, alongside a third panel showing **cluster-wide total traffic** meant to stay constant.

Activating `namespace=team-a` on the Prometheus production control **can narrow that cluster-wide total too**. Omitting `$metrics_filter` from the query does not exempt it.

To avoid confusion:

- State the shared filter scope in dashboard/panel titles.
- If an invariant baseline is required, separate it intentionally and test (e.g., explicit Query variables, a separate configured data source, or a second dashboard).
- Document clearly which panels are **intentionally** excluded from scope.
- Never use a production filter control to "hide" staging data as a substitute for permissions.

## 7. Prometheus: Verifying with Labels and PromQL

Prometheus fits ad hoc label filters naturally. Suppose `http_requests_total` carries:

```text
http_requests_total{
  environment="prod",
  namespace="team-a",
  service="checkout",
  status="200",
  instance="checkout-01"
}
```

### 7.1. Base Query: Requests/s by Service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Unfiltered, this aggregates all `environment="prod"` series grouped by `service`.

When a viewer adds **`namespace = team-a`**, the intended effect mirrors:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      namespace="team-a"
    }[$__rate_interval]
  )
)
```

**This illustrates expected filter semantics**—you do not manually edit the base query. Grafana and the Prometheus plugin apply the condition via supported mechanisms. Verify the actual sent query in **Query inspector / request**.

### 7.2. Error Ratio Query: Preserving Numerator and Denominator

```promql
100 *
sum(
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

When `namespace = team-a` injects into both selectors, the result represents **5xx rate within `team-a`**, no longer production-wide. Update panel titles or descriptions accordingly.

Points to check:

- 5xx numerator and total-requests denominator must share **identical `service`, `namespace`, and `environment` filters**.
- Unit: because the query multiplies by 100, use **Percent (0–100)**.
- With zero traffic or absent 5xx series, results may be missing/null/undefined—never assume 0%.
- If numerator and denominator metrics differ on whether `namespace` exists, an ad hoc filter can empty one side and corrupt results or yield No data.

### 7.3. Queries with Multiple Selectors, Aggregations, and Recording Rules

Automatic filtering acts where the data source plugin understands the expression. Complex expressions or pre-aggregated recording rules may lack expected labels.

Example:

```promql
checkout:http_requests:rate5m
```

If recording rule `checkout:http_requests:rate5m` already summed away `namespace`, filtering `namespace=team-a` cannot "reconstruct" per-namespace traffic. It will drop the series or return mismatches.

**Rule:** Filterable dimensions must exist at the **granularity of the metric actually queried**. Filtering after dropping a dimension cannot recover detail.

### 7.4. PromQL Operators Are Separate from Regex

| Goal | Example label matcher | Operator |
| --- | --- | --- |
| One namespace | `namespace="team-a"` | `=` |
| Exclude test instance | `instance!="checkout-test"` | `!=` |
| Checkout or payment | `service=~"checkout|payment"` | `=~` |
| Exclude `test-*` instances | `instance!~"test-.*"` | `!~` |

If a panel lacks the `service` label, adding `service=checkout` turns it blank. That is **filter scope**, not proof Grafana lost connectivity to Prometheus.

## 8. Loki: Stream Labels vs. Log-Parsed Fields

Loki also supports ad hoc filters, requiring you to distinguish:

- **Stream labels:** indexed and placed inside `{...}`.
- **Pipeline-parsed fields:** extracted from log lines via `| json`, `| logfmt`, or another parser.
- **Structured metadata/fields:** present in logs without automatically being indexed stream labels.

### 8.1. Filtering Stream Labels

Base query:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

If Loki streams have label `namespace`, adding `namespace = team-a` behaves semantically like:

```logql
{service="checkout", environment="prod", namespace="team-a"} |= "timeout"
```

With Loki ad hoc filters, you do not manually insert `namespace` into every LogQL query when the plugin supports it and the control binds to the right Loki data source.

### 8.2. Is `level` a Label?

Suppose a JSON log looks like:

```json
{
  "level": "error",
  "service": "checkout",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

If `level` exists **only inside the JSON payload** and not as a stream label, an ad hoc filter `level = error` targeting **stream selectors** is not equivalent to a JSON field filter.

To filter parsed fields, write LogQL explicitly:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

If your Loki setup **genuinely** indexes `level` as a stream label, label filtering works. Verify **labels in Explore and ingestion configuration** first. Especially avoid turning `trace_id`, `request_id`, or `user_id` into high-cardinality stream labels just to populate ad hoc filter dropdowns.

### 8.3. Log Counts Obey the Same Source Filter

A Loki metric query:

```logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

When `namespace=team-a` applies to the selector, it counts only matching streams in that namespace. This counts **log lines containing "timeout" per five-minute window**, not failed HTTP requests or application error rates.

### 8.4. When Labels Differ Between Metrics and Logs

Prometheus may use `namespace="team-a"` while Loki uses `k8s_namespace_name="team-a"`, or Prometheus uses `service` while Loki uses `app`. Both support filtering yet **do not translate key names for each other**.

Actions:

1. Check actual label names in both sources.
2. Consider standardizing telemetry at ingestion/instrumentation.
3. Until standardized, use **two separate controls**, each bound to its source and key names.
4. When sharing or drilling down, **map explicitly** (`service` ↔ `app`, `namespace` ↔ `k8s_namespace_name`).
5. Validate one specific service in both Prometheus and Loki before asserting identical scope.

## 9. Tempo: TraceQL Has Filters, Not Prometheus Ad Hoc Control Inheritance

Tempo filters traces via **TraceQL**, yet dashboard **Filter and Group by** controls do not automatically inject into TraceQL queries. Filter control documentation lists sources such as Prometheus, Loki, InfluxDB, Elasticsearch, and OpenSearch—**not Tempo as a native target**.

TraceQL example:

```traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "production"
  && status = error
}
```

**Attribute names follow OpenTelemetry semantic conventions as examples.** Your live system may store environment or error status in different attributes; inspect in Explore.

### 9.1. To Share `service` with Tempo, Use Explicit Variable Interpolation

A Query/Custom variable `service` can be interpolated directly into supported TraceQL:

```traceql
{ resource.service.name = "$service" && status = error }
```

For a **single value**, this is clear. With Multi-value or All enabled, **never assume** `= "$service"` formats multiple services properly in TraceQL; verify supported operators and formatters on your Tempo plugin version, or use a verified filter design.

### 9.2. Filtering vs. Direct Trace Lookup by ID

If a Loki log holds an exact `trace_id`, opening Tempo directly by trace ID is much better for inspecting **one request** than searching all `service=checkout` traces. Service filtering **narrows trace search**; trace ID **pinpoints a single trace**.

When investigating metrics → logs → traces, preserve **actual time range, environment, service, and trace ID** rather than forwarding a lone variable name.

## 10. Other Sources: Support Depends on Query Language and Plugin

### 10.1. InfluxDB

InfluxDB spans multiple query languages and engines across versions: **InfluxQL**, **Flux**, and **SQL**. Grafana's template-variables documentation notes **Ad hoc filters are supported for InfluxQL**, not automatically in all modes.

If your InfluxDB data source runs Flux or SQL:

1. Check whether the option appears and filters actually apply.
2. If not, use Query/Custom/Textbox variables with source-specific conditions.
3. Verify measurements, tag keys, field keys, and query options.
4. Never switch query languages solely for a filter control without evaluating broader impact.

### 10.2. Elasticsearch and OpenSearch

Search backends rely on **field mappings, keyword vs. analyzed text, aggregations, and time filters**. Dynamic filters depend on indexed fields exposed by the plugin.

For example, `service.keyword` behaves differently from analyzed `service` depending on mapping. Check Query inspector and the specific data source/query mode rather than porting PromQL `=~` into Lucene expecting identical matching.

### 10.3. SQL and Plugins Lacking Automatic Filters

When a data source lacks native ad hoc filtering, **Query variables** remain transparent:

```sql
SELECT time, service, error_count
FROM service_events
WHERE environment = 'prod'
  AND service = $service
```

This only **illustrates condition placement**, not universal SQL across all Grafana drivers. Apply proper interpolation/escaping, parameterization, and variable syntax for your **actual SQL plugin**; never inject unvalidated raw user text.

Never assume a single Query variable works unchanged across SQL, PromQL, and TraceQL **without adapting syntax**. The same logical filter often requires three distinct expressions.

## 11. Special Dashboard Data Source: Filtering Fallback When Backends Lack Support

In supported Grafana versions, the **Dashboard data source** references data frames already fetched by another panel. Paired with compatible filter controls, you can filter **the referenced panel's data frames** inside the dashboard even when the original backend lacks native ad hoc filter support.

```mermaid
flowchart LR
  S["Source without auto filter"] --> P["Source panel<br/>Queries data frames"]
  P --> D["Dashboard data source<br/>References source panel"]
  D --> F["Filter control on data frames"]
  F --> V["Filtered result panel"]
```

### 11.1. How This Differs from Filtering at the Source

- **Source-level filtering:** conditions are pushed into the data source query, reducing backend work and returned data.
- **Dashboard data source filtering:** reuses results from an already-executed panel and **filters referenced fields/frames**. It does not make the upstream query cheaper or prevent sensitive rows from reaching the client.

In newer UIs, the flow is roughly: add a second panel → Data source **Dashboard** → pick **Source panel** → select **All Data** and enable **Filters** where supported.

**Limitation:** you can only filter fields already present in the returned data frame. If the source panel already aggregated by `service` and dropped `namespace`, the Dashboard data source cannot recover per-namespace rows. Check schemas and pre/post transformations closely.

### 11.2. Never Use This Fallback as Access Control

Hiding a row or filtering after query execution **is not** RBAC or tenant isolation. If viewers must not read production logs, block access via Grafana/data source/backend permissions rather than filtering frames in the UI.

### 11.3. When to Consider This Fallback

| Scenario | Recommended approach |
| --- | --- |
| Filtering a small already-loaded table with no sensitive data | Dashboard data source may fit well |
| Source query pulls millions of log lines hoping filters cut load | Filter **at source** or refine query; post-query filtering does not reduce backend work |
| Unsupported source whose panel already exposes full fields | Test in staging and verify performance |
| Cross-source filtering over large datasets needing identical semantics | Standardize telemetry or use per-source variables/queries |
| Protecting other users' data | Enforce RBAC/LBAC/backend policy—**never** UI filters |

## 12. Dynamic Group By: More Than Just Adding Another Filter

In Grafana versions with **Filter and Group by**, dynamic grouping supports **Prometheus and Loki** per current docs. It lets viewers change grouping dimensions without editing panel queries—for instance:

- Filter `namespace = team-a`.
- Group by `service` to see RPS per service.
- Group by `instance` to isolate a noisy target.

### 12.1. Filter Narrows the Set; Group By Changes How It Is Split

Suppose a Prometheus query computes a total:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

**Filter `namespace=team-a`** yields the total within `team-a` if the metric has `namespace`.

**Group by `service`** aims to return one series per service in the filtered set, conceptually similar to:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      namespace="team-a"
    }[5m]
  )
)
```

The second snippet **only illustrates the grouping goal**. Exact query rewriting depends on the plugin, version, and query shape—never assume every PromQL or LogQL aggregation rewrites cleanly this way.

### 12.2. Group By Affects Cardinality and Readability

A query returning 1 aggregate series can jump to hundreds of series if grouped by `instance` or `pod`. That increases:

- Time series rendered in the browser.
- Payload size from Prometheus/Loki.
- Legend items or table rows.
- Visual clutter and dashboard load time.
- Risk of hitting cardinality caps or query timeouts.

**More grouping does not automatically equal better insight.** Keep `service` for overviews and expand to `instance` only when narrowing an anomaly. For ranked tables, prefer purpose-built queries/visualizations instead of excessive dynamic grouping.

### 12.3. Grouping from Panels

In newer UIs, viewers can trigger **Group by** directly from a panel backed by the same data source; some visualizations also offer **Filter on this value / Filter out this value** on series when fields are marked **Filterable** via overrides.

These are handy drilldown shortcuts. When testing them:

1. Identify which label/field was selected.
2. Observe whether the filter appears in the dashboard controls bar.
3. Check whether **other panels on the same source** also changed.
4. Clear test filters afterward so you do not save or hand over a dashboard locked to a narrow scope.

Never assume a click inside one panel affects only that panel—it can update **the shared dashboard filter**.

## 13. When to Choose Query Variables Over Ad Hoc Filters

**Ad hoc filters** excel when users need to freely add or remove arbitrary label conditions on a supported source. **Query variables** excel when authors want **a named, strongly typed control with explicit scope**.

| Requirement | Recommendation |
| --- | --- |
| Responders want quick filtering on namespace, instance, cluster without editing panels | Ad hoc / Filter control if source supports it |
| Need one shared `service` selector driving Prometheus, Loki, and Tempo | Query/Custom variable interpolated per source grammar |
| One baseline panel must stay immune to shared filters | Explicit variable references or scope separation |
| Need curated, approved choices only | Custom variable or constrained Query variable (**still not authorization**) |
| Pick one or more services in PromQL | Query variable + `=~` with proper formatter |
| Filter fields of a small table from an unsupported source | Dashboard data source fallback if supported |
| Query Tempo traces by service | Query variable in TraceQL or Traces Drilldown |
| Switch between Prometheus production and staging | Data source variable with matching permissions/config |

### 13.1. Multi-Value Query Variables in Prometheus/Loki

A `service` variable with Multi-value/Include All interpolates as regex for compatible backends:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

and:

```logql
{service=~"${service:regex}", environment="prod"} |= "timeout"
```

let both sources filter the same **service list**—provided label names, matching modes, and values genuinely align. `=~` matches regex; `=` matches single exact strings. Never feed untrusted `:raw` text into regex/SQL without escaping checks.

### 13.2. Chained Variables When Values Depend on Each Other

If picking environment before service, configure **Query variable `service`** dependent on `$environment` to prune irrelevant options. Because variable queries **execute against the data source**, evaluate:

- Refresh timing: on dashboard load vs. on time range change?
- Does the backend scan heavy label indexes to populate options?
- Could a high-cardinality label (`request_id`, `trace_id`) cause severe lag?
- In Loki, label-values queries normally read **indexed labels**, not arbitrary `| json` fields.
- Under `All`, does the generated pattern become overly long or heavy?

A curated `service` variable and an ad hoc filter can coexist; document how they interact so viewers do not apply conflicting filters across both.

## 14. Defaults, Conflicts, and What No Data Means

### 14.1. Default Filters Are Not Access Control

Setting **Default filter = `environment=prod`** simply starts users in production. Viewers can change or clear filters within UI permissions. This **does not** prevent querying staging or other tenants.

To restrict data access, enforce authorization in Grafana/data source/backend (RBAC, LBAC, or tenant policies), never via variable defaults.

### 14.2. Filter Conflicts with Hardcoded Queries

Suppose a panel query is:

```promql
up{namespace="team-a", job="checkout"}
```

A user adds ad hoc filter `namespace=team-b`. No series simultaneously carries `namespace="team-a"` and `namespace="team-b"`, so the panel goes empty or yields unexpected results depending on how the plugin injects conditions.

Explain clearly:

- The panel query already pinned `team-a`.
- The dashboard filter demanded `team-b`.
- The conflict does not mean `checkout` is down.
- Remove one constraint or align query design.

### 14.3. One New Filter Can Empty Multiple Panels

Suppose someone adds `route=/checkout` on Prometheus. HTTP panels carry `route`, whereas `process_resident_memory_bytes` or `up` panels may **lack** `route`. Applying a shared filter can blank out memory and scrape panels.

Never mask this by coercing `No data` to 0. Better solutions:

1. Expose only keys applicable to the panels within the control's scope.
2. Use **Static key dimensions** to curb conflicting keys.
3. Split dashboards, data sources, or variables across semantically distinct panel groups.
4. State clearly in the filter title which panel group it governs.
5. With multiple sources, check each source independently.

### 14.4. Label Sets Evolve Over Time

After deployments, `service` or `namespace` names can change, turning a previously working filter into No data. Check time picker, retention, label discovery, query source, and instrumentation changes before assuming data vanished.

## 15. Same-Named Source Types Do Not Automatically Share Filters

A checkout dashboard may query two Prometheus instances:

- `Prometheus PROD`: production metrics.
- `Prometheus STAGING`: staging metrics.

Both are Prometheus, yet they have distinct UIDs, configs, and tenants. A filter control bound to **Prometheus PROD** must not be mistaken for a "global regex" filtering every Prometheus source.

Likewise:

- A control on **Prometheus PROD** does not filter **Loki PROD**.
- A control on **Loki PROD** does not inject TraceQL conditions into Tempo.
- Identical key `service` across two sources with mismatched values can yield incompatible subsets.
- When using a Data source variable to switch instances, verify ad hoc controls stay aligned with the active source.

### 15.1. Illustrative Label Mapping Conventions

| Concept | Prometheus | Loki | Tempo |
| --- | --- | --- | --- |
| Service | `service` | `service` or `app` | `resource.service.name` |
| Environment | `environment` | `environment` | `resource.deployment.environment` |
| Namespace | `namespace` | `namespace` or `k8s_namespace_name` | Matching resource attribute if present |
| Instance | `instance` | `pod` or `instance` if ingested | Service instance ID or span/resource attrs |
| HTTP status | `status` or `code` | Indexed label or JSON field | Matching span attribute |
| Trace ID | Usually not a metric label | Log field | Trace identity |

These represent **possible mappings**, not guaranteed defaults. If Loki lacks a `namespace` stream label, do not carelessly introduce high-cardinality labels; make intentional ingestion decisions and evaluate operational cost.

### 15.2. Building a Transparent "Shared Service Selector"

When backends cannot share one Ad hoc control, create a **Query/Custom variable `service`** and reference it per query:

- Prometheus: `service=~"${service:regex}"`.
- Loki: `service=~"${service:regex}"` or mapped to `app`.
- Tempo: `resource.service.name = "$service"` for single values, with TraceQL/plugin-checked multi-select handling.

Here the selector **does not apply silently dashboard-wide**; the author explicitly wires it into intended panels—an advantage when baseline panels should stay unfiltered.

## 16. Performance, Cardinality, and Label Discovery Limits

Ad hoc filters eliminate query editing, yet key/value discovery and multi-panel refreshes carry real cost.

### 16.1. Massive Value Lists Degrade UX and Backends

Opening a filter on `request_id` with millions of IDs slows the dropdown, strains the backend, and indicates severe index cardinality if stored as Prometheus/Loki labels. Labels like `service`, `namespace`, `cluster`, and `job` fit filters well; `trace_id` or `user_id` must be evaluated carefully under cardinality and security policies.

### 16.2. Source-Level Filtering vs. Post-Query Filtering Cost

| Filter mechanism | What it reduces | What NOT to assume |
| --- | --- | --- |
| Prometheus matcher at source | Narrows matched series before/during evaluation | Every regex is cheap or equally index-friendly |
| Loki stream selector | Narrows streams/chunks via indexed labels | JSON fields require no parsing or scanning |
| LogQL pipeline `| json` | Filters lines after streams are selected | Costs the same as an indexed label filter |
| Tempo TraceQL | Narrows traces by attributes/search | Traces have identical instrumentation/sampling to metrics |
| Dashboard data source post-filter | Narrows data frames displayed in child panel | Upstream backend queried less or security improved |
| Query variable discovery | Fetches option lists | Zero network, cache, or backend cost |

### 16.3. How to Benchmark Performance

1. Measure dashboard load time **without filters**.
2. Add a simple filter `namespace=team-a`; watch query counts and latency in Inspector.
3. Add a broad regex condition; measure any slowdown.
4. Switch Group by to `instance` over many targets; inspect series count and payload size.
5. Narrow time range and dimensions, ensuring enough data remains to answer the question.
6. If static dimensions are supported, restrict suggested keys to prevent users from selecting high-cardinality labels by accident.
7. Avoid selecting `All` across thousands of values if it builds huge, unoptimizable patterns.

The goal is not the "fastest possible" filter, but one **fast enough and operationally accurate** on production data.

## 17. Security: Dashboard Filters Are Not Authorization Barriers

Viewers can modify filter values within UI capabilities, and can open Explore, edit URLs, or use query editors where permitted. Therefore:

- **Default filters do not isolate tenants.**
- **Hidden variables do not hide secrets.**
- **Allow custom values** grants no new permissions, yet lets users request scopes beyond suggested lists if the backend permits.
- **Sensitive values in URLs** (IDs, emails, user details) leak into browser history and proxy logs.
- **Data source RBAC/LBAC or backend enforcement** is where data boundaries must live.

### 17.1. Regex and Arbitrary Input Risks

Broad regexes like `.*` pull far more series/chunks than expected, and complex patterns can stall queries. Even when backends guard against certain patterns, never treat the filter UI as an absolute safety limit.

In production, enforce backend quotas and query limits, bound time ranges, and monitor query cost. For SQL or Textbox variables, follow plugin escaping/parameterization rigorously to prevent query injection.

### 17.2. Test with Two User Roles

An Editor/Admin sees all labels and options; a restricted Viewer may see a subset or hit 403. When testing:

1. Log in as an authorized Viewer test account.
2. Open the dashboard with default filters.
3. Test services/namespaces within allowed scope.
4. Confirm restricted environments remain inaccessible **even after clearing all filters**.
5. Test data links into Loki/Tempo under actual permissions.

If restricted data leaks, fix data source/tenant policies—**never hide an option in a dropdown and call it authorization**.

## 18. Preserving Filters in Shared URLs and Drilldowns

Grafana can sync variable values to the URL. For ad hoc filter variables, current docs represent them using `var-` parameters formatted as **`key|operator|value`**.

Suppose a dashboard has a Filter variable named `filters` and you want `namespace = team-a`:

```text
https://grafana.example/d/checkout-observability?var-filters=namespace%7C%3D%7Cteam-a
```

Here `%7C` is URL-encoded `|`, and `%3D` is `=`. This URL is **illustrative**; substitute your real domain, dashboard UID, and variable name.

### 18.1. Filters and Time Ranges Must Travel Together

An incident dashboard cannot be reproduced via `namespace=team-a` alone if the link opens `Last 15 minutes` as of when the recipient clicks it.

When sharing historical evidence, pass or record:

- Dashboard UID.
- Permitted data source/tenant.
- Active filters.
- **Absolute From/To and timezone**.
- Selected values of any other Query variables.
- Scope note, e.g., "checkout 5xx in team-a during 14:00–14:20".

Include time parameters such as `from`/`to` (epoch ms or supported format). Keep secrets and sensitive data out of URLs.

### 18.2. Panel Links and Filter Context

In newer Grafana releases, data links can preserve active filters and forward variables. Never **assume** a link to another dashboard, Explore, or Tempo preserves everything identically:

- Links must preserve time range; enable "Include current time range" where available.
- Dashboard links may need "Include current template variable values" depending on setup.
- Panels with Relative time or Time shift run over a different **effective** window from the global time picker.
- Tempo usually requires a TraceQL filter or trace ID rather than inheriting Prometheus filters automatically.

After clicking a link from a filtered panel, **verify source name, service, namespace, and From/To on the target page**.

## 19. Lab A — Ad Hoc Filters for Prometheus

**Objective:** apply `namespace = team-a` across multiple Prometheus panels without editing individual PromQL queries; identify affected panels and handle conflicts.

**Lab prerequisites:** Grafana with dashboard Edit permissions, a Prometheus-compatible data source, and at least one metric carrying a `namespace` label. Names `checkout`, `team-a`, `prod`, and `http_requests_total` are illustrative; substitute live lab labels if different.

### Step 1 — Capture Baseline

In Explore, using the same data source and an absolute time range containing data, run:

```promql
sum by (namespace, service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Record series counts by `namespace` and `service`. If metrics lack `namespace`, resolve data labeling before building filters.

### Step 2 — Two Panels on the Same Prometheus

Create **Panel A — Requests/s** using the service RPS query from Section 7.1 and **Panel B — HTTP 5xx (%)** from Section 7.2. Omit `namespace="team-a"` from these queries so the ad hoc control's effect is clear.

Save the dashboard and record unfiltered values/states.

### Step 3 — Create Control and Apply Filter

Add a Filters / Ad hoc filters / Filter and Group by control per your UI version, bound to the exact Prometheus data source. Name it `metrics_filter` and add:

```text
namespace = team-a
```

Expect both A and B to narrow to `team-a` if their selectors carry that label. Observe updated labels, series counts, and values.

### Step 4 — Prove Shared-Source Impact

Add **Panel C — Scrape status** with query:

```promql
up{job="checkout"}
```

If `up` lacks `namespace`, Panel C can turn to No data when `namespace=team-a` is active. **That is a design test case**, not a scrape target outage. Document how dashboards should group queries sharing compatible filter dimensions.

### Step 5 — Test Negation and Regex Operators

Within permitted data, try:

- `namespace != team-b`.
- `service =~ checkout|payment` (if those services exist).
- `instance !~ test-.*` (when `instance` label exists).

Verify labels and output in Explore or Inspector after each change rather than judging solely by Stat colors or totals.

### Step 6 — Test Conflicts

Deliberately create a test query pinning `namespace="team-a"`, then select ad hoc `namespace=team-b`. When the query goes blank, explain why the two conditions conflict. Remove the test filter afterward so the dashboard is not left in a confusing state.

### Step 7 — Save, Reload, and Handover

Save the dashboard, reload, and verify the control and settings persist. For provisioned dashboards, commit changes to the managed config repo per workflow; manual UI edits may be overwritten on sync.

**Passing criteria:** without editing per-panel PromQL, prove filters apply to the intended Prometheus instance, return matching data, and explain No data caused by missing labels.

## 20. Lab B — Loki Filters and JSON Field Limits

**Objective:** prove Loki ad hoc filters act on stream labels and do not replace LogQL pipeline filters.

### Step 1 — Inspect Real Labels

In Explore → Loki production, run a populated selector:

```logql
{service="checkout", environment="prod"}
```

Inspect logs and labels: is `namespace` present, and is `level` a stream label or solely a JSON payload field?

### Step 2 — Create Log and Log-Metric Panels

**Panel L1 — Timeout logs:**

```logql
{service="checkout", environment="prod"} |= "timeout"
```

**Panel L2 — Timeout lines per 5m:**

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Remember L2 is **log line count** per five-minute window, not request rate.

### Step 3 — Create Control Bound to Loki

Add a separate control `logs_filter` with Data source = Loki production. Pick `namespace=team-a` if Loki truly indexes that stream label. Observe both L1 and L2.

If Loki lacks a `namespace` label, **never force `namespace` into the stream selector and mistake No data for a healthy service**. Adjust labels or document the lab limitation.

### Step 4 — Test JSON `level`

If `level` exists only inside JSON and not as a stream label, an ad hoc filter `level=error` will not behave like `| json | level="error"`.

Write explicit LogQL when needed:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Clearly distinguish **stream-label conditions** from **parsed-field conditions**. Never make `trace_id` an indexed stream label just to populate dashboard filters.

### Step 5 — Verify Independence from Prometheus

Toggle `logs_filter` on Loki and check whether Prometheus panels change. If they do, verify whether those panels actually query Loki or another variable/control is active. Never assume every dashboard update stems from a single filter.

### Step 6 — Link to Tempo

If logs include `trace_id`, use a data link/Explore to open the exact Tempo trace ID while preserving the incident window. If traces are absent or Tempo is unconnected, note **N/A** with the reason rather than assuming Loki filters auto-converted into TraceQL.

## 21. Lab C — Version-Dependent Group By and Unsupported Sources

**Objective:** understand the Group by extension and unsupported-source limits.

### Part 1 — Prometheus/Loki Group By

If your lab Grafana includes **Filter and Group by** and the source supports it:

1. Enable **Enable group by** on the Prometheus control.
2. Pick a verifiable aggregation query, such as total RPS.
3. Group by `service`, then `instance` if labels exist.
4. Watch series counts and labels update; check the executed query in Inspector.
5. If grouping by `instance` explodes series counts or fails, narrow scope/settings.
6. Test similarly on Loki with a LogQL metric query—do not assume raw log views group identically.

**If your control only has Ad hoc filters without Group by**, record "N/A — unsupported in current version/feature set" rather than marking the lab failed.

### Part 2 — Tempo

Create a single-value Query/Custom variable `service`, then run a matching TraceQL query in Tempo:

```traceql
{ resource.service.name = "$service" && status = error }
```

Compare with Prometheus filtering: Tempo needs **explicit TraceQL variable interpolation** and does not inherit Prometheus ad hoc filters. Confirm the chosen service exists in traces within the time range.

### Part 3 — Dashboard Data Source Fallback

If your version supports Dashboard data source filtering:

1. Create a source panel returning a data frame with `service` and numeric values.
2. Add a second panel using the **Dashboard** data source referencing the source panel.
3. Enable Filters on the referenced data where available.
4. Filter `service=checkout` and confirm displayed rows/fields update.
5. Note that **the upstream query still executes in full**—do not assume backend load dropped.
6. Document why this is neither access control nor a substitute for source-level filtering.

**Passing criteria:** distinguish Group by, ad hoc auto-filtering, TraceQL Query variables, and post-query Dashboard data source filtering.

## 22. Integrated Scenario: Investigating `checkout` by Namespace

Use this shared scenario for the capstone exercise:

> "Between 14:00 and 14:20, `checkout` error ratio spiked. Confirm whether the incident is isolated to namespace `team-a`, locate logs in that same scope, and open a related trace if available."

### 22.1. Investigation Workflow

```mermaid
flowchart TD
  A["Dashboard: HTTP 5xx spike"] --> B["Metrics filter: namespace=team-a"]
  B --> C["Prometheus: verify 5xx and RPS"]
  C --> D["Loki filter: namespace/team-a<br/>Properly mapped key"]
  D --> E["LogQL: filter timeout/level"]
  E --> F{"Has trace_id?"}
  F -->|Yes| G["Tempo: open exact trace ID"]
  F -->|No| H["Document evidence gap"]
  G --> I["Record: source, labels, time, query, results"]
  H --> I
```

### 22.2. Sample Investigation Record

```text
Incident: checkout-team-a-lab (illustrative)
Time: 14:00–14:20 (record exact date and timezone during lab)
Prometheus source: [actual UID]
Prometheus filters:
  namespace = team-a
  environment = prod (if supported by metric)
Metrics: RPS, HTTP 5xx ratio, p95 latency; verified queries

Loki source: [actual UID]
Loki stream filter:
  namespace = team-a (or mapped real key)
LogQL pipeline:
  |= "timeout" or | json | level="error"

Tempo source: [actual UID]
TraceQL/trace ID:
  Do not assume Prometheus ad hoc filter applies to Tempo
  Use service variable/trace_id and matching time window

Observations:
  - [Real values and timestamps]
  - [Missing data or missing trace cases]
Hypotheses:
  - [Do not declare root cause from filters alone]
Next checks:
  - [Follow-up verification steps]
```

### 22.3. Judging Valid vs. Unsupported Conclusions

A **valid** conclusion: "With `namespace=team-a` applied to Prometheus, 5xx ratio for metrics carrying that namespace rose; Loki shows/lacks matching logs over the same window; a trace was/was not found by ID."

An **unfounded** conclusion: "All panels are filtered so every error belongs to team-a and Tempo was filtered identically to metrics." Verify each source's scope, label semantics, and ratio denominators.

## 23. Common Errors and Troubleshooting

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Cannot find Ad hoc filters type | Renamed to Filter and Group by, or unsupported version | Check Grafana version and Dashboard controls/Variables |
| Added filter yet no panels update | Wrong data source instance or unsupported query/plugin | Inspect source UID and Query inspector |
| Only some panels update | Remaining panels use another source or Mixed targets | Inventory panel data sources and queries |
| Baseline panel also gets filtered | Ad hoc applies to all queries on the same source | Separate scope or use Query variables |
| Adding `namespace=team-a` empties all metrics | Metrics lack `namespace` or filters conflict | Check per-metric labels and base queries |
| `level=error` filter fails in Loki | `level` is a JSON field, not a stream label | Use `| json | level="error"` where data matches |
| Loki has logs while Prometheus is empty | Sources differ in labels or retention | Check each source separately |
| Tempo ignores metrics filter | Tempo does not auto-inherit Prometheus ad hoc filters | Use TraceQL/variables or direct trace ID |
| Query variable `All` creates huge regex | Too many options/patterns or bad custom all | Narrow source/choices and test escaping |
| Regex ad hoc returns unexpected data | Used `=` instead of `=~`, unescaped chars, or negation | Check operator and actual query |
| Group by missing | Version lacks feature or source isn't Prometheus/Loki | Verify plugin capabilities |
| Group by `instance` slows dashboard | Exploding cardinality and series count | Narrow filter, reduce dimensions |
| Source A filter applied with wrong key name on Source B | Key names/semantics differ | Split controls and document mappings |
| Filtered panel shows 0 instead of No data | Transformation or value mapping converts missing data to 0 | Inspect raw frames; do not infer "healthy" |
| Service Query variable fails to refresh | Broken refresh or chained dependency | Check variable preview and refresh settings |
| Opened dashboard link lost filters | Link omitted variables/filters or mis-encoded URL | Inspect `var-...` URL params and time range |
| Link kept filter but opened wrong time | Used live `Last 15m` instead of historical incident window | Use absolute From/To and check timezone |
| Viewer sees nothing where Admin sees data | Data source/tenant permissions, not filters | Check RBAC/LBAC and source permissions |
| Clearing default `prod` filter exposes `staging` | Treated filter as authorization | Enforce permissions on backend |
| Dashboard data source filter doesn't cut latency | Filters after source panel executes | Filter at backend or trim source query |
| Filter vanishes after redeploy | Provisioning config wasn't updated | Update managed source files, reload, and re-test |
| Filter value list misses expected entries | Time range, indexed labels, or backend query cap | Open Explore and compare time and labels |

## 24. Checklist Before Shipping Dynamic Filters to Production

1. **Source:** Is the filter control bound to the right data source instance/UID?
2. **Support:** Do your Grafana version, data source, and query mode support filter/group by?
3. **Data:** Is the key a real label/indexed field rather than a parsed log-body field?
4. **Scope:** Should every query on that data source receive the filter?
5. **Semantics:** Do numerator and denominator of ratios stay identically scoped under the filter?
6. **Conflicts:** Do hardcoded label selectors clash with the control?
7. **Missing data:** Can No data/null/stale samples be misread as 0 or "Healthy"?
8. **Operators:** Are `=`/`!=`/`=~`/`!~` chosen accurately with proper regex escaping?
9. **Group by:** Enabled only where supported and without blowing up series counts?
10. **Cardinality:** Are high-cardinality keys/values and overly broad regexes avoided?
11. **Performance:** Have dashboard load times and query latency been measured with and without filters?
12. **Cross-source:** Are Prometheus/Loki/Tempo key mappings documented and verified per source?
13. **Permissions:** Never relying on default filters instead of RBAC/LBAC/backend policy?
14. **Sharing:** Do links carry filters, sources, time ranges, and timezones?
15. **Drilldown:** Do Explore/Loki/Tempo links retain the real incident window and right trace ID?
16. **Fallback:** For unsupported sources, are Query variables or Dashboard data sources applied cleanly?
17. **Save:** Are filters, default group by, and variables saved and tested across reloads?
18. **Provisioning:** Are controls tracked in official dashboard JSON/provisioning files?
19. **Testing:** Tested a matching case, an empty case, and a cross-source flow?
20. **Handover:** Do viewers clearly understand which panels the filter controls?

## 25. Self-Check Questions

**Q1.** You create an ad hoc filter bound to `Prometheus production`. Does a Loki panel on the same dashboard get filtered automatically?

*Answer:* Not automatically. Loki is a separate data source. You need a dedicated control or Loki-specific variable/query using Loki's label names.

**Q2.** How does `service=checkout` in a Query variable differ from ad hoc `service=checkout`?

*Answer:* A Query variable must be referenced explicitly inside queries (e.g., `service="$service"`); an ad hoc filter automatically injects into queries using the bound data source without placeholders.

**Q3.** Prometheus `up` lacks label `route`. Adding ad hoc `route=/checkout` blanks the `up` panel. Can you conclude the scrape target is down?

*Answer:* No. The filter demands an incompatible label and drops series. Inspect raw labels and actual queries.

**Q4.** Why is ad hoc `level=error` not equivalent to LogQL `| json | level="error"` when `level` only lives inside JSON logs?

*Answer:* Loki ad hoc filters target stream-label matchers; LogQL parsers inspect fields inside log lines. They operate on two distinct data layers.

**Q5.** Does Filter and Group by mean every data source supports dynamic grouping?

*Answer:* No. Per current documentation, control-level group by works for Prometheus and Loki; check other sources individually and write explicit grouping queries where needed.

**Q6.** You want "pick `service` once, update Prometheus/Loki/Tempo panels together." What should you do?

*Answer:* Standardize names/values, use a Query/Custom variable interpolated cleanly per source syntax—or use per-source controls while keeping scope aligned. Never assume one ad hoc control filters all three.

**Q7.** Is setting default filter `environment=prod` enough to stop Viewers from seeing staging?

*Answer:* No. Default filters are UI selections; enforce permissions at the data source/backend.

**Q8.** Why is a query grouped by `instance` much slower than grouped by `service`?

*Answer:* Results expand into far more series and data frames, raising cardinality, query cost, and browser render load. Match grouping granularity to the question and capacity.

**Q9.** What does `var-filters=namespace%7C%3D%7Cteam-a` in a URL represent?

*Answer:* A URL-encoded `key|operator|value` filter parameter targeting a variable named `filters`. Confirm the target dashboard defines that control and keeps the right time range.

## 26. References and Version Verification

Capabilities and UI evolve across Grafana releases. In production, verify official documentation for **your deployed version**, not solely `latest`:

- [Grafana — Filter and Group by controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/filter-group-by/): supported sources, setup, group by, panel interactions, Dashboard data source fallback.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): query variables, label matchers, filter controls, and `$__rate_interval`.
- [Grafana — Loki template variables](https://grafana.com/docs/grafana/latest/datasources/loki/template-variables/): stream labels, ad hoc filters, multi-value, and label discovery limits.
- [Grafana — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): syntax for passing filters and time ranges.
- [Grafana — InfluxDB template variables](https://grafana.com/docs/grafana/latest/datasources/influxdb/template-variables/): ad hoc support by query language.
- [Grafana — Tempo TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/): filtering traces via TraceQL and dashboard variables.

These docs verify **supported capabilities**, not whether your lab actually has the illustrative metrics and labels shown here. Use **Explore, Panel inspect, and actual Viewer roles** to validate every step.

## 27. Summary

**Ad hoc filters** in Grafana let viewers apply **key – operator – value** conditions without editing queries, provided the data source and query mode support them. For **Prometheus**, these apply as PromQL label matchers; for **Loki**, as LogQL stream-label matchers rather than parsed JSON fields. Newer Grafana versions add **Filter and Group by** for dynamic grouping on Prometheus and Loki. For **Tempo** and sources lacking native filter support, rely on Query variables / TraceQL or the **Dashboard data source** fallback where appropriate.

Good design explicitly accounts for **per-instance source scoping**, shared application across queries, conflicts with hardcoded selectors, label alignment across signals, query cost, and access permissions. A filter is reliable only when verified against **raw queries, time ranges, and labels**—and when drilling down from Prometheus to Loki to Tempo preserves incident timestamps without blurring status semantics.

A well-designed dashboard with filters is not one that "filters everything", but one that shows operators **which source is filtered, at what data layer, within what scope, and when to open Explore to verify before concluding**.
