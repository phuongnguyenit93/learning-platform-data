# 401, WWW-Authenticate, and Differences from 403

When designing REST APIs, HTTP status codes do not merely represent technical outcomes—they are part of the **contract between client and server**. A client receiving `401 Unauthorized` typically needs to supply or refresh authentication credentials; a client receiving `403 Forbidden` typically needs to stop the operation and handle an access-rights issue. If an API uses these two codes arbitrarily, web/mobile apps may loop infinitely refreshing tokens, log users out unnecessarily, or show misleading messages.

This lesson belongs to the **Status Codes** chapter in the **INTEGRATION_API_REST** track. Its focus is the HTTP semantics of `401`, rules for using the `WWW-Authenticate` response header, distinguishing it from `403`, when to consider `404`, and how to implement, document in OpenAPI, and test with Java/Spring Security or equivalent stacks. Examples use OAuth 2.0 Bearer tokens, though the HTTP principles apply far beyond one framework.

## 1. Understanding the Exact Question Each Code Answers

| Response | Core Question | Typical Meaning in Bearer-Token-Protected REST APIs | Appropriate Client Action |
|---|---|---|---|
| **401 Unauthorized** | Are valid authentication credentials present for the target resource? | Missing token, expired token, bad signature, wrong issuer/audience, or rejected token. | Supply a valid token, attempt a **bounded** session refresh, or prompt login. |
| **403 Forbidden** | Does the server permit performing this action? | Token may be valid, yet lacks permissions/scopes, belongs to another tenant, or is blocked by policy. | Do not repeat the exact same request futilely; report insufficient permission or use an authorized account. |
| **404 Not Found** | Can this resource be disclosed to the client? | Resource does not exist; sometimes used to **hide the existence** of a forbidden resource. | Treat as resource not found per contract; do not draw definite conclusions about permissions. |

The standard reason phrase `Unauthorized` for `401` is misleading: in API practice, it primarily indicates **valid authentication is required**. By contrast, `403` means the server understood the request but refuses to fulfill it. `403` **does not require** a logged-in user: a server can also reject an unauthenticated public request under an identity-independent policy. The table above is a common design guideline, not an absolute definition that "401 means not logged in, 403 means logged in."

## 2. Semantics of 401 Under HTTP

Under HTTP Semantics (RFC 9110), `401 Unauthorized` indicates the request lacks valid authentication credentials for the target resource. When returning `401`, the server **must** send at least one challenge applicable to that resource in the **`WWW-Authenticate`** header.

Example request to read an order requiring a Bearer token when the client sent no token:

```http
GET /api/v1/orders/ord-1001 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "A valid access token is required."
}
```

Key takeaways:

- `WWW-Authenticate` appears in the **response** and tells which authentication schemes the server accepts for the resource.
- `Authorization` appears in the **request** and carries the credentials sent by the client, e.g., `Authorization: Bearer <access_token>`.
- `realm="orders"` is a challenge parameter describing the protection scope; it is **not** a tenant name or permission list, nor does it prove user identity.
- A JSON body can help the client display errors, yet a body **does not replace** the obligation to send `WWW-Authenticate` in a `401` response.
- `Cache-Control: no-store` is a prudent choice for identity-related or sensitive responses. Cache policies for other responses must be designed per resource.

If a token is present but no longer valid, the client can still receive `401`:

```http
GET /api/v1/orders/ord-1001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <expired_access_token>
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401,
  "detail": "Supply a valid access token."
}
```

Never echo raw tokens, signatures, sensitive identity claims, or cryptographic verification internals in error messages. The client only needs to know the token was rejected and how to proceed per contract.

## 3. What Is WWW-Authenticate and Why Does It Matter?

`WWW-Authenticate` is an **HTTP authentication challenge**. A challenge consists of an **authentication scheme** name and optional parameters; it describes how the client can satisfy authentication requirements.

