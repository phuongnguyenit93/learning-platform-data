# Loading, Success, and Error States

A View in a web application does not only present data when everything goes smoothly. When a user opens a page, submits a form, searches, or updates a record, the application needs time to process the request. During that time, data may not yet be ready; the request may complete successfully, return an empty result, or fail due to invalid data, missing permissions, or a temporarily unavailable service.

The View must accurately reflect the state of this process so users understand what the application is doing and what step comes next. Three common states are **loading**, **success**, and **error**. In practice, you should also distinguish an initial state before any request is sent, a success state with no data, and a state where stale data is being refreshed.

In MVC (Model–View–Controller), the Model or business service provides data and processing results; the Controller receives interactions, coordinates requests, and decides the response; the View presents the appropriate state and data. For asynchronous operations in the browser, a client-side controller may manage the request lifecycle and update the View. Regardless of how it is organized, displayed state must reflect actual outcomes from the application—never assume an operation succeeded merely because the user clicked a button.

## 1. Why Does the View Need to Represent State?

Suppose a user opens an order list page. The browser sends a request to the server, and the server checks permissions, queries data, and returns a response. This may take a few milliseconds or several seconds. If the content area stays blank while waiting, users cannot tell whether the page is loading, frozen, or empty. If a request fails while the UI stays unchanged, users may keep acting on stale information.

UI states address several needs:

- **Provide immediate feedback:** let users know the request was sent and is being processed.
- **Explain the outcome:** indicate whether data is ready, no matching records exist, or the operation could not complete.
- **Guide the next step:** allow retrying, fixing input, signing in again, or returning to an appropriate screen.
- **Prevent unintended duplicate actions:** show a busy button state and prevent submitting the same form multiple times while a request is still running.
- **Support accessibility:** announce state changes so screen reader or keyboard users also perceive progress.

State is part of the interaction contract. If the UI reports success before server confirmation, users may believe data was saved even when the transaction actually failed. If the UI shows one generic error for every failure, users will not know whether to fix form fields, request access, or try again later.

## 2. Modeling the State Lifecycle

A data-read request typically transitions through the following states:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Send request
    Loading --> Success: Data received
    Loading --> Empty: Succeeded, no data
    Loading --> Error: Request failed
    Success --> Loading: Full reload
    Empty --> Loading: Reload or change filters
    Error --> Loading: Retry
    Success --> Refreshing: Background refresh
    Refreshing --> Success: Fresh data received
    Refreshing --> Success: Refresh failed, keep stale data
```

State names may vary across frameworks and projects. What matters is that each state has a clear meaning and transitions are driven by actual outcomes.

| State | Meaning | How the View typically responds |
|---|---|---|
| Idle | No request sent yet or no data load needed yet | Show guidance, filters, or initial content area |
| Loading | Request has started but no final result yet | Show spinner, skeleton, or processing message |
| Success | Request completed and has data to present | Show content, results, and valid actions |
| Empty | Request succeeded but no matching data exists | Show empty message and helpful suggested actions |
| Error | Request could not be completed as asked | Show safe message, appropriate-level cause, and recovery option |
| Refreshing | Loading fresh data while stale data remains viewable | Keep existing content, indicate updating, and notify if refresh fails |

`Empty` is a successful outcome, not an error. A search list returning zero matches can be completely normal. `Refreshing` also differs from `Loading`: on initial load, there is no data to show yet; during refresh, existing data can remain visible to prevent unnecessary screen flicker or disappearance.

### 2.1. Request State vs. Full-Page State

An entire page does not always share a single state. An admin page may display already-loaded account info while a history table is still loading. Collapsing everything into one `isLoading` flag can make a minor request hide the whole page or let one area's state overwrite another's.

Scope state by data region or operation:

- The page may have an initial loading state for core data.
- A results table has its own state when the user changes filters.
- A form has its own submitting state when saving.
- An action button can have its own in-progress state independent of the rest of the page.

Each state needs a clear owner. Server-side Controllers own server request outcomes; client-side interactive components manage the progress of asynchronous requests they initiate. Avoid letting multiple components write to one global state without coordination rules.

## 3. Loading State

Loading begins once the application initiates a request and has not yet received a final response. The View needs to let users know content is loading or an operation is in progress.

### 3.1. Choosing an Appropriate Indicator

Several common options exist:

- **Spinner:** suitable for short operations or small areas, such as a saving button.
- **Skeleton:** mimics the layout of incoming content, helpful when loading detail pages or lists with stable structure.
- **Progress bar:** suitable when progress can be estimated, such as uploading a large file. Avoid showing fake percentages when no progress data exists.
- **Text status message:** such as “Loading order list…” or “Saving changes…”, especially helpful when operations may take longer.

Example HTML for a loading content region:

```html
<section id="orders-panel" aria-busy="true">
  <p role="status" aria-live="polite">
    Loading order list…
  </p>
  <div class="orders-skeleton" aria-hidden="true">
    <div class="skeleton-row"></div>
    <div class="skeleton-row"></div>
    <div class="skeleton-row"></div>
  </div>
