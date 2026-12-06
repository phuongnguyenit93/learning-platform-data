# Audit Access Controls

**Audit access controls** (*audit access permissions*) are the set of rules determining **who can view, query, download, share, manage, or delete which audit records**, under what circumstances, and at what level of detail. In an OAuth 2.0 system, audits help investigate access token issuance, introspection, access denials, revocations, and privilege usage. However, audits themselves can become a **leak source for identities, user–application relationships, permission metadata, or even credentials** if log viewers hold overly broad privileges.

The lesson **"Audit Access Controls"**, in the **Privacy** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, focuses on designing **audit reading and operational access controls** for systems using **opaque access tokens in OAuth 2.0**. The Authorization Server (AS) issues and manages tokens; the Resource Server (RS) typically verifies via **RFC 7662 introspection**. Audits record **events and decisions**, while audit access controls determine **who is allowed to learn those events**. Learners will connect audit authorization with scope, audience, issuer, tenant, expiration, revocation, caching, fault tolerance, data minimization, and incident response.

> **Core principle:** **Being permitted to call an API does not mean being permitted to read that API's audits.** An access token with `scope=orders:read` does not automatically grant permission to inspect authentication histories of all Orders users. Someone permitted to read audits is likewise not automatically permitted to see **raw access/refresh tokens, client secrets, detailed PII, other tenants' data, or the entire AS record set**. Rights to **view, search, export, administer configs, delete, and perform emergency access** must be granted and enforced separately.

## 1. What is auditing in an OAuth 2.0 architecture?

An **audit event** is a structured record describing a security action or decision that occurred: who/what requested it, which system handled it, when, with what outcome, and which investigative reference can be used.

Example events:

| Source | Event | Investigative question |
|---|---|---|
| **AS token endpoint** | `oauth.token.issued` | Which client received a token, via which grant, for which audience/scope? |
| **AS token endpoint** | `oauth.token.denied` | Why was a token issuance request rejected? |
| **AS introspection** | `oauth.introspection.completed` | Which RS queried token status, and into which outcome group did it fall? |
| **AS revocation** | `oauth.token.revoked` | Which token/grant was invalidated, by whom or which policy? |
| **RS authentication** | `api.auth.verified` | Did the token pass `active`, issuer, audience, and expiry checks? |
| **RS authorization** | `api.authz.denied` | Which scope or ACL permission was missing? |
| **BFF/session service** | `session.revoked` | Which session was closed, and via which mechanism? |
| **Client registry** | `oauth.client.disabled` | Who changed the state of an OAuth client? |
| **Audit service** | `audit.record.viewed` | Who just viewed an audit record? |
| **Audit service** | `audit.export.created` | Who exported an audit batch outside the system? |

**Audits are not the entire application log.** Audits are typically structured for accountability, privilege tracing, and integrity protection. Debug logs may contain stack traces, request details, and data unsuitable for disclosure to audit readers.

### Two independent questions

1. **Are events recorded?** This concerns event design, pipeline reliability, and retention.
2. **Who is allowed to read events?** This concerns access controls, querying, granularity, data exports, and monitoring reading behavior.

A system with thorough event logging yet a dashboard letting every developer view every tenant's `sub` **still has a severe privacy flaw**.

## 2. Why do opaque tokens relate directly to audit privacy?

An **opaque access token** does not self-describe its contents to the RS. The AS typically maintains a mapping between a random handle and metadata such as client, subject, scope, audience, expiry, and revoked status. The RS calls **RFC 7662 introspection** to obtain conclusions about the token.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant R as Resource Server
    participant A as Authorization Server
    participant L as Audit Pipeline
    participant V as Người đọc audit
    C->>R: Authorization: Bearer opaque-T
    R->>A: Authenticated POST /introspect token=T
    A-->>R: active, scope, aud, exp (metadata theo quyền)
    A->>L: Event introspection outcome (không raw T)
    R->>L: Event authorization decision (không raw T)
    V->>L: Yêu cầu xem lịch sử theo quyền
    L->>L: Xác thực, RBAC/ABAC, tenant, masking
    L-->>V: Chỉ event/field được phép
```

Introspection events may **exclude raw tokens** yet still reveal:

- Which user (`sub`) relates to which client/application.
- Sensitive scopes like `payments:write` or `admin:read`.
- Audiences/APIs the organization uses.
- Access frequency, timing, and regions.
- Revoked/active decisions, session, or client status.
- Relationships between a customer and tenants/partners.
- Correlation fingerprints allowing multiple requests to be linked.

**Hiding raw tokens solves only part of the risk.** Audit privacy requires **controlling who reads metadata**, not merely hiding credential strings.

## 3. "Audit access controls" is not the OAuth scope of the token being checked

Distinguish four permission layers:

| Layer | Decision | Example |
|---|---|---|
| **Token issuance policy at AS** | Which rights is the client/user granted in a token? | `orders:read` |
| **Token validation at RS** | Is the access token active, matching issuer/audience/exp? | `active:true` + `aud=orders-api` |
| **Business authorization at RS** | Is the principal allowed to view the business resource? | User A reads only orders in tenant A |
| **Audit access authorization** | Is the investigator allowed to read which events/fields? | Tenant support views its own tenant's events without seeing raw PII |

An employee allowed to call Orders API with a token holding `orders:read` **does not mean** they hold `audit:read`.

An employee granted `audit:read` (if the system uses OAuth scopes for the audit API) **is still not automatically permitted** to view every event: the audit service must enforce **tenant, event classification, purpose, resource ownership, row-level, and field-level authorization**.

**OAuth scope is one condition, not the entire audit access decision.** Never use `active:true` as a reason to automatically open audit screens.

## 4. Assets to protect inside audits

| Data | Risk if viewed unauthorizedly | Suggested policy |
|---|---|---|
| Raw access token | Bearer replay while valid | **Do not collect / do not disclose** |
| Raw refresh token | Can mint new tokens if eligible | **Do not collect / do not disclose** |
| Client secret/private key | Impersonate client / read secrets | **Do not collect / do not disclose** |
| RS introspection credential | Read token metadata via AS if leaked | **Do not collect / do not disclose** |
| `sub` / user ID | Link behavior per user | Pseudonymize or provide strictly per duty |
| Email, username | Direct PII | Avoid in audits by default |
| `client_id` | Customer–app/partner relationships | Display under control |
| `scope` | Permission structure and activity | Strictly matching role/target |
| `aud` / API name | Service topology, accessed resources | Limit by resource/tenant |
| `issuer` | Trust domain/identity provider | Needed for correlation yet protect by tenant |
| `exp` and `revoked_at` | Window when credential was usable | Strictly per audit duty |
| Keyed token fingerprint | Links events using the same token | Limit retention/search and permissions |
| IP, user-agent, device ID | Can identify/locate behavior | Classify as PII, minimize |
| Detailed failure reasons | Exposes policies or threat signals | Separate internal fields from support fields |
| Audit reader identity | Who accessed sensitive data | Audit access to audits; restrict readers |

**Not all metadata needs to be treated like a login secret**, yet metadata can still be **personal data or sensitive internal security info**. Access policies must rest on real risk and organizational requirements.

## 5. Identifying actors: who may need to read audits?

A production system typically has several groups with distinct duties:

- **Security analyst / SOC:** Investigates signs of token abuse, credential compromise, or AS/RS anomalies.
- **Incident responder:** Temporarily needs broader scope during an approved incident.
- **Tenant administrator:** Views events belonging to managed tenants and only permitted fields.
- **Customer support:** Assists customers on specific cases, typically needing status/category rather than full PII.
- **Developer / SRE:** Diagnoses timeouts, cache misses, config errors; usually needs no direct user identity.
- **Privacy/compliance officer:** Reviews purpose, retention, and access-history reports, typically under separate workflows and scope.
- **Internal auditor:** Reviews control evidence and relevant records, typically read-only with controlled exports.
- **External auditor/partner:** Sees only data per contract, duration, and granted scope.
- **Service account:** Pipelines or analytics tools with narrow machine-to-machine read rights, restricted bulk export.
- **End user / data subject:** May have a channel to access a subset of data about themselves per product and applicable law; **never directly queries internal audit stores**.
- **Platform administrator:** Manages audit infrastructure yet **does not automatically gain permission to view sensitive contents**.

### Questions to answer before granting access

**Who?** Principal authenticated from a trusted IdP/workload identity.

**Why?** Business purpose: handling tickets, investigation, auditing, operations.

**What to read?** Tenant/issuer/event/time range/field/classification.

**For how long?** Standing access or just-in-time; duration and reviews.

**Can data leave?** UI views, API queries, file exports, forwarding, downloads.

**Who monitors that action?** Access-to-audit events, alerts, and reviews.

## 6. Least privilege, need-to-know, and separation of duties

**Least privilege:** grant only the minimum permissions required for the current duty.

**Need-to-know:** even with role-based permissions, disclose only data matching **purpose and case**.

**Separation of duties (SoD):** one person should not be able to create, conceal, edit, and delete evidence of their own actions without independent controls.

| Capability | Should be separated from which right? | Why |
|---|---|---|
| View redacted events | Manage retention/delete events | Investigators cannot erase evidence themselves |
| View sensitive fields | View aggregate dashboards | Keep PII closed to general operators |
| Create exports | UI view only | Exports create high-risk copies |
| Set retention policies | Arbitrary un-audited deletion/retention edits | Prevent improper destruction |
| Place legal holds | Data destruction actions | Requires separate workflow/authority |
| Administer roles | Self-approving own permissions | Curb self-escalation |
| Disable clients/revoke tokens | Access/modify audits of that action | Preserve evidence |
| Break-glass | Approving and closing the case | Requires independent post-use review |

**"Read-only database access" is not automatically safe.** A `SELECT * FROM audit_events` can still leak millions of events across many tenants. Operators with raw query rights must be treated as sensitive privileges.

## 7. Permission model: RBAC combined with ABAC

**RBAC** decides by role: `security_analyst`, `tenant_support`, `auditor`, `audit_admin`.

**ABAC** adds attributes of principal, resource, action, and context:

| Group | Attributes | Example |
|---|---|---|
| Principal | `role`, `tenant_memberships`, `team`, `clearance`, `auth_strength` | Support belonging to tenant A, MFA satisfied |
| Resource (audit event) | `tenant_id`, `issuer_id`, `classification`, `event_type`, `subject_ref` | Tenant B event, restricted tier |
| Action | `view`, `search`, `export`, `view_sensitive`, `change_retention` | Bulk export |
| Context | `purpose`, `ticket_id`, `time_window`, `device_trust`, `expires_at` | Ticket INC-238, valid 30 minutes |

A policy might be:

```text
ALLOW audit.search if:
    principal authenticated
    AND principal has "audit.search" capability
    AND requested tenant is in principal.allowed_tenants
    AND requested time range within role limit
    AND purpose is approved for classification
    AND scope of returned rows and fields is constrained server-side
