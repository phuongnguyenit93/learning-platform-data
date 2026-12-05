# Local logout differs from identity provider logout

In a Spring application using Spring Session and signing in through an Identity Provider (IdP), there are at least two independent sessions to distinguish: the application's session and the login session at the IdP. Logging out of the application typically only destroys the session managed by the application in Redis or JDBC. It does not automatically end the SSO session at the IdP. Conversely, requesting logout at the IdP does not guarantee every local session across all applications has been deleted unless those applications participate in a Single Logout mechanism.

This difference is easy to observe when users log in via OpenID Connect (OIDC): after a local logout, the user visits the application again and is redirected to the IdP; because the IdP's SSO cookie is still present, the IdP can re-authenticate the user without prompting for a password. From the user's perspective, it feels like "logout didn't work," even though the local session was destroyed properly.

A system must explicitly design each action: destroying the application session, clearing remember-me credentials, revoking access/refresh tokens, requesting the IdP to end the SSO session, and notifying other applications of logout. These operations differ in scope and protocol.

## 1. Sessions and credentials existing concurrently

### 1.1. Application local session

In a Servlet application, Spring Session replaces the `HttpSession` implementation with a session stored in a repository. `SessionRepositoryFilter` reads the session ID from the cookie or configured resolver, loads data from Redis/JDBC, and provides `HttpSession` to Spring Security and the application.

The local session typically contains:

- `SecurityContext` and the user's `Authentication` information.
- Workflow attributes such as shopping cart or wizard state.
- Last accessed timestamp and `maxInactiveInterval`.
- Internal attributes required by Spring Security or the application.

When the session is invalidated, the repository deletes the session data. With a shared store, every instance observes that the session ID is no longer valid.

### 1.2. SSO session at the Identity Provider

The IdP maintains its own session within its domain. The IdP's SSO cookie lets the IdP recognize that the user signed in earlier. This cookie is normally unreadable by the relying party (RP) application because it is on a different domain and controlled by the IdP.

For example, a user visits `portal.example.com`, is redirected to `login.identity.example`, authenticates once, and returns to the portal. The portal creates a local session and maintains its own cookie. The IdP maintains its SSO cookie. These two cookies can coexist while having independent lifecycles.

### 1.3. Remember-me credential

Remember-me is distinct from both the local session and IdP SSO. Spring Security can issue a long-lived remember-me cookie to recognize a user after the local session expires or is deleted. Depending on configuration, this credential may be a hashed token or a persistent token with server-side state.

If logout only deletes the session without clearing the remember-me cookie and corresponding token, a subsequent request can automatically re-authenticate the user without asking for a password. Therefore, check `RememberMeServices` and `PersistentTokenRepository` when remember-me is enabled.

### 1.4. OAuth2 access tokens and refresh tokens

An application may store OAuth2 access tokens or refresh tokens to call APIs on the user's behalf. These tokens are not session IDs. Deleting a Spring Session does not automatically revoke issued tokens. If security requirements demand revoking API access, delete tokens from the authorized client store and/or call the provider's token revocation endpoint if supported.

### 1.5. Diagram of state layers

```mermaid
flowchart LR
    Browser[Browser]
    App[Spring Application]
    Store[(Spring Session Redis/JDBC)]
    IdP[Identity Provider]
    IdPStore[(IdP SSO session)]
    Tokens[(Access/refresh tokens)]
    Browser -->|Application cookie| App
    App <--> Store
    Browser -->|IdP SSO cookie| IdP
    IdP <--> IdPStore
    App --> Tokens
```

Destroying one component does not automatically destroy the others. That is the primary reason local logout and IdP logout must be designed separately.

## 2. Local logout

### 2.1. What does local logout do?

Local logout ends the current application's session. With Spring Security and Spring Session, the standard logout flow typically performs these steps:

1. Delete or invalidate `HttpSession`.
2. Clear `SecurityContext` from the holder and corresponding repository.
3. Call `RememberMeServices.logout` if remember-me is configured.
4. Clear the current CSRF token per logout handler.
5. Send a response expiring the session ID cookie and remember-me cookie per configuration.
6. Redirect or respond to the user with the success page or endpoint.