</section>
```

`aria-busy="true"` tells assistive technologies the region is updating. Content with `role="status"` and `aria-live="polite"` announces status without abruptly interrupting the user. Decorative skeleton blocks should be hidden from the accessibility tree.

### 3.2. Keeping the UI Stable While Waiting

Loading indicators should appear within the exact scope of the request. If the user is refreshing an order table, keep the heading and filters visible while showing progress inside the table region. You do not need to wipe the entire page.

For form submissions, you can temporarily disable the submit button to avoid duplicate submissions. Keep a clear processing message and restore the button if the request fails. If a form has multiple independent actions, lock only the active action rather than disabling the whole page.

Example:

```html
<form id="profile-form">
  <label for="display-name">Display name</label>
  <input id="display-name" name="displayName" required>
  <button id="save-button" type="submit">Save changes</button>
  <p id="save-status" role="status" aria-live="polite"></p>
</form>
```

When submission starts, the View can change the button label to “Saving…” and set `disabled`. Once a result arrives, the View must restore appropriate interactivity. For long-running operations, consider letting users navigate away or clearly stating the operation continues running.

### 3.3. Avoiding Infinite Loading

Requests can stall due to network drops, slow servers, or closed connections. The View should never stay stuck in loading indefinitely without feedback. Clients can set appropriate timeouts, support canceling requests when users leave the view, and transition to an error state once it is clear the request cannot continue.

A client-side timeout only means the client stopped waiting. It does not prove the server did not execute the operation. For write operations such as creating orders or processing payments, check transaction status or use an appropriate idempotency mechanism before retrying when outcomes are uncertain, avoiding duplicate side effects.

## 4. Success State

Success means the request completed and the application has a valid result to present. The View should place data into the right structure, reflect the current state, and enable appropriate next actions.

For instance, when loading order details succeeds, the View can show the order number, line items, total amount, and shipping status. When saving a form succeeds, the View can announce “Changes saved” and update the displayed data.

### 4.1. Distinguishing Populated Data from Empty Data

A successful request does not always mean records are present. For example:

- An order list returns `[]` because the customer has never placed an order.
- A search returns an empty list because no records match the keyword.
- A report page returns valid data where every metric is 0 in the selected date range.

These are Empty cases. The View should explain the state and suggest actions such as adjusting filters, clearing keywords, or creating the first record. Do not display “An error occurred” for a valid empty result.

### 4.2. Success Messages Must Match Confirmed Effects

Messages like “Saved successfully” should appear only after the server confirms the operation took effect. If the client uses optimistic updates to update the UI immediately upon interaction, it must support rolling back or adjusting the UI if the server rejects the change.

For example, when a user marks a task complete, the UI can update status right away for responsiveness. If the server returns an error because someone else modified the task or the user lost permission, the View must resynchronize data and notify the user that the change was not saved.

### 4.3. Displaying Data in Context

The View Model can supply fields prepared for the UI, such as status labels, timestamps in the right time zone, and locale-formatted money. The View should not recalculate business rules from raw data itself. If multiple screens need the same calculation with business meaning, perform it in the Model or business service; the View simply presents the result.

## 5. Error State

Error occurs when a request cannot complete as asked. Causes may stem from invalid input, access permissions, business state, missing records, rate limits, or infrastructure outages. The View must translate technical failures into helpful, safe information for users.

### 5.1. Classifying Errors Before Display

Do not lump every error into one message. Distinguish errors users can fix by editing input, errors requiring permission or context changes, and errors worth retrying later.

| Common outcome or HTTP status | Meaning | How the View can respond |
|---|---|---|
| `400 Bad Request` | Malformed request or protocol-level invalidity | Notify that the request is invalid; do not tell users to retry unchanged |
| `401 Unauthorized` | Unauthenticated or session expired | Guide user to sign in again per application flow |
| `403 Forbidden` | Authenticated but lacks permission | Notify insufficient permission; do not display restricted data |
| `404 Not Found` | Resource does not exist or may not be disclosed | Display a not-found page or appropriate message |
| `409 Conflict` | Current state conflicts with operation | Prompt user to reload data or resolve conflict |
| `422 Unprocessable Content` | Structurally valid data failed business/validation checks | Display error at the relevant field or region |
| `429 Too Many Requests` | Request exceeded rate limit | Advise waiting before retrying; honor `Retry-After` if present |
| `5xx` | Server or downstream service encountered an error | Display temporary outage message and retry guidance when appropriate |

HTTP status codes are signals at the protocol boundary. Specific copy and handling should follow the API contract or application conventions. Not every `400` is a user-fixable form error; nor is every `5xx` safe to automatically retry for write operations.

### 5.2. Helpful Messages Without Leaking Internal Details

Users need to know what happened and what they can do next. They do not need stack traces, SQL statements, hostnames, file paths, or credentials.

Example:

| Do not display | Display instead |
|---|---|
| `NullPointerException at OrderService.java:87` | “Unable to load order details right now. Please try again later.” |
| `SQLState 23505: duplicate key` | “This order code already exists. Please check your details.” |
| `AccessDeniedException: /admin/orders` | “You do not have permission to view this content.” |
| `Connection refused: db.internal:5432` | “The service is temporarily unavailable.” |

Technical details should be logged server-side with a correlation ID or look-up error code. If support assistance is needed, the View can show a non-sensitive reference code for the user to share with support.

### 5.3. Form Validation Errors vs. System Errors Should Display Differently

Input validation errors usually belong to one or more fields. The View should pinpoint which field has an issue, why, and how to fix it. For instance, “Invalid email format” should appear near the email field and be linked via `aria-describedby`.

System errors or non-field errors, such as server unavailability, should appear in a general notification region. Do not clear values the user already entered when a request fails; they may need to edit and resubmit.

Example field error markup:

```html
<label for="email">Email address</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error"
>
<p id="email-error" class="field-error">
  Please enter a valid email address.
