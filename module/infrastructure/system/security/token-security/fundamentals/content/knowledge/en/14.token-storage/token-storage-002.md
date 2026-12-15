# HttpOnly and Secure Cookies

## Learning Objectives

In the **Token storage** chapter of the token security module, **HttpOnly** and **Secure** are two critical attributes when using HTTP cookies to maintain sessions or carry authentication credentials. They mitigate different risks, yet cannot on their own protect the entire process of authenticating, authorizing, storing, and using access/refresh tokens.

After this lesson, you will be able to:

1. Explain why a cookie holding a session ID or token is a **sensitive authentication credential**, even if its value is merely an opaque string.
2. Accurately distinguish **HttpOnly**, **Secure**, **SameSite**, **Domain**, **Path**, **Max-Age/Expires**, and the `__Host-` and `__Secure-` prefixes.
3. Understand that **HttpOnly restricts JavaScript from reading cookies** but does not prevent XSS from making requests, and **Secure restricts cookie transmission to HTTPS** but does not encrypt the cookie value on the device.
4. Identify and mitigate **CSRF**, **XSS**, cookie leakage in logs, session fixation, token theft, and replay.
5. Choose between **Backend for Frontend (BFF) + session cookies**, cookies carrying access/refresh tokens, or in-memory tokens according to the threat model.
6. Configure cookies and CSRF policies with HTTP and Java/Spring examples, and test login, session refresh, logout, and reverse-proxy flows.

## 1. Cookies Are a Storage and Auto-Send Mechanism, Not Authorization

HTTP cookies are set by the server via the `Set-Cookie` header; the browser stores cookies according to scoping, expiration, and security policies, and then typically **automatically sends** matching cookies in the `Cookie` header on subsequent requests.

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Content-Type: application/json

{"message":"Session created"}
~~~

Then, on a matching request:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<RANDOM_SESSION_ID>
~~~

The value `<RANDOM_SESSION_ID>` only illustrates structure; in a real system, **the server must generate an unpredictable value using a cryptographic random number generator**, manage the session, and validate its state server-side. A cookie sent by the browser **does not itself prove** the sender is the account owner; cookies can still be stolen or used from a compromised browser.

### What Can a Cookie Carry?

| Cookie Content | Usage | What Must Be Protected |
|---|---|---|
| **Opaque session ID** | Points to a session and tokens stored on the backend/BFF. | Randomness, session store, revocation, never log the ID. |
| **JWT access token** | Browser automatically sends JWT to the server within cookie scope. | CSRF, cookie scope, lifetime, audience/scope, and JWT verification at the API. |
| **Refresh token** | Used to request new access tokens at the appropriate backend/token endpoint. | Special protection due to long lifetime/session renewal power; rotation and revocation. |
| **CSRF token or non-sensitive data** | Supports anti-CSRF mechanisms or UI preferences. | Never confuse CSRF values with session/access tokens. |

**Cookies, JWTs, and OAuth tokens are different concepts.** A cookie is a **browser storage and transport mechanism**; a JWT is a **token format**; access/refresh tokens have distinct **purposes**. An `HttpOnly` cookie carrying a JWT does not automatically make the JWT valid for issuer, audience, scope, or expiration.

## 2. What Does HttpOnly Actually Protect?

The **`HttpOnly`** attribute instructs the browser not to allow standard script APIs such as `document.cookie` to read or modify that cookie. The cookie is still **sent by the browser on matching HTTP requests**, including requests initiated by JavaScript when cookie-sending policies allow.

~~~http
Set-Cookie: __Host-session=<OPAQUE_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

On a page on the same host:

~~~javascript
// Cookies marked HttpOnly do not appear in document.cookie.
console.log(document.cookie);

// However, the browser can still send the cookie on same-origin calls.
const response = await fetch("/api/orders", {
  method: "GET",
  credentials: "same-origin"
});
~~~

### What Attack Type Does HttpOnly Help Prevent?

A classic XSS scenario is an attacker injecting JavaScript into the application's origin and trying to read the session ID via `document.cookie` to exfiltrate it. If the authentication cookie has `HttpOnly`, **direct extraction of the cookie value through standard JavaScript APIs** is restricted.

However, `HttpOnly` **does not render malicious JavaScript harmless**. While running inside the application's origin, a script can:

- Issue requests to application endpoints; the browser attaches matching cookies to those requests.
- Read many same-origin responses that the application allows scripts to read.
- Alter the UI, form contents, or trick users into performing actions.
- Exploit other business-logic weaknesses within the active session.

Thus, an XSS payload can still manipulate an account through a valid session **even if the script never sees the cookie string**. You must still prevent XSS via output escaping/encoding, safe HTML handling, appropriate CSP, dependency controls, and restricting sensitive operations.

