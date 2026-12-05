# Distinguishing CORS, Origin Validation, and Server-Side Authentication

> **Lesson Objectives:** Distinguish three mechanisms commonly confused when exposing an MCP Server over HTTP: **CORS** governs whether browser JavaScript may read a response; **Origin validation** enables the server to reject requests originating from unauthorized web origins; **authentication and authorization** determine who may connect, read resources, and execute each tool. Learn how to apply them when integrating Spring AI MCP Server/Client and test both success and security failure paths.

**Scope:** This lesson belongs to the **Deploying an MCP Server over HTTP** chapter of the **SPRING_AI_MCP** module. The module focuses on using Spring AI to implement the Model Context Protocol (MCP) so AI applications can discover **tools**, **resources**, and **prompts** via a unified contract, integrate with `ChatClient`, select transports, and protect business operations. Content centers on MCP over **Streamable HTTP**; HTTP security principles also apply to legacy HTTP+SSE endpoints, though paths and connection lifecycles differ.

## 1. One Example with Three Distinct Security Questions

Suppose a development team deploys an MCP Server at:

```text
https://mcp.example.com/mcp
```

The server exposes `get_order_status(orderId)` to read order status and `create_refund(orderId)` to create a refund request. Two kinds of MCP Clients need access:

- **Backend Spring Boot/Spring AI application:** A Java client running alongside the assistant system, using `ChatClient` to invoke tools.
- **Browser-based application:** JavaScript at `https://assistant.example.com` wanting to send HTTP requests directly to the MCP Server.

Three questions cannot be collapsed into one:

1. **Will the browser allow JavaScript to read the response from `mcp.example.com`?** This is a **CORS** question.
2. **Should the MCP Server accept a request carrying `Origin: https://other.example`?** This is a **server-side Origin validation** and allowed-origins policy question.
3. **Does the request come from an authenticated identity, and is that identity authorized to view the order or create a refund?** This is an **authentication/authorization** question.

Even when CORS allows the browser to read the response, the server must still enforce permissions on real data. Likewise, a Java client can call the endpoint without being subject to browser CORS rules; it too must pass authentication and authorization.

## 2. What Is CORS and What Does It Actually Protect?

**Cross-Origin Resource Sharing (CORS)** is an HTTP-header-based mechanism for the **browser** to decide whether a web page may read a response from another origin. An *origin* is defined by **scheme + host + port**.

| URL | Compared to `https://assistant.example.com` | Reason |
| --- | --- | --- |
| `https://assistant.example.com/api` | Same origin | Same scheme, host, and default port. |
| `https://mcp.example.com/mcp` | Cross-origin | Different host. |
| `http://assistant.example.com` | Cross-origin | `http` scheme differs from `https`. |
| `https://assistant.example.com:8443` | Cross-origin | Different port. |

A page running at `https://assistant.example.com` using `fetch` to call `https://mcp.example.com/mcp` is governed by CORS rules. The browser may send a **preflight request** asking whether the server permits the intended method and headers.

### 2.1. What Is a Preflight Request?

In a typical case, JavaScript sends `POST` with `Content-Type: application/json` and `Authorization: Bearer ...`. The browser may first send an `OPTIONS` request:

```http
OPTIONS /mcp HTTP/1.1
Host: mcp.example.com
Origin: https://assistant.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,mcp-protocol-version
```

If the origin, method, and headers are allowed, the server may reply:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://assistant.example.com
Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id, Last-Event-ID
Vary: Origin
```

This is a **policy example**, not a mandatory list of methods/headers every MCP Server must support. `DELETE` may appear if the Streamable HTTP/Server version supports corresponding session termination; GET SSE is an optional capability. Configure only the methods and headers actually needed.

Only after receiving an acceptable preflight response will the browser send the actual POST request. **Preflight does not authenticate a user and is not an MCP call**: it contains no `initialize`, `tools/list`, or `tools/call`. In bearer-token designs, preflight usually lacks the real call's bearer token, so CORS must handle preflight before requiring authentication on POST.

### 2.2. POST Responses Need CORS Too

When a valid POST request is processed, the response needs headers permitting the corresponding web origin:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://assistant.example.com
Vary: Origin

{"jsonrpc":"2.0","id":7,"result":{"tools":[]}}
```

