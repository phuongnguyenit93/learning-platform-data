# Protecting Sessions, Cookies, and Sensitive Information

Web MVC applications often need to remember logged-in users, access permissions, and certain state across multiple requests. Because HTTP does not retain state between requests natively, applications commonly use server-side sessions and browser cookies to associate requests with the same working session.

Sessions and cookies are convenient mechanisms, yet they are also critical security boundaries. A session cookie typically carries an identifier functioning like a bearer credential: anyone who obtains that identifier can attempt to use the user's session. Server-side sessions may hold login state or personal data. Therefore, you must protect the cookie identifier, the session store, and the data placed inside the session.

This lesson focuses on protecting sessions, cookies, and sensitive information in web MVC applications. Examples use Java, Spring MVC, and Spring Security; the principles apply across web frameworks.

## 1. HTTP Does Not Maintain Session State Automatically

Each HTTP request is independent at the protocol level. The browser sends a request, the server returns a response, and the next request arrives as a separate exchange. The server cannot inherently tell whether two requests came from the same user without an identification mechanism.

For example, a user logs in successfully and then opens their profile page. The application must know which logged-in session the profile request belongs to. A common sequence is:

1. The user submits login credentials.
2. The server verifies credentials and creates a session.
3. The server sends a cookie containing the session identifier to the browser.
4. The browser automatically includes that cookie on subsequent requests matching the cookie's scope.
5. The server uses the session identifier to look up server-side session state.
6. Upon logout or session expiration, the server invalidates the session.

### 1.1. Sessions and Cookies Are Not the Same Thing

- **Session:** application-managed state, typically stored on the server or in a shared session store.
- **Session identifier:** the session ID used to look up the session.
- **Cookie:** a browser mechanism that stores and transmits a name/value pair along with attributes controlling scope and delivery.
- **Authentication:** the outcome of identity verification, usually maintained by a security framework in a `SecurityContext` tied to the request/session.
- **Authorization:** deciding whether an authenticated user is permitted to perform a specific action.

Cookies are not a secure vault for storing the entire session. In a server-side session model, the cookie only needs to carry an unpredictable identifier; the real state stays in the session store.

### 1.2. Basic Session Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as MVC Application
    participant S as Session Store

    U->>B: Submit login form
    B->>A: POST /login
    A->>A: Verify credentials
    A->>S: Create session and SecurityContext
    S-->>A: Session ID
    A-->>B: Set-Cookie: SESSION=opaque-id
    B->>B: Store cookie per attributes
    B->>A: GET /profile + Cookie
    A->>S: Look up session
    S-->>A: Session state
    A->>A: Check permissions
    A-->>B: HTML or JSON
~~~

The session identifier is sensitive data. If stolen, an attacker can hijack the session without knowing the user's password. Treat and protect it like a credential.

## 2. Session Lifecycle

A session's lifecycle typically covers creation, usage, renewal, expiration, and destruction.

### 2.1. Creating a Session

A session can be created when a user logs in or when pre-login state is required, such as an anonymous shopping cart. Avoid creating sessions unnecessarily for public requests if the application needs no state.

Upon successful authentication, the security framework must bind authentication state to a protected session. Never generate session identifiers using predictable UUIDs or timestamps in application code; let the servlet container or framework generate identifiers with proper entropy and management.

### 2.2. Rotating Session Identifiers After Login

A common risk is session fixation. An attacker tricks a victim into using a session identifier known to the attacker. If the application keeps that same identifier after the victim logs in, the attacker can share the authenticated session.

After successful authentication or privilege escalation, the application must change the session identifier. The framework can swap the ID while preserving valid session attributes. In modern Servlets, the standard operation is `changeSessionId`.

Spring Security configuration example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId())
        );

    return http.build();
}
~~~

This illustrates modern Spring Security configuration. Default behavior may already apply session fixation protection depending on version and setup; declaring it explicitly makes the policy easy to read and review. Never preserve the old session ID after login.

Also consider rotating or refreshing sessions upon privilege elevation, password changes, MFA toggling, or sensitive operations. ID rotation should preserve legitimate session attributes while discarding untrusted pre-auth state.

