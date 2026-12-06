# Testing Cookies, Authentication, and Access Control

An HTTP request can send the right URL, method, headers, and body yet still be rejected if the caller is not logged in, credentials have expired, or the caller lacks permission for the resource. Conversely, a login response may return `200 OK` without actually establishing a session—for example, the cookie lacks required attributes, is not sent on the next request, or the application still accepts an invalidated session ID.

This lesson belongs to the **Communication Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module covers understanding the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and practicing reading messages, analyzing caching, redirects, content negotiation, and transport errors so client–server communication is semantically accurate. Here, the focus is on testing **cookies**, **authentication (identity verification)**, and **authorization (access control)** from client, server, and browser perspectives.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Set-Cookie` in a response from `Cookie` in a request; read and verify `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Max-Age`, and `Expires` attributes.
2. Test login flows, session reuse, expiration, logout, and credential revocation.
3. Distinguish **unauthenticated** from **authenticated but unauthorized**, along with the semantics of `401`, `403`, `404`, and the `WWW-Authenticate` header.
4. Design tests for access control by role, resource (object ownership), and HTTP operation.
5. Verify the impact of CORS, CSRF, redirects, caching, and cookie scope on client–server communication.
6. Use `curl`, Java `HttpClient`/JUnit 5, and browser testing to observe the right protocol layer.

## 2. Overall Model: Three Different Questions

**Authentication** answers: *Who is sending the request?* For example, the server verifies a session cookie or bearer token.

**Authorization** answers: *Is that identity allowed to perform this action on this resource?* For example, user A can read A's profile but cannot edit B's profile.

**Cookies** are a mechanism by which browsers and clients store and send name–value pairs according to scope; a cookie **does not by itself prove** an identity has permission. The server must verify the session or token referenced by the cookie.

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant A as API
    participant S as Session store
    B->>A: POST /sessions (login credentials)
    A->>S: Create session after authentication
    S-->>A: Session ID and expiration
    A-->>B: 200 + Set-Cookie: sid=...; Secure; HttpOnly; SameSite=Lax
    Note over B: Cookie stored if valid per client policy
    B->>A: GET /me + Cookie: sid=...
    A->>S: Look up and verify session
    S-->>A: User A, session still valid
    A-->>B: 200 + A's data
    B->>A: GET /users/B + Cookie: sid=...
    A->>S: Verify session and permissions on users/B
    A-->>B: 403 or 404 per contract
~~~

The scenario above is just one authentication style. An API may also use `Authorization: Bearer ...`, Basic, mTLS, or another mechanism. In every case, tests must prove **the server actually verifies permissions on every relevant request**, not merely checking for the presence of a cookie or header.

## 3. Distinguishing Cookie and Set-Cookie

The server sets a cookie in the response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-sid=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800

{"userId":101,"displayName":"An"}
~~~

On the next request matching the scope rules, the client sends it back:

~~~http
GET /me HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=opaque-session-value
Accept: application/json
~~~

How to read the exchange:

- `Set-Cookie` is a **response header**. The browser processes its attributes to decide whether to store the cookie and where to send it.
- `Cookie` is a **request header**, typically consisting only of `name=value` pairs; attributes such as `HttpOnly` and `SameSite` are **not repeated** in the request `Cookie`.
- There can be **multiple `Set-Cookie` headers in a single response**. When parsing, do not mechanically merge them into a comma-separated string; `Expires` can contain commas.
- The `sid` value in the example is an opaque session identifier, not a client-chosen `userId` string. The server must verify that the session exists, has not expired, has not been revoked, and binds to the appropriate principal.
- A cookie arriving at the server is not enough to prove the request is authenticated: a cookie can be forged, invalidly signed, revoked, or point to an expired session.

### 3.1. Cookie Attributes to Test

| Attribute | Meaning | Key tests |
| --- | --- | --- |
| `Secure` | Only send cookie over secure connections per user agent rules | Session cookies use HTTPS; never leak over plain HTTP |
| `HttpOnly` | Prevents JavaScript from reading the cookie via ordinary APIs like `document.cookie` | JS cannot read session cookies; browser can still send them in HTTP requests |
| `SameSite=Strict` | Restricts sending cookies in cross-site contexts | Verify navigation/requests from another website omit the cookie in restricted cases |
| `SameSite=Lax` | Allows certain top-level navigations with safe methods; restricts many other cross-site requests | Test top-level GET navigations and cross-site POSTs separately |
| `SameSite=None` | Permits use in cross-site contexts per browser policy | In modern browsers must pair with `Secure`; may still face third-party cookie blocking |
| `Domain` | Expands matching host scope, potentially including subdomains | Not sent to mismatched domains; reject cookies set for public suffixes |
| `Path` | Specifies path scope for browser cookie transmission | Not sent outside path scope; do not treat Path as an absolute security boundary |
| `Max-Age` | Lifetime in seconds; takes precedence over `Expires` when both appear | Cookie expires or is deleted at the specified threshold |
| `Expires` | Absolute expiration timestamp per cookie syntax | Date format, time, and clock handling in test environments |
| Neither `Max-Age` nor `Expires` | Typically a browser session cookie | Test with real browser lifecycles; do not assume guaranteed deletion on every browser close |

**Host-only cookies:** if `Domain` is omitted, the cookie is scoped to the host that set it (subject to applicable browser rules). If `Domain=example.test` is set, the cookie may be sent to matching subdomains. `Domain` must not be used to set cookies arbitrarily for unrelated hosts or public suffixes. **Ports are not part of cookie scoping**: two applications on the same host on different ports can share access to the same cookies.

Common prefixes:

- `__Secure-`: cookie must have `Secure` and be set from a suitable secure context.
- `__Host-`: in addition to `Secure`, requires `Path=/` and **no `Domain`**, locking the cookie to the host that set it; for example, `__Host-sid` above.

Do not equate prefixes or `HttpOnly` with an authorization mechanism: the server must still verify the session and access permissions on every request.

### 3.2. Common Cookie Bugs

- Login returns `Set-Cookie`, yet the next request lacks `Cookie` due to mismatched domain/path/scheme or `SameSite`.
- Session cookies lack `Secure` in HTTPS production or lack `HttpOnly`, allowing JavaScript to read the value.
- Server sets an overly broad `Domain`, expanding exposure across subdomains.
- Server returns two `Set-Cookie` headers with the same name but different `Path`/`Domain`; clients may send multiple same-named cookies and the backend picks the wrong value.
- Client/library reads only the first `Set-Cookie` header, dropping remaining cookies.
- Logout only deletes the cookie on the client, leaving the old session usable if someone holds the session ID.
- Cookie deletion uses `Max-Age=0` with the wrong `Path` or `Domain`, leaving the old cookie alive.

## 4. Testing Authentication: Sessions, Bearer Tokens, and Basic

| Mechanism | How credentials are sent | Core tests |
| --- | --- | --- |
| Session cookie | `Cookie: sid=...` | Session creation, reuse, expiration, revocation, cookie scope |
| Bearer token | `Authorization: Bearer <token>` | Missing/invalid/expired tokens, issuer/audience/scope where applicable |
| HTTP Basic | `Authorization: Basic <base64(user:password)>` | Challenge, credential check, use over TLS only |
| Proxy authentication | `Proxy-Authorization` | Distinguish proxy's 407 from origin's 401 |

`Basic` uses Base64 for username and password; **Base64 is not security encryption**, so never transmit credentials over unprotected HTTP. Bearer tokens also require TLS, as anyone possessing a valid token can exercise the permissions it grants. For JWT-style tokens, the server must verify the signature/allowed algorithms, validity window, issuer/audience, and relevant claims; do not merely decode the JSON payload and trust the data.

### 4.1. Authentication and Authorization Status Codes

| Status | Meaning | Valid example |
| --- | --- | --- |
| **401 Unauthorized** | Request lacks valid authentication credentials for a protected resource | Missing token, invalid/expired token; 401 response includes an appropriate challenge in `WWW-Authenticate` |
| **403 Forbidden** | Server understood the request but refuses to authorize the operation | Logged-in user lacks admin permissions |
| **404 Not Found** | Resource not found; can also conceal the existence of a forbidden resource | API chooses not to reveal another user's resource |
| **407 Proxy Authentication Required** | Proxy requires authentication | Response includes `Proxy-Authenticate`; distinct from origin's 401 |
| **429 Too Many Requests** | Client exceeded rate limits per policy | Too many login attempts; do not arbitrarily replace 401/403 |

A 401 response must carry at least one `WWW-Authenticate` challenge applicable to the requested resource. Example:

~~~http
GET /me HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Unauthorized","status":401}
~~~

When a valid user lacks permission:

~~~http
GET /admin/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer user-token

HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Forbidden","status":403}
~~~

Practical distinction: **401** typically asks for re-authentication or valid credentials; **403** means the current credentials are insufficient or the server denies access per policy. Some APIs intentionally return **404** to avoid disclosing the existence of another person's resource. Tests must follow the chosen contract rather than forcing every forbidden resource to return 403.

### 4.2. Do Not Treat HTTP 200 as Proof of Proper Authentication

If a client without cookies/tokens calls `GET /me` and receives 200 containing a previous user's info due to broken caching, that is a vulnerability. Conversely, a test sending a fake token and receiving 401 proves only one rejection path; you also need cases with **another user's valid token**, expired tokens, revoked credentials, and requests targeting resources owned by another principal.

In environments with multiple authentication mechanisms, define a policy for requests carrying both `Cookie` and `Authorization`. The server should apply a clear precedence order or reject conflicting cases; tests must not guess which principal the API selects if the contract leaves it undefined.

## 5. Authorization: Access Must Bind to Both Resource and Operation

A common bug is an endpoint checking "is logged in" without checking **who owns** the requested resource. Example:

~~~http
GET /users/101/invoices/9001 HTTP/1.1
Host: api.example.test
Authorization: Bearer token-of-user-101
~~~

That request may be valid. Yet simply changing the URL:

~~~http
GET /users/102/invoices/9002 HTTP/1.1
Host: api.example.test
Authorization: Bearer token-of-user-101
~~~

the server must evaluate the relationship between principal 101, resource 9002, and the **read invoice** action. If user 101 lacks permission, the request must be rejected or concealed with 404 per policy, **never returning 102's invoice**. This is an object-level access control flaw (often called broken object-level authorization / IDOR).

### 5.1. Testing Across Four Dimensions

| Dimension | Example | Test question |
| --- | --- | --- |
| **Principal** | Anonymous, user A, user B, admin, service account | Who is actually authenticated by the server? |
| **Resource** | `/users/A`, `/users/B`, public/private resources | Who owns this resource? |
| **Action** | GET, POST, PUT, PATCH, DELETE | Is the principal permitted to perform this exact action? |
| **Context** | Locked resource, different tenant, expired token, changed permissions | Are the permissions still valid at the time of the request? |

Do not rely on GET alone to prove authorization works. A user may be allowed to **view** a resource but not **modify or delete** it. Beyond HTTP methods, the backend must validate each operation: for instance, a PATCH endpoint might permit changing a display name while forbidding changing role, owner ID, balance, or tenant ID.

### 5.2. Roles and Field-Level Permissions

Suppose:

- Regular users may GET their own profile and PATCH display name.
- Managers view data within the same tenant.
- Admins manage users within their delegated scope.

Tests needed:

1. User A's GET/PATCH on A succeeds per contract.
2. User A's GET/PATCH on B is blocked; the response reveals none of B's data.
3. User A sending `{"role":"admin"}` or `{"ownerId":"B"}` via PATCH is rejected or ignored per contract; sensitive fields are **not** updated.
4. User A using an unauthorized HTTP method or secondary endpoint to achieve the same change is also blocked.
5. Tenant X's manager cannot read/edit tenant Y's resource even if the ID exists and the path is known.
6. After revoking a permission/role, new requests using the old token/session cannot continue exercising revoked privileges past policy.

Also verify **server-side state after a rejected request**. A 403 response with a clean body is still a failed test if the database was modified before returning the error.

## 6. Session Lifecycle: Login, Rotation, Expiration, and Logout

A thorough session test should traverse the path:

~~~text
Unauthenticated
   -> POST /sessions (valid credentials)
   -> Receive Set-Cookie / new session
   -> GET /me succeeds
   -> Session expires or is revoked
   -> GET /me is rejected
   -> Log in again, new session
   -> POST /logout
   -> Old cookie/session can no longer be used
~~~

### 6.1. Login and Session Fixation

If an application uses a session ID both before and after login, it must **change/rotate the ID upon transitioning to an authenticated state** to prevent session fixation. Tests can capture the pre-login cookie, log in, and compare IDs if the system issues a matching cookie; more importantly, verify that the old ID cannot be used as an authenticated session.

Successful login responses should verify the contracted status, `Set-Cookie`, `Cache-Control`, and cookie scope. **Do not print real session IDs/tokens into CI logs or test reports.** When `HttpOnly` is set, do not read the cookie from JavaScript to verify it; inspect response headers in HTTP tests or cookie storage via authorized browser automation APIs.

### 6.2. Expiration and Revocation

There are two distinct lifetimes:

- **Cookie lifetime**, governed by `Max-Age`/`Expires` and user-agent rules deciding whether the client still holds/sends the cookie.
- **Server session/token lifetime**, enforced by the server; an ID/token must never be accepted merely because the browser still sends the cookie.

Tests should actively control time or create expired fixtures rather than sleeping for minutes. Upon logout, the server should invalidate the session and return `Set-Cookie` instructing the browser to delete the cookie matching the exact **name, Domain, and Path**.

Example:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0

~~~

`Max-Age=0` asks to delete the cookie within that scope; however, if **the server fails to invalidate the session**, a party holding the session ID can keep using it. For self-contained tokens, logout/revocation strategies depend on design (revocation lists, short lifetimes, refresh token rotation...), so tests must clarify expectations rather than assuming every token immediately becomes invalid.

### 6.3. Password Changes and Sensitive Events

When changing passwords, locking accounts, or when an admin revokes permissions, policies may dictate revoking existing sessions. Tests must verify the exact policy: how many sessions remain, which sessions are revoked, whether refresh tokens are rotated, and what status new requests receive after the permission change.

## 7. CSRF and CORS Are Related but Solve Different Problems

**CSRF (Cross-Site Request Forgery)** occurs when an external site causes a user's browser to send a request carrying **automatically attached authentication cookies** to a target application. If the server relies solely on cookies to authorize state changes, an unintended request can be executed.

**CORS (Cross-Origin Resource Sharing)** is a browser mechanism deciding whether JavaScript on one origin may read responses or send certain cross-origin requests. **CORS does not replace authentication, authorization, or CSRF defenses.** A strictly configured CORS server can still process a state-changing request sent by a browser; blocking scripts from reading the response does not ensure data was not modified.

### 7.1. Testing SameSite, CSRF Tokens, and Origin

Common CSRF mitigations include:

- `SameSite=Lax` or `Strict` where UX permits, limiting when cookies are automatically sent cross-site.
- Anti-CSRF tokens bound to the session or request for state-changing operations.
- Checking `Origin` and, when appropriate, `Referer` or Fetch Metadata such as `Sec-Fetch-Site`.
- Avoiding state-changing actions over GET whenever possible; GET is defined as a safe method.

Do not assume `SameSite=Lax` blocks **all** cross-site requests: top-level safe-method navigations are exempted; default behavior when `SameSite` is omitted can also depend on the browser. A proper CSRF test should simulate a **real browser** or a test environment enforcing equivalent cookie policies, attempt the action from another origin/site, and verify the request is blocked **before causing side effects**.

### 7.2. Testing CORS with Cookies

Suppose a browser sends a cross-origin request to a cookie-based API. For JavaScript to read a credentialed response under CORS policy, the origin must be explicitly allowed:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"status":"ok"}
~~~

Points to test:

- Never use `Access-Control-Allow-Origin: *` to let JavaScript read a credentialed response; browsers block the wildcard + credentials combination.
- If the server dynamically echoes `Access-Control-Allow-Origin` based on `Origin`, verify the allowlist and `Vary: Origin` if responses are cached.
- Browser JavaScript typically needs `credentials: "include"` to send cookies in cross-origin Fetch API requests; even then, cookies remain subject to `SameSite`, `Secure`, and third-party cookie restrictions.
- Preflight `OPTIONS` and `Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` are browser controls, not proof that the caller has permission on the resource.
- `Set-Cookie` is a special response header that ordinary JavaScript cannot read via Fetch, even if listed in `Access-Control-Expose-Headers`.

Cookies operate on **site/domain/path** scope, whereas CORS operates on **origin** (scheme, host, port). These two concepts differ: a request can be cross-origin yet same-site, or cross-site and cross-origin. Tests should state the scheme/host/port of both sides clearly.

## 8. Redirects, Caching, and Credentials: Indirect Communication Bugs

### 8.1. Redirects from Protected Endpoints

For example, a client sends `GET /private`, and the server returns `302 Location: /login`. A browser may automatically follow the redirect and receive a 200 login page. If a test only checks the final status, it might mistakenly think private data was accessed successfully.

For APIs, explicitly specify when to return `401` directly versus redirecting to a login page. Inspect **intermediate responses** with auto-follow disabled; then test auto-follow mode to verify destination URL, method, and credential policies.

When a redirect changes **origin**, do not forward `Authorization` or cookies by blindly copying all headers. Browser cookie jars enforce domain/path/secure rules; HTTP clients need explicit credential protection policies. If a backend client follows URLs from untrusted sources, test blocking internal/disallowed targets to prevent SSRF.

### 8.2. Shared Caches and Authenticated Content

`Cache-Control: private` helps prevent shared caches from storing private responses; `no-store` forbids storing responses per HTTP caching rules. For responses to requests carrying `Authorization`, shared caches are subject to additional restrictions and may store/reuse them only under conditions allowed by standards or explicit directives.

**The presence of `Set-Cookie` does not automatically mean a response is uncacheable.** Tests must examine the entire caching policy. Likewise, `Vary: Cookie` or `Vary: Authorization` does not replace principal-based data protection, shared cache limits, and authorization checks.

Tests should run with two users A/B through the same proxy/CDN: A reads `/me`, then B reads `/me`; A's private body must never be served to B. Also test after logout, refresh, redirect, and 304/revalidation to catch unauthorized reuse of private data.

## 9. Recommended Test Matrix

Suppose the fixture has:

- `POST /sessions` accepts test credentials and creates a session cookie.
- `DELETE /sessions/current` logs out, invalidates the session, and clears the cookie.
- `GET /me` requires a valid session or bearer token.
- `GET /admin/reports` requires the admin role.
- `GET /users/{id}` and `PATCH /users/{id}` permit only the owner or an authorized role.
- `POST /transfers` is a state-changing operation needing CSRF protection when cookies are used from browsers.

The exact statuses are the **fixture contract**, not mandatory outcomes for every application. Each case should check **both status/body and post-request server state** whenever side effects exist.

| ID | Scenario | Expected per fixture | Bug detected |
| --- | --- | --- | --- |
| AU01 | `GET /me` without credentials | 401 and appropriate `WWW-Authenticate` | Private endpoint exposed publicly |
| AU02 | Forged/bad-signature bearer token | 401, no data returned | Trusting unverified token |
| AU03 | Expired bearer token | 401, no data returned | Missing expiry check |
| AU04 | Valid bearer token for A | 200, only A's data | Wrong principal binding |
| AU05 | A uses A's token to call `/admin/reports` | 403 | Skipping role check |
| AU06 | Admin calls `/admin/reports` | 200 per contract | Falsely denying valid role |
| AU07 | A GETs `/users/B` | 403/404 per policy, no B data leaked | Broken object-level authorization |
| AU08 | A PATCHes `/users/B` | Blocked; B's data unchanged | Writing before returning error |
| AU09 | A PATCHes `role=admin` on A's profile | No privilege escalation | Mass assignment |
| AU10 | Tenant X user reads tenant Y object | Blocked even with known object ID | Cross-tenant access |
| AU11 | Valid login | Proper Set-Cookie, next request authenticates | Login 200 without establishing session |
| AU12 | Invalid login | Error status per contract, no authenticated session | Issuing cookie on failed login |
| AU13 | Login while holding old session ID | New/rotated session per policy; old ID cannot escalate | Session fixation |
| AU14 | Cookie missing/wrong Domain or Path | Client sends or omits per scope | Cookie scope too broad or broken |
| AU15 | Session cookie missing Secure/HttpOnly | Production policy test fails | Cookie leak over HTTP or JS |
| AU16 | `SameSite=None` cookie missing Secure | Modern browsers reject per policy | Misconfigured cross-site cookie |
| AU17 | Multiple `Set-Cookie` headers in one response | Parser preserves each cookie properly | Merging headers wrongly |
| AU18 | Session expired on server | 401 or defined policy, even if client sends cookie | Trusting stale cookie |
| AU19 | Logout then replay old session ID | Not authenticated | Clearing cookie without server revocation |
| AU20 | Delete cookie with matching name/Path/Domain | Cookie is no longer sent | Old cookie survives due to scope mismatch |
| AU21 | Password change / role revocation | Session/token reflects updated permissions per policy | Continuing to use revoked privileges |
| AU22 | Cross-site POST with session cookie | Blocked by CSRF policy, no side effects | CSRF |
| AU23 | Cross-site top-level GET with Lax cookie | Matches browser and contract; no state changes | Using GET for writes |
| AU24 | Credentialed CORS with wildcard origin | Browser blocks JS from reading response | Unsafe/broken CORS config |
| AU25 | Allowed origin, credentialed CORS | Specific ACAO and true ACAC, Vary when appropriate | Broken cross-origin sessions |
| AU26 | Disallowed origin | Browser blocks response access; server still checks auth | Confusing CORS with authorization |
| AU27 | Private GET via shared cache with A/B | Never serves A's data to B | Cache data leak |
| AU28 | Cross-origin redirect with bearer/cookie | Credentials not forwarded indiscriminately | Token leak via redirect |
| AU29 | 302 to login page when unauthenticated | Test observes both 302 and final page | Mistaking final 200 for access |
| AU30 | Request with both cookie A and bearer B | Applies precedence/rejection per policy | Identity confusion |
| AU31 | Basic authentication without TLS | Blocked per environment policy | Exposing Base64 credentials |
| AU32 | Exceeding login attempt threshold | Rate limited, e.g. 429 per policy | Missing brute-force throttling |
| AU33 | Proxy demands credentials | 407 and appropriate Proxy-Authenticate | Confusing 407 with 401 |
| AU34 | HEAD/GET on forbidden resource | Consistent permissions, HEAD has no response content | Bypassing auth via HEAD |

Beyond happy paths, include **multi-step request sequences**: login → use session → change permissions → call again → logout → attempt to reuse old session. Auth and permission bugs often surface only as state changes across multiple requests.

## 10. Practicing with curl

Assume a fixture at `https://localhost:8443` has TLS with a certificate trusted by the test machine. The `POST /sessions` endpoint in the example accepts JSON; accounts and tokens below are **dummy test-environment values**. Never disable TLS verification with `-k` when testing security behavior.

