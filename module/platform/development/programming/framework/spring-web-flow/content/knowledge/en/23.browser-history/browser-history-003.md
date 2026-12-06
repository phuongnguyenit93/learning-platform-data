# Form resubmission and requests replaying the same event

## 1. Why can resubmitting a form cause bugs?

In **Spring Web Flow**, users progress through multi-step journeys using **states**, **events**, **transitions**, and sometimes **subflows**. A `view-state` renders a form and pauses execution; the next request supplies data and an event such as `next`, `back`, `confirm`, or `cancel` for Web Flow to continue. This keeps applications from scattering navigation logic across many Spring MVC controllers.

However, the browser and network do not guarantee that **each user action generates strictly one HTTP request**. The following can occur:

- The user clicks the `Confirm` button twice in quick succession.
- The user presses **Refresh** after submitting a form.
- The user clicks **Back**, returns to an old form, and clicks the button again with the same event.
- The browser prompts "Confirm form resubmission" and the user agrees.
- A client, proxy, or user directly resends a POST with the same body.
- Two tabs both submit the `confirm` event from a previous snapshot.

For operations that only compute data, replay may merely waste resources. For operations that create orders, register accounts, send emails, or process payments, **replaying the same event can lead to duplicate side effects** if the application is not designed properly.

> **Core takeaway:** "Same event ID" is not synonymous with "same business execution," and Web Flow **does not guarantee exactly-once** execution for service side effects. You must distinguish between the browser resending a request, the repository restoring an old execution, and the service deciding whether a business command has already been processed.

This lesson belongs to the **Browser History** chapter of the `SPRING_WEB_FLOW` module. It explains the relationship between form resubmission, event replay, **POST–Redirect–GET**, execution keys, snapshots, history policies, form binding/validation, Spring MVC, and flow recovery strategies when errors occur.

After this lesson, you will be able to accurately describe the paths taken on Refresh/Back/resubmit, configure suitable repository and history policies, write flows with clear events, protect operations with side effects using idempotency, and test replay scenarios.

## 2. Two layers of history: browser and FlowExecutionRepository

Web Flow sits between two systems with different concepts of "going back":

| Layer | What does it store? | Does it guarantee an action executes once? |
| --- | --- | --- |
| **Browser history** | URLs, history entries, and sometimes cached pages/forms | No |
| **FlowExecutionRepository** | Active executions and, depending on configuration, execution **snapshots** | No |
| **Flow definition** | Valid states, events, transitions | No |
| **Business database** | Committed business data and constraints | Can guarantee invariants/uniqueness if designed properly |

The browser can go back to **an old page** without calling the server immediately; when the user interacts with that page, the form may carry an **old execution key**. The repository decides whether a corresponding snapshot still exists. If so, the execution can be restored to the old state and receive the event; if not, the request may fail because the key expired or is no longer valid.

A snapshot is **not** an immutable business record. It is a state image for resuming a conversation at a point in time. When restoring an old snapshot, actions triggered afterward may invoke services once again.

### 2.1. Flow ID, execution key, and event ID

Suppose a flow has ID `checkout`:

```text
Flow ID:           checkout
Execution key:     e1s2          (example only)
Event ID:          confirm
Form body:         ... data to bind ...
```

- **Flow ID** locates the definition in `FlowDefinitionRegistry`.
- **Execution key** locates a run/snapshot in `FlowExecutionRepository`; strings like `e1s2` are illustrative only, not a format guaranteed across all repositories.
- **Event ID** indicates the action being requested in the current state.
- **Form fields** carry binding data for the model if the view-state supports it.

Two requests with the same `eventId=confirm` may target **two different executions**, or the same execution at **two different snapshots**. The same event name can also mean different things in different states. Therefore, comparing `eventId` alone is not enough to detect duplicate business commands.

### 2.2. What does "replaying the same event" mean?

A helpful classification:

| Scenario | Sends a new event to server? | Issue to examine |
| --- | --- | --- |
| Reload current GET page | Usually no new navigation event | Does it re-run render actions? |
| Reload page after POST **without** redirect | May prompt to resend the same POST/event | Does it replay the transition/action? |
| Click Back to view a cached page | Not guaranteed to send a new request | Data and key may be stale |
| Resubmit form from an old page | Event is sent again | Does the old snapshot still exist; does the service re-run? |
| Double-click Submit button | Two near-concurrent requests | Execution locking and business idempotency |
| Retry by HTTP client/proxy | May resend identical body | Cannot rely solely on UI |

