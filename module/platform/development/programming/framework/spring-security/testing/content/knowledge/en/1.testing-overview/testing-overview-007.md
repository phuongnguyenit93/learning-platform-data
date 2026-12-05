# Servlet and Reactive Testing Use Different Context Models

## Learning Objectives

Spring Security protects both Servlet/Spring MVC and Reactive/WebFlux applications, but the two platforms do not store and propagate authentication information in the same way. If you write a test using Servlet habits for a Reactive flow, the test may fail to see the principal even though a user was configured; conversely, introducing Reactor Context in an MVC application can make examples confusing without adding value.

After this lesson, you will be able to:

- Explain the role of `SecurityContextHolder` and `SecurityContext` in Servlet apps.
- Explain the role of `ReactiveSecurityContextHolder` and Reactor Context in WebFlux.
- Choose the right way to mock users for `MockMvc` and `WebTestClient`.
- Test method security in both models, including when services return `Mono` or `Flux`.
- Recognize differences in lifecycle, request scope, threads, and subscriptions to avoid leaking context across tests.
- Handle `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC, and allowed or denied access scenarios.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. The Most Important Difference: Where Is SecurityContext Propagated?

After successful authentication, Spring Security creates an `Authentication` object holding the principal, authentication status, and authorities. This object is placed inside `SecurityContext`. Application code can read it to determine who the caller is and what permissions they hold.

The difference lies in how the framework delivers `SecurityContext` to the executing code:

- In **Servlet**, the default mechanism uses `SecurityContextHolder` with a `ThreadLocal`-based storage strategy. The filter chain sets the context while handling the request and clears it afterward.
- In **Reactive**, the context is attached to the **Reactor Context** of the publisher/subscriber. Code accesses it via `ReactiveSecurityContextHolder`; the context follows the reactive chain even when execution hops across threads.

| Aspect | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Context carrier | `SecurityContextHolder`, `ThreadLocal`-based by default. | Reactor Context and `ReactiveSecurityContextHolder`. |
| Reading authentication | Read directly from the holder on the synchronous thread. | Read via a publisher, e.g. `ReactiveSecurityContextHolder.getContext()`. |
| Processing unit | Request and filter/controller execution thread; may involve separate async handling. | Subscription and `Mono`/`Flux` chain. |
| HTTP testing | `MockMvc`. | `WebTestClient`. |
| Mocking a user per request | `user()`, `jwt()`, `httpBasic()`, `csrf()`. | `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, `csrf()`. |
| Method security testing | Spring bean + `@WithMockUser` or context setup. | Spring bean returning a reactive type + Reactor Context; listener can support `@WithMockUser`. |

Do not conflate the two holders. `SecurityContextHolder.getContext()` is the familiar Servlet access pattern; in Reactive code, reading the `ThreadLocal`-based holder directly is not how you retrieve the current subscription's context.

### 1.1. Two Processing Flows

~~~mermaid
flowchart TD
    subgraph S["Servlet / Spring MVC"]
      S1["HTTP request"] --> S2["Security Filter Chain"]
      S2 --> S3["SecurityContextHolder"]
      S3 --> S4["Controller / Service"]
      S4 --> S5["Response"]
      S5 --> S6["Filter clears context"]
    end
    subgraph R["Reactive / WebFlux"]
      R1["HTTP request"] --> R2["Security WebFilter Chain"]
      R2 --> R3["Reactor Context"]
      R3 --> R4["Mono / Flux handler"]
      R4 --> R5["Response publisher"]
    end
~~~

The diagram illustrates context propagation conceptually. Exact configuration still depends on your filter chain, repository, authentication type, and Spring Security version.

## 2. Servlet: SecurityContextHolder Bound to the Request Execution Thread

### 2.1. How Applications Read the Current User

In a Servlet application, a controller can accept `Authentication` directly as a parameter, or imperative code can read the holder:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

String currentUsername() {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    return authentication.getName();
}
~~~

Receiving `Authentication` via a controller parameter is usually easier to test and makes dependencies clearer. For example:

~~~java
@GetMapping("/api/me")
String me(Authentication authentication) {
    return authentication.getName();
}
~~~

Spring Security establishes the context during request processing. With the default configuration, the context is held per thread and the security filter is responsible for clearing it after the request. This prevents a previous request's identity from accidentally being reused on a subsequent request running on the same thread.

### 2.2. Mocking Users in MockMvc

With Spring MVC, `MockMvc` sends requests through the application's web processing pipeline inside the test context. There are two common ways to set an identity.

