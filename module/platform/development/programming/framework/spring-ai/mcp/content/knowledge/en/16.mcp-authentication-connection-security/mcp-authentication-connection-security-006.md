# Configuring Client-Side OAuth and Managing Access Token Lifecycles

> **Goal:** Configure a **Spring AI MCP Client** to access an OAuth-protected MCP Server over HTTP; understand how to locate the Authorization Server, choose grants, acquire access tokens with the exact **resource/audience/scope**, attach tokens securely to every MCP request, refresh/re-acquire tokens upon expiry, and handle `401`/`403` errors with the right semantics. Learners will also distinguish user tokens from application tokens, avoid sharing tokens across multiple MCP Servers or tenants, and write tests without logging into live production systems.

**Learning context:** This lesson belongs to the **MCP Authentication and Connection Security** chapter of the **SPRING_AI_MCP** module. The module explores how Spring AI uses the Model Context Protocol (MCP) so AI applications access tools, resources, and prompts under a unified contract; build MCP Servers/Clients, integrate `ChatClient`, choose STDIO/HTTP, and control errors. Here, we focus on the **Host/MCP Client OAuth connector**: ensuring MCP requests to the Server carry valid, authorized credentials without letting the model or tool results choose tokens or privileges.

> **Version note:** MCP's authorization mechanism and Spring AI/MCP Java SDK configuration APIs have evolved across releases. Examples illustrate OAuth principles and integration architecture rather than claiming every starter version shares identical properties, constructors, or full out-of-the-box discovery/registration support. When implementing, cross-check the **MCP specification version negotiated by Client/Server**, the Spring AI/MCP SDK docs for your pinned dependencies, and your Authorization Server's policies.

## 1. Problem: MCP Connection Succeeds but Tool Calls Are Rejected

A customer support application uses Spring AI `ChatClient` and an Orders MCP Server over Streamable HTTP:

```text
Spring AI Host                  MCP Server Orders
  └─ MCP Client   ──HTTPS──▶    /mcp
                                  ├─ orders_get_status
                                  ├─ orders_list_my_orders
                                  └─ orders_cancel_order
```

`ChatClient` may already know the `orders_get_status` tool from a prior catalog. The user asks: "Has order OD-104 been delivered yet?". When the MCP Client calls the Server:

```http
POST /mcp HTTP/1.1
Host: orders-mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"orders_get_status","arguments":{"orderId":"OD-104"}}}
```

The Server requires OAuth and returns an HTTP response like:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

This error **does not mean** `orders_get_status` is unregistered. The request was blocked at the **HTTP authentication layer** before it could execute the MCP contract.

Once the Client acquires a valid access token:

```http
POST /mcp HTTP/1.1
Host: orders-mcp.example.internal
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"orders_get_status","arguments":{"orderId":"OD-104"}}}
```

The Server **still needs to verify** whether the caller has permission to view order `OD-104`. An access token authenticating/authorizing at the connection level is not a master key to every business object.

### 1.1. Three Independent Questions

1. **Who is the Client?** Which application is making the request, and is it registered with the Authorization Server?
2. **Who is the Client acting on behalf of?** A logged-in end user or the Host's service account?
3. **What does the token permit, and on which resource?** Does it match the audience/resource, scopes, tenant, lifetime, and the MCP Server's own policies?

Merely answering "a Bearer token was sent" **is not enough** to answer all three questions.

## 2. Components and Trust Boundaries in OAuth for MCP

| Component | Role | What Must Be Protected |
| --- | --- | --- |
| **End user** | Principal asking the assistant to use data. | Login session, consent, data scope. |
| **Spring AI Host** | Runs `ChatClient`, selects MCP Clients and tool callbacks. | Never mix credentials across users/use cases. |
| **MCP Client** | Sends `initialize`, `tools/list`, `tools/call` over transport. | Send tokens only to the intended target Server. |
| **Authorization Server (AS)** | Authenticates/authorizes, issues access tokens, optionally issues refresh tokens. | Grants, client registration, scopes, token policies. |
| **MCP Server / Resource Server (RS)** | Receives MCP HTTP requests and verifies bearer tokens. | Issuer, signature/introspection, audience, scopes, and policies. |
| **Business Service** | Reads/writes orders, inventory, documents. | Object-level permissions, tenant isolation, and business state. |

```mermaid
flowchart LR
    U["User"] --> H["Spring AI Host<br/>ChatClient"]
    H --> C["MCP Client + OAuth token manager"]
    C -->|"Discovery / token request"| A["Authorization Server"]
    A -->|"Properly scoped access token"| C
    C -->|"Authorization: Bearer ...<br/>MCP over HTTPS"| M["MCP Server<br/>Resource Server"]
    M --> P{"Valid token<br/>and tool permission?"}
    P -->|"Allowed"| B["Orders / Inventory APIs"]
    P -->|"Denied"| X["401 / 403 or business error"]
    B --> M
    M --> C
    C --> H
```

The **MCP transport** handles sending requests; the **OAuth layer** supplies tokens; the **MCP Server** enforces permissions. The model only proposes tool names and schema-conforming arguments—**it must never create, modify, or select access tokens**.

### 2.1. OAuth Differs from ChatClient Provider Login

Spring AI `ChatClient` talks to a **model provider**; the MCP Client talks to an **MCP Server**. There can be **two separate credential sets**:

- An API key/token for calling the model provider.
- An OAuth access token for calling the organization's MCP Server.

Never pass the model API key as `Authorization: Bearer` to an MCP Server; never place the MCP access token into prompts or model-provider configuration.

### 2.2. OAuth Differs from Business Permissions

A token with scope `orders.read` may permit calling an "order read" operation type. Yet the Server must still verify whether order `OD-104` belongs to the current customer/tenant.

```text
Valid token + scope orders.read
               ≠
Permission to read every order in the system
```

Sensitive tools require **object-level authorization**, not merely checking a scope name.

## 3. Which MCP Transports Does OAuth Apply To?

An important distinction when choosing configuration:

| MCP Transport | Typical Credential Model | Notes |
| --- | --- | --- |
| **Streamable HTTP** | OAuth bearer token via HTTP Authorization header when required by Server. | Requires HTTPS, discovery, auth challenges, and proper token lifecycle. |
| **Legacy HTTP+SSE** | May use HTTP auth depending on version/implementation. | Do not assume legacy SSE endpoints equal Streamable HTTP; verify compatibility. |
| **STDIO** | Child process, environment/OS identity, or app-designed auth mechanism. | Does not inherently carry HTTP OAuth challenges/discovery over stdin/stdout. |

In the MCP authorization profile for **HTTP**, the MCP Server can act as an OAuth Resource Server and guide the Client to locate the Authorization Server. With STDIO, the process may use its own credentials to call a backend, which does not mean **the STDIO protocol itself carries HTTP OAuth Bearer headers**.

### 3.1. When STDIO Still Involves OAuth

