# 401 Unauthorized and 403 Forbidden: Authentication vs. Authorization

An HTTP request can have the right URL, right method, and valid body yet still be rejected by the server due to **identity** or **access rights**. The two most common status codes here are **`401 Unauthorized`** and **`403 Forbidden`**. The name `Unauthorized` on `401` is notoriously misleading: under HTTP semantics, `401` primarily concerns **authentication**, whereas `403` expresses that the server **understood the request yet refuses to authorize it**, typically due to **authorization** or access policy.

This article belongs to the **Status Codes** chapter in the HTTP request–response journey. When analyzing `401` or `403`, read **URL, method, request headers, response headers, body, HTTP version, connection, and intermediary components** together. Just seeing "Access denied" in a UI is not enough to know why the request failed.

> **Quick mnemonic:** **`401` usually asks "Have you proven your identity with valid credentials?"**; **`403` usually says "I understand the request, but I refuse to allow it."** Do not turn this mnemonic into a rigid rule that **every `403` happens only after logging in**.

## 1. Distinguishing Authentication and Authorization

These two checks serve different purposes:

1. **Authentication:** The system determines who or which entity the client represents. Examples include checking a session cookie, access token, request signature, or Basic authentication credentials.
2. **Authorization:** The system decides whether the identified entity **is permitted to perform a specific action on a specific resource**. Examples include checking whether a user may view another customer's invoice, delete a report, or change admin roles.

### Everyday Analogy

An employee entering an office building:

- Without a valid badge: security has not verified identity → analogous to **`401`**.
- With a valid badge, but not in the group allowed into the server room: identity is known, yet **permission is lacking** → analogous to **`403`**.
- If the facility does not want to reveal a secret room even exists: it might intentionally return **`404 Not Found`** to unauthorized people, if policy dictates.

The analogy only aids intuition and does not replace HTTP rules: **`403` can also stem from identity-independent policies** (such as network-location blocks, server configuration, or resource protection policies).

| Question | Authentication | Authorization |
|---|---|---|
| What must be established? | Which identity is the client proving? | What is that identity/context allowed to do on this resource? |
| Data typically inspected | Token, session cookie, credentials, signature | Role, permission, scope, ownership, tenant, resource state |
| Typical HTTP error | **`401 Unauthorized`** | **`403 Forbidden`** |
| Client action | Supply/refresh credentials, re-authenticate if needed | Stop disallowed operation, request permission, or choose a permitted resource |
| What to avoid | Retrying a token endlessly when the server rejects it | Resending the exact same request or tampering with roles client-side |

## 2. `401 Unauthorized`: Request Lacks Valid Authentication Credentials

Per HTTP Semantics (RFC 9110), `401` indicates that the request **has not been applied** because it **lacks valid authentication credentials for the target resource**. This can happen when:

- The request omits credentials for an endpoint requiring HTTP authentication.
- The client sends an access token that is expired, revoked, malformed, or unacceptable.
- Credentials are present, yet cannot authenticate in the current resource/realm context.

A crucial rule: **A server generating a `401` response MUST send at least one challenge in the `WWW-Authenticate` header applicable to the target resource.** This is a requirement of the HTTP authentication framework, not merely an API convention.

### Example 1 — No Token Sent

Client:

```http
GET /api/profile/me HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="users"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Valid authentication credentials are required to access this resource."
}
```

`401` is the **response** status. The server's `WWW-Authenticate` header supplies the **challenge**: here, the resource accepts HTTP Bearer authentication with realm `users`. The JSON body describes the error for client display or safe logging; it **does not replace** `WWW-Authenticate`.

A client with proper credentials can send a new request:

```http
GET /api/profile/me HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid-access-token>
Accept: application/json

```

If the token is valid and the user has read permission, the server can reply:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":7,"displayName":"An"}
```

**There is no guarantee that adding a token will always yield `200`**. The server still checks authorization, resource existence, request method, and application preconditions.

### Example 2 — Expired or Invalid Token

If the client sent a Bearer token that the server rejects, the response can be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="users", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Invalid access token",
  "status": 401,
  "detail": "The authentication credentials are no longer valid."
}
```

The `error="invalid_token"` parameter has semantics defined in **RFC 6750** for Bearer tokens, typically used when a token is expired, revoked, malformed, or otherwise invalid. The client can run a token-refresh flow **if supported by the application**, and then retry per policy. `401` **does not promise that refreshing the token will succeed**.

