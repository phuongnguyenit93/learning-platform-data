# Keeping Sensitive Information Out of Titles, Displayed Fields, and Share Links

## 1. Lesson Objectives

In the **Logs Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana queries and visualizes logs from Loki or compatible sources, correlating them with Prometheus metrics and Tempo traces. Logs provide rich context for finding incident root causes, yet they can also inadvertently carry passwords, tokens, cookies, personal data, customer records, or internal details. Therefore, designing Logs panels must answer two questions: **do operators have enough information to investigate, and what data is being exposed on display and sharing surfaces?**

This lesson focuses on keeping sensitive information out of **dashboard/panel titles, displayed fields, Log Details, and share links**. Emphasis lies on minimizing sensitive data at log creation, controlling what is ingested and displayed, enforcing access permissions, and preventing URLs/exports/screenshots from leaking data.

After this lesson, learners will be able to:

1. Identify secrets, personal data, financial data, internal operational details, and user-linkable identifiers.
2. Distinguish **not logging data**, **pre-ingest redaction**, **query-time filtering**, and **UI hiding**.
3. Design allowlist-based log schemas, keeping secrets out of messages, labels, parsed fields, structured metadata, and trace attributes.
4. Pick low-cardinality, non-sensitive labels; understand why structured metadata also requires protection.
5. Write dashboard titles, panel titles, descriptions, legends, and displayed fields following least-necessary exposure.
6. Control Log Details, field statistics, Log Context, downloads, and data links.
7. Share dashboards according to permissions without embedding secrets/PII in query strings, variable values, or URLs.
8. Apply RBAC, datasource permissions, tenant isolation, retention, and incident response workflows when logs expose sensitive data.
9. Test with synthetic data and least-privilege accounts before publishing dashboards.

> **Scope:** examples use synthetic data and placeholder values rather than real credentials. Menu names and sharing/permission features may vary by Grafana version, edition, and organizational configuration. Hiding a field in the UI does not delete data from Loki and does not replace backend access controls.

## 2. Why Are Logs a High-Risk Surface for Data Exposure?

Logs are emitted across many layers: ingress, API gateway, applications, libraries, database clients, workers, collectors, and infrastructure. A single log line may contain:

- **Secrets:** passwords, API keys, access/refresh tokens, private keys, cookies, session IDs, connection strings with credentials, Authorization headers.
- **Personal data:** names, emails, phone numbers, addresses, dates of birth, personal identifiers, or IPs tied to an individual in context.
- **Financial/payment data:** account numbers, transaction codes, card data, or payment details.
- **Domain-sensitive data:** health records, HR info, children's data, or restricted organizational classifications.
- **Internal details:** hostnames, topology, tenant names, admin endpoints, internal paths, exploitable software versions, security configs.
- **Linkable identifiers:** trace IDs, request IDs, order IDs, customer IDs, device IDs. While not authentication secrets themselves, they can correlate activity back to personal data.

A log line may contain no passwords yet still reveal which customer called which endpoint, at what timestamp, and with what error. Risk depends on **data type, linkability, who holds read access, and retention duration**.

### 2.1. Classify Before Designing Fields

| Data Class | Example | Default Handling |
|---|---|---|
| Public / non-sensitive | Standard event names, HTTP status groups, approved service names | Can be logged per schema |
| Internal operational | Environment, cluster, route template, version | Log when needed; restrict viewers per policy |
| Linkable identifiers | Trace ID, request ID, order ID, account reference | Log only for investigative purpose; restrict display/sharing |
| Personal data | Email, phone, address, IP in personal context | Strip or pseudonymize; retain only with basis and matching access |
| Authentication secrets | Passwords, tokens, cookies, API keys, private keys | **Never log**; if logged, treat as a secret-exposure incident |
| Highly restricted data | Payment, health, legal identity data | Exclude from operational logs unless approved with dedicated controls |

This is a technical guideline. Organizations must enforce their own data classification policies, contractual obligations, and applicable regulations. Never assume data is safe to log simply because it is not a password.

### 2.2. Threat Model: Where Can Data Leak?

~~~mermaid
flowchart TD
    A[Application / library emits log] --> B[Agent / Collector]
    B --> C[Loki or log backend]
    C --> D[Grafana Explore / Logs panel]
    D --> E[Log Details / Context / field stats]
    D --> F[Dashboard title / description / legend]
    D --> G[Data link / Share URL]
    E --> H[Copy / Download / Screenshot]
    G --> H
    H --> I[Ticket / chat / email / browser history]
