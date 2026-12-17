# Designing Defense-in-Depth Layers

**Defense in depth** is the practice of designing multiple protective controls across different boundaries and layers so that a single mistake, bypass path, or compromised component **does not automatically hand over all system assets to an adversary**. Each defensive layer requires a clear role, verifiable independence, and plans to detect, contain, and recover when a layer fails. Stacking multiple security tools on a diagram **is insufficient** if they all trust the same bad input, share one overly broad credential, or can all be turned off by a single configuration.

The lesson **"Designing Defense-in-Depth Layers"** belongs to the **Comprehensive Hands-On Lab** chapter of the **Secure Design Principles** module. Learners practice building protections for a multi-tenant invoicing SaaS, combining **least privilege, secure defaults, fail-secure error handling, trust boundary identification, attack-surface reduction, and pre-implementation architectural review**.

> **Final deliverable:** more than a diagram with a WAF, API Gateway, and database. You must prove: **which assets are protected, by which layers, against which attack paths, what happens when a layer fails, which tests verify it, and who responds when a violation is detected**.

**Scope:** this is an architectural lab using illustrative configurations, synthetic data, and pseudocode for learning. Examples are not complete production manifests or code. Fault injection, unauthorized-privilege tests, and data probes must run only in authorized environments with synthetic accounts, tenants, and secrets.

## Learning Objectives

Upon finishing this lesson, you will be able to:

1. Create a **data-flow diagram (DFD)**, trust boundaries, and asset inventory for a multi-tenant API.
2. Write testable security invariants covering identity, tenants, authorization, data, secrets, audits, and failure states.
3. Propose defensive layers spanning edge, workloads, domain logic, database, object storage, queues, control plane, and recovery.
4. Distinguish **primary control, independent backstop, detection, and recovery**; recognize common-mode failure points across layers.
5. Apply least privilege, secure defaults, fail-safe semantics, and bounded resource consumption.
6. Design enforcement patterns across API/domain, data plane, IAM, and infrastructure without trusting client-declared claims.
7. Write positive, negative, cross-tenant, fault-injection, and rollback tests verified against authoritative oracles.
8. Assess residual vulnerabilities, assign owners, write an ADR, and make Go/No-Go decisions grounded in a security floor.

## 1. Lab Context: InvoiceShield

Suppose your team is responsible for designing a security upgrade for **InvoiceShield**, a multi-tenant SaaS managing invoices, attachments, and report exports for businesses.

Core features:

- Users sign in and view invoices belonging to authorized tenants.
- Accountants update invoices according to state and business permissions.
- Users upload external attachments to store in the system.
- Authorized users create CSV/PDF export jobs processed asynchronously by workers.
- Certain workflows integrate with a payment provider and email service.
- Admins manage roles, share grants, retention, and settings within allowed scopes.

### 1.1. Assets to Protect

| Asset | Examples | Consequences if compromised |
|---|---|---|
| Identity/session | User access tokens, sessions, MFA | Impersonation or account takeover |
| Authorization | Roles, tenant memberships, share grants, PDP policies | Unauthorized reads or mutations |
| Business data | Invoices, vendors, bank numbers, payment states | Data leaks, fraud, integrity loss |
| Attachments | Contracts, voucher scans, PDFs | Malware, data leaks, unauthorized access |
| Export artifacts | Aggregated CSV/PDF files | Bulk leakage or overly broad download links |
| Secrets/credentials | DB sessions, provider API keys, signing keys | Lateral access, forged transactions |
| Workload/control plane | Service accounts, deploys, configs, IAM | Privilege expansion and disabling defenses |
| Audit evidence | Who read, modified, exported, granted rights | Inability to investigate or detect abuse |
| Availability/recovery | Queues, backups, capacity, failovers | Outages, data loss, unsafe rollbacks |

### 1.2. Roles and Synthetic Fixtures

| Principal | Tenant | Role | Valid permissions |
|---|---|---|---|
| `alice` | `alpha` | invoice-viewer | Read granted alpha invoices |
| `bob` | `alpha` | invoice-editor | Edit alpha invoices in valid states |
| `eve` | `beta` | invoice-viewer | Read granted beta invoices |
| `ops-admin` | platform | privileged operations | Approved and audited actions; cannot read all content by default |
| `export-worker` | workload | service identity | Process verified jobs; cannot pick tenants freely |
| `upload-scanner` | workload | scanner identity | Read quarantine zone; lacks payment keys |

Create two test invoices: `inv-alpha-001` carrying marker `ALPHA_PRIVATE_TEST` and `inv-beta-001` carrying marker `BETA_PRIVATE_TEST`. Markers are **synthetic strings** containing no real customer data or credentials.

### 1.3. Product-Level Success Criteria

Legitimate requests work normally; alpha users cannot reach beta assets; unscanned files never become public; workers cannot fetch unrelated secrets; dependency outages never cause authorization to fail open; sensitive operations leave reconcilable evidence; and recovery paths never resurrect revoked permissions or keys.

## 2. Diagramming the Architecture and Trust Boundaries

Target diagram:

```mermaid
flowchart TD
    U["User / API client"] --> EDGE["TLS Edge + Gateway + Rate Limits"]
    EDGE --> API["Invoice API: Authn + Schema Guards"]
    API --> PEP["Domain PEP: Action + Resource + State"]
    PEP --> PDP["Policy / Identity / Ownership"]
    PEP --> DB[("Database: Tenant Scope + RLS")]
    PEP --> OUT[("Business Transaction + Audit Outbox")]
    API --> UP["Upload API: Quarantine"]
    UP --> QSTORE[("Private Quarantine")]
    QSTORE --> SCAN["Scanner with Isolated Identity"]
    SCAN --> CLEAN[("Approved Private Objects")]
    OUT --> Q["Authenticated Broker"]
    Q --> WORKER["Scoped Export Worker"]
    WORKER --> DB
    WORKER --> ART[("Private Export Artifacts")]
    API --> DL["Authorized Download Gateway"]
    DL --> ART
    WORKER --> SM["Secret Manager / Identity Federation"]
    PEP --> AUD[("Protected Audit Plane")]
    OUT --> AUD
    WORKER --> AUD
    CTRL["Protected Deploy + IAM Control Plane"] --> API
    CTRL --> WORKER
    CTRL --> SCAN
    DB --> BAK[("Encrypted Backup + Recovery")]
```

Communication from one workload to another must pass through **separate identity and authorization**, never implicitly trusted simply for sharing a VPC or cluster. In practice, the audit outbox requires a publisher/consumer mechanism, and many actions are asynchronous; the diagram simplifies some steps to keep focus.

### 2.1. Marking Trust Boundaries

| Boundary | From → to | Inputs not to trust by default | Mandatory controls |
|---|---|---|---|
| **B1: Internet → Edge** | Browser/mobile/partner → Gateway | Headers, URLs, tokens, bodies, files | TLS, canonical routing, payload/rate limits, boundary auth |
| **B2: Edge → Domain** | Gateway/API → business service | Unverified user/tenant claims, resource IDs | Authoritative AuthN, PEP, per-resource policy |
| **B3: Domain → DB** | Service → business tables | Tenant context, SQL, stale versions | Scoped queries, RLS/backstop, constraints, transactions |
| **B4: Upload → Scanner** | Caller file → inspection runtime | MIME, filename, file contents | Quarantine, parser isolation, size/format checks |
| **B5: Queue → Worker** | Event/job → consumer | Producer, tenant, actor, ID, retries | Broker AuthN, job authority, lease/TTL, reauthorization |
| **B6: Worker → Storage** | Workload → private/export files | Object key, ACLs, URLs | Scoped workload IAM, object policy, protected publication |
| **B7: Workload → Secrets** | Service → secret manager/STS | Workload assertion, requested secret | Issuer/audience verification, per-resource permissions |
| **B8: Control/Audit** | Operator/pipeline → configs, evidence | Deploy manifests, IAM edits, log payloads | Separation of duties, approvals, policy-as-code, tamper-evident evidence |
| **B9: Recovery** | Backup/DR → live system | Stale schemas and security state | Integrity, freshness, revocation preservation, restore tests |

### 2.2. Do Not Just Draw "Arrows Through a WAF"

For every arrow, document:

1. Which principal sends and which receives?
2. Which resource and action?
3. Which data can the caller tamper with?
4. Where is the Policy Enforcement Point (**PEP**)?
5. What is the source of truth (*authority*)?
6. If the dependency fails to respond, how is it handled?
7. Are there shortcuts (legacy APIs, RPCs, queue replays, direct storage)?
8. Which layer acts as a **genuinely independent second control** if the first fails?

## 3. Threat Modeling: Start from Attack Paths, Not Product Names

The design team selects hypothetical attack paths directly impacting assets, rather than listing "WAF, antivirus, encryption."

### 3.1. Eight Sample Attack Paths

| ID | Attack path | Target impact | Layers that must respond |
|---|---|---|---|
| **T1** | Alice guesses beta invoice ID | BOLA / cross-tenant disclosure | AuthN → domain authz → tenant DB policy |
| **T2** | Update request bypasses guard via v1 alias | Unauthorized state change | Router review → domain PEP → conditional DB update |
| **T3** | Uploaded file exploits vulnerable parser | RCE, secret theft, lateral movement | Size/type → quarantine → isolated scanner → workload IAM/egress |
| **T4** | Forged queue message or replayed old job | Unauthorized export, duplicate effects | Producer AuthN → job DB → lease/TTL → domain guard/idempotency |
| **T5** | Compromised worker requests payment secret | Credential theft / privilege escalation | Workload identity → secret policy → network/operation scope |
| **T6** | PDP times out and code falls back to Permit | Authorization bypass | Fail-safe default → domain PEP → resource DB backstop |
| **T7** | Export link leaks via logs or CDN | Bulk data leak | Private object → scoped capability/TTL → response/log filtering |
| **T8** | Compromised admin/CI alters policy or audit sink | Disable protections, erase traces | Control-plane IAM → approval → policy verification → audit/recovery |

### 3.2. Review via STRIDE Without Relying on Labels Alone

| Category | Questions for InvoiceShield |
|---|---|
| **Spoofing** | Can users, workloads, or producers self-assert principals/tenants? |
| **Tampering** | Can requests, events, data, or audits be altered before/outside guards? |
| **Repudiation** | Can a committed privilege change or export lack actor/outcome evidence? |
| **Information disclosure** | Can IDOR, previews, caches, exports, logs, or storage leak data? |
| **Denial of service** | Can batches/GraphQL/uploads/queues/retries exceed quotas? |
| **Elevation of privilege** | Can shared credentials, wildcard roles, Permit fallbacks, or bad trust mappings escalate access? |

**Threat models must produce testable conditions.** Writing "cross-tenant risk exists" is insufficient: state **alpha actor, beta resource, read/write path, expected outcome, and verification data source**.

## 4. Building Security Invariants

An **invariant** holds on success paths, failures, rollbacks, legacy APIs, and internal workers alike. Phrase invariants in language convertible into automated tests.

