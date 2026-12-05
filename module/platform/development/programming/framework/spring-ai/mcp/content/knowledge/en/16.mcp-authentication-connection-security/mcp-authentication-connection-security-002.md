# Establishing an Authentication Boundary for MCP Endpoints with Spring Security

> **Chapter:** MCP Authentication and Connection Security  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI uses the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts under a unified contract. When an MCP Server exposes an HTTP endpoint, data travels over the network and can be called by clients other than the `ChatClient` application. Therefore, an authentication boundary must be placed at the Spring Security layer before processing the MCP protocol, along with authorization per tool, resource, and business operation.

## Learning Objectives

Upon completing this lesson, you can:

1. Distinguish authentication, endpoint authorization, MCP operation permissions, and object-level authorization.
2. Configure a `SecurityFilterChain` for an MCP HTTP endpoint using Spring Security and OAuth2 Resource Server JWT.
3. Define how to validate issuer, audience, expiry, scopes, and trusted token claims.
4. Design appropriate CORS, CSRF, Origin/DNS rebinding, and HTTPS/reverse proxy protections.
5. Protect all HTTP routes/methods of the MCP transport, including SSE and session management when supported by the version.
6. Pass the verified principal to services without turning `userId`, `tenantId`, or `isAdmin` into model-generated tool arguments.
7. Distinguish HTTP `401`/`403`, tool errors, timeouts, and safe retry policies.
8. Test endpoints and integrate the Spring AI MCP Client with `ChatClient` in a multi-tenant system.

## 1. Why Does an MCP Endpoint Need Its Own Authentication Boundary?

A customer support application might use `ChatClient` to call an MCP Server at:

~~~text
https://mcp.example.test/mcp
~~~

The MCP Server exposes:

- `get_order_status(orderId)`: looks up an order.
- `create_return_request(orderId, reason)`: creates a return request.
- `search_policy(query)`: searches permitted policies.

If the HTTP endpoint is unprotected, an unauthorized actor can send JSON-RPC with any HTTP client. They do not need to go through the chat application or wait for the AI model to decide to call a tool.

~~~mermaid
flowchart LR
    A["MCP Client / ChatClient"] --> B["TLS + Gateway"]
    B --> C["Spring Security Filter Chain"]
    C --> D["MCP HTTP transport / JSON-RPC"]
    D --> E["Tool / Resource / Prompt handler"]
    E --> F["Domain authorization + tenant"]
    F --> G["Database or internal API"]
~~~

In this architecture, the control steps are independent:

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller and are the credentials valid? | Verify JWT issuer, signature, expiry |
| **Endpoint authorization** | Does the caller have permission to enter `/mcp`? | Requires a valid token or connection scope |
| **MCP operation authorization** | Which tools/resources can the caller use? | Allowed `search_policy` but not `create_return_request` |
| **Object-level authorization** | Can the caller act on this specific record? | Cannot read orders belonging to another tenant |
| **Model data policy** | May the returned information be sent to the model? | Send only order status, not tokens/emails |

**MCP capabilities are not permissions.** A server advertising `tools`, `resources`, or `prompts` only states that it supports that kind of feature. Tool names, `description` fields, and JSON Schemas do not by themselves block an unauthorized caller.

## 2. Identifying Endpoints, Transports, and Versions

Never write security rules before knowing the actual entry paths.

| Transport | Entry Path | Protection Mechanism |
| --- | --- | --- |
| Streamable HTTP/WebMVC | HTTP routes, typically `POST` and potentially `GET`/`DELETE` | Servlet `SecurityFilterChain` |
| Streamable HTTP/WebFlux | HTTP reactive pipeline | `SecurityWebFilterChain` |
| Legacy SSE/HTTP | Stream-opening path and message-sending path depending on version | Protect **both** endpoints |
| STDIO | Child process `stdin`/`stdout` | Host/process/OS boundaries, not an HTTP filter chain |

Examples in this lesson use `/mcp` as the route. Another Spring AI MCP starter or MCP Java SDK release may use configurable endpoints or multiple paths. **Verify the exact routes after context-path and reverse proxy rewrites**, including secondary endpoints for SSE or messages.

### 2.1. An HTTP Session Is Not an MCP Session

In some transports/protocols, the `Mcp-Session-Id` header identifies an MCP session. It is not a password, bearer token, or proof that the caller is an admin. Spring Security can use `SessionCreationPolicy.STATELESS` while the MCP transport still manages its own session.