| Example Challenge | Interpretation | Implementation Notes |
|---|---|---|
| `WWW-Authenticate: Bearer realm="orders"` | Endpoint accepts Bearer access tokens. | Suits APIs using OAuth 2.0 Bearer tokens; `realm` is informational only. |
| `WWW-Authenticate: Bearer realm="orders", error="invalid_token"` | Submitted Bearer token is invalid/rejected. | Typically accompanies `401`. |
| `WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"` | Token lacks required scope; server indicates needed scope if policy permits disclosure. | Per OAuth 2.0 Bearer, typically accompanies **`403`**. |
| `WWW-Authenticate: Basic realm="internal-tools", charset="UTF-8"` | Requests HTTP Basic authentication. | Advertise only if the service truly supports Basic; must use TLS to protect credentials in transit. |

Servers may emit multiple challenges if multiple schemes are supported, while following HTTP syntax and avoiding misleading clients into thinking an unsupported scheme exists. **Never add a Basic challenge** to a REST API just because a library includes Basic support; browsers may pop up unwanted login dialogs.

### 3.1. What This Header Does Not Do

`WWW-Authenticate` does not issue tokens, refresh sessions, determine user roles, or replace resource-level authorization checks. It is a **description of the authentication method to satisfy**, not an authorization mechanism.

Some cookie/session-based or custom-auth APIs return `401` without a challenge. That happens in practice yet **does not conform to HTTP's requirement for 401 responses**. For new APIs, design explicit schemes/challenges; if a web UI relies on redirecting to a login page, separate browser navigation flows from the API's HTTP contract.

### 3.2. Distinguishing from Proxy Authentication

`407 Proxy Authentication Required` is used when a **proxy** requires authentication; the corresponding challenge header is `Proxy-Authenticate`. An application server requiring login to access orders uses `401` + `WWW-Authenticate`, not `407`.

## 4. When to Use 403 Forbidden?

Under HTTP Semantics, `403 Forbidden` indicates the server understood the request but **refuses to authorize it**. If credentials were provided, `403` normally expresses that those credentials do not grant permission for the requested action. Resending **the same request with the same credentials** usually will not help.

Example of a user with a valid `orders:read` token trying an operation requiring `orders:write`:

```http
PATCH /api/v1/orders/ord-1001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <valid_read_only_access_token>
Content-Type: application/json

{"note": "Deliver before 17:00"}
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "detail": "Your account cannot perform this action."
}
```

In this example, `WWW-Authenticate` on a `403` response is **Bearer token error info per RFC 6750**, telling the client which scope is missing; HTTP's mandatory challenge rule applies to **401**, not requiring every 403 to carry this header.

Another example: a user belongs to tenant A with `orders:read`, yet requests an order belonging to tenant B. The token is **not broken** and the scope is **not necessarily missing**; the failure is **per-resource/tenant authorization**. The API can return `403`, or `404` to hide the order's existence. Never blindly attach `error="insufficient_scope"` when the real issue is ownership or tenant boundaries.

### 4.1. 403 Causes Not Directly Tied to Scopes

A request can be denied because:

- The user does not belong to the resource's tenant or workspace.
- Their role allows reading but not editing, deleting, or exporting data.
- Sensitive actions require separate approval or separation-of-duties policies.
- Organizational policy restricts access by device posture, network, or account state.
- A CSRF protection rule rejects a browser-submitted mutation; distinguish this from session auth failure.

There is no rule that every business failure must be `403`. For instance, acting on a locked order state may fit `409 Conflict` better; syntactically invalid requests may need `400 Bad Request`. Choose codes by **HTTP cause and business contract**, not out of a habit of "every failure is 403."

## 5. Decision Table for 401, 403, and Easily Confused Codes

