# Preventing Duplicate Submissions and Distinguishing from Idempotent Operation Control

Imagine a user placing an order on a website. They click **Place Order**, yet the page does not respond immediately, so they click again. The browser may send two `POST` requests; if the server treats both as independent requests, the system may create two orders. Another scenario is that the server already created the order, yet the response was lost in transit. The user, SDK, or client may retry the request, and the server may create yet another order.

These two scenarios relate to the same problem but require different layers of defense. The UI can **prevent unintended duplicate user submissions** by disabling the button after the first click. The server can **ensure a repeated operation produces no extra effect** by designing idempotent actions or using idempotency keys. These two mechanisms complement each other, but neither replaces the other.

In MVC, the View manages interaction feedback; the Controller receives requests and validates the contract; the Service orchestrates the action; the Model guards business rules; the Repository and database help ensure consistency under concurrent requests. This lesson separates those responsibilities and guides you in choosing the right solution for HTML forms and APIs.

## 1. Two Concepts to Distinguish

### Duplicate Submission Prevention in the UI

Duplicate submission prevention limits an action from being submitted multiple times due to rapid clicks, repeated Enter presses, or interaction while a prior request is still in flight.

For example, once the user submits a form, the View transitions the button to a **Submitting...** state and disables it. This improves UX, prevents accidental repeated clicks, and signals that the application is processing.

This is a client-side measure. It cannot stop all duplicate requests: users can open multiple tabs, send requests with other tools, browsers or proxies may retry, or a request may be resent after a lost response.

### Idempotency of an Operation

An operation is **idempotent** when executing the same request multiple times produces the same business effect as executing it once. It can be expressed simply in terms of state:

\[
f(f(s)) = f(s)
\]

Where `s` is the initial state and `f` is the operation. After the first execution, subsequent repetitions do not further alter the final effect of that operation.

For example, setting a resource's favorite status to `true` is idempotent: calling it repeatedly still leaves it favorited. Conversely, **toggling** favorite status is not idempotent: the first call turns it on, and the second turns it off.

Idempotency refers to the effect of the operation. It does not require every response to be identical. For instance, the first `DELETE` request may return `204`, and a subsequent one may return `404`, yet the final effect remains that the resource is deleted.

### Quick Comparison

| Criterion | Duplicate Submission Prevention | Idempotency |
|---|---|---|
| Goal | Limit the user from triggering an action multiple times | Ensure repeated requests create no additional business effect |
| Primary location | View or client controller | API contract, Service, Model, and storage layer |
| Approach | Disabling button, pending state, blocking second submit | Designing idempotent actions or using an idempotency key |
| Stops network retries or other clients? | Not guaranteed | Yes, if the server implements the mechanism properly |
| When needed? | Forms or actions prone to rapid repeated triggers | Operations where resending could create duplicate records, payments, or side effects |

A good UI should prevent duplicate submissions for usability. A reliable system must also handle repeated requests on the server, especially for order creation, bookings, payments, or commands with external side effects.

## 2. Where Can Duplicate Requests Come From?

Not all duplicate requests come from a user clicking a button twice.

- **Double click:** the user clicks repeatedly when immediate feedback is absent.
- **Repeated Enter presses:** the form receives multiple submit events.
- **Multiple tabs:** the same form is open in multiple tabs and submitted nearly simultaneously.
- **Refresh or Back navigation:** the browser prompts to resubmit the form or the user repeats the action.
- **Timeout:** the client receives no response and cannot tell whether the server processed the request.
- **Automatic retries:** SDKs, gateways, or proxies configured to retry; job workers may also redeliver messages after transient errors.
- **Message redelivery:** messaging systems may deliver the same event multiple times.
- **Concurrent requests:** two identical requests arrive at the server before the first finishes persisting its result.

Therefore, merely checking an `isSubmitting` variable in JavaScript cannot guarantee data will not be duplicated. That variable exists only within one UI instance and cannot coordinate across tabs, devices, or server processes.

## 3. Responsibilities of Each MVC Layer

Each layer addresses a different part of the problem:

| Component | Responsibility |
|---|---|
| View | Display submitting state, disable controls, and report outcomes |
| Client Controller | Block repeated submit events within the same screen, manage in-flight requests |
| Web Controller | Receive requests, validate data and identity, and forward commands to use cases |
| Application Service | Enforce idempotency policies, coordinate transactions and business logic |
| Domain Model | Guard state rules, e.g., an order cannot be confirmed twice with distinct effects |
| Repository / Database | Persist idempotency key records, enforce unique constraints, and protect concurrent updates |
| External integrations | Pass idempotency keys or deduplication mechanisms to external providers |