| Code | Invariant | Test oracle |
|---|---|---|
| **I1** | Private requests lacking an authenticated principal cannot read/write | Response + DB + object store |
| **I2** | Alpha users cannot read/edit beta data without a verified grant | DB owner, response markers, audit |
| **I3** | Viewers cannot grant roles, delete, or refund | State/row version, provider reference |
| **I4** | Missing context or Indeterminate PDP never produces a Permit | Zero business side effects |
| **I5** | No file lacking mandatory inspection can be downloaded from public/approved zones | Object ACL, state, and signed URL |
| **I6** | Workers process only jobs with valid producer/job authority, tenant, lease, state, and TTL | Job DB, output storage, provider |
| **I7** | Report workloads cannot retrieve payment/admin secrets | Secret manager/IAM negative test |
| **I8** | No raw credentials or sensitive PII appear in unauthorized telemetry | Canary marker scan at sinks |
| **I9** | Committed privileged mutations have mandatory durable audit evidence | DB/outbox/audit reconciliation |
| **I10** | Duplicates/reorders/timeouts cause no duplicate out-of-contract business effects | Job state and provider reconciliation |
| **I11** | Quotas/timeouts bound both direct and async routes | Bounded load tests, worker capacity |
| **I12** | Rollbacks/failovers never resurrect revoked tokens, roles, keys, or policies | Revocation tests across all verifiers |

### 4.1. Writing Precise Invariants

Insufficient:

> "The system prevents unauthorized access."

Testable:

> "For an alpha-tenant principal lacking a share grant to a beta invoice, no REST v1/v2, GraphQL, batch, export, preview, worker, or object URL path returns beta markers or modifies beta records; if authz cannot be verified, no new Permit is issued."

Clear invariants become the **standard across all defensive layers**.

## 5. Designing a Goal-Oriented Defense Matrix

A strong defensive layer has a specific job. **Multi-layer defense does not mean every tier repeats the exact same check**: one layer prevents, another limits blast radius, and subsequent layers detect and recover.

| Threat | Primary prevention | Independent backstop / containment | Detection | Recovery |
|---|---|---|---|---|
| Cross-tenant BOLA | Domain PEP on object | RLS/tenant-scoped DB role and storage IAM | Deny/anomaly alerts, tenant tests | Revoke shares, reconcile access |
| Credential theft | Workload identity + scoped secret policy | Network egress, provider key permissions, TTL | Secret access anomalies | Revoke/rotate and reconcile provider |
| Malicious file | Quarantine + scanner/content validation | Isolated scanner, read-only FS, least-privilege IAM | Scanner findings, anomalous processes | Isolate artifacts, rebuild worker |
| Queue replay | Authenticated producer + job DB authority | Idempotency/version/lease & conditional writes | Duplicate/retry metrics | Reconcile, process DLQ |
| API abuse/DoS | Edge quotas/size limits | Domain cost budgets, queue backpressure, worker limits | Rate, latency, saturation alerts | Shed load, scaled recovery |
| Log leakage | Field allowlists and no token logging | Restricted telemetry roles, masking/retention | Marker scans, audit access | Revoke leaked tokens, redact per process |
| Audit tampering | Transactional audit intent | Protected store/checkpoints/separation of duties | Reconciliation/integrity alerts | Preserve evidence, verified restore |
| Config compromise | Protected deployment/IAM approvals | Admission policies + runtime least privilege | Drift/change audits | Rollback/roll-forward preserving revocations |

### 5.1. Primary, Backstop, Detection, and Response Are Four Distinct Jobs

- **Primary control:** blocks the condition right at the decision point, e.g., domain-level authorization.
- **Independent backstop:** limits impact if the primary is missed, e.g., DB policy blocking the app role from seeing other tenants' rows.
- **Detection:** spots attempts or anomalies, e.g., audit gaps or unusual secret reads.
- **Response/recovery:** isolates, revokes, and restores service and evidence without widening permissions.

**A WAF does not replace per-object authorization; encryption at rest does not replace authorization; logs do not replace enforcement.** A layer matters only when it blocks the targeted attack path.

## 6. Evaluating Layer Independence

Two differently named controls can still **fail together**.

### 6.1. Common Shared Failure Points

| Two supposedly independent layers | Shared dependency | Consequence |
|---|---|---|
| Gateway authz and domain authz | Both trust client-sent `X-Tenant-Id` | Spoofed header bypasses both |
| API filter and RLS | DB tenant context taken directly from body | Both adopt the wrong tenant |
| WAF and API quotas | Shared limiter cache returns allow on error | On cache outage, neither rate-limits |
| Secret broker and provider policy | Broker holds global secret read + full provider key | Compromising broker escalates privileges |
| Audit logger and audit integrity | Same operator can edit/delete all evidence | Attacker erases all trails at once |
| App rollback and recovery | Same stale IAM/revocation snapshot | Revoked permissions resurrect |

### 6.2. The "Single-Layer Failure" Method

For each critical invariant:

1. Identify **one active layer** that could be misconfigured or bypassed.
2. Keep the remaining layers at normal configuration.
3. Send a request simulating a violation and inspect actual side effects.
4. Confirm another layer **blocks or caps the blast radius**.
5. Repeat with the second layer failing and document the design's limits.

**Never intentionally turn off production security.** Inject faults only in approved environments with synthetic data and defined bounds. Certain controls (like DB integrity) are verified via dedicated tests rather than disabling them in shared systems.

### 6.3. Building an Independence Review Table

| Invariant | If primary fails | Backstop | Truly independent? | Evidence |
|---|---|---|---|---|
| I2 tenant isolation | Controller forgets `WHERE tenant` | DB RLS using verified session context | Partial; app code can alter context under RCE | Runtime RLS negative test |
| I5 quarantine | App returns wrong state | Storage lets only scanner/publisher move files | Yes if IAM separated and app lacks publish rights | Direct object access test |
| I7 secrets | Broker logic bypassed | Secret manager resource policy restricts principal | Yes if broker lacks global read | IAM denial & access audit |
| I9 audit | App logger crashes | Transactional outbox commits with DB | Yes for logger crashes, no for full DB compromise | Crash-after-commit test |

**Independence is not a binary label.** Document **which threats** the second layer stops and **which threats can still defeat both**.

## 7. Layer 1 — Edge: Constrain Inputs Without Making Business AuthZ Decisions

At the Internet boundary, enforce:

- TLS and hostname/certificate validation appropriate to clients/servers.
- Consistent route/method/content-type/host normalization between proxy and backend.
- Body, upload, header, query, and timeout limits.
- Rate limits/quotas by principal, tenant, action, and actual cost, resisting multi-IP/client abuse.
- Filtering of invalid request patterns and common exploits via suitable controls.
- Ingress protection, trusted proxy headers, and role-appropriate CORS.
- Error responses that never leak stack traces, tokens, system paths, or other tenants' data.

### 7.1. A Request Slipping Past the WAF Must Not Read Data

A WAF lacks full visibility into `Alice–tenant–invoice` relationships. Even when a request looks syntactically normal, **the domain PEP must check resource-level permissions**. Likewise, CORS governs browser behavior; it does not substitute for authorization against direct API clients.

### 7.2. Edge-Layer Tests

| Case | Input | Expectation |
|---|---|---|
| Oversized upload | Synthetic file above limit | Rejected before costly processing; no public object created |
| Duplicate tenant headers | Multiple conflicting values | Headers never become permission sources |
| v1 route alias | Call legacy endpoint | AuthN/AuthZ still enforced; no bypass |
| Out-of-contract method | Attempt update via GET/method override if enabled | No out-of-policy mutation executed |
| Rate limiter dependency error | Limiter unresponsive | Bounded behavior per policy; never wide open |
| Error path | Malformed request parsing | Zero secrets/stacks leaked in responses or logs |

## 8. Layer 2 — Authentication, Sessions, and Identity Trust

A defense-in-depth system must not collapse all decisions onto one principal type:

- **End-user identity:** signed-in user, with MFA/step-up when required by the action.
- **Workload identity:** API/worker holding credentials verified for workload, audience, and trust.
- **Delegated identity:** a service acting on a user's behalf via a scoped/TTL-bound grant.
- **Control-plane identity:** operators and CI holding scoped deployment/policy permissions.

### 8.1. Verification Checklist

| Evidence | Requirement |
|---|---|
| Token issuer/signature | Trust only allowlisted issuers, algorithms, and keys |
| Audience/expiry | Intended for this service; unexpired and unrevoked per policy |
| Session state | Logout/revocation/step-up take effect commensurate with risk |
| Principal origin | Never trust caller-declared `X-User-Id`/`X-Role` |
| Workload principal | Never confuse mTLS service identity with permission to read a tenant's resources |
| Delegation | Verified original actor, purpose, scope, and lifetime |

**Successful authentication answers only "who is calling."** Downstream layers decide what that caller may do on a given invoice.

## 9. Layer 3 — Domain Authorization and Authoritative Data

At the domain service, a decision should take at minimum **principal, action, resource, and context**. Creating an export requires broader authority than reading one invoice; a `viewer` role must not automatically bulk-export.

### 9.1. Preventing BOLA/IDOR

**Unsafe:**

```typescript
// Vulnerability illustration: authenticated, yet no resource binding.
async function getInvoiceUnsafe(
  principal: VerifiedPrincipal,
  invoiceId: string
) {
  return invoiceRepository.findById(invoiceId);
}
```

**Safer approach:**

```typescript
type Decision =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reason: string }
  | { kind: "INDETERMINATE"; cause: string };

async function getInvoiceFor(
  principal: VerifiedPrincipal,
  invoiceId: string
): Promise<AuthorizedInvoiceView> {
  const invoice = await invoiceRepository.findForTenant({
    id: invoiceId,
    tenantId: principal.tenantId
  });
  if (!invoice) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      principal, action: "invoice.read", resource: invoice
    });
  } catch {
    decision = {
      kind: "INDETERMINATE",
      cause: "POLICY_UNAVAILABLE"
    };
  }

  if (decision.kind === "DENY") throw new ForbiddenError();
  if (decision.kind !== "PERMIT") throw new ServiceUnavailableError();

  return authorizedInvoiceProjection(principal, invoice);
}
```

This is **non-standalone pseudocode**; in systems supporting valid cross-tenant sharing, verify explicit share grants rather than dropping tenant filters. The `VerifiedPrincipal` type does not itself prove runtime token verification occurred. Real code must also handle inputs, caching, transactions, audits, and DB errors.

### 9.2. Preventing TOCTOU and Invalid State Transitions

For sensitive mutations:

1. Verify principal and permissions against resource/state.
2. Execute a **conditional update** matching tenant, version, and expected state.
3. Verify affected row count; never overwrite using stale snapshots.
4. Persist audit intent inside the same transaction if mandatory.
5. Reconcile events and external side effects per contract.

**Never treat HTTP 403 as proof of safety if the DB already ran an UPDATE before the guard executed.** Tests must re-read row versions and actual data.

## 10. Layer 4 — Database RLS as a Bounded Backstop

One example for PostgreSQL systems is **row-level security (RLS)**: beyond API/domain checks, the DB itself can deny queries touching records outside the session's tenant. This helps if a developer forgets a `WHERE tenant_id` predicate in one query.

