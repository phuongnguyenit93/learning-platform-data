# SSO via an Identity Provider Differs from Sharing a Session Store

Single Sign-On (SSO) lets users authenticate once at an Identity Provider (IdP) and then access multiple applications without re-entering credentials in each application. SSO does not require applications to share Redis, JDBC session tables, or the same session ID. Each Spring application can keep its own local session via Spring Session, while the IdP maintains the user's login session on the IdP's domain and issues authentication results via a protocol such as OpenID Connect (OIDC).

This is a critical distinction: sharing a session store shares runtime state between applications; SSO lets applications trust a common identity system. Two applications sharing Redis can still have completely independent sessions. Conversely, two applications using two different session stores can still provide an SSO experience if both integrate with the IdP and properly verify authentication results.

In `SPRING_SESSION`, Spring Session manages each application's local session via Redis/JDBC. Spring Security handles OIDC login, verifies identity, and stores `SecurityContext` in the local session according to configuration. This lesson covers the SSO flow, configuring Spring applications, boundaries between session cookies and tokens, logout, multi-instance deployment, and testing so SSO is not confused with shared sessions.

## 1. Three Concepts That Must Not Be Conflated

| Concept | What does it share? | Typically responsible component |
|---|---|---|
| Shared datastore | Shared access to Redis/JDBC or database infrastructure | Infrastructure and connection configuration |
| Shared Spring Session | Same session ID, repository/keyspace/table, and session contract | Spring Session, cookies, and serializer |
| SSO | Shared trust in one IdP to authenticate users | OIDC, Spring Security OAuth2 Client, and IdP |

Suppose you have two applications `orders.example.com` and `billing.example.com`:

- Orders stores sessions in the Redis namespace `orders:session` with host-only cookie `ORDERS_SESSION`.
- Billing stores sessions in the same Redis cluster under namespace `billing:session` with host-only cookie `BILLING_SESSION`.
- Both log in via `login.example-idp.com` using OIDC.
- The browser keeps the IdP login cookie on the IdP's domain. When Billing redirects the browser to the IdP, the IdP receives its own cookie, sees that the user is already signed in, and can complete the authorization flow without prompting for a password again.
- Billing creates its own local session after receiving a valid callback.

```mermaid
flowchart TD
    U[Browser] --> A[Orders application]
    U --> B[Billing application]
    A --> RA[(Redis: orders:session)]
    B --> RB[(Redis: billing:session)]
    A --> I[Identity Provider / OIDC]
    B --> I
    U -. IdP cookie .-> I
    A -. local session cookie .-> U
    B -. local session cookie .-> U
```

The user experiences SSO, yet the two local sessions remain independent. Logging out of Orders may delete only the Orders session; the Billing session persists until it expires or receives a logout/revocation notification via an integrated mechanism.

## 2. SSO Relies on OIDC, Not Sharing Session IDs

OAuth 2.0 is an authorization framework. OpenID Connect extends OAuth 2.0 to provide an authentication layer and identity information. For a Spring web application that needs to know who the user is, `oauth2Login()` typically integrates OIDC when the client requests the `openid` scope.

In the OIDC Authorization Code Flow:

1. The user accesses application A without an authenticated local session.
2. Spring Security redirects the browser to the IdP's authorization endpoint.
3. The application generates and verifies `state`; with OIDC there is also `nonce` to bind the ID Token to the authentication request.
4. The user logs in at the IdP. The IdP may reuse an existing IdP login session so credentials do not have to be re-entered.
5. The IdP redirects the browser back to the application's redirect URI with an authorization code.
6. The application backend exchanges the code for tokens at the token endpoint while verifying the response per protocol and client configuration.
7. The application verifies the ID Token: signature, issuer, audience, expiration, nonce, and required claims.
8. Spring Security builds `Authentication`; the application creates or continues the local session and persists `SecurityContext` per configuration.
9. Subsequent requests use the application's local session cookie rather than sending the authorization code or ID Token every time.

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Spring application A
    participant I as Identity Provider
    participant S as Spring Session store A
    U->>A: GET /orders (unauthenticated)
    A-->>U: Redirect to OIDC authorization endpoint
    U->>I: Authorization request + state/nonce
    I->>I: Authenticate user or reuse IdP session
    I-->>U: Redirect callback + authorization code
    U->>A: GET /login/oauth2/code/corporate?code=...
    A->>I: Exchange code at token endpoint
    I-->>A: ID Token and token response
    A->>A: Verify token, create Authentication
    A->>S: Save SecurityContext in local session
    A-->>U: Set-Cookie local session A
    U->>A: Subsequent request + cookie A
    A->>S: Restore local SecurityContext
