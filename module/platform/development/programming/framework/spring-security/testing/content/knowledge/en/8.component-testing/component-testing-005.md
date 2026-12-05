# AuthorizationManager with Allowed and Denied Requests

## 1. Problem Statement: A Valid Login Can Still Be Denied

Suppose an application exposes a report-reading API `GET /api/reports/42` and a report-creation API `POST /api/reports/new`. Account `lan` logs in successfully but is only allowed to read reports; account `minh` has permission to create reports. A request that has passed **authentication** is not necessarily granted **authorization** to perform every operation.

In Spring Security, `AuthorizationManager` is the contract used to decide whether access to a protected object—an HTTP request, a method invocation, or another context—is allowed or denied. When writing tests, verify both **allowed** and **denied** branches, and distinguish missing-credential errors from insufficient-permission errors.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module targets real verification of authentication, authorization, and HTTP protection using `spring-security-test` for both Servlet and Reactive applications. Alongside testing `AuthorizationManager` directly, this lesson uses `MockMvc`, `WebTestClient`, `@WithMockUser`, and `SecurityContext`, and clarifies the scope of simulated JWT/OAuth2/OIDC helpers.

After this lesson, you will be able to:

- Distinguish identity authentication results from authorization decisions.
- Understand how `AuthorizationManager` receives `Authentication`, the protected object, and returns a decision.
- Write JUnit tests for `GrantedAuthority` permissions and `ROLE_ADMIN` roles, including missing-authority cases.
- Test HTTP rules declared with `authorizeHttpRequests(...)` via `MockMvc`, covering `401`, `403`, and CSRF.
- Recognize when `@WithMockUser` is the right tool and when real authentication via HTTP Basic/JWT must be verified.
- Differentiate authorization testing across Servlet, Reactive, and method security.

## 2. Authentication and Authorization Are Two Separate Steps

`AuthenticationManager`/`AuthenticationProvider` verifies **who the user is** and whether their credentials are valid. `AuthorizationManager` uses the known user information, authorities, and target resource to decide **whether the action is permitted**.

Examples:

| Identity and Permissions | Request | Expected Result |
| --- | --- | --- |
| Unauthenticated | `GET /api/reports/42` requiring login | Denied; with standard HTTP Basic returns `401 Unauthorized` |
| `lan` with `REPORT_READ` | `GET /api/reports/42` | Permitted, typically returning `200 OK` if the controller succeeds |
| `lan` with only `REPORT_READ` | `POST /api/reports/new` requiring `REPORT_WRITE` | Denied, typically returning `403 Forbidden` when authenticated |
| `minh` with `REPORT_WRITE` | `POST /api/reports/new` with valid CSRF if required | Permitted, e.g., returning `201 Created` |
| `lan` with `REPORT_READ` | `GET /api/admin/status` requiring role `ADMIN` | Denied, typically returning `403 Forbidden` |

`AuthorizationManager` only makes the allow/deny decision; **it does not produce HTTP status codes itself**. HTTP codes are produced when filters, `ExceptionTranslationFilter`, and `AuthenticationEntryPoint`/`AccessDeniedHandler` handle the security outcome. The final status also depends on the login mechanism and application setup: form login may redirect instead of returning `401`.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Security filters obtain or verify Authentication"]
    B --> C{"Suitable Authentication present?"}
    C --> D["AuthorizationManager receives Authentication and request"]
    D --> E{"Access rule allows?"}
    E -- "Yes" --> F["Forward to controller"]
    E -- "No" --> G["Throw / handle AccessDeniedException"]
    G --> H{"Caller not fully authenticated?"}
    H -- "Yes" --> I["AuthenticationEntryPoint: typically 401 for Basic"]
    H -- "No" --> J["AccessDeniedHandler: typically 403"]
    F --> K["Controller HTTP response"]
~~~

The diagram illustrates a typical HTTP flow. In practice, authentication/authorization filters, CSRF, and exception handlers have specific ordering. A request can be rejected before reaching `AuthorizationManager`, such as a `POST` missing CSRF when CSRF protection is active.

## 3. The AuthorizationManager Contract