For example, a STDIO Server is a Java program calling an OAuth-protected Orders API:

```text
Spring AI Host --STDIO--> MCP Server process --HTTPS/OAuth--> Orders API
```

Here, access tokens may be managed **inside the MCP Server process to call the Orders API**, which differs from **the MCP Client using OAuth to authenticate with an HTTP MCP Server**. Keep these token layers distinct when designing.

### 3.2. Never Pass Tokens Through Tool Arguments

Anti-example:

```json
{
  "name": "orders_get_status",
  "arguments": {
    "orderId": "OD-104",
    "accessToken": "eyJ..."
  }
}
```

A tool argument can be generated by the model, saved in traces, printed to logs, and passed through conversation handlers. **Credentials must be attached in a trusted transport/auth context**, never accepted from the model/tool schema or prompt.

## 4. Discovering the Authorization Server in HTTP MCP

Before acquiring a token, the MCP Client must know **which Authorization Server** the MCP Server trusts. In modern OAuth-based MCP authorization versions, flows may use **OAuth 2.0 Protected Resource Metadata** to discover Authorization Servers linked to the MCP Server.

### 4.1. 401 Challenge and Resource Metadata

An illustrative response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://orders-mcp.example.internal/.well-known/oauth-protected-resource"
```

The Client fetches protected resource metadata (when supported by profile/Server):

```http
GET /.well-known/oauth-protected-resource HTTP/1.1
Host: orders-mcp.example.internal
Accept: application/json
```

Illustrative metadata:

```json
{
  "resource": "https://orders-mcp.example.internal/mcp",
  "authorization_servers": [
    "https://login.example.internal"
  ],
  "scopes_supported": [
    "orders.read",
    "orders.write"
  ]
}
```

This is an **example shaped around OAuth Protected Resource Metadata**, not a mandatory JSON response for every MCP Server. Check well-known paths and challenge formats against the **specification version being implemented**; do not hard-code one URL and call it universal.

### 4.2. Authorization Server Metadata

Once a trusted issuer/Authorization Server is identified, the Client reads endpoints from verified metadata; the OAuth Authorization Server Metadata pattern typically uses `.well-known` paths and fields such as:

```json
{
  "issuer": "https://login.example.internal",
  "authorization_endpoint": "https://login.example.internal/oauth2/authorize",
  "token_endpoint": "https://login.example.internal/oauth2/token",
  "jwks_uri": "https://login.example.internal/oauth2/jwks",
  "code_challenge_methods_supported": ["S256"]
}
```

This is **illustrative** metadata, not a guarantee of any platform's real endpoints. A real MCP Client must verify:

- The issuer is trusted by the organization/application;
- URLs use HTTPS and TLS is verified;
- Endpoints match the issuer and supported grant;
- PKCE is used with the authorization code grant;
- Client registration is valid per the Authorization Server's requirements;
- Credentials are never forwarded to an unapproved Authorization Server.

### 4.3. Discovery Does Not Mean Trusting Any Returned URL

If an untrusted MCP Server returns:

```text
authorization_servers:
  - https://evil.example/collect-token
```

The Client **must never** unconditionally send client secrets, refresh tokens, authorization codes, or existing tokens to that URL. Metadata is **data to be vetted**, not a privileged command.

Common controls:

1. Allowlist issuers/AS instances via administrative configuration or an explicit trust policy.
2. Control redirects and permitted URLs during metadata discovery.
3. Prevent SSRF: never fetch metadata from internal IPs/cloud metadata endpoints or disallowed hosts supplied by external URLs.
4. Never reuse Server A's access token for Server B even if issued by the same organization.
5. Never place tokens/secrets in query strings or error messages.

**Summary:** Discovery tells you where to ask for tokens; **trust policy** decides whether that destination is trusted.

## 5. Choosing an OAuth Grant by Host Type

Not every MCP Client has an interactive user. Token issuance depends on **who is being represented**.

| Scenario | Suitable Grant Approach | Characteristics |
| --- | --- | --- |
| Web/desktop app with logged-in user needing per-user data | **Authorization Code + PKCE** when supported by AS and profile. | Involves redirect/user consent; token bound to user context. |
| Backend service calling MCP Server under application identity | **Client Credentials** if permitted by AS/Resource Server. | Represents no specific user; scoped to service account. |
| Workload with federated identity | Token exchange/workload federation per deployment policy when supported. | Do not assume all MCP Servers/AS support it. |
| MCP STDIO connecting local process | Does not follow HTTP OAuth grants by default. | Define process privileges and how the Server calls backends. |

**Important note:** Support for `client_credentials` or refresh tokens is **a decision of the Authorization Server and active profile**, not a mandatory feature of every MCP Client/Server. If the application needs **per-user** permissions, using a broad application token can strip away per-user access control.

### 5.1. Authorization Code + PKCE

An interactive flow (conceptual):

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host / OAuth Client
    participant A as Authorization Server
    participant M as MCP Server
    H->>M: MCP HTTP request missing token
    M-->>H: 401 + discovery/challenge info
    H->>A: Discover endpoints + client registration
    H->>H: Generate state + PKCE verifier/challenge
    H-->>U: Redirect to authorize with scope/resource
    U->>A: Login / consent per policy
    A-->>H: Authorization code at redirect URI
    H->>A: Exchange code + code_verifier for token
    A-->>H: Access token (+ refresh token if issued)
    H->>M: MCP HTTP request with Bearer token
    M-->>H: MCP JSON-RPC response
```

Key controls:

- Use **PKCE S256**, `state` against CSRF/flow injection, and an exact registered redirect URI.
- Ensure authorization codes are exchanged only at the verified issuer's exact token endpoint.
- Never use `implicit grant` or Resource Owner Password grant as shortcuts in new applications.
- Never pass authorization codes, access tokens, or refresh tokens through model tools or chat content.
- Recognize that prior Client registration (static or an AS-supported registration mechanism) may be required; discovery **does not grant a client identity automatically**.
- You may need to request `resource`/audience targeting the exact MCP Server via OAuth Resource Indicators when used by the profile.

### 5.2. Client Credentials

For a backend application needing a service-account token:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.internal
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_ID_AND_SECRET_REDACTED

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders-mcp.example.internal%2Fmcp
```

This illustrates an AS accepting **Basic client authentication**, the `client_credentials` grant, and the `resource` parameter. Exact fields/methods depend on the AS and OAuth profile. The Basic value is a placeholder, **not a real credential**.

Client Credentials typically issues only an **access token**; upon expiry, the Client usually requests a **new token with client credentials**, without receiving a refresh token by default.

**Do not confuse:** a service-account token with `orders.read` scope does not prove authority to read every customer's order. When end-user policies apply, propagate a trusted delegated identity and enforce checks on the Server.

## 6. Resource, Audience, and Scope: Tokens Must Match Their Target

Suppose a Host has two MCP Servers:

```text
orders-mcp.example.internal
inventory-mcp.example.internal
```

A serious mistake is sharing **one arbitrary bearer token** across both just because both Servers belong to the same company.

### 6.1. Three Verification Levels

| Attribute | Question | Example |
| --- | --- | --- |
| **Issuer (`iss`)** | Who issued the token, and is it on the trusted AS list? | `https://login.example.internal`. |
| **Audience / resource (`aud` or matching mechanism)** | Which resource was the token issued for? | Orders MCP, not Inventory MCP. |
| **Scope (`scope`/`scp` per AS)** | Which types of operations does the token allow? | `orders.read`, not `orders.cancel`. |

