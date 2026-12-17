# Configuring Conditional Visibility by Version Features in Grafana

## 1. The Problem: One Layout Does Not Fit Every Environment

An incident-investigation Grafana dashboard often combines many panel types: **Time series** from Prometheus, **Logs** from Loki, **trace** access in Tempo, **Stat/Gauge** status summaries, and per-service detail tables. In production, all three data sources may be ready; in staging/test environments, sometimes only metrics exist. For an on-call shift lead, the overview needs to stay compact; for an investigator, the screen needs detailed panels.

This raises a question: **can a panel or panel group appear when a condition holds and hide when unnecessary?** The answer depends on **Grafana version, dashboard type/schema, enabled features, plugins, and deployment setup**. Never assume every Grafana installation shares the exact same “conditional visibility” mechanism.

This lesson belongs to the **Flexible Layouts** chapter of module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Learners design dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal links, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **conditional show/hide** from **hiding data**, **collapsing rows**, **repeating panels**, **changing permissions**, and **responsive resizing by screen width**.
2. Verify conditional visibility support on the **exact Grafana version/instance** before configuring it.
3. Design visibility rules by **view mode, available telemetry sources, or investigation needs**, with clear fallback states.
4. Choose suitable options when native support is absent: **collapsible rows, separate dashboards with data links, variable-driven repeat**, or static layouts with transparent `No data` notices.
5. Understand the boundaries among **dashboard variables**, **queries/transformations**, **access permissions**, and **feature flags**.
6. Test compatibility, performance, accessibility, and provisioning before deploying to production.

> **Principle:** Configure **direct conditional visibility** only after confirming the feature actually exists in your **running Grafana version and dashboard type**. If unavailable, use a verifiable fallback layout. **Never treat an empty query result as a hidden panel.**

## 2. What Does “Conditional Visibility” Mean?

In dashboard design, several superficially similar scenarios use very different mechanisms:

| Need | Example Condition | Intended Outcome |
|---|---|---|
| **View mode** | `view=overview` or `view=details` | Hide extra detail tables in overview mode |
| **Available telemetry sources** | Environment has Loki/Tempo integrated | Show log/trace analysis UI only when available |
| **Variable selection context** | `service=checkout`; resource type is `database` | Swap panel groups to match analyzed entity type |
| **User-selected state** | `show_advanced=true` | Responder actively expands deep diagnostics |
| **List size** | Variable picks one or more `pod` values | Generate repeated panels per selected entity |
| **Screen width** | Desktop vs. narrow viewport | Reflow/responsive layout to stay legible |
| **Data view permission** | Viewer lacks Loki access | Backend **denies queries** by permission; not a UI display condition |

The last three rows are frequently confused. **Repeat panel** generates multiple copies per variable value; **responsive layout** changes arrangement; **RBAC** restricts data access. They do not automatically equate to a rule like “show Trace panel only when `show_traces=true`”.

### 2.1. Distinguishing Four Show/Hide Levels

| Level | Example | Does Panel Vanish from Layout? | Does It Block Data Access? |
|---|---|---|---|
| **Hide values/series** | Filter inside query or transformation | **Not necessarily**; panel may still occupy space | **No** |
| **Collapse row** | User clicks open/close on “Details” group | Hides row contents per UI collapse mechanics; row header remains | **No** |
| **Conditional element visibility** | Show panel only when `view=details` is true | **Yes**, if the instance truly supports that feature | **No** |
| **Permission restriction** | Block user from querying production tenant | UI behavior depends on permissions, but this is **backend protection** | **Yes**, if configured properly in Grafana/backend |

**Warning:** hiding a panel or row does not guarantee sensitive data stays out of **query responses, Inspect, dashboard JSON, links, browser memory, or APIs**. Security must be enforced at **data source, tenant, and access-permission** layers, never via visibility conditions.

## 3. Why Must Features Be Checked by Version?

Grafana evolves quickly: a layout capability may exist only in a new dashboard type, sit behind a **feature toggle**, roll out gradually in a hosted service, require specific edit rights, or be absent in another release. Furthermore, dashboards **provisioned** via JSON/config must use a schema understood by the target instance.

