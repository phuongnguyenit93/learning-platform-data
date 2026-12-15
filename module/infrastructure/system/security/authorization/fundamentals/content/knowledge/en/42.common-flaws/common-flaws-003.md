# Gateway-Only Checks: Authorization Flaws When Internal Layers Over-Trust the Edge

An application has an API gateway that checks JWT signatures, token expiration, and the `documents.write` scope. A user with a valid token calls `PATCH /tenants/A/documents/doc-7`. The gateway lets it through because the scope matches. If the downstream service accepts `documentId` and immediately updates the record without checking which tenant the document belongs to or who owns it, that user can modify someone else's document even though the gateway **operated exactly as configured**.

This is the **"gateway-only checks"** flaw: treating edge access control as proof that every downstream action is valid. This flaw can lead to **BOLA/IDOR**, horizontal or vertical privilege escalation, cross-tenant access, abuse of background tasks, or an internal service becoming a *confused deputy* executing operations with system privileges on behalf of an unauthorized caller.

This lesson belongs to the **Common flaws** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Its goal is to distinguish **authentication** from **authorization**, apply the **subject–action–resource–context** model, enforce RBAC/ABAC and object/tenant-level permissions in the right places, audit decisions, and test multiple access paths.

## 1. Why can't the gateway decide every permission on its own?

A gateway typically knows:

- Whether the caller holds a valid token/session.
- Which client/audience/issuer the token was issued for.
- Which route and HTTP method the request hits.
- Whether coarse scopes or functional permissions like `documents:write` are present.
- Whether rate limits, network policies, or service routing rules are satisfied.

However, certain attributes are known accurately only to the business service or database:

- Does `doc-7` **actually** reside in tenant A?
- Does the caller hold an active membership in that tenant **right now**?
- Are they the owner, granted shared access, or a member of an authorized group?
- Is the document still a draft, locked, soft-deleted, or under legal hold?
- Is this request `document.update`, `document.share`, `document.delete`, or a special action?
- Was the permission just revoked or did data change since the gateway checked?

**Knowing a request is allowed to enter a service does not mean the request is allowed to act on every resource inside that service.**

| Check | What the gateway can do | What the service/repository must guarantee |
|---|---|---|
| Is the token valid? | Verify signature, issuer, audience, expiry per contract | Verify internal identity / source of claims passed to service |
| General API call privilege? | Scope `documents.write` for route group | Exact business action mapping |
| Requested tenant? | Parse URL/header as input | Active membership and resource belonging to tenant from trusted source |
| Who owns the document? | Usually lacks current data | Object-specific ownership/ACL/ABAC on the **concrete object** |
| Allowed to make this change right now? | Lacks full state and concurrency context | Enforce rules and preconditions at read/write time |
| What permissions do jobs/exports have? | Cannot see every background execution path | Workers must enforce job/service principal, tenant, and scope |

A gateway can enforce fine-grained policies **if** supplied with authoritative data and the decision is bound to the actual operation. Even then, alternative execution paths and state mutations still require safe enforcement. The issue lies not in the label "gateway", but in **missing a PEP where data is actually read, modified, or disclosed**.

## 2. An IDOR/BOLA scenario with a "green" gateway

Suppose there are two tenants with documents:

| Document | True Tenant | Owner | Status |
|---|---|---|---|
| `doc-11` | A | An | draft |
| `doc-12` | A | Binh | draft |
| `doc-11` (tenant-local ID in another tenant) | B | Chi | draft |

An is an active `editor` in tenant A with scope `documents.write`. Business policy: **editors may only edit drafts they own within a tenant where they are an active member**.

Vulnerable flow:

~~~mermaid
sequenceDiagram
    participant U as An - editor A
    participant G as API Gateway
    participant S as Document Service
    participant DB as Database

    U->>G: PATCH /tenants/A/documents/doc-12
    G->>G: Valid JWT and documents.write scope
    G->>S: Forward gateway-admitted request
    S->>DB: UPDATE documents WHERE id = doc-12
    DB-->>S: 1 row updated
    S-->>G: 200 OK
    G-->>U: 200 OK
~~~