Distinguish:

- HTTP Security session: how Spring Security stores `Authentication`, if used.
- MCP transport session: connection/exchange state per the MCP SDK when supported by the version.
- Business identity: authenticated subject/tenant/scopes.

Never infer permissions solely from a session ID or JSON-RPC `id`.

### 2.2. Spring Security Resource Server Differs from an OAuth Authorization Server

In the HTTP authorization profile of MCP versions that use OAuth, clients may require discovery, protected-resource metadata, bearer challenges, and token audience/resource indicators per the specification. Spring Security OAuth2 **Resource Server** primarily protects endpoints and verifies access tokens; it **does not issue tokens itself**, does not act as an Authorization Server, and does not automatically fulfill every metadata endpoint an MCP Client may require.

You need an Identity Provider and configuration/discovery matching **the actual MCP protocol version, Spring AI, and MCP Java SDK**. Do not mix legacy MCP initialization flows with discovery flows from another version.

## 3. Threat Model for an MCP Server

Assume the application has two caller roles:

- Support staff: allowed to view orders within their managed scope and create return requests.
- Public knowledge assistant: permitted only to read public policies.

Threats to defend against:

1. Calling `/mcp` without a token or with a forged token.
2. Using a valid token whose **audience is for another API**.
3. Using a valid token to request a tool beyond its scopes.
4. Placing `isAdmin: true` or another `tenantId` in `tools/call.arguments`.
5. Using someone else's MCP session ID to receive SSE notifications.
6. Sending a forged/cross-origin `Origin` or exploiting a local HTTP endpoint for DNS rebinding.
7. Tricking a reverse proxy into trusting a client-supplied `X-Authenticated-User`.
8. Passing the MCP access token to the model via a prompt or tool output.
9. User A and User B sharing an MCP Client and getting mixed contexts.
10. Timing out on a write tool and retrying, creating duplicate business requests.

Separate security responsibilities by where sufficient information exists to enforce them: Spring Security understands HTTP and credentials; domain services understand objects, tenants, and permissions; the model is not responsible for authentication.

## 4. Configuring Spring Boot Dependencies

For an MCP HTTP Server using Spring Boot WebMVC, include the appropriate version of the Spring AI MCP Server starter alongside Spring Security and OAuth2 Resource Server.

Illustrative Maven security dependencies:

~~~xml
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
~~~

Equivalent Gradle:

~~~gradle
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
~~~

The Spring AI BOM and Spring Boot dependency management determine compatible versions. The exact MCP Server starter artifact depends on the transport and release line, so choose it for your project; do not assume security dependencies alone create the MCP route.

## 5. Example `SecurityFilterChain` Protecting an MCP HTTP Endpoint

Assumptions:

- The MCP Server runs on **WebMVC**, with routes `/mcp` and subpaths.
- Every HTTP request uses `Authorization: Bearer ...`.
- The endpoint **does not use login cookies** and does not rely on an HTTP session for authentication.
- An OAuth2/JWT issuer is configured.
- This is a dedicated MCP Server application; other routes must not be open by default.

