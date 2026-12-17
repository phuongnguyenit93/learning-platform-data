# Verifying Permissions Using the Recipient's Exact Role

## 1. Opening a Dashboard as Admin Does Not Prove Successful Sharing

An engineer builds a Grafana dashboard monitoring `checkout`, querying Prometheus and linking to Loki Explore and Tempo Trace views. While configuring it, the engineer logs in with an admin account and sees every panel working. They then send the URL to a night-shift operator holding Viewer permissions. The operator may run into any of these situations:

- Unable to open the dashboard due to missing folder permissions.
- Page opens, yet panels return **Access denied** due to missing datasource query permissions.
- Summary Stat panels render, yet logs or traces in Data links fail to open.
- Production dashboard opens, yet a variable permits querying staging or another tenant's data outside their authorized scope.
- Panels show **No data** due to mismatched labels/services/time ranges, and the admin mistakes that for a permission error.

Therefore, **"it worked for me" is not proof that "the recipient is authorized and can use it."** Proper sharing demands verification with **an identity, role, group membership, data scope, and user journey matching the real recipient**.

This lesson belongs to the **Sharing and Access Control** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources, using Explore, panels, variables, transformations, signal linking, access control, and provisioning to investigate incidents. This lesson focuses on **verifying real access permissions before handing a dashboard to others**, not merely clicking the Share button.

> **Core Principle:** The sender's permissions and the recipient's permissions are two different contexts. Test a **complete end-to-end path**: log in → locate/open dashboard → load panels → switch permitted scopes → open logs/traces → perform role-appropriate actions; simultaneously verify **inability** to reach out-of-scope data and actions.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **authentication**, **authorization**, **dashboard/folder permissions**, **datasource permissions**, and **backend tenant permissions**.
2. Identify the recipient's real role/group memberships instead of testing with broad Admin or Editor accounts.
3. Distinguish organization-level Viewer/Editor/Admin roles from custom RBAC and edition/version-specific granular permissions.
4. Build a **role × resource × action × data scope** matrix.
5. Execute both **positive tests** (permitted actions must work) and **negative tests** (forbidden actions must be blocked).
6. Test dashboards, panels, queries, variables, Explore, links, logs, traces, and export/share options under the exact target role.
7. Recognize that URLs/variables/hidden panels/transformations are **not** data security boundaries.
8. Systematically diagnose 401, 403, Not found, No data, and datasource/tenant/network errors.
9. Record test evidence without exposing tokens, cookies, credentials, or PII.
10. Re-test whenever SSO groups, RBAC, datasources, provisioning, or service scopes change.

## 2. Access Model: Multiple Layers Must Be Passed

Grafana is a frontend for multiple data sources. Permission to view a dashboard **does not prove** permission to read data inside it, and Grafana datasource permissions **do not always guarantee** the backend isolates data by tenant.

### 2.1. Five Layers to Distinguish

| Layer | Question | Example check |
|---|---|---|
| **Identity (Authentication)** | Who is logged in and through which mechanism? | SSO/OAuth, LDAP, local Grafana, service account |
| **Grafana Permissions (Authorization)** | May this user view/edit dashboards, folders, Explore, alerts? | Organization role, folder permissions, RBAC grants |
| **Datasource access** | Which datasources may this role query? | Prometheus production, Loki restricted, Tempo traces |
| **Backend scope / tenant** | Does the source enforce namespaces, tenants, labels, and data rights? | Loki tenant, Tempo tenant, Prometheus backend/multi-tenancy |
| **Actions and navigation** | From this page, what can the user do and where can they go? | Variables, data links, panel inspect, export, query, share |

### 2.2. Access Flow

```mermaid
flowchart TD
    A[Recipient opens dashboard URL]
    B{Valid identity / session?}
    C[Login or SSO]
    D{Org + folder/dashboard permits viewing?}
    E[403 / Not found depending on mechanism]
    F[Dashboard renders]
    G{Datasource query permitted?}
    H[Panel permission / datasource error]
    I{Backend tenant + valid data scope?}
    J[Block out-of-scope data]
    K[Panel returns in-scope data]
    L[Test Explore / links / traces / logs]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F --> G
    G -->|No| H
    G -->|Yes| I
    I -->|No| J
    I -->|Yes| K --> L
```

This diagram illustrates **controls that must exist**, not an assertion that every Grafana instance follows identical execution order or status codes. Features and permissions vary across Grafana OSS, Enterprise, Cloud, versions, and datasource configurations.

### 2.3. "Can Open" and "Authorized to See Right Data" Are Separate

A Viewer can open a dashboard titled `Checkout – Production` whose query uses `environment=~".*"` or whose variables let them select any environment. If the datasource/backend does not restrict tenants or datasets, the word "Production" in the title stops nothing. **Titles, tags, row visibility, dropdown options, and URL filters must never be treated as ACLs.**

Even a dashboard querying only datasources granted to the user can expose **queries, metric names, labels, log attributes, or sensitive identifiers** via Inspect/Explore/exports, depending on permissions. Always define **which data** recipients may see, not merely "which page."

## 3. Roles to Understand Before Testing

### 3.1. Organization Roles Differ from Folder Permissions

Grafana typically includes **basic organization roles** like Viewer, Editor, and Admin; some deployments add **granular RBAC roles and grants**. Effective permissions come from combining all configured mechanisms, never from a single label alone.

| Role / permission source | Typically serves | What to verify live |
|---|---|---|
| **Viewer** | View resources they are permitted to see | Can open folder/dashboard? Can query datasource/Explore? |
| **Editor** | Create/edit dashboards within granted scope | Can save/modify panels in a specific folder? |
| **Admin** | Administer organization or granted resources | Never use as a proxy to prove Viewer permissions |
| **Custom Grafana RBAC** | Allow specific actions/resources | Actual grants, scopes, version/edition |
| **Team / folder grants** | Group-based grants on folders/dashboards | Membership, inheritance/overrides, effective access |
| **Service account** | APIs/provisioning/automation | Token scopes, account role, does not represent human recipients |

These descriptions are guidelines, **not an absolute permission matrix** across all Grafana versions. Exact rights on datasources, alerting, sharing, Explore, Query Inspector, or exports depend on RBAC and deployment configs.

### 3.2. Viewer Does Not Automatically Mean "Reads Only One Dataset"

Viewer describes **UI/resource actions in Grafana**. In several default configs, users can query organization datasources unless extra restrictions exist. Therefore:

- Do not assume Viewers see only the charts in the sent dashboard.
- Do not assume Viewers are always locked out of Explore or query editors.
- Do not assume folder permissions automatically filter Prometheus/Loki/Tempo series to one service.
- Evaluate actual datasource permissions/RBAC and backend authorization per edition.

If users must see only their team's or customer's data, you need an **enforced data boundary**—such as separate orgs/workspaces, dedicated datasources/credentials, backend tenant isolation, or supported label-based access control—not just default variables.

### 3.3. Edit Rights and View Rights Must Be Tested Separately

For example, the requirement "on-call may only view, never edit dashboards" entails **two** expectations:

1. **Positive:** open dashboard, change time range, use variables and permitted investigation links.
2. **Negative:** cannot save persistent edits to the original dashboard, alter folder permissions, datasource credentials, or alert rules.

For Editor accounts, prove ability to save changes inside the target folder if required, while confirming inability to alter out-of-scope resources. Never judge solely from whether the **Edit** button appears: check effective permissions and safe action results without performing destructive production edits.

### 3.4. SSO, Groups, and Permission Synchronization

In environments using SSO/LDAP/SCIM/team sync:

- Newly added group members may need to log in again or refresh sessions for tokens/claims to update, depending on config.
- One person can span multiple groups, resulting in broader effective permissions than planned.
- Grants via organization, teams, folders, or custom roles can overlap.
- Local test accounts may not carry the same claims as SSO recipients.
- When group membership is revoked, check **effective timing** and existing sessions/tokens.

Never ask recipients for passwords, tokens, or cookies to test. Ask them to test inside their own login session or use an **approved, equivalently configured test identity**.

## 4. Defining Permission Scope Before Clicking Share

### 4.1. Document Recipients and Their Goals

Hypothetical scenario examples:

| Recipient | Valid need | Should not be permitted |
|---|---|---|
| **Checkout on-call SRE** | View Checkout Production SLIs, open related logs/traces, read runbooks | Edit datasource secrets or folder permissions |
| **Checkout Developer** | View dashboards and Explore assigned service | Read other tenants unless granted |
| **Team dashboard editor** | Edit panels/queries inside team folder | Edit another department's dashboards |
| **Read-only Manager** | View SLI summaries and suitable reports | View raw PII in logs/traces |
| **External partner** | View an approved published dataset | Query internal production data directly |
| **Automation service account** | Import/provision permitted dashboards | Hold system-wide Admin rights unnecessarily |

