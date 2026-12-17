# URL Encoding and Correct Variable Name Mapping Between Two Dashboards

You are investigating the HTTP 5xx error rate of the `checkout` service in the `production` environment. Dashboard **A — Service Overview** has variable `service`, while dashboard **B — Deep Investigation** uses variable `app`. The on-call engineer clicks **View details**; dashboard B opens successfully but still defaults to `payment`. Another case: when a service is named `payment/api`, the link navigates to a page with corrupted parameters; when two services are selected, the destination dashboard reads only one string `checkout,payment`.

This is not necessarily a Prometheus, Loki, or Tempo issue. It may be an error in **URL encoding**, **mismatched source–destination variable names**, or **a formatter unsuitable for multi-select**. These bugs are dangerous because the dashboard can still display valid data — just **data for the wrong service, wrong environment, or wrong time range**.

This lesson sits in the **Interactive Links** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

The focus is building links with **valid URL syntax, exact variable names, accurate values, accurate time, and proper permissions** between two dashboards, then proving the link works via real results rather than merely inspecting the URL string.

> **Principle:** The `var-*` parameter name tells Grafana **which variable on the destination dashboard** should be set. The value after `=` must be **encoded in the right place** and must be **valid within the destination variable's options/semantics**. Renaming a variable does not automatically rename a service, and percent-encoding does not replace escaping for PromQL/LogQL.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Break down URL components: **scheme, host, path, query string, fragment**, and where dashboard parameters live.
2. Use `var-<variable_name>=value` to set variable values on the **destination** dashboard.
3. Distinguish **variable name**, **display label**, **current value**, and **value mapping**.
4. Accurately URL-encode special characters, especially `&`, `=`, `?`, `#`, spaces, `+`, `/`, `%`, and Unicode.
5. Use Grafana formatters `:queryparam`, `:percentencode`, `:customqueryparam`, and understand the limitations of `:raw`.
6. Map variables with **different names** across dashboards, such as `service → app` and `environment → env`.
7. Pass **multi-value** selections using repeated parameters rather than assuming comma-separated strings are equivalent.
8. Distinguish **parameter-name translation** from **value translation**, such as `checkout → checkout-api`.
9. Preserve **time range, timezone, environment/cluster, datasource, and investigation context** during drill-down.
10. Design dashboard links, panel links, and data links that remain verifiable after Save, reload, and provisioning.
11. Diagnose broken links using **Explore, Query inspector, Inspect → Data**, including chained variables or unsynchronized URL parameters.
12. Apply security principles: **never put tokens/secrets in URLs**, and never use dashboard variables instead of backend authorization.

## 2. Ongoing Scenario: Dashboard A and Dashboard B

Suppose an organization has two Grafana dashboards:

| Feature | Dashboard A — Overview | Dashboard B — Investigation |
|---|---|---|
| Illustrative UID | `ops-overview` | `service-detail` |
| Service variable name | `service` | `app` |
| Display label | `Service` | `Application` |
| Environment variable name | `environment` | `env` |
| Display label | `Environment` | `Environment` |
| Selected value | `checkout` | May currently have `payment` saved |
| Data source | Prometheus (metrics) | Prometheus, Loki, Tempo |
| Intent | Transfer current state | Open the right service/environment/time |

Conceptually correct URL:

```text
https://grafana.example.com/d/service-detail/incident-detail?var-app=checkout&var-env=production&from=now-1h&to=now
```

These values and UIDs are **illustrative data**, not real Grafana addresses. Obtain the destination dashboard's actual URL through the Grafana UI.

### 2.1. Why Copying a Source URL and Swapping the UID Is Not Enough

Dashboard A's URL may contain:

```text
?var-service=checkout&var-environment=production
```

If you only swap the path/UID to B while keeping the query string intact, dashboard B expects `var-app` and `var-env`. The `var-service` and `var-environment` parameters **do not automatically rename themselves** to match B's variables. Viewers may land on B's saved default selection or see an unintended filter.

To make it right, establish a **variable naming contract** between both dashboards, then construct links according to that contract.

### 2.2. Two Distinct Mapping Layers

1. **Parameter-name mapping:** `service → app`. The value `checkout` stays unchanged; only the target slot changes.
2. **Value mapping:** `checkout → checkout-api`. Variable names may match or differ, yet the **value itself** must be transformed into the identifier understood by the destination dashboard.

A link `var-app=checkout` only solves the first layer. If dashboard B's Tempo/Loki uses `checkout-api`, the link can still return **No data** despite a completely valid URL.

## 3. URL Structure and Where Grafana Variables Live

Example:

```text
https://grafana.example.com/d/service-detail/incident-detail?orgId=1&var-app=checkout&var-env=production&from=now-1h&to=now#view
```

| Component | Example | Role |
|---|---|---|
| Scheme | `https` | Protocol |
| Host | `grafana.example.com` | Grafana instance |
| Path | `/d/service-detail/incident-detail` | Dashboard/UID/slug |
| Query delimiter | `?` | Starts the query string |
| Query parameter | `var-app=checkout` | Destination dashboard variable value |
| Parameter separator | `&` | Separates parameters |
| Time parameters | `from=...&to=...` | Viewing window |
| Organization hint | `orgId=1` | Selects org context when valid; does not grant permission |
| Fragment | `#view` | Client-handled fragment, not a service value |

**Do not assign Grafana variables via fragments** like `#var-app=checkout`. Standard dashboard URL syntax uses **query parameters** after `?`.

### 3.1. One Question Mark, Many Ampersands

Correct:

```text
/d/service-detail/incident-detail?var-app=checkout&var-env=production
```

Wrong or unintended:

```text
/d/service-detail/incident-detail?var-app=checkout?var-env=production
```

In the wrong example, `?var-env=production` can become part of the **value** of `var-app` instead of a separate parameter.

If the URL already has `?orgId=1`, append with `&` rather than using `?` a second time:

```text
/d/service-detail/incident-detail?orgId=1&var-app=checkout
```

### 3.2. `var-` Takes the Name Prefix, Not the Display Label

In dashboard B:

```text
Variable name = app
Display label = Application to investigate
Current value = checkout
```

Correct parameter:

```text
var-app=checkout
```

Do not substitute:

```text
var-Application%20to%20investigate=checkout
```

Labels are for human readers; Grafana identifies variables by the **name** in the dashboard definition. Do not arbitrarily alter casing, such as `Service` to `service`, without checking the real name.

## 4. URL Encoding: Encode Components Individually, Not the Entire Structure

**Percent-encoding** represents UTF-8 bytes/special characters in URLs as `%HH` sequences. When building a query string, it prevents a parameter's data from being parsed as URL syntax.

Example service named `team&a`:

```text
WRONG: ?var-app=team&a
RIGHT: ?var-app=team%26a
```

