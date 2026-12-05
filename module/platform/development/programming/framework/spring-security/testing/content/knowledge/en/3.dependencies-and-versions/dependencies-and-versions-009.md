# Additional Dependencies for Reactor Test and WebFlux Testing

Spring WebFlux applications typically return `Mono<T>` or `Flux<T>`. When testing, we need to distinguish two tasks: **verifying Reactive data streams** and **sending HTTP requests through a WebFlux application**. `reactor-test` provides `StepVerifier`, `TestPublisher`, and `PublisherProbe` to test publishers; `WebTestClient` belongs to Spring Test for calling endpoints; `spring-security-test` adds user/JWT/CSRF mocking utilities and integration with the Security WebFilter chain.

These three tool groups cooperate but do not replace each other. Having `reactor-test` does not mean a test runs through WebFlux routers or Spring Security. Having `WebTestClient` does not automatically provide `StepVerifier` APIs either. This lesson guides you through choosing and declaring the right dependencies, then combining them to test Reactive services, HTTP endpoints, and security policies.

This content belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `reactor-test`, `spring-test`, and `spring-security-test`.
2. Declare `reactor-test` in the proper scope in Maven/Gradle and let the BOM manage its version alongside `reactor-core`.
3. Use `StepVerifier` to verify `onNext`, `onError`, `onComplete`, cancellation, and backpressure signals.
4. Use `withVirtualTime` to test time-based operators without waiting in real time.
5. Use `TestPublisher` to actively emit data/errors and `PublisherProbe` to verify publisher branches were subscribed to.
6. Use `WebTestClient` with `@WebFluxTest` or `@SpringBootTest` for HTTP testing.
7. Combine `mockUser()`, `mockJwt()`, and `springSecurity()` to test authorization in a Reactive pipeline.
8. Recognize common errors caused by missing dependencies, choosing the wrong web stack, missing security chains, or misunderstanding the Reactor Context.

## 2. Three Layers of Tools: Publisher, HTTP, and Security

| Tool | Primary Artifact / Package | Role | When to Use |
|---|---|---|---|
| **Reactor Test** | `io.projectreactor:reactor-test`; `reactor.test.*` | Verifying `Mono`/`Flux` sequences, controlling emission sources, virtual time, and checking publisher branches | Testing Reactive services/operators directly |
| **Spring Test** | `org.springframework:spring-test`; `org.springframework.test.web.reactive.server.WebTestClient` | Building the test context and sending HTTP requests through WebFlux test infrastructure or a real server | Testing endpoints, statuses, headers, and response bodies |
| **Spring Security Test** | `org.springframework.security:spring-security-test`; `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers` | Creating mocked principals/JWTs/OAuth2/CSRF and integrating Security into `WebTestClient` | Testing authentication, authorization, and request protection |
| **JUnit Jupiter** | `org.junit.jupiter:junit-jupiter` | Discovering/running test methods and assertion lifecycle | All Java tests written with JUnit 5 |
| **Mockito** | `org.mockito:mockito-core` | Mocking collaborators such as repositories/clients | Isolating service or controller logic |

`reactor-test` tests **publisher-level behavior**. `WebTestClient` tests **HTTP-level behavior**. `spring-security-test` prepares identities and configuration supporting security tests.

Relationship diagram:

```mermaid
flowchart TD
    A[JUnit Jupiter] --> B[Reactive service test]
    B --> C[reactor-test]
    C --> D[StepVerifier / TestPublisher / PublisherProbe]
    A --> E[WebFlux HTTP test]
    E --> F[spring-test: WebTestClient]
    G[spring-security-test] --> F
    F --> H[SecurityWebFilterChain]
    H --> I[WebFlux handler/controller]
    I --> J[Mono / Flux response]
```

**Choose the right tool by question:**

