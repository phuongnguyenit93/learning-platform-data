# Using Library Panels When Appropriate and Checking Support Scope

## 1. Scenario: One Metric, Multiple Dashboards, Diverging Copies

An operations team for an e-commerce platform maintains three Grafana dashboards:

- **Checkout Overview**: on-call responders monitor HTTP 5xx error ratio, latency, and traffic.
- **Payment Operations**: the payments team observes the same error ratio alongside payment gateway and provider metrics.
- **Incident Investigation**: the SRE team looks for error trends while investigating an incident.

Initially, all three dashboards had the panel `Checkout · 5xx ratio (5m)` copied via Duplicate/Copy. Months later, the team updated the calculation on the first dashboard to handle a new metric label, but forgot to update the other two copies. As a result, three identical-looking panels returned three different numbers, leaving responders unsure which one to trust.

A **Library panel** helps manage **a single panel definition referenced by multiple dashboards**. When that definition is edited and saved, dashboards using it receive the shared change. However, thoughtless use of library panels can also spread mistakes to many places, or break panels when a target dashboard lacks variables, data sources, or access permissions.

This lesson belongs to the **Dashboard Reuse** chapter in the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module focuses on designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Skills in **Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning** provide the context to decide how to reuse and verify correctness.

### Learning Objectives

After this lesson, learners can:

1. Explain the differences between **library panels**, **copy/duplicate panels**, **dashboard templates**, and **query result sharing**.
2. Choose properly when to use a library panel versus creating an independent panel.
3. Create a library panel from a verified panel, name it, and save it in an appropriate folder.
4. Add the same library panel to another dashboard and verify definition synchronization.
5. Test changes in a controlled way, knowing when to **Unlink** or **Replace**.
6. Verify dependencies on dashboard variables, data source UID, metric/log schema, time range, links, and plugins.
7. Understand permission limits, folder scope, Grafana organizations, and external sharing.
8. Distinguish reusing configuration from reusing **query results**.
9. Assess risks during export/import, provisioning, backup, and cross-environment migration.
10. Build a test suite and release workflow for shared library panels.

> **Principle:** Turn a panel into a shared asset only when there is **shared metric meaning, a clear input contract, and an accountable owner for changes**. Being able to “add the panel” does not guarantee the target dashboard calculates correctly, displays properly, or has access permissions.

## 2. What Is a Library Panel and What Does It Share?

A **library panel** is a panel definition managed so that it can be used across multiple dashboards. According to current Grafana documentation, changes to a library panel **propagate to all instances using** it.

A regular panel includes elements such as:

- A query or list of queries to a data source.
- Visualization type: Stat, Time series, Table, Logs, etc.
- Transformations processing data frames.
- Standard options: units, decimals, display names.
- Thresholds, value mappings, and field overrides.
- Title, description, legend, data links, or other options depending on visualization/version.

When converted into a library panel, the shared definition is stored as a **library resource**; dashboards contain a reference to it. Do not treat a library panel as merely a Copy button, and do not treat it as a new telemetry source.

### 2.1. Reference Model

```mermaid
flowchart TD
  L["Library panel<br/>Checkout · 5xx ratio"] --> A["Dashboard A<br/>Checkout Overview"]
  L --> B["Dashboard B<br/>Payment Operations"]
  L --> C["Dashboard C<br/>Incident Investigation"]
  PA["Prometheus datasource"] --> L
  VA["Variables per dashboard"] --> A
  VA --> B
  VA --> C
  G["Permissions + time range + dashboard settings"] --> A
  G --> B
  G --> C
```

The diagram is a conceptual model: a library panel shares the **definition**, while each dashboard has **its own context**. Drawing a single arrow to Prometheus does not mean dashboards share one response or cache.

### 2.2. What Must Be Treated as *Shared*

In principle, changes belonging to the library panel definition—queries, transforms, visualization options, field config—must be treated as **changes with multi-dashboard scope**.

For example:

1. The library panel calculates the 5xx ratio for `checkout`.
2. An engineer changes the query from a 5-minute window to a 30-minute window.
3. Other dashboards using the panel can show 30-minute values once the change is saved/applied.
4. Viewers see different numbers than before even without editing their dashboard.

Therefore, changing a library panel's calculation or thresholds must be reviewed like changing a **shared API**.

### 2.3. What Is Not *Shared* by Default

Do not assume a library panel automatically supplies or synchronizes:

- Each dashboard's `service`, `environment`, `cluster` variable lists.
- The time range selected by viewers on each dashboard.
- Data source endpoint, UID, token, and tenant headers.
- Folder/dashboard permissions or data source read permissions.
- Required plugins if the visualization uses an add-on plugin.
- Metrics/log labels and semantic conventions in the backend.
- Separately operated alert rules/notification policies.
- Precomputed/cached query results to avoid hitting the backend again.
- Target dashboard layout items, group ordering, or tab/row states.

The behavior of individual panel options can vary by Grafana version; verify on the deployed instance rather than inferring from feature names.

## 3. Distinguishing Library Panels from Other Reuse Methods

| Approach | What Is Reused? | When Source Is Edited | Best Suited When |
| --- | --- | --- | --- |
| **Library panel** | Shared panel definition | Referencing locations receive the change | Multiple dashboards need the exact same query/representation |
| **Duplicate / Copy panel** | Copy of definition at copy time | Copies do not auto-update | Independent edits are needed |
| **Import/export dashboard** | Dashboard and configuration in artifact | Future changes do not auto-sync | Environment creation, backups, initial templates |
| **Dashboard links / data links** | Navigation path, optionally carrying context | Does not share panel definition | Avoiding crowded panels and linking to deep-dive pages |
| **Repeating panel** | One template panel generating panels per variable | Source panel changes affect repeats in dashboard | Comparing instances/services within one dashboard |
| **Dashboard data source (`-- Dashboard --`)** | Query results already present in a dashboard, per Grafana capabilities | Does not replace cross-dashboard library panels | Reducing duplicate queries within the same dashboard |
| **Provisioning/as-code** | Versioned dashboard/resource declarations | Changes roll out via CI/CD/provisioning | Environment governance and change review |

### 3.1. Duplicate Is Not a Library Panel

