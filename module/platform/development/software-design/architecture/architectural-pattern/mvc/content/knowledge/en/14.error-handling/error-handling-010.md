# UI Recovery and Guiding Users on the Next Action

In a web application built on the **MODEL_VIEW_CONTROLLER (MVC)** architecture, errors can arise when users enter data, submit forms, access resources, execute business actions, or wait for system responses. How the application presents errors directly affects whether users understand what happened, keep their work in progress, and know what step to take next.

**UI recovery** is designing post-error feedback so users can continue safely. A good message explains what happened at an appropriate level, whether current data or the ongoing action was affected, and what the user can do next. In MVC, the Controller and application layer determine the processing outcome; the ViewModel carries error information and recovery actions; the View presents clear, accessible guidance.

This lesson focuses on the recovery experience: classifying errors, choosing appropriate messages and actions, keeping form data safe, handling retries, expired sessions, data conflicts, network failures, and server errors; while showing how to structure these flows in MVC.

## 1. Error Recovery Is Part of the Business Flow

An error is not just an exception or an HTTP code. It is a point where the user flow cannot continue as expected. The application needs to decide:

- Has the operation been executed or not?
- Is the data entered by the user still usable?
- Can the user edit input, retry, reload, or go back?
- Do they need to log in again or request access permission?
- Is there a risk of resending an action the server already processed?
- Should a reference code be provided to assist investigation?

For example, if a user submits an order creation form and the server reports a validation error, they need valid fields preserved to fix the invalid ones. If a request times out after submitting a payment, the user must not be instructed to click "Pay again" immediately because the server may have processed the transaction while the response was lost.

Therefore, recovery guidance must be based on the root cause and actual state of the operation, not solely on whether a request returned success or failure.

## 2. Classify Errors Before Designing the UI

Different error types call for different recovery actions. Never display a single generic "An error occurred" message for every situation.

| Error Category | Example | Usually Appropriate Recovery Approach |
|---|---|---|
| Input error | Missing title, malformed email | Keep data safe, highlight exact fields to fix |
| Business rule violation | Order locked so cannot edit | Explain condition and suggest valid actions |
| Unauthenticated | Session expired | Log in again, then return to appropriate place if safe |
| Insufficient permissions | User cannot edit this record | Explain restricted access and point to authorized role |
| Not found | Resource deleted or URL no longer valid | Return to list or appropriate home page |
| Data conflict | Someone else updated first | Load new version, compare or merge changes |
| Rate limiting | Too many requests sent | Wait per instructions or retry after specified time |
| Network/timeout error | Connection lost submitting form | Check operation status before resending |
| Server error | Unexpected exception | Retry later if action is safe; provide reference code |
| Dependency failure | Shipping or payment service unresponsive | Report what remains incomplete and supported next steps |

This classification serves product design. One error may involve multiple layers: the Controller receives protocol errors, the application service detects use-case errors, the Domain Model protects invariants, and the View presents the outcome.

## 3. An Actionable Error Message

A helpful message generally answers three questions:

1. **What happened?** Concise, concrete description without blaming the user.
2. **How does it affect the operation?** For example, data was not saved, changes were saved partially, or status is uncertain.
3. **What can the user do next?** Which field to edit, reload, log in, wait, check status, or contact support.

Examples:

| Weak Message | More Helpful Message |
|---|---|
| An error occurred | Unable to save profile yet. The details you entered are still here; please check your email and try again. |
| Invalid input | Quantity must be greater than 0. Please enter a whole number of 1 or more. |
| Access denied | You do not have permission to edit this order. Contact the order manager if changes are needed. |
| Conflict | This order was updated in another window. Load the latest version before continuing. |
| Server error | The system could not complete the request. Please try again in a few minutes; if the error persists, send reference code `R-7K2P` to support. |
| Request timeout | Confirmation not yet received. Check order status before resending to avoid duplicate actions. |

`R-7K2P` is only an example of a server-generated reference code; never hardcode a fake static code in production.

### Writing Clear Messages

- Use words close to the user's current task, such as "order", "profile", or "draft".
- State exact conditions if the user can fix them themselves.
- State clearly when data has not been saved or the outcome is uncertain.
- Place next actions near the message, such as a "Load latest version" button or a "Log in again" link.
- Never include stack traces, SQL, class names, internal paths, or sensitive data in displayed content.
- Avoid accusatory phrasing like "You did it wrong" or confusing technical jargon like "NullPointerException".

