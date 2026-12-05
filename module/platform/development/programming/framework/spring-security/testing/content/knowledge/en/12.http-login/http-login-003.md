# formLogin and the Application's Login Processing Path

In a Spring Security application using form login, the page displaying the form and the endpoint receiving the username/password play two different roles. A user opens the login page with a GET request; upon submitting the form, the browser POSTs credentials to the URL that the login filter is listening on. If the two URLs or parameter names do not match the configuration, the request may not be processed as a login attempt.

This lesson belongs to the **HTTP Login** chapter of the `SPRING_SECURITY_TESTING` module, which focuses on verifying real authentication, authorization, and HTTP protection using `spring-security-test` across Servlet and Reactive applications. Learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied test cases. This lesson focuses on `formLogin` in Servlet applications: distinguishing the login page from the login processing URL, configuring username/password parameters, success/failure handlers, CSRF, and testing the login flow with `MockMvc`.

## 1. Form Login Has Two Paths with Two Responsibilities

A form login configuration usually has at least two URLs to understand clearly:

| URL | Typical Method | Handling Component | Responsibility |
| --- | --- | --- | --- |
| Login page, e.g. `GET /signin` | GET | Controller/view or Spring Security generated login page | Display the login form |
| Login processing URL, e.g. `POST /authenticate` | POST | `UsernamePasswordAuthenticationFilter` | Read credentials, invoke authentication manager, and handle the outcome |

The login page is where the user sees the form. The login processing URL is the address where the form submits credentials. **The login processing URL is normally handled by the filter and does not require a corresponding `@PostMapping` controller.**

With Servlet's default `formLogin(Customizer.withDefaults())` configuration:

- The default login page is typically at `GET /login`.
- The default filter processes `POST /login`.
- The default parameter names are `username` and `password`.
- When no custom login page is configured, Spring Security can generate a default login page.

When an application provides its own page, we typically configure `loginPage("/signin")`. If no separate processing URL is specified, Spring Security defaults to using the login page URL as the login processing URL; in that case the filter accepts `POST /signin`. When `loginProcessingUrl("/authenticate")` is explicitly set, the form must POST to `/authenticate`.

```mermaid
flowchart TD
    A["GET /signin"] --> B["Controller / View displays form"]
    B --> C["User enters email and passcode"]
    C --> D["POST /authenticate"]
    D --> E["UsernamePasswordAuthenticationFilter"]
    E --> F["AuthenticationManager / Provider"]
    F --> G{"Valid credentials?"}
    G -->|Yes| H["SuccessHandler"]
    G -->|No| I["FailureHandler"]
    H --> J["Redirect /dashboard or saved request"]
    I --> K["Redirect /signin?error"]
```

The GET and POST paths can be identical by default, yet their roles remain distinct: GET displays the form; POST is processed by the filter.

## 2. Configuring formLogin with loginPage and loginProcessingUrl

