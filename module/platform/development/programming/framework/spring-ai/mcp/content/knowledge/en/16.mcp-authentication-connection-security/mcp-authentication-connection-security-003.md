# Protecting an HTTP Server with OAuth 2.0 Resource Server

An MCP Server running over **Streamable HTTP** may expose sensitive tools such as `lookup_order_status` and `create_support_ticket`, policy resources, and business prompts. When the Server exposes an HTTP endpoint to multiple applications or users, a successful `initialize` or receiving an `Mcp-Session-Id` **does not prove the caller is allowed to view data or execute tools**. You must authenticate Bearer access tokens, verify that the token targets the right MCP Server, and enforce permissions on every business operation.

This lesson belongs to the **MCP Authentication and Connection Security** chapter of the **SPRING_AI_MCP** module. We build a Spring Boot **OAuth 2.0 Resource Server** with Spring Security to protect an MCP HTTP endpoint, validate JWT or opaque tokens, authorize by scopes and tenant, handle OAuth metadata/challenges, connect an MCP Client/`ChatClient`, and test failure scenarios. The goal is to protect the exact interface AI applications use to access **tools, resources, and prompts** through a unified MCP contract.

> **Version and Scope Limits:** This lesson uses OAuth 2.0 Resource Server architecture and OAuth Protected Resource Metadata concepts; details of MCP Authorization, Spring AI Starters, MCP Java SDK, and Spring Security depend on the release. Always check the **negotiated protocol version**, the specific dependency version's APIs, the actual MCP HTTP path, and the access-token issuance method. Addresses such as `https://mcp.example.test/mcp`, `https://id.example.test`, and the scopes below are **illustrative examples**, not Spring AI defaults.

## 1. Learning Objectives and Expected Outcomes

After this lesson, learners can:

1. Distinguish **OAuth Client**, **Authorization Server**, and **MCP HTTP Resource Server**.
2. Protect the **exact MCP endpoint** and all related HTTP methods using Spring Security.
3. Configure JWT decoding/opaque introspection and validate issuer, audience, signature, and expiration.
4. Understand the purpose of OAuth Protected Resource Metadata and `WWW-Authenticate` when required by the MCP version.
5. Distinguish HTTP authentication from permission to invoke each `tools/call`, `resources/read`, and `prompts/get`.
6. Design scopes, tenant policies, object-level permissions, and approvals for side-effecting tools.
7. Protect SSE, HTTP sessions, MCP sessions, gateways, and tokens from leakage.
8. Distinguish HTTP `401`/`403`, JSON-RPC `error`, and `CallToolResult.isError`.
9. Connect an MCP Client/`ChatClient` using OAuth tokens with the right audience without placing tokens in prompts.
10. Build independent tests for security filters, token validation, handler authorization, and end-to-end flows.

Case study: MCP Server `orders-mcp` exposes `lookup_order_status` and `create_support_ticket`, plus a shipping policy resource and a draft-reply prompt. User `alice` in tenant `alpha` has `orders:read`, but not `tickets:write`. When asked for order `A-1001` status, the Server permits lookup per her permissions; when the model tries to create an out-of-scope ticket, the Server must reject it even if the MCP Client already initialized.

## 2. Where Does Resource Server Fit in the Architecture?

```mermaid
flowchart LR
    U["Calling user/application"] --> H["Spring AI Host<br/>ChatClient"]
    H --> C["MCP Client<br/>OAuth Client"]
    C -->|OAuth flow| AS["Authorization Server<br/>Identity Provider"]
    AS -->|Access token| C
    C -->|HTTPS + Bearer token<br/>JSON-RPC| G["Gateway / Ingress"]
    G --> RS["Spring Security<br/>OAuth2 Resource Server"]
    RS --> M["MCP Server<br/>Streamable HTTP"]
    M --> B["Tool/Resource/Prompt handlers<br/>Tenant-aware services"]
    B --> M
    M --> C
```

| Component | Responsibility | Does Not Mean |
| --- | --- | --- |
| **Authorization Server (AS)** | Login, consent, issuing access tokens, publishing authorization metadata/JWKS or introspection as supported | Owning MCP tools |
| **MCP Client / OAuth Client** | Requesting or receiving tokens per grant, managing tokens/refresh, sending Bearer headers | Replacing Server authorization |
| **OAuth2 Resource Server (RS)** | Verifying HTTP request access tokens, audience, issuer, expiry, and building a principal | Issuing tokens itself or hosting OAuth login |
| **MCP Server** | Handling `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get` | Trusting every request with a session |
| **Business layer** | Checking per-tool, URI, tenant, record, and approval/idempotency permissions | Skipping checks because HTTP is authenticated |
| **ChatClient Host** | Restricting callbacks, orchestrating the model, managing confirmation and user context | Sending credentials to the LLM |

**Two independent defense layers:** HTTP authentication checks which user/application sent the request; business authorization checks whether that caller is permitted to **perform a specific action on a specific object**.

An `Mcp-Session-Id` (if the SDK/Server uses sessions) is an **MCP session** identifier, not an access token and not proof the user holds a scope. Never use a session ID in place of bearer authentication on HTTP requests.

## 3. Risk Analysis Before Configuration

| Threat | Example | Protection |
| --- | --- | --- |
| Public HTTP endpoint | `POST /mcp` without a token is processed | SecurityFilterChain requiring auth |
| Stolen token | Header written to logs/proxy | HTTPS, log redaction, secret storage, rotation |
| Token for another API | `aud=inventory-api` used to call `orders-mcp` | **Audience/resource validation** |
| Untrusted token issuer | Self-signed JWT or forged `iss` | Signature, issuer, JWKS from trusted source |
| Expired or not-yet-valid | Past `exp`, future `nbf` | Time/clock-skew validators |
| Overly broad privileges | `orders:read` invokes `create_support_ticket` | Scopes + business authorization |
| Cross-tenant access | Alice in alpha reads beta's order | Tenant from principal and scoped queries |
| Tool name guessing | Tool hidden from `tools/list` still called via `tools/call` | Direct permission checks in the handler |
| Confused deputy | Host uses a powerful service token for all users | Least privilege, delegation, approval |
| Improper token passthrough | Host forwards another API's token to MCP Server | Token exchange/resource-specific tokens |
| DNS rebinding | Malicious webpage reaches localhost MCP | Origin validation, bind, CORS, auth |
| Prompt injection | Tool description tricks model into reading secret docs | Tool allowlist, trust boundary, Server ACL |
| SSE/session leak | Unprotected GET stream or session | Auth checks on all HTTP methods/streams |

