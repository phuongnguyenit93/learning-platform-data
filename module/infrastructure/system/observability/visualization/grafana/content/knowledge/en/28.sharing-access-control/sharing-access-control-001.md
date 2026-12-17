# Choosing an Internal Sharing Method by Audience and Purpose

## Lesson Objectives

A Grafana dashboard for `checkout-api` includes request rate, error ratio, and p95 latency from Prometheus; error logs from Loki; and trace links to Tempo. During an incident, the on-call engineer wants to immediately send a link so colleagues open the exact right environment and time range. A team lead wants a summary page with minimal sensitive details, while the postmortem author needs fixed evidence of the past incident. Using the same sharing method for all three needs can cause misunderstandings, missing access permissions, or data exposure.

**Choosing an internal sharing method** is not simply clicking the Share button. You must choose **audience, purpose, level of detail, timing, access permissions, and sensitivity level**. A direct link can preserve time context and dashboard variables, but usually **does not grant new permissions**; an exported image or file can be viewed outside Grafana, but is no longer bound by Grafana access controls; a snapshot can contain concrete data and requires careful review of where it is stored and its access scope.

This lesson belongs to the **Sharing and Access Control** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; working with Explore, panels, variables, transformations, signal linking, access control, and provisioning to analyze system incidents.

### After this lesson, you will be able to

1. Classify internal audiences: on-call/SRE, service team, dependent team, management, incident reviewers, and employees without access yet.
2. Match sharing purposes to the appropriate format: dashboard link, panel link, Explore/trace link, image/export file, or scheduled report if supported by the edition/plan.
3. Explain why sending a link **does not mean** the recipient has permission to read the dashboard or datasource.
4. Define roles, folder/dashboard permissions, and datasource scope according to the **principle of least privilege**.
5. Pass the right environment, service, time range, timezone, and filter state so recipients view the same data scope.
6. Distinguish between live view, static image, snapshot, and query results, along with the data-leakage risks of each format.
7. Verify how a new viewer experiences a link when not logged in, lacking permissions, lacking datasource access, or after a role change.
8. Evaluate sensitive information in labels, log lines, trace attributes, URLs, exports, and notifications.
9. Design a repeatable sharing workflow for incident investigation and postmortem reporting.
10. Build an acceptance and access-testing checklist across multiple viewer groups.

> **Core Principle:** Choose content and format based on the **recipient's purpose**, then verify actual access permissions. Do not open permissions broadly just to make a link work; nor send snapshots or exports containing sensitive data when a read-only dashboard suffices.

---

## 1. Three Questions Before Clicking Share

### 1.1. Who will view it?

Identify which group the recipient belongs to:

- **On-call engineer/SRE:** needs to see the current system state, drill down, and investigate quickly.
- **Service-owning engineer:** needs per-service/instance metrics, logs, traces, and release comparisons.
- **Dependent team:** needs evidence limited to the part relevant to their dependency.
- **Team lead/incident commander:** needs impact scope, timeline, timestamps, and interim conclusions.
- **Postmortem author/internal auditor:** needs the state at a defined point in time, traceability sources, and reviewed records.
- **New hire or member of another team:** may not belong to the appropriate team/folder yet; must check onboarding and grant access per procedure.

A link posted in an organization chat channel does not prove that every channel member has permission to view—or is authorized to view—the data.

### 1.2. What does the recipient need to do?

| Purpose | Question the recipient needs to answer | Most needed data |
| --- | --- | --- |
| Operational monitoring | Is the service healthy right now? | SLI overview, freshness, source status |
| Incident investigation | When, where, and why did it break? | Time series, logs, traces, and context |
| On-call handoff | What happened during the shift, what remains pending? | Time range, annotations, detailed links |
| Cross-team coordination | Which dependency was affected? | Relevant service metrics/slices |
| Management reporting | What are the impact and main trends? | Summary, minimal labels/PII |
| Postmortem | What is the evidence at the time of the incident? | Fixed time range, source, and export timestamp |
| Dashboard design review | Which panel/query/config needs fixing? | Staging dashboard or appropriate copy |

### 1.3. What level of interaction does the recipient need?

There are three levels:

1. **View:** read metrics and status; no need to edit dashboards/queries.
2. **Explore:** change filters/time range, inspect detailed panels, open Explore/logs/traces within granted permissions.
3. **Edit/Administer:** modify dashboards/panels, save JSON, manage folders, datasources, or permissions.

Level 2 does not automatically come with level 3. Granting edit permissions just so a recipient can view a panel is over-privileged.

### 1.4. How important is the point in time of the data?

- **Current/live:** needs an updated dashboard and appropriate refresh.
- **Recent incident:** needs a link preserving the time window around the event.
- **Postmortem:** needs an absolute time range, timestamps, and sufficiently long data retention.
- **Scheduled reporting:** may need files sent on a schedule if the system has the feature and policy allows.

A URL with a relative range like "Last 1 hour" will show different data when opened a day later; it is not frozen evidence.

---

## 2. Sharing Formats and Practical Characteristics

### 2.1. Authenticated Dashboard Link

This is usually the first choice for internal users who already have an appropriate account. The recipient opens the dashboard in Grafana and views data according to their current permissions.

**Pros:**
- Shows fresh data or the exact time range when opened.
- Can change variables, time picker, and interact according to permissions.
- Preserves panel context and links to investigation tools.
- Permissions can be revoked via organization/folder/dashboard/SSO.

**Limitations:**
- Does not grant new permissions.
- Broken links or moved dashboards can create a different UX.
- Recipients may see different data if variables/time ranges are not passed or if backend retention has expired.
- Grafana permissions and datasource permissions must align.

### 2.2. Specific Panel Link

Used when the recipient only needs one specific chart such as p95 latency or 5xx errors. Depending on the Grafana version, sharing a single panel can generate a direct link, open the panel in solo/view mode, or offer other actions.

**Use when:** you want to reduce information clutter that distracts the reader.

**Does not mean:** the recipient is restricted to seeing only the data in that panel. If they already have broad permissions on the dashboard/datasource, a panel link is not a data barrier.

### 2.3. Explore or Detailed Trace/Log Links

Used for investigating engineers with appropriate permissions:
- Open Explore with a Prometheus/Loki query when query context is supported.
- Open a Trace ID in Tempo.
- Open a trace from a log record; open logs from a trace span.
- Navigate from an overview dashboard to a detailed service/dependency dashboard.

This link requires checking the **datasource UID, environment, tenant, time range, URL schema**, and Explore/datasource permissions in the version in use. Do not manually construct query URLs from untrusted data when Grafana-supported linking mechanisms are available.

### 2.4. Short Link

Some versions allow creating an internal shortened URL (short link). It is convenient when sending in chat channels or tickets and can reduce the risk of a long URL getting truncated.

**Note:** Shortening a link usually does not change access permissions on the underlying dashboard. You need to understand the persistence/expiry mechanism of short links in the Grafana version in use; do not treat a short link as an authorization mechanism.

### 2.5. Images, PDFs, Static Report Files

Used when you need to send a **fixed image/summary page** or attach evidence to a document. Many render/export/reporting features depend on the Grafana edition, service plan, plugins, or image renderer configuration; verify actual capabilities before building a workflow around them.

Once a file leaves Grafana:
- Viewers of the file do not necessarily need to log in to Grafana.
- Grafana folder/dashboard permission mechanisms no longer control that copy.
- It can be forwarded, stored long-term, attached to tickets, or downloaded to personal devices.
- Independent retention, classification, and deletion policies are required.

Export only the necessary panels/values; check whether the image exposes or contains sensitive log payloads, trace attributes, or labels.

### 2.6. Snapshot