```

Application B performs a similar authorization flow. If the browser still holds an IdP session, the IdP can re-authenticate silently per policy, yet B still creates its own local session.

## 3. IdP Sessions and Application Sessions Have Different Lifecycles

In an SSO architecture there are at least two types of sessions:

| Session | Where is it created? | Which domain owns the cookie? | Purpose |
|---|---|---|---|
| IdP session | Identity provider system | IdP domain | Maintain login state at the IdP and support SSO |
| Application session | Each Spring application | Application domain | Maintain `SecurityContext` and application-specific state |

The IdP cookie is not normally sent to `orders.example.com` or `billing.example.com`; the browser sends it to the IdP domain when navigating or making requests to the IdP. Applications do not need to read the IdP cookie. They receive results via the OIDC callback and verify them.

Orders' session cookie only needs to be sent to Orders; Billing's cookie only needs to be sent to Billing. This avoids placing session cookies on a parent domain and eliminates sharing session IDs across subdomains.

An active IdP session does not guarantee an active application session. The Orders session may expire in Redis while the IdP session remains valid. When the user returns to Orders, the application can redirect to the IdP and receive fresh authentication without prompting for a password. Conversely, deleting the IdP session does not automatically delete existing application sessions unless logout propagation is configured.

## 4. Configuring an OIDC Client in Spring Boot

A Servlet application can use Spring Security OAuth2 Client. Sample configuration:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate:
            provider: corporate-idp
            client-id: orders-web
            client-secret: ${OIDC_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - email
        provider:
          corporate-idp:
            issuer-uri: https://login.example-idp.com/realms/platform
```

`issuer-uri` lets Spring Security discover OIDC metadata from the provider configuration endpoint. In production, use HTTPS and store the client secret in a secret manager or protected environment variable. Never commit secrets to the repository.

