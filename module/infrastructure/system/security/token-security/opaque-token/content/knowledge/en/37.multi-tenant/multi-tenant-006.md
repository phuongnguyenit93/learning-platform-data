# Per-Tenant Audiences

**Per-tenant audiences** are a way to bind an access token to **the exact resource belonging to the target tenant**, rather than letting the token be used indiscriminately across customers/organizations sharing the same infrastructure. In a multi-tenant SaaS system, tenant A's and tenant B's endpoints may live on the same Resource Server (RS), share an Authorization Server (AS), and both require scope `orders:read`, yet **that never means A's token may read B's Orders**.

This lesson belongs to the **Multi-Tenancy** chapter, topic **Per-Tenant Audiences**, of the **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`** module. The module goal is understanding opaque access tokens in OAuth 2.0, how they differ from JWTs, and how Resource Servers verify validity via **RFC 7662 introspection**, while designing scopes, audiences, expiration, revocation, caching, and resilience. The focus here is **not confusing an API audience with tenant authorization, and knowing when an audience needs tenant-level granularity**.

> **Security invariant:** For a request targeting tenant B, the system must verify that **the token was actually issued for B's resource/tenant under the AS–RS contract**, and that the caller is authorized to perform the operation on objects belonging to B. `active:true` together with `scope=orders:read` is **not enough**. If the token is only for A, B must deny it; if trustworthy data to enforce required tenant binding is absent, **fail closed**. Never use a self-asserted `X-Tenant` header or path segment as permission proof.

**Key benchmark:** [RFC 8707, Section 3](https://www.rfc-editor.org/rfc/rfc8707#section-3) directly discusses multi-tenancy and recommends that a protected resource's URI include a tenant-identifying portion when tokens must be prevented from being used across different tenants' resources. [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700#section-2.3) requires Resource Servers to reject tokens not intended for that resource. However, **not every multi-tenant application strictly requires a distinct `aud` value per tenant**: a shared API audience + **trusted tenant binding/ACLs** is an alternative model with its own boundaries and risks. This lesson analyzes both rather than oversimplifying to “`aud` always equals `tenant_id`”.

## 1. Learning objectives

After studying this lesson, you will be able to:

1. Distinguish `aud`, `tenant_id`, `iss`, `sub`, `client_id`, `scope`, resource URIs, and tenant membership.
2. Evaluate when the AS should issue access tokens with **per-tenant audiences**, and when a **shared API audience + tenant authorization** satisfies the threat model.
3. Use **RFC 8707 Resource Indicators** so clients request tokens for a resource URI containing a tenant identifier.
4. Explain why a client-requested `resource` does not prove permission: the AS must still verify allowed tenants, resources, and grants.
5. Understand why `active:true` from RFC 7662 does not validate a token across all tenants/RSs.
6. Design exact-match audience, tenant claim, issuer/trust validation, and object ACL checks when the RS receives a request.
7. Handle a user belonging to multiple organizations, client-credentials workloads, tenant switching, and token exchange without implicit privilege elevation.
8. Implement **Spring Security opaque introspection** with an audience/tenant-binding validator and a safe tenant resolver configuration.
9. Partition caches and manage expiration/revocation, stale authorization, AS outages, and multi-region consistency.
10. Build a test matrix against cross-tenant token replay, IDOR, host-header confusion, cache contamination, and fail-open behavior.

## 2. Model: one SaaS app, two tenants, same Orders API

Suppose the Orders platform serves:

| Component | Tenant A | Tenant B |
|---|---|---|
| Internal tenant key | `tenant-a` | `tenant-b` |
| Illustrative API URL | `https://api.example.com/tenants/tenant-a/orders` | `https://api.example.com/tenants/tenant-b/orders` |
| Client/BFF | `portal-a` | `portal-b` |
| AS | `https://auth.example.com` | May share AS or use a separate AS |
| Required read scope | `orders:read` | `orders:read` |
| Tenant-bound audience, e.g. | Tenant A's Orders URI | Tenant B's Orders URI |
| Domain policy | Membership/ACL A | Membership/ACL B |

A **Tenant key** is a system-managed canonical identifier. Do not confuse a display URL slug with a stable identifier key if slugs can change, be reused, or fail to be globally unique across regions.

### The first mistake

```text
Both tenants use:
  scope = orders:read

Developer incorrectly concludes:
  If token is active AND has orders:read => can read any order.
```

This is a **cross-tenant authorization bypass/IDOR**: the token has the right operation-type scope, but has not been verified for **the right tenant and the right object**.

### Separating three questions

- **Audience:** Which API/resource was the token issued for? Is the tenant embedded in the resource boundary?
- **Tenant authorization:** Is the caller permitted to operate in the current tenant?
- **Object authorization:** Is the caller allowed to read Order 42 in that tenant?

Answering “yes” at an earlier layer **does not automatically make later layers pass**.

## 3. Six identifiers that must be distinguished

| Data | Example | Role | Do not infer |
|---|---|---|---|
| `aud` | `https://api.example.com/tenants/tenant-a/orders` | Intended recipient/resource | Not automatically subject/owner |
| `tenant_id` | `tenant-a` | Organizational context per token/AS profile | Does not grant the full ACL |
| `iss` | `https://auth.example.com` | Issuer/trust domain | Does not always map 1:1 to tenant |
| `sub` | `user-842` | Subject identity per AS profile | Not always email or tenant |
| `client_id` | `orders-bff` | OAuth client recognized by the AS | Not the resource audience |
| `scope` | `orders:read` | Granted operation type | Does not automatically restrict tenant if just a scope name |

```text
sub       = who is represented by token?
client_id = which OAuth client obtained/uses token?
iss       = which trusted issuer made the assertion?
aud       = where may this token be redeemed?
scope     = which kind of action may be performed?
tenant_id = in which tenant context is this authorization valid?
objectACL = on which exact object is access permitted?
```

**Warning:** `tenant_id` **is not a mandatory registered core introspection claim in RFC 7662**; it is extension metadata or part of a profile. `aud` and `iss` are also **OPTIONAL** in RFC 7662 responses. If a design requires those attributes, an explicit AS–RS contract is needed—never assume they are always present.

## 4. Per-tenant request verification diagram

```mermaid
flowchart TD
    REQ["GET /tenants/tenant-b/orders/42 + Bearer T"] --> ROUTE["Resolve requested tenant B from trusted route registry"]
    ROUTE --> AUTH["Trusted AS introspection or verified cache"]
    AUTH --> ACTIVE{"Verified active + required token metadata?"}
    ACTIVE -- "No / unknown" --> DENY["DENY / fail closed"]
    ACTIVE -- "Yes" --> AUD{"aud includes exact resource audience for tenant B?"}
    AUD -- "No" --> DENY
    AUD -- "Yes" --> TID{"Trusted tenant binding includes B?"}
    TID -- "No" --> DENY
    TID -- "Yes" --> SCOPE{"SCOPE_orders:read granted?"}
    SCOPE -- "No" --> NO_SCOPE["DENY insufficient permission"]
    SCOPE -- "Yes" --> ACL{"Subject/client authorized for Order 42 in B?"}
    ACL -- "No" --> NO_SCOPE
    ACL -- "Yes" --> OK["Return allowlisted data"]
```

This illustrates a **strict tenant-bound audience architecture**. In the **shared API audience** model (section 7), checking `aud` still verifies the Orders API, while tenant binding relies on `tenant_id`/grants/membership/ACLs; never skip those steps just because `aud` is shared.

## 5. RFC 8707: resource URI containing a tenant identifier

**Resource Indicators for OAuth 2.0 (RFC 8707)** defines the `resource` parameter so a client can specify the **target protected resource** when requesting a token.

Example (credentials omitted):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <trusted-client-authentication>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Ftenants%2Ftenant-a%2Forders
```

The example above uses a **client credentials flow** to illustrate the parameter; the AS must support `resource` for the grant and verify the client is authorized for tenant A.

### What does the standard say and not say?

- `resource` is an **absolute URI**; it has no URI fragment, and RFC 8707 places constraints on queries.
- The client **may** request a resource; **the AS must check policy** before issuing an access token.
- The AS may turn the resource URI into an `aud` with the same URI or a contracted identifier.
- `resource` may be included in the authorization request and/or token request depending on flow/profile.
- For multi-tenancy, a sufficiently specific URI should contain a **tenant-distinguishing component** if audience boundaries must be per tenant.
- The AS is not obligated to issue tokens for any `resource` sent by the client; the AS may reject with `invalid_target` when appropriate.
- A token with multiple audiences can exist, yet increases trust/blast radius; do not select it by default.

**Do not take a client-requested `resource` and treat it as an authorized token for that tenant.** Every issuance still obeys client registration, allowed resources, subject/tenant membership, consent, and grant policy.

## 6. Model A: separate audience per tenant

AS issues token:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "orders-bff",
  "aud": [
    "https://api.example.com/tenants/tenant-a/orders"
  ],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1924992000
}
```

When a request arrives at `/tenants/tenant-b/orders/42`, the RS retrieves **tenant B's expected audience** from the **trusted registry**:

```text
expected = https://api.example.com/tenants/tenant-b/orders
actual   = https://api.example.com/tenants/tenant-a/orders
RESULT   = DENY
```

**Characteristics:**

- Reduces the opportunity to replay A's token at B's resource.
- Clarifies the intended tenant at the access-token resource binding layer.
- Easy to control when each tenant has its own endpoint/audience.
- When a client switches tenants, a token for the new tenant is typically required.
- If a user legitimately belongs to both A and B, A's token is still not automatically valid at B.
- AS/RS must synchronize canonical resource identifiers, tenant renames/migrations, and routing.
- The number of resource identities can grow significantly with tenant count, requiring clear registry/lifecycle management.

### When is it suitable?

Multi-tenant SaaS with strict tenant isolation, APIs encoding tenant in host/path, high leak risk, or customer requirements preventing one tenant's credential from working at another tenant. **This pattern aligns well with the multi-tenant note in RFC 8707 `3**, though tenant membership and object ACLs are still required.

## 7. Model B: shared API audience + separate tenant binding

A platform can share an audience:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "orders-bff",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1924992000
}
```

Here `aud=orders-api` only confirms the token is intended for the **Orders API**, without identifying the tenant.

### Security conditions that must be added

```text
Requested route tenant = tenant-b
Trusted token tenant   = tenant-a

audience matches Orders API?  YES
token tenant matches request? NO

