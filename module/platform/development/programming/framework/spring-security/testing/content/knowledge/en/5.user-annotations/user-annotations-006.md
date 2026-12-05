# `@WithAnonymousUser` to Override Class-Level Defaults

## 1. Testing Scenario

A Spring Security test class often has many methods sharing a single default user. For instance, most tests for a profile page run with an employee account:

```java
@WithMockUser(username = "employee", roles = "USER")
class ProfileControllerSecurityTest {
    // Test methods run with ROLE_USER by default.
}
```

Yet in that same class, we also need to test an unauthenticated guest. Simply omitting `@WithMockUser` on a method still causes it to inherit the class-level configuration. The explicit way to express this case is **`@WithAnonymousUser`**: the annotation sets up an anonymous identity for that specific method and overrides the class default.

This lesson belongs to the **User Annotations** chapter in the **SPRING_SECURITY_TESTING** module. The module teaches how to verify authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications; commonly used tools include `MockMvc`, `WebTestClient`, `SecurityContext`, and mocked JWT/OAuth2/OIDC.

After this lesson, you will be able to:

- Explain which `Authentication` type `@WithAnonymousUser` creates.
- Use the method-level annotation to override a class-level `@WithMockUser`.
- Distinguish an anonymous identity from an authenticated user lacking permissions.
- Test `permitAll`, `authenticated`, `hasRole`, and method-security endpoints.
- Interpret `200`, `401`, and `403` responses accurately according to the application's entry point and policies.
- Apply the same idea in WebFlux tests with `WebTestClient`.

## 2. How Does `@WithAnonymousUser` Create an Anonymous Identity?

`@WithAnonymousUser` belongs to the package:

```java
import org.springframework.security.test.context.support.WithAnonymousUser;
```

When Spring Test processes the annotation, `WithAnonymousUserSecurityContextFactory` builds a `SecurityContext` containing an `AnonymousAuthenticationToken`. In the annotation's default configuration, the typical details are:

| Component | Value |
| --- | --- |
| `Authentication` type | `AnonymousAuthenticationToken` |
| Principal | `"anonymousUser"` |
| Name from `Authentication.getName()` | `"anonymousUser"` |
| Authority | `ROLE_ANONYMOUS` |
| Technical `Authentication.isAuthenticated()` flag | `true` |
| Security meaning | Anonymous identity, not a logged-in user |

Context diagram:

```mermaid
flowchart TD
    A["@WithAnonymousUser"] --> B["WithAnonymousUserSecurityContextFactory"]
    B --> C["SecurityContext"]
    C --> D["AnonymousAuthenticationToken"]
    D --> E["principal: anonymousUser"]
    D --> F["authority: ROLE_ANONYMOUS"]
    D --> G["AuthenticationTrustResolver: anonymous"]
```

A common pitfall: `AnonymousAuthenticationToken.isAuthenticated()` can return `true`, because the token is marked valid internally within Spring Security. That **does not mean the user is logged in**. Spring Security's APIs and security expressions use `AuthenticationTrustResolver` to recognize anonymous authentication.

Therefore, do not write business logic such as:

```java
if (authentication.isAuthenticated()) {
    // Concludes that the user is logged in.
}
```

The snippet above can misclassify an anonymous user. Use Spring Security's proper identity checks, such as `isAnonymous()`, `isAuthenticated()` in security expressions, or `AuthenticationTrustResolver` when checking directly.

## 3. Overriding Class-Level `@WithMockUser` Defaults

This is the core usage pattern for this lesson:

```java
@WithMockUser(username = "employee", roles = "USER")
class ProfileControllerSecurityTest {

    @Test
    void employeeUsesClassDefault() {
        // Authentication for employee, authority ROLE_USER.
    }

    @Test
    @WithAnonymousUser
    void guestOverridesClassDefault() {
        // AnonymousAuthenticationToken, does not use ROLE_USER.
    }
}
```

Application rules:

1. If the class has `@WithMockUser` and a method has no security annotation of its own, the method uses the class-level identity.
2. If a method has `@WithAnonymousUser`, the method-level anonymous identity **overrides** the class-level default.
3. If a method has another `@WithMockUser`, that identity also overrides the class default.
4. Configurations do not accumulate. The anonymous method does not retain `ROLE_USER` from the class.

| Class Annotation | Method Annotation | Effective Identity |
| --- | --- | --- |
| `@WithMockUser(roles = "USER")` | None | `USER` user |
| `@WithMockUser(roles = "USER")` | `@WithAnonymousUser` | Anonymous user |
| `@WithMockUser(roles = "USER")` | `@WithMockUser(roles = "ADMIN")` | `ADMIN` user |
| None | `@WithAnonymousUser` | Anonymous user |
| `@WithAnonymousUser` | `@WithMockUser(roles = "USER")` | `USER` user |

Do not remove the annotation from a method expecting it to cancel out the class annotation. **Having no method-level annotation means using the class default**, not automatically becoming a guest.

## 4. Difference Between Anonymous and an Empty Context

`@WithAnonymousUser` does not mean clearing `SecurityContext` or setting `Authentication` to `null`. It deliberately creates an `AnonymousAuthenticationToken`. This is an explicit, reliable way to simulate an anonymous identity when the class has an authenticated default.

| Case | State in Test | Meaning |
| --- | --- | --- |
| `@WithMockUser` | Authenticated `Authentication` with `User` principal | Mock logged-in user |
| `@WithAnonymousUser` | `AnonymousAuthenticationToken` authentication | Request/context recognized as anonymous |
| No annotation | No annotation sets up a test identity | Application/test infrastructure determines context during request handling |
| `@WithMockUser` on class, no annotation on method | Still inherits the class-level identity | Not an anonymous case |

In web applications, `AnonymousAuthenticationFilter` typically creates an anonymous token when a request has no authentication yet. Hence, during HTTP testing, an unauthenticated guest may be represented by anonymous authentication inside the filter chain even if no user logged in before the request ran.

If the test's goal is to verify the behavior of a truly empty `SecurityContext` or a custom filter mechanism, design a dedicated test for that mechanism. `@WithAnonymousUser` simulates **anonymous authentication**, not disabling or removing the anonymous mechanism altogether.

## 5. Distinguishing Anonymous from Logged-In Users Lacking Permissions

Both scenarios may fail to access a resource, yet their nature differs:

- **Anonymous:** no accepted login identity yet; Spring Security typically delegates to the authentication entry point.
- **Authenticated but lacking permission:** an authenticated user exists, yet authorities fail the policy; Spring Security typically rejects via the access denied handler.

With HTTP Basic configuration, typical outcomes are:

| Identity | Access Condition | Typical Result |
| --- | --- | --- |
| Anonymous | `.authenticated()` | `401 Unauthorized` |
| `ROLE_USER` user | `.hasRole("ADMIN")` | `403 Forbidden` |
| `ROLE_ADMIN` user | `.hasRole("ADMIN")` | Allowed |
| Anonymous | `.permitAll()` | Allowed |

Do not assume every application returns `401` for anonymous requests. Form login may redirect to a login page; APIs may configure a custom `AuthenticationEntryPoint`. Base expectations on the actual authentication mechanism in the test.

Another note: `permitAll()` does not require the user to log in. A controller can still receive anonymous authentication details if needed; however, do not interpret `anonymousUser` as a real account.

## 6. Complete Servlet Example with `MockMvc`

Suppose an application exposes three endpoints:

- `GET /public`: anyone can view.
- `GET /profile`: requires a logged-in user.
- `GET /admin`: only `ADMIN` can access.

The test class uses `@WithMockUser` for an employee as its default; methods testing anonymous guests use `@WithAnonymousUser` to override it.

### 6.1. Dependencies

For a Spring Boot project using Spring MVC and Spring Security:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The Java examples below target Spring Boot 3 / Spring Security 6 and JUnit 5. Illustrative classes are assumed to be in the same package.