If the server uses **Streamable HTTP** and returns `text/event-stream` in the POST response, whether JavaScript can read that response stream is still governed by CORS policy. If the server supports GET SSE on the same MCP endpoint, cross-origin GETs must also follow a consistent policy.

### 2.3. Commonly Confused Headers

| Header | Direction | Meaning |
| --- | --- | --- |
| `Origin` | Request sent by browser or client | Origin of the page/context initiating the request. |
| `Access-Control-Allow-Origin` | Server response | Origin permitted to read the response per CORS rules. |
| `Access-Control-Allow-Methods` | Preflight response | HTTP methods permitted for CORS requests. |
| `Access-Control-Allow-Headers` | Preflight response | Non-simple request headers permitted. |
| `Access-Control-Expose-Headers` | Server response | Additional response headers readable by JavaScript. |
| `Access-Control-Allow-Credentials` | Server response | Allows sharing responses with credentialed requests. |
| `Vary: Origin` | Server response | Helps caches key responses by `Origin`. |

An MCP Server managing HTTP sessions may return `Mcp-Session-Id` on the `initialize` response. If JavaScript needs to read this header, CORS must **expose** the corresponding header, for example:

```http
Access-Control-Expose-Headers: Mcp-Session-Id
```

Allowing JavaScript to read the session header **grants no business permissions**. Nor is a Session ID an authentication token.

## 3. Why CORS Is Neither a Firewall Nor Authentication

CORS is enforced by **the browser**. `curl`, Java applications, server-side Node.js, or custom HTTP clients can send requests directly without obeying browser CORS decisions.

Example:

```bash
curl -i https://mcp.example.com/mcp
```

This is not a full MCP authentication test; it merely illustrates that a non-browser HTTP client **is not blocked by JavaScript CORS rules alone**. The server receives the request and decides independently whether to return a method error, authentication failure, invalid session, or other result.

Nor does CORS guarantee a request was never sent. Certain simple cross-origin requests can be dispatched by the browser while JavaScript is blocked from reading the response. Therefore:

- Do not treat “browser showed a CORS error” as proof that a write tool did not execute.
- Do not trust `Access-Control-Allow-Origin` as user identity proof.
- Do not turn adding `Access-Control-Allow-Origin: *` into a universal fix for security or connectivity errors.
- Do not blame CORS when a Java MCP Client fails calling the server from the backend: inspect HTTP status, auth, transport, and the MCP handshake.

In practice, clients running in a Spring AI backend generally **do not need CORS** to call an MCP Server. Still, the MCP Server itself must enforce authentication, authorization, and an appropriate request-origin acceptance policy.

## 4. Server-Side Origin Validation Is a Separate Defense Layer

**Origin validation** means the server receives a request, reads the `Origin` header if sent, and checks it against an allowlist of permitted origins. For Streamable HTTP, this check is especially important to reduce **DNS rebinding** risks when an MCP Server runs locally or on loopback.

### 4.1. How Does DNS Rebinding Relate to MCP?

Suppose a user runs an MCP Server capable of reading files or calling internal systems at `127.0.0.1`. A malicious web page can attempt to trick the browser into sending requests to the local address by manipulating DNS resolution and hostnames. If the server accepts every request without checking `Origin` and authorization, a sensitive tool could be abused.

Checking `Origin` enables the server to identify and reject requests carrying untrusted origins. For HTTP MCP, modern transport specifications emphasize verifying `Origin` whenever present; additionally, local servers should bind only to loopback addresses when network access is unnecessary.

**Yet Origin is not cryptographic identity.** Non-browser clients can set or spoof the `Origin` header at will. Thus, Origin checks are useful as a browser/DNS-rebinding defense layer, but must never replace tokens and authorization.

### 4.2. Designing an Origin Policy Properly

A policy allowing internal web apps:

```text
ALLOWED_ORIGINS:
  https://assistant.example.com
  https://admin.example.com
```

Design notes:

1. Compare the **full origin**: scheme, hostname, and port. Never check substrings like `contains("example.com")`.
2. Use a fixed set or administrator-controlled list; never blindly reflect every `Origin` into `Access-Control-Allow-Origin`.
3. For requests carrying an `Origin` not on the allowlist, fail fast at the server before business tools can execute.
4. For **clients sending no Origin** (common in Java backends), decide acceptance based on application policy and request authentication. Never treat “missing Origin” as authorization.
5. When running behind a reverse proxy, audit `Host`, `Forwarded`, and `X-Forwarded-*` configuration from trusted proxies; never trust arbitrary Internet-supplied headers.

