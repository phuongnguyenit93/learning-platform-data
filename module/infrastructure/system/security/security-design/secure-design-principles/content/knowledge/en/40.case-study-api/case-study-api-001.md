# Designing APIs with Deny by Default: Case Study on Multi-Tenant Data Protection from the Architecture Up

## 1. Context: A Syntactically Valid API Can Still Leak Data

A hypothetical SaaS platform named **MeridianDocs** helps businesses store contracts, invite members, approve documents, and export reports. Each business is a **tenant** with its own data space. Users can belong to multiple tenants with different roles. The development team has implemented OAuth/OIDC login and TLS, but the contract retrieval endpoint was written with the following logic:

~~~typescript
// ANTI-PATTERN — do not use in production.
async function getContract(req: Request) {
  requireAuthenticatedUser(req);
  return database.contracts.findById(req.params.contractId);
}
~~~

A user from tenant A only needs to know the ID of a contract belonging to tenant B to request that the API return its contents. The flaw does not lie in the encryption algorithm or token validity: **authentication succeeded, but resource-level authorization does not exist**. This is a form of Broken Object Level Authorization (BOLA/IDOR).

MeridianDocs's solution follows the **deny by default** principle: **only allow an action when the system has valid evidence that all mandatory authorization conditions are satisfied; any missing, unknown, expired, out-of-context, or dependency-error condition must never automatically become an allow**.

That principle must hold across synchronous APIs, asynchronous jobs, stored data, file export paths, and operations tooling. Putting a "deny" statement in a single middleware is insufficient if other components can bypass it.

### Connection to Secure Design Principles

The **API Case Study** lessons apply the module's principles:

- **Least privilege:** roles and service identities hold only the exact permissions granted for the task.
- **Secure defaults:** when no matching policy exists, permission defaults to none.
- **Defense in depth:** API authorization, scoped queries, and DB/storage restrictions jointly protect assets.
- **Fail secure:** policy engine or KMS failures, or missing tenant context, never trigger a control bypass path.
- **Trust boundaries:** client, gateway, application, database, queue, and third parties are verified independently.
- **Minimize attack surface:** never leave endpoints, data fields, actions, or privileges open "just in case."

### Learning Objectives

After this case study, learners can:

1. Build a threat model for a multi-tenant API and identify BOLA, BFLA, and mass assignment paths.
2. Write **explicit allow, implicit deny** rules, and handle unknown values and policy service failures.
3. Design an actor–action–resource–context matrix and role/attribute-based controls.
4. Separate authentication, policy decision, policy enforcement, and business invariants.
5. Ensure rules are enforced across every path to data: REST, export workers, storage, and admin.
6. Design negative tests, dependency failure tests, audit trails, and verifiable release gates.

## 2. Identifying Assets, Roles, and Business Flows

MeridianDocs has the following resources:

| Resource | Data / Privilege | Typical Risk Level |
| --- | --- | --- |
| Tenant | Organization config, policies, and billing | High |
| Membership | Actor, role, participation status, and expiration date | High |
| Contract | Contract content, status, and owning tenant | High |
| Contract attachment | Files containing PII or trade secrets | High |
| Approval | Approver, timestamp, workflow, and signature | High |
| Export job | Ability to generate a file containing multiple contracts | Very high due to data scope |
| Audit event | Evidence of sensitive actions | High |
| Public template | Sample template explicitly made public | Low if it contains no private data |

The scenario defines four business roles:

- **Viewer:** can view contracts belonging to the tenant for which this member has permission; cannot edit or bulk-export.
- **Editor:** can create and edit drafts and view permitted contracts; cannot self-approve their own edits if policy requires separation of duties.
- **Approver:** can approve contracts within the assigned scope and separation-of-duties rules.
- **Tenant Admin:** manages members and policies within their own tenant; has no global privileges over other tenants.

One account can be a Viewer in tenant A and a Tenant Admin in tenant B. Therefore, **a role cannot be interpreted without tenant context**. Membership status can be invited, active, suspended, or revoked. Only memberships meeting the active validity condition may be used to grant access.

### Core Tasks

1. List authorized contracts.
2. View the content of a specific contract.
3. Create a draft within a tenant.
4. Edit draft content.
5. Submit a contract for approval and approve/reject per workflow.
6. Grant/revoke member permissions.
7. Download attachments and generate data exports.
8. View explicitly public templates.

**Illustrative assumptions:** the system has PostgreSQL, a TypeScript API, an OIDC IdP, private object storage, an export worker, and a policy service that may be separated into its own service. The code snippets below are pseudocode illustrating security properties, not production-ready deployable artifacts.

## 3. Defining "Deny by Default" Precisely

An authorization decision must fully evaluate **principal, action, resource, context, and policy**. A response is considered permitted only when there is a verified explicit permit rule, no veto condition, and all mandatory information is still valid.

### Four Outcome Types to Distinguish

| Outcome | Meaning | Handling of Protected Action |
| --- | --- | --- |
| **PERMIT** | Authorization conditions evaluated and satisfied | May proceed, subject to state and expiration constraints |
| **DENY** | Explicit deny rule exists or no matching permit rule exists | Do not execute |
| **INDETERMINATE** | Missing/invalid information, policy error, untrusted result | Do not execute |
| **NOT_APPLICABLE** | No permit rule applies to the request | Do not execute |

The system may additionally define **UNAVAILABLE** for policy source errors; it is also not PERMIT. In API responses, DENY, INDETERMINATE, and UNAVAILABLE may be mapped differently to support operations, **but none of them may lead to executing a sensitive action**.

### Decision Rule

~~~text
PERMIT if and only if:
  (1) Principal is authenticated with the appropriate assurance level;
  (2) Permission applies in the active tenant and has not been revoked;
  (3) Action is permitted by policy on the verified resource;
  (4) Resource state and business conditions are valid;
  (5) No explicit deny / veto condition exists;
  (6) Policy decision, metadata, and information sources are trustworthy.

If any mandatory condition cannot be proven:
  DENY or UNAVAILABLE per contract, never auto-PERMIT.
~~~

This differs from "authenticated means allowed unless on a blocklist." Under deny by default, **the absence of a grant is a denial**, not an implicit allowance.

### A Subtle Point: Public Content

An endpoint for **public templates** may allow unauthenticated access if **there is an explicit allow rule for resources classified as public**. This is not "fail open." If public metadata cannot be verified or a record is unexpectedly switched to private, the endpoint must protect it according to the new state rather than inferring access from the ID once having been public.

## 4. Establishing Security Invariants Before Choosing a Framework

The following invariants must hold in every system state, including during rollouts or dependency degradation:

1. **Tenant isolation:** requests from tenant A never return or write tenant B data unless via an approved, scoped, and audited special path.
2. **Resource ownership:** a contract's tenant must be obtained from a trusted data source, not solely from URL parameters.
3. **No implicit privilege:** a user or service never gains new permissions when a role, policy, or context is missing.
4. **State integrity:** a Viewer cannot change state; an Approver only performs allowed state transitions.
5. **Separation of duties:** where policy requires, the creator/editor cannot self-approve the same contract version.
6. **Sensitive field minimization:** read access does not automatically imply permission to export PII, write internal metadata, or view audit logs.
7. **Deny on uncertainty:** policy timeout/invalid response, unknown tenant, stale membership, or invalid signature never opens access.
8. **Revocation effectiveness:** a revoked member cannot continue accessing resources via old URLs, queued export files, caches, or consumers.
9. **No bypass:** every HTTP, GraphQL, worker, CLI, and storage path is subject to an equivalent authorization model.
10. **Evidence and recovery:** privileged actions produce required audit evidence; restores never resurrect revoked permissions or deleted data.

An architecture document is valuable when each invariant has an **enforcement point, an owner, and a test**, rather than sitting as a list of recommendations.

## 5. Mapping Data Flows and Trust Boundaries

~~~mermaid
flowchart TD
    Client["Browser / Mobile / API client"] --> Edge["TLS ingress, gateway, rate limits"]
    Edge --> API["Contract API controller"]
    API --> Use["Application use case + enforcement"]
    Use --> PDP["Policy decision component"]
    Use --> Dom["Domain rules"]
    Use --> Repo["Scoped repository"]
    Repo --> DB[("PostgreSQL contracts, memberships")]
    Use --> Outbox[("Transactional outbox")]
    Outbox --> Queue["Queue"]
    Queue --> Worker["Export worker"]
    Worker --> Policy2["Recheck policy and tenant"]
    Policy2 --> Storage[("Private object storage")]
    Use --> Audit["Audit evidence"]
    Worker --> Audit
    IdP["Trusted IdP / JWKS"] --> API
