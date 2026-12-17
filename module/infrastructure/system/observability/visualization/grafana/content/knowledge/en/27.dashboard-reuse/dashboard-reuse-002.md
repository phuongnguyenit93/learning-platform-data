# Using Stable UIDs for Links and Lifecycle Management

> **Chapter:** Dashboard Reuse  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Context:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning to analyze system incidents. This lesson focuses on long-term dashboard identity, links, and controlled change workflows.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the meaning of **dashboard UID** and distinguish it from numeric ID, title, URL slug, folder UID, datasource UID, panel ID, and library element UID.
2. Understand why UIDs keep links stable after renaming titles, moving folders, or updating dashboards.
3. Apply the rule **keep the UID for the same logical dashboard**, and **assign a new UID for an independent dashboard**.
4. Design an owner-backed UID convention that avoids collisions and does not depend on temporary names.
5. Create dashboard links and data links that preserve the right UID, variables, time range, and organization context.
6. Identify the impact of renaming variables, panel IDs, or datasource UIDs even when the dashboard UID does not change.
7. Manage UIDs in JSON export/import, the dashboard API, and file provisioning without using numeric IDs as cross-environment keys.
8. Reuse the same dashboard definition across lab, staging, and production while properly handling datasource/folder mappings.
9. Distinguish dashboard version, `schemaVersion`, Git revision, and UID.
10. Establish a workflow to create, review, release, modify, deprecate, and retire dashboards.
11. Test links across runbooks, alerts, dashboards, Grafana Explore, and related observability tools.
12. Complete a lab proving dashboard UID stability and that clones receive separate UIDs.

**Central question:** “Which link continues to lead to the right logical dashboard across multiple content edits, renames, or deployments, and what conditions can still break that link even when the UID does not change?”

## 2. Why Are UIDs the Foundation of Dashboard Reuse?

A Grafana dashboard is not accessed only from the Browse UI. An important dashboard is also referenced from:

- Incident response runbooks;
- Alert notifications, incident tickets, and postmortems;
- Wiki pages, technical documentation, and training systems;
- Other dashboards via dashboard links and data links;
- Operations portals and service catalog pages;
- Drill-down panels based on Prometheus metrics;
- Links to Explore Loki or Tempo;
- On-call team bookmarks;
- Scripts/APIs and provisioning pipelines;
- Post-release regression test suites.

Suppose a dashboard title changes from “Checkout Overview” to “Checkout — SLO & Dependencies”. If identity were recreated from the title, previously saved links could become invalid. UIDs identify the object independently of the title.

### 2.1. UID-Based URLs

A common dashboard URL has the form:

~~~text
https://grafana.example.com/d/checkout-overview/checkout-slo
                              |--------------| |----------|
                                   UID           URL slug
~~~

In this structure, the UID is the component identifying the dashboard. The slug mainly makes the URL human-readable and can change with the title.

### 2.2. UID Is Not Everything

Keeping the UID preserves identity, but **does not automatically guarantee**:

- Users still have access permissions after moving folders;
- Panels still use the right Prometheus/Loki/Tempo datasource;
- Variable names have not changed;
- Panel deep links still point to the old panel ID;
- Alerts or runbooks still pass the right time range;
- The dashboard still exists in the right organization;
- Queries do not suffer No data or permission denied;
- Old paths are redirected if the UID actually changed.

The UID is a vital prerequisite, but it must go hand in hand with content and link governance.

## 3. Distinguishing Identifiers in Grafana

| Identifier Type | Example | Purpose | Expected Stability |
|---|---|---|---|
| Dashboard UID | `checkout-overview` | Identifies the dashboard within an organization | Keep stable for the same logical dashboard |
| Numeric dashboard ID | `125` | Internal key in Grafana's database | Unstable across instances |
| Dashboard title | `Checkout — SLO` | Display name | May change |
| Dashboard URL slug | `checkout-slo` | Human-readable URL descriptor | May change when title changes |
| Folder UID | `team-checkout` | Identifies the folder | Managed separately from the dashboard |
| Datasource UID | `prometheus-prod` | Identifies Prometheus/Loki/Tempo datasource | Managed separately per environment |
| Panel ID | `7` | Identifies a panel inside a dashboard | May change when copied or rebuilt |
| Library element UID | `shared-request-rate` | Identifies a library element if present | Has an independent lifecycle |
| Organization context | `orgId=1` | Selects organization | Depends on deployment target |

Examples are illustrative; UIDs must follow the character set and length limits of the Grafana version in use.

### 3.1. Dashboard UID vs. Numeric ID

A dashboard with the same UID on two independent Grafana instances may receive different numeric IDs:

| Instance | UID | Numeric ID |
|---|---|---:|
| Grafana lab | `checkout-overview` | 24 |
| Grafana staging | `checkout-overview` | 86 |
| Grafana production | `checkout-overview` | 317 |

Do not use numeric IDs as cross-server reference identifiers. The UID is usually the appropriate choice for APIs and logical dashboard URLs.

### 3.2. Dashboard UID vs. Title

Titles can change to serve viewers. If it is still the dashboard monitoring Checkout SLO, keep the UID. If the dashboard turns into a completely different product—such as payment financial analytics—assign a different UID because the semantic contract has changed.

