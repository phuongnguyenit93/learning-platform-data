# Resource- and Action-Based Authorization

## 1. The Problem: A Valid Token Does Not Mean Everything Is Allowed

In the **Authorization** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we need to move from the question "is this token trustworthy?" to a more precise question: **which principal is allowed to perform which action on which resource, in which context?**

A token security system must distinguish JWTs from opaque tokens, access tokens from refresh tokens, and verify issuer, audience, scope, issuance lifecycle, and revocation. However, even when all access token verification is done properly, an API can still leak data or allow modifying the wrong object if it omits **resource- and action-based authorization**.

For example, Alice signs in and obtains a valid access token with scope `documents:read`. The following two requests must have different outcomes:

~~~http
GET /api/documents/doc-201 HTTP/1.1
Host: documents.example.com
Authorization: Bearer <ALICE_ACCESS_TOKEN>
~~~

~~~http
GET /api/documents/doc-901 HTTP/1.1
Host: documents.example.com
Authorization: Bearer <ALICE_ACCESS_TOKEN>
~~~

Suppose `doc-201` belongs to a project Alice is permitted to view, while `doc-901` belongs to another tenant and is not shared. The first request can be **ALLOW**, while the second must be **DENY**. Changing the ID does not invalidate the access token's signature or expire it; the difference lies in **permissions on the specific resource**.

A mental model:

~~~text
authorize(
    principal,      // who is requesting?
    action,         // what action do they want to perform?
    resource,       // which business object?
    context         // tenant, state, relationship, environment ...
) -> ALLOW | DENY
~~~

| Input | Example | Needs Clarification |
|---|---|---|
| **Principal** | User Alice, reporting service account | Are the identity and subject type reliably authenticated? |
| **Action** | `document:read`, `document:update`, `document:delete`, `document:share` | What is the actual business operation and its side effects? |
| **Resource** | `doc-201`, an invoice, a bank account, an order | Who owns the object, which tenant does it belong to, and which policy governs it? |
| **Context** | Project membership, DRAFT status, legal hold, timestamp | What dynamic conditions constrain the action? |
| **Decision** | ALLOW, DENY | Is there sufficient trusted evidence to grant access? |

**Default rule: if permission cannot be proven, deny it.** Being authenticated does not implicitly grant permissions across all resources.

> **Distinction:** In OAuth 2.0, a *resource server* is the API accessed using an access token, such as the Documents API. *Resource* in this lesson primarily refers to the **business object** managed by the API, such as a document. The `aud` claim typically binds the token to the receiving API; it does not by itself prove permission to read every document.

## 2. Three Sequential Questions: Authentication, Token Validation, Authorization

**Authentication** establishes the identity of a user, service account, or workload. In OpenID Connect (OIDC), a client may receive an ID token to learn the sign-in outcome; a resource server typically receives an **access token** when the client calls an API.

**Token validation** checks whether the access token was issued and used properly:

1. The token comes from a configured trusted **issuer**; for JWTs, verify signature, algorithm, and appropriate key; for opaque tokens, verify via introspection or a trusted verification mechanism.
2. `aud` designates the **current resource server**, and the token is of the right type; never use an ID token as an access token.
3. The token is still valid according to `exp`, `nbf`, and status/revocation information where applicable.
4. The token carries the scopes/permissions the API requires for the action group.

**Authorization** decides whether the authenticated principal is allowed to perform the **action on the exact requested resource**. The decision may require reading owner, tenant, membership, or state from current business data.

~~~mermaid
flowchart TD
    A[Client sends request and access token] --> B{Valid token for this API?}
    B -- No --> C[401 or invalid_token error]
    B -- Yes --> D{Scope appropriate for action?}
    D -- No --> E[403 or insufficient_scope]
    D -- Yes --> F[Load resource and trusted attributes]
    F --> G{Principal authorized for resource and context?}
    G -- No --> H[403 or 404 per policy]
    G -- Yes --> I[Execute action while authorization remains valid]
~~~

