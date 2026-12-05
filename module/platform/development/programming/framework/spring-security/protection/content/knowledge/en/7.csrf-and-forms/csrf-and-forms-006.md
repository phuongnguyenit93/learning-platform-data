# Displaying Errors and Obtaining a New Token When Needed

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects HTTP and browser traffic using CSRF, CORS, security headers/CSP/HSTS, HTTP firewall, and session management. When a user submits a form with a missing or invalid CSRF token, the filter may block the request before it reaches the controller. The application must **display a clear enough message for the user to proceed** while **issuing a fresh token aligned with the current session and authentication state** when needed.

This lesson belongs to the **CSRF and Forms** chapter and focuses on two tasks: communicating errors safely and designing flows to obtain a new token for server-rendered forms or JavaScript requests. The main examples use **Spring MVC/Servlet**, followed by a comparison with **Spring WebFlux/Reactive**. Code follows Spring Boot 3.x, Spring Security 6.x, and Java 17+ conventions.

## 1. Learning Outcomes

After this lesson, readers can:

- Distinguish **missing token**, **invalid token**, **expired session**, **unauthenticated**, and **insufficient permissions** when receiving 403/401/redirect responses.
- Craft appropriate error messages for HTML and JSON APIs without leaking expected CSRF tokens, cookies, or sensitive data.
- Explain how `CsrfFilter`, `CsrfTokenRepository`, and `CsrfTokenRequestHandler` behave when a form is rejected.
- Know when to **re-render the form via GET** and when to **GET a token endpoint** for AJAX.
- Preserve typed input without automatically replaying write commands that risk duplicate side effects.
- Test missing/invalid tokens, stale tokens across a new session, valid GET token endpoints, and WebFlux flows.

## 2. Understanding Error Responses Correctly

Spring Security normally requires CSRF for state-changing HTTP methods such as `POST`, `PUT`, `PATCH`, and `DELETE`. Browsers send session cookies automatically, while forms or JavaScript must also carry the server-issued token. If the token is missing or mismatches, the request is rejected with **403 Forbidden** by default.

However, not every 403 means "the token expired":

| Scenario | Symptom | Source of Error | What the User Should Do |
| --- | --- | --- | --- |
| Form forgot to insert token | POST lacks `_csrf` field / corresponding header; 403 | Template/CSRF integration | Reopen the form after fixing the view. |
| Token tampered with or wrong session | POST carries a token, yet 403 | CSRF filter, repository/handler | Ensure cookie belongs to the same session and obtain the right token. |
| Session lost due to timeout/logout | Old tab still holds token, but old session is gone | CSRF, authentication, or session strategy | Log in if needed, re-GET the form, and restore draft. |
| Unauthenticated | Redirects to login or API 401; POST may also be blocked by CSRF first | Authentication/CSRF | Authenticate, then obtain a token for the new context. |
| Authenticated but lacks role | 403 even though CSRF is valid | Authorization | Check permissions; do not keep refreshing tokens in a loop. |
| Draft version changed | e.g., 409 Conflict | Business layer | Load the latest version and resolve the conflict. |
| Write command submitted multiple times | Can produce multiple results | Business/idempotency layer | Check existing outcome and use a deduplication key. |

In Servlet, `MissingCsrfTokenException` and `InvalidCsrfTokenException` are CSRF-related exception types to watch for; the application can customize how they are returned. Yet **status codes alone** are not enough to distinguish every root cause accurately.

### 2.1. Path of a Rejected Request

```mermaid
flowchart TD
  A["POST with cookie + form data + CSRF"] --> B{"Is CSRF required?"}
  B -- "Yes" --> C{"Is token valid?"}
  C -- "No" --> D["CsrfFilter / CsrfWebFilter rejects"]
  D --> E["HTTP 403 or configured error handling"]
  C -- "Yes" --> F{"Authenticated and authorized?"}
  B -- "No" --> F
  F -- "No" --> G["Login redirect / 401 / 403"]
  F -- "Yes" --> H{"Business data valid?"}
  H -- "No" --> I["e.g., 400 or 409"]
  H -- "Yes" --> J["Execute operation and respond"]
```

This is a **logical diagnostic diagram**; exact ordering depends on the filter chain. `CsrfFilter` can reject before the controller runs, so an MVC `@ControllerAdvice` will not catch all CSRF failures.