### 3.3. Folder UID and Datasource UID

The dashboard UID identifies the dashboard; the folder UID identifies its organizational location; the datasource UID identifies the query source. They may appear together in a deployment, but they do not replace one another.

After moving folders, the dashboard UID can remain the same, though Viewer permissions may change. After changing a datasource UID, the dashboard still opens, but queries may fail.

### 3.4. Panel ID

When opening a panel-specific link, the system may also require the panel ID. If the UID is stable but the panel was deleted or rebuilt with a different ID, deep links can break. Test panel IDs after major layout changes.

## 4. The Rule: “Same Logical Dashboard, Keep UID”

Use the UID as an **identity contract**, not a decorative string.

### 4.1. Changes That Usually Should Keep the UID

- Editing title/description/tags;
- Moving to another folder;
- Rearranging panels;
- Updating PromQL/LogQL/TraceQL;
- Changing units, legends, thresholds;
- Adding variables or transformations;
- Creating links from metrics to logs/traces;
- Optimizing query performance;
- Updating the dashboard via Git/provisioning;
- Upgrading the dashboard JSON version per supported schema.

If the operational question, audience, and logical service scope remain fundamentally unchanged, keeping the UID ensures runbooks and links keep working.

### 4.2. Changes That Should Receive a Different UID

- Saving an independent dashboard with Save as to coexist in parallel;
- Using an old layout to build a dashboard for another service with a separate lifecycle;
- Splitting an overview dashboard into an independent deep-dive dashboard;
- Creating an experimental copy in the same organization without overwriting the original;
- Changing the purpose so drastically that old links would send users to unrelated content;
- Creating a replacement requiring a planned transition where the old semantic contract cannot be preserved.

### 4.3. Identity Litmus Test

Before deciding to keep a UID, ask:

1. Will someone opening the old URL still expect the same kind of answer?
2. Are the primary scope and datasource meaning equivalent?
3. Does the new dashboard need to operate alongside the old dashboard?
4. Do the two dashboards have different owners or release cadences?
5. Are old alerts/runbooks still appropriate if they point to the new content?

If the answers are inconsistent, review the change at the contract level rather than changing UIDs arbitrarily.

## 5. Designing a Sustainable UID Convention

You can let Grafana auto-generate UIDs or use a team-chosen convention. What matters most is **assigning it once and persisting it**.

### 5.1. Illustrative UIDs

~~~text
checkout-overview
checkout-dependencies
payment-slo
platform-db-connections
platform-kafka-health
oncall-service-health
~~~

A good convention typically is:

- Short, easy to look up, and stable;
- Tied to the domain or logical purpose;
- Free of personal names;
- Free of embedded dates, tickets, or deploy versions;
- Free of environment-varying values when the same dashboard is promoted;
- Backed by a catalog to check for UID collisions;
- Compliant with Grafana's supported character set and length.

### 5.2. Do Not Auto-Generate UIDs from Title on Every Deploy

For example, if a pipeline derives the UID from the title “Checkout Overview”, then renaming the title to “Checkout Reliability” could generate a new UID. This is a common design mistake.

You can use the title to suggest a UID **the first time**, but after that you must pin the UID in the source of truth. When the title changes, do not create a new UID.

### 5.3. Environment-Specific UIDs: When Needed?

If lab and production are two separate Grafana instances or organizations deploying the same logical dashboard, you can keep the same UID `checkout-overview`.

If lab and production are two different dashboards **in the same organization**, you must assign different UIDs to avoid collision, or design a single dashboard with appropriate `environment` variables.

### 5.4. UIDs Do Not Have to Be Predictable

A randomly generated UID can still be durable if stored in JSON/Git/catalog and never regenerated. Meaningful UIDs make URLs easier for operators to read, though collisions must be checked.

## 6. Dashboard URL: UID, Slug, Org, and Time Range

Example:

~~~text
https://grafana.example.com/d/checkout-overview/checkout-slo?orgId=1&from=now-6h&to=now
                             ^ UID             ^ slug
~~~

Components to understand:

- Host/base URL: right Grafana instance;
- Dashboard UID: right logical dashboard;
- Slug: human-readable, subject to change;
- Organization: right access scope;
- Time range: matches the incident window;
- Variables: matches service, region, cluster, or environment;
- Panel-specific context: if linking to a specific panel.

### 6.1. Renaming Title May Change Slug

Do not treat the slug as an identifier. In many cases, Grafana resolves URLs by UID and generates a canonical slug, but do not assume reverse proxies, custom rewrites, or every version behave identically.

After a rename, prefer obtaining the new URL via Share/Copy link, then verify both old and new links using an actual role.

### 6.2. Use the Link Builder Instead of Hand-Concatenating Strings

Grafana may change URL parameters, Explore structures, or variable encoding across versions. When the UI option is available:

1. Open the dashboard/panel;
2. Choose Share/Copy link or the Data link editor;
3. Enable options to preserve time range and variables if needed;
4. Copy the UI-generated URL;
5. Open it as a Viewer;
6. Verify the target UID, scope, and data.

### 6.3. Do Not Confuse a Working URL with Valid Data

A link might return a dashboard page whose panels show No data. You must check datasource UID, query labels, role, organization, and freshness. Evaluating link stability requires both **navigation** and **semantic correctness**.

