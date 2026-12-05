# Session Expiration While the User Is Entering Data

In web applications using Spring Security and session cookies, a user may open a form, spend a long time typing, and click **Save** after their login session has already expired. At that moment, the HTML is still visible on screen, yet the server no longer recognizes the previous session or the CSRF token tied to it. If handled carelessly, the request is rejected, the user loses data, or the application accidentally relaxes security policies to avoid showing errors.

This lesson belongs to the **CSRF and Forms** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module. Its goal is to coordinate **CSRF, sessions, user experience, draft management, and testing** in Spring MVC/Servlet and WebFlux/Reactive. This differs from cases where a user simply double-clicks submit or edits content from an older page: you must accurately determine **session state**, **valid tokens**, and **business data state** before deciding to save.

## 1. Learning Outcomes

After studying this lesson, readers can:

- Describe why an HTML page remains visible even after `HttpSession` or `WebSession` has expired on the server.
- Explain the relationship between session timeout, `HttpSessionCsrfTokenRepository`, CSRF tokens, and access to a POST endpoint.
- Distinguish **403 due to CSRF**, redirect to the login page, **401** from an API, and **409** due to a draft conflict; never assume a single status code always has one unique cause.
- Design pre-expiration warnings, preserve entered data, and restore drafts after re-logging in.
- Configure session timeout without using infinite "keep-alive" activity that defeats the purpose of an idle timeout.
- Implement Thymeleaf forms, Spring Security configuration, MockMvc tests, and outline the corresponding Reactive flow.
- Diagnose cookies, filter chains, CSRF tokens, session repositories, and issues when running across multiple servers.

## 2. Scenario: A 20-Minute Form, a 15-Minute Session

Suppose a user logs into a recruitment system, opens `GET /application/edit` at 10:00, and starts writing an introduction. The application configures a **15-minute session idle timeout**. No other HTTP requests use the session while the user is typing. At 10:20, they click **Save**:

```text
10:00   GET /application/edit
        ├── Server returns HTML with form and CSRF token A
        ├── JSESSIONID cookie bound to session S
        └── Browser continues displaying the page

10:01 ─ 10:19
        User types in textarea
        (Normal typing does NOT send HTTP requests to the server)

~10:15  Session S is no longer valid due to idle timeout
        (Exact cleanup timing/details depend on container/store)

10:20   POST /application/submit
        ├── Browser may still send old JSESSIONID
        ├── Body contains typed content + CSRF token A
        └── Server cannot find session S state / expected token
                 │
                 ├── CSRF filter rejects, typically HTTP 403
                 ├── invalid-session mechanism may redirect
                 └── Otherwise, security may require logging in

        No confirmed save → keep content in the form
        and guide the user to reload token / log in to save safely.
```

**Just because the user still sees the page does not mean the server still holds the session.** HTML is previously downloaded data; the browser does not automatically clear the DOM when `HttpSession` expires. Conversely, keyboard activity does not renew the session unless the app runs autosave/polling or other requests.

### 2.1. "Expired" Has Multiple Meanings

| Type of Expiration/Change | Affected State | What Can Happen on POST |
| --- | --- | --- |
| Session idle timeout | Server session, security context, and session-stored data are no longer usable | Old session token mismatches; CSRF 403 or session/authentication handling per configuration. |
| User logs out in another tab | Security context/session changes; old CSRF token may be cleared | Form in old tab is rejected; must log in again and render a new token. |
| Re-login / session rotation | Token and authentication session may differ from before | Old form contains a token or session that no longer matches. |
| Business draft expires | Saved draft content is gone or past its lifetime | May return 404/409/410 per API, even if CSRF is still valid. |
| Access token expires (separate token architecture) | API call permission is lost, may return 401 | Depends on auth type; does not mean `HttpSession` or session CSRF token expired. |
| Page restored from history / bfcache | HTML, hidden inputs, and form data may be stale | Request must re-verify session/token and draft version. |

The **15-minute** value in this lesson is an illustrative setting. There is no single default expiration shared across all Spring Boot/Spring Security setups, especially with Spring Session, load balancers, or custom session stores.

## 3. How Does Spring Security Handle CSRF When a Session Expires?

### 3.1. Servlet Default Mechanism

Spring Security enables CSRF by default in standard web configurations. `CsrfFilter` requires a token for unsafe methods such as `POST`, `PUT`, `PATCH`, and `DELETE`. `GET` should only be used for reading, never for issuing save commands or confirming transactions.

