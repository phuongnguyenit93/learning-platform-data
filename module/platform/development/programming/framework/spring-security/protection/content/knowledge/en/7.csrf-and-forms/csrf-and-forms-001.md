# Inserting Tokens into Server-Rendered Forms

In a Spring Security application that uses a browser and session cookies, having forms for login, profile updates, feedback submission, or logout usually means protecting state-changing operations against **Cross-Site Request Forgery (CSRF)**. This lesson explains how to include a CSRF token in **server-rendered HTML forms**, first with Spring MVC/Servlet and then comparing it with Spring WebFlux/Reactive.

## 1. Learning Outcomes

After this lesson, learners can:

- Explain why a session cookie is not enough to prove that a POST form was genuinely initiated by the user.
- Distinguish between **the token expected by the server**, **the token rendered in HTML**, and **the token sent back with the request**.
- Use the automatic token insertion mechanism of **Thymeleaf** and **Spring MVC form tags**.
- Manually insert a token into an HTML/JSP form when the view does not support automatic integration, avoiding duplicate insertion.
- Identify the differences between Servlet (`CsrfFilter`, `HttpServletRequest`) and Reactive (`CsrfWebFilter`, `ServerWebExchange`, `Mono<CsrfToken>`).
- Test valid token, missing token, and invalid token cases and handle HTTP 403 errors.

**Scope:** HTML forms returned from the server (server-side rendering); AJAX/SPA calls are only mentioned when distinguishing how tokens are transmitted. CSRF protection must be enabled and requests must pass through the Spring Security filter chain.

## 2. Why Do Forms Need a Token?

Suppose a user is already logged in to a banking application at `bank.example`. The browser automatically attaches authentication cookies to matching requests. A malicious page can construct a POST form targeting that application; if the server only checks the cookie, the forged request may be processed as a user action.

A CSRF token prevents this by requiring state-changing requests to carry an additional value that a malicious page cannot read from the legitimate page. The server compares the received value against the expected token associated with the corresponding security context.

```text
1. GET /feedback  ────────────────> Spring application
2.                                Spring Security generates/loads CSRF token
3. <── HTML with hidden input _csrf ── View engine renders form
4. User submits form:
   POST /feedback
   Session cookie + message + _csrf ─> CsrfFilter validates token
5.                                Valid: process POST
                                  Missing/invalid: reject (default 403)
```

The key point: the browser **automatically sends cookies**, but **does not automatically know the legitimate page's token value to put into a form field**. Therefore, the token must be added to the request data, typically via a hidden input:

```html
<form method="post" action="/feedback">
    <input name="message" type="text">
    <input type="hidden" name="_csrf" value="server-rendered-token-value">
    <button type="submit">Submit</button>
</form>
```

`value` is only an illustrative placeholder. In a real application, **never hardcode the token**, do not use a fixed token for all users, and do not place the token in the URL. A hidden input is still visible in DevTools; CSRF protection does not rely on hiding the token from the user themselves. XSS can still read the page's token, so CSRF defense does not replace XSS prevention.

The `GET`, `HEAD`, `OPTIONS`, and `TRACE` methods are considered safe by default; do not use them to perform state changes. Spring Security checks CSRF by default for unsafe methods such as `POST`, `PUT`, `PATCH`, and `DELETE`.

## 3. How Spring Security Works on Servlet

Under standard configuration, Spring Security **enables CSRF by default**. The relevant components are:

| Component | Role |
| --- | --- |
| `CsrfFilter` | Intercepts requests requiring CSRF protection, reads the token from the request, and validates it. |
| `CsrfTokenRepository` | Generates, stores, and loads the expected token; defaults to `HttpSessionCsrfTokenRepository`. |
| `CsrfTokenRequestHandler` | Exposes the token to the view layer and resolves the token sent by the client. |
| `CsrfRequestDataValueProcessor` | Integrates with view engines/Spring form tags to automatically generate hidden inputs for appropriate forms. |
| `_csrf` attribute | An `HttpServletRequest` attribute allowing templates to access `parameterName`, `token`, and `headerName`. |

Since Spring Security 6, the token is **loaded lazily** when needed, such as when rendering a form or processing a POST. The default handler is `XorCsrfTokenRequestAttributeHandler`, which outputs a masked/encoded value to mitigate BREACH attacks. Because of this, **the value displayed across two GET requests may differ even though the token stored in the session remains unchanged**. Do not compare hidden input strings across renders to conclude there is a bug; instead, test by submitting the token rendered by that exact page.

