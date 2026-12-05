# Empty Context vs. AnonymousAuthenticationToken

Calling `SecurityContextHolder.getContext().getAuthentication()` and getting `null` means there is no `Authentication` in the current context yet. However, in an HTTP request protected by Spring Security, an unauthenticated user may be represented by an `AnonymousAuthenticationToken` object. These two states are related, yet **they are not synonymous**.

Distinguishing them helps you write accurate authentication and authorization tests: a plain test may be running before any security filter establishes an identity; an HTTP request that has passed through `AnonymousAuthenticationFilter` may already carry an anonymous token. In the **SPRING_SECURITY_TESTING** module, this lesson belongs to the **Context and Lifecycle** chapter, explaining `SecurityContext` states on Servlet, how Spring Security recognizes anonymous users, and how to verify them with `@WithAnonymousUser`, `MockMvc`, and appropriate assertions.

## 1. Two States to Distinguish

### Empty Context

An empty `SecurityContext` is still a valid context object, simply without an authentication yet:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();

assertThat(context).isNotNull();
assertThat(context.getAuthentication()).isNull();
~~~

Under the default `MODE_THREADLOCAL` strategy, calling `SecurityContextHolder.getContext()` when the current thread has no context yet creates and stores an empty context for use. Thus, `getContext()` normally does not return `null`; what is `null` is `getAuthentication()`.

Situations where you may observe an empty context:

- A plain unit test has just started and has not set any identity yet.
- A test called `SecurityContextHolder.clearContext()` to clean up state.
- Test code just installed a fresh `SecurityContext` via `createEmptyContext()` without setting an authentication yet.
- Code is executing before the security filter chain sets an authentication for the request.
- The application disabled anonymous support and the request is unauthenticated, so the filter does not create an anonymous token.

An empty context tells you that **the current holder contains no authentication yet**. It does not tell you whether the request has passed through security filters, nor does it by itself determine whether an endpoint should return `401` or `403`.

### AnonymousAuthenticationToken

`AnonymousAuthenticationToken` is an `Authentication` implementation used by Spring Security to represent an anonymous user. In the default configuration, `AnonymousAuthenticationFilter` creates this token when a request has no authentication and anonymous support is enabled.

A default token typically contains:

| Component | Typical value |
| --- | --- |
| Object type | `AnonymousAuthenticationToken` |
| Principal | `anonymousUser` |
| Authority | `ROLE_ANONYMOUS` |
| `getName()` | `anonymousUser` |
| `isAuthenticated()` | `true` |
| Security meaning | Request is identified as anonymous, not a logged-in user |

Verification example:

~~~java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

assertThat(authentication)
        .isInstanceOf(AnonymousAuthenticationToken.class);
assertThat(authentication.getName()).isEqualTo("anonymousUser");
assertThat(authentication.isAuthenticated()).isTrue();
~~~

The most common point of confusion is that `isAuthenticated()` returns `true` for an anonymous token. That reflects the authentication object's state within Spring Security's mechanism; it **does not mean the user is fully logged in** or authorized to access resources requiring an authenticated user.

## 2. When Does AnonymousAuthenticationFilter Create the Token?

In the Servlet filter chain, `AnonymousAuthenticationFilter` runs after standard authentication mechanisms. If `SecurityContext` does not yet hold an `Authentication`, the filter creates an `AnonymousAuthenticationToken` and places it into the current context. If an authentication already exists, the filter does not replace it with an anonymous token.

You can visualize this as:

~~~text
HTTP request
    │
    ▼
SecurityContextHolderFilter
    │ loads SecurityContext for the request
    ▼
Authentication filters
    │ may set Authentication for an authenticated user
    ▼
AnonymousAuthenticationFilter
    │
    ├─ Authentication already present ──► keeps existing context
    │
    └─ No Authentication yet ────────────► creates AnonymousAuthenticationToken
                                           principal = anonymousUser
                                           authority = ROLE_ANONYMOUS
    │
    ▼
Authorization filter / downstream components
    │
    ▼
Controller or response from security exception handling
~~~

