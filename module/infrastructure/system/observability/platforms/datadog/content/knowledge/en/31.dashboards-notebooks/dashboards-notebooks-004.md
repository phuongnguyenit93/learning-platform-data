# Using Template Variables and Shared Filters

A single dashboard can serve multiple environments, services, and deployment regions if its widgets share a consistent filtering context. An on-call engineer selects `prod → checkout → hcm`, then inspects metrics, logs, and related changes without editing every query.

What matters is that **the data scope must actually change with the selection**. A working dropdown that applies to only part of the widgets can produce wrong conclusions: the request chart switched to Checkout, logs still show Catalog, and the error-rate denominator still counts the whole system.

This lesson uses a demo operations dashboard to design variables, bind them into queries, handle multiple data sources, and verify shared filters. Metric names, services, regions, and numbers are learning data, not built-in Datadog defaults.

## 1. Template Variables Are Parameters of a Data View

In Datadog, template variables dynamically filter or group widgets. A variable has a name, an associated tag/attribute, and a default value; it must be bound to the appropriate widgets. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

A mental model:

```mermaid
flowchart TD
    S["Viewer selects env, service, region"]
    V["Template variable values"]
    M["Query metrics"]
    L["Query logs"]
    E["Query events"]
    D["Dashboard in selected scope"]

    S --> V
    V --> M
    V --> L
    V --> E
    M --> D
    L --> D
    E --> D
```

Variables do not alter underlying data, add missing tags to records, or normalize environment names on their own. They provide parameters for queries to select a dataset.

For example, selecting `prod` does not turn a log with value `production` into `prod`. Selecting service `checkout` does not automatically turn frontend service `checkout-web` into the same identifier.

A shared dashboard requires two parts:

1. Variables representing the right operational concepts.
2. How each widget translates that selection into conditions suited to its data source.

## 2. Distinguish Variable Name, Key, and Value

Suppose you create a variable:

```text
Variable name:  environment
Tag key:        env
Selected value: prod
```

Three distinct components:

| Component | Example | Role |
| --- | --- | --- |
| Variable name | `environment` | Reference name inside the dashboard |
| Tag/attribute key | `env` | Data field being selected |
| Value | `prod` | Value the viewer wants to filter |

Because the name and key need not be identical, never infer queries purely from display labels.

With a variable named `environment` bound to tag `env`, a metric query can reference:

```text
sum:demo.http.requests{$environment}.as_count()
```

When prod is selected, the intended filter is `env:prod`.