Therefore, never write instructions assuming “every Grafana has a Show/Hide condition button in the same spot”. Menu labels, schemas, and conditional visibility capabilities **must be verified on the target environment**. This lesson deliberately avoids pinning an unverified fixed version number to features not yet confirmed on the learner’s instance.

### 3.1. Five Things to Confirm

1. **Actual running Grafana version:** check product/instance info or authorized admin details. Never infer from screenshots in docs for another environment.
2. **Dashboard type and schema:** does the deployed dashboard format/type support the feature you want? Two dashboard types in the same ecosystem can differ in capabilities.
3. **Enabled features:** is there a feature flag/preview/experimental setting requiring admin activation? Only use flag names verified in docs for your exact version.
4. **Data source/plugin readiness:** are Loki Logs panel, Tempo trace links, visualizations, and required transformations installed and permitted?
5. **Save and deployment workflow:** do UI changes persist, export, and import/provision on other instances with identical behavior?

### 3.2. Distinguishing Three Layers of “Supported”

| Layer | Question to Answer | Example |
|---|---|---|
| **Feature exists in version?** | Does this Grafana version support direct conditional visibility? | Must verify on the running version |
| **Enabled and usable?** | Is the feature enabled for this dashboard type, org, and current permissions? | Version supports it, but UI hides it because it is disabled |
| **Data exists to display?** | Do data source and telemetry return results? | Tempo is not instrumented yet, so no traces exist |

The three answers can differ. For instance, **Grafana supports conditional panel visibility**, yet staging **has no Tempo**; you need an appropriate condition or fallback. Conversely, having **Tempo** does not prove that Grafana version supports hiding panels automatically by variable.

```mermaid
flowchart TD
    A[Want to show/hide panel<br/>conditionally]
    B{Does instance support<br/>native conditional visibility?}
    C[Pick UI/schema-supported rule<br/>and test true/false states]
    D{Need a fallback?}
    E[Collapsible rows<br/>or Overview / Details dashboards]
    F[Repeat by variable if goal<br/>is panel count per entity]
    G[Test permissions, No data,<br/>export/provision, and performance]
    A --> B
    B -->|Yes and enabled| C --> G
    B -->|No / unverified| D
    D -->|Tidy layout| E --> G
    D -->|Repeat entities| F --> G
```

## 4. Foundational Rule: Visibility Differs from Data and Permissions

Before configuring, clearly separate **three types of conditions**:

### 4.1. Visibility Condition

Example: “Show the per-pod p95 latency table only when the viewer selects `view=details`”. This is a **UI requirement**: whether the panel appears in the layout. Implementing it literally requires a verified native/extension mechanism or navigating to another layout.

### 4.2. Query Condition

Example:

```promql
sum by (pod) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

The query may return many, few, or zero series when `service` changes. Still, **the panel can remain visible showing “No data” and occupying its grid slot**. An empty query result **is not equivalent** to hiding a panel.

### 4.3. Authorization Condition

Example: “Staging users must not access production metrics”. This is a **security requirement**, enforced via backend accounts, tenants, datasource permissions, folder/dashboard permissions, and appropriate policies. Changing an `environment` variable, hiding a row, or removing a link does not constitute a security boundary.

**Consequence:** one dashboard may simultaneously need all three: panel **shown only when Details is chosen**, query **filtering the right service**, and backend **blocking unauthorized tenants**. Never substitute one layer for another.

## 5. Designing Sensible Conditions from the User’s Perspective

A system should have rules **easy to explain** to on-call responders, avoiding dashboards where panels appear and vanish mysteriously without explanation.

### 5.1. Checkout Monitoring Dashboard Example

Suppose a dashboard has two modes:

- **Overview:** HTTP throughput, 5xx ratio, p95 latency, queue utilization, and related alert list.
- **Details:** adds error breakdown by route, per-pod p95, timeout logs, trace links, and diagnostic tables.

Conditions can be described **at the design level**:

| Element | Desired Condition | Reason | Fallback If Unsupported |
|---|---|---|---|
| Throughput/5xx/p95 trio | **Always visible** | Primary signals for orientation | Keep panels on the top row |
| Errors by route table | `view = details` | Keep Overview uncluttered | “Details” Row, collapsed by default |
| Timeout logs | `view = details` and Loki configured | Needed only when investigating logs | “Open logs in Explore” link or Logs dashboard |
| Trace analysis | `view = details` and Tempo configured | Avoid empty trace panels where unintegrated | Link to separate dashboard/traces when allowed |
| Per-pod panels | `pod` has selections and user compares pods | Detail granularity varies by service | Repeat panels/rows by verified `pod` variable |
| “Tempo not integrated” notice | Only when needed to explain missing telemetry | Distinguish “no data” from “feature not set up” | Text panel or note in dashboard description |

### 5.2. Conditions You Should Not Infer Implicitly

Never treat “Tempo returned no traces in Last 15m” as “this environment lacks Tempo integration”. That can result from **sampling**, **retention**, **bad query**, **no traffic**, **permissions**, or **ingestion delay**. Likewise, a Loki query returning no `ERROR` logs does not prove Loki is broken. For an “integrated source” condition, rely on **verified capability/configuration**, never inferring backward from an empty query result.

An obscure condition like “hide panel when p95 is below threshold” can also mask baseline signals and make users miss trends. When status represents critical operational data, **keeping the panel visible with its value/thresholds** is usually better than auto-hiding.

## 6. When the Instance Supports Native Conditional Visibility

This section applies **only after verifying** your Grafana version/dashboard type provides a conditional visibility mechanism for the **exact element type** you want to control. There is no universal JSON key or menu label across all versions.

### 6.1. Conceptual Configuration Workflow

1. **Confirm capability:** open a test dashboard on the target instance and check the edit UI of the panel/row/element for visibility conditions. Rely strictly on options actually present, never guessing from another version’s docs.
2. **Identify condition source:** e.g., a Custom `view` variable with `overview` and `details`, or another field/capability genuinely supported by that mechanism.
3. **Create a small rule:** select a test element and configure it to show when `view` is `details` **if the UI supports that comparison**.
4. **Test both branches:** `view=overview` → element disappears; `view=details` → element appears. Watch whether **grid whitespace is reclaimed** or only inner content hides.
5. **Verify dependencies:** datasource filters, queries, and data links do not break when switching modes.
6. **Verify save/load:** save, leave the dashboard, reopen; export/import or provision per process if managed as code.
7. **Verify permissions:** a viewer without edit access sees the intended state; backend still enforces data access control.
8. **Cross-check target instances:** production/staging or differing versions; a feature may work only in a specific dashboard/schema.

### 6.2. Rule Pseudocode — NOT Importable Grafana Config

This is a **design notation**, never paste it as real dashboard JSON:

```yaml
# PSEUDOCODE: not the schema of any specific Grafana version.
dashboard:
  variable:
    name: view
    values: [overview, details]
  elements:
    - id: checkout-summary
      visible_when: always
    - id: checkout-by-pod
      visible_when: "view == details"
    - id: checkout-logs
      visible_when: "view == details AND capability.loki == true"
    - id: checkout-traces
      visible_when: "view == details AND capability.tempo == true"
```

Each condition becomes real configuration only if your **instance’s UI/schema supports those exact operators, variable types, and element types**. Do not assume adding a `visible_when` key to JSON will make Grafana understand it; an instance may **ignore, reject, or represent differently** keys outside its schema.

### 6.3. When Native Mechanisms Have Limitations

Even when conditional visibility options exist, verify specifics:

- Are supported conditions based on **variables**, **field values**, **element state**, or another source?
- Are compound `AND/OR` rules supported, or only single conditions?
- Does it support **panels**, **rows**, **sections**, or only certain element types?
- Does hiding **remove the element from the layout grid** or only hide its visual body?
- When hidden, do queries stop or still run? Never implicitly assume hiding saves backend load.
- Do conditions work in **kiosk, share, embed, snapshot, export**, and provisioned dashboards?

If an essential requirement lacks native support, switch the design to a fallback; **never invent unrecognized JSON keys**.

## 7. Fallback 1: Collapsible Rows — Clear Organization, Not Auto-Hide

A **row** groups related panels under one topic. In Grafana layouts/versions with collapsible rows, users can **expand or collapse** detail sections. This fits signal-rich dashboards where on-call responders do not want to scroll past every panel during triage.

### 7.1. Suggested Structure

```text
Dashboard: Checkout observability

