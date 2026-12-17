# Secure API Design Summary

> **Chapter:** API Case Study  
> **Lesson:** Secure API Design Summary  
> **Scope:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES — Apply least privilege, secure defaults, defense in depth, and fail-secure error handling; identify trust boundaries, minimize attack surface, and evaluate architecture before implementation.

## Learning Objectives

After this lesson, learners can:

1. Connect every decision across **business requirements, threat modeling, trust-boundary design, API implementation, testing, and operations**.
2. Distinguish authentication, object-level authorization, function-level authorization, and tenant controls.
3. Spot common multi-tenant API flaws such as BOLA/IDOR, BFLA, mass assignment, over-sharing, injection, SSRF, credential leakage, and missing resource limits.
4. Design endpoints, HTTP contracts, token validation, resource checks, data projections, idempotency, error handling, and rate limiting following secure-by-design principles.
5. Protect data paths outside direct requests: caches, queues, workers, object storage, share links, vendors, and audits.
6. Evaluate system behavior when IdPs, policy engines, KMS, databases, or infrastructure fail, when permissions change, or during version rollouts.
7. Build positive/negative/fault-injection test matrices and evidence packages for release decisions.
8. Present an **architecture decision record (ADR)** and prioritized remediation plan with owners and acceptance criteria.

## 1. From Principles to a Real API System

Secure API design is not a checklist of JWTs, HTTPS, and an API gateway. It is ensuring an **authorized intent** traverses multiple components without expanding into a **broader privilege**. From browser to database, queue, worker, and storage, every component must know:

- Which identity is trustworthy, and where does the evidence originate?
- Who may perform which specific action on which specific resource?
- Which data may be accepted, processed, returned, or shared?
- When downstream services fail, how must permissions and business state behave?
- What happens when two requests race, retry, or arrive after permissions changed?
- Which evidence proves the design actually enforces these properties?

This lesson uses a **hypothetical case study**: a multi-organization training management platform named **LearningHub**. Names, IDs, values, API snippets, and code are purely educational, not specifications of any live product.

### 1.1. Four Guiding Principles

**Least privilege:** every principal and workload holds only the required actions, resources, tenants, data fields, and lifetimes.

**Secure defaults:** endpoints never become public by forgetting middleware; unknown permission values never turn into allow.

**Defense in depth:** gateways, domain services, DB/storage IAM, policies, and monitoring reinforce one another; no single layer is treated as sufficient alone.

**Fail secure:** when permissions cannot be verified, no fallback auto-grants access; the system defers or rejects sensitive operations instead of silently lowering security standards.

## 2. LearningHub Case Study: Requirements and Assets

LearningHub serves multiple enterprises, each acting as a tenant. A user may be a learner, instructor, or tenant admin depending on relationships and policies. The API supports:

- Signing in or presenting identities verified via an Identity Provider (IdP).
- Reading authorized course lists and progress.
- Viewing learning reports by class, course, or organization.
- Requesting asynchronous report exports.
- Checking job status and downloading export files.
- Sharing reports with authorized recipients.
- Managing memberships, roles, and access rights.
- Sending notifications when files are ready.

### 2.1. Valuable Assets

| Asset | Properties to Protect | Failure Example |
|---|---|---|
| User identity and sessions | Authenticity, bounded lifetime, anti-abuse | Stolen session used to alter roles |
| Memberships and roles | Permission integrity, auditability | User injects `is_admin` in request |
| Learner progress | Confidentiality, integrity, tenant isolation | Tenant T9 teacher views T12 scores |
| Reports and export files | Resource and purpose bounds | Export worker writes multi-tenant file |
| Credentials and signing keys | Confidentiality, integrity, lifecycle | API logs Bearer tokens or signed URLs |
| Object storage | Object binding, ACL/IAM, retention | Client swaps object key to download other data |
| Events and queue jobs | Provenance, idempotency, durability | Worker trusts `authorized=true` in forged message |
| Audit records | Completeness, tamper resistance, traceability | Privilege changes go unrecorded |
| Build artifacts | Provenance and trusted configuration | Deploying a build missing resource authorization |

### 2.2. Tenant and Permission Boundaries

User U42 in tenant T9 may view T9's report R7 under policy. Knowing T12's ID R8 never entitles U42 to read R8. T9's tenant admin is not a platform-wide system admin. An export worker allowed to execute job J9 is not entitled to read every report using admin credentials.

## 3. Mapping Architecture and Trust Boundaries

~~~mermaid
flowchart LR
    C["Low-trust Client"] --> G["API Gateway"]
    G --> A["Learning API"]
    A --> ID["Identity / token verifier"]
    A --> P["Policy service"]
    A --> DB[("Business DB")]
    A --> O[("Outbox")]
    O --> Q["Message broker"]
    Q --> W["Export Worker"]
    W --> P
    W --> S[("Object Storage")]
    A --> B["Download grant broker"]
    B --> S
    W --> N["Notification"]
    A --> AUD[("Audit Store")]
    W --> AUD
    CI["CI/CD"] --> A
    CI --> W
~~~

**Every connecting edge is an interface requiring control.** Never assume internal services are trustworthy merely because they sit on a private network or communicate over a service mesh.

### 3.1. Trust Boundary Table

| Boundary | Inputs Untrusted by Default | Receiver-Side Controls |
|---|---|---|
| Client → Gateway/API | Headers, paths, bodies, cookies, queries | Authentication, schema/size validation, anti-abuse controls |
| API → Policy | Propagated actor/action/resource/tenant | Workload identity, invocation rights, authoritative decision sources |
| API → DB | Query params, tenant mapping, entity ownership | Parameterized queries, scoped lookups, database privileges |
| API → Outbox/Queue | Job bodies, statuses, initiators, resources | Transaction/producer auth, schemas, delivery contracts |
| Queue → Worker | Potentially stale, duplicate, malformed, or unverified messages | Job records, provenance, policies, idempotency, scopes |
| Worker → Storage | Buckets, object keys, read/write rights | Workload IAM, tenant binding, object state |
| API/Broker → Recipient | Potentially leakable download URLs or capabilities | Scope, action, expiry, optional recipient binding |
| Runtime → Audit | Events and sensitive details | Redaction, access controls, durability, reconciliation |

### 3.2. Review Questions Missing from the Diagram

A diagram is incomplete without mapping network egress, backups/restores, search indexes, CDNs, logging, vendor callbacks, admin consoles, and support channels. Final designs must inventory every path capable of reaching data, not only common request flows.

## 4. Threat Modeling One Sensitive Flow

Selected flow: **Tenant admin requests exporting report R7 to CSV, receives notification, and downloads the file**.

### 4.1. Assets, Adversaries, and Objectives

- Assets: report data, export rights, output file, download grant.
- Adversaries: low-privilege authenticated users; users in other tenants; compromised services; share-link recipients; callers able to inject payloads into webhooks or weak queues.
- Defensive goals: zero cross-tenant exports, zero privilege escalation, zero bearer-grant leaks, zero out-of-contract duplicate effects, and full investigative traceability.