Duplicate copies an existing panel into a separate panel that can be edited without changing other copies. This is great for experiments or specialized dashboards. Once copied, however, never refer to those copies as “sharing one definition”.

### 3.2. Library Panel Does Not Mean Shared Query Result

Three dashboards referencing the same library panel may still execute three separate queries when users open all three dashboards. Sharing a definition **does not create a shared cache** and does not automatically reduce load on Prometheus/Loki/Tempo.

Grafana has a special `-- Dashboard --` data source to reuse another panel's result within **the same dashboard** within its limits. That is a different mechanism from library panels; do not rely on it assuming data frames are shared across dashboards.

### 3.3. Repeating Panels Are Not Multiple Independent Library Panels

Panel repeats generate display instances per selected variable value, and generated panels have their own editing/layout constraints. They serve **dynamic behavior within one dashboard**, not shared definition governance across multiple dashboards.

## 4. When Is a Library Panel Truly Appropriate?

A strong candidate satisfies several conditions simultaneously:

1. **Same question:** multiple dashboards genuinely need to answer an identical question, e.g., “what is the current checkout 5xx ratio?”.
2. **Same definition:** formula, counter labels, unit, calculation window, and thresholds match.
3. **Standardized inputs:** dashboards have compatible variables/data sources.
4. **Changes should stay synced:** fixing one place should fix all consuming places.
5. **Clear owner:** a team is accountable for queries, SLO/thresholds, and testing.
6. **Supported scope:** dashboards reside in a supported organization/instance and library panel rendering context.

Good examples:

- A Time series `Checkout · 5xx ratio (5m)` used in both operations and incident dashboards.
- A Table `Top payment error codes` sharing the same log/metric schema across multiple payments team views.
- A panel `Queue backlog by topic` where multiple dashboards need the exact same calculation and formatting.
- A panel `SLI latency burn` centrally managed by SRE with genuinely shared SLO/thresholds.

### 4.1. Signs to Avoid a Library Panel

Do not choose a library panel by default if:

- Dashboard A uses p95 while B uses p99.
- Dashboard A uses 5 minutes while B must use 30 days.
- Staging and production have different metric schemas despite identical panel names.
- One team needs a 2% threshold while another needs 0.2%.
- One panel must query by specific `instance` while another aggregates the whole service.
- There are significant differences in label naming/semantics.
- Users must edit independently to experiment without impacting elsewhere.
- The intended distribution method does not support library panels, such as externally shared dashboards under current limitations.

In these cases, use separate panels, split into **two well-defined library panels**, or use data links to a dedicated dashboard.

## 5. Decision Matrix: Library or Copy?

| Scenario | Preference | Rationale |
| --- | --- | --- |
| Same 5xx calculation across internal dashboards | **Library** | Prevents query divergence |
| One team needs different thresholds from another | Copy or different library | Semantics are not truly shared |
| Reuse full dashboard layout | Dashboard import/template | Library only reuses panels |
| Only need to open a deep-dive page | Panel/data link | Reduces panel count |
| Testing a new query in staging | Separate copy/clone | Avoids changing all consumers |
| Multiple regions from a Multi-value variable | Repeat as needed | Reuses template panel within same dashboard |
| Same visualization but each dashboard uses a different data source | Carefully evaluate dependency contract | May need data source variable/specific adapters |
| Externally shared public dashboard | Do not rely on library | Externally shared dashboards do not support library panels per current docs |
| Moving dashboard to another Grafana instance | Verify library migration | Dashboard JSON alone should not be assumed sufficient for library references |
| Two panels share only colors and layout | Copy styles/standardize guidelines | No need to force shared queries |

### 5.1. A Quick Decision Question

“If I edit this query today, **do I want every dashboard using this panel to change with it?**”

- **Yes, because of a shared measurement contract:** consider a library panel.
- **No, because each dashboard has different business logic:** use separate panels.
- **Unclear:** do not put it in the library yet; define the metric contract and owner first.

## 6. Designing the Reuse “Contract” Before Creating a Library Panel

A shared library panel acts like a component with **inputs**, **outputs**, and **constraints**.

Illustrative contract:

| Element | Convention |
| --- | --- |
| Library name | `Common / Checkout / 5xx ratio / 5m / v1` |
| Owner | SRE Checkout |
| Data source | Prometheus datasource with specified UID or data source variable |
| Metric | `http_requests_total` |
| Required labels | `service`, `environment`, `status` |
| Dashboard variables | `service`, `environment` |
| Time window | 5-minute rate or `$__rate_interval` per documented convention |
| Output | Ratio on 0–1 scale, displayed as percentage |
| Reducer/visualization | Time series or Stat, clearly described |
| Thresholds | Derived from SLO/runbook, not edited arbitrarily |
| Links | Target dashboard exists and variables map properly |
| Permissions | Viewers have access to dashboard, library panel, and Prometheus |
| Scope | Verified internal dashboards |

**Note:** library naming can follow organizational policy; this string is an example. Appending “v1” helps when breaking changes occur, though renaming alone does not provide semantic versioning.

### 6.1. Why Document the Contract?

If a dashboard uses variable `app` instead of `service`, a panel query containing `${service}` may fail to resolve to the right value. The dashboard appears to have the same panel yet returns No data or queries unintended targets.

### 6.2. Handling Differences

- Standardize variable names/values/semantics across dashboards.
- Create separate library panels when definitions differ.
- Use dashboard data links to open a canonical view instead of copying panels.
- Move key calculation logic into **recording rules** or a shared metric contract layer where appropriate; library panels only align UI/queries, not telemetry standardization.

## 7. Prometheus Example: Sharing an Error Ratio Panel

Suppose the application emits the counter:

```text
http_requests_total{
  service="checkout",
  environment="prod",
  status="500"
}
```