~~~java
package example.mcp.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class McpSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain mcpEndpoint(HttpSecurity http) throws Exception {
        http.securityMatcher("/mcp", "/mcp/**")
            .cors(Customizer.withDefaults())
            // Only for bearer-only API model, not cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.OPTIONS, "/mcp", "/mcp/**")
                .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        // Suitable only for a dedicated MCP server.
        // Define separate explicit rules if actuator or other apps exist.
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
~~~

### 5.1. Configuration Breakdown

- `securityMatcher` selects **all requests** to `/mcp` and `/mcp/**` for the dedicated filter chain. If the actual transport also uses `/sse` or `/message`, add rules covering them.
- `@Order(1)` ensures the MCP chain is evaluated before the fallback chain.
- `anyRequest().authenticated()` requires HTTP authentication for every HTTP method hitting the MCP route, except `OPTIONS` preflights handled by CORS.
- `oauth2ResourceServer().jwt()` requires verifying the access token via the JWT decoder.
- `SessionCreationPolicy.STATELESS` avoids storing authentication in an HTTP session. **It does not disable MCP sessions**.
- `csrf.disable()` is scoped to the MCP chain and **is only justified under the bearer-only assumption** above.
- `fallback.denyAll` protects unspecified paths. In an application with other APIs, design another chain with appropriate policies rather than switching it arbitrarily to `permitAll`.

If you serve a WebMVC UI with cookies/sessions on another path, do not disable CSRF globally. If the MCP endpoint also accepts cookie authentication, design CSRF protection for that architecture.

### 5.2. Endpoint Rules Do Not Replace Tool Permissions

`tools/list`, `tools/call`, `resources/read`, and `prompts/get` can all share **the same HTTP POST /mcp**. A request matcher only sees the URL and HTTP method; it does not distinguish JSON-RPC `method` or `params.name`.

To block `create_return_request`, the service must check scopes and business permissions; do not rely on `@Tool(description = "Admin only")`.

## 6. Verifying JWTs: Issuer, Audience, and Scope

Example configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test

mcp:
  security:
    audience: mcp-orders-api
~~~

`mcp.security.audience` is an **application-defined** property. Merely placing it in YAML does not make Spring Security validate the audience; you must write a validator or use audience configuration appropriate to your actual version.

An illustrative valid JWT has claims:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "support-user-42",
  "aud": ["mcp-orders-api"],
  "scope": "orders:read returns:write",
  "exp": 1900000000
}
~~~

This is an unsigned illustrative payload and **must not be treated as a real access token**. During verification:

- Signature and algorithm must be valid per trust/JWK configuration.
- `iss` must belong to a trusted issuer.
- `aud` must match the current MCP Server/resource.
- `exp` and other time constraints must be valid.
- `scope` or `scp`, if used, must map to authorities per policy.
- Policy may require checking token type, client, or additional OAuth conditions.

**Never Base64-decode a JWT yourself and trust `role` or `tenantId` without verifying the signature.**

### 6.1. Example Custom Audience Validator

Using the Spring Security API supporting `NimbusJwtDecoder`:

~~~java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

// Place in @Configuration and pass issuer/audience
// from @ConfigurationProperties managed by the application.
@Bean
JwtDecoder jwtDecoder(McpJwtSettings settings) {
    String issuer = settings.issuer();
    String audience = settings.audience();

    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> validateAudience = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Invalid audience for MCP resource",
                    null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(issuer),
            validateAudience));

    return decoder;
}
~~~

`McpJwtSettings` is a **custom configuration class** that maps issuer/audience from trusted values; it is not a built-in Spring AI API. For your Spring Security version, verify builder/validator names and confirm the JWT decoder bean is actually used by the resource server.

Key test case: a token with a **valid issuer/signature but an audience belonging to another service** must be rejected. Do not issue a broad-scope, shared-audience token for every MCP Server without clear justification and policy.

### 6.2. Where to Check Scope Permissions?

You can require a connection scope at the HTTP endpoint if all requests need it, but business scopes must be checked separately:

| Tool | Illustrative Scope | Additional Check |
| --- | --- | --- |
| `get_order_status` | `orders:read` | Order belongs to permitted tenant/owner |
| `create_return_request` | `returns:write` | Return eligibility, order state, idempotency |
| `search_policy` | `policies:read` if internal docs | Permission per document/collection |

By default Spring Security may map JWT scopes to `SCOPE_...` authorities, though claim parsing and mapping depend on `JwtAuthenticationConverter` or actual configuration. Never assume a client-supplied `role=ADMIN` inside JSON-RPC becomes a Spring Security authority.

## 7. CORS, Origin, and DNS Rebinding

When a browser calls an MCP endpoint, allowed origins must be defined. Distinguish:

- **CORS**: browser policy governing whether cross-origin scripts can read responses.
- **Origin validation**: request-source control per transport rules; requires special scrutiny for DNS rebinding on local servers.
- **Authentication**: identity verification via real credentials.
- **Authorization**: permission checks on operations and data.

CORS **cannot block non-browser clients**. `curl` can omit `Origin` or set arbitrary headers.

### 7.1. Example CORS Allowlist

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource mcpCorsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://assistant.example.test"));
    cors.setAllowedMethods(
        List.of("GET", "POST", "DELETE", "OPTIONS"));
    cors.setAllowedHeaders(
        List.of("Authorization", "Content-Type", "Accept",
                "MCP-Protocol-Version", "Mcp-Session-Id",
                "Last-Event-ID"));
    cors.setExposedHeaders(List.of("Mcp-Session-Id"));
    cors.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/mcp", cors);
    source.registerCorsConfiguration("/mcp/**", cors);
    return source;
}
~~~

