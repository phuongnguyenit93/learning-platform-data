# Introspection endpoint

An API receives an access token from a client, yet **how does it know whether the token is still accepted by the authorization server, which API it was issued for, and what scopes it carries?** If the token is a signed JWT, the resource server can verify many properties using public keys and claims. If the token is an **opaque token** lacking a public structure, the resource server typically has to ask the issuing system. **OAuth 2.0 Token Introspection** is the standard mechanism for that exchange.

The **introspection endpoint** is exposed by the **authorization server (AS)** so an authorized party—typically a **resource server (RS)**—can submit a token for inspection and receive metadata, most importantly the boolean **`active`** field. It helps the API determine whether the token remains accepted or has expired, been revoked, was never issued, or does not fit the context. However, **`active=true` does not mean access is granted to every API and all data**.

This lesson belongs to the **OAuth2 roles** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on the roles of parties in OAuth 2.0/OIDC, JWT and opaque tokens, how the AS issues and the RS verifies tokens, scope/audience validation, caching, revocation, storage, and preventing token theft or replay.

> **Principle:** Introspection reports **token status and metadata from the AS over a trusted channel**. The resource server remains responsible for audience, scope, principal, tenant, and resource permissions.

## 1. Where does introspection sit among the four OAuth 2.0 roles?

OAuth 2.0 defines four logical roles:

| Role | Responsibility | Relationship to introspection |
| --- | --- | --- |
| **Resource owner** | Entity able to grant access to protected data, typically a user | Normally does not call introspection directly |
| **Client** | Application granted an authorization grant and calling APIs with access tokens | Sends token to RS; typically **does not need** to self-introspect |
| **Authorization server (AS)** | Issues tokens, manages grants/state, provides keys/metadata | **Provides the introspection endpoint** |
| **Resource server (RS)** | API protecting resources and evaluating access rights | **Calls introspection** when required by token mechanism |

These roles **do not have to be four separate servers**. A gateway may act as an RS validating access tokens for backends; the AS and RS may also reside in the same system. What matters is **trust boundaries and responsibilities**, not process count.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Resource owner (user)
    participant C as OAuth client
    participant AS as Authorization server
    participant RS as Resource server
    U->>C: Uses application
    C->>AS: Completes OAuth grant
    AS-->>C: Opaque/JWT access token
    C->>RS: GET /orders + Bearer token
    RS->>AS: POST introspection + RS authentication
    AS->>AS: Checks token, grant, expiry, and policy
    AS-->>RS: active + permitted metadata
    RS->>RS: Checks audience, scope, tenant, ownership
    RS-->>C: 200 / 401 / 403
~~~

Introspection is a **back-channel exchange between trusted server components**. Never design browsers to call introspection using an RS's client secret, because RS secrets must never be placed in JavaScript or public clients.

## 2. How does RFC 7662 define this endpoint?

**RFC 7662 — OAuth 2.0 Token Introspection** defines an HTTP endpoint returning JSON containing:

- **`active`**: mandatory boolean field indicating whether the token is considered active by the AS in the query context;
- Optional metadata: `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, `jti`;
- Contract-specific extension fields, e.g., `tenant_id`, `permissions`, or confirmation metadata for sender-constrained tokens.

**No fixed URL is mandated** such as `/oauth2/introspect` in the RFC. An AS may select another URL and advertise it via trusted metadata, such as `introspection_endpoint` in OAuth 2.0 Authorization Server Metadata (RFC 8414).

### 2.1. Illustrative HTTP request

Suppose Orders API is registered by the AS with permission to introspect tokens:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

Explanation:

1. RFC 7662 uses HTTP **POST** with form body `application/x-www-form-urlencoded`.
2. The **`token`** parameter is the credential being inspected, **not** the RS's client secret.
3. **`token_type_hint`** is only a hint about token type, not proof. The AS handles incorrect hints per specification.
4. The Basic header here authenticates the **resource server to the AS**; in practice, this can be client secret, mTLS, `private_key_jwt`, or an AS-supported method.
5. **HTTPS** protects the token, RS credentials, and metadata; always verify the AS's certificate/hostname.

Never send the token being introspected in a **query string** or log raw bodies. With Basic auth, never log `Authorization`; secrets belong only in backends/secret managers.

### 2.2. Response when the token is active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read orders.write",
  "client_id": "orders-web",
  "token_type": "Bearer",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900
}
~~~

This response is **illustrative**, not a complete mandatory schema for every AS. `active=true` is the **AS's conclusion per policy and query context**, not merely `now < exp`. The AS may check whether the token exists, whether the grant was revoked, whether the token is unexpired, and whether the caller is permitted to receive the details.

### 2.3. Response when the token is inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
~~~

Nonexistent, malformed, expired, revoked tokens, or tokens outside the introspecting caller's scope can all yield `active=false`. **Do not infer the exact reason from this field.** The AS withholds metadata for inactive tokens to reduce the risk of the endpoint becoming a **token oracle**.

### 2.4. `active=false` differs from RS introspection authentication failure

| Situation | Typical result | Interpretation |
| --- | --- | --- |
| Valid RS, inactive token | HTTP `200` and `active=false` | Introspection request succeeded, yet token is rejected |
| Valid RS, active token | HTTP `200` and `active=true` | API must proceed to verify permissions |
| Wrong RS credentials | HTTP `401` or client authentication error | **Not** an answer about the token's state |
| RS lacks permission to introspect that token/resource | Error/restriction per AS policy | Avoids disclosing another party's token info |
| AS timeout/5xx | Infrastructure/service error | RS must never assume the token is active |

The response a client gets from the **resource server** when a token is rejected (typically `401 invalid_token`) is a separate HTTP layer from the **RS querying the AS**.

## 3. Introspection for opaque tokens and JWTs

### 3.1. Opaque access tokens

An opaque token can be a random string:

~~~text
access_token = "opaque-6mQ...P8w"
~~~

The resource server does not need to—and usually **cannot—decode its internal structure**. It sends the token to a trusted introspection endpoint to obtain status and metadata it is authorized to view.

Benefits:

- The AS can centrally revoke or alter token state;
- Tokens are often compact without embedding large user/tenant/permission lists;
- The RS does not need to implement JWS verification for opaque formats;
- Can reflect live grant, client, session, and revocation policies.

In return, the API must protect network paths/credentials to the AS and manage latency, availability, timeouts, rate limits, and caching.

### 3.2. JWT access tokens

Signed JWT access tokens can be verified **offline** by the RS via JWS signature, algorithm allowlist, issuer keys, `iss`, `aud`, `exp`, `nbf`, token type, and scope. **JWTs do not require introspection on every request.**

A system **may introspect JWTs** if live revocation/grant status checks are required. In that case:

1. The AS must introspect the exact queried token rather than mixing tokens;
2. The RS must trust the channel/AS and validate metadata per contract;
3. If policy mandates both JWT validation and introspection, **never skip one check just because the other passed**;
4. On conflicting outcomes, enforce deny-by-default rather than expanding access;
5. Audience, scope, and resource permissions still require verification.

| Criterion | Offline JWT verification | Introspection |
| --- | --- | --- |
| Reading token state | Claims and signature against trusted keys | AS returns verdict and metadata |
| Call AS on every API request | Typically no | Possibly yes, unless cached |
| Detect revoked token quickly | Needs denylist/lookup/version or short TTL | Reflects AS sooner if cache is short |
| Availability | Less AS-dependent once keys are held | Depends on AS or controlled cache |
| Key security risks | Wrong algorithm/key/issuer/audience/type | Leaked RS secret, metadata exposure, stale cache, fail-open |
| Token on client | JWT payload is readable | Opaque string is normally unreadable |

**Opaque does not automatically mean instant revocation**: if an RS caches `active=true` too long, revocation still lags. Likewise, JWTs can be invalidated before `exp` when architectures include supplementary stateful checks.

## 4. What does `active` guarantee, and what does it not?

**`active` is the AS's decision** in the context of the introspection request; never oversimplify it to:

~~~text
WRONG: active = now < exp

CONCEPTUALLY:
active = token exists
      && token/grant remains accepted by AS
      && token is within validity window
      && revocation status and policy permit
      && introspecting caller is authorized to receive the result
~~~

This is a conceptual description, not a mandatory RFC 7662 algorithm.

At the RS, you must still ask:

- Does **`aud`** include this exact resource server?
- Does **`scope`** allow invoking the feature, e.g., `orders.read`?
- Are **`sub`/`client_id`** user-delegated or app-only per profile?
- Do the order's **tenant, membership, and ownership** match the principal?
- If the token uses **DPoP/mTLS sender binding**, did the caller prove possession of the right key/certificate?

**`active=true` is never the final verdict on object-level authorization.**

## 5. Interpreting metadata per the AS–RS contract

| Field | Meaning if present | Usage |
| --- | --- | --- |
| `active` | Boolean status | Proceed only when strictly `true` |
| `scope` | String of granted scopes | Check `orders.read`; never trust client-requested scopes |
| `client_id` | Client associated with the token | Do not infer user identity or platform-wide privileges |
| `token_type` | Token type, e.g., Bearer | Verify per contract; never treat alone as access-vs-refresh discriminator |
| `sub` | Subject/principal | May be user or service depending on grant/profile |
| `aud` | Intended audience/resource | Must match the receiving API |
| `iss` | Token issuer | Bind to trusted AS |
| `exp`, `nbf`, `iat` | NumericDate epoch seconds | Expiration, active start, issuance time |
| `jti` | Token ID | Audit/denylist/correlation; not inherently one-time |
| `tenant_id` custom | Tenant context | Not a universal OAuth claim; verify against resource |
| `cnf` | Confirmation metadata for sender-constrained tokens | Verify actual key/certificate proof |

**RFC 7662 does not require every active response to include `iss`, `aud`, `scope`, and `exp`.** Therefore, before integrating, establish a **metadata contract**: mandatory fields for the API, types (string/array/number), issuer/profile, permission interpretation, and behavior when fields are missing.

### 5.1. Scope is not a global role

~~~json
{
  "active": true,
  "scope": "orders.read",
  "sub": "user-42",
  "tenant_id": "tenant-acme",
  "aud": "orders-api"
}
~~~

In this example, the RS may evaluate reading an Acme order, yet **must not** infer permission to update orders (`orders.write`) or read Globex data. If the AS returns `roles=["admin"]` via an extension, roles must have **explicit tenant context and semantics**—never blindly mapped to a platform-wide `ROLE_ADMIN`.

### 5.2. Introspection caller differs from token audience

Orders API uses its own `orders-api-introspection` credential to call the AS. That credential proves **who is asking**, not **that the queried token was issued for Orders API**.

~~~text
Introspection caller: orders-api-rs
Token audience:       payments-api

authenticated caller != token issued for Orders API
~~~

The AS should restrict metadata for tokens targeting other RSs; the RS must still enforce audience binding per contract, **rejecting tokens intended for another API** even if `active=true`.

### 5.3. Tenant in introspection metadata

An active token carries `tenant_id=tenant-acme` and `scope=orders.read`. Request:

~~~http
GET /tenants/tenant-globex/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-token>
~~~

The RS must reject if the request targets Globex while the token is scoped to Acme. Do not compare only paths: resource queries must bind tenant from a verified source:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
~~~

This mitigates **Broken Object Level Authorization (BOLA/IDOR)**. `:verified_tenant_id` must never come from a self-asserted `X-Tenant-Id` client header treated as authority.

## 6. Protecting the introspection endpoint

**This endpoint receives real credentials and can return sensitive principals/claims.** Never expose it publicly so anyone can submit tokens and inspect users, emails, tenants, or group lists.

### 6.1. Resource server authentication

Mechanisms vary by AS:

- HTTP Basic using the RS's client ID/secret when permitted by AS;
- mTLS or `private_key_jwt` per client authentication contract;
- Dedicated introspection query credentials/tokens if supported by AS;
- Network policies, certificate trust, and additional rate limiting.

**Never ship RS credentials down to SPAs/mobile apps**; keep them in secret managers, rotate per policy, and verify the AS's HTTPS hostname/certificate.

### 6.2. Caller authorization: which RS may inspect which tokens?

The AS must restrict metadata visibility:

1. Allow registered RSs to see only tokens belonging to permitted **audiences/resources** or per disclosure policy.
2. Avoid returning unnecessary profiles/PII.
3. Inactive tokens should return minimal metadata to avoid token oracles.
4. Refresh tokens and other token types need dedicated query policies.
5. Monitor callers, rates, and outcomes without logging raw tokens.

**Successfully authenticating an introspection client does not grant permission to inspect every token across every tenant.**

### 6.3. Never let callers choose the introspection URL

The RS must use a **fixed AS URL or one resolved from trusted metadata/registries**. Never send Bearer tokens to URLs embedded in unverified JWTs, `jku`, query parameters, or arbitrary HTTP redirects. This prevents both token exfiltration and SSRF.

### 6.4. Error and input security

Never return details such as "whose token this is", "which token was revoked", or "which client owns the token" to unauthorized callers. Bound token/request sizes, parser limits, rates, and processing times to curb brute-force and DoS attacks.

## 7. Secure processing path at the RS

~~~mermaid
flowchart TD
    A["RS receives Bearer access token"] --> B{"Introspection needed?"}
    B -->|No| C["Validate JWT offline per policy"]
    B -->|Yes| D["POST trusted AS URL\nover HTTPS + RS auth"]
    D --> E{"Trusted response\nactive=true?"}
    E -->|No| R["Reject token or report service error"]
    E -->|Yes| F{"Audience, scope, type,\nissuer, time match contract?"}
    F -->|No| R
    F -->|Yes| G{"Tenant, user/service,\nresource ownership authorized?"}
    G -->|No| H["403 / 404 per policy"]
    G -->|Yes| OK["Execute operation"]
~~~

Never construct authorization from introspection contents before checking **source and verdict**; nor use a client's `X-User-Id` header to skip calling the AS.

## 8. Caching introspection: performance vs. revocation lag

Introspecting every request adds latency and AS load. Caching `active=true` lowers load, yet **opens a stale-acceptance window**:

~~~text
10:00:00  AS returns active=true for token T, exp=10:15
10:00:01  RS caches metadata for 60 seconds
10:00:20  AS revokes token T
10:00:30  RS may still accept cached active=true
10:01:01  Cache TTL expires; RS re-queries -> active=false
~~~

If the system requires near-real-time revocation, use short TTLs, invalidation, uncached introspection on sensitive operations, or live grant/session checks.

### 8.1. Bounding TTL

A straightforward policy sets:

\[
\mathrm{TTL}_{cache}
=\min\left(\mathrm{TTL}_{policy},
            \max(0,\mathrm{exp}-\mathrm{now})\right)
\]

If the response lacks `exp`, never cache indefinitely; use a very short policy TTL or skip caching. **Never use metadata past `exp`**, accounting for clock skew and NumericDate formatting.

| Caching model | Advantage | Risk |
| --- | --- | --- |
| No cache | Queries AS nearly every request | AS latency and availability impact |
| Short positive cache | Moderate load reduction | Stale active state within TTL |
| Long cache | High performance | Revocations and membership changes take effect slowly |
| Short negative cache | Curbs repeated random-token lookups | Stale inactive state if a token changes state |
| Push invalidation | Reflects revocations faster | Event delay/loss, ordering issues, fallback handling |

### 8.2. Never use raw tokens as log/cache labels

If correlation is needed, use a keyed fingerprint:

~~~text
cacheKey = HMAC_SHA256(K_cache, raw_access_token)
~~~

`K_cache` must be protected and **separate from token signing keys and client secrets**. Partition caches by issuer and RS caller context if the AS returns different metadata per RS. Keep raw tokens, token prefixes, and unprotected fingerprints out of common telemetry.

### 8.3. Cache only necessary metadata

Introspection metadata can hold `sub`, scopes, tenants, and user data. Bound retention/TTL/read access, protect caches, and avoid sharing responses across unrelated RSs or browsers. **Caching an active response is not caching "all resources are allowed".**

## 9. AS timeout or unavailability: fail closed

When the AS fails to respond, the RS **does not know whether the token remains active**. A network error does not mean `active=true`.

~~~java
// WRONG - anti-pattern:
try {
    return introspect(token);
} catch (Exception ignored) {
    return allowRequest(); // FAIL OPEN: forged/revoked tokens get through
}
~~~

Proper design:

1. **Grant no access** without valid credential proof.
2. On AS timeouts/5xx, return a temporary service error (`503`) rather than blaming a valid credential; genuinely inactive tokens typically yield `401` at the API.
3. Bound timeouts/retries with circuit breakers and backpressure; never amplify load onto a struggling AS.
4. Use unexpired cached entries **only when permitted by policy**; never extend cache TTL because of an AS outage.
5. For sensitive operations, prefer failing closed with non-leaking messages.

Log request ID, latency, cache hit/miss, and error category instead of raw credentials.

## 10. Spring Boot/Spring Security: Opaque Token Resource Server

With **Spring Boot 3 / Spring Security 6**, common configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: <secret-from-secure-configuration>
~~~

This is a **placeholder**; real secrets must come from a secret manager or protected configuration, never committed to Git. If the AS mandates mTLS/`private_key_jwt` instead of Basic, configure the client accordingly.

### 10.1. Blocking requests lacking scope

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersOpaqueResourceServerSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

Spring Security normally converts AS-returned scopes into `SCOPE_` authorities—for instance, `scope=orders.read` becomes `SCOPE_orders.read`. Verify the actual AS response and Spring version. `hasRole("orders.read")` looks for `ROLE_orders.read` by default and **does not** match `SCOPE_orders.read`.

**Illustrative snippet only**: production systems also need issuer/audience/type contracts, architecture-appropriate CORS/CSRF, timeouts, caching, tenant/resource authorization, error handling, and auditing.

### 10.2. Java policy after verified introspection

Domain-level example checking trusted metadata. `VerifiedIntrospection` is an application-defined record, **not a built-in Spring model**:

~~~java
import java.time.Instant;
import java.util.Set;

record VerifiedIntrospection(
    boolean active,
    String issuer,
    Set<String> audiences,
    Set<String> scopes,
    String subject,
    String tenantId,
    Instant expiresAt
) {}

enum AccessDecision {
    ALLOW, INVALID_TOKEN, FORBIDDEN
}

public final class OrdersTokenPolicy {
    private static final String ISSUER = "https://auth.example.com";
    private static final String AUDIENCE =
        "https://api.example.com/orders";

    public static AccessDecision canRead(
            VerifiedIntrospection token,
            String requestedTenant,
            String resourceTenant,
            Instant now) {
        // Accept metadata ONLY from a trusted introspector, NEVER
        // JSON/headers supplied by the client.
        if (token == null || !token.active()
                || !ISSUER.equals(token.issuer())
                || token.audiences() == null
                || !token.audiences().contains(AUDIENCE)
                || token.expiresAt() == null
                || !now.isBefore(token.expiresAt())) {
            return AccessDecision.INVALID_TOKEN;
        }

        if (token.scopes() == null
                || !token.scopes().contains("orders.read")
                || token.tenantId() == null
                || !token.tenantId().equals(requestedTenant)
                || !token.tenantId().equals(resourceTenant)) {
            return AccessDecision.FORBIDDEN;
        }

        return AccessDecision.ALLOW;
    }
}
~~~

Production applications must also verify subject, membership, principal type, sender binding, and data policies. If the AS omits `aud` or `iss` required by the API, **never pull values from client input to fill the gap**: fix the AS/RS contract or deny.

### 10.3. Do not confuse role and scope

~~~text
Introspection: active=true, scope=orders.read, tenant_id=acme
API request:   GET /tenants/globex/orders/42

Token active?             Yes
Scope orders.read?        Yes
Tenant/resource match?    No
Verdict:                  DENY
~~~

A `tenant-admin` role may apply only to one tenant, not system-wide `ROLE_ADMIN`. The resource server must check real owner/tenant in the database even when the token is active.

## 11. Combining offline JWTs with introspection

A JWT with a valid RS256 signature, 15 minutes left on `exp`, and `scope=orders.read` may still verify offline at the RS even after the user was removed from the organization.

~~~text
JWT signature:   valid
iss/aud/exp:     valid
scope:           orders.read
membership:      revoked at AS
~~~

When near-real-time permission enforcement is needed, the RS can introspect JWTs or check grants/membership against a trusted source. Mandatory rules:

- Never treat a valid signature as proof of immutable membership.
- Never let `active=true` bypass scope/audience/object policies.
- Avoid long caches when rapid revocation is required.
- If policy mandates **both JWT verification and introspection**, enforce both; conflicting results must fail closed.

An AS may support introspection only for registered token types; clients/RSs must follow the contract rather than assuming every JWT is introspectable.

## 12. Introspection vs. revocation, token endpoint, and UserInfo

| Endpoint / protocol | Purpose | Does not automatically |
| --- | --- | --- |
| **Introspection — RFC 7662** | Queries token status/metadata | Never **revokes** a token just by being queried |
| **Revocation — RFC 7009** | Asks AS to invalidate token/grant per policy | Does not prove all RS caches updated instantaneously |
| **Token endpoint — OAuth 2.0** | Exchanges authorization code/refresh token for access token | Not introspection |
| **JWKS endpoint** | Provides public keys for JWS verification | Holds no per-access-token status |
| **OIDC UserInfo endpoint** | Returns user claims when client holds appropriate access token | Not a general introspection mechanism |

Resource servers normally **never use refresh tokens to call business APIs**; refresh tokens belong at the AS token endpoint. If introspection supports multiple token types, the AS must restrict which types each RS may query.

### 12.1. Refresh token rotation and reuse

With refresh token rotation, the old token is invalidated upon exchange for a new one. Reusing the old token can signal replay or concurrency/retry issues; the AS handles token families per policy. **An access token showing `active=true` does not mean associated refresh tokens remain valid**, and revoking a refresh token does not immediately expire issued JWT access tokens if the RS verifies offline only.

## 13. DPoP and mTLS: `active=true` does not prove the sender

For **sender-constrained access tokens**, the RS not only asks the AS if the token is active, but also verifies the caller possesses the corresponding key or certificate.

### 13.1. DPoP-bound access token

A contracted introspection response may contain:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
~~~

The RS must verify the **DPoP proof** per RFC 9449: signature, `htm`, `htu`, `iat`, `jti` anti-replay, `ath`, nonce when required, and public key thumbprint matching `cnf.jkt`. **Never accept a DPoP-bound token as a plain Bearer token simply because `active=true`.**

### 13.2. mTLS-bound access token

Introspection metadata may include `cnf` such as certificate thumbprint `x5t#S256` per profile. The RS must verify the certificate presented over the proper channel or via trusted gateway authentication—never trusting a client-supplied `X-SSL-Client-Cert` header.

