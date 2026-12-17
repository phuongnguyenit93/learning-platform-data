# Passing Variables via URL and Verifying Default Selections

An operations engineer spots an HTTP 5xx spike on `checkout` in `production` and sends a Grafana dashboard link to a teammate expecting them to open the **exact service, environment, and incident window**. Instead, the teammate's screen loads `payment` in `staging`. The queries still succeed and the charts render live numbers—except they are **looking at the wrong context**.

The root cause can be subtle: the link **omitted the required dashboard variables**, the URL passed the **display label instead of the variable name**, or a variable's **saved default/current selection** differed from what the sender assumed. These mistakes are harder to catch than broken queries because Grafana displays completely valid numbers for **the wrong target**.

This lesson belongs to the **Dashboard Variables** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources, using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents.

The focus here is **passing dashboard selections accurately via URL, understanding precedence between saved selections and URL overrides, and verifying defaults with hard evidence**. Exact menu names vary across Grafana versions and editions; verifying on a live instance always beats guessing from screenshots.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Use the **`var-<variable_name>=value`** syntax to pass dashboard variables through URLs.
2. Distinguish **variable name** from **display label**, and pass multiple values using **repeated query parameters**.
3. Use **`${variable:queryparam}`**, `${__all_variables}`, or **Include current template variable values** in links where supported.
4. Understand **saved current selections**, URL overrides, option list refresh, and **`skipUrlSync`**.
5. Validate **single-select, multi-select, All, hidden, chained variables, and removed/stale values**.
6. Verify URL encoding, time range, timezone, data source/tenant, and permissions when sharing incident links.
7. Cross-check URL context against **Explore, Query inspector, and Inspect → Data** to avoid misreading incidents from wrong variables.
8. Design reproducible links and defaults across Save, reload, sharing, and provisioning.

## 2. Why Must Dashboard Variables Travel with Links?

A **dashboard variable** represents a viewer-selected value interpolated into queries, titles, links, transformations, or other panel settings—for example:

- `environment`: `production` or `staging`.
- `cluster`: `cluster-a` or `cluster-b`.
- `service`: `checkout` or `payment`.
- `instance`: a specific pod or host.
- `datasource`: the matching Prometheus/Loki/Tempo source, when a Data source variable is configured.
- `window`: a selectable aggregation window like `5m` or `15m` where accepted by the data source.

Example PromQL using `service` and `environment`:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Opening the exact same dashboard with two different selections interpolates **two different filters** even though the dashboard name and path remain unchanged.

An investigation link must carry **the active selection context**, not merely point to the dashboard page.

### 2.1. Flow from URL to Rendered Data

```mermaid
flowchart LR
    A["Sender selects environment/service/time"] --> B["Dashboard link or data link"]
    B --> C["URL: var-* and from/to/timezone"]
    C --> D["Grafana parses and applies variable selections"]
    D --> E["Interpolates variables into queries"]
    E --> F["Prometheus / Loki / Tempo"]
    F --> G["Data frames / transformations"]
    G --> H["Panel rendering"]
    D -. "Value mismatch / missing permission" .-> I["Wrong context or No data"]
    E -. "Wrong label / wrong regex" .-> I
```

If a query returns *No data*, isolate whether the fault lies in the URL, variable options, data source labels, time range, or permissions. **Never conclude the backend has no data solely from a blank panel after clicking a link.**

## 3. Standard Syntax: `var-<variable_name>=value`

Grafana interprets URL query parameters prefixed with **`var-`** as dashboard variable values. For a variable named `service`:

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-service=checkout
```

Breakdown:

| Component | Meaning |
|---|---|
| `https://grafana.example.com` | Illustrative Grafana host |
| `/d/checkout-ops/checkout-operations` | Example dashboard path with UID/slug |
| `?` | Begins the URL query string |
| `var-service` | Parameter targeting dashboard variable **`service`** |
| `checkout` | Requested value |

**Do not copy illustrative domains or UIDs verbatim into your environment.** Grab real dashboard URLs from your Grafana instance and verify live variables.

