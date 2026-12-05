# Per-Server Introspection Configuration

**Chapter:** Multiple Resource Servers  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, an **Authorization Server (AS)** can issue **opaque access tokens** for multiple **Resource Servers (RS)**: orders, payments, profile, reporting APIs, and internal services. Because an opaque token is a non-self-describing credential, each RS needs a way to **verify whether a token is valid** — typically by sending a `POST` to the **token introspection endpoint** per **RFC 7662**. The critical question is not just *“how do we call introspection?”*, but also:

> **Which RS is allowed to query which AS, using which identity/credential, permitted to receive which metadata, and accepting tokens intended for which audience?**

**Per-server introspection configuration** means designing token validation configurations along **each RS's trust boundary** instead of arbitrarily sharing one HTTP client, one client secret, one audience validator, or one token-state cache system-wide. Two RSs may call the same introspection URI while using **different credentials and query permissions**; or each RS may belong to a different AS/tenant, requiring separate endpoints, TLS, timeouts, caching, and error policies.

This lesson focuses on **Spring Security Servlet Resource Server** with `OpaqueTokenIntrospector`, multiple `SecurityFilterChain` instances, configuration via application properties, audience/scope/tenant restrictions, avoiding *confused deputy*, distinguishing an RS from an OAuth Client, options through an API Gateway, cache partitioning, resilience, revocation, and testing routing errors. **Security goal:** a token valid for one API does not automatically become an access ticket to other APIs.

> **Version assumption:** examples follow Spring Security **6.5+ / 7.x** with Spring Boot supporting `oauth2ResourceServer(...opaqueToken(...))` and `SpringOpaqueTokenIntrospector`. Some constructors/builders/HTTP connectors may differ by BOM; check Javadoc and compile during the project's testing step. Do not copy Servlet `SecurityFilterChain` into WebFlux applications; WebFlux uses `SecurityWebFilterChain` and `ReactiveOpaqueTokenIntrospector`.

## 1. Distinguishing Authorization Server, Resource Server, and OAuth Client

Three roles are easily confused during configuration:

| Role | Example | Responsibility |
|---|---|---|
| **Authorization Server (AS)** | `auth.example.test` | Issues tokens, manages grants, expiration/revocation, and exposes the introspection endpoint. |
| **OAuth Client** | `orders-web`, `mobile-app` | Requests access tokens under an appropriate grant and uses tokens to call APIs. |
| **Resource Server (RS)** | `orders-api`, `payments-api` | Receives bearer/sender-constrained access tokens, validates via introspection, and checks resource access permissions. |

**Two identities that must not be confused:**

```text
client_id trong introspection response:
    OAuth Client ban đầu nhận access token, ví dụ "orders-web".

client-id + client-secret ở cấu hình RS introspection:
    Credential riêng của "orders-api" để hỏi AS.
```

A response with `client_id: "orders-web"` does **not** prove the caller is `orders-api`, and the introspection credential of `orders-api` is **not** used to represent the user `sub` in business APIs.

### Incoming request

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_EXAMPLE_ORDERS_TOKEN
Accept: application/json
```

### Request sent by RS to AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_EXAMPLE_ORDERS_TOKEN&token_type_hint=access_token
```

`Authorization: Bearer` on the Client→RS side and `Authorization: Basic` on RS→AS are **two different authentication channels**. Never use the bearer token being inspected as a client secret to authenticate to the introspection endpoint itself.

## 2. The multi-RS problem: a token for API A must not be used at API B

Suppose an organization has three APIs:

| RS | Function | Expected audience | Primary scopes |
|---|---|---|---|
| **Orders API** | Read and update orders. | `api://orders` | `orders:read`, `orders:write` |
| **Payments API** | View/capture payments and issue refunds. | `api://payments` | `payments:read`, `payments:refund` |
| **Profile API** | Read permitted personal information. | `api://profile` | `profile:read` |

An opaque token intended for the Orders API may be introspected by the AS as:

```json
{
  "active": true,
  "sub": "usr_A9",
  "client_id": "commerce-web",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

If the Payments API uses **a shared introspection credential/validator without checking audience**, the AS can still return `active:true` because the token **is active** — yet it **is not intended for payments**. The Payments API must reject it.

**Security invariant:**

```text
Accept(token, RS) requires:
    trusted_AS_response(token).active == true
    AND token.audience permits RS
    AND token.scope permits operation
    AND token satisfies issuer/tenant/expiry policy
    AND caller satisfies object-level authorization
    AND sender proof is valid when token is bound
```

**`active:true` is only a necessary condition, not a sufficient condition.** Nor should every `*:read` scope be treated as system-wide permission.

## 3. Architecture 1: multiple RSs sharing one AS

This is a common architecture:

```mermaid
flowchart LR
    C["OAuth Client"] --> G["API Gateway"]
    G --> O["Orders Resource Server"]
    G --> P["Payments Resource Server"]
    G --> U["Profile Resource Server"]
    O -->|"RS credential orders-rs"| AS["Authorization Server /introspect"]
    P -->|"RS credential payments-rs"| AS
    U -->|"RS credential profile-rs"| AS
    AS --> TS["Token Store / Grant State"]
```

**One AS does not mean one RS identity.** You can configure:

```text
orders-api:
    introspection URI = https://auth.example.test/oauth2/introspect
    introspection client = orders-rs
    expected audience = api://orders

payments-api:
    introspection URI = https://auth.example.test/oauth2/introspect
    introspection client = payments-rs
    expected audience = api://payments

profile-api:
    introspection URI = https://auth.example.test/oauth2/introspect
    introspection client = profile-rs
    expected audience = api://profile
```

### Why separate introspection credentials?

1. **Least privilege:** the AS can restrict `orders-rs` to introspect only tokens related to the Orders API, without returning Payments metadata.
2. **Isolation:** when the Payments API's secret is compromised, that credential can be rotated/revoked without changing the Orders credential.
3. **Audit:** know which RS requested token verification and analyze anomalous queries.
4. **Rate limit:** enforce per-RS limits instead of a single shared client ID causing noisy-neighbor effects.
5. **Data minimization:** the AS can filter claims based on RS permissions instead of forcing every RS to receive the same PII.
6. **Operational ownership:** each API's team independently manages its secrets, rollouts, and incident response.

**Each RS is not required to have a different endpoint URI.** **Separate configuration** mainly means **separate identity, permissions, audience, client/transport, cache, and policy**, even when the URI is identical.

## 4. Architecture 2: multiple RSs belonging to multiple ASs/issuers

A system may serve multiple trust domains:

```mermaid
flowchart LR
    C1["Client tenant A"] --> GW["Gateway"]
    C2["Client tenant B"] --> GW
    GW --> O["Orders API"]
    GW --> R["Reports API"]
    O -->|"Credential orders-rs-A"| ASA["AS A / introspect"]
    R -->|"Credential reports-rs-B"| ASB["AS B / introspect"]
```

Here, **selecting the right AS** is part of the security boundary. An opaque token string **is not required to contain a readable issuer**. You cannot apply the technique of decoding `iss` as with JWTs to automatically choose an AS.

### Risks of trying every endpoint

```text
SAI:
    Client sends opaque token A.
    RS sends A to AS1; if false or timeout, sends A to AS2;
    then AS3 until one says active=true.
```

Consequences:

- The raw bearer token is sent to **an AS that has no right to receive it**.
- A token from another trust domain may be accepted due to **confused deputy**.
- An AS outage is mistaken for “it belongs to another endpoint”.
- Latency, retry amplification, and misattributed audit logs.
- A fake/malicious AS, if added to the list, can harvest tokens.

**AS routing must rely on context with appropriate trust**: API route, an independently authenticated tenant, an allowlisted hostname/configuration, or a token format defined by the AS under an explicit contract with anti-spoof checks. Never treat a caller-sent prefix as proof of issuer.

## 5. RFC 7662: the AS can restrict information per introspecting party

RFC 7662 specifies that token introspection returns status:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "commerce-web",
  "sub": "usr_A9",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 2000000600
}
```

**`active` is a required Boolean in a valid response**; many other metadata fields are optional. The AS may return `active:false` even when the token exists if the querying party is not permitted to know about that token's information.

### Distinguishing four outcome groups

| Introspection outcome | What does it mean? | RS handling |
|---|---|---|
| **HTTP 200 + `active:true`** | The AS recognizes the token in the caller's context; metadata must be inspected. | Must still verify audience/scope/issuer/tenant/expiry. |
| **HTTP 200 + `active:false`** | The AS does not recognize or does not disclose the token's state to the caller. | Authentication fails. |
| **HTTP 401/403 from AS** | The **RS's** introspection credential/permission has an issue. | Fail closed; do not conclude the Client token is revoked. |
| **Timeout/5xx/429/invalid JSON** | No trustworthy conclusion about the token. | Fail closed; do not create a principal or fake negative cache. |