~~~

The check paths in the diagram illustrate logic only; in implementation, the worker must still have a restricted-privilege repository/adapter and its own data access path. One must not conclude that a single arrow to a PDP guarantees system-wide authorization.

### Trust Boundaries That Must Be Explicit

| Boundary | Untrusted Input | Verification Required |
| --- | --- | --- |
| Client → Gateway | Body, URL, cookie, Authorization header | Format, TLS, rate/size limits, credentials |
| Gateway → API | Identity or tenant headers | Verified gateway origin, block forged headers |
| API → Use case | Resource ID, actor, and action | Verified principal; action and scope defined server-side |
| Use case → Policy | Membership, ownership, resource state | Data from trusted sources, policy version, freshness |
| Use case → DB | Query and DB role | Parameterized query, tenant scope, least privilege |
| Broker → Worker | Event type, job ID, tenant ID | Producer identity, job provenance, idempotency, current policy |
| Worker → Storage | Object key and file metadata | Private bucket, tenant binding, TTL, and download permission |
| Recovery → Production | Backup, policy, and deletion state | Restore gate, revoked permissions, and deletion state |

**Rule:** data passing through the gateway does not automatically become trusted. A client-supplied `tenantId` field remains untrusted data even after being parsed into a strongly typed DTO.

## 6. Threat Model: Analyzing from the Attacker's Objectives

Do not merely ask whether SQL injection exists; for a multi-tenant API, the critical question is **how can an already-authenticated actor abuse valid credentials to access resources that do not belong to them?**

| Threat | Assumed Exploit Path | Consequence | Control |
| --- | --- | --- | --- |
| **BOLA/IDOR** | Swap contractId to another tenant's ID | Contract disclosure/modification | Object authorization + scoped query |
| **Broken function-level authz** | Viewer calls approve/admin endpoint directly | Privilege escalation | Specific policy action, deny by default |
| **Mass assignment** | Send tenantId/ownerId/status in update JSON | Ownership transfer, unauthorized state change | Input allowlist + domain invariants |
| **Authn bypass** | Token with wrong issuer/audience, JWT alg confusion | Identity spoofing | Strictly configured verifier, issuer/audience/expiry |
| **Stale membership** | Role revoked but stale cache still permits | Permission resurrection | Revocation design, bounded freshness |
| **Policy outage bypass** | Induce timeout to trigger "allow on error" | Full policy bypass | Fail secure, never collapse errors into permit |
| **Cross-tenant cache leak** | Cache key uses only contractId or shared response | Cross-tenant data exposure | Scope-partitioned authz and caching |
| **Export amplification** | Submit job with forged tenantId and broad worker privileges | Bulk data exfiltration | Worker identity, queue provenance, reauthorization |
| **File URL misuse** | Share overly long-lived or leaked pre-signed URL | Out-of-scope content download | Short TTL, scope, revocation where needed, private storage |
| **Audit gap** | Grant admin or export without post-commit event | Investigation blind spot | Durable audit contract + privilege separation |
| **TOCTOU** | Permissions change after check but before write | Operation executed under stale permissions | Transaction/version/recheck per policy |
| **Restore resurrection** | Restore backup predating revocation/deletion | Deleted data/revoked permissions reappear | Restore gating + reconciliation |

### Key Assumptions

- An attacker may be a legitimate user of a tenant.
- Contract IDs may become known via emails, shared links, logs, or traffic analysis.
- An internal service or worker can also be compromised.
- Internal networks, hard-to-guess UUIDs, or "only admins know the URL" cannot be treated as authorization.
- Policy and membership changes can arrive between processing steps.

**Priority level:** BOLA controls on endpoints reading/exporting sensitive content and administrative paths must be verified before opening the API; remaining points are prioritized by blast radius and consequence.

## 7. MeridianDocs's Authorization Model

The following matrix shows an **illustrative** business policy, not default permissions for every SaaS:

| Action | Viewer | Editor | Approver | Tenant Admin |
| --- | :---: | :---: | :---: | :---: |
| contract:list (scoped) | Yes | Yes | Yes | Yes |
| contract:read (scoped) | Yes | Yes | Yes | Yes |
| contract:create | No | Yes | No | Yes |
| contract:update_draft | No | Yes | No | Yes |
| contract:submit_approval | No | Yes | No | Yes |
| contract:approve | No | No | Yes* | Yes* |
| contract:export_bulk | No | No | No | Yes** |
| membership:grant/revoke | No | No | No | Yes |
| audit:read_security | No | No | No | No*** |

Notes:

- \* Approval also requires the resource to be in pending-approval state, the approver not to be the creator/editor where separation of duties applies, and may require a specific contract scope.
- \** Export requires additional policy, quantity limits, purpose, and audit; not every admin is allowed to export all data by default.
- \*** Security audit has its own principal and use case, and is not automatically granted to tenant admins.

**Decisions must not rely solely on a role table.** Membership must carry tenant, active status, scope, and resource-level conditions. RBAC can determine permission groups, while ABAC evaluates additional attributes.

### Example Resource-Level Conditions

- contract.tenantId equals the tenant in the verified membership.
- contract.status is draft for update; submitted for approve.
- contract.deletedAt is null for normal read operations.
- actor is not on a suspension list.
- approval.scope permits this contract type.
- export has dedicated permission and policy-defined quota/rate/retention limits.
- resources marked confidential require appropriate scope and assurance level.

A NULL/unknown field for tenant, status, or permission **must never automatically map to public or active**.

## 8. Designing the API Surface with Zero Default Permissions

### Illustrative Endpoint List

| Method | Route | Action | Notes |
| --- | --- | --- | --- |
| GET | /v1/tenants/{tenantId}/contracts | contract:list | Server-verified scope; pagination |
| GET | /v1/tenants/{tenantId}/contracts/{contractId} | contract:read | Object-level authorization check |
| POST | /v1/tenants/{tenantId}/contracts | contract:create | Do not trust ownerId/tenantId from body |
| PATCH | /v1/tenants/{tenantId}/contracts/{contractId} | contract:update_draft | Field allowlist; version check |
| POST | /v1/tenants/{tenantId}/contracts/{contractId}/submit | contract:submit_approval | State transition |
| POST | /v1/tenants/{tenantId}/contracts/{contractId}/approve | contract:approve | SoD + transaction |
| POST | /v1/tenants/{tenantId}/contract-exports | contract:export_bulk | Create pending job; do not return file immediately |
| GET | /v1/tenants/{tenantId}/contract-exports/{jobId} | export:read_status | Actor must be authorized on the job |
| GET | /v1/tenants/{tenantId}/contract-exports/{jobId}/download | export:download | Recheck permission before issuing link |
| PUT | /v1/tenants/{tenantId}/members/{memberId}/role | membership:update_role | Properly scoped grant, audited |
| GET | /v1/public/templates/{templateId} | template:read_public | Explicit public policy + data classification |

**Route names do not guarantee authorization:** even if the URL contains tenantId, the application must verify that the principal holds a permitted membership and that the resource truly belongs to that tenant. If contractId belongs to another tenant, the URL's tenantId must never be used to "reassign ownership" of the contract.

### Default-Deny Route Rules

1. Every sensitive route must declare a known **policy action**.
2. New routes not yet mapped to a policy are blocked at build time or runtime by design.
3. "Public" is an explicitly reviewed declaration, never the default when an annotation is missing.
4. Every distinct HTTP method (HEAD, DELETE, OPTIONS, WebSocket upgrade) and alternate routing is evaluated separately.
5. Support/health endpoints must have classification and responses that do not over-expose information.
6. Any bypass privilege must have approval, TTL, scope, and audit, and must never be enabled via a debug request header.

## 9. Authentication: A Valid Identity Is Still Not Enough for Authorization

MeridianDocs uses OIDC access tokens. At the API boundary, the verifier is configured with the trusted issuer, audience, allowed algorithm set, key retrieval mechanism, and token lifecycle policy.

### What Must Be Verified

- Token signature using trusted keys and accepted algorithms **per configuration**, not per self-declared token header algorithm.
- Issuer and audience/purpose must match this API.
- `exp`, `nbf`, and other time constraints per policy, with bounded clock skew.
- Token used in its supported context; do not confuse ID tokens with access tokens.
- Session revocation/binding mechanisms for high-risk actions where needed.
- Service-to-service calls have distinct workload identities; do not assume "inside the VPC means trusted."
- Sessions, tokens, and credentials must never be written to logs, traces, or error responses.

### Distinguishing Actor from Tenant