## 7. Dashboard Links Between Dashboards

Example of a dashboard suite:

~~~mermaid
flowchart TD
    A["Checkout overview (checkout-overview)"] --> B["Dependency health (checkout-dependencies)"]
    A --> C["Error details (checkout-errors)"]
    A --> D["Database pools (platform-db-connections)"]
    B --> E["Explore Loki/Tempo"]
    C --> E
    D --> E
~~~

Each dashboard used as a target needs an independent UID. Links should preserve variables that are meaningful on both sides.

### 7.1. Preserving Investigation Context

An on-call responder currently has selected:

~~~text
service     = checkout
environment = prod
region      = ap-southeast-1
time range  = 09:00–10:00 UTC
~~~

When opening `checkout-dependencies`, the link should keep at least `service`, `environment`, `region`, and time range if the destination has these dimensions. If the destination lacks `region`, note explicitly that the scope will broaden.

### 7.2. Variable Query Parameters

In common dashboard URL formats, variables can be passed using query parameters starting with `var-`.

~~~text
.../d/checkout-dependencies/dependencies?var-service=checkout&var-region=ap-southeast-1
~~~

This illustrates part of a URL. Multi-value/All, encoding, time range, and organization must be tested using Grafana's link builder.

### 7.3. Variable Names Are Also Part of the Contract

If the destination dashboard renames a variable from `service` to `app`, URLs containing `var-service` may no longer take effect. The UID is still correct, yet the dashboard displays all services instead of `checkout`.

When renaming a variable:

- Find consumers using `var-service`;
- Update links/templating accordingly;
- Test single, multi, and All;
- Verify the target query does not inadvertently widen scope.

## 8. Panel Deep Links and Links in Tables

A data link from a Table row typically needs both the dashboard UID and field values, such as `service`, `route`, `region`.

### 8.1. Deep Linking into a Panel

Some links to a panel use query parameters containing the panel ID. The dashboard UID only ensures finding the right dashboard; the panel ID must still match the right panel.

When you:

- Delete and recreate a panel;
- Copy/paste panels;
- Rebuild dashboard JSON;
- Change dashboard layout;

verify the target panel ID and all referencing links.

### 8.2. Table Links Must Pull the Right Group Key

Suppose a Prometheus table has the columns:

~~~text
service | region | error_ratio
checkout | ap-southeast-1 | 0.034
payment  | eu-west-1     | 0.008
~~~

The data link on the `checkout` row must pass the `service` and `region` of the **clicked row**, not pull global variables with different values.

If the Table uses transformations like Join by field or Organize fields, verify that required labels remain intact to build the link.

### 8.3. Links Do Not Replace Permission Checks

A Viewer may read the source dashboard yet lack permission to open the target dashboard's folder or the Loki datasource. A link does not automatically grant permissions.

## 9. UIDs and Metrics → Logs → Traces Correlation

Dashboard identity is the outer shell of an investigation journey. Datasource and telemetry identity are the inner core.

### 9.1. Prometheus Metrics

A panel may query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

A data link from the `checkout` series to a detail dashboard needs the target dashboard UID, `service` scope, and time range. Do not let it route to an outdated dashboard after deployment.

### 9.2. Loki Logs

Example LogQL:

~~~logql
{service_name="checkout", env="prod"} | json | level="error"
~~~

From a metrics dashboard to Loki Explore, in addition to the link destination, you need to map `service` to `service_name` if schemas differ. The datasource UID must be valid in the organization/environment.

### 9.3. Tempo Traces

Example TraceQL:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Links to Tempo must preserve service/time range or trace ID if an exemplar/derived field exists. Correlation by service/time alone does not prove the same request.

### 9.4. Multi-Layer Identifier Table

| Link | Identifier to Preserve | Other Dependencies |
|---|---|---|
| Alert → Grafana dashboard | Dashboard UID | Host, org, permissions, time range |
| Dashboard → dashboard | Target dashboard UID | Variables, folder permissions |
| Dashboard → panel | Dashboard UID + panel ID | Panel still serves right purpose |
| Dashboard → Explore | Datasource UID/context | Query, schema, tenant |
| Loki log → Tempo trace | Trace ID + Tempo datasource | Sampling, retention, trace context |
| Dashboard → runbook | Document URL/ID | Document path and read permissions |

Do not use a dashboard UID to substitute for a datasource UID or trace ID.

## 10. JSON Export/Import: Keep UID, Do Not Keep Numeric ID

When moving a dashboard definition via Git or across environments, the `uid` field must be managed.

### 10.1. Condensed JSON Example

~~~json
{
  "id": null,
  "uid": "checkout-overview",
  "title": "Checkout - Service Overview",
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "panels": [],
  "templating": {"list": []}
}
~~~

This is an **illustrative snippet**, not a complete dashboard. An export from a real Grafana version may require `schemaVersion` and many other fields. Do not copy this snippet as a production payload.

### 10.2. Rules for Importing the Same Logical Dashboard

- Keep `uid` when updating the same dashboard;
- Do not rely on numeric `id` across instances;
- Check dashboard schema/version;
- Check folder and datasource UIDs;
- Check variables and data links;
- Check whether the UID is already owned by another dashboard;
- Read back after import;
- Run regression tests.

