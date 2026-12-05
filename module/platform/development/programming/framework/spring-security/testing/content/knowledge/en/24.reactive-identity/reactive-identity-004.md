# ReactiveSecurityContextHolder and Reactor Context

In traditional Spring MVC applications, developers commonly use `SecurityContextHolder.getContext()` to read the current user. This relies on a context storage strategy usually bound to `ThreadLocal`. However, a **WebFlux** request may cross multiple execution threads, multiple asynchronous operators, and multiple steps on different threads. If a reactive service continues reading identity via `SecurityContextHolder` like in Servlet code, it may receive `null`, an unexpected principal, or a state that does not reflect the request being handled.

In the **Reactive Identity** chapter of the **SPRING_SECURITY_TESTING** module, the core mechanism to grasp is **`ReactiveSecurityContextHolder` reading SecurityContext from the subscription's Reactor Context**. This lesson explains where the context lives, how it propagates through a `Mono`/`Flux` chain, why it differs from `ThreadLocal`, and how to verify real authentication/authorization policies using `StepVerifier` and `WebTestClient`. The module scope includes `spring-security-test`, `@WithMockUser`, `SecurityContext`, MockMvc on Servlet, and mocked JWT/OAuth2/OIDC; in this lesson, runtime examples focus on **Reactive/WebFlux**.

## 1. One Identity, Two Context Storage Models

| Concern | Typical Servlet/Imperative | Reactive/WebFlux |
|---|---|---|
| Where code reads identity | `SecurityContextHolder.getContext()` | `ReactiveSecurityContextHolder.getContext()` |
| Common state propagation mechanism | `ThreadLocal` per request/thread, with protection and cleanup mechanisms | **Reactor Context** per subscriber/subscription |
| Value read | Synchronous `SecurityContext` | `Mono<SecurityContext>` |
| Propagation across async steps | Must handle transferring/restoring context on thread switches | Reactor Context follows the **same reactive subscription chain**, even when switching schedulers properly |
| Unit testing | Can set `SecurityContextHolder` on the test thread | Attach context with `contextWrite(...)` or `StepVerifierOptions.withInitialContext(...)` |
| HTTP testing | `MockMvc` + Spring Security Test | `WebTestClient` + `mockUser()`/`mockJwt()`/`mockOidcLogin()` |

The two APIs cannot be swapped arbitrarily. `SecurityContextHolder` does not automatically become a global identity store for every WebFlux pipeline. Conversely, `ReactiveSecurityContextHolder.getContext()` creates a publisher to fetch the context **upon subscription**, rather than being a function that immediately retrieves an object when the method is called.

### Structure of Reactor Context

`reactor.util.context.Context` is a key/value map attached to a subscriber; it is used to carry metadata through Reactor operators without adding parameters to every method. `ContextView` provides a way to **read** the context; `Context` provides operations to create a new version when adding or removing keys.

```java
Mono<String> example = Mono.deferContextual(context -> {
    String requestId = context.getOrDefault("requestId", "unknown");
    return Mono.just("requestId=" + requestId);
});

StepVerifier.create(
        example.contextWrite(ctx -> ctx.put("requestId", "req-101")))
    .expectNext("requestId=req-101")
    .verifyComplete();
```

`deferContextual` reads data from Reactor Context **at subscribe time**. It is not like a global variable: two subscriptions can have two different `requestId` values even when sharing the same `Mono` instance.

Spring Security stores security data in Reactor Context using its internal structure, typically accessed via the `Mono<SecurityContext>` publisher. Therefore, **do not** look up an internal key yourself and cast it to `SecurityContext`. Use the public API `ReactiveSecurityContextHolder`.

## 2. Where Does SecurityContext Come From in WebFlux?

In an HTTP request passing through Spring Security WebFlux configuration, web filters handle authentication and place the context into the reactive chain. Depending on the mechanism (session login, HTTP Basic, Bearer JWT, OAuth2/OIDC Login), Spring Security may load a stored context from `ServerSecurityContextRepository`, create an authentication after authenticating, or combine both paths.