**Introspection reports token state; DPoP/mTLS verifies the sender holds the required key/certificate.** Both checks complement rather than replace each other.

## 14. Logging, privacy, and token oracles

Introspection responses may contain `sub`, client ID, tenant, scope, token expiry, and sensitive data. Avoid:

- Logging raw request bodies containing `token=<secret>` at AS, RS, proxies, and APM;
- Logging `Authorization: Basic ...` containing RS credentials;
- Returning full introspection responses to browsers "for debugging";
- Using access tokens directly as trace IDs, metric labels, or plain cache keys;
- Retaining claims/user identifiers indefinitely in analytics.

Log request ID, AS/issuer alias, RS/client alias, outcome, latency, cache hit/miss, and error category. If correlation across calls for the same token is needed, use an **HMAC fingerprint with a dedicated audit key** and manage retention/TTL/read access.

### 14.1. Response caching

Introspection responses carry credential metadata; the AS should set appropriate cache directives, such as:

~~~http
Cache-Control: no-store
Pragma: no-cache
~~~

If the RS intentionally caches results **inside a protected internal store**, enforce bounded TTLs and strict isolation. Never treat a shared HTTP cache across multiple RSs as safe for storing user/token metadata.

## 15. Distinguishing HTTP errors across layers

| Cause | Detected at | Response / action |
| --- | --- | --- |
| Client omits access token | RS | `401 Unauthorized` per Bearer policy |
| Inactive token | AS returns `active=false` | RS rejects, typically `401 invalid_token` |
| Wrong RS introspection credentials | AS | Introspection client auth error; fix config |
| AS timeout/5xx | Network/AS | RS denies access when unverified; may return service error |
| Active token with wrong audience | RS/AS | RS rejects |
| Active token missing scope | RS | Typically `403 insufficient_scope` |
| Sufficient scope yet cross-tenant resource | Business policy | `403` or `404` to prevent existence disclosure |
| Metadata missing required fields | RS | Fail closed; inspect AS/profile |
| Cached active after revocation | RS caching | Fix TTL/invalidation/revocation policy |