The gateway was not bypassed with a forged token: the **service** skipped ownership checks. If a service queries by `id` without tenant scoping, mutations can even cross tenant boundaries when IDs locate records in another tenant.

The proper flow must add:

1. The gateway authenticates the request and filters coarse permissions.
2. The Document service determines the **true subject**, action `document.update`, requested tenant, and current object.
3. The service/PDP evaluates membership, role, tenant, owner, status, and other ABAC conditions.
4. The PEP permits the operation only on **ALLOW**; policy errors or missing authoritative attributes → **fail closed**.
5. The repository updates using tenant, owner, and version/status preconditions to prevent TOCTOU.
6. Audit/log the decision and execution outcome per security policy.

**Note on HTTP codes:** if a token is invalid, gateway/service returns an appropriate **401**; if the token is valid but unauthorized, usually **403**; for private objects, **404** may be used to avoid confirming existence. Choosing 403 or 404 never substitutes for authorization checks and must not leak information about another tenant.

## 3. Multiple Policy Enforcement Points are needed without duplicating every rule

Common components:

| Component | Role | Example |
|---|---|---|
| **Gateway PEP** | Block before entering network/services via edge policy | Token/audience, route scope, rate limit |
| **Service PEP** | Protect business commands and specific resources | `document.update`, tenant, owner, ACL, ABAC |
| **PDP** | Centralized or in-process policy evaluation | RBAC/ABAC, ALLOW/DENY effect |
| **PIP** | Provide verifiable attributes | Membership, resource metadata, groups, policy version |
| **Repository/DB guard** | Block out-of-scope reads or writes where data changes | `WHERE tenant_id = ... AND owner_id = ...`, RLS |
| **Worker PEP** | Protect background jobs or consumers bypassing gateway | Check action, tenant, service identity, and delegation |
| **Audit** | Record decisions, policy version, actor, resource, and outcome | Important deny/allow events, permission changes |

~~~mermaid
flowchart TD
    A[HTTP request] --> G[Gateway: authn + coarse permission]
    G --> S[Service PEP: business action + object context]
    S --> P[PDP: RBAC/ABAC/tenant policy]
    P -->|DENY| D[Block + audit; 403/404]
    P -->|ALLOW| R[Repository: scoped query/update]
    R --> DB[(Database)]
    W[Async worker / internal caller] --> I[Internal PEP: caller + delegated scope]
    I --> P
    P --> L[Decision logs + policyVersion]
    R --> L
~~~

The goal is **defense in depth**, not copying dozens of disparate conditions that easily drift out of sync. A shared **policy engine / authorization contract** can be evaluated by both services and workers. Repositories use matching scope predicates or RLS as a final enforcement layer; tests must verify that policies and SQL predicates never contradict each other.

A gateway can reject many requests early to save cost, yet **gateway ALLOW is not a "permanent permit"** for all downstream actions.

## 4. Subject–action–resource–context must be joined at the service

Consider a document update request. The PEP must assemble an input from authoritative data:

~~~json
{
  "subject": {
    "id": "user-An",
    "authenticated": true
  },
  "action": "document.update",
  "tenant": {
    "id": "tenant-A",
    "status": "active"
  },
  "membership": {
    "userId": "user-An",
    "tenantId": "tenant-A",
    "role": "editor",
    "status": "active"
  },
  "resource": {
    "id": "doc-11",
    "tenantId": "tenant-A",
    "ownerId": "user-An",
    "status": "draft",
    "version": 4
  },
  "context": {
    "policyVersion": "documents-v7"
  }
}
~~~

Never accept this JSON directly from the client as proof. Distinguish between:

- **Requested tenant/resource:** from URL/body/query; must be validated and used strictly as lookup parameters.
- **Verified principal:** output of trusted authentication or verified internal identity.
- **Verified membership/role:** retrieved from an authoritative source and currently active.
- **Resource metadata:** fetched from the database scoped by tenant and visibility rules.
- **Verified context:** status, authentication assurance level, server time, deployed policy.

A check using only `scope=documents.write` and `requestedTenantId` is too coarse. For BOLA, **two users with the same role and tenant must still receive different decisions if ownership differs**.

