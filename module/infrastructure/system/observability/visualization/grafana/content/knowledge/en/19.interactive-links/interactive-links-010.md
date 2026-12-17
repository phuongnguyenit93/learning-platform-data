# Restricting Actions by Permissions, Blast Radius, and Panel Capabilities

## 1. Why Can a Button on a Dashboard Be Riskier Than a Link?

A monitoring dashboard might only exist to view **requests/s**, **HTTP 5xx (%)**, **p95 latency**, and logs. Yet once **actions** are added, viewers can send HTTP requests from panels to APIs capable of creating tickets, acknowledging incidents, altering configurations, or triggering operational workflows. The interaction's nature changes fundamentally: from **reading data** to **asking the system to do something**.

Consider an SRE team monitoring the `checkout` service in production:

- Prometheus shows HTTP 5xx rising.
- Loki has `upstream timeout` logs.
- Tempo inspects spans of requests carrying `trace_id`.
- A Table lists `service`, `environment`, `instance`, `health_state`, and `last_seen`.
- An action labeled **“Restart”** sits beside every row.

If the action reads `service=checkout` without strictly controlling `environment`, it could hit all of production instead of one instance. If the backend skips permission checks, anyone capable of issuing requests could exceed the scope intended by the dashboard author. If row data is stale, the action might target an instance that no longer exists or was already replaced by a newer version.

Therefore, **“Restricting Actions by Permissions, Blast Radius, and Panel Capabilities”** demands three independent questions:

1. **Who is authorized to execute it?** Permission to view a dashboard, see a button, send an HTTP request, and be accepted by the API can all differ.
2. **How far does one execution reach?** A single log event, an alert annotation, one instance, one service, one cluster, or all of production?
3. **Does the panel actually support the right action?** Not every visualization supporting data links also supports actions, and not every version supports the same methods/connections.

This lesson belongs to the **Interactive Links** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module guides designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources, using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents.

### Expected Outcomes

After this lesson, learners can:

- Distinguish **data link**, **panel action**, and **Grafana Alerting**.
- Assess **visualization support** before designing an action.
- Choose suitable action types and HTTP methods, understanding the limits of Direct from browser vs routing through a data source.
- Build a permission matrix across **user × action × target × environment**.
- Design backends that cap blast radius, validate inputs, authenticate, enforce approvals, and log audits.
- Prevent bad fields/variables/mappings from aiming requests at the wrong targets.
- Run **read-only/dry-run** labs without mutating production.
- Test success, denial, stale data, No data, connection errors, and per-version panel behavior.

> **Supreme principle:** **Never treat hiding buttons, renaming variables, setting default filters, adding confirmation dialogs, or panel restrictions as backend authorization.** The server receiving the action must independently authenticate and authorize the exact target, scope, and operation.

## 2. Data Link, Action, and Alert Rule Are Three Distinct Mechanisms

| Mechanism | Primary operation | Can mutate state? | Primary controls |
| --- | --- | --- | --- |
| **Dashboard/panel/data link** | Open URL, dashboard, or Explore | By design should be **navigation**; an external URL can still cause side effects if the target system is poorly designed | Destination permissions, URL, variables, and context |
| **Visualization action** | Issue HTTP request with method/URL/headers/body and variables per panel capability | **Possibly**, depending on endpoint | Execution permissions, backend authz, scope, validation, confirmation, audit |
| **Grafana Alerting** | Evaluate conditions on schedule, fire alerts/notifications per policy | Not a user panel-click action; receivers or workflows may follow up | Evaluation, notification policies, contact points, and rule permissions |
| **Dedicated automation/runbook** | Execute multi-step workflows | Possibly | Approvals, RBAC, workflow engine, audit, and rollback |

One panel can contain both a data link to open logs and an action creating an investigation request. However, **putting a link to a state-changing endpoint** to bypass action restrictions is unsafe: ordinary links can be reopened, preloaded, shared, or visited outside confirmation context.

Recommended usage examples:

- **“View trace”** → data link, opening Tempo by trace ID.
- **“Open runbook”** → panel link.
- **“Run read-only health check”** → GET action only if the API genuinely causes zero mutations.
- **“Create intervention request”** → POST action to a workflow server with authz, scope, audit, and approvals.
- **“Restart production”** → should not be sent straight from a dashboard in demo style; use an authorized change-management system with independent confirmation and scope enforcement.

## 3. Path of an Action from Panel to Backend

```mermaid
flowchart LR
    A["Viewer<br/>role and login session"] --> B["Grafana panel<br/>visualization/action config"]
    B --> C["Interpolate fields, labels,<br/>variables, inputs"]
    C --> D{"Connection"}
    D -->|"Direct from browser"| E["HTTP request<br/>from browser"]
    D -->|"Via configured data source"| F["Request via<br/>authorized data source/plugin"]
    E --> G["API gateway / workflow<br/>authn + authz"]
    F --> G
    G --> H{"Action, target, scope,<br/>preconditions valid?"}
    H -->|No| I["Reject: 400/401/403/409...<br/>audit"]
    H -->|Yes| J["Read-only / dry-run<br/>or controlled workflow"]
    J --> K["Audit, outcome, state"]
```

**Architectural note:** Not every Grafana version allows routing through a data source. Current docs list **Direct from browser** or **routed through a configured data source**; routing via Infinity data source was introduced under feature flag `vizActionsAuth` and can depend on version, installation, or plugins. Verify your actual deployment rather than assuming every request is signed with a Grafana token.

The most critical checkpoint is the **server-side API gateway/workflow**, because client-sent data can be altered, replayed, or crafted outside the dashboard.

## 4. Controlling Permissions Across Three Distinct Layers

### 4.1. Layer 1 — Who Can View and Edit the Dashboard?

Grafana distinguishes permissions for organizations, folders, dashboards, and data sources by version/tier/role.

- Users with **Edit** permissions can modify queries, titles, and action configs if policy allows.
- Users with **View** permissions do not automatically hold rights to run sensitive actions just because they can read metrics.
- Actions may be hidden or disabled for specific roles in certain versions.

For example, the **Grafana 12.2** release note for actions authentication via Infinity stated that **Viewers do not see or execute actions in that feature context**. That reflects a specific release/feature note, **not an immutable guarantee across every version, edition, and plugin**.