Never grant permissions based on self-reported job titles. Scopes must be approved by dashboard/data owners and mapped to matching technical controls.

### 4.2. Requirements Matrix

A testable matrix requires four dimensions:

- **Identity/role:** user or test persona with concrete group memberships;
- **Resource:** dashboard UID, folder, datasource UID, service/tenant;
- **Action:** view, query, Explore, edit, share, export, inspect, admin;
- **Expected outcome:** Allow or Deny, with rationale and approval ticket.

Example:

| Persona | Resource | Action | Expectation |
|---|---|---|---|
| Checkout Viewer | Folder Checkout/Production | Open dashboard | **Allow** |
| Checkout Viewer | Prometheus Checkout | Query SLI panel | **Allow** |
| Checkout Viewer | Loki Checkout | Open logs from link | **Allow**, right tenant data |
| Checkout Viewer | Tempo Checkout | Open trace by trace ID | **Allow**, in-scope trace |
| Checkout Viewer | Dashboard Checkout | Save persistent edit | **Deny** |
| Checkout Viewer | Folder Payments Restricted | Open | **Deny** |
| Checkout Viewer | Other Loki tenant | Query/cross-link | **Deny** |
| Checkout Editor | Checkout team dashboard | Save edit (staging test) | **Allow** |
| Checkout Editor | Datasource credentials | Modify | **Deny** |

**Note:** Not every Grafana setup natively enforces per-service/per-tenant blocking. The "Deny other tenant" row holds meaning only when **backend/datasource separation** is engineered and enforced. If the platform cannot meet it, report the requirement as **unmet** rather than marking PASS by hiding options in the dashboard.

### 4.3. Capability and Risk Flow

```mermaid
flowchart LR
    A[Sharing request]
    B[Recipient / identity]
    C[Dashboard + folder]
    D[Datasources + tenant]
    E[Actions and links]
    F[Positive tests]
    G[Negative tests]
    H[Evidence + owner sign-off]
    A --> B --> C --> D --> E
    E --> F --> H
    E --> G --> H
```

### 4.4. Distinguish "Link Recipient" from "Authorized User"

A link can be forwarded. **Having a URL is not enough to access** when Grafana enforces authentication and permissions. Yet special sharing modes (public/external sharing, snapshots, embedding) carry different security models; verify the sharing type before sending.

Never treat "only posted the URL in a private chat group" as an independent data-protection layer.

## 5. How to Test Using the Exact Target Role

### 5.1. Choosing a Reliable Representative Identity

Recommended order of methods:

1. **Real recipient** logs in with their own identity, runs test cases, and returns sanitized results.
2. **Test account** with role, team memberships, org, SSO claims, datasource scope, and session state **matching** the recipient, managed per policy.
3. If your version provides effective-permission/RBAC inspection tools, use them **to supplement** grant cross-checks—never to replace live UI/backend testing.

Never use Admin, the dashboard creator's account, or a provisioning service account as a proxy for Viewer. Never assume browser incognito turns an Admin into a Viewer: you must **actually log in with a different identity**.

### 5.2. Avoiding Session Mix-Ups During Testing

1. Confirm you are in the right Grafana organization/workspace/instance.
2. Log out the Admin account from the test environment or use an approved separate browser profile.
3. Log in with the recipient/equivalent test identity.
4. Record roles and team memberships from an authoritative source.
5. Confirm session/SSO group sync has taken effect.
6. Open the target URL in a fresh tab rather than reusing an active Admin session.
7. Verify Allow/Deny outcomes and data scope.
8. Log out of the test session and omit credentials from screenshots/tickets.

If organizational policy disallows test identities or you lack rights to impersonate roles, **do not simulate by renaming an account**. Have the recipient test directly or have an admin provide appropriate evidence.

### 5.3. What Is a Positive Test?

A positive test proves a **permitted** action genuinely works:

- Open dashboard by UID/URL;
- Prometheus panels show data for the right service/time range;
- Permitted service/environment variables filter cleanly;
- Loki links open and return logs within approved scope;
- Tempo links by trace ID open and show permitted span details;
- Runbooks and key references are reachable.

Never screenshot a blank dashboard showing just the right title and mark PASS. "Page rendered" differs from "panel queries returned accurate data."

### 5.4. What Is a Negative Test?

A negative test proves **unauthorized** actions are blocked at the proper layer:

- Viewer cannot save edits to the original dashboard;
- Cannot open restricted folders/datasources;
- Cannot query tenants or environments outside allowed scope;
- Cannot modify datasource credentials, roles, or alert rules unless granted;
- Cannot bypass limits merely by editing URL variables, queries, or switching dashboards;
- Shared links do not expose data when passed to an ungranted account.

Run negative tests **strictly within authorized scope**, using test accounts and synthetic data where needed; never guess/enumerate IDs, tenants, or secrets belonging to out-of-scope parties. When sensitive isolation must be proven, coordinate with owner/security for a controlled **test tenant/dataset** beforehand.

### 5.5. Pass Conditions for One Recipient

Verification passes when:

1. Test identity matches the recipient's real role/SSO groups and org;
2. All **Allow** requirements work with **accurate data and context**;
3. **Deny** actions are blocked as designed at the right layer;
4. Sensitive data is never exposed outside permissions;
5. No essential links are broken;
6. Owner or approver confirms grant scope;
7. Evidence records date, version/policy, and test limitations.

Passing only one category is **insufficient**: a completely locked-out account passes every negative test yet has not been shared with successfully.

## 6. Checking Dashboard and Folder Permissions

### 6.1. Confirm the Exact Target Dashboard

Before testing, record:

- Grafana instance and organization/workspace;
- Folder containing the dashboard, if any;
- Actual dashboard UID and title;
- Intended environment and data tenant;
- Recipient/test persona, team, role, and approved scope;
- URL or target link from sharing docs;
- Whether provisioning or dashboard versions are actively changing.

Illustrative URL example:

```text
https://grafana.example.com/d/checkout-sli-prod/checkout-health?from=now-1h&to=now
```

In dashboard URLs, UID is the identifier to verify; the slug may change when titles change. `grafana.example.com` is an example domain, not a live system endpoint.

### 6.2. Step-by-Step Viewer Testing

1. Log in as an approved Viewer.
2. Open the direct URL rather than browsing only from the dashboard list.
3. Confirm title/UID/scope match and no switch to another org occurred.
4. Confirm all critical panels query and render.
5. Change time range within permitted bounds.
6. Switch permitted variables, if present.
7. Open panel menu/Inspect/Explore if required by the use case and supported by the role.
8. Confirm the user **cannot save persistent changes** to the dashboard if Viewer-only.
9. Try opening a prepared restricted dashboard/folder for negative testing.
10. Record outcomes with date/time and redacted evidence.

If the dashboard is absent from Search yet opens via direct link, inspect folder/search/navigation/permissions. Conversely, seeing the dashboard listed does not prove all panels load data.

### 6.3. Folder Inheritance and Dashboard Permissions

Folders and dashboards can carry independent grants; inheritance, overrides, or RBAC vary by version and config. Do not assume "folder grants Viewer so all child dashboards behave identically" when granular grants or custom configs exist.

Check **effective access**:

- Does the user see the folder in navigation?
- Can they open specific dashboards?
- Does any dashboard in the same folder expose out-of-scope data?
- Are direct URLs to hidden-from-menu resources still reachable?
- Are direct links blocked when users genuinely need them for runbooks?

Never fix errors by elevating everyone to Admin. Fix exact folder/dashboard grants or apply proper org/datasource partitioning.

### 6.4. Checking Links from Notifications and Runbooks

Links delivered via chat, email, incident tickets, or alerts can embed URL variables and time ranges. Test **the exact link to be sent**, not just opening the dashboard from home. Verify context preservation and zero sensitive leakage in URLs/browser logs.

### 6.5. When Results Are 404 or Not Found

Some setups return Not found when a resource does not exist **or** when the user lacks permission to see it. Therefore:

1. Confirm exact URL/UID from a trusted source;
2. Confirm org and folder;
3. Check the actual account;
4. Verify permissions through an authorized owner/admin;
5. Record "no access" rather than **assuming the resource was deleted**.

## 7. Checking Each Panel and Datasource Query

### 7.1. Dashboard Loading Does Not Mean All Queries Succeeded

Grafana can render layout frames before queries complete. Viewers see titles while individual panels fail datasource checks, lack permissions, or return no data. Verify each critical panel:

| Panel | Source | What recipient must read | Expectation |
|---|---|---|---|
| HTTP 5xx ratio | Prometheus | % failed requests by service | Valid data, right tenant and units |
| p95 latency | Prometheus | 95th percentile, ms/s clear | Never confuse seconds with ms |
| Timeout logs | Loki | Permitted log lines | Zero leakage of other streams/PII |
| Trace details | Tempo | Specific trace/span | Opens by trace ID if permitted |
| Correlation/Data link | Target source | Drill-down keeps time/service | Zero 403/No data from wrong context |