**Approach 1: Attach a user per request.**

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ServletRequestSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedUserCanReadProfile() throws Exception {
        mvc.perform(get("/api/me")
                .with(user("linh").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("linh"));
    }

    @Test
    void anonymousCannotReadProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

`user("linh").roles("USER")` creates a mock authentication for the request under test. `roles("USER")` creates the `ROLE_USER` authority. This test is useful for verifying authorization and post-authentication behavior; it does not verify `linh`'s password.

**Approach 2: Use @WithMockUser for the entire test method.**

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
@AutoConfigureMockMvc
class ServletAnnotatedSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void adminCanReadAudit() throws Exception {
        mvc.perform(get("/api/admin/audit"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void regularUserCannotReadAudit() throws Exception {
        mvc.perform(get("/api/admin/audit"))
            .andExpect(status().isForbidden());
    }
}
~~~

`@WithMockUser` sets up `SecurityContext` for the test method's execution via Spring Security's test execution listener. The context is cleared afterward. The annotation is convenient when multiple requests in one method share the same identity; the `user()` request post-processor is more flexible when one test needs to try multiple users.

### 2.3. MockMvc Must Be Integrated with Spring Security

When using `@SpringBootTest` and `@AutoConfigureMockMvc` in a standard setup, Spring Boot integrates the application context's filters into `MockMvc`.

If you build `MockMvc` manually, add Spring Security's configurer:

~~~java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

Without this step, the test may call the controller without running the filter chain you intend to verify. A test returning `200` in that situation does not prove URL authorization was applied.

### 2.4. Testing Method Security in Servlet

Method security protects beans at method invocation time, even when calls do not originate from HTTP:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class AuditService {

    @PreAuthorize("hasRole('ADMIN')")
    String readAudit() {
        return "audit-data";
    }
}
~~~

Enable method security in configuration:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
~~~

The test must invoke the injected Spring bean so the call goes through the proxy/interceptor:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest
class ServletMethodSecurityTest {

    @Autowired
    AuditService auditService;

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAudit() {
        assertThat(auditService.readAudit()).isEqualTo("audit-data");
    }

    @Test
    @WithMockUser(roles = "USER")
    void regularUserIsDenied() {
        assertThatThrownBy(() -> auditService.readAudit())
            .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

This is a method test, not an HTTP test. There are no request matchers, CSRF, or status codes. It focuses on proving `@PreAuthorize` is enforced when calling the service.

If you manually instantiate `new AuditService()`, the test can bypass the proxy and the annotation will not run. Additionally, self-invocation via `this.readAudit()` inside the same bean can also bypass the proxy under standard invocation. Test the exact call paths your application actually uses.

## 3. Reactive: SecurityContext Travels with Reactor Context

### 3.1. Why Is ThreadLocal Unsuitable?

In WebFlux, a single request can progress through multiple operators and switch threads via schedulers. The thread executing when data is read may differ from the thread that initially received the request.

If context lived only in a `ThreadLocal`, switching threads could prevent code from finding the authentication or cause it to read stale state. Spring Security Reactive uses the Reactor Context so the context travels with the subscription rather than depending on a specific thread.

Reactive code accesses the current user via a publisher:

~~~java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
}
~~~

Do not call `SecurityContextHolder.getContext()` inside a Reactive handler to read the request identity. That reads the `ThreadLocal`, not the current publisher's Reactor Context.

### 3.2. SecurityContext Is Read When the Publisher Is Subscribed

In Reactive programming, a `Mono` typically describes work to be executed later. Creating a publisher does not mean the work has run. The context must be present in the subscription for upstream operators to access it.

~~~java
Authentication authentication = UsernamePasswordAuthenticationToken
    .authenticated("linh", "n/a", List.of(
        new SimpleGrantedAuthority("ROLE_USER")));

Mono<String> result = currentUsername()
    .contextWrite(ReactiveSecurityContextHolder
        .withAuthentication(authentication));
~~~

Here, `contextWrite(...)` adds the authentication to the subscription's Reactor Context. Only when a subscriber triggers `result` can `ReactiveSecurityContextHolder.getContext()` read the identity `linh`.

Avoid calling `block()` just to extract authentication inside WebFlux code. Keep data inside the `Mono`/`Flux` pipeline and compose using Reactive operators.

### 3.3. Mocking Users for WebTestClient

In WebFlux, `mockUser()` is used with `WebTestClient` through `mutateWith(...)`. Web configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Handler reading the principal from Reactor Context:

~~~java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveProfileController {

    @GetMapping("/api/me")
    Mono<String> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication().getName());
    }
}
~~~

Test:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.*;

@SpringBootTest
class ReactiveHttpSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void userCanReadOwnProfile() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("linh");
    }

    @Test
    void anonymousCannotReadOwnProfile() {
        client.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

This example assumes the endpoint is protected by authentication and the application uses HTTP Basic as its entry point for anonymous requests. With form login or another entry point configuration, the status code may be a redirect or another response defined by the app contract.

`springSecurity()` attaches security components to the mock server client. If you construct `WebTestClient` directly from a controller without including the WebFilter chain, the test no longer verifies the application's full security configuration.

### 3.4. Mock JWT, OAuth2, and OIDC in Reactive

Reactive utilities share the goal of creating mock authentication for a request:

~~~java
client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.claim("scope", "orders.read")))
    .get().uri("/api/orders")
    .exchange()
    .expectStatus().isOk();