[Always visible]  HTTP requests/s | HTTP 5xx ratio | p95 latency
[Always visible]  Queue utilization | Data collection health

[Row: Errors by route        ▼ collapsible]
    Error ratio by route
    Top error responses

[Row: Logs and traces        ▼ collapsible]
    Loki timeout logs
    Data links to Tempo / trace details

[Row: Resources by pod       ▼ collapsible]
    CPU usage by pod
    Memory usage by pod
```

If your running version lets rows stay **collapsed by default**, the initial layout stays tidy. However, **a collapsed row is not an automatic rule driven by `view`**; users must manually expand/collapse, or version-specific behaviors govern state. Never claim “Loki has no data so the row disappeared automatically” unless a real native condition does that.

### 7.2. When Does the Row Fallback Fit?

- On-call responders want **less visual noise** while keeping a path to details.
- One dashboard needs to serve both **Overview** and **Investigation**.
- The organization runs multiple Grafana versions that all support compatible rows.

**Risk:** while a row is collapsed, viewers may miss important signals inside details. Therefore, primary alerting KPIs and `No data` indicators belong on **always-visible rows**, not solely inside collapsed rows.

## 8. Fallback 2: Split Overview and Detail Dashboards

When two genuinely different layouts are needed, **two purpose-built dashboards** are usually more reliable than one dashboard trying to auto-hide regions with unsupported mechanics.

| Dashboard | Content | When to Use |
|---|---|---|
| **Checkout – Overview** | Throughput, 5xx, p95, queue, source health | General monitoring and pinpointing anomaly timing |
| **Checkout – Details** | Route/pod breakdowns, logs, traces, detail tables | Investigating once a suspect window is found |
| **Checkout – Logs** (if needed) | Loki Explore and deep log filters | Working heavily with logs without slowing Overview |

From Overview, users click a **data link or dashboard link** to Details; pass **service, environment, time range**, and target-matched variable names.

### 8.1. Conceptual Link Example

```text
/d/checkout-details/checkout-details?var-service=checkout&var-environment=prod
```

When creating real links, prefer Grafana options that **preserve current time range and current variables**; do not manually concatenate values containing `&` or `#` without URL encoding. A URL carrying `var-service` **does not grant permission** to access data if the user lacks backend permissions.

### 8.2. Pros and Cons

**Pros:** compatible across more versions, easier to test permissions and query limits, and overview panels do not carry expensive queries. Each dashboard can be version-controlled/provisioned separately.

**Cons:** requires one page transition; requires keeping queries and field conventions aligned so Overview and Details do not define `5xx ratio` or `p95` differently.

## 9. Fallback 3: Repeating Panels or Rows by Dashboard Variable

Grafana supports **repeat panel/row** in supported versions/dashboard types. For example, viewers select `pod` values and the layout repeats a **CPU usage** panel for each pod.

This makes **element count depend on a selection list**, which is not the same as a general boolean rule like `show_logs = true`.

### 9.1. Example: Repeating by Pod

1. Create variable `pod` returning pods for `service="checkout"` and `environment="prod"`.
2. Enable Multi-value if viewing multiple pods, bounding options so hundreds of panels are not generated.
3. Create a CPU usage panel filtering the right pod and labels.
4. If the version supports **Repeat** for that panel type, pick `pod` and set repeat direction/panels per row if offered.
5. Select one, two, and several pods; verify generated panel counts and title/unit consistency.

Illustrative PromQL example:

```promql
sum by (pod) (
  rate(
    container_cpu_usage_seconds_total{
      environment="prod",
      pod=~"${pod:regex}"
    }[$__rate_interval]
  )
)
```

This query yields **CPU cores**, not automatically CPU percentage; choose unit Percent only when dividing by an appropriate capacity/quota. With repeat, ensure each panel reads **the exact pod value** per Grafana’s repeat interpolation instead of generating multiple panels running the same aggregate query.

### 9.2. Limitations to Keep in Mind