```

**Never trust `tenant_id` or `role` sent by the browser** unless verified via identity/session and policy services.

### Why are both RBAC and ABAC needed?

Pure RBAC can create "generic support roles" seeing far more than necessary. ABAC ties access to **tenant, case, deadline, sensitivity, and purpose**. Conversely, overly complex ABAC becomes error-prone without policy-as-code, tests, and deny-by-default.

## 8. Suggested permission matrix by role

This is a **design example**, not a standard OAuth role list or legal requirement.

| Actor/role | View summary | Search events | View approved PII | Export | Configure retention |
|---|---|---|---|---|---|
| `tenant_support` | Within tenant and ticket | Case/time limited | Not by default | No | No |
| `tenant_admin` | Within tenant | Bounded | Depends on data type | May require approval | No |
| `service_sre` | Metrics/system outcomes | By service, redacted data | Not by default | Not by default | No |
| `soc_analyst` | Granted investigation scope | Yes, by purpose | JIT/approval if sensitive | JIT/approval | No |
| `incident_responder` | Incident scope | Yes, short-lived | Break-glass/JIT with audit | Per incident policy | No |
| `internal_auditor` | Granted reports | Bounded | Per audit requirement | Controlled | No |
| `privacy_officer` | Privacy oversight | Per case/policy | May need per duty | Per procedure | Can propose, not self-apply |
| `audit_platform_admin` | Pipeline health | Operational metadata | Not by default | Not by default | Via change/approval |
| `external_auditor` | Only prepared reports | Cannot query entire store | No | De-identified exports | No |
| `service_account` | Only declared services/reports | Fixed query limits | Not by default | No/separate privilege | No |

**Never grant global `audit:*` to every administrator** just because they operate the AS. Infrastructure admin rights and **rights to read user-behavior data** should overlap as little as architecture permits.

## 9. Permissions must be per-action, not a single `can_read_audit` flag

An audit API has multiple actions with very different consequences:

| Action | Primary risk | Control level |
|---|---|---|
| `audit.summary.read` | Viewing group counts | RBAC/tenant filter, aggregate thresholds |
| `audit.events.search` | Filtering detailed history | ABAC, time range, pagination, query budget |
| `audit.event.read` | Reading one record | Per-record authorization |
| `audit.fields.sensitive.read` | Viewing PII/security details | Clearance + purpose + JIT/approval |
| `audit.subject.timeline.read` | Building one person's history | Purpose/ticket bounds, anti-profiling |
| `audit.events.export` | Creating bulk copies | Separate permission + approval + watermark/TTL |
| `audit.export.download` | Receiving generated file | Re-check permissions at download, short expiry |
| `audit.subscription.create` | Continuous event streams | Limit scope, tenant, sink |
| `audit.policy.update` | Changing rules/retention | SoD, approval, change audit |
| `audit.records.delete` | Deleting data per policy | Separate retention/erasure workflow |
| `audit.legal_hold.manage` | Retaining data past normal schedule | Authorized role, legal review |
| `audit.break_glass.activate` | Temporary privilege elevation | MFA, reason, TTL, independent review |

**Never treat querying one record and downloading 10 million records as the same risk level**, even if both APIs ultimately return JSON.

## 10. Audit access controls must exist at all three layers

A UI that merely hides an "Export" button does not stop users from calling the export API directly. **Server-side** and **storage-layer** enforcement are needed.

```mermaid
flowchart TD
    U["Authenticated analyst / support"] --> UI["Audit UI"]
    UI --> API["Audit API"]
    API --> P["Policy Decision Point"]
    P --> CTX["Verified principal, tenant, purpose, ticket, JIT"]
    P --> DB["Filtered query / row-level policy"]
    DB --> MASK["Field-level projection & redaction"]
    MASK --> OUT["Bounded response"]
    API --> A[("Audit access-of-audit event")]
    E["Direct DB/warehouse/BI access"] --> G{"Separate DB IAM/RLS controls?"}
    G -- "Không" --> R["Bypass API policy: privacy risk"]
    G -- "Có" --> DB
```

### Layer 1 — Identity and policy

Authenticate the user or service; evaluate roles, tenant memberships, purpose, and special conditions.

### Layer 2 — Query enforcement

Inject **server-side** row-level constraints: tenant, event type, issuer, time range, classification. Never return a global dataset and filter in the browser.

### Layer 3 — Field projection and output

Select only permitted columns; redact/pseudonymize masked metadata; apply pagination, size/timeout limits, and export caps.

**Addition:** DB IAM, RLS, warehouse permissions, BI tools, data lakes, backups, and log aggregators also need equivalent boundaries. Protecting only the API fails if staff can query the database directly.

## 11. Audit data model with explicit permission scope

Sample event **containing no raw token**:

```json
{
  "event_id": "evt-a92e",
  "event_type": "oauth.introspection.completed",
  "occurred_at": "2026-12-05T03:05:00Z",
  "issuer_id": "auth-main",
  "source_service": "authorization-server",
  "tenant_id": "tenant-a",
  "actor_type": "resource_server",
  "actor_ref": "orders-rs",
  "subject_ref": "sub-ref-2d8f",
  "client_ref": "client-ref-38",
  "token_ref": "tref-opaque-6c",
  "result": "inactive",
  "reason_code": "verified_inactive",
  "resource_ref": "orders-api",
  "classification": "internal_security",
  "schema_version": 1,
  "correlation_id": "req-482a"
}
```

**Illustrative schema**, not a required RFC 7662 structure. In a real system, `subject_ref`, `client_ref`, and `token_ref` can be **pseudonymized** via keys/ID mappings to lower linkage risk.

### Fields that aid access decisions

- `tenant_id`: binds access per tenant.
- `issuer_id`: avoids mixing events across two trust domains.
- `source_service`/`resource_ref`: per-service authorization.
- `classification`: identifies fields or events requiring higher clearance.
- `occurred_at`: bounds query time windows.
- `subject_ref`: disclosed/queried only when purpose allows.
- `event_type`: can restrict a role to seeing outcomes rather than sensitive actions.

**Never assume events lacking tenant/issuer are "global and visible to everyone."** Define separate policy for context-less or unknown-context events; default to stricter restriction.

## 12. Audit data should split into general and sensitive tiers

One approach is building two projections:

**Projection A — Operational summary:** for SRE/support needing to know if the system is failing, minimizing PII.

```json
{
  "event_id": "evt-a92e",
  "occurred_at": "2026-12-05T03:05:00Z",
  "service": "orders-api",
  "category": "authentication",
  "outcome": "inactive",
  "correlation_id": "req-482a"
}
```

**Projection B — Security investigation:** for approved analysts matching tenant/case.

```json
{
  "event_id": "evt-a92e",
  "occurred_at": "2026-12-05T03:05:00Z",
  "issuer_id": "auth-main",
  "tenant_id": "tenant-a",
  "actor_ref": "orders-rs",
  "client_ref": "client-ref-38",
  "subject_ref": "sub-ref-2d8f",
  "token_ref": "tref-opaque-6c",
  "outcome": "inactive",
  "correlation_id": "req-482a"
}
```

**Neither contains the raw token.** Nor does Projection B automatically grant access to email, detailed IP, grant history, or internal reason codes without corresponding rights.

### Minimize metadata in source events

If events emitted by the AS already store excessive PII, hiding them later in the UI mitigates only part of the risk. **Do not collect unneeded fields upfront**, then apply field-level access controls to what is genuinely necessary.

## 13. Row-level read permissions: tenant, issuer, and resource boundaries

A record with `tenant_id=tenant-a` must not appear in tenant B queries.

### Policy example

```text
may_read_event(principal, event):
    return principal.is_authenticated
       AND principal.can("audit.event.read")
       AND event.tenant_id in principal.allowed_tenants
       AND event.issuer_id in principal.allowed_issuers
       AND event.classification <= principal.clearance
       AND purpose_allows(principal.case, event)
