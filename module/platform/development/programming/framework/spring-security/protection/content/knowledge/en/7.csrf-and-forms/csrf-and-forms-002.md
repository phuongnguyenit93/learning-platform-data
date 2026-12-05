# Integrating with the Right Form Tags and Template Engine

In the `SPRING_SECURITY_HTTP_PROTECTION` module, CSRF is one of the HTTP and browser protection layers alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. For applications with server-rendered HTML forms, simply enabling `csrf()` in Spring Security is not enough for forms to work: **the view must include the appropriate token in the submitted data**. How this is done depends on whether you use Thymeleaf, Spring MVC form tags, plain JSP, FreeMarker, Mustache, or a custom template engine.

This lesson focuses on **the integration mechanism between Spring Security and form rendering tools**, how to choose the appropriate approach, and how to verify it. Examples prioritize Spring MVC/Servlet applications; the final section highlights the differences when moving to WebFlux/Reactive.

## 1. Objectives

After this lesson, learners can:

- Choose the right integration mechanism for each type of form: `th:action`, `<form:form>`, `<sec:csrfInput />`, or inserting the token via model data.
- Distinguish **form data binding** from **adding a CSRF token**, and understand why some tools support both.
- Explain the role of `CsrfRequestDataValueProcessor` along the path from the security filter to the template.
- Implement forms with model data and CSRF without duplicating hidden fields or accidentally disabling protection.
- Inspect rendered HTML, test POST requests, diagnose HTTP 403 errors, and write meaningful tests.
- Identify what changes in Reactive/WebFlux, where the token is initially provided asynchronously.

## 2. Where Does Integration Actually Happen?

The browser sends session cookies according to cookie rules, yet a malicious page can create a POST form targeting the application. With CSRF protection, a state-changing request must send **a valid token value** in addition to the session cookie. The token in a hidden input is not a secret from the user: the user can inspect it in the HTML of the legitimate page; a malicious page on another origin normally cannot read that page's content due to the same-origin policy.

In Spring MVC/Servlet, the chain of components is:

```text
GET /profile/edit
       |
       v
Spring Security filter chain
  CsrfFilter
  CsrfTokenRepository       : generates / loads expected token
  CsrfTokenRequestHandler   : exposes token to request / view
       |
       v
Controller -> model -> view
       |
       +-- Thymeleaf th:action ---------+
       |                                |
       +-- JSP <form:form> -------------+--> RequestDataValueProcessor
       |                                |    -> CSRF hidden input
       +-- Raw JSP / other engines -----+--> manual insertion via request/model
       |
       v
HTML returned to browser:
<form method="post" ...>
    ...
    <input type="hidden" name="_csrf" value="...">
</form>
       |
       v
POST /profile/edit: cookie + form data + _csrf
       |
       v
CsrfFilter validates before controller executes
```

### 2.1. Components to Distinguish

| Component | Responsibility | Common Misconception |
| --- | --- | --- |
| `CsrfFilter` | Decides which requests require CSRF protection and validates the token when a request arrives. | The controller may never run because the filter already returned 403. |
| `CsrfTokenRepository` | Generates, stores, and loads the expected token; defaults on Servlet to `HttpSessionCsrfTokenRepository`. | The repository does not modify form HTML itself. |
| `CsrfTokenRequestHandler` | Exposes the token to the request and resolves/decodes the submitted token. | The rendered token may differ from the raw token string in the repository. |
| `CsrfRequestDataValueProcessor` | Plugs into Spring MVC's `RequestDataValueProcessor` mechanism to supply hidden fields for supported forms. | Only works when the view/tag actually invokes the corresponding processor mechanism. |
| `<form:form>`, `th:action` | How the view engine builds the form action and can pick up the CSRF hidden field. | `th:field` / `form:input` are primarily for data binding, not CSRF verification. |
| `<sec:csrfInput />` | JSP tag that adds a CSRF field to a standard HTML form. | Should not be repeated inside a form that already inserts the token automatically. |

Spring Security 6 uses **deferred token loading** and applies token masking by default to mitigate BREACH attacks. A single token stored in the session can be represented by different strings when rendered. Therefore, always use **the token provided by the current request** (such as `_csrf.token`), rather than reading the raw string from the repository to assemble into a template.

