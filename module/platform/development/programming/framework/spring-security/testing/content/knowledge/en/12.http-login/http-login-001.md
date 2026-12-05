# `httpBasic` Creates an Authentication Header for MockMvc Requests

In HTTP Basic testing with Spring Security, there are two distinct tasks: providing an already authenticated identity for a request, and sending credentials so the system performs authentication itself. `httpBasic(username, password)` from `spring-security-test` supports the second task. It adds an `Authorization` header to a MockMvc request in the HTTP Basic format, matching how an HTTP client sends a username and password.

As a result, learners can verify the HTTP Basic configuration, authentication mechanism, and authorization rules against the application's actual Servlet security filter chain.

## 1. How Does HTTP Basic Represent Credentials?

HTTP Basic sends credentials in the following format:

```http
GET /api/profile HTTP/1.1
Authorization: Basic dXNlcjpwYXNzd29yZA==
```

The value after the word `Basic` is the Base64 encoding of the string `user:password`. Spring Security extracts this header, decodes the credentials, and passes the authentication request to the configured authentication mechanism.

Base64 is a data representation encoding, not security encryption. When deploying HTTP Basic in production, HTTPS must be used to protect credentials in transit. In test examples, use only test-specific accounts and passwords.

If you had to build the header manually, you could write the following with an ASCII username and password:

```java
String credentials = "user:password";
String encoded = Base64.getEncoder()
    .encodeToString(credentials.getBytes(StandardCharsets.UTF_8));

mockMvc.perform(get("/api/profile")
    .header(HttpHeaders.AUTHORIZATION, "Basic " + encoded));
```

This style requires manually concatenating the string, encoding it, and setting the header. `httpBasic` expresses the test intent more clearly:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;

mockMvc.perform(get("/api/profile")
    .with(httpBasic("user", "password")));
```

Both snippets send the same header for the illustrated credentials. `httpBasic` returns a `RequestPostProcessor`, which is applied via `.with(...)` to add the header to the request being built. It does not return a complete request and does not perform authentication itself when called.

## 2. What Happens When MockMvc Executes the Request?

```mermaid
sequenceDiagram
    participant T as Test
    participant M as MockMvc
    participant F as BasicAuthenticationFilter
    participant A as AuthenticationManager
    participant P as AuthorizationFilter
    participant C as Controller

    T->>M: perform(get(...).with(httpBasic(...)))
    M->>F: Authorization: Basic ...
    F->>A: Request username/password authentication
    alt Valid credentials
        A-->>F: Authenticated Authentication
        F->>P: Continue with SecurityContext
        alt Authorized
            P->>C: Allow request handling
            C-->>T: HTTP 200
        else Missing authority
            P-->>T: HTTP 403
        end
    else Invalid credentials
        A-->>F: AuthenticationException
        F-->>T: HTTP 401
    end
```

The diagram illustrates a standard HTTP Basic configuration. For a new request without an existing identity, `BasicAuthenticationFilter` reads the credentials from the header, creates an authentication request, and delegates it to `AuthenticationManager`. When using a standard username-and-password authentication mechanism, an `AuthenticationProvider` such as `DaoAuthenticationProvider` can look up the user via `UserDetailsService` and verify the password via `PasswordEncoder`.

After successful authentication, the identity is placed into the `SecurityContext`. HTTP authorization rules then determine whether the request is allowed to reach the controller. If authentication fails, Spring Security can invoke `AuthenticationEntryPoint` to return HTTP 401. Custom handlers or configurations with multiple authentication mechanisms may change the specific HTTP outcome.

The key point is that `httpBasic` only prepares the input data. Whether authentication succeeds is determined by the application, based on the configured filter chain, accounts, passwords, and providers.

## 3. Prerequisites for Testing HTTP Basic

For a test to properly exercise the HTTP Basic flow, you need:

- `spring-security-test` on the test classpath, with a version compatible with the application's Spring Security version.
- MockMvc wired with the application's Spring Security filter chain.
- A `SecurityFilterChain` with HTTP Basic enabled, such as via `.httpBasic(Customizer.withDefaults())`.
- An authentication mechanism capable of processing username/password credentials, along with test user data.
- Endpoints and authorization rules matching the test scenarios.

Example dependency declaration in Gradle for a project that already manages the Spring Security version:

```groovy
dependencies {
    testImplementation 'org.springframework.security:spring-security-test'
}
```

When using MockMvc built manually from a `WebApplicationContext`, integrate Spring Security with:

```java
mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