This diagram illustrates the typical Servlet configuration flow. The exact filter positions and filters present depend on configuration, authentication mechanisms, and Spring Security version. If the application disables anonymous support or alters the filter chain, unauthenticated requests may not receive an anonymous token.

Anonymous authentication mainly gives security components an explicit representation for the anonymous state. It does not create an account, persist a login session, or verify credentials.

## 3. Why Does Spring Security Need an Anonymous Token?

Without anonymous support, application and security code would constantly have to branch between "authentication present" and "no authentication". An anonymous token gives an unauthenticated request a uniform `Authentication` object that authorization and exception-handling components can evaluate consistently.

For example:

- `permitAll()` can allow the request even with no logged-in user.
- `authenticated()` requires a fully authenticated user; an anonymous token does not satisfy this requirement.
- `hasRole("READER")` does not grant `ROLE_READER` to an anonymous token by default.
- `hasAuthority("ROLE_ANONYMOUS")` can match the anonymous authority if the application keeps the default authority; however, you should not use this authority as a substitute for proper authentication policies.

Spring Security uses `AuthenticationTrustResolver` to distinguish anonymous users from other trust levels. This is crucial because `AnonymousAuthenticationToken.isAuthenticated()` is `true`, yet `authenticated()` rules must still reject anonymous users.

## 4. Use AuthenticationTrustResolver Instead of Checking Only isAuthenticated()

If you only write:

~~~java
boolean authenticated = authentication != null
        && authentication.isAuthenticated();
~~~

then an anonymous token also causes `authenticated` to evaluate to `true`. This is a frequent logic bug when writing custom security checks or test assertions.

Use `AuthenticationTrustResolver` to detect anonymous tokens:

~~~java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;

AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

boolean anonymous = trustResolver.isAnonymous(authentication);
~~~

Complete inspection example:

~~~java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

if (authentication == null) {
    // No Authentication is in the current context yet.
} else if (trustResolver.isAnonymous(authentication)) {
    // Anonymous Authentication is present, not a logged-in user.
} else if (authentication.isAuthenticated()) {
    // Authentication is authenticated according to its state.
}
~~~

In production applications, prefer using the authorization DSL and method security rather than reimplementing authentication checks with conditional branches. `AuthenticationTrustResolver` is helpful when inspecting state or writing tests for components integrating with Spring Security.

## 5. Comparing Lifecycles in Tests vs. HTTP Requests

A single test can observe two different states depending on where the assertion sits:

~~~text
JUnit thread before the request
    │
    ▼
SecurityContextHolder.getContext()
    └─ Authentication = null
       (empty context, no identity set yet)
    │
    ▼
MockMvc.perform(GET /public)
    │
    ▼
Security filter chain
    ├─ SecurityContextHolderFilter loads context
    ├─ AnonymousAuthenticationFilter creates anonymous token
    ├─ AuthorizationFilter evaluates access
    └─ Controller can receive AnonymousAuthenticationToken
    │
    ▼
End of request
    └─ request context is cleared according to filter lifecycle
~~~

Thus, the same test thread can see `Authentication == null` before calling `MockMvc.perform(...)`, while the controller receives an `AnonymousAuthenticationToken` when the request runs through the filter chain with anonymous support enabled.

You should also distinguish the test holder from the request context. `@WithAnonymousUser` can place an anonymous context on the test via the Spring TestContext listener; when `MockMvc` has Spring Security integrated, that test context can be fed into the request. Conversely, a request with no user attached that runs through the security filters can independently receive an anonymous token from `AnonymousAuthenticationFilter`.

## 6. Testing an Empty Context Programmatically

When the goal is to verify initial state or context cleanup, you can create an empty context explicitly:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class EmptySecurityContextTest {

    @AfterEach
    void cleanup() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void newContextHasNoAuthentication() {
        SecurityContext context =
                SecurityContextHolder.createEmptyContext();

        assertThat(context).isNotNull();
        assertThat(context.getAuthentication()).isNull();

        SecurityContextHolder.setContext(context);

        assertThat(SecurityContextHolder.getContext()).isSameAs(context);
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication()).isNull();
    }
}
~~~