**One RS receiving `active:false` must not infer that every other RS must also receive false**, especially when the AS enforces per-RS introspection permissions.

### Why `iss` cannot replace AS routing

`iss` in the response only arrives after calling the AS. If you call **the wrong AS first**, the token has already been disclosed even if an `iss` mismatch is detected afterward. With opaque tokens, the AS endpoint must be chosen from **trusted resource configuration** before sending the raw token.

## 6. Configuration matrix to design before writing code

Before coding, draw up an architecture table:

| Attribute | Orders RS | Payments RS | Profile RS |
|---|---|---|---|
| AS trust domain | `auth-commerce` | `auth-commerce` | `auth-identity` |
| Introspection URI | `.../commerce/introspect` | `.../commerce/introspect` | `.../identity/introspect` |
| RS client identity | `orders-rs` | `payments-rs` | `profile-rs` |
| Secret/certificate | Separate secret | Separate mTLS | Separate secret |
| Expected `aud` | `api://orders` | `api://payments` | `api://profile` |
| Allowed scopes | `orders:*` | `payments:*` | `profile:read` |
| Tenant policy | Order tenant | Payment tenant | Profile/subject |
| Timeout budget | Per Orders SLO | Per Payments SLO | Per Profile SLO |
| Positive cache TTL | Per revoke SLA | Shorter for refunds | Per privacy/freshness |
| Negative-cache policy | Only when AS permits | Can be disabled | Can be disabled |
| Rate limit/bulkhead | Per Orders traffic | Per Payments traffic | Per Profile traffic |
| Revocation test | Logout/order grant | Payment/Client incident | Privacy/delete access |

**The URIs/values in the table are illustrative**, not real endpoints. Each configuration should have an **owner** responsible for updating it whenever teams change the AS, audience, or policy.

### Defining trust boundaries

Boundaries must be documented:

- **Client → Gateway/RS:** Bearer header, DPoP proof, or TLS client certificate if the token is sender-constrained.
- **RS → AS:** TLS and separate introspection credential.
- **RS → Redis/cache:** cache namespace, key secrecy, ACL, and TTL.
- **RS → database/domain services:** tenant/ownership and service identity.
- **Gateway → RS:** authenticated internal transport if the Gateway passes an identity assertion instead of the raw token.

A network diagram alone is not enough: document **who is authorized to authenticate whom** at each edge.

## 7. Distinguishing shared URI vs. separate credentials

There are at least three valid designs:

| Design | Introspection URI | Introspection credential | Security conditions |
|---|---|---|---|
| **Shared AS, one identity per RS** | Same URI. | **Separate** per RS. | AS authorizes by RS/audience; RS verifies audience. |
| **Shared AS, one shared identity** | Same URI. | Shared. | Only when approved by the threat model, with different rotation/audit/rate-limit and claim isolation trade-offs; weaker least privilege. |
| **Multiple independent ASs** | Different URIs. | Separate per AS/RS. | Trusted AS routing; no token fishing/fallback. |

**No RFC rule mandates one endpoint per RS**. However, separating credentials is usually the easier choice for auditing, rotation, and incident isolation.

### What can the AS support to authenticate an RS?

- **HTTP Basic with `client_id`/`client_secret`** when supported by the AS.
- **`private_key_jwt`** under an appropriate Client Authentication mechanism, with separate keys and assertion handling.
- **mTLS client authentication** for RS→AS calls.
- Other mechanisms if explicitly permitted by the AS contract.

**Do not confuse mTLS for RS authentication to the AS** with **mTLS sender-constrained access tokens** used by an OAuth Client with an RS. They are two different connections and policies.

## 8. Audience is a mandatory boundary in multi-RS configurations

In OAuth 2.0, a token can be active yet **not intended for** the RS handling the request.

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

| RS validating the token above | Expected outcome |
|---|---|
| Orders RS (`api://orders`) | May accept **if** scope, exp, and other policies pass. |
| Payments RS (`api://payments`) | **Reject** due to wrong audience. |
| Profile RS (`api://profile`) | **Reject** due to wrong audience. |

Spring Security opaque-token mode **should not be assumed to automatically validate every application-contract audience**. If the AS does not restrict tokens at the endpoint by RS permissions, add an explicit validator/decorator or policy.

### Exact-match, not substring

```text
Expected: api://orders
Actual:   api://orders-admin

Wrong:
    actual.startsWith(expected)

Correct:
    collection.contains(expected) OR string.equals(expected)
```

`aud` may be a string or a collection depending on the adapter/schema. **Never handle type mismatches by letting them pass**.

### Multi-audience token

A token may have multiple audiences:

```json
{"active":true,"aud":["api://orders","api://reports"]}
```

An RS may accept it if **the AS intentionally issued a multi-audience token** and local policy allows it. However:

- One RS's scope **does not automatically grant permission** at another RS.
- Tenant and object authorization remain independent.
- Sharing a token across multiple RSs increases the blast radius if the token is leaked.
- If a downstream call needs separate permissions, consider **token exchange (RFC 8693)** or an access token targeted to the exact audience.

**Do not use the Gateway's `aud` to assume every backend shares the same permissions**.

## 9. Scope, role, and principal must still be partitioned

A valid token at the AS may return:

```json
{
  "active": true,
  "sub": "user-17",
  "scope": "orders:read payments:read",
  "aud": ["api://orders","api://payments"],
  "tenant_id": "tenant-a"
}
```

In Spring Security, scopes are typically mapped to `GrantedAuthority` with the `SCOPE_` prefix. However, an RS should not take all authorities produced by a shared introspector and interpret scopes outside its own business domain.

| RS | Example route | Required conditions |
|---|---|---|
| Orders | `GET /orders/{id}` | `SCOPE_orders:read` + correct audience + owner/tenant. |
| Payments | `POST /payments/{id}/refund` | `SCOPE_payments:refund` + correct audience + payout policy. |
| Profile | `GET /me` | `SCOPE_profile:read` + correct audience + subject policy. |

### Avoiding confused deputy

If the Payments RS only checks `authentication.isAuthenticated()`, an active Orders token can cause a bypass. Even when scope names differ, a converter bug adding a global `ROLE_ADMIN` can enable cross-service authorization.

**Rule:** authorities must come from verified metadata and **be interpreted within the proper trust domain/resource policy**, never from client `X-Roles` headers, query parameters, or request bodies.

## 10. Expiration and revocation can differ across RSs

Suppose token A has `exp = T0 + 600` and is revoked by the AS at `T0 + 120`:

```text
T0:    Token A active.
T0+5:  Orders RS introspects active=true; caches 20s.
T0+6:  Payments RS introspects active=true; caches 3s.
T0+12: AS revokes A.
T0+13: Orders may still hold positive cache until T0+25;
       Payments' T0+6 cache expired at T0+9 and must recheck AS.
```

**One RS must not read positive cache entries from another RS merely because the token string is the same**. A shared cache is only safe when metadata, audience, caller identity, policy, `Cache-Control`, and revocation freshness are strictly bound.

### TTL by risk domain

```text
positive_ttl_for_RS = min(
    local_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget_for_RS
)

if AS_HTTP_response_has_no_store:
    do_not_cache()
```

The limits above are **policy**, not required fields of RFC 7662. An RS handling refunds typically requires tighter freshness than a profile-reading API; there is no universal TTL.

### Negative caching must also be separated

An `active:false` returned to `orders-rs` may reflect **Orders RS's lack of introspection permission**, not that the token is permanently revoked everywhere. **Do not cache inactive results cluster-wide by raw token**; when caching inactive responses, an AS contract permitting it, a very short/zero TTL, and a separate namespace are required.

## 11. Spring Boot configuration when an application has only one RS

For **one** Spring Boot application protecting **one RS trust domain**, standard properties can be used:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${ORDERS_INTROSPECTION_URI}
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

**These properties are for RS→AS**, not the `client_id` of the Client sending the token. Spring Boot can auto-configure an `OpaqueTokenIntrospector` when no custom bean exists.

### Two caveats with the simple configuration

1. **Valid URI/credentials do not mean expected audience is automatically checked.** Verify AS policy or add an explicit validator.
2. **A single `spring.security.oauth2.resourceserver.opaquetoken.*` group cannot express arbitrarily many per-route configurations** if one Java application serves multiple RS trust domains. In that case, use app-specific properties + separate introspectors/`SecurityFilterChain` beans in the next sections.

### Secret management

