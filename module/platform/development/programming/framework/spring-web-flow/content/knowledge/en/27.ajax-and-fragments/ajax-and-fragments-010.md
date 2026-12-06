# Preventing Double Submissions and Handling Out-of-Order Responses

On a Spring Web Flow screen, a user may click a button multiple times before the first request finishes. In an AJAX interface, a user may also fire multiple data-reading requests and receive responses in a different order than sent. If every response updates the UI, older data can overwrite newer data. If multiple POSTs act on the same flow execution, the application also risks executing a business action twice or receiving requests based on a flow state that has already changed.

This lesson belongs to the **Ajax and Fragments** chapter of the **SPRING_WEB_FLOW** module. It focuses on coordinating browser-side action controls, server-side request handling, and ordered fragment updates. The goal is to protect multi-step journeys built with states, events, and transitions while keeping the UI consistent under slow networks, rapid clicks, or out-of-order responses.

## Learning Outcomes

After this lesson, you will be able to:

- Prevent a form from sending duplicate requests for the same operation while the prior request is still in flight.
- Distinguish browser-side double-click prevention from business-layer idempotency.
- Discard stale responses from read-only requests once a newer request has started.
- Serialize AJAX commands that mutate flow state or business data.
- Keep execution URLs, event IDs, and request-protection tokens aligned with the current flow.
- Display in-progress states, network errors, and safe retry options.
- Test double clicks, out-of-order responses, retries, and concurrent requests.

## 1. Why Do Repeated Actions and Out-of-Order Responses Cause Bugs?

Suppose an order review screen has a **Confirm** button. The user clicks it twice because the page has not responded yet. The browser sends two POSTs with the same event. If both requests are processed as two independent confirmation intents, the system may record two transactions or fail the second request because the flow execution already transitioned states after the first request.

Another scenario happens when the UI loads independent data slices. The user switches a filter from **All** to **Pending** and then quickly selects **Processed**. The second request may complete before the first one. If the stale response arrives later and still updates the results region, the UI reverts to showing **All** even though the active selection is **Processed**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Server

    U->>B: Select filter A
    B->>S: GET data A
    U->>B: Select filter B
    B->>S: GET data B
    S-->>B: Response B (arrives first)
    B->>B: Display data B
    S-->>B: Response A (arrives later)
    B->>B: Without version check, A overwrites B
~~~

Two separate problems must be solved:

- **Repeated actions:** multiple requests representing the same intent or command. Block redundant triggers in the UI and protect correctness on the server.
- **Out-of-order responses:** an older request's response arriving after a newer response. For display-only data, discard stale responses. For state-mutating commands, control execution order and business outcomes on the server.

Simply disabling the button after the first click is not enough to protect data. Requests can arrive from another tab, another device, a script, or a retry after a network error. Conversely, server-side idempotency alone does not stop the UI from flickering or displaying stale fragments.

## 2. Blocking Duplicate Submissions at the Form

For a form that permits only one submission at a time, set an in-flight flag before starting the request and disable submit buttons. Set the flag synchronously inside the handler so subsequent clicks are blocked before the first request finishes.

HTML example:

~~~html
<form id="checkout-form"
      method="post"
      action="${flowExecutionUrl}">

    <button type="submit"
            name="_eventId_confirm"
            value="confirm">
        Confirm
    </button>
</form>

<div id="checkout-status" aria-live="polite"></div>
<div id="checkout-result"></div>
~~~

JavaScript example illustrating one in-flight request at a time:

~~~javascript
const form = document.querySelector("#checkout-form");
const statusRegion = document.querySelector("#checkout-status");

let submitting = false;

form.addEventListener("submit", async function (event) {
    event.preventDefault();

    if (submitting) {
        return;
    }

    submitting = true;

    const submitter = event.submitter;
    const buttons = Array.from(
        form.querySelectorAll("button[type=submit], input[type=submit]")
    );
    const previousDisabled = buttons.map(function (button) {
        return button.disabled;
    });

    try {
        const data = new FormData(form, submitter);

        buttons.forEach(function (button) {
            button.disabled = true;
        });

        form.setAttribute("aria-busy", "true");
        statusRegion.textContent = "Processing request...";

        const response = await fetch(form.action, {
            method: "POST",
            body: data,
            headers: {
                "X-Requested-With": "XMLHttpRequest"
            }
        });

        if (!response.ok) {
            throw new Error("HTTP " + response.status);
        }

        if (response.redirected) {
            window.location.assign(response.url);
            return;
        }

        const html = await response.text();

        // Update the fragment area only if the endpoint is designed
        // to return the corresponding HTML fragment.
        statusRegion.textContent = "Request processed.";
        document.querySelector("#checkout-result").innerHTML = html;
    } catch (error) {
        statusRegion.textContent =
            "Could not confirm the outcome yet. Please check status before retrying.";
    } finally {
        submitting = false;
        form.removeAttribute("aria-busy");

        buttons.forEach(function (button, index) {
            button.disabled = previousDisabled[index];
        });
    }
});
~~~