The origin here is an example domain, not a recommended default. If only backend-to-backend clients exist, opening CORS is usually unnecessary.

If a browser automatically attaches cookies/auth, `setAllowCredentials(false)` and disabling CSRF are no longer appropriate; design a browser/BFF flow or explicit cookie + CSRF policy.

### 7.2. Origin Policy Does Not Replace CSRF or Authentication

For local HTTP MCP:

1. Bind to `127.0.0.1` when only co-located clients are needed.
2. Validate `Origin` per MCP transport requirements and policy, rejecting disallowed sources.
3. Define trusted hosts/proxies; never trust `Host` or `X-Forwarded-Host` from arbitrary clients.
4. Never allow wildcard origins with sensitive credentials.
5. Never assume "running on localhost" means any web page or browser extension is trusted.
6. Protect the entry point with tokens and restrict tool/resource permissions even when Origin is valid.

Spring Security `cors(...)` is only one piece and does not by itself guarantee full DNS rebinding protection; test against your actual MCP SDK, web layer, and proxy configuration.

## 8. CSRF and Sessions: Choosing the Right Authentication Model

CSRF is especially critical when **the browser automatically attaches** credentials such as cookies. For an MCP endpoint that only accepts bearer access tokens in the Authorization header and does not rely on cookie sessions, disabling CSRF **only for the MCP chain** is typically appropriate.

However, all of these conditions must hold simultaneously:

- Tokens are sent only through client-controlled mechanisms and protected from XSS/theft.
- The MCP endpoint has no fallback authentication path using cookies/sessions.
- Origin/CORS, browser storage, and network controls have been evaluated.
- Other APIs using cookies still keep CSRF enabled appropriately.
- Access tokens are never placed in query strings where they leak into browser history, access logs, and referrers.

Spring Security's `SessionCreationPolicy.STATELESS` does not remove MCP transport sessions. `Mcp-Session-Id` is not an identity; verify credentials whenever an HTTP request/stream requires authentication.

## 9. Protecting POST, GET, DELETE, and SSE Completely

In supported Streamable HTTP versions:

- `POST /mcp` sends MCP messages.
- `GET /mcp` may open an SSE stream to receive notifications.
- `DELETE /mcp` may close a session.
- Other endpoints/HTTP methods depend on the transport and MCP version.

**Never protect only POST and leave the GET stream open publicly.** If SSE carries user- or tenant-specific notifications, leaving GET unauthenticated leaks data.

### 9.1. SSE Needs Its Own Lifetime and Permission Policy

For long-lived streams:

- Authenticate the stream-opening request.
- Bind principal/tenant/transport session to the correct recipient.
- Never deliver Tenant A's notifications to User B.
- Evaluate token expiry, revoked permissions, and how streams are terminated per architecture.
- Reconnects must re-authenticate on the new request.
- Never pass bearer tokens in URL query parameters just to open streams more easily.

Illustrative reverse proxy configuration for streaming:

~~~nginx
location /mcp {
    proxy_pass http://mcp_backend;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
}
~~~

`300s` is merely illustrative; choose timeouts matching your proxy, ingress, MCP Client, and stream behavior. Disabling buffering does not by itself make the endpoint secure, and additional SSE/message paths may need protection depending on the transport.

### 9.2. HTTP 401 Before the MCP Decoder Is Not a JSON-RPC Error

If a request lacks a token, Spring Security can return `401 Unauthorized` immediately before the JSON-RPC parser ever sees `tools/call`. In that case, the response **does not need to have a `CallToolResult.isError` structure**.

This allows accurate error classification and avoids treating a 401 as a tool business error for the model to resolve on its own.

## 10. Spring Security WebFlux: Using a Reactive Filter Chain

For an MCP Server running on WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

// Place in a @Configuration class with @EnableWebFluxSecurity.
@Bean
@Order(1)
SecurityWebFilterChain mcpReactiveChain(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers(
                "/mcp", "/mcp/**"))
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.OPTIONS, "/mcp", "/mcp/**")
            .permitAll()
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
~~~

This is the **core policy** for a bearer-only API; real applications also need CORS/Origin, a matching decoder, and a **fallback chain** protecting other routes. Do not mix WebMVC `HttpSecurity` into a reactive server and assume it protects WebFlux routes.

