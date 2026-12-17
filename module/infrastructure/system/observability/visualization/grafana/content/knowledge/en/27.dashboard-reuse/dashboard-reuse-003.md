# Distinguishing Dashboard Copying from Shared Components

When an operations team creates a new dashboard for a service, the fastest path is often opening an existing dashboard and choosing **Save as**, or duplicating a panel and swapping the query. This works when a separate variant is needed, yet brings maintenance overhead: if multiple copies share a wrong error-ratio formula, administrators must fix every copy. Grafana also supports another reuse method: **Library panels**—a panel referenced by multiple dashboards, allowing the same definition to be maintained across locations. The two approaches look similar at creation time, yet differ greatly in **ownership, change propagation, independence, testing, and lifecycle**.

This lesson belongs to the **Dashboard Reuse** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module scope is designing Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning to analyze system incidents. The lesson focuses on **distinguishing dashboard copying from shared components**: when to create an independent copy, when to share a Library panel, what is not implicitly shared, how to avoid divergence when dashboards share variables, and how to manage changes safely.

> **Principle:** A **copy** is an independent configuration to which ordinary edits on the source **do not automatically propagate**. A **shared component** is a referenced object; editing and saving it can simultaneously affect all dashboards using it. However, a copied dashboard **may still reference old Library panels**. Therefore, inspect **actual references**, rather than concluding solely from action names like “Duplicate”, “Save as”, or “Import”.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the difference between **copy/duplicate/Save as/import** and **reuse by reference**.
2. Describe dashboards, regular panels, Library panels, datasources, variables, transformations, and links according to their true ownership scope.
3. Predict which changes propagate across multiple dashboards and which impact only a copy.
4. Use Grafana to copy a dashboard when independent customization is needed, while verifying UID, title, folder, and permissions.
5. Create or use a **Library panel** to share a panel definition deliberately.
6. State the conditions for a Library panel to work in a target dashboard: datasource, variables, labels, time range, and access permissions.
7. Distinguish **sharing a Library panel in Grafana** from **sharing a JSON/template file in Git or provisioning**.
8. Design a change and testing workflow before modifying a component used by multiple dashboards.
9. Recognize risks when copying dashboards that contain Library panels, links, or datasource UIDs.
10. Check for No data, missing variables, panel ID collisions, missing datasources, permissions, and links after import.
11. Apply both strategies to Prometheus metrics, Loki logs, and Tempo traces dashboards.
12. Choose a reuse strategy based on standardization requirements, team autonomy, and blast radius.

## 2. Two Models: Copy and Reference

### 2.1. Copying — Copy by Value

Creating dashboard B from dashboard A usually produces **two independent dashboards**. For example:

~~~text
Dashboard A: API Overview
        |
        | Save as / duplicate
        v
Dashboard B: Checkout Overview

After creation:
- Editing regular panel A1 does not automatically edit regular panel B1.
- Editing B's query, thresholds, title, or layout does not automatically change A.
- B must be maintained and reviewed as a separate dashboard.
~~~

If both share the same query bug, administrators must fix both, or apply another centralized management workflow.

### 2.2. Sharing — Reuse by Reference

A **Library panel L** can be attached to dashboards A and B:

~~~text
               Library panel L
                 /         \
                v           v
        Dashboard A     Dashboard B
~~~

When an authorized user edits and saves **L**, locations referencing that same L receive the new panel definition upon load/refresh per Grafana's mechanism. They are not two independent copies.

### 2.3. Lifecycle Diagram

~~~mermaid
flowchart TD
    T["Template panel / dashboard"] --> C{"Reuse method?"}
    C -->|Copy / Save as| A["New dashboard or panel<br/>independent copy"]
    C -->|Library panel| L["Library panel with UID<br/>referenced"]
    A --> A1["Edit each copy separately"]
    L --> B["Dashboard A uses L"]
    L --> D["Dashboard B uses L"]
    L --> E["Modify L<br/>assess impact on A + B"]
~~~

### 2.4. The Easiest Point to Misunderstand

**Copying a dashboard does not mean deep-copying everything inside it.** A dashboard can contain both regular panels and Library panels. When copying or importing it, references to Library panels **may be preserved, need remapping, or fail to work** depending on the operation and environment. Inspect the Library panel icon/status and linked object in the target dashboard instead of assuming all panels are now independent.

## 3. What Components Make Up a Dashboard?

To decide what can be shared, distinguish the different configuration layers.

| Component | Role | Reuse Considerations |
|---|---|---|
| **Dashboard** | Collection of panels, layout, variables, links, time settings | Copying creates a separate dashboard; verify UID/title/folder |
| **Regular panel** | Visualization and query inside a dashboard | Normal copying creates an independent panel config |
| **Library panel** | Panel definition referenced by multiple dashboards | Edits can propagate to every dashboard using it |
| **Data source** | Connection to Prometheus, Loki, Tempo... | Panel references source UID/config; does not mean the source is copied |
| **Dashboard variable** | Filters like `service`, `env`, `region` | Usually belongs to the dashboard, not automatically part of a Library panel |
| **Transformation** | Processes data frames in a panel | Usually travels with the panel definition if saved in a Library panel |
| **Field options/overrides** | Unit, thresholds, display name, colors | Can be shared panel config or per-copy config |
| **Panel/data links** | Navigate to dashboard/Explore/URL | Must check destination UID, variables, and permissions |
| **Folder & permissions** | Organization and access control | Does not automatically grant access to another dashboard/library component |
| **Provisioning / API / Git** | Manage definitions as code | Can produce independent copies updated centrally via deployment |

### 3.1. “Using the Same Datasource” Is Not “Sharing One Panel”

Two dashboards can use the same Prometheus datasource and the same metric. If each has its own query and field settings, editing one panel does not automatically edit the other.

### 3.2. “Same Variable Named `service`” Does Not Share the Whole Dashboard

Dashboards A and B can both declare `$service`, yet value lists, multi-select behavior, defaults, and meanings may differ. A Library panel whose query references `$service` depends on the containing dashboard.

### 3.3. “Same JSON Template” Is Not a Runtime Link

Two dashboards generated from one JSON template may share the **same source code** yet be **two independent Grafana objects** at runtime. Editing the template in Git reaches the copies only when the build/deploy pipeline updates them.