Not every repeated request is accepted by Web Flow. The outcome depends on execution status, the key, snapshot policy, locking, and whether the event is valid in the restored state.

## 3. Normal processing sequence: POST–Redirect–GET

Spring Web Flow documentation describes the default mechanism when entering a `view-state` as **POST–Redirect–GET (PRG)**: process the form POST, send a redirect to the execution URL, and then the browser issues a GET to render the view.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as FlowHandlerAdapter
    participant F as FlowExecutor
    participant R as Repository
    U->>B: Click Continue
    B->>A: POST /checkout?execution=K1, event=next
    A->>F: resumeExecution(K1, next)
    F->>R: Load execution / snapshot
    F->>F: Bind, validate, transition
    F->>R: Save state and current key K2
    A-->>B: HTTP redirect to execution URL K2
    B->>A: GET /checkout?execution=K2
    A->>F: Get/refresh current view
    F-->>A: Paused view state
    A-->>B: HTML of new step
    U->>B: Click Refresh
    B->>A: GET execution URL K2
    A-->>B: Redisplay view, not replaying previous POST
```

`K1` and `K2` are illustrative symbols; not every implementation issues two different strings at each step. PRG matters because the page the user sees after submitting is loaded via **GET**, so pressing Refresh normally will not prompt to resubmit the just-processed POST.

### 3.1. What does PRG help with?

- Reduces the browser prompting to resubmit a POST form on Refresh.
- Provides a sensible display point for the next step and URL history.
- Helps users encounter fewer "resubmit form" warnings during Back/Forward.
- Separates **event processing** from **view rendering** in many situations.

### 3.2. What does PRG not solve?

PRG does **not** prevent a user from sending **two consecutive POSTs before receiving the redirect**, manually sending the same request, opening an old page and submitting, or retrying from another client. Nor does it prevent two different executions from creating the same order.

Therefore, for `confirm`, `pay`, `register`, or actions with side effects, you need **idempotency at the business layer**, not just changing redirect configuration.

### 3.3. Refresh within the same view-state

If validation fails, the flow may remain in `enterDetails`. According to Web Flow documentation, **non-Ajax** requests by default still redirect even when staying in the same view-state. This is beneficial because Refresh does not have to replay the POST that caused the validation error.

```text
POST event=next, invalid email
  -> Bind/validate reports errors
  -> Still in view-state enterDetails
  -> Redirect to corresponding execution URL
  -> GET re-renders form and error messages
```

Do not infer that "staying in the same state" means the browser is holding onto the direct POST response.

Redirecting while staying in the same view can be disabled in configuration:

```xml
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-attributes>
        <webflow:redirect-in-same-state value="false" />
    </webflow:flow-execution-attributes>
</webflow:flow-executor>
```

The documentation notes this option mainly for certain JSF/Mojarra integration issues. **Do not disable it just to "be faster"**: users may encounter resubmit warnings when Refreshing a response returned directly from a POST.

## 4. How do HTML forms in Spring MVC send events?

When Web Flow uses Spring MVC views, events are typically identified by request parameters:

- `_eventId=next`: a hidden field or parameter with value `next`.
- `_eventId_next`: a submit button name starting with `_eventId_`, with the remainder being the event ID.

Example form structure:

```html
<!-- CURRENT_FLOW_EXECUTION_URL is a placeholder.
     The view engine must substitute the current flowExecutionUrl. -->
<form method="post" action="CURRENT_FLOW_EXECUTION_URL">
    <label>
        Email:
        <input type="email" name="email" required />
    </label>

    <button type="submit" name="_eventId_next">
        Continue
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

`CURRENT_FLOW_EXECUTION_URL` is not a fixed URL. In a real view, use the execution URL that Spring Web Flow has placed into the model/view context to preserve the exact **execution key**. Avoid hardcoding `?execution=e1s1` or manually concatenating strings when the framework already provides the URL.

Suppose the user clicks `next`:

```http
POST /checkout?execution=KEY_CURRENT HTTP/1.1
Content-Type: application/x-www-form-urlencoded

email=student%40example.org&_eventId=next
```