Some systems combine these steps into a single PDP/policy engine, yet the logical distinction must still be maintained. Scope can be a necessary condition to reach the document-level decision; it is **not proof that Alice owns every document**.

## 3. Running Example: Multi-Tenant Document System

Suppose there is a document management platform:

| Entity | Attributes |
|---|---|
| **Alice** | `sub=alice-123`, member of `tenant-A`, owner of `doc-201` |
| **Bob** | `sub=bob-456`, editor of project Alpha in `tenant-A` |
| **Carol** | `sub=carol-789`, viewer of project Alpha in `tenant-A` |
| **Mallory** | Member of `tenant-B`, no permissions in `tenant-A` |
| **doc-201** | Document in project Alpha, `tenant-A`, owner Alice, state `DRAFT` |
| **doc-901** | Document in `tenant-B`, not shared with `tenant-A` |
| **Documents API** | `https://documents.example.com`, API protecting documents |

Illustrative policy:

- Owners can view, edit, and share their own documents when state and organizational policies permit.
- Project editors can read and edit project documents while the document is still in `DRAFT`.
- Project viewers can only read.
- Deletion is a separate action, permitted only to the owner or a valid deletion role, and blocked when the document is under **legal hold**.
- Principals from another tenant cannot access documents without valid authorization or cross-tenant sharing.

### 3.1. Resource- and Action-Based Decision Matrix

| Principal | Action | Resource | Context | Decision |
|---|---|---|---|---|
| Alice | `document:read` | doc-201 | Is owner | **ALLOW** |
| Bob | `document:update` | doc-201 | Project Alpha editor, DRAFT state | **ALLOW** |
| Carol | `document:read` | doc-201 | Project Alpha viewer | **ALLOW** |
| Carol | `document:update` | doc-201 | No edit permission | **DENY** |
| Alice | `document:read` | doc-901 | Belongs to tenant-B, not shared | **DENY** |
| Alice | `document:delete` | doc-201 | Document under legal hold | **DENY** |
| Mallory | `document:update` | doc-201 | No permissions in tenant-A | **DENY** |

**A principal may be allowed to perform action A on resource X, yet forbidden from performing action B on X or action A on Y.** Even an owner is not necessarily exempt from business constraints.

### 3.2. Actions Are Business Capabilities, Not Just HTTP Verbs

| Example Endpoint | Corresponding Action/Policy | Notes |
|---|---|---|
| `GET /documents/{id}` | `document:read` | Permission to view content |
| `PATCH /documents/{id}` | `document:update` | Permission to edit content/metadata can be separated |
| `DELETE /documents/{id}` | `document:delete` | Permission to delete; mind legal holds |
| `POST /documents/{id}/share` | `document:share` | Can alter other users' permissions |
| `POST /documents/{id}/publish` | `document:publish` | Changes publication visibility |
| `GET /documents?project=alpha` | `document:list` and `document:read` per item | Do not leak records outside authorization |
| `POST /documents/export` | `document:export` and read permission per item | Bulk export is typically more sensitive than single-item read |

A single POST endpoint can trigger multiple side effects. For example, `share` both writes a permission relationship and sends an invitation. Do not lump every action in an endpoint under a single generic `write` permission if the risks differ.

## 4. Which Claims Are Useful, and Which Are Insufficient?

Illustrative **JWT access token** payload example:

~~~json
{
  "iss": "https://login.example.com/realms/company",
  "sub": "alice-123",
  "aud": ["https://documents.example.com"],
  "client_id": "documents-web",
  "scope": "documents:read documents:write",
  "tenant_id": "tenant-A",
  "iat": 1790000000,
  "exp": 1790000900,
  "jti": "token-001"
}
~~~

This is merely decoded JSON for learning purposes; **it is not a complete signed JWT**. `tenant_id` is a custom claim whose semantics must be defined by the issuer and token contract. `client_id` may appear in a JWT access token depending on the profile; not every token has the same structure.

