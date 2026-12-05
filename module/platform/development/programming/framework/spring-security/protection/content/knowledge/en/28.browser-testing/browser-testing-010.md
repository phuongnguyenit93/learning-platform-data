# Testing Logout, Back, Refresh, and Session Expiration

A user clicks **Sign out**, the app redirects to a confirmation page, yet after clicking **Back**, a screen that previously displayed private data can reappear. Does that mean the login session is still active? **Not necessarily.** The browser can restore the old document from history or the **back-forward cache (bfcache)** without sending any request to the server. Conversely, if **Refresh** on a protected document still returns data after logout, that signals a serious issue in sessions, cookies, remember-me, caching, or security chain configuration.

This lesson teaches how to test **logout, Back, Refresh, and expired sessions** by separating four layers of evidence: **server session state**, **HTTP requests/responses**, **browser navigation/cache behavior**, and **actual access outcomes**. The goal is to prove **new requests can no longer read data or mutate state after logout/expiry**, while identifying and addressing the separate risk of stale UI snapshots restored from history.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module—covering HTTP and browser defenses in Spring Security with CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and sessions across Servlet and Reactive, where learners configure, test, and diagnose real deployment conflicts. The main lab uses **Spring Boot 3.x, Spring Security Servlet 6.x, Java 17+, Thymeleaf, MockMvc, and Playwright**; later sections map to **Spring WebFlux**.

**After this lesson, you will be able to:**

1. Distinguish **logout**, **browser Back**, **Refresh**, **idle session timeout**, and **explicit session invalidation**.
2. Verify `POST /logout` with CSRF tokens, `LogoutFilter`, logout handlers, and logout success responses.
3. Prove a session lost access on **new requests** instead of relying on a "Signed out" banner.
4. Distinguish HTTP cache, bfcache, service worker caches, and in-memory SPA state.
5. Test Back and Refresh after logout with appropriate **PASS**, **FAIL**, and **INCONCLUSIVE** verdicts.
6. Test session expiration via **real idle timeout** and compare it with **simulated invalidation** in a lab.
7. Handle multiple tabs, stale CSRF tokens, remember-me, SSO, JWTs, session cookies, and proxies/caches.
8. Write MockMvc/Playwright tests and gather reproducible Response–Console–Behavior evidence without leaking tokens.

## 1. Four actions, four distinct security questions

| Action | What happens in the browser | Security question to verify |
| --- | --- | --- |
| **Logout** | Sends an end-session request, typically POST followed by redirect | Did the server invalidate the session/security context and related credentials? |
| **Back** | Moves to an earlier history entry; may restore an in-memory document | Does old content flash/expose? Is a **new request** still authenticated? |
| **Refresh** | Reloads the current URL; normally sends a navigation request | Does the server deny access to the protected resource once the session is gone? |
| **Session expiration** | Session idles past TTL or is invalidated server-side | Is the next request treated as unauthenticated and forced to sign in again? |

**Core insight:** Logout is a **server-side event**; Back is a **browser/history mechanism**; Refresh is a **new navigation/request**; session expiry is a **server-side timing or lifecycle rule**. Never collapse all four into one assertion that "the protected page isn't visible."

### Example of a false conclusion

> "Back displayed the account page, so logout is broken."

That page may be a stale snapshot with zero new requests. If a subsequent `fetch('/api/private')` after Back returns `401`, and Refreshing `/secure` redirects to login, **the server session has lost access** even though history rendered an old snapshot. Still, in apps holding sensitive data, **stale snapshot visibility** remains a separate presentation/privacy issue on shared devices.

### Example of another false conclusion

> "The logout page redirected to `/logged-out`, so the session was deleted."

A custom controller can simply return a redirect **without invoking `SecurityContextLogoutHandler`**. The confirmation page renders while protected APIs still return `200`. You must prove **new requests are rejected**, not merely inspect the redirect.

## 2. Security contract to verify

For a web app using server-side session authentication, the expected model is:

```mermaid
flowchart TD
  A["Unauthenticated"] -->|Valid POST /login| B["Authenticated session"]
  B -->|GET /secure| C["HTTP 200 + protected content"]
  C -->|POST /logout + CSRF| D["Invalidate session + clear context"]
  D -->|GET /api/private| E["HTTP 401, no data"]
  D -->|GET /secure| F["Redirect /login or 401"]
  D -->|Back| G["May show old snapshot"]
  G -->|New request / Refresh| E
  B -->|Idle beyond timeout| H["Session expires"]
  H -->|New request| E
```

**Minimum PASS criteria:**

- **Before logout:** valid login succeeds; `/secure` returns `200` and `/api/private` returns **dummy** lab user data.
- **After logout:** submit a valid **POST** `/logout` carrying the session's CSRF token; server cleans up; a new request to `/api/private` returns `401` with **no data**, and GET `/secure` requires logging in again.
- **After Back:** even if the browser restores old UI, calling protected APIs fails; refreshing a protected URL undergoes fresh authentication checks.
- **After session expiry:** protected APIs and documents reject requests without silently re-authenticating unless an intentional reauthentication mechanism exists.
- **Positive control:** signing back in restores protected endpoints; tests must never pass merely because every route fails.

**Note:** `401` vs. `302` depends on **endpoint type** and authentication entry point. For HTML form login, Spring Security normally redirects to `/login`; for APIs, apps commonly configure `401`. Never expect "every protected endpoint returns 401" when the security chain uses form-login redirects.

## 3. Browser – server – session store boundaries

```mermaid
sequenceDiagram
  participant B as Browser
  participant F as Spring Security Filters
  participant S as HttpSession / Session Store
  participant C as Protected Controller
  B->>F: GET /secure + Session Cookie
  F->>S: Look up session and SecurityContext
  S-->>F: Valid Authentication
  F->>C: Permitted
  C-->>B: 200 + Cache-Control: no-store
  B->>F: POST /logout + CSRF
  F->>S: Invalidate session, clear context
  F-->>B: 302 -> /logged-out + cookie cleanup (if configured)
  Note over B: Back may restore old page without asking server
  B->>F: GET /api/private on new request
  F->>S: Old session no longer valid
  F-->>B: 401, no private data returned
```

In the lab, **`JSESSIONID` is a session identifier**, not access permission itself. The browser may keep or re-send an old cookie ID; once the server invalidated that session, the cookie **cannot revive access**. Conversely, deleting the cookie solely on the client while leaving the server session alive allows another holder of that credential to continue accessing resources—depending on threat model, server-side invalidation is essential.

### What cannot be concluded from one signal alone

| Evidence | What it proves | What it does NOT prove alone |
| --- | --- | --- |
| Redirect response to `/logged-out` | Logout handler/success navigation ran or custom route redirected | Session was fully invalidated |
| `Set-Cookie` deleting `JSESSIONID` | Server asked browser to remove cookie per attributes | Every session store/other token was revoked |
| Back displays old content | Browser kept a snapshot/page state | API is still authenticated |
| GET `/api/private` returns `401` | That specific request lacked API access | Browser isn't holding an old visual snapshot |
| Refresh `/secure` redirects to `/login` | New navigation required re-authentication | No stale data remains in memory/cached DOM |
| Clean `Console` | No obvious browser policy warning | Whether the session is active or expired |

Always inspect **Responses + backend behavior + browser behavior** rather than just the address bar URL.

## 4. `HttpSession` and `SecurityContext` in Spring Security Servlet

In a standard **stateful form-login** setup:

- Upon successful authentication, Spring Security stores the `SecurityContext` containing `Authentication` in the configured `SecurityContextRepository` backed by `HttpSession`.
- The Servlet container holds the session object; the browser sends `JSESSIONID` via `Cookie` so the server resolves the matching session.
- On each subsequent request, Spring Security checks the security context and authorization rules along the filter chain.
- On a proper logout, configured handlers clear the authentication/security context from storage and invalidate `HttpSession`.
- When a session expires from idleness, the session store no longer holds that authentication state; new requests are treated as unauthenticated (unless **another authentication mechanism** re-establishes access).

**Do not confuse:** an `HttpSession` can exist before authentication (for example, to store a CSRF token or saved request). "Has a session cookie" **does not mean** the user is logged in. Conversely, stateless bearer-token APIs may authenticate **without relying on `HttpSession`**.

### Session fixation and session ID rotation

Spring Security applies session fixation protection during login, which can rotate the session ID and update the cookie. Never write tests asserting a literal session ID remains unchanged across login. Verify **authorization** and authentication lifecycle without recording raw `JSESSIONID` values in reports.

### Session expiration is a server-side decision

The browser may still hold a session cookie after expiry while the server-side session is gone. If an API still returns data past timeout without keep-alive requests or reauthentication, inspect the session store, independent tokens, load balancers, remember-me, effective timeout, and test setup.

## 5. `LogoutFilter` and Spring Security defaults

When Spring Security Servlet enables standard logout:

1. With **CSRF enabled**, `GET /logout` normally renders a **logout confirmation page**—it does not log out immediately.
2. `POST /logout` carrying a valid CSRF token is the default logout trigger.
3. `LogoutHandler` beans clear authentication/security context, invalidate `HttpSession`, and clean up integrated features (such as CSRF tokens or remember-me if configured).
4. `LogoutSuccessHandler` picks the final response—typically redirecting to login with a logout parameter or a custom URL.

Exact handlers vary by version and configuration. **Never write a custom `@PostMapping("/logout")` that merely returns a redirect** without invoking logout handlers; `LogoutFilter` normally runs before authorization so no custom logout controller is needed.

### Why must logout use POST?

Logout mutates authentication state. Allowing **GET** logout via an external image, link, or iframe exposes users to forced logouts (*logout CSRF*). With Spring Security and CSRF enabled, **`POST /logout` with a CSRF token** is the right default for stateful form login.

```html
<form method="post" action="/logout">
  <input type="hidden"
         name="_csrf"
         value="SERVER_PROVIDED_TOKEN">
  <button type="submit">Sign out</button>
</form>
```

The snippet above is illustrative. In real apps, the field name and token must be supplied by `CsrfTokenRequestHandler` / the template engine for **that exact session**—never hard-code tokens. A POST missing a valid token must be rejected **without invalidating the existing session**, unless app-specific logic dictates otherwise.

## 6. Why can Back display an old page after logout?

Browser history preserves multiple forms of state:

| Mechanism | What is retained | When user presses Back |
| --- | --- | --- |
| **HTTP cache** | Response resources/bodies per cache headers | Browser may reuse response or revalidate |
| **bfcache** | Live frozen document including DOM/JS state | Can **restore directly** with zero new GETs |
| **Session history** | URL, scroll/form state, navigation entries | Returns to URL; may or may not trigger a new navigation |
| **SPA memory/state** | Data inside client stores/DOM | Client-side Back navigation may still render cached state |
| **Service worker cache** | Responses cached by a service worker | Can serve cached HTML/JSON separately from HTTP cache |

Consequently, after logout there are two distinct questions:

- **Authorization:** will a new HTTP request to the protected backend still receive data?
- **Presentation/privacy:** can the browser temporarily show a stale snapshot containing sensitive data from history/DOM/cache?

Answering "no" for Authorization **does not automatically answer** Presentation. In banking, healthcare, or shared-kiosk apps, exposing an old snapshot can still be a privacy defect requiring dedicated mitigation even when server logout works perfectly.

