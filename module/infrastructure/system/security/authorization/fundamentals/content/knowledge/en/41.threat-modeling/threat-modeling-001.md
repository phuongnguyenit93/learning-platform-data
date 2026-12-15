# Trust Boundary: Security Boundaries When Analyzing Authorization Threats

## 1. What is a trust boundary and why does it matter for authorization?

A **trust boundary** is where data, calls, or control flow cross from a zone with **one level of assurance and privilege** into another zone. When crossing this boundary, the receiving component must re-determine which assumptions remain trustworthy, which data needs verification, and which component is responsible for enforcing permissions.

For example, a browser sends `GET /documents/doc-42?tenantId=tenant-A` to an API. The backend **cannot trust** `tenantId` in the query string merely because the request uses HTTPS, the user is signed in, or the frontend hid the download button. The backend must resolve the subject from a verified credential, verify the tenant the subject is allowed to access, retrieve the document's real tenant from an authoritative data source, and evaluate permissions before returning content.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, every authorization decision evaluates **subject, action, resource, and context**. **Threat modeling** helps identify where these four elements are created, transmitted, transformed, and used to decide `ALLOW`/`DENY`; **trust boundaries** indicate at which step data from one party could be spoofed, tampered with, or carry unauthorized privileges.

Key points to remember:

- **Authentication** proves identity/credentials via a verified mechanism; **authorization** decides what a subject may do on which resource, in what context. A valid identity does not automatically have permission on every resource.
- **Internal networks are not implicitly trustworthy:** internal services, jobs, event consumers, proxies, and shared libraries can still process data originating from less-trusted sources.
- **Tenant boundaries** are logical access-control boundaries, even when multiple tenants share processes, queues, caches, or databases.
- **Every boundary must have an assurance contract:** what the sender can be trusted for, what the receiver re-verifies, what evidence is propagated, and who blocks the operation if checks fail.

## 2. Distinguishing a trust boundary from a network boundary

A firewall or VPC partitions **network zones**. A trust boundary can sit at the network layer, but it can also exist **inside a single service**, such as when a handler accepts client JSON and uses it to query a document, or when code transitions from user-updatable metadata to an authorization decision.

| Boundary location | Data to inspect | Common false assumption |
|---|---|---|
| Browser/mobile → API | Cookie/token, resource ID, tenant ID, action, request body | "The frontend already checked permissions, so the server can trust the input." |
| Gateway → backend | Identity context, headers, route, token verification result | "The presence of an `X-User-Id` header means the user has been authenticated." |
| API → internal service | Caller identity, delegated user, scope, object ID | "The call comes from the internal network, so the service has full permissions." |
| Service → Policy Decision Point (PDP) | Subject, action, resource, attributes, tenant, context | "If the PDP receives an `ownerId` from the caller, that is the real owner." |
| Service → database | ID-based queries, tenant/owner predicates, transactions | "Permissions were checked earlier, so `SELECT WHERE id = ?` is sufficient." |
| Worker/queue → business logic | Message actor, target resource, event, expiration, permissions | "Messages in the queue are always created by a trusted producer." |
| Service → cache/search/CDN/export | Decision cache, index, rendered data | "A cached response can be reused for any requester." |
| Admin UI → policy registry | Role/permission rules, policy version, rollout | "Only admins can see the admin page, so the API does not need checks." |

A system may use **TLS/mTLS** to authenticate connections while still needing **authorization checks for the specific action**. Conversely, a service being allowed to call an API does not mean it may arbitrarily set `onBehalfOf=admin`. When drawing a threat model, clearly mark the *caller identity*, *represented subject*, and *delegated permissions*.

## 3. Drawing a data flow diagram (DFD) with trust boundaries

To analyze threats, map where data flows, data stores, and where permission decisions are made. The diagram below illustrates a multi-tenant document system. Edges between blocks represent **trust boundary crossings**; zone labels alone do not prove that parties inside a zone can implicitly trust one another.