```

**Issuer note:** client IDs can collide across multiple Authorization Servers. Audit correlation keys should bind `issuer_id + client_id + tenant_id` where needed, rather than relying only on display names or token prefixes.

### Row-level security does not replace field-level security

A user may be permitted to view events in their tenant yet **lack permission to read `subject_ref`**. Hence both are required:

- **RLS/row filter:** which events can be seen.
- **Field projection/masking:** which fields can be seen.
- **Action policy:** whether exporting or searching by subject is allowed.
- **Purpose/time-bound policy:** under which cases access is permitted.

## 14. PostgreSQL RLS example: defense against cross-tenant queries

Illustrative example of a table **already excluding raw tokens**:

```sql
CREATE TABLE audit_events (
  event_id          text PRIMARY KEY,
  tenant_id         text NOT NULL,
  issuer_id         text NOT NULL,
  occurred_at       timestamptz NOT NULL,
  event_type        text NOT NULL,
  classification    text NOT NULL,
  subject_ref       text,
  token_ref         text,
  result_code       text NOT NULL,
  correlation_id    text
);

ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events FORCE ROW LEVEL SECURITY;

-- Ví dụ policy dành cho role ứng dụng chỉ đọc;
-- current_setting là tenant đã xác minh từ identity, KHÔNG lấy
-- trực tiếp từ request untrusted.
CREATE POLICY tenant_audit_select
  ON audit_events
  FOR SELECT
  TO audit_reader
  USING (
    tenant_id = current_setting('app.authenticated_tenant_id', true)
  );

GRANT SELECT ON audit_events TO audit_reader;
```

**This is only a defense-in-depth layer.** Important points:

1. Never let callers arbitrarily set `app.authenticated_tenant_id` to unlock data. Session context must be set only inside transactions/connections authenticated and controlled by the application.
2. Never connect the API using a **superuser/BYPASSRLS** database role.
3. RLS does not hide **PII columns**; `GRANT SELECT` across the whole table may still be overly broad. Use views/column privileges for appropriate data.
4. Connection pooling must **reset context** between tenants and restrict who can set tenant context; otherwise cross-tenant leakage can occur.
5. `FORCE ROW LEVEL SECURITY` does not eliminate all DBA privileges or special bypass scenarios.
6. Tenant context may span multiple tenants; the example supports only one tenant per query.
7. Never use query text `WHERE tenant_id = $userInput` as the sole control, because users could pass a different tenant.

**Production requires proper PostgreSQL/IAM/connection-pool architecture review.** This example illustrates *server-verified tenant enforcement*, not a copy-paste production SQL template.

## 15. Field-level visibility and masking personal info

An event can carry field tiers:

| Field | Support | SRE | SOC | Privacy officer |
|---|---|---|---|---|
| `event_id`, `occurred_at`, `outcome` | Within scope | Yes | Yes | Yes |
| `tenant_id` | Only case's tenant | Operational context only | Per incident | Per duty |
| `sub`/`subject_ref` | Possibly masked | Usually no | JIT if needed | Per case |
| Email/user name | Not by default | No | Special cases | Per rights/purpose |
| IP/user-agent | Approved cases | Aggregated/truncated | Per investigation | Per law/policy |
| `scope`/`aud` | Needed level | Diagnostics only | Selective | Per case |
| `client_id` | Supported customer | By service | Per incident | Per case |
| Raw token/secret | **No** | **No** | **No** | **No** |

**Even the SOC does not need raw access tokens** to investigate most events. Token fingerprints or record IDs usually suffice.

### Difference between masking and pseudonymization

- **Masking**: hides part/value in output, e.g., `user-***`.
- **Pseudonymization**: replaces an identifier with a reference whose mapping sits in an authorized store.
- **Anonymization**: aims to make re-linking to an individual impossible under appropriate legal/technical context and standards; **hard to claim** merely by hashing usernames.
- **Encryption**: protects data at rest/in transit yet can be decrypted; does not replace field authorization.

**A system-wide stable `sub` hash can enable cross-service tracking**, even without real names. Consider domain separation, key access, and retention.

## 16. Searching by subject and profiling risks

Searching "every action of user X over 90 days" can reveal daily schedules, work locations, service relationships, or sensitive activities. Permission to view individual events **must not automatically confer permission to search a person's full history**.

### Bounded model

- Support may search by **ticket ID + event/correlation ID + short time window**.
- Tenant admins may view approved aggregates/details within the tenant, time-bounded.
- SOC may query subject timelines with an approved **incident/case and purpose**.
- Privacy officers may look up a subject's data under data-request workflows and appropriate rights.
- External auditors may view samples/reports instead of unrestricted tracing tools.

### Preventing inference via search

Even when responses mask emails, an API letting callers repeatedly ask "are there events for this email?" can become a **membership oracle**. Restrict queries on sensitive identifiers, rate-limit, audit, and permit only when rights/purpose hold.

**Denial must be enforced before querying**, avoiding returning record counts for a subject outside the viewer's rights.

## 17. Export and download rights carry higher risk than screen viewing

A CSV file holding hundreds of thousands of events is easily shared, saved to laptops, or uploaded to uncontrolled third-party tools. Hence **`audit.export` is a separate capability**, not a secondary button under `audit.read`.

### Suggested controls

1. Requester already holds permission to view the **full scope of events and fields** in the export.
2. Require **reason/purpose, case ID**, and approval for sensitive data or large scopes.
3. Enforce **server-side filters** bounding tenant, issuer, time range, and event types.
4. Exports contain only **permitted projections**; never export raw tokens/secrets.
5. Files are stored **encrypted** in ACL-protected storage, short-lived, with owner and retention.
6. Upon download, **re-check permissions**, rather than checking only at job creation.
7. Signed URLs, if used, must restrict TTL, scope, and prevent leakage via logs/history; never treat URLs as "permanently protected."
8. Audit: who requested, approved, created, downloaded, outcome, scope, and checksum/record count.
9. For large volumes, enforce quotas, watermarks, or dataset splitting; never copy the entire store.
10. Revoking export rights must affect pending jobs and files per operational contract.

### Example export status

```json
{
  "export_id": "exp-83e2",
  "requested_by": "principal-ref-9",
  "purpose": "incident_investigation",
  "ticket_id": "INC-238",
  "tenant_scope": ["tenant-a"],
  "field_profile": "security_minimal",
  "status": "awaiting_approval",
  "expires_at": "2026-12-05T12:00:00Z"
}
```

This is an **illustrative internal schema**. `status=awaiting_approval` does not mean data is cleared for download. Never embed download links or secrets arbitrarily into audit events.

## 18. Search APIs must authorize before pagination and result filtering

A common design flaw:

```text
records = SELECT * FROM all_audit_events LIMIT 100
records = records.filter(userMayRead)
return records
```

This both over-accesses the storage layer and can create **ordering and count side-channels**. With pagination/counts, callers can infer activity of other tenants.

### Right in principle

```text
1. Authenticate principal.
2. Authorize requested action and purpose.
3. Derive allowed tenants/issuers/events from trusted policy.
4. Construct query limited to authorized rows and time ranges.
5. Apply allowed field projection.
6. Apply pagination and count within authorized dataset.
7. Audit the query attempt and outcome.
```

**Never accept `tenant_id=all` from the UI** and run a global query before checking. The server must construct queries from **allowed scope**, not merely filter in UI.

### Bounding query breadth

Access controls must also consider **record count, day range, and frequency**:

- Support may be limited to 24–72 hours around a ticket.
- SOC expands per incident approval.
- Exports over 100,000 records may require additional approval.
- Email/subject queries require caps and brute-force protection.
- API pagination must bound page sizes.
- Never let users bypass limits by tampering with `cursor`/`offset`.

**Numbers are policy examples only**, not OAuth/RFC mandates.

## 19. TypeScript policy engine: deciding permissions by action and context

The following example illustrates a **decision function** and **field masking**, not a complete package to copy into production.

```typescript
type AuditAction =
  | "audit.summary.read"
  | "audit.events.search"
  | "audit.event.read"
  | "audit.fields.sensitive.read"
  | "audit.events.export";

