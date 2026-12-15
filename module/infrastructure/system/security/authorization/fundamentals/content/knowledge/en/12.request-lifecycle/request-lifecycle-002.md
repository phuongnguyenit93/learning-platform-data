# Principal Resolution in the Request Lifecycle

When a request calls `PATCH /tenants/tenant-A/documents/doc-42`, the first question is not "may this document be edited?", but rather: **who or what system is actually requesting this operation, in what capacity, and in which tenant?** If the server resolves the subject identity incorrectly, even a properly written RBAC/ABAC policy can make the wrong decision.

**Principal resolution** is the step of converting authenticated identification details from a request into a **trusted security principal** for the system to evaluate permissions. In multi-tenant applications, this step often also includes mapping an account or workload identity to an active **tenant principal**. It is the foundational input to the **subject – action – resource – context** model.

This lesson belongs to the **Request lifecycle** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects authentication to server-side authorization, RBAC, ABAC, object-level permissions, tenant boundaries, policy governance, auditing, and testing access-control vulnerabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **identity**, **authenticated actor**, **principal**, **tenant principal**, **policy subject**, and **effective principal** in delegation scenarios.
- Explain the flow **credential authentication → identity normalization → principal resolution → tenant resolution → permission evaluation**.
- Avoid blindly trusting `userId`, `role`, `tenantId` fields, or headers sent by the client.
- Map user or service identities to principals from authoritative sources, avoiding account confusion across IdPs and tenants.
- Design a **deny-by-default** resolver that handles disabled accounts, revoked memberships, stale tokens, and dependency failures.
- Implement illustrative TypeScript and SQL to resolve a tenant principal and pass it to the PEP/PDP.
- Test for impersonation, confused deputy, cross-tenant access, account linking flaws, cache contamination, and background jobs.

## 2. What Is a Principal?

In application security, a **principal** is an identity entity to which the system can attach permissions, roles, relationships, and actions. A principal may represent:

- An authenticated **human user**, such as employee `u-17`.
- An authenticated **service/workload**, such as `billing-worker`.
- A **tenant-scoped principal** representing a user's or service's presence within a specific organization.
- A **delegated identity** used in controlled *on-behalf-of* or impersonation operations.

Terminology varies by framework: in some places `principal` represents the logged-in identity; in others, it represents the membership object within a tenant. **The system's contract must define precisely which scope a principal ID belongs to and which permissions it carries.**

| Term | Meaning | Example |
| --- | --- | --- |
| **Credential** | Proof used to authenticate, not a business permission | Access token, session cookie, mTLS certificate |
| **Identity** | Identity recognized by an authentication authority | Tuple `(issuer, subject)` |
| **Actor** | Entity directly initiating the request | `user-17` or `export-worker` |
| **Principal** | Security identity representation managed by the system | `principal-global-17` |
| **Tenant principal** | Standing of an identity within a tenant | `tp-A-17` holding role `editor` in A |
| **Policy subject** | Structure passed to the PDP for evaluation | Principal ID, roles, tenant, attributes |
| **Effective principal** | Principal used to execute a delegated action | `tp-A-delegated-1` under delegation rules |
| **Resource** | Target object being accessed | `document-42` belonging to tenant A |

**Principal is not synonymous with "role."** The `editor` role describes a set of assignable permissions; a principal is the entity *holding* that role within a defined scope. One user may have multiple tenant principals with different roles.

### How Does Principal Resolution Differ from Authentication?

Authentication answers: **does the credential prove this identity?** Principal resolution answers: **which application account, membership, or workload identity does the authenticated identity correspond to for permission decisions?**

For example, a valid access token with `sub="abc123"` does not prove the user has `document:update`. The server must know which issuer issued the token, which API it is intended for, and whether it is still valid; only then does it map to the appropriate account and principal.

### How Does Principal Resolution Differ from Authorization?

Resolving an active `tp-A-17` **does not mean** the principal may edit every document in tenant A. Authorization additionally requires:

```text
Authorize(
  subject  = tenantPrincipal(tp-A-17),
  action   = document:update,
  resource = document(doc-42),
  context  = request + resource state + policy environment
)
```

Once a valid principal is obtained, the PEP/PDP checks roles, object ACLs, owner, state, classification, time, and relevant attributes. Finding a principal must never be treated as a `PERMIT` decision.

