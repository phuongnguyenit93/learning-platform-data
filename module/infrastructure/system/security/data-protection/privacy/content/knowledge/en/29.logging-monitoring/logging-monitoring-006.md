# Restricting log viewers: Log access control to protect privacy

## 1. Why must log viewers be restricted?

System logs help investigate incidents, detect attacks, troubleshoot bugs, monitor operations, and provide audit evidence. However, logs can also contain or allow inference of **personal data**: IP addresses, user identifiers, login timestamps, access history, devices, approximate locations, URL paths, order details, error messages, or API request payloads.

For example, a log line like the following may help an engineer find a bug while simultaneously exposing email, phone number, and order contents:

```text
2026-11-30T03:15:42Z ERROR order-api
user=lan.nguyen@example.test phone=+84-901-234-567
POST /orders requestBody={"items":[...],"address":"..."}
```

If every developer, support agent, or operations partner can search and export all logs, a single permission misconfiguration or compromised account can expose the data of many individuals. The fact that data resides in "technical logs" **does not exempt it from privacy protection obligations**.

**Restricting log viewers** means designing and operating mechanisms that permit only **the right person, for the right purpose, with the right data, in the right scope, and at the right time** to view or extract log information. Controls must span UIs, query APIs, analytics tools, exports, backups, and log platform admin rights.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, this requirement connects to the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, *Privacy by Design*, sharing governance, retention, data deletion, data subject rights, and privacy impact assessment. Log-viewer access control is vital, yet it cannot replace **preventing unnecessary data from being logged at the source**.

### Learning objectives

After this lesson, learners will be able to:

1. Identify sensitive data types that may appear in logs and all access paths to logs.
2. Design permissions for viewing, searching, unmasking, exporting, and administering logs under the principle of least privilege.
3. Combine RBAC, ABAC, environment isolation, and tenant scoping to prevent over-privileged access.
4. Establish procedures for temporary access, emergency access, and auditing of log viewing.
5. Verify control effectiveness in operations and handle privacy rights requests.

## 2. Identifying which logs to protect and from whom

Effective access control is impossible without knowing where logs reside and what they contain. A minimal inventory should include:

| Log source | Data that may appear | Risks of overly broad viewing |
| --- | --- | --- |
| API gateway, reverse proxy | IP, URL, user agent, status code, request ID | Inferring access patterns, identifying via paths or parameters |
| Business applications | User ID, email, order ID, processing errors, sometimes request bodies | Disclosing customer data or transaction contents |
| Authentication and authorization | User ID, login timestamps, IP, device, denial decisions | Exposing activity history and account security details |
| Databases | Queries, connection accounts, errors, sometimes parameter values | Exposing data inside SQL or enabling per-person activity tracking |
| Observability/APM/tracing | Spans, traces, metadata, error messages, paths | Linking behavior across services and leaking payloads in traces |
| Security/SIEM | Anomaly detection events, identifiers, network addresses | Building behavioral profiles, exposing investigative sources and security info |
| Support tools and log exports | Screenshots, CSVs, ticket attachments | Replicating data outside the log platform's governance boundary |

The threat model is not limited to external attackers. Account for **over-privileged insiders**, compromised employee accounts, contractors with temporary access, operations vendors, integrated apps reading logs via API, and administrators able to self-escalate privileges.

Actions carry different risks: viewing summary charts, searching events, reading raw messages, unmasking a field, downloading thousands of rows, and editing access policies should not be lumped into one single `log_access` permission.

## 3. Access control design principles

### 3.1. Grant only permissions needed for the job

Apply **least privilege** and **need to know**: only staff whose duties genuinely require the information may view it, at the lowest level of detail sufficient to complete their task.

- Support staff usually need only the processing status of **an assigned request**, not logs for all customers.
- Developers usually need error codes, service names, and trace IDs, not customer emails or actual request contents.
- Security responders may need to view authentication logs within a bounded time window, tied to on-call shifts and cases.
- Auditors usually need evidence of policies and access histories, not necessarily all raw personal values in logs.

Enforce **default deny**: whenever grant conditions are missing, the system must deny access. Permissions are granted by job role and context, not by tool convenience.