```mermaid
flowchart TD
    A["HTTP request to WebFlux"] --> B["SecurityWebFilterChain"]
    B --> C["Authentication: session / Basic / Bearer / OAuth2 login"]
    C -->|"Success"| D["SecurityContext containing Authentication"]
    C -->|"Missing or invalid"| E["Entry point / anonymous / deny per policy"]
    D --> F["Reactor Context of the request subscription"]
    F --> G["AuthorizationWebFilter / method security"]
    G -->|"Authorized"| H["Handler / service returns Mono or Flux"]
    G -->|"Insufficient permissions"| I["403 or configured response"]
    H --> J["ReactiveSecurityContextHolder.getContext()"]
    J --> K["Authentication: principal and authorities"]
```

The diagram is a conceptual model and does not prescribe the exact ordering of every WebFilter across all versions. Spring Security WebFlux includes components such as `ReactorContextWebFilter` that populate Reactor Context from the repository; authentication filters and authorization filters handle other stages. If a custom filter is placed before the context-populating mechanism, reading the context there may yield empty results.

**SecurityContext** holds `Authentication`. An authentication typically has:

- `getName()`: the name representing the principal.
- `getPrincipal()`: user, JWT principal, or another type.
- `getAuthorities()`: the set of `GrantedAuthority` used in authorization.
- `isAuthenticated()`: status of the authentication object per the implementation mechanism.
- `getCredentials()` and `getDetails()`: data that may be sensitive or dependent on the authentication method; avoid logging directly.

Do not rely solely on `Authentication.isAuthenticated()` to infer a logged-in user: an `AnonymousAuthenticationToken` can have `isAuthenticated() == true`. When enforcing access policies, let Spring Security evaluate `authenticated()`, `hasRole(...)`, `hasAuthority(...)`, or appropriate method security expressions.

## 3. Reading Authentication with ReactiveSecurityContextHolder

The basic API returns `Mono<SecurityContext>`:

```java
Mono<Authentication> authentication =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication);

Mono<String> currentName =
        authentication.map(Authentication::getName);
```

This is a **lazy** pipeline. When the method runs to construct `currentName`, it does not yet need to know who the user is. When Spring WebFlux subscribes to send the response, the request's context is retrieved.

Example of a service returning the current username:

```java
@Service
class CurrentIdentityService {

    Mono<String> currentUsername() {
        return ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName)
                .switchIfEmpty(Mono.error(
                    new IllegalStateException(
                        "Security context is unavailable")));
    }
}
```

Here, `switchIfEmpty` helps detect when a test/service runs **outside a security context**. It is not meant to replace the HTTP authentication entry point; a controller protected by `SecurityWebFilterChain` must have a policy to reject unauthorized requests before invoking business logic. If the application chooses a different policy for an empty context, handle it according to the contract rather than throwing a runtime error by default.

### Avoid Reading the Context with Blocking Code

Do not use:

```java
// Avoid doing this in a reactive handler/service:
SecurityContext context = ReactiveSecurityContextHolder
        .getContext()
        .block();
String username = context.getAuthentication().getName();
```

`block()` creates a separate subscription and blocks the thread. In WebFlux, it may be rejected on the event loop or break the continuity of Reactor Context and cause `null` when no context is present. Even when it runs, subscribing/blocking separately from the request subscription makes results hard to control.

Replace with:

```java
Mono<String> username =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName);
```

Then use `flatMap`/`map` to pass the value to the next operation, keeping all work inside one reactive chain.

## 4. contextWrite and Reactor Context Propagation Direction

One common point of confusion: **context propagates from the subscriber upstream during subscription**. `contextWrite` creates/augments a context that operators **upstream of that position** can read.