Target dashboards provide `service` and `environment` variables, potentially Multi-value. Illustrative query:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      status=~"5.."
    }[5m]
  )
)
/
clamp_min(
  sum(
    rate(
      http_requests_total{
        service=~"${service:regex}",
        environment=~"${environment:regex}"
      }[5m]
    )
  ),
  1e-9
)
```

### 7.1. Units Must Match Results

The ratio above is a **0–1 ratio**, e.g., `0.025` equals `2.5%`. Choose Grafana Unit **Percent (0.0–1.0)**, not Percent (0–100) unless multiplied by 100.

### 7.2. Zero Traffic Is Not Healthy

Using `clamp_min` only prevents arithmetic division by zero. If the denominator has zero traffic, the query may yield `0`, which does not reflect service health. For critical panels, design a dedicated minimum volume condition or No data/unknown state; do not map every `0` to green.

### 7.3. All/Multi-Value Must Be Tested

The `:regex` modifier escapes and joins values for use in regex label matchers. However, custom `All value` definitions, label groupings, and query cardinality must be tested on target dashboards. Do not assume a query is right just because it reports no syntax error.

### 7.4. Fixed 5-Minute Window or `$__rate_interval`?

A fixed 5-minute panel has clear, consistent meaning across dashboards; `$__rate_interval` adapts better to data/scrape intervals and time ranges, yet results can shift with context. Lock down one convention; switching between the two is a **semantics** change requiring review.

### 7.5. All Consumers Must Use the Same Definition

If the Payment dashboard wants to count only `status=~"5.."` while Checkout wants to include business error `payment_declined`, the two metrics are **not equivalent**. Do not force them into a shared library panel just because both titles say “Error rate”.

## 8. Loki and Tempo Examples: When Reuse Carries Higher Risk

A Logs panel can query Loki using variables:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"} |= "error"
```

Such a configuration can be reused across dashboards **if** Loki labels, log formats, tenants, time ranges, and permissions align. However, different teams' logs may use different severity fields (`level`, `severity`, logfmt, JSON), so a generic keyword query can miss errors or catch false positives.

### 8.1. Cases Where a Logs Panel Is Unsuitable

- Team A treats `ERROR` as severity in structured metadata.
- Team B logs JSON containing `level="error"`.
- Team C logs only unstructured exception stack text.
- Team D has a different retention or tenant policy.

A single Logs library panel may return inconsistent data. Standardize logging first or create separate panels per schema.

### 8.2. Tempo Trace Links Require Compatible Backends

If a panel contains data links to Tempo, dashboards reusing the panel must have a Tempo data source and appropriate permissions; a trace ID may not exist due to sampling/retention. A library panel does not create traces, nor does it auto-configure Loki Derived fields or Tempo Trace-to-logs.

### 8.3. Transformations Are Part of the Contract

A panel using Join, Group by, Reduce, Organize fields, or Calculated field depends on the input schema. The same library panel can break on a target dashboard if labels/field names change. Inspect **Panel Inspect → Data/Query** alongside the visual output to see whether errors stem from the query or the transform.

## 9. Naming, Description, and Folders to Avoid a “Junk Library”

A library panel should be easy to find and also convey its intended scope. Suggested convention:

```text
<team-or-domain> / <signal-or-service> / <metric> / <window> [<status>]

Common / Checkout / HTTP 5xx ratio / 5m
Common / API / Request rate / 5m
SRE / Database / Connection utilization
Payment / Upstream gateway errors / 15m
```

You do not need to stuff every detail into the name, yet avoid:

- `Test 1`, `Copy of panel`, `My favorite`.
- `Latency` without service/percentile/window.
- `OK status` without describing conditions.
- Two library panels with identical names yet different semantics.

### 9.1. Use Folders by Ownership and Permissions

Grafana allows storing library panels in folders under the same governance system as dashboards. Folders can organize by team/service and manage permissions per org configuration.

Suggestions:

- `SRE Shared Panels`: core metrics used by multiple teams.
- `Checkout Team`: internal panels.
- `Payment Team`: specialized queries.
- `Deprecated`: lifecycle management location if process allows, though do not assume moving folders auto-migrates consumers.

### 9.2. Descriptions Must Answer Three Questions

- What does it compute? Query, reducer, unit, time window.
- Where is it used? List of dashboards/consumer groups.
- Who is responsible? Owner or review group.

This prevents editors from altering a shared panel's thresholds without knowing the impact scope.

## 10. Creating a Library Panel from a Verified Panel

According to current Grafana guidance, the basic UI flow:

1. Open the dashboard containing the panel to share.
2. Select **Edit**.
3. Hover over the panel to reveal the actions menu.
4. Choose **More → New library panel**.
5. Enter a clear **Library panel name**.
6. Choose the appropriate **Save in folder**; note that the root folder may be the default.
7. Select **Create library panel**.
8. **Save the original dashboard** to persist converting the panel to a library panel.
9. Exit Edit and verify the panel still queries/displays properly.

### 10.1. Saving the Dashboard Is Crucial

When creating a library panel, the panel on the original dashboard is **converted into an instance of the library panel**. Grafana documentation requires saving the original dashboard afterward. Do not simply see the creation notification and leave the page without saving.

### 10.2. Check Before Creating

- Query and datasource are accurate (not staging pretending to be production).
- Thresholds/units/reducers/transformations are reviewed.
- Title/description are clear.
- Variables have a contract.
- Data links contain no tokens or environment-specific URLs.
- Ownership/folder will not block other teams from reading it.

## 11. Adding a Library Panel to Another Dashboard

Current UI flow:

1. Open the target dashboard and enter **Edit** mode.
2. On an empty dashboard, choose **Use library panel** when adding a panel; on a populated dashboard, add an element/panel and choose library panel per your version's UI.
3. Search by name or filter in the **Add panel from panel library** pane.
4. Select the library panel.
5. **Save the target dashboard**.
6. Verify charts, queries, variables, links, and permissions using a Viewer account per policy.

### 11.1. Same Panel Definition, Not Necessarily Same Values

Dashboard A selects `environment=prod`, while dashboard B selects `environment=staging`. If the query uses the corresponding variable, the two instances can display two different values. This can be the right behavior, provided viewers understand the context.

Do not interpret “same library panel” as “everywhere must always show the exact same number”.

### 11.2. If the Panel Returns No Data

Before editing the shared query, check:

- Does dashboard B have `service` and `environment` variables?
- Do variable values match actual labels in the backend?
- Does the datasource UID exist and match?
- Is the query restricted by time range/permissions?
- Are logs/metrics actually collected in environment B?
- Do data links point to the right source?