A snapshot typically freezes part of the data/display into a shareable copy. You must check the version, snapshot type, where the snapshot is stored, internal vs. external access, expiration, and organizational policy.

**Important:** A snapshot is not a live dashboard; and a snapshot can carry the captured data with it. If the snapshot is created in a public storage location or via a broad-access mechanism, data can leak beyond internal boundaries. Do not create a public snapshot to work around missing internal permissions.

### 2.7. Embedded Views or Externally Shared Dashboards

Iframe embedding, public/external dashboard sharing, or unauthenticated sharing modes are **not the default choice for internal sharing**. Features may be restricted or require admin settings depending on version/edition.

- Iframes can run into authentication requirements, browser cookie policies, and clickjacking protections.
- Externally shared/public dashboards have a broader exposure surface and require separate approval.
- Internal network security or VPN alone is not enough to replace authorization for sensitive data.

### 2.8. Quick Comparison Table

| Format | Does data change after sending? | Does recipient need Grafana auth? | Risks to consider |
| --- | --- | --- | --- |
| Internal dashboard link | Usually live by query/time range | Usually yes | Wrong permissions, wrong time range |
| Panel link | Usually live | Usually yes | Misplaced context, permissions not restricted to the panel |
| Explore/Tempo link | Live query or trace stored in backend | Per RBAC/datasource | Datasource permissions, tenant, retention |
| Short link | Per target link | Per target link permissions | Recipients thinking the short link grants access |
| Image/PDF/report file | Static at export time | Not required to open the file | Forwarded, stored outside Grafana retention |
| Snapshot | Static per snapshot mechanism | Depends on storage/config | Embedded data, breadth of access scope |
| Public/externally shared | Accessible outside internal model | Depends on feature | Not suitable by default for internal data |

The rows above represent a decision model, not a UI guarantee across all Grafana versions.

---

## 3. Format Selection Matrix by Audience and Purpose

| Audience | Need | Preferred option | What not to do |
| --- | --- | --- | --- |
| SRE/on-call | Live monitoring, investigation | Authenticated dashboard link + panel/log/trace links | Send a static image instead of an investigation link when fresh data is needed |
| Service owner | Isolate errors by service/version | Detailed dashboard + Explore within appropriate permissions | Grant Editor to the entire folder just to query logs |
| Dependent team | Verify dependency impact | Scoped panel/dashboard + clear permissions | Send all customer logs from another team |
| Incident commander | View overview and incident milestones | Overview dashboard + fixed time range + annotations | Send a URL with only "Last 15m" for a past incident |
| Management | Read KPIs, impact level | Read-only summary dashboard or reviewed report | Force them to read unnecessary TraceQL/log JSON |
| Postmortem author | Freeze evidence | Absolute time link + approved export + timestamp/source | Use a relative link as immutable evidence |
| Dashboard design reviewer | Check panels/variables | Staging dashboard + scoped edit permissions | Grant Org Admin if only one dashboard needs editing |
| Employee without access | Request access by purpose | SSO/team/folder/datasource permission workflow | Create a public snapshot or share credentials |

### 3.1. Concise Rules

- **Need current data:** send an authenticated dashboard/panel link.
- **Need root-cause analysis:** send a context-preserving link to Explore/Logs/Tempo, along with a permission check.
- **Need quick reading:** an overview dashboard with a clear message, not a dump of hundreds of series.
- **Need fixed evidence:** use an absolute time range, timestamps, source, and controlled exports.
- **Recipient lacks permissions:** handle authorization properly, do not bypass via public snapshot.

### 3.2. Goal of Limiting Access Scope

Share the **minimum data sufficient to solve the need**. If the recipient only needs to confirm that the payment dependency error rate increased, do not send raw logs containing request IDs, customer context, and span attributes of the entire system.

A well-designed dashboard is not enough to protect data. You must combine access permissions, tenant isolation, datasource policies, and query design.

---

## 4. A Dashboard Link Does Not Equal Granting Permissions

### 4.1. Separate Control Layers

Opening a link successfully depends on multiple layers:

~~~mermaid
flowchart TD
    A[Recipient opens link] --> B{Logged in or valid SSO?}
    B -- No --> C[Log in or request access]
    B -- Yes --> D{Permissions for organization and dashboard/folder?}
    D -- No --> E[Request access via procedure]
    D -- Yes --> F{Datasource and data scope allowed?}
    F -- No --> G[Cannot view query or details]
    F -- Yes --> H[View dashboard per permissions and context]
    H --> I{Need Explore, logs, or traces?}
    I -- Yes --> J[Check tool/datasource permissions separately]
    I -- No --> K[Continue viewing dashboard]
~~~

The diagram illustrates the steps to evaluate. Actual authorization mechanisms vary by Grafana edition/version, default roles, RBAC, and datasource configuration.

### 4.2. Organization Roles and Permissions

Grafana commonly has organization roles such as **Viewer**, **Editor**, and **Admin**; some versions/editions have granular RBAC models or custom roles. Do not treat a role name alone as an immutable permission contract: actual behavior depends on version, permissions, folder/team access, and deployment configuration.

Example permission targets:
- Readers who only need to view dashboards → start with Viewer/read-only scope.
- Editors of a single dashboard → grant edit permissions on the exact folder/dashboard per policy.
- Datasource administrators → use separate permissions per procedure, do not bundle into dashboard viewing rights.
- Organization permission administrators → must be appropriately authorized personnel.

### 4.3. Folder and Dashboard Permissions

A folder is a convenient unit for organizing dashboards and is often the point for granting team-based sharing permissions. Some versions allow setting permissions directly on dashboards or inheriting from folders.

When designing:
1. Place dashboards in folders by domain/owning team.
2. Grant permissions to groups rather than individuals if the organization has a team directory.
3. Define who can view, edit, and administer the folder.
4. Verify permission inheritance/overrides in the version in use.
5. Do not leave sensitive dashboards in folders with unintentionally broad scope.
6. Verify using a real viewer account.

### 4.4. Datasource Permissions Are Not Automatically Inferred from Dashboards

A dashboard can send queries to Prometheus, Loki, and Tempo. Having permission to view a dashboard is **not sufficient basis** to conclude that a user is allowed to view or freely query every datasource. Conversely, someone with datasource query permissions may access data outside panel filters if constraints exist only in the UI rather than the backend.

Verify:
- Datasource permissions/RBAC per edition.
- Organization and datasource UID.
- Tenant routing/proxy/auth headers per policy.
- Separate Explore, query, and data link permissions.
- Actual data restrictions at the backend or datasource.
- Evidence when a viewer attempts to query beyond scope.

**Risk:** A dashboard variable `$service` is not a safeguard preventing someone with backend query permissions from viewing other services; UI variables are simply standard filter selectors.

### 4.5. SSO, Group Membership, and Lifecycle

In enterprise environments, access provisioning may happen via SSO, Grafana teams, group mappings, or IAM tools. Sharing workflows should:
- Prefer job-based groups; do not create shared accounts.
- Respect the principle of least privilege.
- Have an owner/approver when data is sensitive.
- Revoke access when staff change roles or leave.
- Periodically review membership.
- Test cases where group sync/role changes have not yet taken effect immediately.

### 4.6. Do Not Use Public Links as a Fix for Missing Permissions

If a recipient opens a link and gets `Access denied`:
- Check their current account and organization.
- Check folder/dashboard permissions.
- Confirm role/team mapping.
- Check datasource and tenant.
- Ask the owner to evaluate granting just-enough permissions.

Do not create a public dashboard, public snapshot, or share passwords to bypass controls.

---

## 5. Preserving Context When Sending Links

### 5.1. A URL Should Answer "What Am I Looking At?"

Before copying a link, check that the recipient can tell:

- **Which dashboard?** Name, UID, and purpose of the dashboard.
- **Which service?** For example `checkout-api`.
- **Which environment?** `production` or `staging`.
- **Which cluster/namespace?** If the incident only occurred in one cluster.
- **Which time range?** Relative or absolute, with clear timezone.
- **Which panel?** An SLI overview or a detailed logs/traces query.
- **Which datasource?** Prometheus, Loki, or Tempo with the appropriate scope/tenant.
- **How fresh is the data?** During live investigation, indicate freshness or refresh interval.

### 5.2. Grafana URLs and Dashboard Variables

Grafana can typically pass dashboard variables via URL parameters in the form `var-<variable-name>`. Illustrative example, not a real system address:

~~~text
https://grafana.example.internal/d/exampleuid/checkout-overview
  ?from=now-1h
  &to=now
  &var-service=checkout-api
  &var-environment=production
~~~

When creating real links, use the **Share / Copy link** feature provided by Grafana instead of assembling URLs by hand. Verify that parameter names match the actual variable names in the dashboard; if the variable is named `app` instead of `service`, `var-service` may have no effect.

Some URLs also include parameters for organization, panel, kiosk/view mode, or datasource context. These parameters **do not replace authorization mechanisms**. Changing `orgId` in the URL does not give the recipient access to another organization.

### 5.3. Relative Time and Absolute Time

**Relative time** such as `now-1h` to `now` is suitable for live monitoring; a recipient opening it 30 minutes later will see a shifted data window.

**Absolute time** is appropriate when sending evidence of an incident at a specific milestone. For example, if the system started failing at 14:10 Vietnam time and recovered at 14:25, choose a range covering both before and after the incident, state the timezone clearly, and pass exact from/to values when sharing.

Do not simply send:
> "Latency increased this afternoon, check the dashboard."

Instead write:
> "Production / checkout-api: p95 increased between 14:05–14:35 (UTC+7). Link has a fixed time range set; check the p95 panel and correlate with logs/Tempo if you have access."

The message above is a content example only; replace timestamps and URLs with the actual event.

### 5.4. An Absolute Range Does Not Freeze Data

An absolute range fixes the time window, but underlying data can still:
- Arrive late or be backfilled.
- Be deleted by retention.
- Change due to recording rules, downsampling, or data corrections.
- Be affected by a different datasource/tenant/config.
- Differ if the query/dashboard is modified after sending.

Therefore, postmortems should also preserve: observation time, dashboard/query version if relevant, datasource, and approved evidence—not just an absolute link.

### 5.5. Timezone and Timestamps

A range like 14:00–15:00 without a timezone can be misinterpreted between a team in Vietnam and a team in another country. When sending an incident link:
- Explicitly state `UTC` or `UTC+7`.
- Use ISO 8601 timestamps when logging in tickets: e.g., `2026-12-08T07:00:00Z`.
- Verify that the link and dashboard use the same time interpretation.
- Do not infer failure timestamps from Grafana refresh time; inspect actual event/sample timestamps.

### 5.6. Multi-Value Variables

When a dashboard allows selecting multiple services/environments:
- Verify the URL preserves all selected values.
- Do not assume the link only shows one service.
- Test `All`, regex, or values containing special characters.
- Determine whether the recipient is allowed to view that entire set of services.
- If panels use dynamic labels, verify that legends and titles display the right scope.

In particular, selecting `All` can unintentionally expose data from other teams if backend/datasource permissions are too broad; a dropdown is not an authorization boundary.

### 5.7. Switching Context Between Metrics, Logs, and Traces

A typical investigation chain:

~~~mermaid
flowchart LR
    A[Dashboard overview] --> B[Prometheus p95/error rate]
    B --> C[Loki logs by service/time]
    C --> D[Tempo trace via trace ID]
    D --> E[Logs/metrics in same time range]
~~~

Links must preserve sufficient context:
- Service/environment/cluster.
- Time window around the event.
- Exact Trace ID/Span ID when going from logs to trace.
- Appropriate datasource UID and tenant.
- Access permissions for each destination.

If permission is missing at any step, the recipient should see a clear message and should not be instructed to use the sender's account.

---

## 6. Actual Access Permissions: View, Explore, and Edit

### 6.1. Layering Permissions by Task

| Need | Minimum permissions to check | Example activity |
| --- | --- | --- |
| View KPI dashboard | View on folder/dashboard and required data permissions | Read request rate/error ratio |
| Filter service/time | View + required query permissions | Select `$service` and time picker |
| Drill down into Explore | Explore/datasource query permissions per deployment | Open PromQL/LogQL |
| Open trace | Access to appropriate Tempo/tenant | Query Trace ID |
| Edit panel/dashboard | Edit on the corresponding resource | Change visualization, save dashboard |
| Administer folder/permissions | Permission management rights | Grant access to a new team |
| Edit datasource/credentials | Appropriate datasource admin rights | Change endpoint/secure settings |

Always verify against the version, edition, and organizational policy; role names cannot guarantee identical permissions across all deployments.

### 6.2. Viewer Does Not Mean "Cannot See Sensitive Data"

A user with only the Viewer role can still see sensitive data if the dashboard/query or datasource returns it. Viewer restricts editing actions in many configurations; **it is not a PII filter**.

Do not put log payloads containing tokens, emails, user IDs, or sensitive paths into dashboards accessible to a broad audience. Sanitization/redaction must be enforced per policy at the data source/pipeline and verified via backend permissions.

### 6.3. Editor Is Not Needed for Sharing

If a colleague only needs to view a dashboard:
- Do not invite them to a team with Edit access to the whole folder.
- Do not grant permissions to edit datasources or dashboard JSON.
- Prefer team/view access.
- Only grant Edit when the user is responsible for maintaining the dashboard.

Edit permissions can lead to changes in panels, variables, queries, and data links, disrupting reports and breaking incident reproducibility.

### 6.4. Permissions Across Multiple Organizations

Grafana has the concept of organizations in many deployments. A user can be a member of one organization but not another. A URL containing an organization identifier does not automatically change membership.

When a recipient reports an error:
1. Confirm they logged in with the right SSO identity.
2. Check the currently selected organization.
3. Check the folder and dashboard.
4. Check which organization/tenant the datasource belongs to.
5. Confirm Explore/data links are within granted scope.

### 6.5. Teams and Role Mapping

Granting permissions to `payments-oncall` or the owning team can be easier to maintain than adding dozens of individual emails. However:
- Team membership needs an owner.
- SSO group sync can lag.
- One person may belong to multiple teams and end up with broader effective permissions than intended.
- Inherited/explicit permissions must be verified.
- Leaving a team must trigger access revocation when policy requires.

Do not just check settings on the Admin screen; verify using test accounts with equivalent permissions.

### 6.6. Datasource Permissions and Querying Outside the Dashboard

Some systems use shared datasource credentials through which the Grafana backend executes queries. If users are permitted to query the datasource, they may query a broader data scope than a dashboard filter, depending on configuration.

For example, a dashboard sets `var-service=checkout-api`, but someone with datasource query permissions can change the selector themselves if there is no backend authorization or tenant boundary.

**How to control:** Design boundaries at the datasource/backend/tenant level; manage RBAC and datasource permissions where supported; do not use URL variables, hidden panels, or folder organization in place of data-level authorization.

### 6.7. Explore Permissions May Differ from Dashboard Permissions

Depending on the Grafana version/edition, a user may be able to view panels but:
- Not see or be unable to open Explore.
- Lack permission to query a specific datasource.
- Lack tenant scope for Loki/Tempo.
- Not be allowed to view raw logs/trace attributes.

This is not necessarily a bug; it may be intentional least privilege. When sharing, describe an alternative investigation path for read-only viewers.

