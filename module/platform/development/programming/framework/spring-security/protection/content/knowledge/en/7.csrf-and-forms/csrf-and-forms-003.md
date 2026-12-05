# Adding Tokens to Login Buttons and Logout Forms

In the `SPRING_SECURITY_HTTP_PROTECTION` module, the two most common UI actions—**logging in** and **logging out**—are also HTTP operations that require CSRF protection when an application relies on cookie/session-based authentication. Spring Security can automatically validate CSRF for `POST /login` and `POST /logout`, but when developers write a custom UI, the HTML must actually submit the token that Spring Security expects.

Although the title mentions **login buttons** and **logout forms**, be precise: **the token is placed in the data of the form sending the request**, typically as an `<input type="hidden">` inside `<form>`; the `<button>` itself merely triggers submission. This lesson explains the mechanism in Spring MVC/Servlet, template engine variations, and a comparison with WebFlux/Reactive.

## 1. Learning Objectives

Upon completing this lesson, learners can:

- Explain why both **login CSRF** and **logout CSRF** matter, even though the login page does not yet require an authenticated user.
- Distinguish `GET /login` to display the UI, `POST /login` to perform authentication, and `POST /logout` to log out.
- Configure `SecurityFilterChain` and build a custom login page with `username`, `password`, and a CSRF token field.
- Build a **Log Out** button backed by a POST form, even when the button needs to be placed visually outside the form element.
- Compare Thymeleaf's automatic token insertion with JSP, plain HTML forms, and JavaScript.
- Understand invalidation of old tokens after authentication/logout and test valid, missing, and invalid token scenarios.
- Identify differences in WebFlux, where the token may be exposed via `Mono<CsrfToken>`.

## 2. Why Do Login and Logout Forms Need CSRF Protection?

### 2.1. Login CSRF: Forcing a Browser to Log In to Another Account

An often-overlooked scenario is an attacker who holds a valid account on the application and tricks a victim's browser into sending a login request with the **attacker's account credentials**.

If the application accepts an external login request without verifying its origin via a CSRF token, the victim may unknowingly use the application inside a session controlled by the attacker's account. Data the victim subsequently enters can be saved under that account. This is **login CSRF**; it does not require the attacker to know the victim's real password.

Therefore, even though `POST /login` must be accessible while **unauthenticated**, it should still be protected against CSRF in applications using session cookies.

### 2.2. Logout CSRF: Forcing a User to End Their Session

If logout is performed via `GET /logout` and the application does not require request confirmation, another site can lure the browser into issuing a GET request to terminate the user's session. This is a state-changing action that should not happen over GET.

With CSRF enabled by default, Spring Security uses **POST** for protected logout behavior. A `GET /logout` route in some default configurations may display a **logout confirmation page**, but should not be treated as a completed logout request. Exact behavior also depends on the application's `LogoutFilter`/logout page configuration.

### 2.3. Request Flow

```text
Browser                         Spring Security                 Application
     |                                |                            |
     | GET /login                     |                            |
     |------------------------------->|----> controller/view ------>|
     |<--- HTML form + CSRF token ----|<---------------------------|
     |                                |                            |
     | POST /login                    |                            |
     | username + password + _csrf    |                            |
     |------------------------------->|                            |
     |                                | 1. CsrfFilter validates    |
     |                                | 2. Authentication filter   |
     |<--------- Redirect ------------|                            |
     |                                |                            |
     | GET /dashboard                 |                            |
     |------------------------------->|----> render page --------->|
     |<--- HTML with logout form -----|<---------------------------|
     |                                |                            |
     | POST /logout + _csrf           |                            |
     |------------------------------->| 1. Validate CSRF           |
     |                                | 2. LogoutFilter handles    |
     |<------ /login?logout ----------|                            |
```

Ordering matters: CSRF can reject a request with **403 Forbidden before** the authentication filter receives username/password or before logout handlers run. Having a valid token also does not guarantee login success: the password may still be wrong, the account may be locked, or another security rule may deny it.

## 3. Configuring Spring Security Servlet for Both Operations

A complete example using Spring Boot with Spring MVC, Spring Security, and Thymeleaf. Core dependencies:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