If only dashboard B fails, do not rush to edit the library definition and break A/C.

## 12. Understanding Change *Propagation*

A library panel is a **shared mutable resource**. Someone with permission to edit a library panel can affect multiple dashboards.

Example:

```mermaid
sequenceDiagram
    participant E as Editor
    participant L as Library panel
    participant A as Dashboard A
    participant B as Dashboard B
    E->>L: Edit query / thresholds
    E->>L: Save changes
    L-->>A: Updated definition
    L-->>B: Updated definition
    A->>A: Query in context A
    B->>B: Query in context B
```

### 12.1. Small Changes Can Be Big Changes

| Change | Potential Impact |
| --- | --- |
| Editing text in Title | Updates wording/labels across multiple dashboards |
| Changing Colors/Thresholds | Changes alert perception |
| Changing reducer Last → Mean | Changes Stat meaning |
| Changing rate 5m → 30m | Changes incident detection window |
| Changing service label | Can cause No data in many places |
| Adding Transform | Can drop fields or change units |
| Changing Data link | Can open wrong dashboard/tenant |
| Changing Data source | Can switch environment/permissions |

All changes that could affect semantics must be reviewed like a shared change, even if the UI takes only a few clicks.

### 12.2. Save, Refresh, and Cache

After editing, open dashboards may need a reload/refresh to display the new definition, depending on version/caching. Do not use an un-reloaded tab as evidence that changes did not propagate.

### 12.3. Do Not Edit Production Directly to Experiment

When making risky changes, use a panel copy or test/staging library panel, verify the consumer matrix, and only then update the production resource.

## 13. Unlink: Detaching One Instance from the Library

**Unlink library panel** is used when you want one dashboard to customize a panel independently **without affecting** other dashboards using that library panel.

UI flow per current documentation:

1. Open **Dashboards → Library panels**.
2. Select the panel and inspect the dashboards using it.
3. Open the dashboard to detach.
4. Choose **Edit**, hover over the panel, and open the menu.
5. Choose **More → Unlink library panel**.
6. Confirm **Yes, unlink**.
7. **Save the dashboard**.
8. Edit the panel independently and test that other dashboards remain unchanged.

### 13.1. Unlink Is Not Delete

Unlink detaches one instance on a specific dashboard. Other dashboards can still reference the original library panel. Never delete the library resource just so one dashboard can customize it separately.

### 13.2. When to Unlink?

- Dashboard B needs different queries/thresholds from A/C.
- A group wants to trial a long-running variant.
- A panel is migrating to a new telemetry schema in only one environment.
- A specific data link needs internal info that should not propagate to every consumer.

Document the reason for detaching and the new owner so the standalone panel is not forgotten later.

## 14. Replace: Swapping a Referenced Library Panel

Grafana provides **Replace library panel** to switch an instance using library X to library Y.

Use when:

- Migrating from an old version to a tested new version.
- Gradually moving a group of dashboards to a new query contract.
- Replacing an outdated visualization with a maintained resource.

Procedure:

1. Locate X in **Dashboards → Library panels** and inspect consuming dashboards.
2. Open a consumer dashboard.
3. Edit → panel menu → **More → Replace library panel**.
4. Select library panel Y.
5. Save the dashboard.
6. Verify queries/variables/data source/links on the updated dashboard.
7. Repeat for remaining consumers per plan.

**Replace does not automatically guarantee Y is equivalent to X.** Check time windows, units, thresholds, and data frame schemas.

## 15. Delete: Managing Lifecycle Carefully

The **Dashboards → Library panels** page lets you view the list, search, filter by folder/type, and see usages. Documentation also describes the Delete action.

Before deleting a library panel:

1. Inspect the list of dashboard consumers.
2. Contact the owner and verify no need remains.
3. Replace or Unlink instances that must be preserved.
4. Check affected dashboards after the change.
5. Back up information/configurations per workflow.
6. Delete only when authorized and without breaking displays on unmigrated consumers.

Do not assume a Delete action automatically creates copies for every remaining dashboard. Check deployed version behavior and treat deleting a shared resource as a broad-impact change.

## 16. Support Scope 1: Dashboard Variables

**This is the most common practical limitation** causing failures during reuse.

### 16.1. Panel Queries Use the Current Dashboard's Variables

Library query contains:

```promql
sum(rate(http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}[5m]))
```

Dashboard A has variables:

```text
service = checkout
environment = prod
```

Dashboard B instead has:

```text
app = checkout
stage = staging
```

The library panel **does not auto-create** variables `service` and `environment` when added to B. The result can be an unresolved query, No data, or unexpected behavior. Administrators should standardize variables or create a separate panel.

### 16.2. Matching Names Are Not Enough

Both dashboards have a `service` variable, yet:

- A selects OpenTelemetry standard service names, e.g., `checkout`.
- B selects Kubernetes deployment names, e.g., `checkout-v2`.

If `service` has different semantics, a shared query can be wrong even though the variable name exists. Check **name, type, value, All value, Multi-value behavior, and mapping to backend labels**.

### 16.3. Dashboard Time Range

A library panel does not carry the dashboard's time picker. Variables like `$__interval`, `$__rate_interval`, or queries using panel time overrides can produce different data when A is opened for 15 minutes and B for 24 hours. Document which window the panel displays.

### 16.4. Repeated Panels/Rows

When a panel repeats over a variable, Grafana generates temporary copies per selected value. Grafana docs note limitations for generated repeated panels: generated copies cannot be edited directly, layout edits may be overwritten on refresh, and horizontal repeats have layout constraints.

Do not assume every combination of **library panel + repeating panel + rows/tabs/Auto grid** behaves identically across all releases; test on your specific version with 1, multiple, and All values.

## 17. Support Scope 2: Data Source, UID, and Backend Schema

A library panel still must be able to query a data source.