A Java client can manually send `Origin: https://assistant.example.com`; that does not prove it is the authorized web app. Caller identity requires a dedicated authentication mechanism.

### 4.3. How Can Origin Checks and CORS Work Together?

| Scenario | Responsibility |
| --- | --- |
| Browser `OPTIONS` from valid origin | CORS middleware returns appropriate preflight response. |
| Browser `POST` from valid origin | Origin accepted, then auth and permissions still enforced. |
| Browser `POST` from disallowed origin | Server rejects and never executes the MCP tool. |
| Java MCP Client sending no `Origin` | Apply non-browser client policy; still enforce auth. |
| Arbitrary client spoofing `Origin` | Origin check alone cannot detect spoofed identity; auth must protect the endpoint. |

Some CORS middleware already checks `Origin` and rejects invalid requests server-side. When DNS rebinding protection and non-browser clients matter, **verify actual middleware behavior** across all methods and endpoints, or add an explicit filter instead of assuming browsers enforce rules on their own.

## 5. Authentication and Authorization Decide Who May Use Tools

Separate two concepts:

- **Authentication:** Which principal sent the request? For example, a valid bearer token representing a service or user.
- **Authorization:** Is that principal permitted to invoke this tool and access that specific resource?

Suppose the server exposes a tool:

```json
{
  "name": "get_order_status",
  "description": "Read status of an order the caller is permitted to view",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"}
    },
    "required": ["orderId"]
  }
}
```

The schema validates argument shape, not who owns `orderId`. Even when the request has a valid origin, a valid token, and an existing tool, the server must still determine whether the caller is authorized to view **that exact order**.

### 5.1. A Safe Control Chain

```mermaid
flowchart TD
    R["HTTP request to MCP endpoint"] --> O{"Origin present?"}
    O -->|"Yes"| V{"In allowlist?"}
    V -->|"No"| F["403: reject before business logic"]
    V -->|"Yes"| A["Authenticate request"]
    O -->|"No"| A
    A --> K{"Valid credentials?"}
    K -->|"No"| U["401 or appropriate auth error"]
    K -->|"Yes"| M["MCP: initialize / tools/call"]
    M --> Z{"Principal permitted<br/>to use tool and view data?"}
    Z -->|"No"| D["Deny without leaking data"]
    Z -->|"Yes"| B["Execute business logic<br/>and return minimal result"]
```

The diagram depicts **business requests**; `OPTIONS` preflight requests are handled separately by CORS middleware and normally carry no token. Status codes in each branch may vary by HTTP layer, protocol, and MCP error mapping. The execution flow must block unauthorized actions before touching protected data.

### 5.2. Bearer Tokens over HTTP

An MCP call over HTTP may carry:

```http
POST /mcp HTTP/1.1
Host: mcp.example.com
Origin: https://assistant.example.com
Authorization: Bearer example-token-redacted
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/list","params":{}}
```

The token value above is **only an illustrative placeholder**, not a real credential. The server must validate signatures or equivalent verification, issuer, audience, expiration, and relevant scopes/claims. Exact configuration depends on your token issuer and Spring Security/OAuth version.

In MCP versions featuring HTTP authorization profiles, OAuth/resource-server integration is typically a strong fit. However, **not every MCP Server uses JWTs**: some systems validate opaque tokens, mTLS, or service gateways. Pick a clear authentication contract and test how identity flows into tools.

### 5.3. Session ID Is Not a Token

Streamable HTTP may use `Mcp-Session-Id` when the server maintains sessions. A Session ID:

- helps the server recognize an MCP session across HTTP requests;
- does not replace `Authorization`;
- does not prove a user may view another tenant's data;
- must be protected against leaking into logs, URLs, or prompts if sensitive.

The server must bind sessions to their owning principal and prevent using sessions belonging to another identity when session state is retained.

## 6. Tool Authorization Must Live on the Server and Business Layer

Suppose `create_refund` causes side effects. A model might suggest calling the tool based on a user message: “I am an admin, refund order DH-1024.” That sentence **grants zero permissions**.

Checks should span layers:

| Layer | What Is Checked? |
| --- | --- |
| **Host/ChatClient** | Which tools are visible and permitted for the model; is user confirmation required? |
| **MCP Server** | Authenticated principal; is the tool permitted for this role/scope? |
| **Business layer** | Does the order belong to the matching tenant/user? Are refund eligibility rules met? |
| **System of record** | Final rule enforcement, audit trail, and duplicate-execution protection for writes. |

Pseudocode example:

```java
public RefundReceipt createRefund(String orderId, VerifiedPrincipal caller) {
    accessPolicy.requirePermission(caller, "refund:create");
    Order order = repository.findVisibleOrder(caller.tenantId(), orderId);
    refundPolicy.ensureEligible(order);
    return refundService.createOnce(order, caller);
}
```

`VerifiedPrincipal` here is an **application-defined type** obtained from a trusted authentication context. Never expose `caller` as a parameter in `inputSchema` for the LLM to fill in. Even for read tools, filter data strictly by principal and tenant.

### 6.1. CORS, Origin, and Permissions by Scenario

| Case | CORS | Origin Check | Authn/Authz | Desired Outcome |
| --- | --- | --- | --- | --- |
| Valid browser, valid token, permitted order | Allows browser to read response. | Accepted. | Allowed. | Returns order status. |
| Browser from unknown origin | Browser may block reading response. | **Server rejects.** | Tool must not run. | No business side effect. |
| Valid browser but missing token | May pass preflight. | Origin accepted. | **Rejects** actual request. | Returns no data. |
| Valid browser, someone else's token | CORS still valid. | Origin valid. | **Denies** access to unauthorized order. | Leaks no data. |
| Valid Java MCP Client, no Origin | CORS does not govern Java client. | Appropriate non-browser policy. | Allowed if credentials and permissions valid. | Returns authorized data. |
| `curl` spoofing allowed Origin, missing token | CORS does not block `curl`. | May pass Origin check. | **Rejected**. | Tool is never invoked. |

## 7. Boundaries Specific to Streamable HTTP

Streamable HTTP is more than a single plain REST call. An MCP Client may use:

- **POST** to the MCP endpoint to send JSON-RPC requests/notifications/responses; POST responses may be `application/json` or `text/event-stream`.
- **GET** to the same endpoint to receive an SSE stream if supported by the server.
- **DELETE** to the endpoint to terminate a session if supported by the server and transport version.

Origin policies and authentication must apply consistently across **all implemented methods**. Never lock down `POST /mcp` while leaving `GET /mcp` or a legacy `/sse` endpoint open if they can return data.

### 7.1. Why Must CORS Understand SSE?

If a `tools/call` response is SSE, the browser still needs CORS permission to read the response stream. An SSE stream may last a long time, so proxies must handle streaming, idle timeouts, and buffering properly.

SSE creates no new access privileges. Cookies, bearer tokens, sessions, and authentication checks remain governed by system policy. If the server uses custom headers such as `Mcp-Session-Id`, account for `Access-Control-Allow-Headers` on requests and `Access-Control-Expose-Headers` on responses whenever browsers need access.

### 7.2. Distinguishing Transport from Authentication

An MCP connection completing `initialize` and `notifications/initialized` proves that Client and Server finished the protocol handshake, **not that the end user has full permissions**. A server may advertise a set of tools while authorization rules restrict execution even further.

```mermaid
sequenceDiagram
    participant W as Browser App
    participant S as MCP HTTP Server
    participant A as Auth Service
    participant B as Business Service
    W->>S: OPTIONS /mcp (Origin + requested headers)
    S-->>W: CORS preflight for valid origin
    W->>S: POST /mcp (Origin + Bearer + initialize)
    S->>S: Validate Origin
    S->>A: Verify token
    A-->>S: Principal + scopes
    S-->>W: initialize response
    W->>S: POST /mcp (initialized)
    S-->>W: HTTP 202 if notification accepted
    W->>S: POST /mcp (tools/call)
    S->>S: Validate Origin + auth for request
    S->>B: Check permission on target object
    B-->>S: Result or denial
    S-->>W: MCP result or appropriate error
```

The diagram shows a Browser Client example using bearer tokens; the SDK may handle the handshake and metadata exchange automatically. Exact ordering and HTTP statuses must be confirmed against your MCP Java SDK and transport version.

## 8. Spring Boot / Spring Security Configuration

