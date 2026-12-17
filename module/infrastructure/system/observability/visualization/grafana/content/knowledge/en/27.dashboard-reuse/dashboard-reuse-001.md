# Organizing Dashboards Using Folders, Tags, and Naming Conventions

> **Chapter:** Dashboard Reuse  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning to analyze system incidents.

An organization may start with a few Grafana dashboards named “Overview”, “Service metrics”, or “Copy of API Monitoring”. After a year, the number of dashboards can grow into the hundreds: copies appear across multiple folders, on-call responders cannot find the official page, old dashboards point to datasources that no longer exist, and Editor permissions are granted more broadly than needed. **The problem is not a lack of charts, but how dashboards are categorized, discovered, and owned.**

This lesson builds a convention that can be applied immediately, combining three fundamental organizational tools:

1. **Folders:** define location, ownership scope, and management/access control boundaries.
2. **Dashboard tags:** describe multiple characteristics of a dashboard for searching, filtering, and cross-cutting classification.
3. **Naming conventions:** help users recognize the goal, service, and scope directly from search results.

In the *Dashboard Reuse* chapter, “reuse” does not mean copying a page for every team or every cluster. A standard dashboard placed in the right folder, with consistent tags, reasonable query variables, and a stable UID will be much easier for multiple users to find and reuse. The content focuses on dashboards in Grafana, with ties to Prometheus, Loki, and Tempo; do not substitute tags for access permissions and do not confuse dashboard tags with metric labels.

**Learning outcomes:** design a folder tree based on ownership; distinguish folders and tags; name dashboards according to rules; manage tags with a standardized vocabulary; preserve UIDs and links during reorganization; evaluate inherited permissions; organize provisioned/GitOps dashboards; plan legacy dashboard migration; and test discoverability, access permissions, and reuse.

## 1. Four Concepts That Must Be Distinguished

| Concept | Primary Question | Example | Do Not Use For |
|---|---|---|---|
| **Folder** | Which management scope does the dashboard belong to? | `Checkout Team / Operations` | Assigning multiple unrelated topics simultaneously |
| **Dashboard tag** | What characteristics does the dashboard have? | `team:checkout`, `signal:logs`, `intent:triage` | Granting permissions or protecting data |
| **Dashboard title** | What does the reader need to recognize? | `Checkout | Service | RED overview` | Replacing the UID or describing every setting |
| **Dashboard UID** | Which dashboard is stably identified? | `checkout-red-overview` | Displaying semantics to users |

Folders have a hierarchical structure; each dashboard resides in **one** folder within a Grafana organization. Tags are a set of attributes: a dashboard can have multiple tags and appear in multiple different filter results. A title can change when the dashboard changes its goal or language; the UID should be kept stable because links/provisioning may rely on it.

### Illustration

~~~text
Folder: Checkout Team / Operations
Dashboard title: Checkout | Service | RED overview
Dashboard UID: checkout-red-overview
Tags:
  - team:checkout
  - intent:overview
  - signal:metrics
  - maturity:stable
  - scope:service
~~~

If you move a dashboard to another folder while keeping its UID, the dashboard identity usually remains stable within the same Grafana organization. However, access permissions may change due to the new folder; do not equate “the link still works” with “users are still allowed to view it”.

## 2. Why Not Put Everything into a Single List?

Suppose the Checkout team uses three data sources:

- Prometheus to view request rate, error ratio, latency, and resource utilization.
- Loki to analyze application errors, deployment logs, and request IDs.
- Tempo to investigate spans, trace waterfalls, and dependency latency.

A single dashboard can use multiple sources. If you create top-level folders named `Metrics`, `Logs`, `Traces`, users will have to decide “where does a combined dashboard go?”, and the same service gets split apart by technology.

**Pragmatic rule:** use folders primarily for **ownership and access control**, tags for **cross-cutting classification axes** such as signal, intent, and maturity; and let the title express the operational question.

### Deciding by Questions

| Question | Recommended Organization |
|---|---|
| Who is responsible for updating the dashboard? | Folder by team/owner |
| Who is allowed to view or edit? | Folder permissions; avoid parent folders with overly broad permissions |
| Is the dashboard for incidents or capacity? | Tag `intent:triage` or `intent:capacity` |
| Does the dashboard primarily use logs or metrics? | Tag `signal:logs` / `signal:metrics`; multiple tags can be attached |
| Is the dashboard official or experimental? | Tag `maturity:stable` / `maturity:draft` |
| Which service does the dashboard serve? | Title, tag `service:checkout`, and a service variable if shared |
| Does the dashboard serve production separately due to different permissions? | Separate folder by security boundary, not just a tag |

There is no single folder tree that fits every organization. If two groups have different permissions or different release lifecycles, placing them in two folders with clear ownership is usually more important than keeping the tree very shallow.

## 3. Designing a Folder Tree by Ownership

Example for a multi-team system:

~~~text
Dashboards (Grafana UI)
├── Shared Operations
│   ├── On-call
│   └── Platform Overview
├── Platform Team
│   ├── Kubernetes
│   └── Observability Backends
├── Checkout Team
│   ├── Service Monitoring
│   └── Incident Diagnostics
└── Payments Team
    ├── Service Monitoring
    └── Incident Diagnostics
~~~

In the diagram, “Dashboards” is Grafana's root page, not necessarily an actual folder name. Top-level folders represent ownership boundaries; subfolders classify by task. A Checkout dashboard can contain metrics, logs, and trace links all on the same page.

### Naming and Depth Constraints

According to current Grafana documentation:

- Folders can be nested **up to four levels deep**; verify the capability of the deployed version.
- **Folder names must not contain underscores (`_`) or percent signs (`%`)**.
- If a folder contains Grafana Alerting resources, **avoid slashes (`/` or `\`)** in the name because alert rules have restrictions on these characters.
- Folder names need to be clear and sufficiently distinct in their creation location; do not create multiple nearly identical folders that lead users to mistake them for two official versions.

Examples of good names: `Checkout Team`, `Production Operations`, `API Diagnostics`. Do not use `checkout_team` or `99% Health` as a folder name.

### When Do You Need Another Level?

Add a subfolder when at least one clear need arises:

1. There is a subgroup with separate responsibility or a separate lifecycle.
2. There is a permission boundary that needs to be separated.
3. There are too many dashboards at the same level, making manual browsing difficult.
4. There is a set of dashboards that needs separate provisioning/review.

Do not create a subfolder for a single dashboard just to make the folder tree look complete. Deep nesting makes navigation long, especially on small screens.

## 4. A Folder Is Not Just a Presentation Directory

Grafana uses folders as the access management unit for dashboards and several other resources, including alert rules and library panels depending on feature/version. Permissions granted on a folder are inherited down to subfolders and dashboards inside it.

### View / Edit / Admin Model

| Folder Permission | Primary Capabilities | Suitable Group |
|---|---|---|
| **View** | View the folder, permitted dashboards, and related resources | On-call/viewers |
| **Edit** | Create/edit dashboards and supported resources in the folder | Maintainers |
| **Admin** | Manage folder permissions in addition to Edit permissions | Team owners/administrators |

Effective permissions also depend on organization roles and Enterprise/Cloud RBAC. A user who has permissions from a parent folder will **not have their permissions reduced by a narrower rule on a child folder**; Grafana applies effective permissions according to inheritance/precedence rules rather than taking a lower level on a child folder to block a higher permission on a parent folder.

### Incorrect Example

~~~text
Production
├── Public Dashboards
└── Sensitive Diagnostics
~~~

If all Editors already have Edit permission on `Production`, setting View-only on `Sensitive Diagnostics` will unlikely remove the inherited Edit permission. To achieve true permission separation, design the parent folder and appropriate branches from the start.

### Recommended Example

~~~text
Shared Dashboards       → all relevant viewers: View
Payments Team           → payments maintainers: Edit/Admin
Restricted Operations   → authorized incident group only
~~~

Do not treat a title, dashboard tag, or hidden variable as a security boundary. Datasource/backend tenant permissions must still be configured appropriately, especially when panels query Loki logs or Tempo traces containing sensitive information.

### Default Permissions When Creating a Folder

Current Grafana documentation distinguishes between **folders created via UI** and **folders created as-code**: default permissions can differ. For example, a UI folder may have grants for the organization roles Viewer/Editor/Admin, whereas an as-code folder only has the declared grants along with the default Admin role permission. After creating a folder, always **verify actual effective permissions** rather than relying on assumptions.

## 5. Dashboard Tags Are Search Metadata, Not Metric Labels

In Grafana, **dashboard tags** serve to categorize dashboards in the UI. They are not the same as:

- **Prometheus labels:** dimensions of a metric series, e.g., `service_name="checkout"`.
- **Loki stream labels:** labels for selecting log streams, e.g., `environment="prod"`.
- **OpenTelemetry attributes:** metadata of a resource/span/log.
- **Dashboard template variables:** selections such as `${environment}`, `${service}` used to parameterize queries.

For example, a dashboard having the tag `signal:traces` does not mean Tempo queries will run, does not prove a Tempo datasource is configured, and does not automatically grant trace query permissions.

| Attribute | Dashboard Tag | Prometheus Label | Dashboard Variable |
|---|---|---|---|
| Purpose | Classify dashboards | Identify time series dimensions | Control query selection |
| Attached to | Dashboard metadata | Metric samples/series | Dashboard state |
| Grafana search | Yes, via tag filter | Does not directly replace dashboard tags | Does not replace dashboard search |
| Access control | No | Not Grafana RBAC | Not Grafana RBAC |
| Example | `intent:triage` | `service="checkout"` | `service = checkout` |

A tag cannot change a query, time range, permissions, or datasource. Use tags as **a cataloging system**, and do not turn them into business logic.

## 6. Designing a Standardized Tag Vocabulary

You do not necessarily need hundreds of tags. A small, controlled vocabulary delivers higher search effectiveness than ad-hoc keywords.

### Recommended Tag Set

| Axis | Example Tags | Meaning |
|---|---|---|
| Team owner | `team:checkout`, `team:platform` | Team maintaining the content |
| Intent | `intent:overview`, `intent:triage`, `intent:capacity` | Operational task the dashboard supports |
| Primary signal | `signal:metrics`, `signal:logs`, `signal:traces` | Primary data/signal |
| Scope | `scope:service`, `scope:instance`, `scope:cluster` | Aggregation level |
| Maturity | `maturity:draft`, `maturity:stable`, `maturity:deprecated` | Governance status |
| Domain | `domain:payments`, `domain:checkout` | Product domain |
| Environment | `env:prod`, `env:staging` | Only when the dashboard is dedicated to a single environment |
| Platform | `platform:k8s`, `platform:vm` | Dominant runtime type |

The `group:value` syntax here is a **team convention**, not a filter syntax with special meaning automatically parsed by Grafana. Grafana treats each string as a tag.

### Tag Selection Principles

1. Use one standard spelling, e.g., lowercase and hyphens in the value part.
2. Do not create all three of `team:payments`, `team:payment`, and `payments-team` for the same team.
3. Keep the number of tags practical, e.g., 3–7 tags for a typical dashboard; this number is a **governance recommendation**, not a system limit.
4. Tags must reflect reality; a dashboard without logs should not have `signal:logs` attached.
5. Use `maturity:deprecated` when there is a retirement plan, rather than leaving an old version unmarked.
6. Do not attach `env:prod` to a dashboard whose variable lets users select both staging and production if the tag makes users think it is only for production.
7. Each tag is **at most 50 characters long, including spaces**, according to current Grafana documentation.

### Why Standardized Spelling Matters

When adding an existing tag, Grafana requires typing the exact same spelling; typing a different spelling may create a new tag. Therefore, maintain a tag catalog approved by the governance team, such as a mapping table and a rule to review new tags in pull requests.

## 7. Combining Multiple Tags to Find Dashboards

On the Dashboards page, users can filter by tags. **When multiple tags are selected, Grafana returns dashboards containing all selected tags** — an intersection (*AND*) relation, not a union (*OR*).

### Example

| Dashboard | Tags |
|---|---|
| Checkout | Service | RED overview | `team:checkout`, `intent:overview`, `signal:metrics` |
| Checkout | Incident | Logs | `team:checkout`, `intent:triage`, `signal:logs` |
| Checkout | Incident | Traces | `team:checkout`, `intent:triage`, `signal:traces` |
| Payments | Incident | Logs | `team:payments`, `intent:triage`, `signal:logs` |

Filtering `team:checkout` + `intent:triage` returns the two Checkout Incident dashboards above. Adding `signal:logs` leaves only the Logs dashboard, because the Traces dashboard does not have the Logs tag.

### Search Strategies

- **Find by ownership:** select `team:checkout`.
- **Find incident-response dashboards:** select `intent:triage`.
- **Find Checkout logs dashboards:** select both `team:checkout` and `signal:logs`.
- **Find by specific name:** search for the string “Checkout” or “RED overview” on the Dashboards page.
- **Not found:** check tag spelling, folder, permissions, and the case where searching inside a folder does not include results from subfolders.

According to Grafana documentation, name search is case-insensitive. For dashboard tags specifically, use consistent spelling/casing to avoid duplicate categorization.

## 8. Dashboard Naming Conventions: Readers Must Recognize Purpose

An easy-to-apply rule for application dashboards:

~~~text
<Service or system> | <Scope> | <Intent>
~~~

Examples:

| Unclear Name | Recommended Name | Why It Is Better |
|---|---|---|
| `Overview` | `Checkout | Service | RED overview` | Includes service and intent |
| `Dashboard 2` | `Checkout | Instance | Pod health` | Includes investigation scope |
| `Logs copy` | `Checkout | Logs | Error triage` | Distinguishes content type |
| `Kubernetes` | `Platform | Cluster | Capacity` | States aggregation level |
| `Metrics new final` | `Payments | Service | Latency & errors` | Does not contain temporary editing status |
| `Prod dashboard` | `Shared Services | Service | Availability` | Clearly states business scope |

The `|` separators are used to divide parts in the **title**; this is a stylistic choice, not Grafana syntax. If a name is long, keep the key distinguishing part at the beginning so search results are easy to read.

### Order and Consistency

- **Part 1 — System/service:** Checkout, Payments, Platform, Kafka.
- **Part 2 — Scope:** Service, Instance, Cluster, Node, Operation, Dependency.
- **Part 3 — Intent:** Overview, RED, Logs, Traces, SLO, Capacity, Triage.
- **Part 4 — Environment:** add `(Prod)` or `(Staging)` only if there are genuinely separate dashboards with different variable scopes.

Do not put `Prod` in the title if the same dashboard has a selector for both staging and production that users can change. In that case, a neutral title and the `environment` variable represent the current state more accurately.

### Language and Characters

An organization can use Vietnamese or English; what matters is using **one approved standard**. For example:

~~~text
Checkout | Dịch vụ | Tổng quan RED
Checkout | Instance | Sức khỏe pod
Checkout | Thao tác | Lỗi và độ trễ
~~~

Do not add timestamps, creator initials, or “final-v3” to official dashboard names. Change history belongs in version control or dashboard history, not in the title.

## 9. Title, Slug, UID, and Stable Links

Grafana dashboards have a UID used in URLs, typically in the form:

~~~text
/d/checkout-red-overview/checkout-service-red-overview
~~~

Where:

- `checkout-red-overview`: dashboard UID (stable identifier within the Grafana instance/org).
- `checkout-service-red-overview`: human-readable slug part, which can change when the title changes.

**Principle:** assign a stable UID right when creating a dashboard managed as code or when preparing to share it widely. Changing the title or moving folders is not a reason to generate a new UID; doing so can break links, bookmarks, and integrations.

### UID Patterns

~~~text
checkout-service-overview
checkout-instance-health
checkout-logs-triage
platform-k8s-capacity
payments-service-latency
~~~

UIDs should be short, distinctive, non-colliding within the corresponding Grafana scope, and free of sensitive information. When importing dashboard JSON into another instance, check for collisions with existing dashboards sharing the same UID to avoid unintended updates.

### Changes That Can Cause Impact

| Action | UID | Links / Permissions |
|---|---|---|
| Rename title | Usually kept if only editing the title | Slug changes; UID-based links still resolve the dashboard |
| Move folder | Usually keeps UID | New folder permissions may change access |
| Duplicate / Save as | Needs a new UID for the new copy | Links must point to the new UID if viewing the copy |
| Re-provision with same UID | Grafana may update the existing dashboard | Review configuration to avoid unintended overwrites |
| Delete dashboard | UID no longer points to an active resource | Check restore capability, links, and dependencies |

**Do not treat a URL UID as a security layer:** anyone accessing the resource is still subject to RBAC/datasource authorization; knowing the UID must not grant additional permissions.

## 10. Dashboard Description and Supporting Metadata

Folder/tags/title help **find** a dashboard; the description helps the searcher **know whether to use** that dashboard.

A good description answers:

- Which service or component does the dashboard monitor?
- Is the purpose overview, capacity, SLO, or incident triage?
- Which data sources are used (Prometheus, Loki, Tempo)?
- Which variables determine the scope?
- Who is the owner and what is the support channel?
- Are there any limitations: sampling, retention, deprecated metrics, missing datasource?
- Is the dashboard official/experimental/deprecated?

### Sample Description

> Official dashboard for the Checkout team, used to investigate traffic, error ratio, and p95/p99 latency by environment/cluster/service. Metrics come from Prometheus; data links open Loki logs and Tempo traces when a trace ID is present. Owner: Checkout Team. Scope: one environment and cluster at a time. Traces may be incomplete due to sampling/retention. The dashboard is managed via GitOps; propose changes via code review.

If the organization uses a separate dashboard catalog or runbook, you can add a link in the description or dashboard links, but do not embed secrets, tokens, or URLs containing PII.

## 11. Procedure for Creating Folders and Assigning Dashboards in the UI

### Creating a Folder

1. Open Grafana and go to **Dashboards**.
2. Select **New → New folder**, or open a parent folder and create a subfolder.
3. Enter a clear name without `_` or `%`; avoid slashes if storing alert rules.
4. Check the position in the tree and the four-level limit.
5. Select Create.
6. Open the folder and verify permissions under **Folder actions → Manage permissions** or the equivalent UI.

The UI and menu names may vary by Grafana version. Do not assume a folder was created if the user lacks Folder Creator/Edit permission; check the notification message and the actual tree.

### Placing a Dashboard into a Folder

1. Open the dashboard to move or create a new dashboard.
2. Select the appropriate folder when clicking Save, or use the Move action on the Dashboards page.
3. Keep the UID unchanged when only moving the same dashboard to another folder.
4. Confirm the dashboard appears in the target folder.
5. Test the direct URL and check user roles after moving.
6. If the dashboard is managed by provisioning, edit the provisioning/GitOps source first to prevent UI changes from being overwritten.

### Do Not Delete Folders for a “Quick Cleanup”

Deleting a folder can affect dashboards and related resources, and current Grafana documentation warns that folder deletion is immediate and not reversible like dashboard deletion history. Before deleting, inspect all contents, owners, permissions, and dependencies.

## 12. Assigning Tags and Verifying Search

According to recent Grafana UIs:

1. Open the dashboard.
2. Select **Edit → Dashboard options → View all settings** (or the equivalent path in the running version).
3. Under **General → Tags**, enter an existing tag or add a new tag.
4. Spell the tag according to the standard catalog.
5. Save the dashboard.
6. Return to Dashboards and confirm the tag appears in the Tags column.
7. Filter by individual tags and combinations of multiple tags to verify results.

### Specific Verification Test

Assign the tags:

~~~text
team:checkout
intent:overview
signal:metrics
scope:service
maturity:stable
~~~

Filtering `team:checkout` + `intent:overview` must show the dashboard. Adding `signal:logs` to the filter should not show it if the dashboard only has `signal:metrics`. This is the expected behavior of AND filtering.

### Do Not Create Synonymous Tags

If the standard catalog uses `intent:triage`, do not casually add `incident`, `debug`, `troubleshooting` as three separate tags with the same meaning unless there is a rule distinguishing them. When the vocabulary needs expansion, change the definition once and apply it consistently.

## 13. Discoverability: Browse, Search, Tags, and Links

There are four ways users find a dashboard again:

| Method | When Useful | Risk Without Governance |
|---|---|---|
| Browse folders | Know the team/owner | Tree too deep or dashboard in wrong folder |
| Search title | Know the service, scope, intent | Many identical titles |
| Filter by tags | Know the task type/signal/maturity | Misspelled, missing, or excessive tags |
| Dashboard links/bookmarks | Navigating from overview to detail | Link uses old UID or lacks permissions |

In Grafana, searching by name can match substrings and is case-insensitive. When searching **inside a folder**, results do not automatically include all subfolders; to search the entire tree, return to the root Dashboards page or use the appropriate search scope.

### On-Call Scenario Example

An on-call responder needs Checkout's logs dashboard:

1. Search `Checkout` in Dashboards.
2. Or filter `team:checkout` + `signal:logs`.
3. Select the page named `Checkout | Logs | Error triage`.
4. Use dashboard variables to select the right environment, cluster, and service.
5. From there, open Tempo if a trace ID and permissions are available.

This is **practical reusability**: the on-call responder does not need to ask anyone for “the latest link” or create a copy just to change a few selectors.

## 14. Reusing Dashboards Before Deciding to Copy

A dashboard with three variables—`environment`, `cluster`, `service`—can serve multiple services and clusters if:

- Datasources and metric/log schemas are compatible.
- Access permissions for all users are satisfied.
- Queries are properly parameterized and do not hard-code service names.
- Panels carry the same meaning across the selected services.
- An owner is responsible for the shared dashboard and reviews changes.

### Example Shared Overview Template

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

This PromQL assumes `http_requests_total` has these labels; verify in Explore first. The dashboard can select checkout or payment without using Save as for a new copy. Keep the variable on the dashboard and use tags to let users know it is a shared dashboard.

### When Should You Create a Separate Dashboard?

| Situation | Recommended Solution |
|---|---|
| Two services use the same metrics/labels and the same panel set | One dashboard using variables |
| Two services have different owners but the same read permissions | Shared folder or shared dashboard with clear ownership |
| A specialized service has unique business/operation metrics | A dedicated dashboard with its own name/UID |
| Production and staging require **different access permissions** | Separate folders and/or dashboards by security boundary, plus datasource/backend authorization |
| Need to test major changes without affecting on-call | A separate draft copy with a clear UID/maturity tag |
| Need an immutable historical snapshot for reporting | An export/snapshot with a lifecycle, not mislabeled as the official live dashboard |

**Do not create `Checkout Overview - copy`, `Checkout Overview - Copy 2` just because different people prefer different time ranges.** The time picker and variables solve most display differences.

## 15. Dashboard Reuse vs. Library Panel Reuse

Folders, tags, and naming help users **find and reuse dashboards**. **Library panels** are a different mechanism: a panel can be managed and reused across multiple dashboards, enabling reuse of the panel definition according to supported features/versions.

### Distinction

| Need | Suitable Tool |
|---|---|
| Users finding the official dashboard for Checkout | Folder + title + tags |
| One dashboard serving multiple services | Variables/datasource mapping |
| Multiple dashboards displaying the same standard SLO or latency panel | Library panel if capabilities fit |
| One dashboard linking to another dashboard | Dashboard links/Data links with UID |
| Creating dashboards from Git-managed configuration | Dashboard provisioning/IaC |

A library panel has its own lifecycle and permissions tied to folders; it does not replace dashboard tags, titles, and variable conventions. If a panel query depends on variables, every dashboard using that panel must provide variables/labels with compatible meanings.

### Example Panel Reuse Failure

A library panel defines `${service}` but is added to a dashboard that has no `service` variable. The result can be No data or an invalid query. Placing a shared panel in the right folder does not automatically create dashboard variables; dependencies must be checked before reuse.

## 16. Dashboard Links and UIDs Give the Catalog Navigation Paths

After organizing folders and tags, build investigation flows from overview to detail:

~~~mermaid
flowchart LR
    O["Shared Operations / Fleet overview"] --> S["Checkout | Service | RED overview"]
    S --> I["Checkout | Instance | Pod health"]
    S --> L["Checkout | Logs | Error triage"]
    S --> T["Checkout | Traces | Trace search"]
    I --> L
    L --> T
~~~

Dashboards can reside in different folders if permissions/owners need separation. Links should use **UIDs**, not manually constructed folder/title paths to locate the destination.

### Example Dashboard Path

~~~text
/d/checkout-instance-health/checkout-instance-pod-health?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

In Data links, you can forward the current time range and variables:

~~~text
/d/checkout-instance-health/checkout-instance-pod-health?${__all_variables}&${__url_time_range}
~~~

Only use `${__all_variables}` when both dashboards have the same variable names/meanings. If the destination uses different variable names, map explicitly with `var-<target-name>`. Do not let a link open the right UID with the wrong environment or time range.

### Checks Before Reorganizing

1. List dashboards that act as hubs/landing pages.
2. Identify the target UIDs currently being linked to.
3. Record cases where links point to unstable title/slug URLs.
4. Change folder/title without changing UID when only changing organization.
5. Test links under Viewer permissions.
6. Confirm variable state and time range are preserved.

## 17. Provisioning: Folder, Title, Tags, and UID as Code

In GitOps deployments, dashboard properties and folder placement should be **managed at the configuration source**, not just edited manually in the UI. Grafana supports file provisioning for dashboards; newer platforms may additionally use Terraform, APIs, Git Sync, or resource-oriented workflows depending on version.

### File Provider YAML (Example)

~~~yaml
apiVersion: 1
providers:
  - name: checkout-dashboards
    orgId: 1
    folder: Checkout Team
    folderUid: checkout-team
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards/checkout
~~~

Explanation:

- `name`: provider identifier, not the dashboard name.
- `orgId`: organization containing the dashboard.
- `folder` and `folderUid`: identify the target folder according to provider/version capabilities.
- `type: file`: reads dashboards from the filesystem.
- `disableDeletion`: controls deletion behavior when provisioned files are removed; must be tested per version.
- `updateIntervalSeconds`: interval for checking source content.
- `allowUiUpdates: false`: prevents editing the source of truth via the UI.
- `options.path`: directory containing the dashboard definition files.

This is an **illustrative configuration sample for learning**, not an action run on a live system. In a real environment, verify the Grafana version, filesystem mount, read permissions, `orgId`, and provider configuration. Do not create overlapping providers where ownership already exists.

### Dashboard Metadata in JSON

~~~json
{
  "uid": "checkout-red-overview",
  "title": "Checkout | Service | RED overview",
  "tags": [
    "team:checkout",
    "intent:overview",
    "signal:metrics",
    "scope:service",
    "maturity:stable"
  ],
  "timezone": "browser",
  "refresh": "30s"
}
~~~

This is an **attribute excerpt** of the dashboard model, not a complete dashboard JSON file with all panels, `schemaVersion`, and fields required by the running version. When exporting from Grafana, preserve the exact export structure for your model/version (classic JSON or v2 resources) and edit metadata in the managed source.

### Folders from Filesystem Directory Structure

If you want to build Grafana folders matching the file structure, the provider supports:

~~~yaml
apiVersion: 1
providers:
  - name: team-dashboards
    type: file
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: true
~~~

When using `foldersFromFilesStructure: true`, **do not simultaneously configure `folder` or `folderUid` on that provider**. Current documentation describes reconstructing nested folders from the filesystem, up to the four-level depth limit.

### Two Strategies, Do Not Mix Arbitrarily

| Strategy | Benefit | Caveat |
|---|---|---|
| Provider pointing to fixed folder/UID | Clear ownership separation per provider | Maintain folder IDs when migrating across instances |
| `foldersFromFilesStructure` | Tree on disk mirrors Grafana tree | Do not set `folder`/`folderUid` on this provider; verify folder names/depth |

Creating two providers managing the same UID/dashboard can lead to update contention. Define one source of truth per UID.

## 18. Combining Provisioning with Permissions

**Dashboard provisioning does not automatically mean the right folder permissions are applied.** Placing a dashboard in a folder does not grant the exact desired team permissions. Grants can be managed via Grafana UI, API, Terraform, or the corresponding RBAC tool, depending on policy and version.

### Controlled Workflow

1. Create/identify the folder with a stable UID.
2. Determine the owner, team View/Edit/Admin access, and inherited permissions.
3. Grant folder permissions via an organization-approved mechanism.
4. Deploy the dashboard JSON with standard UID/title/tags into the folder.
5. Test with a Viewer account and an Editor account.
6. Verify data sources: datasource access and backend tenant.
7. Repeat testing after every folder move or ownership change.

### Watch Out for As-Code vs. UI

Current Grafana documentation warns that UI-created folders and as-code-created folders may initialize different default permissions. You cannot predict permissions solely from the folder name. Check effective permissions; if a group already has high permissions from a parent folder, assigning a lower permission on a child will not actually restrict them.

### Do Not Use Tags for Security

For example, a tag like `confidential` or `team:security` only helps classification; **it does not restrict who can view the dashboard, queries, or data**. If a dashboard must contain logs with sensitive information, you must design appropriate folder/datasource/backend permissions and enforce data minimization.

## 19. Migrating Legacy Dashboards to the New Structure

A successful reorganization is not just bulk renaming. It requires inventory, owner approval, UID stabilization, permission verification, and tracking redirects/links.

### Phase 1 — Inventory

Record for each dashboard:

| Field | Meaning |
|---|---|
| Current UID | To preserve links and identity |
| Current Title | Identify the dashboard during inventory |
| Current Folder | Current location and inherited permissions |
| Owner/team | Who is responsible |
| Data sources | Prometheus/Loki/Tempo or other sources |
| Current Tags | Existing classification |
| Purpose | Overview, triage, capacity, SLO, etc. |
| Status | Stable, draft, duplicate, deprecated |
| Dependent Links | Dashboard hubs, runbooks, alert links, bookmarks |
| Management Source | UI, provisioning file, Terraform, Git Sync |

### Phase 2 — Target Design

1. Propose folders by ownership and security boundaries.
2. Approve a shared tag dictionary.
3. Name dashboards by service/scope/intent.
4. Keep the UID for dashboards that remain the same resource.
5. Create a new UID only if genuinely creating a different dashboard.
6. Mark old duplicates with a maturity tag and a description linking to the replacement.

### Phase 3 — Migration

- Back up/export definitions following existing workflows.
- Migrate a small group first, e.g., one service's dashboards.
- If dashboards are provisioned, update the managed source first.
- Avoid changing UID simultaneously with folder, title, datasource, and variables unless necessary; reduce variables when troubleshooting errors.
- Do not delete old folders before checking dashboards, alert rules, library panels, and permissions.
- Verify links/runbooks/alert annotations and Viewer state.

### Phase 4 — Acceptance

Run the search, tag, permission, and link matrix. Follow on-call feedback, update the catalog, and only delete/deprecate old versions once you have verified the official dashboard meets operational needs.

## 20. Dashboard Ownership and Lifecycle

Sustainable reuse requires knowing **who maintains it**, **its trust status**, and **when to review it again**.

### Recommended Lifecycle

~~~mermaid
flowchart LR
    D["maturity:draft"] --> R["Review owner + schema + RBAC"]
    R --> S["maturity:stable"]
    S --> U["Usage / incident feedback"]
    U --> S
    S --> P["maturity:deprecated"]
    P --> A["Archive / remove per policy"]
~~~

The tags above are metadata only. Grafana **does not automatically transition states**, archive, or delete a dashboard just because it has the `maturity:deprecated` tag. An owner review process and appropriate deployment actions are required.

### Sample Governance Rules

| Status | Meaning | Required Actions |
|---|---|---|
| `maturity:draft` | Under development or testing | Record owner; do not treat as an official on-call source |
| `maturity:stable` | Tested and operational | Periodically verify schema, refresh, links, and permissions |
| `maturity:deprecated` | Will no longer be maintained | Attach replacement link, migration deadline, and owner |

Also check for metric/label drift, datasource UID changes, excessive duplicates, and ownerless dashboards. A periodic review process (e.g., quarterly) can be suitable, though the cadence is decided by the operations team.

### Avoiding “Ownerless” Dashboards

When a team is renamed or merged:

1. Transfer ownership to the receiving team.
2. Review folder permissions.
3. Update `team:...` tags and descriptions.
4. Review links/triggers from on-call dashboards.
5. Verify the source of truth in GitOps.

Do not just edit the title and leave the old team's Editor permissions intact.

## 21. Practical Scenario: Reorganizing 12 Dashboards

Suppose a lab system has 12 dashboards:

| ID | Old Name | New Name | Folder | Primary Tags |
|---|---|---|---|---|
| D01 | Overview 1 | Checkout | Service | RED overview | Checkout Team / Service Monitoring | team:checkout, intent:overview, signal:metrics |
| D02 | Error logs | Checkout | Logs | Error triage | Checkout Team / Incident Diagnostics | team:checkout, intent:triage, signal:logs |
| D03 | Traces new | Checkout | Traces | Request diagnostics | Checkout Team / Incident Diagnostics | team:checkout, intent:triage, signal:traces |
| D04 | Pods | Checkout | Instance | Pod health | Checkout Team / Service Monitoring | team:checkout, scope:instance, signal:metrics |
| D05 | Overview 2 | Payments | Service | RED overview | Payments Team / Service Monitoring | team:payments, intent:overview, signal:metrics |
| D06 | Logs payments | Payments | Logs | Error triage | Payments Team / Incident Diagnostics | team:payments, intent:triage, signal:logs |
| D07 | Slow requests | Payments | Operation | Latency | Payments Team / Service Monitoring | team:payments, scope:operation, signal:metrics |
| D08 | DB traces | Payments | Traces | Dependencies | Payments Team / Incident Diagnostics | team:payments, signal:traces, intent:triage |
| D09 | K8S health | Platform | Cluster | Health | Platform Team / Kubernetes | team:platform, scope:cluster, signal:metrics |
| D10 | Kubernetes capacity | Platform | Cluster | Capacity | Platform Team / Kubernetes | team:platform, intent:capacity, signal:metrics |
| D11 | Loki dashboards | Platform | Loki | Backend health | Platform Team / Observability Backends | team:platform, signal:metrics, domain:observability |
| D12 | SRE master | Shared | Fleet | On-call overview | Shared Operations / On-call | intent:overview, scope:service, maturity:stable |

These names, folders, and tags are **design examples**, not resources already created in Grafana. Dashboards that remain the same resource keep their UID during migration; generate a new UID only when using Save as for an independent dashboard.

### Why Might D01 and D05 Not Need to Exist Separately?

If Checkout and Payments share the same schema and access permissions, a `Shared | Service | RED overview` dashboard with a `service` variable can replace two separate copies. However, if the services have distinct owners, different SLOs, or different permissions, two dashboards may be justified. Base the decision on change/ownership needs rather than minimizing dashboard count at all costs.

## 22. Troubleshooting: Finding the Wrong Dashboard or Losing Permissions

| Symptom | Common Cause | Resolution |
|---|---|---|
| Multiple dashboards named `Overview` | Title lacks service/scope | Apply naming convention |
| Searching `checkout` misses the needed page | Inconsistent title/tags or page in another folder | Search by name/UID and filter by exact tags |
| Filtering two tags returns no results | Grafana applies AND logic | Check tag combination |
| Near-identical tag appears twice | Different spelling/casing | Standardize tag dictionary |
| Cannot create folder | Missing Folder Creator/Edit or invalid name | Check permissions and characters |
| Folder name with `_` or `%` rejected | Folder naming restriction | Use spaces or hyphens |
| Alerting folder contains a slash | Alert placement restriction on folders | Rename folder appropriately |
| Cannot create a new child level | Hit nesting depth limit | Redesign tree to at most four levels |
| Viewer loses access after move | Target folder inherited permissions differ | Check effective folder permissions |
| Cannot restrict Editor in subfolder | Parent already granted broad Edit | Change parent topology/permissions |
| User sees right folder but query errors | Improper datasource/backend permissions | Check data source permissions |
| Old link opens wrong dashboard | UID changed/collided or import overwrote | Check UID/source of truth |
| Renaming title changes slug | Title-derived URL slug changed | Use stable UID, verify redirects |
| Dashboard disappears after deploy | Provisioning source differs from UI | Edit files/IaC and deploy |
| Tags revert to old values | Provisioning overwrites UI changes | Update tags in dashboard definition |
| Created new copy but still links to old | Link kept source UID | Assign new UID to genuinely independent copy |
| Two provisioning sources share one UID | Overlapping provider ownership | Assign a single source of truth |
| Dashboards look alike but queries differ | Copies drifted over time | Use one dashboard with variables or reusable panels |
| Searching inside folder misses subfolders | Search scope is limited to current folder | Search from root Dashboards page |
| Tagged `maturity:stable` but panel broken | Tags do not verify quality automatically | Owner review process, query validation |
| Sensitive dataset exposed via title/URL | Metadata contains identifiers/PII | Minimize exposure and check actual permissions |

**Debugging order:** verify UID → title/tags → folder → inherited permissions → provisioning source → datasource access → actual query. Do not change everything at once; each change should have tests and rollback capability.

## 23. Pre- and Post-Reorganization Test Matrix

| ID | Scenario | PASS Result |
|---|---|---|
| G01 | Create valid folder | Folder in right place, clear name, no forbidden characters |
| G02 | Create subfolder | Tree does not exceed four levels |
| G03 | Assign dashboard to folder | Dashboard appears in target folder |
| G04 | Change title | UID unchanged, new title easy to understand |
| G05 | Filter owner tag | Returns team's exact dashboards |
| G06 | Filter two tags | Returns intersection of sets, not union |
| G07 | Long/non-standard tag | Checked for length and spelling before Save |
| G08 | Move dashboard | UID-based links re-tested |
| G09 | Viewer of target folder | Effective permissions are accurate |
| G10 | Editor of parent folder | Do not assume child can reduce permissions |
| G11 | Provisioned dashboard | Metadata survives deploy/reload |
| G12 | `foldersFromFilesStructure` | Filesystem tree matches and does not mix `folder`/`folderUid` |
| G13 | Duplicate dashboard | New copy has separate UID, does not overwrite original |
| G14 | Dashboard with service variable | Reused across at least two valid services |
| G15 | Dashboard links | Destination uses right UID, time range, and variables |
| G16 | Maturity deprecated | Has owner, reason, and replacement link |
| G17 | Datasource permission | Tags and folders do not bypass query permissions |
| G18 | Handover | Catalog has UID/title/folder/tags/owner and test results |

## 24. Hands-On Lab: Building a Reusable Dashboard Catalog

**Lab context:** A Grafana instance with at least a Prometheus datasource, optionally Loki and Tempo; lab data exists or is generated for checkout and payment. Learners have permission to create folders/dashboards in the practice environment. Do not modify production permissions without approval.

### Phase A — Design the Taxonomy

1. Record Grafana version, organization, and participating user groups.
2. Define top-level folders by team ownership: Checkout Team, Payments Team, Shared Operations.
3. Break down subfolders as needed: Service Monitoring, Incident Diagnostics.
4. Check that nesting depth does not exceed the limit and names contain no `_` or `%`.
5. Create a tag dictionary with at least four axes: team, intent, signal, maturity.
6. Choose the naming convention `Service | Scope | Intent`.
7. Record each dashboard's owner and purpose in an inventory table.

### Phase B — Create Folders and Permissions

8. Go to Dashboards → New folder and create three top-level folders or use available lab folders.
9. Create subfolders following your proposed classification.
10. Open Folder actions → Manage permissions.
11. Grant View to the appropriate on-call group, Edit to maintainers, and Admin to owners per lab policy.
12. Test a Viewer user/role: verify access to only permitted folders.
13. Test Editor permission inherited from parent: record actual access on the child folder.
14. Do not use tags to simulate blocked access.

### Phase C — Create Dashboards with Standard Metadata

15. Create dashboard `Checkout | Service | RED overview` and place it in the right folder.
16. Add Prometheus panels for request rate/error ratio/latency if data has sufficient labels.
17. Add `environment`, `cluster`, and `service` variables so the dashboard can be reused.
18. Set a meaningful, unique UID; record it in the inventory.
19. Add tags `team:checkout`, `intent:overview`, `signal:metrics`, `maturity:stable`.
20. Write a description including owner, datasource, scope, and limitations.
21. Create a logs or traces dashboard for triage if the lab has the corresponding datasource.
22. Set title/tags accurately reflecting the actual content of that dashboard.

### Phase D — Test Search and Reuse

23. Search by string `Checkout` and confirm the dashboard has a descriptive name.
24. Filter `team:checkout` and record the result list.
25. Add `intent:overview` to the filter and explain the AND operation.
26. Select service `checkout` then `payment` on a dashboard with a `service` variable; verify queries update without Save as.
27. Create a dashboard link from overview to logs/trace detail using target UID and preserving current time range/variables.
28. Click the link and verify permissions and queries at the destination.

### Phase E — Simulate Reorganization

29. Pick a draft dashboard and Move it to another lab folder.
30. Verify the UID remains unchanged, though permissions may differ due to the target folder.
31. Add tag `maturity:deprecated` to an unused duplicate dashboard and record the replacement link.
32. Do not permanently delete dashboards/folders just for the exercise; inspect the approval and backup process.

### Phase F — Provisioning (If Lab Environment Allows)

33. Export dashboard JSON using Grafana's feature.
34. Inspect title, UID, and tags in source code; do not alter schema arbitrarily.
35. Compare fixed-folder provider with `foldersFromFilesStructure: true`; choose one approach.
36. Use lab GitOps/provisioning to update metadata on a test dashboard.
37. Reload/deploy and verify tags, title, and UID remain intact.
38. Re-test Viewer permissions after deployment and record results.

### Phase G — Handover

39. Run matrix G01–G18; record PASS/FAIL/NOT APPLICABLE and evidence.
40. Create a catalog showing UID, title, folder, owner, tags, datasource, and source of truth.
41. Collect redacted links, screenshots without sensitive info, and remaining limitations.
42. Propose three improvements for the legacy catalog based on discoverability, duplicate reduction, and permissions.

### Acceptance Rubric

| Criterion | Reference Weight | Pass Condition |
|---|---:|---|
| Folder taxonomy | 20% | By owner, clear hierarchy, compliant name/depth limits |
| Tags vocabulary | 20% | Consistent, AND filtering works, not used as permissions |
| Naming/UID | 15% | Title has scope/intent, UID stable, no duplicates |
| Permissions | 15% | Tested inheritance and Viewer/Editor |
| Reuse/Navigation | 15% | One dashboard serves multiple services, links use right UID/state |
| Provisioning/Governance | 10% | Clear source of truth or documented NOT APPLICABLE |
| Evidence/Handover | 5% | Has catalog, test matrix, and noted gaps |

The weights are suggestions for lab self-evaluation, not built-in Grafana rules.

## 25. Sample Catalog Template for Dashboard Management

~~~text
Grafana organization: [org]
Grafana version: [version]
Reviewed at: [date/time]

Dashboard UID: [stable UID]
Title: [Service | Scope | Intent]
Folder path: [Team / Function]
Owner team: [team]
Contact/runbook: [non-secret link]
Tags: [team:..., intent:..., signal:..., maturity:...]
Datasource UIDs: [Prometheus / Loki / Tempo or other]
Variables: [environment, cluster, service, ...]
Audience: [on-call / SRE / dev / other]
Permissions: [Viewer / Editor / Admin scope]
Provisioning source: [UI / Git repository / provider / Terraform]
Related dashboard UIDs: [list]
Lifecycle state: [draft / stable / deprecated]
Replacement UID (if deprecated): [UID]
Last reviewed by: [owner]
Search test: [PASS/FAIL]
Link test: [PASS/FAIL]
Viewer access test: [PASS/FAIL]
Notes: [limitations and pending actions]
~~~

This is sample content that an organization can adopt into an internal catalog, not mandatory Grafana metadata. Do not enter passwords, tokens, or API keys into the catalog. If there is sensitive system information, store it in a location with appropriate permissions.

## 26. Self-Assessment Questions

1. Distinguish folder, dashboard tag, title, and UID.
2. Why does a dashboard belong to only one folder yet can have multiple tags?
3. When should folders be organized by team instead of by Metrics/Logs/Traces?
4. Why can dashboard tags not be used as a security boundary?
5. How do permissions on a parent folder affect child folders and dashboards?
6. Why cannot you expect a lower permission on a child folder to override a higher permission from a parent folder?
7. Which characters must not appear in a folder name according to current documentation?
8. Why should slashes be avoided in folders containing alert rules?
9. What is the maximum folder nesting depth according to current documentation?
10. How do dashboard tags differ from Prometheus labels?
11. What is the maximum character length of a tag according to current Grafana documentation?
12. Is selecting two tags in Dashboard search an AND or OR operation?
13. Why must tag spelling be standardized?
14. Distinguish `team`, `intent`, `signal`, and `maturity` tags.
15. Should a dashboard with a variable selecting both staging and production have the tag `env:prod`?
16. How does the `Service | Scope | Intent` naming structure help on-call responders make decisions?
17. Why should you not add “Copy 2” or “final-v3” to official dashboard titles?
18. When changing a title or folder, why should you keep the UID?
19. When using Save as to create an independent dashboard, why must you generate a new UID?
20. What are the distinct roles of dashboard links, library panels, and template variables in reuse?
21. Why might editing tags in the UI be overwritten by provisioning?
22. When is `foldersFromFilesStructure: true` used, and which two fields must be omitted on the provider?
23. Why should two provisioning providers not manage the same dashboard UID?
24. Which permissions should be tested after moving a dashboard to a new folder?
25. If searching inside a folder does not show a dashboard in a subfolder, what should you try?
26. Why does the `maturity:deprecated` tag not automatically delete a dashboard?
27. Which fields should be recorded in the catalog so a dashboard has a clear owner?
28. If a dashboard has no remaining owner and its datasource no longer exists, what safe step must be taken before deleting it?

## 27. Pre-Publication Checklist for the Dashboard Catalog

1. **Folders by ownership:** dashboards placed under the right team and security boundary.
2. **Valid folder names:** no `_` or `%`; avoid slashes if holding alerting resources.
3. **Appropriate depth:** within version limits and no pointless single-dashboard folders.
4. **Folder permissions:** checked View/Edit/Admin and inheritance from parent.
5. **Datasource security:** tags/titles/hidden variables do not replace RBAC/backend authorization.
6. **Dashboard title:** clear service/system, scope, and intent.
7. **Dashboard UID:** stable, unique; unchanged when only editing title/folder.
8. **Dashboard tags:** standard vocabulary, consistent spelling, reflects actual content.
9. **Tag search:** tested multi-tag combinations under AND logic.
10. **Complete metadata:** owner, description, scope, datasource, and limitations documented.
11. **Official designation:** on-call responders can distinguish stable, draft, and deprecated.
12. **No useless copies:** prefer variables and library panels where appropriate.
13. **Dashboard links:** verified UID, current variables, and time range.
14. **Provisioning source of truth:** title/tags/UID/folder managed in the right place.
15. **Folder provisioning:** do not mix fixed provider folder with `foldersFromFilesStructure`.
16. **Safe migration:** verified links, permissions, datasource, and backups before deletion.
17. **Practical search:** tested Browse, title search, and tag filters.
18. **Viewer test:** on-call role sees the right dashboards without unnecessary edit rights.
19. **Updated catalog:** UID, folder path, owner, tags, lifecycle, and source of truth.
20. **Handover with evidence:** G01–G18 results, remaining issues, and accountable owners.

**Remember:** Folders answer **who manages and where permissions apply**; dashboard tags answer **which content categories the dashboard belongs to**; title helps **recognize the right page in search**; UID helps **preserve identity and links** as content is maintained. Do not duplicate dashboards just for a different service or environment if variables can solve it and permissions allow. Good dashboard organization is the foundation for Prometheus, Loki, and Tempo dashboards to be found, reused, and trusted over the long term.

### Official References

- [Grafana — Manage dashboards, folders and folder naming restrictions](https://grafana.com/docs/grafana/latest/visualizations/dashboards/manage-dashboards/).
- [Grafana — Folder access control and permission inheritance](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/).
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Grafana — Dashboard tags and general dashboard settings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/).
- [Grafana — Search dashboards and filter by tags](https://grafana.com/docs/grafana/latest/visualizations/dashboards/search-dashboards/).
- [Grafana — Provision dashboards and folders from files](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Create dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Library panels](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-library-panels/).