# Verifying Token Issuer, Audience, Lifetime, and Scope

## Context and Goal

In **Spring AI MCP**, an AI application can connect to an **MCP Server** to invoke tools, read resources, and retrieve prompt templates. When an MCP Server is exposed on a network over **Streamable HTTP**, the connection needs more than protocol compliance: it must determine **who is calling**, **who issued that access token**, **which server it was issued to access**, **whether it is still valid**, and **what actions it is permitted to perform**.

That is the purpose of the four checks covered in this lesson of the **MCP Authentication and Connection Security** chapter:

- **Issuer — `iss`:** is the token's issuing authority in the trusted set?
- **Audience — `aud`:** is the token genuinely intended for this MCP Server rather than a different API?
- **Lifetime — `exp`/`nbf`:** is the token expired, not yet valid, or outside the allowed time window?
- **Scope — `scope`/`scp`:** does the token carry the specific permissions required for the operation and data being accessed?

These four checks must accompany **signature verification or introspection**, transport checks, user identification, and **authorization on business objects**. Simply reading claims from a JWT without verifying the token is **not authentication**.

After this lesson, you can:

1. Distinguish HTTP transport authentication from MCP's `tools/call`, `resources/read`, and `prompts/get` mechanisms.
2. Design trust boundaries among MCP Client, MCP Server, Authorization Server, and backend.
3. Verify JWT access tokens (signature, issuer, audience, expiration, not-before) or introspect opaque tokens.
4. Configure Spring Security OAuth2 Resource Server with an **explicit audience validator**.
5. Map scopes to read/write permissions per tool, resource, and prompt while enforcing tenant/ownership checks.
6. Distinguish **401 Unauthorized** from **403 Forbidden**, and handle expired tokens and OAuth discovery.
7. Prevent token passthrough, audience confusion across multiple MCP Servers, and data leakage through logs/caches.
8. Thoroughly test forged tokens, wrong issuer/audience, expiration, missing scopes, and cross-tenant permissions.

> **Version Limits:** This document describes OAuth 2.0, JWT, and MCP HTTP authorization principles alongside modern Spring Security patterns. MCP and Spring AI evolve across releases; how *protected resource metadata*, OAuth discovery, auth flows, and starter properties are published must be checked against the pinned **MCP protocolVersion** and Spring AI/Spring Security dependencies. Examples use **simulated** `example.test` domains, issuers, scopes, and JWT payloads; no token or endpoint is usable in the real world.

## 1. An MCP Server Is a Protected Resource

When an MCP Server serves Streamable HTTP, the HTTP endpoint acts as an **OAuth 2.0 protected resource** (resource server). The MCP Client obtains an appropriate access token from an **Authorization Server** (AS) and sends it when calling the MCP endpoint.

~~~mermaid
flowchart LR
    User["User / application"] --> App["Spring AI + MCP Client"]
    App -->|"OAuth authorization flow"| AS["Authorization Server"]
    AS -->|"Access token"| App
    App -->|"HTTPS Authorization: Bearer token"| MCP["MCP Server: Resource Server"]
    MCP -->|"JWT signature / JWT validation or introspection"| Verify["Token verifier"]
    Verify --> Policy["Scope + actor + tenant + object policy"]
    Policy --> Handler["Tool / Resource / Prompt handler"]
    Handler --> Backend["Database / business service"]
~~~

This diagram contains **at least three security boundaries**:

| Boundary | Responsibility |
| --- | --- |
| **User → AI application** | User logs in; application knows user/tenant and enforced policy |
| **MCP Client → MCP Server** | MCP Server verifies access token, audience, scope, transport, and session |
| **MCP Server → backend** | Backend checks business authorization on orders, documents, and tenant data |

A connection working cleanly at the JSON-RPC level does not mean it is secured: if the server permits `tools/call` merely because `initialize` succeeded, another client can still perform unauthorized actions.

### 1.1. OAuth Tokens Travel in HTTP Headers, Not Tool Arguments

An illustrative request:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.test
Authorization: Bearer <ACCESS_TOKEN_DUMMY>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":17,"method":"tools/list","params":{}}
~~~

`<ACCESS_TOKEN_DUMMY>` is only a placeholder, **not a real token**. The token is passed in the HTTP `Authorization` header over the appropriate transport—**never place it in** `params.arguments`, prompts, resource URIs, query strings, or model-composed messages.

With Streamable HTTP, clients may use different HTTP operations/streams depending on the protocol; **every protected entry path** needs a consistent authentication mechanism. Never protect only `tools/call` while leaving `tools/list`, `resources/read`, or other stream endpoints freely accessible if they contain sensitive data.

### 1.2. STDIO Differs from HTTP

**MCP over STDIO** is typically launched by the client as a child process. Access depends on the trust boundaries of the **local process, OS user, file permissions, sandbox, and granted secrets**. Never blindly apply an HTTP OAuth `Bearer` middleware pattern to a STDIO pipe and claim all security is solved.

| Aspect | Streamable HTTP | STDIO |
| --- | --- | --- |
| Caller authentication | Typically OAuth bearer/HTTP auth per MCP authorization | Process/host permissions and local trust model |
| Where access token travels | HTTP `Authorization` header | No equivalent HTTP header; if the child calls external APIs, that is a separate connection |
| Checking `iss`/`aud`/`exp` | At the HTTP resource server | Only if an access token is used at an appropriate auth boundary |
| Transport defense | TLS, Origin, endpoint, session | OS isolation, executable provenance, stdin/stdout |
| Business permissions | Still required at handler/service | Still required to restrict actions/data access |

For the remainder of this lesson, the focus is on **HTTP MCP Servers protected by access tokens**.

## 2. JWT Access Tokens vs. Opaque Access Tokens

An access token does not have to be a JWT. A system may use:

**JWT (self-contained token):** the server validates the signature against public keys/JWKS from a trusted issuer, then evaluates claims and authorization. No call to the Authorization Server is needed per request unless policy requires real-time introspection/revocation.

**Opaque token:** a string carrying no claims for the resource server to parse itself. The server must use **token introspection** (or an agreed validation mechanism), verifying `active`, issuer/audience/scope, and validity attributes from the verified response.

| Criterion | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| Verify origin | Signature + issuer trust configuration | Introspection via trusted AS |
| Check `aud` | JWT `aud` claim | Token/introspection metadata carrying audience per AS |
| Check `exp`/`nbf` | Based on verified claims and clock | AS `active`/metadata and expiry, per introspection contract |
| Check scope | Verified `scope`/`scp` claims | Scopes in introspection response |
| Token revocation | Usually relies on short TTL/extra revocation strategy | Detectable when AS returns `active: false` |
| Per-request cost | Local signature check, JWKS cache/rotation | Typically a network call to introspection endpoint |