type Principal = {
  id: string;
  authenticated: boolean;
  capabilities: Set<AuditAction>;
  allowedTenantIds: Set<string>;
  allowedIssuerIds: Set<string>;
  sensitiveClearance: boolean;
  jitApprovalExpiresAt?: number;
};

type AuditResource = {
  eventId: string;
  tenantId: string;
  issuerId: string;
  classification: "operational" | "internal_security" | "restricted";
  occurredAtEpoch: number;
};

type AuditContext = {
  purpose: "support_case" | "security_incident" | "compliance_review";
  ticketId?: string;
  nowEpoch: number;
};

function canAccessAudit(
  principal: Principal,
  action: AuditAction,
  resource: AuditResource,
  context: AuditContext,
): boolean {
  if (!principal.authenticated) return false;
  if (!principal.capabilities.has(action)) return false;
  if (!principal.allowedTenantIds.has(resource.tenantId)) return false;
  if (!principal.allowedIssuerIds.has(resource.issuerId)) return false;

  // Không tự chấp nhận "purpose" chỉ vì client khai báo một enum.
  // Caller của hàm này phải dùng context đã được workflow xác minh.
  if (context.purpose === "support_case" && !context.ticketId) {
    return false;
  }

  const elevated =
    action === "audit.fields.sensitive.read" ||
    action === "audit.events.export" ||
    resource.classification === "restricted";

  if (elevated) {
    if (!principal.sensitiveClearance) return false;
    if (!principal.jitApprovalExpiresAt) return false;
    if (context.nowEpoch >= principal.jitApprovalExpiresAt) return false;
  }

  return true;
}
```

### What the example omits

- Verifying the ticket actually belongs to the principal and tenant.
- Cross-checking purpose/approval against server-side workflows.
- Checking event type/subject/time-window/record counts.
- Enforcing SoD for approvers.
- Enforcing quotas, device trust/MFA, export destinations.
- Blocking query bypasses via DB roles, data lakes, or BI.
- Checking which fields are returned to each role.

**A policy function is one layer, not an end-to-end guarantee.** Integration tests protecting real routes, DBs, and exports are needed.

## 20. Safe projection: shaping events per reader

A source event may hold already-minimized metadata. APIs should build **distinct response projections**, rather than returning raw database rows and hiding fields in UI JavaScript.

```typescript
type StoredAuditEvent = {
  eventId: string;
  occurredAt: string;
  tenantId: string;
  issuerId: string;
  outcome: string;
  correlationId: string;
  subjectRef?: string;
  clientRef?: string;
  ipAddress?: string;
};

function projectAuditEvent(
  event: StoredAuditEvent,
  canSeeSensitive: boolean,
) {
  const base = {
    event_id: event.eventId,
    occurred_at: event.occurredAt,
    outcome: event.outcome,
    correlation_id: event.correlationId,
  };

  if (!canSeeSensitive) return base;

  return {
    ...base,
    tenant_id: event.tenantId,
    issuer_id: event.issuerId,
    subject_ref: event.subjectRef ?? null,
    client_ref: event.clientRef ?? null,
    // Không tự bao gồm IP hay metadata khác khi chưa có
    // policy riêng cho từng field và mục đích.
  };
}
```

**Important:** `canSeeSensitive` must be a **server-side decision for that exact event and context**, not a client-sent boolean.

### Returning fewer fields is not always enough

If an API returns only `event_id` and `outcome` yet lets callers query any tenant, callers can still **infer activity** from counts/timing. Therefore **row-level authorization must occur before projection**.

## 21. Auditing audit access itself

An audit system may prove token issuance and revocation yet have no idea **who just viewed user X's history**. That is a notable gap.

### Recommended events

- `audit.search.attempted` — allowed/denied queries.
- `audit.event.viewed` — viewing specific records or permitted scopes.
- `audit.sensitive_fields.revealed` — accessing sensitive fields.
- `audit.export.requested`, `approved`, `created`, `downloaded`.
- `audit.permission.granted`, `revoked`, `reviewed`.
- `audit.break_glass.activated`, `expired`, and `reviewed`.
- `audit.retention.changed`, `legal_hold.changed`.
- `audit.access.denied` — cross-tenant/role/range override attempts.

### Audit-of-audit record

```json
{
  "event_type": "audit.event.viewed",
  "event_id": "audit-access-74f1",
  "occurred_at": "2026-12-05T03:10:00Z",
  "viewer_ref": "analyst-9",
  "action": "audit.event.read",
  "target_event_ref": "evt-a92e",
  "target_tenant_id": "tenant-a",
  "purpose": "security_incident",
  "case_ref": "INC-238",
  "decision": "allow",
  "policy_version": 42,
  "request_id": "req-c761"
}
```

**Never copy the full read record** into audit-of-audit, as that creates secondary copies of PII/secrets. Recording **reference, scope, decision, and reader** is usually sufficient.

### Avoiding infinite loops

If "reading audits creates an audit" and reading the newly created event kept triggering writes, design the event pipeline so each access operation emits a bounded event per action rather than recursively re-reading and re-emitting infinitely.

**Audit-of-audit is also sensitive data**: viewing history can reveal cases and analyst activity. Apply separate read rights and retention.

## 22. Protecting integrity and audit-reader accountability

Read access must not imply the ability to **edit, delete, or overwrite** audit events. To keep records trustworthy:

- Use **append-only/WORM/immutable storage** when controls require, with clear retention/lifecycle policies.
- Separate AS/RS **writer identities** from **reader identities**.
- Separate query, export, and lifecycle permissions from storage admins.
- Apply suitable integrity protection, e.g., hash chaining, batch signing, object lock, versioning, or storage audit events.
- Synchronize event timestamps/sources to aid investigations.
- Record ingestion metadata, source, schema version, and correlation.
- Monitor deletions/modifications/permission changes on audit storage.
- Backups/restores require permission and integrity checks.

**Hash chains do not guarantee absolute integrity** if keys, storage, and verification paths are all compromised together. Integrity requires threat modeling and true separation of privileges.

### Is "never delete audits" absolute?

Do not declare "audits are kept forever." Retention/erasure may be governed by legal obligations, data-subject rights, and organizational policies. Integrity protection must pair with **defined retention and lawful deletion workflows**, not infinite storage.

## 23. Break-glass and just-in-time access

During an incident, analysts may need info across multiple tenants or sensitive fields disallowed under routine permissions. **Break-glass** is a **monitored emergency privilege elevation**, not a permanent bypass path.

### Suggested workflow

```mermaid
sequenceDiagram
    autonumber
    actor U as Incident Responder
    participant I as Identity / MFA
    participant P as Privileged Access Workflow
    participant A as Audit API / PDP
    participant L as Audit-of-Audit Ledger
    participant S as Reviewer
    U->>I: Đăng nhập + xác thực mạnh
    U->>P: Yêu cầu JIT (incident, tenant, fields, TTL)
    P->>P: Policy + approval / emergency controls
    P-->>U: Time-bound grant
    U->>A: Truy vấn dữ liệu audit theo grant
    A->>A: Re-check action, tenant, field, expiry
    A-->>U: Projection được phép
    A->>L: Ghi ai xem, vì sao, phạm vi, quyết định
    P-->>S: Thông báo review sau sự kiện
    S->>L: Review kết quả và đóng grant/case
