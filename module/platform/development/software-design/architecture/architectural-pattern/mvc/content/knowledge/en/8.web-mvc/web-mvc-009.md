# Redirecting After Write Operations with Post/Redirect/Get

In a web application following the **MODEL_VIEW_CONTROLLER (MVC)** architecture, users often submit forms to create, update, or delete a business object. After handling a write request successfully, the application must respond in a way that informs the user of the outcome and allows refreshing the page without accidentally resubmitting the action just performed.

**Post/Redirect/Get (PRG)** is a navigation pattern in which the browser sends a `POST` request, the server processes it and returns a redirect response, and the browser then sends a `GET` request to the result resource. This pattern is commonly used in server-rendered MVC to separate state-modifying requests from result-display requests.

PRG is especially useful after creating or updating data: the browser displays the detail or list page via `GET`; when the user refreshes, the browser reloads the result page instead of asking whether to resubmit the `POST`. However, PRG does not guarantee on its own that an operation executes only once. To prevent duplicate submissions from double-clicks, retries, or lost connections, the system still requires idempotency mechanisms and appropriate business constraints.

## 1. The Problem When Rendering Results Directly After POST

Suppose a user fills out a form to create a work item and submits it to `POST /work-items`. The server saves the work item and renders the detail page directly inside the response to the `POST` request.

This flow can work, yet the browser is still displaying a response generated from a `POST`. If the user presses refresh, the browser may have to resend the `POST` request to retrieve the response again. Depending on the browser, the user sees a form resubmission confirmation dialog. If confirmed, the creation operation may run a second time.

For example, a twice-submitted invoice creation request could create two invoices. An add-to-cart request could increment quantity twice. For an update operation, a resubmitted request could repeat side effects such as sending emails, creating audit entries, or triggering unintended transactions.

The problem is not that HTML was rendered directly, but that the request used to display the result is still a write request. PRG changes the final step so the browser navigates to a URL readable via `GET`.

## 2. The Post/Redirect/Get Flow

A basic PRG flow has three steps:

1. **POST:** the user submits data or a state-changing command.
2. **Redirect:** the server processes successfully, commits changes, and returns a redirect response with the result page's URL.
3. **GET:** the browser accesses the target URL to read and display the result.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as Controller
    participant Service as Application Service
    participant Repository as Repository
    participant View as View

    User->>Browser: Submit create work item form
    Browser->>Controller: POST /work-items
    Controller->>Service: create(request, currentUser)
    Service->>Repository: Save work item in transaction
    Repository-->>Service: Saved work item with id
    Service-->>Controller: Creation result
    Controller-->>Browser: 303 See Other + Location: /work-items/42
    Browser->>Controller: GET /work-items/42
    Controller->>Service: getDetail(42, currentUser)
    Service->>Repository: Read work item
    Repository-->>Service: Persisted data
    Service-->>Controller: Detail ViewModel
    Controller->>View: Render detail page
    View-->>Browser: Result HTML
    Browser-->>User: Display new work item