In a Spring Boot application, you can use auto-configured MockMvc for integration tests with security filters enabled. If you only use `standaloneSetup(controller)` without attaching the corresponding filter chain, having an `Authorization` header on the request does not prove that HTTP Basic is processed by Spring Security.

## 4. Complete Testing Example

Suppose the application has an endpoint `/api/profile` for authenticated users and `/api/admin` exclusively for users with the `ADMIN` role. The `alice` account only has the `READER` role. The test below sets up a small Servlet application in Spring Test to verify both authentication and authorization.

The example uses JUnit 5, Spring MVC, Spring Security, and Spring Security Test; it does not need to send requests over a running HTTP server.

```java
import java.security.Principal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.web.WebAppConfiguration;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

import static org.hamcrest.Matchers.startsWith;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringJUnitConfig(HttpBasicTest.Config.class)
@WebAppConfiguration
class HttpBasicTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void validCredentialsAllowAccess() throws Exception {
        mockMvc.perform(get("/api/profile")
                .with(httpBasic("alice", "test-password")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mockMvc.perform(get("/api/profile")
                .with(httpBasic("alice", "wrong-password")))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "WWW-Authenticate", startsWith("Basic ")));
    }

    @Test
    void unknownUserIsRejected() throws Exception {
        mockMvc.perform(get("/api/profile")
                .with(httpBasic("unknown", "test-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingCredentialsAreRejected() throws Exception {
        mockMvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "WWW-Authenticate", startsWith("Basic ")));
    }

    @Test
    void authenticatedUserWithoutRequiredRoleIsForbidden()
            throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(httpBasic("alice", "test-password")))
            .andExpect(status().isForbidden());
    }

    @Test
    void administratorCanAccessAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(httpBasic("admin", "admin-test-password")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin area"));
    }

    @Configuration
    @EnableWebMvc
    @EnableWebSecurity
    static class Config {

        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http)
                throws Exception {
            http
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/admin").hasRole("ADMIN")
                    .anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults());

            return http.build();
        }

        @Bean
        PasswordEncoder passwordEncoder() {
            return new BCryptPasswordEncoder();
        }

        @Bean
        UserDetailsService userDetailsService(PasswordEncoder encoder) {
            return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                    .password(encoder.encode("test-password"))
                    .roles("READER")
                    .build(),
                User.withUsername("admin")
                    .password(encoder.encode("admin-test-password"))
                    .roles("ADMIN")
                    .build()
            );
        }

        @Bean
        ProfileController profileController() {
            return new ProfileController();
        }
    }

    @RestController
    static class ProfileController {

        @GetMapping("/api/profile")
        String profile(Principal principal) {
            return principal.getName();
        }

        @GetMapping("/api/admin")
        String admin() {
            return "admin area";
        }
    }
}
```

In this example, the passwords stored in `UserDetailsService` are values hashed with BCrypt. When calling `httpBasic("alice", "test-password")`, the test must send the raw password, just like a real client. Passing the hashed value into `httpBasic` would not be equivalent to entering the correct password.

The `/api/profile` endpoint returns the `Principal` name, so the valid authentication test checks both HTTP 200 and the identity received by the controller. Test requests are created independently and do not reuse the session or authenticated identity of another request.

## 5. Result Verification Matrix

| Endpoint | Credentials | Expected Result | Meaning |
| --- | --- | --- | --- |
| `/api/profile` | Alice, correct password | 200 | Authenticated successfully and permitted access |
| `/api/profile` | Alice, wrong password | 401 | Authentication failed |
| `/api/profile` | Non-existent username | 401 | Authentication failed |
| `/api/profile` | No Authorization header | 401 | Resource requires authentication |
| `/api/admin` | Alice, correct password | 403 | Authenticated but missing ADMIN role |
| `/api/admin` | Admin, correct password | 200 | Authenticated and authorized to access |

HTTP 401 and HTTP 403 verify two different stages. In the configuration above, 401 means the request has not satisfied the authentication requirement; 403 means the identity has been authenticated but does not meet the authorization requirement.

