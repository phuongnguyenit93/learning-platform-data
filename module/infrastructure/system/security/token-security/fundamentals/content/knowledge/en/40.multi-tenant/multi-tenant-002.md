# Is the Tenant in a Token Trustworthy?

**Answer:** Tenant information in a token can be used as a **conditionally trusted input** after the token has been validated and the claim's meaning has been verified against the contract with the issuer. However, `tenant_id` in a valid token **does not automatically prove** that the caller currently has access to that tenant, nor does it prove they are allowed to read all of the tenant's data. The final decision must combine the token, current membership/permission status, and the resource's tenant boundary.

This lesson belongs to the **Multi-tenant** topic in token security fundamentals: distinguishing claim origins, validating JWT or opaque tokens, using access tokens for their intended purpose, determining which tenant is authorized, and preventing cross-tenant access across OAuth 2.0/OIDC, APIs, databases, and internal services.

## 1. The Problem: One Token Crossing Multiple Tenants

In a SaaS application, a **tenant** is a business and data isolation boundary, such as a customer company or organization. A single user may belong to multiple tenants; a tenant has multiple users, roles, and dedicated resources.

Example:

- An is an employee of tenant `acme`, with permission to read invoices in `acme`.
- An is also a guest in tenant `beta`, but has not been granted permission to view invoices in `beta`.
- The API receives `GET /tenants/beta/invoices/inv-73` accompanied by a valid access token containing `tenant_id: "acme"`.

A valid token signature **does not mean** the request is valid. The token binds the access session to `acme`, whereas the URL requests a resource from `beta`. The API must reject the request before querying `beta`'s resource.

These concepts must be distinguished:

| Concept | Question to Answer |
| --- | --- |
| Authentication | Who issued the token, has it been verified, and which subject does it represent? |
| Tenant context | Which tenant is the request currently targeting? By what rule is that tenant determined? |
| Authorization | Does the subject currently have permission to perform this action within that tenant? |
| Resource isolation | Does the accessed resource actually belong to the permitted tenant? |

Only when all four questions are resolved should the system serve the request.

## 2. Distinguishing Sources of Tenant Information

`tenant_id` is merely a common claim name; there is no rule requiring every identity provider to use this claim with the same meaning. Some systems use `org_id` or `organization`, and some use tenant to refer to the issuer's identity domain rather than the tenant that owns application data. The token contract must clearly specify **who issues it, which tenant it identifies, for which API, and what it is authorized to express**.

| Tenant Source | Trust Directly? | Proper Usage |
| --- | --- | --- |
| `X-Tenant-Id`, URL, body, query, subdomain chosen by client | **No** | Only the *requested* tenant; check against granted permissions |
| JWT payload only Base64URL-decoded | **No** | Anyone can modify this string before the token is verified |
| `tenant_id` in a fully verified JWT | **Conditionally** | An assertion by the issuer, within the token's proper purpose and lifetime |
| Tenant from a successfully introspected opaque token | **Conditionally** | Metadata returned by the issuer for a currently valid token |
| Current membership/role from the permission management system | **Conditionally** | Used to decide permissions on a specific tenant and action |
| Tenant ID of a database record | **Must be enforced** | Match during queries or writes; prevents IDOR and cross-tenant leaks |

The key point is that **trusting the asserting source** differs from **trusting an authorization conclusion**. The issuer may confirm the token was issued for `acme`, but deciding whether a specific invoice may be read still belongs to the resource server.

## 3. What Does a Valid JWT Assert?

Illustrative access token payload example (this is decoded JSON, **not** a token to trust on its own):

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["invoice-api"],
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400900,
  "jti": "token-7f2a",
  "scope": "invoice:read",
  "tenant_id": "acme"
}
~~~

A resource server receiving this access token must:

1. **Verify origin and integrity:** check the signature using trusted keys from the configured issuer; restrict allowed algorithms, and handle `kid`/JWKS under a trusted policy. Never accept `alg: none` or keys/key URLs self-specified by the token without validation.
2. **Check the issuer:** `iss` belongs to the set of issuers trusted by the API, and the verification key belongs to that exact issuer. A token with a valid signature from a different issuer can still be invalid for the API.
3. **Check the recipient:** `aud` includes `invoice-api`. A token valid for `profile-api` must not be substituted just because it shares the same signing system.
4. **Check time and status:** `exp` has not passed, `nbf`/`iat` are reasonable per policy and allowed clock skew; apply revocation or session state checks if required by the architecture.
5. **Check token type and purpose:** this must be an **access token** accepted by the API; never use an OIDC ID token meant for a client or a refresh token as a bearer token for an API. If the system distinguishes `typ`/token class, enforce it according to the issuance contract.
6. **Interpret claims per contract:** `tenant_id` is assigned by the issuer after verifying the user or service is allowed to choose that tenant, with a stable and unambiguous ID format.