~~~bash
BASE=https://localhost:8443

# 1. Send unauthenticated request to observe 401/challenge.
curl -i "$BASE/me"

# 2. Login, saving cookies to a test-only file.
curl -i "$BASE/sessions" \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"demo","password":"test-only"}' \
  --cookie-jar test-cookies.txt

# 3. Send saved cookie on the next request.
curl -i "$BASE/me" --cookie test-cookies.txt

# 4. Use test token to access authorized resource.
curl -i "$BASE/me" \
  -H 'Authorization: Bearer token-user-a-test-only'

# 5. Token for non-admin user must be blocked.
curl -i "$BASE/admin/reports" \
  -H 'Authorization: Bearer token-user-a-test-only'

# 6. Test access to user B's object.
curl -i "$BASE/users/B" \
  -H 'Authorization: Bearer token-user-a-test-only'

# 7. Do not auto-follow so intermediate redirects (if any) are visible.
curl -i "$BASE/private"

# 8. Logout (method per fixture contract).
curl -i -X DELETE "$BASE/sessions/current" \
  --cookie test-cookies.txt \
  --cookie-jar test-cookies.txt

# 9. Retry after logout: old session is not authenticated.
curl -i "$BASE/me" --cookie test-cookies.txt
~~~

**Notes on curl:** `--cookie-jar` saves cookies for subsequent commands, while `--cookie` loads them for a request. Cookie files may hold live test-environment session IDs: use only in safe test areas, restrict file permissions, and delete when done. To prove **the server revoked** the session, capture the ID value before logout in a security test tool, then intentionally replay the old ID; using only a cookie jar that deleted the cookie only confirms the client stopped sending it.