The Spring Security filter chain can be configured as:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/assets/**", "/error").permitAll()
            .anyRequest().authenticated())
        .oauth2Login(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED));

    return http.build();
}
```

When OIDC login succeeds, Spring Security creates `Authentication`, and a session-based web app can persist `SecurityContext` into `HttpSession` using the configured repository. Spring Session swaps `HttpSession`'s backing store with Redis/JDBC without turning the IdP session into a Spring Session.

Applications should have separate client registrations, such as `orders-web` and `billing-web`, separate redirect URIs, and minimal scopes. They can share an IdP realm/tenant without having to share a client ID or client secret.

## 5. Configuring Local Spring Session per Application

Orders and Billing can share the same Redis cluster while isolating namespaces:

```java
// Orders application
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "orders:session",
        maxInactiveIntervalInSeconds = 1800)
class OrdersSessionConfiguration {
}
```

```java
// Billing application
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "billing:session",
        maxInactiveIntervalInSeconds = 1800)
class BillingSessionConfiguration {
}
```

Each application has its own cookie serializer, e.g., `ORDERS_SESSION` and `BILLING_SESSION`, typically kept host-only by omitting Domain. `Secure`, `HttpOnly`, `SameSite`, and Path must fit the deployment. Separating namespaces and cookies keeps logout, timeouts, and session schemas independent.

With JDBC, you can use `JdbcIndexedSessionRepository` and separate schemas/tables per application, or at minimum clear data boundaries. Sharing a database server does not mean two applications share session tables.

Spring Boot may auto-configure Spring Session based on your project version's dependencies and properties. If using explicit configuration annotations, avoid creating competing repository/connection factory beans against auto-configuration. Verify the exact Spring Boot/Spring Session version and inspect the active beans.

### 5.1. WebFlux Can Also Use OIDC and Local WebSession

In WebFlux, use `SecurityWebFilterChain` and reactive OAuth2 client/security integration; sessions are managed via `WebSession` and `ReactiveSessionRepository`. Do not use Servlet `SecurityFilterChain`, `HttpSession`, or `@EnableRedisHttpSession` for WebFlux merely because both applications use OIDC.

The pattern remains the same: the browser authenticates with the IdP, the application receives the callback, Spring Security creates the principal/authentication, and local state is stored via the application's session repository. Each reactive application can use its own namespace/repository.

## 6. Establishing a Stable User Identity

An OIDC ID Token contains `iss` (issuer) and `sub` (subject) claims. The `(iss, sub)` pair is the stable identifier within an issuer's scope per the OIDC contract. Avoid using email as the unique user key because email addresses can change, may be unverified, or may be recycled depending on IdP policy.

An application can map the OIDC principal to an internal user ID:

```java
String issuer = oidcUser.getIssuer().toString();
String subject = oidcUser.getSubject();

UserAccount account = accountService.findOrProvision(issuer, subject);
```

This example only illustrates identity resolution; handle provisioning, account linking, and tenants according to your actual policy. If multiple IdPs can issue the same `sub` value, do not ignore the issuer. In multi-tenant applications, the tenant context must also be verified from a trusted source.

Applications can map the same `(iss, sub)` to a shared internal user ID in the identity system. That allows them to recognize the same user without sharing application sessions or session cookies.

## 7. Authentication and Authorization Still Happen per Application

SSO proves identity against a trusted issuer; it does not automatically grant full permissions in every application. Orders may allow `ROLE_CUSTOMER` to view orders; Billing may require `BILLING_READ` or `BILLING_ADMIN`.

Each application must:

- Verify the token's issuer and audience against client configuration.
- Map claims/authorities according to its own policy.
- Check access permissions per resource, including ownership to prevent IDOR/BOLA.
- Never trust roles, user IDs, or tenants supplied by the browser in headers/body.
- Use access tokens only for resource servers with matching audience/scope.
- Never use an ID Token as a bearer token for API calls unless the API explicitly defines the ID Token as that credential type.

An ID Token is issued to the OIDC client to report authentication results. An Access Token is intended for resource servers/APIs according to audience and scope. The two token types serve different purposes.

## 8. Access Tokens, Refresh Tokens, and Application Sessions

A web application can keep a local session cookie for the browser and store OAuth2 authorized clients/tokens on the server side. Spring Security provides abstractions like `OAuth2AuthorizedClientRepository` and `OAuth2AuthorizedClientService` to manage authorized clients. The default storage may tie into `HttpSession` depending on configuration.

Principles:

- The browser usually only needs the application session cookie; there is no need to place access tokens or refresh tokens in JavaScript storage.
- Keep tokens server-side when the architecture is a confidential web application, and protect the token store as a credential.
- Access Tokens must have audience/scope restricted to the target APIs.
- Refresh Tokens can mint new Access Tokens and must be strictly protected, rotated/revoked per IdP policy.
- Never write tokens into logs, URLs, exception messages, or telemetry.
- Do not share tokens between applications just because they share Redis. If a token is needed for another API, verify audience/scope and delegated authorization.

If authorized clients are stored in the application session, separate namespaces keep tokens isolated between applications. This is usually desirable: Billing does not need to read tokens used by Orders.

## 9. SSO Does Not Require Sharing Cookies Between Applications

In SSO, the browser may hold three separate cookies:

| Cookie | Domain | Purpose |
|---|---|---|
| IdP session cookie | `login.example-idp.com` | Maintain login session at the IdP |
| Orders session cookie | `orders.example.com` | Maintain local Orders session |
| Billing session cookie | `billing.example.com` | Maintain local Billing session |

When the user visits Billing, Billing redirects the browser to the IdP. The browser sends the IdP cookie to the IdP according to cookie domain. The IdP uses that session to complete the authorization flow, then sends the browser back to Billing. Billing issues its own local cookie.

There is no need to configure `Domain=example.com` on session cookies just to achieve SSO. A domain-wide cookie can cause every matching subdomain to receive the same credential, widening the blast radius if one subdomain is compromised. Host-only session cookies usually provide cleaner boundaries for independent applications.

## 10. CSRF, State, and Nonce in SSO

Different anti-forgery layers serve different purposes:

- `state` binds the authorization response to the authorization request initiated by the client and helps prevent login CSRF/response injection.
- `nonce` binds the received ID Token to the OIDC authentication request, helping prevent replay/substitution in OIDC flows.
- PKCE uses a code verifier/challenge to protect the authorization code from interception and unauthorized use; enable it per client/provider best practices.
- The application's CSRF token protects state-changing requests authenticated via session cookies after login.

Do not replace CSRF protection on application endpoints with OIDC `state`. `state` protects the callback flow; CSRF tokens/SameSite and related defenses protect post-login requests. Also do not build weak `state`/`nonce` values from timestamps or usernames; use Spring Security's managed mechanism unless there is an explicit custom requirement.

For callback endpoints, keep the exact redirect URI registered at the IdP and disallow redirects to arbitrary client-supplied URLs. Check reverse proxy/forwarded header settings so `{baseUrl}` resolves to the correct external scheme/host.

## 11. Local Logout Differs from SSO Logout

There are multiple logout actions:

| Action | Impact |
|---|---|
| Local application logout | Clears `SecurityContext`, invalidates local Spring Session, and deletes local session cookie |
| IdP logout | Ends or updates the IdP browser session per provider policy |
| RP-initiated logout | Application asks the IdP to end the login session via the end-session endpoint if supported |
| Front-channel logout | IdP notifies relying-party applications via the browser; depends on support and browser behavior |
| Back-channel logout | IdP sends server-to-server notifications to applications to revoke corresponding local sessions |
| Token revocation | Revokes tokens at the authorization server per supported endpoint/policy |

Local logout does not automatically terminate the IdP session. A user can log out of Orders, visit Billing, and be silently re-authenticated via SSO if the IdP session remains valid.

Conversely, logging out at the IdP does not necessarily delete local sessions in all applications if those applications do not receive or process logout notifications. Clarify whether the product requires "log out of current app", "log out of IdP", or "log out of all apps".

### 11.1. Configuring Local Logout

With Spring Security Servlet, local logout can use the standard DSL:

```java
http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("ORDERS_SESSION"));
```

The cookie name must match the application's cookie serializer. Spring Session's cookie resolver may need configuration to clear the exact cookie name/path/domain. Do not assume the name is `JSESSIONID` if the application uses a custom cookie name.

If RP-initiated logout is needed, configure OIDC logout matching your IdP and Spring Security version; redirecting to the end-session endpoint must use a registered post-logout redirect URI and handle `id_token_hint` per provider requirements. Do not construct arbitrary logout URLs or pass tokens in query strings unless specified by the provider's standard flow.

### 11.2. Back-Channel Logout and Mapping to Local Sessions

Back-channel logout typically carries a logout token containing claims and a logout event per the OIDC Back-Channel Logout specification. The application must verify signature, issuer, audience, timestamps, and token constraints, then map `sid` or `sub` plus issuer to the local sessions to revoke under a defined contract.

Do not assume the IdP's `sid` claim equals the Spring Session ID. It is the IdP's session identifier, not the local cookie session ID. The application must maintain a secure mapping between issuer/subject/IdP `sid` and local session identifiers or principal indexes. Never expose this mapping to clients.

If the provider does not support back-channel logout, or the app does not implement the endpoint/validation, logging out at the IdP may not immediately terminate local sessions. When strong revocation is required, combine short TTLs, account status checks, token introspection/revocation, or a reliable notification mechanism.

## 12. Session Timeout and Token Lifetime Are Separate Clocks

In an SSO system, distinguish:

- Idle timeout of the local Spring Session.
- Absolute session lifetime of the application.
- IdP session lifetime.
- `exp` of the ID Token.
- Access Token lifetime.
- Refresh Token lifetime/rotation/revocation policy.

A local session may expire before the Access Token or vice versa. Never keep using an expired Access Token simply because Spring Session is still alive. Likewise, do not keep a local session alive indefinitely just because the IdP session still exists.

When the local session expires, the application can redirect to the IdP. If the IdP session is still valid, the user can re-authenticate without entering credentials. If the IdP session has expired, the IdP prompts for authentication per policy.

If a user is locked or permissions are revoked, waiting for local session TTL alone may be too slow. Use account status/version checks, token revocation, back-channel logout, or session invalidation policies suited to your sensitivity requirements.

## 13. Deploying Multiple Instances of the Same Application

Spring Session lets instances of a single application restore local sessions when a load balancer routes requests to another node. All nodes of the same application must agree on:

- Redis namespace or JDBC session tables/schema.
- Cookie name/domain/path and serializer.
- Compatible Spring Session/Spring Security versions.
- How `SecurityContext`, principals, and authorized clients (if stored in session) are serialized.
- Session timeout and cookie policies.
- OIDC client registration, issuer, redirect URI, and secrets.
- Forwarded headers/base URL behind a reverse proxy.

If one node uses a different namespace, a user may log in on node A and appear anonymous when the next request hits node B. If serializers differ, node B may error when reading `SecurityContext`. If the redirect URI is built from an internal host, the IdP may reject the callback or redirect improperly.

Different applications can share a Redis cluster, yet should separate namespaces/schemas and credentials under least privilege. Each application can run multiple instances sharing its own local session repository; Orders and Billing do not need to share a session repository.

## 14. Choosing Between Shared Sessions and SSO

| Criterion | Shared Spring Session | SSO via IdP, separate local sessions |
|---|---|---|
| Primary mechanism | Share session ID and session data | Share trust in identity via protocol |
| Cookie requirement | Usually requires browser to send the same session cookie to consumers | Each app has its own cookie; browser redirects to IdP |
| Repository | Same keyspace/table and contract | Can be completely separate |
| Serializer | Must be compatible across consumers | Each app can use its own serializer |
| Deployment coupling | High; session schema/security context must remain compatible | Lower; each app manages its own local session |
| Logout | Session invalidation can affect all consumers | Requires local logout plus logout propagation if global logout is desired |
| Authorization | Must still be checked separately | Must still be checked separately |
| Trust boundary | Consumers share credential/session domain | Each app trusts the IdP while keeping runtime state isolated |
| Best suited for | Modules belonging to a single application/trust boundary | Multiple independent applications needing a unified login experience |

Shared sessions can be useful for legacy modules deployed as a single unified system. For independent applications with separate release cycles or differing trust levels, SSO via an IdP typically provides cleaner boundaries: shared identity, separate local sessions.

## 15. Protecting the OIDC Client and Callback

OIDC login is part of the authentication boundary. Essential requirements:

1. Use HTTPS only in production.
2. Register exact redirect URIs; avoid overly broad wildcards.
3. Keep `client-secret` in a secret manager, never in source control.
4. Use authorization code flow; enable PKCE per best practices and provider/client support.
5. Ensure Spring Security manages state/nonce and validates the ID Token.
6. Verify issuer, audience, signature, expiration, nonce, and allowed algorithms.
7. Disallow open redirects via client-supplied return URLs.
8. Never log authorization codes, ID Tokens, Access Tokens, or Refresh Tokens.
9. Request only necessary scopes/claims; avoid collecting profile data the application does not need.
10. Maintain a procedure to rotate client secrets and update configurations without exposing secrets.

If using JWT access tokens to protect APIs, the resource server must validate tokens against issuer/audience and key rotation; never merely decode the payload and trust claims. If using opaque tokens, perform introspection per the authorization server's contract.

## 16. Testing SSO and Local Spring Session

Tests must prove two distinct properties: the IdP authenticates users centrally, and each application maintains its local session properly.

### 16.1. Testing Login Across Two Applications

1. Open Orders in a fresh browser and log in via the IdP.
2. Verify Orders creates its own local session cookie and a session record in Orders' namespace/table.
3. Open Billing in the same browser.
4. Verify the browser is redirected to the IdP and the IdP uses its existing IdP session per policy.
5. Verify Billing receives a valid callback and creates its own local session cookie and record.
6. Verify subsequent requests to Orders/Billing restore the local `SecurityContext` without calling the IdP on every request.
7. Delete Orders' local session and verify Billing continues working; revisit Orders to test SSO re-authentication.

### 16.2. Test Matrix

| Case | How to test | Expected result |
|---|---|---|
| Same IdP, separate repositories | Log in to A, then access B | B authenticates via IdP and creates a separate session B |
| Same Redis, separate namespaces | A creates session; B tries reading same ID in namespace B | B does not read A's session |
| Host-only cookies | Inspect browser cookie jar across subdomains | A's cookie is not sent automatically to B |
| Valid IdP session | Open app B after logging into A | IdP completes the flow without prompting for credentials |
| Expired IdP session | Open another application | IdP prompts for authentication per policy |
| Expired local session | Keep IdP session valid while deleting session A | A redirects to IdP and can establish a new local session |
| Local logout | Log out of A | Session A is deleted; B stays active under the local session model |
| IdP logout | End IdP session | Next authorization request cannot reuse old IdP session |
| Back-channel logout | Send valid/invalid logout tokens | Only valid tokens are processed and matching local sessions are revoked |
| Wrong token audience | Use token issued for another API | Resource server rejects it |
| Invalid state/nonce | Tamper with callback response | Authentication flow is rejected |
| Wrong redirect URI | Use unregistered host/scheme | IdP or client rejects callback |
| Rolling deployment | Two nodes of same app run two versions | Both read compatible local sessions and principal contracts |
| Two apps with differing authorities | Same principal calls endpoints A and B | Each app enforces its own authorization policy |

### 16.3. Testing Tools

- Use a test IdP realm or a testcontainer/mock OIDC provider to control claims, key rotation, and logout.
- Use browser automation or an HTTP client cookie jar to observe redirects, cookies, and callbacks.
- Use Redis/JDBC integration tests to verify local sessions are stored in the right namespace/table.
- Run two instances of the same application to test session failover across nodes.
- Use Spring Security's mock OIDC login support for unit/controller tests, without treating it as a substitute for end-to-end OIDC protocol tests.
- Inspect logs/telemetry to ensure tokens and cookies are never written out.

## 17. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution steps |
|---|---|---|
| Two apps share Redis yet have no SSO | Only sharing datastore without an OIDC/identity flow | Integrate both with an IdP or design intentional session sharing |
| SSO works despite different session stores | Expected behavior: central IdP authentication, separate app sessions | Preserve local session boundaries and review logout policy |
| User logs into A yet B still asks for credentials | B does not redirect to same IdP, IdP session expired, or policy requires re-auth | Check issuer, IdP cookie, prompt/max_age, and client config |
| B logs in yet every request becomes anonymous | Local `SecurityContext` is not saved/restored | Check Spring Session, `SecurityContextRepository`, cookie, and `SessionCreationPolicy` |
| Callback hits `redirect_uri_mismatch` | External scheme/host or redirect URI mismatch | Check registered URIs and forwarded headers/reverse proxy |
| `invalid_state` or nonce mismatch | Unstable callback session/cookie, nodes using different state stores, or tampered flow | Synchronize local sessions across nodes and keep state/nonce validation |
| ID Token deserialization/validation failure | Incorrect issuer, audience, keys, or clock skew | Check discovery metadata, JWK, client ID, and clock synchronization |
| Logout at A leaves B logged in | Local logout only, missing SLO/back-channel propagation | Clarify logout semantics and integrate provider notifications if needed |
| Logout at IdP leaves local sessions active | Missing back-channel/front-channel logout or local checks | Add logout propagation, suitable TTLs, or account/token status checks |
| A's token used to call B's API | Unscoped audience/scope | Enforce audience, scope, and resource server validation |
| Session cookie sent to multiple subdomains | Cookie domain too broad | Switch to host-only cookies per app |
| Tokens appear in logs | Overly verbose callback/header/body logging | Redact authorization codes, tokens, cookies, and secrets |

## 18. Selection and Implementation Workflow

When multiple applications need a shared login experience, follow this sequence:

1. Clarify whether the requirement is SSO or truly sharing the same session state.
2. If applications are independent, prefer OIDC with an IdP and separate local sessions.
3. Create a dedicated OIDC client registration per application with exact redirect URIs and minimal scopes.
4. Use Spring Security `oauth2Login()` to handle authorization codes, state, nonce, and ID Token verification.
5. Map identity via issuer + subject or a stable internal user ID; never use email as the unique key.
6. Configure Spring Session separately per app: namespace/schema, cookie name, and timeout.
7. Protect local session cookies with HTTPS, `Secure`, `HttpOnly`, SameSite, and host-only scope where appropriate.
8. Store access/refresh tokens server-side if needed; protect the authorized client store and avoid placing tokens in browser storage/logs.
9. Define local logout, IdP logout, back-channel/front-channel logout, and token revocation explicitly.
10. Test both applications against a real/test IdP provider, real datastore, and multiple instances.
11. Monitor authentication failures, callback errors, token refresh failures, local session creation/expiration, and logout propagation.

SSO and shared Spring Session solve two different problems. SSO allows multiple applications to trust an IdP to recognize the same user while each application keeps its own local session in Redis/JDBC. Shared sessions require applications to read the same session ID and share a compatible repository, cookie, serializer, and authentication contract. For independent applications, using OIDC SSO combined with separate Spring Sessions typically reduces coupling and limits blast radius; design explicit logout propagation if simultaneous sign-out across all applications is required.
