# Session Fixation — Fixing a Session Identifier to Hijack Login

## 1. The Core Problem

**Session fixation** is an attack in which an attacker causes the victim's browser to use **a session identifier (session ID) that the attacker already knows or controls**, and then waits for the victim to log in. If the application keeps that same identifier when transitioning the session from **unauthenticated** to **authenticated**, the attacker can present that exact session ID to access the victim's logged-in session.

The danger lies in the **transition of the session's trust level**:

- Before login, the session ID is bound only to an unauthenticated guest state.
- After login, that same session ID becomes bound to an identity, roles, and access permissions.
- If another party already knew the ID beforehand, the application inadvertently promotes a non-secret identifier into an **account access credential**.

In token security models, a session ID is typically an **opaque bearer credential**: anyone holding the session cookie value can send it to the server to access authenticated state. This is not necessarily a **JWT**, nor is it synonymous with an **OAuth access token**, **refresh token**, or **OIDC ID token**. Still, session fixation and token theft illustrate a shared principle: **proving identity cannot rely solely on a value someone else already knows**.

Session fixation belongs to the **Threats** area of token security because it directly impacts session lifecycles, credential issuance/rotation, and authentication boundaries. The primary defense is **changing the session ID upon successful authentication or privilege elevation**, while invalidating the old ID.

> Even a long, high-entropy random session ID can be fixed if an attacker obtains **a valid server-issued ID** and makes the victim use it. High entropy prevents **guessing IDs**, not **pre-planting a known ID** into the victim's browser.

## 2. Distinguishing Session IDs from Token Types

| Artifact | Purpose | Who Typically Verifies? | Relevance to Session Fixation |
|---|---|---|---|
| **Session ID in cookie** | Looks up server-side login session or equivalent session state | Web app / BFF or session middleware | **Primary target:** ID preserved after the victim logs in |
| **JWT access token** | Authorizes client API calls per audience and permissions | Resource server | Vulnerable to theft/replay; not inherently the same as session cookie fixation |
| **Opaque access token** | Bearer credential for resource access; metadata stored or introspected | Resource server / authorization server | Must be protected from leaks/reuse; abusable if app treats a pre-planted value as an authenticated session |
| **Refresh token** | Requests new access tokens at the token endpoint | Authorization server | Theft extends access; rotation and sender-constraining address different risks than session ID rotation |
| **OIDC ID token** | Reports authentication event details to the OIDC client | OIDC relying party / client | Does not replace the application's session ID; client usually creates a local session after verifying the ID token |
| **OAuth `state` / OIDC `nonce`** | Binds authorization responses or ID tokens to login transactions | OAuth/OIDC client | Vital against login CSRF, code injection, and mix-up; does not by itself solve session cookie fixation |

Not every application maintains HTTP sessions. A stateless API accepting access tokens in the **`Authorization`** header may not face traditional session fixation. Conversely, many systems use OAuth/OIDC for login while still maintaining a **local session cookie**: that cookie must rotate whenever the session upgrades from guest to authenticated user.

## 3. How a Session Fixation Attack Unfolds

Suppose an e-commerce site creates a guest session ID **S0** before login to track a shopping cart or OAuth transaction.

1. The attacker obtains a **valid S0** issued by the application, e.g., by initiating their own guest session.
2. Through another weakness, the attacker forces the victim's browser to send **S0** to the app—such as via cookies from an untrusted subdomain, cookie injection, XSS, or the app accepting session IDs in URLs.
3. The victim visits the login page carrying cookie **S0** and authenticates successfully.
4. The server **does not rotate the session ID**; instead, it writes user info into the session record for **S0**.
5. The attacker sends **S0** from their own environment; if the system relies solely on that ID and the session remains valid, requests execute inside the victim's session.

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim Browser
    participant S as Web Application
    A->>S: Start guest session
    S-->>A: Session ID S0
    A-->>V: Pre-plant S0 via another weakness
    V->>S: Visit login page with Cookie S0
    S-->>V: Login page
    V->>S: Submit credentials with Cookie S0
    S->>S: Bug: keep S0 and attach userId to S0
    S-->>V: Login succeeds, still using S0
    A->>S: Send Cookie S0
    S-->>A: Access granted to authenticated session