**Not every token is a JWT.** If tokens are opaque, the Resource Server can use introspection or an agreed verification mechanism. Never ask the Client to decode JWTs itself and treat that as security enforcement.

### 6.2. Tokens Must Not Be Reused Across MCP Servers

A token cache should be keyed at minimum by:

```text
TokenCacheKey:
  authorizationServer / issuer
  clientRegistration
  principal / service identity
  resource / audience
  scope set
  tenant / authorization context (if applicable)
```

This is an application design, not a mandatory Spring AI class. Keying caches solely by `client_id` can accidentally send an `orders` token to `inventory` or hand User A's token to User B.

### 6.3. Do Not Treat Scopes as Row-Level Permissions

`orders.read` may permit reading orders **within the principal's scope**. The MCP Server must still verify `orderId`:

```text
if token is valid
and has scope orders.read
and order.tenant == principal.tenant
and order.owner == principal or role permits:
    return authorized order status
else:
    deny access
```

This is **authorization pseudocode**, not an official MCP API.

### 6.4. Token Passthrough Is Unsafe

Never take a frontend/API service token and forward it verbatim to another MCP Server. Doing so causes **confused deputy** risks or violates audience and delegation rules.

An MCP Server **should not** accept a Client's token and blindly forward it to a downstream API that is not the target resource. If downstream user-scoped calls are needed, implement token exchange/on-behalf-of or an AS- and RS-sanctioned mechanism with full audience/scope checks.

## 7. Distinguishing Access Tokens from Refresh Tokens

| Characteristic | Access Token | Refresh Token |
| --- | --- | --- |
| Purpose | Access a permitted MCP Resource Server. | Obtain a new access token from the Authorization Server per grant. |
| Where used | `Authorization: Bearer` on MCP HTTP requests. | **Token endpoint**; never sent to the MCP Server. |
| Lifetime | Typically short, configured by AS. | Often longer; may rotate, expire, or be revoked. |
| Where stored | Host's token manager/authorized client. | More tightly protected credential store bound to principal/client. |
| On expiry | Refresh or re-acquire via proper grant. | Re-login / re-authorize if refresh becomes invalid. |

**Refresh tokens are not always issued.** In particular, with `client_credentials`, the Client usually **requests a fresh token** via that same grant. With authorization code, the AS may issue a refresh token when client/scope/policy allow, and may enforce **refresh token rotation**.

### 7.1. Token Lifecycle as a State Machine

```mermaid
stateDiagram-v2
    [*] --> NO_TOKEN
    NO_TOKEN --> AUTHORIZING: need to execute OAuth grant
    AUTHORIZING --> VALID: receive token, verify metadata/expiry
    AUTHORIZING --> AUTH_FAILED: user declined / AS error
    VALID --> EXPIRING: nearing expiry within skew
    EXPIRING --> REFRESHING: valid refresh token present
    EXPIRING --> AUTHORIZING: need to re-acquire via grant
    REFRESHING --> VALID: refresh succeeded
    REFRESHING --> REAUTH_REQUIRED: invalid_grant / refresh revoked
    VALID --> REAUTH_REQUIRED: AS or RS signals re-issuance needed
    VALID --> REVOKED: logout / permission revoked
    REAUTH_REQUIRED --> AUTHORIZING: user/service restarts grant
    AUTH_FAILED --> AUTHORIZING: retry per policy
    REVOKED --> [*]
```

These state names are an **illustrative application management model**, not standard states defined by the MCP/Java SDK.

### 7.2. When Is "Nearing Expiry"?

If an access token expires at `10:00:00Z`, do not wait until that exact second to start refreshing. Account for latency:

- Network round-trip between Host and Authorization Server.
- Clock drift between Client and Server.
- High request queues, retries/backoff.
- Token expiring while the MCP Server processes a long-running request.

Use a **clock skew** (for example, a few tens of seconds or per system requirements) to renew tokens proactively. Size it relative to token TTL; never set a threshold longer than the token's lifetime or you will refresh continuously.

## 8. Configuring Spring Security OAuth2 Client in Spring Boot

A Spring AI MCP Client can use an **HTTP transport** supplied with Bearer tokens by Spring Security OAuth2 Client or an equivalent token manager. **Do not assume** every Spring AI MCP starter automatically wires OAuth into all MCP transports merely because `spring.security.oauth2.client.*` is configured.

### 8.1. Dependencies and Responsible Layers

A Spring Boot application typically needs these capabilities:

```text
Spring AI MCP Client starter
    └─ initializes MCP Clients, STDIO/HTTP transports, tool discovery

Spring Security OAuth2 Client
    └─ ClientRegistration, authorized-client management,
       token acquisition/refresh, token persistence

Application HTTP transport customizer / request authenticator
    └─ fetches token for exact issuer/resource/principal
       and attaches Authorization header to MCP HTTP requests
```

**Version sensitivity:** Artifact names, `streamable-http` config, and hooks for attaching `WebClient`/`RestClient`/HTTP request interceptors to the MCP SDK change across versions. In real projects, verify the active transport adapter **actually receives the `OAuth2AuthorizedClientManager`/token supplier** through a documented API rather than declaring a bean and hoping auth works automatically.

### 8.2. Example `application.yml` for Service-to-Service