### 2.2. Data Binding and CSRF Are Separate Responsibilities

Consider a profile with a `displayName` property:

- `th:object="${profileForm}"` and `th:field="*{displayName}"` in Thymeleaf bind the model to the input field.
- `modelAttribute="profileForm"` and `<form:input path="displayName" />` in Spring form tags also handle data binding.
- `th:action` on a POST form and `<form:form>` are common integration points for adding the hidden CSRF field.
- `CsrfFilter`—not the template engine—is what **enforces CSRF validation on the request**.

A form can bind data properly and still return 403 if the token is missing. Conversely, a POST with a valid token still has to pass authentication, authorization, input validation, and business logic.

## 3. Choosing the Right Tool by Application Type

| Rendering Environment | Preferred Approach | When Must You Insert Manually? | What to Verify |
| --- | --- | --- | --- |
| Spring MVC + Thymeleaf (Spring-integrated) | `<form th:action="@{/...}" method="post">`; use `th:object`, `th:field` when binding a model. | Form does not go through Thymeleaf/Spring integration, or uses a custom template. | HTML response has the hidden CSRF input and an action matching the context path. |
| Spring MVC + JSP Spring form tags | `<form:form method="post" modelAttribute="...">`, paired with `<form:input>`. | Only plain `<form>` tags are used without Spring form tags. | Model attribute binds properly and hidden CSRF input appears after rendering. |
| Plain HTML in JSP | `<sec:csrfInput />` if `spring-security-taglibs` is available. | When not using the security JSP taglib, insert the input from `_csrf`. | No duplicate insertion and no incorrect action URL. |
| FreeMarker / Mustache / custom engine | Explicitly pass the token from the request into the view model and render a hidden input. | Usually requires manual integration if the engine does not call `RequestDataValueProcessor`. | Safe escaping; token comes from the request as processed by Spring Security. |
| Spring WebFlux + Reactive engine | Use a Reactive-compatible view integration; verify that engine's auto-CSRF support. | When a template/custom view needs to consume `Mono<CsrfToken>` and render it manually. | Avoid casting `Mono` to a token and avoid `block()` in the reactive pipeline. |

**Selection principle:** Prefer the built-in integration path between the view engine and Spring Security. Only add manual inputs when the output HTML genuinely lacks the token. If multiple template engines coexist in the same system, verify each form type because no single auto-insertion mechanism applies to every engine.

## 4. Spring MVC + Thymeleaf Example

### 4.1. Controller and Form Model

The example below applies to Spring Boot using Spring MVC, Spring Security, and Thymeleaf. Required dependencies: `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-thymeleaf`; for testing, add `spring-security-test` and the test starter appropriate for your Spring Boot version.

Create a JavaBean for Spring MVC data binding:

```java
public class ProfileForm {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

The controller supplies the model on GET and receives the bound model on POST:

```java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
public class ProfileController {

    @GetMapping("/profile/edit")
    String edit(Model model) {
        model.addAttribute("profileForm", new ProfileForm());
        return "profile-edit";
    }

    @PostMapping("/profile/edit")
    String save(@ModelAttribute("profileForm") ProfileForm form,
                RedirectAttributes redirects) {
        // Illustration: a real application must validate, authorize, and persist data.
        redirects.addFlashAttribute("notice", "Information received");
        return "redirect:/profile/edit";
    }
}
```

Minimal Security configuration so GET/POST can be tested without logging in:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/profile/edit").permitAll()
                        .anyRequest().authenticated())
                .csrf(Customizer.withDefaults())
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
```

`permitAll()` only waives the authentication requirement for this illustrative path. **It does not waive CSRF validation.** In a real system, a profile edit page typically requires an authenticated user and checks that the user is authorized to edit that resource.

### 4.2. Thymeleaf Template

Create `src/main/resources/templates/profile-edit.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Edit Profile</title>
</head>
<body>
    <p th:if="${notice}" th:text="${notice}"></p>

    <form th:action="@{/profile/edit}"
          th:object="${profileForm}"
          method="post">
        <label for="displayName">Display name</label>
        <input id="displayName"
               type="text"
               th:field="*{displayName}">
        <button type="submit">Save</button>
    </form>
</body>
</html>
```

Here:

