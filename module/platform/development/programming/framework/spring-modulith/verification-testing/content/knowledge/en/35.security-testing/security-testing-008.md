# Testing That Default Configurations Do Not Unintentionally Open Permissions

In a Spring Modulith application, any module may add a REST controller, an internal endpoint, or a new configuration bean. A small change such as adding `/api/orders/export`, broadening `requestMatchers("/api/**")`, or using a test profile to skip filters can accidentally expose functionality without authorization. This lesson focuses on one verifiable requirement: **every HTTP path and method not explicitly authorized must be denied by default**.

`ApplicationModules.verify()` protects the dependency structure between modules, while `MockMvc` with Spring Security protects the HTTP access contract. Both must be tested, because an application with valid module boundaries can still expose endpoints unintentionally.

## 1. Define precisely what "default-closed permissions" means

The **fail-closed** rule at the HTTP layer has three parts:

1. Declare `permitAll()` only for paths **and HTTP methods** that are genuinely public; never use overly broad prefixes for convenience.
2. Declare business roles/authorities only for known actions, such as `CUSTOMER` viewing/creating orders and `ADMIN` running maintenance tasks.
3. End the list with `anyRequest().denyAll()` so newly added endpoints, HTTP methods, and overlooked paths are never opened automatically.

Distinguish three outcomes in test results:

| Scenario | Typically expected HTTP code | What is proven |
| --- | --- | --- |
| Unauthenticated access to a protected resource | `401 Unauthorized` when using HTTP Basic/Bearer | Authentication mechanism and entry point work |
| Authenticated without the required authority | `403 Forbidden` | Authorization policy blocks properly |
| Authenticated, calling an unlisted route, using `denyAll` | `403 Forbidden` | Default configuration denies access |

The `401` status may become `302` when using form login, or use a custom error format when a custom `AuthenticationEntryPoint` is configured. Tests must reflect the **actual authentication mechanism**, never assuming every project returns `401`. For `POST` requests missing a CSRF token, the CSRF filter usually returns `403` **before** checking permissions; therefore supply a valid token whenever the test target is authentication or authorization.

## 2. Create a sample policy with finite public routes

Suppose `ShopApplication` contains an `orders` module; the API serves customers plus one internal maintenance operation. The example uses Spring MVC, Spring Security 6/7, HTTP Basic so authentication status codes are easy to observe, and keeps **CSRF enabled**. In projects using JWT or sessions, keep the same authorization design while swapping the authentication layer accordingly.

```java
package example.shop.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class AccessPolicy {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/ping").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders")
                    .hasAnyRole("CUSTOMER", "ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasRole("CUSTOMER")
                .requestMatchers(HttpMethod.POST, "/internal/orders/reindex")
                    .hasRole("ADMIN")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

So that the tests receive clear HTTP responses, assume the corresponding routes are implemented as follows (illustrating the controller contract; in a real system, controllers invoke application services and may use a database):

```java
package example.shop.orders;