```

The crucial point is that the final `GET` request re-reads persisted data from the authoritative source. The result page should not depend on an uncommitted entity or a data copy existing only in the Controller's memory.

URL example:

```text
GET  /work-items/new
POST /work-items
303  Location: /work-items/42
GET  /work-items/42
200  OK
```

For updates, the target URL is usually the detail or list page after the update:

```text
POST /work-items/42
303  Location: /work-items/42
GET  /work-items/42
200  OK
```

For deletions, the target URL can be the list page:

```text
POST /work-items/42/delete
303  Location: /work-items
GET  /work-items
200  OK
```

The target URL must be chosen based on the business outcome and the user's view permissions. After deletion, redirecting to the detail page of the deleted resource is inappropriate unless the application uses a dedicated confirmation page or soft deletion with an archived detail page.

## 3. Why Use 303 See Other?

Redirect responses can use different status codes. For PRG after `POST`, `303 See Other` explicitly indicates that the browser should access the resource at the `Location` header URL using a `GET` (or `HEAD` per HTTP semantics) request rather than resending the `POST` body.

| Status Code | Primary Behavior | Suitable as PRG Step After POST? |
|---|---|---|
| `303 See Other` | Instructs client to retrieve another resource with GET/HEAD | Most suitable and explicit for PRG |
| `302 Found` | Temporary redirect; POST behavior after redirect has browser compatibility history | Usually works in web apps, though semantics are less explicit than 303 |
| `307 Temporary Redirect` | Preserves method and body when redirecting | Unsuitable for PRG because POST stays POST |
| `308 Permanent Redirect` | Permanent redirect and preserves method | Unsuitable for PRG after write operations |
| `301 Moved Permanently` | Permanent redirect; method-changing behavior has historical differences | Should not be used as PRG redirect after POST |

### 303 and 302

Many MVC frameworks create redirects with shorthand syntax and return `302 Found` by default. Popular browsers typically switch `POST` to `GET` when handling `302` in web form flows, so PRG still works. However, if you want the HTTP contract to state explicitly that the next request must be `GET`, return `303 See Other`.

### Do Not Use 307/308 for PRG

`307` and `308` are designed to preserve the HTTP method and body when redirecting. If a creation `POST` is redirected with `307`, the browser can resend that same `POST` to the new URL. This defeats PRG's goal of separating write requests from read requests.

### Semantics of the Target GET

`GET` must be safe: it only reads or retrieves a representation without changing business state. `GET` also has idempotent semantics: repeating the same request creates no additional business effect. Therefore, refreshing the result page reloads data without repeating creation/update operations.

Do not place delete, checkout, or order confirmation actions behind a `GET` endpoint just for navigation convenience. A link can be accessed by crawlers, preview bots, or browser prefetching; write operations require appropriate HTTP methods and protection mechanisms.

## 4. Roles of MVC Components

PRG is an HTTP orchestration pattern; it does not alter the core responsibilities of MVC.

| Component | Responsibility in PRG |
|---|---|
| View | Displays the form, collects input, displays result page and notices |
| Controller | Receives POST, binds and validates request, calls use case, selects redirect, and handles target GET |
| Application service | Checks permissions, coordinates business rules and transactions |
| Model/domain | Protects invariants and performs valid business state changes |
| Repository | Persists changes and reads data for the result page |
| ViewModel mapper/query service | Prepares presentation data for the target GET |

The Controller should not confirm success before the business layer persists changes. The redirect should only be returned after the service finishes successfully within the appropriate transaction boundary. If the transaction fails, the Controller must return an error result rather than sending the user to a success page.

## 5. Create Form Example with Spring MVC

Suppose a user creates a work item with a title and description. An HTML form sends a `POST` to the creation endpoint:

```html
<form action="/work-items" method="post">
  <label for="title">Title</label>
  <input id="title" name="title" type="text" required maxlength="120">

  <label for="description">Description</label>
  <textarea id="description" name="description"></textarea>

  <!-- Apps with Spring Security must include a CSRF token per configuration. -->
  <button type="submit">Create work item</button>
</form>
```

This example illustrates form structure; in applications using Spring Security, a CSRF token must be included via the template engine's integration or form tags. Never disable CSRF just to make a form work.

A request DTO restricts the data accepted by the create operation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateWorkItemRequest(
        @NotBlank(message = "Please enter a title")
        @Size(max = 120, message = "Title must not exceed 120 characters")
        String title,

        @Size(max = 4000, message = "Description must not exceed 4000 characters")
        String description
) {}
```

The Controller handles two branches: if validation fails, re-render the form; if valid, save and redirect. The code below uses `RedirectView` to explicitly set status `303`:

```java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.servlet.ModelAndView;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;
import org.springframework.web.servlet.view.RedirectView;

import jakarta.validation.Valid;
import java.security.Principal;

@Controller
class WorkItemController {

    private final WorkItemApplicationService service;

    WorkItemController(WorkItemApplicationService service) {
        this.service = service;
    }

    @PostMapping("/work-items")
    ModelAndView create(
            @Valid @ModelAttribute("form") CreateWorkItemRequest form,
            BindingResult errors,
            Principal principal,
            RedirectAttributes redirectAttributes) {

        if (errors.hasErrors()) {
            // Preserve the form and BindingResult so the View displays field errors.
            ModelAndView invalid = new ModelAndView("work-items/new");
            invalid.addAllObjects(errors.getModel());
            return invalid;
        }

        WorkItemId id = service.create(form, principal.getName());

        redirectAttributes.addFlashAttribute(
                "notice", "Work item created successfully.");

        RedirectView redirect = new RedirectView(
                "/work-items/" + id.value(), true);
        redirect.setStatusCode(HttpStatus.SEE_OTHER);
        return new ModelAndView(redirect);
    }
}
```

This is a Spring MVC example; `WorkItemApplicationService` and `WorkItemId` belong to the illustrative application model. In real projects, when validation fails, you must reload form options such as project lists or work item types. If the operation is rejected by business rules, the Controller must also translate the error into an appropriate response instead of treating it as success.