### 3.2. Limit by processing purpose

Having permission to sign in to a log tool does not authorize using the data for arbitrary purposes. Purposes attach to valid activities such as troubleshooting a ticket, investigating a security alert, or verifying access events for audit obligations. Log data must not be reused for profiling, individual tracking, or behavioral research outside defined purposes without an appropriate basis and assessment.

Where possible, require users to select a **case or ticket ID** before querying logs containing personal data. The system should verify that the user is assigned to that case.

### 3.3. Limit scope and duration

Permissions should be constrained by environment (production/staging), tenant, service, log category, field types, query time range, and session validity duration. When an on-call shift or incident ends, elevated permissions must automatically expire.

For example, granting **read access to payment service error logs in production for 60 minutes** is safer than indefinite access to all production logs. Exact durations must reflect job needs and organizational policy; "60 minutes" here is purely illustrative.

### 3.4. Separation of duties

No single person or account should simultaneously **grant themselves sensitive log access, read the data, edit/delete access audit logs, and disable alerts**. Infrastructure admins may need to operate log storage clusters without automatically holding rights to read all log contents. Separating policy management, system admin, key management, and auditing reduces privilege abuse risk.

## 4. Log classification and visibility tiers

Classification is based on the **actual content of data fields**, not labels like `INFO`, `WARN`, or `ERROR`. An `INFO` line may hold personal data, while an `ERROR` line sometimes contains only a technical error code.

| Data category | Examples | Default visibility | Conditions for deeper access |
| --- | --- | --- | --- |
| Low-sensitivity operational info | Service name, error code, latency, aggregated error counts | Role-restricted operational dashboards | Scoped by role and environment |
| User-linkable data | Internal user ID, IP, session-linked trace ID | Token/reference ID or coarsened values | Requires clear purpose and query scope |
| Direct personal data | Email, phone number, address, person's name | Hidden in plaintext by default | Special grant for necessary cases, with auditing |
| Highly sensitive data | Health details, detailed financial info, ID documents | Avoid logging; if mandatory, isolate strictly | Separate evaluation of purpose, basis, permissions, and controls |
| Authentication secrets | Passwords, session tokens, API keys, private keys, OTP codes | **Do not log** | Never build a "view from logs" workflow; treat as incident if leaked |

This is a practical framework; organizations must align it with their data classification policies and applicable legal regulations. Masked, hashed, or tokenized data **can still be personal data** if linkability or re-identification remains.

## 5. Role-based and attribute-based access control

### 5.1. RBAC: role-based permissions

**Role-Based Access Control (RBAC)** assigns baseline permissions to roles rather than arbitrarily to individual employees. Separate at least the following actions:

- `log.dashboard.view`: view aggregated metrics.
- `log.search.masked`: query and view events with sensitive fields masked.
- `log.search.sensitive`: view sensitive fields under approved conditions.
- `log.export`: export a log subset verified for scope and fields.
- `log.policy.manage`: modify access policies without automatically gaining data read rights.
- `log.access_audit.read`: read audit logs of who viewed/exported logs.

Illustrative starter permission matrix, to be tailored to specific duties:

| Role | Summary dashboards | Search masked logs | View sensitive fields | Export logs | Policy administration |
| --- | --- | --- | --- | --- | --- |
| Software engineer | By assigned service | By service/environment | No by default | No by default | No |
| On-call ops / SRE | By on-call scope | By owned systems | Only with justification & approval | Conditional | No |
| Security analyst / SOC | By duty scope | By shift/case | Conditional by case | Conditional, bounded | No |
| Customer support | Relevant status details | Via restricted business UI | No by default | No | No |
| Audit / privacy | Compliance reports, access logs | Minimal evidence when needed | Only when process permits | Conditional | No |
| Log platform admin | Infrastructure health | Technical metadata needed for ops | No by default | No by default | Via change-control workflow |

"Conditional" cells do not grant automatic rights. They denote cases requiring explicit approval or detailed policy evaluation. The goal is to avoid giving a role full access simply because it occasionally performs a rare task.

### 5.2. ABAC: context-based permissions