Bearer challenge for rejected tokens:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Bearer challenge for insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
  scope="orders.write"
~~~

The advertised scope indicates what the endpoint requires, **not a promise** the AS will grant it to any requesting client or user.

## 16. Common mistakes

| Misconception | Why it is wrong | Correct practice |
| --- | --- | --- |
| "`active=true` works for every API." | May have wrong audience or lack scope | Check audience/type/scope/resource |
| "Public introspection anyone can call." | Token oracle, metadata exposure | Authenticate/authorize RS and limit disclosure |
| "Bad token causes AS introspection to return 401." | Valid requests normally get `200 active=false` | Separate token state from caller auth |
| "Introspection revokes tokens automatically." | Query-only operation | Use dedicated revocation endpoint/policy |
| "Opaque tokens need no audience check." | Another API's token can still be active | Require explicit resource binding |
| "Every JWT must be introspected." | JWTs can verify offline | Introspect only when profile/revocation requires |
| "Cache active results forever." | Stale tokens after revocation/exp | Short TTL, never exceeding `exp` |
| "Allow traffic during AS outage." | Fail-open destroys security | Fail closed and report service error |
| "Put RS secret in SPA to introspect." | Public client leaks secret | Keep backend-to-backend with protected credentials |
| "Active DPoP token needs no proof." | Fails to check sender | Verify full proof/certificate binding |
| "ID tokens and access tokens from one issuer are interchangeable." | Audiences and purposes differ | Use access tokens matching each API |