## 4. Comparison Table of the Two Choices

| Criterion | Copying Dashboard / Regular Panel | Sharing a Library Panel |
|---|---|---|
| **Primary goal** | Create an independent variant | Maintain a single shared panel definition |
| **Owned object** | New dashboard/panel | Separate referenced Library panel |
| **Change propagation** | Does not auto-propagate to other copies | Can propagate to all linked dashboards |
| **Panel customization freedom** | High | Constrained by the shared definition |
| **Dashboard layout freedom** | High | Dashboard still controls layout around the panel |
| **Query & formatting consistency** | Requires separate sync workflow | Easy to keep identical panel definition |
| **Risk of unintended changes** | Low between copies | Higher if Library panel edited without testing |
| **Maintenance cost at scale** | Grows with number of copies | Lower for the shared configuration portion |
| **Service-specific adjustment** | Edit query directly | Should use variable contract and sufficiently general query |
| **Dashboard variable dependency** | Per copy | Must be compatible across all using dashboards |
| **Datasource dependency** | Per panel | All consumers must be able to access referenced source |
| **Edit permissions** | Dashboard/panel permissions | Requires appropriate permissions on Library panel and dashboard |
| **Blast radius control** | Mostly within each copy | Must know all dependent dashboards |
| **Version management** | Separate dashboard/JSON history | Needs review/rollback process for shared component |
| **Environment portability** | Import/remap JSON & UIDs | Must check migrating Library panel and reference links |

**Choice conclusion:** Use a copy when differences are genuinely long-term requirements. Use a Library panel when **multiple dashboards must maintain the same logic and presentation**. Do not share just because two panels happen to look alike today.

## 5. Copying a Dashboard: Understanding the Exact Action

Grafana provides operations to create a new dashboard from an existing one, such as **Save as**, duplicate/copy depending on version UI, or dashboard JSON export/import. Menu and button names may vary across versions.

### 5.1. Copying to Create an Independently Editable Version

For example, the **Web API Overview** dashboard has panels:
- Request rate.
- HTTP 5xx ratio.
- p95 latency.
- Top endpoints.
- Logs link.

The checkout team creates **Checkout Overview** using Save as, then adjusts labels, thresholds, and links. The new dashboard is a separate artifact tailored to checkout's SLOs and owner.

### 5.2. Checks Before Save As

Verify:
1. New **name** is sufficiently distinct.
2. **Folder** matches the right team and access permissions.
3. Separate **UID** when creating a new dashboard.
4. **Variables** have the right value domain.
5. **Datasource UIDs** point to the right Prometheus/Loki/Tempo.
6. **Panel links** do not still point back to the source dashboard.
7. **Library panel references** remain shared or have become regular panels.
8. **Alerts, annotations, and time range** fit the target dashboard.

### 5.3. Panel Duplicate and Dashboard Copy Are Not the Same

**Duplicate panel** usually creates a regular panel in the same dashboard so you can change its query/visualization. **Save as dashboard** creates a separate dashboard with layout and panels. **Import JSON** includes a step to map datasources, UIDs, and references. When duplicating a panel that was originally a Library panel, verify the exact result of the operation before asserting it is independent.

### 5.4. Identical Names Do Not Mean the Same Object

Two dashboards both named “Overview” can have different UIDs and different configurations. Use UID/URL, folder, and owner to identify them; avoid relying on title to infer they are the same dashboard.

## 6. Copying a Panel: When Does It Make Sense?

Copying a regular panel is a good choice when you want to reuse **layout, unit, color scheme, query skeleton, or transformations** while retaining permission to modify them afterward.

### 6.1. Checkout-Specific Example

Source panel:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod", status=~"5.."}[5m])
)
~~~

You copy the panel, then modify it to:
- Filter `service="checkout"`.
- Add `region` or `route`.
- Change title to **Checkout 5xx responses/s**.
- Adjust thresholds to checkout's baseline if justified.

After editing, the copied panel does not auto-sync with the source panel. This is **by design** when two groups need autonomy.

### 6.2. Do Not Copy a Bug and Multiply It

If the original panel has a wrong unit (0–1 fraction formatted as Percent 0–100), every initial copy carries that bug. Having a standard template reduces initial mistakes, yet does not automatically fix copies already made.

### 6.3. Use Links to Drill Down Instead of Copying Whole Dashboards

Sometimes all you need is a shared overview dashboard and a data link to a dedicated diagnostic dashboard. Avoid creating 15 overview copies that differ only in service filter; use variables and links when users truly need the same structure.

## 7. Library Panels: Shared Components at Runtime

A Library panel is Grafana's way to use the same panel across multiple dashboards. The panel has its own identifier (UID or equivalent mechanism in the instance), while dashboards store a reference to it.

### 7.1. What Is Typically Shared

A Library panel can contain:
- Visualization type (Time series, Stat, Table...).
- Datasource/query definitions attached to the panel.
- Transformations applied inside the panel.
- Standard options, overrides, thresholds, value mappings.
- Panel title/description and panel-owned links, depending on feature/version.

In other words, this is primarily **panel configuration reuse**, not an API for arbitrarily sharing every Grafana element.

### 7.2. What Should Not Be Assumed Shared

Do not assume a Library panel automatically shares:
- Dashboard time range and timezone.
- Dashboard variables and default values.
- Folder, dashboard UID, dashboard-specific permissions.
- Overall dashboard layout.
- Data source credentials of another Grafana organization.
- Backend tenant/session authorization.
- Other panels, annotations, or dashboard-level links.

### 7.3. Modifying a Library Panel

If three dashboards use the **HTTP 5xx ratio** Library panel, a single edit to its query/threshold and saving the shared definition can affect all three. This enforces consistency, yet can also cause widespread errors if a variable name changes or a datasource is missing on one dashboard.

### 7.4. Visual Inspection Alone Is Not Enough to Confirm Sharing

Two panels with identical title, query, colors, and layout can still be two independent copies. To confirm sharing, inspect the Library panel status/icon and the list of using dashboards in your version's UI.

## 8. How to Create and Attach a Library Panel

Exact UI steps depend on Grafana version, plugins, Editor permissions, and organization settings. General workflow:

1. Open a dashboard containing a verified regular panel.
2. Open the panel menu or panel edit mode.
3. Choose the create/save action such as **Create library panel** if available.
4. Give it a meaningful name, e.g., **HTTP 5xx ratio — service**.
5. Select the component location/folder per UI and deployment permissions.
6. Save the Library panel.
7. Open the target dashboard.
8. Select **Add visualization / Library panels** or the equivalent action to add a Library panel.
9. Locate the created Library panel and add it to the dashboard.
10. Verify datasource, variables, query results, unit, title, and time range.
11. Save the target dashboard.
12. Reopen both dashboards to confirm they still reference the same component.

### 8.1. Name a Library Panel Like a Contract

Names like “Error” or “Graph 1” fail to state:
- What quantity?
- What scope?
- What calculation window?
- Are variables required?

A better name: **HTTP 5xx request ratio — by service — rolling 5m**.

### 8.2. Document Dependencies

The description or documentation of a Library panel should state:
- Data source type and UID.
- Required variables and value types.
- Metric contract.
- Unit, threshold, aggregation window.
- Team owner.
- Consuming dashboards or groups.

### 8.3. Editing from a Dashboard Containing a Library Panel

When a user selects **Edit** on an attached Library panel, Grafana may switch to editing the shared component. Before saving, confirm clearly whether you are modifying the **original Library panel** or performing **Unlink/Detach** to convert it into a local copy.

## 9. Change Propagation: Understanding Blast Radius

Suppose there is a Library panel named **Service p95 latency** used by:
- API Overview.
- Checkout Investigation.
- Payment Operations.
- Release Dashboard.

The owner edits the query to switch the histogram metric from the old schema to a new schema. If only `checkout` has migrated metric schemas while `payment` has not, the Library panel will lose data on the `payment` dashboard.

### 9.1. Blast Radius Spans Multiple Layers

A change can affect:
- **Query:** metric name, label filters, rate window.
- **Datasource:** UID, source/plugin, permissions.
- **Variables:** name, type, multi-value behavior.
- **Transformations:** field names, join keys, sorting.
- **Presentation:** unit, legend, thresholds, and colors.
- **Data links:** target URL, dashboard UID, variable transfer.
- **Performance:** query load on the backend.
- **Security:** who can access the results.

### 9.2. Checklist Before Saving a Shared Change

1. Identify the library panel UID and owner.
2. Find all currently referencing dashboards.
3. State the goal and modified configuration parts.
4. Check the variable contract on each representative dashboard.
5. Compare before/after data over a time range with traffic.
6. Check No data, alert thresholds, and datasource permissions.
7. Agree on update/rollback timing.
8. After saving, reopen dependent dashboards to verify.

### 9.3. Do Not Change Shared Logic Just to Solve One Exception

If one team needs a completely different query, threshold, or unit, consider **Unlink/Detach into a regular panel** or creating a new Library panel. Do not break the contract for other dashboards just to serve one special case.

## 10. Dashboard Variables Are a Critical Boundary

A Library panel can hold queries referencing variables in the dashboard where it is placed. **Those variables must exist and carry the same meaning in target dashboards**.

### 10.1. Example Query Using Variables

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}",
    status=~"5.."
  }[5m])
)
~~~

In dashboard A:
- `$env` = `prod`.
- `$service` = `checkout`.

In dashboard B:
- `$env` = `staging`.
- `$service` = `payment`.

If variable names, regex interpolation, and metric labels are compatible, a single Library panel can show different subjects **according to each dashboard's context**, even though the query definition is shared.

### 10.2. Variable Contracts Must Be Explicitly Stated

| Element | Illustrative Rule |
|---|---|
| `env` | Single-value string: `prod`/`staging` |
| `service` | Multi-value query variable |
| `region` | Optional if every dashboard shares the same label |
| Multi-select | Use regex matcher and proper interpolation |
| All | Convention is matching all within granted scope |
| Default | Each dashboard may choose separately |
| Missing variable | Must not silently treat as “all services” |

### 10.3. Variables Do Not Travel Automatically with a Library Panel

If dashboard B does not declare `$service`, the query may error, pass the literal variable string to the backend, or return unexpected results. Sharing a Library panel **does not create dashboard B's variables for you**.

### 10.4. Same Name, Different Semantics

One dashboard uses `service` for the caller service; another uses that name for the dependency target. Even though the variable name matches, the Library panel query can produce wrong results. Standardize semantics or choose a separate component.

### 10.5. Inspect the Interpolated Query

In Grafana Query inspector or the equivalent inspect tool, view the actual query sent to Prometheus/Loki/Tempo. Do not merely look at the dropdown and assume variables were passed properly.

## 11. Datasource Contract: Same Query May Not Work Everywhere

A Library panel can reference a Prometheus datasource via a UID. If another dashboard sits in a different organization, different environment, or uses a different datasource UID, that reference may not exist or lack query permission.

### 11.1. Data Sources Are Not “Copied Along” with Panels

Dashboard JSON contains datasource references, but does not automatically create connections, credentials, or servers. Before reusing, verify:
- Datasource UID/type exists.
- Endpoint and tenant match.
- Metric/log/trace schema is present.
- Viewer/editor permissions.
- Backend configuration has sufficient retention/time range.

### 11.2. Is Using a Datasource Variable a Solution?

In some designs, queries can use a datasource variable depending on dashboard configuration and plugin capabilities. This helps when environments use multiple datasources of the same type, yet **does not** replace checking schema, permissions, and mappings. Do not assume all panels/plugins support datasource interpolation identically.

### 11.3. Do Not Use a Library Panel to Bypass Permission Boundaries

If a shared panel queries production Loki, a staging dashboard user does not automatically gain permission to read production. A Library panel only reuses configuration. Grafana and backend authorization must still be enforced.

### 11.4. Cross-Organization and Cross-Instance

Library panels are generally scoped to a Grafana instance/organization depending on deployment capabilities. Copying JSON or URLs to another instance **does not create a shared object across all instances**. To maintain consistency across instances, consider dashboard-as-code and a deployment pipeline with datasource/library dependency mapping.

## 12. Example 1 — Sharing an HTTP Error Ratio Panel

The platform team has three dashboards:
- Checkout.
- Payment.
- Inventory.

All three use the same HTTP 5xx ratio definition in Prometheus.

### 12.1. Ratio Query

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

