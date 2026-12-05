# Cookies, Client-Side Storage, and Credential Lifetimes

## Lesson Objectives

A web application can identify a user through a **session cookie**, a **token**, or another authentication mechanism. Meanwhile, browsers offer multiple storage locations such as **localStorage**, **sessionStorage**, **IndexedDB**, JavaScript memory, and Cache Storage. These differ in scope, lifetime, and JavaScript accessibility. Choosing the wrong storage location or equating **cookie expiration** with **authentication lifetime** can lead to situations where a user believes they logged out yet credentials remain valid, or a session expires while the cookie still shows up in DevTools.

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module: applying HTTP and browser defense layers with Spring Security, from **CSRF, CORS, security headers, CSP, and HSTS** to the HTTP firewall and session protection. Concepts are tied to both **Servlet** and **Reactive/WebFlux**.

After this lesson, you can:

1. Distinguish the **cookie jar**, **localStorage**, **sessionStorage**, **IndexedDB**, JavaScript memory, and their limitations.
2. Explain the lifecycle **Set-Cookie → browser stores → browser sends Cookie → server validates session**.
3. Design **Domain, Path, Secure, HttpOnly, SameSite, Max-Age, Expires** properly; understand host-only cookies, the **__Host-** prefix, and cookie partitioning.
4. Distinguish **session cookies**, **persistent cookies**, **idle timeout**, **absolute lifetime**, **token expiration**, **refresh token rotation**, and remember-me.
5. Identify risks of **CSRF, XSS, token replay, session fixation, and session hijacking** when choosing how to store credentials.
6. Design logout, session revocation, client-data cleanup, and multi-tab/multi-device consistency checks.
7. Apply basic configuration and testing in Spring Security **Servlet** and **Reactive**, and diagnose cases where a cookie remains yet the user receives 401/403.

## 1. Three Questions to Separate When Asking "Is the User Still Logged In?"

Suppose a user logs in at **https://app.example.com**, while the API uses session cookies or tokens at **https://api.example.com**. The system must distinguish three layers:

1. **Does the browser still hold the credential?** Is the cookie in the cookie jar? Is the token still in memory/localStorage/IndexedDB?
2. **Does the browser or application send the credential on this request?** Depends on target URL, cookie policy, fetch credentials mode, how the client attaches Authorization, HTTPS, and site context.
3. **Does the server still accept that credential?** Has the session expired or been revoked? Is the token expired, invalidated, invalidly signed, or lacking permissions?

A user might see the cookie still present in DevTools while **the server returns 401** because the server-side session expired. Conversely, a cookie deleted in one tab **does not prove the server-side session ID was revoked**: if someone copied the session ID before the cookie was deleted, the session ID may remain usable until invalidated by the server.

~~~mermaid
flowchart TD
    A["Does browser still hold credential?"] --> B{"Does request send credential?"}
    B -->|No| C["Request is not authenticated by this credential"]
    B -->|Yes| D{"Does server still accept credential?"}
    D -->|No| E["401 / re-authentication required or appropriate response"]
    D -->|Yes| F{"Is user authorized?"}
    F -->|No| G["403 or access denied"]
    F -->|Yes| H["Execute per permissions and business rules"]
~~~

The diagram depicts only a typical verification flow. Some public endpoints need no credentials, and exact HTTP status codes depend on application handling.

### 1.1. A Common Session Cookie Sequence

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Spring Security
    participant R as Session repository
    U->>B: Submit login credentials
    B->>S: POST /login (credentials)
    S->>S: Authenticate, protect against session fixation
    S->>R: Create/store session
    S-->>B: Set-Cookie: __Host-session=opaque; Secure; HttpOnly
    B->>B: Store cookie per policy
    U->>B: Open /account
    B->>S: GET /account + Cookie: __Host-session=opaque
    S->>R: Look up session and check state
    R-->>S: Session valid / expired
    S-->>B: Return data or deny
~~~

The **session ID** should be an unpredictable value from which user information cannot be inferred. Typically the server holds authentication state and binds the session ID to a security context. Cookies are sent to the server under browser rules, **not proving the request was user-intended**—which links directly to CSRF.

## 2. Cookies: Data That the Browser Can Send Automatically

Cookies are a small storage mechanism managed by the browser and selectively sent based on the **target URL and request context**. Servers normally set cookies via the **Set-Cookie response header**:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
~~~

Subsequent requests may include:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque-id
~~~

**Set-Cookie** and **Cookie** are two different headers:

| Header | Direction | Meaning |
| --- | --- | --- |
| **Set-Cookie** | Response from server | Instructs the browser to add, update, or delete a cookie. |
| **Cookie** | Request from browser | Sends the names and values of eligible cookies. |

When sending the Cookie request header, the browser **does not send back attributes** like HttpOnly, SameSite, Path, or Max-Age. The server must know its cookie configuration and **validate the session ID**, never assuming a cookie is valid just because it appeared in the header.

### 2.1. Host-Only vs. Domain Cookies

Cookies without a Domain attribute are normally **host-only**:

~~~http
Set-Cookie: session=abc; Path=/; Secure; HttpOnly
~~~

If a response from **https://api.example.com** creates that cookie, the cookie normally applies only to host **api.example.com**. Frontend page **app.example.com** does not automatically gain permission to read the API's HttpOnly cookie value.

If the server sets:

~~~http
Set-Cookie: preference=dark; Domain=example.com; Path=/; Secure
~~~

the cookie can be sent to **example.com**, **app.example.com**, **api.example.com**, and matching subdomains when other conditions are satisfied.

Notes:

- Browsers reject invalid Domains or public suffix scopes under cookie rules; a server cannot set cookies for an unrelated domain.
- A wide Domain can expand attack surface to **untrusted or compromised subdomains**.
- **Ports do not create a cookie boundary.** A cookie for host localhost can match both localhost:3000 and localhost:8080 if other conditions align, even though those two URLs are **cross-origin** due to different ports.
- Domain and Path **do not replace authentication or authorization**.

For sensitive sessions, prefer **host-only cookies** whenever the architecture allows.

### 2.2. Path, Secure, and HttpOnly