| Scenario | Usually Appropriate Code | Reason and Notes |
|---|---|---|
| Public resource, no login required | `200` or appropriate success code | Authentication is not mandatory on every endpoint. |
| Protected API, client sends no token | **`401`** + `WWW-Authenticate` | No valid credentials yet; missing token is not verified lack of permission. |
| Bad signature, expired, revoked, wrong `iss`/`aud` token | **`401`** + challenge (Bearer may add `invalid_token`) | Do not turn invalid tokens into 403. |
| Valid token lacking required scope | **`403`**; Bearer may add `insufficient_scope` | Identity verified, but action is forbidden. |
| Valid token, sufficient scope, actor outside record's tenant | **`403`** or **`404`** per policy | Must enforce authorization in the data-owning service; can hide existence. |
| Resource does not exist | **`404`** | Do not assume missing equals forbidden. |
| Malformed JSON body or invalid request parameter | `400` (or `422` depending on defined cases) | Distinct from authentication or authorization errors. |
| Valid token, record permitted, unmodifiable due to version/state conflict | `409 Conflict` | Resource state error, not automatically 403. |
| Request rate limit exceeded | `429 Too Many Requests` | May include `Retry-After`; cannot be fixed by refreshing tokens. |
| Proxy requires authentication | `407` + `Proxy-Authenticate` | Distinct from origin server resource protection. |
| API or service temporarily unavailable | `503 Service Unavailable` | Do not report missing permissions for real infrastructure outages. |

The diagram below is a reference decision path for an **authenticated endpoint**:

```mermaid
flowchart TD
  R[Client sends request] --> P{Route requires authentication?}
  P -- No --> Public[Process public resource]
  P -- Yes --> A{Credentials valid?}
  A -- No --> C401[401 + WWW-Authenticate]
  A -- Yes --> S{Sufficient scope / action permission?}
  S -- No --> C403[403; Bearer may report insufficient_scope]
  S -- Yes --> O{Allowed to access resource and tenant?}
  O -- No --> H[403 or 404 per policy]
  O -- Yes --> B[Execute business logic]
  B --> Z[Return status matching outcome]
```

This diagram simplifies execution order: in practice, resource ownership can be checked inside the same database query, or via a centralized policy decision point. The final outcome must still guarantee **unauthorized data is never read, modified, or leaked**.

## 6. Bearer Token Rules Under RFC 6750

OAuth 2.0 Bearer Token Usage (RFC 6750) defines both sending `Authorization: Bearer ...` and how resource servers report errors in `WWW-Authenticate`.

| Condition | Common HTTP Status | Appropriate Challenge |
|---|---|---|
| No authentication credentials provided | `401` | `Bearer realm="orders"`. When no token was sent, `error` is normally omitted. |
| Token sent but invalid or expired | `401` | `Bearer realm="orders", error="invalid_token"`. |
| Valid token lacking required scope | `403` | `Bearer realm="orders", error="insufficient_scope", scope="orders:write"` when scope disclosure is permitted. |
| Request passes malformed token or violates token transmission rules | Typically `400` with `invalid_request` per RFC 6750 cases | Do not equate request-formatting errors with expired credentials. |

The three canonical error values are `invalid_request`, `invalid_token`, and `insufficient_scope`. `error_description` or `error_uri` may be included with valid syntax. Descriptions must stay brief and **never leak** tokens, secrets, internal verifier config, or resources the client is not allowed to know about.

Crucially, **scopes are not the entirety of authorization policy**. A token carrying `orders:read` still cannot read every order in the system. Business services must verify target object, ownership, membership, tenant, state, and applicable policies.

### 6.1. JWT Is a Token Format, Not an Authorization Mechanism

Access tokens can be JWTs or opaque tokens. When accepting JWTs, an API normally must verify:

- Signature and allowed algorithms, selecting verification keys from trusted sources.
- `iss` (issuer), `aud` (audience), `exp` (expiry), `nbf` (not before), and contract-required claims.
- Scopes/authorities and client, tenant, or policy context if used by the system.
- Revocation, membership changes, or account disablement policies within acceptable latency.

If a token has an invalid signature or was issued for another API, **do not authenticate it and then return 403**; reject it at authentication. Only when the token is valid yet lacks permissions does authorization decide `403`/`404`. Decoding a JWT payload does not prove the signature is valid.