~~~

Each hop can create a new copy or exposure surface. Once a secret is stored in Loki, hiding it in Grafana cannot protect copies sitting in backends, backups, exports, tickets, or screenshots.

## 3. Core Principle: Never Log Secrets in the First Place

**Not emitting unnecessary sensitive data** is the strongest defense. Post-ingest redaction helps reduce exposure or clean up leaks, yet it is never as effective as keeping sensitive data out of logs entirely.

### 3.1. Use an Allowlist for the Log Schema

Instead of serializing entire request/response objects and attempting to scrub sensitive keys afterward, explicitly define allowed fields:

- Standardized event name.
- Service and environment from an internal catalog.
- HTTP method, route template, status code.
- Duration and retry count.
- Standardized error type or error code.
- Trace context when justified for investigation with proper access control.

Never serialize full request headers, request bodies, response bodies, session objects, or database records into logs. Debug libraries can dump full objects unintentionally; audit frameworks, middleware, and exception handlers as well.

### 3.2. Example of a Safer Log Record

An illustrative record keeping sufficient operational context:

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "environment": "prod",
  "event": "payment_authorization_failed",
  "route": "/checkout",
  "method": "POST",
  "status_code": 503,
  "duration_ms": 840,
  "error_type": "UpstreamTimeout",
  "provider": "payment-provider-a",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This record omits authorization headers, cookies, payment credentials, and request bodies. **`trace_id`** is a correlation ID, not a login token; nonetheless, it can still link to internal activity and should be shared only within authorized scopes.

### 3.3. When an Identifier Must Be Logged

1. Use an **opaque event ID** or correlation ID designed for operations.
2. When referencing a business entity, prefer an organization-approved reference code over raw emails or account numbers.
3. If pseudonymization is needed, use a keyed, centrally governed mechanism; never hash casually and assume anonymity. Low-entropy hashes can be reversed via lookup tables.
4. Store mappings between pseudonyms and real identities in a separate, tightly restricted system.

Never put personal data into labels simply to search faster. Evaluate purpose, re-identification risk, and retention policy first.

## 4. Redaction: Source, Collector, and Query Layers Differ

Redaction removes or masks sensitive parts of data. Where it runs decides whether raw sensitive data ever gets stored.

| Layer | Timing | Protects Data Stored in Loki? | Role |
|---|---|---|---|
| **Application/source sanitization** | Before emitting log | Yes, if all write paths are controlled | Best; prevents secrets from leaving the app |
| **Collector/agent redaction** | Before shipping to Loki | Yes for data passing through that pipeline | Defense-in-depth; verify all ingest routes |
| **Query-time filtering/formatting** | At query time | No; raw data remains stored | Narrows results or alters presentation |
| **Grafana display settings** | At UI render time | No; authorized users can still query/export | Reduces casual exposure on a panel |
| **Access control** | At user access time | Does not delete data, but limits who reads it | Mandatory to protect stored data |

### 4.1. Redact at the Application

This is the preferred layer because the application understands context and data types. For example:

- Never log `password`, `authorization`, `cookie`, or `refresh_token` fields.
- Never log full payment payloads; log only event type and standardized outcomes.
- Never log URLs containing dynamic IDs; use route templates.
- Never dump exception objects that might embed connection strings or headers.
- Log only reviewed, allowlisted attributes.

If you need to record whether a credential was present, log a boolean flag or credential type—never its value:

~~~json
{
  "event": "credential_validation_failed",
  "credential_type": "service_token",
  "credential_present": true,
  "failure_reason": "expired"
}
~~~

### 4.2. Redact at the Collector

Collectors/agents such as Grafana Alloy or OpenTelemetry Collector can sanitize logs before forwarding to backends, depending on pipeline and version:

- Parse JSON to target fields to drop or mask.
- Strip sensitive headers/fields using reviewed allowlists/denylists.
- Normalize severity, timestamps, and field names.
- Keep essential labels and route high-cardinality attributes into structured metadata when supported by the backend.

Test every input format: JSON, logfmt, plain text, multi-line stack traces, and third-party library logs. A regex matching only `token` can miss `accessToken`, `Authorization: Bearer`, casing variants, or nested objects.