`curl` does not simulate all browser cookie and CORS behaviors. In particular, testing `SameSite`, whether JavaScript can read a cookie, and browser Fetch blocking must be run in a **real browser or browser automation**. Seeing `Set-Cookie` in `curl -i` does not prove a browser will accept the cookie.

## 11. Integration Test Example with Java HttpClient and JUnit 5

Code uses JDK 17+ and JUnit Jupiter 5. Assumed fixture:

- `GET /me` without credentials → 401, with `WWW-Authenticate: Bearer ...`.
- Bearer `token-user-a-test-only` → 200, body contains user A.
- `GET /admin/reports` with user A's token → 403.
- `GET /users/B` with A's token → 404 per resource-concealment policy, no data leaked.
- `POST /sessions` with valid test credentials → 200, sets cookie `__Host-sid` with `Secure`, `HttpOnly`, `Path=/`, and `SameSite=Lax`.

To inspect credentialed response headers directly, use `BodyHandlers.ofString`; the fixture can use HTTP on localhost for bearer tests, but **`Secure` cookie tests must run over HTTPS with appropriate certificate trust**.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AuthenticationAuthorizationTest {
    private static final URI BASE = URI.create("https://localhost:8443/");
    private static final String USER_A_TOKEN = "token-user-a-test-only";

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private HttpResponse<String> send(HttpRequest req) throws Exception {
        return client.send(req, HttpResponse.BodyHandlers.ofString());
    }

    private static HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(Duration.ofSeconds(5));
    }

    @Test
    void anonymousCallerGets401AndChallenge() throws Exception {
        var response = send(request("me").GET().build());

        assertEquals(401, response.statusCode());
        assertFalse(response.headers()
                .allValues("WWW-Authenticate").isEmpty());
    }

    @Test
    void authenticatedUserCanReadOwnProfile() throws Exception {
        var response = send(request("me")
                .header("Authorization", "Bearer " + USER_A_TOKEN)
                .GET().build());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("\"userId\":\"A\""));
    }

    @Test
    void normalUserCannotAccessAdminEndpoint() throws Exception {
        var response = send(request("admin/reports")
                .header("Authorization", "Bearer " + USER_A_TOKEN)
                .GET().build());

        assertEquals(403, response.statusCode());
    }

    @Test
    void normalUserCannotReadAnotherUsersObject() throws Exception {
        var response = send(request("users/B")
                .header("Authorization", "Bearer " + USER_A_TOKEN)
                .GET().build());

        // Fixture conceals resource existence with 404.
        assertEquals(404, response.statusCode());
        assertFalse(response.body().contains("private-user-b-data"));
    }

    @Test
    void loginReturnsScopedSessionCookie() throws Exception {
        var response = send(request("sessions")
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"demo\",\"password\":\"test-only\"}",
                        StandardCharsets.UTF_8))
                .build());

        assertEquals(200, response.statusCode());
        List<String> cookies = response.headers().allValues("Set-Cookie");
        assertFalse(cookies.isEmpty());

        boolean validSessionCookie = cookies.stream().anyMatch(header -> {
            String value = header.toLowerCase(Locale.ROOT);
            return value.startsWith("__host-sid=")
                    && value.contains("; path=/")
                    && value.contains("; secure")
                    && value.contains("; httponly")
                    && value.contains("; samesite=lax")
                    && !value.contains("; domain=");
        });
        assertTrue(validSessionCookie);
    }
}
~~~