With the wrong pattern, the string can split into `var-app=team` and an unintended parameter `a`. Dashboard B ends up selecting `team` instead of `team&a`.

### 4.1. Characters Requiring Attention

| Original value | Encoded form of **value** | Why it matters |
|---|---|---|
| `checkout blue` | `checkout%20blue` | Space |
| `payment/api` | `payment%2Fapi` | Slash inside value |
| `team&a` | `team%26a` | `&` separates params |
| `a+b` | `a%2Bb` | `+` is sometimes decoded as a space |
| `key=value` | `key%3Dvalue` | `=` separates key/value |
| `service#blue` | `service%23blue` | `#` starts fragment |
| `test?mode=fast` | `test%3Fmode%3Dfast` | `?` has URL structural role |
| `ready%100` | `ready%25100` | `%` starts encoding sequences |
| `error/timeout & retry` | `error%2Ftimeout%20%26%20retry` | Combination of multiple characters |

The table illustrates how to **encode one parameter's data**, not that every character must be encoded in every URL component. Some punctuation may be legal unencoded in queries, yet **encoding values individually** is the safe practice when assembling URLs.

### 4.2. Encode Only Values, Not Intentional `?`/`&` Delimiters

Correct:

```text
?var-app=team%26a&var-env=production
```

Do not encode this **entire** string as one value:

```text
%3Fvar-app%3Dteam%26a%26var-env%3Dproduction
```

If you encode the whole query string, delimiters are no longer parsed by the browser/Grafana with the intended structure.

**Workflow:** build query strings from separate key/value pairs; encode each value; join with `?` and `&`, or use a supported formatter/URL builder API.

### 4.3. Unicode and Non-ASCII Characters

A variable may contain application names, routes, or teams with accented characters. URL encoding encodes the value's UTF-8 bytes rather than merely replacing spaces.

Example:

```text
Original: Đà Nẵng
Encoded:  %C4%90%C3%A0%20N%E1%BA%B5ng
```

When a user opens the link, the value decodes back to **Đà Nẵng** if the destination variable has that option. Do not strip diacritics, change Unicode normalization, or alter casing unless both dashboards agreed on that mapping.

### 4.4. Watch Out for `+`

When decoding queries under form-URL rules, `+` can become a space. If the real value is `service+a`, use:

```text
?var-app=service%2Ba
```

Spaces can be represented as `%20`; some URL builders emit `+` for spaces per their rules. What matters is that the **decoded value** matches the destination variable's option.

### 4.5. Avoid Double Encoding

Original value:

```text
payment/api
```

Correct after encoding once:

```text
payment%2Fapi
```

If you encode an already-encoded string again, you may get:

```text
payment%252Fapi
```

After one decode pass, it turns into `payment%2Fapi` rather than `payment/api`. This is a common bug when using `:percentencode` and also passing the result through a URL builder that encodes again.

**Encode at one clearly defined layer only**, then inspect the final URL and actual selected value.

### 4.6. Encoding Is Not Query-Language Escaping

Three separate layers:

| Layer | Example data | Appropriate mechanism |
|---|---|---|
| URL query parameter | `app=team&a` | Percent-encoding |
| PromQL/LogQL regex | `service_name=~"... "` | Compatible regex escaping/formatter |
| SQL string/query | Values containing quotes | Parameterized query/escaping per SQL backend |

**Do not use `:raw` in URLs just because a value was “escaped for Prometheus”.** Regex escaping and URL encoding solve completely different problems.

## 5. How Does Grafana Read Variables from a URL?

Grafana reads query parameters prefixed with **`var-`** as dashboard variable values.

One variable:

```text
Name = app
Value = checkout
```

is passed via:

```text
?var-app=checkout
```

Two variables:

```text
?var-app=checkout&var-env=production
```

Both variables with a time range:

```text
?var-app=checkout&var-env=production&from=now-1h&to=now
```

### 5.1. The URL Value Must Be Valid on Dashboard B

A syntactically valid link can still fail to select `checkout` if:

- Variable `app` does not exist.
- Destination variable uses a different name, such as `application`.
- `checkout` is missing from `app` options after the query variable refreshes.
- Variable is of a type accepting different values, or has **skipUrlSync** enabled.
- Variable `app` depends on `env`, and the selected environment lacks `checkout`.
- The real application name in B is `checkout-api`.
- The recipient's data source/tenant does not contain that service.

**Verify state after dashboard B finishes loading**, not just whether `var-app=checkout` remains in the address bar.

### 5.2. Default Selection When Parameter Is Missing

If the URL omits `var-app`, B may use its **saved/current value** or fallback depending on variable definition/refresh settings. Thus:

```text
/d/service-detail/incident-detail?var-env=production
```

does not guarantee opening checkout. If dashboard B saved `payment` as default, recipients may end up viewing payment in production.

How to verify defaults:

1. Save the desired selection in dashboard B per UI/version.
2. Open a **clean URL** without `var-app`.
3. Inspect dropdown/queries after refresh.
4. Open the URL **with** `var-app=checkout`.
5. Document both distinct behaviors.

### 5.3. Variables Not Synchronized to URL

Grafana documentation includes the **`skipUrlSync`** variable setting. When enabled, the variable does not sync to URL parameters; docs also note it helps restrict altering values via URL. **Constant variables** typically have this enabled by default.

If B has `skipUrlSync=true` on `app`, `var-app=checkout` may not control it as expected. Inspect on your instance and adjust the variable design properly instead of piling on parameters. This is **not** a data authorization mechanism; authorization must live in the backend.

## 6. Multi-Value: One Variable, Multiple Repeated Parameters

When variable `app` allows **Multi-value**, Grafana supports passing multiple values by **repeating the parameter name**:

```text
?var-app=checkout&var-app=payment
```

Do not assume:

```text
?var-app=checkout,payment
```

is equivalent. `checkout,payment` can be interpreted as **one literal value**, not two selections.

### 6.1. Expectation Table

| Source A selection | Destination B URL | Expectation |
|---|---|---|
| checkout | `var-app=checkout` | Single value |
| checkout + payment | `var-app=checkout&var-app=payment` | Two values if B supports Multi-value |
| All | `var-app=All` as generated by formatter | B must enable Include All with matching semantics |
| service containing `&` | `var-app=team%26a` | Single value `team&a` |
| service containing `/` | `var-app=payment%2Fapi` | Single value `payment/api` |

### 6.2. “All” Is Not Always a Fixed List

If A selects **All**:

- The formatter may pass the `All` state in the URL.
- B needs **Include All** and compatible options.
- “All in A” may differ from “All in B” if the two variables query different service sets.
- If B has a **Custom all value** like `.*`, regex/query scope can differ from the visible option list.
- Do not treat All as permission to view every tenant; backend authorization is independent.

When investigating a specific incident, an explicit list of services is usually easier to reproduce than All, unless the goal is viewing **every service in the selected scope**.

