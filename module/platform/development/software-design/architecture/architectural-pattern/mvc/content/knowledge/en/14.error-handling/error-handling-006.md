# Designing Error Pages and UI Component Error States

In the **MODEL_VIEW_CONTROLLER** module, errors can appear across multiple scopes: an entire request fails to be processed, a user lacks permission to open a page, part of the data fails to load, or a UI component encounters an error while performing an action. How the application presents errors directly affects whether users understand the situation and can continue their work. A good error page explains what happened, what can still be done, and how to recover safely. A good component error state isolates the failure so that working parts of the interface remain usable.

This lesson belongs to the **Error Handling** chapter. The focus is designing two levels of feedback: **application error pages** and **UI component error states**. We will classify errors, map exceptions and HTTP statuses, organize fallbacks per scope, distinguish loading/empty/error/success, support retries and recovery actions, and look at Spring MVC and web UI examples.

## 1. Errors Have Multiple Scopes

Not every error requires replacing the entire page. When an API call loading a recommendation list fails, account details or main content can still operate. Conversely, when a request matches no route or the user is not allowed to access a resource, the application needs a page-level or request-level response.

Errors can be categorized by scope of impact:

| Scope | Example | Appropriate Response |
|---|---|---|
| Application-wide / infrastructure | Server maintenance, database unavailable | 500/503 page or maintenance notice |
| Request / route | Non-existent URL, unsupported method | 404/405 page |
| Access control | Not logged in, unauthorized | Login page or 401/403 |
| Use case | Cannot cancel shipped order, data conflict | Contextual page or message, typically 409 |
| Form | Malformed email, required field empty | Field-level errors and error summary |
| Component | Chart widget or recommendation table fails to load | In-component fallback, retry button |
| Background job | Export fails after acceptance | `FAILED` job status and next action |

The display scope should be as close as possible to where the user needs to act. A widget error should not wipe out the whole page if the widget is independent. However, do not try to isolate an error when the failed data is a prerequisite for the primary task; in that case, block the action and explain clearly.

### 1.1. Distinguishing Technical Errors from Handleable Errors

Technical errors are incidents like timeouts, lost connections, query failures, or unexpected exceptions. Business-handleable errors are cases where the system understands the request but cannot perform it due to current state, such as an order already shipped and therefore not cancellable.

Users do not need to know stack traces or exception class names. They need to know:

- Which action did not complete.
- Which data was saved or not saved.
- Whether they can retry, edit data, log in again, or contact support.
- Whether they need to reload the page to fetch the latest state.

Detailed technical information belongs in logs and observability tools for operations teams. User guidance belongs on the error page or in the component state.

## 2. Application-Level Error Pages

An application-level error page appears when a request cannot continue along the normal flow or when no smaller UI region can handle the situation. The page should preserve the product's basic branding and layout so users know they are still in the right application.

An error page typically contains:

- A short title expressing the situation.
- A status code or reference code if helpful.
- An explanation at a level users can understand.
- An appropriate next action, such as returning home, logging in, reloading, or contacting support.
- Clear navigation links.
- A correlation ID so support can look up logs when needed.

Not every page needs all of these elements. For instance, a 404 page may only need to state that the page was not found and link back to the list; a 503 page may explain that the service is temporarily unavailable and suggest trying again later.

### 2.1. Common Error Pages