`org.springframework.security.authorization.AuthorizationManager<T>` receives two inputs:

- `Supplier<Authentication>`: supplies the caller's `Authentication`; typically evaluated lazily only when needed.
- `T object`: the protected target, such as a Servlet `RequestAuthorizationContext` or a method invocation.

In modern Spring Security APIs, the decision method has the signature:

~~~java
AuthorizationResult authorize(
        Supplier<Authentication> authentication, T object);
~~~

The result can indicate `isGranted() == true` (allowed) or `false` (denied). Some Spring Security versions also have `check(...)` returning `AuthorizationDecision`; in newer versions, `check(...)` is deprecated in favor of `authorize(...)`. If working on a different project version, align with that version's API when compiling examples.

Some managers may also return `null` to abstain from making a decision. When combining multiple managers or implementing a custom manager, define explicitly how `null` is handled; never equate `null` with granted access.

The `verify(...)` method on `AuthorizationManager` enforces the decision and throws `AccessDeniedException` when denied. Thus you can test in two ways:

1. Call `authorize(...)` and assert `isGranted()`.
2. Call `verify(...)` and assert that no exception is thrown or that `AccessDeniedException` is thrown.

| Component | Role | What to Test |
| --- | --- | --- |
| `Authentication` | Principal and set of `GrantedAuthority` | Tests supply the right identity, authenticated state, and authorities |
| `AuthorizationManager<T>` | Makes access decisions for target type `T` | Correct decisions for both permitted and denied inputs |
| `AuthorityAuthorizationManager<T>` | Matches required authority/role | Exact authority passes; missing authority is denied |
| `RequestAuthorizationContext` | Wraps Servlet request and path variables if any | Tests provide the right request context |
| `SecurityFilterChain` | Applies rules to HTTP requests | Path, HTTP method, matcher ordering, response status |
| Method security | Protects calls to Spring bean methods | Proxy/interceptor enforces the right rule when calling the bean |

### How Do Roles Differ from Authorities?

Spring Security stores permissions as `GrantedAuthority.getAuthority()`. The rule `hasAuthority("REPORT_READ")` matches the exact string `REPORT_READ`. Under default configuration, `hasRole("ADMIN")` looks for the authority `ROLE_ADMIN`, and `@WithMockUser(roles = "ADMIN")` likewise creates `ROLE_ADMIN`.

Do not assume `hasAuthority("ADMIN")` is equivalent to `hasRole("ADMIN")`. Applications can also configure a custom role prefix; when they do, tests must match the configured policy.

## 4. Component Testing with AuthorityAuthorizationManager