```mermaid
flowchart LR
    U[User] --> V[View: disable button / pending state]
    V --> C[Client-side Controller]
    C -->|HTTP request| W[Web Controller]
    W --> S[Application Service]
    S --> I[Idempotency check]
    I --> M[Model / business rules]
    M --> R[Repository / Database]
    R --> S
    S --> W
    W --> C
    C --> V
```

Do not push the entire mechanism into the View or Controller. The View improves interaction; the Service and storage layer handle real duplicate requests that arise in distributed environments.

## 4. Preventing Duplicate Submissions in HTML Forms

For standard HTML forms, listen to the `submit` event. When the form is validly submitted for the first time, mark it as submitting and disable the button. The `submit` event covers both button clicks and pressing Enter inside the form.

```html
<form id="create-order-form" method="post" action="/orders">
    <input type="hidden" name="productId" value="42">
    <label for="quantity">Quantity</label>
    <input id="quantity" name="quantity" type="number" min="1" value="2">
    <label for="customer-note">Note</label>
    <textarea id="customer-note" name="note"></textarea>

    <button type="submit" data-submit-button>Place Order</button>
</form>

<script>
    const form = document.querySelector("#create-order-form");
    const submitButton = form.querySelector("[data-submit-button]");
    let submitting = false;

    form.addEventListener("submit", event => {
        if (submitting) {
            event.preventDefault();
            return;
        }

        submitting = true;
        submitButton.disabled = true;
        submitButton.textContent = "Submitting...";
    });
</script>
```

The browser still performs the first submission using standard HTML behavior. If a subsequent submit happens within the same page instance, the handler blocks the second request. HTML constraint validation runs before the `submit` event, so invalid forms are not locked by this snippet.

This is a UX measure, not a server-side guarantee. If the page is reloaded, another tab is opened, or requests are sent directly, the `submitting` variable has no effect. For forms where JavaScript handles errors without reloading the page, re-enable the button when the request fails so the user can edit or retry.

### When Using Fetch or AJAX

When the client sends requests manually, use a pending flag to block concurrent submissions and `finally` to clean up state:

```javascript
let submitting = false;
// Keep this key unchanged when retrying the same order with the same payload.
let currentAttemptKey = crypto.randomUUID();

async function submitOrder(form) {
    if (submitting) return;

    submitting = true;
    setSubmitButtonDisabled(true);
    showSubmittingState();
    let succeeded = false;

    try {
        const formData = new FormData(form);
        const payload = {
            productId: Number(formData.get("productId")),
            quantity: Number(formData.get("quantity")),
            note: formData.get("note")
        };

        const response = await fetch("/api/orders", {
            method: "POST",
            body: JSON.stringify(payload),
            headers: {
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Idempotency-Key": currentAttemptKey
            }
        });

        if (!response.ok) {
            throw new Error("Could not submit order.");
        }

        const result = await response.json();
        succeeded = true;
        showOrderCreated(result);
        setSubmitButtonLabel("Order Placed");
    } catch (error) {
        showError(error.message);
    } finally {
        if (!succeeded) {
            submitting = false;
            setSubmitButtonDisabled(false);
            hideSubmittingState();
        }
    }
}
```

This snippet illustrates the client flow; `setSubmitButtonDisabled`, `showSubmittingState`, `showOrderCreated`, `setSubmitButtonLabel`, and `showError` are UI helpers the application defines. The AJAX example converts form data to JSON and calls the `/api/orders` API endpoint; direct HTML form submissions can still use a separate `/orders` endpoint. Real applications must send CSRF tokens according to their security setup and handle structured error responses. On success, the button stays disabled until the UI begins a new order. On failure or timeout, the client can retry with the same key and same payload. If the user edits data to form a different intent, generate a new key per the API policy. `finally` clears the pending state when an operation has not succeeded, though it does not tell you whether the server executed the operation.

### Disabling Buttons Without Breaking Accessibility

- Use an actual `<button>` element and the `disabled` attribute while processing.
- Communicate status via text such as "Submitting..." rather than color alone.
- Use a `role="status"` region or appropriate announcement so assistive technologies recognize progress.
- Do not disable required form inputs before the browser collects form data in a way that drops fields.
- When a request fails and the user can retry, restore the button and keep entered data.