### 10.1. Reactive Context Is Not a Fixed ThreadLocal

Spring WebFlux propagates security context through the reactive pipeline. An MCP callback may run on a different scheduler or executor. Never assume `SecurityContextHolder.getContext()` on every thread holds the original HTTP request's principal.

When leaving the reactive chain, capture the context safely or use framework-supported propagation. Never store `currentUser`, `currentTenant`, or tokens in a mutable singleton shared across requests.

## 11. Passing the Verified Principal to Services, Not Model Arguments

A reasonable MCP tool call:

~~~json
{
  "jsonrpc": "2.0",
  "id": "req-42",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

`params.arguments` contains only the data the model needs to select the operation. It does not contain `tenantId`, `role`, `isAdmin`, or a bearer token.

### 11.1. Application Immutable Context

~~~java
import java.util.Set;

public record VerifiedCaller(
        String subjectId,
        String tenantId,
        Set<String> scopes) {

    public VerifiedCaller {
        if (subjectId == null || subjectId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid trusted caller");
        }
        scopes = Set.copyOf(scopes);
    }

    public boolean hasScope(String scope) {
        return scopes.contains(scope);
    }
}
~~~

`VerifiedCaller` is an **application-defined type**. Construct it from the verified JWT/principal and from a tenant **authorized for that caller**, never from request `_meta` or tool arguments.

### 11.2. Business Service Enforces Object-Level Permissions

~~~java
public final class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderStatusDto getOrderStatus(
            String orderId, VerifiedCaller caller) {

        if (!caller.hasScope("orders:read")) {
            throw new SecurityException("FORBIDDEN");
        }
        if (orderId == null || !orderId.matches("DH-[0-9]{1,12}")) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }

        return repository
            .findVisibleOrder(
                caller.tenantId(),
                caller.subjectId(),
                orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("ORDER_NOT_FOUND"));
    }
}
~~~

`OrderRepository` and `OrderStatusDto` are illustrative application classes. The repository must ensure it never returns orders belonging to an unauthorized tenant/owner; `orders:read` alone is not enough to view every order in the system.

### 11.3. Adapter Matching the Actual MCP Java SDK

~~~text
HTTP Security:
  validate Bearer JWT
  -> verified Authentication / principal

MCP Server adapter:
  capture the invocation's own principal
  -> build VerifiedCaller(subject, allowedTenant, scopes)

Tool handler:
  validate orderId from arguments
  -> orderService.getOrderStatus(orderId, caller)
  -> return minimal permitted DTO
~~~

**Do not assume Spring AI `ToolContext` automatically contains the MCP Server's HTTP headers or principal.** `ToolContext` belongs to Spring AI tool callbacks; the MCP Java SDK server exchange/context depends on the version and transport. Verify the actual integration point from the dependency's Javadoc/source rather than inventing getters like `exchange.getHttpHeaders()`.

With WebFlux or async processing, pass the immutable context as a parameter or use proper propagation; never read another request's identity from a ThreadLocal/singleton.

## 12. Additional Rules for Each MCP Capability

| Call | Policy to Check |
| --- | --- |
| `tools/list` | Advertise only tools the caller is permitted to know about if policy requires |
| `tools/call` read | Scope, input, and object permissions in the service |
| `tools/call` write | Write scope, business rules, confirmation/idempotency as needed |
| `resources/list` | Do not expose confidential catalogs of other tenants |
| `resources/read` | Check permission on the URI at read time |
| `resources/subscribe` | Check permission at subscription time and when emitting updates |
| `prompts/list` and `prompts/get` | Do not expose internal prompt content without authorization |
| Optional sampling/elicitation | Check capabilities, policy, data sent to the model, and user interaction |

MCP tools, resources, and prompts can all share a single HTTP endpoint. Operation-level authorization cannot be replaced by a plain `requestMatcher(HttpMethod.POST, "/mcp")`.

### 12.1. Do Not Send Tokens to the Wrong Place

`ChatClient` calls the model provider, while the MCP Client calls the MCP Server. MCP tokens **do not belong in model prompts**. Keep them in a protected credential/transport layer.

If MCP Server A needs to call backend B, do not blindly forward the token issued for A to B without valid delegation. Consider OAuth token exchange / on-behalf-of with the right audience and scopes; otherwise the server can become a "confused deputy" wielding overly broad permissions.

