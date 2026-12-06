# Per-Tenant Issuers

**Chapter:** Multi-Tenancy  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In a **multi-tenant** system, multiple organizations/customers may share an Orders API, a Payments API, or a SaaS platform. Each tenant may have its own **Authorization Server (AS)**, a separate **issuer** within the same AS, or share an issuer while being partitioned by additional metadata. With **opaque access tokens**, a Resource Server (RS) typically **cannot inspect the token to learn the issuer**. The RS must determine the **appropriate trust domain before introspecting**, call the right endpoint using an **authorized RS credential**, and then validate the issuer/tenant/audience validity and context of the returned metadata.

**“Per-tenant issuers”** is not just taking a `tenantId` from an HTTP request and concatenating it into an `/introspect` URL. It is a problem of **authentication routing and permission isolation**: who is allowed to specify the issuer, which AS a token may be sent to, whether an `active:true` result corresponds to the resource's tenant, and how caching/revocation/data permissions are kept from mixing across tenants.

This lesson connects the topic to **OAuth 2.0 Token Introspection (RFC 7662)**, **Spring Security `OpaqueTokenIntrospector`**, multiple `SecurityFilterChain`/`AuthenticationManagerResolver` configurations, issuer metadata, `sub`/`aud`/`scope`/`tenant_id`, expiration/revocation, caching, resilience, mTLS/DPoP, API Gateway security, and cross-tenant data protection testing. The examples use a SaaS Orders API platform with two tenants **Acme** and **Globex**; all URIs, keys, and credentials are educational sample data.

> **Technical scope:** Spring Security **Servlet Resource Server** 6.5+/7.x branches; Java 17+. APIs and builders may vary by BOM. The lesson describes two implementation mechanisms: **a fixed number of tenants with separate filter chains**, and **many dynamic tenants with an allowlist-based resolver**. For WebFlux, use the dedicated reactive APIs; do not copy Servlet's `HttpServletRequest` or `SecurityFilterChain`.

## 1. What is an issuer in multi-tenant OAuth 2.0?

An **issuer** is the logical identity of an Authorization Server or token-issuing domain under a deployment contract. A tenant can have an independent issuer:

```text
Tenant Acme:
    issuer = https://login.example.test/realms/acme

Tenant Globex:
    issuer = https://login.example.test/realms/globex
```

Or multiple tenants can share **one issuer**:

```text
Shared issuer:
    https://auth.example.test

Tokens:
    tenant_id = "acme"
    tenant_id = "globex"
```

**Tenant and issuer are not two names for the same concept.** A tenant represents a data/customer boundary. An issuer identifies the issuing authority; the relationship can be one-to-one, many-to-one, or change during migrations. A **tenant registry** must describe this relationship rather than inferring it from a hostname string.

### Related identifiers

| Value | Description | What it does **not** prove |
|---|---|---|
| **Issuer `iss`** | Identifier of the AS/issuing domain when metadata is provided per contract. | Does not uniquely identify the tenant if multiple tenants share an issuer. |
| **`tenant_id`** | AS/RS-specific extension identifying the data tenant. | Does not mean the caller owns every object belonging to that tenant. |
| **`sub`** | Subject of the access token. | Not a username/email and not globally unique across the SaaS by default. |
| **`client_id`** | OAuth Client issued the token. | Not the issuer, RS identity, or user ID. |
| **`aud`** | Audience/API for which the token was issued. | Does not by itself prove the right tenant. |
| **`scope`** | Operation permissions granted. | Does not by itself prove permission on a specific order. |
| **RS introspection credential** | RS→AS credential to call `/introspect`. | Not the credential of the original user/Client. |

### Distinguishing issuer metadata from JWT `iss`

With JWTs, `iss` sits in a readable payload, yet **signature, algorithm, key, issuer, audience, and time must be verified** before treating claims as trustworthy. With opaque tokens, the RS typically **has no payload claims to read**; `iss`, if provided by the AS, appears **after introspection**.

**Do not mechanically apply the JWT pattern “decode token → read `iss` → select AS” to opaque tokens**. Nor should any JWT-like string be treated as an authenticated JWT.

## 2. Two main models: separate issuers and shared issuer

| Model | Acme | Globex | Authorization conditions |
|---|---|---|---|
| **Issuer per tenant** | `https://login.example.test/realms/acme` | `https://login.example.test/realms/globex` | Select corresponding AS; check `iss` if provided by contract; verify `aud`, subject, and tenant permissions. |
| **Shared issuer, tenant extension** | `iss=https://auth.example.test`; `tenant_id=acme` | `iss=https://auth.example.test`; `tenant_id=globex` | Check the same issuer, but **additionally require verified `tenant_id`**. |
| **Hybrid migration** | Acme moved to new issuer | Globex on old issuer | Registry is versioned with a token issuance/migration contract; never auto-fallback to another AS. |

**Neither model is automatically best.** Issuer per tenant separates configuration and introspection permissions more cleanly, but increases AS configuration/operational overhead. A shared issuer is simpler, but requires strong tenant binding in every RS and policies to prevent namespace confusion.

### Example Acme token

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "acme",
  "exp": 2000000600
}
```

### Example Globex token

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/globex",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "globex",
  "exp": 2000000600
}
```

Both tokens share `sub=usr_17` but **must not be treated as the same person** when the issuer/tenant differs. A stable identifier for authorization requires **namespacing** per contract, such as `(issuer, tenant_id, sub)` or a verified internal actor mapping.

## 3. Core problem: selecting the AS before knowing the token is active

An opaque token may look like:

```text
opa_0o8q1Y-example-opaque-random-credential
```

No OAuth rule guarantees a token contains `iss`, `tenant`, `kid`, or JSON. The RS needs **a reliable way to know which endpoint is permitted to receive that bearer credential**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant R as Orders RS
    participant T as Trusted Tenant Registry
    participant A as Acme Authorization Server
    C->>G: GET /t/acme/orders/42 + Bearer A
    G->>R: Route đã xác định /t/acme/orders/42
    R->>T: Lookup fixed route tenant=acme
    T-->>R: Acme AS endpoint, RS credential, issuer, audience
    R->>A: POST /introspect token=A; Acme RS credential
    A-->>R: active=true, iss=Acme, tenant_id=acme, aud=orders
    R->>R: Validate issuer, tenant, audience, scope, owner
    R-->>C: Data only if all checks pass
```

### Two trust-verification phases

1. **Pre-introspection routing:** decides **which AS is allowed to receive the raw token**, based on an allowlisted resource route and trust configuration. This is **not yet authentication of the bearer token**.
2. **Post-introspection validation:** verifies the token **is active and belongs to the corresponding issuer/tenant/audience**, and only then evaluates scopes and object permissions.

**A tenant path typed by the Client does not prove the caller belongs to that tenant.** The path only **selects a configured resource/trust boundary**; if the Client sends a Globex token to the Acme path, it must be rejected. In environments requiring that tokens never be sent to another trust domain, **trusted tenant routing** or a dedicated discovery/token envelope mechanism is also needed to prevent token egress to the wrong AS.

## 4. Why must the Client not specify the introspection URI?

An anti-pattern:

```http
GET /orders/42 HTTP/1.1
Authorization: Bearer opa_SECRET_TOKEN
X-Issuer: https://evil.example.test/introspect
```

```text
BAD:
    introspection_uri = request.getHeader("X-Issuer")
    HTTP POST introspection_uri with raw access token
```

Consequences:

- **SSRF:** the caller forces the RS to send HTTP requests to internal addresses or attacker-controlled domains.
- **Token exfiltration:** the raw bearer token can be sent to an attacker endpoint.
- **RS credential leak:** if the code uses the same HTTP Basic/client assertion with an arbitrary URL, the introspection credential is also leaked.
- **Issuer mix-up:** a token is marked active by an untrusted AS and produces a fake principal.
- **Cross-tenant disclosure:** a tenant A token is sent to tenant B's AS.

**Routing may only look up from a registry/allowlist with a trusted owner**. If a request carries `tenantSlug`, treat it as an **unauthenticated route selector**, not the full truth about the token. Never freely concatenate a Client-supplied hostname into an introspection URL.

### Allowlist configuration example

```yaml
app:
  oauth:
    tenants:
      acme:
        expected-issuer: https://login.example.test/realms/acme
        introspection-uri: ${ACME_INTROSPECTION_URI}
        client-id: ${ACME_RS_CLIENT_ID}
        client-secret: ${ACME_RS_CLIENT_SECRET}
        expected-audience: api://orders
      globex:
        expected-issuer: https://login.example.test/realms/globex
        introspection-uri: ${GLOBEX_INTROSPECTION_URI}
        client-id: ${GLOBEX_RS_CLIENT_ID}
        client-secret: ${GLOBEX_RS_CLIENT_SECRET}
        expected-audience: api://orders
