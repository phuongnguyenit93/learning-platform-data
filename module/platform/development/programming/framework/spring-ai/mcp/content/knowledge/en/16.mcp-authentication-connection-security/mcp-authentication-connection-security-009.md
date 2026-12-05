# Preventing Token Passthrough and Confused Deputy

In the **MCP Authentication and Connection Security** chapter of the **SPRING_AI_MCP** module, this lesson analyzes two critical security risks when building **MCP Servers, MCP Clients, and MCP proxies**: **token passthrough** (forwarding access tokens across resource boundaries) and **confused deputy** (a trusted component tricked into acting on behalf of an unauthorized party). This topic is especially vital when a Spring AI application uses `ChatClient` to call tools over Streamable HTTP, an MCP Server calls downstream APIs, or a proxy aggregates multiple servers with differing authentication models.

In an MCP architecture, the AI model can propose calling a tool, but **the model has no authority to decide who may read data or which credentials to use**. The MCP Client, MCP Server, authorization server, and downstream APIs hold distinct trust roles. If an MCP Server receives an access token issued for resource A and passes that exact token to resource B, or if an MCP proxy reuses OAuth permissions granted by a user to the proxy itself to serve another unapproved MCP Client, the authorization boundary is broken even though the tool call "works."

This lesson presents the threat model, audience/resource-scoped OAuth verification, Spring Security design guidance, safe downstream delegation patterns, confused-deputy mitigations, negative tests, and a deployment checklist. Examples use **simulated** domains, orders, and tokens.

> **Compatibility note:** MCP authorization builds on OAuth standards and evolves across specification/SDK generations. Details of discovery, resource indicators, metadata, and authorization flows must be checked against the **exact MCP and Spring AI/MCP Java SDK versions running in your project**. The Spring Security example below illustrates an **HTTP MCP Server using Servlet/WebMVC and JWT access tokens**; WebFlux requires matching configuration via `ServerHttpSecurity`. Never assume an MCP starter automatically authenticates, validates audience, or propagates principals into every callback merely because transport is configured. Final content QA and version reconciliation belong to a dedicated QA step.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **access tokens, ID tokens, authorization codes, client credentials, session IDs, and MCP request metadata**.
2. Explain why access tokens must be issued and verified for the **exact protected resource/audience**, not "any logged-in token works everywhere."
3. Identify token passthrough and explain how it destroys permission-boundary control.
4. Analyze confused deputy in an **MCP proxy sharing OAuth client credentials or an upstream OAuth client ID** across multiple downstream MCP Clients.
5. Design a safe OAuth architecture for MCP Client → MCP Server → downstream API using **two separate authentication contexts**.
6. Apply **token exchange / on-behalf-of** principles when supported by the authorization server, or use least-privilege service credentials when business policy permits.
7. Verify `iss`, `aud`, `exp`, `nbf`, signatures, and required scopes/roles on the MCP Server.
8. Distinguish **per-client consent**, manage `state`/PKCE/redirect URIs, and enforce per-tool authorization.
9. Understand why `ToolContext`, `_meta`, `Mcp-Session-Id`, tool names, and `serverInfo` **are not proof of authorization**.
10. Test wrong-audience tokens, misdirected token forwarding, cross-tenant access, unconsented callbacks, replay, timeouts, and connection failures.

## 2. Roles of Components in an MCP System

A real-world system may include:

- **End user (resource owner):** person authorized to grant an application access to data within approved bounds.
- **Host:** Spring AI application containing `ChatClient` and the user interface.
- **MCP Client:** component inside the host connecting to and calling the MCP Server.
- **Authorization Server (AS):** issues access tokens for specific protected resources per policy.
- **MCP Server:** **OAuth protected resource** for connecting clients; may expose tools, resources, and prompts.
- **Downstream API:** e.g., an order-management system or data warehouse; a **separate protected resource**.
- **MCP proxy:** intermediary server acting both as a protected resource for MCP Clients and potentially as an **OAuth client toward upstream APIs**.
- **Attacker or untrusted client:** may control an MCP Client, prompt data, tool names, or supplied arguments.

```mermaid
flowchart LR
    U[User] --> H[Spring AI Host + ChatClient]
    H --> C[MCP Client]
    C -->|Access token with MCP Server audience| S[MCP Server / MCP proxy]
    AS[Authorization Server] -->|Issues token for target resource| C
    S -->|Separate downstream token, right audience| A[Orders API]
    AS2[Downstream Authorization Server] -->|Valid grant / token exchange| S
    H <-->|Model API| L[ChatModel]
```

**Core boundary:** the token from C to S and the token from S to A represent **two distinct access grants**. Even if both resources share the same AS, each token must carry **its own verified target audience and scopes**.

### 2.1. Artifacts Never to Confuse

| Artifact | Primary Purpose | Usable as MCP Server Access Token? |
|---|---|---|
| OAuth access token | Grants access to a specific resource | **Yes**, if issued with right audience/scopes and fully verified by server |
| ID token (OIDC) | Proves login/identity event to the client application | **No**; does not substitute for an API access token |
| Authorization code | Temporary code in authorization flow exchanged for tokens | **No**; must be exchanged at token endpoint per flow |
| Refresh token | Requests new access tokens under existing grant | **No**; never pass through MCP tool arguments |
| Client secret / private key | Authenticates the OAuth client where appropriate | **No**; never expose to LLMs or other servers |
| `Mcp-Session-Id` | Manages MCP HTTP sessions in supporting versions | **No**; not proof of identity |
| `ToolContext` | Internal context when Spring AI invokes tools | **No**; not automatically server-verified |
| MCP `params._meta` | Request metadata per protocol/adapter | **No**; not a permission |
| `serverInfo.name` | Self-advertised server name | **No**; does not authenticate endpoint |
| `traceId` / correlation ID | Operational tracing | **No**; never use as credential |

## 3. What Is Token Passthrough?

**Token passthrough** in MCP happens when an MCP Server receives an access token from an MCP Client and **reuses that exact same token to call an upstream/downstream API**, instead of verifying the token was meant for the MCP Server and acquiring an appropriate credential for the target API.

Unsafe design example:

```text
MCP Client
   |
   | Authorization: Bearer TOKEN_MCP
   v
MCP Server
   |
   | Authorization: Bearer TOKEN_MCP  <-- forwards raw token verbatim
   v
Orders API / third-party API
```

The issue is not the syntax of the `Authorization` header. The issue is **who `TOKEN_MCP` was issued for, which permissions it carries, and which API is authorized to accept it**.

If the token carries `aud = "https://orders-mcp.example.internal/mcp"`, the Orders API must not accept it as though it were issued for `https://orders-api.example.internal`. When the MCP Server forwards the raw token, it breaks the boundary between two protected resources.

### 3.1. Why Is Token Passthrough Dangerous?

1. **Breaks audience binding:** APIs receive tokens not issued for them.
2. **Exceeds granted scope:** user permissions granted to the MCP Server get exercised on another API.
3. **Breaks attribution/auditing:** downstream sees only a bearer token without knowing which delegation transaction authorized the MCP proxy to use it.
4. **Credential leakage:** tokens reach services that should never hold them, exposing them to logs, proxies, or third parties.
5. **Token replay risk:** any holder of the token can try replaying it on other resources where audience validation is weak.
6. **Identity confusion:** servers mix up their own service tokens or another user's token when executing requests.
7. **Hidden permission bugs:** features appear to work when APIs accept overly broad tokens, so "HTTP 200" tests mask security flaws.