Not every error should show full details. For authentication or private resource errors, messages should be helpful enough without revealing whether an account or object exists if security policy requires hiding it.

## 4. Choosing Appropriate Recovery Actions

A "Retry" button is not always the right choice. Tie actions to the error type and operation state.

| State After Error | Action to Offer |
|---|---|
| Invalid input, nothing written | Fix invalid fields and resubmit |
| Unauthenticated, operation not run | Log in again and return to the right page |
| Insufficient permissions | Go back or contact a manager |
| Resource does not exist | Return to list or find another resource |
| Data changed | Load new version, compare or re-enter changes |
| Temporary read request failure | Try reloading |
| Write request may have been processed | Check status before resending |
| System rate limiting | Wait the specified duration then retry |
| Unrecoverable error in UI | Save reference code and contact support |

Only display actions the system genuinely supports. Do not show an "Undo" button if the backend cannot undo; do not promise data was saved if the transaction has not committed.

## 5. Preserving Form Data on Errors

When validation fails, users usually need what they already entered preserved. If the application wipes the entire form, they have to re-enter everything and may abandon the task.

In server-rendered MVC, the Controller can re-render the same View with the Form Object and binding/validation errors:

```java
@PostMapping("/profile")
String updateProfile(
        @Valid @ModelAttribute("form") UpdateProfileForm form,
        BindingResult errors,
        Model model) {

    if (errors.hasErrors()) {
        model.addAttribute("countries", queryService.getCountries());
        return "profile/edit";
    }

    profileService.update(form);
    return "redirect:/profile";
}
```

On error, the View receives the bound values alongside `BindingResult`. The Controller must reload auxiliary data such as country lists, account types, or project choices so the form renders completely.

### Keep Only Safe Data

Do not mechanically keep every field. Fields like passwords, OTP codes, secret tokens, payment data, or sensitive details should be cleared from the form when returning errors. Keep only data that is necessary and permitted for temporary retention.

For multi-step forms, a server-side draft with clear expiration and ownership controls can be stored. When the user returns, the server loads the draft by ID, checks ownership and expiration before restoring.

### Do Not Bind Directly to Entities to Preserve Forms

Form Objects or Request DTOs should be separated from Domain Objects. When data is invalid, keeping the form object lets users keep editing without putting domain entities into invalid state or accepting internal fields not allowed to change.

## 6. Displaying Field-Level and Form-Level Errors

For multi-field forms, provide both an overall summary and per-field errors:

- **Error summary:** lets users know the form has issues and navigate straight to failing fields.
- **Field-level error:** explains exactly which field is wrong and how to fix it.
- **Business notice:** explains why completion is blocked, e.g., coupon code expired.

HTML example:

```html
<div class="error-summary" role="alert" tabindex="-1" aria-labelledby="error-title">
  <h2 id="error-title">Unable to save form</h2>
  <p>Please check the following items:</p>
  <ul>
    <li><a href="#email">Email address is not in a valid format</a></li>
    <li><a href="#phone">Phone number is invalid</a></li>
  </ul>
</div>

<label for="email">Email address</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error">
<p id="email-error">Please enter a valid email address.</p>
```

After re-rendering a form with errors, the application can move focus to the summary area so users notice the errors and navigate to fields needing fixes. Avoid moving focus unexpectedly if an error occurs during background interaction; choose behavior by context.

## 7. Modeling UI State After Errors

For UIs with asynchronous interactions, represent request state explicitly instead of just toggling a `hasError` flag.

Example simple state machine:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Submitting: User submits form
    Submitting --> Success: Server confirms success
    Submitting --> ValidationError: Invalid data
    Submitting --> AuthRequired: Session expired
    Submitting --> Conflict: Data changed
    Submitting --> UnknownOutcome: Timeout after write request
    Submitting --> RecoverableError: Temporary error, not written
    ValidationError --> Idle: User edits data
    AuthRequired --> Idle: Log in again
    Conflict --> Idle: Load new version and resolve changes
    RecoverableError --> Submitting: Safe retry
    UnknownOutcome --> CheckingStatus: Check operation status
    CheckingStatus --> Success: Operation was recorded
    CheckingStatus --> Idle: Not yet executed, safe to resend