**Contract:**
- Raw result is a **fraction** 0–1.
- Grafana Unit = **Percent (0.0–1.0)**.
- Legend is `service`.
- Illustrative thresholds correspond to the raw fraction, e.g., warning 0.01, critical 0.05 (if SLO genuinely specifies them).
- Zero traffic must be handled separately; do not force a zero denominator to healthy.

### 12.2. Why Choose a Library Panel?

Teams want **the same formula, unit, thresholds, name, and meaning**. If platform updates the standard formula, they want dashboards to receive the reviewed change.

### 12.3. When to Choose a Copy?

If `payment` has different error semantics—for instance, not treating certain business 4xx codes as errors—use a separate query and panel or a separate Library panel so edits do not affect checkout/inventory. Share only when the metric contract is truly unified.

### 12.4. One Shared Panel Is Not One Shared SLO

Using the same calculation and formatting does not mean every service's thresholds/SLOs are identical. If objectives differ, decide explicitly:
- Keep the Library panel for the base query only, without hardcoding unjustified shared thresholds.
- Or split Library panels by SLO class.
- Or create regular panels so each team owns its own thresholds.

## 13. Example 2 — Reusing a Loki Log Panel

A Loki panel displays the `ERROR` log rate by service:

~~~logql
sum by (service) (
  rate({env="$env", service=~"${service:regex}"} |= "ERROR" [5m])
)
~~~

### 13.1. Data Contract

- Result is **log entries/second**, not request failure ratio.
- Requires Loki labels `env` and `service`.
- Query searches for the string `ERROR` in log lines; this may not align with structured level fields.
- If log schemas differ across services, use proper parsers/label filters instead of copying a query with wrong assumptions.

### 13.2. Library Panel for Common Log Rate

A Library panel works if every service follows the same log schema and label contract. If another dashboard uses a different Loki datasource UID, ensure the backend reference is mapped or consider separate configuration.

### 13.3. Do Not Share a Library Panel Just Because Colors and Title Match

If one team wants **ERROR events/s** while another wants **unique errors by request ID**, those are two different quantities. Use separate components even though both involve logs.

### 13.4. Log Content and Permissions

Do not put raw PII/log payloads into a widely shared panel simply for reuse convenience. When linking to Explore, viewers still need Loki query permissions and the right tenant.

## 14. Example 3 — Tempo Traces and Investigation Links

A Tempo panel or query may use TraceQL to find slow spans:

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

### 14.1. Should This Panel Be Shared?

If the query hardcodes service `checkout`, attaching it to the `payment` dashboard makes no sense. Redesign the filter scope or create a separate panel.

### 14.2. Share Workflows Rather Than Forcing One Query

Multiple teams need **the same experience**:
- Open Loki logs from metrics.
- Open Tempo trace from logs containing a trace ID.
- Return to logs from Tempo.
- Preserve time range and service/environment.

You can standardize **variable and link conventions**, then apply them across dashboards managed via templates/provisioning. Not all correlation behavior can be packaged inside a single Library panel.

### 14.3. Trace IDs and Permissions

A Tempo link can be copied and opened in another dashboard, yet a Trace ID does not grant tenant access. Do not share internal logs/traces via links as a way to bypass RBAC.

## 15. Things Easily Mistaken for Shared Components

### 15.1. Dashboard JSON Templates

A template JSON file used to generate multiple dashboards is **reuse at authoring/deployment time**. After creation, dashboards are generally independent objects. Updating the template file does not cause already-imported copies to change unless a pipeline re-applies the update.

### 15.2. Copy/Paste Panel JSON

Copy/pasting a panel definition from dashboard A to B is a **copy of configuration**. Pasting does not automatically establish a Library panel reference unless the mechanism and pasted payload specifically preserve the reference, which must be verified after the action.

### 15.3. Dashboard Variables

Variables allow **one dashboard to serve multiple services/regions**, yet are generally not a shared referenced component with an automatic cross-dashboard lifecycle like a Library panel.

### 15.4. Common Datasource

Pointing to the same Prometheus does not mean queries or thresholds are synchronized. A shared datasource is merely a data connection.

### 15.5. Text/Links/Navigation

Markdown, links, and naming can be standardized in documentation or templates. Do not claim that every panel type, row, variable, annotation, or dashboard navigation has Library panel sharing across every Grafana version.

### 15.6. Query Library / Saved Queries

Some Grafana versions or services offer saving/reusing queries. If your organization uses this, determine **whether the query definition is live-linked**, who owns it, and what scope is supported. Do not confuse a saved query with a Library panel that shares visualization and field options.

## 16. When Is Copying the Whole Dashboard Better?

Choose copy/Save as when:

1. Building a dashboard for a new team from a standard layout.
2. The team must adjust queries, thresholds, or layout to its own SLOs.
3. The new dashboard uses a different datasource with a different schema.
4. Separate security/tenant scopes are required.
5. Testing a new design without affecting running dashboards.
6. Needing a point-in-time configuration snapshot for an incident or release.
7. Needing independent ownership, reviews, and release schedules.

### 16.1. Example of Two Operational Types

**Platform overview** needs to show general metrics for all services. **Checkout detailed investigation** needs route, inventory, and payment details. Copying part of the layout to bootstrap is sensible, then allowing independent evolution.

### 16.2. Maintenance Cost

If 20 dashboards all copied a 5xx ratio panel, renaming a metric may require updating 20 places. Reduce cost by:
- Creating a Library panel for genuinely shared parts.
- Using dashboard-as-code templates and deploying in sync.
- Using stable instrumentation/metric schema conventions.
- Checking for drift periodically per organizational process.

## 17. When Is a Library Panel Better?

Choose a Library panel when:

1. Multiple dashboards must use **the exact same query logic**.
2. Units, thresholds, and legends must stay uniform.
3. Metrics and datasources are compatible.
4. Dashboard variables have a clear contract.
5. One owner/team is responsible for shared maintenance.
6. Dependent dashboards can be tested before updating.
7. Dashboards reside within an organization/instance scope supporting references.

### 17.1. Deliberate Sharing

Create a Library panel when a shared change brings real value—for example, updating an agreed-upon SLO formula. Do not convert every panel into a library panel simply because two dashboards use it.

### 17.2. Do Not Share Local Customizations

