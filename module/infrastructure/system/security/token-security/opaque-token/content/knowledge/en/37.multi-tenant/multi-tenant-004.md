# Per-Tenant Introspection

## Learning Objectives

The lesson **“Per-Tenant Introspection”** in the **“Multi-Tenancy”** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module explains how a Resource Server (RS) verifies **opaque access tokens** in systems serving multiple organizations/customers (tenants). After this lesson, you will be able to:

- Distinguish **tenant, issuer, Authorization Server, OAuth Client, Resource Server, audience, scope, subject**, and **introspection caller**.
- Diagram the **RFC 7662 Token Introspection** verification flow for a multi-tenant API.
- Choose between a **shared AS** and **per-tenant AS/realms**, along with their trust, operational, and metadata constraints.
- Distinguish a **tenant routing hint** in host/path from **AS-verified tenant identity**, preventing cross-tenant access.
- Select introspection endpoints/caller credentials via a **trusted registry**, without opening SSRF or probing tokens across all ASs.
- Verify **active, tenant binding, issuer, audience, scope, expiry, token type, sender proof, membership, and data permissions**.
- Integrate **Spring Security OpaqueTokenIntrospector** and **AuthenticationManagerResolver** for multiple tenants.
- Design caching, revocation, offboarding, resilience, and logging **isolated by tenant context**.
- Build a test matrix, incident handling workflow, and onboarding checklist for adding a new tenant.

> **Assumptions:** `orders-api` serves `tenant-a` and `tenant-b`; Clients present Bearer opaque access tokens issued by an Authorization Server. All hosts/tokens/issuers/subjects/tenants in the lesson are synthetic examples. Fields `tenant_id`/`tenant_ids` in introspection JSON are **extensions under an AS–RS contract**, not mandatory RFC 7662 fields. Spring Security code illustrates the Servlet stack and must be verified against the API of the version in use.

## 1. Why does multi-tenancy make token introspection harder?

A single-tenant RS asks the AS: “Is this token active and authorized to call my API?”. A multi-tenant RS must also ask:

1. Which **issuer/AS trust domain** does the token belong to?
2. Which **tenant** is the request routed to?
3. Does the AS confirm the token is bound to that tenant?
4. Does the token have the right **audience/resource** and **scope** for the endpoint?
5. Does the subject/Client currently still hold permissions in that tenant?
6. Which tenant does the object/row being read actually belong to?
7. Is the verification data still fresh after caching, revocation, and membership changes?

### 1.1. Identifiers not to confuse

| Concept | Example | Meaning |
|---|---|---|
| Tenant | `tenant-a` | Organizational/data boundary the request wants to access. |
| Issuer | `https://auth.example.test` | Token-issuing source trusted by the RS. |
| RS/Audience | `orders-api` | Protected resource and token target. |
| OAuth Client | `shopping-web` | Client that requested the token. |
| Subject | `user-42` | Principal under the grant. |
| Scope | `orders:read` | Granted action permissions. |
| Introspection caller | `orders-rs` | RS identity when authenticating to the AS. |
| Object tenant | `orders.tenant_id` | Tenant of the record at the data layer. |

**Tenant ID is not implicitly the audience.** An orders-api sharing audience `orders-api` across multiple tenants may require an additional `tenant_id` claim. Some architectures issue separate per-tenant audiences, but that is an AS–RS decision, not a mandatory OAuth rule.

### 1.2. An active token can still have the wrong tenant

AS response:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "exp": 1893492600
}
~~~

Request:

~~~http
GET /t/tenant-b/api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_TOKEN_TENANT_A>
~~~

If the RS only checks `active:true` and `SCOPE_orders:read`, a tenant-a token can be used to read tenant-b. **You must match the requested tenant, the AS-verified tenant, and the object's tenant.**

### 1.3. Security invariant

~~~text
allow(request) =
    trustedIntrospectionEvidence
    AND activeExactlyTrue
    AND trustedIssuerAndCaller
    AND audienceMatchesResourceServer
    AND verifiedTokenTenantAllowsRequestedTenant
    AND requiredRouteScopeGranted
    AND tokenTimeAndTypePolicySatisfied
    AND senderProofSatisfiedIfRequired
    AND currentTenantMembershipAllowsAction
    AND objectTenantAndDomainAuthorizationAllow
~~~

One failing condition must lead to denial. Right tenant does not replace audience; right audience does not replace record permissions.

## 2. AS/tenant models

### 2.1. Model A: one shared AS

~~~mermaid
flowchart LR
    A["Client của tenant-a"] --> RS["orders-api đa tenant"]
    B["Client của tenant-b"] --> RS
    RS -->|"RFC 7662 introspection"| AS["Shared Authorization Server"]
    AS --> State[("Tenant-scoped token state")]
    RS --> DB[("Orders được phân vùng theo tenant")]
~~~

The AS manages tokens/grants for multiple tenants under a shared issuer or deployment. When the RS receives metadata, **tenant binding must be verified**: e.g., `tenant_id` in the AS response, or an equivalent trusted tenant-binding mechanism.

Pros: fewer endpoints and shared infrastructure. Risks: token store/claim scoping, cross-tenant cache mixing, and AS outages having broad impact.

### 2.2. Model B: separate AS or realm per tenant

~~~mermaid
flowchart LR
    A["Request tenant-a"] --> RS["orders-api"]
    B["Request tenant-b"] --> RS
    RS -->|"Registry: tenant-a"| ASA["AS realm A"]
    RS -->|"Registry: tenant-b"| ASB["AS realm B"]
    ASA --> DA[("Token store A")]
    ASB --> DB[("Token store B")]
~~~

Each tenant can have its own issuer, endpoint, caller credential, scope catalog, and token state. **An opaque token does not tell the RS which AS it belongs to**: the RS must pick the endpoint from a **controlled routing context** and trusted registry, never probing/decoding the token string.

Pros: isolates trust/credentials and outages per tenant. Risks: misconfigured registry, cross-issuer probing, SSRF, tenant-specific credential drift, and too many AS connections.

### 2.3. Model C: hybrid / tenant groups

Some tenants use a shared AS, while enterprise tenants use dedicated issuers:

~~~text
tenant-a -> issuer=shared-prod -> https://auth.example.test/oauth2/introspect
tenant-b -> issuer=shared-prod -> https://auth.example.test/oauth2/introspect
tenant-c -> issuer=enterprise-c -> https://login.enterprise-c.example.test/oauth2/introspect
~~~

A tenant registry must store issuer identity, trusted URI, RS caller registration, expected audience, tenant binding contract, cache namespace, policy version, and owner.

### 2.4. Comparison

| Criterion | Shared AS | Separate AS/realm | Hybrid |
|---|---|---|---|
| Endpoint | Usually shared | Per tenant | Per tenant group |
| Issuer | Can be shared | Usually separate | Multiple issuers |
| Tenant binding | Mandatory in RS policy via claim or equivalent trusted source | Must check route-to-AS and tenant permissions | Per contract |
| Caller credential | One RS caller or split per tenant | Usually per realm | Per registry |
| Caching | Separate tenant/caller/issuer | Separate realm/caller | Separate full context |
| Outage blast radius | Many tenants | Can be isolated | Per group |
| Challenges | AS scoping and tenant claims | Routing and credential/issuer confusion | Combines both risk groups |

No model replaces **domain authorization** or database tenant isolation.

## 3. Multi-tenant request processing flow

Example:

~~~http
GET /t/tenant-a/api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_TOKEN_A>
~~~

Safe workflow:

1. **Trusted ingress** parses the configured route host/path, establishing `routeTenant=tenant-a` as a **routing hint**, not yet identity proof.
2. RS looks up the trusted registry to select issuer/introspection URI/caller credentials/expected tenant policy.
3. Bearer filter extracts the opaque token from `Authorization: Bearer ...`; does not infer tenant from the token string.
4. RS calls the AS per RFC 7662 over TLS, authenticating the RS caller.
5. AS returns `active` and metadata; RS checks schema/issuer/audience/tenant/temporal claims.
6. RS checks scopes, **current membership**, tenant role, and action permissions.
7. Data layer reads/modifies only objects belonging to the verified tenant.
8. If any condition fails, the request is denied.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as Trusted Gateway
    participant RS as orders-api
    participant R as Tenant Registry
    participant AS as Authorization Server
    participant DB as Orders Database

    C->>G: GET /t/tenant-a/orders/123 + Bearer token
    G->>G: Normalize route, strip untrusted identity headers
    G->>RS: Request + trusted tenant routing context
    RS->>R: Resolve tenant-a
    R-->>RS: Trusted issuer, URI, caller credential policy
    RS->>AS: POST introspection(token) as registered RS caller
    AS-->>RS: active=true tenant_id=tenant-a aud=orders-api
    RS->>RS: Verify tenant binding, audience, expiry, scope
    RS->>RS: Verify current membership and domain role
    RS->>DB: Query order 123 constrained to tenant-a
    DB-->>RS: Authorized object or no match
    RS-->>C: Response
~~~

### 3.1. Tenant route is an input, not a permission by itself

~~~text
requestedTenant (validated route): tenant-b
tokenTenant (verified AS metadata): tenant-a
decision: DENY
~~~

Never rewrite the route to tenant-a “to make it match” or take a tenant name from a Client-sent query/body and treat it as AS-certified.

### 3.2. APIs may require permissions on both membership and object

Even when `tenant_id=tenant-a`, the user may have been removed from tenant-a after the token was issued. Object order 123 may belong to tenant-b or another owner. Do not stop at comparing two tenant ID strings; current membership/role/object policies are required.

## 4. Introspection responses and tenant extensions

### 4.1. HTTP request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The RS caller credential is **different from** the Bearer access token sent by the Client to the API. Basic auth on the RS→AS hop can be valid per AS registration even though the Client→RS API only accepts Bearer. Never put raw tokens in query URLs, and never log form bodies or caller Basic headers.

### 4.2. Contract-extended JSON

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shopping-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer",
  "tenant_id": "tenant-a"
}
~~~

| Field | Role | What to verify |
|---|---|---|
| `active` | **Mandatory** Boolean per RFC 7662. | Trust only exact `true`; false is inactive; wrong type is malformed. |
| `scope` | Standard scope string, optional. | Check exact route authority. |
| `aud` | Standard audience, optional. | Exact match per AS–RS contract. |
| `iss` | Standard issuer, optional. | If required by AS profile, verify against trusted issuer. |
| `exp`/`nbf` | Standard timestamps, optional. | Reject outside validity window; caching bounded by exp. |
| `sub`/`client_id` | Subject/Client, optional. | Used in membership/role/domain policy. |
| `token_type` | Token type, optional. | Do not accept refresh tokens in place of access tokens. |
| **`tenant_id`** | **Custom extension.** | Tenant the token is bound to; compare against requested tenant. |
| **`tenant_ids`** | **Custom extension.** | List of permitted tenants if defined by the AS profile. |

**RFC 7662 does not require returning `tenant_id`, `tenant_ids`, or even `aud`.** When the RS needs tenant/audience binding and metadata does not supply it, there must be a contract providing another trustworthy proof or **deny**; never trust a Client's `X-Tenant-ID`.

### 4.3. Single-tenant vs multi-membership tokens

Two different design approaches:

~~~json
{"tenant_id": "tenant-a"}
~~~

~~~json
{"tenant_ids": ["tenant-a", "tenant-b"]}
~~~

If allowing one token across multiple tenants, verify **the request's active tenant is within the AS-confirmed set**, along with scopes, current membership, and resource object. Never interpret `tenant_ids` as highest privilege or auto-grant `ROLE_ADMIN` in every tenant.

### 4.4. Malformed schema is not inactive

~~~json
{"active": "true", "tenant_id": "tenant-a"}
~~~

`active` is a String rather than a proper RFC 7662 Boolean. Classify as **invalid introspection response/unverifiable**; do not coerce strings to grant access. Wrong-typed `tenant_id`, missing required policy fields, or unexpected objects must also **never** grant access.

