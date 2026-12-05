# Multi-Step Forms, Back Navigation, and Resubmitting Old Pages

In the `SPRING_SECURITY_HTTP_PROTECTION` module, protecting multi-step forms (*wizards*) requires coordinating **CSRF**, session management, and business state. Users may move from an input step to a confirmation step, press **Back**, open the same form in multiple tabs, or resubmit an old request after logging in, logging out, or letting their session expire. These scenarios are often misdiagnosed as "CSRF token expired," even when the real cause is modified draft data or an already completed operation.

This lesson belongs to the **CSRF and Forms** chapter, focusing on Spring Security on **Servlet/Spring MVC**, then comparing the approach on **Reactive/WebFlux**. The goal is to ensure requests come from a legitimate origin, each step acts only on valid state, and actions such as creating orders, registering, or making payments are not executed multiple times unintentionally.

## 1. What Can Learners Do After This Lesson?

- Explain the difference between a **CSRF token**, a **draft identifier**, a **data version number**, and an **idempotency key**.
- Design a GET/POST/Redirect/GET (PRG) flow for multi-step forms and know how to apply the token in each POST form.
- Analyze cases involving Back navigation, page refresh, multiple tabs, request resubmission, and revisiting HTML with an old token.
- Distinguish **403 due to CSRF** from **409 due to a stale draft version**, authentication errors, and expired sessions.
- Build a controller, Thymeleaf templates, Spring Security configuration, and MockMvc tests for a sample wizard.
- Describe strategies for handling session timeouts, mid-flow login/logout, and Reactive implementations.
- Choose appropriate measures to prevent duplicate business submissions without confusing that goal with CSRF protection.

## 2. Four Concepts to Keep Separate

Suppose an order form has three steps: **Contact Address → Delivery Address → Confirm**. A user leaves an old tab open for an hour and then submits it. At least four distinct issues can arise:

| Mechanism | Security/Correctness Question | Typical Value Sent | Consequence When Invalid |
| --- | --- | --- | --- |
| **CSRF token** | Does the state-changing request carry a valid token for the current security context? | Hidden field `_csrf` or configured header | Spring Security typically returns **403 Forbidden** before reaching the controller. |
| **Draft ID** | Which draft does this request belong to? | `draftId` | The server can return **409 Conflict** if the draft differs from the one in the session. |
| **Version / current step** | Is the user submitting data based on the latest state? | `version`, sometimes with step code | The server can reject or ask to reload the page, e.g., **409 Conflict**. |
| **Idempotency key** | Has this order-creation/payment command already been processed? | `operationId` / deduplication key | The server returns the existing result or guarantees the business operation does not execute twice. |

**A CSRF token does not replace an idempotency key.** Two consecutive POSTs with the same valid CSRF token can still create two orders if the application does not guard against duplicate execution. Conversely, a request carrying an unused idempotency key must still pass CSRF if it falls under CSRF protection.

**Version is not a secret.** A user can edit hidden inputs in DevTools, so the server must compare the version against server-stored state. Never rely solely on the browser-supplied `version` value to make decisions.

A CSRF token is also **not necessarily a single-use token per step**. With Servlet's default repository, the expected token is stored in the session; it can be used across multiple steps as long as the session remains valid. Spring Security 6 masks the token when exposing it to pages by default to mitigate BREACH; the string rendered across two GET requests may differ even though the underlying token stored in the session remains the same.

## 3. HTTP Flow Model for a Wizard

### 3.1. Each Step Needs GET to Read State and POST to Write State

A sound flow:

```mermaid
flowchart TD
    A["GET /wizard/start: show Start button"] --> B["POST /wizard/start: create draft"]
    B --> C["303/302 Redirect → GET /wizard/step-1"]
    C --> D["POST /wizard/step-1: CSRF + draftId + version + email"]
    D --> E["Redirect → GET /wizard/step-2"]
    E --> F["POST /wizard/step-2: CSRF + draftId + version + address"]
    F --> G["Redirect → GET /wizard/review"]
    G --> H["POST /wizard/confirm: CSRF + draftId + version"]
    H --> I["Create result once by operationId"]
    I --> J["Redirect → GET /wizard/success"]
```

In this flow, only **POST** creates or updates business state. GET is used to view state, determine the appropriate step, and redirect if the user is no longer on that step. Never create orders, delete data, or silently reset a draft when the browser loads a GET page.