```

`app.oauth.tenants.*` are **application-defined properties**, not Spring Boot built-in multi-tenant introspection configuration. Each entry must be bound/validated and used to construct an appropriately authorized HTTP client/introspector. Secrets come from a Secret Manager/secure config path; **do not commit real passwords**.

## 5. `iss` in the introspection response is not a required field

Under **RFC 7662**, a valid introspection response must contain a **Boolean `active`**. Many other fields, including `iss`, `aud`, `scope`, `sub`, `client_id`, and `exp`, are optional under the standard, even though an application may **require** a metadata subset under an AS–RS contract.

### Response with issuer

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

### Response missing issuer

```json
{
  "active": true,
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

If the RS has defined a policy **requiring `iss` and `tenant_id`**, the second response must be rejected (or handled as a contract error) rather than “filling in the issuer from the request” to let it pass.

### Is there any valid approach when the AS does not return `iss`?

There can be a **separate contract** where:

1. The fixed introspection URL belongs to an AS/issuer authenticated via HTTPS;
2. The RS credential is only permitted by the AS to view tokens belonging to the appropriate issuer/tenant;
3. The AS guarantees that an `active:true` response from that endpoint is equivalent to a token issued by that issuer;
4. Audience and tenant data are still enforced at the RS or via another authoritative proof.

If all conditions are **verified**, the application may establish provenance from the **authenticated AS channel** rather than requiring the `iss` field. **Do not assume this contract exists** simply because a URI contains a realm name. When issuer proof is required at the claims level, require the AS to return `iss` and **fail closed** if absent.

### Critical mistake

```text
if response.active == true:
    response.iss = requestedTenant.issuer  // tự gắn issuer do request chọn
    authenticate()
```

This **does not prove the issuer**; it merely copies the caller's expectation and can mask an AS misconfiguration or token mix-up.

## 6. `active:false` status and per-tenant introspection permissions

For example, the Acme AS receives a Globex token:

```json
{"active":false}
```

`active:false` **does not necessarily mean the token does not exist or has been revoked**. The AS may return inactive when the RS is not permitted to know about the token. RFC 7662 allows the AS to restrict metadata based on the introspecting caller's permissions.

Therefore:

- **Do not try the Globex AS next after Acme returns false** just because the token might belong to another tenant.
- **Do not cache an inactive marker cluster-wide** by raw token and reject similar tokens in other issuer/RS trust domains.
- **Do not infer “Globex token revoked” from Acme's response**.
- Do not make the user/client spray tokens across multiple ASs until one says `active:true`.
- Do not turn AS HTTP 401/403/429/5xx/timeout into `active:false`.

### Outcome handling table

| Outcome | Trustworthy meaning | Handling |
|---|---|---|
| HTTP 200 + `active:true`, issuer/aud/tenant match | AS recognizes token within scope of current tenant. | Continue checking scope/object permissions. |
| HTTP 200 + `active:true` but wrong `iss` | Issuer boundary violation or misconfiguration. | **Reject**; do not try another endpoint. |
| HTTP 200 + `active:true` but wrong `tenant_id` | Token/identity does not belong to resource tenant. | **Reject**. |
| HTTP 200 + `active:false` | Not active / not disclosed at that AS. | **Reject**; do not auto-fallback. |
| AS HTTP 401 due to bad RS credential | RS→AS authentication/config error. | Fail closed; alert operations. |
| Timeout/AS 503 | No trustworthy token verdict. | Fail closed; may use still-valid cache per policy. |
| JSON missing `active` or string `"true"` | Violates RFC 7662 schema. | Do not create principal. |

**Distinguish authentication from authorization**: after `active:true`, aud/scope/subject/tenant/ownership are still required. A valid token is not automatically a license to read every record.

## 7. Issuer and tenant in principal identification

A multi-tenant system needs an **identifier key** that does not confuse users across tenants:

```text
Tenant Acme:
    iss = https://login.example.test/realms/acme
    sub = "17"

Tenant Globex:
    iss = https://login.example.test/realms/globex
    sub = "17"
```

**These are not the same subject.** If the database only has `owner_sub="17"`, a Globex user could accidentally or intentionally access Acme records if the code omits tenant checks.

### Namespaced identity key

```text
ActorKey = (trusted_issuer_id, verified_tenant_id, subject_id)
```

If the AS guarantees `sub` is globally unique within the issuer and each issuer serves only one tenant, `(iss, sub)` may be used per contract. If multiple tenants share an issuer, `tenant_id` or another internal namespace must be included.

### Subject is not a username/email

`sub` can be a pseudonymous identifier, whereas `username`/email can change or be reassigned. Avoid using login names as ownership primary keys. With the **Client Credentials Grant**, a token may represent a service/Client **without an end-user `sub`**; a separate policy based on service principal and `client_id` is needed.

### Do not log sensitive identity keys indiscriminately

Issuer + tenant + subject can constitute identifying data and allow correlating user activity. For auditing, use internal references with access control, retention, and redaction; do not put `sub`/email into metric labels.

## 8. Audience, scope, and per-tenant data permissions

Suppose both Acme and Globex call `api://orders`. A matching audience is **not enough** to validate the tenant:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

If a Client sends that token to `GET /t/globex/orders/99`, it must be **rejected** even though `aud=api://orders` and `orders:read` is present.

```text
Request may access order X only if:
    token verified at trusted AS for selected resource
    AND token issuer fits selected trust configuration
    AND token tenant_id == resource tenant
    AND aud contains api://orders
    AND authorities include SCOPE_orders:read
    AND owner/role policy authorizes operation on order X
```

### Why not check tenant only in the Controller?

A service may be invoked via multiple entry points: HTTP controllers, internal APIs, scheduled jobs, message consumers. Object/tenant authorization should reside in **service/domain/repository policy** and be enforced at data access boundaries, rather than relying on one Controller filtering the tenant and trusting all downstream code.

### Example query with a tenant predicate

```sql
SELECT order_id, amount, status
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_subject = :verified_sub;
```

`verified_tenant_id` and `verified_sub` must originate from the verified principal and proper AS/issuer contract, **not** from Client-asserted query parameters or JSON bodies.

## 9. Deployment model A: one AS providing a separate issuer per tenant

Example:

```text
Same deployment cluster:
    login.example.test

Tenant Acme issuer:
    https://login.example.test/realms/acme
Tenant Globex issuer:
    https://login.example.test/realms/globex

Introspection endpoints:
    https://login.example.test/realms/acme/protocol/oauth2/introspect
    https://login.example.test/realms/globex/protocol/oauth2/introspect
```

**These paths are illustrative only**; do not infer URLs for any specific Identity Provider product. Real endpoints must come from a **verified/configured AS/tenant registry**.

Each RS can have a separate client identity per tenant:

```text
orders-rs-acme:
    client credential -> Acme AS
    expected issuer -> .../realms/acme
    expected tenant -> acme
    expected audience -> api://orders

orders-rs-globex:
    client credential -> Globex AS
    expected issuer -> .../realms/globex
    expected tenant -> globex
    expected audience -> api://orders
```

**Separating issuers often entails separating signing keys for JWTs**, whereas with opaque tokens the RS **does not verify token signatures locally**; the RS must trust the AS introspection verdict over an authenticated channel and enforce data constraints.

## 10. Deployment model B: shared issuer, different tenants

Example:

```text
Issuer:
    https://auth.example.test

Introspection:
    https://auth.example.test/oauth2/introspect

Tenant identification:
    response.tenant_id == "acme" or "globex"
```

In this model, **comparing `iss` alone will not prevent cross-tenant access**. The RS must receive `tenant_id` or another mapping proof from the authorized AS/identity service.

### When the shared issuer does not return `tenant_id`

Do not “pick” the tenant from a Client-sent `X-Tenant-Id` and write it into the principal as a verified claim. Instead:

1. Agree with the AS to return an authorized tenant claim/metadata in introspection.
2. Or look up the identity mapping from a **trusted service** using `(issuer, sub, client_id)` per contract.
3. Enforce account membership, tenant access, and permissions at the domain layer.
4. If a trusted tenant cannot be established for a tenant-isolated API: **fail closed**.

### Can a token permit multiple tenants?

A user may be a member of Acme and Globex. **A token with memberships** does not by default grant access to both tenants on every request:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "usr_17",
  "tenants": ["acme", "globex"],
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

`tenants` here is a **non-standard extension**. The RS needs an AS contract specifying the **active tenant**, membership, per-tenant role, and resource association; never simply take `tenants[0]` or treat every membership as permission to read all orders.

## 11. Issuer discovery and metadata endpoints

A system can use **OAuth 2.0 Authorization Server Metadata (RFC 8414)** or **OpenID Connect Discovery** (if it is an OIDC AS) to discover the issuer, introspection endpoint, and supported properties. However, discovery must start from an **already trusted issuer**, never fetching metadata from an arbitrary URL supplied by the Client.

### Safe workflow

```text
Tenant registry entry:
    tenant=acme
    expected_issuer=https://login.example.test/realms/acme

If discovery is used:
    fetch metadata from approved issuer discovery location
    verify metadata.issuer == configured expected_issuer
    accept introspection_endpoint only under egress/TLS policy
    validate protocol and client authentication expectations
    cache metadata with approved lifecycle
```

### Do not mechanically infer the OAuth issuer from DNS

An issuer identifier may include paths, trailing slashes, and specific canonicalization rules. **Do not use substring/`startsWith`** comparisons:

```text
EXPECTED: https://login.example.test/realms/acme
ATTACKER: https://login.example.test/realms/acme-other

BAD:
    actualIssuer.startsWith(expectedIssuer)

GOOD:
    exact comparison after contract-defined canonical representation
```

When comparing issuers, use **the canonical value defined by contract**; do not arbitrarily strip paths, fragments, or dynamically alter hostnames with rules that could erode trust boundaries. **RFC 8414 metadata verification** helps choose the right AS, but does not replace token introspection.

## 12. What should the tenant registry store?

The tenant registry is a **trusted configuration source**, managed via deployment configuration or an approved administrative system:

| Field | Example | Policy |
|---|---|---|
| `tenant_id` | `acme` | **Controlled** tenant identifier; never authorized by raw HTTP headers. |
| `expected_issuer` | `https://login.example.test/realms/acme` | Exact issuer per contract. |
| `introspection_uri` | `https://login.example.test/.../introspect` | **HTTPS allowlist**; check SSRF/egress. |
| `introspection_client_id` | `orders-rs-acme` | RS's own caller principal at the tenant AS. |
| `credential_secret_ref` | `vault://.../orders-rs-acme` | Secret reference; **never store plain-text in registry logs**. |
| `expected_audience` | `api://orders` | Never taken from caller. |
| `required_subject_profile` | `user-bound` or `service-bound` | Avoids treating Client Credentials as user tokens. |
| `required_tenant_claim` | `tenant_id` | Schema/typing and fail-closed semantics. |
| `allowed_scopes` | `orders:read`, `orders:write` | Per API/tenant. |
| `http_timeout_budget` | `600ms` | Per network-zone SLO. |
| `cache_policy` | `ttl=5s` (example) | Obeys `exp`/revocation SLA/no-store. |
| `policy_version` | `v3` | Roll out / invalidate caches after permission changes. |
| `status` | `enabled`/`suspended` | Never produce an allow-all path when suspended. |

**The numbers and URIs in the table are fixtures**, not default configurations or general recommendations. If the registry is modified without authorization, an attacker can divert tokens to a fake AS; protect the registry as a **security control plane** with RBAC, auditing, change review, and egress restrictions.

## 13. Spring Boot configuration: two fixed tenants

When there are only a few fixed tenants, an easy-to-control approach is **giving each tenant a dedicated introspector and a separate SecurityFilterChain**.

```yaml
app:
  oauth:
    tenants:
      acme:
        introspection-uri: ${ACME_INTROSPECTION_URI}
        client-id: ${ACME_RS_CLIENT_ID}
        client-secret: ${ACME_RS_CLIENT_SECRET}
        expected-issuer: https://login.example.test/realms/acme
        expected-audience: api://orders
        expected-tenant-id: acme
      globex:
        introspection-uri: ${GLOBEX_INTROSPECTION_URI}
        client-id: ${GLOBEX_RS_CLIENT_ID}
        client-secret: ${GLOBEX_RS_CLIENT_SECRET}
        expected-issuer: https://login.example.test/realms/globex
        expected-audience: api://orders
        expected-tenant-id: globex
```

This is an **application-defined custom schema**. Spring Boot **does not automatically generate two `OpaqueTokenIntrospector` instances from `app.oauth.tenants.*`**. You need code to bind properties, validate, and create beans; the example below uses `@Value` for illustration.

### Dependencies

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Depending on the Spring Security/Spring Boot BOM, specific classes/builders may differ. **No JWT decoder is needed to introspect opaque tokens**; JWTs and opaque tokens have different validation pipelines.

### Two introspector beans

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class PerTenantIntrospectionConfig {

    @Bean("acmeIntrospector")
    OpaqueTokenIntrospector acmeIntrospector(
            @Value("${app.oauth.tenants.acme.introspection-uri}") String uri,
            @Value("${app.oauth.tenants.acme.client-id}") String clientId,
            @Value("${app.oauth.tenants.acme.client-secret}") String secret,
            @Value("${app.oauth.tenants.acme.expected-issuer}") String issuer,
            @Value("${app.oauth.tenants.acme.expected-tenant-id}") String tenant,
            @Value("${app.oauth.tenants.acme.expected-audience}") String aud) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(secret)
                        .build();

        return new TenantBindingIntrospector(remote, issuer, tenant, aud);
    }

    @Bean("globexIntrospector")
    OpaqueTokenIntrospector globexIntrospector(
            @Value("${app.oauth.tenants.globex.introspection-uri}") String uri,
            @Value("${app.oauth.tenants.globex.client-id}") String clientId,
            @Value("${app.oauth.tenants.globex.client-secret}") String secret,
            @Value("${app.oauth.tenants.globex.expected-issuer}") String issuer,
            @Value("${app.oauth.tenants.globex.expected-tenant-id}") String tenant,
            @Value("${app.oauth.tenants.globex.expected-audience}") String aud) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(secret)
                        .build();

        return new TenantBindingIntrospector(remote, issuer, tenant, aud);
    }
}
```

**`SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` belongs to versions supporting this builder API**; do not assume all 6.x/7.x releases are identical. This example shows how to separate beans; production requires adding **HTTP client timeouts, pooling, TLS, and telemetry** per tenant.

**Do not create a default `@Primary` introspector** and let every tenant fall back to it if `@Qualifier` is omitted. An autowiring mistake could send a raw Globex token along with Acme's credential to the wrong AS.

## 14. Decorator verifying issuer, tenant, and audience

An introspector returns an `OAuth2AuthenticatedPrincipal` already checked by the AS; the decorator is responsible for **binding the result to the selected tenant resource**.

### Java code: strict tenant binding

```java
import java.net.URI;
import java.net.URL;
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBindingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedTenant;
    private final String expectedAudience;

    public TenantBindingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedTenant,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = required(expectedIssuer, "issuer");
        this.expectedTenant = required(expectedTenant, "tenant");
        this.expectedAudience = required(expectedAudience, "audience");
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Delegate kiểm active và provenance AS trước.
        OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);

        String actualIssuer = issuerString(p.getAttribute("iss"));
        Object actualTenant = p.getAttribute("tenant_id");
        Object actualAudience = p.getAttribute("aud");

        boolean issuerMatches = expectedIssuer.equals(actualIssuer);
        boolean tenantMatches = expectedTenant.equals(actualTenant);
        boolean audienceMatches =
                expectedAudience.equals(actualAudience)
                || (actualAudience instanceof Collection<?> auds
                    && auds.contains(expectedAudience));

        if (!issuerMatches || !tenantMatches || !audienceMatches) {
            throw new BadOpaqueTokenException(
                    "Token issuer, tenant or audience mismatch");
        }

        return p;
    }

    private static String issuerString(Object raw) {
        if (raw instanceof String s) {
            return s;
        }
        if (raw instanceof URI uri) {
            return uri.toString();
        }
        if (raw instanceof URL url) {
            return url.toExternalForm();
        }
        return null;
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value;
    }
}
```

**This is the “issuer/tenant/aud mandatory” profile.** Any missing or wrongly typed attribute fails to match and is rejected. `iss` may be normalized by an adapter to `URI`/`URL` or kept as `String` depending on version; the code accepts all three types without relaxing issuer comparison to substring matching. Expected values come from **trusted deployment configuration**, not from request parameters.

### What about a shared issuer?

With a shared issuer `https://auth.example.test`, use **the same expected issuer** for Acme and Globex, but **different expected tenants**. If the AS does not return `tenant_id`, use another identity-mapping adapter/contract; **never use a self-asserted `tenantId` to synthesize verification metadata**.