When `HttpSession` is invalidated, Spring Session integration deletes the session in the repository. `HttpSessionIdResolver`/cookie serializer is responsible for emitting the session ID cookie expiration directive. When using shared Redis/JDBC, subsequent requests on other instances cannot load the old session either.

### 2.2. Configuring local logout

Spring Security provides logout support via `LogoutFilter`. Example configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LocalLogoutConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/logged-out").permitAll()
                .anyRequest().authenticated())
            .formLogin(form -> form.permitAll())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .logoutSuccessUrl("/logged-out"))
            .build();
    }
}
```

`invalidateHttpSession(true)` and `clearAuthentication(true)` are explicitly written in the example to highlight the local logout goal; this is also the default behavior of standard logout configuration. With default CSRF enabled, logout is performed via `POST` and requires a CSRF token. Never disable CSRF just to allow a `GET /logout` link.

### 2.3. Session cookie managed by Spring Session

When using Spring Session, the cookie name may be `SESSION` or a custom name configured via `DefaultCookieSerializer`. When the session is invalidated, Spring Session emits an expired cookie based on the serializer. If you change the cookie name, path, or domain, inspect the actual `Set-Cookie` header to ensure the browser receives the command to delete the exact cookie.

Do not try to delete an `HttpOnly` cookie with JavaScript; nor do you need custom `document.cookie` code to clear session cookies. When customizing the serializer, keep `Path`, `Domain`, `Secure`, and `SameSite` consistent between the created cookie and the expired cookie.

### 2.4. Local logout does not end the IdP session

After local logout, the session in Redis/JDBC is deleted, yet the IdP's SSO cookie remains. If the user reopens the application and initiates OIDC login, the browser is redirected to the IdP. The IdP sees a valid SSO cookie and can immediately return an authorization response without prompting the user to re-authenticate.

This is normal SSO behavior, not necessarily a Spring Session bug. If the product only requires logging out of a single application, local logout may be appropriate. If users expect to log out of the entire SSO system, you must also implement IdP logout protocols and/or logout notifications to other RPs.

## 3. Clearing remember-me on logout

### 3.1. Remember-me can create a new session after local logout

When remember-me is enabled, Spring Security can recognize the user from the remember-me cookie and automatically create a new `Authentication` when the user returns. Thus, invalidating only `HttpSession` can result in the user being logged right back in from the remember-me cookie.

With `RememberMeServices` integrated into Spring Security's logout filter, standard logout invokes the remember-me service to clear the cookie. If using persistent remember-me, the corresponding token must also be removed from `PersistentTokenRepository`.

### 3.2. Configuring remember-me and logout

Illustrative persistent remember-me example:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.authentication.rememberme.PersistentTokenRepository;

http
    .rememberMe(remember -> remember
        .key(rememberMeKey)
        .tokenRepository(persistentTokenRepository)
        .userDetailsService(userDetailsService))
    .logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .logoutSuccessUrl("/logged-out"));
```

This is a configuration snippet attached to an existing `HttpSecurity`; `rememberMeKey` is injected from security configuration, while `persistentTokenRepository` and `userDetailsService` must be declared appropriately for the application. An example method signature receiving these dependencies and secret:

```java
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        PersistentTokenRepository persistentTokenRepository,
        UserDetailsService userDetailsService,
        @Value("${security.remember-me-key}") String rememberMeKey) throws Exception {
    // RememberMe/logout configuration above.
}
```

Never use an illustrative key string as a production secret. On logout, Spring Security invokes the remember-me logout handler to clear the cookie and revoke the token per the configured implementation.

### 3.3. Custom cookies and separately stored tokens

If an application creates its own long-lived login cookie outside `RememberMeServices`, the default logout handler knows nothing about it. Register a custom `LogoutHandler` to:

- Expire the cookie with the exact name, path, and domain.
- Revoke the token or delete the corresponding server-side record.
- Ensure the old token cannot be reused.

Deleting the browser cookie alone is insufficient if the server-side token remains valid. Conversely, deleting the token in the database without clearing the cookie causes the browser to keep sending an invalid credential, resulting in failed requests or authentication loops.