Suppose an application has a login page at `/signin`, the form submits to `/authenticate`, the username field is renamed to `email`, and the password field is renamed to `passcode`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FormLoginSecurityConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice@example.test")
                .password(encoder.encode("alice-password"))
                .roles("USER")
                .build();

        return new InMemoryUserDetailsManager(alice);
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/signin", "/assets/**").permitAll()
                .requestMatchers("/dashboard").authenticated()
                .anyRequest().denyAll())
            .formLogin(form -> form
                .loginPage("/signin")
                .loginProcessingUrl("/authenticate")
                .usernameParameter("email")
                .passwordParameter("passcode")
                .defaultSuccessUrl("/dashboard", true)
                .failureUrl("/signin?error")
                .permitAll())
            .build();
    }
}
```

Meaning of these settings:

- `loginPage("/signin")` specifies the custom login page URL. The application must provide a GET handler/view for this path.
- `loginProcessingUrl("/authenticate")` changes the POST URL handled by `UsernamePasswordAuthenticationFilter`.
- `usernameParameter("email")` and `passwordParameter("passcode")` change the form field names read by the filter.
- `defaultSuccessUrl("/dashboard", true)` sends users to the dashboard after a successful login, even if there was a previously saved request.
- `failureUrl("/signin?error")` sets the redirect URL when authentication fails.
- `permitAll()` allows access to the login page and login processing URL when the user is unauthenticated.

In the example, the username is an email to illustrate the form convention. This value is still passed to `UserDetailsService` as the account username; it does not automatically validate email format.

## 3. Providing a Login Page and HTML Form Matching the Configuration

With a custom login page, the application must provide a GET handler:

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginPageController {

    @GetMapping("/signin")
    String signIn() {
        return "signin";
    }
}
```

Example post-login endpoint that tests will access:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class DashboardController {

    @GetMapping("/dashboard")
    String dashboard(Authentication authentication) {
        return "dashboard-for-" + authentication.getName();
    }
}
```

The `signin.html` view must submit the form to the right URL with the right parameter names:

```html
<form method="post" action="/authenticate">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" autocomplete="username">

    <label for="passcode">Password</label>
    <input id="passcode" name="passcode" type="password"
           autocomplete="current-password">

    <!-- Add hidden CSRF input according to the template engine / application configuration. -->
    <button type="submit">Sign in</button>
</form>
```

When using Thymeleaf with Spring Security integration, a form with `th:action` pointing to a POST endpoint gets a CSRF token integrated via the template integration mechanism. If writing raw HTML or using another template engine, you must render the CSRF token appropriately. Do not remove CSRF just to make a login POST test run.

Four values must align:

| In Security Config | In Form | Example Value |
| --- | --- | --- |
| `loginPage(...)` | URL the user opens | `/signin` |
| `loginProcessingUrl(...)` | Form `action` | `/authenticate` |
| `usernameParameter(...)` | Username input `name` | `email` |
| `passwordParameter(...)` | Password input `name` | `passcode` |

If the form still submits to `/login` while the filter only handles `/authenticate`, the request will not be treated as a login attempt under the new configuration. Similarly, if the inputs are still named `username`/`password` while the filter reads `email`/`passcode`, the filter does not receive the expected values.

## 4. The Login Processing URL Is Handled by the Filter, Not a Controller

A common mistake is creating a controller:

```java
@PostMapping("/authenticate")
String authenticate(
        @RequestParam String email,
        @RequestParam String passcode) {
    // Do not manually authenticate this way if the application
    // already delegates form login to the Spring Security filter.
    return "redirect:/dashboard";
}
```

Once `formLogin().loginProcessingUrl("/authenticate")` is configured, Spring Security's login filter handles matching POST requests before they reach any controller. Normally you do not need—and should not create—a `@PostMapping` at the same URL to authenticate manually again. Doing so easily creates two competing login mechanisms and bypasses the protections handled by the filter chain.

Controllers/views are still needed for GETting the login page and post-login pages. The filter is responsible for reading credentials, calling `AuthenticationManager`, and passing the outcome to the success/failure handler.

If an application has a custom JSON login endpoint instead of an HTML form, that is a different mechanism: it requires designing an authentication filter/controller and saving the context explicitly. Do not confuse a custom JSON endpoint with `formLogin`'s `loginProcessingUrl`.

## 5. Success URL, Saved Request, and Success Handler

After credentials are valid, Spring Security must decide where to send the user. Common configurations:

| Configuration | Behavior |
| --- | --- |
| `defaultSuccessUrl("/dashboard")` | Redirects to dashboard if there is no matching saved request; a prior saved request may take precedence |
| `defaultSuccessUrl("/dashboard", true)` | Always uses dashboard as the post-login destination |
| `successHandler(handler)` | Delegates response decisions to a custom handler |

The example uses `defaultSuccessUrl("/dashboard", true)` so tests have a deterministic redirect. If you omit the `true` parameter, users may be redirected back to the URL they requested before being sent to the login page. This is often helpful for UX, but makes redirect assertions depend on request history.

If a JSON response is needed instead of a redirect, the application can configure a custom success handler. In that case, tests should assert status, body, or headers according to the API contract. Do not expect `302` if the success handler returns `200` or `204`.

## 6. Failure URL and Failure Handler

When username/password are invalid, the authentication filter passes the error to the failure handler. With:

```java
.formLogin(form -> form
    .failureUrl("/signin?error"))
```

Spring Security typically redirects to `/signin?error`. The login page can display a generic message such as "Invalid email or password". Do not disclose whether the email does not exist or the password is wrong, as that aids account enumeration.

You can use `failureHandler(...)` if you need a JSON response, audit logging, or a custom policy. Once a custom handler is used, tests must assert the exact response produced by that handler; do not simultaneously assume `failureUrl` still dictates the final outcome.

## 7. CSRF Protects the Login POST

Form login submits credentials via POST. When CSRF protection is enabled, POST requests require a valid token. The CSRF filter runs before the login filter; if the token is missing or invalid, the request can be rejected with `403` before username/password are checked.

In tests, use `csrf()` to isolate authentication behavior:

```java
mockMvc.perform(post("/authenticate")
        .param("email", "alice@example.test")
        .param("passcode", "alice-password")
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

If you want to verify CSRF protection, write a separate test:

```java
mockMvc.perform(post("/authenticate")
        .param("email", "alice@example.test")
        .param("passcode", "alice-password"))
    .andExpect(status().isForbidden());
```

The second test does not prove whether the password is right or wrong because the CSRF filter blocks the request before the authentication step. To test an invalid password, you must supply a valid CSRF token and then send the wrong password.

Do not disable CSRF just to make login testing convenient. If the application has a custom CSRF policy, assertions should follow that configuration.

## 8. Setting Up MockMvc and SecurityFilterChain

Add the `spring-security-test` dependency in the test scope:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

In Spring Boot:

```java
@SpringBootTest
@AutoConfigureMockMvc
class FormLoginTests {

    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` registers servlet filters from the application context by default. If building the client manually with `MockMvcBuilders`, you must apply Spring Security:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

Do not disable filters with `@AutoConfigureMockMvc(addFilters = false)` in tests meant to verify `UsernamePasswordAuthenticationFilter`, CSRF, or authorization. If the filter chain does not run, tests may exercise only the controller/view rather than login.

## 9. Testing the Login Page and Login Processing Route

With a custom login page, test GETting the page to ensure anonymous users can open it:

```java
mockMvc.perform(get("/signin"))
    .andExpect(status().isOk());
```

The login page must be accessible while unauthenticated. Forgetting `permitAll()` for the login page can cause the application to redirect in a loop to itself or return an access error.

Remember that the GET page and the POST processing route are not the same. The login page is a controller/view; the login processing URL is a filter endpoint. A test verifying only that GET `/signin` returns 200 does not prove that the filter handles POST credentials.

## 10. Testing Successful Login

Use the exact processing URL and parameter names configured:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;

import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

@Test
void validFormCredentialsAuthenticateAndCreateUsableSession()
        throws Exception {

    MvcResult loginResult = mockMvc.perform(post("/authenticate")
            .param("email", "alice@example.test")
            .param("passcode", "alice-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/dashboard"))
        .andExpect(authenticated()
                .withUsername("alice@example.test")
                .withRoles("USER"))
        .andReturn();

    MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);

    assertNotNull(session, "Successful form login should create a session");

    mockMvc.perform(get("/dashboard").session(session))
        .andExpect(status().isOk())
        .andExpect(content().string(
                "dashboard-for-alice@example.test"));
}
```

This test proves:
1. POST hits the configured login processing URL.
2. Form field names match `usernameParameter` and `passwordParameter`.
3. Valid CSRF allows the request to reach the authentication filter.
4. Authentication succeeds and the response goes through the success handler.
5. The session is retrieved from the login request and sent back on the next request to restore the identity.

`MockMvc` does not persist cookies/sessions automatically like a browser. To test a subsequent request using the same session, you must attach `.session(session)`. If the application is stateless or has a different session policy, adjust expectations to match the actual configuration.

## 11. Testing Wrong Password, Non-Existent Username, and Missing Credentials

When sending a wrong password with valid CSRF, the request reaches the login filter and is forwarded to the failure handler:

```java
@Test
void wrongPasswordRedirectsToFailureUrl() throws Exception {
    mockMvc.perform(post("/authenticate")
            .param("email", "alice@example.test")
            .param("passcode", "wrong-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/signin?error"));
}
```

A non-existent username must also fail:

```java
@Test
void unknownEmailUsesSameGenericFailureResponse() throws Exception {
    mockMvc.perform(post("/authenticate")
            .param("email", "unknown@example.test")
            .param("passcode", "any-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/signin?error"));
}
```

You can also test a POST with no credential fields. The filter typically reads an empty value for missing parameters and authentication fails; CSRF must still be valid for the request to reach the filter:

```java
@Test
void missingCredentialsReachFailureHandler() throws Exception {
    mockMvc.perform(post("/authenticate")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/signin?error"));
}
```

Distinguish this from an unauthenticated GET request to a private page:

```java
@Test
void anonymousRequestToDashboardIsRedirectedToLoginPage()
        throws Exception {
    mockMvc.perform(get("/dashboard"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/signin"));
}
```

The last case is not a form submission with missing credentials; it is a request to a private resource when the user has no authentication yet. Both situations may lead to the login page, yet they traverse different processing branches.

## 12. Wrong Processing URL or Wrong Parameter Names

If the filter is configured to handle `POST /authenticate` but the form/test sends `POST /login`, the request does not match the login filter. It is not a login attempt under the current configuration. Similarly, if the filter reads `email` but the test sends `username`, the username value becomes empty and authentication fails.

Example request with wrong parameter names:

```java
@Test
void wrongParameterNamesDoNotAuthenticate() throws Exception {
    mockMvc.perform(post("/authenticate")
            .param("username", "alice@example.test")
            .param("password", "alice-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/signin?error"));
}
```

This test helps catch contract mismatches between the HTML form and the Security configuration. However, when the URL does not match the filter, the outcome might be a redirect from authorization/entry point or another response depending on request matchers. To diagnose, check whether the filter matches the HTTP method/path and whether the test uses the right parameter names; do not rely solely on a generic status assertion.

Checklist when login fails unexpectedly:

- Does the form use the POST method?
- Does `action` match `loginProcessingUrl`?
- Does the username input `name` match `usernameParameter`?
- Does the password input `name` match `passwordParameter`?
- Is a valid CSRF token sent?
- Does the request actually pass through the intended `SecurityFilterChain`?
- Does `UserDetailsService` load the account and does `PasswordEncoder` match the password?

## 13. Custom Success/Failure Handlers and Responses

If an application requires JSON responses instead of redirects, custom success and failure handlers can be configured. The example below illustrates plain-text handlers to focus on the flow:

```java
import jakarta.servlet.http.HttpServletResponse;

.formLogin(form -> form
    .loginPage("/signin")
    .loginProcessingUrl("/authenticate")
    .successHandler((request, response, authentication) -> {
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain");
        response.getWriter().write(authentication.getName());
    })
    .failureHandler((request, response, exception) -> {
        response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    })
    .permitAll())
```

In production code, if returning JSON, use a serializer instead of manual string concatenation, and do not expose internal exception details. Handlers must also align with the session policy: if login is stateful, the context must be saved according to Spring Security's configured mechanism. When testing custom handlers, assert status, content type, body, and session per the actual contract instead of the default redirect URL.

When using `successHandler`, `defaultSuccessUrl` no longer determines the success response. When using `failureHandler`, `failureUrl` no longer determines the failure response. Choose one clear strategy for each branch.

## 14. Distinguishing Authentication Failure, Authorization Failure, and CSRF Failure

Several HTTP status codes can look similar even though their causes differ:

| Scenario | Example | Typical Response | Handling Layer |
| --- | --- | --- | --- |
| Wrong login password | POST processing URL, valid CSRF | Redirect to failure URL or handler status | Authentication filter/provider |
| Login missing username/password | POST processing URL, valid CSRF | Failure URL | Authentication filter/provider |
| Missing/invalid CSRF | Login POST without valid token | `403` | CSRF filter before login filter |
| Anonymous user calls dashboard | GET resource requiring login | Redirect to login page | Exception translation / entry point |
| Logged-in user lacks role | GET admin | `403` | Authorization |
| Login succeeds | POST processing URL | Redirect or handler response | Success handler |

Do not conclude a password is wrong from a POST returning `403` if the request lacked a CSRF token. Do not conclude login works just because GETting the login page returns `200`. Identify which URL, method, credentials, and filter/handler produced the response.

## 15. Boundary Between Servlet and Reactive

The `formLogin` and `MockMvc` examples above belong to the Servlet stack. In WebFlux, Spring Security provides `formLogin` in `SecurityWebFilterChain` and testing via `WebTestClient`. The filter mechanism is a reactive web filter, not Servlet's `UsernamePasswordAuthenticationFilter`.

Illustrative Reactive configuration:

```java
@Bean
SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/signin").permitAll()
            .pathMatchers("/dashboard").authenticated()
            .anyExchange().denyAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

The paths, login page rendering, and form POST tests must follow the actual WebFlux configuration. Use `WebTestClient` integrated with Spring Security; do not use `SecurityMockMvcRequestPostProcessors` or assume Servlet filters handle Reactive requests.

If you only want to test a Reactive controller after authentication, configurers like `mockUser()` can prepare a principal. If you want to verify real username/password checking, you must submit form credentials through the reactive form login filter and include similar wrong/missing credential tests.

## 16. Exercise: Verifying the Login Page and Processing URL Contract

Given the `/signin`, `/authenticate`, `email`, and `passcode` configuration above, write tests for these cases:

1. GET `/signin` while anonymous: the login page renders.
2. POST `/authenticate` with valid email/password and valid CSRF: the success handler redirects to `/dashboard`.
3. Send the same `MockHttpSession` to `/dashboard`: the user remains recognized.
4. POST `/authenticate` with wrong password and valid CSRF: redirects to `/signin?error`.
5. POST with non-existent email and valid CSRF: returns the same generic failure response.
6. POST with no email/passcode fields but valid CSRF: reaches the failure handler.
7. POST with valid credentials but missing CSRF: rejected before authentication.
8. POST to the old `/login` URL: proves the request does not match the configured processing URL.
9. Send field names `username/password` instead of `email/passcode`: catches form/config mismatch.
10. Logged-in user without ADMIN calls the admin endpoint: distinguishes authorization `403` from login failure.

When finished, state clearly the **login page**, **login processing URL**, **HTTP method**, **parameter names**, **CSRF token**, **authentication result**, **success/failure handler**, and **whether the session is resent**. These are the elements that determine whether an application's form login works properly and can be clearly verified with `MockMvc` or `WebTestClient`.