Every POST form requires a valid CSRF token, including the "Start" button if it **creates a draft on the server**. In Spring MVC + Thymeleaf, `th:action` integrates with `RequestDataValueProcessor` to automatically add the hidden CSRF field when properly configured.

### 3.2. How Does PRG (Post/Redirect/Get) Help?

If a controller returns HTML directly after a successful POST, refreshing the page can trigger the browser's **Confirm Form Resubmission** dialog and accidentally resend the POST. With **Post/Redirect/Get**, the POST writes state and returns a redirect to a GET URL; the browser then lands on a GET page, so a normal refresh only repeats the GET.

Example:

```text
POST /wizard/step-1
  → 302 Location: /wizard/step-2
GET /wizard/step-2
  → 200 HTML with step 2 form and current CSRF token

F5 on step 2 → GET /wizard/step-2 (does not repeat step 1 POST)
```

In HTTP, **303 See Other** explicitly expresses transitioning to GET after POST; Spring MVC's `return "redirect:/..."` typically produces an appropriate redirect per framework configuration. PRG **reduces accidental resubmission on refresh**, but **does not guarantee idempotency** against double clicks, multiple tabs, or client/proxy retries.

### 3.3. Behavior Matrix

| What Does the User Do? | Needs CSRF? | Additional Checks |
| --- | --- | --- |
| Reopen step 1 via Back (GET) | GET does not require CSRF by default | Verify draft and valid step; optionally display current data. |
| Resubmit step 1 from old HTML (POST) | Yes | Check draft ID, version, and back-navigation rules. |
| Refresh a GET page after redirect | No | Re-read latest state without mutating data. |
| Directly refresh/retry a POST | Yes | Check version; final action needs idempotency. |
| Submit form after session expires | Yes | Usually blocked by CSRF because the matching token is gone; draft data may also be lost. |
| Open two tabs of the same wizard and edit in both | Yes for each POST | Needs version/concurrency control, not just CSRF validation. |
| Resubmit order confirmation after success | Yes | Business layer must prevent duplicate order creation. |

## 4. CSRF Token Lifecycle When Going Back to Old Pages

### 4.1. Why Can an Old Token *Still Be Valid*?

Consider a single session:

```text
GET step 1 → form contains CSRF A → POST step 1 succeeds
GET step 2 → form contains CSRF B → POST step 2 succeeds
Back to step 1 HTML → POST with CSRF A
```

In standard Spring Security Servlet, strings `A` and `B` may differ due to token masking, **not necessarily because the token repository rotated the token**. As long as the session and expected token remain intact, the CSRF filter may still accept `A`. In that case, **the draft's version / state** must decide whether a POST from an older step is allowed to modify data.

Distinguish two layers:

1. **CSRF layer:** "Does the request carry a valid token?" If not, return **403** by default.
2. **Business/state layer:** "Is the data this request attempts to update still valid?" If not, return e.g. **409** and instruct the user to reload the current step.

Do not resolve wizard state bugs by configuring `csrf.disable()`. Those are two separate responsibilities.

### 4.2. When Does an Old CSRF Token Normally Become Invalid?

- The user **logs in successfully**: `CsrfAuthenticationStrategy` in default Servlet configuration may clear the old CSRF token to issue a new one.
- The user **logs out**: `CsrfLogoutHandler` may clear the token; logout also commonly changes or invalidates the session.
- **The session expires, is deleted, or changes context:** the token bound to the old session no longer matches.
- The application changes `CsrfTokenRepository`, handler, cookie/session, or security configuration between requests.
- The browser sends a POST **without the matching session cookie** or with a token obtained from another session.

There is no universal rule in Spring Security that "every CSRF token expires after 5 minutes by default." With a session repository, lifetime is tied to the session lifecycle and application policy. Nor should you assume pressing Back always invalidates a token.

### 4.3. Back/Forward Cache and Cached HTML

Browsers may restore pages from history or the **back/forward cache (bfcache)** without issuing a new GET. When that happens, the hidden CSRF token, `draftId`, `version`, and displayed input fields may be a **snapshot of an earlier state**. Even if the CSRF token is still valid, the business data may already be stale.

For pages containing sensitive data, consider the `Cache-Control: no-store` header and verify the actual caching policy; Spring Security sets some default security cache headers, though custom config or proxies can alter them. Never assume a single header always disables bfcache across every browser. **The server layer must still validate state** on every POST.