RBAC alone struggles with questions like "can this person view customer logs for tenant X during the current on-call shift?" **Attribute-Based Access Control (ABAC)** adds attributes of the requester, resource, and context:

| Attribute group | Examples |
| --- | --- |
| Requester | SSO identity, role, owning team, employment status, auth assurance level |
| Resource | Service, environment, tenant, data label, requested fields |
| Business context | Purpose, ticket ID, severity, case owner |
| Time and session | On-call shift, grant expiry, approval time, session risk |
| Action | View summary, query, read raw, unmask, export, edit policy |

Example: an engineer is allowed `log.search.masked` if `service ∈ assigned_services` and `environment = staging`; viewing production requires an elevated session and a valid ticket. If logs span multiple tenants, require `requested_tenant ∈ authorized_tenants`.

**Never trust client-declared attributes**: `tenant_id`, `role`, or `approved=true` in a query body is not authorization proof. Decision attributes must originate from authenticated identities and trusted policy sources.

## 6. Control architecture: enforcing at query and data layers

A logging system may hold the same data across indexes, dashboards, APIs, export files, and backups. UI-only controls fail if users can call APIs directly or access storage buckets.

```mermaid
flowchart TD
    A[User or service] --> B[SSO/MFA and identity authentication]
    B --> C[Log query gateway]
    C --> D{Policy engine: permissions, purpose, scope, time}
    D -->|Deny| E[Controlled denial message]
    D -->|Allow| F[Filter tenant, log source, time window]
    F --> G[Log store / index]
    G --> H[Mask fields or return allowed granularity]
    H --> I[Dashboard / API response]
    D --> J[Access audit log]
    H --> J
    E --> J
    I --> K{Data export requested?}
    K -->|Yes| L[Verify export rights, scope, and expiry]
    L --> M[Controlled and tracked export file]
    L --> J
```

The flow above describes logical control points. Specific log products may implement this via index-per-tenant, document/field-level permissions, query proxies, row-level security, or separate storage clusters. Regardless of implementation, ensure **every legitimate access path enforces the same policy**.

### Mandatory review points

1. **Centralized authentication:** log in with individual or managed service identities; require MFA for sensitive rights and bound sessions; prohibit account sharing.
2. **Backend enforcement:** the log search/read layer checks permissions even if the UI already hides buttons or fields.
3. **Tenant and environment isolation:** production, staging, and different customers must have verifiable access boundaries.
4. **Field-level filtering:** hide, transform, or strip fields before returning data; direct API queries must return the exact same visibility as the UI.
5. **Admin rights distinct from read rights:** infrastructure ops accounts do not automatically get permission to read logs containing personal data.
6. **Protect secondary stores:** buckets, snapshots, cold storage, backups, BI exports, and error-reporting tools must all carry matching permissions.
7. **Machine accounts:** API keys or service accounts may read only needed log subsets, with clear scopes and credential lifecycles.

## 7. Data masking, collection minimization, and field-level visibility restrictions

**The most effective control is keeping unnecessary data out of logs.** Dashboard masking is only a supplemental shield: raw values may still sit in storage, backups, memory, exports, or another API.

### 7.1. Designing minimal log events

Instead of logging full request bodies or headers, keep only information sufficient for technical goals:

```json
{
  "timestamp": "2026-11-30T03:15:42Z",
  "event_type": "order.create.failed",
  "severity": "ERROR",
  "service": "order-api",
  "environment": "production",
  "tenant_id": "org_42",
  "trace_id": "trc_8fa2c9",
  "subject_ref": "usr_scope_B7M2Q9",
  "error_code": "ORDER_VALIDATION_FAILED",
  "http_status": 400,
  "latency_ms": 124
}
```

This is illustrative data. `subject_ref` is a reference ID that does not display an email or name; nevertheless, it can still link one person's events and must be classified, permissioned, and retention-bound as identifiable data. `trace_id` can also become linkable data when joined with another system.

Technical guidelines:

- **Allowlist logged fields:** permit only a defined list of needed fields rather than freely serializing whole error or request objects.
- **Redaction at source or pre-indexing:** strip passwords, session cookies, Authorization headers, OTP codes, secret keys, and payloads with unneeded data.
- **Role-based masking:** standard viewers receive masked data. When viewing raw values is required, use an audited privilege-elevation flow.
- **Controlled pseudonymization:** if user-level reconciliation is needed, use scoped reference IDs; avoid one system-wide static identifier for every purpose.
- **Verify filter accuracy:** multi-format logs, Unicode, nested errors, and free-form data can evade masking filters. Never rely solely on simple regexes.
- **Do not assume hashing equals anonymization:** IPs, phone numbers, and emails can often be guessed or matched; if linkage IDs are needed, evaluate key-protection and scoping mechanisms.

### 7.2. Which fields must be blocked before writing?

Prioritize never writing any secret authentication credentials. Avoid logging full JSON bodies with personal data, ID document images, financial/health data, sensitive URL parameters, or secret values embedded in SQL statements. If investigating a field is mandatory, design a scoped, time-bound, properly approved collection mechanism rather than enabling full logging service-wide.

For exceptions and stack traces, log error type, code location, and request ID, but inspect messages because external libraries or services sometimes embed sensitive inputs in error text. Protection applies to error logs, distributed traces, dumps, and incident trackers alike.

## 8. Illustrative access policy

Policies can be modeled with explicit conditions. The following example is a **pseudo-policy to explain the reasoning**, not a configuration ready to load directly into a product:

```yaml
policy_id: log-access-production
default_effect: deny

rules:
  - id: operations-masked
    effect: allow
    actions: [log.dashboard.view, log.search.masked]
    when:
      role: sre
      environment: production
      service_in: requester.assigned_services
      tenant_in: requester.authorized_tenants
      session_mfa: true
    fields: [timestamp, service, trace_id, error_code, http_status]

  - id: incident-sensitive
    effect: allow
    actions: [log.search.sensitive]
    when:
      role: incident_responder
      active_incident: true
      ticket_assigned: true
      approval_valid: true
      just_in_time_grant: true
      session_mfa: true
      tenant_in: requester.authorized_tenants
    fields: [approved_incident_fields]
    max_query_window_minutes: 60

  - id: export-controlled
    effect: allow
    actions: [log.export]
    when:
      export_approval_valid: true
      purpose_documented: true
      data_scope_approved: true
    export_expiry_minutes: 30
    audit_required: true
```

A real implementation must validate `assigned_services`, `authorized_tenants`, approvals, and expirations from trusted sources. The system must deny if values are missing, expired, or conflicting; sending `approval_valid: true` in the request confers no rights. Column/field controls must execute before returning data, never relying on client-side filtering.

Example service-layer read authorization check:

```text
search_logs(identity, request):
    assert identity.is_authenticated
    policy = evaluate_policy(
        subject = identity,
        action = request.action,
        resource = request.log_source,
        context = approved_context(request.ticket_id, identity)
    )
    if policy.denied:
        audit_access(identity, request, decision="denied")
        return access_denied

    query = server_side_restrict(
        log_source = policy.allowed_sources,
        tenants = policy.allowed_tenants,
        time_window = policy.allowed_time_window,
        requested_filters = request.filters
    )
    rows = log_store.execute(query)
    safe_rows = project_only_allowed_fields(rows, policy.allowed_fields)
    audit_access(identity, request, decision="allowed", result_count=len(rows))
    return safe_rows
```

The code illustrates the decision flow without covering all production requirements. Enforce result size caps, pagination, broad-query limits, timeouts, cache controls, and API authorization. If the log store natively supports permissions, storage-layer rules should reinforce gateway policies. Avoid giving the application a single account that bypasses all boundaries and only filters data in the UI.

## 9. Temporary and emergency access

A production incident may require an engineer to view extra log details to find root cause. This permission must never turn into standing access.

### Just-in-Time Access (JIT)

Sample workflow:

1. The responder states the **incident ID, justification, log source, data scope, and duration** required.
2. The system verifies role, on-call shift, ownership scope, and sensitivity tier; requires independent approval where policy dictates.
3. Grants a short-lived elevated session bound to MFA, permitted actions, and approved dataset.
4. Logs the decision, queries executed, any unmasking/exports, and anomalous signs.
5. Permissions auto-expire; approvers or incident commanders can revoke early.