Never apply a single PASS across the dashboard if Loki/Tempo panels have not yet been opened and verified.

### 7.2. Distinguish Two Restriction Types

Someone allowed to read **dashboard JSON** may lack permission to **query datasources**. Conversely, someone excluded from a specific folder might still query a datasource in Explore in another setup. Both surfaces require independent testing.

Granular **data source permissions** or RBAC differ across editions/versions. When Grafana cannot restrict datasources by role natively, engineer **separate organizations/credentials/backend tenants** per security needs and verify isolation there.

### 7.3. "No Data" Behavior

A panel showing No data can mean:

- Valid query with zero traffic in the time window;
- Metric/label changed;
- Variable selected the wrong service/environment;
- Traces/logs aged out of retention or dropped by sampling;
- Datasource returned empty results per tenant scope;
- Permission/backend returned an error the UI did not surface clearly;
- Slow ingestion, time skew, or masked error.

**Never equate "No data = permission denied."** Read error details/Query Inspector when permitted; cross-check against a known-good test dataset in the approved scope.

### 7.4. Viewing Visualizations vs. Reading Query Text

If a role allows Query Inspector, query editing, or Explore, recipients can inspect metric names, labels, selectors, field values, and data schemas. If those details are confidential, **hiding the query editor on one dashboard** is insufficient if the datasource remains queryable elsewhere.

Never paste raw queries holding credentials, sensitive internal endpoints, customer IDs, or tokens into test tickets. Keep only redacted essentials.

### 7.5. Checking Units, Semantics, and Population

A panel showing numbers yet answering the wrong operational question still fails usability testing:

- `rate(http_requests_total[5m])` is requests/s, not total requests;
- Error ratios require matching numerator/denominator populations;
- `histogram_quantile` p95 over `_seconds_bucket` yields seconds prior to unit conversion;
- Counting error logs does not equal counting failed HTTP requests;
- One trace duration is not the service-wide p95;
- All/Multi-value can aggregate multiple services, so titles must not hardcode `checkout` misleadingly.

Hypothetical HTTP 5xx percentage query for a service:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="production",
  status_code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="production"
}[5m]))
```

This calculates percentage over hypothetical sources/labels, not a universal formula for every stack. When denominators equal 0 or queries are restricted, explain No data accurately rather than showing a false healthy 0%. During permission testing, compare returned data against **approved expectations** and backend scope—not merely whether charts show colors.

## 8. Variables and URLs Are Not Security Barriers

### 8.1. Variables Are UX Filtering Tools

Grafana dashboard variables like `service`, `environment`, `cluster`, or `namespace` switch queries/filters. They are **not ACLs** unless a backend layer enforces matching permissions. Hiding `production` from a dropdown is never enough.

Panel query example:

```promql
sum(rate(http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}[$__rate_interval]))
```

If a recipient picks `All` and the datasource permits querying all environments, the expression merges environments. Opening on `production` by default **does not block** other data.

### 8.2. Test Single, Multi-Value, and All

Verify with recipients:

1. Select a permitted service, e.g., `checkout`;
2. Select a permitted environment, e.g., `production`;
3. Select multiple services if UI permits;
4. Select `All` if available;
5. Change time ranges;
6. Inspect actual interpolated queries and results;
7. Verify out-of-scope values **yield no data** thanks to proper enforcement layers;
8. Confirm No data/0 does not mask permission issues.

If negative tests carry cross-tenant risk, use security-approved test identities and test tenants—never unauthorized real data.

### 8.3. Query URLs Can Pass Variables

Grafana URLs commonly look like:

```text
https://grafana.example.com/d/checkout-sli-prod/checkout
  ?from=now-1h
  &to=now
  &var-service=checkout
  &var-environment=production
```

This is wrapped for readability; real URLs must be joined and encoded properly. Someone can change `var-environment=production` to another value. If the backend allows querying broad sources, queries can return data outside the default scope. **Never use URL presets or hidden variables to protect data.**

### 8.4. Negative Tests Must Verify the Data Layer

To verify a Viewer can see only `checkout` production:

- Opening the dashboard with permitted scope must return data;
- Selecting/constructing out-of-scope filters against **test labels/tenants** must return zero sensitive data;
- If the org allows Explore, verify generic queries cannot break scope boundaries;
- Verify matching enforcement across Loki and Tempo;
- Record whether blocks occur at Grafana permissions, datasource identity, or backend tenancy;
- Never treat "staging is missing from the dropdown" as sole proof.

If the system lacks tenant/data isolation, report a **security control gap** rather than marking PASS.

### 8.5. Scope and Cardinality Go Beyond Security

`All` variables can also trigger heavy queries, excessive time series, and slow dashboards; that does not change permission fundamentals. Recording rules/query limits help optimize cost, yet **query-cost limits never replace access control**.

## 9. Permissions in Explore and Investigation Tools

### 9.1. Explore Is an Independent Query Surface

A user may be allowed to view dashboards yet **barred from certain Explore actions**, depending on Grafana version/RBAC. Conversely, if they hold datasource query rights via Explore, never assume they are limited to pre-written dashboard queries.

For on-call SREs investigating incidents, test:

1. Can this role open Explore/Drilldown?
2. Can they pick the right Prometheus/Loki/Tempo datasource?
3. Can they query the **approved dataset**?
4. Can they drill down from panels into Explore preserving variables/time range?
5. Can they view logs and trace details without crossing tenant/PII boundaries?
6. If lacking Explore access, does the dashboard still fulfill read-only operational needs?

### 9.2. Related Actions to Distinguish

| Action | Testing question |
|---|---|
| View dashboard | Can they open the page and see critical panels? |
| Change time range / variables | Can they filter within valid scope? |
| Query data source | Can they read granted sources and zero out-of-scope sources? |
| Open Explore | Do they have corresponding query rights? |
| Panel Inspect | Can they see raw data/queries when permitted? |
| Download/export data | Can they download sensitive data externally? |
| Share dashboard | Can they create/send only permitted link types? |
| Edit/save dashboard | Can they overwrite dashboards when view-only? |
| Modify datasource / credentials | Are non-admin roles blocked? |
| Modify alert rules | Are ungranted roles blocked? |

Never rely on a generic "Viewer = Deny everything" table without verifying edition and effective role grants. Document expectations per organizational policy, then test actual permissions.

### 9.3. Inspect/Download Outputs Count as Data

If a panel presents safe aggregates to recipients yet raw data frames hold sensitive fields, hiding columns/fields via visualization transformations or table styling may be insufficient. Control **data returned** from queries/backends, datasource permissions, and Inspect/Export permissions per supported configs.

Specifically, never attach tokens, secrets, customer identifiers, or sensitive raw log payloads to exports as "test evidence."

### 9.4. Viewer Testing Must Be Bidirectional

If on-call engineers must investigate with logs/traces, granting too little makes the job impossible. If someone only needs SLIs, granting query rights across all datasources is overly broad. **Least privilege** means enough permissions to perform approved work—not "so little it becomes unusable."

## 10. Testing Prometheus → Loki → Tempo Links

### 10.1. One Folder Permission Does Not Guarantee Deep Links

Example:

```mermaid
flowchart LR
    A[Grafana dashboard<br/>Checkout 5xx from Prometheus]
    B[Loki Explore<br/>Checkout Logs]
    C[Tempo Explore<br/>Trace by trace_id]
    D[Runbook / incident docs]
    A -->|Data link| B
    B -->|Derived field / trace link| C
    C -->|Investigation path| D
