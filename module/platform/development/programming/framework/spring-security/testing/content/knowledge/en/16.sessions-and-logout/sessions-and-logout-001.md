# SecurityContextRepository and Persisting Context Across Requests

## 1. Why Can One Login Request Affect the Next Request?

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and real HTTP protection mechanisms using **spring-security-test**. For **Servlet** applications, users typically log in once and then send subsequent requests without re-entering their password. That only works when the application has a mechanism to **persist and reload the SecurityContext** across requests, such as via an HTTP session.

This lesson focuses on **SecurityContextRepository**, the component that connects a request's security context to the application's storage. After this lesson, you will know how to:

- Distinguish between **SecurityContext**, **SecurityContextHolder**, and **SecurityContextRepository**.
- Understand how Spring Security loads, saves, and clears the context in a session-based application.
- Verify with **MockMvc** that a successful login on the first request allows the second request to access a resource when **both requests share the same session**.
- Test requests without a session, invalidated sessions after logout, and **stateless** configurations.
- Recognize why merely using **@WithMockUser** or setting **SecurityContextHolder** does not prove that context persistence is working.

The examples use **Spring Boot 3.x and Spring Security 6.x** (Servlet). In other Spring Boot versions, the import paths of test annotations may change; the context persistence mechanism explained here corresponds to how Spring Security 6 works.

## 2. Three Components to Distinguish

**SecurityContext** holds the **Authentication** object, which includes the principal's identity, authentication status, and authorities. **SecurityContextHolder** gives code handling the current request access to the SecurityContext; the default strategy in traditional Servlet applications binds it to the processing thread. **SecurityContextRepository** determines where the context is loaded from and where it is saved so that another request can use it.

| Component | Responsibility | Does it automatically persist identity across requests? |
| --- | --- | --- |
| **SecurityContext** | Holds the Authentication for the current context | No; it is a data object |
| **SecurityContextHolder** | Provides the context to the thread handling the current request | No; the holder is not session storage |
| **SecurityContextRepository** | Loads, saves, and checks the existence of the context | Possibly, depending on the implementation |
| **HttpSession** | Stores server-side state, identified by a session ID | Yes, when the repository uses the session |
| **SecurityFilterChain** | Orchestrates context loading, authentication, authorization, and logout | Performs these steps according to configuration |

The key methods of **SecurityContextRepository** are **loadDeferredContext(request)**, **saveContext(context, request, response)**, and **containsContext(request)**. Older APIs or documentation for previous versions may mention **loadContext(...)**; when reading Spring Security 6 code, pay attention to the deferred loading model and the explicit save requirement.

### Common Implementations

- **HttpSessionSecurityContextRepository**: stores the SecurityContext as an attribute of **HttpSession**, typically **SPRING_SECURITY_CONTEXT**. When a subsequent request sends the same session ID and the repository reloads the context, the principal can remain authenticated.
- **RequestAttributeSecurityContextRepository**: stores it in an attribute of the **Servlet request itself**. Useful when there are multiple dispatches such as ERROR or FORWARD within the same request; it does **not** preserve a login session across two separate HTTP requests.
- **DelegatingSecurityContextRepository**: combines multiple repositories; the common default in Spring Security 6 pairs **RequestAttributeSecurityContextRepository** and **HttpSessionSecurityContextRepository**.
- **NullSecurityContextRepository**: does not persist the context for later requests; usually suitable for **stateless** systems where each request carries its own authentication credentials.

**Important:** the **JSESSIONID** cookie only helps the client reference the server-side session. It does not itself contain the Authentication object or the user's password. The repository is what handles translating between the session and the SecurityContext.

## 3. Security Context Lifecycle in a Servlet Application

For example, user **alice** logs in successfully via form login, then calls **GET /api/me**:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SecurityFilterChain
    participant R as SecurityContextRepository
    participant S as HttpSession
    participant A as Authentication / Controller
    C->>F: POST /login (alice, password, CSRF)
    F->>A: Authenticate credentials
    A-->>F: Valid Authentication
    F->>R: saveContext(context, request, response)
    R->>S: Save SPRING_SECURITY_CONTEXT
    F-->>C: Redirect + session cookie
    C->>F: GET /api/me (same session)
    F->>R: loadDeferredContext(request)
    R->>S: Read saved SecurityContext
    S-->>R: alice's Authentication
    R-->>F: SecurityContext
    F->>A: Allow access to endpoint
    A-->>C: 200 OK, alice
~~~

On the subsequent request, **SecurityContextHolderFilter** retrieves the context through the repository and makes it available to SecurityContextHolder during processing. When the request finishes, the filter clears the state bound to the current request; the context saved in the repository is what can survive for the next request to use.