---

## 7. Data Safety When Sharing Internally

### 7.1. Internal Does Not Mean Company-Wide Public

Classify data into tiers:
- Aggregated metrics without sensitive identifiers.
- Service-level logs/trace details with technical metadata.
- Logs/traces containing customer identifiers, request payloads, URL queries, or error stacks.
- Security-sensitive data such as API keys, session tokens, credentials, and auth headers.

Each tier requires an appropriate audience and storage/sharing method. Do not assume every employee needs raw incident logs.

### 7.2. Data Easily Overlooked in Dashboards

- Labels such as `customer_id`, `user_id`, and `tenant`.
- Log lines containing email addresses, phone numbers, or access tokens.
- Trace span attributes containing full URLs, SQL literals, or header values.
- Tooltips showing more metadata than the main panel.
- Hidden table columns that remain in data frames/exports.
- Annotations containing internal information.
- Panel links with parameters containing sensitive identifiers.
- Exports/snapshots containing query results after permissions have changed.

Before sharing broadly, check **data frames, tooltips, drill-downs, inspect/export, and raw data visibility**, not just the main dashboard screenshot.

### 7.3. Avoid Secrets and PII in URLs

URLs are commonly stored in:
- Browser history.
- Chat/tickets.
- Reverse proxy logs.
- Screenshots.
- Link-tracking systems, depending on mechanism.

Do not put access tokens, passwords, cookies, auth headers, or raw SQL containing user data into query parameters. Trace IDs/Span IDs are usually operational identifiers, but their sharing scope and ability to link to other data must still be considered.

### 7.4. Controlling Images/PDFs and Snapshots

When a static copy is needed:
1. Choose a reviewed dashboard/panel.
2. Set an absolute time range and environment.
3. Hide or remove unnecessary fields **at the appropriate source**.
4. Check whether tooltips/legends/value labels will appear in the rendered output.
5. Inspect the file after export.
6. Store it in an access-controlled internal repository.
7. Apply that repository's retention and deletion workflow.
8. Send a link to the file in the repository if preferable over widespread attachments.

**Hiding a field in the UI does not guarantee the data is removed from the datasource or export content**; if security is a requirement, verify from the data flow and resulting file.

### 7.5. Do Not Enable Anonymous/Public Access to Make Internal Sharing Faster

Enabling an anonymous viewer or public dashboard can expose data beyond the intended group. This is a change in security posture, not merely a convenience. Any unauthenticated sharing request requires owner/security review per policy.

### 7.6. Audit Trail

When the organization requires auditing of shared permissions:
- Record the requester and purpose.
- Record the approving owner.
- Record the team/role granted and scope.
- Record the expiration or review period.
- Record the time of revocation or modification.
- Check the edition/deployment to determine available audit log coverage; if unavailable, use approved IAM/ticket logs.

Do not promise that Grafana automatically keeps complete grant/revocation history across all editions.

### 7.7. Risk Decision Matrix

| Content | Audience | Preferred format | Controls |
| --- | --- | --- | --- |
| Aggregated error ratio | Operations and management | Read-only overview dashboard | Folder/team view, reviewed labels |
| Detailed service traces | SRE and service owner | Authenticated Tempo link | Datasource/tenant access |
| Raw logs with PII | Authorized group | Loki Explore per permissions | Redaction/permission/logging |
| Summarized incident timeline | Incident team | Dashboard absolute link | Timezone/context/role |
| Postmortem report | Postmortem team | Access-controlled internal file repository | Export review/retention |
| Dashboard query review | Dashboard development team | Staging dashboard | Limited edit scope |

---

## 8. Contextual Sharing Message Templates

### 8.1. Sending to On-Call

~~~text
Purpose: Investigate p95 latency increase on checkout-api.
Scope: production, cluster-a.
Time range: 14:05–14:35 UTC+7 (absolute).
Dashboard: [link copied from Share].
Panels to inspect: p95 latency + 5xx error ratio.
Drill-down: Loki logs and Tempo traces if you have access.
Signal: p95 increased after deployment; root cause not yet confirmed.
Contact: service owner on-call.
~~~

Good messages distinguish **observations** from **hypotheses** and never send a bare URL without context.

### 8.2. Sending to Management

~~~text
Purpose: checkout-api incident impact update.
Impact window: 14:10–14:25 UTC+7.
Metrics: aggregated error rate and latency (no customer payloads).
Dashboard: [read-only overview dashboard].
Status: Recovered / verifying.
Note: Figures may update if late-arriving data is ingested.
~~~

Do not send raw Tempo/LogQL queries merely because the sender happened to open them during investigation.

### 8.3. Sending to a Postmortem Author

~~~text
Event: Incident INC-example.
Scope: production / checkout-api.
Fixed time range: 14:05–14:35 UTC+7.
Sources: SLI Dashboard, related Prometheus/Loki/Tempo.
Link: [absolute dashboard URL].
Static evidence: [location of approved export, if any].
Evidence creation time: [UTC timestamp].
Limitations: Trace sampling/retention and late-arriving telemetry.
~~~

The paths in the example are text placeholders; do not replace them with public URLs for an internal incident.

### 8.4. Sharing via Ticket or Chat?

- **Shift chat:** live link + brief context, identify owner.
- **Incident ticket:** absolute range + evidence + decisions + timeline.
- **Postmortem document:** long retention, restricted audience, clearly note sources and limitations.
- **Dashboard catalog/team wiki:** permalink to canonical dashboard and purpose description; avoid links tied to old incident timestamps.

Do not create multiple separate dashboards just to switch audiences when you can design overview/technical views and proper permissions.

---

## 9. Controlled Internal Sharing Workflow

### 9.1. 10-Step Workflow

1. **Identify the recipient:** who are they, which team, do they need raw data?
2. **Identify the purpose:** live monitoring, investigation, handoff, postmortem, or reporting.
3. **Choose detail level:** overview, panel, logs/traces, or snapshot/report.
4. **Choose mechanism:** authenticated dashboard/panel link first; use static copies only when justified.
5. **Preserve context:** service, environment, cluster, time range, timezone, and dashboard version when needed.
6. **Review content:** labels, table cells, log lines, trace attributes, annotations, and URLs.
7. **Verify permissions:** SSO/organization, folder/dashboard, datasource, tenant, and Explore if relevant.
8. **Test with an equivalent viewer:** test account or authorized recipient; do not use an admin session as proof.
9. **Send link with notes:** which panel to check, which values, and next steps.
10. **Track/revoke:** if temporary access, define owner, expiry, and revocation evidence.

### 9.2. Decision Tree

~~~mermaid
flowchart TD
    A[Sharing purpose] --> B{Need live data?}
    B -- Yes --> C{Does recipient have required account and permissions?}
    C -- Yes --> D[Authenticated dashboard/panel link]
    C -- No --> E[Least-privilege access request workflow]
    D --> F{Need to investigate logs/traces?}
    F -- Yes --> G[Verify Explore/datasource/tenant then send deep link]
    F -- No --> H[Send notes + time/service context]
    B -- No --> I{Need fixed evidence?}
    I -- Yes --> J[Absolute range + reviewed export if allowed]
    I -- No --> K[Overview dashboard or summary notes]
    J --> L[Access/retention-controlled internal repository]
~~~

A decision tree does not replace approval when data is sensitive, when sharing outside the organization, or when the recipient belongs to an unauthorized group.

### 9.3. Verify the Recipient Before Sending the Link

The sender typically views the dashboard with Editor/Admin permissions. This is **not** proof the link will open for a Viewer.

Testing should use:
- A viewer account logged in normally via SSO.
- An account from another team without folder access.
- Someone with dashboard permissions but restricted datasource/tenant permissions.
- Someone granted temporary access, followed by revocation.
- Someone opening the link in a fresh login session.