When submitting a form, the parameter is usually named `_csrf`, though the actual name comes from `_csrf.parameterName`. Do not rely on the default name if the application has custom configuration.

## 4. Spring MVC + Thymeleaf Example: Automatic Token Insertion

### 4.1. Minimal Configuration

For Spring Boot (Servlet), use the appropriate dependencies:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

The configuration below allows opening the feedback page without logging in, to demonstrate that `permitAll()` **does not disable CSRF** for POST requests:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/feedback").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

In a real application, authorize each endpoint according to business rules; `permitAll()` here only makes the exercise easier to verify.

The controller handles GET to return the view and POST to simulate saving data:

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
public class FeedbackController {

    @GetMapping("/feedback")
    String form() {
        return "feedback";
    }

    @PostMapping("/feedback")
    String submit(@RequestParam String message,
                  RedirectAttributes redirectAttributes) {
        // In a real system: validate and persist data according to business rules.
        redirectAttributes.addFlashAttribute("result", "Submitted: " + message);
        return "redirect:/feedback";
    }
}
```

Create `src/main/resources/templates/feedback.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Submit Feedback</title>
</head>
<body>
    <p th:if="${result}" th:text="${result}"></p>

    <form th:action="@{/feedback}" method="post">
        <label for="message">Message</label>
        <input id="message" name="message" required>
        <button type="submit">Submit Feedback</button>
    </form>
</body>
</html>
```

**There is no need to write a hidden input manually** in this template. When Thymeleaf processes `th:action` on a POST form with Spring/Spring Security integration, `CsrfRequestDataValueProcessor` adds the token to the form. Inspect **Network → Response** for `GET /feedback` or **View Page Source** to see the rendered HTML looking like this:

```html
<form action="/feedback" method="post">
    <label for="message">Message</label>
    <input id="message" name="message" required>
    <button type="submit">Submit Feedback</button>
    <input type="hidden" name="_csrf" value="actual-server-generated-token">
</form>
```

The actual position and value of the hidden input may differ from the example. When clicking **Submit Feedback**, the browser sends both `message` and `_csrf` in the body along with the session cookie; `CsrfFilter` validates the token before the request reaches the controller.

### 4.2. When Manual Insertion Is Needed with Thymeleaf

For plain HTML forms or custom template setups where automatic integration is not active, you can use the `_csrf` attribute:

```html
<!-- Use the manual approach only when the form does not receive an auto-inserted token -->
<form action="/feedback" method="post">
    <input name="message" required>
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Submit</button>
</form>
```

This snippet assumes the template is rendered with Thymeleaf and the `_csrf` attribute is present in the request. If the application is deployed under a context path other than `/`, build the action URL accordingly. **Do not mix the manual approach with the automatic mechanism** if it already inserts the token; the easiest way to verify is to inspect the final HTML and ensure each form has one valid token field.

## 5. JSP and Spring MVC Form Tags

### 5.1. Spring Form Tag Adds the Token Automatically

When using the Spring MVC form tag library, `<form:form>` integrates with `RequestDataValueProcessor`:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form action="/feedback" method="post">
    <label for="message">Message</label>
    <input id="message" name="message">
    <button type="submit">Submit</button>
</form:form>
```

With proper integration, Spring Security automatically adds the CSRF input to the returned HTML. **Do not manually add** a `_csrf` field inside `<form:form>` just because it is not visible in the JSP source: always inspect the rendered HTML.

### 5.2. Plain HTML Forms in JSP

If using a standard `<form>` tag, you can read the `_csrf` request attribute directly and use JSTL `c:url` to build the URL according to the application's context:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:url var="feedbackUrl" value="/feedback" />

<form action="${feedbackUrl}" method="post">
    <input name="message">
    <input type="hidden"
           name="${_csrf.parameterName}"
           value="${_csrf.token}">
    <button type="submit">Submit</button>
</form>
```

The example above uses the JSTL taglib URI for modern Jakarta environments; for older Java EE applications, the URI may be `http://java.sun.com/jsp/jstl/core`. You must use a JSTL version compatible with your actual platform.

If the project includes the `spring-security-taglibs` module, you can use the **`<sec:csrfInput />`** tag instead of a manual input:

```jsp
<%@ taglib prefix="sec" uri="http://www.springframework.org/security/tags" %>

<form action="/feedback" method="post">
    <input name="message">
    <sec:csrfInput />
    <button type="submit">Submit</button>
</form>
```

`sec:csrfInput` generates a hidden input when CSRF is enabled. This tag is useful in plain HTML forms; **do not repeat it inside `<form:form>`**, which already has automatic insertion.

