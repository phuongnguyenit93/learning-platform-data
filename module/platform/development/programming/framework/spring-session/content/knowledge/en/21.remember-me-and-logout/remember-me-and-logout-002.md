# SpringSessionRememberMeServices and adjusting session lifecycle

Spring Session manages session data in a shared store such as Redis or JDBC. When combined with Spring Security, an application can offer a "Remember login" option to extend a session's inactive interval after a user authenticates successfully. `SpringSessionRememberMeServices` is the integration component for this approach: it adjusts the `maxInactiveInterval` of `HttpSession` when the remember-me option is submitted during login.

The key point is that this mechanism leverages the same session already stored by Spring Session. It is not equivalent to issuing an independent remember-me token that can automatically log the user back in after the session has been deleted. Therefore, it is essential to clearly understand the difference between server-side session expiration, browser-side cookie expiration, and Spring Security's token-based remember-me mechanism.

## 1. Remember-me in a Spring Session application

Normally, a session has a maximum inactive interval. If the user does not send a request within this period, the session expires and a subsequent request must create a new session or require logging in again.

When a user selects "Remember login," the application may want to keep the session alive longer. `SpringSessionRememberMeServices` integrates with Spring Security to adjust the session's `maxInactiveInterval` after successful authentication when remember-me is requested.

High-level flow:

~~~mermaid
flowchart TD
    A["User submits login form"] --> B["Spring Security authenticates"]
    B --> C{"Remember-me selected?"}
    C -->|No| D["Keep regular session timeout"]
    C -->|Yes| E["SpringSessionRememberMeServices"]
    E --> F["Adjust maxInactiveInterval"]
    D --> G["Spring Session saves HttpSession"]
    F --> G
    G --> H["Redis or JDBC repository"]
    H --> I["Browser continues sending session cookie"]
~~~

With Spring Session, `HttpSession` is the Servlet API used by the application and Spring Security. The actual session is stored outside the application process; therefore, another instance can still load the session when the next request is routed to it.

## 2. What does SpringSessionRememberMeServices do?

`SpringSessionRememberMeServices` implements Spring Security's `RememberMeServices` contract. When login succeeds and the remember-me option is submitted, this component adjusts the session's maximum inactive interval so the session can stay alive longer than the regular timeout.

Points to understand:

- It affects the expiration of the current session.
- It is not a user database and does not replace the authentication process.
- It does not grant an arbitrary session ID to the client.
- It does not keep a session valid after the repository has deleted its data or an administrator has revoked the session.
- Actual lifetime also depends on the repository, TTL, cookie policy, and infrastructure configuration.

In Spring Session, the session timeout is stored alongside session state. When the session is updated, the repository can update the corresponding expiration in the data store. With Redis, this relates to the TTL of the session data; with JDBC, the repository checks expiration and cleans up expired records according to its mechanism.

Do not assume that "remember me" means permanent login. The user can still be prompted to log in again when the session is logged out, revoked, lost, deleted by operational policy, or no longer accompanied by a cookie from the browser.

## 3. Configuration with Spring Security

In a Servlet application using Spring Security, define a `SpringSessionRememberMeServices` bean and register it via the remember-me configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.RememberMeServices;
import org.springframework.session.security.SpringSessionRememberMeServices;

@Configuration
class SecurityConfiguration {

    @Bean
    RememberMeServices rememberMeServices() {
        SpringSessionRememberMeServices services =
            new SpringSessionRememberMeServices();
        services.setAlwaysRemember(false);
        return services;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            RememberMeServices rememberMeServices) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form.permitAll())
            .rememberMe(rememberMe -> rememberMe
                .rememberMeServices(rememberMeServices)
            );

        return http.build();
    }
}
~~~

This example sets `alwaysRemember` to `false`, so the application only applies remember-me when the login request includes the corresponding selection. This is the right choice when the UI lets users opt in on each login.

APIs and packages must match the Spring Session/Spring Security versions in your project. Use compatible dependency management/BOM to avoid mixing incompatible versions. If the application does not use Spring Security, `SpringSessionRememberMeServices` does not build a complete login mechanism on its own.

## 4. Remember-me option on the login form

Under Spring Security's common default configuration, the remember-me checkbox parameter is named `remember-me`. The login form can send this value when selected by the user:

~~~html
<form method="post" action="/login">
  <label>
    <input type="checkbox" name="remember-me" value="true">
    Remember login on this device
  </label>
  <button type="submit">Log in</button>
</form>
~~~