</p>
```

`aria-invalid` signals the field currently has an error; `aria-describedby` links the field to its message so assistive technologies announce the context.

### 5.4. Retries Must Be Conditional

A “Retry” button suits transient failures like dropped connections or temporary service unavailability. It will not solve invalid input, missing permissions, or non-existent resources. The View should offer retry only when repeating the operation has a reasonable chance of succeeding without unintended side effects.

For read requests, retrying is usually safer. For write requests, consider idempotency, idempotency keys, transaction status, and response details. If the client loses connectivity after sending an order-creation command, the server may have created the order even though the client never received the reply. Blindly retrying can create duplicate orders.

## 6. Roles of Model, Controller, and View in Managing State

Display state should not become the place where business rules are enforced. Each MVC part has its own responsibility:

| Component | State-related responsibility |
|---|---|
| Model and business services | Manage domain state, validate eligibility, execute or reject operations |
| Server-side Controller | Receive requests, validate input and permissions, invoke use cases, map results or errors to HTTP/View responses |
| View | Present loading, success, empty, and error states; display appropriate data, messages, and actions |
| Client-side controller (if any) | Start/cancel async requests, track progress, and update the View based on responses |

For example, the View may hide the cancel-order button when `canCancel` is `false`. Yet upon receiving a cancel request, the Controller and business layer must still check permissions and order state. Users can craft requests directly without clicking the UI button.

### 6.1. Server-Rendered MVC

In server-rendered applications, each request typically receives a complete HTML response. The Controller invokes a service and selects an appropriate success or error View. While data is loading, the browser generally shows page-level navigation progress; applications can use intermediate pages for long tasks or JavaScript to update a specific region.

Example processing flow:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant C as Controller
    participant S as Application Service
    participant V as View
    User->>Browser: Open order page
    Browser->>C: GET /orders/42
    C->>S: Fetch order details
    alt Processing succeeds
        S-->>C: Order data
        C->>V: Success View Model
        V-->>Browser: Detail page HTML
    else Processing fails
        S-->>C: Error result
        C->>V: Appropriate error Model
        V-->>Browser: Error message HTML
    end
```