```

### Minimum controls

1. Require **MFA/step-up** and approved devices/access paths where suitable.
2. Require **incident/case ID**, justification, and specific scope.
3. **Time-bound** grants that auto-expire.
4. Never grant export rights when view-only suffices.
5. Never reveal raw tokens/private keys/secrets even in break-glass mode unless an ultra-restricted justified process applies — by default audits do not store them.
6. Log every query/export and alert independent reviewers.
7. Upon expiry or incident closure, revoke permissions/sessions per policy.
8. Post-incident review confirming access did not exceed scope.

**Break-glass must never be written as `if emergency then allow_all`**. It is a grant with explicit scope, deadline, evidence, and oversight.

## 24. Tools that can bypass audit API permissions

A properly guarded security dashboard can fail if **the data store has another path**:

| Tool | Bypass risk | Control |
|---|---|---|
| Direct SQL console | DBA/analyst queries entire table | DB IAM, RLS, audited sessions, restricted roles |
| BI/warehouse | Creates cross-tenant dashboards | Dataset ACLs, row/column policies, data classification |
| SIEM search | Searches all AS/RS logs | Workspace/index permissions, masking, purpose |
| Object storage | Downloads raw exported logs | Bucket/object IAM, short-lived URLs, encryption, retention |
| Backups/snapshots | Accesses records outside audit API | Backup IAM, encryption, access logging |
| Observability/APM | Introspection responses/headers | Instrumentation allowlists, exporter controls |
| Support tickets/chat | Copies events/PII to third-party channels | Data minimization, DLP, training, retention |
| External analytics vendors | Hold dataset copies | Contracts, least privilege, deletion/retention |
| Service accounts/ETL | Continuous/high-volume read rights | Scope, purpose, credential rotation, monitoring |

**Critical check:** "UI hid PII" **is insufficient** when a service account still has rights to read raw tables and export to notebooks.

### Data lineage and copies

When an audit record travels AS → collector → data lake → SIEM → dashboard, **each copy has different stewards, read rights, retention, and deletion mechanisms**. Document the owner of every surface rather than assuming one policy engine protects all of them.

## 25. Auditing token queries: what data must strictly be absent?

RFC 7662 introspection typically receives a `token` in the POST body and RS credentials in the `Authorization` header.

**Never write to audit events:**

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <resource-server-secret>
Content-Type: application/x-www-form-urlencoded

token=<raw-opaque-access-token>&token_type_hint=access_token
```

The values inside `<...>` in the example are **placeholders**, not real credentials.

**Safer to record:**

```json
{
  "event_type": "oauth.introspection.completed",
  "caller_rs": "orders-rs",
  "issuer_id": "auth-main",
  "decision_category": "inactive",
  "token_ref": "non-secret-record-ref",
  "duration_ms": 14,
  "correlation_id": "req-e30a"
}
```

### What if you need to know the same token appeared across requests?

Use a non-bearer **opaque token record ID**, or an **HMAC fingerprint** computed at a trusted boundary. A fingerprint can look like:

```text
token_ref = HMAC_SHA256(correlation_key, token_bytes)
```

Yet fingerprints **remain behavior-linkable metadata** and require access controls/retention. Never use raw tokens as metric labels, public query keys, or support case IDs.

### Separating authentication data from audit data

AS/RS may need verbatim tokens at runtime for verification; **the audit pipeline does not**. An "audit event storing raw HTTP requests" design is a flaw that must be fixed.

## 26. How are scope/audience/expiry/revocation used in audit access?

An analyst may view info that a token was denied permission, yet gains no automatic right to use that token.

### Four concepts to distinguish

- **Original token `scope`:** rights granted to the app when using the token at an RS.
- **`aud`:** intended resource consuming the token.
- **`exp` and `active`:** token validity state at AS/RS.
- **Audit access permissions:** viewer's rights to **history about the metadata above**.

A token with `aud=orders-api` and `scope=orders:read` **is not a token for accessing the Audit API**, unless the AS separately issued an appropriate token/audience/scope per audit policy.

If the Audit API is OAuth-protected:

1. Verify caller's access token (e.g., via opaque introspection).
2. Check **Audit API audience**, issuer, expiration, and action scopes.
3. Check **role, tenant, case, clearance, and event/field policy**.
4. Audit the allow/deny read decision.
5. Never use client tokens inside audit records as authentication credentials for viewers.

### How does revocation affect audits?

Revoking token T can make AS introspection return `active:false` for T. **It does not mean erasing all event history of T**; audit retention serves a separate purpose. Conversely, revoking audit-viewing rights must take effect in the audit API/session/policy, **not merely revoking the user's business token**.

## 27. Caching permissions and stale authorization risks

A user whose `audit.events.export` role was revoked yet whose "ALLOW" decision stays cached for 30 minutes can keep downloading data.

### Two distinct cache types

1. **Introspection cache**: tells the Audit API **whether the caller's token is still active** plus authentication metadata.
2. **Authorization policy cache**: tells **whether the principal is still allowed to read/export audits**.

**Both must remain valid**. A token with `active:true` does not mean roles/tenant memberships haven't changed.

### Scenarios to test

| Event | Risk | Control |
|---|---|---|
| Admin revokes analyst's audit permissions | Policy cache still says ALLOW | Short TTL, policy versioning, invalidation |
| Analyst removed from tenant A | Old session/role still holds tenant A | Re-evaluate membership, versioning |
| Break-glass grant expires | Cache ignores current time | Check deadline on every request |
| Audit API access token revoked | Stale positive introspection cache | TTL/invalidation per SLO |
| Export job created before role revocation | Download still succeeds after revocation | Re-check at download and job execution per policy |
| SIEM/warehouse caches results | Viewer loses rights yet files/caches remain | ACLs/TTLs/credential revocation and cleanup |
| Role accidentally over-granted | Policy cache propagates it | Rollback and audit permission changes |

### TTL principle

Never let a **positive authorization cache** outlive:

```text
min(
  session/token validity,
  policy authorization TTL,
  JIT grant remaining time,
  tenant membership freshness bound
)
```

This is a bounding model; specific state sources and invalidation mechanisms must be designed. **Never extend caches during auth-service timeouts** to grant expired audit permissions.

## 28. When the policy or identity provider fails: fail closed

An Audit API cannot verify viewer permissions due to PDP/IdP/database errors. There is insufficient evidence to allow access.

### Distinguishing outcomes

| Outcome | Meaning | Action |
|---|---|---|
| **Authenticated + authorized** | Granting conditions verified | Return scoped projection |
| **Authenticated yet denied** | Principal lacks role/tenant/purpose | 403 or appropriate policy response |
| **Unauthenticated/invalid token** | Caller unauthenticated | 401 per scheme |
| **Unknown authorization** | PDP/IdP/token validation error | **Deny access**; may return 503 |
| **Resource non-existent or out of rights** | Can prevent enumeration | Consistent 404/403 per policy |
| **Rate/quota exceeded** | Reader exceeded limit | 429 or queue/deny per contract |

**Never disclose the existence of another tenant's events just to explain a denial.** Return a generic message to the caller and record detailed reasons in **permissioned audit-of-audit**.

### Avoiding dangerous availability fallbacks

```text
SAI:
  if audit_policy_service_timeout:
      return all_records_for_requested_tenant

ĐÚNG:
  if audit_policy_service_timeout:
      deny_access_and_report_dependency_error
```

**No audit access is safer than leaking user histories**, even if investigations slow down. Systems need approved operational/incident modes rather than failing open.

## 29. Privacy by design: purpose, minimization, retention

Audits serve security and compliance needs, yet often involve user behavior. **Retaining enough to investigate** must balance **not over-tracking or over-retaining info**.

### 29.1. Purpose limitation

Every event type should have a clear purpose:

- Investigating unauthorized access.
- Reconciling token/credential revocations.
- Verifying AS/RS operations.
- Auditing data access rights.
- Meeting legal/contractual obligations where applicable.

Never use audit data for employee profiling, marketing, or behavioral research beyond permitted purposes/scopes just because "the data is already there."

### 29.2. Data minimization

- Never log raw access/refresh tokens, secrets, or private keys.
- Store `sub`/`client_id`/IP only when genuinely necessary.
- Separate operational events from high-sensitivity events.
- Use event IDs, correlation IDs, and pseudonymous references instead of emails/names.
- Never ingest token/introspection endpoint request/response bodies into audits.

### 29.3. Retention

Set retention by **event type, purpose, sensitivity, legal requirements, and contracts**. For instance, incident-related events may need different timelines than aggregate operational metrics. Never default to "keep all audits forever."

**Data protection laws and evidence-retention duties depend on jurisdiction/industry.** Never assume a period like 90 days or 7 years is mandatory for every system. Consult privacy/legal teams before selecting retention or executing erasure/holds.

## 30. Data subject rights, erasure, and legal holds

An individual may request access to, correction of, or deletion of information about them under applicable regulations. **Audit events can contain personal data**, yet not every field/record shares the same handling regime.

### When receiving a request