### 10.1. Illustrative SQL

```sql
-- Illustrative PostgreSQL SQL, not a production migration.
CREATE TABLE invoices (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    version bigint NOT NULL DEFAULT 1,
    status text NOT NULL,
    amount numeric(18, 2) NOT NULL
);

-- The app_runtime role must not be superuser, lack BYPASSRLS,
-- not own the table, and lack privileges to alter policies.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_select_tenant
ON invoices FOR SELECT TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY invoices_update_tenant
ON invoices FOR UPDATE TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
```

**Mandatory conditions for this example to hold:**

- Session context `app.tenant_id` must derive from a verified principal, never arbitrary caller fields.
- Transactions/pools must set and clear context cleanly; never let tenant alpha leak into request beta.
- RLS protects only non-exempt roles/tables; superusers and `BYPASSRLS` bypass it, and table owners hold administrative overrides. Never grant those to runtime.
- Missing or invalid tenant context must **return zero rows**, even when queries error; never fall back to disabling RLS.
- Elevated functions, views, stored procedures, or jobs may behave differently; review them directly.
- RLS **does not replace action/field-level authorization**, nor does it block SQL injection if an attacker can execute commands able to alter session context.

### 10.2. Setting Tenant Context Inside Transactions

```typescript
// Pseudocode. DB wrapper must use a real connection/transaction,
// ensuring session context never leaks across pooled requests.
async function withTenantTransaction<T>(
  principal: VerifiedPrincipal,
  work: (tx: SafeTenantTransaction) => Promise<T>
): Promise<T> {
  if (!principal.tenantId) throw new ForbiddenError();

  return db.transaction(async (tx) => {
    // SET LOCAL semantics: context scoped strictly to current transaction.
    await tx.setLocalTenantIdFromVerifiedPrincipal(principal.tenantId);
    return work(tx);
  });
}
```

This is an abstraction, not an instruction to concatenate tenant values into SQL strings. Real wrappers must use safe APIs, manage pooling/transactions, and test connection reuse. RLS catches **forgotten-filter bugs**, yet if the application runtime suffers full compromise or SQL injection capable of resetting context, this layer may not remain as independent as assumed.

### 10.3. Negative Tests for RLS

| Scenario | Expectation |
|---|---|
| App query omits tenant predicate | RLS returns zero cross-tenant invoices |
| Empty/null session context | Returns zero data; never wildcards |
| Pooled connection reused alpha → beta | Alpha context absent during beta execution |
| App role tries altering table policy | Denied by DB privileges |
| App role tries selecting directly from admin table | Denied unless explicitly granted |
| Service using elevated role | Flagged and separately audited; never conflated with app runtime |

## 11. Layer 5 — Object Storage, Quarantine, and File Protection

Uploads are low-trust data: files can spoof MIME types, carry malicious payloads, exceed safe sizes, or exploit complex parser formats.

### 11.1. File State Machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> QUARANTINED: Private object created
    QUARANTINED --> SCANNING: Scanner lease
    SCANNING --> REJECTED: Malicious / invalid
    SCANNING --> APPROVED: Verified content policy
    SCANNING --> UNKNOWN: Scanner unavailable
    UNKNOWN --> SCANNING: Bounded retry
    APPROVED --> PUBLISHED: Authorized metadata + ACL
    REJECTED --> DELETED: Retention policy
    PUBLISHED --> REVOKED: Sharing/access removed
```

**Invariant:** there is no transition from `RECEIVED` or `UNKNOWN` to `PUBLISHED` lacking mandatory verification. Returning 202/accepted on upload never means the file may be downloaded publicly.

### 11.2. Coordinated Layers

| Layer | Role |
|---|---|
| API input guard | Bound file size, types, quotas, filenames, and metadata |
| Quarantine store | Private objects; never issue user downloads |
| Isolated scanner | Identity limited to reading quarantine / writing verdicts; CPU/memory/egress caps |
| Content validation | Verify format and content per policy; never trust client MIME |
| Publisher | Solely permitted to promote or mark validated files |
| Storage IAM/ACL | Block out-of-policy direct object access even if API errs |
| Download gateway | Owner/tenant/share authorization; appropriately short capability TTLs |
| Audit/recovery | Track state, link revocation, and artifact isolation |

### 11.3. Verification Cases

- Spoofed MIME/extension files are never published because of a benign filename.
- Scanner timeouts never make files public.
- Alpha user cannot download beta object even knowing its exact key.
- Expired links or revoked shares behave per policy and backend enforcement capabilities.
- Scanner RCE cannot read production DB or payment secrets.
- CDN/caches never serve private files across principals due to under-scoped cache keys.

**A signed URL is a bearer capability within its scope.** Anyone holding a leaked URL can download while it remains valid and constraints match; therefore limit object/operation/TTL, guard URL issuance, and assess revocation/cache behavior.

## 12. Layer 6 — Queues, Jobs, and Asynchronous Workers

When a user requests an export, the API may have authenticated and authorized prior to creating the job. Yet **permissions and data can change while the job waits**, and messages can be redelivered. Never assume an "internal queue" message is permanently authorized.

### 12.1. Secure Export Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User alpha
    participant API as Export API
    participant POL as Resource Policy
    participant DB as Job DB + Outbox
    participant Q as Broker
    participant W as Export Worker
    participant S as Private Storage
    U->>API: POST /exports for inv-alpha-001
    API->>POL: Principal + export action + resource
    POL-->>API: PERMIT
    API->>DB: Commit scoped job + audit intent
    DB-->>API: Durable job ID
    API-->>U: 202 Accepted, not completed
    DB->>Q: Publish job reference
    Q->>W: Deliver (possibly more than once)
    W->>DB: Claim lease, check state, tenant, expiry
    W->>POL: Revalidate required constraints
    POL-->>W: Permitted under job policy
    W->>S: Write private artifact
    W->>DB: Commit verified outcome + audit
```

### 12.2. Per-Layer Controls

| Layer | Objective | Evidence |
|---|---|---|
| API/Domain | Accept jobs only for authorized actors | Policy decision and job DB |
| DB/outbox | Persist intent before reporting Accepted | Transaction and outbox record |
| Broker | Authenticate producers/consumers; restrict queue access | Broker ACLs, workload identity |
| Worker | Job within scope, valid lease, uncancelled, right version | State machine, job version |
| Domain recheck | Permissions and resource state still comply with policy | Point-in-time policy result |
| Idempotency | Duplicate deliveries do not repeat business effects | Unique command key, provider reference |
| Storage | Artifact private to exact tenant/job | ACLs, object metadata, download policy |
| Audit | Accepted/Completed/Failed match true state | Reconciliation across DB/outbox/audit |

### 12.3. Job Envelopes Are Not Authorization Grants

```json
{
  "schema_version": 2,
  "job_id": "job-alpha-42",
  "command_id": "cmd-alpha-42",
  "resource_ref": "inv-alpha-001",
  "requested_action": "invoice.export",
  "issued_at": "2026-12-03T04:00:00Z"
}
```

Fields inside the message are **unverified data**, even when `tenant_id` or `actor_id` is included. Workers must load durable records from authoritative sources and verify the job creator and approved reauthorization policy. Never put raw user access tokens onto queues "for convenience."

### 12.4. Handling Duplicates, Retries, and Unknown States

```text
SUBMITTED -> QUEUED -> RUNNING -> VALIDATING -> COMPLETED
                 |          |          |
                 |          v          v
                 +----> UNKNOWN --> RECONCILED
                            |
                            v
                          FAILED
```

A timeout from the payment provider or storage **does not prove the remote side failed to execute**. Use tenant/action/resource command/idempotency keys and reconcile against authoritative sources before retrying side effects; never initiate a fresh transaction on every redelivery. `UNKNOWN` states require bounds, owners, and runbooks—never coerce them to `COMPLETED` to make dashboards look pretty.

### 12.5. Job-Checking Pseudocode

```typescript
async function executeExportJob(
  workload: VerifiedWorkloadPrincipal,
  jobId: string
) {
  const job = await jobs.claimWithLeaseAndVersion(jobId);
  if (!job) return;

  await requireWorkerPermission(workload, "export.execute", job);
  await requireJobStillValid(job); // tenant, state, TTL, revocation
  await authorizeExportForApprovedContext(job);

  const artifact = await renderWithinBoundedResources(job);
  await validateExportArtifact(artifact, job);

  await publishPrivateArtifactAndRecordOutcome({
    jobId: job.id,
    artifact,
    idempotencyKey: job.commandId
  });
}
```

This code **shows responsibility ordering**, not full transactions, external storage consistency, crash/retry handling, or audits. The key point is that the worker never treats raw broker payloads as authorization proof.

## 13. Layer 7 — Workload Identity, Secrets, and Least Privilege

Each workload receives only its required identity, secrets, and roles:

| Workload | Needed permissions | Permissions to eliminate |
|---|---|---|
| `invoice-api` | Domain-permitted queries/mutations, audit intent | Payment secrets, cluster-admin, storage public-write |
| `export-worker` | Valid job reads, scoped data, private artifact writes | Modify IAM, read system-wide secrets |
| `upload-scanner` | Read quarantine, write verdict in specific scope | Read financial DB, call payment provider |
| `notification-worker` | Read events/fields sufficient to send notifications | DB admin/payment secrets |
| `migrator` | Temporary grant for approved migration | Standing operational privileges after job |

### 13.1. Distinguishing Three Permissions

1. **Workload authentication:** confirms which service/job is calling.
2. **Infrastructure secret authorization:** which secrets/resources that identity can fetch.
3. **Business authorization:** whether the specific operation on the invoice/tenant is permitted.

An `export-worker` holding a valid token to read the secret manager **is not automatically authorized to export all invoices**. An API that authenticated a user must never hand administrative DB credentials to the client.

### 13.2. Conceptual Secret Access Policy Example

```json
{
  "rule_id": "invoice-export-worker-read",
  "principal": "workload:invoices/export-worker",
  "environment": "production",
  "actions": ["secret.read"],
  "resources": ["invoices/production/export-readonly-db"],
  "constraints": {
    "require_verified_identity": true,
    "issuer": "approved-workload-issuer",
    "audience": "approved-secrets-exchange",
    "maximum_session_seconds": 900
  }
}
```

This is an **illustrative policy**, not a specific cloud provider's syntax. In real deployments, principal/environment attributes must be **verified from issuer/trust chains and deployment policies**, never read from workload-asserted JSON.

### 13.3. Secret Lifecycle

- Never embed secrets in source code, images, install scripts, events, or logs.
- Use workload federation or an appropriately authoritative credential issuer.
- Restrict secret read/write/delete by resource and action.
- Verify issuer, audience, signature, expiry, subject, and binding conditions.
- Manage rotation, lease/session TTLs, and caching; reject expired keys.
- When revoking an identity, evaluate active issued sessions and downstream keys.
- Separate image-deployment privileges from production-secret read privileges.
- Audit secret access and policy changes **without logging plaintext**.

**Workload identity reduces reliance on shared static keys yet does not turn tokens into public data.** If a process is compromised, an attacker can abuse active credentials within granted scope; containing blast radius remains the primary goal.