On the server side, `FlowHandlerAdapter` decides whether to launch or resume based on request details. When resuming, the engine looks at the **current state** and processes the `next` event. If a copy of this request is sent again, the same `_eventId` does not guarantee the same outcome: the key may no longer be valid, the snapshot may differ, or validation or business data may have changed.

### 4.1. Browser Back is not the same as the flow's back event

These are two different operations:

- The user clicks the **browser's Back button**: the browser shifts a history entry. The server may receive a GET to an old execution URL, or merely see a page fetched from cache.
- The user clicks the **Back** button inside the form sending `_eventId_back`: Web Flow processes the `on="back"` transition in the current state.

Do not treat them as equivalent. `history` and repository snapshots may enable browser backtracking, but the `back` event in a flow is **intentional business navigation**, usually easier to test and control validation for.

### 4.2. When is there no event?

A request containing only an execution URL without `_eventId`/`_eventId_*` may be handled by the adapter as refreshing/rendering the current view rather than requesting a new transition. Details depend on version, handler, and view technology. In particular, JSF component actions/Ajax decode events differently from plain Spring MVC forms.

## 5. FlowExecutionRepository, snapshots, and old keys

To carry a user across multiple HTTP requests, Web Flow uses `FlowExecutionRepository` to save and restore executions. With an implementation that supports snapshots, a previously displayed point in time can correspond to a continuation key/snapshot that can be retrieved again if not yet evicted.

```mermaid
flowchart LR
    A["GET: edit, key K1"] -->|"POST next"| B["GET: review, key K2"]
    B -->|"POST back (event)"| C["GET: edit, key K3"]
    B -. "Browser Back to old URL K1" .-> D{"Snapshot K1 still exists?"}
    D -->|"Yes"| E["Can restore old state"]
    D -->|"No"| F["Old key / missing snapshot error"]
    E -->|"POST next again"| G["Event is processed again"]
```

**Important:** Having snapshots supports backtracking, yet at the same time it can allow an event to be re-executed from an old state. Handling this must rely on application semantics and policies, not the assumption that having snapshots means Web Flow eliminates duplicates.

### 5.1. Tuning snapshot limits

Spring XML configuration example:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="30" />
</webflow:flow-executor>
```

According to Spring Web Flow documentation:

- `max-executions` limits the number of flow executions **per user session**, across flow definitions.
- `max-execution-snapshots` limits the number of historical snapshots stored **per execution**.
- A value of `0` for `max-execution-snapshots` **disables snapshot storage**: using a key pointing to an unstored snapshot causes backtracking to fail.
- A value of `-1` allows an unlimited number of snapshots in supported configurations; this can consume significant memory and should not be used by default.

A small snapshot limit helps control resources, but also causes users going Back deeply to hit old-key errors. A large limit supports history better, yet increases the chance old states can still be restored.

### 5.2. Should snapshots be disabled to prevent double-submit?

Do not treat `max-execution-snapshots="0"` as a business protection mechanism. It can cause requests using old keys to be rejected, but:

1. It breaks Back/Forward expectations for a multi-step flow.
2. Two requests arriving nearly simultaneously still require locking and transaction handling.
3. Users can create a **new execution** and perform the same business action.
4. A retry can occur before the current key is replaced.
5. Service operations outside the flow are not protected by snapshot policies.

To ensure a `confirm` command does not create duplicate data, you must protect it **at the service/database layer**.

### 5.3. What to understand about locking and multiple tabs?

The repository may use execution locking or snapshot controls to maintain consistency. Even so, never promise that it will automatically reject every duplicate or make services exactly-once.

For example, two tabs holding the same `review` page may submit `confirm` nearly simultaneously. One request may complete and remove the execution; the other may receive an old-key error, or follow a different policy if snapshots remain. Regardless of the outcome, business invariants must be enforced independently.

## 6. Configuring history per transition

Spring Web Flow allows defining history policies via the `history` attribute on `transition`.

### 6.1. history="discard"

```xml
<view-state id="review" view="checkout/review">
    <transition on="cancel"
                to="cancelled"
                history="discard" />