- With zero pods selected, repeat behavior varies by version/settings; never rely on “zero panels” as a conditional-hide feature.
- Selecting `All` can expand across dozens/hundreds of pods, making the dashboard heavy and query-intensive.
- Repeat row does not block querying unauthorized data; it only organizes UI.
- Do not repeat **Loki logs** panels solely to simulate log-viewing permissions; backend permissions must still block unauthorized access.

## 10. Fallback 4: Transparent “Unavailable” States Instead of Blind Hiding

A staging environment without Tempo is not a dashboard bug; however, if a panel simply shows `No data`, viewers cannot tell **unintegrated** from **broken signal**.

A sound design provides **capability states**:

| State | Meaning | Suggested Presentation |
|---|---|---|
| **Integrated + has data** | Datasource/telemetry active in query scope | Enable investigation; link to Explore/traces |
| **Integrated + no results** | Query returns no series/traces in selected range | Show `No data`; check time range, labels, sampling, ingest |
| **Not integrated** | Environment lacks this source configured | Note “Logs/Traces not configured for this environment” |
| **Insufficient permissions** | Viewer not permitted to query datasource/tenant | Show appropriate permission info without bypassing controls |
| **Source error** | Datasource unreachable, auth failure, query error | Show source error status, investigate pipeline |

Without native hide support, a **guiding Text panel** or **labeled dashboard link** helps viewers understand environment capabilities far better than an unexplained empty panel. Even with conditional hide, keep a **clear signal explaining why a source is absent**, especially for critical telemetry.

### 10.1. Why Filters/Transformations Should Not Simulate Panel Hiding

A query filtering `environment=prod` while the user picks staging may return empty. Transformation `Filter data by values` may drop all rows. Yet **the panel container and query cost may remain**. Replacing `No value` with an empty string does not remove the panel from the grid either.

Never treat a panel having no value, no legend, or a transparent background as proof that **conditional visibility** worked. Test actual UI state: is the panel still in the layout tree, taking grid space, in keyboard navigation, and running queries?

## 11. Dashboard Variables: Use for View Mode, Do Not Abuse as App Logic

Suppose you create a Custom variable `view` with two values:

```text
Name:   view
Values: overview,details
Default: overview
```

This is an **explicit user input**. If the instance supports native variable-based conditional visibility, `view` can drive UI-supported rules. If **unsupported**, the variable merely holds a selection and **does not hide/show panels automatically**; you need collapsed rows or navigation to a Details dashboard.

### 11.1. Distinguishing Layout-Control Variables from Data-Filter Variables

| Variable | Role | Used in Queries? | Layout Effect Without Native Hide? |
|---|---|---|---|
| `view` | Overview/Details mode | Not required; best kept as UI metadata | **Does not auto-hide anything** |
| `service` | Select service to observe | Yes, matching real labels | Changes data only |
| `environment` | Select environment | Yes, per permissions/tenant | Changes data only |
| `pod` | Select one/many pods | Yes | Can drive **repeat** if configured |
| `datasource` | Pick data source when plugin supports | Possibly | Does not prove telemetry source is integrated |

Data-filter variables may be formatted differently in PromQL/LogQL (`=~"${service:regex}"` for Multi-value). Inspect actual sent queries via Query Inspector; **bad filters should never be fixed by hiding the whole panel**.

### 11.2. Never Use Variable State as “Permission”

A user can edit `var-environment=prod` in the URL or change dashboard variables to other values. Therefore, “show traces only when `show_traces=true`” is **interaction design**, not an access control enforcing who may read traces. Authorization belongs at data source/tenant/backend and appropriate folder/dashboard permissions.

## 12. Integrated Prometheus, Loki, and Tempo Scenario

**Hypothetical context:** the `checkout` service runs in `prod` and `staging`. Both have Prometheus metrics; only `prod` has Loki and Tempo fully configured. On-call responders want one operational dashboard across both environments.

### 12.1. Always-Visible Metrics Section

HTTP requests/s:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="${environment}"
    }[$__rate_interval]
  )
)
```

HTTP 5xx ratio:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="${environment}",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="${environment}"
  }[$__rate_interval])
)
```