## 7. Formatter `:queryparam`: Automatically Generating `var-` Parameters

Grafana has interpolation syntax:

```text
${variable_name:format}
```

Per Variable syntax docs, the `:queryparam` formatter turns a selection into the corresponding URL parameter. With a **source variable named `service`**:

```text
${service:queryparam}
```

When A selects `checkout`, expected result:

```text
var-service=checkout
```

When A selects `checkout` and `payment`:

```text
var-service=checkout&var-service=payment
```

**This is how values are passed to B when B also has a variable named `service`.** `:queryparam` does not automatically know B wants the name `app`.

### 7.1. Linking When A and B Share Variable Names

If both use `service` and `environment`:

```text
/d/service-detail/incident-detail?${service:queryparam}&${environment:queryparam}
```

When `checkout` and `production` are selected, result:

```text
/d/service-detail/incident-detail?var-service=checkout&var-environment=production
```

With multi-select, each formatter may expand into multiple repeated parameters sharing the same name.

### 7.2. You Must Put `&` **Between** Two Formatters

Incorrect:

```text
?${service:queryparam}${environment:queryparam}
```

Because when interpolated into:

```text
?var-service=checkoutvar-environment=production
```

the two parameters run together.

Correct:

```text
?${service:queryparam}&${environment:queryparam}
```

Grafana inserts `&` **within one multi-value variable**, but does not automatically insert `&` **between two different variables**.

### 7.3. Do Not Repeat `var-service=` When Using This Formatter

Wrong:

```text
?var-service=${service:queryparam}
```

Because the formatter already generates both key and value; this can produce:

```text
?var-service=var-service=checkout
```

Correct:

```text
?${service:queryparam}
```

### 7.4. Check Interpolation Syntax by Version

Some examples in **Configure data links** docs show syntax with a `var-` prefix inside the formatter expression, while **Variable syntax** docs describe formatters on the **variable name**. On a real dashboard:

1. Check the **Name** in variable A's definition.
2. Type `$` or Ctrl/Cmd+Space in the data link URL field to see actual suggestions.
3. Pick the real variable recognized by the editor.
4. Inspect the **interpolated URL** by testing it.
5. Mark PASS only when B receives the exact intended `var-*` parameters.

Do not copy an example whose name does not match any defined variable and guess from the display label.

## 8. Formatter `:customqueryparam`: Mapping A → B Even with Multi-Value

This is the most important technique in the lesson.

**Dashboard A** has variable `service`.

**Dashboard B** has variable `app`.

We need to pass **A.service values** as **`var-app` parameters** on B, even when A selects multiple services.

Grafana provides the formatter:

```text
${service:customqueryparam:var-app}
```

Where:

- `service` is the **source variable name**.
- `customqueryparam` is the formatter name.
- `var-app` is the **target query parameter name**, including Grafana's `var-` prefix.

### 8.1. With a Single Value

A.service = checkout.

```text
Expression:
${service:customqueryparam:var-app}

Result:
var-app=checkout
```

### 8.2. With Multiple Values

A.service = checkout + payment.

```text
Expression:
${service:customqueryparam:var-app}

Result:
var-app=checkout&var-app=payment
```

Compared to `:percentencode`, this formatter keeps **multiple parameters with the same key**, matching Grafana's multi-value URL variable syntax.

### 8.3. Mapping Two Variables Simultaneously

A has `service`, `environment`. B has `app`, `env`.

Data link template:

```text
/d/service-detail/incident-detail?${service:customqueryparam:var-app}&${environment:customqueryparam:var-env}
```

When selecting:

```text
A.service = checkout
A.environment = production
```

Result:

```text
/d/service-detail/incident-detail?var-app=checkout&var-env=production
```

If `service` is multi-value:

```text
/d/service-detail/incident-detail?var-app=checkout&var-app=payment&var-env=production
```

**Conditions:** A has variables as described; B has variables `app` and `env` allowing those selections. Test on your actual Grafana version and link editor.

### 8.4. Comparing Three Formatters for the Mapping Task

| Formatter | Example A.service | Typical result | Sets destination name `var-app`? |
|---|---|---|---|
| `${service:queryparam}` | checkout, payment | `var-service=checkout&var-service=payment` | No, keeps source name |
| `${service:percentencode}` | checkout, payment | Single encoded string with encoded comma | No, only encodes value |
| `${service:customqueryparam:var-app}` | checkout, payment | `var-app=checkout&var-app=payment` | **Yes**, including multiple values |

**Do not join multiple values with commas** just because `percentencode` returns a valid string. “Successfully encoded” does not mean “Grafana decodes it into separate selections”.

## 9. Formatter `:percentencode`: Suitable for a **Single Value**

When A.service and B.app have different names yet B only needs **single-select**, you can write the target key manually and encode the source value:

```text
/d/service-detail/incident-detail?var-app=${service:percentencode}
```

Example service = `payment/api`:

```text
/d/service-detail/incident-detail?var-app=payment%2Fapi
```

With service = `team&a`:

```text
/d/service-detail/incident-detail?var-app=team%26a
```

### 9.1. Multi-Value Is the Trap of `:percentencode`

Grafana documentation shows `:percentencode` combining **multiple values** into one string, such as commas encoded as `%2C`.

If A selects checkout and payment:

```text
?var-app=${service:percentencode}
```

can become a single parameter with value:

```text
?var-app=checkout%2Cpayment
```

After decoding, that is one string `checkout,payment`, **not two repeated `var-app` parameters**. With multi-select B.app, prefer:

```text
?${service:customqueryparam:var-app}
```

### 9.2. When to Use Single-Select Mapping?

- Destination dashboard only serves **one service at a time**.
- Source variable is also single-select.
- Both dashboards share identical raw values, requiring no value translation.
- Formatter and link have been tested with special characters.

If source A allows multi-select while B only supports one value, **design the UX**: require picking a single service before drill-down, or use a data link per **specific series/row** instead of passing the whole set.

## 10. Formatters `:raw`, `:regex`, and Types of Escaping

Different fields in Grafana use different formatters:

- `:raw`: applies no data-source-specific formatting.
- `:regex`: formats a value list into a regex for compatible queries.
- `:percentencode`: encodes values for URL parameters.
- `:queryparam`: generates full `var-...=...` parameters.
- `:customqueryparam`: generates parameters with a specified key name.

### 10.1. Do Not Use `:regex` Instead of URL Encoding

If `service = team&a`, regex escaping may not encode `&` as `%26`. In a URL, `&` still acts as a parameter separator. Conversely, percent-encoding only makes the URL valid; it does not ensure the string is regex-escaped.

**Two separate steps**:

1. Pass valid raw values through the URL using the right formatter.
2. At B, use the variable with the proper syntax for **PromQL/LogQL/TraceQL** and compatible data sources.