```mermaid
flowchart LR
    subgraph Z1[Device / Internet - untrusted data source]
        C[Browser / mobile client]
    end
    subgraph Z2[Edge - ingestion zone]
        G[API gateway / token validation]
    end
    subgraph Z3[Application - execution zone]
        P[Document API / PEP]
        S[Authorization service / PDP]
        W[Export worker / dedicated PEP]
    end
    subgraph Z4[State - data and event stores]
        DB[(Document DB + tenant/owner)]
        Q[(Job queue)]
        K[(Authorization cache)]
    end
    C -->|Token, ID, client-chosen tenant| G
    G -->|Verified identity assertion?| P
    P -->|Subject/action/resource/context| S
    S -->|Decision + policy version| P
    P -->|Query with tenant/owner predicate| DB
    P -->|Cache key bound to permissions and version| K
    P -->|Job request with verified context| Q
    Q -->|Message requiring re-authentication/re-authorization| W
    W -->|Evaluate permissions and scoped read| DB
```

The DFD must also be annotated with: **who can initiate each flow**, the protocol/credential used for authentication, which data is client-controlled, which policy must be checked, and what sensitive data can flow out. If the system also includes a search index, object storage, or CDN, include them in the diagram because they are frequently alternative data-retrieval paths bypassing the primary DB.

### Assets and goals to protect

Do not start a threat model with a list of technologies. Clearly state the security goals:

1. **Data confidentiality:** users cannot read documents, exports, or search results outside their scope.
2. **Business integrity:** users cannot approve invoices, change owners, edit ACLs, or delete resources without permission.
3. **Tenant isolation:** no action or data belonging to tenant B can be accessed using an identity or permissions that exist only in tenant A.
4. **Policy integrity:** attackers cannot tamper with or downgrade policies, bypass `deny` rules, or manipulate permission attributes.
5. **Auditability:** authorization decisions and permission changes can be reconciled; logs do not themselves leak sensitive information.

These goals determine the severity of a boundary. For example, an `export-worker → object storage` path could leak thousands of records if permissions are only checked at the job-creation API, so its risk differs from an endpoint returning public metadata.

## 4. A systematic method for identifying trust boundaries

For every entry point (HTTP, GraphQL, gRPC, WebSocket, scheduled job, queue, webhook, admin CLI), perform these steps:

1. **Enumerate data flows and assets:** who sends the request, and which data/objects are read, modified, deleted, exported, or shared?
2. **Draw boundaries:** from which zone to which zone does data cross; which user, service, tenant, organization, and environment scopes change?
3. **Trace attribute provenance:** does `subject.id` come from a verified token, does `resource.ownerId` come from the DB, is `tenantId` membership-checked, and is `mfaLevel` current?
4. **Identify PEP/PDP:** which component evaluates policy, which component **actually enforces/blocks** the operation, and where do alternative paths exist?
5. **Assume an attacker:** if the client modifies IDs, roles, tenants, headers, or replays a message, what happens? If a service/token/queue is abused, what is the blast radius?
6. **Specify controls and evidence:** authentication, server-side authorization, data-access predicates, tenant isolation, retry/fail-closed behavior, auditing, and corresponding tests.
7. **Assess residual risk:** severity based on impact, likelihood, and control assurance; record the owner and risk-acceptance conditions.

Do not ask only *"does the request have authentication?"*. Ask: **"What evidence authorizes this subject to perform this action on this resource in the current context, and does that evidence remain valid after crossing the next boundary?"**

## 5. Commonly overlooked boundaries in authorization

### 5.1. Client → API: every ID and attribute from the client must be treated as untrusted input

Clients can modify `documentId`, `tenantId`, `ownerId`, `role`, `isAdmin`, and `mfaLevel` in requests. Even a field inside a signed JWT does not by itself prove that permissions remain valid if a role or tenant membership was revoked and the system requires current permission lookup.

**Control:** verify the token/session against the proper issuer, audience, signature, expiration, and token type; derive the principal via trusted middleware; compute permissions server-side using RBAC/ABAC and the authoritative resource. Reject invalid tokens as authentication failures (typically `401`); when a token is valid but lacks permission, enforce `DENY` (typically `403`, or `404` if the API intentionally hides resource existence).

### 5.2. Gateway → backend: identity headers and the gateway trust boundary

A gateway may forward an internal assertion about the authenticated user. If the backend accepts `X-User-Id: admin` from any connection, a client can call the backend directly or go through a proxy that fails to strip headers. That is **spoofing at a trust boundary**.

