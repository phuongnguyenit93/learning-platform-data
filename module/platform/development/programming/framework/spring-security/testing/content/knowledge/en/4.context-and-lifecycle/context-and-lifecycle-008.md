# Authentication.isAuthenticated Differs from Permission to Perform an Action

An `Authentication` object can return `isAuthenticated() == true` and still be denied permission to read a report, export data, or call a business method. There is no contradiction here: `isAuthenticated()` on the Java interface describes the trust status of the **authentication token**, whereas permission to perform an action is decided by **authorization** based on policies and authorities.

This confusion frequently shows up in Spring Security tests. Learners see `@WithMockUser` create an authentication whose `isAuthenticated()` is `true` and conclude the user must be allowed access. Yet an authenticated user can still lack `ROLE_ADMIN` or `report:export` and be denied. Conversely, `AnonymousAuthenticationToken` also commonly returns `true` in the Java API, even though Spring Security classifies it as anonymous.

This lesson belongs to the **Context and Lifecycle** chapter of the **SPRING_SECURITY_TESTING** module, focusing on reading authentication state, distinguishing it from authorization decisions, and writing allow/deny tests using `@WithMockUser`, method security, `MockMvc`, and `WebTestClient`.

## 1. What Does Authentication Represent?

`Authentication` is a security object holding information about the principal, credentials, authorities, and authentication state. At a high level:

| Member | Meaning |
| --- | --- |
| `getPrincipal()` | Identity or object representing the user/subject |
| `getCredentials()` | Information proving identity, such as a password or other credential; may be erased after authentication |
| `getAuthorities()` | Permissions/authority labels granted to the subject |
| `getDetails()` | Additional details about the request or authentication process |
| `isAuthenticated()` | Whether the token is currently marked as authenticated/trusted in the Authentication model |

`Authentication` does not itself describe the application's entire security policy. It does not know which endpoint requires `ROLE_ADMIN`, which report allows only its owner, or whether an export operation is forbidden in the current tenant. Those decisions belong to authorization.

A `SecurityContext` may hold an authentication:

~~~java
SecurityContext context = SecurityContextHolder.getContext();
Authentication authentication = context.getAuthentication();

if (authentication == null) {
    // No Authentication in the current context yet.
} else {
    String principalName = authentication.getName();
    Collection<? extends GrantedAuthority> authorities =
            authentication.getAuthorities();
    boolean tokenTrusted = authentication.isAuthenticated();
}
~~~

The boolean value here is merely a property of the token object. Do not rename it to `hasPermission` or use it as the final verdict on access rights.

## 2. isAuthenticated() on Java Authentication Is Token State

A clear example is `UsernamePasswordAuthenticationToken`. This class has one constructor for the unauthenticated state and another constructor for the authenticated state:

~~~java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;

Authentication unauthenticated =
        new UsernamePasswordAuthenticationToken("lan", "secret");

assertThat(unauthenticated.isAuthenticated()).isFalse();

Authentication authenticated =
        new UsernamePasswordAuthenticationToken(
                "lan",
                "N/A",
                AuthorityUtils.createAuthorityList("ROLE_READER"));

assertThat(authenticated.isAuthenticated()).isTrue();
assertThat(authenticated.getAuthorities())
        .extracting("authority")
        .contains("ROLE_READER");
~~~

The two-argument constructor creates an unauthenticated token. The constructor taking a list of authorities creates a token in the authenticated state. This represents two distinct states of the same token type, not two levels of access permission.

In a real login flow, an `AuthenticationManager` receives an unauthenticated token, delegates to an appropriate provider to verify credentials, and returns an authenticated token populated with authorities. Applications should never manually construct an "authenticated" token directly from user-submitted input in place of checking a password, token signature, or corresponding credential mechanism.

With `UsernamePasswordAuthenticationToken`, calling `setAuthenticated(true)` directly is not the way to complete a login; the API guards against flipping an untrusted token to trusted. Let the provider/authentication manager produce the successful token, or in tests explicitly use mock mechanisms designed for that purpose.

## 3. Why Can an isAuthenticated=true Token Still Be Denied?

Authorization checks whether the subject has sufficient permissions to perform a **specific action on a specific resource**. Spring Security commonly uses components such as `AuthorizationManager` for request authorization and method authorization. Policies may be based on:

- Authorities in `Authentication`, such as `ROLE_READER` or `report:export`.
- Roles mapped via `hasRole(...)`.
- Conditions on the principal, method arguments, or business data.
- Resource ownership, tenant membership, record state, or application-defined rules.

For instance, `lan` has an authenticated token but only holds `ROLE_READER`:

~~~java
Authentication authentication =
        new UsernamePasswordAuthenticationToken(
                "lan",
                "N/A",
                AuthorityUtils.createAuthorityList("ROLE_READER"));

assertThat(authentication.isAuthenticated()).isTrue();
assertThat(authentication.getAuthorities())
        .extracting("authority")
        .doesNotContain("ROLE_ADMIN");
~~~

If an endpoint requires `hasRole("ADMIN")`, this user is denied. That makes complete sense: the identity has been established, yet permission to perform administrative actions has not been granted.

A quick matrix:

| Authentication | Policy | Outcome |
| --- | --- | --- |
| Authenticated, has `ROLE_READER` | `hasRole("READER")` | Allowed |
| Authenticated, has `ROLE_READER` | `hasRole("ADMIN")` | Denied |
| Authenticated, has `report:read` | `hasAuthority("report:read")` | Allowed |
| Authenticated, has only `report:read` | `hasAuthority("report:export")` | Denied |
| Anonymous token | `authenticated()` | Not treated as a fully logged-in user |
| Unauthenticated Authentication | Rule requiring a logged-in user | Not satisfied |

## 4. Distinguishing Java authentication.isAuthenticated() from SpEL isAuthenticated()

This is a very easy trap because the names look identical.

**Java API:**

~~~java
authentication.isAuthenticated()
~~~

Reads the status flag on a specific `Authentication` object. Anonymous tokens and remember-me tokens can also have this flag set to `true`.

**Spring Security authorization expression:**

~~~java
@PreAuthorize("isAuthenticated()")
~~~

Or:

~~~java
.requestMatchers("/api/private/**").authenticated()
~~~

This is a security expression/rule. In expression-based authorization, `isAuthenticated()` is evaluated using Spring Security's trust resolver mechanism to distinguish anonymous users from authenticated users. It does not merely call the raw Java boolean and treat an anonymous token as a logged-in user.

Common expressions:

| Security expression | Meaning |
| --- | --- |
| `permitAll()` | Does not require a logged-in user |
| `denyAll()` | Denies every user |
| `isAnonymous()` | Current subject is classified as anonymous |
| `isAuthenticated()` | Subject is authenticated and not anonymous |
| `isRememberMe()` | Subject logged in via remember-me |
| `isFullyAuthenticated()` | Neither anonymous nor remember-me |
| `hasAuthority("report:read")` | Has the exact authority `report:read` |
| `hasRole("ADMIN")` | Has role `ROLE_ADMIN` under the default role prefix |

`isAuthenticated()` in SpEL and `Authentication.isAuthenticated()` in Java are two different checks. When writing business code or tests, be clear whether you are inspecting token state or evaluating an authorization expression.

You can see the difference clearly with an anonymous token:

~~~java
Authentication anonymous =
        new AnonymousAuthenticationToken(
                "test-key",
                "anonymousUser",
                AuthorityUtils.createAuthorityList("ROLE_ANONYMOUS"));

AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

assertThat(anonymous.isAuthenticated()).isTrue();
assertThat(trustResolver.isAnonymous(anonymous)).isTrue();
~~~

The Java token reports its state as authenticated, yet the trust resolver still classifies the subject as anonymous. That is why authorization expressions must not be replaced with a raw boolean check.

## 5. Authorities Do Not Automatically Grant Access to Every Resource

An authority is permission metadata attached to an authentication. Authorization rules determine which authority is required and under what conditions.

Example:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}

@Service
class ReportService {

    @PreAuthorize("hasAuthority('report:read')")
    public Report readReport(String reportId) {
        // Read report.
        return loadReport(reportId);
    }

    @PreAuthorize("hasAuthority('report:export')")
    public byte[] exportReport(String reportId) {
        // Export report.
        return createExport(reportId);
    }
}
~~~

Someone with `report:read` can read but is not necessarily allowed to export. Checking only `authentication.isAuthenticated()` would ignore the distinction between the two actions.

Roles also follow a mapping convention. With the default prefix, `hasRole("ADMIN")` corresponds to checking the `ROLE_ADMIN` authority. `hasAuthority("ROLE_ADMIN")` checks the exact authority string directly. When an application uses action-oriented permissions such as `report:read` and `report:export`, use `hasAuthority` to express the policy accurately.

In many systems, access rights also depend on domain data:

~~~java
@PreAuthorize("@reportPolicy.canRead(authentication, #reportId)")
public Report readReport(String reportId) {
    return repository.findById(reportId).orElseThrow();
}
~~~

`reportPolicy` might check whether the user is the owner, belongs to the right tenant, or has been shared the report. Even an authenticated `Authentication` with the right role can still be denied if the data condition is not met.

