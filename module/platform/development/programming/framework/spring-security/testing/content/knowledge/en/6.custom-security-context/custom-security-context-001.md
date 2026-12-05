# `@WithSecurityContext` and the `WithSecurityContextFactory` Contract

## 1. The Problem: Why Do You Need a Custom SecurityContext?

In Spring Security testing, `@WithMockUser` creates a preconfigured test user with a basic username, roles, and authorities. This works well enough for rules such as `hasRole('ADMIN')`, but many applications also depend on the **type of the principal** and domain data attached to the identity: `tenantId`, `userId`, organization unit, account type, account status, or a custom set of permissions. When a controller, service, or `@PreAuthorize` expression needs to read that data, the default principal created by `@WithMockUser` no longer accurately represents the test context.

`@WithSecurityContext` lets you create **domain-meaningful test annotations**; a `WithSecurityContextFactory` reads the annotation's parameters, constructs an `Authentication`, and returns a `SecurityContext` to the `spring-security-test` infrastructure. As a result, a test case can clearly express *who is performing the action, within which scope, and with which permissions* without repeating security setup code in every test method.

After this lesson, you will be able to:

- Design a test annotation such as `@WithTenantUser` with a well-defined principal and authorities.
- Properly implement the `WithSecurityContextFactory<A>` contract and understand what is responsible for installing and clearing the context.
- Verify allowed, insufficient-permission, wrong-tenant, and unauthenticated cases via method security or `MockMvc`.
- Distinguish between injecting a context into a test and authenticating a real HTTP request; know when to use `WebTestClient`, JWT/OAuth2/OIDC test support.

### Choosing the Right Tool for the Goal

| Tool | Suitable when | Important limitation |
| --- | --- | --- |
| `@WithMockUser` | You need a simple username, `ROLE_*`, or authorities | Default principal is not the application's custom domain type |
| `@WithUserDetails` | You have a `UserDetailsService` and want to load the test user from that service | The user must exist in the data source used by the service |
| `@WithSecurityContext` + factory | You want to explicitly represent a custom principal, `Authentication` type, tenant, or permissions | You are responsible for building the right security model; does not verify login/token flows on its own |
| `MockMvc`'s `user()`, `authentication()`, `jwt()`, `oidcLogin()` | You want to establish an identity **per Servlet request** | Request post-processor for the current request; does not replace full end-to-end authentication |
| `WebTestClient`'s `mockUser()`, `mockAuthentication()`, `mockJwt()`, `mockOidcLogin()` | You want to test requests on a Reactive/WebFlux application | Uses Reactor Context and `ServerWebExchange`, not the test's ThreadLocal |

## 2. How It Works and the Factory Contract

Flow diagram when Spring Test and Spring Security Test are integrated:

```mermaid
flowchart TD
    A[JUnit starts a test] --> B[WithSecurityContextTestExecutionListener]
    B --> C[Reads @WithTenantUser on the test]
    C --> D[WithTenantUserSecurityContextFactory]
    D --> E[New SecurityContext containing Authentication]
    E --> F[Test infrastructure sets up context]
    F --> G[Test calls service or MockMvc]
    G --> H[Verifies result and access permissions]
    H --> I[Listener clears context after test]
```

The core contract is:

```java
public interface WithSecurityContextFactory<A extends Annotation> {
    SecurityContext createSecurityContext(A annotation);
}
```

Here `A` is the **custom annotation type**. With `WithSecurityContextFactory<WithTenantUser>`, Spring Security Test passes the exact instance of `@WithTenantUser` applied to the test into `createSecurityContext`. The return value must be a `SecurityContext` containing an `Authentication` appropriate for the test case.

The responsibilities should be kept clearly separated:

1. **The annotation** describes the scenario's input data: user, tenant, permissions, etc. The annotation must be retained at runtime (`@Retention(RUNTIME)`) and declare its factory using `@WithSecurityContext(factory = ...)`.
2. **The factory** converts that data into a principal, authorities, an `Authentication` type, and a new `SecurityContext`. The factory returns the context; it does **not** call `SecurityContextHolder.setContext(...)` itself.
3. **`WithSecurityContextTestExecutionListener`** receives the context from the factory and sets it up for the test. The test infrastructure also cleans up the state after execution, preventing a user from a previous test from leaking into the next test.
4. **The application under test** still enforces the configured authorization rules. Whichever authorities a factory grants, the test must verify those exact permissions rather than assuming every request will be allowed.

You should create the context via `SecurityContextHolder.createEmptyContext()` on each invocation and then call `context.setAuthentication(authentication)`. Do not reuse a static `SecurityContext` across tests, and do not directly mutate the currently running test's context inside the factory. An `Authentication` marked as `authenticated` serves to simulate an **authenticated** user, not to prove that a password, JWT signature, issuer, or authorization server has been verified.

## 3. End-to-End Example: A Tenant User with Document Read Permission

Suppose an application manages documents for multiple tenants. The `/api/documents/{tenantId}` API only accepts users who are logged in, have the `document:read` authority, **and** belong to the tenant specified in the path. Let's create an annotation to describe that exact subject in tests.

### Step 1 — The Principal Type Used by the Application

This belongs in the **application** code (`src/main/java`), because both the endpoint and the tests need to know this type. The example uses Java 17 or later:

```java
package com.example.security;

import java.security.Principal;

public record TenantPrincipal(String userId, String tenantId)
        implements Principal {

    @Override
    public String getName() {
        return userId;
    }
}
```

Implementing `Principal#getName()` ensures that `authentication.getName()` returns `userId`. If you use a record or POJO that does not implement `Principal` or `UserDetails`, the authentication name may not be the identifier your business code expects.

### Step 2 — Create the Test Annotation

Place `WithTenantUser.java` in `src/test/java`:

```java
package com.example.security;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@Inherited
@Documented
@WithSecurityContext(factory = WithTenantUserSecurityContextFactory.class)
public @interface WithTenantUser {

    String userId() default "u-001";

    String tenantId() default "acme";

    String[] permissions() default { "document:read" };
}
```

`METHOD` allows writing scenarios directly on test methods, `TYPE` allows applying defaults at the test class level, and `@Inherited` supports annotation inheritance on test subclasses. `@Retention(RUNTIME)` is essential because the listener reads the annotation at runtime. There is no need to add this annotation to production code.

### Step 3 — Implement the Factory

Place `WithTenantUserSecurityContextFactory.java` in `src/test/java`:

```java
package com.example.security;

import java.util.Arrays;
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithTenantUserSecurityContextFactory
        implements WithSecurityContextFactory<WithTenantUser> {

    @Override
    public SecurityContext createSecurityContext(WithTenantUser marker) {
        if (marker.userId().isBlank() || marker.tenantId().isBlank()) {
            throw new IllegalArgumentException("userId and tenantId must not be blank");
        }

        TenantPrincipal principal =
                new TenantPrincipal(marker.userId(), marker.tenantId());

        List<SimpleGrantedAuthority> authorities = Arrays
                .stream(marker.permissions())
                .map(SimpleGrantedAuthority::new)
                .toList();

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, null, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

This snippet demonstrates every part of the contract:

- `WithSecurityContextFactory<WithTenantUser>` ensures the annotation type and method parameter match.
- `marker` is the sole source of data for building the identity and permissions in this example, so two calls with two different annotations produce two independent contexts.
- Each element of `permissions()` is wrapped in a `SimpleGrantedAuthority` **verbatim**. For example, `document:read` corresponds to `hasAuthority('document:read')`; Spring Security does not automatically add a `ROLE_` prefix here.
- `UsernamePasswordAuthenticationToken.authenticated(...)` creates an authenticated token for testing; `null` credentials avoid keeping unnecessary fake passwords.
- `createEmptyContext()` + `setAuthentication(...)` creates a fresh context and **returns** it to the listener.

In cases where the real principal is a `JwtAuthenticationToken`, `OAuth2AuthenticationToken`, `BearerTokenAuthentication`, or a custom domain `Authentication` type, the factory can construct that exact type instead of `UsernamePasswordAuthenticationToken`. Choose based on the API that the code under test actually reads.

### Step 4 — An Endpoint with Two Authorization Conditions

Minimal controller example in `src/main/java`:

```java
package com.example.security;