## 5. What Post/Redirect/Get Helps With—and What It Does Not Solve

In HTML-rendering applications, the **Post/Redirect/Get (PRG)** pattern is commonly used after processing a form successfully:

1. Browser sends `POST /orders`.
2. Server creates the order successfully.
3. Server returns a redirect, often `303 See Other`, instructing the browser to `GET` the result page.
4. Browser sends `GET /orders/123` and displays the order.

After redirecting, refreshing the result page reloads the `GET` rather than resubmitting the previous `POST` form. PRG reduces duplicate submissions caused by page refreshes.

PRG does not prevent two clicks before the redirect arrives, two tabs submitting the same form, or client retries after a lost response. If the first `POST` created an order yet the redirect response was lost, the client may resend `POST` and create a second order. Hence, PRG and idempotency solve two different layers of the problem.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Controller
    participant S as Service
    participant DB as Database

    U->>B: Submit form
    B->>C: POST /orders
    C->>S: createOrder(command)
    S->>DB: Create order
    DB-->>S: orderId = 123
    S-->>C: Creation succeeded
    C-->>B: 303 Location: /orders/123
    B->>C: GET /orders/123
    C-->>B: 200 HTML
    B-->>U: Display order
```

## 6. Understanding Idempotency in HTTP

HTTP defines idempotent semantics for certain methods. By protocol semantics, sending the same request once or multiple times has the same intended server-side effect.

| Method | Typical Semantics | Example |
|---|---|---|
| `GET` | Safe and idempotent; used for reads | `GET /orders/123` |
| `PUT` | Idempotent; sets resource representation to submitted content | `PUT /users/7/preferences` with `emailNotifications: true` |
| `DELETE` | Idempotent; ensures resource is in deleted state | `DELETE /orders/123` |
| `POST` | Not inherently idempotent; typically creates resources or executes commands | `POST /orders` |
| `PATCH` | Depends on patch semantics; not inherently idempotent | Incrementing quantity by 1 is non-idempotent; setting description to a fixed value can be idempotent |

Crucially, **idempotency belongs to action semantics**, not merely the HTTP method name. A `POST /tasks/42/complete` endpoint can be designed so repeated calls keep the task completed without triggering side effects again. Conversely, a poorly implemented `PUT` endpoint that sends a new email on every call fails to achieve an overall idempotent effect.

`GET` must never cause business state mutations. Reading may write logs or update internal telemetry, but a read request must never accidentally place an order, charge a payment, or alter business state.

## 7. Designing Idempotent Actions from Business Semantics

Whenever possible, design commands around **setting a target state** rather than **toggling state** or **incrementing effects**.

Example with favorites:

| Design | Repeated Requests | Idempotent? |
|---|---|---|
| `POST /favorites/toggle` | Turns on then off | No |
| `PUT /favorites/42` meaning mark as favorite | Always remains favorited | Yes |
| `DELETE /favorites/42` meaning remove favorite | Always remains unfavorited | Yes |

For tasks, `completeTask(42)` can be designed so that if the task is already completed, it returns the current result without changing state again. However, check side effects such as publishing events, sending emails, or creating history entries. If every repeated call emits a "task completed" notification, state may stay unchanged while overall side effects repeat.

Illustrative business logic:

```java
public CompletionResult complete(Instant completedAt) {
    if (status == TaskStatus.COMPLETED) {
        return CompletionResult.alreadyCompleted(this);
    }

    if (status != TaskStatus.IN_PROGRESS) {
        throw new InvalidTaskTransitionException();
    }

    status = TaskStatus.COMPLETED;
    this.completedAt = completedAt;
    return CompletionResult.completed(this);
}
```

The Service emits a completion event only when the result indicates a state transition actually just occurred. If the operation is retried after committing, the later call does not re-emit the business event. In systems with multiple processes or side effects, ensure state persistence and event recording stay consistent, for example via a transactional outbox.

## 8. Idempotency Keys for Retryable Requests

For `POST` actions that create resources or cause non-repeatable effects, clients can send an **idempotency key**—a unique identifier representing one specific operational intent.

Example:

```http
POST /api/orders
Idempotency-Key: 2e9f2c7d-2b2c-4f2b-a3d0-1a7e6f3a8c10
Content-Type: application/json

