# Testing SecurityContext and Reactive Session Limits by Version

## Lesson Objectives

In a Spring WebFlux application, security operates over the reactive pipeline and `WebSession` rather than Servlet `HttpSession`. Spring Security places `SecurityContext` into the Reactor Context so reactive components can read the current identity. If the application needs to maintain login across multiple requests, `SecurityContext` must be stored in `WebSession` using an appropriate `ServerSecurityContextRepository`. Spring Session can replace the default `WebSession` with sessions stored in Redis so multiple instances restore the same authentication state.

Concurrent session limits also depend on version. Spring Security added `ReactiveSessionRegistry` and reactive concurrent session control starting in version 6.3. Spring Session added `SpringSessionBackedReactiveSessionRegistry` along with indexed Redis `WebSession` configuration starting in version 3.3. If using the default in-memory registry, session limits are tracked only within a single JVM; for limits to work across multiple nodes, the registry must read data from the shared session store and look up sessions by principal.

After this lesson, you will be able to:

- Distinguish `SecurityContext` in Reactor Context from `SecurityContext` stored in `WebSession`.
- Test `WebSessionServerSecurityContextRepository` and `NoOpServerSecurityContextRepository`.
- Configure Spring Session Redis for WebFlux using `ReactiveSessionRepository`.
- Test `SecurityContext` across multiple requests and multiple instances using session cookies.
- Use `StepVerifier` to verify `ReactiveSecurityContextHolder`.
- Use `WebTestClient` to test login, protected endpoints, and post-request authentication state.
- Configure session limits with `SessionLimit` and `ReactiveSessionRegistry`.
- Distinguish `InMemoryReactiveSessionRegistry` from `SpringSessionBackedReactiveSessionRegistry`.
- Verify the principal index required for distributed session limits.
- Recognize version differences across Spring Security 6.2, 6.3+ and Spring Session 3.3+.
- Avoid confusing Servlet `HttpSession`/JDBC sessions with WebFlux `WebSession`/reactive repositories.

## 1. WebFlux Uses WebSession and Reactor Context

Servlet Spring MVC uses `HttpServletRequest`, `HttpSession`, servlet filters, and `ThreadLocal`-based `SecurityContextHolder`. Spring WebFlux uses `ServerWebExchange`, `WebSession`, `WebFilter`, and Reactor Context.

During a reactive request, execution can hop across multiple threads or schedulers. Therefore, you cannot rely on `ThreadLocal` to propagate identity from the start of the pipeline to the end. Spring Security uses Reactor Context and provides `ReactiveSecurityContextHolder` to access `SecurityContext`.

The two state-holding places have different responsibilities:

| Component | Responsibility |
|---|---|
| Reactor Context | Carries `SecurityContext` during execution of a reactive chain |
| `ReactiveSecurityContextHolder` | API to read/set `SecurityContext` in Reactor Context |
| `ServerSecurityContextRepository` | Loads and saves `SecurityContext` across requests |
| `WebSession` | WebFlux session, which can contain `SecurityContext` and application attributes |
| `ReactiveSessionRepository` | Creates, finds, saves, and deletes `Session` reactively |
| `ReactiveSessionRegistry` | Tracks a principal's sessions to enforce concurrent session limits |

A request can load `SecurityContext` from `WebSession` and put it into Reactor Context. When the request ends, context inside Reactor Context does not automatically survive into the next request. To keep the user logged in, the application must save `SecurityContext` into `WebSession` and restore it on the next request.

### Authentication Restoration Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as WebFlux WebSessionManager
    participant R as Spring Session Reactive Repository
    participant S as Spring Security WebFilter
    participant A as Reactive Controller

    C->>W: Request + SESSION cookie
    W->>R: Find WebSession by ID
    R-->>W: Session and attributes
    W->>S: ServerWebExchange with WebSession
    S->>W: Load SecurityContext via repository
    W-->>S: SecurityContext
    S->>S: Put context into Reactor Context
    S->>A: Run reactive handler
    A->>S: ReactiveSecurityContextHolder
    S-->>C: Response
~~~

If `SecurityContext` is not saved or not reloaded, the first request can authenticate successfully while the next request becomes anonymous. Tests must go through at least two separate requests to catch this bug.

## 2. ReactiveSecurityContextHolder Is Not SecurityContextHolder

In WebFlux, use `ReactiveSecurityContextHolder`:

~~~java
Mono<String> currentUsername =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName);
~~~

Do not use the following imperative snippet inside a reactive pipeline to read current identity:

~~~java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
~~~

`SecurityContextHolder` typically relies on `ThreadLocal` in Servlet applications. In a reactive flow, threads can change between operators; `ThreadLocal` values are not guaranteed to follow the subscription.

### Passing Context in Tests

You can create a test `Authentication` and place it into Reactor Context:

~~~java
Authentication authentication =
        new TestingAuthenticationToken(
                "alice",
                "unused",
                "ROLE_USER"
        );