### 4.2. Layer 2 — Who Can Trigger the Request from the UI?

If the UI shows **Add action** and allows clicking, that only indicates the **panel supports interactivity** in the current session. It does not confirm the user is authorized to affect the target.

The exact same user can:

- Open the dashboard.
- See the action button.
- Yet be rejected by the endpoint with `403 Forbidden`.

That is the **expected behavior** when backend permissions deny access. Never treat `403` as a bug to work around by embedding static credentials in the URL.

### 4.3. Layer 3 — Does the API Accept the Operation?

A request reaching a workflow API must be evaluated by the backend at minimum for:

1. **Principal:** who is the authenticated identity?
2. **Action:** which operation type are they allowed to call?
3. **Target:** which service, instance, or ticket is targeted?
4. **Environment/tenant:** does it fall within their authorized domain?
5. **State:** is the target currently in an allowed state for changes?
6. **Policy:** are approvals, maintenance windows, or quotas required?
7. **Audit:** who requested it, under what correlation ID, and with what outcome?

**You cannot treat `var-environment=prod` or a Table's `owner_team` field as an authorization certificate.** Those values are merely input data and must be verified by the backend against authoritative sources.

## 5. Permission Matrix Required Before Allowing Actions

Example hypothetical workflow system capabilities:

| Business role | Read metrics/logs | View dry-run | Create handling request | Approve | Execute production change |
| --- | --- | --- | --- | --- | --- |
| Dashboard viewer | Per source rights | Possibly, if permitted | Not by default | No | No |
| On-call operator | Yes | Yes | Yes, within assigned service/namespace | Per policy | Usually not directly |
| Service owner | Yes per service | Yes | Yes within ownership scope | Per policy | Possibly via approved workflow |
| Incident commander | Yes per incident | Yes | Yes | Per policy | Does not bypass controls by default |
| Workflow automation identity | Per system needs | Per policy | Not a human click | Per policy | Least privilege for approved operations only |

This matrix is a **learning design**, not built-in Grafana roles. It separates **seeing charts** from **mutating systems**.

### 5.1. Authorization Model Must Check Scope Too

An illustrative RBAC/ABAC rule:

```text
ALLOW create_investigation_request
  IF principal has capability "incident.request.create"
  AND target.environment in principal.allowed_environments
  AND target.service in principal.allowed_services
  AND incident_id belongs to target tenant
  AND action.scope <= policy.max_scope
DENY otherwise
```

Do not treat this as Grafana RBAC syntax. It is **pseudo-policy for an API backend**.

### 5.2. Why Checking Role Alone Is Not Enough

An operator permitted to create requests for `checkout` in staging is **not automatically** permitted for `payment` in production. Authorization must evaluate:

\[
\text{Allow} = f(\text{principal},\text{action},\text{resource},\text{environment},\text{policy})
\]

Even two users holding the exact same role may be authorized for **two different sets of services**.

## 6. Visualization Capabilities: Having Data Links Does Not Guarantee Actions

Per Grafana **Data links and actions** docs, visualizations can support **data links** without necessarily supporting **actions**. Failing to check panel types leads to guides instructing “Add action” where the editor has no such button.

| Visualization | Data link | Action per current official reference list | Usage guidance |
| --- | --- | --- | --- |
| **Time series** | Yes | Yes | Pick series/point attached to request |
| **Table** | Yes | Yes | Pick exact field/row as target |
| **Bar chart** | Yes | Yes | Action attached to category/bar |
| **Candlestick** | Yes | Yes | Verify financial/series value semantics |
| **State timeline** | Yes | Yes | Pick state segment, check timestamps |
| **Status history** | Yes | Yes | Pick historical value cell |
| **Trend** | Yes | Yes | Test value context by field |
| **XY chart** | Yes | Yes | Test point–series correspondence |
| **Stat** | Yes | **Not on general list** | Use data link or another visualization; do not assume actions exist |
| **Gauge** | Yes | **Not on general list** | Do not mistake navigation links for actions |
| **Bar gauge** | Yes | **Not on general list** | Similar to Gauge |
| **Heatmap / Pie / Geomap** | Yes in supported versions | **Not on general list** | Check plugin/version before relying on it |
| **Canvas** | Yes | Has element-level action mechanism | Inspect element config and distinct behavior |
| **Other visualization plugins** | Depends on plugin | Depends on plugin | Read that specific plugin's docs |

This list reflects **current documentation**, not a rule across every version. In particular, Canvas has its own element-level action configuration, requiring checks on click/One-click behavior.

### 6.1. Verify Actual Capability Before Designing

1. Open the panel in Edit mode.
2. Check if **Data links and actions** appears.
3. Check whether **Add action** exists or only **Add link**.
4. Open Add action and check available methods/connections.
5. Check suggested variables when typing `$`.
6. Test on a test panel against a **read-only** endpoint.
7. Record Grafana version, visualization/plugin version, and feature settings.
8. If unsupported, switch the design to a supported Table/Time series or separate workflow; never invent unsafe workarounds.

## 7. Direct from Browser vs Routed Through Data Source: How They Differ

How an action sends requests directly affects CORS, identity, secrets, and authorization checks.

| Criterion | Direct from browser | Via configured data source when supported |
| --- | --- | --- |
| HTTP path | Viewer's browser sends request to URL | Plugin/data source may route request per configuration |
| CORS | Can be blocked by browser CORS policy | Can avoid certain browser CORS restrictions |
| Authentication | Docs label this the **unauthenticated** branch; do not assume Grafana injects bearer tokens | Can use configured data source credential mechanisms |
| Secrets | **Never** place tokens in client-side action URL/headers | Credentials managed in data source/appropriate secret store |
| Caller identity | Does not automatically become backend-trusted identity | Does not automatically carry per-user authz just because it goes via proxy |
| Backend policy | **Still mandatory** | **Still mandatory** |
| Audit | API must log trusted principal and context | API must log principal/workflow principal linked to requester |

A data source proxy holding strong server credentials **does not mean every Grafana viewer is authorized to use those credentials on every target**. If workflows run under a service credential, the backend must restrict allowed actions and reliably link to the requester or an independent approval.

### 7.1. Authentication via Infinity