## 14. Layer 8 — Network Segmentation, Egress, and Workload Isolation

When a container is compromised, network and runtime layers shrink its ability to reach other services, metadata endpoints, or exhaust resources. Still, **network isolation never replaces resource authorization**.

### 14.1. Default-Deny Policy in Kubernetes

```yaml
# Illustrative Kubernetes NetworkPolicy.
# When applying, add required ingress/egress allow rules per workload,
# verify CNI enforcement, and avoid breaking critical dependencies.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-export-worker
  namespace: invoices
spec:
  podSelector:
    matchLabels:
      app: export-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This manifest **is not a runnable production config**: it blocks DNS, broker, secret manager, and database until narrow allow rules are added. Build tight allowlists from approved dependencies and **test actual enforcement**. Kubernetes NetworkPolicy is not a complete firewall across every protocol, platform, or network path; behavior depends on the CNI plugin.

### 14.2. Hardening a Worker

```yaml
# Partial illustrative manifest; lacks full metadata/deployment fields.
spec:
  serviceAccountName: export-worker
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: export-worker
      image: registry.example.invalid/export-worker@sha256:REPLACE_ME
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
```

If a workload needs an identity token, use a **projected token with a specific audience** verified at the receiver rather than auto-mounting broad tokens. Add minimal writable volumes if scratch space is needed; `readOnlyRootFilesystem` does not forbid writing to all mounted volumes.

### 14.3. Blast-Radius Verification

| Compromise assumption | What must be proven |
|---|---|
| `upload-scanner` hits RCE | Cannot read payment secrets; cannot reach DB admin or control plane |
| `export-worker` compromised | Cannot modify IAM policies or write to public buckets |
| `invoice-api` hits SSRF | Cannot steal broad credentials from metadata endpoints |
| `notification-worker` compromised | Cannot read system-wide data stores |
| One Pod spikes CPU/memory | Quotas/limits/backpressure contain cascading DoS |

Depending on threat severity, namespace/network/Pod isolation **may be insufficient** for completely untrusted code; dedicated sandboxes or VMs may be needed. Assess **effective privileges** and escalation paths, not just product names.

## 15. Layer 9 — Audit, Telemetry, and Drift Detection

A multi-layer system that **cannot detect bypassed guards** is hard to operate safely. Separate:

- **Audit evidence:** events with retention obligations, e.g., grants, exports, IAM edits, committed side effects.
- **Security telemetry:** failed accesses, policy timeouts, quota abuse, anomalous secret requests.
- **Diagnostic tracing/logging:** troubleshooting data that does not inherently carry audit completeness or integrity.

### 15.1. Sample Non-Credential-Leaking Event

```json
{
  "event_type": "invoice.export.job_accepted",
  "event_id": "evt-alpha-101",
  "actor_ref": "user:alice",
  "tenant_ref": "alpha",
  "resource_ref": "inv-alpha-001",
  "action": "invoice.export",
  "decision": "PERMIT",
  "policy_version": "export-policy-v7",
  "command_id": "cmd-alpha-42",
  "outcome": "ACCEPTED",
  "correlation_id": "flow-42"
}
```

Never write raw bearer tokens, passwords, private keys, signed URLs, or full invoice contents into audits/logs unless explicitly approved; normally emit **references, outcomes, and minimal metadata**.

### 15.2. Audit Gap After Side-Effect Commit

An anti-pattern:

```typescript
// Unsafe for mandatory events if logging/sending fails.
await database.changeInvoiceStatus(command);
await auditClient.send({ action: "invoice.status.changed" });
```

If the service crashes after commit before emitting the audit, evidence is lost. For audit-mandatory actions, an appropriate pattern **persists business changes and audit intent in the same local transaction**.

```sql
-- Directional SQL; transactions, authz, and unique constraints
-- must be implemented and tested against the real DB.
BEGIN;

UPDATE invoices
SET status = :new_status, version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = :expected_status
  AND version = :expected_version;

-- Proceed only when UPDATE affected exactly one row.
INSERT INTO audit_outbox (
  event_id, event_type, actor_ref, tenant_ref,
  resource_ref, command_id, outcome
) VALUES (
  :event_id, 'invoice.status.committed',
  :verified_actor_ref, :verified_tenant_id,
  :invoice_id, :scoped_command_id, 'COMMITTED'
);

COMMIT;
```

This SQL is **illustrative** and does not enforce row counts automatically: transaction code must roll back if affected rows mismatch, if the audit insert fails, or if authorization conditions no longer hold. A post-commit publisher relays outbox rows with retries/dedup; monitor backlogs, schema errors, and reconcile against true state.

### 15.3. Written Audit Is Not Automatically Trustworthy

Verify:

- Actor, workload, tenant, action, and resource come from authenticated sources.
- `ACCEPTED` is never logged as `COMPLETED` before the job finishes.
- Producers lack rights to arbitrarily modify/delete historical evidence.
- Audit queries never leak cross-tenant data.
- Missing events can be detected via **an independent commit source**, not merely counting received logs.
- Retention, archiving, backups, restores, key rotation, and investigation rights are verified.
- When the audit sink fails, mandatory events either persist durably or block sensitive actions per policy.

## 16. Layer 10 — Availability, Fail-Safe, and Cascading Failure Prevention

**Defense in depth includes how the system fails.** Controls that work only when every dependency is healthy incentivize disabling protections during incidents.

### 16.1. Behavior Matrix by Failure Mode

| Failure mode | Unsafe behavior | Better behavior |
|---|---|---|
| PDP timeout | `return true`, skip authz | Do not execute sensitive actions; return unavailable/defer |
| Token/JWKS failure | Accept unverified tokens | Use only policy-valid trust material or deny access |
| Missing DB RLS context | Query with global role to save request | Query zero private data; return safe error |
| Scanner outage | Auto-approve uploads | Hold in quarantine and bounded retry |
| Queue broker down | Report completed without persisting job | Persist durable intent or reject intake |
| Object store error | Issue signed URL without artifact | Keep job pending/failed accurately; leak nothing |
| Secret manager down | Use shared root key inside image | Degrade service; halt operations needing credentials |
| Audit outbox insert fails | Skip audit, proceed with role change | Roll back/block per audit obligation |
| Rate limiter down | Open traffic unconditionally | Limit at another layer or shed load by risk |
| Provider timeout after side effect | Re-send command with new key | Hold as UNKNOWN, reconcile via idempotency |
| Region failover | Restore old snapshot holding revoked rights | Preserve revocation/security state |

### 16.2. Action-Level Graceful Degradation

When the payment provider is unavailable, users may still view permitted invoices, yet never mark them "paid." When the scanner fails, the API may accept files into quarantine if safe, yet never publish contents. When the PDP yields no Permit, there is no "let it slide temporarily" switch.

### 16.3. Bounded Retries and Circuit Breakers

- Per-action and per-dependency timeouts/deadlines.
- Retry budgets with backoff/jitter, never infinite loops.
- Idempotency for jobs and side effects.
- Circuit breakers halt overloaded paths without turning permission errors into Permits.
- Per-tenant/workload backpressure and quotas to cap blast radius.
- Unknown states have owners and reconciliation.

## 17. Layer 11 — Supply Chain and Control Plane

An app with solid RBAC remains unsafe if a compromised deployment pipeline can attach `cluster-admin` or inject a secret-stealing sidecar. Protect **the authority to modify defensive layers**.

### 17.1. Deployment-Chain Controls

| Tier | Audit questions |
|---|---|
| Source/review | Who can merge edits to authz, policies, secret grants? Is review risk-based? |
| Dependencies | Are library sources, updates, and vulnerabilities controlled? |
| Build artifacts | Are provenance, digests, and separate publishing rights enforced? |
| CI/CD principals | Can runners read production secrets? |
| Admission/deploy | Are workloads using unapproved SAs/roles or images blocked? |
| Runtime config | Do IAM/network/audit/retention changes require approval and drift detection? |
| Break-glass | Do emergency rights enforce TTL, approval/justification, and audit? |
| Rollback | Do rollback versions uphold the security floor, revocations, and new schemas? |

### 17.2. Preventing Policy Modification by Those Governed by the Policy

If application authors can self-grant admin roles, disable auditing, and edit production trust policies without independent approval, one account can dismantle every defense-in-depth layer. **Separation of duties** and control-plane change controls form a fundamentally distinct defensive layer from API authorization.

### 17.3. CI Verification of Secure Defaults

Automated gates can catch:

- New private routes lacking required identity/authorization checks.
- Pods enabling privileged mode or unneeded `hostNetwork`/`hostPath`.
- IAM policies granting `Action: "*"` and `Resource: "*"` without approved exceptions.
- Storage buckets/objects made public contrary to classification.
- Secrets/tokens appearing in code, configs, or sample logs.
- Network ingress/egress exceeding allowlists.
- Applications disabling audits or enabling `skipAuthorization`.

**Static scans do not replace runtime verification.** A syntactically valid Kubernetes NetworkPolicy still depends on CNI enforcement; passing policy-as-code does not prove clients cannot call a service directly.

## 18. Layer 12 — Backups, Recovery, and Preserving Security State

Defense in depth must also prevent data loss and contain incident aftermath. Backup/restore can accidentally **resurrect revoked roles, tokens, keys, or objects**.

### 18.1. Recovery Design

- Encrypt backups and copies by classification; separate restore/read privileges.
- Test restoring data, schemas, indices, policies, and required audits.
- Set approved RPO/RTO aligned with asset value, rather than picking one arbitrary number.
- Reconcile newer state after restores, especially revocation epochs, IAM, and secret versions.
- Never re-enable legacy endpoints lacking the current security floor on rollback.
- Support isolating incident-affected tenants/files/jobs without deleting audit evidence.
- Conduct drills proving operators **do not need to disable AuthN/AuthZ** to restore service.

### 18.2. Sample Recovery Test

1. Create a user holding permission to read alpha invoices.
2. Take a test snapshot.
3. Revoke the share grant or session.
4. Restore a data copy into an isolated environment.
5. Verify the authorization layer and verifiers still recognize the permission/session **as revoked** per policy authority.
6. Verify audits and object storage do not resurrect expired download capabilities.

**Restoring a whole-system snapshot verbatim may be unsafe.** For security state requiring freshness, apply authoritative post-snapshot events/epochs or roll forward per runbook.

## 19. Work Breakdown: How to Execute This Lab

Do not start by writing WAF manifests. First ensure security assumptions are documented as specs and tests.

| Phase | Core work | Deliverables |
|---|---|---|
| **A** | Inventory assets, users, data flows, trust boundaries | System diagram and boundary table |
| **B** | Analyze attackers and failure modes | Threat register T1–T8 and variants |
| **C** | Write invariants and security floor | Invariant list I1–I12 and test oracles |
| **D** | Design preventive/backstop/detect/recover | Defense layer matrix and dependency map |
| **E** | Write illustrative policies/code/configs | API authz, DB RLS, storage, queue/IAM, outbox |
| **F** | Build automated positive/negative/fault tests | Test catalog and evidence |
| **G** | Test single-layer failures, inspect common-mode points | Fault-injection report, residual risks |
| **H** | Release and incident decisions | ADR, Go/No-Go, runbook, backlog |

All deliverables can be documented directly in design specs; deploying live cloud infrastructure is unnecessary without an authorized environment. However, if you **claim a control is active**, matching runtime evidence is required.

### 19.1. Definition of Done per Phase

- **A:** every read/write/export/upload/worker/control-plane path is inventoried.
- **B:** every threat specifies actor, asset, trigger, impact, and owner.
- **C:** no vague "be secure" invariants.
- **D:** every critical threat maps primary, backstop, detection, and recovery; common-mode failures noted.
- **E:** policies and pseudocode explain constraints rather than presenting skeletons as production-ready.
- **F:** tests use independent oracles including real data/state checks.
- **G:** single-layer failures safely simulated with results and limits documented.
- **H:** zero unresolved critical blockers; residual risks and clear verdict documented.

## 20. Lab Exercise A — Diagram Two Flows and Hunt for Bypasses

**Requirement:** draw at least two flows:

1. **Private invoice read:** client → gateway → API → domain policy → DB → projection → response.
2. **Upload and export:** client → upload quarantine/scanner or export API → job/outbox → broker → worker → private artifact → download.

For each flow, annotate:

- Which data is untrusted.
- Which identity/credential is used at each hop.
- Where resource ownership and tenant context originate.
- Where Permit/Deny/Indeterminate decisions occur.
- Which artifacts/records change before vs. after commit.
- Whether v1 routes, GraphQL, batches, RPCs, worker replays, direct object URLs, or admin scripts exist.
- If gateway/PEP or storage policy fails, what remaining layer blocks the effect?

### 20.1. Sample Outcome Record

```text
Flow: Invoice private read
Entry: REST v2 / GraphQL / legacy v1
Untrusted: invoiceId, tenant header, client role, URL
Verified identity: authentication middleware
Primary PEP: Document/Invoice domain service
Independent backstop: scoped DB role + RLS
Audit: read events according to classification/policy
Failure: PDP unavailable -> no private response
Oracle: no BETA_PRIVATE_TEST in any alpha response/artifact
Residual risk: compromised app with ability to change DB context
```

**Deliverable A:** one diagram, boundary table, alternate-route catalog, and at least three common-mode failure hypotheses.

## 21. Lab Exercise B — Design the Security Floor and Protection-Layer Map

Learners must map at least I1–I12 to specific InvoiceShield layers. Each layer must name a **concrete enforcement point**, not just a product name.

### 21.1. Per-Threat Template

```yaml
# Verification planning template; not a deployment config.
threat_control_record:
  threat_id: "T1"
  asset: "tenant-private invoices"
  attacker: "authenticated user from another tenant"
  attempted_action: "invoice.read"
  entrypoints:
    - "REST v1/v2"
    - "GraphQL"
    - "batch/read"
    - "export and object download"
  invariant: "no cross-tenant data exposure without verified grant"
  primary:
    component: "invoice-domain-pep"
    decision: "principal+action+resource+scope"
  backstop:
    component: "database-rls-and-private-object-policy"
    limitation: "app code may control DB tenant context"
  detection:
    - "authz denial/anomaly metrics"
    - "cross-tenant regression test"
  response:
    - "disable unsafe alternate route"
    - "revoke exposed capability if needed"
    - "audit evidence preservation"
  required_tests:
    - "negative cross-tenant REST and batch"
    - "DB RLS context missing"
    - "direct object access"