### Where Does HttpOnly Not Protect?

| Context | Does `HttpOnly` Protect Automatically? | Explanation |
|---|---|---|
| Script calls `document.cookie` | **Yes**, against reading/modifying that cookie via standard script APIs. | The HttpOnly value is hidden from JavaScript. |
| XSS script sends same-origin requests | **No**. | Cookies are still sent by the browser under request rules. |
| CSRF from an external website | **Not directly**. | The attacker does not need to know the cookie value to make the browser send a request automatically. |
| Cookie theft from browser profile, malware, or backups | **No**. | HttpOnly does not encrypt local storage on the user's machine. |
| Server or proxy logs the `Cookie` header | **No**. | HttpOnly does not prevent servers from receiving cookies. |
| Token replayed after disclosure | **No**. | Anyone holding the cookie/token can try reusing it while valid. |

**Do not treat "unreadable via `document.cookie`" as proof that a session is completely safe.**

## 3. What Does Secure Actually Protect?

The **`Secure`** attribute instructs the browser to send the cookie only over a **secure transport channel**, normally HTTPS; browsers may have development exceptions around `localhost`, **which must not be relied upon in production design**.

~~~http
Set-Cookie: __Host-session=<OPAQUE_ID>; Path=/; HttpOnly; Secure; SameSite=Lax
~~~

In public web deployments:

- Requests to `https://app.example.test` can receive the cookie if other conditions match.
- Requests to `http://app.example.test` must not transmit a `Secure` cookie under normal conditions.
- Servers must use valid TLS, enforce HTTPS configuration, and redirect or avoid serving authentication UI over plain HTTP.

### Secure Does Not Mean the Cookie Value Is Encrypted

**`Secure` does not encrypt the cookie in browser storage**, does not encrypt the session ID/JWT value itself, and does not prove the caller is still the original user. It restricts cookie transmission to a secure channel; data protection in transit relies primarily on **TLS**.

A JWT with a Base64URL payload is also **not confidential** merely because it sits in a `Secure` cookie. If a token contains sensitive claims, consider data minimization, keeping tokens on the backend, or using suitable protection mechanisms.

### HTTPS, HSTS, and Redirects

| Mechanism | Role |
|---|---|
| **HTTPS/TLS** | Secures connections between TLS termination points, authenticates the server, and protects data in transit accordingly. |
| **`Secure` cookie** | Instructs the browser not to send the cookie over plain HTTP connections. |
| **HSTS** | Instructs browsers to upgrade connections to HTTPS for the policy host, reducing HTTP exposure; configure carefully and evaluate preload requirements separately if used. |
| **Disable HTTP or redirect to HTTPS** | Limits insecure entry points; simple redirects do not replace all benefits of HSTS. |

HSTS example—use only when the entire covered scope genuinely supports HTTPS:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

`includeSubDomains` is appropriate only if **every affected subdomain** is ready for HTTPS. Avoid enabling it broadly without evaluating internal assets or legacy subdomains.

### TLS Termination at a Reverse Proxy

If a load balancer or reverse proxy terminates TLS, the backend may see an internal HTTP connection and mistake the external request as insecure. You must configure **trusted forwarded headers** and proper proxy trust boundaries so the framework emits `Secure` cookies and HTTPS redirects accurately.

Never blindly trust `X-Forwarded-Proto: https` headers sent by arbitrary Internet clients. The proxy must strip/overwrite forwarded headers from untrusted sources, secure the proxy-to-backend link, and ensure the backend accepts metadata only from authenticated/trusted proxies.

## 4. Reading All Set-Cookie Attributes Completely

A well-configured auth cookie usually combines **multiple attributes**, not just `HttpOnly` and `Secure`:

~~~http
Set-Cookie: __Host-session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
~~~

| Attribute | Meaning | Practical Notes |
|---|---|---|
| **`HttpOnly`** | Blocks standard script APIs from reading/editing the cookie. | Does not prevent CSRF or XSS-initiated requests. |
| **`Secure`** | Sent only over a secure channel, normally HTTPS. | Does not encrypt the cookie at rest. |
| **`SameSite`** | Restricts when cookies are sent on **cross-site** requests. | Must evaluate `Strict`, `Lax`, `None` against application flows. |
| **`Domain`** | Specifies hosts eligible to receive the cookie within a valid domain scope. | Omitting `Domain` creates a **host-only cookie**, usually easier to scope tightly. |
| **`Path`** | Restricts the request paths to which the browser sends the cookie. | **Not a strong security boundary** between endpoints on the same origin. |
| **`Max-Age`** | Cookie lifetime in seconds from receipt. | When paired with `Expires`, `Max-Age` takes precedence per specification. |
| **`Expires`** | Expiration timestamp in HTTP date/time format. | Affected by browser clock/time normalization. |
| **`Partitioned`** | Attribute supporting partitioned cookies in certain browser environments. | Does not replace `HttpOnly`, CSRF, or third-party cookie policies; verify support before choosing. |