RESULT = DENY
```

Checking only `aud=orders-api` and scope is **insufficient**. You must also verify a **trusted** tenant binding: AS-verified `tenant_id`, resource grant partitioning, verified tenant-scoped session/entitlement, or an equivalent mechanism. Then check ACLs.

### Trade-offs

| Criterion | Tenant-specific audience | Shared API audience + tenant binding |
|---|---|---|
| Token used on wrong tenant | Blocked at audience check | Blocked at tenant authorization check |
| Resource URI per tenant | Yes, easy tenant mapping | Not mandatory |
| AS registration/scale | Many resource identities | Fewer |
| Risk if code forgets tenant check | Still dangerous, though audience adds a layer | Very dangerous |
| Tenant switch | Usually requests new-audience token | Can request new tenant-bound token |
| Multiple-tenant grants | Requires clear specification | Requires clear tenant membership/set constraints |
| Object ACL | Still mandatory | Still mandatory |
| Best suited when | Strict isolation / per-tenant token boundary | Shared API and ultra-strict tenant policy |

**Do not claim Model B satisfies a tenant-specific audience requirement simply because a tenant claim exists.** If the threat model/contract requires tokens to carry only the tenant's intended audience, enforce it genuinely at the AS/resource boundary or via an approved equivalent mechanism.

## 8. Model C: one issuer / Authorization Server per tenant

A SaaS serving multiple enterprise IdPs:

```text
tenant-a -> AS-A: https://login-a.example.org
tenant-b -> AS-B: https://login-b.example.org
tenant-c -> AS-C: https://login-c.example.org
```

Each tenant can have a **separate issuer**, introspection endpoint, and RS client credential. However:

- **Issuer ≠ tenant** as a universal rule. One issuer can serve multiple tenants; one tenant can trust multiple issuers.
- Never use `iss`/prefixes read from an unverified opaque token string to auto-select where to send the token.
- Never dynamically build an `OpaqueTokenIntrospector` to a caller-supplied URL/hostname; that causes SSRF, credential leaks, and trust substitution.
- If selecting an AS based on the **request tenant route**, the selector only picks the **profile to use**, not authenticating the bearer. Profiles must live in an **allowlisted registry**.
- After introspection, always compare the resulting issuer/trust anchor, audience, tenant binding, and scopes.
- Never try the token sequentially against all ASs until one returns `active:true`; that can leak tokens across tenants.
- If the AS does not return `iss` in the response, trusted provenance can rest on the **authenticated, preconfigured introspection endpoint/AS identity** per contract; never fabricate `iss` from an untrusted header.

### Illustration

```text
Request /tenants/tenant-b/orders
   -> trusted route registry: tenant-b uses AS-B
   -> RS authenticates to AS-B as registered resource client
   -> AS-B introspects opaque token
   -> only if verified active + tenant-b + correct audience -> proceed
```

**The value `tenant-b` in the URL does not grant permission**; it only selects **a set of verification conditions that must be proven**. A Bearer token from A sent to B will be rejected under AS-B/profile B.

## 9. How to identify the tenant from a request without being spoofed

The tenant can be specified via:

| Location | Example | Issues to verify |
|---|---|---|
| Path | `/tenants/tenant-a/orders` | Canonicalization, route matching, tenant existence |
| Host/subdomain | `tenant-a.api.example.com` | Host header trust, TLS/gateway routing |
| Custom header | `X-Tenant: tenant-a` | User-controlled; merely a request to select tenant |
| BFF session | Active tenant in server-side session | Session binding/CSRF and membership |
| mTLS client identity | Tenant-bound workload/service registration | Certificate trust/client mapping |
| Token metadata | `tenant_id=tenant-a` | Trusted only after AS verifies token |

**Important:** A tenant selector from path/host/header **may be client-controlled**, yet can still be used to select the **expected tenant**/profile if canonicalized and looked up in an **allowlisted tenant registry**. What you must never do is treat that selector as **proof the caller is authorized**.

### Guardrails

- Decode/canonicalize paths per the web framework, avoiding double encoding and loose prefix matching.
- Validate allowed tenant IDs strictly; never concatenate them directly into AS URLs.
- Do not rely on raw `Host` or `X-Forwarded-Host` unless the proxy strips/normalizes untrusted headers.
- For renamed tenant aliases/slugs, map to immutable tenant IDs in the registry; never reuse old slugs to cause cross-tenant confusion.
- Route tenant must never overwrite `tenant_id` in the principal.
- If the exact tenant/profile cannot be identified, **deny**—never fall back to a “default tenant”.
- Test path rewriting at the gateway and Servlet context paths, which can cause route resolvers to read the wrong tenant.

## 10. Canonical audience URIs and exact-match policies

Example AS–RS registration:

```text
tenant-a audience =
  https://api.example.com/tenants/tenant-a/orders

tenant-b audience =
  https://api.example.com/tenants/tenant-b/orders
```

**Match strictly against the registered canonical identifier** (after trusted mapping), never guessing:

```text
aud.contains("tenant-a")                   // KHÔNG đủ
aud.startsWith("https://api.example.com")  // KHÔNG phân biệt tenant
aud.endsWith("/orders")                    // KHÔNG phân biệt tenant
aud.regex(".*tenant.*")                    // Không có security semantics
```

### Normalization issues

- Trailing slash presence: AS/RS must agree on one canonical form.
- Host casing/IDNA, percent encoding, path casing: **do not normalize arbitrarily** in ways that collapse two distinct resources.
- Query/fragment: under RFC 8707, resource URIs have no fragment; queries should generally be avoided.
- Domain/vanity domain aliases: mapping to canonical resource IDs must come from a trusted registry.
- Changed Tenant IDs: register versioned/audience migrations with sunsets rather than accepting all aliases forever.
- Never compare `aud` against the raw request URL, since clients/gateways may rewrite Host/port/path.
- If the AS maps a `resource` URI to `aud="orders:tenant-a"`, use exact registry mapping rather than forcing `resource==aud`.

**A canonical resource registry is a security component**, not just a string helper.

## 11. Separate scopes and per-tenant audiences

A token for A can carry the same `orders:read` scope as a token for B:

```text
Token A: aud=.../tenant-a/orders, tenant_id=tenant-a, scope=orders:read
Token B: aud=.../tenant-b/orders, tenant_id=tenant-b, scope=orders:read
```

Scope `orders:read` only describes **the operation type on the Orders API**. You do not necessarily have to mint `tenant-a:orders:read` scopes for every tenant, as that can cause **scope explosion** and complicate tenant lifecycle changes.

### Permission layering

1. **AS/client grant:** Who may request `orders:read` for tenant A?
2. **Audience:** Is this token intended for A's or B's Orders resource?
3. **Token tenant context:** Did the AS confirm the caller represents A or B?
4. **HTTP authority:** Does the caller hold `SCOPE_orders:read`?
5. **Tenant membership:** Is the caller currently allowed to operate in that tenant?
6. **Object-level ACL:** Is the caller authorized to read that specific Order?

**Do not equate** `scope` with tenant ID or `ROLE_ADMIN`. An admin of tenant A does not become an admin of tenant B.

## 12. How does the Authorization Server issue tokens per tenant?

Suppose user `user-842` belongs to tenants A and B. The Client wants a token for A:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Ftenants%2Ftenant-a%2Forders
```

**This is a WORKLOAD client-credentials example**, not representing `user-842`. For user-delegated tokens, use authorization code/PKCE/token exchange per AS profile, along with user consent/membership policy. Never pretend a client-credentials grant represents a user!

### The AS must check

- Is Client `client_id` authenticated and permitted that grant/resource/tenant?
- Does the user (for delegated flows) have membership/consent for the target tenant?
- Is the M2M workload (for client-credentials flows) allowed in that tenant?
- Is `resource` inside the allowlisted registry for that client/grant?
- Are the requested scopes granted for that resource?
- Is the tenant active and not suspended?
- Are token lifetime, sender constraints, audience multiplicity, and AS policy version valid?
- Does introspection metadata include full `aud`/`tenant_id` per RS contract?
- Can revocation block **one tenant's** tokens without inadvertently disabling another tenant?

**A client sending `resource=...tenant-b` is not permission to use tenant B.** If unauthorized, the AS must reject or withhold those privileges rather than trusting that input.

## 13. Delegated user tokens and tenant switching

A user belonging to multiple organizations may switch tenants in the UI:

```text
User U belongs to:
  tenant-a: orders:read
  tenant-b: orders:read, orders:write

At 10:00 UI active tenant = tenant-a
  access token T_A:
    aud = https://api.example.com/tenants/tenant-a/orders
    tenant_id = tenant-a
    scope = orders:read

At 10:05 user switches active tenant = tenant-b
  obtain T_B according to authorized grant/profile:
    aud = https://api.example.com/tenants/tenant-b/orders
    tenant_id = tenant-b
    scope = orders:read orders:write
```

**Do not swap `X-Tenant` from A to B while keeping T_A.** In an audience-per-tenant architecture, switching tenants requires a new AS-authorized token/resource binding, and every service verifies the current tenant from the verified token.

### BFF-specific considerations

If the browser uses session cookies and a BFF holds access tokens server-side:

- The BFF stores tokens **by session + tenant + resource audience + scope context**, not user ID alone.
- When the user switches tenants, the BFF selects/obtains the right B token; never reuse T_A.
- The BFF avoids exposing raw tokens to the browser unnecessarily.
- CSRF protection and membership checks on the tenant-switch endpoint.
- Session fixation/invalidation controls, and per-tenant token refresh/revocation isolation.
- Render the tenant menu from an entitlement service, never from a client-supplied list of tenant IDs.

## 14. Client credentials: which tenants is a workload authorized for?

A batch-job worker may serve multiple customers. Example:

```text
worker client-id = invoices-scheduler
allowed tenant set = {tenant-a, tenant-c}
scope allowed = invoices:write
```

The AS must not issue a tenant B audience token if the worker is only allowed A and C. A token:

```json
{
  "active": true,
  "client_id": "invoices-scheduler",
  "aud": ["https://api.example.com/tenants/tenant-a/invoices"],
  "tenant_id": "tenant-a",
  "scope": "invoices:write",
  "exp": 1924992000
}
```

**There may be no end-user `sub`.** The Resource Server needs an actor model distinguishing workloads from users, checking client registration, tenant access, and account-level permissions. Never fabricate `sub=tenant-a` or `sub=client_id` for coding convenience.

### Do not use a system-wide admin token by default

If a batch worker truly must process multiple tenants, a broader-audience token with entitlement constraints can be used, though **blast radius** increases sharply. Prefer per-tenant/per-task tokens when feasible, short lifetimes, workload identity binding, and per-tenant auditing. Never let tenant A's token leak into tenant B's queue/job.

## 15. One token with multiple tenant audiences: trade-offs and limits

Example:

```json
{
  "active": true,
  "aud": [
    "https://api.example.com/tenants/tenant-a/orders",
    "https://api.example.com/tenants/tenant-b/orders"
  ],
  "scope": "orders:read",
  "sub": "user-842"
}
```

An AS can issue multiple audiences if policy allows, but:

- A token stolen at tenant A can be used at B if it remains Bearer and B accepts it.
- A compromised resource server/caller can replay the token to another audience.
- Membership cannot be inferred across both audiences if tenant memberships/ACLs can change.
- Separate user consent/privileged approval may be needed per resource.
- Caching/revocation behavior may differ across tenants.
- Every tenant-specific resource must verify the route's matching audience; **never just check that any audience appears in the list**.
- Token exchange or multiple single-audience tokens are usually easier to audit and limit blast radius.

**RFC 8707 encourages a single `resource` when appropriate; multi-audience bearer tokens require high trust among resource recipients.** Do not “save token counts” by dropping required tenant isolation.