On Servlet, `HttpSessionCsrfTokenRepository` is the default repository: the expected token lives in `HttpSession`. Thymeleaf templates or Spring MVC form tags integrate with `CsrfRequestDataValueProcessor` to output a hidden input:

```html
<form action="/application/submit" method="post">
    <textarea name="about"></textarea>
    <button type="submit">Save</button>
    <input type="hidden"
           name="_csrf"
           value="value-rendered-by-spring-security">
</form>
```

The browser sends the session cookie and rendered token. Once the session is gone, the server may create or load an expected token in **a new session context**. The token from the old form does not match the expected token: in the default flow, the CSRF filter typically returns **403 Forbidden**, potentially via `MissingCsrfTokenException` or `InvalidCsrfTokenException` depending on the cause and configuration.

Modern Spring Security uses **lazy/deferred tokens** and a masking handler (XOR/BREACH protection). Two renders within the same session can produce two **different input strings**, even though the token in the repository has not changed. When investigating errors, do not conclude a token "expired" solely because the `_csrf` string differs across two pages.

### 3.2. CSRF, Authentication, and Session Are Three Separate Steps

```mermaid
flowchart TD
  A["Browser sends POST from old form"] --> B{"Is CSRF required?"}
  B -- "Yes" --> C{"Token valid in current context?"}
  C -- "No" --> D["403 or configured session/CSRF handling"]
  C -- "Yes" --> E{"Still authenticated and authorized?"}
  B -- "No" --> E
  E -- "No" --> F["Login page, 401, or 403 depending on flow"]
  E -- "Yes" --> G{"Draft/version still valid?"}
  G -- "No" --> H["409/410 per business rules"]
  G -- "Yes" --> I["Save, confirm, then Redirect GET"]
```

This is a **logical** diagnostic model, not a guarantee of exact ordering across every custom filter chain. An `InvalidSessionStrategy` configuration can intercept requests carrying an invalid session ID; entry points for unauthenticated requests also differ between form login and REST APIs.

**Never rely on HTTP 403 alone to conclude the session expired.** 403 also occurs when the user lacks permissions or when the CSRF token was tampered with. Conversely, redirecting to `/login` only proves a flow required authentication; examine cookies, session state, and logs to identify the root cause.

### 3.3. Why Shouldn't You Disable CSRF to "Save" the Form?

Approaches such as `csrf.disable()`, allowing all POSTs without tokens, or moving save actions to GET weaken protection for browser requests using cookies. CORS or `SameSite` cookies are complementary defense layers and do not automatically replace CSRF tokens in the synchronizer token pattern.

If a session has expired, the safe handling is to **preserve unsent data on the client per application policy, require logging in/establishing a valid session, and then obtain a fresh token**. Only persist changes after the new request is authenticated and passes CSRF protection.

## 4. Configuring Timeout and Protecting Forms in Spring MVC

Examples focus on Spring Boot 3.x, Spring Security 6.x, and Java 17+ with Spring MVC/Servlet. Lambda configuration style works across many recent versions, though you should verify against your project's exact version.

### 4.1. Configuring Timeout for Servlet

In `application.properties`:

```properties
# Illustrative duration for this lab exercise only
server.servlet.session.timeout=15m

# Baseline cookie settings for HTTPS applications
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

**Meaning:** `server.servlet.session.timeout` sets the session inactivity duration at the Servlet container level. Valid HTTP requests using the session can update the last accessed time. Do not equate this with a countdown from when the form appeared; other tabs, polling, and autosave can extend the session even if the user never interacts with this form.

`cookie.secure=true` assumes the application is accessed over HTTPS. When deployed behind a reverse proxy, ensure the proxy/container forwards protocol details properly and cookies receive the intended attributes. For systems using Spring Session and an external store, also account for the **session repository's** timeout/TTL mechanism rather than assuming a single container property governs the entire lifecycle.

### 4.2. Minimal SecurityFilterChain

Example protecting `/application/**` using the default login page so we do not have to rewrite authentication:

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
                        .requestMatchers("/session-expired").permitAll()
                        .requestMatchers("/application/**").authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

In this snippet:

- `formLogin` provides the login flow for unauthenticated users.
- `/application/**` requires an authenticated user.
- `csrf` remains enabled, so a POST requires a CSRF token matching the session.
- `/session-expired` is prepared as a public GET path usable when the app wants to explain the reason and guide the user to open a fresh form; an optional controller/view must be created separately.

Dependencies for the example include `spring-boot-starter-web`, `spring-boot-starter-security`, and `spring-boot-starter-thymeleaf`; testing uses `spring-boot-starter-test` and `spring-security-test`.

### 4.3. Controller and Basic Form Template

Create a small controller demonstrating a successful POST:

```java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
public class ApplicationFormController {

    @GetMapping("/application/edit")
    String edit(Model model) {
        model.addAttribute("about", "");
        return "application-edit";
    }

    @PostMapping("/application/submit")
    String submit(@RequestParam String about,
                  RedirectAttributes attributes) {
        // Example: after passing through SecurityFilterChain,
        // a real service must still verify authorization, validate, and persist data.
        attributes.addFlashAttribute("notice", "Form submission received");
        return "redirect:/application/edit";
    }
}
```

Create `src/main/resources/templates/application-edit.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Edit Profile</title>
</head>
<body>
    <h1>Edit Profile</h1>
    <p th:if="${notice}" th:text="${notice}"></p>

    <form th:action="@{/application/submit}" method="post">
        <label for="about">About</label>
        <textarea id="about"
                  name="about"
                  th:text="${about}"
                  rows="8"></textarea>
        <button type="submit">Save</button>
    </form>
</body>
</html>
```

When Thymeleaf integrates properly with Spring MVC/Spring Security, `th:action` on a POST form automatically adds the hidden CSRF input. Check the **rendered HTML** in Network/Response, because the template source does not contain an explicit `_csrf` line. If writing the form in plain JSP, you can use `<sec:csrfInput />` from `spring-security-taglibs` or the `_csrf` request attribute; use only one token insertion mechanism per form.

### 4.4. Optional Redirect on Invalid Session ID

Spring Security Servlet supports `invalidSessionUrl`:

```java
// Add to SecurityFilterChain if the application has a GET /session-expired page:
.sessionManagement(session ->
        session.invalidSessionUrl("/session-expired"))
```

This is **optional** for requests carrying a session ID that is no longer valid. It does not replace CSRF handling, does not cover every unauthenticated case, and does not guarantee every expired-session POST redirects to the same URL. `/session-expired` should present a message and a safe GET link for the user to log in or open a fresh form.

Spring Security documentation warns of a specific edge case: after logout/login, the browser may still send an old session ID cookie and trigger invalid-session handling even though no idle timeout occurred. If using this option, verify how the `JSESSIONID` cookie is cleared on logout in your actual container/proxy.

## 5. Designing UX So Users Do Not Lose In-Progress Work

### 5.1. Honest Communication About Remaining Time

A warning such as "You have been inactive for 14 minutes; your session may expire soon—please save a draft" is far better than a sudden 403 error. However, the frontend **cannot know for certain** how much session time remains from `Date.now()` alone: the session may have been extended by another tab, a background HTTP request, or explicitly invalidated.

Two design approaches:

1. **Local estimated warning:** The server communicates the inactivity timeout policy; the browser shows a prompt after a period without interaction, without claiming it as the exact server expiration time.
2. **Controlled session status check:** The backend exposes status/expiration estimates, and the frontend queries only when truly needed while handling 401/403/redirects. Because the check request itself may refresh the session's last access time, evaluate it against your idle timeout policy.

Never send `setInterval` requests every few seconds purely to keep the session alive: doing so can prevent **idle timeout from ever occurring**, defeating the security policy. If business rules require extending a session, use an **explicit user-confirmed extension action**, re-verify authentication, and apply CSRF to the extension POST if it mutates state.

### 5.2. Keep Content in the DOM Until Saving Succeeds

Suppose the form uses a Save button or a `fetch` call. When an error occurs, **never call `form.reset()`, clear the textarea, or auto-navigate away and wipe data**. You can keep the content in the DOM, display a clear banner, open a re-login flow in the same tab or a new tab depending on UX, and ask the user to confirm resubmitting with a fresh token.

If the POST uses a **traditional HTML form**, the browser may navigate to an error page before the app has a chance to preserve content. For long forms, provide a reliable server-side draft mechanism or temporary storage with proper data risk assessment. Relying on the browser's Back button is not enough: bfcache, reloads, re-login, or private browsing can lose state.

**Distinguish saving a draft from extending a session:** An authenticated autosave issues an HTTP request, which can simultaneously update the session's last accessed time. Design session policy to reflect true security requirements, optionally combining it with a **maximum authentication lifetime** or requiring re-authentication before sensitive steps.

### 5.3. Three Data-Retention Approaches and Trade-offs

| Storage Method | Pros | Risks / Limitations | When Appropriate |
| --- | --- | --- | --- |
| Keep in DOM only | Simple, no extra storage | Lost on navigation, reload, crash, or error page replacement | Short forms or low-stakes actions. |
| Temporary `sessionStorage` | Can survive reloads within the same tab | Data resides client-side, readable by JavaScript/XSS; not guaranteed across all events and unsuitable for passwords/sensitive data | Non-sensitive data with clear cleanup and user notice. |
| Server/database drafts | Survives re-login and works across devices if designed | Requires authentication, owner authorization, versioning, retention limits, duplicate-submit protection, and deletion policy | Long forms or high-value workflows. |

`localStorage` persists across browser sessions, increasing exposure risk on shared devices. Never store health records, financial data, IDs, passwords, authentication tokens, or sensitive personal data in Web Storage by default. When client storage is justified, limit fields, enforce TTL, clear on successful submission/logout, and defend against XSS; Web Storage is not a secret vault.

## 6. Storing Drafts on the Server Without Relying on Forever-Alive Sessions

A stronger approach for long forms is **storing drafts tied to the authenticated user**, separate from `HttpSession`. After a session timeout, the user logs back in and loads their draft from the database under their new identity. The draft itself never serves as proof of authentication or a CSRF token.

### 6.1. Endpoint Contract

| Endpoint | Method | Role | Requirements |
| --- | --- | --- | --- |
| `GET /application/drafts/{id}` | GET | Load the current user's draft | Logged in; verify the user owns `id`. |
| `POST /application/drafts/{id}` | POST | Save draft, increment version | Logged in; valid CSRF; matching version; validate payload. |
| `POST /application/submit` | POST | Confirm final submission | Logged in; valid CSRF; complete data; duplicate-submit protection if needed. |
| `GET /application/edit?id=...` | GET | Render form with draft data and fresh CSRF | Logged in; verify permissions and draft ID. |

A database draft should include `draftId`, `ownerId`, `version`, `updatedAt`, `expiresAt`, allowed fields, and status (e.g., `EDITING` / `SUBMITTED`). You can add optimistic locking via JPA `@Version` or a conditional SQL update:

```sql
UPDATE application_draft
SET content = :new_content,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :draft_id
  AND owner_id = :current_user_id
  AND version = :expected_version
  AND status = 'EDITING';
```

If zero rows are updated, check whether the draft exists and verify ownership, returning an appropriate error (such as **409 Conflict** for a stale draft). This snippet only illustrates the SQL statement; actual parameter binding and mapping depend on JPA/JDBC. Never trust a client-supplied `ownerId`; always take it from the authenticated principal.

### 6.2. Draft-Saving Controller After CSRF Validation

Example JSON API so the frontend knows the updated version. Define small types first:

```java
public record DraftSaveRequest(long expectedVersion, String content) {}

public record DraftSaveResponse(long version, String status) {}

// DraftService is an illustrative contract.
// Implementation must use a database, enforce ownership, and perform atomic version updates.
public interface DraftService {
    DraftSaveResponse save(String username, String draftId,
                           DraftSaveRequest request);
}
```

Controller:

```java
import org.springframework.http.MediaType;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/application/drafts")
public class DraftController {
    private final DraftService service;

    public DraftController(DraftService service) {
        this.service = service;
    }

    @PostMapping(value = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    DraftSaveResponse save(@AuthenticationPrincipal UserDetails user,
                           @PathVariable String id,
                           @RequestBody DraftSaveRequest request) {
        // SecurityFilterChain requires authentication and CSRF;
        // the service enforces ownership, validation, and concurrency.
        return service.save(user.getUsername(), id, request);
    }
}
```

This is an **API contract sample** requiring a real `DraftService` implementation to run. The POST endpoint still requires the CSRF token in the appropriate header or form field. Never add `csrf.ignoringRequestMatchers("/application/drafts/**")` just to make autosave work.

### 6.3. Calling Autosave with CSRF Token and Preserving Data on Error

From a rendered Thymeleaf page, you can expose the token in meta tags:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">

<form th:action="@{/application/submit}" method="post">
    <textarea id="about" name="about"></textarea>
    <button type="submit">Submit Application</button>
</form>

<button id="saveDraft" type="button">Save Draft</button>
<p id="saveMessage" role="status"></p>

<script th:inline="javascript">
    const draftUrl = /*[[@{/application/drafts/123}]]*/ "/application/drafts/123";
    let draftVersion = 0;

    document.getElementById("saveDraft").addEventListener("click", async () => {
        const message = document.getElementById("saveMessage");
        const content = document.getElementById("about").value;
        const csrf = document.querySelector('meta[name="_csrf"]').content;
        const header = document.querySelector('meta[name="_csrf_header"]').content;

        try {
            const result = await fetch(draftUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    [header]: csrf
                },
                body: JSON.stringify({
                    expectedVersion: draftVersion,
                    content
                })
            });

            // HTML login page may arrive via redirect after session expires.
            if (result.redirected || result.status === 401 ||
                result.status === 403) {
                message.textContent =
                    "Your session may have ended. Content remains on this page; " +
                    "please log in again and obtain a fresh token before saving.";
                return;
            }
            if (result.status === 409) {
                message.textContent =
                    "The draft was modified elsewhere. Load the newer version and compare.";
                return;
            }
            if (!result.ok) {
                throw new Error("Could not save: " + result.status);
            }

            const saved = await result.json();
            draftVersion = saved.version;
            message.textContent = "Draft saved.";
        } catch (error) {
            message.textContent =
                "Save failed. Content remains on this page.";
        }
    });