### `Cache-Control: no-store` does not always prevent bfcache

`no-store` is an **HTTP cache** directive and must not be assumed to guarantee browsers never store a page in **bfcache**. Following changes in Chromium/Chrome, pages carrying `Cache-Control: no-store` can still qualify for bfcache when deemed safe under browser heuristics, subject to specific protections. Behavior varies across browsers and versions.

**Testing consequence:** never write brittle assertions claiming **Back can never show old DOM** solely because `no-store` is set. Instead, verify separately that **new requests are unauthenticated** and evaluate **whether history snapshots remain unacceptably visible**.

## 7. `Cache-Control`, bfcache, and the `pageshow` event

For sensitive content, emit appropriate cache headers:

```http
Cache-Control: no-store
```

Spring Security Servlet emits **default cache-control headers** when apps do not override them. However, controllers, reverse proxies, or CDNs can alter headers; **always inspect the final Response Headers received by the browser**. Never assume every protected response stays `no-store` merely because Spring Security is on the classpath.

To detect bfcache in the browser:

```javascript
window.addEventListener("pageshow", event => {
  if (event.persisted) {
    console.log("Document was just restored from bfcache");
  }
});
```

`event.persisted === true` confirms a **bfcache restore** in supporting browsers. Yet `false` **does not prove a new request hit the network**—verify in Network. Any snippet like this must live in a **CSP-permitted script** (same-origin external or matching nonce/hash), never injected inline by enabling `'unsafe-inline'`.

### `pageshow` can revalidate auth, though it is not airtight

An app can **revalidate** against an API when restored from bfcache:

```javascript
window.addEventListener("pageshow", async event => {
  if (!event.persisted) return;

  try {
    const response = await fetch("/api/private", {
      cache: "no-store",
      credentials: "same-origin"
    });
    if (response.status === 401) {
      location.replace("/login");
    }
  } catch {
    // Network offline: mark auth status unknown instead of
    // continuing sensitive flows as authenticated.
    document.documentElement.dataset.authStatus = "unknown";
  }
});
```

**Limitation:** stale DOM can appear **before the listener executes**, or the check can stall offline. It reduces stale UI exposure rather than **guaranteeing zero visual flash** of sensitive data. For high-sensitivity apps, pair this with minimizing sensitive DOM retention, clearing state on logout, and strict storage/privacy controls.

## 8. Refresh after logout: the decisive authorization test

**Refreshing** a protected URL normally makes the browser send a new navigation request to that URL. In a stateful form-login app:

```text
Before logout:
  GET /secure                  -> 200 + test content
  GET /api/private             -> 200 + dummy JSON

POST /logout + valid CSRF      -> 302 Location: /logged-out

After logout:
  GET /api/private             -> 401 Unauthorized
  GET /secure                  -> 302 Location: /login
  GET /login                   -> 200 login page
```

This is the **lab's example contract**, not a universal default (`401` on APIs requires configuring an API entry point). Real backends might return `403` when authenticated without sufficient roles, or redirect under form login. Tests must know the **security chain, authentication entry point, and roles** before asserting exact statuses.

### Test the actual protected URL, not just refreshing the logout page

Refreshing `/logged-out` merely reloads a **public page**—it **never tests access to `/secure`**. Navigate to `/secure` or press Refresh after Back returned to `/secure`'s history entry, and call `/api/private` via a real browser request to avoid false conclusions from cached HTML.

### When a FAIL occurs

If a **new** GET to `/api/private` after logout still returns `200` with user data despite no new login credentials, inspect logout configuration, session store, remember-me, proxy auth, header propagation, and caching. Never "patch" it merely with a frontend redirect to login while the API stays accessible.

## 9. Session expiration: idle timeout vs. explicit logout

**Idle timeout** expires a server-side session after a period **without session-renewing activity**. Logout **actively** invalidates the session, whereas idle timeout is enforced by the container or session store.

Example lab setting:

```properties
# 1 minute for manual testing; production values should be tuned
# to threat model, UX, and application profile.
server.servlet.session.timeout=1m
```

**Never assume millisecond precision.** Servlet containers, session stores, Spring Session, and distributed caches can quantize cleanup intervals, update last-access timestamps differently, or reap sessions asynchronously. Record the **actual effective timeout** observed, not only the properties value.

### What counts as activity?

Depending on session container/framework, requests carrying a session ID and touching the session refresh its last-accessed timestamp. Consequently, any of these can **unintentionally keep a session alive**:

- An SPA polling `/api/private`, `/api/me`, analytics, or refresh endpoints periodically;
- Browser test helpers polling an API inside `waitForResponse`;
- Auto-refreshing dashboards or session-bound WebSocket heartbeats;
- A second open tab in the same browser context sending requests;
- Periodic frontend asset/config fetches that touch the session;
- Load balancer or session middleware updating timestamps unexpectedly.

**An idle timeout test must never poll protected APIs during the wait window** and then claim timeout failed while those polls kept renewing the session.

### Timestamps to record

```text
t0: sign in, GET /secure -> 200
t1: stop all requests capable of touching the session
t2: elapsed > effective idle timeout + reasonable buffer
t3: send new GET /api/private -> 401
t4: new GET /secure -> login redirect
```

Seeing the session cookie still present at `t3` is not a FAIL. Browser cookies can outlive server sessions. What matters is that **the server rejects authentication using the expired session**.

## 10. Two timeout tests: real idle wait vs. simulated invalidation

Distinguish two test approaches:

| Test | How state is triggered | What it proves | What it does NOT prove |
| --- | --- | --- | --- |
| **Real idle timeout** | Send zero requests past effective TTL | Session expires per store/container config and blocks access | Does not verify all logout handlers |
| **Simulated session invalidation** | Lab-only POST calling `HttpSession.invalidate()` | App rejects invalidated sessions immediately on next request | Does not verify idle timeout duration is configured right |

Simulated invalidation keeps CI fast and deterministic. **Yet it never replaces real idle testing** in a staging/lab instance: an app can handle `invalidate()` cleanly while keeping idle timeout misconfigured or defeated by background polling.

### Avoid dangerous shortcuts in idle-timeout tests

Never shrink production session timeouts to 5 seconds for CI, never invalidate real users' sessions, and never hit sensitive production endpoints to test expiry. Use a **lab profile**, dummy store, or isolated staging instance; protect any expiry-simulation endpoint with CSRF and authorization, and never expose it publicly.

## 11. `invalidSessionUrl`, API `401`, and confusing expired with anonymous

Spring Security Servlet offers:

```java
http.sessionManagement(session -> session
    .invalidSessionUrl("/session-invalid"));
```

This redirects when session management **detects an invalid session ID** (such as after expiry in matching configs). However, `invalidSessionUrl` is **not a timer expiring sessions**, nor does every anonymous request hit it.

**Common pitfall:** if the browser retains an old `JSESSIONID` after logout and sends it on the next request, the app can treat it as an "invalid session" and redirect to a timeout notice even though the user **just signed out intentionally**. When using invalid-session handling, test cookie cleanup and distinguish logout from expiry UX cleanly.

### HTML redirects vs. JSON APIs

HTML pages may want `/login?reason=expired`; APIs need **`401` + a stable error code** so clients can trigger login UI. Redirecting API calls to an HTML login page causes `fetch` to receive `200 text/html` and fail with JSON parse errors rather than clear auth signals.

Example API contract:

```http
HTTP/1.1 401 Unauthorized
Cache-Control: no-store
Content-Type: application/json

{"code":"UNAUTHENTICATED"}
```

This payload is **custom**: Spring Security does not emit that JSON body automatically everywhere. In our lab below, the API entry point returns `401` (without needing a JSON body). Production APIs can configure a custom `AuthenticationEntryPoint` for consistent JSON errors.

### Distinguishing invalid sessions from missing sessions

A request **without a cookie** may be anonymous; a request carrying an **expired session ID** has an invalid ID; a request with a session lacking authentication is also unauthenticated. Responses may look alike while **taking different paths**. Collect actual request cookie **presence** (never values), safe server session diagnostics, and authentication outcomes.

## 12. Remember-me, OAuth2, SSO, and JWT complicate logout measurement

Not every application relies solely on `HttpSession`:

| Architecture | What session logout does | What else to verify |
| --- | --- | --- |
| **Form login + `HttpSession`** | Invalidates session, clears `SecurityContext` | Protected APIs/HTML deny access after logout |
| **Remember-me cookie** | Spring Security runs configured logout handlers | Whether the remember-me cookie silently re-authenticates next request |
| **OAuth2 Login / OIDC** | Ends local application session | Whether IdP session remains active for silent SSO re-login; RP-initiated logout if needed |
| **SAML2 SSO** | Clears local session | Single logout with IdP/other SPs if supported/configured |
| **Stateless JWT bearer** | Deleting browser copy never revokes issued JWTs | Whether JWT stays valid until `exp` or uses revocation/short TTL/binding |
| **Opaque access token** | Clearing client token is local-only | Token introspection/revocation at authorization and resource servers |
| **Refresh token** | Ending UI session isn't enough | Whether refresh token can still mint fresh access tokens |

If a protected GET API still returns `200` after logout, it **may not be broken session invalidation**—the browser/client may hold **another active credential** (remember-me, SSO, bearer token, or upstream proxy SSO). Document every authentication mechanism in scope rather than looking solely at `JSESSIONID`.

### Logging out of the app does not always log out of the IdP

A user returns to `/login`, clicks "Sign in with IdP," and enters immediately because **the IdP's SSO session is still active**. That alone does not prove local logout failed. Define whether the product contract requires **local logout** or **single logout**, and test to that exact contract.

### Bearer tokens vs. cookie sessions

For a JWT resource server validating tokens purely by signature and `exp`, `HttpSession.invalidate()` **does not revoke issued JWTs**. If a client keeps sending `Authorization: Bearer ...`, the resource server still accepts it. This lab uses **stateful form login** so session/logout findings stay unambiguous; never apply these `HttpSession` assertions verbatim to stateless JWTs.

## 13. Cookie cleanup: a delete instruction does not prove access was revoked

In the lab, you can configure:

```java
.logout(logout -> logout
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("JSESSIONID")
    .logoutSuccessUrl("/logged-out"))
```

`deleteCookies("JSESSIONID")` instructs the server to emit an expired cookie so the browser deletes the session credential. Deletion depends on **`Path`, `Domain`, `Secure`, reverse proxies, and the Servlet container** matching the original cookie. Never assume cookie deletion succeeds uniformly across topologies.

### Three facts to keep separate

1. Was the server-side **session state** invalidated?
2. Did the browser's **cookie jar** delete the matching-scope cookie?
3. Are **new requests** still authenticated by session, remember-me, tokens, or SSO?

A `Set-Cookie` deletion header proves neither (1) nor (3). Conversely, an un-deleted cookie can coexist with a cleanly invalidated server session. **Whether a new request can read protected data** is the decisive authorization evidence.

### `Clear-Site-Data` is not a universal default

Some apps consider:

```http
Clear-Site-Data: "cache", "storage"
```

or adding `"cookies"` after impact review. That directive has browser-specific scoping and support, can wipe data across multiple apps sharing an origin/domain, and **never replaces server-side logout**. Before adopting it, assess HTTPS requirements, multi-subdomain impact, and offline/privacy behavior. The baseline lab omits `Clear-Site-Data` to avoid browser-specific side effects.