### 2.3. Renewal and Expiration

Two common timeout concepts:

- **Idle timeout:** the session expires after a period of inactivity.
- **Absolute timeout:** the session expires after a maximum total duration since creation, even if the user remains active.

Idle timeouts reduce the window during which an abandoned session stays valid. Absolute timeouts cap the maximum lifetime of the credential. For high-risk operations, the application can require re-authentication even while a session remains valid.

Do not let login sessions persist indefinitely just because a user occasionally leaves a tab open. Lifetimes should match application sensitivity, usage environment, and organizational policy.

### 2.4. Logout and Session Destruction

Logout must invalidate server-side state, clear authentication info from `SecurityContext`, and instruct the browser to delete the session cookie.

Logout configuration example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("SESSION")
        );

    return http.build();
}
~~~

The cookie name in the example must match the actual application cookie name. When deleting cookies, `Path` and `Domain` attributes must also match the original cookie; otherwise the browser may retain the old cookie. Spring Security's default logout typically invalidates the session and clears `SecurityContext`; tailor settings to match your cookie name and session store.

Browser-based logout should be a state-changing request, typically a CSRF-protected POST. Never use GET for logout, since link crawlers or external sites could trigger unintended logouts.

### 2.5. Logging Out Across All Devices

Deleting the cookie in the current browser does not automatically revoke the user's other active sessions. If a product offers "log out of all devices," the server must locate and invalidate related sessions or increment a security version that invalidates older sessions.

When a user changes their password, has their account locked, or suffers credential exposure, establish a clear policy for revoking existing sessions. This typically requires support from a session registry or centralized session store.

## 3. Protecting Session Cookies

Session cookies carry the session identifier. Cookie attributes instruct the browser on how to restrict storing and sending that identifier.

### 3.1. HttpOnly

`HttpOnly` prevents browser JavaScript from reading the cookie via APIs such as `document.cookie`.

Benefit: if malicious script runs inside the page, it cannot easily extract the session cookie value directly via JavaScript.

Limitation: `HttpOnly` does not stop XSS from acting on the user's behalf. Malicious script can still issue same-origin requests, and the browser will attach matching cookies automatically. You still must prevent XSS with output encoding, sanitization, and Content Security Policy where appropriate.

### 3.2. Secure

`Secure` requires the browser to transmit the cookie over HTTPS connections only. If an application permits unencrypted HTTP, session cookies can be exposed in transit.

In production, login pages and all authenticated sessions must run over HTTPS. HTTP Strict Transport Security (HSTS) can instruct browsers to enforce HTTPS for the host after receiving the policy.

`Secure` does not replace TLS. Configure valid certificates, terminate TLS at appropriate boundaries, and protect connections between reverse proxies and the application if internal networks are untrusted.

### 3.3. SameSite

`SameSite` controls when browsers send cookies during cross-site navigations or requests.

| Value | General Behavior | Use Case |
|---|---|---|
| `Strict` | Restricts sending cookies during cross-site navigations | Applications that can tolerate users arriving via external links not being recognized immediately |
| `Lax` | Allows certain safe top-level navigations while restricting many other cross-site requests | Often a reasonable baseline for web application session cookies |
| `None` | Allows sending cookies in cross-site contexts | Required only when architecture genuinely needs cross-site cookies; requires `Secure` in modern browsers |

`SameSite` is a defense-in-depth layer for CSRF, not a replacement for CSRF tokens and request origin checks. Federated login, SSO, or embedded integrations may require different settings; trace every redirect/callback flow before choosing `Strict` or `None`.

### 3.4. Path and Domain

- **Path** limits the request path prefix for which the browser sends the cookie.
- **Domain** specifies the host or host scope receiving the cookie.

If sharing cookies across subdomains is unnecessary, omit the `Domain` attribute to create a host-only cookie. Never set a broad `Domain` spanning an entire parent domain when subdomains carry varying trust levels.

`Path` is not a strong security boundary between applications sharing a host. Do not rely on `Path` to isolate apps with access to the same origin.

### 3.5. Max-Age and Expires