To test the authorization decision alone, you do not need to start Spring Boot or an HTTP server. The following example uses JUnit Jupiter, AssertJ, and Spring Security classes. `MockHttpServletRequest` comes from Spring Test.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authorization.AuthorizationResult;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.web.access.intercept.RequestAuthorizationContext;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ReportAuthorizationManagerComponentTest {

    private final AuthorityAuthorizationManager<RequestAuthorizationContext>
            reportRead = AuthorityAuthorizationManager.hasAuthority(
                    "REPORT_READ");

    private final AuthorityAuthorizationManager<RequestAuthorizationContext>
            adminOnly = AuthorityAuthorizationManager.hasRole("ADMIN");

    private static Authentication user(String username, String... authorities) {
        return UsernamePasswordAuthenticationToken.authenticated(
                username,
                null,
                AuthorityUtils.createAuthorityList(authorities));
    }

    private static RequestAuthorizationContext request(String path) {
        return new RequestAuthorizationContext(
                new MockHttpServletRequest("GET", path));
    }

    @Test
    void readAuthorityGrantsReportAccess() {
        Authentication reader = user("lan", "REPORT_READ");

        AuthorizationResult result = reportRead.authorize(
                () -> reader, request("/api/reports/42"));

        assertThat(result).isNotNull();
        assertThat(result.isGranted()).isTrue();
    }

    @Test
    void missingReadAuthorityDeniesReportAccess() {
        Authentication writer = user("minh", "REPORT_WRITE");

        AuthorizationResult result = reportRead.authorize(
                () -> writer, request("/api/reports/42"));

        assertThat(result).isNotNull();
        assertThat(result.isGranted()).isFalse();
    }

    @Test
    void verifyRejectsUserWithoutRequiredAuthority() {
        Authentication writer = user("minh", "REPORT_WRITE");

        assertThatThrownBy(() -> reportRead.verify(
                () -> writer, request("/api/reports/42")))
                .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    void verifyAllowsUserWithRequiredAuthority() {
        Authentication reader = user("lan", "REPORT_READ");

        assertThatCode(() -> reportRead.verify(
                () -> reader, request("/api/reports/42")))
                .doesNotThrowAnyException();
    }

    @Test
    void hasRoleAdminAcceptsRoleAdminAuthority() {
        Authentication admin = user("admin", "ROLE_ADMIN");

        AuthorizationResult result = adminOnly.authorize(
                () -> admin, request("/api/admin/status"));

        assertThat(result).isNotNull();
        assertThat(result.isGranted()).isTrue();
    }

    @Test
    void hasRoleAdminDoesNotAcceptUnprefixedAdminAuthority() {
        Authentication wrongAuthority = user("lan", "ADMIN");

        AuthorizationResult result = adminOnly.authorize(
                () -> wrongAuthority, request("/api/admin/status"));

        assertThat(result).isNotNull();
        assertThat(result.isGranted()).isFalse();
    }
}
~~~

These tests only verify the **manager's decision for the supplied context**. `AuthorityAuthorizationManager` here checks only authorities, so it does not inspect the path itself; `request("/api/reports/42")` provides an HTTP-like context, while **selecting which rule applies to a URL and HTTP method** is the responsibility of matcher configuration. Test the HTTP layer separately to confirm which requests map to which rules.

When multiple roles exist, add a case where a user holds both `REPORT_READ` and `REPORT_WRITE`. Also verify that a user with a similar-looking authority like `REPORT_READER` is still denied when the rule requires exact `REPORT_READ`.

### Custom Manager Based on Path Variables

Not every rule relies solely on roles. Suppose a user is permitted to read their own resources at `/api/users/{owner}/reports`. A manager can read the `owner` variable from `RequestAuthorizationContext`:

~~~java
import java.util.function.Supplier;

import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.authorization.AuthorizationResult;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.access.intercept.RequestAuthorizationContext;

final class OwnerAuthorizationManager
        implements AuthorizationManager<RequestAuthorizationContext> {

    @Override
    public AuthorizationResult authorize(
            Supplier<Authentication> authentication,
            RequestAuthorizationContext context) {

        Authentication current = authentication.get();
        String owner = context.getVariables().get("owner");

        boolean allowed = current != null
                && current.isAuthenticated()
                && owner != null
                && current.getName().equals(owner);

        return new AuthorizationDecision(allowed);
    }
}
~~~

Direct tests must provide the path-variable map inside the context:

~~~java
OwnerAuthorizationManager manager = new OwnerAuthorizationManager();
Authentication lan = UsernamePasswordAuthenticationToken.authenticated(
        "lan", null, AuthorityUtils.createAuthorityList("ROLE_USER"));

RequestAuthorizationContext owned = new RequestAuthorizationContext(
        new MockHttpServletRequest("GET", "/api/users/lan/reports"),
        java.util.Map.of("owner", "lan"));

RequestAuthorizationContext other = new RequestAuthorizationContext(
        new MockHttpServletRequest("GET", "/api/users/minh/reports"),
        java.util.Map.of("owner", "minh"));

assertThat(manager.authorize(() -> lan, owned).isGranted()).isTrue();
assertThat(manager.authorize(() -> lan, other).isGranted()).isFalse();
~~~

This is an illustrative example where the `owner` variable is supplied by the application's matcher. When integrating with real HTTP, test that the matcher extracts path variables properly. In multi-tenant systems, ownership should not rely solely on a username in the URL if underlying data follows separate ownership rules; verify permissions against a trusted data source.

## 5. Declaring HTTP Rules with authorizeHttpRequests

A `SecurityFilterChain` attaches managers to groups of requests via the `authorizeHttpRequests(...)` DSL. The following example targets a **Servlet** application using HTTP Basic; CSRF remains enabled by default to illustrate testing state-changing requests.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("REPORT_READ")
                .requestMatchers(HttpMethod.POST, "/api/reports/**")
                    .hasAuthority("REPORT_WRITE")
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().denyAll()
        );

        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**Matcher order matters.** The first matching rule wins. Specific matchers should come before broad rules. Ending with `anyRequest().denyAll()` ensures undeclared paths never accidentally become public. `permitAll()` is for public endpoints; remaining rules depend on roles/authorities.

