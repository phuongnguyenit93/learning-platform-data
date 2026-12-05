# Coordinating remember-me with a customized DefaultCookieSerializer

In a Servlet application using Spring Session and Spring Security, the browser may hold two different types of cookies: the session ID cookie managed by Spring Session and the remember-me cookie issued by Spring Security. Both cookies may appear together on the same request, but they have distinct purposes, lifetimes, and verification mechanisms.

`DefaultCookieSerializer` specifies how Spring Session reads and writes the cookie carrying the session ID, commonly named `SESSION`. It does not format, verify, or renew the remember-me cookie. The remember-me cookie is managed by Spring Security's `RememberMeServices`. When customizing session cookies, keep both mechanisms separate and configure them to coordinate on domain, path, HTTPS, `HttpOnly`, `SameSite`, lifetimes, and logout.

## 1. Two cookies, two responsibilities

| Cookie | Managing component | Value carried | Role |
|---|---|---|---|
| `SESSION` (or `JSESSIONID` if configured with that name) | Spring Session via `CookieSerializer` | Opaque session ID | Restores the server-side session, including `SecurityContext` and attributes |
| `remember-me` (common default name) | Spring Security `RememberMeServices` | Remember-me token | Automatically re-authenticates the user when the current session no longer holds authentication state |

The session cookie is a lookup key for a server-side Web/HTTP session. The remember-me cookie is a credential that allows recreating authentication state after the session expires. Therefore, remember-me typically has a longer lifetime than the session cookie and must be protected as an authentication secret.

An example response may contain two separate headers:

```http
Set-Cookie: SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: remember-me=series-and-token; Path=/; Max-Age=1209600; Secure; HttpOnly; SameSite=Lax
```

The values above are illustrative only. Token format depends on the `RememberMeServices` implementation; do not build tokens manually by concatenating strings like the example. Both cookies can share the same host and path while remaining two independent cookies because their names differ.

## 2. DefaultCookieSerializer manages the session cookie

Spring Session uses `CookieHttpSessionIdResolver` paired with `CookieSerializer` to exchange the session ID over HTTP. `DefaultCookieSerializer` is the common implementation. Commonly customized properties include:

- Cookie name, such as `SESSION`.
- `Path` and `Domain`.
- `Secure` so it is sent only over HTTPS.
- `HttpOnly` so JavaScript cannot read the cookie directly.
- `SameSite` to control certain cross-site contexts.
- `Max-Age` if you want the browser to persist the cookie across browser restarts.

Example session cookie configuration:

```java
@Configuration
class SessionCookieConfiguration {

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
}
```

This bean is used by Spring Session to read and write the cookie carrying the session ID. It does not change the remember-me cookie name, nor does it alter the validity duration of the remember-me token.

In HTTPS production deployments, enable `Secure`. If TLS terminates at a reverse proxy, configure forwarded headers and trust only controlled proxies so the application detects the external scheme accurately. If the application does not recognize that the original request was HTTPS, the cookie serializer may misjudge adding the `Secure` attribute when using auto-detection mode.

`Path=/` allows the cookie to be sent to every path on the host. If multiple independent applications share the same host, consider scoping the path to the context path to avoid sending the cookie more broadly than necessary. Only set a shared domain across subdomains when sharing the cookie is genuinely required and the trust boundary has been evaluated.

## 3. The remember-me cookie is managed by Spring Security

Spring Security provides the remember-me mechanism for Servlet applications. When a user logs in and selects the "remember me" option, `RememberMeServices` issues a dedicated cookie. On a later request, if `SecurityContext` does not yet hold an `Authentication`, the remember-me filter can use the cookie to re-authenticate the user.

There are two common implementation approaches:

1. **Token-based remember-me:** the cookie contains identifier data, an expiration time, and a signature generated from a secret key and user information. The server verifies the signature when the token is used.
2. **Persistent-token remember-me:** the cookie carries a `series` and `token` pair; the server stores the corresponding token in `PersistentTokenRepository`, typically via JDBC. The token is rotated on successful use, helping detect certain cases of stolen and replayed tokens.

Token-based is simpler in terms of storage, but harder to revoke per device before expiration without adding extra management mechanisms. Persistent-token requires a storage table and update operations, yet supports per-user/series revocation and token reuse detection per Spring Security's mechanism.