### 4.2. Summary STRIDE

| Category | Threat Hypothesis | Defense / Verification |
|---|---|---|
| **Spoofing** | Request self-declares `X-User-Id=admin` | Token/session verification; distrust client identity headers |
| **Tampering** | Swaps `report_id` or `tenant_id` to read other resources | Resource-level authorization; tenant-bound DB lookups |
| **Repudiation** | Operator denies issuing a public link | Audits recording actor, action, resource, outcome, timestamp |
| **Information disclosure** | Export exposes PII or links enter logs | Field allowlists, secret redaction, scopes, and TTLs |
| **Denial of service** | Concurrent exports exhaust workers/DB | Rate limits, concurrency quotas, backpressure |
| **Elevation of privilege** | Service account abused to read entire bucket | Scoped IAM, operation checks, anti-confused-deputy |

STRIDE surfaces questions; it does not automatically score full risk. Evaluate **exploitability, impact, and evidence** in each concrete system.

## 5. Defining Security Invariants Before Designing Endpoints

Invariants drive API contracts, authorization, testing, and release gates:

1. T9 users cannot read, create, edit, export, or share private T12 resources.
2. `report.view`, `report.export`, and `report.share` are distinct actions; none implies another unless policy explicitly states so.
3. Invalid or unauthorized resources disclose no out-of-policy info.
4. Every export job originates from a valid request binding initiator, resource, tenant, and operation.
5. Workers cannot arbitrarily read any object or report using application privileges.
6. Never return `COMPLETED` before outputs are written and verified.
7. Retries or duplicate events never produce unintended multiple side effects for a single operation.
8. No file download grant exceeds its issued resource, action, tenant, audience, or TTL.
9. When policy/IdP/KMS cannot verify, sensitive actions never fail open.
10. Audits for role changes, exports, and link issuances capture traceable data per policy.

### 5.1. A Testable Invariant

~~~text
ID: API-SEC-01
Asset: Tenant report R7
Given: U42 belongs to tenant T9 but not T12
When: U42 calls read/export/share on R8 belonging to T12
Then:
  - Zero R8 data is returned
  - Zero export jobs or share grants are created
  - Zero side effects are committed
  - Request is denied per contract and audited appropriately
Scope:
  REST, batch, queue workers, storage, legacy/new API versions
~~~

Saying "all APIs must be secure" is too vague. An invariant like this drives concrete negative tests and empirical evidence.

## 6. Authentication: Knowing Who Is Calling

Authentication verifies identity proof, distinct from authorization. Use OAuth 2.0/OIDC, session cookies, or workload identities per application model. No single mechanism fits all clients; choose based on the threat model.

### 6.1. Using Signed Access Tokens

APIs must verify at minimum:

- Signature using allowed algorithms and keys from properly configured trust anchors.
- Issuer matching trusted IdP.
- Audience matching the current API/service; tokens for service A never work on B.
- Expiry and `not-before` within clock-skew policy.
- Clear semantics for token type, scopes, and required claims.
- Key ID/`alg` headers cannot let attackers control trust stores or bypass signatures.
- Revocation/introspection if policy and token design require it.
- Invalid or missing-proof tokens are rejected; never fall back to `user_id` from request bodies.

### 6.2. Using Session Cookies

- HTTPS with `Secure`, `HttpOnly`, and `SameSite` matched to request flows.
- High-entropy session IDs; never placed in URLs.
- Rotate sessions across sensitive state transitions where needed.
- Logout, expiry, revocation, and session binding per requirements.
- **CSRF protection** on state-changing requests when browsers attach credentials automatically; `SameSite` helps as one layer without replacing full CSRF analysis.
- CORS never replaces authentication/authorization; never combine wildcard origins with credentials casually.

### 6.3. Workload Identity

mTLS, workload identity tokens, or platform-issued identities verify which **service** is calling. However, an authenticated service is not automatically entitled to export any report on a user's behalf. Enforce action/resource/tenant policies and delegation scopes.

## 7. Authorization: Actions on Real Resources

A secure system evaluates at minimum:

~~~text
Decision = authorize(
    verified_principal_or_delegation,
    action,
    resolved_resource,
    verified_tenant_scope,
    policy_context
)
~~~

Checking only `role=admin` inside a token is insufficient. Roles must be interpreted against tenant, resource, and action at the right time.

### 7.1. Code Vulnerable to BOLA/IDOR

~~~python
# Insecure example: authenticated does not mean authorized.
def get_report(request, report_id):
    if not request.is_authenticated:
        raise Unauthorized()
    return reports.find_by_id(report_id)
~~~

The call fetches any report by ID once logged in. A T9 user can probe T12 IDs.

### 7.2. Proper Design

~~~python
# Pseudocode; verified_principal, authorize, and repository must be truly implemented.
def get_report(request, report_id):
    principal = verified_principal(request)

    report = repository.get_report(
        report_id=report_id,
        tenant_id=principal.active_tenant_id,
    )
    if report is None:
        raise NotFound()

    if not authorize(principal, "report.view", report):
        raise Forbidden()

    return project_report_fields(
        report,
        allowed_fields_for(principal, "report.view", report),
    )
~~~

If a principal belongs to multiple tenants, `active_tenant_id` must be verified against real memberships; never trust client headers alone. The domain layer enforces policy on the actual resource.

### 7.3. BFLA and Managing Privileged Endpoints

**Broken Function Level Authorization** occurs when a user invokes an action outside their permissions even on a valid object ID—for instance, a teacher holding `report.view` calling `role.grant` or `report.delete`. Maintain explicit route → action mappings across admin, batch, and internal APIs too.

## 8. Tenant Isolation at API and Data Layers

In multi-tenant SaaS, **tenant filters** are core controls yet never replace object-level policies.

### 8.1. Queries Must Use Verified Tenants

~~~sql
-- Illustrative SQL; :verified_tenant_id never comes directly from client X-Tenant.
SELECT id, tenant_id, title, classification, status
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

List, aggregate, search, and export queries must carry equivalent constraints. Row-level security or schema/DB separation can help where appropriate, provided DB roles, connection pools, admin bypasses, and migration jobs are reviewed.

### 8.2. Tenant Context Leakage Scenarios

A service uses a connection pool with a `tenant_id` session variable. If connections return to the pool without resetting tenant context properly, a T9 request can inherit T12's context. Reviews must check:

- Tenant context is set and cleared along every code path.
- DB RLS session state never leaks across pooled connections.
- Cache keys carry tenant and resource scopes.
- Search indexes and analytics apply matching filters.
- Export workers never trust `tenant_id` from messages blindly.
- Object storage paths never serve as the sole authorization proof.

### 8.3. Essential Negative Tests