`Max-Age` or `Expires` sets how long the browser persists the cookie. Cookies without an explicit lifetime are typically treated as browser session cookies, though session-restore behavior varies across browsers.

Cookie lifetime and server-side session lifetime are separate policies. An existing cookie does not mean the server-side session remains valid; once expired on the server, that session identifier must be rejected. Conversely, deleting the cookie on the client does not invalidate the server-side session without a logout request or revocation mechanism.

### 3.6. Cookie Names with the `__Host-` Prefix

Browsers enforce strict rules for cookies prefixed with `__Host-`: the cookie must have `Secure`, `Path=/`, and must omit `Domain`. This reduces risks of cookies being planted from subdomains or unintended scopes.

For example, the cookie can be named `__Host-SESSION` when the environment and framework support the required configuration. If you use this prefix, satisfy all rules strictly; never merely rename the cookie while omitting `Secure` or `Path`.

### 3.7. Cookie Configuration in Spring Boot

Example configuration for a production app running over HTTPS with a host-only session cookie:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        name: __Host-SESSION
        http-only: true
        secure: true
        same-site: lax
        path: /
~~~

Verify these properties against the exact Spring Boot/Servlet container version used by your project. Omit `domain` to satisfy the host-only rule of `__Host-`. When running locally over plain HTTP, `Secure` cookies may not be sent as they are in production; never disable `Secure` in production for convenience.

## 4. What Should Server-Side Sessions Store?

The session store holds session state. Store only data required to maintain user experience and security; never turn the session into a full replica of the user profile or database.

### 4.1. Appropriate Data

Depending on the application, a session may contain:

- `SecurityContext` or framework-managed authentication reference.
- User ID or authenticated principal identifier.
- CSRF token or CSRF-mechanism state.
- Locale or minor UI preferences.
- Temporary cart ID or multi-step workflow state.
- Last authentication timestamp or needed session management metadata.

Prefer storing IDs and fetching fresh business data from authoritative sources. When user permissions or resource state change, cached session data must never cause the application to keep granting stale privileges.

### 4.2. Do Not Store Unnecessary Sensitive Data

Avoid storing in the session:

- Plaintext passwords or copies of credentials.
- Unnecessary access tokens, refresh tokens, or API keys.
- Full payment card numbers, CVVs, or sensitive payment details.
- Cryptographic secrets, private keys, or configuration secrets.
- Full personal profiles when only `UserId` is needed.
- Large JPA entities holding lazy relationships or persistence state.
- Sensitive form inputs retained longer than necessary.

If a token must be kept to invoke external services, consider a dedicated encrypted credential store with restricted access and rotation. Do not treat the session as a general-purpose secrets vault.

### 4.3. Keep Session State Small with Clear Lifecycles

Never store a JPA entity in the session and reuse it across requests. Entities can go stale, remain tied to closed persistence contexts, or pull large object graphs. Store only the needed identifier, then reload the entity inside the current request's transaction.

Also avoid storing large mutable objects that concurrent requests could edit simultaneously. A user can open multiple tabs; two requests sharing one session can execute concurrently. Design session updates safely and avoid depending on request ordering.

## 5. Session Storage in Deployment Environments

### 5.1. Single-Instance In-Memory Sessions

Single-instance apps can store sessions in the servlet container's memory. This is simple, yet sessions are lost upon restart and are not automatically shared across instances.

When scaling to multiple instances, you need sticky sessions or a shared session store. Sticky sessions route the same client to one instance, yet they do not solve instance failures or elastic scaling cleanly.

### 5.2. Shared Session Store

Spring Session with Redis or JDBC allows multiple instances to read and write a shared session store.

Benefits:

- Sessions are decoupled from individual application instances.
- Sessions can be revoked centrally.
- Per-user TTLs and session management can be enforced.
- Supports horizontal scaling without process-local state.

The session store itself becomes a sensitive asset. Enforce network access controls, authentication, authorization, TLS, storage protection, backups, and monitoring. Never expose Redis or a session database to the public Internet.

### 5.3. Expiration and Session Cleanup