| Concern | What to Verify |
| --- | --- |
| Hardcoded data source UID | UID exists in target Grafana instance |
| Data source variable | Dashboard has corresponding variable and valid choices |
| Environment | Not accidentally pointing staging/prod |
| Tenant/auth | Credentials and headers accepted by backend |
| Metric labels | Label keys/values match Prometheus |
| Log labels | Loki indexed labels or structured metadata compatible |
| Trace data source | Tempo/Jaeger/Zipkin right backend and permissions |
| Plugin | Visualization/query plugin installed and version-supported |
| Field schema | Transformations/overrides do not reference renamed fields |
| Retention/sampling | Older traces/logs may no longer exist |

### 17.1. Do Not Use Data Source Name as Proof

A source named `Prometheus-prod` might point to staging if misconfigured. Inspect endpoint/UID/tenant per authorized admin capabilities; do not infer from display labels.

### 17.2. Library Panels Do Not Fix Telemetry Schemas

If a service emits `http.server.request.duration` instead of `http_request_duration_seconds_bucket`, a library panel will not translate the metric. You need an appropriate query layer, recording rules, or a different panel.

### 17.3. Mentioning Loki/Tempo in a Panel Does Not Create Correlation

A trace ID data link works only if the data has valid IDs, the Tempo data source is reachable, and permissions allow it. Linking back from a log panel requires Loki Derived fields; trace-to-logs requires Tempo configuration. Reusing a panel does not provision the entire signal-correlation pipeline.

## 18. Support Scope 3: RBAC and Folder Permissions

Grafana governs library panels via RBAC. Action-level permissions in documentation include:

- `library.panels:create`.
- `library.panels:read`.
- `library.panels:write`.
- `library.panels:delete`.

Permission scopes can be applied to folders or individual resources per Grafana's authorization model.

### 18.1. Viewer and Editor Differ

Typically Viewers can view permitted dashboards, while Editors/Admins can edit per specific permissions; however, do not rely solely on role names. Environments have custom RBAC, folder ACLs, and datasource permissions.

To create/edit a library panel, an account must hold the matching action/permission in scope. Someone permitted to edit a dashboard does not automatically have permission to edit every shared library panel in other folders.

### 18.2. Three Layers to Check

1. **Dashboard/folder:** can the user open the target dashboard?
2. **Library panel resource/folder:** does the user have permission to read the library element?
3. **Data source/backend:** does the user have permission to query the data source and tenant?

If the panel renders yet queries fail with 403, check data source/backend; if the library resource is invisible when adding, check folder visibility/library read permission.

### 18.3. Do Not Use Library Panels to Bypass Permissions

Do not place a panel querying sensitive data in a shared folder hoping that referencing it on another dashboard will “auto-restrict” the data. Authorization must live at the data source/backend. Dashboard variables and query label filters **are not tenant authorization barriers**.

## 19. Support Scope 4: External Sharing

**Important limitation verifiable from current Grafana documentation:** **Externally shared dashboards** (formerly called Public dashboards) **do not support library panels**.

This means an internal dashboard working fine with library panels must not be assumed to behave identically when shared publicly/externally.

How to handle:

1. Identify the sharing mode: internal dashboard, logged-in user link, embed, externally shared dashboard, snapshot, or export.
2. Read the exact limitations of that mode in the deployed Grafana version.
3. If externally shared dashboards are a hard requirement, design standalone panels or a supported distribution approach.
4. Check variables, data sources, annotations, exemplars, and permissions; externally shared dashboards have **many restrictions beyond library panels**.
5. Test the link in an unauthenticated or non-internal-permission session.

Do not assume “Grafana has a Share feature” means every panel type works on every sharing channel.

## 20. Support Scope 5: Grafana Instance and Environment

A library panel is a managed resource within a Grafana system. If a dashboard is exported from environment A and imported into Grafana B:

- Library references may require the corresponding library element in B.
- UID, folder, datasource UID, and permissions may differ.
- Plugins/versions may differ.
- Dashboard JSON export alone should not be assumed to be a self-contained copy of the full library definition.

### 20.1. Testing “Portability” via Trial Restore

Safe workflow:

1. Record the list of dashboard consumers and library panel UIDs/names.
2. Back up library definitions using mechanisms supported by your version/API/tooling.
3. Prepare data sources, plugins, folders/permissions on B.
4. Create/import/restore library resources properly.
5. Import dashboards and verify references.
6. Open each consumer and check that panels display properly.
7. Test queries/variables/links against data source B.
8. Compare output data with environment conditions to avoid comparing non-equivalent absolute numbers.

### 20.2. Do Not Assume a Fixed JSON Schema

Grafana has the classic dashboard JSON model and newer resource/schema models depending on version. Do not copy a `libraryPanel`/`libraryElement` snippet found in another environment and treat it as a universal portable format.

When automating via API, use the API/docs matching your exact version to fetch library element resources, and test migrations in staging first. Never fabricate IDs/UIDs by guessing.

## 21. Provisioning and GitOps: Two Lifecycles to Coordinate

Dashboard provisioning allows managing dashboards from files/as-code. Library panels also have their own lifecycle/resource. When combined:

- **Dashboard version** can change due to layout edits or library panel references.
- **Library version** can change due to shared query, transform, and panel option edits.
- **Data source/provisioning version** can change due to backend URL, auth, UID, or tenant edits.
- **Plugin version** can affect rendering and schema of a visualization.

To faithfully reproduce a dashboard, consider all four dependencies—not just committing dashboard JSON.

### 21.1. Why Can UI Edits Be Overwritten by Provisioning?

Per dashboard provisioning docs, a provisioned dashboard may allow UI updates; however, changes from the provisioning source can **overwrite state saved in the database**. Therefore, shared panel/dashboard edits made via UI must be fed back into the source-of-truth workflow rather than left in a saved tab.

### 21.2. Governance Strategy

- Maintain a registry of library panels with owner, consumers, UID, and datasource contract.
- Review changes via PR/change request when using GitOps.
- Test in staging before production.
- Have verified snapshots/backups or rollback methods.
- Pin tests for queries, field config, and data links.
- Never ignore duplicate UID warnings or naming conflicts.
- Migrate library resources before consumers reference them.

### 21.3. Do Not Confuse a Collaboration Library with Telemetry Source of Truth

Library panels help manage visualization/queries. To unify SLO numerators/denominators across an organization, you also need **metric contracts**/recording rules and telemetry testing—do not rely solely on locking the UI.