1. `th:action="@{/profile/edit}"` resolves the form action with the context path and passes the POST form through Spring's `RequestDataValueProcessor` integration.
2. `th:object` selects the form object in the model; `th:field` generates `name="displayName"` and binds the value.
3. With Thymeleaf properly integrated with Spring MVC/Spring Security, the hidden CSRF input is added **at render time**, even though it is not written in the template source.
4. `th:text` outputs the notice with HTML escaping, preventing dynamic content from turning into user-controlled HTML.

The HTML sent to the browser will look similar to:

```html
<form action="/profile/edit" method="post">
    <label for="displayName">Display name</label>
    <input id="displayName" type="text" name="displayName" value="">
    <button type="submit">Save</button>
    <input type="hidden" name="_csrf" value="value-rendered-by-spring-security">
</form>
```

Do not assume the exact position of the input in HTML or the token value. Inspect the **actual HTML response** in the Network tab; the template source stored on disk does not reflect inputs added at render time.

### 4.3. Common Thymeleaf Mistake

```html
<!-- Missing th:action: do not expect automatic token insertion by default -->
<form action="/profile/edit" method="post">
    <input name="displayName">
    <button type="submit">Save</button>
</form>
```

This may be valid HTML, yet it **does not trigger Thymeleaf's automatic hidden-input integration**. Use `th:action` as in the standard example, or explicitly render the token if the system uses plain HTML forms:

```html
<!-- Manual approach only when you know the form does not receive an auto-inserted CSRF token -->
<form action="/profile/edit" method="post">
    <input name="displayName">
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Save</button>
</form>
```

In the manual approach, ensure the action includes the context path matching the deployment and that `_csrf` is present in the request. **Do not include both approaches** and end up with two hidden inputs sharing the same name, as parameter order or how duplicate parameters are read can produce unpredictable results.

## 5. Spring MVC Form Tags in JSP

### 5.1. Form Binding and CSRF Working Together

For JSP, Spring MVC provides a tag library with URI `http://www.springframework.org/tags/form`. When a form is rendered with `<form:form>`, Spring form tags use `RequestDataValueProcessor` and work seamlessly with Spring Security to add the CSRF hidden input.

JSP example (reusing the `profileForm` model supplied by the controller):

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<c:url var="saveUrl" value="/profile/edit" />

<form:form action="${saveUrl}"
           method="post"
           modelAttribute="profileForm">
    <label for="displayName">Display name</label>
    <form:input path="displayName" id="displayName" />
    <button type="submit">Save</button>
</form:form>
```

Specifically:

- `modelAttribute="profileForm"` must match the model created by the controller; otherwise, the view may fail binding before CSRF is even checked.
- `<form:input path="displayName" />` binds the JavaBean field and handles form values.
- `<form:form method="post">` routes the form through Spring MVC and Spring Security integration; the hidden input is added automatically to the HTML.
- `<c:url>` builds a URL that respects the context path, avoiding hardcoded absolute paths when the app does not run at `/`.

**Do not place `<sec:csrfInput />` inside `<form:form>` when automatic integration is active.** If you see two inputs named `_csrf` in the HTML, remove one insertion mechanism.

Environment note: JSP typically requires view resolver configuration, a JSP engine, and a packaging format compatible with Spring Boot/the servlet container. The JSTL taglib URI `jakarta.tags.core` applies to modern Jakarta environments; older Java EE projects may use `http://java.sun.com/jsp/jstl/core`. Taglib or container mismatches are rendering issues, not CSRF bugs.

### 5.2. Plain JSP and Spring Security Taglib

If not using `<form:form>`, you can insert the token with the Spring Security JSP tag:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="sec" uri="http://www.springframework.org/security/tags" %>
<c:url var="saveUrl" value="/profile/edit" />

<form action="${saveUrl}" method="post">
    <label for="displayName">Display name</label>
    <input id="displayName" name="displayName">
    <sec:csrfInput />
    <button type="submit">Save</button>
</form>
```

`<sec:csrfInput />` belongs to the Spring Security JSP tag library (`spring-security-taglibs` artifact). It outputs a CSRF hidden input when CSRF is enabled. With plain JSP and without this taglib, read from the request attribute:

```jsp
<form action="${saveUrl}" method="post">
    <input name="displayName">
    <input type="hidden"
           name="${_csrf.parameterName}"
           value="${_csrf.token}">
    <button type="submit">Save</button>