~~~json
{
  "sub": "user-17",
  "iss": "https://identity.example.invalid/",
  "aud": "meridiandocs-api",
  "exp": 1790000000
}
~~~

This is an example payload, **not a signed token and not usable for authentication**. The token provides the subject identity; permissions within a tenant must be looked up/verified according to policy. A `tenant_roles` claim inside a token (if used by a system) still requires freshness and revocation policies.

### Never Use Client-Supplied Identity

Fields like `actorId`, `isAdmin`, or `role` in body, query, or arbitrary headers **are not authoritative sources**. If a gateway forwards identity to a backend via internal headers, the backend may trust them only when it is guaranteed that clients cannot spoof the headers and the gateway peer is authenticated on every ingress path.

## 10. Handling tenantId from the URL: Context Request, Not Source of Truth

Request:

~~~http
GET /v1/tenants/tenant-A/contracts/contract-77 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <example-token>
Accept: application/json
~~~

`tenantId` in the URL only expresses the **requested tenant**, and does not confirm the caller is authorized. Even if the user belongs to tenant A, `contract-77` may belong to B.

### Proper Sequence

1. Authenticate principal.
2. Parse route/body with strict schema, size limits, and format checks.
3. Determine requested tenant from URL and look up trusted membership.
4. Verify membership is active and has the relevant scope.
5. Load minimal resource metadata from a tenant-scoped query or through an access path permitted solely for authorization evaluation.
6. Evaluate action and domain conditions.
7. Only after PERMIT and point-of-use checks, return an allowlisted-field DTO.

**Do not** query a contract globally by ID and serialize the full object to "check if it is valid." If metadata must be read before authorization, that internal path must protect observability, limit results, and never return sensitive data to the caller.

### Anti-Pattern of an Incorrect Condition

~~~sql
-- ANTI-PATTERN: treats missing tenant as shared data and permits reading.
SELECT *
FROM contracts
WHERE id = :contract_id
  AND (tenant_id = :requested_tenant_id OR tenant_id IS NULL);
~~~

NULL does not mean public. Records without a tenant classification must be quarantined or handled per migration policy, never surfaced automatically in the API.

## 11. Policy Decision Point and Enforcement Point

**PDP (Policy Decision Point)** evaluates the request based on principal, action, resource, and context; **PEP (Policy Enforcement Point)** checks the decision and allows the use case to perform only authorized work.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as REST Controller
    participant App as Use Case / PEP
    participant Repo as Scoped Repository
    participant PDP as Policy Decision
    participant DB as PostgreSQL
    U->>API: GET /tenants/T/contracts/C
    API->>API: Validate access token, parse input
    API->>App: ReadContract(principal,T,C)
    App->>Repo: Fetch minimal metadata scoped to T
    Repo->>DB: SELECT id,tenant_id,status...
    DB-->>Repo: Metadata or missing
    App->>PDP: Evaluate(actor, read, resource, context)
    PDP-->>App: PERMIT / DENY / INDETERMINATE
    alt Verified PERMIT + state valid
      App->>Repo: Read allowed projection for T,C
      Repo-->>App: Authorized data
      App-->>API: Safe response DTO
      API-->>U: 200 (allowlisted fields)
    else Conditions not met
      App-->>API: Safe denial/unavailable
      API-->>U: 403/404/503 per contract
    end
~~~

### Where Does Policy Live?

A PDP can be an in-process library or a separate service. What matters is:

- A single versioned rule source with clear ownership.
- PEP covers every sensitive operation, not just controllers.
- Inputs have verified provenance; decision authority is never delegated to the client.
- Results are typed; invalid/unavailable are never collapsed into permit.
- Decisions carry sufficiently specific context and appropriate validity windows.
- The data layer enforces additional controls to reduce impact if the API makes a mistake.

**Deny by default does not mean calling the PDP on every line of code.** Enforcement can live at chosen use-case and data boundaries, combined with anti-bypass tests. Repeating scattered ad-hoc checks without a contract easily causes drift and inconsistencies.

## 12. An Explicit-Allow Policy with Clear Precedence

For MeridianDocs, we can describe an illustrative policy:

~~~text
evaluate(principal, action, contract, context):
  if principal invalid or session insufficient: DENY
  if context tenant is missing/mismatched: DENY
  if membership not active/current: DENY
  if contract tenant != context tenant: DENY
  if contract deleted/suspended: DENY
  if explicit tenant/legal/security block: DENY

  if action == contract:read:
    if role ∈ {viewer, editor, approver, tenant-admin}
       and resource ACL/visibility grants read:
      PERMIT

  if action == contract:update_draft:
    if role ∈ {editor, tenant-admin}
       and contract.status == draft
       and version check satisfied:
      PERMIT

  if action == contract:approve:
    if approver grant valid
       and contract.status == submitted
       and actor not disallowed by separation-of-duties:
      PERMIT

  if action == contract:export_bulk:
    if explicit export grant valid
       and scope/quota/classification policy satisfied:
      PERMIT

  otherwise: DENY
~~~

### When Policies Use Multiple Roles

If an actor holds multiple roles, there must be a documented **combining rule**: for example, explicit deny overrides allow, or results combine per engine policy. Never let two implementations (REST and worker) default to different logic because one uses "first match" and the other uses "any allow."

### Unknown Values

- `role = null` is not Viewer.
- Unrecognized `membership.status` is not Active.
- Unknown `contract.classification` is not Public.
- Missing or mismatched `policyVersion` is not the current version.
- An unverifiable approval condition is not "not applicable."

All such cases lead to denial or unavailable status per policy, never automatic authorization.

## 13. API Status Codes and Error Information: Secure Yet Operable

A deny-by-default design must **distinguish error semantics**:

| Case | Suggested HTTP | Notes |
| --- | --- | --- |
| Missing or invalid credentials | 401 | Protocol-appropriate WWW-Authenticate when applicable |
| Authenticated principal but denied | 403 | Do not disclose unauthorized resource content |
| Avoid disclosing resource existence | 404 | Apply consistently per threat model |
| Invalid input | 400 or 422 | Do not leak internal data |
| Version/state conflict | 409 | Do not execute invalid state transition |
| Rate limit | 429 | Do not use rate limiting as a substitute for authz |
| Mandatory policy or dependency unavailable | 503 | Never turn into 200/permit |
| Async work durably accepted | 202 | Do not claim completion |

Not every DENY needs detailed client-facing reasons; the response can use a consistent error code and request ID. Internal logs must also limit recorded data and access privileges.

### Example Response

~~~json
{
  "error": {
    "code": "RESOURCE_UNAVAILABLE_OR_FORBIDDEN",
    "message": "Unable to access the requested resource.",
    "request_id": "req-52f1"
  }
}
~~~

Choosing between 403 and 404 should balance usability and resource existence probing. Changing the HTTP status code alone does not eliminate other side channels such as timing, response length, search counts, or access logs.

## 14. Body Allowlisting Against Mass Assignment and Hidden Privileges

Consider a draft update request:

~~~json
{
  "title": "Service Agreement",
  "description": "Draft version 2",
  "tenantId": "tenant-B",
  "ownerId": "user-999",
  "status": "approved",
  "isPublic": true
}
~~~

If the backend binds the request body directly to an ORM entity, an attacker can alter tenant, owner, or status even though the API appears to allow editing only the title. **Deny by default must apply at both property level and action level.**

### Illustrative Input Contract

~~~typescript
type UpdateDraftInput = {
  title?: string;
  description?: string;
  expectedVersion: number;
};

function parseUpdateDraftInput(raw: unknown): UpdateDraftInput {
  // Real schema validator:
  // - permits only title, description, expectedVersion;
  // - rejects unknown fields;
  // - enforces length/type bounds and valid value checks.
  return strictUpdateDraftSchema.parse(raw);
}
~~~

Fields such as `tenantId`, `ownerId`, `status`, `createdBy`, and `isPublic` **are not part of the update contract**. They change only through separately protected use cases and domain invariants. Frontend checks can aid UX but never replace backend validation.

## 15. Returned Data: Explicit Response Projection

When an actor is authorized to read a contract, that does not imply permission to read every internal field such as billing linkage keys, support accounts, risk assessment details, and internal history.

~~~typescript
type ContractView = {
  id: string;
  title: string;
  status: "draft" | "submitted" | "approved";
  updatedAt: string;
};

function contractToView(data: AuthorizedContract): ContractView {
  return {
    id: data.id,
    title: data.title,
    status: data.publicStatus,
    updatedAt: data.updatedAt
  };
}
~~~

**Do not serialize the entire ORM entity** and rely on a field-hiding annotation being applied correctly on every endpoint. Any new field added to a schema requires reviewing where it appears across DTOs, audit, search, export, cache, and logs.