- "Does the publisher emit the expected values, errors, and completion signals?" → `StepVerifier`.
- "Was the `switchIfEmpty` branch actually subscribed to?" → `PublisherProbe`.
- "Do I want to manually emit data step by step to test backpressure or errors?" → `TestPublisher`.
- "Does the endpoint return `403` for a user lacking permissions?" → `WebTestClient` + Spring Security Test.
- "Does a mocked JWT have sufficient scope to pass the rule?" → `mockJwt()` + `WebTestClient`.

`StepVerifier` does not execute the HTTP filter chain. `WebTestClient` does not replace publisher testing at the service level. If the goal is to verify both layers, write separate tests at the proper boundaries.

## 3. When Do You Need to Add `reactor-test`?

`Mono`, `Flux`, and core operators belong to Reactor Core. Specialized testing utilities live in a separate artifact, `reactor-test`.

| API | Package | Function |
|---|---|---|
| `StepVerifier` | `reactor.test.StepVerifier` | Writes expectation scripts for publisher signals |
| `StepVerifierOptions` | `reactor.test.StepVerifierOptions` | Names scenarios and configures the verifier |
| `TestPublisher` | `reactor.test.publisher.TestPublisher` | Programmatically emits `onNext`, `onError`, `onComplete` |
| `PublisherProbe` | `reactor.test.publisher.PublisherProbe` | Tracks subscription, requests, and cancellation of a publisher branch |
| `VirtualTimeScheduler` | `reactor.test.scheduler.VirtualTimeScheduler` | Controls a virtual clock for scheduler-based operators |

If test sources import `reactor.test.StepVerifier` and the compiler reports the package does not exist, add `reactor-test` to the **test classpath**. The runtime dependency `spring-boot-starter-webflux` provides Reactor Core to the application, but should not be assumed to include the Reactor testing APIs.

`WebTestClient`, on the other hand, comes from `spring-test` and can be auto-configured by Spring Boot in WebFlux tests. Pure HTTP tests do not necessarily need `StepVerifier`; add `reactor-test` when tests use Reactor Test APIs.

## 4. Declaring Dependencies on Spring Boot 3.x

### 4.1. Maven

Example Spring Boot 3.x application using WebFlux and Spring Security:

```xml
<dependencies>
    <!-- Runtime: WebFlux and Reactor Core -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

    <!-- Runtime: Reactive Spring Security -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <!-- Test infrastructure, JUnit Jupiter, Spring Test, Mockito... -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Security mockUser(), mockJwt(), csrf() for WebTestClient -->
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- StepVerifier, TestPublisher, PublisherProbe -->
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If the project uses the Spring Boot parent or imports the `spring-boot-dependencies` BOM, you do not need to set an explicit version for `reactor-test`. Boot manages a Reactor version compatible with the application's dependency set.

### 4.2. Gradle Kotlin DSL

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

With Groovy DSL (`build.gradle`):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

These examples assume the Spring Boot plugin/dependency management is already applied. Place `reactor-test` in `testImplementation`, not `implementation`, since it is a testing library.

## 5. Spring Boot 4.x: Modular WebFlux Test Starters

Boot 4 splits test starters by technology. For a WebFlux application, the declaration set typically includes:

- `spring-boot-starter-webflux` for runtime.
- `spring-boot-starter-webflux-test` for WebFlux test infrastructure.
- `spring-boot-starter-security-test` for Spring Security Test.
- `spring-boot-starter-test` for common testing libraries.
- `io.projectreactor:reactor-test` when tests use `StepVerifier`, `TestPublisher`, or `PublisherProbe`.

Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-starter-webflux-test")
    testImplementation("org.springframework.boot:spring-boot-starter-security-test")
    testImplementation("io.projectreactor:reactor-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

The Boot BOM manages the versions of the starters and Reactor. Even though the WebFlux test starter may bring some test infrastructure onto the classpath, declaring `reactor-test` explicitly makes clear which Reactor APIs test sources use and ensures the dependency is intentionally managed.

### 5.1. How Do Boot 3.x and Boot 4.x Differ?

| Component | Boot 3.x | Boot 4.x |
|---|---|---|
| WebFlux runtime | `spring-boot-starter-webflux` | `spring-boot-starter-webflux` |
| WebFlux testing | `spring-boot-starter-test` with WebFlux test infrastructure | `spring-boot-starter-webflux-test` |
| Security testing | `org.springframework.security:spring-security-test` | `spring-boot-starter-security-test` |
| Reactor Test | `io.projectreactor:reactor-test` | `io.projectreactor:reactor-test` |
| Test client | `WebTestClient` from Spring Test | `WebTestClient` from Spring Test, configured by the Boot test starter |

When upgrading Boot, check the packages of `@WebFluxTest`, `@AutoConfigureWebTestClient`, and other Boot test annotations for the matching line. Reactor APIs such as `StepVerifier` still belong to `reactor-test`; they do not become Boot APIs.

## 6. Projects Not Using Spring Boot

With plain Spring Framework, declare dependencies directly and manage versions using compatible BOMs/constraints:

```kotlin
dependencies {
    implementation("org.springframework:spring-webflux")
    implementation("org.springframework.security:spring-security-web")
    implementation("org.springframework.security:spring-security-config")

    testImplementation("org.springframework:spring-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

The example above focuses only on the relevant libraries. A real application also needs Reactor Core, Spring Context, and other appropriate runtime modules. Use Spring Framework, Spring Security, and Reactor BOMs to keep `reactor-test` from drifting out of sync with `reactor-core`.

## 7. `StepVerifier`: Checking `Mono`/`Flux` Signals

A Reactive stream is a sequence of signals, not a synchronous return value. `StepVerifier` subscribes to the publisher, compares received signals against declared expectations, and triggers verification via `verify()` or shortcuts such as `verifyComplete()`.

Example service returning a list of report codes as `Flux<String>`:

```java
Flux<String> reportCodes() {
    return Flux.just("Q1", "Q2", "Q3");
}
```

Test:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReportServiceTest {

    @Test
    void emitsReportsInOrder() {
        Flux<String> result = Flux.just("Q1", "Q2", "Q3");

        StepVerifier.create(result)
                .expectNext("Q1")
                .expectNext("Q2")
                .expectNext("Q3")
                .verifyComplete();
    }
}
```

### 7.1. Checking Errors

```java
@Test
void emitsAccessError() {
    Mono<String> result =
            Mono.error(new IllegalStateException("access denied"));

    StepVerifier.create(result)
            .expectErrorMessage("access denied")
            .verify();
}
```

You can check the exception type using `expectError(IllegalStateException.class)`, or assert detailed conditions with `expectErrorSatisfies`:

```java
StepVerifier.create(result)
        .expectErrorSatisfies(error -> {
            assertThat(error)
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("access denied");
        })
        .verify();
```

### 7.2. Checking Cancellation and Backpressure

`StepVerifier` can control demand to verify a publisher does not emit more elements than the subscriber requests:

```java
@Test
void emitsOnlyWhenRequested() {
    StepVerifier.create(Flux.range(1, 3), 0)
            .expectSubscription()
            .thenRequest(1)
            .expectNext(1)
            .thenRequest(1)
            .expectNext(2)
            .thenCancel()
            .verify();
}
```

This test starts with zero demand, requests elements one by one, and finally cancels. It is useful when testing custom publishers or operators involving backpressure. There is no need to write backpressure tests for every simple service; focus on places where demand behavior is part of the API contract.

### 7.3. Setting a Timeout on `verify`

Default `verify()` methods may wait indefinitely. If a publisher never emits a terminal signal, the test can hang. You can set a per-test timeout:

```java
StepVerifier.create(result)
        .expectNext("Q1")
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

Or use `verify(Duration)` after terminal expectations. Setting a global default timeout via `StepVerifier.setDefaultTimeout(...)` also works for a suite, but that is shared state; reset it if a test modifies this setting.

## 8. Virtual Time: Testing Delays Without Waiting in Real Time

Operators such as `Mono.delay`, `Flux.interval`, `delayElements`, and `timeout` depend on schedulers and time. If tests wait for long durations in real time, the suite becomes slow. `StepVerifier.withVirtualTime` creates a virtual scheduler environment so the test can advance the clock programmatically.

```java
@Test
void emitsAfterOneDayWithoutWaitingOneDay() {
    StepVerifier.withVirtualTime(
                    () -> Mono.delay(Duration.ofDays(1)))
            .expectSubscription()
            .expectNoEvent(Duration.ofDays(1))
            .expectNext(0L)
            .verifyComplete();
}
```

**The publisher must be created inside the `Supplier`** passed to `withVirtualTime`. Do not construct `Mono.delay(...)` beforehand and return the pre-created variable from the lambda, because the virtual scheduler may not yet be active when the operator initializes.

Wrong example:

```java
Mono<Long> delayed = Mono.delay(Duration.ofHours(1));

StepVerifier.withVirtualTime(() -> delayed)
        .thenAwait(Duration.ofHours(1))
        .expectNext(0L)
        .verifyComplete();
```

Right example:

```java
StepVerifier.withVirtualTime(() -> Mono.delay(Duration.ofHours(1)))
        .thenAwait(Duration.ofHours(1))
        .expectNext(0L)
        .verifyComplete();
```

Use `expectNoEvent` when asserting no signals arrive within a time window; it counts subscription itself as an event, so `expectSubscription()` is usually placed beforehand. Use `thenAwait` when you simply want to advance the clock and wait for the publisher to emit signals.

Virtual time cannot control custom schedulers or timers instantiated outside the supplier. If code creates its own scheduler, check how the scheduler is passed into operators and supply an appropriate virtual scheduler.

## 9. `TestPublisher`: Programmatically Controlling Input Data

`TestPublisher` is a publisher built for testing, allowing a test to emit `onNext`, `onComplete`, or `onError` at the exact moment needed. It fits when testing an operator or service that must react to delayed emissions, mid-stream errors, or cancellation.

```java
@Test
void handlesValuesAndCompletion() {
    TestPublisher<String> source = TestPublisher.create();

    Flux<String> result = source.flux()
            .map(String::toUpperCase);

    StepVerifier.create(result)
            .then(() -> source.emit("a", "b"))
            .expectNext("A", "B")
            .verifyComplete();
}
```

Signals can also be controlled individually:

```java
@Test
void handlesLateError() {
    TestPublisher<String> source = TestPublisher.create();

    StepVerifier.create(source.flux())
            .then(() -> source.next("first"))
            .expectNext("first")
            .then(() -> source.error(new IllegalStateException("upstream failed")))
            .expectErrorMessage("upstream failed")
            .verify();
}
```

### 9.1. Verifying Demand and Subscribers

```java
@Test
void sourceReceivesDemand() {
    TestPublisher<String> source = TestPublisher.create();

    StepVerifier.create(source.flux(), 0)
            .then(() -> source.assertSubscribers(1))
            .thenRequest(1)
            .then(() -> source.next("one"))
            .expectNext("one")
            .thenCancel()
            .verify();

    source.assertWasCancelled();
}
```

`TestPublisher.create()` creates a Reactive Streams-compliant publisher. The `createNoncompliant(...)` API lets you simulate a publisher violating certain rules, such as over-emitting beyond demand or emitting nulls. Only use a noncompliant source when testing fault tolerance of operators or adapters; do not use it as the default source for ordinary tests.

## 10. `PublisherProbe`: Verifying Which Execution Branch Was Used

Several publishers may all emit `Mono.empty()`, so checking output alone is not enough to tell which branch ran. `PublisherProbe` tracks whether a publisher was subscribed to, requested from, or cancelled.

Example of a service falling back when a repository finds no data:

```java
@Test
void fallbackIsUsedWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
            PublisherProbe.of(Mono.just("fallback"));

    Mono<String> result = Mono.<String>empty()
            .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
            .expectNext("fallback")
            .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
}
```

When the fallback branch should not run:

```java
@Test
void fallbackIsNotUsedWhenPrimaryHasValue() {
    PublisherProbe<String> fallback =
            PublisherProbe.of(Mono.just("fallback"));

    Mono<String> result = Mono.just("primary")
            .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
            .expectNext("primary")
            .verifyComplete();

    fallback.assertWasNotSubscribed();
}
```

`PublisherProbe` is useful for verifying control flow paths. It does not replace output assertions; verify both the publisher's output and the probe's state.

## 11. Testing Reactor Context and Reactive SecurityContext

In Reactive applications, per-request data is propagated through the **Reactor Context**. Spring Security WebFlux uses this mechanism to supply `SecurityContext` to the pipeline. You should not rely on the assumption that a `ThreadLocal`-based `SecurityContextHolder` always holds the current user as in Servlet.

Authentication can be read from `ReactiveSecurityContextHolder` inside a publisher:

```java
Mono<String> currentUsername =
        ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName());
```

In a unit test, authentication can be placed into the Reactor Context:

```java
@Test
void readsAuthenticationFromReactorContext() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    "linh", "n/a", List.of(new SimpleGrantedAuthority("ROLE_USER")));

    Mono<String> currentUsername =
            ReactiveSecurityContextHolder.getContext()
                    .map(context -> context.getAuthentication().getName());

    StepVerifier.create(currentUsername.contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(authentication)))
            .expectNext("linh")
            .verifyComplete();
}
```

This is a publisher-level test for reading the Reactor Context. It does not run the WebFlux Security WebFilter chain. To verify HTTP requests are authenticated and authorized, use `WebTestClient` with `spring-security-test` as shown next.

## 12. WebFlux HTTP Testing with `WebTestClient`

`WebTestClient` belongs to Spring Test. In WebFlux applications, it can bind to an `ApplicationContext` or send requests to a real server. When using a mock environment, no HTTP port needs to be opened.

### 12.1. WebFlux Test Slice

`@WebFluxTest` loads WebFlux infrastructure and limits the scope of scanned beans. It usually fits when testing a single controller/handler. If the controller requires service collaborators, supply mock beans using the API matching your Spring version.

**Custom security configuration must be imported explicitly.** The WebFlux test slice does not automatically detect every `SecurityWebFilterChain` bean in the application. You can use `@Import(SecurityConfig.class)` or a broader test context when testing real policies.

Boot 3.x test skeleton example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(ReportController.class)
@Import(ReactiveSecurityConfig.class)
class ReportControllerTest {

    @Autowired
    WebTestClient client;

    @Test
    @WithMockUser(roles = "ANALYST")
    void analystCanReadReports() {
        client.get()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isOk();
    }
}
```

For Boot 4.x, check the `@WebFluxTest` package and the WebFlux module's test starter. Example import for Boot 4:

```java
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
```

Use only the import matching your project's version; do not mix Boot 3.x and Boot 4.x packages in the same class.

### 12.2. Manually Wiring Security Support into `WebTestClient`

When building the client manually from `ApplicationContext`, integrate security with `springSecurity()`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Ensure the context contains the `SecurityWebFilterChain` under test. If using Boot auto-configuration and injecting `WebTestClient`, check that the security config is loaded; you do not need to manually re-apply the configurer if the client is already properly configured.

## 13. Combining `WebTestClient` with Spring Security Test

Spring Security Test provides Reactive mutators in:

```java
org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers
```

Common helpers:

| Helper | Meaning |
|---|---|
| `mockUser("lan")` | Attaches a mocked user to the Reactive exchange |
| `mockJwt()` | Attaches a mocked JWT authentication |
| `mockOpaqueToken()` | Attaches a mocked opaque-token authentication |
| `mockOAuth2Login()` | Simulates OAuth2 Login |
| `mockOidcLogin()` | Simulates OIDC Login |
| `csrf()` | Adds a CSRF token to the request |
| `springSecurity()` | Integrates Spring Security into the `WebTestClient` builder |

### 13.1. Checking Roles with `mockUser`

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void regularUserCannotAccessAdminEndpoint() {
    client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/api/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
}

@Test
void adminCanAccessAdminEndpoint() {
    client.mutateWith(mockUser("minh").roles("ADMIN"))
            .get().uri("/api/admin/reports")
            .exchange()
            .expectStatus().isOk();
}
```

Assumes the endpoint requires `ROLE_ADMIN` and returns `200` on success. `mockUser()` does not perform a real login; it creates an authentication for authorization testing.

### 13.2. Checking Scopes with `mockJwt`

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void jwtWithRequiredScopeCanExport() {
    client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.export")))
            .get().uri("/api/export")
            .exchange()
            .expectStatus().isOk();
}

@Test
void jwtWithoutRequiredScopeIsDenied() {
    client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_other")))
            .get().uri("/api/export")
            .exchange()
            .expectStatus().isForbidden();
}
```

These tests verify authorization with a mocked JWT authentication. They **do not** verify token signatures, JWK, issuer, audience, expiration, or identity provider connectivity. To verify real tokens, write separate tests going through `ReactiveJwtDecoder` and validators, or integration tests with an appropriate test issuer/JWK.

### 13.3. CSRF for State-Changing Requests

When a WebFlux application enables CSRF for POST endpoints, you can attach a token with the mutator:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

client.mutateWith(mockUser("admin").roles("ADMIN"))
        .mutateWith(csrf())
        .post().uri("/api/reports")
        .exchange()
        .expectStatus().isCreated();
```

To prove CSRF protects the endpoint, write an additional case with a missing or invalid token and confirm it is rejected. Do not assume every stateless Bearer-token API enables CSRF; expectations must match actual configuration.

## 14. Choosing the Testing Level for WebFlux

| Goal | Suitable Tool | What Is Verified |
|---|---|---|
| Service `map`/`filter`/`flatMap` logic | JUnit + `StepVerifier` | Values, errors, completion, cancellation, and demand |
| Delay/retry/timeout | `StepVerifier.withVirtualTime` | Time logic without waiting in real time |
| Fallback branch or alternate publisher | `PublisherProbe` | Which publisher was subscribed to/requested |
| Scripted data source | `TestPublisher` | Delayed signals, errors, backpressure |
| HTTP endpoint, status, body | `WebTestClient` | WebFlux handler/router and HTTP behavior |
| HTTP authentication/authorization | `WebTestClient` + `spring-security-test` | `SecurityWebFilterChain`, principal, authorities, and response |
| Real token validation | Integration test with decoder/issuer | Signatures, claims, issuer, audience, expiration, and auth config |

You do not need `StepVerifier` to check the status of an HTTP endpoint; `WebTestClient` already provides `expectStatus()`, `expectHeader()`, and `expectBody()`. Conversely, do not use `WebTestClient` merely to test a plain `Flux` that does not pass through the web stack.

## 15. Common Errors and Remedies

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `reactor.test.StepVerifier` not found | Missing `reactor-test` on test classpath | Add `testImplementation`/`<scope>test</scope>` |
| `WebTestClient` does not resolve | Missing Spring Test/WebFlux test infrastructure | Check `spring-test` or WebFlux test starter |
| `mockUser()` / `mockJwt()` do not resolve | Missing Spring Security Test or wrong package import | Check `spring-security-test` and `SecurityMockServerConfigurers` |
| WebFlux slice returns `200` when lacking permissions | Security config not loaded or chain not participating | `@Import(ReactiveSecurityConfig.class)`, check `springSecurity()` |
| Test intends WebFlux but Boot starts MVC context | Both MVC and WebFlux are on the classpath; MVC takes precedence | Keep only the needed web stack or set `spring.main.web-application-type=reactive` for appropriate tests |
| `@WebFluxTest` does not find functional routes | Slice does not auto-detect all `RouterFunction`s | Import the router or use `@SpringBootTest` |
| Test hangs at `verify()` | Publisher never completes or lacks demand/signals | Use `verify(Duration)`, check subscription/request and terminal events |
| Virtual time does not advance | Publisher/operator created before virtual scheduler was installed | Create the entire timed publisher inside the `Supplier` |
| Test expects user via `SecurityContextHolder` but finds none | Reactive Security uses Reactor Context | Use `ReactiveSecurityContextHolder` or `WebTestClient` mutators |
| Mock JWT passes while real token is rejected | Mock skips decoder/validator steps | Write integration tests with a real decoder/token |
| Test context fails to start after Boot upgrade | Test starter/packages changed | Check WebFlux test starter, annotation packages, and dependency tree |

### 15.1. Checking Resolved Dependencies

Maven:

```bash
./mvnw dependency:tree -Dscope=test
```

Gradle:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency reactor-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency reactor-core --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
```

Verify that `reactor-test` and `reactor-core` are managed by the same BOM or dependency constraints. Do not arbitrarily pin `reactor-test` to a higher version than the `reactor-core` your application uses.

## 16. Practice Exercise

Suppose a WebFlux application has:

- `GET /api/reports` requiring `ROLE_ANALYST`.
- `GET /api/export` requiring `SCOPE_reports.export`.
- `ReportService.streamReports()` returning `Flux<Report>`.
- `ReportService.findReport(id)` returning `Mono<Report>` and possibly emitting `Mono.empty()`.

Proceed in order:

1. Declare `reactor-test` in test scope and verify `StepVerifier` can be imported.
2. Write a `streamReports()` test asserting element order and completion.
3. Write a test for when `findReport(id)` emits `Mono.empty()`, using `PublisherProbe` to verify fallback execution.
4. Write a retry/delay test with `withVirtualTime`, ensuring the publisher is created inside the `Supplier`.
5. Use `@WebFluxTest` and `WebTestClient` to test users with and without the required role.
6. Use `mockJwt()` to check the export scope; explicitly note that this test does not verify JWT signatures.
7. If a POST endpoint uses CSRF, test requests missing a token and carrying a valid token.
8. Verify the test slice imports `SecurityWebFilterChain` and results actually pass through the security filter.

**Completion criteria:** the learner distinguishes publisher testing from HTTP testing, declares the right dependencies, uses appropriate Reactor/WebFlux/Security APIs, and includes both permitted and denied cases.

## 17. Official References

- [Reactor Reference — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, virtual time, `TestPublisher`, `PublisherProbe`.
- [Reactor Test API — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): expectation APIs, timeouts, and `withVirtualTime`.
- [Reactor Test API — TestPublisher](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/TestPublisher.html): controlling signals and verifying demand.
- [Reactor Test API — PublisherProbe](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/PublisherProbe.html): verifying subscription, requests, and cancellation.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@WebFluxTest`, `WebTestClient`, test slices, and Security configuration.
- [Spring Boot 4.0 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html): `spring-boot-starter-webflux-test` and modular test starters.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient` and Reactive mutators.
- [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): applying `springSecurity()`.
- [Spring Security — Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()`, `@WithMockUser`, and authentication assertions.

> **Remember:** `reactor-test` verifies publishers; `WebTestClient` tests WebFlux HTTP; `spring-security-test` simulates authentication and integrates the security chain. Choosing the right test layer ensures results reflect the exact behavior you want to prove.