## 6. Comparison with Spring WebFlux/Reactive

In WebFlux, the corresponding component is `CsrfWebFilter`, which by default stores tokens in `WebSession` via `WebSessionServerCsrfTokenRepository`. Instead of retrieving `CsrfToken` directly from `HttpServletRequest` as in Servlet, Spring Security provides a **`Mono<CsrfToken>`** in the `ServerWebExchange` attributes under the key `CsrfToken.class.getName()`.

| Aspect | Spring MVC / Servlet | Spring WebFlux / Reactive |
| --- | --- | --- |
| Filter | `CsrfFilter` | `CsrfWebFilter` |
| Default storage | `HttpSession` | `WebSession` |
| Initial attribute | `_csrf` in request | `Mono<CsrfToken>` in exchange |
| Template integration | Thymeleaf, Spring MVC form tags | Reactive-integrated Thymeleaf |
| Rendering target | Hidden input with name/value from `CsrfToken` | Hidden input with name/value from `CsrfToken` after the `Mono` is resolved |

Example WebFlux configuration (use instead of Servlet; **do not combine both filter chains in the same sample application**):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.config.web.server.ServerHttpSecurity;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/feedback").permitAll()
                        .anyExchange().authenticated())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

In **WebFlux + Thymeleaf**, `<form th:action="@{/feedback}" method="post">` can still auto-insert the token through `RequestDataValueProcessor` integration. When using a custom view engine, ensure `Mono<CsrfToken>` is subscribed/resolved before rendering the token. Do not cast the exchange attribute directly to `CsrfToken`, and do not arbitrarily call `block()` in a reactive flow.

If a custom template needs access to `_csrf`, one approach is to expose the token via the model:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@ControllerAdvice
public class ReactiveCsrfModelAdvice {

    @ModelAttribute
    Mono<CsrfToken> csrfForView(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenPublisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            return Mono.empty();
        }

        return tokenPublisher.doOnNext(token ->
                exchange.getAttributes().put("_csrf", token));
    }
}
```

This is an **option for templates requiring manual handling**; properly integrated Thymeleaf usually does not need this class. The `_csrf` attribute is only available after the publisher resolves, so you must verify the view engine's rendering lifecycle and avoid creating an extra token field if one is already added automatically.

## 7. Testing Protected Forms

### 7.1. Direct Verification in the Browser

1. Open `GET /feedback`; inspect the returned HTML to ensure it contains `<input type="hidden" ...>` with the appropriate token parameter name.
2. Open **Network**, submit the form, and inspect `POST /feedback`: **Form Data / Payload** must contain both the business data and the CSRF parameter, along with the matching session cookie.
3. Submit normally: the request passes the CSRF check and receives the business response (for example, a 302 redirect).
4. Use DevTools **Copy as cURL**, then remove the CSRF parameter or replace its value with an invalid string while keeping the cookie: by default, the request is blocked with **403 Forbidden**.
5. Try re-submitting an old form after logging in/logging out or changing sessions: if the old token no longer matches, you must reload the page to get a new token.

Note: A POST with a valid token can still be rejected due to **authentication, authorization, or validation**; a valid token only proves that the request passed the CSRF check.

### 7.2. Automating with MockMvc (Servlet)

The following example verifies both the rendered HTML and the accept/reject behavior on `/feedback`:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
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
class FeedbackCsrfTests {

    @Autowired
    MockMvc mvc;

    @Test
    void formRendersCsrfInput() throws Exception {
        mvc.perform(get("/feedback"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));
    }

    @Test
    void missingTokenIsForbidden() throws Exception {
        mvc.perform(post("/feedback").param("message", "hello"))
                .andExpect(status().isForbidden());
    }

    @Test
    void wrongTokenIsForbidden() throws Exception {
        mvc.perform(post("/feedback")
                        .with(csrf().useInvalidToken())
                        .param("message", "hello"))
                .andExpect(status().isForbidden());
    }

    @Test
    void validTokenReachesController() throws Exception {
        mvc.perform(post("/feedback")
                        .with(csrf())
                        .param("message", "hello"))
                .andExpect(status().is3xxRedirection());
    }
}
```

`csrf()` is a test utility from `spring-security-test` used to attach a valid token to a MockMvc request; `useInvalidToken()` intentionally generates an invalid token. It does not replace testing **that the rendered HTML actually contains the hidden input**; these two test groups complement each other.

For WebFlux, `spring-security-test` provides the `WebTestClient` mutator `SecurityMockServerConfigurers.csrf()`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

