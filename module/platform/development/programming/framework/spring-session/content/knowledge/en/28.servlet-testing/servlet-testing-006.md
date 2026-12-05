# Login, SecurityContext, and Actual Filter Order

In a Spring application running on the Servlet stack, logging in typically creates or updates a `SecurityContext` and saves that context into the HTTP session so subsequent requests restore the authenticated state. When Spring Session replaces the default Servlet session with Redis, JDBC, or another repository, testing needs to verify all three parts: the actual login process, saving/reading `SecurityContext` through the repository, and that filters execute in the right order so Spring Security uses Spring Session's session.

A test that only attaches `@WithMockUser` can check authorization, but it does not prove that form login created a session, that the context was saved to Redis/JDBC, or that the next request restores the context via a cookie. To test real integration, send a login request, capture the session cookie from the response, and use that exact cookie in a new request.

## 1. How is SecurityContext created and stored?

Spring Security stores authenticated user information in `SecurityContext`. The context normally contains an `Authentication`, including the principal, authorities, and authenticated state. `SecurityContextHolder` exposes the context to the code handling the current request.

In a stateful Servlet application, `SecurityContextRepository` is responsible for loading and saving `SecurityContext`. The common default configuration is `HttpSessionSecurityContextRepository`, which uses `HttpSession` to store the context between requests.

When Spring Session is enabled, `SessionRepositoryFilter` wraps the request/response so `HttpSession` operations are routed to `SessionRepository`. Thus, `HttpSessionSecurityContextRepository` continues working with the familiar Servlet API, while session attributes are persisted to Redis/JDBC through Spring Session. The attribute commonly used to hold the context is `SPRING_SECURITY_CONTEXT`.

High-level flow:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant SRF as SessionRepositoryFilter
    participant Sec as Spring Security filter chain
    participant Auth as Authentication filter
    participant Repo as SecurityContextRepository
    participant Store as Spring Session repository

    Browser->>SRF: POST /login
    SRF->>Sec: Request wrapped with HttpSession
    Sec->>Auth: Verify login credentials
    Auth->>Auth: Create Authentication
    Auth->>Repo: Save SecurityContext
    Repo->>Store: Write attribute to session
    Store-->>Repo: Saved successfully
    Sec-->>SRF: Login response
    SRF-->>Browser: Set-Cookie session ID
    Browser->>SRF: Next request + cookie
    SRF->>Store: Find session by ID
    Store-->>SRF: Session with SecurityContext
    SRF->>Sec: Continue filter chain
    Sec->>Repo: Load SecurityContext
    Repo-->>Sec: Restored Authentication
```

The key point is that the cookie only carries the session ID. `SecurityContext` resides in the session repository. If the cookie is sent but the node cannot find the session, or deserializing the context fails, the next request can become anonymous.

## 2. The role of filter order

`SessionRepositoryFilter` must run before every filter that accesses `HttpSession`, especially the Spring Security filter chain. This filter wraps the request/response with Spring Session's wrapper so `request.getSession()` and session operations go to the configured repository.

High-level order:

```mermaid
flowchart TD
    A[Servlet container receives request] --> B[SessionRepositoryFilter]
    B --> C[DelegatingFilterProxy]
    C --> D[FilterChainProxy]
    D --> E[SecurityContextHolderFilter or SecurityContextPersistenceFilter]
    E --> F[CSRF / Logout / Authentication filters]
    F --> G[AuthorizationFilter]
    G --> H[DispatcherServlet and controller]