</script>
```

In the code above, URL `123` and version `0` are **illustrative values only**. A real application must supply the `draftId` and version read from the database, verify ownership, and render them into the template. If the user edits the textarea while a request is in flight, do not mark those new edits as saved simply because the earlier request finished; track revision/dirty state on the frontend if implementing continuous autosave.

**Never automatically resend the old POST request immediately after a login redirect.** After logging in, obtain fresh HTML/tokens, check the draft, and let the user confirm saving again. A response returned by `fetch` may be a login HTML page with final status 200; that is why the example checks `result.redirected` rather than relying solely on `result.ok`. Real API endpoints should return **401 JSON** when unauthenticated so the frontend can handle it cleanly.

### 6.4. Using sessionStorage as Temporary Backup

If business rules permit storing non-sensitive data on the client, a minimal version looks like:

```javascript
const input = document.getElementById("about");
const key = "draft:application:about";

// Only for data permitted to be stored client-side.
const previous = sessionStorage.getItem(key);
if (previous !== null && input.value === "") {
    input.value = previous;
}

input.addEventListener("input", () => {
    sessionStorage.setItem(key, input.value);
});

// Clear only after the server confirms the save/action succeeded.
// sessionStorage.removeItem(key);
```

Clearly explain storage/recovery behavior, retention limits, and permitted data types to users; temporary data in `sessionStorage` has no server authentication/authorization and can be read via XSS. Avoid storing CSRF tokens, session cookies, or credentials in Web Storage to "reuse" after a session expires.

## 7. Providing User-Friendly CSRF Error Handling

### 7.1. Principles

A default 403 message rarely explains enough to the user. The application can display an error page stating:

> **Unable to save the form.** Your session may have ended or the request is no longer valid. Please log in again, open a new form, and restore your draft if available.

Do not claim "your session has expired" solely from observing a 403: it could equally be a forged request. Error handling must:

- Keep **HTTP 403** for invalid/missing CSRF or return an explicit denial response; never treat a bad token as valid just to let the action proceed.
- Never echo the expected CSRF token in logs, URLs, or error messages.
- Never pass sensitive form data in query strings when redirecting to an error page.
- Never persist POST data to the database inside an error handler when the request has not passed CSRF.
- Provide a safe GET flow to load a fresh form, obtain a new token, and restore data according to draft ownership.

### 7.2. AccessDeniedHandler Example Illustrating a CSRF Message

Spring Security Servlet can use `AccessDeniedHandler` to customize responses. If you want a specific message for CSRF failures, distinguish CSRF exceptions from other access-denied errors:

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;
import org.springframework.security.web.csrf.MissingCsrfTokenException;
import org.springframework.stereotype.Component;

@Component
public class FriendlyAccessDeniedHandler implements AccessDeniedHandler {

    @Override
    public void handle(jakarta.servlet.http.HttpServletRequest request,
                       HttpServletResponse response,
                       AccessDeniedException exception)
            throws java.io.IOException {

        if (exception instanceof InvalidCsrfTokenException ||
            exception instanceof MissingCsrfTokenException) {
            response.sendError(HttpServletResponse.SC_FORBIDDEN,
                    "The form is no longer valid. Please reopen the page.");
            return;
        }

        response.sendError(HttpServletResponse.SC_FORBIDDEN);
    }
}
```