### Cookies Without `Max-Age` or `Expires`

These are generally **session cookies** managed by the browser. However, **do not assume they are definitely deleted when the window closes**: browsers may restore sessions if the user enables session restore. The server must **independently bound and expire sessions**, never relying entirely on browser window lifecycle.

### Long-Lived Cookies Do Not Mean Sessions Stay Valid Forever

A cookie with `Max-Age=86400` may survive 24 hours in the browser, but the server must validate **expiration, revocation status, device, permissions, and session age** per policy. If the server deletes the session early, a lingering cookie **must not grant access**.

## 5. Domain, Path, and Cookie Prefixes: Narrowing Exposure Scope

### Host-Only Cookie vs. Domain Cookie

Suppose an application uses two hosts:

~~~text
app.example.test
blog.example.test
~~~

When a cookie is set by `app.example.test` **without `Domain`**, it is typically sent back only to `app.example.test` itself (subject to Path/SameSite/Secure rules).

If you set:

~~~http
Set-Cookie: session=<ID>; Domain=example.test; Path=/; Secure; HttpOnly
~~~

The cookie can be sent to matching subdomains such as `blog.example.test`. This widens the exposure surface; if a subdomain is weaker or compromised, the risk of leaking or tampering with domain-scoped cookies increases. Do not set `Domain` unless there is a clear functional requirement and trust across subdomains has been evaluated.

### Path Does Not Provide Strong Security Isolation

~~~http
Set-Cookie: refresh=<TOKEN>; Path=/auth/refresh; Secure; HttpOnly; SameSite=Strict
~~~

`Path=/auth/refresh` can reduce which requests the browser **automatically attaches** the cookie to, but it **does not** guarantee that other scripts or endpoints on the same origin cannot influence or indirectly observe session activity. Never treat `Path` as a sandbox between applications sharing a host.

### `__Secure-` and `__Host-` Prefixes

Browser-supported prefixes enforce extra constraints when a cookie is set:

| Prefix | Notable Conditions | Benefit |
|---|---|---|
| **`__Secure-`** | Cookie must have `Secure` and be set from an appropriate secure context. | Reduces the ability to set a cookie with that name from an insecure context. |
| **`__Host-`** | Must have `Secure`, **no `Domain`**, and `Path=/`; set from an appropriate secure context. | Pins the cookie to the issuing host and reduces domain-wide cookie risks. |

Session cookie example:

~~~http
Set-Cookie: __Host-session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
~~~

`__Host-` **does not automatically imply `HttpOnly`**, so `HttpOnly` must be explicitly specified for authentication cookies. Prefixes also **do not replace CSRF protection, XSS protection, or session validation**. Check support across target browsers.

## 6. SameSite and CSRF: Why HttpOnly + Secure Are Still Not Enough

**CSRF (Cross-Site Request Forgery)** occurs when an untrusted website causes a user's browser to send an authenticated request to another website, and the server fails to adequately verify that the action was genuinely initiated by the user/legitimate application.

### Scenario

1. A user is logged into `https://bank.example.test` with an `HttpOnly; Secure` session cookie.
2. The user visits an attacker's website.
3. That site attempts to cause the browser to send a money-transfer request to the bank.
4. If the browser sends the session cookie and the bank lacks CSRF/Origin/business-policy checks, the operation may execute.

**The attacker does not need to read the cookie.** Therefore `HttpOnly` does not stop CSRF; `Secure` also does not stop CSRF because the attacker's HTTPS request still uses a secure channel.

### Three SameSite Modes

| Mode | General Meaning | Trade-offs |
|---|---|---|
| **`SameSite=Strict`** | Restricts sending cookies on cross-site initiated requests. | Stronger cookie-layer protection, but can break flows arriving from external websites or OAuth redirects. |
| **`SameSite=Lax`** | Allows certain cross-site top-level navigations with safe methods, typically GET; restricts many cross-site POST cases. | Suitable for many web apps, **does not replace CSRF defense**. |
| **`SameSite=None; Secure`** | Allows sending in cross-site contexts when permitted by browser/policies. | Requires `Secure`; increases need for CSRF controls and is affected by third-party cookie policies. |

Do not rely on each browser's **default** SameSite behavior. Set an **explicit** value matching real flows and test on target browsers.

### Site vs. Origin

Browsers distinguish **origin** (scheme + host + port) from **site** (a concept combining scheme with registrable domain used for same-site evaluation under browser rules). For example:

~~~text
https://app.example.test
https://api.example.test
~~~