### 3.1. Passing Multiple Variables in One URL

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-environment=production&var-service=checkout&var-cluster=cluster-a
```

`&` separates parameters—never repeat `?` before each variable.

This URL requests:

- `environment = production`.
- `service = checkout`.
- `cluster = cluster-a`.

**Values must be valid within the target variable's options**, or allowed by its variable type. A URL parameter cannot conjure Prometheus series, Loki log streams, or Tempo traces that do not exist.

### 3.2. Use the Variable Name, Not the Display Label

Suppose a dashboard defines:

| Property | Value |
|---|---|
| Variable name | `service` |
| Display label | `Monitored Service` |
| Current value | `checkout` |

Correct URL:

```text
?var-service=checkout
```

Incorrect URL:

```text
?var-Monitored%20Service=checkout
```

The Label is human-facing text that can be reworded or translated. Parameters must use the **variable name** registered in the dashboard, preserving exact casing per config rather than casually turning `Service` into `service`.

### 3.3. Passing Multiple Values for One Variable

When `service` has **Multi-value** enabled, Grafana supports **repeating the same parameter name**:

```text
?var-service=checkout&var-service=payment
```

Grafana applies both values to `service` per variable capabilities and configuration.

**Never assume** this is equivalent:

```text
?var-service=checkout,payment
```

`checkout,payment` can be parsed as **one single literal string** instead of two options. To forward multi-select, repeat parameters or use Grafana's built-in formatters/link toggles.

### 3.4. URL Encoding Is Mandatory for Special Characters

Service or label values can contain spaces, slashes, `&`, `+`, or Unicode, all of which carry special meaning in URLs.

Examples:

| Original value | Illustrative URL-encoded form |
|---|---|
| `payment/api` | `payment%2Fapi` |
| `checkout blue` | `checkout%20blue` |
| `team&a` | `team%26a` |
| `a+b` | `a%2Bb` |

If you send:

```text
?var-service=team&a
```

`&a` is parsed as **a separate URL parameter**, truncating `service` to `team`.

In external link generators, apply proper URL/percent-encoding; inside Grafana, prefer **supported variable formatters and link builders**. Never double-encode manually (turning `%2F` into `%252F`).

## 4. URLs Also Control Time Range and Timezone

Incident links need more than the right service: **timestamp context** is equally critical.

Grafana supports time parameters such as:

- `from`: window start.
- `to`: window end.
- `timezone`: dashboard timezone where supported.
- Related helpers such as `time` and `time.window` around a point in time.

Example:

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-environment=production&var-service=checkout&from=now-1h&to=now
```

This link uses a **relative range**: each time someone opens it, "last 1 hour" shifts to their current clock rather than staying pinned to the incident.

To reproduce a past incident, use an **absolute range** generated via Grafana's time picker and Share link, noting the timezone if relevant. Grafana supports epoch milliseconds or accepted time tokens in `from`/`to`.

### 4.1. Why Sliding Time Ranges Change Results

An on-call shares a link at 10:30 containing `from=now-30m&to=now`. A teammate clicking at 13:00 inspects 12:30–13:00 instead of 10:00–10:30. To preserve evidence, share an **absolute range** or explicitly record incident timestamps in the report.

**Right time range is essential for right context.** A valid variable over a different window can yield completely different metrics, logs, and traces.

### 4.2. Never Confuse Time Parameters with Variable Names

`from` and `to` are **reserved dashboard URL parameters**, not user-defined variables named `from` and `to`:

```text
?var-service=checkout&from=now-15m&to=now
```

Differs completely from:

```text
?var-service=checkout&var-from=now-15m
```

The second sets a user-defined variable literally named `from` (if one exists), rather than controlling the time picker.

## 5. Default Selection: Which Value Loads Without `var-`?

When a URL omits `var-` for a variable, Grafana relies on the **saved current selection in the dashboard**, variable settings, and options returned by the data source. Exact behavior depends on **variable type, save/refresh behavior, and Grafana version**.

Keep these distinct:

| Concept | Nature | Verification question |
|---|---|---|
| **Variable definition** | Name, type, query/options, multi-value, Include All, refresh | Which values are allowed? |
| **Current/saved selection** | Value persisted as the dashboard's active choice | Opening with no URL overrides, what gets selected? |
| **URL-supplied selection** | Value arriving via `var-name=value` | Does opening a specific URL select that value? |
| **Available options at load time** | Set returned by the Query variable from the data source | Is the saved or URL value still in the list? |
| **Dependent/chained variable** | Options filtered by another variable's value | After switching environment, which services remain valid? |
| **URL sync policy** | `skipUrlSync` and URL read/write behavior | Is the URL allowed to override this variable? |

**Never assume a variable always picks the first option** or keeps a stale selection in every case. The reliable check is **Save with intended choices, reopen via a clean URL without parameters, and inspect what actually loads**.

### 5.1. Example: Source, Defaults, and Links

Suppose a test dashboard has:

| Variable | Saved value | Passed in URL | Expected outcome |
|---|---|---|---|
| `environment` | `staging` | `var-environment=production` | Uses `production` if URL sync allows and value is valid |
| `service` | `payment` | `var-service=checkout` | Picks `checkout` if valid under the chosen environment |
| `cluster` | `cluster-a` | No `var-cluster` | Falls back to saved default/policy of the instance |

That link **may still miss full context** if `cluster-a` does not exist in `production` or `service` depends on `cluster`. When dependencies exist, forward all relevant variables or confirm fallback values after refresh stay valid.

### 5.2. Saving Defaults Requires Saving the Dashboard

Standard verification flow:

1. Open the dashboard with edit permissions.
2. Select intended default values in the variable dropdowns.
3. **Save dashboard** per your version's UI; if prompted to save current variable values, opt in appropriately.
4. Reopen the dashboard via a **clean URL** free of stale `var-...` bookmarks.
5. Inspect dropdowns, queries, and data frames.
6. Test with another viewer account to confirm recipient behavior.

**Changing a dropdown and copying the URL** does **not save defaults for future clean opens**—it only encodes temporary choices in that specific link.

### 5.3. Current Selections in Dashboard JSON

Across many dashboard JSON versions, variable metadata sits under `templating.list` (or equivalent). **Conceptual fragment**, not a complete importable dashboard JSON:

```json
{
  "templating": {
    "list": [
      {
        "name": "service",
        "type": "custom",
        "current": {
          "text": "checkout",
          "value": "checkout"
        },
        "skipUrlSync": false
      }
    ]
  }
}
```

Inspect real JSON exported from your running Grafana version:

- `name` matches `var-service`.
- `current` stores the persisted selection (an array or object for multi-value).
- `skipUrlSync` controls URL synchronization behavior.
- Other fields (`options`, `query`, `refresh`, `multi`, `includeAll`) vary by variable type and schema.

**Never hand-edit production JSON from a minimal snippet assuming it will work.** Save/provision/read back on a real instance and confirm names/values remain valid after options refresh.

## 6. Precedence: URL, Saved Values, Options, and Dependencies

This is where most subtle bugs hide because **multiple mechanisms interact**.

Safe mental model:

1. The dashboard carries **variable definitions** and optionally **saved selections**.
2. The URL can pass explicit values for variables **eligible for URL sync**.
3. Query variables may need to **refresh options** on dashboard load or time range change per Refresh config.
4. With chained variables, switching a parent like `environment` can completely replace valid options for a child like `service`.
5. Grafana resolves effective values per version rules and renders results.

**What matters for sign-off is the final state after load and refresh**, not merely what characters sit in the URL bar.

### 6.1. Matrix of Common Scenarios

| Scenario | Behavior to test | Risk |
|---|---|---|
| URL omits `var-service` | Saved selection or variable fallback | Saved default is not what you expected |
| URL has `var-service=checkout` | Selects `checkout` if valid and URL-synced | Variable missing or value invalid |
| URL repeats `var-service` twice | Multi-selects both values if enabled | Variable is still single-select |
| URL asks for a deleted option | Version/type fallback behavior | Blank query or unintended fallback value |
| URL passes child without right parent | Child refreshes against parent | Child invalidated by parent's saved default |
| Dashboard variable is Hidden | Dropdown invisible to viewers | Wrong filter active with no visual clue |
| Variable has `skipUrlSync=true` | URL ignored/unsynced per config | Sender assumes URL override worked |
| URL omits time range | Uses dashboard/saved range | Viewing wrong time window for incident |
| URL passes `var-datasource` | Switches data source if variable exists | Switches backend/tenant unexpectedly |

If an edge case has not been tested on your organization's Grafana version, mark it **"not verified"** instead of guessing fallback order.

### 6.2. Query Variables with Dynamic Options

Suppose `service` pulls values from Prometheus labels. One environment yields `checkout, payment, inventory`, while another lacks `inventory`.

When a Query variable refreshes, a saved value may **no longer exist**. Verify:

- Does the variable query filter by `environment` or `cluster`?
- Is Refresh set to **On dashboard load** or **On time range change** where offered?
- Do permissions and retention cover the options query?
- Does the URL value exist in the refreshed options list?
- If absent, how does your Grafana version resolve the selection?
- Do panels interpolate it as literal or regex and return expected data?

**Options reflect live infrastructure and time windows**, not immutable constants. A working link can break later if a service is renamed or retired from a cluster.

## 7. Hidden Variables and the Default "All" Edge Case

**Hidden** variables (where supported) still drive queries even though viewers cannot see the dropdown, making bugs hard to spot.

Grafana documentation highlights an **Include All + Hidden** pitfall: hiding the variable *before* choosing and saving All can fail to persist All as the default, leaving only the first option selected instead.

### 7.1. Ensuring All Is Saved as Default for a Hidden Variable

1. Temporarily set the variable display mode to **visible at the top of the dashboard**.
2. Enable **Include All option** if needed.
3. In the dropdown, select **All**.
4. **Save dashboard** to persist the selection.
5. Reopen variable settings and change display mode to **Hidden**.
6. **Save dashboard again**.
7. Open a clean URL as the target user role and inspect the executed query.

This workflow comes from Grafana's docs; verify it on your specific version. **Never treat Hidden as a security control**: hidden values still execute in queries, and data access must be restricted at the data source/backend.

### 7.2. All May Mean "All Loaded Options," Not "All Backend Data"

A Query variable may list only services within a chosen environment. Selecting All:

- Usually represents **all currently loaded options** after query filters.
- Does not necessarily span every service or tenant in the organization.
- Cannot recover services omitted due to query errors, missing permissions, or time-range limits.
- When paired with a **Custom all value** like `.*`, verify how the data source interpolates it and whether it widens scope excessively.

Never title a panel "All production services" if the variable query only pulls one namespace unmentioned in the title.

## 8. Multi-Select, Include All, and Proper Prometheus Interpolation

A URL can carry multiple values, yet **backend queries must still use valid syntax**.

### 8.1. PromQL Exact Match vs. Regex Match

Single-select:

```promql
up{job="$service"}
```

works when `$service` holds **one exact label value** and the actual label name is `job`.

With Multi-value or Include All, switch to **regex match**:

```promql
up{job=~"${service:regex}"}
```

Grafana interpolates multi-selections for Prometheus into an appropriately escaped regex pattern. For instance, selecting `checkout` and `payment` expands to match both. Inspect the live post-interpolation query rather than guessing parentheses or escaping rules for your version.

**Trap:**

```promql
up{job="$service"}
```

fails to match when `$service` expands into a multi-choice regex expression paired with exact `=`.