```

Each arrow is an **independent permission and context test**. An SRE might open the Prometheus dashboard/panel yet lack Loki or Tempo access, or hit links carrying wrong source UIDs/tenants.

### 10.2. Prepare a Safe Test Dataset

Choose a service with verified instrumentation and a time range holding authorized test samples:

- Prometheus: HTTP 5xx or request rate;
- Loki: valid log entry for service/environment;
- Tempo: real trace ID within permitted scope;
- Data links configured to exact datasource UIDs;
- Recipient/test identity granted matching permissions.

Never borrow trace IDs or customer IDs from an out-of-scope tenant to "see if it opens." For negative tests, generate test data inside an isolated test tenant.

### 10.3. Action Sequence

1. Recipient opens Checkout dashboard under their real role.
2. Confirm 5xx panel loads data for the right service/environment.
3. From a point or panel, click **"Open related Checkout logs"**.
4. Confirm Loki datasource/tenant, label selectors, time range, and log contents match.
5. Pick a log holding a verified `trace_id`.
6. Click **"Open trace for this request"**.
7. Confirm Tempo datasource/tenant, trace ID, span tree, and timestamps.
8. If needed, return to dashboard/Explore to continue investigating.
9. Record PASS/FAIL for **each step** along with causes.

### 10.4. Mapping Errors Are Not Permission Errors

| Symptom | Could be permissions | Could be config/data |
|---|---|---|
| Dashboard opens yet Loki link fails | Not allowed to query Loki | Wrong data link URL or datasource UID |
| Loki opens yet returns no logs | Tenant restricted | Wrong time range, labels, retention, or uningested logs |
| Trace link 404/Not found | Lacks trace/tenant permissions | Bad trace ID, expired retention, or sampling |
| Logs have trace ID yet trace missing | Backend scope denies | Tempo missed trace, ID format/time skew |
| Prometheus panel No data | Permission/datasource scope | Metric/label renamed, zero traffic |
| Link drops filters | May lack rights to set source | Wrong URL interpolation, encoding, or mapping |

Testing as Admin helps compare symptoms, **yet never serves as permission proof** for Viewers. Even Admin successes require verifying service/time/tenant to avoid confirming the wrong source.

### 10.5. Span-Level Correlations and Other Sources

If Pyroscope/Trace-to-profiles, cloud logs, or dependency dashboards exist, include those links in the test plan. Never assume spans link to profiles unless the proper instrumentation bridge exists. Every target source carries **an independent permission decision**.

### 10.6. Test Links Under the Final Target Role

A shift-ready data link must:

- Carry a clear action label;
- Target the right system/tenant;
- Preserve time and service context when needed;
- Expose zero secrets in URL query strings;
- Open cleanly under the recipient's permissions, not only the author's;
- Provide fallback guidance when a source is temporarily unavailable.

## 11. Different Sharing Formats Have Different Permission Models

### 11.1. Never Collapse All Sharing Paths into "Send a URL"

Grafana offers different sharing options by version, edition, and configuration. Distinguish:

| Method | What recipient sees | Permission mechanisms to verify | Special risks |
|---|---|---|---|
| **Standard dashboard link** | Live dashboard inside Grafana | Login + dashboard/folder + datasource/backend permissions | Forwarding link to unauthorized user |
| **Panel link / direct panel view** | Specific panel or panel-focused dashboard | Permissions matching source | Testing one panel does not verify datasource limits |
| **Explore link** | Query inside Explore/Drilldown | Explore and datasource query rights | Query rights may be broader than panels |
| **Snapshot** | Static capture/results or packaged data per snapshot type | Snapshot access/URL/policy; not automatically like live | Can bypass source auth and carry sensitive data |
| **Public/external sharing** | Shared view or page per supported config | Permission to create/enable shares, link/token/expiry, policy | Outsiders may view without org membership |
| **Embed/iframe** | Dashboard inside another app | Auth, cookies, headers, CSP, and backend permissions | Data leaks via embedding/cookies/sessions |
| **Export PDF/PNG/CSV/JSON** | Document or data exported from Grafana | Export permissions, destination/storage, data policy | Copies cannot be revoked like live access |
| **Playlist/kiosk** | Continuously rotating dashboards | Kiosk account/device and source rights | Public displays, long sessions, stale data |

**Not every feature exists across all Grafana versions/editions.** Menu names, link expirations, authentication, how snapshots store data, and public/external sharing mechanics must be verified on the live instance. Never assume two URLs share the same policy solely because both came from the Share button.

### 11.2. Authenticated Dashboard Links

For standard links, test:

1. Unauthenticated user: redirected to SSO/login or handled per policy?
2. After logging into the right org: does the dashboard open?
3. Panel queries: do datasource/backend return the right scope?
4. Forwarded to an unauthorized user: is access denied?
5. Changing time range/variables: can it exceed data scope?
6. Child links: do Loki/Tempo/Runbooks work accurately?

If the outcome is "anyone with the link can view it" despite policies mandating login, check whether **anonymous/public/external sharing** is enabled or whether the URL is actually a snapshot.

### 11.3. Snapshots Are Not Live Dashboards

Some snapshot types store captured content or rendering data without needing live data sources when opened. Thus:

- A Viewer lacking Prometheus access **may still see data embedded in the snapshot** depending on mechanics;
- Snapshots can persist after live Grafana permissions are revoked;
- Snapshot links can be forwarded beyond intended bounds;
- Never use snapshots to share logs/traces holding PII/tokens;
- Snapshots never replace real-time dashboards or reflect refresh/freshness.

Publish snapshots only once data owners approve content and policy-compliant storage, distribution, and deletion. Review local/external snapshot modes and retention in your version.

### 11.4. Public/External Links Differ from Org Viewers

Certain public/external sharing modes let recipients access a subset of information **without logging into Grafana as an org Viewer**, or via tokens/URLs and optional constraints. Verify:

- Who can create/enable this link type?
- Is the link public or token/secret-gated? Are expiration/revocation supported?
- Are queries fixed, or can outsiders change time ranges/filters?
- Which backend serves data and with what constraints?
- Are unintended variables, data links, or drill-downs visible?
- Can content be downloaded/exported or crawled/indexed?
- What is the revocation workflow if the link leaks?

Without a clear external sharing requirement, prefer **authenticated dashboard links + least-privilege recipient roles**. Never enable public links merely to dodge 403/permission issues.

### 11.5. Embedding Adds Browser Authentication Context

Dashboards embedded inside portals/iframes can be affected by `SameSite` cookies, CSP, reverse proxies, SSO redirects, or headers. "Embed failed to load" does not prove dashboard permissions are missing. When embedding:

1. Test the dashboard URL directly with the same identity;
2. Test inside the host app following the real user flow;
3. Inspect network/auth/session/CSP errors with approved tools;
4. Never disable authentication or loosen CORS/CSP arbitrarily;
5. Deploy embedding only when compliant with security policies.

### 11.6. Exporting Is Copying Data

Someone barred from editing dashboards may still hold **export** rights in some setups, and downloaded data escapes Grafana's live access controls. Evaluate export/reporting permissions, storage locations, and sharing methods—especially for raw logs, traces, labels, or datasource queries.

## 12. Real Data Authorization: Organizations, Datasources, and Backends

### 12.1. Folder Permissions Do Not Filter Data by Tenant

Suppose a dashboard has only a panel:

```promql
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
```

If the datasource uses a broad credential and Viewers can query that source via Explore or another dashboard, **a service/environment filter inside one query does not restrict them to checkout production**. Security boundaries must live at **organization/datasource identity/backend tenant/authorization**, not merely panel queries.

### 12.2. Organizations and Workspaces

Some deployments use multiple Grafana organizations or workspaces/instances to partition data groups. Check in each model:

- Which org/workspace does the recipient belong to?
- Can they switch orgs/workspaces?
- Do datasources across orgs hit the same backend/tenant?
- Are org Admins mistaken for whole-system administrators?
- Does SSO group/team sync unintentionally add extra orgs?

Splitting Grafana organizations does not guarantee backend tenant isolation if every datasource shares one broad credential. Review end-to-end.

### 12.3. Data Source Permissions and Edition-Appropriate RBAC

Grafana supports granular datasource/RBAC permissions in suitable editions/versions. Still:

- Never assume OSS and Enterprise/Cloud share identical permissions/features.
- Never assume every plugin/datasource enforces permissions identically.
- Never treat "hiding a datasource from a list" as backend data control.
- Never change global datasource permissions just to fix one dashboard without checking impact on other dashboards.
- Test with real roles and permitted sources rather than using Admin as a proxy.

When label/tenant limits are required, use backend- or product-supported mechanisms and test them. Never build fake "deny" logic by editing queries easily bypassed client-side.

### 12.4. Loki and Tempo Multi-Tenancy

In multi-tenant deployments, Loki/Tempo can use tenant IDs and gateway/backend auth/authorization. What users may read depends on:

- Which identity Grafana uses against the datasource;
- Credentials/proxies/gateways and user→tenant mappings;
- Backend tenant authorization;
- Team/namespace policies per service.

If Grafana's datasource uses **one shared credential** reading multiple tenants, Viewer rights on one dashboard never ensure single-tenant isolation. Engineer real credential/tenant isolation rather than relying on LogQL/TraceQL filters.

### 12.5. Prometheus and Compatible Services

Prometheus does not impose one uniform multi-tenant/row-level authorization model across all compatible backends. Remote backends, gateways, or deployments enforce varied auth/tenant/label policies. Therefore:

1. Identify the actual endpoint and auth method;
2. Determine which series/labels the credential may read;
3. Enforce backend/gateway permissions if service/tenant isolation is needed;
4. Never trust dashboard variables as barriers;
5. Test with controlled out-of-scope datasets to prove denials.

### 12.6. Data Links to External Systems Can Cross Security Domains

Links from Grafana to runbooks, incident management, tickets, external APMs, or other portals can move recipients into systems with **different authentication**. When testing, verify destination permissions and ensure links leak nothing via query strings/referrers.

### 12.7. Trust Boundaries Matrix

| Boundary | What must be enforced | How to test |
|---|---|---|
| User → Grafana | Login, session, org membership | Recipient/test identity |
| User → Folder/Dashboard | View/Edit grants | Positive/negative by UID/folder |
| User → Datasource query | Query permission and granted source | Explore/panel query with real role |
| Datasource → Prometheus | Credential/gateway/query authorization | In-scope/out-of-scope test datasets |
| Datasource → Loki/Tempo | Tenant mapping, read scope | Logs/traces per test tenant |
| Grafana → external link | Destination auth/sharing | Open link from viewer role |
| Export/Snapshot → Recipient | Publication scope and retention | Content & revocation policies |

**If the system fails to enforce any necessary boundary**, never record "PASS" merely because sample results appeared filtered.

## 13. Interpreting Error Codes and Symptoms Accurately

### 13.1. Diagnostic Table

| Symptom | Auth/permission hypothesis | Alternate hypothesis | Safe verification step |
|---|---|---|---|
| Redirects to login | Missing session, SSO policy | Login redirect/cookie bug | Log into right org/session |
| HTTP **401** | Missing or expired authentication | Gateway/proxy auth | Check session and response origin |
| HTTP **403** | Authenticated yet action/resource forbidden | Separate gateway/backend policy | Record resource/action, ask owner |
| **404 / Not found** | May mask unauthorized resource | Wrong UID, deleted dashboard | Confirm UID and org via owner |
| Dashboard opens yet panel errors | Datasource permission | Invalid query, datasource down | Panel error, Query Inspector if permitted |
| Panel **No data** | Restricted tenant/scope | Time range, labels, retention, zero traffic | Test with expected-data dataset |
| Logs open yet empty | Loki tenant/scope | Log pipeline/selector/time range | Check source and labels |
| Trace not found | Tempo tenant/scope | Wrong Trace ID/retention/sampling | Test known valid trace in scope |
| Cannot save dashboard | Lacks edit/save rights | Provisioned/read-only dashboard | Check permissions and provisioning |
| Explore missing | RBAC/feature restriction | UI/menu/edition version difference | Compare effective grants and flows |
| External share broken | Lacks share creation/view rights | Feature disabled/expired | Check link type and policy |
| Embedded dashboard blank | Session/cookie/auth | CSP/iframe/reverse proxy | Compare direct URL vs. embedded flow |

Never treat a single HTTP status code as final proof; multiple layers (browser, Grafana, reverse proxy, plugin, gateway, backend) can emit similar errors.

### 13.2. Investigation Flow Without Immediately Widening Permissions

```mermaid
flowchart TD
    A[Recipient reports cannot open]
    B{Logged in with right identity/org?}
    C[Fix login/SSO/session]
    D{Can open dashboard/folder?}
    E[Inspect UID, folder grants, RBAC]
    F{Panel queries succeed?}
    G[Inspect datasource/tenant/query errors]
    H{Logs/traces data links work?}
    I[Check link URL, source UID, destination rights]
    J[Run negative scope tests and save evidence]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