An actual form needs username/password fields matching the login configuration and a CSRF token if CSRF protection is enabled. Do not disable CSRF just to make an example form work.

When `alwaysRemember` is `false`, the service relies on the remember-me option in the request. If the UI uses a different parameter name than Spring Security's default, configure the matching parameter name in the remember-me DSL or API supported by your version. Ensure the form and backend use the same name.

## 5. alwaysRemember and user choice

`setAlwaysRemember(true)` tells the service to apply remember-me to every successful login it processes, even when the form does not submit the checkbox. This may fit a dedicated device or an application with a uniform retention policy, but it is usually unsuitable for systems with shared devices.

| Configuration | Behavior | When to consider |
| --- | --- | --- |
| `alwaysRemember=false` | Extends the session only when the request includes the remember-me option | Applications with a checkbox where users opt in |
| `alwaysRemember=true` | Applies remember-me to every successful login | Managed devices/kiosks or a fixed, reviewed policy |

Do not enable `alwaysRemember` solely to reduce re-logins. Users may log in on shared computers, public machines, or unprotected devices. Extending every session increases the window during which a compromised session can be used.

## 6. Adjusting session lifecycle and maxInactiveInterval

Servlet `HttpSession` has the `setMaxInactiveInterval(int seconds)` method. This value represents the maximum number of inactive seconds before the session expires. Spring Session maps this state into the repository rather than keeping it only in servlet container memory.

`SpringSessionRememberMeServices` uses the session's expiration mechanism to extend the session when remember-me is selected. In common implementation versions, the value is set very high (often `Integer.MAX_VALUE` seconds), so treat it as a long expiration rather than a guarantee of permanence. Check the JavaDoc/source of your version if your application relies on a specific numeric value.

Session expiration affects:

- When the repository considers the session no longer valid.
- The TTL or expiration metadata managed by the repository.
- Whether the session can be loaded by the next request.
- The volume of session data accumulating in Redis or the database.
- How long a compromised session can continue to be used if not revoked.

Do not confuse `maxInactiveInterval` with absolute lifetime. Idle timeout measures inactivity; absolute lifetime caps total time since login regardless of user activity. If business requirements call for both, store the authentication timestamp separately and enforce absolute lifetime at the security layer.

## 7. Distinguishing session timeout from cookie expiration

Remember-me via `SpringSessionRememberMeServices` primarily adjusts server-side session expiration. The cookie is the mechanism for the browser to send the session ID on subsequent requests. These two lifetimes are independent:

| Component | What does it govern? | Example issue |
| --- | --- | --- |
| `HttpSession.maxInactiveInterval` | How long the session stays valid while inactive | Session expires in the repository |
| Redis TTL / JDBC expiration | How the data store retains or considers a session expired | Key TTL expires or record is cleaned up |
| Cookie `Max-Age`/`Expires` | How long the browser keeps the cookie | Browser stops sending the session ID |
| Cookie `Path`/`Domain`/`SameSite`/`Secure` | Which requests include the cookie | Cookie is not sent in a specific context |

If the cookie is a session cookie, the browser may delete it when the browser session ends, depending on browser policy and session restore behavior. In that case, the server-side session may still exist while the user no longer has the cookie to access it. Conversely, a cookie remaining in the browser does not revive a server-side session after the repository has expired or deleted the data.

Therefore, do not change Cookie `Max-Age` and assume the server-side session is extended as well. Nor should you increase the session timeout and assume the browser is guaranteed to keep the cookie after closing the browser.

## 8. Combining with Spring Session Redis

With Redis, sessions are stored in keys managed by Spring Session with TTL/expiration. When `SpringSessionRememberMeServices` adjusts the max inactive interval, the repository must persist this change so Redis applies the corresponding expiration.

Items to verify:

- All instances use the same Redis deployment and namespace.
- Instances use the same serializer configuration.
- Session key TTL is not shorter than the timeout the application expects.
- Auxiliary expiration/cleanup configuration does not delete valid sessions.
- When a request uses the session, last accessed time and expiration are updated per repository behavior.
- On logout or revocation, session data is invalidated even if a long timeout was previously set.

Do not manually set a fixed TTL on session maps/keys shorter than the remember-me timeout. If external Redis configuration or eviction policies cause data to be deleted early, remember-me cannot recover the lost session.

## 9. Combining with Spring Session JDBC

With JDBC, `JdbcIndexedSessionRepository` stores session metadata and attributes in relational tables. Session timeout is recorded in repository data and checked when loading the session. Expired records can be cleaned up by a periodic cleanup task.