A team may need:
- Different thresholds.
- Different field labels.
- Custom queries.
- Custom data links.
- Legends by route instead of service.

If these differences are essential, use a different Library panel or regular panels. Cramming too many conditionals into one shared panel increases complexity and risk.

### 17.3. Shared Components Need Owners

A Library panel without a clear owner easily gets modified by someone unaware of its impact or leaves everyone afraid to touch it. Document:
- Team owner.
- Change approvers.
- Dependent dashboards.
- Metric/data source contract.
- Rollback procedure.

## 18. Copying a Dashboard That Contains Library Panels

This is an important real-world scenario.

### 18.1. Scenario

Dashboard A:
- Panel 1: regular panel `Request rate`.
- Panel 2: Library panel `HTTP 5xx ratio`.
- Panel 3: regular panel `Recent logs`.

You create dashboard B via Save as.

**Do not assume all three panels are now independent copies.** Panel 2 may still reference the exact original Library panel. When platform edits Library panel 2, dashboard B may change too.

### 18.2. How to Check

1. Open dashboard B.
2. Check whether panel 2 shows the Library panel indicator or reference info.
3. Look up the Library panel UID/name in the UI if supported.
4. Inspect settings or the Library panels management section.
5. If possible, confirm dashboards A and B reference the same UID.
6. Do not edit a Library panel just to test in production; use a lab panel or test environment.
7. Record the decision to keep the reference or detach.

### 18.3. If Complete Independence Is Desired

If Grafana provides **Unlink/Detach from library**, use it deliberately to convert the panel into a regular panel per your version's mechanism. Then save dashboard B and verify editing B does not affect A.

### 18.4. If Sharing Should Be Kept

Keep the reference and ensure dashboard B has the right datasource, variables, and permissions. Linking to dashboard B does not automatically grant Library panel edit permissions to team B.

## 19. When Should You Unlink or Detach a Library Panel?

Detaching should not be seen as a mistake; sometimes it is the right architectural decision.

### 19.1. Valid Reasons

- The dashboard needs its own SLO thresholds.
- The team wants to experiment with a new query.
- Different data source or metric schema.
- Do not want to receive another team's changes.
- Dashboard moves to a separate tenant/instance.
- Team needs to freeze configuration for an audit period.

### 19.2. Before Detaching

1. Record the Library panel UID and version/owner if possible.
2. Verify permission to modify the dashboard.
3. Convert to a regular panel using the supported UI action.
4. Rename the title if semantics have changed.
5. Check queries, field overrides, links, and variables.
6. Save the dashboard and reload.
7. Notify the owner team that the dashboard will no longer receive updates.

### 19.3. Do Not Delete a Shared Library Panel Just to Detach One Place

Deleting the original Library panel can affect every dependent dashboard. Use **Unlink in the specific dashboard** when the goal is only to stop sharing in one place.

## 20. Dashboard as Code and Provisioning: Another Form of Sharing

Dashboard-as-code typically stores JSON, Jsonnet, or generator definitions in source control. Grafana file provisioning, APIs, or CI/CD pipelines can deploy definitions to one or more environments.

### 20.1. Reuse at Build/Deploy Time

For example, a function/template generating dashboards for three services:

~~~text
Source template: service-dashboard
  ├── checkout-dashboard.json
  ├── payment-dashboard.json
  └── inventory-dashboard.json

Pipeline:
  template + config -> JSON -> Grafana provision/import
~~~

The dashboards in Grafana may be **independent** objects even though generated from the same template. They receive shared updates when the pipeline reruns with a new template version.

### 20.2. Difference from Library Panels

| Mechanism | How Sync Happens | Runtime Link Required? |
|---|---|---|
| Library panel | Shared panel definition in Grafana | Yes, if actually linked |
| JSON/template in Git | Regenerate and redeploy | Not necessarily |
| One-time copy | Manual edits per copy afterward | No |
| API/CI updating dashboards | Pipeline updates objects by UID | Not necessarily |
| Saved query, if available | Depends on feature type & semantics | Do not speculate |

### 20.3. File Provisioning Configuration Example

Conceptual example of a dashboard provider in Grafana:

~~~yaml
apiVersion: 1
providers:
  - name: service-dashboards
    orgId: 1
    folder: Services
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/services
~~~

An actual deployment configuration must verify folder/path existence, read permissions, and valid dashboard definitions. You do not need to run provisioning to learn the mechanism. Editing a provisioned dashboard directly in the UI may not persist after a file sync; operational processes must define **the source of truth** as code or UI.

### 20.4. Library Panel Dependencies During Provisioning

If dashboard JSON references a Library panel, the pipeline must ensure the library component already exists and UID mapping is valid in the target instance. Do not assume dashboard file provisioning also creates or updates Library panels via the same mechanism. Check available API/provisioning support for your version and deployment ordering.

### 20.5. Cross-Instance Consistency

If three Grafana instances need the same dashboard, one repository and pipeline is usually easier to manage than trying to “link” Library panels across instances. Even so, you must still map datasource UIDs, folders, permissions, and tenant identities at each target.

## 21. UID, Title, ID, and Versions

Sustainable reuse requires knowing which object is being referenced.

### 21.1. Dashboard UID

Dashboard URLs typically use UIDs. When creating a new dashboard, it must have an appropriate identity; if importing JSON with an already-existing UID, Grafana may prompt to overwrite or report a conflict depending on workflow. Do not confirm overwrite if you intend to create a separate copy.

### 21.2. Library Panel UID

A Library panel has a separate identity from a dashboard. Two dashboards referencing the same library panel UID have a shared dependency; two panels with the same title but different UIDs are not necessarily linked.

### 21.3. Panel Numeric ID

Panel ID is an identifier scoped to the dashboard or related definition; it does not replace dashboard UID or Library panel UID. Do not use panel ID alone to conclude two dashboards share the same Library panel.

### 21.4. Version History and Rollback

Grafana offers version history/dashboard management depending on version/config; restoring a dashboard does not necessarily restore the content of an independently modified Library panel. When rolling back an incident caused by a Library panel, act on **the right shared object** and test dependent dashboards.

### 21.5. Sharing URLs Does Not Create a Dependency

A dashboard link to another dashboard only provides navigation. Editing the destination panel does not automatically sync the source panel. The UID in a link is a navigation target, distinct from a Library panel UID referencing configuration.