import java.util.Map;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.parameters.P;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/documents")
public class DocumentController {

    @GetMapping("/{tenantId}")
    @PreAuthorize("hasAuthority('document:read') "
            + "and principal.tenantId() == #tenantId")
    public Map<String, String> documents(
            @PathVariable("tenantId") @P("tenantId") String tenantId,
            @AuthenticationPrincipal TenantPrincipal principal) {
        return Map.of("tenantId", tenantId, "userId", principal.userId());
    }
}
```

`@P("tenantId")` helps Spring Security bind the method parameter to `#tenantId` in SpEL without relying on the `-parameters` compiler flag. The condition `principal.tenantId()` uses the exact `TenantPrincipal` object created by the factory. This example requires `@EnableMethodSecurity` to be enabled and a security filter chain to process requests in the application. With a filter requiring authentication for all endpoints and HTTP Basic enabled, anonymous users receive `401`, while authenticated users with missing permissions or a mismatched tenant receive `403`.

### Step 5 — Verify with `MockMvc`

Required test dependencies (when using Spring Boot Gradle):

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Suppose the application already has a `SecurityFilterChain` with `anyRequest().authenticated()`, HTTP Basic, and `@EnableMethodSecurity` enabled. With Spring Boot, `@SpringBootTest` and `@AutoConfigureMockMvc` create a `MockMvc` integrated with security filters:

```java
package com.example.security;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentSecurityTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithTenantUser(userId = "reader-7", tenantId = "acme",
            permissions = { "document:read" })
    void dungQuyenDungTenantDuocPhep() throws Exception {
        mvc.perform(get("/api/documents/acme"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userId").value("reader-7"))
                .andExpect(jsonPath("$.tenantId").value("acme"));
    }

    @Test
    @WithTenantUser(permissions = {})
    void thieuQuyenBiTuChoi() throws Exception {
        mvc.perform(get("/api/documents/acme"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithTenantUser(tenantId = "other-tenant")
    void khacTenantBiTuChoi() throws Exception {
        mvc.perform(get("/api/documents/acme"))
                .andExpect(status().isForbidden());
    }

    @Test
    void chuaDangNhapBiTuChoi() throws Exception {
        mvc.perform(get("/api/documents/acme"))
                .andExpect(status().isUnauthorized());
    }
}
```

This test suite **includes both allowed and denied cases**. If `@EnableMethodSecurity` is missing, the two insufficient-permission/wrong-tenant tests may return `200` because `@PreAuthorize` is not enforced. If the security filter chain does not require login or lacks HTTP Basic, the status code for the anonymous case needs to be adjusted to match the actual configuration. Do not conclude the factory is broken based solely on an unexpected HTTP status code.

To verify directly that the factory creates the right principal, you can add a test inside the Spring Test environment:

```java
@Test
@WithTenantUser(userId = "reader-7", tenantId = "acme",
        permissions = { "document:read" })
void factoryTaoDungContext() {
    Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(auth.isAuthenticated()).isTrue();
    assertThat(auth.getPrincipal()).isInstanceOf(TenantPrincipal.class);
    TenantPrincipal principal = (TenantPrincipal) auth.getPrincipal();
    assertThat(principal.userId()).isEqualTo("reader-7");
    assertThat(principal.tenantId()).isEqualTo("acme");
    assertThat(auth.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("document:read");
}
```

The test above requires a static import of `org.assertj.core.api.Assertions.assertThat` and imports for `Authentication`, `GrantedAuthority`, and `SecurityContextHolder` from Spring Security. It helps isolate failures: the principal/authorities may be constructed properly, yet a filter, method security configuration, or endpoint may still cause an unexpected HTTP result.