**Control:** the backend must only accept identity assertions from an authenticated gateway, via mTLS, signed internal tokens, or equivalent anti-spoofing mechanisms. The gateway must **strip/overwrite** client-supplied identity headers. Restrict direct invocation paths; if the backend has other entry points, it must re-verify appropriate credentials. Even when trusting identity information, the backend must still check **action, resource, and tenant**.

### 5.3. API → service/PDP: who is authorized to decide and call downstream?

An API calling `billing-service` on a user's behalf might forward an access token intended only for `document-api`. The billing service must not ignore audience checks just because the request is internal. It requires a token scoped to the right audience, a clearly scoped token exchange/on-behalf-of flow, or dedicated service credentials with explicit delegation policy.

**Control:** authenticate both the **calling service** and the **end-user/delegation context** where required; validate token `aud`, `iss`, and scopes; at the PDP, use only normalized subject/resource/context data from trusted sources. An `ALLOW` returned by a remote PDP must be bound to the exact request/context and an authenticated PDP source to avoid using stale decisions or decisions from another request. If the PDP cannot evaluate, the PEP must **fail closed**.

### 5.4. PDP → PEP → database: a decision does not replace enforcement at data-use time

Suppose policy returns `ALLOW` because `user-A` owns `doc-42`. Between evaluation and repository read, ownership of the document transfers to `user-B`. If the SQL query is only `WHERE id = 'doc-42'`, data can be read under stale authorization: this is **time-of-check/time-of-use (TOCTOU)**.

**Control:** place the PEP at the appropriate service/repository layer, use queries with tenant/owner/status predicates, and verify `resource_authz_version` or an appropriate transaction/isolation level. For complex policies, ensure DB conditions reflect **all policy branches**; do not replace a multi-rule policy with an oversimplified predicate missing conditions.

### 5.5. Same database, different tenants is still a trust boundary

An attacker can guess a valid ID belonging to tenant B. If the repository queries `WHERE id = ?` and checks only whether the user has role `viewer`, the server could return tenant B's data to user A. This is an object-level authorization (BOLA/IDOR) and tenant-isolation failure.

**Control:** determine the active tenant from the subject and verified membership, fetch the resource's tenant from the authoritative source, and apply `WHERE tenant_id = :authorized_tenant` or row-level security verified against a trusted context. Cross-tenant exceptions must be explicit, audited permissions, never inferred from generic roles.

### 5.6. Queue/worker: checking permissions at job creation is not enough for every case

A user may be allowed to export at 10:00, have their role revoked at 10:05, while the queued job is picked up by a worker at 10:06. Or a compromised producer may inject a message with `exportTenant=tenant-B` into the queue. A queue is merely a work-transport mechanism and **does not turn payload data into a trusted permission source**.

**Control:** authenticate producers, restrict queue write permissions, validate message schemas and provenance, enforce replay/idempotency protections, and explicitly define when permissions must hold (at job creation, at execution, or both). For sensitive exports, **re-evaluate permissions at execution time** and bind queries to the tenant. Export files and download URLs also require permission, expiration, and scope controls.

### 5.7. Cache/search/CDN: data can bypass the PEP

An `ALLOW` decision cached solely by `resourceId` can be reused by another user. A search index may hold documents from multiple tenants; a CDN may serve user A's response to user B if cache keys or caching policies lack proper scoping.

**Control:** cache keys and invalidation must reflect subject, action, resource, tenant, policy version, and actual dependencies; never serve a stale `ALLOW` after permissions change. For search, filter permissions **before returning results**, not merely in the UI. Responses carrying private data must use appropriate caching headers and never be publicly cached inadvertently; blob download paths must also enforce independent authorization.

### 5.8. Policy management and audit: where permissions are controlled are also assets to protect

If a user can edit policies, assign admin roles, or downgrade policy versions without authorization checks, every remaining PEP can become meaningless. Similarly, logs containing `subject`, resource IDs, and tenants risk exposing information if log-search APIs lack access controls.

**Control:** enforce authorization and separation of duties across authoring, approving, and activating policies; use immutable versioned artifacts with provenance, controlled registry updates, and audit trails for administrative actions. For logs, restrict view/export access by role and tenant, avoid logging raw tokens/secrets, and protect log integrity.