**Never assume a token is a JWT just because it has dots.** If the system issues opaque tokens, choose Spring Security's `opaqueToken` introspection path or an appropriate custom validator; splitting strings and parsing **unverified** payloads creates severe vulnerabilities.

### 2.1. What Does a JWT Usually Contain?

A typical JWT has three Base64URL-encoded segments:

~~~text
header.payload.signature
~~~

**Base64URL decoding does not mean the signature is valid.** `alg`, `kid`, and key material must be handled by the JWT decoder/validation library from **trusted issuer configuration**. Never trust a `jku` or JWKS URL specified by the token itself; doing so can turn verification into fetching attacker-controlled keys.

## 3. Four Core Claims and Verification Order

This is an **example decoded payload**, not a real signed JWT:

~~~json
{
  "iss": "https://auth.example.test/realms/support",
  "sub": "user-742",
  "aud": [
    "https://mcp.example.test/mcp"
  ],
  "exp": 1893456000,
  "nbf": 1767225600,
  "iat": 1767225600,
  "scope": "orders:read reports:create",
  "client_id": "support-assistant",
  "jti": "example-token-id"
}
~~~

`exp`/`nbf`/`iat` are **NumericDate** values in seconds since the Unix epoch. These example timestamps use very long lifetimes for readability and are **not production TTL recommendations**. Use short-lived access tokens commensurate with risk.

| Claim | Minimum Check | If Invalid |
| --- | --- | --- |
| `iss` | Equals the configured/trusted **exact issuer URL** | Reject token even if validly signed by another issuer |
| `aud` | Contains the **MCP protected resource identifier** accepted by the server | Reject token intended for another API/server |
| `exp` | Current time must be **before** expiration (within reasonable clock skew) | Reject expired access token |
| `nbf` | If present, token is not used before `not before` | Reject token not yet valid |
| `scope`/`scp` | Contains permissions required by the current operation | Reject operation lacking permissions |

Also required:

- **Valid signature and algorithm:** accept only algorithms/keys issued by the trusted AS.
- **Token type/profile where applicable:** never accept an ID token or arbitrary JWT in place of an access token.
- **`sub`/client identity:** meaningful principal matching user-delegated or machine-to-machine models.
- **Tenant/object authorization:** holding a valid scope does not by itself prove permission to read another tenant's order.
- **Transport/TLS/session:** a valid token does not exempt these controls.

### 3.1. Verification Chain

~~~mermaid
flowchart TD
    Req["HTTP request to /mcp"] --> TLS["TLS, endpoint, and Origin policy"]
    TLS --> Bearer{"Bearer access token present?"}
    Bearer -->|No| U401["401: unauthenticated"]
    Bearer -->|Yes| Format{"JWT or opaque per configuration?"}
    Format -->|JWT| Verify["Verify signature/alg/kid with trusted JWKS"]
    Format -->|Opaque| Introspect["Introspect via trusted AS"]
    Verify --> Claims["Issuer + audience + exp/nbf"]
    Introspect --> Claims
    Claims --> Valid{"Token valid?"}
    Valid -->|No| I401["401: invalid token"]
    Valid -->|Yes| Scopes{"Sufficient scopes for operation?"}
    Scopes -->|No| F403["403: insufficient scope"]
    Scopes -->|Yes| Business{"Matches actor/tenant/object policy?"}
    Business -->|No| Deny["403 or 404 per security policy"]
    Business -->|Yes| Handler["MCP handler: tools/call, resources/read..."]
~~~

The 401/403 codes illustrate standard HTTP semantics. **Do not assume every business error returns HTTP 403**: some errors may be expressed at the MCP JSON-RPC layer or tool-level `isError` after the caller passes HTTP controls.

## 4. Checking Issuer: Where Did the Token Come From?

`iss` is usually the identifying URL of the Authorization Server. The resource server must hold the **trusted issuer set in configuration**; never extract the issuer straight from a token and automatically treat that URL as trusted.

Example:

~~~text
Trusted issuer:
    https://auth.example.test/realms/support

Token 1 iss:
    https://auth.example.test/realms/support     -> may proceed with checks

Token 2 iss:
    https://auth.other-example.test/realm/foo    -> reject

Token 3 iss:
    https://auth.example.test/realms/admin       -> reject unless permitted
~~~

**A matching issuer alone does not make a token valid**: signature/AS, audience, expiry, and scopes must also be verified. A token signed by the same IAM system but issued for another service must still be blocked at this MCP Server if `aud` does not match.

### 4.1. Configuring Issuer and JWKS

For JWTs, the resource server typically discovers metadata/JWKS from the trusted issuer. In Spring Security, `issuer-uri` configures validation using issuer metadata in compatible versions.

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test/realms/support
~~~

Spring Security normally supplies default decoders and validators to check issuer and timestamps, but **never rely on this YAML snippet alone to claim `aud` is validated for the MCP resource**. Configure an explicit audience validator or audience property supported by your **exact** Spring Boot/Spring Security version.

**Never configure a JWKS URL based on an unverified JWT's `jku`.** If you must override `jwk-set-uri`, the URL must come from trusted configuration belonging to an approved issuer's infrastructure.

### 4.2. Multi-Tenant Issuers

Some IAM systems assign distinct issuer URLs per tenant; others share one issuer for all users and include a tenant claim. Both models require different validation patterns:

- **Per-tenant issuer:** maintain an allowlist of supported issuers; map each issuer to a trusted decoder/JWKS and allowed audience.
- **Shared issuer:** `iss` alone cannot identify the tenant. Check the verified tenant claim and actual permissions on the resource.
- **Dynamic tenants:** never resolve decoders from arbitrary attacker-supplied URLs. A multitenant resolver must consult a **trusted tenant/issuer registry**.

An MCP Server using a shared service account must never infer an end-user actor from `client_id` when the token represents only the application itself.

## 5. Checking Audience: Which Server Is the Token Intended For?

In a JWT, `aud` may be a string or an array of strings. The resource server must verify that the token's audience **includes the configured audience identifier for the MCP protected resource**; never compare `aud` against tool names or MCP Client names.

Suppose an application has two servers:

~~~text
MCP orders server:
  audience = https://orders-mcp.example.test/mcp

MCP billing server:
  audience = https://billing-mcp.example.test/mcp
~~~

A token with `aud=["https://orders-mcp.example.test/mcp"]` is only for orders MCP. If a user or application sends that same token to billing MCP, billing must reject it even though `iss`, signature, and `exp` are valid.