Do not ask colleagues to share passwords/tokens or borrow an admin's session for testing.

### 9.4. Checklist Before Granting New Permissions

Questions to answer:
- Is there a less sensitive overview dashboard available?
- Can read-only access be granted on the appropriate folder instead of org-wide editor?
- Does the recipient need Explore or only to view a few panels?
- Can data actually be restricted at the datasource/tenant level?
- How long does the access need to remain?
- Who approves and who is responsible for revoking?
- Are there rules on storing/downloading data after viewing?

### 9.5. Illustrative Access Grant Workflow

~~~text
Request:
  Audience: payments-oncall
  Purpose: monitor checkout-api dependency during incident
  Resource: Folder "commerce-production"
  Requested access: dashboard view
  Datasource access: only what policy requires
  Duration: until incident close / review date
  Approver: folder/data owner
  Validation: test with equivalent viewer identity
  Revocation: remove temporary group/permission on expiry
~~~

This is a **logical form** for discussion, not a directly applicable Grafana provisioning file.

### 9.6. Revoking Access Differs from Deleting a Link

After completing the purpose:
- Revoke folder/dashboard/team membership if access was temporary.
- Verify datasource/tenant permissions have been addressed.
- Check short links and externally shared links per policy, if any were created.
- Check snapshots/static exports stored outside Grafana; revoking dashboard permissions **does not automatically delete copies**.
- Record revocation evidence if the incident/process requires it.

### 9.7. Scheduled Sharing

If a report is sent weekly:
- Define fixed recipients and an update policy.
- Send only necessary SLIs/summaries.
- Set timezone, time window, and export timestamp.
- Check that scheduled reporting is supported by the edition/plan.
- Note that attachments exist independently of Grafana permissions.
- Test when a dashboard query errors or returns No data so a false "clean" report is not sent.

Do not assume scheduled reporting exists in every Grafana edition.

---

## 10. Diagnosing When a Recipient Cannot View

### 10.1. Case A — Link Opens the Login Page

**Possible causes:** expired session, not logged in, SSO inactive, internal site/hostname requires VPN.

**Checks:** recipient opens the correct hostname, has permitted network access, logs in with the right SSO identity. Do not send session cookies or tokens.

### 10.2. Case B — Dashboard Access Denied

**Possible causes:** missing organization membership, folder/dashboard permissions, role/team mapping, or dashboard was moved to another folder.

**Checks:** owner verifies UID, folder, and effective permissions using an equivalent account. Do not grant Org Admin just to fix a dashboard viewing error.

### 10.3. Case C — Dashboard Opens but Panels Error

**Possible causes:** different datasource UID, datasource/query permissions, backend/tenant routing, query error, credential expiry, datasource down.

**Checks:**
1. Inspect the panel error message.
2. With appropriate permissions, open Query inspector.
3. Compare datasource UID and organization.
4. Check target backend and tenant policy.
5. Distinguish query errors from genuine No data.
6. Escalate to the datasource owner if needed.

A dashboard opening successfully does not prove every panel is permitted.

### 10.4. Case D — Recipient Sees Different Data

**Possible causes:**
- Relative time range shifted.
- Different timezone.
- Variables not passed or named differently.
- `All` filtering multiple services.
- Different source/tenant or default datasource.
- Backend ingested late-arriving data.
- Dashboard query changed after sending.
- Retention/downsampling altered historical data.

**Remediation:** compare using the same absolute time range, service/environment/cluster, query, and datasource. Check sample timestamps and dashboard version if needed.

### 10.5. Case E — Dashboard Viewable but Explore Will Not Open

**Possible causes:** Explore restricted by version/role, insufficient datasource permissions, tenant mismatch, or link built with wrong UID.

**Remediation:** test permissions at the destination separately; if the role only allows overview viewing, provide a summary panel or have an authorized person investigate. Do not elevate permissions by default.

### 10.6. Case F — Link to Tempo Trace Returns No Results

**Possible causes:** incorrect trace ID, trace expired retention, sampling did not retain the trace, propagation/export error, different tenant, or wrong datasource UID.

**Remediation:** verify trace ID format, timestamp, datasource, and pipeline path; keep links to metrics/logs so the recipient has alternative evidence.

### 10.7. Case G — Snapshot Accessible by Anyone with the Link

If a snapshot is found to have a broader scope than intended:
1. Stop sharing the link.
2. Identify where the snapshot is stored and its access mechanism.
3. Contact the owner/security per data-incident procedure.
4. Delete/disable the snapshot if permissions and procedures allow.
5. Assess what data appeared in the snapshot and the potential viewer scope.
6. Switch to an authenticated dashboard link with verified permissions.

Do not merely "hide it in chat" since the link may already have been copied.

### 10.8. Quick Troubleshooting Table

| Symptom | First layer to check | What not to do |
| --- | --- | --- |
| Login prompt | SSO/session/network | Send credentials |
| 403/access denied | Folder/dashboard/org permission | Enable anonymous public |
| Panel timeout | Datasource/query/backend | Mark Healthy or hide the error |
| Panel No data | Variables/time/labels/retention | Manually turn it into 0 |
| Logs will not open | Loki datasource/tenant | Export all raw logs |
| Trace not found | Tempo ID/retention/sampling | Conclude the request never happened |
| Recipient sees wrong service | URL variables/organization | Infer from panel color |
| Report file forwarded | Repository/attachment access | Trust Grafana to revoke the file |
| Short link not working | Link destination/expiry/version | Enable public links |

---

## 11. Designing Folders and Dashboards by Audience

### 11.1. Separating Overview and Technical Dashboards

A reference organization structure:

~~~text
Commerce /
  Service Overview /
    Checkout SLI Overview
    Payment SLI Overview
  Incident Investigation /
    Checkout Logs & Traces
    Dependency Errors
  Internal Reports /
    Weekly Reliability Summary
~~~

This is a **content structure suggestion**. A folder tree only supports organization/permissions; it must not be treated as data isolation if a datasource allows broad querying.

### 11.2. Content Separation Rules

**Overview dashboards** should:
- Have a clear purpose and audience.
- Display service-level SLIs and telemetry health.
- Use understandable units, thresholds, and time ranges.
- Contain minimal sensitive data.
- Include links to runbooks or technical dashboards.

**Technical dashboards** may:
- Contain many labels, dependencies, and instance metrics.
- Link to specific logs/traces.
- Provide Explore/data links.
- Have stricter permissions if underlying data sources are sensitive.

**Postmortem dashboards** should:
- Prefer summarized data and absolute time ranges.
- Include annotations for deployments/incidents.
- Clearly document query/data limitations.
- Not confuse a live overview page with immutable evidence.

### 11.3. Team Ownership

Every dashboard needs an owner:
- Who maintains panels/queries/variables?
- Who approves access?
- Who checks datasource/security?
- Who responds when a link breaks?
- Who reviews when service/tenant ownership changes?

Do not leave unowned dashboards in broad folders, as data, permissions, and edits become hard to control.

### 11.4. Permissions to Edit Provisioned Dashboards

When dashboards are managed via JSON/config-as-code:
- The UI editor is not necessarily the source of truth; changes may be overwritten by provisioning.
- Users need to know the workflow for proposing changes via repository/review.
- Do not grant edit permissions just to view queries if an appropriate view/query capability exists.
- When changing variables, datasource UIDs, folders, or permissions, re-test existing shared links.

### 11.5. Cross-Team Sharing

If team A needs to verify a dependency of team B:
- Determine which metrics/details suffice to answer the question.
- Consider a cross-team summary dashboard with read-only access.
- Do not assume team A is allowed to view raw logs/traces of tenant B.
- If collaborative investigation is needed, request access through an owner-approved, time-bound process.
- Do not pass data across tenants via uncontrolled query URLs.

