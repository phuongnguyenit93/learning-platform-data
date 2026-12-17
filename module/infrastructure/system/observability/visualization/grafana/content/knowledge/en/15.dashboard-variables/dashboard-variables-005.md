# Distinguishing Variable Name, Display Label, and Query Value

On a Grafana dashboard, an on-call engineer sees the **"Environment"** dropdown, picks **"Production"**, yet Prometheus actually needs the filter `environment="prod"`. Confusing the UI text with the query value can leave panels empty or filter the wrong environment. A similar mistake happens when a metrics-to-logs link passes the display name "Checkout API" while Loki only has `service_name="checkout"`. This lesson separates these naming layers so dashboard variables remain both user-friendly and accurate in queries.

This lesson is part of the **Dashboard Variables** chapter in the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is the relationship between a **dashboard variable identifier**, **UI text**, and the **actual value used by queries**.

After this lesson, you can:

- Distinguish a variable's **Name** and **Label** from each option's **Text** and **Value**.
- Explain why `${env}` and `${env:text}` can yield different outputs.
- Create Custom variables with text/value pairs and Query variables with `__text`/`__value` when supported by the source.
- Use Values across PromQL, LogQL, TraceQL, and SQL with the right types, formatters, and label names.
- Verify multi-value, Include All, dependent variables, and default values.
- Pass variables via URLs using the **target variable's Name** and the proper Value.
- Inspect interpolated queries before concluding an empty panel means a service has no data.

## 1. Four Properties of One Dropdown

Suppose a dashboard has this variable:

| Property | Example | Role |
| --- | --- | --- |
| **Name** | `env` | Variable identifier referenced as `${env}` |
| **Label** | Environment | Selector title shown to the user |
| **Option Text** | Production | Option label displayed in the dropdown list |
| **Option Value** | `prod` | Code interpolated into queries |

When "Production" is selected, PromQL:

```promql
up{environment="${env}"}
```

should interpolate the Value into:

```promql
up{environment="prod"}
```

Meanwhile, `${env:text}` uses the string **Production** in titles or text fields supported by Grafana. Passing `Production` into a backend selector that only has `environment="prod"` causes the query to match nothing. **Name/Label belong to the variable definition; Text/Value belong to each option.**

```mermaid
flowchart LR
    N["Name: env"] --> Q["Variable reference"]
    L["Label: Environment"] --> UI["Dashboard control"]
    T["Text: Production"] --> UI
    V["Value: prod"] --> Q
    UI -. "Select option" .-> V
    Q --> I["Grafana interpolates"]
    I --> P["Prometheus: environment=prod"]
    V --> U["Link: var-env=prod"]
```

### Grafana's "Label" vs. Labels in Telemetry

| Layer | Example | Meaning |
| --- | --- | --- |
| Grafana variable Name | `app` | Variable identifier |
| Grafana variable Label | Service | Dropdown title |
| Option Text | Checkout API | Option display text |
| Option Value | `checkout` | Identifier value to filter |
| Prometheus label name | `service` | Time series attribute |
| Prometheus label value | `checkout` | Time series label value |
| Loki label name | `service_name` | Log stream attribute |
| Tempo resource attribute | `service.name` | Span/resource attribute |

Name `app` can filter Prometheus label `service` via `service="${app}"`. The two names do not have to match because they sit at different layers. Conversely, naming a variable `service` does not automatically map to the right label in Loki or Tempo.

## 2. Name: The Identifier Referenced in Queries and Links

If Name is `service`, you can reference `$service` or `${service}`. The braced form is clearer when embedded in strings or paired with formatters like `${service:regex}`.

**Rules for choosing Name:**

1. Do not put `$` in Name; Name is `service`, while `$service` is reference syntax.
2. Use stable, meaningful names: `environment`, `service`, `region`, `cluster`, `namespace`.
3. Avoid vague names like `id` or `value` on multi-variable dashboards.
4. Avoid colliding with built-in variables like `__from`, `__to`, `__range`, `__interval`, and `__rate_interval`.
5. When renaming Name, audit all panel queries, dashboard titles, dependent variables, data links, repeated panels, and URLs.
6. Keep Name consistent across dashboards that pass values automatically; if the target Name differs, map it explicitly.