The session store requires TTLs or cleanup jobs for expired entries. If sessions expire in app logic while records linger indefinitely in the store, stale sensitive data persists unnecessarily.

TTLs should align with idle timeouts and absolute timeout policies. When using a session registry to manage multiple devices, keep registry state synchronized with the store.

### 5.4. Encrypting and Securing the Session Store

Session data may hold `SecurityContext` or personal details. Restrict who can read the store, encrypt connections and stored data according to your threat model.

Encryption at rest does not replace access control. Compromising the application or session store credentials still permits reading or modifying sessions. Manage store credentials separately, rotate them, and never commit them to source code.

## 6. Preventing CSRF with Session Cookies

Browsers automatically attach cookies based on domain, path, and `SameSite`. While convenient for authentication, this exposes Cross-Site Request Forgery (CSRF): another site can trick a logged-in browser into sending requests to the target application.

### 6.1. CSRF Prevention Principles

For cookie-authenticated apps:

- Enable the framework's CSRF protection for state-changing operations.
- Use POST, PUT, PATCH, or DELETE for writes; never modify data via GET.
- Send CSRF tokens in forms or headers verified by the server.
- Check `Origin`/`Referer` when appropriate as a complementary defense.
- Configure `SameSite` appropriately without treating it as the sole defense.
- Never allow CORS credentials from arbitrary origins.

Spring Security enables CSRF protection by default for servlet web apps. Never disable CSRF merely because an app exposes APIs; evaluate how clients authenticate and how tokens work on each endpoint.

### 6.2. Tokens in HTML Forms

A POST form must submit a server-issued CSRF token. Conceptual HTML example:

~~~html
<form method="post" action="/profile">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN" />

  <label for="displayName">Display name</label>
  <input id="displayName" name="displayName" />

  <button type="submit">Save</button>
</form>
~~~

With Thymeleaf and Spring Security integration, tokens can be added automatically to forms using `th:action` depending on configuration. If building forms manually or via JavaScript, ensure the token uses the exact parameter or header name expected by the server.

A CSRF token is not a session identifier. Never use the session cookie as a CSRF token and never embed the session ID into HTML.

### 6.3. AJAX/Fetch Requests

For JavaScript requests, pass the CSRF token via a header. The token is supplied to the page via framework mechanisms, and JavaScript reads the provided value and attaches it to same-origin requests.

~~~javascript
async function saveProfile(payload, csrfToken) {
  const response = await fetch("/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrfToken
    },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    throw new Error("Profile update failed");
  }
}
~~~

Header names depend on the application's CSRF configuration. Never hardcode long-lived tokens in JavaScript bundles; tokens must be issued per session or per configured strategy.

### 6.4. Never Use GET to Change State

Endpoints like `/delete?id=42` or GET-based `/logout` can be triggered by links, previews, crawlers, or cross-site requests. GET must be semantically safe: never create, delete, or update business state.

## 7. XSS and Session Hijacking

XSS and session hijacking are closely linked. Attackers can use script injection to act inside a victim's session or steal session credentials when cookies are unprotected.

### 7.1. HttpOnly Does Not Cure XSS

`HttpOnly` prevents JavaScript from reading cookies directly, yet injected script can still issue same-origin requests and read responses the user is permitted to access. Therefore, you still must:

- Escape dynamic data according to HTML context.
- Sanitize user-supplied HTML if the product permits rich text.
- Avoid interpolating untrusted strings into inline scripts.
- Use an appropriate Content Security Policy.
- Keep frontend libraries updated and strip unneeded scripts.

### 7.2. Protecting Sessions from Theft

- Transmit session cookies over HTTPS only via `Secure`.
- Enable `HttpOnly` and appropriate `SameSite`.
- Rotate session IDs after login and privilege changes.
- Never place session IDs in URLs, logs, or analytics.
- Prevent public caching of authenticated pages.
- Enforce idle timeouts and absolute timeouts.
- Revoke sessions on logout, password changes, or account lockouts per policy.
- Monitor for unusual login activity.

A session ID is a bearer credential; avoid logging it—even partially hashed—unless there is an explicit investigative requirement. For log correlation, use a separate correlation ID carrying no authentication power.