Adaptations when applying to a project:

- `loginReturnsScopedSessionCookie` checks the **emitted header**, which does not yet prove a browser will accept or automatically resend the cookie. Supplement with real browser tests over HTTPS.
- `String.contains` is used here to illustrate a minimal fixture; business assertions should parse JSON and check specific fields/values against the schema.
- Never put real tokens or passwords into source code or test reports; use fixture secrets or tokens issued exclusively for test environments.
- Tests modifying sessions or roles must have dedicated resources and principals, cleaned up after execution to prevent cross-test interference.
- If the API intentionally returns 403 instead of 404 for B's object, adjust expectations per contract while still verifying **no B data and no side effects**.
- With `HttpClient`, automatic cookies require configuring a `CookieHandler`/`CookieManager`. A client without a cookie jar cannot be used to conclude a browser failed to store cookies.

## 12. Browser Testing: Supplementing HTTP Integration Tests

Certain cookie rules are only meaningful when verified in a browser. Set up two independent test origins/sites, valid HTTPS, and a fixture with controlled read/write endpoints.

**Case A: HttpOnly.** Log in on `app.example.test`; verify the cookie appears in browser cookie storage, is sent to `GET /me`, and **is absent from `document.cookie`**. Also confirm a non-HttpOnly cookie (if the fixture sets one) remains visible, proving the test environment works properly.