`RedirectAttributes.addFlashAttribute` places temporary data in flash scope for the next request. `RedirectView.setStatusCode(HttpStatus.SEE_OTHER)` explicitly sets status `303`. If using the shorthand `return "redirect:/work-items/" + id;`, check the actual status generated by your framework configuration; never assume every redirect view automatically returns `303`.

## 6. Target GET and Displaying Results

The target `GET` reloads the data and constructs a ViewModel for the result page:

```java
@GetMapping("/work-items/{id}")
String detail(
        @PathVariable String id,
        Principal principal,
        Model model) {

    WorkItemDetailViewModel detail =
            queryService.getDetail(id, principal.getName());

    model.addAttribute("workItem", detail);
    return "work-items/detail";
}
```

The `notice` flash attribute is copied by Spring MVC into the model of the target redirect request when configured properly. The template can display the notice:

```html
<div role="status" th:if="${notice}" th:text="${notice}"></div>

<h1 th:text="${workItem.title}">Work Item Title</h1>
<p th:text="${workItem.description}">Description</p>
```

This example uses Thymeleaf. Displayed data must be contextually escaped; avoid rendering raw HTML from user-entered content. The target `GET` must still verify view permissions on the resource. The fact that a user just created an object does not mean all subsequent requests remain authorized if permissions or state later change.

## 7. Flash Attributes and One-Time Notices

After a successful `POST`, users often need a message such as "Changes saved" or "Work item created". Putting the message in the query string allows URLs to be shared, stored in history, logged, or sent in referrers. If the message contains sensitive data, that creates risk.

A **flash attribute** is temporary data retained across one redirect for the subsequent request to read. Spring MVC provides `RedirectAttributes.addFlashAttribute` for this purpose.

Example:

```java
redirectAttributes.addFlashAttribute("notice", "Changes saved.");
redirectAttributes.addFlashAttribute("noticeType", "success");
```

At the target `GET`, the View displays the notice and the flash data is consumed by the flash map mechanism. This is an appropriate choice for short post-action notices.

### What Should Flash Attributes Contain?

- Short, server-generated messages containing no secrets.
- A notice type code or minimal UI metadata.
- A non-sensitive reference if the target `GET` needs to display that information.

Avoid placing entire entities, large payloads, passwords, tokens, payment information, or sensitive content into flash scope. The target `GET` should re-query data based on identifier and access permissions.

### Flash Scope and Multiple Tabs

Flash data is typically tied to the session and the redirected request. When users open multiple tabs or trigger rapid operations concurrently, consider the possibility of notices being consumed by an unintended request or competing redirects. Frameworks have mechanisms to match flash maps to target URLs/requests, yet applications should keep payloads small, set explicit targets, and test multi-tab flows if the UX requires it.

If a notification needs to persist long-term, appear across multiple devices, or carry audit value, flash scope is unsuitable; persist a notification or business event through a dedicated mechanism.

## 8. PRG When Validation Fails

PRG usually applies after a write operation succeeds. If input data is invalid, the application has not made any changes yet. The standard approach is to return the form immediately in the `POST` response along with validation errors and the valid fields the user already entered.

```mermaid
flowchart TD
    A[POST form] --> B[Bind and validate]
    B --> C{Any errors?}
    C -- Yes --> D[Re-render form + errors]
    C -- No --> E[Execute use case and commit]
    E --> F{Succeeded?}
    F -- No --> G[Return appropriate error]
    F -- Yes --> H[303 See Other]
    H --> I[GET result page]
```

Returning the form directly preserves `BindingResult`, entered input, and field-level errors without storing them across a redirect. If you redirect after validation failure, the application must store errors and form data in flash/session or a controlled temporary store and restore them on the next `GET`. That complicates the flow and requires handling multiple tabs, session expiration, and sensitive fields.

Some applications intentionally redirect even on validation errors to maintain PRG for every `POST`. When choosing that approach, limit storage lifetime, retain only needed fields, avoid retaining sensitive fields, and verify that error notices match the right form/tab.

For APIs, redirects are unnecessary to serve an HTML form. An API can return `400 Bad Request` or `422 Unprocessable Content` with a contracted error structure for the client to display. PRG is primarily a navigation pattern for browser interactions.

## 9. PRG for Create, Update, and Delete

| Operation | Write Request | Common Target GET URL | Content After Redirect |
|---|---|---|---|
| Create | `POST /items` | `/items/{id}` | Details of newly created object |
| Update | `POST /items/{id}` or appropriate update endpoint | `/items/{id}` | Latest details after update |
| Delete | `POST /items/{id}/delete` or `DELETE` via appropriate client | `/items` | List after deletion |
| State transition | `POST /items/{id}/publish` | `/items/{id}` | Details with new state |