### Why not require `sub` to always exist in the decorator?

The decorator above protects provenance/context and applies to **user-bound or service-bound tokens**. Whether an endpoint requires `sub` must be further classified during business authorization. With the Client Credentials Grant, **there may be no user subject**, requiring a policy based on `client_id`/service identity.

### Can decorator failures be cached as AS inactive?

**No.** A token may be `active:true` yet rejected due to an issuer/tenant/audience mismatch. If a cache wrapper catches every `BadOpaqueTokenException` and creates a shared negative marker, a valid token could be wrongly blocked at another tenant/RS. Only cache **AS strict `active:false`** when permitted by policy; never cache policy failures as inactive.

## 15. Separate `SecurityFilterChain` for two fixed tenants

In a Spring Boot Servlet application serving both route families:

```text
/t/acme/orders/**
/t/globex/orders/**
```

Configuration example:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class TenantChainsSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain acmeChain(
            HttpSecurity http,
            @Qualifier("acmeIntrospector")
            OpaqueTokenIntrospector introspector) throws Exception {
        http.securityMatcher("/t/acme/orders/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/t/acme/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(introspector)));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain globexChain(
            HttpSecurity http,
            @Qualifier("globexIntrospector")
            OpaqueTokenIntrospector introspector) throws Exception {
        http.securityMatcher("/t/globex/orders/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/t/globex/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(introspector)));
        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain denyEverythingElse(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**Boundaries of the example:** each chain only permits `GET` once scope and token validation succeed; POST/PUT/DELETE routes are hit by `denyAll` until explicit policies are added. If there is a public health endpoint, create a dedicated reviewed route/chain; **do not relax the catch-all to `permitAll`**.

### `securityMatcher` and `@Order` determine the chain

Spring Security normally selects **the first matching filter chain**. If the Acme chain lacks `securityMatcher`, it could intercept all requests and cause the Globex route to use the wrong introspector. Writing `requestMatchers` solely inside the authorize block **does not guarantee** the right filter chain was chosen.

### Why does the path still not authorize the tenant?

A Client can pick `/t/acme/...`; the path only determines **which AS is routed to**, not permission to access Acme's data. `TenantBindingIntrospector` also demands **metadata `tenant_id=acme`, `iss=Acme`, and the right `aud`**. The domain layer must still check ownership/roles.

### CSRF

The example is for a stateless Bearer-token API; do not blindly copy `csrf.disable()` into an application that also uses browser cookies/sessions. **The CSRF threat model depends on whether the browser sends credentials automatically**, not simply on the label “opaque token”.

## 16. Dynamic tenants: using `AuthenticationManagerResolver`

With hundreds of tenants, creating one `SecurityFilterChain` per tenant can become hard to maintain. A better approach is **routing an AuthenticationManager** via a **trusted tenant registry**.

Spring Security Resource Server supports a resolver to select an `AuthenticationManager` per request in the appropriate configuration. Each manager can use an `OpaqueTokenAuthenticationProvider` with the corresponding tenant's introspector.

```mermaid
flowchart TD
    R["HTTP request /t/{tenant}/orders/**"] --> P["Fixed, allowlisted route-to-tenant resolution"]
    P --> T{"Tenant registered and enabled?"}
    T -->|"No"| D["Deny; no arbitrary AS request"]
    T -->|"Yes"| M["Select AuthenticationManager for tenant"]
    M --> O["OpaqueTokenAuthenticationProvider"]
    O --> I["Tenant-specific OpaqueTokenIntrospector"]
    I --> AS["Trusted AS endpoint + tenant RS credential"]
    AS --> V{"active + expected iss/tenant/aud?"}
    V -->|"Yes"| A["Principal and authorities"]
    V -->|"No"| D
    A --> AUTH["HTTP + object-level authorization"]
```

### Java resolver pattern with two fixed entries

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantAuthenticationManagerResolver
        implements AuthenticationManagerResolver<HttpServletRequest> {

    private final Map<String, AuthenticationManager> managers;

    public TenantAuthenticationManagerResolver(
            OpaqueTokenIntrospector acme,
            OpaqueTokenIntrospector globex) {
        this.managers = Map.of(
            "acme", new ProviderManager(new OpaqueTokenAuthenticationProvider(acme)),
            "globex", new ProviderManager(new OpaqueTokenAuthenticationProvider(globex))
        );
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        // Only an exact allowlisted route segment selects a tenant.
        String path = request.getServletPath();

        if (path.startsWith("/t/acme/orders/")) {
            return managers.get("acme");
        }
        if (path.startsWith("/t/globex/orders/")) {
            return managers.get("globex");
        }

        // Do not fall back to an arbitrary/default trusted issuer.
        return authentication -> {
            throw new BadCredentialsException("Unknown tenant route");
        };
    }
}
```

**Note on import namespace:** `AuthenticationManagerResolver` is a Spring Security authentication API, not a javax servlet API. In the corresponding Servlet/Spring versions, `jakarta.servlet.http.HttpServletRequest` is used (Spring Boot 3+).

### Wiring into an HTTP chain

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain multiTenantSecurity(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> resolver)
        throws Exception {

    http.securityMatcher("/t/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/t/*/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationManagerResolver(resolver));
    return http.build();
}
```

**This is an illustrative fragment**, requiring registering the resolver as a bean and having a separate **catch-all deny chain** for other routes. The configuration only allows `GET` with scope `orders:read`; write methods are hit by `denyAll` until narrower rules/policies are added (e.g., `orders:write` alongside tenant/ownership checks). The resolver pattern selects a manager by path, but **token validation always goes through the tenant-specific introspector**.

### In production with dynamic tenants

You do not need to create a new manager on **every request**. The registry should use a **bounded, thread-safe** cache/manager pool with lifecycle management and invalidation when registry/secrets/policies change:

```text
tenant id (trusted route selector)
  -> validated registry entry with version
  -> cached AuthenticationManager keyed by tenant + version
  -> OpaqueTokenAuthenticationProvider
  -> tenant introspector, TLS/secret/timeout/audience policy
```

A **disabled/suspended** tenant must be rejected per the registry, even if an old manager cache still exists; registry updates require **cache invalidation**. Never let an unbounded number of tenants exhaust RAM/HTTP pools.

## 17. Route allowlist: hostname, path, and reverse proxy

The tenant can come from path `/t/acme` or host `acme.api.example.test`. Both are **request inputs**, requiring canonicalization and binding with proxy configuration:

| Source | Can be used to select tenant? | Notes |
|---|---|---|
| **Path matching allowlisted route** | Yes, as a configured selector. | Caller can pick path; token still must be verified for the right tenant. |
| **Host/SNI from Edge with verified routing policy** | Yes, with a clear Gateway↔RS contract. | Do not trust raw `Host` if proxy allows spoofing/mismatch. |
| **`X-Forwarded-Host`/`X-Forwarded-Prefix`** | Only when from a **trusted proxy** and ingress strips/overwrites. | Callers can inject forwarded headers if unsanitized. |
| **`X-Tenant-Id` directly from Internet** | **No** as verified tenant proof. | If used as a hint, must be allowlisted and verified against token/tenant afterward. |
| **JWT `iss` read before verify** | Not generally applicable to opaque tokens. | Even with JWT, issuer whitelist + cryptographic validation are needed. |
| **AS-defined opaque token prefix** | Only when contract has been risk-assessed. | Prefix is a routing hint, not an authenticated claim. |

### Path canonicalization and route confusion

```text
/t/acme/orders/42
/t/acme//orders/42
/t/acme/%2e%2e/globex/orders/42
/T/Acme/orders/42
```

Paths normalized by the Gateway, Servlet container, and router may differ. Ensure the **tenant resolver and authorization matcher see the same canonical path**. Otherwise, a request could be validated against the Acme AS yet process Globex data after a rewrite.

### Protecting Gateway→backend

If the Gateway sends a trusted tenant assertion, it must:

- Strip any inbound `X-Verified-Tenant`/`X-Verified-Subject` set by the Client;
- Validate the token at the Edge or forward the raw token to the right backend per policy;
- Send the assertion over an **authenticated internal channel** (mTLS/service identity or signed assertion);
- Have the backend verify issuer/tenant/audience/permission for the exact endpoint;
- Prevent callers from bypassing the Gateway to reach the backend over another public path.

**Internal/VPC does not automatically mean headers are authenticated.**

## 18. Protecting data with method security and row-level predicates

Even when `TenantBindingIntrospector` accepts a valid Acme token, the Orders API must check that **the order belongs to the right tenant and subject**.

### Service policy

```java
import java.util.Objects;
import java.util.UUID;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("ordersTenantPolicy")
public final class OrdersTenantPolicy {
    private final OrdersRepository repo;

    public OrdersTenantPolicy(OrdersRepository repo) {
        this.repo = repo;
    }

    public boolean canRead(Authentication auth, UUID orderId) {
        if (auth == null || !auth.isAuthenticated() || orderId == null) {
            return false;
        }
        if (!(auth.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p)) {
            return false;
        }

        Object rawTenant = p.getAttribute("tenant_id");
        Object rawSub = p.getAttribute("sub");
        if (!(rawTenant instanceof String tenant) || tenant.isBlank()) {
            return false;
        }
        if (!(rawSub instanceof String subject) || subject.isBlank()) {
            return false;
        }

        // Repository guarantees tenant + owner checked in same query.
        return repo.existsByIdAndTenantIdAndOwnerSubject(
                orderId, tenant, subject);
    }
}
```

`OrdersRepository` is a **sample domain interface** with `existsByIdAndTenantIdAndOwnerSubject(UUID, String, String)`. This policy does not check issuer/audience directly; it **depends** on the tenant introspector/chain having checked them at the prior layer and on the method's scope rule.

### `@PreAuthorize`

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public final class OrderQueryService {

    private final OrdersRepository repo;

    public OrderQueryService(OrdersRepository repo) {
        this.repo = repo;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@ordersTenantPolicy.canRead(authentication, #orderId)")
    public OrderDto readOrder(@P("orderId") UUID orderId) {
        return repo.getOrderDto(orderId);
    }
}
```

Enable `@EnableMethodSecurity`, invoke via a Spring-managed bean/proxy, and test self-invocation. `OrderDto`/`OrdersRepository#getOrderDto` is project domain code. In multi-tenancy, **scope `orders:read` only grants the read operation**, while **tenant and ownership must be verified on the record**.

### Preventing TOCTOU on write operations

```sql
UPDATE orders
SET status = :new_status
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject
  AND status = 'PENDING';
```

The atomic predicate prevents a scenario where the pre-check succeeds but ownership/tenant changes before the UPDATE. Check the **affected row count** and proper transaction policy; never use `tenant_id` from the body as `verified_tenant`.

## 19. Introspection caching by issuer and tenant

Introspection caching reduces remote calls, but an unpartitioned shared cache can cause:

- Accepting metadata from the **Acme issuer** while authenticating a Globex request;
- Reusing an `active:true` result from an RS/credential lacking equivalent permissions;
- Applying Acme's negative marker `active:false` to a valid token in Globex;
- Using a read API's TTL to extend permissions for a sensitive API;
- Leaking one tenant's claims/PII to another tenant's operator/RS.

### Cache keys must include more than the raw token

```text
cache_key = HMAC-SHA256(
    internal_cache_secret,
    framed_encode(
        trusted_AS_id,
        expected_issuer_id,
        verified_route_tenant_id,
        introspection_RS_client_id,
        resource_audience,
        validation_policy_version,
        raw_opaque_access_token
    )
)
```

**`framed_encode`** is an encoding with length prefixes or an unambiguous format; simple `"|"` concatenation can cause collisions if fields contain delimiter characters. Use an HMAC key from Secret Manager/KMS; never log raw tokens, cache keys, or HMAC secrets.

### Why is the issuer needed?

With a sufficiently high-entropy random opaque token, the chance of the same string colliding across issuers may be very low; however, **never rely on collision improbability to erase trust boundaries**. The same raw token string can be interpreted differently by another AS, and metadata/rights per introspection caller are not identical.

### Positive cache TTL

```text
remaining_token_lifetime = max(0, exp - now - safety_margin)

positive_ttl = min(
    local_tenant_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    tenant_revocation_freshness_budget
)

if HTTP_response_has_Cache_Control_no_store:
    do_not_cache()
```

`AS_permitted_ttl` and `tenant_revocation_freshness_budget` are **policy limits**, not mandatory JSON fields in RFC 7662. If the AS does not provide `exp` and policy specifies no alternative validity deadline, **do not cache** or require an explicit contract.

### Negative cache `active:false`

Cache only when a trusted AS returns **strict Boolean `active:false`**, caching is permitted, the TTL is very short or zero, and the key is properly namespaced. **Do not cache HTTP 401/429/5xx, timeouts, or audience/tenant decorator errors as negative AS responses**.

### Is a shared Redis cache safe?

Possibly, **only when** Redis has TLS/ACL, per-tenant namespaces/permissions, TTL, retention, quotas, and prevents an unauthorized RS from reading another tenant's metadata. If not guaranteed, **a local per-tenant cache or disabling caching** is easier to protect.

### Cache hits must still verify policy

```text
cache HIT: metadata previously verified from AS
    -> check cache freshness and exp
    -> check current tenant enabled/config version
    -> check exact expected issuer / tenant / audience
    -> check scope / object ownership
    -> check per-request DPoP or mTLS proof if required
```

A cache hit must not be treated as a fresh AS introspection; if measuring token revocation lag, track `lastVerifiedAt` separately from `cacheValidUntil`.

## 20. Token revocation and consistency across tenants

Some organizations choose completely separate Token Stores/ASs per tenant; others share a database with partition/tenant keys. Both must verify **revocation takes effect in the right tenant**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders RS
    participant AC as Acme AS
    participant AG as Globex AS
    C->>R: Acme access token A /t/acme/orders
    R->>AC: introspect(A)
    AC-->>R: active=true, iss=Acme, tenant_id=acme
    AC->>AC: Revoke A
    C->>R: Repeat A after cache expiry
    R->>AC: introspect(A)
    AC-->>R: active=false
    R-->>C: Denied
    Note over AG: Globex AS was never asked about A
```

### Per-tenant revocation SLA

Example:

```text
Acme:
    revocation freshness budget = 5s
Globex:
    revocation freshness budget = 1s
```

**Values are fixtures only.** If a tenant requires revocations to take effect within 1 second, do not configure a 30-second positive cache without **push invalidation/revalidation** meeting the SLA. All RS instances must account for AS replica consistency and cache distribution.

### Replication lag and issuer failover

- An AS replica may briefly return `active:true` after the primary has revoked a token.
- A newly minted token may temporarily appear `active:false` before a replica sees the record; a **long negative cache** increases false denials.
- AS failover to a replica must preserve **equivalent issuer identity and trust policy**; never route tokens to another tenant's issuer.
- Cache invalidation from tenant A must never mistakenly delete or update tenant B's entries.
- Logging out of tenant A does not by default log out of tenant B if identity sessions/grants are independent; global logout semantics must be documented.

**Token state can change after a check**, so a cache policy is a time-bounded security decision, not a new source of authority.

## 21. Timeouts, circuit breakers, and bulkheads must isolate tenants

If Acme's AS becomes overloaded, there are two goals:

1. **Prevent Globex from also exhausting threads/connections** due to a noisy-neighbor tenant.
2. **Never grant permissions to unverified Acme requests** just to maintain uptime.

```text
Acme requests
   -> Acme concurrency cap / circuit breaker
   -> Acme introspection client -> Acme AS

Globex requests
   -> Globex concurrency cap / circuit breaker
   -> Globex introspection client -> Globex AS
```

### Timeouts to bound

| Stage | Considerations |
|---|---|
| DNS resolution | Do not hang indefinitely on DNS; check the specific HTTP client's semantics. |
| Connection pool acquire | Bounded queue wait per tenant/AS. |
| TCP connect/TLS | Finite TLS certificate validation and connect/handshake timeouts. |
| Request write/first byte/body | Response/read timeouts and total call deadline; prevent slow-stream responses. |
| Retry/backoff | Transient errors only, within **overall deadline**, without amplifying AS load. |
| API Gateway | Outer deadline larger than a reasonable RS budget to avoid zombie work. |

### A circuit breaker is not an authentication fallback

```text
if acme_breaker_is_open:
    if permitted_verified_cache_entry_still_fresh:
        continue_authentication_with_policy_checks()
    else:
        deny_protected_request_with_dependency_error()
```

**Never configure `breaker OPEN → accept token`**. And do not create **one global breaker** for all issuers when Acme's failure gives no reason to block Globex.

### Shared ASs have separate limits

Even when Acme/Globex share an AS cluster, per-tenant concurrency/rate limits at the RS can prevent one tenant from bringing down the cluster. However, you still need a **total budget for the real AS**; splitting per-tenant pools alone is not enough if the sum of the pools is too large.

## 22. Sender-constrained tokens: a right issuer is not enough

Opaque tokens can be plain Bearer or bound to a Client key/certificate:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "aud": ["api://orders"],
  "cnf": {
    "jkt": "DEMO_JWK_THUMBPRINT"
  }
}
```

### DPoP (RFC 9449)

The Client must provide a **DPoP proof JWT signed with its private key**, with constraints:

- `htm` and `htu` match the current request;
- `iat`/`jti` and nonce prevent replay per policy;
- `ath` binds the proof to the access token;
- JWK thumbprint matches the token's `cnf.jkt`;
- Issuer/tenant/audience are still verified via introspection/Resource Server policy.

**Do not look only at `cnf.jkt` and assume the proof has been verified.** In multi-tenancy, a DPoP proof for an Acme path is not automatically valid on a Globex URL/path; canonical URIs at the Gateway must be handled consistently with trusted forwarded headers.

### mTLS-bound access tokens (RFC 8705)

The RS verifies the **TLS Client certificate** and checks its thumbprint against `cnf["x5t#S256"]` when required by the AS/token profile. If Gateway termination prevents the backend from seeing the certificate directly, an **integrity-protected forwarding channel** is needed; never trust an Internet-sent `X-Client-Cert`.

### Two mTLS channels not to confuse

| Channel | Role |
|---|---|
| **RS→AS introspection mTLS** | AS verifies the RS identity authorized to inspect tokens. |
| **OAuth Client→RS token-bound mTLS** | RS checks that the requester possesses the certificate bound to the token. |

Having mTLS on RS→AS **does not protect** a bearer access token stolen on Client→RS.

## 23. Privacy and tenant data in introspection

Issuer-per-tenant can help the AS **minimize claim disclosure**. For instance, the Orders API only needs:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "sub": "orders-user-7f2",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

If email, phone number, or full name are not needed, the AS should not return them in the introspection response for Orders RS. **Opaque tokens do not automatically make metadata in `SecurityContext`, caches, or logs private.**

### Subject identifiers per tenant

A pseudonymous `sub` specific to a tenant or audience reduces cross-service user correlation. However, note:

- A pseudonym can still be **personal data** if mappings or behavioral linkage exist.
- Do not use a shared username/email as `sub` across all tenants merely for debugging convenience.
- If a user holds multiple tenant memberships, audit records must tie the **resource tenant** to the actor context.
- Never return the entire `principal.getAttributes()` in API responses/debug endpoints.
- Never log raw `Authorization` headers or introspection POST `token` bodies in logs/APM.

### Minimized log sample

```json
{
  "request_id": "req-demo-9f8",
  "service": "orders-api",
  "trusted_tenant_bucket": "tenant-group-1",
  "issuer_alias": "as-acme",
  "introspection_outcome": "active",
  "tenant_binding_match": true,
  "audience_match": true,
  "object_authorization": "denied"
}
```

`trusted_tenant_bucket` is merely an internal tag with **controlled cardinality**; never put unbounded tenant/user IDs into metric labels. Audit events requiring the real tenant ID can be stored in an access-controlled store with separate retention.

## 24. Per-tenant issuer migration: do not blindly accept old tokens

A tenant may switch AS:

```text
Acme issuer v1:
    https://legacy-login.example.test/acme

Acme issuer v2:
    https://login.example.test/realms/acme
```

During migration, old v1 issuer tokens may still be alive while new routes point to v2. **Do not automatically fall back from AS v2 to AS v1 when v2 returns `active:false`** without an explicit trust/transition plan. Especially never send tokens to both endpoints in arbitrary order.

### Controlled migration plan

1. **Inventory:** tenants, AS issuers, grant types, token TTLs, refresh/revoke semantics, API audiences.
2. Create a **registry version** for the new issuer; AS discovery/metadata must match the expected issuer.
3. Provision **separate** RS introspection credentials/permissions for issuer v2.
4. Decide explicitly whether the **legacy issuer** is accepted during transition, who approves it, and until what deadline.
5. Design a route or token routing profile **capable of distinguishing the AS safely**; if opaque strings cannot reliably distinguish them, prefer re-issuing tokens/exchanging grants—**no token fishing**.
6. APIs still enforce `tenant_id`/aud/scope/object ownership for both v1 and v2 while permitted.
7. Rotate cache namespaces (AS/issuer/policy version); never reuse positive caches from v1 as v2.
8. Run tests with expired/revoked v1 tokens and active v2 tokens; never “preserve” old tokens by disabling validation.
9. Canary deploy, monitor denials/mismatches/AS errors; maintain a safe rollback to the old policy.
10. Once the migration window ends, **revoke/disable v1 credentials/paths** if permitted by the AS contract and invalidate related caches.

### When two issuers are accepted simultaneously

These are **two predefined trust domains**, not an unconditional fallback. Each issuer must have its own validation chain, expiration bounds, and ownership migration. If there is no safe way to route raw opaque tokens to the right issuer, prefer **re-issuing tokens on the new issuer** and sunsetting old tokens by TTL.

## 25. Tenant onboarding and offboarding

Multi-tenant SaaS needs a tenant lifecycle workflow, not just resolver code:

### Onboarding

```text
1. Admin creates tenant Acme in trusted control plane.
2. Register approved issuer and introspection endpoint.
3. Verify TLS, network egress and AS metadata issuer.
4. Provision RS credential with least introspection privilege.
5. Configure audience, scope, tenant claim contract.
6. Run connectivity + active/inactive + wrong-tenant tests.
7. Enable tenant route and release to callers.
```

### Offboarding/suspension

```text
1. Mark tenant disabled in trusted registry.
2. Stop accepting tenant routes (fail closed).
3. Revoke grants/access or force expiry according to AS policy.
4. Invalidate cached tenant managers, metadata and tokens.
5. Rotate/revoke RS introspection credential.
6. Apply retention/deletion policy to tenant data and audit logs.
7. Verify no other tenant sees Acme data or old route metadata.
```

**Removing the tenant config from a single RS is not enough** if old caches/managers still serve requests. Tenant status must be checked on **new authentication paths**, and registry changes must propagate/invalidate properly.

### Why not use “unknown tenant → default issuer”?

A default issuer might return `active:true` for a token from a different tenant/resource, especially on a shared AS. By default, **deny unknown/suspended tenants**, return errors without disclosing internal identities, and track separate metrics for unknown tenant attempts.

## 26. Boundaries between Client Credentials and delegated user profiles

Each tenant may issue tokens for:

- **End user delegated OAuth Client**: `sub` is the user subject per contract; `client_id` is the Client app.
- **Machine-to-machine (Client Credentials)**: token represents the service Client; may lack a user `sub`.
- **Service invoking another RS on behalf of a user**: requires clear delegation/token exchange/actor semantics.

### Unsafe pattern

```text
if sub is null:
    sub = client_id    // tự tạo "user" để vượt owner check
```

**Never do this** in a user-owned resource API. Service principals need **service authorization** and a distinct event/audit actor type. If a background job operates on multi-tenant data, it must have an **allowed tenant set** from a trusted policy, rather than relying on `SCOPE_orders:write` to write to all tenants.

### Token exchange for RS-to-RS calls

Under **RFC 8693**, an AS can support OAuth 2.0 Token Exchange to issue downstream tokens with appropriate audience/scope. For example, Orders API calling Payments API:

```text
Client -> Orders (token A, aud=orders, tenant=acme)
Orders -> AS (exchange A for target audience payments)
AS -> Orders (token B, aud=payments, tenant=acme, reduced scopes)
Orders -> Payments (Bearer B)
Payments -> AS (introspect B under payments RS credential)
Payments verifies iss + tenant + aud + delegated actor policy
```

**Token Exchange does not exist automatically** if the AS does not support it. Never forward an Orders bearer token to the Payments API when `aud` does not fit or tenant scopes differ, even if both RSs share the same issuer.

## 27. Unit testing `TenantBindingIntrospector` with a fake principal

Test the **issuer/tenant/audience** binding layer independently of the HTTP AS to confirm exact matching:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class TenantBindingIntrospectorTest {

    private OpaqueTokenIntrospector fakeAs(
            String issuer, String tenant, String audience) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "usr_17",
            Map.of(
                "iss", issuer,
                "tenant_id", tenant,
                "sub", "usr_17",
                "aud", List.of(audience),
                "scope", "orders:read"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    @Test
    void acceptsExactlyExpectedTenantAndIssuer() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://login.example.test/realms/acme",
                   "acme", "api://orders"),
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders");

        assertEquals("usr_17",
                inspector.introspect("OPAQUE_TEST_TOKEN").getAttribute("sub"));
    }

    @Test
    void wrongIssuerIsDeniedEvenWhenAudienceAndTenantMatch() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://login.example.test/realms/globex",
                   "acme", "api://orders"),
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("OPAQUE_TEST_TOKEN"));
    }

    @Test
    void wrongTenantIsDeniedEvenWithSameIssuer() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://auth.example.test",
                   "globex", "api://orders"),
            "https://auth.example.test",
            "acme",
            "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("OPAQUE_TEST_TOKEN"));
    }

    @Test
    void wrongAudienceIsDenied() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://login.example.test/realms/acme",
                   "acme", "api://payments"),
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("OPAQUE_TEST_TOKEN"));
    }
}
```

**This is only a decorator unit test.** `fakeAs` produces an assumed-verified principal without sending HTTP or proving RS credential/TLS/introspection active configuration is correct. Add **fail-closed** tests when `iss` or `tenant_id` is missing; when the tenant AS returns `URL`/`URI` types, verify the adapter contract.

### Testing similar issuer prefixes

```text
Configured issuer: https://login.example.test/realms/acme
Actual issuer:     https://login.example.test/realms/acme-other
Expected:          REJECT
```

A policy using `startsWith` will fail this; require exact configured and verified value matching.

## 28. Unit testing the tenant resolver not to pick a fallback issuer

`TenantAuthenticationManagerResolver` in section 16 must be tested to ensure **unknown routes never receive a default manager**.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class TenantResolverTest {

    @Test
    void unknownTenantDoesNotFallbackToAcmeOrGlobex() {
        OpaqueTokenIntrospector fake = token -> {
            throw new AssertionError("Wrong AS was contacted");
        };

        var resolver = new TenantAuthenticationManagerResolver(fake, fake);

        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/t/unknown/orders/42");
        request.setServletPath("/t/unknown/orders/42");

        assertThrows(BadCredentialsException.class,
            () -> resolver.resolve(request).authenticate(
                new BearerTokenAuthenticationToken("opaque-test")));
    }

    @Test
    void acmeRouteResolvesAConfiguredManager() {
        OpaqueTokenIntrospector fake = token -> {
            throw new AssertionError("No authentication expected here");
        };

        var resolver = new TenantAuthenticationManagerResolver(fake, fake);
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/t/acme/orders/42");
        request.setServletPath("/t/acme/orders/42");

        assertNotNull(resolver.resolve(request));
    }
}
```