## 6. Threat analysis with STRIDE at boundaries

**STRIDE** is a prompt framework for finding threats; not every system exhibits all six categories. Below are examples mapped to authorization boundaries:

| Category | Scenario at trust boundary | Control / verification method |
|---|---|---|
| **S – Spoofing** | Forging `X-User-Id`, using a token with the wrong audience, or spoofing a caller service. | Verify identity and issuer/audience, prevent header spoofing, authenticate services; test direct backend calls. |
| **T – Tampering** | Modifying `tenantId`/`ownerId` from client or altering queue payload; swapping policy artifacts. | Trusted resolvers, validation, signatures/integrity and write permissions; test tampered inputs. |
| **R – Repudiation** | Missing trail of who approved a policy or exported data. | Audit logs with actor, action, resource, tenant, policy version, correlation ID; restrict edits/deletes. |
| **I – Information disclosure** | BOLA/IDOR, search leaking document titles, cache/CDN returning another tenant's data. | Server- and data-layer object/tenant authorization, cache partitioning; test cross-user/cross-tenant access. |
| **D – Denial of service** | Attack overloading or timing out PDP/cache/metadata lookups. | Rate/load limits, timeouts, monitoring; authorization failures must fail closed without bypassing checks. |
| **E – Elevation of privilege** | Viewer setting `role=admin`, internal service exercising privileged rights, tenant override opening access. | Permissions from trusted sources, least privilege, policy review/deny invariants; test BFLA and privileged paths. |

Evaluate **specific risk** for each scenario–boundary pair. For instance, "a viewer reads another tenant's data" typically carries high impact because it breaks data isolation. Base ratings on the system's actual data, asset sensitivity, and existing controls; do not automatically assign "critical" to every missing-check defect.

## 7. Code example: enforcing trust boundaries on the server

Suppose an application allows only the **document owner within the active tenant** to read documents in `ACTIVE` status, and `RESTRICTED` documents require MFA level 2. The TypeScript snippet below illustrates separating untrusted input, authorization decisions, and data queries. `tokenVerifier`, `principalResolver`, `repository`, `policyEngine`, `audit`, and exceptions are illustrative adapters.

```ts
type TrustedPrincipal = {
  subjectId: string;
  activeTenantId: string;
  mfaLevel: number;
};

type DocumentSnapshot = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "ACTIVE" | "ARCHIVED";
  classification: "INTERNAL" | "RESTRICTED";
  authzVersion: number;
};

type PolicyDecision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function readDocument(
  bearerToken: string,
  documentIdFromRoute: string,
  tenantIdFromQuery: string | undefined
) {
  // Trust boundary #1: verify the credential for this exact API.
  const claims = await tokenVerifier.verify(bearerToken, {
    issuer: "https://id.example.test/",
    audience: "urn:api:documents"
  });

  // Permissions and tenant come only from server-side authenticated/authorized sources.
  // Do not use tenantIdFromQuery to decide the permitted tenant.
  const principal: TrustedPrincipal =
    await principalResolver.resolveVerifiedPrincipal(claims);
  void tenantIdFromQuery; // Client input only, not used for authorization.

  // Trust boundary #2: client IDs may be guessed; metadata comes from trusted repository.
  const doc: DocumentSnapshot | null =
    await repository.readAuthorizationSnapshot(documentIdFromRoute);
  if (!doc) throw new NotFoundError();

  let decision: PolicyDecision;
  try {
    decision = await policyEngine.evaluate({
      subjectId: principal.subjectId,
      subjectTenantId: principal.activeTenantId,
      mfaLevel: principal.mfaLevel,
      action: "document:read",
      resource: doc
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await audit.recordAuthorizationDecision({
    subjectId: principal.subjectId,
    action: "document:read",
    resourceId: doc.id,
    resourceTenantId: doc.tenantId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // Trust boundary #3: PEP blocks both DENY and ERROR.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new NotFoundError();

  // Trust boundary #4: DB must enforce at data-use time (TOCTOU).
  // Policy in this example permits only owner in tenant with ACTIVE status;
  // version guard protects remaining attributes (including classification).
  const content = await repository.readWithPredicates({
    id: doc.id,
    tenantId: principal.activeTenantId,
    ownerId: principal.subjectId,
    status: "ACTIVE",
    authzVersion: doc.authzVersion
  });
  if (!content) throw new NotFoundError();
  return content;
}
```