| HTTP status | Meaning | Suggested UI Content |
|---|---|---|
| 400 Bad Request | Invalid or unbindable request | Check submitted input or return to form |
| 401 Unauthorized | No valid authentication credentials | Log in again |
| 403 Forbidden | Authenticated but not permitted | Explain access restriction and contact guidance |
| 404 Not Found | Route or resource not found | Check the URL or return to an appropriate page |
| 405 Method Not Allowed | Path exists but method is unsupported | Go back or use the right action |
| 409 Conflict | Conflict with current state | Reload data and try an appropriate action |
| 413 Content Too Large | Request or file exceeds limit | Choose a smaller file |
| 415 Unsupported Media Type | Submitted content type is unsupported | Submit an accepted format |
| 422 Unprocessable Content | Syntactically valid content failing rules | Fix the indicated fields |
| 429 Too Many Requests | Too many requests sent in a window | Wait as instructed and retry |
| 500 Internal Server Error | Unexpected server error | Incident notice and reference code |
| 502 Bad Gateway | Gateway received invalid upstream response | Try again later or contact support |
| 503 Service Unavailable | Service temporarily unavailable | Try again later; may show maintenance window |
| 504 Gateway Timeout | Upstream responded too slowly | Check state before resending the action |

The status code must reflect the nature of the error per the HTTP contract. Never return `200` for an error page just to avoid status handling on the client; doing so causes monitoring, caches, and clients to misinterpret the outcome.

### 2.2. 401 and 403 Are Not the Same

`401` indicates the request lacks valid authentication. For HTML apps, the server may redirect users to a login page; for APIs, `401` is typically returned with an appropriate challenge mechanism.

`403` indicates the server recognizes the identity but denies access permission. The page can explain that the current account is not allowed to perform the action and instruct the user to contact an administrator.

Do not redirect in a loop back to the login page when the user is already logged in but lacks permission. That hides the real cause and creates a confusing experience.

### 2.3. 404 Can Apply to Both Routes and Resources

Both missing routes and missing resources can return `404`. Some applications also intentionally return `404` instead of `403` to avoid disclosing the existence of resources the user is not allowed to view. If using this policy, apply it consistently to prevent leaks via response differences.

A `404` page should avoid claiming the user deleted the resource if the system only knows it could not find it. The wording should remain neutral: "The page or resource you requested could not be found."

### 2.4. 500 and 503 Need Different Messages

`500` is usually an unexpected error while the server handles a request. Users should receive a generic message, a reference code, and a safe way forward.

`503` fits when the service is temporarily unable to respond, such as maintenance or intentional overload shedding. If an expected duration is known, it may be shared; if not, never invent a recovery time. A `Retry-After` header can guide clients on when to retry.

## 3. Principles for Designing Error Page Content

An error page should be honest, concise, and guide the user toward the next action.

### 3.1. State the Situation and Next Action Clearly

Examples:

| Scenario | Appropriate Message | Action |
|---|---|---|
| Page not found | "This page does not exist or has been moved." | Go to home / list |
| Session expired | "Your session has expired." | Log in again |
| Unauthorized | "The current account does not have permission to view this content." | Go back / contact administrator |
| Server error | "We could not process this request yet." | Try again later, send reference code to support |
| Data conflict | "Information was updated elsewhere." | Load the latest data and review |
| Service maintenance | "The service is temporarily unavailable." | Try again later |

Avoid messages like "Something went wrong" with no context or action. Also avoid blaming the user with phrases like "You did something wrong".

### 3.2. Keep Navigation Useful

Error pages can retain the shared header and footer if they still work and do not depend on the failing service. However, if the main layout itself causes the error, use an independent minimal layout to avoid a rendering loop.

Links such as home, list, help, or login should point to destinations that actually exist. Do not display a "Retry" button if the operation cannot be retried or could cause duplicate side effects.

### 3.3. Do Not Lose User Data

For form errors or failed update actions, preserve valid entered data so users do not have to refill it. Never automatically wipe drafts when the server returns an error.

For page-level errors occurring after a write operation, do not assume the operation did not execute. For example, the server may have saved the order while the response was lost over the network. Before allowing resubmission, check state or use an idempotency key to prevent duplicate orders.

## 4. UI Component Error States

A component typically has its own data lifecycle. For instance, a transaction table might load data on mount, accept new filters, refresh, or paginate. Components should represent distinct states rather than relying on a single `isLoading` boolean.

A basic state model:

| State | Meaning | UI |
|---|---|---|
| idle | Not started or no request yet | Placeholder or instructions |
| loading | Fetching data | Skeleton or spinner |
| success | Valid data present | Main content |
| empty | Request succeeded with no results | Empty state and suggestions to adjust filters |
| error | Request failed | Error message and recovery action |
| refreshing | Updating existing data | Keep old content and indicate refresh |
| partial | Part of the data loaded | Available content plus warning for missing part |

`empty` is not `error`: an API succeeding with an empty list is a valid outcome. `loading` is not an error either: it is a transient state. Separating them prevents the component from showing an "Error" message when the user simply has no data yet.

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: Start request
    loading --> success: Data received
    loading --> empty: Succeeded, no results
    loading --> error: Request failed
    success --> refreshing: Reload
    refreshing --> success: Update succeeded
    refreshing --> error: Update failed, keep stale data
    error --> loading: Retry
    empty --> loading: Change filters / reload
    success --> loading: Change query
    partial --> loading: Load missing part
    loading --> partial: Only part completed
~~~

This diagram is a conceptual model. Applications may use different states, but they must clearly define which transitions are allowed and which data remains retained when a request fails.

### 4.1. Avoid Using Multiple Booleans for All States

A component might have `isLoading`, `hasError`, `isEmpty`, `hasData`, and `isRefreshing`. If flags are not updated together, the component can fall into contradictory states, such as `isLoading` and `hasError` both being `true` with unclear UI rendering.

A discriminated union state or explicit state enum prevents many invalid combinations:

~~~typescript
type LoadState<T> =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "empty" }
  | { status: "error"; message: string; retryable: boolean }
  | { status: "refreshing"; data: T };
~~~

This TypeScript example illustrates the type model. In other frameworks, use a sealed class, enum with associated data, or an equivalent state object.

### 4.2. Keep Stale Data When Refresh Fails

When a user refreshes a table currently displaying data, if the new request fails, it is usually best to retain the old content and report that the latest update failed. Clearing content immediately upon starting a refresh can make users lose context.

Conversely, if the user changes filters to an entirely different query, the old data may no longer represent the new query. In that case, show loading or clear old results according to a clear policy to avoid confusion.

### 4.3. Distinguish Empty State from Error

An empty state should explain why there is no content and suggest the next step:

- "No transactions found for this period."
- "No books match the current filters."
- "You have not created any reports yet."

Provide actions such as clearing filters, creating the first record, or opening documentation. Do not display a retry button for a valid empty result unless there is a reason to reload data.

## 5. Choosing Error Handling Scope: Component, Page, or Application-Wide

Errors should be handled at the smallest scope where safe recovery is possible. They can be divided as follows:

- **Field-level:** error on a single form field, displayed next to the field.
- **Form-level:** error involving multiple fields or inability to save the form.
- **Component-level:** independent widget fails, displaying an in-place fallback.
- **Page-level:** primary page data cannot load or route is inaccessible.
- **Application-level:** unhandled exception or infrastructure error failing the request.

Consider a dashboard page with three widgets: revenue, order count, and recent activity. If the recent activity widget fails, the other two widgets can still render. If authentication expired, the entire page may need to redirect to login. If the primary access-permission API fails, do not continue rendering protected content based on untrusted client caches.

### 5.1. Error Boundaries and Fallbacks

In component-framework UIs, an error boundary or equivalent mechanism can catch render errors in a UI subtree and render a fallback. It does not necessarily catch all asynchronous errors, event handler errors, or server errors; those must be handled in their appropriate places.

A component fallback should:

- State which part cannot be displayed.
- Keep other parts of the page working.
- Provide a retry button if the operation can be retried safely.
- Provide a link or contact guidance when self-recovery is not possible.
- Never infinitely loop rendering the broken component.

### 5.2. Never Swallow Errors Silently

A component should not catch every exception and return an empty list as if the request succeeded. That turns a system failure into an empty state and causes users to make decisions based on missing data.

If a component can operate with partial data, clearly state which part failed to load. If missing data makes results untrustworthy, display an error and block dependent actions.