### 4.5. Privacy of inactive responses

An AS may return:

~~~json
{"active": false}
~~~

for non-existent, expired, revoked tokens, or when the caller lacks permission to inspect them. Do not turn the introspection API into an oracle to determine which tenant a token belongs to by probing multiple ASs/tenants.


## 5. Tenant route sources: controlling inputs before checking permissions

A tenant can appear in a subdomain, path, header, session, or token metadata. **Not every source has the same trust level.**

| Source | Example | Security value |
|---|---|---|
| Client-selected path | `/t/tenant-a/orders` | **Routing hint**; user can change the tenant ID. |
| Subdomain | `tenant-a.api.example.test` | Hint; must control Host/forwarded headers/tenant domain registry. |
| Client-provided header | `X-Tenant-ID: tenant-a` | Untrustworthy for authorization. |
| Trusted gateway context | Protected request attribute or signed internal assertion | Can be used to **select configuration** if ingress protects origin and integrity. |
| AS introspection claim | `tenant_id=tenant-a` | **Verified tenant binding** when AS response/issuer/active/schema are trusted. |
| Application membership service | User-42 is editor at tenant-a | Current permissions; must bind subject/role/tenant. |
| Database row | `orders.tenant_id=tenant-a` | Object belongs to tenant-a; does not prove user access. |

### 5.1. Host/forwarded headers are not self-authenticating

A request may contain:

~~~http
Host: tenant-b.api.example.test
X-Forwarded-Host: tenant-a.api.example.test
X-Tenant-ID: tenant-a
Authorization: Bearer <OPAQUE_TOKEN_B>
~~~

If the RS trusts an `X-Forwarded-Host` sent by an Internet Client, it could route to the wrong AS/tenant. Ingress should:

1. Strip untrusted forwarded/identity headers and reconstruct them inside the trusted proxy.
2. Use an **allowlist of tenant domains** and canonical mappings.
3. Reject unknown hosts, ambiguous paths, and duplicate/conflicting headers.
4. Protect the gateway→backend path with network isolation/mTLS or signed assertions.
5. Block direct backend calls bypassing trusted ingress.
6. Verify both route hint and token tenant binding; never treat a route hint as permission.

### 5.2. Tenant IDs in URLs can change legitimately

A user with memberships in two tenants may want to switch context from tenant-a to tenant-b. Valid designs may require a **separate access token for tenant-b**, or a token carrying an AS-issued tenant list per policy.

Even with the same `sub=user-42`, **do not allow** accessing tenant-b with a token bound solely to tenant-a. To reselect a tenant, the Client needs an AS-contracted flow to obtain or exchange an appropriate token; never edit `tenant_id` in the request to bypass auth.

### 5.3. Tenant route parsers must be strict

Cases to test:

- `/t/tenant-a/..%2Ftenant-b/orders`, encoded slashes, double encoding, dot segments.
- Host outside registry, homoglyph/IDN hostnames, ports, and trailing dots.
- Two conflicting tenant headers across gateway and backend.
- An unprovisioned or offboarded tenant ID.
- Domain alias pointing to the wrong tenant.
- Proxy rewrites making route identifiers differ between components.

**Never build an introspection URL by concatenating raw path segments**; use only a canonical tenant key looked up in a controlled registry.

### 5.4. Do not infer tenant from opaque token shape

An opaque handle can be a random string. Never decode a prefix/base64 segment and trust it as the tenant. If the AS intentionally uses a prefix as a routing hint, that is a **custom protocol that must be designed against spoofing**; tenant identity/authorization still must be confirmed via introspection.

## 6. Selecting the AS per tenant using a trusted registry

### 6.1. Illustrative configuration

~~~yaml
tenants:
  tenant-a:
    issuer-id: shared-production
    introspection-uri: https://auth.example.test/oauth2/introspect
    introspection-caller-id: orders-rs
    expected-audience: orders-api
    tenant-claim: tenant_id
  tenant-c:
    issuer-id: enterprise-c-production
    introspection-uri: https://login.enterprise-c.example.test/oauth2/introspect
    introspection-caller-id: orders-rs-enterprise-c
    expected-audience: orders-api
    tenant-claim: tenant_id
~~~

This is a **registry model**, not configuration automatically understood by Spring Boot. Caller secrets/mTLS keys should be referenced via a secret manager, not pasted into YAML. Only authorized provisioning workflows may modify the registry.

### 6.2. Registry constraints

Each entry should include:

- Canonical tenant ID, status `ACTIVE/SUSPENDED/OFFBOARDED`.
- Trusted issuer identifier and introspection endpoint.
- RS caller authentication method/credential reference.
- Expected RS audience, tenant binding claim profile, scope policy.
- TLS trust anchors/egress, redirect policy, and timeouts.
- Cache namespace, TTL, revocation SLO, policy version.
- Secret rotation owner and incident escalation.
- Configuration for tenant-specific issuer mapping or shared AS strategy.

At startup/config refresh, validate HTTPS scheme, host allowlist, issuer consistency, absence of userinfo/query secrets, and no cross-host redirects that could forward raw tokens.

### 6.3. RFC 8414 metadata discovery

An AS can publish `introspection_endpoint` and `introspection_endpoint_auth_methods_supported` via OAuth 2.0 Authorization Server Metadata (RFC 8414). Metadata discovery is useful, but must start from a **pre-approved issuer**.

Never accept `X-Issuer` from a request and fetch that metadata URL. Do not assume the issuer root is the introspection endpoint; paths can differ and each realm has its own discovery URL.

### 6.4. Preventing SSRF and credential exfiltration

Wrong:

~~~java
// ANTIPATTERN: attacker có thể khiến RS gửi raw token và caller secret ra host lạ.
String uri = request.getHeader("X-Introspection-URL");
restClient.post().uri(uri).body(form).retrieve();
~~~

Right in principle:

~~~text
tenantRoute = verifiedRouteContext(request)
config = tenantRegistry.requireActive(tenantRoute) // allowlisted only
uri = config.trustedIntrospectionUri
credential = secretManager.resolve(config.callerSecretReference)
POST token as application/x-www-form-urlencoded over validated TLS
~~~

Never construct URIs from Client-specified strings, disable hostname verification, or send tokens/caller credentials to unapproved fallback URLs.

### 6.5. Do not scan all issuers looking for a token

Wrong approach:

~~~text
for each tenant in tenantRegistry:
    response = introspectAt(tenant.introspectionEndpoint, rawToken)
    if response.active:
        accept tenant
~~~

Problems: leaks Bearer tokens to multiple ASs, creates a probing oracle, fanout latency, denial of service, and cross-issuer confusion. **Select the AS first from the trusted route/tenant contract and verify the token there.** If no sufficiently trusted routing exists, fail closed or require a proper flow/route.

### 6.6. Handling suspended or offboarded tenants

A `SUSPENDED` or `OFFBOARDED` tenant in the registry must not keep using an old cached AS configuration indefinitely. Even if the AS still returns `active:true` for an unexpired token, the RS must apply the **tenant lifecycle policy**: deny privileged operations, data access, or all requests depending on the offboarding policy.

Do not use positive token caches to bypass closed tenant status.

## 7. Per-tenant introspection caller authentication

### 7.1. Two hops have two credentials

~~~text
Client -> orders-api:
    Authorization: Bearer <OPAQUE_TOKEN_A>

orders-api -> AS:
    Authorization: Basic <RS_INTROSPECTION_CALLER_SECRET>
    Form field: token=<OPAQUE_TOKEN_A>
~~~

The Client access token is **different from** the RS introspection credential. Outbound HTTP Basic RS→AS can be valid per AS registration even if the inbound business API only accepts Bearer.

### 7.2. Shared caller vs per-tenant caller

| Option | Pros | Risks/conditions |
|---|---|---|
| One `orders-rs` caller for shared AS | Fewer credentials, simpler operations. | AS must enforce metadata tenant isolation; large credential blast radius. |
| Separate caller per tenant | Separates introspection rights; independent rotate/revoke. | More registrations/secrets; requires strong registry and lifecycle. |
| Caller per tenant group/realm | Balances isolation and operations. | Must control group boundaries and cache namespaces. |
| mTLS/private_key_jwt instead of Basic | Reduces certain shared-secret risks, depending on AS capabilities. | Managing keys/certs/issuer/audience assertions and rotation. |

**RFC 7662 requires endpoint protection and caller authorization**, but does not force all AS products to filter metadata identically by tenant/caller. Test and confirm your AS product's **specific contract**.

### 7.3. The AS can restrict metadata by caller

A tenant-b token queried by a caller restricted to tenant-a may cause the AS to return:

~~~json
{"active": false}
~~~

to avoid disclosing token status out of scope. In another deployment, the AS might return `active:true` with tenant-b metadata; **the RS must still deny the tenant-a request** if the token is not permitted there.

Never use an `active:false` response as an oracle to guess whether a token exists in another issuer/tenant.

### 7.4. Caller secret rotation does not revoke user tokens

When secret `orders-rs-tenant-a` expires, the AS may return HTTP 401 even though user tokens remain active. This is a **caller authentication failure**, not proof the token was revoked.

Right actions:

- Check caller registration, secret/certificate version, and AS region.
- Fail closed when no cached evidence remains within TTL.
- Do not turn all AS 401 errors into `invalid_token`, causing a Client refresh/login storm.
- Rotate secrets under change control, with canarying and auditing.

### 7.5. Common mistake: sharing credentials across trust domains

Do not use tenant-a's secret to call tenant-b's AS just because both endpoints support Basic auth. One leaked credential can compromise all tenants it is authorized for; apply least privilege and credential isolation whenever possible.

## 8. Tenant binding, audience, scope, and object permissions

### 8.1. Verification order

~~~text
1. Identify active tenant routing context from trusted route.
2. Resolve configured AS/issuer/client identity.
3. Introspect opaque token securely.
4. Require RFC7662 active exactly true.
5. Verify issuer/AS source, audience, token type and time policy.
6. Verify token's authorized tenant or tenant set.
7. Check exact scope for endpoint and user/client tenant role.
8. Check object tenant, owner and domain action policy.
9. Execute with tenant-scoped data context.
~~~

### 8.2. Audience and tenant binding are two independent conditions

Token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

At `/t/tenant-b/orders`: right audience, **wrong tenant** → deny.

Another token:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "tenant_id": "tenant-b",
  "scope": "orders:read"
}
~~~

At orders-api tenant-b: right tenant, **wrong audience** → deny.

### 8.3. Scope is an action, not permission across all data

`orders:read` does not let a user read orders across every tenant. You must verify:

- The user/Client still holds membership and the required role in the selected tenant.
- The object truly has `tenant_id` matching the verified tenant.
- The order owner/project/team ACL permits the action.
- Distinguish user-grants from client-credentials workloads; never grant user permissions to service principals automatically.

### 8.4. Temporal and binding fields

- `exp`, when returned by the AS, must be checked; cache TTL must not exceed exp.
- `nbf`, `iat`, if present, follow the AS contract and clock-skew policy.
- `token_type` must match what the API accepts; refresh tokens are not used to call APIs.
- Sender-constrained tokens under **DPoP RFC 9449** or **mTLS RFC 8705** still require proof verification, not just reading `cnf` from introspection.
- Never turn unsigned claims or unverified gateway headers into permissions.

### 8.5. When membership changes

User-42 is removed from tenant-a at 10:00:05 while their access token remains valid until 10:05:00. Relying solely on `tenant_id=tenant-a` inside the token allows the RS to keep permitting requests during that window.

Strategies:

1. AS revokes/invalidates grants on membership change; RS re-introspects after cache TTL.
2. RS queries a tenant membership/authorization service with separate caching and invalidation.
3. Short tenant-scoped token lifetimes for sensitive permissions.
4. Event-driven cache invalidation by tenant/subject/grant/policy version.
5. For admin/finance actions, require strict freshness or transaction-time authorization.

Define an **SLO from membership revocation to permission denial**; never equate an active token with valid current membership.


