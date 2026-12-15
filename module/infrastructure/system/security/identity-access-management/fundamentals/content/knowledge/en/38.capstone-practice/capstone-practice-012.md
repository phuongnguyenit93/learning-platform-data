# Designing an IAM Audit Dashboard

## 1. Practice Lab Objectives

A useful IAM audit dashboard must help viewers answer: **who did what, to which identity or resource, within which scope, at what time, under which policy, and what was the actual outcome**. Charts of successful or failed logins are only part of the answer.

This practice lab asks to design a dashboard for a multi-tenant SaaS platform. Scope covers authentication, MFA, sessions, account provisioning, RBAC/ABAC changes, federation, workload identities, and privileged permissions. The goal is to connect foundational IAM concepts into an observability system capable of supporting investigations and audits.

Deliverables consist of data and screen designs, without mandatory binding to a specific BI or SIEM tool. A good design must demonstrate all three properties:

- Metrics reflect the exact events and states they claim to represent.
- Viewers can drill down from aggregate numbers to underlying evidence within permitted scope.
- The dashboard indicates when data is missing or delayed, rather than turning silent log sources into a safe state.

Dashboards present evidence and support decisions. They do not by themselves prove full system compliance with a standard, nor replace configuration audits, access reviews, or incident response.

## 2. Problem Statement: Minh An Services Platform

Minh An Services operates an order platform serving multiple enterprise customers. The system comprises a Customer Identity Broker, Workforce IdP, customer applications, business APIs, an account provisioning service, and a time-bounded privileged access mechanism.

Three groups use the dashboard:

| Group | Primary Question | Viewable Scope |
|---|---|---|
| Security team | Are there permission changes or behaviors warranting investigation? | Sources and tenants per assigned duties |
| IAM owner | Are accounts, memberships, permissions, and lifecycles handled properly? | Approved management scope |
| Tenant auditor | Who changed permissions in the tenant and what evidence exists? | Data of that exact tenant |

The problem presents seven audit questions:

1. Who received additional administrative permissions in the selected timeframe, granted by whom, and based on which approval?
2. Were any sensitive operations performed using sessions not meeting the corresponding authentication policy?
3. After an employee departed or a membership was revoked, did target systems enforce the change?
4. Were there any changes to SSO connections, clients, callbacks, or policy configurations?
5. Which workloads are exercising permissions beyond their registered purpose?
6. Which audit sources are delayed, disrupted, or missing required fields?
7. Can a complete chain of permission grant, usage, and revocation events be reconstructed?

Question 6 is a prerequisite for interpreting the remaining six questions. If logs from the privileged access service are missing, the dashboard displaying "no new grants" is insufficient proof that no new grants occurred.

## 3. Starting from Questions and Actions, Not Chart Types

Each dashboard tile needs a metric contract: meaning, source, scope, calculation, limitations, and next action.

Example:

| Tile | Permitted Claimed Meaning | Required Data | Investigative Action |
|---|---|---|---|
| New admin grants | Count of changes successfully applied in window | Permission change events with final outcome | Open actor, subject, grant, and approval |
| Active privileged permissions | Grant status at reference time | Inventory or complete state history | Verify owner, expiration, purpose |
| Overdue revocation requests | Requests lacking on-time completion confirmation | Requests, deadlines, per-target status | Open systems still unconfirmed |
| Delayed audit sources | Sources failing freshness requirements | Pipeline status and source checkpoints | Fix data collection |
| Denied operations | Recorded deny decisions | Authorization decision events | Inspect reason, policy, and resource |

"Number of grants per day" and "number of people currently holding permissions" are two different types of quantities. One person granted and then revoked within the same day still contributes to change counts, yet may not appear in end-of-day inventory.

Do not sum every event containing the word "admin" into a single metric. "Grant requested", "approved", "written to permission store", "applied by target system", and "used" must retain distinct meanings.

## 4. Reference Data Architecture

The design chooses the following processing flow:

```mermaid
flowchart LR
    I[IdP and identity broker] --> C[Authenticated ingestion]
    A[Applications and APIs] --> C
    P[Provisioning and access governance] --> C
    W[Workloads and privileged access] --> C
    C --> R[Controlled raw evidence store]
    C --> N[Normalization and schema validation]
    N --> Q[Dead-letter/error queue]
    N --> E[Deduplicated event store]
    S[Permission inventory and snapshots] --> V[Scoped query views]
    E --> V
    H[Source and pipeline health] --> V
    V --> D[Dashboard and investigation]
```