```

In Spring Session Servlet, `SessionRepositoryFilter` is registered with a very early order (defaulting to `Ordered.HIGHEST_PRECEDENCE + 50` in supported versions). `springSecurityFilterChain` runs after it. Inside `FilterChainProxy`, Spring Security manages the order of its individual security filters.

If a security filter runs before `SessionRepositoryFilter`, a component may create or read the container's `HttpSession` before Spring Session wraps the request. In that case, `SecurityContext` may be saved in the Servlet container's local session instead of the shared repository. A symptom is login working on one node but losing authentication when a request goes to another node.

Do not register `SessionRepositoryFilter` a second time if Spring Boot/Spring Session already registers it automatically. A duplicate filter or incorrect manual order can wrap the request multiple times and make session behavior unpredictable.

## 3. Filters inside Spring Security

The internal order of Spring Security depends on version and configuration. In modern versions, `SecurityContextHolderFilter` is commonly used to load `SecurityContext` into `SecurityContextHolder`. Older versions or compatibility setups may use `SecurityContextPersistenceFilter`.

A common chain may include:

1. `WebAsyncManagerIntegrationFilter` integrates the context with Servlet async processing.
2. `SecurityContextHolderFilter` loads the context from `SecurityContextRepository` (or `SecurityContextPersistenceFilter` in older setups).
3. Filters that write security headers and handle CORS/CSRF according to configuration.
4. `LogoutFilter` handles logout.
5. Authentication filters such as `UsernamePasswordAuthenticationFilter` handle form login.
6. Other filters such as remember-me, anonymous authentication, and session management depending on configuration.
7. `ExceptionTranslationFilter` translates authentication/authorization errors into appropriate responses.
8. `AuthorizationFilter` checks permissions before the request reaches the controller.

This is an illustrative order, not a fixed list for every application. Spring Security only runs filters matching the request matchers and actual configuration. Inspect startup/debug logs or the filter chain configuration of your version when you need to confirm the exact order.

## 4. Difference between SecurityContextPersistenceFilter and SecurityContextHolderFilter

This distinction is especially important when writing custom authentication code.

| Filter | High-level context saving behavior |
|---|---|
| `SecurityContextPersistenceFilter` | Under the older model, loads the context at the start of the request and manages saving the context back to the repository at the end of the request |
| `SecurityContextHolderFilter` | Loads the context under the newer model; does not automatically save every change in `SecurityContextHolder` just because code set the context |

Under the newer model, the authentication mechanism is responsible for saving the context via `SecurityContextRepository` upon successful authentication. Standard filters such as form login already incorporate this logic. However, if the application writes a custom login filter, merely calling `SecurityContextHolder.getContext().setAuthentication(authentication)` may not be enough to retain state for the next request.

Example of explicit saving in a custom authentication filter:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

securityContextRepository.saveContext(context, request, response);
```

This snippet illustrates only the save step after `authentication` has been verified. A custom filter must also handle errors, session fixation, failure handlers, CSRF, and proper filter order. Prefer Spring Security's standard authentication mechanisms whenever possible.

Do not call `saveContext` repeatedly in layers that do not own the authentication lifecycle. Clearly identify which component is responsible for writing the context to avoid duplicate writes or saving an unauthenticated context.

## 5. SecurityContextRepository and session creation policy

`HttpSessionSecurityContextRepository` uses the Servlet session to store the context. Spring Session swaps out the backend of `HttpSession`, so the context can be shared across nodes if all nodes use the same repository, serializer, and configuration.

Several session policies affect the outcome:

- `SessionCreationPolicy.IF_REQUIRED`: Spring Security may create a session when needed, fitting many stateful form-login applications.
- `SessionCreationPolicy.ALWAYS`: requires always creating a session.
- `SessionCreationPolicy.NEVER`: does not proactively create a session, but can use an existing one.
- `SessionCreationPolicy.STATELESS`: does not use an HTTP session to store `SecurityContext` for that authentication mechanism.

If the application sets `STATELESS`, do not expect form login to create durable `SecurityContext` state in the Spring Session repository. For a stateless bearer-token API, that may be intentional. For a form-login web application that needs to maintain login via session, choose an appropriate stateful policy.

In modern Spring Security, `SecurityContextRepository` can be configured explicitly. If the default repository is replaced with `RequestAttributeSecurityContextRepository` or another stateless repository, the context may exist only for the current request. Inspect the actual beans/configuration instead of assuming `HttpSession` is always used.

## 6. Configuring a Servlet application with Spring Session