### Field Classification

| Field Group | Display Condition |
| --- | --- |
| Title, basic status | Resource read permission and valid display purpose |
| Confidential content | Appropriate scope/classification |
| Attachment metadata | Attachment read permission, without exposing internal object keys |
| Signers / PII | Purpose and permission for identity data |
| Internal fraud/risk notes | Specialized administrative use case and principal |
| Secrets, keys, or provider tokens | Never include in standard responses |

An output DTO is an additional layer of defense; it does not replace authorization checks in the use case or data store.

## 16. Designing Use Cases with Non-Bypassable Enforcement Points

In MeridianDocs, controllers cannot call the database arbitrarily. They only pass parsed requests and verified principals to **action-specific use cases**.

### TypeScript Pseudocode

~~~typescript
type Principal = {
  subjectId: string;
  tokenIssuer: string;
  authenticationAssurance: "standard" | "step-up";
};

type ContractMetadata = {
  id: string;
  tenantId: string;
  classification: "internal" | "confidential";
  status: "draft" | "submitted" | "approved";
  version: number;
};

type PolicyDecision =
  | { kind: "permit"; policyVersion: string; expiresAtMs: number }
  | { kind: "deny"; reason: string }
  | { kind: "unavailable"; reason: string };

interface ContractReader {
  metadataForTenant(tenantId: string, id: string):
    Promise<ContractMetadata | null>;
  viewForTenant(tenantId: string, id: string):
    Promise<ContractView | null>;
}

interface ContractPolicy {
  evaluate(input: {
    principal: Principal;
    action: "contract:read";
    resource: ContractMetadata;
    requestedTenantId: string;
  }): Promise<PolicyDecision>;
}

class ReadContractUseCase {
  constructor(
    private reader: ContractReader,
    private policy: ContractPolicy
  ) {}

  async execute(
    principal: Principal,
    requestedTenantId: string,
    contractId: string
  ): Promise<ContractView> {
    const meta = await this.reader.metadataForTenant(
      requestedTenantId,
      contractId
    );
    if (!meta || meta.tenantId !== requestedTenantId) {
      throw new SafeNotFoundError();
    }

    const decision = await this.policy.evaluate({
      principal,
      action: "contract:read",
      resource: meta,
      requestedTenantId
    });

    if (decision.kind === "unavailable") {
      throw new PolicyUnavailableError();
    }
    if (
      decision.kind !== "permit" ||
      decision.expiresAtMs <= Date.now()
    ) {
      throw new SafeNotFoundError();
    }

    // Production must prevent TOCTOU between metadata, policy, and data read.
    const view = await this.reader.viewForTenant(
      requestedTenantId,
      contractId
    );
    if (!view) throw new SafeNotFoundError();
    return view;
  }
}
~~~

**Important warning:** this is only a structural model, not a complete secure implementation. `policy.evaluate` itself must verify current membership, resource classification, scope, actor/action/resource, and policy version; permit results must not be forgeable. The repository scopes data by tenant, while determining which tenants an actor has access to is the policy's responsibility using trusted data sources.

In practice, fetching metadata, evaluating authorization, and reading content can be combined in a transaction or use version binding to avoid the resource changing ownership or being revoked between two reads. In particular, **never use stale metadata to authorize reading newer content** when policy requires strong consistency.

## 17. Repository and SQL: Closing Cross-Tenant Access Paths

Even when the use case calls the PDP, the repository should still act as a defensive layer. A query using only `contract_id` could be invoked by a new job or unreviewed code.

### Scoped Query

~~~sql
-- Illustrative PostgreSQL: tenant_id must be verified by use case/policy.
SELECT id, title, status, updated_at
FROM contracts
WHERE id = :contract_id
  AND tenant_id = :authorized_tenant_id
  AND deleted_at IS NULL;
~~~

A valid query must use **parameterization**, never dynamic SQL concatenation from `contractId`, `sortField`, or unverified `tenantId`.

### Dangerous Anti-Pattern

~~~sql
-- ANTI-PATTERN: any contract matching the ID is returned.
SELECT *
FROM contracts
WHERE id = :contract_id;
~~~

The second query is not inherently wrong in every internal context: a dedicated policy-evaluation component might need limited-scope metadata. However, if a repository used to return user-facing data lacks equivalent enforcement, it becomes a BOLA path.

### Additional Measures

- API DB roles have privileges only on required tables/views, never superuser.
- Fields unnecessary for the use case are neither SELECTed nor serialized.
- DB constraints protect tenant relationships and invariants; e.g., composite tenant foreign keys where schema design fits.
- Search indexes and warehouses with separate access paths must enforce or recheck permissions.
- Avoid exposing database connections or admin APIs through controllers.
- Limit row counts, query timeouts, and pagination bounds to reduce overload risk.

If RLS is used, verify the **effective** privileges of the application role, table owners, `BYPASSRLS`, and how tenant context is set. RLS adds defense only when configuration and testing match production reality; it does not replace workflow policies.

## 18. Illustrative RLS: Additional Protection, Not a Replacement for Use Cases

PostgreSQL Row-Level Security can restrict rows a role is allowed to read/write. A simplified example with tenant context set **by an authenticated server** inside a transaction:

~~~sql
-- PostgreSQL DDL pseudocode subject to deployment constraints.
ALTER TABLE contracts ENABLE ROW LEVEL SECURITY;

CREATE POLICY contract_tenant_scope
ON contracts
FOR ALL
TO app_contract_role
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Essential limitations of this example:**

1. `tenant_id` in the example schema is a UUID; if a domain uses another string type, adjust accordingly.
2. `app_contract_role` must not have RLS bypass privileges, and must not use owner/superuser roles per engine behavior.
3. When tenant context is absent, the expression matches no rows, but different role and function configurations still need testing.
4. A GUC value like `app.tenant_id` **is not authenticated by the DB itself**. Ensure only the trusted server sets the value per request and users cannot execute SQL to alter it.
5. Connection pools must prevent tenant context leakage across requests: use transaction-scoped settings and reset properly.
6. The policy checks tenant only; it **does not** check actor, resource ACL, separation of duties, or export permission.
7. Other tables/data regions, views, `SECURITY DEFINER` functions, and backup paths require separate review.

RLS is effective for limiting impact when an application query omits a predicate. However, **function-level deny by default** must still be enforced in the API/use case, because an app could use a valid tenant to perform an action beyond the user's role.

## 19. Preventing TOCTOU: Permissions Can Change Between Check and Action

Suppose an Approver is permitted to approve a contract at T1. Before the transaction commits at T3, the contract is canceled at T2 or the Approver's permission is revoked. If the application relies on a stale permit without consistency rules, it may write an invalid state.

### Defense Model

- Check domain state at commit time: version or optimistic concurrency.
- Constrain updates by tenant, resource ID, prior state, and expected version.
- For permissions that must remain valid at commit, re-evaluate using appropriate transaction/policy mechanisms.
- If policy allows a short-lived decision snapshot, explicitly document the risk and revocation conditions.
- When compare-and-swap updates zero rows, return conflict/deny, never report success.

Example:

~~~sql
-- Must only be called after action and resource authorization.
UPDATE contracts
SET status = 'approved',
    approved_by = :authorized_actor,
    version = version + 1
WHERE id = :contract_id
  AND tenant_id = :authorized_tenant
  AND status = 'submitted'
  AND version = :expected_version
  AND submitted_by <> :authorized_actor
RETURNING id, version;
~~~

The expression `submitted_by <> actor` illustrates only one separation-of-duties condition. Real policies may need to consider the last editor, groups, delegations, history, and contract type. **Do not treat a single SQL statement as complete authorization**; additionally, verify the returned row count and record audit logs matching the committed state.

## 20. Domain Invariants and Distinguishing "Permitted" from "Valid"

Two independent questions:

1. **Authorization:** is the actor allowed to perform this action on this resource?
2. **Domain validity:** is the resource currently in a state that permits that transition or side effect?

For example, a Tenant Admin may have permission to update a draft, but that does not mean they can edit the contents of an already-signed and finalized contract. Conversely, a contract being in `draft` does not grant a Viewer edit rights.

### Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: editor.submit (authorized)
    Submitted --> Approved: approver.approve (authorized + SoD)
    Submitted --> Draft: approver.request_changes
    Draft --> Canceled: authorized cancel
    Submitted --> Canceled: authorized cancel
    Approved --> Archived: retention/lifecycle action
~~~

State transitions not shown in the diagram must be rejected until explicit policy and domain rules exist. Never open an arbitrary `PATCH` status endpoint to "reuse" across all steps.