</view-state>
```

According to the documentation, `discard` prevents backtracking to **the view just exited**. It is suitable for cases where the user cancels and should not return to that specific form as a still-resumable step.

### 6.2. history="invalidate"

```xml
<view-state id="review" view="checkout/review">
    <transition on="confirm"
                to="placeOrder"
                history="invalidate" />
</view-state>
```

According to the documentation, `invalidate` prevents backtracking to the view just exited **and all preceding views**. It is commonly useful when crossing an irreversible boundary (such as having confirmed a final step).

```text
editCart  -> review -> confirm -> placeOrder -> completed
             ^          |
             |          +-- history="invalidate" on confirm
             +-- should not be expected to resume via old views
```

Do not confuse this with clearing all browser history on the user's machine: `history` is **Web Flow's policy for execution history/snapshots**, not an API for modifying browser history entries.

### 6.3. Effects and limitations

| Policy | When to use | What it cannot replace |
| --- | --- | --- |
| Default (supports backtracking per repository) | Wizards allowing review and editing of previous steps | Business idempotency |
| `discard` | Do not want to return to the view just exited | Limiting service invocation count |
| `invalidate` | Completing an irreversible step; should not resume via prior views | Transactions/unique constraints |
| Disable snapshots in repository | Intentionally not supporting browser backtracking | Protecting against duplicates from other clients |

Even with `history="invalidate"`, you still need protection against resending a POST before the transition completes, sending commands from another execution, or clients calling the service outside Web Flow.

## 7. Flow example with order confirmation

A `checkout` flow passes through `editCart`, `review`, `placeOrder`, and `completed`. The key point is the **semantics of the confirm event** and a mechanism to identify a stable *order intent*.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.checkout.CheckoutDraft" />

    <on-start>
        <!-- Dedicated server-issued key for this order intent. -->
        <evaluate expression="checkoutService.newOperationKey()"
                  result="flowScope.operationKey" />
    </on-start>

    <view-state id="editCart"
                model="draft"
                view="checkout/cart">
        <transition on="next" to="review" />
        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    history="discard" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="editCart" validate="false" />
        <transition on="confirm"
                    to="placeOrder"
                    history="invalidate" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate
            expression="orderService.placeOrder(draft, operationKey)"
            result="flowScope.receipt" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Here `CheckoutDraft` is an application-defined JavaBean containing data suitable for form binding/validation and repository requirements. `checkoutService` and `orderService` are actual Spring beans provided by the application.

Expected behavior:

1. **Launch** creates an `operationKey` on the server and stores it in `flowScope`.
2. The user enters cart items; `next` transitions to `review` when binding/validation succeeds.
3. `confirm` transitions to `placeOrder`, calling `orderService.placeOrder(...)`.
4. The service uses `operationKey` to look up or create the order strictly once **at the business storage layer**.
5. Upon success, Web Flow ends the execution at `completed`.
6. When the `confirm` request is replayed, the service must return the same result or reject cleanly in a controlled manner, **without creating a new order for the same intent**.

In the example, `result="flowScope.receipt"` receives the data returned by the service; `<transition on="success">` selects the branch based on the action's event outcome. If `placeOrder` throws an exception, it **does not automatically turn into** an `error` event. You must declare appropriate exception handling/flow action outcomes if you want to show a message and recover.

### 7.1. How should the operation key be kept?

An `operationKey` can be a server-generated UUID or hard-to-guess token tied to a **business intent**. It differs from the **execution key**:

| Field | Used for | How long should it live? |
| --- | --- | --- |
| `FlowExecutionKey` | Restoring a flow instance/snapshot | Per repository/session policy |
| `operationKey` / idempotency key | Identifying an order/command at the service | At least until valid retries can no longer create duplicates |
| `orderId` | Identifying the actual saved order | Per business lifecycle |

Do not use the execution key as the default idempotency key: the execution key may change across snapshots, be lost on session expiration, or differ when the user launches a new flow. Use a more stable **business key**, stored in the database along with the operation result, and scope the key by user/tenant.

A new flow may generate a new operation key. Therefore, if the requirement is **a single purchase order** even across reopening the page or switching devices, add a business invariant: for instance, a durably stored `checkoutIntentId` that cannot be paid twice.

### 7.2. Risk when confirm created the order but the response was lost

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant W as Web Flow
    participant S as OrderService
    participant DB as Database
    U->>B: Click Confirm
    B->>W: POST confirm, key K1
    W->>S: placeOrder(draft, operationKey)
    S->>DB: Insert unique operationKey
    DB-->>S: Order #123 created
    S-->>W: Receipt #123
    Note over B,W: Network lost before client receives response
    U->>B: Click Confirm again
    B->>W: Retry POST confirm (possibly old key)
    opt If Web Flow reaches the action
        W->>S: placeOrder(draft, same operationKey)
        S->>DB: Find existing result
        DB-->>S: Order #123
        S-->>W: Receipt #123, no second order created
    end
```

