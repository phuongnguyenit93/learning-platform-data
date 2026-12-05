# Testing multiple tabs, session rotation, and logout across devices

> **Chapter:** Sessions and cookies  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, and cookies.  
> **Audience:** Spring Security **Servlet (Spring MVC)** and **Reactive (WebFlux)** applications using session-based authentication.  
> **Goal:** Properly design and test login lifecycles across multiple tabs, session ID rotation (session fixation protection), single-browser-context logout, multi-device login, concurrent session limits, and remote session revocation; distinguish HTTP test assertions from real browser behavior.

A user opens the admin console in tab A and tab B, then clicks **Log out** in tab A. Does tab B—currently displaying sensitive data—lose privilege immediately? Is another laptop still signed into that account logged out? When the user logs in from an anonymous session, has a new cookie ID replaced the old one? The answers depend on **same cookie jar vs. separate cookie jar**, **server-side logout/session-replacement mechanisms**, **whether requests actually pass through the security chain**, and **whether the browser refreshes already-open views**.

Key takeaways:

- **Multiple tabs in the same browser profile normally share one session cookie**, not multiple authenticated sessions.
- **Two independent browser profiles/devices** typically have separate cookie jars and session IDs.
- **Default logout** usually revokes privileges only for **the signing-out session**, not every session on every device.
- **Changing the session ID after login** prevents *session fixation*; it is not "log out of all devices."
- **Server-side privilege revocation** and **immediate hiding of data on open tabs** are two distinct requirements; both must be tested.

## 1. Scoping the concepts: tab, browser context, device, session

| Scenario | Cookie jar | Session ID | What to test |
| --- | --- | --- | --- |
| Two tabs in the same regular Chrome profile | Usually **shared** | Usually **shared** | Login/logout in one tab affects the other tab's next request. |
| Two windows in the same regular Chrome profile | Usually **shared** | Usually **shared** | Do not count as two "devices" simply because two windows exist. |
| Regular profile vs. Incognito/private window | **Isolated** | Usually **different** | Login/logout in one profile does not automatically clear cookies in the other. |
| Chrome vs. Firefox | **Isolated** | Usually **different** | Test session concurrency and cross-browser logout. |
| Laptop vs. phone | **Isolated** | Usually **different** | Remote revocation, TTL, session registry. |
| Two simultaneous AJAX requests from one tab | **Shared** | **Shared** | Post-logout races; do not count as two sessions. |
| Two subdomains sharing cookie `Domain` and session store | May share cookies if policy allows | May share ID | Verify architecture; do not assume from "same-site." |
| RP app and IdP in OAuth2/OIDC | **Systemically independent sessions** | Different IDs | RP logout does not automatically log out the IdP. |

**"Device" on a session management page is usually a UX label**, not an attribute reliably inferred from a session. User-Agents can be spoofed, IPs change with NAT/VPN, and a single phone has multiple profiles/browsers. If the business genuinely needs *device enrollment* or *trusted-device binding*, implement dedicated device registration/verification mechanisms.

### 1.1. Choosing a test model matching the goal

```mermaid
flowchart TD
    A["What do you want to test?"] --> B{"Share the same cookie jar?"}
    B -- "Yes" --> C["Two tabs / two pages in the same BrowserContext"]
    B -- "No" --> D["Two BrowserContexts, two profiles, or two HTTP clients with separate cookie jars"]
    C --> E["Log out in one tab -> other tab's request loses Authentication"]
    D --> F{"Logout policy?"}
    F -- "Local logout" --> G["Only the selected session is revoked"]
    F -- "Revoke all" --> H["All registered sessions are revoked per policy"]
    D --> I["Concurrent sessions control: evict old or reject new"]
```

In Playwright, **`browser.newContext()` creates an isolated cookie jar**. `context.newPage()` creates a new tab **inside the same jar**. In `MockMvc`, reuse the same `MockHttpSession` to simulate the same session; in `WebTestClient` and HTTP integration tests, **explicitly preserve/replay cookies** per client or use dedicated cookie jars. Never use two requests in the same cookie jar to prove multi-device limits.

## 2. Four events that must not be equated

| Event | Expected effect | Does NOT mean |
| --- | --- | --- |
| **Login (authenticate)** | Identity verified, security context saved, session may be created. | All other devices are logged out. |
| **Rotate session ID** | Pre-auth old ID cannot claim the new session's privileges; new ID holds privileges. | Creating a second login session or revoking other sessions. |
| **Local logout** | Current browser context's security context/session is cleared/invalidated per config. | Automatically revoking another laptop/phone's session. |
| **Remote session revocation** | Server-side store/registry rejects the chosen session ID on its next request. | Physically deleting cookies in another browser or erasing already-rendered UI data there instantly. |

### 2.1. Timeline of a user with three tabs and one phone

```mermaid
sequenceDiagram
    participant A as Tab A (desktop)
    participant B as Tab B (desktop)
    participant S as Spring Security
    participant DB as Session Store
    participant M as Mobile browser
    A->>S: Login using cookie jar D
    S->>DB: Save Authentication in session D
    B->>S: GET /account with same cookie D
    S-->>B: 200 authenticated
    M->>S: Login in cookie jar M
    S->>DB: Save independent session M
    A->>S: POST /logout + CSRF, cookie D
    S->>DB: Invalidate D
    B->>S: GET /account, old cookie D
    S-->>B: 401/login redirect (per response contract)
    M->>S: GET /account, cookie M
    S-->>M: 200 if policy is local logout only
```

**Do not confuse "Tab B still shows the old screen" with "Tab B is still authorized by the server."** Until B fires a new request, HTML/DOM in RAM may stay visible; navigating back via Back/Forward Cache (bfcache) may also restore stale pages depending on browser behavior. Implement UI state revalidation plus server-side checks on every sensitive request.

## 3. Threat model: four common mistakes

**Mistake 1 — Session fixation:** An attacker tricks the user into using a pre-known session ID before login. If the server retains that ID and attaches Authentication to it, the attacker gains account access. **How to test**: create anonymous session A, log in successfully obtaining ID B distinct from A (per strategy), and confirm A does not inherit B's privileges.

**Mistake 2 — Logout only deletes cookies on the client:** The browser stops sending cookies afterward, yet the server session stays alive. An attacker or another client holding the old ID can still replay it. **How to test**: after logout, requests carrying the **old ID** must be rejected by the server—do not check `document.cookie` alone.

**Mistake 3 — Confusing "local logout" with "log out all devices":** User clicks logout on desktop while mobile remains authenticated. That may be intentional if product only requires local logout; if UI reads "Sign out of all devices," that is a policy bug. **How to test**: two independent cookie jars and explicit expected outcomes.

**Mistake 4 — Another tab still performs actions after logout:** Tab B still has JS state or a queued POST. If the server checks the session on each request, new POSTs are blocked post-invalidation; if work was authorized prior to logout, it may still finish. **How to test**: test requests before/concurrently with/after logout along with business idempotency/transaction boundaries.

### 3.1. Complementary defenses

Session limits, logout, and ID rotation all work alongside **HTTPS/HSTS, `Secure`, `HttpOnly`, `SameSite`, CSRF, CORS, CSP/XSS protection, HTTP firewall, authorization, MFA, timeouts, auditing, and credential log redaction**. None of these alone prevents every replay:

- `HttpOnly` stops JavaScript from reading the cookie ID; it does **not** stop XSS from issuing API requests inside an authenticated browser.
- `SameSite` mitigates some CSRF; it does **not** replace proper token/Origin checks.
- A different post-login session ID does **not** guarantee the old session is invalidated in a distributed store if custom strategies are misconfigured.
- `maximumSessions(1)` does not detect an attacker replaying **the exact stolen session ID**, since the registry may still see only one session.

## 4. Session architecture: cookie, SecurityContext, registry, store

A stateful application typically comprises:

```mermaid
flowchart LR
    B["Browser cookie __Host-SESSION=D"] --> F["Security filter / web filter"]
    F --> W["HttpSession or WebSession"]
    W --> C["SecurityContext, Authentication"]
    W --> R["Session store (container/Redis/JDBC)"]
    F --> G["Session registry (if concurrency enabled)"]
    G --> H["Principal user-42 -> sessions D, M"]
    C --> A["Authorization + CSRF checks"]
```

The **cookie ID** is a bearer lookup credential, **SecurityContext** is the authentication state stored/loaded by security infrastructure, and the **session registry** tracks active sessions (when concurrency control is enabled). **These three are not the same thing**. A cookie may outlive an expired server session; a registry record can go stale; a valid ID may still belong only to an anonymous session.

| Component | Servlet | Reactive |
| --- | --- | --- |
| Session API | `HttpSession` | `WebSession` |
| Security chain | `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| Default session-backed security context repository | Usually `HttpSessionSecurityContextRepository`/`DelegatingSecurityContextRepository` depending on version | `WebSessionServerSecurityContextRepository` |
| Session ID cookie | `JSESSIONID`, or `SESSION` with Spring Session; configurable | Usually `SESSION` from `CookieWebSessionIdResolver`; configurable |
| Fixation protection | `changeSessionId`, `migrateSession`, `newSession` | `WebSession.changeSessionId()` when repository persists context with supporting mechanism |
| Default CSRF repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Concurrent-session tracking (optional) | `SessionRegistry` | `ReactiveSessionRegistry` on supported Spring Security versions |
| Logout lifecycle | `LogoutFilter` + `LogoutHandler` | `LogoutWebFilter` + `ServerLogoutHandler` |

**Identify version and stack before copying code.** Snippets using `ReactiveSessionRegistry`/`SessionLimit` belong to Spring Security 6.3+; Servlet paths differ. Boot cookie settings for Servlet do not automatically apply to WebFlux and vice versa.

## 5. Test design: what state must be observed?

A trustworthy test separates at least **five assertion layers**:

| Layer | Question | How to verify |
| --- | --- | --- |
| 1. Cookie transport | Which session cookie does the browser receive and send? | HTTP `Set-Cookie` and browser network/cookie jars, **without logging IDs**. |
| 2. Rotation / invalidation | A->B after login? Old A/B rejected by server after logout? | Replay old ID via an independent client; inspect server store/registry. |
| 3. Authentication | Does `/api/me` return the right user? | Check `200`/JSON for current user, `401`/redirect for anonymous. |
| 4. Authorization/CSRF | Are valid sessions with missing role or wrong token blocked? | `403` for CSRF or insufficient authority per policy. |
| 5. UI synchronization | Do other tabs update UI after logout? | Playwright reload, `pageshow`, visibility/focus, `BroadcastChannel` (UX only). |

Tests checking only `Set-Cookie` headers **do not prove browsers actually store/send** cookies under `Secure`/`SameSite`/Domain/Path rules. Tests relying on `@WithMockUser`/`mockUser()` **do not prove login success handlers, session rotation, or registry hooks executed**.

### 5.1. Standardizing test states

Name scenarios clearly to avoid confusion:

- **D0:** Pre-login anonymous session (may not be created until needed).
- **D1:** Authenticated desktop session after login.
- **D2:** New session on the same desktop if the user re-logs in or policy rotates IDs.
- **M1:** Mobile / separate browser-context session.
- **R0:** Revoked old ID replayed via an independent HTTP test client.

When reporting results, record `rotated=true`, `oldSessionRejected=true`, `mobileStillAuthenticated=true/false` without printing raw D1/M1 values. A **technically accurate** test may assert mobile stays authenticated after desktop local logout; not every "mobile still logged in" outcome is a bug.

## 6. Servlet: reference security chain to test login, logout, and session fixation

In a Spring MVC app using form login, keep **CSRF enabled by default**, session fixation protection active, and standard Spring Security logout configured.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSessionLifecycleSecurity {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true))
            .build();
    }
}
```