Grafana Labs introduced **visualization actions authentication with Infinity data source** in **Grafana 12.2** (public preview) behind feature toggle `vizActionsAuth`. This model lets requests leverage a preconfigured connection.

In real environments, verify:

- Is the feature enabled/supported in your running version/edition/plugin?
- Who can configure and use that Infinity data source?
- Which permissions does the bound credential hold and how is it rotated?
- Can the backend distinguish the human requester from the service identity?
- Does the API enforce tenant/action/target limits independently?

Never configure broad admin tokens or cloud credentials in an action just to “make the demo easy”.

## 8. HTTP Method Is Not a Security Boundary

In the Add action dialog, general configuration docs mention **GET** and **POST**; visualization-specific guides may also list **PUT**. Actual choices **depend on version, panel, and connection path**, so use only methods supported by your editor and declared by the API.

### 8.1. GET: For Non-Mutating Queries

An ideal GET request only **reads data**, e.g.:

```http
GET /api/lab/v1/targets/checkout?environment=staging
```

The endpoint can return simulated status or allowed policies. Never use GET to restart, scale, delete, or mutate an object; links and external tools may prefetch or reload GET requests without intending mutations.

### 8.2. POST: Requesting Resource Creation or Workflow Start

A safe example in this lesson is **creating a preview of a request**, without applying changes:

```http
POST /api/lab/v1/action-previews
Content-Type: application/json

{
  "action": "preview_investigation",
  "target": {
    "environment": "staging",
    "service": "checkout"
  },
  "dry_run": true
}
```

This is a **hypothetical lab API contract**. It does not exist built into Grafana/Prometheus/Loki/Tempo. Without a mock service, only read the example—never fire requests at production.

### 8.3. PUT and Other Methods

Some panels/versions support PUT in the Action editor. **Do not** assume PUT automatically updates resources safely; the server must still authenticate, guard concurrency, and audit. Not every Grafana version supports PATCH/DELETE directly through visualization actions.

### 8.4. Never Infer Authorization from Method

Whether an endpoint uses GET, POST, or PUT, callers can still lack authorization. **Read-only GET** endpoints can return sensitive data; check view permissions too.

## 9. Scope and Blast Radius: How Far Does One Click Reach?

**Blast radius** is the extent of systems or data affected if an action is wrong, runs twice, hits the wrong target, or is abused.

| Scope level | Example | Relative risk |
| --- | --- | --- |
| **Read-only preview** | View target list by service | Low mutation risk; still carries info-disclosure risk |
| **Single workflow record** | Create draft lab ticket | Low if idempotent and audited |
| **Single specific instance** | Request check/annotation on one instance | Narrow, yet still requires unique instance ID |
| **One service/namespace** | Alter config across many pods of a service | Can affect live users |
| **One cluster/region** | Apply cluster-wide policy | Broad scope |
| **All of production / multi-tenant** | Command spanning all environments | Very high; unsuitable for simple direct action buttons |

A panel's color or urgency **is not a unit of scope**. A red 5xx Stat may display an aggregate across hundreds of instances, yet a “Restart” action cannot infer which instance to touch.

### 9.1. Risk Thinking Formula

A qualitative way to evaluate:

\[
\text{Risk} \propto \text{Impact} \times \text{Scope} \times \text{Misuse likelihood}
\]

This formula is only for discussing risk, not a calibrated quantitative model. As scope grows, strengthen controls: preview, approvals, rate limits, state checks, rollback, and audit.

### 9.2. Enforce Scope Directly in the API

A lab endpoint accepts only:

```json
{
  "action": "preview_investigation",
  "environment": "staging",
  "service": "checkout",
  "dry_run": true
}
```

The backend must reject:

- `environment="prod"` if lab allows only staging.
- `service="*"` or `service="All"` if actions allow only one service.
- Empty `namespace` if it is a required part of the resource ID.
- A `target_id` outside the caller's authorized scope.
- `dry_run=false` if the demo API permits previews only.

**Do not rely on the UI omitting a “prod” option**; callers can always craft custom HTTP requests directly.

## 10. Identifying the Exact Target Before Sending an Action

A Table often has columns:

| environment | namespace | service | instance_id | health_state | last_seen |
| --- | --- | --- | --- | --- | --- |
| staging | team-a | checkout | checkout-001 | degraded | 14:05 |
| staging | team-a | checkout | checkout-002 | healthy | 14:05 |
| prod | team-b | checkout | checkout-101 | healthy | 14:04 |

Clicking row `checkout-001` must never turn into “all of checkout” simply because the request URL contains `service=checkout`.

### 10.1. Designing Target Identity

Depending on the operation, you may need:

- `tenant_id` / organization.
- `environment`.
- `cluster` and `namespace`.
- `service`.
- `instance_id` or resource UID.
- `revision` or resource version to prevent stale updates.
- `incident_id` / change request ID if tied to a handling workflow.

For read-only checks, `service+environment` may suffice. For actions affecting a single instance, service name alone is **insufficient**.

### 10.2. Do Not Trust Display Names and Legends

A Grafana panel might display legend `Checkout prod` while source labels say `service=checkout, environment=staging` due to a misconfigured query. Display names must never be treated as target verification evidence.

Check **raw labels/fields**, post-transformation scope, and trusted backend inventory sources.

### 10.3. Grouping Rows and Reduce Can Destroy Identifiers

If a Table uses Group by `service` to collapse multiple instances, post-transform rows no longer map to individual instances. An action requiring `instance_id` must not appear on summary rows lacking a unique ID.

To act on specific rows, keep **one row = one unique target** or open a detail page where users pick a target after viewing up-to-date inventory.

## 11. Variable Interpolation from Panels: Data Is Input, Not Authority

Grafana allows variables in action URLs/bodies/headers depending on version and visualization.

Common contexts:

| Variable or field | Can provide | Risk if misused |
| --- | --- | --- |
| `${__field.labels.service}` | `service` label of metrics series | Label dropped after `sum(...)` or mislabeled |
| `${__data.fields["instance_id"]}` | ID in same Table row | Wrong row join, field missing |
| `${__value.raw}` | Raw numeric/string value | May be error ratio, not target ID |
| `${__value.time}` | Point timestamp | May be stale, does not prove current target |
| `$environment` | Dashboard variable selection | User-editable, not an ACL |
| `${__from}` and `${__to}` | Viewed time range | Investigation span, not command validity window |
| Form/action variables | User input entered at execution | Must be validated and authorized on server |