```java
Authentication alice = new UsernamePasswordAuthenticationToken(
        "alice", "n/a",
        List.of(new SimpleGrantedAuthority("ROLE_READER")));

Mono<String> source =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName);

Mono<String> withAlice = source.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice));

StepVerifier.create(withAlice)
        .expectNext("alice")
        .verifyComplete();
```

`withAuthentication(...)` creates the data needed for Reactor Context to hold a security context with the given authentication. This is a **very useful utility in tests**. Never create an admin-privileged authentication from unauthenticated user input in production just to "fill the context".

### Propagation Direction Diagram

```mermaid
flowchart BT
    A["Subscriber / StepVerifier"] --> B["contextWrite(withAuthentication(alice))"]
    B --> C["map(Authentication::getName)"]
    C --> D["ReactiveSecurityContextHolder.getContext()"]
    D --> E["Reads context attached at subscription"]
```

Note the difference between **context propagation direction** and **data signal emission direction**. When the user subscribes, context travels toward the source; `onNext` values from the source travel downstream to operators and the subscriber.

In a complex chain, placing `contextWrite` in the wrong position can prevent an operator from seeing the data. An easy-to-control pattern is to build the pipeline containing everything that needs to read the identity, and place `contextWrite` on the outside:

```java
Mono<String> pipeline =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName)
                .flatMap(name -> Mono.just("Hello, " + name))
                .contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(alice));
```

### withSecurityContext and clearContext

If a test already has a `SecurityContext` object:

```java
SecurityContext context = new SecurityContextImpl(alice);

Mono<String> secured =
        ReactiveSecurityContextHolder.getContext()
                .map(ctx -> ctx.getAuthentication().getName())
                .contextWrite(
                    ReactiveSecurityContextHolder.withSecurityContext(
                        Mono.just(context)));
```

`ReactiveSecurityContextHolder.withSecurityContext(Mono<? extends SecurityContext>)` puts a publisher containing the context into Reactor Context. You can use `ReactiveSecurityContextHolder.clearContext()` to remove security context data from the context within a desired scope; it produces a context transformation, and does not "log out" the user from a session or delete state from `ServerSecurityContextRepository`.

## 5. Context Is Per Subscription, Not a Global Variable

A single `Mono` instance can be used by multiple subscribers, yet each subscriber has its own context:

```java
Mono<String> currentUsername =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName);

Authentication alice = new UsernamePasswordAuthenticationToken(
        "alice", "n/a", List.of(
            new SimpleGrantedAuthority("ROLE_READER")));
Authentication bob = new UsernamePasswordAuthenticationToken(
        "bob", "n/a", List.of(
            new SimpleGrantedAuthority("ROLE_READER")));

StepVerifier.create(currentUsername.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(alice)))
        .expectNext("alice")
        .verifyComplete();

StepVerifier.create(currentUsername.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(bob)))
        .expectNext("bob")
        .verifyComplete();
```

This tests **identity isolation between two subscriptions**. There is no need to modify static fields or call `SecurityContextHolder.setContext(...)`. When running parallel requests, request A's context does not automatically become request B's context.

One risk to avoid is caching identity-dependent data in an object shared across multiple users:

```java
// Risk: the first result may be cached and shared with other subscribers.
Mono<String> cachedName =
        ReactiveSecurityContextHolder.getContext()
                .map(ctx -> ctx.getAuthentication().getName())
                .cache();
```

If `cachedName` is a singleton field used by multiple requests, a later subscriber may receive **the first subscriber's name**, even though the later request's Reactor Context is correct. The issue lies in **caching identity-derived data**, not Reactor Context automatically leaking. Do not use `cache()`, `share()`, or globally scoped hot publishers for results containing user/permissions without proper cache keys and scoping.

## 6. Does Switching Schedulers Lose the Security Context?

`publishOn` and `subscribeOn` can switch the threads executing stages of a pipeline. As long as everything remains within the **same Reactor subscription** without detaching the flow, Reactor Context propagates with the subscriber:

```java
Mono<String> result =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName)
                .publishOn(Schedulers.parallel())
                .map(name -> name.toUpperCase(Locale.ROOT))
                .contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(alice));

StepVerifier.create(result)
        .expectNext("ALICE")
        .verifyComplete();
```

Therefore, the claim that "switching threads definitely loses Reactor SecurityContext" is **incorrect**. A Reactor pipeline retains context across scheduler operators via its context propagation mechanism.

However, the following transitions can detach from the subscription or change the context storage mechanism:

| Practice | What to Watch Out For |
|---|---|
| `publishOn`/`subscribeOn` within the same `Mono`/`Flux` | Reactor Context remains accessible via `ReactiveSecurityContextHolder` |
| Calling `subscribe()` manually inside a service | Creates an independent subscription that does not inherit the request's context by default |
| Calling `block()` mid-reactive request | Blocks the thread and may create a subscription lacking the expected context |
| Using `CompletableFuture.supplyAsync(...)` or spawning threads manually | Does not automatically transfer Reactor Context to arbitrary tasks |
| Reading `SecurityContextHolder` in a callback on another scheduler | ThreadLocal data is not a reliable identity source for a Reactive pipeline |
| Using hot/shared/cached publishers | Identity-dependent results may be shared across subscribers |

Additional context propagation mechanisms such as Micrometer/Reactor hooks can help with certain ThreadLocal bridging cases, depending on configuration and version. **The foundational solution for WebFlux code is to use Reactor Context and ReactiveSecurityContextHolder within the same publisher chain**.

## 7. WebFlux Security Configuration and Sample Controller

