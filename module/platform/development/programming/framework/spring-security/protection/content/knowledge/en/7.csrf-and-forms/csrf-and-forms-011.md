# Testing Navigation Branches While Keeping CSRF Active

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects HTTP and browser requests using CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management. A form can take a user through many navigation branches: **opening the page, validation failures, previewing, confirming, redirecting to a success page, re-logging in, logging out, navigating back, or opening multiple tabs**. Each branch produces independent HTTP requests, and every request must be handled accurately according to **method, cookies, authentication, authorization, and CSRF token**.

This lesson belongs to the **CSRF and Forms** chapter and focuses on how to **test navigation branches** rather than only testing a "successful POST form." The goal is to prove two things simultaneously:

1. **Invalid write requests are still blocked**, whether the user arrives at the endpoint via a redirect, from an old page, or from a post-login branch.
2. **Legitimate requests still proceed smoothly through the flow**, without losing the CSRF token due to broken form rendering, session changes, or misinterpreting HTTP 302/303.

The main section uses **Spring MVC/Servlet + MockMvc**. Toward the end, there is a **Spring WebFlux/Reactive + WebTestClient** example along with a browser verification scenario. Code snippets follow Spring Boot 3.x, Spring Security 6.x, and Java 17+ conventions; version differences and custom configurations must be verified in your actual project.

## 1. Learning Outcomes

After this lesson, learners can:

- Diagram the navigation flow **GET form → POST preview → POST confirm → 303 GET success** and identify which requests require CSRF.
- Distinguish **302 Found, 303 See Other, 307 Temporary Redirect, and 308 Permanent Redirect** along with their impact on the next request's method and body.
- Test the branch where **validation errors return the same view**, ensuring the re-rendered view still carries a CSRF token for the next POST.
- Test **redirect to login**, POST login with CSRF, post-authentication tokens, and the difference between a GET redirect and replaying a POST.
- Verify **POST logout with CSRF** and ensure an old form from another tab cannot continue working as if the session were still valid.
- Use MockMvc to test **missing token, invalid token, valid token, insufficient role, wrong method, and zero unintended side effects**.
- Understand that test `csrf()` only populates the request without proving the HTML template contains the token; combine view tests, session tests, and browser tests.
- Apply the same principles in WebFlux using `SecurityMockServerConfigurers.csrf()` and `WebTestClient`.

## 2. Each Navigation Branch Creates a Distinct Request

Suppose a user updates a profile summary:

```mermaid
flowchart TD
    A["GET /forms/edit"] --> B["HTML input form + CSRF token"]
    B --> C["POST /forms/preview + token"]
    C -->|Empty input| D["200 forms/edit: show error, render CSRF"]
    D --> C
    C -->|Valid input| E["200 forms/preview: confirm button + token"]
    E --> F["POST /forms/commit + token"]
    F -->|Valid and authorized| G["303 See Other → /forms/done"]
    G --> H["GET /forms/done: 200"]
    F -->|Missing/invalid token| I["403 CSRF, not saved"]
    F -->|Insufficient role| J["403 authorization, not saved"]
    A -->|Unauthenticated| K["302 → GET /login"]
    K --> L["POST /login + token"]
    L --> A
```

Crucially: **CSRF is not a one-time gate passed once and skipped for all subsequent steps**. Every state-changing request requires a valid token through the security chain, even when submitted from a page just rendered by the application.

### 2.1. Request / Method / Token Matrix

| Branch | Actual Request | CSRF by Default? | Expectation |
| --- | --- | --- | --- |
| View input page | GET `/forms/edit` | Not required on GET request | 200 if authenticated; returned HTML includes token for POSTs. |
| View login form | GET `/login` | GET does not require token | Login page renders a POST form with a token. |
| Submit login credentials | POST `/login` | **Yes** | Valid token: authenticates; missing/wrong token: normally 403. |
| Preview | POST `/forms/preview` | **Yes** | Validation failure: 200 same form; valid: 200 preview page. |
| Confirm save | POST `/forms/commit` | **Yes** | Valid token, role, and data: saves then 303. |
| Reach success page | GET `/forms/done` after 303 | Not required on GET | 200; does not perform the save operation a second time. |
| Go back to edit | GET `/forms/edit` | Not required on GET | 200; reloads data/draft and renders current token. |
| Log out | POST `/logout` | **Yes** when CSRF is enabled per standard config | Clears session state and redirects per logout success handler. |
| Submit old form from another tab | POST + old-context token | **Yes** | May return 403 or trigger session/auth handling; does not auto-save. |
| Send native DELETE via JavaScript | DELETE `/api/...` | **Yes** | Both CSRF and authorization are checked. |

**Never use GET as a workaround to save or delete data.** Spring Security generally skips CSRF checks on GET because applications must keep GET read-only. Switching POST to GET just to avoid 403 breaks that security assumption.

### 2.2. Tokens Do Not Automatically Travel Across Redirects

A 303 or 302 response merely instructs the browser to make a follow-up request. **A CSRF token is not a "pass" automatically forwarded from an earlier POST to all future POSTs**. The browser still sends session cookies per cookie rules; forms on the newly loaded page must be rendered with a token for the current context.

When a redirect leads to a new GET view, Spring Security exposes the token to the request/view so Thymeleaf inserts the hidden input for the next form. If the redirect passes through login/logout or a new session, the expected token may have changed; never reuse a hidden token from old HTML.

## 3. Redirect, Forward, and Post/Redirect/Get (PRG)

### 3.1. Redirect Status Codes to Distinguish

