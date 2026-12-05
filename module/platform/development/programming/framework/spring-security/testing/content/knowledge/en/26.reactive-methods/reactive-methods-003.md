# ReactorContextTestExecutionListener and Security Context for Methods

## 1. The Problem: HTTP Is Authenticated, Yet the Method Test Still Does Not See the User

A Spring WebFlux application has a service that reads audit documents. The method is protected with `@PreAuthorize` and returns `Mono<String>`. In production, requests go through `SecurityWebFilterChain`, Authentication is placed into Reactor's security context, and the service can evaluate access permissions.

When switching to **direct service testing**, many developers write:

```java
@Test
@WithMockUser(username = "alice", roles = "AUDITOR")
void readAudit() {
    StepVerifier.create(auditService.readSummary())
        .expectNext("audit summary")
        .verifyComplete();
}
```

However, the test can be denied or fail to see Authentication if the test infrastructure **does not transfer the annotation's security context into the Reactor Context**. That is the responsibility of `ReactorContextTestExecutionListener` in `spring-security-test`. A `SecurityContext` placed in `ThreadLocal` does not automatically equate to the context that Reactive operators can read.

This lesson belongs to the **Reactive Methods** chapter of the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection for Servlet/Reactive stacks using `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, and simulated JWT/OAuth2/OIDC principals. Its direct scope is **Spring WebFlux/Reactor method security**, specifically the coordination between Spring Test, listeners, `@EnableReactiveMethodSecurity`, and `StepVerifier`.

After this lesson, learners will be able to:

1. Explain the differences between `SecurityContextHolder`, `TestSecurityContextHolder`, and `ReactiveSecurityContextHolder`.
2. Describe the roles of `WithSecurityContextTestExecutionListener` and `ReactorContextTestExecutionListener` in a test using `@WithMockUser`.
3. Configure `@EnableReactiveMethodSecurity`, Spring TestContext, and listeners for tests invoking Reactive services directly.
4. Test sufficient authority, missing authority, anonymous, and `roles`/`authorities` differences using `StepVerifier`.
5. Supply Authentication to a specific publisher via `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))`.
6. Distinguish Reactive method security errors from HTTP 401/403 statuses and spot tests that accidentally bypass proxies or context.

## 2. Three Places Related to SecurityContext

Do not treat every API containing "SecurityContext" as the same storage mechanism.

| Component | Usage Context | Meaning in Tests |
| --- | --- | --- |
| `SecurityContextHolder` | Primarily accesses context along Servlet/traditional execution threads | Usually backed by `ThreadLocal`; not a reliable source across a reactive pipeline |
| `TestSecurityContextHolder` | `spring-security-test`, integrated with `@WithMockUser`/`@WithSecurityContext` | Holds the Authentication created by test fixtures for supporting test components to consume |
| `ReactiveSecurityContextHolder` | Reactor publishers on WebFlux | Reads SecurityContext from the subscription's **Reactor Context** |

Reactive example:

```java
Mono<String> name =
    ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
```

`ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`, not an immediate `SecurityContext`. That publisher must be **subscribed** in a context containing Authentication. If the Reactor Context has no SecurityContext, the publisher may complete empty; a method annotated with `@PreAuthorize` may also fail due to lacking proper authentication.

### 2.1. Why Is ThreadLocal Not Enough for Reactive?

Reactor can switch threads when encountering `publishOn`, `subscribeOn`, or other async sources. `ThreadLocal` is bound to a single thread, whereas **Reactor Context** is attached to the subscriber and propagated along compatible operator chains.

```mermaid
flowchart TD
    A["JUnit + @WithMockUser"] --> B["WithSecurityContextTestExecutionListener"]
    B --> C["TestSecurityContextHolder holds Authentication"]
    C --> D["ReactorContextTestExecutionListener"]
    D --> E["Test's Reactor Context"]
    E --> F["ReactiveSecurityContextHolder"]
    F --> G["@PreAuthorize / @PostAuthorize on service proxy"]
    G --> H{"Has sufficient permission?"}
    H -- "Yes" --> I["Mono/Flux emits data"]
    H -- "No" --> J["Publisher signals AccessDenied error"]