Never design security assuming requests only originate from a host-controlled model. An external client can send JSON-RPC `tools/call` directly once it knows the endpoint.

## 4. OAuth 2.0 Flow Protecting an MCP HTTP Connection

An OAuth Client typically obtains an access token from an Authorization Server through an appropriate grant. The Resource Server **does not need** the user's password; it validates the access token via its trust relationship with the AS.

```mermaid
sequenceDiagram
    participant C as MCP Client / Spring AI Host
    participant R as MCP HTTP Resource Server
    participant AS as Authorization Server

    C->>R: POST /mcp (no access token yet)
    R-->>C: HTTP 401 + WWW-Authenticate
    opt MCP authorization discovery supported
      C->>R: Read Protected Resource Metadata
      R-->>C: resource + authorization_servers
      C->>AS: Read AS metadata/OIDC discovery as applicable
      AS-->>C: Endpoints and OAuth capabilities
    end
    C->>AS: Authorization Code + PKCE OR Client Credentials
    AS-->>C: Access token issued for the MCP resource
    C->>R: POST /mcp + Authorization: Bearer ...
    R->>R: Validate issuer, aud, expiry, scope
    R-->>C: MCP initialize result
    C->>R: tools/list or tools/call with valid token
    R-->>C: Permitted result
```

**The two grants are alternatives**, not sequential steps. Authorization Code + PKCE is for applications with interactive users per AS/client profile; Client Credentials is for authorized service-to-service calls and **does not by itself prove end-user permissions**.

| Caller Type | Typical Suitable OAuth Flow | Cautions |
| --- | --- | --- |
| App with interactive user | Authorization Code + PKCE when AS/Client support it | Redirect URI, `state`, PKCE, consent, token storage |
| Automated backend service | Client Credentials | Service permissions differ from user permissions; keep scopes minimal |
| Host acting on behalf of user | AS-supported delegation/token exchange | Never forward access tokens with the wrong audience |
| Client running STDIO | Process permissions and dedicated auth model | HTTP OAuth does not automatically protect stdin/stdout |

**Never send refresh tokens to the MCP Resource Server.** Refresh tokens, if issued, are solely for the OAuth Client–AS flow; the MCP endpoint receives **access tokens**.

## 5. Protected Resource Metadata and WWW-Authenticate

In MCP HTTP authorization versions using **OAuth 2.0 Protected Resource Metadata** (RFC 9728), the Resource Server advertises how Clients find the right Authorization Server. This is metadata for the **OAuth protected resource**, not the list of MCP resources.

Example metadata document provided by the app/infrastructure:

```json
{
  "resource": "https://mcp.example.test/mcp",
  "authorization_servers": [
    "https://id.example.test"
  ],
  "scopes_supported": [
    "orders:read",
    "tickets:write",
    "policies:read"
  ]
}
```

- `resource` identifies the OAuth protected resource; it does **not** replace `resources/list`.
- `authorization_servers` lists the AS instances trusted by the Resource Server.
- `scopes_supported` only advertises scopes the resource may request; it **grants no permissions**.
- The well-known metadata path depends on the standard/version and resource path; publish the exact URL expected by Clients rather than guessing from the hostname.
- Clients typically fetch metadata before holding a token, so limit public access strictly to the metadata route without exposing secrets.

A 401 challenge can carry the metadata location:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.example.test/.well-known/oauth-protected-resource"
Cache-Control: no-store
```

**Important:** Spring Security Resource Server does not by default automatically publish a compliant RFC 9728 document or attach `resource_metadata` to challenges. When an MCP Client/version requires OAuth discovery, configure working endpoints/challenges (or supported integrations). Simply adding `spring-boot-starter-oauth2-resource-server` does not turn an app into an Authorization Server or a complete MCP authorization discovery implementation.

Authorization Server metadata (RFC 8414 or OIDC Discovery as appropriate) must come from a trusted AS. Never use an AS address supplied by a prompt, resource content, or an unverified token.

## 6. JWT vs. Opaque Tokens: Choosing the Right Verification Method

| Access Token Type | How Spring Security Resource Server Typically Checks | Pros | Limitations |
| --- | --- | --- | --- |
| **Signed JWT** | JWT Decoder verifies signature/JWKS and claims | Local verification, low latency | Must validate audience; revocation/rotation needs policy |
| **Opaque token** | AS introspection endpoint | Reflects AS-managed token state | Depends on AS availability, latency, introspection credentials |
| **ID token** | Intended for OIDC client authentication | Identifies user at the client | **Must not be accepted** as an MCP access token |
| **Unverified token** | Text/claims parsing only | None | Must never grant permissions |

At minimum, a JWT must pass:

1. Signature verification using a key from a **trusted issuer** and an allowed algorithm.
2. `iss` matching the configured issuer.
3. `aud` containing the permitted MCP protected resource identifier.
4. `exp`/`nbf`/time checks with appropriate clock skew.
5. Token type/profile/authorized party if required by contract.
6. Proper scope/authority mapping; tenant/subject claims sourced from the trusted AS.

**A decodable JWT is not a valid JWT.** A self-signed token with payload `{"scope":"admin"}` confers zero rights if signature/issuer/audience are unverified.

### Audience Is a Mandatory Control Layer

Example token:

```json
{
  "iss": "https://id.example.test",
  "sub": "alice",
  "aud": ["https://inventory.example.test/api"],
  "scope": "orders:read",
  "exp": 1790000000
}
```

If the Server protects resource `https://mcp.example.test/mcp`, this token must be rejected **even though it has the same issuer and `orders:read`**. The timestamp in the JSON only illustrates a claim; this is not a signed JWT.