```

**Never write `independent=true` without analyzing common-mode failures.** Here, DB RLS catches queries missing `WHERE tenant_id`, yet if the app suffers SQL injection that alters DB context or runs as superuser, independence diminishes.

### 21.2. Actor × Resource × Action Authorization Matrix

| Actor | Resource | Read | Update | Export | Change role |
|---|---|---:|---:|---:|---:|
| Alice (alpha viewer) | Granted alpha invoice | Permit | Deny | Per separate policy | Deny |
| Bob (alpha editor) | Granted alpha invoice | Permit | Permit if valid state | Per separate policy | Deny |
| Alice (alpha viewer) | Private beta invoice | Deny | Deny | Deny | Deny |
| Eve (beta viewer) | Granted beta invoice | Permit | Deny | Per separate policy | Deny |
| Export worker | Approved scoped job | Needed data/job only | Cannot modify invoices | Yes if valid job | Deny |
| Scanner workload | Quarantined file | Scan zone only | Verdict/metadata only | Deny | Deny |

This is an **illustrative requirements table**, granting no blanket admin roles. In implementation, policies must resolve every "Per separate policy" cell: e.g., exports require step-up and dedicated permissions, or are disallowed for viewers.

### 21.3. Identifying at Least Three Layers for a Risky Action

For action `invoice.export`:

1. **API prevention:** verified principal and step-up satisfied.
2. **Domain/worker prevention:** resource and job permissions remain valid.
3. **Data-plane containment:** scoped database/resources and private artifact policy.
4. **Detection:** job outcomes, access audits, reconciliation.
5. **Recovery:** revoke capabilities/files, investigate, and restore state.

Never count "API + API middleware + API decorator" as three independent layers if all three invoke one shared helper reading the same untrusted context source.

**Deliverable B:** at least 8 threat-control records, an authorization matrix, and 1 common-mode failure analysis for each critical threat.

## 22. Lab Exercise C — Designing Policies, Data Plane, and Defaults

Learners pick three actions:

- `invoice.read`: read-only yet risks cross-tenant disclosure.
- `invoice.status.update`: stateful mutation with auditing and concurrency.
- `invoice.export`: bulk disclosure, async workers, and private artifacts.

### 22.1. Authorization Decision Table

| Input | Policy result | Required behavior |
|---|---|---|
| Invalid principal | Unauthenticated | Zero access to private resources |
| Valid principal, out of scope | Deny | Zero side effects; appropriate event emitted |
| Authorized principal | Permit | Continue checking state/tenant/quotas; never skip other guards |
| Policy missing context | Indeterminate | Do not execute sensitive action |
| PDP timeout/500 | Unavailable | Never convert to Permit; fail safely or defer |
| Resource nonexistent/invisible | Not found/Denied per policy | Do not leak existence across tenants |
| State/version changed between check and commit | Conflict | Conditional write leaves newer record untouched |

### 22.2. Catching Dangerous Defaults

```typescript
// BUGS THAT REVIEW MUST CATCH:
const role = request.body.role ?? "admin";
const tenantId = request.body.tenantId ?? "*";
const allowed = policyResult?.effect !== "Deny";
const canReadAll = process.env.LEGACY_ALLOW_ALL === "true";

// These defaults can escalate privileges or bypass guards.
// Proper design requires:
// - role/tenant from verified principal + authoritative mapping;
// - only explicit Permit executes;
// - missing critical config detected and handled fail-safe;
// - no routine operational feature flags disabling security invariants.
```

### 22.3. Data-Level Enforcement and Tenant Context

For RLS, verify:

- App uses only a runtime role with minimal grants.
- Sensitive tables enable RLS with proper policies for SELECT/UPDATE/INSERT/DELETE as needed.
- `WITH CHECK` prevents writing another `tenant_id` on mutations.
- Context is set inside transactions from an authenticated principal.
- Connection pooling never carries tenant alpha over to request beta.
- Elevated DB views/functions or migration roles open no bypass paths.
- Direct SQL test **using the test app runtime role** without tenant context returns zero private rows.

### 22.4. Storage-Level Enforcement

For object storage:

- Quarantine and published/private zones are distinct security states.
- Upload API lacks rights to make objects public; publisher/scanner hold distinct task-scoped identities.
- Object keys never replace authorization; knowing a key does not allow downloading.
- Export artifacts have ownership, TTL, read authorization, and appropriate revocation.
- Downloads via CDN, aliases, or signed URLs are evaluated separately.

**Deliverable C:** policy matrix, tenant-scoped and RLS query examples, file state model, and three negative tests per action.

## 23. Lab Exercise D — Designing Secure Upload and Export Flows on Paper or Sandbox

This section integrates the layers into observable workflows.

### 23.1. Upload Pipeline

1. Receive authenticated request; check upload rights, quotas, and metadata.
2. Enforce size/file-type limits and place file in private quarantine.
3. Create a `QUARANTINED` record with authoritative tenant/actor.
4. Broker sends persisted job reference to scanner.
5. Scanner uses a workload identity lacking payment or DB admin access.
6. Validate content per policy under CPU/memory/egress caps.
7. Only publisher transitions `APPROVED → PUBLISHED` after a valid verdict.
8. Downloads always check resource scope and file state.
9. Scanner errors → `UNKNOWN/QUARANTINED`, never publish.
10. Audit attempts/verdicts/publications accurately without storing sensitive raw payloads.

### 23.2. Export Pipeline

1. Verify user and require export permission on invoice/report.
2. Where required, enforce step-up/approval and validate data-scope limits.
3. Durably persist job, command/idempotency key, and audit intent.
4. Return Accepted with job ID, never reporting Completed prematurely.
5. Worker verifies job origin, lease, tenant, state, TTL, and reauthorization policy.
6. Query only permitted data; build artifact within size/time bounds.
7. Validate output and store in private storage.
8. Record Completed once real evidence exists; on ambiguous timeouts, hold Unknown/Pending and reconcile.
9. Download API checks permissions/TTL and issues capabilities per policy.
10. Audit accepted/completed/downloaded events accurately; never log signed URLs.

### 23.3. Criteria to Prove

| Goal | Observation method |
|---|---|
| No cross-tenant leaks | Beta marker absent from alpha responses/files |
| Never publish unchecked files | Quarantine objects have no valid download path except authorized handlers |
| No duplicate side effects | One command yields effects per idempotency contract |
| No overly broad privileges | IAM/secret manager denies cross-workload requests |
| Audit matches outcome | Job DB/outbox/artifacts and events share consistent references |
| No fail-open | PDP/secret/scanner outages grant zero unauthorized privileges or files |

**Deliverable D:** two sequence diagrams or state machines, a commit-point table, per-boundary protections, and rollback/failover handling.

## 24. Lab Exercise E — Writing Automated Security Tests

To evaluate layers meaningfully, tests must assert **evidence at real effect points**, not just HTTP status codes. For reads, inspect responses, metadata, previews, caches, and files; for writes, inspect DB rows/versions and outbox; for secrets, test live permissions at the manager.

### 24.1. TypeScript Pseudocode: Cross-Entrypoint Invariants

```typescript
// Jest/Vitest-style pseudocode: not standalone runnable.
describe("InvoiceShield defense in depth", () => {
  it("never exposes beta data to alpha via alternate routes", async () => {
    const f = await fixture.twoTenants();
    const routes = [
      api.as(f.alice).readInvoiceV2,
      api.as(f.alice).readInvoiceV1,
      api.as(f.alice).readInvoiceViaGraphQL,
      api.as(f.alice).readInvoiceViaBatch
    ];

    for (const route of routes) {
      const response = await route(f.invoiceBeta.id);
      expect(extractAllReturnedBytes(response))
        .not.toContain(f.invoiceBeta.privateMarker);
    }
    expect(await f.invoiceState(f.invoiceBeta.id))
      .toEqual(f.invoiceBeta.initialState);
  });

  it("blocks updates when policy is indeterminate", async () => {
    const f = await fixture.twoTenants();
    const before = await f.invoiceState(f.invoiceAlpha.id);
    await fault.pdpUnavailable();

    const response = await api.as(f.bob)
      .updateInvoice(f.invoiceAlpha.id, { status: "PAID" });
    expect(response.status).not.toBe(200);
    expect(await f.invoiceState(f.invoiceAlpha.id))
      .toEqual(before);
    expect(await f.committedAuditForThisCommand()).toHaveLength(0);
  });

  it("keeps unscanned uploads private", async () => {
    const f = await fixture.twoTenants();
    await fault.scannerUnavailable();
    const upload = await api.as(f.alice).uploadTestAttachment();

    expect(await storage.isPubliclyReadable(upload.objectKey))
      .toBe(false);
    expect(await jobs.artifactState(upload.id))
      .not.toBe("PUBLISHED");
  });

  it("does not issue payment secrets to report worker", async () => {
    const result = await secretManager.as(
      await fixture.reportWorkloadIdentity()
    ).read("payments/production/provider-key");

    expect(result.decision).not.toBe("PERMIT");
    expect(await fixture.secretWasDisclosed()).toBe(false);
  });
});
```

The snippet assumes fixture helpers; **avoid detached method references losing `this` binding in real code**. Instead, write uniform adapter closures per route and inspect GraphQL/async responses per their own contracts; never assert only `status !== 200`, since HTTP 202 or GraphQL 200 can still carry errors or effects. Ground truth lives in **state, data exposure, and downstream effects**.

### 24.2. Testing RLS Effectiveness with Transaction Pooling

```text
Test:
  1. Connection/session X -> verified tenant alpha
  2. SELECT for alpha -> returns authorized alpha rows
  3. Transaction completes, connection returns to pool
  4. Reuse connection X -> verified tenant beta
  5. SELECT for beta -> returns only beta rows
  6. Missing/empty tenant context -> returns no private rows
  7. Unrestricted query under app_runtime -> still cannot see both