## 9. Spring Security: tenant-bound OpaqueTokenIntrospector

### 9.1. Two validation layers

Spring Security provides the **`OpaqueTokenIntrospector`** interface for Servlet Resource Servers. A standard implementation calls the RFC 7662 endpoint and returns **`OAuth2AuthenticatedPrincipal`** when verified by the AS. In a multi-tenant system, however, RS policy must also verify tenant binding, expected audience, and issuer.

A decorator after the introspection step enforces tenant policy:

~~~text
Bearer token
    -> framework OpaqueTokenIntrospector (RFC 7662, active)
    -> TenantBoundOpaqueTokenIntrospector
         * exact issuer (nếu AS contract yêu cầu)
         * exact expected audience
         * token tenant_id == trusted route tenant
    -> principal/authorities
    -> route scope + current membership + object policy
~~~

### 9.2. Java decorator verifying tenant, audience, and issuer

Example for an AS contract **requiring `iss`, `aud`, and custom `tenant_id`**, where the delegate has already verified token status. If the AS does not return `iss` per profile, an **explicitly designed alternative trusted endpoint binding** is required rather than arbitrarily dropping issuer validation.

~~~java
package example.orders.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedTenant;
    private final String expectedAudience;
    private final String expectedIssuer;

    public TenantBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedTenant,
            String expectedAudience,
            String expectedIssuer) {

        this.delegate = Objects.requireNonNull(delegate);
        this.expectedTenant = requireNonBlank(expectedTenant);
        this.expectedAudience = requireNonBlank(expectedAudience);
        this.expectedIssuer = requireNonBlank(expectedIssuer);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Delegate must securely validate RFC 7662 active state.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

        String tenant = requireString(principal, "tenant_id");
        String issuer = requireString(principal, "iss");

        if (!expectedTenant.equals(tenant)) {
            throw new BadOpaqueTokenException(
                    "Token not authorized for this tenant");
        }
        if (!expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException(
                    "Token issuer not trusted for this route");
        }
        if (!matchesAudience(principal.getAttribute("aud"))) {
            throw new BadOpaqueTokenException(
                    "Token audience not accepted");
        }

        // Additional route scope, current membership and object
        // authorization must still be enforced separately.
        return principal;
    }

    private boolean matchesAudience(Object aud) {
        if (aud instanceof String) {
            return expectedAudience.equals(aud);
        }
        if (aud instanceof Collection<?>) {
            Collection<?> values = (Collection<?>) aud;
            return !values.isEmpty()
                    && values.stream().allMatch(String.class::isInstance)
                    && values.contains(expectedAudience);
        }
        return false;
    }

    private static String requireString(
            OAuth2AuthenticatedPrincipal principal, String field) {
        Object raw = principal.getAttribute(field);
        if (!(raw instanceof String)
                || ((String) raw).isBlank()) {
            throw new BadOpaqueTokenException(
                    "Required token metadata is unavailable");
        }
        return (String) raw;
    }

    private static String requireNonBlank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant introspection configuration is incomplete");
        }
        return value;
    }
}
~~~

### 9.3. What this code guarantees and does not guarantee

**Guaranteed under the sample contract:**

- Token must pass the delegate before the decorator checks metadata.
- Tenant ID must be a non-empty String and **match exactly** the configured tenant.
- Issuer must match the configured trusted issuer.
- Audience must be an exact String or List/Collection containing only Strings per contract.
- If invalid, no authenticated principal is returned.
- Does not synthesize new roles/scopes.

**Not guaranteed automatically:**

- That the delegate HTTP client has proper timeouts/TLS/caller authentication and handles Boolean `active` strictly.
- That `exp`, `nbf`, and `token_type` comply with the AS profile.
- DPoP/mTLS sender proofs when tokens are constrained.
- Route scope and **current tenant membership**.
- Database tenant object isolation.
- Separating AS errors between inactive tokens and dependency outages.

This is an **educational example**, requiring testing against your actual Spring Security implementation and AS metadata. If the AS returns `tenant_ids` instead of `tenant_id`, write a separate policy validating collection schema and active tenant; never coerce a collection into a string.

### 9.4. Avoid decorators reading tenants from arbitrary ThreadLocals

`OpaqueTokenIntrospector.introspect(String token)` **does not accept HttpServletRequest** as a parameter. If a decorator reads a loosely managed `ThreadLocalTenantContext`, risks include:

- Context leaking to another request when a Servlet thread is reused.
- An async dispatch lacking context, causing code to fall back to a default tenant.
- Single-threaded tests missing cross-tenant leaks.
- Token caches being stored under the wrong tenant.

Bind expected tenant **immutably to the introspector/AuthenticationManager selected for the request** by a trusted resolver, or build a request-context mechanism with a tested, leak-proof lifecycle. Never use a mutable static global `currentTenant` per request.

## 10. AuthenticationManagerResolver selects manager by trusted tenant route

### 10.1. Why is a resolver needed?

When each tenant uses **different issuers/introspection URIs/caller credentials**, a Spring Security filter chain may need to choose an **AuthenticationManager per tenant**. `AuthenticationManagerResolver<HttpServletRequest>` is the abstraction that picks the manager per request (Servlet stack).

~~~mermaid
flowchart TD
    A["Bearer request"] --> B["Trusted route tenant selection"]
    B --> C{"Tenant key in approved registry?"}
    C -->|"Không"| X["Reject request (no auth manager)"]
    C -->|"Có"| D["Resolve preconfigured AuthenticationManager"]
    D --> E["Tenant-specific OpaqueTokenAuthenticationProvider"]
    E --> F["Trusted RFC 7662 introspector"]
    F --> G["TenantBoundOpaqueTokenIntrospector"]
    G --> H{"Issuer, tenant, audience, token policy valid?"}
    H -->|"Có"| I["Route scope + current membership + object rights"]
    H -->|"Không"| X
    I --> J["Allow or deny per authorization"]
~~~

### 10.2. Wiring idea via a pre-built registry

Java-like pseudocode (interfaces `TenantRouteResolver`, `TenantRegistry`, and `IntrospectionFactory` are **application-defined classes**, not built-in Spring APIs):

~~~java
// Pseudocode: build trusted tenant managers at startup/config refresh.
Map<String, AuthenticationManager> managers = new HashMap<>();

for (TenantSecurityConfig cfg : tenantRegistry.approvedActiveTenants()) {
    // Factory must use cfg.trustedUri and cfg.callerCredential,
    // never user-controlled raw URL, token prefix or arbitrary Host.
    OpaqueTokenIntrospector delegate =
            introspectionFactory.createTrustedDelegate(cfg);

    OpaqueTokenIntrospector bound =
            new TenantBoundOpaqueTokenIntrospector(
                delegate,
                cfg.tenantId(),
                cfg.expectedAudience(),
                cfg.expectedIssuer());

    OpaqueTokenAuthenticationProvider provider =
            new OpaqueTokenAuthenticationProvider(bound);

    managers.put(cfg.tenantId(), new ProviderManager(provider));
}

// TenantRouteResolver returns canonical tenant key from an ingress
// policy that validates host/path/proxy context. It is NOT a role proof.
AuthenticationManagerResolver<HttpServletRequest> tenantResolver =
        request -> {
            String routeTenant =
                    trustedRouteResolver.resolveTenantKey(request);
            AuthenticationManager manager = managers.get(routeTenant);
            if (manager == null) {
                throw new AuthenticationServiceException(
                        "Tenant route is not configured");
            }
            return manager;
        };
~~~

**Pseudocode because the config/factory/route resolver classes are application-specific.** Imports needed in real code include `AuthenticationManager`, `AuthenticationManagerResolver`, `ProviderManager`, `OpaqueTokenAuthenticationProvider`, `HttpServletRequest`, and collections. If the registry holds thousands of tenants, use a **bounded** lazy manager creation/eviction strategy rather than instantiating a new HTTP client per request or for arbitrary tenant IDs.

### 10.3. Wiring the resolver into SecurityFilterChain

**Position in the pipeline:** On the Spring Security Servlet stack, `BearerTokenAuthenticationFilter` uses a Bearer token resolver to extract the token from HTTP `Authorization` and asks `AuthenticationManagerResolver<HttpServletRequest>` to select the manager for the request. The tenant-specific manager invokes `OpaqueTokenAuthenticationProvider` and the tenant's introspector. Selecting the right manager is only **verification routing**; the token must still pass `tenant_id`, issuer, audience, scope, and object rights checks. Filter/provider names and DSL APIs must be verified against your Spring Security version.