## 16. RFC 7662 introspection in multi-tenancy: `active` does not mean all tenants

RFC 7662 defines an introspection response containing boolean `active`. An AS can **respond differently depending on which Resource Server/caller introspects the same token**, including filtering metadata or returning inactive per disclosure policy. When an RS serves multiple tenants, check **the RS identity and AS-trusted tenant context**.

### Tenant A example

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token-for-tenant-a>
```

Illustrative response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "aud": ["https://api.example.com/tenants/tenant-a/orders"],
  "tenant_id": "tenant-a",
  "exp": 1924992000
}
```

**Breakdown:**

- `active:true`: AS concludes the token is valid in the response context.
- `aud`: resource recipients; bound strictly to tenant A here.
- `tenant_id`: extension claim confirming tenant A context per contract.
- `scope`: operation-type permissions; Spring may map `orders:read` to `SCOPE_orders:read`.
- `sub`: subject; identity keys should combine issuer/trust domain and subject.
- `exp`: NumericDate expiration epoch seconds on the wire.

**If B introspects the same T_A**, the AS may return `active:false` (withholding the token from B), or `active:true` with `aud` only for A. **B must deny in both cases.** Never assume the AS always filters tokens per tenant automatically; the RS enforces its own rules.

## 17. When an RFC 7662 response omits `aud` or `tenant_id`

RFC 7662 does not require `aud`/`iss`/`tenant_id` in every response. Therefore:

| Scenario | Policy when strict tenant audience is mandatory |
|---|---|
| `active:true`, right `aud`, right `tenant_id` | Proceed to scope/ACL |
| `active:true`, missing `aud` | Deny or use a specified **equivalent resource binding proof** |
| `active:true`, `aud` wrong tenant | Deny |
| `active:true`, missing `tenant_id` when required by contract | Deny |
| `active:true`, only `tenant_id` with shared audience | Apply shared-audience + tenant checks model; do not claim strict per-tenant audience |
| `active:false` | Deny; do not assert specific expired/revoked cause |
| HTTP timeout/5xx/malformed JSON | **Unknown**, fail closed |
| `active:"true"` as string | Protocol/schema error; never coerce to authenticated |

### Two valid approaches when the AS does not return audience

1. **Upgrade the AS–RS contract** so introspection returns `aud`/resource restrictions and update the RS validator.
2. **AS-side resource-aware introspection**: the AS authenticates the RS identity and guarantees `active:true` only when the token is intended for that RS/tenant, backed by verified documentation/equivalent binding proof.

**Never build a fallback:** “If `aud` is missing, let it pass because `tenant_id` looks right,” when the system requires strict per-tenant audiences. That is a security change, not a parser bugfix.

## 18. ASs can be shared or separate, but the trust anchor must be clear

An RS may have:

```text
tenant-a -> AS shared, tenant context A
tenant-b -> AS shared, tenant context B
tenant-c -> enterprise AS-C
```

**Distinctions:**

- A shared AS does not mean every tenant follows the **exact same security policy**.
- One tenant may have multiple identity providers while sharing a resource authorization domain.
- Two ASs may issue the same `sub=user-842` string for two different people.
- An opaque token has no `iss` that can be reliably read from the token string itself; content comes from the AS only after introspection.
- Never send an AS-A opaque token to AS-B to “probe” without an explicit trust/routing contract.

### AS identity per profile

A `TenantSecurityProfile` (trusted configuration data) should contain:

```text
tenantId
canonicalResourceAudience
trustedAsId / issuer
introspectionUri (https, allowlisted)
introspectionClientIdentity (secret/cert reference)
requiredScopeNames / policyVersion
allowedGrantProfiles / client policy
maxPositiveCacheTtl / revocationSlo
```

This component is managed by an **authenticated control plane**, never populated dynamically from client/request inputs. If the tenant registry is compromised, an attacker can swap the AS endpoint to a host that harvests tokens and RS secrets: protecting the registry is a high-tier security boundary.

## 19. Java: strict audience + tenant + issuer validator post-introspection

The sample below is for a **trusted tenant profile** requiring all of `aud`, `tenant_id`, and `iss` in the response. It can serve as an `OpaqueTokenIntrospector` decorator after the delegate has verified the token with a trusted AS.

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class StrictTenantAudienceIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final String expectedAudience;
    private final String expectedTenant;
    private final String expectedIssuer;

    public StrictTenantAudienceIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            String expectedAudience,
            String expectedTenant,
            String expectedIssuer
    ) {
        this.trustedDelegate = Objects.requireNonNull(trustedDelegate);
        this.expectedAudience = requireNonblank(expectedAudience);
        this.expectedTenant = requireNonblank(expectedTenant);
        this.expectedIssuer = requireNonblank(expectedIssuer);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // The delegate calls a trusted AS using RS client authentication.
        // If delegate cannot verify active, it must throw; never fail open.
        OAuth2AuthenticatedPrincipal principal =
                trustedDelegate.introspect(rawToken);

        Object actualAudience = principal.getAttribute("aud");
        Object actualTenant = principal.getAttribute("tenant_id");
        Object actualIssuer = principal.getAttribute("iss");

        boolean audienceMatches =
                actualAudience instanceof String one
                    ? expectedAudience.equals(one)
                    : actualAudience instanceof Collection<?> many
                        && many.stream().anyMatch(expectedAudience::equals);

        if (!audienceMatches
                || !expectedTenant.equals(actualTenant)
                || !expectedIssuer.equals(actualIssuer)) {
            throw new BadOpaqueTokenException(
                    "Access token is not valid for this resource context");
        }
        return principal;
    }

    private static String requireNonblank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant security profile value missing");
        }
        return value;
    }
}
```

### Guarantees and limitations

- `trustedDelegate` must **never** return a fake `OAuth2AuthenticatedPrincipal` on AS timeouts or `active:false`.
- The constructor takes **expected values from a server-side registry**, not from tokens/headers.
- `aud` is compared **strictly** against the canonical identifier—never `startsWith` or `contains`.
- `tenant_id` and `iss` must match **exactly** per the AS–RS contract.
- The sample returns the original principal so Spring maps authorities; it does not add `SCOPE_...`.
- Does not yet check `exp`/`nbf`, client allowlists, actor kind, sender proof, or object ACLs; additional validator/framework controls are needed.
- If a tenant's AS **does not return `iss`**, the strict sample rejects. You may replace the issuer claim check with **provenance authenticated by the AS endpoint/client authentication** per profile, provided it is auditable and never taken from raw tokens.
- For responses where `aud` is neither String nor Collection, the sample rejects safely. Production should validate **the full schema**, cardinality, and metadata freshness.
- The Java snippet works on Spring Security versions having matching `OpaqueTokenIntrospector` and `BadOpaqueTokenException`; test against your project's version.

**Decorator placement:** After remote introspection proves the token is active from a trusted source, and **before** Spring creates an authenticated principal for protected handlers. Any added cache must **cache results that have passed the strict validator in the right tenant namespace**.

## 20. Spring Boot: each tenant has a trusted configuration profile

Illustrative YAML example (application-defined `app.security.tenants`):

```yaml
app:
  security:
    tenants:
      tenant-a:
        issuer: https://auth.example.com
        introspection-uri: https://auth.example.com/oauth2/introspect
        introspection-client-id: orders-rs-a
        introspection-client-secret: ${TENANT_A_RS_SECRET}
        audience: https://api.example.com/tenants/tenant-a/orders
        policy-version: v3
      tenant-b:
        issuer: https://auth.example.com
        introspection-uri: https://auth.example.com/oauth2/introspect
        introspection-client-id: orders-rs-b
        introspection-client-secret: ${TENANT_B_RS_SECRET}
        audience: https://api.example.com/tenants/tenant-b/orders
        policy-version: v3
```

**This is not a built-in Spring Boot properties schema**: you must implement `@ConfigurationProperties`/binding with type validation and fetch secrets from a secret manager. Never commit literal secrets to Git.

### Are per-tenant credentials mandatory?

Not every AS requires a separate RS introspection client per tenant; one trusted credential can be shared for the Orders API while the AS returns tenant-specific audiences. However, **per-tenant credentials** limit blast radius if leaked and enable AS response filtering. Decide based on AS capabilities, tenant isolation contracts, and threat model.

### Fields to validate during tenant onboarding

- `tenantId` canonical, unique, non-reusable.
- `audience` is the exact registered identifier.
- `introspection-uri` is HTTPS, within allowlisted AS trust endpoints; disallow arbitrary redirects.
- `issuer`/trust domain is pinned and governed.
- `introspection-client-id`/secret/cert holds permissions strictly for that resource.
- Scope registry and client grant policy match.
- Token `exp` and cache TTL/revocation SLO.
- No weaker fallback profile or default tenant accidentally enabled.

## 21. Spring Security: configuring a single fixed tenant

When each tenant is deployed in a **separate service/deployment**, you can use:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class TenantOrdersSecurity {

    @Bean
    OpaqueTokenIntrospector tenantBoundIntrospector(
            TenantSecuritySettings settings
    ) {
        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector
                    .withIntrospectionUri(settings.introspectionUri())
                    .clientId(settings.rsClientId())
                    .clientSecret(settings.rsClientSecret())
                    .build();

        return new StrictTenantAudienceIntrospector(
            remote,
            settings.audience(),
            settings.tenantId(),
            settings.issuer()
        );
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            OpaqueTokenIntrospector tenantBoundIntrospector
    ) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    org.springframework.http.HttpMethod.GET,
                    "/api/orders/**"
                ).hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(tenantBoundIntrospector)
                )
            )
            .build();
    }
}
```

**`TenantSecuritySettings` is an application-specific typed configuration to implement**. `SpringOpaqueTokenIntrospector` builder APIs vary across major versions; `RestClientOpaqueTokenIntrospector`/`RestOperations` may be used depending on the BOM. Real timeouts/TLS/AS credentials and tests are required.

### When a deployment is dedicated to A

`settings.tenantId()` and `settings.audience()` are **server-side fixed** values that clients cannot alter. If any route in the deployment accidentally includes tenant B, route matchers/tenant filters must deny or the domain service must detect the mismatch—**never check audience A and proceed to process Order B**.

## 22. One RS serving multiple tenants: the tenant resolver only picks the policy

Spring Security supports multi-tenancy via `AuthenticationManagerResolver<HttpServletRequest>`. Idea:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant P as Tenant path / registry
    participant F as Bearer security filter
    participant M as Registered tenant AuthenticationManager
    participant AS as Trusted AS
    participant H as Orders handler
    C->>P: GET /tenants/tenant-b/orders/42
    P->>P: Canonical tenant-b -> profile B
    P->>F: Request + expected profile B
    F->>M: Resolve manager B (NOT authenticated yet)
    M->>AS: Introspect Bearer T using profile B
    AS-->>M: active=true + aud + tenant_id + iss
    M->>M: Verify aud for B AND tenant_id=B AND issuer
    alt Verified and scoped
        M->>H: Authenticated caller context B
        H->>H: Check Order 42 tenant/owner ACL
        H-->>C: Allowed data
    else Wrong tenant / unknown / AS failure
        M-->>C: Denied, no domain side effects
    end