Wire it into `HttpSecurity` via `exceptionHandling`:

```java
// The handler parameter is injected into the SecurityFilterChain bean method.
.exceptionHandling(exceptions ->
        exceptions.accessDeniedHandler(friendlyAccessDeniedHandler))
```

This is an optional snippet; wire the handler bean properly into `SecurityFilterChain`. `sendError` may be mapped by the container to an error page; verify how your application renders error pages. Exception names and flow can be affected by filter configuration, so **never replace log diagnostics and real testing**.

In SPA/JSON environments, customize API error responses accordingly while keeping the denied status and never auto-replaying a POST onto a different session.

### 7.3. A Cookie Repository Is Not a Session Recovery Mechanism

Spring Security also provides `CookieCsrfTokenRepository`. Switching the token repository from session to cookie addresses one narrow aspect—**the CSRF token disappearing alongside the session**—but **does not restore authentication**, session-stored drafts, or permission to process the POST. When using JavaScript/SPA with cookie-based CSRF, pay special attention to masking handlers (BREACH), deferred tokens, and token rotation after login/logout.

Therefore, do not switch repositories just to make a 403 go away without analyzing full security and data lifecycle implications.

## 8. Testing With and Without a Valid Session on Servlet

To verify behavior, use `spring-security-test` and `MockMvc`. Tests should separate **token rendering**, **valid POST**, **missing token**, and **token from an old session**.