import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrdersHttpApi {

    @GetMapping("/api/public/ping")
    String ping() {
        return "pong";
    }

    @GetMapping("/api/orders")
    List<String> orders() {
        return List.of("ORD-001");
    }

    @PostMapping("/api/orders")
    ResponseEntity<Void> create() {
        return ResponseEntity.status(201).build();
    }

    @PostMapping("/internal/orders/reindex")
    ResponseEntity<Void> reindex() {
        return ResponseEntity.accepted().build();
    }
}
```

Specific matchers are evaluated before `anyRequest().denyAll()`. If someone adds `GET /api/orders/export` without updating the policy, even callers with the `ADMIN` role are denied; this is intentional. `hasRole("ADMIN")` matches the `ROLE_ADMIN` authority; do not write `hasRole("ROLE_ADMIN")` because Spring Security adds the `ROLE_` prefix automatically. Endpoints under `/internal/**` still require HTTP-layer protection even though the URL contains the word "internal."

## 3. Turn the policy into a test matrix

Before writing JUnit tests, write down an expected matrix covering both allowed and denied cases. The matrix below matches the sample policy in section 2:

| Request | Caller | CSRF | Expected |
| --- | --- | --- | --- |
| `GET /api/public/ping` | Anonymous | Not needed | `200` |
| `GET /api/orders` | Anonymous | Not needed | `401` |
| `GET /api/orders` | `CUSTOMER` | Not needed | `200` |
| `POST /api/orders` | `CUSTOMER` | Valid | `201` |
| `POST /api/orders` | `ADMIN` | Valid | `403` |
| `POST /internal/orders/reindex` | `CUSTOMER` | Valid | `403` |
| `POST /internal/orders/reindex` | `ADMIN` | Valid | `202` |
| `POST /internal/orders/reindex` | `ADMIN` | Missing | `403` |
| `GET /api/orders/export` | `ADMIN` | Not needed | `403` |
| `POST /api/public/ping` | `ADMIN` | Valid | `403` |

The last two rows are critical: they test the **default deny rule** and **HTTP method restrictions**. A test asserting only that `GET /api/public/ping` returns `200` will not catch an accidental `requestMatchers("/api/public/**").permitAll()`.

When replacing HTTP Basic with form login, adjust the anonymous `401` oracle according to the entry point. The `403` expectations for authenticated users still reflect the authorization deny policy.

## 4. Write JUnit tests verifying real HTTP through Spring Security

Use `@SpringBootTest` to load the application's security configuration and `@AutoConfigureMockMvc` to run requests through servlet filters. You need the Spring Security test dependency (such as `spring-security-test`), JUnit 5, and Spring Boot Test. The snippet below is runnable once `ShopApplication` and the controller from section 2 are on the classpath.

```java
package example.shop;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
// Spring Boot 3.x:
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(classes = ShopApplication.class)
@AutoConfigureMockMvc
class DefaultAccessPolicyIT {

    @Autowired MockMvc mvc;

    @Test
    void onlyTheDeclaredPublicGetIsOpenToAnonymousUsers() throws Exception {
        mvc.perform(get("/api/public/ping"))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousUsersCannotReadOrders() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void customerCanReadAndCreateAnOrder() throws Exception {
        mvc.perform(get("/api/orders")
                .with(user("alice").roles("CUSTOMER")))
            .andExpect(status().isOk());

        mvc.perform(post("/api/orders")
                .with(user("alice").roles("CUSTOMER"))
                .with(csrf()))
            .andExpect(status().isCreated());
    }

    @Test
    void customerCannotStartAdminMaintenance() throws Exception {
        mvc.perform(post("/internal/orders/reindex")
                .with(user("alice").roles("CUSTOMER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReindexButCannotCreateCustomerOrders() throws Exception {
        mvc.perform(post("/internal/orders/reindex")
                .with(user("ops").roles("ADMIN"))
                .with(csrf()))
            .andExpect(status().isAccepted());

        mvc.perform(post("/api/orders")
                .with(user("ops").roles("ADMIN"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

`user("alice").roles("CUSTOMER")` injects a test principal into the request; it **does not verify real passwords**. The tests above verify filter traversal and authorization rules. To verify real login, HTTP Basic, or JWT flows, add dedicated tests exercising the production authentication mechanism with test-context-managed users/tokens.

Version note: Spring Boot **4.x** moves `AutoConfigureMockMvc` to `org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc` and requires the corresponding Web MVC test dependency; the remaining examples retain their meaning. Keep `@AutoConfigureMockMvc`'s default filter application; never set `addFilters = false` in security-gate test suites.

## 5. Intentionally send POST with missing or invalid CSRF tokens

If the application uses cookies/sessions or browser-exposed authentication, CSRF is a separate protection layer from authorization. Holding `ADMIN` is not enough to invoke `POST` when the CSRF token is absent or invalid. Place these tests inside `DefaultAccessPolicyIT` from section 4:

```java
@Test
void adminWithoutCsrfTokenIsStillRejected() throws Exception {
    mvc.perform(post("/internal/orders/reindex")
            .with(user("ops").roles("ADMIN")))
        .andExpect(status().isForbidden());
}

@Test
void invalidCsrfTokenIsRejected() throws Exception {
    mvc.perform(post("/internal/orders/reindex")
            .with(user("ops").roles("ADMIN"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Never conclude from a `POST` test returning `403` that authorization works: it is very possible **only CSRF blocked it**. That is why role checks in section 4 deliberately include `with(csrf())`, whereas the two tests here deliberately omit or corrupt the token.

If an API is strictly stateless and the project intentionally disables CSRF because it uses Bearer tokens not auto-sent by browsers, document the threat model and replace this check with appropriate protections; never copy `csrf.disable()` from another example just to make tests green.

## 6. Lock down undeclared routes with regression tests

When a new module adds controllers or changes URLs, a common bug is an overly broad wildcard matcher such as `"/api/**"` with `permitAll()`. Write negative tests including "nonexistent" endpoints to enforce the rule that every new route must undergo policy review.

Add to `DefaultAccessPolicyIT`:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(strings = {
    "/api/orders/export",
    "/api/admin/overview",
    "/internal/orders/debug"
})
void unlistedGetRoutesStayDeniedEvenToAdmin(String path) throws Exception {
    mvc.perform(get(path).with(user("ops").roles("ADMIN")))
        .andExpect(status().isForbidden());
}

@Test
void publicGetDoesNotMakeOtherMethodsPublic() throws Exception {
    mvc.perform(post("/api/public/ping")
            .with(user("ops").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

Put the two `org.junit.jupiter.params.*` imports with the other imports at the top of the Java class when integrating. In this fixture, `403` comes from `denyAll` **before** MVC even checks whether a controller handles the URL. If the filter is removed, nonexistent routes typically return `404/405`, failing the test and warning that the security gate changed.

When a new endpoint is genuinely implemented, update the matrix per business requirements: add the minimal matcher, test an authorized role, and test at least one **unauthorized** group. Never delete a negative test simply because a route starts existing; convert it into an authorization test with explicit expectations.

## 7. Block loopholes from test profiles and bypassed servlet filters

A correct production configuration can still be mis-tested if the test context fails to load `SecurityFilterChain`. Check the following across the project:

- Never annotate core security configuration with `@Profile("!test")` when tests run with `@ActiveProfiles("test")`.
- Never use `@AutoConfigureMockMvc(addFilters = false)` or `MockMvcBuilders.standaloneSetup(controller)` in suites verifying full filter-chain policies.
- Never register a fake `SecurityFilterChain` bean with `anyRequest().permitAll()` in test configs. If tests need to mock external services, mock **dependent services**, not authorization policies.
- If multiple `SecurityFilterChain` beans exist with `@Order` and `securityMatcher(...)`, test requests across **every scope**; a higher-priority chain might intercept requests before the default policy.

You can add an assertion checking that the infrastructure bean exists in the test context:

```java
@Autowired
org.springframework.context.ApplicationContext applicationContext;

@Test
void securityFilterChainIsRegistered() {
    org.assertj.core.api.Assertions.assertThat(
        applicationContext.containsBean("springSecurityFilterChain")
    ).isTrue();
}
```

The bean assertion is a supplementary check; the anonymous HTTP tests in section 4 remain stronger proof that the filter **is actually applied** to specific routes. For Spring Security method security (`@PreAuthorize`), enable the real method security configuration and add dedicated service tests; a filter chain alone cannot stop direct Java calls from other modules.

## 8. Place security tests in the right spot in Spring Modulith

`ApplicationModules` checks static inter-module dependencies. Run it as a standalone JUnit test to prevent a new module from accessing forbidden `internal` packages or forming dependency cycles:

```java
package example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundariesTest {

    @Test
    void moduleDependenciesFollowTheArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

By contrast, `@ApplicationModuleTest` defaults to bootstrapping **only the module containing the test** (`STANDALONE`); it can also choose `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`. It is great for testing services, repositories, and events inside `orders`, yet it may **not load** security configurations located in a `security` module. Therefore:

- Use `@SpringBootTest` + `@AutoConfigureMockMvc` for the application's final HTTP access gate suite.
- Use `@ApplicationModuleTest` for module-scoped business scenarios, and use it for HTTP security testing only if you have verified the production chain is fully loaded.
- Run `ApplicationModules.of(...).verify()` separately to protect architectural boundaries; a passing `verify()` **says nothing** about whether routes were left open publicly.

If a module publishes a domain event after a valid request, you can test the event with `Scenario` in module tests, while HTTP permissions must still be verified from the start of the request in a context with Security filters active. They are two distinct invariants.

## 9. Control Actuator and multiple filter chains

Spring Boot Actuator exposes management routes outside business controllers. Once an application defines its own `SecurityFilterChain`, do not assume default Actuator security rules still protect things as intended. When Actuator shares **the same servlet context**, add specialized matchers **before** `anyRequest().denyAll()`:

```java
// Inside authorizeHttpRequests(...) of an application with Actuator:
.requestMatchers(EndpointRequest.to("health")).permitAll()
.requestMatchers(EndpointRequest.toAnyEndpoint()).hasRole("OPS")
// Listed business routes...
.anyRequest().denyAll()
```

Import `org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest` when the Actuator module is on the classpath. Every endpoint also depends on exposure configuration: an unexposed route cannot be treated as an active management endpoint. If `health` contains sensitive details, configure an appropriate health-details visibility policy rather than relying solely on `permitAll()`.

The management matrix should verify at minimum: `health` is accessible per policy; **exposed** management endpoints like `metrics`/`env` reject anonymous users and callers lacking `OPS`; `OPS` users reach only intended endpoints. When `management.server.port` differs from the application port, `MockMvc` on the application context may not reach the management context: test HTTP against the **real management port** in an integration test running a random server port or a dedicated management-context test.

## 10. Lock in CI quality gates and verify tests catch bugs

In the pipeline, run the access-policy suite alongside `ModuleBoundariesTest` on every change to controllers, security configs, module declarations, or Spring dependencies. With Gradle/Maven, the command can be `./gradlew test` or `./mvnw test` depending on your project's build; there is no need to wait until deployment to catch an accidentally opened route.

A quality gate passes muster when:

1. Tests prove at least one public route **is allowed**, one login-required route **blocks anonymous callers**, a wrong role **gets 403**, and the right role **succeeds**.
2. `POST` tests cover both valid CSRF tokens and missing/invalid tokens when the app requires CSRF.
3. Negative tests cover **unpermitted** routes or HTTP methods and exposed management endpoints.
4. Production `SecurityFilterChain` is used; no test profile automatically opens access and no filters are disabled in `MockMvc`.
5. `ApplicationModules.verify()` passes, while tests do not treat its result as a substitute for HTTP authorization.

Perform a **controlled mutation check on a temporary branch**: change `anyRequest().denyAll()` to `permitAll()` and re-run the suite. The unlisted-route tests in section 6 must fail. Revert the change immediately after observing the result. If all tests remain green, the suite is not yet protecting the goal that "default configurations do not open permissions."

**Practical scenario:** the `orders` team adds `GET /api/orders/export` and forgets to update the access policy. With `denyAll` configured, requests are rejected until the team defines valid roles and adds tests for both allowed and denied cases. That keeps new endpoints from becoming public APIs just because they were deployed.

**Reference documentation:** [Spring Security – MockMvc setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html), [Spring Security – CSRF tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html), [Spring Modulith – Integration Testing](https://docs.spring.io/spring-modulith/reference/testing.html), [Spring Modulith – Verification](https://docs.spring.io/spring-modulith/reference/verification.html).