**Case B: Secure and Domain/Path.** From an HTTPS page, confirm valid cookies are sent to URLs matching scope; when requesting mismatched hosts/paths, cookies are omitted. In HTTP scenarios, browsers must not leak `Secure` cookies over insecure connections per applicable policy.

**Case C: SameSite and CSRF.** A page on another site attempts a state-changing POST to the cookie-authenticated API. Verify whether the cookie is attached per SameSite rules; even if attached, the server must protect the action with CSRF tokens/Origin checks when policy requires. Afterward, verify the database **did not change** if the attempt was rejected.

**Case D: Credentialed CORS.** Use Fetch from another origin with `credentials: "include"`; confirm the response includes `Access-Control-Allow-Origin` matching the allowed origin and `Access-Control-Allow-Credentials: true`. Verify the browser blocks reading the response when the server uses a wildcard origin with credentials, while never assuming that read-blocking stops server-side side effects.

**Case E: Logout and Session Revocation.** Log in → verify `/me` works → log out → retry in browser; then attempt replaying the old cookie in a test environment via an HTTP client. Both browser-side cookie removal and server-side session revocation must satisfy policy.

When designing these tests, distinguish **site** from **origin**: CORS distinguishes scheme, hostname, and port; SameSite uses a site definition with its own rules. Running two ports on the same hostname creates cross-origin without creating cross-site; choose test domains matching what you intend to verify.

