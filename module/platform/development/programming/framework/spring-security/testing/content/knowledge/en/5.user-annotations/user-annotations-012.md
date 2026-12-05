# Composed Annotations to Reuse a Test Identity

## 1. Why Create Composed Annotations?

In a module with many security tests, the same identities appear over and over again: a report reader, an administrator, a support agent, or an unauthenticated guest. If every test method repeats `@WithMockUser(username = "...", roles = "...")`, tests become verbose and easily drift out of sync when permission names or data conventions change.

Spring Security Test supports **composed annotations** by placing `@WithMockUser` on a project-defined annotation. The new annotation becomes a named test persona, such as `@WithReportReader` or `@WithReportAdmin`. When needed, `@AliasFor` can expose specific attributes like `username` for test authors to customize.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications; learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied test cases.

After this lesson, you will be able to:

- Create a composed annotation from `@WithMockUser` to reuse a test identity.
- Use `@AliasFor` to allow customizing `username` while keeping default roles.
- Place composed annotations at class or method level and understand override rules.
- Combine shared personas with `@WithAnonymousUser` or other personas.
- Distinguish composed annotations from `@WithUserDetails`, request post-processors, and `@WithSecurityContext`.
- Reuse the same persona in Servlet and Reactive tests when the test context is properly configured.

## 2. What Is a Composed Annotation?

In Spring, one annotation can be placed on another annotation to form a **meta-annotation**. Spring Test discovers security annotations through merged-annotation support, so a custom annotation can carry `@WithMockUser` and be processed as a security context configuration source.

Minimal example:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithMockUser(username = "report-reader", roles = "READER")
public @interface WithReportReader {
}
```

Once the annotation is defined, tests can write:

```java
@Test
@WithReportReader
void readerCanOpenReport() {
    // Has identity report-reader and authority ROLE_READER.
}
```

Compared to repeating `@WithMockUser`, the name `@WithReportReader` expresses the test's business role directly. If the persona's username or role convention changes, you update it in one place.

### Required and Optional Metadata

| Annotation | Role |
| --- | --- |
| `@Retention(RetentionPolicy.RUNTIME)` | Retains the annotation at runtime so Spring Test can read it |
| `@Target({METHOD, TYPE})` | Allows placement on test methods and test classes |
| `@WithMockUser(...)` | Configures the composed identity and authorities |
| `@Documented` | Includes the annotation in generated API documentation |
| `@Inherited` | Allows class-level annotations to be inherited via Java annotation mechanics |

`@Documented` and `@Inherited` are not required for meta-annotations to work. Add `@Inherited` when a project wants to state clearly that a superclass annotation may be inherited; still verify how Spring Test looks up annotations across your actual test class hierarchy.

## 3. Creating a Shared Persona for Report Readers

A composed annotation can fix both username and role:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.test.context.support.WithMockUser;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithMockUser(
    username = "report-reader",
    roles = "READER"
)
public @interface WithReportReader {
}
```

With this annotation:

```java
@Test
@WithReportReader
void readerHasExpectedAuthority() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(authentication.getName()).isEqualTo("report-reader");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("ROLE_READER");
}
```

`roles = "READER"` generates authority `ROLE_READER` following `@WithMockUser`'s default convention. A composed annotation does not create a new principal type; the principal remains Spring Security's `org.springframework.security.core.userdetails.User`.

An administrator persona can be defined similarly:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithMockUser(
    username = "report-admin",
    roles = "ADMIN"
)
public @interface WithReportAdmin {
}
```

Thus, tests using `@WithReportReader` or `@WithReportAdmin` clearly express the business identity without repeating usernames or roles.

## 4. Exposing the `username` Attribute with `@AliasFor`

Sometimes you want to share a role while letting each test specify a different username. `@AliasFor` maps an attribute on the composed annotation to an attribute on the meta-annotation.

```java
import org.springframework.core.annotation.AliasFor;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithMockUser(roles = "READER")
public @interface WithReportReader {