## 17. Mandatory test cases

| Test case | Expected outcome |
| --- | --- |
| Valid RS auth, active opaque token with right audience/scope | RS proceeds to data authorization |
| Nonexistent token | AS returns `active=false`; RS rejects |
| Expired `exp` token | RS rejects |
| Revoked token | RS rejects on next check per TTL/policy |
| Wrong `token_type_hint` | AS never trusts hint as proof |
| Wrong RS client secret | AS rejects introspection client |
| RS unauthorized to inspect another RS's token | Leaks no metadata |
| `active=true`, wrong `aud` | RS rejects |
| `active=true`, missing `scope` | RS returns `403`/denies per policy |
| Missing `aud` when required by contract | Fail closed |
| ID token sent to API | Reject type/audience |
| App-only token treated as user-delegated | Reject / enforce proper profile |
| Acme token reads Globex order | Leaks no record |
| AS timeout | Must never fail open |
| Positive cache still active after revocation | Test stale window and TTL/invalidation |
| Cache TTL exceeds `exp` | Never serve cached result past expiry |
| Negative cache lasts too long after activation | Detect discrepancy; adjust TTL |
| Introspection endpoint spammed with random tokens | Rate/size/auth limits hold |
| Token contains special characters | Proper form URL encoding |
| Raw token/Basic secret appears in logs | Test fails; enforce redaction |
| Valid offline JWT | Verify signature, issuer, audience, time, scope |
| DPoP-bound token missing proof | Reject |
| mTLS-bound token with wrong certificate | Reject |
| Gateway forwards forged identity headers | Backend trusts only authenticated sources/assertions |