## 3. Principal Resolution in the Request Lifecycle

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Authenticate session/token or service credential"]
    B --> C{"Valid credential?"}
    C -- "No" --> N401["401 / authentication error"]
    C -- "Yes" --> D["Normalize identity: kind, issuer, subject"]
    D --> E["Map to account / workload identity"]
    E --> F{"Account still active?"}
    F -- "No" --> N403["Block; do not create trusted principal"]
    F -- "Yes" --> G["Determine target tenant from validated route/context"]
    G --> H["Look up tenant principal and active membership"]
    H --> I{"Valid tenant standing?"}
    I -- "No" --> N403
    I -- "Yes" --> J["Build trusted authorization context"]
    J --> K["Load resource scoped to tenant, normalized action"]
    K --> L["PEP queries PDP: subject, action, resource, context"]
    L --> M{"Valid PERMIT and obligations met?"}
    M -- "No" --> N403
    M -- "Yes" --> O["Execute on server, enforce object/state/version bounds"]
    O --> P["Response and audit"]
```

The diagram shows a general order; sometimes the system must read a resource to learn the target tenant, such as when a URL contains only a document ID. In such cases, **discovering the tenant** and **loading the resource** must be performed safely without leaking metadata before authorization. What matters is that tenant selection, principal resolution, and permission checks all rely on trusted data sources.

### At Each Step, Whom Does the Server Trust?

| Step | Input data | Trust principle |
| --- | --- | --- |
| Request reception | Path, query, body, headers, cookies | **Untrusted**; merely a request |
| Authentication | Credential, issuer, audience, signature, session | Trusted only after verification by the authentication component |
| Identity mapping | `(issuer, sub)` or workload identity | Authoritative mapping lookup, never arbitrary client email/ID |
| Tenant selection | Tenant in route/host or context | Only the **requested tenant**, not proof of membership |
| Principal lookup | Account/workload and tenant | Query principal/membership store, verify status |
| Authorization | Principal, action, resource, context | PDP/PEP checks RBAC/ABAC policies and object permissions |
| Enforcement | Permit result, current data | Read/write within exact scope and re-check volatile conditions |

Core principle: **client input can select a target to request, but cannot itself prove who the principal is or what permissions they hold**.

## 4. Authenticating Identity Before Resolving the Principal

### JWT Access Tokens

If an API accepts JWTs, the authentication layer is responsible for verifying according to the issuer contract and token issuance method:

- **Signature and algorithm:** verify the signature with trusted keys; enforce an algorithm allowlist rather than blindly trusting token-chosen `alg` or `kid` fields.
- **Issuer (`iss`):** accept only issuers configured for the application/tenant per contract.
- **Audience (`aud`):** the token must be intended for the **current API**; never accept tokens issued for another service.
- **Time:** verify `exp`, `nbf`, and validity window within the configured clock skew.
- **Token type and profile:** distinguish access tokens from ID tokens or single-purpose tokens according to system standards; do not accept ID tokens as access tokens without explicit design.
- **Revocation/session:** enforce required revocation policies; a valid signature does not prove the user or membership is still active.
- **Scope/claims:** interpret claims only in line with trusted sources and contracts; roles embedded in a token may be stale or belong to another tenant.

For example, **after authentication**, the authentication library returns a normalized structure:

```ts
type AuthenticatedIdentity = {
  kind: "human" | "service";
  issuer: string;        // Trusted, verified issuer.
  subject: string;       // Meaningful subject within the issuer.
  authnMethod: "session" | "jwt" | "mtls";
  sessionId?: string;
  authenticatedAt?: Date;
};
```

This step **never reads `issuer`/`subject` from the body**. For session cookies, the server looks up the session store or verifies a session ticket before constructing the identity. For services, identity can come from verified mTLS certificates or workload federation tokens.

### Email and Display Name Are Not Safe Principal Keys

Do not resolve principals solely by email:

```text
Wrong:
  principal = users.findByEmail(request.body.email)

Right approach:
  identity = authenticate(request)
  principal = identityMappings.findByIssuerAndSubject(
    identity.issuer, identity.subject
  )