The raw evidence store preserves received records with appropriate collection metadata. The normalized store serves queries; inventory represents state. They may share physical infrastructure if controls meet requirements, while maintaining each layer's semantics and governance permissions.

Records failing schema validation must not be silently dropped. They must route to an error-handling area, increment error counters, and have an accountable owner. Retaining raw records must also obey data policies; never use "evidence" as an excuse to collect credentials or unnecessary personal data.

Log sources must be authenticated and identified. A `source_id` field self-populated inside JSON by the sender is insufficient proof of origin; collectors must verify against connection identities or designed authentication mechanisms.

## 5. IAM Event Contract

### 5.1. Distinguishing Actor, Subject, and Resource

- **Actor** is the identity executing or initiating the action.
- **Subject** is the affected identity, if the action targets an identity.
- **Resource** is the affected resource or configuration object.
- **Tenant** is the data or permission scope relevant to the event.

For example, an admin employee grants a role to a customer: actor is the employee, subject is the customer, resource may be the grant or membership. Recording only `user_id` easily confuses viewers over who received permissions and who granted them.

In automated flows, the actor may be a workload. When a workload acts at a human's request, record both the executing actor and the initiating human per delegation contract. Never replace the workload with the human's name and lose sight of which component actually executed.

### 5.2. Example Record

The schema below is proposed specifically for this practice lab, not claimed as a standard product schema:

```json
{
  "schema_version": "1.0",
  "source_id": "access-control-prod",
  "event_id": "evt-01842",
  "event_type": "iam.role_assignment.applied",
  "occurred_at": "2026-11-20T03:10:12.100Z",
  "observed_at": "2026-11-20T03:10:12.600Z",
  "ingested_at": "2026-11-20T03:10:13.000Z",
  "environment": "production",
  "tenant_id": "tenant-alpha",
  "actor": {
    "principal_id": "workforce-083",
    "principal_type": "human",
    "identity_domain": "workforce"
  },
  "subject": {
    "principal_id": "customer-426",
    "principal_type": "human"
  },
  "resource": {
    "type": "role_assignment",
    "id": "grant-710",
    "role_id": "tenant-admin"
  },
  "action": "role.assign",
  "outcome": "success",
  "reason_code": "APPROVED_REQUEST",
  "policy_version": "access-policy-42",
  "request_id": "req-510",
  "correlation_id": "change-223",
  "approval_ref": "approval-972",
  "evidence_ref": "audit-evidence/01842"
}
```

Actor, subject, and values in the example are synthetic data. `evidence_ref` is an access-controlled internal reference, not a public URL or link carrying credentials.

### 5.3. Three Timestamps with Distinct Meanings

In this schema:

- `occurred_at`: timestamp when the source reports the event occurred.
- `observed_at`: timestamp when the collector observed the record.
- `ingested_at`: timestamp when the pipeline persisted the record at the defined layer.

