# Clearing SecurityContext on authentication failure

In a Spring Security application, authentication failure is more than returning `401 Unauthorized`. If a custom filter leaves a stale `Authentication` in `SecurityContext`, a failed request could continue through downstream layers as a logged-in user, or a subsequent request could observe the wrong identity due to mismanaged context. Therefore, security tests must verify **HTTP status, context cleanup, and the absence of unauthorized business execution**.

This lesson belongs to the **Custom Filters and Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module. You verify authentication, authorization, and real HTTP protection with `spring-security-test` for Servlet and Reactive, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed/denied cases. Here the focus is handling **authentication failure** in custom filters: when to call `SecurityContextHolder.clearContext()`, when persisted state must also be cleared, the Reactive equivalent, and how to write tests that catch retained-context bugs.

> **Security invariant:** If a required authentication mechanism determines that a request is **invalid**, that request must never reuse an existing `Authentication` to continue along the success branch, must never execute protected business operations, and must be handled via the appropriate failure handler or entry point. Clearing the request context does not automatically revoke access tokens or destroy all existing sessions.

## 1. Distinguishing authentication failure from authorization denial

These two situations share similar HTTP responses under some configurations, yet must be handled differently:

- **Authentication failure:** The supplied credentials are wrong or cannot be verified—for example, an invalid API key, invalid JWT signature, wrong password, or expired token. No trusted `Authentication` may be constructed from those credentials.
- **Authorization denial:** The identity has been verified, yet lacks the required permission, scope, role, or resource ownership—for example, valid user Alice attempting to read Bob's profile. Here, clearing authentication is not automatically necessary: knowing who was denied is even useful for auditing and policy enforcement.

| State | Example | Typical outcome | What needs to be cleared? |
|---|---|---|---|
| No credentials | Missing `X-Api-Key`/Bearer | `401` if endpoint requires login | Do not create a fake context; let entry point handle |
| Invalid credentials | Wrong API key, bad JWT signature | `401` | Discard temporary authentication, stop success branch |
| Expired credentials | JWT `exp` has passed | `401` | Do not use expired tokens to build identity |
| Valid credentials, missing scope | Token lacks `reports.read` | `403` | Preserve authorization semantics; do not log out by default |
| Valid credentials, wrong owner | User A reads B's record | `403` or `404` per contract | Do not modify record; do not infer session deletion |
| Failed login in stateful session | Wrong password / OIDC callback | Failure handling per flow | Clear attempt context; clear saved session **only if policy requires** |

`ExceptionTranslationFilter` and authentication entry points generally help translate errors into HTTP responses, but not every custom authentication filter sits where its errors are caught by that filter. Whichever authentication mechanism produces an error must ensure **the failure path is handled completely**.

## 2. Where SecurityContext lives and who is responsible for clearing it

In Servlet applications, `SecurityContextHolder` defaults to `MODE_THREADLOCAL`. Common code:

```java
Authentication current =
        SecurityContextHolder.getContext()
                .getAuthentication();
```

That value belongs to the **current thread**, not a global object to be shared arbitrarily across requests. Spring Security uses filters to establish, restore, and clear `SecurityContext` around the request lifecycle. In Spring Security 6 configurations, distinguish two mechanisms:

- `SecurityContextHolderFilter`: reads `SecurityContext` via `SecurityContextRepository`, places it in the holder for the scope of the request, and clears the holder after the filter chain finishes. This model **requires explicit context saving** when persistence is needed.
- `SecurityContextPersistenceFilter`: the older model that could automatically save the context back to the repository at the end of a request depending on configuration. Do not assume all projects use the same filter or saving lifecycle.
- `SecurityContextRepository`: may be session-based, request-attribute-based, or `NullSecurityContextRepository` for stateless apps. This handles **cross-request persistence**, distinct from the in-flight ThreadLocal.

```mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityContextHolderFilter / context loader"]
    B --> C["Custom authentication filter"]
    C --> D{"Credentials provided?"}
    D -->|No| E["Continue to authorization"]
    D -->|Yes| F{"Authentication succeeded?"}
    F -->|Yes| G["Create new SecurityContext"]
    G --> H["Continue filter chain"]
    F -->|No| I["clearContext()"]
    I --> J["Entry point / failure handler"]
    J --> K["401, never enters controller"]
    E --> L["Authorization checks"]
    H --> L
    L --> M["Controller if permitted"]
    L --> N["401/403 if denied"]
    M --> O["Request ends: holder cleared"]
    K --> O
    N --> O
```

**Separate three distinct actions:**

1. `SecurityContextHolder.clearContext()` clears the context bound to the **current processing thread/request** in the holder.
2. `SecurityContextRepository.saveContext(emptyContext, request, response)` or logout/session invalidation acts on the **persisted context** according to the repository/policy.
3. Token revocation, refresh token revocation, or identity-provider state changes are **external processes**; they do not happen merely by calling `clearContext()`.

A stateless API using JWT typically does not store authentication in a session; when a token is invalid, the goal is not to authenticate the request, not to create a session, and not to proceed into business logic. A stateful web app with a pre-existing valid session needs an explicit policy: **does an invalid credential in one request erase the entire prior login session?** It should not always be erased.

## 3. Classic bug: filter fails yet keeps an old authentication

Suppose a hand-written filter reads the `X-Api-Key` header. A common bug is:

```java
// INTENTIONALLY WRONG: anti-pattern example, do not put in an app.
try {
    Authentication authentication =
            apiKeyAuthenticator.authenticate(
                    request.getHeader("X-Api-Key"));

    SecurityContextHolder.getContext()
            .setAuthentication(authentication);
} catch (AuthenticationException ex) {
    // Ignore the error and continue!
}

filterChain.doFilter(request, response);
```

If `SecurityContextHolder` already holds Alice from an older mechanism, a test setup, or a prior cleanup bug, a request with an invalid API key can still reach the controller with Alice's authentication. Even when no previous user existed, silently continuing after an error breaks the endpoint's fail-closed requirement.

Another anti-pattern:

```java
// INTENTIONALLY WRONG: error is turned into a status without stopping the filter.
catch (AuthenticationException ex) {
    response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
}

filterChain.doFilter(request, response);
```

Setting `401` **does not prevent** downstream side effects if the code still calls `filterChain.doFilter`. Controllers/services can still write data, emit events, or render content before the response finishes.

**Invariant rules for the failure branch of a custom authentication filter:**

- Never construct a successful `Authentication` from rejected credentials.
- If the filter touched the context or needs to remove any authentication from the failed attempt, clear it with `SecurityContextHolder.clearContext()`.
- Invoke the appropriate `AuthenticationEntryPoint` or `AuthenticationFailureHandler`.
- **`return` immediately**; never call the downstream filter chain on the failure branch.
- Never write raw credentials into logs or error bodies.
- Include control tests showing valid credentials reach the controller and invalid credentials are blocked **before** the controller.

## 4. Safe Servlet custom filter pattern for requests requiring an API key

Let's build an illustrative API: `GET /api/private` requires an authenticated identity via the `X-Api-Key` header. This pattern intentionally chooses the policy: **whenever an API key header is sent and invalid, return 401 without falling back to another authentication mechanism in the same request**.

### 4.1. Credential verification boundary

Separate API key verification from the filter:

```java
public interface ApiKeyAuthenticator {
    Authentication authenticate(String rawApiKey)
            throws AuthenticationException;
}
```

In production, implementations may query an API-key hash store or call a dedicated service, provided it is a **trusted source**. If the key is invalid, throw an `AuthenticationException` such as `BadCredentialsException`. If valid, return an `Authentication` with `isAuthenticated() == true` and verified principal/authorities.

**Do not** take roles, usernames, or tenants from another arbitrary client-sent header and place them straight into `Authentication`. Only successfully verified credentials justify granting permissions. Never include `rawApiKey` or secrets in exception messages exposed to clients.

### 4.2. Filter handling success and failure in two distinct branches

```java
public final class ApiKeyAuthenticationFilter
        extends OncePerRequestFilter {

    private final ApiKeyAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    public ApiKeyAuthenticationFilter(
            ApiKeyAuthenticator authenticator,
            AuthenticationEntryPoint entryPoint) {
        this.authenticator = authenticator;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String rawKey = request.getHeader("X-Api-Key");

        if (rawKey == null) {
            // No key: let authorization decide whether
            // the endpoint permits anonymous access.
            filterChain.doFilter(request, response);
            return;
        }

        Authentication authenticated;

        try {
            authenticated =
                    authenticator.authenticate(rawKey);

            if (authenticated == null
                    || !authenticated.isAuthenticated()) {
                throw new BadCredentialsException(
                        "Invalid API key");
            }
        } catch (AuthenticationException failure) {
            // Clear any existing authentication on the request thread;
            // never continue the filter chain.
            SecurityContextHolder.clearContext();

            entryPoint.commence(
                    request, response, failure);
            return;
        }

        SecurityContext newContext =
                SecurityContextHolder.createEmptyContext();
        newContext.setAuthentication(authenticated);
        SecurityContextHolder.setContext(newContext);

        filterChain.doFilter(request, response);
    }
}
```

Key imports:

```java
import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;
```

**Why is the code structured this way?**

1. When the header is **absent**, the filter does not authenticate on its own; `/api/private` still requires `.authenticated()` to reject anonymous requests.
2. When the header is **present yet blank/invalid**, the authenticator must reject it. Never treat an empty string as "missing header" to skip validation.
3. Set the context **only after** obtaining a trusted `Authentication`. If the provider errors, no new context is created.
4. Create a **new `SecurityContext`** rather than fetching and mutating an existing one. This avoids inadvertently mutating a context shared or snapshotted by persistence mechanisms.
5. The `catch` block wraps **only authentication**. Do not wrap `filterChain.doFilter` in this `try`, because an `AuthenticationException` from a later layer may need that layer's own handling.
6. `entryPoint.commence(...)` produces the error response; `return` guarantees the controller is never called after failure.
7. End-of-request lifecycle is managed by Spring Security's filter chain. For stateless APIs, the filter **does not persist** authentication into a session.

This example only illustrates API key authentication. Spring Security also provides built-in mechanisms such as Basic, Bearer/JWT, form login, OAuth2 Login, `AuthenticationFilter`, and `AuthenticationWebFilter`; prefer built-in mechanisms whenever they meet requirements rather than writing a filter from scratch.

### 4.3. Filter order and why not throw an error expecting ExceptionTranslationFilter

A custom filter added via `.addFilterBefore(filter, UsernamePasswordAuthenticationFilter.class)` often executes **before** `ExceptionTranslationFilter`. In that case, directly throwing `AuthenticationException` assuming `ExceptionTranslationFilter` will catch it can fail, because the exception-translating filter sits **after** the throwing filter.

The pattern above handles errors **directly inside the filter** via `AuthenticationEntryPoint`. Another option is using `AuthenticationFilter` with an `AuthenticationConverter`, `AuthenticationManager`, and standard success/failure handlers; then the framework manages the error path and context.

What matters is not which filter choice is "always right", but choosing **the right position, the right handler, and the right chain contract**, then verifying with real requests.

## 5. SecurityFilterChain configuration for a stateless API