The example above is **not complete production code**. `policyEngine.evaluate` must be bound to the actual published logic: same tenant, matching owner, `ACTIVE`, and sufficient MFA for `RESTRICTED`. `readWithPredicates` is safe only if the DB checks every passed predicate and `authzVersion` increments atomically **whenever an attribute affecting permissions changes**. If the subject's role/entitlement changes or the MFA/session is revoked while the request is in flight, appropriate consistency or data-use-time checks must be added. A stale snapshot cannot serve as an absolute guarantee across all points in time.

If the backend is called without a token, with a wrong audience, or with a wrong issuer, the failure must be handled at the authentication step (typically `401`) and **must not enter business logic**. If access to a resource is denied, the API may return `404` to avoid disclosing resource existence; internal audit logs still record `DENY` with the appropriate reason code. Any `ERROR` during PDP or metadata lookup must block access instead of converting into `ALLOW`.

### SQL to prevent cross-tenant access and TOCTOU

A repository implementation can use a conditional query at read time:

```sql
SELECT id, title, body
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_subject_id
  AND status = 'ACTIVE'
  AND authz_version = :checked_version;
```

The query does not take tenant or owner from the client. If the owner or document status changes after the PDP computes `ALLOW`, the record no longer matches the version/predicates and is not returned. For policies with `viewer`/ACL branches or administrative permissions, this SQL **must be adapted to reflect the exact policy**; do not assume every reader is an owner. Additionally, account for consistency when reading from lagged replicas and alternative access paths via cache, search, or object storage.

## 8. Trust boundaries and threat scenarios: actionable records

A threat model is useful only when concerns become **scenarios, controls, and verifiable tests**. A threat record should contain:

```yaml
threat_id: AUTHZ-TB-01
asset: document content
boundary: Client -> Document API -> Document DB
entry_point: GET /documents/{id}
attacker_capability: valid tenant-A user can change id in the URL
precondition: tenant-B document exists and ID can be guessed/collected
threat: API checks viewer role but skips tenant and object-level permission
impact: cross-tenant document content disclosure
control:
  - resolve subject and tenant membership server-side
  - authorize action + object + tenant before returning data
  - enforce tenant/owner predicate at data access
verification:
  - call API with tenant-A account and tenant-B documentId
  - verify response contains no data and DB is unchanged
  - verify DENY/audit includes policy version
owner: document-api team
```

This is a **learning threat-record template**, not proof of a vulnerability in a specific application. Additional operational fields may include priority, exploitability, due date, remediation status, and test evidence.

Key scenarios to actively look for:

| Threat scenario | Boundary | Protection evidence to collect |
|---|---|---|
| User A changes ID to view user B's document | Client → API → DB | Object-level negative tests, conditional queries, no body leakage. |
| Tenant A user sends `tenantId=tenant-B` | Client → tenant resolver → repository | Membership check, server-derived tenant, response data stays in scope. |
| Self-asserted `X-User-Id: admin` header | Client/gateway → backend | Gateway/assertion auth, header stripping, direct backend calls blocked. |
| Access token with API A's audience sent to API B | Client/service → resource server | API B verifies `aud` and rejects misdirected tokens. |
| Role revoked while decision cache still holds `ALLOW` | IAM/role store → cache → PEP | Invalidation/entitlement version, post-revocation test. |
| Worker processes export job after permission revocation | API → queue → worker → storage | Execution-time policy, producer auth, tenant predicate, download-link checks. |
| Service accepts an `ALLOW` meant for another request | PDP → PEP | Bind request ID/decision to subject/action/resource/context, authenticated PDP channel. |
| Policy admin downgrades version or enables overly broad rule | Admin UI → policy registry → PDP | Admin authorization, approvals, immutable versions, audit, and diff tests. |
| Search/CSV export leaks data despite detail API blocking | API → index/worker → client | PEP enforced on search/export too, source-level tenant/object filtering. |
| Audit log allows viewing/exporting another tenant | Auditor API → log store | Authorization on the audit API itself, scoped query and export permissions. |