## 7. How Is a Request Flow Processed?

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway / Security Filter
    participant S as Order Service
    C->>G: GET /api/v1/orders/ord-1001 (no token)
    G-->>C: 401 + WWW-Authenticate: Bearer
    Note over C: Client obtains access token via valid flow
    C->>G: GET + Authorization: Bearer <valid token>
    G->>G: Verify token, issuer, audience, expiry
    G->>S: Forward verified identity/context securely
    S->>S: Check scope, membership, order permissions
    alt Unauthorized
      S-->>C: 403 or 404
    else Permitted
      S-->>C: 200 + order data
    end
```

The flow does not require a separate gateway: the same checks can run inside a Java/Spring application. The diagram **does not** imply re-logging in on every request. An access token may come from an earlier login flow; refresh flows must follow Identity Provider policies.

### 7.1. Case: Client Sends Tenant A's Bearer Token to Read Tenant B's Order

Suppose a user is properly authenticated and their token has `orders:read`, yet order `ord-2002` belongs to tenant B while the user only belongs to A. The server must never trust a client-supplied `tenantId=B` in URL, headers, or JSON. The service must bind queries to verified membership and check permissions on the order itself.

Two valid contracts:

- `403 Forbidden`: explicitly reports the request was denied due to lack of permission, if policy allows.
- `404 Not Found`: does not confirm whether the resource exists; useful to curb data leakage via guessable IDs.

If choosing 404 to conceal existence, be consistent across body, response size, list endpoints, search, caches, and side signals. **Never use 404 instead of checking permissions**; the system must genuinely block reading the data.

## 8. Choosing the Right Status Code for Web, Mobile, and Machine Callers

### 8.1. Web Applications

For SPAs or frontends calling JSON APIs with Bearer tokens, `401` signals checking auth state, performing at most one valid refresh/login flow, and safely retrying. For cookie/session server-rendered web apps, browsers may redirect to a login page during **page navigation flows**; however, if an endpoint is published as a JSON API, returning HTML login with `200` or silently redirecting breaks API clients.

With cookie-based authentication, enforce CSRF checks on mutations, `Secure`/`HttpOnly`/`SameSite` cookies per architecture, and session protection. A 403 from CSRF failure should be analyzed separately from a 403 due to missing scope; server logs should capture distinct internal reason codes.

### 8.2. Mobile Applications

Mobile apps are public clients, typically using Authorization Code + PKCE to acquire tokens. Upon receiving 401 due to an expired token, they can refresh via IdP-supported mechanisms; upon receiving 403 due to missing permissions, show appropriate access guidance instead of wiping a valid session. On flaky mobile networks, avoid simultaneously retrying network errors and refreshing tokens multiple times on write operations.

### 8.3. Server-to-Server

A service calling an API via OAuth client credentials or workload identity must also distinguish:

- `401`: invalid credentials or token meant for a different audience; check token issuance, caching, and rotation.
- `403`: service principal lacks scope or permission on the target resource; fix permission grants/policies through proper process instead of retrying infinitely.

Never grant system-wide admin scopes just to bypass 403s. Prefer least privilege and scope per action/resource.

## 9. Consistent Error Response Structure with Problem Details

RFC 9457 defines the **Problem Details** format for HTTP APIs, typically using `application/problem+json`. Sharing `type`, `title`, `status`, `detail`, and `instance` helps clients classify errors clearly.

Example `403` when resource is outside caller's access:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-7c15

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "This action is not allowed.",
  "instance": "/api/v1/orders/ord-2002",
  "code": "ACCESS_DENIED"
}
```

`code` is an **API-defined extension**, not a mandatory RFC 9457 field. Key principles:

1. Actual HTTP status is the primary source of truth; `status` in the body must match it when present.
2. `type` should identify a stable error category; `title` concise; `detail` helpful without leaking sensitive details.
3. `X-Request-ID` or trace ID aids log lookup; values must be system-controlled and disclose no secrets.
4. Never return internal role lists, policy names, other tenant IDs, or signature verification details to unauthorized callers.
5. Prefer stable application error codes for client UI decisions; never force clients to parse `detail` prose.

`WWW-Authenticate` must still appear on `401` responses even when the body uses Problem Details.