| Field | What It Helps Establish After Verification | What It Does Not Guarantee on Its Own |
|---|---|---|
| `iss` | Issuer responsible for minting the token | That a trusted issuer grants access to every document |
| `sub` | Principal described by the token within the issuer's scope | That the principal owns the document ID in the URL |
| `aud` | Valid target API/token recipient | That every action on the API is permitted |
| `scope` | Access scope granted to the token | That every document can be read or edited |
| `client_id` | Client issued the token per profile | That the client is the user or holds all user permissions |
| `tenant_id` | Tenant asserted by the issuer per contract | That the document in the request actually belongs to that tenant |
| `exp`, `nbf`, `iat` | Time bounds | That memberships and business entitlements have never changed |
| `jti` | Token identifier, when present | That the token is inherently replay-protected or checked for revocation |

**Never use an unverified JWT payload string to make authorization decisions.** The API must verify issuer, signature/active status, audience, token type, timestamps, and scopes before trusting claims. Do not fetch verification keys from an arbitrary JWKS URL supplied by an unverified token.

### 4.1. Issuer-Scoped Identities

If a system supports multiple issuers, two tokens with the same `sub=alice-123` but different `iss` **are not guaranteed to refer to the same person**. Principal keys may need to be based on the `(iss, sub)` pair and tenant boundaries by design. Email, display name, or a client-sent `userId` are not equivalent authorization credentials.

### 4.2. Access Token, ID Token, and Refresh Token Have Different Purposes

| Token Type | Where It Is Used | Role in Resource/Action Authorization |
|---|---|---|
| **Access token** | Client sends to the resource server matching audience | API verifies token and feeds trusted claims into policy |
| **ID token (OIDC)** | Client receives to verify authentication info | Must not replace an access token to call Documents API |
| **Refresh token** | Client sends to the Authorization Server's token endpoint | Obtains new access tokens; does not prove document permissions |

JWT and opaque tokens are two ways of **representing/verifying credentials**. JWTs can be verified locally using trusted keys; opaque tokens typically require introspection. Regardless of verification method, resource/action decisions remain the responsibility of the API or a policy component trusted by the API.

## 5. RBAC, ABAC, ReBAC Models and How to Combine Them

### 5.1. RBAC — Scoped Role-Based Permissions

Role-Based Access Control (RBAC) assigns permissions to roles, then assigns roles to principals. For example, an editor has permission to update documents in a **specific project**.

~~~text
Wrong:
    hasRole("ADMIN") -> allow editing every document

Clearer:
    hasRoleInProject(principal, "EDITOR", document.projectId)
    AND document.state == "DRAFT"
~~~

An `ADMIN` role in tenant-A does not automatically become an `ADMIN` role in tenant-B. If a person holds multiple roles across multiple organizations, policy must check whether **that role is valid for the current resource**.

### 5.2. ABAC — Attribute-Based Permissions

Attribute-Based Access Control (ABAC) uses attributes of the principal, resource, action, and context:

~~~text
ALLOW document:update
IF  principal.tenant is allowed to access document.tenant
AND principal has editor permission on document.project
AND document.state == "DRAFT"
AND document.locked == false
~~~

ABAC is useful when access depends on dynamic state. When a document transitions from DRAFT to PUBLISHED, Bob's token may still be unexpired, yet the update operation is denied under the new state.

### 5.3. ReBAC — Relationship-Based Permissions

Relationship-Based Access Control (ReBAC) relies on relationships such as ownership, project membership, or sharing:

~~~text
document:doc-201 --owned_by--> user:alice-123
document:doc-201 --in_project--> project:alpha
project:alpha     --editor--> user:bob-456
project:alpha     --viewer--> user:carol-789
~~~

When Bob leaves project Alpha, his edit permission may be lost even while his access token remains alive. If the API caches memberships or access decisions, an appropriate invalidation strategy must be designed.

### 5.4. Combined Policy

In practice, a policy can combine all three:

~~~text
ALLOW UPDATE(document)
IF  principal is valid in the document's tenant
AND (
       principal is owner
       OR principal is editor of the project containing the document
    )
AND document.state == DRAFT
AND document.locked == false
AND access token has been granted the appropriate scope for this API
~~~