## 13. Common Mistakes and How to Diagnose Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Login 200, yet `GET /me` always 401 | Browser does not store/send cookie due to SameSite, Secure, Domain, Path, or credentials mode | Inspect Set-Cookie, cookie jar, and Cookie header on subsequent requests |
| Cookie appears in headers, yet JavaScript cannot read it | `HttpOnly` is working as intended | Inspect via HTTP/browser storage APIs rather than demanding `document.cookie` |
| Regular user can read another user's ID | Backend only checks login state | Enforce object/tenant/action permissions on the server |
| 403 returned, yet resource was modified | Side effect occurred before authorization check | Perform authorization before writing and assert post-request state |
| Forged token still trusted | Only decoding JWT, skipping signature/claim validation | Verify signature, issuer/audience/expiry per policy |
| After logout, old cookie still grants access | Only deleted client cookie without revoking server session | Invalidate server session and test replaying old ID |
| Cookie deletion fails | Mismatched name/Domain/Path | Send expired cookie matching the exact scope |
| A receives B's data from CDN | Shared cache stored private response improperly | Check Cache-Control and principal isolation |
| Browser reports CORS error, yet API modified data | Server processed request; browser only blocked script from reading response | Add server-side CSRF protection and authorization |
| API returns 200 login page instead of private JSON | Client auto-followed 302 to login | Disable auto-follow to observe intermediate response |
| Cookie not sent to another app despite same company | Domain/Path/SameSite or different site | Verify scope in browser; do not copy Cookie headers manually |
| Added `Vary: Cookie`, yet data still leaks | Vary does not replace private/shared controls and auth | Fix cache policy and test user separation |