**Never expose tokens, refresh tokens, or signature-verification internals** in error bodies, URLs, logs, or UI messages. Information returned to the client should suffice for the next step without helping attackers probe secrets.

### `WWW-Authenticate` vs. `Authorization`

| Header | Direction | Role |
|---|---|---|
| **`WWW-Authenticate`** | **Response** from server | Announces authentication challenge/requirements for the resource |
| **`Authorization`** | **Request** from client | Supplies credentials proving identity/access |
| **`Proxy-Authenticate`** | **Response** from proxy | Authentication challenge from a proxy, not the origin server |
| **`Proxy-Authorization`** | **Request** from client to proxy | Credentials intended for the proxy under its scheme |

Do not confuse **`401 Unauthorized`** (authenticating to the target server) with **`407 Proxy Authentication Required`** (authenticating to a proxy). They use distinct challenge headers.

## 3. `403 Forbidden`: Server Understands Request Yet Refuses It

`403 Forbidden` indicates the server **understood the request** yet **refuses to authorize it**. If the request included credentials and the server determined they lack sufficient rights, `403` fits in many cases.

Common causes that can produce `403`:

- A valid user only holds role `viewer` yet calls an admin-only deletion endpoint.
- User A tries to read a resource owned by User B when the API disallows it.
- A valid service token lacks the required OAuth scope.
- A CDN/gateway policy blocks access by IP, network, geography, or security rules.
- The server refuses to fulfill the request for policy reasons it chooses not to detail.

**`403` does not strictly imply "login succeeded."** A server can reject a request without inspecting identity—for example, a path forbidden to all clients. If the actual problem is missing/invalid HTTP credentials that need supplying or replacing, `401` with a challenge usually expresses it more accurately.

### Example 1 — Authenticated Yet Not Permitted to Delete

Client sends:

```http
DELETE /api/reports/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <viewer-token>

```

The server knows the caller has role `viewer` and denies deletion:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Forbidden",
  "status": 403,
  "detail": "Account lacks permission to delete reports."
}
```

Resending the **same request with the same credentials** rarely fixes this. The client should display an access-denied state, stop retrying the action, and guide the user to an access-request workflow if the product offers one.

### Example 2 — Valid Token Lacking Scope

With OAuth 2.0 Bearer tokens, RFC 6750 defines `insufficient_scope`. A resource server can respond:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports", error="insufficient_scope", scope="reports:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Insufficient scope",
  "status": 403,
  "detail": "The token is not permitted to perform this operation."
}
```

`WWW-Authenticate` is **not mandatory on every `403` response**. However, with Bearer authentication it can describe the error and required scope per RFC 6750. Servers should only expose detailed scope names if security policy permits, since permission metadata can reveal application structure.

Clients must never edit `scope` inside a payload or grant themselves permissions. **Authorization must be enforced on the server**; a token with additional scopes can only be issued through the system's legitimate authorization flow.

## 4. Decision Table: Choosing `401`, `403`, or `404`

| Scenario | Typically Appropriate Code | Why? |
|---|---|---|
| Endpoint requires a Bearer token; request **sends no token** | **`401 Unauthorized`** | Lacks valid credentials; server sends `WWW-Authenticate` |
| Request sends an **expired/revoked** access token | **`401 Unauthorized`** | Credentials are no longer valid; may challenge with `invalid_token` |
| Valid credentials, user **lacks permission to delete** | **`403 Forbidden`** | Determined not allowed to perform the action |
| Valid token, **missing OAuth scope** | **`403 Forbidden`** | Typically uses `insufficient_scope` under Bearer token rules |
| Path blocked by server policy for everyone | **`403 Forbidden`** | Server refuses execution, not necessarily tied to authentication |
| Resource genuinely **does not exist** | **`404 Not Found`** | No target representation/resource found per API semantics |
| Resource exists, yet server **wishes to hide its existence** from unauthorized users | **`404 Not Found`** may be used | HTTP allows concealing the existence of forbidden resources |
| Request JSON has invalid syntax | **`400 Bad Request`** | Request structure error, not a permissions issue |
| HTTP method not supported on the resource | **`405 Method Not Allowed`** | Server does not support that method for the target resource; `Allow` is sent per rules |
| Proxy requires client to authenticate with the proxy | **`407 Proxy Authentication Required`** | Uses `Proxy-Authenticate`, distinct from `401` |