**RBAC answers role-based capabilities; ReBAC answers relationships to the resource; ABAC checks additional attribute conditions.** None of these models replaces enforcing checks at the right boundary.

## 6. Enforcement Architecture: PEP, PDP, and PIP

A manageable way to organize this is:

- **PEP (Policy Enforcement Point):** where requests are intercepted and decisions enforced, typically an endpoint/service/repository.
- **PDP (Policy Decision Point):** where `(principal, action, resource, context)` is evaluated to return ALLOW or DENY.
- **PIP (Policy Information Point):** where trusted owner, tenant, membership, document state, and entitlement data are provided.
- **Authorization Server/Issuer:** the token issuer; typically does not have real-time knowledge of every business resource's state.

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant C as documents-web
    participant API as Documents API / PEP
    participant PDP as Document Policy / PDP
    participant DB as Document & Permissions / PIP
    U->>C: Request to edit doc-201
    C->>API: PATCH /documents/doc-201 + access token
    API->>API: Verify token, issuer, audience, scope
    API->>DB: Fetch metadata, ownership, and membership
    DB-->>API: tenant, owner, project, state, permissions
    API->>PDP: authorize(Alice, UPDATE, doc-201, context)
    PDP-->>API: ALLOW or DENY
    alt ALLOW
        API->>DB: Conditional update per policy/state
        DB-->>API: Write result
        API-->>C: 200/204 success
    else DENY
        API-->>C: 403/404 per policy
    end
    C-->>U: Display result
~~~

With a **JWT access token**, the API typically verifies signature and claims using configured trusted keys. With an **opaque access token**, introspection against the Authorization Server and a corresponding state-caching policy may be required. This is the credential verification step before feeding the principal into the PDP.

### 6.1. Permissions Must Be Enforced on Every Data Entry Path

Checking only at the API Gateway is usually insufficient, because the gateway may not know document ownership, current state, or sharing relationships. The Documents API must enforce permissions close to where data is accessed.

Entry paths to cover include: get by ID; list; search; export; attachment/download; bulk update; GraphQL resolvers; background jobs; gRPC; webhooks; legacy endpoints; administrative tasks. **Hiding UI buttons, checking CORS, or using hard-to-guess IDs does not replace server-side authorization.**

### 6.2. Use a Unified Policy Interface

Rather than each controller checking roles in ad-hoc ways, an interface can be structured as:

~~~text
PolicyDecision authorize(
    VerifiedPrincipal principal,
    DocumentAction action,
    DocumentResource resource,
    RequestContext context
)
~~~

These types illustrate an architectural pattern. Whether policy lives in the same application or a separate service, the PEP must apply **deny-by-default** and must not bypass decisions when the PDP/PIP fails or lacks sufficient information. An ALLOW result at one API also does not authorize downstream APIs to skip checking their own audience and permissions.

## 7. Java/Spring Security: Layer-by-Layer Implementation

The following snippets are **architectural illustrations**. `VerifiedPrincipal`, `DocumentPolicy`, `DocumentRepository`, and `PolicyDecision` are application-defined types, not built-in Spring Security APIs.

### 7.1. Step 1: Restrict Actions Using Scopes

When Spring Security OAuth2 Resource Server is configured properly, requests can be authenticated into an `Authentication` with authorities derived from the access token. Example:

~~~java
// Requires enabling method security, configuring JWT/opaque token validation,
// and mapping scopes to SCOPE_documents:write appropriately.
@PreAuthorize("hasAuthority('SCOPE_documents:write')")
@PatchMapping("/api/documents/{id}")
public DocumentDto update(
        @PathVariable String id,
        @RequestBody UpdateDocumentRequest request,
        Authentication authentication) {

    VerifiedPrincipal caller =
        principalFactory.fromVerifiedAuthentication(authentication);
    return documentService.update(caller, id, request);
}
~~~

`SCOPE_documents:write` is a common scope mapping convention depending on converter/configuration. For JWTs, **the Documents API's audience must be validated** with an appropriate configuration/validator—do not assume merely configuring `issuer-uri` satisfies every required condition. Method security checks a coarse condition; it does not yet verify whether Alice is allowed to edit `doc-201`.