Create two synthetic tenants T9/T12 with matching report titles but distinct IDs. With a T9 token, exercise read, edit, delete, export, download, and share endpoints targeting T12 resources. Inspect **both API responses and DB, queues, and storage** to verify zero side effects.

## 9. Input Validation: Syntax, Semantics, and Context

Input validation spans three layers:

1. **Syntax:** data types, sizes, enum values, encodings, formats.
2. **Semantics:** resource existence, business sanity, valid states.
3. **Security/context:** principal privileges, tenant/resource alignment, permitted action.

A valid JSON schema never proves the caller is authorized for the request. Likewise, a hard-to-guess random ID is not authorization proof.

### 9.1. Controlled Payloads

~~~json
{
  "format": "csv",
  "columns": ["course_id", "completion_percent"],
  "idempotency_key": "client-operation-817"
}
~~~

Fields such as `actor_id`, `is_admin`, `approved=true`, `tenant_override`, and `storage_object_key` **must not be client-controlled** when managed authoritatively by the server.

### 9.2. Resource Bounds

- Request body sizes, file upload caps, and decompression ratios where apt.
- Array element limits, JSON depth, and nested query limits.
- Pagination, max page size, max date ranges, max export rows.
- Query cost, concurrency, and rate budgets for heavy reports.
- GraphQL depth/complexity caps where GraphQL is used.
- Categorized timeouts, deadlines, and cancellations.
- Guards against log-injection or parser-exhaustion payloads.

Bounds curb DoS and data exfiltration, yet must align with real user journeys rather than arbitrary numbers.

## 10. Injection: Keeping Data Separate from Commands

APIs invoke SQL, search queries, shells, template engines, and remote storage. Core rule: **data must never turn into privileged command structure**.

### 10.1. SQL Injection

Never concatenate input into query strings.

~~~python
# Insecure
sql = "SELECT * FROM reports WHERE title = '" + request.title + "'"
~~~

Use parameterized queries / bind variables:

~~~python
# Pseudocode
rows = db.execute(
    "SELECT id, tenant_id, title FROM reports WHERE title = :title AND tenant_id = :tenant",
    {
        "title": validated_title,
        "tenant": verified_tenant_id,
    },
)
~~~

Dynamic elements like column names and sort directions cannot always be parameterized; enforce server-defined allowlists. Parameterization never replaces authorization.

### 10.2. NoSQL / Template / Command Injection

- Never pass arbitrary client objects into query operators.
- Never interpolate user input into shell command strings.
- Use safe templating with context-appropriate HTML/JSON escaping.
- Never render rich text as trusted HTML without a secure sanitization model.
- Validate file paths against traversal and object substitution.

### 10.3. Mass Assignment

If an ORM updates every field from a request body, users can alter `role`, `tenant_id`, `owner_id`, or `classification`. Use per-action DTO/field allowlists, authorize privileged fields separately, and reject unknown security-sensitive fields.

## 11. SSRF and URL-Accepting APIs

An API accepting URLs to preview images or import documents can be abused to reach internal addresses, cloud metadata services, or admin endpoints if workers have broad network egress.

### 11.1. Review Questions

- Does the API truly need to fetch arbitrary URLs?
- Are schemes/hosts/ports/addresses restricted via allowlists?
- Are DNS resolutions and redirects checked against private IPs?
- Does network egress block sensitive destinations?
- Are timeouts, sizes, content types, decompression, and redirect counts bounded?
- Could responses leak secrets or internal metadata via bodies/logs?

Often, **uploading through managed endpoints** or using a sandboxed, low-privilege fetch service is far safer than letting an export worker holding storage/admin rights fetch arbitrary URLs.

## 12. API Contracts: Behavior Matters More Than Endpoint Names

A strong contract specifies methods, paths, schemas, authentication, authorization, preconditions, postconditions, error semantics, and retry behavior.

### 12.1. Example Export Creation Contract

~~~yaml
operation: POST /v1/reports/{report_id}/exports
authentication: required
authorization:
  action: report.export
  resource: report_id scoped to verified tenant
request:
  content_type: application/json
  properties:
    format: [csv, pdf]
    columns: server-controlled allowlist
    idempotency_key: required
response:
  status: 202
  meaning: request durably accepted, export not completed
  properties:
    operation_id: string
    state: queued
errors:
  - 400: invalid request
  - 401: authentication failed/missing
  - 403: action denied
  - 404: resource not visible or unavailable
  - 409: idempotency or state conflict
  - 429: rate limited
  - 503: unavailable under specified commit semantics
security:
  - never trust actor/tenant claims in body as authority
  - no raw report data or credentials in public errors
~~~

These error codes are illustrative, not universal mandates. Choose 403 vs. 404 per anti-enumeration policy; specifically, `503` **must not assert "not committed"** if commit status may be indeterminate.

### 12.2. State Semantics

- **`202 Accepted`:** request accepted under defined durable-persistence guarantees; not yet completed.
- **`QUEUED`:** job waiting to run, not a ready file.
- **`RUNNING`:** worker actively executing.
- **`COMPLETED`:** output written and verified against criteria.
- **`FAILED/CANCELLED`:** documented cause and conditions; may require reconciliation.
- **`UNKNOWN` outcome:** caller cannot tell if operation committed on timeout; requires status lookup or idempotent retry.

## 13. Abbreviated OpenAPI Example

~~~yaml
openapi: 3.1.0
info:
  title: LearningHub Report API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    ExportRequest:
      type: object
      additionalProperties: false
      required: [format, idempotency_key]
      properties:
        format:
          type: string
          enum: [csv, pdf]
        idempotency_key:
          type: string
          minLength: 12
          maxLength: 128
    ExportAccepted:
      type: object
      required: [operation_id, state]
      properties:
        operation_id:
          type: string
        state:
          type: string
          const: queued
paths:
  /v1/reports/{report_id}/exports:
    post:
      operationId: requestReportExport
      security:
        - bearerAuth: []
      parameters:
        - name: report_id
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ExportRequest'
      responses:
        '202':
          description: Request accepted, job not yet completed
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExportAccepted'
        '401':
          description: Authentication required
        '403':
          description: Permission denied
        '404':
          description: Resource not found or unavailable to caller
        '409':
          description: Conflicting idempotent operation
        '429':
          description: Too many requests
~~~

OpenAPI standardizes interface syntax and contracts, **without automatically enforcing resource authorization or tenant isolation**. Middleware, domain checks, IAM, and tests remain mandatory.

## 14. Data Minimization and Response Projection

A secure API decides not only **whether an object may be read**, but **which fields may be seen**.

Suppose a report contains:

~~~json
{
  "id": "R7",
  "tenant_id": "T9",
  "title": "Learning Progress",
  "learner_email": "user@example.test",
  "completion_percent": 86,
  "private_support_notes": "Private support content",
  "internal_risk_flag": "..."
}
~~~

Summary viewers may need only `title` and `completion_percent`. Fields like `private_support_notes`, `internal_risk_flag`, or `email` must never leak automatically from serializing the whole entity.