## 6. Testing Method Security: Same Token State, Different Permissions

To demonstrate that authentication state differs from action permissions, write two tests for the same methods. Both tests have an authenticated mock user; one holds the required authority while the other lacks it.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class ReportServiceAuthorizationTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void readerCanReadButDoesNotAutomaticallyGetExportPermission() {
        assertThat(reportService.readReport("r-1")).isNotNull();

        assertThatThrownBy(() -> reportService.exportReport("r-1"))
                .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    @WithMockUser(username = "mai", authorities = "report:export")
    void exportPermissionDoesNotAutomaticallyGrantReadPermission() {
        assertThat(reportService.exportReport("r-1")).isNotEmpty();

        assertThatThrownBy(() -> reportService.readReport("r-1"))
                .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

This example assumes the application has method security enabled, has the `ReportService` bean from the previous section, and report data `r-1` exists. The tests use `@WithMockUser` to supply mock authentication. They verify authority-based authorization without executing password authentication.

You can add assertions on the token state in the same test:

~~~java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

assertThat(authentication.isAuthenticated()).isTrue();
assertThat(authentication.getAuthorities())
        .extracting("authority")
        .contains("report:read")
        .doesNotContain("report:export");
~~~

Combining both assertion groups clearly proves: the token is marked authenticated, yet it carries only one authority and the other action is still denied.

## 7. @WithMockUser Creates a Mock Identity, Not Universal Permissions

`@WithMockUser` is a `spring-security-test` utility for running a test with mock authentication. It does not automatically grant all roles or permissions.

~~~java
@Test
@WithMockUser(username = "lan", roles = "READER")
void hasOnlyReaderRole() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getAuthorities())
            .extracting("authority")
            .containsExactly("ROLE_READER");
}
~~~

`roles = "READER"` produces the authority `ROLE_READER`. If you use `authorities = "report:read"`, the authority is kept verbatim without automatically prepending `ROLE_`.

~~~java
@Test
@WithMockUser(username = "mai", authorities = "report:read")
void authorityIsNotAnAdminRole() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getAuthorities())
            .extracting("authority")
            .containsExactly("report:read");
}
~~~

Do not assume a user has admin rights simply because `authentication.isAuthenticated()` is `true`. Configure the exact roles/authorities required by the test case, then assert the authorization outcome.

## 8. HTTP Testing with MockMvc: Distinguishing 401 and 403

On Servlet, `MockMvc` can dispatch requests through `SecurityFilterChain`. Ensure the filters are integrated, for example via `@SpringBootTest` with `@AutoConfigureMockMvc` or by building `MockMvc` with `webAppContextSetup(...).apply(springSecurity())`.