### 6.2. Controller

```java
// AccessController.java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccessController {

    @GetMapping("/public")
    String publicPage() {
        return "public-content";
    }

    @GetMapping("/profile")
    String profile(Authentication authentication) {
        return "hello-" + authentication.getName();
    }

    @GetMapping("/admin")
    String adminPage() {
        return "admin-content";
    }
}
```

### 6.3. Security Filter Chain

```java
// AccessSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class AccessSecurityConfig {

    @Bean
    SecurityFilterChain accessFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public").permitAll()
                .requestMatchers("/admin").hasRole("ADMIN")
                .requestMatchers("/profile").authenticated()
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

HTTP Basic is enabled so anonymous guests receive `401` when requesting resources requiring login. Authenticated users lacking the role receive `403`.

### 6.4. Tests

```java
// AccessControllerSecurityTest.java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(AccessController.class)
@Import(AccessSecurityConfig.class)
@WithMockUser(username = "employee", roles = "USER")
class AccessControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void classDefaultCanAccessProfile() throws Exception {
        mockMvc.perform(get("/profile"))
                .andExpect(status().isOk())
                .andExpect(content().string("hello-employee"));
    }

    @Test
    @WithAnonymousUser
    void anonymousOverridesClassDefaultOnProfile() throws Exception {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();

        assertThat(authentication)
                .isInstanceOf(AnonymousAuthenticationToken.class);
        assertThat(authentication.getName()).isEqualTo("anonymousUser");
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_ANONYMOUS");

        mockMvc.perform(get("/profile"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    @WithAnonymousUser
    void anonymousCanAccessPublicEndpoint() throws Exception {
        mockMvc.perform(get("/public"))
                .andExpect(status().isOk())
                .andExpect(content().string("public-content"));
    }

    @Test
    @WithAnonymousUser
    void anonymousCannotAccessAdminEndpoint() throws Exception {
        mockMvc.perform(get("/admin"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void classDefaultUserCannotAccessAdminEndpoint() throws Exception {
        mockMvc.perform(get("/admin"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void methodMockUserAlsoOverridesClassDefault() throws Exception {
        mockMvc.perform(get("/admin"))
                .andExpect(status().isOk())
                .andExpect(content().string("admin-content"));
    }
}
```

In this example, the first two methods share the same test class yet have different identities. `classDefaultCanAccessProfile` uses `employee` from the class-level annotation; `anonymousOverridesClassDefaultOnProfile` uses the anonymous token from the method-level annotation. The `classDefaultUserCannotAccessAdminEndpoint` test returns `403` because the employee is authenticated yet lacks `ROLE_ADMIN`, whereas the anonymous case returns `401` via the HTTP Basic entry point.

### 6.5. Expected Results

| Method | Effective Identity | Request | Result |
| --- | --- | --- | --- |
| `classDefaultCanAccessProfile` | `employee / ROLE_USER` | `GET /profile` | `200 OK` |
| `anonymousOverridesClassDefaultOnProfile` | `anonymousUser / ROLE_ANONYMOUS` | `GET /profile` | `401 Unauthorized` |
| `anonymousCanAccessPublicEndpoint` | Anonymous | `GET /public` | `200 OK` |
| `anonymousCannotAccessAdminEndpoint` | Anonymous | `GET /admin` | `401 Unauthorized` |
| `classDefaultUserCannotAccessAdminEndpoint` | `employee / ROLE_USER` | `GET /admin` | `403 Forbidden` |
| `methodMockUserAlsoOverridesClassDefault` | `admin / ROLE_ADMIN` | `GET /admin` | `200 OK` |

These statuses are based on the HTTP Basic configuration in the example. If switched to form login, the entry point may return `302` to the login page. In that case, update assertions to match the application's response policy.

## 7. Testing Anonymous Access in Method Security

Beyond URL-based protection, an application can check identity in method security:

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("isAnonymous()")
public String guestPreview() {
    return "guest-preview";
}

@PreAuthorize("isAuthenticated()")
public String privateContent() {
    return "private-content";
}

@PreAuthorize("hasRole('ADMIN')")
public String adminContent() {
    return "admin-content";
}
```

For these expressions to take effect, the application must enable `@EnableMethodSecurity` and calls must go through the Spring proxy. `isAnonymous()` and `isAuthenticated()` use Spring Security's classification rather than merely reading the `Authentication.isAuthenticated()` flag. Even though an anonymous token can return `true` for that technical flag, `isAuthenticated()` still properly distinguishes anonymous users from logged-in users.

You can test both branches by placing `@WithAnonymousUser` and `@WithMockUser` on separate methods. A sound method-security test must invoke the bean via the Spring context, not instantiate it directly with `new` and assume the interceptor ran.

## 8. Using `@WithAnonymousUser` in Reactive Applications

With Spring WebFlux, the semantics of anonymous authentication remain similar: an anonymous identity is set up for the test and Spring Security Reactive evaluates the request based on the Reactor Context. `@WithAnonymousUser` can be used in reactive tests once the corresponding Spring Security Test infrastructure is integrated.

Skeleton example with `WebTestClient`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(ReactiveProfileController.class)
@Import(ReactiveProfileSecurityConfig.class)
@WithMockUser(username = "employee", roles = "USER")
class ReactiveProfileSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void employeeCanReadProfile() {
        webTestClient.get().uri("/profile")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    @WithAnonymousUser
    void anonymousIsDeniedFromProfile() {
        webTestClient.get().uri("/profile")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

This is an illustrative skeleton: the project must provide `ReactiveProfileController` and `ReactiveProfileSecurityConfig` with a matching `SecurityWebFilterChain`. The client must be configured with Spring Security; if creating `WebTestClient` manually, integrate the appropriate security configurers. The `401` result assumes the application's entry point is configured for API/HTTP Basic; form login or another entry point may produce a different response.

In reactive tests, avoid reading `SecurityContextHolder` as if the context always resided on the current thread. Verify outcomes through `WebTestClient` or access the context using Spring Security's Reactor Context mechanisms.

## 9. When Should You Use Another Annotation?

Not every "no logged-in account" scenario needs `@WithAnonymousUser`. Choose the tool based on what you intend to verify:

| Goal | Appropriate Tool | Meaning |
| --- | --- | --- |
| Most tests need a default user | `@WithMockUser` on class | Supplies shared identity |
| A few tests need a guest in a class with an authenticated default | `@WithAnonymousUser` on method | Overrides with an anonymous token |
| A test needs a different user | `@WithMockUser` on method | Overrides the class-level identity |
| Need to load `UserDetails` from an application service | `@WithUserDetails` | Uses principal supplied by `UserDetailsService` |
| Need a custom principal or `Authentication` | `@WithSecurityContext` | Creates context via a custom factory |
| Need a mock JWT | `jwt()` / `mockJwt()` | Uses JWT principal/token in tests |
| Need mock OAuth2 Login or OIDC Login | `oauth2Login()` / `oidcLogin()` | Uses principal matching the login flow |
| Need to verify truly sending no credentials over HTTP | Send request without credentials in integration test | Verifies real entry point, filters, and HTTP configuration |

`@WithAnonymousUser` is a way to establish an **anonymous context for a test method**. If your goal is to prove no Basic header, session cookie, or bearer token is sent in the request, control the HTTP request itself rather than relying solely on the annotation. The annotation helps test authorization after Spring Security has recognized an anonymous identity.

## 10. Timing of `SecurityContext` Setup

Like other annotations in the `@WithSecurityContext` family, `@WithAnonymousUser` supports the `setupBefore` attribute. By default, the context is populated before the test method runs in the Spring Test lifecycle. When fixture setup in `@BeforeEach` must run before the anonymous context appears, select `TestExecutionEvent.TEST_EXECUTION`:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;

@Test
@WithAnonymousUser(setupBefore = TestExecutionEvent.TEST_EXECUTION)
void anonymousContextIsSetJustBeforeTestMethod() {
    // Anonymous SecurityContext is set up after the @BeforeEach phase.
}
```

Only change the timing when you have a specific reason. For most tests, the default suffices and ensures fixture setup methods see the same identity that the test body will use.

## 11. Common Mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Unannotated method still has `ROLE_USER` | Inherits `@WithMockUser` on the class | Add `@WithAnonymousUser` to override |
| Anonymous test still accesses private endpoint | Endpoint uses `permitAll`, matcher missed, or filters disabled | Check `SecurityFilterChain` and request matchers |
| Anonymous test receives `302` instead of `401` | Form login or redirecting entry point | Adjust expectations to match configuration |
| `ROLE_USER` user gets `403`, guest gets `401` | One is authenticated lacking permission; the other is anonymous | These are two distinct security behaviors |
| `Authentication.isAuthenticated()` is `true` in anonymous test | Anonymous token is technically marked authenticated | Use `AuthenticationTrustResolver` or `isAnonymous()` expressions |
| Controller returns `anonymousUser` even when null was expected | Anonymous filter/context supplies anonymous token | Handle anonymous explicitly instead of assuming a null principal |
| WebFlux test does not see annotation identity | Missing reactive security test integration or client config | Check Reactor context and `WebTestClient` setup |
| Test in class with `@WithMockUser` does not become anonymous | Omitting method annotation just inherits class config | Put `@WithAnonymousUser` on the method |
| Admin test receives `401` instead of `403` | Test runs as anonymous or entry point was triggered | Verify actual `Authentication` before evaluating roles |

When a test produces an unexpected result, inspect three factors: **which annotation is in effect**, **the `Authentication` type in `SecurityContext`**, and **the application's entry point / access denied handler**. This pinpoints whether the error lies in the fixture, matchers, or how the application responds.

## 12. Practice Exercise

Given a test class with a default:

```java
@WithMockUser(username = "employee", roles = "USER")
class OrderControllerSecurityTest {
    // ...
}
```

The API has these policies:

- `GET /orders/public`: `permitAll()`.
- `GET /orders/mine`: `authenticated()`.
- `GET /orders/admin`: `hasRole("ADMIN")`.

Write tests for the following:

1. Without a method-level annotation, call `/orders/mine`; confirm the default user can access it.
2. Add `@WithAnonymousUser` and call `/orders/mine`; confirm the guest is rejected according to the configured entry point.
3. Add `@WithAnonymousUser` and call `/orders/public`; confirm the guest can still view it.
4. Add `@WithAnonymousUser` and call `/orders/admin`; confirm the guest is not permitted.
5. Without a method-level annotation, call `/orders/admin`; explain why an authenticated `ROLE_USER` typically receives `403`, unlike the guest in task 4.
6. Add `@WithMockUser(roles = "ADMIN")` on a method; confirm the method annotation overrides the class default.
7. In an anonymous test case, assert that `Authentication` is an `AnonymousAuthenticationToken`, its name is `anonymousUser`, and it has authority `ROLE_ANONYMOUS`.

**Self-check question:** If `Authentication.isAuthenticated()` returns `true` in a `@WithAnonymousUser` test case, can you conclude that the user is logged in? **No.** You must distinguish the authentication type using the trust resolver mechanism or Spring Security's security expressions.

## 13. Takeaway

`@WithAnonymousUser` creates an `AnonymousAuthenticationToken` for a test, typically with principal `anonymousUser` and authority `ROLE_ANONYMOUS`. When a class has `@WithMockUser`, place `@WithAnonymousUser` on a method to **override** the authenticated default; removing the annotation from a method does not cancel the class configuration. Anonymous differs from a logged-in user lacking permissions: with HTTP Basic, the former typically receives `401`, while the latter typically receives `403`. Verify statuses against the actual entry point and use `MockMvc` or `WebTestClient` to ensure requests traverse the security chain.