**This is a modern Servlet example** on Servlet 3.1+; `changeSessionId()` is usually the default on compliant containers, configured explicitly here for clarity. `POST /logout` requires a CSRF token when CSRF is enabled; `GET /logout` normally renders a confirmation page and must not mutate state directly.

**Never call `session.invalidate()` inside an arbitrary controller and treat logout as finished:** `SecurityContextHolder`, `SecurityContextRepository`, remember-me/CSRF cleanup, and Spring Security logout handlers also matter. Prefer the `logout()` DSL; if a custom endpoint is unavoidable, invoke `SecurityContextLogoutHandler` and companion handlers properly.

### 6.1. Session cookie configuration for HTTPS environments

```yaml
# application.yml — production HTTPS Servlet app owning the entire host.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

Cookie `__Host-SESSION` requires HTTPS + `Secure` + `Path=/` + **no `Domain`** in prefix-supporting browsers. Never set `Domain=example.test` with `__Host-`. With Spring Session Redis/JDBC, serializers/cookie writers may determine headers instead of the Servlet container; **inspect the final `Set-Cookie` through the proxy**, not just YAML.

`HttpOnly` prevents JavaScript from reading the session ID value; Playwright/HTTP test runners can still observe it, so never emit raw cookies in logs. `SameSite=Lax` helps defend against CSRF without replacing `CsrfFilter`.

### 6.2. Protected test endpoint returning login identity

An API returning **current identity**, never the session ID:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record AccountSummary(String username) {}

@RestController
class ServletAccountController {
    @GetMapping("/api/me")
    ResponseEntity<AccountSummary> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new AccountSummary(authentication.getName()));
    }
}
```

`/api/me` accepts authenticated requests only per `SecurityFilterChain`. Once unauthorized:

- With default form login, unauthenticated requests may redirect to `/login` via **302**.
- For SPA APIs, a dedicated **`401` JSON entry point** can be configured for `/api/**`.
- For authenticated users lacking roles, Spring Security returns **403**.

Do not assert `401` across all apps if the chain actually uses form-login redirects. **Inspect response bodies**, avoiding scenarios where `fetch` automatically follows a `302` to `200` login HTML and tricks the frontend into treating the API call as successful.

### 6.3. Endpoint supplying CSRF tokens across tabs

`HttpSessionCsrfTokenRepository` is the Servlet Spring Security default and stores the **expected token inside `HttpSession`**, rather than automatically setting an `XSRF-TOKEN` cookie. Optional endpoint:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record CsrfPayload(String headerName, String parameterName, String token) {}

@RestController
class ServletCsrfController {
    @GetMapping("/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken)
            request.getAttribute(CsrfToken.class.getName());
        if (csrf == null) {
            throw new IllegalStateException("CSRF filter has not published token");
        }
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(csrf.getHeaderName(),
                csrf.getParameterName(), csrf.getToken()));
    }
}
```

This endpoint returns a token **solely as CSRF proof**, not a session ID. Depending on Spring Security version, tokens are generated/loaded lazily; calling `getToken()` in a view/endpoint materializes the token when needed. In Spring Security 6+, submitted tokens may be XOR-masked for BREACH mitigation; the frontend must send **the token supplied by the handler**, never guessing values from session cookies.

**After login/logout**, old tokens may be cleared; tabs opened pre-login must fetch a fresh token before their next POST. Never disable CSRF or cache `GET /csrf` in CDNs/shared caches. For cross-origin CORS, allow only genuinely trusted origins to read tokens; never combine `Access-Control-Allow-Origin: *` with credentials.

## 7. Session fixation: testing A->B before and after login

Scenario deliberately establishing an **anonymous session A**:

```mermaid
sequenceDiagram
    participant B as Browser (cookie jar D)
    participant S as Spring Security Servlet
    participant Store as Session Store
    B->>S: GET /csrf
    S->>Store: Create/get anonymous session A and expected CSRF token
    S-->>B: Cookie A + CSRF token T_A
    B->>S: POST /login (A, T_A, valid credentials)
    S->>Store: Authenticate, changeSessionId A->B
    S->>Store: Store SecurityContext for ID B
    S-->>B: Cookie ID B
    B->>S: GET /api/me (B)
    S-->>B: Authenticated
    Note over B,Store: Independent client replays old A -> does not receive B's Authentication
```

**Minimum assertions:**

1. Pre-login, a real anonymous session exists (after token materialization if needed); capture ID A in test memory.
2. POST login with valid credentials and CSRF token -> succeeds and server issues ID B.
3. A differs from B when `changeSessionId()` is active.
4. B accesses `/api/me` successfully.
5. Old A **no longer receives B's Authentication** when replayed from a separate test client.
6. Failed login (wrong password) **grants no privilege** and does not rotate into an authenticated B.

**Never claim "fixation is prevented" solely because A != B.** If the backend maintains an alias mapping A->authenticated session B, an attacker holding A still gains access. Replay A and verify the server refuses authentication.

### 7.1. Session-fixation strategies in Servlet

| Strategy | What changes? | What to test |
| --- | --- | --- |
| `changeSessionId()` | Container changes the ID on the same `HttpSession`. | Old ID loses validity; valid session attributes can stay. |
| `migrateSession()` | Creates a new session and copies attributes per strategy. | Cart/CSRF/request cache data not copied improperly; old ID invalidated. |
| `newSession()` | Creates a new session transferring minimal state (essential Spring Security attributes). | Business attributes present/absent as required; auth intact. |
| `none()` | Disables fixation protection. | **Not recommended** because an attacker can exploit a pre-login ID. |

With Servlet 3.1+, `changeSessionId()` is normally the default. Some `HttpSessionIdListener` beans also observe ID-change events; do not add custom second-rotation logic merely because both listeners and `SessionFixationProtectionEvent` fire.

### 7.2. Rotating ID does not create a second authenticated session

If pre-login has ID A and post-login has ID B, the concurrent-sessions registry must track **authenticated session B**, rather than counting A and B as two logins. If custom session registration records A then B without removing A, users hit "session limit exceeded" after logging in once.

A user logged into **the same account** on phone M1 holds a separate independent session; desktop rotation D0->D1 must not automatically log out phone M1 unless concurrent-limit or revoke-all policies mandate it.

## 8. Local logout: verify server invalidation, not just cookie deletion

In the default Servlet flow, Spring Security processes `POST /logout` with a valid CSRF token and:

- `SecurityContextLogoutHandler` invalidates `HttpSession` (by default) and clears `SecurityContextHolderStrategy` and security context persistence.
- Remember-me cleanup runs if configured.
- `CsrfLogoutHandler` clears old CSRF tokens, preventing post-logout token reuse.
- Emits logout events and redirects to `/login?logout` by default.

**Responses may include** cookie deletion/expiration headers, but **never make `Set-Cookie: SESSION=; Max-Age=0` the sole verification check**. A logout handler may invalidate the session while containers emit differing cookie headers; what must be verified is that **old ID D1 can no longer restore Authentication** on the server.

### 8.1. When one tab logs out, what happens to another tab?

| Tab B state | After A performs local logout | Security outcome |
| --- | --- | --- |
| B renders stale HTML/DOM with no new request | Screen may still display content temporarily. | **Does not mean** the server still grants privilege; UX should mask/refresh appropriately. |
| B calls `GET /api/me` with old cookie | Server does not restore Authentication. | `401` or redirect per entry point. |
| B POSTs an unsafe action with old token | Rejected by CSRF/unauthenticated checks. | Privileged action cannot execute. |
| B restores page from bfcache | DOM may reappear depending on cache/browser. | Client must revalidate; server protects every API. |
| B has an in-flight long request authorized pre-logout | Request may finish depending on transaction boundaries. | Additional checks/revocation needed for ultra-sensitive operations. |

To better guard against "tab B still looks logged in," combine **`Cache-Control: no-store` for sensitive data**, session checks on tab focus/visibility/pageshow, and optional `BroadcastChannel` for fast UI updates. **`BroadcastChannel` never enforces access revocation**.

### 8.2. `deleteCookies` vs. `invalidateHttpSession`

`invalidateHttpSession(true)` destroys the server-side session; `deleteCookies("...")` emits an expired cookie with matching scope, **affecting only the browser receiving that response**. Revoking another device requires changing state **on the server** for that session.

If the app uses custom cookie name `__Host-SESSION`, do not delete only `JSESSIONID` assuming all session cookies vanish. Inspect the actual cookie writer, `Path`/`Domain`/`Secure`, and migrations; cookies sharing a name under different Paths may linger in browsers.

### 8.3. GET logout is an anti-pattern when CSRF is enabled

Default `GET /logout` usually displays a confirmation screen so users submit a **CSRF-protected POST**. Never turn `GET /logout` into a direct session-destroying action just for frontend convenience, because third-party sites can trigger top-level GETs or embed tags causing logout CSRF. When building custom logout flows, keep safe HTTP method semantics and Spring Security logout infrastructure.

## 9. Multi-device logout: three distinct policies

| Action name | Scope | What to test |
| --- | --- | --- |
| **Log out here** | Invalidate current browser's session D1. | Same-jar tabs lose access; mobile session M1 **may remain allowed**. |
| **Log out another device** | Revoke user-selected session M1 via an authorized UI. | M1 rejected on next request; D1 can continue working. |
| **Log out all devices** | Revoke every server-managed session for the account (including/excluding D1 per policy). | Neither D1/M1 nor any node retains Authentication; independent tokens handled separately. |

**Spring Security's default logout does not automatically implement "log out all devices."** That is an application capability requiring registries/repositories plus reauthentication/revocation rules. Never label a plain `POST /logout` button "Log out all devices."

### 9.1. Distinguishing local sessions from IdP SSO and JWTs

If an app uses `oauth2Login()`, several artifacts may exist:

- RP session on `app.example.test`.
- IdP SSO session on `login.identity.test`.
- Sessions on other relying parties.
- Access/refresh tokens in grant stores (depending on architecture).

RP/session-registry logout **does not automatically log out the IdP**. For single logout, implement OIDC/SAML logout/back-channel per protocol, validate signed logout tokens/issuer/audience, and prevent replay. Issued stateless JWTs remain valid until expiry without revocation/denylist/refresh-token controls.

### 9.2. Remote revocation needs ownership and step-up

An endpoint revoking another session should at minimum:

1. Require an authenticated user and a **CSRF token** on unsafe cookie-authenticated requests.
2. Verify the target session belongs to the current principal's **account ID/tenant ID**.
3. For revoke-all or password changes, consider **MFA/step-up** and risk-based auditing.
4. Invalidate the session **in the store/registry**, not merely emitting `Set-Cookie` to the calling browser.
5. Handle already-expired sessions idempotently; prevent another client's replay from reviving Authentication.
6. Never include raw session IDs in URLs/JSON/logs. Use short-lived **opaque management handles**, server-side mapping, and authorization.

Never expose `POST /sessions/revoke?username=alice` to arbitrary users, allowing attackers to disrupt other accounts. Never attempt to emit device B's cookies in A's response: browser A cannot modify browser B's cookie jar.

## 10. Servlet: testing concurrent session limits

**Maximum sessions** is an opt-in policy, not active automatically across all apps. To permit two active devices at once, configure `maximumSessions(2)`. When a third device logs in, Spring Security by default **marks the least recently used session expired**; you can reject new logins instead with `maxSessionsPreventsLogin(true)`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.session.HttpSessionEventPublisher;

@Configuration
class ServletConcurrencySecurity {
    @Bean
    SessionRegistry sessionRegistry() {
        // In-memory registry: use only for single-node/demo.
        return new SessionRegistryImpl();
    }

    @Bean
    HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http,
            SessionRegistry registry) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId())
                .maximumSessions(2)
                .sessionRegistry(registry))
            .build();
    }
}
```