These metrics/labels are **illustrative**; verify in Explore. HTTP 5xx ratio returns **0–1** when the denominator is valid; matching Grafana unit is Percent (0.0–1.0). Do not turn `No data` into 0% errors if staging lacks instrumentation or scrape.

### 12.2. Logs Section Only When Useful

A LogQL query finding timeout logs:

```logql
{service="checkout", environment="${environment}"} |= "timeout"
```

This is a **log query**, suited for Logs visualization/Explore. If prod has Loki while staging does not, make the choice explicit:

- **Native:** show/hide the logs block by verified capability **only if the actual feature/condition is supported**.
- **Fallback:** put a collapsible Logs row or separate Logs dashboard; on staging explicitly note “Loki not integrated” instead of assuming zero errors.
- **Avoid:** running an empty query on staging and using a transformation to blank out panel contents while calling it visibility control.

### 12.3. Traces Section with Tempo

Example searching service traces via TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Traces may be sampled, delayed, or past retention. **Zero trace results** does not prove Tempo is unintegrated or that the service had no requests. To open a specific request, follow a `trace_id` link from logs/exemplars if supported by telemetry and plugins; verify trace search/drilldown against your actual plugin version.

### 12.4. Proposed Layout Architecture

```mermaid
flowchart TD
    A[Checkout Dashboard<br/>service + environment + time]
    M[Metrics summary<br/>Prometheus, always visible]
    D{Native visibility<br/>and capability confirmed?}
    L[Logs block / Loki]
    T[Traces block / Tempo]
    R[Fallback: collapsed row<br/>or Details dashboard]
    A --> M
    A --> D
    D -->|Yes| L
    D -->|Yes| T
    D -->|No| R
    L --> E[Explore / investigation]
    T --> E
    R --> E
```

This diagram shows **design choices**, not an assertion that any arbitrary Grafana screen supports every branch. When linking to another dashboard, always verify **time range**, variable names, real labels, and viewer query permissions.

## 13. Conditional Visibility and Query Performance

A dashboard with 30 Loki/Tempo panels can become heavy if all fire queries while the responder only views three KPIs. However, **hiding a panel does not guarantee queries stop running**. Depending on renderer/version/plugin and widget management, queries may execute, cancel, or defer differently. **Measure/verify with Grafana and backend tools** whenever performance matters.

### 13.1. Verify Instead of Assuming

1. Record dashboard load time, request count, and datasource load in Overview mode.
2. Switch to Details or expand a row; watch actual triggered queries via Query inspector/backend telemetry.
3. Check refresh interval, dashboard time range, and heavy sources (Loki wide log scans, broad TraceQL searches).
4. Test hidden/collapsed states: do queries actually decrease?
5. If not, consider a **separate Details dashboard** to isolate heavy queries instead of relying on hiding.
6. Bound Multi-value/`All`, repeated panels, and returned rows; never use visibility state as a substitute for query limits.

### 13.2. Design Criteria

| Situation | Usually Sensible Design |
|---|---|
| Overview opened frequently | Put only key KPIs and lightweight queries on the front page |
| Resource-heavy log/trace queries | Open on demand via Explore links or Details dashboard |
| Many constantly changing pods | Bounded variable repeat or Top N Table |
| Fixed wall monitor | Stable layout, clear colors/thresholds, never hide critical signals |
| Mobile users | Test responsive layout on narrow screens; do not confuse with feature conditions |

## 14. Provisioning and Pre-Release Compatibility Checks

### 14.1. Do Not Save an Imaginary JSON Key Hoping It “Just Works”

When dashboards are managed via **provisioning or dashboard-as-code**, every conditional visibility property must come from a **supported schema and feature**. If the running version lacks support, adding an arbitrary field like `visible_when` (from section 6 pseudocode) **will not enable the feature**.

Recommended management steps:

1. Record **Grafana version, dashboard type, feature states, and plugins** of the target environment.
2. Build a test dashboard with a single visibility condition.
3. Save/export config as supported by Grafana to see how that version **actually** represents the rule.
4. Commit the exported/verified config to version control, reviewing JSON/schema changes, queries, and permissions.
5. Import/provision on a staging instance with **matching compatible version/config**, testing both branches of the condition.
6. Confirm the next sync cycle does not overwrite UI behavior unexpectedly.
7. Prepare a clear **fallback**: collapsed rows or two separate dashboards where an environment lacks the feature.