**Conceptual illustration, not copy-paste Alloy/OTel syntax:**

~~~text
parse record
remove fields: password, authorization, cookie, refresh_token
replace approved personal identifiers with approved pseudonymous references
forward only allowlisted attributes
~~~

Never treat collector redaction as an excuse for applications to keep logging secrets. Collectors can be bypassed by direct ingest paths, and parser failures can leave fields unredacted.

### 4.3. Query-Time Filtering Is Not Storage Redaction

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

This query only filters logs by `level`. It does not strip passwords from raw lines. `line_format` can build a trimmed display string, yet users with query permissions can still read raw content.

Never claim `line_format`, displayed fields, or transformations removed secrets from Loki.

## 5. Labels, Parsed Fields, and Structured Metadata All Need Control

Loki distinguishes indexed stream labels, parsed fields, and structured metadata. **None of these layers is automatically safe merely because it is hidden from a panel.**

| Data Location | Example | Risk | Handling |
|---|---|---|---|
| Indexed labels | `service`, `environment`, `cluster` | Exposes topology; cardinality spike if dynamic IDs used | Choose only approved, low-cardinality labels |
| Parsed fields | `email`, `status`, `duration`, trace ID | Can surface in Log Details/filters | Parse when needed; avoid displaying sensitive fields |
| Structured metadata | `pod`, trace ID, tenant attribute | Not indexed like labels, yet still queryable | Classify and restrict permissions like log data |
| Raw log line | `message`, stack trace, request payload | Can contain full secrets/PII | Sanitize at source/collector |

### 5.1. Indexed Labels Must Not Hold Personal Identifiers

Suitable labels typically look like:

~~~text
{service_name="checkout", environment="prod", cluster="cluster-a"}
~~~

Avoid:

- `user_email`, `customer_name`, `account_number`.
- `session_id`, `request_id`, `trace_id` as stream labels.
- Full URLs with query strings or dynamic IDs.
- Raw error message text as labels.

High-cardinality labels both consume Loki resources and expose identifiers across metadata/query UIs.

### 5.2. Structured Metadata Is Not a Secret Vault

Structured metadata avoids high-cardinality indexing, yet it remains attached to records and surfaces in query outputs and Log Details. Never put passwords, tokens, or PII here under the excuse “it's not a label”.

When storing trace IDs or request IDs in structured metadata, restrict log read permissions and target trace links carefully. In multi-tenant setups, ensure metadata cannot leak across tenants via queries or links.

### 5.3. Field Parsers Do Not Protect Raw Logs

LogQL `json` creates extracted fields at query time. Even if you omit an `email` field from display, raw JSON still contains it. Anyone permitted to run queries without formatters can view it.

## 6. Keep Sensitive Info Out of Titles, Descriptions, and Legends

Dashboard titles, panel titles, descriptions, and legends appear in dashboard lists, browser tabs, screenshots, notifications, and share links. Keep them concise and free of sensitive details.

### 6.1. Examples of Safer Naming

| Avoid | Prefer |
|---|---|
| Payment failed for Nguyen Van A - account 0088... | Checkout — payment authorization errors |
| Customer email login trace | Identity service — authentication failures |
| Token value expired on prod | API gateway — credential validation failures |
| Order ID and user ID | Order processing — timeout events |
| Incident for VIP customer at 03:15 | Checkout — production incident review |

Keep out of titles:

- Emails, full names, phone numbers, account/order/customer IDs.
- Tokens, cookies, passwords, API keys, or request values.
- Trace IDs/request IDs if titles or public links can surface more broadly than log permissions.
- Vulnerability details, admin hostnames, or sensitive tenant names.

### 6.2. Variable Interpolation in Titles

Dashboards can interpolate variables into panel titles. Interpolate only **display-approved values** such as `environment`, `service`, or `region`. Never interpolate free-text variables that could hold emails, raw URLs, customer IDs, or user-supplied strings.

Example title:

~~~text
Checkout — error logs · environment
~~~

This wording is illustrative. Grafana supports interpolating variables into titles per available features, yet must be tested with multi-value and All. A Text box variable can hold any arbitrary string; never place it into titles, descriptions, legends, or links without strict validation and bounds.

### 6.3. Descriptions and Annotations