Consider an API returning the current identity, allowing only users with authority `ROLE_READER`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class IdentitySecurityConfig {

    @Bean
    SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                    .pathMatchers("/api/me").hasRole("READER")
                    .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

`hasRole("READER")` under standard role prefix configuration checks authority `ROLE_READER`. If the policy uses a JWT scope, replace it with `hasAuthority("SCOPE_profile.read")` and test the claim-to-authority converter properly.

Controller reading context with the Reactor API:

```java
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class IdentityController {

    record IdentityView(String name, List<String> authorities) {}

    @GetMapping("/api/me")
    Mono<IdentityView> me() {
        return ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(authentication -> new IdentityView(
                    authentication.getName(),
                    authentication.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .toList()));
    }
}
```

The example assumes Java 17+, Spring WebFlux, and Spring Security. The controller returns `Mono<IdentityView>` without calling `subscribe()` or `block()`. When WebFlux subscribes during a protected request, `getContext()` reads the `Authentication` supplied by the framework.

**Authorization in the filter chain and reading the name in the controller are two separate checks.** An API can be blocked with HTTP `401` or `403` before the controller runs. Tests must include both authorized and denied cases; testing the controller in isolation without SecurityWebFilterChain cannot prove the endpoint is protected.

## 8. WebTestClient Checking Context in Allowed and Denied Requests

A WebFlux slice test example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

@WebFluxTest(controllers = IdentityController.class)
@Import(IdentitySecurityConfig.class)
class IdentityWebFluxTest {

    @Autowired WebTestClient client;

    @Test
    void anonymousRequestIsRejected() {
        client.get().uri("/api/me")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedUserWithoutRoleIsForbidden() {
        client.mutateWith(mockUser("bob").roles("GUEST"))
                .get().uri("/api/me")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void readerReceivesOwnIdentity() {
        client.mutateWith(mockUser("alice").roles("READER"))
                .get().uri("/api/me")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.name").isEqualTo("alice")
                .jsonPath("$.authorities[0]")
                    .isEqualTo("ROLE_READER");
    }
}
```

In this fixture, `httpBasic()` and the `hasRole("READER")` policy cause anonymous requests to typically receive 401, authenticated users lacking the role to receive 403, and authorized users to receive 200. If the application uses form login, a custom entry point, or a custom access-denied handler, expected statuses may differ: test according to **the real application's security contract**.

`mockUser("alice").roles("READER")` creates a mocked `Authentication` to pass through Spring Security Test. When `WebTestClient` is properly wired with the application context and security web filters, the request's context is prepared for the controller to read via `ReactiveSecurityContextHolder`.

If manually building the client from the context, you can configure it explicitly:

```java
WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
```

`springSecurity()` is the corresponding Spring Security Test configurer for Reactive `WebTestClient`. Do not use a `WebTestClient` pointing directly at the controller while bypassing security filters and conclude the API is protected.

### Testing SecurityContext Instead of Only HTTP Status

The success case above does not only assert 200: the body `name=alice` is proof that the controller actually read the request's Authentication. The missing-role case must be blocked even though an Authentication exists. Thus, we distinguish:

- **Authentication**: the test client supplied principal `alice` for the request.
- **Authorization**: the policy allows `ROLE_READER` and denies `ROLE_GUEST`.
- **Context propagation**: the controller reads identity `alice` inside the reactive handler.

Assert roles/authorities or principal data when the goal is to verify context. A 200 response from a controller returning a constant `"OK"` does not prove Reactor Context propagated properly.

## 9. StepVerifier: Testing Services Outside the HTTP Filter Chain

When testing a reactive service directly, there is no HTTP exchange or WebFilter automatically supplying SecurityContext. Attach a controlled Authentication to the subscription:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CurrentIdentityServiceTest {

    private final CurrentIdentityService service =
            new CurrentIdentityService();

    @Test
    void currentUsernameReadsReactorContext() {
        Authentication alice =
                new UsernamePasswordAuthenticationToken(
                    "alice",
                    "n/a",
                    List.of(new SimpleGrantedAuthority("ROLE_READER")));

        Mono<String> result = service.currentUsername()
                .contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(
                        alice));

        StepVerifier.create(result)
                .expectNext("alice")
                .verifyComplete();
    }

    @Test
    void missingContextIsReported() {
        StepVerifier.create(service.currentUsername())
                .expectError(IllegalStateException.class)
                .verify();
    }
}
```

The service example in section 3 actively emits an error when there is no context. If your application's method convention returns `Mono.empty()` when there is no user, use `verifyComplete()` without `expectNext` for the empty case. The key is **declared expectations**; do not make tests pass by filling in a default permission for every request.

In addition to `contextWrite`, `StepVerifierOptions.withInitialContext(...)` allows creating an initial Reactor Context to test operators that depend on context:

```java
var options = StepVerifierOptions.create()
        .withInitialContext(
            ReactiveSecurityContextHolder.withAuthentication(alice));

StepVerifier.create(service.currentUsername(), options)
        .expectNext("alice")
        .verifyComplete();
```

Both approaches are suitable. For testing a single pipeline, `contextWrite` is often easier to read; for multiple assertions with the same context, `withInitialContext` clearly expresses the subscriber's starting state. The examples require adding the `reactor-test` dependency if the project does not already include it via a test starter.

## 10. Testing That Context Remains Active Across Scheduler Switches

When suspecting identity disappears due to `publishOn`, write a targeted test:

```java
@Test
void authenticationSurvivesReactorSchedulerHop() {
    Authentication alice = new UsernamePasswordAuthenticationToken(
            "alice", "n/a", List.of(
                new SimpleGrantedAuthority("ROLE_READER")));

    Mono<String> identity = ReactiveSecurityContextHolder
            .getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .publishOn(Schedulers.parallel())
            .flatMap(name -> Mono.just(name + " via scheduler"))
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(alice));

    StepVerifier.create(identity)
            .expectNext("alice via scheduler")
            .verifyComplete();
}
```

This result is expected because the same reactive subscription still holds Reactor Context. If the application calls `CompletableFuture` or its own `subscribe()` inside a service, inspect **the subscription detachment point** rather than blaming `publishOn`.

### Combining Application Context Data with Identity

Reactor Context can also carry a request ID for logging/tracing:

```java
Mono<String> auditSummary =
        Mono.deferContextual(view -> {
            String requestId = view.getOrDefault(
                    "requestId", "missing-request-id");
            return ReactiveSecurityContextHolder.getContext()
                    .map(SecurityContext::getAuthentication)
                    .map(auth -> requestId + ":" + auth.getName());
        })
        .contextWrite(ctx -> ctx.put("requestId", "req-42"))
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(alice));

StepVerifier.create(auditSummary)
        .expectNext("req-42:alice")
        .verifyComplete();
```

`Mono.deferContextual` reads application metadata; `ReactiveSecurityContextHolder.getContext()` reads SecurityContext via the Spring Security API. Do not rely on looking up an internal Spring Security key in `ContextView`.

## 11. Mocked JWT/OAuth2/OIDC in Reactive Tests

**SPRING_SECURITY_TESTING** learners may need multiple principal types depending on the authentication type:

| Scenario | Reactive Spring Security Test Tool | Mocked Data Type |
|---|---|---|
| Simple user | `mockUser()` | Username + authorities/roles |
| Resource Server using JWT | `mockJwt()` | `JwtAuthenticationToken` with test-configured JWT/authorities |
| Resource Server opaque token | `mockOpaqueToken()` | Principal/authorities from a mocked opaque token |
| OAuth2 login | `mockOAuth2Login()` | OAuth2 authenticated principal |
| OIDC login | `mockOidcLogin()` | OIDC principal and mocked ID token claims |

Example policy requiring authority `SCOPE_profile.read`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.subject("alice")
                .claim("scope", "profile.read"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read")))
    .get().uri("/api/profile")
    .exchange()
    .expectStatus().isOk();
```

The example above assumes the application's route and authorization rules allow that authority. `mockJwt()` typically **supplies a mocked authentication** and skips real JWT parsing/signature/JWKS/issuer validation. Thus, this test is suitable when verifying **authorization once an identity is present**, not for proving that a production Bearer token will be accepted by the decoder.

With OIDC login:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

client.mutateWith(mockOidcLogin()
        .idToken(token -> token.subject("alice")
                .claim("email", "alice@example.test")))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk();
```

`mockOidcLogin()` does not perform authorization redirects, token exchange, or ID token verification. If the goal is **real OAuth2/OIDC Login**, an integration test with a mock IdP through the filter chain and callback is required; whereas if this lesson's goal is **Reactor Context containing OIDC Authentication**, the helper above is appropriate.

### @WithMockUser in Reactive Tests

`@WithMockUser` can integrate with the Spring Security Test context through appropriate test execution listeners, including the mechanism for Reactor Context in supported test types. However, do not assume placing the annotation on **every direct-service StepVerifier** will automatically attach authentication to the subscription.

For WebFlux HTTP tests, `client.mutateWith(mockUser(...))` makes each request's identity scope explicit. For standalone `Mono`/`Flux` tests, attach `ReactiveSecurityContextHolder.withAuthentication(...)` or initial context as in section 9. Use `@WithMockUser` when the project's test infrastructure properly handles Reactor context and has readback tests proving it.

## 12. ServerSecurityContextRepository Is Not Reactor Context

These two components are related but have different scopes:

| Component | Responsibility | Scope |
|---|---|---|
| `ServerSecurityContextRepository` | Loads/saves security context bound to an exchange, e.g., via web session | Across requests/responses per the application's persistence mechanism |
| `Reactor Context` | Propagates metadata within the subscribed publisher chain | One subscription and compatible operators |
| `ReactiveSecurityContextHolder` | API to read/write the security context portion of Reactor Context | One segment of a reactive chain |
| `SecurityContextHolder` | Imperative API, typically using ThreadLocal | One thread/imperative strategy |

When an application uses WebSession, the security context can be loaded by the repository on a subsequent request. When the request is processed, web filters put the appropriate context into Reactor Context for handlers/services to read. **Calling `ReactiveSecurityContextHolder.clearContext()` in a pipeline does not automatically delete the saved session**. To log out, use the proper logout mechanism/repository and handler to clear authentication state across requests.

Conversely, a `contextWrite(withAuthentication(alice))` test can succeed even without any `ServerSecurityContextRepository` storing alice. That test verifies propagation **within the subscription**, not that login persists into a new HTTP request.

## 13. Real-World Bugs Often Misdiagnosed

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `ReactiveSecurityContextHolder.getContext()` returns `Mono.empty()` | No context at subscription, filter chain did not run, direct-service test missing context | Test with `contextWrite`, check whether WebTestClient has Spring Security applied |
| `SecurityContextHolder.getContext().getAuthentication()` is null | Reading ThreadLocal in a reactive handler or on another scheduler | Switch to `ReactiveSecurityContextHolder.getContext()` |
| HTTP test returns 200 but controller cannot read user | Test route returns constant, filter missing, or principal not propagated | Return username/authorities from SecurityContext and assert content |
| Anonymous request still has Authentication | Anonymous authentication filter may supply a token | Rely on authorization policy, not just the token's `isAuthenticated()` |
| User A appears in User B's response | Cache/hot publisher sharing identity data, singleton storing user | Remove user-specific caching or partition cache keys properly |
| Identity present in initial service but lost in custom callback | `subscribe()` or independent async flow creates a new subscription | Keep the chain with `flatMap`/`then` and return the publisher |
| Test fails after adding `publishOn` | Another part may use ThreadLocal or detach subscription | Write a control StepVerifier test with only `publishOn` |
| Test with `mockJwt()` passes yet real Bearer token gets 401 | Mock bypasses token validation/JWKS | Test real decoder and HTTP Bearer header separately |
| `@PreAuthorize` does not deny on direct call | Method security not enabled, self-invocation in same bean, or test bypasses proxy | Enable reactive method security, test call through Spring bean |
| Login succeeds yet next request is anonymous | Missing session/security context repository/cookie | Integration test two HTTP requests sharing the same session |

In a WebFlux environment, logging thread names is not enough to identify which user a request belongs to. When diagnosing, use a correlation ID and controlled context propagation; do not log credentials, full JWTs, or sensitive details from `Authentication`.

## 14. Reactive Method Security Also Uses Reactor Context

HTTP authorization checks paths/methods; **method security** protects business calls. With Spring Security Reactive, you can enable:

```java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
```

Example service:

```java
@Service
class ReactiveReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    Mono<String> fetchReport(String id) {
        return Mono.just("report:" + id);
    }
}
```

The call must pass through a **Spring proxy** with method security, and the reactive return type must match the Spring Security version's protection mechanism. Calling `new ReactiveReportService()` or self-invoking a method on the same bean can bypass the proxy, producing misleading test results.

For services returning `Mono`/`Flux`, protected methods may need an identity in Reactor Context at subscribe time. In unit tests using the real bean via Spring ApplicationContext, attach `contextWrite(withAuthentication(...))` on the returned publisher to test permissions:

```java
Mono<String> allowed = reportService.fetchReport("42")
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                readerAuthentication));

StepVerifier.create(allowed)
        .expectNext("report:42")
        .verifyComplete();
```

With `readerAuthentication` containing `SCOPE_reports.read`, the allowed case succeeds; with a different authentication, expect an access denied error from method security. Do not test only `return Mono.just(...)` of the service because that body itself contains no permission check.

## 15. Procedure for Investigating a Reactive Identity Issue

When receiving a report that "WebFlux lost SecurityContext", do not start by copying ThreadLocal into a static field. Apply step by step:

1. **Verify application type:** confirm it uses WebFlux `SecurityWebFilterChain`, not confused with Servlet `SecurityFilterChain`/`HttpSecurity`.
2. **Verify authentication point:** which chain does the request traverse, is there an auth manager/filter recognizing the user/token, and what does the entry point return?
3. **Verify authorization:** do paths, HTTP methods, and roles/authorities match policy; are anonymous/underprivileged requests denied?
4. **Separate HTTP and direct Mono tests:** `WebTestClient` to test the chain; `StepVerifier` + `contextWrite` to test the service.
5. **Verify meaningful values:** return controlled user ID/name/authorities from `ReactiveSecurityContextHolder`; avoid asserting only status.
6. **Check subscription detachment points:** look for `subscribe()`, `block()`, `toFuture()` running on separate executors, or hot publishers/caches.
7. **Check session if needed:** send a second request with the same cookie/WebSession; context in a single pipeline does not prove session persistence.
8. **Contrast mock tokens with real tokens:** mock JWT/OIDC to check authorization; test JWKS/issuer/token validation separately if real authentication is required.

A comprehensive test should verify against a matrix:

| Input Identity | HTTP Authorization | What Controller/Service Sees | Expected Fixture Result |
|---|---|---|---|
| Unauthenticated | `hasRole("READER")` | Protected handler must not run | `401` when using Basic entry point |
| User `bob` with `ROLE_GUEST` | Insufficient permissions | Does not return `/api/me` data | `403` |
| User `alice` with `ROLE_READER` | Allowed | `getContext()` gives name=alice | `200` + body containing alice |
| Direct service without context | No HTTP filter | Publisher security context empty | `Mono.empty()` or service-defined error |
| Direct service with `withAuthentication(alice)` | No HTTP filter | Publisher sees alice | Emits alice |
| Two subscribers with different principals | Same source Mono, separate contexts | Each subscriber sees its own user | No mixing of names/permissions |

The 401/403 statuses are only expectations for the fixture using `httpBasic()` in this lesson; a system with form/OIDC login or a custom error handler may use 302/different JSON errors. The difference in **root cause** is what the test needs to prove.

## 16. Self-Check Practice Exercise

Suppose a WebFlux application manages user profiles with endpoints `GET /api/me` and `GET /api/reports/42`. The first endpoint requires authentication; the second requires authority `SCOPE_reports.read`. There is also a reactive service writing an audit record along with the current user.

Perform:

1. Create `SecurityWebFilterChain` and `IdentityController` returning name and authorities from `ReactiveSecurityContextHolder.getContext()`. Do not call `SecurityContextHolder.getContext()` in the reactive handler.
2. Write `WebTestClient` tests where anonymous is denied, a user missing the scope is denied, and a user with the scope reads the data.
3. Use `mockJwt()` to supply subject and report-reading authority; prove the controller/service sees the correct subject. Explicitly note why this test does not check JWT signature/issuer.
4. Write `StepVerifier` tests for the direct service: missing-context case, `withAuthentication(alice)` case, and `withAuthentication(bob)` case on the same publisher source.
5. Insert `publishOn(Schedulers.parallel())` into the pipeline; prove identity remains accurate when staying in the same subscription.
6. Create a broken example using `subscribe()` inside the service; explain how it detaches the subscription and refactor to `flatMap`/`then` so all work stays inside the returned publisher.
7. Analyze why using `cache()` on a `Mono<String>` fetching the username and storing it as a singleton can cause User A's result to be shared with User B.
8. Enable reactive method security for `getReport()`; test both `SCOPE_reports.read` allowed and missing-scope denied through the Spring proxy.
9. If WebSession login is used, send two requests in the same session to verify how repository identity persistence differs from `contextWrite` on a single subscription.

**Completion criteria:** Tests prove three independent things: **HTTP security protects the endpoint**, **Reactor Context carries the right identity to the handler/service at subscribe time**, and **each subscriber/request has isolated identity**. A test with `@WithMockUser` or `mockJwt()` returning 200 only proves the outcome for a mocked principal; to verify real JWT/OIDC mechanisms, add token validation and login/token exchange tests at the corresponding layer.