Simply "debugging urgently" is not enough to grant access to all logs. If the task only needs error codes and trace IDs, there is no need to expose email fields.

### Break-glass Access

When normal approval flows cannot run during a severe outage, design a pre-governed **break-glass** mechanism: dedicated identity or temporary elevation, strong authentication, mandatory justification, expiration, immediate alert to accountable owners, and mandatory post-incident review. Limit data fields and log sources as much as practical; never permit altering access history to hide actions.

For example, during an account-takeover attack, SOC needs authentication logs for the affected accounts. Granting search access for a specific time window, event group, and tenant is usually far safer than granting `admin` across the entire logging platform.

## 10. Audit logging of log viewing itself

Enforcing permissions only at login time is insufficient. You need to know **who looked up what, when, for what reason, and whether allowed or denied**, to detect abuse and prove policy enforcement.

Example access audit event:

```json
{
  "time": "2026-11-30T03:20:14Z",
  "actor_id": "employee_371",
  "session_id": "ses_29b6",
  "action": "log.search.masked",
  "decision": "allow",
  "purpose": "incident_investigation",
  "ticket_id": "INC-2041",
  "resource_scope": "production/order-api/org_42",
  "queried_time_range_minutes": 30,
  "returned_event_count": 27,
  "policy_id": "log-access-production",
  "request_id": "audit_req_6cb8"
}
```

Audit logs should record at a minimum: authenticated real identity, role/permission used, purpose, log source and tenant scope, action, timestamp, decision, and result count (where appropriate). For unmasking or exports, also log justification, approval ID, approver, field scope, destination, export expiry, and sufficient reference IDs for investigation.

**Never copy sensitive queries, secret search terms, or full results into the audit log.** For example, if a user searches by email, the audit log can record the filter category or a protected reference instead of copying the email. Audit logs also contain employee personal data and require access control, purpose limitation, retention, and integrity protection.

To reduce trail-tampering risk, isolate audit storage permissions from the primary system; apply policy-aligned tamper protection, time synchronization, and alerts if auditing stops. Someone managing operational logs must not be able to delete audit records of their own accesses.

### Signals requiring alerts

- An account querying logs across unusually many tenants or scanning very wide time ranges.
- Sharp spikes in sensitive log reads or data export counts.
- Access outside shifts, outside duties, or lacking a valid ticket.
- Repeated break-glass usage, unusually long sessions, or incomplete post-incident reviews.
- An account newly granted sensitive privileges rapidly exporting large volumes.
- Access originating from tools/APIs bypassing standard policy enforcement points.

Alerts must be tuned to avoid collecting extra unnecessary personal data and minimize false positives disrupting legitimate work.

## 11. Controlling log exports, copying, and sharing

Permission to **view on screen** does not imply permission to **bulk download**. CSV files, JSON dumps, screenshots, ticket attachments, and copies pasted into team chats can all become unmanaged new data stores.

For export functionality, enforce:

1. Export permission separate from view permission, evaluated by purpose and data volume.
2. Server-side filters on tenant, time window, data fields, and row limits; reject out-of-scope queries.
3. Approval for sensitive or broad exports, with explicit justification and recipient unit.
4. Export files stored in a managed location with proper encryption, short-lived download URLs, downloader checks, auto-expiration, and policy-based deletion.
5. Audit events for file creation, download, and sharing; where needed, embed origin markers and DLP alerting.

Do not feed logs into AI tools, external support services, personal storage, or shared drives by default. If sharing with a vendor is required, assess data scope, purpose, protection duties, retention period, onward-transfer restrictions, and applicable legal conditions. Sharing a tokenized dataset may still carry re-identification or profile-linkage risks.

## 12. Logs in the personal data lifecycle

Log viewer permissions cannot be separated from the source system's data governance principles.