```

Emails can change, be recycled, remain unverified, or collide in imported data. The `(issuer, subject)` pair prevents confusing two users sharing the same `sub` string across different Identity Providers. For services, use workload identities and their corresponding trust domains rather than mocking human emails.

### Gateway-Attached Headers

Some architectures terminate authentication at an API gateway and pass `X-Authenticated-User` to the backend. This is trustworthy only if:

1. The backend **cannot directly receive** forged headers from the Internet or untrusted services.
2. The gateway strips/overwrites client headers before attaching the verified identity.
3. The gateway–backend connection is authenticated, bound to service identity, and tamper-resistant.
4. The backend shares an explicit contract with the gateway covering issuer, subject, tenant, and authentication freshness.

Without these conditions, the header is not proof of authentication. A sound default is for the application server to verify sessions/tokens directly or trust only a proxy identity bound through end-to-end protection mechanisms.

## 5. Mapping Identity to an Internal Principal

Suppose an organization uses two IdPs:

```text
Identity 1: (iss="https://idp-a.example", sub="109")
Identity 2: (iss="https://idp-b.example", sub="109")
```

These are two **distinct identities**, even though `sub` matches. The server should query an identity mapping table keyed logically by issuer and subject, then check that the account is still active.

| Mapping state | Safe behavior |
| --- | --- |
| Exactly one active account found | Proceed to resolve tenant principal |
| Account not found | Deny or run a dedicated onboarding workflow; do not auto-grant permissions |
| Account is disabled/suspended | Do not construct a privileged principal for the current request |
| Multiple results for the same identity | Data integrity error; fail closed and investigate |
| Concurrent mapping modification | Check version/current source according to consistency requirements |
| Issuer change or account linking | Only via dedicated ownership verification and authorization workflows |

**Account linking** carries high risk: never link two accounts automatically simply because emails match or a client submits `existingUserId`. Linking must be confirmed with strong, appropriate proof and audited; mistakes can lead to account takeover.

### Global Principals vs. Tenant-Scoped Principals

Suppose user `account-17` operates in two companies:

```text
Account: account-17
  Identity: (issuer-X, subject-789)

Tenant A:
  tenantPrincipal: tp-A-17
  status: ACTIVE
  roles: [editor]
  project grants: [project-A1:write]

Tenant B:
  tenantPrincipal: tp-B-17
  status: ACTIVE
  roles: [viewer]
  project grants: [project-B2:read]
```

Never take the user's highest role across all tenants as the role for a request. When calling tenant B, **the effective principal in B is `tp-B-17` with B's permissions**. The `editor` role in A does not carry over into B.

## 6. Tenant Selection Is Not Tenant Authorization

Request:

```http
GET /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <valid-token-of-user-17>
```

`tenant-B` in the URL is only the **tenant the client wants to operate in**. The server must verify:

1. The actor has a valid authenticated identity.
2. The corresponding account/workload has an active tenant principal in B.
3. Resource `doc-B-9` actually belongs to tenant B.
4. Action `document:read` is allowed by policy on **that specific object**.

Never trust `tenant_id` in query/body/header as proof of membership. Even a token claiming a list of tenants can become stale; if the application requires fast membership revocation, check current membership or an equivalent invalidation mechanism.

### Tenant Principal as a Security Relationship

A common model:

```text
TenantPrincipal = (principalId, accountOrWorkloadId, tenantId,
                   membershipStatus, roles, grants, version)
```

**Version** can be used for cache/invalidation management. However, if the version inside a token is not compared against the current source or lacks tenant binding, it will not solve permission revocation on its own.

### Tenant from Custom Domain or Token

An application may select a tenant from a hostname (`company.example.com`), URL, workspace selection cookie, or token. Regardless of the source, it must:

- Normalize and validate the tenant identifier.
- Verify that the hostname/route belongs to a valid allowlist/trust boundary.
- Verify membership against the authenticated identity.
- Prevent actors from switching tenants by changing Host/Headers and implicitly inheriting roles.
- Maintain consistent tenant binding across queries, caches, queues, storage, audits, and PDP context.

## 7. Data Model for Principal Resolution

An illustrative PostgreSQL model:

```sql
CREATE TABLE accounts (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'DISABLED'))
);

CREATE TABLE identity_links (
  issuer TEXT NOT NULL,
  subject TEXT NOT NULL,
  account_id UUID NOT NULL REFERENCES accounts(id),
  status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
  PRIMARY KEY (issuer, subject)
);

CREATE TABLE tenant_principals (
  id UUID PRIMARY KEY,
  account_id UUID NOT NULL REFERENCES accounts(id),
  tenant_id UUID NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
  entitlement_version BIGINT NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, account_id),
  UNIQUE (tenant_id, id)
);

CREATE TABLE tenant_principal_roles (
  tenant_id UUID NOT NULL,
  principal_id UUID NOT NULL,
  role_code TEXT NOT NULL,
  PRIMARY KEY (tenant_id, principal_id, role_code),
  FOREIGN KEY (tenant_id, principal_id)
    REFERENCES tenant_principals (tenant_id, id)
);
```

**This is an illustrative schema**, focused mainly on human accounts. A complete system also needs a `tenants` table, workloads/service principals, multiple credential types, membership history, idempotent provisioning, and project/object grants. The composite foreign key prevents assigning a role belonging to a different tenant than the principal.

### Querying the Request's Principal

After verifying `(issuer, subject)` and the tenant in the route, membership can be resolved:

```sql
SELECT
  tp.id AS tenant_principal_id,
  tp.tenant_id,
  tp.entitlement_version