### 10.2. `:raw` Can Break URLs or Alter Query Scope

Example:

```text
?var-app=${service:raw}
```

If `service` contains `&`, `?`, `#`, spaces, or regex characters, the link can be parsed wrongly or alter the destination query.

Use Raw only when **justified and tested**. For URLs, prefer `:queryparam`, `:customqueryparam`, or `:percentencode`.

### 10.3. Do Not Confuse `:join:&` with Repeated Parameters

A formatter joining with `&` only creates **ampersand-joined values**, without generating `var-app=` keys for each value. For example, from a list:

```text
checkout&payment
```

is not equivalent to:

```text
var-app=checkout&var-app=payment
```

Use `:customqueryparam:var-app` when repeated params are required.

## 11. `${__all_variables}`: Convenient but Does Not Auto-Map

Grafana has a built-in link variable:

```text
${__all_variables}
```

It is helpful when passing **all current dashboard variables** to another dashboard sharing the **exact same names and semantics**.

Example: A and B both use `environment`, `service`, `cluster`. A link:

```text
/d/service-detail/incident-detail?${__all_variables}
```

can carry over selections.

However, if A uses `service` and B uses `app`: `__all_variables` **does not turn `var-service` into `var-app`**. B may simply ignore the mismatched parameter.

### 11.1. Cases Where You Should Select Variables Manually

Do not pass all variables when:

- B has different variable names from A.
- Some variables are internal to the source dashboard.
- A selects too many series/pods, causing heavy queries at B.
- Values exist that should not appear in URLs.
- A and B have different tenant/datasource semantics.
- A variable is Hidden/Constant/skipUrlSync.
- Same variable name has different semantics, e.g., `region` covering different geographic scopes.

In these cases, create an **explicitly mapped link** so readers know exactly which filters transfer.

### 11.2. Duplicate Parameter Names Can Trigger Multi-Value Selection

Do not blindly concatenate:

```text
?${__all_variables}&var-app=checkout
```

if `__all_variables` already contains `var-app=payment`. Two parameters with the same key can be parsed as **multi-value**, yielding unintended results. To override one variable in a self-link, test how your Grafana version handles parameter precedence/overriding, or construct a URL containing each variable name once when single-select.

## 12. Dashboard Links, Panel Links, and Data Links: Choosing the Right Type

| Link type | Origin point | Suitable target | Context to preserve |
|---|---|---|---|
| **Dashboard link** | Dashboard top/controls | Switching between overview and related dashboards | Time range, current template variable values |
| **Panel link** | Panel title | Operational docs/dashboards related to the panel | Variables/time range per config |
| **Data link** | Metric point, series, Table row | Drill-down **by specific service/data point** | Field labels/row value, time, filters |
| **External link** | Dashboard/panel/data | Tickets, runbooks, other tools | URL encoding, allowlist, permitted shareable data |

### 12.1. Dashboard Links Automatically Carry Current Variables

Depending on UI/version, Grafana offers options such as:

- **Include current template variable values**.
- **Include current time range**.

These work well when **A and B share compatible variable names**. When names differ, a dashboard link carrying current values still cannot map `service → app`; build an explicitly mapped URL link/data link instead.

### 12.2. Data Link by Series Value

If the on-call engineer clicks the `checkout` series on a Time series panel, the goal may be jumping to **`checkout` even while dashboard A has `All services` selected**. Supported built-in data-link variables include:

```text
${__field.labels.service}
${__field.labels["service.name"]}
${__value.time}
${__value.raw}
${__data.fields["service"]}
```

- `__field.labels.service`: value of the `service` label on the clicked field, if present.
- Quoted syntax handles labels containing dots.
- `__value.time`: datapoint timestamp in epoch milliseconds when available.
- `__data.fields["service"]`: same-row field value in supported Table/data link contexts.

**Do not assume all built-in variables always have values on every panel.** A Stat may lack the same rows/labels as a Time series or Table. Use Grafana's URL suggestion picker and test the real link.

### 12.3. Example Data Link from a Time Series Point

When the clicked series has label `service="checkout"`, an illustrative single-select link is:

```text
/d/service-detail/incident-detail?var-app=${__field.labels.service}&time=${__value.time}&time.window=600000
```

For a **simple, safe** service value like `checkout`, the link can open B filtered to that service with a 10-minute window around the point (`600000` ms).

**For labels containing special characters:** verify whether Grafana URL-encodes built-in interpolations in the active link context. Do not assume `${__field.labels.service}` is automatically URL-encoded; if your setup needs explicit formatting/value escaping, use the mechanism supported by your version or normalize at the URL generation layer. Test `team&a` before production use.

### 12.4. Example Data Link from a Table Row

A table contains:

| Time | service | error_pct | trace_id |
|---|---|---:|---|
| 10:05 | checkout | 5 | 9b08... |
| 10:06 | payment | 2 | 6f20... |

If the editor supports row data variables:

```text
/d/service-detail/incident-detail?var-app=${__data.fields["service"]}&from=${__from}&to=${__to}
```

Check:

1. Does the name `service` actually exist **after transformations**?
2. Is the value pulled from the **clicked row**, not the first row?
3. Are built-in data variables URL-encoded properly in edge cases?
4. Does B accept that single value?
5. Does the current time range match the incident?

If a transformation renamed the field to `Service`, referencing `__data.fields["service"]` may fail. Always test at least two different rows.

## 13. Preserving Time Range and Timezone Between A and B

Right service with wrong time is still **wrong investigation context**.

Grafana supports parameters without the `var-` prefix:

- `from` and `to`: time bounds, accepting relative expressions or epoch ms per rules.
- `time` and `time.window`: creates a window around a timestamp.
- `timezone`: dashboard timezone when supported.

### 13.1. Using the Currently Viewed Time

In data links, Grafana provides variables such as:

```text
${__from}
${__to}
```

URL pattern mapping both variables and time:

```text
/d/service-detail/incident-detail?from=${__from}&to=${__to}&${service:customqueryparam:var-app}&${environment:customqueryparam:var-env}
```

When properly interpolated, `from`/`to` preserve dashboard A's timestamps. Verify values are **epoch milliseconds** as Grafana expects.

### 13.2. Relative Ranges Shift When Reopened

```text
?from=now-1h&to=now
```

Opened at different times, this window covers different spans. When recording incident evidence requiring exact reproducibility, use an **absolute range** generated via Time picker/Share and verify timezone.

### 13.3. Preserving a Clicked Timestamp

```text
?time=${__value.time}&time.window=600000
```

This example creates a total 10-minute window around a timestamped point if supported by the panel/data link. Do not add `var-time=...`: `time` is a special time parameter, **not a dashboard variable**.

### 13.4. Timezone Does Not Alter Epoch