**This replaces** `ServletSessionLifecycleSecurity` in Section 6 (each test application context loads **one** chain/config, not two broad chains). To block new logins instead, swap in:

```java
// Replacement DSL snippet in Section 10; DO NOT run both policies simultaneously:
.maximumSessions(2)
.maxSessionsPreventsLogin(true)
.sessionRegistry(registry)
```

### 10.1. Matrix with three browser contexts

| Scenario | `maximumSessions(2)` evict old | `maxSessionsPreventsLogin(true)` |
| --- | --- | --- |
| A logs in | A authenticated | A authenticated |
| B logs in same principal | A and B authenticated | A and B authenticated |
| C logs in same principal | C succeeds; less recently used of A/B expires. | C rejected; A/B stay active. |
| A and B are **two tabs sharing one cookie jar** | Registry normally sees only one session. | Tab count does not trigger limit. |
| A logs out before C logs in | Frees A's slot; C can log in. | Frees A's slot; C can log in. |

Test based on **last request timestamps**, without assuming "earliest created session" is always chosen. Background tab polling updates activity and affects LRU. Expired sessions may only be processed on a new request; never claim every open socket/in-flight request aborts the instant C logs in.

### 10.2. Being marked expired vs. local logout

In Servlet, `SessionInformation.expireNow()` flags the session expired in the registry; `ConcurrentSessionFilter` runs the expiration strategy when the next request hits the chain. Remote-revoke code calling only `expireNow()` **does not guarantee instant physical deletion from the session store**, nor does it close open WebSockets. Immediate cluster-wide revocation requires coordinating the store and session validation policies.

### 10.3. Principal identity and lifecycle events

`SessionRegistryImpl` requires stable principal identity (`equals/hashCode` on custom `UserDetails`). Returning a fresh `UserDetails` per login using object identity equality causes one account to be counted as multiple distinct principals.

`HttpSessionEventPublisher` delivers session destroyed/expired events to the Servlet registry; missing cleanup causes phantom "too many devices" errors after sessions time out. However, **`HttpSessionEventPublisher` does not make a multi-node registry shared merely because Redis is used**; a distributed registry view is still needed.

## 11. Multi-node: logging out all devices and the truth about session stores

Suppose an app runs two pods behind a load balancer with session state in Redis:

```mermaid
flowchart TB
    DA["Desktop D1"] --> LB["Load balancer"]
    MB["Mobile M1"] --> LB
    LB --> N1["Servlet/Reactive node 1"]
    LB --> N2["Servlet/Reactive node 2"]
    N1 --> DB["Shared Redis/JDBC session store"]
    N2 --> DB
    N1 --> R1["If in-memory registry: knows node 1 only"]
    N2 --> R2["If in-memory registry: knows node 2 only"]
    R1 -. "Not automatically synchronized" .- R2
```

**A shared session store does not equal a shared concurrent-session registry.** If concurrent session control is enabled or you must list/revoke all sessions for an account, you need a **principal index** or consistent, reliable lookup mechanism.

### 11.1. Spring Session Servlet: finding sessions by principal

Spring Session provides `FindByIndexNameSessionRepository`, commonly supported by Redis/JDBC implementations:

```java
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

// Service in an environment using Spring Session with an indexed repository.
final class AccountSessionRevocationService<S extends Session> {
    private final FindByIndexNameSessionRepository<S> repository;

    AccountSessionRevocationService(
            FindByIndexNameSessionRepository<S> repository) {
        this.repository = repository;
    }

    // 'principalName' MUST come from the verified Authentication,
    // never directly from a client query param.
    int revokeOtherSessions(
            String principalName, String currentSessionId) {
        Map<String, S> sessions =
            repository.findByPrincipalName(principalName);
        int revoked = 0;
        for (String id : sessions.keySet()) {
            if (!id.equals(currentSessionId)) {
                repository.deleteById(id);
                revoked++;
            }
        }
        return revoked;
    }
}
```

**This is a service-level snippet, not a full REST endpoint**: protect controllers with Authentication/authorization, CSRF, ownership checks, step-up auth, and auditing. For multi-tenant systems, principal name/index must be a **tenant + account ID** key or equivalent, never merging accounts that share a username. Because this performs scan-then-delete, **concurrent logins occurring during the scan may escape revocation**; requiring "every session including racing logins" calls for atomic/account-epoch designs.

For Spring Security Servlet concurrency control, pair an indexed repository with `SpringSessionBackedSessionRegistry`. It does not support `getAllPrincipals()` to enumerate all accounts; user device management pages should look up **only the current user**, not perform arbitrary system-wide enumeration.

### 11.2. Revoking a session by handle, not raw ID

A frontend should never receive raw `JSESSIONID`/`SESSION` values for device selection. Store server-side:

```text
managementHandle = random opaque value, short TTL
mapping: handle -> {tenantId, accountId, internalSessionId}

POST /account/sessions/revoke
body: {handle:"opaque-ephemeral-handle"}

server checks:
 - is caller's session still authenticated?
 - is the CSRF token valid?
 - does caller belong to the right tenant/account owner?
 - has step-up been satisfied if policy requires it?
 - is the handle unexpired and unused?
 - look up real server session ID, revoke/invalidate, record audit?
```

Even if a handle is guessed or leaked, **ownership and authorization must still be verified**. Never pass `?sessionId=raw-cookie-id` in queries (leaks to browser history, access logs, analytics, referrer). When revoking the current session, force client login-state reload afterward; when revoking another session, the calling browser can stay signed in.

### 11.3. A "hard guarantee" revoke-all may require an account session version

If requirements demand logout-all **even while another login is in flight**, scanning `findByPrincipalName()` and deleting sessions can race. A hardened pattern:

1. Each account maintains an active **server-side session epoch/version**.
2. On login, the session records the account's current epoch.
3. On revoke-all, the server **atomically increments the epoch** and deletes/expires registered sessions.
4. Requests using sessions with an older epoch are rejected at the **security boundary**, even if a session record survives or was created mid-race.

This is a **custom architectural pattern**, not something Spring Security triggers automatically on `logout()`. Design cache invalidation, consistency, read latency, in-flight handling, and epoch-store protection. Without hard-guarantee requirements, indexed-store revocation plus TTL/monitoring may suffice; avoid premature complexity before analyzing risk.

### 11.4. Redis/session TTL and browser cookie expiry are two separate clocks

Cookie `Max-Age` is governed by the browser; **session idle timeout/TTL** is governed by the server/store. A browser may still send ID D1 after Redis has evicted session D1, so the server must treat it as **unauthenticated**. Conversely, deleting the browser cookie does not cancel the server session; if the ID leaked earlier while still valid, an attacker can replay it until backend revocation occurs.

Session expiration tests must assert on the server side, not merely inspect whether a cookie vanished in DevTools.

## 12. WebFlux: real session fixation and logout handlers

With **Reactive WebFlux**, use `WebSession`, `ServerHttpSecurity`, and `SecurityWebFilterChain`. Spring Security Reactive handles logout via `LogoutWebFilter`; official documentation notes that default handlers **clear the CSRF repository and security context**. To **also invalidate `WebSession`**, register `WebSessionServerLogoutHandler` explicitly.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

@Configuration
@EnableWebFluxSecurity
class ReactiveLocalLogoutSecurity {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        var logoutHandler = new DelegatingServerLogoutHandler(
            new SecurityContextServerLogoutHandler(),
            new WebSessionServerLogoutHandler());

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/csrf", "/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .logout(logout -> logout.logoutHandler(logoutHandler))
            .build();
    }
}
```

**Important:** `DelegatingServerLogoutHandler` here ensures **both security context removal and `WebSession` invalidation**. If replacing the entire logout handler, verify whether your framework version still performs expected CSRF logout cleanup and any additional handlers you must preserve; never assume a custom handler automatically delegates to prior defaults.

`WebSessionServerSecurityContextRepository.save(...)` rotates the `WebSession` ID when saving `SecurityContext` in modern Spring Security to defend against fixation. With custom `ServerSecurityContextRepository` implementations, tests must verify the pre-login session ID holds no `Authentication` afterward. Never use Servlet `HttpSession` or `HttpSecurity.sessionManagement().sessionFixation()` in Reactive.

### 12.1. WebFlux session cookie configuration

```yaml
# application.yml — Spring Boot Reactive supported session-cookie properties.
server:
  reactive:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