Placeholders are **input context**. If a variable is empty or `All`, it is safer to **reject the action** than apply it to a broad default scope.

### 11.1. Special Characters and Injection

A service name can contain `&`, `?`, spaces, or special characters. Building URLs by manual concatenation without encoding corrupts parameters. In JSON bodies, inserting unescaped raw strings can invalidate JSON or alter structure.

Use Grafana's formatting/escaping mechanisms and **validate on the backend**. Never build arbitrary HTTP addresses from log message variables; avoid patterns enabling SSRF, URL injection, or wrong-tenant calls.

### 11.2. Avoid Allowing Arbitrary URLs

Never design an action where viewers supply an entire endpoint URL. Enforce a **domain/path/method allowlist** at the gateway and use predefined action identifiers.

For instance, rather than letting clients submit arbitrary URLs:

```text
POST https://api-anywhere.example/<user-provided-path>
```

allow only a registered route:

```text
POST https://lab-actions.example.test/api/v1/action-previews
```

This is a **hypothetical documentation domain**, not a public API to call.

## 12. Confirmation Dialogs: Helpful UX, Not Policy Enforcement

The Action editor includes a **Confirmation message** field. A good prompt clearly answers:

- **What action** is running?
- On **which target**?
- In **which environment/namespace/tenant**?
- Is the effect **read-only/dry-run** or mutating?
- Is it reversible or does it require approval?

Example confirmation for a lab:

> Preview investigation request for service checkout in staging/team-a. This action submits a preview only and makes no workload changes. Continue?

A poor prompt:

> Are you sure?

A poor prompt fails to catch accidentally selecting production or the wrong target.

### 12.1. Limitations of Confirmations

- Users can click through accidentally or skip reading carefully.
- A forged API request can be sent **outside the UI**.
- Prompts do not verify credentials, tenant, quotas, or approvals.
- One confirm button may be insufficient for irreversible operations.

For high-risk actions, use an independent workflow with **approvals, live state checks, idempotency, scope caps, and audit**.

### 12.2. “One Click” Is Unsuitable for Risky Mutations

Some visualizations let data links or actions fire rapidly. For state-changing actions, **avoid single-click where accidental triggers pose risks**; require confirmation and controlled workflows. In labs, test only against read-only or preview endpoints.

## 13. Stale Data, Time Shift, and Race Conditions

A panel may be open to “Yesterday” or a “1w” time shift. An engineer clicks `instance_id` on an old row, yet that instance was replaced after a deploy. If the backend accepts only the old ID or service name, the action can hit the wrong target.

### 13.1. Distinguish Observation Time from Execution Time

- **Observation time:** when the metric/log/trace was collected.
- **Action time:** when the request is sent.
- **Resource revision:** version of the live object.
- **Decision time:** when the backend evaluates policy.

An observation timestamp in Grafana does not prove the resource remains in that state now.

### 13.2. Pre-Execution Checks

For state-changing workflows, the API should:

1. Verify the resource still exists in the right environment.
2. Check owner, state, and current revision.
3. Reject requests using stale versions, e.g., returning `409 Conflict` or `412 Precondition Failed` per API contract.
4. Require re-preview/re-approval if scope changed.
5. Never treat “ID not found” as permission to fall back to all instances.

### 13.3. No Data Differs from “Safe to Act”

If a data source returns No data or errors with `403`/timeout, **do not treat that as proof the service stopped or has no users**. Mutating actions must consult live backend inventory/state directly.

## 14. Backends Must Enforce Policy Instead of Trusting Grafana

A well-designed workflow API typically follows this flow:

```mermaid
flowchart TD
    A["Request received from action"] --> B["Authentication<br/>principal or service identity"]
    B --> C["Authorization<br/>action/resource/tenant"]
    C --> D["Validate payload<br/>types, scope, allowed values"]
    D --> E["Freshness + preconditions<br/>revision, state, maintenance window"]
    E --> F{"Risk policy"}
    F -->|"Low / read-only"| G["Return preview or info"]
    F -->|"Requires approval"| H["Create request with ID<br/>await independent approval"]
    F -->|"Denied"| I["403/409 + audit"]
    H --> J["Workflow engine executes<br/>exact scope and least privilege"]
    G --> K["Audit + correlation_id"]
    J --> K
    I --> K
```

**Illustrative operational sequence**, not a built-in Grafana plugin configuration.

### 14.1. Distinguish User Principal from Service Account

If an action routes through a data source holding a static credential, the target server may only see the **service identity**. Never pretend the server authenticated the individual clicking the button. The system needs a trusted mechanism linking **requester, granted permissions, and approvals**; otherwise, restrict that path to read-only/dry-run only.

### 14.2. Idempotency and Repeated Clicks

Users can double-click, browsers can retry, or networks can resend requests. APIs must prevent creating duplicate requests or applying changes twice unintentionally.

A common backend pattern is an **idempotency key** bound to principal/action/target/correlation ID with an appropriate TTL. Never assume Grafana actions guarantee exactly-once execution.

### 14.3. Minimum Audit Record

For every accepted or denied request, audit records should log:

| Field | Meaning |
| --- | --- |
| `request_id` / correlation ID | Traces a single invocation |
| `principal` | Authenticated identity, if available |
| `action_id` | Allowed operation type |
| `target_uid` | Target resource per trusted inventory |
| `environment` / `tenant` | Permission scope |
| `requested_at` | Request timestamp |
| `approved_by` / `approval_id` | If required by workflow |
| `result` / `reason` | Accepted, denied, conflict, error |
| `source_dashboard_uid` | Investigative context, not proof of authorization |

Never log tokens, cookies, secrets, or verbatim sensitive payloads.

## 15. CORS, CSRF, and Browser-Sent Mechanics

### 15.1. CORS Is Not Authorization

When an action sends **Direct from browser** to another domain, browsers enforce CORS policies. Endpoints may reject preflight requests, causing the action to fail.