    @AliasFor(annotation = WithMockUser.class, attribute = "username")
    String username() default "";
}
```

Here `username` on the composed annotation aliases `username` on `@WithMockUser`. The empty default matches the meta-annotation attribute's default; if no username is passed, `@WithMockUser` applies its default behavior. When a specific name is needed:

```java
@Test
@WithReportReader(username = "mai")
void maiCanReadReport() {
    // username = mai, authority ROLE_READER.
}
```

An important note: `@AliasFor` must specify the exact target annotation and attribute name; aliases and default values must remain consistent with the meta-annotation. If no attribute customization is needed, stick to the simpler fixed annotation from the previous section to reduce complexity.

### Do Not Expose Aliases for Every Attribute

Expose only attributes that are meaningful to test authors. For instance, a `WithReportReader` persona should keep the `READER` role fixed so it does not turn into a confusing general-purpose annotation. If another role is needed, create a separate persona or use another composed annotation.

If a composed annotation places `roles = "READER"` on `@WithMockUser`, do not simultaneously expose arbitrary `authorities` without clearly defining how they interact. When `authorities` is non-empty, it takes precedence over `roles`; readers might think the annotation still carries `ROLE_READER` while the test actually replaced it with another authority.

## 5. Placing Composed Annotations on Classes and Methods

A composed annotation can be placed on a class to serve as the default persona for the entire test suite:

```java
@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfig.class)
@WithReportReader
class ReportControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void readerCanRead() throws Exception {
        mockMvc.perform(get("/reports"))
                .andExpect(status().isOk());
    }

    @Test
    @WithReportAdmin
    void adminCanApprove() throws Exception {
        mockMvc.perform(post("/reports/approve").with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    @WithAnonymousUser
    void guestCannotReadPrivateReport() throws Exception {
        mockMvc.perform(get("/reports"))
                .andExpect(status().isUnauthorized());
    }
}
```

The rules match standard security annotations:

- Methods without their own security annotation use the class-level persona.
- A method-level annotation overrides the class-level persona.
- `@WithReportAdmin` creates an admin user for that specific method.
- `@WithAnonymousUser` replaces the default reader with anonymous authentication.
- Identities do not accumulate. The admin method does not automatically retain `ROLE_READER` from the class.

| Class Annotation | Method Annotation | Effective Identity |
| --- | --- | --- |
| `@WithReportReader` | None | Report reader |
| `@WithReportReader` | `@WithReportAdmin` | Administrator |
| `@WithReportReader` | `@WithAnonymousUser` | Anonymous guest |
| `@WithReportReader` | `@WithReportReader(username = "mai")` | Reader with username `mai` |

If a single method carries multiple composed annotations that both configure the security context, do not assume Spring will merge them as desired. Pick one clear persona per test method.

## 6. Complete Example with `MockMvc`

Let's test two endpoints:

- `GET /reports`: requires `ROLE_READER`.
- `POST /reports/approve`: requires `ROLE_ADMIN` and valid CSRF.

### 6.1. Controller

```java
import org.springframework.security.core.Authentication;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/reports")
    String readReports() {
        return "reports";
    }

    @GetMapping("/reports/me")
    String currentUser(Authentication authentication) {
        return authentication.getName();
    }

    @PostMapping("/reports/approve")
    ResponseEntity<Void> approve() {
        return ResponseEntity.noContent().build();
    }
}
```

### 6.2. `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain reportFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/reports/me")
                    .hasRole("READER")
                .requestMatchers(HttpMethod.GET, "/reports")
                    .hasRole("READER")
                .requestMatchers(HttpMethod.POST, "/reports/approve")
                    .hasRole("ADMIN")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

CSRF remains enabled by default; POST requests need a valid token.

### 6.3. Composed Personas

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.core.annotation.AliasFor;
import org.springframework.security.test.context.support.WithMockUser;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithMockUser(roles = "READER")
public @interface WithReportReader {

    @AliasFor(annotation = WithMockUser.class, attribute = "username")
    String username() default "";
}
```

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithMockUser(username = "report-admin", roles = "ADMIN")
public @interface WithReportAdmin {
}
```

### 6.4. Tests

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfig.class)
@WithReportReader(username = "mai")
class ReportControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void classPersonaCanReadReport() throws Exception {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();
        assertThat(authentication.getName()).isEqualTo("mai");
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_READER");

