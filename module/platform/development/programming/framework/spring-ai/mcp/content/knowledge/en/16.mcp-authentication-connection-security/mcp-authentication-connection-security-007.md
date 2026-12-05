# Evaluating Internal API Keys and Their Limits Compared to the MCP Authorization Standard

## Learning Objectives

In the **MCP Authentication and Connection Security** chapter of the **SPRING_AI_MCP** module, this lesson focuses on a common architectural decision: **should an internal API key be used to protect an MCP Server, and what is that mechanism missing compared to MCP's HTTP authorization flow?**

After this lesson, you can:

- Distinguish **authenticating a connection**, **authorizing an MCP client**, **authorizing an end user**, and **checking permissions per operation and data object**.
- Explain when an **internal API key** can serve as a temporary measure in a trusted environment and why it does not fulfill MCP's OAuth authorization contract.
- Describe key components of MCP HTTP authorization: **OAuth-based authorization**, **Protected Resource Metadata**, **Authorization Server Metadata**, **Bearer tokens**, **scopes**, **audience/resource**, and token lifecycle.
- Define responsibility boundaries across **Spring AI MCP Client**, **MCP Server**, **authorization server**, **API gateway/Spring Security**, and **business services**.
- Recognize risks of **token passthrough, shared keys, missing user identity, wrong-audience tokens, key exposure in URLs/logs, and cross-tenant tool calls**.
- Design connection controls tailored to **Streamable HTTP**, **legacy HTTP+SSE**, and **STDIO**, without misapplying HTTP OAuth to every transport.
- Plan internal environment protections, migration from API keys to standard authorization, and testing for error and insufficient-permission cases.

The running example is an **orders MCP Server** exposing `get_order_status` and `cancel_order` to a Spring AI `ChatClient` application. In initial testing, the host sends an `X-API-Key` header. When scaling to multiple applications, multiple users, and multi-tenant data, the organization needs a complete authorization model.

> **Version note:** MCP spans different specification versions and HTTP authorization requirements have evolved over time. This lesson covers principles and components commonly found in OAuth-based MCP authorization. When implementing, cross-check the negotiated MCP version, its authorization specification, your authorization server docs, and the actual Spring AI/MCP Java SDK APIs in use. Example URLs, scopes, tokens, and Java configurations are **illustrative**, not claimed to work unchanged across every version or specific system.

## 1. Practical Problem: One Shared API Key Across the Organization

Suppose an order-support application connects to an MCP Server over HTTPS:

```text
Spring AI ChatClient / MCP Client
    → HTTPS POST /mcp
    → MCP Server orders
    → OrderService / database
```

Early on, two development teams agree on a shared secret:

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
X-API-Key: <internal-secret>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

If the gateway accepts this key, the host can call `tools/list` and then `tools/call`. This model can **authenticate the application holding the key**, but cannot answer:

- Who is the end user of `ChatClient`?
- Which tenant's orders is the caller allowed to view?
- Does the caller have read-only rights or also cancellation rights?
- Is the credential dedicated to the orders MCP Server or shared with another API?
- If the key leaks, how do you revoke one client without breaking all other clients?
- Can another application use the same key to call `cancel_order` even though it was only granted lookup access?

**A valid API key does not mean a business request is permitted.** Moreover, a bilaterally agreed `X-API-Key` header is **a custom mechanism**, not OAuth-compliant MCP HTTP Authorization.

### Four Security Questions to Answer Separately

| Layer | Question | Example with Orders MCP Server |
| --- | --- | --- |
| **Authentication** | Who/which application is calling? | Credential comes from a registered host or valid token. |
| **Client authorization** | Which capabilities may the client use? | Client may only read orders, not cancel orders. |
| **End-user identity/delegation** | Which user authorized the client to access which data? | Support staff may read orders in their assigned region. |
| **Business authorization (object-level)** | Is this specific order within the caller's allowed scope? | `ORD-1001` belongs to the caller's tenant and is not operation-locked. |

The last layer must always be checked in the **business service**, even when a token, session, or API key has already been accepted at the gateway.

## 2. What Is an Internal API Key and What Does It Prove?

An **API key** is typically a high-entropy secret string issued to an application or service. The client sends the key in a header; the server/gateway compares it against an active key list or hashed key store to identify **the client identity** and its associated policy.

A custom implementation might use:

```http
X-API-Key: <random-high-entropy-secret>
```

Or a legacy system might place the key in a different header. **The header name does not determine security strength**: the core issues lie in key lifecycle, represented identity, permission scope, and where authorization is enforced.

### What an API Key Can Do Well

- Identify an **internal service/client** when each client owns a distinct key.
- Act as a simple access-control gate for an endpoint inside an **already protected network**.
- Support revoking a specific key if a registry tracks `keyId`/owner and supports revocation.
- Support per-client quotas/rate limits when the gateway binds metadata to the key.
- Serve temporarily in a **service-to-service** model with few callers, static permissions, and no OAuth delegation needs.

### What an API Key Does Not Provide Out of the Box

| Need | Simple API Key | What Must Be Added |
| --- | --- | --- |
| Distinguishing individual end users | Usually **no**, especially with shared keys. | Caller authentication, delegated identity, or verified policy server. |
| Scoping rights by resource/operation | Not inherent in a raw key string. | Scopes/roles registry and object-level authorization. |
| Short credential lifetimes | Keys are typically long-lived. | Expiration, rotation, revocation, and leak detection. |
| User consenting to a third-party app | No standard consent flow. | Appropriate authorization flow such as OAuth. |
| Standard authorization server discovery | No. | Metadata/discovery per the MCP HTTP authorization contract. |
| Binding tokens to a resource server | Not by default. | Audience/resource validation or verified equivalent policy. |
| Interoperating with external MCP Clients | Only if clients know the custom convention. | MCP/OAuth-compatible HTTP authorization mechanism. |
| Identifying exact permitted operations | Cannot be inferred from the key alone. | Per-tool and per-object authorization on the MCP Server. |