```

`UnknownOutcome` is critical for write operations. A timeout does not prove the server failed to process the request. The UI should display an uncertain status and guide the user to verify the result before resending.

### Loading, Error, and Empty States Are Not the Same

| State | Meaning | UI Feedback |
|---|---|---|
| Loading | Waiting for results | Spinner or loading notice |
| Success with data | Data retrieved | Render content |
| Empty | Request succeeded with no results | Explain no data yet and how to create/filter |
| Validation error | Write request rejected due to input | Keep form and show errors |
| Recoverable error | Temporarily incomplete | Guide retry or alternative action |
| Fatal/unavailable | Cannot continue in current context | Error page with navigation or support |

Do not show "No data" when the API actually failed. Empty state is a valid result; error state is a request that did not complete as expected.

## 8. Recovering by HTTP Status Code

HTTP codes help Controllers and clients agree on outcome categories. Views should not simply print numeric codes; they must map codes and domain errors into appropriate messages and actions.

| HTTP status | Common Meaning | Usually Appropriate User Guidance |
|---|---|---|
| `400 Bad Request` | Malformed or unprocessable request | Check input or load a fresh form |
| `401 Unauthorized` | Unauthenticated or session no longer valid | Log in again |
| `403 Forbidden` | Authenticated but lacks permission | Go back or contact authorized user |
| `404 Not Found` | Resource not found | Return to list or check link |
| `409 Conflict` | Conflict with current state | Load new version or resolve conflict |
| `410 Gone` | Resource no longer offered | Return to replacement location |
| `422 Unprocessable Content` | Syntactically valid data failing processing rules | Fix stated field or condition |
| `429 Too Many Requests` | Too many requests sent | Wait per `Retry-After` if present |
| `500 Internal Server Error` | Unexpected server error | Try again later if safe; use reference code when contacting support |
| `502/503/504` | Gateway, service, or upstream temporarily failing | Try again later per guidance; check write operation status |

These codes are common conventions, though API contracts and security policies may specify different details. For example, an application may return `404` instead of `403` to avoid disclosing whether a resource exists.

## 9. Recovering When Sessions Expire

Session expiration can occur when a user leaves a form open for a long time, switches tasks, or returns after a long break. If a POST is rejected as unauthenticated, the application must explain that the session expired and guide logging back in.

A sensible flow:

1. User submits a request.
2. Server detects the session is no longer valid and returns an authentication-required result.
3. UI informs the user that their session expired.
4. User logs in again.
5. Application returns to the appropriate page if the target URL is validated and the operation remains valid.

Do not stuff sensitive form data into query strings to preserve it across login. If a draft must continue, store allowed data in a server-side draft with expiration and ownership; after login, re-verify the user is permitted to access that draft.

### Return URL Safety

If the application keeps the original URL to redirect back after login, accept only internal destinations or an allowlist of routes. Never redirect to arbitrary URLs from user-controlled query parameters because doing so creates open redirects.

### Never Replay Write Operations Automatically

After re-logging in, never automatically replay a payment, order-creation, or resource-deletion POST without idempotency and state verification. Return the user to the form or status page so they can confirm the next step.

## 10. Handling Data Conflicts and Concurrent Operations

A user may open the same record in two tabs, or another user may update it simultaneously. If the server blindly overwrites the latest data with an older form, earlier changes can be lost.

With optimistic locking, entities carry a version field:

```java
@Version
private long version;
```

On save, the ORM checks the current version. If another request updated first, the app detects a conflict and can return `409 Conflict` or re-render the form with an appropriate notice.

### Recovery Guidance on Conflict

Do not merely show "Conflict". Explain:

- The data has changed since the user opened the form.
- The user's pending changes were not applied.
- The user can load the new version, review changed fields, and re-enter or merge.

For simple forms, keep the user's draft in a temporary area and offer a "Load latest version" button. For complex data, a side-by-side comparison UI can help users choose which fields to keep.

Never auto-merge every field. Changes affecting finances, permissions, approval states, or critical data require explicit rules.

## 11. Retries: When Should and Should Not Retry?

Retrying means repeating a request after a temporary failure. It helps for reads or writes designed to be idempotent. However, retrying is unsafe if the first attempt may already have produced side effects.

| Scenario | Is Auto-Retry Appropriate? | Notes |
|---|---|---|
| GET list fails on temporary network glitch | Usually yes | Can retry with limits and backoff |
| GET details returns 503 | Usually yes | Display retrying state if needed |
| POST creating order has unknown outcome on timeout | Should not blindly retry | Check status or use idempotency key |
| PUT setting a specific value | Possible, if endpoint is truly idempotent | Still handle versioning and permissions |
| POST sending email or charging payment | Do not auto-retry without protection | Use idempotency and transaction status |
| 400/422 from invalid input | No | User must correct input |
| 401/403 | No | Needs authentication or proper permissions |
| 429 | Only after proper delay | Respect `Retry-After` if server provides it |

### Backoff and Retry Limits

For transient errors, clients can use exponential backoff and jitter so many clients do not retry simultaneously. Set max attempts, total duration, and stop conditions. Never retry infinitely or leave the UI stuck loading without explanation.

### Idempotency Keys for Write Operations

For creation or payment operations, the client can send an idempotency key for a single intent. The server stores results by key and returns the previous result upon receiving a duplicate request. Design must handle concurrent requests with the same key, differing payloads, and key retention duration.

PRG helps prevent refreshes from re-POSTing after redirects, but it does not replace idempotency. Double-clicks, network retries, or lost responses can still deliver duplicate requests to the server.

## 12. Timeouts and Uncertain Outcomes

Timeouts cover two distinct scenarios:

- The request never reached the server or the server did not process it.
- The server processed and committed it, yet the response did not reach the browser in time.

Clients usually cannot distinguish these two cases from the network error alone. For reads, reloading is typically safe. For writes, show an honest message like "Confirmation not yet received" rather than claiming "Failed to save".

A recovery flow can be:

1. Send write request with a request ID/idempotency key if supported by the use case.
2. On timeout, display an uncertain state.
3. Call an endpoint to read the status of the operation or related resource.
4. If already completed, show the outcome.
5. If definitely not executed, allow resending per safe contract.
6. If indeterminable, instruct the user to wait or contact support with a reference code.

Never treat client-side `AbortController.abort()` as proof the server rolled back a transaction. Cancelling a request in the browser does not guarantee server-side effects were rolled back.

## 13. Network Errors and Offline States

An application may lose connectivity while the user is reading or submitting a form. The UI should distinguish:

- No connection available.
- Request waiting too long.
- Server responded with an error.
- Server confirmed, yet the client failed to update the UI.

For read pages, keep previously loaded data and note that content may be stale. For forms, keep non-sensitive drafts in memory or appropriate storage; once connectivity returns, let users know which data is about to be submitted.

Never automatically sync stale drafts to the server without checking permissions, versions, and conflicts. If the product supports offline-first workflows, design explicit sync queues, idempotency, conflict resolution, and data expiration policies.

## 14. Server Errors and Support Reference Codes

For unexpected errors, users do not need to read stack traces. They need to know the system could not complete the request, how data may be affected, and how to proceed.

A short reference code helps support teams locate matching logs:

```text
We are unable to load the report right now.
Please try again in a few minutes. If the issue persists, send reference code R-7K2P to support.
```

Reference codes should be server-generated, linked to logs/traces, and free of personal information. Never use session IDs, access tokens, or secret data as displayed reference codes.

Server-side logs can store the exception, route, user/tenant ID per policy, request ID, and necessary diagnostic data. Strip passwords, tokens, payment details, and sensitive payloads. Logs must not become full copies of user forms.

## 15. Organizing Error Handling in MVC

A helpful division of responsibilities:

| Component | Responsibility |
|---|---|
| View | Display errors, preserve safe values, show guidance and recovery actions |
| Controller | Receive binding errors, choose HTTP status/view/redirect, prepare error ViewModel |
| Application service | Orchestrate use case, check permissions, raise meaningful application errors |
| Domain Model | Protect invariants and reject invalid state transitions |
| Repository/infrastructure | Translate persistence or integration errors into handleable technical errors |
| Exception handler | Map exceptions to consistent responses and log appropriately |

Do not let Views infer logic from exception names or put all recovery logic in Controllers. Application services should expose use-case-meaningful outcomes/exceptions; the web adapter decides how to present them over HTTP.

### Centralized Handling Example with Spring MVC

`@ControllerAdvice` can handle shared exceptions across multiple Controllers:

```java
@ControllerAdvice
class WebExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ModelAndView handleNotFound(OrderNotFoundException exception) {
        ModelAndView view = new ModelAndView("errors/not-found");
        view.setStatus(HttpStatus.NOT_FOUND);
        view.addObject("message", "This order was not found.");
        view.addObject("nextAction", "Return to the order list.");
        return view;
    }

    @ExceptionHandler(ConcurrentUpdateException.class)
    ModelAndView handleConflict(ConcurrentUpdateException exception) {
        ModelAndView view = new ModelAndView("errors/conflict");
        view.setStatus(HttpStatus.CONFLICT);
        view.addObject("message", "Data was updated elsewhere.");
        view.addObject("nextAction", "Load the latest version before continuing.");
        return view;
    }
}
```

This is a server-rendered example. In real applications, ensure exception handlers do not accidentally override validation errors that need form re-rendering; handle `MethodArgumentNotValidException`, `BindException`, or `HandlerMethodValidationException` according to your Spring version. For APIs, use `@RestControllerAdvice` and structured error responses.

### API Error Responses

Spring Framework supports `ProblemDetail` in compatible versions. An error response can include status, title, detail, and extension fields such as reference codes:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found.");
        problem.setTitle("Resource not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

Do not put raw technical exception messages into `detail`. Displayed information must be controlled and free of SQL, stack traces, or sensitive data.

## 16. Flow-Based Recovery: Order Creation Example

Suppose a user places an order and the server rejects it because a product just went out of stock. The UI should retain still-valid selections, pinpoint the unavailable product, and guide the user to update their cart.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as OrderController
    participant Service as OrderApplicationService
    participant Inventory as Inventory Service
    participant View as View

    User->>Browser: Submit order form
    Browser->>Controller: POST /orders
    Controller->>Service: createOrder(form, currentUser)
    Service->>Inventory: Check inventory
    Inventory-->>Service: One product out of stock
    Service-->>Controller: OutOfStockException
    Controller->>View: Form ViewModel + product error
    View-->>Browser: Re-render form
    Browser-->>User: Keep valid choices and guide quantity adjustment
    User->>Browser: Adjust cart
```

