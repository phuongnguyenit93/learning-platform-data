# Long-lived cookies, long-lived sessions, and remember-me login are different mechanisms

In a Spring application, a browser may retain a cookie for days, the server may retain `HttpSession` data for hours, and Spring Security may automatically re-authenticate a user after the regular session has expired. These three behaviors are related, but they are not the same mechanism.

- A **long-lived session ID cookie** only controls how long the browser keeps and sends the session identifier.
- A **long-lived session** depends on the inactive interval and the storage policy of the Spring Session repository.
- **Remember-me login** is Spring Security's dedicated long-term authentication mechanism, using a remembered credential to recreate an `Authentication` when the user returns.

If you extend the cookie `Max-Age` without changing the server TTL, the cookie may still point to an expired session. If you extend the server TTL while the browser has already deleted the cookie, the client no longer has the ID to locate the session. If you use remember-me, Spring Security can re-authenticate and create a new session after the old session expires, depending on the application's session policy.

This lesson is set in the context of a Servlet application using Spring Session with Redis or JDBC and stateful Spring Security. The goal is to choose the right mechanism based on user experience, understand storage and authentication boundaries, and test logout, expiration, and credential revocation.

## 1. Three independent lifecycles

A single login can involve at least three types of data:

1. A cookie containing the session ID, such as **SESSION**.
2. An `HttpSession` record in Redis or JDBC.
3. A remember-me cookie and, with the persistent-token approach, a server-side token record.

These pieces of data have different lifecycles:

| Mechanism | Stored in | Expiration controlled by | Purpose |
|---|---|---|---|
| Session ID cookie | Browser cookie jar | Cookie Max-Age/Expires and browser policy | Send the session ID on subsequent requests |
| HttpSession | Spring Session repository | Max inactive interval / repository TTL | Maintain state between requests |
| Remember-me cookie | Browser cookie jar | Remember-me token validity and cookie expiry | Allow re-authentication after the session is gone |
| Persistent remember-me token | Server-side token repository | Token validity, rotation, and revocation | Verify and manage remembered credentials |

Do not call all three "remember me." A long-lived session ID cookie does not automatically enable Spring Security remember-me; a long session TTL does not automatically keep the cookie alive; a remember-me token is not a session ID.

## 2. What does a long-lived session ID cookie mean?

The session ID cookie is the vehicle for the browser to send back the session identifier. With Spring Session Servlet, the cookie resolver commonly uses the name **SESSION**. The cookie can be a session cookie—usually discarded by the browser when the browser session ends—or a persistent cookie with `Max-Age`/`Expires`.

Spring Session allows customizing the cookie with `DefaultCookieSerializer`:

~~~java
@Bean
public CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    serializer.setCookieMaxAge(Duration.ofDays(7));
    return serializer;
}
~~~

The example above keeps the session ID cookie alive for up to seven days on the browser side. It does not change the session lifetime in Redis/JDBC. `setCookieMaxAge` only affects the cookie; repository timeout is configured separately.

Key points to keep in mind:

- A persistent cookie may be retained after closing the browser, depending on the browser and its settings.
- A session cookie is typically managed by the browser per browser session; browser session restore can change this behavior.
- Deleting the cookie causes the client to lose the session ID, but does not necessarily delete the server record immediately.
- A cookie still existing does not prove that the session in the repository is still valid.
- Never put the session ID in URLs or store it in logs as a substitute for cookies.

If a long-lived cookie is needed, decide its lifetime based on whether the device is shared or personal, the sensitivity of the data, and the ability to revoke it if the device is lost.

## 3. A long-lived session is a server-side policy

`HttpSession` has a maximum inactive interval, typically represented by `maxInactiveInterval`. Spring Session stores this metadata in the repository. When a session is not accessed within the configured duration, the repository considers the session expired and stops restoring it as a valid session.

Example configuration for a 30-minute timeout:

~~~yaml
spring:
  session:
    timeout: 30m
~~~

With Java configuration enabling Redis-backed sessions, the timeout can also be set using the API of the version in use:

~~~java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class SessionConfiguration {
}
~~~