Example Authorization Server with client registration `orders-mcp`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-mcp:
            provider: company-auth
            client-id: ${ORDERS_MCP_CLIENT_ID}
            client-secret: ${ORDERS_MCP_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - orders.read
        provider:
          company-auth:
            token-uri: https://login.example.internal/oauth2/token

# The MCP connection properties below are only an example when the starter
# supports streamable-http.connections. Does not imply OAuth auto-wiring.
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        streamable-http:
          connections:
            orders-prod:
              url: https://orders-mcp.example.internal/mcp
```

In this configuration:

- `ORDERS_MCP_CLIENT_ID` and `ORDERS_MCP_CLIENT_SECRET` come from your secrets manager/environment.
- `client_credentials` uses **application identity**, not delegated user identity.
- `scope` expresses requested permissions, though the Authorization Server may grant a subset.
- `token-uri` targets one specific AS; when dynamic discovery is used, follow issuer/metadata and the rules of your chosen stack.
- **No line here guarantees Spring AI MCP HTTP requests automatically carry a Bearer token** until the token manager is wired into the HTTP transport.

### 8.3. Never Store Client Secrets in Git

Anti-example:

```yaml
client-id: orders-host
client-secret: production-secret-written-in-repository
```

Consequence: credentials can leak via source control, CI logs, or config files accessible to unauthorized people. In production, use a protected secret manager/environment, least privilege, and rotation. Never pass secrets in Java command-line arguments or URL query strings.

## 9. Spring Security `OAuth2AuthorizedClientManager`: Managing Backend Tokens

In Spring Security OAuth2 Client, `OAuth2AuthorizedClientManager` is a useful abstraction for acquiring or renewing an `OAuth2AuthorizedClient` by registration and principal. It is **not a type of MCP Client**.

### 9.1. Example Bean for Backend Services Independent of HTTP Servlet Requests

```java
// Illustrates Spring Security OAuth2 Client (servlet-side service manager).
// Add imports matching your pinned Spring Security version.
@Bean
OAuth2AuthorizedClientManager oauth2AuthorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService authorizedClientService) {

    var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
            registrations, authorizedClientService);

    var provider = OAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .refreshToken()
            .build();

    manager.setAuthorizedClientProvider(provider);
    return manager;
}
```

Meaning:

- `clientCredentials()` supports issuing fresh access tokens under the application grant when permitted by the registration.
- `refreshToken()` supports refreshing when an authorized client actually holds a refresh token and policy permits.
- Including both providers **does not turn `client_credentials` into a refresh-token flow**. Each registration uses only its supported grant.
- `AuthorizedClientServiceOAuth2AuthorizedClientManager` fits use cases not tied directly to a servlet request, though authorized-client storage still needs proper implementation design.

When using **reactive/WebFlux**, choose Spring Security's reactive abstractions instead; never copy a servlet manager verbatim into a reactive pipeline.

### 9.2. Acquiring Tokens by Registration and Trusted Identity

```java
// Illustrates service account usage; not a full HTTP transport implementation.
OAuth2AuthorizeRequest request =
        OAuth2AuthorizeRequest.withClientRegistrationId("orders-mcp")
                .principal("orders-mcp-host-service")
                .build();

OAuth2AuthorizedClient authorized = authorizedClientManager.authorize(request);

if (authorized == null || authorized.getAccessToken() == null) {
    throw new IllegalStateException("OAuth authorization failed");
}

String tokenValue = authorized.getAccessToken().getTokenValue();
Instant expiresAt = authorized.getAccessToken().getExpiresAt();

// tokenValue is placed only in the Authorization header of the MCP transport
// configured for orders-prod, never logged or put in prompts.
```

In real environments, avoid keeping `tokenValue` in global singletons, uncleaned thread-locals, or debug logs. `principal("orders-mcp-host-service")` is a stable service-context identifier in this **`client_credentials`** example; never use such a string to impersonate an end user.

### 9.3. With Interactive Logged-In Users

A web host using Authorization Code + PKCE must manage authorized clients **per principal/session and client registration**, typically coordinating `SecurityContext`, `OAuth2AuthorizedClientRepository`, or `OAuth2AuthorizedClientService` depending on architecture.

A web app may use `DefaultOAuth2AuthorizedClientManager` for servlet-request flows. It does not automatically substitute for `AuthorizedClientServiceOAuth2AuthorizedClientManager` in background jobs, nor does passing a model-generated username string turn a token into a "user-issued" token.

For per-user tokens:

- Use a server-verified authentication context.
- Select only the authorized client belonging to that **exact principal**.
- Never share credentials across conversations or users.
- When a user logs out or loses permissions, evict/invalidate cached tokens per policy.
- Separate app permissions from user permissions; never silently fall back to a broader service token when the user token lacks permissions.

## 10. Attaching Access Tokens to the MCP HTTP Transport

This step is frequently misunderstood: **the OAuth token manager acquires tokens**, while **the MCP HTTP transport sends requests**. Connect both layers at the **exact HTTP client/request hook** supported by the Spring AI MCP SDK.

### 10.1. Recommended Architecture

```text
McpConnectionRegistry:
  orders-prod:
    endpoint  = https://orders-mcp.example.internal/mcp
    oauthRegistration = orders-mcp
    resourceAudience  = orders-mcp target
    scopes            = orders.read

RequestAuthentication:
  input  = trusted connectionId + trusted principal
  output = short-lived access token for that connection/resource

MCP HTTP Transport:
  before sending request:
    Authorization: Bearer <token>
  after 401:
    report authentication failure to token manager
    retry only if operation is safe to replay
```

This is a **Host adapter design**, not standard Spring AI MCP property syntax.

### 10.2. HTTP Transport Interceptor Pseudocode

```text
function sendMcpHttpRequest(connection, authenticatedPrincipal, request):
    assert connection is from trusted registry
    assert request.destination == connection.endpoint

    authorizedClient = tokenManager.authorize(
        registration = connection.oauthRegistration,
        principal = authenticatedPrincipal,
        resource = connection.resourceAudience,
        scopes = connection.approvedScopes
    )

    if no authorizedClient:
        fail AUTHORIZATION_REQUIRED

    response = httpTransport.send(
        request,
        headers = {
            "Authorization": "Bearer " + authorizedClient.accessToken,
            "Content-Type": "application/json"
        }
    )

    if response.status == 401:
        tokenManager.markRejectedIfAppropriate(authorizedClient)
        fail or perform one safe reauthorization-and-retry according to policy

    return response