~~~

Conditions for a successful attack include:

- The attacker knows or picks **an ID the server accepts**. Under strict session management, arbitrary attacker-invented strings are rejected, so the attacker may need to fetch a valid server-issued ID first.
- A path exists to make the victim actually use that ID.
- The server **fails to invalidate the old ID** upon login.
- The session ID alone suffices for the server to grant access.

Pre-planting cookies is not always feasible. Cookie attributes, page origins, browsers, domain setup, HTTPS, and how session middleware handles unfamiliar IDs all influence exploitability.

### 3.1. Minimal HTTP Example

Before login, the app issues a session cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=S0_RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

On successful login, a **vulnerable** app keeps S0:

~~~text
Before login: S0 -> {authenticated: false, cart: [...]}
After login:  S0 -> {authenticated: true, userId: "victim-42", cart: [...]}
                    ^
                    Unchanged ID; may already be known to another party
~~~

The desired behavior generates a fresh ID **S1**, delivers it only to the browser that just authenticated, and invalidates S0:

~~~http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-session=S1_NEW_RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

~~~text
Before login: S0 -> {authenticated: false, ...}

Transition:
              S0 -> INVALIDATED
              S1 -> {authenticated: true, userId: "victim-42", ...}

After login:
  Cookie S1 -> Grants access with assigned permissions
  Cookie S0 -> Rejected or treated only as a fresh independent guest session
~~~

The cookie name **`__Host-session`** illustrates the **`__Host-`** cookie prefix. Browsers supporting this prefix enforce **`Secure`**, **`Path=/`**, and **no `Domain`**, curbing a subdomain's ability to set a same-named cookie for the main host. This is a useful mitigation, yet **never replaces rotating the session ID** after login.

## 4. How Session Fixation Differs from Related Attacks

| Attack Type | What Does the Attacker Do? | Core Flaw | Key Defense |
|---|---|---|---|
| **Session fixation** | Pre-plants an ID they already know on the victim, then waits for login | Keeps same session ID across authentication boundary | Rotate session ID, invalidate old ID |
| **Session hijacking** | Steals the session ID **after** the victim has logged in | Session credential leaks and gets reused | HTTPS, cookie security, XSS prevention, session detection/revocation |
| **Session prediction** | Guesses a valid session ID | Insufficient randomness or predictable IDs | CSPRNG, high entropy, non-sequential IDs |
| **Session replay** | Resends an observed credential or request | Reusable credential not yet blocked | Validity checks, sender-constraining where applicable, proper replay detection |
| **Login CSRF / session swapping** | Tricks victim into logging into the **attacker's account** | Login flow unbound to rightful intent/session | CSRF protection, OAuth `state`, OIDC `nonce`, transaction checks |
| **OAuth authorization code injection** | Injects a code from another flow into a callback | Code/response unbound to valid transaction | `state`, PKCE, issuer identification, OIDC token validation |

Attacks can combine. For example, if an attacker fixes a **pre-auth session**, they might gain visibility into transaction data tied to that session in certain environments; therefore **`state`** alone must never be cited as proof that all session flaws are solved.

**Logout and session fixation are also distinct problems.** Rotating IDs at login protects the privilege-upgrade boundary; logout must **invalidate the session on the server**, clear cookies, and handle access/refresh tokens per policy.

## 5. How Victims Receive Attacker-Known Session IDs

### 5.1. Cookies from Untrusted Subdomains

An app running at **`app.example.test`** might use a cookie with a broad `Domain`, such as **`Domain=example.test`**. In some setups, a compromised or third-party-managed subdomain can set a parent-domain cookie. This enables **cookie tossing**: the browser sends multiple same-named cookies or a cookie planted by another origin, and server parsing behaves inconsistently.

Key considerations:

- Cookies with the same name yet different **`Domain`/`Path`** can arrive together; order is not reliable proof of issuer origin.
- The server-side **`Cookie`** header omits the original `Domain`/`Path` attributes needed to distinguish origins.
- Arbitrarily picking the first or last cookie creates inconsistencies that can be exploited.
- Use **host-only** cookies, avoid unnecessarily broad `Domain` attributes, apply the **`__Host-`** prefix where appropriate, and give each app distinct cookie names.
- Never let an untrusted subdomain dictate session credentials for a high-security application.

### 5.2. Session IDs in URLs or Client-Chosen Parameters

If an app accepts session IDs from URLs, e.g.:

~~~text
https://app.example.test/home?sid=S0
~~~

the ID can leak via browser history, logs, shared links, and some referrer paths. Attackers can also easily send victims to a URL containing a pre-set **`sid`**.

Applications should never use URL rewriting carrying session IDs for login session management. When an HTTP request presents an invalid or non-server-issued session ID, **never promote it into a valid session** simply because the client supplied it. The server must generate new IDs using a cryptographic random number generator.

### 5.3. XSS, Tampered HTTP Responses, Compromised Browsers/Devices

If an app has **XSS** or serves sensitive content over non-TLS channels, an attacker may overwrite session cookies or manipulate login flows. **`HttpOnly`** blocks standard `document.cookie` reads/writes from JavaScript, yet cannot neutralize all XSS variants: malicious scripts can still drive requests or abuse app behavior. HTTPS plus **`Secure`** protects cookies in transit, though insecure endpoints that can affect cookies must still be avoided.

Having a vulnerability that lets someone **set an ID** does not mean **session theft** always occurs immediately. The decisive condition for fixation is that the system preserves that ID when the session authenticates.

## 6. Designing a Fixation-Resistant Session Lifecycle

### 6.1. States to Model

~~~mermaid
stateDiagram-v2
    [*] --> ANONYMOUS: Issue guest session S0
    ANONYMOUS --> AUTHENTICATED: Auth succeeds, rotate S0 to S1
    ANONYMOUS --> EXPIRED: Expired or canceled
    AUTHENTICATED --> PRIVILEGED: Step-up/MFA succeeds, rotate S1 to S2
    AUTHENTICATED --> REVOKED: Logout/revocation
    PRIVILEGED --> REVOKED: Logout/revocation
    AUTHENTICATED --> EXPIRED: Idle/absolute timeout
    PRIVILEGED --> EXPIRED: Idle/absolute timeout
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

A fresh session ID must be issued **right at trust-level transitions**. Typical milestones:

1. **Successful login** upgrading from guest to authenticated session.
2. **Step-up authentication or MFA completion** when raising assurance on a previously partially authenticated session.
3. **Sensitive role/privilege elevation**, e.g., starting an admin session or switching to high-risk permissions.
4. **Account recovery / critical credential changes** when policy requires reissuing sessions, forcing re-login, or revoking prior sessions.

There is no requirement to rotate IDs on **every routine request**; doing so causes concurrency errors and unnecessary overhead. Pick **clear trust-transition milestones** and ensure the old ID cannot carry the new privilege level.

### 6.2. Safe Rotation Procedure

General flow for server-based sessions:

1. Verify login credentials or OAuth/OIDC callback results and all corresponding checks.
2. Identify the existing session and its current state.
3. **Generate a new session ID using a CSPRNG** or invoke the session framework's supported ID-rotation mechanism.
4. **Stop accepting the old session ID**; if non-sensitive data like a shopping cart should persist, copy only intentionally allowed attributes to the new session.
5. Attach the verified identity and new privilege level to the **new ID**.
6. Return the new cookie over HTTPS with protective attributes; ensure the server cannot accidentally resurrect the old session.
7. Enforce consistently across all cluster instances; update and revoke sessions atomically.

A dangerous mistake is **issuing a new S1 cookie while keeping S0 alive in the session store with the same privileges**. The victim sees a new cookie while the attacker keeps using S0: superficially "rotated," yet the attack still succeeds.

In systems using **one Session ID for multiple states**, wiping all pre-login session data can break CSRF tokens, carts, or OAuth transaction state. Explicitly define what to keep vs. clear, and **never carry unverified authentication state into the new session**. Rely on framework-managed ID rotation instead of naively copying all session attributes yourself.