Use `timezone=utc` or an appropriate timezone to align displayed timestamps easily. Epoch ms timestamps designate an absolute instant; timezone governs how viewers **read the clock**. Do not convert timestamps twice by adjusting both epoch ms and timezone.

## 14. Parent–Child Variables and Dynamic Option Lists

A real dashboard often has:

```text
environment → cluster → namespace → service
```

In A, `environment=production` has `service=checkout`. In B, `env=staging` may lack `checkout`. If the link only sends `var-app=checkout`, B may keep **default `env=staging`**, rendering the app selection invalid.

### 14.1. Pass All Dependencies

At minimum:

```text
?var-env=production&var-app=checkout
```

If `cluster` and `namespace` exist, consider adding:

```text
?var-env=production&var-cluster=cluster-a&var-namespace=commerce&var-app=checkout
```

You must **map each destination variable's exact name** and ensure values belong to their respective options.

### 14.2. Refreshing Variable Options

Query-type variables can refresh when:

- Loading the dashboard.
- Changing the time range.
- A parent variable changes.
- Data sources return updated options due to deployed/renamed workloads.

A once-valid URL value can disappear after a deployment or when viewing ranges outside retention. Do not infer specific fallback behavior without testing on the actual Grafana version.

### 14.3. Verification Steps After Switching Dashboards

1. Open the link in a clean session/URL.
2. Wait for query variables to finish refreshing.
3. Check `env`, `cluster`, `namespace`, then `app`.
4. If selections changed from the URL, note the exact reason from options/refresh.
5. Check Query inspector: actual values interpolated into PromQL/LogQL/TraceQL.
6. Check Inspect → Data: do resulting labels belong to the right scope?

**A valid URL cannot force the backend to return a service absent from options/permissions.**

## 15. Different Variable Names **and** Different Values: Business Mapping Required

Example:

| System | Variable/label | Value |
|---|---|---|
| A metrics dashboard | `service` | `checkout` |
| B logs dashboard | `app` | `checkout-api` |
| Tempo trace resource | `resource.service.name` | `checkout.v2` |

Simply renaming the parameter:

```text
${service:customqueryparam:var-app}
```

still passes `checkout`, **and does not automatically turn it into `checkout-api`**.

### 15.1. Applicable Solutions

- **Standardize telemetry at the source:** keep service naming consistent across metrics/logs/traces whenever feasible.
- **Define a mapping contract:** maintain a governed lookup table such as `checkout → checkout-api`, scoped by environment/cluster if needed.
- **Pick a truly shared attribute:** e.g., both A and B share a canonical service ID instead of display names.
- **Create a dedicated variable for the destination value:** if your instance supports a dependent query/custom variable yielding a unique 1:1 mapping, reference that variable in the link.
- **Build conditional links at the application layer** if mapping is complex and authorized, rather than cramming brittle string-replacement logic into query params.
- **Route via data row/label:** if the real series already carries the canonical `app` label, data links can use it directly once properly URL-encoded.

**No URL encoding operation replaces value mapping.** Encoding merely preserves values intact across the URL path.

### 15.2. Do Not Hack Around It with Overly Broad Regex

If B receives `checkout` while the log stream is named `checkout-api`, changing the query selector to:

```logql
{service_name=~".*checkout.*"}
```

can match `checkout-admin`, `old-checkout`, or unrelated services. Never use fuzzy regexes to mask broken mappings, especially in multi-tenant environments.

### 15.3. One-to-Many Mappings Require an Explicit Decision

One `A.service` may correspond to multiple app components in B:

```text
checkout → checkout-api, checkout-worker
```

B must support multi-value if both should open; or design the destination page to let viewers choose a component. Never pass `checkout-api,checkout-worker` as a single value assuming B will split it.

## 16. Linking with Prometheus, Loki, and Tempo

### 16.1. Prometheus: Destination `app` Variable Used in PromQL

Suppose `B.app` selects `checkout` and B's metric has label `service`:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$env",
      service=~"${app:regex}"
    }[$__rate_interval]
  )
)
```

Conditions:

- `app` and `env` are defined on B.
- Labels `service`, `environment`, and the metric truly exist.
- `:regex` matches Multi-value/All; selector uses `=~`.
- Same data source/tenant that the recipient is authorized to view.
- Valid time range/aggregation.

**Distinction:** B's URL contains `var-app=checkout`; B's query references **`$app`**, not **A's `$service`**.

### 16.2. Loki: Label Names May Differ

Example LogQL on B:

```logql
{service_name=~"${app:regex}", environment="$env"} |= "timeout"
```

If real log labels use `service_name` while metrics use `service`, preserve each data source's exact selector. The URL only passes the **value** `checkout`; it does not rewrite label names.

If Loki actually uses `checkout-api` while `B.app` receives `checkout`, a syntactically valid link can still return **No data**. Handle value mapping as in Section 15.

### 16.3. Tempo: Trace ID Differs from Service Filter

An illustrative TraceQL query searching checkout traces:

```traceql
{ resource.service.name = "checkout" }
```

Do not assume TraceQL replaces `checkout` with a Multi-value regex expression using the exact same syntax as Prometheus. Verify your Tempo plugin/TraceQL version and actual escaping. When a log carries a trace ID, a direct data link to the specific trace (as supported by Tempo UI) is often more reliable than a broad search.

Traces can be subject to sampling/retention; a valid service and time-range link does not guarantee traces exist.

### 16.4. Preserving Correlation Labels and Time

An investigation workflow:

```mermaid
flowchart TD
    A["Dashboard A: checkout production metrics"] --> B["Mapped data link: service→app, environment→env"]
    B --> C["Dashboard B: metrics and logs in same context"]
    C --> D{"Does log have trace_id?"}
    D -->|Yes| E["Data link opens specific Tempo trace"]
    D -->|No| F["TraceQL search by service/time if available"]
    E --> G["Verify tenant, retention, sampling, permissions"]
    F --> G