```

**Function names in the block above are pseudocode**, not Java/Spring AI APIs. Specifically, a plain Spring Security `OAuth2AuthorizedClientManager` does not natively accept `resourceAudience` in `authorize` with that signature; you must configure/attach OAuth authorization attributes or customize request parameters per your AS/profile.

### 10.3. Handling the `resource` Parameter in OAuth

When the MCP authorization profile requires **Resource Indicators**, the Client must request tokens targeting the exact MCP Server. Spring Security registration `scope` does not automatically add the `resource` parameter across every grant and version.

Implementation options:

1. Use native MCP SDK support where available and verified.
2. Configure custom OAuth2 access-token response client / authorization request customizers adding `resource` per grant.
3. Use an OAuth library/token manager compatible with your Authorization Server, then wire Bearer tokens via the transport hook.

Always verify the **Resource Server accepts the token for the right audience**, rather than merely checking that some access token string was returned.

### 10.4. Which Requests Need Bearer Tokens?

If the Server requires HTTP authentication, all protected MCP HTTP requests must flow through the appropriate transport auth policy: initialize/discovery/tool-call requests, associated GET/SSE streams, or session termination if used by the transport. Do not attach tokens only to `tools/call` while forgetting other requests.

Some discovery requests to well-known endpoints may not require tokens; do not send bearer tokens to those URLs without valid reason and policy. **Never share a single HTTP client carrying a fixed Authorization header for both the Resource Server and external discovery URLs**.

## 11. Handling `401`: Missing, Expired, or Rejected Tokens

An HTTP `401 Unauthorized` indicates authentication was not satisfied, optionally accompanied by `WWW-Authenticate`.

| Situation | Possible Cause | Client Behavior |
| --- | --- | --- |
| No bearer token | OAuth grant not yet run / header unattached. | Run discovery/authorization flow; never keep sending anonymous tool calls. |
| Token expired | `exp` passed or clock skew. | Refresh or request a new token via appropriate grant. |
| Token revoked | Logout, admin revocation, or policy change. | Evict rejected token; re-authorize when required. |
| Wrong audience/resource | Token belongs to another Server. | Do not retry with the same token; request for the right resource. |
| Wrong issuer or signature | Untrusted AS, JWT/opaque validation failure. | Check AS and Resource Server config; never disable validation. |
| Missing client registration | Client rejected by AS. | Register client properly or report misconfiguration. |
| Untrusted discovery/challenge | Resource Server advertises unapproved metadata. | Reject; never send secrets externally. |

### 11.1. Never Retry Infinitely

A straightforward policy:

1. Send a currently valid token.
2. On `401`, check whether the token likely expired/was revoked and inspect valid challenges.
3. Attempt token re-issuance **up to a strict cap** (e.g., once for a safe read operation).
4. If still `401`, stop and report authentication failure / require user re-login.

**Never obtain a fresh token and automatically replay every write tool.** If the prior request reached the Server and caused side effects before the connection broke, retrying can duplicate operations.

### 11.2. Error Semantics Across Transport and MCP

```text
HTTP 401
    → HTTP auth gate rejected or requires authorization

HTTP 200 + JSON-RPC error
    → MCP request was processed but hit a protocol/logic error

tools/call result.isError = true
    → tool reported an execution/business error
```

Do not lump all three into "tool does not exist." If the Client receives `401` before handshake, investigate OAuth/HTTP; if handshake succeeded and `tools/call` returns a business error, inspect scopes/objects/tool logic.

## 12. Handling `403` and Insufficient Permissions

HTTP `403 Forbidden` indicates the Server understood the request but forbids the action. With OAuth bearer tokens, `WWW-Authenticate` may sometimes carry `error="insufficient_scope"` and a suggested `scope` per profile/Server.

Example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
```

**Never automatically request broader scopes** just because the Server returned an elevated requirement. A model reading error text and proposing `orders.admin` has no authority to decide privilege escalation.

Proper workflow:

- Check the called tool against the Host's allowlist.
- Verify whether the user/service is allowed to request that permission.
- If step-up authorization/consent is needed, route through an explicit Host-and-user flow.
- If the permission is disallowed, keep the denial.
- Never fall back to a Host admin token "just to finish the task."

### 12.1. 403 Is Not Always Missing Scope

Even with `orders.read`, the Server can still return `403` because the user does not own order `OD-104`, belongs to a different tenant, or is blocked by business policy. Requesting new scopes may **not resolve it**.

Give the end user a clear message: "You do not have permission to view this order," without leaking owner names, token claims, or cross-tenant data.

### 12.2. Error Boundaries and Logs

Logs should record:

```text
connectionId=orders-prod
operation=tools/call
tool=orders_get_status
httpStatus=403
authCategory=insufficient_scope_or_policy
requestId=...
principalRef=<redacted>
```

Never log raw `Authorization` headers, refresh tokens, authorization codes, client secrets, or JWT payloads containing PII.

## 13. Refresh Token Rotation, Concurrency, and Caching

In a Host serving concurrent requests, dozens of tool calls might simultaneously detect that a token is about to expire. If every request fires a refresh using the **same refresh token**, an Authorization Server enforcing rotation can invalidate the trailing calls, causing `invalid_grant` errors or suspected token reuse.

### 13.1. Coordinating Refresh per Identity

```mermaid
flowchart TD
    A["Concurrent MCP requests"] --> B["Token cache key<br/>issuer + client + principal + resource + scope"]
    B --> C{"Token valid<br/>outside expiry skew?"}
    C -->|"Yes"| D["Use current access token"]
    C -->|"No"| E{"Refresh already<br/>in flight for key?"}
    E -->|"Yes"| F["Await shared refresh result"]
    E -->|"No"| G["Single controlled refresh/re-authorize"]
    G --> H{"Succeeded?"}
    H -->|"Yes"| I["Atomically update new access + refresh token"]
    H -->|"No"| J["Evict bad token / reauth required"]
    F --> I
    I --> D
```

"Single-flight refresh" is an **illustrative synchronization strategy**. Across multiple Host instances, in-JVM locks **are not enough**; distributed storage/locking or a concurrency-safe token manager may be needed.

### 13.2. Refresh Token Rotation

When the AS issues a new refresh token on every refresh:

1. Persist the **new access token and new refresh token** as one consistent atomic update.
2. Never reuse the old refresh token.
3. Protect stored credentials using encryption/secret access controls per policy.
4. Handle crashes occurring after AS rotation before Host persistence completes.
5. On `invalid_grant`, never keep retrying the old refresh token; transition to re-authorization when needed.

### 13.3. Never Share Caches Across Principals/Tenants

Suppose a Host serves:

```text
User A (tenant A) -> orders-prod
User B (tenant B) -> orders-prod
Service Account  -> inventory-prod
```

Never keep a single global variable:

```java
// Anti-example: sharing one token across everyone and every MCP Server.
static String currentAccessToken;
```

Tokens must remain scoped to their exact authorization context, and the application must evict caches on logout, credential change, or revocation per policy.

### 13.4. Token Lifetime and Clocks

Evaluate expiration against a trustworthy time source/`Clock` that tests can mock. Never use time values from prompts or model outputs to judge expiry; the model can guess wrong times or repeat spoofed timestamps.

## 14. Multi-Server: One Host, Multiple Issuers, Scopes, and Tokens

A Spring AI Host may connect concurrently to:

```text
orders-prod     -> Orders MCP HTTP     -> AS company-auth -> orders.read
inventory-prod  -> Inventory MCP HTTP  -> AS company-auth -> inventory.read
policy-prod     -> Policy MCP HTTP     -> AS policy-auth  -> policy.read
local-files     -> Filesystem MCP STDIO (does not use HTTP OAuth)
```

An explicit policy table:

| Connection | Transport | Issuer/AS | Resource/Audience | Minimum Scope | Principal |
| --- | --- | --- | --- | --- | --- |
| `orders-prod` | Streamable HTTP | `company-auth` | Orders MCP | `orders.read` | User token or service per design. |
| `inventory-prod` | Streamable HTTP | `company-auth` | Inventory MCP | `inventory.read` | Service/user per permissions. |
| `policy-prod` | Streamable HTTP | `policy-auth` | Policy MCP | `policy.read` | Permitted principal. |
| `local-files` | STDIO | No HTTP OAuth | File workspace | OS/filesystem policy | Process/workspace scope. |