### 10.3. Importing an Independent Clone

If creating a new dashboard based on original JSON, assign a new UID. Keeping the old UID in the same organization may trigger a conflict or require overwrite.

Do not enable overwrite just to “make the import work”; first verify that the existing UID genuinely belongs to the same logical dashboard and you have permission to modify it.

### 10.4. Export Is Not Automatically the Source of Truth

An arbitrary export file can be valuable for recovery, but it does not replace Git/provisioning policy. If the team uses dashboards-as-code, the authoritative source must be defined so the UI and files do not contend over writes.

## 11. Dashboard API and UIDs

Grafana versions may expose multiple API surfaces, including the traditional dashboard API and newer resource-style APIs. The samples below illustrate the traditional API only; check the documentation for your specific Grafana version before automating.

### 11.1. Lookup by UID

~~~http
GET /api/dashboards/uid/checkout-overview
Authorization: Bearer <TOKEN>
~~~

The UID endpoint checks whether the dashboard exists, what its title is, and whether its metadata matches. The token in the example is a placeholder; never store secrets in Git or reports.

### 11.2. Create/Update via Traditional API

Commonly used endpoint example:

~~~http
POST /api/dashboards/db
Authorization: Bearer <TOKEN>
Content-Type: application/json
~~~

Condensed payload:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-overview",
    "title": "Checkout - Service Overview",
    "panels": []
  },
  "folderUid": "team-checkout",
  "overwrite": false,
  "message": "Register checkout dashboard"
}
~~~

This payload is not a complete dashboard definition for all versions. Use `schemaVersion`, `revision`, and fields required by the current API.

### 11.3. Before Updating a Dashboard

1. Look up the existing UID;
2. Check owner/source of truth;
3. Check revision/version to avoid concurrent overwrites;
4. Verify the payload updates the right logical dashboard;
5. Verify `folderUid`, datasource mapping, and permissions;
6. Enable `overwrite` only when policy allows and impact is understood;
7. Read back the dashboard after updating;
8. Run navigation smoke tests.

### 11.4. Idempotency Must Be Verified

Using the same UID helps the pipeline identify the object, but does not by itself guarantee identical repeated runs if:

- Two workers write the dashboard concurrently;
- The payload changes UID, folder, or datasource;
- Provisioning overwrites UI edits;
- API versions differ;
- Version conflicts occur;
- Variables/schema migrations are incompatible.

Try deploying the same revision twice in lab and verify no duplicate dashboards are created and content does not drift.

## 12. File Provisioning and UIDs

File-based dashboard provisioning typically involves:

- Provider configuration;
- Dashboard JSON definitions;
- Folder/org placement;
- Separate datasource provisioning;
- Git/change management.

### 12.1. Provider Example

~~~yaml
apiVersion: 1
providers:
  - name: checkout-dashboards
    orgId: 1
    folderUid: team-checkout
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/checkout
~~~

The example is a conceptual configuration. Verify the provider schema, folder existence, path mount, and behavior of the deployed version; do not copy directly into production without verification.

### 12.2. UID in Provisioned Dashboard JSON

When the file changes panels/queries while keeping the UID unchanged, Grafana can sync updates to the same logical dashboard per the provider mechanism. If a pipeline generates a new UID every time, it risks spawning a different object while old links no longer lead to the new content.

### 12.3. UI Edits Can Be Overwritten

When provisioning manages a dashboard, some configurations block direct UI edits or overwrite them on the next sync. The team should have one source of truth and a PR/review process.

Do not change the UID in the UI to avoid conflicting with provisioning; that only masks an ownership failure.

### 12.4. Be Careful When Deleting Files

Depending on provider settings, deleting a dashboard JSON from a watched folder may delete the dashboard on sync. Before deleting:

1. Check which UIDs are affected;
2. Audit consumers of those UIDs;
3. Verify `disableDeletion` and actual behavior;
4. Have a backup/source revision;
5. Have a migrate/deprecate plan;
6. Test in lab first.

## 13. Promoting Across Lab, Staging, and Production

### 13.1. Same Logical Dashboard, Same UID

If each environment has its own Grafana instance:

~~~text
lab.grafana.example.com/d/checkout-overview/...
staging.grafana.example.com/d/checkout-overview/...
grafana.example.com/d/checkout-overview/...
~~~

The same UID represents the same logical dashboard. Hosts and credentials/organization contexts differ.

### 13.2. Datasource UIDs May Differ

| Reference | Lab | Production |
|---|---|---|
| Dashboard UID | `checkout-overview` | `checkout-overview` |
| Prometheus datasource | `prom-lab` | `prom-prod` |
| Loki datasource | `loki-lab` | `loki-prod` |
| Tempo datasource | `tempo-lab` | `tempo-prod` |
| Folder UID | `lab-apps` | `checkout-team` |

Do not assume keeping the dashboard UID is enough to automatically select the right datasource. You can use datasource variables, provisioning mappings, or environment-specific configurations, depending on deployment policy.

### 13.3. Different Folders and Roles

Lab may grant developers Edit, while production grants only Viewer. After promotion, verify folder placement and role-based access permissions.

### 13.4. Within the Same Grafana Organization, Never Duplicate UIDs for Two Objects