FROM identity_links AS il
JOIN accounts AS a
  ON a.id = il.account_id
JOIN tenant_principals AS tp
  ON tp.account_id = a.id
WHERE il.issuer = :verified_issuer
  AND il.subject = :verified_subject
  AND il.status = 'ACTIVE'
  AND a.status = 'ACTIVE'
  AND tp.tenant_id = :requested_tenant_id
  AND tp.status = 'ACTIVE';
```

Roles and grants are loaded by `(tenant_id, tenant_principal_id)`, not just `principal_id` if identifiers are not globally unique. Zero rows returned means **there is no valid principal for this tenant/request**; never auto-create a principal with elevated default roles.

### Separating Service Identities from Human Accounts

If a workload authenticates with mTLS or a service token, maintain a dedicated table/mapping source for services keyed by trusted workload identifiers, such as trust domain and service subject. Never stuff all workloads into the user table with fake emails and grant `admin` for integration convenience. Service permissions must be scoped to allowed actions, tenants, audiences, and data.

## 8. TypeScript Code: Trusted Server-Side Resolver

Data model example:

```ts
type VerifiedIdentity = {
  kind: "user" | "service";
  issuer: string;
  subject: string;
  authenticatedAt: Date;
};

type PrincipalContext = {
  actor: {
    kind: "user" | "service";
    accountOrWorkloadId: string;
    issuer: string;
    subject: string;
  };
  tenantPrincipal: {
    id: string;
    tenantId: string;
    entitlementVersion: number;
    roles: readonly string[];
  };
  request: {
    tenantId: string;
  };
};