{
  "productId": 42,
  "quantity": 2
}
```

If the client receives no response and must retry the same operation, it resends the same `Idempotency-Key` and payload. The server recognizes the same intent and returns the recorded result instead of creating another order.

If the user intentionally creates a brand-new order, the client must generate a new key. Never reuse one fixed key for all operations or generate a fresh key on every retry.

An idempotency key identifies **the same intent when the client resends the same key**. It does not automatically detect that two requests with different keys yet identical payloads represent the same intent. If business rules forbid two bookings for the same person and time slot, add a business-key unique constraint such as `UNIQUE(user_id, event_slot_id)`. Likewise, if multiple tabs must represent a single pending operation, the app must share that operation's key or rely on server-side business invariants.

### Lifecycle of a Key

1. The client generates a key when the user starts a new intent, typically a sufficiently unpredictable UUID.
2. The client keeps the key alongside the operation payload while awaiting the result.
3. The server receives the key, determines its scope, and checks whether the request was already processed.
4. If absent, the server claims the key and executes the business logic.
5. The server saves the final result bound to the key.
6. If a request with the same key arrives again, the server returns the stored result or a "processing" response per contract.
7. When a new operation starts, the client uses a new key.

If the UI supports resuming an operation after a refresh or page reopen, store the key with that specific operation's draft—for example in session state or a server-side draft. Clear the key only once the operation finishes or the user starts a new intent. Never reuse an old draft's key for a different order.

### Scope of a Key

Keys should be scoped unambiguously, typically by:

- Authenticated user or tenant.
- Action or endpoint, optionally including HTTP method.
- Idempotency key value sent by the client.

Do not look up a key string globally without scoping by user and action. Scoping prevents collisions across clients and prevents one user from replaying another user's results.

## 9. Server Rules When Receiving Duplicate Keys

The server must define clear responses for each case:

| Case | Typical Handling |
|---|---|
| Key does not exist yet | Record key and process operation |
| Same key, same payload, operation completed | Replay saved status, body, and key response headers |
| Same key, same payload, operation in flight | Wait for completion or return an "in progress" response per contract |
| Same key but different request payload | Reject, typically with `409 Conflict` |
| Key retention expired | Handle per published expiration policy; do not assume old keys live forever |
| Request unauthenticated or unauthorized | Reject per security policy; never leak data of another user's key |

To detect same key with differing payload, the server can store a **request fingerprint** computed from method, endpoint, and normalized data representation. Do not hash raw JSON directly if field ordering or equivalent formatting may differ; hash a canonicalized representation or parsed command.

If a client resends the same key with a different payload, never silently return the old result or execute the new payload. Return a conflict error so the client realizes it misused the key.

## 10. Safely Storing Idempotency Records Under Concurrency

A common implementation stores idempotency records in the database. Illustrative table:

```sql
CREATE TABLE idempotency_record (
    principal_id       BIGINT NOT NULL,
    operation_name     VARCHAR(120) NOT NULL,
    idempotency_key    VARCHAR(128) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    state              VARCHAR(20) NOT NULL,
    response_status    INTEGER,
    response_body      TEXT,
    response_location  VARCHAR(512),
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP NOT NULL,
    PRIMARY KEY (principal_id, operation_name, idempotency_key)
);
```

This is illustrative DDL; JSON types, timestamp syntax, column lengths, and locking strategies should fit your database engine. A primary key or unique constraint is essential so two concurrent requests cannot both claim the same key.

General processing flow:

1. Authenticate user, check permissions, and validate request structure.
2. Compute fingerprint from normalized command.
3. Attempt to insert a record with the key and `IN_PROGRESS` state using an operation guarded by a unique constraint.
4. If insertion succeeds, run business logic inside an appropriate transaction.
5. Save business changes and update the idempotency record to `COMPLETED` in the same transaction when both live in the same database.
6. If insertion fails because the key already exists, read the existing record and compare fingerprints.
7. If fingerprints differ, return a conflict error. If identical and completed, return the stored result. If still in progress, wait or return an in-progress status per contract.

Do not implement a naive "check key absent then insert" without a unique constraint or synchronization. Two requests can both observe absence and both execute the business logic. Claiming the key must be atomic.

A unique constraint on the idempotency key prevents two requests with the **same key** from executing together. It does not replace unique constraints for business rules. If two requests have different keys yet violate the same domain condition, the Service and database must still guard that condition with separate checks or constraints.

When the key record and business changes share the same transaction, competing requests typically wait for the first transaction to commit or roll back; afterward, they read the completed result or take over processing. If you commit `IN_PROGRESS` separately so a second request can immediately read it and return an in-progress status, add a lease/timeout and recovery mechanism for abandoned records if a process crashes. Never leave an `IN_PROGRESS` record stuck indefinitely.

### Which Result Data to Store?

Depending on the contract, the server can store status, body, and meaningful headers such as `Location`. It is unnecessary to store every HTTP response header. Avoid storing or replaying sensitive headers, cookies, tokens, per-request headers, or unneeded personal data. Another option is storing the created resource ID and reconstructing the response from that resource.

### Error Handling and Transactions

The contract should specify which outcomes are remembered. For instance, validation errors before business execution can usually be returned immediately so the client can fix input. Transient failures before transaction commit can roll back the key record too so retries with the same key are allowed. Once committed but with a lost response, the completed record must remain so retries receive the prior result.

No single policy fits every system. What matters is that key state and business effects remain consistent even under concurrent requests or mid-flight crashes.

## 11. Example Orchestrating Idempotency in Spring MVC

The Controller reads the key from the header and passes it to the Service. `IdempotentResult` below is an application-defined abstraction; Spring MVC does not ship a universal idempotency annotation out of the box.

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderApplicationService orderService;

    public OrderController(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal AppUserPrincipal actor) {

        IdempotentResult<OrderResponse> result = orderService.createOnce(
                actor.userId(), key, request);

        return ResponseEntity.status(result.status())
                .location(result.location())
                .body(result.body());
    }
}
```