If all checks pass, the API can trust that **the issuer asserted**: this access token was bound to `sub=user-123`, `tenant_id=acme`, and `scope=invoice:read` for `invoice-api` at issuance time. The API must still check current policies, such as whether membership was disabled after the token was issued.

> **Rule:** A valid token is **evidence of identity and asserted permissions**, not a pass to skip authorization checks at the resource server.

## 4. Verification Chain from Token to Data

~~~mermaid
flowchart TD
    A["API request and access token"] --> B{"Verify token: signature or introspection; issuer, audience, expiration, token type"}
    B -->|Fail| C["401 Unauthorized"]
    B -->|Pass| D["Extract subject and token-bound tenant"]
    D --> E{"Does requested tenant match allowed tenant?"}
    E -->|No| F["403 Forbidden or 404 per policy"]
    E -->|Yes| G{"Are membership, role, scope, and current policy still valid?"}
    G -->|No| F
    G -->|Yes| H["Query resource with tenant_id condition"]
    H --> I{"Does resource belong to the right tenant?"}
    I -->|No or not found| J["404 Not Found"]
    I -->|Yes| K["Return permitted data"]
~~~

In a **single-tenant-bound token** model, the API requires:

`requested_tenant == verified_token.tenant_id`

In a model where one token can access **multiple tenants**, this simple equality is insufficient: the API must determine the active tenant, verify that the tenant is within the set permitted by the issuer/policy, check membership/permissions **on that specific tenant**, and then query data with that tenant. For sensitive workflows, consider issuing short-lived access tokens bound to a single tenant per context switch to simplify auditing and reduce confusion.

Never infer the permitted tenant from an email domain, hostname, organization display name, or an arbitrary header. Those values may be used for routing or UI hints, but they do not replace authorization checks.

## 5. Applying with Spring Security and Data Queries

Suppose `invoice-api` is configured as an OAuth 2.0 Resource Server, accepting only valid access tokens from a specific issuer, verifying `aud=invoice-api`, and mapping scopes to authorities like `SCOPE_invoice:read`. The Java example below focuses on the **authorization step after the token has been verified**:

~~~java
@Service
public class InvoiceService {
    private final MembershipService membershipService;
    private final InvoiceRepository invoiceRepository;

    public InvoiceService(MembershipService membershipService,
                          InvoiceRepository invoiceRepository) {
        this.membershipService = membershipService;
        this.invoiceRepository = invoiceRepository;
    }