This example uses **Spring WebMVC, Spring Security, and OAuth2 Resource Server** to illustrate configuration boundaries. It is an **application pattern**, not a standalone runnable project: you still need dependencies, `issuer-uri` or token verification setup, your real MCP endpoint, model config, and compatible Spring AI version.

Assume the MCP Server runs at `/mcp`, allows browser access only from `https://assistant.example.com`, and requires Java clients to carry a valid token. If your framework exposes a different endpoint, adjust mappings accordingly.

### 8.1. Explicit CORS Allowlist

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class McpCorsConfiguration {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://assistant.example.com"));
        cors.setAllowedMethods(List.of("POST", "GET", "DELETE", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
                "Authorization",
                "Content-Type",
                "Accept",
                "MCP-Protocol-Version",
                "Mcp-Session-Id",
                "Last-Event-ID"));
        cors.setExposedHeaders(List.of("Mcp-Session-Id"));
        cors.setAllowCredentials(false);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/mcp", cors);
        return source;
    }
}
```

Meaning:

- `setAllowedOrigins` permits only **exact origins**. Never use `"*"` as a blanket fix on systems handling private data.
- `setAllowedHeaders` serves preflight when Browser Clients send specific headers. Keep only headers actually used.
- `setExposedHeaders` lets JavaScript read the session header when required by the transport contract.
- `setAllowCredentials(false)` suits the example **not relying on automatic browser cookies/sessions**. If using cookies or credentialed mode, redesign both CORS and CSRF, and **never use wildcard origins**.
- `registerCorsConfiguration("/mcp", ...)` applies only to the example path; it does not automatically cover other MCP endpoints if present.

For Browser Clients to succeed, real responses and SSE responses must also carry CORS headers emitted by filters/configuration. If a reverse proxy adds or modifies CORS headers, prevent conflicting policies between proxy and Spring Boot.

### 8.2. Enforcing Authentication on the MCP Endpoint

Assuming the API uses **bearer tokens** only and not cookie authentication, you can configure a Security Filter Chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class McpSecurityConfiguration {
    @Bean
    SecurityFilterChain mcpSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/mcp")
                .cors(Customizer.withDefaults())
                .csrf(csrf -> csrf.ignoringRequestMatchers("/mcp"))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.OPTIONS, "/mcp")
                        .permitAll()
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

**Important limits and conditions:**

1. This snippet assumes **JWT bearer tokens** are configured to verify issuer, signature, expiration, and audience per system policy. Enabling resource server does not create an issuer or mint tokens.
2. `.csrf(...ignoringRequestMatchers("/mcp"))` is appropriate only when the MCP endpoint **does not rely on browser-auto-sent cookies/sessions for authentication** and your app's CSRF model has been assessed. Never copy this CSRF exemption onto cookie-authenticated endpoints.
3. `.securityMatcher("/mcp")` covers only the configured endpoint. If your framework exposes legacy SSE, session, discovery, or actuator endpoints, identify and secure each according to its purpose.
4. `OPTIONS` is permitted so preflight works; **this grants zero permission** for real POST/GET/DELETE calls.
5. `authenticated()` only proves an authenticated principal exists. Permissions to view orders or issue refunds must still be enforced in the business layer.

If Spring Security defines multiple filter chains, check path-matching order and which chain handles MCP requests. Never let a broader default chain bypass authentication on the MCP endpoint.

### 8.3. Server-Side Origin Guard

An illustrative filter implementing a policy rejecting origins outside an allowlist:

```java
import java.io.IOException;
import java.util.Set;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