```

The diagram illustrates responsibility relationships rather than every exact internal callback across all framework versions. What matters: `@WithMockUser` creates a sample Authentication, and the appropriate listener puts Authentication into a context readable by **Reactive publisher** security.

## 3. What Does ReactorContextTestExecutionListener Do?

`ReactorContextTestExecutionListener` resides in the package:

```java
org.springframework.security.test.context.support
    .ReactorContextTestExecutionListener
```

It is a Spring `TestExecutionListener`, not a `WebFilter`, `ReactiveAuthenticationManager`, or JWT verifier. According to the Spring Security Test API, it sets up the Reactor Context with Authentication taken from `TestSecurityContextHolder` and cleans up the Reactor context when the test finishes. This listener works in tandem with `WithSecurityContextTestExecutionListener`.

| Listener | Input | Contribution |
| --- | --- | --- |
| `WithSecurityContextTestExecutionListener` | `@WithMockUser`, `@WithUserDetails`, or annotations using `@WithSecurityContext` | Creates and sets the test `SecurityContext` |
| `ReactorContextTestExecutionListener` | Authentication in the test security context | Prepares Authentication access for Reactive publishers |

Without the first listener, annotations may not create Authentication. Without the Reactor listener, a test invoking a Reactive service directly may not see Authentication in `ReactiveSecurityContextHolder` even though the test thread holds the principal.

**What the listener does NOT do:** call login endpoints, check passwords, call OAuth2 token endpoints, verify JWT/ID Tokens, create a `SecurityWebFilterChain`, or grant authorities by querying a database. All permissions in `@WithMockUser` are fixtures specified by the test.

### 3.1. Explicitly Declaring the Listeners

In a Spring TestContext with `spring-security-test` support, the two listeners can be registered via:

```java
import org.springframework.security.test.context.support
    .WithSecurityContextTestExecutionListener;
import org.springframework.security.test.context.support
    .ReactorContextTestExecutionListener;
import org.springframework.test.context.TestExecutionListeners;

@TestExecutionListeners(
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    },
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class ExampleReactiveMethodTest {
    // Tests will live inside Spring TestContext.
}
```

`MERGE_WITH_DEFAULTS` preserves other essential Spring Test listeners instead of replacing the entire default listener set. In configurations where Spring Security listeners are already registered automatically, there is no need to add them again; inspect the effective listener list when debugging.

Spring Security Test also provides the `@SecurityTestExecutionListeners` meta-annotation, which activates security listeners in contexts using that configuration style. When tests also need ApplicationContext, dependency injection, and default Spring Boot/Spring Test listeners, use the matching TestContext setup and avoid accidentally excluding other listeners.

## 4. Minimal Dependencies for Reactive Method Security Tests

Examples in this lesson use Spring Security 6.x and Reactor 3.x on Spring Boot 3.x. With Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}
```

`reactor-test` provides `StepVerifier`; `spring-security-test` provides `@WithMockUser` and listeners; Spring Test/JUnit creates the ApplicationContext. Depending on Spring Boot 4.x, test starters may be split by WebFlux module, but the principles of using `spring-security-test`, `reactor-test`, and Reactive security APIs remain equivalent. Keep versions aligned with the Spring Boot BOM.

**Starting a web server is not required** if the goal is only method security on a service bean. For pure service tests, having the Spring container create proxies and listeners attach the context is enough; MockMvc and WebTestClient are only needed when testing HTTP.

## 5. Building a Service with @PreAuthorize and ReactiveSecurityContextHolder