## 14. Multiple tabs: a visible tab does not mean an active session

A user opens two same-origin tabs:

```text
Tab A: /secure
Tab B: /secure
Tab A: POST /logout -> /logged-out
Tab B: still shows old DOM and stale data on screen
Tab B: new GET /api/private -> 401
Tab B: Refresh /secure -> /login
```

This is **completely valid server authorization**. Browsers do not automatically wipe Tab B's DOM when Tab A invalidates the server session. SPAs and dashboards needing stale-screen protection require explicit **UI state synchronization**.

### `BroadcastChannel` sends UI hints, not authentication proofs

Example in a **CSP-permitted script** on the logged-out page broadcasting a hint:

```javascript
const channel = new BroadcastChannel("lab-auth-events");
channel.postMessage({ type: "LOCAL_LOGOUT_NOTICE" });
channel.close();
```

On the protected tab:

```javascript
const channel = new BroadcastChannel("lab-auth-events");
channel.addEventListener("message", async event => {
  if (event.data?.type !== "LOCAL_LOGOUT_NOTICE") return;
  // Immediately clear sensitive data held in client UI.
  document.querySelector("#private-panel")?.replaceChildren();
  location.replace("/logged-out");
});
```

**Warning:** same-origin messages are **UI sync hints**, never proof of server-side logout. Any same-origin script can send fake messages, or redirect the UI without ending the session. Regardless of `BroadcastChannel`, every API must **enforce authentication/authorization server-side**, and the app must remain safe when channels are unsupported or blocked.

### Timing nuances with in-flight requests

Tab B may have dispatched a valid POST **before Tab A logged out**. Due to concurrent execution, that request may finish after Tab A's logout redirect appears. Session invalidation does not automatically abort transactions already past authorization checks. Sensitive operations require explicit policies for **in-flight work, idempotency, transaction boundaries, and token revocation** rather than assuming logout cancels running work instantly.

## 15. SPAs, service workers, and in-memory/storage data

In a Single Page Application, **Back** often changes only the client-side route without any HTML document GET. After logout, client stores (Redux/Pinia/React context), `sessionStorage`, `localStorage`, or service worker caches may still retain old data.

**Division of responsibilities:**

- **Server:** reject any unauthenticated protected requests; clear sessions and credentials per policy.
- **Frontend:** clear private UI state on logout, never render unverified persistent caches, and revalidate when tabs regain focus or restore.
- **Browser:** controls history, bfcache, HTTP cache, and cookie policies; apps cannot assume identical behavior across browsers.

If an app keeps access tokens in `localStorage`, deleting them on logout does not revoke them server-side, and web storage introduces XSS exposure risks. **Never recommend moving session cookies into `localStorage` just to work around Back.**

### Service workers are a layer to inspect

A service worker configured cache-first for `/secure` can serve stale HTML or JSON even after the backend invalidated the session. Protected routes need explicit caching/partitioning policies—avoid cache-first on private data or shared caches across identities. Inspect:

```text
DevTools → Application/Storage → Service Workers / Cache Storage
Network → Size / Service Worker / from cache
```

Never unregister a production service worker serving live users just to turn tests green; use dedicated test contexts/staging. **Measure server APIs with `no-store` and auth checks separately from HTML snapshots.**

## 16. Lab design: one form-login session, two protected endpoints, and an expiry simulator

To avoid touching real user data, build a **standalone Spring Boot lab app**:

| Component | URL | Usage |
| --- | --- | --- |
| Default login page | `GET /login` | Spring Security generated login form |
| Login handler | `POST /login` | Spring Security authentication, CSRF enabled |
| Protected page | `GET /secure` | Authenticated → HTML `200`; anonymous → redirect `/login` |
| Protected API | `GET /api/private` | Authenticated → JSON `200`; anonymous → **`401`** (lab customization) |
| Logout form | Inside `/secure` | `POST /logout` carrying CSRF token |
| Logout success | `GET /logged-out` | Public post-logout landing page |
| Expiry simulator | `POST /lab/expire-session` | **`lab` profile only**: invalidates session; not a real idle timeout |

**Security baseline:** in the same browser context, GET `/secure` and `/api/private` must succeed before logout; after logout or simulated expiry, **new requests** to both must be rejected. Use dummy values like `user=learner` and `status=authenticated`; never connect to personal data or real databases.

```text
browser-session-lab/
  src/main/java/example/lab/
    SessionSecurityConfiguration.java
    SecureLabController.java
    ExpireSessionLabController.java
  src/main/resources/
    application.properties
    templates/secure.html
    templates/logged-out.html
  src/test/java/example/lab/
    SessionLifecycleMvcTest.java
  browser-tests/
    session-lifecycle.spec.ts
```

**Important:** this directory tree is an **example project for learners to implement independently**. STEP 4 writing scope covers only the assigned Markdown files—do not create these lab files inside the module workspace.

## 17. Dependencies and session lifetime settings for the lab

For Java 17+, Spring Boot 3.x, and Spring Security Servlet 6.x, dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf

# Test scope:
spring-boot-starter-test
spring-security-test
```

Example `application.properties` for the **lab-only app**:

```properties
server.port=8080

# Short idle session timeout for manual testing:
server.servlet.session.timeout=1m

# The "lab" profile is activated by the runtime/test environment.
# NEVER enable a profile with a session-invalidation endpoint in production.
```

Activate the `lab` profile **only in an isolated environment**, such as via launch flags:

```bash
java -jar session-lab.jar --spring.profiles.active=lab
```

This command illustrates running an already-built artifact; it is not an instruction for the STEP 4 worker to run builds or Java. When using external session stores or non-JVM containers, verify the **effective timeout** and last-access refresh rules for that technology—Servlet properties alone may not be the only controlling setting.

### Is the 1-minute boundary exact?

Never assert a request fails at exactly second 60. Containers and session stores vary in sweep granularity and access-time updates. Wait past the timeout with a sensible buffer, **without sending session-refreshing requests while waiting**.

### Never use real user accounts

The configuration below defines a **lab-only** user with a hard-coded password for easy reproduction. Use it strictly on isolated loopback/staging—never copy test users, passwords, or `permitAll` rules into production. Real apps must manage credentials via proper identity providers and secrets managers.

## 18. Spring Security Servlet configuration: form login, CSRF, and logout

Create `SessionSecurityConfiguration.java`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

@Configuration
public class SessionSecurityConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService labUsers(PasswordEncoder passwordEncoder) {
        // Lab-only user and password for controlled local testing.
        UserDetails learner = User.withUsername("learner")
            .password(passwordEncoder.encode("LabDemo#2026"))
            .roles("USER")
            .build();
        return new InMemoryUserDetailsManager(learner);
    }

    @Bean
    SecurityFilterChain browserSessionChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/login", "/logged-out", "/error").permitAll()
                .requestMatchers(
                    "/secure",
                    "/api/private",
                    "/lab/expire-session").authenticated()
                .anyRequest().denyAll())

            // Uses Spring Security's default generated login form.
            .formLogin(form -> form
                .defaultSuccessUrl("/secure", true)
                .permitAll())

            // Keep default CSRF: POST /logout must carry a token.
            // Never call csrf.disable().

            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/logged-out")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .permitAll())

            .exceptionHandling(ex -> ex
                .defaultAuthenticationEntryPointFor(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                    request -> request.getServletPath()
                        .startsWith("/api/")))

            // Disable RequestCache in lab for cleaner observations.
            .requestCache(cache -> cache.disable())
            .build();
    }
}
```

**Explanation of deliberate choices:**

1. `formLogin` uses Spring Security's built-in login page (no `@Controller` needed for `/login`), redirecting to `/secure` upon sign-in.
2. `permitAll()` on login/logout-success pages **does not make protected URLs public**.
3. `logoutUrl("/logout")` uses `LogoutFilter`; with CSRF enabled, a **valid POST** logs out. `GET /logout` displays a confirmation page rather than logging out directly.
4. `invalidateHttpSession(true)` and `clearAuthentication(true)` state cleanup explicitly; they match default logout handler behavior and document the contract clearly.
5. `deleteCookies("JSESSIONID")` sends cookie cleanup headers where applicable; verify exact path/domain and **never treat this as sole proof** the session ended.
6. APIs under `/api/**` use a `401` entry point for unauthenticated calls, while protected HTML uses form login's `/login` redirect.
7. `requestCache.disable()` prevents anonymous visits to `/secure` from storing saved-request state in the lab—this is **not a recommendation to disable `RequestCache` in every production app**.
8. `rememberMe`, OAuth2, SSO, and bearer tokens are omitted so the lab isolates **a single authentication mechanism**.

**Real-world `SecurityFilterChain` note:** if an app defines extra chains for `/api/**`, `/admin/**`, or a higher-priority `/**` matcher, requests may hit another chain. Verify actual chain matching and order rather than reading a single bean in isolation.

## 19. Controller: protected page, JSON API, and post-logout page

Create `SecureLabController.java`:

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ResponseBody;
import jakarta.servlet.http.HttpServletResponse;

@Controller
public class SecureLabController {

    @GetMapping("/secure")
    String secure(Authentication authentication,
                  Model model,
                  HttpServletResponse response) {
        response.setHeader("Cache-Control", "no-store");
        model.addAttribute("userName", authentication.getName());
        return "secure";
    }

    @GetMapping("/api/private")
    @ResponseBody
    ResponseEntity<Map<String, Object>> privateApi(
            Authentication authentication) {

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "authenticated", true,
                "user", authentication.getName(),
                "kind", "LAB_ONLY"));
    }

    @GetMapping("/logged-out")
    String loggedOut(HttpServletResponse response) {
        response.setHeader("Cache-Control", "no-store");
        return "logged-out";
    }
}
```

The protected controller runs only after Spring Security verifies authentication. After logout, requesting `/secure` redirects **before reaching the controller**, and `/api/private` receives `401` from the API authentication entry point.

**In a real server**, never return usernames or sensitive fields solely for session debugging. The lab uses dummy principal `learner`. To prove authorization was revoked, inspect **HTTP status or a dummy marker** rather than storing personal data in responses.

### `no-store` on HTML and APIs

`response.setHeader("Cache-Control", "no-store")` and `CacheControl.noStore()` instruct HTTP caches not to store responses; Spring Security also emits default cache headers unless overridden by controllers or proxies. Always inspect the **final** response reaching the browser, especially behind CDNs or reverse proxies. Cache headers do **not guarantee** clearing bfcache or SPA memory.

## 20. Thymeleaf views: tokenized logout POST, never a GET link

Create `src/main/resources/templates/secure.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>Protected Session Lab</title>
</head>
<body>
  <main id="private-panel">
    <h1 data-testid="secure-screen">Login-Protected Page</h1>
    <p>Hello <strong th:text="${userName}">learner</strong></p>

    <form method="post" action="/logout">
      <input type="hidden"
             th:name="${_csrf.parameterName}"
             th:value="${_csrf.token}">
      <button type="submit" data-testid="logout-button">
        Sign out
      </button>
    </form>

    <!-- ONLY active when the lab profile is enabled. -->
    <form method="post" action="/lab/expire-session">
      <input type="hidden"
             th:name="${_csrf.parameterName}"
             th:value="${_csrf.token}">
      <button type="submit" data-testid="expire-button">
        Simulate session expiry (lab)
      </button>
    </form>
  </main>