### 8.1. Testing Form Token Rendering and Normal POST

Example using the `/application/edit` / `/application/submit` controller from Section 4 with a simulated authenticated user:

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
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApplicationSessionCsrfTests {

    @Autowired
    MockMvc mvc;

    @Test
    void getFormRendersHiddenCsrfInput() throws Exception {
        mvc.perform(get("/application/edit").with(user("learner")))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));
    }

    @Test
    void postMissingCsrfFails() throws Exception {
        mvc.perform(post("/application/submit")
                        .with(user("learner"))
                        .param("about", "Long content"))
                .andExpect(status().isForbidden());
    }

    @Test
    void postWithValidCsrfReachesController() throws Exception {
        mvc.perform(post("/application/submit")
                        .with(user("learner"))
                        .with(csrf())
                        .param("about", "Long content"))
                .andExpect(status().is3xxRedirection());
    }
}
```

`csrf()` from `spring-security-test` creates a request with a valid token for testing, **not proving Thymeleaf actually auto-inserts the token**; the GET test is a separate check covering the UI requirement.

### 8.2. Simulating a Token from an Old Session

You do not need to wait 15 minutes in a test suite. Render the form to obtain a token in a first context, then send that token on a request with **a different session**:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.MvcResult;

@Test
void csrfFromOldSessionCannotBeUsedInNewSession() throws Exception {
    MvcResult initialPage = mvc.perform(
            get("/application/edit").with(user("learner")))
            .andExpect(status().isOk())
            .andReturn();

    CsrfToken oldToken = (CsrfToken) initialPage.getRequest()
            .getAttribute(CsrfToken.class.getName());

    // Another session represents the context after the original session is lost.
    MockHttpSession anotherSession = new MockHttpSession();

    mvc.perform(post("/application/submit")
                    .with(user("learner"))
                    .session(anotherSession)
                    .param(oldToken.getParameterName(), oldToken.getToken())
                    .param("about", "Content being typed"))
            .andExpect(status().isForbidden());
}
```

Add this method to the test class in Section 8.1. It simulates **an old token sent in a different session**, rather than creating a real container clock timeout. `.with(user("learner"))` keeps the test focused on CSRF; a real request after session timeout may also lose authentication and enter a different redirect/login flow. If the application configures `invalidSessionUrl`, write a separate integration test with an invalid session ID cookie to verify the response in your deployment environment.

### 8.3. Integration Test Matrix