### 8.2. Custom All Value Requires Care

Per Grafana documentation:

- When **Custom all value is empty**, Grafana formats the combined options according to the data source.
- When a Custom all value (such as `.*`) is set, it is substituted as a custom string and **bypasses standard automatic escaping**—you are responsible for valid syntax and safe scope.

Example:

```promql
up{job=~"${service:regex}", environment="production"}
```

With Custom all value `.*`, `job=~".*"` can match beyond the dropdown's visible options. Check remaining tenant/environment labels, performance/cardinality, and permissions.

**Never substitute regex All for authorization.** User-editable URLs cannot authorize restricted data; data sources and backends must enforce access control.

### 8.3. Selecting All vs. Passing Explicit Multiple Values

Two links behave differently:

```text
?var-service=checkout&var-service=payment
```

versus a link generated while the variable is set to **All** (e.g., carrying `var-service=All` where supported).

The first passes **two explicit values**. The second depends on **Include All, Custom all value, and current live options**—meaning new services added later enter the All result, whereas the explicit two-service link stays fixed to those two names.

When sharing links to reproduce a specific incident, explicit service names are usually easier to audit unless the intent is explicitly **monitoring all currently active services**.

## 9. Chained Variables: Parent Changes Make Child Defaults Tricky

Dashboards frequently chain variables:

```text
environment -> cluster -> namespace -> service -> instance
```

Example:

- `environment=production` ⇒ `cluster-a, cluster-b`.
- `environment=staging` ⇒ `cluster-test`.
- `service` queries options filtered by `environment` and `cluster`.
- `instance` queries options filtered by `service` and `namespace`.

```mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance"]
    E --> S
    S --> Q["PromQL/LogQL/panels"]
    I --> Q
    U["URL var-* parameters"] --> E
    U --> C
    U --> S
```

### 9.1. Prometheus Options Query Example

Some Grafana Prometheus Query variable modes support **classic variable query syntax**:

```text
label_values(up{environment="$environment"}, job)
```

`label_values(...)` here is **Grafana template variable query syntax**, **not standard PromQL** to paste into Prometheus's expression browser. It illustrates how `service`/`job` options depend on `environment`.

In the lab, verify:

- Does metric `up` actually carry `environment` and `job` labels?
- Does your Query variable UI support that query mode?
- Are parent variables defined and referenced with exact names?
- When do options queries re-run?
- Do namespace/service names repeat across clusters?

### 9.2. URL Passing Child Without Parent

Dangerous URL:

```text
?var-service=checkout
```

If the dashboard's saved default is `environment=staging`, the recipient sees `checkout` in staging (or empty) while the sender was troubleshooting `checkout` in production.

Safer link:

```text
?var-environment=production&var-cluster=cluster-a&var-service=checkout
```

Even then, **verify on load** because variable presence, label names, and refresh timing depend on the dashboard. A full URL does not remove the need to inspect loaded selections.

### 9.3. Changing Parent Can Invalidate Child Selections

Suppose `service=payment` only exists on `cluster-a`. Someone edits the URL to `cluster-b` while keeping `var-service=payment`.

Possible outcomes:

- `payment` disappears from options.
- Grafana picks another valid fallback.
- Panel queries return *No data*.
- Refresh and options display version-specific handling.

Do not guess exact behavior. **Open the clean link in a fresh session**, wait for options to finish refreshing, read the dropdowns, and inspect Query Inspector to see the final effective filter.

### 9.4. Designing Sensible Hierarchical Defaults

A solid operational strategy:

1. Give every parent variable a **stable, valid default**.
2. Filter every child's options cleanly by its parents.
3. Document All scope clearly whenever enabled.
4. Let panels show *No data* when an environment lacks telemetry rather than falling back silently to another environment.
5. Map label names explicitly across data sources.
6. Include full minimal context in investigation links.

With multiple clusters or tenants, never default to `production` merely out of habit—base defaults on user permissions, dashboard role, and operational safety.

## 10. Building Links Inside Grafana: Never Concatenate URLs by Intuition

Grafana offers **dashboard links**, **panel links / data links**, and variable formatters. Where supported in your version, these preserve context far more reliably than manual string concatenation.

### 10.1. Dashboard Links Carrying Active Variables

Dashboard link settings commonly provide **Include current template variable values** and time-range forwarding. Enable them when jumping to related dashboards with compatible scopes.

Check:

- Target dashboard defines **matching variable names** or explicit mappings.
- Source values exist in the target's option list.
- Source and destination agree on service/environment semantics, even across different data sources.
- Links preserve required time windows.
- Irrelevant or sensitive variables are excluded.

Opening the right target dashboard **does not automatically mean it selected the right service**.

### 10.2. The `:queryparam` Formatter

Grafana supports:

```text
${service:queryparam}
```

When `service` has `checkout` and `payment` selected, this formats as:

```text
var-service=checkout&var-service=payment
```

Data link using two variables:

```text
/d/target-uid/target-dashboard?${service:queryparam}&${environment:queryparam}
```

**Note:** `:queryparam` inserts `&` **between multiple values of one variable**, yet does **not** automatically insert `&` **between two different variables**—include an explicit `&` between them as shown above.