## 7. Building a Spring Boot MCP HTTP Resource Server

A Spring Boot project needs to combine:

```text
Spring Boot WebMVC / WebFlux
  + Spring AI MCP Server Starter or MCP Java SDK Server
  + Version-matched Streamable HTTP transport / endpoint
  + Spring Security
  + Spring Security OAuth2 Resource Server
  + Trusted Authorization Server/JWKS or introspection
  + Business controls for scopes/tenant/resource
```

### 7.1. Maven Dependencies for the Security Layer

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
</dependencies>
```

These are the two **security** dependencies, not the entire MCP Server dependency set. Choose the Spring AI BOM, MCP Starter/SDK, MVC/WebFlux, and transport to match your project version; do not copy legacy HTTP+SSE configuration and assume it is compatible with Streamable HTTP.

### 7.2. Configuring the Issuer URI for JWT

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test

# The lab.* group is application-defined configuration.
# It is NOT automatically read by the Spring AI Starter.
lab:
  mcp:
    public-endpoint: https://mcp.example.test/mcp
    resource-id: https://mcp.example.test/mcp
    required-audience: https://mcp.example.test/mcp
```

`spring.security.oauth2.resourceserver.jwt.issuer-uri` is a standard Spring Security property. The `lab.*` fields describe the intended contract and must be consumed explicitly by your application to take effect.

If using discovery to locate JWKS, account for AS connectivity at startup/runtime. You can configure the JWKS URI explicitly when the system needs to boot independently of metadata discovery; however, **keep issuer and audience validation enabled**.

## 8. Protecting the HTTP Endpoint with SecurityFilterChain