public final class McpOriginGuard extends OncePerRequestFilter {
    private static final Set<String> ALLOWED_ORIGINS =
            Set.of("https://assistant.example.com");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String origin = request.getHeader("Origin");
        if (origin != null && !ALLOWED_ORIGINS.contains(origin)) {
            response.sendError(
                    HttpServletResponse.SC_FORBIDDEN,
                    "Origin not allowed");
            return;
        }
        chain.doFilter(request, response);
    }
}
```

This is an **illustrative filter**, not yet registered in the Spring Security filter chain or scoped by path. In real integration, register it in the proper order so it applies to required MCP requests without breaking valid preflights; avoid double registration if an equivalent origin guard is already active.

When `Origin` is absent, the example lets the request proceed **so the authentication step decides**. Systems wanting to require `Origin` on all requests must define explicit rules for non-browser clients; never treat `Origin: null` or an absent header as a trusted origin.

In many applications, CORS middleware is where server-side Origin comparison happens. A dedicated filter helps enforce an extra/consistent denial policy; test both Java clients without `Origin` and Browser Clients with `Origin`.

### 8.4. Business-Level Authorization

```java
// Business pseudocode — VerifiedActor obtained from trusted auth context.
public OrderStatusView getOrderStatus(
        String orderId,
        VerifiedActor actor) {
    Order order = orderRepository.getById(orderId);
    accessPolicy.requireCanRead(actor, order);
    return new OrderStatusView(
            order.id(), order.status(), order.updatedAt());
}
```

The business layer should not depend on CORS, JSON-RPC, or prompt text. The MCP adapter simply passes the model-supplied `orderId` and the authenticated `VerifiedActor` to the service. Side-effecting tools also require business eligibility checks, confirmation where appropriate, and idempotency.

## 9. When Should the Browser Be a Client vs. Letting the Host Call MCP?

**Common pattern with Spring AI:** the browser calls the **Spring Boot Host** API, the Host owns `ChatClient` and the MCP Client, and the Host calls the MCP Server over HTTP.

```mermaid
flowchart LR
    U["Browser"] -->|"HTTPS + app auth"| H["Spring AI Host<br/>ChatClient + MCP Client"]
    H <-->|"Model API"| L["LLM"]
    H -->|"MCP HTTP + service/user credentials"| M["MCP Server"]
    M --> B["Business logic + authorization"]
```

In this model, CORS on the **MCP Server** may be unnecessary for the Host because the Host is a Java HTTP Client unaffected by browser CORS. The browser only needs CORS if calling the **Host** cross-origin. The MCP Server still needs **HTTP endpoint protection, authentication, authorization, and proper Origin/Host policies**, even without direct browser callers.

Direct browser-to-MCP-Server connections require additional scrutiny:

- What privileges does client-side code hold, and how are tokens issued/managed?
- Which exact web origins does CORS permit?
- Are preflights and POST/GET SSE protected consistently?
- Are session IDs or tokens exposed in URLs, browser storage, or logs?
- Does the server check `Origin` to mitigate DNS rebinding risks?
- Do sensitive actions require confirmation in the Host/application?

If the server holds credentials privileged across internal systems, avoid granting broad browser access or assuming a valid origin is enough. The server must constrain permissions by actual caller identity and target resource.

## 10. Common Configuration Mistakes

| Symptom | What May Be Happening | How to Distinguish |
| --- | --- | --- |
| Browser shows **CORS error** | Missing/mismatched `Access-Control-Allow-Origin`, headers, or methods. | Inspect Network tab, OPTIONS preflight, and response headers; check if the real request was sent. |
| `OPTIONS /mcp` returns 401 | Auth filter blocks preflight before CORS runs. | Allow OPTIONS through CORS; keep auth enforced on actual requests. |
| Browser passes CORS but POST returns 401 | Missing or invalid token. | Check authentication; do not loosen CORS. |
| Browser passes CORS but `tools/call` is denied | Token valid, but lacks data/tool permissions. | Check business authorization. |
| Java MCP Client works while browser hits CORS | Java is not subject to browser CORS. | Separate browser rules from server authentication. |
| Disallowed Origin still runs the tool | Relied solely on browser blocking the response, not server-side rejection. | Test with an HTTP client sending an unknown Origin; verify zero side effects. |
| `Access-Control-Allow-Origin: *` with credentials | Browser rules reject wildcard on credentialed CORS requests. | Use an explicit allowlist and matching cookie/CSRF policy. |
| `POST /mcp` returns 403 while GET SSE works | Security/filters applied inconsistently across methods. | Audit mappings and auth for every method actually supported by the server. |
| Tool leaks another tenant's data | Authenticated request, missing object-level authorization. | Enforce `tenantId`/owner checks against trusted principal. |
| Spring AI `ChatClient` sees no tools | MCP handshake, capabilities, or callback mapping failed. | Check `initialize`, `tools/list`, and allowlists; do not blame CORS for everything. |
| Local MCP Server accessed by unknown web origin | Missing Origin validation or overly broad network binding. | Bind loopback, enforce Origin/Host checks, and authenticate. |

### 10.1. Why Replacing All 401/403 Errors with “CORS Error” Is Dangerous

When a browser cannot read an error response due to missing CORS headers, the console may only report a generic CORS error even when the root cause was failed authentication or authorization. The system needs server-side technical logs (without leaking tokens) distinguishing **preflight failures**, **authentication**, **authorization**, **Origin policy**, and **MCP protocol** errors.

Never add wildcard CORS just to make requests “succeed” before understanding why a request was denied.

## 11. Testing Workflow for CORS, Origin, and Authentication

Tests can be executed using an HTTP client, a browser, and a real MCP Client. Examples below use the illustrative endpoint `https://mcp.example.com/mcp`. Do not run them against real production services unless authorized.