If staging and production dashboards coexist in the same organization, they need different UIDs—or a single dashboard using an `environment` variable and proper datasource mapping. Do not rely on different folders to allow two dashboards with the same UID in one organization.

### 13.5. Different Configurations Do Not Mean Different Identity

Different environments, datasource UIDs, folders, refresh rates, or default time ranges do not necessarily require different logical dashboard UIDs when deployed to separate instances. Document the identity design clearly.

## 14. Clones and Dashboard Reuse

There are two distinct forms of reuse:

- **Reuse definition:** one dashboard code/template deployed to multiple places with the same logical purpose.
- **Clone independent:** a separate dashboard reusing an initial layout/query but having its own owner and lifecycle.

### 14.1. Experimental Clone

When using Save as for a lab copy:

- Assign a new UID so you do not overwrite the source;
- Give it a title indicating it is experimental;
- Do not migrate production alerts to the clone;
- Keep permissions restricted;
- Set a review/deletion deadline;
- Do not duplicate secrets or sensitive URLs.

### 14.2. Cloning for Another Service

For example, using the `checkout` dashboard as a template for `payment`:

| Field | Checkout | Payment |
|---|---|---|
| UID | `checkout-overview` | `payment-overview` |
| Main service | `checkout` | `payment` |
| Owner | Checkout team | Payment team |
| Runbook | Checkout incident | Payment incident |
| Lifecycle | Independent | Independent |

An identical layout does not make two dashboards the same object.

### 14.3. Using Variables to Reduce Dashboard Sprawl

If all services share the same metric schema and the same operational questions, a `service-health` dashboard with a `service` variable may be better than one copied dashboard per service.

However, services with different domain-specific dependencies, permissions, and runbooks may need separate dashboards. Reuse should save maintenance effort without sacrificing semantics.

## 15. Library Panels Have Their Own UIDs

Some Grafana versions support reusable library panels/elements across multiple dashboards. These are objects with their own independent identity.

### 15.1. Two Lifecycles

- Dashboard UID: identifies the dashboard page and links into the page;
- Library element UID: identifies the shared panel/element.

Changing a shared panel can affect multiple dashboards, yet does not necessarily change dashboard UIDs.

### 15.2. Shared Panel Contract

If the same RPS library panel is used across multiple services, you need:

- Compatible metric names and labels;
- Correct datasource selection;
- Supported variable names;
- Owner and list of consumers;
- Testing when editing the shared panel;
- Controlled edit permissions.

Do not merge dashboards under the same UID just because they share a library panel.

## 16. A UID Is Not a Version

| Concept | Role |
|---|---|
| Dashboard UID | Logical dashboard identity |
| Grafana dashboard version/revision | Content version stored on the server |
| JSON `schemaVersion` | Version of the dashboard JSON structure |
| Git commit/tag | Source history and rollback point |
| Application release version | Version of the monitored software |
| Datasource/backend version | May affect queries or plugins |

Do not change the UID every time the dashboard version increments. The UID must remain stable across revisions.

### 16.1. Change Request

Every significant change should record:

- Dashboard UID and owner;
- What changed;
- Which panels/queries/variables are affected;
- Which data links/dashboard links are affected;
- Permission/folder/datasource mappings;
- Smoke test results;
- Rollback plan.

### 16.2. Protecting Against Concurrent Writes

If UI editors and Git provisioning modify the dashboard concurrently, changes may be overwritten. If API automation runs in parallel, conflicts or stale revisions may occur.

Prefer a single source of truth, reviews, and controlled deployments. Do not treat `overwrite=true` as a collaboration mechanism.

## 17. Dashboard Lifecycle Management

~~~mermaid
flowchart TD
    A["Design scope and owner"] --> B["Register stable UID"]
    B --> C["Create from source of truth"]
    C --> D["Deploy and smoke test"]
    D --> E["Active: alerts, links, runbooks"]
    E --> F{"Need to change?"}
    F -->|Same logical dashboard| G["Update content and keep UID"]
    G --> D
    F -->|Independent dashboard| H["Register new UID"]
    H --> C
    E --> I["Deprecate and migrate consumers"]
    I --> J["Retire after audit and backup"]
~~~

### 17.1. Design

Define audience, service scope, owner, decisions, and datasources. Do not assign multiple UIDs to the same board just because different groups give it different titles.

### 17.2. Register

Assign the UID once, check for collisions, and save it in a catalog or source of truth. Do not regenerate it on every deploy.

### 17.3. Deploy

Import/provision/update in a controlled manner, checking UID, folder, datasource, and queries.

### 17.4. Operate

Monitor links/usage, Viewer permissions, query failures, and consumers in runbooks/alerts. Have an accountable owner when links break.

### 17.5. Modify

Keep the UID for the same logical dashboard; increment the revision while testing variables, panels, and links.

### 17.6. Deprecate

Announce the replacement dashboard and migration plan. If replacing the UID, update all consumers and provide a transition period.

### 17.7. Retire

Delete only after auditing references, taking backups, and obtaining owner approval. Do not assume Grafana automatically creates redirects from an old UID to a new one.

## 18. Migration and Deprecation When a UID Must Change

There can be valid reasons to move from an old UID to a new UID:

~~~text
OLD: checkout-v1
NEW: checkout-service-health
~~~

### 18.1. Finding All Consumers