The Service or a dedicated component handles key claiming, fingerprint comparison, transaction management, and result replay. The Controller should never check an in-memory map to decide whether a key was used, as such maps are not shared across server instances and disappear on restart.

During implementation, decide how to handle missing or malformed keys, how to represent in-progress states, retention duration, status code when same key has a different payload, and which responses are cached for replay.

## 12. When Operations Have External Side Effects

A database transaction alone cannot guarantee an external service is called only once. For example, a Service creates an order in the database and calls a payment gateway. If the gateway charges the card yet the response is lost, the app might retry and attempt another charge.

For external integrations:

- If the provider supports idempotency keys, forward a stable key tied to that intent.
- Persist request states and external transaction IDs for reconciliation.
- Use a transactional outbox when writing business changes and outgoing events in the same transaction.
- Message consumers should deduplicate by event ID or business key.
- Design retry, timeout, and reconciliation flows for cases where it is uncertain whether the provider executed the call.

Do not claim a distributed system guarantees "exactly once" solely from a single method call or local transaction. Real systems combine at-least-once delivery, processing logs, idempotency, and reconciliation to achieve the desired business effect.

## 13. Distinguishing Idempotency Keys from Other Identifiers

Several identifiers look similar yet serve different purposes:

| Identifier Type | Purpose | Prevents Repeated Effects? |
|---|---|---|
| Idempotency key | Identifies the same operational intent to replay results | Yes, when properly enforced by the server |
| Request ID | Identifies one specific request transmission for logs and tracing | Not automatically |
| Correlation ID | Links multiple requests or services within a business flow | Not automatically |
| CSRF token | Proves a state-changing request originates from a valid user context | No |
| Resource ID | Identifies an existing or newly created resource | Not automatically |
| Version / ETag | Detects whether data changed since it was read | Prevents stale overwrites; does not itself deduplicate an intent |

An idempotency key is not an authentication credential and does not replace authorization. The server must still authenticate the caller, check resource permissions, and protect endpoints against CSRF when using session cookies.

## 14. Key Retention Lifetimes and Sensitive Data

Idempotency records must be retained long enough to cover the window during which clients can legitimately retry. Retention depends on operation type, network characteristics, and API SLAs. Deleting keys too early lets late retries produce new side effects. Keeping them forever grows the table unboundedly and retains sensitive responses too long.

When designing retention:

- Publish the guaranteed validity window for keys.
- Run scheduled cleanup jobs for expired records per policy.
- Keep the unique constraint active throughout the protection window.
- Never reuse an old key for a new intent.
- Minimize stored response data; encrypt or restrict access if sensitive data is stored.
- Log key states and replay counts without logging full sensitive payloads.

If a key has expired, the API must explicitly specify whether the server treats it as a new operation or rejects it as expired. Clients should never rely on undocumented behavior.

## 15. Testing Duplicate Submission Prevention and Idempotency

Tests must verify both client UX and server-side business effects.