~~~

Depending on the application type, you can use `mockOAuth2Login()`, `mockOidcLogin()`, or `mockOpaqueToken()`. These utilities populate a principal/authentication in the WebFlux test context to test downstream handling.

They do not prove JWT signatures were verified, the introspection endpoint was called, or the OIDC authorization code flow succeeded. To test real token verification, send a bearer token over HTTP so `ReactiveJwtDecoder` or `ReactiveOpaqueTokenIntrospector` processes it directly.

## 4. Testing Reactive Method Security

### 4.1. Configuring Method Security

In WebFlux, enable `@EnableReactiveMethodSecurity`. Protected methods should return Reactive types such as `Mono` or `Flux` so security decisions execute within the reactive context:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReactiveAuditService {

    @PreAuthorize("hasRole('ADMIN')")
    Mono<String> readAudit() {
        return Mono.just("audit-data");
    }
}
~~~

~~~java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
~~~

### 4.2. Setting Reactor Context Directly in Tests

This is the clearest approach when testing a Reactive bean with a specific authentication:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

import java.util.List;

@SpringBootTest
class ReactiveMethodSecurityTest {

    @Autowired
    ReactiveAuditService auditService;

    @Test
    void adminCanReadAudit() {
        Authentication admin = UsernamePasswordAuthenticationToken
            .authenticated("mai", "n/a", List.of(
                new SimpleGrantedAuthority("ROLE_ADMIN")));

        StepVerifier.create(auditService.readAudit().contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(admin)))
            .expectNext("audit-data")
            .verifyComplete();
    }

    @Test
    void regularUserIsDenied() {
        Authentication user = UsernamePasswordAuthenticationToken
            .authenticated("linh", "n/a", List.of(
                new SimpleGrantedAuthority("ROLE_USER")));

        StepVerifier.create(auditService.readAudit().contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(user)))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

`StepVerifier` subscribes to the publisher and asserts the outcome. If you only call `auditService.readAudit()` without subscribing, the test may not trigger execution or security enforcement.

### 4.3. Using @WithMockUser for Reactive Method Security

You can use `@WithMockUser` for Reactive method security tests if the test context connects to Reactor Context using Spring Security Test's `ReactorContextTestExecutionListener`.

Example listener configuration:

~~~java
@TestExecutionListeners(
    listeners = ReactorContextTestExecutionListener.class,
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS
)
@SpringBootTest
class ReactiveAnnotatedMethodSecurityTest {

    @Autowired
    ReactiveAuditService auditService;

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAudit() {
        StepVerifier.create(auditService.readAudit())
            .expectNext("audit-data")
            .verifyComplete();
    }
}
~~~

Import `ReactorContextTestExecutionListener` from `org.springframework.security.test.context.support`. This listener makes the context set by `@WithMockUser` available to publishers in the test. If the test does not configure the listener, do not assume a `ThreadLocal` context created by the annotation automatically appears in Reactor Context.

For Reactive HTTP tests, `mutateWith(mockUser(...))` is usually clearer because it attaches the identity directly to the request. For tests calling a Reactive service directly, `contextWrite(...)` or the listener sets up the subscription's context.

## 5. Lifecycle and Scope of SecurityContext in Tests

One of the hardest bugs to track down is when a previous test's context leaks into the next test, or disappears when code runs asynchronously. It is essential to know who sets up, who reads, and who cleans up the context.

