# Designing Auditing for Sensitive Actions While Protecting Secrets

## 1. Auditing Must Produce Evidence Without Becoming a Leak Source

In the **INTEGRATION_API_FUNDAMENTALS** module, APIs are treated as **inter-system communication contracts**: requests, responses, HTTP semantics, data, errors, security, reliability, performance, and compatibility must all be defined clearly. For sensitive operations, the contract must also specify how **audit evidence** is generated and who may view it.

Suppose a customer support agent may **propose a refund**, while another authorized person must **approve the refund**. A request:

~~~http
POST /v1/refunds/REF-42/approvals HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: approve-REF-42-A1

{"decision":"approve","reasonCode":"CUSTOMER_DISPUTE_RESOLVED"}
~~~

To prove the system operated properly, you may need to know:

- **Who** actually initiated the action and under which identity?
- **What action** was requested: refund approval, rejection, permission change, or credential issuance?
- **Which resource** was affected, and in which **tenant**?
- **When** did the request, authorization decision, and state change occur?
- Was the **authorization decision** allow or deny, and under which policy/version?
- What was the **actual outcome**: committed, rejected, pending, or uncertain?
- Which identifiers tie **events together** across gateway, application, database, and downstream?

Yet if audit logs store verbatim `Authorization` headers, full bodies, card numbers, or private customer notes, the audit store becomes a **high-value repository of secrets**.

**Core principle:** Capture enough **context and evidence** for audit purposes, while **never copying unnecessary secrets or personal info**. Traceability and data minimization must be designed together, not bolted on as log masking after deployment.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **audit trails**, access logs, application logs, security events, and distributed traces.
2. Identify **auditable actions** based on risk and business invariants.
3. Design an **audit event schema** capturing actor, tenant, resource, action, decision, outcome, and correlation IDs.
4. Record **successful, denied, and uncertain outcomes** without drawing false conclusions.
5. Protect **secrets, PII, and sensitive data** using allowlists, classification, controlled masking, and dedicated access rights.
6. Combine auditing with **transactions/outboxes, idempotency, tamper-evident retention, and lifecycle governance**.
7. Design tests verifying **evidence completeness** while ensuring **secrets never leak**.

## 2. Audit Trails Differ from Access Logs, Application Logs, and Traces

Never rely on one generic log file as the sole source of evidence for every scenario.

| Data Source | Primary Question | Example | Risk If Misused |
| --- | --- | --- | --- |
| **Access log** | Which requests hit endpoints, with what status/latency? | `POST /refunds/.../approvals → 200, 128 ms` | May log sensitive URIs, headers, IPs, or queries |
| **Application log** | How did code execute, and where did errors occur? | `Payment provider timeout` | Frequently logs excessive bodies/exceptions |
| **Distributed trace** | Which services and spans did a request cross? | `traceId` linking gateway → service → provider | Trace baggage/tags may hold tokens or PII |
| **Security event** | What suspicious behavior or control fired? | `AUTHORIZATION_DENIED`, rate-limit abuse | High volume; easily flooded without limits |
| **Audit trail** | Who requested/was authorized/executed which sensitive change, with what outcome? | `REFUND_APPROVAL_COMMITTED` for `REF-42` | If unprotected, leaks user info and internal policies |

Audit trails carry stricter expectations:

- **Defined completeness:** specific action classes guaranteed to leave an event.
- **Integrity:** hard to delete, alter, or forge evidence undetected.
- **Queryability:** searchable by tenant, actor, resource, and time range.
- **Stable semantics:** action/outcome codes do not shift meaning on code refactors.
- **Separate viewing rights:** not everyone reading technical logs may view sensitive business history.
- **Retention and deletion:** policies aligned with security and privacy duties.

**Auditing is part of business and security design**, not merely toggling web-server access logs on.

## 3. Which Sensitive Actions Need Auditing?

Start design from **threat models and investigation requirements**, not from “log every request.”

### 3.1. Action Classes Commonly Requiring Evidence

| Category | Example Actions | Critical Evidence |
| --- | --- | --- |
| **Permission changes** | Grant admin role, edit policy, delegate, open data access | Actor, target principal, before/after rights, policy, approval |
| **Financial** | Create/approve/refund, adjust limits, adjust balances | Operation ID, resource ID, rule-governed amounts, commit outcome |
| **Secrets** | Issue API key, rotate, revoke credentials, swap certificates | Credential ID, scope, owner, action—never the secret value |
| **Personal data** | View/export/delete sensitive data, change consent | Purpose, data scope, subject, outcome, actor |
| **Accounts** | Change login email, reset MFA, lock/unlock account | Actor, subject, verification method, outcome |
| **System admin** | Edit production config, disable security control, break-glass | Reason, approval session, duration, executor |
| **Bulk operations** | Export 100,000 profiles, change roles for many users | Batch ID, scope, per-item outcomes or reconcilable summary |

Not every `GET` needs a heavy audit event. Yet **GETs of highly sensitive data**, such as downloading identity dossiers or exporting customer tables, may still require **access auditing** even without mutating state.

### 3.2. Risk-Based Classification

Sample decision matrix:

| Tier | Examples | Audit Policy |
| --- | --- | --- |
| **High** | Refunds, admin role changes, sensitive exports, key revocations | Structured audit, durable guarantees, tight access, alerting where fitting |
| **Medium** | Profile edits, notification prefs, delivery address edits | Audit by field/permission and risk; keep raw PII out |
| **Low** | Public catalog reads, health checks | Access logs/metrics may suffice; skip per-call business audit |

Examples are suggestions only. Real audit needs depend on industry, risk, data sensitivity, partner agreements, and applicable regulations.

## 4. Capturing Who, What, On Which Resource, and With What Outcome

A useful audit event does not need the entire request body, yet must answer core questions.

### 4.1. Fields to Consider

| Field Group | Example | Role |
| --- | --- | --- |
| **Event ID** | `eventId` | Deduplication, evidence lookup |
| **Event type** | `REFUND_APPROVAL_COMMITTED` | Distinguishes intent, decision, and execution state |
| **Timestamps** | `occurredAt`, `recordedAt` | Separates occurrence time from ingestion time |
| **Actor** | `principalId`, `actorType` | Who acted in the system |
| **Delegated subject** | `onBehalfOf`, `delegationId` | Representation/delegation if applicable |
| **Tenant** | Verified `tenantId` from auth context | Partitioning, accurate org tracing |
| **Resource** | `resourceType`, `resourceId` | Affected target resource |
| **Action** | `action`, `operationId` | What happened and linked workflow |
| **Authorization** | `authorization.decision`, `policyVersion` | Allow/deny under which policy |
| **Outcome** | `outcome`, `effectState` | Committed, rejected, pending, or indeterminate |
| **Correlation** | `requestId`, `traceId`, `idempotencyRef` | Connects calls and downstream steps |
| **Categorized reason** | `reasonCode` | Supports investigation without free-text notes |
| **Emitter** | `service`, `region`, `eventSchemaVersion` | Producer tracking and schema compatibility |

### 4.2. Do Not Assume Every Request Has Only One Actor

Example:

- Employee A clicks “Approve” on the admin portal.
- API Gateway authenticates A's session.
- Workflow Service runs under its own service account.
- A worker sends commands using machine-to-machine credentials.

If audit records only the **worker service account**, investigators cannot tell who initiated it. If it records only **A**, investigators miss which service executed it.

Designs should distinguish:

- **Initiating actor:** human/system starting the business action.
- **Authenticated principal:** identity actually authenticated at the handling endpoint.
- **Executing service:** workload performing the technical step.
- **Delegated / on-behalf-of subject:** represented party per verified delegation.