**A per-client API key with scopes, expiration, and rotation is far safer than a shared key.** Yet even with those measures added, it remains a **custom protocol** if it does not implement the OAuth/metadata flow standard MCP clients expect.

## 3. How Internal API Keys Differ from the "MCP Authorization Standard"

MCP carries JSON-RPC messages over a transport. For **HTTP transports**, authorization in modern MCP specifications builds on **OAuth 2.x/OAuth 2.1** mechanisms and related metadata standards.

Conceptual components:

- **MCP Client**: application wanting access to an MCP Server; may represent a user or a service.
- **MCP Server**: typically acts as an **OAuth protected resource / resource server** over HTTP.
- **Authorization Server (AS)**: party that authenticates and issues access tokens; may be an identity provider independent of the MCP Server.
- **Resource owner / principal**: party authorized to grant access, depending on grant and application.
- **Access token**: credential for accessing the resource server, with bounded lifetime and scope.
- **Scope**: a way of expressing granted permissions; **does not replace object-level policy**.
- **Resource indicator / audience**: binds the token to the intended resource server, preventing reuse of tokens issued for other APIs.

### Not Every MCP Transport Applies the Same OAuth Requirement

| Transport / Scenario | Primary Protection | What to Avoid |
| --- | --- | --- |
| **Streamable HTTP** over network | TLS, OAuth-based HTTP authorization when implemented per spec, token checks, business permissions. | Trusting only `sessionId` or an organization-wide shared API key. |
| **Legacy HTTP+SSE** | Protect both GET SSE and POST message endpoints with consistent principal/credentials; check version compatibility. | Authenticating GET while leaving POST open, or vice versa. |
| **STDIO** with local process | Process permissions, sandbox, runtime environment, filesystem, and secret injection. | Assuming STDIO processes automatically know end-user identity or speak HTTP OAuth. |
| **Internal service with per-client API key** | Secret management, mTLS/TLS, allowlists, internal scopes, rotation, auditing. | Calling it standard OAuth/MCP authorization when metadata/token flows are absent. |

**Balance point:** MCP does not force local apps to run OAuth over STDIO. Conversely, **being able to call HTTP MCP with a homegrown header does not prove compliance with the standard authorization contract for OAuth-capable clients**.

### Separating Connection Authentication from Execution Authorization

Suppose the MCP Client sends a valid bearer token and the MCP Server advertises:

```json
{
  "name": "cancel_order",
  "description": "Cancel order according to business conditions",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" }
    },
    "required": ["orderId"]
  }
}
```

A valid token is only a **necessary condition**. The service must still verify `order:cancel` (or equivalent permission), rights on `ORD-1001`, order status, and confirmation rules. **`tools/list` is not a list of operations the caller is automatically permitted to run**; the server/host may filter it to shrink surface area, yet execution-time checks remain mandatory.

## 4. Roles in the HTTP MCP Authorization Flow

```mermaid
flowchart LR
    U["User / service principal"] --> H["Host / Spring AI MCP Client"]
    H -->|"Discover resource + AS metadata"| M["MCP protected resource"]
    H -->|"Authorization request / token request"| A["Authorization Server"]
    A -->|"Access token for MCP resource"| H
    H -->|"HTTPS Authorization: Bearer"| M
    M --> V["Token validation<br/>issuer, audience, expiry, scopes"]
    V --> S["MCP tools/resources/prompts"]
    S --> B["Service checking tenant and object permissions"]
```

In the typical model:

1. The MCP Client discovers information about the **protected resource** it wants to call.
2. The Client identifies the matching **authorization server** from metadata per security rules and protocol version.
3. The Client runs an appropriate OAuth flow to obtain an access token, such as **Authorization Code + PKCE** when an interactive user is present.
4. The token is issued **for that exact protected resource**, with allowed scopes.
5. The Client sends the token via the **`Authorization: Bearer ...`** header when calling the MCP HTTP endpoint.
6. The MCP Server/resource server **verifies the token itself** and maps it to the request's principal/permissions.
7. `tools/call`, `resources/read`, or `prompts/get` handlers check business permissions before accessing data or performing actions.

**Not every request re-opens a login screen.** The Client can manage tokens within their valid lifetime and refresh/re-authorize per supported mechanisms. Conversely, **the lifetime of an MCP HTTP session must never be equated with access token lifetime**: an active session does not keep an expired token valid.

### OAuth Is an Authorization Framework, Not a Mandate for User Consent UI Everywhere

In some machine-to-machine services, an **appropriate grant for service identity** can be used if supported by the authorization server and deployment policy. When end users are present and a third party accesses data on their behalf, interactive flows and user consent become vital.

Never summarize "OAuth = always pop open a browser" or "OAuth automatically protects every database row." **Grants, consent, client authentication, token audience, and object-level authorization are distinct pieces** that must be designed per use case.

## 5. Protected Resource Metadata: Server Publishes Where to Request Access

A major difference between homegrown API keys and standard authorization is **discoverability**. Instead of asking integrators to manually copy an `X-API-Key`, MCP HTTP authorization can use **OAuth Protected Resource Metadata** per **RFC 9728** so clients learn which resource is protected and which authorization servers are advertised.

Illustrative metadata response (URL and paths depend on server):

```http
GET /.well-known/oauth-protected-resource HTTP/1.1
Host: mcp.orders.example
Accept: application/json
```

```json
{
  "resource": "https://mcp.orders.example/mcp",
  "authorization_servers": [
    "https://id.example"
  ],
  "scopes_supported": [
    "mcp.tools.read",
    "mcp.tools.write"
  ]
}
```