**Test scope:** tests manager selection routing and unknown-tenant rejection; does not prove the Acme manager actually calls the Acme AS because both `fake` instances are identical. Verifying **endpoint identity** requires a separate HTTP AS integration test as in the next section.

### Selector variants that also need testing

```text
/t/acme/orders/42              -> acme
/t/globex/orders/42            -> globex
/t/unknown/orders/42           -> deny
/t/acme-other/orders/42        -> deny
/t/acme/orders/../globex/42    -> reject/canonicalize consistently
/T/Acme/orders/42              -> deny unless explicitly supported
```

Never allow a URL to be normalized differently at the Gateway and backend such that **the resolver selects Acme while the controller executes a Globex action**. If prefix stripping/rewriting occurs, test both the client URL and the actual backend `getServletPath()`.

## 29. HTTP integration tests with two fake ASs

To prove proper trust-domain isolation, use **two independent fake introspection servers** such as WireMock/MockWebServer.

### Test configuration

```text
Fake Acme AS:
    http://127.0.0.1:<acme-port>/introspect
    expected Basic credential: orders-rs-acme:test-secret-acme
    for AcmeToken:
        active=true
        iss=https://login.example.test/realms/acme
        tenant_id=acme
        aud=api://orders
        scope=orders:read

Fake Globex AS:
    http://127.0.0.1:<globex-port>/introspect
    expected Basic credential: orders-rs-globex:test-secret-globex
    for GlobexToken:
        active=true
        iss=https://login.example.test/realms/globex
        tenant_id=globex
        aud=api://orders
        scope=orders:read
```