These rows describe **semantic guidelines**, not claims that every system shares the same policy. For sensitive resources, servers may deliberately avoid distinguishing "does not exist" from "forbidden" in responses to prevent information disclosure.

### Decision Flowchart

```mermaid
flowchart TD
    A[Receive HTTP request] --> B{Is request syntactically valid?}
    B -->|No| C[400 or appropriate request error]
    B -->|Yes| D{Does resource require HTTP authentication?}
    D -->|Yes| E{Are credentials valid?}
    E -->|No| F[401 + WWW-Authenticate]
    E -->|Yes| G{Is action authorized?}
    D -->|No| G
    G -->|No| H{Need to hide resource existence?}
    H -->|Yes| I[404 per policy]
    H -->|No| J[403 Forbidden]
    G -->|Yes| K[Evaluate resource, method, payload, and outcome]
```

This diagram is a **pedagogical model** for common cases. Real evaluation order can vary: a server might authenticate before parsing sensitive bodies, or block an IP right at the gateway. What matters is that the **returned status accurately expresses the decision** without leaking unauthorized data.

## 5. Complete Flow: Missing Token → Has Token → Lacks Permission → Allowed

Suppose an API exposes `GET /api/documents/42`. Document `42` belongs to organization A and is readable by members granted `documents:read`.

### Step 1 — Unauthenticated

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Cache-Control: no-store
Content-Length: 0

```

The server has not received suitable credentials and returns no document content.

### Step 2 — Authenticated, Lacking Permission on Document

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid-token-of-another-user>
Accept: application/json

```

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Forbidden","status":403}
```

The token was accepted, yet the request **is not permitted to access** the document under policy. In systems wishing to conceal document IDs from unauthorized users, the server can choose `404` here.

### Step 3 — Suitable Credentials and Permission

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid-authorized-token>
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "document-42-v5"

{"id":42,"title":"HTTP request-response","ownerId":7}
```

The request succeeds because **authentication is valid** and **authorization matches**. The body and `ETag` are returned only when resource policy permits. If the same resource receives cache conditions like `If-None-Match`, the server must verify **access rights before returning any response permitting data reuse**; `304 Not Modified` is not a way to bypass authorization.

### Illustrative Timeline

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as API server
    C->>A: GET /api/documents/42 (no token)
    A-->>C: 401 + WWW-Authenticate: Bearer
    Note over C: User logs in / client obtains valid credentials
    C->>A: GET /api/documents/42 (token lacking permission)
    A-->>C: 403 Forbidden
    Note over C: Do not retry infinitely with same permissions
    Note over C: Permission may be granted through a valid workflow
    C->>A: GET /api/documents/42 (authorized token)
    A-->>C: 200 OK + document data
```

This diagram does not mean the client **can elevate its own permissions**: that action is performed solely by the authentication/authorization system or an authorized administrator.

## 6. HTTP Authentication: Basic, Bearer, and Session Cookies

HTTP defines a framework for **authentication challenges**. Applications can employ different schemes; understanding the scheme clarifies how to read `401` and what the client should do next.

### Basic Authentication

A server can demand Basic authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="admin-area", charset="UTF-8"
Content-Length: 0

```

The client replies with an `Authorization: Basic ...` header containing the username and password encoded per the Basic format. **Base64 is not security encryption**; it merely encodes bytes into transmittable characters. Therefore, **never use Basic authentication over unencrypted HTTP** when credentials must stay secret; use HTTPS/TLS and consider stronger authentication methods.

`realm` identifies the **protection space** of the resource. `realm="admin-area"` is neither a username nor a permission; it is a challenge parameter distinguishing authentication scopes.

### Bearer Authentication

`Bearer` uses an access token to invoke APIs:

```http
GET /api/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

Bearer tokens have a key property: **anyone possessing a valid token can exercise the rights it carries**, if accepted by the server. Keep tokens confidential, use HTTPS, scope and expire them tightly, and handle revocation properly. Never put tokens in URL query strings, logs, or error messages.

Under RFC 6750, two situations are commonly separated:

| Issue | Typical Response | Example Challenge |
|---|---|---|
| Invalid/expired token | **`401`** | `WWW-Authenticate: Bearer realm="api", error="invalid_token"` |
| Valid token lacking scope | **`403`** | `WWW-Authenticate: Bearer realm="api", error="insufficient_scope", scope="reports:write"` |

For **requests with no authentication info at all**, a Bearer server can return `Bearer realm="api"` **without an `error` detail** to avoid unnecessary disclosure.

### Session Cookies and Web Interfaces

A web app may rely on session cookies instead of having the client set `Authorization` manually. Example request:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=<session-id>

```

The server validates the session and checks permissions. When a session is invalid, web apps might **redirect to a login page** in browser UI flows or return an appropriate API error. However, **if returning `401`**, the server must still comply with HTTP's **`WWW-Authenticate`** requirement.

**Do not confuse an invalid session with missing permissions.** An expired session usually requires re-authentication; a logged-in member barred from an admin area is an authorization failure. Cookie flags (`HttpOnly`, `Secure`, `SameSite`), HTTPS, and CSRF protections must still be properly enforced with sessions.

## 7. Roles, Permissions, Scopes, Ownership, and Tenants

Authentication can establish a user ID, yet **that does not mean the user can access every valid resource ID**. Authorization often has multiple layers:

| Model / Factor | Example | Check Question |
|---|---|---|
| **Role-based (RBAC)** | `viewer`, `editor`, `admin` | Is this role allowed to invoke this action? |
| **Permission** | `invoice:delete` | Does this identity hold the specific operation permission? |
| **OAuth scope** | `reports:read` | Does this token hold the required access scope? |
| **Ownership** | `document.ownerId == currentUser.id` | Does the resource belong to or is it shared with the caller? |
| **Tenant / organization** | `document.tenantId == currentTenant.id` | Does the data belong to the client's organization? |
| **Attribute-based (ABAC)** | Reports viewable only within permitted hours | Do user/resource/context attributes satisfy policy? |

### Serious Pitfall: Trusting the Client

Never merely hide a `Delete` button in the UI and assume deletion is protected. Any client can send directly:

```http
DELETE /api/documents/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <viewer-token>

```

**The server must enforce actual permissions for this exact request.** Likewise, if an API fetches resources by path ID such as `GET /api/users/8/private`, checking "is the token valid" is insufficient: verify whether the current user is allowed to read user `8`'s data. Omitting object-level authorization checks leads to unauthorized access to other users' data (*broken object-level authorization*).

### `403` vs. `404` to Avoid Exposing Resources

RFC 9110 lets an origin server wishing to **hide the current existence of a forbidden resource** return `404 Not Found` instead of `403 Forbidden`. Example:

```http
GET /api/tenants/alpha/secrets/99 HTTP/1.1
Host: api.example.test
Authorization: Bearer <tenant-beta-token>

```

The server can choose:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Not Found","status":404}
```

The goal is not to confirm whether secret `99` exists to unauthorized callers. Yet `404` **does not provide security by itself** if other endpoints leak existence via bodies, timing, differing statuses, or overly detailed messages. Design consistently and enforce server-side checks on every path.

## 8. When Should a Client Retry After `401` or `403`?

### `401`: May Supply New Credentials, Never Retry Infinitely

For missing/expired tokens, the client can:

1. Read `WWW-Authenticate` to identify the scheme and error hints.
2. If the product supports token refresh or login, run the **valid flow** to acquire new credentials.
3. Retry the request **with a bounded limit** if safe and the body can be replayed.
4. If `401` persists or re-authentication fails, stop and prompt the user to log in or report an error per the app contract.

**Do not auto-replay side-effecting `POST` requests** if the prior request's outcome is unknown due to a dropped connection. When an actual `401` response arrives, the server states it did not apply the request due to invalid credentials; when **no HTTP response arrives**, the client cannot assume what the server did.

### `403`: Do Not Resend the Same Token Hoping Time Solves It

`403` is usually a deliberate refusal. Retrying the exact request with the same identity and permissions rarely helps. Appropriate handling:

- Display access denied and block further attempts.
- Check whether the user selected the right organization/account/resource.
- If the app has an approval workflow, guide the user to request access.
- Retry only once **the authorization context has actually changed** or a clear signal arrives from the server.

A `403` from a gateway/WAF may reflect network policy and require contacting administrators. Do not treat every `403` as "refresh the token," as that creates request loops and can trigger account lockouts or wasted load.

### Client Action Table

| HTTP Result | Common Cause | Should Auto-Retry? |
|---|---|---|
| `401` + Bearer challenge | Missing or invalid token | Possible **after obtaining new credentials**, with bounds and clear contract |
| `401` + `invalid_token` | Expired/revoked/invalid token | May refresh/re-login if supported |
| `403` + `insufficient_scope` | Token lacks required scope | **No** with the same token; requires a valid authorization grant |
| `403` without auth challenge | Rejected by policy or permissions | Do not blindly retry; identify root cause |
| `404` on sensitive resource | Nonexistent **or** deliberately concealed | Do not guess whether a hidden resource exists |
| DNS/TLS/timeout error | Likely no HTTP response | Handle as transport error; do not infer `401` or `403` |

## 9. Structured Error Responses Without Leaking Secrets

APIs can use **Problem Details** per RFC 9457, with media type `application/problem+json`, to convey stable error formats to clients. This is not mandatory for `401` or `403`, yet it separates the HTTP status code from human-facing descriptions.

### `401` Example

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="accounts"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Please authenticate before accessing."
}
```