```

Lacking a trace ID does not mean there was no request or no system error. Never fabricate IDs or switch services just to make a link “return results”.

## 17. URL Security and Reliability

### 17.1. URLs Can Be Saved and Logged

A URL containing:

```text
?var-app=checkout&var-env=production
```

can appear in:

- Browser history, bookmarks, and screenshots.
- Proxy/ingress/web server logs.
- Tickets, chats, internal docs.
- Referring/receiving systems if shared or redirected.

**Never place access tokens, API keys, passwords, session secrets, cookies, or sensitive PII in query parameters.** Even service/cluster names can be internal information subject to sharing policies.

### 17.2. Do Not Use Variables as Permission Boundaries

Changing a URL from:

```text
var-env=staging
```

to:

```text
var-env=production
```

must never grant production access to an unauthorized user. Data source/backend/tenant RBAC must enforce that. `skipUrlSync` or Hidden variables **do not replace** access control.

### 17.3. Verify Trusted Link Destinations

When creating external links, verify:

- Target domain is right, using HTTPS where appropriate.
- No secrets/PII/tenant identifiers are sent outside permitted scope.
- URL does not redirect users to hosts dictated by untrusted data.
- Links perform navigation, not unapproved state-mutating actions in production.
- Field values extracted from logs/traces are **untrusted input** for URLs; encode/validate them rather than pasting verbatim into URLs where they could alter structure.

### 17.4. `orgId` Does Not Automatically Grant Access

`orgId` hints at organization context in a Grafana URL, yet the user must actually be permitted to access that organization/dashboard/data source. Copying a sender's `orgId=1` does not confer their permissions on the recipient.

### 17.5. Grafana Paths Behind a Reverse Proxy

An instance might be hosted at:

```text
https://observability.example.com/grafana/
```

If you manually write a root-relative link:

```text
/d/service-detail/incident-detail
```

the browser may navigate to the server root instead of the `/grafana/` subpath. Use the **real destination URL generated by Grafana**, preserving base path/org context. Never copy this lesson's illustrative domains/UIDs into production.

## 18. Principles for Building URLs Outside Grafana

Sometimes a runbook, ticket bot, or portal needs to build links from data. Use your language's **URL builder** rather than manual string concatenation.

Standard JavaScript example for an authorized browser or Node app (this is **illustrative** code, not Grafana Query Editor syntax):

```javascript
// Verified destination URL; never derive host from untrusted input.
const url = new URL(
  "https://grafana.example.com/d/service-detail/incident-detail"
);

url.searchParams.set("var-env", "production");

// Multi-value: call append multiple times with the same key.
url.searchParams.append("var-app", "checkout");
url.searchParams.append("var-app", "team&a");

url.searchParams.set("from", "now-1h");
url.searchParams.set("to", "now");

console.log(url.toString());
```

Key points:

- `URLSearchParams` encodes values like `team&a` during serialization.
- `append` preserves repeated keys for multi-value.
- `set` replaces a single key's value, suited for single-value.
- Do not manually pre-encode `team%26a` before calling `append`, as that causes **double encoding**.
- Do not pass a comma-joined value for Multi-value if the target Grafana expects repeated params.

### 18.1. Suggested Verification Checklist for Link-Generating Bots

1. Confirm host/base path is in the allowlist.
2. Define the contract: source field → target variable name.
3. Read the **raw value**, not a pre-encoded string.
4. Build parameters with an API that guarantees per-value encoding.
5. For multi-values, append each value once.
6. Set `from`/`to` using valid bounds.
7. Inspect the serialized URL once.
8. Open the link in Grafana and verify dropdowns/queries/data.
9. Never log/record secrets in URLs.

## 19. Debugging: Link Opens Yet Destination Dashboard Is Wrong

Diagnose layer by layer:

### Layer A — URL Syntax

- Is there exactly one `?` starting the query?
- Are parameters separated by `&`?
- Are keys `var-app`/`var-env`?
- Are `&`/`#`/`+`/`%` encoded inside values?
- Is there double encoding?
- For multi-value, are there repeated params instead of commas?
- Are there unintended duplicate params?

### Layer B — Variable Definition

- Does B have variables named `app`/`env`?
- Are display Labels being mistakenly used as URL keys?
- Does `B.app` enable Multi-value/Include All as needed?
- Does `B.app` have `skipUrlSync` enabled?
- Do options include the value after decoding?
- Did parent/child variables refresh validly?
- Do source values require mapping to a different app name?

### Layer C — Query/Data Source

- Does B's query use `$app`/`$env` rather than A's variable names?
- Do PromQL label `service` and LogQL label `service_name` actually exist?
- Does data exist in that time range/tenant?
- Are there query errors or permission errors?
- Are there missing series, nulls, late logs/traces, or retention/sampling issues?

### Layer D — Visualization & Links

- Did field overrides/transformations rename or hide the field needed by the link?
- Does the Data link click the exact series/row or use dashboard A's selection?
- Do links for `checkout` and `payment` differ?
- Did the time range transfer to B accurately?
- Does a Data link to Tempo have a real trace ID still within retention?

### 19.1. Symptom Matrix

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| B opens default `payment` even though A chose `checkout` | Sent `var-service` while B uses `app` | Map to `var-app` |
| B receives only one string `checkout,payment` | Used `:percentencode`/comma for Multi-value | Use `:customqueryparam:var-app` |
| Service `team&a` becomes `team` | `&` unencoded | Encode value/use proper formatter |
| Service `payment/api` displays as `payment%2Fapi` | Double encoding | Encode once, check URL builder |
| B selects `checkout` yet query shows No data | Value mapping, labels, options, or backend | Explore and Query inspector |
| B selects service in staging | Missing `var-env` or chained variable | Map parent variables too |
| A selects All, B only picks one service | Different Include All/refresh/custom all | Test option sets and selections |
| URL has `var-app` yet B does not change | Wrong name/`skipUrlSync`/variable type | Check definition and URL sync |
| Link has wrong time range | Missing `from`/`to` or using relative | Use current/absolute time range |
| Data link clicks another series's service | Referenced template variable instead of field label | Use appropriate built-in field/row variable |
| Table Data link lacks service | Rename/Filter/Join removed field | Inspect Data and fix reference |
| Trace link opens yet shows no data | Wrong trace ID/tenant/retention/sampling | Check log trace ID and Tempo |
| URL valid yet Viewer blocked | Dashboard/data source/backend permissions | Check RBAC, do not embed tokens |
| After Save, links revert to old state | Provisioning overwrote UI | Update source-of-truth, deploy/readback |

## 20. Verification Using Explore, Query Inspector, and Inspect → Data

### Step 1 — Document the Link Contract

Build a table:

| Source A | Variable/field | Destination B | URL parameter | Value rule |
|---|---|---|---|---|
| Dropdown | `service` | `app` | `var-app` | Keep raw service name |
| Dropdown | `environment` | `env` | `var-env` | Keep raw environment |
| Dropdown | `cluster` | `cluster` | `var-cluster` | Keep raw cluster |
| Time picker | Current time range | Time picker | `from/to` | Transfer exact epoch/relative |
| Data point | `service` label | `app` | `var-app` | Use clicked value when appropriate |

If a row requires different value mapping, write a separate **mapping table**; do not turn that rule into an uncontrolled regex.

### Step 2 — Inspect the Link After Interpolation

In Grafana:

1. Open A and choose service, env, and time.
2. Trigger the link under test or inspect preview in the UI.
3. Record the **actual URL after interpolation**, not just the `${...}` template.
4. Confirm `var-app` and `var-env` appear the exact right number of times.
5. Confirm special values encoded properly.
6. Never record secrets/PII in test reports.

### Step 3 — Open Link in a Clean Session