Suppose audit read permission is modeled by the `SCOPE_audit.read` authority; viewing the administrative summary is modeled by the `AUDITOR` role. Service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context
    .ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public class AuditService {

    @PreAuthorize("hasAuthority('SCOPE_audit.read')")
    public Mono<String> readAudit(String documentId) {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> "audit:" + documentId + ":"
                + context.getAuthentication().getName());
    }

    @PreAuthorize("hasRole('AUDITOR')")
    public Mono<String> readSummary() {
        return Mono.just("audit summary");
    }
}
```

With `hasAuthority("SCOPE_audit.read")`, Spring Security matches the authority string exactly. `hasRole("AUDITOR")` typically checks `ROLE_AUDITOR`. Claims or scopes inside a token **do not automatically become** a GrantedAuthority unless the application's converter maps them.

Create test configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation
    .method.configuration.EnableReactiveMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {

    @Bean
    AuditService auditService() {
        return new AuditService();
    }
}
```

`@EnableReactiveMethodSecurity` enables Reactive method security annotations such as `@PreAuthorize` and `@PostAuthorize` as supported by your Spring Security version. The service must be a Spring-managed bean so calls pass through the proxy/AOP interceptor. If a test manually runs `new AuditService().readAudit(...)`, annotations are not applied, so an unauthorized call may return data instead of failing.

**Difference from HTTP:** Here we call the method directly and receive a `Mono`. A denied result manifests as a publisher **error signal** (typically from the `AccessDeniedException` hierarchy), not yet HTTP 403. When requests pass through WebFlux security and exception translation, errors can be converted into the corresponding HTTP response.

## 6. Complete Test Suite with @WithMockUser and StepVerifier

The tests below use a small ApplicationContext containing `ReactiveMethodSecurityConfig`. They do not open an HTTP port and do not require real usernames/passwords.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support
    .WithSecurityContextTestExecutionListener;
import org.springframework.security.test.context.support
    .ReactorContextTestExecutionListener;