Or configure `CookieWebSessionIdResolver`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookiePolicy {
    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));
        return resolver;
    }
}
```

**Pick one authoritative configuration source** among Boot properties, custom resolvers, and Spring Session Reactive integration. Inspect HTTP `Set-Cookie` at the public HTTPS URL. An unstarted session without persisted state may omit cookies on GET; do not mistake that for a browser `SameSite` failure.

### 12.2. CSRF tokens on WebFlux across multiple tabs

`CsrfWebFilter` places a `Mono<CsrfToken>` on `ServerWebExchange`, with expected tokens stored by default in `WebSessionServerCsrfTokenRepository`. If the frontend needs tokens:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

record ReactiveCsrfPayload(
    String headerName, String parameterName, String token) {}

@RestController
class ReactiveCsrfController {
    @GetMapping("/csrf")
    Mono<ResponseEntity<ReactiveCsrfPayload>> csrf(
            ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());
        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter has not published publisher"));
        }
        return publisher.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new ReactiveCsrfPayload(
                token.getHeaderName(),
                token.getParameterName(), token.getToken())));
    }
}
```

**Return/compose `Mono`; never call `block()` or manual `subscribe()`** on the event loop. Tokens returned here are **not session IDs**. Old tokens may become invalid after login/logout; refresh them when needed.

## 13. WebFlux 6.3+: testing multi-session limits with ReactiveSessionRegistry

With Spring Security 6.3+ offering `SessionLimit` and `ReactiveSessionRegistry`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.session.InMemoryReactiveSessionRegistry;
import org.springframework.security.core.session.ReactiveSessionRegistry;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.SessionLimit;

@Configuration
@EnableWebFluxSecurity
class ReactiveConcurrentSessionsSecurity {
    @Bean
    ReactiveSessionRegistry reactiveSessionRegistry() {
        return new InMemoryReactiveSessionRegistry();
    }

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/csrf", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .concurrentSessions(concurrent -> concurrent
                    .maximumSessions(SessionLimit.of(2))))
            .build();
    }
}
```

**This is an alternative test profile** to Section 12 (do not load two app-wide `SecurityWebFilterChain` beans simultaneously). When logins exceed the limit, Spring Security Reactive handles the least recently used session by default; use `PreventLoginServerMaximumSessionsExceededHandler` to **reject new logins**. If you want **both concurrency limits and `WebSession` invalidation on local logout**, add `.logout(...)` from Section 12 to the **same chain** rather than declaring two chains.

`InMemoryReactiveSessionRegistry` **sees only one instance's sessions**. In multi-node setups with Spring Session indexed repositories, use `SpringSessionBackedReactiveSessionRegistry` or a stack-appropriate distributed implementation and test across **two pods** to catch oversubscription. **Never assume a shared Redis store makes the registry shared**.

### 13.1. Warning on custom Reactive authentication success handlers

Reactive concurrent-session control hooks into authentication mechanisms' success handlers (form login, OAuth2 Login, HTTP Basic depending on configuration). If custom code **replaces** `authenticationSuccessHandler(...)` and drops Spring Security's added handlers, the registry never records new sessions and every `maximumSessions` test will misbehave.

Use APIs that **append** handlers where supported by your version or compose equivalent logic, and test real logins instead of `mutateWith(mockUser())`. For stateless bearer JWTs, session registries do not manage tokens; maintain separate token issuance/revocation policies.

## 14. MockMvc: creating an anonymous session, real POST login, verifying ID rotation

Spring Security Test's `formLogin()` helper supplies valid CSRF tokens automatically, yet to **explicitly test pre-login session A**, invoke `GET /csrf` first and POST `/login` with the same `MockHttpSession`.

The example below requires:

- Spring Boot test + `spring-security-test`; `@AutoConfigureMockMvc` or `MockMvcBuilders.webAppContextSetup(...).apply(springSecurity())`.
- Only **one** Servlet security chain config from Section 6 active for this test.
- Real `UserDetailsService`/authentication provider in test containing `alice / test-password` (properly encoded).
- `/csrf` and `/api/me` controllers from Section 6.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletSessionRotationTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void loginRotatesAnonymousSessionIdAndKeepsAuthentication()
            throws Exception {
        MvcResult csrfResult = mvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.token").isNotEmpty())
            .andReturn();

        JsonNode csrf = mapper.readTree(
            csrfResult.getResponse().getContentAsString());
        MockHttpSession session = (MockHttpSession)
            csrfResult.getRequest().getSession(false);
        assertNotNull(session);

        String anonymousId = session.getId(); // Keep in test memory only.
        mvc.perform(post("/login")
                .session(session)
                .param("username", "alice")
                .param("password", "test-password")
                .param(csrf.get("parameterName").asText(),
                    csrf.get("token").asText()))
            .andExpect(status().is3xxRedirection());

        String authenticatedId = session.getId();
        assertNotEquals(anonymousId, authenticatedId);

        mvc.perform(get("/api/me").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"));
    }
}
```

**Important limitation:** `MockHttpSession` mutates the ID **on the same object** when `changeSessionId()` runs; holding the `session` reference means `session.getId()` already returns the new ID post-login. You cannot "replay old ID A" simply by calling `.session(session)` on that object. **Replaying A requires HTTP integration with cookie A saved independently pre-login** or direct session-store tests; the test above only proves rotation and Authentication B.

If no anonymous session is created automatically (for instance if `GET /csrf` avoids creating a session under custom config), the test must materialize/consume tokens per the repository before expecting session A. Never attempt to forge attacker-chosen pre-login IDs in production.

### 14.1. Testing Servlet logout invalidating the current session

After successful login, **the old CSRF token may no longer be valid**. Fetch a fresh token via `GET /csrf` using the authenticated session:

```java
// Helper method snippet added to ServletSessionRotationTest (same mvc, mapper fields).
@Test
void logoutInvalidatesAuthenticatedSession() throws Exception {
    MvcResult before = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();
    MockHttpSession session = (MockHttpSession)
        before.getRequest().getSession(false);
    assertNotNull(session);
    JsonNode firstToken = mapper.readTree(
        before.getResponse().getContentAsString());

    mvc.perform(post("/login").session(session)
            .param("username", "alice")
            .param("password", "test-password")
            .param(firstToken.get("parameterName").asText(),
                firstToken.get("token").asText()))
        .andExpect(status().is3xxRedirection());

    MvcResult afterLogin = mvc.perform(get("/csrf").session(session))
        .andExpect(status().isOk()).andReturn();
    JsonNode freshToken = mapper.readTree(
        afterLogin.getResponse().getContentAsString());

    mvc.perform(post("/logout").session(session)
            .param(freshToken.get("parameterName").asText(),
                freshToken.get("token").asText()))
        .andExpect(status().is3xxRedirection());

    assertTrue(session.isInvalid());
}
```

This tests **server-side invalidation in MockMvc**, without verifying whether a browser clears cookies or a multi-node HTTP server rejects old-ID replays. Add those tests in Sections 15–17.

### 14.2. Testing POST logout missing CSRF

```java
import org.junit.jupiter.api.Test;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Inside a class that already has mvc.
@Test
void logoutWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/logout"))
        .andExpect(status().isForbidden());
}
```

When an anonymous request lacks a token, `403` may come from CSRF checks before authentication. A stronger test submits `POST /logout` **with a logged-in session and no submitted token**, followed by a protected GET still succeeding as authenticated—proving no accidental logout happened. Adapt assertions if the security chain uses custom error handling.

## 15. Servlet: testing two cookie jars and session limits

With `ServletConcurrencySecurity` from Section 10 setting `maximumSessions(2)`, establish **three authenticated sessions** via three real POST logins; never share A's `MockHttpSession` with B/C. Using Spring Security Test builders:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class ServletThreeDevicesTest {
    @Autowired MockMvc mvc;

    private MockHttpSession login() throws Exception {
        MvcResult login = mvc.perform(formLogin()
                .user("alice").password("test-password"))
            .andExpect(authenticated())
            .andReturn();
        return (MockHttpSession) login.getRequest().getSession(false);
    }

    @Test
    void thirdDeviceExpiresLeastUsedSession() throws Exception {
        MockHttpSession a = login();
        MockHttpSession b = login();

        // Intentionally make B more recently accessed than A.
        mvc.perform(get("/api/me").session(b))
            .andExpect(authenticated());

        MockHttpSession c = login();
        mvc.perform(get("/api/me").session(c))
            .andExpect(authenticated());

        // A is the older session by last access in this fixture,
        // its next request must be handled as expired.
        mvc.perform(get("/api/me").session(a))
            .andExpect(unauthenticated());
    }
}
```

**Isolate the test registry** across test methods, use separate user fixtures, or reset sessions to avoid flakiness. Last-request timestamps have implementation-dependent resolution; if A and B occur close together and LRU ordering is unstable under test timing, **do not hard-assert A specifically expired**. Instead verify at most two active sessions remain, C succeeded, and **exactly one of A/B** lost access—or control timestamps deliberately with a test clock/fixture.

### 15.1. "Prevent new login" test

In a **separate test context** configuring `maximumSessions(2).maxSessionsPreventsLogin(true)`:

```java
// Method snippet inside a class with mvc.
MockHttpSession a = login();
MockHttpSession b = login();

// Third login for the same account is rejected.
mvc.perform(formLogin().user("alice").password("test-password"))
    .andExpect(unauthenticated());

mvc.perform(get("/api/me").session(a)).andExpect(authenticated());
mvc.perform(get("/api/me").session(b)).andExpect(authenticated());
```

Do not mix this test into the default `maximumSessions(2)` **evict-old** configuration, as expectations are inverted. Third-login tests must supply valid CSRF (provided by `formLogin()`) and use a real authentication provider.

### 15.2. SessionRegistry and old-session events

When `SessionRegistryImpl` is used:

- `HttpSessionEventPublisher` delivers session destroyed events so expired sessions do not occupy slots forever.
- Custom `UserDetails` needs stable `equals/hashCode`; otherwise one account can be counted as multiple principals.
- In-memory concurrency tests **single-node** behavior only; multi-node deployments require a Spring Session backed registry.

Tests using `@WithMockUser`/`user()` are useful for **authorization**, but **never** prove session authentication strategies ran. Always use real POST logins for concurrency tests.

## 16. HTTP integration: replaying old IDs and cookies after logout

To test fixation and logout **against a real server**, run the app with an embedded Servlet/Reactive server, session store, and HTTPS gateway resembling production. Maintain **two separate HTTP clients/cookie jars**:

```text
Client D (desktop)                                Server
GET /csrf
  <- Set-Cookie: __Host-SESSION=A; Secure; HttpOnly; Path=/; SameSite=Lax
  <- CSRF token T_A

POST /login (Cookie A, T_A, username/password)
  <- Set-Cookie: __Host-SESSION=B
  <- login success

Client D: GET /api/me (Cookie B)                 -> authenticated
Client R: GET /api/me (old Cookie A)             -> NOT authenticated

Client D: GET /csrf (Cookie B)                   -> fresh T_B
Client D: POST /logout (Cookie B, T_B)           -> logout success

Client R: GET /api/me (old Cookie B)             -> NOT authenticated
Client M: GET /api/me (Cookie M1, other device)  -> still authenticated
                                                    if local logout only