Do not look only for links inside dashboards. Check:

- Alert messages/annotations;
- Incident response runbooks;
- Wikis/portals;
- Dashboard links and panel data links;
- Deployment automation;
- Support tickets/templates;
- Postmortems and automated reports;
- Discoverable internal bookmarks;
- Training materials.

### 18.2. Do Not Rely on Default Redirects

There is no guarantee that every Grafana version or proxy redirects old UID → new UID. You can implement custom redirects or keep the old dashboard with a notice banner if supported, but it must be documented and tested.

### 18.3. Migration Checklist

1. Register the new UID;
2. Document why the old UID could not be kept;
3. Keep backups of both dashboards;
4. Verify queries/variables/permissions at the destination;
5. Update alerts, runbooks, and dashboard links;
6. Test as a Viewer;
7. Mark the old dashboard as deprecated;
8. Monitor link/404 errors and user feedback;
9. Confirm no critical consumers remain;
10. Retire according to change management.

### 18.4. Silent Failures Even When the UID Is Unchanged

A dashboard can keep its UID yet break its contract due to:

- Renaming variable `service` to `app`;
- Deleting a deep-linked panel;
- Changing the datasource UID;
- Moving folders and losing permissions;
- Changing query labels resulting in No data;
- Switching organizations;
- Changing purpose without notice.

Therefore, semantic regression tests are needed, not just string-matching the UID.

## 19. Security, Folder Permissions, and Organization Scope

### 19.1. A UID Is Not a Password

UIDs routinely appear in URLs. Do not rely on UID unpredictability as a security mechanism. Access must be enforced by authentication, RBAC, folder/dashboard permissions, datasource permissions, and tenant authorization.

### 19.2. Test with the Right Role

An Admin being able to open a dashboard does not mean a Viewer can open it. After a folder move or datasource mapping, verify:

- Viewer/on-call opens the dashboard;
- Panels display permitted data;
- Drill-downs to Loki/Tempo hit only the right tenant;
- No out-of-scope access is granted;
- Access denied is distinguished from 404/No data.

### 19.3. Do Not Put Secrets in URLs

Variables appear in query strings or access logs. Do not pass API keys, bearer tokens, passwords, connection strings, or sensitive PII via dashboard links.

### 19.4. Org Context

A dashboard UID is resolved within an organization/context scope. The same UID in different organizations does not mean shared data, permissions, or content. Links must target the right host/org and must not assume `orgId` stays identical across instances.

## 20. Pre- and Post-Release Link Testing

A minimal regression test suite:

| Test | Change | What to Verify |
|---|---|---|
| U-01 | Rename title | UID stays unchanged, link opens the right dashboard |
| U-02 | Move folder | UID stays unchanged, Viewer permissions are correct |
| U-03 | Add/edit panels | Links and queries remain accurate |
| U-04 | Rebuild panel | Panel ID deep links do not break |
| U-05 | Rename variable | Link parameters are updated |
| U-06 | Import update | Same UID, right logical dashboard |
| U-07 | Clone independent | New UID, original dashboard not overwritten |
| U-08 | Redeploy same revision | No duplicate generated |
| U-09 | Promote lab → prod | Datasource mapping right, logical UID kept |
| U-10 | Organization migration | Host/org/permissions verified |
| U-11 | Datasource change | Queries and Explore links work |
| U-12 | Decommission old dashboard | Consumers migrated |
| U-13 | Viewer access | Does not require Admin |
| U-14 | Query No data | Not mistaken for a URL error |
| U-15 | Rollback | UID and scope restored accurately |

### 20.1. Three Different PASS Levels

- **Navigation PASS:** URL opens the right dashboard UID.
- **Context PASS:** filters, time range, organization, and panel target are right.
- **Data PASS:** panels execute against the right datasource/query without masking errors.

A page returning HTTP 200 verifies only part of the path; it does not prove data quality.

### 20.2. Verifying Links from Alerts

Alerts sending dashboard/panel links usually need to preserve the time range around the incident. After updating a dashboard, trigger a test alert click or inspect the recorded link to verify UID, panel ID, and scope. Alerts can continue firing even while their links are broken.

## 21. Lab Exercise: Proving UID Stability

### 21.1. Prerequisites

- A Grafana lab with permissions to create/edit dashboards;
- Prometheus or an authorized test datasource;
- Loki/Tempo if testing cross-signal links;
- A Viewer account for permission checks;
- Lab source of truth if Git/provisioning is available.

Do not attempt to delete or rename production dashboards. If API/provisioning permissions are missing, record `BLOCKED` and perform the permitted UI steps.

### 21.2. Step A — Create a Lab Dashboard

Create “Checkout Overview Lab” with one simple panel and `service`/`environment` variables if available. Record:

- Actual UID;
- Numeric ID if shown by UI/API;
- Title;
- Folder;
- Org context;
- Datasource UID;
- Copy link URL.

Do not reuse a production dashboard UID within the same organization.

### 21.3. Step B — Rename Title

1. Save the initial URL.
2. Rename the title to “Checkout — SLO and Dependencies Lab”.
3. Save.
4. Inspect the UID after saving.
5. Open both the old URL and the new URL as a Viewer.
6. Record the slug difference and actual behavior.

**PASS:** UID does not change and both links lead to the same logical dashboard.