Web Flow may reject the second request because the execution has ended, depending on the repository and adapter. However, **the service must still be able to receive the same operation key and avoid repeating side effects**, because a retry request from another channel or another execution can still arrive.

## 8. Idempotency at the service/database layer

An action is **idempotent** if calling it repeatedly with the same intent does not alter the business outcome beyond what was performed the first time. For order creation, calling it again should return the same order (or an "already processed" status), without creating a second order.

### 8.1. Placing a unique constraint in the database

Design example with PostgreSQL:

```sql
CREATE TABLE orders (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    command_key VARCHAR(120) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_orders_user_command UNIQUE (user_id, command_key)
);
```

Here:

- `user_id` identifies the principal/entity owning the command.
- `command_key` identifies the order intent, corresponding to the operation key.
- `request_hash` helps detect a client reusing **the same key with different content**.
- The unique constraint protects against two transactions simultaneously inserting two orders for the same command.

Service pseudo-flow:

```text
@Transactional
placeOrder(userId, commandKey, draft):
    1. Check permissions and validate draft.
    2. Compute normalized requestHash of business-significant data.
    3. Attempt INSERT order (userId, commandKey, requestHash, ...)
       with unique constraint in database.
    4. If INSERT succeeds: return newly created receipt.
    5. If (userId, commandKey) already exists:
         - If requestHash matches: read and return existing receipt.
         - If requestHash differs: reject key reuse with different payload.
    6. Perform all related side effects using outbox/transaction
       or an appropriate anti-duplication mechanism.
```

The steps above are a **design algorithm**, not a copy-paste runnable Java method. A transaction that encounters a unique violation may be marked for rollback depending on the driver/JPA. In practice, use insert-on-conflict syntax, clear transaction boundaries, or an appropriate retry mechanism rather than catching a constraint error and continuing to use a failed JPA session.

PostgreSQL query example to avoid creating another row when the key already exists:

```sql
INSERT INTO orders (user_id, command_key, request_hash, total_amount)
VALUES (:userId, :commandKey, :requestHash, :total)
ON CONFLICT (user_id, command_key) DO NOTHING;
```

Then read the row by the key pair and check the hash before returning the result. If a transaction has not committed yet or under high concurrency, verify isolation/locking in the actual design.

### 8.2. What about sending emails and calling payment gateways?

A unique constraint in the `orders` table does not automatically prevent the system from sending an email twice or calling a payment API twice. Side effects outside the DB transaction need corresponding mechanisms:

- **Payment gateway:** send an idempotency key through the API if the provider supports it; persist the result/transaction ID and reconcile.
- **Email sending:** use a transactional outbox with a unique event ID; consumers handle duplicates safely.
- **Inventory allocation:** use a reservation command with a unique identifier or database invariants.
- **Distributed systems:** a timeout does not mean the previous request failed; query status before retrying.

Placing duplicate controls **only on the button** or **only in the Web Flow repository** is not enough to protect these side effects.

## 9. Ended flows and resending an old key

When a flow reaches an `end-state`, the repository normally removes the associated execution and snapshots. Thus, a POST carrying the key of an ended execution may encounter `NoSuchFlowExecutionException` instead of resuming like the first time. This is state-protection behavior, but you need to understand how the **Spring MVC adapter** handles it.

According to Spring Web Flow 3.0 documentation, the default `FlowHandlerAdapter` can **handle `NoSuchFlowExecutionException` by launching a new execution**. When a flow ends without committing a final response, the default handler may also redirect to open a new flow.

This can be reasonable for a simple wizard, but for checkout/payments:

- Users might think the previous confirmation **did not succeed** and repeat it in the new flow.
- The new flow may get a new `operationKey`, so idempotency relying solely on the old execution's token is **no longer sufficient**.
- The UI needs to display the **saved business outcome** rather than simply returning the user to the first page.

You should review `FlowHandler`, `FlowHandlerAdapter`, the application's outcome/exception handling, and business goals. You can customize the flow handler/exception handling to direct the user to a "session expired" or "order already recorded" page after querying the result with a valid business identifier.

**Do not automatically replay the `confirm` event when launching a new execution** just to "recover" a failed request. If the first attempt's outcome is unknown, check the command's status in the database first.

### 9.1. Comparing several key errors

| Result on resume | How to interpret | Handling approach |
| --- | --- | --- |
| Valid key, matching current state | Can proceed with event | Bind/validate, process transition |
| Key points to snapshot no longer stored | History was bounded or invalidated | Inform user they cannot resume from the old page |
| Execution expired/session lost | Cannot restore conversation | Re-authenticate/start fresh; use durable draft if available |
| Flow already completed | No active execution to resume | Show business outcome via a separate URL |
| Valid key but event wrong for state | Request does not match current journey | Reject or handle cleanly; do not force transition |
| Concurrent competing requests | Key/snapshot may be stale, repository locks | Retry per idempotent contract, not blindly |

Do not display stack traces or detailed execution key structures to end users. Log safely for investigation and provide a clear recovery path.

## 10. How do Ajax and embedded flows differ?

With Ajax, Web Flow may **skip redirecting when remaining in the same view-state**, so that only the needed fragments are rendered. For flows running in **embedded** mode, the redirect model may differ to avoid reloading the entire page.

This affects how browser Refresh and history behave:

- An Ajax POST can update part of the page without creating a history entry matching the displayed state.
- Pressing full-page Refresh may reinitialize the flow or reload the URL outside the embedded region, depending on integration.
- A client-retried Ajax callback can still resend the event.
- If an Ajax event modifies business data, it also needs idempotency/authorization protection like a regular POST.

Example same-state operation:

```xml
<view-state id="searchProducts">
    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="searchResults" />
    </transition>
</view-state>
```

The `nextPage` event modifies the search criteria and re-renders the fragment in the same state. This is a relatively safe type of action if it only navigates result pages. If replaced with `chargeCard`, replay cannot be allowed merely because the request was sent over Ajax.

## 11. Form binding and validation when the user resubmits

When a user submits a `view-state` with a `model`, Web Flow performs configured binding/validation before transitioning states. Some events must be allowed through even when the form currently has invalid formatting, such as `back` or `cancel`.

```xml
<view-state id="editCart" model="draft">
    <transition on="next" to="review" />
    <transition on="back" to="previousStep" validate="false" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

The difference:

- `validate="false"` skips model validation on that transition, though binding may still occur.
- `bind="false"` skips both binding and validation associated with that transition submit, suitable for `cancel`.
- A `next` event can be blocked when binding/validation fails, causing Web Flow to redisplay the same view.

If the user Refreshes after a validation failure, default PRG helps avoid replaying the POST. If they click `next` again, this is **a new intentional POST**, which must be processed properly and should not be treated by default as a duplicate error.

### 11.1. Avoid writing business data during rendering

`<on-render>` can execute whenever the view is redisplayed, including on GET after redirect or refresh. Do not place **charging payment, creating orders, or sending emails** inside `<on-render>`.

Reasonable example:

```xml
<view-state id="review">
    <on-render>
        <evaluate expression="catalogService.listShippingOptions(draft)"
                  result="viewScope.shippingOptions" />
    </on-render>
</view-state>
```

Unsuitable example:

```xml
<!-- Do not do this: render can re-run on Refresh. -->
<view-state id="review">
    <on-render>
        <evaluate expression="paymentService.charge(draft)" />
    </on-render>
