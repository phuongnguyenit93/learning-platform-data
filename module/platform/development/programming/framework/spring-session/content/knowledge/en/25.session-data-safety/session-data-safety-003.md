# Preventing Session Fixation, Session Hijacking, and Replay of Revoked Identifiers

Spring Session stores server-side session state in Redis, JDBC, or another supported data store so multiple instances can restore the same session. The client typically holds only the session ID in a cookie or header. Anyone who obtains a valid ID can attempt to use the session under the user's identity until the session expires or is revoked.

Three risks must be distinguished:

- **Session fixation:** an attacker tricks the victim into using a session ID known to the attacker; the victim logs in without the ID being changed, allowing the attacker to reuse that ID.
- **Session hijacking:** an attacker steals the ID of an active session, for example via XSS, insecure transport, logs, or a compromised device.
- **Replay of a revoked identifier:** a client or attacker resends an old cookie/session ID after logout, expiration, ID rotation, or session revocation.

The core defenses are rotating the ID after authentication or privilege elevation, protecting the ID in transit and at rest, invalidating the session server-side when it ends, and testing that old IDs cannot restore a revoked session. Spring Session manages session storage and lifecycle; Spring Security provides session fixation protection during authentication flows.

## 1. Session ID Is a Bearer Credential

The session ID is the identifier the server uses to locate the corresponding session. If the client sends a valid ID, the server can restore the session along with its stored attributes and SecurityContext. Consequently, the right to use a session is tied to possession of the ID.

Do not treat a session ID as harmless data just because it is not a password. Anyone possessing the ID can be recognized by the server as the user of that session. Protect the ID like a credential:

- Transmit only over HTTPS.
- Never place it in URLs, query strings, or fragments.
- Never write it into application logs, access logs, traces, analytics, or error reports.
- Never send it over email, chat, or telemetry.
- Avoid storing it where JavaScript can easily read it when an HttpOnly cookie can be used.
- Never generate IDs from usernames, timestamps, sequence numbers, or predictable data.

Spring Session and the Servlet container are responsible for generating IDs via the configured implementation. Do not replace it with low-entropy IDs. If customizing the ID generator, use an appropriate cryptographic randomness source with sufficient entropy, and test collision behavior as well as cross-instance compatibility.

A session ID is not standalone proof that the user is still permitted access. The server must also verify that the session still exists, has not expired, has not been revoked, and that the SecurityContext/authorities remain valid under current policy.

## 2. How Session Fixation Happens

In a fixation attack, an attacker induces the victim's browser to use a session ID already known to the attacker. The victim logs in within that session. If the application keeps the same ID across authentication, the attacker can resend the known ID and continue using the authenticated session.

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim browser
    participant S as Application
    A->>V: Plant or force browser to use a known session ID
    V->>S: Request with that session ID
    S-->>V: Unauthenticated session
    V->>S: Log in with valid credentials
    Note over S: If ID is not rotated, the old session becomes authenticated
    A->>S: Resend the known session ID
    S-->>A: May restore the authenticated session
~~~

The defense is rotating the identifier at the authentication boundary. After successful login, the pre-authentication ID must no longer work to restore the authenticated session. ID rotation must be performed server-side via Spring Security's session fixation protection or the corresponding session API.

## 3. Enabling Session Fixation Protection in Spring Security Servlet

For Servlet applications, Spring Security provides session fixation protection in session management configuration. On Servlet 3.1 and later, the default strategy is typically to change the session ID using the container API upon successful authentication.