### Explicit Saving in Spring Security 6

Under the standard Spring Security 6 model, **SecurityContextHolderFilter** is responsible for **loading** the SecurityContext but **does not automatically save it** at the end of the request. Code that manually authenticates a user must call **saveContext(...)** at the appropriate point. Some built-in authentication filters, such as the form login processor, already perform saving as part of their flow.

This differs from the older model using **SecurityContextPersistenceFilter**, which could automatically save the context at the end of a request. When reading examples from other versions, examine the **requireExplicitSave** setting and which filter is actually in the chain, rather than assuming that setting SecurityContextHolder is enough.

Not every SecurityContext is written to a session: for example, an empty context or one containing only anonymous authentication generally does not need to become a login session. Whether a new session is created also depends on **SessionCreationPolicy**, the repository, and the application configuration.

## 4. Sample Configuration Using Form Login and HTTP Session

The example below illustrates a Servlet application with **POST /login**, **GET /api/me**, and **POST /logout**. Form login uses the default field names **username** and **password**. Spring Security maintains login state via a session when needed.

The main libraries required are **spring-boot-starter-web**, **spring-boot-starter-security**, **spring-boot-starter-test**, and **spring-security-test** (test scope). With Spring Boot, use the project's dependency management to manage versions.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login").permitAll()
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
            );
        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("secret"))
                .roles("USER")
                .build()
        );
    }
}
~~~

Sample controller for the protected endpoint:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

**IF_REQUIRED** allows creating an HTTP session when necessary, though it does not mean every request must create a session. By default, **formLogin** handles authentication at **POST /login** and **logout** handles **POST /logout**. With CSRF protection enabled, both POST requests in the test example will send a CSRF token.

## 5. Testing Context Persistence Across Two Requests with MockMvc