### 7.3. Avoid Rigidly Binding Sessions to IP Addresses

IP addresses change due to mobile networks, NAT, proxies, or roaming. Strictly binding sessions to IP addresses can log out legitimate users and is not a reliable anti-hijacking defense across environments.

IP, User-Agent, and device signals can contribute to anomaly detection, provided you weigh their reliability, privacy impact, and natural variation.

## 8. Protecting Sensitive Data Outside the Session

Sessions are only one place data resides. Sensitive information also appears in forms, requests, responses, logs, caches, URLs, downloaded files, and configuration stores.

### 8.1. Collect and Return Only Needed Data

Request/response DTOs should contain only fields needed by the use case. Never serialize entire Entities or `SecurityContext` objects to JSON. For a profile page, return only the display name, viewable email, and fields the UI needs.

### 8.2. Never Put Secrets in URLs

Query strings can appear in browser history, reverse proxy logs, analytics, referrers, or screenshots. Never pass passwords, access tokens, session IDs, reset tokens, or sensitive payment data in URLs.

Use request bodies or headers per protocol contracts; still enforce TLS and log controls.

### 8.3. Protecting Logs

Headers and fields that must be masked or excluded from logs:

- `Cookie` and `Set-Cookie`.
- `Authorization`.
- CSRF tokens.
- Passwords and authentication fields.
- Access tokens, refresh tokens, and API keys.
- Payment details and sensitive personal data.

Never log full request/response bodies by default. For auditing, record business events and essential identifiers rather than duplicating full payloads.

### 8.4. Caching Pages Containing Personal Information

Profile pages, invoices, account details, or responses containing private data usually require strict caching rules. Return:

~~~http
Cache-Control: no-store
~~~

Never allow public caching for session- or permission-dependent content. Also inspect caching at reverse proxies, CDNs, and service workers; application headers are ineffective if upstream layers override them improperly.

### 8.5. Encryption and Secret Management

Passwords must be stored via appropriate password hashing such as Argon2id or security-platform-supported algorithms with unique per-password salts. Never encrypt passwords reversibly for later decryption.

API keys, private keys, and service credentials should be managed with a secret manager or secure deployment configuration. Never commit secrets to Git, bake them into images, or write them to logs, and maintain a rotation plan for exposures.

## 9. Session Cookies vs. JWTs: Do Not Confuse the Two Models

Web applications can use traditional session cookies or place tokens like JWTs inside cookies. Using JWT format does not automatically make an application more secure.

| Aspect | Server-Side Session Cookie | JWT in Cookie |
|---|---|---|
| Cookie value | Opaque session identifier | Signed token carrying claims |
| State | Primarily in session store | Partial state embedded in token |
| Revocation | Session can be invalidated in store | Needs short expiry, denylist, version, or extra revocation mechanisms |
| Data | Server controls session data | Claims are readable if signed only without encryption |
| CSRF | Needs protection since browser auto-sends cookies | Still needs protection if JWT sits in an auto-sent cookie |
| Best fit | MVC apps needing logout and centralized session control | Distributed architectures with clear token requirements |

A signed JWT is not encrypted. Never put secrets into claims if the token is only signed. Tokens are also bearer credentials: anyone holding a valid token can exercise its granted scope.

If a JWT resides in a cookie, it requires `HttpOnly`, `Secure`, `SameSite`, and CSRF protection just like a session cookie. If stored in `localStorage`, JavaScript can read it, meaning XSS can steal it directly. Choose an architecture based on revocation needs, lifetimes, integrations, and threat model rather than trends.

## 10. Session Configuration in Spring MVC/Security

Secure configuration combines cookies, session lifecycle, authentication, CSRF, and logout. The snippets below illustrate common settings; confirm exact property names and APIs against your project's Spring Boot/Spring Security version.

### 10.1. Session Timeout and Cookies

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        name: __Host-SESSION
        http-only: true
        secure: true
        same-site: lax
        path: /
~~~

`session.timeout` is an idle timeout managed by the servlet container. If an absolute timeout is required, track creation timestamps or add custom expiration checks; do not assume idle timeout enforces an absolute cap.