Key fields:

| Field | Role |
| --- | --- |
| `resource` | Identifier of the protected resource the client wants to access. |
| `authorization_servers` | List of AS instances able to issue tokens for the resource. |
| `scopes_supported` | Hint of scopes supported by the resource, if published. |

**Do not assume a single `/.well-known/oauth-protected-resource` path works for every deployment.** RFC 9728 and MCP version rules may require path-based well-known variants matching the resource URI; gateways and reverse proxies must be configured accurately. More importantly, clients must be able to discover valid metadata **without sending credentials to arbitrary URLs from untrusted sources**.

### WWW-Authenticate When Credentials Are Missing or Insufficient

An unauthenticated request to a protected resource may receive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.orders.example/.well-known/oauth-protected-resource"
```

This illustrates how the resource server directs clients to discover metadata. Other `WWW-Authenticate` parameters such as `error`, `scope`, and insufficient-permission challenges depend on the standard/version and scenario.

**Distinguish status codes:**

- `401 Unauthorized` typically indicates missing, invalid, or expired credentials.
- `403 Forbidden` typically indicates an authenticated identity lacking policy permission.
- JSON-RPC errors from `tools/call` may reflect validation or business failures **after HTTP authentication has passed**.

A bad API key is not automatically "fixed" by calling OAuth metadata unless the server actually implements that flow.

### Authorization Server Metadata

After identifying a trusted AS, the client can discover AS metadata (for example per **RFC 8414** or the identity provider's equivalent discovery):

```json
{
  "issuer": "https://id.example",
  "authorization_endpoint": "https://id.example/oauth2/authorize",
  "token_endpoint": "https://id.example/oauth2/token",
  "code_challenge_methods_supported": ["S256"]
}
```

This metadata tells the client the endpoints and supported capabilities. **Never blindly take `authorization_endpoint` from a user- or model-suggested URL and send login credentials there**; verify issuer, HTTPS, and application trust/registration policies.

## 6. Authorization Code + PKCE and Resource-Bound Tokens

For a host with interactive users, **Authorization Code + PKCE** is the standard way for a client to receive tokens without handing the user's password to the MCP Server.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Spring AI Host / MCP Client
    participant R as MCP Resource Server
    participant A as Authorization Server
    C->>R: HTTP request without token
    R-->>C: 401 + WWW-Authenticate / metadata
    C->>R: GET protected resource metadata
    R-->>C: resource + authorization_servers
    C->>A: Discover AS metadata / client registration
    A-->>C: Endpoints and policies
    C->>U: Prompt login/consent if needed
    U->>A: Authenticate and approve
    C->>A: Authorization request + PKCE + resource
    A-->>C: Authorization code via registered redirect
    C->>A: Token request + code verifier + resource
    A-->>C: Access token (granted scopes/audience)
    C->>R: Authorization: Bearer <token>
    R->>R: Validate token + scopes + object policy
    R-->>C: MCP response or layered error
```

The diagram shows the conceptual flow; exact redirects and exchange sequencing follow OAuth and the active MCP version. Not every AS supports every client registration method; verify which **client registration** mechanism your spec version and AS support—whether pre-configured clients or an appropriate dynamic registration mechanism.

### Resource Indicators and Audience

A core rule of MCP OAuth security is **never using an access token issued for resource A to call resource B**.

Example:

```text
Resource A: https://mcp.orders.example/mcp
Resource B: https://mcp.billing.example/mcp
```

An access token issued for resource A **must not be considered valid** at B merely because the same AS signed it or both belong to the same organization.

In applicable HTTP MCP authorization versions, clients include a **resource indicator** per **RFC 8707** when requesting authorization/tokens to name the intended resource server. The resource server must check the token's **audience/target** according to token type and AS implementation.

If the token is a JWT, validate not only signature and expiry, but also **issuer**, **audience**, required claims, and scopes. If it is an opaque access token, use a trusted introspection mechanism; **never assume every access token is a JWT**.

### What Problems Does PKCE Solve, and What Does It Not Solve?

**PKCE** mitigates the risk of a stolen authorization code being redeemed for a token by another party, especially for public clients. It does **not**:

- Replace HTTPS.
- Replace redirect URI and issuer validation.
- Prove the caller may view every order.
- Allow a client to send a token meant for resource A to B.
- Replace user/tenant checks during tool execution.

Every defense layer must keep its own responsibilities.

## 7. Calling the MCP Server with Bearer Tokens vs. Homegrown Headers