## 9. Testing boundaries with both positive and negative tests

A reliable test suite must verify both the **authorization decision** and **actual side effects**. A test returning `403` still fails if the system already generated an export file or updated the DB before blocking.

| Test | Expectation to verify |
|---|---|
| Valid user, action, tenant, object, and context | `ALLOW` and operation succeeds; audit uses the expected policy version. |
| User lacking the required RBAC role | `DENY`; no data modified or exported. |
| User with valid role in a different tenant | `DENY`; no data from another tenant in response body, search, cache, or export files. |
| Document owner changes from A to B while A has cached `ALLOW` | A cannot keep reading past the revocation effective time; check TOCTOU. |
| Document transitions `INTERNAL -> RESTRICTED` and user lacks MFA | Re-evaluate ABAC, `DENY` even though session remains valid. |
| API called directly, bypassing the gateway | Accepts only trusted credentials/assertions; rejects spoofed headers. |
| Valid token with wrong `aud` or `iss` | Rejected at authentication boundary; operation does not run. |
| Job replayed or queue receives message from invalid producer | Worker verifies source and permissions, handles idempotency/expiry per design. |
| PDP timeout, registry error, or metadata lookup failure | Fail closed, emit appropriate `ERROR`/metrics; never default to allow. |
| Regular user calls role/policy-change endpoint | API rejects even though frontend hides the feature; properly audited. |

Beyond single-API tests, use **two accounts/tenants with similar data under different IDs** and exercise all relevant entry points: detail, list, search, batch, download, export, jobs, gRPC, and WebSocket. When testing tenant isolation, also check secondary fields such as `totalCount`, autocomplete, filenames, error messages, or timing that might disclose resource existence.

### Practice exercise: marking trust boundaries

A report-export system has the following flow:

```text
Browser -> POST /exports { tenantId, reportId }
      -> API validates login token
      -> API sends { userId, tenantId, reportId } to queue
      -> Worker reads reportId from DB and writes CSV to object storage
      -> Browser downloads CSV via returned URL
```

**Task:** identify at least four boundaries that need protection and propose how to verify them.

**Suggested solution:** (1) Browser → API: `tenantId/reportId` are untrusted inputs; API must verify tenant membership and `report:export` permission on the report. (2) API → queue: producer needs write permission, message needs verifiable provenance and schema; `userId` must not be trusted merely because it is in the payload. (3) Queue → worker: worker must verify permissions per execution-time policy, scope DB queries by tenant, and handle replay/idempotency. (4) Worker → object storage: bucket/key/prefix, write permissions, and download URL must match the tenant/user; avoid unrestricted public files. (5) Browser → download: URL lifetime and granted scope must be appropriate, with revocation mechanisms when required by security policy. Test by having a tenant A user attempt to export a tenant B report, then verify no CSV contains B's data and no unauthorized download URL can be used.

## 10. Pre-deployment threat modeling checklist

1. **Maintain a realistic DFD:** list entry points, services, queues, caches, search, DBs, object storage, and policy services; label every trust boundary.
2. **Know the provenance of every permission attribute:** subject from authentication, action from business endpoint, resource from trusted store, context from verified mechanisms.
3. **Identify PEP/PDP for every execution path:** APIs, background jobs, service-to-service, search, export, and data layer; do not rely on UI checks.
4. **Enforce tenant and object controls:** queries/data access preserve tenant boundaries, ownership/ACL, and address TOCTOU and stale caches.
5. **Authenticate inter-service relationships:** gateway headers cannot be spoofed, tokens match issuer/audience, and delegation and service identities are scope-bound.
6. **Proactively analyze failure modes:** PDP/cache/queue/metadata failures must never open permissions; define consistency and revocation latency requirements.
7. **Protect administrative and audit paths:** policy/role changes, log viewing, and export downloads all require authorization and audit trails.
8. **Maintain actionable threat records and real tests:** every major risk has a scenario, owner, control, negative tests, and verification of zero data leakage/side effects.

**Trust boundaries** turn an architecture diagram into a map of **security assumptions that must be verified**. In authorization, every crossing of data or privilege across a boundary requires clear evidence of subject, action, resource, and context, a PEP enforcing at the right moment, and tests proving unauthorized paths cannot cross.