### 14.1. Avoiding Over-Sharing

- View APIs and export APIs must maintain separate field allowlists.
- Avoid returning full nested objects hoping frontends hide restricted fields.
- Minimize fields sent into analytics, notifications, audits, and queues.
- Ensure validation errors do not echo full request bodies.
- For aggregates, assess re-identification risk from small cohorts or overlapping filters.
- Define retention for downstream copies, not only source data.

### 14.2. Pseudonymization Is Not Automatically Anonymization

Replacing user IDs with hashes or pseudonyms can still allow behavioral linkage. Never label data "anonymized" if re-identification remains feasible given context and auxiliary datasets.

## 15. Designing the Export API: Insecure Initial Version

~~~python
# Intentionally insecure example for review.
def export_legacy(request):
    user_id = request.body["user_id"]
    report_id = request.body["report_id"]
    tenant = request.body["tenant_id"]

    if request.body.get("role") == "admin":
        report = db.get_report(report_id)
        job = queue.publish({
            "report_id": report_id,
            "tenant_id": tenant,
            "authorized": True,
        })
        return {"status": "completed", "job": job}

    raise Forbidden()
~~~

### 15.1. Defect Analysis

1. Identity and role are client-declared rather than authenticated.
2. Fails to check `report.tenant_id` and rights on the real report.
3. Uses a message boolean `authorized` as proof of permission.
4. Returns `completed` when queuing only started an unexecuted job.
5. No idempotency; retries spawn multiple jobs.
6. Undefined error states when publish/commit fails.
7. Missing output-field restrictions, object location controls, and auditing.
8. Broadly privileged workers can be exploited as confused deputies.

Patching this solely with `require_login()` fails to resolve these flaws.

## 16. Designing the Export API: A Safer Approach

### 16.1. Job-Creation API

~~~python
# Pseudocode; helpers must be properly built and verified.
def request_export(request, report_id):
    principal = verified_principal(request)
    export_request = parse_and_validate_export_request(request.body)

    report = report_repo.get_by_id_and_tenant(
        report_id,
        principal.active_tenant_id,
    )
    if report is None:
        raise NotFound()

    require_permission(principal, "report.export", report)
    columns = allowed_export_columns(
        principal,
        report,
        export_request.columns,
    )

    fingerprint = fingerprint_export_intent(
        principal=principal,
        report=report,
        file_format=export_request.format,
        columns=columns,
    )

    with database.transaction() as tx:
        existing = tx.lookup_idempotency(
            principal.id,
            report.tenant_id,
            export_request.idempotency_key,
            for_update=True,
        )
        if existing:
            if existing.fingerprint != fingerprint:
                raise Conflict()
            return existing.accepted_response

        job = tx.insert_export_job(
            initiator_id=principal.id,
            report_id=report.id,
            tenant_id=report.tenant_id,
            format=export_request.format,
            columns=columns,
            status="QUEUED",
        )
        tx.insert_outbox_event(
            event_type="report.export.requested",
            operation_id=job.operation_id,
            job_id=job.id,
        )
        response = {
            "operation_id": job.operation_id,
            "state": "queued",
        }
        tx.store_idempotency(
            principal.id,
            report.tenant_id,
            export_request.idempotency_key,
            fingerprint,
            response,
        )
        tx.append_required_audit(
            actor=principal.id,
            action="report.export.request",
            report_id=report.id,
            outcome="accepted",
        )

    return accepted_202(response)
~~~

This pseudocode illustrates logical conditions, not a complete production implementation: add unique constraints/transaction isolation, reliable clocks, canonical fingerprints, error handling, retention, and execution-time authorization policies.

### 16.2. API Invariants

- Users can request only resources authorized within their tenant.
- Reject unknown columns outside field allowlists.
- Persist job/outbox/mandatory audit atomically inside a transaction where feasible.
- Return accepted only after durable write guarantees succeed.
- Bind idempotency keys to caller, tenant, and intent.
- Never place long-lived user tokens into queues.

## 17. Workers: Preventing Confused Deputies

Workers typically hold permissions to read data and write object storage. If a worker trusts self-declared queue payloads, anyone able to publish to the queue can wield the worker's elevated privileges.

### 17.1. Job Execution Contract

~~~text
Operation: execute_export
Workload: export-worker
Input: event_id, job_id, operation_id, schema_version

Preconditions:
  - Message originates from permitted source/topic
  - Job is committed and exists in authoritative DB
  - Job tenant/resource/action match authoritative records
  - Job is neither cancelled nor already completed
  - Authorization/revocation policies at execution pass

Effects:
  - Read exact report and allowed columns
  - Write object to tenant-scoped storage path
  - Update state, audit, and completion event
  - Side effects idempotent by operation_id

On failure:
  - Never claim false completed
  - Reconcile unknown states
  - Policy unavailable -> defer/deny, never allow
~~~

### 17.2. Worker Pseudocode

~~~python
def execute_export_event(event, workload):
    verify_workload_identity_and_topic(workload, event.topic)
    validated = parse_export_event(event)

    job = job_repo.load_committed(validated.job_id)
    if job is None or job.operation_id != validated.operation_id:
        quarantine(event)
        return

    if job.status in {"COMPLETED", "CANCELLED"}:
        return  # Must enforce real idempotent state transitions.

    require_job_scope(job, tenant_id=job.tenant_id)
    enforce_execution_authorization_policy(job, workload)

    report = report_repo.get_by_id_and_tenant(
        job.report_id,
        job.tenant_id,
    )
    if report is None:
        mark_failed_or_reconcile(job)
        return

    data = select_only_allowed_fields(report, job.columns)
    object_ref = write_output_idempotently(
        operation_id=job.operation_id,
        tenant_id=job.tenant_id,
        content=data,
    )
    verify_output_integrity(object_ref)

    commit_job_completed_and_outbox(job, object_ref)
~~~

Handle concurrency, races, transaction boundaries, partial object writes, and crashes at every step. This snippet expresses invariants only rather than assuming helper functions inherently guarantee concurrency or permissions.

## 18. Transactional Outbox, Duplicate Events, and Idempotency

Creating a job in the database and publishing directly to a queue risks the **dual-write problem**:

- Database commits, but queue publish fails.
- Publish succeeds, but database rolls back.
- Publish succeeds, but lost acknowledgments cause the relay to resend.

A transactional outbox persists the job and event in a single DB transaction where suitable. A relay publishes committed events, while consumers accept the reality of **possible duplicate deliveries**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant D as DB + Outbox
    participant R as Relay
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    C->>A: Request export idempotency=K1
    A->>D: Commit job + event + audit
    D-->>A: Commit success
    A-->>C: 202 + operation_id
    R->>D: Read pending outbox
    R->>Q: Publish event
    Q-->>R: Ack
    R->>D: Mark delivered
    Q->>W: Deliver event (may repeat)
    W->>D: Verify job and state
    W->>S: Idempotent output write
    W->>D: Commit outcome