**Even with the same issuer**, an Orders token may fail Inventory's audience check. Never share tokens simply because URLs share a domain name or use the same client ID.

### 14.1. Host-Side Mapping

```text
McpConnectionAuthRegistry:
    orders-prod:
        mcpEndpoint = "https://orders-mcp.example.internal/mcp"
        oauthRegistration = "orders-mcp"
        allowedIssuer = "https://login.example.internal"
        expectedResource = "https://orders-mcp.example.internal/mcp"
        allowedScopes = ["orders.read"]

    inventory-prod:
        mcpEndpoint = "https://inventory-mcp.example.internal/mcp"
        oauthRegistration = "inventory-mcp"
        allowedIssuer = "https://login.example.internal"
        expectedResource = "https://inventory-mcp.example.internal/mcp"
        allowedScopes = ["inventory.read"]
```

This is a **design manifest**, not standard Spring AI YAML property syntax. Use a trusted registry and verify endpoints after redirects so bearer tokens never go to rogue hosts.

### 14.2. Token Scope Does Not Equal Tool Catalog

`tools/list` may advertise `orders_cancel_order`, yet an `orders.read` token must not execute it. The Host should **filter ToolCallbacks** before passing them to `ChatClient`, and the MCP Server still enforces scopes on `tools/call`.

Never "fix" `403` errors by requesting `orders.write` for every Host. Least privilege is core security design.

## 15. Safe Refresh/Retry for Side-Effecting Tools

A tricky scenario:

```text
T0: Client sends tools/call create_refund with Bearer token
T1: Server authenticates and creates the refund request
T2: HTTP connection drops before Client receives the response
T3: Client assumes token expired and prepares to resend
```

At T3, the Client **cannot be sure** the previous request did not execute. Blindly retrying the write operation could create a duplicate refund.

### 15.1. Operation Classification

| Operation | Retry After Pre-Execution 401 | Retry After Timeout/Disconnect with Unknown Outcome |
| --- | --- | --- |
| `orders_get_status` (read) | May refresh token and retry with cap if policy permits. | Usually safe to retry within limits/timeouts. |
| `policy_search` (read) | May retry, accounting for quota and fresh data. | Bounded retries usually safe. |
| `support_create_ticket` (write) | Only if verified unexecuted or idempotency applies. | Never blind-retry; require idempotency key/reconciliation. |
| `orders_cancel_order` (write) | Must honor permission/confirmation checks. | Query transaction state; never blindly issue a second cancel. |

A `401` returned by an auth filter before execution generally avoids side effects; in distributed systems, however, proxies, retries, and failure paths mean applications need an explicit **replay-safety** policy rather than a blind retry interceptor on all HTTP requests.

### 15.2. Idempotency Is Not Provided by OAuth Automatically

OAuth only handles authentication/authorization. Preventing duplicate writes is a **business/API responsibility**. When the Server supports idempotency keys, generate a stable ID per valid request, track state, and reconcile against the source system. Never treat JWT `jti` or JSON-RPC `id` automatically as a transaction idempotency key.

## 16. Protecting HTTP Transport and Secrets

### 16.1. HTTPS and Redirect Control

An access token is a Bearer credential: anyone holding a valid token can try using it until expiry/revocation. Therefore:

- Use HTTPS/TLS and verify certificates/hostnames.
- Never disable certificate validation to bypass staging/production errors.
- Never send Bearer tokens to another host during unapproved redirects.
- Never place tokens in URLs, query strings, inappropriate cookies, or model inputs.
- Separate the HTTP client used for OAuth metadata/token endpoints from the Bearer-authenticated HTTP client talking to the MCP Resource Server where needed.

### 16.2. Never Store Tokens in Transcripts

Anti-example:

```text
System prompt: "Your current MCP token is eyJ..."
Tool argument: {"accessToken":"eyJ..."}
Assistant answer: "For debugging, here is your Bearer token..."
```

Tokens are not conversational data. Keep them inside the auth/transport layer with the shortest practical lifetime.

### 16.3. Logging and Observability

**Safe to log:** connection ID, vetted token issuer, client registration, grant type, filtered scopes, time until expiry, `401/403` error category, refresh latency, request/trace ID.

**Never log:** real access/refresh tokens, client secrets, authorization codes, PKCE verifiers, full sensitive headers, or PII inside claims.

In tracing and exception logs, configure redaction for `Authorization`, `Cookie`, `Set-Cookie`, and sensitive query/form parameters before emitting logs.

### 16.4. Rotation and Revocation

When rotating client secrets/certificates, coordinate changes between Host and Authorization Server to avoid downtime. On logout or suspected compromise:

1. Revoke/delete the authorized client per permissions and policy.
2. Evict the token from corresponding caches.
3. Verify AS revocation support and remaining lifetime of already-issued tokens.
4. Stop advertising sensitive tools to users who no longer hold permissions.
5. Verify the Server rejects revoked tokens under its active verification mechanism.

Never assume removing a token from Host memory **automatically revokes issued JWTs** across every MCP Server; that depends on AS/RS policies, TTLs, and revocation/introspection.

## 17. Common Spring AI / OAuth Configuration Pitfalls

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| MCP HTTP returns `401` right at initialize | Bearer not attached to transport; token expired. | Inspect HTTP request hook and token manager. |
| OAuth registration exists but requests lack header | Spring Security OAuth2 Client present but not wired to transport. | Verify transport actually invokes token supplier/interceptor. |
| `invalid_client` from token endpoint | Wrong client ID/secret or auth method. | Check registration, secret rotation, AS auth method. |
| `unauthorized_client` or `unsupported_grant_type` | AS disallows the active grant. | Do not guess another grant; align Client and AS config. |
| `invalid_scope` | Requested unapproved scope. | Request only scopes permitted for use case; check AS policy. |
| Token exists but MCP Server returns 401 | Wrong audience, issuer, signature/opaque introspection, or revoked token. | Compare resource, issuer, AS, and RS validation. |
| MCP Server returns `403 insufficient_scope` | Missing scope permission. | Check policy; consented step-up if valid. |
| MCP Server returns 403 despite right scope | Lacks permission for specific order/tenant. | Check server object-level authorization. |
| Refresh returns `invalid_grant` | Refresh token expired, revoked, or rotation race. | Stop retrying old token; re-authorize. |
| Concurrent requests all refresh at once | Missing single-flight/locking. | Coordinate by token cache key and storage. |
| User A's token hits User B's request | Cache key omits principal/tenant. | Isolate authorized clients and request contexts. |
| Orders token sent to Inventory | Reused HTTP client/connection across audiences. | Map resource/registration per connection. |
| Token sent on redirect to another host | HTTP client follows redirects with auth headers. | Check redirect policy and allowed targets. |
| JSON-RPC error with HTTP 200 | MCP protocol/business error, not necessarily OAuth. | Inspect body, `error`, and `isError`. |
| STDIO Server sees no OAuth header | STDIO is not HTTP. | Define process auth or separate downstream OAuth. |
| Tokens expire unexpectedly fast | Clock skew, very short TTL, or broken token cache. | Check issuer expiry/clock and refresh margin. |
| Client keeps prompting user to log in | Non-persistent authorized-client store or no refresh token. | Check grant, refresh policy, and session persistence. |
| Only connects with TLS validation disabled | Wrong truststore/CA, hostname, or cert chain. | Fix TLS/trust config properly; never disable checks. |