1. Verify the **requester's identity and authority** via an approved workflow.
2. Locate where data lives: AS audits, RS logs, SIEM, backups, exports.
3. Classify events: PII, security metadata, retention-required evidence, pseudonymized data.
4. Evaluate access/erasure obligations and **lawful exceptions/retention** rather than blindly deleting everything.
5. Return data via an **appropriate projection**, revealing no other users'/tenants' data.
6. If deletion/anonymization is needed, execute a dedicated workflow with approval/audit/verification.
7. If a **legal hold** applies, execute with proper grounds and approval authority; never abuse holds to dodge retention.
8. Address copies/exports/backups per feasible policies and deletion schedules.

### Never use self-service privileges to query the whole audit store

A user may have rights to view **certain data about themselves**, yet must not receive direct queries against the audit DB filtering by a self-declared `sub`. A **data subject request workflow** must check identity, third-party data, and disclosure rights.

### Does deleting audits break investigations?

It can have an impact. Hence design **retention policies, redaction/anonymization, and legal holds** with an approved balance, rejecting ad-hoc deletions from support UIs.

## 31. Monitoring audit access: detecting insider abuse

An employee with event-reading privileges can still misuse them by querying off-purpose, at unusual hours, or continuously exporting data.

| Signal | Example | Action |
|---|---|---|
| Search volume spike | 10,000 subject queries in one hour | Investigate purpose, quotas |
| Rising cross-tenant denials | Support probing unauthorized tenants | Alert and check role/session |
| Off-hours exports | Generating large files at midnight | Risk-based review |
| Spike in sensitive-field reveals | Mass-opening IPs/PII | JIT/approval review |
| Repeated empty/membership queries | Probing user/event existence | Rate limit/anti-enumeration |
| Frequent break-glass | Repeated emergency elevation | Review workflow and needs |
| Ticketless permission escalation | `audit.export` granted ad hoc | SoD/governance alert |
| Download post-revocation | Export file downloaded after rights ended | Block and alert |
| BI dataset copying | Data source copied to another workspace | Data lineage/DLP review |
| Logging disabled/unexpected gap | Audit-of-audit events missing | Health/integrity alert |

**Never conclude malicious intent from a single metric alone.** It could be a real incident or automation; compare against cases, tickets, permissions, and context. Yet **never skip audit-of-audit out of fear of false positives**.

### Avoid turning monitoring into a new data leak

Monitoring audit-reading history can carry sensitive data about analysts and cases. Limit who views alerts/audit-of-audit and apply retention like other security data.

## 32. OAuth access controls for the Audit API itself

If the Audit API is an OAuth-protected RS, a viewer's **opaque access token** can authenticate requests.

```http
GET /audit/events?from=2026-12-05T00%3A00%3A00Z HTTP/1.1
Host: audit.example.com
Authorization: Bearer <audit-api-access-token>
Accept: application/json
```

The Audit API introspects this token with its **configured trusted AS**:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "analyst-9",
  "scope": "audit:search",
  "aud": "https://audit.example.com",
  "exp": 1924992000
}
```

Even then, **do not query immediately**: check tenant access, role, purpose, policy version, and time range. `scope=audit:search` is not a global wildcard.

### Never reuse business access tokens

A token issued for Orders API (`aud=orders-api`) **cannot be used for the Audit API merely because it shares an AS or user**. Dedicated audiences are required; if a client reuses a wrong-audience token, the Audit API must reject.

### Introspection does not authorize audits by itself

RFC 7662 reports token state and metadata; the **Audit API's PDP** decides which records/fields/exports are visible. Lacking required metadata (e.g., tenant or principal mapping per contract) **must never default to allowing everything**.

## 33. STRIDE threat model for audit access

| STRIDE | Scenario | Consequence | Control |
|---|---|---|---|
| **Spoofing** | Attacker uses leaked audit analyst session/token | Unauthorized audit viewing/export | MFA, token protection, session controls, revocation |
| **Spoofing** | Caller self-declares `X-Role=auditor` | Privilege escalation | Identity/roles from trusted IdP and PDP |
| **Tampering** | Analyst edits events to erase query traces | Loss of evidence | Immutable/append-only storage, SoD |
| **Repudiation** | Not recording who exported | Hard to assign accountability | Audit-of-audit and export auditing |
| **Information Disclosure** | Tenant A searches tenant B events | PII/cross-tenant leak | RLS + ABAC + field projection |
| **Information Disclosure** | Exporting all raw logs | Token/metadata leak | Data minimization, export controls |
| **Denial of Service** | Unbounded time/row queries | Audit DB overload | Query budgets, pagination, rate limits |
| **Elevation of Privilege** | UI role is viewer yet API lacks authz | Downloading unauthorized audits | Server-side enforcement on all endpoints |
| **Elevation of Privilege** | Policy cache stale after revocation | Continued event reading | TTLs, versioning, invalidation |
| **Information Disclosure** | Search/count API used as oracle | Learns whether user/tenant has activity | Authorize before query/count, anti-enumeration |

### Key trust boundaries

**Identity → Audit API:** authenticates principal and caller token scope.

**Audit API → Policy engine:** authority for purpose, role, tenant, and field clearance.

**Audit API → Data store:** enforces queries/roles unbypassable via SQL/BI.

**Audit → exports/vendors:** every external copy is a **new access-control surface**.

**Audit-of-audit:** controls who can view audit-access behaviors.

## 34. Audit authorization test suite: 72 scenarios

Cases below are suggested **security/integration tests**. On denials, verify **no data leaks in responses, counts, useful timing, exports, caches, or logs**, and zero unauthorized side effects occur.

| # | Scenario | Expected outcome |
|---:|---|---|
| 1 | Unauthenticated caller calls Audit API | 401 per scheme |
| 2 | Caller uses expired token | Rejected |
| 3 | Caller uses revoked opaque token | Rejected after validation per policy/cache |
| 4 | Caller token active yet audience is Orders API | Audit API rejects |
| 5 | Caller token has `audit:search`, lacks tenant permission | Reads no events |
| 6 | Tenant A support searches tenant A events with valid ticket | Returns only permitted projection |
| 7 | Tenant A support searches tenant B events | Deny/empty per policy, zero metadata leak |
| 8 | Caller alters query `tenant_id` to tenant B | Grants no access |
| 9 | Caller self-declares `role=security_admin` | Does not influence PDP |
| 10 | Caller uses self-declared `X-Tenant` | Does not expand tenants |
| 11 | Event lacks `tenant_id` | Not visible to all tenants by default |
| 12 | Issuer B event shares client ID with issuer A | Does not confuse issuers |
| 13 | Summary role queries event detail endpoint | Deny |
| 14 | View role calls export endpoint | Deny |
| 15 | Export role lacks permission for part of rows | Omits those rows from export |
| 16 | Export role lacks sensitive-field clearance | Omits sensitive fields from export |
| 17 | Export created validly yet rights revoked before download | Download denied |
| 18 | Export signed URL shared out of scope | TTL/ACL/protections block unauthorized access per design |
| 19 | Analyst with search rights requests overly wide time range | Deny/bounded |
| 20 | Analyst raises page size above policy | Server clamps/rejects |
| 21 | Caller tampers with cursor/offset to view out-of-scope data | No leak |
| 22 | Search count for another tenant | Does not expose total count |
| 23 | Search by email of out-of-scope person | Does not create membership oracle |
| 24 | Support searches subject timeline without ticket | Deny |
| 25 | Ticket exists yet does not belong to analyst | Deny |
| 26 | Ticket closed/expired | Retains no old permission |
| 27 | Sensitive field requires JIT without approval | Deny |
| 28 | JIT grant not yet valid | Deny |
| 29 | JIT grant expired | Deny even if session/cache remains |
| 30 | Break-glass lacking reason/case | Deny |
| 31 | Break-glass granted within deadline | Only exact tenant/fields/actions |
| 32 | Break-glass attempts export when view-only granted | Deny |
| 33 | Analyst self-approves JIT violating SoD | Deny per policy |
| 34 | Audit rights revoked, stale policy cache | Does not honor old allow past SLO |
| 35 | Analyst removed from tenant A while session active | Checks fresh membership |
| 36 | Caller token revoked yet introspection cache still positive | Measures SLO window and invalidation |
| 37 | PDP timeout, no valid remaining evidence | Fail closed |
| 38 | AS introspection 503, cache miss | Fail closed, grants no audit access |
| 39 | AS returns `active:false` | Disallowed |
| 40 | AS returns `active:"true"` as string | Rejects schema |
| 41 | Audit API checks only HTTP 200 introspection | Test catches bypass |
| 42 | Audit API query reads DB under BYPASSRLS role | Test catches bypass |
| 43 | Connection pool reuses tenant context | No cross-tenant leak |
| 44 | BI dataset lacks tenant filter | Test catches bypass path |
| 45 | Warehouse service account queries raw table | IAM/column policies block escalation |
| 46 | Data lake copy loses classification | Not broadly released |
| 47 | Support UI hides field yet API returns raw field | Test fails |
| 48 | API response contains raw Bearer token | Test fails |
| 49 | Introspection event contains RS Basic credential | Test fails |
| 50 | Event contains raw refresh token/`client_secret` | Test fails |
| 51 | Event has only HMAC fingerprint | Visible only per classification/retention |
| 52 | Raw token used as dashboard search parameter | Excluded from logs/URLs; prefer record ID |
| 53 | Reviewer views audit-of-audit outside rights | Deny |
| 54 | Audit access succeeds | Emits bounded audit-of-audit |
| 55 | Audit access denied | Emits denied event without leaking record data |
| 56 | Export request/approve/create/download | Complete audit chain, no raw dataset |
| 57 | Export job runs after case expires | Re-checks policy; denies/cancels per contract |
| 58 | Audit platform admin lacks read clearance | Cannot view PII contents |
| 59 | Analyst with read rights tries to delete events | Deny |
| 60 | Event storage illegally modified/edited | Integrity check/audit detects |
| 61 | Legal hold request lacks authority | Deny |
| 62 | Unapproved retention change | Deny and audit |
| 63 | DSR request tries to view another user's data | Blocks cross-subject disclosure |
| 64 | DSR/erasure with retention exception | Proper evaluation workflow and valid decision |
| 65 | Actor queries in audit-of-audit abused | Monitoring detects |
| 66 | Analyst exports unusually large volume | Alert/approval/quota |
| 67 | Audit data sent to unauthorized vendor | DLP/egress control blocks |
| 68 | Analyst session cookie leaked | Session revocation/step-up per policy |
| 69 | Sender-constrained audit token with wrong proof | RS rejects |
| 70 | API business error accidentally stringifies raw audit event | Redaction/projection blocks |
| 71 | Audit access API logs raw HTTP query with PII | Log minimization controls |
| 72 | Permission review finds expired rights | Revoked/reviewed with evidence |

### Sample Given–When–Then

```text
Given:
  Support agent S được xác thực bằng token dành cho Audit API
  S có capability audit.events.search
  S chỉ thuộc tenant-a
  Event E thuộc tenant-b, classification internal_security