Remember-me is not a session ID and is not used by the Spring Session repository to look up a `WebSession`. When remember-me authenticates successfully, Spring Security creates an `Authentication` for the request and may save `SecurityContext` into a new session via `SecurityContextRepository`.

## 4. Configuring remember-me with a persistent token repository

Example Spring Security Servlet configuration using JDBC to store persistent remember-me tokens:

```java
@Configuration
class SecurityConfiguration {

    @Bean
    PersistentTokenRepository persistentTokenRepository(DataSource dataSource) {
        JdbcTokenRepositoryImpl repository = new JdbcTokenRepositoryImpl();
        repository.setDataSource(dataSource);
        return repository;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            PersistentTokenRepository tokenRepository,
            UserDetailsService userDetailsService) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .rememberMe(remember -> remember
                .rememberMeParameter("remember-me")
                .rememberMeCookieName("remember-me")
                .tokenValiditySeconds(14 * 24 * 60 * 60)
                .tokenRepository(tokenRepository)
                .userDetailsService(userDetailsService)
                .useSecureCookie(true));

        return http.build();
    }
}
```

This snippet illustrates a Servlet configuration. It requires a `DataSource`, a `UserDetailsService`, and a persistent login schema matching your Spring Security version. When using `JdbcTokenRepositoryImpl`, the `persistent_logins` table typically has columns `username`, `series`, `token`, and `last_used`; use the corresponding official schema script or application-managed migrations.

`rememberMeParameter` must match the checkbox field name in the login form. Unless `alwaysRemember(true)` is specified, the user typically must submit the remember-me parameter on login to request a long-lived cookie. `tokenValiditySeconds` is the remember-me token lifetime, not the session timeout.

In multi-instance applications, all instances must share the persistent token repository and use the same authentication configuration. If using token-based remember-me, the signing key must be securely managed and consistent across instances; never hard-code secret keys into source code.

## 5. DefaultCookieSerializer does not configure the remember-me cookie

Keep this in mind when customizing cookies:

- `CookieSerializer` is invoked by Spring Session when reading or writing the session ID.
- Spring Security's `RememberMeServices` creates, validates, and deletes the remember-me cookie.
- `tokenValiditySeconds` controls the remember-me token lifetime on the Spring Security side.
- Session timeout controls the maximum inactive duration of the server-side session.

For example, renaming the session cookie:

```java
serializer.setCookieName("APP_SESSION");
```

Only the session cookie changes to `APP_SESSION`. The remember-me cookie keeps the name configured by Spring Security, such as `remember-me`. Conversely, changing `.rememberMeCookieName("persistent-login")` only renames the remember-me cookie; it does not change the session cookie name.

If you need to customize `Secure`, `HttpOnly`, `SameSite`, `Domain`, or `Path` for the remember-me cookie, configure them separately on the `RememberMeServices`/Spring Security implementation according to your project version's API. Do not assume `DefaultCookieSerializer` applies those attributes to every response cookie. Inspect the `Set-Cookie` headers for both cookies directly in integration tests.

## 6. Session expiration and remember-me are two separate clocks

Suppose the session timeout is 30 minutes of inactivity, while the remember-me token validity is 14 days:

1. The user logs in and selects remember-me.
2. Spring Security creates a remember-me cookie with a longer expiration.
3. Spring Session saves `SecurityContext` into the session and issues the session cookie.
4. After 30 minutes of inactivity, the session logically expires and can no longer be restored.
5. The browser can still send the remember-me cookie if the token has not expired.
6. Spring Security verifies the remember-me token and re-authenticates the user.
7. A new `SecurityContext` is created; the application may save the context into a new `WebSession` and issue a new session ID.

```mermaid
sequenceDiagram
    participant B as Browser
    participant SS as Spring Security
    participant SP as Spring Session
    participant R as Session/Token store
    B->>SS: Login + remember-me checkbox
    SS->>SP: Save SecurityContext to session
    SP->>R: Save session
    SS-->>B: Set-Cookie remember-me
    SP-->>B: Set-Cookie SESSION
    Note over B,R: Session expires after 30 minutes of inactivity
    B->>SS: Subsequent request with remember-me cookie
    SS->>R: Verify persistent token
    R-->>SS: Token valid
    SS->>SP: Create/save new session with SecurityContext
    SP->>R: Write new WebSession
    SS-->>B: Response with new session cookie
```