When a view must reload upon restoration from bfcache, this can be used on appropriately designed pages:

```html
<script>
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
      window.location.reload();
    }
  });
</script>
```

This approach **discards unsaved form data**. Use it only when business requirements prioritize always rendering fresh data and clearly inform the user. For workflows permitting edits, validating version on the server and resolving conflicts on POST may be a better choice.

## 5. Spring MVC Example: Storing a Draft with ID and Version in Session

This illustrative example uses Spring Boot 3/Spring Security 6, Java 17+, Spring MVC, and Thymeleaf. The main goal is to show where the CSRF token and version check live; the example keeps drafts and results in memory for readability. In distributed applications or real order processing, use durable storage and transactions rather than relying solely on an in-memory session.

### 5.1. Filter Chain Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/wizard/**").permitAll()
                        .anyRequest().authenticated())
                .csrf(Customizer.withDefaults())
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
```

`permitAll()` on the wizard is **a simplification for this lab exercise**; real wizards handling user information or transactions should require login and check authorization. Even when allowing anonymous access, **POST is still CSRF-protected** because requests still pass through the security filter chain.

Include the corresponding dependencies: `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-thymeleaf`; for testing, use `spring-boot-starter-test` and `spring-security-test`.

### 5.2. Defining a Draft with Server-Side State

Create `SignupDraft.java`. Use an immutable `record` so each update produces a new draft and increments the version; a unique ID helps identify forms from previous wizard runs:

```java
import java.io.Serializable;
import java.util.UUID;

public record SignupDraft(
        String id,
        long version,
        String email,
        String address
) implements Serializable {

    public static SignupDraft fresh() {
        return new SignupDraft(UUID.randomUUID().toString(), 0L, null, null);
    }

    public SignupDraft withEmail(String newEmail) {
        // Changing step 1 may invalidate step 2 data.
        return new SignupDraft(id, version + 1, newEmail, null);
    }

    public SignupDraft withAddress(String newAddress) {
        return new SignupDraft(id, version + 1, email, newAddress);
    }
}
```

Any values coming from the browser are untrusted. Client-sent `draftId` and `version` are merely **claimed values**; the server must verify them against the `SignupDraft` stored in the session. Email and address inputs must also be validated, length-bounded, and checked against real business rules.

### 5.3. Controller Implementing the GET/POST/Redirect Flow

Create `SignupWizardController.java`:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.server.ResponseStatusException;

@Controller
@RequestMapping("/wizard")
public class SignupWizardController {
    private static final String KEY = "SIGNUP_DRAFT";

    private final DemoSubmissionService service;

    public SignupWizardController(DemoSubmissionService service) {
        this.service = service;
    }

    @GetMapping("/start")
    String startPage() {
        return "wizard/start";
    }

    @PostMapping("/start")
    String start(HttpSession session) {
        session.setAttribute(KEY, SignupDraft.fresh());
        return "redirect:/wizard/step-1";
    }

    @GetMapping("/step-1")
    String stepOne(HttpSession session, Model model) {
        SignupDraft draft = readDraft(session);
        if (draft == null) {
            return "redirect:/wizard/start";
        }
        model.addAttribute("draft", draft);
        return "wizard/step-1";
    }

    @PostMapping("/step-1")
    String saveStepOne(@RequestParam String draftId,
                       @RequestParam long version,
                       @RequestParam String email,
                       HttpSession session) {
        SignupDraft draft = requireCurrentDraft(session, draftId, version);
        if (email.isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Email must not be blank");
        }
        session.setAttribute(KEY, draft.withEmail(email.trim()));
        return "redirect:/wizard/step-2";
    }

    @GetMapping("/step-2")
    String stepTwo(HttpSession session, Model model) {
        SignupDraft draft = readDraft(session);
        if (draft == null) {
            return "redirect:/wizard/start";
        }
        if (draft.email() == null) {
            return "redirect:/wizard/step-1";
        }
        model.addAttribute("draft", draft);
        return "wizard/step-2";
    }

    @PostMapping("/step-2")
    String saveStepTwo(@RequestParam String draftId,
                       @RequestParam long version,
                       @RequestParam String address,
                       HttpSession session) {
        SignupDraft draft = requireCurrentDraft(session, draftId, version);
        if (draft.email() == null || address.isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Draft is incomplete");
        }
        session.setAttribute(KEY, draft.withAddress(address.trim()));
        return "redirect:/wizard/review";
    }

    @GetMapping("/review")
    String review(HttpSession session, Model model) {
        SignupDraft draft = readDraft(session);
        if (draft == null) {
            return "redirect:/wizard/start";
        }
        if (draft.email() == null || draft.address() == null) {
            return "redirect:/wizard/step-1";
        }
        model.addAttribute("draft", draft);
        return "wizard/review";
    }

    @PostMapping("/confirm")
    String confirm(@RequestParam String draftId,
                   @RequestParam long version,
                   HttpSession session) {
        SignupDraft draft = requireCurrentDraft(session, draftId, version);
        if (draft.email() == null || draft.address() == null) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "Draft is not finished");
        }

        service.createOnce(draft);
        session.removeAttribute(KEY);
        return "redirect:/wizard/success";
    }

    @GetMapping("/success")
    String success() {
        return "wizard/success";
    }

    private SignupDraft readDraft(HttpSession session) {
        return (SignupDraft) session.getAttribute(KEY);
    }

    private SignupDraft requireCurrentDraft(HttpSession session,
                                            String draftId,
                                            long version) {
        SignupDraft draft = readDraft(session);
        if (draft == null) {
            throw new ResponseStatusException(HttpStatus.GONE,
                    "Draft session has ended; reopen the wizard");
        }
        if (!draft.id().equals(draftId) || draft.version() != version) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "Page is stale; reload the current step");
        }
        return draft;
    }
}
```

