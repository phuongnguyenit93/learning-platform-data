# Per-API Audiences

## 1. Problem: a valid token is not necessarily valid for every API

In a microservices system, the same **Authorization Server (AS)** can issue opaque access tokens for multiple **Resource Servers (RS)**: Orders API, Payments API, Inventory API, or Reports API. Every RS can verify tokens using **OAuth 2.0 Token Introspection** per RFC 7662, yet **each RS needs to know whether the token was issued to call itself**.

Suppose a client receives token `T_orders` to read orders:

~~~text
Token: T_orders
Issuer: https://auth.example.com
Audience: https://api.example.com/orders
Scope: orders.read
Subject: user-42
State at AS: active
~~~

The client uses that token:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer T_orders
~~~

Orders RS checks the token and permits the request if audience, scope, and order ownership are satisfied.

However, if `T_orders` is sent to Payments:

~~~http
POST /api/payments/charge HTTP/1.1
Host: api.example.com
Authorization: Bearer T_orders
Content-Type: application/json

{"orderId":"123","amount":100000}
~~~

then **Payments must reject the token intended for Orders**, even when the AS confirms the token is still `active:true`. If Payments only checks the active status, or only checks a scope name shared between two APIs, the system can suffer from **token replay across resource servers**, also known as a form of **cross-resource token misuse / confused deputy**.

**Per-API audiences** means each API defines an approved **resource identifier** and accepts only access tokens whose audience matches that identifier. This is an essential control when using opaque tokens, and remains necessary with JWT access tokens.

In module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, this lesson belongs to the **Multiple Resource Servers** chapter; its focus is audience design, differences from scopes/JWTs, how the AS issues resource-appropriate tokens, how RSs verify introspection responses, caching/revocation, fault tolerance, and Spring Security implementation.

### 1.1. Learning objectives

After this lesson, learners can:

1. Explain why an active token can still be rejected by Orders, Payments, or Inventory.
2. Distinguish `aud`, `iss`, `client_id`, `sub`, `scope`, and the OAuth `resource` parameter.
3. Design **stable, unique, lifecycle-managed** resource indicators for each API.
4. Understand how the AS **issues tokens per resource** and restricts scope/audience under RFC 8707.
5. Validate `aud` at the RS against introspection responses (RFC 7662) using exact matching, not prefix/substring matching.
6. Configure Spring Boot Resource Server and a custom `OpaqueTokenIntrospector` to verify the expected audience.
7. Handle API gateways, service-to-service calls, RFC 8693 token exchange, and multi-audience tokens.
8. Partition positive introspection caches by issuer/RS caller/audience and enforce expiry/revocation.
9. Build a test matrix detecting cross-API token reuse, BOLA/tenant leakage, and fail-open flaws.

## 2. Architecture of one AS, multiple Resource Servers

~~~mermaid
flowchart TD
    U["OAuth Client: shop-web"] -->|"Authorization Code + PKCE"| AS["Commerce Authorization Server"]
    AS -->|"T_orders: aud=Orders"| U
    AS -->|"T_payments: aud=Payments (nếu được cấp)"| U
    U -->|"Bearer T_orders"| O["Orders Resource Server"]
    U -->|"Bearer T_payments"| P["Payments Resource Server"]
    U -. "Bearer T_orders (phải bị từ chối)" .-> P
    O -->|"authenticated introspection"| AS
    P -->|"authenticated introspection"| AS
    O --> OD[("Orders DB")]
    P --> PD[("Payments DB")]
~~~

Two APIs sharing an AS **does not mean** they share all access tokens. The AS is a single **issuer**, yet it can issue tokens with **different audiences**.

### 2.1. Sample policy table

| Resource Server | Resource identifier / expected audience | Scopes understood by this API |
| --- | --- | --- |
| Orders API | `https://api.example.com/orders` | `orders.read`, `orders.write` |
| Payments API | `https://api.example.com/payments` | `payments.read`, `payments.charge` |
| Inventory API | `https://api.example.com/inventory` | `inventory.read`, `inventory.adjust` |
| Reports API | `https://api.example.com/reports` | `reports.read`, `reports.export` |

The URIs are **design examples**, with no real servers. An audience URI is a **resource identifier**, not necessarily the HTTP endpoint that clients call in every environment.

### 2.2. When is a request permitted?

A conceptual policy:

\[
\text{Allow}(request,token) =
\text{Active}
\land \text{TrustedIssuer}
\land \text{CorrectAudience}
\land \text{ValidTime}
\land \text{RequiredScope}
\land \text{SenderBindingIfRequired}
\land \text{BusinessACL}
\]

Where:

- **Active:** the AS confirms the token is still active in the introspection context.
- **TrustedIssuer:** metadata comes from a trusted AS.
- **CorrectAudience:** the token was issued for the **API receiving the request**, not just any API.
- **ValidTime:** expiry/not-before bounds are enforced.
- **RequiredScope:** the token has permission for the corresponding API action.
- **SenderBinding:** if DPoP/mTLS is used, the request proves possession of the token-bound key/certificate.
- **BusinessACL:** the user/service actually has permission to act on the specific record/tenant.

The audience condition **does not replace** any other condition. It specifically answers the question: *“Which resource is this token permitted to be presented to?”*

## 3. OAuth 2.0 vocabulary: audience is not scope, client, or issuer

The following fields often appear together in an introspection response yet serve distinct purposes:

| Attribute | Question answered | Example | Can it replace `aud`? |
| --- | --- | --- | --- |
| `iss` | Which AS issued the token? | `https://auth.example.com` | **No**: one issuer serves multiple APIs |
| `aud` | Which resource is the token intended for? | `https://api.example.com/orders` | This is the audience itself |
| `scope` | What actions did the AS grant the token? | `orders.read` | **No**: scope only has meaning within a resource context |
| `client_id` | Which OAuth client was issued the token? | `shop-web` | **No**: the same client can use multiple APIs |
| `sub` | Who is the subject of the token? | `user-42` | **No**: the same user can hold tokens for multiple resources |
| `exp` | When does the token expire? | Unix epoch seconds | **No**: being unexpired does not mean right API |
| `active` | Does the AS evaluate the token as active? | `true` | **No**: active can merely be a status check |
| OAuth `resource` | Which resource does the client request a token for? | `https://api.example.com/orders` | Can be used to **request** an audience when the AS supports RFC 8707 |

### 3.1. Scope does not automatically encode audience

Suppose two APIs both use the generic scope name `read`:

~~~text
Orders token:   aud=Orders,   scope=read
Payments token: aud=Payments, scope=read
~~~

If Payments checks only `scope=read`, an Orders token can slip through. Using namespaced scopes, such as `orders.read` and `payments.read`, clarifies meaning but **still requires an audience check**. Scopes can be misnamed or reused across systems.

### 3.2. Token Client ID is not the RS introspection caller

~~~text
OAuth client được cấp access token: shop-web
Orders RS xác thực với introspection endpoint: orders-rs-introspection
Payments RS xác thực với introspection endpoint: payments-rs-introspection
~~~

In an introspection response, `client_id=shop-web` typically identifies the client issued the token; it does not prove whether the token has an Orders or Payments audience. The introspection credential is the identity of the **RS querying the AS**, which the AS can use to enforce caller-specific policies.

### 3.3. Subject/tenant does not define audience either

`sub=user-42` may own data in Orders without being permitted to use Payments. If a system has multiple issuers/tenants, two ASs can both use `sub=user-42` without representing the same identity. Identity should be interpreted within an **issuer/tenant context**, never turning `sub` into resource authorization.

## 4. Audience differs from the URL address a client calls

A public API gateway may receive all requests on one host:

~~~text
https://api.example.com/api/orders/123
https://api.example.com/api/payments/charge
https://api.example.com/api/inventory/items
~~~

Yet each backend Resource Server still has its **own audience**:

~~~text
Orders    -> https://api.example.com/orders
Payments  -> https://api.example.com/payments
Inventory -> https://api.example.com/inventory
~~~

The audience does not need to match the exact HTTP URL being called; what matters is a **stable identifier agreed upon by the AS and RS**. For example, URNs can be used:

~~~text
urn:example:api:orders
urn:example:api:payments
urn:example:api:inventory
~~~

However, when using the RFC 8707 `resource` indicator, you must follow the syntax/registration constraints supported by the AS: RFC 8707 specifies the resource identifier as an **absolute URI**, and how it maps to audiences must be agreed upon by AS and RS. Never treat an arbitrary URL path as an audience merely because it shares a name.

### 4.1. Requirements for designing good audience identifiers

- **Unique:** Orders does not collide with Payments or Reports.
- **Stable:** does not change per pod, port, node, or internal routing path.
- **Owned:** tied to a service/domain/team and an official registry.
- **Contracted:** the AS knows to issue tokens for that resource; the RS knows the expected value.
- **Lifecycle-managed:** when renaming/splitting/merging APIs, a migration/revocation plan exists.
- **Not inferred from requests:** the RS never derives the expected audience from caller-supplied `Host`/`X-Forwarded-Host`/path values.
- **Not accidentally environment-dependent:** staging tokens cannot enter production APIs if policy requires isolation.

### 4.2. Incorrect string comparisons

Dangerous checks:

~~~text
aud.startsWith("https://api.example.com/orders")
aud.contains("orders")
aud.endsWith("payments")
~~~

They can let through:

~~~text
https://api.example.com/orders-admin
https://api.example.com/orders.evil.example
urn:evil:orders
~~~

**Verify the expected audience against the exact configured value.** Do not arbitrarily normalize URIs (decode/re-encode, lowercase paths, add/strip slashes) inside the RS if the AS contract specifies an exact string. Inconsistent string canonicalization across services can create bypasses.

### 4.3. Audience usually belongs to a logical resource, not a replica

~~~text
Orders pod #1
Orders pod #2
Orders pod #3
    -> cùng expectedAudience = urn:example:api:orders
~~~

Replicas, availability zones, or regional deployments of the **same API** can share an audience if AS trust/issuer/tenant policies match. There is no need to mint a new token per pod. Conversely, two APIs with very different data and permissions **should not share an audience** just because both run on Kubernetes.

## 5. Opaque vs. JWT: same audience policy goal, different verification mechanics

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Token as seen by client | Unstructured unreadable string | Serialized JWT with header/payload/signature |
| How RS obtains audience | Typically via AS introspection / trusted token store | Via `aud` claim after signature/issuer validation |
| How RS knows token is active | AS/token state decides per contract | Valid signature/claims do not prove token is unrevoked |
| How RS validates audience | Based on verified metadata and AS–RS policy | Validate `aud` in the JWT via verifier |
| Multi-resource risk | Wrong if checking only `active` | Wrong if checking only signature |
| Revocation | AS can return `active:false` | Requires extra mechanisms to revoke before `exp` when verifying offline |
| Caching | Positive introspection cache has freshness trade-offs | Cache JWKS/keys or decisions, not identical to introspection caching |