## 22. Permissions and Safety When Sharing

Someone who can view a dashboard does not automatically have permission to edit a Library panel. Allowed actions depend on Grafana edition/version and RBAC/folder settings.

### 22.1. Two Permission Types to Check

- **View/query:** viewers can open the dashboard and actual data.
- **Edit/manage:** editors can modify the dashboard or Library panel.

Permission to view a dashboard does not automatically grant permission to query datasources protected by the backend/organization.

### 22.2. Sharing Must Not Breach Tenant Boundaries

A Library panel querying `service=~".*"` cannot bypass properly enforced tenant boundaries on its own. However, if backend permissions are overly broad, sharing a panel can inadvertently expand visible scope. Design backend auth and variables with least privilege.

### 22.3. Do Not Embed Secrets in Panels

Avoid placing bearer tokens, datasource passwords, API keys, PII, or sensitive info into query literals, panel descriptions, or data link URLs. A Library panel used across many dashboards multiplies exposure risk.

### 22.4. Check Permissions Before Publishing

Before attaching a Library panel to a new dashboard:
1. Test with an account belonging to the target team.
2. Test datasource query permissions.
3. Test tenant/backend scope.
4. Test links from the panel to Loki/Tempo/Explore.
5. Verify no unauthorized metadata is exposed.
6. Do not use an admin account as proof that everyone can access it.

## 23. Library Panel Change Governance

Because a Library panel is a shared dependency, it should follow a process similar to software library changes.

### 23.1. Change Proposal

Record:
- Library panel name/UID.
- Modified metric, query, unit, or threshold.
- Technical or SLO rationale.
- Dashboards expected to be affected.
- Testing and rollback approach.

### 23.2. Change Classification

| Type | Example | Risk |
|---|---|---|
| Cosmetic | Clearer title, legend | Usually low, though may affect data links |
| Display | Unit, thresholds, value mappings | Can cause misreading severity |
| Query | Metric name, aggregations, filters | Can change results across all dashboards |
| Contract | Changing `$service` to `$workload` | Can cause No data across many dashboards |
| Datasource | Changing Prometheus UID | Can cause permission/availability issues |
| Navigation | Changing dashboard UID in data link | Can cause broken links or wrong context |

### 23.3. Pre-Rollout Testing

1. Create a test panel or a new versioned Library panel if isolation is needed.
2. Test the query in Explore against a real data source.
3. Compare before/after across multiple services, envs, and time ranges.
4. Test multi-value variables and No data.
5. Verify units, thresholds, legends, and transformations.
6. Check dependent dashboards, links, and permissions.
7. Notify users.
8. Save the change through the review workflow.
9. Monitor errors after rollout.

### 23.4. Rollback

If a change breaks multiple dashboards, prioritize restoring the old Library panel definition or using a managed artifact/backup. Avoid patching each consuming dashboard individually when the fault lies in the shared component, unless emergency isolation is needed.

## 24. Observing and Handling Drift Between Copies

When choosing to copy, having no live linkage is an advantage yet creates **configuration drift**.

### 24.1. Types of Drift

- Different query formulas.
- Metric rename updated in only one copy.
- Different units.
- Different thresholds and value mappings.
- Broken data links.
- Non-existent datasource UID.
- Variables changing semantics.
- Outdated panel descriptions and runbook links.

### 24.2. Not All Drift Is Bad

A copy having a different threshold because the service has a different SLO is **intentional divergence**. Distinguish:
- **Intentional differences** — must be documented.
- **Unintentional differences** — need syncing or removal.
- **Neglected differences** — dashboard at risk of breaking due to metric/schema changes.

### 24.3. Controlling Drift

Depending on the team:
- Periodically audit copied dashboards.
- Keep dashboard JSON in Git with code review.
- Use a provisioning pipeline to roll out common fixes.
- Move truly uniform panels into Library panels.
- Store owner, last review, and metric contract.

## 25. Decision Matrix: Copy or Share?

| Scenario | Preferred Option | Rationale |
|---|---|---|
| New service needs template-like dashboard with its own SLO | Copy/template | Needs independent customization |
| Multiple dashboards use the same 5xx ratio, query/schema | Library panel | Single source of definition |
| Unstable demo/experiment | Copy regular panel | Avoid impacting production |
| Two Grafana instances in two environments | Dashboard-as-code/template | No live cross-instance sharing by default |
| Same unit/legend needed, but different queries | Template/style guide or separate panel | Insufficient condition for shared logic |
| A shared panel causes No data on multiple dashboards | Fix library contract or detach | Address dependency properly |
| Dashboard with library panel Save-as'd for testing | Inspect/Unlink per goal | Save as does not guarantee deep copy |
| Each team uses a different datasource UID/tenant | Per-environment template or separate panel | Avoid invalid shared references |
| Multiple services need the same layout, differing only by `$service` | Variables or template | Reduce unnecessary copies |
| One panel needs fixing across all dashboards | Library panel or code-driven rollout | Controlled change propagation workflow |

### 25.1. Decision Questions

Before creating:
1. Is the query logic **semantically identical**?
2. Do thresholds and units need to differ?
3. Are datasources and permissions compatible?
4. Do the dashboards share the same variable contract?
5. Who owns the shared component?
6. If edited today, do you want **everywhere** to receive the change?
7. Is there a way to test and roll back?

If question 6 is **no**, live-linking a shared Library panel is usually not appropriate.

## 26. Practice A — Copying a Dashboard and Proving Independence

**Goal:** Create a copy to edit regular panels without affecting the original dashboard.

### 26.1. Preparation

Need a lab dashboard with at least two regular panels, such as:
- HTTP request rate.
- HTTP 5xx ratio.

Lab account has permission to edit its own dashboards. Do not use production dashboards to test impact.

### 26.2. Steps

1. Open the lab dashboard **Service Overview**.
2. Use **Save as** or the equivalent copy operation.
3. Name it **Checkout Overview — Lab Copy** and choose a lab folder.
4. Verify the new dashboard's UID/URL differs from the source.
5. Open a regular panel in the new dashboard.
6. Edit its title and a display threshold.
7. Save the new dashboard.
8. Reopen the original dashboard.
9. Confirm the original regular panel **did not change**.
10. Reopen the copied dashboard and confirm the edits persist.