- Use a fresh window/tab or independent test session.
- Confirm B matches the right UID and Grafana org.
- Wait for query variables to refresh.
- Verify `app`/`env`/`cluster` dropdowns and time range.
- Test with an appropriately scoped Viewer account, not just editor/admin.

### Step 4 — Query Inspector on B

Inspect the post-interpolation query:

```promql
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

This is an illustrative reference query when B selects `checkout`; metric/label names must exist. If Query inspector shows `service="payment"`, the root cause lies in mapping/variable state. If it correctly shows `checkout` yet the backend returns No data, check metric/labels/time range/tenant.

### Step 5 — Inspect → Data

Read the final data frames:

- Do labels belong to `checkout`/`production`?
- Are other services appearing due to overly broad regexes?
- Did transformations merge multiple services and drop service labels?
- Do Table data links have `trace_id` on the right row?
- Are there null/No data or query errors?
- Do timestamps match the incident window?

**A panel showing numbers is not enough to conclude a link is right.** The numbers must belong to the right context.

### Step 6 — Compare Against Independent Explore

Run the query with explicit filters in Explore against the same data source/time range, and compare against panel B using `$app`/`$env`. If the hardcoded query returns data while the variable-driven query does not, check URL values/variable interpolation.

### Step 7 — Save and Readback

1. Save dashboard A (holding the link) and B (holding variables).
2. Reload A and click the link.
3. Inspect B's URL and dropdowns after refresh.
4. For provisioning, update source/GitOps config, deploy, and verify final state.
5. Test at least one other service and one multi-value selection.
6. Record explicit PASS/FAIL results rather than assuming success because the link opened.

## 21. URL Encoding and Mapping Test Suite

| Test | State in A | Expected in B |
|---|---|---|
| **T01** | `service=checkout` | `app=checkout` |
| **T02** | `service=payment` | `app=payment` |
| **T03** | `service=checkout,payment` as Multi-value | Two `var-app` params; B selects both values |
| **T04** | `service=team&a` | URL has `team%26a`; B selects `team&a` |
| **T05** | `service=payment/api` | URL has `payment%2Fapi`; no double encoding |
| **T06** | `service=checkout blue` | B receives exact space after decoding |
| **T07** | `service=service+a` | B keeps `+`, not confused with space |
| **T08** | `service=service#blue` | Not truncated as fragment |
| **T09** | `environment=production` | `B.env=production` |
| **T10** | `environment=staging` | `B.env=staging`, `app` options match staging |
| **T11** | `service=All` | B interprets All only with compatible Include All |
| **T12** | `A.service` value differs from `B.app` option | Reports mismatch/mapping needed, does not falsely PASS |
| **T13** | `B.app` has `skipUrlSync` | URL behavior matches definition with evidence |
| **T14** | Absolute incident timestamps | B keeps exact `from`/`to` when reopened |
| **T15** | `from=now-1h` | Recognized as sliding window |
| **T16** | Data link click `checkout` row | B selects `checkout`, not default/other source selection |
| **T17** | Data link click `payment` row | B selects `payment`, URL differs from T16 |
| **T18** | B renames fields after transformation | Row Data link reference remains valid or is updated |
| **T19** | B Viewer lacks Loki/Tempo permissions | No bypass; reports/logs permission error |
| **T20** | After provisioning deploy | Link mapping, variables, and URL behavior remain intact |

**A test only PASSES with an actual URL, actual selection in B, and corresponding data/query.** If Loki/Tempo or permissions are absent, record **NOT TESTED** rather than fabricating results.

## 22. Lab Exercise: `A.service → B.app` Including Multi-Select

### Lab Prerequisites

- Grafana instance with edit permissions on **two test dashboards**.
- A has variables `service` and `environment`.
- B has variables `app` and `env`.
- Prometheus data source or a compatible test source returning data by service; Loki/Tempo are optional extensions.
- At least two choices `checkout`/`payment` or equivalent test service names.
- Never put tokens, passwords, or customer data in URLs.

### Part A — Establish Variable Contract

1. On A, confirm variable **Name** is `service` (label can be “Service”).
2. On B, confirm Name is `app` (label can be “Application”).
3. Similarly `environment → env`.
4. Determine whether `A.service` and `B.app` share the **same raw values** or require value mapping.
5. Enable Multi-value on `B.app` if the lab requires passing two services.
6. Inspect `Skip URL sync`/`Include All` and refresh options on both.
7. Document the contract table before editing links.

### Part B — Single-Select and URL Encoding

1. On A, select `service=checkout`, `environment=production`.
2. Create a data link/panel link to B using:

   ```text
   /d/service-detail/incident-detail?var-app=${service:percentencode}&var-env=${environment:percentencode}
   ```

3. Click to test, inspect interpolated URL.
4. Confirm `B.app=checkout` and `B.env=production`.
5. Test a service containing slash/ampersand in the lab if variable options allow.
6. Confirm the link does not double-encode.
7. Record results in T01/T04/T05.

### Part C — Multi-Select and Variable Name Mapping

1. On A, enable/select Multi-value `checkout` and `payment`.
2. Change link template to:

   ```text
   /d/service-detail/incident-detail?${service:customqueryparam:var-app}&${environment:customqueryparam:var-env}
   ```

3. Check that the URL contains **two** `var-app` parameters.
4. Confirm `B.app` selects both services accurately.
5. Test `${service:queryparam}` again, observing why generating `var-service` fails when B uses `app`.
6. Test `?var-app=${service:percentencode}` and note the difference under multi-value.
7. Restore the `customqueryparam` formatter after testing.

### Part D — Preserving Time and Chained Variables

1. On A, set an absolute time range.
2. Add `from=${__from}&to=${__to}` to the link URL when supported by context.
3. Click the link and compare B's time picker with A's.
4. If B has `cluster`/`namespace` dependent on `env`, pass all required variables.
5. Test changing parent causing `app` options to change.
6. Test a service no longer existing in B; record fallback/No data per version.
7. Do not edit the URL to another service merely to make the query return data.

### Part E — Data Link by Series/Row

1. Create a panel in A with multiple services or a Table with a `service` column.
2. In Data links, use variables from the **clicked field/row** when matching the goal.
3. Click `checkout` and `payment`, comparing URLs; they must carry their respective values.
4. Test a value containing `&`; verify encoding.
5. If Rename/Organize transformations change field names, update the reference and retest.
6. If log `trace_id` exists, test linking to Tempo by `trace_id`, checking permissions/retention.

### Part F — Checking Prometheus/Loki/Tempo

1. On B, query Prometheus using `$app`/`$env`; inspect Query inspector.
2. If Loki has matching labels, query logs for the same service/time range.
3. If Tempo has trace data, check TraceQL/links and sampling policy.
4. If actual app names differ from service names, establish a controlled mapping.
5. Never treat Logs No data or Tempo No traces as proof the service is healthy.
6. Never use dashboard variables as an authorization mechanism.