| Issue | Servlet | Reactive |
| --- | --- | --- |
| Where context lives | Thread-bound holder. | Subscription's Reactor Context. |
| Request mock scope | `.with(user(...))` binds to a specific request. | `.mutateWith(mockUser(...))` binds to a specific request. |
| Annotation scope | `@WithMockUser` sets context for the test method lifecycle. | Can use `@WithMockUser` when `ReactorContextTestExecutionListener` supplies context to publishers. |
| Cleanup | Security filters and test listeners clear context per lifecycle. | Context is tied to the subscription; test listener handles test context via Reactive mechanisms. |
| Thread switching | `ThreadLocal` is not automatically shared safely across arbitrary threads. | Reactor Context travels down the reactive chain across schedulers when publishers are properly composed. |
| Access API | `SecurityContextHolder.getContext()`. | `ReactiveSecurityContextHolder.getContext()` returning a publisher. |

### 5.1. Never Let Identities Leak Between Requests

In Servlet apps, prefer per-request post-processors when testing multiple identities in one method:

~~~java
mvc.perform(get("/api/me")
        .with(user("linh").roles("USER")))
    .andExpect(status().isOk());

mvc.perform(get("/api/me")
        .with(user("mai").roles("ADMIN")))
    .andExpect(status().isOk());
~~~

Each request gets its own identity. Never manually place a context into the holder and forget to clear it, because tests may share threads or execution environments.

In Reactive apps, each request can use a client mutated with its own configurer. The context lives inside the request's subscription; never store a shared authentication in a global variable or singleton for reuse across users.

### 5.2. Asynchronous Handling in Servlet

By default, `SecurityContextHolder` uses `ThreadLocal`. When code spawns a task on another executor or thread, do not assume the request's context propagates there automatically.

Spring Security provides wrappers such as `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextExecutor` to propagate context when needed. If your application uses them, write tests verifying that the task receives the proper identity and that the context is restored/cleared after execution.

A test that only calls a controller synchronously does not prove background tasks, executors, or async callbacks receive the proper context. Write dedicated tests for those execution paths if security decisions depend on the principal inside tasks.

### 5.3. Switching Schedulers in Reactive

In Reactor, context is tied to the subscription rather than the thread. Therefore, switching via `publishOn(...)` or `subscribeOn(...)` within the same chain does not automatically lose Reactor Context the way `ThreadLocal` can lose state on thread switches.

However, context exists only within the chain where it is propagated. If you create an independent subscription, call `subscribe()` inside a service, or drop out of the chain into imperative APIs, you cannot assume the request's context remains intact. Prefer composing publishers and letting the framework manage subscriptions at the application boundary.

## 6. Testing Tokens and Principals with the Right Context Model

The utilities in `spring-security-test` differ in how they construct identities, yet each must align with the application's execution model.

| Goal | Servlet / MockMvc | Reactive / WebTestClient |
| --- | --- | --- |
| Mock user | `.with(user("linh"))` | `.mutateWith(mockUser("linh"))` |
| Mock JWT | `.with(jwt())` | `.mutateWith(mockJwt())` |
| Mock opaque token | `.with(opaqueToken())` | `.mutateWith(mockOpaqueToken())` |
| Mock OAuth2 login | `.with(oauth2Login())` | `.mutateWith(mockOAuth2Login())` |
| Mock OIDC login | `.with(oidcLogin())` | `.mutateWith(mockOidcLogin())` |
| CSRF token | `.with(csrf())` | `.mutateWith(csrf())` |
| Read context (imperative/reactive) | `SecurityContextHolder` | `ReactiveSecurityContextHolder` |

These helpers establish an authenticated state for testing downstream logic. When you need to test passwords, JWT signatures, introspection, OAuth2/OIDC callbacks, or real sessions, send requests through the corresponding authentication mechanism. Do not use mock principals as proof for the entire protocol.

## 7. Troubleshooting: Why Doesn't the Test See the User?

### 7.1. Servlet Returns Anonymous Despite @WithMockUser

Check:

- Whether the test runs with the Spring Test context and Spring Security test listener.
- Whether the test calls the bean within the same context lifecycle set up by the annotation.
- Whether `MockMvc` actually integrates the Spring Security filter chain.
- Whether custom test setup clears or overwrites the context before the request runs.

If you only want to set a user for one `MockMvc` request, use `.with(user(...))` to make the request-scoped identity explicit.

### 7.2. Reactive Code Cannot Read the User Despite @WithMockUser

A common cause is that context was placed in the imperative holder while the publisher never received a Reactor Context. Check `ReactorContextTestExecutionListener` or switch to setting it explicitly with `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))`.

For Reactive HTTP tests, use `mutateWith(mockUser(...))` on a `WebTestClient` configured with `springSecurity()`.

### 7.3. Method Security Does Not Execute