| Case | Inputs | Expectation |
| --- | --- | --- |
| GET form while authenticated | Valid user, active session | HTML contains hidden CSRF token. |
| POST form missing CSRF | Authenticated mock user, no token | 403 by default. |
| POST form wrong token | `csrf().useInvalidToken()` | 403 by default. |
| POST form valid token | `csrf()` | Controller runs, returns redirect or expected business result. |
| POST form with token from old session | Token from previous GET, sent with different session | Typically 403 with default session repository. |
| GET form while unauthenticated | No principal | Redirect to login or response per configured entry point. |
| Access with expired session ID | Old cookie ID; container/store dropped session | Verify actual invalid-session, CSRF, and authentication flow. |
| Autosave after session expiration | JSON POST + old token | Does not save; frontend shows notice and preserves data. |
| Autosave after re-login | New token, valid identity, latest version | Can resume saving draft after ownership and conflict checks. |
| Concurrent submit of two drafts with same version | Same draft ID/owner/version | Only one update succeeds if persistence guarantees atomic version checks. |

If a request has a valid CSRF token yet lacks authorization, the response can still be 403. Tests must inspect error logs or exception types to distinguish causes rather than checking status codes alone.

## 9. Spring WebFlux/Reactive: WebSession Can Also Expire

On WebFlux, Spring Security applies `CsrfWebFilter`; the default repository is `WebSessionServerCsrfTokenRepository`, storing tokens in `WebSession`. Spring WebFlux exposes the token to views as a **`Mono<CsrfToken>`** inside the `ServerWebExchange` attribute under key `CsrfToken.class.getName()`.

| Aspect | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Filter | `CsrfFilter` | `CsrfWebFilter` |
| Session | `HttpSession` | `WebSession` |
| Default repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Token exposed to view | Request attribute `_csrf` / `CsrfToken` | Exchange attribute `Mono<CsrfToken>` |
| Template integration | Thymeleaf/Spring MVC form tags | Reactive Thymeleaf or a renderer that resolves the publisher |
| Testing | `MockMvc` + `csrf()` | `WebTestClient` + `SecurityMockServerConfigurers.csrf()` |

### 9.1. Dedicated Reactive Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/login").permitAll()
                        .pathMatchers("/application/**").authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This example is for a **WebFlux application**; do not combine it in the same runtime with the Servlet `SecurityFilterChain` from earlier. If using a custom view, the Reactive controller obtains the token asynchronously:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
public class ReactiveFormPageController {

    @GetMapping("/application/edit")
    Mono<String> edit(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> tokenPublisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            return Mono.error(new IllegalStateException(
                    "CSRF token publisher has not been exposed"));
        }

        return tokenPublisher.map(token -> {
            model.addAttribute("csrfParameterName", token.getParameterName());
            model.addAttribute("csrfTokenValue", token.getToken());
            return "application-edit";
        });
    }
}
```

If Reactive Thymeleaf already generates the CSRF input automatically, do not add it manually again. This controller snippet applies when **the template needs the token in the model manually**. Never cast `Mono<CsrfToken>` to `CsrfToken`, and never call `block()` on the event loop.

### 9.2. WebSession Timeout and Testing

`WebSession` supports configuring `maxIdleTime`; configure it at the `WebSessionManager` or session management layer suited to your architecture (such as Spring Session), for example when operating on a `WebSession`:

```java
import java.time.Duration;
import org.springframework.web.server.WebSession;