The example below uses Redis as a shared store. The application can use JDBC instead; what matters for filters/security is that Spring Session registers its repository before Spring Security.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class SpringSessionConfiguration {
}
```

Stateful security chain with form login:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated())
            .formLogin(form -> form.permitAll())
            .logout(logout -> logout.permitAll());

        return http.build();
    }
}
```

This is a Servlet configuration example. With Spring Boot auto-configuration, do not add `@EnableRedisHttpSession` if the application already enables Spring Session through another mechanism and adding the annotation would create duplicate configuration. If using JDBC, replace the Redis configuration with the corresponding JDBC repository. In production, nodes must share the same backend and use the same serializer/schema.

## 7. Testing: distinguishing mock authentication from real login

Spring Security Test provides several ways to inject `Authentication` into tests. Each verifies a different scope:

| Testing approach | What it verifies | What it does not prove on its own |
|---|---|---|
| `@WithMockUser` | Controller/authorization handling of principal and authorities in the test context | Form login, password validation, session cookie, or repository persistence |
| `.with(user("alice"))` | Request runs with a simulated `Authentication` | That the authentication filter verified real credentials |
| `.with(authentication(...))` | Behavior with a specific `Authentication` object | That `SecurityContext` is saved and restored across requests |
| POST `/login` then resend session cookie | Authentication flow and session persistence through the filter/repository under test | Does not replace browser/proxy testing if out-of-app cookie policies also matter |

Because this topic focuses on real login and `SecurityContext`, include at least one integration test that submits credentials to the login endpoint and then sends the session cookie in a new request.

## 8. Integration testing with MockMvc and Spring Session cookies

The example below assumes:

- The application runs on Servlet with Spring Session.
- Spring Security uses form login and `HttpSessionSecurityContextRepository` in a stateful configuration.
- The cookie serializer uses the default name `SESSION`; if the application renames it, the test must use the actual name.
- The test context provides a valid user named `alice` and a test password encoded according to configuration.
- `/whoami` is a protected endpoint returning the principal's name.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrlPattern;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
class LoginSessionIntegrationTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void loginPersistsSecurityContextForNextRequest() throws Exception {
        MvcResult login = mockMvc.perform(post("/login")
                        .with(csrf())
                        .param("username", "alice")
                        .param("password", "test-password"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        Cookie sessionCookie = login.getResponse().getCookie("SESSION");
        assertThat(sessionCookie).isNotNull();

        mockMvc.perform(get("/whoami").cookie(sessionCookie))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
```

`@SpringBootTest` with `@AutoConfigureMockMvc` lets you test the filter chain registered in the application. In a real test context, you need a valid user fixture, a password encoder, and the `/whoami` endpoint. If the application uses a different cookie name, extract the configured cookie name. Login may rotate the session ID due to session fixation protection; therefore, use the cookie returned from the successful login response.

If you manually build MockMvc using `MockMvcBuilders.webAppContextSetup`, you must apply Spring Security integration with `.apply(springSecurity())` and ensure `SessionRepositoryFilter` is also in the filter chain in the proper order. A MockMvc setup that only adds `springSecurity()` while omitting the Spring Session filter will not prove sessions are saved to Redis/JDBC.

## 9. Why should you not use MockHttpSession to prove persistence?

`MockHttpSession` is useful for testing controllers or filters with a fake session within the same test. However, if a test creates a `MockHttpSession` and calls `.session(mockSession)` on the next request, it can bypass the cookie resolver and real repository lookup.

To verify Spring Session:

- Send the session ID cookie on the new request instead of passing the same `MockHttpSession` object.
- Ensure `SessionRepositoryFilter` ran in MockMvc.
- Use a real test repository or Redis/JDBC Testcontainers when you need to verify the backend.
- With multiple instances, write the session via node A and read it via node B.
- Do not read or assert internal Redis keys directly if you can verify through HTTP/APIs; key structure is an implementation detail.

A test using an in-memory `MapSessionRepository` only proves the filter and map repository integrate within one process. It does not prove data durability across restarts or sharing across multiple processes.

## 10. Verifying SecurityContext stored in the session

After a successful login, you can inspect session attributes in tests for diagnostics if needed, but do not over-depend on internal attribute names. Stronger behavioral evidence is a second request carrying the same cookie where the controller receives the expected principal/authorities.

A test-only endpoint can return principal details:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WhoAmIController {

    @GetMapping("/whoami")
    String whoAmI(Authentication authentication) {
        return authentication.getName();
    }
}
```

In production, you do not necessarily need to create this endpoint; you can test a business endpoint accessible only to logged-in users. Tests should verify all of:

- The principal matches the logged-in user.
- Authorities match the user fixture.
- Requests without a cookie are rejected or redirected to login per configuration.
- Requests with a cookie whose session was invalidated are no longer authenticated.
- Logout invalidates the session and clears the cookie with the proper scope.

## 11. Testing session fixation and session ID rotation

Spring Security includes session fixation protection. After authentication, the framework may change the session ID or migrate session attributes depending on the configured strategy. Spring Session must receive the ID change through its wrapper/repository so the old ID can no longer be used as an authenticated session.

Tests should compare state before and after login:

1. Send an anonymous request that triggers a session if the application creates sessions before login.
2. Capture the pre-login cookie if present.
3. Log in successfully.
4. Capture the new session cookie from the login response.
5. Confirm requests with the new cookie are authenticated.
6. Confirm the old cookie/ID can no longer be used to continue the authenticated session per the strategy.

Do not assume a pre-login cookie always exists; a session may only be created upon login. Tests must align with `SessionCreationPolicy`, CSRF, and how the application creates sessions.

## 12. Testing actual filter order

When you suspect sessions are being created in the Servlet container instead of Spring Session, verify the filter order in the running application rather than relying only on desired configuration.

Checkpoints:

- `SessionRepositoryFilter` is registered and runs before `springSecurityFilterChain`.
- `SessionRepositoryFilter` is not registered twice by both auto-configuration and a manual `FilterRegistrationBean`.
- The security filter chain uses `HttpSessionSecurityContextRepository` if the application needs stateful sessions.
- Custom filters that read `HttpSession` must run after `SessionRepositoryFilter`.
- Custom authentication filters sit in the proper position relative to `SecurityContextHolderFilter`, logout, and authorization filters.
- No filter or servlet component creates a session early before Spring Session wraps the request.

You can enable debug logging for Spring Security in the test environment to see which filters are placed in the chain and which filters process requests. Do not enable sensitive logging in production; filter logs must not record cookies or session IDs.

If you register a filter manually with `FilterRegistrationBean`, set an explicit order and verify it against Spring Session's default order. Do not pick an arbitrary order number without checking `SessionRepositoryFilter.DEFAULT_ORDER` and your project version's security proxy order.

## 13. Testing logout and post-logout requests

Spring Security's default logout usually clears `SecurityContext`, invalidates the session per configuration, and removes the session cookie. With Spring Session, invalidation must go through the `HttpSession` wrapper so the repository deletes the shared session.

Example logout test with an authenticated cookie:

```java
MvcResult login = mockMvc.perform(post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "test-password"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

Cookie sessionCookie = login.getResponse().getCookie("SESSION");

mockMvc.perform(post("/logout")
                .with(csrf())
                .cookie(sessionCookie))
        .andExpect(status().is3xxRedirection());

mockMvc.perform(get("/whoami").cookie(sessionCookie))
        .andExpect(status().is3xxRedirection());
```

This snippet illustrates the default form-login logout flow. An application may configure a different logout URL, success handler, or response status. If the endpoint returns `204`, assert that status. What must be verified is that the old cookie no longer restores a valid `SecurityContext`.

## 14. Testing with Redis/JDBC and multiple instances

To prove session data is stored in a shared store, you need integration tests with a real backend or matching container.

A multi-node scenario:

1. Start Redis or a test database.
2. Start node A and node B with the same session repository, namespace/schema, and serializer.
3. Send POST `/login` to node A.
4. Extract the session cookie from A's response.
5. Send GET to a protected endpoint on node B with that cookie.
6. Confirm node B receives the expected principal and authorities.
7. Send logout to node A or B.
8. Resend a request to the protected endpoint on the other node using the old cookie and confirm it is rejected.
9. Restart node A or B and repeat the request to verify the session is still retained by the backend if backend durability supports it.

This scenario tests filter order, cookie resolver, shared repository, serializer, and `SecurityContext` persistence simultaneously. Using only one node and an in-memory repository fails to cover multi-instance failure modes.

## 15. Common pitfalls and diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| Login succeeds but next request is anonymous | Context was not saved, cookie was not sent, repository did not find session, or serializer failed | Check cookies, `SecurityContextRepository`, and repository read-after-write |
| Session exists but `SecurityContext` is lost | Using a stateless/request-only repository or filter did not save context | Check `SessionCreationPolicy`, `SecurityContextRepository`, and save semantics |
| Works on node A but lost on B | Session stored in container/local map or wrong filter order | Check shared store and that `SessionRepositoryFilter` runs before Security |
| `JSESSIONID` appears instead of Spring Session cookie | Spring Session filter did not run, config not enabled, or container session created earlier | Check filter registration and cookie serializer |
| `@WithMockUser` test passes but real login fails | Test only injects simulated `Authentication` | Add an integration test that POSTs login and resends the cookie |
| Custom login works only on the first request | Set `SecurityContextHolder` without saving context under the new model | Call `SecurityContextRepository.saveContext` from the appropriate authentication mechanism |
| Session ID does not rotate after login as expected | Misconfigured session fixation strategy or custom filter chain | Check session management and repository wrapper |
| Logged out on node A but node B stays authenticated | Store not shared or invalidation/event propagation issue | Check same backend, caches, and session lookup on B |
| Filter runs twice | Filter registered through multiple mechanisms | Check `FilterRegistrationBean` and auto-configuration |
| MockMvc test sees no `SESSION` cookie | Test lacks Spring Session filter or cookie name was customized | Confirm filter chain, resolver, and serializer configuration |

When logging, never print session IDs, cookie values, passwords, raw `SecurityContext`, or principals containing sensitive data. Recording a correlation ID, filter/repository type, node, and error type is sufficient for most investigations.

## 16. Integration test checklist

Before concluding that login and Spring Session work properly, verify:

- [ ] The test context enables `SessionRepositoryFilter`.
- [ ] The Spring Session filter runs before `springSecurityFilterChain`.
- [ ] Security uses a repository that stores the context in `HttpSession` if stateful login is required.
- [ ] `SessionCreationPolicy` matches the authentication flow.
- [ ] Tests submit real credentials to the login endpoint, with CSRF if enabled.
- [ ] Tests extract the session cookie from the login response without reusing a mock session object in place of repository lookup.
- [ ] The second request sends the cookie and restores the right principal/authorities.
- [ ] Session fixation protection is tested according to the strategy.
- [ ] Logout invalidates the session and post-logout requests are rejected.
- [ ] Tests verify Redis/JDBC backend and cross-node reads if production runs multiple instances.
- [ ] Tests never log session IDs, cookies, or `SecurityContext`.

## 17. Key principles to remember

- `SecurityContextRepository` loads and saves `SecurityContext`; for stateful Servlet logins, the context is typically stored in `HttpSession`.
- `SessionRepositoryFilter` must run before Spring Security so `HttpSession` operations go through the Spring Session repository.
- `SessionRepositoryFilter` does not replace security filters; it provides the session wrapper for downstream filters.
- Spring Security 6 typically uses `SecurityContextHolderFilter`; custom authentication must save the context explicitly via `SecurityContextRepository` when needed.
- `@WithMockUser` and `.with(user())` test authorization with a simulated `Authentication` and do not prove login/session persistence.
- Test real login by POSTing credentials, capturing the session cookie, and resending it in a new request.
- `MockHttpSession` does not by itself prove the cookie resolver or shared repository works.
- Test filter order, session fixation, logout, Redis/JDBC read-after-write, and multiple instances.
- Keep filter order, session policy, repository, serializer, and cookie configuration consistent across nodes.
- Never log session IDs, cookies, passwords, or raw `SecurityContext`.