**Never fix this by opening CORS to all origins indiscriminately.** CORS is a browser policy; it does not replace backend authz. Even when an origin is allowed, the API must still authenticate and restrict scope.

### 15.2. CSRF and Cookies

If an API authenticates using browser cookies/sessions, actions can face CSRF risks without proper defenses. Therefore:

- Use API-appropriate authentication/CSRF protection.
- Avoid GET for state changes.
- Verify Origin/CSRF tokens or matching server checks when using cookie auth.
- Apply `SameSite` and related policies per architecture.
- Never treat Grafana's confirmation prompt as a CSRF defense.

### 15.3. Never Expose Credentials in Client-Side Action Headers

If designers enter `Authorization: Bearer ...` directly in panel JSON or action URLs/headers visible to browsers, secrets risk leaking to dashboard readers, network logs, or exports. Manage secrets in backend/data source secret stores or separate workflow systems.

## 16. Treat Denial Tests as Seriously as Success Tests

Common HTTP statuses to distinguish:

| Status | Common workflow meaning | Handling |
| --- | --- | --- |
| `200 OK` | Read/preview succeeded | Display result; do not assume state mutated |
| `202 Accepted` | Request queued for processing | Provide ID to track progress; do not treat as finished |
| `400 Bad Request` | Invalid payload | Fix field, type, or scope |
| `401 Unauthorized` | Missing/invalid authentication | Check connection path/login session |
| `403 Forbidden` | Principal unauthorized | Keep denied; never embed tokens to bypass |
| `404 Not Found` | Target missing or API hides resource | Check ID, scope, permissions |
| `409 Conflict` | Resource state/revision mismatch | Refresh inventory, re-evaluate |
| `412 Precondition Failed` | Revision/version precondition unmet | Do not blind-retry; fetch latest version |
| `429 Too Many Requests` | Rate limit exceeded | Back off per policy; do not speed up retries |
| `5xx` | Backend error | Check request ID and status; avoid frantic re-clicks |

**Never treat HTTP 200 as operational completion** if the API only produced a preview, enqueued work, or returned a non-final message. Provide a status source/ID to track, especially for async workflows.

## 17. Rate and Scope Limits Cannot Live Solely on the Dashboard

An action on a 200-row Table can be clicked repeatedly. Across many users and dashboards, total requests climb far higher than one user on one panel.

Backends need at minimum:

- **Rate limits** by principal/action/tenant.
- **Concurrency limits** per target/namespace.
- **Quotas** and change-frequency controls.
- **Deduplication/idempotency** for repeated requests.
- **Maximum scope** and allowlisted target identifiers.
- **Approvals** when crossing risk thresholds.
- **Audit and emergency kill switches**.

If an action creates tickets, prevent ticket spam; if it launches workflows, prevent unchecked clicks from spawning unbounded independent jobs.

## 18. Prometheus, Loki, and Tempo Are Observation Sources, Not Default Action Executors

### 18.1. Prometheus Provides Signals, Not Operation Authority

A Time series metric:

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

shows which service has traffic, yet nothing in that query confirms the viewer is permitted to reconfigure the service.

`__field.labels.service` is only a telemetry label, not an API-trusted resource UID. Consult an authoritative inventory/service catalog before acting.

### 18.2. Loki Logs Can Contain App- or User-Controlled Data

Illustrative LogQL:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

If a log message contains a URL or `target_id`, never feed it straight into an action URL without validation. Log fields can be wrong, inconsistent, or influenced by external inputs.

An `upstream timeout` log does not automatically tell you which service to restart; use data links to traces/runbooks before proposing actions.

### 18.3. Tempo Traces Aid Investigation Before Deciding

A Trace ID identifies a trace, not necessarily a restartable workload ID. Many spans and dependencies can share one trace ID. Open Tempo to inspect the waterfall/spans, time range, and involved services; only with proper workflow and evidence should an intervention request be filed in a managed workflow system.

### 18.4. Distinguish “Create Request” from “Execute Change”

A safe action can create a **draft investigation request** from a row, carrying `trace_id`/`service` for authorized reviewers. The API does not remediate immediately; it saves a scoped request, verifies permissions, and enters an approval queue.

That design is far easier to audit, roll back, and contain in blast radius than a direct “restart all of checkout” button.

## 19. When Should You Never Put an Action on a Panel?

| Condition | Recommendation |
| --- | --- |
| Cannot distinguish who among Viewers/Editors may call API | Do not enable mutating actions |
| Endpoint lacks authentication and scope enforcement | Use read-only on non-sensitive data at most, or omit |
| Target comes from a row aggregating multiple instances | Do not expose instance-specific actions on summary rows |
| Panel uses time shift/historical data where live target may differ | Avoid direct action; open live inventory details |
| Missing required idempotency/audit/approvals | Keep mutating actions out of production |
| Visualization lacks action support | Use data links or separate workflows; do not work around safely |
| Operation spans multiple tenants/clusters/regions | Mandate managed ops workflows outside simple panels |
| Logs/metrics hold untrusted external inputs | Validate inputs at backend; never pass raw URLs |
| No error handling/rollback plan | Keep dashboard read-only |
| Goal is only viewing logs/traces/runbooks | Use **data links/panel links** instead of actions |

**Never add an action just because the UI shows an Add action button.** Require a clear business justification and reviewed API contract.

## 20. Designing a Read-Only Lab Action via an Authorized Endpoint

**Goal:** demonstrate an action that **makes zero environmental changes**.

Suppose the organization runs a dedicated lab API:

```text
https://lab-actions.example.test/api/v1/targets/status
```

This is a **hypothetical documentation address** under `example.test`, not a real endpoint provided by Grafana. Perform the live lab only if your instructor/team supplied a mock read-only server; otherwise complete the design/theoretical checks and mark request execution N/A.

### 20.1. Read-Only Contract

Request:

```http
GET /api/v1/targets/status?environment=staging&service=checkout
```

Illustrative response:

```json
{
  "environment": "staging",
  "service": "checkout",
  "state": "degraded",
  "observed_at": "2026-12-08T07:05:00Z",
  "source": "lab-simulator"
}
```

The API mutates no targets, touches no production, and triggers no workflows. If the response shows a stale timestamp, learners must notice the gap between **observed_at** and request time.

### 20.2. Required Lab Constraints