### 14.2. Do Not Confuse Preview with Stability Guarantees

If a capability is in **preview/behind a feature toggle**, not guaranteed across every instance, or incompatible with existing provisioning pipelines, the ops team should check:

- Is enabling that feature permitted in production?
- Is there a rollback mechanism or fallback dashboard?
- Does the UI work in viewer/kiosk/embed modes?
- Are there limits on dashboard export/import or version upgrades/downgrades?
- Is someone assigned to re-test after every upgrade?

Never rely on an unverified visibility mechanism as the **sole dependency** for on-call responders to spot lost telemetry or system failures.

## 15. State Testing Matrix

Suppose a project has `view=overview/details` and environments `prod/staging`:

| Case | Telemetry Sources | Expected Display | What Must Be Checked |
|---|---|---|---|
| Overview + prod | Full Prometheus, Loki, Tempo | KPIs always visible; details hidden/collapsed per design | Can open Details preserving time range |
| Details + prod | Full | Logs/traces/pod breakdown accessible | Right service, right permissions, searchable data |
| Overview + staging | Prometheus only | KPIs still visible; logs/traces status explained | Do not mistake “unintegrated” for “zero errors” |
| Details + staging | Prometheus only | Clear fallback, no broken links or wrong tenant | Alternative guidance when log/trace queries unavailable |
| Viewer lacks Tempo access | Tempo has data but viewer unauthorized | UI gives clear notice, backend blocks access | UI hiding is not a security condition |
| Tempo source temporarily down | Integrated but failing | Shows error/freshness, not “uninstalled” | Distinguish capability from health |
| Mixed Grafana versions | Native rule unsupported on one instance | Chosen fallback works smoothly | No incompatible schema |
| Selecting All pods | Very high series/pod count | Panel/query count bounded | Repeat does not overload |

### 15.1. UI and Data Verification Checklist

- [ ] Checked **version, dashboard type, feature flags, plugins** on target instance?
- [ ] Separated **UI conditions**, **data filters**, and **access permissions**?
- [ ] If using native visibility, tested **true/false** and checked **layout gaps**?
- [ ] If unsupported, used collapsed rows/separate dashboards instead of faking with No data?
- [ ] Missing-data/source-health KPIs remain visible to on-call responders?
- [ ] `view`/`environment`/`service`/`pod` have distinct roles and interpolate queries properly?
- [ ] Switching Overview → Details preserves **From/To**, timezone, and needed variables?
- [ ] Backend/tenant permissions still protect data when URL/variables are modified?
- [ ] Compared query counts/load times to know whether hide/row collapse actually saves load?
- [ ] Tested accessibility, keyboard navigation, and mobile/kiosk when applicable?
- [ ] Dashboard JSON/provisioning exported and tested on the target version?
- [ ] Fallback ready if a preview feature is disabled or another Grafana version lacks support?

## 16. Hands-On Exercise: Designing a Flexible Dashboard for Two Environments

**Hypothetical context:** an SRE team manages `checkout` in `prod` and `staging`. Prod has Prometheus/Loki/Tempo; staging only instruments metrics. The team operates two Grafana instances with different layout capabilities. The mission is a **lean Overview**, **informative Details**, without masking missing telemetry or depending on unverified features.

### Part A — Feature Survey

1. Identify version, dashboard type, plugins, and enabled features on **each instance**.
2. Create a test dashboard with a text panel named `Visibility test`. If the UI offers variable-based conditional visibility, test with `view=overview/details`. If not, **do not** enter `visible_when` pseudocode into JSON.
3. Record results: does the panel vanish from the grid or only hide its contents? Does it survive reload/export?
4. Choose a **fallback** deployable on both instances.

### Part B — Designing the Overview Area

5. Create Time series `HTTP requests/s` and `5xx ratio` from Prometheus; optionally add p95 if the app exports a matching histogram.
6. Set units `requests/s` and `Percent (0.0–1.0)` matching the query; do not multiply by 100 twice.
7. Add a **metrics freshness** metric/signal to distinguish No data from genuine 0.
8. Ensure critical metrics stay visible when `view=details` is picked or rows are collapsed.