### `403` Example

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "You do not have permission to perform this action.",
  "requestId": "req-d42a"
}
```

`requestId` is an **extension defined by this illustrative API** for log correlation; RFC 9457 does not mandate it. `type` identifies the problem type, `title` gives a short summary, and `detail` explains the instance. Never include **raw token values, refresh tokens, password hashes, sensitive internal role lists, confidential resource fields, or stack traces** in error bodies.

### Consistent Responses and Preventing Resource Enumeration

For example, on `GET /users/{id}/private`:

- `401` with challenge if the API requires HTTP authentication and the client is unauthenticated.
- Once authenticated, `403` if policy allows disclosing the denial.
- `404` if policy hides whether the resource exists.

Do not let a `403` body say "Document 42 owned by Customer X is only viewable by Alice" to someone outside that organization. Restrict **information inside the body**, not just the status number.

## 10. Caching, CORS, and Intermediaries

### Caching Auth-Protected Responses

`401` and `403` are **not among the codes cached by default via heuristic freshness in RFC 9110's default list**. Storage and reuse still depend on method, headers, cache directives, shared-cache rules, and HTTP caching conditions.

For sensitive APIs, the examples illustrate:

```http
Cache-Control: no-store
```

... to prevent HTTP caches from storing the response and related info per applicable rules. `Cache-Control: private` means something else: it permits private caches under applicable conditions while forbidding shared caches from storing it. **Do not treat `private` as synonymous with `no-store`.**

Responses to requests carrying `Authorization` are also heavily restricted regarding shared-cache reuse. Storing one user's data or denial response and serving it to another account can cause data leaks or false denials. Account for **cache keys, sessions, permissions, and the `Vary` header** when representations differ across requests; `Vary` does not replace rules against storing sensitive data.

### CORS: JavaScript Might Not Be Able to Read `401`/`403`

For cross-origin browser requests, CORS controls whether JavaScript can access the response. If a server genuinely returns `401` yet **omits matching CORS response headers**, the browser can surface a CORS error and reject `fetch()`; JavaScript code will not receive `response.status === 401`.

In particular, requests sending `Authorization` or non-simple headers can trigger a **CORS preflight `OPTIONS`**. The server/gateway must handle preflight per policy; if preflight is denied or lacks allowed headers, **the main request may never even be sent**. Do not assume the server returned `403` for `POST` when the browser actually stopped at preflight.

Allowing CORS **does not grant access rights to the resource**: the server must still authenticate and authorize the actual request. CORS is a browser mechanism governing cross-origin response access, not an authentication substitute.

### Gateways or Proxies Can Emit `403`

A CDN, Web Application Firewall (WAF), or reverse proxy can block a request by policy before it reaches the application. When debugging, inspect **response headers, request IDs, access logs, and hop paths** to pinpoint what issued the error. A `403` from a WAF may not share the JSON schema of an application-generated `403`.

In HTTP/1.1, the response has a status line:

```http
HTTP/1.1 403 Forbidden
Content-Length: 0