Use the following illustrative configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/login", "/error", "/assets/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form
                        .loginPage("/login")
                        .defaultSuccessUrl("/dashboard", true)
                        .permitAll())
                .logout(logout -> logout
                        .logoutUrl("/logout")
                        .logoutSuccessUrl("/login?logout")
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails demo = User.withUsername("learner")
                .password(encoder.encode("demo-pass"))
                .roles("USER")
                .build();
        return new InMemoryUserDetailsManager(demo);
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
```

The `learner / demo-pass` account is strictly for this internal lab exercise; in real systems you must use an appropriate user store, password provisioning flow, and authentication policy. Never ship sample credentials or real passwords into deployed applications.

Reading the configuration by effect:

| Setting | Effect |
| --- | --- |
| `requestMatchers("/login", ...).permitAll()` | Unauthenticated users can access the login page; authorization rules do not block rendering the form. |
| `formLogin(...loginPage("/login"))` | Uses a custom login UI instead of Spring Security's auto-generated login page. |
| `defaultSuccessUrl("/dashboard", true)` | Always redirects to the dashboard after successful login in this exercise. |
| `logoutUrl("/logout")` | Defines the endpoint where `LogoutFilter` performs logout. |
| `logoutSuccessUrl("/login?logout")` | Redirect target after a successful logout. |
| `csrf(Customizer.withDefaults())` | Keeps default CSRF protection; POST login and logout must still carry a valid token. |

In particular, **`permitAll()` does not disable `CsrfFilter`**. Allowing an unauthenticated user to submit a login request does not mean allowing them to bypass CSRF.

In this example, `UsernamePasswordAuthenticationFilter` processes `POST /login` using the default parameter names `username` and `password`. **You do not need to create a `@PostMapping("/login")` in an MVC controller** just to authenticate with the default form; the request is handled inside the Spring Security filter chain. If you configure a different `loginProcessingUrl` or parameter names, update the form `action` and inputs accordingly.

## 4. Custom Login Page: The Token Lives in the Login Button's Form

### 4.1. Controller Displaying the Login Page

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class PageController {

    @GetMapping("/login")
    String login() {
        return "login";
    }

    @GetMapping("/dashboard")
    String dashboard() {
        return "dashboard";
    }
}
```

`GET /login` returns the template; `POST /login` is handled by Spring Security. Keep the GET route running through the normal security filter chain so the request receives a CSRF token. If you use `web.ignoring()` to skip all security filters for `/login`, the login page may not receive a token. `permitAll()` keeps the request inside the filter chain and is therefore more suitable here.

### 4.2. Thymeleaf Automatically Inserts the Hidden CSRF Input

Create `src/main/resources/templates/login.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Log In</title>
</head>
<body>
    <h1>Log In</h1>

    <p th:if="${param.error}">Invalid username or password.</p>
    <p th:if="${param.logout}">You have been logged out.</p>

    <form th:action="@{/login}" method="post">
        <label for="username">Username</label>
        <input id="username"
               name="username"
               type="text"
               autocomplete="username"
               required>

        <label for="password">Password</label>
        <input id="password"
               name="password"
               type="password"
               autocomplete="current-password"
               required>

        <button type="submit">Log In</button>
    </form>
</body>
</html>
```

**There is no need to write the `_csrf` input manually** in this template: when Thymeleaf runs with Spring MVC and Spring Security properly integrated, `th:action` on a POST form uses Spring MVC's `RequestDataValueProcessor`. Spring Security supplies `CsrfRequestDataValueProcessor` to add the CSRF field to the rendered HTML.

An example of the **returned HTML** might look like:

```html
<form action="/login" method="post">
    <label for="username">Username</label>
    <input id="username" name="username" type="text" required>

    <label for="password">Password</label>
    <input id="password" name="password" type="password" required>

    <button type="submit">Log In</button>
    <input type="hidden" name="_csrf" value="token-rendered-from-request">
</form>
```

This snippet is illustrative only. The real token value is generated by Spring Security; the parameter name is usually `_csrf`, though it can change depending on `CsrfTokenRepository` and configuration. Check **Network → Response** or **View Page Source** for `GET /login` to see the HTML actually rendered.

**Why isn't the token placed on `<button>`?** When the submit button is clicked, the browser sends the data of form controls belonging to the same `<form>`. A hidden input with `name` and `value` inside the form is submitted alongside username/password. Putting a token in a custom HTML attribute such as `data-csrf` on the button does not automatically include the token in the request body.

### 4.3. Manual Rendering with Thymeleaf

For plain HTML forms that do not trigger `RequestDataValueProcessor`, you can use the `_csrf` request attribute:

```html
<!-- Manual handling example: use only when the form does not already have a hidden CSRF input -->
<form action="/login" method="post">
    <input name="username">
    <input name="password" type="password">
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Log In</button>
</form>
```

The manual example uses action `/login` for an application running at root; if deployed under another context path, build the URL accordingly. Prefer `th:action="@{/login}"` when using Thymeleaf and verify whether a token is auto-generated before deciding to insert manually.

Since Spring Security 6, Servlet tokens are loaded lazily and apply token masking by default against BREACH. **The rendered hidden input value can change across GET requests** even when the token stored in the session has not changed. Use the value from the current request—never hardcode it, copy a token from another user's request, or read the raw value from the repository to inject into HTML.

### 4.4. When Using the Default Login Page

If you only configure `formLogin(Customizer.withDefaults())` without specifying `loginPage`, Spring Security can serve a default login page via `DefaultLoginPageGeneratingFilter`. The default page is generated with the proper form and CSRF integration when CSRF protection is enabled; learners only need to handle the token when **replacing it with the application's own login form**.

Avoid `<form method="get" action="/login">`: GET is only for fetching the UI, never for sending passwords or performing authentication. Username/password must be sent via POST over HTTPS.

## 5. Logout Form: The Real POST Behind the Logout Button

### 5.1. Dashboard with Thymeleaf

Create `src/main/resources/templates/dashboard.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Dashboard</title>
</head>
<body>
    <h1>Welcome</h1>

    <form th:action="@{/logout}" method="post">
        <button type="submit">Log Out</button>
    </form>
</body>
</html>
```

In the returned HTML, the logout form must contain a hidden CSRF input:

```html
<form action="/logout" method="post">
    <button type="submit">Log Out</button>
    <input type="hidden" name="_csrf" value="token-from-current-page">
</form>
```

This is a compact, reliable design: the submit button sits inside a POST form into which Spring Security has inserted the token. With default logout configuration and CSRF enabled, `POST /logout` passes through `CsrfFilter` and then `LogoutFilter`, runs the appropriate logout handlers, and redirects to `/login?logout`.

By default, Spring Security's logout mechanisms can clear authentication, invalidate `HttpSession`, and clear the security context. Exact side effects also depend on session configuration and any custom `LogoutHandler` beans. When the user returns to the login page, the new page must be rendered with a token matching the new session state.

### 5.2. Placing the Logout Button on a Navigation Bar

You can place an unobtrusive form in the document and bind a visible button elsewhere via the HTML `form` attribute:

```html
<!-- The form remains in the document and is processed by Thymeleaf -->
<form id="logoutForm" th:action="@{/logout}" method="post"></form>

<nav aria-label="Account">
    <button type="submit" form="logoutForm">Log Out</button>
</nav>
```

The button sits outside the `<form>` element yet remains associated with the form having `id="logoutForm"`. The hidden CSRF input **must belong to the submitted form**, not inside the button. Inspect the final HTML to verify that the renderer adds the token to the right form.

Examples of **unsuitable** logout buttons:

```html
<!-- Do not use GET to perform state-changing logout -->
<a href="/logout">Log Out</a>

<!-- Missing POST form + CSRF token -->
<button type="button" onclick="location.href='/logout'">Log Out</button>
```

With default CSRF-enabled configuration, the GET links above generally **do not log out directly**; they may lead to a confirmation page. If configuration is altered so GET triggers logout, link prefetching, link previews, or simple navigation can easily trigger an unintended state change.

### 5.3. Dynamic Buttons and JavaScript

If the UI has a JavaScript-driven logout button, it can still submit a standard POST form:

```html
<form id="logoutForm" th:action="@{/logout}" method="post"></form>
<button type="button" id="logoutButton">Log Out</button>

<script>
    document.getElementById("logoutButton").addEventListener("click", () => {
        document.getElementById("logoutForm").requestSubmit();
    });
</script>
```

`requestSubmit()` triggers standard form submission along with the input data rendered by Thymeleaf. Avoid constructing a manual POST request if unnecessary, since you would then have to pass the token in the body or appropriate header yourself.

If you must use `fetch` to log out without a full page reload, read the token and header name from the server, for example via Thymeleaf:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">

<button type="button" id="logoutFetchButton">Log Out</button>
<script>
    document.getElementById("logoutFetchButton").addEventListener("click", async () => {
        const token = document.querySelector('meta[name="_csrf"]').content;
        const headerName = document.querySelector('meta[name="_csrf_header"]').content;

        const response = await fetch("/logout", {
            method: "POST",
            credentials: "same-origin",
            headers: { [headerName]: token }
        });

        if (!response.ok) {
            throw new Error("Logout failed: " + response.status);
        }
        // Fetch may follow internal redirects; navigate the UI manually after success.
        window.location.assign("/login?logout");
    });
</script>
```

**Notes when using `fetch`:** This example assumes the application runs at the context root and the token/header are exposed in Thymeleaf HTML. With a non-root context path, generate the logout/login URLs from the server instead of hardcoding them. A redirect response in `fetch` does not mean the browser navigates automatically; the application must manage navigation. In environments using custom redirects or cross-origin calls, review credential mode, CORS, cookies, and error handling.

In many server-rendered applications, **a standard POST form is simpler and has fewer JavaScript dependencies**.

## 6. Using JSP and Other Template Engines

### 6.1. Spring MVC JSP with Spring Security Tags

When using plain HTML forms in JSP, you can insert the token using the `<sec:csrfInput />` tag from the `spring-security-taglibs` artifact:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="sec" uri="http://www.springframework.org/security/tags" %>

<c:url var="loginUrl" value="/login"/>
<c:url var="logoutUrl" value="/logout"/>

<!-- Login page -->
<form action="${loginUrl}" method="post">
    <label for="username">Username</label>
    <input id="username" name="username">
    <label for="password">Password</label>
    <input id="password" name="password" type="password">
    <sec:csrfInput />
    <button type="submit">Log In</button>
</form>

<!-- Placed on an authenticated page -->
<form action="${logoutUrl}" method="post">
    <sec:csrfInput />
    <button type="submit">Log Out</button>
</form>
```

`<sec:csrfInput />` generates a CSRF hidden input if CSRF is enabled. For JSP using Spring MVC's `<form:form>`, CSRF can be integrated automatically via `RequestDataValueProcessor`; do not add `<sec:csrfInput />` inside a form that already generates the input automatically.

For older Java EE/JSP projects, the JSTL URI may be `http://java.sun.com/jsp/jstl/core`; the example above targets the corresponding Jakarta platform. Ensure the taglib and servlet container match the same Jakarta/Java EE generation.

### 6.2. Plain JSP Form Using Request Attributes

Without the JSP security taglib, you can read the parameter name and token from the `_csrf` request attribute:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:url var="logoutUrl" value="/logout"/>

<form action="${logoutUrl}" method="post">
    <input type="hidden"
           name="${_csrf.parameterName}"
           value="${_csrf.token}">
    <button type="submit">Log Out</button>
</form>
```

This same principle applies to plain HTML login forms in JSP. **Never hardcode the token** and never reuse a fixed token string across all sessions.

### 6.3. FreeMarker, Mustache, or Custom Renderers

Engines that do not automatically invoke `RequestDataValueProcessor` must receive the token from the controller/request model. In Servlet, `CsrfToken` can be exposed by Spring Security under the `_csrf` request attribute or the key `CsrfToken.class.getName()`.

Example controller passing the request-exposed token to the model:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class ManualLoginController {

    @GetMapping("/manual-login")
    String manualLogin(HttpServletRequest request, Model model) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
                CsrfToken.class.getName());

        if (csrf == null) {
            throw new IllegalStateException("CSRF token has not been provided");
        }

        model.addAttribute("csrfParam", csrf.getParameterName());
        model.addAttribute("csrfValue", csrf.getToken());
        return "manual-login";
    }
}
```

`/manual-login` is the GET URL to render **the UI**; if you want to use this route in `loginPage`, configure matching endpoints. The form in the template can still POST to `/login` if that is the `loginProcessingUrl` configured in Spring Security.

Mustache example:

```html
<form method="post" action="/login">
    <input name="username">
    <input name="password" type="password">
    <input type="hidden" name="{{csrfParam}}" value="{{csrfValue}}">
    <button type="submit">Log In</button>
</form>
```

Variables like `{{...}}` must be rendered by the engine with proper HTML escaping enabled; never output untrusted data into markup without encoding. For a logout form, change the action to `/logout`, remove username/password, and keep the hidden token. If using a custom `csrfRequestAttributeHandler`, the token value exposed on the request may be formatted differently; use the exact token Spring Security expects on submission.

## 7. CSRF Token Lifecycle Around Login and Logout

With default Servlet CSRF configuration, `HttpSessionCsrfTokenRepository` stores the expected token in the session and Spring Security 6 typically handles tokens lazily/deferred. The following moments are important:

| Event | What to Know |
| --- | --- |
| GET login page | The view uses the token from the request; rendering the token may initialize/load the session token. |
| Valid POST login, authentication succeeds | Spring Security has `CsrfAuthenticationStrategy`, which invalidates the old CSRF token upon successful authentication. |
| Redirect after login | The new view must obtain the appropriate token after authentication/session state changes. |
| Valid POST logout | `CsrfLogoutHandler` invalidates the old CSRF token; logout also commonly invalidates the session/security context. |
| New GET login after logout | The new page generates/loads a fresh token as needed so the user can log in again. |
| Submitting an old form after session changes | A previously rendered token may be rejected with 403; reload the form to obtain a new token. |

Two practical consequences:

1. **Do not cache HTML forms containing tokens across sessions.** Ensure the token matches the user/session and request context.
2. **Do not assume an old token works forever.** When a frontend drives login/logout via AJAX, it needs a mechanism to receive the new token after authentication changes; with normal server-rendered flows and GET redirects, the next form is rendered with the right token.

Do not confuse changes in **the displayed token string** across GET requests (due to BREACH token masking) with **the token stored in the repository being rotated**. When testing, observe POST behavior using the exact rendered token rather than merely comparing strings between two pages.

## 8. Testing Login and Logout with Spring Security Test

### 8.1. Scenario Matrix

| Scenario | Request | Expected Result in the Example Config |
| --- | --- | --- |
| Open login page | GET `/login` | 200; HTML contains username/password and hidden CSRF input. |
| Missing CSRF on login | POST `/login` with username/password, no token | 403; authentication is not processed. |
| Invalid CSRF on login | POST `/login` with wrong token | 403. |
| Login with valid account and valid CSRF | POST `/login` with valid token | Redirect to `/dashboard`, user is authenticated. |
| Login with wrong password, valid CSRF | POST `/login` with valid token | Redirect to `/login?error` per default form login behavior. |
| Open dashboard | GET `/dashboard` while authenticated | 200; HTML contains a `POST /logout` form and token. |
| Missing CSRF on logout | POST `/logout` without token | 403; logout filter does not process the request. |
| Logout with valid CSRF | POST `/logout` with valid logged-in session | Performs logout, redirects to `/login?logout`. |
| Click GET `/logout` link | GET `/logout` | Should not act as a shortcut to log out when CSRF is enabled; may show a confirmation page. |

Redirect codes and paths depend on specific configuration; this table reflects the illustrative `SecurityConfig` above.

### 8.2. Testing with MockMvc

`spring-security-test` provides `csrf()` and `csrf().useInvalidToken()` to simulate valid and invalid requests. Example:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LoginLogoutCsrfTests {

    @Autowired
    MockMvc mvc;

    @Test
    void customLoginPageHasToken() throws Exception {
        mvc.perform(get("/login"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));
    }

    @Test
    void loginWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/login")
                        .param("username", "learner")
                        .param("password", "demo-pass"))
                .andExpect(status().isForbidden());
    }

    @Test
    void loginWithWrongCsrfIsForbidden() throws Exception {
        mvc.perform(post("/login")
                        .with(csrf().useInvalidToken())
                        .param("username", "learner")
                        .param("password", "demo-pass"))
                .andExpect(status().isForbidden());
    }

    @Test
    void loginWithValidCsrfSucceeds() throws Exception {
        mvc.perform(post("/login")
                        .with(csrf())
                        .param("username", "learner")
                        .param("password", "demo-pass"))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/dashboard"))
                .andExpect(authenticated().withUsername("learner"));
    }

    @Test
    void logoutWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/logout")
                        .with(user("learner")))
                .andExpect(status().isForbidden());
    }

    @Test
    void logoutWithValidCsrfRedirects() throws Exception {
        mvc.perform(post("/logout")
                        .with(user("learner"))
                        .with(csrf()))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/login?logout"));
    }
}
```

These are MockMvc integration tests using the exercise's configuration and in-memory user. `.with(csrf())` **does not prove that the HTML automatically inserts the token**, because the test helper injects the token directly into the request. Therefore, inspect GET login and GET dashboard via HTML assertions or a real browser to confirm each form renders properly.

Testing the logout form inside the dashboard using MockMvc with a mock user:

```java
@Test
void dashboardContainsLogoutForm() throws Exception {
    mvc.perform(get("/dashboard").with(user("learner")))
            .andExpect(status().isOk())
            .andExpect(content().string(containsString("action=\"/logout\"")))
            .andExpect(content().string(containsString("name=\"_csrf\"")));
}
```

For projects using a context path, adjust the action URL assertion accordingly; consider inspecting the DOM with a proper parser if there are multiple forms and you must verify the hidden input resides inside **the right form**.

### 8.3. Observing in the Browser

1. Open `GET /login` and inspect **Response HTML**, finding the `type="hidden"` input containing the CSRF name/value.
2. Submit the login form with a wrong password but a valid token; if redirected to `/login?error`, CSRF passed and authentication rejected the credentials.
3. Log in successfully, open the dashboard, and inspect the logout form: it must have `method="post"`, action `/logout`, and a token.
4. Click the button to log out and verify the configured redirect occurs.
5. Use DevTools **Copy as cURL** to replay the login/logout requests, first omitting the token and then using an invalid token while keeping everything else unchanged: expect 403 at the CSRF layer.
6. Try re-submitting an old token after authentication/session has changed; if 403 occurs, load a fresh page to get the current token.

Do not log token values or use sample tokens from this lesson to send real requests. When diagnosing 403, distinguish CSRF errors from authentication, authorization, session cookie, and action URL issues.

## 9. Spring WebFlux/Reactive

In Reactive applications, the security goals remain the same as in Servlet: the login page must send a token with POST login; the logout form must perform a POST with a token. However, the implementing components are `CsrfWebFilter` and the reactive stack instead of Servlet's `CsrfFilter`.

Basic configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/login", "/assets/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .logout(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This configuration is **specifically for WebFlux applications**; do not combine it with the Servlet configuration in the same runnable example. When using the default login page, Spring Security can generate appropriate HTML automatically. If a custom view is needed, ensure the token is included in the form actually rendered by the application.

In WebFlux, Spring Security exposes `Mono<CsrfToken>` on `ServerWebExchange` under the key `CsrfToken.class.getName()`. For custom templates, resolve the publisher and put the token data into the model:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
public class ReactiveLoginPageController {

    @GetMapping("/login")
    Mono<String> login(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> tokenPublisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            return Mono.error(new IllegalStateException(
                    "CSRF token is not present in exchange"));
        }

        return tokenPublisher.map(csrf -> {
            model.addAttribute("csrfParameterName", csrf.getParameterName());
            model.addAttribute("csrfTokenValue", csrf.getToken());
            return "login";
        });
    }
}
```