**HTTP conventions in this example:**

- **403**: `CsrfFilter` rejects requests with missing/invalid tokens by default, so it may **never reach the controller**.
- **409**: the controller received the request past CSRF, but `draftId`/`version` does not match the server draft.
- **410**: the draft is no longer in the session when the controller runs, e.g., it has already finished.
- **302/redirect**: a valid POST was applied successfully and redirects to the GET of the next step.

These are response choices for the lab exercise. Spring Security **does not automatically validate `draftId` or `version`** and does not return 409/410 for an application's wizard by default.

To demonstrate preventing duplicate execution, create `DemoSubmissionService.java`:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Service;

@Service
public class DemoSubmissionService {
    private final Map<String, SignupDraft> completed =
            new ConcurrentHashMap<>();

    public void createOnce(SignupDraft draft) {
        // The wizard ID serves as the operation ID in the demo.
        completed.putIfAbsent(draft.id(), draft);
    }
}
```

This method only stores state in RAM to **illustrate** idempotency by `draft.id()`. It is **insufficient for real transactions**, because data is lost on restart, nodes do not share memory, and creating an order/payment must participate in the same transaction. In production, use a durable idempotency key, a database unique constraint, or a payment gateway's idempotency API and store the transaction result to return on retries.

**Concurrency limitation of this example:** Two parallel POSTs can both read the same version before the session finishes updating. In-memory `requireCurrentDraft` illustrates version checking for sequential requests; to stay safe under real contention, checking and incrementing the version must be **atomic** (database optimistic locking, compare-and-swap, or locking appropriate to your deployment). Do not treat having `long version` in HTML as a complete concurrency lock.

## 6. Rendering Four Thymeleaf Forms with CSRF Tokens

### 6.1. Start Form

File `templates/wizard/start.html` (body excerpt):

```html
<h1>Start Registration</h1>

<form th:action="@{/wizard/start}" method="post">
    <button type="submit">Create Draft</button>
</form>
```

Clicking this button creates a new draft via **POST**, so it must carry a CSRF token. With Thymeleaf/Spring Security properly integrated, `th:action` causes the hidden input to be added at render time; no manual `_csrf` field is needed.

### 6.2. Step 1: Enter Email

File `templates/wizard/step-1.html`:

```html
<h1>Step 1 — Contact Information</h1>

<form th:action="@{/wizard/step-1}" method="post">
    <input type="hidden" name="draftId" th:value="${draft.id()}">
    <input type="hidden" name="version" th:value="${draft.version()}">

    <label for="email">Email</label>
    <input id="email" type="email" name="email"
           th:value="${draft.email()}" required>

    <button type="submit">Continue</button>