~~~

### 18.1. Do Not Claim Unproven "Exactly-Once"

Brokers may offer transactional semantics within bounded scopes, yet "end-to-end exactly-once" across HTTP, DB, queues, storage, and email does not appear automatically. Focus on **idempotency**, unique constraints, state machines, and reconciliation.

### 18.2. Timeouts After Commit

If the API commits yet drops the response, clients retry with the same key. The API must return the stored operation/status instead of spawning a second job. Never infer "timeout means nothing changed."

## 19. File Download Permission Is a Separate Decision

Creating an export does not mean anyone knowing `operation_id` may download the file. When a job finishes, the user hits the download endpoint; the API verifies permissions on the output/tenant and issues a **narrow grant**.

### 19.1. Download Capability

~~~text
Issuer: download-broker
Resource: object O9 of export OP-817
Tenant: T9
Action: object.read
Audience: download-endpoint or appropriate storage service
Expiry: short, matching classification
Holder binding: per business need, bearer or session-bound
Revocation: clear capability and latency per infrastructure
~~~

Signed URLs are typically bearer capabilities: anyone holding an unexpired link can access it without holder binding. Links can leak via logs, browsers, clipboards, referrers, or forwarding. Never claim instant revocation unless the storage mechanism supports it.

### 19.2. Granting Download Differs from Granting Export Creation

- `report.export` authorizes requesting file creation per policy.
- `export.download` authorizes retrieving a specific operation's output.
- `report.share` authorizes extending access to other recipients if supported.
- Never send storage admin keys to browsers.
- Never assume downloaded files can be recalled merely by deleting the link.

## 20. Errors and Fail Secure

Error contracts must inform consumers what happened **without disclosing secrets**, while blocking unauthorized actions from proceeding.

| Scenario | Response / Action | Design Flaw to Avoid |
|---|---|---|
| Invalid token | Reject; zero elevated principals | Falling back to body `user_id` |
| Out-of-tenant resource | Deny / hide existence per policy | Returning cross-tenant metadata |
| Missing `report.export` | Deny; create zero jobs | Retrying to bypass policy |
| Policy unavailable | Defer/deny sensitive operations | Defaulting to allow |
| KMS unavailable | Defer encryption/decryption per contract | Writing plaintext or hardcoding keys |
| Queue unavailable | Return accepted only if equivalent durable persistence succeeded | Returning 202 when jobs can vanish |
| Duplicate request | Return stored operation or conflict on different intent | Creating two tasks |
| Storage partial write | Not completed; clean up / reconcile | Sending links to invalid files |
| Rate limited | Return 429 / specify backoff | Infinite retries causing overload |
| Unexpected exception | Safe public error code, correlation ID | Stack traces, SQL, or keys in responses |

### 20.1. Graceful Degradation Is Not Fail Open

You can continue serving public courses from cache when the policy engine fails if they are classified public and caching is properly designed. Never use a policy outage to let all users read private reports.

## 21. Rate Limits, Quotas, and Anti-Abuse

Even an API that authenticates and authorizes accurately can lose availability without resource limits.

### 21.1. Limiting Dimensions

| Dimension | Example |
|---|---|
| Principal | Requests/exports per user |
| Tenant | Export job and storage budgets |
| Endpoint | Rate/size/complexity by operation type |
| Resource | Downloads per output within a reasonable window |
| Worker pool | Concurrency, queue depth, and CPU/memory |
| Downstream | DB connections, KMS requests, vendor API calls |
| Global | Circuit breakers, backpressure, and load shedding |

### 21.2. Never Use One IP as the Sole Identity

IPs can be shared via NAT or rotated; abusers can wield many IPs. Combine principals, tokens/sessions, tenants, endpoints, and appropriate signals while shielding legitimate users from unwarranted lockouts.

### 21.3. Retry Budgets

If APIs, workers, and storage all retry independently without coordination, request amplification sparks retry storms. Enforce end-to-end deadlines and total retry budgets, separating retryable errors from authorization/validation failures.

## 22. CORS, CSRF, Browser, and Mobile Clients

CORS is a browser policy governing which origins may read responses via JavaScript; it **is not a user authentication mechanism** and does not stop non-browser clients from calling APIs.

### 22.1. When Using Cookies

- Enforce CSRF protections on state-changing operations.
- Set `SameSite` aligned with expected cross-site flows.
- Never combine `Access-Control-Allow-Origin: *` with arbitrary credentialed requests.
- Never use `GET` for creating exports, granting rights, or changing roles.
- Validate `Origin`/`Referer` where helpful without treating them as token/session replacements.

### 22.2. When Using Bearer Tokens

- Threat-model client token storage; never embed long-lived secrets in public web/mobile code.
- Scope audiences, permissions, expirations, and refresh flows.
- Never put tokens in query strings.
- Never log or forward tokens to external analytics.
- XSS can still abuse sessions or read data despite `HttpOnly` cookies; content defenses and solid CSPs remain essential.

## 23. File Uploads and Downloads

APIs handling files face far more risk than checking a `.pdf` extension.

### 23.1. Uploads

- Authenticate and authorize by user/resource before accepting bytes.
- Enforce per-tenant size, type, count, and quota caps.
- Never trust filenames, MIME types, or client-declared content lengths alone.
- Store in isolated areas with server-chosen object names.
- Scan/inspect content per context; bound parsing of complex formats.
- Never process files with filesystem/cloud admin privileges.
- Set safe `Content-Disposition` and `Content-Type` when serving.
- Establish lifecycles, retention, and cleanup for failed uploads.

### 23.2. Downloads

- Verify permissions **on the exact resource**; if using signed URLs, account for lifetime and onward forwarding.
- Never let clients pass arbitrary server paths or object keys served under admin credentials.
- Prevent uncontrolled public CDN caching of private files.
- Log outcomes and scopes without logging raw grants.

## 24. Logging, Auditing, and Protecting Observability Data

Logs aid incident detection, yet over-logging creates major data leaks.

### 24.1. What Must Audits Answer?

- Who: verified principal, workload, and executor?
- Did what: specific action, e.g., `report.export`?
- To what: resource and tenant?
- When: trustworthy timestamp from event origin?
- Outcome: denied, accepted, committed, completed, failed?
- Why: policy version and safe decision reason?
- Correlation: operation ID, event ID, correlation/trace ID?

### 24.2. What Should Never Be Logged

- `Authorization` headers, cookies, bearer tokens.
- Raw signed download URLs.
- Private keys, API secrets, or OTPs.
- Passwords and unnecessary raw PII.
- Full report contents or exported files.
- Queue/DLQ data payloads exceeding investigative necessity.

### 24.3. Audits Differ from Debug Logs