### 2.2. "New Token" Has Two Meanings

Spring Security 6 uses deferred tokens and `XorCsrfTokenRequestAttributeHandler` on Servlet by default, masking the token representation in HTML to mitigate BREACH attacks. When reloading a page via GET, the hidden input value may **differ from the previous string while the expected token in the session remains unchanged**.

Conversely, when a user logs in, logs out, or the session is invalidated, the token in the repository may be cleared or regenerated. As a result, older forms may no longer be valid.

**Do not compare `_csrf.token` strings across two GET requests to conclude a session expired.** Test by sending a POST with the token rendered by the server in the current context alongside the matching cookies/credentials.

## 3. Safe Recovery Principles

After a POST is rejected, the recommended flow is:

1. Preserve **entered input state** if the UI still holds it and display a clear error message.
2. Distinguish CSRF errors from authentication/authorization errors using responses with stable error codes and proper server logs.
3. If login is required, let the user **log in again**. An anonymous session token does not restore an authenticated user's permissions.
4. **GET a fresh form page** or call the token endpoint belonging to the current session.
5. Restore any permitted draft, checking version and ownership where applicable.
6. Let the user **review and actively resubmit**. For irreversible operations, verify prior outcome/idempotency before retrying.

Never disable CSRF to "fix" a 403 form. Never switch write commands to GET to avoid hidden inputs. Never automatically replay high-impact requests such as payments, deletions, or order creation simply because a new token was fetched.

### 3.1. User-Facing Error Message Content

A suitable template:

> **Unable to save the form.** Your session or security state may have changed. Please log in again if needed, reopen the form to refresh your security details, and review your data before submitting again.

This message does not claim "session expired" solely from seeing a POST 403; nor does it expose tokens, user IDs, cookies, or internal validation details. For important forms, add a "Reopen Form" button and draft-recovery guidance.

An HTML error page should preserve status 403 for rejected requests, provide a safe GET link back to the form or login page, and avoid putting POST body values into URLs. In `fetch`/API flows, return JSON with a stable error code so the frontend can distinguish CSRF from authorization.