**Important:** a JWT payload can be read without verification, but readability does not equal trustworthiness. With opaque tokens, **never guess the audience from prefixes, lengths, or regexes on the token string**.

### 5.1. When JWTs still use introspection

RFC 7662 does not restrict introspection to opaque tokens; an AS can introspect JWTs as well. When an RS chooses **introspection-based validation**, it still needs the right audience policy. When an RS both verifies JWTs offline and introspects, it must define the authoritative decision source and how states are reconciled; never accept a token just because one of the two checks passed.

### 5.2. Why separating audiences limits token theft blast radius

If an attacker steals `T_orders`, audience restriction ensures that token **cannot automatically be used** at Payments or Inventory. It does not eliminate the risk of unauthorized use at Orders, yet it narrows the **scope of accessible resources**.

Conversely, an access token issued for all APIs can turn a single Bearer token leak into a multi-service breach. That is why modern OAuth security guidelines recommend **resource/audience restriction**.

## 6. How does the AS issue API-specific tokens?

**Resource Indicators for OAuth 2.0 (RFC 8707)** defines the `resource` parameter so a client can specify the target resource where an access token will be used. The AS uses this information alongside client registration, grants, scopes, and policy to **decide on issuing a resource-restricted token**.

Example of a browser client requesting a token for Orders:

~~~http
GET /authorize?response_type=code
    &client_id=shop-web
    &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
    &scope=orders.read
    &resource=https%3A%2F%2Fapi.example.com%2Forders
    &state=<random-state>
    &code_challenge=<pkce-challenge>
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

Lines are wrapped for readability; the actual request URL must be **properly URL-encoded and sent on a single line**. `state`/PKCE values are illustrative random values. The OAuth authorization code/PKCE flow must satisfy all client security requirements; the `resource` parameter does not replace PKCE, redirect URI verification, or consent.

After receiving the authorization code, the client exchanges it for an access token:

~~~http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=<authorization-code>
&redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
&client_id=shop-web
&code_verifier=<pkce-verifier>
&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

The body is also line-wrapped for illustration; the actual encoding is a single form body. How the AS processes `resource` at the authorization endpoint, token endpoint, and binds it to the authorization grant must follow RFC 8707 and the **specific AS implementation**. Not every AS deployment supports RFC 8707 automatically.

### 6.1. The token response can still be opaque

~~~json
{
  "access_token": "ot_illustrative_orders_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

The token response is not required to contain `aud` as a self-describing claim. With opaque tokens, the AS stores audience/token state metadata server-side. When Orders RS introspects:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "client_id": "shop-web",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Timestamps/token values are examples; real applications must compare `exp` against the current UTC clock. An introspection response may have different claims/types depending on the AS contract.

### 6.2. When the client needs Payments, it requests a different token

If a business flow needs to call Payments:

~~~text
Resource indicator = https://api.example.com/payments
Scopes requested   = payments.read
AS checks whether shop-web/user-42 has grant for Payments
If allowed:
    T_payments (aud=Payments)
Else:
    access denied / OAuth error according to policy
~~~

Do not pass `T_orders` to Payments expecting Payments to “accept it because of the same issuer”. **The client must hold a token with the appropriate audience**, and the AS must verify client/user authorization for the requested resource.

### 6.3. RFC 8707 does not mean the AS always issues the exact requested URI

`resource` is what **the client requests**. The AS retains authority to enforce policy and determine the actual audience inside the token. Hence a contract is needed:

~~~text
Requested resource:
    https://api.example.com/orders

Issued token audience:
    https://api.example.com/orders

RS expected audience:
    https://api.example.com/orders
~~~

This is a 1:1 example mapping. The AS may use different canonical resource identifiers or issue multiple audiences per configuration, yet the RS **must not guess** the mapping from the request URI. Manage the mapping through a versioned registry/AS configuration.

### 6.4. Multiple `resource` parameters in one request?

RFC 8707 may allow a client to send multiple resource indicators, depending on grant and AS policy. However:

- The AS may **reject** the request if multi-resource tokens are unsupported or disallowed.
- Never blindly merge scopes/roles to issue a token holding the union of all API permissions.
- Consider separating tokens when APIs differ in data classification or revocation risk.
- Resource indicators must be validated for syntax and policy; never accept arbitrary client-sent URIs and sign off on them.

If the AS cannot determine a valid token for the requested resource, an OAuth error such as `invalid_target` may be used per RFC 8707. Never assume every `invalid_target` means the user is unauthenticated; it may be a policy or resource request issue.

## 7. Registering resources and scopes at the AS under least privilege

The AS should have configuration defining **Resource Server registrations** or equivalent API audience policies:

~~~yaml
# MÔ HÌNH MINH HỌA - không phải chuẩn file cấu hình của một AS cụ thể.
resources:
  orders:
    resource_identifier: https://api.example.com/orders
    allowed_scopes:
      - orders.read
      - orders.write
    introspection_callers:
      - orders-rs-introspection

  payments:
    resource_identifier: https://api.example.com/payments
    allowed_scopes:
      - payments.read
      - payments.charge
    introspection_callers:
      - payments-rs-introspection

  inventory:
    resource_identifier: https://api.example.com/inventory
    allowed_scopes:
      - inventory.read
      - inventory.adjust
    introspection_callers:
      - inventory-rs-introspection
~~~

**Do not use the YAML above as a literal config file for Keycloak/Spring Authorization Server/IdentityServer** without translating it to that product's official schema. It is a policy model for understanding resource boundaries.

### 7.1. The AS checks three relationships

Before issuing a token for a resource, the AS should verify per policy:

1. **Client → resource:** is `shop-web` permitted to request an Orders token?
2. **Grant/subject → scope:** was the user or workload granted `orders.write`?
3. **Scope → resource:** does this scope belong to Orders rather than Payments?

A client registered only for Orders must not be allowed to request `resource=Payments` and receive a charge-capable token simply because it once received a scope named `write`.

### 7.2. Managing the default resource

If a client omits `resource`, the AS may apply a default audience per registration/policy. However, a broad default like `aud=["Orders","Payments","Inventory"]` is risky. Define defaults explicitly and **test** clients that omit `resource`.

Never rely on the idea that “if unspecified, the AS will infer the current API” when the AS has no knowledge of which RS will ultimately receive the request.

### 7.3. Authorizing introspection callers

The AS can allow Orders RS to introspect only Orders-related tokens, or return `active:false` if a token is not meant for that caller. In doing so, the AS provides a layer of **caller-aware authorization**. Even so, the RS still needs a clear contract:

- The introspection caller credential belongs to the right RS.
- `active:true` means the token is usable at that resource, not merely still active at the issuer.
- Whether audience is explicitly returned and whether the AS filters by caller/tenant.
- Whether this contract is tested across AS version/policy changes.

**Do not accept a wrong-audience token merely because the same AS accepted the RS's Basic authentication.** Caller authentication and token audience are two related yet separate decisions.

## 8. RFC 7662: `active:true` is not a blanket “allow every API”

An introspection request includes the token and RS authentication:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=ot_illustrative_orders_token&token_type_hint=access_token
~~~

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shop-web",
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Per RFC 7662, `active` is a required Boolean. Fields like `aud`, `iss`, `exp`, and `scope` are **optional in the response spec**, yet **may be mandatory under the application contract**. If the RS needs to validate audience from the response and the AS omits `aud`, resolve it via the AS–RS contract instead of assuming `aud=Orders`.

### 8.1. Four commonly confused responses

| AS response | What does it mean? | What must Orders/Payments do? |
| --- | --- | --- |
| HTTP 200, `active:true`, `aud=Orders` | Token is active and metadata binds it to Orders | Orders continues to scope/ACL; Payments rejects |
| HTTP 200, `active:false` | AS does not confirm token active for caller/context | Do not create principal |
| AS HTTP 401 with `invalid_client` | RS introspection credential was rejected | Fail closed, fix caller auth; do not conclude token revoked |
| AS HTTP 5xx/timeout | Cannot perform fresh verification | Fail closed, use unexpired policy cache if permitted |

**An HTTP 200 status from the introspection endpoint does not mean the token is valid**; you must read `active` accurately. And `active:true` does not bypass audience validation.

### 8.2. The AS can conceal tokens from other RS callers

Example of Orders token T1:

~~~text
Introspect as orders-rs:
    active=true
    aud=Orders

Introspect as payments-rs:
    active=false
~~~

An AS may do this to limit cross-resource introspection metadata, aligning with RFC 7662 privacy goals. However, never assume all ASs share the same caller-aware semantics; verify against the specific implementation and configuration.

### 8.3. If the AS does not return `aud`

There are two valid design approaches:

1. **Explicit binding:** require `aud` to be returned by contract; the RS compares against expected audience and rejects if missing.
2. **Caller-bound contract:** the AS is configured and tested to guarantee `active:true` **only** for tokens that RS caller is authorized to accept, even without returning `aud`; the RS relies on that guarantee along with mTLS/client auth/auditing.

Never pick approach 2 based on a single test token or an undocumented promise. Without verified evidence, if token-level policy requires `aud`, fail closed.

### 8.4. Should a wrong-audience token return 401 or 403?

If a token is **invalid for the receiving RS** due to wrong audience, it is typically handled as a **token authentication failure**, returning Bearer `invalid_token` / HTTP 401. If the token has the right audience, is active, and authenticates successfully yet **lacks scope**, return authorization denial / HTTP 403 `insufficient_scope` per RFC 6750 where appropriate.

Do not expose raw audience metadata or token details in public error responses solely for debugging.

### 8.5. Introspection cache must be partitioned per RS

If Orders caches:

~~~text
T1 -> active=true, aud=Orders, scope=orders.read
~~~

Payments must not read Orders' cache entry to skip introspection. The AS may return different responses per caller. The cache key should include trusted issuer/RS caller/expected audience/policy version in addition to a token fingerprint. Caching never “turns” an Orders token into a Payments token.

## 9. Four verification layers so an RS never accepts the wrong token

~~~mermaid
flowchart TD
    IN["Incoming Bearer token"] --> SRC["Trusted AS introspection"]
    SRC --> ACT{"active = Boolean true?"}
    ACT -->|"Không"| DENY["401 / no principal"]
    ACT -->|"Có"| IS{"iss == trusted issuer?"}
    IS -->|"Không"| DENY
    IS -->|"Có"| AUD{"aud includes exact expected API?"}
    AUD -->|"Không"| DENY
    AUD -->|"Có"| T{"now before exp; nbf OK?"}
    T -->|"Không"| DENY
    T -->|"Có"| SC{"scope/authority đủ?"}
    SC -->|"Không"| NOAUTH["403 insufficient_scope"]
    SC -->|"Có"| ACL{"Tenant/record/business ACL?"}
    ACL -->|"Không"| NOAUTH
    ACL -->|"Có"| ALLOW["Allow action"]
~~~

### 9.1. Exact audience membership

Pseudocode:

~~~text
expectedAudience = TRUSTED_CONFIG["orders.expected_aud"]
audiences = parse_verified_aud_claim(claims)

if expectedAudience not in audiences:
    reject_invalid_token()
~~~

For arrays, verify **an element equals the exact expected value**. Never use `String.contains` on serialized JSON or substring matching on a URI.

### 9.2. Issuer must be determined only from trusted config

An RS may be deployed across multiple environments:

~~~text
production issuer: https://auth.example.com
staging issuer:    https://auth.staging.example.com
~~~

Do not accept staging tokens in production because domains/paths look similar. If multiple issuers are trusted, select the AS via a secure config/issuer-routing mechanism, never opening introspection URLs from raw tokens or an `X-Issuer` header.

### 9.3. Scope is still checked at route/action level

An Orders token with:

~~~text
aud=Orders
scope=orders.read
~~~

does not automatically get `orders.write`. Likewise, a token with the right audience and `orders.write` does not automatically permit refunds if the RS requires `orders.refund` or a special policy.

### 9.4. Subject/tenant authorization requires domain data

A token with the Orders audience does not mean the user can read **any order ID**. `OrderService` must verify object ownership/tenant permissions, typically via DB queries or a business-layer policy engine. This control is distinct from OAuth audience and scope.

## 10. Spring Security: custom `OpaqueTokenIntrospector` checking audience

In Spring Security Servlet Resource Server, `BearerTokenAuthenticationFilter` extracts the Bearer token and invokes the `AuthenticationManager`. For opaque tokens, the authentication provider calls `OpaqueTokenIntrospector`, receives an `OAuth2AuthenticatedPrincipal`, and builds an `Authentication` with authorities. Only afterward do authorization rules evaluate scopes and routes.

**Proper extension point:** build a decorator around an `OpaqueTokenIntrospector` **that has already verified the token**. The decorator checks `iss`, `aud`, `exp/nbf` and returns the original principal if valid. Never construct an `Authentication` directly from headers or opaque token strings.

### 10.1. Policy of the example

Orders RS:

~~~text
trusted issuer = https://auth.example.com
expected audience = https://api.example.com/orders
delegate = remote AS introspection backed implementation
required exp claim = present, parsed to Instant
nbf = optional, but if present must not be future
scope = retained from delegate; checked at authorization stage
~~~

Payments RS configures **a different expected audience**, even though it may call the same AS:

~~~text
trusted issuer = https://auth.example.com
expected audience = https://api.example.com/payments
~~~

This is a strict contract for illustration; RFC 7662 does not require the AS to return all three fields `iss/aud/exp`. If the AS omits them, establish an AS–RS contract or caller-bound policy before writing code.

### 10.2. Java 17+ implementation

~~~java
package example.security;

import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

/**
 * Strict issuer, audience and time checks for one Resource Server.
 * The delegate is responsible for trusted AS introspection and active=true.
 */
public final class ResourceAudienceIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String trustedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public ResourceAudienceIntrospector(
            OpaqueTokenIntrospector delegate,
            String trustedIssuer,
            String expectedAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate);
        this.trustedIssuer = requireNonBlank(trustedIssuer);
        this.expectedAudience = requireNonBlank(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Never swallow AS HTTP 401/5xx/timeout or invalid-token exceptions.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Map<String, Object> claims = principal.getAttributes();
        checkIssuer(claims.get("iss"));
        checkAudience(claims.get("aud"));
        checkTime(claims.get("exp"), claims.get("nbf"));

        // Preserve verified name, attributes and SCOPE_* authorities.
        return principal;
    }

    private void checkIssuer(Object value) {
        String issuer =
            (value instanceof URI uri) ? uri.toString()
            : (value instanceof String text ? text : null);

        if (!trustedIssuer.equals(issuer)) {
            throw invalidToken();
        }
    }

    private void checkAudience(Object value) {
        if (value instanceof String single) {
            if (expectedAudience.equals(single)) return;
            throw invalidToken();
        }

        if (value instanceof Collection<?> audiences) {
            boolean correctShape =
                audiences.stream().allMatch(String.class::isInstance);
            if (correctShape && audiences.contains(expectedAudience)) return;
        }

        throw invalidToken();
    }

    private void checkTime(Object expiration, Object notBefore) {
        Instant now = clock.instant();

        // Contract: Spring delegate normalized NumericDate to Instant.
        if (!(expiration instanceof Instant exp)
                || !now.isBefore(exp)) {
            throw invalidToken();
        }

        if (notBefore != null) {
            if (!(notBefore instanceof Instant nbf)
                    || now.isBefore(nbf)) {
                throw invalidToken();
            }
        }
    }

    private static String requireNonBlank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing trusted configuration");
        }
        return value;
    }

    private static BadOpaqueTokenException invalidToken() {
        // No raw token, no subject, no introspection response in messages.
        return new BadOpaqueTokenException("Resource token policy failed");
    }
}
~~~