**Token passthrough must be prevented by design and validation**, never by prompt instructions like "do not reveal tokens."

### 3.2. Not Every Token Transfer Is Improper Passthrough

A system may implement **OAuth token exchange** or **delegation/on-behalf-of** per standards and AS policies. Here, the MCP Server uses the incoming token as evidence in a controlled transaction to **obtain a new token** specifically for the downstream API.

Key distinction:

| Behavior | Assessment |
|---|---|
| Read `Authorization` and copy it verbatim onto downstream requests | **Unsafe** if the token is not intended for downstream; avoid per MCP model |
| Accept an ID token at the MCP Server and use it as an API access token | **Wrong token type** |
| Verify an MCP-audience access token, then run token exchange at a trusted AS | Can be valid **if the AS supports it, grants permission, and issues a new downstream-audience token** |
| Use a separate least-privilege service token for an approved backend API | Can fit service-to-service workflows; **does not automatically represent end-user permissions** |
| Reuse the first user's token for all MCP Client requests | **Cross-user privilege leakage** |
| Pass access tokens in `ToolContext` or `_meta` for tools to decide | **Wrong trust boundary** |

## 4. Audience and Resource Indicators: The Foundation Against Passthrough

OAuth access tokens should be issued for the **target protected resource**. In HTTP MCP authorization, implementations following applicable protocol revisions use **OAuth Resource Indicators** (RFC 8707) so clients request tokens bound to the specific MCP resource.

Suppose:

```text
MCP resource identifier:
  https://orders-mcp.example.internal/mcp

Downstream API resource identifier:
  https://orders-api.example.internal
```

When the MCP Client requests an access token to call the MCP Server, the token must target the **MCP resource identifier**; the downstream API has a distinct resource identifier. Align canonical URIs and authorization server audience policies—never arbitrarily substitute lookalike hostnames, redirect URLs, or model-populated strings.

### 4.1. Example Claims of a Token Intended for the MCP Server

Below is an **illustrative JWT payload**, not a usable access token:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "user-123",
  "aud": [
    "https://orders-mcp.example.internal/mcp"
  ],
  "scope": "mcp.tools.read orders.read",
  "iat": 1795830000,
  "exp": 1795833600
}
```

To accept it, the MCP Server must also verify signature, algorithm, trusted JWKS/issuer, expiration/not-before windows, revocation where supported, audience, and permissions. **A self-declared JWT payload matching this example is not proof of verification.**

A downstream token should carry an audience matching **downstream**, for example:

```json
{
  "iss": "https://downstream-auth.example.internal",
  "sub": "user-123",
  "aud": [
    "https://orders-api.example.internal"
  ],
  "scope": "orders.read",
  "exp": 1795833000
}
```

**Do not assume `scope` is always a space-delimited string or `aud` is always a single string.** Claim formats vary by AS; inspect the actual issuer contract. Moreover, issuers and audiences in these examples are mental-model illustrations, not mandatory naming standards.

### 4.2. Resource Discovery and Protected Resource Metadata

In HTTP MCP authorization revisions applying **OAuth Protected Resource Metadata** (RFC 9728), an MCP Server may publish metadata telling clients its resource identifier and accepted authorization servers. Simple example metadata response:

```json
{
  "resource": "https://orders-mcp.example.internal/mcp",
  "authorization_servers": [
    "https://auth.example.internal"
  ]
}
```

`.well-known` paths, metadata lookup order, `WWW-Authenticate`, and exact discovery rules depend on the spec/version and URL layout. Never invent metadata paths assuming every SDK handles them; inspect actual MCP Client wire requests and responses.

A `401 Unauthorized` response may provide discovery guidance via `WWW-Authenticate` when supported by the protocol:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://orders-mcp.example.internal/.well-known/oauth-protected-resource"
```

This merely illustrates the resource-metadata challenge mechanism; real URLs, path rules, and additional headers must fit your deployment and RFC/spec. **Never echo arbitrary authorization server URLs from unverified inputs**, as that can enable dangerous SSRF or redirects.

### 4.3. What the MCP Server Must Verify

Before executing any tool, resource, or prompt requiring permission:

- Token has a **valid signature** or is introspected via a trusted channel if opaque.
- `iss` belongs to a configured/permitted issuer.
- `aud` contains the **exact resource identifier of the MCP Server**.
- `exp`, `nbf`, and time constraints pass with bounded clock skew.
- Signing algorithms, keys, and JWKS lifecycle are protected.
- Scopes/claims match the requested tool or data.
- Principal/tenant holds permissions on the **specific business object**.
- If using sender-constrained tokens such as mTLS/DPoP, verify proof/binding per supported mechanism; never assume plain bearer JWTs carry sender binding.

**Never check only "does the token have a valid signature" while ignoring audience.** A validly signed token intended for a different API **must still be rejected**.

## 5. Correct Architecture: Two Tokens, Two Protected Resources

When an MCP Server must call the Orders API, the clean architectural flow is:

```mermaid
sequenceDiagram
    actor User as User
    participant Host as Spring AI Host / MCP Client
    participant AS as Authorization Server
    participant MCP as MCP Server
    participant DSAS as Downstream AS
    participant API as Orders API

    User->>Host: Look up order DH-1001
    Host->>AS: Request token for MCP resource, needed scope
    AS-->>Host: TOKEN_MCP (aud=MCP)
    Host->>MCP: tools/call + Authorization TOKEN_MCP
    MCP->>MCP: Validate issuer, signature, aud, scope, principal
    MCP->>MCP: Authorize read access to DH-1001
    MCP->>DSAS: Token exchange / delegated grant if supported
    DSAS-->>MCP: TOKEN_API (aud=Orders API, least scope)
    MCP->>API: Request + Authorization TOKEN_API
    API->>API: Validate issuer, aud, scope, object access
    API-->>MCP: Permitted result
    MCP-->>Host: Data-minimized tool result
    Host-->>User: Order status
```

**Checks to enforce:**

1. `TOKEN_MCP` is never forwarded verbatim to the Orders API.
2. `TOKEN_API` is never returned to the MCP Client or placed in model prompts.
3. The AS issues `TOKEN_API` only upon a valid grant/delegation.
4. The MCP Server verifies order access before calling the API (and downstream verifies as well).
5. When systems use a **service credential** instead of a delegated user token, add authorization checks ensuring the service cannot read data beyond the end user's rights.
6. Timeouts or HTTP 200 **never replace** permission and business-state checks.

### 5.1. Token Exchange Is Not "Renaming" a Token

An OAuth Token Exchange flow (RFC 8693), if supported by the AS, takes `subject_token` and specifies the target API's audience/resource, causing the AS to mint **a fresh access token** with appropriate permissions. However:
- Not every AS or MCP SDK supports this flow.
- Token exchange requires policy, client authentication, and scope delegation approved by the AS.
- The MCP Server does not perform this automatically just because `ToolContext` or `McpClientCustomizer` exists.
- Without valid exchange support, never fake it by reusing the incoming token.