Never trust a client-supplied `actorId` field as proof of identity. Derive actors from **trusted security context**, or from verified, properly scoped delegation tokens.

### 4.3. Tenant ID Must Come from a Trusted Source

For a request:

~~~http
POST /v1/tenants/TENANT-81/refunds/REF-42/approvals HTTP/1.1
Authorization: Bearer <redacted>
~~~

`TENANT-81` in the URI is merely **an input to verify**. Audit should log the confirmed tenant after the server **verifies permissions and resource–tenant linkage**, never blindly copying URL tenants as authorized.

If denied before identifying the resource's tenant, record `requestedTenantId` separately (marked as **untrusted request input**) without exposing the real owning tenant.

## 5. Designing a Structured Audit Event Schema

### 5.1. Example Committed Refund Approval Event

~~~json
{
  "eventId": "AUD-20261127-000091",
  "eventSchemaVersion": 1,
  "eventType": "REFUND_APPROVAL_COMMITTED",
  "occurredAt": "2026-11-27T09:14:23.456Z",
  "recordedAt": "2026-11-27T09:14:23.482Z",
  "source": {
    "service": "refund-workflow",
    "environment": "production"
  },
  "actor": {
    "principalId": "USER-71",
    "type": "human",
    "authenticatedVia": "workforce-sso"
  },
  "executor": {
    "servicePrincipalId": "refund-worker-prod"
  },
  "tenantId": "TENANT-81",
  "resource": {
    "type": "refund",
    "id": "REF-42"
  },
  "action": "refund.approve",
  "authorization": {
    "decision": "allow",
    "policyId": "refund-approval-policy",
    "policyVersion": "v7"
  },
  "outcome": "committed",
  "effect": {
    "newStatus": "approved",
    "resourceVersion": 18
  },
  "reasonCode": "CUSTOMER_DISPUTE_RESOLVED",
  "correlation": {
    "requestId": "REQ-923",
    "traceId": "TRACE-9b17",
    "operationId": "OP-991"
  }
}
~~~

This is an **illustrative schema**, not a universal audit JSON standard. Notice:

- No access tokens, API keys, private keys, or session cookies.
- Does not copy raw bodies containing customer explanations.
- Needs no emails or phone numbers if `USER-71` can be resolved under authorized lookup.
- Clearly identifies **actor, resource, policy, and commit outcome**.
- Includes `eventSchemaVersion` to evolve schemas without breaking audit consumers.

### 5.2. Auditing Denied Actions

~~~json
{
  "eventId": "AUD-20261127-000092",
  "eventType": "AUTHORIZATION_DENIED",
  "occurredAt": "2026-11-27T09:16:00Z",
  "actor": {
    "principalId": "USER-88",
    "type": "human"
  },
  "requestedAction": "refund.approve",
  "requestedResource": {
    "type": "refund",
    "id": "REF-42"
  },
  "authorization": {
    "decision": "deny",
    "reasonCode": "INSUFFICIENT_ROLE",
    "policyVersion": "v7"
  },
  "outcome": "rejected_before_execution",
  "correlation": {
    "requestId": "REQ-924"
  }
}
~~~

This proves **a request was blocked prior to execution**. Never log `outcome: committed` merely because the gateway delivered an HTTP response cleanly.

When `requestedResource.id` is caller-supplied and unverified for existence, label it **requested** and avoid disclosing internal resource metadata to unauthorized callers.

### 5.3. Schemas Need Bounds and Contracts

Rules to set upfront:

- `eventId` must be a stable identifier for deduplication.
- `eventType` and `action` use **stable machine codes**, not localized UI sentences.
- `occurredAt` comes from a trusted clock, never blindly trusting caller timestamps.
- `outcome` uses a bounded enum with **explicit commitment semantics**.
- `resourceId` is never automatically assumed publicly safe.
- `details`, if permitted, must have an **allowlisted schema**, size caps, and data classification.
- Never let producers dump arbitrary objects or raw request bodies into events “for easy debugging.”

## 6. Separating Request, Decision, Commit, and Downstream Outcome

Accurate audits reflect **what the system genuinely knows**. In integration APIs, one HTTP call can trigger multi-step work.

~~~mermaid
sequenceDiagram
    participant C as Admin Client
    participant G as API Gateway
    participant W as Refund Workflow
    participant D as Database
    participant P as Payment Provider
    participant A as Audit Pipeline
    C->>G: POST approve refund
    G->>W: Authenticated request context
    W->>W: Authorization decision
    W->>D: Commit approval + audit outbox
    D-->>W: Commit success
    W->>P: Submit refund settlement operation
    P--xW: Response lost/timeout
    W->>A: Publish approval committed event
    Note over W: Settlement state uncertain
    W->>A: Publish settlement unknown/pending event
    W-->>C: Operation status, not invented success
~~~

### 6.1. Stages That Must Not Be Conflated

| Stage | Available Evidence | What Must **Not** Be Inferred |
| --- | --- | --- |
| **Request received** | Gateway received request | Action was authorized |
| **Authorization allowed** | Policy engine permitted | Change was committed |
| **Command accepted** | Workflow persisted request | Downstream finished |
| **State committed** | Database persisted state | All other systems synchronized |
| **Downstream confirmed** | Provider confirmed success | Any remaining secondary steps finished |
| **Unknown** | Response lost or unreconciled | Definitely failed and safe to retry as a new command |

Audit schemas should therefore define **milestone-specific event types** or explicit versioned state models. Never emit `REFUND_SUCCEEDED` immediately on **receiving** a request before real results exist.

### 6.2. HTTP `202` Is Not Completion Evidence

~~~http
HTTP/1.1 202 Accepted
Location: /v1/refund-operations/OP-991
Content-Type: application/json

{"operationId":"OP-991","state":"pending"}
~~~

When returning `202`, audit can log `REFUND_REQUEST_ACCEPTED`, while `REFUND_SETTLED` is emitted only after payment settlement is confirmed. If the local transaction commits while the provider hasn't confirmed, express those two commitment scopes separately.

### 6.3. Audit Both Pre-Execution Rejections and Partial-Execution Failures

A `403`-rejected call with no side effects matches `rejected_before_execution`. A `503` after database commit cannot be logged simply as `failed_without_effect`.

When the outcome is uncertain, record `unknown` or `pending_reconciliation` alongside the operation ID, then emit a follow-up event after reconciliation. **Never infer business outcomes solely from the final HTTP code.**

## 7. Protect Data with Allowlists Instead of Logging Raw Requests

### 7.1. Anti-Pattern: Logging Full Bodies and Headers

Poor design:

~~~text
auditLog(
  request.headers,
  request.body,
  response.body,
  authenticatedUser
)
~~~

On a refund API, headers/bodies can carry tokens, emails, addresses, transaction details, or personal info. Copying everything creates **a shadow data store outside initial governance**, with different retention and viewers.

### 7.2. Better Pattern: Events Built from Selected Fields

~~~text
auditEvent = {
    eventId: newAuditEventId(),
    eventType: "REFUND_APPROVAL_COMMITTED",
    actorId: trustedSecurityContext.principalId,
    tenantId: authorizedResource.tenantId,
    resourceId: refund.id,
    action: "refund.approve",
    decision: authorizationResult.decision,
    outcome: committedState.outcome,
    operationId: workflow.operationId,
    reasonCode: validatedRequest.reasonCode,
    occurredAt: serverClock.utcNow()
}

appendAuditEvent(auditEvent)
~~~

This is **illustrative pseudocode**. What matters is that producers draw from **verified data** and **system-controlled schemas**, avoiding open-ended `details` bags that auto-serialize whole domain entities.