</view-state>
```

Place side effects in explicit action-states/transitions and protect them with idempotency. Even then, events can be replayed, so the service must still check whether the command was already processed.

## 12. Real-world scenario table and handling approaches

| Scenario | User expectation | Appropriate strategy |
| --- | --- | --- |
| Refresh on `review` page after coming from `editCart` | Just review the info again | PRG; current GET does not emit `confirm` |
| Click Back then edit information | Go back to edit | Official `back` transition, snapshot/history if supported |
| Browser Back then resubmit `next` | Continue from old step | Validate key/snapshot and validation; guide back to current flow if stale |
| Validation error and Refresh | Do not resend erroneous POST | Keep default same-state redirect for non-Ajax |
| Double-click `confirm` | Create only one order | Disable UI to reduce duplicates, yet require idempotent service |
| Client retries `confirm` after network drop | Know whether prior order succeeded | Query by operation key and return the same receipt |
| Reload old URL of ended flow | View business result | Dedicated receipt page, do not re-execute action |
| Session expired while filling form | Safely resume or start over | Durable draft persistence/valid recovery, do not arbitrarily replay events |
| Two tabs submit the same event | No duplicate side effects | Unique constraint, transaction, idempotency |
| Ajax callback resent | UI and data remain consistent | Distinguish read/write actions; deduplicate commands |
| Set `history="invalidate"` after confirm | Do not backtrack to prior views | Must test and still protect the service |
| Disable snapshots to save RAM | Clearly explained history behavior | Accept Back limitations; do not treat as duplicate prevention |

### 12.1. A diagnostic workflow for replayed requests

1. **Identify request type:** GET refresh, new POST submit, POST retry, or Ajax.
2. **Read flow ID / execution key / event ID** from the request (log only in safe form).
3. **Check state at request time** and whether the snapshot/key still exists.
4. **Check redirects:** whether the prior POST led to a GET; whether the current view redirects on validation failure.
5. **Check actions:** whether the event leads to a transition or action-state carrying side effects.
6. **Check business operation key:** whether the duplicate request already has a durable result.
7. **Check transactions/constraints and external side effects:** whether the service repeated work or returned the existing result.
8. **Check recovery UX:** whether already-processed/expired messages and result links are clear.

Avoid drawing conclusions solely from how many times `confirm` appears in logs. If two requests were received but the service returned the same receipt and only one order exists, the business protection worked.

## 13. Testing form resubmission and event replay

Testing must occur at three levels.

### 13.1. Flow state machine tests

Use Spring Web Flow testing support appropriate for your version to:

- Start `checkout`, verify at `editCart`.
- Send `next` and reach `review`.
- Send `back` and verify draft data remains intact.
- Send `confirm` in `review`, verify `orderService.placeOrder` is called and the flow ends.
- Attempt the `confirm` event in an invalid state, verify no order is created.
- Test validation failure, ensuring `confirm` or `next` has not called the business service before becoming valid.

These tests only verify states/events; they do not yet prove HTTP responses/redirects and repository snapshots work properly.

### 13.2. HTTP integration tests with real sessions

With `DispatcherServlet`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and a real repository configuration, verify:

| Test case | What to assert |
| --- | --- |
| `GET /checkout` | Launches flow, renders first page with execution URL/key |
| Valid POST `next` | Redirects to new execution URL; GET renders `review` |
| Invalid POST `next` | Does not leave view; validation errors render after appropriate redirect |
| Press Refresh after PRG | Only GETs the view, does not resend prior POST event |
| Browser Back then POST `next` with old key | Behavior matches snapshot/history policy |
| POST same `confirm` twice | At most one business order; controlled second response |
| Two tabs submit `confirm` concurrently | Unique constraint guarantees only one order |
| Small/`0` snapshot limit | Old key causes expected stale behavior |
| `history="invalidate"` | Cannot resume invalidated views |
| Session timeout | Recovery message; does not re-invoke service automatically |
| Flow completed and refresh old URL | Navigates to result or sensible entry point, creates no new order |

### 13.3. Idempotency tests independent of Web Flow

This is the most important test for actions with side effects. Try calling `OrderService.placeOrder` twice with **the same `operationKey`** and same payload:

```java
// Pseudo-test: OrderService and test database have been initialized.
Receipt first = orderService.placeOrder(draft, operationKey);
Receipt second = orderService.placeOrder(draft, operationKey);