### 21.4. Step C — Move Folder

1. Move the dashboard to another lab folder.
2. Record before/after folder UIDs.
3. Verify the dashboard UID stays unchanged.
4. Reopen using the old bookmark.
5. Test with the Viewer role.
6. Record any permission changes.

**PASS:** the dashboard remains the same object and permissions are controlled.

### 21.5. Step D — Independent Clone

1. Use Save as or duplicate.
2. Create “Checkout Dependency Lab”.
3. Verify the clone receives a different UID.
4. Edit a panel on the clone.
5. Verify the original dashboard is unchanged.
6. Create a dashboard link from source to clone.

**PASS:** source dashboard is not overwritten; the two links point to two distinct objects.

### 21.6. Step E — Forwarding Variables and Time Range

Create a dashboard link from checkout overview to dependency lab. Select service `checkout` and environment `lab` with a fixed time range.

Verify:

- Target dashboard UID;
- Variable values;
- Time range;
- URL encoding;
- No data state if datasource lacks metrics;
- Viewer access.

Do not mark PASS solely because the target URL loads.

### 21.7. Step F — Export JSON

Export the dashboard via the available UI. Inspect `id`, `uid`, `title`, `panels`, `templating`, and datasource references.

Note that numeric ID must not be treated as cross-environment identity. The UID must be preserved when this is an updated version of the same dashboard.

### 21.8. Step G — Safe Import/Update

In the lab or an authorized organization:

1. Check whether the target UID already exists;
2. If updating the same dashboard, verify the owner;
3. If creating a new clone, use a different UID;
4. Do not enable overwrite arbitrarily;
5. Import;
6. Verify UID, folder, and datasources;
7. Re-click saved links.

### 21.9. Step H — API Readback If Authorized

Use the UID API of your actual Grafana version. Compare UID, title, folder metadata, and revision. Do not include real API tokens in screenshots or reports.

### 21.10. Step I — Regression

Execute U-01 through U-15 from Section 20 for applicable lab cases. Record PASS, FAIL, BLOCKED, or NOT APPLICABLE along with evidence.

### 21.11. Report Template

| Field | Value |
|---|---|
| Grafana version | Actual version |
| Organization | Lab context |
| Source UID | Saved UID |
| Clone UID | Different UID |
| Folder before/after | Name and UID |
| Datasource UID | Actual |
| URL before rename | Copied link |
| URL after rename | Copied link |
| Variable/time test | PASS/FAIL |
| Viewer test | PASS/FAIL |
| Import conflict | Yes/No and resolution |
| Source revision | Git/revision if any |
| Conclusion | Does the UID contract still hold? |

## 22. Case Study: Runbook Opens Old Dashboard After Deployment

### 22.1. Symptom

The SRE team opens the Checkout incident runbook. The link to the old dashboard is no longer updated, while Grafana has a new dashboard with a similar title and accurate data.

Investigation reveals that the provisioning pipeline generated a new UID because the dashboard name changed. The runbook still references the old UID.

### 22.2. Two Cases to Distinguish

- **Same logical dashboard:** the UID changed unintentionally; this is an identity management bug.
- **Independent/replacement dashboard:** the new UID may be intentional, but the runbook has not been migrated yet.

Do not delete the old dashboard or overwrite the new dashboard before determining which case applies.

### 22.3. Investigation Procedure

1. Record the UID in the runbook link.
2. Record the new dashboard's UID.
3. Compare title, owner, scope, panels, and variables.
4. Inspect the UID in the source of truth/provisioning of the recently deployed change.
5. Check whether the UID is auto-generated from the title.
6. List alerts, links, and runbooks referencing the old UID.
7. Check folder permissions and datasource UIDs.
8. Confirm with the owner whether the logical dashboard should keep the UID or migrate to the new UID.

### 22.4. Remediation if Same Logical Dashboard

- Preserve content and back up versions;
- Restore the canonical UID in the source of truth;
- Deploy the update to the right object per workflow;
- Do not use overwrite before reconciling ownership;
- Test the runbook link as a Viewer;
- Clean up duplicates after confirmation;
- Add a test preventing unintended new UID generation.

### 22.5. Remediation if Independent Replacement Dashboard

- Keep the new UID;
- Mark the old dashboard deprecated;
- Update runbooks, alerts, and dashboard links;
- Test context/time range/permissions;
- Monitor consumers;
- Retire with approval and rollback plan.

### 22.6. Lesson Learned

A technically successful deployment pipeline can still cause an operational incident when it breaks the UID contract. Dashboard management needs a UID catalog and regression tests just like API contracts.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using numeric ID in cross-instance automation | Points to wrong object after import | Use UID |
| Changing UID on every title change | Breaks runbook links | Pin UID |
| Generating UID from slug on every deploy | Rename creates a new dashboard | Assign UID once |
| Cloning while keeping original UID in same org | Conflict or overwrite | Assign a new UID |
| Unconditional overwrite on import conflict | Overwrites another object's content | Review ownership |
| Assuming UIDs are globally unique across systems | Confuses org/instance | Document scope and host |
| Moving folder and testing only as Admin | Viewers get access denied | Test real roles |
| Renaming variable and forgetting data links | Drill-down loses filters | Audit URL parameters |
| Changing panel ID and forgetting deep links | Opens wrong panel | Check panel links |
| Keeping UID while changing dashboard purpose | Link works but semantics are wrong | Assign new UID for different logical object |
| UI and provisioning both writing | Changes get overwritten | Single source of truth |
| Copying lab datasource UID to prod | No data or wrong tenant | Map per environment |
| Hardcoding Grafana URL | Broken proxy/base path after migration | Use link builder and config |
| Treating UID as a secret | Lacks RBAC | Enforce real permissions |
| Deleting old dashboard immediately | 404s in runbooks/alerts | Deprecation and audit |
| Testing only HTTP 200 | Broken panels or No data | Data/context smoke tests |
| No owner | Broken links go unclaimed | Register ownership |
| No rollback | Hard to recover after bad import | Git revisions and backups |