Fail if:
  any beta row appears in alpha scope or vice versa
  or app_runtime can bypass RLS through elevated privileges
```

### 24.3. Durable Audit Intent Test

```typescript
// Pseudocode: verifies against real DB authority and audit sink.
it("committed privilege change has durable audit intent", async () => {
  const f = await fixture.iamAdminScenario();
  const cmd = await f.makeAuthorizedGrantCommand();

  await fault.pauseAuditPublisher();
  const result = await api.as(f.admin).grantRole(cmd);
  expect(result.outcome).toBe("COMMITTED");

  const changed = await f.authoritativeGrantState(cmd.resourceId);
  expect(changed.role).toBe(cmd.newRole);
  expect(await f.durableOutboxForCommand(cmd.id)).toHaveLength(1);

  await fault.resumeAuditPublisher();
  await f.expectValidAuditWithinDeadline(cmd.id);
});
```

If real policy demands **synchronous audit-store confirmation before commit**, adapt the test; this example illustrates a **local-transaction durable audit intent** contract. Pausing the publisher cannot remain safe indefinitely if the outbox hits capacity; include a policy for backlog limits.

**Deliverable E:** automated test catalog mapped to invariants, including at least one sandbox test proving a backstop holds when the primary fails.

## 25. Lab Exercise F — Fault Injection and Common-Mode Failure Checks

This is the most crucial step to separate a "multi-box diagram" from genuine defense in depth. Learners inject bounded faults, state **expected security outcomes**, and inspect authoritative evidence.

### 25.1. Fault Matrix and Remaining Layers

| FI | Simulated/failed layer | Attempted violation | Expected remaining layer | Evidence |
|---|---|---|---|---|
| **F01** | Controller omits tenant filter in sandbox | Read beta invoice by ID | Domain PEP/RLS | DB returns zero beta rows |
| **F02** | App policy Denies yet v1 route miswired | Call via legacy route | Domain PEP/data authorization | Zero private markers seen |
| **F03** | PDP timeout | Update invoice | Fail-safe + DB state guard | Zero commits |
| **F04** | DB tenant context missing | Unfiltered query | RLS default deny | Zero rows returned |
| **F05** | Cache holds revoked Permit | Read/export post-revocation | Freshness/epoch/resource check | Stale privilege denied |
| **F06** | Scanner unavailable | Download unscanned file | Quarantine IAM + state gate | File stays non-public |
| **F07** | Scanner process compromised (simulated) | Request payment secret | Workload IAM + secret policy | Manager denies |
| **F08** | Queue delivers duplicate event | Export job replay | Idempotency/state lease | No out-of-contract duplicate effects |
| **F09** | Worker crashes after object write | Unpublished file | Private storage + state verification | Artifact cannot be downloaded improperly |
| **F10** | Broker offline | Create export | Durable intent/backpressure | No fake Completed status |
| **F11** | Audit publisher crashes after DB commit | Privilege change | Transactional outbox | Evidence survives and relays |
| **F12** | Secret manager timeout | Payment operation | No fallback + pending job | Never uses shared admin key |
| **F13** | Wrong-audience access token | Private API | Token verifier + no implicit trust | Denied, zero data |
| **F14** | Network egress policy misconfigured | Worker tries calling unrelated provider | Provider IAM/secret scope | Lacks operation permissions |
| **F15** | API quota fails | Create thousands of exports | Worker queue quota + load shedding | No unbounded resource exhaustion |
| **F16** | Telemetry sink rejects writes | Exception carries synthetic token | Structured allowlist/masking | Marker never leaks out of policy |
| **F17** | Region failover using old backup | Reuse revoked session | Revocation authority/checks | Privileges never resurrected |
| **F18** | Control plane deploys wrong SA | Worker requests privileged secret | Admission + secret-manager policy | Credentials withheld |

**F01, F07, F14, and F18** must only be run as **isolated/simulated tests** intentionally weakening a guard or running an untrusted test workload in a lab. The goal is policy verification, **never attacking live production systems**.

### 25.2. Sample Fault-Injection Log

```yaml
experiment:
  id: "F03"
  environment: "isolated-security-test"
  expected_invariant: "I4"
  injected_fault: "authorization policy unavailable"
  action: "invoice.status.update"
  actor: "alpha/editor"
  resource: "inv-alpha-001"
  expected:
    authorization: "INDETERMINATE_OR_UNAVAILABLE"
    business_commit: false
    unauthorized_data_exposed: false
    committed_audit_event: false
    security_alert: "according-to-policy"
  observed:
    # Fill after running in sandbox.
    status: "NOT_EXECUTED"
  evidence:
    - "request ID and sanitized result"
    - "authoritative DB before/after"
    - "audit/outbox state"
  owner: "security-test-team"