## 10. Implementation Example with Spring Boot and Spring Security

Example uses **Spring Boot 3 / Spring Security 6** modern configuration style. The app is a **stateless** REST API accepting only Bearer tokens in `Authorization` and no cookie logins. Appropriate Web, Security, and OAuth2 Resource Server dependencies are required.

### 10.1. Resource Server Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.com/realms/shop
```

`issuer-uri` lets Resource Server discover configuration and verify the issuer per framework setup. **You must verify audience** appropriately for your API via matching config/validators if defaults do not check `aud`. Real apps also need HTTPS configuration, proper public endpoints, and key/token revocation policies.

Example filter chain configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.PATCH, "/api/v1/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

**Limitations of this example:** disabling CSRF is only appropriate for stateless APIs accepting credentials via `Authorization` and not using automatically attached cookies to authenticate write requests. If your app also supports cookie/session logins, redesign CSRF protection rather than copying that line. In Spring Security, the `SCOPE_` prefix is the default convention when mapping scope claims to authorities; verify the mapping against tokens issued by your IdP.

In typical Resource Server flows:

- Missing or invalid Bearer token: authentication layer responds `401` with a Bearer challenge.
- Valid token lacking `SCOPE_orders:write` on PATCH: authorization layer returns `403`; the Bearer handler can place `insufficient_scope` in the challenge.
- A token with read scope still requires per-order authorization in the service. **Never rely solely on request matchers** to enforce tenant and ownership isolation.

### 10.2. Checking Resource Permissions in the Business Layer

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/api/v1/orders/{orderId}")
    public OrderDto getOrder(
            @PathVariable String orderId,
            JwtAuthenticationToken authentication) {
        String subject = authentication.getName();

        // findVisibleTo must verify membership, tenant, and order permissions.
        return orderService.findVisibleTo(subject, orderId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

`OrderService` and `OrderDto` here are illustrative application abstractions. In production, `findVisibleTo` must rely on verified identity and trusted permission data; you can use tenant-scoped queries or centralized policy checks, returning 404 if not found **or not disclosed**. Never filter data using a `tenantId` sent by the client in body/headers.

Avoid writing manual token-parsing code inside controllers when framework auth filters handle it. Also avoid global `try/catch (Exception)` returning 401 for everything: that hides database bugs, coding mistakes, and business errors.

### 10.3. Distinguishing AuthenticationEntryPoint and AccessDeniedHandler

In Spring Security, two common extension points are:

| Component | Scenario | Purpose |
|---|---|---|
| `AuthenticationEntryPoint` | Authentication needs to start or token is invalid | Builds `401` response with appropriate challenge. |
| `AccessDeniedHandler` | Request is denied after an authenticated security context exists | Builds `403` response; for Bearer may report `insufficient_scope`. |

With Resource Server, prefer Spring Security's default Bearer handling before customizing. When adding `application/problem+json`, **preserve status code semantics and challenge headers**, and test actual entry point/handler behavior. A custom exception handler ordered incorrectly in the filter chain can strip `WWW-Authenticate`.

## 11. Describing the 401/403 Contract in OpenAPI

When publishing an API, document security schemes and the two distinct error cases rather than writing a generic "authentication error."

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/v1/orders/{orderId}:
    get:
      summary: Read an order visible to the caller
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Authorized order representation
        "401":
          description: Missing or invalid access token
          headers:
            WWW-Authenticate:
              description: Bearer authentication challenge
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "403":
          description: The caller is not allowed to access the resource
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "404":
          description: Order is absent or hidden by access policy
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    ApiProblem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
```

`bearerFormat: JWT` is only a documentation hint for tools, not a mandate that every Bearer token be a JWT. If the real API uses OAuth 2.0 authorization flows and scopes described in OpenAPI, you can use `type: oauth2` with matching flows and scopes. In the design above, the REST API accepts Bearer access tokens and illustrates responses when tokens are missing or permissions are insufficient; fine-grained resource constraints are still enforced server-side.

If using client code generators, verify the SDK preserves HTTP status and response headers rather than collapsing all `4xx` responses into one untyped exception.