### Part G — Acceptance and Handover

1. Execute T01–T20 as supported by the lab.
2. Save at least one **redacted** interpolated URL.
3. Record B's dropdown state and final query.
4. Cross-check one result against independent Explore.
5. Save A/B, reload in a new session.
6. If dashboards are provisioned, verify source-of-truth and post-deploy state.
7. Test with an appropriately scoped Viewer, not just admin.
8. Mark scenarios lacking data as `NOT TESTED`.

### Acceptance Sheet

| Code | Completion criterion |
|---|---|
| **AC-01** | Correctly identified A/B variable names without confusing them with labels |
| **AC-02** | Correctly mapped `service → app` and `environment → env` |
| **AC-03** | Explained why `:queryparam` does not automatically rename the destination variable |
| **AC-04** | Used `:customqueryparam:var-app` to pass Multi-value selections |
| **AC-05** | Knows when `:percentencode` fits single-select |
| **AC-06** | URL preserves spaces, slashes, ampersands, pluses, and hashes after decoding |
| **AC-07** | Detected and fixed double encoding |
| **AC-08** | Did not confuse comma-joined strings with repeated URL parameters |
| **AC-09** | Distinguished variable-name mapping from value mapping |
| **AC-10** | Passed parent/child variables and time range properly |
| **AC-11** | B's Query inspector/Inspect Data reflect the right service/environment |
| **AC-12** | Data links use clicked series/row properly when required |
| **AC-13** | Sent no secrets/PII in URLs; backend permissions remain intact |
| **AC-14** | Save/reload/provisioning readback preserves behavior |
| **AC-15** | Loki/Tempo links verified for right labels/trace IDs when data exists |
| **AC-16** | Evidenced at least one single-value link and one multi-value link working |

## 23. Pre-Release Checklist for Interactive Links

- [ ] Identified the exact destination dashboard and actual UID/base path.
- [ ] Know **variable names** at source and destination, not using display labels.
- [ ] Established the `source variable → target var-*` mapping.
- [ ] Verified raw values match; otherwise documented business value mapping.
- [ ] URL has valid `?` and `&` structure.
- [ ] Special characters in **values** are properly encoded.
- [ ] No double encoding; never feed an already-encoded value as raw input again.
- [ ] For single-select, `:percentencode` used when appropriate.
- [ ] For multi-select with different names, `:customqueryparam` produces repeated target params.
- [ ] `:queryparam` is not wrapped with an extra `var-key=`.
- [ ] Placed `&` between two different formatters.
- [ ] Did not use `:raw`/`:regex` as substitutes for URL encoding.
- [ ] Verified Include All/Custom all semantics on B.
- [ ] Parent/child option sets on B are valid after refresh.
- [ ] `skipUrlSync`/Constant/Hidden variables do not unexpectedly disable the link.
- [ ] Time range and timezone match investigation needs.
- [ ] Historical incidents use absolute ranges for reproducibility.
- [ ] Point/row Data links use the clicked value rather than mixing in dashboard selection.
- [ ] Prometheus/Loki/Tempo queries on B use B's exact variable names and source labels.
- [ ] Never concluded No data equals zero/healthy when links lack context.
- [ ] No access tokens, passwords, secrets, or sensitive data in URLs.
- [ ] External URL hosts are verified/approved.
- [ ] Viewers hold valid dashboard/data source permissions.
- [ ] Verified Query inspector, Inspect Data, and an independent query in Explore.
- [ ] Verified dashboard Save/reload and provisioning readback.
- [ ] Tested single, multi, All, special characters, and links across two different rows/series.

## 24. Self-Check Questions

1. Why does changing a dashboard UID while keeping `var-service` not automatically select `app` in B?
2. What is the difference between variable name and display label?
3. What purpose do `?` and `&` serve in a URL?
4. Why must `team&a` become `team%26a`?
5. What confusion can `+` cause in a query string?
6. What does double encoding turn `payment%2Fapi` into?
7. Why is encoding the entire query string wrong?
8. How do percent-encoding and regex escaping differ?
9. How does `var-app=checkout&var-app=payment` differ from `var-app=checkout,payment`?
10. Which key does `${service:queryparam}` generate?
11. Which key does `${service:customqueryparam:var-app}` generate?
12. Why is `:customqueryparam` useful for multi-value when A/B variable names differ?
13. Why does `${service:percentencode}` not automatically generate two `var-app` parameters?
14. What character must sit between two `:queryparam` formatters in one URL?
15. Does `${__all_variables}` automatically map `service → app`?
16. When `A.service=checkout` while `B.app` only has `checkout-api`, what must be done?
17. If `B.app` lacks `checkout` in its options, does a valid URL guarantee the query returns data?
18. Why must `env` be passed alongside `app` when `app` options depend on `environment`?
19. Is `skipUrlSync` a security mechanism?
20. Why does `from=now-1h` fail to reproduce a past incident accurately?
21. For which Data link scenario are `__value.time` and `time.window` suitable?
22. When should `__field.labels.service` be used instead of `$service`?
23. If the `service` column is Renamed in a Table, what must a field-referencing Data link do?
24. Why does `orgId` not automatically grant access permissions?
25. Should B's PromQL query use `$app` or A's `$service`?
26. Are Loki label `service_name` and Tempo `service.name` automatically mapped by the URL?
27. What could cause a link with valid variables to still show No data?
28. Why should untrusted log values never dictate external URL hosts?
29. What does Query inspector verify that merely glancing at a dropdown misses?
30. What evidence is required to conclude an `A → B` link is complete?

## Takeaways

**URL encoding preserves values across URL syntax; variable mapping determines which destination dashboard variable receives each value.** These two tasks are distinct and both mandatory. When A uses `service` and B uses `app`, plain `:queryparam` still emits `var-service`. For single-select, `var-app=${service:percentencode}` can be used; for multi-select, `${service:customqueryparam:var-app}` produces proper repeated `var-app=...` parameters.

Opening the link is **not enough** to declare success. Verify **actual URL → dropdowns in B → variable options → query interpolation → data frames → panel**, along with **time range, environment, labels, and permissions**. For Prometheus, Loki, and Tempo, URL encoding/mapping cannot fix missing source data, make disparate service IDs equivalent, or bypass tenant authorization. Reliable interactive links must **open the right target, at the right time, with verifiable results**.

## References

- [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): `var-*` syntax, repeated params, and time range.
- [Grafana Docs — Variable syntax](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/): `:queryparam`, `:customqueryparam`, `:percentencode`, `:regex`, and `:raw`.
- [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): templates, field, value, data variables, and link assembly.
- [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): dashboard/panel/data links, Include current time range/variables.
- [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variable names, URL sync, and `skipUrlSync`.
- [Grafana Docs — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, Include All, and dynamic options.
- [Grafana Docs — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): query variables and Prometheus-compatible regex interpolation.