### 7.3. Matrix of Data to Include vs. Exclude

| Data | Include in Audit? | Rationale / Alternative |
| --- | --- | --- |
| `eventId`, `requestId`, `operationId` | **Yes** | Lookup and deduplication |
| Principal ID, tenant ID, resource ID | **Usually yes**, per permissions and sensitivity | Traces actions without names/emails |
| Action code and outcome | **Yes** | Semantic evidence |
| Policy ID/version, reason code | **Yes**, if no risky info exposed | Explains decision |
| `Authorization` header | **No** | Bearer tokens can be replayed |
| Session cookies, refresh tokens, API keys | **No** | Secrets |
| Private keys, passwords, OTPs, recovery codes | **No** | Strictly protected auth factors |
| Card PAN/CVV | **Exclude from general audit** | High-sensitivity payment data |
| Full email/phone/address | **Only when strictly required** | Prefer internal IDs or tokenization |
| Free-text notes | **Avoid by default** | Can carry PII, secrets, or unexpected content |
| Before/after scopes on permission edits | **Yes**, as scope codes | Vital for privilege-escalation investigations |
| Credential ID and scope | **Yes**, with proper viewing rights | Excludes secret value |
| Stable technical error codes | **Yes** | Aids debugging without stack traces |
| Full response body | **No by default** | Easily duplicates sensitive data |

**Masking is not magic.** If secrets enter the pipeline first and regexes try to scrub them later, new formats, nested fields, or encoding quirks will slip through. **Never collecting them at the source** is far safer than “collect then scrub.”

## 8. Omit Secrets While Still Tracing Which Credential Was Used

When an API issues, rotates, or revokes keys, auditing must identify the **credential record**, not the credential secret.

### 8.1. Example API Key Issuance Audit

~~~json
{
  "eventType":"SERVICE_CREDENTIAL_ISSUED",
  "eventId":"AUD-2001",
  "actor":{"principalId":"ADMIN-71"},
  "tenantId":"TENANT-81",
  "target":{
    "credentialId":"CRED-91",
    "ownerService":"orders-production",
    "environment":"production"
  },
  "scope":["payments:create","payments:read"],
  "outcome":"committed",
  "requestId":"REQ-2001"
}
~~~

No API key value is needed. When tracing key usage, the auth layer can log the verified **`credentialId` or key ID**. A client-sent `X-Key-Id` header never proves ownership unless bound to actual credential verification.

### 8.2. Is Hashing Raw Tokens Always Safe?

No. Logging `SHA256(token)` still creates a **linkable identifier across requests** and can leak info in some cases, especially for low-entropy tokens or guessable inputs.

If a fingerprint is needed:

- Prefer issuer-provided, verified **credential IDs / token IDs**.
- If deriving a digest, consider **HMAC with a protected secret key**, rotation policies, and purpose limits.
- Never use fingerprints as auth credentials or sole proof of token validity.
- Govern fingerprints as **subject-linkable data** with matching retention and access controls.

Never log raw tokens into audits “so we can hash them later.”

### 8.3. Revocations Must Track Propagation Scope

Emit `CREDENTIAL_REVOKE_REQUESTED` when an admin triggers revocation. Yet if invalidation must propagate to multiple verifiers, **you cannot yet claim it is revoked everywhere**.

You may need:

~~~json
{
  "eventType":"CREDENTIAL_REVOCATION_EFFECTIVE",
  "credentialId":"CRED-91",
  "operationId":"OP-REVOKE-91",
  "outcome":"effective_in_defined_scope",
  "verification":{
    "scope":"payment-api-verifiers",
    "policyVersion":"v12"
  }
}
~~~

`effective_in_defined_scope` is an **illustrative application code**. Define which verifiers fall within commitment scope, cache/TTL bounds, and verification tests. Never let one `revoked=true` DB flag claim every self-contained token is invalidated instantaneously.

## 9. Minimizing Personal Data in Audit Trails

Information that looks like “just an ID” can still **link to individuals**. Audits must honor data minimization and purpose limitation.

### 9.1. Three Questions Before Adding a Field

1. **Is this field necessary to answer a defined investigation question?**
2. **Can a code, ID, or less-sensitive category replace it?**
3. **Who will read it, how long will it live, and can extraction be controlled?**

Example auditing a shipping-address update:

Avoid logging by default:

~~~json
{
  "oldAddress":"12 Example Street, Hanoi",
  "newAddress":"34 Another Street, Hanoi"
}
~~~

It may suffice to log:

~~~json
{
  "eventType":"SHIPPING_ADDRESS_UPDATED",
  "resource":{"type":"order","id":"ORD-42"},
  "changedFields":["shippingAddress"],
  "beforeVersion":17,
  "afterVersion":18,
  "outcome":"committed"
}
~~~

If disputes require before/after values, store them in a **dedicated protected store** with narrow access rather than copying them into every audit search index; the audit event can reference that protected record.

### 9.2. Pseudonymization vs. Anonymization

- **Pseudonymization:** replaces direct IDs with codes/tokens; still re-identifiable with lookup tables or auxiliary info.
- **True anonymization:** individuals can no longer be identified using relevant methods and context.
- **Hashing emails/phones:** rarely anonymous, as input domains are guessable via dictionary checks.

Do not log `emailHash` and claim the audit contains no personal data. Privacy must be assessed against **linkability and re-identification risk**.

### 9.3. What Data May Flow Freely Through Audit Systems?

There is no rule saying “if an event helps investigations, collect anything.” Every field category needs:

- **Processing purpose** and accountable owner.
- **Authorized reader scope**.
- **Storage region and residency boundaries** where required.
- **Retention and deletion rules**.
- **Privacy request handling**, including export and query limits.

Legal specifics vary by jurisdiction and industry; this lesson covers technical design and does not replace legal counsel or organizational policy.

## 10. Authorization Decisions Need Trusted Evidence

An audit event logging `authorization.decision = allow` is meaningful only when that decision came from a **trusted authorization component**.

### 10.1. Proper Flow

~~~mermaid
flowchart TD
    A["API Request"] --> B["Authenticate principal"]
    B --> C["Resolve resource + tenant"]
    C --> D{"Check action permission"}
    D -- "Deny" --> E["Reject before execution"]
    E --> F["Audit: AUTHORIZATION_DENIED"]
    D -- "Allow" --> G["Business validation"]
    G --> H{"Execution succeeded?"}
    H -- "Yes" --> I["Commit state + audit outbox"]
    H -- "No" --> J["Audit: appropriate REJECTED/FAILED/UNKNOWN"]
    I --> K["Audit: COMMITTED"]
~~~

Never let clients submit `allowed=true` or `role=admin` and copy that straight into audits. Always log the **server-side policy evaluation outcome**, plus policy identifier/version where available.

### 10.2. BOLA and BFLA

Two common API authorization flaws:

- **Broken Object Level Authorization (BOLA):** caller can invoke an endpoint yet accesses a resource outside their permissions.
- **Broken Function Level Authorization (BFLA):** caller invokes a function/action their role or scope forbids.

If a caller holding `refunds:read` calls `POST /refunds/REF-42/approvals`, check **approval permissions** and **permissions on `REF-42`**. Audits should aid investigating both denial classes **without exposing other tenants' resources**.

### 10.3. Do Not Leak Resource Existence in Errors or Audit Lookups

If `GET /tenants/B/refunds/REF-42` from Tenant A is blocked, responses may use `403` or `404` per concealment policy. Internal audits can record the verified denial reason, yet **audit viewers** must also be authorized for that scope. Never let `/audit-events?resourceId=...` accidentally confirm an object exists in another tenant.

## 11. Multi-Tenant Isolation When Writing and Reading Audits