For JDBC, you need the appropriate Spring Session JDBC module and configuration; expiration metadata is stored in the session table and a cleanup job handles expired records according to the repository mechanism.

Session timeout is different from cookie `Max-Age`:

- The cookie may last seven days while the server session only lasts 30 minutes of inactivity.
- The server session may be kept longer than the cookie, while the browser has deleted the cookie and therefore no longer has the ID to recover it.
- A valid request may update the last accessed time and extend the expiration timestamp according to the repository policy.
- Exact expiration timing and cleanup behavior depend on the repository; do not rely on when a key/row is physically deleted to enforce access control.

Extending the session timeout increases the lifetime of authenticated state and server-side session data. Only do so when there is a clear business requirement and after assessing the risks of lost or shared devices.

## 4. Example of a cookie outliving the session

Suppose an application configures:

- `SESSION` cookie `Max-Age`: 7 days.
- `HttpSession` max inactive interval: 30 minutes.
- Remember-me: not enabled.

A user logs in at 09:00 and then does not access the application for two hours. The browser still holds the `SESSION` cookie, but the repository expired the session after 30 minutes of inactivity.

When the user returns at 11:00:

1. The browser sends the old `SESSION` cookie.
2. Spring Session looks up the session ID in the repository.
3. The session is no longer valid or has been cleaned up.
4. The request is processed as having no authenticated session.
5. If the endpoint creates a session, the application may create a new session without an `Authentication`.

Result: a long-lived cookie does not preserve logged-in state once the server-side session has expired. The user must log in again unless another long-term authentication mechanism is in place.

## 5. What is Spring Security remember-me?

Remember-me is an authentication mechanism that allows Spring Security to automatically restore an `Authentication` when the user returns and their regular login session is gone. When login succeeds and the user checks "Remember me," the application issues a remember-me cookie with a longer lifetime than the regular session.

On a subsequent request, if the `SecurityContext` has no `Authentication` but a valid remember-me cookie is present, `RememberMeAuthenticationFilter` calls `RememberMeServices` to verify the credential. If valid, Spring Security creates a `RememberMeAuthenticationToken` and sets the `Authentication` in the `SecurityContext`. Depending on the `SecurityContextRepository` and `SessionCreationPolicy`, the context may be saved into a new `HttpSession` so subsequent requests continue using a stateful session.

General flow:

    User logs in
           |
           +--> Authentication succeeds
           |        |
           |        +--> Save SecurityContext to HttpSession
           |        |
           |        +--> If remember-me selected:
           |                 issue remember-me cookie
           |
           v
    Regular session expires
           |
           v
    User returns, sends remember-me cookie
           |
           v
    RememberMeAuthenticationFilter
           |
           v
    RememberMeServices verifies token
           |
           v
    Create RememberMeAuthenticationToken
           |
           v
    SecurityContext is populated
           |
           v
    New HttpSession may be created/saved per policy

Remember-me does not preserve the old `HttpSession`. It enables re-authentication via a remembered credential. A shopping cart or wizard state stored in the expired session may be gone; only state restored from another source or recreated will exist.

## 6. Configuring remember-me in Spring Security

With form login, users typically check a checkbox named `remember-me`. Spring Security supports configuring remember-me via the DSL.