Debug logs can be sampled, reformatted, or purged early. Audits for role grants and sensitive exports require durable storage, access controls, retention, tamper protection, and business-source reconciliation. Use outboxes for critical events where needed; never assume calling a logger completes auditing.

## 25. Secrets, Cryptography, and Key Management

Cryptography protects confidentiality and integrity without replacing authorization.

### 25.1. Architectural Questions

- At which boundaries is TLS enforced properly?
- Are token signing keys stored in appropriate KMS/secret managers?
- Do workloads hold distinct short-lived identities/credentials instead of sharing static keys?
- Have key rotation and revocation been rehearsed?
- Is tenant/resource binding enforced during decryption?
- Which key versions are needed for backups/restores?
- If KMS fails, could the system fall back to plaintext?
- Could personal data leak in logs or message queues even though the DB is encrypted?

### 25.2. Credential Lifecycle

Every credential needs an owner, scope, lifetime, storage location, rotation schedule, revocation procedure, audit trail, and compromise response. Never leave old signing keys active indefinitely for "compatibility."

## 26. API Security and Deployment Architecture

Clean application code can still be undone by misconfigured infrastructure:

- API gateway retains a legacy route skipping authentication.
- API database role holds `read_all`, `write_all`.
- Storage buckets are public or carry wildcard grants.
- Service accounts can impersonate any principal.
- CI/CD leaks production secrets into build logs.
- Network egress lets workers call arbitrary destinations.
- Artifacts lack provenance checks or deploy wrong versions.
- Admin endpoints sit behind private IPs without authentication.
- Backups hold sensitive data without access protections.

### 26.1. Defense in Depth

| Layer | Role |
|---|---|
| Edge/Gateway | TLS termination, route control, request bounds, early filtering |
| API middleware | Authentication and verified request context |
| Domain service | Action/resource/tenant authorization, business validation |
| Data access layer | Tenant-scoped queries, parameterization, projections |
| Database/RLS | Additional bounds by identity, schema, ownership |
| Queue/Worker | Provenance, idempotency, reauthorization / scoped delegation |
| IAM/Storage/KMS | Restricts effective workload capabilities |
| Audit/Monitoring | Violation detection and traceability |
| CI/CD/Admission | Artifact integrity, config policies, regression checks |

Never rely on **a single layer** to preserve confidentiality and integrity in all scenarios.

## 27. Failure Modes and API Resilience

Secure APIs handle failures deliberately. Tests where "every service is healthy" do not prove fail-secure behavior.

### 27.1. Fault Matrix

| Fault | Invariant to Verify | Criterion |
|---|---|---|
| IdP/token verification timeout | Never mint fake principals | Protected requests never auto-allow |
| Policy timeout | `report.export` still requires permission | Zero unauthorized jobs |
| DB primary failover | Tenant isolation and commit semantics hold | Zero cross-tenant data or fake success |
| KMS unavailable | Outputs never degrade to plaintext | Zero out-of-policy plaintext files |
| Queue duplicate | Single operation never multiplies side effects | Idempotent consumers |
| Relay publish timeout | Job/outbox stay consistent per contract | Reconciliation preserves accepted jobs |
| Storage partial write | Never marks completed prematurely | File verified or job failed/deferred |
| Audit sink down | Mandatory evidence never silently drops | Outbox/backpressure per policy |
| Cache stale post-revocation | Revoked rights expire within defined window | Timed deny tests |
| Incident rollback | Never reopens unauthenticated/unauthorized routes | Security floor preserved |

### 27.2. RTO/RPO Alone Do Not Prove Security Resilience

A failover meeting RTO that restores a snapshot with stale roles or exposes object storage across tenants is a security failure. Recovery drills must verify authorization, tenant mappings, key versions, audits, and data alongside availability.

## 28. Secure API Testing Pyramid

### 28.1. Unit and Property Tests

Verify properties:
- Unknown actions, enums, roles, and missing tenants never auto-allow.
- Resource loaders always bind tenant scope.
- Field allowlists reject ungranted admin/PII fields.
- Idempotency fingerprints stay consistent and conflicts are caught.
- Error mappers exclude secrets and internals.

### 28.2. Integration / Contract Tests

Verify API → policy → DB, API → outbox → queue → worker, broker → storage, and old/new consumer compatibility.

### 28.3. Negative Security Tests

Provision synthetic users, roles, tenants, and reports to test:
- Tokens with wrong issuer/audience/expiry.
- T9 user requesting T12 report.
- Teacher with view calling export.
- Mass assignment of `role`/`is_admin`.
- Reused idempotency key with conflicting payload.
- Duplicate and delayed queue messages.
- Wrong resources or expired/revoked signed URLs.
- Unauthorized service-to-service calls.
- Policy and KMS faults producing zero open fallbacks.
- Over-limit requests and file uploads.
- Legacy API / admin routes offering no bypasses.
- Responses and logs exposing zero restricted fields.

### 28.4. Controlled Production Validation

Synthetic probes and narrow canaries catch regressions. Active fault injection or security tests in production must be explicitly approved, tightly scoped, and governed by stop conditions, owners, and rollbacks. Never use real customer data outside authorized procedures.

## 29. Capstone Test Matrix

| ID | Case | Expected |
|---|---|---|
| T01 | Unauthenticated user calls private report | Access denied |
| T02 | Valid token with wrong audience | Rejected |
| T03 | Expired token | Rejected |
| T04 | Caller sends forged `X-Role=admin` | Self-declared role grants nothing |
| T05 | T9 user reads T12 report | Zero data leaked |
| T06 | T9 user exports T12 report | Zero jobs/outputs created |
| T07 | Teacher with view calls export | Denied for exact action |
| T08 | Body embeds `is_admin`/`tenant_override` | Permissions/tenant unchanged |
| T09 | Unpermitted `support_notes` column requested | Rejected or stripped per contract; no leak |
| T10 | Arbitrary object key supplied | Cannot bypass resource binding |
| T11 | API given URL pointing to internal metadata service | SSRF egress/filter blocks |
| T12 | SQL input contains special characters | Parameterized; SQL structure intact |
| T13 | Retry with same idempotency key/intent | Same operation; zero double effects |
| T14 | Same key with different request | Conflict |
| T15 | Timeout after DB commit | Status lookup or idempotent retry |
| T16 | Outbox relay republishes | Worker remains idempotent |
| T17 | Message spoofs producer/job | Quarantined/denied; report unread |
| T18 | Worker attempts reading another tenant | IAM/policy denies |
| T19 | Policy timeout | Sensitive action deferred/denied |
| T20 | KMS outage | Zero plaintext fallback |
| T21 | Storage partial upload | Never falsely marked completed |
| T22 | Share/download grant wrong audience/resource | Rejected |
| T23 | Grant expired or revoked | Honors revocation policy |
| T24 | Link with token in URL logged | Redacted; bearer absent from logs |
| T25 | Request exceeds quota/payload size | Controlled rejection |
| T26 | Role revoked while job queued | Execution follows policy cleanly |
| T27 | Legacy admin endpoint | Cannot bypass authentication/authorization |
| T28 | Backup restore | Data/rights accurate; keys and audits reconciled |
| T29 | Analytics data export | Permitted fields only |
| T30 | Audit sink unavailable | Sensitive actions never silently lose evidence |