Descriptions should explain what the metric/log query measures, the data source and environment without exposing endpoints/credentials, what No data means, how to drill down, and internal controlled owner/runbook links.

Never paste stack traces, raw log lines, customer context, or ticket bodies into dashboard descriptions. Incident annotations must obey the exact same data classification rules as logs.

## 7. Controlling Displayed Fields and Log Details

The Logs visualization can display timestamps, labels, selected fields, raw lines, formatted JSON, and Log Details. Choosing displayed fields governs **what is immediately visible**, not necessarily what users are able to query.

### 7.1. Choose Displayed Fields via Allowlist

| Field | Display Regularly? | Reason |
|---|---|---|
| `timestamp` | Yes | Establishes timing |
| `level` | Yes | Identifies severity |
| `service`/`environment` | Yes if viewers are authorized | Establishes scope |
| `event`/`error_type` | Yes | Categorizes events |
| route template/`status_code` | Yes when needed | Investigates requests without leaking raw URLs |
| `duration_ms` | Yes when needed | Assesses latency |
| `trace_id` | Only when needed and authorized | Linkable internal identifier |
| email/phone/account number | Do not display by default | Personal data/identifiers |
| authorization/cookie/password | Never log; if present, never display | Authentication secrets |
| raw request/response body | Do not display by default | Can contain uncontrolled sensitive data |

### 7.2. Log Details Can Still Expose Data

Users can expand Log Details to view the raw log line, labels, parsed fields, structured metadata, and links. Therefore:

- Display only safe fields in the log list.
- Check whether raw lines contain data omitted from displayed fields.
- Check whether field search/stats expose sensitive values.
- Never assume dropping a field from columns removes it from the response.
- Enforce log read permissions in Grafana/data source/backend, not merely at the panel level.

### 7.3. Prettify JSON and Line Formatting

~~~logql
{service_name="checkout", environment="prod"}
| json
| line_format "{{.level}} {{.event}} status={{.status_code}} duration={{.duration_ms}}ms"
~~~

This example omits message/raw payload from the formatted line, yet the **raw record still resides in Loki**. Designers must inspect raw records, parsed fields, and structured metadata using appropriately scoped accounts.

## 8. Data Links and URLs: Never Put Secrets in Query Strings

Grafana links commonly carry dashboard variables, time ranges, or field values. URLs can end up in browser history, proxy/access logs, tickets, chats, analytics, or referrer headers depending on your environment. Thus, **never pass secrets or personal data in URLs**.

### 8.1. Example URL Carrying Operational Context Only

~~~text
/d/abc123/checkout-logs?var-environment=prod&var-service=checkout&from=now-30m&to=now
~~~

This example passes bounded, standardized values and a relative time range. It contains no tokens, emails, account IDs, or raw log content.

### 8.2. What Must Never Appear in URLs

- Passwords, API keys, access tokens, refresh tokens, cookies, private keys.
- Authorization headers or data source credentials.
- Emails, phone numbers, customer names, account numbers, or payment data.
- Raw request bodies or error stacks containing personal data.
- Free-text searches that might include user info or secrets.

Never place tokens in query parameters, path segments, or fragments. Fragments are not sent to servers in the same way as query parameters, yet they still persist in browser history, screenshots, and client-side scripts; they are not secret storage.

### 8.3. Data Links from Trace ID

Trace IDs are not credentials, yet they can link to internal activity and restricted logs. Only create links to Tempo/Explore in authenticated environments with matching permissions. Avoid turning trace IDs into public links or placing them into uncontrolled titles/screenshots.

When configuring data links:

1. Use only approved fields.
2. URL-encode values properly.
3. Never append raw free-text into URLs.
4. Reference configured dashboard UIDs/data source UIDs—never credentials.
5. Test with a Viewer account and the exact tenant.
6. Confirm links do not inadvertently carry sensitive variables from the parent dashboard.

## 9. Sharing Dashboards, Snapshots, Exports, and Screenshots

“Sharing” takes multiple forms with differing risk profiles. Know whether you are sharing **configuration**, **access**, or **queried log data**.