Once the client obtains a valid access token for the protected resource, the MCP HTTP call can carry:

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
Authorization: Bearer <opaque-or-jwt-access-token>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"get_order_status","arguments":{"orderId":"ORD-1001"}}}
```

In this example:

- `Authorization: Bearer` sends the OAuth Bearer token per the HTTP authorization contract.
- `Accept` fits a Streamable HTTP MCP endpoint capable of returning JSON or SSE.
- `orderId` is **business input**, not a trusted principal.
- The MCP Server must still verify the caller is allowed to read `ORD-1001`.

### "Bearer" Does Not Make a String an OAuth Token

An organization might send:

```http
Authorization: Bearer <static-api-key>
```

Syntactically, this header looks like bearer token transport. **Yet if the value is merely a static API key checked by private convention**—with no AS, token issuance, resource binding, metadata, or compatible OAuth model—it remains an **internal API key**, not an OAuth flow supported by standard MCP clients.

Conversely, an OAuth access token can be an **opaque** string that the client need not decode as a JWT; what places it inside OAuth is **how it is issued, scoped, verified, and lifecycle-managed**, not whether the string has three Base64 segments.

### Never Pass Tokens in Query Strings

Avoid:

```text
https://mcp.orders.example/mcp?api_key=secret-value
https://mcp.orders.example/mcp?access_token=secret-value
```

Query strings easily leak into access logs, browser history, reverse proxies, and telemetry. For HTTP MCP, pass credentials in **properly designed headers**, enforce TLS, and redact logs. Also watch the message endpoint URL in legacy SSE; `sessionId` may also require log redaction.

## 8. When Is an Internal API Key Acceptable?

An API key is not inherently "wrong." It can be practical in a **closed environment** when:

- Only a few tightly controlled internal applications exist.
- Callers are fixed **service identities**, requiring no per-user delegation.
- Internal networks and transport enforce **TLS/mTLS** or equivalent controls.
- Each application has its **own key**, not shared organization-wide.
- Keys live in a secret manager, are issued via formal process, and have **rotation/revocation**.
- The server binds keys to explicit scopes, quotas, and **business policies**.
- Partners/clients know this is a **private auth mechanism**, not claiming standard MCP OAuth interoperability.

### Three Maturity Levels

| Level | Model | Key Risks | Assessment |
| --- | --- | --- | --- |
| **A — Shared key** | One key for every host, full privileges. | No caller attribution; one leak compromises all; hard to revoke. | Suitable only for demo/lab or a state slated for replacement. |
| **B — Per-application key** | Separate key per client, scopes/quotas, rotation, TLS, and audit. | Still lacks standard user delegation and discovery/OAuth interoperability. | Can fit closed internal integrations with accepted risk. |
| **C — OAuth-based HTTP authorization** | AS issues tokens per client/principal, resource/scopes; server validates. | Higher setup and operational complexity; still needs per-object policy. | Appropriate when scaling multi-client, multi-tenant, or standard MCP integrations. |

**Level C does not exempt business checks.** A token with `mcp.tools.read` still does not prove the caller may read every customer's orders.

### Minimum Controls If Keeping API Keys for Now

- **Issue random high-entropy keys**; never use project names, passwords, or guessable strings.
- **Separate keys by client** and environment (dev/test/prod); never share them.
- **Store keys in a secret manager** and inject safely into processes; never commit to Git or sample YAML.
- **Redact keys** in logs, traces, errors, screenshots, and crash reports.
- **Track owner, scopes, expiration date, and last-used time**, with formal rotation/revocation.
- **Enforce TLS**, network source restrictions, rate limits, and anomaly detection.
- **Restrict by operation**: read keys must not call `cancel_order`.
- **Restrict by object**: check tenant/order ownership in services.
- **Protect every HTTP endpoint** of the MCP transport, including GET SSE and POST message if using legacy.
- **Never treat a key as user identity** in a multi-user ChatClient application.

Even a long, cryptographically strong key cannot fix the problem of representing **excessive privileges**.

## 9. Designing HTTP Protection in Spring Boot / Spring Security

If the MCP Server runs in Spring Boot, Spring Security can act as the **resource-server authentication filter** before JSON-RPC messages reach MCP handlers.

### 9.1. JWT Resource Server Pattern

Example for the **Servlet stack**, not full project configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    SecurityFilterChain mcpHttpSecurity(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/mcp", "/mcp/**")
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            // Example for an API using only Authorization headers;
            // CSRF must be designed per actual auth architecture.
            .csrf(csrf -> csrf.disable());

        return http.build();
    }
}
```

**What this example does:** requires bearer authentication for the `/mcp` paths in this filter chain, enables JWT resource-server support, and avoids using HTTP sessions to persist identity.

**What this example does NOT yet do:**

1. Configure `JwtDecoder`, issuer discovery, or key trust for your real AS.
2. Add a validator for the right **audience/resource**; **do not assume Spring Security checks the MCP Server's audience merely because the JWT signature is valid**.
3. Define scope → tool/resource permission mappings.
4. Check tenant, order ownership, or order cancellation rules.
5. Publish OAuth Protected Resource Metadata and `WWW-Authenticate` responses per specification.
6. Handle MCP Client authorization/registration flows.
7. Cover **Spring WebFlux**; WebFlux uses `SecurityWebFilterChain`/`ServerHttpSecurity` rather than `HttpSecurity`.
8. Protect other HTTP endpoints if the server exposes routes outside `/mcp`.
9. Account for cookie/session-based auth or web browsers; when cookies are used, CSRF must be properly engineered instead of casually disabled.

**CSRF warning:** `csrf.disable()` here applies strictly inside the filter chain for an MCP endpoint assumed to authenticate via Authorization headers. Never copy this to disable CSRF across a web app with cookies/sessions. In multi-chain apps, verify chain ordering and coverage to avoid leaving endpoints exposed.

### 9.2. Validating Issuer, Audience, Scopes, and Lifetime

An access token is accepted only when the resource server verifies all conditions matching its token type:

```text
TLS connection established
  → bearer token present
  → token valid (signature/introspection, expiry, not-before)
  → issuer trusted
  → audience/resource == this MCP protected resource
  → scopes/authorities sufficient for operation
  → principal and tenant derived from validated security context
  → object-level permission checked by service
  → execute tool / read resource
```

If the backend accepts **opaque tokens**, use AS-supported verification/introspection instead of trying to parse them as JWTs. With JWTs, configure **issuer**, **audience**, and relevant claim validators per your real AS; never inspect self-decoded payloads without signature verification.

### 9.3. HTTP-Path Scopes Are Not Enough for MCP Tools