These two URLs are **different origins** but generally the **same site**. `SameSite` is primarily based on **site**, not origin; therefore, a compromised subdomain **can** cause the browser to send cookies to another subdomain on same-site requests. That is why `SameSite` cannot be the sole CSRF defense in multi-subdomain architectures.

### Server-Side CSRF Prevention

Commonly combined controls:

1. **CSRF token** (synchronizer token or session-bound signed double-submit cookie by design), verified on state-changing operations.
2. **`Origin`/`Referer` validation** per policy with explicit handling for missing headers, never using domain substring matching.
3. **Fetch Metadata headers** such as `Sec-Fetch-Site` as a signal to reject dangerous cross-site requests; does not fully replace tokens where CSRF tokens are required.
4. **Appropriate `SameSite`** and **never using GET for state changes**.
5. **Additional confirmation** for high-risk transactions; XSS prevention because same-origin XSS can bypass many CSRF defenses.

Example state-changing request with a properly issued and managed CSRF token:

~~~http
POST /account/change-email HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>
Content-Type: application/json
X-CSRF-Token: <CSRF_TOKEN_BOUND_TO_SESSION>

{"email":"new-address@example.test"}
~~~

**Do not confuse a CSRF token with a bearer access token**: a CSRF token protects against forged requests per policy; a bearer token is an authorization credential. A CSRF token may be exposed to legitimate application JavaScript by design, whereas **the authentication session cookie still requires `HttpOnly`**.

## 7. Should Cookies Hold Access Tokens, Refresh Tokens, or Session IDs?

There is no single token storage location right for every architecture. Consider **who actually needs to read the token**, **where it is presented**, **JS XSS exposure**, and **CSRF from automatic cookie sending**.

### Option A — BFF + Opaque Session Cookie

An architecture often suitable for web applications is **Backend for Frontend (BFF)**:

1. The browser logs in via an appropriate Authorization Code + PKCE flow.
2. **The BFF** keeps access/refresh tokens and grant details on the **backend** in a properly protected store.
3. The browser holds only an **opaque session ID** in an `HttpOnly; Secure; SameSite` cookie.
4. The browser calls the BFF; the BFF validates session, CSRF, and policy, and uses the access token to call the Resource Server.
5. The BFF manages refresh, rotation, logout, and revocation server-side.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF / Session Backend
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>B: Sign in
    B->>F: Initiate OAuth flow
    F->>AS: Authorization Code + PKCE per design
    AS-->>F: Token response after code exchange
    F->>F: Store tokens server-side and create session
    F-->>B: Set-Cookie HttpOnly; Secure; SameSite
    B->>F: Request with session cookie and CSRF as needed
    F->>F: Validate session, CSRF, and permissions
    F->>RS: Call API with appropriate access token
    RS-->>F: Authorized response
    F-->>B: Appropriate data
~~~

**Pros:** OAuth tokens do not need to appear in page JavaScript; the backend controls refresh token storage and revocation timing. **Limitations:** the BFF must still defend against CSRF, XSS driving the browser, session hijacking, session cookie leaks, and RS authorization flaws. The session store and backend token system must be protected.

### Option B — Access Token in an HttpOnly Cookie

An API may use a cookie containing an access token. The browser sends the cookie automatically, while JavaScript cannot read it if marked `HttpOnly`. The architecture must ensure:

- The cookie goes only to the **necessary host/path**, never leaking to services outside the trust boundary.
- The API understands the cookie is an **authentication credential** and **must defend against CSRF** because the browser sends it automatically.
- The API validates the JWT/opaque token, issuer, audience, expiration, scope, and record-level permissions.
- Tokens are not logged, emitted in HTML, and have a revocation strategy.

Do not assume "the token isn't in localStorage so it's completely safe from XSS." XSS can send requests with cookies automatically attached; moreover, **tokens in cookies are not a default feature of every OAuth Resource Server** and require explicit ingestion design.

### Option C — Refresh Token in an HttpOnly Cookie

Refresh tokens can extend sessions longer and should be used only at the **designated token endpoint/refresh path**. When a system uses cookies for them, it requires:

- `HttpOnly; Secure` and an appropriately narrow cookie scope.
- CSRF/Origin checks on the refresh flow if the cookie is auto-sent by the browser.
- Rotation with refresh token reuse detection or sender-constraining per policy/client type.
- Server-side revocation, session protection, and never issuing scopes beyond the original grant.

A cookie with `Path=/auth/refresh` can reduce unnecessary transmission, but **Path is not a security boundary**. If you already chose a BFF, you can keep refresh tokens **backend-only** instead of placing them in browser cookies.

### Option D — Access Token in JavaScript Memory