- Confirm `@EnableMethodSecurity` is enabled for Servlet or `@EnableReactiveMethodSecurity` for Reactive.
- Call the Spring-managed bean, not a manually instantiated object.
- In Reactive, the method must return a supported publisher type and the test must subscribe.
- Check whether internal calls via `this.method()` are bypassing the proxy.

### 7.4. Reactive Test Only Creates a Mono and Finishes

Publishers can be lazy. If a test does not subscribe, security code and handlers may not run. Use `StepVerifier` or `WebTestClient.exchange()` to trigger and assert the publisher.

### 7.5. Test Gets 403, But Not Because of Roles

If the request is POST/PUT/PATCH/DELETE and CSRF is enabled, a missing token can cause the filter to block before authorization runs. Add `csrf()` in authorization tests; omit the token only in tests specifically verifying CSRF.

### 7.6. Mock JWT Test Passes While Real Bearer Token Fails

Mock JWTs skip the decoder. Test signatures, expiration, issuer, audience, JWK/JWKS, and converters separately by sending bearer tokens through the real resource server in the test context.

## 8. Tool Selection Matrix by Test Type

| Question to Answer | Servlet | Reactive |
| --- | --- | --- |
| Does the HTTP request go through the filter chain and URL authorization? | `MockMvc` + `springSecurity()`/`@AutoConfigureMockMvc`. | `WebTestClient` bound to context + `springSecurity()`. |
| Can a specific user call the endpoint? | `.with(user(...))` or `.with(jwt())`. | `.mutateWith(mockUser(...))` or `.mutateWith(mockJwt())`. |
| Does method security block the service? | Call Spring bean with `@WithMockUser`. | Call Reactive bean with Reactor Context and `StepVerifier`. |
| How is the current principal read? | `SecurityContextHolder`. | `ReactiveSecurityContextHolder` inside the publisher. |
| Need to test real tokens? | Send bearer header through `JwtDecoder`/`OpaqueTokenIntrospector`. | Send bearer header through `ReactiveJwtDecoder`/`ReactiveOpaqueTokenIntrospector`. |
| Need to test async tasks? | Test `SecurityContext` propagation across executors/tasks. | Test context propagation across subscriptions and publisher branches. |

Good tests are chosen according to **the responsible mechanism**. Use `MockMvc` for Servlet, `WebTestClient` for WebFlux, and test method security on the application's matching bean/context model.

## 9. Comprehensive Hands-On Exercise

Build two small sample applications: one Spring MVC and one WebFlux. Each application has a profile endpoint and an admin endpoint.

1. **Servlet HTTP:** use `MockMvc` to test anonymous, regular user, and admin. Try both `.with(user(...))` and `@WithMockUser`, and compare their scopes.
2. **Servlet method security:** protect a service with `@PreAuthorize`. Call the Spring bean with two roles and verify return values/exceptions.
3. **Reactive HTTP:** use `WebTestClient` bound to the application context, apply `springSecurity()`, and use `mutateWith(mockUser(...))`.
4. **Reactive context:** write a handler reading the username from `ReactiveSecurityContextHolder`; verify the publisher receives the right principal.
5. **Reactive method security:** enable `@EnableReactiveMethodSecurity`, and use `StepVerifier` and `contextWrite(...)` to test allowed/denied users.
6. **Annotations in Reactive:** add `ReactorContextTestExecutionListener` and try `@WithMockUser`; compare with passing context explicitly.
7. **Context isolation:** send two requests with two different users; verify the second request does not inherit the first request's identity.
8. **Async boundary:** if Servlet uses an executor, test context propagation with the appropriate wrapper. If Reactive switches schedulers, verify context is still readable inside the same publisher chain.
9. **Mock tokens:** try mock JWT or OIDC in each stack; explicitly note which real token verification parts are not covered.

**Completion criteria:** you can explain where the context lives, who sets it up, which API reads it, how long its scope lasts, and which tests verify the real processing path.

## 10. Key Takeaways

Servlet and Reactive both use `SecurityContext` to represent identity and permissions, yet differ in how context is carried. Servlet defaults to a `ThreadLocal`-backed `SecurityContextHolder` for the request lifecycle. Reactive uses Reactor Context and `ReactiveSecurityContextHolder` across the publisher/subscriber chain.

Therefore, use `MockMvc` and request post-processors/annotations for Servlet applications; use `WebTestClient` with `mockUser()`, `mockJwt()`, and Reactive configurers for WebFlux. When testing Reactive method security, ensure context is present when the publisher is subscribed and use `StepVerifier` to observe the outcome.

A model-accurate test proves that **the right identity is delivered to the right processing flow**, rather than relying on accidentally executing on the same thread.