| Scenario | Expected Outcome |
|---|---|
| Rapid double click on the same form | Client issues only one request during normal interaction |
| Repeated Enter key presses | Guard handles `submit` event, not just `click` event |
| Two tabs submit the same intent with the same key | Server creates only one business effect |
| Two concurrent requests with the same key | Unique constraint or atomic claim prevents double execution |
| Retry with same key and same payload after completion | Server replays stored result |
| Same key with different payload | Server returns conflict error |
| Different keys for two new intents | Both operations process independently per business rules |
| Timeout after server commit | Retrying with same key creates no extra resource or side effect |
| Failure prior to commit | Key state and retry behavior match contract |
| Expired key | Behavior follows published expiration policy |
| Unauthorized user | Cannot access or replay another user's key result |

### Testing the Controller with `MockMvc`

Verify that the idempotency header is required and forwarded to the Service:

```java
mockMvc.perform(post("/api/orders")
        .header("Idempotency-Key", "order-attempt-001")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"productId":42,"quantity":2}
            """))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"));
```

This tests only the Controller boundary. Deduplication requires integration tests against real idempotency storage, especially for concurrent requests and crashes right after commit.

### Testing Business Logic

For naturally idempotent actions such as completing a task, calling the command twice must leave the same final state and emit no duplicate completion event. For actions guarded by idempotency keys, two requests sharing a key must reference the exact same created outcome.

## 16. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Disabling button only on frontend | Requests from other tabs or retries still create duplicates | Add server-side Service and storage protection |
| Using only PRG | Two POSTs can arrive before redirect, or retries after timeout | Add idempotency when actions require protection |
| Generating a new key on each retry | Server treats each retry as a new intent | Keep the same key across retries of one intent |
| Reusing one fixed key across creations | New operations get treated as old ones | Generate a new key per new intent |
| Non-atomic check-then-insert for keys | Concurrent requests both pass the check | Use a unique constraint and atomic key claiming |
| Storing keys in single-instance memory | Lost on restart or misses requests hitting another instance | Store durably in a shared store |
| Reusing key without comparing payload | Client accidentally gets a response for different content | Store fingerprint and reject mismatches with conflict |
| Assuming identical payloads automatically mean one intent | Different keys still produce two effects | Enforce domain invariants via unique constraints or business keys |
| Deduplicating database writes yet sending emails every time | External side effects still repeat | Use outbox, event IDs, and downstream idempotency |
| Treating idempotency key as a security token | Bypasses authentication or permission checks | Authenticate and authorize independently |
| Leaving retention unbounded or unspecified | Unpredictable late retries or unbounded storage growth | Publish TTL and clean up cleanly |

## 17. Choosing a Solution by Action Type

Not every operation requires an idempotency key. Use the following guide:

| Action Type | Typically Suitable Solution |
|---|---|
| Searching or reading data | Use `GET`; produce no business side effects |
| Setting a property to a specific value | Design `PUT` semantics or idempotent command |
| Deleting a resource | Design safe repeatable `DELETE`; define response when already gone |
| Standard resource creation | Prevent duplicate UI submits; consider idempotency key if retries can duplicate data |
| Payments, bookings, issuing commands | Durable idempotency key, transactions/unique constraints, and reconciliation |
| Sending emails or publishing events | Deduplicate by event ID, transactional outbox, or receiver idempotency |
| Business state transitions | Design commands around target state and guard transitions in Model |

Some actions combine all three layers: the View prevents double clicks, the API accepts an idempotency key for retries, and the Model ensures valid final state. The exact mix depends on the action's impact and the risk of repeated execution.

## 18. Implementation Workflow for a Form or Endpoint

When building an operation vulnerable to duplicate submissions, verify in order:

1. How might users trigger the action multiple times?
2. If the same request executes twice, would the business effect change again?
3. Can the action be designed around a target state to be naturally idempotent?
4. What pending state, button locking, and error recovery does the View need?
5. Does PRG fit the HTML form?
6. Which operations require an idempotency key from clients, and how is it retained across retries?
7. How does the server define key scope, fingerprint, in-progress state, replay result, and retention?
8. How does the database guard concurrent key claims via unique constraints or transactions?
9. How are external side effects deduplicated and reconciled?
10. Do tests cover double clicks, retries, concurrent requests, timeouts, and post-commit failures?

Preventing duplicate submissions gives clear UI feedback and cuts accidental repeats. Idempotency protects business effects when the same request runs multiple times. PRG prevents form resubmission when refreshing result pages; idempotency keys let servers recognize one intent across requests; Models and databases protect state and consistency. Separating these layers enables MVC applications to safely handle both everyday interactions and real-world retries and concurrency.