```

In **HTTP/2 and HTTP/3**, the status is the `:status` pseudo-header set to `403` or `401`, with no literal `HTTP/1.1 403 Forbidden` text status line on the wire. **HTTP authentication and authorization semantics do not change**; TLS or connection/stream errors do not necessarily produce an HTTP status.

## 11. Handling `401` and `403` in JavaScript

Browser `fetch()` **does not reject its Promise merely because HTTP status is `401` or `403`**. Clients typically receive a `Response` and must check `status`/`ok`. Promises can reject due to network errors, CORS, or aborted requests—which are different situations.

Example calling an API with a Bearer token:

```js
async function readReport(reportId, accessToken) {
  let response;

  try {
    response = await fetch('/api/reports/' + encodeURIComponent(reportId), {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
        'Authorization': 'Bearer ' + accessToken
      },
      cache: 'no-store'
    });
  } catch (error) {
    // No Response accessible to JavaScript: likely network/CORS.
    throw new Error('Did not receive an HTTP response: ' + error.message);
  }

  if (response.status === 401) {
    // If the product has a token-renewal flow, handle it with bounds in the auth layer.
    return { kind: 'authentication_required' };
  }

  if (response.status === 403) {
    // Do not repeatedly refresh the token hoping to gain extra permissions.
    return { kind: 'access_denied' };
  }

  if (response.status === 404) {
    return { kind: 'not_found_or_hidden' };
  }

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const contentType = response.headers.get('Content-Type') || '';
  if (!contentType.includes('application/json')) {
    throw new Error('Response does not have the expected JSON media type');
  }

  return { kind: 'success', report: await response.json() };
}
```

**Note:** `accessToken` in this example is a value issued by a valid authentication system; never hardcode real tokens in source code or logs. This snippet focuses on **distinguishing statuses**, without implementing token refresh, storage, retries, or all media types. On cross-origin requests, the server must configure CORS properly so JavaScript can read the response.

### When Using Cookies/Sessions

`fetch` on same-origin requests usually follows the browser's default credential-sending behavior. When calling a cross-origin API with cookies, the app may need `credentials: 'include'` and the server must configure credentialed CORS explicitly—**never use `Access-Control-Allow-Origin: *` on responses to credentialed CORS requests**.

```js
const response = await fetch('https://api.example.test/account', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});

if (response.status === 401) {
  // May need to log in again, per session contract.
} else if (response.status === 403) {
  // Denied by policy/permissions.
}
```

Cross-origin CORS/cookies also depend on `SameSite`, `Secure`, browser environment, and tracking-prevention policies; adding `credentials` **does not automatically guarantee cookies are sent** and never bypasses security controls.

## 12. Java `HttpClient` Example: Inspecting Codes and Challenges

In Java 11+, `java.net.http.HttpClient` can send requests and read status codes. The example **does not hardcode real tokens**; token values come from environment variables or secure secret stores in real deployments:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class AuthorizationStatusExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        String token = System.getenv("API_ACCESS_TOKEN");

        HttpRequest.Builder builder = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/reports/42"))
            .header("Accept", "application/json")
            .GET();

        if (token != null && !token.isEmpty()) {
            builder.header("Authorization", "Bearer " + token);
        }

        HttpResponse<String> response = client.send(
            builder.build(), HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        if (status == 401) {
            System.out.println("Valid authentication required");
            response.headers()
                .allValues("WWW-Authenticate")
                .forEach(challenge -> System.out.println(
                    "Challenge: " + challenge));
        } else if (status == 403) {
            System.out.println("Server denied access/permissions");
        } else if (status == 200) {
            System.out.println("Data retrieval permitted");
            // Only parse response.body() when matching Content-Type.
        } else {
            System.out.println("HTTP status: " + status);
        }
    }
}
```

This example only **observes** challenges without logging tokens. When parsing `WWW-Authenticate` in real applications, parse according to the authentication framework's syntax, because the header can hold **multiple challenges** or multiple field values; do not rely on a naive `split(",")` to separate them.

`HttpClient` can throw exceptions on DNS, TLS, timeout, or I/O errors; in those cases **there is no `HttpResponse` to read a status from**. Distinguish connection exceptions from normal HTTP `401`/`403` responses.

## 13. Testing with `curl` and DevTools

The `example.test` URLs are illustrative; replace them with real test-environment endpoints. Only test resources you are authorized to access.