## 6. Mapping Exceptions to HTTP Statuses and UI

Controllers should not manually construct different error pages for each exception using repeated `try/catch` blocks. A centralized exception handler can convert known errors into consistent statuses and views/responses.

Conceptual mapping example:

| Exception / Scenario | HTTP | HTML MVC | REST API |
|---|---|---|---|
| Binding or validation failure | 400 or 422 per contract | Return form with errors | Error body with field violations |
| Unauthenticated | 401 or login redirect | Login redirect | 401 |
| Insufficient permissions | 403 | 403 page | 403 |
| Resource not found | 404 | 404 page | 404 |
| State conflict | 409 | Contextual page/message | 409 |
| Rate limit | 429 | Retry-later page/message | 429 |
| Unexpected exception | 500 | Generic error page | 500 |
| Service temporarily paused | 503 | Maintenance page | 503 |

Choosing `400` or `422` for validation is an API contract decision; consistency is what matters. For HTML forms, validation errors should generally re-render the form instead of redirecting so field errors and entered values are preserved.

### 6.1. Centralized Handling in Spring MVC

The example below uses `ControllerAdvice` to return error pages for known exceptions:

~~~java
@ControllerAdvice
public class MvcExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ModelAndView handleNotFound(
        BookNotFoundException exception,
        HttpServletRequest request
    ) {
        var model = new ModelAndView("errors/404");
        model.setStatus(HttpStatus.NOT_FOUND);
        model.addObject("path", request.getRequestURI());
        return model;
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ModelAndView handleForbidden() {
        var model = new ModelAndView("errors/403");
        model.setStatus(HttpStatus.FORBIDDEN);
        return model;
    }

    @ExceptionHandler(Exception.class)
    public ModelAndView handleUnexpected(
        Exception exception,
        HttpServletRequest request
    ) {
        var referenceId = UUID.randomUUID().toString();

        // Log exception and referenceId to internal logs.
        var model = new ModelAndView("errors/500");
        model.setStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        model.addObject("referenceId", referenceId);
        return model;
    }
}
~~~

This is an abbreviated example. In real applications, the logger must record the stack trace and correlation ID per policy; never generate a random reference ID without linking it to logs. Avoid catch-all handlers swallowing special exceptions that the framework or security filters must handle.

Note: errors raised in the Spring Security filter chain are usually handled via `AuthenticationEntryPoint` and `AccessDeniedHandler`, because they can happen before the request enters the Controller. `ControllerAdvice` handles exceptions passing through MVC's resolution flow; do not assume it catches all authentication/authorization errors.

### 6.2. Separate API Error Handling

If an application serves both HTML and REST, do not return HTML pages to clients expecting JSON. Use separate advices scoped by package, annotation, or media type.