### 7.2. Step 2: Load the Actual Resource From a Trusted Source

~~~java
// Illustrative pseudocode: documentPolicy uses server-side data.
DocumentDto update(
        VerifiedPrincipal caller,
        String documentId,
        UpdateDocumentRequest request) {

    Document document = documentRepository.findById(documentId)
        .orElseThrow(NotFoundException::new);

    PolicyDecision decision =
        documentPolicy.authorize(caller, DocumentAction.UPDATE, document);

    if (!decision.allowed()) {
        throw new ForbiddenException();
    }

    return documentRepository.updateAuthorized(
        caller,
        document,
        request
    );
}
~~~

**Do not take `ownerId`, `tenantId`, or `role` from the request body to self-grant permissions.** The resource ID itself is also untrusted regarding authorization; the API only uses it to look up the object and compare against verified entitlements. Handling of not-found vs. forbidden responses must avoid leaking information from another tenant.

### 7.3. Step 3: Policy Evaluates Action/Resource/Context

~~~java
// Pseudocode: helpers are application policy components.
PolicyDecision authorize(
        VerifiedPrincipal caller,
        DocumentAction action,
        Document document) {

    if (!identityPolicy.acceptedIssuer(caller.issuer())) {
        return PolicyDecision.deny("issuer");
    }
    if (!tenantPolicy.mayAccess(caller, document.tenantId())) {
        return PolicyDecision.deny("tenant");
    }

    boolean owner = ownershipPolicy.isOwner(caller, document);
    boolean editor = membershipPolicy.isEditor(caller, document.projectId());
    boolean viewer = membershipPolicy.isViewer(caller, document.projectId());

    return switch (action) {
        case READ ->
            (owner || editor || viewer)
                ? PolicyDecision.allow()
                : PolicyDecision.deny("read");

        case UPDATE ->
            (document.isDraft() && !document.isLocked() && (owner || editor))
                ? PolicyDecision.allow()
                : PolicyDecision.deny("update");

        case DELETE ->
            (owner && caller.hasPermission("document:delete")
                   && !document.isOnLegalHold())
                ? PolicyDecision.allow()
                : PolicyDecision.deny("delete");

        case SHARE ->
            (owner && sharePolicy.canShare(caller, document))
                ? PolicyDecision.allow()
                : PolicyDecision.deny("share");
    };
}
~~~

The example assumes **action-level scope** validation has been handled separately and helpers rely on trusted data. This is not a universal policy for every product: admin roles, external collaborators, sharing rules, document versioning, and organization-level permissions must be tailored to business rules. Undefined actions must be denied; avoid situations where adding a new endpoint accidentally reuses overly broad permissions.

### 7.4. TOCTOU: State Changes Between Check and Write

Suppose `doc-201` is DRAFT when the authorize step runs, but another transaction publishes the document before the update executes. If the API still writes using the stale decision, the "edit only DRAFT documents" policy is violated.

Mitigations:

- Use transactions and appropriate locking.
- Use **optimistic locking** with `version`, handle conflicts, and re-evaluate policy on retry.
- Bind tenant, ownership, state, and version into an atomic write operation.
- When policy depends on an external authorization service, define consistency boundaries and behavior when the PIP is unavailable.

Illustrative SQL example of a conditional update:

~~~sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND state = 'DRAFT'
  AND locked = FALSE
  AND version = :expected_version
  AND (
      owner_principal_id = :verified_principal_id
      OR EXISTS (
          SELECT 1
          FROM project_members pm
          WHERE pm.project_id = documents.project_id
            AND pm.principal_id = :verified_principal_id
            AND pm.role = 'EDITOR'
            AND pm.active = TRUE
      )
  );
~~~

`:authorized_tenant_id` and `:verified_principal_id` must be derived from trusted identity and policy, not taken directly from the request body. The SQL illustrates only a simple policy and does not cover all authorization variants. If affected rows equals 0, the operation did not execute; the API must handle the conflict/denial without leaking unauthorized data.