When using remember-me:

- Verify the expiration column is updated properly after login.
- Ensure instances share the same schema and repository configuration.
- Verify the cleanup job does not delete still-valid sessions.
- Monitor the growth of session rows caused by longer lifetimes.
- Establish appropriate data cleanup policies and capacity limits.

Long-lived sessions can keep JDBC records around longer, growing table size and increasing index, backup, and cleanup overhead. Monitor active session counts, table size, and query latency.

## 10. Differences from Spring Security's token-based remember-me

Spring Security also offers cookie/token-based remember-me mechanisms, such as `TokenBasedRememberMeServices` or `PersistentTokenBasedRememberMeServices`. Those mechanisms have different goals and lifecycles from `SpringSessionRememberMeServices`.

| Criterion | `SpringSessionRememberMeServices` | Spring Security token remember-me |
| --- | --- | --- |
| State extended | Current session | Can re-authenticate via remember-me cookie/token |
| Depends on session still existing | Yes | Can create a new session once the token is verified |
| Primary data | Session in Spring Session repository | Cookie/token and optionally a persistent token repository |
| When session is deleted | User must log in again unless another mechanism exists | A valid token can create a new authentication/session |
| Revocation | Invalidate/delete session | Must delete/revoke the token and handle the current session |

Do not configure both remember-me mechanisms at the same time without clearly defining which one handles re-authentication and which one only extends the session. The two mechanisms can emit cookies, handle logout, and manage timeouts differently.

If the requirement is "keep the current session alive longer," `SpringSessionRememberMeServices` is the right integration path. If the requirement is "after the session is lost or the browser restarts, the user can be re-authenticated from a token," evaluate Spring Security's token-based remember-me along with the corresponding security, rotation, and revocation policies.

## 11. Session fixation and session ID rotation on login

Extending session lifetime must not weaken session fixation protection. When a user logs in successfully, Spring Security can apply a session fixation protection strategy to change the session ID or create a new session per configuration.

Remember-me should only determine expiration after authentication succeeds. Never use a pre-login session ID as a long-lived login token and never copy the old ID into a remember-me cookie.

Tests should verify:

- The session ID is handled according to Spring Security's session fixation strategy.
- State that needs to survive login is migrated via the security mechanism.
- The remember-me timeout is applied to the session after authentication.
- The old session ID is no longer usable if the strategy requires changing the ID.

Do not manually call `changeSessionId` or create new sessions in multiple places without coordinating with Spring Security; doing so can trigger double ID rotation or drop authentication state.

## 12. Logout must also revoke long-lived sessions

When a user selects remember-me, the session can live significantly longer. Therefore, logout must invalidate the session on the server side, not merely delete the cookie in the browser.

With Spring Security Servlet, standard logout configuration can handle clearing `SecurityContext` and invalidating the session:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class LogoutSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
            );
        return http.build();
    }
}
~~~

This is an illustrative skeleton configuration. If the application already has a `SecurityFilterChain`, add logout to the existing chain rather than declaring a competing chain. Keep CSRF protection and use `POST` for logout actions per Spring Security policy.

If the application implements a custom logout handler, ensure:

1. The session in the repository is invalidated or deleted.
2. `SecurityContext` is cleared.
3. The session cookie is expired with the matching name, `Path`, and `Domain`.
4. Other sessions of the same principal are revoked only if the user chooses "log out from all devices" or policy requires it.
5. Audit events do not contain raw session IDs or cookies.

Because `SpringSessionRememberMeServices` extends the current session instead of issuing an independent token, properly deleting the session terminates that remember-me mechanism. If the application also uses another remember-me token, logout must revoke that token through its own mechanism.

## 13. Logging out one device vs. all devices

A multi-session application can offer two actions:

- Log out current device: invalidate the session bound to the current request cookie.
- Log out all devices: look up sessions by the authenticated principal and revoke each session via the repository API.

Do not use `getAllPrincipals()` to implement log out all devices. The principal is already known from `Authentication`; use `findByPrincipalName(principal)` to retrieve the relevant sessions. Check authorization and handle cases where a new session is created concurrently with the revocation operation.

If "log out everywhere" must also block concurrent login requests or prevent old tokens from being reused, add an account-level revocation mechanism such as authentication version, account session generation, or token revocation. Deleting a snapshot of existing sessions does not automatically prevent a new session from being created immediately afterward.