Datadog provides syntax to reference variables in queries and value-only parts such as `$environment.value`; text widgets can also render key/value using supported syntax. [Using template variables](https://docs.datadoghq.com/dashboards/template_variables/#widgets).

A reading table for the example:

```text
$environment        -> env:prod context
$environment.key    -> env, where key reference is supported
$environment.value  -> prod
```

Do not put `env:prod` into a slot expecting only `prod`, as that can produce broken conditions like `env:env:prod`.

## 3. Prepare a Tag Contract Before Sharing Filters

A minimal variable set:

| Variable name | Data key | Meaning | Sample article default |
| --- | --- | --- | --- |
| `environment` | `env` | Deployment environment | `prod` |
| `svc` | `service` | Backend service | `checkout` |
| `region` | `region` | Backend deployment region | `*` |

The name `svc` is used deliberately to show that a variable name can differ from the key `service`.

### 3.1. Same Key Name Does Not Guarantee Same Meaning

For example, `region` can mean:

- Backend hosting region.
- Cloud region of a resource.
- Geographic location of end users.
- Business region in application data.

If a dashboard filters backend hosting regions, do not apply it to user-location fields just because both happen to be named "region."

Similarly, frontend services and API services may have separate identifiers. A dropdown needs an explicit contract specifying what kind of service is being selected.

### 3.2. Keep Values Consistent

The following pairs are not automatically equivalent:

```text
prod          and production
checkout      and checkout-api
hcm           and ap-southeast-example
team-commerce and Commerce Team
```

To filter the same concept across multiple sources, you can:

- Standardize telemetry onto consistent names/values.
- Keep explicit mappings at each widget or source.
- Split variables when two concepts are genuinely different.
- Clearly note that a data section uses its own scope.

Do not solve every mismatch with broad wildcards, as that can pull in unrelated data.

## 4. Sample Dataset to Verify Filters

Suppose metrics count requests and failures within the same window:

| env | service | region | Requests | Failures |
| --- | --- | --- | --- | --- |
| prod | checkout | hcm | 1,000 | 20 |
| prod | checkout | hanoi | 500 | 5 |
| prod | catalog | hcm | 2,000 | 2 |
| staging | checkout | hcm | 100 | 0 |

Regions `hcm` and `hanoi` are hypothetical application labels for this lesson.

Expected results:

| Selection | Expected requests | Expected failures | Rate |
| --- | --- | --- | --- |
| prod, checkout, all regions | 1,500 | 25 | approx. 1.667% |
| prod, checkout, hcm | 1,000 | 20 | 2% |
| prod, checkout, hanoi | 500 | 5 | 1% |
| staging, checkout, hcm | 100 | 0 | 0% per sample data |
| prod, catalog, hcm | 2,000 | 2 | 0.1% |
| prod, checkout or catalog, hcm | 3,000 | 22 | approx. 0.733% |

This table lets you verify scopes by hand calculation. If the dashboard does not return matching numbers, re-read the queries, aggregations, and source data.

In real systems, error log counts do not necessarily equal failed request counts. One request may emit multiple logs or emit none. Only rely on count relationships like the table above if your telemetry source actually enforces that contract.

## 5. Create Variables and Apply to the Right Widgets

Learning workflow:

1. Open a dashboard you have permission to edit.
2. Select Add Variable.
3. Choose tag `env` and name it `environment`.
4. Pick an appropriate default.
5. Select the target widgets to apply to.
6. Save and check the preview.
7. Repeat for `svc` and `region`.

Creating a variable only sets up the control. You must inspect each widget to verify it actually references the variable.

An application matrix for the sample lesson:

| Widget | environment | svc | region | Notes |
| --- | --- | --- | --- | --- |
| Request count | Yes | Yes | Yes | Same scope as failures |
| Failure count | Yes | Yes | Yes | Do not hardcode service |
| Failure rate | Yes | Yes | Yes | Both numerator and denominator |
| Latency p95 | Yes | Yes | Yes | Same backend definition |
| Standard error logs | Yes | Yes | Yes | Matching standard tags |
| Legacy error logs | Field mapping | Yes | Field mapping | Check schema |
| Deployment events | Yes | Yes | When tagged | Do not filter by region if events lack that meaning |
| Shared cluster capacity | Possible | Not directly | By cluster | Note shared scope explicitly |

This matrix is part of the design. It makes exceptions visible instead of pretending every panel always filters identically.

### 5.1. Verify with Controlled Changes

First select `prod → checkout → hcm`, then change only service to `catalog`.

If the request widget switches from 1,000 to 2,000 while the failure widget stays at 20, the failure query may still hardcode `service:checkout` or lack the variable binding.

If both counts are right yet the rate is wrong, the formula may be referencing a different query or using an unsuitable time aggregation.

Changing one variable at a time isolates causes. Changing all variables at once shows different outputs, making it hard to tell which binding failed.

## 6. Apply to Metric Queries

Suppose we have:

```text
demo.http.requests   COUNT
demo.http.failures   COUNT
demo.http.duration   DISTRIBUTION in seconds
```

Sample queries:

```text
A = sum:demo.http.requests{$environment,$svc,$region}.as_count()

B = sum:demo.http.failures{$environment,$svc,$region}.as_count()

C = p95:demo.http.duration{$environment,$svc,$region}
```

Metric names are fabricated for this lesson. The duration query requires a distribution source with percentile support enabled.

The Datadog graph editor allows choosing template variables in filter clauses. Inspect filter, space aggregation, time aggregation, and functions when verifying results. [Dashboard querying](https://docs.datadoghq.com/dashboards/querying/).

### 6.1. Keep Scopes Identical for Ratios

Definition:

```text
Failure rate = 100 × failures / requests
```

In a window-aggregating widget, divide total failures by total requests from the exact same population. Do not average per-bucket percentages if the question asks for the whole-window rate.

With `prod → checkout → hcm`:

```text
Correct: 100 × 20 / 1000 = 2%
```

If the numerator filters Checkout while the denominator remains all of prod:

```text
Wrong scope:
100 × 20 / (1000 + 500 + 2000)
≈ 0.571%
```

If the denominator filters hcm while the numerator keeps all Checkout regions:

```text
Wrong scope:
100 × 25 / 1000 = 2.5%
```

All these formulas execute and return plausible-looking numbers. Therefore, a widget showing no syntax error does not prove correctness.

### 6.2. Fixed Filters Combined with Variables

Common buggy query:

```text
sum:demo.http.requests{env:prod,$environment,$svc,$region}.as_count()
```

If environment = staging is selected, the query intent can become the intersection of prod and staging. An empty result does not prove staging has no traffic.

A fixed filter can still be valid if a dashboard is intentionally dedicated to prod. In that case, do not include an environment variable that misleads viewers into thinking they can switch the whole page to staging.

Decide explicitly:

```text
Fixed-environment dashboard:
  document env clearly and omit misleading controls.

Multi-environment dashboard:
  remove or explain conflicting fixed conditions.
```

### 6.3. Group By Differs from Filter

Example:

```text
sum:demo.http.requests{$environment,$svc,$region} by {region}.as_count()
```

Filters select data; `group by` splits selected data into groups for display. Selecting two regions and grouping by region differs from summing both regions into one single number.

Datadog has a variable type for grouping, selected in a widget's `by` clause when supported. Do not treat a group-by variable as if it were a filter condition.

If letting users switch breakdown dimensions such as region or version, inspect both numerator/denominator queries and column names. Switching group dimensions can dramatically increase series count.

## 7. Apply to Logs, APM, and RUM

### 7.1. Same Concept, Query According to Exact Schema

Suppose standard logs carry these tags:

```text
env:prod
service:checkout
region:hcm
status:error
```

With the lesson's single selection, the equivalent condition needed is:

```text
env:prod service:checkout region:hcm status:error
```

Select variables in the editor and inspect the generated query. Do not mechanically prepend `@` to every field: in log search, reserved attributes like `service` and `status` do not take that prefix, whereas custom attributes have their own reference syntax. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

### 7.2. Legacy Logs Use Different Fields

Suppose a legacy log source has:

```text
service:checkout
@deployment.environment:prod
@cloud.region:hcm
status:error
```

With a single selection, you can map the variable's value portion onto the target field:

```text
service:$svc.value
@deployment.environment:$environment.value
@cloud.region:$region.value
status:error
```

When rendered for the sample selection, the query must select `checkout`, `prod`, and `hcm` accurately.

This is **key** mapping, not **value** semantic translation. If legacy logs store `production`, passing `prod` still fails to match. You must normalize values or design corresponding value mappings.

When multi-select is enabled, check the expression generated by the engine for each source; do not assume comma-joining multiple values in a string holds the same meaning everywhere.

### 7.3. APM Must Match Service Scope

An APM widget may use aggregated metrics or indexed spans. The service variable must target the exact field that source uses.

Selecting the Checkout backend service does not automatically filter other dependencies into Checkout. You may need to keep dependency services distinct or use caller/callee context matching the question.

If a widget needs to show all of Checkout's dependencies, label it explicitly as "dependencies within Checkout scope" rather than blindly appending `service:checkout` everywhere and hiding what needs observing.

### 7.4. RUM Concepts Differ from Backend

A RUM service might be `checkout-web`, while the backend is `checkout`. End-user geographic fields do not equal backend deployment regions.

A clean design might use:

| Variable/field | Role |
| --- | --- |
| `svc` | Backend service |
| `frontend_app` or separate variable | Browser-side application |
| `region` | Backend region |
| `user_country` | User location if needed |

Do not force one "region" variable to serve both meanings. To link frontend and backend, use valid data relationships and correlation capabilities rather than simple string substitution.

RUM queries also depend on the selected event type, such as session, view, resource, or error. A filter returning results in one event type does not guarantee the same figures in another. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

## 8. Understand Multi-Select Through Set Logic

In current API configuration, a list of multiple default/preset values inside one variable combines via OR. Distinguish this from intersection across different conditions. [Dashboard API: template variables](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/).

Intent of the example:

```text
environment ∈ {prod, staging}
AND service ∈ {checkout, catalog}
AND region = hcm
```

A logically equivalent metric expression:

```text
sum:demo.http.requests{
  env IN (prod,staging)
  AND service IN (checkout,catalog)
  AND region:hcm
}.as_count()
```

Enter it in single-line syntax suitable for the editor. Metric Boolean filtering supports AND, OR, IN, and corresponding grouping. [Advanced metric filtering](https://docs.datadoghq.com/metrics/advanced-filtering/).

### 8.1. OR Within One Variable

Selecting Checkout or Catalog service in prod/hcm:

```text
Requests = 1000 + 2000 = 3000
Failures = 20 + 2 = 22
```

### 8.2. AND Across Dimensions

Selecting env prod and service Checkout does not mean all of prod plus all of Checkout. It selects the intersection of both conditions.

A query equivalent to "prod OR Checkout" pulls in other services in prod and Checkout in staging. That answers a different question.

### 8.3. Do Not Hand-Hack Engine Syntax via String Concatenation

Values containing spaces, colons, or multiple selections must be handled by the source's query language. Use the editor and supported variable substitution mechanisms, then verify the output.

Do not reuse one raw Boolean string across metrics, logs, and URLs without checking each destination's syntax.

If a fixed exclusion filter is needed, keep it as a clearly named condition in the design. Dropdown variables are not the only tool governing query scope.

## 9. Wildcards and Missing Values

### 9.1. Selecting All Is a Real Scope Change

`*` can expand from one service to many, or from prod to multiple environments. An increased total does not necessarily mean Checkout traffic surged; the viewer may have just widened a filter.

Display the active scope at the top of the dashboard or in a note:

```text
Environment: $environment
Service: $svc
Region: $region
```

Test how text widgets render for single selections, multi-selects, and wildcards. Never leave static text saying "prod Checkout" when filters have changed.

### 9.2. Wildcards Belong Only Where Supported

Do not manually append `*` after a variable name like `$svc*` expecting dynamic pattern matching. Variable substitution behavior has context limits; use patterns only in supported value/query fields and check preview.

Broad wildcards like `*check*` can match Checkout, Checkout worker, a test service, and similar names. If targeting one exact service, pick the exact value.

### 9.3. Missing Tags Differ from Wildcard Values

A record lacking `region` is not automatically assigned a region when `*` is selected. Check whether the actual query includes records missing the key rather than inferring from an "all" label.

If part of telemetry lacks a service tag, dropdowns cannot fix coverage. Inspect instrumentation/pipelines and design an "unknown" bucket or appropriate coverage check.

Do not turn "no records after filtering" into "zero errors." It can mean:

```text
No traffic in scope
No data retained
Wrong key or value
Insufficient data permissions
Conflicting queries
Telemetry missing tags
```

## 10. Defaults, Available Values, and Suggested Lists

Defaults open dashboards at a useful starting perspective. Available Values reduce selection noise, but they are not an authorization mechanism.

For the sample lesson:

```text
environment:
  default prod
  common values prod, staging

svc:
  default checkout
  common values checkout, catalog

region:
  default *
  common values hcm, hanoi
```

Do not default every dimension to `*` if users mainly operate one production service. Conversely, platform-wide dashboards may need wider defaults.

### 10.1. Why Don't Old Services Show Up in the Dropdown?

Value lists are derived from widget sources and relevant data windows. Current documentation notes that metrics/cloud cost use recent data within 48 hours to populate values, while other sources follow the dashboard timeframe. [Template variable values](https://docs.datadoghq.com/dashboards/template_variables/#template-variable-values).

Thus, a service that stopped emitting recently may not appear as expected in suggestions even when investigating historical data.

When encountering that:

1. Check the source widget being used.
2. Check timeframe and retention.
3. Check actual metrics/tags or facets.
4. Review default/available values settings and ability to select the needed value.
5. Cross-check direct queries against the historical window.

Do not rush to change system-wide tags merely because a value is absent from dropdown suggestions.

### 10.2. Associated Values Are Not Semantic Mappings

Associated values may be prioritized in selectors once another variable is chosen. This assists data discovery.

It does not prove every other combination is invalid, nor does it turn `checkout` into `checkout-web`. Naming contracts and data relationships still require explicit governance.

## 11. Saved Views and Current Viewer State

A saved view lets users reopen frequently used selections:

```text
Checkout prod — all regions
Checkout prod — HCM
Checkout staging — HCM
Catalog prod — HCM
```

Name views after their real scope. Do not name a view "Production" if it still includes staging.

Per Datadog, changing selections does not auto-save to a view; you must save selections or save changes. The default view is determined by variable defaults. [Saved Views](https://docs.datadoghq.com/dashboards/template_variables/#saved-views).

### 11.1. Separate Four Types of State

| State | Meaning |
| --- | --- |
| Configured default | Default opening point of the dashboard |
| Saved view | Saved set of values for reuse |
| Current selection | Scope the viewer is actively using |
| Shared URL | May carry filter/time values from when it was copied |

Changing a dropdown to investigate one region does not mean you modified the default for everyone. Conversely, saving a view/default can open future sessions for others in a different scope than before.

Keep configuration edits deliberate, especially on dashboards used during on-call shifts.

### 11.2. Views Are Not Data Snapshots

Saved views mainly preserve selections. Do not assume they freeze underlying data, timeframes, queries, or all dashboard settings forever.

When recording incident evidence, preserve fixed timeframes, timezones, and required queries/definitions per your team's workflow.

## 12. JSON Configuration: A Reviewable Fragment

The Dashboard API provides `template_variables` and `template_variable_presets`. Multi-value representation uses `defaults` and `values`; older single-value fields are documented as deprecated. [Get a dashboard API](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/).

Illustrative fragment:

```json
{
  "template_variables": [
    {
      "name": "environment",
      "prefix": "env",
      "defaults": ["prod"],
      "available_values": ["prod", "staging"]
    },
    {
      "name": "svc",
      "prefix": "service",
      "defaults": ["checkout"],
      "available_values": ["checkout", "catalog"]
    },
    {
      "name": "region",
      "prefix": "region",
      "defaults": ["*"],
      "available_values": ["hcm", "hanoi"]
    }
  ],
  "template_variable_presets": [
    {
      "name": "Checkout prod HCM",
      "template_variables": [
        {
          "name": "environment",
          "values": ["prod"]
        },
        {
          "name": "svc",
          "values": ["checkout"]
        },
        {
          "name": "region",
          "values": ["hcm"]
        }
      ]
    },
    {
      "name": "Prod HCM all demo services",
      "template_variables": [
        {
          "name": "environment",
          "values": ["prod"]
        },
        {
          "name": "svc",
          "values": ["checkout", "catalog"]
        },
        {
          "name": "region",
          "values": ["hcm"]
        }
      ]
    }
  ]
}
```

This is not a complete dashboard payload. It omits widgets, layout, and other fields required for a full API operation.

Declaring variables in JSON still does not update queries automatically. Ensure widgets actually reference `environment`, `svc`, and `region`.

When renaming a config-managed variable, search every reference: queries, notes, presets, URLs, and context links. Do not rename the label in one spot while leaving old names elsewhere.

If dashboards are managed by a deployment tool, designate a single source of truth so UI edits are not overwritten by the next deploy.

## 13. Team Filter and Ownership Filters

When using the `team` tag key, Datadog offers a team filter on dashboards/notebooks supporting selection by team hierarchy and team tags. Team handles must match identifiers in the data. [Teams and team filter](https://docs.datadoghq.com/account_management/teams/#team-filter).

Things to verify:

- Whether the real key behind the selector is `team` or another key.
- Whether values are team handles or display names.
- Whether selecting a parent team includes child teams under current behavior.
- Whether data actually carries each team's correct handle.

Renaming a display label to "Team" does not create hierarchy if the underlying data key is another field.

If a source stores ownership under a different key, you can map the value portion when semantics match. Example:

```text
team_attribution:$team.value
```

This is a mapping example per supported guidelines; verify the target source's query and actual multi-select behavior.

An owner filter cannot deduce child services or shared resources if data lacks matching relationships/tags. An accurate service ownership table helps more than a polished selector that mismatches telemetry.

## 14. Events and Widgets with Separate Scopes

### 14.1. Filtering Relevant Changes

A deployment event needs appropriate env/service metadata to pair with an application dashboard.

With a single selection, the intended query meaning:

```text
env:prod
service:checkout
```

You can reference variable values in event searches where supported. After configuring, test whether changing the dropdown updates the event set, because an event query might have been saved with hardcoded values.

Do not force region onto every event if deployments are recorded service-wide without region tags. If filtering drops critical events, fix source metadata or clearly note that the event widget has a broader scope.

### 14.2. Shared Infrastructure Metrics

One cluster serves both Checkout and Catalog. Node CPU metrics might carry `cluster_name` without an application service tag.

Design options:

| Approach | When appropriate |
| --- | --- |
| Keep widget cluster-wide and label explicitly | Shared platform context is needed |
| Add a separate cluster variable | On-call engineers need to select relevant infrastructure |
| Use workload metrics carrying service tags | Valid sources and relationships exist |
| Open infrastructure dashboard via drilldown | Details are not needed on the main page |

Do not blindly add `service:checkout` to node-level queries and interpret No Data as zero CPU.

### 14.3. Widgets Pointing to Fixed Objects

A panel might point to a specific monitor or SLO. Check how it supports variable filtering; do not assume changing service automatically selects a different monitor/SLO.

If a panel holds a fixed object, name and describe it accurately. Use links or another dashboard structure to navigate users to corresponding objects.

## 15. Preserve Filters When Opening Links

Navigating to another page and losing scope adds manual work and risks investigating the wrong target.

Datadog context links support time variables, clicked group variables, and template variables like `{{$environment.value}}`. When appropriate, default links carry widget filters/time. [Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/).

Parameter map for a target dashboard:

| Target dashboard parameter | Value from source dashboard |
| --- | --- |
| `tpl_var_environment` | `{{$environment.value}}` |
| `tpl_var_svc` | `{{$svc.value}}` |
| `tpl_var_region` | `{{$region.value}}` |
| Time | Use time variables and parameter names supported by target page |

Parameter names follow the **target dashboard's variable names**, not always the tag keys. If the target dashboard names its service variable `backend`, parameters must match that name.

Illustrative URL for a single selection:

```text
https://app.datadoghq.com/dashboard/<DASHBOARD_ID>?tpl_var_environment=prod&tpl_var_svc=checkout&tpl_var_region=hcm
```

Replace host/site and ID with real addresses when applying. This URL illustrates filters only and does not fully specify incident time bounds.

### 15.1. Do Not Guess Encoding for Multiple Values

For multi-select or special characters, use UI-generated URLs and supported context link mechanisms. Do not manually comma-join values assuming it always equals two selections.

Inspect the URL after opening:

```text
Right env?
Right service?
Right region?
Right clicked widget group?
Right timeframe?
Any conflicting fixed filters on the target page?
```

A link opening without error is not enough; it must open the right context.

### 15.2. Clicking a Timeseries Point Has Its Own Scope

A context link from a timeseries point may carry only that point's time bucket. A link from another widget may use the entire widget window.

To inspect causes before/after a spike, widen the timeframe deliberately. Do not conclude "no logs before the incident" when the link only looks at a very narrow bucket.

## 16. Template Variables in Notebooks

Datadog Notebooks support template variables and global/local time controls for graphs. Some Analysis features have specific limits; verify before assuming every cell updates automatically with variables. [Notebook template variables and time controls](https://docs.datadoghq.com/notebooks/#template-variables).

Example parameterized runbook:

```text
environment
svc
region
```

Graphs reference the same scope; explanatory text can explicitly mention active values.

For a notebook investigating a specific incident, consider:

- Should scope remain changeable or should evidence be fixed?
- Which graphs use their own local time?
- Does the written conclusion remain true if service changes?
- Will another person reopening it see the exact timestamps and selections?

A static note saying "Checkout prod HCM errors increased" does not rewrite itself when a viewer switches the variable to Catalog. Distinguish incident narrative content from reusable runbook templates.

When copying a graph from a dashboard to a notebook, verify variables are declared/mapped at the destination and timeframes are right. Do not assume identical variable names synchronize all settings.

## 17. Investigation Path When Filters Do Not Work

### Step 1: Identify Current State

Record current selections, timeframe, saved view, and URL. Do not just say "the dashboard is broken."

### Step 2: Open the Exact Widget Query

Check:

```text
Is the variable referenced?
Is the variable name spelled right?
Are fixed env/service/region filters still present?
Are there exclusion filters or other queries in a formula?
Does the widget have its own scope/time?
```

### Step 3: Cross-Check Actual Data

Open one metric series or log record in the expected scope. Inspect keys, values, and source type.

Do not rename variables to fit an assumption when the source uses a different schema.

### Step 4: Test Query with Concrete Values

With sample data, directly test `env:prod`, `service:checkout`, `region:hcm`. If the concrete query also yields no data, the issue may lie in the source, timeframe, permissions, or definition.

If the concrete query works while the variable query fails, focus on variable binding/substitution and the generated expression.

### Step 5: Check All Related Queries

For formulas, multi-column tables, or multi-series panels, inspect every query. One working query does not prove the whole widget works.

### Step 6: Verify Links and Views After Fixing

Switch between selections, open saved views, and test drilldowns. Make sure fixes do not break another view users rely on.

Common symptoms:

| Symptom | Possibilities to inspect |
| --- | --- |
| Dropdown changes, widget stays unchanged | Variable unbound or fixed query remains |
| Selecting staging makes all numbers vanish | Hardcoded `env:prod` or mismatched value |
| Metrics appear but logs are empty | Wrong key/value, log retention scope, or differing permissions |
| Error rate shifts unexpectedly | Numerator/denominator do not share filters |
| Multi-select produces wrong totals | Wrong OR/AND, encoding, or grouping |
| Old service missing from dropdown | Value suggestion source, timeframe, and retention |
| Link to another page loses scope | Wrong target variable name or missing parameter |
| Team filter expands unexpectedly | Hierarchy/team handles and current selection |

## 18. Shared Filters Are Not Access Control

Defaults, saved views, and Available Values guide data viewing. They do not restrict a user's access to other data in the organization.

A dashboard defaulting service to Checkout does not prove Catalog is protected. A dropdown listing only prod/staging does not replace access permissions.

Datadog provides dashboard permissions and per-product data access controls. Manage them separately from template variables. [Dashboard permissions](https://docs.datadoghq.com/dashboards/configure/#permissions).

When sharing URLs or dashboards with another audience, check:

- Whether displayed data suits the viewer.
- Whether queries/log streams contain sensitive content.
- Whether drilldown links open under actual permissions.
- Whether filters are being relied upon under a false security assumption.

This lesson only covers configuring and verifying filters; it does not ask you to create public links or share data externally.

## 19. Acceptance Matrix for the Sample Dashboard

Using the same data window from Section 4:

| Test case | Expected observation |
| --- | --- |
| Default prod/checkout/all | 1,500 requests, 25 failures |
| Switch region only to hcm | 1,000 requests, 20 failures |
| Switch service only to catalog in hcm | 2,000 requests, 2 failures |
| Switch to staging/checkout/hcm | 100 requests, zero failures per source contract |
| Select prod + staging for checkout/hcm | 1,100 requests, 20 failures |
| Select checkout + catalog in prod/hcm | 3,000 requests, 22 failures |
| Select a combination with no data | No Data explained, not treated as success |
| Change scope and open logs | Logs use equivalent conditions per their schema |
| Open saved view HCM | Restores exact saved values |
| Temporarily change dropdown then reopen view | Do not confuse temporary choice with view config |
| Open target dashboard via context link | Preserves right names/values and timeframe |
| Check shared cluster panel | Clearly describes scope distinct from service filter |
| Open historical range | Do not rely solely on recent value lists |
| Use group by region | Groups sum accurately within sample data scope |

For zero failures, the sample source confirms request data exists and zero is a valid value. If a real source emits failures only when errors occur, inspect missing-point behavior before using the same display approach.

Testing against numbers and behaviors like this is far more meaningful than merely seeing three variable names in the dropdown bar.

## 20. Hands-On Exercise

### Step 1: Standardize Filter Dictionary

Select `env`, `service`, `region`, or equivalent dimensions. Document meanings and values across each source.

Expected deliverable: a mapping table across metrics/logs/APM/events, noting non-equivalent dimensions.

### Step 2: Create Minimal Variable Set

Create `environment`, `svc`, `region` and choose useful defaults. Bind to the right widgets while keeping exceptions explained.

Expected deliverable: a widget–variable matrix.

### Step 3: Verify Queries with Hand-Calculable Data

Use sample datasets or a learning environment with known figures. Cross-check requests, failures, and rates.

Introduce at least one deliberate bug: keep a fixed env in one query or omit region from the numerator. Verify how to detect it before fixing.

### Step 4: Test Multi-Select

Select two services or two environments. Write out the intended OR/AND logic and compare against results. Do not look only at colors and final numbers.

### Step 5: Add a Different-Schema Source

Use logs with `@deployment.environment` instead of tag `env`. Map the key properly and verify matching values.

If values differ semantically, document a normalization plan or split variables instead of using uncontrolled wildcards.

### Step 6: Save Views and Test Links

Create a saved view for a common scope. Copy the URL and reopen in a permitted context. Create or verify a context link that preserves scope.

Record the timeframe too so others know which data is viewed.

### Step 7: Apply to a Notebook or Runbook

Select a variable-referencing graph. Verify variable definitions, timeframe, and conclusion text at the target.

Keep clear separation between reusable templates and evidence for a fixed incident.

### Self-Check Questions

- How does a variable name differ from a tag key?
- When do you use the full variable vs. only the value portion?
- Does changing a dropdown automatically apply to every widget?
- Why doesn't `prod` automatically match `production`?
- How does selecting two values in one variable differ from combining two dimensions with AND?
- How do filtering and `group by` change the data view differently?
- What happens when a query keeps hardcoded `env:prod` while the viewer picks staging?
- Why must numerator and denominator of a ratio share the exact same scope?
- When a service is missing from a dropdown, what must you check before concluding there is no data?
- How does a saved view differ from defaults and current selections?
- How should a shared infrastructure widget surface its scope exception?
- Why shouldn't RUM user location and backend region share one variable mechanically?
- Should context link URL parameters use the source or target dashboard's variable names?
- Why is Available Values not an access-control boundary?
- How do you prove filters work properly rather than just showing the dropdown changed?

Template variables create value when one selection produces a consistent, explainable scope across widgets. Keeping key/value definitions accurate, handling source differences, and verifying against sample data turns shared filters into a reliable investigative tool.