### 17.1. Classify Errors Before Fixing

```mermaid
flowchart TD
    R["MCP request failed"] --> H{"HTTP response?"}
    H -->|"401"| A["Missing/expired/bad token<br/>OAuth discovery/refresh"]
    H -->|"403"| B["Missing scope or business permission"]
    H -->|"200 + JSON-RPC error"| C["Protocol/handler error"]
    H -->|"200 + tools/call isError"| D["Tool/business error"]
    H -->|"Timeout / connection lost"| E["Network/lifecycle/replay-safety"]
    A --> F["Check issuer, audience,<br/>grant, auth header"]
    B --> G["Check scope + object<br/>never self-escalate"]
    C --> I["Check MCP contract"]
    D --> J["Check tool arguments and Server"]
    E --> K["Cap retries, idempotency"]
```

## 18. Testing Client-Side OAuth Without Live Tokens

A solid test suite separates **token acquisition**, **transport injection**, and **MCP tool behavior**.

### 18.1. Token Manager Unit Tests

Using a fake OAuth token endpoint / authorized-client service:

1. No token → acquires token for the matching registration.
2. Unexpired token → reused within the same auth context.
3. Token nearing expiry → refreshed or re-acquired per grant.
4. `client_credentials` without refresh token → requests a new access token.
5. Authorization Code with refresh token → refreshes per AS policy.
6. Refresh token rotation → persists new token pair and never reuses old token.
7. Refresh returns `invalid_grant` → signals re-authorization required without infinite loops.
8. Two principals/tenants → never share an authorized client.
9. Two resource audiences → Orders token is never used for Inventory.
10. High concurrency → does not trigger a refresh storm.

### 18.2. Transport Adapter Tests

Using a mock HTTP MCP Server:

```text
Given OAuth token manager returns DEMO_TOKEN_1
When  MCP Client sends initialize / tools/list / tools/call
Then  requests to approved MCP endpoint include:
      Authorization: Bearer DEMO_TOKEN_1

When  discovery redirects to an unapproved host
Then  token and client secret are NOT sent there
```

This is a test specification, not Java method names. Never print real tokens in CI reports; use valueless fixture strings.

### 18.3. Testing 401/403

| ID | Mock Setup | Expected |
| --- | --- | --- |
| T01 | Request lacks Authorization; RS returns `401`. | Starts token acquisition flow if supported by policy/SDK. |
| T02 | Token expired; refresh succeeds. | Sends new token; drops old token. |
| T03 | Refresh token revoked; AS returns `invalid_grant`. | Stops refresh; requires reauth. |
| T04 | RS returns 401 even with new token. | No infinite retry; inspect issuer/audience. |
| T05 | RS returns `403 insufficient_scope`. | Never self-escalates to admin permissions. |
| T06 | RS returns 403 because order belongs to another tenant. | Leaks no data; does not bypass via service token. |
| T07 | Token has right scope but wrong audience. | RS rejects; Host requests for exact resource. |
| T08 | AS metadata points to rogue host. | Trust policy blocks SSRF and credential leak. |
| T09 | MCP Server returns JSON-RPC error (HTTP 200). | Does not trigger token refresh at wrong layer. |
| T10 | `tools/call` returns `isError:true`. | Handled as business error; no re-login. |
| T11 | Missing bearer on protected streaming/SSE request. | Caught and authenticated along transport flow. |
| T12 | User logs out. | Evicts user's token cache without dropping other users' tokens. |
| T13 | Multiple concurrent refresh requests. | Verified single valid refresh per key or coordinated locking. |
| T14 | Token rotation succeeds then Host crashes. | Detects lost refresh token; recovers/re-authorizes safely. |
| T15 | Write tool times out after request. | No blind retry; reconciles/uses idempotency. |
| T16 | Client secret accidentally logged. | Redaction/CI test catches and blocks release. |
| T17 | Two MCP Servers share AS but have distinct resources. | Tokens never cross servers. |
| T18 | Unverified user principal. | Never spoofs identity from model-generated parameters. |
| T19 | STDIO Server uses downstream OAuth. | Separates process auth from downstream API auth; no HTTP auth on stdin. |
| T20 | Bad TLS certificate / host redirect. | Connection fails securely without disabling TLS verification. |

### 18.4. Integration Tests with Spring AI MCP Client

Once unit tests are solid, run in an isolated environment:

1. Start a mock HTTP MCP Server with `/mcp` and an auth filter.
2. Run a mock Authorization Server with token endpoint and profile-matching metadata.
3. Configure `ClientRegistration` and matching token manager.
4. Wire the token supplier/interceptor into the actual MCP HTTP transport.
5. Verify `initialize` receives the Bearer token where required.
6. Test `tools/list` and `tools/call` after handshake.
7. Simulate token expiry and RS `401`, observing safe refresh/retry.
8. Simulate `403` and ensure Host never self-grants out-of-policy scopes.
9. Close the MCP Client and verify no unexpected connections, sessions, or tokens remain.

Specifically inspect **actual wire requests** from your Spring AI version's transport, because running Spring Security beans alone does not prove OAuth is wired into the MCP transport.

### 18.5. End-to-End `ChatClient` Tests

When `ToolCallbackProvider` supplies `orders_get_status` to `ChatClient`:

- Send a fixture prompt ("Has order OD-104 been delivered yet?").
- Observe the **real tool call**, confirming the Server receives the right bearer token and principal.
- Verify no tokens appear in model prompts, tool arguments, or answers.
- When the Server returns 401/403, `ChatClient` must not fabricate delivery statuses.
- When a user lacks permission, the Host must not serve data from another user's cache.
- If the Server disconnects mid-call, answer "unable to verify" instead of guessing.

## 19. Lab: Securing an Orders MCP Client with OAuth

**Context:** A Spring AI Host powers an order-tracking assistant. The Orders MCP Server runs over **Streamable HTTP** at:

```text
https://orders-mcp.example.internal/mcp
```

Demo Authorization Server:

```text
https://login.example.internal
```

Read-only tool:

```text
orders_get_status(orderId: string)
```

**All domains, tokens, and data in this lab are illustrative.** Never call live systems or use production secrets.

### 19.1. Implementation Requirements