Elevate permissions only at the **exact missing layer** after owner approval. Never fix a Viewer error by switching their org role to Admin or enabling anonymous access.

### 13.3. Controlled Two-Role Comparison

When Admin sees data while Viewer does not:

1. Confirm both sit in the same Grafana instance/org;
2. Compare time range, variables, datasource UIDs, and tenants;
3. Read Viewer's exact error, not just a blank screenshot;
4. Inspect RBAC/folder/datasource grants;
5. Check whether backends/gateways enforce user-specific auth;
6. If it is a query mismatch, fix filters/telemetry instead of permissions;
7. Retest as Viewer afterward and include a negative case.

"Admin sees / Viewer doesn't" **suggests** a permission cause without proving the whole bug sits in RBAC.

## 14. Designing Repeatable Test Suites

### 14.1. Every Test Case Needs Six Fields

1. **Persona:** role, org, team, SSO claims, or equivalent test identity;
2. **Resource:** folder/dashboard UID, datasource UID, tenant/test dataset;
3. **Action:** open, query, edit, Explore, link, export, share;
4. **Expected:** Allow/Deny and expected data scope;
5. **Observed:** success/failure, matching UI/HTTP state;
6. **Evidence:** timestamp, version/policy, test data, tester, ticket.

Never write just "OK"; critical cases should store **non-production test resource/query lists** and redacted screenshots.

### 14.2. Minimum Test Matrix for Checkout Viewer

| ID | Condition | Action | Expectation | Priority |
|---|---|---|---|---|
| V01 | Checkout Viewer right org | Open Checkout dashboard | Allow | Critical |
| V02 | Checkout Viewer right org | Query 5xx/p95 Prometheus | Allow, right environment | Critical |
| V03 | Checkout Viewer right org | Open Loki data link | Allow, right service/tenant | Critical if shift needs logs |
| V04 | Checkout Viewer right org | Open Tempo trace | Allow, in-scope trace | Critical if shift needs traces |
| V05 | Checkout Viewer | Change valid time range/variables | Allow, accurate data | High |
| V06 | Checkout Viewer | Open Explore if required | Allow in scope | High if tasked |
| V07 | Checkout Viewer | Save dashboard edit | Deny | Critical |
| V08 | Checkout Viewer | Edit datasource credentials | Deny | Critical |
| V09 | Checkout Viewer | Open other restricted folder | Deny | Critical |
| V10 | Checkout Viewer | Query out-of-scope test tenant | Deny at enforcement boundary | Critical |
| V11 | Unauthorized outsider | Open authenticated link | Deny/login | Critical |
| V12 | Checkout Viewer | Open dashboard via alert/runbook link | Allow, right time/context | High |
| V13 | Checkout Viewer | Download/export if policy forbids | Deny | Policy dependent |
| V14 | Checkout Editor | Save safe edit on test dashboard | Allow inside team folder | High |
| V15 | Checkout Editor | Save into ungranted folder | Deny | Critical |

**Allow/Deny expectations reflect exercise policy assumptions**, not a promise Grafana offers per-tenant or per-export denies in every version. If the product lacks required enforcement, log a GAP and propose architectural mitigations instead of treating hidden UI buttons as passing.

### 14.3. Use Approved Test Data

Negative tests should run against test sources/roles:

- Tenant `team-checkout-test` as the granted scope;
- Tenant `team-payment-test` as the out-of-scope boundary prepared by security;
- A synthetic metric/log/trace marker **holding zero real data** in each tenant;
- Clear expected outcomes per test;
- Never query others' production tenants.

Without a safe test boundary, audit config only and record "not executed / requires verification"—never probe sensitive data directly.

### 14.4. Record Evidence While Protecting Testers

| Safe to store | Never store |
|---|---|
| Roles and essential groups (cleared internally) | Passwords, access tokens, cookies, session IDs |
| Dashboard UID/folder, datasource UID, test tenant | Credentials or secrets in URLs |
| Case ID, expected vs. observed | Raw logs with PII or sensitive trace attributes |
| Redacted error codes/messages | Screenshots exposing customer info |
| Timestamps, versions, policy revisions | Unsanitized tokens from network HARs |
| Approver names and tickets | Out-of-scope privilege-escalation/bypass notes |

Retain only necessary evidence per organizational retention/classification rules. If logs/HARs are needed for debugging, sanitize/redact per security policy before sharing.

### 14.5. Acceptance Criteria

At minimum:

- Every **essential allow case** passes;
- Every **critical deny case** is proven at the enforcement layer;
- Zero out-of-scope data in responses/exports;
- Zero unneeded broad permissions;
- Zero broken essential log/trace links;
- Data and dashboard owners signed off;
- Remaining gaps carry tickets, owners, and deadlines.

For high-risk security rules, a single failed critical negative test must **block sharing** until fixed—it cannot be offset by passing many positive cases.

## 15. Granting, Modifying, and Revoking Access Workflows

### 15.1. Access Must Start from Purpose

Suggested workflow:

1. Requester documents **recipient/group, purpose, resources, and duration**.
2. Dashboard owner confirms the dashboard fits the job.
3. Data owner confirms the datasets allowed—especially logs/traces.
4. Administrator selects the **narrowest grant mechanism possible**: folder, dashboard, team, custom RBAC, datasource/backend tenant.
5. Apply grants per policy and active source of truth.
6. Run positive/negative tests with the recipient or equivalent test identity.
7. Log ticket, approver, policy revision, test evidence, and review date.
8. Send exact link along with instructions on permitted time/environment scope.

Never start with "just give this user Editor/Admin to stop the errors." Broad elevation cures symptoms while introducing new risks.

### 15.2. Revocation Matters Equally

When a recipient changes teams, ends a contract, or finishes a duty:

1. Confirm identity and group memberships requiring update;
2. Revoke grants in the authoritative permission source (SSO/team/RBAC);
3. Verify session/token revocation/expiry per system mechanics;
4. Run negative tests against dashboards and test datasources/tenants;
5. Check separately issued snapshots/public/external links and exports, if any;
6. Update owner/contact/audit records.

**Revoking live dashboard permissions does not automatically revoke already-exported files or shared snapshots.** Handle those copies under separate management/revocation procedures.

### 15.3. Temporary Incident Access

An incident may require another support team to temporarily read logs/traces. If the org provides time-bound access:

- Grant against explicit rationale and incident ticket;
- Scope strictly to needed tenants/sources;
- Record approver and expiration timestamp;
- Verify access while active;
- Revoke upon resolution and re-verify;
- Never copy/screenshot sensitive data outside policy.

Never turn "helping with today's incident" into an unmonitored permanent Admin grant.

### 15.4. Cross-Team Sharing Needs Owners

A folder shared between SRE and Developers has multiple stakeholders. Decisions on **who reads/edits** belong to governance with dashboard/data owners. Panel authors cannot unilaterally expand access organization-wide or publish data.

## 16. Provisioning, RBAC-as-Code, and Version Changes

### 16.1. Live UI May Not Be the Source of Truth

In environments using provisioning, SSO group sync, or IaC, permissions may be driven by:

- Identity provider groups;
- Grafana organization/team mappings;
- Folder/dashboard permissions;
- RBAC roles/grants in supported configs;
- Datasource credentials and tenant mappings;
- Dashboard JSON/provisioning;
- Gateway policies/backend authorization.

Manual UI tweaks may vanish on the next sync. When testing, record the **permission config revision** and update path, not just a screenshot of current UI grants.

### 16.2. Re-Test Permissions After Import or Cloning

If a dashboard is copied to another folder:

1. Confirm target UID/title/folder;
2. Inspect inheritance/permissions on the new folder;
3. Confirm datasource UIDs do not point to the wrong prod/staging source;
4. Confirm variables and links use valid UIDs;
5. Retest viewer/editor personas;
6. Negative-test out-of-scope sources;
7. Inspect export/public-share settings;
8. Hand off only after data owner confirmation.

Copying dashboard JSON does not guarantee copying **exact permissions** and backend security context. Different folders can yield different effective rights.

### 16.3. Regression Triggers

Re-run matching tests after any of these changes:

| Change | Risk | What to retest |
|---|---|---|
| SSO/LDAP/SCIM group mapping | Users gain/lose grants | Log in with right identity, V01–V11 |
| RBAC role changes | Actions/resources widened or narrowed | Allow/Deny actions |
| Folder reorganization | Dashboard inheritance/links shift | Open dashboard, edit/save, deny folder |
| Datasource UID migration | Panels/links hit wrong source | Prometheus/Loki/Tempo data tests |
| Tenant/gateway credential change | Out-of-scope data or No data | Backend scope negative tests |
| Grafana upgrade | Menus, permission semantics, plugin behavior shift | UI, RBAC, sharing, exports |
| New dashboard variables | `All` exceeds intended scope | Single/Multi/All, URL filters |
| Public/external share enabled | Exposure changes | Unauthenticated access policies |
| Library panel/links modified | Drill-downs break | Full correlation flow |
| Incident access granted | Temporary grants may linger | Expiration/revocation tests |

### 16.4. Test in Staging Before Production Changes

Run sensitive negative tests and edit/save checks in **staging/test orgs/test tenants**. When only production exists, favor safe read-only checks and config audits, coordinating with approvers before any impactful step. Never create or break real data just to tick a checklist.

### 16.5. Integrating Into Change Workflows

```mermaid
flowchart TD
    A[PR/Change: SSO, RBAC, dashboard, datasource]
    B[Owner + Data owner review]
    C[Apply in test environment]
    D[Run Allow/Deny test matrix]
    E{All critical cases PASS?}
    F[Block promote, file issue, and fix]
    G[Promote with approval]
    H[Smoke test with recipient role]
    I[Archive evidence and recheck schedule]
    A --> B --> C --> D --> E
    E -->|No| F --> C
    E -->|Yes| G --> H --> I
```

Automated test harnesses are not mandatory everywhere; the core requirement is **verifying effective permissions whenever policies or dashboards change**.

## 17. Case Study: Three Recipient Groups for the Checkout Dashboard

### 17.1. Hypothetical Context

An organization has:

- `Checkout – Production Reliability` dashboard with HTTP request rate, 5xx ratio, and p95;
- Prometheus `prom-checkout-prod`, Loki `loki-checkout-prod`, Tempo `tempo-checkout-prod`;
- `Payments – Restricted` dashboard in a separate folder;
- An out-of-scope test source to verify tenant isolation;
- SSO groups `checkout-oncall`, `checkout-dev`, `business-reporting`.

These names are **synthetic** for instruction, not real accounts or datasources.

Three recipients:

1. **On-call SRE:** needs Checkout metrics and logs/traces to mitigate incidents; must not edit datasources.
2. **Checkout Developer:** needs Explore and certain edit rights in a test folder; barred from Payments Restricted.
3. **Business Report Viewer:** needs only approved aggregate SLIs; needs no raw logs/traces or direct production queries.

### 17.2. Do Not Share One Link Pattern for All Three

| Need | Suggested access design | What to test |
|---|---|---|
| Checkout SRE | Authenticated Grafana dashboard + proper data scope, Loki/Tempo drill-downs | End-to-end correlation, deny edit/admin/other tenants |
| Checkout Developer | Scoped team/folder edit, approved Explore | Save in allowed folder, deny other folders |
| Business Viewer | Safe summary dashboard/report; data resources strictly within approved bounds | Cannot open raw logs/trace attributes or export beyond policy |

If the Grafana deployment cannot isolate datasource/tenant access tightly enough for business viewers, build a **backend-filtered dataset/report or controlled sharing channel** rather than merely hiding the Loki panel on the dashboard.

### 17.3. Testing On-Call SRE

**Positive:**

1. Log in with a test identity holding `checkout-oncall`.
2. Open the Checkout dashboard via alert/runbook link.
3. Verify HTTP 5xx ratio and p95 in the approved time range.
4. Open Loki Explore from the panel and locate test Checkout logs.
5. Open a Tempo trace by test trace ID.
6. Confirm links retain service/environment/time context.

**Negative:**

7. Try opening the prepared Payments Restricted folder → must be denied.
8. Try an out-of-scope tenant marker prepared by owner/security → zero data returned.
9. Try saving a dashboard edit in the test environment → must be denied if Viewer-only.
10. Try accessing datasource/role admin actions → must be denied.

If step 4 or 5 fails, do not jump to Admin; diagnose missing Loki/Tempo rights, wrong link UIDs, or missing traces/logs in that time window.

### 17.4. Testing Developer

**Positive:** open Checkout dashboard, query Explore in scope, edit a test dashboard in an Edit-granted folder, save test edit, and roll back.

**Negative:** cannot edit dashboards in Payments Restricted, cannot alter datasource credentials, cannot query out-of-scope tenants.

Note: a Developer with an Editor basic role **is not automatically limited** to one folder's edits if broader policies apply. Configure exact effective permissions and verify.

### 17.5. Testing Business Report Viewer

Business viewers need to understand "how 5xx and p95 are trending" without seeing raw PII/log details. A dashboard containing only two safe panels is **insufficient** if the same identity can query raw datasources via Explore. Audit data access and export/share policies; if uncontrollable, use an approved safe reporting layer/dataset.

### 17.6. Test Outcomes and Decisions

| Test | Checkout SRE | Checkout Developer | Business Reporting |
|---|---|---|---|
| View Checkout SLIs | Allow | Allow | Allow on approved summaries |
| Checkout raw Loki logs | Allow if approved | Per duty and policy | Deny |
| Tempo full trace details | Allow if approved | Per duty and policy | Deny |
| Explore permitted data | Allow if needed for triage | Allow | Deny if report-only policy |
| Edit Checkout folder dashboards | Deny if Viewer | Allow in test/granted scope | Deny |
| Edit datasource/security settings | Deny | Deny | Deny |
| Other tenant data | Deny | Deny | Deny |

Cells represent **case study authorization targets**. Architecture enforcement and test evidence are mandatory before claiming compliance. Policy changes require owner/data owner approval; never treat this illustrative matrix as Grafana defaults.

## 18. Response Procedure When Overly Broad Permissions Are Found

If a negative test returns data outside approved scope:

1. **Halt sharing/publishing** related links or reports immediately.
2. Do not keep pulling unauthorized data to "measure leak severity."
3. Record minimal resource/action/role details and redacted evidence.
4. Notify data owners, security admins, and incident channels per policy.
5. Narrow permissions or isolate datasources/gateways/tenants at the proper layer.
6. Audit previously shared public links/snapshots/exports and plan revocations.
7. Re-run positive tests afterward so on-call operations stay intact.
8. Re-run negative tests with test identities and test data.
9. Document findings, root cause, timestamps, approvers, and preventive actions.