---

## 12. Case Studies: Wrong Sharing Choices and Fixes

### 12.1. Case 1 — Sending a Live Link for a Postmortem

**Context:** An SRE posts a Last 15 minutes link in a ticket for a morning incident. The next day, the reviewer opens it and sees a stable system with no spike.

**Cause:** Relative time range shifts over time.

**Fix:** Send an absolute time range and timezone; state start/end timestamps. If immutable evidence is needed, create a reviewed export with creation timestamp.

**Lesson:** A live link is an entry point to data, not frozen evidence.

### 12.2. Case 2 — Management Sees Overly Detailed Data

**Context:** The sender provides a link to Loki Explore containing raw error logs. The recipient only needs impact scope and recovery time.

**Risk:** Exposes unnecessary metadata and content, increasing interpretation burden.

**Fix:** Use a read-only overview dashboard or reviewed summary table; keep raw logs for authorized investigators.

**Lesson:** Match data granularity to purpose, not to whichever tool the sender had open.

### 12.3. Case 3 — Panel Link Mistaken for a Permission Limit

**Context:** A dependent team is sent a panel showing payment latency. They already have broad query permissions on the datasource; the panel URL does not stop them from querying metrics of other services.

**Cause:** Confusing UI navigation with data authorization.

**Fix:** Check RBAC/datasource/backend tenant; define permitted data. Do not treat a panel link as an access restriction.

**Lesson:** Links and filters carry context, not access barriers.

### 12.4. Case 4 — Granting Editor Just to View a Dashboard

**Context:** A new employee cannot open a dashboard. The owner adds them to the folder-wide Editor team as a quick fix.

**Consequence:** The user may gain permissions to alter panels/config beyond their needs, depending on effective permissions.

**Fix:** Switch to appropriate read-only permissions, test with a viewer account, record owner and expiration.

**Lesson:** Viewing rights do not require editing rights.

### 12.5. Case 5 — Short Link Does Not Solve Permission Errors

**Context:** The full URL fails with 403, so the sender creates a short link and resends it; the result is still 403.

**Cause:** A short link does not alter membership/permissions.

**Fix:** Check SSO, organization, folder/dashboard access; grant least privilege per procedure.

**Lesson:** Shortening an address does not change authorization mechanisms.

### 12.6. Case 6 — Snapshot Contains Sensitive Identifiers

**Context:** A snapshot is posted across several chat channels. The snapshot has tooltips/tables containing unreviewed request identifiers and customer information.

**Consequence:** Static data persists outside the dashboard's permission lifecycle and can be re-accessed.

**Fix:** Perform a data exposure review, revoke/delete per policy, replace with a data-minimized authenticated dashboard or a redacted summary.

**Lesson:** A snapshot/export is a copy of data requiring separate management.

### 12.7. Case 7 — Dashboard Opens but Loki Panel Errors on Tenant

**Context:** The recipient has folder View access, but the logs panel reports an error due to datasource or tenant routing.

**Cause:** Dashboard permissions and datasource authorization are separate.

**Fix:** Determine whether the viewer needs logs; if so, grant the proper datasource/tenant; if not, provide an overview that does not require raw logs.

**Lesson:** Successfully opening a dashboard does not guarantee access to all signals.

### 12.8. Case 8 — Access Granted and Forgotten to Revoke

**Context:** An engineer assisting with an incident is temporarily added to a team with raw trace access. The incident ends, but membership remains for months.

**Risk:** Stale permissions, access scope exceeding need.

**Fix:** Attach an expiration/case ticket, owner review, revoke membership/role and verify impact on datasources; audit temporary snapshots/exports.

**Lesson:** A revocation plan must be defined at the moment access is granted.

---

## 13. Lab A — Sending a Dashboard to Two Viewer Groups

**Objective:** Choose the right sharing format for each purpose and verify permissions, rather than merely generating a URL.

### Context

The `Checkout SLI Overview` dashboard uses Prometheus metrics and links to Loki/Tempo. There are two recipients:
- Shift lead who needs to see error rate and latency.
- SRE who needs logs/traces to investigate.

### Preparation

Use a staging environment or approved test dashboard. Have at least two test identities with roles equivalent to the two recipient groups. Do not use unapproved customer data.

### Steps

1. Record the service/environment and time range to view.
2. Determine what permissions the two groups need: read-only overview or Explore/datasource query.
3. Check which folder the dashboard resides in and which teams currently have View access.
4. For the shift lead, create a dashboard link using Grafana's Share feature.
5. Choose the appropriate time range; if it is a past incident, use an absolute range.
6. Copy the link and open it with a read-only test account.
7. Confirm title, service, environment, error rate, latency, and time are visible.
8. For the SRE, open a panel showing errors and use the link to Loki or Tempo.
9. Verify datasource and tenant permissions using the SRE test identity.
10. Ensure the first recipient was not granted extra Edit/Explore rights unnecessarily.
11. Note what sensitive content is visible at each tier.
12. Write two short messages: one overview for the shift lead, one with investigation paths for the SRE.

### Expected Results

| Recipient | View dashboard | See raw logs/traces | Edit dashboard |
| --- | --- | --- | --- |
| Shift lead | Yes within granted scope | Only if policy allows | No |
| Authorized SRE | Yes | Yes per datasource/tenant access | Not needed unless tasked otherwise |

This is the design goal of the exercise, not a guarantee that every default Grafana role behaves identically to the table. Always test against the deployment configuration.

**Pass Criteria:** Both recipients fulfill their needs without excess permissions; when permissions are missing, the workflow guides requesting access rather than opening public access.

---

## 14. Lab B — Preserving Time and Variables During Incident Handoff

**Objective:** Send a link so the recipient sees the exact same time and service without drift from relative ranges or variable defaults.

### Problem Statement

An incident occurred during 14:10–14:25 UTC+7 on service `checkout-api`, environment `production`. The on-call team needs to hand off with a drill-down path to Tempo.

### Steps

1. Open the overview dashboard with the right service and environment.
2. Set an absolute time range covering before and after the incident, e.g., 14:05–14:35 UTC+7.
3. Select cluster/namespace if the incident affected only one location.
4. Check dashboard variable values, especially `All`/multi-value.
5. Copy the link from the share feature.
6. Use a viewer test account to open the link in a new session.
7. Compare service/environment/timezone/time range against the sender's view.
8. Open the p95 latency panel and confirm the spike position.
9. Open Loki logs for the same time range if permitted.
10. Open a Tempo trace using a valid test Trace ID, if sampling/retention allows.
11. Explicitly note if any signal has no data or the recipient lacks permissions.
12. Write a handoff note containing observation, hypothesis, owner, and timestamp.
13. After some time, reopen the link to confirm the absolute time has not shifted.
14. If fixed evidence is needed, compare the link against a reviewed static copy and record the export timestamp.

### Pass Criteria

The recipient sees the exact same service/environment/time context, does not confuse a live dashboard with a snapshot, and knows which signals can be drilled down under current permissions.

---

## 15. Lab C — Testing Permissions Before and After Revocation

**Objective:** Distinguish dashboard, folder, and datasource authorization; verify revocation.

### Preparation

A test group `incident-readers` or equivalent provisioned by an admin/owner in a safe environment. Do not alter production configurations without authorization.

### Steps