**Prerequisite:** `delegate.introspect(token)` must perform **authenticated introspection against a trusted AS**, verify `active`, and never return a principal for inactive tokens. If you write a mock delegate that always returns a principal, the wrapper **cannot infer whether the token is active**.

### 10.3. Why not use `principal.getAttribute("aud").toString().contains(...)`?

Many implementations normalize `aud` to `Collection<String>`; some use `String`. Converting the entire list to a String and calling `contains` can accept prefix/substring lookalikes:

~~~text
expected: https://api.example.com/orders
actual:   https://api.example.com/orders-admin
~~~

A wrongly typed JSON field (number/object/mixed array) must also be **rejected per contract**, rather than coerced into a string “to keep processing”.

### 10.4. Why return the principal unchanged without creating new authorities

The goal here is **audience verification**, not role mapping. When the principal passes audience verification, preserve:

~~~text
principal.getAuthorities():
  SCOPE_orders.read
  SCOPE_orders.write  (nếu AS cấp)
~~~

Endpoints continue using `hasAuthority("SCOPE_orders.read")` or `hasAuthority("SCOPE_orders.write")`. Do not add `ROLE_ADMIN` or `SCOPE_payments.charge` just because the expected audience matched.

### 10.5. `exp` and type conversion

RFC 7662 specifies NumericDate in **Unix seconds**. One delegate may normalize `exp` to `Instant` as shown; a custom delegate might return a `Number`. Confirm the **runtime contract** of your implementation/version and write a strict converter if needed.

Never do:

~~~java
Instant.ofEpochMilli((Long) principal.getAttribute("exp"));
~~~

because NumericDate is normally seconds, not milliseconds; wrong conversion can reject valid tokens or improperly extend lifetimes. Also never relax `now >= exp` to “compensate for clock skew” without an approved leeway policy.

## 11. Configuring each Resource Server via Spring Boot

In the **Orders RS** application, use environment-specific configuration:

~~~yaml
app:
  security:
    issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

In the **Payments RS** application:

~~~yaml
app:
  security:
    issuer: https://auth.example.com
    expected-audience: https://api.example.com/payments

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: payments-rs-introspection
          client-secret: ${PAYMENTS_RS_INTROSPECTION_SECRET}
~~~

These are **two configurations for two separate services**, not two YAML blocks placed in one app to enable two RS callers. `app.security.*` are illustrative properties **that must be bound/used by custom code**, not Spring's built-in audience validator.

### 11.1. Wiring the custom introspector

Orders example (Payments swaps audience/client credentials):

~~~java
import java.time.Clock;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class AudienceSecurityConfiguration {

    @Bean
    Clock tokenValidationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String rsSecret,
            @Value("${app.security.issuer}") String trustedIssuer,
            @Value("${app.security.expected-audience}") String audience,
            Clock tokenValidationClock) {

        OpaqueTokenIntrospector remote = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsSecret)
            .build();

        return new ResourceAudienceIntrospector(
            remote, trustedIssuer, audience, tokenValidationClock);
    }
}
~~~

The builder API example applies to **Spring Security versions supporting** `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)`. In other versions, implementations/constructors may differ; check that version's documentation. Use TLS and secure credential management for AS callers; never hardcode production secrets.