In this example, `createEmptyContext()` only creates a new context; it does not attach it to the holder automatically. The `setContext(context)` call installs it on the current thread. Afterward, `clearContext()` cleans up the holder in `@AfterEach` so other tests do not inherit leftover state.

Do not assert that `SecurityContextHolder.getContext()` returns `null` after `clearContext()`. Under the default strategy, the next call to `getContext()` creates a new empty context. Check `getAuthentication()`, or inspect state before calling `getContext()` again if your goal is verifying cleanup.

## 7. Testing Anonymous Tokens with @WithAnonymousUser

`@WithAnonymousUser` belongs to `spring-security-test` and is handled by `WithSecurityContextTestExecutionListener`. It creates a mock anonymous authentication for the test. This annotation is useful when testing services or method security as an anonymous caller without sending an HTTP request.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.test.context.junit.jupiter.SpringExtension;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(SpringExtension.class)
class AnonymousUserTest {

    @Test
    @WithAnonymousUser
    void listenerSetsAnonymousAuthentication() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication)
                .isInstanceOf(AnonymousAuthenticationToken.class);
        assertThat(authentication.getName()).isEqualTo("anonymousUser");
        assertThat(authentication.getAuthorities())
                .extracting("authority")
                .contains("ROLE_ANONYMOUS");
        assertThat(authentication.isAuthenticated()).isTrue();
    }
}
~~~

This test verifies the anonymous object created by the listener, not the behavior of `AnonymousAuthenticationFilter` during an HTTP request. When the goal is testing the filter chain, use `MockMvc` with security filters integrated.

You can place `@WithMockUser` at the class level and override one test with `@WithAnonymousUser`:

~~~java
@WithMockUser(username = "lan", roles = "READER")
class MixedIdentityTests {

    @Test
    void readerIsDefault() {
        // Default Authentication is "lan".
    }

    @Test
    @WithAnonymousUser
    void thisMethodRunsAsAnonymous() {
        // This method uses AnonymousAuthenticationToken.
    }
}
~~~

Method-level annotations isolate anonymous test cases from the class-level default identity.

## 8. Testing Anonymous Requests with MockMvc

For Servlet HTTP requests, `AnonymousAuthenticationFilter` must be present in `MockMvc`'s filter chain. Spring Boot typically configures the filters when using `@AutoConfigureMockMvc`; if building `MockMvc` manually, apply `springSecurity()`.

A built-in request post-processor is `anonymous()`:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;

mockMvc.perform(get("/api/profile").with(anonymous()))
        .andExpect(status().isUnauthorized());
~~~

The `401` result depends on the endpoint and entry point, such as an HTTP Basic configuration. With form login, the response may be a `302` redirect. If the endpoint is `permitAll()`, an anonymous request can succeed with `200`.

The test class below assumes the application has a `GET /api/profile` endpoint requiring `authenticated()` and configures HTTP Basic:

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
class AnonymousHttpSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCannotAccessProtectedEndpoint() throws Exception {
        mockMvc.perform(get("/api/profile").with(anonymous()))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedUserCanAccessEndpoint() throws Exception {
        mockMvc.perform(get("/api/profile").with(user("lan").roles("READER")))
                .andExpect(status().isOk());
    }
}
~~~

Both tests above assume `/api/profile` requires an authenticated user, and the HTTP Basic entry point returns `401` for anonymous requests. The `anonymous()` request post-processor attaches an anonymous authentication to the request; `user("lan")` attaches a mocked user. Both test HTTP-layer authorization when the filter chain is enabled.

Do not run `standaloneSetup(controller)` without security filters and conclude that the anonymous filter worked. Without filters running, the controller may receive a different value or requests will bypass real policy enforcement.

## 9. Observing the Anonymous Token in a Controller

To see the difference between the pre-request context and the in-request context, you can use an illustrative endpoint. Suppose `GET /api/identity` is configured with `permitAll()`:

~~~java
@RestController
class IdentityController {

