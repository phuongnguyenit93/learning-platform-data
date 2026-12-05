# defaultRequest and the Risk of Pre-Configuring an Identity for Every Request

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **MockMvc in Spring MVC** and the `defaultRequest(...)` option: how to set shared properties across requests while recognizing the risks of accidentally making an authenticated user the default for an entire test suite.

After this lesson, you will be able to:

1. Explain how `defaultRequest(...)` acts as a base request builder merged into every request.
2. Distinguish shared properties such as `Accept` and locale from security identities.
3. Recognize why a default user or admin can skew anonymous and authorization tests.
4. Design shared MockMvc fixtures without automatically authenticating every request.
5. Use a dedicated MockMvc with a default identity when intentional, and keep it separate from anonymous test cases.

## 1. What Is defaultRequest?

`MockMvcBuilders` lets you declare a default `RequestBuilder`:

~~~java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .defaultRequest(get("/")
        .accept(MediaType.APPLICATION_JSON)
        .characterEncoding("UTF-8"))
    .apply(springSecurity())
    .build();
~~~

`defaultRequest(...)` supplies baseline properties that are **merged into every request** sent through that MockMvc instance. For example, you can use it to set `Accept: application/json`, encoding, locale, or shared test headers. Each specific request still supplies its own method, path, body, parameters, and dedicated properties.

Importantly, a default request does not hold only headers. If you attach a user-creating request post-processor, such as `with(user("admin").roles("ADMIN"))`, that identity also becomes part of the baseline request builder and applies to requests using that MockMvc.

~~~mermaid
flowchart TB
    A["defaultRequest(get('/').accept(JSON))"] --> C["MockMvc"]
    B["defaultRequest(...with(user('admin')))"] --> C
    D["perform(get('/api/public'))"] --> E["Merge default + specific request"]
    F["perform(get('/api/admin'))"] --> G["Merge default + specific request"]
    C --> E
    C --> G
    E --> H["Security filters"]
    G --> H
    H --> I["Controller / response"]
~~~

`defaultRequest(...)` is a MockMvc convenience utility, not a global Spring Security configuration mechanism. It does not modify `SecurityFilterChain`; it modifies requests created through **one specific MockMvc instance**.

## 2. Using defaultRequest for Shared Properties

Properties identical across many tests can be set as defaults to reduce duplication:

~~~java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .defaultRequest(get("/")
        .accept(MediaType.APPLICATION_JSON)
        .characterEncoding("UTF-8")
        .header("X-Test-Client", "mvc-suite"))
    .apply(springSecurity())
    .build();
~~~

Individual requests can focus on what is under test:

~~~java
mockMvc.perform(get("/api/articles/42"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/articles")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"title\":\"Spring Security\"}")
        .with(csrf()))
    .andExpect(status().isCreated());
~~~

In this example, both requests receive `Accept`, encoding, and the shared header from the default builder. The POST request still explicitly declares its content type, body, and CSRF token.

Values typically reasonable to set as defaults:

| Value | Suitable as default? | Reason |
| --- | --- | --- |
| `Accept: application/json` | Yes, if tested APIs mostly return JSON | Avoids repeating desired-format headers |
| Character encoding | Yes, if the suite uses one encoding | Clarifies how request bodies are interpreted |
| Test client identification header | Yes, if all requests require that header | Used for tracing or shared test logic |
| Locale | Yes, if the whole suite expects one language | Standardizes message content |
| `Authorization` or principal | Consider carefully | Can turn every request into an authenticated request |
| `ADMIN` role | Very prone to skew results | Can turn insufficient-permission tests into authorized cases |
| CSRF token | Should not be defaulted if CSRF must be tested | Can mask POST endpoints missing tokens |

## 3. Risks of Setting an Identity as Default

Suppose an application has three endpoints:

- `GET /api/public`: open to everyone.
- `GET /api/profile`: requires an authenticated user.
- `GET /api/admin`: requires role `ADMIN`.

Security policy:

~~~java
@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

A builder like the following sets admin as default:

~~~java
MockMvc adminMockMvc = MockMvcBuilders.webAppContextSetup(context)
    .defaultRequest(get("/")
        .with(user("test-admin").roles("ADMIN")))
    .apply(springSecurity())
    .build();
~~~

When using `adminMockMvc`, every request built through this instance receives the admin identity from the default request, unless the specific request is designed to replace that attribute. Therefore:

~~~java
adminMockMvc.perform(get("/api/admin"))
    .andExpect(status().isOk());

adminMockMvc.perform(get("/api/profile"))
    .andExpect(status().isOk());
~~~

Both tests above are valid if the goal is verifying admin user behavior. However, if a test named `anonymousCannotReadAdmin` also uses `adminMockMvc`, the request is no longer anonymous. It may return 200 and fail the test, or if assertions only check generic responses, hide the fact that the test never actually checked anonymous access.

The risk is not just misnamed tests. A default admin can render the following tests meaningless:

- Tests expecting 401 for unauthenticated users.
- Tests expecting 403 for authenticated users lacking a role.
- Tests verifying an endpoint permits only a specific authority group.
- Tests checking the current principal or username.
- Tests verifying real authentication flows, because the request already carries mocked authentication before authentication filters run.

**A test with a default identity is not an anonymous test**, even when neither `@WithMockUser` nor `.with(user(...))` is visible inside the test method.

## 4. Complete Example: Separating Shared MockMvc and Default-Admin MockMvc

### 4.1. Sample Application

Controller:

~~~java
@RestController
class AccessController {
    @GetMapping("/api/public")
    String publicData() {
        return "public";
    }

    @GetMapping("/api/profile")
    String profile(Principal principal) {
        return principal.getName();
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin";
    }
}
~~~

The security configuration uses the `SecurityFilterChain` from section 3. Test file:

~~~java
package example;