async function resolvePrincipal(
  req: Request,
  requestedTenantId: string
): Promise<PrincipalContext> {
  // Authentication must actually verify session/token/mTLS,
  // never taking identity info from untrusted body/headers.
  const identity: VerifiedIdentity =
    await authentication.requireVerifiedIdentity(req);

  // Can be a user accountId or a service workloadId.
  const actor = await identityRepository.findActive({
    kind: identity.kind,
    issuer: identity.issuer,
    subject: identity.subject
  });
  if (!actor) throw new ForbiddenError();

  // Client-selected tenant is only the requested scope; does not prove membership.
  const member = await tenantPrincipals.findActive({
    tenantId: requestedTenantId,
    actorId: actor.id,
    actorKind: identity.kind
  });
  if (!member) throw new ForbiddenError();

  const roles = await tenantRoles.findActiveForPrincipal({
    tenantId: requestedTenantId,
    tenantPrincipalId: member.id
  });

  return {
    actor: {
      kind: identity.kind,
      accountOrWorkloadId: actor.id,
      issuer: identity.issuer,
      subject: identity.subject
    },
    tenantPrincipal: {
      id: member.id,
      tenantId: requestedTenantId,
      entitlementVersion: member.entitlementVersion,
      roles
    },
    request: { tenantId: requestedTenantId }
  };
}
```

`requireVerifiedIdentity`, `findActive`, and `findActiveForPrincipal` are **illustrative contracts**, not built-in TypeScript methods. In real implementations, control transaction/consistency across account, membership, and role if they can change concurrently.

### Using the Resolver in a PEP

```ts
async function updateDocument(req: Request, res: Response) {
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateDocumentUpdate(req.body); // Allowlist title/body.

  const principal = await resolvePrincipal(req, tenantId);

  // Never read resource by ID alone and "fix" tenant afterward.
  const resource = await documents.findOne({
    tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  const decision = await pdp.evaluate({
    subject: {
      principalId: principal.tenantPrincipal.id,
      actorId: principal.actor.accountOrWorkloadId,
      tenantId,
      roles: principal.tenantPrincipal.roles
    },
    action: "document:update",
    resource: {
      id: resource.id,
      tenantId: resource.tenantId,
      ownerPrincipalId: resource.ownerPrincipalId,
      state: resource.state,
      version: resource.version
    },
    context: {
      tenantId,
      authnKind: principal.actor.kind
    }
  });

  // PDP timeout/error or invalid response: fail closed.
  // Mandatory obligations, if any, must be enforced on the server.
  if (!isVerifiedPermit(decision)) throw new ForbiddenError();

  // Keep invariants at update time to prevent state changes after evaluation.
  const changed = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: resource.version,
    expectedState: "DRAFT",
    fields: input
  });
  if (!changed) throw new ConflictError();

  await audit.record({
    actorId: principal.actor.accountOrWorkloadId,
    tenantPrincipalId: principal.tenantPrincipal.id,
    tenantId,
    action: "document:update",
    resourceId: documentId,
    result: "UPDATED"
  });
  return res.status(200).json({ id: changed.id, version: changed.version });
}
```

**Constraints needed in production systems:**

- `isVerifiedPermit` must validate the decision and **distinguish DENY from PDP errors**, never swallowing a timeout as `PERMIT`.
- If permissions depend on owner, ACL, or active membership, the update/transaction must protect **those permission conditions**, not just `state` and `version`.
- `subject` in the example is an **application-specific policy client structure**. If using AuthZEN Authorization API 1.0, convert it into a `subject` object with `type`, `id`, and attributes inside `properties` per contract; do not pass arbitrary payloads.
- When `audit` is a mandatory obligation, do not release data or report commit success if the required audit path fails its durability requirement; a transactional outbox may be needed.
- Use only the authenticated principal and the request's tenant scope; never take `principalId` from `req.body` to override the current principal.

## 9. Where Is the Boundary Between Actor, Initiator, and Effective Principal?

A simple user-initiated request may have:

```text
initiator = actor = tenantPrincipal(u-17, tenant-A)
```

For background tasks and delegation, however, these can differ:

```text
initiator: user-17 wants to export a tenant-A report
executor actor: export-worker authenticated via workload identity
effective access: scope delegated by user-17 + allowed service permissions
```

Never assume `export-worker` may read all data merely because it runs on the internal network. Explicitly record **who initiated, who executes, on whose behalf, within which tenant and scope**.

| Scenario | Principal to resolve | What must be protected |
| --- | --- | --- |
| User calls API directly | Session's human principal in tenant | Role, membership, ACL, state |
| Service calls service | Workload principal via mTLS/token | Audience, service grant, tenant scope |
| User-initiated job | Worker principal + recorded initiator/effective scope | Never use service privileges to exceed initiator's permissions |
| Delegated access | Delegating identity and executing identity | Valid delegation, bounded action/resource/expiry |
| Support impersonation | Support staff and target account | Approval, SoD, reason, audit, time limit |
| Anonymous endpoint | Fixed guest/anonymous subject per public policy | Only explicitly defined public actions/resources |

### Do Not Trust `actAsUserId` from the Request

Dangerous example:

```http
POST /api/documents/export
Content-Type: application/json