### 11.2. Authentication first, then authorization

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/orders/**")
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ minh họa cho API thuần Bearer header, không dùng cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Note:** routes, CSRF/session, CORS, error handling, and fallback chains must match the real application model; a `SecurityFilterChain` with `securityMatcher("/api/orders/**")` **does not protect other routes** if no chain matches them. Include a fail-closed fallback policy. Do not disable CSRF for a session/cookie web UI merely because another API uses Bearer tokens.

### 11.3. Is the introspector bean actually being used?

An `OpaqueTokenIntrospector` bean normally replaces Boot's auto-configured introspector, yet `SecurityFilterChain`/DSL config can also override a specific instance. **Integration tests must prove the Orders chain invokes the right expected-audience validator**, not merely that the bean exists in the `ApplicationContext`.

### 11.4. Do not derive audience from the `Host` header

Anti-pattern:

~~~java
String expectedAudience = "https://" + request.getHeader("Host");
~~~

Clients or reverse proxies can manipulate Host/Forwarded headers if trust boundaries are misconfigured. `expectedAudience` must be a **fixed value from trusted application config** (or selected from a trusted list by controlled routing rules).

## 12. What must the AS–RS contract specify?

A sample contract document:

| Field/condition | Orders | Payments |
| --- | --- | --- |
| Trusted AS issuer | `https://auth.example.com` | Same issuer if policy permits |
| Expected audience | `https://api.example.com/orders` | `https://api.example.com/payments` |
| Introspection caller | `orders-rs-introspection` | `payments-rs-introspection` |
| Token state | `active:Boolean` | `active:Boolean` |
| Expiry | `exp` required per contract | `exp` required |
| Scopes | `orders.read/write` | `payments.read/charge` |
| Token type | Opaque access token | Opaque access token |
| Cache policy | Short positive TTL if approved | No-cache/very-short depending on risk |
| Sender constraint | Per endpoint policy | Can mandate mTLS/DPoP |
| Failure policy | Fail closed | Fail closed |
| Audit | Do not log raw token | Do not log raw token |

### 12.1. Who owns what?

- **AS team:** resource registration, minting tokens with the right audience, caller authentication/authorization, introspection response contract, expiry/revocation.
- **RS team:** expected audience from trusted config, metadata validation, enforcing scope/tenant ACLs, cache boundaries, error handling.
- **Client team:** requesting tokens for the right resource, never sending Orders tokens to Payments, keeping Bearer credentials safe, refreshing per grant.
- **Gateway/platform:** routing to the right service, not leaking Authorization headers, propagating internal identity per contract, and preserving DPoP/mTLS request proofs.
- **Security/SRE:** policy review, cross-RS tests, credential rotation, AS HA/revocation SLOs, and incident response.

### 12.2. Audience migration is not just “changing a string”

If Orders changes its identifier:

~~~text
old: https://api.example.com/orders
new: urn:example:commerce:orders
~~~

The AS, clients, RS validator, token issuance, cache keys, gateway/BFF, and auditing must stay synchronized. If temporarily **accepting both old and new audiences**, enforce a clear sunset schedule and privilege reduction; never leave legacy tokens open indefinitely or accept uncontrolled wildcards.

### 12.3. Distinguishing the RFC from AS extensions

RFC 7662 allows optional metadata. An AS may return `resource_id`, `tenant_id`, `permissions`, or a custom `token_type`; the RS should consume them only when the AS–RS contract defines explicit provenance, schema, version, and semantics. Never map arbitrary custom fields into Spring authorities simply because JSON came from the AS.

## 13. API Gateway: shared path prefix does not mean shared audience

A gateway often serves one hostname for multiple APIs:

~~~mermaid
flowchart LR
    CLIENT["OAuth client"] --> GW["Gateway: api.example.com"]
    GW -->|"path /api/orders/**"| O["Orders RS"]
    GW -->|"path /api/payments/**"| P["Payments RS"]
    GW -->|"path /api/inventory/**"| I["Inventory RS"]
    O -. "Validate aud=Orders" .-> AS["AS introspection"]
    P -. "Validate aud=Payments" .-> AS
    I -. "Validate aud=Inventory" .-> AS
~~~

**Gateway route prefix** determines the HTTP destination. **Audience** determines which resource a token may be used at. The two mappings are related but are not the same check.

### 13.1. Gateway forwarding the Bearer token as-is

With a transparent gateway:

~~~text
Client --T_orders--> Gateway --T_orders--> Orders
~~~

Orders must verify `T_orders` itself, or have an explicit trust contract for gateway authentication. The gateway must never forward `T_orders` to Payments when misrouted or when a client attempts to call `/api/payments/**` with an Orders token.

If the gateway introspects tokens, treat it as a **Resource Server / policy enforcement point** with designed scopes and audiences, never trusting a `gatewayAuthenticated=true` flag from a client-supplied header.

### 13.2. “The Gateway already checked it” is a dangerous assumption

A downstream service that skips audience checks because:

~~~text
Gateway always validates tokens.
~~~

can be exploited if:

- The internal service is reachable directly from another network path.
- A new route on the gateway lacks policy.
- `X-User`/`X-Roles` headers are spoofed by a client.
- The gateway checks only whether the token is active, not its audience.
- A gateway route rewrite mistakenly sends Orders traffic to Payments.
- A job or service-to-service caller bypasses the gateway.

**Gateway-issued trusted identity assertions** can be used to avoid downstream introspection, provided the assertion is signed/authenticated, audience- and time-bounded, backed by mTLS/network isolation, and verified at each service; **never treat plain-text headers as proof**.

### 13.3. Gateway selecting expected audience by route

A sample policy:

~~~yaml
# PSEUDOCONFIG - không phải cấu hình gateway product cụ thể.
routes:
  - path: /api/orders/**
    backend: orders-service
    expected_audience: https://api.example.com/orders
  - path: /api/payments/**
    backend: payments-service
    expected_audience: https://api.example.com/payments
~~~

If the gateway enforces audience, it must select the expected audience from a **trusted route registry**, never from the caller's token or an `X-Expected-Audience` header. Backend RSs still need to protect their own access paths according to the threat model.

### 13.4. CORS and audience are two separate layers

Browser origin `https://shop.example.com` may be allowed to call both Orders and Payments. CORS only states whether a browser can read cross-origin responses under origin policy; it does **not** prove an access token has a valid audience. A `curl` client is not restricted by browser CORS, yet the RS must still check token/audience/authorization.

## 14. Service-to-service: why not forward the raw token?

Consider the flow:

~~~text
shop-web --T_orders--> Orders
Orders --???--> Payments (để trừ tiền)
~~~

Token `T_orders` was issued for Orders, so it **is not automatically authorized** to be sent to Payments. If Orders forwards the raw token to Payments:

1. Payments may reject it, breaking the integration (as policy intends).
2. Payments may be misconfigured to accept active Orders tokens, creating **cross-resource privilege escalation**.

### 14.1. Two different service-to-service cases

| Business operation | Authorized principal | Appropriate token approach |
| --- | --- | --- |
| Orders syncs Inventory stock as a workload | Orders service | Client Credentials token for Inventory with narrow scopes |
| Orders calls Payments on behalf of a buying user | User + Orders service, per policy | On-behalf-of / token exchange if supported by AS and API |
| Inventory audit batch job calls Inventory | Batch workload | Job's Client Credentials with `aud=Inventory` |
| Web client calls Payments directly | User/client | Dedicated token with `aud=Payments` if AS permits |

Never use a user token with the Orders audience as a **service identity token** when calling downstream services. Never fake “on behalf of user” using an `X-User-ID` header without a Payments trust contract.

### 14.2. Client Credentials for downstream calls

If Orders performs a technical task independent of a user, it can request:

~~~http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-service-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.com%2Finventory&scope=inventory.adjust
~~~

The AS must verify the workload client holds scope `inventory.adjust` and the Inventory resource. The returned token targets Inventory; Inventory verifies the exact audience. Never accidentally reuse the **Orders RS introspection caller** credential as a workload client identity; the two registrations have different purposes and permissions.

### 14.3. Propagating identity when downstream needs user context

If Payments must know whether `user-42` is authorized to charge, a service-only token may be insufficient. Options include:

- An on-behalf-of token from the AS with trusted subject/actor delegation.
- A signed, audience-restricted gateway/service assertion.
- Verified application-level transaction intent and authorization at Payments.

**Do not decide based solely on convenience.** If token exchange is unsupported, design a proper authorization mechanism instead of downgrading audience checks.

### 14.4. There is no “internal network = trusted audience”

Kubernetes namespaces, service meshes, or private VPCs reduce certain network risks but do not turn an Orders token into a Payments token. Zero-trust service-to-service communication must verify workload identity, audience, scopes/permissions, and request context based on risk.

## 15. Token Exchange (RFC 8693): switching tokens to a new audience via the AS

**OAuth 2.0 Token Exchange (RFC 8693)** defines how an AS can issue a new token based on an input token and controlled delegation/impersonation requests.

An AS-permitted flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shop-web
    participant O as Orders RS
    participant AS as AS with Token Exchange
    participant P as Payments RS
    C->>O: T_orders (aud=Orders)
    O->>O: Verify T_orders for Orders
    O->>AS: Token exchange (subject_token=T_orders, audience=Payments)
    AS->>AS: Check client delegation/subject/scope policy
    AS-->>O: T_payments (aud=Payments, reduced scopes)
    O->>P: Bearer T_payments
    P->>AS: Introspect as Payments caller
    AS-->>P: active=true, aud=Payments, permitted scope
    P-->>O: Authorized result
~~~

### 15.1. Illustrative HTTP token exchange

~~~http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-service-exchange-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=ot_illustrative_orders_token
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=https%3A%2F%2Fapi.example.com%2Fpayments
&scope=payments.charge
~~~

Form parameters are wrapped for readability; real requests must be properly encoded. `audience` in token exchange is an RFC 8693 parameter, whereas `resource` is an RFC 8707 parameter; an AS may support one or both and requires an explicit contract.

### 15.2. Exchange does not grant power to “turn anything into Payments”

The AS must decide:

- Is `orders-service` permitted to request an exchange for Payments?
- Do `T_orders`'s subject/client/grant authorize this action?
- Does the requested scope `payments.charge` exceed the original grant or policy?
- What lifetime/binding/actor semantics does the new token carry?
- Do events, audits, and revocation of the original token affect the exchanged token?

**Exchange is not modifying `aud` by editing JSON**. Never legitimize cross-audience requests by forging opaque strings or copying metadata inside an RS.

### 15.3. Subject and actor must be understood separately

A token exchange can carry semantics such as:

~~~text
sub: user-42
actor/client: orders-service
aud: Payments
scope: payments.charge
~~~

Real profiles may use `act` or AS-specific metadata. Payments must know which workload, tenant, and transaction it is accepting **delegated authority** for. Never conflate the actor with the user or break the audit chain.

### 15.4. Not every AS supports token exchange

If the AS returns `unsupported_grant_type`, `invalid_target`, or `invalid_scope`, resolve the registration/policy. **Never fall back to forwarding the Orders token to Payments**.

### 15.5. Protecting the new token

- Do not log raw access tokens.
- Do not place tokens in URLs.
- Do not send them to services outside their audience.
- Store them in bounded memory/secret storage.
- Restrict TTL/scopes and handle revocation per policy.
- Never cache exchange results indefinitely by subject alone; keys must bind delegation context and lifetime.

## 16. Multi-audience tokens: when does one token have multiple `aud` values?

An access token can list multiple audiences if the AS profile allows it:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ],
  "scope": "orders.read reports.read"
}
~~~

This is **not inherently an invalid token**: Orders verifies the Orders audience, and Reports verifies the Reports audience. However, consider the risks:

- A token leaked at one RS can be replayed at the second RS.
- Combined scopes can be misinterpreted when APIs use similar names.
- Revocation or incidents affect multiple APIs simultaneously.
- Positive cache state must still be partitioned by **RS caller/context** despite identical token text.
- Token delegation across multiple resources easily obscures actor/client permissions.

### 16.1. Checking audience membership does not grant all scopes

~~~text
Token aud = [Orders, Reports]
Token scope = [orders.read, reports.read]

At Orders:
  aud includes Orders -> PASS
  require SCOPE_orders.read -> PASS
  require SCOPE_orders.delete -> FAIL

At Reports:
  aud includes Reports -> PASS
  require SCOPE_reports.read -> PASS
  require SCOPE_reports.export -> FAIL
~~~

Never map an arbitrary scope like `read` to read access across all resources. Audience is the **resource boundary**; scope is the **action permission** inside that boundary.

### 16.2. When to consider multi-audience tokens?

Only when there is:

1. A clear business need that separate tokens cannot reasonably solve.
2. AS policy constraining each resource and scope.
3. A risk assessment accepting the token theft blast radius.
4. Introspection caller authorization that does not leak out-of-scope metadata.
5. Revocation/expiry/invalidation with SLOs suitable for **all audiences**.
6. Independent audience and authorization checks at each RS.

If two APIs handle sensitive payments and user PII, **prefer separate per-audience tokens** instead of merging them just to reduce token requests.

### 16.3. “aud=*” and homemade wildcards

A token with:

~~~json
{"active": true, "aud": ["*"]}
~~~

should not be treated by an RS as valid for all resources unless a thoroughly reviewed profile defines that semantics; for per-API audiences, **reject wildcards** and validate exact identifiers. Never use patterns like `api.example.com/**` in place of resource registration.

### 16.4. Resource identifiers are not regexes

If the AS returns:

~~~text
aud=["urn:example:api:orders.*"]
~~~

the RS must not interpret regexes. Audience must be verified under agreed semantics, typically **exact identifier strings**, never client-supplied patterns.

## 17. Tenant, issuer, and environment must not be conflated with audience

### 17.1. One audience can serve multiple tenants

Multi-tenant Orders:

~~~text
aud=Orders
sub=user-42
tenant_id=tenant-A
scope=orders.read
~~~

Audience states that the token is for Orders; it **does not state** that the user may read every order in `tenant-A` or `tenant-B`. Tenant binding and record ACLs must be checked at the business layer. If `tenant_id` is issued by the AS, ensure trusted schema/provenance; never treat a client-claimed `X-Tenant-ID` as authorization.

### 17.2. Same subject across multiple issuers

~~~text
Issuer A: sub=user-42, aud=Orders
Issuer B: sub=user-42, aud=Orders
~~~

These may be two completely different people. Never cache identity/roles solely by `sub` or `aud`. Context must include trusted issuer/realm/tenant or a managed identity mapping.

### 17.3. One service accepting multiple issuers

If Orders legitimately accepts tokens from Commerce AS and Partner AS, it needs:

- A fixed list of trusted issuers.
- A trustworthy mechanism to pick the AS/validator, never following arbitrary client-supplied URIs.
- Per-issuer audience mapping if identifiers differ.
- Allowlisted scope/role normalization.
- Cache partitioning by issuer/RS caller/policy.
- Negative tests for unknown tokens and issuer confusion.

With opaque tokens, **you cannot read a trusted issuer from the token string** to dynamically build an introspection URL. If multi-issuer routing is needed, use a trusted token routing registry, dedicated endpoints, or an explicitly designed AS/RS mechanism.

### 17.4. Production and staging

A staging token may have `aud=Orders` yet a different staging issuer; the production RS must reject it under trusted-issuer policy. If the same issuer serves both environments, the AS needs sufficiently isolated resource identifiers, client registrations, keys/secrets, and network boundaries to prevent replay.

### 17.5. Splitting/merging API domains

When the Orders API is split into Orders-Read and Orders-Write RSs:

~~~text
old: urn:example:api:orders
new: urn:example:api:orders-read
new: urn:example:api:orders-write
~~~

Do not automatically grant legacy access tokens both new audiences. You need a migration policy, AS resource registration, issuance updates, client acquisition logic, token lifetimes, and a sunset plan.

## 18. Audience and sender-constrained tokens: two distinct defense layers

A stolen token with the Orders audience can still be replayed at Orders if it is a **plain Bearer token**. Audience limits the **destination**, not whether the **sender holds the key**.

### 18.1. DPoP

With DPoP (RFC 9449), the AS may return metadata:

~~~json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "thumbprint-of-client-public-key"}
}
~~~

Orders must verify the request's DPoP proof: signature, key binding, HTTP method, effective URI, timestamp, and replay/nonces per profile. Reading `cnf.jkt` and `aud` in the introspection response alone **does not verify the request's DPoP proof**.

### 18.2. mTLS-bound tokens

With RFC 8705, `cnf.x5t#S256` metadata can bind a token to a client certificate. The RS must compare the verified peer certificate thumbprint and secure the TLS termination/proxy trust path. A valid Orders audience with a mismatched cert must still be rejected.

### 18.3. Verify proof on every request, even on cache HIT

An RS may cache positive introspection results within a hard TTL, yet **must never cache “the client once proved valid DPoP/mTLS” to skip proof verification on later requests**. Audience check + sender constraint + ACL are independent conditions.

### 18.4. Gateway termination

If a gateway terminates TLS/DPoP and forwards requests to backends, backends need verified **trusted assertion/proof propagation**; never trust an `X-Cert-Thumbprint` header that an Internet client could set. For DPoP, URI/method may be rewritten by proxies; implement canonical request target handling per a trusted RFC/profile.

## 19. Introspection caching with multiple Resource Servers

Caching avoids calling the AS on every request, yet easily breaks **audience isolation** if cache keys and values lack proper context.

### 19.1. Mistake: caching solely by token text

~~~text
SharedCache[SHA256(T1)] = {
    active: true,
    aud: ["Orders"],
    scope: ["orders.read"]
}

Orders cache HIT   -> looks fine
Payments cache HIT -> mistakenly reuses Orders decision
~~~

If Payments checks only `active:true` without checking audience, Orders tokens can be misused. Even if Payments checks audience after lookup, **exposing caller-specific metadata to another service** creates a privacy concern.

### 19.2. Cache key with trusted resource context

~~~text
key = (
    trusted_issuer_id,
    authenticated_rs_introspection_caller_id,
    expected_audience,
    trusted_tenant_partition_if_needed,
    token_validation_policy_version,
    HMAC_SHA256(cache_fingerprint_key, raw_token)
)
~~~

Key fields **must not come directly from untrusted requests/headers**. The RS caller ID differs from the token's `client_id`. An HMAC-keyed fingerprint avoids exposing raw Bearer tokens in cache keys/logs; the HMAC key is not the AS client secret.

### 19.3. Proper ordering of validators and cache

~~~text
BearerTokenAuthenticationFilter
   -> CachingIntrospector(
        AudienceAndIssuerValidatingIntrospector(
          Remote AS Introspection
        ))
   -> cached verified principal with aud/issuer/exp policy
   -> AuthorizationFilter
   -> Business ACL
~~~

**On a cache HIT, the entry must have already passed all token-level policies of that exact RS**. Whenever the policy validator changes, version or invalidate cached entries.

### 19.4. Hard TTL must not exceed `exp`

RFC 7662 requires that when a response includes `exp`, **do not cache past that timestamp**.

\[
TTL = \max\big(0,\ \min(TTL_{\rm policy},\ exp-now-\delta)\big)
\]

Where `δ` is a clock/latency safety margin. Example:

~~~text
max_positive_TTL = 15s
exp-now = 8s
margin = 2s

effective_TTL = 6s
~~~

**Do not use sliding TTLs** that let a token live longer under continuous requests. If the AS–RS contract omits `exp` yet the RS needs expiry, never cache `active:true` indefinitely.

### 19.5. Revocation propagation

~~~text
10:00:00 Orders cache: T1 active=true, aud=Orders, TTL 15s.
10:00:05 AS revoke T1.
10:00:06 AS fresh introspection -> active=false.
10:00:10 Orders cache may still return old active=true.
10:00:15 Orders cache expires, fresh introspection -> inactive.
~~~

**AS revoked** is not the same as **every RS stopped accepting the token**. Multiple pods/regions have independent expiration/invalidation timing, and AS replicas have replication lag. For Payments charge/refund endpoints, use no-cache or a very short TTL, event invalidation, or fresh checks per SLO.

### 19.6. Shared cache between Orders and Payments?

The **same Redis cluster** can serve as shared infrastructure, provided:

- Redis ACLs/namespaces restrict which RS can read/write which entries.
- Keys/values are partitioned by audience/caller/issuer.
- Orders cannot read Payments metadata without authorization.
- Cached principals are never used outside their verified context.
- Invalidations on revocation or token policy changes reach the right consumers.
- Cached values are bounded and omit raw tokens or unnecessary PII.

**Shared cache infrastructure does not mean shared trust decisions**.

### 19.7. AS errors must never be cached as inactive

AS HTTP 401/403 (RS caller credentials/authorization), AS 429/5xx, or timeouts **are not** valid `active:false` responses. Never negative-cache these errors as revoked tokens, and never allow requests simply because of an AS outage.

## 20. High availability, fail closed, and multi-API incidents

When all Resource Servers call one AS, an AS outage can impact multiple APIs. Audience isolation must still hold in degraded mode.

### 20.1. Scenario matrix

| Condition | Orders | Payments |
| --- | --- | --- |
| AS up, valid aud token | Verify token, scope/ACL | Verify token, scope/ACL |
| AS up, Orders token calls Payments | Not applicable | **Reject wrong audience** |
| AS down, uncached new token | Fail closed | Fail closed |
| AS down, unexpired positive cache | May serve per policy | May reject under no-cache policy |
| AS down, positive cache past hard TTL | Fail closed | Fail closed |
| AS HTTP 401 due to wrong caller secret | Integration failure | Verify separate credentials |
| AS returns `active:false` | Invalid token | Invalid token |
| Right aud token, missing scope | 403 authorization | 403 authorization |

### 20.2. Client errors do not need to leak token metadata

Wrong audience:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
Cache-Control: no-store
~~~

Missing scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="payments-api", error="insufficient_scope", scope="payments.charge"
Cache-Control: no-store
~~~

AS unavailable with no valid cache:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
~~~

**503 is an illustrative error contract**, not guaranteed automatic mapping by Spring Security on AS timeouts. Configure and integration-test explicit exception translation. Never include audience/token details in public errors unnecessarily.

### 20.3. Rotate introspection credentials separately per RS

~~~text
Orders RS caller: orders-rs-introspection
Payments RS caller: payments-rs-introspection
~~~

Never share one static Basic secret across all RSs for simplicity; if leaked at Orders, an attacker could introspect at Payments (depending on AS policy). Use distinct caller identities, least privilege, secret/cert rotation, and auditing.

### 20.4. Rate limiting and load shedding

Attackers sending random tokens to multiple APIs can trigger an introspection storm. Enforce per-RS rate limits, AS caller quotas, bounded concurrency, and retries. Per-token negative caching helps little if tokens do not repeat. Under overload, fail closed with the proper error category; never drop audience checks to save latency.

### 20.5. AS replication lag

If AS region A knows about a revocation while B does not yet, an RS may receive `active:true` from B after revocation. Even an RS caching with the right audience can retain stale state. **Issuer + audience do not replace AS token state consistency**. Test revocation SLOs across AS replicas and RS regions.

### 20.6. User/tenant permission changes

A user loses `payments.charge` or tenant membership after a token was issued. If the AS returns an older scope/role snapshot, the RS still sees an active token with the right audience. Use refresh/revocation or live ACL checks; never treat audience as proof of current financial permissions.

## 21. Observability: measuring audience errors and classifying causes

With multiple Resource Servers, logs and metrics must reveal why a token was rejected **without exposing the raw access token**.

### 21.1. Illustrative structured log

~~~json
{
  "event": "oauth.resource_token_validation",
  "resource_server": "payments-api",
  "trusted_issuer_id": "commerce-as",
  "expected_audience_id": "payments",
  "result": "rejected",
  "reason_code": "AUDIENCE_MISMATCH",
  "request_id": "req-71"
}
~~~

Logs may record approved resource identifiers/issuer IDs, yet **must not record** token text, Basic secrets, full introspection responses, or unnecessary user PII.

### 21.2. Never log raw credentials/metadata

~~~text
Authorization: Bearer ot_live_secret
Authorization: Basic base64(realClientId:realSecret)
POST /introspect body=token=ot_live_secret
principal.getAttributes() -> all subjects/roles/tenant IDs
DPoP proof JWT
~~~

AS responses may contain `sub`, username, email, roles, tenant, and client ID. Enforce dedicated IAM/retention/redaction for security audits rather than dumping them into application logs/APM.

### 21.3. Suggested metrics

| Metric | Purpose |
| --- | --- |
| `resource_token_validation_total{rs,result}` | Accepted/rejected per RS |
| `audience_mismatch_total{rs}` | Detect cross-API token misuse |
| `issuer_mismatch_total{rs}` | Wrong issuer/environment |
| `introspection_result_total{rs,result}` | Active/inactive without mixing AS errors |
| `introspection_upstream_status_total{rs,status}` | AS 401/403/429/5xx |
| `introspection_latency_seconds{rs}` | Measure AS p95/p99 |
| `introspection_cache_hit_ratio{rs}` | Cache context and staleness |
| `cross_resource_replay_attempts_total{rs}` | Wrong-resource tokens (sanitized) |
| `resource_token_exchange_total{target,result}` | Track token exchange |
| `revocation_visibility_lag_seconds{rs}` | Propagation lag after revocation |

These are **suggested metric names**, not all auto-generated by Spring. Labels use categories/service IDs, never raw tokens, subjects, emails, or per-request token fingerprints.

### 21.4. Symptoms and where to investigate

| Symptom | Check |
| --- | --- |
| Payments 401 when using Orders token | Expected: audience mismatch |
| Payments 403 even though `aud=Payments` | Missing scope or ACL |
| All RSs 401 after deployment | AS caller credentials, endpoint, truststore, clock, validator |
| Only Orders 401 after credential rotation | Orders introspection caller differs from Payments |
| Gateway 200 yet backend 401 | Gateway/RS trust contract and audience |
| Token exchange fails | AS delegation policy, requested scope/audience, grant support |
| Still 200 after revocation | Cache TTL/invalidation/AS replication |

### 21.5. Never fix 401 by disabling the audience validator

A developer sees Orders tokens getting 401 at Payments and replaces it with:

~~~text
if (active) allow; // bỏ aud check
~~~

This masks the symptom by breaking the security control. The proper fix: **request/exchange a token with the Payments audience**, or fix misconfigured AS/RS resource registrations, then add a regression test.

## 22. Unit and integration tests for the audience validator

Good tests must verify **the right audience at each RS**, not merely that a token is active.

### 22.1. Unit test with a fake delegate

JUnit 5, Java 17+ example testing `ResourceAudienceIntrospector` from Section 10:

~~~java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class ResourceAudienceIntrospectorTest {
    private static final String ISS = "https://auth.example.com";
    private static final String ORDERS = "https://api.example.com/orders";
    private static final String PAYMENTS = "https://api.example.com/payments";
    private static final Instant NOW =
        Instant.parse("2030-01-01T12:00:00Z");

    private final Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);

    private Map<String, Object> claims(Object audience) {
        Map<String, Object> claims = new HashMap<>();
        claims.put("iss", ISS);
        claims.put("aud", audience);
        claims.put("exp", NOW.plusSeconds(60));
        claims.put("sub", "user-42");
        return claims;
    }

    private ResourceAudienceIntrospector wrap(
            String expectedAudience, Map<String, Object> attrs) {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                attrs,
                List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
        return new ResourceAudienceIntrospector(
            delegate, ISS, expectedAudience, clock);
    }

    @Test
    void acceptsOrdersAudienceAsSingleString() {
        var principal = wrap(ORDERS, claims(ORDERS))
            .introspect("synthetic-T1");
        assertNotNull(principal);
        assertTrue(principal.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders.read".equals(a.getAuthority())));
    }

    @Test
    void acceptsOrdersWhenArrayContainsExactAudience() {
        assertNotNull(
            wrap(ORDERS, claims(List.of(ORDERS, PAYMENTS)))
                .introspect("synthetic-T2"));
    }

    @Test
    void rejectsOrdersTokenAtPayments() {
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(PAYMENTS, claims(List.of(ORDERS)))
                .introspect("synthetic-T1"));
    }

    @Test
    void rejectsAudienceSubstringCollision() {
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(ORDERS,
                claims("https://api.example.com/orders-admin"))
                .introspect("synthetic-T3"));
    }

    @Test
    void rejectsMissingAudience() {
        var attrs = claims(ORDERS);
        attrs.remove("aud");
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(ORDERS, attrs).introspect("synthetic-T4"));
    }

    @Test
    void rejectsExpiredToken() {
        var attrs = claims(ORDERS);
        attrs.put("exp", NOW);
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(ORDERS, attrs).introspect("synthetic-T5"));
    }

    @Test
    void preservesOriginalScopeAuthority() {
        var principal = wrap(ORDERS, claims(ORDERS))
            .introspect("synthetic-T6");
        assertEquals("user-42", principal.getName());
        assertTrue(principal.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders.read".equals(a.getAuthority())));
    }
}
~~~

**Limitation:** the fake delegate always returns a principal without querying a real AS or checking `active`. The test proves only the wrapper's token-level policy. Running it requires compatible JUnit 5 and Spring Security dependencies.

### 22.2. Real integration test with a mock AS

~~~text
Given:
  Mock AS authenticates orders-rs-introspection-test.
  Orders RS points to mock introspection URI.
  T_ORDERS  -> HTTP 200, active=true, aud=Orders, scope=orders.read.
  T_PAY     -> HTTP 200, active=true, aud=Payments, scope=payments.read.
  T_REVOKED -> HTTP 200, active=false.

When:
  GET /api/orders/123 with Bearer T_ORDERS.
Then:
  audience validation PASS, authorization proceeds to business ACL.

When:
  GET /api/orders/123 with Bearer T_PAY.
Then:
  HTTP 401 invalid_token; controller not executed.

When:
  GET /api/orders/123 with Bearer T_REVOKED.
Then:
  HTTP 401 invalid_token; no trusted Authentication.
~~~

Integration tests must prove the **custom bean is actually used by `SecurityFilterChain`**. Asserting `getBean(ResourceAudienceIntrospector.class)` alone does not prove HTTP requests pass through the validator.

### 22.3. Testing 401 vs. 403

~~~text
T_ORDERS_READ:
  active=true, aud=Orders, scope=orders.read

GET /api/orders/123 with T_ORDERS_READ   -> ACL checks
POST /api/orders/123 with T_ORDERS_READ  -> 403 insufficient_scope
GET /api/payments/123 with T_ORDERS_READ -> 401 wrong audience
~~~

A business GET may return 404/403 if the order does not belong to the user; authentication/authorization tests can use a mock controller/service for isolation.

### 22.4. Testing AS caller-scoped introspection

~~~text
Orders caller introspects T_ORDERS:
    active=true, aud=Orders

Payments caller introspects T_ORDERS:
    active=false
~~~

This test proves **AS caller policy**. You still need to test that the RS does not bypass `aud` when the AS returns `active=true` with the wrong `aud`, if an explicit-aud contract is chosen.

### 22.5. Testing client token issuance

~~~text
shop-web asks resource=Orders scope=orders.read
    -> AS issues Orders token.

shop-web asks resource=Payments scope=payments.charge
    -> AS applies client/user permission policy.

shop-web asks resource=unknown resource URI
    -> AS denies, not mint wildcard audience token.

shop-web omits resource
    -> AS default audience is explicit and reviewed.
~~~

Client acquisition does not replace RS validation; both **issuance** and **acceptance** must be tested.

### 22.6. Testing gateway routing

If the gateway routes `/api/orders/**` to Orders:

- The gateway never changes expected audience based on client-set headers.
- Direct calls to the Orders backend remain protected.
- Payments never accepts Orders tokens even through the gateway.
- DPoP/mTLS-bound proofs are verified under the proxy trust contract.
- `Authorization` headers never appear in access logs/proxy tracing.

### 22.7. Testing service-to-service/token exchange

~~~text
Given:
  T_orders valid for Orders, not Payments.

When:
  Orders forwards T_orders directly to Payments.
Then:
  Payments rejects.

When:
  Orders exchanges T_orders at AS for T_payments,
  and AS delegation policy allows it.
Then:
  T_payments has Payments audience and narrow scope.
  Payments accepts only after own validation/ACL.

When:
  AS denies exchange.
Then:
  Orders must not fall back to forwarding T_orders.
~~~

### 22.8. Testing normalized metadata

Spring `OpaqueTokenIntrospector` can return `aud` as `String`/`Collection` and `exp` as `Instant` depending on the delegate. Test **exact runtime types**. If the AS/formatter changes schema, the validator must fail closed/alert instead of coercing Numbers/objects into audiences.

## 23. Case study: e-commerce platform with four Resource Servers

### 23.1. Context

A system comprises:

- **Commerce AS** authenticating OAuth clients and managing opaque access token state.
- **Orders** reading/creating orders, audience `urn:example:api:orders`.
- **Payments** viewing/executing charges, audience `urn:example:api:payments`.
- **Inventory** reading/adjusting stock, audience `urn:example:api:inventory`.
- **Reports** reading/exporting reports, audience `urn:example:api:reports`.
- **Gateway** routing requests without turning Orders tokens into Payments tokens.
- **shop-web** as the OAuth client, and **orders-service** as the backend workload.

This is a simulated system. Token IDs/subjects/timestamps are illustrative; if copied into tests at another time, generate valid future expirations.

### A. User reads Orders with an Orders token

Client requests:

~~~text
resource = urn:example:api:orders
scope = orders.read
~~~

AS issues `T_orders`. Orders introspection response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["urn:example:api:orders"],
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Orders checks active/issuer/aud/time/scope, then ACL checks that `user-42` can read order 123. **Having the right audience does not skip ACLs**.

### B. User sends `T_orders` to call Payments

~~~http
POST /api/payments/charge HTTP/1.1
Authorization: Bearer T_orders
~~~

Payments' expected audience is `urn:example:api:payments`. If the AS returns `active=true` with `aud=Orders`, Payments must return **401 `invalid_token`** or the corresponding token-level rejection. Never report “insufficient scope” as the sole cause when resource binding itself is wrong.

### C. Caller-aware AS returns inactive for Payments

~~~text
Orders caller introspects T_orders:
  active=true, aud=Orders

Payments caller introspects T_orders:
  active=false
~~~

The AS protects cross-resource metadata. Payments does not need to know which order or user the token belongs to; it simply **must not create an `Authentication`**. Never dump raw responses into logs to deduce why a token was inactive.

### D. Payments token has right audience but lacks `payments.charge`

~~~json
{
  "active": true,
  "aud": ["urn:example:api:payments"],
  "scope": "payments.read"
}
~~~

Assume other issuer/time claims are valid. The token is a valid candidate for Payments, yet the POST charge route requires `SCOPE_payments.charge`. Under the proper rule, return **403 `insufficient_scope`** without revoking the entire token.

### E. Multi-audience token with Orders and Reports

~~~json
{
  "active": true,
  "aud": [
    "urn:example:api:orders",
    "urn:example:api:reports"
  ],
  "scope": "orders.read reports.read"
}
~~~

Orders may accept if AS policy permits and scope is sufficient; Reports likewise. Payments rejects. **Do not treat an `aud` array as a wildcard**; having Reports does not authorize `reports.export`.

### F. Client sends an arbitrary resource indicator

Client is registered only for Orders yet sends:

~~~text
resource = urn:example:api:payments
scope = payments.charge
~~~

The AS enforces client/resource/grant policy and refuses to issue a charge token just because the request contains a valid URI. When denied, **do not fall back to issuing an all-audience token** to avoid client errors.

### G. Orders calls Inventory as a service workload

Orders processes an order and needs to decrement stock. Do not forward user `T_orders` to Inventory.

Proper approach:

~~~text
orders-service obtains client-credentials token:
  aud = Inventory
  scope = inventory.adjust

Inventory introspects/validates token:
  client_id=orders-service
  aud=Inventory
  scope=inventory.adjust

Inventory performs domain inventory check.
~~~

This is the workload's authority, never turning the workload into `user-42` or granting extra financial privileges.

### H. Orders calls Payments on behalf of the user

If policy requires user context, Orders can request a token exchange:

~~~text
subject_token = T_orders
audience = Payments
scope = payments.charge
~~~

The AS checks delegation/client/user policy and issues `T_payments` or rejects. Orders sends only the token issued by the AS for Payments; **never mutate `aud` inside an opaque token in code**.

### I. Gateway misroutes Payments to Orders

Client sends `T_payments` to `/api/payments/charge`, yet the gateway misroutes it to Orders. If Orders validates `aud` itself, it rejects `T_payments`, mitigating route confusion. If Orders merely trusts `X-Authenticated: true` from the gateway, the failure can be severe.

### J. Shared Redis cache without audience partitioning

Orders caches `T_orders→active:true`, and Payments looks up the same key `hash(T_orders)` and uses the cached principal. This is a cross-RS cache isolation failure. Fix the key to include issuer/RS caller/audience/policy and protect Redis access. **Never share decisions solely because token text matches**.

### K. AS revokes while Orders positive cache is still valid

The AS revokes `T_orders`, yet Orders' cache entry has 15 seconds remaining. The token may be accepted during the policy-defined stale window. Hard TTLs, invalidation, and revocation SLOs are needed; sensitive export endpoints may require fresh checks.

### L. Clock skew and milliseconds

The AS returns `exp=1893456000` in NumericDate seconds; one RS misreads it as milliseconds while another reads seconds. The two APIs disagree on expiry despite identical issuer/audience.

**Use only parsers matching the AS contract** and trusted UTC clocks, testing `now>=exp`, missing/overflow/wrong-type values. Audience validation does not cure broken time validation.

### M. Staging issuer shares production audience

Staging token:

~~~text
iss = https://auth.staging.example.com
aud = urn:example:api:orders
~~~

Production Orders checking only `aud` would accept it by mistake. Combine trusted issuer + audience and environment/tenant policies.

### N. Tenant-A roles used in tenant-B

`user-42` has `ROLE_ORDER_MANAGER` in `tenant-A`. The token has the right `aud=Orders`. A request for a `tenant-B` order must not be allowed merely because the principal has a Manager role. The RS must enforce verified identity and tenant/object ACLs.

### O. Raw `Host` header drives expected audience

Anti-pattern:

~~~text
expectedAudience = "https://" + request.Host + "/orders"
~~~

Attackers alter `Host`/forwarded headers; expected audience is no longer config-governed. Use a trusted expected audience and strict proxy forwarding policies.

### P. DPoP token treated as a plain Bearer token

The AS returns `cnf.jkt` for an `aud=Orders` token, yet the RS caches `active=true` and skips DPoP proof checks. An attacker holding the token text without the key is still accepted.

**Audience and sender binding are independent**: each request must prove the right key/proof; never let positive caching bypass proof verification.

### Q. Payments' introspection credential expires

The AS returns HTTP 401 for `payments-rs-introspection`. Payments **must not conclude all Payments tokens are revoked**. Fail closed, classify as an integration error, trigger rotation alerts, and never fall back to Orders caller credentials to query the AS.

### R. Changing API identifier without a migration plan

The AS switches to `aud=urn:example:api:orders:v2` while the RS still expects `urn:example:api:orders`; new tokens get 401. A team “fixes” it with wildcard `orders*`, letting unrelated tokens in.

Use versioned migration, exact allowlists with sunset dates, synchronized AS/client rollouts, and regression tests.

### 23.2. Case study summary

| Scenario | Protection principle |
| --- | --- |
| Token active but wrong API | Audience verification at RS |
| Right API but missing action | Exact scope/permission |
| Different AS callers | Caller-specific introspection/metadata privacy |
| Service-to-service | Acquire/exchange token for downstream audience |
| Multi-audience token | AS policy and per-RS independent verification |
| Gateway misrouting | Backend verification, trusted assertions |
| Shared cache | Trust context partitioning |
| Revocation | Hard TTL, invalidation, AS consistency |
| Tenant/issuer crossing | Trusted issuer/tenant/object authorization |
| Sender-constrained token | Per-request proof/mTLS validation |
| Config/secret rotation | Separate AS caller identities, fail closed |

## 24. Per-API audience test matrix

| Test | Input / case | Expectation |
| --- | --- | --- |
| Orders token at Orders | `aud=Orders`, valid active/scope/ACL | Allow corresponding action |
| Orders token at Payments | `aud=Orders`, expected Payments | Reject, create no Authentication |
| Payments token at Orders | `aud=Payments`, expected Orders | Reject |
| Inventory token at Reports | `aud=Inventory`, expected Reports | Reject |
| Missing access token | Protected Orders API | 401, controller not invoked |
| Unknown opaque token | AS `active:false` | 401, do not read claims |
| Revoked token | AS `active:false` | 401, create no principal |
| HTTP 200 inactive | `{"active":false}` | Do not treat HTTP 200 transport as valid |
| Malformed `active` | `{"active":"true"}` | Strict validator catches non-Boolean |
| Malformed JSON | AS returns HTML/invalid JSON | Fail closed |
| AS HTTP 401 | Wrong RS caller secret | Fail closed, classify caller-auth error |
| AS HTTP 403 | RS caller lacks introspect permission | Fail closed |
| AS HTTP 429 | Upstream rate limit | Bounded backoff, deny access |
| AS HTTP 5xx | Dependency outage | Fail closed, create no principal |
| AS timeout | No unexpired positive cache | Fail closed, report availability |
| AS TLS hostname mismatch | Untrusted endpoint/cert | Never disable TLS verification |
| Introspection redirect to foreign host | 302 cross-origin | Never send Bearer/Basic credentials to foreign origin |
| Valid issuer | `iss=trusted` | Proceed to audience check |
| Wrong issuer | `iss=attacker AS` | Reject |
| Issuer prefix collision | `https://auth.example.com.evil` | Reject |
| Staging issuer | `iss=staging`, `aud=Orders` | Production rejects |
| Missing issuer | Contract requires `iss` | Reject |
| Valid String audience | `aud="Orders"` per config | Accept if other rules pass |
| Valid Collection audience | `aud=["Orders"]` | Accept |
| Multi-aud including Orders | `aud=["Orders","Reports"]` | Orders may accept if AS policy permits |
| Multi-aud excluding Orders | `aud=["Reports","Inventory"]` | Orders rejects |
| Missing audience | No `aud` | Reject per explicit-aud contract |
| Null audience | `"aud":null` | Reject |
| Numeric audience | `"aud":42` | Reject, no type coercion |
| Mixed aud array | `["Orders",123]` | Reject per strict schema |
| Empty aud array | `[]` | Reject |
| Audience substring | `OrdersAdmin` when expecting Orders | Reject |
| URL prefix collision | `/orders-admin` | Reject |
| Wildcard audience | `aud=["*"]` | Do not accept wildcard as Orders |
| Audience URI normalization mismatch | Trailing slash/casing differs | Follow exact canonical AS–RS contract |
| Multi-issuer same sub | `sub=user-42` at AS A/B | Identities not arbitrarily merged |
| Different tenant same aud | Tenant-A user role requests tenant-B | Business ACL rejects |
| Matching audience, no scope | Token lacks `orders.read` | 403 at route |
| Matching audience, wrong scope | Token `payments.read` at Orders | No Orders authority |
| Scope substring | `orders.readonly` | Does not match `orders.read` |
| Matching aud, wrong resource owner | User differs from order owner | Deny 403/404 per policy |
| Future exp | `now<exp` | Proceed with policy checks |
| Exp equal to now | `now=exp` | Token expired, reject |
| Past exp | `now>exp` | Reject |
| Future nbf | `now<nbf` | Reject |
| Millisecond exp | 13-digit number instead of seconds | Do not treat as near-infinite lifetime |
| Malformed exp | `"exp":"not-date"` | Fail closed per claim contract |
| Orders token requested with resource indicator | `resource=Orders` | AS issues Orders audience when grant valid |
| Client unauthorized for Payments | Requests `resource=Payments` | AS policy rejects |
| Unknown resource URI | `resource=unregistered` | AS rejects, never issues all-audience |
| Omitted resource | AS default policy | Narrow, explicit, testable default |
| Multiple resource indicators | Requests Orders + Payments | AS policy validates, never merges permissions blindly |
| Orders AS caller queries Orders token | Caller-specific introspection | Matches response contract |
| Payments AS caller queries Orders token | Cross-resource metadata | Inactive/restricted per AS caller policy |
| Cache keyed only by token | Shared Orders/Payments | Test detects cross-RS reuse risk |
| Cache separated by audience | Same token across RSs | No cross-resource cache hit |
| Valid cache but too long | Token expired/revoked | Hard TTL/invalidation policy rejects |
| Role policy changes | Stale enriched principal cache | Invalidate/policy version |
| Stale AS replica | Revocation not yet replicated | Detect lag, do not keep accepting past SLO |
| Gateway routes accurately | Orders path → Orders backend | Orders validator runs |
| Gateway misroutes | Payments path → Orders backend | Audience/route mismatch rejected |
| Gateway bypass | Direct backend call | Backend still enforces security |
| Spoofed X-Authenticated | Client sends custom identity header | Untrusted |
| Spoofed Host/X-Forwarded | Client alters hostname/audience | Expected aud stays unchanged |
| Service-only token | `aud=Inventory`, `client=orders-service` | Only granted workload permissions |
| User Orders token forwarded | Orders → Payments with `T_orders` | Payments rejects |
| Exchange approved | RFC 8693 exchange `T_orders`→`T_payments` | New token has right Payments aud/scope |
| Exchange denied | AS refuses `T_payments` | No fallback forwarding `T_orders` |
| Over-broad token exchange scope | Requests Payments admin scope | AS rejects per policy |
| DPoP-bound token, no proof | `cnf.jkt` present, request lacks proof | Reject if binding required |
| DPoP proof key mismatch | Request signer differs from `cnf.jkt` | Reject |
| mTLS-bound token cert mismatch | Wrong `cnf.x5t#S256` | Reject |
| Sender proof on cache hit | Cached active, wrong proof | Reject |
| Credential rotation | One RS still holds old secret | Fail closed + separate alert |
| AS outage | Cache miss, timeout | Deny access |
| Existing positive cache | Valid hard TTL, same context | Use per policy |
| Existing stale cache | Hard TTL exceeded | Do not extend access |
| Revocation event race | Old active response after invalidation | Do not re-cache stale state |
| Logging credentials | Authorization/Basic/token form | Never log raw tokens |
| Error body privacy | Wrong-aud token | Do not leak subject/aud/internal AS policy |
| Business side effect | POST gets 401/403 | No charge/refund, no queued event |

### 24.1. Mandatory priority tests

A minimum regression suite must prove:

1. **Wrong audience is rejected even when `active:true`**. Do not test only `active:false`.
2. **Right audience but missing scope → authorization denial**, never auto-escalating privileges.
3. **Admin/Payments never accept Orders tokens** whether routed through the gateway or calling the backend directly.
4. **Clients cannot obtain tokens for other resources from the AS** merely by passing the `resource` parameter.
5. **AS caller credentials are separated per RS**, and token states are never confused with upstream HTTP 401s.
6. **Caches never reuse decisions across resources** or past expiry/revocation SLOs.
7. **Token exchange must pass AS policy**, never forwarding user tokens cross-audience.
8. **Business side effects never occur** when token/authority/ACL fails.

### 24.2. Do not assert only HTTP status

An HTTP 401 or 403 can be returned after a controller has already pushed a message onto a queue if authorization code is placed incorrectly. For Payments charge/export:

~~~text
Expected on rejected token:
  no charge created,
  no capture/refund executed,
  no payment event published,
  no sensitive data returned,
  no raw token logged.
~~~

Test through the HTTP/Spring Security chain including business side effects, not merely unit-testing `checkAudience(...)`. Never use production raw tokens or credentials in CI fixtures.

## 25. Production checklist: per-API audiences

### 25.1. AS resource registration and token issuance

1. **Resource registry:** Does each RS have a unique, stable, owned expected audience identifier?
2. **Resource indicators:** Does the AS support RFC 8707 `resource` for relevant clients/flows, or an equivalent mapping?
3. **Client grant:** Does the AS issue tokens only for resources the client/user/workload is authorized for?
4. **Scope-resource binding:** Is the AS prevented from issuing `payments.charge` inside an Orders-only token due to misconfiguration?
5. **Default audience:** When clients omit `resource`, is the default explicitly defined and narrow?
6. **Unknown resource:** Does the AS reject unregistered URIs instead of minting wildcard audiences?
7. **Multi-resource requests:** Does the AS enforce clear policy for multiple resource indicators rather than unconditionally merging scopes?
8. **Token response:** Do clients know how to acquire and store tokens separately per resource without parsing opaque strings?
9. **Opaque token state:** Does the AS persist resource binding/audience/expiry accurately per grant?
10. **Token revocation:** Does the AS support revocation and appropriate token family/refresh policies?

### 25.2. RS authentication and audience

11. **Trusted AS:** Are introspection URI/issuer loaded from config, over TLS with hostname verification?
12. **Introspection caller:** Does each RS have appropriate credentials, least privilege, and separate rotation?
13. **No HTTP 200 confusion:** Are tokens accepted only when `active:true` is genuinely set?
14. **Verified metadata:** Are `aud/iss/exp` read from verified AS responses rather than token prefixes/headers?
15. **Explicit-aud contract:** Does the RS know whether `aud` is mandatory or relies on a proven caller-bound AS policy?
16. **Exact equality:** Is audience matched against the exact identifier, without substrings, regexes, or wildcards?
17. **String/collection:** Does the parser handle `aud` per schema and reject malformed types?
18. **Issuer validation:** Does `iss` match the trusted AS, keeping staging tokens out of production?
19. **Expiry:** Is `now>=exp` rejected, with consistent Unix seconds/`Instant` handling?
20. **Not-before:** Is `nbf` checked accurately when used?
21. **Authority mapping:** Does scope `orders.read` map only to corresponding Orders authorities?
22. **403 semantics:** Are right-audience tokens lacking an action denied by scope/ACL?
23. **No guessed audience:** Does the RS avoid building `expectedAudience` from untrusted `Host`/`X-Forwarded-Host`?
24. **Provider integration:** Is the custom `OpaqueTokenIntrospector` genuinely wired into Spring's `SecurityFilterChain`?
25. **Fallback chain:** Do routes outside `/api/**` have an explicit chain/policy rather than being left unprotected?

### 25.3. Multi-RS architecture

26. **Gateway routes:** Do path mappings/rewrites target the right service with no client-controlled audience mapping?
27. **Backend validation:** Do direct backend calls still undergo token/audience checks or a trusted assertion contract?
28. **No plain headers:** Are client-supplied `X-User`/`X-Roles`/`X-Authenticated` headers rejected as authentication proof?
29. **Service-to-service:** Does Orders avoid forwarding user `T_orders` to Payments/Inventory when `aud` mismatches?
30. **Client Credentials:** Do workloads request tokens for the right downstream resource with narrow scopes?
31. **Token Exchange:** If RFC 8693 is used, does the AS enforce subject/actor/delegation/scope/audience policies?
32. **No exchange fallback:** When the AS denies exchange, do services avoid forwarding the wrong-audience token?
33. **Actor audit:** Do delegated users and calling workloads retain separate identities?
34. **Multi-audience:** If issued by the AS, have blast radius and cross-RS caching undergone risk review?
35. **Resource separation:** Do Payments/refunds/admin avoid sharing a broad audience merely due to sharing an issuer?
36. **Tenant:** Are verified user/tenant membership and object ACLs checked independently of `aud`?
37. **Environment:** Are staging and production issuers, resource identifiers, clients, and credentials isolated?
38. **Migration:** Do audience renames/splits/merges have an AS–client–RS rollout and sunset plan?

### 25.4. Sender constraint, caching, and revocation

39. **DPoP/mTLS:** Are `cnf.jkt`/`cnf.x5t#S256` enforced per request-level proof/certificate policy?
40. **Cache HIT proof:** Does positive caching never allow skipping sender binding on subsequent requests?
41. **Cache context:** Does the cache key include trusted issuer, RS caller, expected audience, and policy version?
42. **Cache privacy:** Are raw tokens excluded from cache keys and metric labels?
43. **Cache TTL:** Is positive cache hard TTL capped below `exp` per RFC 7662?
44. **Revocation SLO:** Is time from revocation to inactive across all RSs/regions measured?
45. **Invalidation:** Are revocation/role-change events and stale-load races handled?
46. **No negative-error conflation:** Are AS 401/429/5xx/timeouts prevented from being cached as `active:false`?
47. **AS HA:** Do AS replicas avoid serving stale state past consistency SLOs?
48. **Fail closed:** Is no `Authentication` granted without a valid, unexpired verified decision?

### 25.5. Operations and testing

49. **Error classification:** Do wrong audience (401), missing scope (403), and AS outage follow API contracts and handlers?
50. **No secrets in logs:** Are Authorization Bearer tokens, Basic credentials, and raw introspection responses excluded from logs?
51. **Metrics:** Are audience mismatches tracked per RS without exposing tokens/PII?
52. **Tests per API:** Are there unit tests for wrong audience even when `active:true` across Orders, Payments, and Inventory?
53. **AS issuance tests:** Can clients be verified unable to obtain tokens for unregistered/unapproved resources?
54. **Gateway tests:** Are misrouted path rewrites and direct backend requests proven not to bypass audience checks?
55. **Exchange tests:** Are token exchange audience/scope/actor verified at both the AS and downstream RS?
56. **Cache isolation tests:** Is shared Redis proven not to reuse Orders principals at Payments?
57. **High-risk action tests:** Are wrong-audience/scope/tenant tokens proven to cause zero charge/refund/queue side effects?
58. **Upgrade regression:** Do Spring Security/AS/gateway upgrades preserve validation semantics?
59. **Credential rotation:** Does each RS have a runbook and test AS caller auth before cache TTL expires?
60. **Owner:** Have teams been assigned ownership of the audience registry, AS policy, client acquisition, and RS validators?

## 26. Conclusion

**Per-API audiences** is one of the core controls preventing an opaque access token issued for one Resource Server from being misused at another Resource Server. When a system has multiple APIs sharing an Authorization Server, **`active:true` is only a necessary condition, not a pass for every resource**.

Key principles:

1. **Each API has a stable expected audience:** Orders, Payments, and Inventory do not share an audience simply because they share a gateway or issuer.
2. **The AS issues according to resource policy:** RFC 8707 lets clients request a token for a resource, yet the AS must still check client/grant/scope and determine the actual audience.
3. **The RS checks audience with exact semantics:** with opaque tokens, the RS reads metadata from trusted introspection, matches exact identifiers, and rejects wrong-resource tokens even when `active:true`.
4. **Audience differs from scope:** the right API alone does not authorize charges/refunds; required scope/action permissions and tenant/record business ACLs must also pass.
5. **The gateway does not authorize on the backend's behalf by default:** if the gateway is a trust boundary, assertion/identity propagation must be secured; never trust plain headers.
6. **Service-to-service needs downstream-targeted tokens:** use Client Credentials or AS-backed RFC 8693 token exchange per policy; never forward wrong-audience user tokens and remove validators.
7. **Caches must not mix contexts:** Orders' positive introspection cache does not apply to Payments; keys include issuer/caller/audience/policy and hard TTL bounded by `exp`.
8. **Revocation and sender constraints still apply:** tokens with the right audience that are revoked, expired, or missing DPoP/mTLS proof must still be rejected.
9. **Fail closed and measurable:** AS outages must not make the audience validator disappear; cross-resource tests and metrics catch flaws early.

Condensed processing model:

~~~text
Client obtains T_resource from trusted AS
   -> Client sends T_resource to its intended API
   -> RS authenticated introspection / trusted token verification
   -> active=true AND trusted issuer
   -> aud includes exact expected resource identifier
   -> exp/nbf/sender binding verified
   -> required scope/authority verified
   -> tenant and object-level ACL verified
   -> allow or reject, sanitized audit
~~~

**Design takeaway:** A trustworthy flow does not ask “is this token valid somewhere?”, it asks **“was this token issued by the AS specifically for the resource receiving this request and for this action?”**. Answering that question accurately allows multiple Resource Servers to share an AS while preserving strict permission boundaries.

## Standards and references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `aud`, introspection caller authorization, caching/freshness.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, issuing resource-restricted tokens, and `invalid_target`.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange grant, `audience`/`resource`, delegated tokens, actor semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/client roles, scope, access tokens, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, `invalid_token`, `insufficient_scope` challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation and propagation semantics.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): issuer, audience, subject, and NumericDate conventions.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token audience validation in OAuth JWT access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS certificate-bound token validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): request-level proof and sender binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token theft, and defense in depth.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, principal, and authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface contract.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, scope/role policy.
- [Spring Security — Java Configuration / Multiple SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `securityMatcher`, `requestMatchers`, fallback.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): runtime properties, credentials, and environment configuration.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): audience/scope does not replace object-level authorization.