    @PreAuthorize("hasAuthority('SCOPE_invoice:read')")
    @Transactional(readOnly = true)
    public Invoice getInvoice(Jwt verifiedAccessToken,
                              String tenantFromPath,
                              String invoiceId) {
        // Jwt must come from SecurityContext after Resource Server verification.
        String tenantFromToken = verifiedAccessToken.getClaimAsString("tenant_id");
        if (tenantFromToken == null || !tenantFromToken.equals(tenantFromPath)) {
            throw new AccessDeniedException("Tenant mismatch");
        }

        // Check current permissions via an authoritative data source.
        String subject = verifiedAccessToken.getSubject();
        if (!membershipService.canReadInvoices(subject, tenantFromToken)) {
            throw new AccessDeniedException("Tenant permission denied");
        }

        // Tenant condition goes into the query; do not fetch by invoiceId and
        // hope the application layer filters correctly.
        return invoiceRepository
                .findByIdAndTenantId(invoiceId, tenantFromToken)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
~~~

This example illustrates the service layer; a production application also needs `SecurityFilterChain`/`JwtDecoder` configuration, issuer, audience, time, algorithm policy checks, error handling, and enabled method security (`@EnableMethodSecurity`). Do not construct a `Jwt` from request data or trust a self-decoded payload passed into the method. If the application supports service accounts, apply dedicated policies for service principals rather than assuming `sub` is always a user ID.

At the storage layer, the core principle is that every tenant-scoped data access path must be constrained by the authorized tenant:

~~~sql
SELECT id, tenant_id, amount, currency
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

The same restriction must apply to `UPDATE`, `DELETE`, listings, searches, exports, reports, and background jobs. If PostgreSQL Row-Level Security (RLS) is available, it can serve as an additional defense layer, with mechanisms to set the tenant context safely inside a transaction and reset connections properly. RLS does not replace business permission checks.

### Why Checking Only the Token Still Fails

Dangerous code example:

~~~java
// Token for acme is valid, but invoiceId might belong to beta.
return invoiceRepository.findById(invoiceId).orElseThrow();
~~~

If invoice IDs are predictable or leaked, an `acme` user can access a `beta` invoice even though `tenant_id` in the token is completely valid. This is a variant of **Broken Object Level Authorization (BOLA/IDOR)**. You must enforce **the right action on the right resource in the right tenant**, not just login authentication.

## 6. Commonly Misunderstood Scenarios

### 6.1. Tenant in URL Differs from Tenant in Token

~~~http
GET /tenants/beta/invoices/inv-73 HTTP/1.1
Authorization: Bearer <access-token-bound-to-acme>
~~~

With a single-tenant token, this must be denied. Do not take `beta` from the URL to overwrite `tenant_id` in the security context; nor should you take `acme` from the token to silently override the URL without clarifying request semantics. Error policy may return `403` or `404` to reduce information disclosure, but it must be consistent.

### 6.2. User Removed from Tenant After Token Issuance

A JWT may still have a valid signature and `exp`. If permissions must be revoked immediately, simply reading stale roles/memberships from the JWT is insufficient. Ways to reduce the exposure window include short-lived access tokens, checking current membership/policy at the API, authorization versioning (`membership_version` or `authz_version`), and token/session invalidation mechanisms when needed. Permission caches must have TTLs and invalidation mechanisms aligned with revocation requirements.

### 6.3. User Belongs to Two Organizations

A user `sub=user-123` has different permissions in `acme` and `beta`. The scope `invoice:read` without a tenant context **is not** enough to infer permission to read invoices in both. Design options include:

1. Issuing an access token per selected tenant, with `tenant_id` verified at issuance time.
2. Using a multi-tenant token with an explicitly defined set of granted tenants/permissions, validated specifically for the requested tenant.

When switching organizations in the UI, the client must obtain the corresponding valid permissions/context; changing a dropdown, URL, or header does not automatically grant additional permissions to an old token.

### 6.4. Valid Signature but Wrong Issuer or Audience

A JWT validly signed for `analytics-api` does not become a token for `invoice-api`. Likewise, a tenant ID with the same name issued by an untrusted issuer has no meaning in your system. Map issuers, keys, token types, audiences, and tenant ID namespaces explicitly; never merge issuers simply because a claim shares the same name.

### 6.5. Administrators or Internal Services Accessing Multiple Tenants

Customer support, auditing, or service-to-service operations must have **explicitly granted cross-tenant permissions**, constrained by action, tenant scope, purpose, and duration; log audits for sensitive operations. Never infer that a token with role `admin` or scope `*` is naturally allowed to read every tenant. With client credentials, `sub` may be a client/service rather than a user; apply dedicated policies for service identities and the tenants a service is authorized for.

## 7. JWT, Opaque Tokens, and Token Types in Multi-Tenant Systems

| Token Type | What to Verify? | Role of Tenant Claim |
| --- | --- | --- |
| JWT access token | Signature, issuer, audience, timestamps, token type, and validity policy | Verified claim expresses the issuer-bound tenant, yet the API still checks current permissions and resource |
| Opaque access token | Call introspection or trusted verification mechanism; check `active` and API-specific metadata | Tenant may come from introspection response; must still verify permissions and resource tenant |
| OIDC ID token | Verify per OIDC rules at the intended client | Expresses login authentication info to the client; **must not replace an access token to call APIs** |
| Refresh token | Managed, validated, and rotated/revoked by the authorization server per policy | Used to request new access tokens; **must not be sent directly to resource APIs as authorization proof** |

In OAuth 2.0, a token is a *bearer credential* if anyone holding the token can use it. A tenant claim does not prevent **token theft/replay**: you need TLS, secure token storage, short lifetimes, refresh token rotation, reuse detection, and consideration of sender-constrained tokens (such as mTLS or DPoP) where appropriate. `jti` helps with auditing or replay prevention only if the system actually maintains corresponding state; simply having `jti` in the payload does not prevent replay on its own.

## 8. Designing the Tenant Claim Lifecycle

**At token issuance:**

1. Authenticate the user or service using the appropriate flow.
2. Accept the tenant the client wants to work in as a **context selection request**.
3. The authorization server verifies that the tenant exists and that the user membership/permissions or service-to-tenant authorization remain valid.
4. Embed the canonical tenant ID from a trusted source into the access token, explicitly specifying `iss`, `aud`, `scope`, `exp`, and token type. Never copy client-declared values directly into authoritative claims.
5. Record the session/grant for auditing, permission updates, revocation, or risk-based token lifetime limits.

**During request handling:** the resource server verifies the token per section 3, validates the requested tenant per section 4, then checks current permissions and queries data with a tenant predicate. For opaque tokens, use introspection info over a trusted channel rather than trying to decode an opaque string.

**When switching tenants:** request a new tenant-bound access token or run an approved tenant selection flow; never reuse the old token as if its permissions had switched. **When revoking permissions:** update membership/policy and apply invalidation or re-verification mechanisms suited to the sensitivity level. Relying solely on JWT expiration leaves revoked permissions usable until `exp`.

## 9. Frequently Overlooked Surfaces Beyond the HTTP API

- **Cache:** cache keys must include the verified tenant ID and relevant permission factors. Caching solely by `invoiceId` can return another tenant's data.
- **Message queues and background jobs:** a `tenant_id` in a message is input data; workers must verify the message origin and the job's authorization context, then scope queries by tenant.
- **Search, export, analytics:** every query, index, object storage path, and downloadable file must enforce the tenant boundary—not just `GET /invoice/{id}`.
- **Shared database connections:** thread-local/connection/session tenant contexts must be set and cleared properly across the request/transaction lifecycle to avoid leaking a tenant to the next request.
- **Audit and observability:** log the subject, client ID, granted tenant, requested tenant, action, outcome, and correlation ID per security policy. Avoid logging raw access/refresh tokens or sensitive data.
- **Guest invitations, org transfers, tenant deletion:** memberships and aliases/domains change over time; prefer stable internal tenant IDs rather than inferring permissions from emails or tenant names.

## 10. Tenant Authorization Testing Checklist

| Scenario | Expected Result |
| --- | --- |
| JWT payload `tenant_id` modified without valid re-signing | `401`, token rejected |
| Expired token, wrong issuer, wrong audience, or wrong type | `401`, token rejected |
| Token valid for `acme`, URL requests `beta` | Denied before reading `beta` data |
| Token `acme`, invoice ID belongs to `beta` | No data returned; query must include tenant predicate |
| Valid user who has left `acme` | Denied when policy requires active permissions |
| User is viewer in `acme`, admin in `beta` | Permissions must match each tenant without mixing roles |
| Has `invoice:read` scope but no tenant membership | Denied |
| ID token/refresh token sent to API endpoint | Denied per resource server token policy |
| Cache/job/export with the same ID across two tenants | No wrong data returned, no mixed context |
| Service account not granted access to tenant `beta` | Denied even if service token is validly signed |
| Explicitly granted cross-tenant permission | Allowed only for the authorized tenant, action, and duration; audited |

Testing should cover **negative cases** and non-existent resources. If returning `404` to hide resource existence, error codes and messages must not inadvertently leak names, IDs, or data from another tenant.

## 11. Self-Check Scenario

An API has successfully verified the signature, `iss`, `aud`, and `exp` of a JWT carrying `sub=user-123`, `tenant_id=acme`, and `scope=invoice:read`. The user calls `GET /tenants/acme/invoices/inv-900`. Can the invoice be returned immediately?

**Not yet.** The API must verify that the user/service is still authorized to read invoices in `acme` and that `inv-900` actually belongs to `acme`; querying by `id` alone is insufficient. If the token is stolen, the signature remains valid for whoever holds it, so theft and replay protections remain essential.

**Takeaway:** `tenant_id` in a verified token answers "**which tenant did the issuer bind this request to?**". Authorization and data isolation answer "**is the subject allowed to perform this action on this resource, in this tenant, right now?**".