### 11.1. Bind Every Event to a Tenant Scope

Example:

~~~json
{
  "tenantId":"TENANT-81",
  "actor":{"principalId":"USER-71"},
  "resource":{"type":"refund","id":"REF-42"},
  "eventType":"REFUND_APPROVAL_COMMITTED"
}
~~~

Yet `tenantId` is trustworthy only when derived from **verified context and checked permissions**. A spoofed `tenantId` in a payload must never write audit events into another tenant's partition.

### 11.2. Separate Write and Read Permissions

| Principal | Reasonable Permissions |
| --- | --- |
| Refund Workflow | Append audit events for its own operational scope |
| Audit Collector | Receive, validate schemas, partition, and store events |
| Security Analyst | Query authorized events for investigation purposes |
| Tenant Admin | View permitted tenant history; excluded from internal-only details by default |
| Application Developer | Excluded from sensitive production events by default |
| Audit Storage Operator | Manage infrastructure without reading plaintext business payloads |

**Separation of duties** reduces the risk that an actor making an unauthorized change can also erase its audit trail.

### 11.3. Audit Queries Must Not Cross Tenants

Do not build an API like:

~~~http
GET /v1/audit-events?tenantId=TENANT-OTHER HTTP/1.1
Authorization: Bearer <redacted>
~~~

that filters blindly on the query parameter. The server must verify the caller may read audits for the requested tenant, never treating query parameters as scope authority.

If **cross-tenant investigations** are needed, gate them behind dedicated permissions, approvals, purpose limits, and secondary auditing.

### 11.4. Indexes, Caches, and Exports Must Stay Isolated Too

Even when database queries are right, audit data can leak via:

- Cache keys missing tenant/security scope.
- Shared search indexes lacking document-level access controls.
- Overly long-lived or guessable signed export URLs.
- Unauthenticated download endpoints for generated reports.
- Background jobs emailing outputs to the wrong recipient.

Enforce isolation **from storage through export**, not only on the main HTTP GET.

## 12. Reading Audits Is Also a Sensitive Action

An audit store holds rich records about staff, customers, and admin actions. Therefore **reading audits** should leave its own trail.

Example:

~~~json
{
  "eventType":"AUDIT_REPORT_EXPORTED",
  "eventId":"AUD-3100",
  "actor":{"principalId":"SEC-ANALYST-8"},
  "scope":{
    "tenantId":"TENANT-81",
    "from":"2026-11-01T00:00:00Z",
    "to":"2026-11-27T23:59:59Z"
  },
  "reasonCode":"INCIDENT_INVESTIGATION",
  "caseId":"INC-204",
  "result":{"rowCount":812},
  "outcome":"completed"
}
~~~

Never copy exported rows into another audit event. What matters is recording **who accessed/exported which scope, under what justification, and with what result**.

When auditing audit reads:

- Avoid infinite recursion (“reading an audit event emits an audit event which gets read...”).
- Choose an appropriate recording scope and independent sink.
- Never allow audit viewers to edit or delete records of their own reads.
- Consider approval gates for bulk exports or break-glass access.

## 13. Integrity: Audits Must Resist Silent Alteration or Deletion

An investigative audit trail needs the ability to detect **missing, altered, injected, or reordered events**, within the system's committed guarantees.

### 13.1. Append-Only and Immutable Retention

Common controls:

- **Application-layer append-only:** producers can append new events only, never update old ones.
- **Object lock / WORM** or storage supporting immutable retention policies.
- Isolate the **audit account/project** from application accounts.
- Split write, read, ops, and delete privileges across **distinct roles**.
- Secure replicas/backups for disaster recovery.

**An append-only API does not make underlying storage immutable.** A database administrator can still alter rows unless storage-level and role-separation controls exist.

### 13.2. Hash Chains and Tamper-Evidence

A design might chain events:

~~~text
H0 = anchor
H1 = HASH(H0 || canonical(event1))
H2 = HASH(H1 || canonical(event2))
H3 = HASH(H2 || canonical(event3))
~~~

If `event2` is modified after anchoring, verifying `H2` and subsequent hashes detects tampering.

Understand the limits:

- If an attacker alters both logs **and all hashes lacking an external trust anchor**, the chain can be rewritten.
- Hash chains require **deterministic order and canonical serialization**; JSON whitespace or key reordering breaks hashes unless canonicalized.
- Consider **signing/HMACing checkpoints** or shipping anchors to an independent, separately privileged store.
- Multi-shard/partition systems need per-partition chains or Merkle trees.
- Hashing only **detects tampering**; it cannot restore deleted events.

### 13.3. Preventing Emitter Spoofing

If a collector lets any service post:

~~~json
{"eventType":"ADMIN_APPROVED","actorId":"CEO","outcome":"committed"}
~~~

a compromised service can forge audit events. Enforce:

- Workload authentication for event emitters.
- Authorization governing **which producers may emit which event types**.
- Deriving `sourcePrincipal` from the authenticated connection or trusted transport, not just payload fields.
- Schema validation, timestamps, event IDs, and quotas.
- Event or batch signing at trusted sources with proper key management where fitting.

**Evidence is only as strong as the trust boundary where it was created.** An event signed by a compromised service does not prove the business action was legitimate; it proves which service's credential emitted the record.

## 14. Writing Audits and Business Commits: Avoiding “Changed with No Evidence”

Architectural bug:

~~~text
1. Update refund status to approved in DB
2. Commit succeeds
3. Send audit event over network
4. Process crashes before step 3
~~~

Result: a sensitive state change persisted while **the audit event was lost**.

### 14.1. Transactional Outbox

When business state and the audit outbox sit in the **same database transaction**, both commit atomically:

~~~text
BEGIN TRANSACTION
  -- Check version, business rules, permissions within right boundary
  UPDATE refunds SET status='approved', version=18 WHERE id='REF-42' ...
  INSERT INTO audit_outbox(event_id, event_type, sanitized_payload, ...)
    VALUES('AUD-91', 'REFUND_APPROVAL_COMMITTED', <safe-fields>, ...)
COMMIT

Audit publisher:
  read unacknowledged audit_outbox rows
  send to collector
  mark sent or retry with backoff
~~~

Conditions:

- The transaction genuinely wraps **both state update and outbox insert**.
- Outbox payloads hold **allowlisted fields only**, never raw bodies.
- Publishers use retries and **stable event IDs**.
- Collectors/sinks deduplicate by event ID.
- Monitor queue lag, dead letters, and publish latency.

Outboxes curb “commit then drop event,” yet **do not provide exactly-once delivery on their own**. A publisher can send and crash before marking sent, resending on restart. Consumers must deduplicate.

### 14.2. Where Are Pre-Transaction Denials Logged?

A `403`-rejected request never enters a resource-mutation transaction. Route it to a separate security/audit path:

~~~text
Authentication / Authorization
   |
   +-- denied -> security audit collector (bounded, trusted)
   |
   +-- allowed -> transaction + audit outbox
~~~

Never pretend denied events share the same transactional durability as committed events. Document **durability levels and limits** per event class.

### 14.3. When the Audit Sink Is Unavailable, Execute or Reject?

No single “fail-open” or “fail-closed” policy fits every action:

| Action | Design Consideration |
| --- | --- |
| Granting admin roles, editing security policy, large refunds | May require durable evidence before/with commit; if unavailable, **refuse execution** |
| Reading public resources | No need to block every read if the audit collector blips |
| Denial floods during an attack | Use resource caps and aggregation so logging cannot become a DoS |
| Async jobs | Persist request and audit outbox durably; emit downstream events later |

Never claim audits **never lose events** if the app only fires best-effort network calls post-commit.