The `WWW-Authenticate` header in a 401 response informs the client of the authentication scheme to use. The example checks the `Basic ` prefix because the realm value can vary by configuration. If the application sets up a custom `AuthenticationEntryPoint` or handles AJAX requests specially, set expectations that match the application's response policy.

## 6. Comparing `httpBasic` with Other Ways to Supply Identity in Tests

| Approach | Data Supplied to Test | Checks username/password via HTTP Basic? |
| --- | --- | --- |
| `.with(httpBasic("alice", "test-password"))` | HTTP Basic Authorization header | Yes, if the corresponding filter chain and authentication mechanism are active |
| `.with(user("alice").roles("READER"))` | Pre-built identity for the request | No |
| `@WithMockUser(username = "alice", roles = "READER")` | SecurityContext containing a mock identity | No |
| `.header("Authorization", "Basic ...")` | Manually constructed header | Yes, under the same configuration conditions |

Example using a pre-built identity:

```java
mockMvc.perform(get("/api/profile")
        .with(user("alice").roles("READER")))
    .andExpect(status().isOk());
```

In this snippet, `user` is a static method of `SecurityMockMvcRequestPostProcessors`. The user does not need to exist in the real user store. Therefore, this test is suitable when the goal is to verify authorization behavior for an already authenticated identity, but it will not catch password verification bugs in HTTP Basic.

Conversely, if the goal is to verify that a wrong password is actually rejected, you should not add `@WithMockUser` or `.with(user(...))` to the same request. A pre-existing identity can alter the authentication code path and cause the result to no longer reflect an independent header-based login scenario.

## 7. Testing in Combination with CSRF

`httpBasic` does not add a CSRF token. In a Servlet application with CSRF protection enabled, state-changing requests such as POST, PUT, or DELETE may require a valid token, even when the HTTP Basic credentials are correct.

Suppose the application has a POST endpoint `/api/preferences` allowing an authenticated user to update preferences:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;

// Assume the endpoint returns HTTP 200 when the update succeeds.
mockMvc.perform(post("/api/preferences")
        .with(httpBasic("alice", "test-password"))
        .with(csrf()))
    .andExpect(status().isOk());
```

This snippet illustrates how to combine two request post-processors for a different endpoint from the application in section 4. If an endpoint falls under CSRF protection, a request missing the token may receive 403 due to CSRF rather than the user's role. Therefore, control the CSRF condition when the test goal is to verify authentication or authorization; at the same time, write separate tests to verify that a missing or invalid CSRF token is rejected. Do not disable CSRF just to make a login test pass.

## 8. Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Correct password returns 401 | Missing matching account, mismatched password encoder, or HTTP Basic not properly configured | Check user data and SecurityFilterChain |
| Wrong password still returns 200 | Public endpoint, pre-existing identity, or security filters not attached to MockMvc | Use an endpoint requiring authentication, remove mock identities, and verify filters |
| Correct password returns 403 | Missing role or missing CSRF token | Check HTTP method, authorization rules, and CSRF configuration |
| Receives 302 to login page | Entry point configuration or filter chain prioritizes form login | Check the authentication mechanism applied to the URL |
| Receives 404 | Path or HTTP method does not match controller | Check mappings and security rules applied to the URL |
| Missing expected WWW-Authenticate header | Entry point has been customized or special handling exists for the request type | Check the entry point and request headers |

Do not log the `Authorization` header or real passwords when troubleshooting errors. Use test account names, HTTP status results, response data, and security configuration for diagnosis.

## 9. Assurance Scope of the Test

When run with the appropriate filter chain and providers, `httpBasic` helps verify whether requests carrying credentials pass through the HTTP Basic authentication mechanism and authorization rules. It also allows deliberately crafting requests with wrong passwords, non-existent users, or users lacking permissions.

MockMvc simulates requests and responses in a Servlet environment without establishing real network connections. Thus, this test does not verify HTTPS setup, TLS certificates, or whether a proxy forwards the `Authorization` header in a deployment environment. Those characteristics must be verified through integration tests against an actual HTTP server and appropriate deployment configuration.

Choose `httpBasic` when you need to send credentials using the HTTP Basic standard in MockMvc requests. A useful test suite should include at least a valid credentials case permitted access, an invalid credentials case rejected, and a valid identity lacking permissions receiving the outcome expected by the security policy.