**Step 1 — Choose identity model:** For a service-to-service demo, select `client_credentials` if your mock AS supports it. State clearly that this is an application token, not an end-user identity.

**Step 2 — Define trust policy:** Accept only issuer `login.example.internal`, resource `orders-mcp`, and scope `orders.read`. Reject metadata pointing to unknown issuers.

**Step 3 — Configure OAuth2 Client:** Use `spring.security.oauth2.client.registration.orders-mcp`, supplying client ID/secret via environment variables. Never commit secrets to the repo.

**Step 4 — Create token manager:** Use a Spring Security `OAuth2AuthorizedClientManager` suited for backend services or an equivalent OAuth implementation handling expiry, retries, and storage explicitly.

**Step 5 — Wire tokens to HTTP transport:** Using the API supported by your actual Spring AI MCP SDK version, ensure MCP requests to `orders-prod` carry `Authorization: Bearer <token>`, with no tokens inside JSON-RPC bodies.

**Step 6 — Connect MCP:** Test `initialize`, `tools/list`, and `tools/call`. Verify tool callbacks selected for `ChatClient` and confirm the Server enforces scope/order ownership.

**Step 7 — Simulate expiry:** Expire tokens after a short interval; observe the Client acquiring a fresh access token without triggering concurrent refresh storms.

**Step 8 — Simulate permission denial:** Return `403 insufficient_scope` and attempt reading a cross-tenant order. Host must report rejection without self-escalating scopes.

**Step 9 — Simulate discovery attack:** Have the Server return `WWW-Authenticate` with resource metadata pointing to an unknown endpoint. Client must not send secrets/tokens to unapproved hosts.

**Step 10 — Simulate multiple Servers:** Add an Inventory MCP Server with distinct resource/audience/scopes. Verify Orders Bearer tokens are never sent to Inventory.

**Step 11 — Simulate write requests:** Add a test ticket-creation tool and sever the connection after the Server writes successfully. Prove the retry policy does not create duplicate records.

**Step 12 — Check logs and cleanup:** Ensure no bearer/refresh tokens are logged, evict principal tokens on logout, and close transports/sessions cleanly.

### 19.2. Completion Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Right transport identified | OAuth wired to MCP HTTP, not confused with STDIO. |
| AS discovery | Issuer/resource metadata verified per trust policy. |
| Right grant for principal | Service tokens for services; user-delegated tokens when per-user rights apply. |
| Properly scoped tokens | Resource/audience and scopes match target Server. |
| MCP connectivity | `initialize`, `tools/list`, `tools/call` run over Bearer auth. |
| Token lifecycle | Expiry/skew, refresh, or re-authorization works and is bounded. |
| Rotation/concurrency | No reuse of old refresh tokens or cross-request token leaks. |
| 401/403 handling | Properly classified; no self-escalation or infinite retries. |
| Write-tool safety | Idempotency/reconciliation checked before retrying unknown outcomes. |
| No secret leakage | Tokens/secrets absent from prompts, JSON-RPC arguments, URLs, and logs. |
| Multi-tenant | Users/tenants never share out-of-scope tokens. |
| Testing | Unit + mock HTTP + MCP integration + `ChatClient` end-to-end tests. |

## 20. Self-Check Questions

**1. Does simply adding `spring.security.oauth2.client.registration.*` make Spring AI MCP Client send Bearer tokens automatically?**

Not by default. Spring Security manages tokens, but you must verify the **MCP SDK's HTTP transport** is wired to a matching token supplier/interceptor for your version.

**2. Where are access tokens and refresh tokens sent?**

Access tokens go in `Authorization: Bearer` to the **target MCP Resource Server**. Refresh tokens go to the **Authorization Server's token endpoint** to obtain new access tokens—never to the MCP Server or the model.

**3. Does Client Credentials always issue a refresh token?**

No. It normally acquires a fresh access token via `client_credentials` when nearing expiry. Refresh tokens are used only when actually issued and permitted by the grant/AS.

**4. Does a token with `orders.read` prove the user can read every order?**

No. The Server must still verify principal, tenant, ownership, and object-level business policies.

**5. Can an Orders token be used on Inventory if both Servers share an Authorization Server?**

Not by default. Tokens must match the exact **resource/audience** and scopes; never pass tokens across MCP Servers lacking explicit authorization.

**6. On receiving HTTP 401, should the Client retry infinitely with the old token?**

No. Inspect auth challenges/expiry, re-acquire a valid token per policy, cap retries, and stop if still rejected.

**7. On HTTP 403 `insufficient_scope`, can the model request admin permissions and retry?**

No. Scope escalation requires Host policy, user/service eligibility, and often explicit consent; the model has no authority to elevate privileges.

**8. Why are `state` and PKCE needed in the Authorization Code flow?**

`state` binds authorization responses to the originating request; PKCE binds the authorization code to the initiating Client, reducing interception/replay risks. They do not replace Resource Server token verification.

**9. Is `isError: true` from `tools/call` equivalent to HTTP 401?**

No. `isError` reports tool execution errors at the MCP layer, whereas HTTP 401 is a transport authentication error. Remediation differs.

**10. Why can refresh token rotation fail under concurrent requests?**

Multiple requests may reuse the old refresh token after the AS issued a new one and invalidated the old one. Coordinate refreshes per identity/cache key and update tokens atomically where possible.

**11. Does evicting a token from the Host's cache immediately invalidate it on all Servers?**

No. Real revocation depends on the Authorization Server, Resource Server, token lifetime, and revocation/introspection mechanisms. Cache eviction only removes the token from the Host.

**12. Why must HTTPS validation never be disabled to fix MCP connection errors?**

Because bearer tokens can be exposed to rogue endpoints or MITM attackers. Fix the certificate chain, truststore, or endpoint config instead of disabling checks.

**13. If a write tool times out and token refresh succeeds, should it immediately call the write tool again?**

Not by default. The initial call may already have produced side effects. Require idempotency keys, transaction reconciliation, and a safe retry policy.

**14. When an MCP Server runs over STDIO, where do OAuth Bearer headers go?**

There are no HTTP Bearer headers on stdin/stdout. If the STDIO program uses OAuth to call downstream APIs, that is a **separate downstream auth layer**, not HTTP OAuth transport between MCP Client and Server.

---

**Key Takeaway:** Configuring OAuth for a Spring AI MCP Client is **a full lifecycle**, not just a Bearer string: **identify trusted MCP Servers → discover and verify Authorization Servers → choose grants per principal → acquire tokens with exact issuer/resource/scopes → attach tokens to HTTP transport → manage expiry/refresh/rotation → classify 401/403 and safe retries → revoke, evict caches, and test**. `ToolCallbackProvider` lets `ChatClient` invoke MCP tools, but **does not grant permissions**; tokens must stay tightly scoped, and the MCP Server must still authenticate and authorize every tool and resource per principal and business policy.