// When configuring session at the appropriate management layer:
session.setMaxIdleTime(Duration.ofMinutes(15));
```

This illustrates the **API for setting a `WebSession` idle timeout**, not a complete controller. How global timeouts are configured depends on your WebFlux runtime, Boot settings, and actual store; do not copy Servlet's `server.servlet.session.timeout` property to WebFlux assuming it takes effect.

In Reactive tests, use `WebTestClient` with `SecurityMockServerConfigurers.csrf()` to send valid requests. To reproduce expiration, inspect the `WebSession` store or simulate a replaced session/token; add tests for missing token, invalid token, and valid token while unauthenticated. Also verify the HTML form actually renders the token, since the test mutator does not check templates.

## 10. Diagnostics in Real Deployment Environments

| Symptom | Primary Hypothesis | How to Verify and Fix |
| --- | --- | --- |
| User types for a long time, then POST returns 403 | Session/CSRF token no longer matches or request lacks token | Check session last access time, cookies, `_csrf` payload, `CsrfFilter` logs, and exceptions. |
| GET after idle redirects to login | Security context expired | Check session lifetime and authentication entry point configuration; load a fresh form after login. |
| POST returns 302 to `/session-expired` | An `InvalidSessionStrategy` handled an invalid session ID | Check old session cookie, filter order, and redirect target page. |
| Autosave returns login HTML with status 200 | `fetch` followed a redirect and received the login page | Check `response.redirected` and `Content-Type`; APIs should return 401 JSON for unauthenticated requests. |
| Old form returns 403 after re-login | CSRF token was cleared/rotated at authentication transition | Re-render the form or fetch a new token before submitting. |
| Saved draft cannot be found after re-login | Draft was stored only in old `HttpSession` / `WebSession` | Use a persistent draft store with owner and appropriate TTL. |
| Session expires sooner than configured | Different session store TTL, logout in another tab, lost route affinity, or wrong reverse proxy/cookie setup | Compare store TTL, session IDs, sticky sessions/distributed sessions, and proxy headers. |
| Session "never" expires | Polling or autosave continuously touches the session | Audit background requests; consider idle timeout plus an absolute maximum lifetime. |
| Some POSTs return 403 while GETs work | Token not rendered/sent, mismatched session cookie, or repository/handler mismatch | Compare HTML and Network payloads; inspect each security chain. |
| 409 after re-login | Draft on server was modified in another device/tab | Compare `version`, help the user reload, and resolve the conflict. |

Pay special attention if the application runs behind a load balancer: requests must reach nodes able to access the same session, via **sticky sessions** or a shared session repository. Losing state across two nodes can look very similar to a timeout. With Spring Session/Redis, check TTL, session serialization, and infrastructure health before blaming CSRF for every failure.

In overall defense-in-depth, CSRF works alongside HTTPS/HSTS, `Secure`/`HttpOnly`/`SameSite` cookies, CSP and output encoding to mitigate XSS, strict CORS origins, HTTP firewall, and session policies. XSS can read the DOM/tokens even when CSRF is enabled; therefore, re-rendering user input back into forms must use proper escaping—never `innerHTML` for arbitrary content.

## 11. End-of-Lesson Practice

**Scenario:** An application form page has a long textarea. Session timeout is 15 minutes, CSRF is at defaults, users typically spend 20–30 minutes writing, and many open two tabs.

Carry out:

1. Create `/application/edit` and `/application/submit` with Spring MVC + Thymeleaf; verify the GET HTML contains the hidden CSRF token.
2. Set `server.servlet.session.timeout=15m` in your test environment and explain why continuous typing does not automatically refresh the session.
3. Send a POST with a valid token while the session is active; record the status and redirect from the controller.
4. Use MockMvc to submit a token from an old session inside a new session; verify the request is rejected. Distinguish this test from a true time-based timeout test.
5. Test in a browser with an expired session or after logging out in another tab; check whether the response is 403, a redirect, or another error under your configuration.
6. Add an upcoming-expiration warning without continuously polling to keep the session alive. When saving fails, ensure the textarea is not cleared.
7. Design database draft autosave with `ownerId` and `version`; after re-login, load the draft via GET and obtain a fresh CSRF token before continuing.
8. Test two tabs editing the same draft, using optimistic locking so one update does not silently overwrite the other.
9. If using WebFlux, explain how `WebSession` and `Mono<CsrfToken>` affect rendering, and re-test requests with `WebTestClient`.

**Completion criteria:** The learner can reproduce and distinguish CSRF failures when a session is gone, does not disable POST protection to work around it, preserves data according to policy, and recovers drafts with fresh authentication, CSRF tokens, and versions.

## References

- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): `HttpSessionCsrfTokenRepository`, token errors, session timeout interactions, and handling guidance.
- [Spring Security Reference — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): `invalidSessionUrl`, `InvalidSessionStrategy`, and session expiration scenarios.
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `WebSession`, token publisher, and CSRF forms.
- [Spring Security Reference — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` and `useInvalidToken()`.
- [Spring Security Reference — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `WebTestClient` with `SecurityMockServerConfigurers.csrf()`.
- [Spring Framework Javadoc — WebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html): `getLastAccessTime()`, `getMaxIdleTime()`, and `setMaxIdleTime()` in WebFlux.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection patterns and web application notes.