## 4. Logging out at the Identity Provider

### 4.1. OpenID Connect RP-Initiated Logout

OIDC defines RP-Initiated Logout so a relying party application can request that the OpenID Provider end the user's login session at the provider. The application redirects the browser to the provider's `end_session_endpoint`. The request typically includes:

- `id_token_hint`: the ID Token issued to the RP, helping the provider identify the session/user to log out.
- `post_logout_redirect_uri`: a registered URI for the provider to redirect the browser back to after logout.
- `state`: a value correlating request/response if used to protect the redirect flow.

Providers may require extra parameters or enforce their own policies. Not every OAuth2 provider supports OIDC logout; `end_session_endpoint` is an OpenID Provider capability advertised via metadata.

### 4.2. Spring Security `OidcClientInitiatedLogoutSuccessHandler`

Spring Security provides `OidcClientInitiatedLogoutSuccessHandler` for RP-Initiated Logout. This handler uses `ClientRegistrationRepository` to locate the OIDC configuration, retrieves the logout endpoint from provider metadata, and constructs the redirect based on the logged-in `OidcUser`.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.config.Customizer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.LogoutSuccessHandler;

@Configuration
public class OidcLogoutConfiguration {

    @Bean
    LogoutSuccessHandler oidcLogoutSuccessHandler(
            ClientRegistrationRepository clientRegistrationRepository) {
        OidcClientInitiatedLogoutSuccessHandler handler =
            new OidcClientInitiatedLogoutSuccessHandler(clientRegistrationRepository);
        handler.setPostLogoutRedirectUri("{baseUrl}");
        return handler;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            LogoutSuccessHandler oidcLogoutSuccessHandler) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/logged-out").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .logoutSuccessHandler(oidcLogoutSuccessHandler))
            .build();
    }
}
```

Spring Security's logout handlers run before `LogoutSuccessHandler`. Thus, the local session is invalidated and `SecurityContext` is cleared before the browser is redirected to the IdP logout endpoint. This is the desired order: the application has already ended its own session even if the logout step at the provider fails.

The example uses `{baseUrl}` to build the return URI to the application. The actual URI must be registered in the IdP's logout configuration. If the application runs behind a reverse proxy, configure forwarded headers and trusted proxies so `{baseUrl}` does not generate the wrong scheme/host. Never take an arbitrary `post_logout_redirect_uri` from a user query parameter, as that can create an open redirect vulnerability.

### 4.3. Requirements for RP-Initiated Logout to work

Verify these conditions:

1. The application actually uses OIDC login and `Authentication` holds an `OidcUser`/ID Token.
2. The provider advertises `end_session_endpoint` in OpenID Provider metadata or equivalent configuration.
3. The RP has `ClientRegistrationRepository` with the right registration.
4. `post_logout_redirect_uri` is registered/allowed at the provider.
5. The ID Token is still available in `Authentication` at logout time so the handler can build `id_token_hint` if required by the provider.
6. Reverse proxies and forwarded headers produce the correct external URL.
7. The browser can reach the IdP's logout endpoint and return to the permitted URI.

If the application only uses OAuth2 login with a provider that does not implement OIDC, `OidcClientInitiatedLogoutSuccessHandler` cannot be used out of the box. In that case, use the provider's dedicated logout API or perform local logout only.

### 4.4. IdP logout does not always log out every application

RP-Initiated Logout asks the provider to end the user's session at the provider. Whether other RP applications are logged out depends on whether the provider supports and configures Front-Channel Logout or Back-Channel Logout for each client. Do not advertise a "Log out of all applications" button if the system lacks that coordination mechanism and verified results.

## 5. Front-channel and Back-channel logout

### 5.1. Front-channel logout

Front-channel logout uses the browser as the notification channel. The IdP may navigate to or load the logout endpoints of RPs inside the browser, sometimes via iframes. Each RP receives the request in the browser context and deletes its corresponding local session.

The advantage is compatibility with browser flows and coordination across multiple apps. The limitation is dependence on browser behavior, cookies, and cross-site policies. `SameSite` cookies, third-party cookie blocking, iframe restrictions, or closing the browser mid-flow can prevent notifications from arriving or carrying the expected session cookie.

### 5.2. Back-channel logout

Back-channel logout uses server-to-server communication: the IdP sends a logout token to the RP's endpoint without a browser in the middle. In OIDC, the logout token is a JWT carrying claims and events per the Back-Channel Logout specification. The RP validates the token, identifies the logged-out session or subject, and revokes the local session.

The advantage is independence from third-party cookies or an open browser. The RP must still verify signature, issuer, audience, timestamps, `jti`, the logout event claim, and `sid`/`sub` per specification. Never accept a plain `POST` containing only a username and wipe all sessions without verifying an IdP-signed token.

Modern Spring Security versions support OIDC Back-Channel Logout; the DSL API and session registry registration depend on the version. Follow the documentation for your application's exact Spring Security BOM and test that logout tokens are verified before sessions are deleted. With providers or versions lacking built-in support, implement the endpoint per specification with strict security validation.

### 5.3. `sid` and `sub`

A logout token can identify the IdP login session by `sid` (session ID at the OP) or the subject by `sub`. When `sid` is present, the RP can map precisely to the local sessions linked to that IdP session. If only `sub` is provided, policy may affect all local sessions for that subject at the RP.

The application must maintain a mapping between `sid`/`sub` and local sessions. Never use Spring Session's internal session ID as the IdP's `sid`; these are two different identifiers. When persisting mappings, update them on login, session refresh, local logout, and session expiration.

### 5.4. Spring Session events do not replace OIDC logout

Indexed Spring Session Redis can publish `SessionDeletedEvent` or `SessionExpiredEvent` when the repository receives matching Redis notifications. These events reflect local session lifecycle inside the repository. They do not prove the IdP ended its SSO session, nor do they automatically send logout to the provider.

With JDBC, the repository does not provide the same session lifecycle event mechanism as indexed Redis. If logout coordination is needed, explicitly design the path from the IdP logout token or logout handler to local session invalidation. Do not rely on an event that your current repository does not emit.

## 6. Revoking tokens and authorized clients

### 6.1. Deleting the local session does not revoke access tokens

OAuth2 access tokens can remain valid at resource servers until they expire, even after the user logs out of the application. Refresh tokens can also continue obtaining new access tokens unless revoked.

If the application persists `OAuth2AuthorizedClient`, remove the authorized client record by principal and registration on logout if business rules require it. Deleting the record only stops the application from retrieving the token from its own store; it does not necessarily invalidate already-issued tokens at resource servers.

### 6.2. Token revocation endpoint

Some providers support OAuth 2.0 Token Revocation (RFC 7009). The application can send the refresh token or access token to the revocation endpoint per provider policy. Use proper client authentication and TLS; never pass tokens in URLs or logs.

Not every provider revokes tokens instantaneously or in the same way. Resource servers may keep accepting self-contained access tokens until `exp`, unless token introspection, a denylist, or additional state checks are in place.

### 6.3. Ordering the logout steps

A robust logout workflow can follow this sequence:

1. Identify the principal, registration, and ID Token/authorized client to use.
2. Collect the information needed to build the provider logout request before clearing `Authentication`.
3. Invalidate the local session, clear `SecurityContext`, and clear remember-me credentials.
4. Remove the authorized client or invoke refresh/access token revocation if policy requires.
5. Redirect the browser to the OIDC end-session endpoint or invoke back-channel/token revocation as appropriate.
6. Handle provider errors per policy: local logout must still complete; record clearly that provider logout was unconfirmed.

Never keep the local session alive simply because the IdP is temporarily unreachable. If local logout is a security requirement, it must complete independently; provider logout can be retried or flagged as unconfirmed.

## 7. Remember-me, SSO, and the re-login experience

### 7.1. Why does the user get logged back in immediately?

After local logout, one of these credentials may still remain:

- IdP SSO cookie: when redirected to the IdP, the IdP re-authenticates without asking for a password.
- Remember-me cookie: Spring Security restores `Authentication` and creates a new local session.
- Valid refresh token: the application can obtain a new access token without interactive login.
- Another session for the same account on another device/browser: local logout only deleted one session.

When debugging, determine which mechanism recreated `Authentication`. Inspect IdP redirects, OAuth2 authorization logs, remember-me cookies, the authorized client store, and the new session ID. Never conclude that Spring Session failed to delete the session merely because the user was re-authenticated.

### 7.2. "Log out of this app" vs. "Log out of SSO"

The UI should communicate scope accurately:

| Action | Expected outcome |
|---|---|
| Log out of this application | Destroys the app's local session, session cookie, and remember-me credentials |
| Log out of IdP account | Executes RP-Initiated Logout or provider-equivalent mechanism to end the IdP session |
| Log out of all applications | Requires provider support for front/back-channel or Single Logout across all RPs |
| Revoke API tokens | Deletes authorized client and calls appropriate revocation/introspection policy |
| Log out all devices for account | Finds and deletes all local sessions by principal in the shared store, handling tokens/IdP as required |

Do not merge these actions into a single button if the system cannot fully execute or confirm each part.

## 8. Multi-instance operations

### 8.1. Local logout on shared Redis/JDBC

When every instance uses the same Spring Session repository, invalidating a session on instance A ensures instance B can no longer load that session ID. This is a primary benefit of Spring Session in multi-node deployments.

With Redis, an indexed repository can emit lifecycle events when sessions are deleted/expired if keyspace notifications and listeners are configured. With JDBC, session cleanup and queries rely on the database; do not assume the same event stream as Redis.

### 8.2. In-memory local registry is insufficient for a cluster

If using a local `SessionRegistryImpl`, each node may know about different sessions. When limiting concurrent logins or listing/revoking sessions cluster-wide, use `SpringSessionBackedSessionRegistry` with a repository supporting a principal index, or an appropriate distributed registry.

### 8.3. IdP back-channel requests can hit any instance

If the IdP sends back-channel logout to a load balancer, the request can arrive at any instance. The receiving instance must validate the logout token and locate local sessions in the shared repository. If the `sid`/`sub` mapping is stored only in one node's memory, another node may not know which sessions to delete.

Store IdP session mappings in a shared store or use an appropriate lookup mechanism. Design processing to be idempotent: the same logout token or session can be processed multiple times without error. If the IdP retries when an RP fails to respond, the endpoint must return a proper response once processed or recorded.

### 8.4. Events and delivery guarantees

Redis Pub/Sub events can be missed when an instance disconnects. Do not use an ephemeral event listener as the sole guarantee for system-wide logout. Back-channel logout tokens, database state, and repository deletes must be designed for the required reliability. For audit or revocation tasks needing guarantees, use durable storage, idempotency, and controlled retries.

## 9. Testing local logout and IdP logout

### 9.1. Testing local logout

1. Log in and obtain the session cookie.
2. Verify the repository finds the session ID.
3. Send `POST /logout` with a valid CSRF token.
4. Verify the repository no longer holds the session under the old ID.
5. Verify the response includes `Set-Cookie` expiring the session cookie with the matching `Path`/`Domain`.
6. If remember-me is enabled, verify the remember-me cookie is cleared and its persistent token is no longer accepted.
7. Send a protected request with the old cookie; verify the application requires logging in again.

### 9.2. Testing whether IdP SSO remains or ended

After local logout, navigate through the OIDC login flow again. If the IdP session remains active, you may receive an authorization response without being asked for credentials. This test is separate from the local repository check. After a successful RP-Initiated Logout, repeat the login flow and verify whether the IdP prompts for re-authentication per provider policy.

Results depend on the IdP, browser, MFA policy, and other user sessions. Never assume every provider displays the same logout page.

### 9.3. Testing redirects and provider metadata

Verify:

- Metadata includes `end_session_endpoint`.
- Redirect request includes `id_token_hint` when required by the provider.
- `post_logout_redirect_uri` matches a registered URI.
- External URIs are built accurately behind a reverse proxy.
- Redirects cannot be altered via arbitrary query parameters.
- The provider rejects unregistered URIs.

### 9.4. Testing back-channel logout and multiple instances

If OIDC Back-Channel Logout is enabled:

1. Create local sessions on instance A and instance B, or multiple sessions for the same subject.
2. Verify local session mappings with `sid`/`sub`.
3. Send a valid logout token to the configured endpoint.
4. Verify signature, issuer, audience, and logout claims are validated.
5. Verify the corresponding sessions are deleted from the shared repository.
6. Resend the same notification to verify idempotency.
7. Send tokens with invalid signatures, wrong audience, expired timestamps, or missing required claims; the endpoint must reject them.
8. Send a follow-up request through another instance using the old cookie; the revoked session must not be restored.

### 9.5. Testing tokens and remember-me

Test local sessions, remember-me tokens, authorized clients, and access/refresh tokens separately. Removing one credential does not prove the others were revoked. Use a test provider or mock server to verify revocation endpoint requests and network error handling.

## 10. Common issues and troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Reopening app after logout goes straight in | IdP SSO cookie remains or remember-me restored `Authentication` | Inspect IdP redirects, remember-me cookie, and authorized client |
| Old session still exists in Redis/JDBC | Logout handler did not invalidate session or checking wrong namespace/ID | Check `HttpSession.invalidate`, repository, and `findById` |
| Session cookie still present after logout | Cookie `Path`/`Domain` mismatch or expiration response missed browser | Check `Set-Cookie` and `CookieSerializer` configuration |
| Remember-me still auto-logs in | Remember-me cookie/token not cleared or token repository not revoked | Check `RememberMeServices.logout` and persistent token store |
| IdP does not log out | Provider lacks `end_session_endpoint`, wrong redirect URI, or RP logout unsupported | Check OIDC metadata, client registration, and provider settings |
| Error redirecting back to app | `post_logout_redirect_uri` unregistered or wrong base URL behind proxy | Align URI allowlist and forwarded headers |
| Local logout succeeds but API tokens still work | Access/refresh tokens are independent of session | Delete authorized client and call token revocation if supported |
| Another application stays logged in | IdP did not send front/back-channel logout to that RP | Check Single Logout support and per-client configuration |
| Back-channel logout deletes wrong session | Incorrect `sid`/`sub` mapping or stored only in one node's memory | Use a shared mapping and test token claims |
| Logout sometimes misses other nodes | Relying on non-durable Redis Pub/Sub events or local registry | Use shared repository and durable/back-channel mechanisms |
| `GET` logout rejected | CSRF protection requires `POST` | Use form `POST` with CSRF token; do not disable CSRF |

## 11. Logout design workflow

When implementing logout for an application using Spring Session and OIDC, define scope clearly upfront:

1. **Local logout:** invalidate `HttpSession`, clear `SecurityContext`, session cookie, and remember-me credentials.
2. **Provider logout:** if ending IdP SSO is required, use RP-Initiated Logout and verify `end_session_endpoint` and redirect URIs.
3. **Single Logout:** if logging out other RPs is required, determine whether the provider supports front-channel or back-channel logout and configure each client.
4. **Token revocation:** if revoking API access is required, remove authorized clients and use the revocation endpoint per provider policy.
5. **Distributed state:** ensure every instance shares the Spring Session repository and necessary OIDC logout mappings.
6. **Failure policy:** local logout must still complete if the IdP is unavailable; clearly record unconfirmed provider logout.
7. **Verification:** test cookies, repository, remember-me, IdP sessions, tokens, and requests across other nodes.

Local logout ends the session managed by the Spring application. IdP logout asks the identity provider to terminate its SSO session; Single Logout additionally requires notifying other relying party applications. Remember-me cookies and OAuth2 tokens are separate credentials and must also be handled per policy. By keeping these scopes distinct, Spring Session guarantees local session revocation across all instances, while Spring Security/OIDC coordinates authentication and identity provider logout.

## References

- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [Spring Security — OpenID Connect 1.0 Logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html)
- [Spring Security — Remember-Me Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/rememberme.html)
- [Spring Session — Spring Security Integration](https://docs.spring.io/spring-session/reference/spring-security.html)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [OAuth 2.0 Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)