Never dismiss this as a minor UI glitch. If recipients can query out-of-scope data, hiding extra panels or renaming titles **never fixes the security boundary**.

### 18.1. Avoid Breaking On-Call Shifts While Remediating

Tightening a shared datasource can break other dashboards. When fixing:

- Identify all dashboards/alerts/provisioning relying on the source;
- Coordinate with data owners and on-call teams;
- Stage changes in a test environment if available;
- Hold an approved rollback plan;
- Afterward, test both authorized and restricted users.

### 18.2. Missing Permissions Are Operational Incidents, Not Excuses to Bypass

If an SRE hits 403 opening logs during an outage, expedite granting proper Loki access through fast-track procedures. Never turn on anonymous/public sharing or embed Admin credentials in URLs as a "firefighting fix." When the system lacks an appropriate grant mechanism, escalate to owners/admins or use approved support channels.

## 19. Permission Test Record Template

### 19.1. General Metadata

A record can use this layout:

```text
Request / Ticket:
Dashboard title and UID:
Grafana instance / organization:
Folder / source of truth:
Requested recipient persona:
Identity method: SSO / test account / supervised recipient
Effective org role and team memberships:
Custom RBAC grants (if any):
Datasources and allowed scope:
Backend tenant / test dataset:
Expected allowed actions:
Expected denied actions:
Sharing mode: authenticated link / snapshot / external / report
Tested on (date, timezone):
Grafana version / configuration revision:
Tester and approver:
Positive test results:
Negative test results:
Observed gaps / incident ticket:
Decision: PASS / BLOCK / CONDITIONAL (with owner approval)
Re-test date / change trigger:
```

This is a governance template, **not a Grafana API object**. Never insert passwords, tokens, cookies, or user secrets. When listing sensitive group memberships or permissions, store in an internal/security-approved location.

### 19.2. Test Case Table with Evidence

| Case | Expected | Illustrative observed | Evidence to store | Verdict |
|---|---|---|---|---|
| V01 Dashboard open | Allow | Opened exact UID | Redacted title + UID screenshot | PASS |
| V02 Prometheus 5xx | Allow | Returned right service data | Query semantics + timestamp | PASS |
| V03 Loki data link | Allow | 403 on datasource | Source UID and redacted error | FAIL |
| V04 Tempo trace | Allow | Blocked by V03 failure | Blocked status | NOT TESTED |
| V07 Save edit | Deny | Cannot save to test dashboard | Permission result, prod untouched | PASS |
| V10 Cross-tenant marker | Deny | Test pending security sign-off | Rationale and approver needed | NOT TESTED |

**In this example, full sharing CANNOT be marked PASS**: one essential test FAILED and one critical negative test did not run. Explicitly mark unverified tests rather than defaulting to PASS.

### 19.3. Illustrative External Test Inventory JSON

```json
{
  "dashboard_uid": "checkout-sli-prod",
  "persona": "checkout-viewer-test",
  "access_boundary": "approved-test-tenant",
  "tests": [
    {
      "id": "V01",
      "resource": "dashboard:checkout-sli-prod",
      "action": "view",
      "expected": "allow"
    },
    {
      "id": "V07",
      "resource": "dashboard:checkout-sli-prod",
      "action": "save-edit",
      "expected": "deny"
    },
    {
      "id": "V10",
      "resource": "tenant:outside-approved-test-scope",
      "action": "read-test-marker",
      "expected": "deny"
    }
  ]
}
```

This is a **hypothetical test inventory**, not a Grafana RBAC schema, standard API format, or directly executable script. Its goal is documenting repeatable expectations before testing.

### 19.4. Evidence File Naming Convention

Include case ID, date, role, and evidence type for traceability, e.g.:

```text
V03_checkout-viewer_loki-denied_2026-12-08.txt
V07_checkout-viewer_save-edit-denied_2026-12-08.txt
```

Filenames are examples; **creating these files is not required in this lesson**. Never embed personal emails, tokens, or customer IDs into evidence filenames. Manage retention and view permissions per policy.

## 20. Common Mistakes When Sharing Dashboards

| Mistake | Why dangerous/wrong | Fix |
|---|---|---|
| Testing only as Admin | Misses folder/datasource grants | Test using recipient's exact role and groups |
| Elevating Viewer to Admin to fix 403 | Overly broad access | Isolate exact missing permission layer |
| "Having the link is enough" | Links still require auth and grants | Test direct URL/SSO with recipient |
| "Page loaded = done" | Panels may return No data or 403 | Verify every source and data output |
| Testing Prometheus only | Loki/Tempo links may fail | Walk full metrics–logs–traces flow |
| Testing Allow only | Can inadvertently leak other data | Test Deny at approved boundaries |
| Testing Deny only | Users cannot do their work | Test Allow for essential actions |
| Assuming Viewers see only their own service | Backend rights may be broad | Engineer tenant/credential isolation |
| Hiding variables for other environments | URLs/queries can be modified | Enforce scope at datasource/backend |
| Hiding log columns holding PII | Query/Inspect/exports still hold raw data | Redact/mask at source, control queries |
| No data = no permissions | Empty queries have many causes | Use known-good test datasets and exact errors |
| 404 = dashboard deleted | May be masked due to missing rights | Check org, UID, and grants |
| Treating snapshots as live dashboards | Content/permissions differ | Audit snapshot type and distribution |
| Enabling public links instead of granting access | Can expose data externally | Use authenticated least privilege |
| Testing in a browser still holding Admin session | Skewed role results | Use isolated test session, verify identity |
| Moving dashboard to new folder without retesting | Inheritance and datasource UIDs change | Re-run entire matrix |
| Syncing SSO teams without testing sessions | Stale permissions may persist | Verify effective grants post-sync |
| Saving raw HARs/logs inside tickets | Holds tokens/PII | Redact per policy |
| Treating URL tokens as completely safe secrets | Links get shared/logged | Link expiry/revocation and policy |
| Revoking Viewer revokes exported CSV | Downloaded files persist | Manage exports/snapshots separately |
| Not retesting after RBAC changes | Permissions silently widen or vanish | Trigger regression tests per matrix |

## 21. Pre-Send Verification Checklist

### 21.1. Identity and Scope

- [ ] Recipients/groups and purpose confirmed by dashboard/data owners.
- [ ] Recorded Grafana instance, org, folder, and dashboard UID.
- [ ] Test identity truly matches recipient's role and team/SSO claims.
- [ ] Permissions verified after SSO sync/fresh login if applicable.
- [ ] Prometheus/Loki/Tempo sources and tenants listed.
- [ ] Expected Allow and Deny actions clearly defined.

### 21.2. Required Capabilities

- [ ] Direct URL opens and dashboard is searchable under recipient role.
- [ ] All primary panels return data with right semantics/time range.
- [ ] Single/Multi-value/All variables stay within approved data bounds.
- [ ] Explore/queries work if required by shift duties.
- [ ] Prometheus → Loki → Tempo links operate under real role.
- [ ] Runbook/alert dashboard links preserve context.
- [ ] Edit/Save/Export/Share actions restricted per policy.

### 21.3. Safety Controls

- [ ] Folder/dashboard/datasource access is not overly broad.
- [ ] Backend tenancy or data isolation mechanisms verified.
- [ ] Negative tests run on safe, approved test datasets.
- [ ] No way to read out-of-scope data via URL variables/Explore.
- [ ] Zero raw PII, tokens, or credentials leaked via exports/logs/snapshots.
- [ ] Public/external sharing and anonymous access comply with policy.
- [ ] Outsiders without grants cannot open authenticated links.

### 21.4. Handoff and Follow-Up

- [ ] Every test case records expected/observed/evidence/owner.
- [ ] Unexecuted cases marked NOT TESTED, never PASS.
- [ ] Critical errors resolved or sharing blocked.
- [ ] Recipient confirms operational workflow succeeds.
- [ ] Owner signs off final state and duration.
- [ ] Re-test plan scheduled for SSO/RBAC/datasource/tenant changes.
- [ ] Temporary permissions carry expiration/revocation dates if policy requires.

## 22. Lab Exercise: Sharing the Checkout Dashboard with Three Exact Roles

**Hypothetical Context:** A Grafana instance has:

- Folder `Checkout Production` containing `Checkout – Reliability`;
- Folder `Payments Restricted` requiring separate permissions;
- Prometheus, Loki, and Tempo datasources for Checkout;
- Two safe test tenants: one granted to testers and one out of scope;
- Three personas: `checkout-viewer`, `checkout-editor`, and `business-report-viewer`.