### 6.3. Session ID Management Principles

- Session IDs must be **unpredictable**, generated from a CSPRNG—never derived from usernames, timestamps, IP addresses, or counters.
- Accept only IDs **validly issued** for non-revoked sessions; reject client-proposed arbitrary IDs.
- Keep IDs out of URLs, application logs, telemetry, exceptions, analytics, and error pages.
- Configure **idle timeouts** and **absolute timeouts** matching business sensitivity.
- Delete or revoke server-side records on logout and incident detection; clearing browser cookies is only part of the process.
- Across multi-instance clusters, session rotation and revocation must take effect cluster-wide; test caches and distributed session stores.
- Layer **HTTPS**, XSS defenses, and CSRF controls as supporting protections.

## 7. Protecting Session Cookies

Example login session cookie:

~~~http
Set-Cookie: __Host-session=<OPAQUE_RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute / Control | Purpose | What Must Be Understood Correctly |
|---|---|---|
| **`Secure`** | Restricts cookie transmission to secure connections | Does not replace securing every page, endpoint, and HTTPS configuration |
| **`HttpOnly`** | Blocks JavaScript access via standard cookie APIs | Does not eliminate XSS or scripts sending requests with the cookie |
| **`SameSite=Lax/Strict/None`** | Controls cross-site cookie attachment | Choice must fit login flows, OIDC redirects, and CSRF needs; `None` requires `Secure` in modern browsers |
| **`Path`** | Scopes request paths receiving the cookie | **Not** a standalone security boundary against other paths on the same origin |
| **`Domain`** | Sets hostname scope | Prefer **omitting `Domain`** for host-only cookies whenever possible |
| **`__Host-` prefix** | Enforces `Secure`, `Path=/`, and no `Domain` in supporting browsers | Mitigates subdomains planting host cookies; does not protect a server that skips ID rotation |
| **`Expires`/`Max-Age`** | Controls browser cookie lifetime | Server must enforce its own timeouts and revocation; a live cookie does not mean a live session |
| **`Cache-Control: no-store`** on sensitive responses | Limits HTTP-path caching of auth data | Does not protect a previously known cookie |

**`SameSite` does not replace CSRF tokens or proper request-origin verification.** OAuth/OIDC flows may return from a cross-site IdP: GET redirects often work under many `Lax` setups, whereas `form_post` or specific cross-site flows may require tailored settings. Any cookie policy change must be tested across login callbacks, CSRF, and logout.

When sending a cookie to **clear a session**, match the exact name and **`Domain`/`Path`** scope of the target cookie. Still, clearing client cookies is insufficient if the old ID remains valid server-side.

## 8. Session Fixation in OAuth 2.0/OIDC

OAuth/OIDC typically involves two session layers:

- **Session at the Authorization Server / OpenID Provider:** tracks the user's logged-in state with the IdP.
- **Local session at the OAuth/OIDC client** (e.g., web app or **Backend for Frontend (BFF)**): tracks user state in the app after a successful callback.

Additionally, the client may maintain a **pre-login transaction** storing `state`, PKCE `code_verifier`, `nonce`, and expected issuer. A sound design protects both that transaction and the post-login session.

### 8.1. Common Bug: Callback Succeeds While Keeping Guest Session

Suppose an app stores the OAuth transaction inside guest session **S0**:

~~~text
S0 (guest):
  oauth_state = "random-state"
  pkce_code_verifier = "secret-verifier"
  expected_issuer = "https://idp.example.test"
  authenticated = false
~~~

The user finishes login at the IdP, and the browser returns to the callback with an authorization code. The client checks `state`, exchanges the code for tokens, verifies the ID token, and logs the user in. If the client merely updates:

~~~text
S0:
  authenticated = true
  principal = "victim-42"
~~~