Example JSON response the application might return:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Request could not be accepted",
  "status": 403,
  "code": "CSRF_REJECTED"
}
```

Return only the error code and a safe message; **never return the expected token in the error response** or write it to logs.

## 4. Spring MVC/Servlet Example Configuration

The sample app uses `spring-boot-starter-web`, `spring-boot-starter-security`, and `spring-boot-starter-thymeleaf`. Add `spring-boot-starter-test` and `spring-security-test` for testing.

Illustrative security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/login").permitAll()
                        .requestMatchers("/profile/**", "/api/**").authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

`GET /login` lets unauthenticated users view the form, while POST login still requires a CSRF token under normal configuration. `/profile/**` and `/api/**` require authentication; if not logged in, calling the GET token endpoint may redirect to login.

Real authorization also requires role and resource rules; this example focuses on CSRF. Never add `csrf.disable()` or `ignoringRequestMatchers("/profile/**")` to hide form bugs.

### 4.1. Thymeleaf Form Auto-Generating Hidden Input

Controller:

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
public class ProfileFormController {

    @GetMapping("/profile/edit")
    String edit() {
        return "profile-edit";
    }

    @PostMapping("/profile/update")
    String save(@RequestParam String displayName,
                RedirectAttributes redirects) {
        // Example: real service must validate input, verify ownership, and persist data.
        redirects.addFlashAttribute("notice", "Data received");
        return "redirect:/profile/edit";
    }
}
```

Template `src/main/resources/templates/profile-edit.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="utf-8">
    <title>Edit Profile</title>
</head>
<body>
    <h1>Edit Profile</h1>
    <p th:if="${notice}" th:text="${notice}"></p>
    <form th:action="@{/profile/update}" method="post">
        <label for="displayName">Display name</label>
        <input id="displayName" name="displayName" required>
        <button type="submit">Save</button>
    </form>
</body>
</html>
```

With Thymeleaf properly integrated with Spring MVC/Spring Security, `th:action` works with `CsrfRequestDataValueProcessor` to insert the CSRF token into the returned HTML:

```html
<form action="/profile/update" method="post">
    <input id="displayName" name="displayName" required>
    <button type="submit">Save</button>
    <input type="hidden" name="_csrf" value="server-rendered-token">
</form>
```

The token value is illustrative only. When a user reopens `GET /profile/edit` after re-authenticating, the view renders with a token for the current context. There is no need to write JavaScript calling a token endpoint just to refresh a normal server-rendered form.

For JSP, forms using `<form:form>` can automatically add the token via Spring MVC integration. For plain HTML forms in JSP, use `<sec:csrfInput />` or an input from the `_csrf` request attribute. Choose **only one insertion approach** to avoid duplicate fields with the same name.

## 5. Customizing CsrfFilter Error Responses

Spring Security Servlet has a dedicated `AccessDeniedHandler` invoked by `CsrfFilter` when rejecting CSRF requests. Distinguish it from the handler in `ExceptionTranslationFilter`; configuring only `exceptionHandling().accessDeniedHandler(...)` does not guarantee replacing every response produced by `CsrfFilter`.

An illustrative handler returning JSON for `/api/**` and HTTP 403 for HTML forms:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;

public class CsrfFailureHandler implements AccessDeniedHandler {

    @Override
    public void handle(HttpServletRequest request,
                       HttpServletResponse response,
                       AccessDeniedException exception) throws IOException {
        response.setHeader("Cache-Control", "no-store");

        if (request.getRequestURI().startsWith(
                request.getContextPath() + "/api/")) {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setContentType("application/problem+json");
            response.setCharacterEncoding("UTF-8");
            response.getWriter().write(
                    "{\"type\":\"about:blank\","
                    + "\"title\":\"Request could not be accepted\","
                    + "\"status\":403,\"code\":\"CSRF_REJECTED\"}");
            return;
        }

        response.sendError(HttpServletResponse.SC_FORBIDDEN,
                "The form is no longer valid; please reopen the page.");
    }
}
```

In Spring Security 6, you can register an `ObjectPostProcessor` for `CsrfFilter` to attach this handler; the snippet below replaces the `csrf(...)` section in the `SecurityFilterChain` from Section 4:

```java
import org.springframework.security.config.annotation.ObjectPostProcessor;
import org.springframework.security.web.csrf.CsrfFilter;

// Inside HttpSecurity configuration chain:
.csrf(csrf -> csrf.addObjectPostProcessor(
        new ObjectPostProcessor<CsrfFilter>() {
            @Override
            public <O extends CsrfFilter> O postProcess(O filter) {
                filter.setAccessDeniedHandler(new CsrfFailureHandler());
                return filter;
            }
        }))
```

This is a **replacement configuration snippet**—do not add a second `SecurityFilterChain`. If custom JSON is unnecessary, you can rely on Spring Security's default response and customize the application's 403 error page.

**Never write the POST body onto the error page**, never log tokens/cookies/passwords, and never invoke write controllers when the request failed CSRF validation. This handler only formats the error response; it does not issue tokens or fix authentication.

## 6. When Should You Obtain a New Token?

| Event | How to Handle |
| --- | --- |
| Normal GET of a new form page | Use the server-rendered hidden token; no separate token GET is needed. |
| User refreshes the GET page | Re-render the token from the current request; the masked string may change. |
| Successful login | GET the post-login page/token belonging to the new authentication context. |
| Log out and open login page | GET the new login page and use the token rendered there. |
| Session expires | Log in again if the route requires authentication, then GET a fresh form/token. |
| POST rejected by CSRF | Keep data, verify session, GET a new token/form, and let the user actively retry. |
| POST gets authorization 403 | Check permissions; refreshing the token does not grant roles. |
| Draft version changed (409) | Fetch the latest draft and resolve conflicts; a new token does not fix stale versions. |
| Order creation sent, response lost | Check transaction/idempotency before resending. |

On Servlet, `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` can clear tokens after login/logout, rendering previously printed forms unusable. With the default `HttpSessionCsrfTokenRepository`, session timeout can also lose the expected token. **A GET token endpoint does not restore lost login authentication.**

There is no Spring Security rule requiring a GET for a new token before **every POST**. Doing so every time creates redundant requests and affects idle timeouts. Fetch tokens when rendering pages, when authentication/session changes, or when a recovery flow truly requires it.

## 7. GET Endpoint Issuing a CSRF Token for API/AJAX

With JavaScript applications, sometimes you do not want to reload the entire form just to receive a token. You can provide a **GET /api/csrf** endpoint on the same origin that requires authentication.

### 7.1. Servlet: Reading from Request Attribute

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfTokenEndpoint {

    public record CsrfResponse(
            String parameterName,
            String headerName,
            String token) {}

    @GetMapping("/api/csrf")
    public ResponseEntity<CsrfResponse> current(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
                CsrfToken.class.getName());

        if (csrf == null) {
            throw new IllegalStateException(
                    "Request does not have a CSRF attribute");
        }

        CsrfResponse body = new CsrfResponse(
                csrf.getParameterName(),
                csrf.getHeaderName(),
                csrf.getToken());

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(body);
    }
}
```

`getToken()` triggers resolution of the current token when Spring Security uses deferred loading. With token masking, return **the value exposed by the request handler** rather than calling the repository for the raw token to send to the frontend.

A JSON response might look like this:

```json
{
  "parameterName": "_csrf",
  "headerName": "X-CSRF-TOKEN",
  "token": "server-issued-value"
}
```

Do not hardcode parameter/header names in the frontend if the app can customize the repository. Set `Cache-Control: no-store` so tokens are not shared via caches; configure CORS strictly so unintended origins cannot read responses with credentials.

If the user is unauthenticated, the GET endpoint may redirect to the login page. JavaScript must check **redirects, status, and Content-Type**, rather than treating a 200 HTML login page as JSON token data.

### 7.2. Illustrative POST API

To distinguish the HTML form POST in Section 4 from JSON requests, create a separate API endpoint:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileApiController {

    public record ProfileUpdate(String displayName) {}

    @PostMapping("/api/profile/update")
    ResponseEntity<Void> update(@RequestBody ProfileUpdate payload) {
        // Must add validation, ownership checks, and real persistence.
        return ResponseEntity.noContent().build();
    }
}
```

This is a JSON endpoint for testing `fetch`; in a real system, the HTML form and API can share the same service.

### 7.3. JavaScript Fetching the Token and Sending the Header

```javascript
async function loadCsrf() {
    const response = await fetch("/api/csrf", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        headers: { "Accept": "application/json" }
    });

    const type = response.headers.get("Content-Type") || "";
    if (response.redirected || !response.ok ||
        !type.includes("application/json")) {
        throw new Error("Please log in again or reload the page.");
    }

    const csrf = await response.json();
    if (!csrf.headerName || !csrf.token) {
        throw new Error("Token response is missing required fields.");
    }
    return csrf;
}

async function saveProfile(displayName, csrf) {
    return fetch("/api/profile/update", {
        method: "POST",
        credentials: "same-origin",
        headers: {
            "Content-Type": "application/json",
            "Accept": "application/json",
            [csrf.headerName]: csrf.token
        },
        body: JSON.stringify({ displayName })
    });
}
```

`fetch` uses `same-origin` because this example serves from the same origin. If the client runs on another origin, preflight/CORS, credentials/cookies, and session policy must be analyzed separately; never enable wildcard CORS to fix errors. With Spring Security 6, passing raw cookie tokens may require an SPA-specific handler because request tokens use masking; never switch carelessly to `CookieCsrfTokenRepository.withHttpOnlyFalse()` without understanding the threat model.

## 8. Preserving Data and Letting Users Retry Intentionally

A frontend receiving `CSRF_REJECTED` must avoid losing user input or resending a business operation whose outcome is uncertain.

UI example:

```html
<form id="profileForm">
    <label for="displayName">Display name</label>
    <input id="displayName" name="displayName" required>
    <button type="submit">Save</button>
</form>

<p id="saveMessage" role="status" aria-live="polite"></p>
<button id="reloadCsrf" type="button" hidden>
    Get new security details
</button>
```

JavaScript handling without resetting inputs or auto-POSTing again:

```javascript
const form = document.getElementById("profileForm");
const message = document.getElementById("saveMessage");
const reloadButton = document.getElementById("reloadCsrf");
let currentCsrf = null;

async function initSecurity() {
    try {
        currentCsrf = await loadCsrf();
        message.textContent = "";
    } catch {
        currentCsrf = null;
        reloadButton.hidden = false;
        message.textContent =
            "Please log in or reload the page before saving.";
    }
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const value = document.getElementById("displayName").value;

    if (!currentCsrf) {
        message.textContent =
            "No valid token available. Please get new security details.";
        reloadButton.hidden = false;
        return;
    }

    try {
        const response = await saveProfile(value, currentCsrf);

        if (response.status === 401 || response.status === 403 ||
            response.redirected) {
            currentCsrf = null;
            reloadButton.hidden = false;
            message.textContent =
                "Could not save; your data is preserved. If needed, log in " +
                "again and obtain a new token before retrying.";
            return;
        }

        if (!response.ok) {
            message.textContent =
                "Unable to save. Please check your input.";
            return;
        }

        message.textContent = "Saved successfully.";
        reloadButton.hidden = true;
    } catch {
        message.textContent =
            "Outcome unknown due to connection loss. Please verify before resubmitting.";
    }
});

reloadButton.addEventListener("click", async () => {
    try {
        currentCsrf = await loadCsrf();
        reloadButton.hidden = true;
        message.textContent =
            "Token updated. Review your input and click Save.";
    } catch {
        message.textContent =
            "Unable to obtain token; you may need to log in again.";
    }
});

initSecurity();
```

This snippet uses `fetch` against the JSON API from Section 7. It **does not replace normal server-rendered auto-submitting forms**; when choosing this pattern, the frontend owns response handling and error display. In production, disable the button while a request is in flight to reduce double-submits, clearly separate `CSRF_REJECTED` from authorization 403s, and handle cases where the save succeeded on the server but the response was lost.

**Never automatically replay a sensitive POST** immediately after fetching a new token. For orders, money transfers, or final application submissions, check the outcome by operation ID and enforce idempotency at the service/database layer. A CSRF token does not guarantee a request runs only once.

### 8.1. When Using Traditional HTML Forms

If a form submits directly and the browser navigates to an error page, typed input may disappear. For long forms, you can:

- Save drafts **on the server** keyed by user/draft ID with ownership checks, versioning, and expiration.
- For non-sensitive data when policy allows, store temporary per-tab backups in `sessionStorage` with expiration and clear them after a successful save.
- After re-logging in, GET a fresh form and restore the draft so the server renders a CSRF token for the current session.

Never use `sessionStorage`/`localStorage` to store passwords, CSRF tokens, session cookies, or sensitive information to try to "bypass" 403 errors. Pages restored via Back/bfcache may still show stale HTML and old tokens; visible page content does not prove the session is alive.

## 9. Errors That Only Look Like CSRF

### 9.1. GET Token Returns Login HTML

With `formLogin`, a `GET /api/csrf` endpoint requiring authentication may redirect to `/login`. `fetch` usually follows redirects and ends up receiving status 200 and `text/html`. Code checking only `response.ok` will misinterpret it.

Solution: check `response.redirected`, `Content-Type`, and status; or configure a dedicated authentication entry point for `/api/**` returning **401 JSON**. The user must log in first, then GET the token in the new session.

### 9.2. Got a New Token, Yet POST Still Returns 403

Check in order:

1. Do the cookies and session ID of the token GET and the POST match?
2. Is the POST sending the token in the exact **`headerName`** or **`parameterName`** provided by the server?
3. Are the repository and request handler identical between GET and POST, especially when multiple `SecurityFilterChain` beans exist?
4. Was a raw token sent to the default XOR handler and rejected?
5. Did the form receive two `_csrf` inputs or skip Thymeleaf/Spring form tag integration?
6. Is the browser blocking cookies or CORS preflight/credentials?
7. Is a proxy/WAF stripping the CSRF header?
8. Is the 403 truly CSRF, or from an authorization rule?

In multi-node deployments, check session sharing/sticky sessions and store TTL. Session-backed tokens break when GET and POST hit nodes that cannot access the same session state. Never fix this by loosening CORS, disabling the firewall, or turning off CSRF.

### 9.3. A New Token Does Not Mean an Authenticated Session

A safe GET can generate a CSRF token for an anonymous session. That token satisfies **CSRF checks** but creates no principal and grants no authorization. Once an old session expires, the right sequence is to log in first, then re-render the page/token. Forms carrying old data must still check version, ownership, and business state.

## 10. Testing with MockMvc (Servlet)

The exercise should verify both **rendered HTML** and **filter behavior**. `csrf()` in `spring-security-test` attaches a valid token to the test request; it **does not prove** Thymeleaf/JSP automatically inserts the hidden input, so separate GET checks are necessary.

The tests below target the controller in Section 4 and API in Section 7, using a mock user to focus on CSRF:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfErrorAndRecoveryTests {

    @Autowired
    MockMvc mvc;

    @Test
    void freshFormRendersToken() throws Exception {
        mvc.perform(get("/profile/edit").with(user("learner")))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));
    }

    @Test
    void apiRejectsMissingToken() throws Exception {
        mvc.perform(post("/api/profile/update")
                        .with(user("learner"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"displayName\":\"An\"}"))
                .andExpect(status().isForbidden());
    }

    @Test
    void apiRejectsInvalidToken() throws Exception {
        mvc.perform(post("/api/profile/update")
                        .with(user("learner"))
                        .with(csrf().useInvalidToken())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"displayName\":\"An\"}"))
                .andExpect(status().isForbidden());
    }

    @Test
    void csrfEndpointReturnsCurrentToken() throws Exception {
        mvc.perform(get("/api/csrf").with(user("learner")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.parameterName").isNotEmpty())
                .andExpect(jsonPath("$.headerName").isNotEmpty())
                .andExpect(jsonPath("$.token").isNotEmpty());
    }

    @Test
    void validCsrfAllowsPostToReachController() throws Exception {
        mvc.perform(post("/api/profile/update")
                        .with(user("learner"))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"displayName\":\"An\"}"))
                .andExpect(status().isNoContent());
    }
}
```

If `CsrfFailureHandler` from Section 5 is configured, add `jsonPath("$.code").value("CSRF_REJECTED")` assertions for `POST /api/**`. With the default handler, only expect status 403; do not hardcode assertions for JSON error fields that are not configured.

### 10.1. Simulating a Token from an Old Session

You can add this test method to send a token obtained from an old session's GET inside a new session:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.MvcResult;

@Test
void oldSessionTokenIsRejectedInNewSession() throws Exception {
    MvcResult first = mvc.perform(get("/profile/edit")
                    .with(user("learner")))
            .andExpect(status().isOk())
            .andReturn();

    CsrfToken old = (CsrfToken) first.getRequest()
            .getAttribute(CsrfToken.class.getName());

    mvc.perform(post("/profile/update")
                    .session(new MockHttpSession())
                    .with(user("learner"))
                    .param(old.getParameterName(), old.getToken())
                    .param("displayName", "An"))
            .andExpect(status().isForbidden());
}
```

This tests **session change**, not the servlet container's idle-timeout timer. It assumes the default session repository; if using `CookieCsrfTokenRepository`, adjust expectations and test setup to match your actual policy.

### 10.2. Browser Testing

- Open GET form and verify the hidden input is rendered properly.
- Submit normally with a valid token and check status/redirect.
- Use DevTools to copy the POST, then omit the token and swap in an invalid token while keeping the matching cookie; confirm the request never reaches the controller.
- Log out in another tab or change sessions, then resubmit the POST from the old form; observe 403/redirect.
- Log back in, GET a fresh form/token, and test POST with the current cookie.
- For `fetch`, verify that on 403 the input is not cleared, the refresh-token button works, and resubmission requires explicit user confirmation.
- For high-impact commands, test business-layer idempotency/retries rather than testing CSRF alone.

Never record real tokens or cookies in screenshots or test reports.

## 11. Comparison with Spring WebFlux/Reactive

Spring WebFlux uses `CsrfWebFilter` and `WebSessionServerCsrfTokenRepository`. The token is exposed as a **`Mono<CsrfToken>`** on `ServerWebExchange` under key `CsrfToken.class.getName()`, unlike Servlet where `CsrfToken` is read directly from a request attribute.

| Aspect | Servlet / MVC | Reactive / WebFlux |
| --- | --- | --- |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Default repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| View attribute | `CsrfToken` from request | `Mono<CsrfToken>` from exchange |
| POST testing | `MockMvc` + `csrf()` | `WebTestClient` + `SecurityMockServerConfigurers.csrf()` |
| GET token | Read directly from request, return response | Consume publisher, then return JSON |
| Error customization | Servlet `AccessDeniedHandler` on CSRF filter | Configure corresponding access-denied handling in the reactive filter chain |

Example Reactive GET token endpoint:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfEndpoint {

    public record CsrfResponse(
            String parameterName,
            String headerName,
            String token) {}

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<CsrfResponse>> current(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                    "CSRF publisher has not been exposed"));
        }

        return publisher.map(csrf -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfResponse(
                        csrf.getParameterName(),
                        csrf.getHeaderName(),
                        csrf.getToken())));
    }
}
```

This snippet belongs to a **separate WebFlux application**, which must configure `ServerHttpSecurity` with appropriate CSRF and authorization. Do not copy `HttpSecurity` configuration or `CsrfFilter` postprocessors onto `CsrfWebFilter`. Never cast `Mono<CsrfToken>` to a synchronous token, and never call `block()` on the Reactor event loop.

In WebFlux, properly integrated Reactive Thymeleaf can render the CSRF hidden input automatically. When building a custom renderer, resolve the publisher and put the token into the model before rendering HTML. WebFlux tests can use `SecurityMockServerConfigurers.csrf()` with `WebTestClient`, alongside GET HTML checks verifying the token is actually present.

## 12. Deployment Diagnostic Table

| Observation | Cause to Verify | Action |
| --- | --- | --- |
| HTML form lacks `_csrf` | Bypassed Thymeleaf/Spring MVC integration, wrong JSP tag | Inspect returned HTML; use `th:action` or the right tag/hidden input. |
| POST returns 403 after leaving tab open | Stale session/CSRF token or changed permissions | Log in if needed, GET a fresh form, and use the current token. |
| `GET /api/csrf` returns login HTML | Auth entry point redirected and `fetch` followed it | Check `Content-Type`/redirect or configure 401 JSON for APIs. |
| Token string differs on every GET | BREACH token masking | Do not assume the underlying token changed. |
| Just fetched token via GET, yet POST returns 403 | Cookie from different session, wrong header, mismatched chain/repository, reverse proxy | Inspect Network/logs; do not disable CSRF. |
| POST returns 403 due to missing role | Authorization | Check permissions; do not refresh tokens in a loop. |
| Old form has token, yet draft returns 409 | Stale data version | Load the latest draft and resolve the conflict. |
| AJAX request fails after logout | Token/authentication changed | Log in again, GET a new token, and verify before retrying. |
| Important POST executes multiple times | Missing idempotency or uncertain response | Use an operation ID and transactions/unique constraints. |
| CORS preflight fails | Disallowed origin/header/credentials | Adjust CORS allowlist and cookie settings properly; never open wildcard credentials. |

## 13. Hands-On Exercise

**Context:** A profile management app uses session cookies, default CSRF, a Thymeleaf page, and a Save button backed by a JSON API. Users keep the page open across login/logout in another tab.

1. Create `GET /profile/edit` and verify the hidden CSRF input in the rendered HTML.
2. Create `POST /api/profile/update` with CSRF protection; test valid, missing, and invalid tokens and record the results.
3. Design a safe 403 error page and `CSRF_REJECTED` API response that do not leak the expected token.
4. Provide `GET /api/csrf` with `Cache-Control: no-store`, returning header/parameter names and token for the right user/session.
5. Keep input values in the frontend when a POST is rejected; display a button to fetch a new token and require the user to click Save again.
6. Test logging in/out in another tab; demonstrate that when permissions/session change a fresh token is needed, while a token GET alone cannot restore authentication.
7. Distinguish CSRF 403 from authorization 403, and from 409 caused by a modified draft.
8. For high-impact actions, add idempotency checks before retrying.
9. If building a WebFlux variant, write the GET token endpoint using `Mono<CsrfToken>` and corresponding `WebTestClient` tests.

**Success criteria:** Invalid CSRF requests are blocked; error messages guide the user clearly; fresh tokens are obtained from the current session context; unsaved input is not wiped unnecessarily; and dangerous write commands are never replayed automatically.

## References

- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): repositories, request handlers, deferred tokens, BREACH, and form integration.
- [Spring Security Reference — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): invalid sessions, authentication, and timeouts.
- [Spring Security Reference — MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): testing valid and invalid tokens.
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `Mono<CsrfToken>`.
- [Spring Security Reference — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): testing CSRF with `WebTestClient`.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens, SPAs, cookies, and limitations.
- [MDN — HTTP 403 Forbidden](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/403): semantics of 403 responses.