</form>
```

When rendered to HTML, the form must contain **three distinct kinds of hidden data**:

```html
<form action="/wizard/step-1" method="post">
    <input type="hidden" name="draftId" value="server-draft-uuid">
    <input type="hidden" name="version" value="0">
    <input name="email" type="email" value="a@example.test">
    <button type="submit">Continue</button>
    <input type="hidden" name="_csrf" value="rendered-csrf-token">
</form>
```

In this example, `draftId` and `version` are supplied by the controller from the draft; `_csrf` is supplied by Spring Security and template integration. **All three must be validated for their respective responsibilities** when receiving the POST.

### 6.3. Step 2: Enter Address

File `templates/wizard/step-2.html`:

```html
<h1>Step 2 — Delivery Address</h1>

<form th:action="@{/wizard/step-2}" method="post">
    <input type="hidden" name="draftId" th:value="${draft.id()}">
    <input type="hidden" name="version" th:value="${draft.version()}">

    <label for="address">Address</label>
    <input id="address" name="address"
           th:value="${draft.address()}" required>

    <button type="submit">Continue</button>
</form>

<a th:href="@{/wizard/step-1}">Back to Step 1</a>
```

The **Back** link is a GET that **reads** step 1. If the user edits and resubmits step 1, the controller creates a new draft with an incremented version and clears the old address to avoid pairing unconfirmed step 2 data with updated contact details. That differs from using a GET link to automatically delete/modify data, which violates GET safety.

If the browser restores stale step 2 HTML with `version=1` after the draft has already advanced to `version=2`, the request may still pass CSRF, yet the controller returns **409**. That is the intended outcome to prevent a **lost update**.

### 6.4. Confirmation Step: The Complete Button Must Send a POST

File `templates/wizard/review.html`:

```html
<h1>Review Information</h1>
<p>Email: <span th:text="${draft.email()}"></span></p>
<p>Address: <span th:text="${draft.address()}"></span></p>

<form th:action="@{/wizard/confirm}" method="post">
    <input type="hidden" name="draftId" th:value="${draft.id()}">
    <input type="hidden" name="version" th:value="${draft.version()}">
    <button type="submit">Confirm Registration</button>
</form>

<a th:href="@{/wizard/step-2}">Edit Address</a>
```

The **Confirm** button submits a POST with a CSRF token. Never use `<a href="/wizard/confirm">` to create a transaction via GET. Use `th:text` to HTML-escape displayed data. `templates/wizard/success.html` can be a static confirmation page displayed only via GET after redirect.

**Note:** The snippets above are template body fragments; wrap them in a complete HTML document when building a project. If using JSP, you can replace `th:action` with Spring MVC `<form:form>` or hidden inputs from `_csrf`; in JSP `<sec:csrfInput />` can also be used on plain forms if the project includes the Spring Security taglib. Each form must contain exactly one token provided by Spring Security; avoid duplicate insertion when the engine already adds one automatically.

## 7. Going Back and Multiple Tabs: Decisions at the Business Layer

### 7.1. Back-Navigation Policies Must Be Consistent

Not every wizard forbids going back. There are three common policies:

| Policy | How It Works | Pros / Conditions |
| --- | --- | --- |
| Allow editing any past step | GET on an earlier step shows current values; POST editing an earlier step invalidates dependent steps and bumps version. | Good for registration forms, but preconditions must be re-checked at completion. |
| Allow editing only the current step | Server tracks `currentStep`; POST from another step is rejected or redirected to the current step. | Good for legal workflows and strict step-by-step confirmation. |
| Viewable but not resubmittable | Earlier GETs render read-only or show a completed message. | Good for signed, paid, or immutable transactions. |

The controller example in Section 5 demonstrates **ID/version checks** and allows reloading existing steps; a strict application should add `currentStep` and corresponding transition rules. Do not rely on frontend button order to enforce valid operations.

### 7.2. Two Tabs Sharing One Session

Example:

```text
Tab A: GET step 2 → version 1
Tab B: GET step 2 → version 1

Tab A: POST new address, valid CSRF, version 1
       → server draft moves to version 2

Tab B: POST old address, valid CSRF, version 1
       → server rejects with 409 and asks to reload