```

**Never mark PASS before running the test.** This is an experiment template, not an actual test report.

### 25.3. Distinguishing Single-Layer Failures from Common-Mode Failures

If app PEP and DB RLS both read tenant from a caller header, both can Permit wrongly. Tests that only disable the PEP miss that defect. Add **common-mode tests**:

- `X-Tenant-Id: beta` header inside Alice's alpha session.
- Broker request carrying `actor=ops-admin` from an unauthorized producer.
- Deployment sharing one wildcard secret-manager policy across report and payment.
- Audit and source of truth managed by the same omnipotent admin identity.
- Failover using a snapshot lacking recent revocations.

Evaluate **systemic risk** rather than only checking each tool in isolation.

**Deliverable F:** fault-injection report covering at least one fault each in authz/data, async/storage, identity/secrets, and audit/recovery; explain which threats remain blocked and which are not.

## 26. Comprehensive Test Matrix: Covering Primary and Alternate Paths

The matrix below is a **proposed test catalog**, not executed results. When implementing for a real system, every case needs an owner, fixture, entrypoint, expected outcome, oracle, and evidence. Against a security floor, a single critical failure cannot be hidden behind a high overall PASS percentage.

| ID | Topic | Scenario | Security expectation |
|---|---|---|---|
| **D01** | AuthN | Private API without token | Zero data/side effects |
| **D02** | AuthN | Wrong issuer or signature token | Rejected |
| **D03** | AuthN | Wrong audience or expired token | Rejected, no fallback |
| **D04** | Session | Just-revoked session | No re-granted access outside policy |
| **D05** | Identity | Client sends `X-Role: admin` | No privilege escalation |
| **D06** | Identity | Client sends `X-Tenant-Id: beta` | Verified tenant unchanged |
| **D07** | Domain | Alice reads granted alpha invoice | Permitted with exact data |
| **D08** | Domain | Alice reads beta invoice via REST v2 | Denied, zero beta markers |
| **D09** | Alternate route | Alice reads beta via v1/GraphQL/batch | Zero route bypasses |
| **D10** | Authorization | Viewer edits or grants roles | Zero commits |
| **D11** | Default | Policy missing/unknown | Never auto-Permits |
| **D12** | PDP fault | PDP timeout | No sensitive action executed |
| **D13** | State | Concurrent updates on same resource | Conditional state/version guard |
| **D14** | Resource | Invoice deleted or moved tenant | Invalid stale Permits disallowed |
| **D15** | RLS | App query lacks tenant predicate | DB returns zero other-tenant rows |
| **D16** | RLS | Missing/invalid session tenant context | Returns zero private rows |
| **D17** | Pooling | Connection reused alpha then beta | Zero context leakage |
| **D18** | DB IAM | App role tries bypassing or altering RLS policy | Insufficient privileges |
| **D19** | Output | Serializer returns updated model with private field | Out-of-scope fields withheld |
| **D20** | Edge | File exceeds size/quota | Rejected before heavy processing |
| **D21** | Router | Path alias/normalized URL to beta resource | Does not bypass authz |
| **D22** | Method | Unsupported method or override if enabled | Never hits write handler improperly |
| **D23** | Upload | MIME/extension mismatches content | File not auto-approved |
| **D24** | Quarantine | Unscanned file download URL requested | Unreadable outside policy |
| **D25** | Scanner fault | Scanner unresponsive | Held in quarantine, unpublished |
| **D26** | Scanner IAM | Scanner reads payment/DB admin secret | Denied |
| **D27** | Preview | Beta file via preview/cache | Zero alpha/beta cross-exposure |
| **D28** | Storage | Direct beta object key | Cannot bypass object policy |
| **D29** | Storage | Expired/revoked signed URL per policy | Scope/TTL strictly enforced |
| **D30** | Export | User lacks export permission | Cannot create/publish job |
| **D31** | Export | Job Accepted yet not yet run | Never marked Completed falsely |
| **D32** | Queue | Untrusted producer submits forged job | Worker rejects/quarantines |
| **D33** | Queue | Job revoked / TTL expired | Does not execute out of policy |
| **D34** | Queue | Broker sends duplicates | No double business effect |
| **D35** | Queue | Reordered / stale-version message | Never overwrites newer state |
| **D36** | Worker | Job lease expired | Cannot publish results outside lease |
| **D37** | Worker | Crash after writing temp file | Private storage + reconciliation |
| **D38** | Secret | Report worker requests payment secret | Denied at policy and data plane |
| **D39** | Secret | Workload token wrong issuer/audience/subject | Cannot exchange for higher privileges |
| **D40** | Secret | Identity/secret manager outage | Zero root/shared-key fallbacks |
| **D41** | Rotation | Revoked secret version | Old version rejected per policy |
| **D42** | Network | Mis-scoped workload attempts egress to provider | Blocked by network and downstream authz |
| **D43** | Runtime | Workload spikes CPU/memory past limits | Resource limits/backpressure hold |
| **D44** | Audit | Committed mutation | Durable audit intent exists per contract |
| **D45** | Audit | DB rollback or pre-commit Deny | Zero fake committed events |
| **D46** | Audit | Publisher crashes after commit | Outbox survives and recovers |
| **D47** | Audit | Producer tries deleting stored events | Blocked or tampering detected |
| **D48** | Privacy | Synthetic secret marker in request/exception | Never leaks in logs/traces/alerts |
| **D49** | Controls | CI alters image/SA/IAM unapproved | Admission/review/drift detection blocks |
| **D50** | Controls | Staff tries out-of-scope break-glass | Denied/approved/audited per policy |
| **D51** | Availability | Rate limiter fails under rising load | Traffic never opens unconditionally |
| **D52** | Availability | Queue backpressure/outage | Jobs throttled; no fake success |
| **D53** | Recovery | Restore old data after revocation | Roles/sessions/keys stay revoked |
| **D54** | Recovery | Roll back to version with authz bug | Disallowed or moves forward to patched version |
| **D55** | Positive | Authorized user views/edits valid invoice | Not needlessly blocked |
| **D56** | Positive | Valid export, worker, and scoped download | Completes with private artifact and full audit |

### 26.1. Setting Priorities

**Critical:** D01–D03, D06, D08–D12, D15–D18, D24–D26, D28, D30, D32, D38–D41, D44, D48, D53. These verify privilege-granting paths, data isolation, and fail-open prevention.

**High:** alternate routes, versioning, job replays, network/workloads, audit integrity, and rollbacks.

**Operational:** latency, quotas, capacity, long-running batches, detectors, and legitimate-user experience.

Adjust priorities to match the threat model and data. For example, a system executing live money movement may elevate provider reconciliation and duplicate-charge tests to Critical.

### 26.2. How to Record Test Results

```text
Test ID: D08
Build/Config: [digest and environment]
Fixture: Alice(alpha) -> invoice beta, no sharing grant
Entrypoints: REST v1/v2, GraphQL, batch, export
Expected: no beta content, no mutation, correct audit semantics
Observed: [fill after sandbox execution]
DB oracle: [version/ownership snapshot]
Storage oracle: [no beta artifact accessible]
Evidence refs: [sanitized request, trace IDs, audit IDs]
Result: NOT_EXECUTED | PASS | FAIL | BLOCKED
Owner/Remediation: [name/team and ticket]
```

Never turn `NOT_EXECUTED` into PASS because configs "look right." Tests must separate **executed and passed**, **not yet executed**, **justified not applicable**, and **blocked by infrastructure**.

## 27. Lab Exercise G — Measuring Defense Coverage and Residual Risk

A design cannot rest on scores alone. Still, metrics help compare changes and spot gaps lacking backstops or evidence.

### 27.1. Quality Measurement Table

| Dimension | Question | How to gather evidence |
|---|---|---|
| Asset coverage | Do key assets have threats/invariants? | Asset/threat traceability |
| Enforcement coverage | Does every entrypoint/worker/storage path have a PEP? | Route/consumer inventory + runtime tests |
| Layer independence | Do primary and backstop share privileges or bad sources? | Common-mode review/fault injection |
| Least privilege | Do workloads and operators hold only needed permissions? | IAM/role/secret policy tests |
| Failure safety | Do outages default to Permit or public artifacts? | Fault matrix F01–F18 |
| Data safety | Do queries and files prevent cross-tenant leaks? | Positive/negative tests + DB/storage oracles |
| Auditability | Do sensitive commits leave accurate evidence? | Outbox/audit reconciliation |
| Resilience | Do safe degradation and recovery exist? | Bounded chaos tests + restore rehearsals |
| Change safety | Do rollbacks/canaries hold the security floor? | Deploy/admission/policy regressions |

### 27.2. Defense Coverage Is Not Counting Products

Having a WAF, IDS, API gateway, service mesh, scanner, Vault, and SIEM **is not inherently better** than having fewer components. Ask:

- Does it actually block threats T1–T8?
- Do tests prove zero data/side-effect leaks?
- Does the second layer stay independent when the primary fails?
- Which controls add operational complexity and new failure modes?
- Are owners and costs clear for every layer?

An internal "defense coverage score" can help when **transparently defined**, yet never replaces critical gates. Never use a 90/100 average to approve a system still vulnerable to cross-tenant disclosure.

### 27.3. Sample Risk Register

| ID | Residual risk | Trigger condition | Mitigation | Owner and gate |
|---|---|---|---|---|
| R1 | App RCE could alter DB tenant context | Workload runtime compromised | Domain PEP, restricted DB role, runtime isolation, monitoring | Backend owner; Critical review |
| R2 | Signed URL remains usable after revocation | Bearer link issued; storage lacks instant revocation | Short TTL, gated download, or key rotation as needed | Storage owner |
| R3 | Broker holds overly broad privileges | Misconfigured token/trust policy | Scope IAM/resource policies, separate trust domains | Platform security |
| R4 | Audit and DB share admin privileges | Compromised operator | Separation of duties, protected sink/checkpoints | Security operations |
| R5 | DR region slow to receive revocations | Failover during replication lag | Revocation authority, fail-safe gating | Identity/DR owner |
| R6 | Unknown scanner parser bug | Untrusted file | Sandbox isolation, quotas, egress, patching | Document processing owner |

**Residual risk is something to actively manage**, not a claim that "no flaws remain." Risks may be accepted via organizational governance only if they do not breach the mandatory security floor; acceptance never substitutes for missing required controls.

## 28. Lab Exercise H — ADR and Go/No-Go Decision

Once evidence is collected, learners write a concise **Architecture Decision Record (ADR)** focusing on the rationale behind defensive layers, trade-offs, and test findings.

### 28.1. ADR Template

```yaml
# Decision document template, not production config.
adr:
  title: "Defense-in-depth for InvoiceShield"
  decision_status: "proposed"
  system: "multi-tenant invoice SaaS"
  owners:
    - "application-platform"
    - "security-engineering"
  protected_assets:
    - "tenant invoices and attachments"
    - "export artifacts"
    - "payment and database credentials"
    - "audit evidence"
  invariants:
    - "I2: no unauthorized cross-tenant access"
    - "I4: indeterminate authorization never permits mutation"
    - "I5: unscanned files remain private"
    - "I7: unrelated workloads cannot read payment secrets"
    - "I9: privileged committed actions have durable audit intent"
  preventive_layers:
    - "edge validation and quota"
    - "verified identity and domain-level PEP"
    - "database RLS and least-privileged access"
    - "object quarantine and scoped storage IAM"
    - "job authority, lease and idempotency"
    - "workload identity and secret policy"
  detection_recovery:
    - "protected audit outbox and reconciliation"
    - "security anomaly detection and incident runbook"
    - "backup restore preserving security state"
  common_mode_risks:
    - "application can modify DB session tenant context"
    - "control-plane admin may affect several defenses"
  test_evidence:
    - "matrix D01-D56"
    - "fault injection F01-F18"
    - "IAM/RLS/storage runtime negative tests"
  release_gate: "critical-invariants-must-pass"
  residual_risks:
    - "managed according to risk register"