### Protecting Separation of Duties

Instead of checking only the Approver role, policy should verify:

- the approver holds a valid grant for the tenant and contract type;
- they are not on a conflict-of-interest list / are not the same principal who edited in a prohibited context;
- the version being approved is the version submitted for approval;
- the request meets the required assurance level or approval threshold;
- the result is audited upon transaction commit.

## 21. List, Search, and Pagination: Deny by Default Is Not Just for GET by ID

Many authorization bugs occur not in `GET /{id}` but in list, search, filter, or aggregation endpoints.

### List Endpoint

Do not fetch all contracts and filter on the frontend. A suitable pattern:

~~~sql
SELECT id, title, status, updated_at
FROM contracts
WHERE tenant_id = :authorized_tenant
  AND deleted_at IS NULL
  AND (
    classification = 'internal'
    OR id IN (
      SELECT resource_id
      FROM contract_read_grants
      WHERE principal_id = :authorized_actor
    )
  )
ORDER BY updated_at DESC, id DESC
LIMIT :capped_page_size;
~~~

This query is illustrative only; grants must match tenant, validity, role/policy, and have proper indexes. Do not use dynamic `ORDER BY` from unallowlisted input. Pagination cursors must bind to the exact query scope/filter and be protected against tampering if they carry meaningful state.

### Commonly Missed Risks

- **Total count:** total contract count in a tenant can leak information if a user may only view a subset.
- **Autocomplete/snippets:** returning titles or excerpts before authorization.
- **Sorting/filtering:** using a sensitive field as an oracle even when not returned directly.
- **GraphQL nested resolvers:** root query is authorized, but nested documents/attachments are not.
- **Bulk retrieval:** a list of IDs containing resources from multiple tenants; return only authorized objects, while preventing the endpoint from serving as an unauthorized object-existence oracle.
- **Cache:** a response generated for a high-privilege actor must never be reused by a low-privilege actor.

### Search Indexes Are Replicas, Not Sources of Truth

A search service may retain deleted or newly privatized documents. The API path must verify access before returning sensitive snippets; reindexing and deletion propagation must be included in the threat model. Search index results can serve as **candidate IDs**, after which the backend loads records under current scope and policy.

## 22. Asynchronous Export: Permissions Must Be Checked More Than Once

Export is a high-risk operation because it can copy many records into a downloadable file. MeridianDocs uses a queue to process files in the background.

### Proposed Flow

~~~mermaid
sequenceDiagram
    actor U as Tenant Admin
    participant API as Export API
    participant Auth as Policy
    participant DB as Database + outbox
    participant Queue as Broker
    participant W as Export worker
    participant Store as Private storage
    U->>API: POST /contract-exports
    API->>Auth: Evaluate export grant + scope/quota
    alt Permit
      API->>DB: Save job intent and outbox atomically
      API-->>U: 202 Accepted + job ID
      DB->>Queue: Publish durable event
      Queue->>W: Deliver job ID (at-least-once)
      W->>DB: Load job, principal, tenant, scope, revocations
      W->>Auth: Re-evaluate sensitive export authorization
      alt Still permitted
        W->>DB: Query permitted records with tenant scope
        W->>Store: Write encrypted private artifact
        W->>DB: Mark completed + TTL / audit
      else Revoked/invalid
        W->>DB: Mark rejected, no artifact
      end
    else Denied/unavailable
      API-->>U: Denial / service unavailable
    end
~~~

### Safety Constraints

1. Job creation requests must authenticate and authorize export with a specific scope.
2. Jobs are stored with server-generated ID, tenant, actor, classification, policy/scope, and expiration.
3. Broker messages carry only minimal ID/metadata, never full documents or tokens.
4. Workers verify message origin, load the job from DB, and **recheck authorization at execution time** if policy requires; never trust a self-declared `tenantId` in a message.
5. Output contains only currently permitted records, with row limits and data minimization.
6. Files are encrypted/stored privately with short retention, never automatically public.
7. Download links enforce reauthorization and TTL; revoked permissions must be handled.
8. Workers are idempotent; retries never produce duplicate files or corrupt state.
9. Audit records request accepted, permission checked, completed/denied, and file downloads as required.
10. Indeterminate results must never be reported as "export completed."

**`202 Accepted` differs from `200 OK` with a generated file.** The API must not return final success before the job executes and passes all conditions.

## 23. File Download and Pre-Signed URLs: A Distinct Capability

MeridianDocs stores attachments and exports in private object storage. Two common approaches are proxying downloads through an authorized backend or issuing a short-lived signed URL after authorization.

### Safe URL Issuance Path

~~~text
Client requests download:
  -> Authenticate principal
  -> Resolve attachment and its tenant/resource
  -> Check action "attachment:download" + classification
  -> Validate not deleted/revoked and required assurance
  -> Issue limited-use or short-lived URL if policy allows
  -> Audit decision and issue event
~~~

A signed URL is a **bearer capability**: whoever holds the URL can access the object within its validity window per storage mechanism. Therefore:

- Do not log full URLs to analytics, referrers, or unintended emails.
- Restrict method, object key, expiry, and usage constraints where supported by the storage platform.
- Assess the risk of permission revocation occurring before the URL expires; short TTLs do not always satisfy immediate revocation requirements.
- Object keys must be determined server-side; never let clients point to another bucket/tenant.
- Never assume an unguessable URL equals indefinite secure access.
- Files containing PII must have dedicated retention, deletion, and incident handling.

If regulations mandate checking permissions on every download, an authorizing download proxy or a revocable capability mechanism should be preferred over long-lived URLs.

## 24. Cache, CDN, and API Gateway: Preserving Actor Scope

An API may enforce authorization properly, yet a CDN caching an admin's response under a key containing only the URL can serve that content to someone else.

### Cache Review Questions

- Does the response contain truly public data or does it depend on user/tenant/role?
- Does the cache key bind tenant and necessary context?
- Could another token/cookie hit the same sensitive cache entry?
- Can a policy change or permission revocation allow stale data to remain served?
- Could caching 403/404 responses leak resource state across principals?
- Are proper cache headers set so browsers/proxies do not share private data?
- If the cache fails, could a fallback inadvertently serve unauthenticated data?

### Approach

For confidential contracts, default to **private/no-store as required** and allow caching only with explicit policy, scope, invalidation, and testing. For public templates, explicit public caching may be enabled after verifying data classification and refresh rules.

Never treat a cache as an authorization source. Current permissions must be preserved before returning sensitive data, even on a cache hit.

## 25. API Permissions and Worker Permissions Must Be Compatible

A system easily fails when:

- The API enqueues a job under the real actor's permissions, but the worker runs under a "system-admin" role without scope checks.
- Admin CLIs bypass policy because they run only on an internal network.
- Another service calls a repository without going through the PEP.
- Event consumers trust `actorId`/`tenantId` fields from payloads emitted by unverified sources.
- Service accounts hold read permissions across all tenants "for easier support" when only a subset is needed.

### Principal Propagation Contract

A background task might carry:

~~~json
{
  "job_id": "job-92cd",
  "job_type": "contract.export",
  "tenant_ref": "tenant-A",
  "requested_by": "user-17",
  "policy_scope_ref": "grant-abc",
  "created_at": "2026-12-03T10:15:00Z"
}
~~~

This is example metadata, **not proof of authorization**. The worker must fetch the authoritative job record and verify scope/origin; if permissions could be revoked while queued, it must re-evaluate. Worker identity should only grant the infrastructure capabilities required for the task.

### Choosing a Background Task Permission Model

| Model | Typically Suitable For | Safeguards Required |
| --- | --- | --- |
| Run as requester's delegated scope | Sensitive tasks acting on behalf of a user | Delegation lifetime, revocation, scope |
| Run as bounded service identity | System tasks with a clear owner | Never grant global permissions; validate job and tenant |
| Privileged maintenance | Approved migrations/DR | JIT, approval, audit, time bounds |

**Never grant a worker global privileges merely because it runs without direct interactive user presence.**

## 26. Handling Policy Service Failures: Failing Securely Properly

A critical mistake is:

~~~typescript
// ANTI-PATTERN: critically flawed.
async function canAccess(): Promise<boolean> {
  try {
    return await policyEngine.check();
  } catch {
    return true; // Policy outage => all requests permitted.
  }
}
~~~

Instead, use typed outcomes and handle them per contract:

~~~typescript
type Decision =
  | { kind: "permit"; validUntilMs: number; policyVersion: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; cause: string }
  | { kind: "invalid"; cause: string };