</body>
</html>
```

With Spring Security Servlet and Thymeleaf, `_csrf` is exposed per request; `th:name`/`th:value` insert the parameter name and token. In Spring Security 6.x, the token passed to the view is typically masked by `XorCsrfTokenRequestAttributeHandler`—**never hard-code tokens** or treat the masked value as the repository's raw expected token.

**Avoid pairing `th:action` with an explicit hidden `_csrf` field in a way that emits a duplicate second CSRF input** without checking the rendered HTML; this template uses plain `action` and an explicit hidden field for clarity.

Create `src/main/resources/templates/logged-out.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Logged out</title>
</head>
<body>
  <h1 data-testid="logged-out">Signed out of lab session</h1>
  <p>
    This page is only a notice. You must test a new request to prove
    server access has been revoked.
  </p>
  <a href="/login">Sign in again</a>
</body>
</html>
```

In an app enforcing a strict **CSP `script-src`**, any JavaScript added later for UI cleanup or `pageshow` checks must use a permitted external script, nonce, or hash—never inline JS with CSP disabled just to patch Back behavior.

## 21. Session expiry simulator endpoint strictly inside the `lab` profile

Create `ExpireSessionLabController.java`:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.context.annotation.Profile;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("lab")
@RestController
public class ExpireSessionLabController {

    @PostMapping("/lab/expire-session")
    ResponseEntity<Void> invalidateCurrentSession(
            HttpServletRequest request) {

        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

**Why is this route dangerous if deployed by mistake?** Calling it actively destroys the caller's session. Keep `@Profile("lab")` strictly in isolated test environments, guard it with authentication and **CSRF** in `SecurityFilterChain`, never expose it on the public internet, never let other users invoke it, and never use it against real users' sessions.

### Scope of conclusions from this test

`session.invalidate()` simulates **the state where a session no longer exists**. It **does not prove the idle timeout timer works**, nor does it **run every logout handler** (such as remember-me cleanup) that `/logout` runs. Afterward the browser may still hold the old cookie ID, yet a new request must no longer authenticate with the invalidated session.

### HTML forms and HTTP 204

`POST /lab/expire-session` returns `204 No Content`. When a form navigation receives `204`, the browser **stays on the current page** without loading a new document. That makes a great observation: **the UI remains visible** even though the server invalidated the session. Tests must send a **new GET to `/api/private`** and Refresh `/secure`, never claiming expiry simulation failed merely because the UI stayed on screen.

## 22. Manual test A: successful login and baseline setup

1. Open a fresh browser profile/context and visit `http://localhost:8080/login`.
2. Sign in with **lab user** `learner` and the lab password from `SessionSecurityConfiguration`.
3. Verify the redirect to `http://localhost:8080/secure` showing `data-testid="secure-screen"`.
4. In the same browser context, call `GET /api/private`; expect `200` and JSON with `"authenticated": true`.
5. In DevTools → Network, inspect Document `/secure` and `/api/private`, verifying `Cache-Control` includes `no-store`.
6. In DevTools → Application/Storage, confirm a session cookie exists; on an authenticated GET, verify **whether `Cookie` is sent** without copying its value.

| Evidence | Expected |
| --- | --- |
| Login response | `302` to `/secure`, without recording literal cookies/tokens |
| `/secure` response | `200` protected HTML |
| `/api/private` response | `200` dummy authenticated JSON |
| Console | No related browser policy errors; none required |
| Behavior | User sees protected page and API returns lab data |

**If the baseline fails, do not test logout yet.** An app returning `403` everywhere will make post-logout "access denied" checks pass falsely. Fix `SecurityFilterChain`, login parameters, password encoder, session cookie, and context path first.

### Never establish a baseline in a cookie-blocking browser state

If the browser blocks cookies globally or runs inside a cross-site iframe, form login may fail to keep a session. The baseline lab uses top-level same-origin navigation to isolate logout cleanly; expand to SameSite/third-party cookie scenarios only after the baseline passes.

## 23. Manual test B: logout via POST and verifying access loss

From `/secure`, click **Sign out**:

1. In Network, locate the **actual `POST /logout`**, distinguishing it from any `GET /logout` confirmation.
2. Confirm the form sent the hidden `_csrf` parameter per the template without **recording the token value**.
3. Inspect the logout response, typically `302` to `/logged-out`; if cookie cleanup headers appear, note `Path`/`Domain` attributes (never values).
4. Visit `/logged-out` and confirm `data-testid="logged-out"`.
5. In the **same browser context**, send a new `GET /api/private` → **`401`**.
6. Enter `/secure` in the address bar → redirects to `/login`.
7. Sign in again with the lab user → `/secure` and `/api/private` work once more.

**Separate the two criteria:**

| Criterion | Evidence |
| --- | --- |
| Valid logout request processed | `POST /logout` + CSRF, logout success response |
| **Session authentication no longer accepted** | New GET `/api/private` → `401`; new GET `/secure` → login redirect |

A visible "Signed out successfully" toast satisfies only UI expectations—it **never replaces** server authorization verification. If logout returns `302` yet the API still returns `200`, inspect remember-me, SSO, tokens, or a custom logout handler that skipped clearing context.

### Deliberately testing logout without CSRF

In the permitted lab, submit `POST /logout` **without a token** from a separate test form or MockMvc. With CSRF enabled, the request must be rejected and the active session **must stay logged in**, so a subsequent GET `/api/private` in that context still returns `200`. This control catches configs that accidentally exempted logout from CSRF.

## 24. Manual test C: Back after logout

After logging into `/secure` and logging out to `/logged-out`, press **Back**:

| Observation | Valid conclusion |
| --- | --- |
| Browser shows `/login` after requesting `/secure` and getting redirected | New request checked auth; matches expectation |
| Browser shows `/secure` snapshot with no new GET | Likely bfcache/history; does not prove session is still valid |
| Old snapshot appears, yet new `GET /api/private` returns `401` | Server-side logout works, though stale UI/privacy needs separate review |
| Old snapshot appears, and new API returns `200` with data | Investigate alternate credentials or broken logout |
| Browser blocks Back history navigation | Browser/history behavior; still test API and Refresh |

In DevTools, enable Preserve log and check whether Back dispatched a **new GET `/secure`**. If no GET fired, never report Back's `/secure` status as `200` or `302`.

### Crucial check immediately after Back

Regardless of what appears on screen, run in that same context:

```javascript
const response = await fetch("/api/private", {
  cache: "no-store",
  credentials: "same-origin"
});
console.log(response.status); // expected 401 after logout
```

This is a **lab DevTools Console illustration**, never for unowned systems. Because the call is same-origin, its status is readable; for our lab's `401` API, `fetch` resolves with `Response` status `401` (it does not reject merely on HTTP `401`).

### Separate security issue: stale pixels on shared devices

The server may deny every new API call while someone standing behind the user still reads data left on the snapshot screen. High-sensitivity apps need explicit acceptance criteria for **preventing stale content on Back**, or masking/clearing stale UI promptly. `no-store` and `pageshow` revalidation reduce risk without guaranteeing zero flash across every frame; test target browsers including shared/kiosk profiles.

## 25. Manual test D: Refresh after Back

If Back shows the old `/secure` page, press **Refresh**. If Back already navigated to `/login`, visit `/secure` directly to force a fresh protected navigation.

```text
Browser history: /secure (possibly stale)
        |
        +-- Refresh => GET /secure (fresh)
                           |
                           +-- anonymous => 302 /login
```

**Expected:** the new HTML request **must not** return `200` with private content after logout. It must hit the authentication entry point (redirecting to login in the lab). Inspect final URL, redirect hops, and the fresh response—never look solely at `/login`'s final `200` status and misread it as `/secure` returning `200`.

### False positive from checking only final status

`page.goto("/secure")` follows `302` to `/login`, whose final `response.status()` is **`200`** from the **login page**. Always assert `page.url()` or the HTTP redirect chain and URL—**never** conclude "the secure page is accessible" just because the browser ended on `200`.

### Refreshing `/logged-out`

That is a public route and returning `200` does not contradict logout. To test session state, always hit a **fresh protected endpoint**, never a public confirmation page.

## 26. Manual test E: session expiry from genuine idle timeout

In an **isolated lab profile** with `server.servlet.session.timeout=1m`:

1. Sign in and open `/secure` → `200`, `/api/private` → `200`.
2. Close or pause **every tab/polling tool** sharing that session; send zero `/api/private` calls, refreshes, SSE, or heartbeats that renew the session.
3. Wait **beyond the effective idle timeout** plus a reasonable buffer for container/store sweeps. Track real elapsed time by clock, not UI timers.
4. Send **one** `GET /api/private` → `401` per lab contract.
5. Send a fresh `GET /secure` → redirects to login.
6. If Back still shows a `/secure` snapshot, separate bfcache from server authentication as in Section 24.

| Evidence | Expected |
| --- | --- |
| Baseline | Protected endpoint returned `200` while session was active |
| Inactivity | Zero session-renewing requests during wait window |
| Actual post-timeout request | Fresh GET `/api/private` sent |
| Response | `401`, no data |
| Behavior | `/secure` requires signing in again |

**If the API still returns `200`:** do not immediately declare timeout disabled. Check for background polling from another tab, sticky sessions/session stores, effective timeout rounding, remember-me/SSO, or test clients attaching other credentials. Only after isolating all of those can you diagnose an expiration bug.

## 27. Manual test F: simulated session invalidation

While the `lab` profile is active:

1. Sign in to `/secure`.
2. Click **"Simulate session expiry (lab)"**, sending `POST /lab/expire-session` with its CSRF token.
3. Expect **`204 No Content`**; with no new body, the browser stays on `/secure` HTML.
4. Request `/api/private` on a **new request** → `401`.
5. Reload `/secure` → login redirect.

**Accurate conclusion:** the app rejects access once `HttpSession` has been invalidated. This verifies **invalid-session handling**, not that the 1-minute idle timeout works. Never report "idle timeout PASS" based solely on a simulation endpoint.

### Positive–negative round-trip check

Re-test in a fresh context: login → API `200`; invalidate → API `401`; login again → API `200`. Without confirming the API worked beforehand, a test only shows the endpoint can return `401`, not that session lifecycle transitions work.

## 28. DevTools: choosing the right Response, Console, and Behavior evidence

**Before starting:**

1. Open DevTools → Network **All** and enable **Preserve log** to capture form logins, logout POSTs, and redirects.
2. When testing **fresh responses**, enable Disable cache or use a clean browser context; inspect actual network entries rather than just the address bar.
3. Use Application/Storage to inspect cookie **attributes and storage status**, without extracting `JSESSIONID` values.
4. On Back, record `pageshow.persisted` if available, check **whether a new GET `/secure` fired**, and check service workers / HTTP cache if relevant.
5. After each action, issue a fresh protected API GET and record **`401` vs. `200`**.
6. If browser Console warnings appear, classify CORS/CSP/mixed content/cookies/JS errors rather than treating them as session verdicts.

### Evidence matrix per scenario