**Pass criterion:** The learner explains why editing the copy does not change the source and states future drift risks.

### 26.3. Exception Check

If the lab panel is a Library panel, do not run this test on that panel due to the risk of changing multiple dashboards. Pick an independent regular panel.

## 27. Practice B — Creating a Library Panel and Verifying Change Propagation

**Goal:** Use one shared panel across two lab dashboards.

### 27.1. Create Standard Panel

Create a Time series panel:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

- Title: **Request rate — by service**.
- Unit: `requests/s`.
- Legend: `service`.
- Dashboard has variables `env` and `service`.

### 27.2. Convert to Library Panel

1. Save the panel after verifying its query.
2. Select the action to create a Library panel from the panel.
3. Name it **Shared Request Rate — Lab**.
4. Record its UID and owner in the lab sheet.
5. Add that Library panel to lab dashboard A.
6. Create lab dashboard B with the same variable contract and datasource.
7. Add the same Library panel to dashboard B.
8. Reopen both dashboards and verify identical results under the same scope.

### 27.3. Safe Propagation Test

1. In the **lab environment only**, edit the Library panel's title/legend without changing semantics.
2. Save the Library panel changes.
3. Reload dashboards A and B.
4. Confirm the definition changed on both.
5. Note that this is a shared change, not two independent copies.
6. Restore the original name if required by the lab.

**Pass criterion:** The learner distinguishes one shared Library panel from two identical regular panels and identifies the blast radius of a single save.

## 28. Practice C — Checking Variable Contracts and Datasources

**Goal:** Diagnose why a Library panel works in dashboard A yet shows No data in dashboard B.

### 28.1. Scenario

Dashboard A:
- `$service` has values `checkout`/`payment`.
- `$env` has value `prod`.
- Prometheus datasource UID is a valid source.

Dashboard B:
- Variable `$service` has not been created.
- Or variable `$service` contains a different namespace.
- Or the datasource UID is inaccessible.

### 28.2. Procedure

1. Open the Library panel in dashboard A; record the interpolated query.
2. Add it to dashboard B.
3. Observe errors or No data (if any) in panel B.
4. Check Dashboard settings → Variables.
5. Check datasource UID and query permissions.
6. Create a compatible variable or adjust the lab environment to match the contract.
7. Use Query inspector to verify the sent query.
8. Reload dashboard B.
9. Document the verified root cause; do not assume No data means zero.

**Pass criterion:** The learner states that a shared panel configuration **does not mean shared dashboard variables, datasource credentials, or tenant authorization**.

## 29. Practice D — Copying a Dashboard Containing a Library Panel

**Goal:** Prove that references must be inspected after Save as.

### 29.1. Preparation

Lab dashboard A contains:
- Regular panel **Request rate**.
- Library panel **Shared Request Rate — Lab**.
- Regular panel **Queue depth**.

### 29.2. Steps

1. Save as dashboard A to dashboard B in the lab folder.
2. Open dashboard B.
3. Identify each panel as regular or Library panel via status/UI.
4. Check the Library panel UID if supported.
5. Record which panel still has a shared reference.
6. If the goal is an independent copy, use Unlink/Detach on copy B.
7. Edit the detached panel's title and save B.
8. Open A and B to verify changes no longer propagate.
9. Delete the lab copy if permitted by procedure (do not delete a Library panel still used by other dashboards).

**Pass criterion:** The learner does not claim Save as deep-copied all components without verifying.

## 30. Review Workflow When Applying Dashboard-as-Code

**Goal:** See the difference between “shared source code” and “shared runtime reference”.

1. Identify the source dashboard template in the lab's hypothetical repository.
2. Describe three `service` parameters: `checkout`/`payment`/`inventory`.
3. Generate three separate dashboard definitions in the conceptual example.
4. Record dashboard UIDs/datasource UIDs needing mapping in each environment.
5. Assume the base query is updated from an old metric schema to a new schema.
6. Determine **when** the three copies receive the change: only after the generate/deploy step.
7. Compare with a Library panel: an edit to a shared component saved in Grafana has a different scope.
8. Design reviews, diffs, and rollbacks suited to each model.
9. Do not run pipelines or write production files in this conceptual exercise.

**Pass criterion:** The learner distinguishes time-of-authoring reuse, time-of-deployment updates, and runtime references.

## 31. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Edit panel on dashboard A, dashboard B unchanged | Two copied regular panels | Edit B or use Library panel/code rollout |
| Edit one panel, multiple dashboards change together | Referencing the same Library panel | Check UID and blast radius |
| After Save as, still affected by edits to original panel | Some panels are still Library panels | Check shared references; Unlink if needed |
| Library panel shows No data in target dashboard | Missing variable, label, or datasource | Check query interpolation/UID |
| Query uses `$service` but dashboard B only has `$app` | Variable contract mismatch | Standardize names/semantics or split panel |
| Query matches too broadly after adding shared panel | `All`/multi-value variables differ | Check regex interpolation and scopes |
| JSON import asks to overwrite | Duplicate dashboard UID | Verify creating new vs. intentional update |
| Imported dashboard missing panels | Missing library dependency/plugin or JSON mapping | Check references, logs, and version support |
| Copied dashboard links back to source | Data link hardcodes old dashboard UID | Fix link/UID in dashboard B |
| Threshold displays wrong for team B | Different SLOs sharing one panel | Split component or fix contract |
| Multiple teams editing library panel | Missing owner/change control | Establish permissions and review workflow |
| Cannot edit shared panel | Restricted permissions/library permission | Ask owner; do not bypass permissions |
| Library panel works in dev but not prod | Different datasource UID/schema/tenant | Implement proper mapping |
| Panel still shows stale data after detach | Dashboard unsaved/unreloaded or query cache | Save, reload, Inspect Data |
| Rolling back dashboard does not revert shared panel | Rolled back wrong object | Restore Library panel definition |
| Copied dashboards drifted | Independent edits over time | Review JSON, use templates/provisioning |
| Provisioned dashboard overwrites UI edits | File/code is source of truth | Edit in repository and deploy |
| Library panel deleted, dashboards broken | Deleted shared object with active dependents | Inventory references before deleting |
| Panels look identical but are not shared | Two regular panels with matching config | Check library UID/references |
| Shared panel uses overly broad datasource | Insufficiently strict backend permissions | Strengthen RBAC/tenant isolation |
| Metric labels differ per service | Inconsistent instrumentation | Standardize schema or use separate panels |
| Tempo link fails even though metrics panel runs | Wrong Tempo datasource/tenant/Trace ID link | Check query path/link separately |
| Panel slows down after shared update | Heavier new query across many dashboards | Review performance and query traffic |
| Library edit exceeds team scope | Unapproved shared change | Isolate new copy, review, then roll out |