Do not commit `client-secret` to Git or logs. Each RS should receive its secret from a **Secret Manager/KMS, workload identity, or secret injection**; have a rotation/rollout/rollback plan and restrict process/env access. The Payments RS's client secret must not appear in the Orders RS's configuration unnecessarily.

## 12. Multiple RSs in the same Spring Boot process

Not every system runs RSs in separate processes. One application may have two route families:

```text
GET /orders/**    -> Logical RS = orders-api
POST /orders/**   -> Logical RS = orders-api

GET /payments/**  -> Logical RS = payments-api
POST /payments/** -> Logical RS = payments-api
```

In this case, **each route family** must be wired with the right components:

- `SecurityFilterChain` specifying which routes belong to which RS.
- `OpaqueTokenIntrospector` using the **right AS URI and RS credential**.
- Audience validator checking `api://orders` or `api://payments`.
- Authorization rules checking appropriate scopes.
- Cache, timeout, audit, and incident policies matching the right trust domain.

**Do not share one default singleton introspector across all routes** if routes require different credentials/policies. Filter chain `@Order`, `securityMatcher`, and bean injection must be verified with integration tests, especially with a catch-all chain.

## 13. Defining per-RS configuration with custom properties

For an application containing both Orders and Payments logic, use **application-defined** property groups to avoid forcing two RSs into Spring Boot's single default namespace:

```yaml
app:
  security:
    orders:
      introspection-uri: ${ORDERS_INTROSPECTION_URI}
      client-id: ${ORDERS_RS_CLIENT_ID}
      client-secret: ${ORDERS_RS_CLIENT_SECRET}
      expected-audience: api://orders
    payments:
      introspection-uri: ${PAYMENTS_INTROSPECTION_URI}
      client-id: ${PAYMENTS_RS_CLIENT_ID}
      client-secret: ${PAYMENTS_RS_CLIENT_SECRET}
      expected-audience: api://payments
```

The example above is **not** a built-in Spring Boot property schema for multiple Resource Servers. `app.security.orders.*` and `app.security.payments.*` must be **bound by the application and used to create separate beans**. Even when the two URIs match, **client ID/secret, audience, and policy remain separate**.

### Prefer validated configuration

- **URI** must be HTTPS to a trusted AS, never accepted from Client input.
- **RS credential** must be distinct from the OAuth Client credential that requests tokens.
- **Expected audience** is deployment/RS identity configuration, never taken from a caller-sent `X-Audience`.
- **Timeout/retry/TTL** belong to each RS's policy, not blindly cloned from one shared setting.
- **Secret rotation** is performed per RS, with rollback capability without impacting other services.
- **Startup validation**: fail fast if required URL/audience/credential configuration is missing; never create an “allow all” introspector.

**Never store real secret values in documentation, committed source code, test fixtures, or error responses.**

## 14. Creating two separate `OpaqueTokenIntrospector` beans in Spring Security

The example below uses `SpringOpaqueTokenIntrospector`'s builder in Spring Security **6.5+**. Each bean calls the right URI with its own credential and attaches **audience validation**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class MultiRsIntrospectorConfiguration {

    @Bean("ordersIntrospector")
    OpaqueTokenIntrospector ordersIntrospector(
            @Value("${app.security.orders.introspection-uri}") String uri,
            @Value("${app.security.orders.client-id}") String clientId,
            @Value("${app.security.orders.client-secret}") String clientSecret,
            @Value("${app.security.orders.expected-audience}") String audience) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(clientSecret)
                        .build();

        return new AudienceCheckingIntrospector(remote, audience);
    }

    @Bean("paymentsIntrospector")
    OpaqueTokenIntrospector paymentsIntrospector(
            @Value("${app.security.payments.introspection-uri}") String uri,
            @Value("${app.security.payments.client-id}") String clientId,
            @Value("${app.security.payments.client-secret}") String clientSecret,
            @Value("${app.security.payments.expected-audience}") String audience) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(clientSecret)
                        .build();

        return new AudienceCheckingIntrospector(remote, audience);
    }
}
```

**Version note:** If the version you use does not yet have the `withIntrospectionUri(...)` builder, use the corresponding API of **that exact version** or configure `RestOperations` appropriately; do not guess method names. The default builder configuration does not guarantee SLO-appropriate timeouts or connection pooling; production requires configuring HTTP transport per Section 23.

### Beans sharing the same interface

Both beans have type `OpaqueTokenIntrospector`. When injecting them into security chains, you must explicitly specify **`@Qualifier("ordersIntrospector")`** and **`@Qualifier("paymentsIntrospector")`**, or use another typed binding/config approach to avoid ambiguity and wrong auto-wiring.

Do not carelessly mark one bean `@Primary` and let all chains receive it: otherwise, the Payments API could end up using Orders' introspection and the wrong audience validator.

## 15. Writing a reusable audience validator per RS

A decorator enforcing the exact expected audience:

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Missing expected audience");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

        Object rawAudience = principal.getAttribute("aud");

        boolean valid = expectedAudience.equals(rawAudience)
                || (rawAudience instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!valid) {
            throw new BadOpaqueTokenException(
                    "Access token audience does not match this Resource Server");
        }

        return principal;
    }
}
```

### Boundaries of the example

- `delegate` has already verified the token from a trusted AS; **never** construct a principal directly from caller HTTP headers.
- `aud` may be absent under RFC 7662. If the application **requires `aud`**, the example **fails closed**. If the AS provides a strong out-of-band guarantee that RS credentials only introspect the matching audience, document and test that contract instead of assuming checks are unnecessary.
- The Java code supports audience as either `String` or `Collection<?>`, **no** substring checks, and no ad-hoc JSON parsing.
- The decorator **does not check `iss`/tenant/`exp`, ownership, or sender-binding on its own**; those must be handled in policy and trusted adapters.
- Do not log `rawToken` in exceptions. Error messages should state only the failure reason without leaking tokens or AS credentials.

### Do not use every `BadOpaqueTokenException` for negative caching

`AudienceCheckingIntrospector` intentionally throws `BadOpaqueTokenException` when a token is active but has the wrong audience. If a cache wrapper **catches every exception of this type and records `active:false`**, it misrepresents the token's state. Negative caching should store an entry only when the **AS HTTP response actually returns Boolean `active:false`** and the contract permits it.

## 16. Configuring two `SecurityFilterChain` beans by URL