In modern Spring Framework, `ProblemDetail` can represent errors in the Problem Details format:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
        BookNotFoundException exception
    ) {
        var problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested book was not found"
        );
        problem.setTitle("Resource not found");
        problem.setProperty("code", "BOOK_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
~~~

Response bodies should avoid including technical messages or internal data. APIs can add `code`, field errors, trace references, and documented extension properties.

### 6.3. Do Not Turn Every Exception into 404

If a handler catches every exception and returns `404`, monitoring will miss server failures and clients will mistakenly assume the resource does not exist. Only map exceptions with matching semantics. Unexpected exceptions usually require `500` and full server-side logging.

## 7. Designing Error Page Templates

Error pages should use dedicated templates while reusing shared UI parts when safe. A possible structure:

~~~text
templates/
  errors/
    400.html
    403.html
    404.html
    405.html
    409.html
    429.html
    500.html
    503.html
  layouts/
    main.html
    error.html
~~~

A minimal 404 page:

~~~html
<main class="error-page" aria-labelledby="error-title">
  <p class="error-code">404</p>
  <h1 id="error-title">Page not found</h1>
  <p>
    The address may have changed or the page no longer exists.
  </p>
  <a href="/">Go to home page</a>
</main>
~~~

A 500 page can include a reference code:

~~~html
<main class="error-page" aria-labelledby="error-title">
  <p class="error-code">500</p>
  <h1 id="error-title">Unable to process request</h1>
  <p>The system encountered an issue. You can try again later.</p>
  <p>Reference code: <strong>REF-EXAMPLE</strong></p>
  <a href="/">Go to home page</a>
</main>
~~~

`REF-EXAMPLE` is only a placeholder in this example. The application must pass the actual correlation code recorded in logs.

### 7.1. Error Layouts Should Be Sufficiently Independent

If the error stems from user input, the main layout can be used. If the error occurred inside a layout component itself—for example, a menu depending on a failing service—the error page should use a simpler layout containing only the logo, message, and safe links.

Never let an error template call back into the same service that just failed. If a 500 page tries to load a dynamic menu from a down database, it may fail a second time and fail to render any fallback.

### 7.2. Do Not Include Internal Details in HTML

Do not render:

- Stack traces or exception class names.
- SQL queries and table names.
- Filesystem paths or server configurations.
- Tokens, cookies, session IDs.
- Sensitive request contents.
- Identifying information of other users.

Those details can help attackers understand system architecture. Use a reference code to help look up internal logs.

## 8. Component Error State: Practical Example

Consider a recent books list component. It calls an API on mount, showing loading, empty, data, or error. Users can retry loading when the request fails.

~~~typescript
type Book = {
  id: string;
  title: string;
};

type BooksState =
  | { status: "loading" }
  | { status: "success"; books: Book[] }
  | { status: "empty" }
  | { status: "error"; retryable: boolean };

async function loadBooks(): Promise<Book[]> {
  const response = await fetch("/api/books/recent");

  if (!response.ok) {
    throw new Error("BOOKS_LOAD_FAILED");
  }

  return response.json();
}
~~~

A reducer can drive state transitions:

~~~typescript
type Action =
  | { type: "LOAD" }
  | { type: "SUCCESS"; books: Book[] }
  | { type: "FAIL"; retryable: boolean };

function reducer(state: BooksState, action: Action): BooksState {
  switch (action.type) {
    case "LOAD":
      return { status: "loading" };

    case "SUCCESS":
      return action.books.length === 0
        ? { status: "empty" }
        : { status: "success", books: action.books };

    case "FAIL":
      return { status: "error", retryable: action.retryable };
  }
}
~~~

The UI can render according to state:

~~~typescript
function renderBooks(state: BooksState) {
  switch (state.status) {
    case "loading":
      return renderSkeleton();

    case "empty":
      return renderEmptyMessage("No recent books yet.");

    case "success":
      return renderBookList(state.books);

    case "error":
      return renderErrorPanel({
        message: "Unable to load book list.",
        showRetry: state.retryable
      });
  }
}
~~~

The example focuses on the state model and omits UI framework wiring. In real code, the fetch function dispatches `LOAD` before the request, `SUCCESS` on success, and `FAIL` on error; the retry button invokes the same fetch function again.

### 8.1. Prevent Stale Responses from Overwriting Newer Requests

Suppose a user changes a filter twice in quick succession. The second request finishes first, while the first returns later. If the component applies responses in arrival order, stale results can overwrite newer results.

Use a request sequence or `AbortController`:

~~~typescript
let activeController: AbortController | undefined;

async function loadForFilter(filter: string) {
  activeController?.abort();

  const controller = new AbortController();
  activeController = controller;

  try {
    const response = await fetch(
      "/api/books?category=" + encodeURIComponent(filter),
      { signal: controller.signal }
    );

    if (!response.ok) {
      throw new Error("BOOKS_LOAD_FAILED");
    }

    const books = await response.json();

    if (activeController !== controller) {
      return;
    }

    renderResult(books);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      return;
    }
    if (activeController === controller) {
      renderError();
    }
  }
}
~~~

