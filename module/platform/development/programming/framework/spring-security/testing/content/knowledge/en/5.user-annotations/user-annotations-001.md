# `@WithMockUser` on Methods and Test Classes

## 1. Objectives and Scope

When testing Spring Security, many scenarios need to answer a specific question: **is an authenticated user with a given set of permissions allowed to invoke this feature?** Running a real login flow for every test case makes tests verbose, hard to isolate, and dependent on a database or identity provider. `@WithMockUser`, part of the `spring-security-test` library, creates an authenticated user in the test's security context, allowing you to focus on verifying **authorization**.

In the **SPRING_SECURITY_TESTING** module, this technique is foundational for verifying HTTP endpoints in Servlet applications with `MockMvc` and in Reactive applications with `WebTestClient`. This lesson focuses on two annotation placement positions: **on individual test methods** and **on test classes**; it also explains how configuration is inherited, overridden, and used in allowed/denied test cases.

After this lesson, you will be able to:

- Create a mock identity with `@WithMockUser` without sending login credentials.
- Choose whether to scope it to a single method or an entire test class.
- Distinguish between `roles` and `authorities` to accurately test `hasRole`/`hasAuthority` rules.
- Write meaningful `200`/`204`, `401`, and `403` test cases while avoiding confusing CSRF failures with authorization failures.
- Know when to switch to testing JWT, OAuth2/OIDC, or the actual authentication process.

## 2. What Does `@WithMockUser` Actually Do?

`@WithMockUser` is processed by the Spring Test infrastructure and `WithSecurityContextTestExecutionListener`. Before the test executes, the listener creates a `SecurityContext` containing an `Authentication` marked as authenticated. With this annotation, the authentication object is typically a `UsernamePasswordAuthenticationToken`; the principal is an `org.springframework.security.core.userdetails.User` created for the test.

Example:

```java
@Test
@WithMockUser(username = "linh", roles = "READER")
void contextContainsReader() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getName()).isEqualTo("linh");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("ROLE_READER");
}
```

The relevant types and methods in the example are Spring Security's `Authentication`, `GrantedAuthority`, `SecurityContextHolder`, and AssertJ's `assertThat`. For the annotation to take effect, the test must run with the Spring Test infrastructure, such as `@SpringBootTest`, `@WebMvcTest`, `@WebFluxTest`, or `@ExtendWith(SpringExtension.class)` with appropriate configuration.

An important distinction: **this is a pre-built user for testing**. The annotation does not call `UserDetailsService`, does not verify a password, does not exchange tokens with an OAuth2 provider, and does not prove that the login mechanism works. It is appropriate when what needs to be verified is the application's behavior *after* an identity and access permissions are already present.

### Attributes to Remember

| Declaration | Meaning | Typical Result |
| --- | --- | --- |
| `@WithMockUser` | Uses default values | Username `user`, mock password `password`, authority `ROLE_USER` |
| `@WithMockUser("mai")` | Sets username via `value` | `authentication.getName()` is `mai` |
| `@WithMockUser(username = "mai")` | Sets username using explicit attribute | Equivalent to `value = "mai"` |
| `@WithMockUser(roles = "ADMIN")` | Declares role, automatically adds `ROLE_` prefix | Authority `ROLE_ADMIN` |
| `@WithMockUser(roles = {"READER", "EDITOR"})` | Declares multiple roles | `ROLE_READER`, `ROLE_EDITOR` |
| `@WithMockUser(authorities = "document:read")` | Declares authority directly | Exact authority `document:read` |
| `@WithMockUser(password = "test-password")` | Sets password on the mock principal | No password authentication is performed |

Two easy-to-confuse rules:

1. With `roles`, write `"ADMIN"`, **not** `"ROLE_ADMIN"`; Spring Security adds `ROLE_` and rejects role names that already carry that prefix.
2. When `authorities` is specified, Spring uses the explicit authority list instead of converting `roles` into authorities. For example, `authorities = "ADMIN"` **does not** satisfy `hasRole("ADMIN")` because that rule typically looks for `ROLE_ADMIN`.

```java
@WithMockUser(roles = "ADMIN")
// Matches: .hasRole("ADMIN") or @PreAuthorize("hasRole('ADMIN')")

@WithMockUser(authorities = "document:publish")
// Matches: .hasAuthority("document:publish")
// or @PreAuthorize("hasAuthority('document:publish')")
```

## 3. Placing the Annotation on Test Methods

When each test case needs a different identity, placing `@WithMockUser` directly on `@Test` makes it clear to readers **who is calling** and **what permissions are granted**. This information applies only to that corresponding test case; Spring Test clears the `SecurityContext` when it finishes to prevent leaking into other tests.