## 14. Pre-Deployment Acceptance Checklist

- [ ] A clear contract exists for credentials, auth challenges, unauthenticated/unauthorized statuses, and 404 concealment cases.
- [ ] Session cookies use `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` appropriate for production.
- [ ] Tests verify `Set-Cookie` on responses and `Cookie` on subsequent requests, not just login status.
- [ ] Tests cover session expiration, logout, revocation, post-login rotation, and replaying old sessions.
- [ ] Bearer tokens undergo signature/claim/expiry validation and are not forwarded indiscriminately across origins.
- [ ] Every resource and action enforces ownership/role/tenant checks, including PATCH/DELETE and sensitive fields.
- [ ] Rejected requests neither alter data nor disclose private fields.
- [ ] `401`, `403`, `404`, and `407` are properly distinguished, with `WWW-Authenticate` present on 401.
- [ ] Cookie-authenticated state-changing endpoints have appropriate CSRF protection.
- [ ] Credentialed CORS is tested in browsers; CORS is not treated as replacing auth/CSRF.
- [ ] Redirects and caches do not leak `Authorization`, cookies, or data across users.
- [ ] Both HTTP-layer tests and browser tests cover `SameSite`, `Secure`, and `HttpOnly`.
- [ ] Test data, cookie jars, tokens, and traces are protected without writing secrets to logs.