The diagram shows the general idea. Filter order and session creation details depend on the Spring Security/Spring Session configuration. The key takeaway is that remember-me can re-authenticate after the session expires, whereas the old session cookie does not bring the expired session back to life.

## 7. Cookie Max-Age does not replace server-side timeout

Cookie `Max-Age` controls how long the browser keeps the cookie. Session timeout and remember-me token validity are server-enforced lifetimes. These values can differ:

| Lifetime | Controlling component | Outcome when expired |
|---|---|---|
| Session timeout | Spring Session/repository | Session is no longer restored as valid |
| Session cookie Max-Age | `DefaultCookieSerializer` | Browser stops storing/sending session ID per cookie expiry |
| Remember-me token validity | Spring Security `RememberMeServices` | Remember-me credential is no longer accepted |
| Remember-me cookie Max-Age | Spring Security cookie writer | Browser stops storing/sending remember-me token |

Do not set `DefaultCookieSerializer.cookieMaxAge` to 14 days and conclude that the user now has remember-me. That only makes the browser keep the session ID longer; if the session has expired or been deleted on the server, the ID still cannot restore the session. Remember-me must be configured through Spring Security.

Similarly, a remember-me cookie may remain in the browser after the token has been revoked or expired on the server. Every auto-login request must still be verified by `RememberMeServices` and `UserDetailsService`.

## 8. Filter order: Spring Session must wrap the request before Spring Security

In a Servlet application, Spring Session's `SessionRepositoryFilter` must run before the Spring Security filter chain. This ensures that when Spring Security reads or writes `HttpSession` to store `SecurityContext`, it operates on the session managed by Spring Session rather than the container's local session manager.

High-level flow:

1. `SessionRepositoryFilter` reads the session ID from the `SESSION` cookie (or configured name).
2. The filter wraps the request/response so `HttpSession` passes through Spring Session.
3. The Spring Security filter chain loads `SecurityContext` from the session.
4. If the context is absent and a valid remember-me cookie is present, the remember-me filter authenticates the user.
5. The new `SecurityContext` is saved into the wrapped `HttpSession`.
6. When the response finishes, Spring Session persists the session and `DefaultCookieSerializer` handles the session cookie.

If filter order is wrong or a filter running before `SessionRepositoryFilter` calls `request.getSession()`, the container may create its own native session. Common symptoms include seeing both `JSESSIONID` and `SESSION`, or `SecurityContext` being stored in the container session instead of the Spring Session store. Check filter registration order and any component that accesses the session early.

Do not manually register an extra `SessionRepositoryFilter` if Spring Boot/Spring Session already registers it automatically. Duplicate registration can create two session management layers and cause unpredictable behavior.

## 9. Logout must handle both session and remember-me

A complete logout in an application with remember-me must handle the following state:

- Clear the current `SecurityContext`.
- Invalidate the server-side session so the old session ID can no longer be restored.
- Delete the session cookie in the browser with the matching name, domain, and path.
- Delete the remember-me cookie in the browser.
- With persistent-token remember-me, revoke the token stored in `PersistentTokenRepository` per Spring Security's mechanism.

When using Spring Security's default logout with remember-me configuration, the logout filter coordinates handlers to clear security state and calls `RememberMeServices` to delete the cookie/token. If replacing logout handlers or writing a custom logout endpoint, verify that both the session and remember-me token are revoked.

Logout should use `POST` and keep CSRF protection enabled for cookie-based applications. Do not design a `GET` endpoint that another website could trigger to log users out or alter user state.

Example default logout configuration:

```java
http
    .formLogin(Customizer.withDefaults())
    .rememberMe(remember -> remember
        .tokenRepository(tokenRepository)
        .userDetailsService(userDetailsService))
    .logout(logout -> logout
        .logoutUrl("/logout"));
```

This is an illustrative configuration; with default CSRF enabled, the client must send the CSRF token on the `POST` logout. If the application has a custom `LogoutHandler`, test the token repository and response cookies after logout.