import org.springframework.test.context.TestExecutionListeners;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(classes = ReactiveMethodSecurityConfig.class)
@TestExecutionListeners(
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    },
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class AuditServiceMethodSecurityTest {

    @Autowired
    AuditService auditService;

    @Test
    @WithMockUser(username = "alice",
                  authorities = "SCOPE_audit.read")
    void matchingAuthorityCanReadAudit() {
        StepVerifier.create(auditService.readAudit("doc-101"))
            .expectNext("audit:doc-101:alice")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "bob",
                  authorities = "SCOPE_profile")
    void unrelatedAuthorityCannotReadAudit() {
        StepVerifier.create(auditService.readAudit("doc-101"))
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    @WithMockUser(username = "carol",
                  roles = "AUDITOR")
    void auditorRoleCanReadSummary() {
        StepVerifier.create(auditService.readSummary())
            .expectNext("audit summary")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "dave",
                  authorities = "AUDITOR")
    void rawAuthorityIsNotTheSameAsRole() {
        StepVerifier.create(auditService.readSummary())
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    @WithAnonymousUser
    void anonymousCannotReadRestrictedSummary() {
        StepVerifier.create(auditService.readSummary())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

Some security configurations may emit a different exception type from missing-Authentication handling instead of `AccessDeniedException` in completely anonymous cases. If the application has custom configuration, assert the error type according to the actual policy and version; the **authenticated but missing authority** cases above serve as stable controls for testing authorization.

**Why create a StepVerifier in each test?** Security checks the Reactive publisher at the appropriate point in the subscription flow. `StepVerifier.create(...)` both subscribes and verifies data or error signals. A test that merely creates a `Mono` and finishes without subscribing may never execute the intended logic.

### 6.1. What Do the Assertions Actually Verify?

| Test | Authentication Supplied by Listener | Evidence |
| --- | --- | --- |
| Alice has `SCOPE_audit.read` | Username Alice, exact authority | Method emits `audit:doc-101:alice` |
| Bob only has `SCOPE_profile` | Authenticated but lacks permission | Publisher emits access error |
| Carol has role AUDITOR | `ROLE_AUDITOR` | `hasRole("AUDITOR")` allows |
| Dave has authority AUDITOR | Only `AUDITOR`, missing `ROLE_AUDITOR` | `hasRole` denies |
| Anonymous | No authenticated user per policy | Method is denied |

A test suite needs both allowed and denied cases. Testing only authorized users may miss cases where the service is called directly bypassing the proxy; unauthorized cases will fail whenever the annotation is inactive.

## 7. Listener Ordering, Annotations, and Authentication Creation Timing

`@WithMockUser` is an annotation describing a fixture:

```java
@WithMockUser(username = "alice",
              roles = {"USER", "AUDITOR"})
```

By default, Spring Security Test sets up the SecurityContext before executing the test method, typically corresponding to `TestExecutionListener.beforeTestMethod` (before JUnit Jupiter's `@BeforeEach` callback). You can change this timing:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
    username = "alice",
    roles = "AUDITOR",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void runsWithSecurityContextSetBeforeTestExecution() {
    // SecurityContext is prepared after @BeforeEach,
    // but before the test body with this option.
}
```

Change `setupBefore` when you need a very specific interaction with `@BeforeEach` or another extension. If setup creates a `Mono` without subscribing, you must understand when context applies once the publisher actually runs. The simplest approach is to create and subscribe to the publisher **inside the test method** with `StepVerifier`, as in Section 6.

Avoid:

- Storing `Authentication` in a static field to reuse across multiple tests.
- Sharing a cached `Mono` holding a result/exception across tests with different identities.
- Using `Thread.sleep` to wait for a publisher to finish.
- Manually setting `SecurityContextHolder` and forgetting to clear it in parallel tests.

Listeners are responsible for preparing/cleaning up test context; tests should isolate fixtures per method to prevent user leakage across tests.

## 8. Testing Reactor Context Without Annotations or Listeners

`ReactorContextTestExecutionListener` is convenient when writing Spring Tests with `@WithMockUser`. However, sometimes you need to test an isolated publisher under different identities, or avoid starting an ApplicationContext. In that case, you can supply Authentication explicitly to a subscription.

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication
    .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context
    .ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorContextDirectTest {

    @Test
    void explicitAuthenticationIsVisibleToPublisher() {
        Authentication alice =
            new UsernamePasswordAuthenticationToken(
                "alice",
                "unused",
                AuthorityUtils.createAuthorityList("ROLE_AUDITOR"));

        Mono<String> currentName =
            ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName())
                .contextWrite(
                    ReactiveSecurityContextHolder
                        .withAuthentication(alice));

        StepVerifier.create(currentName)
            .expectNext("alice")
            .verifyComplete();
    }
}
```

`contextWrite(...)` at the end of the chain sets context for upstream operators in the subscription. This technique can also be used when testing method security beans:

```java
Authentication reader =
    new UsernamePasswordAuthenticationToken(
        "reader", "unused",
        AuthorityUtils.createAuthorityList("SCOPE_audit.read"));

Mono<String> result = auditService.readAudit("doc-202")
    .contextWrite(ReactiveSecurityContextHolder
        .withAuthentication(reader));

StepVerifier.create(result)
    .expectNext("audit:doc-202:reader")
    .verifyComplete();
```

If running inside a Spring test with `@WithMockUser`, explicit context can override or alter the Authentication provided by the annotation for that subscription. **Choose one clear source of identity per test** to avoid false positives.

### 8.1. Passing SecurityContext vs. Authentication

The API offers two common approaches:

```java
ReactiveSecurityContextHolder.withAuthentication(authentication);
ReactiveSecurityContextHolder.withSecurityContext(
    Mono.just(securityContext));
```

The first is convenient for fixtures needing only Authentication; the second is used when tests want to construct a full `SecurityContext`. Both produce a `Context` for use with Reactor `contextWrite`. If `authentication` lacks authorities or `isAuthenticated` is inappropriate, authorization results may differ from expectations.

## 9. Role of Proxies and Subscriptions in Method Security

Path when calling the service properly:

```mermaid
sequenceDiagram
    participant T as JUnit/StepVerifier
    participant P as Spring method-security proxy
    participant A as Reactive Authorization
    participant S as AuditService
    participant C as Reactor Context
    T->>P: auditService.readAudit("doc-101")
    P->>A: Check @PreAuthorize
    A->>C: Fetch Authentication
    C-->>A: alice + SCOPE_audit.read
    alt Has authority
        A->>S: Continue publisher processing
        S-->>T: onNext / onComplete
    else Missing authority
        A-->>T: onError AccessDenied
    end
```

A common mistake is tests instantiating the service class directly with `new`:

```java
AuditService raw = new AuditService();
Mono<String> result = raw.readSummary();
// @PreAuthorize is not enforced by a Spring proxy on a raw instance.
```

Or calling a `@PreAuthorize`-annotated method **from another method in the same instance**:

```java
public Mono<String> internalCall() {
    return readSummary(); // Self-invocation within the same bean: may bypass the proxy.
}
```

With proxy-based method security, self-invocation generally does not go through the interceptor. Design sensible method boundaries, invoke through the Spring bean/proxy, and write missing-permission cases to prove protection actually takes effect. Never treat an annotation as a security guarantee if the call path bypasses the AOP infrastructure.

### 9.1. Do Not Block Mid-Pipeline Just to Read the User

The following is an anti-pattern:

```java
String user = ReactiveSecurityContextHolder.getContext()
    .map(ctx -> ctx.getAuthentication().getName())
    .block();
```

`block()` creates a synchronous subscription and can run out of context or on an event loop where blocking is disallowed. When you need the identity, continue processing with `map`, `flatMap`, or pass the information along the reactive pipeline; do not use Servlet-style `SecurityContextHolder.getContext()` as a default workaround.

## 10. @PostAuthorize and Checking Returned Data

Beyond checking permissions **before** method execution, Reactive method security can protect the return value:

```java
import org.springframework.security.access.prepost.PostAuthorize;
import reactor.core.publisher.Mono;

public class ReportService {

    @PostAuthorize("returnObject.owner == authentication.name")
    public Mono<OwnedReport> findReport() {
        return Mono.just(new OwnedReport("alice", "draft"));
    }
}

class OwnedReport {
    private final String owner;
    private final String body;

    public OwnedReport(String owner, String body) {
        this.owner = owner;
        this.body = body;
    }
    public String getOwner() { return owner; }
    public String getBody() { return body; }
}
```

`@PostAuthorize` inspects the returned value within the protected method's context; here it only allows callers whose name matches `owner`. The pattern must be placed on a Spring bean managed by the method-security proxy. Two test cases:

```java
@Test
@WithMockUser(username = "alice")
void reportOwnerCanRead() {
    StepVerifier.create(reportService.findReport())
        .assertNext(report ->
            assertThat(report.getOwner()).isEqualTo("alice"))
        .verifyComplete();
}

@Test
@WithMockUser(username = "bob")
void anotherUserCannotRead() {
    StepVerifier.create(reportService.findReport())
        .expectError(AccessDeniedException.class)
        .verify();
}
```

This is an **extended pattern**: to run both tests, register `ReportService` as a bean in the configuration and inject it into the test class; `OwnedReport` is a sample data type. This works well for `Mono` returning a single object; security rules applied to `Flux` or other publisher types should be verified against your framework version and specific stream semantics.

Key point to remember: `@PostAuthorize` tests must subscribe to observe data/errors, not merely check that the service returns a non-`null` `Mono`.

## 11. Reactor Context Across Schedulers and Asynchronous Boundaries

One advantage of Reactor Context is that it propagates along the subscription when using proper operators:

```java
Mono<String> currentUser =
    ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName())
        .publishOn(reactor.core.scheduler.Schedulers.parallel());

StepVerifier.create(currentUser.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();
```

In the example, `alice` is the `Authentication` variable created as in Section 8. Context travels across `publishOn` because Reactor manages subscription context; switching threads should not lose identity if the pipeline is constructed properly.

Conversely, operations such as calling `subscribe()` independently inside a service method, spawning threads outside Reactor, using callback APIs that do not propagate context, or storing publishers with different lifecycles can sever the context link and cause unpredictable errors.

**How to test:** if a service switches schedulers, keep the same two test cases for authorized/unauthorized users; assert data/errors with `StepVerifier`. Do not rely on the test running on the same thread or sleeping to wait for tasks to finish. If integrating async libraries outside Reactor, explicitly define how Authentication/context is bridged across that boundary.

## 12. When Must You Use WebTestClient Instead of Just StepVerifier?

`StepVerifier` on a service bean answers: "Given Authentication in the Reactor Context, is the method call allowed and what does the publisher emit?".

`WebTestClient` answers an additional question: "Given an **HTTP request** passing through `SecurityWebFilterChain`, what status/headers/body will the client receive?".

| What Needs Verification | Tool/Setup to Use |
| --- | --- |
| `@PreAuthorize` allowing or denying on a service bean | Spring TestContext + listeners + `StepVerifier` |
| `@PostAuthorize` on Reactive return values | Service proxy + `StepVerifier` |
| Pure Reactor Context without a Spring container | `contextWrite(withAuthentication(...))` + `StepVerifier` |
| HTTP path matchers, entry points, CSRF, 401/403 status | `WebTestClient` with `springSecurity()` applied |
| Basic/form login or real bearer verification | Appropriate HTTP request through authentication filter/decoder |
| JWT/OIDC signatures, token exchange, UserInfo | Integration test with decoder/IdP or controlled mock server |

A WebFlux test can create a client with:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

And send a mock user:

```java
client.mutateWith(SecurityMockServerConfigurers
        .mockUser("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_audit.read")))
    .get().uri("/api/audit/doc-101")
    .exchange()
    .expectStatus().isOk();
```

The WebTestClient snippet is an **HTTP integration pattern**: to run it, the application must have a controller routing `/api/audit/{id}`, WebFlux infrastructure, a security chain, and the corresponding service bean. `mockUser()` attaches Authentication to the simulated request; it does not require or prove that username/password were verified through an Identity Provider.

In direct service tests, listeners must create the context; in HTTP tests, Spring Security WebFilters and mock-server configurers carry the context for the request. Both approaches complement each other and cannot substitute for one another in all situations.

### 12.1. Why Doesn't a Method Test Automatically Return HTTP 403?

When `@PreAuthorize` denies in a direct test, the subscriber receives an error signal. There is no `ServerWebExchange` or `ServerAccessDeniedHandler` to translate the exception into a response.

In HTTP tests, the same denied permission can produce 403, while anonymous requests may receive 401 or redirect to a login page depending on `ServerAuthenticationEntryPoint`. Assert HTTP statuses according to your configuration, while using method tests to isolate business authorization.

## 13. JWT, OAuth2, OIDC Users, and Custom Principals

`@WithMockUser` creates a simulated username/password-style Authentication with Spring Security's `User` as the default principal. This is suitable when expressions only inspect username, roles, or authorities.

When a method actually needs:

- `JwtAuthenticationToken`, a `tenant` or `scope` claim;
- `OAuth2AuthenticationToken` or `OAuth2User` with custom attributes;
- `OidcUser` and ID Token/UserInfo;
- a project-specific domain principal object;

then `@WithMockUser` alone may **not simulate the right Authentication type**. With WebTestClient, Spring Security Test provides `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()`. With **direct service** tests, you can supply a concrete Authentication via `contextWrite(withAuthentication(...))` or create a fixture annotation with `@WithSecurityContext`.

Example method checking a token authority:

```java
@PreAuthorize("hasAuthority('SCOPE_audit.read')")
public Mono<String> readAudit(String id) { /* ... */ }
```

`@WithMockUser(authorities="SCOPE_audit.read")` is sufficient to test the authority-based authorization decision, but it **does not test the converter mapping the JWT `scope` claim to `SCOPE_*`**. To verify the converter, write a dedicated converter test or a resource-server integration test using JWT/decoder per your design.

For `@WithUserDetails`, remember that it relies on Spring Security Test finding a `UserDetailsService` per the annotation's contract; it does not automatically convert a `ReactiveUserDetailsService` into that service. If the project only has a Reactive user service, `@WithMockUser` or a custom security context fixture is usually simpler for method tests.

## 14. Recommended Test Matrix for Reactive Method Security

| Case | Fixture | Result to Prove |
| --- | --- | --- |
| Sufficient authority | `@WithMockUser(authorities="SCOPE_audit.read")` | `@PreAuthorize` allows, data and username are correct |
| Missing authority | User with `SCOPE_profile` | Publisher emits `AccessDeniedException` |
| Matching role | `roles="AUDITOR"` | `hasRole("AUDITOR")` allows |
| Same-word authority missing prefix | `authorities="AUDITOR"` | `hasRole("AUDITOR")` denies |
| Anonymous | `@WithAnonymousUser` | Denied per actual policy and exception |
| Missing Reactive listener | TestContext without bridge to Reactor | Detects context issue instead of concluding service is wrong |
| Explicit context | `contextWrite(withAuthentication(alice))` | Publisher reads Alice properly |
| Scheduler switch | `publishOn` or `subscribeOn` | Context follows publisher, thread-independent |
| `@PostAuthorize` matching owner | Owner matches authentication name | Publisher emits data |
| `@PostAuthorize` different owner | Owner differs from name | Publisher signals access error |
| Bypassing proxy | Calling raw instance | Negative test shows missing protection; fix setup to use bean |
| HTTP via WebTestClient | Mock user with/without permission | 200/403 per chain and entry point |

You do not necessarily need to keep tests in CI that deliberately remove listeners or call raw services. Those are **diagnostic experiments** during learning/debugging. Production test suites should focus on valid behaviors and denied cases with proper, stable setup.

## 15. Common Pitfalls and Root Causes

**1. `@WithMockUser` is present but `ReactiveSecurityContextHolder.getContext()` is empty.** Check the Spring Test extension, `WithSecurityContextTestExecutionListener`, and `ReactorContextTestExecutionListener`. If you configured `@TestExecutionListeners` manually without merging defaults, you may have dropped a critical listener. Use an explicit setup or inspect registered listeners.

**2. `@PreAuthorize` does not block an unauthorized user.** `@EnableReactiveMethodSecurity` may be missing, the service may not be a Spring bean, the call may bypass the proxy, or it may be self-invocation. Always include a missing-permission test to catch this.

**3. Test only creates a `Mono` and finishes.** Reactive publishers are usually lazy; `StepVerifier` or an actual subscriber is required. `assertThat(service.method()).isNotNull()` does not test permissions.

**4. Using ThreadLocal `SecurityContextHolder` in Reactive code.** In a simple test it might happen to contain the user, but it is unsafe when pipelines switch threads; use `ReactiveSecurityContextHolder` inside the flow.

**5. Reading Authentication too early when constructing the publisher.** Creating a publisher in one lifecycle and subscribing in another can observe an unexpected context. Check where subscription and `contextWrite` happen.

**6. Treating `roles="AUDITOR"` and `authorities="AUDITOR"` as equivalent.** `roles` usually adds `ROLE_`, whereas `authorities` uses the string verbatim. Test both as controls.

**7. Expecting method tests to return HTTP 401/403 automatically.** Without an HTTP exchange, the publisher signals an error; status codes only arise when going through WebFlux security/exception handling.

**8. Concluding `@WithMockUser` tested real authentication.** Fixtures bypass passwords, token signatures, issuers, and login steps. If you need to verify credentials, use appropriate HTTP integration tests.

**9. Putting `@WithUserDetails` when only `ReactiveUserDetailsService` exists.** The test fixture needs a bean satisfying the annotation's contract; use mock user/custom context if there is no synchronous `UserDetailsService`.

**10. Order-dependent tests due to leftover context.** Avoid static caches, manually writing `SecurityContextHolder`, or reusing hot publishers. Rely on listener lifecycles and per-method fixtures.

**11. Using `block()` inside a Reactive service to get identity.** This can fail on event loops or detach subscriptions; replace with Reactive operators and propagate context properly.

**12. Calling private/final methods or self-invoking within the same bean.** Proxy/AOP has interception limitations. Place protected methods on public boundaries compatible with your application's proxy mechanism and test via the injected bean.

## 16. Practice Exercises

### Exercise 1 — Create a Standard Test Context

Create an `AuditService` with `@PreAuthorize("hasAuthority('SCOPE_audit.read')")`, configure `@EnableReactiveMethodSecurity`, and write a `@SpringJUnitConfig` test with both listeners. Use `@WithMockUser`/`StepVerifier` to prove Alice can read and Bob without the authority is denied.

### Exercise 2 — Distinguish Roles and Authorities

Create a method with `@PreAuthorize("hasRole('AUDITOR')")`. Write one test with `roles="AUDITOR"` and another with `authorities="AUDITOR"`. Explain why the outcomes differ under the default role prefix.

### Exercise 3 — Supply Reactor Context Manually

Without using `@WithMockUser`, create a `UsernamePasswordAuthenticationToken` and call the service inside a publisher with `contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))`. Assert the emitted data contains the expected username.

### Exercise 4 — Protect Reactive Return Values

Create a service with `@PostAuthorize` checking the data owner. Test an authorized caller and a caller with a different name; use `StepVerifier` to observe either the data or the error signal.

### Exercise 5 — HTTP Testing with WebTestClient

Create a controller calling `AuditService`, add a Spring Security WebFilterChain to the application context, and use `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`. Verify anonymous requests require authentication, unauthorized users get 403, and authorized users are permitted per the configured policy.

### Exercise 6 — Diagnose Context Failures

On a temporary test branch, try calling a raw service instead of the Spring bean, or deliberately omit `ReactorContextTestExecutionListener` in an isolated setup. Compare results against the standard suite, then restore the configuration; do not keep unprotected experiments as production tests.

**Completion criteria:** Learners can pinpoint the Authentication source of a Reactive publisher, explain each listener's role, demonstrate `@PreAuthorize`/`@PostAuthorize` working on a real bean, and thoroughly verify both allowed and denied paths using `StepVerifier`. They can also accurately distinguish error signals in method tests from HTTP responses in WebTestClient.

## 17. References

- [Spring Security — Testing Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/test/method.html): official examples of `@WithMockUser`, `StepVerifier`, allowed and denied cases.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `WithSecurityContextTestExecutionListener`, and notes on `ReactorContextTestExecutionListener`.
- [Spring Security API — ReactorContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/ReactorContextTestExecutionListener.html): responsibility for setting up/cleaning up Reactor Context in Spring Test.
- [Spring Security API — SecurityTestExecutionListeners](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/annotation/SecurityTestExecutionListeners.html): meta-annotation registering both security listeners.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, and Reactive authorization.
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/integrations/concurrency.html): propagating Authentication in Reactive pipelines.
- [Spring Security — Testing WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): subscription context and `contextWrite`.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): using `StepVerifier` to test publishers.