| Stage | Questions to resolve | Log-related controls |
| --- | --- | --- |
| **Purpose specification** | Why log this event? Who needs to use it? | Log necessary events; define reader roles and granularity |
| **Minimal collection** | Are raw IPs, emails, or request bodies truly needed? | Drop unneeded fields, mask or coarsen at source |
| **Transparent notice** | How are users informed about logging and security/ops purposes? | Appropriate disclosures in privacy notices per applicable context |
| **Use and sharing** | Which teams and partners may access logs? | RBAC + ABAC, purpose-based approvals, export controls, and auditing |
| **Retention** | How long must logs stay for operations and security? | Tiered TTL by log type, storage tiering, restricted access to old logs |
| **Subject rights** | How can related data be located, provided, corrected, or deleted? | Log discovery process, request evaluation, valid retention holds, and fulfillment tracking |
| **Impact assessment** | Could logs be used for behavioral tracking or re-identification? | Assess linkage risks, insider access, sharing, and mitigations |

### Retention periods and deletion

Do not retain all logs indefinitely "just in case needed later." Build retention schedules by source type, purpose, applicable obligations, and reasonable investigative needs. Short-term bug-fix logs may have different durations than security logs needed for investigations or evidence. Specific timeframes must rest on legal, contractual, and organizational policy requirements—no single number fits all systems.

When deleting personal data, determine whether the info resides in application logs, traces, audit logs, backups, and exported files. Deletion or access requests must be evaluated against rights scope and valid retention exceptions/obligations. Do not alter security logs in ways that destroy legally required evidence; access restrictions, shortened retention, or dedicated workflows may be needed. Request completion requires evidence and accurate feedback.

### Privacy of log viewers

Auditing employee actions also processes personal data. Organizations should define monitoring purposes, auditor access scopes, retention limits, and appropriate notices. Never turn security monitoring into employee surveillance lacking clear purpose and controls.

## 13. Testing authorization before going to production

Access controls are valuable only when **enforced and verified across every access path**. A testing team can build a request-and-expected-outcome matrix like this:

| Test scenario | Expected result |
| --- | --- |
| Engineer with staging-only rights queries production logs | Denied and audited |
| Tenant A user queries tenant B logs by altering API parameters | Denied or returns zero tenant B data; appropriately audited |
| Support agent searches email of a customer not on assigned ticket | Denied or returns only permitted info |
| User with masked-log rights calls raw-log API | Sensitive fields remain stripped/masked or request is denied |
| JIT session expires while user is actively querying | Subsequent requests re-check and deny expired rights |
| User with dashboard rights calls export endpoint directly | Denied due to lacking export permission |
| Admin edits log policy then searches sensitive logs | Does not automatically gain read access; admin action is audited |
| Audit system encounters failure | Sensitive actions fail closed or follow approved risk controls; never silently skip audit |
| Bucket holding log backups accessed with other credentials | Storage permissions still block unauthorized reads |

Beyond functional tests, inspect privilege-bypass paths via shared caches, direct data paths, index aliases, complex queries, legacy API versions, overly broad service tokens, IAM drift across environments, and third-party integrations. For multi-tenant systems, maintain automated tests against cross-tenant access.

## 14. Practical application scenarios

### Scenario A: Engineer troubleshooting a payment failure

A customer reports a failed payment and provides request ID `req_7412`. The on-call engineer wants to find the production error. The proper design allows searching by request ID within the payment service over a narrow window to view `error_code`, status, trace ID, and latency. Name, card number, address, or request body are hidden by default. If deeper details are genuinely needed, the engineer uses a ticketed JIT workflow granting access to only the approved fields.

Key point: **fixing a specific error does not create a valid need to search every transaction of all customers**.

### Scenario B: Investigating anomalous logins

SOC detects multiple failed logins across a group of accounts within 20 minutes. Investigators have permission to view authentication events, network addresses, and related indicators within case scope. Queries can correlate events by account ID and timestamp; if full subject identification is required, an authorized unmasking step is used. Any exported findings must minimize personal data unrelated to the investigation and carry an expiration limit.

Key point: **defending against attacks may require sensitive information, yet must remain bounded by scope, purpose, time, and audit trails**.

### Scenario C: Operations partner requests a full month of all logs