```

**Watch out:**

- `Client R` must retain a copy of **pre-login ID A**; after A->B, the primary cookie jar updates. Keep IDs only in test runner memory; never log them.
- To prove B was revoked, have client R **explicitly replay old cookie B** against protected APIs; a browser might delete the cookie on logout and never attempt replay.
- `Set-Cookie` headers on login/logout vary by framework/container/proxy; **do not rely solely on asserting whether `deleteCookies` emitted a header**.
- `GET /api/me` may return a `302` login redirect rather than `401`; **disable auto-follow redirects** in test clients or assert final Content-Type/URL to avoid mistaking `200` login HTML for API success.
- Token `T_A` may invalidate after login; fetch a fresh `T_B` before POST logout.

### 16.1. Do not create a fresh anonymous session and mistake it for A surviving

A request carrying old ID A may be treated as anonymous and assigned a **brand-new session C**, for example to issue a new CSRF token. That does **not mean fixation failed**. The critical assertion is that **no user `Authentication` exists on A's request**, not that "the server must never emit any new session cookie."

### 16.2. Testing caching separately from session validation

For private responses, inspect `Cache-Control: no-store` and actual browser bfcache behavior. Do not assume deleting browser cookies clears navigation history/rendered HTML, or that all browsers disable bfcache identically. On view re-entry, the frontend must **revalidate the session** and hide content if no longer authenticated.

## 17. WebFlux + WebTestClient: A->B session flow and logout

In Reactive, `WebTestClient.mutateWith(mockUser())` tests authorization/filters and **does not** replace real `POST /login`. To test rotation/logout, call actual endpoints and track cookies across exchanges.

### 17.1. Protected Reactive controller endpoint

```java
import java.security.Principal;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

record ReactiveAccountSummary(String username) {}

@RestController
class ReactiveAccountController {
    @GetMapping("/api/me")
    Mono<ResponseEntity<ReactiveAccountSummary>> me(
            Mono<Principal> principal) {
        return principal.map(user -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new ReactiveAccountSummary(user.getName())));
    }
}
```

The security chain in Section 12 protects `/api/me`; the handler injects the framework-verified `Principal`, never taking `username` from arbitrary request cookies.

### 17.2. Testing Reactive login with cookie A and CSRF token

Requires Spring Boot tests in a WebFlux application, `ReactiveLocalLogoutSecurity`, `ReactiveCsrfController`, and user fixture `alice/test-password`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveSessionLifecycleWebTest {
    @Autowired WebTestClient client;

    record TokenView(String headerName,
                     String parameterName, String token) {}
    record AnonymousState(String sessionId, TokenView token) {}

    private AnonymousState createAnonymousSession() {
        var response = client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(TokenView.class)
            .returnResult();
        ResponseCookie session = response.getResponseCookies()
            .getFirst("__Host-SESSION");
        assertNotNull(session, "GET /csrf must create a session for this test");
        TokenView token = response.getResponseBody();
        assertNotNull(token);
        return new AnonymousState(session.getValue(), token);
    }

    private String login(AnonymousState state) {
        var response = client.post().uri("/login")
            .cookie("__Host-SESSION", state.sessionId())
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .header(state.token().headerName(), state.token().token())
            .body(BodyInserters.fromFormData("username", "alice")
                .with("password", "test-password"))
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectBody()
            .returnResult();

        ResponseCookie session = response.getResponseCookies()
            .getFirst("__Host-SESSION");
        assertNotNull(session, "Login must issue a new session ID");
        return session.getValue();
    }

    @Test
    void loginRotatesSessionAndOldIdIsNotAuthenticated() {
        AnonymousState before = createAnonymousSession();
        String afterId = login(before);

        assertNotEquals(before.sessionId(), afterId);
        client.get().uri("/api/me")
            .cookie("__Host-SESSION", afterId)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice");

        // Replay pre-login ID: must not carry B's Authentication.
        client.get().uri("/api/me")
            .cookie("__Host-SESSION", before.sessionId())
            .exchange()
            .expectStatus().is3xxRedirection(); // Form login entry point.
    }
}
```

**Environment caveats:** `@AutoConfigureWebTestClient` and random port depend on Spring Boot/WebFlux test setup; if the app uses a custom login success handler returning `200` or an API entry point returning `401`, adjust expected status to match the real contract. With the `__Host-` prefix, HTTP test clients may send cookies even over internal HTTP; only **browser HTTPS E2E** verifies real prefix enforcement. `/csrf` tokens must be materialized and stored by the repository so login validates them properly.

**Never log** `before.sessionId()` or `afterId` even on test failure. JUnit assertions should simply state "IDs must differ" without printing actual values.

### 17.3. Testing Reactive local logout using a fresh token

Add this method to the class above:

```java
@Test
void logoutInvalidatesWebSessionAndDoesNotReauthenticateOldCookie() {
    AnonymousState before = createAnonymousSession();
    String authenticatedId = login(before);

    // Authentication success may clear the old CSRF token:
    var csrfResponse = client.get().uri("/csrf")
        .cookie("__Host-SESSION", authenticatedId)
        .exchange()
        .expectStatus().isOk()
        .expectBody(TokenView.class)
        .returnResult();
    TokenView fresh = csrfResponse.getResponseBody();
    assertNotNull(fresh);

    client.post().uri("/logout")
        .cookie("__Host-SESSION", authenticatedId)
        .header(fresh.headerName(), fresh.token())
        .exchange()
        .expectStatus().is3xxRedirection();

    // Manually resend old B via HTTP client: server must not restore auth.
    client.get().uri("/api/me")
        .cookie("__Host-SESSION", authenticatedId)
        .exchange()
        .expectStatus().is3xxRedirection();
}
```

This test requires registering `WebSessionServerLogoutHandler` as in Section 12 so `WebSession` is invalidated. To **distinguish** CSRF failures from auth failures, add a tokenless `POST /logout` test first verifying `403` and confirming `GET /api/me` stays authenticated.

### 17.4. Testing CSRF in WebTestClient does not equal testing session lifecycle

Spring Security Test provides:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Illustrative snippet only for testing an already-routed POST endpoint:
client.mutateWith(mockUser("alice"))
    .mutateWith(csrf())
    .post()
    .uri("/api/update")
    .exchange();
```

`mockUser` injects fake Authentication onto the **test request** and `csrf` injects a valid mock token; they **do not** prove login success, session rotation, real cookies, or logout invalidation. Reserve them for isolated authorization/CSRF tests while testing lifecycles through real logins.

## 18. Browser E2E: two tabs sharing a cookie jar

This is the single most important UI test. Assume the test app has `/login` with `Username`/`Password` labels and a `Sign in` button, route `/account`, and an account page button/form `Log out` submitting **POST `/logout`** with a CSRF token. Run over HTTPS with a test account fixture.

```typescript
import { test, expect, type Page } from "@playwright/test";

async function login(page: Page) {
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("alice");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/account/);
}

test("logout in tab A removes server access from tab B", async ({ browser }) => {
  const context = await browser.newContext();
  const tabA = await context.newPage();
  const tabB = await context.newPage(); // Same cookie jar context.

  await login(tabA);
  await tabB.goto("https://app.example.test/account");
  await expect(tabB).toHaveURL(/\/account/);

  // UI must submit POST /logout with CSRF token, never log out via GET.
  await tabA.getByRole("button", { name: "Log out" }).click();
  await expect(tabA).toHaveURL(/\/login/);

  // Tab B may still show stale DOM, but a new request has no auth.
  await tabB.reload();
  await expect(tabB).toHaveURL(/\/login/);

  await context.close();
});
```

**Do not assert that tab B redirects instantaneously unless cross-tab notification is implemented.** That is an additional UX requirement. Testing `reload` verifies server-side session revocation. If the app uses a JSON API instead of protected-page redirects, call `GET /api/me` from tab B and assert `401`/contract error, not URL alone.

### 18.1. Two tabs share cookies, not all client state

A browser context shares a cookie jar, while **each tab's JavaScript heap/state is separate**. Tab B may retain:

- A stale React/Vue auth flag `isLoggedIn=true`.
- A CSRF token rendered into a form before logout.
- An in-flight POST or retry queue.
- Cached content, service worker state, or bfcache.

**Cookie changes** do not automatically update JS variables. The server must reject post-logout requests, while the frontend must hide state, refresh views, and handle pending requests.

### 18.2. Testing a tab displaying sensitive data when A logs out

Supplemental UX verification:

1. Open a sensitive-data view in tab B and leave it idle.
2. Log out successfully in tab A.
3. Tab B receives a `BroadcastChannel` signal (if implemented), or on focus fires `GET /api/me` with `Cache-Control: no-store`.
4. If the server no longer authenticates it, **hide private content before allowing further interaction**, redirect to the login route, and clear client caches.
5. Trigger Back/Forward to inspect bfcache. Ensure an old form cannot submit successfully under a revoked session.

Never claim a client can "erase every already-rendered pixel in another tab instantaneously" across all browsers and devices. In high-security environments, consider inactivity locks, privacy screens, and explicit revalidation before risky operations.

## 19. Browser E2E: two independent devices and local logout

Two Playwright `BrowserContext` objects **do not share cookie jars**, representing separate browsers/profiles rather than two tabs.

```typescript
test("local logout does not revoke a separate device by default",
  async ({ browser }) => {
    const desktop = await browser.newContext();
    const mobileLike = await browser.newContext();
    const desktopPage = await desktop.newPage();
    const mobilePage = await mobileLike.newPage();

    await login(desktopPage);
    await login(mobilePage);

    await desktopPage.getByRole("button", { name: "Log out" }).click();
    await expect(desktopPage).toHaveURL(/\/login/);

    // Local logout policy: mobileLike remains authenticated.
    await mobilePage.goto("https://app.example.test/account");
    await expect(mobilePage).toHaveURL(/\/account/);

    await desktop.close();
    await mobileLike.close();
  }
);
```

**Only apply this test** when multi-session policies allow multiple sessions (neither `maximumSessions(1)` evict-old nor prevent-new) and logout affects **the current device only**. If the product configures revoke-all-on-logout, adapt expectations accordingly.

### 19.1. E2E when the product offers "Sign out all devices"

This is a **custom application contract**, not a built-in Spring Security button:

```typescript
test("revoke all sessions terminates both device contexts",
  async ({ browser }) => {
    const desktop = await browser.newContext();
    const anotherDevice = await browser.newContext();
    const pageA = await desktop.newPage();
    const pageB = await anotherDevice.newPage();

    await login(pageA);
    await login(pageB);

    // App must have step-up/confirm UX + properly authorized backend revoke-all.
    await pageA.getByRole("button", {
      name: "Sign out all devices"
    }).click();
    await pageA.getByRole("button", {
      name: "Confirm sign out"
    }).click();

    await pageA.goto("https://app.example.test/account");
    await expect(pageA).toHaveURL(/\/login/);
    await pageB.goto("https://app.example.test/account");
    await expect(pageB).toHaveURL(/\/login/);

    await desktop.close();
    await anotherDevice.close();
  }
);
```

**Condition:** the test app actually implements revoke-all UI and backend where **the current session is also revoked**. If product policy is "sign out all other devices," `pageA` stays authenticated while only `pageB` is rejected. Tests must reflect decided policy—never modify server code to satisfy a wrong test expectation.

### 19.2. Session IDs can be inspected via browser test APIs, but never printed

Playwright's `context.cookies()` can read `HttpOnly` cookie metadata and values inside the **test runner**, even though in-page `document.cookie` cannot. Check only flags/names and compare IDs **in memory**, without emitting logs/screenshots containing session IDs:

```typescript
const flags = (await desktop.cookies("https://app.example.test"))
  .filter(c => c.name === "__Host-SESSION")
  .map(c => ({ secure: c.secure, httpOnly: c.httpOnly }));