### 10.2. Session Fixation and Logout

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId())
        )
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("__Host-SESSION")
        );

    return http.build();
}
~~~

CSRF protection stays at default settings. Logout forms must send POST with a CSRF token. If the application uses another cookie name, update `deleteCookies` to match.

### 10.3. Do Not Store Raw Credentials in HttpSession

Never write code storing raw passwords or tokens directly inside `HttpSession`. Let Spring Security manage `SecurityContext` and obtain authenticated identity from `Principal`/`Authentication`. Application session attributes should hold only short-lived UX state.

### 10.4. Using a Distributed Session Store

When deploying multiple instances requiring shared sessions, consider Spring Session with Redis or JDBC. Configure TTLs, secure connections, dedicated credentials, least-privilege access, and monitoring. Check how session attributes are serialized; avoid storing unstable classes or oversized objects.

## 11. Operational Edge Cases to Handle

### 11.1. User Closes the Browser

Session cookies may be discarded on browser close, yet several browsers offer session restoration. Server-side sessions still need idle timeouts and cleanup; never rely on browser closure to revoke sessions.

### 11.2. Session Expires While Filling Out a Form

If a session expires mid-form, submission may yield `401`, a login redirect, or a CSRF error depending on setup. The UI should notify the user clearly, preserve non-sensitive form inputs when feasible, and prompt re-authentication.

Never store passwords, verification codes, or payment data in client-side drafts for form recovery.

### 11.3. User Changes Password

Policy should specify whether active sessions are revoked. For potentially compromised accounts, revoking all other sessions is the safer choice. The current session may also be rotated or require re-login.

### 11.4. User Permissions Change

If a user loses a role or has their account locked, existing sessions must not keep granting access based on stale permissions. Depending on requirements, fetch permissions from an authoritative source per request, check security versions, or revoke sessions upon permission changes.

### 11.5. Multiple Tabs or Concurrent Requests

One session can be shared across multiple tabs. Requests can arrive concurrently and mutate the same session attributes. Avoid keeping complex mutable state in sessions; when unavoidable, ensure atomic updates or store business state in the database with concurrency control.

## 12. Testing Session and Cookie Security

Do not test only successful logins. Verify cookie attributes, session lifecycles, CSRF, logout, and expiration handling.

| Case | Expected Result |
|---|---|
| Successful login | Server creates session and sets session cookie |
| Post-login | Session ID rotates per fixation protection policy |
| Session cookie | Has `HttpOnly`, `Secure`, and appropriate `SameSite` |
| Host-only cookie | Omits `Domain` if using `__Host-` prefix |
| Insecure HTTP request | `Secure` cookie is not sent over plain HTTP |
| POST missing CSRF token | Rejected when CSRF protection is enabled |
| State-changing GET endpoint | Does not exist or does not alter state |
| Session idle timeout | Subsequent request requires re-authentication |
| Logout | Session invalidated and cookie deleted |
| Log out all devices | Other sessions revoked per policy |
| Locked user | Old session no longer grants access |
| Response with private data | Not publicly cached |
| Request logs | Do not contain cookies, tokens, or passwords |
| XSS test | Untrusted data encoded; `HttpOnly` not treated as sole defense |

### 12.1. Checking Cookies in Integration Tests

In Spring MVC, `MockMvc` can inspect login responses or session-creating endpoints:

~~~java
MvcResult result = mockMvc.perform(post("/login")
        .param("username", "demo")
        .param("password", "correct-password"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

Cookie sessionCookie = result.getResponse().getCookie("__Host-SESSION");

assertThat(sessionCookie).isNotNull();
assertThat(sessionCookie.isHttpOnly()).isTrue();
assertThat(sessionCookie.getSecure()).isTrue();
assertThat(sessionCookie.getPath()).isEqualTo("/");
~~~

Adapt this example to your project's login flow, cookie name, and servlet container version. `MockMvc` does not replace testing real browser behavior for `SameSite`, cookie prefixes, TLS, and cross-site redirects; verify headers and browser flows in an integrated environment.

### 12.2. Testing CSRF

With Spring Security Test, verify valid paths with `csrf()` and confirm requests lacking tokens are rejected:

~~~java
mockMvc.perform(post("/profile")
        .with(user("demo"))
        .with(csrf())
        .param("displayName", "An"))
    .andExpect(status().is3xxRedirection());

mockMvc.perform(post("/profile")
        .with(user("demo"))
        .param("displayName", "An"))
    .andExpect(status().isForbidden());
~~~

Also verify that real rendered HTML forms emit the token and JavaScript attaches the expected header. Tests passing `csrf()` alone do not prove the UI integrates tokens properly.

## 13. Common Design Mistakes

### Putting Session IDs in URLs

URLs can end up in history, logs, referrers, and analytics. Never pass session identifiers in query strings or paths.

### Disabling HttpOnly So JavaScript Can Read Session Cookies

Frontends do not need to read session IDs to issue requests; browsers attach cookies automatically. Disabling `HttpOnly` increases credential theft risk under XSS.

### Relying Solely on SameSite Against CSRF

`SameSite` is one layer; it does not replace tokens and safe HTTP method design. Legitimate cross-site flows may also require other configurations.

### Setting an Overly Broad Domain

Sharing cookies across many subdomains widens the trust scope. When unneeded, omit `Domain` and use host-only cookies.

### Failing to Rotate Session IDs After Login

Keeping the same identifier before and after authentication enables session fixation. Use the framework's ID rotation mechanism.

### Deleting Cookies Without Invalidating Server Sessions

Attackers or other clients can reuse copied session IDs if the server never revokes them. Logout must invalidate the server-side session.

### Storing Raw Passwords or Tokens in Sessions

Session stores hold sensitive data accessible across operational components. Keep only essential state and use dedicated secret/credential stores when required.

### Trusting Long-Lived Permissions Cached in Sessions

Roles or account status can change. Sensitive requests must verify permissions against authoritative sources or use appropriate revocation mechanisms.

### Logging Full Headers and Bodies

Cookies, `Authorization` headers, and form inputs can carry credentials or PII. Mask sensitive values before logging and restrict log access.

### Allowing Public Caching of Private Pages

Browser, proxy, or CDN caches can expose data across users. Set proper cache policies and check all delivery tiers.

## 14. Checklist for Protecting Sessions, Cookies, and Sensitive Data

1. Session identifiers are generated by the framework/container with adequate entropy.
2. Session cookies carry `HttpOnly`, `Secure`, and `SameSite` matched to usage.
3. Cookies are host-only unless subdomain sharing is needed; consider the `__Host-` prefix.
4. HTTPS is enforced for authenticated sessions with appropriate HSTS.
5. Session IDs rotate after login and upon privilege elevation per policy.
6. Idle timeouts and absolute timeouts match data sensitivity.
7. Logout invalidates the server-side session and clears the cookie with matching scope.
8. Mechanisms revoke other sessions upon password change, account lock, or global logout.
9. CSRF protection is active on state-changing requests; GET never mutates data.
10. Sessions contain only small, minimal data with clear lifecycles.
11. Session stores are protected by network access control, credentials, TLS, and TTLs.
12. Passwords, tokens, and sensitive payment details are omitted unless strictly needed.
13. Credentials never appear in URLs, logs, analytics, or HTML responses.
14. Private pages carry appropriate cache policies.
15. Tests cover cookie attributes, fixation, timeouts, logout, CSRF, and session revocation.

## Conclusion

Sessions let MVC applications retain state across requests; cookies carry the session identifier back to the server. Because session identifiers act as bearer credentials, applications must protect cookies with `HttpOnly`, `Secure`, `SameSite`, and tight host scoping; rotate IDs on authentication; enforce timeouts; invalidate server sessions on logout; and defend against CSRF, XSS, and data leakage.

Session stores should hold minimal data with clear access controls and lifecycles. Sensitive information must be minimized across requests, responses, logs, and caches. When these rules are upheld from the View, Controller, and Spring Security down to the session store and infrastructure, login sessions become far harder to hijack and user data remains better protected.