## 12. How Should Client Applications React?

A practical client strategy can be structured as:

```text
Receive response:
  2xx/3xx per contract   -> continue corresponding flow
  401                    -> if valid refresh exists and not yet tried:
                              refresh token once, synchronize refresh
                              resend request if safe
                           otherwise:
                              prompt re-authentication
  403                    -> stop auto-retrying due to missing permission
                           display clear message or access-request guidance
  404                    -> display not found/not disclosed
  429                    -> respect Retry-After/backoff where appropriate
  5xx                    -> follow retry policy and operation idempotency
```

**Do not refresh tokens on every 403.** A token can be completely valid yet lack scope or belong to another tenant. Repeatedly refreshing will not change permissions. **Never loop infinitely on 401.** A browser issuing concurrent requests should use a single-flight/lock mechanism for refresh so dozens of requests do not refresh simultaneously and overwrite newer tokens.

For `POST`/`PATCH` with side effects, evaluate idempotency before replaying. If the first request created an order and the client disconnected before receiving the response, retrying can create duplicates; use idempotency keys and server handling when appropriate. When auth errors are blocked before business logic runs, retrying after refresh can make sense, though never assume every intermediary has zero side effects in all scenarios.

### 12.1. CORS and Reading Headers in Browsers

For cross-origin APIs, browsers enforce CORS on error responses as well. Misconfigured CORS causes JavaScript to see a CORS/network error instead of reading response status and Problem Details. If the frontend needs to read `WWW-Authenticate`, the server must expose it via:

```http
Access-Control-Expose-Headers: WWW-Authenticate
```

Also permit the right origins, methods, and request headers. CORS **is not authentication or authorization**; opening `Access-Control-Allow-Origin` does not grant access to read orders when the server enforces auth properly, nor does blocking origins protect an API against non-browser clients.

### 12.2. Caching and Logging Concerns

Never publicly cache responses containing private information or per-user/per-tenant authorization states. For sensitive authn/authz errors, `Cache-Control: no-store` reduces the risk of reusing responses improperly; if caching per identity, configure strict cache keys and Authorization rules. Never log raw `Authorization` headers, session cookies, refresh tokens, or error messages containing secrets.

## 13. Testing with HTTP and Spring Security

### 13.1. Manual Verification via curl

```bash
# No credentials: expect 401 and WWW-Authenticate with Bearer.
curl -i https://api.example.com/api/v1/orders/ord-1001

# Invalid credentials: expect 401, Bearer invalid_token.
curl -i \
  -H "Authorization: Bearer invalid-example-token" \
  https://api.example.com/api/v1/orders/ord-1001

# Valid credentials lacking permission: expect 403 per policy.
# In real terminals, obtain tokens via an approved secure mechanism.
curl -i \
  -H "Authorization: Bearer <valid_read_only_token>" \
  -X PATCH \
  -H "Content-Type: application/json" \
  -d '{"note":"updated"}' \
  https://api.example.com/api/v1/orders/ord-1001
```

Examples use placeholder URLs and tokens, not a real API. Never put real tokens into shell history, shared logs, or documentation; manage test credentials via environment mechanisms when running tests.

### 13.2. Input/Output Test Matrix