The **submitting** flag is set before **fetch**, so subsequent submissions are blocked even before any response arrives. The **aria-busy** attribute and **aria-live** region help assistive technologies announce that the form is busy.

The example uses **FormData(form, submitter)** to include both the name and value of the clicked submit button, such as **_eventId_confirm**. If you must support browsers without that overload, append the submitter's name/value to `FormData` manually. Without the event ID, `FlowHandlerAdapter` may fail to receive the event expected by the transition.

The pattern above assumes the endpoint returns an HTML fragment. If your Spring Web Flow setup uses POST–Redirect–GET for full-page navigation, let the browser follow redirects or use standard form submission. Never inject a full-page response into a fragment area. The AJAX mechanism and response format must align on the application's view/handler side.

## 3. Distinguishing Button Locking from Server-Side Idempotency

Button locking improves UX. It controls only one UI in a single browser tab. The server must still protect side-effecting commands from executing multiple times.

A common approach is issuing an **idempotency key** per business intent. For example, when the user starts confirming an order, the server issues a unique command ID and the form sends it with the request. If the same command is resent due to a double click, retry, or lost response, the service sees the key was already processed and returns the stored result instead of creating a new transaction.

Processing flow:

~~~mermaid
flowchart TD
    A[User confirms] --> B[Form sends command ID]
    B --> C[Service checks idempotency key]
    C --> D{Key already processed?}
    D -->|Yes| E[Return stored result]
    D -->|No| F[Check permissions and business state]
    F --> G[Execute transaction]
    G --> H[Save result with key in transaction]
    H --> I[Return result]
~~~

Command data example:

~~~java
public class ConfirmOrderCommand {
    private String orderId;
    private String idempotencyKey;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public String getIdempotencyKey() {
        return idempotencyKey;
    }

    public void setIdempotencyKey(String idempotencyKey) {
        this.idempotencyKey = idempotencyKey;
    }
}
~~~

The service must check keys within the right scope, typically tied to user/tenant and operation type. The database should enforce a unique constraint so two concurrent requests cannot both pass the check and write two results. Saving the key, outcome, and business change should occur inside one transaction or an equivalent consistency mechanism.

Do not use Spring Web Flow's execution key as an idempotency key. One flow execution can span multiple distinct valid commands such as save draft, confirm, and cancel. An idempotency key represents one specific intent and should be reused when retrying that exact intent; a new command must have a new key.

If the network drops after the server committed yet before the browser received the response, the UI cannot assume the action failed. Query command status or resend with the same idempotency key. Do not generate a fresh key immediately on retry, or the server could treat it as a second transaction.

## 4. Discarding Stale Responses for Read-Only Data Regions

For read-only requests such as loading lists, suggestions, or previews, you can use a request sequence number. Increment it each time the user changes selection. When a response returns, update the UI only if its sequence number is still the latest.

~~~javascript
const resultsRegion = document.querySelector("#search-results");
let latestSearchVersion = 0;

async function refreshResults(query) {
    const requestVersion = ++latestSearchVersion;

    try {
        const response = await fetch(
            "/search/fragment?q=" + encodeURIComponent(query),
            {
                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                }
            }
        );

        if (!response.ok) {
            throw new Error("HTTP " + response.status);
        }

        const html = await response.text();

        // Ignore response if a newer search has already started.
        if (requestVersion !== latestSearchVersion) {
            return;
        }

        resultsRegion.innerHTML = html;
    } catch (error) {
        if (requestVersion === latestSearchVersion) {
            resultsRegion.textContent = "Could not load results.";
        }
    }
}
~~~

For example, search request **A** has version 1 and request **B** has version 2. If response B arrives first, it is displayed. When response A arrives later, the version check fails, so A is ignored.

This pattern is commonly called **latest response wins**. It fits read-only data where the user's newest choice supersedes earlier ones. It is unsuitable for deciding which command executed or committed.

Insert only server-generated HTML fragments where untrusted data is escaped. If the endpoint returns plain text, use **textContent** instead of **innerHTML**. Never interpolate raw user input directly into HTML fragments without proper output encoding.

## 5. Canceling Stale Requests with AbortController

For read-only requests, you can abort the previous request before starting a new one to reduce network load and avoid processing unneeded responses:

~~~javascript
let currentController = null;
let currentVersion = 0;

async function loadPreview(itemId) {
    currentVersion += 1;
    const version = currentVersion;

    if (currentController) {
        currentController.abort();
    }

    const controller = new AbortController();
    currentController = controller;

    try {
        const response = await fetch(
            "/preview/" + encodeURIComponent(itemId),
            {
                signal: controller.signal,
                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                }
            }
        );

        if (!response.ok) {
            throw new Error("HTTP " + response.status);
        }

        const html = await response.text();

        if (version !== currentVersion) {
            return;
        }

        document.querySelector("#preview").innerHTML = html;
    } catch (error) {
        if (error.name !== "AbortError" && version === currentVersion) {
            document.querySelector("#preview").textContent =
                "Could not load preview.";
        }
    }
}
~~~