The target URL can contain non-sensitive query parameters to preserve filters, current page, or active tab, such as `/items?status=open&page=2`. Query parameters only control reading/presentation; the target `GET` still needs to validate inputs and permissions.

Never use a flash message as the sole proof that changes were saved. If the target `GET` can be opened directly or refreshed, the page must read actual state from the system. A query parameter like `?success=true` can be forged by the user; do not use it to conclude that business logic succeeded.

## 10. PRG Does Not Replace Idempotency and Duplicate Submission Protection

PRG reduces the chance of the browser resubmitting a `POST` when refreshing the result page. It does not prevent every duplicate submission scenario:

- The user double-clicks the submit button before receiving the redirect.
- JavaScript sends two requests because an event listener was attached multiple times.
- A proxy, client, or mobile app retries after a timeout.
- The server committed the transaction, but the redirect response was lost in transit.
- The user opens an old form in another tab and submits it again.

In these scenarios, the server can receive multiple `POST`s. Disabling the button after click improves UX, but it is not data protection since requests can be sent outside the browser.

### Idempotency Key

For creation operations with high cost or critical side effects, the client can send a unique idempotency key for a single operation intent. The server stores the key together with the processing outcome inside a transaction or consistent storage mechanism. When the same key arrives again, the server returns the recorded result instead of repeating the side effect.

Conceptual flow:

```mermaid
sequenceDiagram
    actor User as User
    participant Client as Browser
    participant API as Controller/API
    participant Store as Idempotency Store
    participant Service as Application Service

    User->>Client: Submit operation with key K
    Client->>API: POST + Idempotency-Key: K
    API->>Store: Look up K
    alt K already processed
        Store-->>API: Stored result
        API-->>Client: Return previous result
    else K not yet processed
        API->>Service: Execute operation
        Service-->>API: Result
        API->>Store: Save K and result consistently
        API-->>Client: Return result
    end
```

A real design must define key scope (user/endpoint/resource), retention duration, how to handle two concurrent requests with the same key, how to compare payloads, and how to respond if the first request is still in progress. Never use a fixed key across multiple submissions. Unique constraints or domain deduplication rules can act as an extra layer of protection.

### Idempotent Updates and Side Effects

An operation setting status to `PUBLISHED` may be idempotent if calling it again creates no new impact. However, if each call sends an email, writes an audit log, or triggers a payment, side effects can repeat. Distinguish state changes from emitted events and use transactions/outbox or idempotent consumers when needed.

## 11. Security in the PRG Flow

Redirecting does not eliminate security requirements on the write request.

### CSRF

For applications authenticating with cookies/sessions, state-modifying `POST`s require a CSRF token or equivalent protection. CSRF verification occurs on the `POST` request; redirecting afterward does not replace this check. Never use `GET` to perform write operations in order to bypass CSRF.

### Authorization

The Controller or application service must check that the user is permitted to perform the operation on the exact resource. Never infer permission from the presence of a UI button, existence of a redirect URL, or mere login status.

### Open Redirect

Never take an arbitrary redirect destination URL from a user-controlled parameter, such as `?returnUrl=https://attacker.example`. If returning to a previous page, validate that the URL belongs to an allowed host/path or use a known internal destination code. Open redirects can be abused to craft credible phishing links.

### Data in URLs

Never place passwords, tokens, personal data, or form content into the query string of a target URL. URLs can appear in browser history, server logs, analytics, or referrers. Pass only identifiers and minimal navigation state, then let `GET` load data subject to permissions.

### XSS and Notices

Flash notices must be escaped when rendered. If a notice is constructed from user input, never render raw HTML. Prefer message codes or server-controlled message text.

## 12. Browser History and User Experience

After PRG, browser history typically contains one entry for the form page and one entry for the target `GET` URL. Refreshing on the result page reloads the `GET`. When the user presses Back, the browser may return to the earlier form; depending on cache and browser policies, the form may show previously entered values or request a reload.

Thus, PRG does not remove form data from history or prevent users from reopening an old form. If a creation form risks resubmitting an already-completed intent, the backend still needs deduplication. You can clearly display current status when the user navigates back, or validate a form token/version if the business workflow requires it.

For the result page, ensure:

- Title and content reflect the latest persisted data.
- Success notices are concise and do not obscure primary information.
- Refreshing causes no side effects.
- If the object was deleted or permissions changed, `GET` returns an appropriate result such as `404`/`403`.
- Next navigation steps remain clear, such as returning to the list or continuing to edit.

## 13. Common Design Mistakes

### Rendering a Success Page Directly After POST