If the order was not created, the message can state clearly "Order was not created because product X just went out of stock." If the system created the order while a secondary step failed, the message must distinguish the order's state from that secondary step. Never say "Order failed" if the order was already saved successfully.

## 17. Distinguishing Errors, Empty States, and Unauthorized States

Three situations can look alike in the UI yet have different meanings:

- **Empty state:** request succeeded, user has access, no matching data exists yet.
- **Error state:** request did not complete due to network, server, or processing failure.
- **No access state:** user is not permitted to view the resource or perform the action.

Order list page example:

| Outcome | UI Content |
|---|---|
| No orders yet | "You have no orders yet. Start by creating a new order." |
| Filters match nothing | "No matching orders found. Try clearing some filters." |
| API failure | "Unable to load order list yet. Please try again later." |
| Unauthorized | "You do not have permission to view this list." or 404 per security policy |

Never display an empty state when a query failed; that makes users think their data vanished. Nor display a "Create new" button if the user lacks permission to create.

## 18. Accessibility of Error UIs

Users may rely on keyboards, screen readers, zoom, or other assistive technologies. Error notifications must work with all of them.

- Associate errors with fields via `aria-describedby`.
- Set `aria-invalid="true"` on invalid fields.
- Use clear headings for error summary regions.
- Provide links to invalid fields when forms have many fields.
- Ensure focus moves sensibly after failed submission.
- Never use color as the sole indicator.
- Use `role="status"` for routine status notices and `role="alert"` selectively for urgent errors needing immediate announcement.
- Avoid creating multiple live regions reading the same content, which repeats announcements to users.
- Keep tab order and control labels clear.