| Mechanism | What Can Be Exposed | Rule |
|---|---|---|
| Standard dashboard URL | UID, variables, time range, panel structure | Share only with authorized users; keep secrets out of URLs |
| Explore link | Query, labels, time range, and potentially field values | Audit query/variables before sending |
| Dashboard snapshot | Snapshot may embed queried panel data at creation time | Create/share only if approved; inspect embedded data carefully |
| Public dashboard / shared view | Can expose views outside the team depending on config | Do not use for sensitive logs without security approval |
| Dashboard JSON export | Queries, datasource UIDs, variable definitions, links, descriptions | Review file before committing/sending |
| Log download CSV/JSON | Log contents and returned fields | Handle as sensitive data; store in controlled locations |
| Screenshot | Titles, displayed fields, raw lines, tooltips, URL, account context | Review both content and browser chrome before sharing |

### 9.1. Dashboard URLs Do Not Grant Permissions

A Grafana URL typically points to a dashboard and context; recipients still require authentication/permissions per config. Yet never assume “unlisted” links are safe: public dashboards, anonymous access, shared snapshots, or reverse proxies can alter access boundaries.

Before sending:

- Test the link with the recipient's account or equivalent role.
- Verify folder/dashboard permissions and datasource access.
- Confirm the selected tenant/environment.
- Check whether query strings carry out-of-allowlist values.
- Do not attach snapshots or raw log exports unless needed.

### 9.2. Snapshots and Public Sharing

Snapshots can bundle panel data so recipients view it without querying the live backend. Thus, snapshots preserve point-in-time data even after filters change or source data expires retention. Use snapshots only when permitted by organizational policy and after content review.

Public dashboards/shared views can expose data to unauthenticated users depending on setup/edition. Never use them to share logs carrying personal data, restricted internals, or sensitive trace context without formal review and approval.

### 9.3. Exports and Screenshots

CSV/JSON downloads can contain more fields than visible columns depending on export behavior. Dashboard JSON can expose queries, links, variable defaults, and internal descriptions. Screenshots can leak:

- An expanded log line inside Log Details.
- Tooltips showing fields outside table columns.
- URL query strings.
- Internal tenant, cluster, customer, or service names.
- Browser tabs, user identity, or notifications.

Before exporting or capturing screenshots, tighten the time range, use synthetic data whenever possible, and inspect the entire image/file.

## 10. Permissions: Enforcing Protection in Grafana and Backends

Hiding a field, panel, variable, or tab **is not access control**. Any user permitted to query Loki can run another Explore query, open Log Details, or download data if the backend allows it.

### 10.1. Apply Least Privilege

- Grant permissions by folder/dashboard and required role.
- Restrict edit, share, export, and datasource management rights.
- Use datasource credentials/service accounts with read-only minimal privileges.
- Separate datasources or tenants for environments/data requiring security boundaries.
- Review RBAC and datasource permissions per your Grafana edition/version.
- Protect Loki tenants/backends with authentication, authorization, and network controls.
- Never embed credentials in dashboard JSON, variable defaults, or URLs.

### 10.2. Multi-Tenancy and Tenant Identity

In multi-tenant Loki, requests may route by tenant identity/headers configured on the datasource/backend. Never put tenant tokens or auth headers into share links. Verify Viewer accounts can query only authorized tenants and cannot switch tenants by tampering with variables or URLs.

**Data source UID is not access control.** UIDs identify sources in Grafana; authorization must still be enforced by Grafana and the backend.

### 10.3. Testing with Real Roles

1. **Authorized Viewer:** reads matching logs in the granted tenant; sees no out-of-scope data.
2. **Unauthorized Viewer:** cannot access other folders/datasources/tenants by editing URLs or variables.
3. **Editor:** can edit dashboards within scope yet cannot view secrets excluded/ungranted by the backend.

If all users share one overly broad datasource credential, folder permissions alone may not isolate backend data. Design credentials/tenants to align with your authorization model.

## 11. Retention, Deletion, and Data Copies

Once sensitive logs are ingested, copies can exist across many places:

- Loki chunks/index or object storage.
- Replicas, caches, and query result caches.
- Storage backups/snapshots.
- Downloads on user machines.
- Tickets, chats, emails, and screenshots.
- Downstream SIEM/analytics systems receiving the same logs.

Grafana redaction does not erase these copies.

### 11.1. Retention Must Match Purpose and Policy

Retain logs only as long as needed for operations, investigations, and approved obligations. Shorter retention limits exposure duration, yet never replaces keeping secrets out of logs and enforcing permissions.