## 15. Self-Check Questions

1. How do `Set-Cookie` and `Cookie` differ? **`Set-Cookie`** is sent by the server in responses to set/update cookies; **`Cookie`** is sent by the client in requests when matching scope.
2. Is an `HttpOnly` cookie sent in HTTP requests? **Yes**, when scope conditions match; it only restricts JavaScript access.
3. Should a logged-in user lacking admin privileges receive 401 or 403? **Usually 403** per authorization refusal policy; 401 is for missing valid credentials.
4. Can 404 be returned when user A tries to read B's private resource? **Yes**, if the API chooses to conceal that resource's existence.
5. Why is deleting the cookie on logout insufficient? **Because the old session ID may remain valid on the server** if not revoked.
6. Does `SameSite=Lax` replace all CSRF defenses? **No**; each request and appropriate CSRF policies still need evaluation.
7. If the browser blocks JavaScript from reading a response due to CORS, does that mean the server definitely did not execute the POST? **No**. CORS is not a server-side authorization or anti-CSRF mechanism.
8. Is `Vary: Cookie` enough to stop a shared cache from serving A's profile to B? **No**; private/safe cache policies and authorization checks are required.
9. If you only send A's token to `/users/B` and get 403, is the test complete? **No**. You must confirm B's data is absent, no side effects occurred, and test other methods/roles.
10. Why is a real browser needed to test SameSite? **Because curl/Java HttpClient do not enforce full browser cookie, site, and CORS policies.**

**Standards references:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (authentication, authorization, 401/403/404/407, redirects); [RFC 6265 – HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html) (cookies and scoping); [MDN – Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies) (cookie attributes and browser behavior); [MDN – Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS); [OWASP – Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (shared caches and authentication).