## 4. Test Lifecycle: `setupBefore` and Listeners

`@WithSecurityContext` has a `setupBefore` attribute that controls **when** the context is created:

| `setupBefore` | When the listener prepares the context | When to use |
| --- | --- | --- |
| `TestExecutionEvent.TEST_METHOD` (default) | In `beforeTestMethod`, before JUnit 5 `@BeforeEach` | Test setup code needs to read the current user |
| `TestExecutionEvent.TEST_EXECUTION` | In `beforeTestExecution`, after `@BeforeEach` and before the `@Test` body | You want `@BeforeEach` to run before the mock context is installed |

Example of changing the timing on the custom annotation:

```java
@WithSecurityContext(
    factory = WithTenantUserSecurityContextFactory.class,
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
```

In this snippet you need to import `org.springframework.security.test.context.support.TestExecutionEvent`. When choosing `TEST_EXECUTION`, **do not** expect `@BeforeEach` to be able to read the mock authentication from the annotation. Having `@BeforeEach` manually set the context as well can also lead to confusing ordering; it is best to pick one consistent way of preparing the context per test suite.

Spring Security Test uses `WithSecurityContextTestExecutionListener` within the Spring Test lifecycle. If you configure `@TestExecutionListeners` manually, keep the required listeners (for example, using `mergeMode = MERGE_WITH_DEFAULTS`) to avoid accidentally removing security support. For reactive method security, there is also `ReactorContextTestExecutionListener` to populate the Reactor Context. The listener and its cleanup mechanism are why annotations are safer than scattering manual `SecurityContextHolder.setContext(...)` calls across many tests.

`@WithTenantUser` can be placed at the class level as a default; at the method level, place an appropriate mock annotation to override the context for that specific test case. Avoid placing multiple different `@WithSecurityContext` annotations on the same element and relying on unclear selection ordering. Each test should have one clearly defined subject.

## 5. Factories Can Receive Spring Beans

A factory does not have to construct the principal manually. If it needs to fetch `UserDetails`, map permissions, or load policies from a service, it can use dependency injection. Example **outline of an alternative factory** (assuming the `@WithExistingUser` annotation and a `UserDetailsService` bean are already defined):

```java
public final class WithExistingUserFactory
        implements WithSecurityContextFactory<WithExistingUser> {

    private final UserDetailsService userDetailsService;

    @Autowired
    public WithExistingUserFactory(UserDetailsService userDetailsService) {
        this.userDetailsService = userDetailsService;
    }

    @Override
    public SecurityContext createSecurityContext(WithExistingUser marker) {
        UserDetails user = userDetailsService.loadUserByUsername(marker.value());
        Authentication auth = UsernamePasswordAuthenticationToken.authenticated(
                user, null, user.getAuthorities());
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        return context;
    }
}
```

Spring Security Test supports injecting dependencies into factories using Spring annotations. However, if the requirement is solely to load a user from `UserDetailsService`, **prefer the built-in `@WithUserDetails`**. A custom factory shines when you need to combine additional attributes such as tenant, authentication type, or specialized properties that cannot be expressed with the standard annotations.

When depending on real data, seed fixed test data and make sure `UserDetailsService` can find the user. When you want lean, self-contained tests, an in-memory principal constructed from annotation values like `WithTenantUserSecurityContextFactory` is usually easier to control.

## 6. Connecting with HTTP Servlet, Reactive, and OAuth2/JWT/OIDC

### Servlet: Test Context vs. Request Context

With `MockMvc`, security filters must be properly attached. If you build `MockMvcBuilders.webAppContextSetup(context)` manually, add `.apply(springSecurity())`; this wires up `FilterChainProxy` and enables propagating authentication from Spring Security Test into requests. `@AutoConfigureMockMvc` normally sets up filter integration automatically in Spring Boot tests.