Test using **dedicated test tokens/credentials**; never paste real tokens into bug reports, logs, or Git. Integration tests must pass through the HTTP introspection client, Spring Security filter chain, and resource authorization—mocking a principal alone never proves the endpoint is genuinely secure.

## 18. Analysis scenarios

**Scenario A — Token revoked yet RS still grants access.** The RS caches `active=true` for 10 minutes; the token is revoked after 1 minute.

**Analysis:** The lag comes from caching; consider shorter TTLs, invalidation, or live state lookups for sensitive actions.

**Scenario B — Payments API sees active token yet rejects.** The token has `aud=orders-api` and `scope=orders.read`.

**Analysis:** Rejection is correct because the token targets Orders API. Introspection never widens audience.

**Scenario C — Frontend wants to call introspection directly.** A team considers embedding the RS's `client_secret` in JavaScript.

**Analysis:** Forbidden. Keep introspection backend-to-backend; the frontend receives only UX state it actually needs.

**Scenario D — AS is down.** The backend has a catch-all: "if introspection fails, allow through".

**Analysis:** Severe fail-open flaw. Must fail closed with timeouts/circuit breakers and proper service errors.

**Scenario E — User switches organizations.** An active token only carries `tenant_id=acme`, while the request targets Globex.

**Analysis:** Requires a token/grant for Globex and ownership checks. `active` never grants membership across all tenants.