## 14. Security risks of long-lived remembered sessions

Long-lived sessions increase the window during which a stolen cookie can be exploited. Recommended safeguards:

- Allow remember-me only on trusted personal devices.
- Provide an explicit choice; do not enable `alwaysRemember` without justification.
- Use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies.
- Enforce HTTPS.
- Maintain CSRF protection when authenticating via cookies.
- Provide visibility and per-device session revocation.
- Revoke sessions on password change, account lock, or policy-defined risk detection.
- Consider re-authentication for sensitive operations, even while the session is still valid.
- Never store session IDs or tokens in `localStorage`, URLs, or logs.

Remember-me should not be treated as a bypass for authentication on every action. A long-lived session can permit regular application access, while changing passwords, modifying payment info, or changing permissions can still require recent authentication or an additional verification step.

## 15. Testing the remember-me lifecycle

Tests should use a real repository or a production-like integration environment while verifying both session timeout and cookies:

| Scenario | Action | What to verify |
| --- | --- | --- |
| Remember-me not selected | Log in without submitting checkbox | Regular timeout is preserved |
| Remember-me selected | Log in with checkbox | Session receives extended lifetime per service |
| `alwaysRemember=true` | Log in without submitting checkbox | Service still applies remember-me |
| Subsequent request | Resend session cookie | Repository finds session and updates access |
| Redis/JDBC expiration | Wait for test timeout | Session expires according to actual policy |
| Cookie expired or missing | Do not send cookie | Server-side session does not restore access on its own |
| Logout | Send `POST` logout | Session is invalidated and cookie is cleared |
| Log out all devices | Revoke sessions by principal | Discovered sessions are no longer valid |
| Session fixation | Log in with an existing prior session | Session ID changes per security strategy |
| Multiple instances | Log in on A, access on B | Both instances observe the same timeout and state |
| Rolling deployment | New and old versions both read session | Serializer and timeout configuration are compatible |

Do not use short sleeps and assume the session expires on the exact tick. TTL, cleanup, and schedulers can have latency. In tests, configure a small timeout in the test repository, wait under a bounded condition, and verify state via the session API.

## 16. Common issues

| Symptom | Possible cause | What to do |
| --- | --- | --- |
| Checkbox selected but timeout does not change | `RememberMeServices` not registered or parameter name mismatch | Inspect `SecurityFilterChain` and form |
| Every user is remembered | `alwaysRemember=true` | Set to `false` if per-login choice is needed |
| Session still expires early | Repository TTL or another configuration overrides timeout | Inspect session metadata and actual TTL |
| Cookie disappears after closing browser | Cookie is a session cookie or browser policy | Define cookie retention requirements separately from server timeout |
| Cookie remains but session does not exist | Repository expired/deleted session | Require re-login; do not trust the cookie alone |
| Logout does not end the session | Only cleared cookie without invalidating repository session | Use logout handler and verify repository |
| One instance remembers, another does not | Different timeout, serializer, or repository configuration | Synchronize configuration across the cluster |
| Session data accumulates | Remember-me timeout too long and inadequate cleanup | Monitor capacity and tune policy |

When investigating, inspect in order: the remember-me parameter in the request, the actual `RememberMeServices` used by Spring Security, `maxInactiveInterval` after login, repository data, backend TTL/expiration, and cookie attributes on the response.

## 17. Implementation principles

- Use `SpringSessionRememberMeServices` when the goal is to extend the session managed by Spring Session.
- Register the service in the Spring Security remember-me DSL.
- Keep `alwaysRemember=false` if users should choose on the form.
- Distinguish session idle timeout from cookie lifetime and absolute lifetime.
- Verify that the Redis/JDBC repository actually persists the updated expiration.
- Do not treat remember-me as a permanent session or a recovery mechanism after session deletion.
- Preserve session fixation protection, CSRF, and cookie security.
- Logout must invalidate the server-side session and clear the appropriate cookies.
- If using token-based remember-me alongside it, clearly design issuance, validation, and revocation for each credential type.
- Test multiple instances, timeouts, logout, cookies, and rolling deployments.

`SpringSessionRememberMeServices` lets Spring Security adjust the lifecycle of an `HttpSession` managed by Spring Session when the user chooses to remember their login. It extends the inactive interval of the current session, while the repository and cookie still govern actual accessibility. To implement it safely, align timeouts, TTL, cookies, logout, and revocation policies, and clearly distinguish this mechanism from remember-me tokens capable of re-authenticating after the old session no longer exists.