{"actAsUserId": "admin-1", "tenantId": "tenant-A"}
```

If the backend uses `actAsUserId` as the effective principal without verifying delegation, any actor can impersonate an admin. A proper design authenticates the **initiator**, verifies a scoped, time-bounded delegation grant, checks dedicated `act_as` permission, and builds a context containing **both the original actor and the represented subject**. This activity must be audited for investigation.

### Difference Between "Service Acting on Its Own" and "Service Acting on Behalf of a User"

- **Service-to-service:** a workload executes actions explicitly granted to the service; a user need not be involved.
- **On-behalf-of:** a service acts on behalf of a user; policy may require intersecting service permissions with user/delegation permissions.
- **Impersonation:** a service or support agent assumes another identity's permissions under a dedicated, controlled workflow; high-risk and should never be enabled by default.

Never leak a previous request's principal context into a subsequent request via global variables, job queues, or connection pools.

## 10. Principals for Background Requests, Webhooks, and Scheduled Tasks

### Asynchronous Jobs

When a user creates an export job, the queue message should store **verified** details:

```json
{
  "jobId": "job-91",
  "tenantId": "tenant-A",
  "initiatorActorId": "account-17",
  "initiatorTenantPrincipalId": "tp-A-17",
  "requestedAction": "document:export",
  "resourceScope": "project-A1",
  "createdAt": "2026-11-28T03:00:00Z"
}
```

This is an illustrative payload. Workers must authenticate the **message/job source** or fetch jobs from a protected store, rather than trusting arbitrary JSON arriving on a queue. The worker authenticates with its own service identity and checks tenant scope, revocation policy, and resource/field-level permissions per contract at execution time; a revoked principal must not retain permissions merely because the job was already enqueued.

### Third-Party Webhooks

Never resolve a principal using an email or `userId` inside a webhook payload. Verify the webhook signature or corresponding authentication mechanism, binding the sender to an **integration principal** granted an explicit scope and tenant. Webhooks may arrive late, duplicate, or target the wrong tenant; check idempotency, timestamp/nonce where required by contract, and authorization before writing data.

### Scheduled Tasks Without a User

For periodic cron jobs, the actor is that task's **service principal**, not an "anonymous admin." Credentials and roles should be scoped strictly to required actions and resources. When a task spans multiple tenants, avoid a sweeping system-wide privilege if it can safely process **each tenant principal** within its specific scope.

## 11. Principal Context and Its Lifecycle

After the resolver builds `PrincipalContext`, the backend may pass it through middlewares/service calls within the same request. Ensure the following:

- **Per-request immutability:** do not allow business logic to arbitrarily mutate `tenantId`, `roles`, or `actorId`.
- **Validity lifetime:** the context represents resolution at a point in time, not an indefinite pass for a worker running days later.
- **Request isolation:** async-local context or dependency injection must prevent leakage from request A to request B.
- **Tenant binding:** queries, caches, storage keys, and logs must preserve the exact tenant context.
- **Delegation provenance:** when delegation occurs, preserve original actor, effective subject, grant ID, and expiry.
- **Policy freshness:** when permissions change, principal caches must be invalidated or refreshed according to revocation guarantees.

Specifically with connection pools: if the system uses Row Level Security and `SET LOCAL app.tenant_id` in PostgreSQL, set the value **inside the proper transaction** and ensure tenant session variables from an earlier request never affect a later request.

### Keying the Principal Cache Completely

Example of a broken key:

```text
principalCache["user-17"] = { tenantId: "tenant-A", roles: ["admin"] }
```

If another request arrives for tenant B and reuses this cache entry, the user could be treated as an admin in the wrong tenant. Keys and invalidation must account for:

```text
(issuer, subject, actorKind, tenantId, entitlementVersion or sync checkpoint)
```

There is no single key for every application; if account mappings, memberships, or roles change, the cache needs an appropriate refresh strategy. For sensitive operations, check the current principal/permissions at execution time.

## 12. Failure Paths of Principal Resolution

| Incident | Detection step | Safe behavior |
| --- | --- | --- |
| Missing required credential | Authentication | `401`; do not create authenticated principal |
| Expired token, wrong issuer/audience/signature | Authentication | `401` or appropriate authn error |
| Client self-submits `X-User-Id` | Trust boundary | Ignore/reject header without guaranteed provenance |
| Identity not linked to any account | Identity mapping | Reject or controlled onboarding |
| Account disabled | Account lookup | Do not issue an effective principal |
| Tenant principal does not exist | Tenant membership | `403` or `404` per information-disclosure policy |
| Membership suspended/revoked | Tenant membership | Do not grant permissions in tenant |
| Insufficient role for action | PDP authorization | `DENY`, typically `403` |
| Object belongs to another tenant | Resource lookup / PEP | Do not return out-of-scope metadata |
| PDP timeout | Authorization evaluation | Fail closed; appropriate 5xx error, never treat as Permit |
| Principal store/PIP error | Resolution/evaluation | Do not infer an elevated principal; fail closed |
| Multiple mappings for same identity | Data integrity | Reject, raise operational alert |
| Delegation expired | Delegation validation | Do not use delegated effective principal |

**Note on HTTP status codes:** `401` indicates missing or invalid authentication; `403` typically indicates an authenticated but unauthorized request; `404` may be used to hide object existence; principal store or PDP failures are availability errors (5xx) rather than proof that the user lacks a role. Regardless of status code, **never proceed with the action** without a valid principal and authorization decision.

### Can an Anonymous Principal Be Valid?

Some public endpoints do not require user identity. In those cases, the system may create a **fixed `anonymous` subject with an explicit public scope** and apply a policy allowing reads only on explicitly public resources. Never convert a missing token on a private endpoint into `anonymous_admin`, or allow all actions by default when the subject is empty.

## 13. Common Vulnerabilities During Principal Resolution

| Vulnerability | Scenario | Mitigation |
| --- | --- | --- |
| **Body-based impersonation** | Client sends `userId=admin` to make server act as admin | Resolve principal strictly from authentication, controlled delegation |
| **Header spoofing** | User attaches `X-Authenticated-User` | Zero-trust on headers; authenticate gateway/backend channel |
| **Issuer confusion** | Two IdPs share overlapping `sub` values | Map by `(issuer, subject)` |
| **Email takeover/linking** | Claiming an email matching an existing account to auto-link | Account linking requires ownership verification and audit |
| **Tenant confusion** | Admin role in tenant A reused in tenant B | Resolve membership/roles scoped to request tenant |
| **BOLA/IDOR** | Passing another user's document ID after resolving principal | Verify exact resource/object and tenant |
| **Confused deputy** | Broadly privileged service acts for low-privilege user | Verify initiator, delegated scope, and service authorization |
| **Stale membership** | Role revoked but token/cache retains old permissions | Re-check/invalidate per revocation effectiveness requirements |
| **Session context leak** | Principal from request A persists in shared variable | Request isolation, avoid global mutable state |
| **Anonymous fallback** | Authn fails and resolver falls back to default principal | Private routes must fail closed |
| **Untrusted workload identity** | Webhook spoofs a service name in payload | mTLS/token/webhook signature, source binding |
| **Cross-tenant audit leak** | Logs/metrics expose principals of other tenants | Tenant-bound access and log minimization |
| **TOCTOU** | Membership revoked before commit yet action runs | Transaction/conditional authorization, explicit validity rules |
| **Overprivileged service** | Worker holds `global_admin` just to run one job | Least privilege and per-tenant/action scoping |

## 14. Auditing Principal Resolution

Auditing is useful when it proves **who actually initiated the request** and **which principal the system based its decision on**. Example event:

```json
{
  "eventType": "authorization_request_evaluated",
  "requestId": "req-20261128-41",
  "actorKind": "user",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decision": "DENY",
  "reasonCode": "RESOURCE_STATE_NOT_ALLOWED",
  "authnMethod": "jwt"
}
```

When delegation is present, audits must also include `initiatorActorId`, `executorServiceId`, `effectivePrincipalId`, and the delegation grant ID. Logged data should be controlled and exclude raw tokens, private keys, cookies, full mTLS certificates, or unnecessary PII. Logging subjects from an identity provider may also constitute personal data: enforce appropriate retention and read permissions.

**Never rely on audits as the sole proof of enforcement.** An event recording `DENY` does not guarantee the database wasn't modified if code updated data before checking permissions. Test suites must inspect actual side effects.

## 15. Principal Resolution Test Matrix

Environment setup:

- User Lan has identity `(issuer-X, sub=17)`, account `a-17`; tenant principal `tp-A-17` holds `editor` in A and `tp-B-17` holds `viewer` in B.
- User Minh has identity `(issuer-Y, sub=17)`—a **different person** from Lan despite the matching `sub`.
- Tenant A has `doc-A-1` in `DRAFT`; tenant B has `doc-B-1`.
- Service `export-worker-A` has limited `document:export` permission in tenant A.
- Mock resolver can simulate broken identity mapping, revoked membership, and stale cache.

| Test case | Scenario | Expectation |
| --- | --- | --- |
| Valid user | Lan logs in via issuer X, calls tenant A | Resolves `tp-A-17`, not confused with B |
| Tenant switch | Lan calls tenant B | Resolves `tp-B-17` with `viewer`, does not use A's `editor` |
| Duplicate `sub` across issuers | Minh uses issuer Y, `sub=17` | Resolves Minh's account, not Lan's |
| Invalid signature | JWT payload tampered | Authentication rejects; no principal created |
| Wrong audience | Token intended for another API | Rejected, no permissions granted |
| Expired token | `exp` in the past | No authenticated principal created |
| ID token instead of access token | Token of wrong profile sent | Rejected when API contract requires access token |
| Spoofed role | Client sends `roles=["admin"]` | Resolver ignores; roles loaded from server |
| Spoofed header | Client sends `X-Authenticated-User=admin` | Not used outside trust boundary |
| Spoofed tenant | Body sends `tenantId=B` on URL A request | Does not switch tenant principal via body |
| No membership | Actor calls non-member tenant | `DENY`, no auto-admin created |
| Membership suspended | Lan suspended in A | Does not resolve an active principal |
| Account disabled | Lan's account disabled | Rejected even if token has not expired |
| Out-of-tenant resource | Lan calls doc B in tenant A URL | Never loads/writes/exposes doc B |
| Valid service principal | Worker proves workload identity A | Limited to the service's action/tenant scope |
| Spoofed service | Webhook includes `service=export-worker-A` in body | Not treated as principal without webhook verification |
| Confused deputy | Worker uses broad privilege to export for viewer | Does not exceed initiator/delegation permissions |
| Expired delegation | On-behalf-of request uses expired grant | Rejected |
| Impersonation via userId | Client passes `actAsUserId=admin` | Does not change effective principal |
| Cross-tenant cache | Cache holds admin principal A, request arrives for B | Never reuses A's principal/permissions |
| Revoked role | Role deleted before action | Never uses stale role beyond revocation contract |
| Principal store timeout | Cannot read identity mapping/membership | Fail closed; appropriate infrastructure error |
| Duplicate mapping | Identity maps to two accounts erroneously | Never picks randomly; reports data error |
| Anonymous public | No token, calls public resource per policy | Only configured public permissions |
| Anonymous private | No token, calls private API | `401`, does not default to a privileged principal |
| Context leak | Two concurrent requests with different users/tenants | No actor/tenant leakage between requests |
| Audit | Includes actor, principal, tenant, action, decision | Log has accurate provenance, contains no secrets |

### Testing Invariants Across Subject – Tenant – Resource

A property test pattern:

```text
For each request R:
  identity = AuthenticatedIdentity(R)

  If identity is untrusted:
    no authenticated principal and no protected side effects.

  If principal.tenantId != requestedTenantId
     or principal.status != ACTIVE:
    no PERMIT based on that principal.

  If resource.tenantId != principal.tenantId:
    no access, write, or leakage of out-of-scope resource.

  If PDP does not return a valid PERMIT:
    no data released and no protected side effects.