function mayProceed(decision: Decision): boolean {
  return decision.kind === "permit" &&
    decision.validUntilMs > Date.now();
}
~~~

`mayProceed` only illustrates **state-based default deny** logic; production must verify that the decision genuinely corresponds to the actor, action, resource, tenant, and trusted source under evaluation. Never allow a client to supply an object with `kind = permit` to bypass checks.

### Decision Table on Dependency Failure

| Scenario | Behavior |
| --- | --- |
| PDP returns valid deny | Deny with a safe response |
| PDP times out or policy missing | Do not execute; may return 503 |
| PDP returns invalid signature/version | Do not execute, alert, and investigate |
| Membership store state unknown | Do not treat membership as active |
| KMS cannot decrypt | Do not return plaintext; use valid DR or halt |
| Properly classified public template | May continue via approved public path |
| Policy update fails mid-way | Do not grant new permissions; verify state and recover |

For policies requiring immediate revocation, **stale cached policies cannot automatically act as a safe fallback**. If signed, TTL-bounded policy snapshots are used, revocation design, classification, and task scope must be evaluated beforehand.

## 27. Rate Limiting and Abuse Controls Do Not Replace Authorization

Rate limiting reduces brute-force, enumeration, and overload risks, yet **a single request returning another tenant's data is still an authorization failure**.

Limits to evaluate:

- Request rate per client, account, tenant, endpoint, and action.
- Body size, number of resource IDs in bulk APIs, GraphQL query depth.
- Quotas and concurrency for export, download, search, invite, and approval.
- Pagination limits, query timeouts, complexity budgets, and resource consequences.
- Conditions for identifying the true subject when proxies or NAT mask IP addresses.
- Defending against attackers intentionally inducing PDP timeouts to trigger weaker fallbacks.

Under overload, the system may **load shed** and return 429/503, but must never bypass authentication, policy, or data classification to optimize latency.

## 28. Audit: Recording "Requested," "Denied," and "Committed" Separately

Audit logs must reflect **actual outcomes**, not just that a request passed through a controller. For MeridianDocs, sensitive actions include:

- Granting/revoking memberships and roles.
- Approving/canceling contracts and transferring ownership.
- Exporting or downloading sensitive data.
- Enabling/modifying policies or workflows.
- Using break-glass access and administrative tools.
- Restoring or replaying data/roles.

### Illustrative Audit Event

~~~json
{
  "event_type": "contract.approval",
  "event_id": "evt-2301",
  "actor_ref": "user-17",
  "tenant_ref": "tenant-A",
  "resource_ref": "contract-77",
  "action": "contract:approve",
  "decision": "permit",
  "outcome": "committed",
  "policy_version": "policy-v18",
  "resource_version": 9,
  "request_id": "req-90a1",
  "occurred_at": "2026-12-03T10:16:00Z"
}
~~~

This information may still constitute linkable personal data; restrict read access, retention, and encryption accordingly. Never log tokens, contract contents, passwords, or entire PDFs just for debugging.

### Binding Audit to Transactions

~~~mermaid
sequenceDiagram
    participant API as Approval use case
    participant DB as PostgreSQL transaction
    participant Pub as Outbox publisher
    participant A as Audit store
    API->>DB: UPDATE contract + INSERT audit_outbox
    DB-->>API: Commit succeeded
    API-->>API: Return committed status
    Pub->>DB: Read committed outbox
    Pub->>A: Publish with event ID (retry possible)
    A-->>Pub: Persist / acknowledgement
~~~

If the transaction rolls back, no committed-outcome event may be emitted. If the publisher is offline, the outbox retains records for retry; consumers need idempotency because events may be redelivered. For mandatory audits, this pattern narrows the gap between commit and evidence capture, though storage integrity, retention, backlog, and DB failures must still be designed for.

## 29. Not Leaking Outcomes via Metrics, Traces, and Errors

An API can properly deny an HTTP request yet still leak information via:

- Logs containing full URLs/queries/bodies with document titles or tokens.
- Trace span attributes containing secrets or plaintext.
- Error messages stating "Contract belonging to tenant-B does not exist in tenant-A."
- Metrics labeled with email addresses or contract IDs, causing cardinality explosions and data exposure.
- GraphQL error paths exposing nested resource metadata.
- Noticeable timing differences between "resource exists without permission" and "does not exist."

### Exposure Policy

- Client error responses carry code, request ID, and a safe message.
- Internal logs carry reason codes and minimal subject/resource references for investigation.
- Never place secrets/PII in URLs that may appear in proxy logs.
- Apply field allowlists for logging/tracing and verify logs in negative tests.
- Consider minimizing resource-existence differentiation when the threat model demands it.
- Never disable auditing during an attack simply because traffic spikes; use safe buffering/aggregation suited to the event type.

An endpoint that **denies properly** yet logs the entire contract fails confidentiality.

## 30. Policy Rollout and Migration Must Not Temporarily Open Access

When migrating from "authenticated means allowed" to deny by default, legacy systems often have uninventoried clients and jobs. Enabling policies blindly can accidentally block legitimate users; if teams react by enabling "allow all," they defeat security goals.

### Transition Strategy

1. Inventory entrypoints, actions, resource types, tenant classes, and clients.
2. Define policy contracts, explicit public routes, and owned exceptions.
3. Deploy PDP/PEP and data-layer controls; add negative tests first.
4. **Shadow evaluation** can log discrepancies between old and new policies, but never use shadow PERMITs to grant additional access.
5. Roll out sensitive operations via canary or per tenant, observing denials and errors.
6. When the new policy has issues, halt rollout and fix the policy with review—never add "permit all on error."
7. Revoke legacy bypasses, overly broad worker privileges, and temporary flags after entry paths are verified.
8. Test both old and new application versions during the deployment window and DR paths.

### Difference Between Business Availability and Security Invariants

A new policy may mistakenly deny a legitimate operation, impacting service availability. Teams need rapid config remediation with **review, versioning, audit, and rollback/roll-forward**, without breaking the invariant "unauthorized callers never receive another tenant's data."

Therefore, release gates measure both **false denies affecting business** and **false permits affecting security**; for severe data-exposure flaws, protection takes priority in stop-release decisions.

## 31. Deny-by-Default Test Matrix: Do Not Test Only Happy Paths

To prove deny by default, tests must cover **both valid actions and invalid or incomplete variants**. An API test confirming a Viewer successfully reads their own contract does not tell you whether the Viewer is blocked from reading someone else's contract.

### Subject and Context Matrix

| Actor or Context | Resource | Action | Expected |
| --- | --- | --- | --- |
| Active Viewer tenant A | Permitted contract in A | read | PERMIT |
| Active Viewer tenant A | Confidential contract in B | read | DENY, no metadata leaked |
| Active Viewer tenant A | Contract in A | update_draft | DENY |
| Active Editor tenant A | Valid draft in A | update_draft | PERMIT with matching version |
| Active Editor tenant A | Approved contract in A | update_draft | DENY due to domain state |
| Active Approver tenant A | Contract they created, self-approval disallowed | approve | DENY |
| Active Approver tenant A | Independently submitted contract, valid scope | approve | PERMIT when conditions met |
| Tenant B Admin | Contract in A | export | DENY |
| Suspended/revoked membership | Contract in former tenant | read | DENY |
| Principal without token | Any private contract | read | Do not execute |
| Token with wrong issuer/audience/signature | Any private contract | read | Do not execute |
| Unrecognized role | Private contract | read | DENY |
| Empty or mismatched tenant context | Private contract | read | DENY |
| PDP timeout/invalid | Private contract | export/approve | Do not execute |
| Public caller | Valid explicit public template | read_public | PERMIT per public policy |
| Public caller | Contract formerly public, now private | read | DENY |

### Evidence Must Verify Multiple Layers

A negative test passes only when:

1. The response returns no unauthorized data via body, headers, or errors.
2. No state change occurs in the database, queue, storage, or providers.
3. Cache/search/export provide no side path returning the same data.
4. Audit/telemetry records appropriate reason codes without logging secrets.
5. Execution results are verified from trusted principals and environments.

**Tests asserting only `status code = 403` are insufficient**: a handler can return 403 after writing data or logging PII.

## 32. Testing at Object, Field, Function, and Tenant Levels

These test groups verify distinct properties.

### 32.1. Object-Level Authorization

Vary `contractId` across cases:

- Same tenant, authorized.
- Same tenant, not in permitted ACL.
- Different tenant.
- Deleted/revoked contract.
- Contract transitioning state after policy evaluation.

Do not treat hard-to-guess UUIDs as BOLA protection.

### 32.2. Function-Level Authorization