| Token Claims | Orders MCP | Billing MCP |
| --- | --- | --- |
| `aud=orders-mcp`, issuer trusted | May proceed to scope/permission checks | **Reject** audience |
| `aud=billing-mcp`, issuer trusted | **Reject** audience | May proceed to checks |
| `aud=[orders-mcp,billing-mcp]` | May proceed if resource indicator/policy allows | May proceed if policy allows |
| Missing `aud` | **Reject** per MCP access token policy | **Reject** |

The short labels in the table represent **full configured audience URIs**. Never use `startsWith("https://orders")` or substring matching to accept an audience: match the **exact identifier value**, including the path if the defined audience includes a path.

### 5.1. Why Is Audience Needed Even After Signature Verification?

This defends against **confused deputy** and **token replay across resources**:

1. The Authorization Server issues a token for **API A** with order-reading scope.
2. An application accidentally or deliberately forwards this token to **MCP Server B**.
3. If B verifies only signature, issuer, and expiry, B may mistakenly accept the token.
4. Checking `aud` at B reveals the token **was not intended for B** and rejects it.

**A matching issuer alone does not prevent token passthrough.** The MCP Server must confirm the token was issued **specifically for the resource** it protects.

### 5.2. Resource Indicators and OAuth Discovery

In OAuth flows aligned with MCP authorization, a client may use a **resource indicator** (the `resource` parameter per RFC 8707) to request an access token bound to the desired protected resource. Exact issuance, metadata, scopes, and authorization flows depend on the MCP/AS version.

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant M as MCP HTTP Server
    participant AS as Authorization Server
    C->>M: HTTP request without token
    M-->>C: 401 + WWW-Authenticate / resource metadata
    C->>M: Read protected resource metadata (per version)
    M-->>C: Authorization server(s) and matching metadata
    C->>AS: OAuth authorization with resource=target MCP
    AS-->>C: Access token aud=target MCP
    C->>M: Authorization: Bearer token
    M->>M: Verify signature/issuer/audience/time/scope
    M-->>C: MCP response if valid
~~~

Exact endpoints, metadata discovery, PKCE/authorization code flows, registration, and client types depend on the applicable MCP/OAuth specification. **Never hard-code guessed discovery URLs** or accept arbitrary issuers from untrusted metadata.

### 5.3. Do Not Confuse `aud` with `client_id`

- `aud`: **who is permitted to accept/consume the access token**, typically the resource server/API.
- `client_id` or `azp` in some profiles: **the client/application issued the token**, not the target resource audience.
- `sub`: the token's subject; may be a user or client depending on the grant.

A token with `client_id="support-assistant"` does not prove it was issued for `https://orders-mcp.example.test/mcp`. **Both checks serve distinct purposes**.

## 6. Checking Lifetime: exp, nbf, iat, and Clock Skew

A token must be valid **at the time of use**, not only when the session was created. An MCP Client may initialize successfully at 10:00 while its access token expires at 10:05; a `tools/call` at 10:06 must undergo token validation on the new HTTP request per contract rather than riding on the old handshake.

### 6.1. Expiration (`exp`)

JWT `exp` indicates the time **at or after which the token is no longer accepted**. If the AS issues tokens expiring 15 minutes from now, the client should proactively refresh via a supported OAuth flow. The resource server must not skip verification simply because the request includes `Mcp-Session-Id` or an open network connection.

**Never use `iat` instead of `exp`.** `iat` is issued-at time, not expiration. A token with a recent `iat` whose `exp` has passed must still be rejected.

### 6.2. Not Before (`nbf`)

`nbf`, if present, is the time **when the token begins to take effect**. Tokens presented before `nbf` must be rejected, minus a small configured clock-skew tolerance per security policy.

### 6.3. Clock Skew

The token issuer, MCP Server, and verifier systems may drift by a few seconds. JWT validators typically allow a **small, bounded clock skew** to avoid false rejections due to minor drift.

| Case | Expectation |
| --- | --- |
| `now < nbf` by several minutes | Reject |
| `now == nbf` with synchronized clocks | May begin accepting |
| `nbf <= now < exp` | Continue checking other conditions |
| `now >= exp` beyond clock skew | Reject |
| Server clock severely skewed | Fix system clock/NTP; never widen skew indefinitely |
| Missing `exp` when required by policy | Reject per policy/token profile |

In production, configure NTP synchronization, log rounded timestamps without tokens, and set a **minimal justified skew**. For example, 30–60 seconds may be acceptable depending on constraints, **not a mandatory default**. Wider tolerances extend the window during which an expired token can be abused.

### 6.4. Tokens Near Expiration and Streaming

With Streamable HTTP, requests and responses can be long-lived. Distinguish:

- **Checking the token when the HTTP request is accepted**.
- **Checking business permissions during processing** for sensitive data/actions.
- **Subsequent HTTP requests** must carry a still-valid token; a session ID does not replace the bearer token.
- Handling long-lived streams, token refresh, and reconnects must follow your transport/SDK/security policy.

Do not assume the server automatically aborts an already-authorized operation the instant the clock crosses `exp`; conversely, never allow new requests to bypass checks just because an old stream/session remains open.

## 7. Checking Scope: Which Operations Are Permitted?

OAuth **scopes** describe permissions or boundaries granted to a token; a token with valid signature, issuer, audience, and timestamps **can still lack permission** for a given operation.

Suppose a system defines:

| MCP Operation | Suggested Permission | Additional Check |
| --- | --- | --- |
| `tools/list` | `mcp:discover` when catalog is sensitive | Filter metadata by actor/tenant |
| `tools/call(name="get_order_status")` | `orders:read` | Actor allowed to view that specific order |
| `tools/call(name="create_return_request")` | `returns:write` | Permission on order, confirmation/idempotency |
| `resources/read` public policy | Public or `policies:read` per product | URI allowlist, data classification |
| `resources/read` private invoice | `invoices:read` | Invoice ownership/tenant isolation |
| `prompts/get` internal template | `prompts:use` if governed by policy | No secret data leaked inside template |

**Scope names in this table are defined by the illustrative system, not mandatory MCP defaults.** OAuth/MCP does not auto-generate scopes per tool or resource. You must design naming, issue permissions through the AS, and enforce them on the MCP Server.

### 7.1. `scope` and `scp`

An access token may represent scopes as:

~~~json
{
  "scope": "orders:read invoices:read"
}
~~~

Or, depending on the identity provider/profile:

~~~json
{
  "scp": ["orders:read", "invoices:read"]
}
~~~