### Gateway headers are not self-proving sources of authority

A common setup:

~~~http
X-User-Id: user-An
X-Tenant-Id: tenant-A
X-Roles: editor
~~~

If internal services trust these headers without guaranteeing provenance, callers can spoof headers or call the service directly to impersonate others.

An **explicit trust contract** is required, for example:

- The gateway completely strips/overwrites any client-supplied identity headers before attaching its own.
- Services accept traffic only from authenticated gateways/workloads enforced at the network/mesh layer.
- Identity context is **signed or carried in an internal token/assertion with proper audience, issuer, expiry, and scope**, whose integrity the service verifies.
- When policy requires current state, the service/PIP still queries membership/role rather than assuming role claims remain fresh.

**mTLS authenticates workload identity**; it does not prove the end user is permitted to edit a document. An internal token carrying user context does not replace object-level checks either.

## 5. Commonly overlooked bypass paths

| Execution Path | Why the gateway does not protect sufficiently | Required control |
|---|---|---|
| **Internal service address** | Requests may reach the service over network/mesh without public gateway | Caller authentication, network policy, and service PEP |
| **Service-to-service RPC** | Caller is a trusted workload, yet lacks arbitrary rights | Workload identity, audience, action, and tenant/resource policy |
| **Message queue/worker** | Consumers process payloads outside the HTTP gateway | Verify job provenance, delegation scope, and execution-time permissions |
| **Scheduled job/cron** | No user session in the request | Service principal with least privilege and clear purpose |
| **GraphQL/WebSocket/gRPC** | Single HTTP gateway rule does not understand individual operations/messages | PEP per resolver/method/message |
| **Internal admin API** | Often left overly permissive as "internal only" | Admin permissions, step-up/approval, and audit |
| **Direct repository calls** | Another entrypoint bypasses guarded service methods | Scoped repositories and mandatory data-access rules |
| **Batch/export/search** | Gateway admits route but does not evaluate each object/dataset | Filter permissions before query, count, pagination, and export |
| **Cache/CDN** | Hits can bypass service/authz paths | Scope-partitioned caching, never serve private data from shared caches |
| **Background retry** | User had permission at enqueue time but was revoked before execution | Bind grants/snapshots per policy and re-check when required |

This does not mean every internal request must carry end-user credentials. For systems processing data under independent service authority, **define and scope the service principal's identity and privileges** alongside auditing; for actions *on behalf of* a user, bind the technical actor, initiator, and valid delegation instead of blindly trusting an ID in a message body.

## 6. Vulnerable code example: gateway checks role, service updates by ID

Suppose the gateway already verified the `documents.write` scope:

~~~typescript
// Document service: flawed, lacks object/tenant checks.
async function patchDocumentUnsafe(req: Request, res: Response) {
  const documentId = req.params.id;

  const updated = await db.documents.update({
    where: { id: documentId },
    data: { title: req.body.title }
  });

  return res.json(updated);
}
~~~

Flaws:

- No tenant membership check.
- No owner/ACL/action-specific authorization.
- `tenantId` absent from the update predicate.
- Returns the object, potentially exposing unauthorized attributes.
- No version/status precondition, vulnerable to races.
- If invoked by a worker/RPC, the fact that the gateway "already checked" is completely meaningless.

Do not patch this by adding `if (req.headers["x-role"] === "editor")`: headers can be untrustworthy and roles do not prove ownership.

## 7. Safer code example: service PEP and repository constraints

Let us take an illustrative policy: active members with role `editor` or `admin` **may only edit drafts they own within the current tenant**.

The interfaces below are illustrative, not full runnable code. `trustedCaller` must be built by middleware from verified identity, never from arbitrary body/headers.

~~~typescript
type Principal = {
  userId: string;
};

type TrustedCaller = {
  principal: Principal;
  requestId: string;
};

type DocumentInfo = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "locked";
  version: number;
};

interface Documents {
  // Tenant-scoped lookup: returns no out-of-scope data.
  loadMetadataInTenant(tenantId: string, documentId: string):
    Promise<DocumentInfo | null>;