Mono<String> username =
        ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName());

StepVerifier.create(
        username.contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(authentication)
        )
)
.expectNext("alice")
.verifyComplete();
~~~

This is a unit test for reading context within a reactive chain. It does not prove login was saved into `WebSession`, a cookie was issued, or the next request restores context. Those behaviors require integration tests via `WebTestClient` and a real repository.

### Reactor Context Boundaries

- Context is tied to a subscription, not a global variable.
- Reactive operators continuing the same subscription can access the context.
- When creating an independent reactive chain, do not assume context appears automatically.
- Reactive security methods generally need to return `Mono` or `Flux` so Spring Security integrates context.
- Do not call `block()` on the request path just to fetch `Authentication`; doing so can block the event loop and defeat non-blocking benefits.

## 3. ServerSecurityContextRepository Decides How Login Persists

`ServerSecurityContextRepository` defines how Spring Security loads and saves `SecurityContext` for a `ServerWebExchange`.

Two common choices:

| Repository | Behavior | Use case |
|---|---|---|
| `WebSessionServerSecurityContextRepository` | Saves `SecurityContext` in `WebSession` and reloads on subsequent requests | Form login or cookie-based applications needing persistent login |
| `NoOpServerSecurityContextRepository` | Does not store `SecurityContext` across requests | Stateless APIs using bearer tokens or per-request authentication |

`WebSessionServerSecurityContextRepository` also rotates the Session ID when saving `SecurityContext` to mitigate session fixation risk. This is an important behavior to test after successful authentication.

### Configuring the WebSession Repository

~~~java
@Bean
ServerSecurityContextRepository securityContextRepository() {
    return new WebSessionServerSecurityContextRepository();
}
~~~

With form login, you can attach the repository explicitly to both context loading and the authentication filter:

~~~java
@Bean
SecurityWebFilterChain springSecurityFilterChain(
        ServerHttpSecurity http,
        ServerSecurityContextRepository securityContextRepository
) {
    return http
            .authorizeExchange(authorize -> authorize
                    .pathMatchers("/login", "/assets/**").permitAll()
                    .anyExchange().authenticated()
            )
            .securityContextRepository(securityContextRepository)
            .formLogin(form -> form
                    .securityContextRepository(securityContextRepository)
            )
            .build();
}
~~~

This configuration illustrates form login. In a real application, add an authentication provider, success handlers, and appropriate CSRF policies. Reactive Spring Security enables CSRF by default; login/logout `POST` requests in tests must handle tokens properly.

### Stateless Configuration

For APIs authenticating each request independently with JWT, you can use `NoOpServerSecurityContextRepository`:

~~~java
@Bean
SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
    return http
            .securityContextRepository(
                    NoOpServerSecurityContextRepository.getInstance()
            )
            .authorizeExchange(authorize -> authorize
                    .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
}
~~~

Stateless configuration does not mean the entire application can never create a `WebSession`. CSRF, request caches, or other components may need `WebSession` depending on configuration. Tests should verify the exact target property: `SecurityContext` is not saved across requests via the NoOp repository, rather than assuming no session exists anywhere in the system.

### HTTP Basic Can Differ from Form Login

In modern reactive Spring Security versions, HTTP Basic defaults to `NoOpServerSecurityContextRepository` unless configured otherwise, whereas form login defaults to `WebSessionServerSecurityContextRepository`. Therefore, if you want HTTP Basic to establish a persistent login session across requests, configure the repository explicitly for HTTP Basic:

~~~java
.httpBasic(basic -> basic
        .securityContextRepository(securityContextRepository)
)
~~~

Do not test only form login and conclude that every authentication mechanism saves context the same way.

## 4. Spring Session Integrates WebFlux via ReactiveSessionRepository

Spring Session WebFlux integrates with `WebSession` via `WebSessionManager` and `ReactiveSessionRepository`. The application continues using the `WebSession` API; Spring Session provides the implementation persisting sessions to an external data store.

With reactive Redis, basic configuration:

~~~java
@Configuration
@EnableRedisWebSession
class ReactiveSessionConfiguration {
}
~~~

This configuration uses Reactive Redis and creates a `WebSessionManager` backed by Spring Session. A `ReactiveRedisConnectionFactory` must be present in the application context. The Redis repository provides reactive operations to create, load, save, and delete sessions.

Do not use this Servlet configuration for WebFlux:

~~~java
@EnableRedisHttpSession
~~~

That annotation is for `HttpSession` and Servlet filters. WebFlux needs `WebSession` and `WebSessionManager`.

### ReactiveSessionRepository Has a Reactive API

Repository operations return `Mono` instead of synchronous results:

- `createSession()`: `Mono` of a new session.
- `findById(id)`: `Mono` of the session, or empty when not found.
- `save(session)`: `Mono<Void>`.
- `deleteById(id)`: `Mono<Void>`.