These expressions are **Grafana variable formatting syntax in interpolation-capable link fields**, not JavaScript template literals. Do not paste them into external URL builders without proper syntax handling and escaping.

### 10.3. The `${__all_variables}` Built-In

Grafana provides built-in:

```text
${__all_variables}
```

in supported link contexts to forward all current dashboard variables in a URL. Convenient when both dashboards share identical variable sets, yet risky because it can **leak extra variables** or conflict with mismatched target variables.

When only `environment/cluster/service` are needed, forward them **selectively**—especially if other variables carry internal identifiers unsuitable for shared URLs.

### 10.4. Different Variable Names Between Source and Target

Source names it `service`; target names it `app`. Writing:

```text
?${service:queryparam}
```

emits `var-service=...`, which will not populate `app`.

When both are **single-value** and encoding is verified, map explicitly to the target variable name:

```text
?var-app=${service:percentencode}
```

With **multi-select**, a single percent-encoded string is **not equivalent** to repeated `var-app` parameters. Either map per value appropriately or—far cleaner across multi-dashboard suites—**standardize variable names and semantics** across dashboards.

### 10.5. When to Use `:raw`?

`:raw` suppresses data-source escaping/formatting. Useful in tightly controlled templates, yet **unsafe as a default** for URLs or regexes.

If values contain `&`, spaces, regex metacharacters, or query syntax, misused `:raw` corrupts URLs or alters filter scope. Prefer `:queryparam` for query parameters or the target context's proper encoding formatter.

## 11. `skipUrlSync` Policy and Variables That Should Not Sync to URLs

Grafana documentation defines `skipUrlSync` in variable definitions. When `true`, the variable's value **does not sync to `var-` URL parameters**, preventing URLs from overriding that variable.

Illustrative variable snippet:

```json
{
  "name": "environment",
  "type": "custom",
  "skipUrlSync": true
}
```

This is **not a complete variable definition**—strictly a policy illustration. Depending on version and UI, URL sync toggles appear in JSON or variable settings.

**Verify:**

1. Does the variable exist and allow URL overrides?
2. When toggling the dropdown, does `var-environment` appear in the URL?
3. When deliberately opening a URL with `var-environment=production`, do dropdown and queries actually change?
4. Does provisioning overwrite manual adjustments?

**Constant variables** normally set `skipUrlSync=true` by default because they hold fixed values. Still, a variable with URL sync disabled **is not data authorization**. Never rely on it for secrets or tenant isolation—enforce authorization in Grafana/backend.

### 11.1. Never Put Sensitive Data in URLs

URLs persist across:

- Browser history and bookmarks.
- Proxy, web server, and application access logs.
- Screenshots, tickets, and chat logs.
- External referrers or navigation flows.

Never place **access tokens, API keys, passwords, session secrets, or sensitive customer data in URL variables**. Service/cluster names are usually acceptable per internal policy, while secrets must always stay out.

Moreover, **editing `var-environment=production` cannot bypass permissions**: if a user lacks production query rights, the data source/backend must reject or withhold data. Never treat variables or URLs as security barriers.

## 12. Multi-Source Dashboards: "Service" May Have Different Labels Across Sources

When a dashboard combines Prometheus, Loki, and Tempo, the concept "checkout service" often uses different attribute names:

| Data source | Typical representation | Illustrative example |
|---|---|---|
| **Prometheus** | `service`, `job`, or custom instrumentation label | `service="checkout"` |
| **Loki** | `service_name` or log-pipeline stream label | `service_name="checkout"` |
| **Tempo/OTel** | Resource attribute such as `service.name` | `resource.service.name = "checkout"` |

There is no automatic cross-source mapping. Variable URLs carry only **the selected value**; each source's query must use the right **label name, type, and syntax**.

### 12.1. Example: Prometheus and Loki Sharing One Value

**PromQL:**

```promql
sum(
  rate(
    http_server_requests_total{
      service=~"${service:regex}",
      environment="$environment"
    }[$__rate_interval]
  )
)
```

**LogQL:**

```logql
{service_name=~"${service:regex}", environment="$environment"} |= "timeout"
```

Both work accurately only when:

- Service names and environment values **align** across both sources.
- Labels `service`, `service_name`, and `environment` actually exist in their respective sources.
- Multi-select/All interpolates into valid regex.
- The user holds query permissions on both sources.
- Metrics and logs share the incident time window.

If Prometheus uses `checkout` while Loki uses `checkout-api`, `var-service=checkout` alone will fail on logs. You need **explicit name mapping** via multi-property variables, normalized telemetry, or supported link rules.

### 12.2. Tempo and TraceQL Have Distinct Semantic Requirements

Illustrative TraceQL filtering by service:

```traceql
{ resource.service.name = "checkout" }
```

Interpolating a multi-value variable into TraceQL **does not automatically match PromQL regex rules**; verify Tempo plugin support and TraceQL syntax in your version.

During incident triage:

1. From metrics with `var-service=checkout`, jump to Explore/logs for that service.
2. Pick a log line carrying `trace_id` (if instrumented) to open that trace in Tempo.
3. Confirm the trace falls within retention and user permissions.
4. Keep the time range centered on the event rather than swapping service filters alone.