then fixation remains. **Valid `state`, valid PKCE, and a validly signed ID token do not prove session S0 was secret.** At callback completion, the client must switch to a **new session ID**, discard or mark the old transaction consumed, and bind the verified principal solely to the new ID.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as OAuth/OIDC Client
    participant OP as Authorization Server / OP
    B->>C: GET /login (guest session S0)
    C->>C: Store state, PKCE, and issuer for S0
    C-->>B: Redirect to authorization endpoint
    B->>OP: Authentication request
    OP-->>B: Redirect to callback with code and state
    B->>C: Callback, sends cookie S0
    C->>C: Validate state, issuer, transaction
    C->>OP: Exchange code at trusted token endpoint
    OP-->>C: Token response
    C->>C: Verify ID token if using OIDC
    C->>C: Rotate S0 → S1, invalidate S0
    C->>C: Bind authenticated principal to S1
    C-->>B: Set-Cookie S1 and redirect to logged-in page
~~~

### 8.2. Protecting Transactions Ahead of the Callback

Verify each factor independently:

1. **`state`:** unpredictable value bound to the transaction and appropriate browser session; reject unknown, expired, or reused `state`.
2. **PKCE:** `code_verifier` matching the authorization request's `code_challenge`; mitigates use of intercepted authorization codes under relevant conditions.
3. **Issuer identification:** confirm the authorization response belongs to the selected AS, especially in multi-AS clients; apply RFC 9207 or equivalent mix-up defenses per config.
4. **OIDC `nonce` and ID token validation:** when applicable, check `nonce`, `iss`, `aud`, timestamps, and ID token signature.
5. **Session rotation:** upon authentication success, rotate the local session ID; never upgrade an already-existing ID's privileges.

If an app **deletes session S0 too early** before reading `state` or the PKCE verifier, the callback can fail. Order operations to finish transaction verification first, then rotate/transfer verified state into the fresh session safely. Never skip rotation merely to preserve callback state.

### 8.3. Login CSRF Differs from Session Fixation

**Login CSRF** tricks a user into logging into the **attacker's account**, causing actions or data to attach to that account. **Session fixation** means the attacker already knows a **session credential** and uses it after the victim logs in. They have different goals, yet exploit overlapping weaknesses in auth flow binding and state management.

A fixation-resistant system still needs **`state`, PKCE, `nonce`, and CSRF protection**. A system with solid `state` still needs post-login session ID rotation.

### 8.4. Access Tokens and Refresh Tokens in a BFF

In a BFF architecture, the browser holds only the **session cookie**, while the BFF stores access/refresh tokens server-side. If that session suffers fixation, an attacker can use the known cookie to make the BFF act **on the victim's behalf**, even though refresh tokens never touched the browser.

Therefore:

- Protecting the session cookie protects **the gateway to server-side tokens**.
- Server-side tokens must bind to the exact authenticated session with independent scoping/revocation.
- Session ID rotation, logout, and token revocation must coordinate per policy; **rotating cookies does not automatically revoke issued JWT access tokens**, just as revoking a refresh token does not automatically clear all app sessions.

## 9. Implementation in Java/Spring Security

### 9.1. Use the Framework's Session Fixation Protection

In Java Servlet applications, **`HttpServletRequest.changeSessionId()`** swaps the current session's ID. Spring Security provides session fixation protection and can leverage the servlet container's session ID rotation.