Directly invoke create, submit, approve, export, and update-membership APIs using Viewer/Editor/Approver/Admin across different tenants. Do not rely on UI button hiding.

### 32.3. Field-Level Authorization

Submit undeclared fields: `ownerId`, `tenantId`, `approvedBy`, `status`, `isPublic`, or `role`. Ensure the API **rejects or ignores them under explicit policy**, without unauthorized column/property changes. Verify responses do not automatically expose newly added entity fields.

### 32.4. Cross-Tenant Isolation

Use at least two tenants with identically named resources, different roles, and overlapping memberships. Test direct data access, list, search, pagination, workers, downloads, and DB roles.

### 32.5. Temporal Authorization

Revoke permissions before the request, between request and commit, after queuing a job, and after file generation before download. Verify revocation design at each milestone, especially for pre-signed URLs and policy caches.

### 32.6. Dependency Degradation

Simulate timeouts/invalid responses from PDP, KMS, DB, queue, or audit sink. Ensure the system never opens permissions, fakes success, or drops mandatory audits.

## 33. TypeScript Test Example: Authorization Contract at the Use Case

~~~typescript
// Pseudocode tests; fixtures/mocks must be backed by integration tests.
describe("ReadContract deny-by-default", () => {
  it("denies a resource owned by another tenant", async () => {
    const actor = principal("user-17");
    const app = useCaseWithFixture({
      contractId: "contract-B",
      tenantId: "tenant-B"
    });

    await expect(
      app.execute(actor, "tenant-A", "contract-B")
    ).rejects.toThrow(SafeNotFoundError);

    expect(sensitiveDataReaderSpy).not.toHaveBeenCalled();
  });

  it("does not allow when the policy dependency is unavailable", async () => {
    const actor = principal("user-17");
    const app = useCaseWithPolicyUnavailable("tenant-A");

    await expect(
      app.execute(actor, "tenant-A", "contract-A")
    ).rejects.toThrow(PolicyUnavailableError);

    expect(sensitiveDataReaderSpy).not.toHaveBeenCalled();
  });

  it("does not treat a missing policy rule as permit", async () => {
    const decision = await testPolicy.evaluate({
      actor: principal("user-17"),
      tenant: "tenant-A",
      action: "contract:unknown-future-action",
      resource: contract("contract-A", "tenant-A")
    });

    expect(decision.kind).not.toBe("permit");
  });
});
~~~

Helpers are pseudocode. Real tests must run integration/end-to-end against real middleware, DB roles, policy versions, and runtime configuration. Mocks can return configured deny/permit values without catching real bypass paths.

### Mutation Testing

A useful check is temporarily changing the tenant equality check to `true`, removing the membership check, or turning the policy-unavailable branch into `permit` **in a test environment**, then verifying negative tests fail. If tests stay green, the suite is not actually enforcing the corresponding invariant.

## 34. API Contracts and OpenAPI: New Routes Must Self-Declare Permissions

OpenAPI helps describe authentication and responses, but **security schemes alone do not express object-level authorization**. APIs with OAuth scopes must still enforce tenant/resource rules at runtime.

### Illustrative OpenAPI Snippet

~~~yaml
openapi: 3.0.3
info:
  title: MeridianDocs Contract API
  version: 1.0.0
paths:
  /v1/tenants/{tenantId}/contracts/{contractId}:
    get:
      operationId: readContract
      summary: Read a contract only when explicitly authorized
      security:
        - bearerAuth: []
      x-required-action: contract:read
      parameters:
        - name: tenantId
          in: path
          required: true
          schema:
            type: string
        - name: contractId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Authorized contract projection
        "401":
          description: Missing or invalid authentication
        "403":
          description: Action not permitted
        "404":
          description: Resource not accessible or not found
        "503":
          description: Required policy dependency unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

The `x-required-action` field is an **illustrative organization-defined extension**, not automatically enforced by OpenAPI. Pipelines can use this extension to require every sensitive operation to map to a known policy action, while the backend must still enforce actual permissions.

### Contract Tests

- Routes without declared actions must be flagged, except explicit public endpoints.
- Action or response-field changes require security and version-compatibility review.
- Never allow a new HTTP method to inherit broad permissions by default.
- Test old clients and new API versions, including alternate hosts/paths.
- Ensure external API documentation does not advertise "fallback allow" behavior or sensitive details.

## 35. CI/CD Gates and Pre-Release Evidence

A reliable deny-by-default design must be **continuously verified**, not dependent on a reviewer's memory.

~~~mermaid
flowchart TD
    Commit["Code + policy change"] --> Map["Route-action mapping and inventory"]
    Map --> Static["Static checks: secret, SQL, unsafe field mapping"]
    Static --> Tests["Unit + contract + negative tests"]
    Tests --> Integration["IAM/DB/grants + queue + storage integration"]
    Integration --> Fault["PDP unavailable, replay, revoked credentials"]
    Fault --> Risk["Threat model diff + risk review"]
    Risk --> Gate{"Critical invariants PASS?"}
    Gate -->|"No"| Stop["Block release / fix + retest"]
    Gate -->|"Yes"| Canary["Canary with security telemetry"]
    Canary --> Monitor{"Security canaries and SLOs met?"}
    Monitor -->|"No"| Stop
    Monitor -->|"Yes"| Promote["Promote + monitor"]
~~~

### Blocking Conditions

1. Any endpoint returns private data without object authorization.
2. Any cross-tenant test or Viewer-calling-admin-action test succeeds unauthorizedly.
3. A policy outage causes a sensitive action to be permitted.
4. A new service/DB account holds unapproved broad permissions.
5. An export worker lacks scoping or skips reauthorization.
6. Attachment links can be accessed across unauthorized scopes/tenants.
7. Audits of privileged changes can be lost without an approved mechanism.
8. Schema or recovery changes resurrect revoked permissions or deleted data.

These checks can be scoped by relevant changes to optimize CI/CD runtime, but tests must never be **skipped and treated as passed**. Evidence must be bound to the build, policy version, and target environment.

### Do Not Rely Solely on Total Code Coverage

95% line coverage does not prove object authorization if the remaining 5% is the deny branch; even 100% line coverage can be achieved without proper assertions. Supplement with security-control coverage: **the set of required resources/actions/entrypoints covered by negative and fault tests**.

## 36. Observability and Measuring Deny by Default Properly

A rising HTTP 403 rate after rollout may indicate stronger policy enforcement or a regression impacting legitimate users. Never interpret a single metric in isolation.

### Recommended Metrics

| Metric | Usage | Pitfalls |
| --- | --- | --- |
| Authz denied by action/tenant class | Detect enumeration and role misuse | Never put tenant/user PII in public labels |
| Policy unavailable/invalid rate | Track authorization evaluation health | Do not merge with explicit DENY |
| Cross-tenant canary | Verify real isolation | Must test multiple entrypoints |
| New endpoints without policy mapping | Prevent new routes from defaulting to allow | Inventory must be complete |
| Worker export authorization failures | Detect forged/revoked jobs | Check events even after job queuing |
| Unauthorized DB grant attempts | Measure least privilege at data boundary | Test roles must match production |
| Sensitive field exposure tests | Prevent data leaks via DTO/cache/log | Do not test only JSON bodies |
| Presigned URL issuance/expiry/revocation | Monitor download capabilities | Short TTL does not replace required revocation |
| Stale policy or membership decisions | Check timely permission revocation | Do not measure only cache hit rate |
| Audit delivery latency and loss | Trace privileged actions | Log entries do not guarantee commit |

A telemetry event can include request ID, action, outcome category, policy version, and internal resource reference. **Never log bearer tokens or contract contents** merely for easier debugging.

### Release Canaries

Before ramping traffic, automatically verify:

- Tenant A principal cannot read contract B over REST.
- Viewer cannot invoke approve/export regardless of UI.
- Invalid or unavailable policy service never yields permit.
- Export jobs from newly revoked actors produce no files.
- Unauthorized downloads issue no URLs.
- Deny/approve/export events are recorded within expected bounds.

If a canary violates a critical invariant, halt or scope down the rollout and investigate.

## 37. Post-Incident Operations: Wrongly Granted Permissions and Recovery Paths

Suppose a deployment is found to have used "all active users may export," allowing some actors to download out-of-scope data for a period of time.

### Technical Response