In Loki, retention depends on schema, storage, compactor, and tenant/rule configurations per architecture. Changing retention does not instantaneously purge copies/backups. Follow governed admin procedures and verify results on actual storage.

### 11.2. When Ingested Logs Must Be Deleted

Loki deletion workflows depend on version/configuration and compactor/delete request mechanisms. Never manually delete files from object storage, as that can corrupt index/chunk consistency. Follow approved operational procedures:

1. Identify tenant, stream, time range, and record scope.
2. Restrict access during remediation.
3. Execute supported deletion mechanisms and verify completion status.
4. Address replicas, caches, backups, exports, and downstream systems.
5. Document remediation evidence without copying exposed secrets into tickets.

If live credentials leaked, **rotate/revoke them immediately** per security procedure, assess access logs, and investigate unauthorized use. Deleting logs never invalidates leaked credentials.

## 12. Detecting and Responding When Logs Already Contain Sensitive Data

~~~mermaid
flowchart TD
    A[Detect secret/PII in logs] --> B[Restrict access and sharing]
    B --> C{Active credential present?}
    C -->|Yes| D[Revoke/rotate per procedure]
    C -->|No| E[Assess data class and scope]
    D --> E
    E --> F[Identify tenant, time range,<br/>replicas, and copies]
    F --> G[Redact/delete via approved mechanism]
    G --> H[Check tickets, exports,<br/>snapshots, backups, downstream]
    H --> I[Fix source/collector and test]
~~~

Required steps:

1. **Never copy-paste the exposed value** into chat messages, tickets, or reports.
2. Restrict who can run the related queries/view logs.
3. If an active password/token/key leaked, revoke/rotate it per security policy.
4. Identify every tenant, stream, time range, export, and storage location containing the data.
5. Perform deletion/redaction via supported mechanisms; verify related copies.
6. Audit application, middleware, collector, and all other ingest paths to prevent recurrence.
7. Check audit/access logs per permissions to assess exposure scope.
8. Log the incident by reference ID and data category—never recording the secret itself.

If personal or regulated data leaked, escalate to your organization's incident/privacy/compliance teams. Do not independently determine legal notification duties or deadlines without confirmation from authorized teams.

## 13. Designing a Secure Logs Dashboard

### 13.1. Suggested Layout

~~~text
Checkout — Production error logs

[Environment: prod] [Service: checkout] [Time: Last 30 minutes]

+-------------------------------------------------------------+
| Error count / rate (aggregate metrics, no customer fields)  |
+-------------------------------------------------------------+
| Time | Level | Event | Route template | Status | Duration   |
+-------------------------------------------------------------+
| [Selected log line — sanitized message]                     |
| Log Details: approved fields only; internal trace link      |
+-------------------------------------------------------------+
| Runbook / Explore link (authenticated, scoped)              |
+-------------------------------------------------------------+
~~~

Dashboards do not need customer names, emails, account numbers, or request bodies to be useful. When entity-specific lookup is needed, use authorized business systems with proper lookup mechanisms instead of turning log dashboards into personal-data viewers.

### 13.2. Panel Configuration

1. Use Loki stream selectors bounding service/environment and time range.
2. Parse only fields needed for investigation, such as `level`, `event`, `status_code`, `duration_ms`.
3. Configure displayed fields on an allowlist basis.
4. Keep sanitized raw messages; do not enable every field by default.
5. Use titles describing log type and scope, never record values.
6. Inspect Log Details to confirm no secrets sit in raw lines/metadata.
7. Enable data links only to authenticated dashboards/Tempo.
8. Disable downloads if users do not need exports.

### 13.3. Illustrative Query

~~~logql
{service_name="checkout", environment="prod"}
| json
| level=~"warn|error"
| line_format "{{.level}} {{.event}} status={{.status_code}} duration={{.duration_ms}}ms"
~~~

This query only formats lines for quick reading. It **does not prove raw logs are clean**. Designers must still verify raw records, parsed fields, and structured metadata using appropriately authorized accounts.

## 14. Lab: Auditing Sensitive Data Before Sharing a Dashboard

### 14.1. Preparation

You need:

- A lab Grafana dashboard and Loki data source populated with synthetic data.
- A sanitized JSON log carrying no real credentials.
- One Viewer account and one Editor account in the lab scope.
- If testing trace links, lab Tempo with a synthetic trace and matching permissions.