        mockMvc.perform(get("/reports"))
                .andExpect(status().isOk())
                .andExpect(content().string("reports"));
    }

    @Test
    void aliasCanSupplyDifferentUsername() throws Exception {
        mockMvc.perform(get("/reports/me"))
                .andExpect(status().isOk())
                .andExpect(content().string("mai"));
    }

    @Test
    @WithReportAdmin
    void methodPersonaOverridesClassReader() throws Exception {
        mockMvc.perform(post("/reports/approve").with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    @WithAnonymousUser
    void anonymousPersonaOverridesClassReader() throws Exception {
        mockMvc.perform(get("/reports"))
                .andExpect(status().isUnauthorized());
    }
}
```

In the test above, `@WithReportReader(username = "mai")` on the class establishes the default identity. `methodPersonaOverridesClassReader` uses `@WithReportAdmin` so it receives `ROLE_ADMIN`, while the anonymous test uses `AnonymousAuthenticationToken`. The POST request includes `.with(csrf())` so success or denial reflects the role policy rather than a missing CSRF token.

### 6.5. Expected Results

| Test | Effective Persona | Request | Result |
| --- | --- | --- | --- |
| `classPersonaCanReadReport` | `mai / ROLE_READER` | `GET /reports` | `200 OK` |
| `aliasCanSupplyDifferentUsername` | `mai / ROLE_READER` | `GET /reports/me` | `200 OK` |
| `methodPersonaOverridesClassReader` | `report-admin / ROLE_ADMIN` | `POST /reports/approve` + CSRF | `204 No Content` |
| `anonymousPersonaOverridesClassReader` | Anonymous | `GET /reports` | `401 Unauthorized` with HTTP Basic |

If the application uses form login instead of HTTP Basic, unauthenticated guests may receive a `302` redirect. Set expectations according to the entry point of the actual configuration.

## 7. Creating Personas Based on `UserDetailsService`

A composed annotation does not have to use `@WithMockUser`. You can meta-annotate `@WithUserDetails` to reuse a service-loaded user:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithUserDetails(
    value = "report-reader",
    userDetailsServiceBeanName = "accountDetailsService"
)
public @interface WithStoredReportReader {
}
```

When using `@WithStoredReportReader`, Spring Test still calls `UserDetailsService.loadUserByUsername("report-reader")`. Therefore:

- The `accountDetailsService` bean must exist in the `ApplicationContext`.
- The username must exist before the annotation is processed.
- The principal and authorities are whatever the service returns.
- If fixtures are created in `@BeforeEach`, consider `setupBefore = TestExecutionEvent.TEST_EXECUTION` on the composed `@WithUserDetails`.

This creates a shared persona when you need a custom principal or application-managed user data. It does not check passwords through `AuthenticationManager`.

## 8. When Do You Need `@WithSecurityContext` Instead of a Meta-Annotation?

Meta-annotating `@WithMockUser` or `@WithUserDetails` covers most test personas. If an identity requires more complex data or construction, use `@WithSecurityContext`:

| Need | Choice |
| --- | --- |
| Fixed persona with only username and roles | Composed annotation from `@WithMockUser` |
| Persona with shared role yet customizable username | Meta-annotation + `@AliasFor` |
| Principal loaded by an application service | Composed annotation from `@WithUserDetails` |
| Principal carrying `tenantId`, `accountId`, and custom fields | `@WithSecurityContext` with a custom factory, or custom `UserDetails` |
| JWT principal | `jwt()`/`mockJwt()` or appropriate context factory |
| OAuth2/OIDC user | `oauth2Login()`/`oidcLogin()` or appropriate factory |
| Different identities per request in the same test | Request post-processor such as `user(...)` or `WebTestClient` configurer |

Do not write a custom factory if a simple meta-annotation already expresses the persona cleanly. A factory helps when you need to populate many fields, build a specialized authentication token, or combine data from multiple attributes.

## 9. Reusing Personas with `WebTestClient`

In WebFlux, composed annotations built on `@WithMockUser` can still be used in tests when Spring Security Test and the Reactor context are properly integrated. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@WebFluxTest(ReactiveReportController.class)
@Import(ReactiveReportSecurityConfig.class)
@WithReportReader
class ReactiveReportSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void readerCanFetchReport() {
        webTestClient.get()
                .uri("/reports")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    @WithReportAdmin
    void adminPersonaOverridesReader() {
        webTestClient
                .mutateWith(csrf())
                .post()
                .uri("/reports/approve")
                .exchange()
                .expectStatus().isNoContent();
    }
}
```

This is an illustrative skeleton: `ReactiveReportController` and `ReactiveReportSecurityConfig` must be supplied by the application, and the client needs Spring Security integration. The POST request adds valid CSRF so success reflects the `ADMIN` role rather than merely passing the CSRF filter. `csrf()` is provided by `SecurityMockServerConfigurers`.

A composed persona only sets up the security context; it does not configure `SecurityWebFilterChain` or turn a Servlet application into a Reactive one. When an endpoint needs a JWT, use `mockJwt()`; when OAuth2/OIDC is needed, choose the corresponding configurer.

## 10. Organizing Composed Annotations in a Project

As the number of personas grows, place them in a shared test package, for example:

```text
src/test/java/com/example/security/testsupport/
    WithReportReader.java
    WithReportAdmin.java
    WithSupportAgent.java
    WithStoredReportReader.java
```

Organization conventions:

- Start annotation names with `With` to indicate they establish a test identity/context.
- Name them after business roles, e.g., `WithReportReader`, rather than generic names like `WithUser1`.
- Keep the persona's roles and authorities stable and easy to recognize.
- Expose attributes via `@AliasFor` only when tests genuinely need customization.
- Use a shared test-support package if multiple test modules reuse them; avoid placing test-only annotations in production code.
- If a persona depends on a service or fixture, document the `ApplicationContext` and data requirements clearly.

Composed annotations are not a place to hide complex policies. When a persona name no longer clearly conveys its actual permissions, split the persona or write tests that express the conditions directly.

## 11. Common Mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Spring Test ignores composed annotation | Missing `@Retention(RUNTIME)` or misplaced meta-annotation | Check retention, target, and `@WithMockUser` |
| `@AliasFor` throws error when building merged annotation | Wrong target annotation, attribute name, or inconsistent default | Check alias against the target meta-annotation attribute |
| Persona has unexpected default username | Username not configured or alias not mapped | Check `value`/`username` on `@WithMockUser` |
| Wrong authorities | Meta-annotation sets different role or `authorities` overrides `roles` | Assert on the `GrantedAuthority` list |
| Test method still uses class-level persona | Method annotation not recognized or not a security annotation | Check meta-annotation and `@Target` |
| Admin method still denied | Admin persona missing needed role/authority or missing CSRF | Inspect context and request tokens |
| Anonymous test still receives reader permissions | Missing `@WithAnonymousUser` on the method | Add the overriding annotation |
| Composed annotation lacks custom principal | `@WithMockUser` still creates default `User` principal | Use `@WithUserDetails` or `@WithSecurityContext` |
| WebFlux test does not see context | Missing Reactive Security Test integration | Configure `WebTestClient` and Reactor Context |

When a test fails, check in order: whether the composed annotation was detected, whether alias attributes merged properly, what the actual authority list is, and whether the request traversed the necessary security chain/CSRF protection.

## 12. Practice Exercise

A reporting application has three personas:

- Reader: `ROLE_READER`.
- Approver: `ROLE_APPROVER`.
- Administrator: `ROLE_ADMIN`.

Endpoints:

- `GET /reports` requires `ROLE_READER`.
- `POST /reports/approve` requires `ROLE_APPROVER` and CSRF.
- `GET /admin/reports` requires `ROLE_ADMIN`.

Complete the following:

1. Create three composed annotations: `@WithReportReader`, `@WithReportApprover`, and `@WithReportAdmin`.
2. Support `@WithReportReader(username = "mai")` using `@AliasFor`; confirm the username changes while the role stays `READER`.
3. Place `@WithReportReader` on the class, then override one method with `@WithReportApprover`.
4. Add `@WithAnonymousUser` to a method and verify the anonymous identity replaces the class-level persona.
5. Inspect authorities in `SecurityContext` before sending requests.
6. Provide valid CSRF for POST requests to distinguish CSRF errors from missing-role errors.
7. Create a composed annotation from `@WithUserDetails` if the application requires a service-loaded principal.
8. Explain when to move to `@WithSecurityContext` instead of adding more attributes to a composed annotation.

**Self-check question:** If a class has `@WithReportReader` and a method has `@WithReportAdmin`, does that method have both `ROLE_READER` and `ROLE_ADMIN`? **No.** Method-level security annotations override the class-level identity; if both authorities are needed, declare both explicitly in one persona or an appropriate composed annotation.

## 13. Takeaway

Composed annotations let you name and reuse test personas by meta-annotating `@WithMockUser` or `@WithUserDetails`. Use `@AliasFor` when you need to expose an attribute such as `username`; keep defaults consistent with the meta-annotation. You can place a persona on a class and override it with another persona or `@WithAnonymousUser` at the method level. When complex principals or authentications are required, use `@WithSecurityContext` with a custom factory. Regardless of which composed annotation you use, inspect actual authorities and ensure requests pass through the right security chain on `MockMvc` or `WebTestClient`.