**AbortController** lets the browser stop waiting or cancel the client-side request. However, aborting `fetch` does not guarantee the server never received the request or stopped processing it. If the request reached the server and a business action ran, browser-side aborting cannot roll back the transaction. Therefore, use request cancellation solely as an optimization for reads or side-effect-free computations; write commands still require idempotency and server controls.

Combining version checks with aborts also covers cases where an older request could not be canceled in time and its response still arrives late. The version check decides which response updates the UI.

## 6. Serializing Events That Change Flow State

Events such as **continue**, **confirm**, **cancel**, or **save** can mutate state, flow-scope data, and business state. Do not fire multiple events in parallel on the same flow execution and rely solely on response order to decide UI state.

For example, a **confirm** request may advance the flow from **review** to **completed**. A **back** request sent almost simultaneously may still carry the old execution key or assume the old state. The outcome depends on which request is processed first and how the application's repository/flow execution lock coordinates concurrent access.

Within a flow control region, allow one in-flight command at a time. After receiving the outcome, update the view or navigate; only re-enable follow-up actions when the flow is in a valid state. If multiple command types must run concurrently, separate them across independent resources/flow executions and define ordering in the business layer.

Practical rules:

- Each flow execution has at most one state-changing event in flight from a given UI at a time.
- After sending an event, temporarily lock navigation buttons that could emit conflicting events.
- When the response is a redirect, navigate to the returned URL or let the browser handle PRG.
- When the response is a fragment, replace only the target area after confirming the request is still the active one.
- When receiving a stale execution or invalid state error, reload flow state via a recovery path; never resend events using an old execution key.
- For business commands that can be retried, use idempotency keys in services and database constraints.

Spring Web Flow's repository or locking mechanism may guard concurrent access to an execution depending on deployment configuration. Even so, that mechanism does not decide which fragment still matches the user's latest selection and does not replace idempotency for side effects. Inspect your actual repository/locking strategy and still enforce UI and business controls at their respective layers.

## 7. Handling Error Responses and Indeterminate States

Not every response is a successful fragment. An AJAX request may receive 401/403, 409, 5xx, or a login page due to session expiration. If the application blindly injects every response into an HTML region, users may see an error page or login screen inside a small box on the page.

Define an explicit response contract:

| Outcome | UI handling |
|---|---|
| 2xx with valid fragment | Verify request is still latest, then replace fragment region. |
| 3xx full-page navigation | Navigate to target URL if endpoint is designed to redirect; do not inject full-page HTML into fragment. |
| 401 Unauthorized | Prompt re-login or navigate to login page. |
| 403 Forbidden | Show appropriate permission/CSRF message; do not retry infinitely. |
| 409 Conflict | Reload business state or inform user that data changed. |
| 5xx or network error | Preserve known state, allow checking outcome before retrying command. |

Especially for confirmation actions, a timeout does not mean failure. The server may have committed the transaction while the response never reached the browser. Use the idempotency key to query or resend the exact same command. The UI should display a **Verifying result** state rather than immediately letting the user create a brand-new transaction.

If a response is discarded as stale, do not show an error to the user. If the latest response fails, show the message in the active region and preserve user-entered inputs whenever possible.

## 8. Testing Repeated Clicks and Out-of-Order Responses

Tests should simulate variable network latency, because race conditions rarely surface when every request finishes quickly and in order.

| Scenario | What to verify |
|---|---|
| Click submit twice consecutively | Only one request is sent from the form while the first is in flight. |
| Two requests with same idempotency key arrive concurrently | Only one side effect is recorded; the other receives the stored result. |
| Read request A sent before B, response B arrives first | Fragment B is shown; response A is ignored. |
| Abort request A then send B | A never updates UI even if its response arrives; B displays if still latest. |
| Confirm and Back triggered consecutively | UI serializes events; flow does not receive two conflicting commands from the same control area. |
| Latest response returns 403 or 409 | Shows proper error/recovery state, does not inject error page into fragment. |
| Connection drops after server commit | Retry with same idempotency key creates no second transaction. |
| Two tabs operate on same profile | Server checks version/business state and rejects conflicting update properly. |

You can use mock services or a test server to inject controlled delays: make request A wait longer than request B, then confirm the UI still shows B's data. For write commands, assert record counts and side-effect call counts in the database or service mock—not just how many times the click handler ran.

In Spring MVC/Web Flow tests, launch a real flow, keeping a valid session and execution URL. Send events in the expected order, check redirect/fragment responses, and assert actions run the exact expected number of times. Add service-layer integration tests for idempotency keys and optimistic locking if multiple users can update the same resource.

## 9. Long-Term Design Principles

Block duplicate clicks in the UI for fast feedback and to avoid redundant requests. Protect side effects on the server with idempotency keys, transactions, and data constraints. For read-only requests, use request versions so only the latest response updates fragments; combine with `AbortController` to save bandwidth without treating aborts as server-side transaction rollbacks.

For events that change flow state, serialize requests within the same control region and handle redirects, stale execution errors, and session states explicitly. For AJAX responses, define a clear fragment contract and update the target region only while the response remains current. This coordination keeps Spring Web Flow journeys stable during fast user interactions, slow networks, or out-of-order completions.