```

Both requests can carry **valid CSRF tokens**. CSRF has no way to tell which request is newer. To support an independent draft per tab, use a **per-tab draft ID** and store multiple drafts server-side (for example, keyed by draft ID with ownership checks and expiration), instead of a single `SIGNUP_DRAFT` key in the session.

### 7.3. Avoiding Data Loss on Conflict

Returning 409 is safe, yet it can make users lose typed fields. UX options to improve this:

- Let users load the newer version and re-enter changed parts, explaining which fields conflicted.
- Persist valid versioned drafts server-side; ask the user for explicit overwrite confirmation if business rules allow it.
- For critical data, build a version/ETag checking endpoint and a controlled merge flow.
- If supporting autosave, every state-changing autosave request must also pass CSRF and version checks.

**Never** trust a client-incremented `version` without server verification; an attacker can tamper with that value. And never turn a GET into an auto-save operation to "fix Back button issues."

## 8. Resubmitting Old Pages, Double Clicks, and Idempotency

### 8.1. Scenarios Likely to Produce Duplicate Commands

- The user clicks the Confirm button twice in a row.
- The network is slow and the client retries the POST because no response arrived.
- Two tabs open the Review page and submit nearly simultaneously.
- The browser restores an old Review HTML page after the order has already completed.
- The application receives a new request with identical data because the user **intentionally** creates a second transaction.

A valid CSRF token only verifies the CSRF condition—**it does not distinguish a retry from a new transaction**. Therefore, order-creation/payment commands need an operation identifier **tied to business intent** (such as `operationId`) that guarantees at-most-once execution for that key.

### 8.2. Why Idempotency Needs Durable Storage

Suppose two `POST /wizard/confirm` requests arrive at the same time:

```text
POST X: operationId=abc123, valid CSRF ──┐
                                         ├──> Transaction / unique key
POST Y: operationId=abc123, valid CSRF ──┘         |
                                                   v
                                             Only 1 business outcome
```

Server execution must protect atomicity: for example, a database **unique constraint** on `operation_id`, a transaction creating the record and processing status, and returning the stored result on duplicate requests. When calling a payment gateway, use the gateway's idempotency mechanism alongside an appropriate transaction/outbox. A boolean flag in session or disabling a button in the UI is not enough to prevent race conditions.

`operationId` can simply be `draftId` in a simple wizard. Complex applications can issue a dedicated key when opening the confirmation step, binding it to the account, draft version, and operation type to prevent cross-transaction mix-ups. Never use the CSRF token as an idempotency key: the same token can span multiple forms and can also rotate independently of business intent.

### 8.3. Frontend Only Helps Reduce Accidental Double Submits

```html
<form id="confirmForm" th:action="@{/wizard/confirm}" method="post">
    <input type="hidden" name="draftId" th:value="${draft.id()}">
    <input type="hidden" name="version" th:value="${draft.version()}">
    <button id="confirmButton" type="submit">Confirm</button>
</form>

<script>
  const form = document.getElementById("confirmForm");
  form.addEventListener("submit", () => {
    document.getElementById("confirmButton").disabled = true;
  });
</script>
```

This JavaScript only reduces double clicks within the same UI instance. If JavaScript is disabled, an older page remains open, or a network retry occurs, duplicate requests can still arrive. The server layer must still enforce idempotency.

## 9. Meaningful Tests with MockMvc

Add `spring-security-test`. Below are tests for **CSRF**, **stale versions**, and **PRG** against the sample controller. With Spring Boot 3, you can write:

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
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class WizardCsrfTests {

    @Autowired
    MockMvc mvc;

    @Test
    void startPageRendersCsrfToken() throws Exception {
        mvc.perform(get("/wizard/start"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));
    }

    @Test
    void postWithoutCsrfIsRejectedBeforeDraftCreation() throws Exception {
        mvc.perform(post("/wizard/start"))
                .andExpect(status().isForbidden());
    }

    @Test
    void validPostAdvancesStepButOldVersionIsRejected() throws Exception {
        MockHttpSession session = new MockHttpSession();

        mvc.perform(post("/wizard/start")
                        .session(session).with(csrf()))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/wizard/step-1"));

        SignupDraft original = (SignupDraft) session
                .getAttribute("SIGNUP_DRAFT");

        mvc.perform(get("/wizard/step-1").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("name=\"_csrf\"")));

        mvc.perform(post("/wizard/step-1")
                        .session(session).with(csrf())
                        .param("draftId", original.id())
                        .param("version", "0")
                        .param("email", "a@example.test"))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/wizard/step-2"));

        mvc.perform(post("/wizard/step-2")
                        .session(session).with(csrf())
                        .param("draftId", original.id())
                        .param("version", "1")
                        .param("address", "Ha Noi"))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/wizard/review"));

        // Re-submitting stale step 2 form: CSRF token is still valid,
        // but the draft version in session is now 2.
        mvc.perform(post("/wizard/step-2")
                        .session(session).with(csrf())
                        .param("draftId", original.id())
                        .param("version", "1")
                        .param("address", "Old address"))
                .andExpect(status().isConflict());
    }

    @Test
    void missingCsrfIs403EvenIfDraftVersionIsCorrect() throws Exception {
        MockHttpSession session = new MockHttpSession();

        mvc.perform(post("/wizard/start")
                        .session(session).with(csrf()))
                .andExpect(status().is3xxRedirection());

        SignupDraft draft = (SignupDraft) session
                .getAttribute("SIGNUP_DRAFT");

        mvc.perform(post("/wizard/step-1")
                        .session(session)
                        .param("draftId", draft.id())
                        .param("version", "0")
                        .param("email", "a@example.test"))
                .andExpect(status().isForbidden());
    }
}
```