  updateOwnedDraft(args: {
    tenantId: string;
    documentId: string;
    actorId: string;
    expectedVersion: number;
    title: string;
  }): Promise<{ id: string; version: number } | null>;
}

interface Memberships {
  get(tenantId: string, userId: string):
    Promise<{ role: string; status: string } | null>;
}

interface AuthorizationPolicy {
  decide(args: {
    subject: Principal;
    action: "document.update";
    tenantId: string;
    document: DocumentInfo;
    membership: { role: string; status: string };
  }): Promise<"ALLOW" | "DENY">;
}

async function patchDocument(
  caller: TrustedCaller,
  requestedTenantId: string,
  documentId: string,
  input: { title: string; expectedVersion: number },
  repo: Documents,
  memberships: Memberships,
  policy: AuthorizationPolicy
) {
  validateIdsAndTitle(requestedTenantId, documentId, input);
  const actorId = caller.principal.userId;

  // Requested tenant is merely a request parameter; do not assume user has rights.
  const membership = await memberships.get(requestedTenantId, actorId);
  if (!membership || membership.status !== "active") {
    throw new NotFoundError();
  }

  const document = await repo.loadMetadataInTenant(
    requestedTenantId, documentId
  );
  if (!document) throw new NotFoundError();

  const decision = await policy.decide({
    subject: caller.principal,
    action: "document.update",
    tenantId: requestedTenantId,
    document,
    membership
  });

  if (decision !== "ALLOW") throw new NotFoundError();

  // DB conditions here block many mutations occurring after the PDP check.
  const updated = await repo.updateOwnedDraft({
    tenantId: requestedTenantId,
    documentId,
    actorId,
    expectedVersion: document.version,
    title: input.title
  });

  if (!updated) {
    // Must not report success based on the earlier ALLOW.
    throw new ConflictOrNotFoundError();
  }

  return { id: updated.id, version: updated.version };
}
~~~

In this example:

- `validateIdsAndTitle`, `NotFoundError`, and `ConflictOrNotFoundError` are illustrative components.
- `AuthorizationPolicy` must enforce the exact policy stated at the top: matching tenant, editor/admin role, owner, and draft status. If the policy includes other ACL/ABAC rules, repository preconditions must be designed accordingly.
- The service does not trust `requestedTenantId` merely because it appeared in the URL; active membership is verified.
- Failures in memberships/PDP must never fall back to `ALLOW` or client-asserted roles.
- Other actions (`document.read`, `document.share`, `document.delete`) require their own policies; never reuse a `document.update` decision.
- For sensitive data, returning `404` identically to missing objects prevents enumeration; internally, log the verified reason code.

### SQL guard at actual write time

An `updateOwnedDraft` method can use parameterized SQL:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1,
    updated_at = NOW()
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Parameters: `$1` validated title; `$2` documentId; `$3` requested tenantId after membership verification; `$4` actorId from trusted identity; `$5` expected document version. Check `RETURNING`: **0 rows** means the operation was not applied and must not report success.

This predicate expresses permissions for the sample policy, not a universal SQL template for all systems. If policy allows group editors to edit shared documents, that ACL condition must be expressed consistently in both queries and tests. Where atomicity across multiple steps is required, apply transactions/locking or RLS appropriately.

### Avoiding policy drift between two layers

A risk of defense in depth is **policy drift** between service policy and SQL guards: the updated PDP allows group-based editing while SQL still requires owner, or vice versa. Good management practices:

1. Maintain a **single authoritative permission specification** per action.
2. Integration test policy and repository over the **same subject–action–resource–context matrix**.
3. Tag policy versions/representations in logs.
4. When policies change, review queries, RLS, caches, and all PEPs together.
5. Never "quick-fix" failing positive tests by deleting SQL preconditions.

Repository guards are an essential defense layer, not an excuse to manually copy every rule everywhere.

## 8. Internal calls do not imply trusted callers

The "only expose the gateway to the Internet" model shrinks the attack surface, but does not eliminate all risks:

- An internal workload may be compromised.
- Network policies/ingress may be misconfigured.
- A service-to-service client may hold broader privileges than needed.
- Jobs/messages may be produced by another system or untrusted data.
- A service may call a repository directly without checking user actions.