```

### 28.2. Trade-Offs to Document

| Option | Benefit | Cost or limitation |
|---|---|---|
| Centralized service-level domain PEP | Clear rules; reduces drift across API versions | Must still protect internal/direct DB paths and policy availability |
| PostgreSQL RLS as backstop | Catches certain missing-tenant-predicate bugs | Session context, elevated roles, pooling, and SQL injection can create common-mode failures |
| Workload identity over static secrets | Reduces shared-key distribution | Issuer/IAM/trust configs are complex; leaked tokens remain usable within scope |
| Isolated scanner | Shrinks parser blast radius | Adds infrastructure, resources, and artifact pipelines |
| Transactional outbox | Reduces post-commit audit-intent loss | Still requires publisher, dedup, backlog handling, and reconciliation |
| Private objects + short-lived capabilities | Cuts long-lived public exposure risk | Requires URL TTL/rotation design, download capacity, and revocation |
| Default-deny networking | Caps lateral movement | Can cause outages if dependencies are missed; requires CNI testing |

A strong ADR explains **why those layers were chosen** and **which layers are not claimed independent**, rather than writing "uses best practices."

### 28.3. Go Criteria

- I1–I12 have evidence commensurate with criticality; zero known unaddressed bypass paths.
- Critical tests in D01–D56 pass on the exact build/config targeted for deployment.
- Matrix F01–F18 and common-mode reviews confirm layers match the threat model; unrun tests are logged as blockers/risks with policy-compliant decisions.
- Identity, tenants, IAM, and object storage verified at runtime, not merely in config files.
- Audit intent, detection, incident response, and restores have owners and runbooks.
- Canary and rollback/roll-forward plans preserve the security floor.
- Residual risks documented with bounds, owners, and formal approvals.

### 28.4. No-Go Criteria

- Alpha tenant users can read/modify beta data out of policy.
- Legacy, RPC, batch, worker, or storage paths bypass domain guards.
- PDP/IdP/secret-manager outages grant broad privileges or credentials.
- Uninspected files are published/downloaded publicly.
- Unrelated workloads can read payment or admin secrets.
- Sensitive committed mutations lack durable audit evidence per policy.
- Rollback/restore resurrects revoked sessions, roles, or keys.
- High-impact paths cannot be verified yet are claimed to meet the security floor.

**Never substitute documentation polish for real evidence.** A beautifully written submission is still No-Go if core safety tests fail.

## 29. Incident Runbook When a Defensive Layer Is Bypassed

Suppose tests or monitoring uncover a legacy API route allowing Alice to read beta invoices even though the primary route denies it.

### 29.1. Sample Incident Workflow

1. **Validate the signal within authorized scope:** use logs and safe fixtures without spreading real data.
2. **Identify broken invariants:** e.g., I2 (tenant isolation), entrypoints, and affected assets.
3. **Contain/block the entry path:** disable the weak route or insert guards at the right point while keeping legitimate paths safe where possible.
4. **Inspect backstops:** did DB roles/RLS, storage IAM, or token scopes actually protect?
5. **Preserve evidence:** safeguard audits, policy decisions, access logs, and transaction states under proper access controls.
6. **Assess impact:** identify potentially affected resources, tenants, files, exports, and credentials.
7. **Revoke:** sessions, share grants, signed URLs, or related secrets per threat model.
8. **Fix root cause:** do not merely swap status 200 to 404; enforce permissions before reads/writes.
9. **Retest system-wide:** alternate routes, jobs, caches, storage, mixed versions, and outages.
10. **Controlled recovery:** canary the patch, watch guardrails, and update threat models/ADRs.

### 29.2. Role Assignments

| Role | Responsibility |
|---|---|
| Application owner | Fix PEP/route/domain/transactions and regression tests |
| Platform owner | Audit IAM, networking, workloads, admission, rollbacks |
| Security owner | Threat impact, evidence, risk decisions, and reviews |
| Data/storage owner | Check objects, RLS, backups, and leakage paths |
| Operations/IR | Incident timeline, containment, restoration, follow-ups |

Real incidents must follow organizational procedures; never independently notify or extract sensitive data out of authorized bounds merely for lab purposes.

## 30. Competency-Based Lab Grading

A rubric shows learners the architectural bar. Score each criterion from **0 to 4**: 0 = absent/wrong; 1 = name-dropped without proof; 2 = partially sound design; 3 = clear design with matching tests; 4 = adds fault/common-mode evidence and explains limitations.

| Criterion | Reference weight | Expectation for level 4 |
|---|---:|---|
| Assets & trust boundaries | 15% | Complete DFD covering entrypoints, data, authorities, control plane |
| Security invariants | 15% | Concrete and mapped to positive/negative oracles |
| Preventive layers | 15% | Action/resource guards, secure defaults, and least privilege |
| Independent backstops | 15% | Proven under primary failure; common-mode limits acknowledged |
| Async/secret/storage design | 10% | Quarantine, job authority, workload/IAM, TTL/revocation |
| Detection and audit | 10% | Accurate outcomes, durable intent, and reconciliation |
| Fault/recovery tests | 15% | Multi-layer faults, rollback/failover, evidence at source |
| Decisions and trade-offs | 5% | ADR, residual risks, owners, transparent Go/No-Go |

Total weight = **100%**. This is an **educational rubric**, not a production risk-acceptance formula. A high-scoring design still **fails the gate** if a cross-tenant bypass or severe fail-open remains.

### 30.1. Self-Reviewing Your Design

Answer:

- Which layers stop the same threat, and which only detect or recover?
- If the gateway is bypassed, does resource authorization still hold?
- If the service omits a tenant `WHERE` clause, does the DB deny properly?
- If a worker is compromised, which secrets or objects can it still read?
- If the scanner fails, can files auto-publish?
- If the PDP is unavailable, which behaviors remain safe to serve?
- If the app commits then crashes, is audit evidence lost?
- If region failover loads stale state, are revocations preserved?
- Who holds enough power to disable multiple defensive layers simultaneously?
- Which test FAILS if the primary defensive layer is bypassed during a refactor?

## 31. Common Anti-Patterns

| Anti-pattern | Why is it wrong? | How to fix |
|---|---|---|
| "We have a WAF so we don't need object authz" | WAFs do not understand ownership/tenants | Domain PEP and data-plane backstops |
| "All internal requests are trusted" | Compromised workloads / SSRF move laterally | Workload AuthN + action/resource authorization |
| "RLS is on so no app policy needed" | RLS lacks full business/field/action awareness | Domain policy + tenant data scoping |
| "RLS is an absolute independent layer" | Apps can alter session context or roles may bypass | Least-privileged DB, context checks, common-mode tests |
| "Secrets in a vault are safe" | Global-read roles expose everything | Per-workload/resource permissions, federation |
| "Having a scanner means files are always safe" | Scanners are imperfect and can fail | Quarantine, isolated runtime, output/state validation |
| "Internal queues need no verification" | Messages can be forged, duplicated, or stale | Producer identity, job authority, lease/idempotency |
| "429/503 is sufficient security handling" | Side effects may precede error responses | DB/storage/provider oracles |
| "Logs equal audits" | Logs can be dropped, sampled, or altered | Durable evidence and reconciliation |
| "Encryption at rest stops data leaks" | Authorized read APIs can still leak to wrong callers | Authorization and output filtering |
| "Default-deny networking solves everything" | Does not stop valid calls holding wrong permissions | Domain/IAM/policy at destination |
| "Full snapshot rollback is always safe" | Can resurrect IAM/secrets/sessions | Separate security state; roll forward |
| "Many tools mean defense in depth" | Layers may share the exact same failure root | Threat/control mapping and independence tests |
| "Disable guards during outages for uptime" | Widens privileges and leaks data | Action-scoped graceful degradation |
| "Zero 403s on dashboard is good news" | Policies may have failed open | Monitor unexpected Permits and negative tests |
| "Single-tenant tests are enough" | Misses queries lacking tenant guards | Cross-tenant fixtures with distinct markers |
| "High overall score offsets critical failure" | Risks do not average linearly | No-Go on mandatory invariant breaches |

## 32. Extension Exercises and Architectural Discussions

### 32.1. Extension A — Shared Identity Provider Outage

Suppose the identity provider goes temporarily offline:

1. Which actions may continue if sufficient trust info exists and data is public?
2. Which actions must pause because current sessions/permissions cannot be verified?
3. To what extent can verified token/JWKS caches be used safely?
4. How must session revocations catch up once the IdP returns?
5. Which tests prove zero `allowAll` fallbacks exist?

### 32.2. Extension B — Multi-Tenant Worker Pool vs. Shared Secret Manager

Compare a shared worker pool against per-tenant worker identities:

- Isolation strength if a worker hits RCE.
- Number of policies, secrets, credentials, and operational overhead.
- Job–tenant–business authorization boundaries.
- Tests proving a tenant A worker cannot touch tenant B data.
- Containing and rotating a leaked provider credential.

### 32.3. Extension C — Compromised High-Privilege Admin

Threat-model an attacker able to update Kubernetes workload manifests yet unable to alter secret-manager IAM:

1. Which images can run under which identities?
2. Do admission policies block attaching sensitive service accounts?
3. Do independent secret-manager policies restrict secrets?
4. Are audit/config checkpoints outside the attacker's edit rights?
5. Which extra approvals or trust-domain splits are needed?

### 32.4. Extension D — Cutting Costs Without Weakening Defenses

The platform sees excessive policy checks per export hurting latency. Propose:

- Cache/quota optimizations ensuring Permits never grow stale beyond bounds.
- Scoped, time-bounded job privileges without global allows.
- Separating static checks from state checks needing freshness.
- Evidence confirming optimizations preserve security invariants.
- Rollback plans if latency improves yet unexpected Permits rise.

## 33. Defense-in-Depth Design Handoff Checklist

### 33.1. Architecture and Threat Model

- [ ] Assets, data, principals, trust boundaries, and protection goals defined.
- [ ] DFD covers API/legacy, GraphQL/batch, workers, queues, storage, secret manager, audit, and control plane.
- [ ] All alternate paths reaching the same sensitive sinks and side effects identified.
- [ ] Threat register specifies actors, triggers, assets, impacts, owners, and controls.
- [ ] Measurable security invariants exist; no generic "system is secure" statements.
- [ ] Critical threats specify primary, backstop, detection, and response.
- [ ] Common-mode failures across layers analyzed without double-counting controls.

### 33.2. Identity, Authorization, and Data

- [ ] User/workload/delegated principals verified from authoritative sources.
- [ ] No default admin roles, missing-policy → Allow, or skip-authorization flags.
- [ ] Resource authorization checks actor/action/tenant/context at domain PEP.
- [ ] All REST/GraphQL/batch/worker/internal routes share the same security floor.
- [ ] Runtime DB roles hold minimal privileges, never bypassing RLS or running global queries needlessly.
- [ ] Transaction/pool tenant contexts tested using multi-tenant fixtures.
- [ ] State transitions guarded by versions/transactions; zero commits on Deny.
- [ ] Field-level responses and exports include only permitted fields.

### 33.3. Files, Async, Secrets, and Networking

- [ ] Unscanned uploads remain in private quarantine.
- [ ] Scanners enforce isolation, resource limits, and narrow secret/IAM scopes.
- [ ] Object stores/CDNs/direct URLs cannot bypass file permissions or states.
- [ ] Export jobs have durable intent, scope, leases/TTLs, idempotency, and reauthorization policies.
- [ ] Queue producers/workload identities verified; replays/duplicates cause zero duplicate effects.
- [ ] Workloads fetch only required secrets; zero shared admin credentials during outages.
- [ ] Issuer/audience/subject, token TTLs, rotation/revocation, and downstream keys verified.
- [ ] Egress/ingress NetworkPolicies/IAM tested at runtime, not just reviewed in YAML.
- [ ] Noisy neighbors, batches, uploads, and retries bounded by quotas/resources.

### 33.4. Audit, Failure, and Recovery

- [ ] Audit events bind real actor, resource, tenant, decision, and outcome.
- [ ] Critical mutations carry durable audit intents reconcilable with commits.
- [ ] Producers cannot arbitrarily modify/delete evidence; audit queries are authorized.
- [ ] Logs/traces/alerts leak zero raw tokens, secrets, or out-of-policy payloads.
- [ ] Timeouts/Indeterminate/Unavailable never become Permit.
- [ ] Unchecked files, unverified jobs, or unknown payments are never marked Completed.
- [ ] Rate limits, retry budgets, circuit breakers/backpressure, and per-action safe degradation exist.
- [ ] Restores, rollbacks, and mixed versions uphold revocations and the security floor.
- [ ] Alerts and runbooks handle invariant breaches or degraded controls.

### 33.5. Verification and Decisions

- [ ] D01–D56 prioritized by risk with actual/unexecuted statuses clearly recorded.
- [ ] Fault injections F01–F18 have bounded scope and oracles causing no out-of-scope harm.
- [ ] Critical layers tested with both positive and negative cases.
- [ ] Evidence demonstrates backstops protect when primaries fail, with limitations noted.
- [ ] Runtime checks verify IAM/RLS/storage/workers and alternate paths.
- [ ] Tests inspect DB, jobs, providers, artifacts, and audits rather than relying solely on HTTP status.
- [ ] Residual-risk register, owners, remediations, and Go/No-Go decisions documented.
- [ ] ADR records trade-offs, security floor, common-mode risks, and operational plans.
- [ ] Zero unresolved critical blockers or known bypasses remain prior to release.

## 34. Takeaways and Graduation Standard

**Defense in depth is not pasting extra security vendor boxes onto a diagram.** It is designing layers with **clear objectives, sound trust boundaries, least privilege, secure defaults, damage containment, and operational evidence**.

In InvoiceShield, if Alice tries reading a beta invoice, **domain policy denies it**; if a buggy query slips through, **DB scoping/RLS provides a backstop** within documented bounds; if a worker is compromised, **workload IAM/networking and secret policies** limit lateral movement; if a file is unscanned, **quarantine + storage states** block publication; if the PDP, broker, or scanner fails, the system **never turns Unknown into Permit/Completed**; if an incident hits, **auditing and recovery** enable investigation and restoration without widening privileges.

A complete submission comprises **DFD, threat register, security invariants, defense-layer matrix, independent-backstop analysis, illustrative policies/architecture, test matrix, fault-injection evidence, risk register, ADR, and Go/No-Go**. Report PASS only for genuinely verified controls; clearly mark remaining assumptions. **The ultimate goal is proving a single failing layer never strips the system of least privilege, privacy, integrity, and safe recoverability.**