```

A **Tenant selector** is a routing input that may be caller-supplied. **Never equate** “route selected manager B” with “user is authorized for B”. Only after manager B validates the token + audience/tenant checks does a principal exist.

### Registry pattern

```java
// Application-defined registry; managers created only from trusted
// tenant configurations during onboarding / secure control-plane update.
public interface TrustedTenantManagerRegistry {
    AuthenticationManager getRegisteredManager(String canonicalTenantId);
}
```

`getRegisteredManager` must return a **preconfigured** manager or null if the tenant does not exist; never interpolate `tenantId` into an AS URL and build HTTP clients dynamically. Prefer an immutable snapshot/copy-on-write registry to avoid mixed state during tenant updates.

## 23. Resolver example with allowlist and exact routing

A Servlet request-path fixed-pattern example:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.AuthenticationManager;

public final class PathTenantAuthenticationManagerResolver
        implements AuthenticationManagerResolver<HttpServletRequest> {

    private static final Pattern ROUTE =
        Pattern.compile("^/tenants/([a-z0-9-]+)/orders(?:/.*)?$");

    private final TrustedTenantManagerRegistry registry;

    public PathTenantAuthenticationManagerResolver(
        TrustedTenantManagerRegistry registry
    ) {
        this.registry = registry;
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        String contextPath = request.getContextPath();
        String uri = request.getRequestURI();

        if (!uri.startsWith(contextPath)) {
            return deny();
        }
        String path = uri.substring(contextPath.length());
        Matcher match = ROUTE.matcher(path);

        if (!match.matches()) {
            return deny();
        }

        String tenantId = match.group(1);
        AuthenticationManager selected =
            registry.getRegisteredManager(tenantId);

        return selected != null ? selected : deny();
    }

    private static AuthenticationManager deny() {
        return authentication -> {
            throw new BadCredentialsException(
                "Unregistered or unsupported tenant context");
        };
    }
}
```

### Do not copy this pattern without testing the HTTP stack

- `request.getRequestURI()` and `getContextPath()` have Servlet semantics; gateway rewriting, encoded slashes, double-encoding, casing, and normalization **must be tested**.
- The illustrative pattern only supports tenant slugs `[a-z0-9-]+`; the registry must map slugs to immutable tenant IDs and prevent slug reuse.
- Spring route matchers may parse paths differently from raw URI regexes; **mismatches must be blocked**.
- Tenant ID must never construct outbound introspection URLs; only perform allowlist registry lookups.
- Never fall back to a “default tenant manager” when the path is unknown.
- Ensure the appropriate Spring filter chain does not miss unexpected routes.
- Test proxies to prevent clients from spoofing `X-Forwarded-Prefix`/`X-Forwarded-Host` to alter path semantics.
- Managers from the registry must include **the tenant's exact introspector and strict audience validator**, not merely bearer parsing.
- Another manager (session/Basic) must not fall back and let Bearer-only routes bypass policy.