    @GetMapping("/api/identity")
    Map<String, Object> identity(Authentication authentication) {
        return Map.of(
                "name", authentication == null ? "none" : authentication.getName(),
                "type", authentication == null
                        ? "none" : authentication.getClass().getSimpleName(),
                "authenticated", authentication != null
                        && authentication.isAuthenticated()
        );
    }
}
~~~

When calling the endpoint with no user attached and anonymous support enabled, the controller can receive an `AnonymousAuthenticationToken`, name `anonymousUser`, and field `authenticated` equal to `true`. That is why the example's custom `authenticated` JSON field **should not be used as a criterion for determining whether a user is logged in**.

If you want to return explicit anonymous information, you can use `AuthenticationTrustResolver`:

~~~java
AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

boolean anonymous = trustResolver.isAnonymous(authentication);
~~~

In production applications, avoid exposing authentication class names or unnecessary internal details through debug endpoints. This example is purely to illustrate in-request state; test authorization through allow/deny outcomes rather than building security diagnostic endpoints.

## 10. Impact on Authorization and HTTP Status

The difference between an empty context and an anonymous token becomes clear during authorization and exception handling:

| Scenario | Security state | Typical behavior |
| --- | --- | --- |
| Before filters set authentication | `Authentication == null` | Not enough information yet to conclude the request was classified as anonymous |
| Request passed through anonymous filter | `AnonymousAuthenticationToken` | Classified as anonymous |
| `permitAll()` rule | Does not require login | Permits anonymous as well |
| `authenticated()` rule | Requires a fully authenticated user | Anonymous is denied |
| `hasRole("READER")` rule | Requires `ROLE_READER` authority | Anonymous lacks the authority by default |
| Authenticated user lacking the role | Non-anonymous Authentication, missing authority | Typically returns `403 Forbidden` |
| Anonymous blocked on protected endpoint | Authentication classified as anonymous by trust resolver | Exception handling typically invokes authentication entry point: `401` or redirect |

In the default filter chain, `ExceptionTranslationFilter` uses `AuthenticationTrustResolver` to distinguish anonymous requests from authenticated-but-unauthorized requests. For anonymous requests, the framework usually initiates authentication via `AuthenticationEntryPoint`. For authenticated users lacking permissions, `AccessDeniedHandler` typically handles the failure and returns `403`.

The final HTTP status code also depends on the entry point, access denied handler, authentication mechanism, and endpoint configuration. Therefore, when writing tests, state assumptions explicitly—such as HTTP Basic, form login, or a custom entry point—so `401`/`302`/`403` assertions remain meaningful.

## 11. Anonymous Support Can Be Customized or Disabled

Spring Security enables anonymous support in standard HTTP configurations. However, an application can customize or disable it:

~~~java
http.anonymous(anonymous -> anonymous.disable());
~~~

When anonymous support is disabled, the filter does not create an `AnonymousAuthenticationToken`. Requests without credentials may leave `SecurityContextHolder` with no authentication, depending on other filters and mechanisms in the application.

You can also customize the anonymous principal or authorities:

~~~java
http.anonymous(anonymous -> anonymous
        .principal("guest")
        .authorities("ROLE_GUEST"));
~~~

When customized, do not assume the name is always `anonymousUser` or the authority is always `ROLE_ANONYMOUS`. Base your tests on the application's actual policy or configuration values. If an authorization rule uses `hasRole("GUEST")`, a custom anonymous token carrying `ROLE_GUEST` would be permitted by that rule; think carefully before granting privileges to every anonymous request.

Disabling anonymous support does not make endpoints secure automatically. Authorization rules must still be declared explicitly, and tests must verify request outcomes against the actual configuration.

## 12. Comparison with Reactive and WebTestClient

In WebFlux, you do not use ThreadLocal-based `SecurityContextHolder` to read the pipeline context. Spring Security Reactive propagates the context through Reactor Context and provides `ReactiveSecurityContextHolder`. The counterpart to Servlet's `AnonymousAuthenticationFilter` is `AnonymousAuthenticationWebFilter`: when a request pipeline has no authentication yet and anonymous support is enabled, the filter provides an anonymous authentication to downstream processing.

You can read the authentication in a reactive pipeline as follows:

~~~java
Mono<Authentication> authentication =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication);
~~~

