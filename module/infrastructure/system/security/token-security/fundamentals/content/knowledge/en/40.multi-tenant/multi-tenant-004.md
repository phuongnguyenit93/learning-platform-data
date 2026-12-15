# Cross-Tenant Token Rejection: Denying Tokens Accessing the Wrong Tenant

## 1. Context and Objectives

In a **multi-tenant** system, one application serves multiple organizations (tenants), but each organization's data, permissions, and security context must remain isolated. **Cross-tenant token rejection** is the rule of denying a request when a token is not authorized to represent the subject accessing the resource's **target tenant**, even if the token's signature is valid.

For example: a user belonging to tenant A logs in and receives a valid access token. The user modifies the URL from `/tenants/A/invoices/123` to `/tenants/B/invoices/456`. The API must detect this as a tenant-boundary violation and reject it, even if A's access token includes the `invoices:read` scope.

This lesson sits within **Security Token Security Fundamentals**: it requires understanding the token lifecycle, JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claims validation, scopes, audiences, and preventing token theft or replay. For multi-tenant systems, an important invariant is added: **a cryptographically valid token does not equate to access across all tenants' resources**.

After this lesson, learners will be able to:

- Distinguish token authentication from authorization checks for the target tenant.
- Design a mechanism to determine the target tenant from authoritative server-side data.
- Reject tokens with the wrong issuer, audience, token type, tenant context, or resource permissions.
- Properly handle multi-issuer setups, users belonging to multiple tenants, and explicitly authorized cross-tenant access.
- Test to prevent IDOR/BOLA, confused deputy, cache mixing, and cross-tenant token replay vulnerabilities.

## 2. Trust Boundaries: Three Frequently Confused Concepts

| Concept | Meaning | What Must **Not** Be Inferred |
| --- | --- | --- |
| **Valid token** | The API has verified the signature or introspection, issuer, audience, expiration, and access token requirements. | Does not prove the user can read all data managed by the API. |
| **Token tenant context** | The tenant the token was issued for or bound to operate in, per the system's claims contract. | Not necessarily the tenant owning the requested resource; a provider's `tid` claim may represent the identity's home tenant. |
| **Resource-owning tenant** | The tenant attached to the record/file/order in the database or server-controlled ownership relationship. | Must not be trusted just because the client sends `tenantId` in the path, body, header, or query. |

Common metadata fields:

- `iss` (issuer): the token-issuing authority, which must belong to the set of issuers trusted by the API; with multiple issuers, verification keys and policies must be bound to the corresponding issuer.
- `aud` (audience): the API/resource group the token is intended for. An access token meant for API X must not be accepted by default at API Y.
- `sub` (subject): the subject identifier. In multi-issuer models, use the pair **`(iss, sub)`** rather than `sub` alone as a global user key.
- `tenant_id`, `tid`, or `resource_tenant`: tenant claims **do not have a single standard name or meaning across all providers**. Use them only after defining and enforcing a token issuance contract.
- `scope`/`scp`/`roles`: privileges assigned within a context. Scope `documents:read` does not grant permission to read another tenant's documents.
- `exp`, `nbf`, `iat`, `jti`: validity window and token identifier (if present); these support lifecycle control and do not replace tenant checks.

> **Core invariant:** for every operation, the system must prove **authenticated subject + accepted tenant context + specific permission + resource belonging to the permitted tenant**. If any condition is missing, deny by default.

## 3. Illustrating the Attack Path and Rejection Point

Suppose a system has tenants A and B, both using `billing-api`:

```text
Client with tenant A's access token
          |
          | GET /tenants/B/invoices/456
          v
[1] Verify access token (issuer, signature, aud, exp...)
          |  PASS: A's token is valid
          v
[2] Look up invoice 456 in data store
          |  ownerTenant = B
          v
[3] Match path tenant against ownerTenant
          |  B = B -> PASS
          v
[4] Check if token is valid for tenant B?
          |  token bound to A -> FAIL
          v
[5] DENY (403; or 404 per resource-hiding policy)
```

The most common mistake is stopping at step [1]. A properly signed JWT only proves its contents were issued by a trusted issuer and not tampered with; it does not prove the caller is allowed to access tenant B.

**Similar attack vectors:** changing an order ID in the body, sending `X-Tenant-Id: B`, altering a GraphQL `tenantId` variable, reading a document via a file download path, or queueing a background job to run under tenant B. Enforcement must cover every resource access entry point, not just one REST controller.

## 4. Ordered Secure Verification Workflow

### Step 1 — Authenticate the Correct Access Token Type

For JWT access tokens, the resource server layer must:

1. Accept only configured signing algorithms; verify signatures with keys belonging to a trusted issuer and safe `kid` handling. Never accept `alg=none` or load JWKS dynamically from a URL controlled by the token header.
2. Check `iss` strictly against a trusted list; in multi-issuer systems, map the issuer to its corresponding JWKS and policy. Never trust a new issuer simply because a token declares its URL.
3. Verify `aud` contains the audience configured for the current API; check `exp`, `nbf`, and reasonable clock skew. Enforce `iat`/max age if required by policy.
4. Distinguish **access tokens** from **ID tokens** and **refresh tokens**. ID tokens prove login results to an OIDC client; refresh tokens obtain new tokens at the authorization server. Never accept those two types as bearer access tokens for an API.
5. Validate required claims, tenant context format, and baseline scopes/roles per the issuer contract.

If the system uses **opaque access tokens**, the API performs introspection against a trusted authorization server, requiring `active=true` and verifying audience, issuer/issuance context, client, scope, and tenant context from the returned data. Seeing `active=true` alone is insufficient to grant access to the target tenant.

**Outcome:** an authenticated identity/token to proceed with. Token information alone is not yet a resource authorization decision.

### Step 2 — Determine the Authoritative Target Tenant

The server receives `/tenants/{tenantId}/documents/{documentId}`. `tenantId` in the URL can serve as a **tenant selection parameter**, but data must be queried:

- `documents.tenant_id` is the ownership attribute stored in the database;
- if `documentId` belongs to tenant B while the path says A, return an error rather than attempting access under tenant A;
- data store queries should always include a tenant predicate, e.g., `WHERE id = :id AND tenant_id = :authorizedTenant`, providing defense directly at data access;
- if the tenant is resolved from a subdomain, gateway, or header, verify the trusted mapping and match it against the resource owner.

Never use client-chosen inputs such as `X-Tenant-Id` to bypass checks. For nested relationships (tenant → project → document), verify the full ownership chain, not just one ID in the path.

### Step 3 — Bind the Token and Subject to the Target Tenant

There are two main models; choose the model explicitly before writing validators:

| Model | Acceptance Condition | Caution |
| --- | --- | --- |
| **Tenant-bound access token** (easiest default to control) | Token issued by a trusted authorization server **for the target tenant**; claim such as `resource_tenant` matches the resource-owning tenant; user remains active with valid permissions. | Do not equate every IdP `tid` claim with `resource_tenant`; claims must have a clear semantic contract. |
| **Intentional cross-tenant delegation** (B2B/delegation) | Explicit grant/membership for the target tenant, matching audience/scope, trust policy, and server-verified resource boundaries. | A's token cannot automatically work in B simply because of a shared issuer or the user having `admin` role in A. |

An account may belong to both A and B. That **does not mean** an access token currently used for A is automatically valid in B. A common design lets the client **switch tenants via a token re-issuance/exchange step**, obtaining an access token bound to B after the authorization server verifies permissions. In other delegation models, every exception must still be represented as an explicit, target-tenant-scoped grant checked at use time.

### Step 4 — Check Specific Resource Permissions

Once the tenant matches, continue checking membership status, resource ownership/sharing permissions, and the requested action (e.g., `invoices:read`, `invoices:write`). Authorization may combine RBAC, ABAC, and sharing relationships.

**Fail-closed rule:** tenant mismatch, missing required claim, revoked membership, expired grant, or undetermined resource owner → deny. Never fall back to defaults such as `public` or the account's first tenant to "rescue" a request lacking context.

## 5. Spring Security (Java) Example at the Application Layer

Assume Spring Security Resource Server has already **verified the JWT access token** for issuer, audience, signature, and expiration. The application's authorization server issues a custom `resource_tenant` claim containing the target tenant UUID after verifying permission to select that tenant. The Java snippet below illustrates service-layer checks; repository interfaces and resource exceptions are application components to implement.

```java
public DocumentView readDocument(
        UUID tenantInPath,
        UUID documentId,
        Jwt verifiedAccessToken) {

    // Look up true ownership from DB; do not infer from URL/header.
    Document document = documents.findById(documentId)
            .orElseThrow(DocumentNotFoundException::new);

    if (!document.tenantId().equals(tenantInPath)) {
        throw new DocumentNotFoundException();
    }

    UUID tokenTenant = requireTenantClaim(
            verifiedAccessToken, "resource_tenant");

    if (!document.tenantId().equals(tokenTenant)) {
        throw new AccessDeniedException("TENANT_MISMATCH");
    }

    // Subject can collide across different issuers.
    Identity identity = new Identity(
            verifiedAccessToken.getIssuer().toString(),
            verifiedAccessToken.getSubject());

    if (!memberships.isActive(identity, tokenTenant)
            || !permissions.canRead(identity, documentId, tokenTenant)) {
        throw new AccessDeniedException("ACCESS_DENIED");
    }

    return DocumentView.from(document);
}

private UUID requireTenantClaim(Jwt jwt, String claimName) {
    String value = jwt.getClaimAsString(claimName);
    if (value == null || value.isBlank()) {
        throw new AccessDeniedException("TENANT_CLAIM_MISSING");
    }

    try {
        return UUID.fromString(value);
    } catch (IllegalArgumentException exception) {
        throw new AccessDeniedException("TENANT_CLAIM_INVALID");
    }
}
```