In controllers, prefer using `WebSession` via `ServerWebExchange` or WebFlux APIs. Do not access the repository directly to bypass the `WebSession` lifecycle unless there is an explicit architectural reason.

### Cookie Identifying WebSession

Spring Session WebFlux uses `CookieWebSessionIdResolver` by default. The cookie is usually named `SESSION`; applications can change the name, `Path`, or `SameSite` via a `WebSessionIdResolver` bean.

Example:

~~~java
@Bean
WebSessionIdResolver webSessionIdResolver() {
    CookieWebSessionIdResolver resolver = new CookieWebSessionIdResolver();
    resolver.setCookieName("SESSION");
    resolver.addCookieInitializer(builder -> builder.path("/"));
    resolver.addCookieInitializer(builder -> builder.sameSite("Lax"));
    return resolver;
}
~~~

When testing login, capture the cookie from the response and send it again on the next request. Do not assume `WebTestClient` retains cookies like a browser if the test client has not been configured with a cookie store.

## 5. How Is SecurityContext Stored in WebSession?

`WebSessionServerSecurityContextRepository` stores `SecurityContext` in an attribute of `WebSession`. When a new request arrives with a valid cookie, Spring Security loads the context from the session and places it into Reactor Context.

Storage flow:

1. The authentication filter validates credentials.
2. Authentication succeeds.
3. `ServerSecurityContextRepository` stores `SecurityContext` into `WebSession`.
4. `WebSession` is marked for saving.
5. Spring Session writes changes to `ReactiveSessionRepository`.
6. The resolver sends the Session ID back to the client.
7. The next request sends the cookie and restores `SecurityContext`.

### Testing Session Fixation

When `WebSessionServerSecurityContextRepository` saves `SecurityContext`, it rotates the Session ID to mitigate session fixation risks. Therefore, tests should retain the pre-authentication cookie if an anonymous session was created, and then compare it with the post-login cookie.

Not every configuration creates a session before login. If there is no pre-login ID, the test cannot assert that the ID changed; instead, verify that a post-login session is created, a cookie is issued, and `SecurityContext` is restored on the next request.

### ID Rotation and Session Attributes

Rotating the Session ID does not mean wiping the entire `WebSession`. Attributes that should be preserved can continue to exist. Tests must verify both the new identifier and that expected attributes remain readable.

Do not inspect only `Set-Cookie`. Send the next request with the new cookie and call an endpoint requiring authentication to prove the context was actually loaded.

## 6. Reactive Session Limits: Spring Security 6.3 Milestone

Reactive concurrent session control did not exist in older reactive Spring Security versions under the modern DSL. `ReactiveSessionRegistry` and `sessionManagement().concurrentSessions()` were added in Spring Security 6.3.

| Component | Version milestone | Meaning |
|---|---|---|
| `ReactiveSecurityContextHolder` | Spring Security 5.0 | Accesses `SecurityContext` in Reactor Context |
| `WebSessionServerSecurityContextRepository` | Spring Security 5.0 | Stores context in `WebSession` and rotates ID on save |
| `ReactiveSessionRegistry` | Spring Security 6.3 | Registry tracking reactive sessions by principal |
| Reactive concurrent session control DSL | Spring Security 6.3 | Configures `maximumSessions` in `ServerHttpSecurity` |
| `SpringSessionBackedReactiveSessionRegistry` | Spring Session 3.3 | Uses Spring Session repository as registry to work across multiple nodes |
| `EnableRedisIndexedWebSession` | Spring Session 3.3 | Indexed reactive Redis repository for finding sessions by principal |

When a project uses Spring Security 6.2 or earlier, do not copy the 6.3+ concurrent session control configuration. Upgrade through compatible Spring Boot/Spring Framework dependency management or implement a suitable custom session-limiting policy.

Spring Session 3.3+ provides `SpringSessionBackedReactiveSessionRegistry`. Upgrading only Spring Security to 6.3 while still using an in-memory registry does not provide distributed session limiting.

### Verifying Actual Dependencies

Before writing tests, check the project's dependency tree or dependency management to know exact versions of:

- Spring Boot version.
- Spring Security version.
- Spring Session version.
- Spring Data Redis version.
- Reactor version.

Do not bump a single Spring library to a newer version outside the BOM without verifying compatibility. Some DSL methods, handlers, or annotations can differ across major/minor versions.

## 7. Limiting Sessions with ReactiveSessionRegistry

Reactive Spring Security allows limiting concurrent sessions per principal. By default, the number of allowed sessions is unlimited.

Example limiting to one session per user:

~~~java
@Bean
SecurityWebFilterChain securityWebFilterChain(
        ServerHttpSecurity http,
        ReactiveSessionRegistry sessionRegistry
) {
    return http
            .authorizeExchange(authorize -> authorize
                    .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                    .concurrentSessions(concurrent -> concurrent
                            .maximumSessions(SessionLimit.of(1))
                            .sessionRegistry(sessionRegistry)
                    )
            )
            .build();
}
~~~