## 8. List, Search, Pagination, and Bulk Actions

Resource-based authorization does not apply only to `GET /documents/{id}`. A list endpoint can leak hundreds of records if it only checks `documents:read` and sends all data to the frontend to filter.

### 8.1. Filter Before Pagination

Wrong:

~~~text
SELECT * FROM documents;
return results to client;
frontend only displays documents for the current tenant.
~~~

By then, the data has already been transferred to the client. Permissions should be applied in the query or via a properly designed server-side filtering mechanism.

~~~sql
SELECT d.id, d.title, d.state
FROM documents d
WHERE d.tenant_id = :authorized_tenant_id
  AND (
      d.owner_principal_id = :verified_principal_id
      OR EXISTS (
          SELECT 1
          FROM project_members pm
          WHERE pm.project_id = d.project_id
            AND pm.principal_id = :verified_principal_id
            AND pm.active = TRUE
      )
  )
ORDER BY d.id
LIMIT :page_size OFFSET :page_offset;
~~~

This is a minimal query and does not model every sharing/role/issuer variant. Titles, record counts, total pages, search facets, suggestions, and thumbnails can also be **authorization-sensitive information**. Apply permission filters before computing totals and pagination.

### 8.2. Bulk Update/Export Must Evaluate Each Object

For `POST /documents/bulk-delete` containing 100 document IDs:

1. Check whether the caller has permission to perform the bulk/delete action type.
2. Load resources and entitlement data from a trusted source for each ID.
3. Evaluate action `document:delete` per principal–resource–context.
4. Clearly define transactional semantics: **all-or-nothing** or **partial success**.
5. Do not let errors/responses leak data about unauthorized resources.

`document:export` should have a separate policy with quantity/data limits where needed. Asynchronous jobs must preserve the requester's context and re-evaluate permissions at execution time per policy, avoiding silently using an all-powerful service account for every request.

## 9. Multi-Tenant and Cross-Service Delegation

### 9.1. Tenant ID From the URL Is Not Proof of Permission

~~~http
GET /api/tenants/tenant-B/documents/doc-901 HTTP/1.1
Host: documents.example.com
Authorization: Bearer <TOKEN_OF_TENANT_A_USER>
~~~

`tenant-B` and `doc-901` can be altered by the client. The API must verify that the principal has permissions in tenant-B and permissions on `doc-901`. An `ADMIN` role belonging to tenant-A carries no authority in tenant-B.

Conversely, a person may validly hold permissions in multiple tenants. Policy should not blindly compare two tenant strings; it must check membership, authorization scope, and the selected tenant per the application contract.

### 9.2. Client Credentials Are Not User Permissions

Suppose Report Service holds a service token with scope `documents:read:all`. Alice asks Report Service to export `doc-901` belonging to tenant-B. If the service uses its broad token to read the document without checking whether Alice is allowed to read `doc-901`, that can result in a **confused deputy**.

Two models must be clearly separated:

- **Application permission:** internal tasks using a service account's permissions, typically via client credentials.
- **Delegated permission:** a service acting on behalf of a user or another actor within granted boundaries.

Solutions can include checking user permissions at the deputy, scoping service tokens by tenant/purpose, and using **OAuth 2.0 Token Exchange (RFC 8693)** or on-behalf-of if supported by the issuer to obtain a downstream token with the right `aud`, scopes, and delegation context. The target resource server must still check resource-level permissions. Never forward Report Service's token to Documents API if the audience does not match.

### 9.3. Authorization Context Must Come From a Trusted Source

Do not automatically trust `X-User-Id`, `X-Tenant-Id`, `X-Role`, or JSON sent by the caller. If the system has an internal identity context forwarding channel, it must bind the forwarding service's identity, message integrity, and authorization contract. An "internal" label or sharing the same network does not by itself prove header data is trustworthy.

## 10. Token Lifecycle and Business Entitlement Changes

Bob might be removed from project Alpha while his access token still has 10 minutes remaining and contains `scope=documents:write`. If the API relies only on scope, Bob can still edit `doc-201` contrary to his current membership.