- Host resides inside an authorized network.
- Zero production credentials.
- `environment=staging` only.
- Service options limited to registered lab values.
- No wildcards like `service=*` or `All`.
- No sensitive data in query parameters.
- Request logging and rate limiting enabled.

## 21. Practice A — Panel Capability Matrix

**Goal:** know which panels support actions instead of guessing from data links.

### Step 1 — Setup

Open Grafana lab; record version/edition and plugins. Create or open test panels:

- Time series.
- Table.
- Stat.
- Gauge.
- Status history.
- Bar chart.

### Step 2 — Inspect the Editor

For each panel:

1. Enter Edit mode.
2. Open **Data links and actions**.
3. Note whether **Add action** is present.
4. If present, note available methods and Connection types shown in the UI.
5. Check whether Confirmation message and variables are supported.
6. **Do not send requests** in this capability audit.

### Step 3 — Record Matrix

| Panel | Add data link? | Add action? | Methods visible in UI | Notes/version |
| --- | --- | --- | --- | --- |
| Time series | … | … | … | … |
| Table | … | … | … | … |
| Stat | … | … | … | … |
| Gauge | … | … | … | … |
| Status history | … | … | … | … |
| Bar chart | … | … | … | … |

If Stat/Gauge lacks Add action, record that limitation—**never invent a mutating endpoint inside a data link** as a workaround.

### Pass Criteria

Distinguish **data link support** from **action support**, recording exact version details rather than claiming all panels behave identically.

## 22. Practice B — Read-Only GET Action on a Table

**Goal:** send a safe GET request to the simulator, capturing the exact clicked row's service.

**Prerequisites:** authorized read-only lab API from Section 20 with proper CORS or supported data source routing. Never hit real endpoints without admin approval.

### Step 1 — Prepare a Table with Clear Keys

| environment | service | last_seen | health |
| --- | --- | --- | --- |
| staging | checkout | 2026-12-08T07:05:00Z | degraded |
| staging | payment | 2026-12-08T07:05:03Z | healthy |

Each row represents one service in staging. Keep `environment`, `service`, and timestamp fields clean; avoid Joined Tables that multiply rows.

### Step 2 — Configure the Action

If the Table editor supports it:

- Title: **View simulated status**.
- Connection: **Direct from browser** if the simulator supports CORS and is permitted.
- Method: **GET**.
- URL: `https://lab-actions.example.test/api/v1/targets/status` (replace with real lab host).
- Query parameters: `environment` and `service` from **the selected row's fields** using exact editor variables.
- Confirmation message: “View status for this exact staging service; makes no system changes. Continue?”

Use the panel editor's variable suggestions; variables like `${__data.fields["service"]}` and `${__data.fields["environment"]}` can work when those fields exist in the output frame.

### Step 3 — Test Two Rows

1. Run action from `checkout`, record sent request URL/query parameters.
2. Run from `payment`, verify `service` differs from `checkout`.
3. Verify the response reports no workload mutation.
4. Check request timestamp/correlation ID per lab API.
5. Test a row missing `service`, verifying the API rejects or the UI avoids sending a broad request.

### Step 4 — Test Permission/Connection Failures

If the lab includes a viewer-only role, test with an unauthorized account and observe rejection. If the browser reports CORS errors, never open `Access-Control-Allow-Origin: *` indiscriminately; check connection options and simulator policy.

**Pass criteria:** the same action template produces two **read-only requests with distinct scopes** across two rows, with zero impact on production.

## 23. Practice C — POST Dry-Run to Preview API

**Goal:** verify confirmation, payload, and backend validation using **simulation mode**.

Hypothetical lab API:

```text
POST /api/v1/action-previews
```

Backend-validated contract payload:

```json
{
  "action": "preview_investigation",
  "environment": "staging",
  "service": "checkout",
  "dry_run": true,
  "reason": "Review of observed 5xx increase"
}
```

### Step 1 — Enforce Scope

The lab server allows only:

- `action=preview_investigation`.
- `environment=staging`.
- `service` within the lab allowlist.
- `dry_run=true`.
- Zero workload deployments or real remediation tasks.

### Step 2 — Configure on an Action-Capable Panel

If the Table/Time series supports POST:

1. Select Add action, Title **Preview investigation request**.
2. Method **POST**, Content-Type `application/json`.
3. Select the instructor-provided Connection.
4. Set URL to the simulator.
5. Define body with constrained `service`/`environment` and `dry_run=true`.
6. Set Confirmation message displaying `service`/`environment` and emphasizing **preview only**.
7. Save.

Never embed tokens/secrets, and never point to a production-mutating endpoint. Note how Grafana JSON interpolation differs from general template engines; inspect the actual transmitted request body first.

### Step 3 — Mandatory Test Cases

| Test case | Expected result |
| --- | --- |
| `staging, checkout, dry_run=true` | API returns preview with request ID |
| `prod, checkout, dry_run=true` | API rejects if lab scope is staging only |
| `staging, service=All` | API rejects non-specific target |
| `staging, service=""` | API rejects missing input |
| `staging, payment, dry_run=false` | API rejects for exceeding preview mode |
| Send exact same request twice | Server handles via dedup/idempotency policy, zero unintended side effects |

### Step 4 — Read Outcomes Accurately

`202 Accepted` may only mean the request was queued; `200 OK` on a preview does not prove remediation occurred. Record `request_id` and inspect allowed audit/simulator status.

**Pass criteria:** evidence that the backend rejected `prod`/`All`, rather than relying on dropdowns hiding those options.

## 24. Practice D — Negative Testing with Roles and Stale Data

**Goal:** prove safety does not depend on the UI.

### Step 1 — Use Three Lab Accounts/Roles

For example:

- `observer`: allowed to view dashboards.
- `operator-staging`: allowed to request staging previews.
- `admin-lab`: administers the API simulator.

These are **lab system roles**, not built-in Grafana roles with those exact rights.

### Step 2 — Separate UI from Backend

- With `observer`, note whether the action is visible in your Grafana version.
- Whether visible or hidden, test requests via authorized test procedures and confirm the backend refuses out-of-scope rights.
- With `operator-staging`, test staging (allowed) and production (denied).
- With `admin-lab`, verify audit and policies; never use admin rights to fake an observer test.

