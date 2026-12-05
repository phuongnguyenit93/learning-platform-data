# WebFlux, SecurityContextRepository, and Authentication State in WebSession

In a Spring WebFlux application, Spring Security needs a place to store `SecurityContext` so that subsequent requests can restore authentication state. In a session-based login model, that storage is typically `WebSession`. `ServerSecurityContextRepository` is the reactive contract responsible for loading and saving `SecurityContext`; the `WebSessionServerSecurityContextRepository` implementation places the context into `WebSession`, while `NoOpServerSecurityContextRepository` does not persist context across requests.

Spring Session can manage `WebSession` using a shared store such as Redis, allowing multiple WebFlux instances to restore login state together. However, three layers must be distinguished: Spring Security authenticates and builds `SecurityContext`; `ServerSecurityContextRepository` decides where the context is stored; Spring Session and `ReactiveSessionRepository` persist `WebSession` data. Understanding these boundaries helps choose the right stateful or stateless model, handle logout, and prevent state loss when requests switch instances.

## 1. What Information Does SecurityContext Hold?

`SecurityContext` is the object Spring Security uses to hold the `Authentication` of the current request. `Authentication` typically contains the principal, credentials during appropriate stages of authentication, authorities, and authenticated status.

Example of retrieving the current identity in WebFlux:

```java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
}
```

In WebFlux, `ReactiveSecurityContextHolder` reads the context from Reactor Context. Do not use `SecurityContextHolder.getContext()` in the `ThreadLocal` style inside reactive handlers because a request may run across multiple threads and schedulers. Spring Security integrates with Reactor so the context propagates along the publisher chain.

`SecurityContext` represents the authentication state active within one processing flow. For that state to survive after the current request finishes, the application needs a persistence mechanism such as `ServerSecurityContextRepository`.

## 2. ServerSecurityContextRepository Is the Reactive Contract

In the Servlet stack, Spring Security has `SecurityContextRepository`. For WebFlux, the corresponding interface is `ServerSecurityContextRepository` in package `org.springframework.security.web.server.context`.

This contract provides two main operations:

```java
public interface ServerSecurityContextRepository {
    Mono<SecurityContext> load(ServerWebExchange exchange);
    Mono<Void> save(ServerWebExchange exchange, SecurityContext context);
}
```

- `load` restores `SecurityContext` for the current request. If no context exists, the publisher can complete empty.
- `save` saves the context after successful authentication. The publisher must be composed into the reactive stream so the save operation executes and errors can be handled.

The repository does not verify passwords, validate JWT signatures, or decide whether a user is authorized to call an endpoint. Those belong to `ReactiveAuthenticationManager`, authentication filters, and authorization rules. The repository only manages context persistence.

## 3. WebSessionServerSecurityContextRepository

`WebSessionServerSecurityContextRepository` is the implementation that stores `SecurityContext` in `WebSession`. When authentication succeeds, the repository puts the context into the session; on a subsequent request, it looks up the context from `WebSession` and supplies it to Spring Security.

```java
@Bean
ServerSecurityContextRepository securityContextRepository() {
    return new WebSessionServerSecurityContextRepository();
}
```

This implementation suits WebFlux applications using session-based authentication, such as form login or an interactive authentication flow needing to retain state across multiple requests.

Basic flow:

1. The client sends login credentials.
2. The authentication filter passes credentials to `ReactiveAuthenticationManager`.
3. The authentication manager verifies credentials and returns an authenticated `Authentication`.
4. Spring Security creates or updates `SecurityContext`.
5. `WebSessionServerSecurityContextRepository.save(...)` saves the context into `WebSession`.
6. `WebSession` is saved by Spring Session to the repository when the response lifecycle finishes.
7. The client receives the session ID, typically via cookie.
8. The next request sends back the ID; Spring Session restores `WebSession` and the `SecurityContext` repository restores the context.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as AuthenticationWebFilter
    participant A as ReactiveAuthenticationManager
    participant S as ServerSecurityContextRepository
    participant W as WebSession
    participant R as Spring Session repository
    C->>F: Login credentials
    F->>A: authenticate(token)
    A-->>F: Authenticated Authentication
    F->>S: save(exchange, SecurityContext)
    S->>W: Store SecurityContext in attributes
    F-->>C: Response and session cookie
    C->>R: Next request with session ID
    R-->>W: Restore WebSession
    W-->>S: SecurityContext attribute
    S-->>C: Context used for current request