In this example, session authentication persistence is unnecessary. Instantiate the filter inside the `SecurityFilterChain` bean to avoid registering it simultaneously as a standalone servlet filter.

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            ApiKeyAuthenticator authenticator)
            throws Exception {

        AuthenticationEntryPoint entryPoint =
                new HttpStatusEntryPoint(
                        HttpStatus.UNAUTHORIZED);

        ApiKeyAuthenticationFilter apiKeyFilter =
                new ApiKeyAuthenticationFilter(
                        authenticator, entryPoint);

        return http
                .securityContext(security -> security
                        .securityContextRepository(
                                new NullSecurityContextRepository()))
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .httpBasic(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .exceptionHandling(exceptions -> exceptions
                        .authenticationEntryPoint(entryPoint))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/private")
                            .authenticated()
                        .anyRequest().denyAll())
                .addFilterBefore(
                        apiKeyFilter,
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
```

Imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.security.web.AuthenticationEntryPoint;
```

**Do not disable CSRF automatically just to make tests pass.** The example here uses GET; if an API is genuinely stateless and authenticates solely via headers not auto-sent by browsers, the CSRF policy may differ from a cookie/session model. Decide based on your threat model and test write operations separately.

**Do not let the filter register twice.** If a `OncePerRequestFilter` is also a `Filter` bean auto-registered by Spring Boot into the servlet container while also added to Spring Security's filter chain, it can run in the wrong position or twice. This pattern creates the filter with `new` inside chain config to prevent auto-registration. For filters that must be Spring beans, use `FilterRegistrationBean` to disable standalone servlet registration where appropriate.

### 5.1. Illustrative controller

```java
@RestController
class PrivateController {

    @GetMapping("/api/private")
    Map<String, String> privateResource(
            Authentication authentication) {

        return Map.of(
                "principal", authentication.getName(),
                "data", "PRIVATE_MARKER");
    }
}
```

Imports:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
```

`PRIVATE_MARKER` is simply an intentional marker string to verify no body leaks. In a real API, protection by role/scope and resource ownership at the service/repository layers must also be tested. `.authenticated()` does not automatically permit everyone to read every record.

## 6. Testing context cleanup directly at the filter unit-test level

The unit test below tests the **failure branch** by intentionally placing an old authentication on the test thread, then sending an invalid API key. This directly measures `clearContext()`, complementing the HTTP integration tests in the next section.

```java
class ApiKeyAuthenticationFilterTest {

    @AfterEach
    void clearTestThread() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void invalidKeyClearsStaleThreadAuthentication()
            throws Exception {

        Authentication stale =
                UsernamePasswordAuthenticationToken
                        .authenticated(
                                "old-alice",
                                null,
                                AuthorityUtils
                                    .createAuthorityList(
                                            "ROLE_USER"));

        SecurityContext staleContext =
                SecurityContextHolder.createEmptyContext();
        staleContext.setAuthentication(stale);
        SecurityContextHolder.setContext(staleContext);

        ApiKeyAuthenticator rejectAll =
                key -> {
                    throw new BadCredentialsException(
                            "Invalid key");
                };

        ApiKeyAuthenticationFilter filter =
                new ApiKeyAuthenticationFilter(
                        rejectAll,
                        new HttpStatusEntryPoint(
                                HttpStatus.UNAUTHORIZED));

        MockHttpServletRequest request =
                new MockHttpServletRequest(
                        "GET", "/api/private");
        request.addHeader("X-Api-Key", "wrong-key");

        MockHttpServletResponse response =
                new MockHttpServletResponse();

        AtomicBoolean downstreamReached =
                new AtomicBoolean(false);

        filter.doFilter(
                request,
                response,
                (req, res) ->
                        downstreamReached.set(true));

        assertThat(response.getStatus())
                .isEqualTo(401);

        assertThat(downstreamReached.get()).isFalse();

        assertThat(SecurityContextHolder.getContext()
                .getAuthentication()).isNull();
    }
}
```

Imports:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

import static org.assertj.core.api.Assertions.assertThat;
```

**Why is this test valuable?**

- Before running the filter, `SecurityContextHolder` intentionally holds `old-alice`.
- The filter receives invalid credentials and enters the failure branch.
- The test asserts that the `Authentication` on the **current thread** has been removed.
- The test asserts that the downstream `FilterChain` **was not called**.
- The test asserts status `401`.

However, this is only a **unit test of the custom filter**. It does not prove that a session repository was cleared, that `SecurityContextHolderFilter` runs in the right order, or that real HTTP requests pass through the entire chain. Verifying those requires integration tests.

### 6.1. Testing missing credentials without mocking identity

Another test should call the filter when the header is absent and confirm this branch invokes the chain:

```java
@Test
void noApiKeyDelegatesToAuthorizationLayer()
        throws Exception {

    ApiKeyAuthenticator authenticator = key -> {
        throw new AssertionError(
                "Must not be called when header is missing");
    };

    ApiKeyAuthenticationFilter filter =
            new ApiKeyAuthenticationFilter(
                    authenticator,
                    new HttpStatusEntryPoint(
                            HttpStatus.UNAUTHORIZED));

    MockHttpServletRequest request =
            new MockHttpServletRequest(
                    "GET", "/api/private");
    MockHttpServletResponse response =
            new MockHttpServletResponse();

    AtomicBoolean nextCalled = new AtomicBoolean();

    filter.doFilter(request, response,
            (req, res) -> nextCalled.set(true));

    assertThat(nextCalled.get()).isTrue();
}
```

This **does not mean** `/api/private` allows anonymous access. When running through the full `SecurityFilterChain`, `.authenticated()` still rejects requests without credentials. Here the filter simply ignores requests outside its credential scope.

## 7. MockMvc integration: testing real success, failure, and subsequent requests

At the integration level, load the `SecurityFilterChain`, controller, and API key verification bean; avoid bypassing the filter with `.with(user())` or `@WithMockUser` in cases testing invalid credentials.

The sample test uses a mocked `ApiKeyAuthenticator` **only at the key-lookup boundary**, while keeping the custom filter and chain real.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ApiKeyAuthenticationIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validApiKeyAccessesProtectedResource()
            throws Exception {

        mockMvc.perform(get("/api/private")
                    .header("X-Api-Key",
                            "test-key-alice"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.principal")
                        .value("alice"))
                .andExpect(jsonPath("$.data")
                        .value("PRIVATE_MARKER"));
    }

    @Test
    void invalidApiKeyCannotReuseAuthentication()
            throws Exception {

        mockMvc.perform(get("/api/private")
                    .header("X-Api-Key",
                            "wrong-key"))
                .andExpect(status().isUnauthorized())
                .andExpect(content().string(
                        not(containsString(
                                "PRIVATE_MARKER"))));
    }

    @Test
    void missingApiKeyIsUnauthorized()
            throws Exception {

        mockMvc.perform(get("/api/private"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void previousSuccessDoesNotAuthenticateNextRequest()
            throws Exception {

        mockMvc.perform(get("/api/private")
                    .header("X-Api-Key",
                            "test-key-alice"))
                .andExpect(status().isOk());

        mockMvc.perform(get("/api/private")
                    .header("X-Api-Key",
                            "wrong-key"))
                .andExpect(status().isUnauthorized());

        mockMvc.perform(get("/api/private"))
                .andExpect(status().isUnauthorized());
    }

    @TestConfiguration
    static class TestCredentials {

        @Bean
        @Primary
        ApiKeyAuthenticator testApiKeyAuthenticator() {
            return rawKey -> {
                if ("test-key-alice".equals(rawKey)) {
                    return UsernamePasswordAuthenticationToken
                            .authenticated(
                                    "alice",
                                    null,
                                    AuthorityUtils.createAuthorityList(
                                            "ROLE_USER"));
                }
                throw new BadCredentialsException(
                        "Invalid API key");
            };
        }
    }
}
```

Key imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Place the test in a package where Spring Boot discovers `@SpringBootApplication`, `ApiSecurityConfig`, and `PrivateController`. If the project lacks a production `ApiKeyAuthenticator` bean, the nested `@TestConfiguration` can serve as the sole bean; if a production bean exists, `@Primary` selects the test bean cleanly. Never put `"test-key-alice"` into production: it is a harmless key strictly for tests.

These tests verify **HTTP behavior with real filters**, though they do not directly observe `SecurityContextHolder` after each request because Spring Security clears the ThreadLocal at the end of a request. To catch a bug where **`clearContext()` was omitted inside the failure branch**, the unit test in Section 6 intentionally seeds a stale authentication to verify the mechanism directly.

### 7.1. What happens if a test uses `@WithMockUser` on a negative case?

```java
// Unsuitable when proving a real request has no
// Authentication when the API key is missing.
@WithMockUser(username = "alice")
@Test
void missingApiKeyIsUnauthorized() {
    // Test already has an authentication from the annotation.
}
```

When the security test listener sets authentication before the request, the rejection/success outcome also depends on ordering and how the filter uses the repository. That is a different scenario from a user truly lacking credentials. For **missing/invalid key** tests, do not attach a mock user to that request. `@WithMockUser` is suited for testing authorization rules once an identity already exists.

### 7.2. Look beyond HTTP status

An important test should confirm failure **never reaches the service**. If the controller calls a repository, event publisher, or email gateway, use an appropriate spy/fake at the business boundary to verify zero side effects.

Example with a hypothetical `AuditEventPublisher`/`OrderService`:

```java
mockMvc.perform(post("/api/private/action")
        .header("X-Api-Key", "wrong-key"))
    .andExpect(status().isUnauthorized());

verifyNoInteractions(protectedBusinessService);
```

This is a skeleton dependent on actual endpoints/services and test setup; it cannot run verbatim if the project lacks those classes. In an application auditing authentication failures, **legitimate security audit events may still be emitted**. What to assert is that no **protected business operation** or unauthorized data write occurred, not the absence of every log or event.

## 8. Clearing ThreadLocal does not mean erasing a session

Stateful scenarios must be distinguished. Suppose a web app uses login sessions, so `SecurityContextRepository` can load Alice's saved context from an earlier request. If a later request carries an invalid API key, at least two valid policies exist:

- **Policy A — API key required for this endpoint:** If the header is present yet invalid, reject the request with `401` and clear the attempt's authentication in the request. Alice's login session may still remain for other pages if policy permits.
- **Policy B — Authentication failure terminates the session:** Beyond rejecting the request, the application actively logs out and clears the saved session authentication. This behavior must be defined by contract rather than assuming every bad credential logs out the whole session.

### 8.1. Why is clearContext() not enough for Policy B?

```java
SecurityContextHolder.clearContext();
```

That call cleans the current holder. With a session-based repository, if Alice's authentication was saved in the session, the **next** request can reload Alice from the session. This is not necessarily a bug; it may conform to Policy A.

If policy requires removing the saved context, act **on the repository or logout handler**:

```java
SecurityContext empty =
        SecurityContextHolder.createEmptyContext();

SecurityContextHolder.clearContext();

// Only when policy truly wants to delete
// authentication stored in session/repository:
securityContextRepository.saveContext(
        empty, request, response);
```

This skeleton illustrates requiring **an empty state to be persisted**. Across repositories, versions, and configurations, clearing session entries, session invalidation, cookies, and concurrent sessions can differ. Prefer the standard logout flow when the goal is ending the session:

```java
SecurityContextLogoutHandler logoutHandler =
        new SecurityContextLogoutHandler();

// Pass the current authentication per
// the logout flow's contract.
logoutHandler.logout(
        request, response, currentAuthentication);
```

Depending on configuration, `SecurityContextLogoutHandler` can invalidate the HTTP session, clear the context, and update the repository. If an application stores cookies/Redis/tokens or manages multiple sessions/devices, design a matching revocation mechanism; **never assume `clearContext()` revokes a JWT** or clears all refresh tokens at an authorization server.

### 8.2. Spring Security 6 and explicit context saving

With `SecurityContextHolderFilter`, calling:

```java
SecurityContextHolder.setContext(newContext);
```

does not guarantee the context will persist across requests. If session-based authentication must survive to the next request and the project uses the **explicit save** model, call:

```java
securityContextRepository.saveContext(
        newContext, request, response);
```

at an appropriate point after successful authentication and before the response commits. On an error branch that must terminate the session per Policy B, invoke logout or save an empty context to the repository. In the stateless API of Section 5 using `NullSecurityContextRepository`, there is no state to save for subsequent requests.

Never write "called `clearContext()` so the login session is definitely gone" without a second request test using the same cookie/session to confirm it.

## 9. Avoiding custom filters breaking multi-mechanism security

An application may simultaneously enable form login for web UIs and Bearer/JWT for APIs. Inserting an API key filter on **every request** and clearing the context upon any unfamiliar header can cause unintended logouts or reject legitimate users.

Decisions that must be explicit:

| Question | Approach |
|---|---|
| Which URLs does the filter handle? | Use precise `securityMatcher`/`RequestMatcher`; do not apply indiscriminately to static/login/callback URLs |
| What if the API key header is missing? | Skip so another chain handles it, or actively fail, depending on policy |
| What if the API key header is present yet invalid? | Fail-closed and terminate the request; do not fall back silently |
| What if a request carries both a session and a bad API key? | Choose precedence policy; test separately, avoid bypassing via stale session |
| Valid JWT Bearer alongside invalid API key? | Define precedence; on endpoints requiring an API key, do not let JWT "rescue" bad credentials |
| After failure, does the prior session remain? | Follow persistence / explicit logout policy |
| Are there other `SecurityFilterChain` beans? | Check ordering/`securityMatcher`; keep filter strictly within intended chain |

**Never change the global `SecurityContextHolderStrategy`** to "share logins" across requests or threads. `MODE_GLOBAL` and `MODE_INHERITABLETHREADLOCAL` are no substitute for per-request context management; misuse risks leaking identities across users.

A safe pattern for different APIs is separating chains:

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain web(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This is merely a **skeleton illustrating matcher separation**, before adding the API key filter or full security mechanisms to the chains. In a real project, place the API key filter only into the `/api/**` chain and complete authorization and entry point configuration. OAuth2 callback, login, and static asset URLs must also be accounted for explicitly.

## 10. Reactive: do not use the test thread's SecurityContextHolder

In Spring WebFlux, the security context primarily flows through **Reactor Context** via `ReactiveSecurityContextHolder`, independent of the JUnit thread's `ThreadLocal`.

```java
Mono<String> currentUsername =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName);
```

Calling `SecurityContextHolder.clearContext()` on the test thread is **not** a general way to clear the context of a WebFlux request executing in Reactor. Let Spring Security Reactive manage authentication success/failure and subscription context properly.

Spring Security already provides `AuthenticationWebFilter` with:

- `ServerAuthenticationConverter` extracting credentials from `ServerWebExchange`;
- `ReactiveAuthenticationManager` verifying credentials;
- `ServerAuthenticationSuccessHandler` attaching `SecurityContext` to the request chain on success;
- `ServerAuthenticationFailureHandler` handling errors and terminating the failure path;
- `ServerSecurityContextRepository` saving/restoring context when configured.

**Prefer these standard components** instead of writing a `WebFilter` that manually sets `SecurityContext` via `contextWrite` across branches and tries to patch it manually on error.

## 11. WebFlux AuthenticationWebFilter example with mocked credentials

An example dedicated to a stateless Reactive API using the `X-Api-Key` header. To stay focused on context boundaries, the manager illustrates key checking inline inside configuration; **production must substitute a dedicated authentication manager/provider** with secure key storage.

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveApiKeySecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveApi(
            ServerHttpSecurity http) {

        ReactiveAuthenticationManager manager =
                incoming -> {
                    Object value =
                            incoming.getCredentials();

                    if ("test-key-alice".equals(value)) {
                        Authentication alice =
                            UsernamePasswordAuthenticationToken
                                .authenticated(
                                    "alice",
                                    null,
                                    AuthorityUtils
                                        .createAuthorityList(
                                            "ROLE_USER"));

                        return Mono.just(alice);
                    }

                    return Mono.error(
                            new BadCredentialsException(
                                    "Invalid API key"));
                };

        AuthenticationWebFilter apiKeyFilter =
                new AuthenticationWebFilter(manager);

        apiKeyFilter.setServerAuthenticationConverter(
                exchange -> {
                    String rawKey = exchange.getRequest()
                            .getHeaders()
                            .getFirst("X-Api-Key");

                    if (rawKey == null) {
                        return Mono.empty();
                    }

                    Authentication unauthenticated =
                            UsernamePasswordAuthenticationToken
                                    .unauthenticated(
                                            "api-key",
                                            rawKey);

                    return Mono.just(unauthenticated);
                });

        apiKeyFilter.setSecurityContextRepository(
                NoOpServerSecurityContextRepository
                        .getInstance());

        apiKeyFilter.setAuthenticationFailureHandler(
                (webFilterExchange, failure) -> {
                    ServerHttpResponse response =
                            webFilterExchange.getExchange()
                                    .getResponse();

                    response.setStatusCode(
                            HttpStatus.UNAUTHORIZED);

                    // Do not call downstream chain on failure branch.
                    return response.setComplete();
                });

        return http
                .securityContextRepository(
                        NoOpServerSecurityContextRepository
                            .getInstance())
                .httpBasic(
                        ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(
                        ServerHttpSecurity.FormLoginSpec::disable)
                .authorizeExchange(auth -> auth
                        .pathMatchers("/api/private")
                            .authenticated()
                        .anyExchange().denyAll())
                .addFilterAt(
                        apiKeyFilter,
                        SecurityWebFiltersOrder.AUTHENTICATION)
                .build();
    }
}
```

Key imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authentication.ReactiveAuthenticationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.AuthenticationWebFilter;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import reactor.core.publisher.Mono;
```

`UsernamePasswordAuthenticationToken` in the example acts as a **temporary credential container**, not as a recommendation to use that token class for every API key product. Systems can build a dedicated `Authentication` and `ReactiveAuthenticationManager`. Never put `"test-key-alice"` into production.

Core flow highlights:

1. Request missing header → converter returns `Mono.empty()`, filter builds no authentication; `.authenticated()` denies `/api/private`.
2. Request with valid key → manager returns successful `Authentication`; Spring Security Reactive continues the chain with the corresponding security context.
3. Request with invalid key → manager emits `AuthenticationException`; failure handler returns `401` and completes the response, preventing the controller from running.
4. `NoOpServerSecurityContextRepository` makes the **stateless** contract explicit; Alice is not saved for the next request.
5. Context lives inside the Reactor subscription, not the JUnit thread's `SecurityContextHolder`.

If real configuration uses WebSession, a Reactive repository, or another authentication mechanism, preserve the product's actual repository and chain in integration tests; do not blindly copy the NoOp configuration regardless of requirements.

## 12. WebTestClient testing real Reactive requests

The following test suite demonstrates HTTP testing without calling `mockUser()` in invalid API key cases:

```java
@SpringBootTest(
        webEnvironment =
                SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveApiKeyIT {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void configureClient() {
        client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    @Test
    void validKeyReceivesPrivateData() {
        client.get()
                .uri("/api/private")
                .header("X-Api-Key", "test-key-alice")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.principal").isEqualTo("alice");
    }

    @Test
    void invalidKeyIsUnauthorized() {
        client.get()
                .uri("/api/private")
                .header("X-Api-Key", "wrong-key")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void missingKeyIsUnauthorized() {
        client.get()
                .uri("/api/private")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void successCannotAuthenticateNextRequest() {
        client.get()
                .uri("/api/private")
                .header("X-Api-Key", "test-key-alice")
                .exchange()
                .expectStatus().isOk();

        client.get()
                .uri("/api/private")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

Imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;
```

To run, the WebFlux app needs a **Reactive endpoint** `/api/private` returning JSON with `principal`, for example:

```java
@RestController
class ReactivePrivateController {

    @GetMapping("/api/private")
    Mono<Map<String, String>> privateResource(
            Mono<Principal> principal) {

        return principal.map(p -> Map.of(
                "principal", p.getName(),
                "data", "PRIVATE_MARKER"));
    }
}
```

Required imports: `java.security.Principal`, `java.util.Map`, `reactor.core.publisher.Mono`, `@RestController`, `@GetMapping`.

**Do not use `.mutateWith(mockUser())` in this test:** injecting a mocked authentication into the context alters the mechanism under test. This test aims to check headers sent to the **real application**; use `WebTestClient.bindToServer()` and the server's authentication mechanism.

When testing Reactive components with a mocked context, `mockUser()`/`mockJwt()` are very helpful for isolated authorization tests, but they do not prove the authentication manager rejects bad API keys or clears context properly.

## 13. Distinguishing failure paths in standard Spring Security vs. custom filters

In Spring Security, standard mechanisms already handle failures properly:

| Mechanism | Primary handler | What to verify in the app |
|---|---|---|
| Form Login (Servlet) | `UsernamePasswordAuthenticationFilter`, failure handler | Invalid login cannot succeed; session/context follows policy |
| HTTP Basic | Basic auth filter + entry point | Invalid header grants no user, request rejected |
| JWT Bearer Resource Server | Bearer filter + decoder/validators + entry point | Signature, issuer, audience, expiry, scope, and HTTP status |
| OAuth2 Login | Authorization Code flow filters/handlers | `state`, code exchange, token/ID token, failure handler, and session |
| Custom API key | Application filter/provider | No stale context reuse, no bad fallback, handles 401 |
| WebFlux custom auth | `AuthenticationWebFilter` and Reactor context | Failure attaches no invalid principal to subscription |

Do not "patch" standard filters by adding a late filter that calls `clearContext()` on every `401` response, because:

- It can erase a valid authentication on a request that suffered an **authorization denial** or an error at another layer.
- Once the response has committed, clearing session authentication may no longer persist as expected.
- In WebFlux, the current thread's ThreadLocal is not Reactor's security context.
- Spring's own filters already manage cleanup lifecycles; an unaware custom cleanup can introduce new bugs.

When implementing a custom mechanism, use Spring Security's proper APIs and hooks. When testing, prefer **real requests passing through the filter** and **asserting final state** instead of manipulating the holder directly to "make tests pass".

## 14. Async pitfalls and context lifecycle

Servlets do not always process every step synchronously on one thread. There can be async dispatches, `Callable`, `DeferredResult`, executors, and scheduled tasks. `SecurityContextHolder` is thread-bound by default, so offloading work to another thread without proper context propagation can lose the authentication.

**Do not solve this by leaving old users in ThreadLocal forever.** When propagating identity to async tasks, use context-propagation helpers like `DelegatingSecurityContextRunnable`/`DelegatingSecurityContextExecutor` at the proper boundary, or pass the verified principal/ID explicitly. Ensure context is cleared after tasks complete, especially with thread pools.

For WebFlux, `Reactor Context` follows the subscriber:

```java
Mono<String> name =
        ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
```

This can be tested with:

```java
Mono<String> testPublisher =
        name.contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                UsernamePasswordAuthenticationToken
                    .authenticated(
                        "alice", null,
                        AuthorityUtils.createAuthorityList(
                            "ROLE_USER"))));

StepVerifier.create(testPublisher)
        .expectNext("alice")
        .verifyComplete();
```

This test proves Reactive context reaches the publisher; **it does not test whether a custom API key filter verified credentials**. Similarly, WebFlux code calling `subscribe()` detached from the pipeline or escaping into `CompletableFuture` can break correlation. Design reactive flows that compose and return to the caller instead of branching outside security mechanisms.

## 15. Testing session persistence separately in stateful applications

If an application uses sessions for login, include a **two-request test sharing the same session**:

1. Log in legitimately through the real flow; verify the session holds authentication per policy.
2. Send an invalid login/API credential attempt within the same session.
3. Verify the error response triggers no business operations.
4. Issue the next request **without `.with(user())`**, carrying only the prior cookie/session.
5. If policy is to **keep the session** after a failed credential check, assert the user remains logged in properly on another endpoint.
6. If policy is to **log out on failure**, assert the saved authentication was removed and the next request requires re-authentication.

Checking `SecurityContextHolder` immediately after `MockMvc` returns is insufficient to judge session persistence, because the filter may have already cleared the ThreadLocal at request end. Inspecting state via the **subsequent request** or the specific repository measures the right boundary.

Logout scenarios also require checking cookies, session invalidation, CSRF token rotation, refresh token cleanup, or token revocation depending on the system. Never assume a single `SecurityContextHolder.clearContext()` performs all of those actions.

## 16. Failure matrix and control tests

| ID | Scenario | Setup | Expected |
|---|---|---|---|
| F01 | Missing header | MockMvc/WebTestClient without credentials | `401` on protected endpoint |
| F02 | Blank header | Send `X-Api-Key: ""` | Rejected; not skipped like missing header |
| F03 | Invalid key | Send invalid key | `401`, never enters controller |
| F04 | Valid key | Send valid key | `200`, expected principal |
| F05 | Unit test with stale context | Seed Alice then send wrong key to filter | Thread holder empty, downstream not called |
| F06 | Success then failure in same test | Request A valid, request B invalid | B rejected; does not borrow A's identity |
| F07 | Success then anonymous | A valid, B no credentials | B `401` in stateless API |
| F08 | Response already set to `401` | Custom filter failure branch | Downstream not called, no data written |
| F09 | `AuthenticationException` from provider | Provider throws `BadCredentialsException` | Entry point/failure handler handles, not `500` |
| F10 | Bad credential with existing session | Stateful session test | Per policy: session cannot bypass API key; separate session handled clearly |
| F11 | Failed login with logout policy | Same session before/after | Repo/session cleared properly; not just ThreadLocal |
| F12 | Denied due to missing role | Valid credentials, missing permission | `403`; not confused with authentication failure |
| F13 | Bad JWT signature | Badly signed Bearer token over HTTP | `401` via real decoder/validator |
| F14 | Valid JWT missing scope | Properly signed Bearer missing authority | `403`, no default logout |
| F15 | WebFlux invalid key | HTTP through `AuthenticationWebFilter` | `401`, subscription holds no successful auth |
| F16 | WebFlux missing key after valid request | HTTP request B without header | B rejected, no leaked Reactor context |
| F17 | Write request rejected | POST/PATCH and DB snapshot | DB/business events unchanged |
| F18 | Multiple filters/chains | URL belongs to API key chain | Handled by right chain; no bypass |
| F19 | Async/error re-dispatch | Filter runs per dispatch policy | Scoped context, no duplicate side effects |
| F20 | Dual credentials | Session + bad API key or Basic + API key | Precedence matches policy, no ambiguous fallback |

**Positive control cases are mandatory.** If every request returns `401`, an invalid-key test still passes even when the filter or entry point is misconfigured. A valid-key test must prove the controller receives the authenticated principal. Likewise, a missing-role `403` test needs a matching-role `200` control to prove matchers do not block the entire endpoint by mistake.

### 16.1. Where does `@WithMockUser` belong?

Use `@WithMockUser` to test authorization when **authentication is assumed to already exist**:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void roleUserCanAccessBusinessRule() {
    // Test business/authorization logic in isolation.
}
```

**Do not** use that annotation as input to a "request without credentials is rejected" test and treat the result as proof that a custom filter clears context. For a test that needs an intentional stale ThreadLocal, set the context **directly inside the unit test** and clear it in `finally` or `@AfterEach` so it does not affect subsequent tests.

## 17. Debugging when a user remains in context after authentication failure

When a test or production log shows an old user still appearing, analyze in order:

1. **Which mechanism actually failed?** Invalid credentials in API key, Bearer decoder, OIDC callback, or business rule?
2. **Which filter caught the request?** Check `SecurityFilterChain`/`SecurityWebFilterChain`, matchers, and order.
3. **Did the failure branch call downstream?** Verify the error branch returns or completes `Mono` without continuing the filter chain.
4. **Was authentication set too early?** Only construct/set context after `AuthenticationManager`/provider succeeds.
5. **Was `SecurityContextHolder.clearContext()` called on the right request thread?** Do not clear on another thread expecting it to clear the current holder.
6. **Is the session/repository still storing Alice?** Test a second request with the same session and check save/clear policies.
7. **Does the test use `.with(user())` or `@WithMockUser`?** Those can create a principal that did not come from the API key.
8. **Was the filter auto-registered twice?** Check `FilterRegistrationBean` and placement in Spring Security's chain.
9. **Is a custom filter placed before/outside exception translation?** Failures need their own handler or standard integration.
10. **Is a custom global `SecurityContextHolderStrategy` configured?** Avoid global/inheritable modes unsuited to multi-request servers.
11. **Is async/scheduler context propagation broken?** Check `Executor`, `Callable`, `CompletableFuture`, and Reactor subscription boundaries.
12. **Is data leaking despite the right status code?** Check response bodies, DB state, and events, not just HTTP status.

Never log raw API keys, Basic passwords, Bearer tokens, or session cookies while debugging. In tests, you may log the **exception type**, handled URL, trace ID, and verified principal, but never put credentials into centralized logs.

### 17.1. Why isn't `SecurityContextHolder.getContext().setAuthentication(null)` the default choice?

The following statement only mutates the authentication field on the existing context object:

```java
SecurityContextHolder.getContext()
        .setAuthentication(null);
```

It may suffice in an isolated context, yet differs from **removing the context from the holder**, especially if the context object is shared or persisted. In a failure branch needing to wipe request context, the more direct and clearer API is:

```java
SecurityContextHolder.clearContext();
```

When setting a successful authentication, create a fresh `SecurityContext` via `createEmptyContext()` and set the authentication on it, avoiding reuse of a context that might be unexpectedly mutated elsewhere.

## 18. Misleading claims to avoid

| Inaccurate claim | Why it is wrong | Accurate phrasing |
|---|---|---|
| "It returned `401`, so business logic definitely didn't run." | Code could still call the chain or trigger side effects | "Failure branch terminates the chain and tests confirm DB/events stayed unchanged." |
| "`clearContext()` clears the session too." | ThreadLocal and repository are distinct scopes | "Request context is cleared; persistence is tested separately." |
| "`clearContext()` revokes the JWT." | JWTs/AS have separate lifecycles | "Current request is rejected; revocation requires a dedicated design." |
| "A `403` authorization denial must always log out the user." | The user may still be validly authenticated | "Preserve authentication and deny permission per policy." |
| "`@WithMockUser` proves the real API key/JWT works." | Authentication was pre-constructed | "Test verifies logic only against a mocked principal." |
| "Empty JUnit thread means WebFlux request had no auth." | Reactor Context belongs to the subscriber | "Measure via WebTestClient / `ReactiveSecurityContextHolder`." |
| "The filter runs on all URLs so the whole app is protected." | Other chains, matchers, or ordering may bypass it | "Every URL is tested through its actual chain and auth mechanism." |
| "Wiping the whole session on any bad token is safer." | Can break other login flows and cause unintended logouts | "Apply a defined policy per credential type." |
| "Having the filter catch every `AuthenticationException` is best." | Can swallow errors from downstream components | "Handle only failures belonging to this filter's responsibility." |

A solid test suite needs both **failure controls** and **success controls**. If a request without credentials returns `401` yet no test proves a valid credential succeeds, there is no proof the filter is integrated properly.

## 19. Practice exercises and self-check questions

**Exercise A — Fix a filter lacking fail-closed behavior.** Given a custom `OncePerRequestFilter` that catches `BadCredentialsException` but still calls `filterChain.doFilter`:

1. Clear the request context using `SecurityContextHolder.clearContext()`.
2. Invoke the entry point or failure handler.
3. `return` immediately after writing the error response.
4. Write a test seeding a stale authentication, sending invalid credentials, and asserting downstream is not invoked.
5. Write an integration test sending valid and invalid credentials via MockMvc.

**Exercise B — Distinguish request cleanup from session cleanup.** A user logged in via form login, then enters a wrong password on a re-authentication prompt. Define two policies:

- Keep the logged-in user's session while rejecting the re-authentication operation itself.
- Or invalidate the session when re-authentication fails if a sensitive policy requires it.

Write a two-request same-session test for each policy. **Do not use `SecurityContextHolder.clearContext()` as sole proof of logout**.

**Exercise C — Reactive API key.** Create an `AuthenticationWebFilter` with a converter reading `X-Api-Key`, a manager returning `Mono.error(new BadCredentialsException(...))` on bad keys, and a failure handler returning `401`. Verify via HTTP with `WebTestClient`: valid key returns principal, invalid key returns `401`, and a follow-up request without the header still returns `401`.

**Exercise D — Verify zero side effects.** For `PATCH /api/orders/{id}`, create a test order and record its state beforehand. Send invalid credentials; assert rejection status, no leaked body, and an unchanged order in the DB. If an outbox/event publisher exists, verify no unauthorized business events were emitted.

### Question 1

*`SecurityContextHolder.clearContext()` was called in the invalid API key branch. Why can the next request still see the old user?*

**Answer:** Because authentication may have been persisted in `HttpSession` or a `SecurityContextRepository`. `clearContext()` affects the thread/request holder; persistence must be handled according to its own policy.

### Question 2

*A valid JWT lacking a scope receives `403`. Should we call logout and clear `SecurityContext`?*

**Answer:** Not by default. That is an authorization denial for a valid principal. Deny access and ensure no data is modified; only log out if a specific policy mandates it.

### Question 3

*The invalid API key branch called `response.setStatus(401)` but continued `doFilter`. What is the problem?*

**Answer:** Downstream handlers/controllers can still execute, read/write resources, or emit events. You must terminate the failure path without continuing the chain.

### Question 4

*`@WithMockUser` makes the endpoint test pass. Does that prove the custom authentication filter handles passwords/API keys properly?*

**Answer:** No. The annotation pre-populates authentication for the test; testing credentials requires sending real/fixture credentials and letting the authentication filter/provider process them.

### Question 5

*Is clearing context in WebFlux by calling `SecurityContextHolder.clearContext()` on the JUnit thread enough?*

**Answer:** No. WebFlux uses a subscription-scoped Reactor security context; you need Reactive filters/managers/failure handlers and must verify behavior via `WebTestClient` or `StepVerifier` in the proper context.

## 20. Checklist when introducing a custom authentication filter into a project

1. **Define fail-closed policy:** How are missing, blank, invalid, expired, or revoked credentials handled? Is fallback to another mechanism allowed?
2. **Pick the right tool:** Use standard authentication filters/managers/handlers whenever possible; write a custom mechanism only when truly needed.
3. **Place the filter in the right chain and order:** Verify matchers, prevent duplicate auto-registration, and ensure sensitive URLs cannot bypass it.
4. **Create context only after success:** `Authentication` must be verified by a trusted source; create a new context rather than mutating an old one.
5. **Clear and terminate the failure branch:** Call `clearContext()` on Servlet requests when needed, invoke the handler, and `return` or complete the Reactive response.
6. **Separate transient context from persistent state:** Sessions, repositories, logout, and token revocation have distinct lifecycles and policies.
7. **Do not misuse ThreadLocal in Reactive:** Use Reactor Context and `AuthenticationWebFilter`.
8. **Test at both levels:** Unit tests seeding stale context to measure cleanup; HTTP integration tests verifying allow/deny through the real filter chain.
9. **Include positive and negative controls:** Valid key `200`, invalid/missing key `401`, valid user lacking permission `403` when rules apply.
10. **Verify postconditions:** No unauthorized reads/writes, no leaked credentials or secrets, audit per policy.
11. **Test the next request:** Ensure stale principals are not reused in stateless APIs; for sessions, verify persistence matches policy.
12. **Check framework version semantics:** Spring Security 6 uses explicit-save by default; the project's repository configuration determines cross-request cleanup/persistence.

## 21. References

- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — SecurityContextHolder and SecurityContext](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html#servlet-authentication-securitycontextholder)
- [Spring Security — SecurityContextRepository](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — Servlet Security Filters](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Reactive Authentication](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html)
- [Spring Security API — AuthenticationWebFilter](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/server/authentication/AuthenticationWebFilter.html)

**Conclusion:** Clearing `SecurityContext` on authentication failure is part of the contract **preventing invalid credentials from continuing with a trusted identity**. On Servlet, this involves `SecurityContextHolder`, failure handlers, and filter lifecycle; with sessions, decide explicitly whether saved context should be erased. On WebFlux, context belongs to the Reactor subscription and should be managed through `AuthenticationWebFilter`. A trustworthy test must prove the error branch terminates before business logic, neither leaks nor writes unauthorized data, and subsequent requests do not inherit authentication outside policy.