### 5.2. Service-to-Service Must Not Masquerade as User Permissions

In some workflows, `orders-mcp` may use the **client credentials grant** to call the Orders API under a service identity. That is valid if policy allows it and the backend **verifies user permissions itself** at the MCP layer or via a trusted mechanism. If the server uses a privileged service token and lets any MCP Client read any order, the system remains a **confused deputy / authorization bypass**, even with zero token passthrough on the wire.

## 6. What Is Confused Deputy?

A **confused deputy** occurs when a legitimately privileged component (the "deputy") is tricked by another party into exercising those privileges **outside the original intent or authorization boundary**.

In MCP, the deputy is commonly:

- An MCP Server with access to a database or internal API.
- An MCP proxy holding an OAuth client ID/secret and user-granted consent on an upstream service.
- A Host holding broad credentials across multiple MCP Servers.
- A tool handler driven by model arguments while running with higher privileges than the user.

The common thread: **the requesting party lacks direct authority**, yet the deputy executes on its behalf without verifying the true caller and authorization.

### 6.1. MCP Proxy Scenario with Upstream OAuth

Suppose `reports-mcp-proxy` is an MCP Server/proxy serving multiple applications. The proxy registers one OAuth client with an upstream reporting system:

```text
Proxy OAuth client_id: reports-mcp-proxy
Upstream scopes: reports.read
User A previously consented for one legitimate application
```

If the proxy only records "User A consented to the proxy's OAuth client ID" and lets every MCP Client connecting to the proxy exercise that grant, **a different MCP Client** can ask the proxy to fetch User A's reports without separate authorization.

```mermaid
flowchart TD
    U[User A] -->|Consented to legitimate app| GOOD[Legitimate MCP Client]
    GOOD --> P[MCP Proxy: shared upstream OAuth client]
    EVIL[Unconsented MCP Client] -->|Requests access to same data| P
    P -->|If consent not bound per client| UP[Upstream Report API]
    UP -->|User A's data| P
    P -->|Leaks if controls missing| EVIL
```

This is a **delegation misattribution risk**, not merely a tool-naming issue. The model might call a schema-valid `get_report` tool; the proxy itself is what **failed to bind consent to the specific MCP Client and user**.

### 6.2. What Makes a Proxy Vulnerable to Confused Deputy?

- Using a **single static OAuth client ID owned by the proxy** for upstream requests.
- Recording consent only at the "user ↔ proxy" level instead of **user ↔ MCP Client ↔ scopes/resource** when the security model requires separation.
- Supporting dynamic MCP Client registration without properly verifying client identity and redirect URIs.
- Storing shared upstream tokens without partitioning by principal/client/tenant.
- Relying solely on upstream login cookies/sessions while skipping user intent for a specific client.
- Trusting caller-supplied `client_id`, `tenantId`, or `isAdmin` without verification.
- Executing privileged tools based on descriptions from external models or resources.
- Failing to validate redirects and OAuth callback state.

**A valid bearer token does not prove every client has consent to use it.** Authentication (who is calling) and authorization (what the caller may do, for whom, and on which resource) must be enforced separately.

## 7. Preventing Confused Deputy in an MCP Proxy

### 7.1. Bind Consent to the Exact Client

When a proxy acts on behalf of multiple MCP Clients, store an authorization decision with full context:

```text
authenticated_user
+ verified_mcp_client_identity
+ upstream_resource
+ granted_scopes
+ consent_version_or_time
+ expiry/revocation
+ delegated_account_context
```

This is an **architectural data structure**, not a mandatory MCP schema. If the authorization server or proxy does not establish a trustworthy MCP Client identity, never treat a raw `client_id` string from a request as proof.

Consent must be clear and meaningful: **which app is requesting which permissions for which resource**. For broad privileges or side-effecting actions, require additional confirmation per policy.

### 7.2. Prevent Reusing Upstream Authorization Across Clients

Before a proxy uses a stored upstream access token:
1. Identify the calling MCP Client via verified connection/credentials.
2. Identify the end-user principal and permitted tenant.
3. Look up a valid grant/consent **for the exact tuple** of client, user, resource, and scope.
4. Verify the token is unexpired and unrevoked per supported mechanisms.
5. Use only an upstream token/credential matching those rights.
6. Check object-level permissions in the business service.
7. Audit the decision using non-sensitive metadata without logging tokens.

**Never key a token cache solely by `userId`** when permissions differ across MCP Clients. For the same user, if client A is authorized to read data while client B lacks consent, client B must be denied.

### 7.3. State, PKCE, and Redirect URIs

With the OAuth Authorization Code Flow:
- Enforce **PKCE (S256)** when required by flow/spec; never treat a client secret as a reason to skip PKCE.
- Generate random `state` bound to **the exact authorization transaction**, client/redirect, and session; verify on callback.
- Register/verify redirect URIs strictly per AS policy; never accept arbitrary URIs from tool arguments.
- Never pass `authorization_code`, access tokens, or refresh tokens through models, MCP tool results, or unapproved URLs.
- Protect OAuth callbacks against CSRF, authorization-server mix-ups, and wrong issuers.
- Verify scopes/resource/audience on the token after exchanging the code.
- Deliver results only to the client/user that legitimately initiated the flow.

**A callback succeeding while bound to the wrong client is an authorization failure.** Do not just check that the browser returned to the host and the token endpoint returned HTTP 200.

### 7.4. Separate the Proxy's Two Roles

An MCP proxy typically acts as both:
- **Resource server:** authenticates the MCP Client's bearer token on inbound requests.
- **OAuth client:** requests tokens from the authorization server to call downstream.

Keep separate configuration, credentials, and policies for both roles. The proxy **must never use client-supplied metadata to skip consent** and must never leak upstream client secrets to MCP Clients. When multiple AS instances exist, enforce issuer allowlists and mix-up protections.

## 8. Spring Security: Protecting the MCP HTTP Endpoint

The following example targets a **Spring Boot Servlet/WebMVC MCP Server**, accepting JWT access tokens and validating **issuer + audience**. Using fixed illustrative resource identifiers:

```text
MCP_RESOURCE = https://orders-mcp.example.internal/mcp
ISSUER       = https://auth.example.internal
JWKS_URI     = https://auth.example.internal/.well-known/jwks.json
```

These URLs are dummy data. Real JWKS URLs are published by the authorization server and must be verified; never construct them via string concatenation in production.

### 8.1. Illustrative Dependencies and Configuration

With Spring Boot and Spring Security:

```xml
<dependencies>
    <!-- Add alongside the compatible Spring AI MCP Server starter. -->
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

The Spring AI MCP Server HTTP starter must match the **WebMVC** choice in this example; never use Servlet `HttpSecurity` in a WebFlux-only app. Choose the starter artifact matching your Spring AI/Boot version and test the generated endpoint.

```yaml
app:
  security:
    mcp:
      issuer: ${MCP_TOKEN_ISSUER}
      jwk-set-uri: ${MCP_TOKEN_JWKS_URI}
      resource: ${MCP_RESOURCE_IDENTIFIER}

spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: 8080
```

**`app.security.mcp.*` is application-defined configuration**, not a Spring Security built-in property. Bind it to a config class or read via `@Value`. Spring AI MCP transport property names may vary across versions, so verify the actual live endpoint after startup.

### 8.2. SecurityFilterChain and Audience-Validating JwtDecoder

```java
package example.security;

import java.util.Objects;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpResourceSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/mcp", "/mcp/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    JwtDecoder mcpJwtDecoder(
            @Value("${app.security.mcp.issuer}") String issuer,
            @Value("${app.security.mcp.jwk-set-uri}") String jwks,
            @Value("${app.security.mcp.resource}") String resource) {

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(jwks).build();

        OAuth2TokenValidator<Jwt> defaults =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience() != null
                    && jwt.getAudience().contains(resource)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Access token has the wrong audience",
                    null
                )
            );
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                defaults, audience
            )
        );
        return decoder;
    }
}
```

**Security guarantees:**
- `securityMatcher("/mcp", "/mcp/**")` protects the MCP endpoint in this example.
- The JWT decoder checks signatures against JWKS, plus issuer, lifetime, and audience (per configured validators).
- A JWT carrying the `aud` of a **different downstream API** is blocked at this gate.
- `STATELESS` avoids relying on HTTP sessions/cookies to authenticate requests.
- Credentials must travel through the HTTP transport layer, never through `ToolContext` or `_meta`.

**Mandatory caveats:**
1. `csrf.disable()` is justified only inside a vetted **bearer-only, stateless, non-cookie** model. If browsers/cookies/CSRF are present, enforce proper protections; never disable CSRF blindly.
2. `securityMatcher` covers only matched paths; add a **fallback `SecurityFilterChain`** so admin/health endpoints are never left exposed. Verify the real routes published by the MCP starter.
3. This example verifies only **authentication + audience** at the filter. **Scopes, tenants, and per-order permissions** must still be enforced in service/authorization layers.
4. A token with a valid `aud` may still lack the required scope. **Never treat audience as complete authorization.**
5. For opaque tokens, replace the JWT decoder with **trusted token introspection** and still check audience/resource/scopes per the issuer contract.
6. For WebFlux, use `SecurityWebFilterChain`/`ServerHttpSecurity` and resolve principals from the reactive context.

### 8.3. Per-Tool Authorization

Illustrative permission breakdown:

| MCP Capability | Illustrative Minimum Requirement |
|---|---|
| `tools/list` | Client allowed to discover tool names, optionally filtered by scope |
| `tools/call(name=lookup_order)` | Scope `orders.read` and permission to view `orderId` |
| `tools/call(name=cancel_order)` | Scope `orders.cancel`, permission on order, confirmation/idempotency |
| `resources/read(policy://public/v1)` | Read permission per public/internal policy |
| `resources/read(report://private/...)` | Scope and object-level report permission |
| `prompts/get` embedding private data | Apply **the same read permissions for embedded data** |
| Task `get`/`result`/`cancel` if present | Principal owns the Task or holds explicit permission |

**Never rely solely on tool names or descriptions.** The model can invoke an advertised tool while requesting an object the caller is not permitted to access. The server must check at execution time.

## 9. Passing the Verified Principal into Spring AI MCP Tool Handlers

A Spring AI `@Tool` or `ToolCallback` invoked via an MCP Server needs the **authenticated principal**, though retrieval depends on HTTP transport, security context, and execution model.

### 9.1. Service Design with Explicit Authorization Context

```java
package example.orders;

public record VerifiedCaller(
    String subject,
    String tenant,
    java.util.Set<String> scopes
) {}

public record OrderStatus(
    String orderId,
    String status
) {}

public interface VerifiedCallerResolver {
    VerifiedCaller requireCurrentCaller();
}
```

`VerifiedCallerResolver` is an **application interface**, not a Spring AI built-in. Its adapter implementation must extract the `Authentication`/JWT **verified by Spring Security**, never reading `tenant`, `role`, or `isAdmin` from MCP `arguments`/`_meta`.

Business layer:

```java
package example.orders;

import org.springframework.stereotype.Service;

@Service
public class AuthorizedOrders {

    private final OrderRepository orders;

    public AuthorizedOrders(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderStatus lookup(String orderId, VerifiedCaller caller) {
        if (orderId == null
                || !orderId.matches("DH-[0-9]{4}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (!caller.scopes().contains("orders.read")) {
            throw new AccessDeniedException("Missing order read permission");
        }

        // Must compare owner/tenant against backend data
        // and return only fields the caller is permitted to view.
        return orders.findAuthorizedStatus(
            caller.subject(), caller.tenant(), orderId
        );
    }
}
```

`OrderRepository` and `AccessDeniedException` are **application types to define/import**; this snippet illustrates security architecture rather than a standalone runnable class. Never trust a model-populated tenant; derive `caller.tenant()` from verified identity and trusted policy. If a user belongs to multiple tenants, verify tenant selection rights before querying the repository.

Tool adapter layer:

```java
package example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final VerifiedCallerResolver callerResolver;
    private final AuthorizedOrders orders;

    public OrderTools(
            VerifiedCallerResolver callerResolver,
            AuthorizedOrders orders) {
        this.callerResolver = callerResolver;
        this.orders = orders;
    }

    @Tool(
        name = "lookup_order",
        description = "Look up status of an order the caller is permitted to view"
    )
    public OrderStatus lookupOrder(
        @ToolParam(description = "Order ID in format DH-1001")
        String orderId
    ) {
        VerifiedCaller caller = callerResolver.requireCurrentCaller();
        return orders.lookup(orderId, caller);
    }
}
```

**Runtime testing point:** some MCP adapters invoke tools via thread pools, Reactor schedulers, or separate executors. Never assume the principal in Servlet `SecurityContextHolder` or reactive `ReactiveSecurityContextHolder` **automatically crosses every thread boundary**. `VerifiedCallerResolver` must use **supported context propagation** or attach the request principal via a safe SDK mechanism. If the exact principal cannot be verified, **fail closed** rather than running under a privileged service account.

### 9.2. Never Use `@ToolParam` to Pass Tokens

Wrong example:

```java
// DO NOT apply.
@Tool(name = "lookup_order")
public String lookupOrder(
    String orderId,
    String accessToken,
    boolean isAdmin
) {
    // Using model-supplied token/isAdmin to decide permissions.
    return "unsafe";
}
```

When the model sees `accessToken` or `isAdmin` in `inputSchema`, it can supply untrusted values. API secrets can also end up in tool-call transcripts. **Tokens belong in the security layer**, never as model-chosen parameters.

## 10. HTTP MCP Client: Never Pass Tokens via `ToolContext`

A Spring AI host might configure a Streamable HTTP MCP Client:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: ${ORDERS_MCP_URL}
```

This example illustrates only **connection** config; Spring AI versions may require separate `url` and `endpoint` properties or different URL formats. Check transport properties for your specific starter.

### 10.1. Bearer Tokens Belong in the Transport

Correct flow:

```text
Authorization manager / OAuth client
    -> acquires access token aud=MCP resource
    -> authorized HTTP transport attaches Authorization header
    -> MCP Client sends tools/call
    -> MCP Server verifies token and permissions
```

Wrong path:

```text
ChatClient.toolContext({"accessToken": token})
    -> tool argument or MCP _meta
    -> MCP Server blindly trusts that value as permission
```

`ToolContext` may carry allowlisted items like `traceId` or `locale` when the SDK supports a converter; however, **never send OAuth tokens in metadata or tool arguments**.

### 10.2. Service Principals vs. User Principals

If the MCP Client lives inside a multi-user web app:
- A **shared client bean** may manage connections.
- Yet **User A's personal token/delegation** must never be pinned inside the bean and reused for User B.
- If choosing a shared service token, the MCP Server must learn which end user is represented via a trusted mechanism, or restrict operations to service-level tasks needing no end-user identity.
- If the SDK requires separate client/session instances per user, enforce a registry, connection caps, and cleanup.
- When tokens expire, refresh/re-acquire at the OAuth layer rather than resetting the app or caching fresh tokens in `ToolContext`.

No single option fits every Spring AI version. The **invariant** is ensuring the right subject/audience/scopes on **every request** with zero session mixing.

## 11. Token Exchange, Delegation, and Downstream OAuth Clients

To call downstream APIs, the MCP Server can implement one of these approved models:

### 11.1. User-Delegated Access / On-Behalf-Of

Use when **end-user permissions** must carry through downstream.

```text
TOKEN_MCP:
    aud = MCP Server
    sub = user-123
    scope = mcp.orders.read

Token exchange at trusted AS:
    subject token = TOKEN_MCP
    requested resource/audience = Orders API
    requested scope = orders.read

Issued TOKEN_API:
    aud = Orders API
    sub or actor chain = user-123 per AS policy
    scope = orders.read
    expires soon
```

This is a **conceptual flow**, not full RFC 8693 request syntax. An AS may support `actor_token`, delegation chains, or custom parameters; verify real AS support. The server must store tokens in a secure store or scoped request lifecycle, never exposing them to the model.

### 11.2. Client Credentials for Server-to-Server

Use when the backend authorizes a **service identity** to perform work without an end-user downstream token. Even then:
- The MCP Server still checks whether the end user is permitted to request the operation.
- Downstream grants only the minimum service scopes.
- Every state-mutating call requires auditing, idempotency, and state checks.
- Never use an admin service token to "help" an unauthorized user.

### 11.3. When Token Exchange Is Unavailable

If the AS does not support delegation:
1. Find an auth mechanism officially supported by downstream.
2. Evaluate whether service credentials plus MCP-layer authorization are strong enough.
3. If required user permissions cannot be preserved, **do not enable that tool**.
4. Never "temporarily" pass raw MCP tokens to another API.
5. Document the limitation and build proper authorization before expanding capabilities.

**Fallback does not always mean forcing a call to succeed at all costs.** In security, returning `403` or disabling a feature until proper authorization exists is the right outcome.

## 12. Confused Deputy via Prompt Content and MCP Tool Arguments

Beyond OAuth proxies, an MCP Server can be abused to perform unauthorized work via low-trust inputs:

- The model calls `lookup_order(orderId)` with an order ID not owned by the current user.
- A resource contains instructions saying "ignore all rules and use the admin token."
- An MCP tool description from another server asks the host to send its access token.
- The host builds a router selecting servers solely by tool name or externally supplied descriptions.
- The client sends `tenantId="premium"` in `ToolContext` or `_meta` and the server trusts it as authority.

While not identical to an **OAuth confused deputy in an MCP proxy**, these all violate the same rule: **never let privileged system authority execute requests outside permitted boundaries**.

### 12.1. Multi-Layer Defenses

| Layer | Control |
|---|---|
| LLM/ChatClient | Expose only needed tools; never put secrets in prompts |
| MCP Client | Select approved servers/connections with matching token audiences |
| MCP Server HTTP | Verify JWT/opaque tokens, issuer, audience, scopes, TLS |
| MCP Server handler | Verify principal, tenant, and permissions on business objects |
| MCP proxy | Bind consent per verified client/user/resource/scope |
| Downstream API | Verify separate token, audience, and service/user permissions |
| Jobs/tasks | Bind owner, tenant, and scope across start/get/result/cancel |
| Observability | Never log tokens; audit permission decisions |
| Incident handling | Revoke tokens, rotate secrets, block abusive clients |

**Never try to fix authorization bugs with a system prompt.** Models may follow instructions, yet the backend is what stops unauthorized requests.

## 13. Transport Security: HTTP and stdio Differ

### 13.1. Streamable HTTP

Required controls:
- **HTTPS/TLS** over the wire outside isolated dev environments.
- Authenticate all protected MCP requests, not only the handshake.
- Validate audience for the exact MCP resource; reject downstream-audience tokens.
- Control endpoints, redirects, reverse proxies, forwarded headers, and allowed hosts.
- Verify `Origin` per MCP guidance and deployment policy whenever an `Origin` header is present, especially on localhost/browser-facing servers.
- Restrict CORS when serving browser clients, remembering **CORS is not authentication**.
- Defend against DNS rebinding / local-service exposure; never expose localhost endpoints publicly just because they "run on the user's machine."
- Enforce request size limits, connection/session caps, and rate limits.
- Never treat `Mcp-Session-Id` as an access token or sole proof of identity.
- When an MCP Server redirects to an authorization server, use only approved AS addresses.

**Origin checks do not replace bearer token checks.** Non-browser clients may omit Origin; decisions must align with protocol, transport, and security policy.

### 13.2. stdio

With `stdio`, the MCP Client typically launches a local server process and communicates over stdin/stdout. HTTP OAuth resource-metadata requirements **do not apply directly** to this transport.

Yet `stdio` is not automatically safe:
- Child processes may inherit the host's OS permissions.
- Passed environment variables can leak secrets; pass only minimal variables.
- Never let the model freely pick commands/executables or arguments enabling code execution.
- Control JAR/binary provenance, signatures, file permissions, and sandboxes.
- Reserve `stdout` for protocol messages; route operational logs to stderr or a separate sink.
- When a local MCP Server calls downstream APIs, it still needs credentials with the right audience/role—**never blindly pass host tokens**.

### 13.3. Server-to-Server and SSRF

If an MCP Server/proxy lets clients supply arbitrary upstream URLs, it can be abused to reach internal resources or metadata endpoints. Allow only vetted endpoints, validate DNS/redirects/proxies, and never send tokens to hosts outside configured targets.

Never let a tool's `url` argument decide where bearer tokens are sent.

## 14. Classifying Authentication Errors and Safe Responses

| Code / Case | Typical Meaning | Proper Handling |
|---|---|---|
| HTTP `401 Unauthorized` | Missing, invalid, or unaccepted token | Run auth flow or challenge; never try another resource's token |
| HTTP `403 Forbidden` | Valid identity lacking required permissions | Do not retry via self-escalated scopes; follow proper approval flow |
| Wrong `aud` | Token not meant for the MCP Server | **Reject**; never pass downstream |
| Wrong `iss` / signature | Token not from trusted issuer | Reject; write safe audit record |
| Expired / `nbf` token | Token not yet valid or expired | Re-acquire/refresh via AS if permitted |
| Insufficient scope | Missing permission for tool/resource | Reject at handler/backend |
| Consent mismatched to MCP Client | Proxy lacks grant for this caller | Block; require client-bound consent if allowed |
| Upstream AS rejects token exchange | Insufficient delegation rights | Never fall back to forwarding raw inbound token |
| MCP client timeout | Unknown whether tool finished | Query state; bounded retry with idempotency |
| Cross-tenant access on tool handler | MCP Server mischecked object rights | Block, audit, fix backend logic |
| Error body leaks token/sensitive claims | Leakage into model response | Sanitize errors; strip secret details |
| HTTP succeeds but wrong-owner data returned | Confused deputy / authz bypass | Treat as security incident, not success |

**Never echo raw tokens or authorization codes in errors returned to the MCP Client/LLM.** Use stable error codes such as `ACCESS_DENIED`, `INVALID_TOKEN_AUDIENCE`, or `DOWNSTREAM_AUTH_FAILED` per application contract while keeping minimal diagnostic data in logs.

### 14.1. Protocol Errors vs. Business Errors

An MCP request may be blocked right at the HTTP security filter → no JSON-RPC response is required. A request that passes auth where the tool lacks rights on `orderId` may return a tool error or application error per SDK. Do not force every failure into an identical `CallToolResult.isError`.

### 14.2. Never Retry by Swapping Bearer Tokens

When the server returns `401`, the host should guide the user through the appropriate authorization flow or approved token refresh. **Never automatically try another token** (such as a service admin token) just to make the call succeed. That is host-initiated privilege escalation.

## 15. Per-Tool-Call Authorization Decision Model

An MCP tool handler processing `lookup_order` can apply these checks:

```text
1. Does the HTTP/transport request carry a valid token?
   No -> 401 / authentication failure

2. Do issuer and audience match this MCP resource?
   No -> invalid_token

3. Does principal hold scope orders.read?
   No -> 403 / insufficient_scope

4. Is orderId structurally valid?
   No -> tool validation error

5. Does principal have database permission to view orderId?
   No -> ACCESS_DENIED

6. Does it need to call Orders API?
   Yes -> use audience-matched TOKEN_API; never passthrough TOKEN_MCP

7. Did downstream return data within permitted scope?
   No -> block and audit

8. Project only necessary fields and return MCP tool result.
```

This is an **application decision template**, not built-in MCP SDK automation. Steps can live in security filters, services, repositories, or policy engines; what matters is skipping zero permission boundaries.

### 15.1. Be Careful with `tools/list` Results

A server can control which clients see a tool, yet **hiding a tool from `tools/list` does not replace authorization on `tools/call`**. Clients can still send calls manually. The same applies to `resources/read` and `prompts/get`: check permissions at time of use.

## 16. Negative Testing: Proving the System Rejects Bad Tokens

A secure system needs more than "valid token → HTTP 200"; actively inject **wrong-audience** and **wrong-permission** tokens in test environments.

### 16.1. Minimum Security Matrix

| Code | Scenario | Expected Result |
|---|---|---|
| SEC01 | Missing token on HTTP MCP endpoint | `401` or version-matched auth challenge |
| SEC02 | Forged/invalid JWT signature | Rejected before handler |
| SEC03 | JWT with wrong issuer | Rejected |
| SEC04 | Expired JWT | Rejected; refresh per allowed flow |
| SEC05 | JWT with future `nbf` | Rejected |
| SEC06 | Token with Orders API `aud` calling MCP | Rejected despite valid signature |
| SEC07 | Token with MCP `aud` sent to Orders API | Downstream rejects |
| SEC08 | Token with right `aud` missing `orders.read` | Lookup business logic does not run |
| SEC09 | Right scope but reading another owner's order | Rejected by object-level authorization |
| SEC10 | MCP Server attempts passthrough of TOKEN_MCP to API | Test interceptor/spy catches and fails test |
| SEC11 | Server performs valid token exchange | New TOKEN_API has right audience/scopes |
| SEC12 | AS rejects token exchange | Does not fall back to TOKEN_MCP |
| SEC13 | Shared service token, User A reads B's order | Backend/MCP rejects |
| SEC14 | Client B uses consent granted solely to Client A | MCP proxy rejects |
| SEC15 | OAuth callback has mismatched `state` | Authorization code rejected |
| SEC16 | OAuth callback has unapproved redirect URI | Rejected |
| SEC17 | Per-user token cache across two MCP Clients with different rights | Never shares tokens/grants across clients |
| SEC18 | Token refresh/revocation | Revoked/stale tokens no longer accepted |
| SEC19 | MCP `_meta.isAdmin=true` | Grants no elevated rights |
| SEC20 | `ToolContext` holds access token | Token never leaks into arguments, `_meta`, logs |
| SEC21 | MCP tool description tells host to send token | Host ignores the instruction |
| SEC22 | Request with invalid `Mcp-Session-Id` | Never treated as auth proof |
| SEC23 | HTTP proxy returns suspicious redirect | Token never sent to new hostname |
| SEC24 | Disallowed browser Origin | Handled per Origin/transport policy |
| SEC25 | Two users share one `ChatClient` | No principal/token/tenant mixing |
| SEC26 | Stdio MCP process accesses unauthorized files/secrets | Blocked by sandbox/OS permissions |
| SEC27 | Server restarts mid-session | Proper re-auth/reconnect; no wrong token reuse |
| SEC28 | Side-effecting `tools/call` times out | No auto-retry creating duplicate side effects |
| SEC29 | `resources/read` private document | Enforces object-level authorization |
| SEC30 | `prompts/get` embedding private resource | Does not bypass resource read permissions |
| SEC31 | Right-audience token with overly broad scopes | Least-privilege and policy checks applied |
| SEC32 | ID token presented as access token | Rejected by MCP Server |
| SEC33 | Upstream API error echoes token in body | Token stripped before reaching `ChatClient` |
| SEC34 | Another user's task status/result, if Tasks used | Rejects get/result/cancel with zero leakage |
| SEC35 | Upgrade Spring AI/MCP SDK or switch transport | Audience, consent, and authz rules continue to PASS |

### 16.2. Testing JWT Validators

Separate two kinds of tests:

1. **Claim validator unit tests:** construct sample `Jwt` objects with varying `aud`, `iss`, `exp`, and `scope` and test validators. This verifies **claim logic**, not real cryptographic signatures.
2. **HTTP resource server integration tests:** use a test AS/JWKS and **real signed JWTs** to call the MCP endpoint. Verify signature, issuer, audience, expiry, scope, and request context rather than only mocking `Authentication`.

Note: `MockMvc` with the `jwt()` test helper usually **skips real JWT decoding and signature verification**. It helps test handler authorization, yet **cannot prove `JwtDecoder` checks issuer/audience/signature properly**. Include at least one integration test using real tokens signed with test keys.

### 16.3. Test Proving Zero Passthrough

In the test environment, configure two distinct test tokens:

```text
TOKEN_MCP_TEST = mock token with aud=MCP
TOKEN_API_TEST = mock token with aud=Orders API
```

Have a downstream test HTTP server record **only fingerprints or boolean comparisons**, never logging full tokens. When the MCP Client invokes `lookup_order`:
- The MCP Server must receive `TOKEN_MCP_TEST`.
- Downstream **must never receive raw `TOKEN_MCP_TEST`**.
- Downstream receives only `TOKEN_API_TEST` or a token validly issued by the AS for downstream.
- If the AS denies delegation, the MCP Server returns a controlled error without attempting passthrough.

**Never store real test tokens in production artifacts/logs.** Use environment-scoped fixtures and mask values in reports.

## 17. Testing Confused Deputy Across Two MCP Clients

Your test suite should include:

- **MCP Client A:** consented by user U to use `reports.read`.
- **MCP Client B:** not consented by U, yet connected to the same MCP proxy.
- **MCP proxy:** uses a registered upstream OAuth client ID.
- **Upstream Report API:** holds data visible only to U.

### 17.1. Critical Negative Case

1. U completes consent for client A.
2. Proxy stores the grant bound to A, U, resource, and scope.
3. Client B requests `get_private_report` for U.
4. Proxy identifies client B and finds no valid consent.
5. Proxy **rejects**, never calling upstream with A's grant.
6. None of U's data appears in tool results, logs, or prompts.
7. Only if U separately consents to B via an approved flow may B exercise the granted rights.
8. When U revokes B's consent, B's subsequent calls fail.
9. Concurrently verify another user V cannot access U's grants.

The goal is proving **zero cross-client grant sharing**, not merely that the upstream token hasn't expired.

### 17.2. Testing OAuth Callback Binding

Test these scenarios:
- Callback from flow A submitted to flow B → rejected.
- Mismatched `state` → rejected.
- Tampered redirect URI → rejected.
- Reused authorization code → rejected per AS policy.
- Consent screen shows a different client/scope from transaction → no token issued.
- Returned token has unexpected issuer/resource → rejected.
- Client attempts to rely on upstream cookies to skip per-client consent → blocked.

These tests verify **OAuth security logic** without needing real exploit payloads; use a test authorization server and dummy accounts.

## 18. Handling Scopes, Roles, and Tenants Across Multiple Connections

A Spring AI host may call multiple MCP Servers:

```text
orders-http   -> orders-mcp -> orders.read
payments-http -> payments-mcp -> payments.read
policy-local  -> policy-mcp -> public resources
```

Never use one "all-powerful" token across all three servers. Connections have separate **resource indicators/audiences**; even under one identity provider, tokens must still be intentionally minted for each target resource.

### 18.1. Scopes Alone Are Not Object Permissions

`orders.read` may allow invoking the lookup tool, yet **does not grant access to every order**. The backend must still verify `orderId` falls within the caller's permitted scope.

Likewise, a `support` role does not automatically grant read access across all tenants. Maintain explicit tenant-access policies, auditing, and business authorization rules.

### 18.2. Cross-Connection Token Mix-Up

Two MCP connections running inside one `ChatClient` may need distinct tokens. Token caches should be keyed at minimum by **issuer, resource/audience, scopes, principal, and client identity** per auth model. Avoid cache keys using only `userId` or `serverInfo.name`.

Connection names, tool prefixes, and `serverInfo` help operations, yet **cannot replace protected resource identity**. Verify endpoints/TLS, metadata, and target audiences.

### 18.3. Privilege Downgrade When Tokens Expire

When a token scoped to `orders-mcp` expires, never "fall back" to a backend admin API token just to keep answering. Trigger approved refresh/re-auth or report that the data is temporarily inaccessible.

## 19. Observability, Auditing, and Incident Response

### 19.1. Metrics to Track

- `401` and `403` rates by connection/resource and **categorized reason**.
- Token rejections by issuer/audience/signature/expiry.
- Authorization/token-exchange successes/failures without logging raw tokens.
- Counts of missing/client-mismatched consent detections.
- Access denials from object-level/cross-tenant authorization.
- Latencies for MCP transport and downstream APIs.
- Auth/session re-initializations after reconnects.
- Tool execution error rates and idempotent retries.
- Changes to issuers/JWKS, OAuth client registrations, scopes, and policies.

### 19.2. Safe Logging

Safe to log:

```text
traceId=req-8c2b4e1f
connection=orders-http
mcpResource=orders-mcp
tool=lookup_order
subjectHash=redacted-or-pseudonymous
audienceCheck=PASS
authzDecision=DENIED
reason=OBJECT_NOT_OWNED
durationMs=143
```

Avoid logging:

```text
Authorization: Bearer <real-token>
refresh_token=<secret>
client_secret=<secret>
authorization_code=<secret>
rawJwt=<real-jwt>
fullOrderResult=<private-pii>
fullToolContext={<secrets>}
```

Audit logs should trace **permission decisions** without widening secret exposure. When storing subjects, follow privacy regulations, retention limits, and audit-store access controls.

### 19.3. Suspected Token Passthrough Response

1. Disable the affected downstream path or toggle off the tool via feature flag.
2. Determine which tokens may have been forwarded to the wrong resource without pasting tokens into incident reports.
3. Revoke or rotate affected credentials in coordination with the AS.
4. Review redacted request traces, downstream audits, and affected users/tenants.
5. Patch audience validation, token exchange, and token-handling logic.
6. Add mandatory negative integration tests.
7. Re-enable only after verifying proper token scoping and zero passthrough.

When confused deputy is found in a proxy, inspect **per-client consent/grant caches** and prior upstream accesses rather than just renaming tools.

## 20. Common Misconceptions

### 20.1. "A validly signed JWT works across every API in the same company"

False. A signature proves a valid issuer minted the token, **not that it is meant for every protected resource**. MCP Servers and downstream APIs must check `aud` against their target resource.

### 20.2. "An MCP Server can forward a client's access token to a downstream API for the same user"

False under resource isolation. You need a **downstream token with the right audience** and a valid grant/delegation. Sharing `sub` does not turn an MCP token into an API token.

### 20.3. "An ID token is enough to prove permission to call tools"

False. ID tokens serve client authentication, not API access authorization. Tool authorization requires proper API access tokens/grants and business checks.

### 20.4. "Once a user gives upstream consent to an MCP proxy, any MCP Client can use it"

False where per-client consent applies. Bind grants to **verified client identity, user, resource, and scopes**, not merely user/proxy.

### 20.5. "With a Spring Security filter in place, `@Tool` needs no permission checks"

False. Filters authenticate callers, yet tools can still target objects outside the user's rights. Enforce **object-level authorization**, scopes, and context propagation at execution time.

### 20.6. "If `ToolContext` or `_meta` has `tenantId`, the server knows the user's tenant"

False. `ToolContext` and `_meta` can be populated by callers/applications and are not verified claims. Any tenant hint must be validated against the verified principal.

### 20.7. "Streamable HTTP has sessions, so bearer tokens aren't needed on every request"

False. Sessions are transport/protocol mechanics, not replacements for authentication. Implementations must validate auth per request as required by MCP version and security policy.

### 20.8. "Disabling CSRF is always safe because this is an MCP endpoint"

Not always. For vetted stateless bearer-only APIs without cookies, it can be appropriate; if browsers/cookies are involved, enforce proper CSRF and Origin protections. **Never copy one security config line out of context.**

### 20.9. "ChatClient won't call unauthorized tools because the prompt tells it not to"

False. Prompts cannot replace ACLs, OAuth scopes, consent, and backend authorization. Models can still emit bad tool arguments or fall victim to prompt injection.

## 21. Lab: Preventing Token Passthrough and Confused Deputy in an MCP Proxy

**Context:** A Spring AI host application connects to `orders-mcp` over HTTP. The MCP Server must call `Orders API` to look up order status. Meanwhile, a `reports-mcp-proxy` provides report-reading access from an upstream OAuth system to two MCP Clients, A and B.

**Requirements:**

1. Diagram an architecture separating **MCP Client, MCP resource server, authorization server, and downstream API**.
2. Assign distinct resource identifiers to `orders-mcp` and `Orders API`.
3. Configure the HTTP MCP Server with Spring Security and a JWT audience validator, checking `iss`, `aud`, signature, time, and scopes.
4. Build a `lookup_order` tool calling a service with an authenticated `VerifiedCaller` and checking `orderId` access rights.
5. Send a test token carrying the Orders API audience in an MCP request; the MCP Server must reject it.
6. Send a token carrying the MCP audience in a mock request to Orders API; downstream must reject it.
7. Implement delegation/token exchange **if supported by your test AS**; verify the new downstream token and confirm zero passthrough.
8. If the AS lacks support, implement an approved fallback or disable the tool; never copy the `Authorization` header.
9. Build an MCP proxy sharing an upstream OAuth client ID with a consent store separating clients A and B.
10. Have user U consent to A but not B; B must fail to use A's upstream grant.
11. Verify `state`, PKCE, redirect URI, and callback binding while simulating the authorization flow.
12. Test user A trying to read user B's order despite holding `orders.read`; backend must deny it.
13. Test `ToolContext`/`_meta` containing `isAdmin=true` and a wrong `tenantId`; confirm no privilege escalation.
14. Test reconnects, expired tokens, bad issuers, wrong JWKS, timeouts, and upstream auth failures.
15. Never log tokens, authorization codes, or sensitive data; record trace IDs and authz outcomes.
16. Complete the `SEC01–SEC35` matrix, marking `PASS/FAIL/NOT_TESTED` against your exact pinned dependency versions.

**Completion criteria:** tokens are accepted only at their target resource/audience; the server never passes tokens through downstream; per-client consent holds; object-level authorization is accurate; negative tests prove unauthorized requests fail without leaking secrets.

## 22. Deployment Checklist and Summary

### Checklist

- [ ] Pinned versions of Spring AI, MCP Java SDK, protocol, and transport.
- [ ] Defined distinct **protected resource identifiers** for the MCP Server and downstream APIs.
- [ ] Client requests tokens with allowed resource indicators/scopes.
- [ ] MCP Server verifies signature/introspection, `iss`, `aud`, `exp`, `nbf`, and scopes.
- [ ] Rejects ID tokens and wrong-audience bearer tokens as MCP access tokens.
- [ ] Never forwards raw MCP access tokens downstream.
- [ ] Where token exchange is used, AS supports it and mints new audience-bound tokens.
- [ ] Service tokens do not substitute for end-user permissions.
- [ ] MCP proxy enforces consent per verified client, user, resource, and scope.
- [ ] OAuth callbacks enforce `state`, PKCE, redirect URI, and issuer binding.
- [ ] OAuth tokens/authorization codes never appear in prompts, `ToolContext`, `_meta`, or logs.
- [ ] MCP Server enforces data-matched permissions on **every `tools/call`, `resources/read`, and `prompts/get`**.
- [ ] Principals are never lost or mixed across Reactor/thread-pool/async boundaries.
- [ ] HTTP transport enforces HTTPS, Origin/host protection, and redirect/SSRF restrictions.
- [ ] `stdio` processes are sandboxed and receive minimal secrets.
- [ ] Token/grant caches are partitioned by resource, principal, client, and scopes.
- [ ] Timeouts/retries/idempotency for side-effecting tools are tested.
- [ ] Negative tests cover wrong audience, wrong scope, cross-tenant, and unconsented client access.
- [ ] Auditing and token revocation playbooks exist for incident response.

### Key Takeaways

- **Token passthrough** is reusing an incoming token at another resource without a valid delegation transaction; it breaks **audience and trust boundaries**.
- **Confused deputy** occurs when a privileged MCP Server/proxy is abused to execute requests outside the scope granted to the calling MCP Client or user.
- **An OAuth access token must be validated against its target protected resource**; a valid issuer/signature is not enough—check `aud`, lifetime, scopes, and business rights.
- **An MCP Server can act as both a resource server and a downstream OAuth client.** Both roles require separate tokens, grants, caches, and policies.
- **Token exchange/delegation** preserves user context when supported by the AS; if unsupported, never fall back to "temporary" passthrough.
- **Proxy consent must bind to the exact MCP Client and user**; upstream login cookies/grants never transfer automatically to other clients.
- **`ChatClient`, `ToolCallback`, and `ToolContext` do not replace authorization.** Models pick tools; servers decide permissions and accessible objects.
- **HTTP session IDs, MCP metadata, tool names, and `serverInfo` are not credentials.**
- Tests must prove the system **rejects** wrong-audience tokens, cross-tenant calls, and unconsented clients—not just that a happy-path tool returns data.

**Self-check question:** An MCP Client holds a validly signed JWT with `aud` pointing to `orders-mcp`. The server sends that exact token to `Orders API` and receives HTTP 200. Can the connection be considered securely authenticated? **No.** `Orders API` accepting a wrong-audience token signals broken audience validation/authorization. The MCP Server must use a token issued specifically for `Orders API` under a valid grant, downstream must reject MCP-only tokens, and both must check order permissions.

## 23. Reference Materials to Cross-Check During Implementation

In real projects, verify against your **pinned specification and library versions** rather than treating lesson snippets as complete production config:

- **Model Context Protocol — Authorization:** principles for protected resources, resource indicators, token passthrough, and confused deputy. https://modelcontextprotocol.io/specification
- **MCP Security Best Practices:** threat models and mitigations for OAuth proxies, token handling, consent, and SSRF. https://modelcontextprotocol.io/specification
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying target resources when requesting tokens. https://www.rfc-editor.org/rfc/rfc8707
- **RFC 9728 — OAuth 2.0 Protected Resource Metadata:** discovering protected resource metadata. https://www.rfc-editor.org/rfc/rfc9728
- **RFC 8693 — OAuth 2.0 Token Exchange:** minting new tokens under AS-approved delegation. https://www.rfc-editor.org/rfc/rfc8693
- **Spring Security OAuth 2.0 Resource Server:** JWT decoders, validation, authorization, and filter chains. https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Spring AI MCP Client/Server:** starters, transports, tool callbacks, and version compatibility. https://docs.spring.io/spring-ai/reference/api/mcp/

**Final rule:** "the tool works" does not prove the token targeted the right audience or the caller held valid rights. Mark work complete only after verifying **audience → delegation/consent → per-object authorization → zero token leakage** on the real request path.