A support vendor helping debug one specific service requests downloading a month of production logs for all services and tenants. Cross-check the ticket, identify required events, and deliver a filtered, suitably masked subset via a controlled sharing channel. Broad export requests must be reviewed and fulfilled only with valid basis, protection duties, and proper approval.

Key point: **a partner's access must never exceed the defined and agreed need**.

### Scenario D: Log admin has direct storage access

The dashboard enforces fine-grained permissions, yet an administrator holds credentials to read the bucket storing raw log copies directly. They can bypass dashboard field masking and auditing. Add separation between infrastructure admin duties and content read rights; protect buckets with strict IAM, encryption, independent key permissions, direct-access auditing, and managed export paths.

Key point: **protect data at the storage layer, not solely in the display UI**.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Granting `admin` to everyone needing to debug | Too many people can view/export sensitive data | Build granular roles and JIT permissions |
| Only hiding the "Download" button in UI | Export API can still be called directly | Enforce permissions in backend on every endpoint |
| Permissioning by team name without tenant scoping | Users can read logs of other customers | Enforce tenant isolation at query/storage layers |
| Masking only on dashboards while storing raw logs | Exposed via APIs, storage, backups, other tools | Minimize collection and redact at source or ingestion |
| Allowing log exports without tracking exported files | Creates unmanaged copies hard to delete | Approved exports, managed storage, TTL, and auditing |
| Not re-checking permissions after elevation expires | Temporary privileges become standing access | Validate every request; revoke and bound sessions |
| Writing full queries/results into audit logs | Audit logs become a secondary data leak source | Log minimal metadata, protect audit store separately |
| Retaining logs and copies indefinitely | Expands breach blast radius | Purpose- and obligation-based retention/deletion policies |
| Treating tokens or reference IDs as completely anonymous | User profiles can be joined across systems | Assess linkability and issue scoped identifiers |

## 16. Implementation and operations checklist

Before approving log access in a system, verify:

- [ ] Inventoried log sources, data fields, storage locations, and read/export paths (UI, API, storage, backups).
- [ ] Clear purpose defined for each logged data type and each viewer group.
- [ ] Authentication secrets excluded; unneeded personal data stripped/masked at source.
- [ ] Permissions separated for summary viewing, masked viewing, sensitive viewing, exporting, and administration.
- [ ] SSO/MFA, individual and service accounts, and default-deny enforced appropriately.
- [ ] Conditions enforced by environment, service, tenant, timeframe, ticket, and field group.
- [ ] Policies enforced in backend and storage; direct API tests cannot bypass controls.
- [ ] Elevated privileges are time-bound, with JIT/break-glass workflows and post-review where applicable.
- [ ] All sensitive actions audited; audit trail protected against unauthorized modification.
- [ ] Exports require separate permissions, scope limits, managed storage, and deletion schedules.
- [ ] Periodic access reviews, revocation on role change/offboarding, and anomaly monitoring exist.
- [ ] Retention/deletion policies exist, accounting for data subject rights and privacy impact assessment where needed.

### Self-check questions

1. Why is masking phone numbers on a dashboard insufficient if users can still access the API or bucket storing raw logs?
2. Should an engineer assigned only to service A view service B logs when both share a log cluster? Which conditions must be checked?
3. A user may view logs but not export logs. Which endpoints and data sources must enforce this decision?
4. Why do time-bound JIT permissions and audit logs reduce privilege abuse risk?
5. Emails in logs were replaced with a static user code. Is it guaranteed no longer to be personal data? Why?

## 17. Conclusion

Restricting log viewers is part of **Privacy by Design**: designing minimal data flows from the start, authenticating viewers, granting least privilege by purpose and context, governing both queries and exports, and leaving a trustworthy audit trail. Access controls must be evaluated across **all copies and paths of logs**, from applications, SIEM, and APM to APIs, storage, and exported files.

To protect privacy across the entire data lifecycle, organizations must combine this access control with transparent notice, time-bound retention, fulfilling data subject rights, third-party governance, and privacy impact assessment. The goal is not to hinder incident investigations, but to give accountable responders **the exact data needed to complete a valid task, within controlled scope and time**.