**Localhost HTTP is for testing only**; production must use HTTPS with certificate validation. Test credentials are synthetic data; never put production secrets into source or CI logs.

### Required scenarios

1. Send `GET /t/acme/orders/{id}` with `AcmeToken` through the real Spring filter chain.
2. Assert **Acme AS receives exactly one `POST /introspect`** with the token form parameter and Acme RS credential.
3. Assert **Globex AS receives 0 requests**, ensuring no cross-tenant token egress.
4. Send `GlobexToken` to `/t/globex/orders/{id}` and check symmetrically.
5. Send `GlobexToken` to the Acme path: Acme AS may return `active:false` or the test may return active with mismatched issuer/tenant; **RS must deny in both cases**.
6. Prove there is no **fallback from Acme AS to Globex AS** after false/timeout.
7. An AS HTTP 401 due to wrong RS credential must cause a **dependency/auth config error**, without creating a principal or caching a global inactive entry.
8. AS timeout/503/malformed JSON must **fail closed**, returning no data or side effects.
9. Swap `@Order`/`securityMatcher` in a mutant test variant and verify the suite **catches the wrong-chain bug**.
10. For wrong tenant or owner, assert not only the status but also that the repository neither returns nor modifies another tenant's records.

### Why is testing only HTTP 401 insufficient?