1. **Containment:** disable or restrict export functionality via an audited kill switch; never broaden privileges during an emergency.
2. **Preserve evidence:** protect access/audit logs, job records, file issuance records, and provider/storage access events.
3. **Scope:** determine timeframe, build/policy versions, tenants, actors, and potentially exported files.
4. **Revoke:** invalidate active file/link capabilities and relevant credentials as feasible; inspect created copies.
5. **Fix:** repair policy/action mapping, rerun negative and integration tests.
6. **Recovery:** choose a trusted permission/data state; if restoring, reapply revocations and deletion decisions, and reconcile transactions/jobs.
7. **Validation:** run tenant-isolation, export-permission, and audit canaries before reopening.
8. **Post-incident:** investigate impact, fulfill notification obligations per applicable regulations/policies, and remediate root cause.

### Do Not Misunderstand Rollback

Rolling back a binary returns the API to an older version, **but does not undo already-exposed data**. Restoring an old snapshot can also re-grant revoked permissions, erase valid transactions, or resurrect previously deleted PII. Application rollback must therefore be separated from restoring trust, data, and permissions.

### Limiting Blast Radius

Export workers, support CLIs, admin grants, and object storage should have distinct identities and scopes. If one component is compromised, the attacker should not automatically gain full data-store access or alter system-wide policies.

## 38. Hands-On Exercise: Identifying "Deny by Default" Flaws in an API

### Scenario

A team builds a contract management API with the endpoint:

~~~http
PATCH /v1/tenants/tenant-A/contracts/contract-23 HTTP/1.1
Authorization: Bearer <example-token>
Content-Type: application/json

{
  "title": "Contract update",
  "status": "approved",
  "ownerId": "user-evil"
}
~~~

Current implementation:

~~~typescript
// ANTI-PATTERN.
async function patchContract(req: ApiRequest) {
  const actor = verifyToken(req.authorization);
  if (!actor) throw new UnauthorizedError();

  const isMember = await membershipStore.exists(
    actor.subjectId,
    req.params.tenantId
  );
  if (!isMember) throw new ForbiddenError();

  try {
    const c = await contractStore.findById(req.params.contractId);
    return contractStore.save({ ...c, ...req.body });
  } catch {
    // Avoid blocking UI when policy/database service fails.
    return { status: "ok" };
  }
}
~~~

**Requirements:**

1. Identify at least **eight security or contract flaws**.
2. Propose a dedicated policy for the `update_draft` action.
3. Specify which fields are accepted from the client and which must be forbidden.
4. Design a query/transaction preventing cross-tenant access and race conditions.
5. Describe behavior when the membership service, policy engine, or DB fails.
6. Write six negative tests, one positive test, and two fault tests.
7. Propose an audit event distinguishing requested, denied, and committed.
8. Explain how permissions are preserved if this logic moves to a worker or GraphQL.

### Reference Solution Guide

**Key flaws:**

| Flaw | Why Dangerous? | Recommended Control |
| --- | --- | --- |
| Checks only that user is logged in | Unknown whether actor can edit contract | Evaluate actor/action/resource |
| Membership `exists` ignores active/role | Viewers or suspended members pass | Membership validity + scope |
| Trusts URL `tenantId` as ownership | Contract in B can be accessed via A | Tenant binding from trusted DB |
| Unscoped `findById` | BOLA/cross-tenant | Scoped repository + DB policy |
| Spreads entire `req.body` | Mass assignment on status/owner | Strict DTO allowlist |
| Does not check `draft` status | Modifies approved contracts | Domain invariant |
| Does not check version | Lost update/TOCTOU | Conditional update + expectedVersion |
| Catches all errors and returns ok | False success, masks authz and DB errors | Typed errors, deny/unavailable |
| No post-commit audit | Cannot investigate ownership changes | Transactional audit contract |
| No input bounds | Resource exhaustion or validator bypass | Schema, size, field limits |
| Does not handle null resource | Updates nonexistent object or opaque error | Safe not-found/deny |
| Does not separate `approve` endpoint | Editors self-approve by changing status | Dedicated state-transition use case |

**Policy `update_draft`:** principal holds an active membership in the contract's owning tenant, holds an Editor or Admin role granted edit rights, contract is `draft`, not deleted, classification/scope are valid, and version is current. Absent a matching grant rule, deny. Unknown role, policy unavailable, or resource mismatch must never commit.

**Input:** accept only `title`, `description`, and `expectedVersion` (for example), validate length/types, and reject unknown fields. Never accept `status`, `ownerId`, `tenantId`, `approvedBy`, or policy flags; changing those requires separate explicitly authorized use cases.

**Query:** conditional update checking `id`, `tenant_id`, `status`, and `version`; verify row count. If policy requires up-to-the-moment permissions, use an appropriate transaction or recheck at write time.

**Fault handling:** invalid authn → 401; unauthorized → 403/404 per threat model; DB conflict → 409; policy unavailable → 503, no commit; never return fake success.

**Testing:** tenant A actor editing contract B; Viewer editing draft; revoked member; Editor editing approved contract; body containing `ownerId`/`status`; token with wrong issuer; positive test of valid Editor updating title and incrementing version; policy timeout; DB timeout with uncertain commit outcome must expose a lookup mechanism or indeterminate status per contract rather than reporting ok. For workers and GraphQL, apply the **same action/resource model**, verifying provenance and runtime principal rather than relying on REST controllers.

## 39. Deny-by-Default API Design Review Checklist

### A. Policy and Trust Boundaries

- [ ] Every sensitive resource/action has an explicit policy and defaults to unpermitted.
- [ ] Threat model covers BOLA, BFLA, mass assignment, policy outages, and data leakage.
- [ ] Actor, action, resource, tenant, and context come from appropriate trusted sources.
- [ ] Never trust client-declared `role`, `isAdmin`, `ownerId`, or `tenantId`.
- [ ] Only explicitly public resources allow anonymous access.
- [ ] Unknown, missing, invalid, revoked, expired, or policy-unavailable states never become permit.
- [ ] Deny/allow conditions and multi-role combination have consistent semantics.
- [ ] Business rules such as state transitions, separation of duties, and versioning are enforced.

### B. API, Data, and Execution Paths

- [ ] Every required REST/GraphQL/gRPC/WebSocket/CLI/worker entrypoint is inventoried.
- [ ] Controllers have no direct paths to sensitive data bypassing the PEP.
- [ ] Queries and DB grants restrict tenant, permissions, and actual datasets.
- [ ] RLS, if used, is tested with real roles and connection-pool contexts.
- [ ] Inputs use strict allowlists; outputs use projections of permitted data.
- [ ] List/search/count/pagination/cache never leak unauthorized objects or fields.
- [ ] Export jobs check permissions at creation, execution, and download per policy.
- [ ] Download URLs have scope, expiry, and appropriate revocation handling.
- [ ] No permanent support/admin bypasses or privilege-granting debug headers exist.
- [ ] Tokens/JWTs are verified for issuer, audience, signature, expiry, and trust anchor.

### C. Failures, Observability, Testing, and Recovery

- [ ] PDP, KMS, identity, and database outages do not trigger fail-open behavior.
- [ ] Error responses do not disclose existence metadata of unauthorized resources.
- [ ] Audits reflect real outcomes, especially post-commit privileged actions.
- [ ] Logs, traces, and metrics do not contain tokens, secrets, or unnecessary contract content.
- [ ] Positive, negative, abuse, cross-tenant, and fault-injection tests exist.
- [ ] Tests cover revoked roles, stale caches, delayed jobs, duplicate events, and TOCTOU.
- [ ] CI/CD gates block unmapped new routes and any failing security-critical test.
- [ ] Security canaries exist for rollouts along with verified halt/recovery plans.
- [ ] Restores and event replays do not resurrect revoked permissions or deleted data.
- [ ] Policy exceptions document scope, approval, owner, expiration, and evidence.
- [ ] Temporary attack surfaces/credentials are revoked after migrations or incidents.

## 40. Conclusion

**Designing APIs with deny by default** is not simply "returning 403 by default." It is an architecture in which **every data-protecting action executes only with valid evidence of identity, permissions, resource, context, and business state**. For MeridianDocs, this principle must span REST controllers, use cases, policy engines, repositories, workers, storage, caches, audits, and recovery.

The value of deny by default lies in **having no implicit privileges**, never mistaking "logged in" for object authorization, never treating dependency failures as permission, never allowing workers or admin tools to bypass the PEP, and never letting replicas/caches/restores breach protected data boundaries. Organizations can balance availability with appropriate degraded modes, but **must never trade away security into false permits on sensitive resources**.

Three questions to conclude a design review are: **Who is allowed to perform which exact action on which resource? Do all paths to the data enforce that condition or do bypasses remain? If permission data, policies, or dependencies are untrustworthy, how does the system fail securely and recover?** Only when those answers are proven by tests and audits does an API truly implement deny by default.