Basic example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        UserDetailsService userDetailsService) throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/public/**").permitAll()
            .requestMatchers("/account/**").authenticated()
            .anyRequest().denyAll()
        )
        .formLogin(Customizer.withDefaults())
        .rememberMe(remember -> remember
            .key("load-this-from-secret-configuration")
            .tokenValiditySeconds(14 * 24 * 60 * 60)
            .userDetailsService(userDetailsService)
        )
        .build();
}
~~~

This example sets the remember-me validity period to 14 days. The `key` value in the example is just a placeholder; production must load the secret from a secret manager or secure configuration and never commit it to source control.

Common configuration options:

| Option | Meaning |
|---|---|
| `key` | Secret used in the token creation/verification mechanism of the remember-me service |
| `tokenValiditySeconds` | Token validity duration |
| `userDetailsService` | Loads the user and checks account status when re-authenticating |
| `rememberMeParameter` | Form parameter name for the checkbox |
| `rememberMeCookieName` | Name of the remember-me cookie |
| `tokenRepository` | Token store when using the persistent-token approach |

Remember-me requires a way to load user details, typically via `UserDetailsService`. If an application implements a custom authentication mechanism or supports multiple client types, clearly define which flows are allowed to issue remember-me cookies. Never issue remembered credentials for accounts that have not authenticated successfully.

## 7. Two remember-me implementation approaches

Spring Security has two common approaches:

1. Token-based remember-me: the token is verified using data in the cookie, its expiration time, and a signature/hash bound to user details and a key.
2. Persistent-token remember-me: the cookie carries a random token whose corresponding state is stored in a server-side repository.

| Characteristic | Token-based | Persistent-token |
|---|---|---|
| Server state | No per-device token record needed | Stores token/series in `PersistentTokenRepository` |
| Per-device revocation | Harder without a denylist or separate keys | Can be managed per series/token if the repository and service support it |
| Reused old token detection | Lacks the rotation/series mechanism of persistent-token | Can detect an old token after rotation and handle suspected theft |
| Operations | Fewer storage components | Requires a dedicated token schema or repository |
| Best suited for | Simple requirements where coarse revocation is acceptable | Multi-device management and server-side token revocation |

With the token-based approach, the token is typically bound to the username, expiration timestamp, key, and authentication data such as the password hash. When the password or key changes, old tokens may become invalid. The ability to revoke a single browser/device individually is limited because the server does not keep a separate record per token.

With the persistent-token approach, each browser/client receives a token bound to a series and a token value. The server stores a record for verification. After successful use, the token can be rotated. If an old, previously replaced token reappears, the standard implementation can treat it as a sign of token theft/cloning and revoke the user's tokens. Consult the documentation for your specific version to understand the exact behavior and revocation scope.

## 8. Configuring persistent remember-me tokens

Spring Security provides `PersistentTokenRepository` to store tokens. With JDBC, you can use `JdbcTokenRepositoryImpl` and the corresponding remember-me token schema.

Example:

~~~java
@Bean
PersistentTokenRepository persistentTokenRepository(DataSource dataSource) {
    JdbcTokenRepositoryImpl repository = new JdbcTokenRepositoryImpl();
    repository.setDataSource(dataSource);
    return repository;
}
~~~

Then configure remember-me:

~~~java
.rememberMe(remember -> remember
    .key("load-this-from-secret-configuration")
    .tokenValiditySeconds(14 * 24 * 60 * 60)
    .userDetailsService(userDetailsService)
    .tokenRepository(persistentTokenRepository)
)
~~~

The JDBC schema for persistent remember-me tokens is Spring Security's own data, not Spring Session's `SPRING_SESSION` table. The application must create the schema according to the Spring Security documentation and database version. Do not confuse the persistent remember-me token repository with Spring Session's `SessionRepository`.

Storing sessions in Redis while storing remember-me tokens in JDBC is a valid architecture as long as it is designed and operated clearly. The two stores serve two different types of data. Ensure backup, access control, expiration, and availability for both.

## 9. Remember-me is not a long session TTL

A common design mistake is extending `maxInactiveInterval` to several days and calling it remember-me. That only keeps the server session alive longer. If the session holds the `SecurityContext`, the user can remain authenticated from that session for a long time without an independent re-authentication mechanism.

Remember-me has a different goal: when the regular session expires, a separate credential can restore `Authentication`. This allows keeping the session timeout shorter to limit the lifetime of session state while still providing a convenient login experience.

| Goal | Mechanism to consider |
|---|---|
| Keep a shopping cart for a long time | Store the cart in a business store or carefully increase session TTL |
| Keep an inactive logged-in session alive longer | Increase session timeout if security policy permits |
| Auto-reauthenticate after session expiration | Spring Security remember-me |
| Let the browser retain the session ID after closing | Persistent session cookie, while the server session keeps its own TTL |
| Revoke remembered tokens per device | Persistent-token approach or a dedicated device credential model |

Do not use remember-me as a substitute for long-term business data persistence. If users need a shopping cart to persist across logins or devices, store the cart by user ID in a business database/service.

## 10. Trust level of remember-me authentication

Remember-me authentication should not be treated as equivalent to a user who just entered their password or completed MFA. Spring Security can distinguish a remember-me `Authentication` from a fully authenticated `Authentication` via `AuthenticationTrustResolver`.

This allows the application to require stronger authentication for sensitive operations:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/account/profile").authenticated()
    .requestMatchers("/payments/confirm").fullyAuthenticated()
);
~~~

In this example, a user with remember-me authentication can access their profile if policy permits, but needs full authentication before confirming a payment.

Operations that should consider step-up authentication:

- Changing password or login email.
- Adding or removing MFA methods.
- Viewing or changing sensitive payment details.
- Transferring funds or approving transactions.
- Creating API keys or changing account permissions.
- Revoking trusted devices.

A remember-me cookie is a bearer credential. Anyone holding a valid cookie may be authenticated as that user. Restrict privileges and require re-authentication for high-risk actions.

## 11. Cookie attributes and protecting remember-me credentials

Remember-me cookies need protection similar to session cookies:

- Transmit only over HTTPS; enable `Secure`.
- Enable `HttpOnly` so JavaScript cannot read the cookie.
- Choose `SameSite` appropriate for login and redirect flows.
- Restrict `Domain` and `Path`.
- Never write cookies into access logs, traces, or telemetry.
- Use sufficiently random tokens with the shortest lifetime that meets UX needs.
- Never store raw passwords in the cookie.
- Provide revocation on logout, password change, or account lock.

The remember-me cookie usually has a distinct name, such as `remember-me`; the session ID cookie is usually `SESSION`. Never use the same name for both credential types. That helps browsers, proxies, and operations teams distinguish their roles properly.

If the application needs to customize cookie attributes issued by the remember-me service, use configuration or a custom `RememberMeServices` supported in your Spring Security version. Do not assume Spring Session's `DefaultCookieSerializer` also controls Spring Security's remember-me cookie; the two components issue cookies independently.

`SameSite` does not replace CSRF protection. If the application uses cookies sent automatically with requests, maintain an appropriate CSRF policy. Nor does CORS prevent XSS from using credentials on the same origin.

## 12. Logout must revoke both the session and remember-me credentials

Logout must handle both the current session and remembered credentials. If you only invalidate `HttpSession` while the remember-me cookie remains valid, the next request can automatically re-authenticate the user and create a new session. This can make users think logout does not work.

In standard Spring Security configuration, `RememberMeServices` participates in logout via `LogoutHandler` to delete the cookie and process the token according to the implementation. When writing or replacing logout handlers, verify that the remember-me service is still invoked.

Example logout configuration:

~~~java
http.logout(logout -> logout
    .logoutUrl("/logout")
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("SESSION")
);
~~~

Here `SESSION` is the session ID cookie. The remember-me cookie should be cleared by the configured `RememberMeServices`. If managing cookies manually or using a custom service, delete the exact remember-me cookie and revoke the corresponding server-side token.

Logout steps should include:

1. Identify the current principal.
2. Clear `Authentication`/`SecurityContext` per the logout flow.
3. Invalidate `HttpSession` so Spring Session removes the session from Redis/JDBC.
4. Delete the session ID cookie on the client.
5. Delete the remember-me cookie.
6. Revoke the persistent remember-me token per policy.
7. Record an audit event without raw credentials.

Deleting the cookie in the browser without revoking the token on the server may be insufficient, especially if the token was copied. Conversely, revoking server-side when the response never reaches the browser may cause the browser to keep sending the old token; the server must reject that token.

## 13. Single-device logout and all-device logout

A user can have multiple browser profiles and multiple remember-me tokens. Each device may have its own session and its own remember-me credential.

With the persistent-token approach, the repository stores series/tokens per user. This enables per-device token management if the application provides the appropriate UI and service. However, the specific revocation API depends on the `PersistentTokenRepository` and `RememberMeServices` in use.

Goals to distinguish:

| Action | Session | Remember-me token |
|---|---|---|
| Logout current session | Invalidate current session | Clear/revoke current remembered credential via service |
| Logout one device | Delete sessions tied to that device | Revoke the token/series of that device |
| Logout all devices | Delete all sessions for the principal | Revoke all remember-me tokens for the principal |
| Change password | May revoke sessions per policy | Token-based usually becomes invalid if hash depends on password; persistent tokens require explicit revocation |
| Lock account | Block `Authentication` and revoke sessions | Revoke remembered tokens and check account status during auto-login |

Do not assume deleting all Spring Session records automatically deletes persistent remember-me tokens. These are two separate repositories and two separate lifecycles. If the product requires "log out everywhere," the service must coordinate both.

With token-based remember-me that has no per-device records, individual revocation is harder. You may need to rotate the key, change the password, or maintain a denylist/credential version; these options have broader impact. If per-device management is needed, persistent-token or a device credential repository is usually easier to control.

## 14. Handling password changes, account locks, and token revocation

Remember-me is only safe when every auto-authentication checks current account status. `UserDetailsService` or the corresponding authentication mechanism must reflect disabled, locked, expired accounts or changed credentials.

Key business events that should trigger revocation policies:

- User changes password.
- Administrator locks the account.
- User reports a lost device.
- Token reuse is detected after rotation.
- User selects logout all devices.
- Account enables MFA or changes security policy.

For persistent tokens, you can delete a user's token records or a specific token series according to the repository/service. For token-based tokens, changing the password/key can invalidate old tokens, but you must understand the impact across all devices.

Do not rely solely on cookie expiration. The server must reject tokens that have been revoked or no longer match account status. For sensitive endpoints, check account status and require stronger authentication even when the remember-me token is still valid.

## 15. Interaction between remember-me and SessionCreationPolicy

Remember-me creates an `Authentication` for the request, but whether that `Authentication` is saved into `HttpSession` depends on `SecurityContextRepository` and `SessionCreationPolicy`.

| SessionCreationPolicy | Impact on HttpSession |
|---|---|
| `ALWAYS` | Security chain creates a session when needed per policy |
| `IF_REQUIRED` | Creates a session when a security component or application needs one |
| `NEVER` | Does not proactively create a session, but can use an existing one |
| `STATELESS` | Does not use `HttpSession` to store `SecurityContext` |

If the application wants remember-me to re-authenticate and then persist login state across requests via `HttpSession`, configure an appropriate stateful policy, usually `IF_REQUIRED`. If set to `STATELESS`, do not expect `SecurityContext` to be saved into a session after remember-me; each request must authenticate according to the designed stateless mechanism.

Test the actual configuration, because custom endpoints or filters may also create sessions. `SessionCreationPolicy.STATELESS` does not prevent business code from calling `request.getSession()` to store its own data; it only controls how Spring Security uses the session for the security context.

## 16. Multi-instance operations

In a multi-instance environment, the Spring Session repository shares `HttpSession` across nodes. Remember-me credentials must also be verified consistently across all instances.

With token-based remember-me, instances must use the same `key` and the same way of loading `UserDetails`. If keys differ, a token issued on node A may be rejected by node B.

With the persistent-token approach:

- Instances share the same `PersistentTokenRepository`.
- Schema and serialization are compatible.
- Each instance uses the same key/configuration.
- Token rotation and reuse detection behave consistently.
- System clocks are synchronized for expiry checks.
- Logout or revocation on node A takes effect when the next request hits node B.

Key test flow:

    Login on instance A
          |
          +--> SESSION cookie
          |
          +--> remember-me cookie
          |
          v
    Session expires or is deleted
          |
          v
    Request returns to instance B
          |
          v
    B verifies remember-me token
          |
          v
    B loads current user and creates Authentication
          |
          v
    SecurityContext is populated
          |
          v
    New session may be saved into shared repository

If instances A and B do not share the remember-me key or token repository, users may succeed with remember-me login on one node but fail randomly when the load balancer routes to another node.

## 17. Testing the separate lifecycles

Do not only test that the remember-me checkbox produces a cookie. Test the independent lifecycles and the interactions between them.

Cases to include:

1. Log in without checking remember-me; verify only session credentials are issued per configuration.
2. Log in with remember-me checked; verify the remember-me cookie is issued with the expected expiration.
3. Let the session expire while remember-me is still valid; verify the next request is re-authenticated per policy.
4. Let remember-me expire; verify requests no longer auto-authenticate.
5. `SESSION` cookie still present while server session has expired; verify the old session is not restored.
6. Server session still present while browser loses the cookie; verify the client cannot look up the session without the ID.
7. Logout; verify the session is deleted and the remember-me token/cookie is revoked.
8. Resubmit an old persistent token after rotation; verify reuse detection behavior per implementation.
9. Change password or lock user; verify remember-me no longer grants `Authentication` against policy.
10. Verify `fullyAuthenticated` endpoints reject remember-me authentication when strong authentication is required.
11. Log in from two browser profiles and verify tokens/series are managed independently when using persistent-token.
12. Log out one device and verify other devices remain active per policy.
13. Log out all devices and verify both sessions and remember-me credentials are revoked.
14. Send requests across two instances and verify identical authentication results.
15. Verify cookie flags `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`.
16. Verify logs/proxies/traces do not record session IDs or remember-me tokens.

Use `MockMvc` for filter chain and cookie behavior; use real JDBC/Redis repositories or a compatible integration environment to verify session TTL and persistent-token persistence. Do not use mocks to conclude that TTL or token rotation works in production.

## 18. Troubleshooting common issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Browser holds cookie but user is logged out | Server session expired | Check cookie `Max-Age` and repository timeout separately |
| User is auto-logged back in after logout | Remember-me cookie/token not revoked | Check `RememberMeServices` and logout handlers |
| Remember-me cookie present but creates no `Authentication` | Expired token, different key, invalid user, or repository cannot find token | Check clock, key, `UserDetailsService`, and token store |
| Node A accepts token, node B rejects | Key or token repository not shared | Compare instance configurations |
| Logging out one device logs out all devices | Service deletes tokens by user instead of series/device | Check revocation scope |
| Password changed but old token still works | Persistent token not revoked or user state not checked | Revoke token and check account status |
| New session not created after remember-me | `STATELESS` policy or `SecurityContextRepository` does not save session | Check `SessionCreationPolicy` and context saving |
| Remember-me cookie dropped by browser | Inappropriate `Secure`/`SameSite`/`Domain`/`Path` | Check `Set-Cookie` and browser policy |
| Auto-logged in but payment operation denied | Endpoint requires `fullyAuthenticated` | This may be the intended security behavior |

When investigating, inspect the session cookie, session record, remember-me cookie, remember-me token repository, and generated `Authentication` separately. Do not diagnose issues from a single cookie alone.

## 19. Policy selection workflow

When designing "Remember me," answer these questions:

1. Does the user need to stay logged in after closing the browser, or only keep the session alive while active?
2. Is the device personal or shared?
3. How long does the server session timeout need to be?
4. How long can a remember-me token live?
5. Is per-device logout required?
6. Is detection of cloned/reused tokens required?
7. Should changing password or locking an account revoke all tokens?
8. Which operations require full authentication or MFA?
9. Do all instances share the same key and token repository?
10. Can users view and manage remembered devices?

Selection guide:

| Requirement | Appropriate approach |
|---|---|
| No need to stay logged in after closing browser | Session cookie + session timeout |
| Want to retain session ID after browser close, while keeping short session timeout | Persistent session cookie; understand server session may expire sooner |
| Want auto-reauthentication after session expiration | Spring Security remember-me |
| Need per-device remember-me revocation | Persistent-token approach or device credential store |
| Need log out everywhere | Revoke both Spring Session records and remember-me tokens |
| Business data must persist for days | Store in business database/service, do not rely on session |

## Conclusion

A long-lived session ID cookie, a long `HttpSession` timeout, and Spring Security remember-me are three mechanisms with independent lifecycles. Cookie `Max-Age` only controls how long the browser keeps the ID; Spring Session timeout determines whether the server still accepts the session; the remember-me cookie is a separate credential for Spring Security to create a new `Authentication` when the regular session is gone. Keep session timeouts appropriate, choose token-based or persistent-token remember-me based on revocation needs, require `fullyAuthenticated` for sensitive operations, coordinate logout to remove both sessions and tokens, and test across multiple instances.