Space-delimited `scope` strings are a common OAuth convention; `scp` may be an array or issuer-specific format. **Never assume a token uses both**. Spring Security's authority converter configuration must match the AS and be tested.

Never use `contains("orders:read")` on a raw scope string, because `not-orders:read` contains that substring. Parse into an exact set of scopes:

~~~text
requiredScopes = {"orders:read"}
grantedScopes  = {"orders:read", "invoices:read"}

allowed = requiredScopes ⊆ grantedScopes
~~~

### 7.2. Scopes Are Not Object Ownership

Holding `orders:read` does not prove the actor may view **order O-200 of another tenant**. After checking scopes:

1. Extract the actor from the verified principal.
2. Resolve the order ID through a trusted repository/service.
3. Verify the actor is authorized for that order per business policy.
4. Return only permitted fields; minimize sensitive data.

If the MCP Client uses a **shared service-account token**, the MCP Server may see only the **service identity** rather than the end-user identity. In that case, design delegation/token exchange or a trusted identity propagation channel; **never trust a model-supplied `userId`/`tenantId` in tool arguments**.

### 7.3. Scopes Do Not Confirm Side Effects

Holding `returns:write` still does not mean the user consented to create a specific return request, nor does it authorize issuing a refund. Side-effecting actions require business validation, anti-replay/idempotency, transaction policies, confirmation, and audit **beyond** OAuth scopes.

## 8. Configuring Spring Security: Verifying JWTs and Audience

A Spring Boot HTTP MCP Server can use **Spring Security OAuth2 Resource Server** to validate bearer tokens **before** requests reach Spring AI/MCP Java SDK handlers.

### 8.1. Illustrative Dependencies

~~~xml
<!-- Place in a Spring Boot project with a compatible BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

These dependencies protect the HTTP MCP Server; **they do not replace the MCP Server starter**. Select WebMVC or WebFlux and the Spring AI transport matching your actual version.

### 8.2. Configuring Trusted Values

~~~yaml
security:
  mcp:
    issuer: https://auth.example.test/realms/support
    jwk-set-uri: https://auth.example.test/realms/support/protocol/openid-connect/certs
    audience: https://mcp.example.test/mcp
~~~

The `security.mcp.*` namespace here is **custom application configuration**, **not a Spring AI/MCP built-in**. The `example.test` URLs are placeholders; real deployments must verify issuer metadata/JWKS from a trusted Authorization Server. If another resource identifier convention is used, `audience` must be the **real identifier agreed upon with the AS**, never arbitrarily swapped for a request path.

### 8.3. Decoder with Issuer, Time, and Audience Validators

Java example for a **Spring Security Servlet/WebMVC** app; verify builder/constructor signatures for your version:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class McpJwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.mcp.issuer}") String issuer,
            @Value("${security.mcp.jwk-set-uri}") String jwksUri,
            @Value("${security.mcp.audience}") String expectedAudience) {

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withJwkSetUri(jwksUri)
                        .jwsAlgorithm(SignatureAlgorithm.RS256)
                        .build();

        OAuth2TokenValidator<Jwt> issuerAndTimes =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            boolean accepted = jwt.getAudience() != null &&
                    jwt.getAudience().contains(expectedAudience);
            if (accepted) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Access token is not intended for this MCP resource",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTimes, audienceValidator));
        return decoder;
    }
}
~~~

**Explanation:**

- `NimbusJwtDecoder` verifies the JWT signature using public keys from a **trusted JWKS URL** and allowed algorithms; this example restricts to `RS256` because the sample issuer is assumed to use it. **Never hard-code RS256 if your real issuer uses another algorithm**: configure the exact allowlist guaranteed by the AS.
- `JwtValidators.createDefaultWithIssuer(issuer)` provides the default issuer and timestamp validators for that Spring Security version.
- `audienceValidator` requires the token's `aud` claim **to contain exactly** `expectedAudience`, even when `aud` is an array.
- `DelegatingOAuth2TokenValidator` requires **every validator** to accept the token.
- The `JwtDecoder` bean illustrates only the **JWT** branch. Opaque tokens must use introspection and must not be routed here.

Never replace the default validator solely with an audience check, as doing so can accidentally **drop expiration and issuer checks**. Never use a pre-verification decoded token to make trust decisions.