If there is no security context in Reactor Context, `ReactiveSecurityContextHolder.getContext()` may complete empty (`Mono.empty()`). If the request has passed through the anonymous web filter, the pipeline can receive a `SecurityContext` containing an `AnonymousAuthenticationToken`. Thus, in Reactive as well, you must distinguish **no context in Reactor Context** from **a context containing anonymous authentication**.

With `WebTestClient`, a request without an attached user is processed by the filter chain according to the application's anonymous configuration. When you want to simulate an authenticated user, use configurers such as `mockUser(...)`; do not rely on `SecurityContextHolder` on the test thread to infer identity inside the pipeline.

~~~java
webTestClient.get()
        .uri("/api/profile")
        .exchange()
        .expectStatus().isUnauthorized();
~~~

The snippet above assumes the endpoint requires authentication and the entry point is configured to return `401`. Results may differ if the application uses form login, a custom entry point, or disables anonymous support. In reactive method security tests, `@WithAnonymousUser` can be populated into Reactor Context via `ReactorContextTestExecutionListener`; that is a test-specific mechanism, while HTTP filters still govern WebFlux requests.

## 13. Common Misconceptions

| Misconception | Reality | Proper way to verify |
| --- | --- | --- |
| `getAuthentication() == null` means the request is anonymous | It only means the current context has no authentication yet | Observe the request after filters or use `@WithAnonymousUser`/`anonymous()` |
| `AnonymousAuthenticationToken.isAuthenticated()` means logged-in user | Anonymous tokens typically return `true` | Use `AuthenticationTrustResolver.isAnonymous(...)` |
| `SecurityContextHolder.getContext()` returns null after `clearContext()` | Under the default strategy, the next call may create a new empty context | Check `getAuthentication()`, do not assert context is null |
| `@WithAnonymousUser` tests the anonymous filter | It sets the test context via a listener | Send a `MockMvc` request through the filter chain to test the filter |
| A `401` response proves `Authentication` was null | A filter may have created an anonymous token and exception handling invoked the entry point | Inspect both in-request context and HTTP response if needed |
| A `403` response always means the user was logged in | CSRF or other configurations can also produce `403` | Inspect response, CSRF, and authorization rules |
| `ROLE_ANONYMOUS` is a real guest user role | It is the default authority used to mark anonymous requests | Customize and check authorities per configuration; do not grant sensitive permissions to anonymous |

## 14. Practice Exercise

Create a Servlet application with an `/api/profile` endpoint requiring `authenticated()` and a `/public` endpoint using `permitAll()`. Keep default Spring Security anonymous support enabled, then perform:

1. Write a plain test creating a new `SecurityContext` via `SecurityContextHolder.createEmptyContext()`, verifying the context is non-null while authentication is null.
2. Call `SecurityContextHolder.clearContext()` in cleanup and explain why you should not assert `getContext()` is null on a subsequent call.
3. Use `@WithAnonymousUser` to inspect `AnonymousAuthenticationToken`, its principal, and its authority.
4. Use `MockMvc` with `.with(anonymous())` to call `/public`, verifying the request is allowed.
5. Call `/api/profile` as anonymous and as a `READER` user; verify the responses matching HTTP Basic.
6. Use `AuthenticationTrustResolverImpl` to demonstrate that an anonymous token has `isAuthenticated() == true` yet is still classified as anonymous.
7. Disable anonymous support in a separate test configuration and observe the difference on unauthenticated requests.
8. Try customizing the anonymous principal/authority; evaluate the effect on `hasRole` and `hasAuthority` rules.

After completing the exercise, make sure you can answer: **Does a context exist? Does an Authentication exist? If so, how does the trust resolver classify it?** These three questions prevent confusing internal context state with an HTTP request's identity.

## References

- [Spring Security — Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html)
- [Spring Security API — AnonymousAuthenticationToken](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/AnonymousAuthenticationToken.html)
- [Spring Security API — AuthenticationTrustResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/AuthenticationTrustResolver.html)
- [Spring Security API — AnonymousAuthenticationFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/AnonymousAuthenticationFilter.html)
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