Distinguish the tests:

- `.with(csrf())` generates a valid token for the MockMvc request, **not proving that the template rendered a token**. Therefore, GET tests checking the HTML are essential.
- The `isConflict()` test sends a valid CSRF token with an **old version**. It proves 409 is not a CSRF error.
- The 403 test provides the right `draftId` and `version` while omitting the token. It proves CSRF protection runs before draft-update logic.

For order confirmation, add concurrent/retry tests at the service and database layers to verify the same `operationId` produces **only one outcome**, even when two requests run concurrently or across two nodes. Sequential MockMvc tests cannot replace testing unique constraints and transactions.

## 10. Handling Users Returning After Login, Logout, or Session Timeout

### 10.1. When the Session Has Expired

An old wizard page may remain in browser history while its corresponding session has vanished. With the default `HttpSessionCsrfTokenRepository`, a POST using the old session's token is typically **rejected with 403 by `CsrfFilter` before the controller gets a chance to save the draft**.

Appropriate remedies:

1. Keep **403** for requests failing CSRF; never allow a tokenless POST just to recover a wizard.
2. Show a clear message and a safe **GET** link to reload the page or start a new session; you can customize the error page while keeping the CSRF policy intact.
3. If business rules require recovering drafts after session timeout, store drafts in a dedicated store with proper authentication and ownership checks; do not depend entirely on an expiring session.
4. Never automatically replay an old POST containing sensitive data from `localStorage` or cache without re-verifying the authentication context and permissions.

Note: an expired session can also cause a redirect to the login page, an authorization error, or cookie changes. Do not label every 403 a session timeout; inspect `CsrfFilter` logs, cookies, and `MissingCsrfTokenException` / `InvalidCsrfTokenException` during diagnosis.

### 10.2. Logging In or Out Mid-Wizard

In Servlet, Spring Security includes `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` by default to clear the CSRF token after those state transitions. As a result, forms rendered prior to login/logout may hold an invalidated token.

Therefore:

- After logging in, redirect to a **GET** that renders the form for the new session/token; do not reuse raw HTML rendered before login.
- After logging out, do not continue submitting wizard POSTs that required authentication. If starting over is permitted, display a fresh page and corresponding token.
- If a draft must survive across login, build a controlled draft-transfer mechanism bound to the right user once authenticated. Avoid mistakenly attaching one person's anonymous draft to another user's account.
- With multiple tabs open, logging in/out in one tab can alter the session/token for the remaining tabs; the UI should prompt the user to reload when receiving the corresponding error.

### 10.3. Diagnosing by Response Code and Error Source

| Outcome | Likely Cause | Action to Take |
| --- | --- | --- |
| **403** before controller | Missing or mismatched CSRF token, or request blocked by a security policy. | Inspect POST payload, session cookie, security chain, and error details; distinguish CSRF from authorization. |
| **409** in sample controller | `draftId` / `version` does not match current state. | Reload the GET for the current step, show server data to the user, and resolve the conflict. |
| **410** in sample controller | Server draft is gone or already completed. | Open a new wizard session or restore the draft from durable storage if supported. |
| **302** to login | User is not / no longer authenticated for the protected route. | Log in again, then render a fresh form/token; verify draft ownership. |
| **2xx/3xx but duplicate outcome** | Missing idempotency at the business layer. | Use a stable operation ID, unique constraint, and proper retry handling. |
| **GET refresh creates another order** | GET is mutating state. | Move the business action to a CSRF-protected POST and apply PRG. |

