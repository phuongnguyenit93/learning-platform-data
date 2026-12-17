# Session Fixation, Session Reuse, and Session Invalidation

## Lesson Objectives

When a user logs in successfully, an application typically creates or upgrades an **authenticated session**. From that point on, the browser attaches a session cookie to subsequent requests. If the application fails to change the session identifier when transitioning from unauthenticated to authenticated state, **session fixation** can allow a previously known identifier to become a privileged identifier. If the session is not genuinely invalidated upon logout, old requests may continue to be accepted. Across SPAs, SSO, load balancers, and token-based APIs, verification easily fails when checking only the UI or a single HTTP response.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. Following the module approach, **SAST** uses tools such as **Semgrep** and **CodeQL** to inspect code and configuration, while **DAST** with **ZAP** observes running application behavior. Together they uncover authentication and session flaws, verify false positives, document untested areas, and integrate regression tests into CI/CD.

After this lesson, you will be able to:

1. Explain **session fixation**, **session hijacking**, **valid session reuse**, **session replay**, and **failure to invalidate sessions on logout** without conflating them.
2. Describe the **anonymous → authenticated → elevated privilege → logout/expiry** lifecycle and where identifiers must change or privileges must be revoked.
3. Analyze session cookies, `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and browser state.
4. Build a test matrix covering **pre/post-login, post-privilege-elevation, post-logout, expiration, multiple tabs, and multiple devices** on authorized test accounts.
5. Read Java/Spring Security examples, verify within scope using browsers/ZAP, add unit/integration tests, and recognize Semgrep/CodeQL limits.
6. Assess differences among **server-side sessions**, **JWT access tokens**, **refresh tokens**, and **SSO logout**; design evidence-backed CI/CD quality gates.

> **Safety scope:** Practice strictly on staging or authorized environments using tester-owned accounts and sessions. Never use another person's cookies, tokens, session URLs, or identity; never attempt to force a real user's browser to accept a known session. Values and HTTP messages in this lesson are **synthetic and redacted**.

## 1. What Is a “Session” in a Web Application?

A **session** represents continuous state across multiple HTTP requests. In the traditional model, the browser holds a **session identifier** in a cookie; the server stores corresponding state such as authenticated user ID, roles, activity timestamps, and security metadata.

Normal flow example:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Web app / Security middleware
    participant D as Session store
    B->>S: GET /login
    S->>D: May create anonymous session
    S-->>B: Login page (+ session cookie if needed)
    B->>S: POST /login with test credentials and valid CSRF
    S->>S: Verify credentials
    S->>D: Rotate session ID / establish authenticated state
    S-->>B: Set-Cookie post-authentication session ID
    B->>S: GET /account (session cookie)
    S->>D: Resolve session and user permissions
    S-->>B: Authorized data
~~~

Not every application creates anonymous sessions, uses cookies, or stores sessions in server memory. Some use bearer tokens/JWTs, reverse proxy sessions, or an identity provider (IdP). When verifying, **identify the active architecture** rather than making assumptions.

### 1.1. Session ID, Cookie, and Session Data Are Distinct

| Component | Meaning | Typical Location |
| --- | --- | --- |
| **Session identifier** | Secret-bearing value used to look up session state | Cookie such as `JSESSIONID` or app cookie |
| **Session record** | Auth info, roles, and session metadata | Server memory, Redis, database, managed session service |
| **Cookie** | Browser mechanism storing and auto-sending values per host/path/policy | Browser cookie jar |
| **Access token** | API credential per OAuth/bearer/JWT contract | Memory or designed storage channel; not automatically a session cookie |
| **Refresh token** | Credential used to obtain new access tokens with its own lifecycle | Client/server channel designed for protection and revocation |
| **CSRF token** | Prevents forged requests abusing auto-attached credentials | Dedicated form/header/cookie; distinct from session ID |

**The session ID itself is a secret credential** in many architectures. A long random ID offers little protection if leaked or still accepted beyond its allowed lifetime and privilege scope.

### 1.2. What Counts as Normal “Session Reuse”?

A browser sending the **same session cookie across multiple requests** while logged in is usually **by design**. The dangerous situations are not “the cookie appeared twice,” but rather:

- An ID existing prior to user login continues representing a **privileged** session without rotating at the anti-fixation boundary.
- A session credential becomes known to an unauthorized party and can **access resources as another user**.
- A revoked or expired cookie/token still grants access to protected resources.
- A session undergoes privilege elevation while its ID and security state go unmanaged.
- The server fails to revoke session rights even after the UI displays “Logged out successfully.”

Therefore, **define expected state transitions** before flagging a defect.

## 2. Session Fixation: When a Pre-Login Identifier Becomes Privileged

### 2.1. Conceptual Mechanism

**Session fixation** occurs when a system allows a session identifier known or fixed **before the victim authenticates** to remain valid for the **authenticated** state. Whoever knows that identifier may gain access to the elevated session if other conditions permit.

Conceptual model:

~~~mermaid
flowchart TD
    A["Unauthenticated state, session ID S0"] --> B["User completes valid login"]
    B --> C{"Does app rotate session ID?"}
    C -->|Yes: S0 to S1| D["S1 holds authenticated rights; S0 grants no logged-in access"]
    C -->|No: remains S0| E["S0 becomes the privileged session"]
    E --> F["Fixation risk if S0 was known/controlled pre-login"]
    D --> G["Verify state, invalidation, and post-transition permissions"]
~~~

This is a **risk analysis diagram**, not instructions for forcing an ID onto another person's browser. In authorized test environments, compare only state and identifiers of **your own test session**.

### 2.2. Conditions for Accurate Evaluation

Do not merely look for a pre-login cookie. Verify:

1. Does the app issue a **pre-login session ID**?
2. Does it **rotate the identifier** upon successful authentication, if the framework uses server-side sessions exposed to fixation?
3. If rotated, does the old ID lose **authenticated** rights (becoming anonymous or invalid)?
4. If not rotated, are there **proven independent compensating controls** matching the architecture?
5. Is there any way another party could learn or set the ID prior to auth? Dangerous exploitation tests are unnecessary to begin reviewing this.
6. Under SSO or custom filters, which layer **establishes authentication** and which handles rotation?

In typical cookie-session designs, **changing the session ID after login** is standard practice. Relying solely on `Secure`, `HttpOnly`, or long UUIDs **does not replace rotation** at the authentication boundary.

### 2.3. Distinguishing Fixation, Hijacking, and Replay

| Situation | Primary Mechanism | Priority Verification |
| --- | --- | --- |
| **Session fixation** | Known/preset ID persists as privileged session post-login | Rotation at auth boundary; old ID inherits no privileges |
| **Session hijacking** | Valid active session credential is stolen/leaked | Transport/storage protection, abuse detection, revocability |
| **Session replay** | An old credential or message is resubmitted | Credential lifecycle, revocation, nonces if required by contract, server state |
| **Session not invalidated** | Logout/timeout/revoke fails to terminate rights on server | Session store, logout workflow, and post-logout requests |
| **Concurrent sessions** | Multiple separate sessions for one user | Device/session limit policy and targeted revocation |
| **Session renewal** | ID rotated to shorten exposure window per policy | App stability, old ID invalidation, timestamps, current permissions |

**Reusing one session ID across multiple requests by the same user is not a “replay vulnerability.”** Many systems intentionally allow one session across multiple tabs. Evaluate against policy and permission boundaries.

## 3. Session Lifecycle and Milestones Requiring Identifier Review

### 3.1. Typical State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous: Open app
    Anonymous --> Authenticated: Successful login + rotate/bind ID
    Anonymous --> Anonymous: Failed login, no privileges granted
    Authenticated --> Elevated: Step-up MFA / privilege elevation
    Elevated --> Authenticated: Privilege downgrade per policy
    Authenticated --> LoggedOut: Server-side logout
    Elevated --> LoggedOut: Server-side logout
    Authenticated --> Expired: Idle/absolute timeout
    Elevated --> Expired: Idle/absolute timeout
    LoggedOut --> [*]
    Expired --> [*]
~~~

This is a general model; real apps may include **reauthentication**, password resets, device revocation, session transfers, or IdP callbacks. Every privilege transition needs an **explicit policy**.

### 3.2. Successful Login

A cookie/session application should:

- Verify credentials and MFA when required.
- **Rotate/change the session ID** at the transition from anonymous to authenticated, per framework support.
- Ensure the old ID **never grants authenticated access**.
- Carry over only genuinely needed anonymous state (such as a shopping cart) safely, without copying questionable privileges or flags.
- Issue the new cookie with properly scoped security attributes.
- Log security metadata per policy without recording raw session IDs.

On failed login, grant no authenticated session. Keeping an anonymous session for UX is a separate state.

### 3.3. Privilege Elevation and Step-Up Authentication

A logged-in user may elevate privileges after MFA or extra verification to perform sensitive tasks. Review:

1. Does the **privilege elevation** boundary require rotating the ID or rebinding the session?
2. Are elevated permissions time-boxed, action-scoped, or resource-scoped?
3. Are old and new privileges recorded in trusted server state?
4. When the step-up window expires, are elevated rights cleanly revoked?
5. Does logout, password change, or device revocation also terminate elevated rights?

Not every role/permission change requires cookie rotation under one universal rule; however, **retaining a previously known ID across elevation** can extend exposure if unmanaged.

### 3.4. Idle Timeout, Absolute Timeout, and Logout

| Event | Meaning | Security Expectation |
| --- | --- | --- |
| **Idle timeout** | Session inactive for configured duration | Server rejects authenticated access once expired |
| **Absolute timeout** | Session expires after total lifetime regardless of activity | Cannot be extended indefinitely by continuous requests |
| **Manual logout** | User explicitly ends session | Server terminates target session's rights; client clears credentials per design |
| **Session renewal** | Rotates ID or issues fresh credential while active | Old session never retains rights outside policy |
| **Admin/device revoke** | Owner revokes a session or device | Selected sessions lose access, noting documented propagation delay if any |
| **Password/credential change** | Login secret updated | Enforce policy on revoking other sessions; do not assume identical behavior across apps |

A **session-only** cookie lacking `Expires`/`Max-Age` does not guarantee “closing the tab logs out.” Browsers support **session restore**, and tabs share cookies; server timeouts and revocation remain the trustworthy security boundary.

## 4. Session Cookies and Browser Attributes to Inspect

### 4.1. Illustrative `Set-Cookie` Response

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"status":"authenticated"}
~~~

This is a **synthetic example**, not a real cookie. The `__Host-` prefix imposes specific requirements: it must be set over HTTPS, include `Secure`, `Path=/`, and **no `Domain`**; supporting browsers enforce these constraints. Real cookie names and paths vary by application.

### 4.2. Purpose of Each Attribute

| Attribute | Role | Limitations to Remember |
| --- | --- | --- |
| `Secure` | Sends cookie only over HTTPS per browser rules | Does not rotate IDs or invalidate them after logout |
| `HttpOnly` | Standard JavaScript cannot read cookie directly | Browsers still attach cookies to requests; does not replace CSRF protection |
| `SameSite=Lax/Strict/None` | Governs certain cross-site cookie attachment scenarios | Does not solve fixation, XSS, all CSRF vectors, or server permissions |
| `Domain` | Specifies domain and subdomains receiving cookie | Expanding domain widens attack surface; assess subdomain compromise risk |
| `Path` | Restricts request path sending cookie | **Not** a trustworthy authorization boundary between same-origin apps |
| `Max-Age` / `Expires` | Client-side cookie lifetime | Server must enforce session limits independently; client holding cookie does not mean session is valid |
| `__Host-` prefix | Binds cookie to no `Domain`, `Path=/`, and `Secure` | Effective only where enforced by browser; does not grant/revoke sessions |
| `SameSite=None; Secure` | Often needed for valid cross-site flows | Broadens cookie-sending contexts; evaluate CSRF and threat model |

**`SameSite` differs from “same origin.”** Some subdomains count as the same site under site rules while still representing critical trust boundaries; never use `SameSite` to assume all subdomains are trusted.

### 4.3. `Domain`, `Path`, and Duplicate Cookie Names

Cookies can share the **same name with different `Domain` or `Path`**. Therefore:

- In DevTools or ZAP, record **cookie name, domain, path, and attributes** (never raw values).
- Confirm which cookie the server actually treats as the session credential.
- Never assume “`SESSION` cookie deleted” if another same-named cookie exists under a different scope.
- Never treat `Path=/admin` as authorization for admin APIs; the server must enforce permissions.
- Avoid setting a broad `Domain=.example.test` when host-only cookies suffice.

Investigating cookie conflicts requires owner involvement, particularly when reverse proxies rewrite cookie names or multiple apps share a domain.

### 4.4. Are Cookies Safe Based Solely on Headers?

**You cannot conclude safety from `Set-Cookie` alone.** Well-configured headers do not prove:

- The ID rotates at login or privilege elevation.
- The old ID loses access after rotation.
- The session store properly revokes sessions on logout.
- Browsers cannot leak credentials via XSS or other storage.
- APIs/workers enforce permissions on every request.

Headers are **one piece of evidence** to combine with runtime behavior and code inspection.

## 5. What Actions Constitute “Session Invalidation”?

### 5.1. Frontend Logout vs. Server-Side Invalidation

~~~mermaid
sequenceDiagram
    participant B as Test Browser
    participant A as Application
    participant R as Session store
    B->>A: POST /logout (credential + CSRF per policy)
    A->>R: Invalidate current session / auth state
    R-->>A: Confirm state change
    A-->>B: Set-Cookie clearing matching cookie + redirect
    B->>A: GET /account with old credential (authorized test)
    A->>R: Look up old credential/session
    R-->>A: No active privileged session
    A-->>B: 401/login redirect/403 per contract, leaking no data
~~~

An SPA navigating back to the login screen or clearing an `isLoggedIn` flag **is insufficient**. If the server still accepts the old cookie/token on protected API calls, logout fails user revocation expectations.

### 5.2. Browser Cookie Deletion and Server Invalidation Are Two Layers

- **Server-side:** invalidate the session record, clear principal/authorization context, and propagate to distributed session stores where needed.
- **Client-side:** send `Set-Cookie` clearing the matching cookie, or clear memory/storage credentials per design.
- **Authorization:** subsequent requests must re-evaluate session state rather than trusting a stale gateway cache.
- **UX:** update UI and redirect cleanly, without mistaking UX for a security property.
- **Audit:** record logout/revocation events with timestamp and opaque event ID, never secrets.

**`HttpOnly` cookies cannot be reliably deleted solely by JavaScript**, because scripts normally cannot read or modify `HttpOnly` cookies. The server should emit a matching deletion `Set-Cookie` and execute **server-side invalidation**.

### 5.3. Cookie Deletion Must Match Name, `Domain`, and `Path`

Example cookie deletion header:

~~~http
HTTP/1.1 204 No Content
Set-Cookie: JSESSIONID=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

This is a **template** for a host-only cookie at `Path=/`. If the original cookie used a different `Domain` or `Path`, deletion must target that exact scope. `Secure`/`SameSite` should match configuration, while **name + domain + path** are essential to target the right cookie.

If the cookie disappears from the browser yet the server still accepts a replayed copy, that is a **server-side revocation gap**. Conversely, if the cookie lingers in DevTools while the server rejects every authenticated request using it, that is a client cleanup/UX issue, not proof of active privileges.

### 5.4. Single-Device vs. All-Device Logout

Distinguish two behaviors:

1. **Logout current session:** invalidates only the session used on this browser/device.
2. **Logout all sessions / revoke other devices:** invalidates all or selected sessions/tokens belonging to the account, per policy.

A user logging out on a laptop while staying logged in on a phone **can be completely valid** if policy promises only current-session logout. Do not file a defect unless policy requires global logout. Conversely, if the UI promises “Log out of all devices,” verify **other sessions** using test accounts and corresponding revocation mechanisms.

### 5.5. Logout Does Not Immediately Erase Every Visual Trace

After logout, clicking **Back** may display an older page from **browser cache or back-forward cache**. Evaluate:

- Does sensitive data remain visible against policy on shared devices?
- If the page sends a **new request** to an API, does the server reject the old session?
- Do sensitive responses carry proper `Cache-Control`/caching headers?
- Do Service Workers or client caches retain data not cleared per contract?

Never conclude “logout failed to invalidate the session” **solely because Back displays a cached snapshot of the UI**. That may be a separate caching/privacy issue; proving server invalidation requires sending fresh post-logout requests on a test fixture.

## 6. Session Reuse, Multiple Tabs, Multiple Devices, and Revocation Boundaries

### 6.1. Multiple Tabs in the Same Browser Profile

Two tabs on the same origin normally share one cookie jar. Thus:

- Logging out in Tab A generally causes new requests from Tab B to **lose access** when server invalidation works.
- Tab B may still hold old data in memory/DOM; refreshing/fetching or syncing logout across tabs depends on policy.
- Tab B continuing to display an old table does not prove the server still honors the session.
- Cross-tab events like `BroadcastChannel` improve UX sync; **they are not a security boundary replacing the server**.

### 6.2. Multiple Browsers or Devices

Browsers A and B logged in separately normally receive **two distinct session IDs**. Logging out on A leaves B active per contract. For “single active session” policies, the app must manage a session registry/store and reliably terminate prior sessions, especially across multi-node clusters.

Do not forbid concurrent sessions by default: many products require multi-device support, trusted devices, or independent sessions. Verification must follow product policy.

### 6.3. Distributed Session Stores and Race Conditions

Across multiple app nodes and Redis/database session stores:

- Is invalidation visible immediately across **all nodes**?
- Can gateway/service auth caches keep trusting old credentials for a window?
- Can clock skew or concurrent in-flight requests overlap with logout?
- Are session renewal/ID rotation operations **atomic or consistent** per framework support?
- Does restarting a node lose or improperly restore session state?

A request **accepted prior to logout** may finish after logout. This is a **race condition** requiring policy definition; you cannot retroactively roll back an already committed transaction, yet **new requests arriving after revocation** must not receive privileges outside policy.

### 6.4. Auth Caching at API Gateways

If a gateway caches auth verification results, there may be **revocation propagation delay**. For sensitive actions, assess:

- Cache TTL and invalidation mechanisms.
- Acceptable delay window per contract.
- Reuse exposure of revoked sessions during that window.
- Whether cache keys bind tightly to user/tenant/permissions and token.

Never claim logout is “instantaneous across all components” if the architecture carries a documented propagation delay. Conversely, delay is unacceptable if policy mandates immediate revocation.

## 7. Access Tokens/JWTs and Refresh Tokens: Logout Means Something Different

### 7.1. Server Sessions vs. Stateless Access Tokens

| Property | Server-Side Session ID | JWT / Bearer Access Token |
| --- | --- | --- |
| Authorization lookup | Server resolves reference to session record | Token carries signed, verified claims; may combine with server checks |
| Per-credential revocation | Typically revocable via session record invalidation | Self-contained tokens stay usable until `exp` unless denylist/introspection/key revocation exists |
| Rotation | Change/renew session ID via session management | Issue new token; old-token policy varies by system |
| Client storage | Usually session cookie | Header attached explicitly by JS/client, or cookie per architecture |
| CSRF risk | Applies when browsers auto-send auth cookies | Depends on whether browser auto-attaches credential |
| Exposure risk | Anyone holding valid session ID may impersonate user | Anyone holding valid bearer token may impersonate bearer |

**A cryptographically valid JWT signature does not mean it has not been revoked**, unless the system checks revocation explicitly. An SPA “logging out” by deleting a token from memory may leave issued access tokens valid at the API.

### 7.2. Access Token Expiration and Refresh Token Revocation

A common design:

1. Access tokens carry a **short TTL** and are verified for signature, issuer, audience, expiry, and claims.
2. Refresh tokens are protected, **revocable**, and optionally rotated per policy.
3. On logout, the client deletes its credentials; the authorization server or backend **revokes the refresh token/session**.
4. Previously issued access tokens may remain valid until expiry if APIs perform **stateless validation** without revocation checks.
5. If “immediate logout” across all access tokens is required, the architecture needs an explicit revocation mechanism rather than client-side deletion alone.

Never flag a “logout vulnerability” just because an old access token still works **within its documented TTL** if policy accepts that trade-off with compensating controls. However, if the product guarantees “instant revocation” or accepts tokens **past `exp`**, raise a separate finding.

### 7.3. Refresh Token Rotation and Reuse Detection

With refresh token rotation, each refresh returns a new refresh token and invalidates the previous one. Some systems detect **reuse** of an old refresh token and revoke the entire token family per policy.

To verify safely:

- Use strictly test accounts and refresh tokens from **your own test session**.
- Verify the valid refresh flow first; never replay someone else's token.
- Distinguish **access token replay**, **refresh token reuse**, and **cookie session reuse**.
- Check error handling for missing/invalid/expired tokens per contract and redacted logs.
- Never print raw refresh tokens in fixtures, terminal logs, or CI artifacts.

## 8. SSO, OAuth/OIDC, and Multi-System Logout

### 8.1. Local Logout Is Not Necessarily IdP Logout

An **SSO**-enabled application typically maintains two session layers:

~~~mermaid
flowchart LR
    B["Browser"] --> A["App A local session"]
    B --> C["IdP / SSO session"]
    B --> D["App B local session"]
    A -. "Login federation" .-> C
    D -. "Login federation" .-> C
    A --> E["Logout A: invalidates A session"]
    C --> F["IdP logout per supported mechanism"]
    D --> G["Logout B per policy"]
~~~

Logging out of Application A may:

- Invalidate only A's **local session**.
- Redirect to **RP-initiated logout** or IdP logout if supported by the architecture.
- Use supported front-channel/back-channel logout notifications to sibling apps, each with distinct reliability/conditions.

Consequently, after logging out of A, the browser may log back in **without prompting for a password** if the IdP session remains active. This **does not prove A's local session was not destroyed**; SSO may simply have minted a **new** local session.

### 8.2. Three Test Cases to Separate

| Test Case | Target Under Inspection | Expected per Policy |
| --- | --- | --- |
| **Local logout** | App A's cookie/session at logout time | Old ID loses access inside A |
| **IdP logout** | Session at identity provider | Whether IdP forces re-authentication per contract |
| **Global/federated logout** | Apps A, B, and linked sessions | Propagation and revocation scope match design |

To prove local logout worked, **test the old session value before SSO creates a new session** and compare contexts, rather than observing only that the user landed back on the dashboard. Avoid replaying stale OAuth/OIDC callbacks: `state`, `nonce`, authorization codes, and PKCE verifiers have independent lifecycles.

### 8.3. Session Fixation at Callbacks and Authentication Filters

For custom OAuth/OIDC integrations:

- Identify the exact **point where authentication success** is written to the security context/session.
- Verify framework session fixation protection applies to the **SSO path**, not only form login.
- Verify `state` and PKCE/OIDC `nonce` per protocol; these parameters **do not replace session ID rotation**.
- Ensure an old/anonymous session cannot inherit new privileges via a custom callback handler.
- Test local logout/reauthentication on fixtures and verify old IDs differ from new sessions.

Even standard middleware requires inspecting integration config and session stores; never assume “SSO is safe” purely due to a trusted library name.

## 9. Java/Spring Security: Configuring Session Fixation and Logout

For Spring MVC apps using **HTTP sessions/cookies** and form login, prefer **Spring Security's built-in session management** over generating custom “login session IDs” or storing `authenticated=true` flags in a bespoke session.

### 9.1. Illustrative Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

This snippet illustrates **Spring Security with form login and Servlet sessions**, not a universal template for all APIs, reverse proxies, SSO setups, or Spring versions:

- On Servlet containers supporting **`changeSessionId()`**, the `changeSessionId` strategy rotates the session identifier upon successful authentication; modern Spring Security configs normally enable appropriate fixation protection by default.
- `invalidateHttpSession(true)` invalidates the associated HTTP session on logout; `clearAuthentication(true)` clears the authentication context per framework flow.
- `deleteCookies("JSESSIONID")` helps **if cookie name, path, and cookie management match**. With Spring Session, the cookie name may be `SESSION`; inspect cookie serializers, `Domain`/`Path`, and deletion behavior.
- With CSRF protection enabled, `POST /logout` is normally CSRF-protected; never switch to `GET /logout` or disable CSRF merely for test convenience.
- Never assume custom authentication filters, reverse proxies, SSO callbacks, and filter ordering **all flow through** default login handlers; test the exact deployed authentication path.

**Syntactically valid configuration alone does not prove** the session ID rotates in the browser or distributed stores invalidate across every node. Test runtime behavior.

### 9.2. Anti-Pattern: Disabling Fixation Protection

~~~java
// WARNING: configuration example disabling session fixation protection
// in an app using server-side cookie sessions.
http.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.none()));
~~~

Never use `none()` merely to keep a static session ID for brittle automation tests. If a specialized app genuinely requires an alternative strategy, back it with a threat model, review, and tests proving safety; never assume all endpoints behave identically.

### 9.3. Underlying Servlet API Mechanism

In a **custom** authentication flow on a modern Servlet container, `HttpServletRequest.changeSessionId()` rotates the current session's ID without manually copying attributes. **Conceptual** example, not a complete login handler:

~~~java
import jakarta.servlet.http.HttpServletRequest;

// Inside a reviewed custom auth path executed at the right moment:
// Only after valid authentication, before granting session privileges.
String newSessionId = request.changeSessionId();
// Never log newSessionId; never expose to clients outside the cookie mechanism.
~~~

**Do not call `changeSessionId()` a second time** if Spring Security already handles rotation; intervening at the wrong moment can desynchronize sessions, CSRF tokens, session registries, or concurrent requests. This example explains the underlying primitive, not a recommendation to replace standard security middleware.

### 9.4. Session Timeout and Concurrent Sessions

Systems normally need:

- **Idle timeout** enforced by the server/session store, not solely a JavaScript timer.
- **Absolute lifetime** if the threat model requires capping total session duration.
- Clear **multi-session**/device policies tested when a user logs in a second time.
- Admin or owner-triggered session revocation synced across distributed session stores.
- Session expiration handling and login redirects that do not leak stale content.

Spring Security supports concurrent session controls in matching configurations, though behavior depends on **`SessionRegistry`, `HttpSession` events, Spring Session, and cluster architecture**. Never impose a single-session cap just because it sounds “more secure” when the product requires multiple devices; equally, never claim limits work without running multi-session tests.

### 9.5. Cookie Configuration in Spring Boot

Supported Spring Boot versions allow configuring session cookies via `server.servlet.session.cookie.*` properties. Illustrative example:

~~~yaml
# Verify support in the exact Spring Boot version in use.
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
~~~

These values suit many traditional HTTPS session-cookie apps, **yet do not replace rotation or logout invalidation**. SSO systems, cross-site OAuth callbacks, or authorized embeddings may require reviewing `SameSite`. Furthermore, TLS-terminating proxies must forward accurate scheme/HTTPS metadata to avoid broken cookies or callbacks.

## 10. Designing Verification Tests with Browsers and ZAP

**DAST** can verify cookie distribution, ID rotation, logout, and invalidation; however, **targets must be tester-owned sessions**, never real users. ZAP observes proxy requests/responses and cookies in an authorized setup, yet **cannot deduce** login, multi-device, or global logout policies on its own.

### 10.1. Pre-Engagement Preparation

Verify **Rules of Engagement (ROE)**:

- Authorized hosts/origins, staging environment, time windows, URLs, and roles.
- Assigned test accounts and login/MFA/SSO methods.
- Read-only actions plus permitted login/logout requests; rate limits.
- Number of browser profiles, session stores, or cluster nodes if testing multi-node behavior.
- Error handling, reporting, log redaction, and incident contacts.
- Plan to revoke test sessions/credentials after each scenario.

Never run brute force, try guessing other users' session IDs, inject cookies into unauthorized browsers, or test against production without explicit isolated authorization.

### 10.2. Isolating Checks in Browser Profiles

For two independent sessions, use two separate profiles/isolated cookie jars **managed by the authorized test harness**. For two tabs in one profile, remember they share cookies and interact.

Record only metadata in reports:

~~~text
case: SF-LOGIN-ROTATE-01
test_account: fixture-user-A
browser_profile: isolated-test-profile-A
pre_auth_session_id_present: true
post_auth_session_id_present: true
session_id_changed: true
old_id_authenticated_after_login: false
cookie_flags_checked: Secure, HttpOnly, SameSite, Path
credentials_recorded: false
~~~

This is a **hypothetical sample record**, not an actual test run. Session ID values are compared **inside protected test memory**, never written to reports/logs. Do not invent “fingerprints” by hashing cookies and publishing the hashes unless policy permits; a hash remains credential-derived data.

### 10.3. Session Fixation Verification Runbook

**Step 1 — Lock preconditions.** Choose an authorized cookie-session app and login flow. Record login URL, build, role, and session store; confirm unauthenticated state.

**Step 2 — Check anonymous state.** Observe whether a pre-login session cookie exists; if absent, record it. Do not assume `JSESSIONID` must exist.

**Step 3 — Log in normally.** Use a test account; satisfy CSRF/MFA per contract. Observe `Set-Cookie` responses or framework session switching.

**Step 4 — Compare pre/post identifiers.** If a pre-login session ID existed, check whether it rotated upon authentication, **strictly within your test session**. If no anonymous ID existed, confirm a fresh credential was issued on login; never flag fixation merely because “there was nothing to rotate.”

**Step 5 — Verify old ID holds no privileges.** Under approved conditions, the harness verifies the pre-login anonymous credential **grants no authenticated access** post-login. The old ID may be rejected or remain anonymous by design; the core invariant is **zero privilege inheritance**.

**Step 6 — Verify new ID.** The post-login session must access the test account's resources within its assigned permissions. If both fail due to WAF/CSRF/session issues, test setup is invalid.

**Step 7 — Repeat across other auth paths.** If the app supports form login, OAuth/OIDC callbacks, MFA step-up, or remember-me, verify each triggers proper rotation/binding policy.

**Step 8 — Clean up and log evidence.** Log out, revoke test sessions, record pass/fail and redacted evidence references.

**Key distinction:** checking **rotation** and checking **whether the old ID holds privileges** are two separate assertions. A new `Set-Cookie` response might switch cookies for another reason without guaranteeing the server erased privileges bound to the old ID.

### 10.4. Logout and Invalidation Verification Runbook

1. **Log in normally** as a test user; verify a protected API returns authorized fixture data.
2. Capture **session context** inside the secure test harness; never print raw cookie values.
3. Execute **official logout** with a CSRF token if required.
4. Observe the logout response, `Set-Cookie`, and session state per app mechanism.
5. Issue **fresh post-logout requests** with the old credential within authorized scope; expect no privileges remaining.
6. Test a **fresh login** if needed: distinguish the new session rather than assuming “logout failed” due to SSO auto-login.
7. For global logout requirements, verify a second session in a separate test profile/device per policy.
8. Clean up fixtures, check logout audit events, and save redacted evidence.

**Never replay an old credential endlessly** to boost confidence. A small set of authorized test cases suffices; never test real user credentials or side-effecting endpoints.

### 10.5. Testing Timeouts and Token Renewal

To verify idle/absolute timeouts on staging:

- Obtain **expected timeouts** from owner-supplied policy/config.
- Separate **active** and **idle** scenarios; measure using reliable clocks.
- Confirm the server rejects new requests using expired credentials post-timeout.
- For renewal, check whether the **old ID/token loses privileges** per contract.
- Check background traffic like polling/keep-alives that may silently reset idle timers.
- For faster runs, use an **approved test-specific config**, never altering production TTLs arbitrarily.

Applications can combine **sliding expiration** (activity-extended) and **absolute expiration** (hard cap). Testing only one does not verify the entire timeout policy.

### 10.6. What ZAP Can Observe vs. What It Cannot Conclude Alone

| Browser / ZAP Observation | Useful to Verify | Insufficient Alone to Conclude |
| --- | --- | --- |
| `Set-Cookie` after login | New credential issued, cookie attributes | Old ID lost access on server |
| `Cookie` sent in request | Browser attaches credential within scope | Who owns credential or whether policy is right |
| `302` after logout | Logout flow redirects | Server session record was destroyed |
| `401`/`403` after logout | Old credential likely rejected | Rejected due to logout vs. WAF/role/CSRF |
| API returns `200` after logout | Content may still be served | Whether response is public/cache/login/fixture |
| Two tabs show differing data | UI/cache state out of sync | Server still authorizes old cookie |
| JWT carries `exp` | Token includes expiry claim | API actually enforces `exp` and revocation |

**Never compare status codes alone.** Check final URL, content type, response body/fixture, auth state, and server logs when provided by the owner.

## 11. Test Matrix: States, Actors, Expectations

### 11.1. Session Lifecycle Test Matrix

| ID | State / Condition | Expected for Cookie-Session Architecture | Required Conclusion |
| --- | --- | --- | --- |
| **ANON-01** | Unauthenticated | Protected API leaks no data | Accurate auth boundary |
| **LOGIN-01** | Successful login | Authenticated session has user's exact permissions | Positive baseline |
| **FIX-01** | Anonymous session ID exists pre-login | Old ID never becomes privileged credential; rotates per policy | Anti-fixation |
| **FIX-02** | Failed login | Grants no authenticated session | No erroneous state elevation |
| **STEPUP-01** | Privilege elevation post-MFA if present | Session/privileges updated and bound properly | Privilege transition |
| **LOGOUT-01** | Logout current session | Target session/token destroyed or revoked per contract | Server-side logout |
| **LOGOUT-02** | Fresh request with old session | Returns no protected data | No post-logout reuse |
| **RELOGIN-01** | Re-login after logout | Establishes new context; old session never restored | Fresh session boundary |
| **IDLE-01** | Idle past idle timeout | Old session loses access | Server-side enforcement |
| **ABS-01** | Past absolute timeout despite activity | Expires per policy | No infinite extension |
| **TABS-01** | Logout in Tab A of same profile | Fresh requests from Tab B lose old privileges | Cross-tab server invalidation |
| **DEVICE-01** | Logout current device | Other sessions follow policy | No confusion between local/global |
| **DEVICE-02** | Revoke all devices where supported | Selected sessions lose access | Multi-session revocation |
| **SSO-01** | Local logout on IdP-linked app | Old local ID loses access; fresh reauth distinguished | No misreading SSO auto-login |
| **JWT-01** | Delete client token / revoke refresh | Access/refresh follow TTL and policy | Avoid blind server-session assumptions |
| **SETUP-01** | WAF/CSRF/rate limit/infra blocks test | Log incomplete, never pass | Scan quality gate |

This is a **template**; tailor cases to your architecture. A system using purely stateless bearer tokens with no anonymous HTTP sessions does not apply `FIX-01` verbatim; replace it with **token issuance, binding, and revocation** tests suited to that model.

### 11.2. Difference Between Positive and Negative Assertions

Logout test example:

**Positive control:** prior to logout, the session reads a resource belonging to that test account. Otherwise login setup failed, WAF blocked it, or the fixture is missing.

**Negative control:** after logout, the same old credential **cannot read that resource** on fresh requests and causes zero out-of-scope side effects.

**Edge case:** reopening the browser or hitting Back displays stale UI. Distinguish **caching** from fresh server requests. A `200` from the login page does not mean protected resources were read.

### 11.3. Reasons Tests Mislead

| Observation | Alternate Cause to Rule Out | Handling |
| --- | --- | --- |
| No pre-login session ID | App creates sessions only post-auth | Do not auto-flag fixation |
| No `Set-Cookie` on login | Session issued by another mechanism or proxy | Cross-check framework/browser and pre/post requests |
| Old ID returns 403 | May be WAF, CSRF, or missing permission | Inspect exact request and app trace |
| Still enters dashboard post-logout | SSO minted a fresh session | Compare old local session against new session |
| Back still displays username | Browser cache/bfcache/SPA state | Issue an authorized fresh API request |
| Tab B still shows data | DOM not synced | Verify server-side request |
| App returns 429/503 during expiry test | Quota/infrastructure | Mark `TEST_INCOMPLETE`; never infer expiry |
| Two browsers get same cookie | Test harness shares cookie jar | Isolate sessions before concurrency tests |
| Token still works before `exp` | Stateless access token lacks revocation | Check documented TTL and policy |
| Old refresh token works post-rotation | Possible reuse-detection bug or test setup error | Verify contract, token family, and owner logs |

## 12. SAST: Identifying Anti-Patterns and Rule Limits

### 12.1. Semgrep Rule Signaling Disabled Session Fixation Protection

A static rule helps prioritize review where **session management defenses are disabled**. Illustrative Semgrep YAML; test against your active engine/parser version:

~~~yaml
# Review-guidance rule; matches do not automatically prove exploitability.
rules:
  - id: java-spring-session-fixation-disabled-review
    languages: [java]
    severity: WARNING
    message: >-
      none() called inside session fixation configuration.
      Review threat model, login sessions, and verify runtime behavior.
    pattern: $FIXATION.none()
~~~

This rule **can match unrelated `none()` calls outside session config**. It illustrates a **review signal**, not an optimized production rule. To harden it:

1. Scope the pattern to `sessionManagement`/`sessionFixation` per framework syntax and parser support.
2. Add a **positive fixture** for `sessionFixation(f -> f.none())` in real config.
3. Add a **negative fixture** for `sessionFixation(f -> f.changeSessionId())` and non-security `none()` methods.
4. Verify expected/actual rule tests across multiple codebases before enabling CI blocking.
5. Cross-check against **runtime rotation**; never mark TP on a pattern match alone.

### 12.2. Other Signals SAST Can Inspect

| Source / Config Signal | Hypothesis | Limitation |
| --- | --- | --- |
| `sessionFixation(... none())` | No rotation on auth if using Spring sessions | Check auth type and compensating controls |
| Custom login handler sets `authenticated` in session | May skip ID rotation or security context | Inspect full filter chain and code paths |
| Logout handler only redirects without invalidating | Server session may persist | Framework may invalidate in another filter |
| JWT logout only deletes client-side token | Old access tokens may stay valid | TTL/revocation contract decides verdict |
| Cookie `Secure`/`HttpOnly`/`SameSite` missing | Config may be weak for browser threat model | Proxy/framework may add flags at another layer |
| Session ID in URL/query | Credential exposure risk; improper tracking mode | Confirm whether app actually accepts IDs from URLs |
| Logout-all deletes only one local session | May violate global logout contract | Inspect registry/store/IdP integration |
| Missing idle/absolute timeout | Sessions may persist indefinitely | Check store TTL, gateway policies, and product requirements |

Never write a rule claiming “any logout lacking `session.invalidate()` is dangerous”: many apps handle logout in centralized filters/middleware. Conversely, calling `invalidate()` does not prove refresh tokens, sibling sessions, or IdP sessions were revoked.

### 12.3. CodeQL and Dataflow

With CodeQL, custom queries can help trace:

- **Sources:** cookies/session IDs, request parameters, or headers acting as session identifiers.
- **Authentication points:** handlers setting `Authentication`, custom filters, SSO/OIDC callbacks, remember-me.
- **Elevation points:** MFA/step-up, server-side role/permission changes.
- **Invalidation points:** session invalidation, token revocation, session registry/DB operations.
- **Dangerous sinks:** writing IDs into URLs, logs, redirects, or exposing tokens in responses/public traces.

However, static queries **cannot fully prove** old session IDs lose access across distributed nodes, nor understand TTLs, cookie jars, or IdP logout on their own. Ensure:

1. CodeQL **extracted** Java/Spring modules and relevant libraries.
2. Frameworks/custom wrappers are modeled accurately; never infer from method names like `rotate()`.
3. Fixtures cover both standard and error flows, especially custom auth.
4. Query tests run with FP/FN analysis; never blindly accept updated golden outputs.
5. Integration/DAST tests verify real session store behavior.

If the scanner missed key callbacks/filters, log **`COVERAGE_INCOMPLETE`**, never treating “0 findings” as zero bugs.

## 13. Integration and Regression Testing for Session Lifecycle

Manual verification confirms one build, whereas **regression tests** prevent regressions when filter chains, session stores, or frameworks change.

### 13.1. Testing Rotation Across Login

In a Spring Security Test project with **form login, user fixtures, and MockMvc**, design a test conceptually like:

~~~java
// Illustrative test fragment; requires project TestConfig, fixtures, and imports.
// Assumes test class provides MockMvc mvc and a valid test account.

MockHttpSession anonymousSession = new MockHttpSession();
String anonymousIdBeforeLogin = anonymousSession.getId();

MvcResult result = mvc.perform(post("/login")
        .session(anonymousSession)
        .with(csrf())
        .param("username", "fixture-user-A")
        .param("password", "test-secret-from-secure-fixture"))
    .andReturn();

// Verify login succeeded per contract before checking ID change.
MockHttpSession loggedInSession =
        (MockHttpSession) result.getRequest().getSession(false);

assertThat(loggedInSession).isNotNull();
assertThat(loggedInSession.getId()).isNotEqualTo(
        anonymousIdBeforeLogin);
~~~

**Implementation notes:**

- `MockHttpSession`, `MvcResult`, `post`, `csrf`, and `assertThat` require project imports/test dependencies; this fragment does not run standalone.
- **Do not compare `anonymousSession.getId()` post-login against the new ID** if the same session object's ID was mutated in place; capture `anonymousIdBeforeLogin` **before the request**.
- Assert login succeeded and the expected principal was established; an ID change on a failed login **does not prove** auth-boundary protection.
- Never hardcode **real credentials** in repositories. Replace placeholders with secure fixture secrets.
- Add an assertion that **the old ID no longer holds authenticated privileges** using a supported integration scenario; string inequality alone is insufficient.
- For SSO/custom auth, tests must exercise the **exact filter/callback** used in production, not form login alone.

### 13.2. Logout Testing Requires Two Types of Assertions

A quality test should verify:

~~~text
Given:
  user A is authenticated in server-side session S1
  GET /api/me returns user A's fixture identity

When:
  POST /logout is performed through the real security filter chain
  with valid CSRF protection if the app requires it

Then:
  S1 loses authenticated access on subsequent NEW requests
  response cookie-clearing matches configured name/path/domain
  request with S1 does not return protected fixture data
  legitimate fresh login can establish a NEW valid context

Separately:
  other device sessions follow the documented local/global policy
  browser Back/cache behavior is evaluated as a distinct concern
~~~

For server-side sessions, tests should assert **post-logout session records or auth contexts** and fresh-request behavior rather than UI redirects alone. For JWTs, replace those assertions with architecture-appropriate **token expiration/revocation/refresh** checks.

### 13.3. Testing Idle and Absolute Timeouts

In unit/integration tests, prefer **controllable test clocks** or owner-approved staging timeout overrides rather than making CI sleep for hours. Distinguish:

- Sufficient inactivity → server session loses privileges.
- Regular activity → idle timeout may extend per policy.
- Total duration exceeds absolute timeout → session expires despite activity.
- Background polling must not count as “user activity” contrary to contract.
- Refresh/re-login after expiry establishes a fresh context without reusing stale rights.

In distributed systems, run at least one integration suite against a real session store/cluster or representative equivalent; fake unit-level clocks **do not prove** Redis TTLs, gateway caches, or IdP invalidations work in deployment.

### 13.4. Testing Multiple Sessions and Selective Revocation

Suppose user A logs into profiles P1 and P2 (two independent sessions):

| Case | Event | P1 | P2 |
| --- | --- | --- | --- |
| MULTI-BASE | Both just logged in | Allowed | Allowed if policy permits multiple sessions |
| LOCAL-LOGOUT | Logout on P1 | No longer privileged | Remains privileged per local policy |
| GLOBAL-REVOKE | User selects logout all devices | No longer privileged | No longer privileged when policy requires |
| SESSION-LIMIT | P2 logs in with max-1-session cap | Terminates old session or blocks new login per policy | Per policy |
| ROLE-REVOKE | User has a permission revoked | Cannot perform old out-of-privilege action | Cannot perform old out-of-privilege action |

If policy does not support global logout, **do not invent a mandatory test** failing because P2 stayed logged in. If policy promises “revoke all devices” yet a session keeps working, inspect session registries, token stores, IdPs, and API gateways.

## 14. Classifying TP, FP, FN, and Invalid Test States

### 14.1. Evidence-Based Verdict Table

| Observation | Appropriate Candidate Label | Verification Requirement |
| --- | --- | --- |
| Pre-login anonymous ID retains authenticated access post-login | **Suspected TP session fixation** in matching architecture | Verify auth boundary, old ID, and policy |
| `Set-Cookie` changed yet old ID still grants access | **Possible ongoing risk** | Inspect session store and fresh request with old ID |
| Cookie persists across multiple logged-in requests | **Normal behavior** | Do not flag merely because ID does not change per request |
| Logout updates UI only; old credential calls protected APIs | **Suspected TP broken invalidation** | Rule out SSO re-login, caching, and public endpoints |
| Browser Back renders previously viewed page | **Cache/privacy or UX concern**, not automatic session reuse | Issue fresh server request and inspect cache policy |
| Old stateless JWT works before `exp` despite local logout | **Depends on revocation contract** | Check TTL, token type, user expectation, compensating controls |
| WAF 403 blocks request with old session | **`NOT_EVALUATED`** | Server invalidation unproven |
| SAST flags `none()` on non-session API | **Heuristic rule FP** | Check AST/types and Spring config |
| Scanner misses custom SSO callback | **Coverage/model gap**, potential FN relative to rule scope | Add fixture and expand model |
| Session registry/store untested on cluster | **`NEEDS_INVESTIGATION`** | Assign owner, environment, and scenario |
| Revoked session allowed past contract by backend cache | **Suspected TP revocation inconsistency** | Compare timestamps, cache TTL, and policy |

A **security finding** is a proven deviation from policy. A **scan error** (expired session, wrong dynamic token, WAF block, TLS failure) is a **setup/coverage failure**, never a true negative simply because reproduction failed.

### 14.2. Learning from FP/FN to Improve Rules

A Semgrep rule matching `sessionFixation.none()` can produce:

- **FP** if `none()` belongs to a non-session DSL.
- **FN** if fixation protection is disabled in another config file, custom auth flow, or unmodeled library.
- **Coverage gap** if Java sources were ignored or the parser errored.

Remediation cycle:

1. Record finding/scan ID, commit, rule version, and session architecture.
2. Verify login/logout mechanics in code and runtime tests.
3. For **TP**, fix code/config and add positive bug regression tests.
4. For **FP**, refine rule context/model and add negative fixtures.
5. For **FN**, add positive fixtures for missed variants and extend rules/models within engine capabilities.
6. Keep unproven cases as **`NEEDS_INVESTIGATION`**; never force every outcome into TP/FP.
7. Compare old/new rule versions on the same fixture suite, tracking scan time and scope.

Never make a heuristic rule a blocking CI gate before achieving suitable precision and review.

### 14.3. Redacted Verification Record Template

~~~yaml
# Hypothetical template, not a ZAP configuration.
session_validation:
  id: "BROWSER-SESSION-007"
  environment: "authorized-staging"
  app_commit: "abc1234"
  auth_architecture: "server-side-session-cookie"
  role: "fixture-user-A"
  test_case: "LOGOUT-02"
  session_id_values_stored: false
  baseline:
    authenticated_api_access: "PASS"
  action:
    logout_method: "POST"
    csrf_applied: true
  observation:
    prior_session_authorized_after_logout: false
    app_response_verified: true
    sso_reauthentication_excluded: true
  verdict: "PASS_FOR_THIS_TEST_CASE"
  coverage_note: "other devices not tested"
  evidence_ref: "REDACTED-TEST-RUN-007"
  reviewer: "AppSec + application owner"
  cleanup: "test session revoked"
~~~

**Values above are illustrative**, not a verified finding on a real system. In real reports, mark `PASS` only after evidence is gathered; never log raw cookies/tokens, authorization headers, refresh tokens, session store secrets, or PII payloads.

## 15. Integrating Session Checks into CI/CD

A robust system uses **multiple verification layers**, never delegating everything solely to ZAP or one SAST rule.

### 15.1. Typical Pipeline

~~~mermaid
flowchart TD
    A["PR modifying auth/session/logout/token policy"] --> B["SAST: Spring filters, cookie config, unsafe token flows"]
    B --> C["Unit tests: auth boundaries and policies"]
    C --> D["Integration tests: ID rotation, logout, timeout, revoke"]
    D --> E{"Positive + negative tests pass?"}
    E -->|No| F["Block merge; triage setup or security regression"]
    E -->|Yes| G["Deploy exact staging build with test accounts"]
    G --> H["Scoped ZAP/browser DAST"]
    H --> I{"Baseline, session, and scope valid?"}
    I -->|No| J["TEST_INCOMPLETE; do not infer safety"]
    I -->|Yes| K["Review findings, cache/SSO diffs, redacted evidence"]
    K --> L["Enforce release policy, store test matrix & owner"]
    J --> L
~~~

### 15.2. Quality Gates Need Multiple Dimensions

| Dimension | Question | When to Halt / Investigate |
| --- | --- | --- |
| **Test execution quality** | Valid login? Right session/fixture? Did ZAP reach APIs? | Baseline fails; WAF/infra/CSRF/SSO setup broken |
| **Security result** | Does old ID retain access post-auth/logout? Session leak? | Tests show contract violation |
| **Coverage** | Were critical auth flows and session stores tested? | Missed SSO callbacks, cluster nodes, or JWT refresh logic |
| **Regression** | Do existing tests still pass after framework/config updates? | Broken positive/negative fixtures |
| **Governance** | Owner, approval, redaction, and cleanup present? | Missing authorization, rollback plan, or leaked secrets |

A ZAP job completing with **0 findings** might only prove it scanned the login page. Conversely, integration tests passing on one node do not prove logout propagates across an entire cluster.

### 15.3. Conceptual Pipeline Policy

~~~yaml
# Conceptual schema, not an executable ZAP/Spring config file.
session_security_gate:
  environment: "authorized-staging"
  require_valid_authentication_baseline: true
  check_session_rotation_on_authentication: true
  check_old_session_unauthorized_after_login: true
  check_old_session_unauthorized_after_logout: true
  check_timeouts_per_application_policy: true
  check_global_revocation_if_feature_exists: true
  check_token_revocation_according_to_architecture: true
  fail_on_critical_coverage_gap: true
  store_raw_session_tokens: false
  require_owner_review_for_exceptions: true
~~~

Fields represent **governance expectations**. Implement them with real test frameworks, environment variables, secret stores, and app integrations—never copy this YAML into ZAP expecting checks to run automatically.

### 15.4. Measuring Coverage Against Planned Scope

Suppose 12 test cases are approved:

| Category | Test Cases |
| --- | ---: |
| Executed with valid preconditions and verdict | 8 |
| Login/session setup failure | 1 |
| Blocked by WAF/rate limit/infra | 1 |
| Missing environment for SSO/global logout | 1 |
| Out-of-scope device test | 1 |
| **Total** | **12** |

The **valid execution coverage** across the planned set is:

\[
\frac{8}{12}\times 100\%\approx 66{,}7\%.
\]

These numbers are **illustrative**. Even if all 8 evaluated cases show no bugs, never report “all sessions are secure”: 4 cases remain unevaluated and the test suite may not cover every protocol or device.

Beyond counts, record **gap risk**. One unexecuted “old ID retains privileges after logout” case outweighs several low-risk cookie-flag checks.

### 15.5. Versions and Rollback

When upgrading Spring Security, Spring Session, browser automation, ZAP, or gateways:

- Re-run login/logout/SSO fixtures and distributed session store tests.
- Record versions of session strategies, cookie serializers, and IdP integrations.
- Check for behavioral shifts in cookie flags, `SameSite`, CSRF handlers, or session ID policies.
- Compare identical code/builds while configurations are active.
- Maintain a rollback/incident playbook in case users are logged out en masse or old sessions fail to revoke.

Never blindly “update expected outcomes” when tests change post-upgrade; determine whether it is an **intentional change, security regression, or environment defect**.

## 16. Practice Scenarios

### Scenario A — Pre- and Post-Login Cookies Are Identical

A Java app uses `JSESSIONID`. On a staging test account, the exact same cookie value appears on the login page and after login, and the server session record switches to authenticated. No other rotation logic is found.

**Question:** Can you immediately conclude an exploitable vulnerability? What is next?

**Guidance:** This is a **strong concern regarding session fixation protection** in a server-side session model. Inspect security filters/session strategy, verify whether the old ID inherits privileges, and evaluate whether a pre-login ID can be known/set under the threat model. Never attempt to force cookies onto real users or claim exploitability without evidence.

### Scenario B — Session ID Changes, Yet Old Cookie Still Accesses APIs

After login, the browser receives a new ID. In an authorized integration fixture, a request using the pre-login anonymous ID still retrieves authenticated account data.

**Question:** Is rotation sufficient?

**Guidance:** No. **The old ID must not inherit authenticated privileges.** Inspect the session store, legacy ID aliases, caches, or custom security contexts, and add a negative regression test.

### Scenario C — Logout Clears Only `localStorage`

An SPA deletes username and token from `localStorage` on Logout, yet the app API still honors an old session cookie auto-sent by the browser.

**Question:** Where is the risk?

**Guidance:** Client-side logout did not revoke server-side credentials. Implement proper server invalidation/revocation and scoped cookie deletion, plus post-logout API tests.

### Scenario D — Back Button Still Displays Invoices

After logout, hitting Back displays an old invoice page; refreshing redirects to login and the data API returns nothing.

**Question:** Did session invalidation fail?

**Guidance:** No. This is likely browser bfcache/SPA cache, requiring **privacy/caching** review against sensitive-data policy. The server appears to reject fresh requests; document both properties separately.

### Scenario E — Spring Security Uses `sessionFixation.none()`

A PR adds `none()` because legacy browser tests assumed static cookies. The web app uses login session cookies without an alternative control.

**Question:** Fix the tests or keep the config?

**Guidance:** Never weaken security to keep tests green. Restore proper session fixation protection and update tests to **verify** ID rotation and old-ID denial per contract. Audit all auth flows.

### Scenario F — JWT Remains Valid Within TTL After Logout

An app issues JWT access tokens with a 5-minute TTL and revokes refresh tokens on logout. Minutes after logout, a test request using the old access token is still accepted by the API.

**Question:** What is the verdict?

**Guidance:** Check the **access token revocation policy**. If the system commits only to revoking refresh tokens and accepts short access-token TTLs, this is by design (though risk-evaluated); if it commits to instant revocation, it is a defect. Do not conflate the two token types.

### Scenario G — SSO Re-Logs In Without Password

A user logs out of App A, clicks Login again, and immediately sees the dashboard. A test runner reports “logout broken.”

**Question:** Is that conclusion backed by sufficient evidence?

**Guidance:** Not yet. A's local session may have been destroyed while the **IdP still holds an active SSO session**, minting a fresh local session. Compare the old local credential/session context, IdP redirect flow, and logout policy rather than judging from UX alone.

### Scenario H — Logged Out in One Tab, Other Tab Still Shows Screen Data

Tab 1 logs out; Tab 2 still displays an in-memory table, yet every new fetch returns 401.

**Question:** What should be reported?

**Guidance:** Server-side invalidation appears to work; examine residual **on-screen/cached sensitive content** and cross-tab UX sync per policy. Do not claim the server keeps authorizing the session merely because the DOM has not refreshed.

### Scenario I — Two Cookies Share the Same Name with Different Paths

A system sets two `SESSION` cookies: one at `Path=/` and one at `Path=/app`. Logout clears only the first.

**Question:** What must be checked?

**Guidance:** The second cookie may still be sent to `/app`. Determine which cookie the app actually honors, precedence rules, `Domain`/`Path`, and **server-side invalidation**. Never assume the second cookie grants access without testing it.

### Scenario J — Clustered Session Store Shows Inconsistent Logout

On a two-node staging cluster, logout succeeds on Node A; a fresh request with the old test session hitting Node B occasionally still reads protected data.

**Question:** How to investigate and remediate?

**Guidance:** Inspect session store invalidation, caches, replication lag, sticky sessions, timestamps, and Node B auth context. If behavior breaches contract, log a finding and add multi-node integration regression tests. Avoid flooding servers with traffic to “force” reproduction.

### Scenario K — 403 After Logout Caused by WAF

Post-logout, a request with the old session receives 403. WAF event logs show the edge blocked the request before reaching the app.

**Question:** Can logout invalidation be marked PASS?

**Guidance:** No. This is **`NOT_EVALUATED_AT_APPLICATION`**. Arrange an authorized path to test server-side invalidation or integration tests in a standard environment—never bypass production WAFs.

## 17. Checklist for Reviewing Session Fixation, Reuse, and Logout

### Model and Scope Definition

- [ ] Established ROE, test environment, commit/build, and authorized fixture accounts.
- [ ] Distinguished server-side cookie sessions, bearer/JWTs, refresh tokens, and SSO/IdP sessions.
- [ ] Documented policies for timeouts, concurrent sessions, current/global logout, and privilege elevation.
- [ ] Kept raw cookies, access/refresh tokens, and session IDs out of tickets, logs, and fixtures.
- [ ] Isolated browser profiles/session jars to prevent mixing test users.

### Cookies and Lifecycle

- [ ] Audited `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` against the threat model.
- [ ] Avoided mistaking high-entropy cookies or `SameSite` for session fixation protection.
- [ ] Verified successful login rotates/binds credentials per architecture.
- [ ] Confirmed old anonymous IDs never escalate into authenticated credentials.
- [ ] Reviewed privilege elevation/MFA steps and post-elevation session behavior.
- [ ] Confirmed server enforces session timeouts rather than relying on frontend timers alone.
- [ ] Verified cookie deletion targets the exact name, domain/path, and framework cookie setup.

### Logout and Revocation

- [ ] Logout genuinely destroys target credential/session rights on the server.
- [ ] Fresh post-logout requests using old sessions return no protected data.
- [ ] Distinguished browser cache/bfcache from active API authorization.
- [ ] Tested local logout, logout all devices, and IdP logout per documented policy.
- [ ] Tested JWT access token and refresh token revocation/expiry separately.
- [ ] Verified multi-node session stores, gateway caches, and session registries where relevant.
- [ ] Interpreted concurrent in-flight requests and revocation lag per contract.

### SAST, DAST, and CI/CD

- [ ] Used Semgrep/CodeQL to locate relevant indicators without assuming exploitability from single patterns.
- [ ] Added positive/negative auth-boundary regression tests for every verified flaw.
- [ ] Restricted DAST/ZAP to credentials belonging to authorized test sessions.
- [ ] Avoided mistaking WAF/CSRF/rate-limit/infra errors for proven session invalidation.
- [ ] Captured pre-login/pre-logout baselines verifying actual response bodies and permissions.
- [ ] Reported scan health, coverage gaps, and security findings separately.
- [ ] Assigned owners, redacted evidence, rollback plans, and session cleanup procedures.

## Key Takeaways

**Session fixation occurs when a pre-authentication session identifier retains privileges after login; reusing the same session across valid authenticated requests is normal behavior.** Key safeguards for cookie-session web apps are **rotating/rebinding identifiers at auth boundaries**, ensuring old IDs grant no privileges, and **invalidating sessions server-side** on logout or expiration per policy. Cookie attributes `Secure`, `HttpOnly`, and `SameSite` mitigate specific vectors yet **never replace rotation, authorization, or revocation**. For JWTs and SSO, separate access tokens, refresh tokens, local sessions, and IdP sessions to understand what “logout” actually revokes. Combine code review/SAST (Semgrep, CodeQL), authorized browser/ZAP tests, and integration suites with positive–negative controls—always verifying **old credential access on fresh requests**, rather than relying on login redirects or green pipeline icons.