Assume endpoint `GET /api/admin/reports` requires `ROLE_ADMIN` and the application uses HTTP Basic:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AdminReportHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousIsNotAuthenticated() throws Exception {
        mockMvc.perform(get("/api/admin/reports").with(anonymous()))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedReaderIsForbidden() throws Exception {
        mockMvc.perform(get("/api/admin/reports")
                        .with(user("lan").roles("READER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedAdminIsAllowed() throws Exception {
        mockMvc.perform(get("/api/admin/reports")
                        .with(user("mai").roles("ADMIN")))
                .andExpect(status().isOk());
    }
}
~~~

These expectations rest on the following assumptions:

- `/api/admin/reports` exists and requires `hasRole("ADMIN")`.
- The security filter chain is active in `MockMvc`.
- The HTTP Basic entry point returns `401` for anonymous requests.
- The `READER` user is authenticated but lacks ADMIN permission, so it receives `403`.
- The `ADMIN` user is authorized and the endpoint returns `200`.

`.with(user(...))` supplies mock authentication for the request; it does not verify passwords. If the application uses form login or a custom entry point, anonymous requests may receive a `302` redirect instead of `401`. For state-changing requests, CSRF can also produce `403` regardless of roles. Keep configuration assumptions explicit when writing assertions.

A decision table:

| Request state | Has an authentication accepted for authorization? | Required authority | Typical outcome |
| --- | --- | --- | --- |
| Anonymous | Not a logged-in user | `ROLE_ADMIN` | `401` or redirect to entry point |
| Authenticated, only `ROLE_READER` | Yes | `ROLE_ADMIN` | `403` |
| Authenticated, has `ROLE_ADMIN` | Yes | `ROLE_ADMIN` | `200` |
| Authenticated, has `ROLE_ADMIN` | Yes | `ROLE_READER` | Depends on actual authorities/roles; may be denied if missing `ROLE_READER` |

`401` typically indicates authentication is required or valid credentials are missing; `403` typically indicates the request is identified but lacks sufficient permissions. The exact status code depends on exception handling and application configuration.

## 9. Mocked JWT, OAuth2, and OIDC: Token State Does Not Prove Real Signatures

`spring-security-test` provides request post-processors/configurers to mock authentication based on JWT, OAuth2 login, or OIDC login. They help test authorization against claims and authorities, but do not execute the entire real authentication flow.

Example with MockMvc:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_report:read"))))
        .andExpect(status().isOk());
~~~

The example assumes the endpoint requires authority `SCOPE_report:read` and `MockMvc` has resource server security integrated. `jwt()` creates a mock authentication for the request; it does not prove that a JWT has a valid signature, correct issuer, or has not expired.

For OAuth2/OIDC login, `oauth2Login()` and `oidcLogin()` generate principals/claims and authorities to test authorization. When the goal is verifying role/claim authorization, these mocks are appropriate. When the goal is verifying decoders, signatures, issuers, audiences, token expiration, or identity provider callbacks, run tests through the actual authentication components.

The same rule applies to Reactive `WebTestClient`: mock user/JWT/OAuth2 creates an authentication for the request, without proving real token verification logic.

## 10. Reactive Testing with WebTestClient

In WebFlux, the security context flows through Reactor Context. `Authentication` still holds principal, credentials, and authorities, and authorization decisions still depend on policies. The difference is how the context propagates along the pipeline, not what permissions mean.

Example:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/admin/reports")
        .exchange()
        .expectStatus().isForbidden();
~~~

This snippet assumes the endpoint requires `ROLE_ADMIN` and `WebTestClient` is integrated with Spring Security WebFlux. User `lan` is mocked with `ROLE_READER`; the request has an identity but insufficient permissions, so it is denied. This proves endpoint authorization is active in the test, not that passwords or tokens were verified.

Do not read `SecurityContextHolder.getContext()` on the JUnit thread to draw conclusions about identity inside a reactive pipeline. Use `ReactiveSecurityContextHolder` when reading context inside the pipeline, and use `WebTestClient` configurers when supplying an identity to a request.

## 11. Common Traps

| Trap | Why it is wrong | Right approach |
| --- | --- | --- |
| Using `authentication.isAuthenticated()` to decide if a user has ADMIN role | This flag does not inspect authorities | Use `hasRole("ADMIN")` or `hasAuthority(...)` |
| Seeing `isAuthenticated()` is `true` on an anonymous token and treating it as logged in | Anonymous tokens can also be marked authenticated | Use trust resolver or authorization expressions |
| Assigning authorities and assuming all actions are allowed | Each action may require a different authority | Write distinct rules per action/resource |
| Using `@WithMockUser` to claim a password is valid | The annotation bypasses the authentication flow | Submit credentials through the authentication mechanism under test |
| Using `jwt()` to claim a token signature is valid | Mock JWT bypasses decoder/signature validation | Test the resource server with a real decoder and valid/invalid tokens |
| Testing only that a service returns data without a denied case | Does not prove authorization blocks unauthorized users | Write both allowed and denied cases for the same action |
| Treating HTTP `403` as always meaning wrong role | CSRF or access denied handlers can also return 403 | Inspect the response, CSRF, and active policy |
| `MockMvc` lacks security filters yet the test still returns `200` | Controller may be invoked without passing through authorization filters | Integrate `springSecurity()` and verify anonymous/insufficient-role cases |

## 12. Practice Exercise

Create two actions in `ReportService`: `readReport()` requiring `report:read` and `exportReport()` requiring `report:export`. Enable method security, then complete:

1. Construct a `UsernamePasswordAuthenticationToken` using the two-argument constructor and verify `isAuthenticated()` is `false`.
2. Construct a token with authorities using the appropriate constructor and verify `isAuthenticated()` is `true`. Explain why this does not prove credentials were verified in a real login flow.
3. Use `@WithMockUser(authorities = "report:read")`, verify reading succeeds while exporting is denied.
4. Use `@WithMockUser(authorities = "report:export")`, verify exporting succeeds while reading is denied if the policy specifically requires `report:read`.
5. Write three `MockMvc` requests: anonymous, READER, and ADMIN. Assert `401`/`403`/`200` according to the configured entry point and policy.
6. Write a mocked JWT test with scope `SCOPE_report:read`. State clearly whether the test verifies authorization or token signature validation.
7. Write a `WebTestClient` test with a user lacking the required role and verify the Reactive request is denied.

After practicing, answer for yourself: **Is the token marked authenticated? Which authorities does the user hold? What does the action's policy require?** Only by separating these three questions can you accurately determine why a request is allowed or denied.

## References

- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security API — Authentication](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/Authentication.html)
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