### 8.4. Security Filter Chain for the HTTP MCP Endpoint

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/mcp", "/mcp/**")
            .authorizeHttpRequests(authorize ->
                    authorize.anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                    session.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable());

        return http.build();
    }
}
~~~

**Mandatory prerequisites before using this pattern:**

1. `/mcp` and `/mcp/**` must be the **actual paths** served by your MCP HTTP Server/transport. If paths differ, update and test **every method/stream endpoint**.
2. This chain only protects matching paths; add separate security chains/authorization policies for the rest of the application. **Do not leave other endpoints accidentally open**.
3. Disabling CSRF here **applies only when the MCP endpoint is a stateless API using bearer headers and not browser cookies as credentials**. If cookies/browser-based authorization are used, design full CSRF/Origin protections.
4. WebFlux uses `SecurityWebFilterChain` and reactive APIs—**never copy Servlet `HttpSecurity` verbatim**.
5. Authentication is only the first layer. **Scope and object permissions** must still be enforced in the right handlers/services.
6. Streamable HTTP also carries **Origin/DNS rebinding/session** rules per protocol/transport; JWT validation does not replace them.

### 8.5. Do Not Confuse MCP Sessions with Login Sessions

`Mcp-Session-Id` or connection IDs exist for lifecycle/routing, **not as access tokens**. A session does not automatically extend a token's validity. Avoid using a session ID to pull a cached old token and skip `exp` checks on new requests.

## 9. Enforcing Scopes on Business Tools, Resources, and Prompts

Spring Security commonly maps verified scopes to `SCOPE_`-prefixed authorities, such as `orders:read` → `SCOPE_orders:read`, **when using a converter/defaults compatible with the issuer**.

### 9.1. Method Security in an Application Service

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class AuthorizedOrderService {

    private final OrderRepository orders;

    public AuthorizedOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderView getOrderStatus(
            String orderId,
            AuthenticatedActor actor) {

        Order order = orders.findRequired(orderId);
        if (!order.canBeViewedBy(actor)) {
            throw new AccessDeniedException(
                    "Not authorized to view this order");
        }
        return OrderView.from(order);
    }
}
~~~

`OrderRepository`, `OrderView`, `Order`, and `AuthenticatedActor` are **illustrative domain types**; `AccessDeniedException` in the example should be imported/defined per your application security policy. For `@PreAuthorize` to run, enable method security (such as `@EnableMethodSecurity` for the matching version) and **invoke through a Spring-managed proxy**; self-invocation or unproxied handlers bypass method interceptors.

Especially with MCP-annotated methods, never assume an annotation scanner routes calls through a Spring AOP proxy. Always **delegate to a service with explicit method security** and verify with an integration test from `tools/call` down to the real service.

### 9.2. Example MCP Tool Calling a Protected Service

~~~java
import org.springframework.stereotype.Component;

@Component
public class OrderMcpTools {

    private final AuthorizedOrderService orderService;
    private final ActorContextResolver actorResolver;

    public OrderMcpTools(
            AuthorizedOrderService orderService,
            ActorContextResolver actorResolver) {
        this.orderService = orderService;
        this.actorResolver = actorResolver;
    }

    // Import McpTool/McpToolParam from the version-matched MCP Java SDK
    // annotation module, and register the corresponding registrar.
    @McpTool(
        name = "get_order_status",
        description = "Read the status of an authorized order")
    public OrderView getOrderStatus(
            @McpToolParam(description = "Order ID") String orderId) {
        AuthenticatedActor actor = actorResolver.requireCurrentActor();
        return orderService.getOrderStatus(orderId, actor);
    }
}
~~~

`ActorContextResolver` must obtain identity from the **verified security/request context** and propagate safely across transport/thread/reactive boundaries per the SDK. Never let the model supply `actorId` and never store an actor in a mutable field on a singleton Spring bean. If the annotation registrar does not support context injection for this pattern, use explicit handlers/specifications or an SDK-supported adapter instead of adding an arbitrary identity argument.

### 9.3. Permission to Invoke Differs from Permission to "List"

A client may call `tools/list` while lacking the scope to invoke a specific tool. You can filter the catalog per actor to minimize metadata exposure, but **real enforcement must live in `tools/call`**. Similarly:

- `resources/list` does not guarantee every URI is readable; check inside `resources/read`.
- `prompts/list` does not guarantee a template's private data is authorized; check inside `prompts/get`.
- A prompt/template can recommend calling a tool, but **cannot grant scopes itself**.

### 9.4. 401 and 403

| Scenario | Typical HTTP Response | Meaning |
| --- | --- | --- |
| Missing bearer token on protected endpoint | **401 Unauthorized** | Unauthenticated |
| Invalid signature/issuer/audience/exp | **401 Unauthorized** | Token invalid for this resource |
| Valid token missing required scope | **403 Forbidden** | Authenticated, insufficient permission |
| Right scope but actor does not own object | **403** or designed existence-hiding policy | Object-level authorization |
| Tool business validation fails after auth | May be JSON-RPC/tool error | Not automatically an HTTP auth error |

Per OAuth bearer token conventions, HTTP responses may include `WWW-Authenticate`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="mcp", error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="mcp", error="insufficient_scope", scope="orders:read"
~~~

These are **illustrative headers**. MCP HTTP authorization may require or provide protected resource metadata info inside `WWW-Authenticate` per the applicable version. Do not arbitrarily alter auth challenges or leak rejected token details; return just enough error detail for client recovery without exposing internal state.

## 10. Opaque Tokens: Checking Audience and Scopes from Introspection

If the Authorization Server issues **opaque access tokens**, resource server configuration can use introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: mcp-resource-server
          client-secret: REPLACE_WITH_SECRET_FROM_SECRET_MANAGER
~~~

This example only shows property names—**never store real secrets in source control**; use a secret manager or environment variables. Verify enabling steps and exact APIs for your Spring Security version. The introspection endpoint and client credentials must belong to a trusted issuer.

A valid introspection response may return:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-742",
  "aud": ["https://mcp.example.test/mcp"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**This is a simulated response, not a guarantee that every introspection response includes all these fields.** RFC 7662 defines optional fields, and AS implementations return varying metadata. Build **custom introspection validation** or a layer checking audience/issuer/time/scope per your AS contract. Spring Security checks `active` by default, but **never assume it has checked your MCP audience and all business scopes** simply because introspection succeeded.

### 10.1. For Opaque Tokens, Which Questions Must Be Answered?

1. Did the introspection response come from a **trusted configured AS** over TLS?
2. Is the token still `active` and within its allowed time window?
3. Does the response provide sufficient **audience/resource binding** information, or does the AS enforce an equivalent guarantee?
4. Can the server accurately determine actor/client and scopes for authorization?
5. How long are introspection results cached, and does token revocation need near-real-time effect?

If the AS returns no `aud` or metadata allowing the resource server to confirm the token was issued for the MCP resource, **redesign the policy/contract with the AS** rather than assuming "active" means usable on any API.

## 11. Never Forward Raw Tokens to Another Backend

An MCP Server sometimes calls a downstream billing system, email service, database API, or another MCP Server. There is a dangerous anti-pattern:

~~~text
User/App  -- token aud=MCP-A --> MCP-A
MCP-A     -- raw token --------> Billing API / MCP-B
~~~

If the token was issued only for MCP-A and MCP-A **passes it through** to the Billing API, the Billing API might fail to check audience and accept it improperly, or MCP-A enables bearer-token misuse beyond the user's intent.

Correct design:

- MCP-A validates the incoming access token with **aud=MCP-A**.
- When MCP-A needs to call the Billing API, it uses a **token specifically intended for the Billing API**, obtained via an authorized grant/token exchange or service identity per policy.
- MCP-B/Billing API must check **its own audience**, issuer/time/scopes.
- Backend authorization still checks the appropriate user/actor, tenant, and operation.
- Never leak tokens to models, tools, logs, resources, or trace payloads.

### 11.1. Token Exchange and Delegated Permissions

OAuth 2.0 Token Exchange (RFC 8693) is one option **when supported by the Authorization Server** to exchange an incoming token for one scoped to the target resource and permissions. Do not assume token exchange is a built-in feature of the Spring AI MCP starter; implement it in the security/service layer for your AS.

### 11.2. ID Tokens Do Not Replace Access Tokens

In OpenID Connect, an **ID token** proves end-user authentication details to the OIDC client. Never send an ID token to an MCP Server to invoke tools merely because it is a JWT containing `iss`, `aud`, and `exp`. Resource servers require an **access token** with the matching audience and resource scopes.

## 12. Connections, Sessions, and Non-Token Threats

Even a valid token is not enough if the HTTP transport is misconfigured.

### 12.1. TLS and Endpoint Identity

- Use **HTTPS/TLS** and verify hostnames/certificates; never disable TLS verification to "quickly fix an MCP error."
- Never extract tokens from query strings, resource URIs, or logs.
- Configure server/AS/JWKS endpoints using a trusted allowlist; prevent SSRF via unverified metadata/discovery.
- Use `Authorization: Bearer` for applicable HTTP MCP requests; never move tokens into JSON-RPC bodies.
- Separate test/prod environments so production-audience tokens are never sent to sandboxes.

### 12.2. Origin and DNS Rebinding

Streamable HTTP specifies protection against **DNS rebinding** and disallowed `Origin` headers per specification/implementation. Token validation does not replace **Origin validation**. For servers running on localhost that could be reached by a browser, check Host/Origin and bind only required network interfaces.

**CORS is not authorization.** A CORS allowlist affects only browser behavior; other HTTP clients can still send requests. The server must check bearer tokens and permissions on every entry point.

### 12.3. Session Hijacking and Reconnects

`Mcp-Session-Id` does not grant permissions instead of a bearer token. If a connection drops and the client reconnects, re-verify identity, token, and capabilities under the new lifecycle. Never cache an actor in a session such that "anyone holding the session ID is the prior user" without binding to a trusted principal/authorization context.

### 12.4. Token Logs and Traces

Never log raw `Authorization` headers, JWTs, refresh tokens, or token introspection secrets. For diagnostics:

~~~text
requestId:  mcp-req-471
endpoint:   /mcp
operation:  tools/call
tokenCheck: audience_rejected
issuerId:   trusted-support-as
audienceId: mcp-orders
actorId:    [redacted or stable surrogate]
outcome:    HTTP_401
~~~

These fields are **sample telemetry**, not real logs. When issuer/audience errors occur, log only the failure category and sanitized/redacted identifiers; never print full JWT payloads or user data.

## 13. Checking Scopes Per Tool Without Trusting Tool Arguments

Suppose an MCP Server exposes two tools:

~~~text
get_order_status(orderId)       -> orders:read
create_return_request(orderId)  -> returns:write
~~~

An actor with `orders:read` but missing `returns:write` can read authorized order statuses and **must not create return requests**. Scope checks must run on the real resource server/service.

### 13.1. Pseudocode for the Policy Layer

~~~text
onToolsCall(request, verifiedPrincipal):
    toolName = request.params.name

    requiredScope = serverSideToolPolicy.scopeFor(toolName)
    requireAuthenticated(verifiedPrincipal)
    requireExactGrantedScope(verifiedPrincipal, requiredScope)

    actor = resolveActorFromVerifiedPrincipal()
    validateArgumentsAgainstToolSchema(request.params.arguments)

    if toolName == "get_order_status":
        order = repository.findAuthorizedOrder(
            actor, request.params.arguments.orderId)
        return order.status

    if toolName == "create_return_request":
        requireBusinessConfirmationAndIdempotency(...)
        authorizeOrderOwnership(actor, ...)
        return service.createReturn(...)
~~~

This is **pseudocode**, not specific Java APIs/annotations. Never define an `@McpToolParam String scope` letting the client claim "I have this scope"; scopes must come from the **verified token**.

### 13.2. Roles, Scopes, and Consent Are Not Synonyms

| Check Type | Example | Role |
| --- | --- | --- |
| **Authentication** | JWT signature/issuer | Is the token trustworthy? |
| **Audience binding** | `aud=MCP orders` | Is the token meant for this protected resource? |
| **OAuth scope** | `orders:read` | Which permission set was granted to the token? |
| **Application role** | Customer support agent | Which privilege group does the actor belong to? |
| **Object permission** | Allowed to view order O-123 | Is this specific record accessible? |
| **Business confirmation** | User confirms submitting request | Is the action approved? |

Never substitute any single row for all the others.

## 14. Checking Tokens in a Multi-MCP-Server Environment

A Spring AI ChatClient can receive tool callbacks from `orders-mcp` and `billing-mcp`. When the model proposes calling `search` or `issue_invoice`, the application selects the matching MCP Client/connection, and HTTP security on each server must still verify the request.

~~~mermaid
flowchart LR
    App["Spring AI MCP Client manager"] --> Orders["Connection orders"]
    App --> Billing["Connection billing"]
    Orders -->|"Bearer aud=orders"| OrdersServer["MCP Orders Server"]
    Billing -->|"Bearer aud=billing"| BillingServer["MCP Billing Server"]
    OrdersServer --> OrdersPolicy["orders:read / returns:write"]
    BillingServer --> BillingPolicy["invoices:read / billing:write"]
~~~

**Never reuse the same access token across every MCP connection simply because the same Authorization Server issued it.** Clients should acquire/store tokens keyed by **resource audience + scope + principal** and allowed security policies. Token caches must never mix actors or tenants.

### 14.1. Matching Tool Names Do Not Mean Matching Scopes

Two MCP Servers might both expose `search`. One uses `products:read` while the other uses `customers:read`. Spring AI tool callback names/aliases and connection routing belong to the client; **the target server must still verify the scopes of a token issued specifically for itself**.

### 14.2. Keying Token Caches Properly

Suggested logical key for access-token acquisition/caching:

~~~text
(authorizationServer,
 targetResourceAudience,
 principalOrServiceIdentity,
 grantedScopeSet,
 tokenBindingOrSessionContext)
~~~

This is a logical model, not an MCP-mandated key format. Apply an expiry margin when reusing tokens and refresh via the active OAuth grant; never store plaintext bearer tokens in logs or cross-tenant shared caches.

## 15. Testing Issuer, Audience, Expiration, and Scope

This area requires **HTTP security tests before using MCP Inspector**, because Inspector is generally not built to craft arbitrary forged JWT variants or invalid signatures. Use a test Authorization Server/JWKS or signed test tokens, controlled clocks, and the real transport whenever possible.

### 15.1. Minimum Test Matrix

| ID | Access Token / Request | Expected |
| --- | --- | --- |
| A01 | Missing `Authorization` | 401; MCP handler does not run |
| A02 | Empty/malformed Bearer header | 401; no internal error leak |
| A03 | JWT with bad signature or disallowed `alg` | 401 |
| A04 | Validly signed token with untrusted `iss` | 401 |
| A05 | Valid issuer but `aud` for another API | **401**; not forwarded to MCP |
| A06 | Token missing `aud` when policy requires it | 401 |
| A07 | Array `aud` containing target MCP | Passes audience check; proceeds to scope check |
| A08 | Expired token (`exp`) beyond skew | 401 |
| A09 | Token with future `nbf` | 401 |
| A10 | Token recently expired within configured skew | Behaves per defined skew policy |
| A11 | Token missing `orders:read` scope | **403** |
| A12 | Token with exact `orders:read` scope | Passes scope check; proceeds to ownership check |
| A13 | Token with only `orders:read_extra` | **403**; no substring match |
| A14 | Actor has scope but order belongs to another tenant | 403/404 per info-hiding policy |
| A15 | Token is an ID token, not a valid access token | 401 |
| A16 | Opaque token `active=false` | 401 |
| A17 | Introspection active but wrong audience | 401 |
| A18 | Non-POST stream/GET endpoint missing token | Consistently protected |
| A19 | Valid MCP Session ID, expired bearer | 401 on new request |
| A20 | Orders token sent to billing MCP | Billing rejects audience |
| A21 | Sufficient scope but missing business confirmation | Write action not executed |
| A22 | Key rotation on trusted issuer | System refreshes JWKS without accepting forged keys |
| A23 | Entry path outside `securityMatcher` | Test detects unprotected route |
| A24 | Client refreshes token and retries validly | No unintended duplicate tool side effect |

**Keep tests independent:** wrong-issuer tests must use a token validly signed by a different issuer; wrong-audience tests must use a token validly signed by the **trusted issuer** with another audience. If every test uses an invalid signature, 401 proves nothing about `iss`/`aud` logic.

### 15.2. Do Not Equate Mock Security Contexts with JWT Validation

In Spring Security tests, `@WithMockUser` or MockMvc's `jwt()` test helper can **bypass real JWT signature, issuer, and audience verification** by injecting a prebuilt principal. They are useful for testing `@PreAuthorize` authorization, but **do not prove `JwtDecoder` rejects bad claims**.

To test JWT validation:

1. Unit-test **decoder validators** directly with controlled tokens/sample `Jwt` objects, checking `issuerAndTimes` and `audienceValidator`.
2. Test the HTTP filter chain with **signed test JWTs** and a test JWKS/issuer fixture or deterministic test decoder configuration.
3. End-to-end test the MCP HTTP endpoint to confirm invalid tokens are blocked **before** `tools/call`.
4. Test scope and object authorization after a valid token passes.

If tests use a custom/mock `JwtDecoder`, state clearly that they verify **filter chain behavior** rather than real cryptographic verification.

### 15.3. Example Unit Test for an Audience Predicate

You can isolate audience checks into a pure Java class for testing:

~~~java
import java.util.List;

public final class McpAudiencePolicy {

    private final String expectedAudience;

    public McpAudiencePolicy(String expectedAudience) {
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Missing expected audience");
        }
        this.expectedAudience = expectedAudience;
    }

    public boolean accepts(List<String> audiences) {
        return audiences != null &&
                audiences.contains(expectedAudience);
    }
}
~~~

JUnit test:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class McpAudiencePolicyTest {

    private final McpAudiencePolicy policy = new McpAudiencePolicy(
            "https://mcp.example.test/mcp");

    @Test
    void acceptsExactAudience() {
        assertTrue(policy.accepts(List.of(
                "https://other.example.test/api",
                "https://mcp.example.test/mcp")));
    }

    @Test
    void rejectsOtherAudienceAndMissingClaim() {
        assertFalse(policy.accepts(List.of(
                "https://other.example.test/api")));
        assertFalse(policy.accepts(List.of()));
        assertFalse(policy.accepts(null));
    }
}
~~~

This test proves only the **trusted audience matching logic**, not signature/issuer/expiry checks. Testing the entire OAuth2 Resource Server requires combining all test layers above.

### 15.4. Testing with MCP Inspector

With MCP Inspector or a compatible client:

1. Connect to the MCP HTTP endpoint without a token to verify challenges/metadata where applicable.
2. Issue a valid test access token with the right audience and scopes.
3. Run `initialize` then `tools/list` with the valid token.
4. Call a read-only tool and observe the result.
5. Call a tool lacking scope using a separate token; the server must block before business execution.
6. Disable/revoke/wait for the test token to expire; new requests must be rejected.
7. If Inspector cannot freely customize headers/tokens, use an HTTP test harness instead.

**Never include real tokens in lesson reports or public screenshots.** Record only token status, sanitized issuer ID and audience label, 401/403 outcomes, and correlation IDs.

## 16. Common Implementation Issues

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| JWT from another IAM gets accepted | Only decoded payload; skipped issuer/signature checks | Use JWT decoder with trusted issuer/JWKS |
| Token for another API can call MCP | Missing `aud` check | Add audience validator for the target resource |
| Expired token still works via session | Confusing MCP session with OAuth authentication | Validate token on every HTTP request; never skip `exp` |
| Fresh token rejected on `nbf` | Server clock wrong/skewed | Sync NTP, use small reasonable skew |
| Token has scope but Spring returns 403 | Issuer uses custom `scp` format or mismatched converter | Check authority/scope claim mapping |
| `orders:read_extra` accepted as `orders:read` | Substring matching | Parse exact scopes |
| Has `orders:read` but views another tenant's order | Checked scope only, skipped ownership | Check tenant/object in service |
| HTTP POST protected but GET/stream open | Incomplete `securityMatcher`/path | Cover entire MCP endpoint/transport |
| 401 from AS/JWKS on startup | Wrong issuer URL/metadata/JWKS or network issue | Verify AS metadata, TLS, and pinned config |
| Key rotation causes persistent failures | Bad JWKS caching/refresh | Use standard decoder/AS key rotation support |
| 403 despite valid token | Wrong method security/converter/role scope | Inspect effective authorities without logging raw tokens |
| All MCP Servers share one token | Token cache ignores audience | Resource-bound token acquisition/cache |
| Opaque token active but `aud` missing | Introspection response lacks metadata | Align contract/policy with AS; never drop checks |
| Server accepts ID tokens | Token types/profiles not distinguished | Accept only valid access tokens for the resource |
| `@PreAuthorize` has no effect | Method security disabled, self-invocation, unproxied path | Verify Spring proxy and integration tests |
| Tool callback runs without user permission | Filtered catalog only, skipped server checks | Authorize in `tools/call` and business services |
| HTTP URL token appears in logs | Token placed in query string or headers logged | Bearer header, redaction, and secrets policy |
| Errors on reconnect | Client uses expired token or stale session | Refresh per OAuth; re-initialize per transport |

### 16.1. Quick Diagnostic Sequence

~~~text
1. Correct MCP endpoint and TLS/Origin policy?
2. Correct Authorization header?
3. Valid token type/profile and cryptographic verification PASS?
4. Trusted issuer?
5. Audience matches MCP resource?
6. exp/nbf within permitted window?
7. Correct scope mapping in Spring Security?
8. Correct actor/tenant/object permissions?
9. Only then debug tools/call, resources/read, prompts/get.
~~~

For 401 errors, prioritize token validation/transport; for 403 errors, prioritize granted authorities and authorization policies. For tool `isError: true` after the token clears HTTP security, inspect the business handler instead of reflexively widening bearer scopes.

## 17. Lab: Securing an Order-Management MCP Server

**Problem:** Build a Streamable HTTP MCP Server exposing:

~~~text
Tool get_order_status(orderId)            -> orders:read
Tool create_return_request(orderId)       -> returns:write
Resource order-policy://returns/vi-VN      -> policies:read (per exercise requirement)
Prompt draft_return_reply                  -> prompts:use (per exercise requirement)
~~~

These are **exercise-defined scopes**, not mandatory MCP standards. Every call requires an access token issued for `https://mcp.example.test/mcp` with issuer `https://auth.example.test/realms/support`.

### Step 1. Set Up the Test Authorization Server

Use a test issuer/JWKS capable of producing **signed access tokens** for four cases:

1. Valid issuer + audience + lifetime + `orders:read`.
2. Valid issuer + wrong audience, e.g. a token for the Billing API.
3. Valid issuer + audience but past `exp`.
4. Valid issuer + audience but only `policies:read`.

Separate tests for bad signature and wrong issuer. **Never use production access tokens** or commit tokens in docs or source.

### Step 2. Configure Spring Security

- Declare the decoder with trusted issuer/JWKS.
- Add `JwtValidators.createDefaultWithIssuer` and the audience validator.
- Protect all HTTP paths of the MCP transport using stateless bearer auth per use case.
- Enable method security/authorization at the service layer.
- Verify `scope`/`scp` mapping to `SCOPE_*` matches the provider.

### Step 3. Register Tools/Resources/Prompts

Use the version-matched MCP Java SDK/Spring AI starter and annotation registrar for tools; confirm they appear in `tools/list`, `resources/list`, and `prompts/list`. Authorization must be enforced **when invoked/read**, not solely when listed.

### Step 4. Run the JWT Matrix

| Token | `get_order_status` | `create_return_request` |
| --- | --- | --- |
| Valid issuer/aud, unexpired, `orders:read` | Passes scope; checks ownership | 403 missing `returns:write` |
| Valid issuer, wrong `aud` | **401** | **401** |
| Expired `exp` | **401** | **401** |
| Valid issuer/aud, only `policies:read` | **403** | **403** |
| Has `returns:write` but does not own order | Cannot read if missing `orders:read` | Rejected by object policy |

A business-action test must guarantee **zero side effects** when any step is rejected.

### Step 5. Integrate Spring AI MCP Client and ChatClient

Connect the Spring AI MCP Client to the test MCP Server URL, choosing SYNC/ASYNC for your stack. The model can propose calling `get_order_status` via the MCP tool callback, while **scope/tenant checks happen on the MCP Server**. Never place access tokens in prompts or let the model choose audience/scopes.

When integrating two MCP Servers with different audiences, issue separate tokens per resource/connection. Deliberately send the orders token to billing to confirm billing rejects it.

### Step 6. Inject Errors and Gather Evidence

- Missing token → 401.
- Wrong issuer/signature → 401.
- Wrong audience → 401 even with valid signature.
- Expired/not yet valid → 401.
- Missing scope → 403.
- Sufficient scope but wrong tenant → read/write denied.
- Old MCP session + expired token → new request rejected.
- Server picks up new JWKS key after rotation → still validates signatures for approved keys.
- ChatClient receives tool outputs only when the server genuinely permits them.

Record HTTP outcomes, JSON-RPC outcomes, and business side effects (if any) in separate fields; never conclude "tokens are secure" just because the model produced a good answer.

### Step 7. Production Review Checklist

| Checkpoint | Status to Confirm |
| --- | --- |
| Issuer allowlist and JWKS/AS provenance | Checked |
| Signature, algorithm allowlist, and token type | Checked |
| Audience matches each MCP endpoint/resource | Checked |
| Expiration, nbf, and clock skew | Checked |
| Exact scope matching and authority converter | Checked |
| Tenant/object-level authorization | Checked |
| HTTP paths, TLS, Origin, session | Checked |
| No token passthrough downstream | Checked |
| Secrets/tokens absent from logs | Checked |
| Tests for 401/403/side effects/reconnect | PASS |

**Completion criteria:** validly signed tokens with wrong issuer/audience or expiration never enter MCP handlers; valid tokens lacking scope cannot call protected tools/resources; actors with scope still cannot access other tenants' data; MCP Client/ChatClient are never used as permission authorities and never place bearer tokens into model context.

## 18. Summary

- **`iss`** verifies token origin; validate it alongside signatures/JWKS or trusted introspection results.
- **`aud`** binds the token to the **right MCP protected resource**; never reuse tokens issued for other APIs or rely solely on issuer checks.
- **`exp`/`nbf`** enforce lifetime on every request with small, deliberate clock skew; MCP sessions do not replace bearer authentication.
- **`scope`/`scp`** must be parsed/mapped properly and matched **exactly** per operation; `scope` does not replace tenant/ownership/confirmation checks.
- **JWT and opaque tokens verify differently**: JWTs need a decoder + trusted keys + validators; opaque tokens need introspection and matching metadata/policies.
- Spring Security can check issuer/time automatically in standard JWT setups, but **audience must be validated explicitly** for your protected resource and version.
- **401** typically denotes missing/invalid tokens; **403** denotes authenticated tokens lacking permission. Business tool errors after authentication form a separate layer.
- **Never forward raw bearer tokens** from MCP Server A to API/Server B; acquire audience-specific tokens via an AS-supported mechanism.
- HTTP measures—**TLS, Origin, endpoint authentication, CSRF policy, and session isolation**—complement token validation and do not replace each other.
- Test across the full matrix of **issuer × audience × time × scope × object policy**, not just a single valid token.

**Reference documents to cross-check by version:** MCP Specification (Authorization, Transports, Lifecycle) — https://modelcontextprotocol.io/specification; Spring Security OAuth2 Resource Server — https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; JWT (RFC 7519) — https://www.rfc-editor.org/rfc/rfc7519; OAuth 2.0 Bearer Token (RFC 6750) — https://www.rfc-editor.org/rfc/rfc6750; OAuth 2.0 Resource Indicators (RFC 8707) — https://www.rfc-editor.org/rfc/rfc8707; OAuth 2.0 Token Introspection (RFC 7662) — https://www.rfc-editor.org/rfc/rfc7662; OAuth 2.0 Protected Resource Metadata (RFC 9728) — https://www.rfc-editor.org/rfc/rfc9728. Verify exact API/config names against your project's Spring AI, Spring Security, and MCP Java SDK before operating.