Tokens kept in **application memory** avoid automatic browser cookie submission, but compromised JavaScript in the same origin can read or use the token. Storing in `localStorage` or `sessionStorage` makes tokens more accessible to XSS than HttpOnly cookies; those stores are also not protected simply by `Secure`/`HttpOnly` settings (those are cookie attributes).

No option eliminates the need to protect frontend code, restrict permissions, bound token lifetimes, and manage sessions. A BFF often reduces OAuth token exposure to JavaScript when architecturally appropriate, though it increases responsibility for protecting backend sessions.

### Selection Matrix

| Requirement | Consideration | Risks Still Requiring Mitigation |
|---|---|---|
| Web app with trusted backend, multiple OAuth APIs | **BFF + HttpOnly session cookie**, OAuth tokens on backend. | CSRF, session hijacking, refresh/revocation, backend access control. |
| Same-origin web app authenticated by session | **HttpOnly + Secure + SameSite session cookie**. | CSRF, session fixation, XSS actions, server-side session expiry. |
| Browser calling cross-origin APIs directly | Requires explicit CORS/credentials, cookie domain/site, or token transport design. | XSS, CSRF if using cookies, third-party cookie restrictions. |
| Backend-to-backend | Usually no browser cookies needed; keep credentials in a service secret store/keystore. | Secret permissions, rotation, scope/audience, replay. |
| Native mobile | Use appropriate OS secure storage/keystore instead of assuming HttpOnly cookies solve native storage. | Backups, malware, device lock, refresh/revocation. |

## 8. Cross-Origin Requests, CORS, and Cookies

A browser may need to call:

~~~text
Frontend: https://app.example.test
API:      https://api.example.test
~~~

These two endpoints are **different origins**. If the API relies on cookies, frontend fetch usually needs to enable sending credentials on cross-origin requests:

~~~javascript
const response = await fetch("https://api.example.test/orders", {
  method: "GET",
  credentials: "include"
});
~~~

However, `credentials: "include"` **does not force the browser to send every cookie**. Cookies remain governed by `Domain`, `Path`, `Secure`, `SameSite`, and browser cookie policies.

If the server allows the frontend to read the response of a credentialed CORS request, the server must return an **explicit** CORS policy, for example:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Never use `Access-Control-Allow-Origin: *` with credentialed CORS responses expecting the browser to let the app read responses. Also **never reflect arbitrary `Origin` headers** as allowed origins when credentials are enabled.

### CORS Is Not a Sufficient CSRF Defense

CORS primarily controls **JavaScript's ability to read cross-origin responses**, along with rules for certain request types/preflights. Some browser requests can still be **sent** even if the attacker cannot read the response. If a request changes state, **CSRF must still be handled**.

### True Cross-Site Cookies

If frontend and API are on two **different sites**, some cases require `SameSite=None; Secure` for cookies to be sent cross-site. However, browsers may block or restrict **third-party cookies**, so setting `SameSite=None` **does not guarantee** all browsers will send the cookie. Test in real browsers; consider a same-site BFF or another architecture instead of depending completely on third-party cookies.

## 9. Illustrative Configuration with Java and Spring

### Approach 1 — Spring Boot Session Cookie

For apps using server sessions, you can configure Spring Boot (check exact property names for your version):

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-session
        http-only: true
        secure: true
        same-site: lax
        path: /
~~~

**Deployment warning:** the `__Host-` prefix requires **no `Domain`** and `Path=/`. Inspect the actual `Set-Cookie` header to verify the container/proxy neither injects a `Domain` nor drops `Secure`. Session timeout, invalidation, and the session store are configured separately; cookie lifetime does not replace server-side session expiration.

### Approach 2 — Explicit Cookie Emission

Java example with Spring `ResponseCookie`:

~~~java
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import jakarta.servlet.http.HttpServletResponse;

final class SessionCookieWriter {
    static void setSessionCookie(
            HttpServletResponse response, String randomOpaqueSessionId) {
        ResponseCookie cookie = ResponseCookie
                .from("__Host-session", randomOpaqueSessionId)
                .httpOnly(true)
                .secure(true)
                .path("/")
                .sameSite("Lax")
                .maxAge(Duration.ofMinutes(15))
                .build();

        response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
    }
}
~~~

**Do not** generate `randomOpaqueSessionId` using `Random`, timestamps, emails, or user IDs; use a CSPRNG and manage sessions/tokens on the server. This snippet only configures the **cookie**, not session creation, CSRF, authorization, rate limiting, or token revocation.

### Approach 3 — Do Not Disable CSRF When Using Cookie Authentication

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated());

    // Example web application authenticated with a session cookie.
    // Keep CSRF protection per design; do not disable it just because the cookie is HttpOnly.
    http.csrf(Customizer.withDefaults());

    return http.build();
}
~~~