### 12.2. Client Shared Across Multiple Users

In a Spring Boot application, many HTTP requests may share one `ChatClient` bean and one MCP Client/transport. If all calls use a global admin token, the MCP Server only sees that service identity.

Distinguish two models:

- **Service identity:** the MCP Client runs under a least-privilege service account; end-user policies must be enforced additionally within the application along trust boundaries.
- **Delegated user identity:** each request carries the right user's credentials with valid audience/scopes; never mix tokens or sessions across requests.

Never use a mutable singleton `currentToken` or `currentTenant`. Test multiple concurrent users, especially when callbacks are created per request across Spring AI/MCP SDK versions with different client scopes.

## 13. Reverse Proxies, TLS, and Trusted Headers

Spring Security verifies requests entering the JVM, but the system has multiple network layers:

~~~text
MCP Client --HTTPS--> Gateway/Reverse proxy
                         |
                   HTTPS/mTLS or protected network
                         |
                    Spring Boot MCP Server
                         |
                    Domain service
~~~

Determine:

- Does TLS terminate at the gateway or at Spring Boot?
- Is the backend allowed to receive direct connections bypassing the gateway?
- Does the gateway authenticate on behalf of the backend or only forward `Authorization`?
- Which `Forwarded`, `X-Forwarded-*`, and `X-Authenticated-User` headers are trusted and from where?
- Must caller-supplied headers be stripped before the gateway rewrites them?
- Does the load balancer keep sessions/streams pinned to the right backend per transport?
- Are tokens/PII logged in access logs, traces, or debug logs?

A client-sent `X-Tenant-Id: tenant-b` header must never be treated as a verified tenant. If the gateway supplies trusted identity, lock down bypass paths and design an explicit trust mechanism.

### 13.1. Protecting Local Endpoints

When running an MCP Server only on a development machine:

- Bind to loopback `127.0.0.1` instead of `0.0.0.0` if public access is unneeded.
- Enforce Origin and Host checks per MCP HTTP policy.
- Avoid configuring `permitAll()` just because it is "running locally."
- Restrict tool access to the filesystem, shell, database, and internal network.
- Prevent malicious websites from using DNS rebinding to drive local endpoints.

### 13.2. Preventing Data Leakage Through Observability

Logs should record minimal metadata:

~~~text
traceId=xyz tool=get_order_status status=denied
latencyMs=15 subject=<masked> source=mcp-http
~~~

Never log bearer tokens, refresh tokens, cookies, raw JWTs, PII, full tool results, sensitive request bodies, or system prompts containing secrets. Audit gateway logs, Spring Security logs, SDK tracing, and model-request tracing.

## 14. Understanding HTTP Errors and MCP Errors

| Scenario | Handling Layer | Expected Behavior |
| --- | --- | --- |
| Missing token | Spring Security | `401 Unauthorized` |
| Token has wrong issuer/signature/audience/expiry | JWT decoder/resource server | `401` |
| Valid token lacking endpoint permissions | Spring Security | `403 Forbidden` |
| Valid token calling a disallowed tool | Handler/service | Reject per contract; leak no data |
| Invalid `orderId` | Tool validation | Clear input error |
| Order belongs to another tenant | Object-level authorization | Reject without revealing order existence |
| Server temporarily unavailable | HTTP transport/proxy | Transient error, conditional retry |
| Write tool committed but client timed out | Domain/transport | No blind retry; check idempotency/state |

When Spring Security blocks **before the MCP decoder**, the client receives HTTP 401/403 rather than necessarily a JSON-RPC error or `CallToolResult.isError`. When an error occurs **inside the tool**, error representation depends on the MCP SDK/application contract.

**Do not turn HTTP 401 into "server not ready"** and retry indefinitely. 401 usually requires fresh authentication; 403 usually indicates missing permissions; 404 may indicate a wrong endpoint. Retrying 401/403 does not grant new permissions.

### 14.1. Bearer Challenge and MCP OAuth Metadata

In MCP HTTP versions requiring OAuth, a `401` response may need to include `WWW-Authenticate` pointing to protected resource metadata per the specification rules. Spring Security Resource Server **does not automatically provide every MCP-specific discovery endpoint and challenge**.

When automated OAuth clients are needed:

1. Identify the supported MCP authorization version.
2. Configure a trusted identity provider/authorization server.
3. Define the protected resource URI, audience/resource indicator, and scopes.
4. Ensure bearer challenges/metadata endpoints conform to the active protocol.
5. Verify issued tokens match the right resource and lifetime.
6. Test a real client end-to-end from login/token acquisition through MCP connection.

Do not invent an out-of-spec OAuth discovery document just to "get past" initialization.

## 15. Endpoint Security Test Matrix

| Code | Scenario | Expected |
| --- | --- | --- |
| S1 | `POST /mcp` without bearer | HTTP 401 |
| S2 | Expired token | HTTP 401 |
| S3 | Wrong token issuer | HTTP 401 |
| S4 | Valid issuer but wrong audience | HTTP 401 |
| S5 | Valid token meeting endpoint policy | Reaches MCP decoder |
| S6 | Missing endpoint scope if required by chain | HTTP 403 |
| S7 | `GET /mcp` SSE without token | Does not open sensitive stream |
| S8 | `DELETE /mcp` without token | Cannot manipulate another user's session |
| S9 | Browser preflight from allowed origin | CORS policy applied properly |
| S10 | Disallowed Origin or spoofed Host | Rejected per Origin/Host policy |
| S11 | Client sends `isAdmin: true` in tool arguments | No privilege escalation |
| S12 | Tenant A tries to read B's order | Blocked without leaking data |
| S13 | Token with only `orders:read` calls write tool | Rejected at service layer |
| S14 | `resources/read` with unauthorized URI | Content not returned |
| S15 | Valid Session ID but expired token | Still blocked |
| S16 | Two users call concurrently via shared client | No token/tenant mixing |
| S17 | Forged `X-Authenticated-User` header through gateway | Does not become principal |
| S18 | SSE reconnect after token expiry | Re-authenticates, no unauthorized delivery |
| S19 | Debug/tracing enabled | No tokens or PII leaked |
| S20 | SDK upgrade / endpoint path change | Filter chain still covers all live routes |

### 15.1. Using curl to Test HTTP Boundaries

Without a token:

~~~bash
curl -i -X POST "https://mcp.example.test/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
~~~

**Expected: HTTP 401** when the endpoint requires a bearer token. This is an HTTP boundary test, not a complete legacy MCP session.

With a test token:

~~~bash
curl -i -X POST "https://mcp.example.test/mcp" \
  -H "Authorization: Bearer <TEST_ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
~~~

`<TEST_ACCESS_TOKEN>` is a placeholder; never put real secrets into terminal history, logs, or public files. After authentication, a standalone `tools/list` request may still require a handshake/session/protocol metadata depending on the MCP version. Therefore, an HTTP `400` or MCP-level error in the next step **does not by itself prove JWT authentication is broken**.

### 15.2. End-to-End Testing

1. Start the Spring AI MCP Server with the security chain and JWT decoder.
2. Confirm the MCP transport URLs/HTTP methods and rules covering every path.
3. Use a compatible MCP Client to complete handshake/discovery per protocol.
4. Call `tools/list`, `tools/call`, and `resources/read` with a permitted token.
5. Repeat with wrong issuer/audience tokens, missing permissions, and cross-tenant users.
6. Test SSE GET, session reuse/expiry, reconnect, and proxy headers.
7. Verify the domain service receives the verified principal for each request.
8. Test concurrency to catch mutable security contexts or shared tokens.
9. Inspect serialized model requests, traces, and logs to ensure credentials never leak to the model.
10. Re-run everything when upgrading Spring Security, Spring AI, or the MCP Java SDK.

**Also check database state**, not only HTTP status codes. Returning 403 does not prove the service did not execute an unauthorized query beforehand.

## 16. Lab: Multi-Tenant MCP Server with JWT

**Context:** Build a Spring Boot MCP Server at `/mcp`, exposing `get_order_status`, `create_return_request`, and `search_policy`; a `ChatClient` application uses an MCP Client to invoke tools on behalf of support staff.

**Requirements:**