## 22. Sharing Library Panels Does Not Mean Performance Optimization

A library of 20 panels added to 10 dashboards can generate many queries when dashboards are opened/refreshed.

Rough math:

```text
20 panels × 10 dashboards × 1 query/panel
= 200 panel queries per simultaneous open in the example.

If 5 queries/panel:
20 × 10 × 5 = 1,000 potential query executions
(excluding caching, deduplication, or datasource behavior).
```

This is an illustrative load model, not a benchmark or guarantee of actual requests sent. Caching, refresh, backend query batching, and client behavior depend on version/configuration.

### 22.1. When Optimization Is Needed

- Reduce unnecessary queries/series.
- Choose appropriate `$__rate_interval`/step/min interval for Prometheus.
- Use recording rules when appropriate.
- Limit LogQL query ranges/lines and avoid overly broad scans.
- Use `top-N` instead of hundreds of series.
- Use panel links to detail dashboards instead of embedding all evidence.
- Within the same dashboard, consider the `-- Dashboard --` data source when supported query-result sharing fits.

A library panel is a **definition-synchronization** tool, not an automatic fix for cardinality or backend load.

## 23. Designing Safe Changes: Canaries and Versioning

A release workflow for shared assets:

1. **Classify the change:** cosmetic or behavioral?
2. **Find consumers:** Dashboards → Library panels → select panel to see usages.
3. **Assess scope:** do environments/teams using the panel share the same contract?
4. **Create a test copy:** separate copy or experimental library panel.
5. **Test on a canary dashboard:** variables, data sources, queries, links.
6. **Review with owner:** especially SLO windows, numerator/denominator, thresholds.
7. **Deploy:** update the active library panel or Replace consumers in a controlled manner.
8. **Verify:** reload dashboards and perform real readbacks.
9. **Monitor:** No data/query errors, on-call feedback.
10. **Rollback:** use saved copy/supported versioning, or Replace back to the old resource.

### 23.1. Changes That Can Break the Contract

For example, renaming a variable from `service` to `app`, changing unit from seconds to milliseconds, swapping traffic metrics, or changing 5 minutes to 30 minutes. Treat these as a new version/new contract; do not quietly modify the shared panel.

### 23.2. Color Edits Also Require Caution

If red/green colors are referenced in runbooks or on-call training, changing thresholds/value mappings can cause misinterpretation even when queries stay identical. Document them in dashboard/version notes.

## 24. Support-Scope Verification Checklist Before Reuse

| Scope | Verification Question | PASS State When |
| --- | --- | --- |
| Definition | Do query/visualization share semantics? | Same metric contract |
| Dashboard variables | Are names/types/values compatible? | Query interpolates properly |
| Dashboard time range | Are window/reducer appropriate? | No misreading when changing range |
| Data source | Are UID/plugin/tenant right? | Save/Test and query succeed |
| Backend schema | Do metrics/labels/log fields exist? | Data appears with real sample |
| Access control | Can Viewer read library + data source? | No 401/403 |
| Folder | Is library stored in the right scope? | Discoverable and addable per permissions |
| Rendering | Do visualization/plugin work? | No panel errors |
| Layout | Do position/size fit target dashboard? | Readable and responsive |
| Navigation | Do data links preserve service/time/ID? | Opens right page |
| Change propagation | Does saving in one place update others? | Test proves behavior |
| Unlink | Can detached copy edit independently? | Other places unchanged |
| External sharing | Does share mode support library? | Does not rely on unsupported features |
| Migration | Do library resource and reference travel together? | Restore test succeeds |
| Provisioning | Is source of truth updated? | Survives reload/deploy |
| Performance | Are query count/cost acceptable? | Within internal budget |

**Do not** turn this table into a rubber-stamp checkbox. For any item not PASS, document the owner and remediation plan before adding the panel to a production dashboard.

## 25. Practice A — Creating a Shared Library Panel

**Goal:** convert a verified panel into a library panel and verify the original dashboard still works.

Prerequisites: a Grafana lab with permission to create library panels, a Prometheus datasource, and sample metrics; do not use production to test changes that propagate across dashboards.

1. Create dashboard `Lab Checkout A`.
2. Add a Stat or Time series for 5xx ratio (query/labels per lab).
3. Configure Title `Checkout · 5xx ratio (5m)`, unit `Percent (0.0–1.0)`, Description explaining the formula.
4. Save dashboard.
5. Edit → panel More → New library panel.
6. Name it `Lab / Checkout / 5xx ratio / 5m`.
7. Choose folder `Lab Shared Panels` or an appropriately permissioned lab folder.
8. Select Create library panel.
9. **Save the dashboard again**.
10. Exit Edit, reopen the panel, verify query and display.

**Evidence to submit:** library panel name, folder, source dashboard, query/unit, and screenshot/note of status after Save.

**Pass criterion:** original panel becomes an instance of the library resource and still reads data.

## 26. Practice B — Adding to a Second Dashboard and Testing Variables

**Goal:** prove definition reuse while the target dashboard's context stays independent.

1. Create dashboard `Lab Checkout B`.
2. Add `service` and `environment` variables compatible with A.
3. Choose **Use library panel** and add the panel from the library.
4. Save dashboard B.
5. Select the same environment/service/time range in A and B; compare results.
6. Switch `environment` in B to `staging` (if data exists) and note differences from A.
7. In the lab copy, rename B's `service` variable to `app` and observe the query/No data.
8. Restore the variable name and verify the query.
9. Record conclusion: shared panel definition does not include variables.

**Pass criterion:** understand when two instances should show the same values and when differing values are right.

## 27. Practice C — Controlled Propagation Test

**Goal:** prove changes to a library definition affect multiple dashboards.

1. Open `Lab Checkout A` and `Lab Checkout B` simultaneously.
2. Edit the library panel from A; change only an easily observable element, e.g., append `(Lab Revision 2)` to Description or change display name.
3. Save the library panel per UI flow.
4. Reload A and B.
5. Verify Description/field display name updated in both.
6. Test editing a behavioral element in a **test copy**, e.g., display threshold; record differences.
7. Revert changes per lab procedure.