If the target dashboard has Name `environment`, a link passes:

```text
?var-environment=prod
```

Changing Label from "Environment" to "Target Env" does not affect the link. However, renaming the target's Name to `env` without updating `var-environment` breaks selection transfer. **URLs use the target variable's Name, not its UI Label.**

Hidden variables can still participate in queries. If `environment` is hidden with Value `prod`, the dashboard still filters production; hiding a variable is not a security control. Query and tenant permissions must be enforced by Grafana and the data source/backend.

## 3. Label: Display Title of the Selector

Label should explain *which dimension the user is filtering*, and can be localized:

| Name | Clear Label |
| --- | --- |
| `environment` | Environment |
| `service` | Service |
| `region` | Deployment Region |
| `client` | Caller Service |
| `server` | Callee Service |
| `namespace` | Kubernetes Namespace |

Label is strictly for readability. Changing Label from "Service" to "Application" changes neither Option Value `checkout` nor Prometheus label `service`. Depending on the Grafana version, variable display modes may show Label + Value, Value only, or Hide; verify **Current selection** rather than relying solely on screen text.

## 4. Option Text and Option Value

Text and Value belong to individual choices, not two separate variables.

### 4.1. Custom Variable with `text:value` Pairs

In Grafana versions supporting key/value pairs in Custom variables:

```text
Production : prod, Staging : staging, Development : dev
```

| Text | Value |
| --- | --- |
| Production | `prod` |
| Staging | `staging` |
| Development | `dev` |

When `env` selects Staging: the dropdown shows "Staging"; `${env}` normally interpolates `staging`; `${env:text}` renders "Staging"; links pass Value via `var-env=staging`. Supported syntax varies by version, so always inspect the parsed options list after saving.

### 4.2. Query Variable with `__text` and `__value`

Some SQL Query variables support two special columns: `__text` (display text) and `__value` (underlying value):

```sql
SELECT
  display_name AS __text,
  telemetry_service_id AS __value
FROM service_catalog
WHERE enabled = TRUE
ORDER BY display_name;
```

| __text | __value |
| --- | --- |
| Checkout API | `checkout` |
| Inventory API | `inventory` |
| Payment Gateway | `payment` |

When variable `app` selects "Checkout API", queries filtering `service="checkout"` receive Value `checkout`, while `${app:text}` displays "Checkout API".

**Note:** `__text`/`__value` is not a universal contract across every plugin or variable type. Prometheus label-values variables usually have Text = Value unless a supported mapping mechanism is configured. Duplicate Text values across distinct Values also cause confusion; include cluster/environment in display text to disambiguate.

### 4.3. When Text Equals Value

An option `checkout` with Text = Value is completely valid. In single-select mode, `${app}` and `${app:text}` show the same string, yet they still carry **different meanings**. To test the difference, create Text "Checkout API" with Value `checkout` instead of testing identical strings.

## 5. Formatters and Variable Interpolation

Grafana interpolates variables per data source rules, formatter, and context. Common formatters include:

| Expression | Meaning | Intended use |
| --- | --- | --- |
| `$app` or `${app}` | Value using default formatter | Standard queries |
| `${app:text}` | Option Text | Panel titles and display descriptions |
| `${app:regex}` | Value formatted/escaped for regex | Regex matchers and multi-value |
| `${app:csv}` | Values as a CSV list | Grammars expecting comma-separated lists |
| `${app:sqlstring}` | Quoted/escaped SQL string literals | Compatible SQL data sources |
| `${app:raw}` | Little or no standard formatting | Only with tightly controlled, tested values |

For multi-value selections, `:text` may produce a human-readable list of display names—**not** a PromQL-ready list of IDs. Supported formatters differ by version and plugin; use Query Inspector or interpolated query preview instead of guessing.