expect(flags).toEqual([{ secure: true, httpOnly: true }]);
```

Post-logout, browsers may clear cookies; even if a cookie lingers until `Max-Age`, **the server must reject the revoked ID**. Checking cookie flags is only half the test—it never replaces server-side authorization verification.

## 20. Cross-tab UI state sync — UX only, not authentication

The **security layer** is server session invalidation. The **UX layer** notifies same-origin tabs that the user logged out so they hide data and redirect promptly. Use `BroadcastChannel` (subject to same-origin and storage partitioning rules) combined with revalidation on focus/`pageshow`.

### 20.1. Example broadcasting events after confirmed logout

Assuming the app exposes `POST /logout` returning `204 No Content` for SPAs (using an appropriate custom logout success handler instead of default redirect):

```javascript
// JavaScript running inside each same-origin tab.
const events = new BroadcastChannel("account-session");

function hidePrivateData() {
  document.querySelectorAll("[data-private]")
    .forEach(element => element.setAttribute("hidden", ""));
}

async function fetchCsrf() {
  const response = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("Failed to obtain CSRF token");
  return response.json();
}

async function logoutHere() {
  const csrf = await fetchCsrf();
  const response = await fetch("/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: { [csrf.headerName]: csrf.token },
    cache: "no-store"
  });
  if (response.status !== 204) {
    throw new Error("Logout not confirmed");
  }
  hidePrivateData();
  events.postMessage({ type: "SESSION_ENDED" });
  location.replace("/login?logout");
}

events.addEventListener("message", (event) => {
  if (event.data?.type === "SESSION_ENDED") {
    hidePrivateData();
    location.replace("/login");
  }
});
```

**Never send session IDs, CSRF tokens, or personal data over `BroadcastChannel`.** Events are purely UX hints; any script executing in the origin (including XSS) can forge messages, so **never** make authorization decisions from `SESSION_ENDED`. If your logout endpoint returns `302`, use navigation/form POST or configure an SPA success handler—**never copy the `204` check without matching the server contract**.

### 20.2. Revalidating on bfcache/focus/visibility

```javascript
async function verifySession() {
  // Must have an API contract returning JSON when authenticated,
  // 401 when anonymous; do not rely solely on response.ok.
  const response = await fetch("/api/me", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  const type = response.headers.get("Content-Type") || "";
  if (!response.ok || !type.includes("application/json")) {
    hidePrivateData();
    location.replace("/login");
    return;
  }
  // Only re-display private data after the backend confirms.
  document.querySelectorAll("[data-private]")
    .forEach(element => element.removeAttribute("hidden"));
}

window.addEventListener("pageshow", () => { void verifySession(); });
window.addEventListener("focus", () => { void verifySession(); });
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) void verifySession();
});
```

**Production software must handle deduplicating concurrent revalidations**, timeouts, aborting requests, and offline UX; the snippet above shows the boundary only. Returning an explicit **JSON `401`** from SPA APIs clearly signals session loss; default form login may redirect `302` to `200` HTML, which is why the snippet checks `Content-Type` so HTML login is not mistaken for an authenticated response.

For highly sensitive data, **keep private views hidden until revalidated** rather than waiting for a failed fetch. In SPAs with service-worker caches or persisted state management, wipe sensitive state on logout/user switch so user B never sees user A's data.

### 20.3. BroadcastChannel does not communicate across two devices

`BroadcastChannel` is scoped to browser/context/origin and storage partitions, **not an Internet-wide pub/sub bus**. It cannot transmit logout events from laptop A to phone B. Remote revocation requires the backend to **invalidate session B**; for faster UX updates on B, use WebSocket/push or request/focus checks, keeping the server as source of truth.

**Never use a `localStorage` flag `isLoggedIn=false` as a revocation mechanism**, as users/clients can alter it. `localStorage`/`BroadcastChannel` assist UI presentation only, never replacing server authorization.

## 21. Race conditions and non-standard HTTP test boundaries

### 21.1. In-flight request while tab A logs out

```mermaid
sequenceDiagram
    participant B as Tab B
    participant S as Server
    participant A as Tab A
    B->>S: POST /payment starts (valid session)
    S->>S: Authorization at start of request
    A->>S: POST /logout + CSRF
    S->>S: Invalidate session D1
    S-->>A: Logout succeeded
    Note over S: Payment may have passed authorization before logout
    S-->>B: Payment result (per transaction policy)