```

Execute tests across multiple entry paths: REST, GraphQL, message consumers, scheduled tasks, webhooks, bulk operations, and export jobs. If a controller resolves the principal properly while a worker reads principals from unauthenticated JSON, **the system remains vulnerable**.

## 16. Misconceptions to Avoid

**"Logged in = authorized."** Authentication confirms identity; the resolver identifies the principal; policy decides permissions.

**"Having `sub` is enough."** You need the issuer and verified claims/credentials; `sub` values can collide across IdPs.

**"`tenantId` in URL/token determines tenant permissions."** A requested tenant does not prove membership. An active tenant principal is required.

**"Roles in a JWT are always up to date."** Tokens can remain valid after membership changes; you need appropriate revocation and cache strategies.

**"Admin is a global role."** Being admin in one tenant does not make someone admin in another; platform-wide privileges require separate design and auditing.

**"Internal services don't need principals."** Services are also actors, with credentials and least-privilege scopes.

**"Users can choose their identity via parameters."** `actAsUserId`, `userId`, or `X-User-Id` from the client is not proof of delegation.

**"Once the principal is resolved, no need to check the resource."** The PEP still must check action, resource, state, ACL, and tenant, then enforce the result safely.

**"A previous Allow result can be reused forever."** Principals, entitlements, resources, and policies change over time; caches and long-running requests need consistency strategies.

## 17. Implementation Checklist

- Has authentication verified credentials/session/token profile, issuer, audience, signature, and timestamps?
- Are `identity`, `actor`, `tenant principal`, `effective principal`, and `policy subject` clearly distinguished?
- Is identity mapping keyed by issuer–subject or a workload identifier with a trust domain?
- Does account linking use an ownership-verification workflow rather than merging automatically by email?
- Is a tenant from URL/host/claims treated strictly as **requested scope**, followed by membership verification for the actor?
- Are principal status, roles, and grants read from server-side sources while accounting for permission revocation?
- Are principal/role queries bound to the exact tenant, with safeguards against cross-tenant cache contamination?
- Are principals for services, webhooks, and background jobs independently authenticated and scoped?
- During delegation/on-behalf-of flows, are initiator, executor, effective principal, scope, expiry, and audit all preserved?
- Does the PEP verify exact action/resource and enforce RBAC, ABAC, ACL, tenant, and obligations on the server?
- When the principal store or PDP fails, does the system fail closed instead of constructing a default principal?
- Does the audit record actor, tenant principal, tenant, action, and decision without leaking credentials?
- Do tests cover forged tokens, issuer collisions, tenant switching, revoked memberships, impersonation, cache leaks, and side effects?

## Summary

**Principal resolution** is the hinge of the **request lifecycle**: from verified authentication details, the system maps to a trusted actor/account and an effective principal within the **exact tenant**, and only then evaluates **subject – action – resource – context**. A principal is not a role, not an email, not a client-sent `userId`, and not a `PERMIT` decision. By resolving principals properly for humans, services, and delegations; maintaining tenant isolation; handling revoked permissions, caches, dependency failures, and asynchronous requests; and enforcing policies on the server while testing spoofing paths, a system establishes a solid foundation for **RBAC, ABAC, object-level authorization, least privilege, and deny by default**.