### Step 3 — Stale Time Series

Select a historical point or old Table snapshot. If the request requires a live target, the backend must verify current revision/instance; otherwise return conflict/denied per lab contract.

### Step 4 — Verification Table

Record in a table:

| User | Action visible in UI? | API allows staging? | API allows prod? | Request ID in audit? |
| --- | --- | --- | --- | --- |
| observer | … | … | … | … |
| operator-staging | … | … | … | … |
| admin-lab | … | … | … | … |

**Pass criteria:** articulate why “action hidden in UI” and “API rejects request” are **two separate controls**.

## 25. Practice E — Reviewing Blast Radius and Approval Workflows

**Goal:** decide when to remove direct actions, keep only data links, or require approval workflows.

Given four proposals:

1. View a service's health snapshot.
2. Create a draft investigation ticket for a single instance.
3. Change configuration across all instances of production `checkout`.
4. Restart the entire cluster when a Stat shows red error rate.

### Step 1 — Score Scope

| Proposal | Scope | Should it run directly from a panel? |
| --- | --- | --- |
| Read-only snapshot | One service | Possibly, if endpoint/permissions are right |
| Draft ticket | One instance | Possibly, via workflow with authz/audit |
| Change all of production service | Broad | Should go through approvals and change management |
| Restart cluster | Very broad | Unsuitable for a direct action button |

### Step 2 — List Required Controls

For proposals 3 and 4, require:

- Verified target inventory.
- Explicit environment/cluster/namespace.
- Principal authorization and approval policy.
- Preview of how many targets will be affected.
- Rate/concurrency limits.
- Idempotency.
- Audit and rollback.
- Maintenance windows and live state preconditions.

### Step 3 — Alternative Proposal

Instead of a directly mutating action, add a **data link** from Table/Time series to a runbook or workflow dashboard carrying the verified target UID. Authorized engineers can review the preview and approve inside the proper system.

**Pass criteria:** explain why **scope and reversibility** outweigh the convenience of a single button.

## 26. Phased Rollout Process for Production Actions

A sensible roadmap:

1. **Document intent:** is the action reading, previewing, creating a request, or mutating live state?
2. **Inventory:** define target UID, environment, tenant, and resource version.
3. **Threat modeling:** unauthorized users, bad data, browser replay, CSRF/CORS, SSRF, duplicates.
4. **Backend:** authentication, authz, allowlists, validation, approvals, audit.
5. **Read-only lab:** test on supported Table/Time series panels.
6. **Dry-run:** allow previews only, test denial cases.
7. **Staging:** test context from Prometheus/Loki/Tempo and stale data.
8. **Role testing:** observer/operator/admin and UI-independent rights verification.
9. **Security/SRE review:** sign off on scope and rollback.
10. **Scoped rollout:** per policy, never enabled blindly across all services.
11. **Monitoring:** track rate, failures, 403s, 409s, latency, and request IDs.
12. **Regression:** re-verify capabilities and auth after dashboard/data source/Grafana upgrades.
13. **Emergency disable:** provide a way to shut off the endpoint/action safely during incidents.
14. **Post-incident review:** if an operation caused impact, preserve evidence of who did what when.

**Never start with “Add action” in the UI and design permissions afterward.** Permissions and scope must be defined first.

## 27. Troubleshooting: Common Configuration and Safety Failures

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Panel lacks Add action | Visualization/version/plugin unsupported | Check supported list; use appropriate links/workflows |
| Stat has Add link but not Add action | Data link support is broader than action support | Never work around via mutating GET URLs |
| Action works for admin but Viewer cannot see it | Role/toggle/version restriction | Check real permissions; do not assume it is a bug |
| Direct request blocked by CORS | API disallows origin/method/headers | Review CORS policy; avoid uncontrolled wildcards |
| API returns 401 | Lacks valid authentication | Use permitted connection; never put tokens in URLs |
| API returns 403 | Principal unauthorized | Keep blocked; update policies/grants per workflow |
| API returns 409 or 412 | Target stale/revision changed | Refresh inventory; do not blind-retry |
| Action URL builds wrong service | Used global variable instead of row field | Inspect raw data frame and interpolation |
| Action targets all instances | Passed `service=All` or omitted `instance_id` | Backend rejects wildcards, requires explicit target |
| Two different rows call same target | Wrong field mapping/hardcode | Test two rows, compare request payloads |
| Malformed JSON body | Inserted unescaped string/wrong type | Validate payload, content type, escaping |
| GET accidentally mutates state | API violated HTTP semantics | Redesign API; never use GET for mutations |
| Double click creates two tickets | Missing dedup/idempotency | Add server-side idempotency |
| Confirmation prompt too generic | Omits scope/effect | Display resource/environment/action |
| Backend uses overly broad service account | Proxy credentials hold excessive rights | Least privilege, granular resource/action authz |
| Audit lacks user identity | Backend only sees service credential | Design trusted identity propagation/approval |
| Clicking historical data hits wrong instance | No freshness/revision check | Backend checks live current state |
| Action on Joined Table hits wrong target | Non-unique join key | Fix row grain/Join; avoid summary rows |
| Log containing arbitrary URL used as endpoint | URL injection/SSRF | Fixed endpoint allowlist, validate fields |
| API returns 200 yet state unchanged | May be a preview/queued response | Inspect workflow status, correlation ID |
| Link/runbook confused with action | Ambiguous UI label | Use clear “View”, “Request”, “Execute” titles |
| Action disappears after redeploy | Provisioning overwrote UI | Update JSON/source and run regression |
| Imported dashboard calls old production | Unchanged absolute URL/UID | Manage URLs per environment; review before deploy |
| Metrics No data yet button still clickable | Panel cannot guarantee safe state | Backend validation and live state checks |

## 28. Security, Permission, and Scope Checklist Before Approval