This DSL requires Spring Security 6.3 or later. To allow unlimited sessions, use `SessionLimit.UNLIMITED`.

### Limiting by User Authorities

`SessionLimit` can determine the maximum session count based on `Authentication`:

~~~java
private SessionLimit sessionLimit() {
    return authentication -> {
        boolean unlimited = authentication.getAuthorities().stream()
                .anyMatch(authority ->
                        authority.getAuthority().equals("ROLE_UNLIMITED_SESSIONS"));

        if (unlimited) {
            return Mono.empty();
        }

        boolean admin = authentication.getAuthorities().stream()
                .anyMatch(authority ->
                        authority.getAuthority().equals("ROLE_ADMIN"));

        return Mono.just(admin ? 3 : 1);
    };
}
~~~

In this example, a user with `ROLE_UNLIMITED_SESSIONS` has no limit, an admin has up to three sessions, and a regular user has one session. Real policies must rely on authorities granted by a trusted source, never roles taken from a client request.

### When the Limit Is Exceeded

The default behavior expires the least recently used sessions until the limit is met. This can be changed to reject new logins using `PreventLoginServerMaximumSessionsExceededHandler`:

~~~java
.sessionManagement(session -> session
        .concurrentSessions(concurrent -> concurrent
                .maximumSessions(SessionLimit.of(1))
                .maximumSessionsExceededHandler(
                        new PreventLoginServerMaximumSessionsExceededHandler()
                )
        )
)
~~~

Verify handler names and APIs against the Spring Security version in use. If using a custom maximum-sessions-exceeded handler, test both the new login result and the state of old sessions.

### Session Limits Do Not Automatically Log Out at the Identity Provider

If the application uses OAuth2 Login, Spring Security can expire the local `WebSession` without automatically invalidating the session at the Identity Provider. If IdP logout is required, configure a dedicated mechanism matching the provider and logout protocol.

## 8. InMemoryReactiveSessionRegistry Tracks Only Within One JVM

Spring Security provides `InMemoryReactiveSessionRegistry`. It is suitable for tests or single-instance applications, but the registry stores data in the process's memory.

In a multi-node deployment:

- Node A has registry A.
- Node B has registry B.
- A login at A is recorded in registry A.
- B does not automatically see records in A.
- Both nodes may evaluate session limits against their own separate datasets.

Therefore, using `InMemoryReactiveSessionRegistry` is insufficient to enforce cluster-wide session limits.

Do not confuse storing sessions in Redis with sharing the registry. The two components can be independent: the `WebSession` repository might be Redis while `ReactiveSessionRegistry` remains in-memory.

## 9. SpringSessionBackedReactiveSessionRegistry for Multiple Nodes

Spring Session provides `SpringSessionBackedReactiveSessionRegistry` to pull session information from the Spring Session repository instead of maintaining a per-JVM registry. This class exists from Spring Session 3.3 and requires a repository capable of finding sessions by principal index.

With reactive Redis, use the indexed `WebSession` configuration:

~~~java
@Configuration
@EnableRedisIndexedWebSession
class IndexedReactiveSessionConfiguration {
}
~~~

This annotation creates `ReactiveRedisIndexedSessionRepository`. The repository both manages sessions and implements `ReactiveFindByIndexNameSessionRepository` to find sessions by principal name.

Registering the registry:

~~~java
@Bean
ReactiveSessionRegistry reactiveSessionRegistry(
        ReactiveRedisIndexedSessionRepository repository
) {
    return new SpringSessionBackedReactiveSessionRegistry<>(
            repository,
            repository
    );
}
~~~

`ReactiveRedisIndexedSessionRepository` implements both `ReactiveSessionRepository` and `ReactiveFindByIndexNameSessionRepository`, so the same bean can be passed for both constructor arguments.

When combined with the concurrent session control DSL, all nodes query the shared session/index store. A session created on A is counted when a subsequent login arrives at B.

### Why Is an Indexed Repository Needed?

Session limits are counted per user, not merely by Session ID. The registry needs to find every session belonging to a principal to count them and apply the exceeded handler.

The basic `ReactiveRedisSessionRepository` can find sessions by ID but does not provide the equivalent principal index. `ReactiveRedisIndexedSessionRepository` provides indexed lookup and is the right choice for `SpringSessionBackedReactiveSessionRegistry`.

Do not configure a Spring Session-backed registry with a repository that only supports lookup by ID. Without `ReactiveFindByIndexNameSessionRepository`, the application lacks the data needed to locate a principal's sessions.

## 10. Principal Index Must Match Authentication

`ReactiveFindByIndexNameSessionRepository` uses the `PRINCIPAL_NAME_INDEX_NAME` index to locate a user's sessions. The indexed value must match how the registry represents the principal.