When you need a different identity **for a single request**, you can use a `RequestPostProcessor`:

```java
mvc.perform(get("/api/documents/acme")
        .with(authentication(customAuthentication)))
    .andExpect(status().isOk());
```

Here `customAuthentication` must be created with the appropriate principal and authorities; this example illustrates the `.with(authentication(...))` API without implicitly defining the variable's value. If the request only needs a mock JWT, you can use `.with(jwt().authorities(new SimpleGrantedAuthority("SCOPE_documents.read")))`; for OAuth2 login there is `oauth2Login()`, and for OIDC login there is `oidcLogin()`.

**Very important limitation:** The `@WithSecurityContext` annotation prepares the context for the **test execution thread**. With `@SpringBootTest(webEnvironment = RANDOM_PORT)` or when calling a real running server via an HTTP client, the request is handled on another thread/process; the annotation does not automatically transmit the identity over the network. In that style of test, send an `Authorization` header or cookie/session according to the real protocol, and mock external authentication components if your goal is only to test authorization.

### Reactive: Authentication Lives in the Reactor Context

In WebFlux, reactive security uses `ReactiveSecurityContextHolder` and the Reactor Context; setting the ThreadLocal-based `SecurityContextHolder` is not enough to propagate an identity through a reactive pipeline. You can use annotations on reactive method tests if Spring Test has `ReactorContextTestExecutionListener` integrated, but to set authentication **per request** with `WebTestClient`, use `mutateWith`:

```java
Authentication auth = UsernamePasswordAuthenticationToken.authenticated(
        new TenantPrincipal("reader-7", "acme"),
        null,
        List.of(new SimpleGrantedAuthority("document:read")));

webTestClient.mutateWith(mockAuthentication(auth))
        .get().uri("/api/reactive-documents/acme")
        .exchange()
        .expectStatus().isOk();
```

This snippet assumes the WebFlux application has the `/api/reactive-documents/acme` route and corresponding policy; statically import `mockAuthentication` from `SecurityMockServerConfigurers`. If you build `WebTestClient.bindToApplicationContext(context)` manually, integrate `.apply(springSecurity())` before calling `.build()`. Reactive Resource Server provides `mockJwt()`, OIDC provides `mockOidcLogin()`, and OAuth2 login provides `mockOAuth2Login()`.

Just like in Servlet, these helpers create a **simulated authenticated** context to test authorization, claims/principal handling, and responses. They do not prove that JWT signatures, token expiration, or real OIDC flows have passed through an identity provider.

### Deciding What to Test

| What you want to prove | Suitable technique | Assertions to observe |
| --- | --- | --- |
| A service with `@PreAuthorize` receives the custom principal | `@WithTenantUser` + invoke service in Spring Test | Allowed result or `AccessDeniedException` based on permissions/tenant |
| A Servlet endpoint blocks unauthorized users | `@WithTenantUser` + `MockMvc` with security filters integrated | `200` on valid cases; `403` when authenticated without permission |
| A WebFlux endpoint receives custom authentication | `WebTestClient.mutateWith(mockAuthentication(...))` | Status/body according to the reactive policy |
| Authorization based on JWT scopes or claims | `jwt()` / `mockJwt()` with appropriate claims and authorities | `SCOPE_*` and the claims that the code actually reads |
| A controller depends on `OidcUser` or `OAuth2User` | `oidcLogin()` / `oauth2Login()` or the corresponding reactive mutators | `@AuthenticationPrincipal` has the right type and attributes |
| Filters actually verify JWT signature, issuer, audience | Request with bearer token and dedicated testing of the authenticator/token decoder | Valid tokens accepted, invalid tokens rejected |

## 7. Common Errors and How to Diagnose Them