For the HTTP tests below to run, the application needs matching endpoints. Here is a minimal controller:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/api/public/ping")
    String ping() {
        return "pong";
    }

    @GetMapping("/api/reports/{id}")
    String report(@PathVariable String id) {
        return "report " + id;
    }

    @PostMapping("/api/reports/new")
    ResponseEntity<Void> createReport() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }

    @GetMapping("/api/admin/status")
    String adminStatus() {
        return "ok";
    }
}
~~~

`ReportSecurityConfig` and `ReportController` must be within the Spring Boot application's bean-scanning scope. This sample code demonstrates access rules only; a production system must add input validation, business-level authorization, and additional safeguards.

## 6. Testing Allowed and Denied Requests with MockMvc

To test **authorization**, you do not have to test passwords in every case. `spring-security-test` provides `@WithMockUser` to place a simulated `Authentication` into `SecurityContext`, keeping each test focused on user permissions. With `@SpringBootTest` and `@AutoConfigureMockMvc`, requests pass through the configured Spring Security filter chain.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportHttpAuthorizationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publicEndpointDoesNotRequireLogin() throws Exception {
        mockMvc.perform(get("/api/public/ping"))
                .andExpect(status().isOk());
    }

    @Test
    void anonymousUserCannotReadProtectedReport() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void readerCanReadReport() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "minh", authorities = "REPORT_WRITE")
    void writerWithoutReadAuthorityCannotReadReport() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "minh", authorities = "REPORT_WRITE")
    void writerCanCreateReportWithValidCsrf() throws Exception {
        mockMvc.perform(post("/api/reports/new").with(csrf()))
                .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void readerCannotCreateReportEvenWithValidCsrf() throws Exception {
        mockMvc.perform(post("/api/reports/new").with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "minh", authorities = "REPORT_WRITE")
    void postWithoutCsrfIsRejectedBeforeReportPermission() throws Exception {
        mockMvc.perform(post("/api/reports/new"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void adminCanAccessAdminStatus() throws Exception {
        mockMvc.perform(get("/api/admin/status"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void nonAdminCannotAccessAdminStatus() throws Exception {
        mockMvc.perform(get("/api/admin/status"))
                .andExpect(status().isForbidden());
    }
}
~~~

This example assumes the Spring Boot application includes `ReportSecurityConfig` and `ReportController` from Section 5, along with the Spring Boot, Spring Security Test, and JUnit Jupiter test dependencies. If the application defines another `SecurityFilterChain`, a custom entry point, or different CSRF configuration, outcomes may vary; align tests with the real application's security contract.

### Why Must CSRF Be Tested?

In Servlet applications, CSRF protection typically applies to state-changing requests such as `POST`. When CSRF is active, a `POST` request missing a CSRF token can return `403` **before** `REPORT_WRITE` is ever evaluated. Therefore:

- To prove a user **is permitted to create a report**, send `.with(csrf())` and expect `201` from the controller.
- To prove a user **lacks permission to create a report**, still send `.with(csrf())`, then expect `403` from authorization.
- To test **CSRF**, intentionally omit the token and expect `403`, but do not interpret that result as proof that `hasAuthority("REPORT_WRITE")` works.

`@WithMockUser` does not test passwords, `UserDetailsService`, or `AuthenticationProvider`. It pre-populates an identity/authorities for tests so access logic can be isolated. When you need to verify **real credentials** flowing through filters, write separate tests using `httpBasic(...)` or the application's actual login mechanism.

## 7. When Should You Verify Authentication and Authorization Together?

Suppose account `lan` is stored with `REPORT_READ`. A test using `@WithMockUser(authorities = "REPORT_READ")` will pass even if the real login pipeline loads the wrong authorities from the database or `PasswordEncoder` is misconfigured. Hence, keep at least one real HTTP authentication path tested:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;

// Inside a MockMvc test, with a real UserDetailsService and provider:
mockMvc.perform(get("/api/reports/42")
                .with(httpBasic("lan", "correct-password")))
        .andExpect(status().isOk());

mockMvc.perform(get("/api/admin/status")
                .with(httpBasic("lan", "correct-password")))
        .andExpect(status().isForbidden());

mockMvc.perform(get("/api/reports/42")
                .with(httpBasic("lan", "wrong-password")))
        .andExpect(status().isUnauthorized());
~~~

This supplementary snippet only runs when the application configures HTTP Basic, user `lan`, and matching authorities. Combined tests prove that authorization outcomes originate from a real `Authentication`; they are heavier than component tests, so there is no need to repeat every authority combination here.

When debugging a failing test, isolate each step:

1. Did the request enter the expected `SecurityFilterChain`?
2. Was the caller authenticated with the expected authorities?
3. Which matcher was selected for the URL and HTTP method?
4. What decision did the selected `AuthorizationManager` return?
5. Did an earlier or later safeguard (such as CSRF or method security) alter the outcome?

## 8. Method Security and Expressions

HTTP rules typically protect URLs, yet business data may be reachable through multiple endpoints or internal calls. With method security, Spring Security can use an `AuthorizationManager` to guard methods annotated with `@PreAuthorize` or `@PostAuthorize`.

Example:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String findReport(String id) {
        return "report " + id;
    }
}
~~~

For the annotation to take effect, the application must enable method security (e.g., `@EnableMethodSecurity`) and calls must pass through the bean's Spring proxy/interceptor. A test that simply runs `new ReportService()` and calls `findReport(...)` **bypasses** the proxy and proves nothing about the rule.

When testing method security, obtain the bean from the Spring context, set `SecurityContext` with `@WithMockUser`, and verify that having `REPORT_READ` succeeds while lacking it throws `AccessDeniedException`. If an HTTP request passes through both URL authorization and method security, the final HTTP outcome depends on **both** layers.

## 9. With Spring WebFlux and WebTestClient

Spring WebFlux uses a Reactive filter chain and `ReactiveAuthorizationManager` contracts. Component tests for Servlet's `AuthorizationManager<RequestAuthorizationContext>` **do not substitute** for testing `ReactiveAuthorizationManager` in a Reactive context.

In WebFlux, `WebTestClient` can bind to the Spring application context, apply `springSecurity()`, and simulate users with `mockUser(...)`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveReportAuthorizationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void readerCanReadReport() {
        WebTestClient client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .build();

        client.mutateWith(
                    mockUser("lan").authorities(
                            new SimpleGrantedAuthority("REPORT_READ")))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    void readerCannotAccessAdmin() {
        WebTestClient client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .build();

        client.mutateWith(
                    mockUser("lan").authorities(
                            new SimpleGrantedAuthority("REPORT_READ")))
                .get()
                .uri("/api/admin/status")
                .exchange()
                .expectStatus().isForbidden();
    }
}
~~~

This example only applies when the test context is actually a **WebFlux application** with equivalent endpoints and rules configured in a `SecurityWebFilterChain`. Do not apply the Servlet `SecurityFilterChain` from Section 5 directly to Reactive expecting the same behavior. A Reactive `POST` request with CSRF enabled must use the corresponding CSRF test helper, such as `SecurityMockServerConfigurers.csrf()`.

`mockUser(...)` in WebFlux and `@WithMockUser` in Servlet are both very helpful for testing **authorization on an authenticated context**. Neither implies that real passwords were checked or real tokens were verified.

## 10. JWT, OAuth2, and OIDC: Simulated Authorization vs. Token Verification

In a resource server using JWT, access control usually relies on authorities/claims mapped from the token. `spring-security-test` provides `jwt()` for `MockMvc` and an equivalent for `WebTestClient` to construct a test JWT context. Such tests can verify:

- A user with `SCOPE_reports.read` can access the report-reading resource.
- A user lacking that scope receives `403` once treated as authenticated.
- HTTP rules or method security consume the expected list of authorities from the simulated context.

They **do not** prove that a JWT was decoded or that signatures, issuer, audience, expiration, or real claim mapping via `JwtDecoder` were verified. To verify those aspects, test the resource server with a real decoder/validator or test the mapping logic separately.

Similarly, `oauth2Login()` and `oidcLogin()` create a simulated OAuth2/OIDC user to test post-login rules. These helpers do not confirm that authorization code flows, redirects, callbacks, or identity provider sessions actually work.

## 11. Common Testing Mistakes

**Testing only the allowed case.** If an account with `REPORT_READ` can read a report, you still need a test where missing `REPORT_READ` is denied. Otherwise, a rule could accidentally become `permitAll()` and tests would still pass.

**Confusing 401 and 403.** Under standard HTTP Basic, unauthenticated callers typically receive `401`, while authenticated callers lacking permission receive `403`. With form login, custom entry points, or an API gateway, responses can differ. Tests should follow the application's HTTP contract.

**Confusing a CSRF failure with missing roles.** A `POST` can fail with `403` due to a missing CSRF token even when the user has write permission. For role tests, include a valid CSRF token whenever policy requires one.

**Confusing hasRole with hasAuthority.** `hasRole("ADMIN")` requires `ROLE_ADMIN` by default; `hasAuthority("ADMIN")` checks for exact `ADMIN`. Do not mask mismatches by throwing extra authorities onto a mock user.

**Testing only AuthorizationManager directly.** Direct tests do not check URL matchers, HTTP methods, filters, or method proxies. Add HTTP or method-security tests when rules are wired into a real context.

**Using only @WithMockUser to claim login security works.** This annotation pre-builds `Authentication`. To test passwords/providers, JWT signatures, or real OIDC flows, write tests targeting those authentication mechanisms.

**Overlooking requestMatchers order.** A broad matcher placed before a specific one can swallow more restrictive rules. Test each HTTP method, boundary path, and unlisted URL.

**Trusting raw input for ownership authorization.** Rules like `owner == username` are only safe when the owner comes from a trusted source and identity is authenticated. In multi-tenant or shared-access apps, tests must verify tenant, ownership relationship, and applicable roles.

**Failing to align SecurityContext with the request.** If a request uses a simulated user different from the user configured in the test context, authorization tests may pass while real HTTP calls fail. Separating policy tests from authentication integration tests makes mismatches easy to spot.

## 12. Practice Exercises

1. Extend `ReportAuthorizationManagerComponentTest` with an account holding both `REPORT_READ` and `REPORT_WRITE`. Verify that both a read manager and a write manager permit that account.
2. In `ReportHttpAuthorizationTest`, add a `GET /api/reports/42` test using `@WithMockUser(authorities = "REPORT_READER")` and assert `403` to prove there is no fuzzy matching.
3. Reorder the matchers so an overly broad rule appears before `GET /api/reports/**`, re-run the suite, and identify which tests fail. Then restore the proper restrictive ordering.
4. Add a method-security test for `ReportService.findReport(...)` using the Spring-managed bean. Explain why `new ReportService()` bypasses the annotation's protection.
5. Compare a `@WithMockUser` test against an `httpBasic(...)` test using a real `UserDetailsService` and `AuthenticationProvider`. Point out what identity-verification evidence the first test lacks.
6. For a Reactive application, create two `WebTestClient` tests against the same endpoint: a user with the required authority receives `200`, and a user lacking it receives `403`.

An authorization test suite is valuable when it verifies **both requests that must be allowed and requests that must be denied**, within the right request or method-call context. Combining `AuthorizationManager` component tests with `spring-security-test` HTTP tests catches wrong authorities, misordered matchers, and incorrect `401/403` handling before they affect real users.