```bash
# Without credentials: check 401 and WWW-Authenticate.
curl -i https://api.example.test/api/profile/me

# Send a test token with read permission.
# In a real terminal, read tokens safely from env vars instead of writing them into docs.
curl -i \
  -H "Authorization: Bearer $API_ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  https://api.example.test/api/reports/42

# Use a scope-limited token in a test environment to observe 403.
curl -i \
  -H "Authorization: Bearer $READ_ONLY_TOKEN" \
  -X DELETE \
  https://api.example.test/api/reports/42

# Inspect request/response headers and connection details (careful not to expose logged tokens).
curl -v https://api.example.test/api/profile/me
```

`curl -i` displays response headers and body. With `curl -v`, avoid sharing logs containing `Authorization`, `Cookie`, or URLs with sensitive parameters. Observed codes depend on the API, proxy config, and the token's permissions.

In **Developer Tools → Network**, check simultaneously:

- **Request URL and Method:** Which resource URL, read or write?
- **Request Headers:** Are `Authorization` or cookies sent per environment expectations?
- **Status and Response Headers:** Does `401` include `WWW-Authenticate`? Does `403` carry Bearer `insufficient_scope` or come from a gateway?
- **Response Body:** Does `application/problem+json` explain safely?
- **Request initiator / CORS preflight:** Was an `OPTIONS` request blocked prior to the main request?
- **Console/Network errors:** Did `fetch()` receive a response, or did DNS, TLS, or CORS break it?

In multi-tier environments, use a **request ID/correlation ID** to join gateway, identity-provider, and application logs while never logging raw credential values.

## 14. Misconceptions and Fixes

| Misconception | Correct Understanding |
|---|---|
| "`401` means logged in but lacking permissions." | `401` primarily involves **missing valid credentials**; `403` typically denotes denial due to permissions/policy. |
| "The name `401 Unauthorized` means authorization, not authentication." | Historical naming is misleading; HTTP `401` is tied to **HTTP authentication challenges**. |
| "`403` proves the client authenticated successfully." | Not necessarily; servers can block by IP, policy, or config even without authentication. |
| "`401` doesn't need `WWW-Authenticate` if it returns JSON." | Per HTTP, **`401` must include a `WWW-Authenticate` challenge applicable to the resource**; a body cannot replace the header. |
| "`403` must include `WWW-Authenticate`." | Not required; Bearer `insufficient_scope` may include this header per RFC 6750. |
| "Expired tokens and insufficient-scope tokens always share the same error." | Bearer `invalid_token` pairs with **`401`**, while `insufficient_scope` pairs with **`403`**. |
| "After `403`, just refresh the token." | If permissions haven't changed, refreshing won't grant new ones; stop and handle policy/access requests. |
| "Hiding the Delete button in the UI is sufficient authorization." | The server must enforce permissions **for each request and object**. |
| "`404` always means the resource does not exist." | Servers may return `404` to **conceal forbidden resources**. |
| "`401` and `403` can be cached globally for all users." | Must consider cache/credentials and security; `no-store` is typically needed for sensitive APIs. |
| "`fetch` rejects when the server returns `403`." | HTTP `403` is a normal response; rejection usually reflects network/CORS errors. |
| "CORS allowed means API permission is granted." | CORS does not replace authentication and authorization. |
| "`401` from an API is the same as `407` from a proxy." | `407` uses proxy authentication and `Proxy-Authenticate`. |

## 15. Practice Scenarios

**Scenario 1 — No token sent.** A client calls `GET /api/me` without credentials on an endpoint requiring HTTP Bearer authentication. Should it return `401` or `403`? Which header matters?

**Explanation:** **`401 Unauthorized`** with at least one applicable `WWW-Authenticate` challenge, such as `Bearer realm="users"`. The client can then supply valid credentials.

**Scenario 2 — Expired token.** A client sends a Bearer token whose signature/validity is rejected because it expired. What standard expression fits?

**Explanation:** Typically **`401`** with `WWW-Authenticate: Bearer ..., error="invalid_token"` per RFC 6750. The client can run a re-authentication flow if supported.

**Scenario 3 — Missing scope.** A valid token only carries `reports:read`, yet calls `DELETE /reports/42` requiring `reports:write`. Which code?