Production implementation notes:

- Pass only a `Jwt` **verified** by the resource server; never parse a raw JWT string manually and treat its claims as trustworthy.
- `resource_tenant` is an application-defined claim, not a standard JWT/OIDC claim. A trusted issuer must take responsibility for binding that claim to the permitted tenant. Without it, a well-defined tenant authorization mechanism is needed rather than guessing from `tid`.
- Apply checks in shared service/data-access layers or common policies so REST, GraphQL, gRPC APIs, and background jobs do not miss them. Combine with `tenant_id`-scoped queries to reduce IDOR/BOLA risk.
- If memberships/grants can be revoked immediately, do not blindly trust stale permission claims until `exp`; check current status or design appropriate TTL, revocation, and cache invalidation.
- B2B/delegation paths are a **separate policy** with auditable grants; the example above intentionally enforces a strict tenant-bound token model.

A middleware checking only `tokenTenant == pathTenant` can still leak data if `documentId` actually belongs to another tenant. Therefore, the **resource-owning tenant** must also be verified.

## 6. Multiple Issuers, JWKS, and OAuth 2.0/OIDC

In a SaaS system, you may encounter:

**One shared issuer across multiple tenants:** same `iss` and signing key set, but the authorization server issues access tokens bound to `resource_tenant`. The API validates the token as usual, then checks target tenant and permissions. Sharing a signing key does not allow cross-tenant access.

**Dedicated issuer per tenant:** the API maintains a list of trusted issuers and maps configs/JWKS to each issuer. When receiving a token from issuer A requesting resource B, it can reject at the issuer-to-tenant policy level even before checking granular permissions. Never use an arbitrary issuer URL from a token to establish new trust dynamically.

**B2B identity federation:** users may log in using their home organization's issuer while being granted permissions in a guest tenant. Separate the **home identity tenant** from the **resource tenant**. Guest permissions must derive from a trust relationship and grant approved by the target tenant, not merely a `groups`/`roles` claim in the home organization's token.

Specifically:

- OAuth 2.0 scopes are meaningful only within the bound audience and tenant context.
- OIDC ID tokens typically have `aud` set to the **client ID**; never accept them as access tokens just because they contain `sub`, `email`, or `tid`.
- For JWT access tokens following RFC 9068, enforce the corresponding profile rules (e.g., `at+jwt` token type where applicable). Other providers may use custom profiles and must be configured to match the exact contract.
- Disallow unexpected algorithms, keys from issuer A verifying tokens impersonating issuer B, or tokens from un-onboarded issuers.

## 7. Replay Protection, Revocation, and Context Mixing

Cross-tenant rejection must stay synchronized with the token lifecycle:

| Scenario | Mitigation |
| --- | --- |
| User switches from tenant A to B | Require a tenant B selection/verification step and issue a token with the appropriate tenant context; refresh data, permissions, and UI for B. |
| Tenant A's access token is stolen | Short lifetimes, secure storage, HTTPS, audience/tenant checks; DPoP or mTLS can curb use of copied tokens when properly deployed. They do **not** replace tenant checks. |
| Tenant A's refresh token used while operating in B | Refresh tokens must be bound to client, account, and session/grant; the server must not issue an access token for B without verifying B permissions. Use rotation and revocation per policy. |
| Member removed from A/B or delegation canceled | Revoke related grants/sessions, invalidate tokens, or accept a designed maximum lifetime window; invalidate permission caches and record audits. |
| Cache returns A's data to B | Cache keys must include the resource-owning tenant and relevant authorization context; never use just `documentId` or `sub`. |
| Event/queue/job lacks tenant | Include trusted tenant context in job metadata, re-verify in the worker, and query data scoped to the tenant; never take tenant from an arbitrary payload. |

In browsers, protect refresh and access tokens according to the client model (e.g., backend-for-frontend and `HttpOnly`/`Secure`/`SameSite` cookies where appropriate), defend against CSRF for cookie-based auth, and clear state/caches upon switching tenants. Never log full tokens.

## 8. Common Pitfalls and How to Fix Them

**Pitfall 1 — Checking only signature:** API returns 200 because the JWT is validly signed, regardless of which tenant the URL points to. **Fix:** add tenant authorization after authentication and before data access.

**Pitfall 2 — Trusting `X-Tenant-Id`:** client sends `X-Tenant-Id: B` to select B's data. **Fix:** the header is only a hint; verify token, policy, and DB `ownerTenant`; if a gateway injects the header, ensure client-supplied headers are stripped and authorization still runs at the backend.