With traditional HTML forms, Spring can embed the CSRF token into the form. For an SPA calling APIs, design how the CSRF token is delivered to legitimate JavaScript (e.g., via a protected endpoint/HTML or appropriate repository) and sent back in a header per the chosen mechanism.

Some setups use a **JavaScript-readable CSRF token cookie**, which is a **CSRF token cookie**, distinct from an **authentication cookie**. **Never** set `HttpOnly=false` on session or refresh tokens just so JavaScript can read a CSRF token.

### Logout Must Do More Than Clear the Cookie

~~~java
static void clearSessionCookie(HttpServletResponse response) {
    ResponseCookie expiredCookie = ResponseCookie
            .from("__Host-session", "")
            .httpOnly(true)
            .secure(true)
            .path("/")
            .sameSite("Lax")
            .maxAge(Duration.ZERO)
            .build();
    response.addHeader(HttpHeaders.SET_COOKIE, expiredCookie.toString());
}
~~~

To delete a cookie properly, match the **name, Path, and Domain** used when setting it; `__Host-session` here has no `Domain`. **More importantly**, the backend must **invalidate the server-side session** and revoke/adjust refresh grants as appropriate; telling the browser to delete a cookie does not guarantee a stolen copy of the ID stops working.

## 10. Cookie, Session, and Token Lifecycle

### On Successful Login

1. The server authenticates/completes OAuth/OIDC via the proper flow, validating `state`/PKCE and related requirements.
2. Generate a **new high-entropy session ID**; never reuse a pre-authentication session ID.
3. Bind the session to the principal, permissions, and grant in a trusted session store.
4. Issue the `HttpOnly; Secure; SameSite` cookie with scoped `Domain`/`Path`/lifetime.
5. On every request, verify the session is still valid and enforce authorization.

### On Privilege Escalation or Re-authentication

When a user finishes logging in, steps up authentication level, changes roles, or undergoes a major security state change, **rotate the session ID** or apply framework session-fixation protection. Never turn an unauthenticated visitor ID into an admin session without rotating the ID.

### When a Refresh Token Is Used

If the BFF keeps the refresh token server-side, the browser cookie only identifies the BFF session. The backend uses the refresh token per grant/policy to obtain new access tokens, performs rotation/sender-binding if required, and handles revocation errors. Refresh tokens **must never be presented directly to a Resource Server** like access tokens.

### On Logout, Revocation, or Expiration

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser
    participant App as Session Backend / BFF
    participant AS as Authorization Server
    User->>Browser: Sign out
    Browser->>App: Logout request + CSRF protection
    App->>App: Invalidate session on server
    App->>AS: Revoke token/grant when policy requires
    App-->>Browser: Set-Cookie session Max-Age=0
    Browser->>App: Old request with cookie copy (if still held)
    App-->>Browser: Reject because session is invalidated
~~~

**Deleting a cookie** is a browser action; **invalidating a session** is a server action; **revoking access/refresh tokens** is a token/AS mechanism action. Clearly define all three outcomes in business requirements.

If the access token is a signed JWT and the RS only verifies signature/`exp`, logging out of the BFF does not automatically make **copies of JWTs leaked outside the BFF** invalid immediately. Use short TTLs, revocation, introspection/denylist, or appropriate policies if faster revocation is required.

## 11. Attacks That HttpOnly and Secure Do Not Prevent Alone

| Scenario | Why HttpOnly/Secure Alone Are Insufficient | Additional Controls |
|---|---|---|
| **XSS performing actions** | Scripts do not need to read cookies to call same-origin endpoints. | XSS prevention, least privilege, confirmation for sensitive operations. |
| **CSRF** | Browsers automatically attach cookies on matching requests. | SameSite, CSRF tokens, Origin/Fetch Metadata, side-effect-free GET. |
| **Session fixation** | Attacker tries to make the client use a known session ID. | New session ID on login/privilege change; accept only server-issued IDs. |
| **Session hijacking via device/logs** | Cookies can be stolen outside JavaScript APIs. | Never log, protect device/session store, TTLs, revocation, monitoring. |
| **Cross-subdomain cookie scope** | An overly broad `Domain` cookie can reach untrusted hosts. | Host-only cookies, `__Host-` prefix, isolate sensitive hosts. |
| **Bearer replay** | Anyone holding the ID/token can replay it while valid. | TTLs, revocation, narrow scope/audience, DPoP/mTLS for access tokens when needed. |
| **Wrong audience/scope/tenant** | Cookie attributes do not validate token contents or business permissions. | JWT/introspection validation and resource-level authorization. |
| **Proxy spoofing** | Backend trusts forwarded headers forged by external callers. | Trusted proxy configuration, header sanitization, proper TLS boundaries. |
| **Cookie persists after revocation** | A browser holding a cookie does not mean the server should keep granting access. | Server-side invalidation, refresh grant revocation. |
| **Third-party cookies blocked** | `SameSite=None; Secure` does not force browsers to accept cookies. | Browser testing, BFF, or architectures independent of third-party cookies. |