**Pass criterion:** explain why a single save in the library can modify many dashboards and why pre-production testing is necessary.

## 28. Practice D — Unlink and Replace

**Goal:** distinguish “detaching from sharing” from “switching to another resource”.

### Part A — Unlink

1. On dashboard B, select Edit → panel More → Unlink library panel.
2. Confirm and Save dashboard.
3. Edit panel B independently (e.g., append `B-only` to Title).
4. Verify panel A did not change.
5. Go to Library panels and check whether dashboard B is still listed as a consumer.

### Part B — Replace

1. Create a second lab library panel clearly distinguishable by Title/Description.
2. In dashboard A, select Replace library panel.
3. Choose the new library panel and Save dashboard.
4. Check the new panel's query, variables, unit, and thresholds.
5. Revert per lab instructions.

**Pass criterion:** Unlink creates an independent panel; Replace changes a consumer's reference per Grafana's workflow.

## 29. Practice E — Checking RBAC/Folder Scope

**Goal:** verify library panel permissions differ from dashboard viewing permissions.

1. Create a lab folder with appropriate permission settings.
2. Create a library panel inside the folder.
3. Use an authorized Editor account to add and edit it.
4. Use a Viewer account (or lab-assigned role) to open the dashboard.
5. Verify the viewer sees the panel and queries the data source within permissions.
6. Test a scenario lacking `library.panels:write`: the Editor cannot modify the shared resource despite being able to view the dashboard.
7. For a protected datasource, verify 401/403 errors are not masked as No data.
8. Restore lab permissions if modified.

**Pass criterion:** distinguish dashboard permissions, library resource permissions, and data source/tenant permissions. Do not perform cross-tenant intrusion testing.

## 30. Practice F — Evaluating Externally Shared Dashboard Limitations

**Goal:** distinguish internal sharing from external publishing.

1. Check Grafana docs on **Externally shared dashboards** for the lab version.
2. Record current library panel limitations.
3. Use a lab dashboard containing a library panel; **do not enable public share with real data**.
4. If the lab permits testing external sharing, use only non-sensitive sample metrics and approved policy.
5. Observe/record behavior when sharing as an externally shared dashboard.
6. Create a dashboard version replacing the library panel with an independent panel, then compare display capability.
7. Note additional limitations regarding variables/queries, annotations, or data sources as described in docs.

**Pass criterion:** do not claim library panels work across all sharing modes; provide an alternative when externally shared dashboards do not support them.

## 31. Practice G — Export/Import and Portability Check

**Goal:** do not equate dashboard JSON with a complete library definition.

1. Export a lab dashboard containing a library panel using the method supported in your Grafana version.
2. Record the referenced library panel name and UID, data source UID, and variable dependencies.
3. Prepare a Grafana test instance or separate lab environment provisioned by an administrator.
4. Attempt dashboard import via an authorized workflow; never import blindly into production.
5. Observe whether the library panel reference resolves.
6. Prepare/restore the library resource via the appropriate versioned API/tooling if needed.
7. Verify queries/data sources/plugins/permissions.
8. Run smoke tests with sample traffic/logs/traces.
9. Document a checklist for real migrations.

**Pass criterion:** explain why a dashboard can import successfully yet fail to display its library panel properly.

## 32. Practice H — Safe Release of a Shared Panel Change

**Goal:** establish a verifiable change workflow.

Scenario: the team proposes changing the error ratio query from `rate[5m]` to `rate[30m]` to reduce noise.

1. List dashboard consumers of the library panel.
2. Classify the change as **behavioral**, not merely cosmetic.
3. Compare both queries on lab data during an error spike.
4. Evaluate whether on-call goals require 5m or 30m.
5. Propose keeping the 5m library panel and creating a separate 30m library panel if the two needs differ.
6. Test on a canary dashboard before Replace.
7. Verify title/window, thresholds, legends, and links.
8. Document rollback plan and owner approval.

**Pass criterion:** do not sacrifice incident detection capability just so all dashboards share one panel.

## 33. Troubleshooting: Library Panel Exists but Fails to Work

| Symptom | Common Cause | Check / Resolution |
| --- | --- | --- |
| Cannot find library panel | Folder/RBAC or wrong search name | Open Dashboards → Library panels, check read permission |
| New library panel option missing | Not in Edit mode or missing permission | Check menu and `library.panels:create` |
| Created library yet original dashboard unchanged | Forgot to Save dashboard after converting | Save and reload dashboard |
| Added to B yet query shows No data | Dashboard B variables missing/wrong | Compare variable contract with A |
| Variable exists yet shows wrong values | Same name, different semantics/All value | Check interpolated values, labels |
| Panel errors after import | Library resource/UID missing on target instance | Restore/migrate versioned library element |
| Panel queries staging instead of prod | Wrong datasource UID/mapping | Check endpoint, UID, tenant |
| Viewer cannot see content | Folder/library/dashboard permission | Check read permission at each layer |
| Viewer sees panel yet query returns 403 | Datasource/backend auth | Do not bypass ACL; grant proper permissions |
| Colors/thresholds changed on many dashboards | Shared resource was edited | Check change history and owner |
| One dashboard did not update | Stale un-reloaded tab or Unlinked reference | Refresh, check consumer list |
| Unlinked yet A still affected | Edited shared resource by mistake or forgot to save | Verify B is an independent panel |
| Replace breaks calculations | New panel has a different contract | Compare query/window/unit/thresholds |
| Library panel deleted yet consumers broken | Deleted while references remained | Restore resource or controlled Replace |
| Cannot edit panel | Missing `library.panels:write` or provisioned state | Check permissions/resource owner |
| Externally shared dashboard missing panel | Library panels unsupported | Use standalone panel/compatible approach |
| High query volume generated | Library reuse does not share results | Optimize queries/refresh/backend |
| Traces do not open from panel | Tempo/trace ID/retention/derived fields | Check target data source/correlation |
| Log panel returns only one team's logs | Different Loki schema/tenant | Split panels per schema or standardize logs |
| Query wrong after metric label rename | Old library contract | Create new version, migrate consumers |
| Repeating panels reorder on reload | Repeated copies regenerated | Edit source/repeat rules, not generated copies |
| Provisioning overwrites UI | Source of truth not updated | Sync as-code source and redeploy |
| Dashboard JSON restored yet panel blank | Restored only dashboard, missing dependencies | Restore library/data source/plugin/variables |
| Testing `All` variables yields too many series | Broad `All` regex exceeds query budget | Restrict scope or split dashboard |
| Links broken after reuse | Target dashboard has different variable/UID | Check data links, context, and URL encoding |