```java
@Test
@WithMockUser(username = "an", roles = "READER")
void readerCanViewDocument() throws Exception {
    mockMvc.perform(get("/documents/42"))
            .andExpect(status().isOk());
}

@Test
@WithMockUser(username = "binh", roles = "ADMIN")
void adminCanPublishDocument() throws Exception {
    mockMvc.perform(post("/documents/42/publish").with(csrf()))
            .andExpect(status().isNoContent());
}
```

The snippet above assumes the application has two endpoints and a matching `SecurityFilterChain` configuration: `GET /documents/{id}` for `READER`, and `POST /documents/{id}/publish` for `ADMIN`. To see the full configuration and the results of denied test cases, refer to the end-to-end example in Section 5.

## 4. Placing the Annotation on Test Classes

If most methods share a default user, you can place `@WithMockUser` directly on the class. Each method receives the corresponding security context **when executed**; the tests do not share a single real login session.

```java
@WithMockUser(username = "linh", roles = "READER")
class DocumentAccessTest {

    @Test
    void readerCanView() {
        // Uses user linh with authority ROLE_READER.
    }

    @Test
    @WithMockUser(username = "quynh", roles = "ADMIN")
    void adminCanPublish() {
        // Method-level annotation overrides the class-level annotation.
    }

    @Test
    @WithAnonymousUser
    void guestCannotView() {
        // Overrides with an anonymous user context.
    }
}
```

The identity selection rules are:

| On Class | On Method | Identity Used for Method |
| --- | --- | --- |
| `@WithMockUser(roles = "READER")` | No method-level annotation | Class-level `READER` user |
| `@WithMockUser(roles = "READER")` | `@WithMockUser(roles = "ADMIN")` | Method-level `ADMIN` user |
| `@WithMockUser(roles = "READER")` | `@WithAnonymousUser` | Anonymous user |
| No class-level annotation | `@WithMockUser(roles = "ADMIN")` | Method-level `ADMIN` user |

The key point is that **a method-level annotation replaces the class configuration**, rather than accumulating roles. For example, a method declaring `roles = "ADMIN"` receives only `ROLE_ADMIN` from that annotation, and does not inherit `ROLE_READER` from the class. If you want both, declare `roles = {"READER", "ADMIN"}` explicitly.

In a class with a default `@WithMockUser`, simply omitting the annotation from a method **cannot** create an unauthenticated test case. Use `@WithAnonymousUser` for negative cases, or separate unauthenticated tests into a class without `@WithMockUser`.

## 5. Complete Example: Verifying HTTP Authorization with `MockMvc`

Suppose the business requirement is: users with the `READER` role can read documents; only `ADMIN` can publish documents; unauthenticated guests cannot read. We need to verify both the **actual HTTP status** and the related protection layers, rather than only checking a service call.

### 5.1. Test Dependencies

A Spring Boot project using Spring MVC, Spring Security, JUnit 5, and `MockMvc` requires the Spring Security testing library. Example with Gradle (letting Spring Boot manage versions):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

With Maven, add `org.springframework.security:spring-security-test` with `scope` set to `test` to a project that already includes the corresponding starters. The web starter artifact name may vary across Spring Boot generations, but the `spring-security-test` coordinates remain the core part of the example.

### 5.2. Endpoints and Security Rules

The snippets below assume the controller class, security configuration class, and test class belong to the same package in a Spring Boot project. They can be split into Java files named after each class; standard `import` statements are listed in each block.

```java
// DocumentController.java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/documents")
class DocumentController {

    @GetMapping("/{id}")
    String getDocument(@PathVariable long id) {
        return "document-" + id;
    }

    @PostMapping("/{id}/publish")
    ResponseEntity<Void> publishDocument(@PathVariable long id) {
        return ResponseEntity.noContent().build();
    }
}
```

```java
// DocumentSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain documentFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/documents/{id}")
                    .hasAnyRole("READER", "ADMIN")
                .requestMatchers(HttpMethod.POST, "/documents/{id}/publish")
                    .hasRole("ADMIN")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        // Do not disable CSRF: POST must include a valid CSRF token.
        return http.build();
    }
}
```

Here the `GET` method allows both `READER` and `ADMIN`; the `POST` method allows only `ADMIN`. `httpBasic()` enables returning `401 Unauthorized` when an unauthenticated client requests a protected resource. If the application uses another authentication mechanism, such as form login, the response for an unauthenticated client might be a redirect instead of `401`.

### 5.3. Class-Level Authorization Testing and Method-Level Overrides