**Pitfall 3 — Letting scope replace tenant authorization:** A's `documents:read` token reads B's document. **Fix:** evaluate scope alongside audience, tenant context, membership/grant, and resource ACL.

**Pitfall 4 — Using `tid` without understanding its semantics:** with federated IdPs, `tid` may be the issuing or home tenant, distinct from the resource tenant. **Fix:** define a dedicated claim for "the tenant this access token is valid for" or map a server-verified grant.

**Pitfall 5 — Treating tenant A admin as system-wide admin:** A's `admin` role gets applied to B. **Fix:** separate tenant admin, system admin, and special privileges under explicit, fully audited policies.

**Pitfall 6 — Guarding controllers but forgetting direct queries:** endpoint A has a guard, but a file download API, GraphQL resolver, or job still fetches by bare ID. **Fix:** enforce tenant predicates and policies in a shared layer; add row-level security as an extra defense layer if appropriate.

## 9. Minimum Testing Matrix by Tenant

Prepare two tenants A/B, users `alice-A` and `bob-B`, documents `doc-A` (belonging to A) and `doc-B` (belonging to B), and tokens with the right `documents-api` audience.

| Test Case | Token and Request | Expected |
| --- | --- | --- |
| Valid same-tenant | Token A, read `/tenants/A/doc-A`, sufficient permission | Allow (e.g., 200). |
| Cross-tenant access | Token A, read `/tenants/B/doc-B` | Deny (403 or 404 per policy). |
| Path tenant spoofing | Token A, read `/tenants/A/doc-B` | 404 or deny; never return `doc-B`. |
| Sufficient scope, wrong tenant | Token A has `documents:read`, read `doc-B` | Deny. |
| User belongs to both A and B, A-bound token | Token A, read `doc-B` | Deny, unless an explicit delegation policy applies to that exact token. |
| Right tenant, missing permission | Token A lacks `documents:read`, read `doc-A` | 403. |
| Different audience | Token issued for `analytics-api` used at `documents-api` | 401. |
| Untrusted issuer or bad signature | JWT from unknown/spoofed issuer | 401. |
| ID token or refresh token used at API | Wrong token type sent | 401. |
| Expired or not-yet-valid token | Past `exp` or future `nbf` | 401. |
| Missing or wrong-typed tenant context | Verified JWT missing required claim | Deny per policy: 401 if validator deems token invalid; 403 if policy deems insufficient privileges. |
| Recently revoked member | Token unexpired, B grant removed | Deny per designed revocation policy. |
| Valid delegation | Identity A has B-approved grant, token and permissions scoped to B | Allow only actions/resources within the grant. |
| Cache or job mixing | Same document ID across tenants or job missing tenant context | Never return/process another tenant's data. |

Test all three layers: **token validator**, **tenant authorization policy**, and **data-access isolation**. For apps supporting tenant switching, add integration tests for A → B → A transitions, refresh tokens, membership revocation, key rotation, and concurrent requests to catch reused caches/contexts.

### Error Codes and Auditing

- **401 Unauthorized**: no valid access token for the API (signature, issuer, audience, timestamps, token type, etc.).
- **403 Forbidden**: authenticated token lacking permission on the target tenant/resource.
- **404 Not Found**: can be used to avoid revealing another tenant's resources; must be consistent and not create ID-enumeration side channels via response or timing.

Logs should capture request/correlation ID, issuer, safe subject identifier, appropriately processed token ID (if any), tenant context, target tenant, resource type, policy decision, and encoded reason such as `TENANT_MISMATCH`. Never log raw bearer tokens, refresh tokens, or sensitive data.

## 10. Design Checklist

- [ ] Each API accepts only access tokens matching the right issuer, signature/introspection, audience, lifetime, and token type.
- [ ] The access token's tenant context has a clear definition set by a trusted issuer.
- [ ] The target tenant is matched against server-managed resource ownership.
- [ ] Access permissions are evaluated by `(issuer, subject, tenant, action, resource)` and current grant status.
- [ ] Tenant A cannot read/write B's data by changing URL, ID, header, body, query, or using a token from another issuer.
- [ ] B2B/delegation is modeled as an exception with specific, scope-limited, revocable grants.
- [ ] REST, GraphQL, gRPC, downloads, caches, message queues, and background jobs all enforce the tenant policy.
- [ ] Error handling, monitoring, and logs do not leak tokens or another tenant's data.

**Takeaway:** "JWT signature valid" is only the starting line of token verification. **Cross-tenant token rejection** is complete only when the API proves the token and subject are authorized on **the specific tenant owning the resource**; if that cannot be proven, deny.

## References

- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing issuer/audience, algorithm, and token type confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): requirements for profiled JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque token status and metadata at resource servers.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): meaning of ID tokens in OIDC flows.