| Attribute | Effect | Does not guarantee by itself |
| --- | --- | --- |
| **Path=/** | Cookie can match paths under the site root. | Path is not a strong security boundary between applications on the same host. |
| **Secure** | Browser sends only over channels considered secure under cookie policy, primarily HTTPS. | Does not encrypt the cookie at rest or prevent XSS/CSRF. |
| **HttpOnly** | Normal JavaScript cannot read the cookie via document.cookie. | Does not stop the browser from sending the cookie, and does not prevent CSRF. |

Example:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

An **HttpOnly** cookie can still be automatically attached to HTTP requests by the browser when all conditions match. Blocking scripts from reading the session ID reduces the risk of direct theft via document.cookie, yet an **XSS script running on the same origin** can still trigger requests using the active session. That is why HttpOnly does not replace XSS and CSRF defenses.

**Secure** must be paired with **HTTPS** in production deployments. If Spring Boot sits behind an HTTPS reverse proxy while the backend receives internal HTTP, configure forwarded headers/proxies trustworthily—never blindly trust client-sent X-Forwarded-Proto headers.

### 2.3. SameSite: Cookies Follow Site, Not Origin

Under **schemeful same-site** for regular domains, site is based on scheme and **registrable domain** (Public Suffix List). The two URLs **https://app.example.com** and **https://api.example.com** are typically **same-site yet cross-origin**.

| SameSite | General behavior | Limitations |
| --- | --- | --- |
| **Strict** | Cookie is sent only in matching same-site contexts. | Users arriving via an external link may not carry the cookie on the initial navigation. |
| **Lax** | Sent in same-site contexts and certain top-level navigations using safe methods like GET from another site. | Does not guarantee blocking every dangerous request; never use GET for state-changing actions. |
| **None; Secure** | Allows cookies in cross-site contexts under specific conditions. | Can still be blocked by third-party cookie policies and partitioning. |

Cookies without an explicit SameSite attribute are typically handled by many browsers with a Lax-like default, potentially with compatibility exceptions for newly created cookies. **Do not rely on defaults for CSRF defense design**; declare attributes explicitly and test them.

For example, **Lax** can let the browser send cookies when a user clicks a top-level GET link from an external site. Therefore **GET /transfer** or **GET /logout** with side effects is a dangerous design.

### 2.4. __Host- and __Secure- Prefixes

Browsers support cookie prefixes that enforce extra attributes when accepting cookies:

~~~http
Set-Cookie: __Secure-pref=dark; Secure; Path=/
Set-Cookie: __Host-session=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

- **__Secure-** requires the cookie to be set from a secure source and include the Secure attribute.
- **__Host-** requires Secure, **Path=/**, and **no Domain**, binding the cookie more tightly to the host.

The __Host- prefix is especially useful for session cookies when an application uses the full path of one host. However, it **does not prevent CSRF, XSS, or session hijacking** if credentials are exposed in another way.

### 2.5. Cookies Do Not Have Unlimited Size or Count

Cookies are constrained in size, count per host/domain, and browser-specific policies. Stuffing too much data into cookies causes issues:

- Requests carry large Cookie headers, increasing transmission overhead and risk of rejection by servers/proxies.
- Client-side data can become stale or tampered with if not properly validated.
- Sensitive data may leak through HTTP processing surfaces if not designed carefully.

In a server-session model, **putting only an opaque session ID in the cookie** is usually easier to control than storing permission or profile payloads directly in cookies. If using cookies containing state/tokens, evaluate signatures, encryption when needed, size limits, and revocation.

## 3. Client-Side Storage: Not Every Store Automatically Sends Data

Browsers offer multiple storage APIs. Unlike cookies, **localStorage, sessionStorage, and IndexedDB are not automatically turned into Cookie or Authorization headers by the browser**.

### 3.1. Comparison Table of Main Options

| Storage location | Typical scope | Lifetime | Can JavaScript read it? | Automatically attached to HTTP requests? |
| --- | --- | --- | --- | --- |
| **Non-HttpOnly Cookie** | Domain/host, Path, cookie policy | Session cookie or dated | Yes, within applicable scope and policy | **Yes, when eligible**, if URL and request match. |
| **HttpOnly Cookie** | Domain/host, Path, cookie policy | Session cookie or dated | **No** via document.cookie | **Yes, when eligible**, if URL and request match. |
| **localStorage** | By origin, subject to storage partitioning/policy in special contexts | Typically persists across page loads and browser restarts until cleared/evicted | Yes, from scripts running in that origin | **No**. |
| **sessionStorage** | By origin **and top-level browsing context/tab** | Typically for the page session lifetime, can survive reloads/restores | Yes, in the matching context | **No**. |
| **IndexedDB** | By origin, may be partitioned/restricted by policy | Typically persists across reloads; has quota, eviction, and policies | Yes, via asynchronous API | **No**. |
| **JavaScript memory** | Page, worker, or module runtime | Typically lost on runtime destruction/reload; depends on SPA architecture | Yes, by authorized code in runtime | **No**. |
| **Cache Storage** | Origin/storage partition, service worker | Persists until deleted/evicted, subject to quota | Yes, via Cache API in authorized contexts | **Does not automatically** send tokens like cookies. |

The word **typically** matters: browsers can clear data due to private mode, quota limits, user clearing site data, anti-tracking features, or browser storage cleanup. **Local storage is not a persistent database with absolute guarantees**.

### 3.2. localStorage: Survives Reloads, Yet Easily Read by Same-Origin JavaScript

Example:

~~~javascript
localStorage.setItem("theme", "dark");

const theme = localStorage.getItem("theme");
console.log(theme);

localStorage.removeItem("theme");
~~~

localStorage is suited for **non-sensitive UI preferences**. If storing an access token here:

~~~javascript
localStorage.setItem("accessToken", token);
~~~

malicious JavaScript running in the **same origin** via XSS can read the token from localStorage and exfiltrate it. The browser does not send that token automatically: the application itself must read it and attach it to the Authorization header.

**Do not treat localStorage as a safe vault for long-lived credentials by default.** In applications exposed to XSS risk, direct script accessibility must be seriously evaluated.

### 3.3. sessionStorage: Scoped to Page Session, Not Safe Logout

Example:

~~~javascript
sessionStorage.setItem("draftOrder", JSON.stringify({
  productId: 42,
  quantity: 1
}));

const draft = JSON.parse(sessionStorage.getItem("draftOrder") ?? "null");
~~~

sessionStorage is normally bound to **origin and tab/page session**. It can survive reloads and certain tab-restore mechanisms; in some cases, a new tab opened via opener can receive an initial copy of sessionStorage before diverging.

Never rely on "closing the tab terminates all login sessions" when credentials are **still-valid server sessions or refresh tokens**. Removing an entry from sessionStorage in one tab does not expire the server-side session.

### 3.4. IndexedDB: Stores Application Data, Adds No Authentication

IndexedDB suits structured client data, larger capacities than localStorage, and asynchronous APIs. An offline app might cache forms, drafts, or metadata in IndexedDB.

However, same-origin code with JavaScript access can read data in IndexedDB. When storing sensitive data, enforce minimization, lifecycle cleanup, XSS defenses, and shared-device impact assessment.

Never treat IndexedDB as a secret store simply because its API is more complex than localStorage.

### 3.5. JavaScript Memory: Reduces Persistence, Does Not Eliminate XSS

Example holding an access token in a variable:

~~~javascript
let accessToken = null;

function acceptToken(token) {
  accessToken = token;
}

async function loadProfile() {
  return fetch("/api/profile", {
    headers: {
      Authorization: "Bearer " + accessToken
    }
  });
}
~~~

A token in JavaScript memory is usually cleared on page reload, yet **malicious code running in the same origin can still call APIs or tamper with token usage**. Runtime memory reduces certain long-lived storage surfaces; it **does not protect against XSS on its own**.

### 3.6. Service Workers, Cache Storage, and Post-Logout Data

Service workers can manage resources and Cache Storage for offline support. If an application caches responses containing personal data, that content can **remain on the device after the server session expires** unless the application clears/manages the cache.

Use **Cache-Control: no-store** for sensitive responses when avoiding HTTP caching, while still actively managing data that **application code itself** stores in IndexedDB or Cache Storage. Do not assume no-store automatically erases copies the app wrote to other storage APIs.

Also ensure service workers never accidentally serve user A's cached data to user B on a shared device due to cache keys that ignore identity or session.

## 4. Cookies and Storage Have Different Origin Boundaries

### 4.1. SOP and Web Storage

For regular HTTP/HTTPS URLs:

**Origin = scheme + host + port**

~~~text
https://app.example.com        → origin A
https://api.example.com        → origin B
https://app.example.com:8443   → origin C

A, B, C are different origins.
~~~

JavaScript at origin A cannot directly read B's localStorage, even though both hosts are typically **same-site**. Two different ports on the same hostname are also different origins.

Cookies, by contrast, depend on **Domain/host, Path, Secure, SameSite**, without isolating by port the way origins do. That is why a localhost cookie can apply across multiple ports, while localStorage of **http://localhost:3000** and **http://localhost:8080** are two separate spaces.

### 4.2. CORS Does Not Open Read Access to Another Origin's localStorage

Suppose a frontend at app.example.com calls an API at api.example.com:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

If the API grants appropriate CORS permission, JavaScript can read the **response**. This **does not grant direct permission to read localStorage/IndexedDB** belonging to api.example.com or read the DOM of a cross-origin iframe.

CORS is a mechanism for controlled sharing of **HTTP responses**, not for merging origins into one storage space.

### 4.3. Third-Party Cookies and Partitioning

A third-party widget embedded in another website can be subject to **third-party cookie blocking** or cookie partitioning. Some browsers support partitioned cookies using **Partitioned**:

~~~http
Set-Cookie: __Host-widget=opaque; Secure; HttpOnly; Path=/; SameSite=None; Partitioned
~~~

In applicable contexts, the cookie is partitioned per top-level site rather than sharing one third-party cookie across every site. Features and support details vary across browsers; do not treat it as a guarantee that every iframe gets cookies.

When applications require cross-site SSO/iframe integrations, test the storage/cookie policies of target browsers. CORS and credentials: include **do not automatically bypass third-party cookie restrictions**.

## 5. Cookie Expiration: Session Cookies and Persistent Cookies

### 5.1. Session Cookies Do Not Necessarily Expire When Closing One Window

A cookie without **Expires** or **Max-Age** is typically considered a **browser session cookie**:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

It is tied to the browser session concept, yet many browsers support **session/tab restoration** after restarts. Therefore **never treat closing a window or quitting the browser as a reliable logout mechanism**.

To ensure access ends according to policy, the server must enforce independent **idle timeout, absolute timeout, or session revocation**.

### 5.2. Persistent Cookies: Expires and Max-Age

Example:

~~~http
Set-Cookie: rememberChoice=yes; Path=/; Secure; SameSite=Lax; Max-Age=604800
~~~

**Max-Age=604800** requests a cookie lifetime of roughly seven days, calculated under cookie rules. **Expires** can specify an absolute expiration timestamp:

~~~http
Set-Cookie: preference=compact; Path=/; Secure; Expires=Wed, 09 Dec 2026 00:00:00 GMT
~~~

If both **Max-Age** and **Expires** are present, **Max-Age takes precedence** in standards-compliant browsers.

Expired cookies are no longer selected by the browser to send. Yet an unexpired cookie **does not prove the server-side session is still alive**. Never set a seven-day Max-Age and assume the server session also lasts seven days.

### 5.3. Deleting a Cookie Must Match Name and Scope

To instruct the browser to delete a cookie, the server can send:

~~~http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

Pay attention to **cookie name, Domain (if set), and Path** to delete the exact record. If a cookie was created with Path=/app yet logout sends Path=/, you may end up creating/overwriting a different cookie instead of deleting the original one.

Deleting a cookie in the response affects only the browser's cookie jar; it **does not revoke an active session on the server**. A secure logout strategy must handle both layers.

### 5.4. System Time and Clock Skew

The Expires header uses absolute timestamps and can be affected by clock skew between client and server; browsers have their own handling rules. **Max-Age** is generally easier to reason about for relative lifetimes.

For tokens with time claims such as exp/nbf/iat, **the server or token verifier must apply a controlled clock and allowed skew**. Never rely on client-reported time to decide whether a token is valid.

## 6. Server-Side Session Lifetime

A session can be managed in server memory, an HTTP session store, Redis, or a centralized solution like **Spring Session**. Key concepts:

| Concept | Explanation | Example |
| --- | --- | --- |
| **Idle timeout / max inactive interval** | Session expires after a recorded period of inactivity per server policy. | No activity for 20 minutes expires the session. |
| **Absolute session lifetime** | Session cannot extend beyond a total lifetime since creation/login, even with continuous activity. | Force re-authentication after 12 hours. |
| **Sliding expiration** | Valid activity can refresh the inactivity deadline. | Each matching request extends the idle deadline, without necessarily extending the absolute deadline. |
| **Session invalidation / revocation** | Server actively invalidates the session. | Logout, password change, administrator terminating a session. |
| **Session fixation protection** | Rotate or regenerate the session ID upon successful authentication per security strategy. | Pre-login session ID is not dangerously reused. |
| **Concurrent session control** | Limits or manages simultaneous sessions across multiple devices/tabs. | Notify active sessions or cap session count. |

Values like **20 minutes** or **12 hours** are only policy examples, not mandatory defaults in Spring Security or fixed recommendations for every product.

### 6.1. Cookie Remains Yet Server Session Expired

Suppose the browser holds:

~~~http
Cookie: __Host-session=abc123opaque
~~~

However, the session store evicted record abc123opaque due to idle timeout. The server receives the request yet cannot restore a security context; the result may be **401**, a redirect to the login page, or an equivalent response per application configuration.

Diagnose in order:

1. Was the cookie actually sent to this URL?
2. Does the session ID still exist in the repository?
3. Did the session expire or get invalidated?
4. Was Authentication restored from the session?
5. Does Authorization allow the endpoint?

Do not see a Cookie header and immediately conclude "Spring Security broke login".

### 6.2. Sliding Sessions and Background Requests

If every valid request extends the idle timeout, background requests such as polling, data refreshes, or heartbeats can **keep a session alive even when the user is not interacting**. Depending on security goals, that can be undesirable behavior.

Decide explicitly:

- Which actions count as genuine user activity?
- Is there an **absolute lifetime** to force re-authentication?
- Should an idle-expired session be automatically restored via remember-me?
- When a user locks the screen, changes password, or has their account disabled, which sessions must be revoked?

Not every default session store provides an absolute lifetime out of the box; enforcing one requires supplementary policy suited to your architecture.

### 6.3. Sessions Across Multiple Servers

If an application runs multiple instances using **per-instance in-memory sessions**, requests can hit cases where a session exists on machine A yet not on machine B. This is easily mistaken for random cookie expiration.

Consider a **shared session repository** (such as Spring Session with Redis) or an architecture-appropriate strategy. Using a shared store does not by itself solve CSRF, fixation, cookie protection, or authorization.

## 7. Access Tokens, Refresh Tokens, and Remember-Me

### 7.1. Access Tokens Have Independent Verification Lifetimes

A self-contained access token such as a JWT may contain claims:

~~~json
{
  "sub": "user-42",
  "iss": "https://auth.example.com",
  "aud": "orders-api",
  "iat": 1790000000,
  "exp": 1790000900
}
~~~

These numbers only illustrate timestamp formatting. **exp** typically indicates when the token is no longer accepted; the server must verify the signature or token validation method, issuer, audience, exp, and related conditions. Never trust a token just because the frontend can decode the JSON payload.

If an access token is stored in localStorage, the browser **does not automatically** attach it to HTTP requests. The application must actively add it:

~~~javascript
const token = getTokenFromApplication();

await fetch("https://api.example.com/api/me", {
  headers: {
    Authorization: "Bearer " + token
  }
});
~~~

**getTokenFromApplication()** is an illustrative application helper, not a browser API. Using Bearer tokens can reduce certain CSRF vectors if tokens are only actively attached by legitimate code, yet defenses against **XSS, token theft, replay, and broken authorization** remain required. If a refresh token sits in an automatically sent cookie, the refresh endpoint must still be evaluated for CSRF.

### 7.2. Refresh Tokens Need Lifecycle and Revocation Mechanisms

Refresh tokens typically allow obtaining new access tokens without forcing immediate re-login. Because they maintain authentication longer than access tokens, they require:

- Storage whose risk aligns with the architecture; prefer limiting JavaScript access when unnecessary.
- **Rotation** or reuse-restriction mechanisms per the identity provider's design.
- **Revocation** upon logout, password change, account lock, or suspicious activity.
- Explicit **absolute** and/or **idle** lifetimes.
- Binding to client/session/scopes per the authentication mechanism used.
- Never placing tokens in URL queries, logs, analytics, or error messages.

Do not confuse "JWT access token exp in 15 minutes" with "user is logged out after 15 minutes": if the refresh token remains valid, the app can obtain a new access token per policy.

### 7.3. Remember-Me Differs from a Simple Session Cookie

A **remember-me** feature can let the application recognize a user after the HTTP session ends. It is usually a credential with its own lifetime, such as a cookie stored longer than the session.

This creates **a two-tier lifecycle**:

~~~text
HTTP session ends
     ↓
Remember-me credential may still be valid
     ↓
Application may re-authenticate per remember-me policy
~~~

Therefore, if the goal is "complete logout", check **both the current session and the remember-me credential**. Certain remember-me cookies, if stolen, can be replayed if not properly revoked/rotated.

In Spring Security, remember-me configuration is a **separate feature**, not enabled by default just because the app uses sessions. Implement it only with a clear requirement, appropriate lifetime, and revocation/token repository suited to security needs.

### 7.4. Do Not Use Refresh Tokens or Remember-Me to Bypass Session Expiration Policies

If a system requires re-authenticating users before sensitive actions, do not let refresh/remember-me flows silently restore full privileges indefinitely. Consider **step-up authentication** for risky actions, limiting time since last strong authentication, and revoking long-lived credentials on security events.

## 8. Choosing Where to Store Credentials: Security Trade-Offs

A common question is: **should access tokens be stored in localStorage or HttpOnly cookies?** There is no universally safe answer without considering the threat model and actual authentication flow.

### 8.1. Trade-Off Matrix

| Approach | Typical strengths | Main risks | Additional requirements |
| --- | --- | --- | --- |
| **Session ID in HttpOnly, Secure cookie** | JavaScript cannot read session ID directly; browser manages sending; server actively revokes sessions. | Automatically sent cookies can be abused for **CSRF**; if XSS exists, malicious script can still issue requests under the current session. | CSRF tokens, SameSite, authorization, session fixation protection, TLS, CSP/XSS defense. |
| **Access token in JavaScript memory** | Not persisted on disk across regular reloads; app controls when Authorization is added. | Same-origin XSS scripts can use the token or call APIs; reloads lose the token unless restored. | CSP/XSS defense, short lifetime, securely designed token refresh flow. |
| **Access token in localStorage** | Easy to implement, persists across reloads and browser sessions. | Same-origin JavaScript can read the token; token may linger unintentionally. | Strict XSS defense, clear expiration and revocation, storage policy review. |
| **Access token in sessionStorage** | Scoped to page session, narrower than localStorage in many cases. | XSS scripts can still read it; tab restore or tab-opening flows make "closing tab ends it" unreliable. | XSS defense, lifecycle and cleanup policy. |
| **Refresh token in HttpOnly cookie** | Limits JavaScript from reading refresh token directly. | Requests to the refresh endpoint may carry the cookie automatically; CSRF/refresh abuse and replay must still be assessed. | Rotation/reuse detection/revocation, CSRF where appropriate, Secure, SameSite, path/host scope. |
| **Token or key in IndexedDB** | Convenient for offline apps and structured data. | Same-origin JavaScript can generally access it; data persists across reloads. | XSS defense, deletion/eviction policy, minimizing sensitive data. |

**No storage mechanism replaces server-side authentication and authorization.** CORS does not turn localStorage into a safe vault, and HttpOnly does not completely prevent actions from scripts injected into a trusted origin.

### 8.2. Evaluate by Scenario, Not by Slogans

A system with same-origin UI and API, a session store, and sensitive transactions can often use **HttpOnly session cookies** combined with CSRF tokens. An API called by mobile apps, background services, or OAuth2/OIDC frontends may use Bearer tokens via an appropriate flow. The same system can combine sessions and tokens in different areas, provided there is a **clear boundary**.

Ask:

1. Which credentials **does the browser send automatically** when another site tries to initiate a request?
2. Which credentials **can same-origin JavaScript read**?
3. If a credential is stolen, can it be **revoked**, or must you wait for expiration?
4. When a user logs out, which credentials remain in **other tabs, other devices, or other storage**?
5. When a password changes or an account is locked, what mechanism revokes access immediately?
6. When responses contain sensitive data, might caches or service workers keep storing the data?

### 8.3. XSS and CSRF Have Different Models

~~~text
XSS:
  Malicious code runs inside a trusted origin
    → can read JavaScript-accessible storage
    → can call APIs with the page's privileges

CSRF:
  Untrusted page initiates a request to another application
    → browser may automatically attach cookies/session
    → server must verify the action's validity
~~~

- **CSP**, context-aware escaping, safe input handling, and dependency hygiene help mitigate XSS risk.
- **CSRF tokens**, SameSite, and Origin/Fetch Metadata per policy help mitigate CSRF risk.
- **Authentication/authorization** still govern user identity and permissions at every endpoint; never infer them from client-side storage location.

With **CSP frame-ancestors/X-Frame-Options**, the server can also restrict sensitive pages from being embedded in iframes. **HSTS** helps browsers enforce HTTPS for a host per policy, yet does not address session lifetime or token revocation.

## 9. Spring Security Servlet: Session Cookies and Lifetime

With Spring Boot 3.x and Spring Security 6.x on **Spring MVC/Servlet**, session cookies and idle timeout can be configured via servlet session properties.

### 9.1. Example application.yml for Servlet

~~~yaml
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        name: __Host-session
        path: /
        secure: true
        http-only: true
        same-site: lax
~~~

**Interpreting correctly:**

- **server.servlet.session.timeout** configures session idle timeout for the servlet/session manager in use, not an absolute lifetime since login.
- **cookie.name** chooses the session cookie name managed by the container/session integration.
- The name **__Host-session** requires **Secure, Path=/**, and no Domain; otherwise browsers may reject the cookie.
- **secure: true** fits HTTPS production; HTTP dev environments need separate configuration rather than turning off Secure in production for debugging.
- **http-only: true** prevents JavaScript from reading the session cookie; does not prevent the browser from sending it.
- **same-site: lax** reduces cookie sending in many cross-site contexts; does not replace CSRF tokens.

If configuring Spring Session or a custom proxy, verify the **actual cookie in responses** and the repository's actual timeout rather than reading configuration files alone. Servlet properties do not necessarily govern every custom session store/plugin.

### 9.2. SecurityFilterChain: Keeping CSRF and Protecting Login/Logout

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSessionSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation -> fixation.changeSessionId()))
                .logout(logout -> logout
                        .invalidateHttpSession(true)
                        .deleteCookies("__Host-session"))
                // Default CSRF protection remains active.
                .build();
    }
}
~~~

Example for an application with **form login**. Depending on version and servlet container, session fixation protection may already be enabled by default; the configuration above makes explicit the intent to **rotate the session ID after authentication**. For another cookie name, adjust deleteCookies accordingly.

**Do not treat a logout handler deleting cookies as sufficient for every case.** Verify that the session is invalidated on the server, cookies are actually deleted with matching **Path/Domain**, remember-me tokens (if any) are revoked, and other credentials also follow a revocation flow.

If an SPA sends logout via cross-origin fetch, add matching CORS configuration. State-changing requests like POST /logout usually need a **CSRF token** when CSRF is enabled. Never turn logout into GET just because the frontend wants a link.

### 9.3. Storing Sessions in a Shared Session Store

A multi-instance deployment can use **Spring Session** with a shared repository to avoid per-instance-only sessions. However, repository configuration, expiration, and cleanup must fit Redis/DB and deployment topology. Test:

- Session expires after the actual idle timeout.
- Requests after logout do not restore the old session.
- Session ID rotation after login does not leave the old session ID with unintended privileges.
- Multiple instances yield the same result for a valid session.
- Revoking a session on one instance is observed by other instances per policy.

Do not assume cookie Max-Age automatically stays synchronized with the session store's TTL.

### 9.4. Cookie Max-Age and Server Session Timeout Differ

Suppose a session cookie lasts seven days yet the session store keeps only 20 minutes of inactivity. After 25 minutes of inactivity, the cookie may still appear in the browser while the server has already evicted the session.

If you want the browser to **clear cookies in alignment** with session policy, design cookie expiration clearly and ensure the server never accepts expired tokens. You cannot always force a browser to delete a cookie at the exact instant the server expires the session while the browser is offline.

## 10. Spring Security Reactive/WebFlux: WebSession and Cookie ID

WebFlux uses **WebSession**, not Servlet's HttpSession. You can use **WebSessionIdResolver** and its cookie builder to set the cookie ID name and attributes.

### 10.1. Configuring SecurityWebFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/public/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                // Default CSRF protection remains active.
                .build();
    }
}
~~~

This example keeps CSRF and requires authentication on non-public endpoints. Real form login/logout must be designed to match the frontend, SecurityWebFilterChain, and the application's token flow.

### 10.2. Configuring the WebSession Cookie ID

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("__Host-session");
        resolver.addCookieInitializer(cookie -> cookie
                .path("/")
                .secure(true)
                .httpOnly(true)
                .sameSite("Lax"));
        return resolver;
    }
}
~~~

This snippet illustrates the WebFlux API for setting session cookies on HTTPS production. Do not set Domain when using the **__Host-** prefix. In real systems, if Spring Session Reactive or a custom SessionIdResolver is already declared, integrate at the right place to avoid duplicate bean conflicts.

### 10.3. WebSession Idle Timeout

WebFlux supports managing the **idle timeout** of WebSession. Example helper inside a handler authorized to modify the current session:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import org.springframework.web.server.ServerWebExchange;

Mono<Void> configureSessionIdleTimeout(ServerWebExchange exchange) {
    return exchange.getSession()
            .doOnNext(session ->
                    session.setMaxIdleTime(Duration.ofMinutes(20)))
            .then();
}
~~~

The snippet above is a **helper**, not an application-wide session configuration class. It must be invoked at an appropriate point in the designed session flow, such as when initializing or updating session policy. Do not let every public request create a session just to run the helper.

Real applications must also check the timeout of **WebSessionStore or Spring Session Reactive repository** if used, plus server cleanup of expired sessions. **Never mechanically apply server.servlet.session.timeout to WebFlux**: that is a servlet stack property.

### 10.4. Logout in Reactive

WebFlux logout must lead to **invalidating authentication/session state** via the corresponding reactive mechanism, clearing browser credentials if applicable, and revoking remember-me/refresh tokens if present in the architecture.

Just like Servlet, default CSRF in Spring Security WebFlux generally requires tokens for state-changing methods. **Never use GET for logout that invalidates sessions**. When testing, verify that old cookies or old session IDs can no longer access protected resources.

## 11. Logout Flow and Credential Revocation

Logout is a security operation, not merely flipping a UI button from "Logout" to "Login".

### 11.1. Controlled Logout Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Spring Security
    participant R as Session/Token store
    U->>B: Choose log out
    B->>S: POST /logout + cookie + valid CSRF token
    S->>R: Invalidate session / revoke credential if applicable
    R-->>S: Processed per repository
    S-->>B: Set-Cookie clearing cookie, response/logout redirect
    B->>B: Clear client state owned by application
    B-->>U: Show logged-out state
~~~

Actions to consider:

1. **Invalidate the server-side session**, not just delete client cookies.
2. **Delete cookies** with the exact name/Path/Domain and required attributes.
3. **Revoke refresh tokens, remember-me tokens**, or other sessions per active logout policy.
4. **Clear access tokens/sensitive data** held by the frontend in memory, localStorage, or sessionStorage if they belong to the logged-out session.
5. **Clear or isolate sensitive data** in IndexedDB/Cache Storage/service workers per design.
6. Decide whether logout applies to the **current tab, all tabs, current device, or all devices**; this is a business choice, not automatic browser behavior.
7. Consider **Cache-Control: no-store** for responses with private data and protecting pages when users press Back after logout.

### 11.2. Clearing Client-Side Data Does Not Revoke Server Tokens

~~~javascript
localStorage.removeItem("accessToken");
sessionStorage.removeItem("draftPrivateData");
~~~

These commands only clear data in the current storage scope. They **do not guarantee** the token was revoked at the issuer/API or that copies in other tabs, devices, storage, or clients were removed.

If an access token is a self-contained JWT and the API checks only signature and exp, the server can keep accepting it until expiration unless there is a **revocation/denylist**, key rotation, bound session, or equivalent mechanism.

### 11.3. Back Button, Browser Cache, and Offline Data

After logout, a user pressing Back may see a previous page due to browser cache or stale tab state. That **does not prove the session is still valid**. Send a fresh API request to a protected resource: if the server properly revoked the session, the API must not return fresh data.

For highly sensitive data, implement appropriate cache policies, client state resets, and post-logout masking screens. Consider HTTP cache, bfcache, service workers, and storage across your architecture; do not expect a single header to erase all previously rendered content.

### 11.4. Logging Out Across Multiple Tabs

If a user opens tabs A and B on the same origin, after logging out in tab A, tab B may still show stale UI in memory. Emit a UI sync signal, such as **BroadcastChannel** or an application notification mechanism:

~~~javascript
// Simple example for same-origin tabs.
const channel = new BroadcastChannel("auth-state");

function publishLoggedOut() {
  channel.postMessage({ type: "LOGGED_OUT" });
}

channel.addEventListener("message", (event) => {
  if (event.data?.type === "LOGGED_OUT") {
    // Clear sensitive state in current tab, redirect to login.
    clearSensitiveUiState();
  }
});
~~~

**clearSensitiveUiState()** is an application function, not built into the browser. BroadcastChannel is a **UI synchronization mechanism**, not a session revocation mechanism. You still must invalidate credentials on the server and handle cases where a tab is frozen, misses events, or is offline.

## 12. Testing with DevTools and HTTP Clients

To pinpoint why a user stays logged in or suddenly loses a session, inspect **each layer** rather than looking only at the UI.

### 12.1. Checking Whether Cookies Were Stored

In **DevTools → Application/Storage → Cookies**:

- Check which host the cookie is stored under.
- Check **Domain, Path, Secure, HttpOnly, SameSite, Expires/Max-Age**.
- Check whether the cookie was rejected by the browser, blocked by third-party cookie policy, or partitioned.
- Verify the exact cookie name, especially when using **__Host-**.
- Distinguish cookies present in storage from cookies actually sent on a specific request.

Note: DevTools can display HttpOnly cookie contents to someone holding an authorized debug environment, yet that **does not mean normal JavaScript can read HttpOnly cookies**.

### 12.2. Inspecting Network Traffic After Login

In **DevTools → Network**, check:

1. Does the login response include **Set-Cookie**? Does the browser warn that Set-Cookie was blocked?
2. Does the next API request include the **Cookie header**?
3. For cross-origin fetch, did the frontend set **credentials: include**?
4. Does the CORS response have a specific **Access-Control-Allow-Origin** and **Access-Control-Allow-Credentials: true** when required?
5. Did the actual request return **401**, **403**, **302** to login, or a CORS error? Never conflate them.
6. If there was an OPTIONS preflight, was OPTIONS blocked before POST? Preflight usually carries no session cookie.
7. If the API still receives the cookie yet reports session expired, check the session repository, TTL, revocation, clocks, and sticky/shared sessions.

### 12.3. Distinguishing 401, 403, and CORS Errors

| Symptom | Possibilities to check | Inspection approach |
| --- | --- | --- |
| Browser holds cookie, yet API request lacks Cookie. | URL mismatches Domain/Path, Secure/SameSite, credentials mode, third-party policy. | Network Cookies/Request Headers, target URL, and site context. |
| Cookie is in request, yet server returns 401. | Session store expired/not found, invalid credential, or different auth chain. | Session repository, max idle, logout/revocation, Spring Security logs. |
| Request has session and CSRF token, yet returns 403. | Insufficient permissions or wrong CSRF token per config. | Inspect authorization, token repository, and logs. |
| OPTIONS returns 401/403, POST never sent. | Preflight handled after auth or rejected by CORS policy. | Check CORS ordering and allowed Origin/method/headers. |
| POST 200, yet frontend reports CORS. | Actual response missing matching CORS headers. | Check POST response and proxy; avoid blind transaction retries. |
| Login succeeds on instance A, next request gets 401 on B. | Session stored locally only or inconsistent repository. | Shared session store, load balancer, TTL, replication. |
| User logs out, yet tab B still shows data. | UI/cache not synced or API has not revoked session. | Make a fresh API call; inspect BroadcastChannel, HTTP cache, and storage. |
| User closes and reopens browser and stays logged in. | Browser session restore or remember-me/refresh token. | Cookie type, remember-me policy, and server auth logs. |
| Token expired, yet frontend still holds token string. | Storage and token validity are independent. | Check exp, refresh, token validation, and revocation. |
| After HTTPS rollout, cookies vanish. | Wrong Secure/Domain/Path/Host prefix or missing proxy forwarded headers. | DevTools Issues/Storage and actual Set-Cookie response. |

### 12.4. Testing the Session Lifecycle

In a test environment:

1. **Log in**, recording cookie name, lifetime, and session ID in secure server logs (avoid printing full secret session IDs).
2. **Send a valid GET request**, confirming the session is restored.
3. **Leave the session inactive** longer than the configured idle timeout, call the API again, and confirm the server rejects the old session.
4. **Log in again** and verify session ID rotation per anti-session-fixation policy.
5. **Log out** via the valid method with a CSRF token when applicable; retry a request with the old session to confirm it is rejected.
6. **Log in on two devices or browsers**; test whether logout applies to the current device or all devices per policy.
7. **Test multiple tabs**, page reloads, browser restart/restore, and offline stored data.
8. If using remember-me or refresh tokens, test **expiration, rotation, reuse, and revocation** per system contract.

Use test accounts and disposable data; never record real session IDs/tokens in test reports or broadly shared logs.

### 12.5. curl Only Inspects HTTP, It Does Not Fully Emulate a Browser

In an authorized test environment:

~~~bash
curl -i "https://app.example.com/account"
~~~

You can use curl's cookie jar to partially emulate saving/sending cookies, yet **curl does not enforce full SameSite, SOP/CORS, third-party cookie policies, page sessions, or UI tabs** like a browser.

Example testing preflight for a cross-origin SPA:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

To verify cookies actually sent by a browser, use **DevTools** rather than relying solely on curl. On PowerShell, use **curl.exe** if needed to avoid PowerShell's curl alias.

## 13. Scenario Exercises

### Scenario A — Cookie Still Exists, Yet User Is Logged Out

The session cookie remains in DevTools with Expires tomorrow; server-side idle timeout is 20 minutes. The user is idle for 30 minutes and GET /account returns 401. Is this definitely a browser bug?

**Answer:** No. The cookie remains, yet the server-side session may have exceeded its idle timeout. Cookie lifetime and session validity are independent. Inspect the session repository, timeout, and auth logs.

### Scenario B — localStorage Persists Across Reloads

An SPA stores an access token in localStorage. After a refresh, the app can still read the token. Does that prove the token is still valid?

**Answer:** No. localStorage preserves the string across reloads, yet the API must verify token expiration, signature, issuer/audience, scopes, and revocation status per the mechanism in use.

### Scenario C — sessionStorage and Multiple Tabs

An application assumes a token in sessionStorage is guaranteed to be deleted when one tab closes, so no server-side revocation is needed. Is this safe?

**Answer:** No. Page sessions can be restored depending on the browser; some new-tab flows can receive an initial copy. More importantly, copies of the token elsewhere may remain valid. Token revocation requires server/issuer mechanisms when policy demands it.

### Scenario D — Does HttpOnly Prevent CSRF?

A session cookie has Secure, HttpOnly, and SameSite=Lax. A developer says "JavaScript cannot read the cookie, so CSRF cannot happen." Is that true?

**Answer:** False. The browser can still send HttpOnly cookies automatically. SameSite reduces risk in many cross-site contexts, yet does not replace CSRF tokens and does not block every same-site request from an untrusted subdomain.

### Scenario E — Different Port Yet Cookie Still Sent

Frontend http://localhost:3000 calls API http://localhost:8080. Can a non-Secure host-only cookie for localhost be sent to another port? Is localStorage shared?

**Answer:** Cookies do not isolate by port, so it can qualify to be sent under other rules, especially if fetch sets matching credentials. However, the two URLs have different origins, so localStorage is not shared between port 3000 and 8080; cross-origin fetch is also subject to CORS.

### Scenario F — Logout Only Deletes the Cookie

An application sends Max-Age=0 for the session cookie and displays "Logged out", yet the session ID remains valid in the session store. Is this secure?

**Answer:** Insufficient. You must invalidate the session on the server. If the session ID was copied beforehand, deleting the browser cookie does not stop reuse of the ID while it remains valid.

### Scenario G — Deleting Cookie with Wrong Path

The cookie was created with Path=/app, yet logout sends Max-Age=0 with Path=/. Can you be sure the old cookie was deleted?

**Answer:** No. Deletion must match the cookie name and scope, especially Path and Domain when set. Check Cookie Storage after the logout response.

### Scenario H — Short Access Token, Long Refresh Token

An access token expires after 15 minutes, yet the refresh token remains valid for several days. Can the user still obtain access without logging in again?

**Answer:** Possibly, if the refresh flow allows issuing new access tokens. Effective login duration depends on refresh token rules, rotation, revocation, absolute policy, and re-authentication requirements.

### Scenario I — Remember-Me After Session Timeout

The HTTP session expires, yet the browser still holds a remember-me cookie and the application automatically re-authenticates. Does that contradict session timeout?

**Answer:** No. Remember-me is a separate persistent authentication mechanism with its own lifetime. If automatic re-login is undesired, change the remember-me policy rather than merely lowering session idle timeout.

### Scenario J — XSS Reads Token

An SPA stores an access token in localStorage and has an XSS vulnerability. Does HttpOnly on the API's session cookie protect the access token in localStorage?

**Answer:** No. HttpOnly applies only to cookies carrying that attribute. Same-origin malicious JavaScript can read localStorage; XSS protection, credential minimization, and proper token lifecycle management are required.

### Scenario K — Same-Site Yet Cross-Origin Session Cookie

Frontend https://app.example.com calls https://api.example.com via fetch. The API has a host-only HttpOnly SameSite=Strict cookie, yet fetch lacks credentials: include. Will the browser necessarily send the API's cookie?

**Answer:** No. The two hosts may be same-site yet cross-origin; fetch's default credentials: same-origin does not automatically send cookies on cross-origin requests. Even with include, the cookie must match Domain/Path/Secure/SameSite and CORS must permit JavaScript to read the response.

### Scenario L — Multi-Instance Sessions

An application runs three instances with sessions kept only in each instance's memory. Users hit random 401s after the load balancer routes requests. Is cookie Expires definitely the cause?

**Answer:** No. It can be caused by session repositories not being shared across instances. Check routing, session store, TTL, and multi-instance policy; a valid cookie does not guarantee the new instance holds the session record.

### Scenario M — Still Seeing Data on Back Button After Logout

A user logged out, presses Back, and sees an old transaction screen. Can you conclude the server still permits access?

**Answer:** Not yet. The browser may be displaying stale state or a cached page. Call a protected API endpoint using the old credential to confirm the session was revoked, while configuring HTTP cache and UI state properly.

### Scenario N — Session Always Alive Because of Polling

An app polls an API every minute, and the server treats every request as activity and extends idle timeout. The user does not interact for hours yet the session never expires. Does this conflict with user-activity idle timeout goals?

**Answer:** Potentially yes. Define which request types count as activity, consider an absolute lifetime or separate user-activity tracking, and avoid letting background polling keep sessions alive indefinitely.

### Scenario O — Refresh Token in HttpOnly Cookie

An application stores a refresh token in an HttpOnly cookie and skips CSRF checks on /token/refresh because JavaScript cannot read the cookie. Is that safe?

**Answer:** Cannot conclude it is safe. The cookie can still be sent automatically by the browser, and the refresh endpoint issues fresh credentials. Evaluate CSRF, cookie SameSite, Origin, token rotation, cookie scope, response controls, and refresh/access token issuance policy.

### Scenario P — Server Revoked Session Yet Browser Keeps Cookie

After logout, the browser still holds the session cookie, yet the server properly invalidated the session ID. Can a new request with the old cookie access private resources?

**Answer:** No, provided the server checks the session repository properly and has no other auto-reauthentication mechanism like remember-me. An unremoved cookie is a state-hygiene and UX issue, whereas server-side invalidation is the primary authentication boundary in the session model.

## 14. Takeaways

- **Credential stored**, **credential sent**, and **credential accepted by the server** are three distinct states; never infer one from another.
- **Cookies are selectively sent by the browser** based on Domain/host, Path, Secure, SameSite, expiration, and credentials mode. **HttpOnly** stops JavaScript from reading cookies directly; it does not stop the browser from sending cookies or prevent CSRF by itself.
- **localStorage, sessionStorage, IndexedDB, and JavaScript memory do not automatically turn values into Cookie/Authorization headers**. Same-origin scripts with execution privileges can generally access those stores; XSS is a major risk.
- **Session cookies without Expires/Max-Age** can still survive browser restore; **persistent cookies** have client expiration dates yet do not guarantee the server session remains valid.
- **Idle timeout** expires on inactivity; **absolute lifetime** caps total duration; **refresh tokens/remember-me** can sustain authentication after an HTTP session or access token ends.
- **Complete logout** must handle server-side invalidation/revocation, deleting cookies with matching Path/Domain, clearing client state/caches, and defining multi-tab/multi-device policy.
- **CORS** governs JavaScript's ability to read cross-origin responses; **CSRF tokens, authentication, and authorization** still protect cookie/session actions. CORS does not grant permissions and does not automatically send cookies.
- In **Spring Security Servlet**, configure cookies/timeouts via servlet session and the security filter chain; in **WebFlux**, use **WebSession**, cookie resolvers, and the matching security web filter chain.
- When diagnosing, always inspect **Set-Cookie responses, Cookie requests, storage, session repository, token lifetimes/revocation, and security logs** rather than observing UI state alone.