## 15. Idempotency, Retries, and Duplicate Audit Events

For an action like refund approval:

1. Client sends POST with `Idempotency-Key`.
2. Server commits approval and audit outbox.
3. Response drops on the network.
4. Client retries with the same key.

With proper idempotency, business logic does not approve twice. Audits must distinguish:

- **One commit event** for the actual state change.
- **Multiple request attempts** from client retries, if tracking attempts is required.
- **One operation ID** linking attempts sharing one intent.

Example:

~~~json
{
  "eventType":"REFUND_APPROVAL_COMMITTED",
  "eventId":"AUD-COMMIT-91",
  "operationId":"OP-991",
  "resourceId":"REF-42",
  "outcome":"committed"
}
~~~

A retry after commit can emit a separate event:

~~~json
{
  "eventType":"IDEMPOTENT_REQUEST_REPLAYED",
  "eventId":"AUD-REPLAY-92",
  "operationId":"OP-991",
  "requestId":"REQ-925",
  "outcome":"replayed_existing_result"
}
~~~

Never count both events as **two refunds** on dashboards. Define the **counting unit**: request attempt, business operation, state transition, or downstream settlement.

### 15.1. Deduplicating Audit Events by Key

| Case | Appropriate Key |
| --- | --- |
| Collector receives duplicate event from publisher retry | `eventId` |
| Multiple requests share one business intent | `operationId` or normalized idempotency key |
| Resource transitions across multiple versions | `resourceId + resourceVersion` per commit event model |
| Same actor legitimately calls multiple distinct times | Never dedup solely on actor/action |

In particular, never dedup solely on `resourceId`: one refund traverses multiple valid states, and audits must retain **every transition**.

## 16. Auditing Batches, Async Jobs, and Multi-System Workflows

For jobs exporting 10,000 profiles or updating 500 users' roles, an HTTP `202` says little about final side effects.

### 16.1. Multi-Level Event Recording

| Level | Suggested Event | Meaning |
| --- | --- | --- |
| **Request** | `BULK_ROLE_CHANGE_REQUESTED` | Caller submitted request |
| **Authorization** | `BULK_ROLE_CHANGE_ALLOWED/DENIED` | Policy allowed or blocked |
| **Job** | `BULK_ROLE_CHANGE_ACCEPTED` | Job persisted for processing |
| **Item** | `ROLE_GRANTED` / `ROLE_CHANGE_REJECTED` | Outcome per principal |
| **Summary** | `BULK_ROLE_CHANGE_COMPLETED_WITH_ERRORS` | Overall status once outcomes are known |
| **Reconciliation** | `BULK_ROLE_CHANGE_RECONCILED` | Uncertain outcomes verified |

If per-item results are massive, store **structured outcome rows** and an aggregate audit event pointing to a protected immutable artifact. Ensure **individual sensitive items remain queryable** within the committed retention window.

### 16.2. Auditing Does Not Solve Distributed Transactions

Example:

~~~text
Order DB: refund approved
Payment provider: timed out, unclear whether refunded
Notification service: email sent
~~~

Never emit `REFUND_COMPLETED` pretending every system converged merely because the workflow started. Record **outcome scope** and reconciling events:

- `REFUND_APPROVAL_COMMITTED`.
- `REFUND_SETTLEMENT_PENDING_RECONCILIATION`.
- `REFUND_SETTLEMENT_CONFIRMED` or `REFUND_SETTLEMENT_FAILED` after verification.

When **compensation** runs, log reason, linked operation, and compensating outcome—never edit or erase past events to make the system look error-free.

## 17. Protecting Audit Storage, Queries, and Exports

### 17.1. Defense Layers

| Layer | Requirement |
| --- | --- |
| **Transport** | TLS, service authentication, clear trust boundaries |
| **Ingestion** | Schema validation, producer authorization, size/rate caps |
| **Storage** | Encryption at rest, minimal IAM, retention and backup policies |
| **Integrity** | Append-only/immutable retention and tamper-evidence as needed |
| **Index/search** | Tenant/resource filtering, masking, query limits |
| **Export** | Dedicated permissions, reason codes, short TTL, file protection, export auditing |
| **Operations** | Separation of duties, admin access monitoring, controls on destructive ops |

### 17.2. Encryption Does Not Replace Access Control

Encryption at rest protects data if physical storage is compromised. Yet an app account authorized to read the entire audit index can still extract everything via valid APIs. Enforce **IAM, per-tenant authorization, field-level controls, and usage monitoring**.

Manage encryption keys with KMS/HSM or equivalent. Never store keys alongside ciphertext without protection boundaries.

### 17.3. Audit Queries May Expose a Dedicated API

~~~http
GET /v1/audit-events?resourceType=refund&resourceId=REF-42&limit=50 HTTP/1.1
Host: audit.example.com
Authorization: Bearer <redacted>
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items":[
    {
      "eventId":"AUD-91",
      "eventType":"REFUND_APPROVAL_COMMITTED",
      "occurredAt":"2026-11-27T09:14:23Z",
      "actorId":"USER-71",
      "resourceId":"REF-42",
      "outcome":"committed"
    }
  ],
  "page":{
    "nextCursor":null
  }
}
~~~

In a multi-tenant system, verify the caller may view `REF-42` and that event class. `Cache-Control: no-store` curbs standard HTTP caching yet **does not replace** protecting logs, exports, and client-side storage.

### 17.4. Audit Pagination and Event Ordering

Audits are time-series streams where many events share timestamps. APIs need **deterministic ordering** such as `occurredAt DESC, eventId DESC` or per-partition sequence numbers, never sorting only on colliding timestamps.

When investigating live streams while new events arrive, offset paging duplicates or skips rows. Use **cursor/keyset**, snapshots, or bounded time windows depending on requirements. Distinguish:

- `occurredAt`: producer timestamp.
- `recordedAt`: collector persistence timestamp.
- **Ordering/sequence:** the exact scope where ordering is guaranteed.

Never claim exact global ordering across all distributed services merely because clocks are synced; clock skew, network delays, and retries still happen.

## 18. Retention, Privacy, and Disposal of Audit Data

Never default to “keep audit logs forever.” Infinite retention increases leak impact, storage cost, protection burden, and conflict with personal data rules.

### 18.1. Purpose-Based Retention Classification

A policy might classify:

| Data Category | Purpose | Management |
| --- | --- | --- |
| Security login attempts | Attack detection, investigation | Moderate retention; aggregate/trim where fitting |
| Admin permission decisions | Privilege-change auditing | Longer traceability per risk/policy |
| Financial transactions | Reconciliation and auditing | Per applicable business/legal obligations |
| Debug traces | Technical diagnosis | Usually shorter, aggressive PII filtering |
| Audit export records | Monitoring audit-data access | Capped and governed separately |

Avoid inventing hard-coded periods without actual requirements. Retention anchors must be set by data owners, security, compliance, and relevant contractual obligations.

### 18.2. Immutability and Data Deletion Must Be Designed Together

A WORM store cannot delete individual rows arbitrarily before retention expires, while some personal data may face erasure/minimization requests.

Design options:

- **Omit raw PII upfront**, minimizing future conflicts.
- Store pseudonymous IDs while keeping sensitive lookup tables in a store with separate access and retention.
- Separate required evidentiary fields from erasable/redactable fields.
- Define expiration, legal holds, disposal, and auditing of disposal actions per policy.
- Consider **crypto-shredding** in partitioned-encryption architectures, while assessing copies, indexes, backups, and recovery; destroying keys does not magically erase plaintext copies elsewhere.

Never promise both “events are strictly immutable forever” and “all user data deletes immediately everywhere” if the architecture cannot honor both.