| Status | Name | Effect When Returned from a POST | Suitable After Saving a Form? |
| --- | --- | --- | --- |
| **302** | Found | Browsers commonly switch POST to GET in practice, though historical semantics differ | Seen in Spring MVC; prefer 303 when explicitly requiring GET. |
| **303** | See Other | Client follows the redirect with GET after a POST | **Ideal for PRG** when opening a result page. |
| **307** | Temporary Redirect | Client must preserve method and body across redirect | Generally **not** used to turn a POST into a result GET. |
| **308** | Permanent Redirect | Preserves method and body; also implies permanent redirect | Not suitable for normal PRG. |

Example of the desired flow:

```http
POST /forms/commit HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=<session>
    
summary=Content&_csrf=<token>

HTTP/1.1 303 See Other
Location: /forms/done

GET /forms/done HTTP/1.1
Cookie: JSESSIONID=<session>

HTTP/1.1 200 OK
Content-Type: text/html
```

The first POST **must pass CSRF and authorization** before the server saves anything. The subsequent GET merely displays status; it does not resend the save command. Refreshing the result page only refreshes the GET without accidentally repeating the POST.

### 3.2. Why Not Use 307/308 for the Success Branch?

If a POST responds with `307 Location: /forms/done`, a standards-compliant client may send **POST /forms/done** with the same body. That both mismatches `@GetMapping("/forms/done")` and risks leaking the request body to an unintended endpoint if `Location` is misconfigured. With cross-origin redirects, the issue is even more serious.

Therefore:

- **After a successful write POST:** typically return 303 to a safe GET URL.
- **When returning validation errors:** return the view with 200/422 per architecture, ensuring the view includes a fresh token for the next action.
- **When CSRF fails:** return 403 or configured error handling; never execute business logic before redirecting.
- **When unauthenticated:** redirect to login, then navigate to a safe GET URL; never automatically replay an old POST.

### 3.3. Forward Is Not a Redirect

Spring MVC can return `forward:/path` to transfer processing **internally on the server** without triggering a new browser GET request. The original request retains its method/body, and security behavior for the `FORWARD` dispatcher type depends on filter registration and configuration.

Never treat forward as a way to "bypass CSRF errors": the initial POST request must still be protected. For forms that transition to a new page upon success, PRG is clearer, while forward should be tested separately when genuinely required.

### 3.4. Open Redirects and Sensitive Data

Never build `Location` directly from an arbitrary client-supplied `next` parameter:

```java
// DO NOT use: client-controlled next parameter may point outside the application.
// return "redirect:" + request.getParameter("next");
```

In real applications, redirect only to **allowlisted URLs** or server-defined routes. Never place `_csrf`, session IDs, passwords, or sensitive textarea contents in the `Location` query string. HTTPS and `Referrer-Policy` are complementary layers and do not make URL query tokens safe to broadcast.

## 4. Sample MVC App with Three POST Branches

To test side effects, this lesson uses a service counting actual saves. This service only illustrates testing and does not replace real persistence, transactions, or access control.

Dependencies for Spring Boot Servlet:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