This snippet shows how to abort older requests and apply results only from the active request. Applications must manage controllers per component instance and clean up when the component unmounts.

## 9. Safe Retries and Recovery

A retry button helps when an error is likely transient, but not every error should be retried.

| Error Type | Auto-Retry? | Appropriate Action |
|---|---|---|
| Connection lost or timeout on reads | Possible, with limit and backoff | Try again later |
| 429 Too Many Requests | Per `Retry-After` or backoff | Wait before trying |
| 500/502/503/504 | Possible for reads or idempotent ops | Bounded retry |
| 400/422 validation | No | Fix input data |
| 401 | Do not loop indefinitely | Log in again or refresh credentials per policy |
| 403 | No | Check permissions |
| 404 | Usually no | Check URL or resource |
| 409 conflict | Do not resend stale data immediately | Load latest state and resolve conflict |
| POST creating payment/order | Never blindly retry | Use idempotency key or check status first |

### 9.1. Exponential Backoff and Jitter

If a service is overloaded, many clients retrying simultaneously can worsen the outage. Exponential backoff increases wait intervals across attempts; jitter adds randomness so clients do not retry in lockstep.

For example, intervals can grow from 1 second, 2 seconds, 4 seconds, capped at a maximum. Retry counts must be finite. For `429` or `503`, respect `Retry-After` if provided by the server.

### 9.2. Retries Must Account for Idempotency

`GET` generally suits retries because it is designed to be safe. `PUT` and `DELETE` have idempotent HTTP semantics, though the application must still guarantee actual effects and responses per contract. `POST` can often create new side effects with each submission.

For order-creation or payment operations, clients can send a unique idempotency key for that intent. The server stores the result by key and returns the same result for duplicate requests within policy scope. Do not generate a new key on each retry of the same intent.

### 9.3. Do Not Retry Business Errors

If the server returns `409` because an order has already shipped, retrying the same request solves nothing. If a form returns `422` due to a missing field, retrying without fixing the input helps nobody. Components should guide users to fix input, reload data, or contact an authorized person.

## 10. Accessibility for Error Pages and Error Components

Errors interrupt user workflows, so notifications must be perceptible in multiple ways.

- Use clear headings so screen readers recognize error pages.
- Place focus sensibly after navigating to an error page or displaying form errors.
- Use live regions such as `aria-live` for asynchronously updated component states.
- Do not rely solely on red color to indicate errors; include text and labeled icons.
- Retry buttons must have descriptive names, e.g., "Retry loading book list".
- Do not automatically redirect or continuously refresh on error.
- Ensure error components are keyboard navigable.
- If an error appears in a modal, manage focus and allow closing or recovery by design.

Component message example:

~~~html
<section aria-labelledby="books-error-title">
  <h2 id="books-error-title">Unable to load book list</h2>
  <p role="status" aria-live="polite">
    Temporary connection failure. Please try again.
  </p>
  <button type="button">Retry loading book list</button>
</section>
~~~

When an error appears immediately after a user action, `role="alert"` can be used for urgent messages needing immediate announcement; avoid using `alert` for minor updates because it can interrupt screen readers excessively.

## 11. Logging, Correlation IDs, and Information Protection

Error pages are what users see; logs are what developers and operators use to investigate. Both channels must link together while carrying different contents.

Logs should include:

- Correlation ID or trace ID.
- Timestamp, route, and HTTP method.
- Error code and exception type.
- User/tenant ID in a log-permitted form per policy.
- Relevant component or use case.
- Failed dependency, response time, and retry count.
- Outcome or transaction state if needed for investigation.

Do not log passwords, access tokens, cookies, session IDs, payment data, or full sensitive request bodies. Logs must have access controls, retention limits, and data masking mechanisms.

A correlation ID can be generated at the gateway or server when a request starts, attached to logs throughout execution, and returned to the client as a non-sensitive reference code. Never use the session ID itself as a public reference code.