## 24. Self-Assessment Exercises

### Exercise A — Identifying Identifiers

A dashboard has UID `checkout-overview`, numeric ID `31`, title “Checkout SLO”, folder UID `team-payments`, and datasource UID `prom-prod`. Which value is used for long-term dashboard links? Which values are managed independently?

### Exercise B — Renaming Title

The team renames the title while keeping the purpose. Should the UID change? Name three types of links that must be tested.

### Exercise C — Cloning

Checkout and Payment want independent dashboards based on the same template. Can they share the same UID in one Grafana organization? Propose a strategy.

### Exercise D — Two Environments

Lab and production are two independent Grafana instances. Should the same dashboard UID be used? How should datasource UIDs be handled?

### Exercise E — Same Organization

Two lab/prod dashboards need to coexist in the same organization. Name two solutions to avoid UID collisions.

### Exercise F — Panel Deep Link

The dashboard UID did not change, but panel ID 7 was replaced by ID 14. Why might the old panel link break? Where must it be fixed?

### Exercise G — Variable Migration

The old link passes `var-service=checkout`, and the new dashboard renamed the variable to `app`. Users see all services. Design a regression test and remediation plan.

### Exercise H — Import Conflict

The import API reports that the UID already exists. Why should you not immediately set `overwrite=true`? What must be proved first?

### Exercise I — Provisioning

A dashboard was edited in the UI, but the next day it reverted to the previous version. Explain source of truth and the right way to edit.

### Exercise J — Permissions

After moving folders, the UID stays unchanged, yet Viewers cannot open it. Is this a UID error? Which permissions should be checked?

### Exercise K — Cross-Signal

The UID is stable, yet links to Loki/Tempo show No data. Name five possibilities: datasource UID, label mapping, time range, retention, tenant, instrumentation, or role.

### Exercise L — Deprecation

An old UID appears in three runbooks and two alert messages. Write a checklist before deleting it.

### Exercise M — Incident

A new dashboard has the same title but a different UID. Distinguish the case of the same logical dashboard from an independent replacement dashboard, then write the remediation plan for each.

## 25. Pre-Release Acceptance Checklist

- [ ] Dashboard has a clear logical purpose, owner, and scope.
- [ ] UID is assigned once and stored in the source of truth.
- [ ] UID stays stable when only title, folder, or content changes.
- [ ] Independent clones have separate UIDs.
- [ ] Numeric ID is never used as a cross-instance key.
- [ ] Standard URL is verified via Share/Copy link.
- [ ] Slug is not treated as identity.
- [ ] Dashboard links/data links point to the right target UID.
- [ ] Panel IDs are verified when layout changes.
- [ ] Variables and URL parameters preserve the right scope.
- [ ] Time range and timezone fit the incident context.
- [ ] Host/Grafana organization context is correct.
- [ ] Datasource UIDs are mapped per environment.
- [ ] Folder UID and permissions are verified.
- [ ] Viewer/on-call can open the dashboard and authorized data.
- [ ] Prometheus/Loki/Tempo links work against the actual schema.
- [ ] Import/export preserves UID and does not pin numeric ID.
- [ ] API/provisioning enforces version/conflict/overwrite controls.
- [ ] JSON is managed via a source of truth.
- [ ] Provider folder/path/settings are tested.
- [ ] UI edits are not unexpectedly overwritten.
- [ ] Redeploying the same revision does not spawn duplicates.
- [ ] No secrets or PII in URLs.
- [ ] Regression tests cover rename, move, import, and clone.
- [ ] Consumer list exists: runbooks, alerts, dashboards, portals.
- [ ] Deprecation/replacement plan exists if changing UID.
- [ ] Backups and rollback are in place.
- [ ] No data, 404, and permission denied are distinguished.
- [ ] Tested with the actual Viewer/tenant role.

## 26. Key Takeaways

**A dashboard UID is the long-term identity contract of a logical dashboard.** Title and URL slug may change; numeric database IDs may differ across instances; folder UID, datasource UID, panel ID, and library element UID each have their own lifecycles. When a dashboard continues answering the same set of operational questions, keep the UID across layout edits, queries, titles, folders, and deployments. When creating an independent dashboard, assign a different UID.

Sustainable reuse requires more than a working URL: a source of truth, controlled export/import/provisioning, datasource mapping, variables, deep links, permissions, smoke tests, and a deprecation plan before deletion. **A stable UID is only truly useful when it continues leading to the right content, the right data, and the right authorized users.**