```

**Logout does not roll back already-authorized business operations.** Transfers, privilege edits, deletions, or long jobs require transaction boundaries, authorization re-checks when needed, idempotency, cancellation/compensation, and auditing. Never assume "session invalidated = all running requests roll back."

### 21.2. Concurrent logouts in two tabs

If tabs A and B submit POST logout nearly simultaneously:

- One request may invalidate the session first.
- The other may hit an invalid CSRF/token/session, redirecting or returning an error per chain setup.
- **Final state must remain safe:** a logged-out session must never recover Authentication.
- UI should handle "already logged out" errors idempotently without surfacing severe failures or silently re-authenticating.

Never recreate an authenticated session just to "make the second logout return 200."

### 21.3. Concurrent logins on two devices and distributed registries

With `maximumSessions(1)`, two login requests landing on two pods can race in non-atomic implementations. Even when Spring Session persists sessions in Redis, **check-count and register** may require extra consistency guarantees if the business demands a *hard limit*.

Stress test:

1. Run two real nodes behind an LB sharing an indexed session repository.
2. Fire simultaneous logins from 20 independent cookie jars for the same test account.
3. After settling, measure how many sessions **actually retain Authentication**, not merely registry records.
4. Under prevent-new, active sessions must not exceed guaranteed bounds; under evict-old, verify eventual convergence and eviction.
5. Inject Redis/node network failures during testing to check fail-open/closed policy and recovery.

Never add cluster-wide Redis locks without TTLs or run `KEYS *` to count sessions; use timed distributed coordination, atomic updates, and deadlock-safe design when guarantees demand it.

### 21.4. WebSocket/STOMP, SSE, and mobile background

HTTP `ConcurrentSessionFilter`/Reactive handlers inspect sessions on **HTTP requests**, which does not automatically close **already-upgraded WebSockets** or instantly cut SSE streams. If business rules prohibit post-revocation messages, enforce checks at message/action boundaries, perform server-side disconnects, and test them directly:

| Channel | Verify after logout/revocation |
| --- | --- |
| New HTTP GET/POST | Security chain refuses to restore Authentication for the old ID. |
| WebSocket/STOMP | Rejects privileged messages from revoked sessions; performs cleanup/disconnect. |
| SSE/long polling | Halts/masks sensitive streams and closes connections as required by policy. |
| Mobile apps using JWT/refresh tokens | Separate token revocation/rotation rather than browser cookie logout. |
| Post-request background tasks | Subject/action still authorized at relevant transaction boundaries. |

### 21.5. "Closing the browser" does not equal logout

Closing a tab/browser is not guaranteed to trigger `POST /logout`. Session cookies may persist in browser session restore; server sessions survive until idle timeout. `beforeunload`/`unload` events cannot be trusted for security logout (especially on mobile/background). Rely on **server TTLs, revocation, and explicit logout UI**, not on assuming a browser event will always fire.

### 21.6. Residual tab state can leak data after account switching

User A logs out, then user B logs into the same browser context:

- Session ID must rotate cleanly; security context belongs to B.
- Tab/SPA storage from A (caches, drafts, query caches, IndexedDB) must not bleed into B.
- A's CSRF token may be stale; fetch a fresh token.
- Service worker caches and browser history may hold responses; never store private resources in shared caches.
- `remember-me` or IdP SSO may auto-authenticate A again unless policy clears them properly.

Test "logout A -> login B -> reopen A's old tab -> submit form/read data" to catch **cross-account data exposure**, rather than inspecting only the new cookie ID.

## 22. 48-case regression test matrix

Run cases under their **corresponding policy/profile**. Cases asserting "local logout keeps mobile signed in" do not apply verbatim when `maximumSessions(1)` or revoke-all is enabled. Compare outcomes against product requirements instead of labeling policy differences as bugs.

| ID | Scenario | Security and testing expectation |
| --- | --- | --- |
| T01 | Two tabs in one Playwright `BrowserContext` | Share cookie jar and session under matching origin/scope. |
| T02 | Two windows in the same browser profile | Normally share the session cookie. |
| T03 | Two independent `BrowserContext` instances | Isolated cookie jars; two authenticated sessions if policy allows. |
| T04 | Normal Chrome vs. Incognito | Session state is not shared by default. |
| T05 | Two concurrent AJAX requests in one tab | Never counted as two authenticated sessions. |
| T06 | Public GET needing no state | May not issue a session cookie; test does not false-fail. |
| T07 | `GET /csrf` creating anonymous session A | Token/repository works; A is not yet authenticated. |
| T08 | Login from A succeeding with `changeSessionId()` | ID B differs from A on supported Servlet containers. |
| T09 | `GET /api/me` using B | Accurate Authentication; private response uncached in shared caches. |
| T10 | Replay old A from separate HTTP client | Receives none of B's Authentication. |
| T11 | Login with wrong password | Grants no Authentication; does not register an authenticated B. |
| T12 | Login with invalid CSRF | Rejected; never accidentally authenticates. |
| T13 | `POST /logout` for B with valid CSRF | Session/security context revoked. |
| T14 | Replay old B post-logout | Loses access to private endpoints. |
| T15 | `POST /logout` missing CSRF | Rejected; no unintended logout occurs. |
| T16 | Two tabs in one jar; A logs out, B GETs private | B rejected/redirected on next request. |
| T17 | Tab B un-reloaded after A logs out | May show stale DOM, yet server grants no new privilege. |
| T18 | Tab B receives BroadcastChannel `SESSION_ENDED` | Masks UI/navigates early; never authorizes from the event. |
| T19 | Tab B returns from bfcache | Revalidates on `pageshow`/focus; avoids exposing sensitive data against policy. |
| T20 | A/B submit `POST /logout` nearly simultaneously | Neither restores Authentication; UI handles already-logged-out safely. |
| T21 | Local logout desktop D1, independent mobile M1 | M1 **stays authenticated** when policy is local logout only. |
| T22 | Revoke session M1 from desktop D1 | M1 rejected on next request; D1 can continue operating. |
| T23 | Revoke-all covering D1 and M1 | Neither session remains authenticated. |
| T24 | Revoke-all-other-sessions | M1 revoked; D1 retains privilege per policy. |
| T25 | Attempt to revoke another account's session via forged handle | Rejected by ownership/authorization checks. |
| T26 | Revoke-all with wrong CSRF token | Never executes. |
| T27 | Revoke-all missing required step-up | Sensitive action rejected. |
| T28 | User A logs out, then B logs into same browser | No cache/draft/session leakage from A to B. |
| T29 | User keeps pre-login/logout form CSRF token | Old token may fail; frontend refreshes token. |
| T30 | Servlet `maximumSessions(2)` A/B login | Both A and B authenticated. |
| T31 | Servlet `maximumSessions(2)` third login C | Evict-old policy: at most two active after handling. |
| T32 | Servlet `maxSessionsPreventsLogin(true)` when full | C rejected; A/B keep privileges. |
| T33 | Session A marked expired with no request yet | Distinguishes registry flag vs. request-time invalidation. |
| T34 | Servlet session destroyed event/timeout | Registry cleans up properly without permanent ghost slots. |
| T35 | Custom `UserDetails` lacking stable equality | Test catches limit bypass / split principal counts. |
| T36 | Reactive `WebSessionServerLogoutHandler` | Logout invalidates `WebSession` when configured. |
| T37 | Reactive cookie A->B post-login | Old ID carries no Authentication per security context repository. |
| T38 | Reactive `WebTestClient` with `mockUser()` | Never used to claim concurrent-session lifecycle coverage. |
| T39 | Reactive 6.3+ `SessionLimit.of(2)` | Logging in 3 real contexts enforces policy accordingly. |
| T40 | Reactive custom success handler | Does not strip concurrent registration handlers. |
| T41 | Node 1 logs in D1, node 2 logs in M1 with shared store | Shared registry sees all sessions and applies limit properly. |
| T42 | Simultaneous same-account logins to two nodes | Verifies race behavior and hard-limit/consistency policy. |
| T43 | Redis/session store unavailable | Fail-open/closed per policy with alerts. |
| T44 | HTTP request in flight during logout | Transaction boundaries/idempotency keep business state sound. |
| T45 | WebSocket/SSE opened prior to revocation | Stops sensitive actions post-revocation per policy. |
| T46 | OAuth2 RP logout | Never assumes IdP SSO session was deleted automatically. |
| T47 | Stateless JWT mobile login | Never treats browser session registry as JWT/refresh revocation. |
| T48 | Cookie/session IDs in logs, APM, CI | Redaction enforced; tests leak no credentials. |

### 22.1. Layered test coverage

| Layer | Tools | What it proves | Limitations |
| --- | --- | --- | --- |
| Security/registry unit tests | JUnit, `StepVerifier` | Store/query/expire APIs and small policies. | Does not test browser cookies or full login. |
| Spring integration | `MockMvc`, `WebTestClient` | Filter chain, CSRF, Authentication, session strategy under real login. | Does not fully model `SameSite`/browser privacy. |
| HTTP server + store | `RestClient`/`WebClient`/HTTP clients with separate jars | Headers, old-ID replay, logout backend, Redis/JDBC state. | HTTP clients rarely enforce browser cookie policies. |
| Browser E2E | Playwright Chromium/Firefox/WebKit | Same vs. different cookie jars, tab UI, navigation, cookie flags, bfcache. | Browser runner does not alone prove distributed store atomicity. |
| Cluster/chaos | Two nodes, shared store, fault injection | Multi-node limits, revocation, failover, races. | Does not replace long-term performance/ops monitoring. |

**Never treat HTTP `200` alone as PASSED:** across redirect chains, a login HTML page can return `200` after a `302`. Assert **expected identity/JSON** or inspect intermediate redirects and status per contract.

## 23. Troubleshooting multi-tab, rotation, and logout issues

| Symptom | Suspected cause | Investigation / resolution |
| --- | --- | --- |
| Tab B still displays dashboard after A logs out | B has made no new request; React state/bfcache holds data. | Fire fresh server GET; add revalidation/`BroadcastChannel` for UX. |
| Tab B still **executes privileged POSTs** after logout | Faulty invalidation or request passed authorization pre-logout. | Distinguish new POST vs. in-flight; check session store/transactions. |
| Desktop logs out, mobile stays logged in | Default local logout behaves as **expected**. | Only revoke-all when policy requires and backend implements it. |
| "Logout all" only logs out current browser | Controller only sends expired `Set-Cookie` or calls local `logout()`. | Implement indexed session revocation/epoch; test across devices. |
| Login does not rotate session ID | No pre-login session A; custom auth bypassed strategy; session fixation disabled. | Intentionally create A and test A->B; inspect auth chain. |
| ID changed yet old ID stays authenticated | Broken store/alias mapping or custom rotation retained A. | Replay A with separate client; fix persistence/invalidation. |
| MockMvc old A cannot be replayed | `MockHttpSession` mutated ID inside the same object. | Use real HTTP server/client preserving raw old ID in memory. |
| MockMvc `logout` passes while another browser keeps access | Test checked only current mock session/local logout. | Add multi-device E2E/revoke-all matching policy. |
| Logout POST returns 403 | Missing/stale CSRF token or handler format mismatch. | Fetch fresh `GET /csrf`, send token matching repository/handler; keep CSRF enabled. |
| Login POST returns 403 pre-auth | Login CSRF protection rejecting missing/invalid form token. | Fix form/header; do not disable CSRF app-wide. |
| Old tab keeps pre-login CSRF token and post-login POST fails with 403 | Auth strategy clears tokens / deferred / XOR handler. | Refresh CSRF token after login/logout. |
| Browser cookie disappeared yet backend still accepts old ID | Only cookie was deleted; server session not invalidated. | Revoke server state and test old-ID replay. |
| Browser still holds cookie yet server returns 401/redirect | Session store TTL expired, revoked, or context cleared. | Often expected; inspect store/auth rather than `Cookie` header alone. |
| WebFlux logout leaves `WebSession` alive | Defaults clear security/CSRF repositories only. | Register `WebSessionServerLogoutHandler` and replay B. |
| WebFlux GET response emits no session cookie | `WebSession` unstarted / no state persisted. | Materialize token/session properly in tests. |
| `maximumSessions(1)` fails on custom login | `SessionAuthenticationStrategy`/success handlers bypassed. | Integrate stack/version strategies; test real POST logins. |
| Two Chrome tabs counted as two "devices" | App tracks tabs/client IDs instead of sessions/principals. | Redefine policy and inspect cookie jars. |
| Same account recorded as two principals in registry | Unstable `equals/hashCode`/tenant key. | Use stable account key; test custom `UserDetails`. |
| Logout fails to free concurrent-session slot | Destroy event never reaches registry; stale Redis index. | Check event publisher / store expiry / index cleanup. |
| Node 1 logout leaves node 2 authenticated | Unshared store/registry, stale cache, or replication lag. | Test across both nodes; use backed registry/store and consistency controls. |
| Auto-logs back in immediately post-logout | Remember-me cookie, IdP SSO, or frontend auto-login. | Clean up remember-me and design separate IdP logout; do not assume local logout failed. |
| `__Host-SESSION` rejected by browser | `Domain` present, `Path != /`, missing `Secure`/HTTPS. | Check browser rejection reasons and fix scope. |
| API returns HTML `200` instead of `401` post-logout | `fetch` followed form-login `302`. | Use JSON API entry point or assert response type/URL. |
| Concurrent logout triggers UI exceptions | Session already invalidated; parallel request invalid token. | Build idempotent UX safely post-logout without reviving session. |
| User B sees A's drafts after A logs out | Client cache/`localStorage`/IndexedDB/Redux kept data. | Clear account-scoped state and enforce backend ownership checks. |
| Cross-site GET triggers attacker-forced logout | GET endpoint mutates state or lacks CSRF. | Use POST + CSRF; never turn logout GET into a bypass. |

### 23.1. 8-step debugging workflow

1. **Confirm policy**: local, logout-other, logout-all, concurrent-limit? Never diagnose without knowing expected behavior.
2. **Classify client**: same tab context/cookie jar or distinct device? Could IP/User-Agent mislead?
3. **Inspect `Set-Cookie` without logging values**: are name, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and expiry correct?
4. **Verify server state**: do security context and session store hold records? Did ID rotate A->B? Any stale aliases?
5. **Verify CSRF**: do login/logout POSTs carry valid tokens for the repository/handler? Were old tokens cleared?
6. **Verify registry and nodes**: principal key, timeout events, Spring Session backing/Redis/JDBC, consistency.
7. **Compare new requests vs. stale DOM**: has the tab reloaded/revalidated? Check bfcache, cache APIs, persisted SPA state.
8. **Check non-HTTP channels**: IdP SSO, JWT, remember-me, WebSocket, SSE, in-flight transactions, mobile background.

### 23.2. Safe logging and metrics

Log only minimal metadata:

```text
event=SESSION_LOGOUT_SUCCESS
authFlow=FORM_LOGIN
scope=LOCAL
requestId=non-secret-request-correlation
cookiePresent=true
sessionWasAuthenticated=true
sessionInvalidated=true
deviceContext=desktop-test
result=SUCCESS
```

**Never** log request `Cookie`/response `Set-Cookie`, raw session IDs, CSRF tokens, passwords, OAuth `state`/authorization codes, or access/refresh tokens. Never put IDs/users in metric labels to avoid PII and cardinality explosions. You may measure `session_revoke_attempts_total`, `session_logout_errors_total`, `session_fixation_rotation_failures_total`—these are **suggested application metric names**, not Actuator defaults.

## 24. Hands-on labs: from two tabs to two devices

Prepare two independent demo apps (Servlet and WebFlux), a test database/Redis if needed, test TLS host `https://app.example.test`, and a test user `alice`; **never use real personal accounts**. Each app exposes `/login`, `/logout`, `/csrf`, `/api/me`, `/account`. Keep `Secure; HttpOnly; SameSite=Lax` and CSRF active.

### Lab A — Two tabs sharing one session