## 12. Common Design Mistakes

| Symptom | Consequence | Improvement |
|---|---|---|
| Redirecting all errors to home page | Users lose context and do not understand the cause | Use error pages by status and scope |
| Error pages always return HTTP 200 | Monitoring and clients misread outcomes | Set actual status codes |
| 500 page displays stack trace | Leaks system internals and structure | Generic message and reference code |
| One broken component crashes the whole page | An independent widget blocks other work | Use component-level fallbacks |
| Broken component returns empty list | Failures are mistaken for no data | Distinguish `empty` from `error` |
| Only an `isLoading` boolean | Can create contradictory UI states | Use a state machine or distinct states |
| Infinite retries | Increases load and leaves UI hanging | Limit retries, add backoff and messaging |
| Blindly retrying POST | Creates duplicate orders or payments | Idempotency keys and status checks |
| Form error discards entered input | Users must re-enter everything | Retain safe values and show field errors |
| Catching every exception and ignoring it | Bugs stay hidden and hard to debug | Handle expected errors, log unexpected ones |
| Error indicator relies solely on color | Users struggle to notice errors | Text, icons, and accessibility attributes |
| Fallback calls the failing dependency again | Error page fails repeatedly | Minimal error layout with few dependencies |
| Using the same HTML error page for REST API | JSON clients cannot parse error contract | Separate HTML and API error responses |

## 13. Testing Error Pages and Component States

Tests must verify status codes, content, recoverability, and proper error isolation by scope.

### 13.1. Testing Error Pages

- Missing route returns 404 and renders the right page.
- Unauthenticated users are handled per 401/login policy.
- Unauthorized users receive 403 or 404 per hiding policy.
- Unexpected exceptions return 500 without leaking stack traces.
- Maintenance mode returns 503 and `Retry-After` if present.
- APIs return JSON/`ProblemDetail` instead of HTML.
- Correlation ID in response can be found in logs.
- Error page still renders when the main layout depends on a failing service.

### 13.2. Testing Component States

- Loading renders while the request is in flight.
- Successful response with empty list renders the empty state.
- Successful response with data renders content.
- Failed request renders fallback and appropriate actions.
- Successful retry transitions component back to success/empty.
- Failed refresh retains stale data if required by design.
- Stale requests do not overwrite results from newer requests.
- One broken component does not wipe out independent components.
- Component cleanup cancels requests or watchers on unmount.

### 13.3. Testing Accessibility and Content

- Error page headings follow proper structure.
- Component messages are announced by screen readers.
- Retry buttons have clear names and work via keyboard.
- Errors are not communicated by color alone.
- Messages contain no sensitive data.
- Next actions work and do not create duplicate requests.

## 14. MVC Error Design Checklist

- [ ] Classify errors by scope: field, form, component, page, or application.
- [ ] Error pages reflect actual HTTP status codes.
- [ ] Distinguish `401`, `403`, `404`, `409`, `429`, `500`, and `503` semantically.
- [ ] Error content explains the situation and next action.
- [ ] Error pages do not depend on services that might be failing.
- [ ] No stack traces, SQL, tokens, or sensitive data displayed.
- [ ] HTML MVC and REST API have client-appropriate error formats.
- [ ] Components distinguish `loading`, `success`, `empty`, `error`, and `partial`.
- [ ] Errors are handled at the smallest scope permitting safe recovery.
- [ ] Retries are bounded, backed off, and account for idempotency.
- [ ] Error states have accessible announcements and keyboard support.
- [ ] Correlation IDs connect user-facing responses to internal logs.
- [ ] Tests cover status, templates, fallbacks, retries, stale responses, and accessibility.

Good error design helps users understand the application's current limits without losing context. Application-level error pages handle requests that cannot proceed; component error states isolate failures within a UI section; Controllers and exception handlers map errors to contract-compliant responses; and Views provide clear recovery paths. When these scopes are clearly delineated, an MVC application can fail gracefully and help users continue safely.