1. **Purpose:** is an action truly needed, or is a data link/runbook enough?
2. **Panel:** does the visualization support Add action in this version?
3. **Method:** are GET/POST/PUT actually supported by both editor and API?
4. **Connection:** direct browser or routed via data source; how does auth work?
5. **Principal:** whom does the backend authenticate? If a service identity, who is accountable for the request?
6. **Authorization:** does the principal hold rights for this specific action on this resource/tenant/environment?
7. **Target:** do fields/labels supply complete UID, namespace, environment, and revision?
8. **Ambiguity:** are `All`, wildcards, nulls, or missing targets allowed? They must be rejected.
9. **Scope:** what is the maximum number of instances/services/regions affected?
10. **State:** does it verify the live resource rather than just an old snapshot?
11. **Confirmation:** does the prompt display exact action, target, and impact?
12. **Approval:** is independent approval required if production is affected?
13. **Idempotency:** are double clicks/retries prevented from creating duplicate changes?
14. **Rate/concurrency:** are quotas and per-principal/tenant request limits enforced?
15. **Audit:** are request ID, identity, scope, and outcome logged without secrets?
16. **Rollback:** is there a plan if the workflow fails or targets wrongly?
17. **CORS/CSRF:** are browser and backend configured with proper policies?
18. **Secrets:** are credentials absent from client-visible dashboard JSON/URLs/headers?
19. **Encoding:** are inputs escaped/validated without permitting arbitrary URLs?
20. **Permission tests:** tested Viewer/Operator roles and denial paths?
21. **Cross-source:** is raw Prometheus/Loki/Tempo telemetry kept distinct from authorization proof?
22. **Missing data:** does No data/stale data avoid triggering broad actions?
23. **Save/reload:** does the action remain intact after reload?
24. **Provisioning:** do dashboard configs/API policies have owners and version management?
25. **Emergency stop:** can the endpoint/action be disabled immediately during an incident?
26. **Runbook:** do on-call engineers understand accepted/queued/completed outcomes and next steps?

## 29. Self-Check Questions

**Question 1.** Does a user being able to open a Grafana dashboard mean they are authorized to run every action on it?

*Answer:* No. Viewing permissions and execution permissions are separate; the backend must check principal, action, target, environment, and policy.

**Question 2.** A Gauge supports Data links. Can we assume Add action works just like on a Table?

*Answer:* No. General docs do not list Gauge among action-supporting visualizations; verify on the actual editor/version/plugin.

**Question 3.** An action is titled “Restart checkout” and its URL passes only `service=checkout`. Is that enough to restrict it to one instance?

*Answer:* No. Explicit resource/instance identity and scope are needed, and the backend must reject ambiguous values.

**Question 4.** Does enabling a confirmation message protect against API requests sent outside the UI?

*Answer:* No. Confirmation is UX-only. Authorization and validation must happen on the server.

**Question 5.** Why must GET never be used to change service state?

*Answer:* GET should have read-only semantics; clients, caches, and link prefetchers may invoke GET without intending state changes.

**Question 6.** If an action routes through an Infinity data source holding credentials, can backend authorization be skipped?

*Answer:* No. Proxy credentials may carry broad permissions and may not identify individual users. The backend must still constrain actions/resources/scope and audit.

**Question 7.** When clicking a Table row `service=All`, what should the API do if the workflow allows only one service?

*Answer:* Reject it for lacking a specific target; never interpret `All` as all of production.

**Question 8.** Does HTTP `202 Accepted` prove an operation finished?

*Answer:* No. It usually confirms only that the request was accepted; use workflow status and request ID to verify completion.

**Question 9.** On an improperly Joined Table, is `${__data.fields["instance_id"]}` guaranteed to be the right instance?

*Answer:* No. If row grain is corrupted by the join, same-row fields can also be mismatched. Fix and verify data first.

**Question 10.** If a JSON log contains a URL, should the client send requests to that URL?

*Answer:* Never automatically. Logs can hold untrusted input; use fixed allowlisted endpoints with backend validation of parameters and scope.

**Question 11.** A staging request action is tested with `environment=prod` and returns 403. Is that a good outcome or a bug?

*Answer:* If policy permits staging only, `403` is a **passing authorization test**.

**Question 12.** When a panel has a one-week time shift and a user clicks an old instance, which control matters most?

*Answer:* The backend must verify live resource identity, revision, and current state before accepting the action rather than trusting historical snapshots.

## 30. References and Version Verification Points

Information on visualization support, HTTP methods, and connections is drawn from official Grafana documentation. In production, select the **exact version** of your deployed Grafana/Plugins:

- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): Add action, confirmation, connections, methods, headers/body, variables, and supported visualization lists.
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/): data links/action options, differences across panels.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): data links/actions in Time series.
- [Grafana — Canvas visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/canvas/): Canvas actions and element-level One click.
- [Grafana — Visualization actions GA](https://grafana.com/whats-new/2025-02-26-visualization-actions-are-now-ga/): visualizations supported in Grafana 11.6 release.
- [Grafana — Actions authentication with Infinity data source](https://grafana.com/whats-new/2025-09-03-actions-authentication-with-the-infinity-data-source/): authenticated connection model via Infinity, preview/feature toggle, and release notes regarding Viewers.
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): managing dashboard access; does not replace API backend authz.

**The `/api/lab/...` APIs in this lesson are simulated contracts**, not built-in endpoints of Grafana, Prometheus, Loki, Tempo, or Kubernetes. Never point these examples directly at production.

## 31. Summary

**Restricting actions by permissions, blast radius, and panel capabilities** is an operational safety decision, not merely UI configuration.

- **Permissions:** viewing a dashboard, seeing an action, and being permitted by the backend to execute it are three separate levels. Every request must be server-authenticated and authorized for a specific action, resource, tenant, and environment.
- **Scope:** each action needs an unambiguous target identifier, bounded blast radius, live state verification, and rejection of `All`/null/wildcards when undefined.
- **Panel capability:** use actions only on visualizations/versions that support them; data links on Stat/Gauge do not imply Add action exists. Methods and connections must be verified in the running editor.
- **Reliability:** confirmations prompt users to pause and check, yet never replace authorization, idempotency, audit, approvals, rate limits, and rollback.
- **Observability focus:** Prometheus/Loki/Tempo supply evidence for investigation; telemetry is neither an operational command nor proof of execution authority.

For operations affecting production, prefer **data links to runbooks or approval-gated workflows**, rather than action buttons firing direct mutations from dashboards. Only when permissions, targets, and impact are bounded in the backend does Grafana become a **safely interactive, risk-controlled** starting point for investigation.