## 11. Integration with Reactive/WebFlux

The protection model remains semantically identical: state-changing requests need a CSRF token; wizards need their own draft/version; completion commands need idempotency. However, the Reactive stack differs:

| Component | Servlet/Spring MVC | Reactive/WebFlux |
| --- | --- | --- |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Default token repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Token value at render time | `CsrfToken` from request attribute | `Mono<CsrfToken>` from `ServerWebExchange` |
| Session draft | `HttpSession` | `WebSession`, or Reactive/durable store |
| Testing | `MockMvc` + `csrf()` | `WebTestClient` + `SecurityMockServerConfigurers.csrf()` |

With Reactive Thymeleaf integrated into Spring Security, you can use `th:action` forms and inspect the rendered HTML. With a custom renderer, resolve the publisher before placing token details in the model, for example:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
public class ReactiveWizardPageController {

    @GetMapping("/wizard/step-1")
    Mono<String> viewStep(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> csrfPublisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (csrfPublisher == null) {
            return Mono.error(new IllegalStateException(
                    "CSRF token publisher not found"));
        }

        return csrfPublisher.map(csrf -> {
            model.addAttribute("csrfParameterName", csrf.getParameterName());
            model.addAttribute("csrfTokenValue", csrf.getToken());
            return "wizard/step-1";
        });
    }
}
```

This snippet illustrates exposing the token to **templates without automatic CSRF integration**; if the engine already inserts it, do not add a duplicate. `WebSession` and draft/version management logic must be added as appropriate for your application. Never cast `Mono<CsrfToken>` to `CsrfToken` or call `block()` on the event loop to "fix" a form.

WebFlux tests can verify:

- Template GETs return HTML containing a token in each POST form.
- POST without a CSRF token is blocked (403 by default).
- POST with a valid token but an old version is rejected by the controller/service per business rules (e.g., 409).
- Retrying an operation ID does not create extra outcomes, even under concurrent requests.

Note that `SecurityMockServerConfigurers.csrf()` helps construct valid requests in `WebTestClient`, but does not replace checking that the token is actually rendered in the view's HTML.

## 12. Scenario Exercise

**Context:** A user is registering for a service in three steps using a browser and session cookie. They open two tabs of the same wizard, then log in again in a third tab and return to an older tab.

Proceed in order:

1. Build a 3-step wizard with GET to display, POST to write data, and redirect after each POST. Verify all POST forms, including Start and Confirm, contain a hidden CSRF input.
2. Open two tabs on step 2; submit a new address from tab A, then submit an old address from tab B. Record **the status code and reason**. Ensure the second POST does not silently overwrite the newer data.
3. Press Back to step 1, change the email, and submit. Clearly define whether address data must be re-entered; verify the version increments properly.
4. After confirmation succeeds, try resending the same request via DevTools. Prove the business layer processes it only once per `operationId`.
5. When the session expires or the user logs out/in on another tab, try POSTing from earlier HTML; distinguish a 403 CSRF error, an authentication redirect, and a missing-draft error.
6. Write tests covering at least four cases: missing CSRF → 403; valid CSRF + current version → redirect; valid CSRF + stale version → 409; repeated same operation ID → single business outcome.
7. If implementing a Reactive version, explain how to combine `WebSession`, `Mono<CsrfToken>`, and persistence/idempotency without blocking Reactor threads.

**Completion criteria:** The learner accurately separates the responsibilities of CSRF tokens, draft state control, and idempotency; understands why an old HTML form can still pass CSRF yet be rejected by version; and properly protects wizard flows when users go back, open multiple tabs, or resubmit requests.

## References

- [Spring Security — CSRF for Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): filter, deferred tokens, BREACH, handlers, and token changes around authentication/logout.
- [Spring Security — Testing CSRF with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): requests with valid and invalid tokens.
- [Spring Security — CSRF for Reactive](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `WebSession`, and token publisher.
- [Spring Security — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `WebTestClient` and `csrf()`.
- [MDN — HTTP request methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods): semantics of GET/POST and HTTP methods.
- [MDN — Back/forward cache](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/bfcache): how browsers restore pages on Back/Forward navigation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe/idempotent methods and redirect semantics.