1. Open `pageA` and `pageB` in **the same Playwright `BrowserContext`**.
2. Sign in on tab A using the real UI.
3. Have tab B call `GET /api/me`: resolves to `alice` without a second login.
4. Submit `POST /logout` from tab A with a valid CSRF token.
5. Reload/request a private endpoint in tab B: no longer authenticated.
6. Enable `BroadcastChannel` for instant UI updates; also disable JavaScript/test bfcache and ensure the backend still rejects.

**Acceptance:** tab B may retain stale DOM before refreshing, yet **cannot execute any new privileged request** after logout.

### Lab B — Session fixation A->B

1. Call `GET /csrf` to establish anonymous session A and a CSRF token.
2. Submit a real login with cookie A, valid credentials, and the token.
3. Compare A and post-login ID B **in test memory**.
4. Client D uses B to call `/api/me` -> authenticated.
5. Client R retains pre-login ID A and calls `/api/me` -> anonymous.
6. Test wrong-password login, invalid-CSRF login, and replaying the old ID against another cluster node.

**Acceptance:** only the new ID receives user privileges; no alias mapping leaves A authorized.

### Lab C — Idempotent logout and token rotation

1. From authenticated session B, call `GET /csrf` for a fresh token.
2. Submit `POST /logout` with the token; confirm the backend revokes B.
3. Replay old B via a separate test client -> must be anonymous.
4. Fire a second nearly simultaneous `POST /logout` from another tab -> must not re-create `Authentication`.
5. Submit `POST /logout` without CSRF -> must fail and leave session intact.
6. Reopen private view via Back button and verify revalidation.

**Acceptance:** final state never leaves an authenticated session after a valid logout, and UI handles two-tab concurrency safely.

### Lab D — Two devices and local logout

1. Create independent `contextDesktop` and `contextMobile`.
2. Log into the same account in both contexts under a multi-session policy.
3. Perform local logout from desktop.
4. Desktop loses access; mobile retains access.
5. Verify UI does not mislabel this button "Sign out of all devices."

**Acceptance:** accurately understand and verify local-logout scope without mistaking mobile remaining logged in for a server bug.

### Lab E — Revoking one device and revoke-all

1. Use an indexed session repository managing sessions by account/tenant.
2. Build dedicated management handles **that never expose raw session IDs**.
3. Revoke mobile from desktop with CSRF + ownership + step-up when required.
4. Replay old ID from mobile -> anonymous.
5. Run revoke-all including current session; test both contexts D and M.
6. User B attempts to revoke user A's session with a known handle -> rejected.

**Acceptance:** remote revocation authorization comes strictly from server `Authentication`, never `username` inputs or client cookies.

### Lab F — Servlet concurrent sessions

1. Configure `maximumSessions(2)` in a **dedicated test profile**.
2. Log in A and B, then log in C -> the least used session expires per policy.
3. Switch to `maxSessionsPreventsLogin(true)` in a separate profile -> C is blocked.
4. Log out an old session and verify the registry frees its slot.
5. Test custom `UserDetails.equals/hashCode` and `HttpSessionEventPublisher`.

**Acceptance:** never counts tabs; counts only authenticated sessions registered to the proper principal.

### Lab G — WebFlux Reactive

1. Configure `ReactiveLocalLogoutSecurity` with `WebSessionServerLogoutHandler`.
2. Use `WebTestClient` tracking pre-login A and post-login B; test old-ID replay.
3. Log out B with a refreshed CSRF token and replay old B.
4. On Spring Security 6.3+, enable `ReactiveSessionRegistry`/`SessionLimit.of(2)` and test login C.
5. Use `StepVerifier` for reactive registry/store actions; **never `block()` on the event loop**.

**Acceptance:** tests perform real requests/logins; never substitute `mutateWith(mockUser())` for session lifecycle tests.

### Lab H — Distributed sessions and non-HTTP channels

1. Run two replicas behind an LB with Spring Session Redis/JDBC.
2. D1 logs into node 1, M1 logs into node 2; log out/revoke from node 1 and replay on node 2.
3. Stress-test two simultaneous logins and verify limits against policy.
4. Simulate Redis unavailability/failover and observe configured fail-open/closed behavior.
5. Log in via OIDC: verify RP logout does not automatically revoke the IdP session.
6. Open a WebSocket pre-revocation and attempt sensitive messages post-revocation; enforce at message boundaries if required.

**Acceptance:** never claim "log out everything" unless JWTs, IdPs, WebSockets, and in-flight jobs are covered by the policy.

### Self-assessment questions

1. Why do two tabs in the same browser profile typically correspond to **one** session?
2. How do two Playwright `newPage()` calls in one context differ from two `newContext()` calls?
3. Why can't `MockHttpSession` replay old ID A simply by keeping the object reference after `changeSessionId()`?
4. Why is `A != B` after login insufficient to prove session fixation protection?
5. Why does local logout in tab A not automatically revoke phone M1?
6. How can tab B keep displaying stale DOM even after the backend invalidated the session?
7. What UX problem does `BroadcastChannel` solve, and what access-control problem does it **not** solve?
8. Why does `HttpOnly` not stop a test runner from inspecting cookies while blocking page JavaScript?
9. Why does `POST /logout` require a CSRF token and why should `GET /logout` not directly log users out?
10. Why might a CSRF token fetched pre-login become unusable post-login?
11. Why does an expired `Set-Cookie` header not prove the server revoked session B?
12. Under `maximumSessions(2)`, which session is evicted and why is LRU not always "earliest login"?
13. Why is Redis session storage alone insufficient if each node maintains an in-memory registry?
14. How can you revoke a session on another device without exposing raw session IDs to the frontend?
15. Why can a scan-and-delete revoke-all miss a session created concurrently?
16. Post-revocation, why may WebSockets or in-flight requests require extra handling?
17. Why does RP logout not automatically end IdP SSO sessions or revoke issued JWTs?
18. When a browser receives `200` login HTML after `fetch`, what assertion actually verifies whether the API remains authenticated?

## 25. Summary and completion criteria

- **Multiple tabs normally share one cookie jar and session**, whereas separate browser contexts/devices use isolated cookie jars. Tests must pick the right model.
- **Session fixation** is verified by rotating A->B **and replaying old A without privileges**; comparing IDs alone is insufficient.
- **Local logout** must clear `SecurityContext` and invalidate the server session per stack; Servlet uses standard logout infrastructure, while WebFlux may need `WebSessionServerLogoutHandler` added to invalidate `WebSession`.
- **CSRF is integral to login/logout**: login/logout POSTs require tokens; old tokens may clear after authentication/logout so clients must refresh them.
- **Other tabs do not automatically lose stale DOM**: the server rejects new requests while UIs use `no-store`, revalidation, and optional `BroadcastChannel` to hide private data promptly. Never treat JS events as authorization boundaries.
- **Logging out another device / revoke-all is an app feature**, not a default effect of `POST /logout`. It requires indexed sessions, ownership/CSRF/step-up, server-side revocation, and audit logging.
- **Concurrent limits**: Servlet uses `SessionRegistry`/`maximumSessions`; WebFlux 6.3+ uses `ReactiveSessionRegistry`/`SessionLimit`. In-memory registries never auto-sync across pods even with shared Redis stores.
- **Remember non-HTTP-browser sessions**: OIDC IdP SSO, JWT/refresh tokens, WebSockets/SSE, and in-flight requests need dedicated policies when full revocation is the goal.
- **Multi-layered testing**: JUnit/`MockMvc`/`WebTestClient` for filters and session lifecycles, HTTP servers with two cookie jars for old-ID replay, Playwright for tab/device UX, and cluster tests for store/registry consistency.
- **Never log secrets**: raw `Cookie`/`Set-Cookie`, CSRF tokens, session IDs, OAuth codes/`state`, and JWT/access/refresh tokens. Emit booleans and redacted reason codes.

### Release checklist

| Criterion | Required evidence |
| --- | --- |
| Login creates proper `Authentication` and rotates ID from A | A->B integration + A replay. |
| Local logout leaves ID B without privilege | HTTP old-ID replay, not cookie deletion alone. |
| Tab B loses server privilege when A logs out | Same-context Playwright + reload/API check. |
| Multi-device local logout matches scope | Two-context Playwright + policy-aligned expectations. |
| Revoke-all works accurately if offered | M1 blocked on another node; ownership/CSRF tests pass. |
| CSRF tokens refresh across login/logout | Browser/form + `GET /csrf`, `no-store`. |
| UI avoids exposing private data on bfcache/account switch | `pageshow`/visibility tests + cache isolation. |
| Concurrency policy chosen and actually tested | A/B/C logins across three cookie jars, evict/reject verified. |
| Multi-node Redis/JDBC shows no obvious ghost sessions | 2+ pod tests, TTL events, indexing, race tests. |
| OAuth2/JWT/WebSocket revocation scope documented | Separate integration/threat models. |
| Zero credentials in logs and CI artifacts | Redaction review and safe failure assertions. |

If any item lacks evidence, the honest verdict is **"unverified,"** not "secure" simply because the security DSL is configured. Domain Content QA/refactoring happens in a dedicated pass outside STEP_4 article saving.

## Official references

- [Spring Security — Servlet: Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Servlet: Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [Spring Security — Servlet: CSRF Protection, SPA and Login/Logout](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Servlet: Setting Up MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Servlet: Testing with CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
- [Spring Security — SecurityMockMvcRequestBuilders: formLogin and logout](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestBuilders.html)
- [Spring Security — Servlet: SessionRegistryImpl](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionRegistryImpl.html)
- [Spring Security — Servlet: HttpSessionEventPublisher](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/session/HttpSessionEventPublisher.html)
- [Spring Security — Reactive: Logout and WebSessionServerLogoutHandler](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html)
- [Spring Security — Reactive: CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Reactive: Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
- [Spring Security — Reactive: Concurrent Sessions Control](https://docs.spring.io/spring-security/reference/reactive/authentication/concurrent-sessions-control.html)
- [Spring Security — ReactiveSessionRegistry API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/ReactiveSessionRegistry.html)
- [Spring Security — WebSessionServerSecurityContextRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/context/WebSessionServerSecurityContextRepository.html)
- [Spring Session — API: SessionRepository and FindByIndexNameSessionRepository](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session — Common Configurations](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Session — SpringSessionBackedSessionRegistry](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html)
- [Spring Session — SpringSessionBackedReactiveSessionRegistry](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedReactiveSessionRegistry.html)
- [Spring Framework — CookieWebSessionIdResolver](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [MDN — Set-Cookie: Secure, HttpOnly, SameSite, Domain and Path](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Broadcast Channel API](https://developer.mozilla.org/en-US/docs/Web/API/Broadcast_Channel_API)
- [MDN — Window pageshow event and bfcache](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event)
- [Playwright — BrowserContext API](https://playwright.dev/docs/api/class-browsercontext)
- [Playwright — Authentication and Browser Contexts](https://playwright.dev/docs/auth)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