This is the core test: log in on the first request, capture the **MockHttpSession**, and then pass **that same session** into the second request.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class SecurityContextRepositoryTest {

    @Autowired
    MockMvc mockMvc;

    private MockHttpSession loginAsAlice() throws Exception {
        MvcResult login = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) login.getRequest().getSession(false);
        assertThat(session).isNotNull();
        return session;
    }

    @Test
    void loginContextIsAvailableOnNextRequestWithSameSession()
            throws Exception {
        MockHttpSession session = loginAsAlice();

        assertThat(session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY))
                .isInstanceOf(SecurityContext.class);

        mockMvc.perform(get("/api/me").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void aNewRequestWithoutTheSessionIsUnauthenticated()
            throws Exception {
        loginAsAlice();

        mockMvc.perform(get("/api/me"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void logoutInvalidatesTheLoggedInSession() throws Exception {
        MockHttpSession session = loginAsAlice();

        mockMvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
                .andExpect(status().is3xxRedirection());

        assertThat(session.isInvalid()).isTrue();
    }
}
~~~

The three tests above verify three distinct behaviors:

1. **With the same session**: the SecurityContext was saved and reloaded, so the endpoint returns **200 OK** with principal **alice**.
2. **Without passing the session**: an independent request has no logged-in identity. With **formLogin**, the sample application typically redirects to the login page (**3xx**) instead of returning **401** like HTTP Basic.
3. **Logout**: default logout invalidates the current login session, clears the SecurityContext, and redirects. **MockHttpSession.isInvalid()** lets you verify that the session has been invalidated.

For deeper diagnostics, checking **SPRING_SECURITY_CONTEXT_KEY** confirms that the SecurityContext is present in the server-side session. If the system intentionally uses another repository, such as a Redis-backed session or a custom implementation, adjust this assertion to match that repository's contract.

**Note on MockMvc:** calling **mockMvc.perform(...)** twice does not automatically simulate a browser preserving cookies/sessions. You must pass **.session(session)** or use an equivalent session management mechanism. If you use **@AutoConfigureMockMvc(addFilters = false)** or construct MockMvc manually without applying Spring Security, the results do not prove that the repository mechanism is working.

## 6. When Authenticating Manually, Explicitly Save the SecurityContext

Suppose the application has a custom login mechanism and has already authenticated an Authentication object. Only calling **SecurityContextHolder.setContext(...)** makes the principal visible to code within the current request, but is not enough for the next request to retrieve the identity.

Core handling pattern in a Servlet application using Spring Security 6:

~~~java
// authenticationManager and securityContextRepository are injected from configuration.
// The repository must be compatible with the repository used by SecurityFilterChain.

Authentication authentication = authenticationManager.authenticate(
    new UsernamePasswordAuthenticationToken(username, password)
);

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

// req and res are the HttpServletRequest / HttpServletResponse of the current request.
securityContextRepository.saveContext(context, req, res);
~~~

Types used in the snippet above:

~~~java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;
~~~

If you want to use a dedicated repository in your security configuration, you can register it on the filter chain:

~~~java
SecurityContextRepository repository =
        new HttpSessionSecurityContextRepository();

http.securityContext(context -> context
        .securityContextRepository(repository));
~~~

The snippet above is an illustrative configuration placed **inside** the method that builds the SecurityFilterChain, before calling **http.build()**. The repository used when calling **saveContext** and the repository used when the next request **loads** must point to compatible storage mechanisms; if incompatible instances or configurations are used, the next request may fail to receive the context.

Some custom authentication implementations also need to consider session fixation protection, CSRF, exception handling, and login events. For applications using standard form login, prefer the authentication filters provided by Spring Security because they already integrate the relevant steps.

## 7. Stateful vs. Stateless Yield Different Test Outcomes

| Configuration | Typical Repository | Do subsequent requests stay logged in via session? | What should be tested |
| --- | --- | --- | --- |
| Form login with session | Delegating/HttpSession | Yes, when saved successfully and using the same session | Login → GET with same session → logout |
| HTTP Basic sending credentials per request | Depends on configuration | Does not need to rely on a session | Valid header succeeds; missing/invalid header is rejected per config |
| Stateless JWT/Bearer | Null or non-session mechanism | No | Each request must carry a valid token |
| Stored only in request attributes | RequestAttribute | No, across two distinct HTTP requests | Handling across servlet dispatches within one request |

For API endpoints intended to authenticate each request independently, here is an example configuration that does not keep the SecurityContext in the session:

~~~java
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.context.NullSecurityContextRepository;

// Inside the HttpSecurity configuration method for a stateless API:
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .securityContext(context -> context
        .securityContextRepository(new NullSecurityContextRepository()));
~~~

**STATELESS** ensures Spring Security does not use a session to obtain the SecurityContext. It is not a guarantee that no other component in the application will ever create a session. Therefore, when testing stateless behavior, verify that **each request must supply its own identity**, and monitor session creation if that is a system requirement.

If you use HTTP Basic or a bearer token for an API, do not expect a request authenticated with a header to make a subsequent request without that header valid. Exact results still depend on the full repository and filter chain configuration.

## 8. Common Mistakes When Testing

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Second request redirects to login | Not passing the same session; context was not saved; repository does not read from session | Check MockHttpSession, **saveContext**, repository, and session policy |
| Second request returns 200 even without a session | The test is using **@WithMockUser**, **user(...)**, or the filter chain is inactive | Remove mock identity, enable filters, and test a request without a session |
| POST /login returns 403 | Missing CSRF token, or a rule blocks the request | Add **.with(csrf())** and inspect security config |
| Login succeeds but session has no context | Only modified SecurityContextHolder; repository did not save; stateless config | Identify the authentication filter and the **saveContext** call |
| Endpoint remains accessible after logout | The new request still sends valid credentials, or another auth mechanism applies | Distinguish session invalidation from HTTP Basic/JWT revocation |
| Test passes alone but fails in the suite | Security state or session is improperly shared across tests | Isolate MockHttpSession per test; avoid static context |

Two key points to remember:

**@WithMockUser does not measure session persistence.** This annotation sets up a simulated Authentication to test authorization within a test context. Similarly, **.with(user("alice"))** can make a request appear authenticated without going through an actual login and context-saving step. When the goal is to verify the repository, use a real login request as shown in section 5.

**Logout is not the same as revoking all credentials.** Logging out of a session-based login invalidates the current session; however, a client that still holds a valid username/password can still make a new HTTP Basic request. With stateless JWTs, logout does not automatically invalidate already-issued tokens. Those are different authentication concerns from clearing the SecurityContext in a session.

## 9. Practice Exercises

1. Run the three tests in section 5. Check whether the session contains the **SPRING_SECURITY_CONTEXT** attribute after a successful login.
2. Remove **.session(session)** from the **GET /api/me** request after login; explain why the response changes from **200** to a redirect to login.
3. Change the login password to an incorrect value. Verify that the test does not receive an authenticated SecurityContext for **alice**.
4. Replace the repository with **NullSecurityContextRepository** and configure **SessionCreationPolicy.STATELESS**. Observe why form login can no longer provide the same state across a new request as before.
5. Try simulating a custom login controller that only calls **setContext** without **saveContext**; then add the **saveContext(...)** call and compare the result of the second request.
6. Write a separate test verifying that after **POST /logout** with a CSRF token, the current session is invalidated and a new request without credentials cannot read **/api/me**.

A reliable login session test must demonstrate both **when the context is saved** and **when a subsequent request reloads the context**. Testing endpoint access using only a pre-mocked Authentication cannot replace this verification.