### `Secure` Cookies and Internal Networks

Do not assume internal HTTP between a proxy and backend is inherently safe. If a proxy passes sessions/tokens across internal infrastructure, secure the channel and access controls appropriately; use TLS/mTLS between services when the threat model demands it. A browser `Secure` cookie **only governs browser behavior**, not server-side internal connections.

### Does a Session ID Need to Be a JWT?

No. A random opaque session ID backed by protected server-side state is usually well-suited for session cookies. A JWT inside a cookie **is not inherently better**: if a token has not expired yet permissions are revoked, state checks are still needed; larger size and exposed claims also introduce risks. Choose representations based on system constraints, not a desire to "use JWT everywhere."

## 12. Security Testing Matrix

Assume an application at `https://app.example.test` uses a `__Host-session` cookie with `Secure; HttpOnly; SameSite=Lax; Path=/`, no `Domain`, and a backend session store:

| Test | Expected Result | What It Proves |
|---|---|---|
| Login response returns `Set-Cookie` | Contains `HttpOnly; Secure; SameSite=Lax; Path=/`, no `Domain`. | Cookie matches contract. |
| JavaScript reads `document.cookie` | `__Host-session` is absent. | HttpOnly works in browser. |
| Same-origin JavaScript calls `fetch("/account")` | Browser can send valid cookie; server still checks session. | HttpOnly does not block legitimate requests. |
| Plain HTTP access to host | Browser does not send `Secure` cookie in production conditions. | Cookie not exposed over plain HTTP. |
| Access `blog.example.test` | Does not receive `app.example.test` host-only cookie. | Host scoping. |
| Top-level GET request from another site | With Lax, cookie may be sent; GET **does not** change state. | No misunderstanding of SameSite=Lax. |
| Cross-site POST potentially carrying cookies due to policy/browser | Endpoint rejects if CSRF/Origin is invalid. | CSRF defense independent of cookie attributes. |
| Set a `__Host-` cookie with `Domain` | Prefix-supporting browsers reject the malformed cookie. | Prefix constraint. |
| XSS issues same-origin request while user is logged in | Out-of-policy actions disallowed; XSS must still be prevented. | HttpOnly does not eliminate XSS risk. |
| Server session expired while cookie still exists | Request rejected. | Server lifetime independent of cookie. |
| Logout and retry with old ID copy | Request rejected. | Server-side session invalidation. |
| Privilege upgrade without changing session ID | Test must detect this and require architectural session fixation protection. | Session rotation. |
| Cookie written to access logs/reverse proxy logs | Test/audit confirms value is stripped or sanitized. | No credential leakage via logging. |
| AS revokes refresh token | Backend must stop refreshing that grant. | Lifecycle-compliant revocation. |
| API receives JWT from cookie with wrong `aud`/`scope` | Rejected despite valid cookie attributes. | Cookies do not replace token validation. |
| Proxy receives forged `X-Forwarded-Proto` from Internet | Backend does not trust forged header or suffer downgrade. | Trusted proxy boundary. |
| Browser blocks third-party cookies | App informs/adapts flow rather than assuming cookies are always sent. | Browser policy compatibility. |

Tests should run in **real browsers** or browser-equivalent environments when verifying `HttpOnly`, `Secure`, `SameSite`, and prefixes. Controller unit tests checking only Java configuration **are not enough** to prove browsers handle cookies properly, especially across CDNs, proxies, load balancers, or cross-origin requests.

## 13. Reasoning Scenarios

**Scenario A — Does HttpOnly prevent XSS?** The session cookie has `HttpOnly`, but an attacker injects a script calling `POST /transfer` on the same origin. Can it cause harm?

**Explanation:** Yes. The script does not need to read the cookie if the browser attaches it automatically. HttpOnly reduces **direct theft of the cookie string via JavaScript**, not XSS execution or business authorization requirements.

**Scenario B — Does Secure encrypt a JWT?** An API puts a JWT in `Set-Cookie` with `Secure; HttpOnly`. Can someone obtaining the JWT string from logs read the payload of a standard signed JWT?

**Explanation:** Yes. `Secure` protects how the browser transmits the cookie, and `HttpOnly` restricts JavaScript from reading it. Neither **encrypts a JWS payload** or protects data exposed in server logs.

**Scenario C — If a cookie has SameSite=Lax, is CSRF solved?** A website uses `GET /delete-account` to delete accounts. Can it rely on SameSite=Lax?