You can declare it explicitly:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/login", "/assets/**").permitAll()
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                    .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
}
~~~

Common strategies:

| Strategy | Behavior | When to Consider |
|---|---|---|
| changeSessionId | Changes the ID of the current session, preserving session and attributes | Common choice on Servlet containers supporting Servlet 3.1+ |
| migrateSession | Creates a new session and copies attributes from the old session | Compatible with certain legacy environments/containers or migration requirements |
| newSession | Creates a new session without copying normal application attributes | When you want a clean session after authentication |
| none | Applies no session fixation protection | Avoid unless there is a special reason and proven compensating controls |

With Spring Session, the request is wrapped so session operations go through the repository. When Spring Security invokes the ID rotation strategy, Spring Session must update the identifier in the repository so the old ID no longer points to the authenticated session. Do not write custom logic that only swaps the client cookie; if the server-side repository still maps the old ID to the session, the vulnerability remains.

Do not disable session fixation protection simply because the application uses Redis/JDBC instead of the default container session. Spring Session still needs to coordinate with Spring Security to rotate the identifier in the shared store.

## 4. Rotating the ID on Privilege Elevation or Re-Authentication

Login is not the only boundary that changes trust level. An application may need to rotate the session ID after:

- Successful multi-factor authentication.
- The user completes step-up authentication before a sensitive operation.
- Transitioning from an anonymous account to a signed-in account.
- Switching accounts in the same browser.
- Completing an identity verification or account recovery workflow.
- Administrative privilege elevation via an additionally authenticated flow.

With the Servlet API, the session ID can be rotated via the request API:

~~~java
request.changeSessionId();
~~~

Call this only in an authenticated server-side flow and after verifying that the container/Spring Session manages that request. If Spring Security has already run fixation protection in the authentication flow, there is no need to call it arbitrarily a second time. With a custom authentication filter, coordinate the session authentication strategy, SecurityContextRepository, and context-saving policy of your Spring Security version.

With WebFlux, WebSession provides a reactive API:

~~~java
return exchange.getSession()
        .flatMap(session -> session.changeSessionId())
        .thenReturn(ResponseEntity.noContent().build());
~~~

The ID-rotation publisher must be chained into the reactive pipeline and complete before the response is sent. Do not call subscribe separately and return a response immediately, as the client could receive the response before the repository updates the identifier.

## 5. Session Hijacking: Common Leak Vectors

Attackers can capture a session ID through several vectors:

| Leak Source | Risk | Control |
|---|---|---|
| Unencrypted HTTP | On-path eavesdroppers read cookies/headers | HTTPS everywhere, HTTP-to-HTTPS redirects, and HSTS |
| XSS | Malicious JavaScript reads data or sends requests in the browser | Output encoding, CSP, script controls, HttpOnly cookies |
| Logs or tracing | ID is copied into observability systems with broader access | Redact cookies/headers and never log session IDs |
| URL/query string | ID leaks into history, referrer, proxy logs, and analytics | Transmit only via dedicated cookies or headers |
| Shared devices | Cookies persist after the user leaves the device | Logout, cookie deletion, timeouts, and device policies |
| Extensions/malware | Software on the user's machine reads or hijacks the session | Endpoint protection, step-up authentication, and session revocation |
| Redis/database backups or exports | Session data exposed from backup snapshots | Encryption, access restriction, secret management, and retention |

An HttpOnly cookie stops JavaScript from directly reading the cookie value via browser APIs, but does not prevent XSS from issuing requests on the user's behalf while the browser automatically attaches the cookie. Therefore, HttpOnly does not replace XSS defense, CSRF protection, or server-side authorization checks.

## 6. Protecting Cookies Containing Session IDs

For browser clients, cookies are typically the appropriate carrier for session IDs. Spring Session can be configured via CookieSerializer:

~~~java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
~~~

The cookie name in the example must match the logout cookie-deletion configuration and every instance in the cluster. Choose SameSite based on real navigation flows. If cross-site cookies are required, SameSite=None along with Secure may be needed; in that case, evaluate CSRF and CORS carefully.

| Attribute | Effect |
|---|---|
| Secure | Browser sends the cookie only over HTTPS connections |
| HttpOnly | JavaScript cannot directly read the cookie value |
| SameSite | Restricts certain cross-site requests from automatically sending cookies |
| Path | Limits the paths for which the browser sends the cookie |
| Domain | Determines which hosts/subdomains receive the cookie |
| Max-Age/Expires | Controls how long the cookie persists on the client |

Do not set Domain overly broad across all subdomains unless necessary. Cookies with the same name but different Path/Domain values can cause unpredictable behavior during deletion or session rotation. Cookie lifetime also differs from server-side session timeout: a cookie still present in the browser does not mean the session still exists in the repository.

When running behind a reverse proxy/load balancer, configure forwarded headers and HTTPS detection accurately. If the server mistakenly treats external requests as HTTP, Secure cookies or redirects may behave incorrectly. Do not trust forwarded headers from arbitrary sources; accept them only when overwritten by trusted proxies.

## 7. Cookie or Header Resolver?

Spring Session uses HttpSessionIdResolver to read and write the session ID. A cookie resolver fits browser applications; a header resolver is typically used for API clients that manage credentials explicitly.

Never pass session IDs in URLs, as URLs routinely appear in browser history, access logs, referrers, and monitoring tools. If using headers, do not place the ID in query strings and protect client-side storage. In particular, storing a bearer session ID in localStorage increases theft risk when XSS occurs.

Do not allow a single request to carry multiple conflicting session IDs without explicit rules. Proxies, gateways, and middleware must forward the chosen cookie/header intact while redacting the value from logs.

## 8. Logout Must Revoke Server-Side

Deleting the cookie in the browser only makes the client forget the identifier. If the session still exists in Redis/JDBC, a stolen copy of the cookie can still be replayed. Logout must invalidate the session server-side so the repository can no longer restore that ID.

Servlet logout configuration example:

~~~java
http.logout(logout -> logout
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("SESSION"));
~~~

The cookie name SESSION must match the active CookieSerializer. If the cookie has a custom Path or Domain, deletion must issue an expired cookie with matching attributes so the browser removes the right cookie. Spring Security's logout handler terminates the session and clears the context; Spring Session propagates invalidation to the shared repository.

Do not merely delete the cookie via JavaScript and consider logout complete. Likewise, do not only clear the in-memory SecurityContext for the request while leaving the session repository untouched. After logout, replay the exact old session ID using an independent HTTP client; the server must treat that session as nonexistent or invalid.

In WebFlux, WebSession.invalidate() returns Mono<Void> and must be chained into the response pipeline. With Spring Security WebFlux, prefer framework-configured logout handlers and verify that the WebSession is invalidated in the repository.

## 9. Replay of Revoked Identifiers

A session ID that has been invalidated, expired, or replaced by a new ID must no longer restore the old session. The client still holding the cookie must not revive the ID.

Cases to verify:

- After logout, resending the old cookie.
- After session expiration, resending the old cookie.
- After session fixation protection, sending the pre-login ID.
- After ID rotation on privilege elevation, sending the old ID.
- After revoking all sessions for a principal, resending each session's ID.
- After changing a password or locking an account, sending IDs created before that event.

With Spring Session JDBC, the repository checks the expiration timestamp when looking up sessions and deletes expired sessions on access; periodic cleanup jobs purge remaining physical rows. With Redis, key TTLs and repository logic govern recoverability. Do not mistake data temporarily lingering in secondary tables/indexes for an active, valid session.

In multi-instance deployments, all nodes must use the same repository/namespace and resolver policy. If a node reads from a stale cache or replica after revocation, there may be a window where that node sees the old session. For strict security requirements, session lookup and revocation checks must have adequate consistency; avoid reading authentication state from eventually consistent replicas if that permits replaying revoked IDs.

## 10. Handling Concurrent Requests During Logout or ID Rotation

One request may have already restored a session before another request performs logout or ID rotation. The first request may still be executing while the session is invalidated. Never assume revocation immediately aborts every in-flight request.

For sensitive operations, check account status, permissions, or session version at the service boundary before committing a transaction. If immediate system-wide revocation is required, use a credential/session version or revocation marker in a data store with appropriate consistency. Every request must compare the authenticated version against the current version per policy.

Do not cache a session object locally longer than the request, and do not re-save an old session snapshot after logout. Test races between in-flight requests and logout/ID-rotation requests. Define clearly which transactions are allowed to finish prior to revocation and which must be rejected.

## 11. Session Fixation Protection Does Not Replace Hijacking Protection

Rotating the ID after login prevents an attacker from using a pre-known ID to hijack the post-login session. However, if the new ID is stolen after login, an attacker can still attempt to use it. Therefore, combine:

- Session fixation protection.
- HTTPS and Secure cookies.
- Appropriate HttpOnly and SameSite flags.
- XSS and CSRF defenses.
- Inactivity timeouts and absolute lifetimes where needed.
- Server-side logout/invalidation.
- Session revocation on password change, account lock, or risk detection.
- Step-up authentication for sensitive actions.
- Anomaly monitoring on logins and access rate limiting.

Do not rely on frequent ID rotation as a substitute for XSS or TLS controls. Rotation reduces the value of old IDs, but does not prevent an attacker from using a new ID once they have captured it.

## 12. Inactivity Timeout vs. Absolute Lifetime

Session inactivity timeout limits the duration without recorded activity. It is useful for expiring abandoned sessions, but does not cap total lifetime if a user stays continuously active.

For high-security systems, an absolute session lifetime may be required: after a set duration since authentication, the user must re-authenticate even if the session remains active. Store the initial authentication timestamp in the server-side session or a trusted store and check it on each request according to policy.

Do not trust a client-supplied timestamp as the authentication time. If a session is recreated or its ID is rotated, preserve or update the absolute lifetime anchor according to clear rules; avoid accidentally resetting the absolute limit merely because of a refresh operation.

## 13. Revoking Multiple Sessions When Account State Changes

When a user changes their password, gets locked out, loses privileges, or requests logging out all devices, the application needs to locate the principal's sessions and invalidate them. Indexed repositories support lookup by principal when properly configured and indexed.

A workflow may include:

1. Write the account change or credential version to the authoritative data source.
2. Locate sessions bound to the principal via the repository index or session registry.
3. Invalidate/delete each session.
4. Emit a revocation event if other components need to close WebSockets or clean up secondary state.
5. Verify new requests cannot restore old sessions.

If the number of sessions is large, revoke in batches and monitor progress. While batch revocation is still underway, a credential/session version can act as an extra guard on each request. Do not rely solely on a background job running minutes later when immediate account lockout is required.

## 14. Protecting the Session Store and Backup Data

Redis/JDBC holds session data and may contain SecurityContext, principals, CSRF tokens, or personal data. Anyone with write access to the session store can attempt to forge or tamper with session state. Protect the backend:

- Place Redis/databases in a private network, never exposed directly to the Internet.
- Use TLS for connections when required by the environment.
- Grant least-privilege ACLs/roles to the application account.
- Separate runtime permissions from administrative/migration permissions.
- Manage secrets through a secret manager; never commit passwords to source control.
- Encrypt backups and restrict who can restore/export them.
- Restrict access to consoles, shells, and admin tools.
- Monitor unusual activity in the session keyspace/tables.

Do not treat cookie encryption as a substitute for protecting the repository. The cookie only carries the identifier; the actual session data still needs backend protection.

## 15. Testing Session Fixation and Replay

Testing requires an HTTP client capable of retaining and intentionally resending cookies. Pure browser tests sometimes automatically swap in new cookies and thus fail to prove that old IDs were revoked.

| Scenario | Execution | Expected Outcome |
|---|---|---|
| Login fixation | Create pre-login session, record ID A, log in, capture ID B | ID changes per policy; A cannot restore authenticated context |
| Session attributes | Set temporary data before login, then authenticate | Attributes are kept or dropped per chosen change/migrate/new strategy |
| Logout replay | Log in, copy ID, log out, resend old ID from another client | Server rejects or treats session as nonexistent |
| Expiration replay | Create short-timeout session, wait for expiry, resend ID | Session is not restored |
| ID rotation | Trigger step-up authentication or rotate ID | Old ID can no longer access the new session |
| Multi-instance | Create session on A, logout/rotate on B, replay old ID to A | All nodes reject the old ID |
| Cookie flags | Inspect Set-Cookie | Has appropriate Secure, HttpOnly, SameSite, Path, and Domain |
| Cookie deletion | Log out with custom cookie Path/Domain | Browser receives expired cookie with matching attributes |
| Concurrent requests | Keep one request running, log out from another request | Commit/rollback behavior complies with revocation policy |
| Password change | Revoke current and other sessions | No old session continues authenticating |
| Header resolver | Send old ID via header after revocation | Resolver does not restore deleted session |
| Replica/cache | Revoke on primary, then read via another node | No stale read path permits replay under security policy |

Servlet tests with MockMvc can verify login and logout responses, but proving old-ID replay requires capturing exact cookies before and after authentication and resending them manually. When using Spring Session Redis/JDBC, integration tests should use the same backend type as production and at least two application instances or contexts.

## 16. Example Replay Test Using an HTTP Client

A conceptual test scenario:

~~~text
1. Send GET /public so the server creates a pre-login session.
2. Save the initial session cookie A.
3. Send POST /login with valid credentials and cookie A.
4. Read the new Set-Cookie, call it B.
5. Verify B differs from A when session fixation protection is enabled.
6. Send an authenticated request with B and verify success.
7. Call POST /logout with B.
8. Resend a protected request using B in a fresh HTTP client.
9. Verify the request no longer carries the old session's Authentication.
10. Resend A and verify A also cannot restore the authenticated session.
~~~

Do not just compare strings A and B. What matters is checking server-side: ID A must not map to an authenticated SecurityContext, and ID B after logout must not be restored. Cookies can change for many reasons; the repository's updated state is the real proof of revocation.

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Session ID does not change after login | Session fixation protection disabled or custom auth flow bypasses strategy | Check session management and authentication success flow |
| Old ID still restores logged-in session | Only client cookie swapped; repository retains old mapping | Use server-side ID rotation API/strategy and test the repository |
| Old ID still works after logout | Only cookie deleted or only request context cleared | Invalidate session server-side and verify via replay |
| Cookie is not deleted | Name, Path, or Domain on deletion mismatches original cookie | Align CookieSerializer and logout cookie clearing |
| Cookie sent over HTTP | Missing Secure flag or proxy HTTPS detection misconfigured | Enable HTTPS, Secure, and trusted forwarded header configuration |
| JavaScript reads session cookie | Missing HttpOnly | Enable HttpOnly; also fix XSS |
| Cross-site request unexpectedly includes cookie | Unsuitable SameSite/CSRF policy | Choose SameSite and CSRF protection matching real flows |
| One node still accepts revoked session | Node uses different store/namespace or reads stale cache/replica | Align repositories and verify read-path consistency |
| Session outlives inactivity period | Timeout too long or background heartbeat refreshes last access | Review inbound activity, inactivity timeout, and absolute lifetime |
| Old sessions survive password change | Failed to revoke all sessions or not checking credential version | Use indexed lookup/revocation and check versions |

## 18. Implementation Principles

- Enable session fixation protection and rotate IDs after authentication; do not use the none strategy without proven compensating controls.
- Rotate IDs at privilege elevation or step-up authentication boundaries when policy requires.
- Let Spring Security/Spring Session perform server-side rotation rather than merely modifying client cookies.
- Protect session IDs with HTTPS, Secure, HttpOnly, SameSite, and never place IDs in URLs/logs.
- Defend against XSS and CSRF; cookie flags do not replace these controls.
- Logout must invalidate the session in the repository and delete the cookie with the exact name/Path/Domain.
- Test replaying old IDs after login, rotation, logout, expiration, and revocation.
- Use the same repository/namespace and an appropriately consistent read path across all instances.
- Revoke sessions on password change, account lockout, or significant privilege changes.
- Handle requests executing concurrently with logout/rotation according to clear policy.
- Protect Redis/JDBC, backups, secrets, and administrative access.
- Never log session IDs, cookies, tokens, or SecurityContext.

## References

- [Spring Security – Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Session – HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session – Customizing the Cookie](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP Session Fixation](https://owasp.org/www-community/attacks/Session_fixation)

Spring Session provides shared session storage and revocation; Spring Security provides session fixation protection and authentication controls. When IDs are rotated at authentication boundaries, cookies are protected, logout invalidates server-side state, and every instance checks the same authoritative session state, old IDs can no longer reopen a revoked session. Replay testing with the old ID itself is the most important verification that these defense layers work together.