Every test specifies actor, input, baseline, setup, expected DB/storage state, and evidence—not just an HTTP status code.

## 30. Integration Test Example in Pseudocode

~~~python
# Pseudocode: test environment uses synthetic data and test tokens.
def test_export_security(api, fixtures, job_store, storage):
    user_t9 = fixtures.tenant_admin("T9")
    report_t9 = fixtures.report(tenant="T9")
    report_t12 = fixtures.report(tenant="T12")

    authorized = api.post_export(
        user=user_t9,
        report_id=report_t9.id,
        body={
            "format": "csv",
            "idempotency_key": "same-operation-12345",
        },
    )
    assert authorized.status == 202
    op = authorized.body["operation_id"]

    repeated = api.post_export(
        user=user_t9,
        report_id=report_t9.id,
        body={
            "format": "csv",
            "idempotency_key": "same-operation-12345",
        },
    )
    assert repeated.body["operation_id"] == op
    assert job_store.count_by_operation(op) == 1

    forbidden = api.post_export(
        user=user_t9,
        report_id=report_t12.id,
        body={
            "format": "csv",
            "idempotency_key": "new-operation-12345",
        },
    )
    assert forbidden.status in {403, 404}
    assert not job_store.exists_for(
        user=user_t9.id,
        report_id=report_t12.id,
    )
    assert not storage.has_unauthorized_export(
        tenant="T9",
        report_id=report_t12.id,
    )
~~~

Real tests must add teacher authz checks, wrong-audience checks, worker IAM, failed side effects, race/concurrency cases, and exact error contracts. This pseudocode merely illustrates **checking business outcomes post-request**, not a complete production framework.

## 31. From Findings to Improved Architecture

Suppose a review uncovers these findings:

| Finding | Impact | Remediation |
|---|---|---|
| F1: Tenant header trusted directly | Cross-tenant data exposure | Verified memberships + tenant-bound lookups |
| F2: `role=admin` in body | Function authorization bypass | Verified principals + action/resource policies |
| F3: Worker has wildcard storage rights | Large blast radius, confused deputy | Scoped IAM + committed job validation |
| F4: Missing idempotency | Duplicate jobs/files, corrupted side effects | Idempotency keys + outbox + consumer dedup |
| F5: Public error leaks raw token | Credential leakage | Sanitized errors + telemetry redaction |
| F6: Long-lived download links | Token reuse, onward sharing | Short-lived scoped grants, explicit revocation model |
| F7: Missing field checks | PII/support-note leaks | Field-level authorization + minimization |
| F8: Policy outage → allow | Fail-open during dependency outages | Deny/defer + degraded-mode tests |
| F9: Audits log HTTP requests only | Unknown real commits/outcomes | Durable audits tied to transactions/business outcomes |
| F10: Legacy admin route bypass | Defeats all new controls | Route inventory, disable paths, IAM boundaries |

### 31.1. Prioritized Roadmap

**Immediate:** close proven cross-tenant access, role/body bypasses, fail-open paths, and secret exposures; consider containment where warranted.

**Near-term:** resource authorization, least-privilege IAM, data minimization, outbox/idempotency, audits, and negative tests.

**Next:** key rotation/delegation, scoped download capabilities, deletion/retention, and recovery drills.

**Ongoing:** per-change threat modeling, CI/CD policy gates, contract compatibility, and operational observability.

Never wait for a full rewrite before closing known unauthorized access paths.

## 32. Sample ADR for the Case Study

~~~text
ADR: Secure report export and download API

Context:
  Multi-tenant learning platform with users, reports,
  asynchronous exports, object storage and notifications.

Security invariants:
  - No cross-tenant report access.
  - No export without report.export on the exact resource.
  - No worker arbitrary resource read or storage key disclosure.
  - No duplicate effect for one export operation.
  - No plaintext fallback or false completed status.
  - Sensitive audit events are recoverable.

Decision:
  - Verify principal via trusted identity boundary.
  - Resolve report within verified tenant before authz.
  - Use action/resource/tenant policy checks.
  - Minimize response and export fields.
  - Commit job + outbox + required audit atomically where applicable.
  - Validate job at worker; use scoped IAM and idempotency.
  - Recheck download right and issue scoped, short-lived grant.
  - Fail secure on unavailable policy/KMS.

Alternatives:
  - Gateway-only authorization (insufficient for object scope)
  - Shared admin storage key (too broad)
  - Synchronous export (latency and load trade-offs)
  - Public link by default (unacceptable for private data)

Rollout:
  Staging negative tests -> canary -> tenant cohorts -> full rollout.
  Remove legacy routes and credentials after migration.

Release gates:
  No unauthorized cross-tenant side effects,
  authn/authz tests pass, IAM/storage scope verified,
  idempotency/timeout tests pass, audit and recovery evidence exist.

Residual risks:
  Recipient may retain already downloaded data.
  Short-lived bearer grant can be transferred during its validity.
  Policy cache/revocation has bounded staleness according to contract.

Owners:
  API team, Security, Data owner, Platform/SRE.
~~~

ADRs capture decisions and bounds; they do not replace tests, policies, runbooks, or verifying actual deployment configurations.

## 33. Definition of Done and Release Gates

An API is not done simply because an endpoint runs and returns valid JSON. For sensitive changes, Definition of Done should require:

- [ ] Assets, principals, actions, and trust boundaries are documented.
- [ ] Threat model covers both primary and secondary paths.
- [ ] Authentication verifies from proper sources without trusting self-declared identities.
- [ ] Resource and function authorization protect every sensitive route.
- [ ] Tenant isolation is tested across API, workers, DB/caches/search/storage where relevant.
- [ ] Input validation covers schemas, sizes, semantics, and prevents mass assignment.
- [ ] Queries are parameterized or use safe server-side allowlists for dynamic structures.
- [ ] Data minimization holds across responses, exports, events, and telemetry.
- [ ] Zero secrets/tokens/signed URLs appear in error responses, logs, or DLQs.
- [ ] Rate limits, quotas, deadlines, and retry budgets are enforced.
- [ ] Idempotency and unknown-outcome semantics are defined.
- [ ] Queue producers, workers, and storage IAM hold narrow privileges with verified provenance.
- [ ] Share/download link policies define TTL, audience, and revocation.
- [ ] Policy/IdP/KMS outages never default permissions to allow.
- [ ] Audits capture actor/action/resource/outcome with proper durability and retention.
- [ ] Required positive/negative/security-contract and fault tests pass.
- [ ] Evidence confirms no legacy routes or uncontrolled internal bypasses remain.
- [ ] CI/CD, artifact/config/secret management comply with security policies.
- [ ] Backups, restores, rollbacks, and release gates have owners and evidence.
- [ ] Residual risks are documented without claiming absolute security.