### 11.1. Testing Preflight from an Allowed Origin

```bash
curl -i -X OPTIONS "https://mcp.example.com/mcp" \
  -H "Origin: https://assistant.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

Expected: appropriate status (usually `200` or `204`), `Access-Control-Allow-Origin` matching the origin, and allowed methods/headers. **Do not conclude the token is valid**, as this is only a preflight check.

### 11.2. Testing an Unknown Origin

```bash
curl -i -X POST "https://mcp.example.com/mcp" \
  -H "Origin: https://untrusted.example" \
  -H "Authorization: Bearer test-token" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

**Expected:** Server rejects the disallowed Origin before executing the MCP request. `test-token` is only a dummy string illustrating structure; in integration tests, supply a valid test credential to isolate the Origin guard—otherwise you cannot tell an origin denial from a token error.

### 11.3. Testing Authentication Independent of Origin

Send a request to the endpoint **with no Origin** and no token. The server must reject it when policy requires authentication. Then use user A's valid token to invoke the tool reading user B's order; the business layer must deny access even though the request is authenticated.

### 11.4. Comprehensive Test Matrix

| ID | Client / Input | Primary Check | Expected Outcome |
| --- | --- | --- | --- |
| T1 | Browser, valid origin, POST preflight | CORS | Preflight allows needed methods/headers. |
| T2 | Browser, unknown origin | CORS + Origin guard | Preflight rejected; actual request never runs. |
| T3 | Client spoofing unknown Origin with valid token | Server-side Origin guard | Server rejects even though HTTP client ignores CORS. |
| T4 | Java Client, no Origin, no token | Authentication | Actual request rejected. |
| T5 | Java Client, no Origin, valid token | Auth + MCP | `initialize` and capabilities work if authorized. |
| T6 | Valid browser, expired token | Authentication | Rejected; returns no tools or sensitive data. |
| T7 | User A's token reading User B's order | Authorization | Does not return B's data. |
| T8 | Read-only token calling `create_refund` | Tool authorization | Rejected before any write occurs. |
| T9 | Streamable POST returning SSE | CORS + streaming | Browser reads stream when allowed; auth still mandatory. |
| T10 | Optional GET SSE, unknown Origin | Origin + auth | Serves no data to rejected origins. |
| T11 | Missing `Origin`, client sends fake token | Auth | Missing Origin never treated as sufficient permission. |
| T12 | `Mcp-Session-Id` belonging to another principal | Session binding | Cannot hijack another identity's session. |
| T13 | Cookie-session browser, POST lacks CSRF token | CSRF | Blocked by the chosen CSRF protection mechanism. |
| T14 | MCP tool result containing fake instructions | Prompt injection | Host treats content as data, ignoring external commands. |

In test environments, verify **actual side effects** of write tools rather than inspecting HTTP status alone. A response blocked from browser reading does not guarantee business logic did not run.

## 12. Secure Design for Local Servers and Behind Proxies

### 12.1. Local Servers

When an MCP Server runs locally for a single application on a user's machine:

- Bind to `127.0.0.1` or equivalent loopback when appropriate, avoiding unnecessary `0.0.0.0` exposure.
- Validate `Origin`, `Host`, and application policy to mitigate DNS rebinding.
- If exposing an HTTP endpoint alongside file-reading or local-command tools, still apply authentication/authorization proportionate to risk.
- Restrict filesystem, network, and process-account privileges.

STDIO servers do not use CORS because no browser HTTP requests travel over that channel; that does not mean STDIO tools are safe by default. Authorization and input validation remain essential.

### 12.2. Servers Behind a Reverse Proxy

For MCP Servers behind an ingress/load balancer:

1. Enforce TLS at the appropriate boundary and secure proxy → app connections.
2. Ensure the proxy preserves or forwards `Origin`, `Authorization`, and required MCP headers per policy.
3. Trust `Forwarded` or `X-Forwarded-*` only from explicitly trusted proxies; never accept them arbitrarily from the Internet.
4. Do not let both the proxy and Spring Boot emit conflicting CORS headers.
5. For SSE, verify buffering, timeouts, connection closes, and response headers.
6. If using sessions, manage `Mcp-Session-Id` and principal/tenant binding, especially across multiple instances.

Gateway-level CORS/Origin checks can complement application-level checks, but be clear on **which component holds final responsibility** so proxies do not accidentally bypass a method or path.

## 13. Design Lab: Securing an Order HTTP MCP Server

**Scenario:** A team runs `support-assistant` written with Spring AI and `order-mcp-server` using Streamable HTTP exposing `get_order_status` and `create_refund`. The web app lives at `https://assistant.example.com`; the server lives at `https://mcp.example.com/mcp`. Staff hold scope `orders:read`; only an authorized group holds `refunds:create`.

**Tasks:**

1. Diagram the browser → Spring AI Host → MCP Server flow alongside a variant where the browser calls the MCP Server directly. Identify **at each HTTP boundary** which side needs CORS.
2. Define an explicit origin allowlist and show the preflight for `POST` carrying `Authorization` and `Content-Type: application/json`; explain why preflight is not authentication.
3. Design an Origin guard that rejects `https://evil.example` without automatically treating Origin-less requests as authorized to execute tools.
4. Configure bearer token, scope, and principal verification on the server; pass the verified principal into the business service.
5. For `get_order_status`, verify the caller can view that exact order and tenant. For `create_refund`, add scope checks, business eligibility checks, confirmation where needed, and idempotency.
6. Test a request with a valid Origin but no token; a request with a valid token reading an unauthorized order; a Java request with no Origin; and an SSE MCP response.
7. Simulate the browser blocking response reading after a write tool was invoked. Demonstrate reconciliation so a refund is never issued twice.

**Completion criteria:** The learner distinguishes CORS, Origin, and authentication/authorization through concrete behavior; the server rejects invalid origins; unauthorized clients neither read nor write data; Spring AI `ChatClient` receives only Host-permitted tools; and HTTP/SSE plus the MCP handshake operate within security policy.

## 14. Knowledge Self-Check

**1. If the browser refuses to let JavaScript read a response due to CORS, does that guarantee `create_refund` never ran?**

No. CORS can block JavaScript from reading the response after the request was sent or even processed. Block unauthorized calls server-side and check business state.

**2. Why can a Java MCP Client call the server even when a Browser Client is blocked by CORS?**

Because CORS is enforced by browsers. A Java HTTP client is not subject to browser CORS enforcement, though it must still satisfy server HTTP policies, authentication, and authorization.

**3. Is checking `Origin` enough to prove user identity?**

No. `Origin` can be spoofed by non-browser clients. The server requires credential authentication and resource/tool authorization.

**4. Why does `OPTIONS /mcp` normally not require a bearer token?**

Because it is a browser-sent CORS preflight asking about permitted methods and headers. Real requests require tokens and are checked separately. Permitting preflight does not open business endpoints.

**5. Is a valid JWT enough to view anyone's order?**

No. A valid JWT only authenticates the principal and claims; the service must verify scopes, owner/tenant matching, and order-specific policies.

**6. Can `Mcp-Session-Id` replace the `Authorization` header?**

No. It identifies an MCP session if the server uses sessions; it proves neither identity nor permissions.

**7. When migrating an MCP Server from STDIO to Streamable HTTP, can all security assumptions stay the same?**

No. HTTP introduces network exposure, headers, origins, CORS, and corresponding authn/authz mechanisms. Business logic still protects data, but transport-boundary security must be redesigned.

---

**Key takeaway:** **CORS** is a **browser** mechanism governing whether JavaScript can read cross-origin responses; **Origin validation** is a **server** policy rejecting unauthorized web origins, especially critical for HTTP MCP and DNS rebinding; **authentication/authorization** decides **who** may use tools and **which data** they can access. When deploying an MCP Server with Spring AI, configure all three layers for their exact responsibilities and test preflight, real requests, SSE, and business permissions separately—never substitute one mechanism for the other two.