| Case | Required Response | Console needed? | Required Behavior |
| --- | --- | --- | --- |
| Successful login | `POST /login` redirect, `/secure` `200` | No | API `200` and private page visible |
| Valid POST logout | `POST /logout` success response | No | Fresh API `401`, `/secure` redirects |
| Logout missing CSRF | `POST /logout` rejected | No | Session **remains authenticated** |
| Back after logout | Optional GET `/secure`; if sent, check final redirect | `pageshow` or Console optional | Fresh API `401`; assess snapshot privacy |
| Refresh after logout | Fresh GET `/secure` redirects to login | No | Protected HTML not served |
| Real idle timeout | Fresh API GET after idle window | No | API `401`; no session-renewing polls |
| Simulated expiry | `POST /lab/expire-session` `204` | No | Fresh API `401` |
| Multiple tabs | Logout in Tab A, API GET in Tab B | Cross-tab notice per design | Tab B loses API access |

**Console warnings are NOT mandatory.** Logout and session expiration are enforced by Spring Security on the backend; browsers routinely handle redirects and `401`s with **zero CSP/CORS violations**.

### Do not misread the final response after redirects

On unauthenticated `GET /secure`:

```text
GET /secure -> 302 Location: /login
GET /login  -> 200 text/html
```

Filtering Network to only the final `200` Document makes it look like `/secure` succeeded. Enable Preserve log and inspect each hop's request URL alongside the final URL.

## 29. MockMvc: verifying form login, CSRF-protected logout, and invalidation

MockMvc fits **server-side contract** tests and proves session invalidation without needing a real browser. In the same **lab project** containing Sections 18–21, create `SessionLifecycleMvcTest.java`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("lab")
class SessionLifecycleMvcTest {

    @Autowired
    MockMvc mvc;