## 32. Self-Check Questions

**Question 1.** How does copying a regular panel differ from using a Library panel?

**Question 2.** Why does Save as dashboard not guarantee every panel is independent?

**Question 3.** Do two dashboards using the same Prometheus datasource share the same query by default?

**Question 4.** Does a Library panel automatically create dashboard variables on dashboard B?

**Question 5.** A Library panel uses `$service`. What must be checked before attaching it to another dashboard?

**Question 6.** Why should a shared panel not hardcode service `checkout` when intended for `payment`?

**Question 7.** Does a dashboard JSON template in Git automatically runtime-sync with all imported dashboards?

**Question 8.** What is the difference between a runtime library reference and regenerating/deploying from a template?

**Question 9.** A team wants a different threshold while keeping most of the panel layout; what should they do?

**Question 10.** Why does a Library panel used across multiple dashboards need an owner and a rollback plan?

**Question 11.** When importing dashboard JSON, why must you check the UID?

**Question 12.** How does a Library panel UID differ from a dashboard UID?

**Question 13.** If a Library panel shows No data only on dashboard B, is the fault definitely in the original query?

**Question 14.** Is deleting the original Library panel safe when you only want to detach one dashboard?

**Question 15.** Does a user who can view a dashboard automatically get permission to query Loki/Tempo?

**Question 16.** Why can copying a panel with a buggy metric still cause widespread maintenance issues even without sharing?

**Question 17.** When is using dashboard variables better than copying 20 dashboards?

**Question 18.** Do two panels with the same title, colors, and query prove they are the same Library panel?

### Suggested Answers

1. Copying creates an independent configuration; a Library panel is a referenced shared object.
2. Because the copied dashboard may retain references to existing Library panels.
3. No. Sharing a datasource does not mean sharing queries or presentation.
4. Do not assume so; variables belong to the dashboard and must be declared compatibly.
5. Variable name/type, multi-select, label semantics, datasource UID, permissions, and time range.
6. Because the payment dashboard would query checkout data, even if the dashboard title/variable says payment.
7. No. A pipeline/regeneration/deployment is needed to update the objects.
8. Runtime reference updates a shared definition; template reuse syncs via deployment.
9. Create a separate component or detach into a regular panel if the difference is intentional.
10. One change can cause multiple dashboards to show wrong numbers or No data.
11. A duplicate UID can cause collisions or overwrites instead of creating a new copy.
12. Dashboard UID identifies the dashboard; library UID identifies the shared component.
13. No. It may be due to different variables, datasources, labels, permissions, or tenants.
14. No. Deleting the original can affect all dashboards using it; Unlink the single location instead.
15. No. Query/tenant permissions are checked separately per configuration.
16. Each copy keeps the initial bug and receives no automatic fix; multiple places must be fixed.
17. When all services share the same schema, layout, and measurements, differing only by filter values.
18. No. You must verify the same library UID/reference.

## 33. Pre-Selection Checklist for Reuse Strategy

- [ ] I determined whether the problem is an **independent variant** or a **shared definition**.
- [ ] I understand copying and Library panels differ in change propagation.
- [ ] I inspect Library panel references after Save as/Import.
- [ ] I do not infer two panels are shared solely from matching titles/visuals.
- [ ] The new dashboard has an appropriate UID, title, folder, and owner.
- [ ] Dashboard links do not inadvertently point back to the source dashboard.
- [ ] I confirmed Prometheus/Loki/Tempo datasources exist with the right UIDs.
- [ ] I verified backend query permissions, tenant, and organization.
- [ ] I have a clear contract for variables `env`, `service`, `region`.
- [ ] Multi-value/All do not accidentally widen query scope.
- [ ] I compared raw queries, units, and thresholds against real data.
- [ ] Library panel has an owner, consumer list, change review, and rollback plan.
- [ ] I distinguish shared thresholds from service-specific SLOs.
- [ ] I do not hardcode a single service in a panel intended for multi-service use.
- [ ] I do not use variables as a security mechanism.
- [ ] I do not place secrets/PII in queries or data links.
- [ ] I choose detach when wanting independent changes on one dashboard.
- [ ] I do not delete a shared component while dependent dashboards remain.
- [ ] If using provisioning, the source of truth is defined as code or UI.
- [ ] If deploying across multiple instances, UID/schema mapping is handled.
- [ ] I do not assume dashboard import auto-creates all library dependencies.
- [ ] I have a way to distinguish intentional divergence from configuration drift.
- [ ] I test No data, permissions, and dashboard reloads after edits.
- [ ] I saved and reopened both source and target dashboards to verify the relationship.

## 34. Key Takeaways

**Copying dashboards** helps quickly bootstrap an independent version whose queries, layout, thresholds, datasources, and links can be edited without auto-syncing to the source. In exchange, copies easily suffer **drift** and need separate maintenance. **Sharing Library panels** lets multiple dashboards use one consistent panel definition; in exchange, every edit to the shared component must evaluate **blast radius, variables, datasource, permissions, performance, and rollback**.

Do not conclude from Save as that every panel was deep-cloned: **the new dashboard may still contain linked Library panels**. Do not conclude from matching titles/queries that panels are shared: check the actual UID/reference. Dashboard variables, datasource credentials, and backend tenants are not automatically shared just because a panel is a Library panel.

With dashboard-as-code/provisioning, consistency usually comes from **templates and deployment pipelines**, not a live reference across dashboards. Choose the method matching the desired lifecycle: **copy when independent changes are needed; use Library panels when a single change should be managed centrally; consider dashboard-as-code with testing, mapping, and version governance when standardizing across environments**. In all three cases, what matters most is that operators know **whether they are using an independent copy or a shared component, who owns it, and what a change will impact**.