```java
// DocumentControllerSecurityTest.java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(DocumentController.class)
@Import(DocumentSecurityConfig.class)
@WithMockUser(username = "reader01", roles = "READER")
class DocumentControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void readerCanGetDocument_usingClassAnnotation() throws Exception {
        mockMvc.perform(get("/documents/42"))
                .andExpect(status().isOk())
                .andExpect(content().string("document-42"))
                .andExpect(authenticated().withUsername("reader01"));
    }

    @Test
    void readerCannotPublish_evenWithValidCsrf() throws Exception {
        mockMvc.perform(post("/documents/42/publish").with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "admin01", roles = "ADMIN")
    void adminCanPublish_usingMethodOverride() throws Exception {
        mockMvc.perform(post("/documents/42/publish").with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    @WithAnonymousUser
    void anonymousCannotGetDocument() throws Exception {
        mockMvc.perform(get("/documents/42"))
                .andExpect(status().isUnauthorized());
    }
}
```

`@WebMvcTest` creates the MVC test slice context, `@Import(DocumentSecurityConfig.class)` loads the HTTP policy under test, and `MockMvc` executes requests through the Spring Security-integrated filter chain. Placing `@WithMockUser` on the class applies to the first two tests; the annotations on the latter two methods override it to simulate an administrator and an anonymous guest.

| Test Case | Effective Identity | Action | Expected Result |
| --- | --- | --- | --- |
| `readerCanGetDocument` | `reader01`, `ROLE_READER` | `GET /documents/42` | `200 OK` and document content |
| `readerCannotPublish` | `reader01`, `ROLE_READER` | `POST /documents/42/publish` with CSRF | `403 Forbidden` |
| `adminCanPublish` | `admin01`, `ROLE_ADMIN` | `POST /documents/42/publish` with CSRF | `204 No Content` |
| `anonymousCannotGetDocument` | Anonymous | `GET /documents/42` | `401 Unauthorized` in this HTTP Basic configuration |

**Why must `.with(csrf())` be called in the two POST cases?** When CSRF is enabled, a POST request missing a token can be rejected with `403` **before** role checking shows the intended behavior. In `readerCannotPublish`, providing a valid CSRF token makes the `403` result meaningful for authorization. In `adminCanPublish`, valid CSRF is part of the requirement for the request to succeed. `@WithMockUser` **does not automatically generate a CSRF token**.

If a test configuration bypasses security filters (for example, disabling filters in `MockMvc`) or uses a `SecurityFilterChain` different from production, the results can be misleading. Make sure the policy you intend to test is actually loaded and processed during the request.

## 6. `SecurityContext` Setup Order and Test Lifecycle

By default, `@WithMockUser` sets up the `SecurityContext` at `TEST_METHOD`, meaning before Spring Test runs the test method. With JUnit 5 and `SpringExtension`, this typically allows reading the context in `@BeforeEach`. If you want to defer setup until right before the `@Test` body begins, use `setupBefore = TestExecutionEvent.TEST_EXECUTION`:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;