**Explanation:** No. Lax generally allows cookies on certain **cross-site top-level GET navigations**. GET must not have side effects; use proper HTTP methods, CSRF/Origin checks, and additional confirmation for dangerous actions.

**Scenario D — Broad Domain.** `app.example.test` sets an auth cookie with `Domain=example.test`; `blog.example.test` is managed by another team. What risk arises?

**Explanation:** The cookie can be sent to the blog subdomain, expanding exposure. Use host-only cookies, optionally add `__Host-`, and separate trust boundaries between hosts.

**Scenario E — OAuth redirect loses session.** An app uses `SameSite=Strict` for the login-transaction cookie, then redirects from an AS on another site back to the callback. Why might this fail?

**Explanation:** Strict cookies are typically not sent on **cross-site initiated navigations** to the callback. Design a compatible OAuth flow, typically considering Lax for top-level GET callbacks alongside `state`/PKCE protections. If callbacks use `form_post`, evaluate SameSite/CSRF rules and browser policies separately.

**Scenario F — Logout only deletes the cookie.** The backend keeps the old session ID valid; an attacker copied the cookie before the user logged out. Can the attacker keep using it?

**Explanation:** Yes. Deleting the cookie on the device does not revoke the copy. The server must invalidate the session and handle related tokens/grants as needed.

**Scenario G — Is a BFF completely bulletproof?** OAuth tokens live on the backend; the browser only has an HttpOnly cookie. What can an attacker do by injecting a same-origin script?

**Explanation:** The script can call the BFF using the valid session cookie and interact with APIs within session permissions, so XSS prevention, business limits, CSRF, and BFF/RS authorization checks remain essential. A BFF avoids **exposing OAuth tokens directly to JavaScript**, without eliminating all risks.

**Scenario H — Cross-site cookie not sent.** An app sets `SameSite=None; Secure` and enables `credentials: "include"`, yet a browser still blocks the API cookie. Did the backend misconfigure `HttpOnly`?

**Explanation:** Not necessarily. The browser may block or restrict **third-party cookies** under privacy policies. Check Domain/Path/SameSite/CORS and browser policies; consider a same-site/BFF architecture.

## Implementation Checklist

1. **Identify the credential:** session ID, access token, or refresh token? Who must read it, who must keep it secret, and who is authorized to use it?
2. **Enable `HttpOnly` on authentication cookies** to reduce JavaScript extraction; do not treat it as comprehensive XSS protection.
3. **Enable `Secure` with HTTPS/TLS**, consider HSTS and trusted proxy configuration; do not depend on HTTP/localhost exceptions.
4. **Choose `SameSite` intentionally** based on OAuth redirects, frontend/API origins, and cross-site needs; do not rely on browser defaults.
5. **Apply CSRF defenses** on state-changing endpoints: CSRF tokens, Origin/Fetch Metadata, and safe HTTP methods.
6. **Scope host/path tightly:** prefer host-only cookies, consider `__Host-`, avoid broad `Domain` unless necessary; remember Path is not a security boundary.
7. **Bound lifetimes server-side:** cookie `Max-Age`, session TTL, timeouts, session rotation, and server-side invalidation.
8. **Keep OAuth tokens server-side where appropriate:** BFF + session cookies reduce token exposure to JavaScript; still protect BFF sessions.
9. **Protect refresh tokens:** appropriate storage, rotation/reuse detection or sender-constraining per policy, and revocation on logout/consent changes when needed.
10. **Never log credentials:** redact `Cookie`, `Set-Cookie`, `Authorization`, exceptions, analytics, traces, and URLs.
11. **Validate tokens and permissions at the RS:** issuer, signature/introspection, audience, exp/nbf, scope, and owner/tenant/permission; cookie flags do not replace this.
12. **Test browser and infrastructure:** cross-origin/CORS, TLS termination, prefixes, SameSite, CSRF, session fixation, logout, and replaying copied cookies.

## Summary

**`HttpOnly`** restricts JavaScript from reading/modifying **authentication cookies**, while **`Secure`** restricts browsers from sending cookies over insecure connections. **Both are helpful necessary conditions, not complete authentication or authorization mechanisms**: browsers can still send cookies automatically so **CSRF** must be mitigated; XSS JavaScript can still act within the session; credentials leaked outside JavaScript can still be replayed. Combine **`SameSite`, host scoping, HTTPS, session management, token protection, and Resource Server authorization policies**. For web apps with a suitable backend, **a BFF holding OAuth tokens on the server and placing an opaque session ID in an HttpOnly/Secure cookie** is a strong design choice, while still requiring XSS, CSRF, session hijacking, and revocation controls.

### References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
- [MDN — Set-Cookie HTTP response header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN — Secure cookie configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