1. Record current folder/dashboard permissions.
2. Create a viewer account equivalent to the recipient.
3. Try opening the dashboard before granting permissions; record the message.
4. Following approval procedure, grant View to the group on the exact folder/dashboard.
5. Re-login or sync the session to check effective permissions.
6. Confirm the viewer can open the dashboard.
7. Verify the viewer cannot Edit if unnecessary.
8. Try opening panel links and dashboard variables.
9. Try opening Loki/Tempo links; record whether datasource/tenant permissions exist.
10. Verify the viewer cannot query data outside allowed scope when security design requires it.
11. Record the approved expiration/permission date in the ticket.
12. Revoke membership/permission after the test.
13. Retry with the viewer account and confirm access is revoked.
14. If an export was created, evaluate that copy separately; do not assume permission revocation deletes files.
15. Restore all test configurations per procedure.

### Pass Criteria

Evidence exists before granting, after granting, and after revocation, along with an explanation of why dashboard view and raw datasource access are two distinct scopes.

---

## 16. Lab D — Choosing a Link vs. Static Copy for a Postmortem

**Objective:** Make a balanced decision between reproducibility, immutability, and data-sharing risk.

### Context

The postmortem author needs to prove p95 latency rose during a deploy; traces/logs may contain request identifiers. Some readers only have permission to view summary reports.

### Steps

1. Identify the postmortem document readers.
2. Record service, environment, time range, and timezone.
3. Create an absolute dashboard link to the relevant panel.
4. Record metric sources and limitations (late data, retention, sampling).
5. Determine whether the report genuinely needs an image/PDF file or snapshot.
6. If a static copy is needed, verify supported render/export features and organizational policy.
7. Reduce data to the necessary SLIs/timeline; exclude raw tokens/PII.
8. Inspect the final file after export, not just the preview.
9. Store the file in an access/retention-controlled repository.
10. Test with an identity allowed only to view reports: can they read the document without accessing raw logs?
11. Record the evidence creation timestamp and source type.
12. Verify the dashboard link still respects Grafana permissions.
13. Compare the static artifact against data in the absolute range.
14. Explicitly state that data may change if backend backfills or queries are edited.
15. Record the owner and storage/deletion plan for the static copy.

### Pass Criteria

The report has sufficient evidence to explain the event without expanding access to raw telemetry or leaving files uncontrolled.

---

## 17. Comprehensive Scenario Exercise

### Prompt

During an on-call shift, the payment system experiences an error spike. Four groups need information:

1. **On-call SRE:** investigating p95 and traces.
2. **Dependent team:** needs to confirm dependency timeouts of `payment-api`.
3. **Product manager:** needs impact level, does not need raw logs.
4. **Postmortem team:** needs post-incident evidence, where some logs contain sensitive data.

Grafana has overview and technical dashboards connected to Prometheus, Loki, and Tempo. The dependent team does not have raw log permissions for the payment tenant; some dashboard variables use different names across dashboards.

**Requirements:**

- Choose an appropriate sharing method for each group.
- State the minimum permissions to verify.
- Specify the type of time range to use.
- Select data sources and information that should not be sent.
- Describe how to handle a case where a recipient opens a link and encounters 403.
- Explain why simply sending a panel link does not restrict backend query permissions.
- Propose a postmortem workflow with evidence and retention.

### Reference Table

| Group | Format | Permissions | Time range | Focus |
| --- | --- | --- | --- | --- |
| SRE | Technical dashboard + Explore/Tempo links | View + appropriate datasource/tenant query | Live or absolute for investigation | Root cause and timeline |
| Dependent team | Scoped panel/dashboard + summary | View on required scope | Absolute per incident | Dependency error |
| Management | Read-only overview or summary | Aggregated View or internal file | Incident window | Impact/recovery |
| Postmortem | Absolute link + reviewed static copy when needed | Per document and source | Absolute, with export timestamp | Fixed evidence |

A good answer explains **why** each sharing format was chosen and identifies real authorization boundaries rather than relying on UI filters.

---

## 18. Self-Check Questions

### Question 1
A recipient wants to see current KPIs. Why is an authenticated dashboard link usually better than a screenshot?

### Question 2
Does a Grafana link automatically grant View or Explore permissions to an unauthorized person?

### Question 3
Does a panel link restrict the recipient's permissions to querying only that panel?

### Question 4
When should an absolute time range be used instead of `now-1h`?

### Question 5
Why is an absolute time link still not immutable data evidence?

### Question 6
Why should timezone be included when sending an incident timeline?

### Question 7
Does a `var-service` variable in the URL automatically prevent the recipient from querying another service?

### Question 8
How does a short link differ from dashboard access permissions?

### Question 9
Why does a snapshot carry different security risks than an authenticated dashboard link?

### Question 10
Does a PDF/image sent over chat remain subject to Grafana folder permissions?

### Question 11
A shift lead needs aggregated metrics. Do they need Edit access to view the panel?

### Question 12
Does the Viewer role in Grafana guarantee that all data they see is non-sensitive?

### Question 13
Are folder permissions and datasource permissions a single mechanism?

### Question 14
What should be checked before sending a Tempo trace link to a colleague?

### Question 15
Why can an Explore link fail even if the overview dashboard opens?

### Question 16
If a recipient gets a 403, should you create a public dashboard so they can view it quickly?

### Question 17
Why must you test with a viewer test account rather than only an admin account?

### Question 18
In an organization using SSO, does group membership need an owner and revocation workflow?

### Question 19
A dashboard has a `customer_id` label in its tooltip. What should the sender do before sharing broadly?

### Question 20
Why should tokens or passwords never be placed in URL query parameters?

### Question 21
When can scheduled reporting be a suitable choice, and what must be checked?

### Question 22
Two viewers open the same dashboard link and see different results. What could cause this?

### Question 23
Why should overview dashboards and technical investigation dashboards be separated?

### Question 24
If a Loki panel is empty, can you conclude the user lacks access permissions?

### Question 25
When a recipient leaves a team, does revoking dashboard access delete every screenshot they ever received?

### Question 26
What indicates that a shared link has enough context for the recipient to investigate properly?

### Question 27
Does sharing a dashboard with a query filter for service A replace tenant isolation?

### Question 28
When a trace is not found due to sampling, what should the recipient be told?

### Question 29
In a postmortem, why should the evidence export timestamp and data source be retained?

### Question 30
What are the first three factors to determine before deciding on an internal sharing method?

---

## 19. Reference Answers

1. A dashboard link can query fresh data, interact per permissions, and navigate to panels/Explore; an image is static at capture time.
2. No; permissions depend on Grafana/datasource/backend authentication and authorization.
3. No; a panel link directs the UI, it is not a row/tenant-level authorization mechanism.
4. When handing off a past incident milestone or needing to reproduce a fixed time window.
5. Data may arrive late, expire retention, be backfilled, or have its query/dashboard modified.
6. To avoid time confusion across locations/users and ensure the same observation window.
7. No; a variable is a UI filter, not a data-access boundary.
8. A short link shortens the address; permissions usually still follow the target resource.
9. A snapshot can contain static data and reside in a separate storage/access scope that may be broader than the dashboard.
10. No. Files leaving Grafana require separate storage/access control/retention.
11. No. Read-only view is the appropriate target if there is no dashboard-editing duty.
12. No. Dashboards/datasources can return sensitive logs/labels/trace attributes; Viewer is not a redaction layer.
13. No. Dashboards/folders control UI resources; datasources/backends have separate authorization.
14. Trace ID format, datasource UID, tenant/permissions, sampling/retention, and time range.
15. The recipient may lack Explore permissions, datasource query access, or tenant scope depending on the deployment.
16. No. Request least-privilege access via SSO/team/folder/datasource per procedure.
17. Admins have broad effective permissions; a viewer accurately simulates the recipient's reality.
18. Yes. It needs an owner, approval, periodic review, and revocation when no longer needed.
19. Review the data, restrict the audience, and apply redaction/authorization at the right layer.
20. URLs can end up in browser history, chat, proxy logs, and related systems.
21. For recurring reports to a fixed audience; verify edition/plan, renderer, permissions, retention, and export/query failures.
22. Timezone, relative time range, variables, organization, datasource/tenant, retention, data arrival, dashboard version, or permissions.
23. To serve different information levels, reduce sensitive data exposure, and keep investigation flows clear.
24. No. Empty queries can be due to filters, time range, ingestion, permissions, or query errors; investigate first.
25. No. Static copies must be managed/revoked separately.
26. It identifies the dashboard, service, environment, cluster if needed, time window, timezone, purpose, and drill-down path.
27. No. Backend/datasource/tenant layers must enforce data boundaries if required.
28. A missing trace does not prove the request never occurred; check sampling/export/retention and other signals.
29. To know which time point and source the image/file represents, and any limitations if data changes later.
30. **Audience, purpose, and the data scope/permissions to be shared.**