### 4.1. SecurityFilterChain Keeping CSRF Enabled

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class FormSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.POST, "/forms/commit")
                            .hasRole("EDITOR")
                        .requestMatchers("/forms/**").authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .logout(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }

    // Single test account; never use this secret in production.
    @Bean
    UserDetailsService users(PasswordEncoder passwordEncoder) {
        return new InMemoryUserDetailsManager(
                User.withUsername("editor")
                    .password(passwordEncoder.encode("demo-pass"))
                    .roles("EDITOR").build()
        );
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
```

Key rules:

- `POST /forms/commit` requires `ROLE_EDITOR`, even with a valid CSRF token.
- `/forms/**` requires an authenticated user to view/preview.
- Form login and logout remain managed by Spring Security; default CSRF applies to `POST /login` and `POST /logout`.
- Never call `csrf.disable()` or use `permitAll()` on every endpoint just to make redirect tests pass.

The `editor/demo-pass` account is strictly for learning. Real applications must use proper identity and secret management. In CSRF-focused tests, use `spring-security-test` mock principals instead of performing a real login in every test.

### 4.2. Service Recording Side Effects

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Service;

@Service
public class DemoSubmissionStore {
    private final AtomicInteger committed = new AtomicInteger();

    public void save(String summary) {
        // Demo counts processing calls; production must validate/authorize
        // and write to a database inside a transaction.
        committed.incrementAndGet();
    }

    public int count() {
        return committed.get();
    }
}
```

When a POST is rejected by CSRF or authorization, the controller **must not execute** and the counter must not increment. This is a stronger assertion than merely checking a 403 status without inspecting side effects.

### 4.3. Controller: Re-Edit, Preview, Confirm, and Redirect

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.server.ResponseStatusException;

@Controller
@RequestMapping("/forms")
public class FormFlowController {

    private final DemoSubmissionStore store;

    public FormFlowController(DemoSubmissionStore store) {
        this.store = store;
    }

    @GetMapping("/edit")
    String edit(Model model) {
        model.addAttribute("summary", "");
        return "forms/edit";
    }

    @PostMapping("/preview")
    String preview(@RequestParam(defaultValue = "") String summary,
                   Model model) {
        model.addAttribute("summary", summary);

        if (summary.isBlank()) {
            model.addAttribute("error", "Please enter content.");
            return "forms/edit";
        }

        return "forms/preview";
    }

    @PostMapping("/commit")
    ResponseEntity<Void> commit(@RequestParam String summary) {
        if (summary.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Content must not be blank");
        }

        store.save(summary);

        // Explicit PRG: successful POST -> 303 -> GET result page.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(URI.create("/forms/done"))
                .build();
    }

    @GetMapping("/done")
    String done() {
        return "forms/done";
    }
}
```

How each handler behaves:

- `/forms/preview` validates input without durable saving. Still, because the HTTP method is **POST**, default CSRF requires a token.
- `/forms/commit` actually triggers the service side effect and runs only after passing CSRF and authorization.
- `/forms/done` is a **pure GET** and never saves a second time.
- When input is invalid, the controller re-renders the form with an error; it must still include a hidden CSRF input so the user can fix and resubmit.

Real applications need deeper validation, ownership checks, double-submit protection, versioning/idempotency, and server-side drafts for long forms. This demo does not represent a full transactional system.

### 4.4. Templates for GET Form and Validation Error Form

Create `src/main/resources/templates/forms/edit.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Enter Content</title>
</head>
<body>
    <h1>Enter Content</h1>
    <p th:if="${error}" th:text="${error}" role="alert"></p>

    <form th:action="@{/forms/preview}" method="post">
        <label for="summary">Summary</label>
        <textarea id="summary" name="summary"
                  required th:text="${summary}"></textarea>
        <button type="submit">Preview</button>
    </form>

    <form th:action="@{/logout}" method="post">
        <button type="submit">Log Out</button>
    </form>
</body>
</html>
```

With Thymeleaf integrated with Spring MVC/Spring Security, `th:action` on POST forms works with `CsrfRequestDataValueProcessor` to render the **hidden CSRF input**. Because this page has two POST forms, verify that **both the preview form and the logout form** contain a token—do not merely check for a single `name="_csrf"` occurrence anywhere in the HTML.

Template source never hardcodes tokens. In Spring Security 6, the token representation is masked for BREACH mitigation; the rendered token string can change across two GETs even while the expected token remains bound to the same session.

### 4.5. Preview Template with a Second POST Form

Create `src/main/resources/templates/forms/preview.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Preview</title>
</head>
<body>
    <h1>Preview Before Saving</h1>
    <p th:text="${summary}"></p>

    <form th:action="@{/forms/commit}" method="post">
        <input type="hidden" name="summary" th:value="${summary}">
        <button type="submit">Confirm Save</button>
    </form>

    <a th:href="@{/forms/edit}">Back to Edit Page</a>
</body>
</html>
```

This is a **new POST request**, not a continuation of the token checked during the preview step. The confirmation form independently requires a valid token.

Thymeleaf's `th:value` and `th:text` escape values by context. Even though the content appeared in the preview, the backend must still revalidate data at commit time; the hidden `summary` input can be modified by the client and is not a trusted source.

The "Back" link only issues a GET to the edit page. **In this demo, GET edit sets empty content**; therefore that link does not retain old text automatically. In production, use server-side drafts or permitted temporary storage to restore content and manage versions. Never assume browser Back or history always preserves content when sessions change.

### 4.6. Result Page After PRG

Create `src/main/resources/templates/forms/done.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Completed</title>
</head>
<body>
    <h1>Request Processed</h1>
    <p>This page only displays the result and performs no save operation.</p>
    <a th:href="@{/forms/edit}">Enter Different Content</a>
</body>
</html>
```

**Note:** This demo prints "Processed" after incrementing the counter. Real applications should display a transaction ID/status confirmed from persistence, especially when POSTs can experience network drops or asynchronous processing.

## 5. Security Boundaries That Must Hold Across Navigation

### 5.1. One Valid POST Does Not "Authorize" Another POST

When `POST /forms/preview` succeeds, that does not exempt `POST /forms/commit` from CSRF. Those are two distinct requests for two different actions. Spring Security re-evaluates the new request using its method, token, principal, and permissions.

### 5.2. Redirect Through Login Does Not Replay a POST

When an unauthenticated user accesses a protected GET page, form login can store a **`SavedRequest`** and navigate back to the requested URL after login. That is **navigating to a GET URL**, not a promise that Spring Security will replay the body of an earlier POST.

Even if a request cache holds metadata about the original request, design safe behavior: after authentication, load a fresh GET form/token, let the user review the data, and **never automatically replay write operations**. For workflows with drafts, restore by user/owner and version.

### 5.3. POST Logout and Stale Sessions

`POST /logout` in default Spring Security configurations has CSRF protection. `CsrfLogoutHandler` clears the token, while logout/session invalidation clears authentication and the session.

Another tab still displaying old HTML does not mean the old token remains valid. After logout/login, new pages must obtain tokens for the new context; never submit an old POST carrying a pre-logout token expecting it to succeed.

### 5.4. CSRF 403 Differs from Role 403

A valid CSRF token only satisfies one anti-forgery check. It **grants no permission** to save. In this example, a `ROLE_VIEWER` user can pass CSRF and still be rejected at `POST /forms/commit` because `ROLE_EDITOR` is required.

Never write a frontend error handler that fetches a new token and retries every 403 response; that creates useless loops or masks authorization failures. Distinguish CSRF exceptions/responses from authorization denials, and avoid replaying transactions with uncertain outcomes.

### 5.5. Result GETs Must Have Zero Side Effects

PRG prevents duplicate submission only if `GET /forms/done` **neither saves nor deletes**. Never move saving from POST to GET just to make redirects easier. Write operations must go through proper unsafe methods with matching CSRF and authorization checks.


## 6. MockMvc: Testing Every Branch Instead of Only One Happy Path

Add `spring-security-test` to use `csrf()`, `csrf().useInvalidToken()`, and `user(...)`. The examples below assume `FormSecurityConfig`, `FormFlowController`, `DemoSubmissionStore`, and the three Thymeleaf templates from Section 4 exist in the application context.

### 6.1. Form, Validation, and PRG Test Suite

```java
import static org.hamcrest.Matchers.containsString;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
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
class FormNavigationCsrfTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    DemoSubmissionStore store;

    @Test
    void getEditFormRendersCsrf() throws Exception {
        mvc.perform(get("/forms/edit")
                        .with(user("editor").roles("EDITOR")))
                .andExpect(status().isOk())
                .andExpect(view().name("forms/edit"))
                .andExpect(content().string(
                        containsString("name=\"_csrf\"")));
    }

    @Test
    void previewWithEmptySummaryReturnsEditWithCsrf() throws Exception {
        int before = store.count();

        mvc.perform(post("/forms/preview")
                        .with(user("editor").roles("EDITOR"))
                        .with(csrf())
                        .param("summary", ""))
                .andExpect(status().isOk())
                .andExpect(view().name("forms/edit"))
                .andExpect(content().string(
                        containsString("Please enter content")))
                .andExpect(content().string(
                        containsString("name=\"_csrf\"")));

        assertEquals(before, store.count());
    }

    @Test
    void previewValidRendersSecondPostFormWithCsrf() throws Exception {
        int before = store.count();

        mvc.perform(post("/forms/preview")
                        .with(user("editor").roles("EDITOR"))
                        .with(csrf())
                        .param("summary", "Valid note"))
                .andExpect(status().isOk())
                .andExpect(view().name("forms/preview"))
                .andExpect(content().string(
                        containsString("action=\"/forms/commit\"")))
                .andExpect(content().string(
                        containsString("name=\"_csrf\"")));

        // Preview does not persist data.
        assertEquals(before, store.count());
    }

    @Test
    void confirmWithValidCsrfUses303ToGet() throws Exception {
        int before = store.count();

        mvc.perform(post("/forms/commit")
                        .with(user("editor").roles("EDITOR"))
                        .with(csrf())
                        .param("summary", "Valid content"))
                .andExpect(status().isSeeOther())
                .andExpect(header().string("Location", "/forms/done"));

        assertEquals(before + 1, store.count());

        mvc.perform(get("/forms/done")
                        .with(user("editor").roles("EDITOR")))
                .andExpect(status().isOk())
                .andExpect(view().name("forms/done"));

        // GET after 303 must not trigger another save.
        assertEquals(before + 1, store.count());
    }
}
```

The first test verifies **rendered HTML** includes the CSRF field. The preview and validation-error tests confirm the form rendered in the next step still carries a token. The confirm test checks **303 + Location** and measures side effects, then executes an **independent GET** to prove PRG does not save twice.

Points to note:

- MockMvc **does not automatically follow 303 to GET**. Explicitly issue `mvc.perform(get(...))` to test the follow-up request.
- `csrf()` in Spring Security Test injects a valid token into the test request; it **does not verify that the real form rendered the token**. Separate HTML assertions are necessary.
- `DemoSubmissionStore` is a singleton bean and retains its count across tests; compare **before/after** rather than assuming the count starts at 0. If tests run in parallel, isolate state or use project-standard service mocks/spies.
- Preview tests check Thymeleaf escaping of `summary`; the service must still revalidate at commit time since hidden inputs can be altered.

### 6.2. CSRF Failure Branches: Never Reach Controller, Never Save

Add the following methods to `FormNavigationCsrfTests`:

```java
@Test
void previewWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/forms/preview")
                    .with(user("editor").roles("EDITOR"))
                    .param("summary", "Content"))
            .andExpect(status().isForbidden());
}

@Test
void confirmWithoutCsrfCannotSave() throws Exception {
    int before = store.count();

    mvc.perform(post("/forms/commit")
                    .with(user("editor").roles("EDITOR"))
                    .param("summary", "Content"))
            .andExpect(status().isForbidden());

    assertEquals(before, store.count());
}

@Test
void confirmWithInvalidCsrfCannotSave() throws Exception {
    int before = store.count();

    mvc.perform(post("/forms/commit")
                    .with(user("editor").roles("EDITOR"))
                    .with(csrf().useInvalidToken())
                    .param("summary", "Content"))
            .andExpect(status().isForbidden());

    assertEquals(before, store.count());
}
```

With default settings, missing/invalid CSRF tokens are rejected with 403. If the app customizes `AccessDeniedHandler`, `InvalidSessionStrategy`, or multiple filter chains, body/redirects may differ; still verify rejected requests **produce no side effects**.

Never use `csrf().useInvalidToken()` to "fully simulate session expiration"; it only exercises the invalid-token branch. Real session testing requires separate tests for sessions/authentication, token repositories, and cookies.

### 6.3. 403 Due to Missing Role Despite Valid CSRF

```java
@Test
void viewerHasValidCsrfButCannotCommit() throws Exception {
    int before = store.count();

    mvc.perform(post("/forms/commit")
                    .with(user("viewer").roles("VIEWER"))
                    .with(csrf())
                    .param("summary", "Not permitted to save"))
            .andExpect(status().isForbidden());

    assertEquals(before, store.count());
}
```

This test separates:

- **CSRF 403:** invalid or missing token.
- **Authorization 403:** valid token, yet principal lacks the required role.

Never write UI code that fetches a new token and retries on every 403; that causes pointless loops or hides authorization bugs.

### 6.4. Wrong Method Branch: GET Must Not Run Write Logic

```java
@Test
void commitDoesNotHaveGetHandler() throws Exception {
    int before = store.count();

    mvc.perform(get("/forms/commit")
                    .with(user("editor").roles("EDITOR")))
            .andExpect(status().isMethodNotAllowed());

    assertEquals(before, store.count());
}
```

This test verifies the app only exposes `@PostMapping("/commit")` and rejects GET attempts to trigger side effects. Depending on MVC config, a method mismatch normally returns **405 Method Not Allowed**; in some apps, security or another route may reject earlier. Never turn a POST command into GET just to dodge CSRF.

### 6.5. MockMvc Coverage Matrix

| Branch | Data / Principal | Minimum Assertions | Side-Effect Assertion |
| --- | --- | --- | --- |
| GET edit | EDITOR | 200, edit template, has token | No save |
| Valid POST preview | EDITOR + CSRF | 200, preview template, has commit form + token | No save |
| Empty POST preview | EDITOR + CSRF | 200, edit template + error + token | No save |
| POST preview missing token | EDITOR, no CSRF | 403 | No save |
| POST commit missing token | EDITOR, no CSRF | 403 | No save |
| POST commit wrong token | EDITOR + invalid CSRF | 403 | No save |
| POST commit missing role | VIEWER + valid CSRF | 403 | No save |
| Valid POST commit | EDITOR + valid CSRF | 303, GET Location | Increments by exactly 1 |
| GET done after 303 | EDITOR | 200 | Does not increment further |
| GET commit | EDITOR | 405 in this example | No save |

Tests checking status alone without checking side effects can miss bugs in services or custom filter chains. With real persistence, verify created/updated row counts or controlled service mocks; never rely on an in-memory counter as business logic.

## 7. Testing Navigation Through Login and SavedRequest

### 7.1. Unauthenticated User Opening a Protected GET

Under default form-login configuration:

```text
GET /forms/edit
    └── unauthenticated
         → 302 Location: /login

GET /login
    └── Spring Security renders login form with CSRF token

POST /login (username + password + CSRF token)
    └── valid authentication
         → 302 to previously requested GET URL (if SavedRequest applies)

GET /forms/edit
    └── fresh HTML contains CSRF token for authenticated context
```

Key check: `POST /login` is **also an unsafe method**, so CSRF must be checked. Spring Security's `CsrfAuthenticationStrategy` may clear the old token during authentication; after login, the form is re-fetched via GET and receives an appropriate token.

### 7.2. MockMvc Tests for Login Missing Token and Valid Login

```java
@Test
void loginWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/login")
                    .param("username", "editor")
                    .param("password", "demo-pass"))
            .andExpect(status().isForbidden());
}

@Test
void validLoginWithCsrfRedirects() throws Exception {
    mvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "editor")
                    .param("password", "demo-pass"))
            .andExpect(status().is3xxRedirection());
}
```

Because Section 4 configures `editor/demo-pass`, login tests authenticate against the demo's actual `UserDetailsService`. **Never use demo passwords in production**, and never print real passwords in test outputs.

### 7.3. Testing Redirect to SavedRequest GET with the Same Session

To verify the full flow, keep the same `MockHttpSession` from the unauthenticated GET through the POST login:

```java
import static org.hamcrest.Matchers.containsString;
import org.springframework.mock.web.MockHttpSession;

@Test
void loginReturnsToOriginallyRequestedGet() throws Exception {
    MockHttpSession session = new MockHttpSession();

    mvc.perform(get("/forms/edit").session(session))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                    "Location", containsString("/login")));

    mvc.perform(post("/login")
                    .session(session)
                    .with(csrf())
                    .param("username", "editor")
                    .param("password", "demo-pass"))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                    "Location", containsString("/forms/edit")));

    // Post-login session must be preserved to access the form.
    mvc.perform(get("/forms/edit").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    containsString("name=\"_csrf\"")));
}
```

This assumes the default `SavedRequestAwareAuthenticationSuccessHandler` without `alwaysUseDefaultTargetUrl=true`. `Location` may be absolute or relative depending on redirect strategy, so the test uses `containsString` rather than hardcoding scheme/host.

This test verifies **redirecting back to GET after login**, not that Spring Security automatically resends the body of an unauthenticated POST. For workflows with long user input, use safe drafts and ask for confirmation rather than silently replaying old requests.

### 7.4. Request Cache, Sessions, and Fragile Assumptions

The following changes can make saved-request tests fail even while CSRF works fine:

- The app configures `defaultSuccessUrl(..., true)`, always redirecting to a fixed path.
- The app uses a custom authentication success handler.
- `RequestCache` is disabled or uses a different matcher.
- The session cookie is dropped, the session times out, or domain/path mismatches behind a reverse proxy.
- The endpoint switches to API 401 authentication instead of 302 form login.

Therefore, test **the navigation contract your application actually chose** instead of assuming one default URL across every project.

## 8. Testing Logout and Session Changes

### 8.1. Default Logout Requires POST When CSRF Is Enabled

The logout form in the edit template uses `method="post"` and `th:action="@{/logout}"`. Never replace it with a `GET /logout` link to "simplify" logout while keeping default CSRF; GET may only show a confirmation page or behave differently per configuration.

Tests:

```java
@Test
void logoutWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/logout")
                    .with(user("editor").roles("EDITOR")))
            .andExpect(status().isForbidden());
}

@Test
void logoutWithCsrfRedirectsToLogin() throws Exception {
    mvc.perform(post("/logout")
                    .with(user("editor").roles("EDITOR"))
                    .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                    "Location", containsString("/login?logout")));
}
```

With default settings, Spring Security normally redirects to `/login?logout` after logout succeeds. If the app customizes `logoutSuccessUrl` or returns 204/JSON, update assertions to match the real contract; **CSRF on logout must still be tested whenever policy requires it**.

### 8.2. Tokens from an Old Session Must Be Rejected in a New Session

The following test simulates a **session change** without waiting 15 minutes on a clock:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void oldSessionTokenCannotBeUsedForCommitInNewSession()
        throws Exception {
    MvcResult first = mvc.perform(get("/forms/edit")
                    .with(user("editor").roles("EDITOR")))
            .andExpect(status().isOk())
            .andReturn();

    CsrfToken old = (CsrfToken) first.getRequest()
            .getAttribute(CsrfToken.class.getName());

    assertNotNull(old);
    int before = store.count();

    mvc.perform(post("/forms/commit")
                    .session(new MockHttpSession())
                    .with(user("editor").roles("EDITOR"))
                    .param(old.getParameterName(), old.getToken())
                    .param("summary", "Old data"))
            .andExpect(status().isForbidden());

    assertEquals(before, store.count());
}
```

This test applies to the **default `HttpSession`-backed CSRF repository**. `.with(user(...))` intentionally supplies a valid principal on the new request to isolate **CSRF** from unauthenticated errors. If the app uses `CookieCsrfTokenRepository` or a custom setup, adjust verification to match that repository and request handler.

It **does not fully simulate** servlet container idle timeouts, session ID rotation on login, logout filter cleanup, or browser bfcache. To test those paths, use integration tests with real cookies/sessions.

### 8.3. Session Errors and CSRF Errors Can Return Different Responses

When submitting from an old tab, you may encounter:

| Symptom | Primary Hypothesis | What to Verify |
| --- | --- | --- |
| 403 | Invalid/missing token, or authorization | Check exception type/filter logs; never claim timeout from status alone. |
| 302 to login | Authentication expired; entry point redirects | Cookies/session, request cache, and login route. |
| 302 to session-expired page | Custom `InvalidSessionStrategy` active | Session handling config and old cookie ID. |
| 401 JSON | API-oriented app instead of form login | Response contract; never auto-replay POST. |
| 409 | Draft/business version changed | Handle optimistic locking; a new token does not fix stale versions. |

**Never disable CSRF** just to accept POSTs from old tabs. The right approach is bringing users to a fresh form/token, restoring data per policy, and having them confirm before sending write commands.

## 9. Testing in a Browser with Real Cookies

MockMvc is effective for controller/filter logic, yet does not fully replicate browser history, bfcache, cookie policies, proxies, CORS, or browser redirect handling. Run at least one end-to-end verification pass using DevTools or an HTTP client.

### 9.1. Network Verification Script

1. Open DevTools Network, enable Preserve log if helpful, and log into the test app.
2. `GET /forms/edit`; verify rendered HTML has hidden CSRF inputs in **both the preview form and the logout form**.
3. `POST /forms/preview` with valid text: response 200, preview HTML includes **the confirmation form and token**.
4. `POST /forms/preview` with empty text via HTTP client/test: response includes validation error and token (browser `required` may block empty form submission before hitting the server).
5. `POST /forms/commit`: response 303 + `Location: /forms/done`; browser follows with GET, and refreshing the done page does not create another record.
6. Omit the token or supply a wrong token: receive 403 and saved count does not increase.
7. Log out in tab B, then submit from tab A: observe 403/redirect per configuration; log back in and GET a fresh form.
8. Test with an insufficient-role user holding a valid token: 403 authorization, no data saved.
9. Send `GET /forms/commit`: no save action runs, appropriate routing response returned.
10. If using a JavaScript frontend, verify a post-redirect login page is never mistaken for a successful save.

### 9.2. Preserving Data When Navigation Fails

For long forms or multi-step wizards, **redirects can wipe typed user input** if there is no backup plan. Suitable options:

- **Server-side drafts** keyed by user/draft ID with ownership, versioning, and TTL; reload via GET after login.
- Non-sensitive input can be temporarily backed up in `sessionStorage` if policy permits; XSS can read Web Storage, so never store passwords, tokens, or sensitive data.
- Validation failures return the same view with previously entered values plus a framework-rendered token for the current request.
- When pressing Back, verify token/session before issuing a new POST; bfcache holding HTML does not prove the session is alive.

Never put full textareas, passwords, or CSRF tokens into query strings just to preserve data across redirects. For high-impact requests, also verify **idempotency** before retrying after a network error, because a lost response does not prove the server never processed the request.


## 10. JavaScript fetch: Redirects Can Mislead the UI into Thinking It Succeeded

With traditional HTML forms, browsers handle 303 by navigating to the result GET. With JavaScript `fetch`, browsers **follow redirects internally inside `fetch`** by default and hand JavaScript only the final response.

Example of a POST redirected to login because the user is no longer authenticated:

```text
fetch POST /api/forms/commit
    → 302 Location: /login
    → fetch automatically GETs /login
    → final response: HTTP 200, Content-Type: text/html

If code only checks response.ok:
    "200" → mistakenly assumed save succeeded.
```

This is a severe UX and logic bug. Never treat a 200 login HTML response after redirect as confirmation that the backend persisted data.

### 10.1. For APIs, Prefer Explicit Responses

A frontend-facing API should return:

- **2xx JSON / 204** when business logic succeeded (with ID/status if needed).
- **401 JSON** when authentication expired, if the API uses a dedicated entry point.
- **403 JSON** when CSRF/authorization denies the request, with a distinct error code where distinguishable.
- **409** when a draft version changed.
- **5xx / network error** when outcome is uncertain; check idempotency before retrying.

Against PRG HTML endpoints from Section 4, `fetch` can still be used, provided it checks redirects and target URLs rather than treating a final 200 as the POST result.

### 10.2. Safer Redirect Detection Pattern

```javascript
async function submitWithFetch(form) {
    const statusNode = document.getElementById("saveStatus");

    try {
        const response = await fetch(form.action, {
            method: "POST",
            credentials: "same-origin",
            body: new FormData(form)
        });

        if (response.redirected) {
            const finalUrl = new URL(response.url);
            const trusted = finalUrl.origin === location.origin;

            if (!trusted) {
                statusNode.textContent =
                    "Redirected to an unexpected origin; save not confirmed.";
                return;
            }

            if (finalUrl.pathname === "/login") {
                statusNode.textContent =
                    "Please log in again before submitting.";
                return;
            }

            if (finalUrl.pathname === "/forms/done") {
                // Only navigate when the expected app flow is recognized.
                location.assign(finalUrl.href);
                return;
            }

            statusNode.textContent =
                "Unexpected redirect; please verify status.";
            return;
        }

        if (response.status === 401 || response.status === 403) {
            statusNode.textContent =
                "Could not save. Check your session and permissions.";
            return;
        }

        if (!response.ok) {
            statusNode.textContent =
                "Unable to complete operation: HTTP " + response.status;
            return;
        }

        statusNode.textContent =
            "Server responded; verify format and business status.";
    } catch {
        statusNode.textContent =
            "Connection lost. Unknown whether the request was processed.";
    }
}
```

This illustrates **same-origin redirect handling** and is not sufficient by itself to prove business persistence succeeded. Real APIs should return confirmed IDs/statuses; for side-effecting requests, relying solely on the final URL after a redirect is insufficient in many architectures.

`FormData(form)` must contain the Thymeleaf-rendered hidden CSRF input. Never disable CSRF because `fetch` gets 403; fix the token/session flow properly. **Never manually set `Content-Type` for multipart `FormData`** if the form contains files.

## 11. WebFlux/Reactive Approach

Spring WebFlux does not use Servlet's `CsrfFilter` or `HttpSessionCsrfTokenRepository`. Spring Security Reactive uses `CsrfWebFilter`, a `WebSession`-backed default repository, and typically exposes `Mono<CsrfToken>` on `ServerWebExchange`. Still, **GET/POST/303 navigation and protecting unsafe methods remain unchanged in principle**.

### 11.1. Protecting the Commit Branch in WebFlux

Separate WebFlux application example using `spring-boot-starter-webflux`, `spring-boot-starter-security`, and `spring-security-test`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveFlowSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.POST, "/flow/commit")
                            .hasRole("EDITOR")
                        .pathMatchers("/flow/**").authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This is a **replacement configuration for a WebFlux application**; do not place it alongside Servlet's `FormSecurityConfig` in one runnable sample.

### 11.2. Controller Returning 303 After the Publisher Completes

```java
import java.net.URI;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@Service
class ReactiveDemoStore {
    private final AtomicInteger committed = new AtomicInteger();

    Mono<Void> save(String summary) {
        return Mono.fromRunnable(() -> committed.incrementAndGet())
                .then();
    }

    int count() {
        return committed.get();
    }
}

@RestController
@RequestMapping("/flow")
public class ReactiveFlowController {

    public record SubmitBody(String summary) {}

    private final ReactiveDemoStore store;

    public ReactiveFlowController(ReactiveDemoStore store) {
        this.store = store;
    }

    @GetMapping("/edit")
    Mono<String> edit() {
        return Mono.just("Input page (demo)");
    }

    @PostMapping("/commit")
    Mono<ResponseEntity<Void>> commit(@RequestBody SubmitBody input) {
        if (input.summary() == null || input.summary().isBlank()) {
            return Mono.error(new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Missing content"));
        }

        ResponseEntity<Void> redirect = ResponseEntity
                .status(HttpStatus.SEE_OTHER)
                .location(URI.create("/flow/done"))
                .build();

        return store.save(input.summary()).thenReturn(redirect);
    }

    @GetMapping("/done")
    Mono<String> done() {
        return Mono.just("Processed (demo)");
    }
}
```

The service only counts calls to observe side effects, without storing real data. `Mono.fromRunnable` creates a tiny synchronous task upon subscription; real apps must use reactive I/O and transactions against databases/storage without blocking the Reactor event loop.

`thenReturn(...)` returns 303 only after `save` completes. This is a critical **Reactive** point: never emit a "success" response before the publisher representing the business operation finishes.

### 11.3. WebTestClient for Success and CSRF Failure Branches

Assuming `webTestClient` is bound to the WebFlux application context with Spring Security:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

import org.springframework.http.MediaType;

// Missing token: must reject and avoid invoking store.
int before = store.count();

webTestClient.mutateWith(mockUser("editor").roles("EDITOR"))
        .post()
        .uri("/flow/commit")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new ReactiveFlowController.SubmitBody("Content"))
        .exchange()
        .expectStatus().isForbidden();

assertEquals(before, store.count());

// Valid token but insufficient role: still rejected by authorization.
webTestClient.mutateWith(mockUser("viewer").roles("VIEWER"))
        .mutateWith(csrf())
        .post()
        .uri("/flow/commit")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new ReactiveFlowController.SubmitBody("Content"))
        .exchange()
        .expectStatus().isForbidden();

assertEquals(before, store.count());

// Valid token + role: commit and redirect 303.
webTestClient.mutateWith(mockUser("editor").roles("EDITOR"))
        .mutateWith(csrf())
        .post()
        .uri("/flow/commit")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new ReactiveFlowController.SubmitBody("Content"))
        .exchange()
        .expectStatus().isSeeOther()
        .expectHeader().valueEquals("Location", "/flow/done");

assertEquals(before + 1, store.count());
```

This is an **illustrative test method snippet**: in a real test class, declare/inject `webTestClient` and `store`, add JUnit annotations, and ensure the client is wired with WebFlux Spring Security (such as `springSecurity()` setup or appropriate Boot auto-configuration).

### 11.4. Additional Reactive Cases to Cover

A real WebFlux test suite should cover:

- `GET /flow/edit` with an authenticated user: 200.
- `POST` commit without a token: 403; no side effects.
- `POST` with an invalid CSRF token: 403; no side effects.
- `POST` with a valid token but missing role: 403; no side effects.
- Valid `POST`: 303 + Location; `GET /flow/done` is a separate request causing no extra side effects.
- `POST` after logout/`WebSession` timeout: verify token/session per actual repository and entry point.
- Reactive HTML forms if present: verify **the token is actually rendered** from `Mono<CsrfToken>`; the `csrf()` mutator alone does not prove the template works.

Never cast `Mono<CsrfToken>` to `CsrfToken` or call `block()` in handlers; resolve the publisher asynchronously along the application's view/rendering pipeline.

## 12. Navigation Branch Diagnostic Table

| Symptom | Reason Worth Checking | Fix / Test |
| --- | --- | --- |
| POST preview succeeds, yet POST confirm returns 403 | Preview form lacks hidden CSRF token, stale token, or mismatched session cookie | Inspect preview HTML after POST; confirm the commit form has the right token. |
| Validation error re-renders form, next submit gets 403 | Controller returned error view without rendering the token | Check `th:action`, CSRF request attribute, and rendered HTML. |
| POST commit returns 403 despite having a token | User lacks `ROLE_EDITOR` or CSRF is actually invalid | Distinguish CSRF vs. authorization exceptions and measure side effects. |
| Login succeeds, yet does not return to initial GET | Customized `RequestCache` or success handler | Test `SavedRequest` and actual `defaultSuccessUrl` config. |
| POST login missing CSRF returns 403 | Expected default CSRF policy | Render the login form token and send proper POST; never ignore the route carelessly. |
| POST logout missing CSRF returns 403 | Logout is an unsafe request | Render a token for the POST logout form; test logout with invalid token. |
| GET done page triggers a second save | Side effect placed wrongly in GET or broken controller redirect | Move side effects to POST; keep GET read-only. |
| Refreshing after 307 replays the POST | 307 preserves method and body | Use 303 for PRG when wanting GET after POST. |
| `fetch` reports 200, yet response contains login HTML | `fetch` followed a 302 redirect | Check `response.redirected`, URL, `Content-Type`; APIs should return 401 JSON. |
| User submits form after timeout and gets 403 | Stale session/token or lost authentication | Log back in, GET fresh form/token, and safely restore draft. |
| MockMvc `with(csrf())` passes, yet browser form fails | View did not insert the hidden token | Write GET/HTML tests, not just mutator tests. |
| `VIEWER` role still manages to commit | Wrong/overly broad authorization matcher | Test valid token + `VIEWER` role and verify side effects. |
| POST redirects to an external website | `Location` built from untrusted input | Allowlist redirect targets to prevent open redirects and data leaks. |
| MockMvc passes, yet browser behaves differently | `SameSite`/`Secure` cookies, proxy, CORS, bfcache, redirects | Run integration/browser tests with real cookies and environment. |

### 12.1. When Are More Than Basic Tests Needed?

- **Multi-step wizards:** every POST navigates to the next step's GET, each new step form carries a CSRF token, and drafts/versions stay consistent.
- **Two tabs:** one tab logs out/in or edits the draft; the other tab's POST must not silently reuse stale state.
- **Multipart uploads:** tokens may be in the body or a header; multipart parsing and security filter ordering must be tested on a real server.
- **Method override:** HTML form POST with `_method=DELETE`; test that security sees effective DELETE and CSRF still protects it.
- **SPAs:** test network redirects and API responses, never treating 200 login HTML as success.
- **Reverse proxies:** verify scheme/host/context path in `Location`, cookies, and HTTPS/HSTS to prevent redirect loops or lost sessions.

These extensions fit the overall scope of `SPRING_SECURITY_HTTP_PROTECTION`: CORS, headers, CSP/HSTS, HTTP firewall, and sessions can all affect a request's path, yet **never replace** testing CSRF on every unsafe method.

## 13. End-of-Lesson Exercise

**Scenario:** An app has a multi-step form. Users can preview, edit, confirm save, re-log in mid-flow, or log out in another tab. Security requires `ROLE_EDITOR` to commit and default CSRF on state-changing requests.

Carry out:

1. Build the flow `GET /forms/edit → POST /forms/preview → POST /forms/commit → 303 GET /forms/done`.
2. Write tests for GET edit and valid POST preview, checking rendered HTML to confirm **each form** contains a CSRF token.
3. Add a preview validation-error branch and confirm the re-rendered form still contains a token so the user can edit and resubmit.
4. Test POST commit with missing/invalid CSRF and with a valid token + `ROLE_VIEWER`, verifying **the save count does not increase**.
5. Test a valid commit incrementing the save count by exactly one and returning 303 + Location. Verify GET done after redirect does not increment the count.
6. Test that GET commit does not invoke the write controller.
7. Test unauthenticated protected GET redirecting to login; POST login missing token being rejected; and valid-token login redirecting to the configured GET `SavedRequest`.
8. Test POST logout with missing/invalid token and valid POST logout per your actual logout success handler.
9. Simulate an old-session token sent in a new session, confirming no save occurs; distinguish this test from a real container idle timeout.
10. Use DevTools to inspect 302/303 and cookies; verify `fetch` never mistakes a redirected login HTML page for a successful save.
11. Add tests for role/ownership, session timeout, bfcache, multipart upload, or `_method=DELETE` if your app includes those branches.
12. For WebFlux, write `WebTestClient` tests for GET/POST/303 and `SecurityMockServerConfigurers.csrf()`.

**Completion criteria:** All write branches execute only when the request has valid authentication, authorization, and CSRF; every rejected branch causes zero side effects; post-POST redirects open a **result GET**; and forms rendered on error or follow-up branches always carry an appropriate CSRF token.

## References

- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): request handlers, token repositories, login/logout, and CSRF lifecycle.
- [Spring Security Reference — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()`, `useInvalidToken()`.
- [Spring Security Reference — MockMvc Form Login](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): testing authentication.
- [Spring Security Reference — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session timeouts and invalid sessions.
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `WebSession`, and tokens in Reactive.
- [Spring Security Reference — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `WebTestClient` + `SecurityMockServerConfigurers.csrf()`.
- [Spring Framework Reference — Redirect Attributes](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/redirecting-passing-data.html): post-controller navigation, redirect attributes, and flash attributes.
- [MDN — HTTP 303 See Other](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/303): switching POST to GET for results.
- [MDN — HTTP 307 Temporary Redirect](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/307): preserving method and body across redirects.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens, unsafe methods, and browser flow controls.