Illustrative modern Spring Security configuration:

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/oauth2/**").permitAll()
                .anyRequest().authenticated()
            )
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId())
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
~~~

**Note on this example:** this illustrates session-based form login. Applications using OAuth2 Login, custom filters, or BFFs must integrate protection into the **actual authentication path**; dropping in sample config without checking active callbacks and filters does not guarantee safety.

Verify in your Spring app:

- The **session fixation strategy** triggers whenever a session **actually transitions to authenticated**.
- Session IDs differ before and after login, and the new cookie travels over HTTPS.
- The old ID can no longer access the logged-in principal, even on requests routed to another instance.
- Custom authentication filters/handlers do not manually attach `SecurityContext` to the session in ways that bypass the framework's session authentication strategy.
- For multi-step logins, MFA, or step-up flows, ID rotation aligns with **privilege elevation**, not solely initial form login.
- Verify CSRF protection, logout, session timeouts, and concurrent session handling per policy.

Never disable session fixation protection to "keep the shopping cart" or "keep OAuth state." Use **selective** data migration or the framework's safe ID-change APIs.

### 9.2. Pseudocode for Custom Authentication Paths

When building custom session handling, conceptual flow:

~~~text
authenticateAndEstablishSession(request, credentials):
    preAuth = validateExistingAnonymousSessionOrCreateFresh(request)
    principal = verifyCredentialsAndMfaIfRequired(credentials)

    if principal == INVALID:
        rejectWithoutAuthentication()

    atomicSessionTransition:
        newSessionId = secureRandomSessionId()
        safeData = selectAllowedUnauthenticatedData(preAuth)
        invalidateOldSession(preAuth.id)
        createAuthenticatedSession(
            id = newSessionId,
            principal = principal,
            data = safeData,
            assuranceLevel = authenticated,
            expiresAt = policyLimit
        )

    setSecureHostOnlyCookie(newSessionId)
    return success
~~~

**This is pseudocode**, not a recipe to hand-roll a session manager straight into production. In Servlet/Spring apps, built-in session management APIs are safer and less error-prone. If managing sessions manually in Redis/databases, privilege transitions must ensure the old ID can never resolve to the privileged session; creating the new session, destroying the old one, and handling concurrent requests must remain consistent.

### 9.3. Race Conditions and Distributed Session Stores

Two near-simultaneous requests can race:

~~~text
T0: Request A starts login with S0
T1: Request B uses S0 and reads session before rotation completes
T2: Login rotates S0 -> S1
T3: Request B attempts to write stale state back into session store
~~~

If the session store lets stale session data overwrite or resurrect entries, S0 could reappear carrying new privileges. Ensure:

- The old ID is marked unusable in the authoritative data store.
- Stale requests cannot **recreate** a revoked session merely by flushing cached state.
- The principal record and new ID update under testable consistency guarantees.
- Session rotation applies across all instances; even sticky sessions must handle load-balancer failover.
- A slow parallel request never returns the old session cookie post-login and overwrites the browser's new cookie. Test races across login, API calls, and callbacks.

Changing only the client-side cookie value without replacing/destroying server state in Redis/database is incomplete session fixation protection.

## 10. Additional Mitigations

### 10.1. Block Paths That Pre-Plant Session IDs

- Never use URL parameters or URL rewriting to carry session IDs in sensitive login apps.
- Avoid broad cookie **`Domain`** values; use host-only cookies and **`__Host-`** where appropriate.
- Restrict or isolate third-party-managed subdomains, especially if sharing cookie scope with the app.
- Protect against **XSS** via context-aware input/output handling and an appropriate **Content Security Policy**.
- Mandate HTTPS and `Secure` cookies; consider **HSTS** to curb HTTP downgrades.
- Reject client-proposed session IDs never issued by the server.

### 10.2. Limit Impact if a Session Is Hijacked

- Enforce reasonable session timeouts, especially for administrative workflows.
- Require **re-authentication / step-up MFA** for sensitive actions and rotate IDs upon raising assurance levels.
- Let users view and revoke active sessions where supported.
- Flag anomalous login/session behavior, such as frequent network/device shifts in risky contexts; treat IP/user-agent as **signals**, never absolute proof.
- Plan revocation of server-stored access/refresh tokens per architectural capabilities and token lifetimes.
- Protect server-side session state; never let user-set pre-auth attributes become post-auth claims/permissions.

**Sender-constrained access tokens** like DPoP/mTLS curb off-device replay of stolen access tokens, yet do not fix a **fixed HTTP session cookie**. If a BFF still honors cookie S0, an attacker can call the BFF without extracting the DPoP-bound access token directly.

## 11. Testing for Session Fixation

### 11.1. Baseline Two-Browser Test

Using two browser profiles or two independent HTTP test clients:

1. **Client A** starts a guest session and records the server-issued ID **S0**. Use only test accounts in authorized environments.
2. **Client B** is configured to send **S0**, simulating cookie fixation. Verify the server treats it as an unauthenticated guest session with no account access.
3. Client B completes login with a test account.
4. Inspect the login response: the new session ID **S1 differs from S0**.
5. Verify Client B with S1 accesses authorized resources.
6. Have Client A send **S0** to an authenticated endpoint: it must be rejected or treated strictly as a fresh principal-less guest session.
7. Log Client B out; verify **S1** is invalidated server-side.

**Most critical pass condition:** after the victim logs in, **S0 cannot access the newly authenticated identity**. Seeing S1 in the cookie is only secondary proof.

### 11.2. Test Case Matrix

| Scenario | Expected Outcome |
|---|---|
| Guest S0 logs in successfully | Receives fresh S1; S0 holds no privileges |
| Guest S0 fails login | No session upgraded; response leaks no credentials |
| Fabricated never-issued session ID | System refuses to treat chosen ID as a valid session |
| Concurrent requests using S0 during login | At most one valid upgrade path; S0 never resurrected with principal |
| OAuth/OIDC login via successful callback | Transaction validated; local session rotates ID before granting access |
| Callback with wrong `state`/nonce/issuer | No authenticated session created |
| Same-named cookies with differing `Domain`/`Path` | App does not inadvertently select malicious cookie |
| Login from untrusted subdomain | Cannot plant/overwrite host-only secure cookie on app host per browser rules |
| Step-up MFA / privilege elevation | Session credential rotated per policy; old ID lacks elevated privileges |
| Logout | Server-side session destroyed; old ID unusable |
| Multiple instances post-rotation | Other instances still reject S0 |
| Pre-login shopping cart | Only permitted attributes preserved post-rotation; no untrusted metadata kept |
| In-flight request returns old cookie post-login | Does not overwrite S1 or restore S0 privileges |

### 11.3. Conceptual Integration Test

~~~java
// Pseudocode: uses independent test clients and test session store.
String fixedId = anonymousClient.getSessionId();      // S0

victimClient.setSessionCookie(fixedId);
victimClient.login("demo-user", "test-password");

String rotatedId = victimClient.getSessionId();        // S1
assertNotEquals(fixedId, rotatedId);

assertEquals(200, victimClient.get("/account").status());

attackerClient.setSessionCookie(fixedId);
assertEquals(401, attackerClient.get("/account").status());
// Depending on protocol/app, may be 302 to login or 403.
// Key assertion: old ID retains zero authenticated access.

victimClient.logout();
assertUnauthenticated(victimClient.get("/account"));
~~~

**`assertEquals(401)`** illustrates an API case; web apps may return **302** to the login page. Tests should assert **zero unauthorized access** rather than hard-coding one HTTP status for every architecture.

Run concurrency tests against a **real session store or one faithfully modeling cluster consistency**. Mocks returning different IDs without modeling old-ID destruction miss S0 reuse bugs.

## 12. Monitoring and Responding to Fixation Indicators

Recommended audit log events:

- **`session_created_anonymous`:** guest session issued.
- **`session_rotated_on_authentication`:** session ID rotated after authentication.
- **`session_rotated_on_privilege_change`:** ID rotated upon privilege/assurance upgrade.
- **`old_session_id_reuse_rejected`:** an invalidated ID was resubmitted.
- **`session_cookie_conflict`:** request carried multiple same-named session cookies or malformed formatting.
- **`session_revoked_on_logout`:** session revoked.
- **`oauth_callback_transaction_invalid`:** mismatched or expired `state`/issuer/nonce/transaction.

Logs may include request ID, internal account ID (once authenticated), timestamp, event type, app version, origin component, and a **hashed or non-usable tagged session reference**. **Never log raw session IDs, `Authorization` headers, access/refresh tokens, or OAuth authorization codes.**

When session fixation or suspected exploitation is detected:

1. Identify the pre-planting vector: cookie scope, subdomain, URL, XSS, proxy, or custom login handler.
2. Fix **rotation** and ensure old IDs are invalidated across all instances.
3. Scope impacted sessions and revoke them per risk; consider revoking session-bound OAuth tokens where needed and feasible.
4. Audit cookie flags, session lifetimes, event logs, and secondary auth paths like OIDC callbacks, MFA, impersonation, or admin elevation.
5. Add regression tests for the discovered vector and monitor old-ID reuse events post-deploy.

A request presenting an old ID post-rotation **does not always prove an attack**: it can stem from parallel requests, stale tabs, or network retries. Nevertheless, the old ID must **never reach the authenticated principal**; investigate context before gauging incident severity.

## 13. Common Misconceptions

**"Our session IDs use strong CSPRNG randomness, so fixation is impossible."** False. An attacker can grab a valid server-issued ID for themselves and plant that ID on the victim.

**"We already use HTTPS, `HttpOnly`, and `SameSite`, so we don't need to rotate IDs after login."** False. Those attributes curb cookie leaks and misuse, yet do not fix **preserving a known ID across privilege elevation**.

**"Issuing a new S1 cookie is enough; no need to delete S0 on the server."** False. If S0 remains bound to the logged-in principal, the attacker keeps access.

**"We have OAuth `state` and PKCE, so session fixation can't happen."** False. `state` and PKCE protect other parts of the OAuth flow; local sessions must still rotate upon authentication completion.

**"The OIDC ID token is verified, so the old session ID can stay."** False. An ID token confirms the OIDC authentication event; it does not prove the local session cookie was unknown beforehand.

**"Rotating the session ID on every HTTP request is safest."** Not necessarily. Constant rotation causes race conditions; ensure rotation at **trust transitions**, old-ID invalidation, and consistent session stores.

**"Logout only needs to delete the browser cookie."** False. Server-side session invalidation is mandatory; standalone OAuth tokens may require separate revocation.

**"Rotating IDs on login wipes all guest data, so we can't do it."** False. Valid guest attributes can be selectively migrated; never keep an unchanged session ID merely to preserve arbitrary attributes.

## 14. Self-Check Questions

1. What conditions does session fixation require? Why isn't session ID randomness alone sufficient to stop it?
2. Distinguish session fixation from session hijacking and login CSRF by **when the attacker acquires the credential** and **the attacker's goal**.
3. When a victim logs in using a known S0, what must happen to S0 and S1 in the session store?
4. What are the benefits and limits of host-only cookies, the **`__Host-`** prefix, `Secure`, `HttpOnly`, and `SameSite`?
5. Why must an OAuth/OIDC callback with valid `state` and PKCE still rotate the local session ID?
6. How can a BFF holding refresh tokens server-side still be compromised if its session cookie suffers fixation?
7. In multi-instance systems, what race conditions can accidentally resurrect an old session ID?
8. If a request sends S0 right after login, why must access be denied even though it isn't automatically proof of an attack?
9. Write a test proving **the old session ID cannot access the account**, rather than checking only that the post-login cookie has a different value.
10. When elevating from user to admin or completing MFA, how should session management govern the trust-level change?

**Remember:** Session fixation exploits **upgrading the privileges of a previously known session ID**. To protect apps using OAuth/OIDC, JWTs, opaque tokens, or traditional session cookies, identify **which credential actually grants app access**, rotate session IDs on authentication/privilege elevation, invalidate old IDs, and test cluster-wide behavior. Cookie attributes, OAuth `state`/PKCE, token protection, and session rotation are distinct layers that must work together.

## References

- **OWASP Session Management Cheat Sheet:** session IDs, session fixation, rotation on privilege changes, cookie attributes, and session lifecycles.
- **OWASP Authentication Cheat Sheet:** post-authentication session management and re-authentication requirements in sensitive scenarios.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** CSRF defenses, `SameSite` limits, and login CSRF.
- **RFC 6265 — HTTP State Management Mechanism:** syntax, `Domain`/`Path` scoping, and HTTP cookie handling.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization code flow, `state`, and OAuth credential lifecycles.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** binding authorization codes to `code_verifier`.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** verifying authorization response issuers in multi-AS clients.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** modern protections for OAuth clients and tokens.
- **OpenID Connect Core 1.0:** ID tokens, `nonce`, and validating OpenID Provider authentication results.
- **Spring Security Reference — Session Management:** session fixation protection, session configuration, and authentication integration.
- **Jakarta Servlet API — `HttpServletRequest.changeSessionId()`:** rotating the HTTP session ID bound to a request.