</form>
```

The parameter name and token value must be output from the corresponding request, not hardcoded as `_csrf` or a fixed token string in source code. When using automatic form tags or `sec:csrfInput`, do not write this hidden input manually.

## 6. Template Engines Without Automatic Integration

FreeMarker, Mustache, or custom view renderers may not invoke `RequestDataValueProcessor` when rendering HTML forms. In such cases, the application must **put the CSRF token exposed by Spring Security into the view model** and render a hidden input.

### 6.1. Controller Exposes the Token to the Model (Servlet)

Example adding an endpoint using FreeMarker/Mustache:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class ManualProfilePageController {

    @GetMapping("/profile/manual")
    String manualForm(HttpServletRequest request, Model model) {
        CsrfToken token = (CsrfToken) request.getAttribute(
                CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException("No CSRF token present in request");
        }

        model.addAttribute("csrfParameterName", token.getParameterName());
        model.addAttribute("csrfTokenValue", token.getToken());
        return "profile-manual";
    }
}
```

Here, the token is read from **the request attribute managed by Spring Security**, preserving the form provided by the handler for the view. Do not call `CsrfTokenRepository.loadToken(...)` directly and render the raw token when the application uses a masking handler (such as Servlet Security 6's default XOR mechanism).

### 6.2. FreeMarker Example

For `profile-manual.ftlh`, configure HTML output format and auto-escaping so values inside attributes are properly escaped:

```ftl
<#ftl output_format="HTML" auto_esc=true>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Edit Profile</title>
</head>
<body>
    <form method="post" action="/profile/edit">
        <label for="displayName">Display name</label>
        <input id="displayName" name="displayName">
        <input type="hidden"
               name="${csrfParameterName}"
               value="${csrfTokenValue}">
        <button type="submit">Save</button>
    </form>
</body>
</html>
```

The action path should be built according to the actual context path if the application does not run at root; you can pass a properly computed `formAction` into the model. Never concatenate URLs with untrusted user data.

### 6.3. Mustache Example

If the model already contains `csrfParameterName` and `csrfTokenValue`, a Mustache form can use:

```html
<form method="post" action="/profile/edit">
    <input name="displayName">
    <input type="hidden"
           name="{{csrfParameterName}}"
           value="{{csrfTokenValue}}">
    <button type="submit">Save</button>
</form>
```

Standard Mustache variables like `{{name}}` are HTML-escaped; avoid unescaped output syntax like `{{{name}}}` for any data that could hold untrusted content. Do not assume every Mustache setup adds CSRF automatically. Inspect the **rendered HTML** and test an actual request.

**General requirement:** The security filter chain must apply to both the GET that renders the form and the POST that processes it; if GET goes through a different pipeline, the token may not be exposed. For custom view engines, the core responsibilities are reading the token meant for the request, creating the hidden input, and ensuring proper output encoding.

## 7. WebFlux/Reactive: Same Goal, Different Way to Obtain the Token

In WebFlux, Spring Security uses `CsrfWebFilter`. The default repository is backed by `WebSession`; the exchange attribute under key `CsrfToken.class.getName()` is a **`Mono<CsrfToken>`**, not a `CsrfToken` directly.

This difference determines how view engines integrate:

| Question | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Obtaining the token at the start of rendering | `HttpServletRequest` attribute `_csrf` / `CsrfToken.class.getName()` | `ServerWebExchange` attribute `CsrfToken.class.getName()` holding `Mono<CsrfToken>` |
| Preparing model data for a custom template | Read token synchronously and place it in `Model` | Consume the publisher asynchronously before placing values in the model |
| Enforcing filter | `CsrfFilter` | `CsrfWebFilter` |
| Automatic form integration | `RequestDataValueProcessor` on Spring MVC | View engine/Reactive-specific integration; verify support and final HTML |

With properly configured WebFlux + Thymeleaf, forms with `th:action` can automatically receive the hidden CSRF input through Reactive integration. When rendering with a custom template, the controller can obtain the token asynchronously for the model as follows:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
public class ReactiveManualProfileController {

    @GetMapping("/profile/manual")
    Mono<String> manual(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> csrfMono =
                exchange.getAttribute(CsrfToken.class.getName());

        if (csrfMono == null) {
            return Mono.error(new IllegalStateException(
                    "Spring Security has not provided a CSRF token"));
        }

        return csrfMono.map(token -> {
            model.addAttribute("csrfParameterName", token.getParameterName());
            model.addAttribute("csrfTokenValue", token.getToken());
            return "profile-manual";
        });
    }
}
```

This example is for a **renderer requiring a manual model** and assumes it renders `profile-manual` once the publisher completes. If Reactive Thymeleaf already inserts the token automatically, do not add a second hidden input. Avoid calling `block()` on the event loop or casting `Mono<CsrfToken>` to `CsrfToken`; both violate the Reactive execution model.

## 8. Common Pitfalls When Combining Forms and HTTP Protection

### 8.1. Multiple Forms on the Same Page

An admin page might have forms for renaming, locking an account, and deleting an account. **Every POST form** must be rendered and submitted with a valid token. When using Thymeleaf, put `th:action` on each form; with JSP form tags, use `<form:form>` for each form. For plain HTML forms, insert a hidden token input inside each protected form. Never place an input outside the forms expecting every form to submit it.

### 8.2. Changing HTTP Methods via a Hidden Field

HTML forms only support GET and POST methods. If an application uses `HiddenHttpMethodFilter` with a `_method` field to handle PUT/PATCH/DELETE, that does not remove the CSRF requirement. Check filter ordering and the actual method-override mechanism; the token must be sent on the request protected by Spring Security.

### 8.3. Handling URLs, Sessions, and Caching

- Use `th:action="@{/...}"` or `<c:url>` to compute context-aware paths; for custom templates, pass a properly generated URL from the server.
- Never put the CSRF token in the query string, fragment, or form action; the token must reside in the body/field expected by the CSRF handler.
- Do not serve cached HTML **shared across multiple sessions** if it contains a user-session-dependent token.
- After login/logout or when the session changes, the old token may be rotated or cleared: the user must reload the form if submitting with an old token returns 403.
- CSRF tokens do not replace cookie flags, CSP, HSTS, output encoding, input validation, or access control. These defense layers work together.
- `SameSite`, CORS, or `permitAll()` do not mean CSRF checking is disabled; never use `csrf.disable()` to mask a form integration bug.

### 8.4. Distinguishing CSRF 403 from Other Errors

A POST returning 403 may be caused by a missing/invalid token or by authorization rules. Inspect together: browser Network payload, session cookie, matcher configuration, Spring Security logs in development, and the actual request. With a bad CSRF token, the filter normally rejects the request **before** the controller runs; with a valid token, access can still be blocked by other rules.

## 9. Testing Integration and CSRF Behavior

Two **layers of verification** are required:

1. **View check:** The rendered HTML contains the CSRF field for every protected POST form, has the right action, and does not have duplicate inputs with the same name.
2. **Request check:** A valid POST passes CSRF validation, while a missing or invalid token returns 403 (under default configuration) without authorization or controller issues interfering.

### 9.1. Manual Browser Testing

Open `GET /profile/edit`, inspect the Response HTML or View Source. Then open Network and submit. The POST request typically looks like:

```text
POST /profile/edit
Cookie: JSESSIONID=...  (if using a session)
Content-Type: application/x-www-form-urlencoded

displayName=An&_csrf=rendered-token
```

This illustrates the payload structure. The actual token and cookie must be generated in the active test session; do not copy sample tokens. Use **Copy as cURL**, then omit `_csrf` or replace it with an invalid string while keeping the same cookie and headers, to observe the 403 response. If a view fails to insert the input, fix the template integration instead of disabling CSRF.

### 9.2. MockMvc: Testing Both Rendering and the Filter

Add `spring-security-test` to use `csrf()`. Using the controller and `SecurityFilterChain` from Section 4:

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
class ProfileFormSecurityTests {

    @Autowired
    MockMvc mvc;

    @Test
    void thymeleafRendersCsrfInput() throws Exception {
        mvc.perform(get("/profile/edit"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));
    }

    @Test
    void postWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/profile/edit")
                        .param("displayName", "An"))
                .andExpect(status().isForbidden());
    }

    @Test
    void postWithInvalidCsrfIsRejected() throws Exception {
        mvc.perform(post("/profile/edit")
                        .with(csrf().useInvalidToken())
                        .param("displayName", "An"))
                .andExpect(status().isForbidden());
    }

    @Test
    void postWithValidCsrfPassesFilter() throws Exception {
        mvc.perform(post("/profile/edit")
                        .with(csrf())
                        .param("displayName", "An"))
                .andExpect(status().is3xxRedirection());
    }
}
```

`csrf()` in MockMvc creates a request with a valid token for testing. **It does not prove the view automatically inserts the token**, so the HTML inspection test is separate and mandatory when template integration is the goal. If using a custom CSRF parameter name, update the assertion to match the actual name.

For WebFlux, you can use `WebTestClient` and `SecurityMockServerConfigurers.csrf()` to send requests with a valid CSRF token, combined with GET/POST tests without tokens. The exact success status depends on your controller and authorization setup, so tailor assertions to your project's Reactive endpoints.

## 10. Integration Troubleshooting Table

| Observation | Possible Cause | Resolution |
| --- | --- | --- |
| Template has a POST form, but HTML output lacks a token | Plain HTML form; Thymeleaf missing `th:action`; renderer does not call `RequestDataValueProcessor` | Verify which engine actually renders it, use standard integration, or pass the token from the request to the model. |
| Spring JSP form tag fails before outputting HTML | `modelAttribute` missing from model, invalid `path`, or taglib/JSP container mismatch | Align controller and model; fix JSP configuration before testing CSRF. |
| JSP outputs two `_csrf` hidden inputs | Both `<form:form>` and `<sec:csrfInput />` are used, or an extra manual input was added | Remove one insertion mechanism and re-check the final HTML. |
| Mustache/FreeMarker prints literal variable names or empty token | Controller did not add token to model, or template syntax/escaping is wrong | Read the Security-exposed request attribute, populate model variables, and re-render. |
| Token is present, but POST still returns 403 | Cookie from a different session, token for wrong request, stale token, or customized handler | Take the cookie and token from the same GET request; inspect Security filter and request payload. |
| Thymeleaf form works in MVC but fails after switching to WebFlux | App is using Servlet integration or reading the wrong token type | Use Reactive view integration and handle `Mono<CsrfToken>` properly. |
| Valid token, yet response is still 403 | Authorization denied the request after the CSRF step | Check security matchers, user principal, and permissions. |
| Token appears in URL or gets logged | Template manually appends it to action/query string | Move the token to a hidden field or appropriate header; avoid logging token values. |

## 11. Comprehensive Practice Exercise

**Requirement:** Build two versions of `/profile/edit` sharing the same controller: one with Thymeleaf and one with JSP or a custom template engine. Both must satisfy the same CSRF policy.

1. **Thymeleaf:** Create `profileForm`, use `th:object` and `th:field`, and give the POST form `th:action`. Record the hidden input rendered by the view without adding it manually.
2. **JSP or another engine:** Choose `<form:form>`, `<sec:csrfInput />`, or model-based insertion depending on the tool. Explain why you chose that option.
3. **Verification:** For each version, submit with a valid, missing, and invalid token. Observe the status code, payload, and whether the controller executes.
4. **Debugging:** Intentionally create a form with only `action="/profile/edit"` and no integration; diagnose why the token is missing and fix it properly in the template.
5. **Session diagnostics:** Refresh the session or log out/log in (if configured), then try submitting the old form again; identify when a fresh token is required.
6. **Reactive extension:** For WebFlux, describe the difference between synchronously reading the token from a request attribute and consuming `Mono<CsrfToken>`.

**Completion criteria:** The learner accurately locates where the token is inserted, chooses the mechanism suited to the view engine, proves POST behavior through tests, and makes forms work without disabling CSRF.

## References

- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): `CsrfFilter`, token repository, token request handler, and form/template integration.
- [Spring Security Reference — JSP Tag Libraries](https://docs.spring.io/spring-security/reference/servlet/integrations/jsp-taglibs.html): `csrfInput` and Spring Security tags.
- [Spring Security Reference — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()`, `useInvalidToken()`.
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `Mono<CsrfToken>`, and view integration.
- [Thymeleaf + Spring Tutorial](https://www.thymeleaf.org/doc/tutorials/3.1/thymeleafspring.html): `th:action`, `th:object`, `th:field`, and Spring MVC binding.