OpenTelemetry similarly distinguishes event timestamps from when the collection system observes events. Therefore, not all timestamps in a pipeline should be treated as the same quantity. [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/#field-observedtimestamp).

Timestamps must use a consistent format and timezone in storage; dashboards can display the user's selected timezone. Screen labels and export files must explicitly state the timezone.

If a source clock skews, `ingested_at - occurred_at` can be negative or inaccurately reflect latency. Dashboards must surface groups of untrusted timing data rather than clamping negative values to 0 and claiming a very fast pipeline.

### 5.4. Outcome and Reason Conventions

The design selects `success`, `failure`, `denied`, and `unknown` for the outcome field across event types, with a version-controlled source mapping table.

`denied` is a recorded denial decision; `failure` can be a processing error. A network error calling provisioning is not equivalent to policy denying a permission grant.

`unknown` must never silently convert to `success`. Each event type must specify when it is considered complete. For example, `iam.role_assignment.applied` succeeding means the change was applied at the component named in the contract; never infer all downstream systems have synchronized.

## 6. Required Event Catalog

| Category | Illustrative Events | Details to Retain for Investigation |
|---|---|---|
| Authentication | Login completed, failed, blocked | Principal if identifiable, client, auth source, reason |
| MFA and recovery | Enroll, remove, reset factor | Actor, subject, factor by category, approval |
| Sessions and tokens | Create session, end session, revocation request | Non-secret session or grant reference |
| Account lifecycle | Create, lock, unlock, offboard | Authoritative system, request, per-target outcome |
| Memberships and permissions | Add, change, revoke role or attribute | Tenant, subject, changed permission, policy version |
| Federation | Add issuer, edit callback, change mapping | Which config changed, who changed it, approval workflow |
| Workload identity | Issue credential, rotate credential, use permission | Workload, owner, environment, resource |
| Privileged access | Request, approve, activate, expire | Beneficiary, expiration, rationale, usage session |
| Audit system itself | Edit retention, disable source, read or export logs | Actor, scope, timestamp, and outcome |

Audits and performance telemetry need not share the same sampling policy. If objectives require evidence for every admin permission change, sampled traces cannot serve as the sole source for those changes.

For authentication, define the counting level. One login journey may involve redirects, MFA challenges, and multiple technical requests. This lesson's dashboard counts completion events `iam.authentication.completed` by `attempt_id` or a defined transaction key, not every HTTP request as one login.

Never store passwords, access tokens, refresh tokens, or session secrets for "easier investigation." Sensitive attributes must be excluded, masked, or handled per approved purpose; logs must be protected from unauthorized access and tampering. [OWASP Logging Cheat Sheet, Data to exclude and Protection](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

## 7. Completeness, Deduplication, and Late-Arriving Data

### 7.1. Deduplication Must Not Drop Distinct Events

Pipelines may redeliver a record. The practice lab selects unique key `(source_id, event_id)` for the canonical table and records first receipt timestamp plus redelivery count in separate metadata.

Two different sources using the same `event_id` string are not necessarily the same event. Conversely, if the same key carries differing payloads, do not automatically pick the "latest version" and discard conflict evidence. The system must alert or quarantine conflicting records.

Multiple events belonging to one operation remain distinct events: permission request, approval, and application are not duplicates. They link via `correlation_id`, not collapsed into one merely for sharing a request.

### 7.2. Late Arrivals Alter Numbers

The design distinguishes:

- Charts by event occurrence time for reconstructing activity.
- Charts by ingestion time for monitoring the pipeline.
- Latest data-update watermark for interpreting results.

If an event from 09:00 arrives at 09:20, the 09:00 activity chart may update. An already exported report must record cutoff timestamp and late-data handling rules; avoid silently mutating an old report into a different result.

### 7.3. "No Events" Does Not Mean "No Activity"

Maintain an expected source registry: source name, owner, environment, tenant scope, expected event types, active conditions, heartbeat or checkpoint, and freshness requirements.

Heartbeats prove part of the collection path is alive, yet do not prove all event types are completely recorded. Reconciling authoritative transaction counts, source sequences or checkpoints, outbox records, and received event counts may be needed. Each source must declare measurable assurance levels.

When an expected source lacks sufficiently reliable data, metric tiles must show `UNKNOWN` or "Insufficient data", along with reason and affected sources. Zero may be displayed only when counting over a defined scope genuinely yields 0.

## 8. Defining Metrics Before Building Screens

Each metric needs a technical name, description, unit, time window, numerator, denominator, missing-data policy, and definition version. Formula changes must be recorded; otherwise viewers may mistake a formula change for a risk shift.

### 8.1. Login Outcomes

The practice lab selects a business-processed table `auth_terminal_attempts` containing one final row per attempt per source. Table construction must explicitly handle retries, conflicting outcomes, and incomplete transactions; event-level deduplication alone cannot replace this step.

Example in a window with 1,000 attempts having terminal records:

| Outcome | Attempt Count |
|---|---:|
| success | 940 |
| failure | 30 |
| denied | 20 |
| unknown | 10 |

Chosen definitions:

```text
known_completed = success + failure + denied
known_unsuccessful_rate = (failure + denied) / known_completed
unknown_outcome_rate = unknown / all_recorded_terminal_attempts
```

The result is a known unsuccessful rate of roughly 5.05%, paired with a 1% unknown outcome rate. When denominator is 0, rate is undefined, not 0.

This metric neither measures attempts completely lost from the pipeline nor includes pending transactions. Dashboards need separate tiles for source health and overdue incomplete attempts.

Never compare tenants solely by failure rate while ignoring volume and client types. Five denials out of ten attempts differ vastly in volume from five thousand denials out of ten thousand attempts.

### 8.2. MFA: Enrolled, Required, and Satisfied Are Three Quantities

Three separate metrics can be designed:

- Percentage of MFA-mandatory principals having an accepted factor enrolled, computed over inventory at reference time.
- Percentage of attempts determined by policy to require that authentication level.
- Percentage of attempts proven to satisfy that authentication level, per the IdP data contract.

Do not use "has an MFA factor" to conclude a specific operation was MFA-protected. An SSO login showing no prompt also does not prove MFA was absent, as systems may reuse prior authentication evidence per policy.

Missing claims, unmapped claims, or unknown policy versions must have their own category. Never lump them into "compliant."

### 8.3. Active Privileged Permissions

This metric relies on inventory or state history sufficient to reconstruct at `as_of`:

```text
grant is counted at as_of if:
    became effective before or at as_of
    AND not expired at as_of
    AND not effectively revoked at as_of
    AND subject and grant scope are defined
```

If reporting actual permissions at target systems, application confirmation data or snapshots from the target system itself are required. "Approved in the permission system" does not by itself prove the permission took effect at the target.

Distinguish direct grants from effective permissions via groups, nested roles, or policies. Counting direct grants must not be labeled "all people with admin permissions" if indirect granting paths exist.

### 8.4. Revocation Enforcement Time

Designed per request and target system pair:

```text
revocation_latency(target) =
    target_enforcement_confirmed_at - revocation_requested_at
```

A request spanning three systems must have three target statuses. Only count the full request complete when defined completion criteria hold for all mandatory targets.

If unconfirmed, the item is pending, overdue, or unknown. Do not exclude it from the dashboard merely because latency cannot yet be computed. Percentiles over completed items must be paired with open request counts and age of the oldest open request.

In this lesson, the team assumes a revocation enforcement target of 60 seconds at designated targets. This is a hypothetical requirement to test revocation and confirmation mechanisms; it is not a default deadline for all IAM systems.

### 8.5. Data Freshness and Coverage

A data-health tile should state:

```text
Expected sources: 12
Sources meeting freshness target: 10
Delayed sources: 1
Undetermined sources: 1
Evaluation timestamp: ...
Affected metric scope: ...
```

The expected source list comes from a managed registry, not solely sources currently sending logs. If silent sources drop out of the denominator, healthy-source percentages look better precisely when monitoring weakens.

## 9. Illustrative Queries and Usage Contracts

Queries below use PostgreSQL syntax to illustrate calculations. This is not code already run against a problem database. Parameters must be bound, and tenant scope must be checked backend-side per viewer permissions.

### 9.1. Aggregating Completed Attempt Outcomes

Assume `auth_terminal_attempts` enforces business uniqueness, with normalized `tenant_id`, `completed_at`, and `outcome`:

```sql
WITH counts AS (
    SELECT
        COUNT(*) AS total_recorded,
        COUNT(*) FILTER (WHERE outcome = 'success') AS succeeded,
        COUNT(*) FILTER (WHERE outcome = 'failure') AS failed,
        COUNT(*) FILTER (WHERE outcome = 'denied') AS denied,
        COUNT(*) FILTER (WHERE outcome = 'unknown') AS unknown
    FROM auth_terminal_attempts
    WHERE tenant_id = :authorized_tenant_id
      AND completed_at >= :from_inclusive
      AND completed_at < :to_exclusive
)
SELECT
    total_recorded,
    succeeded,
    failed,
    denied,
    unknown,
    100.0 * (failed + denied)
        / NULLIF(succeeded + failed + denied, 0)
        AS known_unsuccessful_percent,
    100.0 * unknown
        / NULLIF(total_recorded, 0)
        AS unknown_outcome_percent
FROM counts;
```

Half-open windows prevent two consecutive intervals from double-counting an event right at the boundary. Ratio displays must preserve returning null when no valid denominator exists.

Unmapped outcomes must not slip through as arbitrary values outside the four groups, causing group sums to mismatch total records. Validation must route them explicitly with data-error counters.

### 9.2. Latency from Source to Canonical Store

Assume `iam_audit_events` is the canonical table with mandatory `ingested_at`, using first receipt timestamp and deduplicated by event key:

```sql
SELECT
    source_id,
    COUNT(*) AS received_events,
    COUNT(*) FILTER (
        WHERE occurred_at IS NULL
           OR ingested_at < occurred_at
    ) AS invalid_time_events,
    COUNT(*) FILTER (
        WHERE occurred_at IS NOT NULL
          AND ingested_at >= occurred_at
    ) AS valid_time_events,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - occurred_at))
    ) FILTER (
        WHERE occurred_at IS NOT NULL
          AND ingested_at >= occurred_at
    ) AS p95_ingestion_delay_seconds
FROM iam_audit_events
WHERE tenant_id = :authorized_tenant_id
  AND ingested_at >= :from_inclusive
  AND ingested_at < :to_exclusive
GROUP BY source_id;
```

`percentile_cont` computes a continuous percentile and may interpolate. That choice must be documented in the metric definition if reconciling against other tools. [PostgreSQL, Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html).

The query separates invalid-timestamp records from the percentile sample while still counting them. It does not list sources sending zero records; combine with the source registry in the query layer or data-health widget to surface silent sources.

Per-tenant queries are unsuitable for aggregating platform-wide events with null `tenant_id`. Those events require separate views and permissions, with declared "global" semantics; never automatically attribute them to every tenant.

## 10. Dashboard Layout with Paths to Evidence

Screens can be organized into four zones:

```text
+----------------------------------------------------------------+
| Permitted scope | Timeframe | Timezone | Data cutoff at ...    |
+----------------------------------------------------------------+
| Data health: delayed sources, missing sources, schema/time err |
+----------------------------------------------------------------+
| Permission changes | Privileged access | Overdue revocations | SSO |
+----------------------------------------------------------------+
| Timeline over time             | Groups needing investigation  |
+----------------------------------------------------------------+
| Event list -> correlated chain -> permitted viewable evidence  |
+----------------------------------------------------------------+
```

The data health zone must stay prominent, not buried in a rarely opened tab. Widgets impacted by delayed sources must bear corresponding status indicators or footnotes.

Example drill-down path from a metric:

1. Viewer clicks "7 applied admin permission changes."
2. System opens the list of seven events matching exact filters and permission scope.
3. Click an event to see actor, subject, tenant, permission, policy, and approval reference.
4. Open timeline showing request, approval, application, and known related usages.
5. If authorized, viewer opens raw evidence or creates a controlled export.

If no related events are found, timeline reads "no linked evidence found", never concluding the operation did not happen. A `correlation_id` aids linking, yet does not replace source authentication or guarantee data completeness.

Each widget should show unit, scope, timeframe, and definition when needed. Critical statuses need text labels or icons alongside colors so users do not rely solely on color.

## 11. Protecting the Dashboard Itself

Audit dashboards concentrate high-value investigative data and permission structure info. Therefore, treat the dashboard as an application holding sensitive resources.

Design authorization across three dimensions:

| Dimension | Control Example |
|---|---|
| Data scope | Granted tenants, granted sources, environments |
| Detail level | Aggregates, redacted events, raw evidence |
| Action | View, deep query, export, manage configs |

The backend must enforce scope on every request, query, cache, and export job. Having only one tenant in a UI dropdown does not protect data if users can modify request parameters.

Aggregate caches must bind to appropriate authorization scopes; never serve a platform-wide cache to someone authorized for only one tenant. Even aggregate metrics can disclose another tenant's activity without showing individual events.

Sender-controlled fields must be rendered as data, never interpreted as HTML or executable links. This is especially important for account names, resource descriptions, and error messages.

For exports:

- Verify permissions at initiation and download per policy.
- Record scope, query timeframe, data cutoff, and definition version.
- Record who exported, rationale if required by workflow, and file reference.
- Protect files during retention, limit sharing, and handle expiration.
- When a viewer's permissions are revoked, handle remaining active download links or jobs.

Audit view and export logs must be managed by controlled flows. Never let logging a log-read trigger an unbounded recursive event chain.

## 12. Preserving Evidence and Reconstruction Capability

The design must separate two questions:

1. Is the record still intact compared to when the system stored the evidence?
2. Does the record accurately describe what occurred at the source, and are other records missing?

Hashes, signatures, or append-restricted storage can assist the first question under specific trust assumptions. They do not by themselves prove the second question. A compromised source can emit a false record that the pipeline nonetheless stores intact.

The practice lab requires stating clearly:

- Who can write, read, modify retention, and delete evidence.
- Which channels carry logs and how sending sources are authenticated.
- How tampering, sequence gaps, or conflicting events are detected if sources support them.
- How verification keys or trust anchors are independently managed.
- History of mapping, parser, and metric formula edits.
- Ability to trace back to original records after data is re-normalized.

A hash stored right next to a record where one account can edit both provides insufficient tamper resistance. If using hash chains, include both anchor preservation and detection of truncated chain tails.

Retention must depend on purpose and organizational requirements. The design does not set one universal period for all logs; it requires explicit decisions for raw evidence, queryable data, snapshots, and export files. Secondary copies must also fall under data lifecycle management.

## 13. Alerts Must Have Owners and Handling Paths

Dashboards can surface attention signals, yet a risk indicator does not automatically constitute a confirmed incident.

Illustrative synthetic rules:

| Signal | Illustrative Condition | Action Required |
|---|---|---|
| Out-of-process privileged grant | Grant applied without valid approval per contract | Inspect transaction and approver |
| Slow revocation | Mandatory target unconfirmed after 60 seconds | Assign target owner to resolve and measure impact |
| Delayed audit source | Checkpoint fails source requirements | Investigate pipeline and mark affected widgets |
| Federation change | Callback or mapping modified | Reconcile change request, actor, and rollback |
| Unusual workload permission usage | Action outside registered profile | Verify owner, purpose, and scope |

The 60-second threshold and conditions above are hypotheticals for practice. Tune them to system contracts, traffic volume, and response workflows.

Each alert needs an owner, severity, grouping key, evidence, handling state, and closure criteria. If one pipeline error generates hundreds of source alerts, provide linking or grouping while preserving impact visibility.

Tasks approved within maintenance windows still require audit evidence. Only adjust notification or evaluation per workflow—never delete events to make graphs less noisy.

## 14. Test Dataset and Acceptance Criteria

Design a small dataset with known expected results. The goal is verifying metric interpretation and access boundaries, not just checking whether charts render.

| Scenario Injected into Dataset | What the Dashboard Must Show |
|---|---|
| One event delivered three times with same key | One canonical event, with redelivery metadata |
| Same key with differing payloads | Conflict detected, never silently overwritten |
| Request, approval, and apply sharing correlation ID | Three steps in timeline, not collapsed into one |
| One permission granted then revoked same day | Daily change recorded, end-of-day inventory reflects revocation |
| One indirect grant via group | Not omitted when widget claims to measure effective permissions |
| One expected source stops sending | Source remains in registry and marked missing or delayed |
| One event arrives 20 minutes late | Event-time and ingestion-time charts behave properly |
| Source timestamp in the future | Anomalous timing data counted, latency not clamped to 0 |
| Zero attempts in window | Count equals 0, ratio lacking denominator shows undefined |
| Unmapped outcome | Not counted as success |
| Revocation succeeds at two targets, one unknown | Overall request not considered complete |
| Tenant Alpha attempts to view or export Beta | Backend denies, not even aggregate totals leak |
| User with aggregate-only permission opens raw evidence | Denied by granularity permissions |
| Message contains newlines or HTML | Data safely rendered, no log forging or content execution |

Test both exports and UI because they may use two different query paths. A widget being right does not prove export files also use the right tenant, timezone, or cutoff timestamp.

The design meets acceptance criteria when reviewers can recompute metrics from the test dataset, trace to viewable permitted evidence, and recognize cases of insufficient data.

## 15. Handover Dossier

The dossier should include:

1. List of audit questions, users, and post-view actions.
2. Source registry with owners, scope, event emission contracts, and freshness.
3. Event schema, mapping tables, and rules for actor, subject, tenant, timestamps.
4. Metric dictionary, formulas, denominators, windows, and unknown-state handling.
5. Inventory or snapshot model with reference timestamps.
6. Wireframes, investigation paths, and permissions for view, drill-down, evidence, export.
7. Pipeline design, deduplication, error handling, late data, and evidence preservation.
8. Test dataset, expected outcomes, and alert operations workflow.

The final self-check question is: "If the dashboard reports zero administrative permission changes today, what evidence shows the relevant sources were collected in full scope and with sufficient freshness?" If that cannot yet be answered, the screen only shows received numbers, insufficient to support audit conclusions about overall activity.