Distinguish:

- **Token validity:** token is unexpired, right issuer, aud, scope, and not revoked by system mechanisms.
- **Business authorization:** ownership, sharing, project roles, tenant, document state, and current policy.

Business permission changes do not necessarily invalidate a JWT access token immediately; JWTs verified offline may continue to be accepted until expiration unless additional state checks exist. Opaque tokens via introspection can reflect revocation sooner, depending on caching and issuer implementation. **Revoking a refresh token** restricts obtaining new tokens, but does not instantly delete every already-issued access token.

To reduce risks of stolen or replayed tokens, systems should use TLS, storage protection, narrow scopes/audiences/lifetimes, no bearer token logging, refresh token rotation, and sender-constrained access tokens (such as DPoP or mTLS) where appropriate. Those measures **do not replace** resource- and action-based policies.

### 10.1. Context-Aware Authorization Caching

Wrong:

~~~text
cache["alice-123"] = ALLOW
~~~

A decision for Alice on `doc-201` could be wrongly reused for `doc-901` or the `delete` action.

The logical cache key must account for at least the relevant dimensions:

~~~text
(issuer, subject, client, tenant, action, resource, policyVersion, context)
~~~

Depending on the model, it must also consider membership version, document state, principal type, or delegation. TTL/invalidation must match security requirements; in particular, changes like permission revocation, account lockouts, or legal holds must take effect within an acceptable timeframe.

## 11. HTTP Status Codes and Error Information

| Scenario | Common Outcome |
|---|---|
| Missing token when API requires bearer auth | **401 Unauthorized** with appropriate challenge |
| Invalid or expired token, or wrong issuer/audience | **401 Unauthorized** or `invalid_token` error per RFC 6750 |
| Valid token but missing required scope | **403 Forbidden** or `insufficient_scope` per protocol |
| Token has scope but insufficient permissions on `doc-901` | **403 Forbidden** or **404 Not Found** if hiding existence |
| Resource does not exist | **404 Not Found** |
| Document changed version/state during update | Handle conflict/condition per API design; do not perform update violating policy |

The HTTP name `401 Unauthorized` is historical; it usually indicates a requirement for valid authentication credentials. Error responses should limit disclosing owner, tenant, or data about resources the caller is not allowed to see.

## 12. Resource- and Action-Based Authorization Testing Checklist

| Test Case | Expected |
|---|---|
| Alice reads her own document with a token having right audience/scope | ALLOW if other conditions hold |
| Carol has viewer role but tries to update document | DENY |
| Alice swaps document ID in URL to a document in another tenant | DENY, no unauthorized content leaked |
| Bob is an editor, but the document is already PUBLISHED | DENY for actions restricted to DRAFT |
| Owner tries to delete a document under legal hold | DENY |
| Client sends `"role":"admin"` in JSON body | No privilege escalation |
| Validly signed JWT, but `aud` is Payments API | Reject before using claims |
| Client sends ID token instead of access token | Reject |
| List/search includes records outside permissions | Do not return unauthorized data, counts, or metadata |
| Bulk-delete contains both authorized and unauthorized IDs | Handle strictly per all-or-nothing / partial-success policy |
| Membership revoked while token is still valid | Permissions update per defined policy and cache bounds |
| Two issuers both issue `sub=alice-123` | Do not conflate the two identities |
| Two concurrent requests change state and update | Do not bypass policy due to race/TOCTOU |
| Broad service token processes user-specified IDs | Do not bypass user permissions on the resource |

Testing only the owner happy path is insufficient. Test **the same action across multiple resources, and the same resource across multiple principals and actions**, especially across tenants or when permissions change over time.

### 12.1. Audit and Observability

For important decisions, logs can record `traceId`, appropriately protected issuer/principal ID, client, principal type, tenant, action, resource ID, policy version, decision, and response status. Do not log raw access tokens, refresh tokens, or Authorization headers. Audits help detect flaws such as cross-tenant access, privileged actions triggered from public endpoints, and overly permissive policies.

## 13. Design Mistakes to Avoid