**Scenario F — DPoP proof mismatch.** Introspection returns active with `cnf.jkt`, yet the request omits the proof.

**Analysis:** Reject; token status does not prove the caller holds the private key.

## 19. Production checklist

1. **Separate OAuth2 roles:** resource owner, client, AS, and RS; define who is permitted to introspect.
2. **Choose token model:** offline JWT, opaque introspection, or hybrid per revocation/latency/privacy requirements.
3. **Use trusted endpoints:** AS URL, issuer metadata/registry, HTTPS with certificate verification, anti-SSRF.
4. **Authenticate RS to AS:** protect secrets/mTLS/`private_key_jwt` with least privilege.
5. **Restrict metadata:** callers see only tokens matching permitted audiences/types and necessary claims.
6. **Validate responses:** boolean `active`, issuer, audience, token type, scope, and contract schema; fail closed if required fields are missing.
7. **Business authorization:** principal type, tenant, membership, ownership, and resource state.
8. **TTL-bounded caches:** never exceed `exp`, obey revocation targets, and enforce positive/negative cache policies.
9. **Handle AS outages:** never fail open; tune timeouts/retries/circuit breakers and availability.
10. **Separate introspection from revocation/refresh:** understand RFC 7662, RFC 7009, and token endpoint roles.
11. **Enforce sender constraints:** DPoP proofs, mTLS bindings, and anti-replay where applicable.
12. **Redact logs:** zero raw tokens, Basic secrets, or unnecessary PII; protect fingerprints and metadata.
13. **Negative tests:** inactive/expired/revoked/wrong audience, missing scope, bad client auth, stale cache, AS outage, and cross-tenant.
14. **Monitoring:** latency, error rates, cache hit/miss, denials, AS capacity, and credential-leak indicators.

## 20. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response, `active`, metadata, endpoint security.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): four roles, token endpoint, and grants.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery and `introspection_endpoint`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, distinct from introspection.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and validation.
- [RFC 9701 — JWT Response for OAuth Token Introspection](https://www.rfc-editor.org/rfc/rfc9701): JWT-formatted introspection response extension when supported.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting bearer/refresh tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proofs.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection in Java/Spring.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization.

**Remember:** **The introspection endpoint is where the authorization server returns token status and metadata to an authorized resource server over a protected channel.** `active=true` confirms the token is accepted by the AS in the query context—**it does not grant blanket permissions**. APIs still verify audience, scope, token type, tenant, and ownership; caching must respect lifetimes and revocation requirements. Whether using JWT or opaque tokens, protecting credentials, OAuth 2.0 roles, and preventing replay/sender-binding bypasses remain an architecture-wide responsibility.