A system might return HTTP 401 **after sending Acme's raw token to Globex AS**, causing **credential leakage** even though the final response is a denial. Therefore, tests must assert **outbound URLs and per-AS request counts**, not just response status.

### Testing issuer/tenant mismatch when AS returns `active:true`

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/globex",
  "tenant_id": "globex",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

If this response arrives from Acme AS (misconfiguration/broken tenant isolation), **`TenantBindingIntrospector` must deny**. AS `active:true` must not be used to bypass provenance checks.

## 30. Testing Spring Security MockMvc with `opaqueToken()`

`SecurityMockMvcRequestPostProcessors.opaqueToken()` creates an **authentication fixture** to test authorization in Controllers/services. It **usually bypasses real HTTP introspection**, and therefore **cannot** prove correct AS URI/RS credential selection by itself.

### Scope check example

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TenantAuthorizationMvcTest {
    @Autowired
    MockMvc mvc;

    @Test
    void missingOrdersScopeIsDenied() throws Exception {
        mvc.perform(get("/t/acme/orders/00000000-0000-0000-0000-000000000042")
            .with(opaqueToken()
                .attributes(attrs -> {
                    attrs.put("sub", "usr_17");
                    attrs.put("tenant_id", "acme");
                    attrs.put("iss", "https://login.example.test/realms/acme");
                    attrs.put("aud", List.of("api://orders"));
                })
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Conditions:** the test application has route `GET /t/acme/orders/{UUID}`, filter chains as in section 15, and the `spring-security-test` dependency. The result only proves **the route requires `SCOPE_orders:read`**, not that the issuer/tenant decorator ran. To test object authorization, seed an order fixture and test `OrdersTenantPolicy` through a Spring-managed service bean.

### Do not confuse `@WithMockUser` with an opaque principal

`@WithMockUser` typically creates a mock user authentication/authorities **without an `OAuth2AuthenticatedPrincipal` carrying `iss`/`tenant_id`/`aud`**. It fits simple scope tests, not replacing typed principal unit tests or HTTP introspection integration tests.

## 31. Per-Tenant Issuer Test Matrix

| ID | Scenario | Secure expectation |
|---|---|---|
| **I01** | Acme token → Acme route, valid issuer/tenant/aud/scope/owner. | Accesses proper data after authentication. |
| **I02** | Globex token → valid Globex route. | Accesses Globex only. |
| **I03** | Acme token → Globex route. | Deny; no cross-tenant data. |
| **I04** | Globex token → Acme route. | Deny; no cross-tenant data. |
| **I05** | Same `sub=usr_17` at two issuers. | Not treated as same actor without namespace. |
| **I06** | Shared issuer, Acme token has `tenant_id=acme`. | Globex resource denied despite matching `iss`. |
| **I07** | `active:true`, `iss` differs from configured issuer. | Deny; no fallback to another AS. |
| **I08** | `active:true`, `iss` missing when required by policy. | Deny/fail closed. |
| **I09** | `active:true`, `tenant_id` missing/wrong type. | Deny or require another trusted mapping. |
| **I10** | `active:true`, `aud=api://payments` at Orders. | Deny. |
| **I11** | Similar issuer prefixes: Acme and Acme-Other. | Exact compare, no substring. |
| **I12** | `aud` as String or Collection. | Handle schema properly; no substring match. |
| **I13** | AS returns `active:false`. | Deny; do not try another issuer. |
| **I14** | AS HTTP 401 due to bad RS credential. | Fail closed; report configuration error. |
| **I15** | AS HTTP 429/500. | Do not cache as inactive/success. |
| **I16** | AS DNS/connect/read timeout. | Fail closed or permitted unexpired cache. |
| **I17** | Response `"active":"true"` string. | Protocol error; no authentication. |
| **I18** | Unknown tenant route. | Deny; no default issuer. |
| **I19** | Tenant disabled in registry. | Deny even with old manager cache. |
| **I20** | `X-Issuer` contains arbitrary URL. | No HTTP egress to caller-specified URL. |
| **I21** | Unverified client-asserted `X-Tenant-Id`. | Never creates trusted tenant principal. |
| **I22** | Mismatched HTTP Host/forwarded host through proxy. | Canonical/trusted routing prevents spoofing. |
| **I23** | URL path traversal/normalization. | Never pick AS A yet access resource B. |
| **I24** | Acme token sent to Globex AS due to bug. | Test detects wrong egress, not just 401. |
| **I25** | Orders and Payments share issuer with different audiences. | Cannot use Orders token/scope at Payments. |
| **I26** | Positive Acme cache looked up by Globex. | Cache namespace prevents cross-tenant success. |
| **I27** | Negative Acme cache looked up by Globex. | No cross-tenant false denial. |
| **I28** | AS returns `Cache-Control: no-store`. | Do not store response/derived metadata against policy. |
| **I29** | Expired token with remaining cache entry. | Deny per `exp`/TTL policy. |
| **I30** | Revoked token, AS replicas out of sync. | Measure revocation freshness; never fail open. |
| **I31** | Tenant AS circuit breaker OPEN. | Fail closed; do not block unrelated issuers if isolated. |
| **I32** | Malicious token guessing from one tenant. | Rate limiting/bulkhead; avoid exhausting SaaS-wide pools. |
| **I33** | Acme RS credential rotated. | Globex identity/secret not mistakenly overwritten. |
| **I34** | Registry entry URI modified to attacker URL. | Validation/allowlist/egress blocks SSRF. |
| **I35** | Issuer migration v1→v2, v1 tokens still alive. | No issuer brute-forcing; approved transition policy. |
| **I36** | Cache key using old policy version. | Version invalidation/namespace avoids stale config. |
| **I37** | Acme tenant suspended. | Do not allow route using old manager cache. |
| **I38** | M2M token lacking user `sub`. | Service principal policy; no fake user fabricated. |
| **I39** | DPoP-bound token missing proof. | Deny even if active with matching issuer/tenant. |
| **I40** | mTLS-bound token cert differs from key binding. | Deny; do not downgrade to bearer. |
| **I41** | Client spoofs Gateway identity header. | Strip/overwrite + backend trust check. |
| **I42** | Valid scope, wrong order owner in same tenant. | BOLA/IDOR denied. |
| **I43** | Valid scope, matching owner alias but wrong tenant. | Cross-tenant denied. |
| **I44** | Acme token from RS→RS missing downstream audience. | Deny; use token exchange/service credential as needed. |
| **I45** | HTTP 401 when testing malformed bearer header. | Do not confuse with AS `active:false`; do not cache fake invalid result. |
| **I46** | Service method self-invocation bypasses `@PreAuthorize`. | Integration test detects it; zero side effects. |
| **I47** | Unbounded multi-tenant manager cache. | Bounded capacity, eviction/tenant suspension cleanup. |
| **I48** | Raw bearer token/secret logged while debugging issuer. | Privacy/secret redaction check catches it. |

### Priority tests for cross-tenant risk

Prioritize **I03–I11, I18–I24, I26–I27, I34–I37, and I41–I44**: they catch **wrong AS selection, issuer/tenant mix-ups, cache pollution, SSRF, and object authorization bugs**. Tests must observe **outbound HTTP requests, AS credentials, and side effects**, not merely HTTP 401/403.

## 32. Incident investigation workflow for issuer/tenant mismatch

Typical scenario: after a deployment, some Acme customers receive 401 or 403 even after logging in successfully.

### Step 1: Identify where rejection occurs

```text
Client -> Gateway -> Resource Server
    |
    +-- Bearer token header malformed/missing?
    +-- Wrong tenant route or Host canonicalization?
    +-- Wrong SecurityFilterChain / manager selected?
    +-- Wrong AS URI or RS introspection credential?
    +-- AS active:false versus dependency timeout/HTTP401?
    +-- AS active:true but iss/tenant/aud mismatch?
    +-- Scope missing?
    +-- Object tenant/owner policy denied?
```

**Do not lump every 401 into token expired.** AS credential errors, wrong issuer routing, and inactive tokens are distinct problems; lumping them together can trigger continuous client token refreshes and overload the AS.

### Step 2: Safely inspect configuration

- Which issuer and URI does the registry bind Acme to? Were recent changes approved?
- Do TLS/AS metadata match the expected issuer?
- Do `@Qualifier`/`@Order`/`securityMatcher` match the tenant path after Gateway rewrites?
- Does the AS response say `active:true` without `iss`/`tenant_id` per contract?
- Are positive/negative cache entries carrying a v1 namespace after migration?
- Is the tenant suspended, grant revoked, or AS replica lagging?
- Was the introspection credential mis-rotated or missing metadata query permissions?

**Never enable debug logging of all HTTP headers/bodies** because they contain raw Bearer tokens and client secrets. Use request IDs, issuer aliases, AS clusters, outcome codes, tenant-bound decisions, and call timings.

### Step 3: Recover without weakening authentication

1. If misconfigured, fix the registry via **trusted change control** and canary deploy.
2. If wrong AS credential, rotate the right tenant/RS identity; never borrow a secret from another tenant.
3. If an issuer migration broke, accept the old issuer only under a **bounded plan with safe routing**.
4. If the cache is polluted, invalidate the **affected tenant/issuer/policy version namespace**.
5. If the AS is experiencing an outage, fail closed and apply bounded retries/verified cache per policy; never skip introspection.
6. If the AS lacks required metadata, fix the AS contract or use an approved trusted mapping; never fill `iss` from the request.
7. Retest active/inactive, cross-tenant wrong-token, missing audience, expiry/revocation, and zero side effects.

### Step 4: Postmortem and long-term controls

Document:

- Root cause: registry, issuer metadata, routing, RBAC, cache, AS liveness, or Client token issuance.
- Were any tokens/secrets sent to the wrong trust domain? If so, assess the incident and perform necessary rotations/revocations.
- Which tenants/RSs were affected and the duration of denial or unauthorized access, if any.
- Which tests/alerts were missing (wrong AS outbound request, wrong-issuer active response, tenant binding mismatch).
- How allowlists, key/version rotation, refresh/replication, metrics, or IAM permissions should be improved.

**Do not roll back by disabling the issuer/tenant/audience validator** unless a security-equivalent replacement policy is in place.

## 33. Common anti-patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Decoding an opaque string like a JWT to extract `iss`. | No schema/verification evidence. | Select AS from trusted route/registry, introspect. |
| Concatenating `X-Issuer` into an HTTP introspection URL. | SSRF, leaking raw tokens/RS credentials. | Allowlisted endpoints, egress policy. |
| Treating tenant path as proof of belonging to the tenant. | Cross-tenant access if token is unchecked. | Post-introspection binding of issuer/tenant/aud. |
| Checking only `iss` when multiple tenants share an issuer. | Shared-issuer cross-tenant access. | Require `tenant_id`/trusted mapping. |
| Checking only `tenant_id`, skipping issuer. | Untrusted AS tokens can be accepted. | Trusted AS + issuer provenance/binding. |
| Comparing issuer with `startsWith`. | Prefix confusion Acme/Acme-Other. | Exact contract matching. |
| Filling expected issuer from request if `iss` is missing. | Masks AS bugs/misrouting. | Require claim or proven AS endpoint contract. |
| Acme AS `active:false` → try Globex AS. | Token exfiltration, confused deputy. | Never fall back to another issuer. |
| One default global `OpaqueTokenIntrospector` for all tenants. | Sends tokens/credentials to wrong AS. | Per-tenant manager/introspector or trusted resolver. |
| Unbounded dynamic manager cache. | Memory/pool exhaustion scaling with tenants. | Bounded managers, lifecycle, and registry versioning. |
| Tenant suspended while manager cache still allows. | Disabled tenant retains access. | Status check + immediate invalidation. |
| Using raw bearer token as Redis key/log. | Credential leak and privacy incident. | Namespaced HMAC key, redaction. |
| Positive cache exceeding `exp` or revocation budget. | Revoked/expired tokens still accepted. | TTL bounds, invalidation, AS consistency tests. |
| Caching AS timeout as `active:false`. | AS outage causes prolonged 401s for valid users. | Classify dependency errors separately; no negative caching. |
| Valid scope allows reading every tenant's order. | BOLA/IDOR. | Object ownership + tenant predicate. |
| Using username/email as cross-issuer identity key. | Identity collision, PII leakage. | Namespaced `(issuer,tenant,sub)`/internal mapping. |
| Creating a fake user when Client Credentials lacks `sub`. | Misattribution/privilege escalation. | Separate service principal policy. |
| Skipping DPoP proof because `cnf.jkt` is present. | Replay/stolen token reuse. | Per-request proof validation. |
| Treating RS→AS mTLS as Client→RS sender-bound token. | Skips verifying Client key possession. | Distinguish the two hops. |
| Using `@WithMockUser` test to conclude issuer routing works. | Does not test HTTP AS/credentials. | Fake AS integration + unit decorator tests. |
| Gateway trusts Internet-supplied headers. | Tenant/subject spoofing. | Strip/overwrite, internal channel trust. |
| Migration enables accept-all issuer. | Accepts unauthorized issuer tokens. | Migration window with allowlist and expiry. |

## 34. Production checklist and review questions

Before deploying multi-tenant opaque access tokens to production:

1. **Define the issuer model**: separate issuer, shared issuer, or migration/hybrid; never equate issuer with tenant.
2. **Maintain a trusted registry** of tenant→AS endpoint/issuer/credential/audience; protect the control plane and block SSRF.
3. **Select the AS before introspection** using an allowlisted route/trust context, never arbitrarily decoding opaque tokens or sending tokens to multiple ASs.
4. **Distinguish RS credentials from OAuth Client `client_id`** and user subjects; apply least privilege per tenant/RS if the AS supports it.
5. **Verify real Boolean `active`**, never treating HTTP 200 as a valid token; distinguish false from timeouts/HTTP errors.
6. **Verify issuer/tenant/audience strictly** per contract; `iss` is optional in RFC 7662 but can be required by policy.
7. **With a shared issuer**, require trusted tenant binding; never let `iss` alone determine the tenant.
8. **Use namespaced subject identities** by issuer/tenant/`sub`, never username/email as a global key.
9. **Map scope→authority** and enforce tenant/object-level authorization in services/repositories.
10. **With multiple filter chains**, test `@Order`, `securityMatcher`, `@Qualifier`, and fallback deny.
11. **With many dynamic tenants**, use a bounded, versioned resolver/manager registry; never create unbounded managers or a default issuer for unknown tenants.
12. **Configure HTTPS/TLS/secret rotation** for RS→AS; never log credentials/raw Bearer tokens.
13. **Cache with issuer/RS/tenant/audience namespace**, TTL ≤`exp`/revoke SLA, honoring no-store and AS permissions.
14. **Restrict negative caching** strictly to permitted AS inactive results; never cache local policy denials or AS outages.
15. **Configure timeouts/circuit breakers/bulkheads** per tenant/AS; fail closed when lacking valid active evidence.
16. **If tokens are sender-constrained**, verify DPoP/mTLS proofs per request against the right URI/cert.
17. **Gateways must sanitize forwarded/identity headers**, and backends must verify trust and canonical paths.
18. **Issuer migrations must have a plan** for old tokens, cache namespaces, token re-issuance, and sunset policies.
19. **Run cross-tenant tests** covering wrong issuer, wrong tenant, same sub, missing aud, AS URI egress, registry changes, and replay.
20. **Verify zero side effects** when authentication/authorization fails; do not assert status alone.

### Review questions

**1. Why not read `iss` from an opaque token like a JWT?**  
Opaque access tokens have no standard-guaranteed self-describing claims format. The RS must pick the trusted AS first and then introspect; if the AS returns `iss`, verify it against the verified response.

**2. Do separate issuers and separate tenants always coincide?**  
No. One issuer may serve multiple tenants, or each tenant may have its own issuer. Therefore identity/access policies must know the actual issuer–tenant relationship.

**3. What if the AS returns `active:true` with `tenant_id=globex` for an Acme request?**  
Reject. Active does not replace tenant boundary, audience, scope, and ownership checks.

**4. Why not use `X-Issuer` from the request to construct the introspection URL?**  
It is caller-controlled input that can cause SSRF and leak raw bearer tokens/RS credentials to an attacker or another tenant.

**5. Is an AS violating the standard if `iss` is missing from an RFC 7662 response?**  
Not necessarily; `iss` is optional per the RFC. However, if the API requires issuer metadata by contract, its absence is an **application contract violation** and must fail closed, or use another verified provenance contract.

**6. With a shared issuer, is checking the issuer sufficient to protect Acme/Globex data?**  
No. Verified tenant binding, per-tenant roles/permissions, and per-object ownership are also required.

**7. Why use the actor key `(issuer,tenant,sub)`?**  
The same `sub` may represent different principals across trust domains; namespacing prevents identity collisions and buggy cross-tenant ACLs.

**8. Does a MockMvc `opaqueToken()` test verify the tenant's introspection URI?**  
No. It constructs an authentication fixture and typically bypasses HTTP introspection. A fake AS integration test with two endpoints is needed to assert **requests go only to the right AS** with the right credential.

**9. If Acme AS times out, can we try Globex AS to preserve uptime?**  
No. That is a different trust domain and can leak tokens. Only trusted replicas of the same issuer/AS under a failover contract may be used; if no trustworthy verdict is available, fail closed.

**10. If the issuer matches, can a DPoP token missing its proof still be processed?**  
No. Sender binding must be verified per request when required by the token profile, alongside issuer/tenant/audience constraints.

**Core takeaway:** **Per-tenant issuers are a problem of routing to the right authority and binding metadata to the right data boundary**, not just putting tenantId in a URL. With **opaque tokens**, the RS generally **cannot learn the issuer from the credential string**: it must use a trusted registry/routing to select the AS, verify `active` via introspection, and check **issuer, tenant, audience, scope, and per-resource permissions**. Caching/timeouts/revocation, Gateways, and sender-constrained tokens must all preserve tenant isolation. When valid proof is missing, **fail closed**.

### Official references

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — OAuth 2.0 Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — SecurityFilterChain Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — AuthenticationManagerResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/AuthenticationManagerResolver.html)
- [Spring Security Test — OAuth2 MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