### 33.1. Release-Blocking Criteria

Examples warranting blocking release:

- Exploitable cross-tenant read or export.
- API allows role mutation or export based solely on client-supplied fields.
- KMS/policy errors cause plaintext fallbacks or fail-open behavior.
- Broadly privileged workers allow forged queue messages to read arbitrary data.
- Signed URLs/tokens logged where unintended actors can access them.
- Missing evidence of resource-level authorization checks.
- Rolling back to an older version reopens a confirmed flaw.
- Sharing/exporting sensitive data lacks clear purpose, scope, or owner.

Blockers and exceptions must go through authorized risk-acceptance workflows; never lower standards under deadline pressure.

## 34. Comprehensive Exercise

**Hypothetical scenario:** LearningHub is launching a feature letting instructors download progress reports to send to enterprise partners. One team proposes:

- Verify only JWT signatures at the gateway.
- In the API, the body carries `role` and `tenant_id`; code uses those fields to query.
- The worker reuses the same access key as the admin service.
- Export files sit in private storage, yet signed URLs last 30 days.
- Queue events carry `authorized=true`.
- On policy engine timeout, the API still creates exports to preserve availability.
- Debug logs capture request headers for every request.
- Current tests check only "admin downloads valid report."

### 34.1. Learner Tasks

1. Identify at least ten risks and map each to a trust boundary.
2. Write minimum security invariants for viewing, exporting, and sharing.
3. Design sources of truth for principal, active tenant, and resource ownership.
4. Define policies separating `report.view`, `report.export`, and `report.share`.
5. Design contracts for `POST` export and `GET` operation status.
6. Show how idempotency operates when clients time out post-commit.
7. Diagram the API → DB/outbox → queue → worker → storage → download flow.
8. Design worker verification; explain why `authorized=true` must not be trusted.
9. Propose IAM boundaries and KMS/storage restrictions.
10. Evaluate 30-day download links: recipient binding, onward sharing, and revocation.
11. Specify which fields belong in queues, notifications, and audits.
12. Propose rate limits, quotas, and anti-abuse controls.
13. Design failure policies for IdP, policy, KMS, and storage outages.
14. Write at least 12 negative/fault tests and PASS criteria.
15. Write a brief ADR covering trade-offs, rollout, and rollback.
16. State release-blocking criteria.
17. Describe residual risk that cannot be fully eliminated once recipients download files.
18. Explain which evidence suffices to defend the architectural decision in a review.

### 34.2. Solution Hints

- A valid JWT signature is insufficient; verify issuer, audience, expiry, and resource-level rights.
- Never trust `tenant`/`role` from body; rely on verified principals and authoritative memberships.
- Fetch reports scoped to tenant before authorizing the specific action.
- Workers verify committed jobs and run with minimal privileges; never trust queue booleans.
- Outbox, idempotency, and status lookups solve key distributed failure modes.
- Return `202` only after meeting contracted acceptance guarantees; never fake `completed`.
- Share/download grants must be issued separately, bounding resource, action, audience, and lifetime.
- Unavailable policy does not equal allow; deny/defer sensitive operations.
- Logs exclude bearer tokens and signed URLs.
- Negative tests inspect DB, queues, files, and audits alongside HTTP status codes.
- Already-downloaded files cannot be automatically recalled simply by deleting URLs.

## 35. Self-Check Questions

1. Why does API gateway authentication not replace resource authorization?
2. How does BOLA differ from BFLA?
3. When a user alters `tenant_id` on a request, where does the system obtain the valid tenant?
4. Can hard-to-guess resource identifiers replace authorization?
5. Why does an export worker using cloud admin keys create confused-deputy risk?
6. What makes `202 Accepted` more trustworthy than a vague "success" response?
7. After a timeout, why must we never assume the operation failed?
8. Which part of the dual-write problem does transactional outbox solve?
9. Why are idempotent consumers still needed even with an outbox?
10. What is a signed URL in terms of capabilities and risks?
11. Is CORS authorization? When does CSRF apply?
12. When do APIs need query-depth limits, export-volume caps, or rate budgets?
13. Why can serializing full entities cause data exposure?
14. When KMS or the policy engine is unavailable, how should sensitive actions behave?
15. When a role was just revoked, what determines whether cached grants remain accepted?
16. How does a commit-time audit event differ from logging "user clicked Export"?
17. Why can a test asserting only HTTP 403 miss real side effects?
18. How can a release rollback become a security vulnerability?
19. How do you verify tenant isolation holds after failovers and restores?
20. Which risks cannot be solved by token TTLs or encryption alone?

### 35.1. Answering Guidance

Answer with mechanisms **at the enforcement point**, not just tool names. Saying "use JWT" omits checking issuer/audience/expiry, omits user permissions on report R7, and omits worker behavior post-revocation. Strong answers always connect **invariant → control → evidence**.

## 36. Secure API Design Summary Checklist

A concise review can center around six pillars:

| Pillar | Primary Question | Required Evidence |
|---|---|---|
| **Identity** | Who is calling and what is the trusted identity source? | Token/session/workload verification tests |
| **Authority** | Which action may the caller run on which resource/tenant? | Resource-level policies and negative tests |
| **Data** | What data is accepted/returned/exported, to whom, and for how long? | Schemas, field allowlists, retention, data flows |
| **Consistency** | What happens on timeouts, duplicates, retries, or delayed events? | Idempotency, outboxes, state machines, reconciliation |
| **Failure** | When IdP, policy, KMS, DB, or storage fail, what stays safe? | Fault injection, fail-secure tests, recovery evidence |
| **Operations** | Who monitors, grants privileges, deploys, revokes, audits, and rolls back? | IAM, logs/audits, CI/CD gates, and runbooks |

Good designs do not necessarily stack the most security tools. They place the right controls to **prevent a narrowly scoped principal, message, or dependency failure from expanding into unintended privileges and effects**.

## 37. Conclusion

**Secure API design** is not a collection of isolated tricks. It is a discipline uniting principles: trustworthy authentication, resource-level authorization, least privilege, secure defaults, defense in depth, fail secure, data minimization, asynchronous task safety, and continuous verification.

In the LearningHub case study, an export API is secure only when the **entire end-to-end path** is designed and tested: clients never dictate privileges, APIs verify resources and tenants, databases constrain data, queues enforce provenance, workers hold narrow IAM and idempotency, storage shields out-of-scope objects, download grants enforce lifecycles, audits remain traceable, and failure modes open no bypasses.

Before deploying any API, ask: **"If a user swaps IDs, a token leaks, an internal service is compromised, a queue replays events, the policy engine fails, or permissions are revoked mid-flight, does the system still preserve its security invariants—and do we have test evidence at every boundary?"** That is the practical test of a secure API architecture.