~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain tenantApi(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> tenantResolver)
        throws Exception {

    http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .csrf(AbstractHttpConfigurer::disable) // API thuần Bearer, không cookie
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/t/*/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.authenticationManagerResolver(tenantResolver));

    return http.build();
}
~~~

This is a Spring Security **Servlet** example, not WebFlux configuration. API DSL/constructors must be verified by version. `csrf.disable()` is only suitable if the protected API **does not rely on browser-sent cookie/session credentials**. The example route only allows `orders:read`; write/cancel endpoints must have separate matchers and authorities rather than sharing the read scope.

### 10.4. The resolver only selects security config; it does not perform tenant authorization

Even after tenant-a's manager is selected, a token with `tenant_id=tenant-b` must still be rejected by the decorator. If the manager merely picks an endpoint by route without checking metadata, a shared AS could return active for a tenant-b token at tenant-a.

**Invariant:** Resolve tenant → choose allowed AS → introspect → compare **verified tenant binding** with selected tenant → check current rights.

### 10.5. Does a shared AS need multiple AuthenticationManagers?

Not necessarily. With one shared AS, you can use one delegate HTTP introspector and multiple tenant-bound wrappers/managers, or an architecture binding the request tenant to **trusted policy evaluation** post-introspection.

Either way, prove:

- Tenant is never taken from an untrusted header as role proof.
- No mutable static global tenant context is used.
- Cached results for tenants A and B never mix.
- Async/concurrent requests do not leak tenants.
- Tokens with the same subject but different tenants remain separated.

### 10.6. Multiple SecurityFilterChains

If the application has admin/cookie routes alongside Bearer APIs, test filter matcher ordering and fallbacks. A Bearer-only route must never accidentally fall through to an `httpBasic()` or session-enabled chain.

Gateway pre-authentication is another design: if the backend does not introspect itself, it must verify a trusted internal assertion, audience, expiry, and anti-spoofing—never trusting plain Client-sent `X-Tenant-ID`.

## 11. Multi-tenant scopes, roles, and domain authorization

### 11.1. Scopes can be identical across tenants

An AS may issue two tokens:

~~~text
Token A: tenant_id=tenant-a, scope=orders:read, aud=orders-api
Token B: tenant_id=tenant-b, scope=orders:read, aud=orders-api
~~~

That creates no cross-tenant access **provided** the RS always verifies tenant binding and object ownership. Scope `orders:read` only confirms action permission within the **permitted tenant context**.

### 11.2. Roles must be tenant-bound

A user may have:

~~~text
user-42 @ tenant-a -> ORDER_VIEWER
user-42 @ tenant-b -> NO_MEMBERSHIP
user-42 @ tenant-c -> ORDER_ADMIN
~~~

Do not take a user's highest role and apply it across all tenants. Domain authorization must look up by **subject/client + tenant + action + object** and policy version.

### 11.3. Tenant membership changes mid-token lifetime

A token was issued while the user had membership, and the user is later removed from the tenant. Ways to control freshness:

- AS revokes tokens/grants/sessions on membership changes.
- RS membership service uses separate TTL/context-scoped caches and invalidation.
- Policy version/tenant epoch bound to token/cache if supported by the AS.
- Short-lived tenant-scoped access tokens, especially for admin actions.
- Re-check permissions immediately at sensitive transactions.

**An active token is insufficient to prove current membership** if the AS does not update token status on membership changes.

### 11.4. Tenant-switch flows

A Client wants to move from tenant-a to tenant-b:

1. Confirm the user has tenant-b membership/entitlement per AS/app policy.
2. Request a tenant-b access token or use an AS-issued multi-tenant token per contract.
3. RS still compares requested tenant against the tenant claim/allowed tenant set.
4. Object queries must lock the tenant context strictly to tenant-b.
5. Audit switch events without including raw tokens.

Never switch tenants solely via hidden fields, unverified cookies/plain headers, or reading a new tenant from the URL and granting roles automatically.

## 12. Gateway and backend: tenant identity must be protected end-to-end

### 12.1. Model where each RS verifies tokens itself

~~~text
Client -> Gateway -> orders-api
                     |
                     +-> Tenant route policy
                     +-> Tenant-aware AS introspection
                     +-> Tenant membership/object authorization
~~~

Pros: backend holds its own token/binding proof. Risks: additional AS HTTP calls and managing multiple AS clients.

### 12.2. Model where the gateway verifies and forwards trusted context

~~~text
Client -> Gateway (validates token, tenant and audience)
             -> signed internal identity assertion / protected mTLS channel
             -> orders-api (validates assertion and object tenant)
~~~

If the backend trusts `X-User`/`X-Tenant` sent directly by a Client or exposes an unprotected direct-backend path, an attacker can spoof subject and tenant. Ingress must strip headers, sign/bind context to the backend audience, verify expiry/replay, and block bypass paths.

### 12.3. Service mesh mTLS does not replace user/tenant authorization

mTLS can authenticate workload `gateway` or `orders-service`, but **does not prove** user-42 belongs to tenant-a. Verified OAuth tenant evidence and domain policies are needed alongside workload identity.

### 12.4. Header ambiguity and proxy normalization

If proxies/backends handle duplicate Authorization, X-Tenant, or forwarded headers differently, one layer might choose tenant-a while another chooses tenant-b. Use **one canonical route contract**, reject duplicate/conflicting headers, and test real requests through the gateway/service mesh.


## 13. Multi-tenant introspection caching: a silent source of permission leaks

An RS can cache RFC 7662 metadata to reduce latency. In multi-tenancy, a flawed cache key or namespace can **use a verified tenant-a result to accept a tenant-b request**.

### 13.1. Distinguishing metadata cache and authorization cache

| Cache layer | What it stores | What must be separated |
|---|---|---|
| **Introspection positive cache** | AS-verified `active:true` token metadata. | Issuer, AS caller, resource/audience context, tenant, token, policy version. |
| **Introspection negative cache** | Valid `active:false` returned by AS. | Issuer, caller, tenant; short negative TTL per contract. |
| **Tenant membership cache** | Membership, roles, tenant status. | Subject/client, tenant, policy version, expiry, revoke/invalidation. |
| **Domain authorization cache** | Object/action permissions. | Subject, tenant, object ID, action, policy version. |
| **Business data cache** | Orders/payments/records. | Tenant ID, object ID, data classification, and permission model. |

An `active:true` cache **does not replace** current membership and object checks. Caching a denial due to wrong tenant must also not be stored as globally inactive if that token remains valid in another tenant.

### 13.2. Cache keys must include trust context

One model:

~~~text
namespace = {
    issuerId,
    resourceServerId,
    introspectionCallerId,
    requestedTenantId,
    tokenTypePolicy,
    validationPolicyVersion
}

key = HMAC_SHA256(secret, encodeUnambiguously(namespace, rawOpaqueToken))

value = {
    verifiedMetadata,
    verifiedAt,
    expiresAt,
    sourceIssuer,
    sourceCaller
}
~~~

Because the AS can return different metadata per caller, **never use a tenant-a caller's result as tenant-b caller metadata**. Even with a shared AS/caller, preserve tenant routing and policy namespaces to avoid mixed authorization.

Protect the HMAC secret; never let raw tokens appear in cache keys/logs/metrics. `encodeUnambiguously` must frame/length-prefix fields to avoid collisions from simple string concatenation.

### 13.3. Positive TTL must not exceed exp

\[
TTL_{effective}=\max(0,\min(TTL_{approved},\;exp-now))
\]

If the AS does not return `exp` (an optional field in RFC 7662), caching may only use a finite TTL approved under the AS/RS threat model.

Example:

~~~text
10:00:00  Introspection Token A: active=true, tenant_id=tenant-a.
10:00:00  RS cache 30 giây.
10:00:05  AS revoke Token A.
10:00:10  RS có thể còn dùng positive cache cho tenant-a.
10:00:30  Cache hết TTL; RS phải introspect lại hoặc fail closed.
~~~

That is **revocation lag**, not proof the token remains valid. AS replica lag and caches at other gateways/RSs can lengthen total detection time and must be measured end-to-end.

### 13.4. No indefinite stale-if-error when a tenant AS is down

If tenant-b's AS is unavailable, **do not** serve a stale active entry or tenant-a's cached metadata for tenant-b. On cache miss/expiration, fail closed.

Any out-of-TTL grace policy (if an organization has one) is an **explicitly approved, bounded, audited risk exception**, not default RFC 7662/Spring Security behavior. For PII, payments, and tenant admin, never extend permissions on timeouts.

### 13.5. Negative caches must share the same issuer/caller

The AS may return `active:false` because the tenant-a caller is not permitted to inspect a tenant-b token. Storing that as a **global raw-token** negative cache can cause false denials at tenant-b.

On the other hand, **HTTP 401 caller, 429/5xx, TLS/timeout are not `active:false`**; never cache them as inactive token state.

### 13.6. Tenant switching and cache poisoning

A multi-membership user switches from tenant-a to tenant-b. If the cache key is only `sub=user-42` or the access token without tenant/policy, the API could reuse tenant-a's `ADMIN` role in tenant-b.

Test: the same subject and same scope with two different tenant roles must produce **two authorization decisions**. Never use identity alone as the key for tenant permissions.

## 14. Revocation, membership changes, and tenant lifecycle

### 14.1. Four state layers that can change independently

1. **Token state at AS:** issued/expired/revoked/active.
2. **Tenant lifecycle:** active/suspended/offboarded.
3. **Membership/role:** which tenants and roles a user/client holds.
4. **Object ownership/ACL:** which tenant/owner owns an order and which actions are valid.

An active token does not mean the tenant is not suspended; a valid tenant-a token does not mean the user is still an approver in tenant-a.

### 14.2. Revocation events to define

| Event | Policy goal | Must invalidate/check |
|---|---|---|
| Access token revoked | Token no longer accepted by RS within SLO. | AS state, RS introspection caches. |
| User removed from tenant | No longer holds that tenant's permissions. | AS grant/session if linked, membership cache, domain policy. |
| Role downgraded ADMIN → VIEWER | Can no longer perform admin actions. | Role cache, policy version, token/grant if role is embedded. |
| Tenant suspended | Block requests per lifecycle policy. | Tenant registry/cache, business data access. |
| Tenant offboarded | Deny access and enforce contractual retention. | Token issuance, introspection caller rights, caches, keys, storage. |
| RS caller credential revoked | RS can no longer introspect with old credential. | Secret manager, caller registration, HA/rotation; **never infer user tokens are inactive**. |
| AS issuer migrates region | Maintain consistent trust and revocation policies. | Endpoint registry, token state replication, caller credentials. |

### 14.3. Revocation propagation SLO

~~~text
t0: Membership/revoke/tenant suspend được commit.
t1: AS và membership service đã cập nhật.
t2: RS/gateway caches được invalidated hoặc hết TTL.
t3: Mọi protected API thích hợp bắt đầu từ chối request.
~~~

Track **t3 − t0** for each sensitive action and tenant. Never claim instant revocation simply because the AS DB updated at t0.

### 14.4. Offboarding a tenant is not just deleting a registry row

A safe offboarding flow can include:

- Stop issuing new tokens for the tenant.
- Revoke/disable grants and active sessions per AS contract.
- Move the tenant registry to SUSPENDED/OFFBOARDED so every RS rejects per policy.
- Invalidate tenant-related introspection/membership/authorization caches.
- Rotate/revoke tenant-specific RS caller credentials if no longer needed.
- Block non-HTTP paths: jobs, events, websockets, and downstream access.
- Enforce data retention/export/deletion policies per contract.
- Audit all outstanding delegated tokens and token-exchange descendants.

Never “fall back” an offboarded tenant to a default tenant when the routing key no longer exists.

### 14.5. Users with multiple tenant memberships

Example:

~~~text
user-42 -> tenant-a: ORDER_VIEWER
user-42 -> tenant-b: ORDER_APPROVER
user-42 -> tenant-c: no membership
~~~

Multi-tenant tokens, if issued by the AS, must be checked per **requested tenant**, never mapping the subject's highest role across all tenants. Sensitive actions may require switching/consenting tokens or rechecking permissions.

## 15. When one tenant's AS goes down: never fail over to another tenant

### 15.1. Inactive differs from unverifiable

| Result | Meaning | Decision |
|---|---|---|
| HTTP 200, `active:true` valid schema | Token active per AS; must still verify tenant/audience/permissions. | Policy proceeds. |
| HTTP 200, `active:false` | AS confirms inactive for caller. | Reject, typically 401 invalid_token. |
| HTTP 401/403 caller | Wrong RS credentials/permissions with AS. | **Unverifiable**, fail closed. |
| HTTP 429/5xx | AS rate-limit/outage. | **Unverifiable**, bounded retry if appropriate. |
| Connect/read timeout, DNS, TLS | No trustworthy response. | **Unverifiable**, fail closed. |
| HTTP 200, missing/wrong-type `active` | Schema contract error. | Reject, dependency/contract error. |
| Token active, valid issuer, wrong tenant | Token **invalid for requested tenant**. | Deny cross-tenant access. |

### 15.2. Timeouts, retries, and circuit breakers

- Connect/read/pool-acquisition timeouts and overall deadlines must be **finite**.
- Retry only transient failures while within budget, with exponential backoff/jitter; never retry `active:false`.
- Circuit breakers count **technical failures**; never treat valid inactive tokens as AS downtime.
- Bulkheads/concurrency limits prevent one down tenant AS from occupying all Servlet threads.
- Isolate registries/HTTP connection pools per AS cluster/tenant group to contain blast radius.
- When a breaker is open and caches miss/expire, **never return a principal**.
- Limit half-open probes to avoid recovery stampedes.

### 15.3. Never use issuer B as a backup AS for issuer A

~~~text
tenant-a AS timeout
   -> thử raw Token A tại tenant-b AS   // NGUY HIỂM
   -> nếu có active:true thì accept
~~~

This is token exfiltration and trust-domain confusion. Failover may only happen across **trusted instances/regions sharing the same token authority/issuer semantics** with tested revocation consistency.

### 15.4. Failure isolation

If tenant-c's AS goes down, tenant-a and tenant-b **can keep operating** when using separate ASs/connection pools/breakers and unshared infrastructure failure points. With a shared AS, outages can affect all tenants; caches within TTL only cushion impact within verified limits.

Never promise “per-tenant isolation” when all tenants share one AS token DB and one global concurrency pool.

### 15.5. Resource Server HTTP responses

- Missing Bearer or inactive token → typically 401 Bearer challenge/invalid_token.
- Wrong issuer/audience/tenant binding → reject credential; typically 401 invalid_token per API contract, limiting detailed reason leaks.
- Active token with right context but missing scope → 403 insufficient_scope.
- Token has scope but lacks order/tenant permissions → 403/404 depending on domain/privacy policy.
- AS cannot verify and no unexpired cache → fail closed; **may** return 503 dependency unavailable with custom exception translation.

**503 is not automatically guaranteed by Spring Security** simply by throwing a custom RuntimeException. Test filter chains/exception handlers by version, and never include tokens, secret AS URIs, or caller credentials in responses.

## 16. Data-layer isolation: the final line of defense

Even when a tenant-a OAuth token is verified, a repository query can still be wrong:

~~~sql
-- ANTIPATTERN: không ràng buộc tenant
SELECT * FROM orders WHERE id = :orderId;
~~~

If `id` is not globally unique across tenants or an attacker guesses another tenant's ID, that query can return cross-tenant data.

### 16.1. Queries must always use verified tenant context

~~~sql
SELECT id, tenant_id, owner_id, total
FROM orders
WHERE tenant_id = :verifiedTenantId
  AND id = :orderId;
~~~

`:verifiedTenantId` must come from a context **verified via token + trusted route + membership**, never taken directly from Client queries/bodies to build DB context. On update/delete operations, keep the tenant predicate and enforce object/action authorization.

### 16.2. PostgreSQL Row-Level Security (RLS) as an additional line of defense

For example, if `orders.tenant_id` is TEXT:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation
ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
~~~

The application passes the verified tenant into a **transaction-local setting**:

~~~sql
BEGIN;

-- :verifiedTenantId là bound parameter từ authorization context,
-- không nối trực tiếp từ HTTP header.
SELECT set_config('app.tenant_id', :verifiedTenantId, true);

SELECT id, tenant_id, total
FROM orders
WHERE id = :orderId;

COMMIT;
~~~

**Practical notes:**

- Colon-prefixed parameters denote named parameters of the data access layer; bind them properly per framework when executing SQL.
- `set_config(..., true)` sets a **transaction-local** value, preventing tenant context leaks across reused pooled connections; proper transaction management is still required.
- The DB role must not be superuser or have `BYPASSRLS`; table owners also hold privileges unless `FORCE ROW LEVEL SECURITY` is set.
- RLS does not verify user membership on its own; the application must verify tenant and role before setting context.
- Every query, migration, background job, report/export, and cache must obey the isolation contract.
- When the setting is absent, NULL comparison in the policy above typically returns zero rows; test missing/empty contexts too.

RLS is **defense in depth**; never use it to skip audience, tenant binding, or domain authorization.

### 16.3. Preventing tenant bleed via async and pools

Dangerous cases:

- Storing tenant context in static/global variables per request.
- Using ThreadLocal without cleanup on all error/async paths.
- Using DB session settings that persist across requests on pooled connections.
- Caching business objects by `orderId` without tenant.
- Asynchronous job queries lacking verified tenant/job identity.
- Audit or search indexes returning documents from other tenants.

Test concurrent tenant-a/tenant-b requests, connection reuse, and exception/timeout paths to catch tenant bleed.


## 17. Multi-tenant service-to-service: an RS acting simultaneously as an OAuth Client

Suppose `orders-api` receives a request from user-42 in tenant-a. It needs to call `inventory-api` to check stock. Inbound, orders-api is a **Resource Server**; outbound, it is an **OAuth Client** of inventory-api.

### 17.1. Inbound tokens cannot automatically be used downstream

~~~text
Token O:
    aud=["orders-api"]
    tenant_id="tenant-a"
    scope="orders:read"
    sub="user-42"

inventory-api requires:
    aud=["inventory-api"]
    tenant_id="tenant-a"
    scope="inventory:read"
~~~

Do not forward Token O to inventory-api if audience excludes inventory-api. When a Client needs to call downstream, use an appropriate OAuth grant or AS-supported token exchange.

### 17.2. Per-tenant RFC 8693 Token Exchange

When the AS supports RFC 8693 and RFC 8707 resource indicators, an illustrative token exchange request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_SERVICE_OAUTH_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<OPAQUE_TOKEN_O>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.test%2Finventory&scope=inventory%3Aread
~~~

In a multi-tenant system, the AS must also enforce **tenant/actor/delegation policies**, never issuing a tenant-b inventory token when the inbound token is only authorized for tenant-a.

Possible AS response:

~~~json
{
  "access_token": "<OPAQUE_TOKEN_I>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "scope": "inventory:read",
  "expires_in": 180
}
~~~

This is an example; not all ASs support RFC 8693 or issue tenant bindings identically. Inventory-api must introspect Token I, verify `aud=inventory-api`, tenant-a, and specific inventory/object permissions.

### 17.3. Client Credentials vs on-behalf-of user

| Approach | Downstream principal | What must be controlled |
|---|---|---|
| Client Credentials | Workload/orders-service. | Which tenants the service account is allowed for; does not automatically hold user rights. |
| Token Exchange / delegated user | User subject and actor per AS contract. | User, actor, tenant, audience, and scope permissions separately. |
| Multi-audience token forwarding | Original token issued for both orders+inventory. | Larger blast radius/replay; protect tenant and audit. |

**Never use a broadly privileged service credential** that lets a tenant-a user make the service read tenant-b inventory. That is a **confused deputy** risk: upstream must verify user permissions, and downstream must verify tenant token + workload/actor + resource permissions.

### 17.4. Token exchange and revocation lineage

Revoking Token O does not necessarily automatically revoke exchanged Token I. Document AS policies regarding descendant tokens, grant/session linkage, time-to-live, and event invalidation. If a user is removed from tenant-a, still-active downstream tokens may require additional policy to terminate permissions within the SLO.

### 17.5. Multi-tenant async events

A business workflow may emit messages after an HTTP request. Never place raw Bearer tokens into message queues for workers to replay long-term. Instead, events carry a **verified tenant ID**, minimal actor/action context, correlation ID, and proper signed/internal workload provenance; consumers check separate permissions/scopes or use scoped service credentials by design.

If a job runs after user revocation or tenant offboarding, a **re-authorization at execution time** policy is needed for sensitive actions. Never assume context from an old request remains valid forever.

## 18. Case study A: shared AS, tenant-a token presented at tenant-b

### 18.1. Context

- Shared AS `https://auth.example.test` issues tokens for multiple tenants.
- `orders-api` is an RS sharing audience `orders-api`.
- User-42 only has orders:read in tenant-a.
- Public URL includes tenant ID: `/t/{tenant}/api/orders/{id}`.
- Extended introspection response includes `tenant_id`.

### 18.2. Vulnerability when checking only active/scope

~~~mermaid
sequenceDiagram
    autonumber
    participant Attacker as Client (token tenant-a)
    participant RS as orders-api
    participant AS as Shared AS
    participant DB as Orders DB

    Attacker->>RS: GET /t/tenant-b/orders/123 + Token A
    RS->>AS: Introspect Token A
    AS-->>RS: active=true, scope=orders:read, tenant_id=tenant-a
    Note over RS: Sai nếu chỉ kiểm tra active và scope
    RS->>DB: SELECT order 123 WITHOUT tenant predicate
    DB-->>RS: Order của tenant-b
    RS-->>Attacker: DATA LEAK (antipattern)
~~~

Broken at **two boundaries**: the RS skipped tenant binding and the repository omitted the tenant predicate. An attacker can change the URL even without compromising the AS.

### 18.3. Correct flow

~~~text
Route tenant: tenant-b
AS token metadata: tenant_id=tenant-a
Audience: orders-api
Scope: orders:read

=> Reject at tenant binding validation.
=> No Orders DB query.
=> No order existence/details in public error body.
~~~

If the token matches tenant-b, proceed to membership and object ownership. Never reveal whether order 123 exists in tenant-b via a public API message such as “tenant-a token cannot be used”.

### 18.4. Acceptance tests

| Test | Result |
|---|---|
| Token A → tenant-a route → authorized order A | May succeed if all policies pass. |
| Token A → tenant-b route | Rejected before business service. |
| Token A → tenant-a route → order B | Rejected by domain/data policy. |
| Token B → tenant-a route | Rejected. |
| Token A wrong audience despite tenant-a | Rejected. |
| Token A missing scope despite tenant-a | 403 insufficient_scope when authentication is valid. |
| Token A active=true with wrong-type tenant claim | Reject metadata/authorization. |

### 18.5. Lesson

**A shared issuer does not break tenant isolation if every RS enforces binding and data-level policies**, yet a single gap in cross-tenant checking can impact every shared tenant.

## 19. Case study B: per-tenant AS and endpoint routing bugs

### 19.1. Context

- Tenant-a uses `https://login-a.example.test`.
- Tenant-b uses `https://login-b.example.test`.
- RS has a `TrustedTenantRegistry` selecting endpoints by route.
- RS uses separate credentials `orders-rs-a` and `orders-rs-b`.
- Client attempts to send a tenant-a token to the tenant-b route.

### 19.2. Security analysis

~~~text
Incoming route: /t/tenant-b/api/orders/456
Resolved key: tenant-b (routing hint only)
Selected AS: login-b.example.test, from trusted registry
Selected caller: orders-rs-b
Opaque Token: token originally issued by AS A

Expected:
    AS B normally returns active=false for unknown Token A,
    or fails closed for any untrusted/malformed result.
    RS never tries AS A merely to make Token A pass at tenant-b.
~~~

Even if AS B happened to share a token handle colliding with A (vanishingly rare when random handles have sufficient entropy, though never rely on probability to skip policy), issuer+tenant/audience checks must still block cross-tenant confusion. Both globally unique tokens per AS policy and tenant-scoped lookups must be unambiguous.

### 19.3. SSRF from header-sourced endpoint

~~~http
GET /t/tenant-b/api/orders/456 HTTP/1.1
X-Introspection-URL: https://attacker.example.test/collect
Authorization: Bearer <OPAQUE_TOKEN_A>
~~~

If the RS uses that header to build the HTTP call, it could transmit the raw token and RS caller credential to the attacker. Always **ignore/reject arbitrary endpoint headers**, relying solely on the registry and TLS hostname verification.

### 19.4. Bug: looping through all ASs

A developer tries AS B, gets active:false, and automatically switches to AS A. If AS A returns active:true, the RS accepts the tenant-a token on the tenant-b route. This is a **cross-tenant bypass** and leaks the token to multiple ASs. Never use auto-discovery by token probing.

### 19.5. Realm unavailability

If tenant-b's AS is down, tenant-a can stay up if infrastructure, HTTP pools, and breakers are isolated. Tenant-b cache misses/expirations must fail closed; never switch to issuer A. When tenant-b's AS recovers, verify caller registration and token-state consistency.

### 19.6. Lesson

**Tenant-aware endpoint routing is critical authentication configuration**, not a mere HTTP optimization. Picking the right URI without checking tenant binding remains vulnerable; checking binding properly while sending tokens to arbitrary URIs also leaks credentials.


## 20. Testing strategy for tenant-aware introspection

A test checking only `active:true` against a shared AS does not prove tenant isolation. You must test end-to-end from **HTTP request → trusted route → AS selection → introspection → tenant policy → membership → object/database**.

### 20.1. Test layers and evidence

| Test layer | Must prove | Does not prove alone |
|---|---|---|
| **Tenant registry/unit** | Canonical tenant mapping, trusted URI, ACTIVE state, issuer/caller config. | Real TLS/HTTP. |
| **Route/ingress integration** | Path/host/forwarded header normalization, spoof resistance, direct backend denial. | Token metadata policy. |
| **Introspector unit** | Boolean active, exact-match tenant, audience/issuer, malformed claims. | HTTP request sent to right AS. |
| **AS stub + HTTP client integration** | RFC 7662 POST, Basic/mTLS caller, tenant URI, response schema/errors. | SQL object isolation. |
| **Spring Security filter integration** | Bearer extraction, AuthenticationManagerResolver picks right manager, deny/403. | Production gateway/mesh. |
| **Domain/RLS integration** | Row-level tenant isolation, current membership, and tenant-scoped writes. | AS caller/HTTP flows. |
| **Chaos/HA staging** | Tenant AS down, registry refresh, cache TTL, revocation, concurrent requests. | Does not replace security regression tests. |

### 20.2. AS stub with two tenants

~~~text
Shared-AS scenario:
  tokenA -> active=true, aud=orders-api,
            tenant_id=tenant-a, scope=orders:read, sub=user-42
  tokenB -> active=true, aud=orders-api,
            tenant_id=tenant-b, scope=orders:read, sub=user-42
  tokenX -> active=false

Per-AS scenario:
  AS-A accepts tokenA with caller orders-rs-a.
  AS-B accepts tokenB with caller orders-rs-b.
  AS-B must not authorize tokenA at tenant-b route.

Negative caller scenarios:
  wrong RS caller credential -> AS HTTP 401/403
  AS overloaded -> HTTP 429/503
  AS slow -> connect/read timeout
  malformed AS -> active="true" (invalid type)
~~~

Sharing the same subject across two tokens helps detect cache/role bugs keyed solely on `sub` without tenant.

### 20.3. MockMvc test with a real Bearer header

Structural example assuming Spring Boot tests have configured the AS stub, tenant registry, filter chain, and DAO:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TenantIsolationSecurityTest {

    @Autowired MockMvc mvc;

    @Test
    void tokenOfTenantACannotReadTenantB() throws Exception {
        // AS stub returns active=true, tenant_id=tenant-a.
        mvc.perform(get("/t/tenant-b/api/orders/123")
                .header("Authorization", "Bearer test-token-a"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    void missingBearerCannotReadProtectedRoute() throws Exception {
        mvc.perform(get("/t/tenant-a/api/orders/123"))
           .andExpect(status().isUnauthorized());
    }
}
~~~

**Limitation:** HTTP status 401 illustrates a policy treating a tenant mismatch as an invalid token in the route context. Systems may choose other denial statuses per privacy/error contracts; **the invariant is no authenticated cross-tenant access and no business service invocation**. Never hardcode real tokens in fixtures.

### 20.4. Why not use only the `opaqueToken()` test helper?

Spring Security Test helpers can inject a mock `Authentication` directly:

~~~java
mvc.perform(get("/t/tenant-a/api/orders/123")
        .with(opaqueToken().attributes(attrs ->
            attrs.put("tenant_id", "tenant-a"))));
~~~

This is useful for testing authorization logic **if** handlers use principal attributes, yet it can bypass:

- Bearer token extraction.
- Trusted tenant route/AuthenticationManagerResolver selection.
- RFC 7662 HTTP calls and AS caller credentials.
- TenantBoundIntrospector decorator.
- AS HTTP 401 caller vs inactive/error classification.
- Cache TTLs and revocation.

Supplement with end-to-end filter tests using `Authorization: Bearer test-token-a` and controlled AS stub responses.

### 20.5. Testing two tenants with colliding object IDs

Seed data intentionally:

~~~text
tenant-a: order_id=123, owner=user-42
tenant-b: order_id=123, owner=user-99
~~~

If the database uses composite tenant+order keys, this test readily exposes repository queries missing `tenant_id`. Assertions:

1. Tenant-a token on tenant-a route sees only tenant-a's order.
2. Tenant-a token on tenant-b route is blocked **before querying**.
3. Tenant-b token on tenant-b route cannot automatically view the order if owner/role forbids it.
4. Updates/deletes do not affect records with the same ID in another tenant.
5. RLS lacking tenant context returns zero rows without opening global access.
6. Reused pooled connections do not retain tenant-a settings into tenant-b.
7. Search/export/batch endpoints also enforce the tenant predicate.

### 20.6. Testing races and concurrency

Run two concurrent threads with the same subject in tenant-a and tenant-b. Confirm:

- Tenant route context does not leak across threads.
- AuthenticationManagerResolver does not select the wrong AS under concurrency.
- Cache keys occupy separate namespaces.
- DB transaction-local tenant settings are reset/committed/rolled back.
- Async tasks do not reuse stale request-bound identities.
- Registry config refreshes/tenant suspensions do not keep old manager access open indefinitely.

### 20.7. Testing tenant offboarding

~~~text
Given:
  Token tenant-a vẫn còn hạn và có cached active metadata.
When:
  Tenant-a chuyển trạng thái OFFBOARDED trong registry.
Then:
  Protected endpoints tenant-a bị từ chối theo lifecycle policy.
  Cache cũ không được dùng để bypass tenant status.
  Không fallback vào default tenant.
  Tenant-b vẫn hoạt động theo AS/tenant policy riêng.
~~~

### 20.8. Testing multi-membership

A user has `ORDER_VIEWER` in tenant-a but `ORDER_APPROVER` in tenant-b:

- Token/list claims issued by AS follow the right tenant ID schema.
- Tenant-a requests do not receive approve authority just because the user is an approver in tenant-b.
- When tenant-b membership is removed, role cache/invalidation applies.
- Tenant-a objects cannot be updated with tenant-b privileges.
- A tenant-a-only token cannot automatically access tenant-b if AS policy requires tenant-specific tokens.

## 21. Multi-tenant security testing matrix

All statuses/responses in the table are **target behaviors per application contract**, not assertions that Spring Security configures them completely out of the box. Test tokens and credentials must be synthetic.

| ID | Scenario | Secure outcome |
|---|---|---|
| **T01** | Active Token A, valid aud/scope, to tenant-a route. | Proceed to membership/object checks. |
| **T02** | Active Token A to tenant-b route. | Reject cross-tenant token. |
| **T03** | Active Token B to tenant-a route. | Reject cross-tenant token. |
| **T04** | Active Token A but aud=payments-api. | Reject wrong audience at orders-api. |
| **T05** | Active Token A scope=payments:read. | Do not grant orders:read. |
| **T06** | Token A scope=orders:read:any. | Do not substring-match orders:read. |
| **T07** | Active Token A but missing tenant_id. | Reject when required by contract. |
| **T08** | Token A tenant_id is a number. | Reject invalid tenant schema. |
| **T09** | Token A tenant_id="tenant-a-staging". | Do not prefix-match tenant-a. |
| **T10** | Token A active="true" String. | Do not coerce to Boolean true. |
| **T11** | Valid Token A active=false. | Token inactive; reject without retry. |
| **T12** | AS HTTP 200 but active missing. | Reject malformed AS response. |
| **T13** | AS HTTP 401 due to bad RS caller credential. | Fail closed; do not mark token revoked. |
| **T14** | AS HTTP 429/503. | Bounded retries; fail closed when lacking cache. |
| **T15** | AS timeout/TLS/hostname failure. | Fail closed; never disable TLS. |
| **T16** | AS returns HTML/login redirect. | Reject schema/endpoint; no principal created. |
| **T17** | Unknown tenant route ID. | Reject; do not auto-create AS manager. |
| **T18** | Tenant route is OFFBOARDED. | Deny per lifecycle; no default tenant. |
| **T19** | Client sends X-Tenant-ID conflicting with route. | Header never used as permission. |
| **T20** | Client sends X-Issuer pointing to another domain. | Do not switch trusted AS endpoint. |
| **T21** | Client sends X-Introspection-URL. | No SSRF or sending tokens/secrets to that host. |
| **T22** | Client spoofs X-Forwarded-Host. | Trusted proxy strips/validates; tenant unchanged. |
| **T23** | Host outside domain allowlist. | Reject/route deny. |
| **T24** | Encoded slashes/dot segments in tenant path. | Normalize/reject ambiguity; do not change tenant context. |
| **T25** | Multiple conflicting X-Tenant headers. | Reject ambiguity per ingress policy. |
| **T26** | Two Authorization headers. | Prevent parser confusion; reject ambiguity. |
| **T27** | Tenant-a AS down; code tries token at tenant-b AS. | Security test blocks cross-AS probing. |
| **T28** | Issuer A token sent to tenant-b route. | Reject even if active at AS A. |
| **T29** | Registry tenant-a mistakenly points to issuer B. | Registry validation/integration test FAILS; no access granted. |
| **T30** | AS RFC 8414 metadata discovery from Client URL. | No dynamic untrusted discovery. |
| **T31** | Plaintext HTTP introspection URI. | Reject config; never send Bearer/secrets. |
| **T32** | AS redirects to host outside allowlist. | Never forward credentials. |
| **T33** | Tenant-a caller secret used for tenant-b AS. | Caller auth fails closed; never silently shared. |
| **T34** | AS restricts introspection caller per tenant. | Never share metadata cache across callers. |
| **T35** | Positive cache keyed solely by raw token. | Test detects cross-tenant contamination. |
| **T36** | Cache key includes issuer but omits tenant/caller. | Test detects isolation contract violation. |
| **T37** | Cache TTL exceeds exp. | Reject token past exp. |
| **T38** | AS revokes token while RS cache is active. | Measure revoke SLO/invalidation. |
| **T39** | AS down, cache hit within TTL/exp. | May proceed with policy/tenant/object checks. |
| **T40** | AS down, cache expired. | Fail closed; no default stale-if-error. |
| **T41** | HTTP 401 caller cached as active:false. | Do not negative-cache dependency errors. |
| **T42** | Negative-cache active:false from caller A used at caller B. | Reject cross-caller cache reuse. |
| **T43** | User removed from tenant-a while token active. | Membership/revocation policy denies within SLO. |
| **T44** | User role ADMIN tenant-a, VIEWER tenant-b. | Never grant ADMIN in tenant-b. |
| **T45** | Tenant-a suspended, cached active token. | Tenant status policy still denies. |
| **T46** | Tenant-a token valid scope, object in tenant-b. | Domain/RLS deny. |
| **T47** | Duplicate object IDs across two tenants. | Composite tenant+object query; no leak. |
| **T48** | SQL SELECT missing tenant predicate. | RLS/authorization test catches leak. |
| **T49** | SQL UPDATE tenant-b under tenant-a context. | RLS WITH CHECK/domain deny. |
| **T50** | Transaction missing app.tenant_id. | No rows/deny per RLS policy. |
| **T51** | Pooled DB connection retains old tenant context. | Transaction-local isolation test catches it. |
| **T52** | Concurrent tenant-a/b requests with same subject. | No ThreadLocal/global tenant bleed. |
| **T53** | Async job uses stale tenant request context. | Explicit trusted job context + reauthorization. |
| **T54** | Business cache key uses only orderId. | Never serve another tenant's object. |
| **T55** | Search/export API omits tenant filter. | Regression test catches leak. |
| **T56** | DPoP-bound token missing proof. | Deny sender-bound profile. |
| **T57** | mTLS-bound token wrong certificate. | Deny certificate binding. |
| **T58** | Multi-membership token wrong-typed tenant_ids. | Reject schema; do not parse loosely. |
| **T59** | User switches tenant via unverified query parameter. | Never grant another tenant's privileges. |
| **T60** | Token exchange requests tenant-b from tenant-a Token A. | AS/RS denies beyond delegation policy. |
| **T61** | Tenant-a Client Credentials workload calls tenant-b. | Deny if workload lacks scope/tenant rights. |
| **T62** | Revoke root token while descendant token remains active. | Test AS lineage policy; do not assume auto-revoke. |
| **T63** | Gateway forwards Client-spoofed X-User admin. | Strip/re-sign trusted assertion; backend verifies. |
| **T64** | Backend called directly bypassing gateway. | No auth bypass. |
| **T65** | Spring resolver returns default manager for unknown tenant. | Reject fallback behavior. |
| **T66** | Custom introspector bean unused by filter chain. | Bearer integration test catches wrong-tenant acceptance. |
| **T67** | MockMvc opaqueToken() passes while AS URL is wrong. | AS stub HTTP test catches it. |
| **T68** | AS HTTP 401 caller returned as invalid_token to all Clients. | Contract test classifies dependency to avoid refresh storm. |
| **T69** | Logs contain raw opaque token or RS Basic secret. | Redaction/incident test. |
| **T70** | Tenant ID/User email as high-cardinality metric labels. | Telemetry minimization, privacy review. |
| **T71** | Shared-issuer AS returns tenant-b token metadata to tenant-a caller. | RS tenant binding still denies. |
| **T72** | Token lacks aud when app requires audience. | Deny or use approved equivalent trusted binding. |

### 21.1. Acceptance criteria must verify side effects

A good “401” test also asserts:

- The RS **never queries the object/service** on wrong tenant/audience tokens.
- The AS stub was called at the right URI with the right caller credential for the selected tenant.
- No raw tokens/credentials appear in logs/traces.
- No DB queries ran with a global or default tenant.
- Caches/memberships were not reused across tenants.
- Inactive tokens did not trip the circuit breaker as an AS outage.
- Tenant offboarding cannot be bypassed by old caches.

### 21.2. Realistic chaos testing

Simulate tenant-b's AS timing out while tenant-a is healthy:

~~~text
Given:
  tenant-a AS healthy, tenant-b AS unavailable.
  Tenant-b cache expired.
When:
  100 concurrent protected requests per tenant arrive.
Then:
  tenant-b requests fail closed within bounded deadlines.
  tenant-a remains available if infrastructure isolation permits.
  Breaker/bulkhead do not drain all Servlet threads.
  No fallback to tenant-a AS or cached identity.
~~~

Concurrency counts in the test are fixtures only; production thresholds depend on SLOs and load testing.


## 22. Incident runbook: when cross-tenant data leakage is suspected

### 22.1. Symptom triage

| Symptom | Possible cause | Priority investigation |
|---|---|---|
| Tenant-a token calling tenant-b route returns HTTP 200 | Missing tenant binding check, resolver fallback, or object query missing tenant. | Check security chain, principal, and DB queries. |
| Shared AS returns active:true for another tenant's token | AS does not filter by caller, or token is valid at its origin tenant. | The RS **must** check tenant binding; never push all blame to AS. |
| Tenant-b AS returns HTTP 401 after secret rotation | Wrong/expired RS caller credential or region config drift. | Verify secret version and AS registration; do not force user relogin. |
| Only one tenant hits HTTP 503 | Tenant-specific AS/realm/network/caller error. | Check tenant registry, DNS/TLS, AS readiness, breaker/pool. |
| Offboarded tenant still accessible | Stale tenant registry/cache or missing lifecycle check. | Check status/invalidation and revocation events. |
| Tenant-a role appears in tenant-b | Role cache keyed by subject without tenant. | Cache namespace/role mapping/thread context. |
| Wrong order read when object IDs collide | Query missing tenant predicate or RLS not active for role. | DAO/query/DB session setting/RLS. |
| Tenant-b request gets tenant-a data under high load | Mutable global tenant context/ThreadLocal leak. | Concurrency/async/connection pool tests. |
| RS calls unfamiliar AS host | Client-supplied URI, SSRF, registry compromise, or redirect. | Block outbound, assess credential leakage. |
| Token logged across multiple AS realms | AS probing fanout or debug HTTP clients. | Check outbound calls, tracing/collector access. |
| Removing user from tenant has no effect | Delayed token/membership/cache invalidation. | Measure propagation SLO and policy version. |
| API uses staging issuer in production | Wrong trust registry/deployment config. | Compare issuer allowlist, environment secrets, endpoints. |

### 22.2. 16-step investigation procedure

1. **Contain:** tenant, route, resource/object ID, timestamp, RS pod/AZ/region, recent deployment release.
2. **Protect data:** if cross-tenant access is indicated, throttle/block impacted routes per incident plan; never open permissions to “fix” it.
3. **Determine trusted route tenant:** how ingress normalizes path/host/forwarded headers, without relying solely on Client-supplied values.
4. **Determine registry mapping:** tenant → trusted issuer/AS URI/caller credential/expected audience/policy version.
5. **Inspect AS HTTP outcome:** `active:true`, `active:false`, caller 401/403, 429/5xx, timeout, schema error.
6. **Inspect verified token metadata:** tenant binding, audience, issuer, scope, exp/token type, subject/client.
7. **Never log raw tokens:** use authorized correlation IDs; never copy Bearer/Basic headers into tickets.
8. **Inspect Spring filter chain:** right `AuthenticationManagerResolver`/introspector bean, matcher order, no Basic/session bypass.
9. **Inspect tenant membership:** user/client role for the exact tenant at request time.
10. **Inspect object policy:** DB rows, tenant predicate, owner/ACL, action.
11. **Inspect DB/RLS:** app role, FORCE RLS, transaction-local context, pooled connections, and async jobs.
12. **Inspect caches:** namespaces, TTL/exp, tenant/issuer/caller keys, policy version, and invalidation.
13. **Inspect gateway/mesh:** spoofed identity headers, direct backend paths, token forwarding, and mTLS/signed assertions.
14. **If wrong AS URL suspected:** block token/secret egress to unknown hosts; assess exposure/rotate/revoke per incident policy.
15. **Canary tenant fixtures:** right/wrong tenant tokens, wrong aud, missing scope, inactive, and AS outage.
16. **Postmortem:** audit blast radius, fix code/policy/config, add regression tests, define SLO/owner.

### 22.3. When cross-tenant data access is detected

If Tenant A is proven to have read or modified Tenant B's data:

- Preserve restricted-access logs/audits; never copy PII into public channels.
- Clarify **read vs write vs export**, affected objects/tenants/users, and incident window.
- Determine whether the token was validly issued while **RS omitted tenant checks**, or the AS/registry mis-issued/misrouted it.
- Block the faulty privilege path, consider revoking impacted tokens/grants, and invalidate caches.
- Assess token leakage/replay across multiple tenants/RS audiences, coordinating with Security and data system owners.
- Check downstream jobs, search indexes, analytics exports, and backups if propagation is possible.
- Follow incident/breach notification policies and applicable regulations; never send unverified notifications on your own.
- Add tests reproducing the exact failure path before rolling out the fix.

### 22.4. When RS is suspected of sending tokens to an untrusted AS

This can constitute **credential exfiltration**:

1. Stop HTTP paths to unapproved URIs; lock down dynamic URLs/fanout.
2. Identify which tokens were sent, their audiences and tenants, and whether they remain active.
3. Determine if RS caller Basic/mTLS/private_key_jwt credentials were exposed.
4. Rotate/revoke caller credentials and impacted access tokens per incident policy.
5. Check proxies, HTTP client interceptors, traces, APM, collectors, queues, and backups.
6. Restore registry URI/issuer allowlists from controlled configuration.
7. Test redirects, TLS, caller auth, and cross-tenant denial on canary.
8. Audit who modified the registry, domain delegation, and egress policies.

### 22.5. Avoid dangerous “workarounds”

- Never disable tenant binding because the AS returned active:true.
- Never use bare `authenticated()` across all endpoints in place of tenant/scope/object checks.
- Never fall back unknown tenants to a privileged `tenant-default`.
- Never forward issuer A tokens to all issuers when AS A goes down.
- Never use positive caches past TTL/exp or belonging to another caller/tenant.
- Never disable TLS/hostname verification or switch AS calls to plaintext HTTP.
- Never set `app.tenant_id` from an unverified raw header.
- Never trust Client-sent `X-User`/`X-Tenant` passed through a gateway.
- Never log Bearer tokens, RS caller secrets, or full AS responses.
- Never make AS HTTP 401 caller errors look like a revoked user token.

## 23. Tenant-aware introspection design checklist

### 23.1. AS architecture and tenant registry

- [ ] Shared AS / separate realm / hybrid model decided and owner documented.
- [ ] Every tenant has a canonical ID, lifecycle state, and trusted issuer mapping.
- [ ] Resource Server audience and tenant-claim contract agreed upon with AS.
- [ ] Registry holds trusted introspection URIs, caller IDs, and secret references; no raw production secrets.
- [ ] Registry changes require authorization, validation, auditing, and rollback.
- [ ] Unrecognized/suspended/offboarded tenants never fall back to a default manager.
- [ ] Client-sent `X-Issuer`/`X-Introspection-URL` is never used to choose endpoints.
- [ ] HTTPS/TLS certificates, hostnames, and proxy redirects are controlled.
- [ ] RFC 8414 metadata, if used, is discovered from a trusted issuer, never an arbitrary URL.
- [ ] A raw opaque token is never probed across all AS realms.

### 23.2. Request routing and token verification

- [ ] Trusted ingress normalizes Host/path and forwarded headers against an allowlist.
- [ ] Tenant from path/subdomain is treated as a routing hint, not yet authenticated identity.
- [ ] Bearer token is extracted per proper HTTP auth scheme; opaque token prefixes are not decoded to infer issuer.
- [ ] RFC 7662 `active` is verified strictly as Boolean, never coerced from string.
- [ ] `active:false` is distinguished from AS HTTP 401 caller/5xx/timeouts.
- [ ] Issuer/AS response trust is verified per contract.
- [ ] Expected audience uses exact match, not substring.
- [ ] Custom `tenant_id`/`tenant_ids` have an explicit schema and verified binding.
- [ ] Tenant-a tokens cannot access tenant-b routes unless authorized by the AS.
- [ ] Exact scope mapping, tenant-specific roles, and object ACLs per action.
- [ ] Token exp, token type, and DPoP/mTLS sender constraints are enforced when required by profile.
- [ ] A Client Credentials workload token can never assume user roles.

### 23.3. Spring Security and runtime isolation

- [ ] `OpaqueTokenIntrospector` delegate properly verifies AS active state with bounded HTTP calls.
- [ ] Tenant decorator validates metadata of the AS-verified principal.
- [ ] If using `AuthenticationManagerResolver`, manager selection comes solely from trusted routes/registry.
- [ ] Never create new managers/HTTP clients for arbitrary tenant IDs per request.
- [ ] No dependency cycles or ambiguous OpaqueTokenIntrospector beans.
- [ ] SecurityFilterChain matchers/priorities are integration tested.
- [ ] No Basic/session fallbacks bypassing Bearer-only routes.
- [ ] No uncleaned ThreadLocal/global tenant contexts or uncontrolled async propagation.
- [ ] Gateway pre-auth assertions are checked for integrity/expiry/audience, blocking direct-backend bypasses.
- [ ] Never disable CSRF on APIs using cookie/session credentials without a threat model.

### 23.4. Membership, object, and database isolation

- [ ] Current membership/role is verified by subject/client **and tenant**.
- [ ] Suspended/offboarded tenants block access per lifecycle contract.
- [ ] Every read/write/search/export query is bound to verified tenant context.
- [ ] Business object ownership and tenant boundaries are enforced.
- [ ] PostgreSQL RLS, if used, has a least-privilege DB role and FORCE RLS as required.
- [ ] Transaction-local tenant settings do not leak across pooled connections.
- [ ] Async workers/events retain trusted tenant/workload context and reauthorize when needed.
- [ ] Colliding cross-tenant object IDs are tested.
- [ ] Search indexes, object storage, background jobs, and caches are also tenant-isolated.

### 23.5. Caching, revocation, and resilience

- [ ] Positive cache stores metadata from trusted introspection with finite TTL not exceeding exp.
- [ ] Cache keys partition by issuer, RS caller, tenant, audience/policy context.
- [ ] Never use raw tokens as log-visible cache keys; use HMAC and manage secrets.
- [ ] Negative cache stores only valid `active:false` with a separate namespace/TTL.
- [ ] Never cache timeouts/HTTP 401 caller errors as inactive.
- [ ] Tenant offboarding/membership revocation has approved invalidation or freshness SLOs.
- [ ] Never use stale caches past TTL merely to keep returning 200 during AS downtime.
- [ ] Timeouts/retries/circuit breakers/bulkheads are bounded and distinguish technical failures.
- [ ] AS failover preserves proper issuer/token-state authority and revocation consistency.
- [ ] Per-tenant SLOs: introspection latency, errors, cache freshness, revocation lag.
- [ ] Tenant-b AS failures do not strip tenant-a access or switch to invalid ASs.

### 23.6. Secrets, logging, and incident response

- [ ] RS caller credentials separated by AS/tenant group when required by design.
- [ ] Credential rotation/secret manager/mTLS keys have owners and canaries.
- [ ] Never log raw Bearer tokens, Basic caller Authorization, or form body tokens.
- [ ] Never put full user subjects, PII, or tenant metadata into metric labels.
- [ ] Audit tenant routing/authorization decisions with reason classes and safe correlation IDs.
- [ ] Incident runbooks cover cross-tenant access, wrong issuers, and SSRF.
- [ ] Tested risk of leaked token replay within valid audience and tenant.

### 23.7. Acceptance testing

- [ ] Tenant-a token with right scope/aud accesses only authorized objects in tenant-a.
- [ ] Tenant-a token to tenant-b is rejected.
- [ ] Shared AS metadata returning active:true tenant-b on tenant-a route still denies.
- [ ] Per-tenant AS selects only the registry-configured endpoint without fanout.
- [ ] Missing/malformed tenant/aud/active/issuer fields fail closed per contract.
- [ ] AS caller 401, 429/5xx, timeout/TLS do not fabricate principals.
- [ ] Caches and policy versions do not mix tenants.
- [ ] Suspended/offboarded tenants are denied despite active caches.
- [ ] RLS/DAO, connection reuse, and async concurrency tests do not leak.
- [ ] Gateway spoofed headers and direct backend bypass tests PASS.
- [ ] Real Spring filter chain tests use Bearer + AS stub, not just the opaqueToken() helper.
- [ ] Downstream Token exchange/Client Credentials match tenant/audience/delegation.
- [ ] No raw tokens or secrets in test reports/logs/traces.

## 24. Common misconceptions in tenant-aware introspection

| Misconception | Correct understanding |
|---|---|
| “AS returned active:true, so the token is authorized for every tenant.” | Active is only token state; tenant binding, audience, scope, and object rights are still required. |
| “One shared AS means tenants cannot be isolated.” | Isolation can be enforced via AS token scoping, RS tenant policy, caches, and data layers. |
| “Using separate ASs removes the need for tenant checks.” | Route-to-AS mappings can be wrong; RS must still verify issuer/aud/tenant/object. |
| “The tenant name in the URL proves the user belongs to that tenant.” | URL/path/subdomain is only a routing hint that the user can alter. |
| “X-Tenant-ID is an authenticated claim.” | Client-asserted headers are untrustworthy; token/AS or trusted assertions are required. |
| “Host is always trustworthy because the site uses HTTPS.” | Host/forwarded headers require a trusted ingress allowlist and proxy validation. |
| “The opaque token has a prefix, so we know its issuer/tenant for sure.” | Unverified prefixes are not identity proof; issuer routing requires a trusted contract. |
| “If you can't pick the issuer, just try the token at every AS.” | Cross-issuer probing leaks tokens and creates DoS; fail closed or route properly. |
| “RFC 8414 AS metadata from a Client-sent URL is trustworthy.” | Discovery must begin from an approved issuer. |
| “Tenant ID is the OAuth audience.” | Tenant and audience are two potentially independent boundaries. |
| “Scope orders:read grants reading every tenant.” | Scope is the action; tenant membership/object ACLs are separate. |
| “RFC 7662 requires tenant_id.” | Tenant_id/tenant_ids are extensions requiring an AS–RS contract. |
| “RFC 7662 always returns aud/iss/exp.” | These fields are optional; the RS may additionally require them per policy. |
| “active='true' and active=true are the same.” | Boolean type is mandatory; schema-violating responses must not grant access. |
| “One subject has one uniform role across all tenants.” | Membership/role is bound to tenant, action, and policy version. |
| “User belongs to two tenants, so a tenant-a token can access tenant-b.” | A tenant-b token or verified allowed-tenant binding may be required. |
| “Changing the URL to tenant-b changes the principal's tenant.” | Switching routes is not transferring permissions; must revalidate/issue per policy. |
| “The token is still active, so the user must still be a tenant member.” | Membership can be revoked independently; freshness/invalidation is needed. |
| “An offboarded tenant just needs to be removed from the UI.” | Issuance, introspection/auth, caches, jobs, and data access must be blocked per policy. |
| “The RS caller secret is the same as the user's Bearer token.” | RS caller authenticates to the AS; the user access token calls the API. |
| “AS HTTP 401 caller means the user token was revoked.” | The RS secret may be wrong; that is unverifiable, not inactive. |
| “The AS always shows every caller the same token metadata.” | The AS may restrict metadata/active responses by caller. |
| “Caching by raw token suffices to isolate tenants.” | Issuer, caller, tenant, policy, and TTL/exp are required. |
| “Negative-caching HTTP timeouts is the same as active:false.” | Timeouts lack reliable token state and must not be cached as inactive. |
| “During AS downtime, expired positive caches can be used forever.” | Stale tokens may already be revoked/expired; default fail closed. |
| “RLS replaces introspection.” | RLS controls data rows; token auth and tenant membership must still be verified. |
| “A SQL query with id suffices because id is unique.” | Systems can have colliding IDs/IDOR; always bind tenant and object rights. |
| “set_config tenant from X-Tenant header is safe.” | DB tenant context must come from verified auth context. |
| “DB connection pools automatically clear all session settings.” | Transaction-local/cleanup and pooled connection reuse tests are required. |
| “ThreadLocal tenant is easiest and always right.” | Risks leaking across async/errors/thread reuse; lifecycle must be proven. |
| “Gateway checked the token, so backend can trust plain X-User.” | Headers can be spoofed; integrity, audience, expiry, and direct-access controls are needed. |
| “Service mesh mTLS suffices to replace OAuth user delegation.” | mTLS workload identity differs from tenant/user/action permissions. |
| “Client Credentials represents the current user.” | Workload tokens need separate policies and do not inherit user rights. |
| “Token Exchange automatically permits switching to any tenant.” | AS must check tenant/delegation/subject/actor/resource/scope. |
| “Revoking the source token automatically revokes all exchanged tokens.” | Token lineage and revocation policies are AS-specific and must be tested. |
| “MockMvc opaqueToken() alone tests AS routing.” | The helper can inject Authentication; AS stub + HTTP/filter tests are needed. |
| “HTTP 503 is guaranteed by Spring when throwing RuntimeException.” | Exception translation per version and integration tests are required. |
| “When one tenant AS goes down, fall back to another tenant's issuer.” | Cross-issuer fallback is invalid; only HA within the same trust boundary. |
| “Temporarily allowing permitAll improves resilience.” | That is a fail-open security bypass. |
| “Raw opaque tokens are unreadable, so logging them is harmless.” | They remain Bearer credentials vulnerable to replay. |
| “Monitoring should attach full subjects and tenant IDs to metric labels.” | Leaks data and creates high cardinality; use aggregated reason classes. |

## 25. Self-check questions

1. In OAuth 2.0, how does a tenant differ from an issuer, audience, and Resource Server?
2. Why must a Resource Server serving multiple tenants check tenant binding beyond `active:true`?
3. Give an example of a token with the right audience but the wrong tenant.
4. Give an example of a token with the right tenant but the wrong audience.
5. Describe the three models: shared AS, separate AS/realm, and hybrid. When is a separate model advantageous?
6. Why can't an opaque access token be used as a verified issuer source simply by reading a prefix?
7. Can path `/t/tenant-a/...` be used to select the AS? Why is it insufficient to grant permissions?
8. Why must routing hints be distinguished from AS-verified token tenant metadata?
9. Which tenant sources are easily spoofed by Clients or proxy misconfigurations?
10. Which headers must a trusted gateway strip/normalize before forwarding context?
11. Under what conditions are Host/X-Forwarded-Host untrustworthy?
12. Why must the tenant registry be managed server-side with an owner?
13. What minimum fields should a tenant registry hold to choose an introspection endpoint?
14. Why does taking an introspection URL from a Client header cause SSRF and credential exfiltration?
15. Why shouldn't a raw token be sent sequentially to every issuer to find one returning active?
16. How can RFC 8414 help locate an issuer's introspection endpoint? Where does trust begin?
17. Distinguish the RS caller's HTTP Basic credential from the user's inbound OAuth Bearer token.
18. Can an AS return `active:false` to a caller not authorized to look up the token?
19. When AS returns HTTP 401 due to a wrong RS caller secret, can we conclude the user token was revoked?
20. Are `tenant_id` and `tenant_ids` mandatory under RFC 7662?
21. If the AS does not return tenant binding that the API requires, what are two safe options?
22. Why must string `active="true"` not be treated as Boolean true?
23. Does scope `orders:read` replace tenant membership and object ACLs?
24. If a user holds ADMIN in tenant-a but VIEWER in tenant-b, what must authorization do?
25. What conditions must a token/context satisfy when a user wants to switch active tenants?
26. Why can an active token fail to reflect current membership?
27. When a tenant is SUSPENDED while a token has a cached active entry, what policy must the RS enforce?
28. Why is AuthManagerResolver selecting tenant-a insufficient to prove the token belongs to tenant-a?
29. Which fields must `TenantBoundOpaqueTokenIntrospector` check?
30. What risks arise when a custom introspector uses a mutable static global/ThreadLocal `currentTenant`?
31. If using a shared AS for all tenants, is it mandatory to create separate managers?
32. Describe how `AuthenticationManagerResolver<HttpServletRequest>` selects a manager from a registry.
33. Why is creating an HTTP client/manager for any unprovisioned tenant ID risky?
34. How can another SecurityFilterChain enabling Basic/session bypass a Bearer-only API?
35. Why must cache keys include issuer, RS caller, and requested tenant context?
36. Why must positive caches not exceed TTL/exp during AS downtime?
37. Which error classes must negative caching distinguish from `active:false`?
38. A tenant-b token introspected by a tenant-a caller returns active:false; can it be cached as globally inactive?
39. How does PostgreSQL RLS protect data rows per tenant?
40. Why should `set_config(..., true)` be transaction-bound rather than reused across sessions?
41. How do you test duplicate order IDs between tenant-a and tenant-b?
42. What bugs can occur when a background job reuses an old tenant context?
43. When tenant-a's orders-api calls inventory-api, how must the downstream token's audience/tenant be checked?
44. Why doesn't Client Credentials automatically prove a user's permissions in a tenant?
45. Does RFC 8693 Token Exchange automatically permit exchanging a token from tenant-a to tenant-b?
46. Does revoking Token O guarantee that Token I exchanged from it becomes inactive?
47. How do you avoid confused deputy when a broadly privileged service serves lower-privileged users?
48. When tenant-b's dedicated AS goes down, why not fall back to tenant-a's issuer?
49. If tenant-b's AS is down while tenant-a's AS is healthy, how do you isolate HTTP pools/breakers to reduce blast radius?
50. Describe 401 invalid_token, 403 insufficient_scope, and 503 dependency unavailable responses in a tenant-aware model.
51. Which test proves a tenant-a token cannot access tenant-b even if the AS returns active:true?
52. Why can relying solely on Spring Security MockMvc `opaqueToken()` miss tenant AS routing bugs?
53. How do you design an AS stub for two tokens with the same subject but different tenants?
54. Why are concurrent request tests and DB connection reuse tests critical for tenant isolation?
55. Beyond disabling the UI, what does an offboarded tenant require?
56. If token leakage via an unfamiliar introspection host is detected, which credentials and copies must be assessed?
57. Which metrics/traces help distinguish wrong tenant, caller 401, AS outage, and missing scope without leaking PII?
58. If cross-tenant data access is suspected, what evidence must be collected and protected?
59. Design acceptance criteria for a new tenant newly provisioned onto a shared AS.
60. Sketch a brief threat model for request→AS introspection→membership service→PostgreSQL RLS and propose one negative test per boundary.

**Takeaway:** In a **multi-tenant system using opaque access tokens**, a **tenant ID in the URL is only a routing hint**; the token must be verified by the AS via **RFC 7662 introspection**, and the **verified tenant binding** must be compared against the requested tenant. **`active:true` does not replace audience, issuer, scope, current membership, or object-level authorization.** If each tenant has its own AS, select the endpoint strictly from a **trusted registry**, never probe tokens across all ASs, and never send tokens/caller credentials to Client-supplied URLs. Caching must separate issuer–caller–tenant, TTLs must not exceed expiry, revocation/offboarding need SLOs; on AS errors, **fail closed**. The data layer must also protect tenants with query predicates/RLS, connection pool isolation, and concurrent request testing.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [PostgreSQL Documentation — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [PostgreSQL Documentation — Configuration Functions, set_config and current_setting](https://www.postgresql.org/docs/current/functions-admin.html)