Refreshing can resubmit the `POST` and repeat the operation. After committing successfully, redirect to a `GET` that reads the result.

### Using 307 or 308 for PRG

These two codes preserve the method and body. Use `303` when you want the next request to be `GET`.

### Assuming PRG Guarantees Exactly-Once Execution

Duplicate requests can still happen before the redirect or due to retries/lost responses. Use idempotency keys, unique constraints, or domain deduplication rules where needed.

### Redirecting After Validation Failure Without Preserving Errors

Users land on a fresh form page having lost their input and error messages. Re-render the form directly or design safe flash/error state persistence.

### Putting Whole Entities in Flash Scope

Flash/session can bloat, retain sensitive data, or become stale. Store only notices and minimal data; have the target `GET` re-query the resource.

### Redirecting to Unvalidated User-Supplied URLs

This creates open redirect risk. Only allow internal destinations or an allowlist of trusted URLs.

### Target GET Performing Business Mutations

Refreshes or crawlers can repeat side effects. `GET` should only read and present data.

### Announcing Success Before Transaction Commit

The UI may report success even though the transaction rolled back. Issue redirects/success notices only after the use case completes within its transaction boundary.

## 14. Testing PRG in MVC

Tests should verify status codes, `Location` headers, persisted data, and target `GET` behavior. Checking only that the Controller returns a `redirect:` string is insufficient.

| Test Level | What to Verify |
|---|---|
| Controller test | Valid POST returns redirect with expected status and target URL |
| Flash attribute test | Notice propagates to the next GET request and does not persist indefinitely |
| Validation test | Invalid POST renders form with errors and creates no record |
| Service test | Business rules, permissions, and transactions apply before redirect |
| Integration test | After successful POST, target GET reads committed data |
| Security test | CSRF and authorization are checked; redirect URL cannot point to external hosts |
| Duplicate submission test | Sending two POSTs with the same intent causes no duplicate side effect when idempotency is required |
| Browser test | Refreshing the result page only repeats GET and does not resend POST |

Example test with Spring `MockMvc` and Spring Security Test:

```java
mockMvc.perform(post("/work-items")
        .with(csrf())
        .param("title", "Prepare documentation")
        .param("description", "Finalize draft"))
    .andExpect(status().isSeeOther())
    .andExpect(header().string("Location", "/work-items/42"))
    .andExpect(flash().attribute(
            "notice", "Work item created successfully."));

mockMvc.perform(get("/work-items/42"))
    .andExpect(status().isOk())
    .andExpect(model().attributeExists("workItem"));
```

This example assumes the service returns ID `42` and the endpoint and redirect configuration are set to return `303`. In real projects, adjust URIs for context paths, inspect View content, and verify persisted data is committed in integration tests.

## 15. Process for Applying Post/Redirect/Get

When designing a write operation in an MVC application, determine:

1. **Write request:** does the operation use `POST`, `PUT`/`PATCH`, or a command endpoint? Which fields are permitted?
2. **Success conditions:** are validation, authorization, and business rules checked on the server?
3. **Redirect timing:** has the transaction committed successfully? Are there side effects to handle after commit?
4. **Status code:** use `303` to transition from `POST` to `GET`; do not use `307`/`308` if the goal is PRG.
5. **Target URL:** which detail, list, or result page fits the business outcome and access permissions?
6. **Notices:** is a one-time flash attribute needed? Is the payload small, non-sensitive, and tied to the right redirect?
7. **Validation failure:** re-render the form or redirect with error state? Is entered data preserved safely?
8. **Duplicate submissions:** can double-clicks, retries, and lost responses cause duplicate effects? Are idempotency keys or unique constraints needed?
9. **Security:** are CSRF, authorization, open redirects, XSS, and URL data addressed?
10. **Testing:** verify status, `Location`, flash attributes, target `GET`, refresh, Back, and duplicate submissions.

## Conclusion

Post/Redirect/Get separates state-changing requests from result-display requests: the browser sends `POST`, the server processes it and returns `303 See Other`, and the browser sends `GET` to the target URL. As a result, refreshing the result page reloads the `GET` instead of resending the `POST` that produced it. The target `GET` reads persisted data and builds a ViewModel for the View.

In MVC, the Controller coordinates the redirect and `GET` request, the application service and Model protect business rules and mutations, the Repository persists/reads data, and the View presents the outcome. Flash attributes support short notices across redirects. PRG improves navigation and reduces `POST` resubmissions on refresh, though it does not replace idempotency, transactions, CSRF, or authorization. A complete design must address validation failures, duplicate requests, concurrent data updates, and browser history.