Never use production logs containing real PII/secrets for practice. Generate synthetic records with dummy values like `example.invalid` or `REDACTED_TEST_VALUE`.

### 14.2. Step 1 — Classify Fields

Given the synthetic record:

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "environment": "prod",
  "event": "payment_authorization_failed",
  "route": "/checkout",
  "status_code": 503,
  "duration_ms": 840,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "customer_email": "person@example.invalid",
  "authorization": "REDACTED_TEST_VALUE"
}
~~~

Label each field:

- Safe to display: `timestamp`, `level`, `service`/`environment`, `event`, route template, `status_code`, `duration_ms`.
- Access-controlled: `trace_id`.
- Do not ingest into operational logs: `customer_email` and `authorization`.

This is a classification exercise, not a recommendation to emit `authorization` and redact later. In real systems, strip it at the source before emitting logs.

### 14.3. Step 2 — Design an Allowlisted Record

Construct a clean record holding only approved fields. Confirm no customer email, credential, cookie, or raw payload remains. Keep `trace_id` under access policy if trace linking is needed.

### 14.4. Step 3 — Ingest and Query

1. Ship the synthetic record through the lab pipeline.
2. Select the stream via safe indexed labels like service/environment.
3. Parse JSON and inspect ingested fields.
4. Open Log Details: raw line, labels, parsed fields, and structured metadata.
5. Confirm fields removed at source are absent from both the raw line and field groups.

### 14.5. Step 4 — Review Dashboard Presentation

1. Title the panel **Checkout — Production error logs**.
2. Display only `timestamp`, `level`, `event`, `route`, `status`, and `duration`.
3. Open Log Details and check the raw line.
4. Confirm titles/descriptions/legends never interpolate customer values or free-text variables.
5. Confirm data links pass only standardized environment, service, and time range.

### 14.6. Step 5 — Audit Sharing

1. Generate an authenticated lab dashboard URL.
2. Confirm query strings carry no secrets/PII.
3. If testing snapshots, inspect embedded panel data and keep within lab only.
4. Test log export and verify the file contains only synthetic data.
5. Take a screenshot and inspect tooltips, Log Details, URL, and tenant name.

### 14.7. Step 6 — Test Permissions

1. Open the dashboard as an authorized Viewer.
2. Open it as a Viewer lacking datasource/folder/tenant access.
3. Attempt editing variables or URLs to point out of scope.
4. Confirm backend/Grafana rejects access; never rely solely on hidden dropdowns.

**Completion criteria:** source records are clean, displayed fields match the allowlist, titles/links carry no sensitive values, exports/snapshots are controlled, and permissions are verified with real roles.

## 15. Pre-Publish and Pre-Share Checklist

### Log Source and Ingestion

- [ ] Application never logs passwords, tokens, cookies, private keys, or credentials.
- [ ] Request/response bodies and exceptions audited so full objects are not serialized.
- [ ] Schema uses allowlists and route templates.
- [ ] Collector redaction acts as defense-in-depth, not the sole safeguard.
- [ ] Labels are low-cardinality and free of PII/secrets.
- [ ] Structured metadata and parsed fields are classified.

### Dashboard and Log Details

- [ ] Dashboard/panel titles contain no customer identifiers or raw values.
- [ ] Descriptions/annotations contain no secrets or sensitive stack traces.
- [ ] Displayed fields include only essential columns.
- [ ] Log Details/raw lines inspected; hidden fields are not assumed deleted.
- [ ] Log Context, field statistics, and filters do not leak data across permissions.
- [ ] Trace IDs/links appear only within authorized scopes.

### URLs, Sharing, and Exports

- [ ] URLs contain no tokens, cookies, passwords, PII, or sensitive free-text search terms.
- [ ] Data links pass only allowlisted, URL-encoded values.
- [ ] Snapshots/public sharing approved if used.
- [ ] CSV/JSON exports and screenshots reviewed.
- [ ] Links tested with a recipient-level account.

### Permissions and Data Lifecycle

- [ ] Folder/dashboard/datasource permissions follow least privilege.
- [ ] Backend tenant/auth/network controls verified.
- [ ] Viewers cannot alter URLs to cross tenant boundaries.
- [ ] Retention and deletion policies defined.
- [ ] Incident procedure exists for already-ingested secrets/PII and copies.
- [ ] Clear owner assigned for schema governance and periodic audits.