### Example: Text Used Incorrectly in PromQL

Suppose variable `app` has Text "Checkout API" and Value `checkout`.

Correct query when the backend has `service="checkout"`:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="${app}"
    }[$__rate_interval]
  )
)
```

Semantically wrong query:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="${app:text}"
    }[$__rate_interval]
  )
)
```

The second query searches for `service="Checkout API"` and matches zero series. **Zero series** does not prove traffic is 0; inspect the post-interpolation query.

## 6. Prometheus: Single, Multi-Value, and All

Example lab metric `http_requests_total` has labels `service`, `environment`, and `status`. Metric and label names must be verified in your live environment.

### 6.1. Single Selection

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="${app}",
      environment="${env}"
    }[$__rate_interval]
  )
)
```

When only one Value is selected, `=` works cleanly if interpolation and escaping are right. `$__rate_interval` is a built-in time variable for Prometheus, not a service dropdown.

### 6.2. Multi-Value

When selecting both `checkout` and `payment`, use `=~` with the regex formatter:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${app:regex}",
      environment=~"${env:regex}"
    }[$__rate_interval]
  )
)
```

`:regex` formats Values for regex matching, including escaping special characters. If Value is `payment.v2`, the dot must not inadvertently act as a wildcard. Inspect the interpolated query to confirm it matches only the chosen Values.

### 6.3. Include All

All can expand to all currently loaded Values of the variable or a **Custom all value** defined by the author. These two are not always identical:

- All based on loaded options may miss newly added services not yet in the list.
- All with custom value `.*` can match more broadly than the loaded options.
- All without environment/tenant constraints in the query can widen scope unexpectedly.

All **is not an authorization control**. Production and tenant boundaries must be enforced at the backend/permissions layer, not solely in UI variables.

### 6.4. Dependent Variables

Query variable `app` can fetch options filtered by `env`'s selected Value. When switching Production → Staging, `app` options may refresh, and `checkout` might become invalid in the new environment. Verify refresh timing, current value, and interpolated query; an empty query caused by a stale selection does not prove the service is offline.

## 7. Loki and Tempo: Same Value, Different Attribute Names

One `app` variable can drive metrics, logs, and traces panels, yet each backend uses **its own field/label names**. Changing a dropdown's Label never makes Grafana translate backend field names automatically.

### 7.1. LogQL Uses Loki Labels

Suppose Prometheus uses `service="checkout"` while Loki uses `service_name="checkout"`. With multi-value `app`, illustrative LogQL is:

```logql
{service_name=~"${app:regex}", environment=~"${env:regex}"} |= "timeout"
```

This finds log lines containing `timeout` across matching stream labels. If Loki actually uses `app` or `service`, adjust the selector to Loki's schema; **a Grafana variable's Name does not force the backend to use that same label name**.

To count log lines containing `timeout` over 5-minute windows:

```logql
sum(
  count_over_time(
    {service_name=~"${app:regex}", environment=~"${env:regex}"}
      |= "timeout" [5m]
  )
)
```

The output is the number of **matching log lines**, not total failed HTTP requests unless a strict 1:1 logging convention holds. When no streams match, check labels, time range, ingestion, and permissions before concluding zero errors occurred.

### 7.2. TraceQL Uses Resource Attributes

In Tempo with TraceQL support, an illustrative query for **one** selected service is:

```traceql
{ resource.service.name = "${app}" }
```

If `app`'s Value is `checkout` and the resource attribute is also `checkout`, this finds matching spans. However, tracing might use `checkout-api` while Prometheus uses `checkout`; that requires explicit **data source mapping**. Text "Checkout API" is UI-only and does not translate itself into per-backend IDs.

For multi-value selections, never drop a Prometheus regex expression into TraceQL's `=` operator without checking version syntax. Use operators and formats supported by TraceQL and verify the interpolated query. Empty trace searches can also stem from sampling, retention, or missing instrumentation rather than variable issues.

### 7.3. Cross-Source Identity Contract Table