## 34. Library Panel Release Checklist

1. Does the library panel name accurately describe service/metric/window?
2. Is there an owner accountable for changes?
3. Is there a concrete reason to sync multiple dashboards?
4. Do consumers share the same metric semantics?
5. Are queries and transformations tested?
6. Are units/thresholds/reducers documented?
7. Are time windows and No data handling consistent?
8. Are variable names/types/values standardized?
9. Are Multi-value and All cases tested?
10. Do data source UIDs and plugins exist on target dashboards?
11. Do metric/log labels and field schemas match?
12. Are tenant/environment filters never used in place of RBAC?
13. Do data links preserve service/time/trace ID?
14. Are folder/permissions appropriate for the library panel?
15. Can Viewers read the dashboard, library resource, and datasource?
16. Was the original dashboard saved after Create?
17. Was the target dashboard saved after Add?
18. Were at least two consumers reloaded after a propagation test?
19. Are behavioral changes reviewed?
20. Do you have a consumer list/impact map before editing/deleting?
21. Were Unlink and Replace tested in lab?
22. Is there an appropriate rollback/versioning plan?
23. If using repeats/Auto grid, was behavior tested on the exact Grafana version?
24. If published externally shared, were library panel dependencies avoided?
25. If migrating/provisioning, are library references and resources handled together?
26. Were smoke tests run after import/restore?
27. Is query budget/cost reasonable?
28. Does the dashboard retain No data/error signals?
29. Are no secrets exposed in queries/links?
30. Do on-call responders understand the panel's definition and scope?

## 35. Self-Check Questions

**Question 1. How does a library panel differ from Duplicate?**

A library panel has a shared definition whose changes propagate to referencing locations; Duplicate creates an independent copy at copy time.

**Question 2. When should you create a library panel?**

When multiple dashboards genuinely need the same query/visualization definition, change synchronization is desired, and dependencies are clearly defined.

**Question 3. When should you avoid it?**

When dashboards have different metric semantics, thresholds, time windows, or schemas.

**Question 4. Do you need to Save the original dashboard after creating a library panel?**

Yes. The original dashboard is converted to use the library instance and the change must be saved.

**Question 5. Does a library panel automatically create the `service` variable on dashboard B?**

No. Dashboard B must provide a compatible variable or an appropriate mapping.

**Question 6. Must two dashboards using the same library panel show identical values?**

No. Different variables, time ranges, permissions, and datasource contexts can yield different results.

**Question 7. What will changing a library panel's thresholds affect?**

All locations sharing the library definition; inspect the consumer list before editing.

**Question 8. What is Unlink?**

Detaching one instance into an independent panel to customize separately without affecting the original library or other consumers.

**Question 9. How does Replace differ from Unlink?**

Replace switches the reference from library X to Y; Unlink detaches from the shared library mechanism entirely.

**Question 10. Does a library panel make Prometheus execute only one query for all dashboards?**

No. Sharing a definition does not mean sharing/caching query results.

**Question 11. Can library panels be used in externally shared dashboards per current documentation?**

No. The externally shared dashboards feature lists library panels as unsupported.

**Question 12. Why might exporting dashboard JSON not be enough to migrate a library panel?**

Because the dashboard may contain references to separately managed library resources; both resources/dependencies must be migrated and UIDs, plugins, datasources, and permissions verified.

**Question 13. What are the three critical permission layers?**

Dashboard/folder permissions, library panel resource/folder permissions, and data source/backend permissions.

**Question 14. Can a library panel be used to automatically standardize logging schemas?**

No. You need a unified telemetry/schema contract; a library panel only reuses query/display definitions.

## 36. Official References and Version Limitations

The links below serve as references to verify against your running Grafana release:

- [Grafana — Manage library panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-library-panels/): create, add, edit, Unlink, Replace, view consumers, and Delete.
- [Grafana — Panel overview](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-overview/): queries, transformations, panel options, and distinguishing Duplicate from New library panel.
- [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): RBAC and permissions on folders.
- [Grafana — RBAC permission actions and scopes](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/custom-role-actions-scopes/): `library.panels:create/read/write/delete`.
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): limitations, including unsupported library panels.
- [Grafana — Configure repeating panels](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): repeated panels and limits on generated copies.
- [Grafana — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): Custom layout, Auto grid, and repeats.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): dashboard provisioning, UI updates, and source-overwrite risks.
- [Grafana — Dashboard data source](https://grafana.com/docs/grafana/latest/datasources/--grafana--/): special data source and usage within a dashboard (check version support).
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): managing dashboard sprawl, organizing content, and links.

**Note:** Menu labels, folder paths, granular permissions, API schemas, and migration behavior may vary across Grafana OSS, Enterprise, Cloud, or provider Managed editions. Do not treat sample UIDs, queries, or folders in this lesson as copy-paste production configurations.

## 37. Summary

Use a **library panel** when multiple dashboards need **the exact same definition** of queries and visualizations, consumers share the same measurement goal, and operations teams genuinely want changes synchronized. Create library panels from verified panels, pick clear folders/owners, and save both source and target dashboards; use **Unlink** when independence is needed and **Replace** when moving consumers to a new library definition.

**Support scope** must be verified rather than assumed. A library panel does not supply dashboard variables, data sources, access permissions, backend schemas, query result caches, or synchronized export/import mechanisms. When running on other dashboards, each panel is also shaped by local time ranges, environments, tenants, plugins, links, rendering, and provisioning. Per current Grafana limitations, **externally shared dashboards do not support library panels**.

A panel library is valuable not because it holds as many panels as possible, but because each shared asset has **clear semantics, a concrete owner, a verifiable consumer list, controlled changes, and a reliable rollback path**.