Spring Session Redis Indexed includes a `PrincipalNameIndexResolver` to identify the principal from `SecurityContext` saved in the session. However, applications using custom authentication flows or custom principals must verify the actual index created.

Checklist items:

- `SecurityContext` is saved into `WebSession` before the repository creates/updates the index.
- The principal has a stable, consistent name across requests.
- The principal string queried by the registry matches the indexed value.
- Custom `Authentication` does not change principal name between login and lookup.
- Sessions created via custom flows are also registered.
- If needed, a custom `IndexResolver` handles the principal according to the application's model.

Do not assume Spring Session automatically knows every way an application authenticates users. The repository can only index data the resolver recognizes.

### Testing the Principal Index

After logging in as user `alice`:

1. Capture the session cookie.
2. Confirm the session contains `SecurityContext`.
3. Query the repository by `PRINCIPAL_NAME_INDEX_NAME` with value `alice` in an integration test.
4. Confirm the session ID appears in the results.
5. Log in a second session with the same principal on another node.
6. Confirm the registry sees both sessions before enforcing the limit.

Do not treat internal Redis keys as a long-term API contract. Prefer verifying through `ReactiveFindByIndexNameSessionRepository`; if inspecting raw keys for debugging, pin the test to the specific repository version.

## 11. Testing SecurityContext with StepVerifier

`StepVerifier` is well suited for checking that a reactive pipeline receives the right `SecurityContext` from Reactor Context.

~~~java
@Test
void readsAuthenticationFromReactorContext() {
    Authentication authentication =
            new TestingAuthenticationToken(
                    "alice",
                    "unused",
                    "ROLE_USER"
            );

    Mono<String> username = ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);

    StepVerifier.create(
            username.contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(authentication)
            )
    )
    .expectNext("alice")
    .verifyComplete();
}
~~~

This test verifies the context API. It does not verify `SecurityContextRepository`, `WebSession`, or Redis.

### Testing Unset Context

If there is no `SecurityContext` in Reactor Context, `ReactiveSecurityContextHolder.getContext()` typically completes empty. Tests should verify that services handle this case safely instead of dereferencing the context as if authentication were always present.

### Testing Method Security

When using `@EnableReactiveMethodSecurity`, protected methods should return `Mono` or `Flux` so `SecurityContext` flows through Reactor Context.

Example:

~~~java
@PreAuthorize("hasRole('ADMIN')")
public Mono<String> adminOperation() {
    return Mono.just("allowed");
}
~~~

Tests should exercise both authorized and unauthorized users, verifying outcomes emitted through reactive signals. Do not invoke imperative methods and read `SecurityContext` from `ThreadLocal`.

## 12. Testing WebSession Persistence with WebTestClient

`StepVerifier` does not replace HTTP tests. To verify context is persisted across requests, use `WebTestClient` with a real application context, WebFlux security chain, and Spring Session repository.

A scenario:

1. Send a `POST` login request with valid credentials.
2. Handle the CSRF token if CSRF is enabled.
3. Capture the `SESSION` cookie from the response.
4. Send a `GET` request to a protected endpoint with that cookie.
5. Confirm the endpoint receives the expected username.
6. Send another request with the same cookie and verify context is still restored.
7. Log out or invalidate the session.
8. Resend the old cookie and confirm the request becomes unauthenticated.

Example capturing the cookie:

~~~java
EntityExchangeResult<byte[]> loginResult =
        webTestClient.post()
                .uri("/login")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(BodyInserters.fromFormData("username", "alice")
                        .with("password", "test-password"))
                .exchange()
                .expectStatus().is3xxRedirection()
                .expectBody()
                .returnResult();

ResponseCookie sessionCookie =
        loginResult.getResponseCookies().getFirst("SESSION");

assertThat(sessionCookie).isNotNull();
~~~

This is an illustrative skeleton. Form login may require a CSRF token; tests must retrieve the token or use `SecurityMockServerConfigurers.csrf()` per the test setup. A success handler may also return 200 instead of a redirect, so status assertions must match the application contract.

Use the received cookie on the next request:

~~~java
webTestClient.get()
        .uri("/api/me")
        .cookie("SESSION", sessionCookie.getValue())
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("alice");
~~~

If the cookie name is configured differently, use the actual name. Do not hard-code `SESSION` across numerous test helpers.

### Mock Users Do Not Prove Persistence

`WebTestClient` can use a mock user to test authorization:

~~~java
webTestClient.mutateWith(mockUser("alice"))
        .get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isOk();
~~~

This approach is useful for authorization tests, but does not prove login creates a `WebSession`, `SecurityContext` is serialized, or cookies work on subsequent requests. You still need a real login test against a real repository.

## 13. Testing Sequential Session Limits

With `maximumSessions` equal to 1 and the default handler:

1. Log in user `alice` on node A, capturing cookie A.
2. Log in the same user `alice` on node B, capturing cookie B.
3. Verify the registry retains only sessions allowed by the limit policy.
4. Send a protected request with cookie A.
5. Confirm session A has expired or is no longer authenticated.
6. Send a request with cookie B and confirm the new session works.

If using `PreventLoginServerMaximumSessionsExceededHandler`:

1. Log in on A.
2. Log in a second time on B.
3. Confirm the second login is rejected according to the handler.
4. Confirm cookie A can still access protected endpoints.
5. Confirm the registry did not leave behind an unwanted new session.

Do not inspect only the second login response. Verify the state of both the old session and the new session.

### Testing Limits by Role

If admins have up to three sessions and regular users have one session, test:

- Regular user: second login expires the old session or is rejected.
- Admin: three sessions are accepted; the fourth triggers the exceeded handler.
- User with unlimited authority: not restricted by `SessionLimit`.
- User changes role after logging in: determine whether policy is re-evaluated on next authentication or requires invalidating the current session.

## 14. Testing Multiple Nodes and a Shared Registry

This is the most important test when deploying WebFlux across multiple instances.

Model:

~~~text
                 Client
                   |
              Load balancer
               /         \
              v           v
         WebFlux A     WebFlux B
              |           |
              +-----+-----+
                    |
             Redis Indexed WebSession
                    |
        SpringSessionBackedReactiveSessionRegistry
~~~

Scenario:

1. Log in `alice` on A.
2. A stores `WebSession` and `SecurityContext` in Redis.
3. Log in `alice` a second time on B.
4. B queries the Redis-backed registry and sees the session from A.
5. The handler enforces the `maximumSessions` policy.
6. Subsequent requests using cookie A or B hit any node.
7. Only the valid session remains authenticated.

For the test to be valid:

- A and B must be two independent application instances.
- Same Redis endpoint and namespace.
- Same serializer and repository type.
- Same Spring Security configuration.
- Same principal mapping.
- Same reactive registry implementation.
- No separate `InMemoryReactiveSessionRegistry` per node.
- No sticky sessions keeping all requests on one node.

If a test merely runs two `WebTestClient` instances against the same application context, it does not prove the registry works across JVMs.

## 15. Testing Custom Authentication Flows

Spring Security automatically integrates concurrent session control into supported authentication mechanisms such as Form Login, OAuth2 Login, and HTTP Basic. This mechanism hooks into authentication success handlers.

If an application configures a custom `ServerAuthenticationSuccessHandler` that replaces the default handler list, concurrent session control may stop being invoked as expected.

When adding custom handlers, append to the configured handler list rather than accidentally replacing handlers registered by the session concurrency DSL. In versions providing a consumer API for `authenticationSuccessHandler`, add your handler to the existing list.

With custom authenticating `WebFilter`s:

- Determine whether the filter invokes the proper authentication success handlers.
- Register session information after successful authentication.
- Save `SecurityContext` into the repository.
- Verify the principal index is created.
- Test maximum sessions when logging in via the custom flow.
- Do not test only form login if production uses custom OAuth callbacks or token exchanges.

A hand-rolled authentication flow might save `SecurityContext` while skipping `ReactiveSessionRegistry`. Users can still log in, yet session limits silently fail to enforce.

## 16. Testing Truly Concurrent Session Limits

Two nearly simultaneous logins differ from two sequential logins. If both requests check the registry before either registers its session, a race condition can occur depending on the implementation, repository, and version.

A concurrency test should:

1. Start two instances.
2. Prepare the same principal.
3. Dispatch two login requests nearly simultaneously to the two nodes.
4. Use a test barrier so both requests start together.
5. Wait for both authentication flows to finish.
6. Query the registry by principal.
7. Verify the session count according to the chosen policy.
8. Test each cookie against a protected endpoint.
9. Repeat the test multiple times with the same dependency versions.

Do not use a fixed `Thread.sleep` as proof that logins truly overlapped. Use a barrier/latch or load-testing tool to coordinate and observe timing.

If business rules require a strict hard cap even during concurrent login races, verify whether the implementation and repository provide the required atomic admission guarantees. When needed, add shared admission control with transactions/atomic updates. Do not infer strict guarantees from sequential login tests alone.

## 17. Testing Session Invalidation and Logout

On logout or session expiration:

- `WebSession` must be invalidated.
- The reactive repository must delete or prevent the ID from loading as a valid session.
- The registry must update session information accordingly.
- Subsequent requests using the old cookie must not restore `SecurityContext`.
- The cookie resolver sends an expired cookie or deletes the cookie per configuration.

Some administrative operations need to revoke all sessions for a user, such as password changes or suspected account compromise. You can use `ReactiveSessionRegistry` to fetch sessions by principal, invalidate each `WebSession`, and remove them from `WebSessionStore`.

Conceptual example:

~~~java
Mono<Void> invalidateAllSessions(
        String username,
        ReactiveSessionRegistry registry,
        WebSessionStore webSessionStore
) {
    return registry.getAllSessions(username)
            .flatMap(information ->
                    webSessionStore.retrieveSession(information.getSessionId())
                            .flatMap(WebSession::invalidate)
                            .then(webSessionStore.removeSession(information.getSessionId()))
            )
            .then();
}
~~~

This is an illustrative skeleton that must be adapted to your specific `WebSessionStore` API and version. If a session no longer exists, handle empty gracefully. This operation requires authorization and auditing; never expose an arbitrary session-revocation endpoint to users.

## 18. Differences from Servlet and JDBC Limitations

Several Servlet configurations cannot be copied to WebFlux:

| Servlet | WebFlux |
|---|---|
| `HttpSession` | `WebSession` |
| `SessionRepositoryFilter` | `WebSessionManager`/`WebSessionStore` |
| `SessionRepository` | `ReactiveSessionRepository` |
| `ThreadLocal`-based `SecurityContextHolder` | `ReactiveSecurityContextHolder` in Reactor Context |
| `SessionRegistry` | `ReactiveSessionRegistry` |
| `@EnableRedisHttpSession` | `@EnableRedisWebSession` or `@EnableRedisIndexedWebSession` |
| `@EnableJdbcHttpSession` | No equivalent reactive JDBC `WebSession` configuration among common built-in repositories |
| `MockMvc` | `WebTestClient` |

The standard Spring Session JDBC repository uses synchronous JDBC and Servlet `HttpSession`. Do not attach `@EnableJdbcHttpSession` to WebFlux expecting `WebSession` to operate reactively.

Commonly provided `ReactiveSessionRepository` implementations include reactive map and reactive Redis. If an application needs WebFlux with relational-database-backed sessions, evaluate a custom `ReactiveSessionRepository` using a reactive driver (such as R2DBC) or another suitable design; do not invoke blocking JDBC on the event loop.

`ReactiveMapSessionRepository` is suited for tests or single-process utilities, not a durable clustered session store if backed by a local `ConcurrentHashMap`.

## 19. Testing Expiration and the Principal Index

Concurrent session control relies on registry data and `WebSession` state. Verify:

- Expired sessions are excluded from principal lookups.
- Invalidated sessions disappear from the registry.
- The principal index is updated when `SecurityContext` is saved.
- The index does not retain deleted session IDs.
- Cleanup tasks run according to the Redis indexed repository configuration.
- TTL and `maxInactiveInterval` align.
- A request after sufficient inactivity is no longer authenticated.

Redis indexed reactive repositories have their own indexing and cleanup mechanisms. Keyspace notifications or cleanup tasks can affect when metadata is purged. Tests should not assume physical cleanup happens instantaneously; what matters is that new requests cannot restore an expired session.

For stable expiration tests, use short timeouts in a test profile and verify via the repository/API. Do not rely on internal keys or fragile long sleeps.

## 20. Common Pitfalls

**Using `SecurityContextHolder` in WebFlux.**  
`ThreadLocal` is not guaranteed to propagate across reactive chains. Use `ReactiveSecurityContextHolder`.

**`StepVerifier` test passes, then concluding `SecurityContext` was persisted.**  
`StepVerifier` only proves context within a subscription. You need `WebTestClient` and cookies to test persistence across requests.

**Using `NoOpServerSecurityContextRepository` while expecting login persistence.**  
NoOp does not store context across requests. Use `WebSessionServerSecurityContextRepository` when cookie sessions are needed.

**Configuring only the `WebSession` repository while forgetting HTTP Basic.**  
HTTP Basic may default to NoOp. Configure the repository on the corresponding authentication filter.

**Using `InMemoryReactiveSessionRegistry` in a cluster.**  
That registry is process-local. Use `SpringSessionBackedReactiveSessionRegistry` with a principal-indexed repository.

**Using `@EnableRedisWebSession` and expecting to find all sessions by user.**  
The basic repository lacks the principal index provided by the indexed repository. Use `@EnableRedisIndexedWebSession` when a principal-based registry is required.

**Upgrading only Spring Security without upgrading Spring Session accordingly.**  
Reactive concurrent control arrived in Security 6.3; Spring Session-backed reactive registry arrived in Spring Session 3.3. Verify dependency alignment.

**Principal index does not match username.**  
The registry searches by the indexed value. Verify custom principals and how principal names are represented.

**Custom success handler drops concurrency control.**  
Retain default handlers or append handlers via the version-supported consumer API.

**Using Servlet `SessionCreationPolicy` or `HttpSession` in WebFlux.**  
Choose `WebSession` and the appropriate `ServerSecurityContextRepository`.

**Using blocking JDBC in reactive requests.**  
It can block the event loop. Choose a reactive store or isolate blocking work under a controlled design.

**Testing only sequential logins.**  
Fails to uncover races between two concurrent authentication flows across multiple nodes.

## 21. Pre-Release Checklist