### 18.3. How Are Erroneous Audit Events Corrected?

If a bug emits an inaccurate event, never **silently alter the original record**. Emit a **correction / superseding event**:

~~~json
{
  "eventType":"AUDIT_RECORD_CORRECTED",
  "eventId":"AUD-901",
  "correctsEventId":"AUD-91",
  "correctionCode":"MISCLASSIFIED_OUTCOME",
  "authorizedBy":"AUDIT-ADMIN-7",
  "occurredAt":"2026-11-27T12:00:00Z"
}
~~~

Corrections need dedicated permissions and rationale. Also account for **lawful privacy-deletion rules** where applicable; “append-only” cannot override mandatory data-governance policies.

## 19. Reliability and Performance of Audit Write Paths

### 19.1. Why Audit Pipelines Can Bottleneck APIs

If every request waits on a synchronous network call to an audit collector:

- API latency increases.
- Slow collectors tie up worker/API connections.
- Collector outages intentionally block sensitive actions.
- Attack traffic triggers huge spikes in denial events.

Classify events by requirement:

- Which events **must persist durably with the commit**.
- Which events can **queue/publish asynchronously** after durable persistence.
- Which events can be aggregated or rate-limited during request floods.

### 19.2. Backpressure and Dropped Events

A bounded collector queue needs a full-queue policy:

| Strategy | Trade-off | Suitable When |
| --- | --- | --- |
| **Reject sensitive action** | Preserves evidence requirement; lowers availability | Policy mandates durable audit |
| **Write to durable outbox** | Decouples publishing; needs disk quota and recovery workers | Transactions and manageable storage exist |
| **Buffer in memory** | Fast, yet loses events on process crash | Only when event loss is acceptable |
| **Drop / sample** | Loses individual records | Low-value telemetry only; never arbitrarily for auditable actions |
| **Aggregate denial floods** | Absorbs attack spikes | Preserves security signals with defined aggregation rules |

Never claim **“zero audit events ever lost”** while buffering in RAM and dropping on overflow with no recovery mechanism.

### 19.3. SLOs and Metrics to Track

- Percentage of sensitive actions producing matching audit events.
- Count and oldest age of unpublished outbox events.
- Lag between `occurredAt` and `recordedAt`.
- Rejected events due to schema violations or unauthorized emitters.
- Deduplicated event counts.
- Integrity check errors and discrepancies between event counts and business outcomes.
- Unusual audit-read or export rates.
- Events rejected for redaction rules or canary secrets caught in testing.

Keep `actorId`, emails, and raw tokens out of **unbounded-cardinality metric labels**. Those belong in access-controlled, TTL-bound logs—not open monitoring labels.

## 20. Case Study: Refund Approval with Separation of Duties

### 20.1. Business Requirements

An enterprise requires:

- Support staff may create **refund requests**.
- Finance managers may **approve** them.
- The creator cannot self-approve their own request (*four-eyes principle*).
- Actual refunds settle via an external payment provider.
- Investigators can trace approvals, network errors, and unauthorized attempts.
- Audits store no tokens, card info, or private notes.

### 20.2. Separating Operations and Events

~~~text
POST /v1/refund-requests
  -> create request, audit REFUND_REQUEST_CREATED

POST /v1/refund-requests/{id}/approvals
  -> verify permission and approver != creator
  -> commit approval + audit outbox
  -> audit REFUND_APPROVAL_COMMITTED

POST /v1/refund-operations
  -> send idempotent call to payment provider
  -> audit REFUND_SETTLEMENT_REQUESTED

Provider callback or reconciliation
  -> audit REFUND_SETTLEMENT_CONFIRMED / FAILED / UNKNOWN
~~~

Each event code marks **a distinct milestone**. Never reuse one `success` status for both internal approval and external settlement.

### 20.3. Illustrative Authorization Check

~~~text
principal = trustedAuthContext.principalId
refund = loadRefundWithinAuthorizedTenant(request.refundId)

requirePermission(principal, "refund.approve", refund)
require(principal != refund.createdBy)
require(refund.status == "pending_approval")
requireValidRequestVersion(request.ifMatch, refund.version)

transaction:
    refund.status = "approved"
    refund.approvedBy = principal
    refund.version += 1
    appendOutbox(sanitizedApprovalAuditEvent)
commit
~~~

This pseudocode conveys intent. Real code must coordinate **concurrency** via transactions/conditional updates so two approvers cannot approve from a stale version simultaneously.

### 20.4. Corresponding HTTP Response and Audit Event

~~~http
POST /v1/refund-requests/REF-42/approvals HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
If-Match: "refund-v17"
Idempotency-Key: approve-REF-42-A1

{"decision":"approve","reasonCode":"CUSTOMER_DISPUTE_RESOLVED"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "refund-v18"

{"id":"REF-42","status":"approved"}
~~~

Audit:

~~~json
{
  "eventType":"REFUND_APPROVAL_COMMITTED",
  "actor":{"principalId":"MANAGER-71","type":"human"},
  "tenantId":"TENANT-81",
  "resource":{"type":"refund","id":"REF-42"},
  "action":"refund.approve",
  "authorization":{
    "decision":"allow",
    "policyVersion":"v7"
  },
  "effect":{
    "previousStatus":"pending_approval",
    "newStatus":"approved",
    "previousVersion":17,
    "newVersion":18
  },
  "outcome":"committed",
  "reasonCode":"CUSTOMER_DISPUTE_RESOLVED",
  "correlation":{"operationId":"OP-991","requestId":"REQ-923"}
}
~~~

No `Authorization` header or card numbers are needed in the approval evidence.

### 20.5. Denied Self-Approval Case

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/approval-not-permitted",
  "title":"Approval is not permitted",
  "status":403
}
~~~

Audit records a **blocked attempt**:

~~~json
{
  "eventType":"REFUND_APPROVAL_REJECTED",
  "actor":{"principalId":"USER-52"},
  "resource":{"type":"refund","id":"REF-42"},
  "authorization":{"decision":"deny","reasonCode":"SELF_APPROVAL_FORBIDDEN"},
  "outcome":"rejected_before_execution"
}
~~~

Never record `approved` on the resource, and clients must never assume “HTTP request reached server” means approval succeeded.

### 20.6. Settlement Timeout Case

After approval commits, the payment provider may time out. Audit records:

~~~json
{
  "eventType":"REFUND_SETTLEMENT_PENDING_RECONCILIATION",
  "resource":{"type":"refund","id":"REF-42"},
  "operationId":"PAY-OP-91",
  "outcome":"unknown",
  "reasonCode":"DOWNSTREAM_RESPONSE_MISSING"
}
~~~

After reconciliation, the server emits the final outcome event. **Never overwrite an `unknown` event into `success`**; preserve the timeline and append the newly verified milestone.

## 21. Second Example: Auditing Permission and Secret Changes

### 21.1. Changing Admin Role

API call:

~~~http
PUT /v1/tenants/TENANT-81/users/USER-91/role-bindings/admin HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json

{"enabled":true,"justificationCode":"INCIDENT_RESPONSE"}
~~~

Minimum useful audit:

~~~json
{
  "eventType":"ROLE_BINDING_GRANTED",
  "tenantId":"TENANT-81",
  "actor":{"principalId":"ADMIN-71"},
  "target":{"principalId":"USER-91"},
  "role":"admin",
  "action":"role.grant",
  "reasonCode":"INCIDENT_RESPONSE",
  "policyVersion":"v12",
  "outcome":"committed",
  "operationId":"ROLE-OP-92"
}
~~~