| Location | Attribute | Expected value |
| --- | --- | --- |
| Grafana | Name `app`, Label "Service" | Text "Checkout API", Value `checkout` |
| Prometheus | `service` | `checkout` |
| Loki | `service_name` | `checkout` |
| Tempo | `resource.service.name` | `checkout` |

This table depicts a system with **standardized service naming**. If your backends actually use different IDs, build a mapping table or normalize telemetry at instrumentation/collector level rather than expecting one variable to morph across sources.

## 8. SQL: `__value` Can Be a String, Number, or Identifier

With a SQL Query variable, an option having Text "Checkout API" and Value `checkout` can be used inside panel SQL. Example for a SQL source supporting `:sqlstring` and time-filter macros:

```sql
SELECT
  event_time,
  duration_ms,
  status
FROM request_events
WHERE service_slug = ${app:sqlstring}
  AND $__timeFilter(event_time)
ORDER BY event_time DESC;
```

`${app:sqlstring}` formats Value as a string literal per SQL formatter rules, while `$__timeFilter` is the data source's time macro. Table `request_events` and its columns are illustrative.

**Points to verify:**

- If `__value` is an integer or UUID, choose syntax and formatting matching the column type rather than blindly quoting or casting numbers to strings.
- If multi-value is enabled, single-value `=` must typically become `IN (...)` with proper formatting and escaping; inspect generated SQL.
- Never use `:raw` on user-supplied values to splice arbitrary SQL—especially table/column names or `WHERE` clauses.
- Variables are not authorization: the SQL backend must enforce permissions and tenant isolation.
- Never put tokens, personal data, or secret codes into option Values passed through dashboard URLs.

### Value Should Be More Stable Than Text

Service display names or customer names may change for branding or business reasons while `service_id` stays constant. For long-lived reports, keeping stable IDs in Value and friendly names in Text prevents old links from breaking on label renames. Conversely, **changing an actual Value** breaks the data contract and requires re-testing every panel and link.

## 9. Using Text in Titles, Value in Queries

Suppose:

```text
Name: app
Label: Service
Selected Text: Checkout API
Selected Value: checkout
```

Where variable interpolation is supported:

```text
Panel title: HTTP 5xx for ${app:text}
Expected display: HTTP 5xx for Checkout API

Query selector: service="${app}"
Expected interpolated query: service="checkout"
```

Note that this is **Grafana interpolation syntax**: title formatters work only in supported fields and versions, and plugins may vary. Verify in live previews and Query Inspector.

### Why Not Filter the Backend Using Text?

Display Text can change due to translation or rebranding ("Checkout API" → "Order Service"), while telemetry key `checkout` stays fixed. If queries filter by Text, a UI copy edit breaks data retrieval. Conversely, if the backend key changes to `checkout-api`, you must deliberately update Values and mappings.

## 10. Data Links and Dashboard URLs: Use the Target's Name

Data links let an on-call click a service on an overview dashboard to open a detail dashboard, Explore logs, or traces. To preserve scope, the link must pass the **filterable Value**, the **target variable's Name**, the time range, and the data source.

### 10.1. URL Structure Example

Suppose the target dashboard uses variable Names `service` and `environment`, while the source uses `app` and `env`. Conceptual URL:

```text
https://grafana.example.test/d/checkout-detail/example
  ?var-service=checkout
  &var-environment=prod
  &from=<epoch-milliseconds>
  &to=<epoch-milliseconds>
```

This is a **structural example**, not a literal URL—do not include line breaks or placeholders. Generate and test links with Grafana's Share dialog or data link editor. URL parameter `var-service` targets the **variable Name on the target dashboard**, not the UI Label "Service" and not the source Name `app`.

| Source variable | Target variable | Parameter to pass |
| --- | --- | --- |
| Name `app`, Value `checkout` | Name `app` | `var-app=checkout` |
| Name `app`, Value `checkout` | Name `service` | `var-service=checkout` |
| Name `env`, Text Production, Value `prod` | Name `environment` | `var-environment=prod` |
| Name `region`, Value `ap-southeast-1` | Name `region` | `var-region=ap-southeast-1` |