**Explanation:** **`403 Forbidden`**. When using OAuth Bearer, the server can include a challenge with `error="insufficient_scope"` and the needed scope per policy.

**Scenario 4 — Another organization's resource.** A user in tenant B sends `GET` to a confidential document in tenant A. The server wants to avoid disclosing whether the document exists. Can it return `404` instead of `403`?

**Explanation:** **Yes.** HTTP allows returning `404` to conceal the existence of forbidden resources. The system must still enforce real authorization checks and avoid side-channel leaks.

**Scenario 5 — Blocked by IP.** An API serves public pages, yet the gateway rejects requests from a blocked IP. Can `403` be returned even if the user is not logged in?

**Explanation:** **Yes.** `403` can express policy refusal independent of whether an identity was authenticated.

**Scenario 6 — Browser reports CORS.** A cross-origin API may have replied `401`, yet omitted matching CORS headers; JavaScript only sees a `fetch()` failure. Can code conclude `response.status === 401`?

**Explanation:** **No.** JavaScript may be blocked from accessing the response. Inspect Network/preflight and CORS configuration before classifying.

**Scenario 7 — Changing a URL ID.** A logged-in user uses DevTools to change path `/api/invoices/17` to `/api/invoices/18`. The server only checks token validity, not invoice ownership. Is that safe?

**Explanation:** **No.** This is an object-level authorization flaw. The server must verify permission per invoice, not merely login state.

**Scenario 8 — No HTTP response received.** Client sends `POST` and times out before knowing whether the server received it. Should it treat that as `401` and unconditionally resend `POST`?

**Explanation:** **No.** A timeout neither confirms a `401` response nor proves the request didn't execute. Evaluate idempotency, body replayability, and API result-verification mechanisms.

**Scenario 9 — API returns `401` with JSON but lacks `WWW-Authenticate`.** Is this response compliant with HTTP authentication rules?

**Explanation:** **Not yet.** A server generating `401` is required to send at least one matching `WWW-Authenticate` challenge for the resource.

**Scenario 10 — Valid token, nonexistent resource.** Client holds `documents:read`, yet `GET /documents/99999` targets a nonexistent ID. Should it return `403` solely because the account is not the document owner?

**Explanation:** **Not necessarily.** `404 Not Found` fits nonexistent resources. Servers need a consistent policy for nonexistent versus concealed resources.

## 16. Checklist for Reading a `401`/`403` Trace

When encountering these two codes in logs or DevTools, check in order:

1. **URL and method:** Which resource, read or write? Are there side effects?
2. **Request credentials:** Did the client send `Authorization`/session per policy? Do not copy real tokens into reports.
3. **Status code:** `401` points to invalid/missing credentials; `403` points to denial. Determine whether the origin, gateway, or proxy emitted it.
4. **Response headers:** For `401`, read `WWW-Authenticate`; for Bearer, check `invalid_token` or `insufficient_scope` if present.
5. **Resource permissions:** Are roles, scopes, ownership, tenant, and policies enforced **on the server**?
6. **Error body:** Are Problem Details or stable error codes present? Are secrets protected from leaking?
7. **Client behavior:** For `401`, re-authenticate with limits if supported; for `403`, do not retry infinitely with the same credentials.
8. **Transport/cache/CORS errors:** If the response cannot be read, separate HTTP errors from DNS/TLS/CORS; evaluate caching and data-protection rules.

**`401 Unauthorized` and `403 Forbidden` are not two names for the same error.** Clearly distinguishing authentication from authorization helps clients react appropriately, keeps servers from exposing unauthorized data, and maintains clear semantics across the entire HTTP request–response journey.

### References

- [RFC 9110 — `401 Unauthorized`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2): missing valid credentials and `WWW-Authenticate` challenge requirement.
- [RFC 9110 — `403 Forbidden`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4): refusing to authorize a request and substituting `404` to hide resources.
- [RFC 9110 — HTTP Authentication](https://www.rfc-editor.org/rfc/rfc9110.html#section-11) and [`WWW-Authenticate`](https://www.rfc-editor.org/rfc/rfc9110.html#section-11.6.1): authentication framework, challenges, and credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html#section-3): Bearer scheme, `invalid_token`, and `insufficient_scope`.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617.html): Basic authentication and secure-channel requirements.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): representing structured error responses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): restrictions on storing and reusing responses with `Authorization` and sensitive data.