| Mistake | Why It Is Dangerous | Fix by Principle |
|---|---|---|
| Checking only authenticated | Any signed-in user can probe others' resources | Evaluate principal + action + resource + context |
| Treating read scope as permission to read all records | BOLA/IDOR | Check ownership, sharing, tenant |
| Unscoped `ADMIN` role | Admin of one tenant/project can affect another | Bind roles to boundaries and actions |
| Trusting tenant/owner/role in request | Client self-asserts permissions | Derive from trusted identity source and entitlement store |
| Hiding features only in UI | API can still be called directly | Server-side enforcement |
| Checking only the get-by-ID endpoint | List, export, attachment, bulk still leak data | Protect every entry path |
| Using stale ALLOW policy when data changes | TOCTOU, membership change, or legal hold | Conditional writes, versioning, transactions, invalidation |
| Assuming internal service token is enough | Service can become a confused deputy | Check caller, scope permissions, secure delegation |
| Only decoding JWT | Claims can be forged | Full validation of signature/issuer/audience/lifetime |
| Caching permissions solely per user | Confuses action/resource/tenant | Context-keyed cache and revocation mechanism |

## 14. Self-Review Questions

**1. Alice has a JWT with valid issuer, audience, and scope `documents:read`. Can she use it to read every document on Documents API?**

No. Those checks allow proceeding to the authorization step, but the API must still determine Alice's permissions on each individual document.

**2. Bob is an admin of project Alpha and wants to delete a document in project Beta. Is `hasRole("ADMIN")` alone enough?**

No. Roles must be checked within the right scope; the delete action and constraints like legal hold must also be verified.

**3. Alice owns the document, yet sends a token whose audience is a different API. Should audience checking be skipped because she owns the document?**

No. The token must be valid **for Documents API** before using its claims to evaluate business permissions.

**4. Carol leaves project Alpha, but her access token is still valid. Does switching from JWT to opaque tokens automatically fix all read permissions?**

No. Introspection helps verify token state; project permissions still must come from current trusted sources or a defined entitlement synchronization mechanism.

**5. Report Service has an application token `documents:read:all`. Alice requests exporting a document she has no access to. May Report Service use its own token to fulfill it?**

No. The service token proves the service's technical capability; it does not prove Alice's request is authorized. User permissions must be checked per resource or via a controlled delegation flow.

**6. A list endpoint returns no unauthorized content, yet returns the total count including another tenant's records. Is it safe?**

Not necessarily. Counts, facets, tag names, or other metadata can leak information and must be filtered by permissions.

**7. The API authorizes UPDATE while a document is DRAFT, but the document gets published before the write occurs. How should this be handled?**

Use transactions/locking, optimistic versioning, or conditional writes to prevent stale authorization decisions from causing policy-violating updates.

## 15. Decision Model Summary

When designing an endpoint, check sequentially:

1. **Who is calling?** Authenticate credentials and `(iss, sub)` identity or service principal.
2. **Can the token be used at this API?** Verify signature/active state, issuer, audience, lifetime, token type, scope, and status as applicable.
3. **What is the actual action?** Read, update, delete, share, publish, export, or side effect.
4. **What is the actual resource?** Retrieve owner, tenant, membership, state, and restrictions from trusted data.
5. **Does policy ALLOW it?** Combine RBAC, ABAC, ReBAC, or an appropriate model; deny by default.
6. **Does enforcement preserve permissions?** Cover list/bulk/jobs and prevent TOCTOU; record sufficient audit logs.

**A valid access token tells the API to what extent it can trust the credential and granted access scope; resource- and action-based authorization answers whether this principal is allowed to perform this specific operation on this exact object right now.** Both layers must work together across the entire trust model and token lifecycle.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, scopes, and OAuth model.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage, `invalid_token` and `insufficient_scope` errors.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, and claims for JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token state via introspection.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation and token exchange.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): practices for protecting token lifecycle.
- [OWASP API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization vulnerabilities.
- [OWASP API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/): function/action-level authorization vulnerabilities.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default, and server-side authorization checks.