A valid variable URL never guarantees traces were sampled or ingested.

## 13. Deep Links for Incidents: Preserve Full Context

### 13.1. Scenario

At 10:12 UTC, 5xx errors spike on `checkout` in `production/cluster-a`. The on-call wants to send a link so teammates:

- Open the exact dashboard.
- Land on the right service, environment, and cluster.
- View 10:00–10:30 UTC.
- Can drill down into matching logs and traces.

### 13.2. Reproducible Link Workflow

1. Open the target dashboard in Grafana.
2. Select `environment=production`, `cluster=cluster-a`, and `service=checkout` via the real dropdowns.
3. Set an **absolute time range** around the incident in the time picker.
4. Confirm URL and visible dropdowns match.
5. Use **Share / Copy link** (or Dashboard Link) ensuring **current variable values** and time range are included.
6. Paste the link into a **fresh browser session** with permissions matching the recipient.
7. Verify all three dropdowns and the time range after load—never trust URL text alone.
8. Open Query inspector on a panel to confirm the final query filters the intended service.
9. Follow links to Loki/Tempo and verify permissions, labels, and trace IDs.
10. Add a brief context summary in the incident ticket in case links are later edited or options change.

Conceptual URL:

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-environment=production&var-cluster=cluster-a&var-service=checkout&from=now-30m&to=now&timezone=utc
```

This example **does not pin a past incident** because it still uses `now-30m`. For accurate postmortem links, copy the **absolute timestamps** generated by Grafana covering 10:00–10:30 UTC.

### 13.3. Syntactically Valid Links Can Still Be Semantically Wrong

| Link pattern | What is missing | Consequence |
|---|---|---|
| Dashboard UID only | Variables and time range | Opens unintended defaults |
| `var-service` without `environment` | Ambiguous service scope | Views wrong environment |
| `var-environment` with invalid child service | Out-of-sync dependency | No data or silent fallback |
| Right service with `from=now-1h` | Sliding relative window | Fails to reproduce past incident |
| Comma-joined multi-values | Repeated `var-service` missing | Treated as single literal or wrong selection |
| Unencoded `&` in parameter value | Percent-encoding | Value truncated at `&` |
| Valid URL lacking Tempo permissions | Target access rights | Trace link fails; fix permissions, never embed secrets |

## 14. Verifying Loaded Selections via Explore and Inspect

When someone reports "the dashboard looks wrong," separate **selection errors** from **query errors** and **data gaps**.

### Step 1 — Record the URL and Variable Definitions

Capture:

- Dashboard UID, org/instance.
- All `var-*` parameters and values.
- Presence of `from/to/timezone`.
- Dashboard variable names and display labels.
- Single/multi/All, hidden, refresh, and chained dependencies.
- `skipUrlSync` and visible settings.

Never paste secrets or sensitive data into tickets.

### Step 2 — Verify Dropdowns After Load Completes

Open the URL and inspect **effective selections after refresh**, not just the link text. For hidden variables, use edit access or a lab copy to inspect selection state.

With chained variables, parent changes re-trigger child option queries; verify parent then child in dependency order.

### Step 3 — Inspect the Actual Sent Query

On a Prometheus panel:

- Open **Query inspector** to check the post-interpolation request/query where exposed by the UI.
- Compare service/environment selectors with dropdown values.
- Check multi-select regex formatting.
- Verify Instant/Range, time window, and step.
- Confirm the backend did not return permission errors.

If the interpolated query filters `service="payment"` when the link requested `checkout`, debug variable/mapping/URL handling rather than `checkout` telemetry.

### Step 4 — Inspect → Data

Check returned data frames:

- Do series labels match expected service, cluster, and environment?
- Are field values in the right unit and semantics?
- Did transformations re-filter service or alter grouping?
- Are series empty, null, No data, or erroring?
- Is a repeating panel iterating over another variable?

A panel titled "Checkout" rendering `payment` series labels is a **severe context mismatch**, even when charts look populated.

### Step 5 — Compare Against Standalone Queries in Explore

Run a **hardcoded-label** query in Explore:

```promql
up{job="checkout", environment="production"}
```

(Illustrative names—use real labels/metrics.) Compare with the variable-driven query:

```promql
up{job=~"${service:regex}", environment="$environment"}
```

Match time range and data source. If hardcoded works while variable-driven is empty, debug interpolation and option values before declaring targets down.

### Step 6 — Classify Root Cause

| Symptom | Hypothesis to verify | Evidence-based fix |
|---|---|---|
| Link opens different default service | URL lacks `var-service`, wrong name, or URL sync off | Build links with formatters/current values; check config |
| Single service works, multi-select breaks | Comma-separated instead of repeated params | Repeat `var-service` or use `:queryparam` |
| All shows only one service | Hidden/All not saved cleanly, missing options, bad custom all | Unhide, select All, Save; inspect options |
| URL passes retired service | Variable query no longer returns it | Update link, mapping, or option definition |
| Child variable selects wrong option | Parent omitted or refresh mismatch | Pass full context and test chained variables |
| URL has `var-` yet variable stays unchanged | `skipUrlSync`, typo, variable type, or version limit | Inspect definition and live behavior |
| Panel shows data for wrong service | Variable filters, transformations, or label mismatch | Inspect Query inspector and Inspect Data |
| Prometheus empty under multi-value | Selector uses `=` instead of `=~` | Switch to regex matcher with proper escaping |
| Logs/traces links miss matching data | Unmapped labels across Prometheus/Loki/Tempo | Map label names and verify `trace_id` |
| Link breaks on special characters | Unencoded or double-encoded | Use proper URL formatter/builder |
| Reopening next day yields different data | Relative time range | Use absolute time range for incidents |
| Viewer cannot load data | Folder/data source/backend permissions differ from sender | Grant proper role permissions; never embed tokens |

## 15. Test Defaults and URL Selections Like a User Interface

Operational dashboards deserve **variable test cases**, just like application inputs.

### 15.1. Recommended Test Suite

| ID | Input | Expected observation |
|---|---|---|
| **T01** | Clean URL with no `var-*` | Loads policy-approved saved defaults |
| **T02** | `var-service=checkout` | Dropdown and queries select `checkout` |
| **T03** | `var-service=payment` | Dropdown and queries select `payment` |
| **T04** | `var-service=checkout&var-service=payment` | Multi-value selects both cleanly |
| **T05** | Select All and Copy link via Grafana | Produces intended option scope without leaking scope |
| **T06** | Value containing `/` or space | URL-encoded and interpolated cleanly |
| **T07** | URL passing nonexistent/retired value | Documented fallback or No data per Grafana version |
| **T08** | Parent `environment` switches | Child `cluster/service` keeps valid options and selection |
| **T09** | Hidden variable defaulting to All | Remains All after Save and reload |
| **T10** | Variable with `skipUrlSync=true` | URL cannot override selection against policy |
| **T11** | Link with absolute `from/to` | Reopens exact incident window |
| **T12** | Link with `from=now-1h` | Recognized as a sliding window |
| **T13** | Link from dashboard A to B | Values, names, and time range carry over |
| **T14** | Another Viewer opens link | Permitted access; accurate variables/series/tenant |
| **T15** | Multi-select across Loki and Prometheus | Regex/labels match each source |
| **T16** | Save, reload, or dashboard provisioning | Defaults, options, and URL sync remain intact |

Mark unexecuted cases **NOT TESTED**; never record PASS just because a URL looks right.

### 15.2. Criteria for a "Good Default"

A quality default selection is:

- Valid against current options and viewer permissions.
- Safe against accidentally viewing the wrong environment.
- Meaningful across time-range adjustments.
- Reasonable in query cost and cardinality.
- Clear when options disappear or sources fail.
- Reproducible from clean URLs and redeployments.
- Inspectable/debuggable under appropriate permissions if Hidden.

Never default to "All" just to avoid empty charts. All can trigger high-cardinality queries, latency spikes, or mixed environments if custom all is unconstrained.

## 16. Lab Exercise: Passing Variables from Overview to Investigation

### Prerequisites

Grafana with edit access on a test dashboard and a working Prometheus data source; Loki and Tempo optional if populated. Never put secrets, tokens, or sensitive prod data into URLs. Substitute verified live metrics/labels from Explore if example names differ.

### Part A — Designing Variables

1. Create Custom variable `environment` with `production` and `staging` (or permitted lab environments).
2. Create Query or Custom variable `service` with at least `checkout` and `payment` if backed by data.
3. Enable **Multi-value** and **Include All** on `service` for testing.
4. Build a Prometheus panel using `service=~"${service:regex}"` and the `environment` label.
5. Run the query standalone in Explore to confirm labels exist.
6. Save the dashboard with a concrete default pair, e.g., `environment=staging, service=payment` in the lab.

### Part B — Testing URL Overrides

1. Open the dashboard via a **clean URL**; record actual defaults.
2. Append `?var-environment=production&var-service=checkout` (or `&` if params already exist).
3. Load, then check dropdowns and Query inspector.
4. Test multi-select URL `var-service=checkout&var-service=payment`.
5. Safely simulate a service name with special characters and check URL encoding.
6. Pass a wrong variable name in the URL and verify why it fails to control the dropdown.
7. Remove URL params and reload to compare against saved defaults.

### Part C — Testing Include All and Hidden

1. Select All while the variable is visible.
2. Save, reload, and verify All remains active.
3. Switch Display to Hidden and Save again.
4. Open a clean URL; verify in settings/Inspect that queries still receive the intended options.
5. Test a Custom all value in the lab if justified, noting how it widens Prometheus matching.
6. Revert if All widens scope or cost excessively.

### Part D — Chained Variables and Links

1. Wire parent `environment` and child `service` dependent on parent if supported by the source.
2. Compare URLs passing parent+child vs. child alone.
3. Create a Dashboard Link from A to B forwarding current variables/time range where supported.
4. Test `${service:queryparam}` in a data link (if supported), confirming multi-values emit repeated params.
5. Test a target dashboard with a different variable name, verifying `service → app` mapping or name standardization.
6. If Loki/Tempo exist, test links into logs and matching trace IDs.

### Part E — Acceptance and Handover

1. Execute tests T01–T16 from Section 15 for supported variable types.
2. Capture screenshots/notes with sensitive details scrubbed.
3. Prove via **Explore, Query inspector, and Inspect → Data** that final selections filter the right data.
4. Save and reload in a fresh session to confirm defaults.
5. For provisioned/GitOps dashboards, verify variable/`skipUrlSync` settings after deploy.
6. Test as a Viewer with target permissions—never assume Admin results apply to Viewers.

### Acceptance Sheet

| ID | Acceptance criterion |
|---|---|
| **AC-01** | Accurately distinguishes variable name from display label in URLs |
| **AC-02** | Passes single value via `var-name=value` |
| **AC-03** | Passes multi-value via repeated parameters and verifies output |
| **AC-04** | Link carries environment, service, and matching time range |
| **AC-05** | Verifies defaults after Save/reload using clean URLs |
| **AC-06** | Explains and tests All, Custom all, and Hidden variables where supported |
| **AC-07** | Verifies chained variables when parent changes |
| **AC-08** | Separates URL sync from data source access permissions |
| **AC-09** | Opens link as Viewer without leaking secrets, preserving labels/tenant |
| **AC-10** | Uses Query inspector / Inspect Data to prove final query accuracy |
| **AC-11** | Handles nonexistent values and No data without assuming 0 |
| **AC-12** | Variables and links remain functional after Save/provisioning |

## 17. Pre-Share Dashboard URL Checklist

- [ ] Verified exact **variable name**, never substituting display label.
- [ ] URL follows **`var-<name>=value`** syntax.
- [ ] Multi-select uses **repeated parameters** or supported formatters.
- [ ] Special characters are properly **URL-encoded**.
- [ ] Both parent and child variables are passed with valid selections.
- [ ] **All / Custom all** semantics verified without unintended scope expansion.
- [ ] Defaults **Saved** and verified via clean URLs lacking `var-*`.
- [ ] Hidden variables verified via selection/Inspect, not assumed from hidden UI.
- [ ] `skipUrlSync` does not silently block intended URL parameters.
- [ ] Time range and timezone match intent; past incidents use **absolute ranges**.
- [ ] Target dashboard variable names align or are explicitly mapped.
- [ ] Prometheus, Loki, and Tempo labels match semantic targets across source/destination.
- [ ] **Query inspector** verified post-interpolation queries.
- [ ] **Inspect → Data** confirmed series labels match the right service.
- [ ] Logs/traces data links open matching IDs under real permissions.
- [ ] Zero tokens, secrets, or sensitive data in URLs.
- [ ] Saved/provisioned dashboards read back cleanly with working defaults and URL sync.
- [ ] Recipients can clearly see **which environment is active** without guessing from chart colors.

## 18. Self-Check Questions

1. In Grafana, what is the difference between variable **name** and **label**?
2. Which part of a dashboard does `?var-service=checkout` affect?
3. What URL syntax selects both `checkout` and `payment`?
4. Why should `?var-service=checkout,payment` not be assumed equivalent to multi-select?
5. What happens if a URL value contains `&` without percent-encoding?
6. Why can a URL with the right service but missing environment lead to false conclusions?
7. Why is `from=now-1h&to=now` unsuitable for reproducing a historical incident?
8. How are default selections saved, and which URL verifies them?
9. Why can a Query variable's options change after a dashboard opens?
10. When switching `environment`, why might the previously selected `service` become invalid?
11. How must you save All as default when combining Include All with Hidden?
12. What risks does Custom all value `.*` carry in Prometheus?
13. How does `${service:queryparam}` differ from `${service:regex}`?
14. When using two `:queryparam` formatters in one URL, why place `&` between them?
15. When source and target dashboards use different variable names, does forwarding work automatically?
16. What risks does `${__all_variables}` create if the target dashboard defines different variables?
17. Is `skipUrlSync` a data authorization mechanism?
18. Why might variable name `service` not work unchanged across Prometheus and Loki label selectors?
19. If a URL has valid variables yet returns empty data, does that prove the service is down? What should you check?
20. In what order should you inspect **dropdowns, Query inspector, and Inspect Data** to debug a bad link?
21. If a dashboard link opens the target page without errors, is that enough to mark "test PASS"?
22. Which variable config fields should be verified after dashboard re-provisioning?

## Takeaway

**A good dashboard URL carries full context; a good default is verified when the URL carries no context.** In Grafana, `var-<name>=value` passes one value, repeated parameters pass multi-selects, and `:queryparam` builds clean links. Parent/child dependencies, Include All, Hidden, Custom all, and `skipUrlSync` all shape the final active state.

Always verify **URL → variable options/current selection → query interpolation → data frames → panel**, keeping **environment, service, cluster, time range, and permissions** aligned. When sharing incident links, never trust a populated chart until you confirm it reflects the right target and window. **Reproducing selections and proving filters** is the real definition of done.

## References

- [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): `var-*` parameters, multi-value, filters, and time range.
- [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variables in URLs, `skipUrlSync`, and variable types.
- [Grafana Docs — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, Include All, Custom all, Hidden, and saving selections.
- [Grafana Docs — Variable syntax](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/): `:queryparam`, `:regex`, `:raw`, and `:percentencode` formatters.
- [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): passing variables to targets, `${__all_variables}`, and combining formatters.
- [Grafana Docs — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Refresh, Multi-value/All, and regex selectors.