// Assumes WebTestClient is already configured with Spring Security.
webTestClient.mutateWith(csrf())
        .post()
        .uri("/feedback")
        .bodyValue("message=hello")
        .header("Content-Type", "application/x-www-form-urlencoded")
        .exchange();
```

In the WebFlux snippet, the exact success status depends on the controller and authorization configuration; add assertions suited to the actual endpoint. Test missing or invalid tokens separately to confirm WebFlux returns HTTP 403 when a request is subject to CSRF protection.

## 8. Common Issues and Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| POST returns 403 without reaching the controller | Missing or invalid CSRF token | Inspect the POST payload and the rendered input; compare against the expected token in the same session. |
| Template has `th:action` but no hidden input appears | Page is served as a static file without going through Thymeleaf, or security/view integration is misconfigured | Confirm GET goes through the controller and template engine; inspect the actual HTML response. |
| HTML has two `_csrf` fields | Manually added inside a form where the framework already inserts one automatically | Choose **one** token insertion mechanism, re-render, and verify. |
| Old form returns 403 after login/logout | Token was refreshed or the session changed | Reload the form to obtain the token matching the current authentication/session state. |
| POST still returns 403 even though the token looks right | Session cookie mismatch, expired token, or request rejected by another rule | Send the cookie and token from the same GET request; check security logs in the development environment. |
| Plain HTML form returns 403 while `form:form` works | Plain form does not integrate with `RequestDataValueProcessor` | Add an input using `_csrf` or `<sec:csrfInput />` for JSP. |
| WebFlux displays a Mono string or no token | `Mono<CsrfToken>` was not resolved before rendering | Use proper Thymeleaf integration, or expose the token to the model following the Reactive lifecycle. |
| Form has a token, but `fetch`/AJAX calls still fail | JavaScript requests do not automatically send HTML hidden inputs | Send the token via a form parameter or the appropriate CSRF header for JavaScript requests. |

Implementation notes:

- **Do not disable CSRF to fix form errors** using `csrf.disable()` while the application still uses session cookies and has state-changing requests. `permitAll()`, CORS, and `SameSite` also do not replace token verification.
- **Do not place the token in the query string**, form action URL, or logs. URLs easily appear in browser history, access logs, and other leakage vectors.
- **Do not cache HTML containing tokens in a way shared across multiple sessions**; dynamic pages must return the token belonging to the exact user context.
- **Every form performing a state-changing action must be covered**: submissions, login, logout, delete, update, etc. In Spring Security, logout is protected via POST by default.
- If using `multipart/form-data` uploads, consider the ordering of multipart processing and CSRF because reading a multipart body may create temporary files before CSRF validation; this is a separate point to verify during implementation.
- For `PUT`, `PATCH`, or `DELETE` simulated from a form via `_method`, you must still protect the state-changing request and verify how the application translates the HTTP method.

## 9. Hands-On Exercise and Completion Criteria

**Scenario:** Build the `/feedback` form as in Section 4 and ensure only POST requests carrying a valid CSRF token are accepted.

1. Run the application, GET the page, and verify the token is present in the returned HTML; explain which component inserted it.
2. Submit from the browser and inspect the payload; record the token parameter name, method, status, and redirect target.
3. Resend the same request without the token; explain why a missing token leads to 403 even though `/feedback` is `permitAll()`.
4. Replace the token with an arbitrary value and observe 403; distinguish a CSRF error from an authorization error.
5. Switch the form to manual HTML/JSP; apply exactly one token insertion method and re-test all three cases: valid, missing, and invalid.
6. If working with a WebFlux application, explain why you should not obtain `Mono<CsrfToken>` by casting it to `CsrfToken`; use integrated Thymeleaf or a proper token-exposure flow.

**Completion criteria** are met when the learner accurately identifies the hidden input in the rendered HTML, demonstrates that requests with and without the token produce the expected outcomes, and explains Spring Security's role rather than merely adding an arbitrary `_csrf` field manually.

## References

- [Spring Security — CSRF for Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): repository, handler, automatic token insertion, and BREACH protection mechanisms.
- [Spring Security — JSP Tag Libraries](https://docs.spring.io/spring-security/reference/servlet/integrations/jsp-taglibs.html): `csrfInput` and integration with `form:form`.
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()`, `useInvalidToken()`.
- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `Mono<CsrfToken>`, and Reactive Thymeleaf.
- [Spring Security — WebTestClient CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `SecurityMockServerConfigurers.csrf()`.