### SecurityContext

- `SecurityContext` is stored via the `WebSession` repository if persistent login is required.
- `ReactiveSecurityContextHolder` reads the right `Authentication` inside `Mono`/`Flux`.
- Subsequent requests with a valid cookie restore the right principal.
- The Session ID rotates per session fixation protection when saving context.
- NoOp repository is used only for stateless flows.
- HTTP Basic, Form Login, and OAuth2 Login have matching repositories configured.
- Custom authentication flows are tested separately.

### Concurrent sessions

- Spring Security version supports reactive concurrent session control.
- `ReactiveSessionRegistry` is properly configured.
- InMemory registry is used only when single-JVM scope is acceptable.
- Multi-node setups use `SpringSessionBackedReactiveSessionRegistry`.
- Spring Session version is 3.3+ supporting the Spring Session-backed reactive registry.
- The repository supports `ReactiveFindByIndexNameSessionRepository`.
- The principal index is created and queried properly.
- `maximumSessions` and exceeded handler match policy.
- Both old and new sessions are tested after exceeding login limits.
- Concurrent logins are tested across two nodes.

### WebFlux and repository

- Uses `WebSession`, not `HttpSession`.
- Uses `@EnableRedisWebSession` or `@EnableRedisIndexedWebSession` as needed.
- Cookie resolver is consistent across nodes.
- Redis namespace, serializer, and TTL are compatible.
- No blocking JDBC is used as a reactive session repository.
- `WebTestClient` tests run against the real filter chain and repository.
- Cookies and Session IDs are never logged.
- Logout, invalidation, and expiration tests are present.

## 22. Self-Check

1. Through what mechanism is `SecurityContext` propagated in WebFlux?
2. How does `ReactiveSecurityContextHolder` differ from `SecurityContextHolder`?
3. What is the responsibility of `ServerSecurityContextRepository`?
4. When should `WebSessionServerSecurityContextRepository` be used?
5. When should `NoOpServerSecurityContextRepository` be used?
6. Why is `StepVerifier` insufficient to prove `SecurityContext` is persisted across requests?
7. Which Spring Security version introduced reactive concurrent session control?
8. Which Spring Session version introduced `SpringSessionBackedReactiveSessionRegistry`?
9. Why is `InMemoryReactiveSessionRegistry` insufficient for clusters?
10. Why is `ReactiveRedisIndexedSessionRepository` required?
11. What role does the principal index play in session limiting?
12. How does the default handler behave when the session count exceeds the limit?
13. How can a custom authentication success handler affect concurrent session control?
14. Why is `@EnableJdbcHttpSession` not a WebFlux configuration?
15. What must be verified when two logins happen concurrently on two nodes?

### Suggested Answers

1. Reactor Context, via `ReactiveSecurityContextHolder`.
2. `ReactiveSecurityContextHolder` reads context per subscription; `SecurityContextHolder` typically relies on `ThreadLocal` in imperative/Servlet flows.
3. Loads and saves `SecurityContext` for a `ServerWebExchange` across requests.
4. When a cookie-based application needs to store context in `WebSession` and restore it on subsequent requests.
5. When each request authenticates independently, such as stateless APIs using bearer tokens.
6. Because `StepVerifier` only checks Reactor Context within a single pipeline, without checking the `WebSession` repository or cookies.
7. Spring Security 6.3.
8. Spring Session 3.3.
9. Because the registry holds data in a single JVM's memory, invisible to other nodes.
10. Because it provides a principal index to look up sessions belonging to the same user.
11. The registry uses the index to list and count sessions per principal.
12. By default it expires the least recently used sessions; a handler can be configured to reject new logins instead.
13. If it replaces the default success handlers, the handler that registers the session may not be invoked.
14. It integrates synchronous Servlet `HttpSession`/JDBC; WebFlux uses `WebSession` and `ReactiveSessionRepository`.
15. Shared registry, principal index, state of both cookies, races between authentication flows, and the exceeded handler.

## Conclusion

In WebFlux, `SecurityContext` is placed into Reactor Context so reactive components can read it; to preserve login across requests, Spring Security must store the context in `WebSession` via `WebSessionServerSecurityContextRepository`. Spring Session replaces the default `WebSession` with a reactive repository such as Redis, enabling multiple nodes to restore the same session state.

Reactive concurrent session control arrived in Spring Security 6.3. The default `InMemoryReactiveSessionRegistry` tracks sessions only within one JVM. To limit sessions across multiple nodes, use Spring Session 3.3+ with `SpringSessionBackedReactiveSessionRegistry` and a principal-indexed repository, typically `@EnableRedisIndexedWebSession`. Tests must cover Reactor Context, login and protected requests via cookies, session limits, logout, the principal index, and two nodes sharing Redis. Never confuse Servlet/JDBC APIs with WebFlux; align dependency versions properly and verify both sequential and concurrent logins before release.