```

The diagram depicts the logical sequence. Internal filters are responsible for restoring the context before authorization runs; controllers do not need to manually read a session attribute with Spring Security's internal name.

## 4. Configuring SecurityWebFilterChain to Use WebSession

A session-based WebFlux configuration can declare the repository explicitly:

```java
@Configuration
@EnableWebFluxSecurity
class SecurityConfiguration {

    @Bean
    ServerSecurityContextRepository serverSecurityContextRepository() {
        return new WebSessionServerSecurityContextRepository();
    }

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http,
            ServerSecurityContextRepository contextRepository) {

        return http
                .securityContextRepository(contextRepository)
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/public/**", "/login").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
```

This example uses default form login for illustration. In typical session-based WebFlux configurations, Spring Security may also use the `WebSession` repository by default; explicitly declaring the bean clarifies the persistence policy and makes it easy to change when needed. Verify builder APIs and package imports against your project's Spring Security version.

When using Spring Session WebFlux, `WebSession` is stored through the corresponding reactive repository, such as Redis. Spring Session does not replace `ServerSecurityContextRepository`; it provides the `WebSession` store that the security repository relies on.

## 5. How Is Authentication State Stored in WebSession?

`WebSessionServerSecurityContextRepository` manages an attribute dedicated to `SecurityContext`. The attribute name is a Spring Security internal detail; applications should use the repository rather than manually setting, reading, or writing internal keys.

`WebSession` can hold other attributes such as a shopping cart, UI preferences, or workflow state. Spring Session serializes the whole session according to the configured serializer/repository. Therefore, `SecurityContext` and related objects must also be compatible with the serialization mechanism in use.

Do not store extra self-managed copies of username, roles, or authentication state in multiple custom attributes if Spring Security already manages `SecurityContext`. Multiple sources of state can drift: the context says the user logged out while a custom attribute still says authenticated. If you need display metadata such as device name or login time, store it as a separate attribute, and never use that metadata instead of `Authentication` to grant permissions.

## 6. Spring Session Helps Share Authentication State Across Multiple Instances

If `WebSession` lives only in one instance's local memory, subsequent requests routed to another instance may fail to restore the session. When integrating Spring Session with reactive Redis, instances can read the same session from the shared store.

Example enabling Redis `WebSession` for WebFlux:

```java
@Configuration
@EnableRedisWebSession
class ReactiveSessionConfiguration {
}
```

With Spring Session versions supporting indexed reactive repositories, you can choose `@EnableRedisIndexedWebSession` if the application also needs principal indexing and session lifecycle events. Use only one repository configuration annotation per application. Both cases require an appropriate reactive Redis connection factory.

Note on JDBC: the standard `JdbcIndexedSessionRepository` is a synchronous JDBC repository meant for Servlet applications. It is not a `ReactiveSessionRepository` and must not be called with `.block()` from WebFlux to simulate reactive integration. If an application needs WebFlux and a reactive shared store, Redis is the common reactive Spring Session option; using JDBC requires a separate reactive implementation or a differently designed architecture.

```mermaid
flowchart TD
    C[Client with session cookie] --> LB[Load balancer]
    LB --> A[WebFlux instance A]
    LB --> B[WebFlux instance B]
    A --> SA[ServerSecurityContextRepository]
    B --> SB[ServerSecurityContextRepository]
    SA --> WA[WebSession]
    SB --> WB[WebSession]
    WA <--> R[(Reactive Spring Session repository\nShared Redis)]
    WB <--> R
```

To share authentication state properly, instances must align on:

- Same Redis cluster/database and session namespace.
- Same cookie name, domain, path, and session ID resolution method.
- Same serializer configuration and ability to read `SecurityContext`/`Authentication` attributes.
- Compatible principal and authority classes across running versions.
- Same timeout policy and Spring Security configuration.

Merely sharing Redis is not enough if namespaces differ or one instance cannot deserialize a principal written by another instance. During rolling updates, test a login request on instance A followed by the next request handled on instance B.

## 7. Distinguishing Reactor Context from WebSession Persistence

These are two distinct state layers:

| Layer | Scope | Purpose |
|---|---|---|
| Reactor Context | Current reactive chain | Provides SecurityContext to operators and handlers within the active request |
| WebSession | Across multiple requests | Holds server-side session state |
| ReactiveSessionRepository | Shared data store | Saves and restores WebSession across requests/instances |

Spring Security places the loaded context into Reactor Context so reactive code can read it via `ReactiveSecurityContextHolder`. `ServerSecurityContextRepository` is responsible for loading and saving context across requests. If a custom filter only sets the context in Reactor Context without saving to the repository, the current request may see the user as authenticated while the next request loses that state.

Conversely, merely writing an object to `WebSession` without letting Spring Security restore and place the context into Reactor Context may prevent authorization filters from seeing the corresponding `Authentication`. Let the integrated filters and repository perform both steps in order.

## 8. Using NoOpServerSecurityContextRepository for Stateless Authentication

Not every application wants to store authentication state in `WebSession`. For stateless APIs using bearer tokens, each request carries credentials and is verified independently. `NoOpServerSecurityContextRepository` neither saves nor restores `SecurityContext` across requests.

```java
@Bean
SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
    return http
            .securityContextRepository(
                    NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(exchanges -> exchanges
                    .pathMatchers("/health", "/public/**").permitAll()
                    .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .build();
}
```

In this configuration, the bearer token is verified per OAuth2 Resource Server configuration; the current request's context is still used in Reactor Context, but is not saved into `WebSession` by this repository.

`NoOpServerSecurityContextRepository` does not guarantee on its own that the entire application never creates a `WebSession`. Other components such as a CSRF token repository, request cache, or OAuth authorization request storage may still use `WebSession`. If the goal is a stateless API, audit all security and application components that can create sessions, not only `ServerSecurityContextRepository`.

## 9. Do Not Confuse Session-Based Authentication with JWT Authentication

The two models maintain state differently:

| Criterion | Session-Based | Stateless Bearer Token |
|---|---|---|
| Client-sent credential | Session ID, typically via cookie | Access token, typically via `Authorization: Bearer` |
| Authentication state | SecurityContext stored in WebSession | Token verified per request |
| Persistence | WebSession and session repository | Typically does not need SecurityContext repository across requests |
| Revocation | Invalidate session in shared store | Depends on token type and revocation/expiry mechanism |
| CSRF | Must evaluate because browsers send cookies automatically | Depends on how credentials are sent and other app mechanisms |

A session ID is not a JWT. A JWT does not automatically become a session. An access token may use the JWT format, yet its role remains an OAuth credential verified by a resource server. Do not put a JWT into a `SecurityContext` attribute or session ID header and expect Spring Security to misinterpret the mechanism.

## 10. Custom Authentication Filters Must Save the Context

When using a built-in authentication filter like `AuthenticationWebFilter`, configure `ServerSecurityContextRepository` so the filter saves the context after successful authentication. Configuration skeleton example:

```java
AuthenticationWebFilter authenticationWebFilter =
        new AuthenticationWebFilter(authenticationManager);

authenticationWebFilter.setServerAuthenticationConverter(
        authenticationConverter);
authenticationWebFilter.setSecurityContextRepository(
        securityContextRepository);
```

The filter is registered at the proper position in `SecurityWebFilterChain` per Spring Security filter ordering. The converter turns the request into an authentication token; the authentication manager verifies the token; the repository saves `SecurityContext` upon success.

If writing a custom `WebFilter` instead of using a built-in filter, you must fulfill both responsibilities:

1. Put `SecurityContext` into the Reactor Context of the current request.
2. Call `ServerSecurityContextRepository.save(exchange, context)` and compose the `Mono<Void>` into the reactive chain so the context persists for the next request.

Conceptual example of the save operation:

```java
SecurityContext context = new SecurityContextImpl(authentication);

return securityContextRepository.save(exchange, context)
        .then(chain.filter(exchange)
                .contextWrite(ReactiveSecurityContextHolder
                        .withSecurityContext(Mono.just(context))));
```

This snippet illustrates sequencing, not a complete custom authentication filter. In real code, place the filter in the right order, handle authentication failures, avoid saving context when authentication is invalid, and ensure the save publisher is subscribed to by the request chain. Prefer Spring Security's built-in filter mechanisms unless special requirements apply.

Do not call `subscribe()` separately for the save operation and do not call `block()` in WebFlux. If the save is detached from the request publisher, the response may finish before authentication state is persisted.

## 11. Logout Must Clear Server-Side Authentication State

In session-based authentication, logout must remove `SecurityContext` from the repository and usually invalidate `WebSession` to revoke the session ID. Spring Security WebFlux provides logout handlers to execute these actions.

Example logout endpoint configuration:

```java
@Bean
SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
    return http
            .authorizeExchange(exchanges -> exchanges
                    .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout.logoutUrl("/logout"))
            .build();
}
```

Spring Security WebFlux's default logout coordinates clearing the security context and `WebSession` via default logout handlers. If you replace logout handlers with custom ones, ensure both the context in `ServerSecurityContextRepository` and the server-side session are revoked as required.

Do not only delete the cookie on the client. If the session in Redis still holds `SecurityContext` and remains valid, a client holding the old session ID can keep using the session. Conversely, if the session has been invalidated while the cookie is not yet expired, the browser may resend the old ID; the repository must not restore a deleted session.

## 12. Timeout and WebSession Lifecycle

`SecurityContext` stored in `WebSession` is subject to the session's lifetime. Once a session logically expires, subsequent requests must not restore context from the old session. With Spring Session Redis, timeout translates into the repository's TTL and expiration policy; physical key deletion may happen later than the moment the session becomes invalid.

The session ID cookie and server-side timeout are two distinct mechanisms. The cookie may remain in the browser after `WebSession` expires; in that case, the old ID cannot restore `SecurityContext`. Conversely, the cookie may expire before the session in Redis.

Set timeouts according to application sensitivity. Administrative sessions or sensitive transactions may require shorter lifetimes and re-authentication for critical actions. Do not treat a `SecurityContext` still present in a session as sufficient authorization for every action; authorization must still verify authorities and permissions on specific resources.

## 13. Serialization of SecurityContext and Principal

When `WebSession` is stored in Redis, session attributes must be serialized. `SecurityContext` typically references `Authentication`, the principal, and authorities. Therefore, custom principals or authority objects must be compatible with the serializer and readable by all instances.

Practical guidelines:

- Use small, stable principal objects without runtime dependencies such as requests, services, or ORM sessions.
- Store only details needed for authentication and authorization; avoid storing raw credentials or unnecessary secrets.
- Ensure custom `UserDetails`/principals and authorities serialize properly under your actual configuration.
- Keep packages, schemas, and serializers compatible during rolling deployments.
- Do not enable broad polymorphic deserialization just to reconstruct arbitrary custom principal types.
- Test reading `SecurityContext` written by another instance and by previous application versions.

If `SecurityContext` deserialization fails, the application must treat it as an unsafe/unauthenticated state and require re-authentication per policy. Never fall back to a default principal or default permissions.

## 14. CSRF and Cookies in the WebSession Model

Session-based authentication typically uses cookies. Browsers automatically send matching cookies based on domain/path and `SameSite` policy. Therefore, applications must evaluate CSRF for state-changing requests. Spring Security WebFlux has CSRF protection and matching token repositories; do not disable CSRF just because sessions are stored in Redis.

Cookie attributes such as `Secure`, `HttpOnly`, `SameSite`, domain, and path must be configured per environment. `HttpOnly` restricts JavaScript from reading cookies yet does not stop browsers from sending requests; `SameSite` mitigates some cross-site scenarios yet does not replace all CSRF defenses. When running behind a TLS-terminating proxy, configure trusted forwarded headers so `Secure` cookies are emitted properly.

If using bearer tokens in the `Authorization` header without cookie authentication, the CSRF surface differs from session cookies. Still, inspect all credentials automatically sent by browsers and any endpoints that still rely on `WebSession`.

## 15. Multiple Instances and Version Changes

In a distributed deployment, one request may log in on instance A and the next request may go to instance B. For B to restore authentication state:

1. A must save `SecurityContext` to `WebSession` via the repository.
2. Spring Session must persist `WebSession` to the shared store before the response completes.
3. The response must send the valid session ID to the client.
4. B must receive the right cookie/header and use the same namespace/repository.
5. B must be able to deserialize `SecurityContext`, the principal, and authorities.
6. Spring Security must restore the context before performing authorization.

If any step is broken, users may be randomly prompted to log in again or requests treated as anonymous. Sticky sessions can mask session-sharing bugs, but cannot replace a shared store when failover and horizontal scaling are goals.

When upgrading Spring Security or modifying principal classes, test sessions written by the old version. You can let old sessions expire by TTL before removing support for reading the old format, or implement a versioned compatibility strategy. If compatibility cannot be guaranteed, plan to force re-authentication during cutover.

## 16. Common Configuration Mistakes

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Login succeeds but next request becomes anonymous | Context only placed in Reactor Context, not saved to repository | Check `ServerSecurityContextRepository.save` in authentication flow |
| Every request prompts to log in again | Cookie ID not sent, WebSession not saved, or repository uses different namespace | Check `Set-Cookie`, request cookies, and Spring Session repository |
| Instance A sees user logged in, instance B does not | Store not shared, incompatible serializer or namespace | Compare configurations across instances and inspect session in store |
| Stateless API still creates WebSession | CSRF, request cache, or another component still uses session | Inspect session-backed components outside the context repository |
| Old session ID still works after logout | Only cookie deleted or custom logout handler fails to invalidate session | Check context repository and WebSession invalidation |
| Principal deserialization error | Incompatible principal/authority class or unsupported serializer | Check serializer, classpath, and schema version |
| Controller does not see Authentication | Reading ThreadLocal `SecurityContextHolder` instead of Reactor Context or wrong filter order | Use `ReactiveSecurityContextHolder` and inspect filter chain |
| CSRF fails after switching to sessions | Out-of-sync cookie/CSRF token repository or missing token | Check CSRF configuration, cookies, and request tokens |

## 17. Testing SecurityContextRepository and WebSession

An integration test suite should prove authentication state persists across requests, not just within a single reactive chain:

1. Send an unauthenticated request to a protected endpoint and verify redirection to login or the expected status.
2. Perform login with valid credentials.
3. Verify the response issues a session cookie per the configured resolver.
4. Send a new request with that cookie and verify `ReactiveSecurityContextHolder` supplies the authenticated principal.
5. Verify `WebSession` in Redis contains serialized security state in the expected format without logging sensitive payloads.
6. Route a subsequent request to another instance and confirm context is still restored.
7. Log out and confirm `WebSession`/context have been revoked.
8. Resend the old cookie and confirm the request is no longer authenticated by the logged-out session.
9. Let the session expire and confirm later requests do not restore the old context.
10. With a stateless configuration, confirm the context exists only during requests carrying a valid token and is not saved to `WebSession`.

You can use `WebTestClient` and Spring Security's test support to simulate requests. With reactive repositories, use `StepVerifier` or asynchronous assertions to await completion; never call `.block()` in application code. Include tests with real Redis or a Redis container to verify serialization and session sharing across instances.

## 18. Choosing a Repository by Authentication Architecture

| Requirement | Appropriate Repository |
|---|---|
| Interactive login, persisting state via cookie | `WebSessionServerSecurityContextRepository` |
| WebFlux using Spring Session Redis to share login state across instances | `WebSessionServerSecurityContextRepository` combined with reactive Spring Session Redis repository |
| API authenticating each request via bearer token, no context saved across requests | `NoOpServerSecurityContextRepository` |
| Custom authentication filter needing persistence | `ServerSecurityContextRepository` configured on the filter and composed into the reactive chain |

Do not pick stateless just because the app has REST endpoints; base the choice on how clients send credentials and state revocation needs. Likewise, do not pick session-based just because Redis is present; saving `SecurityContext` makes sense when the application genuinely needs to maintain authenticated sessions across requests.

## 19. Implementation Process

1. Identify the authentication model: session-based or stateless bearer token.
2. For session-based, configure `WebSessionServerSecurityContextRepository` and an appropriate reactive Spring Session repository.
3. For stateless, use `NoOpServerSecurityContextRepository` and check whether other components still create sessions.
4. Ensure authentication filters save the context after successful authentication and place the context into Reactor Context for the current request.
5. Configure cookies, CSRF, timeout, and logout according to your threat model.
6. Verify serialization of principals/authorities and compatibility across instances.
7. Test login, subsequent requests, instance switching, logout, expiry, and repository errors.
8. Monitor abnormal anonymous rates, deserialization failures, Redis errors, session counts, and logout failures.

## 20. Official Documentation for Version Verification

APIs and configurations can vary across Spring Security and Spring Session versions. When implementing, verify against the exact version documentation:

- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security API — ServerSecurityContextRepository](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/context/ServerSecurityContextRepository.html)
- [Spring Session — WebFlux integration](https://docs.spring.io/spring-session/reference/web-session.html)

In WebFlux session-based authentication, `ServerSecurityContextRepository` is the bridge between authentication state and `WebSession`. `WebSessionServerSecurityContextRepository` persists the context for later requests to restore; Spring Session provides `WebSession` persistence via a shared store. For stateless APIs, `NoOpServerSecurityContextRepository` holds the context for the current request without persisting it across requests. Choosing the right mechanism, composing reactive save operations, and testing across multiple requests/instances keep authentication state consistent, ensure logout takes effect, and prevent a stateless design from accidentally relying on sessions.