## 24. Wiring the resolver into the Resource Server filter chain

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain tenantOrdersApi(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> tenantResolver
) throws Exception {
    return http
        .securityMatcher("/tenants/**")
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET,
                "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST,
                "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.authenticationManagerResolver(tenantResolver)
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain denyEverythingElse(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(authorize ->
            authorize.anyRequest().denyAll())
        .build();
}
```

**This is a skeleton security configuration**; you still need to create the `tenantResolver` bean from the registry and properly configure client authentication, CORS/CSRF if cookie-mode exists, SessionCreationPolicy, exception mapping, and Actuator. `@Order` and `securityMatcher` dispatch **only the first matching chain**, rather than running both chains automatically.

### Pre-building managers from trusted configuration

```java
// PSEUDOCODE wiring: entry is from secure tenant registry,
// not from untrusted request input.
for (TenantSecurityProfile profile : trustedProfiles) {
    OpaqueTokenIntrospector remote =
        createAuthenticatedHttpsIntrospector(profile);
    OpaqueTokenIntrospector strict =
        new StrictTenantAudienceIntrospector(
            remote,
            profile.audience(),
            profile.id(),
            profile.issuer()
        );
    AuthenticationManager manager =
        new ProviderManager(
            new OpaqueTokenAuthenticationProvider(strict)
        );

    registerTrustedProfile(profile.id(), manager);
}
```

`TenantSecurityProfile`, `createAuthenticatedHttpsIntrospector`, and `registerTrustedProfile` are app-specific placeholders; `OpaqueTokenAuthenticationProvider`/`ProviderManager` are Spring Security APIs requiring proper imports/bean lifecycle. This is **not a single runnable configuration**. For a shared AS with the same RS credential, **per-tenant audience/tenant enforcement** is still required and can reuse a cached trusted remote client with separate decorators.

## 25. Controllers must verify route tenant against caller context

**Even though `AuthenticationManagerResolver` selected profile B**, the domain service still needs caller context/ACLs to avoid querying the wrong tenant:

```java
@GetMapping("/tenants/{tenantId}/orders/{orderId}")
public OrderDto getOrder(
    @PathVariable String tenantId,
    @PathVariable String orderId,
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    String verifiedTenant =
        (String) principal.getAttribute("tenant_id");

    if (!tenantId.equals(verifiedTenant)) {
        throw new AccessDeniedException("Wrong tenant");
    }

    return orderService.findVisibleOrder(
        verifiedTenant,
        principal.getName(),
        orderId
    );
}
```

### Snippet limitations

- The controller uses `principal.getName()` only for simplicity. A **safe identity key** may require issuer + subject + actor kind; client credentials tokens may lack user `sub`.
- `findVisibleOrder` must apply tenant + owner/ACL predicates in the repository/database, rather than merely checking `tenantId.equals(...)` and querying by ID.
- The `tenantId` path is the **target resource**, not a credential.
- When a tenant has an alias slug, compare the canonical tenant ID from the registry rather than matching a URL string against a differently formatted UUID/slug.
- `@AuthenticationPrincipal` can be null on public/anonymous routes; protected routes must use the right chain.
- Return a minimal response DTO, never the raw principal/introspection map.

**Do not check in only one place and drop domain isolation completely**: tenant in token/resource binding differs from per-Order permissions.

## 26. Shared audience profile: code and policy differ from strict audience

If an application uses `aud=orders-api` across all tenants, the validator checks only the API audience and requires a trusted `tenant_id` matching the canonicalized route:

```text
expectedAud = orders-api            (fixed in Orders RS)
expectedTenant = tenant-b           (from trusted tenant registry)
introspectionAud = orders-api
introspectionTenant = tenant-a

Audience match? yes
Tenant match?   no
Decision:       DENY
```

**Do not use section 19's strict per-tenant audience validator if the AS only returns a shared audience**, and then “fix” it by dropping the tenant check. The two models have different **token issuance contracts**, requiring separate configurations, threat models, and integration tests.

### Shared audience should verify even more

- User/client is active in the tenant and permitted at the moment of the request.
- Scopes are bound to the right tenant resource grants, not overly broad.
- Tenant membership/role revisions have short TTLs/invalidation.
- Domain row-level security or query predicates.
- Default tenant is never auto-assigned when a token lacks tenant context.
- Multi-tenant tokens carry an allowed-tenant-set only when permitted by AS contract, never from client input.
- Cross-tenant token reuse tests even when scopes match.

## 27. Multi-tenant issuer/subject identity collisions

`sub=user-123` in AS-A and AS-B **may represent two different principals**:

```text
(issuer=AS-A, sub=user-123, tenant=tenant-a) !=
(issuer=AS-B, sub=user-123, tenant=tenant-b)
```

Never use `sub` alone as a user key across multiple ASs without a trusted federation mapping.

### Suggested model

```java
public record CallerContext(
    String trustDomain,
    String issuer,
    String actorKind,
    String subjectOrClientId,
    String tenantId,
    String audience
) {}
```

`CallerContext` is app-defined and constructed only after token validation; never pull `issuer` from a header. Depending on the domain, the identity key may be `(issuer, sub)`, while tenant membership is a separate permission relation. **Do not assume every user identity key needs a tenant**: one user can belong to multiple tenants; separate global identity from tenant membership to avoid duplicate identities.

### Account linking

If a user uses two enterprise IdPs, any account linking between AS-A and AS-B must go through a verified federation/linking workflow, **never** by email equality or coincidental `sub` matching.

## 28. Tenant membership and object-level authorization

Suppose:

```text
Verified T:
  aud=https://api.example.com/tenants/tenant-a/orders
  tenant_id=tenant-a
  scope=orders:read
  sub=user-842

Target Order #42:
  tenant_id=tenant-a
  owner_sub=user-901
  visibility=private

Decision:
  DENY without explicit sharing/delegation
```

**Valid audience and tenant claim still do not permit reading someone else's Order #42** if the ACL marks it private.

### Illustrative SQL

```sql
SELECT id, status, created_at
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND (
     owner_subject = :verified_subject
     OR EXISTS (
        SELECT 1 FROM order_acl a
        WHERE a.order_id = orders.id
          AND a.grantee_subject = :verified_subject
          AND a.tenant_id = :verified_tenant_id
          AND a.permission = 'READ'
     )
  );
```

This is an **illustrative query**; production needs issuer-qualified identity keys in federated databases, bind parameters, indexes, deletion/suspension policies, row-level security if used, and transaction semantics. **Never replace `:verified_tenant_id` with a client-sent `?tenant_id` value.**

### Conversely

A tenant A admin holding `ROLE_TENANT_ADMIN` is **not** a tenant B admin. Scope `orders:read` does **not** allow omitting the tenant predicate to list orders across all customers.

## 29. API gateway, subdomains, and trust boundaries

For endpoint `tenant-a.api.example.com`:

```text
Internet client
   -> TLS / edge gateway
   -> validated Host + route tenant-a
   -> backend header/metadata with trusted gateway identity
   -> token introspection / tenant-specific audience validation
   -> domain tenant ACL
```

Failure sources:

- Self-declared Host header may not match TLS SNI/destination routing.
- `X-Forwarded-Host`/`Forwarded` can be spoofed by clients if the gateway fails to strip them.
- Reverse proxy rewrites path `/t/tenant-a` into `/tenant-b` due to misconfiguration.
- Vanity domain of tenant A gets mis-assigned to tenant B.
- Wildcard subdomain regexes allow unexpected dots/percent encoding in slugs.
- Backend skips AS checks assuming “gateway already authenticated” when the gateway only routed.

### Picking one canonical tenant source

The gateway can map Host/path against a **tenant ID registry** and forward a verified asserted attribute over a trusted internal channel; the backend must authenticate gateway identity/mTLS, strip external boundary headers, and verify assertion audience/lifetime. Or the backend resolves from the received route using an allowlist. **Never arbitrarily mix multiple sources** and pick whichever makes the request pass.

## 30. Introspection caches must bind the right tenant, AS, and resource audience

A shared introspection cache is dangerous if it only stores:

```text
cache[SHA256(token)] = { active: true, scope: orders:read }
```

Token T validated in tenant A could be accessed in B via a code path that fetches the cache entry **without comparing audience/tenant**.

### Context-scoped cache key

```text
CacheKey = (
  trustedAsId,
  rsIntrospectionClientId,
  canonicalResourceAudience,
  canonicalTenantId,
  securityPolicyRevision,
  HMAC_SHA256(cacheSecret, rawAccessToken)
)
```

Not every deployment needs all components, yet **any factor that alters validation or permission outcomes** must be bound before reusing metadata. In many cases, **one entry per token + immutable validated metadata** with re-checking of audience/tenant per request can also be safe, provided you prove no cross-trust-boundary reuse occurs.

### Safe workflow

1. Resolve tenant/profile from the **trusted registry**; never let clients pick the AS URL.
2. Compute the token's HMAC fingerprint using a separate cache secret.
3. Look up the cache in the **AS/RS/resource/tenant/policy namespace**.
4. Cache hits must be unexpired (`exp`), within cache deadline, and match policy version.
5. Use only metadata that passed the strict audience/tenant/issuer validator.
6. Verify sender proof on the current request if the token is bound.
7. Verify tenant membership/ACL under an independent freshness policy.
8. On cache miss, call the exact AS with the exact RS credential, enforcing timeouts and failing closed.
9. AS `active:false` → deny; errors/timeouts never generate positive/negative OAuth conclusions.
10. Never log raw tokens or full fingerprints.

### Avoid caching session identity

Caching verified `OAuth2AuthenticatedPrincipal` metadata **is not equivalent to** caching request A's `SecurityContext` for request B. Never let a singleton `lastAuthentication` or thread-local leak across tenants.

## 31. Introspection TTL and revocation detection limits

RFC 7662 permits caching introspection responses to trade off latency/freshness, yet **if the response includes `exp`, caching must not outlive `exp`**.

Suppose:

```text
10:00:00 RS caches T_A, aud tenant-a, active:true, TTL 45s
10:00:05 AS revokes T_A after tenant A disables user
10:00:15 RS cache hit may still accept T_A for tenant A
10:00:45 cache expires
10:00:46 RS re-introspects, AS active:false -> deny
```

If **user disablement must be enforced within 10 seconds**, a 45-second TTL is inadequate even if token expiry is 5 minutes away. Required:

- Shorter positive TTLs per risk tier.
- Reliable invalidation events from AS/IAM with revisions/tombstones.
- AS state replication consistency across regions.
- Denylist/revocation state if immediate suspension is needed.
- Domain membership checks not cached beyond freshness SLO.
- Test timestamp races: an `active:true` result arriving **after** a revocation event must not reinsert a stale entry.
- Never use stale-while-error to extend caches during outages.
- Measure revoke→all-RS-denial elapsed time, not merely event delivery.

### Do not pool TTLs across all tenants

Enterprise tenants have different compliance requirements from trial tenants; maintain **policy versions and TTL ceilings** per profile. However, never let a tenant specify a TTL via request parameters to extend authorization.

## 32. Tenant suspension and offboarding are broader than token revocation

A SaaS may **suspend tenant-a** for non-payment, fraud, or offboarding. Different states exist:

```text
Tenant ACTIVE:
  registered and allowed to access resources

Tenant SUSPENDED:
  block new grants and resource access according to contract

Tenant OFFBOARDED:
  revoke grants/RTs/ATs, remove client registrations and data access
  invalidate caches, disable routing/domain aliases
```

### Offboarding policy

1. Mark the tenant suspended in the **trusted tenant registry** with a new epoch/revision.
2. AS stops issuing new tokens for that tenant.
3. Revoke active access tokens/refresh grants per AS capabilities.
4. Resource Server blocks the tenant in **registry/domain policy**, without waiting for every token's `exp`.
5. Invalidate the tenant's introspection caches and membership/role caches.
6. Invalidate BFF sessions/service credentials; revoke certificates/secrets if needed.
7. Prevent lookups from old aliases/vanity domains from pointing to another tenant.
8. Handle that tenant's asynchronous jobs/queues per contract.
9. Maintain auditing and compliance/data-retention policies without logging tokens.
10. Verify tenant A's tokens cannot “resurrect” if A is reactivated or the slug is reused.

**Resource audience A is an identifier**, not a guarantee account A remains active. Tenant state is an independent authorization predicate; never rely solely on `aud` matching.

## 33. Client credentials workloads and tenant task queues

A worker may receive a message:

```json
{
  "job_id": "job-814",
  "tenant_id": "tenant-b",
  "action": "invoice.create"
}
```

**Do not treat `tenant_id` in the message as authorization.** The worker needs a workload identity authorized for B, and when calling Billing B must present a B-audience token + `invoices:write` and account policy.

### Anti-pattern

```text
Worker has one global token with:
  aud=all-tenants, scope=invoices:write

For every job:
  use message.tenant_id directly in SQL WHERE
```

If the job queue is injected or a service permitted to send tenant A messages submits a job for B, the worker will operate on the wrong tenant.

### Better design

- Verify queue subscription/producer identity and message signatures/authentication.
- Allowed tenants for the worker come from trusted service policy/AS registration.
- Per-task token audience/tenant, short lifetime, and per-tenant cache keys.
- Protect idempotency keys and transaction scopes per tenant.
- Never place raw tokens inside message bodies.
- Audit `who/what delegated task/tenant`.
- Background jobs outliving HTTP tokens must use a **separate workload authorization lifecycle**, never reusing old request principals indefinitely.

## 34. RFC 8693 Token Exchange to transition resources or tenants

An Orders A API needs to call Billing A, or a legitimate administrator moves work from tenant A to B. Do not forward T_A directly to Billing B.

**RFC 8693 Token Exchange** lets a client/service obtain a **new token** from the AS for another resource/audience under a delegation policy.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-service-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<current-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.com%2Ftenants%2Ftenant-a%2Finvoices&scope=invoices%3Aread
```

**This is an illustrative request**; the AS must support the grant/resource indicator and explicit delegation policies; there is no automatic right to turn `orders:read` into `invoices:read` just because the subject token is valid.

### The AS must decide

- Is the subject token active and from an allowed AS/trust domain?
- Is the client authorized for token exchange?
- Is the requested target audience/tenant inside the allowed delegation set?
- Is user consent/actor context preserved?
- Is tenant admin approval or step-up required?
- Does the new scope constitute out-of-policy privilege amplification?
- Do the new token's `exp`, `act`/delegation claims, and `tenant_id` match the contract?
- Does revoking the subject token invalidate the exchanged token?
- Audit delegated actor and tenant without leaking bearer tokens.

**Specifically:** Token exchange is **not an arbitrary tenant switch**. If a user only belongs to tenant A, the AS must not issue a tenant B audience token just because the caller passes `resource=...tenant-b`.

## 35. Service-to-service: downstream audience differs from ingress audience

Example:

```mermaid
sequenceDiagram
    autonumber
    participant BFF as BFF / Client
    participant O as Orders tenant A
    participant AS as Authorization Server
    participant P as Payments tenant A
    BFF->>O: Bearer T_orders_A, aud Orders/A
    O->>O: Introspect + verify tenant-A + orders:read
    O->>AS: Get delegated/service token for Payments/A
    AS-->>O: T_payments_A, aud Payments/A, scoped
    O->>P: Bearer T_payments_A
    P->>AS: Introspect using Payments resource identity
    AS-->>P: active:true, aud Payments/A
    P->>P: Scope + account tenant ACL + risk controls
    P-->>O: Scoped response
```

**Never forward the raw Authorization header from Orders A to Payments B.**

### Two valid models

- **Service identity:** Orders service has its own permission to call Payments for tenant A, obtaining a client-credentials token with audience Payments A.
- **Delegated identity:** AS issues a token on behalf of the subject/user per token-exchange/OBO policy, with actor/tenant provenance.

**Never attach self-asserted `X-User-Id`/`X-Tenant`** to downstream requests to replace authorization. Internal networks are not implicitly trustworthy.

## 36. BFF and sessions when a user belongs to multiple tenants

For user U belonging to A and B, the BFF may need to hold a collection of tokens:

```text
session S:
  tenant-a:
    Orders audience -> T_orders_A
    Billing audience -> T_billing_A
  tenant-b:
    Orders audience -> T_orders_B
```

### Minimum context-scoped key

```text
(session_id, canonical_tenant_id, resource_audience, scope_set/profile)
```

- Never store tokens solely by `user_id` and reuse them when the UI switches tenants.
- Verify tenant membership server-side when the user picks a tenant; enforce anti-CSRF for cookie-based switches.
- Refresh tokens/grants must also obey tenant/resource access policies; refreshes must not mint tokens for new tenants outside the grant.
- Never let the browser pick arbitrary audiences without an allowlist.
- When a user is removed from tenant A, clear BFF tokens/caches/sessions related to A per the freshness policy.
- Do not log raw access/refresh tokens; use appropriate secret storage, cookie attributes, and session lifecycles.

**A BFF reduces browser token-storage risk, yet does not replace audience/tenant checks at downstream Resource Servers**.

## 37. Multi-tenant authorization and JWT vs opaque

| Attribute | Opaque token + RFC 7662 | Locally validated JWT access token |
|---|---|---|
| Token metadata source | Trusted AS introspection response | Validated JWT signature/claims |
| Per-tenant audience | `aud`/AS resource-aware introspection | `aud` claim per token profile |
| Tenant binding | AS extension metadata/profile | Signed tenant claim/profile |
| Verify issuer | AS trusted endpoint/client + `iss` per contract | Signature issuer trust/JWKs/`iss` |
| Near-real-time revocation | Can query AS per request, bounded cache | Often needs additional state/invalidation |
| AS outage | Valid cache within TTL or fail closed | Can validate offline using trusted keys |
| Token structure | Cannot self-decode claims | Self-contained JWT, yet signature must be verified |
| Result at RS | Principal/authorities per AS + policy | Principal/authorities per decoder + policy |

**Choosing opaque tokens does not automatically solve multi-tenant audiences**: if the AS returns `active:true` for all tenants and the RS fails to enforce binding, the flaw persists. Choosing JWT does not solve it automatically either: a signed token with an overly broad `aud` can still be replayed cross-tenant if the RS checks loosely.

### Spring Security multi-tenancy

Spring Security documents `AuthenticationManagerResolver` for multiple strategies. For opaque tokens, route to **trusted introspectors/managers**, unlike `JwtIssuerAuthenticationManagerResolver` which reads JWT issuer claims post-validation/allowlist. **Never apply `JwtIssuerAuthenticationManagerResolver` directly to opaque token strings.**

## 38. Sender-constrained tokens: mitigate replay, but do not fix wrong tenant permissions

mTLS certificate-bound access tokens (RFC 8705) and DPoP (RFC 9449) bind tokens to certificates or public keys.

### Checking a tenant B request

1. Verify the token with AS B/appropriate profile.
2. Verify tenant-specific audience/tenant binding.
3. Verify scope and domain ACL.
4. If the token is bound, verify the sender certificate/DPoP proof **of the current request**.
5. Verify expiry and nonce/replay protections if required by profile.

A sender proof does not answer whether the caller holds tenant B permissions. One company sharing an mTLS client cert across two tenants still needs tenant-specific grants/audiences. Conversely, an audience A token missing its proof must be denied even if the resource matches.

**Never put proof verification into a per-token positive cache that skips request-specific DPoP `htu`, `htm`, `jti`/nonce checks.**

## 39. Roles, groups, scopes, and ABAC vary by tenant

User U may have:

```text
tenant-a:
  role=viewer
  scopes=orders:read

tenant-b:
  role=operator
  scopes=orders:read orders:write
```

Cannot be stored globally:

```text
roles[user-842] = [operator]
```

and applied to both A and B. Role/entitlement data needs tenant dimension, source, and revision.

### Rules

- `SCOPE_orders:read` shows the operation type granted to the token, not which tenant the subject belongs to.
- `ROLE_TENANT_ADMIN` can be useful, provided it is **bound to tenant context**.
- Never copy an `admin` role from profile A into a principal used with B without checking tenant.
- Domain ACL/ABAC evaluates object owner, tenant, state, delegation, and purpose.
- Role changes while tokens are cached require policy reauthorization/invalidation.
- Never trust an `X-Role` header even when the gateway routed the right tenant without verified provenance.

### Database data controls

Use tenant predicates on queries, row-level security where appropriate, and schema/db-per-tenant isolation for high risk. **DB schema per tenant does not replace audience checks**, because the application could route to the wrong datasource if tenant input is spoofed.

## 40. Tenant ID / custom domain migrations and audience lifecycle

A tenant may rename itself:

```text
Old URL: https://api.example.com/tenants/acme-old/orders
New URL: https://api.example.com/tenants/acme-new/orders
Internal immutable tenant ID: tnt_8x12
```

If audiences are built from mutable slugs, renames introduce migration risks:

- AS may still issue tokens for the old URL.
- RS might accept both old and new audiences for too long, widening blast radius.
- The old slug might be re-registered by another tenant, causing identity confusion.
- Caches hold entries under the old audience while the registry points to the new one.
- BFF holds an old token and retries against the new URL.
- Gateway/custom-domain SNI/Host mappings might point wrongly.

### Risk-reducing design

- Registry uses **immutable canonical tenant IDs** or resource URIs containing stable IDs.
- Domains/slugs are merely verified aliases with separate lifecycles.
- Audience alias migrations have explicit windows, allowlists, and no wildcards.
- Never reuse/reassign old identifiers while tokens/TTLs/grants remain alive.
- On tenant offboarding, invalidate registry/resource audiences/AS client grants and flush caches.
- Test aliases, rollbacks, tenant transfers, and replay requests post-change.
- Audit mapping changes without logging tokens.

## 41. Observability: classifying audience, tenant, and dependency errors

A dashboard showing only “401 count” cannot distinguish wrong-tenant tokens, expired tokens, revoked tokens, or AS downtime. Measure separately:

| Suggested metric/event | Question answered |
|---|---|
| `oauth.tenant_audience_mismatch_total` | How many tokens were presented at another tenant's resource? |
| `oauth.tenant_binding_mismatch_total` | Verified `tenant_id` mismatched route? |
| `oauth.unknown_tenant_route_total` | Paths/hosts hitting unregistered tenants? |
| `oauth.issuer_trust_mismatch_total` | Token/provenance outside AS profile? |
| `oauth.introspection_inactive_total` | AS confirmed token inactive? |
| `oauth.introspection_dependency_failure_total` | AS HTTP/network/protocol failed to deliver a verdict? |
| `oauth.scope_insufficient_total` | Active token lacking `SCOPE_`? |
| `oauth.tenant_acl_denied_total` | Right scope/audience, denied by domain permission? |
| `oauth.cache_cross_context_blocked_total` | Cache entry outside current tenant/audience/policy? |
| `oauth.revocation_enforcement_lag_seconds` | After revoke/suspend, how long until all RSs deny? |
| `oauth.tenant_registry_version_mismatch_total` | RS running stale config relative to control plane? |
| `oauth.multi_audience_token_total` | Tokens issued with unexpected multi-tenant audiences? |
| `oauth.tenant_switch_token_mismatch_total` | BFF sent token from previous active tenant? |
| `oauth.tenant_security_profile_reload_total` | Are registry/AS config refreshes healthy? |

**Metric names are illustrative**, not Spring built-ins. Tags should be **bounded logical profile IDs/route templates/error classes**, never raw tokens, full `sub`, emails, arbitrary custom domains, or unbounded tenant IDs if cardinality/privacy forbids it.

### Illustrative audit event

```json
{
  "event": "oauth.resource_access.denied",
  "resource_server": "orders-api",
  "tenant_ref": "tenant-b",
  "reason": "audience_mismatch",
  "as_profile": "trusted-shared-as",
  "policy_revision": "v5",
  "request_id": "req-2ba1",
  "raw_token_logged": false
}
```

- `tenant_ref` can also be business-sensitive data; apply ACLs, retention, and pseudonymization as needed.
- Never log `Authorization: Bearer ...`, AS Basic credentials, token introspection form bodies, or full principal maps.
- Never return specific allowed tenant audiences in public error responses if that risks leaking info.
- Alert on spikes in mismatches, replays, and tenant-suspension lag, while avoiding logging token payloads as “proof”.

## 42. Runbook when tenant B accepts or rejects the wrong token

### Case 1 — Tenant A token can read B's data

This is a **potential security incident**, not merely a UI bug. Steps:

1. Confirm request route/Host from redacted logs and canonical tenant ID mappings.
2. Identify which AS profile/registry revision was actually selected.
3. Inspect the introspection response in a controlled environment using a synthetic token—never copy production secrets.
4. Audit expected vs actual `aud`, trusted `tenant_id`, issuer, and scope.
5. Inspect `AuthenticationManagerResolver`/`SecurityFilterChain` route selection.
6. Check cache keys for tenant/audience/RS context; look for cross-tenant reuse.
7. Check domain queries/row-level security for mandatory tenant predicates.
8. Contain impact, revoke implicated grants/tokens, and invalidate caches per incident process.
9. Assess exposed information and audit affected tenants.
10. Add regression tests for route A→B, aliases, and multi-audience.

### Case 2 — Tenant B token hits 401 after custom domain change

Possible causes:

- AS still issues the old audience while RS expects the new audience.
- Gateway path rewrite picks tenant A's profile.
- Registry alias mapping is misconfigured.
- AS does not support the new resource URI.
- RS credentials were rotated while beans still hold the old secret.
- Token expired/revoked, or AS is timing out.

**Never “fix” by disabling `aud` checks.** Use an allowlisted/time-bounded migration mapping and reissue tokens for the exact target resource. Never assume `active:false` means expired if the AS is evaluating a different context.

### Case 3 — AS outage

- If verified caches **remain within TTL** and policy permits, reuse within the exact tenant context.
- On miss/expiration, fail closed; never try an arbitrary different AS.
- Monitor AS readiness/network, introspection client secrets, and timeout budgets.
- Dampen retry storms via bulkheads/circuit breakers.
- Never create a `temporaryAdminPrincipal` or `permitAll()`.
- Upon recovery, re-measure per-tenant revocation/suspension enforcement.

## 43. Two deep-dive case studies

### Case study A — Cross-tenant IDOR despite active token and right scope

**Hypothetical context:** User U belongs to tenant A. U's opaque token is verified by AS:

```json
{
  "active": true,
  "aud": ["https://api.example.com/tenants/tenant-a/orders"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "sub": "user-842"
}
```

The BFF calls:

```http
GET /tenants/tenant-b/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <tenant-a-opaque-token>
```

**Vulnerable version:**

```java
// SAI: chỉ kiểm scope từ authentication đã map và trả Order theo ID.
@GetMapping("/tenants/{tenant}/orders/{orderId}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto read(
    @PathVariable String tenant,
    @PathVariable String orderId
) {
    return ordersRepository.findById(orderId).orElseThrow();
}
```

If authentication did not verify audience/tenant, user A can call `tenant-b`. `orders:read` cannot stop it.

**Target design:**

- Request B selects **profile B** from the trusted registry.
- AS introspection/validator requires B's `aud` + `tenant_id=B`.
- T_A fails audience/tenant → deny **before controller**.
- If T_B is valid, controller/service still checks user B membership and Order 42 ACL.
- Repository queries solely with a tenant-bound predicate.
- Errors/logs never leak tokens, B records, or valid tenant names unnecessarily.
- Also test the shared `aud=orders-api` variant: tenant claim/ACLs must block it.

**Lesson:** Right scope does not mean tenant access; **audience-per-tenant adds a checkpoint before domain access**, yet ACLs remain indispensable.

### Case study B — Legitimate multi-tenant user, BFF keeps wrong token

**Hypothetical context:** Consultant U can read Orders in A and write Orders in B.

```text
Session S active tenant A:
  T_A: aud Orders/A, scope orders:read

Switch UI to B:
  BFF incorrectly reuses T_A
  Request: POST /tenants/B/orders
```

With strict RS validation, the result is **deny**—securely right, UX broken. Developers may be tempted to say “if the user has B membership, let T_A enter B”. **That drops T_A's resource restriction.**

**Correct fix:**

1. BFF obtains T_B from AS under a valid grant/profile rather than altering token metadata.
2. AS verifies U's membership and allowed write scope in B.
3. T_B carries audience Orders/B, `tenant_id=B`, `orders:write`.
4. BFF stores tokens by session + tenant + resource + scope.
5. On switch, invalidate/ignore token A for B, avoiding concurrent requests using a stale active-tenant.
6. RS requires B's audience/tenant/scope before the domain handler.
7. Domain service verifies the user may create orders in B and logs actor audit.
8. Test tabs A/B open concurrently to prevent mutable global `activeTenant` races.
9. When B membership is revoked, BFF clears token B and RS enforces freshness.
10. Avoid putting tenant A's user token into tenant B's logs, analytics, or network calls.

**Lesson:** Multi-membership **is not** an automatic multi-audience grant. Tokens stay bound to the AS-issued resource context.

## 44. Matrix of 96 test cases for Per-Tenant Audiences

Tests span unit, Spring MVC, AS HTTP contracts, cache/consistency, and security integration. Specific HTTP statuses depend on app policy; negative cases must verify **no wrongly authenticated principal, no side effects, and no data leaks**.

| # | Scenario | Expectation |
|---:|---|---|
| 1 | T_A aud Orders/A calls Orders/A | Passes audience; check scope/ACL next |
| 2 | T_A aud Orders/A calls Orders/B | Deny wrong audience |
| 3 | T_B aud Orders/B calls Orders/A | Deny |
| 4 | T_A active=true, scope orders:read, route B | Deny despite right scope |
| 5 | T_B aud B, scope orders:read, GET Orders/B | Passes scope; check ACL next |
| 6 | T_B aud B, read-only, POST Orders/B | Deny missing write scope |
| 7 | T_B aud B, write, POST Orders/B | Passes scope; check domain policy next |
| 8 | T_B aud B, write, GET Orders/B | Deny if read missing |
| 9 | T_A has audiences A and B, read-only | Read only within each tenant with ACL |
| 10 | Multi-audience A+B token leaked | Assess blast radius/sender constraint |
| 11 | Active=true, missing aud under strict profile | Deny |
| 12 | Active=true, aud wrong case/trailing slash | Exact match rejects unless trusted mapping |
| 13 | aud is array containing B | B matches properly |
| 14 | aud is String containing B | B matches properly |
| 15 | aud is number/map | Reject wrong type |
| 16 | aud contains URL string with tenant as substring | Never use contains/prefix |
| 17 | aud=shared Orders/API under strict profile A | Reject; do not treat as A |
| 18 | aud=shared Orders/API + trusted tenant_id=A, route A under shared model | Passes tenant binding; check ACL next |
| 19 | aud=shared Orders/API + tenant_id=A, route B | Deny |
| 20 | tenant_id missing under strict profile | Deny |
| 21 | tenant_id is number/map | Reject schema |
| 22 | tenant_id=A, aud resource B | Deny mismatch |
| 23 | tenant_id=B, aud resource A | Deny mismatch |
| 24 | active=false from AS | Deny; do not infer revoked specifically |
| 25 | active="true" wrong JSON type | Reject |
| 26 | AS HTTP 401 due to wrong RS credential | Unknown dependency, not user expired |
| 27 | AS timeout with no cache | Fail closed |
| 28 | AS HTTP 5xx | Fail closed |
| 29 | AS malformed response | Do not create principal |
| 30 | AS returns expired exp | Deny |
| 31 | Token has future nbf | Deny per profile |
| 32 | Token missing exp when contract requires | Deny |
| 33 | Trusted issuer A differs from expected issuer B | Deny |
| 34 | Same sub user-123 at AS-A and AS-B | Never merge identities |
| 35 | Opaque token has prefix looking like AS-B | Never select AS from token string |
| 36 | Route B selects manager B from registry | Manager B is invoked |
| 37 | Non-existent tenant route | Deny, no default manager |
| 38 | Uppercase tenant slug outside canonical set | Deny or map via trusted registry |
| 39 | Encoded slash in tenant path | Reject ambiguity |
| 40 | Double-encoded tenant path | Reject ambiguity |
| 41 | Context path and proxy rewrite differ | Consistent matcher/resolver |
| 42 | Fake Host header tenant B | Grants no B permissions |
| 43 | Spoofed X-Forwarded-Host | Does not alter trusted resource context |
| 44 | X-Tenant: B on route A | Does not alter principal/expected audience |
| 45 | X-Audience: Orders/B | Opens no B permissions |
| 46 | X-User: admin | Creates no identity |
| 47 | AS introspection URI built from user path | Security test blocks SSRF |
| 48 | AS-A token sent to AS-B via trial-and-error resolver | Security test blocks token leakage |
| 49 | AS-B endpoint redirects to unknown host | Never forward token/secret |
| 50 | Untrusted TLS certificate/hostname | Deny |
| 51 | Tenant registry profile B has wrong AS ID | Startup/contract test fails |
| 52 | Registry version update in progress | No half-old/half-new policy |
| 53 | Offboard tenant A while valid token remains on route A | Tenant policy denies |
| 54 | Suspend tenant B, revocation not yet propagated | Deny per tenant state |
| 55 | Reuse tenant slug post-offboarding | Must not accept previous owner's old tokens |
| 56 | Tenant A changes custom domain | Right registry mapping, no wildcard accept |
| 57 | BFF user switches A→B using T_A | B denied; BFF must obtain T_B |
| 58 | BFF user opens two tabs A/B | Never use mutable global current token for wrong tenant |
| 59 | User belongs to A+B with valid T_B | B still verifies scope/ACL |
| 60 | User belonging only to A requests resource B | AS denies |
| 61 | Workload allowed only A requests token B | AS denies |
| 62 | Client credentials token lacks user sub | Do not fabricate fake user |
| 63 | User token sub=user-842 and client credentials token client-id | Actor policy distinguishes them |
| 64 | Token exchange A Orders → B Billing without grant | AS denies |
| 65 | Valid token exchange to B | New token aud B, exact scope/delegation |
| 66 | Raw Bearer T_A forwarded to Payments B | Deny |
| 67 | B-scoped token used at another API Inventory | Deny wrong API audience |
| 68 | Read scope on private Order of another owner | Domain ACL denies |
| 69 | Tenant membership revoked while token still active | Membership freshness policy denies |
| 70 | Admin role only in tenant A, action in B | Deny |
| 71 | Database query omits tenant predicate | Test detects data leak |
| 72 | Pagination/count returns stats of another tenant | Privacy/ACL test fails |
| 73 | T_A verified cache then B looks up same token | Never use A's entry for B |
| 74 | Cache key missing AS context | Test detects cross-AS reuse |
| 75 | Cache key missing policy revision | Reject stale policy |
| 76 | Cached entry passed exp | Deny; no reuse |
| 77 | Cached entry passed positive TTL | Deny/re-introspect |
| 78 | AS outage while T_B cache entry still within TTL | Use only per policy |
| 79 | AS outage, cache entry expired | Fail closed |
| 80 | Late A revocation event | Measure enforcement lag |
| 81 | In-flight active response arrives after invalidation | Do not reinsert stale |
| 82 | Multi-region AS replica has slow revocation state | Do not overstate guarantee |
| 83 | Negative cache active:false from AS-A used at AS-B | Never cross contexts |
| 84 | mTLS-bound token A with wrong cert | Deny |
| 85 | DPoP-bound token B with invalid proof | Deny |
| 86 | Cache hit DPoP token with invalid new request proof | Deny |
| 87 | CORS preflight without Bearer | Handle CORS separately; no auto-authorize |
| 88 | Cookie-backed BFF POST switch tenant missing CSRF proof | CSRF defense per session policy |
| 89 | Missing Bearer on protected tenant path | 401; no introspection |
| 90 | Malformed Bearer token | Deny; no principal |
| 91 | Spring `opaqueToken()` MockMvc passes while validator unwired | Raw Bearer integration catches bug |
| 92 | `AuthenticationManagerResolver` picks wrong manager | Integration test detects |
| 93 | SecurityFilterChain catch-all permitAll before tenant chain | Security test fails |
| 94 | Metric labels contain raw tokens/high-cardinality tenant PII | Privacy test fails |
| 95 | Logging raw Authorization/introspection form bodies | Redaction/security test fails |
| 96 | Production profile enables allow-all introspector | Startup/security regression blocks |

### Minimum test assertions

```text
For each protected request:
  selectedTenantProfile == expectedRouteTenantProfile
  trustedAs == configuredAsForTenant
  active response verified, or valid scoped cache hit
  audience matches target resource policy
  tenant metadata/membership matches target tenant
  scope matches requested operation
  object ACL checks the requested record
  sender proof verified if constrained
  unknown/invalid result never grants principal
  raw token never logged or exposed
```

**Testing is not just HTTP status.** For denial cases, assert zero business handler calls/DB writes, exact AS client/route selection, zero tenant B metadata leaked, and tests not inheriting Authorization from prior requests.

## 45. Spring Security tests: distinguishing mock principals from real audience checks

Spring Security Test supports `opaqueToken()` to construct a mocked `Authentication`. This is convenient for testing **scopes and domain ACLs**, yet **bypasses AS HTTP introspection and the real `StrictTenantAudienceIntrospector`**.

### Test 1 — controller scope/ACL with mock principal

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class TenantOrderScopeTests {

    @Autowired MockMvc mockMvc;

    @Test
    void verifiedTenantAWithReadScopeCanPassHttpScopeRule()
            throws Exception {
        mockMvc.perform(get("/tenants/tenant-a/orders/42")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put(
                        "tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void writeOnlyScopeDoesNotGrantOrdersRead()
            throws Exception {
        mockMvc.perform(get("/tenants/tenant-a/orders/42")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put(
                        "tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:write"))))
            .andExpect(status().isForbidden());
    }
}
```

**Assumptions:** The test context (e.g., SpringBootTest/AutoConfigureMockMvc or WebMvcTest with security setup) has controller `GET /tenants/tenant-a/orders/42`, Order 42 exists, and domain ACL permits the mock caller to read. Without fixtures, 404 may be right; do not misattribute that to a scope error. Also test principal identity `sub`/issuer when the service actually uses them.

**The test above does not prove per-tenant audiences.** `opaqueToken()` creates a security context directly and can bypass the remote introspector. Never report this as end-to-end audience validation.

### Test 2 — raw Bearer flowing through AuthenticationManagerResolver and AS stub

To verify **exact token audience/tenant**:

```http
GET /tenants/tenant-b/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer synthetic-token-for-tenant-a
```

AS HTTP test stub for profile B returns:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/tenants/tenant-a/orders"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1924992000
}
```

**Expected:**

- Resolver selects the exact **registered B manager**, not default A.
- Remote introspection B is called once (assuming cache miss).
- B's `StrictTenantAudienceIntrospector` rejects because `aud` and `tenant_id` do not match B.
- Orders domain handler is never invoked.
- No tenant B data, no tokens/RS secrets in logs.
- Scenarios where AS returns `active:false` also deny, though for a different reason.

### Pseudocode test wiring with Mockito

```java
// PSEUDOCODE ONLY: requires test application context,
// mock remote delegate bound into manager B, orderService spy,
// helper principalA() returns proper OAuth2AuthenticatedPrincipal.
@Test
void tokenAIsRejectedAtTenantB() throws Exception {
    when(remoteIntrospectorForB.introspect("synthetic-token-a"))
        .thenReturn(principalA());

    mockMvc.perform(get("/tenants/tenant-b/orders/42")
            .header("Authorization", "Bearer synthetic-token-a"))
        .andExpect(status().isUnauthorized());

    verify(remoteIntrospectorForB).introspect("synthetic-token-a");
    verify(orderService, never()).readOrder(any(), any());
}
```

**Note:** `status().isUnauthorized()` fits only the agreed Bearer-entry-point semantics; custom handlers may map certain errors differently. `principalA()`/`remoteIntrospectorForB`/`orderService` are test helpers/fixtures, **not built-in Spring APIs**. Never mock the strict wrapper itself simultaneously, as that would hide bugs.

### Test 3 — real AS HTTP transport contract

With a live AS HTTP stub:

1. Return `active:true`/`active:false`/malformed `active`.
2. Return `aud` as String vs Array.
3. Return missing/wrong-typed `tenant_id`, wrong issuer, and expired `exp`.
4. Verify the exact RS client credentials used (assert only in test; never log secrets).
5. Simulate connection/read timeouts, 429/5xx, and AS credential failures.
6. Verify Caffeine/Redis cache TTLs without reusing A's entry at B.
7. With tenant-specific ASs, assert tokens are never sent to a foreign AS.
8. Run through a real gateway in staging to verify Host/path rewrites.

## 46. Implementation checklist for Per-Tenant Audiences

### AS / token issuance

- [ ] Clearly choose strict tenant audience vs shared API audience + tenant binding; obtain security owner approval.
- [ ] Tenant resource identifiers are canonical, stable, unique.
- [ ] RFC 8707 `resource` includes a tenant portion if designing strict per-tenant audiences.
- [ ] AS enforces client/grant/resource allowlists, user consent/membership, or workload tenant entitlements.
- [ ] AS does not issue multi-tenant-audience tokens by default unnecessarily.
- [ ] AS–RS contract requires `aud`/`tenant_id`/`iss`/`exp` metadata or equivalent trusted binding proof.
- [ ] Tenant switching issues tokens for the exact target tenant rather than just changing headers.
- [ ] Client-credentials never fabricates user `sub`.
- [ ] Token exchange to another tenant passes only via delegation policy without automatic scope escalation.
- [ ] AS client secrets, certs, and grant/consent registries have rotation/revocation lifecycles.

### Resource Server / Spring Security

- [ ] Tenant selectors (path/host/session) only select the expected policy; **never prove permission**.
- [ ] Resolver looks up an allowlisted tenant registry; never interpolates tenant input into AS URLs.
- [ ] Unknown/suspended tenants have no permissive default manager.
- [ ] `AuthenticationManagerResolver` is wired into the exact Bearer-only chain.
- [ ] Route matchers, context paths, normalization, proxies, `@Order`, and deny fallbacks are tested.
- [ ] Remote introspector calls only trusted ASs with RS client authentication and TLS.
- [ ] `active:true` must be verified via AS/unexpired cache, never via exception fallback.
- [ ] Required issuer/audience/tenant policies are verified accurately before creating principals.
- [ ] `aud` never uses `contains`, partial URIs, or unapproved wildcards.
- [ ] Wrong-typed or missing `tenant_id`/issuer metadata fails closed per strict contract.
- [ ] Scopes `SCOPE_...` verify exact actions and methods.
- [ ] Route and principal `tenant_id` are canonicalized and matched accurately.
- [ ] Membership, roles, owner/ACLs are enforced in domain/DB, not solely HTTP rules.
- [ ] End-user and M2M actors are distinguished; never use `getName()` as a global identity across all profiles.
- [ ] Custom AS/multi-issuer integrations never introspect tokens across all ASs on a whim.

### Infrastructure and data

- [ ] Gateway strips/verifies Host forwarded headers and canonical tenant routes.
- [ ] Vanity domain mappings/tenant renames have lifecycles and no unsafe reuse.
- [ ] Cache keys/contexts partition by AS/RS/tenant/audience/policy; no raw tokens.
- [ ] Positive cache TTL ≤ `exp` and meets revoke/suspend SLAs.
- [ ] Invalidation events carry auth/revision/fencing to prevent stale-response reinsertion.
- [ ] Redis/multi-region replica lag is tested under revoke/suspend.
- [ ] Sender-bound mTLS/DPoP tokens verify proofs on the current request.
- [ ] Tenant states ACTIVE/SUSPENDED/OFFBOARDED are reflected at the RS.
- [ ] Long-running jobs/messaging have separate workload auth and tenant contexts.
- [ ] BFF stores tokens by session + tenant + audience, with CSRF on tenant switches.
- [ ] Never log tokens, RS secrets, or raw introspection/PII in metrics.

### Testing and operations

- [ ] Test T_A→A allows per ACL; T_A→B denies; T_B→A denies.
- [ ] Test shared audience + tenant binding and strict audience as two distinct contracts.
- [ ] Test users with identical sub across two issuers are not merged.
- [ ] Test missing/unknown/suspended/offboarded tenants.
- [ ] Test forged Host/path, encoding ambiguity, forwarded headers.
- [ ] Test AS HTTP errors, timeouts, inactive, wrong claims, and unknown.
- [ ] Test multi-tenant cache isolation, TTLs, and revocation/role changes.
- [ ] Test token exchange/workload tenant allowlists.
- [ ] Test database query tenant predicates and pagination/count leaks.
- [ ] Test Spring MockMvc mock auth separately from **raw Bearer → AS stub**.
- [ ] Test zero handler side effects and redaction across all negative cases.
- [ ] Track mismatch/unknown/revoke-lag metrics with low-cardinality labels.
- [ ] Maintain an incident runbook, deny-safe rollback, and security owner review.

## 47. 24 self-check questions

**1. What problem do per-tenant audiences solve?**

Binding a token to the exact resource containing the target tenant's data, reducing the ability to reuse tenant A's token at B.

**2. Must `aud` always equal `tenant_id`?**

No. Audience is typically a resource identifier (possibly a URI containing the tenant), while `tenant_id` is a tenant context claim/extension per AS profile.

**3. What does RFC 8707 specifically say for multi-tenancy?**

It highlights using a **sufficiently specific resource URI containing a tenant-identifying portion** so the AS can audience-restrict tokens and prevent cross-tenant resource reuse.

**4. Does a client requesting `resource=tenant-b` prove the client is permitted B?**

No. The AS must verify allowed resources, client/grants, and membership/consent/workload policies before issuing the token.

**5. Does a shared API audience `orders-api` automatically block A's token at B?**

No. You must have **trusted tenant binding** and domain ACLs; this is a different architecture from strict tenant audiences.

**6. Can a user belonging to A and B use T_A at B by default?**

Not in a strict per-tenant audience model. A token/resource authorization for B per AS profile is required.

**7. Does an `active:true` token mean access is allowed in every tenant?**

No. The RS still checks issuer/trust, audience, tenant claim, scope, membership, and object ACLs.

**8. Is `aud` mandatory in an RFC 7662 introspection response?**

No; it is OPTIONAL. If policy requires it, an explicit contract or equivalent binding proof is needed—never skip the check.

**9. If `aud` is absent while `tenant_id` matches, has strict audience been achieved?**

Not yet. That may be shared audience + tenant binding if accepted by contract; do not call it a strict tenant-bound audience.

**10. Does request path `/tenants/B` prove the user has permissions in B?**

No. It can only select the **expected profile**; token and domain policies must then verify permissions.

**11. Why not take the AS URL from a tenant header?**

Callers could control the endpoint and force the RS to send tokens/RS secrets to a malicious host (SSRF/credential leak).

**12. Does every tenant need a separate Authorization Server?**

No. A shared AS with separate resource/tenant policies or distinct ASs can be used; issuer and tenant are not 1:1 by default.

**13. Why not introspect an opaque token sequentially across every AS?**

It can leak Bearer tokens across trust domains, increase load, and cause issuer confusion. Select the AS via a trusted registry.

**14. Is `SCOPE_orders:read` enough to read Orders of every tenant?**

No. Scope is only operation-type permission; tenant/ACL checks are still required.

**15. Is a tenant admin in A an admin in B?**

No. Roles/memberships must be bound to tenant context, never global unless explicitly granted by AS/domain policy.

**16. How should introspection caches be partitioned?**

By all contexts that change the outcome: AS/trust, RS identity, audience, tenant, policy revision, and HMAC token fingerprint.

**17. Why can caching active tokens delay revocation?**

An `active:true` entry within TTL can be reused after revocation; short TTLs/invalidation and enforcement SLOs are needed.

**18. Does an AS timeout mean the token is inactive?**

No. The state is unknown. Without an unexpired verified cache, fail closed.

**19. When a tenant is suspended, is revoking access tokens alone sufficient?**

Not necessarily. Refresh grants, sessions, jobs, memberships/caches, routing, and AS replicas remain; the RS must enforce tenant state per policy.

**20. Do mTLS/DPoP sender proofs replace audience checks?**

No. Proofs verify caller possession of a key/cert, not which resources/tenants/actions are permitted.

**21. Does `AuthenticationManagerResolver` selecting manager B mean the user is logged into B?**

No. The resolver selects the **verification mechanism**; manager B must introspect and check audience/tenant/issuer before creating authentication.

**22. Why not use `MockMvc.opaqueToken()` to prove per-tenant audience validation?**

It builds a mock Authentication, bypassing the network introspector; raw Bearer + strict wrapper/AS stub integration tests are needed.

**23. What security bugs can renaming a tenant slug cause?**

Old token/alias caches may point to a new tenant, URL/registry mappings may break, or old identifiers may be reused. Canonical IDs and clear migrations are required.

**24. What are the final conditions to return Order 42?**

The token is verified for the **right AS/resource/tenant**, holds the operation scope, the caller has tenant membership and object ACL on Order 42; sender proof if constrained, and state/time/cache are valid.

## Takeaways

**Per-tenant audiences bind where an access token may be used to a specific tenant's resource**. In a strict architecture, a token with tenant A's audience **must not** be used at tenant B even on the same API, same scope, and same user. RFC 8707 recommends a specific resource URI containing a tenant identifier when cross-tenant access must be blocked. In a shared-audience architecture, **trusted tenant binding + ACLs** are mandatory, recognizing that this is a distinct contract.

Opaque tokens are verified by the Resource Server via **RFC 7662 introspection** or an unexpired verified cache. `active:true`, `SCOPE_orders:read`, `tenant_id`, and `aud` serve **different roles** and must all be verified together under the trust contract; issuer and tenant are not synonymous. Spring Security can use a strict `OpaqueTokenIntrospector` and `AuthenticationManagerResolver` with an allowlisted registry, never connecting to an AS from arbitrary input. **Any missing proof, AS outage, wrong-tenant token, or malformed schema must never produce an authorized principal.**

**Valid audience does not replace domain authorization.** Tenant suspension, user roles, object ownership, token exchange, BFF tenant switching, multi-region revocation, cache partitioning, and sender-constrained tokens still require enforcement. A secure system must test cross-tenant replay, Host/path spoofing, AS trust, cache key context, and ACLs via **raw Bearer integration tests**, not solely happy paths or mock principals.

### Official references

- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, audience mapping, and section 3 on multi-tenant resource identifiers.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, optional `aud`/`iss`, response context, and cache security.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token audience restriction and misuse prevention.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, client registration, scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer protection/challenge.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated resources and actor policy.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).
- [Spring Security — OAuth 2.0 Resource Server Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): tenant resolving and `AuthenticationManagerResolver`.
- [Spring Security — OAuth 2.0 Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, `OpaqueTokenIntrospector`, and principal.
- [Spring Security — HTTP Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): route/matcher authorization.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` and limits of mock authentication.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and domain permissions.

**Implementation note:** Verify against actual Spring Security–Boot–Servlet APIs/bean lifecycles; `TenantSecuritySettings`, `TrustedTenantManagerRegistry`, `TenantSecurityProfile`, domain methods, and certain test helpers are marked application-specific interfaces/pseudocode rather than complete production-ready code. Supplement with explicit issuer/exp validation, TLS+AS credentials, proxy route normalization, cache invalidation, sender proofs, and integration tests before deployment. This is a **STEP 4** knowledge Markdown lesson, not yet a **STEP 6 specialized Content QA** pass.