### Part C — Designing the Details Area

9. Add an errors table by route/pod, Loki Logs query, and data link to Tempo when data exists and viewing is permitted.
10. If native visibility is supported, configure a **verified** condition so details appear only in the intended state; test both branches.
11. If unsupported, create a collapsible **“Detailed Investigation”** row or a separate **“Checkout – Details”** dashboard.
12. Add a clear notice when `environment=staging` lacks Loki/Tempo. Never treat empty results as “no errors”.
13. If repeating panels by `pod`, test selecting one, two, many pods, and `All`; cap counts reasonably to avoid excessive queries.

### Part D — Operational Testing

14. From a spike on Overview, open Details with the **exact absolute range** and `service/environment` variables; locate timeout logs and trace ID if available.
15. Test with a viewer account lacking production data source rights: modifying URL/variables must remain blocked.
16. Simulate temporary Loki disconnect on prod: show **source error** rather than saying “Loki not integrated”.
17. Measure load time and query count when rows collapse/expand or visibility conditions toggle.
18. Save/export dashboard per process, test import/provision on the target instance, and document the chosen fallback.

### Pass Criteria

| Competency | Evidence |
|---|---|
| Conceptual distinction | Explains how native visibility differs from filters/No data/repeat/collapse/RBAC |
| Version check | Records version, dashboard type, feature/plugin status |
| Condition design | Understands Overview/Details conditions are **UI requirements** |
| Fallback | Working collapsed rows or separate dashboard when native hide is absent |
| Metrics | Accurate Prometheus queries and units without masking missing telemetry |
| Logs/traces | Recognizes Loki/Tempo may lack data due to deployment, permissions, sampling, or ingest |
| Data links | Preserves service, environment, time range on drilldown |
| Security | Checks datasource/backend permissions rather than relying on hiding |
| Performance | Does not assume hidden elements stop querying |
| Provisioning | Config uses schema supported by target version, with fallback |

## 17. Self-Check

1. A Prometheus panel returns `No data` after switching the `service` variable. Can we conclude the panel was “conditionally hidden”?
2. `view=details` is a Custom variable. When the Grafana version lacks variable-based visibility conditions, does it automatically make a row disappear?
3. How do collapsed rows and native conditional visibility differ?
4. Why should **repeat panel by pod** not be used as a generic way to toggle a Logs section on/off?
5. Prod has Tempo, yet a query finds no traces in 10 minutes. Can we conclude Tempo is not integrated?
6. Does hiding a panel with sensitive data replace datasource/tenant permissions?
7. Why should Overview and Details dashboards preserve an **absolute time range** when investigating a past incident?
8. If a schema does not support `visible_when` (this lesson’s pseudocode), should you add that key to provisioning JSON?
9. When a panel is hidden, can you assume by default that the backend stops receiving queries?
10. When upgrading Grafana, what should you check beyond “do panels still show up?”

**Hints:** (1) no, that is just a query result; (2) no; (3) collapsed is a manual/toggleable UI group, while native visibility is a rule used only when supported; (4) repeat scales panel count by selection list; (5) no—also consider sampling/retention/permissions/time range; (6) no; (7) keeps the exact incident timeframe; (8) no; (9) no; (10) features, schema, query lifecycle, permissions, data, links, layout, and provisioning.

## 18. Key Takeaway

**Configuring conditional visibility by version features** means building flexible dashboards **grounded in verified capabilities of your running Grafana**, not imagined buttons or JSON keys assumed to exist everywhere. Separate **element show/hide**, **data filtering**, **repeat**, **row collapse**, **responsive layout**, and **authorization**. If your instance supports native visibility, test conditions, true/false states, layout reflow, and export/provisioning. If not, use **collapsible rows or Overview/Details dashboards with data links**, and surface missing telemetry transparently instead of letting empty panels “disappear”. Whatever approach you pick, Prometheus/Loki/Tempo queries must preserve accurate units and timing, permissions must stay enforced at the backend, and compatibility must be verified across upgrades and provisioning.