In the appropriate template engine, use `csrfParameterName` / `csrfTokenValue` to render the hidden input for login or logout forms; if Reactive Thymeleaf already inserts the token automatically, do not insert it manually again. **Do not cast `Mono<CsrfToken>` to `CsrfToken`**, and do not call `block()` on the event loop to extract the token.

WebFlux testing can use `WebTestClient` with `SecurityMockServerConfigurers.csrf()` to test POST requests carrying a valid CSRF token. Missing-token and invalid-token tests must be written separately; exact success status also depends on Reactive authentication and logout handler configuration.

## 10. Common Errors

| Symptom | Common Cause | How to Diagnose and Fix |
| --- | --- | --- |
| Login returns 403 even with valid username/password | `POST /login` is missing or has an invalid CSRF token. | Inspect the GET login HTML and POST Form Data; add the token via proper template integration. |
| Login returns `/login?error` instead of 403 | CSRF passed, but authentication failed. | Check account credentials, password encoder, and `username`/`password` parameter names. |
| Login form is not displayed | `GET /login` is unauthorized, or controller is missing when using a custom `loginPage`. | Allow `permitAll()` on GET login and declare the controller/view; keep the request inside the security chain. |
| POST login returns 404 or does not authenticate | `action` does not match `loginProcessingUrl`, or another controller/router handles it. | Check `formLogin` settings and Network tab; align the POST action with the exact URL. |
| Clicking Log Out does not log out | Using `<a href="/logout">` sends a GET; the app requires POST. | Use a POST form with a CSRF hidden input and a `type="submit"` button. |
| Logout returns 403 | Missing token, wrong-session token, or session changed. | Inspect form HTML and session cookie; reload the page after login if the token is stale. |
| Logout form has two `_csrf` fields | Both auto-inserted via `th:action`/form tags and manually added. | Use only one insertion method per form and inspect the final HTML. |
| Next form POST after login returns 403 | Old token was cleared/rotated per authentication lifecycle. | Render/refetch a new token after login; do not cache forms from the previous session. |
| Fetch logout returns a redirect, but UI does not navigate | `fetch` follows redirects internally without changing the page URL. | Navigate via JavaScript upon success as designed. |
| Reactive template lacks a token | Mistakenly reading `Mono<CsrfToken>` as a synchronous object. | Consume the publisher before rendering, or use the template engine's Reactive integration. |