    private MockHttpSession loginSession() throws Exception {
        MvcResult login = mvc.perform(post("/login")
                .with(csrf())
                .param("username", "learner")
                .param("password", "LabDemo#2026"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/secure"))
            .andReturn();

        MockHttpSession session = (MockHttpSession)
            login.getRequest().getSession(false);
        assertNotNull(session);
        return session;
    }

    @Test
    void loginGivesAccessToProtectedHtmlAndApi()
            throws Exception {
        MockHttpSession session = loginSession();

        mvc.perform(get("/secure").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string(
                org.hamcrest.Matchers.containsString(
                    "data-testid=\"secure-screen\"")));

        mvc.perform(get("/api/private").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.authenticated").value(true));
    }

    @Test
    void logoutInvalidatesSessionAndRemovesAccess()
            throws Exception {
        MockHttpSession session = loginSession();

        mvc.perform(get("/api/private").session(session))
            .andExpect(status().isOk());

        mvc.perform(post("/logout")
                .session(session)
                .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/logged-out"));

        assertTrue(session.isInvalid(),
            "Logout must invalidate the old session");

        // Fresh requests do not reuse the invalidated session.
        mvc.perform(get("/api/private"))
            .andExpect(status().isUnauthorized());

        mvc.perform(get("/secure"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login"));
    }

    @Test
    void logoutWithoutCsrfMustNotLogOutCurrentUser()
            throws Exception {
        MockHttpSession session = loginSession();

        mvc.perform(post("/logout").session(session))
            .andExpect(status().isForbidden());

        assertFalse(session.isInvalid());
        mvc.perform(get("/api/private").session(session))
            .andExpect(status().isOk());
    }
}
```

**Key technical points:**

- `post("/login").with(csrf())` simulates a valid form login on the server; `with(csrf())` does not prove a real browser transmitted the token.
- `MockHttpSession` returned **from the login request** represents a real Spring Security-authenticated session; never use `.with(user(...))` per request and claim login/logout session persistence works.
- `session.isInvalid()` verifies the old session was invalidated; avoid passing an invalidated `MockHttpSession` into subsequent calls (test doubles may throw), and verify fresh anonymous requests are denied instead.
- The tokenless logout test is a **negative control**: POST is rejected while the session stays authenticated.
- `/secure` redirects as **form-login behavior**, whereas `/api/private` returns `401`.

**MockMvc limitations:** it does not run bfcache, browser Back history, cookie deletion, SameSite, or JS/DOM. Passing server-side logout in MockMvc never guarantees other tabs do not retain stale snapshots.

### What if a test returns an unexpected 302?

In apps using `RequestCache` saved-request behavior, login/logout redirects vary. The lab fixed `.defaultSuccessUrl("/secure", true)` and disabled `RequestCache` for clean measurement; never copy lab-specific redirects rigidly as acceptance criteria for all apps.

## 30. MockMvc: GET logout is not logout, plus `no-store` headers

Add these methods to the **same** `SessionLifecycleMvcTest` class:

```java
@Test
void getLogoutConfirmationDoesNotInvalidateSession()
        throws Exception {
    MockHttpSession session = loginSession();

    mvc.perform(get("/logout").session(session))
        .andExpect(status().isOk());

    assertFalse(session.isInvalid());
    mvc.perform(get("/api/private").session(session))
        .andExpect(status().isOk());
}

@Test
void privateResponsesAskHttpCachesNotToStore()
        throws Exception {
    MockHttpSession session = loginSession();

    MvcResult page = mvc.perform(get("/secure")
            .session(session))
        .andExpect(status().isOk())
        .andReturn();

    MvcResult api = mvc.perform(get("/api/private")
            .session(session))
        .andExpect(status().isOk())
        .andReturn();

    String pageCache = page.getResponse()
        .getHeader("Cache-Control");
    String apiCache = api.getResponse()
        .getHeader("Cache-Control");

    assertNotNull(pageCache);
    assertNotNull(apiCache);
    assertTrue(pageCache.contains("no-store"));
    assertTrue(apiCache.contains("no-store"));
}
```

With CSRF enabled by default, **`GET /logout`** shows a confirmation page rather than logging out. This test catches custom filters/controllers accidentally turning logout into a GET. When an app builds a custom logout UI, test its real contract rather than assuming every app returns `200` on `GET /logout`.

**`no-store`** verifies HTTP caching headers, not that bfcache never happens. You still need real-browser Back tests in modern Chrome and other engines.

## 31. Playwright: login helper and browser-context API checks

Set up in a **standalone test project**:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Assuming the Spring Boot lab runs on `http://localhost:8080`, create `browser-tests/session-lifecycle.spec.ts`:

```typescript
import { test, expect, Page } from "@playwright/test";

const BASE = "http://localhost:8080";

async function signIn(page: Page): Promise<void> {
  await page.goto(`${BASE}/login`);
  await page.locator('input[name="username"]').fill("learner");
  await page.locator('input[name="password"]')
    .fill("LabDemo#2026");

  await Promise.all([
    page.waitForURL(url => url.pathname === "/secure"),
    page.locator('button[type="submit"]').click()
  ]);

  await expect(page.getByTestId("secure-screen"))
    .toBeVisible();
}

async function apiStatus(page: Page): Promise<number> {
  // Real fetch inside the browser document,
  // avoiding APIRequestContext's separate cookie rules.
  return page.evaluate(async () => {
    const response = await fetch("/api/private", {
      credentials: "same-origin",
      cache: "no-store"
    });
    return response.status;
  });
}

async function logout(page: Page): Promise<number> {
  const logoutResponse = page.waitForResponse(response =>
    response.url() === `${BASE}/logout` &&
    response.request().method() === "POST");

  await page.getByTestId("logout-button").click();
  const response = await logoutResponse;
  await page.waitForURL(url => url.pathname === "/logged-out");
  return response.status();
}
```

**Why use `page.evaluate(fetch)`?** It triggers an API call from **real in-page JavaScript** using the browser's cookie jar and credentials mode. `page.request.get(...)` runs via `APIRequestContext`, which can share cookies yet **does not reproduce browser navigation/CORS/SameSite rules**. In the same-origin lab, in-page `fetch` accurately checks whether the browser still holds API access.

### Do we need to know cookie values?

No. Tests check API responses and browser behavior—never print `document.cookie` or Request Cookies. Whether a cookie value remains or vanished is never the sole criterion, and cookie values must never appear in screenshots, logs, or tickets.

## 32. Playwright: login → logout → API 401 and protected URL redirect

Add this test to the **same** `session-lifecycle.spec.ts` file:

```typescript
test("POST logout terminates session access",
  async ({ page }) => {
    await signIn(page);

    expect(await apiStatus(page)).toBe(200);

    const logoutStatus = await logout(page);
    expect(logoutStatus).toBe(302);
    await expect(page.getByTestId("logged-out"))
      .toBeVisible();

    // Fresh request from the browser after logout.
    expect(await apiStatus(page)).toBe(401);

    // Test the protected document, not merely refreshing /logged-out.
    await page.goto(`${BASE}/secure`);
    await expect(page).toHaveURL(
      url => url.pathname === "/login");
    await expect(page.getByTestId("secure-screen"))
      .toHaveCount(0);
  }
);
```

**Measured:** API `200` before logout, `POST /logout` redirect, fresh API `401`, and protected HTML GET redirecting to login—without inspecting raw session cookies. Even though `page.goto("/secure")` follows the redirect to a `200` response, asserting **final pathname `/login`** stays accurate.

### Do not hard-code `logoutStatus=302` across all systems

Because the lab redirects on logout success, `302` matches. API logout handlers returning `204` (e.g. `HttpStatusReturningLogoutSuccessHandler`) should assert `204` per their app contract rather than altering production configs to match the lab.

## 33. Playwright: Back after logout must never revive API sessions

Sequence: login → `/secure` → logout → `/logged-out` → Back. UI visibility after Back varies across browsers.

```typescript
test("Back may show snapshot, yet fresh API calls must be denied",
  async ({ page }) => {
    await signIn(page);
    expect(await apiStatus(page)).toBe(200);

    await logout(page);
    expect(await apiStatus(page)).toBe(401);

    // Back may send GET /secure and redirect to /login,
    // or restore /secure from bfcache with no network request.
    await page.goBack();

    const snapshotVisible = await page.getByTestId(
      "secure-screen").isVisible().catch(() => false);

    // Do not assert snapshotVisible must be true or false.
    // Record category only; never log private data.
    const browserState = snapshotVisible
      ? "HISTORY_SNAPSHOT_VISIBLE"
      : "NO_SECURE_SNAPSHOT";
    expect(browserState).toBeDefined();

    expect(await apiStatus(page)).toBe(401);

    // Fresh navigation to protected page requires auth.
    await page.goto(`${BASE}/secure`);
    await expect(page).toHaveURL(
      url => url.pathname === "/login");
  }
);
```

**Explanation:** we do not strictly assert "Back can never display old content" because bfcache and history vary by browser. If a product has strict privacy requirements, add a dedicated test verifying **snapshot visibility/flash** and DOM clearing. This test focuses on proving **server authorization is gone**.

### What if `page.goBack()` lacks the expected entry?

Certain navigations or redirect chains shift Back history. Ensure history properly traverses login → secure → logout, and never treat Back failing to revisit `/secure` as strong security proof. **Fresh API requests** and **fresh protected navigations** remain the core checks.

### Never confuse automation privileges with user privileges

Playwright can inspect DOM snapshots or automation responses, which never implies the backend still accepts credentials. Separate **old page still on screen** from **new protected request succeeding**.

## 34. Playwright: Refresh and simulated expiry

Add the simulated-expiry test (requires backend running the `lab` profile):

```typescript
test("simulated invalidation yields API 401 and Refresh goes to login",
  async ({ page }) => {
    await signIn(page);
    expect(await apiStatus(page)).toBe(200);

    const expired = page.waitForResponse(response =>
      response.url() === `${BASE}/lab/expire-session` &&
      response.request().method() === "POST");

    await page.getByTestId("expire-button").click();
    const invalidationResponse = await expired;
    expect(invalidationResponse.status()).toBe(204);

    // 204 leaves the browser displaying the old HTML on screen.
    // That is NOT evidence the session is still valid.
    expect(await apiStatus(page)).toBe(401);

    // Trigger a fresh GET for the protected document.
    await page.goto(`${BASE}/secure`);
    await expect(page).toHaveURL(
      url => url.pathname === "/login");
  }
);
```

**PASS:** once invalidated, the API rejects requests and a fresh protected navigation redirects to login. **Never** label this a real idle-timeout test—it waits zero seconds and merely simulates an absent session.

### Why doesn't `204` clear the UI?

A form submit receiving `204 No Content` leaves the existing document untouched on screen. Seeing `/secure` stay visible and concluding "expiry failed" is a **false negative**—always test a fresh API GET and Refresh.

## 35. Playwright: multiple tabs sharing one browser context

Within one browser context, two pages share a cookie jar—ideal for verifying Tab A logging out revokes Tab B's access.

```typescript
test("Tab A logout invalidates Tab B session",
  async ({ context, page }) => {
    const tabA = page;
    await signIn(tabA);

    const tabB = await context.newPage();
    await tabB.goto(`${BASE}/secure`);
    await expect(tabB.getByTestId("secure-screen"))
      .toBeVisible();
    expect(await apiStatus(tabB)).toBe(200);

    await logout(tabA);

    // Tab B may keep old DOM on screen,
    // yet fresh requests lose access.
    expect(await apiStatus(tabB)).toBe(401);

    await tabB.reload();
    await expect(tabB).toHaveURL(
      url => url.pathname === "/login");

    await tabB.close();
  }
);
```

**Never use two separate browser contexts to test the same session**, because each gets an isolated cookie jar. Use separate contexts only when modeling distinct users.

**Separate check to consider:** does `BroadcastChannel` or an SPA listener clear Tab B's stale DOM promptly? The test above proves **server authentication**, not instant client-side DOM masking.

## 36. Real idle timeout in the browser: dedicated time-controlled test

This is a slower integration check and **must not be replaced by simulated invalidation**:

```typescript
test("real idle timeout: zero session-renewing requests",
  async ({ page }) => {
    // Run only in lab with verified 1-minute effective timeout.
    test.setTimeout(120_000);
    await signIn(page);
    expect(await apiStatus(page)).toBe(200);

    // Zero /api/private polling and no heartbeat tabs open.
    await page.waitForTimeout(75_000);

    // FIRST protected request after the idle window:
    const statusAfterIdle = await apiStatus(page);
    expect(statusAfterIdle).toBe(401);

    await page.goto(`${BASE}/secure`);
    await expect(page).toHaveURL(
      url => url.pathname === "/login");
  }
);
```

**Test scope:** run only when the effective timeout is confirmed at 1 minute with matching store granularity. `75_000` is a **lab example**, not a universal guarantee across containers. Frontend polling, distributed session stores, network lag, or differing effective timeouts can cause false failures. On shared staging/production, run only against an isolated instance.

### Why use `waitForTimeout` when Playwright normally recommends auto-wait?

Because this test **explicitly proves idle time elapsed**. Normal UI interactions should wait on assertions/events rather than fixed sleeps. Measuring real TTL requires a controlled silent window with zero session-touching traffic; record exact wall-clock timing and environment settings.

### Console will not say "session expired"

Browsers emit no security error when a server session expires—the API simply returns `401` and HTML redirects to login. Never require a Console error to mark an idle-timeout test PASS.

## 37. Spring Security Reactive/WebFlux: watch handlers invalidating `WebSession`

**Back, Refresh, bfcache, cookies, HSTS, and CSP** are browser behaviors and match across Servlet and Reactive. However, Spring Security APIs and session management differ:

| Servlet | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `LogoutFilter` | `LogoutWebFilter` |
| `SecurityContextLogoutHandler` | `SecurityContextServerLogoutHandler` |
| `HttpSession` | `WebSession` |
| `HttpSession.invalidate()` | `WebSession.invalidate()` returning `Mono<Void>` |
| `HttpServletRequest` | `ServerWebExchange` |
| `CsrfFilter` | `CsrfWebFilter` |
| `MockMvc` | `WebTestClient` |

**Crucial difference:** in WebFlux, default logout clears `ServerCsrfTokenRepository` and `ServerSecurityContextRepository`, yet **not every setup automatically invalidates the entire `WebSession`**. When full `WebSession` termination is required, configure `WebSessionServerLogoutHandler` per Spring Security Reactive guidance instead of copying Servlet habits.

### Example WebFlux chain with explicit session invalidation

In a **separate Spring Boot WebFlux project** using `spring-boot-starter-webflux` (never mix Servlet MVC controllers into a Reactive project):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.*;

@Configuration
public class ReactiveSessionSecurity {

    @Bean
    SecurityWebFilterChain reactiveSessionChain(
            ServerHttpSecurity http) {

        DelegatingServerLogoutHandler logoutHandler =
            new DelegatingServerLogoutHandler(
                new SecurityContextServerLogoutHandler(),
                new WebSessionServerLogoutHandler());

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/logged-out").permitAll()
                .pathMatchers("/secure", "/api/private")
                    .authenticated()
                .anyExchange().denyAll())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout.logoutHandler(logoutHandler))
            .build();
    }
}
```

This is a **logout handler snippet**, not a complete runnable WebFlux app: add `ReactiveUserDetailsService`, protected handlers/views, logout-success URL, form CSRF tokens, and the matching response contract. Verify CSRF/remember-me cleanup for your exact token repositories—**never assume invalidating a session revokes every token type**.

### Simple Reactive protected endpoint

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
import java.security.Principal;

@RestController
public class ReactivePrivateController {

    @GetMapping("/api/private")
    Mono<ResponseEntity<Map<String, String>>> privateApi(
            Principal principal) {
        return Mono.just(ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "authenticated", "true",
                "user", principal.getName())));
    }
}
```

Here `Principal` is populated after authentication; ensure the chain protects the route before the controller runs. JSON returns no real user data.

### `WebTestClient` and browsers measure two different layers

`WebTestClient` verifies HTTP contracts and reactive handlers, not Back, bfcache, or browser cookie policies. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactivePrivateRouteTest {

    @Autowired
    WebTestClient client;

    @Test
    void protectedRouteRequiresAuthentication() {
        client.mutateWith(mockUser("learner"))
            .get().uri("/api/private")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
            .valueMatches("Cache-Control", ".*no-store.*");
    }
}
```

**Important:** `mockUser("learner")` injects a **synthetic security context for that single request**; it **never proves `WebSession` login/logout persistence works**. To sign off Reactive logout, add real login → CSRF-protected POST logout → fresh unauthenticated request tests, plus Playwright checks for Back, Refresh, and multiple tabs.

## 38. Login/logout and stale CSRF tokens after Back or session expiry

In stateful Spring Security Servlet, CSRF tokens are typically bound to the session and cleared/rotated across login and logout per configured handlers. An old page restored from bfcache/HTML history may carry a hidden `_csrf` **from the prior session**.

Example:

```text
Form page before logout:
  <input type=hidden name=_csrf value=OLD_TOKEN>

POST /logout => invalidate session, clear CSRF state

Back => old form may reappear
POST old form => token is no longer valid in the new context
```

**Typical expectation:** submitting the stale form can receive a `403` CSRF rejection because the old session/token is gone, or hit login/authorization depending on route and filter order. Never "quick-fix" this by **dropping CSRF on all POSTs**; the frontend should reload the document or bootstrap a fresh token after signing back in.

### After logout/expiry: refresh CSRF tokens per app lifecycle

In SPAs, after re-authenticating, the client may need to **bootstrap a new CSRF token** from the Spring Security endpoint or template. That token must match the active strategy (session repository, `CookieCsrfTokenRepository`, raw/masked handling)—never keep reusing stale masked tokens from history or `localStorage`.

### Carefully distinguish `401` from `403`

If a POST after expiry lacks **both** authentication and a valid CSRF token, filter ordering/matchers may return `403` from CSRF before hitting the authentication entry point. Never assert "every post-timeout POST must return `401`" without checking CSRF/filter ordering. To measure authentication loss cleanly, the lab uses **`GET /api/private`**, while separate tests cover unsafe POSTs and CSRF.

### Logout does not recall already-submitted requests

A valid POST sent by the browser and authorized **before** the server processed logout can finish executing slightly after logout redirects. That is concurrency/timing, not proof that **new requests** stay authenticated. Critical business flows need transaction boundaries, idempotency, and execution-time authorization checks.

## 39. Cookies and proxies: existing cookies vs. active sessions

After logout, Network may show one of these cases:

| Observation | Meaning | Verification step |
| --- | --- | --- |
| `Set-Cookie: JSESSIONID=...; Max-Age=0` | Server requested cookie deletion | Did the browser match Path/Domain and delete it? |
| Browser still shows old session cookie | Cookie lacked matching Path/Domain or jar hasn't refreshed | Is a fresh protected API GET still authenticated? |
| Browser has no cookie | Client cleanup appears complete | Was the server session invalidated and API blocked? |
| Cookie deleted yet API returns `200` | Another credential (remember-me, SSO, token) or cache is active | Identify the actual authenticating mechanism |
| Cookie still sent yet API returns `401` | Old session ID rejected by server | Matches invalidation; clean up cookie scope/UX |
| Logout redirect succeeds yet another-origin API returns `200` | Different domain/session realm/chain or proxy cache | Compare origins, tokens, gateway, and routes |

### Configuring cookies to match production topology

The cookie name may **differ from `JSESSIONID`** with Spring Session or custom names. `Path=/app` differs from `Path=/`; `Domain=example.test` differs from host-only cookies. Deletion responses with a mismatched Path leave the old cookie intact. Behind reverse proxies, inspect scheme/host/`X-Forwarded-*` headers and actual browser cookie attributes **without logging raw cookie values**.

### `SameSite` governs sending cookies, not logout handlers

`SameSite=Lax/Strict/None; Secure` controls whether cookies accompany top-level/cross-site requests, yet **never invalidates server sessions itself**. Baseline logout tests use same-origin top-level form POSTs; test embedded/cross-site logout only against your explicit threat model, and never flip `SameSite` to `None` broadly just to make a login iframe work.

## 40. Security headers, CSP, CORS, and HSTS during logout journeys

A broken SPA logout sometimes stems from a **browser policy** rather than the session store:

| Layer | Scenario | How to isolate |
| --- | --- | --- |
| CSP `script-src` | Logout click script blocked from running | Confirm allowed scripts run; test with plain form POST |
| CSP `form-action` | Form `POST /logout` blocked by document CSP | Inspect Console and whether actual POST fired |
| CORS preflight | Cross-origin `fetch('/api/logout')` skips actual POST | Separate OPTIONS from POST; don't blame `LogoutFilter` |
| CSRF | Actual `POST /logout` returns `403` | Inspect token strategy, session, and CSRF matching |
| HSTS/HTTPS | Scheme/host upgrades; `Secure` cookie withheld on HTTP | Inspect final URL and browser network chain |
| `SameSite` | Cookie absent on cross-site logout request | Inspect actual Request Cookie, not just `Set-Cookie` |
| XFO / `frame-ancestors` | Login/logout page blocked inside iframe | Browser blocked framing; doesn't end authentication itself |
| `Cache-Control` | Protected HTML served from history/cache | Compare document snapshot against fresh API request |
| HTTP firewall | Abnormal POST path/headers rejected | Check actual request target and filter chain |

**CSP `form-action` example:**

```http
Content-Security-Policy: default-src 'self'; form-action 'none'
```

Pages with this header forbid submitting even `/logout` forms. The browser **blocks pre-network** and logs a `form-action` Console error. Zero actual POSTs reach `LogoutFilter`, so logout never happens. **Never label that a server-side logout failure.** Fix `form-action` to allow trusted form destinations (typically `'self'`) instead of disabling CSP.

### CORS never replaces logout CSRF protection

A top-level form POST to `/logout` does not follow JS `fetch` CORS preflight rules in the same way. CORS governs many **cross-origin response-reading** checks rather than blocking every form POST. With cookie sessions, **CSRF tokens** remain necessary to prevent forged logouts or state changes.

## 41. Authentication timeouts in SPAs: what UX should happen?

When an API call returns `401`, an SPA should:

1. Stop displaying or retrying authenticated actions on data the server no longer authorizes.
2. Clear or mask sensitive UI state per application privacy policy.
3. Guide the user to sign in again without triggering infinite redirect loops.
4. For unsaved form input, warn clearly about potential loss instead of silently replaying unauthenticated POSTs.
5. Fetch a fresh CSRF token/context upon re-login; never reuse stale tokens/sessions from history.
6. Coordinate multiple tabs via UI hints (`BroadcastChannel` or storage events) while relying strictly on server authorization.

### Never auto-retry unsafe POSTs after expiry

A `403` might reflect CSRF validation, or an earlier request may have **already mutated state** before a network drop hid the response. Blindly retrying POST/PUT/DELETE without checking idempotency/transaction state risks duplicate mutations. Use idempotency keys or business reconciliation rather than auto-replaying requests on logout/expiry.

### Frontend idle countdowns are solely UX hints

A client-side "30 seconds remaining" timer can drift from server clocks, pause under tab throttling, or desync when another tab refreshes the session. **The server is the source of truth for expiration**; countdowns are UX hints. Clicking "Extend session" must hit a policy-compliant server endpoint that genuinely refreshes the session rather than merely resetting a JavaScript timer.

## 42. Diagnostic tree: where did Logout, Back, Refresh, or session expiry fail?

```mermaid
flowchart TD
    A["User reports seeing data after logout"] --> B{"Was a valid actual POST /logout sent?"}
    B -- "No" --> C["Check CSP form-action, CSRF token, CORS/preflight, method"]
    B -- "Yes" --> D{"Did logout return success?"}
    D -- "No" --> E["Check CSRF/auth handler, proxy, request path"]
    D -- "Yes" --> F{"NEW protected GET API call after logout?"}
    F -- "401" --> G["Session auth ended in this test"]
    F -- "200" --> H["Check alternate credentials, remember-me, tokens, session store"]
    G --> I{"Does Back still show a snapshot?"}
    I -- "Yes" --> J["bfcache / SPA memory / cache / privacy risk"]
    I -- "No" --> K["UI transitioned cleanly or browser reloaded"]
    J --> L["Refresh protected URL + revalidate; clear UI"]
    H --> M["Test fresh anonymous request and security chain"]
```

### Findings commonly mistaken for logout failures

| Symptom | Do not jump to this conclusion | Proper next step |
| --- | --- | --- |
| Back shows `/secure` after logout | Session is still authenticated | Did a new GET fire? Does a new API call return `401` or `200`? |
| `/logged-out` renders yet API returns `200` | Logout succeeded | Check remember-me, bearer tokens, SSO, custom handlers |
| `POST /logout` returns `403` | Session is gone | Inspect CSRF; the session is likely still active |
| `GET /logout` shows confirmation form | Logout completed | Submit tokenized POST logout |
| `JSESSIONID` remains visible after logout | User is still authenticated | Server session may already be invalidated |
| API returns `200` after a few minutes idle | Timeout is definitely broken | Check polling, effective TTL, other tokens |
| Back lands on login page | Browser never retains data | History/snapshot may have been bypassed; doesn't prove all browsers |
| Refresh `/logged-out` returns `200` | Auth is still active | It is a public route; test `/secure` or `/api/private` |
| Form POST from bfcache returns `403` | Logout failed | Stale CSRF token/session is likely gone |
| `page.goto('/secure')` returns `200` | `/secure` is allowed | Likely `/login`'s `200` after a `302` redirect |
| Clicking logout fires no POST | Spring Security ignored logout | Check CSP `form-action`, disabled button, JS, wrong method |
| Tab B still shows data | Tab A logout didn't work | Tab B retains old DOM; test a fresh API call in the shared cookie jar |
| Cookie deleted yet refresh stays logged in | Session wasn't invalidated | Check alternate credentials or upstream auth |
| `401` after CSRF POST | CSRF filter broke | Different method/policy, or session expired before request |

### When response status contradicts the UI

Prioritize **actual request URL/method**, identify which server/tier responded, trace the redirect chain and caches, then run a fresh protected API readback. A reverse proxy can cache `GET /secure` or serve a login/error page with `200`; identify the **real resource** and auth layer before editing `SecurityFilterChain`.

## 43. Practice scenarios and expected outcomes

### Exercise A — Proper logout method and CSRF

In a logged-in lab session, submit tokenized `POST /logout`, then inspect the response and API.

**PASS:** POST logout succeeds, fresh `/api/private` returns `401`, and GET `/secure` redirects to login. **Control:** tokenless `POST /logout` is rejected while the user retains API access on the active session.

### Exercise B — `GET /logout` must not replace POST

Open `GET /logout` with CSRF enabled and observe the default confirmation page.

**PASS:** GET does not invalidate the session. Submitting the valid POST ends the session. For apps with custom logout UIs, document the real contract rather than forcing the lab's confirmation page.

### Exercise C — Back shows old UI while backend denies

Sign in, view `/secure`, log out, and press Back.

**PASS authorization:** fresh API requests return `401` even if an old snapshot appears; Refreshing the protected URL goes to login. **Privacy review:** note whether a snapshot appeared, for how long, and whether product policy requires UI masking.

### Exercise D — Refreshing the public landing page by mistake

After logout, Refresh `/logged-out` and check status.

**Expected:** `200` says nothing about active session auth because `/logged-out` is public. Issue fresh GET `/secure` and `/api/private` calls before concluding.

### Exercise E — Two tabs sharing a session

Sign in on Tab A, open `/secure` on Tab B, sign out on Tab A, then call the API and Refresh on Tab B.

**PASS:** Tab B's fresh API call is denied and Refresh redirects to login. **UI requirement:** if prompt DOM clearing is required, add dedicated `BroadcastChannel`/client-state tests.

### Exercise F — Simulated expiry is not idle timeout

Sign in and submit tokenized `POST /lab/expire-session` under the `lab` profile (`204` response).

**PASS:** fresh API calls return `401` and protected navigations redirect to login. **Never** claim a 1-minute idle timeout works based only on this invalidation endpoint.

### Exercise G — Real idle timeout

Sign in, confirm API `200`, stop every session-touching request past the effective TTL, then call the API.

**PASS:** API returns `401` after idle with verified zero polling. On failure, investigate background requests, Spring Session/container timeouts, `lastAccessedTime`, and alternate credentials.

### Exercise H — Stale CSRF token from history after logout

In a lab copy, keep a protected form carrying a hidden CSRF token in history; log out, press Back, and submit the stale form.

**Expected:** the form may remain visible, yet unsafe requests cannot replay the stale token/session past CSRF/authorization. Record actual HTTP status and backend state; avoid asserting `401` everywhere since CSRF may return `403` first.

### Exercise I — `deleteCookies` with mismatched Path

In a test environment with a non-root context path, set the session cookie with a specific `Path`, then misconfigure logout cookie deletion scope.

**PASS analysis:** note the browser retains the old cookie due to path/domain mismatch, while verifying API calls **fail authentication** if the server invalidated the session. Fix deletion scope rather than treating `Set-Cookie` presence as complete.

### Exercise J — Remember-me re-authenticating silently

In an isolated lab with controlled remember-me configuration, sign in with remember-me, then sign out.

**PASS:** verify logout handlers clean up remember-me credentials so subsequent requests do not silently re-authenticate. Never run this against real user accounts.

### Exercise K — Local logout with OIDC SSO

In staging with a test IdP, perform local logout and then trigger login again via the IdP.

**PASS analysis:** local session ends; if the IdP session remains active, classify re-entry as **SSO reauthentication**, not broken local logout. Test RP-initiated logout separately if required.

### Exercise L — Issued JWT remains valid

In a JWT resource server lab, after the client clears its token, send a request using an unexpired **test token** per threat model.

**PASS analysis:** understand that deleting client tokens or `HttpSession` does not revoke issued JWTs; if immediate revocation is needed, design revocation, short TTLs, or introspection. Never use real tokens.

### Exercise M — CSP blocks logout form pre-network

In a lab copy enforcing CSP `form-action 'none'`, submit the `/logout` form.

**PASS:** the browser withholds the logout POST (when blocked by policy), Console reports `form-action`, and the session remains authenticated because logout never ran. Fix `form-action` to allow valid destinations rather than disabling CSRF.

### Exercise N — `Cache-Control` vs. bfcache divergence

Test `/secure` with `Cache-Control: no-store`, then log out and press Back across at least two browsers.

**PASS analysis:** never claim `no-store` prevents bfcache everywhere; document snapshot visibility, actual network requests, and API authorization separately.

### Exercise O — Reporting two distinct PASS outcomes

Write two reports: (1) Server logout PASSes while Back privacy needs improvement; (2) Idle timeout PASSes while UX still displays a stale page.

**PASS:** include Response/Console/Behavior evidence, positive controls, and applicability limits without capturing raw cookies, tokens, or user data—never forcing Console errors where none belong.

## 44. Test report template and verdict criteria

| Field | Safe example |
| --- | --- |
| Test ID | `SESSION-LOGOUT-REFRESH-01` |
| Browser | Chromium + actual runner version |
| Spring Security | Servlet 6.x, Spring Boot 3.x, stateful form login |
| Baseline | GET `/api/private` returns `200` after login |
| Logout action | Tokenized `POST /logout`, success redirect |
| Response evidence | `302 /logged-out`; new GET API `401`; new GET secure redirects to login |
| Console evidence | No browser policy errors required |
| Behavior evidence | No private data returned by API; Back snapshot noted separately |
| Cookie evidence | Session cookie presence/absence noted; values omitted |
| Result | PASS within lab scope |
| Limitations | Excludes SSO, remember-me, JWTs, and production CDN |

Text template:

```text
TEST_ID: SESSION-LOGOUT-REFRESH-01
SCOPE: Stateful Servlet form-login, browser lab profile
PRECONDITION: Signed in, GET /api/private -> 200
ACTION: POST /logout with server-issued CSRF token
RESPONSE: Redirect to /logged-out; no sensitive response body
POST_LOGOUT_API: GET /api/private -> 401
POST_LOGOUT_HTML: GET /secure -> redirect /login
BACK_HISTORY: Browser-specific, may display stale snapshot
CONSOLE: No security-policy error required for logout
BEHAVIOR: No NEW authenticated access to protected endpoints
VERDICT: PASS for server-side logout contract
PRIVACY_NOTE: Review Back snapshot separately if sensitive
LIMITATIONS: Not evidence of IdP/JWT revocation
SECRET_HANDLING: No raw cookies, CSRF tokens or credentials
```

**This is an expected template, not live execution output from STEP 4.** When executing, record browser/version, timestamps, and actual observed evidence—never mark PASS without running the test.

### When is it FAIL?

- After logout, a **new** protected API request still returns private data with no valid new credential per contract.
- Tokenless `POST /logout` still terminates the session under a stateful policy requiring CSRF tokens.
- Real idle timeout exceeds effective TTL with zero polling or re-auth, yet protected APIs still return `200`.
- Refreshing a protected URL after logout serves private content from the server or an improper cache.

### When is it INCONCLUSIVE?

- Unclear whether logout POST was sent or blocked pre-network by CSP/browser policy.
- Unclear whether the API response came from a fresh request or a cached document.
- Idle timeout test could not rule out background tabs, heartbeats, or differing effective TTLs.
- Unclear whether the API re-authenticated via remember-me, SSO, JWT, or a proxy.
- Missing pre-logout positive control, meaning the protected API may never have returned `200`.

### When to open a separate privacy defect despite a server PASS

When Back, bfcache, or SPA state exposes personal data after logout on shared devices. Document **snapshot visibility, exposure timing/duration, browser, data sensitivity, and existing mitigations** without conflating it with broken server session invalidation.

## 45. Self-check questions

1. Why doesn't seeing `/logged-out` prove the server invalidated the session?
2. Why should Spring Security Servlet with CSRF enabled use `POST /logout` rather than GET?
3. What is `GET /logout` used for when CSRF is enabled?
4. What roles do `LogoutFilter` and `SecurityContextLogoutHandler` play in logout?
5. How does `CsrfLogoutHandler` interact with stale tokens?
6. Why doesn't deleting `JSESSIONID` in the browser replace invalidating the server session?
7. If an old cookie is still sent after logout yet the API returns `401`, what can you infer?
8. Why doesn't `Cache-Control: no-store` guarantee every browser skips bfcache?
9. Under what circumstances can browser Back display an old page **without firing a new GET**?
10. Why must **server authorization** be separated from **stale snapshot privacy**?
11. When Back shows a protected page yet a fresh API call returns `401`, what should the test conclude?
12. If refreshing `/logged-out` returns `200`, what does that say about the session?
13. Why can `page.goto("/secure")` yield a final HTTP `200` even when `/secure` redirected?
14. What is the difference between refreshing a protected URL and a network-free SPA route update?
15. What signal does `pageshow.persisted` provide, and what are its limitations?
16. How does a real idle timeout differ from `HttpSession.invalidate()` in the lab?
17. Why can polling `/api/private` during the wait window break a session expiry test?
18. Why must you verify **effective session timeout** instead of reading only one property in code?
19. Do cookie `Max-Age` and server-side idle timeout always expire simultaneously?
20. Does `invalidSessionUrl` configure a session timeout on its own?
21. Why can `invalidSessionUrl` falsely report "expired" after logout if old cookies weren't cleared?
22. How do API `401` responses and HTML login redirects differ at the authentication entry point?
23. If a post-expiry POST returns `403`, did the server necessarily authenticate the user and deny role permissions?
24. Why can a CSRF token on a Back-restored page fail after logout/re-login?
25. How does `XorCsrfTokenRequestAttributeHandler` affect form token values in Spring Security 6.x?
26. Does Tab B still displaying `/secure` DOM after Tab A logs out prove the session is still active?
27. Can `BroadcastChannel` replace server-side authentication checks?
28. Why can a request authorized just before logout finish after logout?
29. Is an already-issued JWT bearer token immediately revoked when `HttpSession.invalidate()` runs?
30. How do local logout and OIDC RP-initiated / SAML single logout differ?
31. Under what circumstances can remember-me re-authenticate requests after logout?
32. Why shouldn't `Clear-Site-Data: "cookies"` be enabled broadly without scope analysis?
33. Do `X-Frame-Options` or CSP `frame-ancestors` directly determine whether a session stays active?
34. What confusion can `form-action 'none'` cause when testing `POST /logout`?
35. How do a failed CORS preflight and a `403` CSRF POST differ in which request reached the server?
36. Which parts of logout can `MockMvc` verify, and which browser behaviors can it NOT simulate?
37. Why doesn't `.with(user("learner"))` on each MockMvc request prove login/logout session persistence?
38. Does `WebTestClient.mutateWith(mockUser())` prove `WebSession` was invalidated on logout?
39. Why might WebFlux need `WebSessionServerLogoutHandler` to invalidate the full `WebSession`?
40. How is a logout test checking API `200` → logout → API `401` → re-login API `200` stronger than asserting API `401` alone?
41. If cookies were deleted yet the API still returns `200`, which credential mechanisms must you check?
42. If the browser fails to send the logout POST due to CSP `form-action`, which layer is responsible?
43. When tokenless logout returns `403`, why should you also verify the session stays authenticated?
44. What is the purpose of `@Profile("lab")` on the expiry-simulation endpoint?
45. When should a test verdict be INCONCLUSIVE instead of PASS or FAIL?

## 46. Acceptance checklist for Logout – Back – Refresh – Expiry

| Item | PASS criterion |
| --- | --- |
| Lab scope | No production accounts/data or unauthorized endpoints |
| State model | Clearly documents `HttpSession`, `WebSession`, JWT, or SSO |
| Positive control | Valid sign-in → protected HTML and API genuinely work |
| Logout method | Actual logout uses the contract method, typically POST |
| Logout CSRF | Tokenized logout POST succeeds; tokenless POST is rejected |
| Logout handlers | No custom redirect skipping `SecurityContext` cleanup |
| Session invalidation | Old server-side session is no longer accepted |
| Cookie cleanup | Cookie name, Path, Domain, and Secure checked—not just `Set-Cookie` presence |
| Post-logout API | **Fresh request** returns `401`/denial per contract with zero private data |
| Post-logout HTML | Fresh protected URL redirects to login/`401` per entry point |
| Logout success UI | Public `/logged-out` page never mistaken for protected access |
| Back navigation | History/bfcache restores separated from fresh HTTP GETs |
| Back authorization | Despite any snapshot, fresh API requests fail authentication |
| Back privacy | Exposure of stale sensitive snapshots assessed on target browsers |
| Refresh | Refreshes the **protected URL**, not merely the public logout page |
| Redirects | Final `/login` `200` never mistaken for `/secure` `200` |
| HTTP cache | Protected HTML/APIs carry proper cache headers such as `no-store` |
| bfcache | `no-store` never claimed to eliminate all bfcache restores |
| Service workers | Private data never served cache-first outside policy |
| SPA memory | Sensitive data cleared/masked as required on logout/`401` |
| Multi-tab | Tab A logout revokes Tab B's fresh API access |
| Cross-tab hints | `BroadcastChannel`/storage events serve solely as UI hints, never server auth |
| Idle timeout | Real test avoids session polling; effective TTL confirmed |
| Simulated expiry | `invalidate()` distinguished clearly from real idle expiry |
| Session store | Timeout, last-access-time, and node/cluster behavior verified as needed |
| Expired cookies | Remaining cookies never treated as authenticated sessions |
| `invalidSessionUrl` | No redirect loops or false expiry notices after logout |
| Remember-me | Logout cleans up remember-me credentials per active setup |
| OAuth2/SSO | Local logout vs. IdP logout scoped clearly |
| JWT/Opaque tokens | Revocation/expiry tested separately rather than inferred from `HttpSession` |
| Post-expiry CSRF | Stale tokens cannot be replayed into authorized mutations |
| CSP/CORS | Requests blocked before `LogoutFilter` separated from server logout errors |
| HTTPS/HSTS | TLS/session cookie protections never weakened to pass tests |
| Spring Security chains | Matchers, order, and entry points verified |
| MockMvc | Verifies real login, POST logout, invalid session, missing CSRF, and `no-store` |
| Playwright | Verifies browser logout, Back, Refresh, expiry, and multiple tabs |
| WebFlux | Uses Reactive handlers, `WebTestClient`, and version-matched browser contracts |
| Status specificity | API `401` vs. HTML `302` matches configured entry points |
| Network evidence | Actual request method, status, redirect chain, and Cookie presence recorded |
| Console evidence | No security warning required for normal logout/session expiry |
| Behavior evidence | Protected data never served over **fresh requests** |
| Negative-control safety | Tests never mutate real user data |
| Handoff | Report states PASS/FAIL/INCONCLUSIVE and scope limitations |
| Secret handling | Zero raw cookies, CSRF tokens, passwords, JWTs, or full HARs logged |

**Remember:** **Proper logout must revoke server access on fresh requests; Back can restore snapshots without network calls; Refresh forces protected URLs through fresh authentication; and session expiry must measure genuine idle timeouts or clearly label simulated invalidation.** Always run an authenticated positive control followed by post-logout measurements: **Response (POST/GET/status/redirect) → Browser history/bfcache → Fresh protected API → Refresh → remaining state**. When the server denies access yet the browser still displays old data, track it as a **separate presentation/privacy risk** rather than ignoring it or misclassifying it as broken authentication.

## 47. References and scope

- [Spring Security — Handling Logouts (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): `LogoutFilter`, POST logout, CSRF, logout handlers, redirects, and cleanup.
- [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): `HttpSession`, `SecurityContextRepository`, invalid session handling, session fixation, and timeouts.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): logout CSRF tokens, form token representations, and post-authentication nuances.
- [Spring Security — Servlet Security Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): cache-control/security headers and default scope.
- [Spring Security — Testing Logout with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): security test helpers and form login/logout testing.
- [Spring Security — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html): `LogoutWebFilter`, `SecurityContextServerLogoutHandler`, and `WebSessionServerLogoutHandler`.
- [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF protection for login/logout in the Reactive stack.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `ServerHttpSecurity` and `SecurityWebFilterChain`.
- [Chrome for Developers — bfcache and Cache-Control: no-store](https://developer.chrome.com/docs/web-platform/bfcache-ccns): why `no-store` does not universally prevent bfcache.
- [web.dev — Back-forward cache](https://web.dev/articles/bfcache): document restoration, browser events, and differences from HTTP caching.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): `no-store`/`no-cache` and HTTP caching.
- [MDN — Window pageshow event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event): `PageTransitionEvent.persisted`.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Path, Domain, SameSite, Secure, and cookie deletion.
- [MDN — Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data): scope and browser support limitations.
- [Playwright — Navigations](https://playwright.dev/docs/navigations): navigation, redirects, and waiting for URLs.
- [Playwright — Network](https://playwright.dev/docs/network): inspecting requests/responses and browser traffic.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, expiration, logout, and sensitive caching.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting unsafe requests.

**Scope:** Java, Thymeleaf, and Playwright snippets are **lab examples** for technical testing, not copy-paste production configurations. Match exact Spring Security, Spring Boot, Servlet container, and browser versions alongside authentication architecture, cookie scope, session-store topology, and proxies/CDNs before deploying. This lesson corresponds to **STEP 4 — authoring and verifying local Markdown**; build execution, integration testing, and deep Content QA are handled in subsequent coordinated steps.