If the target dashboard expects Value `checkout-api` instead of `checkout`, fixing the parameter Name is not enough—you also need a **Value mapping**. Passing `:text` in the URL can break filtering even though the recipient sees a friendly name.

### 10.2. Passing Multiple Selections

For multi-value variables, Grafana dashboard URLs typically support **repeating `var-<Name>`** parameters. Conceptual example:

```text
?var-service=checkout&var-service=payment
```

Verify loading behavior and encoding on the target dashboard version. Never turn a list of Text options into a comma- or plus-separated single value unless the target explicitly supports it.

### 10.3. Preserving Time and Permissions

When jumping from a Time series to Explore or another dashboard, preserve:

- Absolute From–To for past incidents, along with timezone.
- Accurate Values for service/environment/region/cluster/route.
- Target data source UID or backend/tenant.
- Query and calculation window if reproducing rate/latency levels.
- Recipient permissions; links never grant access.

Avoid putting secrets in URLs since browser history, proxy logs, and tickets capture links. A link that loads cleanly does not prove the post-interpolation query kept the intended filters.

## 11. Multi-Value, All, and Dependent Options: Subtle Pitfalls

Suppose variable `app` has options:

| Text | Value |
| --- | --- |
| Checkout API | `checkout` |
| Inventory API | `inventory` |
| Payment Gateway | `payment` |

When Checkout API and Payment Gateway are selected, `${app:text}` formats **two display names** for prose—not a Prometheus label value. Query:

```promql
http_requests_total{service="${app:text}"}
```