1. Determine WebMVC vs. WebFlux transport, actual routes, SSE, and MCP protocol version.
2. Add Spring Security/OAuth2 Resource Server, configuring issuer and audience validation in the JWT decoder.
3. Build a security chain covering GET/POST/DELETE on the MCP endpoint, with a deny-all fallback or explicit rules for other routes.
4. If browsers connect directly, define CORS allowlists, Origin/Host policies, and CSRF matching the credential scheme.
5. Construct an immutable `VerifiedCaller` from the authenticated principal and pass the per-invocation instance to tools/services.
6. Expose only `orderId`, `reason`, and genuine business parameters in tool schemas; omit `role`, `isAdmin`, `tenantId`, or access tokens from model-supplied arguments.
7. In services, check `orders:read`/`returns:write` scopes and object-level tenant/ownership before querying/mutating.
8. Return reduced DTOs to `ChatClient`, excluding emails, tokens, and unnecessary internal notes.
9. Test S1–S20, including Origin checks, spoofed gateway headers, wrong audience, and concurrent multi-tenant calls.
10. For write tools, implement idempotency or transaction state checks so timeouts do not create duplicate records.
11. Audit tools, logs, sessions, and model payloads to ensure no credentials or sensitive data leak.
12. Document security decisions for a STDIO server case: host/process identity/trust and OS permissions, rather than relying on an HTTP filter chain.

**Completion criteria:** unauthenticated callers are blocked **before** MCP transport; tokens with another audience are rejected; all MCP paths have policies; tools/resources enforce independent business permissions; no cross-tenant data leakage occurs; OAuth client and server use the matching version; tests cover HTTP security, database state, and model requests.

## 17. Self-Check

**1. If Spring Security already requires `authenticated()` for `/mcp`, why are permission checks still needed in services?**  
Because `authenticated()` only confirms identity. The caller may lack the required scope or permission to view a specific order.

**2. A JWT has a valid signature, but `aud` is for another API. Should the MCP Server accept it?**  
No. Audience/resource must be verified per policy to prevent token confusion.

**3. Can `Mcp-Session-Id` be used instead of `Authorization: Bearer`?**  
No. Transport sessions do not by themselves prove identity or permissions.

**4. Should `isAdmin`, `role`, or an access token be placed in arguments for the LLM to populate?**  
No. Those values must come from verified authentication sources, never from the model.

**5. Does CORS prevent all HTTP clients from sending forged requests?**  
No. CORS is a browser policy; bearer authentication, Origin/Host policy, and network protections are still required.

**6. Why can CSRF be disabled specifically for a bearer-only MCP endpoint without disabling it across the whole app?**  
Because cookie/session routes carry different CSRF risks; configuration must match the actual credential mechanism.

**7. What problem can arise from protecting POST while leaving GET SSE unprotected?**  
The stream can leak notifications/metadata or allow unauthorized access. Every MCP route/method needs a policy.

**8. Does `ToolContext` always contain the authenticated HTTP principal on the MCP Server?**  
No. Spring AI's `ToolContext` and the MCP SDK's request context are distinct concepts; use a version-appropriate adapter.

**9. Are HTTP `401` and `CallToolResult.isError` the same kind of error?**  
No. HTTP 401 can occur before the MCP parser; tool errors occur after the request enters the handler.

**10. When a write tool creating a return request times out, can the client immediately retry?**  
Not unconditionally. The server may already have committed; idempotency and transaction state checks are required.

## Reference Documentation

- Spring Security Reference — OAuth2 Resource Server JWT: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- Spring Security Reference — HTTP Authorization: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security Reference — Reactive Resource Server: https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html
- Spring AI Reference — MCP Server Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Model Context Protocol Specification: https://modelcontextprotocol.io/specification/

Consult the MCP authorization specification and Spring Security/Spring AI APIs for **the exact version in use** before moving sample code to production. Sample configurations assume HTTP bearer/JWT; STDIO, cookie-based browser sessions, and other MCP protocol versions require separate decisions.

## Key Takeaways

**Spring Security is the HTTP endpoint authentication boundary; MCP handlers and domain services are the operation and data authorization boundary.** For an HTTP MCP Server, verify JWT issuer/audience/expiry, scope filter chains to the exact routes, protect GET/POST/SSE/DELETE when supported, and apply appropriate TLS, CORS/Origin, and CSRF settings. Never treat `Mcp-Session-Id`, capabilities, JSON-RPC `id`, or model-generated tool arguments as identity. Capture the principal cleanly **per invocation**, verify scopes and object permissions at the data source, and never place tokens in prompts or tool results. Consider an MCP connection secure only when **HTTP boundary tests, business logic tests, multi-tenant tests, and real model-flow tests all pass**.