| Symptom | Common cause | How to check / fix |
| --- | --- | --- |
| Principal in test is `null` | Missing Spring Test listener integration, annotation lacks `@Retention(RUNTIME)`, or factory is not invoked | Check `@SpringBootTest`/`SpringExtension`, `@WithSecurityContext`, and `@TestExecutionListeners` |
| `ClassCastException` when reading principal | Factory creates a different principal type than the application code expects | Assert `authentication.getPrincipal().getClass()` and use the exact domain type |
| Has authority but still gets `403` | Incorrect `ROLE_`/`SCOPE_` syntax, mismatched tenant, or another security condition | Assert `getAuthorities()`, inspect `@PreAuthorize` expression, HTTP policy, and tenant data |
| Missing permission but request still returns `200` | Method security not enabled, security filter not attached to `MockMvc`, or endpoint has no policy | Check `@EnableMethodSecurity`, `SecurityFilterChain`, `.apply(springSecurity())` |
| Anonymous returns `403` instead of `401` | Application's entry point and authentication config differ from the HTTP Basic assumption | Check `AuthenticationEntryPoint` and request type; do not force every app to return the same status |
| `@BeforeEach` does not see the mock user | Annotation specifies `setupBefore = TEST_EXECUTION` | Use `TEST_METHOD` if setup code needs the context |
| Reactive test loses authentication across operators | Relying on ThreadLocal instead of Reactor Context | Use the reactive listener, `ReactiveSecurityContextHolder`, or `WebTestClient`'s `mutateWith` |
| Real HTTP port test does not pick up user from `@WithTenantUser` | Test context is not transmitted to the real server | Attach authentication credentials directly to the HTTP request |
| Mock JWT test passes but production rejects token | Mocking bypassed part of JWT decoding/verification | Add tests dedicated to the decoder, filter, and validator |

The two most easily confused areas are **role vs. authority** and **authentication vs. authorization**. `hasRole('ADMIN')` typically checks for the `ROLE_ADMIN` authority, whereas `hasAuthority('document:read')` matches the string `document:read` verbatim. A token mocked as authenticated does not mean every endpoint should return `200`: policies can still deny access based on permissions, tenant, account status, or other conditions.

## 8. Self-Verification Practice

Extend the example with a `document:write` permission and a `POST /api/documents/{tenantId}` endpoint. Suggested test cases:

1. `@WithTenantUser(permissions = {"document:read", "document:write"})`, matching tenant, with a CSRF token in `MockMvc` → document created successfully.
2. Same user without `document:write` → `403`.
3. Has `document:write` but belongs to another tenant → `403`.
4. Unauthenticated → denied according to the configured entry point.
5. Has permission but lacks a CSRF token when CSRF protection is enabled → `403` at the CSRF layer, distinguishing it from a missing-authority denial.

For Servlet POST tests, `spring-security-test` provides `.with(csrf())`. The goal is to prove that **authentication, authorization, and HTTP protection mechanisms** all work correctly within the test scope; do not accidentally omit CSRF and misattribute a rejection to missing permissions.

### Self-Assessment

- Why must `WithSecurityContextFactory` return a new `SecurityContext` instead of calling `SecurityContextHolder.setContext()`?
- When is `@WithUserDetails` a simpler choice than a custom factory?
- How does the outcome differ between `TEST_METHOD` and `TEST_EXECUTION` if `@BeforeEach` reads `SecurityContextHolder`?
- Why is `@WithTenantUser` useful for `MockMvc` yet unable to automatically authenticate requests sent to a server over a real HTTP port?
- When an endpoint uses `JwtAuthenticationToken` or `OidcUser`, what principal/token type should be used to test its behavior accurately?

## References

- [Spring Security — Testing Method Security (`@WithSecurityContext`)](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Testing OAuth 2.0 (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Testing Authentication (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [Spring Security — Testing OAuth 2.0 (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)

`@WithSecurityContext` is a tool for creating **purpose-built test contexts**: the annotation describes the scenario, the factory builds the right principal and `Authentication` type, and Spring Security Test manages the context lifecycle. When combined with allowed/denied test cases, the application's real security configuration, and appropriate HTTP tests, you can verify protection rules that depend on domain identity rather than only checking a generic username or role.