One MCP HTTP endpoint can receive **many MCP methods over the same `POST /mcp`**. For example, two tools:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": { "orderId": "ORD-1001" }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "cancel_order",
    "arguments": { "orderId": "ORD-1001" }
  }
}
```

**Both hit the same HTTP route.** Thus writing only `requestMatchers("/mcp").hasAuthority("SCOPE_mcp.tools.read")` cannot distinguish a read operation from a cancel operation. Scopes/permissions must be checked **inside the dispatcher/handler or service** based on the actual tool name, action, and data object.

Illustrative mapping rules:

| MCP Method/Tool | Minimum Scope | Mandatory Business Check |
| --- | --- | --- |
| `tools/list` | May filter catalog by caller permissions. | Omit sensitive tools for out-of-scope principals. |
| `tools/call(get_order_status)` | `mcp.tools.read`. | Caller permitted to read `orderId` and its tenant. |
| `tools/call(cancel_order)` | `mcp.tools.write` + cancel rights. | Permission on that order, cancellable status, confirmation, and idempotency. |
| `resources/read` for internal policies | `mcp.resources.read` or equivalent policy. | URI within scope, document approved for disclosure. |
| `prompts/get` for privileged prompts | `mcp.prompts.read` or equivalent policy. | Prompt on caller's allowlist, plus data access checks if handler reads data. |

The scope names above are **defined by the illustrative application**, not mandatory MCP defaults.

## 10. Java Example: Transport-Independent Tool and Object Permissions

Rather than trying to parse `Authorization` headers inside every `@Tool` method, rely on the **identity verified by the security infrastructure** and pass it safely into business services via request context.

### Business Authorization Port

```java
package com.example.orders.security;

import java.util.Set;

public record VerifiedCaller(
        String subject,
        String tenantId,
        String clientId,
        Set<String> grantedScopes) {}

public interface OrderAccessRepository {
    boolean belongsToTenant(String orderId, String tenantId);
    boolean canCancel(String orderId);
}

public final class OrderToolAuthorization {

    private final OrderAccessRepository orders;

    public OrderToolAuthorization(OrderAccessRepository orders) {
        this.orders = orders;
    }

    public void requireRead(
            VerifiedCaller caller, String orderId) {

        requireIdentity(caller);
        requireOrderId(orderId);

        if (!caller.grantedScopes().contains("mcp.tools.read")
                || !orders.belongsToTenant(
                    orderId, caller.tenantId())) {
            throw new SecurityException(
                "Order is not accessible");
        }
    }

    public void requireCancel(
            VerifiedCaller caller, String orderId) {

        requireIdentity(caller);
        requireOrderId(orderId);

        if (!caller.grantedScopes().contains("mcp.tools.write")
                || !orders.belongsToTenant(
                    orderId, caller.tenantId())
                || !orders.canCancel(orderId)) {
            throw new SecurityException(
                "Order cancellation not permitted");
        }
    }

    private static void requireIdentity(VerifiedCaller caller) {
        if (caller == null
                || caller.subject() == null
                || caller.subject().isBlank()
                || caller.tenantId() == null
                || caller.tenantId().isBlank()
                || caller.grantedScopes() == null) {
            throw new SecurityException("Missing verified identity");
        }
    }