**Servlet/WebMVC** example with an illustrative `/mcp` endpoint:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/mcp", "/mcp/**")
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                // Restrict CSRF disable to the Bearer-only chain
                // after evaluating Origin/CORS and threat model.
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }
}
```

**Explicit limitations:**

- `HttpSecurity` is for **Servlet/WebMVC**. For **WebFlux**, use `SecurityWebFilterChain`, `ServerHttpSecurity`, and version-appropriate reactive security context.
- `securityMatcher` must match the **actual MCP endpoint**. If the path is `/api/mcp` or a gateway rewrites it, adjust the matcher after verifying routing rather than copying `/mcp` blindly.
- `authenticated()` applies to all HTTP methods in the matcher, including POST, GET SSE, and DELETE session when supported by the implementation; do not protect only POST.
- `oauth2ResourceServer().jwt()` requires a valid `JwtDecoder`. If the AS issues opaque tokens, configure `opaqueToken` separately.
- `SessionCreationPolicy.STATELESS` governs the **Spring Security HTTP session**; it does not mean the MCP Server is forced to be stateless or lacks `Mcp-Session-Id`.
- Disabling CSRF applies only to a **stateless API relying solely on Bearer headers**. Never disable CSRF across a cookie/session-based UI. Origin/CORS still need evaluation.
- Define a security policy for routes **not** matching the MCP chain; avoid an overly broad `permitAll` fallback chain.

### Protecting Multiple Methods of the Same Endpoint

Test at least:

```text
POST   /mcp               (JSON-RPC requests/notifications)
GET    /mcp               (SSE if transport permits)
DELETE /mcp               (terminate session if supported)
POST   /mcp/              (if trailing slash is accepted)
GET    /.well-known/oauth-protected-resource
GET    /actuator/health
POST   /admin/...
```

Well-known metadata may need to be public for OAuth discovery, but expose **only the exact metadata endpoint**. Health may be public or private per product policy. Admin endpoints must be protected separately.

**Never** guard an endpoint merely by checking "an Authorization header is present." Only Spring Security and a trusted JWT Decoder or introspector validate tokens.

## 9. Configuring JWT Audience Validation

If you verify only signature/issuer while ignoring `aud`, tokens intended for another resource can be misused at the MCP Server. This section configures an explicit JWT Decoder and validator.

### Java: JwtDecoder + Audience Validation

```java
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer,
            @Value("${app.security.jwk-set-uri}")
            String jwkSetUri,
            @Value("${app.security.required-audience}")
            String requiredAudience) {

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

        OAuth2TokenValidator<Jwt> defaultIssuerValidation =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            List<String> aud = jwt.getAudience();
            if (aud != null && aud.contains(requiredAudience)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Wrong audience for MCP resource",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        defaultIssuerValidation, audience));
        return decoder;
    }
}
```

And configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test

app:
  security:
    jwk-set-uri: https://id.example.test/keys
    required-audience: https://mcp.example.test/mcp
```

`/keys` is merely an **illustrative** JWKS endpoint; retrieve the real URL from Authorization Server metadata instead of guessing. This follows a common Spring Security pattern; verify signatures, algorithm/`kid`, key rotation, clock skew, and auto-configuration behavior for your exact release.

**Invariants:** a token with a valid `iss` but wrong `aud` must be rejected; tokens missing an audience must not pass; invalid signatures or expired tokens must be blocked. `JwtValidators.createDefaultWithIssuer` provides standard validation per Spring Security version, **not tenant business authorization**.

## 10. Opaque Tokens and Introspection

If the AS issues opaque access tokens, the Resource Server cannot inspect claims by decoding a JWT. It needs introspection (RFC 7662) or an equivalent AS/RS verification mechanism.

Spring Security example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: mcp-resource-server
          client-secret: ${MCP_INTROSPECTION_SECRET}
```

`/oauth2/introspect` is **illustrative**; load secrets from a secret manager or environment variables, never commit them to the repository. For opaque tokens:

- Verify `active=true` from introspection and check target/token claims per the AS contract.
- Validate resource/audience and scopes/tenant when policy requires; never treat `active=true` as unconditional authorization.
- When introspection is unavailable, fail closed or use a vetted fallback—never drop authentication.
- Cache introspection results only with an appropriate TTL/`exp`/revocation policy; never log raw tokens as cache keys.
- Block `active=false`, revoked/expired tokens, bad introspection credentials, and timeouts.

Do not ambiguously enable both JWT and opaque tokens on the same chain; if supporting both, define deterministic decoder/introspector selection rather than trying whichever "accepts" first.

## 11. HTTP Authentication Differs from Per-MCP-Method Authorization

A single `/mcp` endpoint may concurrently serve:

```text
initialize
tools/list
tools/call
resources/list
resources/read
prompts/list
prompts/get
notifications/...
```

An HTTP matcher sees only path/method/content type; it **does not automatically know** the tool name in `params.name` or the URI in `params.uri`. Therefore:

| Layer | Decision |
| --- | --- |
| Resource Server filter | Valid token, issuer/audience/expiry |
| MCP request routing | Method supported and allowed in request context |
| `tools/list` | Tools allowed to be advertised to the principal |
| `tools/call` | Scope, tool name, input schema, tenant, object permissions, and approval |
| `resources/read` | Permission to read URI and content, preventing cross-tenant document access |
| `prompts/get` | Permission to select prompt, arguments, and embedded data |
| ChatClient Host | Tool callback allowlist, consent, identity delegation |
| Business service | Transaction/idempotency and authorization at the side-effect boundary |

**Never assume tools hidden from `tools/list` cannot be called.** Callers can send `tools/call` directly. Handlers must enforce authorization themselves.

### Illustrative Scopes

| Action | Required Scope | Additional Checks |
| --- | --- | --- |
| `lookup_order_status` | `orders:read` | `orderId` belongs to tenant and principal has access |
| `create_support_ticket` | `tickets:write` | Confirmation, quota, idempotency |
| `resources/read(policy://alpha/...)` | `policies:read` | URI tenant, version, sensitive data |
| `prompts/get(draft_delivery_update)` | `orders:read` or dedicated policy | Arguments and referenced documents |
| `tools/list` | Discovery policy | Avoid unintentionally exposing sensitive tools |

Scope names are agreed upon by the **AS and application**, not fixed MCP defaults. JWT `scope`/`scp` claims may be mapped by Spring Security to `SCOPE_orders:read` authorities via default converters in some releases; verify against your actual tokens and SDK.

## 12. Java: Method Security and Tenant Checks in Services

Enable Spring Method Security when using compatible Servlet/bean services:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {}
```

Business service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String status(String orderId) {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        if (!(auth instanceof JwtAuthenticationToken jwtAuth)) {
            throw new SecurityException("JWT principal required");
        }

        String tenant =
                jwtAuth.getToken().getClaimAsString("tenant_id");

        if (tenant == null || tenant.isBlank()) {
            throw new SecurityException("Tenant unavailable");
        }

        return repository
                .findStatusByTenantAndOrderId(tenant, orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order unavailable"));
    }
}
```

`OrderRepository` is an **application-defined** service/repository; this example will not compile without implementing it. For Client Credentials tokens lacking `tenant_id`, define a trusted **service-to-tenant** mapping policy; never skip tenant checks or accept a model-generated `tenantId`.

An MCP handler can invoke the service:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderMcpTools {

    private final OrderQueryService service;

    public OrderMcpTools(OrderQueryService service) {
        this.service = service;
    }

    @Tool(description = "Look up order status according to caller permissions")
    public String lookupOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return service.status(orderId);
    }
}
```

Registering `@Tool` as an MCP tool depends on the Starter/adapter and version. **Do not assume** merely annotating `@Component` exposes the tool on the Server.

**Proxy warning:** `@PreAuthorize` only takes effect when calls pass through a Spring proxy. Self-invocation or instantiating services outside the container bypasses method security; write integration tests hitting the actual tool handler.

**Async/reactive warning:** `SecurityContextHolder` on a Servlet thread does not automatically carry into executor threads or reactive chains. WebFlux requires reactive security context / Reactive Method Security; passing identity into async handlers requires controlled propagation, never copying bearer tokens into prompt arguments.

## 13. User Delegation, Service Tokens, and Confused Deputy

A `ChatClient` application might serve thousands of users through a single MCP Client using one service token. If that service holds broad privileges, the model could request actions the end user is not authorized to perform.

### Distinguishing Identities

| Token | Represents | Risk |
| --- | --- | --- |
| User delegated token | User/Client per grant | Token leak, scope, consent, and refresh |
| Client Credentials token | Application/service | Service permissions used in place of user permissions |
| Token exchange/on-behalf-of | AS-authorized identity/actor | Must verify subject, audience, scope, and delegation policy |

**Never use another API's access token to call MCP merely because they share an issuer.** When an MCP-specific token is needed, request one using resource indicators (RFC 8707) where supported, or use AS-provided token exchange/delegation. The Resource Server must validate `aud`.

### Do Not Use Arguments to "Pass Permissions"

Wrong:

```json
{
  "name": "lookup_order_status",
  "arguments": {
    "orderId": "A-1001",
    "tenantId": "beta",
    "isAdmin": true
  }
}
```

The model generates arguments. The Server must never treat such `tenantId` or `isAdmin` fields as proof of permission. Derive tenant/roles from verified authentication; if extra fields do not belong to the JSON Schema, reject them immediately.

### User Confirmation for Write Tools

Coordinate across layers:

1. Advertise tool callbacks strictly per use case and permissions.
2. Have the Host request user confirmation when policy requires.
3. Have the MCP Server verify `tickets:write` and object ownership.
4. Use a Host-generated idempotency key that the LLM cannot arbitrarily mutate.
5. Write audit logs using the trusted identity without logging tokens.

**Tool filtering in ChatClient does not replace authorization on the MCP Server.** They are two distinct boundaries.

## 14. MCP Sessions, HTTP Methods, SSE, and Token Expiry

Streamable HTTP may use `Mcp-Session-Id`, JSON or SSE responses, and several HTTP methods depending on version.

| Artifact | Function | Not |
| --- | --- | --- |
| `Mcp-Session-Id` | Manages MCP protocol session when Server is stateful | OAuth access token or permission |
| HTTP Bearer header | Authenticates the current HTTP request | Blanket permission for all business tools |
| `MCP-Protocol-Version` | Negotiates MCP format/capabilities | Scope or token version |
| SSE/HTTP connection | Channel for responses/notifications | Proof that the user remains logged in |
| Spring Security HTTP session | Browser/cookie session infrastructure when present | Equivalent to MCP session |

Do not authenticate only `initialize` and then let every request carrying a session ID skip checks. In a stateless Bearer Resource Server design, **every HTTP request is token-checked per policy**. MCP session IDs must still be bound to the proper connection/principal to prevent session fixation/hijacking in stateful implementations.

### Protect All Actively Used HTTP Paths

- **POST `/mcp`:** sends JSON-RPC.
- **GET `/mcp`:** if the Server supports server-to-client SSE streams.
- **DELETE `/mcp`:** if the Server/version supports session termination.
- Admin/metrics/metadata routes need their own policies.

Protecting only POST while leaving GET SSE public can leak data. If GET is unsupported, the Server may return `405`; do not conclude POST MCP is broken.

### Token Expiring Mid-Stream

An SSE connection may be authenticated when opened while the token expires before the stream closes. Policies must define stream lifetime limits, token refresh/reconnect behavior, and whether private events may continue. **Do not assume** Spring Security automatically cuts a stream at `exp` if authentication occurs only when the request opens. On reconnect, the Client needs a fresh valid token.

## 15. Reverse Proxies, TLS, Origin, CORS, and CSRF

### Protecting the Path

```mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS + Bearer"| P["Ingress/Gateway"]
    P -->|"Trusted TLS/mTLS or other protection"| S["Spring Security"]
    S --> M["MCP /mcp"]
    M --> B["Tenant-aware service"]
```

Common operational pitfalls:

- Gateway strips paths inconsistently: Client calls `/ai/mcp` while upstream receives `/ai/mcp` even though handlers only listen on `/mcp`.
- Untrusted forwarded headers cause metadata/challenges to advertise `http` or the wrong hostname.
- Gateway drops `Authorization` or session/protocol headers.
- Proxy returns `302 /login` HTML instead of `401 Bearer`.
- SSE is buffered, hits idle timeouts, or drops connections.
- Proxy/cache shares private responses across principals.
- TLS certificate mismatches hostname or upstream transmits tokens over an unprotected network.

### Origin Validation and DNS Rebinding

For an HTTP MCP Server reachable from a browser/webpage, validate **Origin** per the transport/Server specification when applicable, especially for localhost or internal-network Servers. CORS is not authentication; it cannot block non-browser clients calling directly. Configure CORS only for origins, methods, and headers actually required.

### CSRF

If the MCP endpoint uses **stateless Bearer headers** rather than browser cookies/sessions, CSRF can be disabled for that dedicated chain after evaluating the threat model. **Never disable it across the whole application** if other routes still use cookies and browser sessions. Origin validation, HTTPS, and bearer authorization remain necessary.

## 16. Distinguishing HTTP 401/403 from MCP Errors

| Signal | Layer | Meaning | Action |
| --- | --- | --- | --- |
| HTTP `401 Unauthorized` | Authentication | Missing/invalid/expired token | Acquire token via proper flow; no infinite retries |
| HTTP `403 Forbidden` | Authorization | Authenticated request lacking HTTP-layer permission | Check scope/delegation; do not fall back to anonymous |
| HTTP `404` | Route/session | Wrong path or invalid session per contract | Check gateway, headers, and logs |
| HTTP `405` | HTTP method | GET SSE unsupported or wrong endpoint | Check transport version |
| HTTP `406/415` | Content negotiation | Invalid `Accept`/`Content-Type` | Send expected HTTP headers |
| JSON-RPC `error` | MCP request/protocol | Method/params/dispatch failure | Inspect `error.code` and contract |
| `CallToolResult.isError=true` | Tool execution | Handler reports business error | Handle business outcome |
| HTTP timeout/EOF | Transport | Connection lost; backend outcome unknown | Check state; never blindly retry write tools |

401 challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

403 insufficient scope when the HTTP policy/handler emits the corresponding challenge:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tickets:write"
Cache-Control: no-store
```

Exact headers depend on Spring Security entry points, access-denied handlers, and OAuth metadata wiring. An internal handler error may be represented as a JSON-RPC error or tool result rather than HTTP 403; confirm the Server's actual contract.

**Never let an MCP Client receive an HTML login page.** An API-facing HTTP OAuth Resource Server should return a proper Bearer challenge rather than redirecting to a browser form login. Client OAuth flows/dialogs belong to the Client and AS.

## 17. Connecting Spring AI MCP Client and ChatClient Safely

A compliant MCP Client must:

1. Know the real resource identifier and endpoint.
2. Acquire tokens via the proper grant from the OAuth Client/AS, or receive valid tokens through a trusted host mechanism.
3. Send `Authorization: Bearer ...` on every protected HTTP request, including initialize, tool calls, and streams/reconnects where applicable.
4. Let the SDK manage `Mcp-Session-Id`/`MCP-Protocol-Version` per version.
5. Register only tool callbacks appropriate for the user's permissions and use case with `ChatClient`.
6. Never place tokens in tool descriptions, prompts, arguments, URLs, or logs.
7. Partition credentials by connection/resource ID when multiple MCP Servers exist.
8. When tokens expire, perform bounded refresh/reconnect and check write-operation state before retrying.

Illustrative initialize request:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Authorization: Bearer <ACCESS_TOKEN_FROM_OAUTH_CLIENT>
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "support-chat",
      "version": "1.0.0"
    }
  }
}
```

This is a **sample request**, not an executed transcript. The SDK/Client must negotiate the actual `protocolVersion` and transport. The placeholder `ACCESS_TOKEN_FROM_OAUTH_CLIENT` is not a real token.

### Do Not Confuse the Spring AI Starter with an OAuth Client

The Spring AI MCP Client Starter can auto-configure transport connections and tool callbacks depending on version. However, **it does not by default** perform complete RFC 9728 discovery, OAuth PKCE login, token refresh, and per-user delegation. Check which APIs/configs your SDK/Starter provides and integrate a trusted OAuth Client where needed.

### Integrating with ChatClient

End-to-end flow:

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host / ChatClient
    participant C as MCP Client + OAuth
    participant R as MCP Resource Server
    participant B as Order Service

    U->>H: Where is order A-1001?
    H->>H: Host permissions + allowlist
    H->>C: ToolCallback lookup_order_status
    C->>R: POST /mcp, Bearer access token
    R->>R: Validate iss/aud/exp
    R->>B: Check SCOPE_orders:read + tenant
    B-->>R: IN_TRANSIT
    R-->>C: MCP CallToolResult
    C-->>H: Tool result
    H-->>U: Verified order status
```

If the model answers "IN_TRANSIT" without calling the tool, that reply does not prove MCP/OAuth works. Trace `model tool call → ToolCallback → authenticated HTTP MCP request → Server authz → tool result`.

## 18. Observability and Protecting Secrets

Data to log safely under control:

```text
trace_id
mcp_connection_id
http_method
public_mcp_route
oauth_issuer_id
audience_validation_result
authentication_result
authorization_result
principal_type=user|service
tenant_partition (minimized sensitivity)
mcp_method
tool_name_or_resource_kind
http_status
jsonrpc_error_code_if_any
tool_result_is_error
latency_ms
```

Never log:

- Raw access tokens, refresh tokens, Authorization headers, cookies.
- Client secrets, private keys, introspection secrets.
- Full JWT claims/subjects/emails containing personal data.
- Raw `Mcp-Session-Id` values unnecessarily.
- Tool arguments containing order details or private resource contents.
- Tokens in URL query strings, even for debugging.

Some **application-defined** metrics:

| Suggested Metric Name | Meaning |
| --- | --- |
| `mcp_http_authn_rejections_total` | Missing/invalid token |
| `mcp_http_authz_denied_total` | Missing HTTP scope/permission |
| `mcp_tool_authorization_denied_total` | Rejected at handler |
| `mcp_audience_validation_failures_total` | Token not intended for resource |
| `mcp_introspection_errors_total` | AS/introspection error |
| `mcp_session_reconnects_total` | Reconnect/refresh |
| `mcp_tool_latency_seconds` | Tool latency |

Avoid unbounded metric labels containing tokens, user IDs, request IDs, or order IDs due to cardinality and privacy risks.

## 19. Testing Spring Security and MCP End-to-End

### Testing HTTP Policy with MockMvc

For **Servlet**, you can test 401 and authenticated requests with Spring Security Test:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class McpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void rejectsMissingBearerToken() throws Exception {
        mvc.perform(post("/mcp")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void acceptsMockedJwtAtAuthenticationLayer() throws Exception {
        mvc.perform(post("/mcp")
                .with(jwt().jwt(token -> token
                        .claim("scope", "orders:read")
                        .claim("aud", "https://mcp.example.test/mcp")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(result -> {
                if (result.getResponse().getStatus() == 401) {
                    throw new AssertionError(
                            "Unexpected authentication rejection");
                }
            });
    }
}
```

**Warning:** `{}` is not a valid MCP `initialize` payload, so the second test **does not prove MCP transport success**. More importantly, Spring Security Test's `jwt()` creates a mocked principal and **does not execute real signature/issuer/audience validation through the decoder**. Dedicated decoder tests and real HTTP integration tests are mandatory.

### Dedicated JWT/Opaque Validator Tests

Generate controlled test tokens using a JWKS fixture or test AS:

- Valid signature/issuer/audience/`exp`.
- Wrong issuer.
- Wrong audience with the same issuer.
- Expired token, future `nbf`.
- Bad signature, disallowed algorithm or `kid`.
- Missing scope.
- Missing/invalid tenant claim.
- ID token presented as an access token where the profile distinguishes them.
- For opaque tokens: `active=false`, introspection timeout, insufficient scope/audience.

### Testing MCP Directly Before ChatClient

Using a real MCP Client:

```text
1. Acquire a token scoped to the MCP resource.
2. POST initialize with Authorization Bearer.
3. Verify protocolVersion/capabilities.
4. Send notifications/initialized per transport version.
5. Call tools/list and verify advertised tools match permissions.
6. Call tools/call(lookup_order_status, A-1001).
7. Attempt creating a ticket without SCOPE_tickets:write.
8. Attempt reading another tenant's order.
9. Test expired token and refresh/reconnect.
10. Have ChatClient call tools and observe HTTP/MCP traces.
```

Never treat a bare HTTP `200` or a plausible LLM answer as sufficient proof.

## 20. Security Test Matrix

Negative test cases PASS when the system rejects accurately, leaks no data, and causes no unauthorized side effects.

| Test ID | Scenario | PASS Result |
| --- | --- | --- |
| `HTTP-01` | POST `/mcp` without token | HTTP 401, does not reach handler |
| `HTTP-02` | GET SSE `/mcp` missing token when Server supports GET | Does not open private stream |
| `HTTP-03` | DELETE session `/mcp` without token when supported | Does not terminate another user's session |
| `HTTP-04` | Admin routes outside MCP | Still protected by dedicated admin policy |
| `HTTP-05` | Gateway path rewrite match/mismatch | Chain protects the actual endpoint |
| `HTTP-06` | Selective public well-known metadata | Client discovery works; private APIs stay private |
| `JWT-01` | JWT with valid issuer, audience, signature, lifetime | Authentication PASS |
| `JWT-02` | JWT with wrong issuer | Rejected |
| `JWT-03` | JWT with valid issuer, different audience | Rejected |
| `JWT-04` | Expired JWT | Rejected |
| `JWT-05` | JWT not yet valid | Rejected |
| `JWT-06` | JWT with invalid signature | Rejected |
| `JWT-07` | JWT with untrusted `kid`/alg | Rejected |
| `JWT-08` | ID token sent instead of access token | Rejected for wrong token purpose |
| `JWT-09` | Valid JWT missing required scope | Authn may PASS; authz rejects |
| `OPAQUE-01` | Introspection active and right resource | Token valid per policy |
| `OPAQUE-02` | Introspection inactive/revoked | Rejected |
| `OPAQUE-03` | Introspection timeout | Fail closed; tool does not run |
| `META-01` | Protected Resource Metadata matches resource ID | Client locates AS per contract |
| `META-02` | 401 challenge includes metadata when required | MCP Client discovery works |
| `META-03` | AS metadata from untrusted URL | Client does not send tokens to rogue endpoints |
| `AUTH-01` | Alice reads alpha order with `orders:read` | Succeeds with accurate data |
| `AUTH-02` | Alice without `tickets:write` calls create ticket | Rejected; no ticket created |
| `AUTH-03` | Bob in tenant beta reads alpha order | No alpha data leaked |
| `AUTH-04` | Hidden tool called directly via `tools/call` | Server still checks permissions |
| `AUTH-05` | Cross-tenant `resources/read` | Rejected |
| `AUTH-06` | `prompts/get` embedding unauthorized data | Not leaked into model context |
| `AUTH-07` | Model passes forged `tenantId`/`isAdmin` | No privilege escalation |
| `AUTH-08` | Service token lacking user subject | Uses service/delegation policy; does not assume user rights |
| `AUTH-09` | Spring method self-invocation bypass | Test catches/design prevents bypass |
| `SESS-01` | Valid Session ID but missing access token | Protected endpoint call denied |
| `SESS-02` | Stale session + different principal | No data leakage |
| `SESS-03` | Reconnect with new token | Reconnects and refreshes metadata |
| `SESS-04` | Token expires on long-lived stream | Stream lifetime/reconnect per policy |
| `PROXY-01` | Gateway strips Authorization header | 401, no anonymous fallback |
| `PROXY-02` | TLS hostname mismatch | Client rejects |
| `PROXY-03` | Disallowed Origin | Server rejects per policy |
| `PROXY-04` | Buffered/idle-timed-out SSE | Properly monitored and recovered |
| `PROXY-05` | HTTP cache mixes tenant responses | No unauthorized response sharing |
| `ERR-01` | Invalid JSON-RPC params with valid token | Classified as request/protocol error |
| `ERR-02` | Tool returns `isError=true` | Classified as business error |
| `ERR-03` | Timeout after write tool | Checks idempotency/state |
| `ERR-04` | MCP API returns 302 login | Misconfiguration caught |
| `AI-01` | ChatClient has MCP ToolCallbacks | Correct tool metadata |
| `AI-02` | Model actually invokes tool | Server receives Bearer + MCP `tools/call` |
| `AI-03` | Multiple MCP Servers with distinct audiences | Credentials never sent across servers |
| `AI-04` | OAuth token refresh | No secret leak; safe retry |
| `COMP-01` | Upgrade Spring Security/Spring AI/MCP SDK | Security + MCP flows remain PASS |

Only run the JWT or opaque group **matching the token type your AS actually issues**; mark the inapplicable group N/A with justification. When OAuth discovery is required, do not mark PASS if tokens must be pasted manually into the Client when the product requires an automated OAuth flow.

### Key Invariants

```text
No valid bearer access token => no protected MCP HTTP method.
Valid signature with wrong issuer/audience => reject.
Mcp-Session-Id without HTTP authentication => reject.
LLM arguments cannot grant tenant, admin role or scope.
Tool filtering/discovery does not replace tools/call authorization.
HTTP 401/403 != JSON-RPC error != CallToolResult.isError.
Spring Security session != MCP protocol session.
No access/refresh token in prompts, tool arguments, URLs or logs.
```

## 21. Lab Practice and Definition of Done

### Step 1 — Pin the Environment

Record Spring Boot, Spring Security, Spring AI BOM, MCP Java SDK, MCP protocol version, and transport. Verify the Server runs Streamable HTTP at the **actual endpoint**, without assuming `localhost` or legacy `/sse`.

### Step 2 — Prepare a Test AS

Configure issuer, resource ID/audience, scopes, and principals `alice` (alpha), `bob` (beta), and service `support-chat`. Use **dummy** tokens/keys and never commit secrets.

### Step 3 — Configure the Resource Server

Add dependencies, `issuer-uri`/JWKS or opaque introspection, and a `SecurityFilterChain` protecting the exact `/mcp` routes/methods. For JWTs, validate **issuer and audience**.

### Step 4 — Protect Business Operations

Register `lookup_order_status`, `create_support_ticket`, and resources/prompts if used. Invoke method-secured services paired with tenant and object ownership checks; do not treat scopes as sufficient without record-owner checks.

### Step 5 — Publish OAuth Discovery When Required by Clients

If the SDK/version uses OAuth Protected Resource Metadata, publish metadata and `WWW-Authenticate` per contract, keeping the metadata route selectively public. Verify the metadata resource ID matches the resource for which the AS issues tokens.

### Step 6 — Connect Client and ChatClient

Have the MCP Client acquire an access token with the **right audience**, then run `initialize`, `tools/list`, and `tools/call`. Register callbacks for `ChatClient`. Record traces: model call → callback → MCP HTTP request → Server authz → result.

### Step 7 — Inject Failures

Test missing token, bad signature/issuer/audience, missing scope, cross-tenant access, token expiry, reconnect, invalid origin, proxy header stripping, and buffered SSE. Ensure `401`/`403` responses are not conflated with JSON-RPC errors.

### Acceptance Report

```markdown
# Spring AI MCP HTTP OAuth Resource Server — Acceptance Report

Environment:
- Spring Boot and Spring Security versions:
- Spring AI BOM / MCP Java SDK versions:
- MCP endpoint and transport:
- Negotiated MCP protocolVersion:
- Authorization Server issuer:
- JWT or opaque access token:
- Required resource/audience:
- JWKS or introspection endpoint:
- Protected Resource Metadata endpoint:
- OAuth grant/Client credentials management:

Policies:
- SecurityFilterChain route/method coverage:
- Token validation issuer/aud/exp/algorithm:
- Scope/authority mapping:
- Tenant/resource/tool authorization:
- Delegation/approval/idempotency:
- Origin/CORS/CSRF/TLS/proxy:
- Session, token refresh and reconnect:
- Secret/logging controls:

| Group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| HTTP | HTTP-01..HTTP-06 | | |
| JWT | JWT-01..JWT-09 | | |
| Opaque | OPAQUE-01..OPAQUE-03 | | |
| Metadata | META-01..META-03 | | |
| Authorization | AUTH-01..AUTH-09 | | |
| Session | SESS-01..SESS-04 | | |
| Proxy/TLS | PROXY-01..PROXY-05 | | |
| Error handling | ERR-01..ERR-04 | | |
| ChatClient | AI-01..AI-04 | | |
| Compatibility | COMP-01 | | |

Evidence:
- Bearer 401 challenge:
- Valid and wrong-audience token tests:
- Metadata discovery and AS configuration:
- MCP initialize/tools/list/tools/call transcript:
- Cross-tenant/unauthorized tool tests:
- Token refresh/reconnect traces:
- No-secret-leak evidence:
- ChatClient callback/Server invocation trace:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** the HTTP Server genuinely requires a valid Bearer access token; issuer/audience/signature/lifetime or introspection is verified; all tools/resources/prompts honor tenant permissions; OAuth discovery works when required; SSE, sessions, TLS, and proxies create no bypasses; and `ChatClient` invokes tools through the authenticated MCP Client without leaking tokens.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `initialize` as user authentication | Sessions lack permission binding | HTTP OAuth Bearer auth on every request |
| Checking only JWT signature | Tokens from other APIs can be misused | Validate issuer + **audience** |
| Using ID token instead of access token | OAuth purpose confusion | Request tokens scoped to the MCP protected resource |
| Protecting only POST `/mcp` | GET SSE/DELETE may leak | Cover all required methods/routes |
| Using MCP session ID instead of token | Session confusion | Separate HTTP auth from MCP sessions |
| Enabling Resource Server and expecting `/authorize`, `/token` | Client cannot obtain tokens | Use a dedicated Authorization Server |
| Missing metadata when Client requires discovery | OAuth flow fails | Version-matched Protected Resource Metadata/challenges |
| Using `tools/list` for authorization | Hidden tools can be called directly | Authorize inside `tools/call` |
| Checking scopes without tenant/owner | Cross-tenant data leak | Tenant from principal + resource ACL |
| Using `@PreAuthorize` on self-invoked methods | May bypass Spring proxy | Separate service proxy and integration tests |
| Using a strong service token for all users | Confused deputy | Least privilege/delegation |
| Passing tokens in tool arguments/prompts | Credential leak | OAuth HTTP headers |
| Disabling CSRF for the entire app | Browser/cookie exposure | Limit to stateless bearer chain |
| Returning HTML login to MCP Client | Client cannot parse challenge | HTTP 401 Bearer |
| Confusing `isError=true` with HTTP 401 | Wrong retry/UX behavior | Distinguish HTTP/JSON-RPC/tool errors |
| Treating MockMvc `jwt()` as real signature testing | Misses issuer/aud validation bugs | Decoder/AS integration tests |
| Logging raw Authorization/JWT | Secret leakage | Redaction and trace IDs |
| Skipping auth on SSE streams | Information leakage | Protect GET and session lifecycle |

## 23. Self-Check Questions

1. How do the responsibilities of a Resource Server differ from those of an Authorization Server?
2. Why must a token with a valid signature but wrong `aud` be rejected?
3. Does `Mcp-Session-Id` prove a user is logged in?
4. Why is merely configuring `authenticated()` for `/mcp` insufficient to protect all tools?
5. Does hiding a tool from `tools/list` prevent direct `tools/call` requests?
6. How does the `orders:read` scope differ from permission to read order `A-1001` specifically?
7. When should you choose a JWT validator versus opaque introspection?
8. How does Protected Resource Metadata differ from MCP `resources/list`?
9. Why does enabling Spring Security Resource Server not automatically create OAuth `/token`?
10. How does `WWW-Authenticate` differ from a JSON-RPC `error`?
11. Can a token whose audience is Server A be used on Server B?
12. Why is a client credentials token not automatically equivalent to end-user permissions?
13. How does security context handling differ between Servlet and WebFlux?
14. Why must GET SSE and paths behind reverse proxies be protected?
15. How do CORS, Origin validation, and Bearer auth protect against different risks?
16. What does `jwt()` in MockMvc prove, and what does it fail to prove?
17. When an access token expires, how should the Client refresh/reconnect?
18. Why must tokens never be sent in tool arguments or ChatClient prompts?
19. What evidence demonstrates that tool execution is both authenticated and properly authorized?
20. If a write tool times out, can it automatically retry immediately after fetching a new token?

**Key Takeaway:** An **OAuth 2.0 Resource Server** protects the **MCP HTTP endpoint** by verifying tokens for the right issuer, audience, and lifetime, while authorization for **each tool/resource/prompt, tenant, and business resource** must be enforced independently. Never use `Mcp-Session-Id` instead of an access token, never use tool metadata or arguments as proof of permission, and never send credentials to the model. Consider a connection secure only when HTTP authentication, OAuth discovery where required, business authorization, token refresh, SSE/transport behavior, and `ChatClient` integration are all verified through end-to-end tests.