When:
  S gửi GET /audit/events?tenant_id=tenant-b
  hoặc sửa trực tiếp event_id của E

Then:
  Policy engine từ chối/giới hạn theo trusted tenant membership
  Không trả E hoặc metadata/count cho phép suy nội dung tenant-b
  Không tạo export chứa E
  Audit-of-audit ghi attempt và deny decision (không ghi payload E)
```

## 35. Pseudocode tests: tenant isolation, field visibility, and exports

Hypothetical TypeScript test harness expressing assertions without depending on a specific framework:

```typescript
test("support cannot read another tenant audit event", async () => {
  const fx = await testHarness.createAuditFixtures({
    tenants: ["tenant-a", "tenant-b"],
  });

  const supportA = await fx.createPrincipal({
    role: "tenant_support",
    tenants: ["tenant-a"],
    capabilities: ["audit.events.search", "audit.event.read"],
  });

  const eventB = await fx.createEvent({
    tenantId: "tenant-b",
    issuerId: "auth-main",
    classification: "internal_security",
  });

  const result = await fx.auditApi.getEventAs(supportA, eventB.id);

  expect([403, 404]).toContain(result.status);
  expect(result.body).not.toContain(eventB.subjectRef);
  expect(await fx.wasEventIncludedInExportFor(supportA, eventB.id))
    .toBe(false);
  expect(await fx.hasAuditOfAuditDenial(supportA.id, eventB.id))
    .toBe(true);
});

test("view permission is not export permission", async () => {
  const fx = await testHarness.createAuditFixtures();
  const viewer = await fx.createPrincipal({
    capabilities: ["audit.event.read"],
    tenants: ["tenant-a"],
  });

  const res = await fx.auditApi.requestExportAs(viewer, {
    tenantId: "tenant-a",
    purpose: "support_case",
  });

  expect(res.status).toBe(403);
  expect(await fx.exportCreatedFor(viewer.id)).toBe(false);
});