`actor` and `target` must remain **distinct concepts**. Logging only `USER-91` without clarifying who received the role vs. who granted it leaves insufficient evidence.

### 21.2. Issuing/Revoking API Keys

Audit record:

~~~json
{
  "eventType":"API_KEY_REVOKED",
  "actor":{"principalId":"SECURITY-ADMIN-7"},
  "credentialId":"CRED-91",
  "ownerService":"orders-production",
  "scope":["payments:create"],
  "reasonCode":"SUSPECTED_COMPROMISE",
  "outcome":"committed",
  "operationId":"KEY-OP-91"
}
~~~

**Never record the API key value** or store Base64-encoded secrets “for verification.” Distinguish `CREDENTIAL_REVOKED_IN_CONTROL_PLANE` from `CREDENTIAL_REVOCATION_EFFECTIVE_IN_ALL_VERIFIERS` when propagation takes time.

### 21.3. Break-Glass and Emergency Access

If emergency access can bypass standard workflows:

- Require a **reason / case ID** and bounded expiration.
- Enforce strong authentication per policy.
- Audit **grant, usage, and revocation**.
- Notify supervisors or require post-incident review.
- Never allow the emergency actor to delete their own evidence.

Never normalize break-glass access as a routine shortcut around missing permissions.

## 22. What Should API Docs and Audit Schemas Publish?

OpenAPI for business endpoints should document:

- Required **scopes/roles**.
- Resource conditions such as pre-approval status and tenant isolation.
- Appropriate HTTP outcomes: `200`/`201`/`202`/`204`/`401`/`403`/`409`/`412`/`422`.
- `Idempotency-Key` or `If-Match` where supported.
- Operation resources/statuses for async workflows.
- Correlation ID fields returned or accepted per internal convention.

Public APIs usually **do not expose internal audit pipelines**. If offering an Audit API to tenants/admins, publish schemas, viewing rights, and distinctions among business, attempt, and correction events.

### 22.1. Concise JSON Schema for an Audit Event

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "occurredAt",
    "actor",
    "action",
    "outcome"
  ],
  "properties": {
    "eventId": {"type":"string","minLength":1},
    "eventType": {"type":"string","minLength":1},
    "occurredAt": {"type":"string","format":"date-time"},
    "actor": {
      "type":"object",
      "required":["principalId"],
      "properties":{
        "principalId":{"type":"string","minLength":1}
      },
      "additionalProperties":false
    },
    "tenantId":{"type":"string"},
    "action":{"type":"string","minLength":1},
    "outcome":{
      "type":"string",
      "enum":[
        "committed",
        "rejected_before_execution",
        "pending",
        "unknown",
        "failed"
      ]
    },
    "operationId":{"type":"string"}
  },
  "additionalProperties":false
}
~~~

This is a **simplified schema illustrating allowlisting**, omitting fields from the larger example. In JSON Schema, `format: date-time` acts as an annotation or validation depending on validator config and dialect; verify your actual toolchain. If extending the `outcome` enum, define compatibility policies before emitting new values rather than assuming consumers handle unknown values.

### 22.2. Per-Event-Type Schemas

Instead of an arbitrary `details` object:

~~~json
{"eventType":"WHATEVER","details":{"anything":"anything"}}
~~~

define typed schemas:

- `REFUND_APPROVAL_COMMITTED` requires `refundId`, actor, decision, version, and operation.
- `ROLE_BINDING_GRANTED` requires target principal, role, scope, and approval source.
- `SERVICE_CREDENTIAL_ISSUED` requires credential ID, owner, and scope—forbidding secrets.
- `PERSONAL_DATA_EXPORTED` requires actor, purpose, scope, and artifact ID—not the exported data itself.

As schemas evolve, use `eventSchemaVersion`, backward-reading compatibility, and migration plans. Audits live long; schema changes can affect **investigations years later**, not just live consumers.

## 23. Threat Model for Audit Pipelines

| Threat | How It Happens | Required Control |
| --- | --- | --- |
| **Secret leakage** | Logging raw headers/bodies | Allowlists, source-level redaction, canary tests |
| **PII overcollection** | Writing full profiles into events | Data minimization, schemas, field classification |
| **Cross-tenant leakage** | Audit queries filtering by arbitrary tenant param | Per-request/export tenant authorization |
| **Log injection** | User injects newlines/JSON into notes breaking logs | Structured encoding, input limits/escaping |
| **Event forgery** | Compromised producer emits fake admin event | Producer auth, trusted context, event-type permissions |
| **Tampering** | DB admin alters/deletes events | WORM/append-only, separation of duties, integrity anchors |
| **Event loss** | Business commits, process crashes before publish | Transactional outbox and lag monitoring |
| **Duplicate events** | Publisher retries after lost ACK | Stable event IDs, collector deduplication |
| **False success** | Logs “completed” when provider timed out | Unknown/pending outcomes and reconciliation |
| **Audit flood / DoS** | Attack triggers millions of denied events | Rate limits, bounded durable queues, rule-based aggregation |
| **Unauthorized export** | Analyst downloads full sensitive logs | Narrow access, reason/case tracking, export auditing |
| **Backup leakage** | Audit backups outlive retention/policy | Encryption, retention, restore and purge controls |
| **Inaccurate time/order** | Clock skew, delayed events | `occurredAt`/`recordedAt`, sequences, bounded ordering claims |

Audit designs must weigh **both under-recording** and **over-recording**. Never solve missing evidence by dumping every payload into audits.

## 24. Testing Auditing and Privacy

### 24.1. Test Matrix

| Scenario | What Must Be Proven |
| --- | --- |
| Authorized refund approval | Audit captures actor/resource/action/policy and accurate commit |
| User lacks approve permission | State unchanged; matching deny event recorded |
| Caller tampers tenant ID in URL | Authz blocks; audit never trusts unverified tenant |
| Creator attempts self-approval | Blocked by separation of duties; attempt recorded |
| Request carries Bearer token | Token absent from events, logs, traces, and responses |
| Body holds notes with email/PII | Audit does not copy raw notes unnecessarily |
| API key issuance | Audit logs credential ID/scope; omits secret value |
| Async key revocation | Audit separates requested, committed, and effective |
| DB commits, publisher crashes | Outbox retains event for recovery publish |
| Publisher resends after retry | Collector deduplicates by event ID without dropping valid attempts |
| Client retries idempotent POST | Only one business commit; audit reflects request attempts cleanly |
| Provider times out post-commit | Audit never claims settlement succeeded |
| Audit storage unavailable | Actions needing durable audit follow published fail policy |
| Tenant A analyst queries Tenant B | Blocked; zero metadata leaked |
| Analyst exports large report | Authorized, justified, and logged with export event |
| Unauthorized edit/delete of old event | Blocked or detected via integrity verification |
| Audit snapshots/backups | Honor retention, encryption, and access policies |
| Surge in denied events | No unbounded exhaustion; mandatory events not silently dropped |
| Event contains newline/JSON control chars | Structured logs cannot be forged into fake events |
| New event schema version | Legacy readers follow compatibility policy |
| Audit correction | Original trail preserved alongside correction and accountable actor |

### 24.2. Testing Against Secret Leaks with Fake Canaries

In **test environments**, generate fake canary strings:

~~~text
TEST_ONLY_FAKE_BEARER_TOKEN_ABC123
TEST_ONLY_FAKE_API_KEY_XYZ789
~~~

Pass test strings through fields **at risk of being logged**, then scan permitted test outputs across:

- Application logs.
- Gateway logs.
- Audit collectors.
- Trace tags and exception/error outputs.
- Exported audit reports.

**Expected:** canary strings appear nowhere in stored or exported outputs. Even so, canary tests **do not prove absolute protection** for all future secrets; keep pairing them with allowlists, schema reviews, and ingestion controls.