Asynchronous error example:

```html
<div id="save-status" role="status" aria-live="polite"></div>
<div id="save-error" role="alert" hidden>
  Unable to save changes yet. Check your connection and try again.
</div>
```

Do not use `role="alert"` for every minor update. Constant announcements interrupt screen-reader users.

## 19. Security When Presenting and Logging Errors

Errors are a common place to accidentally disclose internal details. Separate user-facing information from technical diagnostics.

### Do Not Expose Internal Details

Never display stack traces, SQL, table names, server paths, environment variables, library versions, or configuration details. Those details can help attackers map system internals.

### Do Not Leak Sensitive Data in Messages and Logs

Do not log passwords, OTPs, tokens, cookies, payment data, or full form payloads. When diagnostics are needed, record request ID, error type, route, and policy-filtered attributes.

### Escape User-Supplied Content

If an error message contains user-entered values, escape it for HTML context. Never concatenate untrusted strings into `innerHTML` or render raw HTML in templates.

### Do Not Use Errors to Confirm Account Existence

For login or password-recovery flows, messages may need to be identical for nonexistent accounts and wrong passwords to prevent account enumeration. Recovery guidance must balance helpfulness with security policy.

### Do Not Turn Reference Codes into Authentication Secrets

Request IDs or support codes are strictly for looking up logs; never grant resource access simply because someone knows that code.