## 10. Revoking remember-me on account changes

Remember-me is a long-lived credential, so revocation policies are needed when:

- The user explicitly logs out of all devices.
- The password is changed or reset.
- The account is locked, disabled, or suspected of compromise.
- A device is lost or abnormal token usage is detected.
- An administrator revokes all login sessions.

With `PersistentTokenRepository`, the application can delete tokens by username using the appropriate API, such as `removeUserTokens(username)`. During normal logout, persistent remember-me services can also revoke tokens for the authenticated user. On password change or account lock flows, invoke the corresponding revocation mechanism instead of merely rotating the session ID.

With token-based remember-me, changing the password may invalidate old token signatures if the signature is derived from the current password; however, do not rely on that behavior as the sole revocation policy across all implementations. Check your `RememberMeServices` type, key, user lookup, and how your application manages accounts.

## 11. Protecting session and remember-me cookies

Both the session ID and remember-me token are bearer credentials. Anyone obtaining a valid value can attempt to hijack the session or auto-authenticate. Both cookies must be protected:

| Attribute | Session cookie | Remember-me cookie |
|---|---|---|
| `Secure` | Enable in HTTPS production | Enable in HTTPS production |
| `HttpOnly` | Should be enabled | Should be enabled |
| `SameSite` | Choose based on app and SSO flows | Choose compatible with login/SSO flows while reducing cross-site exposure |
| `Domain` | Restrict to required host/subdomain | Scope independently as needed |
| `Path` | Restrict to application if possible | Set so cookie is sent to endpoints needing remember-me handling |
| `Max-Age` | Typically session cookie unless otherwise required | Based on token validity and remember-me policy |

`HttpOnly` prevents JavaScript from reading the cookie via browser APIs, but does not prevent XSS from issuing requests on the user's behalf. `SameSite` reduces certain cross-site requests but does not replace CSRF protection. HTTPS protects cookies in transit; it does not protect cookies from malware or malicious extensions on the user's device.

Never log cookie values. At reverse proxies, API gateways, and tracing systems, mask `Cookie` and `Set-Cookie` or strip sensitive headers from logs.

## 12. Domain and path must be compatible between both cookies

The session and remember-me cookies may have different paths/domains. If a user accesses an application under context path `/shop`, while the remember-me cookie is only sent to `/login` or the session cookie is restricted to another path, some requests may receive one cookie without the other.

When configuring multiple subdomains:

- Only use a shared domain when subdomains lie within the same trust boundary.
- Avoid giving the remember-me cookie a broader domain than necessary; the token carries long-lived authentication value.
- Ensure login, logout, and endpoints requiring auto-authentication receive the remember-me cookie.
- When changing path or domain, expire the old cookie using the exact name/domain/path tuple used to create it; a cookie with the same name but a different path can still linger.

Never use the same cookie name for both the session ID and the remember-me token. The two values have different formats and handling; colliding names can cause the browser to send ambiguous values and the server to decode them incorrectly.

## 13. Multi-instance scenarios

In a multi-instance Spring Boot system, sessions and remember-me must be shared consistently:

1. All instances share the same Spring Session repository or compatible session store.
2. All instances use the same session cookie name, domain/path, and serializer.
3. All instances share the same `PersistentTokenRepository` when using persistent remember-me.
4. All instances share the same `UserDetailsService` logic and account status checks.
5. For token-based remember-me, all instances share the same securely managed key.
6. `SecurityContext`/principals serialize in a format readable by all instances.

If instance A issues a remember-me token but instance B cannot find the persistent token in a separate database, auto-login will fail. If A and B have different keys in token-based mode, B may fail to verify signatures issued by A. Sticky sessions do not solve the requirement that any instance must be able to verify tokens.

During rolling updates, test logging in on instance A, letting the session expire, and then sending a request with the remember-me cookie to instance B. Verify B validates the token, creates a new Web/HttpSession, saves `SecurityContext` to the shared store, and returns the appropriate session cookie.

## 14. Testing the two cookies separately

Integration tests should observe HTTP headers, repositories, and multi-request behavior:

1. Send a login request with the remember-me parameter.
2. Verify the response contains distinct session cookie (e.g., `SESSION`) and remember-me cookie (e.g., `remember-me`).
3. Verify the session cookie carries attributes from `DefaultCookieSerializer` such as `Path`, `Secure`, `HttpOnly`, and `SameSite`.
4. Verify the remember-me cookie has the name, expiration, and security attributes configured by Spring Security.
5. Send a follow-up request with both cookies; verify the existing session is restored and no remember-me re-authentication is triggered.
6. Delete or expire the session while keeping the remember-me cookie; send a new request and verify Spring Security automatically re-authenticates.
7. Verify the response returns a new session cookie if the application creates a new session after remember-me authentication.
8. Log out; verify both the session cookie and remember-me cookie are expired, the server-side session is invalidated, and the persistent token is revoked.
9. Resend both old cookies; verify they neither restore a session nor re-authenticate.
10. Repeat against another instance and verify the shared repository/key works.

With `MockMvc`, you can inspect response cookies and simulate follow-up requests. To verify filter order, Redis/JDBC persistence, and real browser cookie behavior, run integration tests against the actual server/container and data store.

## 15. Troubleshooting common issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Changed cookie name in serializer but remember-me cookie did not change | Two cookies are managed by two different components | Configure `rememberMeCookieName` separately in Spring Security |
| Remember-me cookie remains but session does not restore | Session expired or deleted; normal behavior before remember-me re-authenticates | Check token and `RememberMeServices` |
| Session cookie remains but user is anonymous | Session expired, missing from repository, or `SecurityContext` deserialization failed | Check session store, timeout, and serializer |
| Login with remember-me but no long-lived cookie issued | Form missing parameter, `alwaysRemember` off, or auth flow bypassed remember-me service | Check form field and filter configuration |
| Cookie issued but not sent on subsequent requests | `Path`/`Domain`/`SameSite`/`Secure` mismatch with URL or scheme | Inspect browser cookie storage and request headers |
| Another instance rejects remember-me token | Persistent token repository or signing key not shared | Compare `DataSource`, key, and configs across instances |
| Auto-logged back in right after logout | Remember-me cookie/token not cleared or custom logout handler skipped service | Inspect response `Set-Cookie`, `RememberMeServices.logout`, and token repository |
| Unexpected presence of both `JSESSIONID` and `SESSION` | Container created native session before Spring Session filter or stale cookie path/domain | Check filter order and cookie scope |
| Changed cookie path but browser still sends old cookie | Old cookie was not cleared with matching name/domain/path | Issue expire header for the old scope and retest |

## 16. Recommended configuration workflow

1. Define the session store and timeout: Spring Session manages the session ID and server-side state.
2. Configure `DefaultCookieSerializer` for the session cookie with appropriate name, path, domain, `Secure`, `HttpOnly`, and `SameSite`.
3. Configure remember-me via Spring Security, selecting token-based or persistent-token based on revocation and operational requirements.
4. Use a distinct `rememberMeCookieName`, set token validity, and ensure the form sends the matching parameter.
5. If using persistent tokens, create the `persistent_logins` schema via migrations and share the database across instances.
6. Ensure `SessionRepositoryFilter` runs before the Spring Security filter chain.
7. Verify logout clears `SecurityContext`, invalidates the session, and revokes the remember-me cookie/token.
8. Test session expiration while remember-me remains valid, confirming the user is re-authenticated and a new session is created.
9. Monitor auto-logins, token reuse, token repository errors, and session deserialization; never log credentials.

## 17. Technical conclusion

`DefaultCookieSerializer` and Spring Security remember-me address two different parts of the login process. The serializer manages the session ID cookie; `RememberMeServices` manages the long-lived credential used to re-authenticate when the session is gone. An application can customize the `SESSION` cookie without affecting the `remember-me` cookie, and can rename the remember-me cookie without altering the session cookie.

When coordinating the two mechanisms, configure session and remember-me lifetimes separately, set security attributes on each cookie, share repositories/keys across instances, and ensure proper filter ordering. Logout must revoke both the server-side session and remember-me credentials. Testing the two cookies as independent flows prevents misconfiguration, unintended re-logins, and the risk of retaining credentials longer than application policy permits.