### 24.3. Checking Event Completeness Across Commit States

Test example:

~~~text
given refund REF-42 at version 17, status pending_approval
and actor MANAGER-71 has refund.approve

when approve request commits version 18
and audit publisher crashes before acknowledgment

then:
    refund.status == approved
    exactly one logical COMMITTED event exists by eventId/operationId
    outbox event is eventually published after recovery
    no raw credential or private customer note appears in event
~~~

This is **acceptance criteria pseudocode**. “Exactly one logical event” does not mean single-delivery networking: transports may deliver duplicates, so sinks must deduplicate.

## 25. Scenario Exercises with Solutions

### Exercise 1 — Logging Full Requests Looks Convenient

A developer proposes logging `request.headers` and `request.body` to audits for every refund. Why is this dangerous, and what is the alternative?

**Hint:** Headers/bodies hold bearer tokens, payment details, and PII. Use an allowlisted event schema with trusted actor, action, refund ID, outcome, policy version, reason code, and operation/request IDs—never copying raw payloads.

### Exercise 2 — Does HTTP Success Mean Refunded?

An API returns `202` after accepting a refund command. Can the audit log `REFUND_SETTLED`?

**Hint:** No; `202` only means accepted. Log an accepted/queued event, track the operation, and emit settlement confirmed only upon verified settlement.

### Exercise 3 — Actor vs. Executor

Employee A clicks approve; a workflow executes under service account B. Is logging only B sufficient?

**Hint:** No. Audits must distinguish initiating actor, authenticated principal/delegation, and executing service to trace accountability and trust boundaries accurately.

### Exercise 4 — Spoofed Tenant ID

A request sends `tenantId=TENANT-B` in the body while its token belongs to TENANT-A. Should TENANT-B partition the audit log?

**Hint:** No. Verify tenant via security context, resource links, and authorization. Body/URL inputs may be recorded separately as **requested/untrusted** for forensics, never as granted scope.

### Exercise 5 — Commit Then Crash

An app updates admin roles and then fires an HTTP audit call; the process crashes right after commit. How should the design change?

**Hint:** When sharing a transactional store, persist the permission change and sanitized audit outbox atomically; publishers retry and collectors deduplicate. In other architectures, use an equivalent guarantee and document bounds.

### Exercise 6 — Is a Hash Chain Tamper-Proof?

A system stores events in a hash chain, yet a database admin can rewrite every hash and event. Can it claim absolute tamper-resistance?

**Hint:** No. You need external trust anchors/signatures, role separation, and immutable storage; hash chains detect tampering only when trust anchors and verification workflows are sound.

### Exercise 7 — Is Logging Hashed Emails Anonymous?

Audits replace emails with `SHA256(email)` and claim no personal data remains. What is wrong?

**Hint:** Emails are dictionary-guessable, and hashes remain linkable/identifiable. Pseudonymization is not anonymization; minimize data, use internal IDs, and protect any mappings.

### Exercise 8 — Revoking an API Key

An admin revokes a client secret and audits `CREDENTIAL_REVOKED`. Are previously issued JWT access tokens guaranteed invalid immediately?

**Hint:** No. Access-token validity depends on resource servers, TTLs, denylists/introspection, and caches. Audits should record the actual effective revocation scope.

### Exercise 9 — Audit Query Skips Tenant Check

An analyst authorized only for TENANT-A changes a query param to TENANT-B and retrieves events. Which layer failed?

**Hint:** Object/tenant-level authorization on the Audit API and search/export pipeline. Checking token presence is not enough; verify permissions on every queried scope.

### Exercise 10 — Retrying the Same Operation

A client sends an approval POST with an idempotency key, drops the response, and retries. There are two request attempts yet one commit. How many approvals should audit reports count?

**Hint:** One **business commit** and optionally two **request attempts** if contracted. Separate them by operation/event ID so business metrics are never double-counted.

### Exercise 11 — Deletion vs. WORM

An organization stores full customer addresses in WORM audits “forever,” then realizes privacy policies require reducing/erasing personal data. How do you prevent this by design?

**Hint:** Avoid collecting raw addresses unnecessarily, separate sensitive data from evidence, set sensible retention, tighten access, and design deletion/privacy workflows around applicable obligations.

### Exercise 12 — Audit Collector Outage

An admin-granting API requires durable audits, yet the collector is down. Should it grant permissions anyway and hope to log later?

**Hint:** Not if policy forbids committing without durable evidence. Persist to a durable transactional outbox or reject the action per defined fail policy.

## 26. Checklist for Designing Secure Auditing in Integration APIs

- [ ] **Sensitive auditable actions** cataloged based on risk and investigation needs.
- [ ] **Access logs, application logs, traces, security events, and audit trails** clearly separated.
- [ ] Audit events use structured schemas and stable **eventType/action/outcome** codes, not arbitrary prose.
- [ ] Events capture **verified actors**, executors/delegation where relevant, and never trust body-supplied actor IDs.
- [ ] **Tenant and resource ownership** verified before recording authorized scope.
- [ ] **Allow/deny decisions**, policy/version, and safe reason codes logged without exposing unauthorized info.
- [ ] Stages distinguished: **request received, authorized, accepted, committed, downstream confirmed, failed, unknown**.
- [ ] Never log **`Authorization` headers, bearer tokens, API keys, refresh tokens, passwords, private keys, OTPs, or cookies**.
- [ ] Never log full requests/responses or PII by default; enforce **field allowlists and data minimization**.
- [ ] Separately retained sensitive data uses proper **encryption, authorization, and retention**.
- [ ] Credentials traced via **verified credential/key IDs**, never raw secrets.
- [ ] Audit pipeline enforces **producer auth**, schema validation, size limits, and log-injection protection.
- [ ] **Append, read, export, admin, and delete** roles separated with separation of duties.
- [ ] Protections against tampering and **tamper-evidence** verification implemented without claiming bare hashes equal immutability.
- [ ] Critical business updates and sanitized audit outboxes commit **atomically where architecture supports it**.
- [ ] Publishers/collectors enforce **event IDs, retries, deduplication, backlog metrics**, and lost-ACK handling.
- [ ] **Attempts vs. business commits** distinguished when clients retry with idempotency keys.
- [ ] Uncertain downstream outcomes record **unknown/pending reconciliation** instead of inventing success/failure.
- [ ] Audit APIs enforce **tenant isolation**, pagination, field filtering, read/export authz, and audit-read auditing.
- [ ] **Retention, backups, legal holds, and deletion/correction policies** aligned with security and privacy.
- [ ] Failure behavior when audit sink degrades is published: **durable outbox, block, or degraded mode** by risk.
- [ ] Tests cover secret canaries, PII leaks, denied actions, replays, crash-after-commit, and event tampering.
- [ ] Metrics track **event lag, missing events, duplicates, schema rejections, and unusual audit access**.
- [ ] OpenAPI/contract docs explain permissions, outcomes, correlation IDs, and event versions for consumers.

---

**Summary:** Auditing sensitive actions must answer **who requested it, who was authorized, which resource was affected, under which policy, and what actually happened**. Trustworthy evidence comes from **trusted identities, structured schemas, stage-specific outcomes, durable recording, and tamper resistance**—never from dumping entire requests into logs. To protect privacy and secrets, **minimize collection, omit unneeded credentials and PII, enforce tenant-scoped access, govern retention, and audit audit-log readers too**. In integration APIs with retries, async workflows, and downstream dependencies, audits must always separate **intent, local commit, confirmed side effects, and uncertain outcomes** so they empower investigations without introducing new security risks.