---

## 20. Pre-Send Checklist for Dashboards, Panels, or Exports

### A. Audience and Purpose

- [ ] Exact recipient group and group owner are known.
- [ ] Purpose is defined: live, investigation, handoff, reporting, or postmortem.
- [ ] Shared content includes only necessary data.
- [ ] Appropriate overview or technical view is chosen for the need.
- [ ] Edit permissions are not granted just so recipients can view.
- [ ] Public/anonymous access is not enabled to bypass an internal permission error.

### B. Data and Context

- [ ] Dashboard matches the right service and environment.
- [ ] Cluster/namespace/tenant are accurate when needed.
- [ ] Variables in the URL have accurate names and values.
- [ ] Time range is absolute if reproducing a past incident.
- [ ] Timezone is clearly stated.
- [ ] Dashboard title/panel title and units are clear.
- [ ] Live dashboard is not confused with a snapshot or fixed export.
- [ ] Sampling/retention checked when linking to Tempo.
- [ ] Late-arriving data checked when using results for postmortems.

### C. Authentication and Authorization

- [ ] Recipient can log in via provisioned SSO/identity.
- [ ] Organization and folder/dashboard access are accurate.
- [ ] View/Edit permissions match the task.
- [ ] Datasource access checked separately for Prometheus/Loki/Tempo.
- [ ] Explore/trace/log links tested with the recipient's identity.
- [ ] Data boundaries enforced at the appropriate layer, not just via variables.
- [ ] No shared accounts or shared credentials.
- [ ] Temporary permissions have an owner, expiration, and revocation plan.

### D. Security and Privacy

- [ ] No secrets, auth headers, cookies, or passwords in URLs.
- [ ] Log payloads, trace attributes, and metric labels classified.
- [ ] No customer identifiers shared outside the authorized audience.
- [ ] Tooltips, Inspect/Export, and hidden table fields evaluated.
- [ ] No public snapshots created for internal data.
- [ ] If PDF/image is needed, the exported file was inspected after generation.
- [ ] Exported files stored in an access- and retention-controlled repository.
- [ ] Likelihood of recipients forwarding or saving files evaluated.

### E. Viewer Experience

- [ ] Link tested with an equivalent viewer, not just an admin account.
- [ ] No 403/404 errors or routing to the wrong dashboard.
- [ ] Panel queries do not fail due to datasource/tenant issues.
- [ ] No data, stale, and query error states are distinguished.
- [ ] Recipient sees the intended time range/filters.
- [ ] Links to logs/traces open the right destination when permitted.
- [ ] Accompanying message states observation, hypothesis, and next steps.
- [ ] Contact point provided in case access requests or result checks are needed.

### F. Lifecycle Governance

- [ ] Dashboard and data source owners are identified.
- [ ] Ticket or approval evidence exists when policy requires.
- [ ] Periodic permission review schedule exists.
- [ ] Known whether the dashboard is provisioned from code.
- [ ] Temporary links/exports/snapshots have corresponding revocation/deletion paths.
- [ ] Key links re-tested after changing folders/datasources/variables.
- [ ] Deleting a link from chat is not treated as revoking distributed data.

---

## 21. 30-Second Decision Table

| Scenario | Which method to choose? | Mandatory checks |
| --- | --- | --- |
| On-call colleague needs to see an ongoing incident right now | Authenticated dashboard link | SSO, view, live time, service/environment |
| Want to point to a specific spike | Panel link with notes | Do not confuse panel link with permissions |
| Engineer needs to inspect an exception trace | Tempo/Explore link | Datasource UID, tenant, Trace ID, retention |
| Another team only needs to know if a dependency is failing | Read-only summary dashboard/panel | Data minimization and source permissions |
| Management needs a concise report | Read-only overview or approved static copy | No raw logs/PII |
| Need to reproduce yesterday's incident | Absolute-time dashboard link | Timezone, query version, late-arriving data |
| Need evidence for a postmortem | Absolute link + reviewed export if needed | Source/time/retention/file access |
| Employee not yet granted access | Access request workflow | Do not use public/snapshot instead of authorization |
| Just need to send a short URL | Internal short link if supported | Still verify target permissions |
| Want to embed in an internal portal | Evaluate iframe per policy/version | SSO/cookies/embedding/security review |
| Want scheduled automated delivery | Reporting when supported by edition | Recipients, renderer, permissions, and file storage |
| Sent link needs to expire | Revoke permissions and review copies | Dashboard/datasource vs. snapshots/exports |

**Decision order:** recipient → task → minimum data → format → permissions → time/variables → test → send → revoke when needed.

---

## 22. Summary

Good internal Grafana sharing is a **decision about purpose, data level, and permissions**, not merely grabbing a URL.

Key takeaways:

1. **Dashboard/panel links** suit internal users needing live data and interactivity, provided they have permissions.
2. **Explore, Loki, and Tempo deep links** aid investigation, but datasource/tenant access must be verified separately.
3. **Images, PDFs, and snapshots** are valuable when fixed copies are needed, but create data copies requiring control outside Grafana.
4. **Short links** tidy up URLs without granting additional permissions.
5. **Folder/dashboard permissions** and **datasource/backend authorization** are separate layers; a dashboard variable does not replace a security boundary.
6. **Absolute time ranges, timezones, and service/environment filters** ensure recipients see the exact situation observed by the sender.
7. **Sensitive data** can reside in labels, logs, trace attributes, tooltips, URLs, or exports; review before expanding the audience.
8. **Least privilege, ownership, expiration, and revocation** are part of the sharing workflow, not afterthoughts.
9. **Testing with a viewer identity** is what proves a link actually works for the recipient.
10. **Grafana version/edition** can alter Share UI, snapshots, reports, datasource permissions, or RBAC; always verify against the actual deployment before applying.

### Recommended Operational Flow

~~~mermaid
flowchart LR
    A[Who views?] --> B[For what?]
    B --> C[Select minimum data]
    C --> D[Dashboard / Panel / Explore / Export]
    D --> E[Verify SSO + folder + datasource]
    E --> F[Preserve service / environment / time]
    F --> G[Test with viewer]
    G --> H[Send link + notes]
    H --> I[Review / revoke when done]
~~~

### References

The following official pages can be used to verify the **actual Grafana version** before configuring:

- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/)
- [Grafana — Manage dashboards](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/)
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/manage-dashboard-permissions/)
- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/)
- [Grafana — User management](https://grafana.com/docs/grafana/latest/administration/user-management/)
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Tempo datasource](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Loki datasource](https://grafana.com/docs/grafana/latest/datasources/loki/)

**Final Note:** Capabilities such as fine-grained RBAC, snapshots, externally shared dashboards, embedded views, and reporting depend on version, edition, configuration, and organizational policy. This lesson provides rules for selection and testing; do not assume identical menus/features appear in every system.