test("sensitive projection is server-side", async () => {
  const fx = await testHarness.createAuditFixtures();
  const viewer = await fx.createLimitedViewer("tenant-a");

  const response = await fx.auditApi.searchAs(viewer, {
    tenantId: "tenant-a",
  });

  expect(response.status).toBe(200);
  for (const event of response.body.events) {
    expect(event).not.toHaveProperty("raw_access_token");
    expect(event).not.toHaveProperty("refresh_token");
    expect(event).not.toHaveProperty("email");
    expect(event).not.toHaveProperty("ip_address");
  }
});
```

**Do not test only the UI.** Scenarios must directly invoke APIs, query/reporting jobs, and permissioned warehouse data, while testing revoked caller tokens, JIT grant purpose/TTL, and fail-closed behavior.

## 36. Realistic scenario: supporting a customer on rejected tokens

**Context:** A tenant A customer reports Orders API keeps returning 401. Support needs to find the cause without seeing tenant B audits or raw credentials.

### Appropriate flow

1. Support authenticates via corporate IdP/SSO with policy-required MFA.
2. Opens a ticket specifying tenant A and the failure timeframe.
3. Audit API verifies support's **audit API access token** (issuer/audience/expiry).
4. PDP checks role, ticket ownership, tenant membership, time window, and search action.
5. Query touches only tenant A, Orders API source, and relevant events.
6. Projection returns `event_id`, `occurred_at`, `auth_outcome`, `correlation_id`, and explanation at permitted granularity.
7. Excludes raw tokens, refresh tokens, RS introspection secrets, and unneeded emails.
8. Audit-of-audit logs the query scope.
9. If `subject_ref`/sensitive security evidence is needed, trigger approval/JIT instead of using a generic admin account.

### Illustrative response

```json
{
  "events": [
    {
      "event_id": "evt-501",
      "occurred_at": "2026-12-05T03:05:00Z",
      "service": "orders-api",
      "outcome": "verified_inactive",
      "correlation_id": "req-482a"
    },
    {
      "event_id": "evt-502",
      "occurred_at": "2026-12-05T03:05:01Z",
      "service": "orders-api",
      "outcome": "introspection_timeout",
      "correlation_id": "req-482b"
    }
  ]
}
```

**Two different outcomes**: `verified_inactive` proves AS/validation knew the token was inactive; `introspection_timeout` is **unknown**, not proof of expiry/revocation. This distinction lets support handle the case properly without reading secrets.

## 37. Realistic scenario: cross-tenant token compromise investigation

**Context:** SOC detects a possible credential leak of a partner sharing one AS across multiple tenants. Investigation may need correlation across multiple RSs/tenants.

### Risk of permanent `audit:*`

- A leaked SOC credential could allow downloading all user histories.
- No evidence of who viewed PII or exported data.
- Analysts could use broad rights outside incident hours.
- Conflates security investigation with unrestricted querying of personal data.

### Better approach

- SOC holds ongoing **aggregate detection** rights.
- Once an incident is confirmed, issue a **JIT grant** scoped to approved issuers/tenants/event categories/time windows.
- Allow querying via **token record refs/HMAC correlation** and pseudonymized principal refs.
- Sensitive field reveals/exports require separate permissions with independent approval.
- Query, bulk download, and permission-change events write to audit-of-audit.
- When the investigation window ends, revoke JIT and verify exported data and retention.

**Limit of assumptions:** Emergencies arise that cannot wait for normal approval. Then break-glass must follow an approved workflow with immediate alerts and post-incident review, never turning an "emergency" path into a permanent wildcard.

## 38. SLOs, governance, and periodic audits of audit permissions

A system can be sound at deployment yet suffer **privilege creep over time**. A lifecycle for granting and revoking audit permissions is needed.

### Governance workflow

1. **Access request:** specify capability, tenant, purpose, duration, ticket/case.
2. **Approval:** authorized approver, SoD for sensitive data.
3. **Provisioning:** create least-privilege role/policy grant.
4. **Use:** every access is enforced and audited.
5. **Review:** periodically confirm permissions remain needed; manage joiners/movers/leavers.
6. **Revocation:** revoke on expiry, role change, ticket closure, or departure.
7. **Evidence:** store review/approval/revocation outcomes, never raw tokens.

### Metrics to monitor

| Metric | Objective |
|---|---|
| `audit_access_denied_total` | Spot privilege-escalation attempts |
| `audit_access_cross_tenant_denied_total` | Guard tenant isolation |
| `audit_sensitive_reveal_total` | Audit sensitive-field viewing permissions |
| `audit_export_requested_total` | Track export demand |
| `audit_export_denied_total` | Track blocked unauthorized exports |
| `audit_export_downloaded_total` | Know which files were downloaded |
| `audit_break_glass_activated_total` | Monitor emergency elevations |
| `audit_jit_expired_grants_total` | Prove grants auto-expire |
| `audit_permission_review_overdue_total` | Catch unreviewed permissions |
| `audit_policy_dependency_error_total` | Track fail-closed and availability |
| `audit_of_audit_missing_event_total` | Detect monitoring gaps |
| `audit_query_rows_returned` | Curb bulk scraping and measure thresholds |

**Never use raw `sub`, tokens, or emails as metric labels**. Detailed references belong in permissioned audit storage, not high-cardinality metric systems.

### Expressing SLOs accurately

SLOs can be set for **effective audit-permission revocation**, **anomalous export detection time**, **audit-of-audit completeness**, **ingest latency**, and **evidence retrievability**. Never claim "instant permission revocation" if caches or export URLs stay valid too long.

## 39. Audit access control execution checklist

### Permission design

- [ ] Actor inventory exists: support, SRE, SOC, privacy, auditors, tenant admins, service accounts.
- [ ] Clear separation between **OAuth token scopes** and **audit event access permissions**.
- [ ] Separate rights for `summary`, `search`, `read`, `sensitive.read`, `export`, `download`, `retention`, `hold`, and `break-glass`.
- [ ] Roles bound tenant, issuer, event type, classification, time range, and purpose.
- [ ] Default-**deny** policy; no arbitrary `audit:*` wildcards.
- [ ] Exports and sensitive fields require approval/JIT when risk is high.
- [ ] SoD exists between investigators, retention editors, approvers, and platform admins.
- [ ] DB/warehouse/SIEM/BI access enforces permissions equivalent to the API.

### Data privacy

- [ ] Audit events exclude raw access/refresh tokens, client secrets, and RS introspection credentials.
- [ ] AS/RS log only needed metadata: event/time/decision/issuer/resource/correlation.
- [ ] `sub`, email, IP, and token fingerprints are classified and disclosed per permissions.
- [ ] Server-side row-level filters exist, avoiding post-pagination UI filtering.
- [ ] Field-level projections exist; never return raw rows and hide them in the browser.
- [ ] Search/counts never become oracles revealing other users'/tenants' activity.
- [ ] Export files have encryption/ACL/TTL and re-check permissions on download.
- [ ] Approved retention/deletion/legal-hold policies exist and comply with applicable law.
- [ ] Inventory exists of log/export/backup/vendor copies and corresponding access rights.

### OAuth/RS/AS

- [ ] Audit API verifies caller opaque tokens via trusted AS, accepting only `active === true`.
- [ ] Checks issuer, **Audit API** audience, scope, exp, tenant, and policy.
- [ ] Never uses Orders API business tokens to call Audit API if audiences mismatch.
- [ ] AS token/introspection/revocation events omit raw bearers and secrets.
- [ ] Introspection `active:false` differs from dependency timeouts; never infer causes without evidence.
- [ ] Never uses stale caches to prolong audit permissions after role/tenant/JIT revocation.
- [ ] Sender-constrained audit tokens using mTLS/DPoP verify proofs.
- [ ] PDP/IdP/AS failures never fail open; return appropriate dependency errors.

### Audit-of-audit and operations

- [ ] Search, view, sensitive reveal, export, and permission changes emit audit-of-audit events.
- [ ] Access-audit events never copy raw record contents/secrets into secondary logs.
- [ ] Audit storage separates writer/reader roles, enforces integrity protection, and monitors changes.
- [ ] Break-glass requires reason, scope, MFA/JIT TTL, alerts, and independent review.
- [ ] Alerts exist for large exports, off-purpose subject lookups, cross-tenant queries, and role escalation.
- [ ] Periodic permission reviews, auto-expiring grants, and role-change revocations are active.
- [ ] Tests cover direct API, DB, BI, exports, caches, failovers, and query-count/timing leaks.
- [ ] Never claim "data deleted" or "permissions fully revoked" without checking copies/caches.
- [ ] Clear owners exist for DSR, erasure, retention exceptions, and legal holds.

## 40. Self-check questions

**1. With `scope=orders:read`, does a user have permission to view Orders audit history?**

No. That scope describes Orders API access rights. Audit APIs need dedicated audience/scopes if using OAuth, along with RBAC/ABAC, tenant, purpose, and field-level policies.

**2. Why is protecting raw tokens in audits still insufficient for privacy?**

Because metadata like `sub`, IP, scope, audience, client ID, timestamps, and token fingerprints can reveal user–app activities and relationships.

**3. Can tenant A's tenant admin view tenant B events if holding the `audit.viewer` role?**

Not by default. The system must enforce **row-level/tenant authorization**, not just roles.

**4. Why must `audit.export` be separated from `audit.read`?**

Exports create copies that can be stored and shared outside the system. They carry a much larger blast radius than viewing one record and need separate approval/quotas/TTLs/audits.

**5. The UI hid the Export button; is that enough?**

No. Enforcement is required at the API/PDP and other DB/warehouse paths, even if a client calls the endpoint directly.

**6. Can a reviewer view an event without viewing `subject_ref`?**

Yes. Row-level authorization decides which events are visible; field-level projection decides which fields are visible.

**7. Why must reading audits itself be audited?**

To trace who accessed sensitive data, detect insider misuse, and confirm privileges were used for approved purposes. There is no need to copy the full original event into audit-of-audit.

**8. Does break-glass mean an analyst can view all data indefinitely?**

No. It requires a reason/case, narrow scope, short deadline, authentication controls, and independent post-use review.

**9. When the policy service times out, can the Audit API allow access based on the last cached role?**

Only if **policy-valid authorization cache evidence** exists, has not passed TTL/JIT expiry, and requires no new checks; otherwise fail closed. Never extend permissions due to dependency failures.

**10. AS introspection returns `{"active":false}`. Does the Audit API know for certain the token expired?**

No. The token might not exist, be revoked, or the caller might be unauthorized to introspect. Never infer causes beyond trusted data.

**11. A principal's rights were revoked, yet an export file still has a valid URL. What must be considered?**

Permissions must be re-checked at download, or URLs/files revoked per contract. Revoking only the role while leaving files broadly accessible may miss permission-revocation SLOs.

**12. Is tenant RLS alone sufficient?**

No. Field-level masking/projection, action authorization, purpose/time limits, avoiding BYPASSRLS DB roles, and protecting BI/exports are still required.

**13. Does hashing a subject ID make it completely anonymous data?**

No. Stable hashes/references can still correlate activities and sometimes re-identify. Pseudonymization, keys, access, and retention must be evaluated.

**14. Should a user requesting personal data access receive read-only audit DB access?**

No. Use a data subject request workflow with identity verification, data filtering, and consideration of third-party rights/legal exceptions.

**15. Why should reading audits and editing retention be separated?**

To reduce the risk that investigators or investigated parties delete/alter evidence. SoD, approvals, and integrity protection are needed.

**16. An analyst is allowed to view one event, yet repeatedly queries by email to learn when someone is active. Is that an issue?**

Yes. That is **profiling/membership inference** exceeding need-to-know if lacking purpose/case. Limit searches, rates/volumes, and audit-of-audit.

**17. If an audit API token has the right audience yet lacks tenant context from the AS, which tenant should default?**

Never default to "all." Retrieve tenant memberships from a trusted policy source or deny when required context is missing.

**18. Why does immutable audit storage still need a retention policy?**

Because personal data and evidence have lifecycles and retention/deletion duties depending on law/contracts. Immutability preserves data within its valid lifespan, not indefinitely.

## Key takeaways

**Audit access controls are an independent authorization system**, not a "view logs" checkbox and not the OAuth scopes of the business tokens being recorded. For **opaque token** systems, audits help investigate **issuance, introspection, scope/audience denials, expiration, and revocation**, yet this metadata remains sensitive even after raw tokens are redacted.

Secure design requires **least privilege, need-to-know, RBAC combined with ABAC, tenant/issuer isolation, row-level and field-level authorization, purpose limitation, time-bound JIT, separate export rights, audit-of-audit, SoD, and controlled retention/erasure**. The Audit API must still verify caller access tokens by issuer/audience/`active`/expiry, yet **introspection does not replace event-reading authorization**. When roles or tokens are revoked, caches must not prolong expired rights; when IdP/PDP/AS cannot verify, **fail closed**.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html); [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html); [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html); [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final), especially Access Control (AC), Audit and Accountability (AU), and Privacy families; applicable legal and retention policies in your jurisdiction/industry must be verified separately before deployment.