assertEquals(first.orderId(), second.orderId());
assertEquals(1L, orderRepository.countByOperationKey(operationKey));
```

Next, create two threads/transactions calling the same key concurrently, and try calling the old key again with a different payload. When the payload differs, the service must report an incompatibility error rather than silently creating a new order or returning a receipt that does not match the request content.

`operationKey` in the pseudo-test is a variable created by the test fixture; the classes `Receipt`, `CheckoutDraft`, and `OrderService` are application domain code, not built-in Spring Web Flow APIs. For payments/emails, corresponding tests are needed at the provider/outbox boundary.

## 14. Security and limitations to keep in mind

**Do not trust client-sent events.** `_eventId=confirm` is just HTTP input. You must verify current state, form validation, authentication, and action permissions in the service. Do not use a client-editable hidden input to mark payment as completed.

**The execution key is not an authorization token.** Even if the key is hard to guess, a request must still bind to the right session/principal and user-owned data. Do not log raw keys in public places or put them in URLs sent to third parties.

**CSRF is still required.** Web Flow form POSTs must be protected by CSRF tokens according to the active Spring Security configuration. An idempotency key does not replace CSRF protection.

**PRG is a UX optimization, not an exactly-once transaction.** It reduces the chance of browser Refresh auto-resubmitting, but network retries, backtracking, and multiple tabs can still replay the same event.

**Snapshot history is a convenience, not a business audit log.** To audit who ordered what and when, store durable audit/business events in the database; do not use execution snapshots for reconciliation.

**Do not replay an action with an unknown outcome.** When a response is lost, query the command status by business key instead of immediately calling `confirm` again with a new token.

## 15. Implementation checklist

1. Identify which states collect forms, which events only navigate, and which events produce side effects.
2. Keep default PRG when appropriate; only adjust `redirect-in-same-state` when there is a tested integration need.
3. Submit forms to the current `flowExecutionUrl` and use event IDs by convention.
4. Choose execution/snapshot limits based on Back needs and server resources.
5. Use `history="discard"` or `history="invalidate"` to control backtracking at appropriate points.
6. Maintain a separate **operation key** per business intent, not relying solely on execution keys.
7. Apply unique constraints and transactions for write operations; verify matching payloads on duplicate keys.
8. Use outbox/provider idempotency for emails, payments, or external side effects outside the DB.
9. Design business result pages so Refresh does not trigger additional actions.
10. Test HTTP retries, Back, multiple tabs, session timeouts, invalid forms, and real concurrency.

### Self-study questions

1. What is the difference between a browser Refreshing a GET after PRG and confirming a POST resubmission?
2. When two requests carry the same `_eventId=confirm`, why can you not yet conclude they are the same business command?
3. Can an old execution key still be resumed? What conditions determine this?
4. Why is `max-execution-snapshots="0"` not a complete solution for double-submit?
5. How do `history="discard"` and `history="invalidate"` differ in effect?
6. If validation fails while the flow stays in the same view-state, how can default PRG help?
7. Why does a completed flow need its own business result page?
8. What can the default `FlowHandlerAdapter` do when receiving `NoSuchFlowExecutionException`, and how does this affect UX?
9. Why should an idempotency key differ from a Web Flow execution key?
10. An order creation committed, but the response was lost on the network; how should the service handle a retry?
11. Should two tabs submitting `confirm` be protected in Web Flow or the database? Why?
12. Why shouldn't `paymentService.charge(...)` be called in `on-render`?

## References

- [Spring Web Flow 3.0.0 Reference Guide — View Backtracking](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_view_backtracking)
- [Spring Web Flow 3.0.0 Reference Guide — Tuning Flow Execution Persistence](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_tuning_flow_execution_persistence)
- [Spring Web Flow 3.0.0 Reference Guide — Signaling an Event from a View](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_signaling_an_event_from_a_view)
- [Spring Web Flow 3.0.0 Reference Guide — Embedding a Flow on a Page](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_embedding_a_flow_on_a_page)
- [Spring Web Flow 3.0.0 Reference Guide — Redirect in the Same State](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_redirect_in_the_same_state)
- [Spring Web Flow 3.0.0 Reference Guide — Flow Handling Workflow](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_flow_handling_workflow)
- [Spring Web Flow 3.0.1 Javadoc — NoSuchFlowExecutionException](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/NoSuchFlowExecutionException.html)

These examples aim to distinguish the behaviors of Web Flow, browsers, and business logic. When applying them in a project, cross-check your actual Spring Web Flow/Spring MVC version, repository implementation, redirect policy, validation, CSRF, and transaction constraints.