| Test ID | Input | Expected HTTP Status | Headers/Body to Verify |
|---|---|---|---|
| AUTH-01 | Missing Authorization on protected endpoint | `401` | Has `WWW-Authenticate: Bearer...`; error body leaks no data. |
| AUTH-02 | Expired token | `401` | Has challenge and `invalid_token` if using Bearer convention. |
| AUTH-03 | Token with bad signature | `401` | Business logic must not execute; no sensitive crypto reason returned. |
| AUTH-04 | Valid signature, wrong audience | `401` | Rejects tokens issued for other APIs. |
| AUTH-05 | Valid token with `orders:read` reading permitted order | `200` | Body matches actor/tenant data. |
| AUTH-06 | Token only has `orders:read` calling PATCH requiring `orders:write` | `403` | May include `insufficient_scope`; data unchanged. |
| AUTH-07 | Token has `orders:read` accessing another tenant's order | `403` or `404` | Per contract; no cross-tenant data/metadata leaked. |
| AUTH-08 | User loses tenant membership after token issuance | Per revocation policy | No access beyond allowed window; test permission cache/TTL. |
| AUTH-09 | Public route called without token | Appropriate success code | Not blindly rejecting every tokenless request as 401. |
| AUTH-10 | Malformed token header or duplicate token delivery methods | `400`/`401` per error and RFC 6750 | Test parsing and challenge contract; must not produce 500. |
| AUTH-11 | Proxy requires authentication | `407` | `Proxy-Authenticate` from proxy; not misattributed to origin server. |
| AUTH-12 | CORS preflight and 401/403 responses in web app | Per endpoint/CORS config | Client reads status/error when origin allowed; no CORS bypass. |

When testing 403 and 404, verify **data state after the request**, not just the HTTP status. A request might return 403 after executing side effects if authorization was placed too late; that is a critical bug.

### 13.3. MockMvc Example