In server-rendered MVC, avoid cramming all states into one template if an error page has an entirely different purpose and layout from a success page. Use a shared layout to keep navigation and styling consistent while selecting distinct Views or fragments for each outcome.

### 6.2. Asynchronously Updated UIs

For instant search, load-more pagination, or partial page updates, the browser sends requests after the initial page has rendered. A client-side controller tracks request state and tells the View to render the corresponding region.

Plain JavaScript example:

```javascript
const panel = document.querySelector("#orders-panel");
const status = document.querySelector("#orders-status");
const list = document.querySelector("#orders-list");

async function loadOrders() {
  panel.setAttribute("aria-busy", "true");
  status.textContent = "Loading order list…";
  list.replaceChildren();

  try {
    const response = await fetch("/api/orders");

    if (!response.ok) {
      throw new Error(`Request failed: ${response.status}`);
    }

    const orders = await response.json();

    if (orders.length === 0) {
      status.textContent = "No matching orders found.";
      return;
    }

    for (const order of orders) {
      const item = document.createElement("li");
      item.textContent = `${order.orderNumber} - ${order.statusLabel}`;
      list.append(item);
    }

    status.textContent = `Loaded ${orders.length} orders.`;
  } catch (error) {
    status.textContent =
      "Unable to load order list. Please try again.";
  } finally {
    panel.setAttribute("aria-busy", "false");
  }
}
```

This is a simplified example of state transitions. Real applications should handle authentication, authorization, validation, and server errors separately per the API contract; retry buttons and request cancellation can be added as needed. The code uses `textContent` to insert text, avoiding interpreting server data as arbitrary HTML. Never inject untrusted data into `innerHTML` without safe handling.

`finally` ensures the region is unmarked as busy whether the request succeeds or fails. If the function can be invoked repeatedly in succession, add stale-request handling so late responses do not overwrite newer results.

## 7. Handling Concurrent Requests and Stale Data

A common bug in async UIs occurs when a user changes filters rapidly. Request A is sent first and Request B second, yet B finishes before A. If A arrives late and updates the View after B, the screen displays stale results for the old filter.

Handle this by canceling the prior request or attaching a version token to each load. Example using `AbortController`:

```javascript
let activeController;

async function searchOrders(query) {
  activeController?.abort();
  activeController = new AbortController();

  const response = await fetch(
    `/api/orders?q=${encodeURIComponent(query)}`,
    { signal: activeController.signal }
  );

  if (!response.ok) {
    throw new Error("Unable to search orders");
  }

  return response.json();
}
```

Catch deliberate `AbortController` cancellations separately so you do not mistakenly show error messages to users. Canceling a browser request also does not guarantee the server stopped processing; write operations still require transaction rules and server-side idempotency.

When refreshing data in the background, you can keep stale content visible and display an “Updating” indicator. If the refresh fails, clearly tell users the displayed content is older or show the last updated timestamp. Avoid misleading users into assuming stale content reflects current state.

## 8. States for Forms and Write Operations

Forms often carry their own lifecycle: ready for input, submitting, succeeded, or failed. Error states may include field-level validation errors, business errors, and system errors.

A profile update flow might look like:

1. User enters data; View displays current values.
2. User submits form; Controller receives request and validates input data.
3. Business service checks permissions and update conditions, then saves changes.
4. On success, Controller returns a redirect or success response; View shows updated data and confirmation notice.
5. On validation failure, View preserves valid input and shows field errors; on system failure, View displays a general notice and allows safe retry.

In the Post/Redirect/Get (PRG) pattern, after handling a POST successfully, the server redirects to GET so refreshing does not resubmit the form. Success notices can be stored temporarily in session/flash attributes per framework support. With async APIs, the client updates UI based on the response and must handle uncertain outcomes caused by dropped connections.

Do not rely solely on disabling the submit button to prevent duplicate submissions. The server must still validate data, state, permissions, and safe repeatability because clients can send requests directly or repeatedly.

## 9. Accessibility and Message Quality

States do not just need to look clean; they must be perceivable and understandable. Key principles:

- Use text to convey state, not color or icons alone.
- Place notices near the related content or action.
- Use `role="status"` or `aria-live="polite"` for routine updates; use appropriate alert regions for errors needing immediate attention.
- Maintain logical keyboard focus when opening error dialogs or moving to error pages.
- Associate form errors with their respective fields and include an error summary when multiple fields fail.
- Preserve user-entered data on failure unless there is a clear reason and notice.
- Avoid flickering or jarring layout shifts when transitioning between loading and success.

Messages should be brief, specific, and actionable. “Error” does not help users fix anything. “Postal code must be 5 digits” or “Your session has expired; please sign in again to continue” is far more helpful.

## 10. Testing View States

Tests should cover both happy paths and less frequent states. A page tested only when the API returns normal data may still fail badly when the server is slow, lists are empty, or users lack access.

| Scenario | What to verify |
|---|---|
| Request starts | Loading indicator appears in the right region and busy state is announced |
| Request succeeds with data | Content and actions display properly |
| Request succeeds but empty | Empty state appears and is not treated as an error |
| Validation fails | Errors attach to fields and user input is not lost unexpectedly |
| Unauthorized or session expired | Appropriate message appears without exposing restricted data |
| Server or network failure | Safe message shown; retry appears only when suitable |
| Request canceled or late | No spurious error displayed and newer results are not overwritten |
| Repeated form submissions | UI responds clearly; server guards against duplicate effects |
| Background refresh fails | Stale data is clearly identified rather than presented as fresh |

Combine testing layers:

- **Unit tests for View Models or presenters:** verify data maps to the right states, labels, and messages.
- **Component tests:** verify the View renders properly for `loading`, `success`, `empty`, and `error`.
- **Controller/API tests:** verify HTTP status codes and error/success contracts relied upon by the View.
- **Integration or end-to-end tests:** simulate slow requests, empty data, lost connectivity, expired sessions, and form submissions.

Avoid testing solely via full-HTML snapshots if that makes tests brittle against minor layout tweaks. Focus on content, accessibility roles, interactive states, and observable behavior.

## 11. Common Design Mistakes

**Having only loading and success states.** When a request fails, the UI may hang or fail to explain what happened. Define explicit error paths and recovery mechanisms.

**Treating an empty list as an error.** Zero records can be a valid outcome. Separate Empty from Error so users know whether to adjust filters or retry.

**Using a single page-wide `isLoading`.** A request in a small region can hide or lock the entire UI. Scope state to the specific data area or operation.

**Reporting success before server confirmation.** Leads users to believe changes were saved even when the operation may fail. If using optimistic updates, implement synchronization and rollback.

**Showing raw technical errors.** Stack traces, SQL, or hostnames do not help users and can leak internal information. Map errors to safe messages and log details on the server.

**Retrying every error.** Retrying will not fix bad input or denied permissions; blindly retrying writes can duplicate data. Classify errors and check idempotency.

**Ignoring stale requests.** Late responses can overwrite fresher results. Cancel obsolete requests or check version tokens before updating the View.

**Using color alone to signal state.** Users may not perceive the difference without text or accessibility metadata. Combine text, icons, and semantic markup.

## 12. View State Design Checklist

When building a screen or asynchronous operation, verify:

1. Are idle, loading, success, empty, and error states defined?
2. Is state scoped to the whole page, a content region, or a specific action?
3. Does loading provide clear feedback and prevent unintended duplicate actions?
4. Does success appear only after the outcome is confirmed?
5. Is Empty distinguished from Error?
6. Are errors classified to guide users to edit input, sign in, request permission, or retry?
7. Do messages avoid leaking stack traces, queries, and sensitive data?
8. Do forms preserve valid input on failure and link errors to fields?
9. Could stale requests, timeouts, or retries cause wrong updates or duplicate effects?
10. Can keyboard and screen reader users perceive state transitions?
11. Are success, empty, validation, permission, server error, and canceled request paths tested?

## Conclusion

Loading, success, and error are core states enabling the View to reflect request lifecycles clearly. A solid design also distinguishes idle states, empty results, and background refreshes of stale data; scopes state by region or action; and supplies safe, helpful notices with recovery options. In MVC, the Model and business services decide data and action validity, the Controller coordinates and maps outcomes, and the View presents the states users need to see. Keeping these responsibilities clear and testing all branches makes the UI dependable even when requests are slow or fail.