## 11. End-of-Lesson Exercise

**Problem:** Build a login page and a dashboard with a Log Out button for a session-based application. Users visit `/login`, sign in with the sample account, access `/dashboard`, and then log out via POST. Do not disable CSRF.

Steps and expected outputs:

1. Create a `SecurityFilterChain` with `formLogin().loginPage("/login")`, `logoutUrl("/logout")`, and CSRF enabled; explain why `permitAll()` on login does not disable CSRF.
2. Write `login.html` with `th:action` and a submit button; confirm the hidden input generated by Thymeleaf/Spring Security in the HTML response.
3. Write `dashboard.html` with a POST logout form; also try placing the button outside the form using the `form` attribute while still sending the token.
4. Test four requests: login without token, login with valid token, logout without token, logout with valid token; record actual status codes and behavior.
5. Intentionally change the logout form to a GET link and explain why that violates HTTP safe method principles and default CSRF policy.
6. Perform a login/logout cycle and reopen a page; compare old and new token behavior, explaining the role of `CsrfAuthenticationStrategy` / `CsrfLogoutHandler`.
7. If building a Reactive version, identify the `Mono<CsrfToken>` object and describe how the renderer includes the token in login/logout forms without blocking the event loop.

**Done when:** Both login and logout forms contain valid tokens when rendered, valid POSTs succeed, missing/invalid-token POSTs are blocked per configuration, and the learner understands that the token belongs to **form data**, not a decorative attribute on the button.

## References

- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF for login/logout, deferred tokens, BREACH, and token handling strategies.
- [Spring Security — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html): custom login page, parameter names, and login flow.
- [Spring Security — Servlet Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): POST requirement when CSRF is enabled, logout handlers, and logout success.
- [Spring Security — JSP Tag Libraries](https://docs.spring.io/spring-security/reference/servlet/integrations/jsp-taglibs.html): `<sec:csrfInput />` and JSP integration.
- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` and `useInvalidToken()`.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `Mono<CsrfToken>`.