    private static void requireOrderId(String orderId) {
        if (orderId == null
                || !orderId.matches("ORD-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }
    }
}
```

`VerifiedCaller` is an **illustrative application type**, not a class provided by Spring Security or the MCP Java SDK. Construct it from the **verified security context**, never from `tenantId`/`clientId` fields submitted by the model in `tools/call.arguments`.

### Why Must Checks Run on Every Execution?

Suppose a key/token permits calling `get_order_status`, yet the client sends `orderId=ORD-9999` belonging to another tenant. Both regex and scope may pass, while `orders.belongsToTenant` must still return `false`. That condition prevents cross-tenant access.

A capable model may avoid calling the wrong tool most of the time, yet **model behavior must never serve as an authorization mechanism**. The server must enforce checks in code even if the host advertises only read tools.

### For Write-Action Tools

`cancel_order` also requires:

- Checking operation permission by role and object.
- Checking order state allows cancellation.
- User/business confirmation workflow if required.
- Idempotency key/transaction or status-check API to avoid duplicate cancellations.
- Auditing actor, operation, outcome, and timestamp.

A bearer token with write scope **does not automatically replace action confirmation**. And if HTTP/SSE drops after the backend commits, the client must not blindly retry the write tool.

## 11. Gateway API Keys: How to Protect Without Misleading Clients

If an organization cannot migrate to OAuth yet, an API gateway may validate `X-API-Key` before forwarding MCP HTTP requests.

### Better Internal Pipeline Than a Chain of `if`s

```text
Request to HTTPS /mcp
  → Gateway requires key in header
  → Look up keyId / verify secret hash per policy
  → Check key active status, owner, and environment
  → Apply rate limits and allowed network sources
  → Attach trusted internal service identity / scopes
  → MCP Server verifies trusted gateway boundary
  → Handler checks per-tool scope permissions
  → Service checks tenant and object ownership
  → Return MCP result or appropriate error
```

**Never trust a client-sent `X-Tenant-Id` header** when the gateway checks only an API key without verifying tenant. If the gateway passes identity downstream via internal headers, secure the proxy→server hop (mTLS or controlled network), strip spoofed client headers, and authenticate the gateway source. A header named `X-Authenticated-User` is still plain text if external clients can supply it directly.

### What Never to Do

```text
# Wrong: key in URL, easily leaks into logs.
POST /mcp?apiKey=MY_STATIC_SECRET

# Wrong: sharing one key with read and cancel rights across all hosts.
X-API-Key: COMPANY_WIDE_ADMIN_KEY

# Wrong: trusting tenant from model-generated arguments.
tools/call cancel_order {"orderId":"ORD-1001","tenantId":"finance"}

# Wrong: sending keys to arbitrary URLs surfaced by tools/resources/servers.
Authorization: Bearer <company-secret>  → unknown-host
```

These are **anti-examples**; never use placeholder strings as real secrets. If a key has leaked into a repo, log, or URL, **revoke/rotate it** rather than just deleting log lines.

### Token Passthrough Is Another Risk

An application might receive a user access token meant for the **host application** and pass that raw token straight to an MCP Server or downstream API. That is uncontrolled **token passthrough**.

Why is it dangerous?

- The token's **audience may target the host**, not the MCP Server.
- The MCP Server could inadvertently reuse the token to call unrelated resources beyond design boundaries.
- Attribution of permissions and which party received the token becomes blurred.
- It can bypass the target resource's consent/delegation model.

Principle: **never treat "holding a bearer token" as license to forward it everywhere**. To call another downstream API, obtain/exchange a token scoped to the right audience and permissions per AS-sanctioned flows. The MCP Server must **reject tokens not intended for it** and never blindly forward received tokens to third-party services.

## 12. STDIO, Legacy SSE, and Streamable HTTP Have Different Boundaries

### 12.1. STDIO Between Local Client and Server Process

A STDIO MCP Server is usually launched by the host as a child process; both sides exchange JSON-RPC over stdin/stdout. "Who can run the server?" depends on OS accounts, approved executables, environment config, and sandboxes.

Controls:

- Run only vetted executables; never execute arbitrary LLM-chosen commands.
- Restrict the process's filesystem and network privileges.
- Inject only necessary, narrowly scoped secrets; never copy all environment variables.
- Avoid logs or banners on stdout that corrupt MCP framing; send logs to stderr per policy.
- Control local resource paths, write tools, and user/tenant context.
- Never assume the process automatically knows the **end user** chatting when a host serves multiple users.

**HTTP OAuth authorization is not mandatory for local STDIO pipes.** However, a STDIO server can still call remote APIs itself; those external APIs require their own credentials and policies.

### 12.2. Legacy HTTP+SSE

In legacy SSE transport, clients typically open `GET /sse` to receive an `endpoint` event and POST JSON-RPC to the server-announced message URL. Protection must cover **both GET and POST**, preserving the same security principal/session so User A's stream cannot be paired with User B's POSTs.

A common bug:

```text
GET /sse              → authenticated
POST /message?...     → accidentally left permitAll()
```

This opens an unauthenticated path for sending JSON-RPC messages. Conversely, protecting only POST while leaving SSE open can leak server→client content.

Never equate SSE session IDs with credentials; message endpoint URLs and session IDs must never replace OAuth tokens or verified identities.

### 12.3. Streamable HTTP

With Streamable HTTP, clients send MCP messages to the configured HTTP endpoint, such as `POST /mcp`; responses may be JSON or SSE depending on message type and version. Connections may use **`Mcp-Session-Id`** and related headers.

**A Session ID is not an access token.** Carrying a valid session header does not grant permission to call read/write tools or read documents. Authenticate **every HTTP request** as designed, verify proper session-to-principal binding, and prevent cross-session use.

Enforce TLS, environment-appropriate Origin/DNS rebinding protections, request body limits, and CORS/CSRF handling when browsers participate. CORS **is not authorization**; Origin headers do not replace token validation.

## 13. API Keys vs. OAuth: Decision Matrix

| Criterion | Controlled Internal API Key | OAuth-Based HTTP MCP Authorization |
| --- | --- | --- |
| Client base | Few internal services, static registration. | Many apps/hosts, potentially third-party clients. |
| Identity | Usually **application/service**, optionally per-client keys. | Client identity and, where applicable, user/resource owner or workload identity. |
| Credential | Organization-issued custom secret string. | Access token issued by AS per grant and scope. |
| Discovery | Custom agreement on header/key issuer. | Protected resource and AS metadata per relevant standards. |
| Token/key lifecycle | Must build rotation/revocation/expiry yourself. | OAuth/AS infrastructure provides token lifecycles and issuance policies. |
| Resource scoping | Custom-built; keys easily grow too broad. | Scope/resource binding supported; object-level checks still needed. |
| Interop with standard MCP clients | Requires clients to support custom extensions. | Targets interoperability per the corresponding MCP authorization version. |
| Multi-tenant and user consent | Difficult with shared keys. | Cleaner delegation models depending on flow and IdP. |
| Implementation effort | Fast to start, but key ops cost grows over time. | Requires AS, metadata, token validation, client onboarding, and testing. |
| Credential leak blast radius | Static long-lived keys can spread widely. | Short-lived/scoped tokens; still must guard against leaks and passthrough. |
| Per-tool and per-order auth | **Mandatory** on server. | **Equally mandatory** on server. |

### When Should You Prioritize Migrating?

Evaluate OAuth-based MCP authorization as soon as any of these conditions appear:

- Multiple hosts or customers use the MCP Server and need independent onboarding/revocation.
- Staff/end-user workflows require actions tied to individual identities.
- Tools perform writes or touch financial, HR, or customer data.
- Permissions must be bounded by **scope/resource**, lifetime, and explicit consent.
- External developers' MCP Clients need to connect using standard mechanisms.
- Existing API keys are shared, hard to audit, and hard to rotate without downtime.
- Security audits require audience validation, least privilege, and separation of AS and resource server.

Never **switch to OAuth in name only** while issuing one omnipotent token to every user, skipping audience checks, or neglecting object-level policies. Design and operational rigor determine real security.

## 14. Migration Roadmap from Custom API Keys to Standard MCP Authorization

Migrate in stages rather than changing transport and security protocols simultaneously and losing track of failures.

```mermaid
flowchart TD
    A["Inventory API keys, clients, scopes,<br/>endpoints, and tool permissions"] --> B["Design resource URI / AS /<br/>scope and audience policy"]
    B --> C["Configure AS and protected resource metadata"]
    C --> D["MCP Server checks OAuth token +<br/>per-tool / per-object authorization"]
    D --> E["MCP Client supports discovery,<br/>onboarding, and token lifecycle"]
    E --> F["Integration tests: valid/invalid<br/>token, scope, tenant, revoke"]
    F --> G["Scoped parallel rollout,<br/>monitor and migrate client by client"]
    G --> H["Revoke legacy API keys,<br/>remove compatibility path"]
```

### Stage 1 — Inventory and Shrink Immediate Risk

List every API key, client owner, server URL, active scopes, secret storage location, last usage, environment, and revocation process. If using a shared key, **split keys per client first** to limit blast radius from a single leak even before OAuth is ready.

### Stage 2 — Define Permission Boundaries

Example:

```text
Protected resource:
  https://mcp.orders.example/mcp

Application-defined scopes:
  mcp.tools.read
  mcp.tools.write
  mcp.resources.read

Object policy:
  orderId must belong to tenant/principal
  cancel_order requires cancel permission and status checks
```

Broad scopes can cover multiple tools; finer structure is needed when per-tool privileges diverge. Never mix tool names, scopes, and environment names haphazardly; maintain a consistent, auditable permission registry.

### Stage 3 — Set Up Authorization Server and Resource Metadata

Select an AS supporting the required flows and verify PKCE, client registration, discovery, token lifetimes, and resource/audience representation per your MCP specification version. The MCP Server must publish protected resource metadata and accurately check issuer/audience/scopes.

### Stage 4 — Integrate Spring AI MCP Client

Ensure your SDK/starter supports the needed authorization flow. If it lacks native OAuth support, upgrade or use a vetted adapter and test thoroughly—never send `X-API-Key` and label it OAuth.

The Client must:

- Store/rotate tokens securely.
- Never place access tokens in query strings or model prompts.
- Never transfer tokens across MCP Servers with differing audiences.
- Handle 401/403 and re-authorization per policy.
- Keep session/transport lifecycles separate from token lifetimes.

### Stage 5 — Migrate Client by Client Without Leaving Permanent Backdoors

During transition, API keys and OAuth may coexist temporarily. When they do:

- Keep **security schemes** and per-client policies strictly separated.
- Never allow legacy API keys to become a **scope-bypass path** around OAuth.
- Track clients still on legacy keys with a scheduled deprecation plan.
- Test sensitive tools across both authentication paths.
- Set a firm cutoff date to retire the legacy key mechanism.

Never temporarily set `permitAll()` on `/mcp` to "avoid cutover errors," as that exposes the entire JSON-RPC endpoint.

## 15. Common Implementation Mistakes

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Standard MCP Client prompts login, server only knows `X-API-Key`. | Server lacks required OAuth metadata/authorization flow. | Recognize as private extension needing an adapter or server upgrade. |
| Validly signed token receives 401. | Wrong issuer, audience, expired, wrong signing key or resource. | Check validation and intended resource; never relax issuer/audience checks. |
| Valid token gets 403 on `cancel_order`. | Missing scope/role or lacking rights on that order. | Distinguish scope policy from object-level authorization. |
| `tools/list` succeeds but `tools/call` is denied. | Catalog advertised wider than execution rights or invalid input. | Check per-tool policy, JSON Schema, and principal. |
| User reads another tenant's order. | Service trusts `tenantId` in arguments or checks scope only. | Derive tenant from trusted identity and verify ownership. |
| Client sends Server A's token to Server B. | Token passthrough and missing audience binding. | Check resource indicator, `aud`, and client token cache keys. |
| Key leaked in logs. | Credential placed in query/URL or all headers logged. | Revoke key, redact logs, fix transport and rotation. |
| Spring Boot returns 401 for all JWTs. | Unconfigured issuer/JWK/decoder or wrong filter chain. | Inspect security config, JWT validators, and endpoint matchers. |
| WebFlux server ignores Servlet config. | Used `SecurityFilterChain` instead of `SecurityWebFilterChain`. | Match the active Spring stack. |
| POST `/mcp` protected, GET SSE open. | Security rule matches only one HTTP method/route. | Audit all transport endpoints. |
| CSRF setup returns 403 on JSON POST. | Cookie-web security config applied to bearer API. | Tailor CSRF to actual auth rather than disabling site-wide. |
| Session active after token expires. | Treating MCP session as an auth credential. | Validate tokens per request and check session binding. |
| Reverse proxy adds `X-Authenticated-User` and backend trusts it blindly. | Spoofable client header or open trust boundary. | Strip client headers, authenticate gateway/mTLS, and map principals securely. |
| Frontend retries 401 endlessly. | Wrong grant/token or client skips authorization handling. | Cap retries; separate re-authorization from config errors. |
| Client rotates API key upon seeing 403. | Confusing missing business rights with bad credentials. | Audit tool operation, scope, tenant, and object permissions. |

### Never "Fix" Bugs by Dropping All Permissions

When hitting 401/403, teams sometimes change:

```text
authenticated() → permitAll()
requiredScope   → any scope
audience check  → removed
tenant check    → removed
```

That hides bugs by tearing down security boundaries. The right approach is identifying **which layer failed**: credentials, AS discovery, token validation, scopes, request sessions, tool inputs, or object policies.

## 16. API Key and HTTP OAuth Test Matrix

Test both **MCP connectivity** and **operation security**. A passing `initialize` request does not prove `cancel_order` is secure.

| Case | Setup | Expected Result |
| --- | --- | --- |
| Missing credential | POST `/mcp` with no token/key. | Returns 401 per active protection; no tool dispatch. |
| Invalid API key | Nonexistent or revoked `X-API-Key`. | Rejected; raw key never logged. |
| Client A API key | Key holds read-only permission. | `get_order_status` allowed per object; `cancel_order` rejected. |
| Revoked API key | Previously valid key now revoked. | Immediately unusable even if session persists. |
| Valid Bearer token | Correct issuer, audience, expiry, and scopes. | Passes HTTP auth; still checks business permissions. |
| Expired token | `exp` in the past. | Rejected; session ID grants no exception. |
| Wrong issuer token | Token from untrusted AS. | Rejected despite valid JWT syntax. |
| Wrong audience token | Billing token sent to orders MCP. | Rejected; prevents token passthrough. |
| Insufficient scope token | Caller has only `mcp.tools.read`, calls write tool. | 403/proper permission error; order state unchanged. |
| Bad token signature | Tampered JWT or unknown signing key. | Rejected before handler executes. |
| Invalid opaque token | AS introspection reports inactive. | Rejected; never parsed as JWT. |
| Metadata discovery | Client fetches protected resource metadata. | Returns valid resource, AS, and trusted HTTPS URLs. |
| AS discovery | Issuer/endpoint metadata. | Consistent issuer; endpoints checked against policy. |
| Resource indicator | Client requests token for resource A. | Token works at A, rejected at B. |
| Cross-tenant order read | Valid read token but `orderId` belongs to another tenant. | Rejected at service; hides existence if policy requires. |
| Session/identity collision | User A's session paired with User B's token. | No cross-session mixing; principal binding enforced. |
| Legacy SSE GET and POST | One endpoint lacks credentials. | Both directions protected; no bypass path. |
| Header spoofing | Client sends `X-Authenticated-User: admin`. | Untrusted unless gateway authenticates/overwrites across secure boundary. |
| Disallowed browser Origin | Request from unauthorized origin. | Blocked where applicable; CORS not treated as authorization. |
| Invalid tool input | `orderId` violates schema or format. | Validation error; never reaches database write. |
| Write tool after disconnect | Backend committed but response lost. | No blind retry; checks idempotency/state. |
| Audit and rotation | Key/token rotated or rejected. | Trace/source/status recorded without unnecessary secrets/PII. |

### Integration Given/When/Then

```text
Given: Orders MCP Server is configured as an OAuth protected resource
And:   MCP Client has discovered protected resource / AS metadata

When:  client uses an access token with valid issuer, audience, and read scope
And:   sends tools/call get_order_status(orderId=ORD-1001)
Then:  server verifies the bearer token
And:   service checks permissions on ORD-1001 by tenant/principal
And:   if valid, returns only authorized readable fields

When:  client uses a token issued for the billing MCP Server
Then:  orders server rejects due to wrong audience
And:   does not execute get_order_status

When:  caller with only read scope calls cancel_order
Then:  server rejects before modifying the order

When:  a revoked legacy API key remains in client config
Then:  gateway rejects the request and does not grant access via old session

When:  client lacks permission to read ORD-1001
Then:  no order data is leaked
And:   ChatClient does not fabricate a successful lookup
```

Implement **unit tests** for validators and service policies, **HTTP integration tests** for Spring Security/gateway, and **MCP client tests** for `initialize`, `tools/list`, and `tools/call` over the real transport. When an LLM is present, testing model behavior supplements—**never replaces**—server-side permission tests.

## 17. Lab Exercise: Upgrading the Orders MCP Server

A development team currently operates:

```text
Spring AI Host A     ┐
Spring AI Host B     ├── HTTPS /mcp → orders MCP Server
Support Web App      ┘             → OrderService
          X-API-Key: COMPANY_SHARED_KEY
```

The MCP Server provides:

- `get_order_status(orderId)`: read-only.
- `list_order_items(orderId)`: read-only, may contain private data.
- `cancel_order(orderId)`: write operation, requires permission/conditions.
- `approve_refund(orderId, amount)`: financial impact, requires elevated authority and explicit confirmation.

**Exercise requirements:**

1. Identify at least **five risks** of using a single shared key, especially across multiple users and tenants.
2. Propose mitigations even before OAuth arrives: per-client keys, rotation, auditing, quotas, TLS, source restrictions, and per-tool policies.
3. Diagram an architecture with **MCP Client, protected resource, authorization server, and OrderService**, keeping token issuance responsibility out of `@Tool`.
4. Describe the discovery/authorization flow for an interactive-user OAuth client, including protected resource metadata, AS metadata, PKCE, and resource-bound tokens.
5. Craft a sample `tools/call` request with `Authorization: Bearer <token>`; explain why a `billing` token must not be allowed to call `orders`.
6. Design two read/write scopes plus tenant/order business checks; explain why `approve_refund` needs more than a broad scope.
7. Sketch a Spring Security resource server configuration showing where the **audience validator** and **per-object checks** execute.
8. Plan a host-by-host migration strategy ensuring legacy API keys cannot bypass new scopes.
9. Write at least **eight integration tests**: missing token, expired token, wrong audience, missing scope, cross-tenant, revoked key, unprotected secondary SSE route, and write-operation retry.
10. Explain how the host continues restricting `ChatClient` to see only approved tools while the MCP Server still enforces execution-time permissions.

**Passing criteria:** clearly distinguishes private API-key extensions from OAuth-based MCP HTTP authorization, protects the real transport, prevents token passthrough, validates token issuer/audience/scopes, enforces per-tool and per-object policies, and establishes a retirement path for shared keys.

## Key Takeaways

**An internal API key can authenticate a service inside a closed system if carefully managed, but by itself it is not MCP's OAuth-based HTTP authorization contract.** When scaling across multiple MCP Clients, users, tenants, or side-effecting tools, evaluate **protected resource metadata, authorization server discovery, token issuance, appropriate PKCE/grants, resource indicators/audience, and scopes**, while protecting HTTP transport with TLS and proper token validation. Whether using API keys or OAuth, **the MCP Server and business services must still enforce per-tool and per-object permissions**; tool names, request arguments, session IDs, or AI models cannot replace a verified principal. Never reuse tokens across wrong resources, leak keys in URLs/logs, relax permissions to hide integration bugs, or blindly retry write operations.