Within the same Servlet application, each chain can use a **named introspector**:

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
public class MultiResourceServerSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain ordersChain(
            HttpSecurity http,
            @Qualifier("ordersIntrospector")
            OpaqueTokenIntrospector ordersIntrospector) throws Exception {

        http.securityMatcher("/orders/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque
                    .introspector(ordersIntrospector)));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain paymentsChain(
            HttpSecurity http,
            @Qualifier("paymentsIntrospector")
            OpaqueTokenIntrospector paymentsIntrospector) throws Exception {

        http.securityMatcher("/payments/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/payments/**")
                    .hasAuthority("SCOPE_payments:read")
                .requestMatchers(HttpMethod.POST, "/payments/**")
                    .hasAuthority("SCOPE_payments:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque
                    .introspector(paymentsIntrospector)));

        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallbackDenyAll(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**The three chains above form a complete routing configuration example**, without needing to add another `anyRequest` chain. `@Order(99)` blocks all routes outside Orders/Payments. If the system needs a public `/actuator/health` or another admin API, create **a specific chain/rule** with explicit policy and ordering rather than relaxing `fallbackDenyAll` to `permitAll`.

### Why is `securityMatcher` important?

`securityMatcher("/orders/**")` determines **which chain handles the request**, while `requestMatchers(...)` inside determines the **chain's authorization rules**. If both chains omit `securityMatcher`, the first chain matching every request can “swallow” Payments routes; the next chain never runs.

### Why is `@Order` important?

Spring Security evaluates `SecurityFilterChain` beans in matching order. **Chains are not combined like multiple rule sets running together on one request**; normally the first matching chain determines the filter pipeline. Therefore, order and matchers are part of the security policy.

### A caveat about `POST /payments/**`

Using `SCOPE_payments:write` for all POST requests in the example is purely to illustrate the DSL. A refund API should normally use a narrow scope such as `payments:refund`, step-up policies, and object-level checks. **Do not treat `payments:write` as automatic permission to issue refunds**.

## 17. Configuring method security and per-record permissions

HTTP path authorization checks broad scopes, while business operations must verify:

```text
Request:
  GET /orders/{orderId}
  token scope = orders:read
  token aud   = api://orders
  token sub   = user-17
  token tenant_id = tenant-a

Order:
  owner_subject = user-42
  tenant_id = tenant-a

Decision:
  DENY -> đúng scope và audience nhưng sai owner.
```

A service method may require:

```java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@ordersPolicy.canRead(authentication, #orderId)")
    public OrderDto getOrder(@P("orderId") UUID orderId) {
        return orders.getOrderDto(orderId);
    }
}
```

**`OrderRepository`, `OrderDto`, and `ordersPolicy` are application-built domain components**. Use `@EnableMethodSecurity` to enable method interception and test invocations through a Spring-managed bean/proxy, avoiding self-invocation. `ordersPolicy` must verify subject/tenant/ownership from the AS-verified principal.

For updates/refunds, execute an **atomic SQL predicate** within the same update/transaction to prevent time-of-check/time-of-use (TOCTOU); do not merely pre-check ownership and then update by bare ID.

## 18. When two Resource Servers run in two independent microservices

If the Orders API and Payments API are **two separate-process Spring Boot applications**, chain configuration is simpler:

```text
orders-service:
    Spring Boot opaque resource-server properties
    + orders-specific introspector/validator
    + orders-only cache/timeout/secrets.

payments-service:
    Spring Boot opaque resource-server properties
    + payments-specific introspector/validator
    + payments-only cache/timeout/secrets.
```

Multi-chain logic is not necessarily needed inside each service: **each application serving one trust domain** can use **one `SecurityFilterChain`** and one `OpaqueTokenIntrospector`. Audience, scope, tenant, active response, and resource permissions must still be checked.

### Deployment isolation is also secret isolation

- Payments' secret is not present in Orders' container/env/config.
- Network policies allow Orders to connect only to the AS endpoints it needs.
- AS audit identifies which RS client introspected which token (without exposing raw tokens).
- Per-RS rate limiting/circuit breakers prevent a Payments outage from taking down Orders.
- Each service has its own config rollout while maintaining AS metadata contract compatibility.
- Revoking/rotating one RS's introspection credential does not require restarting all APIs if the architecture properly supports hot rotation.

**Microservice isolation does not automatically guarantee authorization isolation**: if Orders accepts a wrong-audience token, separate-process deployment does not fix the policy flaw.

## 19. Multiple ASs: selecting routes based on trusted sources

When an application has multiple tenants/ASs, the principle is:

**Select the trust domain first**, then **send the token only to the permitted AS of that trust domain**.

### Acceptable routing sources

| Source | When usable? | What must be verified |
|---|---|---|
| **Gateway-configured request path/hostname** | A fixed resource route belongs to one AS. | Gateway rewrite/host canonicalization cannot be spoofed by the caller. |
| **Tenant authenticated via another trust context** | B2B tenant-specific AS. | Tenant context is not just an Internet-sent `X-Tenant`. |
| **Workload identity on an internal channel** | Service-to-service or private APIs. | mTLS/service identity and header assertion integrity. |
| **Validated token prefix contract and issuer registry** | Only when the AS designs an opaque format using prefixes for routing. | Prefix only selects a candidate endpoint; it **is not sufficient proof that the token is valid**. |
| **Unstructured raw opaque token** | Cannot determine AS by reading JSON/JWT. | Do not brute-force all ASs. |

### Do not rely on `sub` before introspection

`sub` only appears in metadata after the token has been verified. Asking the Client to send `sub` or `tenant_id` in an extra header to choose the AS is an **untrusted hint** unless verified by an independent authentication mechanism.

If AS tenant routing truly requires a user-supplied hint, you must:

- Resolve the hint against an **allowlisted AS registry**, never an arbitrary URL.
- Verify after introspection that issuer/tenant/audience match the selected trust domain.
- Fail closed on mismatch or inability to determine an endpoint.
- Block SSRF, secret/token egress, and cross-tenant lookups.
- Rate limit and audit wrong/failed AS selections.

## 20. Why not fall back to a second AS when a token is inactive?

Suppose the Primary AS returns `active:false`:

```text
Bad:
    AS A says active=false
    -> try AS B
    -> B says active=true
    -> accept token without proving B is intended issuer.
```

**Wrong:** `active:false` may mean the token belongs to another domain, but **it does not grant permission to send the raw token everywhere**. Sending credentials to the wrong trust domain can violate confidentiality and create a token oracle.

Distinguish **two models**:

1. **Failover replicas of the same AS/issuer:** if the AS contract guarantees replicas share the same trust domain, credentials, and consistency semantics, a trusted secondary endpoint can be used under a failover policy.
2. **AS/issuer from a different trust domain:** **do not** automatically forward the token just because the first endpoint returned inactive or timed out.

An **AS outage** also does not mean the token is invalid. Without eligible trusted failover or policy-valid cache, the RS must **fail closed** and clearly classify the dependency error.

### Conditions for trusted failover

- Endpoints belong to the **same AS authority** with verified TLS/service identity.
- Configured only in trusted deployment/Service Discovery.
- Replication lag/consistency and revocation freshness are measured, not assumed to be instantaneous.
- Retry/failover fits within the total introspection deadline, with bulkheads/circuit breakers.
- Never send tokens to a request-supplied URL.
- If the new endpoint returns a different response due to lag, policy must prevent “resurrecting” revoked tokens.

## 21. Should the API Gateway introspect once or each RS introspect separately?

There are three options:

| Option | Description | Security responsibility |
|---|---|---|
| **Each RS introspects the token** | Gateway forwards the request; Orders/Payments each validate against their own AS/credential. | Each RS checks active/aud/scope/tenant; AS load grows with services. |
| **Gateway introspects and forwards an identity assertion** | Gateway validates and sends trusted context to backends. | Requires gateway→backend mTLS/service identity, stripping caller headers, audience trust, and backend policies. |
| **Gateway validates then performs token exchange for backend** | Gateway exchanges the access token for a token with the downstream audience. | Requires AS support for token exchange, actor delegation, and least-privilege scopes. |

### What the Gateway must never do

```text
Client sends:
    X-Verified-User: admin
    Authorization: Bearer fake-token

Gateway does not strip X-Verified-User.
Backend trusts X-Verified-User:
    -> identity spoofing
```

If the Gateway produces trusted identity headers, it must **strip headers from the Internet, regenerate them from the authentication result, and protect the internal channel**. Backends must block direct ingress, verify route/audience/tenant, and not treat plain headers themselves as cryptographic evidence.

### The audience question

A token with audience `api://gateway` **is not by default a token for `api://orders`**. If the Gateway needs to access Orders on behalf of the Client, define a **delegation contract**; for systems requiring per-audience tokens, consider token exchange to reduce confused deputy risk.

## 22. Token exchange in RS → RS communication

If the Orders API calls the Payments API on behalf of the user:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders RS
    participant AS as Authorization Server
    participant P as Payments RS
    C->>O: Access token A, aud=orders
    O->>AS: Token exchange request (subject_token=A, target=payments)
    AS-->>O: Token B, aud=payments, reduced scope
    O->>P: Authorization: Bearer B
    P->>AS: Introspect B using payments-rs credential
    AS-->>P: active=true, aud=payments, allowed scope
    P-->>O: Authorized response
    O-->>C: Orders response
```

**RFC 8693** defines OAuth 2.0 Token Exchange. This is **an option when the AS supports it and policy permits**, not an automatic feature of opaque tokens.

### Why not forward A?

- Token A has `aud=api://orders`; Payments should not accept it.
- Token A has scopes for Orders and may not contain Payments permissions.
- Forwarding A increases the **blast radius** if a downstream service is compromised.
- Distinguishing the **user subject** from the **service actor** requires proper audit/delegation.

### Client Credentials as another option

If Orders calls Payments for a **service-owned** task not acting on behalf of a user, Payments can require a **service credential** issued specifically to the Orders workload. Never forge a user `sub` or reuse a Client bearer token as a service token.

## 23. Per-RS HTTP transport: timeout, TLS, credential, and capacity

Two RSs may use the same AS URI yet have **different SLOs and capacities**:

```text
orders-rs:
    connect budget: 200 ms
    read budget:    600 ms
    bulkhead cap:   80 in-flight

payments-rs:
    connect budget: 150 ms
    read budget:    400 ms
    bulkhead cap:   20 in-flight
```

The numbers above are **purely illustrative**; choose based on p95/p99 latency, cross-region RTT, AS capacity, rate limits, and API deadlines.

### Spring HTTP client configuration

With Spring Security 6.5+ `SpringOpaqueTokenIntrospector`, you can pass `RestOperations` via the builder and define a separate HTTP client per RS:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(200);  // ms, example
requestFactory.setReadTimeout(600);     // ms, example

RestTemplate ordersHttpClient = new RestTemplate(requestFactory);

// SpringOpaqueTokenIntrospector.withIntrospectionUri(ordersUri)
//     .clientId(ordersRsId)
//     .clientSecret(ordersRsSecret)
//     .restOperations(ordersHttpClient)
//     .build();
```

**Important warning:** `SimpleClientHttpRequestFactory` is an easy-to-follow example, not a production HTTP connector with optimal pooling. The timeouts above **do not guarantee a total request deadline**: DNS, TLS, connection pool, partial reads, retries, and queueing can exceed the sum; choose an HTTP client with deadlines, TLS/certificate validation, max response size, cancellation, and metrics appropriate for your real stack. Timeout setter APIs may vary by Spring Framework version.

### Do not share an unbounded pool

If Orders handles 500 req/s and Payments handles 20 req/s, a shared pool without partitions/bulkheads allows Orders to exhaust connections to the AS and cause Payments timeouts. You can separate clients/pools per RS or enforce **separate concurrency quotas** on a shared pool. Both approaches require overload testing.

### Do not log sensitive information

- Do not log `Authorization` headers containing introspection credentials.
- Do not log the `token=...` form body sent to the AS.
- Do not use raw tokens as metric labels, visible cache keys, or trace baggage.
- Do not include AS URI + client secret in exception responses.
- Use **request IDs** and outcome codes rather than tokens for correlation.

## 24. Introspection caching must reflect each RS's identity and permissions

One way to optimize AS load is short-lived caching of introspection results per contract. With multiple RSs, **cache keys and cached content** must bind to the proper context, not just the raw token.

### Wrong: global cache by token string

```text
GLOBAL_CACHE["opaque-A"] = {
    active: true,
    scope: "orders:read",
    aud: ["api://orders"]
}

Payments RS sees same raw token:
    cache HIT
    -> blindly trusts active=true and grants payments access
```

**In practice, safe code must still check audience after a cache hit**, yet an unnamespaced shared cache can leak metadata or cause logic errors when each RS is allowed to see a different response. A cache entry for `orders-rs` is not automatically equivalent to an introspection result for `payments-rs`.

### Context-bound cache key

```text
cache_key = HMAC-SHA256(
    internal_cache_secret,
    length_prefixed_encode(
        AS_trust_domain,
        introspection_RS_identity,
        expected_audience,
        trusted_tenant_context,
        policy_version,
        raw_opaque_token
    )
)
```

**HMAC** reduces the risk of exposing raw credentials in Redis keys, metrics, or dumps compared to writing the token directly. The HMAC secret must be protected, rotated under control, and key encoding must use unambiguous framing to prevent string collisions.

### Context must not come from caller claims

Do not use caller-supplied `?tenant=foo`, `X-Issuer`, or `X-Audience` values as evidence to pick an AS or build a trusted cache key. With a multi-tenant AS, tenant context must be independently authenticated or tied to verified route/service configuration.

### Positive/negative TTL

| Result | When can it be cached? | Primary risk |
|---|---|---|
| **`active:true`** | Permitted by AS/policy; TTL does not exceed `exp` or revocation freshness budget. | A revoked/expired token remains accepted until cache expiration. |
| **`active:false`** | Only when the AS **actually** returned inactive, caching is permitted, and TTL is very short/zero. | Newly issued tokens or AS replica lag may be falsely denied. |
| **Timeout/5xx/HTTP 401 due to RS credential** | **Never** store as active/inactive. | Masks dependency failures and corrupts token state. |

### Shared Redis vs. local cache

**Local per-RS cache** isolates well and is simple, though different nodes may have different metadata freshness. **Shared Redis** increases hit rate but becomes a new trust boundary; it requires per-RS ACLs, TLS, encryption/retention, namespaces, TTLs, max-size limits, and policies preventing metadata leakage.

If the AS introspection response includes `Cache-Control: no-store`, honor that policy; **do not store a derived principal or inactive marker and claim you are “not caching the response”**.

## 25. Fail-closed behavior and resilience must be isolated per RS

A Payments RS should not suffer a full outage merely because the Orders RS experiences a traffic spike or the Orders AS becomes unavailable.

```mermaid
flowchart TD
    O["Orders requests"] --> OC["Orders bulkhead / circuit / cache"]
    P["Payments requests"] --> PC["Payments bulkhead / circuit / cache"]
    OC --> OA["Orders trusted introspection endpoint"]
    PC --> PA["Payments trusted introspection endpoint"]
    OA --> OR{"AS response?"}
    PA --> PR{"AS response?"}
    OR -->|"active=true + valid claims"| OKO["Orders authorization"]
    OR -->|"inactive"| DO["Deny token"]
    OR -->|"timeout / error"| FO["Fail closed"]
    PR -->|"active=true + valid claims"| OKP["Payments authorization"]
    PR -->|"inactive"| DP["Deny token"]
    PR -->|"timeout / error"| FP["Fail closed"]
```

### Per-RS time budgets

| RS | API latency target (illustrative) | Introspection deadline (illustrative) | Cache policy |
|---|---|---|---|
| Orders | 1,200ms | 400ms | Short caching allowed per AS contract. |
| Payments | 800ms | 250ms | Prioritize tight freshness for refunds. |
| Profile | 1,500ms | 600ms | Minimize PII in cached attributes. |

**There is no universal timeout number in RFC 7662**. These numbers merely illustrate budget proportions. Measure p95/p99 and latency under AS overload. The Gateway timeout should exceed the corresponding RS budget so the RS can handle errors cleanly.

### Retries must not turn into “try another AS”

Controlled retries make sense only within **the identified trust domain**, against allowlisted AS replicas and within a total deadline. Valid `active:false`, missing scope, and wrong audience **are not transient errors to retry**.

### Circuit breakers also have scope

Separate breakers by AS/cluster/trust domain or RS workload, avoiding a single global breaker that inadvertently blocks APIs using other ASs. However, **circuit OPEN does not mean “skip authentication”**. Without a valid policy-compliant cache entry, protected requests must **fail closed**.

### HTTP error classification

| Error source | Meaning | Typical RS outcome |
|---|---|---|
| Missing bearer token on protected route | No authentication credential present. | 401. |
| AS returns `active:false` | AS does not recognize/disclose token. | 401 `invalid_token` commonly. |
| AS `active:true` but missing scope | Authentication succeeded, authorization insufficient. | 403 `insufficient_scope` when appropriate. |
| AS returns 401 due to wrong **RS credential** | AS rejects the RS's identity. | Deny access; operational error, do not conclude token expired. |
| AS timeout/5xx | No trustworthy active conclusion. | Fail closed; HTTP 503 may be a custom contract, not guaranteed by default. |
| Gateway deadline exceeded | Upstream did not respond in time. | Gateway may return 504. |

**Never include raw tokens/secrets or internal AS paths in error responses**. Specific HTTP mappings must be integration-tested against the application's framework/error handler; do not assume all Spring Security versions produce identical statuses.

## 26. Token binding in multi-RS systems

When tokens are bound to keys or certificates, introspection **`active:true` does not complete authentication**.

### DPoP per RFC 9449

With DPoP, the Client may send:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DPOP_ACCESS_TOKEN
DPoP: <SIGNED_DPOP_PROOF_JWT>
```

AS introspection may return `cnf.jkt` metadata; the RS must verify the **signed proof**, `htm`, `htu`, `iat`, `ath`, `jti`/nonce, and key thumbprint per profile. **Each RS has its own actual URL/HTTP method**, so a proof valid for Orders is not automatically valid for Payments.

### mTLS certificate-bound access tokens per RFC 8705

The RS must validate the TLS Client certificate and match the binding against `cnf["x5t#S256"]` if required by the AS/token profile. Backends must not trust an externally set `X-Client-Cert`; if the Gateway terminates TLS and forwards certificate info, internal transport needs explicit integrity/service authentication.

### Two very different kinds of mTLS

| Connection | What is mTLS used for? | Impact |
|---|---|---|
| **RS→AS introspection** | AS authenticates the RS as a client authorized to query tokens. | Restricts who can introspect/receive metadata. |
| **OAuth Client→RS API** | RS verifies the Client possesses the key/certificate bound to the access token. | Prevents stolen tokens from being used without the key. |

**Having mTLS on RS→AS does not prove Client→RS has sender binding.** And **introspection caching** must never cache the previous request's DPoP `jti`/HTTP proof check to reuse on a new request.

### Preventing downgrade

If the Payments API requires sender-constrained tokens, do not let plain Bearer tokens pass just because introspection returned `active:true`. Proof/certificate verification must run **before sensitive business logic executes**.

## 27. Audit, privacy, and data minimization per RS

Different RSs usually need different information:

```json
{
  "active": true,
  "sub": "pseudonym-orders-A7",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

The Orders API may not need `email` or `phone_number`. The Profile API has different access privileges. The AS can return **different metadata sets per introspection caller**, yet the RS must still enforce access control.

### Safe logging

Log at the operational level:

```json
{
  "service": "orders-api",
  "route_group": "orders",
  "as_cluster": "auth-commerce",
  "introspection_outcome": "active",
  "audience_match": true,
  "authorization_outcome": "denied",
  "reason": "object_owner_mismatch",
  "request_id": "REQ-EXAMPLE-7F"
}
```

Do not log:

- Raw bearer tokens or HTTP `Authorization` headers.
- RS `client-secret`/private keys.
- Full introspection request bodies `token=...`.
- Full principal attributes containing PII.
- `sub`/email/username as high-cardinality metric labels.

**A pseudonymous `sub` is still an identifier usable to correlate activity**, so govern retention and audit read permissions. Never promise absolute anonymity merely because opaque tokens are used.

### Metrics split by RS/AS

Suggested metrics:

```text
introspection_duration_seconds{resource="orders", as="commerce"}
introspection_outcome_total{resource="payments", result="timeout"}
introspection_cache_hit_total{resource="orders", type="positive"}
introspection_circuit_state{as="commerce"}
introspection_credential_error_total{resource="payments"}
authorization_denied_total{resource="orders", reason="audience"}
```

These are **application-defined names**, not built-in Spring Security metrics. `resource`/`as` labels should come from a small allowlisted value set, containing no raw tokens or user IDs.

## 28. Unit testing the audience decorator: active does not mean right RS

A JUnit 5 example using a fake `OpaqueTokenIntrospector` to test `AudienceCheckingIntrospector` from Section 15:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceCheckingIntrospectorTest {

    private OpaqueTokenIntrospector fakeAs(String audience) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "usr-A9",
            Map.of(
                "sub", "usr-A9",
                "aud", List.of(audience),
                "scope", "orders:read"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    @Test
    void ordersTokenIsAcceptedForOrdersAudience() {
        var inspector = new AudienceCheckingIntrospector(
                fakeAs("api://orders"), "api://orders");

        var principal = inspector.introspect("TEST_TOKEN");

        assertEquals("usr-A9", principal.getAttribute("sub"));
    }

    @Test
    void ordersTokenIsRejectedForPaymentsAudience() {
        var inspector = new AudienceCheckingIntrospector(
                fakeAs("api://orders"), "api://payments");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("TEST_TOKEN"));
    }

    @Test
    void missingAudienceIsRejected() {
        OpaqueTokenIntrospector fake = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    "usr-A9",
                    Map.of("sub", "usr-A9"), List.of());

        var inspector = new AudienceCheckingIntrospector(
                fake, "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("TEST_TOKEN"));
    }
}
```

**Limitation:** `fakeAs(...)` creates a synthetic principal — **there is no AS HTTP call** and it does not prove real `active` state. It only tests the decorator's **exact audience policy**. Separate tests are needed for HTTP introspection and `SecurityFilterChain` routing to ensure Orders requests never use Payments credentials.

### Testing multiple audiences

If the AS returns:

```json
{"active":true,"aud":["api://orders","api://reports"]}
```

`AudienceCheckingIntrospector("api://orders")` may accept, whereas `AudienceCheckingIntrospector("api://payments")` must reject. **After accepting the audience, scope/object policies remain mandatory**.

## 29. Integration testing routing: each request calls only its permitted AS

A strong test requires **two independent mock HTTP introspection servers**, such as WireMock:

```text
AS Orders:
  URL: http://localhost:<orders-port>/introspect
  expected Basic credential: orders-rs:test-orders-secret
  response for TEST_ORDERS_A:
      active=true, aud=["api://orders"], scope="orders:read"

AS Payments:
  URL: http://localhost:<payments-port>/introspect
  expected Basic credential: payments-rs:test-payments-secret
  response for TEST_PAYMENTS_B:
      active=true, aud=["api://payments"], scope="payments:read"
```

**Localhost HTTP is only for integration tests**; production must use HTTPS and certificate validation.

### Verification steps

1. Start two stub servers on **two different ports**, using test credentials.
2. Bind `app.security.orders.*` and `app.security.payments.*` to the respective test URIs/credentials.
3. Send `GET /orders/{id}` with token A and a matching subject/ownership fixture.
4. Verify **only the Orders AS receives `POST /introspect`** with credential `orders-rs`; the Payments AS receives **0 calls**.
5. Send `GET /payments/{id}` with token B and verify the reverse.
6. Send Orders token A to `/payments/{id}`: the Payments path must **use the Payments introspector**, then reject if the AS returns `active:false` or wrong audience.
7. Alter `@Order`/`securityMatcher` in a test fixture to prove the test actually catches overlapping chains, then restore the valid configuration.
8. Test `/unknown`: fallback deny, with no controller side effects.
9. With an active token having the right scope but wrong owner/tenant, ensure no cross-tenant read or write occurs.

### “Wrong-AS token” scenario

A fake Payments AS is configured to return:

```json
{
  "active": false
}
```

For Orders token A, the Payments RS must reject it; **it must not see false and then try the Orders AS to “rescue” the token**. What must be asserted is **0 requests from Payments logic to the Orders AS**, not merely HTTP 401 from the Payments route.

### What the `opaqueToken()` test helper does not test

`SecurityMockMvcRequestPostProcessors.opaqueToken()` can construct a mock OAuth2 authentication to test Controller/scope rules. It **normally bypasses HTTP introspection**; therefore, a test relying solely on that helper **cannot prove** the route sent the right HTTP Basic credential to the right AS.

You must have **HTTP fake-AS integration tests** or tests of the real introspector/HTTP client; combine them with unit authorization tests rather than substituting one for the other.

## 30. Example test for chains and blocking cross-service tokens

If you only want to test **authorization routing at the Servlet layer**, you can build a MockMvc request with an opaque-token fixture:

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
class MultiRsRouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ordersScopeDoesNotGrantPaymentsRoute() throws Exception {
        mvc.perform(get("/payments/00000000-0000-0000-0000-000000000042")
                .with(opaqueToken()
                    .attributes(attrs -> {
                        attrs.put("sub", "usr-A9");
                        attrs.put("aud", List.of("api://orders"));
                    })
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Condition:** the test application uses the HTTP rules from Section 16, with Spring Security Test and `@AutoConfigureMockMvc`. This test proves **Payments GET requires `SCOPE_payments:read`**, so a fixture having only `SCOPE_orders:read` is denied. **It does not prove the Orders audience validator ran** because `opaqueToken()` synthesized the authentication; tests like Sections 28–29 are required to verify actual audience and AS routing.

### Do not assert only 403

For POST operations like refunds, tests must also assert:

- No new payment ledger row was created.
- No refund event/command was emitted.
- No ownership/tenant isolation was breached.
- No raw access token/PII appeared in error responses or logs.

Returning the right HTTP status after a side effect already occurred before authorization is still a **critical vulnerability**.

## 31. Multi-Resource-Server test matrix

| ID | Scenario | Expected verification |
|---|---|---|
| **R01** | Orders token, Orders aud, valid scope/tenant/owner. | Orders route succeeds after introspecting the right AS. |
| **R02** | Orders token sent to Payments. | Payments rejects; no fallback to Orders AS. |
| **R03** | Payments token sent to Orders. | Orders rejects; does not use Payments metadata. |
| **R04** | Token active but `aud` missing; RS requires audience. | Fail closed; do not treat `active:true` as sufficient. |
| **R05** | `aud` is String `api://orders`. | Exact match passes at Orders, does not match Payments. |
| **R06** | `aud` is List containing Orders and Reports. | Accepted only by RSs whose policy allows the respective audience. |
| **R07** | `aud=api://orders-admin` at Orders. | Not accepted via `startsWith` substring check. |
| **R08** | Token has right audience but lacks route scope. | 403; no side effects executed. |
| **R09** | Token has right scope but wrong tenant. | Object-level authorization denies. |
| **R10** | Token has right scope/tenant but wrong owner. | BOLA/IDOR blocked. |
| **R11** | Client Credentials token used on user-only endpoint. | Enforce dedicated service policy or reject; do not fake user subject. |
| **R12** | AS HTTP 200, `active:false`. | No authenticated principal created; do not probe other ASs. |
| **R13** | AS HTTP 401 due to wrong Orders RS credential. | Fail closed, RS→AS error; do not log “Client token expired”. |
| **R14** | AS HTTP 429/500. | Fail closed; no fake inactive cache entry. |
| **R15** | Orders AS times out while Payments AS is healthy. | Payments is not falsely blocked by a global circuit breaker. |
| **R16** | Shared HTTP client pool hits Orders load spike. | Bulkhead/per-RS quota protects Payments. |
| **R17** | Two `SecurityFilterChain` beans missing `securityMatcher`. | Test catches first chain matching wrong routes. |
| **R18** | Duplicate `@Order` or fallback chain placed earlier. | Test catches blocked/misrouted requests; fix order. |
| **R19** | `@Primary` shared introspector across all chains. | Test catches wrong AS/credentials/validator. |
| **R20** | Unknown route `/admin-unknown`. | Catch-all deny; not accidentally public. |
| **R21** | Real health endpoint needs public access. | Explicit dedicated rule; do not relax full fallback. |
| **R22** | Gateway rewrites `/api/orders` to `/orders`. | Backend matcher checks the **post-rewrite path**. |
| **R23** | Caller sends `X-Issuer` to pick AS. | Must not route raw token to arbitrary AS. |
| **R24** | Caller sends `X-Tenant-Id`. | Never becomes trusted principal/issuer unless authenticated. |
| **R25** | Opaque token has no parseable issuer. | AS routing uses trusted resource context. |
| **R26** | AS1 returns `active:false` for an AS2 token. | Do not forward token to AS2 without routing trust. |
| **R27** | Failover between two replicas of same issuer. | Only via allowlist/trust contract, within timeout budget. |
| **R28** | AS replica has not replicated revocation. | Measure revoke→deny; do not accept stale active past SLA. |
| **R29** | Orders positive cache read by Payments. | Must not share metadata/authorization across wrong namespace. |
| **R30** | Orders negative marker hit by Payments. | Namespace includes RS identity, caller permission, and audience. |
| **R31** | AS returns `Cache-Control: no-store`. | Do not store response/derived metadata against policy. |
| **R32** | Token `exp` passed while positive cache remains. | Reject regardless of cache entry. |
| **R33** | AS outage and cache TTL expired. | Fail closed; do not use last-known principal. |
| **R34** | DPoP-bound token missing proof at Payments. | Sender-bound route rejects despite `active:true`. |
| **R35** | mTLS-bound token has wrong client cert. | Reject; do not downgrade to bearer. |
| **R36** | Orders secret rotated while Payments unchanged. | Orders reconnects cleanly; Payments stays operational. |
| **R37** | Client→RS token sent to AS in URL query. | Test detects and fixes credential leak; use form POST. |
| **R38** | AS Basic credential logged in APM/logs. | Redaction; no RS secret leaked. |
| **R39** | OAuth Client `client_id` mistaken for RS client identity. | Audit/authorization tests distinguish the two client ID types. |
| **R40** | Orders calls Payments with Orders-aud token. | Payments rejects; use token exchange/service credential per contract. |
| **R41** | `@PreAuthorize` bypassed via self-invocation. | Test Spring-managed proxy and ensure side effects blocked. |
| **R42** | Gateway trusted header spoofed by Client. | Gateway strips/overwrites; backend verifies service identity. |
| **R43** | Tenant AS URI changed during deployment. | Allowlisted config only; no token leakage to wrong endpoint. |
| **R44** | Token guessing increases introspection calls. | Rate limits, bulkheads, cache quotas defend against AS DoS. |
| **R45** | Multi-audience token valid at two RSs with different scopes. | Each RS enforces its own route/object authorization. |

### Prioritizing cross-RS tests

Cases **R02, R03, R04, R07, R17–R19, R23–R26, R29–R30, R34–R35, and R40** are especially critical because they catch **token confusion, wrong-AS routing, cache pollution, and sender-binding downgrade**. These defects are hard to spot if you only test valid tokens at a single RS.

### Testing resilience, not just HTTP status

When a request is unauthorized:

- No DB updates or unauthorized business events occur.
- No AS credential from another RS is used.
- No calls are made to a second AS outside the identified trust domain.
- No raw tokens/private certificate material appear in logs.
- No positive-cache success entry is created from a timeout/AS 5xx.
- No negative-cache marker is created from a wrong-audience error on an active token.

**Tests must observe side effects and outbound introspection calls**, not merely assert an HTTP 401/403.

## 32. Rollout scenario: splitting one shared introspector into two

Many systems start with:

```text
One Spring Boot application
    OpaqueTokenIntrospector (shared)
        AS URI = commerce/introspect
        client = api-shared-rs
    Routes:
        /orders/**
        /payments/**
```

Later they want to separate permissions and operations:

```text
Two logical RS configurations
    ordersIntrospector:
        AS URI = commerce/introspect
        client = orders-rs
        aud = api://orders

    paymentsIntrospector:
        AS URI = commerce/introspect
        client = payments-rs
        aud = api://payments
```

### Safe migration steps

1. **Inventory** all routes, AS/issuers, token audiences, scopes, RS credentials, and downstream callers.
2. **Standardize contracts**: the AS issues tokens with expected `aud`/scopes and grants proper introspection permissions to each RS.
3. **Provision separate RS identities** on the AS; do not revoke the old credential until routes using the new identity are tested.
4. **Prepare per-RS beans** with `@Qualifier` and audience validators; do not turn global fallback into allow-all.
5. **Migrate routes in a controlled manner** to the matching `securityMatcher` chains; test chain ordering.
6. **Test with both old and new tokens**: old tokens' audiences may not match the new policy. Do not temporarily disable `aud` validation to hide migration errors; use a proper token re-issuance/migration plan.
7. **Partition caches**: include policy version/RS caller in the namespace; do not reuse old entries from the shared identity.
8. **Partition HTTP pools/circuits/metrics** and set timeouts per each API's SLO.
9. **Canary deploy** with security test traffic; monitor 401/403s, AS credential errors, and failed matchers.
10. **Rotate/revoke the shared RS credential** after confirming no routes still depend on it; follow the AS rotation process.

### Rollback plan

Rollback must have **clear security boundaries**. Never “temporarily let Payments accept Orders tokens” to restore uptime. You can roll back binary/config to a version that **still validates audience/scope properly** with a credential still permitted by the AS, or safely reject part of the traffic until fixed.

**Never paste client secrets into tickets or CI/CD logs** while investigating why a canary returns AS HTTP 401. Use secret references/versions and redacted telemetry.

### Compatibility with legacy tokens

If previous tokens had `aud=["api://commerce"]` and post-migration requires `api://orders`, do not assume the two audiences are equivalent. You can:

- Re-issue access tokens with the new audience via the AS.
- Maintain a **time-bounded, approved transition policy** if justified, explicitly scoping RS/tenant/TTL.
- Keep a dedicated compat API endpoint during the transition window, with telemetry/alerts.

**Never open an accept-all audience rule**, even if labeled “temporary”, without a threat model and sunset date.

## 33. Runbook: one RS receives mass 401s after a configuration change

### Symptoms

- Orders works; Payments returns 401 on every request.
- AS logs show many introspection credential errors for `payments-rs`.
- Or Payments receives many `active:true` tokens whose audience does not match.

### Step 1: Classify the failure by layer

```text
Incoming API request
    |
    +-- No/invalid Bearer header?
    |
    +-- Wrong SecurityFilterChain selected?
    |
    +-- Correct OpaqueTokenIntrospector bean injected?
    |
    +-- Correct trusted AS URI / RS credential?
    |
    +-- AS returns active:false?
    |
    +-- AS returns active:true but aud/scope invalid?
    |
    +-- Timeout / TLS / cache issue?
    |
    +-- Object-level authorization denied?
```

**Do not lump every HTTP 401 together as “user token expired”.** A wrong RS credential or AS outage is an operational failure completely distinct from a revoked bearer token.

### Step 2: Verify the right identity and route

- Is the service/route running through the Orders chain or the Payments chain?
- Are `@Order`/`securityMatcher`/Gateway rewrites correct?
- Is the AS URI an **allowlisted endpoint in the right trust domain**?
- Was the RS credential mis-revoked/rotated, did a cert expire, or is it missing permissions?
- Does the expected audience match AS-issued tokens in the migration window?
- Are positive/negative caches namespaced by RS and policy version?

Never print raw HTTP `Authorization` headers, tokens, or secrets to a debug console.

### Step 3: Recover without bypassing authorization

1. If matcher/bean wiring is wrong, **fix the configuration** and deploy via rollback/canary process.
2. If the AS credential expired, **rotate the proper RS identity**; do not borrow another RS's secret temporarily.
3. If the AS is timing out, apply timeouts/bulkheads/circuit breakers and trusted same-issuer replicas when the contract allows; never accept a fake `active:true`.
4. If tokens have the wrong audience due to migration, request **tokens with the right audience**; do not allow Payments tokens to access Orders.
5. If cache was polluted, **invalidate the affected namespace** and continue checking the AS; do not disable verification.
6. Monitor auth success/failure, AS introspection calls, wrong-audience denials, and object-level side effects.

### Step 4: Postmortem

Record:

- Root cause (chain match, AS permission, audience, cache, network, or token issuance).
- Impact duration and affected RSs/tenants.
- Was there cross-RS unauthorized access or only an availability error?
- What tests were missing during secret rotation/migration?
- How to detect earlier via per-RS metrics and integration tests.

**When you cannot yet confirm the config is right, prefer denying protected actions rather than allowing all Bearer tokens to restore traffic.**

## 34. Anti-patterns prone to multi-Resource-Server vulnerabilities

| Mistake | Consequence | Fix |
|---|---|---|
| One singleton `OpaqueTokenIntrospector` shared across all RSs without policy. | Wrong AS/credential/audience and large blast radius. | Per-RS introspector, chain-specific injection. |
| Treating separate introspection URIs as enough without checking audience. | Active tokens from RS A can access RS B. | Exact audience validator + AS access policy. |
| Using the same introspection client secret system-wide. | Compromising one service impacts all RSs; hard to audit. | Separate credentials, rotation/least privilege. |
| Confusing response `client_id` with RS credential identity. | Wrong actor in audits and authorization. | Distinguish OAuth Client from introspection client. |
| Letting callers pick the AS URI. | SSRF; raw token sent to attacker. | Trusted route/issuer registry, allowlist. |
| Trying every AS until one says `active:true`. | Token disclosure and confused deputy. | Select trust domain first; no token fishing. |
| AS `active:false` → fall back to another issuer. | Bypasses introspection authorization, wrong trust. | No cross-issuer fallback. |
| AS timeout → construct success principal. | Fail open. | Fail closed; unexpired cache only when policy allows. |
| Catching `BadOpaqueTokenException` broadly and caching inactive. | Local wrong-audience rejection treated as AS inactive. | Negative cache strictly on AS `active:false`. |
| Global positive cache keyed by raw token. | Metadata used with wrong caller/audience/tenant. | HMAC + trusted namespace + TTL. |
| Skipping audience/tenant/owner checks on cache hit. | Cross-resource/cross-tenant access. | Full authorization on every request. |
| Marking Orders introspector `@Primary` and letting Payments auto-inject it. | Payments uses wrong AS/credentials. | Explicit `@Qualifier` per chain. |
| Forgetting `securityMatcher` or `@Order`. | Requests hit the wrong filter chain. | Integration test full route matrix. |
| Catch-all `permitAll` to fix migration 401s. | Unintended public endpoints. | Fallback deny; explicit public routes. |
| JWT-parsing an opaque token to get `iss`. | Untrusted result / parse failure. | Trusted AS routing; introspection. |
| Using caller-sent `X-Audience` as expected aud. | Audience bypass. | Expected audience from deploy/policy. |
| Treating `orders:read` as permission for any order. | BOLA/IDOR. | Subject/tenant/owner policy. |
| Forwarding Orders token to Payments despite wrong aud. | Downstream token replay/trust confusion. | Token exchange/service credential. |
| Using RS→AS mTLS in place of Client→RS proof. | Assuming token is sender-constrained when it is not. | Verify each binding at the proper hop. |
| Caching DPoP `jti` proof like introspection metadata. | Replaying proof across HTTP requests. | Per-request proof/replay validation. |
| One cluster-wide HTTP pool/circuit without quotas. | Noisy-neighbor, cascading outages. | Per-RS/AS bulkheads and budgets. |
| Logging raw tokens or secrets to debug routing. | Credential leak. | Redacted telemetry + request IDs. |
| Using only `opaqueToken()` MockMvc tests without fake AS HTTP. | Misses wrong URI/Basic credential bugs. | Real introspection integration tests. |
| Rolling back by disabling audience validation. | Increases unauthorized access risk. | Rollback preserving security invariants and migration tokens. |

## 35. Production checklist and self-check questions

Before deploying multiple Resource Servers using opaque tokens to production:

1. **Inventory** all RSs, AS/issuers, audiences, scopes, tenants, and OAuth Clients.
2. **Identify each RS** at the introspection endpoint with separate credentials/roles following least privilege when the AS supports it.
3. **Connect only to trusted AS URIs** from allowlisted config/registries; never test tokens against every issuer.
4. **Protect RS→AS credentials**, TLS, and secret/certificate rotation; do not confuse with the OAuth Client `client_id`.
5. **Configure `OpaqueTokenIntrospector` properly per RS** or ensure AS/RS isolation under an explicit contract.
6. **Verify exact-match audience** and Boolean `active:true`; active tokens with the wrong audience must be rejected.
7. **Check route scopes/roles** and object-level permissions by subject/tenant; never use global `isAuthenticated()` for all actions.
8. **If multiple chains run in one Spring Boot process**, use `@Qualifier`, `securityMatcher`, `@Order`, and fallback deny.
9. **If multiple microservices**, isolate config/env/secrets/network/cache across deployments.
10. **If multiple ASs**, route to the AS via trusted resource/trust context before sending the opaque token.
11. **Do not fall back to another issuer** when the AS returns inactive, times out, or an RS credential fails.
12. **If the Gateway performs authentication**, protect Gateway→backend and prevent Client spoofing of headers/identity context.
13. **Use token exchange/service credentials** for RS→RS when audience delegation differs; never forward tokens arbitrarily.
14. **Partition caches by AS/RS/audience/tenant/policy version**, with TTLs respecting `exp`/revocation SLA/`no-store`.
15. **Isolate resilience budgets/circuits/bulkheads** by RS or AS trust domain; fail closed when verification is impossible.
16. **Verify sender-binding** (DPoP/mTLS) on every request if that token type is required.
17. **Data minimization/secret hygiene**: never log raw bearers, introspection secrets, or full PII claims.
18. **Test cross-RS**: token A used at B, secret A used at B, wrong AS, missing audience, chain overlap.
19. **Test outages and revocation** per AS/RS; never confuse `active:false` with timeouts/AS HTTP 401.
20. **Canary deploy and roll back safely**, never disabling audience validation to “fix” a migration.

### Review questions

**1. Can two RSs using the same introspection URI still have “separate configurations”?**  
Yes. They can use **separate RS credentials, introspection permissions, audience validators, HTTP clients, caches, and timeout policies** even when the URI is identical.

**2. If the AS returns `active:true` for an Orders token, may Payments accept it?**  
No, if `aud` does not permit Payments or Payments scopes/policies are missing. `active:true` does not mean a token is valid for every RS.

**3. Is `client_id=orders-web` in an introspection response the Orders RS's credential?**  
No. That is typically the OAuth Client issued the token. The Orders RS uses a **separate** credential to call the AS.

**4. Why not try an opaque token against multiple ASs to find its issuer?**  
Because doing so can expose the raw bearer token to an AS in the wrong trust domain, create SSRF/confused deputy issues, and mask routing bugs. The AS must be chosen from trusted context beforehand.

**5. What happens if two `SecurityFilterChain` beans have `@Order` but no `securityMatcher`?**  
The earlier chain may match every request and the later chain will never run. Chain matchers/order and fallback denial must be verified with integration tests.

**6. Can an introspection cache be shared between Orders and Payments?**  
Only when **namespace, caller permissions, audience, tenant, TTL, and metadata isolation** are properly designed. By default, never share a single global entry keyed by raw token.

**7. If the Gateway already introspected the token, does the backend still need authorization?**  
Yes. The backend must trust the Gateway→backend context and still verify **scope, audience, tenant, and object permissions** per contract; never trust Internet-supplied identity headers.

**8. What should Orders do if it wants to call Payments using a token with `aud=api://orders`?**  
If the AS supports it and policy permits, request **token exchange** to the Payments audience; or use a dedicated service credential when the task does not represent a user.

**9. If there is mTLS between RS and AS, is the Client→RS token automatically sender-bound?**  
No. Those are two different hops; DPoP/mTLS certificate binding must be checked separately on Client→RS when required.

**10. The AS times out on Payments while Orders is healthy — should Payments skip introspection?**  
No. Payments must **fail closed** if no permitted valid cache exists; use resilience isolation to prevent cascading failures without skipping authentication.

**Key takeaway:** **Per-server introspection configuration means isolating token verification authority per Resource Server**, not merely changing URLs. With multiple RSs, each resource must know **which trusted AS, which RS credential, which expected audience, which scopes and resource permissions, and which TTL and resilience policies apply**. Spring Security supports separate `OpaqueTokenIntrospector` and `SecurityFilterChain` beans, yet the architecture must proactively prevent **token/AS confusion, cache contamination, wrong audiences, Gateway bypasses, and missing sender binding**. An `active:true` token only begins authorization — it does not end it.

### Standards and API references

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Architecture: SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — SecurityFilterChain](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/SecurityFilterChain.html)
- [Spring Security Test — MockMvc OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)