## 16. Self-Check Exercises

### Exercise A — Is a Hidden Field Safe?

A Logs panel omits `authorization` from displayed fields, yet the raw JSON line still contains the header. Can the dashboard be considered safe regarding secrets?

**Answer:** No. Users authorized to read raw lines/Explore can still view it. Prevent logging secrets at the source or redact before ingest, then remediate stored copies if any.

### Exercise B — Can Titles Leak Data?

A panel is titled “Failed payment for customer@example.invalid”. Even if viewers do not open the panel, the title shows up in dashboard lists and screenshots. How do you fix it?

**Answer:** Use an event-category title such as “Checkout — payment authorization failures”; never put customer identifiers into titles.

### Exercise C — Should Trace ID Be a Label?

A team wants faster trace lookup by promoting `trace_id` into an indexed label.

**Answer:** Avoid this in Loki stream labels because unique IDs cause high cardinality. Use parsed fields or structured metadata if supported, and restrict access permissions.

### Exercise D — Token in URL

A data link passes a `token` query parameter to open dashboards without logging in again. Why is this dangerous?

**Answer:** URLs persist in browser history, proxy logs, tickets, chats, and copies. Authentication must use supported auth flows—never credentials in URLs.

### Exercise E — Is Collector Redaction Enough?

An Alloy pipeline strips the `password` field, yet the application has a secondary path shipping logs straight to Loki. What is the risk?

**Answer:** Direct ingestion bypasses collector redaction; secrets can still reach Loki. Eliminate secrets at the source, govern all ingest paths, and verify raw data.

### Exercise F — Snapshots vs. Dashboard URLs

One user shares a dashboard URL with a colleague; another generates a snapshot embedding panel log records. Do both carry identical risks?

**Answer:** No. Dashboard URLs normally enforce live access checks and re-query the source; snapshots can embed point-in-time panel data at creation time. Review snapshots separately.

### Exercise G — Secret Already Ingested

An active API token shows up in Loki. Is deleting the log entry enough?

**Answer:** No. Revoke/rotate the credential per security procedures, restrict access, scope all copies, delete via supported mechanisms, audit access/downstream logs, and fix the log emitter.

### Exercise H — Structured Metadata

A team puts emails and tokens into structured metadata because they are not indexed labels. Is this safe?

**Answer:** No. Structured metadata remains attached to records and can be queried/displayed; it is not secret storage. Never log tokens; strip or govern personal data per policy.

### Completion Checklist

- [ ] Identify secrets, PII, financial data, and linkable identifiers.
- [ ] Distinguish source redaction, collector redaction, query filtering, and display hiding.
- [ ] Design allowlist-based log schemas.
- [ ] Keep sensitive data out of labels, structured metadata, and titles.
- [ ] Choose displayed fields and Log Details per minimum need.
- [ ] Control data links, variables, and URL query strings.
- [ ] Distinguish dashboard URLs, snapshots, exports, and screenshots.
- [ ] Verify RBAC, datasource permissions, and tenant isolation.
- [ ] Understand retention/deletion and managing data copies.
- [ ] Know the incident response workflow when secrets were ingested.

## 17. Official References

- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/).
- [Grafana — View logs and Log Details](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/view-logs/).
- [Grafana — Loki labels](https://grafana.com/docs/loki/latest/get-started/labels/).
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/).
- [Grafana Loki — Log queries and LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana — Loki data source configuration](https://grafana.com/docs/grafana/latest/datasources/loki/configure/).
- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/).
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Grafana — Data source permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/data-source-permissions/).
- [Grafana Loki — Retention](https://grafana.com/docs/loki/latest/operations/storage/retention/).
- [Grafana Alloy — Process logs](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.process/).

**Takeaway:** sensitive data must be **kept out of logs right at the source**; collector redaction serves as an added layer. Labels, parsed fields, and structured metadata all require classification and governance. Titles, displayed fields, Log Details, data links, snapshots, exports, and screenshots are all exposure surfaces. Hiding a field does not erase raw records, URLs are not secret storage, and dashboard permissions never replace backend/tenant authorization. Designing a secure log dashboard means keeping only what operations require, stripping the rest, and verifying permissions along the entire data path.