Separate **workload authentication** from **application authorization**.

| Question | Control |
|---|---|
| Is Service A genuinely calling Service B? | mTLS/service identity or trusted internal token |
| Is Service A allowed to invoke `document.update`? | Service principal permissions, audience, and action |
| On whose behalf is the request acting? | Verified delegation context, never trust `X-User-Id` |
| Does the end user have permission on `doc-7`? | Check RBAC/ABAC/owner/tenant in B |
| Are permissions still valid when B executes? | Current membership/ACL source, versions, or snapshot contract |
| What if A omits identity info? | Never grant access by assuming "internal = trusted" |

### Confused deputy

Suppose `export-service` uses a system account that can read every tenant. An API gateway lets users call `POST /exports`. If a worker reads `tenantId` and `documentIds` from a message and uses its system privileges to export all documents, the service has been turned into a **confused deputy**.

To prevent this, workers must verify **job provenance and delegation scope**, querying data strictly within the authorized tenant/resource scope. If a task must run under the initiator's authority, define checking policies at enqueue and/or execution time. For long-running tasks, privileges may be revoked before execution; never assume an old snapshot remains valid.

A message may carry `initiatedBy`, `actorService`, `requestedTenantId`, `action`, `resourceIds`, `operationId`, `authorizationReference`; **the mere presence of these fields does not prove authorization**. You must verify proofs issued by a trusted source, expiration, audience, scope, and currently active conditions.

## 9. Pitfalls with routes, URLs, and HTTP methods

Gateways often define policies by route/method, for example:

~~~text
GET    /documents/*   -> documents.read
PATCH  /documents/*   -> documents.write
POST   /exports       -> exports.create
~~~

However, the following variants cause edge rules to misrepresent the true action:

| Situation | Risk |
|---|---|
| `POST /documents/{id}:share` | Scope `documents.write` does not prove `document.share` permission |
| GraphQL on a single `POST /graphql` route | The real action lives in the resolver, not the HTTP method |
| Batch endpoints receiving multiple IDs | One request affects resources with different owners/tenants |
| URL rewrites, route aliases, API versions | Gateway and service interpret paths differently |
| HTTP method override / special headers | One layer treats it as GET, another executes a mutation |
| WebSocket / gRPC streams | Connection-time checks do not cover individual messages/actions |
| Download / preview / signed URLs | Data may be served from storage/CDN bypassing the original policy endpoint |

Defend by **resolving actions at the domain/service layer**, normalizing routes/inputs across components, validating selectors/resources, and testing every entrypoint. Never rely solely on URL regexes or method names to assert callers can modify all objects.

### 403 and 404 must not leak objects

If a service encounters an ID from another tenant, returning **404** avoids confirming that the document exists. Also protect response bodies, metadata, counts, caches, user-visible logs, and reasonable processing behavior. Do not query across tenants or log unauthorized data merely to provide detailed reasons. Internal systems may log verified reasons under strict audit read controls.

## 10. Controlling races, caches, and revoked permissions

Having a service PEP is still insufficient if the decision **becomes stale at write time**:

~~~text
T0: Gateway authenticates An, scope documents.write.
T1: Service checks An owns doc-11; PDP ALLOW.
T2: Admin transfers ownership of doc-11 to Binh or revokes An's membership.
T3: Service runs UPDATE WHERE id = doc-11.
T4: An updates the document after permissions have changed.
~~~

This is **TOCTOU**. Constrain owner/tenant/role/version in the `UPDATE` or design transactions/locking matching consistency policies.

Caching can also create bypasses:

- Gateway caches JWT/roles long after membership is revoked.
- Service caches `canEdit(an, doc-11)=true` and reuses it for another action/resource.
- Redis caches documents by `documentId` without partitioning by tenant/principal.
- CDN or reverse proxy serves private content by URL without revalidating permissions.
- Workers use stale authorization snapshots outside the permitted contract.

**Short TTLs only bound the staleness window**; they do not guarantee instant revocation. Where instant revocation or high-risk actions apply, query current authoritative sources or enforce revisions/transactions at execution time.

Never use unverified cached `ALLOW`s as a fallback when the PDP, membership store, or gateway is down. When permissions cannot be evaluated safely, **fail closed**.

## 11. Logging and auditing: spotting gateway ALLOW vs. service DENY

Observe these event types:

1. **Gateway admission:** request passed authentication/coarse scope checks.
2. **Service authorization decision:** specific action on resource/tenant resulted in ALLOW/DENY.
3. **Enforcement outcome:** query/update or job actually succeeded, failed, or rolled back.

Illustrative event:

~~~json
{
  "eventType": "authorization.decision",
  "requestId": "req-84a",
  "decisionId": "dec-e12",
  "service": "document-service",
  "enforcementPoint": "document.update",
  "subject": { "type": "user", "id": "user-An" },
  "tenantId": "tenant-A",
  "resource": { "type": "document", "id": "doc-12" },
  "action": "document.update",
  "effect": "DENY",
  "reasonCode": "OWNERSHIP_REQUIRED",
  "policyVersion": "documents-v7",
  "httpStatus": 404,
  "outcome": "blocked"
}
~~~

Only log `OWNERSHIP_REQUIRED` when the server verified enough data to conclude it; a scoped query returning zero rows does not prove a document belongs to another user. When uncertain, a neutral reason like `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` is more accurate.

Never log raw tokens, cookies, OTPs, document contents, or headers containing secrets. Restrict audit read access by tenant and role, especially when logs contain sensitive resource IDs. `requestId`/`traceId` correlates gateway and service logs, yet **never treat gateway admitted = object authorized**.

Signals worth investigating:

- Spikes in gateway ALLOW followed by service DENY.
- Users with valid scopes probing many unfamiliar object IDs or multiple tenants.
- A service completing an operation **without** a corresponding authorization decision/outcome.
- Workers frequently running under system principals without authorization references.
- Successful API responses despite PEP recording DENY for the same operation.
- Revoked permissions continuing to yield ALLOW via caches/sessions beyond designed bounds.

## 12. Test matrix against "gateway-only checks"

Prepare tenants A and B, Alice/Bob in tenant A as `editor`, Carol as admin A, Dave in tenant B, plus private documents and export jobs. **Warm caches** and test across multiple access paths.

| Scenario | Gateway | Expected service/repository outcome |
|---|---|---|
| Alice edits her own draft in A | Accepts token/scope | ALLOW, updates only that object |
| Alice edits Bob's draft in A | May accept same scope | DENY, Bob's data unchanged |
| Alice edits document in B using known ID | May accept scope | DENY, no leakage of tenant B |
| Carol admin A requests edit of B's document | Scope/role valid in A | DENY by tenant |
| Alice sends forged `ownerId`, `tenantId`, `role` in body | Gateway does not validate body owner | Service ignores self-asserted fields, DENY if unauthorized |
| Caller hits internal service endpoint bypassing gateway | No gateway | Must not skip identity and object authorization |
| Internal service has valid mTLS but no doc edit rights | Gateway uninvolved | DENY by service principal/delegation |
| Forged `X-User-Id` sent directly | May bypass gateway | Identity rejected or ignored, no access granted |
| Export job for tenant A with ID belonging to B | Bypasses public gateway | Exports only in-scope objects, no leakage of B |
| Job executes after membership revoked | Gateway allowed enqueue earlier | Follows revoke/execution-time policy |
| GraphQL mutation edits another's doc | Shared route may pass gateway | Resolver/service DENY |
| Batch update mixes Alice's and Bob's IDs | Gateway admits endpoint | Unauthorized IDs untouched; all-or-nothing/partial per contract |
| Alice's list/search/count/export API | Gateway admits | Results and counts strictly within authorized objects |
| `PATCH /documents/{id}:share` | Gateway may map coarse scope | Service checks `document.share` action separately |
| Route rewrite mismatch between gateway and service | Gateway rule may misidentify action | Independent service guard; no privilege bypass |
| API cache hit after admin request | Gateway checked token | Never serves private data to unauthorized caller |
| PDP or membership store timeout | Gateway token valid | Fail closed; no UPDATE |
| Role/owner changes between PDP ALLOW and SQL UPDATE | Gateway unaware | DB precondition blocks invalid update |
| Invalid/missing token | Gateway typically 401 | Internal service grants nothing from client headers |
| Service logs DENY yet response/DB succeeds | Gateway undetected | Test must **fail**, flagging enforcement mismatch |

### Sample TypeScript/Supertest integration test

Seeder/test harness functions below are hypothetical and must be implemented in the actual project. The test proves **the gateway may admit a request yet the service must still block it**:

~~~typescript
import request from "supertest";

describe("gateway admission is not document authorization", () => {
  it("blocks an editor from updating another editor's document in the same tenant", async () => {
    const fx = await createIsolatedFixture();
    const before = await fx.db.documents.getRaw(fx.documents.bobDraft);

    // Alice's token is valid and holds the documents.write scope.
    // This path goes through the gateway/test proxy as in production.
    const response = await request(app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.bobDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Attempted unauthorized update",
        expectedVersion: before.version
      });

    expect(response.status).toBe(404); // Per example API contract.
    const after = await fx.db.documents.getRaw(fx.documents.bobDraft);
    expect(after).toEqual(before);

    const emitted = await fx.db.outbox.countBusinessUpdates(
      fx.documents.bobDraft
    );
    expect(emitted).toBe(0);
  });
});
~~~

Add a test **calling the internal endpoint directly** within a configured test environment without exposing the service to the Internet: requests lacking valid workload identity/delegation must be blocked. Run such tests strictly in authorized internal/test environments, never scanning out-of-scope networks.

**Do not assert only HTTP 403/404.** Inspect the database, outbox, file/object storage, emails, caches, and job queues to verify unauthorized operations **create no side effects**. If an audit legitimately logs DENY, ensure it is not miscounted as a business update.

## 13. Testing services, repositories, and jobs independently of the gateway

A multi-layered testing strategy catches flaws prior to deployment:

| Layer | How to test | What to assert |
|---|---|---|
| **Gateway** | Authentication, signature/audience, route/scope, bypass headers | Invalid identities blocked at the edge |
| **Service policy** | Test subject–action–resource–context | ALLOW/DENY by owner/tenant/role/ABAC |
| **Service API** | Call endpoints with or without gateway in safe fixtures | Does not depend on "gateway already checked" |
| **Repository** | SQL integration with two users/tenants | Scoped reads/writes, 0 rows updated when unauthorized |
| **Worker/job** | Enqueue and replay forged or revoked payloads | Caller/grant checked at execution time per policy |
| **GraphQL/gRPC** | Invoke actual operations/methods | PEP present per action |
| **Cache** | Warm with owner/admin, then switch principal or revoke | Never uses stale ALLOW/data |
| **Audit** | Correlate decision/outcome by requestId | No fake ALLOW/commit, no sensitive data leaked |

**Mutation testing** is valuable: in a test environment, intentionally remove `owner_id`, `tenant_id`, or `membership.status` checks. A solid test suite must flip to **FAIL**. If removing an owner check leaves all tests passing, the suite may only test a single user or document.

**Property-based tests** can verify invariants:

~~~text
P1: resource.tenantId != verifiedTenantId => never ALLOW.
P2: actor lacks active membership => never ALLOW.
P3: action document.update and actor != owner => never ALLOW
    under the owner-only policy of this lesson.
P4: valid internal service identity != permission on object.
P5: gateway ALLOW != permission to execute if service policy is DENY.
P6: DENY => no business mutations or success events.
P7: PDP/PIP failure => never grant access using untrusted data.
~~~

These invariants must derive from actual policy. If a product allows admins or delegates to edit unowned documents, P3 must be adjusted accordingly, while tenant and delegation checks remain mandatory.

## 14. When is centralized gateway control sufficient, and when is it not?

Gateways should not be dismissed as "useless". Gateways add real value when enforcing:

- Authentication and ingress for public APIs.
- Coarse functional scopes.
- Network/API rate limiting, mTLS, and protection against certain abuse classes.
- Request normalization and deriving identity context under a trust contract.
- Global decisions independent of objects, **provided** no bypass paths exist and state is managed properly.

However, it is **insufficient** when:

- Permissions depend on owner, ACL, tenant, classification, resource state, or real-time conditions.
- Internal calls, workers, RPCs, GraphQL, batches, or admin CLIs bypass the gateway.
- The gateway decides via roles/scopes too coarse for the business action.
- Permissions can change after the request passes the gateway.
- Services hold broad system privileges acting on users' behalf.
- Caches or DB queries can bypass the active policy.

Hence the right approach is **centralized policy definition with distributed enforcement at execution points**. Use a centralized PDP and consistently tested PEPs, backed by query guards / database RLS where appropriate.

## 15. Review process for existing systems

A review to prevent "gateway-only checks" can follow this sequence:

1. **List risky actions:** private reads, edits, deletes, shares, role grants, exports, batches, cross-tenant access.
2. **Trace execution paths:** from gateway through services, repositories, caches, queues, workers, storage, and external APIs.
3. **Mark every PEP:** which layer verifies subject, action, resource, and context; which checks only token/route?
4. **Verify identity provenance:** do actor/role/tenant come from verified sources or untrusted headers/bodies?
5. **Verify resource provenance:** are owner/tenant/status loaded from a scoped DB or taken from the request URL?
6. **Inspect actual queries:** do WHERE/JOIN clauses enforce tenant, owner/ACL, and version per policy?
7. **Exercise alternative entrypoints:** direct service APIs in test environments, jobs, GraphQL, exports, caches.
8. **Test revocations/races:** role/membership changes, resource moves—do cached ALLOWs stay valid?
9. **Reconcile logs with outcomes:** are gateway ALLOW, service DENY, and DB outcomes consistent?
10. **Add regression tests and monitoring:** every discovered flaw gets a test that fails if the corresponding guard is removed.

### Pre-release checklist

- [ ] Gateway checks authentication and coarse scope, **never** treated as final object-level decision.
- [ ] Every business action has a trusted service PEP across HTTP, RPC, workers, GraphQL, and admin tools.
- [ ] Actor/service principal is verified; never trusts client-asserted identity/role/tenant.
- [ ] Tenant membership, ownership/ACL/ABAC, and resource state checked against current data.
- [ ] Repositories preserve tenant/resource scope with appropriate preconditions on UPDATE/DELETE.
- [ ] Policy and DB guards share equivalent test matrices to prevent drift when policies change.
- [ ] Fail closed if PDP/PIP cannot evaluate; never fall back to cached ALLOW.
- [ ] Background jobs execute only under valid service authority or delegation with proper revocation support.
- [ ] `401`/`403`/`404` responses match contract without leaking out-of-scope resources.
- [ ] Audits distinguish gateway admission from service decisions and business outcomes.
- [ ] Negative tests cover two users with the same role, two tenants, warm caches, direct internal calls, and races.

## 16. Self-check

1. What does a valid JWT with `documents.write` scope prove? What does it **not** prove about `doc-12`?
2. Why do two users in the same tenant with the same `editor` role still require object-level authorization?
3. If the gateway returns `ALLOW` for `PATCH /documents/12`, what else must the service and repository verify?
4. Can an internal service with valid mTLS modify any document simply because its workload identity is authenticated?
5. Why can an `X-User-Id` header become a privilege escalation vector?
6. Why do queue workers and GraphQL resolvers need their own PEPs?
7. If the policy service returns `ALLOW` just before ownership transfers to someone else, which layer must block the invalid `UPDATE`?
8. Should gateway `ALLOW` with service `DENY` be treated as a bug or a normal part of defense in depth?
9. Why is asserting HTTP `404` alone insufficient to prove the absence of BOLA?
10. To fix this flaw sustainably, should you centralize **policy definition**, **enforcement**, or both—and how?

**Takeaway:** Authentication and coarse authorization at the gateway are **the front door**, not a promise that every downstream resource is permitted. Sound decisions must bind to **current subject–action–resource–context**, be enforced in services/workers, and be backed by safe data queries. Multi-layered systems need consistent policies, verified identities, fail-closed behavior, auditing, and tests across both direct and indirect paths so the gateway never becomes the sole check.