will match nothing. Replace with a regex matcher using Values:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${app:regex}"
    }[$__rate_interval]
  )
)
```

For All, check whether Values expand from loaded options or a custom regex value; if custom All is used while another filter is broad, queries can return thousands of series. Enforce environment/tenant boundaries on the backend and manage cardinality.

### Dependency `env → app`

Query variable `app` can reference `env`'s Value to list only services in the chosen environment. When switching `env`, verify refresh, default selection, and stale invalid options; the same Text "Checkout API" across two environments does not necessarily represent the same ID.

### Display Variables vs. Ad Hoc Filters

**Ad hoc filters** provide dynamic field/label filtering supported by certain data sources. They differ from standard variables having Name, Label, and option Text/Value. When a query returns fewer series than expected, inspect **active ad hoc filters** and hidden variables—not just visible dropdowns.

## 12. Changing Name, Label, Text, and Value Has Different Effects

| Change | Primary impact | What to verify |
| --- | --- | --- |
| Name `app` → `service` | Breaks old query references and `var-app` | Queries, titles, links, dependent variables |
| Label "Service" → "Application" | Changes UI heading only | Do users still understand the filter? |
| Text "Checkout API" → "Ordering" | Changes dropdown and `:text` | Titles, descriptions, links misusing Text |
| Value `checkout` → `checkout-api` | Changes filtered dataset | Backend labels, data links, defaults |
| Custom → Query variable | Changes how options load and refresh | Text/Value, sort, query, source permissions |
| Enable Multi-value/All | Changes query syntax and scope | Regex/list formatters, series count, limits |
| Change data source UID | Options and permissions may differ | Query variables and panels after provisioning |

### With Provisioning

A clean dashboard JSON import does not prove variables work properly. After promoting from lab to production or upgrading Grafana, verify Name, Label, variable type, option Text/Value, current selection, Query variable data source, target link Names, and post-interpolation queries. Never store tokens or sensitive Values in dashboard JSON for convenience.

## 13. Diagnosing When the Dropdown Reads Right Yet the Query Fails

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Select Production, query returns zero series | Query uses `${env:text}` instead of `${env}`; backend has `prod` | Inspect interpolated selector |
| Changed Label yet selector stayed the same | Label is UI-only | Check Value and Name |
| Select multiple services, query returns empty | Used `=` with list or wrong formatter | Use `=~"${app:regex}"` where appropriate |
| All returns too many series | Broad Custom All regex or large options list | Check Values and backend scope |
| SQL Query variable shows IDs instead of names | `__text`/`__value` not returned/parsed properly | Inspect rows and plugin support |
| Two options look identical | Text lacks disambiguation | Include environment/cluster in Text |
| Loki empty while metrics have data | Loki uses `service_name` or different IDs | Verify real label names and Values |
| TraceQL empty | Different attribute, sampling, retention, or time range | Inspect TraceQL and source data |
| Link to target dashboard drops filter | `var-app` mismatches target Name `service` | Pass `var-service` with proper Value |
| Link keeps display name but wrong entity | Passed Text instead of Value | Compare URL and target selection |
| Changing environment leaves `app` on old value | Dependent variable failed to refresh / invalid Value | Check refresh and selected option |
| Panel blank despite valid query syntax | Wrong time range, data source, permissions, or ingestion | Check Explore / Query Inspector |

### Verification Checklist

1. Open variable settings and record **Name, Label, Type, current Text, current Value**.
2. Check the raw query: which **label/field name** and ID schema does the backend expect?
3. Inspect the **post-interpolation** query to see actual Values, formatters, and escaping.
4. Test the selector with a literal Value in Explore to rule out variable bugs.
5. Test single option, multi-value, and All separately; check series counts.
6. Open the target link and check Name/Value/time range/data source UID.
7. If no data appears, check backend errors, permissions, retention, targets, and ingestion—**never force empty results to 0**.

## 14. Investigation Case: Passing the Wrong Value from "Checkout API" to Loki

**Scenario:** a metrics dashboard defines:

```text
Name: app
Label: Service
Text: Checkout API
Value: checkout
```

The Prometheus panel filters `service="${app}"` and shows data. When adding a link to the logs dashboard, the author uses Text and builds:

```text
?var-service=Checkout%20API
```

Meanwhile, the target Loki dashboard defines Name `service` with valid Value `checkout`. The link either fails to select the option or queries `service_name="Checkout API"`, returning empty. An on-call quickly concludes "checkout has no error logs," when all they actually observed was **a broken filter parameter**.

**Resolution:**

1. Confirm source Name is `app` and target Name is `service`.
2. Confirm canonical filter Value is `checkout`, while Text is UI-only.
3. Fix the link to pass `var-service=checkout`.
4. Verify target LogQL filters `service_name="checkout"` with matching environment and time range.
5. Test the link from another selection (e.g., Inventory API → `inventory`) to confirm generality.
6. Record the interpolated query and output; do not assume full log coverage merely because data now appears.

| Choice | Source Text | Source Value | Target Name | Target Value |
| --- | --- | --- | --- | --- |
| Checkout | Checkout API | `checkout` | `service` | `checkout` |
| Inventory | Inventory API | `inventory` | `service` | `inventory` |
| Production | Production | `prod` | `environment` | `prod` |

## 15. Lab Exercise: Verifying the Four Properties

### Preparation

Use a lab Grafana with Prometheus. Extend to Loki/Tempo and SQL if available; otherwise use Custom variables and mark unverified backend sections clearly. Never modify production systems.

### Part A — Configuring Options

1. Create Custom variable Name `env`, Label "Environment", with Text/Value pairs **Production/`prod`** and **Staging/`staging`**.
2. Create variable Name `app`, Label "Service", with **Checkout API/`checkout`** and **Inventory API/`inventory`**.
3. Record Name, Label, Selected Text, and Selected Value when Production/Checkout API are selected.
4. Compare `${app}` vs. `${app:text}` in an interpolation-capable field; record observed values.
5. Change Label while keeping Name/Value fixed; explain why the query stays unchanged.

### Part B — Prometheus

6. In Explore, inspect available metrics/labels such as `service` and `environment`.
7. Build a panel filtering `service="${app}"`, `environment="${env}"`; inspect the interpolated query.
8. Temporarily try `${app:text}` instead of `${app}` in the lab and explain the outcome; restore the proper query.
9. Enable multi-value on `app`, try `service=~"${app:regex}"`, and verify the exact service subset.
10. Try All if appropriate; record the expanded query, series count, and whether `environment` stays scoped.

### Part C — Links and Multiple Sources

11. Create a target dashboard with variable Name `service` instead of `app`.
12. Create a data link from the source passing `var-service=checkout` (or the equivalent Grafana dynamic Value); verify the target selects the right option.
13. Check From/To, data source UID, and environment on the link.
14. For Loki (if available), query using the right `service_name` label and Value `checkout`.
15. For Tempo (if available), test TraceQL with a selected service and real resource attribute.
16. For SQL lab (if available), create a Query variable returning `__text`/`__value` and verify picking by display name while filtering by ID.

### Part D — Edge Cases

17. Test a Value containing a dot or regex character; inspect the `:regex` formatter.
18. Make `app` dependent on `env`; switch environments and check whether the current option remains valid.
19. Rename a variable's Name in the lab copy and observe which links and queries need updating.
20. Mark results PASS, FAIL, and NOT_VERIFIED—never assume an empty query means zero traffic.

### Result Sheet

| Verification item | Record |
| --- | --- |
| Grafana version, data source UID | … |
| Variable Name, Label | … |
| Selected Option Text and Value | … |
| Pre/post-interpolation query | … |
| `${var}` vs `${var:text}` | … |
| Multi-value and All | … |
| Backend label name and Value | … |
| Does link use `var-<Target Name>` properly? | … |
| Are time range and permissions preserved? | … |
| Error cases and root causes | … |
| Status | PASS / FAIL / NOT_VERIFIED |

**Completion criteria:** learners distinguish Name, Label, Text, and Value across configuration and interpolated queries; choosing "Checkout API" filters `checkout`; multi-value/All do not expand beyond intent; links to dashboards use the right target Name and Value.

## 16. Self-Check Questions

**1. Variable Name `env`, Label "Environment", Text "Production", Value `prod`. What does `${env}` usually resolve to in a query?**  
Value `prod` under standard formatting. Label and Text serve the UI.

**2. How do you show "Production" in a title instead of `prod`?**  
Use `${env:text}` in fields where Grafana supports Text interpolation.

**3. Variable Name `app`, Prometheus label name `service`. Is this wrong?**  
No. `service="${app}"` uses variable `app` to filter label `service`.

**4. Why does multi-service selection usually use `=~"${app:regex}"`?**  
A regex matcher expresses multiple Values, and the formatter escapes regex characters.

**5. Do `__text` and `__value` work for every variable type?**  
No. This mechanism belongs to specific Query variables/data sources, notably SQL.

**6. Source dashboard calls the variable `app`, target calls it `service`. Should the URL pass `var-app` or `var-service`?**  
`var-service`, because URLs target the destination variable's Name.

**7. Does changing Label "Service" to "Application" change Value `checkout` to `checkout-api`?**  
No. Changing Label affects only UI text, never Value.

**8. Why does All not always mean "every production service"?**  
All depends on loaded options/custom values and query filters; verify environment scope and permissions.

**9. Loki returns no logs for Checkout API. Can you conclude there are no errors?**  
No. First check Value, Loki label name, time range, permissions, ingestion, and retention.

**10. Does using `:raw` with SQL replace backend access control?**  
No. Proper formatters plus backend query/tenant permissions are required instead of relying on variables.

## Takeaway

**Name identifies which variable is referenced; Label names the control; Text is an option's display string; Value is the identifier used by queries.** These differ from label names/values in Prometheus or Loki and resource attributes in Tempo. Choose stable Names, clear Labels, unambiguous Text, and schema-matched Values; pick the right formatters for multi-value, All, and SQL. When sharing dashboards, pass **the right Value to the target variable's Name**, preserve the time range, and inspect interpolated queries. A polished dropdown is only useful when the backend filters the right data.