@Test
@WithMockUser(
        username = "admin01",
        roles = "ADMIN",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void testWithContextSetJustBeforeExecution() {
    // SecurityContext is set up after the @BeforeEach phase.
}
```

Stick with the default in most situations. Only change `setupBefore` when fixture setup logic has a specific requirement regarding when the user appears. If the code under test switches to another thread, the `ThreadLocal`-based `SecurityContext` is not guaranteed to propagate automatically to that thread; configure an appropriate context propagation strategy instead of assuming the annotation applies across all asynchronous threads.

## 7. Relation to `WebTestClient` in Reactive Applications

With Spring WebFlux, `@WithMockUser` can still be placed on methods or classes. The `spring-security-test` infrastructure works with `ReactorContextTestExecutionListener` to place the test identity into the Reactor Context, where Spring Security Reactive retrieves authentication information. When testing HTTP with `WebTestClient`, configure the client and the Reactive security chain so requests actually pass through the protection mechanism.

```java
@WebFluxTest(ReactiveDocumentController.class)
@Import(ReactiveDocumentSecurityConfig.class)
@WithMockUser(roles = "READER")
class ReactiveDocumentSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void readerCanViewDocument() {
        webTestClient.get().uri("/documents/42")
                .exchange()
                .expectStatus().isOk();
    }
}
```

This is a **test structure sketch**: `ReactiveDocumentController` and `ReactiveDocumentSecurityConfig` are the application's WebFlux classes, which must be defined with an appropriate `SecurityWebFilterChain`. When you need multiple identities within **the same test method**, you can replace or supplement it with a `WebTestClient` request mutator, such as `mutateWith(mockUser("admin01").roles("ADMIN"))` in an environment configured with `springSecurity()`.

The difference lies in how Spring Security carries the context across execution flows (Servlet `SecurityContextHolder` vs. Reactor Context). The rules for placing `@WithMockUser` on classes, overriding on methods, distinguishing `roles`/`authorities`, and the limits of mocking identities remain the same.

## 8. When Do You Need Another Tool?

| Testing Goal | Recommended Tool | Reason |
| --- | --- | --- |
| One mock user for most tests in a class | `@WithMockUser` on class | Reduces duplication and allows per-method overrides |
| Each test has a different identity | `@WithMockUser` on method | Authorization intent is clear right at the test |
| Testing unauthenticated access in a class with a default user | `@WithAnonymousUser` on method | Overrides the class-level identity |
| Creating a user via the test context's real `UserDetailsService` | `@WithUserDetails` | Uses user details loaded from the service |
| Custom principal type or permissions | `@WithSecurityContext` | Builds a custom security context matching the application's model |
| Each `MockMvc` request needs its own user | `.with(user("name").roles("ADMIN"))` | Configured per request |
| Verifying JWT/OAuth2/OIDC endpoints with mock tokens or principals | `.with(jwt())`, `.with(oauth2Login())`, `.with(oidcLogin())` with appropriate setup | Simulates the authentication style the application uses |
| Testing login, password verification, JWT signatures, issuer/audience, or OIDC handshake | Dedicated integration tests with the corresponding authenticator | `@WithMockUser` does not execute those authentication steps |

**Do not use `@WithMockUser` as proof that JWT or real login is valid.** An endpoint allowing access with a mocked principal only proves the authorization outcome in that context; it does not prove token parsing, signature verification, claim-to-authority mapping, or the system's token error handling.

## 9. Common Mistakes and Self-Check

1. **Setting `roles = "ROLE_ADMIN"`**: omit the prefix and use `roles = "ADMIN"`; or declare `authorities = "ROLE_ADMIN"` if you need an explicit authority.
2. **Using `authorities = "ADMIN"` and expecting `hasRole("ADMIN")` to succeed**: `hasRole` looks for `ROLE_ADMIN` by default, whereas `authorities` does not add a prefix automatically.
3. **Assuming class and method annotations combine permissions**: method annotations override the class; list all required roles in the method annotation.
4. **Anonymous guest test case still appears authenticated**: when the class has `@WithMockUser`, override the method with `@WithAnonymousUser`.
5. **Admin POST returns `403`**: check CSRF first, then roles and matcher configuration; requests need `.with(csrf())` if CSRF is enabled.
6. **Test returns `200` despite broken security configuration**: verify that `SecurityFilterChain`/`SecurityWebFilterChain` is loaded and that security filters actually run in `MockMvc`/`WebTestClient`.
7. **Using `@WithMockUser` when expecting an OAuth2 or JWT principal**: the annotation creates a standard `User` principal, so code requiring `Jwt` or `OidcUser` may fail or mismatch. Choose mock JWT/OAuth2/OIDC or a custom security context instead.
8. **Annotation has no effect in a plain JUnit test**: add Spring Test integration and the required listener, typically via a test slice or `SpringExtension`.

## 10. Practice Exercise

Given an API with the policy: `GET /reports/{id}` for `ANALYST` or `ADMIN`; `DELETE /reports/{id}` only for `ADMIN`; CSRF required when using HTTP DELETE. Create a test class with `@WithMockUser(username = "analyst01", roles = "ANALYST")` and write four test cases:

1. Analyst reads a report: expect `200`.
2. Analyst deletes a report with a valid CSRF token: expect `403` due to missing role.
3. Override at the method level with `@WithMockUser(roles = "ADMIN")` to delete with CSRF: expect a success response according to the API contract.
4. Override with `@WithAnonymousUser` and call `GET`: verify the unauthenticated response according to the application's login mechanism.

Then replace the `ANALYST` role with `authorities = "ANALYST"` in one test case and explain why `hasRole("ANALYST")` no longer matches. This is a direct check to confirm you distinguish **role name**, **actual authority**, **annotation scope**, and the **HTTP layer**.

### Takeaway

`@WithMockUser` creates an *authenticated* identity for authorization testing; place it on a class for shared defaults, or on a method to specify or override. `roles` generates authorities prefixed with `ROLE_`, whereas `authorities` uses the declared values verbatim. To conclude that an endpoint is properly protected, verify both allowed and denied cases through the test context's real security chain, while keeping authorization separate from CSRF and token/login authentication.