Using `spring-security-test`, you can write tests for filter behavior:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderApiSecurityTest {
    @Autowired
    MockMvc mvc;

    @Test
    void anonymousRequestGets401WithChallenge() throws Exception {
        mvc.perform(get("/api/v1/orders/ord-1001"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")));
    }

    @Test
    void validTokenWithoutRequiredScopeGets403() throws Exception {
        mvc.perform(get("/api/v1/orders/ord-1001")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_profile:read"))))
            .andExpect(status().isForbidden());
    }
}
```

`jwt()` in Spring Security Test **constructs a mock JWT context**, useful for testing authorization yet **does not prove** production actually verifies signatures, issuers, and audiences properly. Add separate integration/contract tests with bad signatures, wrong audiences, expired tokens, and real decoder configuration. Similarly, testing missing scope at the filter does not replace testing cross-tenant denial in Order Service.

## 14. Common Design Mistakes

1. **Returning 403 when a token expires:** the client does not know to refresh the session and wrongly shows "no permission." Return 401 with an appropriate challenge.
2. **Returning 401 when lacking a role or record ownership:** the client endlessly refreshes tokens and keeps failing; use 403 or 404 per policy.
3. **Returning 401 without WWW-Authenticate:** drops the challenge required by HTTP; clients/gateways or standard tooling cannot identify the auth scheme.
4. **Using 403 to mask server errors:** backend DB connection fails yet logs "forbidden," hiding outages from ops. Classify errors by true cause.
5. **Confusing 401/403 with CORS:** frontend cannot read responses due to missing CORS headers, or gets 403 from CSRF, leading to false conclusions about Bearer token scopes. Inspect network responses, server logs, and auth flows.
6. **Checking scopes only at the gateway:** token holds read scope yet swaps IDs to reach another tenant's resources. Enforce object and tenant authorization in the service/data layer.
7. **Putting sensitive info in `error_description`:** accidentally exposes verifier config, tenant lists, tokens, or internal policies. Use stable error codes and generic messages.
8. **Auto-refreshing on every 4xx:** triggers request storms, unsafe write retries, and masks authorization bugs. Distinguish errors before retrying.
9. **OpenAPI documenting only 200:** client generators skip contracts for 401/403, ignore headers, and lack clear error handling.
10. **Equating 403 with being logged in:** 403 expresses server refusal; some prohibitions apply regardless of identity. Evaluate endpoint semantics and context.

## 15. Practice Exercise: Designing and Verifying an Error Contract

### Problem Statement

A document management REST API defines three permissions: `documents:read`, `documents:write`, `documents:share`. Each document belongs to a workspace. User Lan is a Viewer in workspace A; user Minh is an Editor in workspace B. The API has:

- `GET /api/v1/documents/{documentId}`: view a document.
- `PATCH /api/v1/documents/{documentId}`: edit content.
- `POST /api/v1/documents/{documentId}/shares`: grant share permissions.

Initially, the server returned `403` for all expired tokens, missing scopes, and cross-workspace document accesses. The frontend redirected users to login on every 403; even after logging in again, they still could not view documents in another workspace.

**Requirements:**

1. Redesign the `401` and `403` contract (along with a `404` ID-hiding policy if needed), explaining the rationale for each code.
2. Write HTTP responses including `WWW-Authenticate` for missing token, expired token, and missing `documents:share` scope.
3. Identify where scopes are checked and where membership/ownership is checked; if behind a gateway, what must the service still check?
4. Propose how the frontend distinguishes missing authentication, insufficient permission, and undisclosed resources; define refresh and retry rules.
5. Write at least six test cases (positive/negative), verifying data state after PATCH/POST requests.
6. Document error responses in OpenAPI and verify corresponding headers.

### Suggested Answers

| Request | Suggested Outcome | Why |
|---|---|---|
| No token calling protected GET document | `401` + `WWW-Authenticate: Bearer realm="documents"` | No valid credentials. |
| Expired token calling PATCH | `401` + Bearer `error="invalid_token"` | Token rejected prior to authorization. |
| Valid token with read calling share endpoint | `403` + Bearer `error="insufficient_scope"`, optionally `scope="documents:share"` | Lacks action permission. |
| Lan has read calling document in workspace B | `403` or `404` per policy | Scope does not grant access to a specific document. |
| Minh edits document in B with write and valid business rules | `200` or appropriate success code | Passed authentication, scope, and resource authorization. |
| Non-existent document ID | `404` | No resource to return. |

Verification must not stop at HTTP status codes: workspace B's document **must remain unmodified** by Lan's request; sharing operations must not implicitly grant rights to other users; audit logs must not leak another workspace's data.

## 16. Pre-Release REST API Checklist

- [ ] Each endpoint clearly states whether it requires authentication or is public.
- [ ] 401 is used when valid credentials are missing, accompanied by at least one applicable `WWW-Authenticate` challenge.
- [ ] For Bearer tokens, `invalid_token` (usually 401), `insufficient_scope` (usually 403), and `invalid_request` are distinguished per RFC 6750.
- [ ] 403 is used for actions denied by permissions/policy; does not trigger infinite token refreshes.
- [ ] Clear policy exists for using 404 to hide resource existence.
- [ ] Actual verification covers signatures, issuer, audience, expiry, and token policies; scopes never replace resource/tenant permissions.
- [ ] Errors use a consistent structure (e.g., Problem Details) without leaking sensitive data.
- [ ] OpenAPI describes security schemes, 401/403/404, error responses, and `WWW-Authenticate`.
- [ ] Frontend/mobile/backend clients implement single refresh, safe retries, and never refresh on every 403.
- [ ] Response headers, CORS, caching, and data permissions are verified via integration tests, not mocked authorization alone.
- [ ] Monitoring separates 401/403 rates, authentication errors, authorization errors, and 5xx to catch misconfigurations or attacks.

## 17. Standards Reference

- **RFC 9110 — HTTP Semantics:** defines status codes, the `WWW-Authenticate` requirement on 401 responses, and semantics of 403/404/407. See https://www.rfc-editor.org/rfc/rfc9110.html.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** defines Bearer challenges and `invalid_request`, `invalid_token`, `insufficient_scope` errors. See https://www.rfc-editor.org/rfc/rfc6750.html.
- **RFC 9457 — Problem Details for HTTP APIs:** machine-readable error format with `application/problem+json`. See https://www.rfc-editor.org/rfc/rfc9457.html.
- **OpenAPI Specification 3.1:** structure of `securitySchemes` and response/header descriptions. See https://spec.openapis.org/oas/v3.1.0.

**Key takeaway:** `401` means **valid credentials are absent for a protected resource** and must carry a `WWW-Authenticate` challenge; `403` means **the server refuses to fulfill** the request, usually due to insufficient permissions even with a valid token. In secure REST APIs, picking the right status code is only the first step: you must verify tokens, enforce scopes and per-resource/tenant permissions, protect data, and test client behavior too.