import java.security.Principal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class DefaultRequestSecurityTest {
    @Autowired
    WebApplicationContext context;

    MockMvc commonMockMvc;
    MockMvc adminMockMvc;

    @BeforeEach
    void setUp() {
        // Only set shared HTTP properties, do not set an identity.
        commonMockMvc = webAppContextSetup(context)
            .defaultRequest(get("/")
                .accept(MediaType.APPLICATION_JSON)
                .characterEncoding("UTF-8"))
            .apply(springSecurity())
            .build();

        // Separate fixture dedicated to cases intentionally using admin.
        adminMockMvc = webAppContextSetup(context)
            .defaultRequest(get("/")
                .accept(MediaType.APPLICATION_JSON)
                .with(user("test-admin").roles("ADMIN")))
            .apply(springSecurity())
            .build();
    }

    @Test
    void anonymousCannotReadAdmin() throws Exception {
        commonMockMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void anonymousCannotReadProfile() throws Exception {
        commonMockMvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void adminCanReadAdmin() throws Exception {
        adminMockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }

    @Test
    void adminCanReadProfile() throws Exception {
        adminMockMvc.perform(get("/api/profile"))
            .andExpect(status().isOk())
            .andExpect(content().string("test-admin"));
    }

    @Test
    void viewerIsForbiddenWhenUsingCommonMockMvc() throws Exception {
        commonMockMvc.perform(get("/api/admin")
                .with(user("test-viewer").roles("VIEWER")))
            .andExpect(status().isForbidden());
    }
}
~~~

The example assumes `AccessController`, `SecurityConfiguration`, and the test live in the same `example` package; imports for the controller and security configuration should be present in their respective sources. The two MockMvc instances have clear purposes:

- `commonMockMvc` sets only shared headers/encoding, so it can be used to test anonymous access.
- `adminMockMvc` sets admin as default and is used only in tests requiring admin behavior.

Separating instances lets readers immediately spot which tests carry a baseline identity. A clearly named fixture like `adminMockMvc` also reduces the risk of misuse in anonymous tests.

## 5. Override Default User with anonymous() or Create a Separate Instance?

Spring Security Test has the `anonymous()` request post-processor:

~~~java
commonMockMvc.perform(get("/api/admin")
        .with(anonymous()))
    .andExpect(status().isUnauthorized());
~~~

You need to static-import `org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.anonymous` for the snippet above.

It is useful when you want to explicitly state that a request should be treated as anonymous. However, if the baseline builder already set a different authentication, stacking multiple post-processors to replace identities makes tests harder to read and dependent on request processor application/merge order. Prefer **not setting a default user on the shared instance**; use an instance without a default identity for anonymous cases.

If a project maintains a default-user fixture because many tests genuinely need that identity, name it explicitly and restrict its usage. An explicit request post-processor can override the identity on a specific request, yet you should write a small test confirming the override outcome on your project's exact Spring/Spring Security version before relying on that behavior.

Selection rules:

| Need | Recommended approach |
| --- | --- |
| Most tests need anonymous by default | MockMvc without a default identity |
| All requests need the same `Accept`/locale/headers | `defaultRequest(...)` setting only HTTP properties |
| One test needs admin | `.with(user("admin").roles("ADMIN"))` on that request |
| Many tests are admin-only | Separate instance named `adminMockMvc` |
| Tests need to compare anonymous, viewer, and admin | One shared MockMvc without default identity; each request declares its own user |
| Real login/session tests | Send requests through the login flow and use appropriate session/cookies, not a default mock user |

## 6. Default User Can Skew CSRF Tests

CSRF is an independent verification layer from roles. A POST request with a default admin yet lacking a CSRF token must still be rejected if CSRF is enabled. However, if the default request also pre-sets a CSRF token or another request post-processor attaches a token to every request, tests can accidentally skip the missing-token case.

Example not recommended for an entire suite:

~~~java
MockMvc mockMvc = webAppContextSetup(context)
    .defaultRequest(post("/")
        .with(user("admin").roles("ADMIN"))
        .with(csrf()))
    .apply(springSecurity())
    .build();
~~~

This builder defaults both the admin identity and the CSRF token. POST requests made through the instance may already carry a token before the test method declares one. When that happens, tests fail to prove the endpoint rejects requests missing CSRF.

Keep CSRF declared on the specific request needing the token:

~~~java
mockMvc.perform(post("/api/articles")
        .with(user("editor").roles("EDITOR"))
        .with(csrf()))
    .andExpect(status().isCreated());

mockMvc.perform(post("/api/articles")
        .with(user("editor").roles("EDITOR")))
    .andExpect(status().isForbidden());
~~~

The two requests highlight the contrast: same user and same permissions, yet only the first carries a CSRF token. Do not put `csrf()` into the default request if the suite needs to test missing or invalid tokens.

## 7. DefaultRequest Is Not Real Login or Session

`defaultRequest(get("/").with(user("admin").roles("ADMIN")))` applies a mocked authentication to requests created via that MockMvc instance. It does not:

- Send username/password to the login endpoint.
- Check `UserDetailsService`, `AuthenticationProvider`, or `PasswordEncoder`.
- Verify JWT signatures, issuers, audiences, or token expirations.
- Prove the application creates and maintains sessions/cookies like a real client.
- Automatically create a durable login session beyond the constructed test request's scope.

When you need to verify login or sessions, test the login endpoint with appropriate credentials, capture the session/cookie from the response, and then send subsequent requests with that session. `defaultRequest` is suited for building request fixtures, not replacing real authentication workflows.

Similarly, `with(jwt())` or `with(oauth2Login())` can be placed on a specific request to test post-authentication authorization. Avoid turning them into the default identity for an entire suite if there are cases testing missing/invalid bearer tokens or unauthenticated users.

## 8. Common Mistakes

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| Anonymous test returns 200 | MockMvc has a default user with sufficient privileges | Use an instance without a default identity |
| Viewer test is allowed into admin | Default admin was merged into the request | Do not use the admin fixture for lower-role tests |
| Missing-CSRF test still returns 201 | CSRF token was set in default request | Only add `with(csrf())` on requests requiring a token |
| `@WithMockUser` test behaves confusingly with default user | Multiple identity sources apply simultaneously | Choose one identity mechanism per request |
| Principal test returns admin name everywhere | Default user applied instance-wide | Put user on individual requests or a separate instance |
| Login test always succeeds | Request already carries mock authentication before filters | Use an instance without default identity and send real credentials |
| Public test fails to prove anonymous access | `permitAll()` returns 200 even when authenticated | Test auth-required endpoints with a separate anonymous request |

Review checklist:

1. Does `defaultRequest(...)` call `with(user(...))`, `with(jwt())`, `with(authentication(...))`, or `csrf()`?
2. Which MockMvc instance is used in anonymous and insufficient-permission tests?
3. Do tests place identities directly on the requests that need them?
4. Are there POST requests genuinely lacking a CSRF token?
5. Are tests confusing mocked authentication with real login/session/token validation?
6. Does the fixture name clearly convey its default identity, e.g., `adminMockMvc`?

## 9. Suggestions for Organizing Test Fixtures

A readable structure is creating a factory method for different MockMvc variants:

~~~java
private MockMvc buildMockMvc(RequestPostProcessor... defaults) {
    MockHttpServletRequestBuilder defaultBuilder = get("/")
        .accept(MediaType.APPLICATION_JSON);

    for (RequestPostProcessor processor : defaults) {
        defaultBuilder.with(processor);
    }

    return webAppContextSetup(context)
        .defaultRequest(defaultBuilder)
        .apply(springSecurity())
        .build();
}
~~~

This example requires importing `MockHttpServletRequestBuilder`, `RequestPostProcessor`, and static `get`, `springSecurity`. You can create:

~~~java
MockMvc anonymousByDefault = buildMockMvc();
MockMvc adminByDefault = buildMockMvc(user("admin").roles("ADMIN"));
~~~

However, a factory method is only helpful when the team agrees on conventions. For security tests, prefer default fixtures without an identity; name privileged instances explicitly and never pass them into anonymous tests.

In a large suite, you can create clearly named helpers:

- `buildUnauthenticatedMvc()` — sets no user.
- `buildMvcWithAdmin()` — used only for admin tests.
- `buildMvcWithDefaultHeaders()` — sets only headers/encoding/locale, attaching no authentication.

Avoid a generic helper named `buildMockMvc()` that silently attaches admin, because test authors easily overlook that side effect.

## 10. Practice Exercises

**Exercise 1 — Create a false positive test.** Configure `defaultRequest(get("/").with(user("admin").roles("ADMIN")))`. Write a test calling `/api/admin` and observe why the request is no longer anonymous even though the test method declares no user.

**Exercise 2 — Separate fixtures.** Create `commonMockMvc` with only the `Accept` header, and `adminMockMvc` with a default admin. Write an anonymous test getting 401 and an admin test getting 200 on the right instances.

**Exercise 3 — Compare roles.** Use `commonMockMvc` to send `VIEWER` and `ADMIN` sequentially via `.with(user(...))`. Verify 403 and 200 outcomes.

**Exercise 4 — Test CSRF.** Try putting `csrf()` in the default request and observe the impact on a missing-token test. Then remove the default token and attach `with(csrf())` only to the valid request.

**Exercise 5 — Distinguish mock from login.** Compare a request with a default mock user against a real login test using session/cookies. Explicitly note which behavior each test proves.

## 11. Key Takeaways

`defaultRequest(...)` reduces repetition by merging properties from a baseline request builder into every request of a MockMvc instance. This is helpful for shared headers, locale, or encoding. Yet when `user(...)`, `jwt()`, `authentication(...)`, or `csrf()` is set as default, every test using that instance can have its preconditions altered.

**Keep shared MockMvc instances free of default identities.** Place identities and CSRF tokens directly on the requests that need them; if many tests genuinely require the same role, create a dedicated instance whose name clearly reflects that privilege. That way, anonymous, insufficient-permission, and missing-CSRF cases continue testing the exact scenarios they describe.