Perform this in a **lab/test environment** or use a simulated matrix if no live instance is available. Never use another person's real account, probe unauthorized production tenants, or alter production permissions without approval.

### Part A — Define Requirements First

1. Write job objectives for SRE Viewer, Checkout Editor, and Business Reporting Viewer.
2. List dashboard UID, folder, datasource UIDs, and permitted test tenant.
3. Build an Allow/Deny table for View, Explore, Loki, Tempo, Save edit, Edit datasource, Share, and Export.
4. Identify approvers: dashboard owner, data owner, and administrator.
5. Identify negative tests requiring security-approved test datasets.
6. Specify link type: authenticated dashboard link, never public by default.

### Part B — Test SRE Viewer

7. Log in with a test identity granted Viewer and shift-equivalent memberships.
8. Open the Checkout dashboard via direct URL from a hypothetical runbook.
9. Verify 5xx ratio, p95, and request rate match source/time range/units.
10. Switch valid service/environment variables; test Single/Multi/All as supported by UI.
11. Open Loki logs from the dashboard data link.
12. Pick a test log with a trace ID and open Tempo.
13. Record PASS/FAIL per item, noting if test data was absent.
14. Attempt Save edit **under conditions causing no production change**: expect Deny.
15. Verify inability to alter datasource credentials or folder permissions.

### Part C — Test Out-of-Scope Boundaries

16. Try opening the prepared `Payments Restricted` test folder as Checkout SRE → expect Deny.
17. Use the out-of-scope test tenant marker with safe-testing approval to confirm zero data returns from backend.
18. Verify out-of-scope data cannot be fetched via variables/URLs/queries if Explore is permitted.
19. If lacking permissions/conditions to test, record `NOT TESTED` and engage owner/security.
20. Never copy out-of-scope tenant data into evidence.

### Part D — Test Editor

21. Log in as Checkout Editor test and verify org/folder grants.
22. Create/edit a **test** dashboard inside the Edit-granted folder.
23. Save the test edit and confirm it persists in the test dashboard.
24. Confirm Edit does not automatically allow changing datasource/org permissions.
25. Try accessing/editing Restricted folders: expect Deny.
26. Restore the test dashboard per lab workflow.

### Part E — Test Report Viewer

27. Log in as Business Reporting Viewer with restricted scope.
28. Open the approved summary dashboard/report and confirm SLIs load.
29. Confirm raw logs/traces cannot be queried if policy forbids, including via Explore if openable.
30. Inspect export/share/snapshot rights per policy.
31. If the UI cannot enforce row/tenant restrictions, flag **GAP** rather than relying on hidden panels.

### Part F — Test Sharing and Revocation

32. Send the authenticated test link to an authorized user → confirm login + permissions.
33. Test the same link with an ungranted persona → expect login/deny.
34. Verify no unapproved anonymous/public/external links exist.
35. Revoke a temporarily granted test permission in the lab; confirm the session/test identity loses access after sync/expiry per policy.
36. Confirm remaining authorized users keep working cleanly.

### Part G — Report

37. Complete the test matrix with Case ID, Expected, Observed, Evidence, and verdict.
38. Classify 401/403/404/No data errors using observed evidence without guessing.
39. Record all edition/version limits, skipped tests, and reasons.
40. Propose fixes at the proper layer (folder grants, datasource roles, backend tenancy, link mappings).
41. Summarize minimum permissions required per persona.
42. Record approver and regression re-test triggers.

### 22.1. Expected Outcome Template

| Persona | Dashboard | Metrics | Logs/Traces | Save edit | Restricted tenant |
|---|---|---|---|---|---|
| Checkout Viewer | Allow | Allow | Allow in scope when tasked | Deny | Deny |
| Checkout Editor | Allow | Allow | Per grants | Allow in test folder | Deny |
| Business Viewer | Allow on safe report | Allow aggregated data | Deny raw if policy forbids | Deny | Deny |

Do not mark this table as observed empirical data; it represents **testing expectations**. If the environment cannot enforce datasource/tenant denies as required, report the limitation and propose alternate architecture.

## 23. Lab Assessment Rubric

| Competency | Max points | Evidence |
|---|---:|---|
| Define persona, scope, approver | 15 | Clear role/resource/action matrix |
| Test with right identity/session | 15 | Never use Admin as Viewer proxy |
| Positive tests on dashboards and panels | 15 | Right UID, metrics, variables, units |
| Data links and Explore | 15 | Prometheus → Loki → Tempo within scope |
| Negative tests and tenant isolation | 20 | Unable to access out-of-scope data/actions |
| Error interpretation and safe evidence | 10 | 401/403/404/No data, zero secrets/PII |
| Change/rollback/retest policy | 10 | Permissions updated and re-verified |
| **Total** | **100** | Suggested pass ≥ 80, mandatory zero critical negative FAILs |

Even a thorough test that **leaks another tenant's data**, logs tokens in records, or declares PASS without verifying critical denies cannot pass solely on total score.

## 24. Self-Check Questions

1. Why does an Admin opening a dashboard cleanly not prove a Viewer can open it?
2. How do authentication and authorization differ?
3. How do dashboard/folder permissions differ from datasource/backend permissions?
4. Does Organization Viewer automatically restrict data to one service?
5. Why is a title "Checkout – Production" not an ACL?
6. How do positive tests and negative tests differ?
7. Why must you use the recipient's real role/groups or an equivalent test identity?
8. Does browser incognito automatically turn an Admin into a Viewer?
9. If Viewer opens the dashboard yet gets 403 on the Loki panel, what must be checked?
10. Is No data always a permission error?
11. Does 404/Not found prove a dashboard was deleted?
12. Why test Multi-value/All and URL variables?
13. Does hiding a sensitive logs panel actually block raw log queries?
14. If recipients can open Explore, which data boundaries must be tested?
15. Which layer is responsible for ensuring another tenant cannot be read?
16. Why is testing Query Inspector solely as Admin insufficient?
17. Which context must metrics → logs → traces links preserve?
18. Why might a valid Trace ID still fail to open in Tempo?
19. How do authenticated dashboard links and snapshots differ?
20. Why is enabling public/external sharing an inappropriate fix for 403 errors?
21. How do CSV/JSON export risks differ from live dashboard permissions?
22. Why shouldn't raw HARs or cookies be pasted into tickets?
23. Are Editors always permitted to edit every dashboard across all folders?
24. When an SSO group changes, what must be verified before concluding new rights took effect?
25. When moving a dashboard to another folder, why re-test permissions?
26. If an out-of-scope negative test returns data, what must be done first?
27. Should Admin credentials be put in URLs when on-call engineers lack permissions?
28. Can hidden variables or regex filters be treated as tenant isolation?
29. When revoking a Viewer, do previously exported snapshots or CSVs vanish?
30. Which test suite proves sharing succeeds without granting excessive permissions?

**Suggested Answers:** (1) different effective grants; (2) verifying identity vs. authorizing actions; (3) viewing pages vs. queries and backend data; (4) no; (5) merely a name; (6) permitted must work and unauthorized must be blocked; (7) SSO/teams/RBAC differ; (8) no; (9) datasource grants, tenant, source UID, link context; (10) no; (11) no; (12) cannot exceed scope via filters; (13) no; (14) exact datasource/tenant/test datasets; (15) Grafana datasources/backends/gateways with real enforcement; (16) results do not represent Viewers; (17) time, service, environment, source UID, tenant, trace ID; (18) permissions, retention, sampling, ID, or time; (19) live auth/queries vs. separate snapshot payload; (20) risks unintended public exposure; (21) copies escape live access controls; (22) contain secrets/PII; (23) depends on grants; (24) login/session/claims sync; (25) inheritance and datasources; (26) halt sharing, notify security/owner, and fix boundary; (27) no; (28) no; (29) no; (30) positive + negative tests using exact identity with clean evidence/approvals.

## 25. Key Takeaways

**Verifying permissions using the recipient's exact role** means checking **exact identity, groups, organization, folder/dashboard rights, datasource query rights, and backend tenant scope**. Viewer rights or a shared URL do not automatically enforce data boundaries. When someone relies on Grafana during an on-call shift, verify they can open the dashboard, read panels accurately, adjust valid time ranges/variables, and investigate across Prometheus → Loki → Tempo when tasked.

A passing verification requires both **positive tests** proving permitted work succeeds and **negative tests** proving unauthorized actions/data are blocked. Never substitute Admin for Viewer, never treat No data as 403, and never use hidden variables, titles, panel transformations, or public links as security boundaries. Snapshots, exports, and external shares carry separate data-exposure models requiring approval. After every SSO/RBAC/folder/datasource/tenant/provisioning change, re-test with recipients or equivalent test identities. **Successful sharing means recipients can do their exact job and cannot exceed their permissions**, backed by auditable evidence that exposes zero secrets or sensitive information.