## 20. Testing Recoverability

Tests must verify both backend state and what users see after an error.

| Test Type | What to Verify | Example |
|---|---|---|
| Unit test | Business errors and error mapping | Out of stock yields error with stable code |
| Controller test | HTTP status, View, ViewModel, and redirect | 404 renders not-found page |
| Validation test | Form data preserved safely | Valid fields intact, password cleared |
| Integration test | Transactions and side effects | Pre-commit failure creates no partial order |
| Security test | No internal details or sensitive data leaked | Response contains no stack trace/token |
| Concurrency test | Conflicts detected | Stale version returns 409 and does not overwrite |
| Browser test | Recovery actions work | Reload, re-login, and error links navigate properly |
| Accessibility test | Errors perceptible by keyboard/screen reader | Focus moves to summary and fields describe errors |

Key scenarios to include:

1. Form missing required field: retain safe data and highlight fields to fix.
2. Server returns 500: show friendly message and reference code; no stack trace.
3. Session expired: guide logging back in and never auto-replay sensitive POSTs.
4. Write request times out: status shown as uncertain; do not auto-resend duplicates.
5. Concurrent edits to same resource: conflict detected and reload latest version guided.
6. API returns 429: client respects wait time.
7. Deleted resource: user guided back to list or appropriate page.
8. User input contains HTML/script: rendering the error executes no script.
9. Keyboard user submits invalid form: focus and navigation order remain sensible.
10. Empty state: never used in place of server errors.

## 21. Common Design Mistakes

### Using One Message for All Errors

Users cannot tell whether to edit input, wait, log in, or contact support. Classify errors and provide matching actions.

### Displaying Technical Exceptions

Stack traces and database errors do not help users recover and can leak internal details. Map them to safe messages.

### Wiping All Form Data After Validation Failure

Users are forced to retype everything. Retain non-sensitive fields and attach errors to matching fields.

### Always Offering a "Retry" Button

Retries can duplicate transactions if the first request already committed. Allow retries only when operations are safe or protected by idempotency and status checks.

### Asserting Failure on a Mere Timeout

The server may have processed the request while the response was lost. Report an uncertain outcome and provide status checking.

### Turning Every Error into a 500 Page

Validation, unauthorized, not-found, and conflict all have distinct semantics. Proper mapping helps clients and users recover accurately.

### Showing Empty State on API Errors

Users may mistakenly think their data disappeared. Clearly separate successful empty queries from failed requests.

### Letting the View Access Exceptions or Entities Directly

Views should not decide technical error handling or touch lazy entities. Pass prepared error data and guidance through the ViewModel.

## 22. Process for Designing UI Recovery

When adding an error flow, determine:

1. **Cause:** input error, business rule, permissions, resource, conflict, network, or server?
2. **Operation state:** not run, rolled back, committed, or uncertain?
3. **Data to keep:** which fields are safe to keep, which must be cleared?
4. **Message:** what happened and how is the task affected?
5. **Next action:** edit, reload, log in, wait, check status, or contact support?
6. **HTTP code and ViewModel:** does the response accurately reflect the error category?
7. **Security:** do messages, URLs, flash state, or logs leak data?
8. **Accessibility:** are errors announced, focused, and navigable properly?
9. **Retry/idempotency:** can the operation be resent safely?
10. **Testing:** verify backend outcomes, UI behavior, and edge cases.

## Conclusion

UI recovery helps users understand errors, preserve valid work, and continue through a safe action. Messages must explain what happened, whether the operation was affected, and what the next step is. Recovery approaches must reflect the error category and actual state: edit data, log in again, load a newer version, wait, check status, or contact support.

In MVC, the application layer and Domain Model define errors in business semantics; Controllers or exception handlers map errors to HTTP responses and ViewModels; Views present accessible guidance. Keeping form data safe, separating errors from empty states, handling conflicts, and retrying only when safe make applications both easier to use and protective of data consistency.
