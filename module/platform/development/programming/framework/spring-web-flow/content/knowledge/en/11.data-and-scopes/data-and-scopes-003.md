# `flowScope` and Data of a Flow Session in Spring Web Flow

In a multi-screen registration, checkout, or booking process, users enter data on the first step, review it on a later step, and may go back to edit it. An ordinary HTTP request ends after each form submission; data stored in request scope does not automatically follow the user through the entire journey. **Spring Web Flow (SWF)** solves this with scopes tied to the flow lifecycle, where **`flowScope`** stores information used across multiple states within **one flow session**.

This lesson belongs to the **Data and Scopes** chapter of the `SPRING_WEB_FLOW` module. The focus is on how to initialize, read, write, and release data in `flowScope`; distinguish a flow session from a flow execution and an HTTP session; and integrate form binding/validation, actions, subflows, testing, session management, and recovery when a flow encounters errors.

## 1. Distinguishing Flow Execution, Flow Session, and `flowScope`

When a user starts a flow, SWF creates a **flow execution**: a single run of a web journey, which may consist of a root flow and subflows. Within an execution, each time a flow is activated there is a corresponding **flow session**. When a parent flow invokes a child flow, the child flow gets its own flow session and returns results to the parent flow once finished.

`flowScope` is a key/value data area bound to **the active flow session**. States within the same flow session can read and modify values in this area together. When the flow session ends, its scope ends semantically for that execution.

| Concept | Scope | Example |
|---|---|---|
| **Flow definition** | Blueprint of states, events, and transitions | XML file defining `checkout` |
| **Flow execution** | One run of a journey, possibly containing subflows | Buyer A placing an order |
| **Flow session** | One activation of a flow on the execution stack | Flow `checkout` or subflow `selectShipping` |
| **`flowScope`** | Data of the current flow session | `orderDraft`, `deliveryOption` |
| **HTTP session** | User's HTTP session in the servlet container | Login session and possibly the storage holding flow executions |

Two logged-in windows/tabs can launch two **different flow executions**. Both live in the same HTTP session, yet each execution has its own `flowScope`; the model in wizard A is not automatically the model in wizard B. Conversely, if two tabs share the URL of **the same execution**, they may interact with related snapshots, so you must test repeated submissions or stale requests.

~~~mermaid
flowchart TD
    B["Browser: start checkout"] --> E["Flow execution"]
    E --> P["Parent flow session: checkout"]
    P --> PS["flowScope: orderDraft"]
    P --> V1["view-state: enterAddress"]
    V1 -->|"next"| V2["view-state: review"]
    V2 -->|"back"| V1
    P --> S["subflow-state: selectShipping"]
    S --> C["Child flow session: shippingFlow"]
    C --> CS["Child flow's own flowScope"]
    C --> X["end-state: selected"]
    X -->|"output / outcome"| P
    P --> F["end-state: completed"]
~~~

Note: `conversationScope` can be shared across a parent flow and its subflows within the same conversation, but the parent's and child's `flowScope`s **are not a shared map**.

## 2. Lifecycle of a Variable in `flowScope`

The lifecycle can be viewed in sequence:

1. **Flow starts:** SWF creates a flow session and initializes data declared via `<var>` or `<on-start>` actions.
2. **View-state renders:** the view reads the model in `flowScope` to display form values.
3. **POST/event received:** form binding updates the model and configured validators check the data.
4. **State transition:** data remains available when moving to another view in the same flow session.
5. **Going back:** the previous view can re-render previously entered data without creating a new request-scoped model.
6. **Subflow call:** the child flow has its own scope, receives data via input, and returns data via output.
7. **Flow ends:** upon reaching an end-state, the flow session ends; do not continue treating `flowScope` as permanent storage.

Manual actions may also update or remove variables before the flow finishes, so never assume every key is always present.

### 2.1. Initializing with `<var>`

Example checkout flow using an `OrderDraft` DTO with fields `deliveryAddress`, `deliveryInstructions`, and `customerEmail`:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <var name="orderDraft"
         class="com.example.checkout.OrderDraft" />

    <view-state id="enterAddress"
                view="checkout/enter-address"
                model="orderDraft">
        <transition on="next" to="review"
                    bind="true" validate="true" />
        <transition on="cancel" to="cancelled"
                    bind="false" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="enterAddress" />
        <transition on="confirm" to="placeOrder" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="orderService.placeOrder(flowScope.orderDraft)" />
        <transition on="success" to="completed" />
        <transition on="failure" to="orderError" />
    </action-state>

    <view-state id="orderError" view="checkout/order-error">
        <transition on="back" to="review" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
~~~

`<var name="orderDraft" .../>` declares a flow variable, instantiated from the provided application class and accessible via `flowScope.orderDraft`. `OrderDraft` must provide an appropriate instantiation mechanism (such as a no-arg constructor) and getters/setters for binding. `model="orderDraft"` identifies the form object operated on by the view-state.

Each time the user moves between `enterAddress` and `review`, the flow session has not ended, so `orderDraft` is retained. This does not mean SWF automatically persists an order record to the database. The flow only persists when the designed action/service step runs; the service must verify business preconditions itself and return outcomes matching `success` or `failure`.

### 2.2. Initializing from a Service in `<on-start>`

If a draft needs to be built from server-side data, you can use:

~~~xml
<on-start>
    <evaluate expression="draftService.createForCurrentUser()"
              result="flowScope.orderDraft" />
</on-start>
~~~

This is an **alternative** to initializing `orderDraft` via `<var>` in the previous example; choose one clear initialization strategy. `draftService` is a business bean that must be registered. If it returns `null` or throws an exception, the application needs an error-handling path before the next step accesses the model.

## 3. Reading, Writing, and Checking Data with Flow Expressions

In flow XML, expressions can explicitly reference the scope being used. Common patterns:

| Task | Example | Result |
|---|---|---|
| Read entire draft | `flowScope.orderDraft` | Current draft object |
| Read a field | `flowScope.orderDraft.deliveryAddress` | Entered delivery address |
| Write a scope flag | `<set name="flowScope.reviewSeen" value="true" />` | Marks that the review page was seen |
| Store a computation result | `<evaluate expression="quoteService.quote(flowScope.orderDraft)" result="flowScope.quote" />` | Uses quote in later steps |
| Check a condition | `flowScope.orderDraft != null` | Guard before accessing fields |

Example of a decision-state reading flow data:

~~~xml
<decision-state id="checkAddress">
    <if test="flowScope.orderDraft != null and
              flowScope.orderDraft.deliveryAddress != null"
        then="review"
        else="enterAddress" />
</decision-state>
~~~

Here, the `and` operator uses **short-circuit** evaluation in SpEL: the right-hand side is evaluated only when the left-hand side is true. The `else` branch handles intentionally missing data; if the expression throws an exception due to a service failure or another property access issue, `else` does not automatically catch exceptions.

`<set>` and `<evaluate>` syntax must only be used in valid locations in the flow definition, such as action hooks or transitions, according to the schema of your SWF version.

### 3.1. Request Parameters Are Not Validated Data

Setting form values directly onto the draft like this can bypass desired checks:

~~~xml
<set name="flowScope.orderDraft.quantity"
     value="requestParameters.quantity" />
~~~

`requestParameters.quantity` is supplied by the client and may be forged or mistyped. For form data, use `view-state` binding and validation; for sensitive fields like `unitPrice`, `ownerId`, or `paid`, the service must obtain values from trusted sources and never expose those fields as client-editable properties.

## 4. Form Binding Updating a Model in `flowScope`

One advantage of `flowScope` is that the same model can be bound across multiple HTTP requests. For instance, `enterAddress` declares:

~~~xml
<view-state id="enterAddress"
            view="checkout/enter-address"
            model="orderDraft">
    <transition on="next" to="review"
                bind="true" validate="true" />
    <transition on="cancel" to="cancelled"
                bind="false" />
</view-state>
~~~

In JSP using Spring Form tags:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="orderDraft">
    <label for="deliveryAddress">Address</label>
    <form:input path="deliveryAddress" id="deliveryAddress" />
    <form:errors path="deliveryAddress" />

    <label for="deliveryInstructions">Delivery Instructions</label>
    <form:textarea path="deliveryInstructions"
                   id="deliveryInstructions" />

    <button type="submit" name="_eventId_next">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
~~~

In real JSPs, `${flowExecutionUrl}` is the `flowExecutionUrl` expression exposed by SWF to the view; use the active flow execution URL, which carries the execution key, rather than building a static URL manually. If Spring Security CSRF protection is enabled, the form needs a valid token per configuration; this snippet focuses solely on binding.

Processing flow when the user clicks **Next**:

1. The request includes form data and event ID `next`, posted to the current execution URL.
2. SWF matches the `on="next"` transition on `enterAddress`.
3. Binding populates fields onto `orderDraft` and runs configured validation rules.
4. If valid, the flow moves to `review`; if validation fails, the framework normally re-renders the input view with errors without advancing to review.
5. When emitting `back`, the input screen re-displays the values preserved in the same flow session.

`bind="false"` on the `cancel` transition lets users cancel an incomplete or invalid form without being forced to fill in every field.

### 4.1. Model Retention Does Not Mean Durable Persistence

If the user clicks **Back**, `orderDraft` is still in `flowScope`, so the screen can display the entered fields. However, if the flow execution has ended, the session expired, or snapshots are unavailable, do not expect to recover the draft using the old URL.

To let users pause today and resume tomorrow, persist the draft to a database with a `draftId`, then reload it via a service after verifying identity and ownership.

## 5. Accessing `flowScope` from a Java Action

A Java action implementing the `Action` interface can work with flow scope through `RequestContext`:

~~~java
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class VerifyDraftAction implements Action {

    private final DraftPolicyService draftPolicyService;

    public VerifyDraftAction(DraftPolicyService draftPolicyService) {
        this.draftPolicyService = draftPolicyService;
    }

    @Override
    public Event execute(RequestContext context) {
        OrderDraft draft =
            (OrderDraft) context.getFlowScope().get("orderDraft");

        if (draft == null) {
            return new Event(this, "missingDraft");
        }

        boolean allowed = draftPolicyService.canReview(draft);
        context.getFlowScope().put("reviewAllowed", allowed);
        return new Event(this, allowed ? "approved" : "rejected");
    }
}
~~~

`DraftPolicyService` and `OrderDraft` are illustrative application-defined types. `getFlowScope()` returns the scope of **the active flow session**; `get` reads the model, and `put` stores values usable in subsequent states. Data needed only within a single method should stay in local variables; there is no need to write everything into scope.

This action can be used in the flow:

~~~xml
<action-state id="verifyDraft">
    <evaluate expression="verifyDraftAction.execute(flowRequestContext)" />
    <transition on="approved" to="review" />
    <transition on="rejected" to="enterAddress" />
    <transition on="missingDraft" to="restartRequired" />
</action-state>
~~~

`verifyDraftAction` must be a bean resolvable by SWF's expression resolver; the target states must be declared in the real flow. `flowRequestContext` is the context variable provided by SWF in configurations supporting this expression. If the service throws an exception, it is not automatically converted into `rejected`; error handling must be designed explicitly.

## 6. Choosing the Right Scope for Each Kind of Data

| Scope | Typical lifetime | Suitable examples |
|---|---|---|
| `requestScope` | Single HTTP request processing | Intermediate value for current rendering |
| `flashScope` | Short-lived across the next render/transition | Temporary error or success message |
| `viewScope` | While a view-state remains active | Filter keywords within one screen |
| **`flowScope`** | Within one flow session | Form draft, multi-step selections |
| `conversationScope` | Conversation enclosing parent flow and subflows | Data intentionally shared at conversation level |
| HTTP `HttpSession` | Servlet container HTTP session | Application-level data, authentication/session |

For example, `flowScope.orderDraft` holds order data needed across multiple steps, while `viewScope.searchPage` is only needed inside a pickup-location selection screen. Leaving and returning to the view should not assume the previous `viewScope` still exists; `flowScope` of the same flow session can hold the confirmed delivery choice.

`conversationScope` has a broader lifecycle, fitting cases where parent and child flows intentionally share managed data. Do not use `conversationScope` merely to avoid designing clear subflow inputs/outputs. An HTTP session can hold multiple executions, so storing every wizard draft in a shared session attribute like `currentOrder` easily causes cross-tab overwrites.

## 7. When Calling a Subflow, Are Parent and Child `flowScope`s the Same?

**No.** When a parent flow calls a subflow, the child flow has its own flow session and its own `flowScope`. You must pass needed data **into** the subflow via inputs and bring results **out** via outputs. Using the same variable name like `flowScope.orderDraft` in both flows does not make them automatically share the same object.

Example inside the **parent flow** `checkout`:

~~~xml
<subflow-state id="selectShipping"
               subflow="shippingSelection">
    <input name="orderId"
           value="flowScope.orderDraft.orderId" />
    <transition on="selected" to="review" />
    <transition on="cancelled" to="enterAddress" />
</subflow-state>
~~~

Inside the child flow `shippingSelection`, you can declare inputs and outputs for a selection:

~~~xml
<!-- Snippet inside the shippingSelection child flow. -->
<input name="orderId" required="true" />

<view-state id="chooseMethod"
            view="shipping/choose-method">
    <transition on="next" to="selected" />
    <transition on="cancel" to="cancelled" />
</view-state>

<end-state id="selected">
    <output name="shippingMethod"
            value="flowScope.shippingMethod" />
</end-state>

<end-state id="cancelled" />
~~~

These are **illustrative snippets**, not two complete XML flows. The application must configure output mapping/capture in the parent flow matching its SWF API/schema and initialize and bind `shippingMethod` in the child flow before ending.

How this process works:

1. The parent reads `orderId` from `flowScope.orderDraft` and passes it as input to the child.
2. The child uses the input to load required information and manages the selection in its own scope.
3. The child reaches `end-state id="selected"`, emits outcome `selected` to the parent, and can output `shippingMethod`.
4. The parent receives the result through the configured output mechanism, updates the draft, and proceeds to review.

If broader data sharing across a group of flows is needed, `conversationScope` is another tool, but input/output keeps the subflow contract explicit and prevents the child flow from accidentally depending on internal variable names of the parent flow.

### 7.1. `FlowSession` and the Flow Execution Stack

While inside a subflow, `RequestContext.getFlowScope()` in a child action points to **the active child flow session's scope**. When the child ends and returns control to the parent, actions in the parent access the parent's flow scope again. A flow execution can manage a stack of flow sessions, so the concept of "one flow session" is more accurate than vaguely saying "data lives in session".

This also explains why putting the same key `selectedShipping` in both parent and child flows does not guarantee they see the same value. To move data across that boundary, use an explicit contract mechanism.

## 8. How `flowScope` Data Persists Across HTTP Requests

Web Flow must restore a flow execution's state when the browser sends the next event. This typically involves the **flow execution repository** used by `FlowExecutor`. Depending on configuration, the repository may keep executions or snapshots in the HTTP session or another storage mechanism.

In pages rendered by Web Flow, `flowExecutionUrl` typically represents the URL used to continue the current execution, for example with an `execution=...` query parameter. The execution key is a token for the framework to locate the right execution/snapshot; it is **not proof of authentication** and not a business record ID. Never forge execution keys or store them as order IDs.

~~~mermaid
sequenceDiagram
    participant Browser as Browser
    participant MVC as DispatcherServlet / SWF
    participant Repo as FlowExecutionRepository
    Browser->>MVC: GET /checkout
    MVC->>Repo: Create/store flow execution
    MVC-->>Browser: Render view + flowExecutionUrl
    Browser->>MVC: POST event next + execution key
    MVC->>Repo: Restore execution/snapshot
    Repo-->>MVC: flow session and flowScope
    MVC->>Repo: Update state/draft
    MVC-->>Browser: Render review view
~~~

When submitting a POST, the server executes binding/transitions within the restored execution. Re-rendering the review screen does not mean `orderDraft` has been persisted to the database: that data may exist only in the repository/session until the flow completes or expires.

### 8.1. Why Keep DTOs Compact and Snapshot-Friendly?

If the repository stores snapshots or serializes execution data, putting large objects or resource handles in `flowScope` can cause heavy memory consumption or restoration failures.

| Data in `flowScope` | Assessment | Recommendation |
|---|---|---|
| `OrderDraft` DTO with a few fields/IDs | Suitable for wizards | Validate before using |
| `draftId`, `orderId` | Compact, easy to reload from DB | Always verify ownership when loading |
| List of tens of thousands of entities | High RAM/snapshot overhead | Paginate in service, store IDs/filters |
| JPA entity containing lazy proxies | Can fail once persistence session closes | Map to an independent DTO |
| `InputStream`, large uploaded files | May be non-serializable, holds open resources | Store file in dedicated storage, keep ID |
| `DataSource`, DB connections, service beans | Unsuitable for flow lifecycle | Inject beans in actions/services |
| Raw passwords, secret tokens, card details | Risk of exposure in session/snapshots/logs | Do not store in flow scope unless essential |

If the storage strategy requires serialization, types stored in scope must support serialize/restore. `Serializable` can be a practical requirement in some setups, though you should not assume every SWF application uses the exact same repository type. Testing the **snapshot → restore** path under your real deployment configuration is the only way to confirm.

### 8.2. Multiple Tabs and Overwritten Data

Two independent flow executions normally have independent scopes even within the same HTTP session. However, two tabs may share one execution URL (for example, if the user duplicates a tab) or edit **the same database record** from two separate drafts.

Check both layers:

- **Flow layer:** which execution key is used, whether stale requests are rejected or processed against a different snapshot, and whether event ordering is valid.
- **Business layer:** if two drafts edit the same order, you need optimistic locking, versioning, or conflict-resolution rules at the database/service level.

Do not rely on separate flow scopes alone to guarantee a transaction is never processed twice. Placing orders, payments, or application approvals typically requires duplicate/idempotency controls in the service.

### 8.3. Session Timeout and Recovery Paths

When a user leaves a page idle for too long, the HTTP session or flow execution in the repository can expire. A request carrying an old execution key can no longer be restored. This differs from a form validation error or an action returning a `failure` outcome.

Recovery design should include:

1. Clear messaging that the session expired or the flow is no longer available.
2. Allowing the user to start a new flow or resume a **durably saved** draft with valid ID and ownership checks.
3. Avoiding automatic resubmission of confirmation or payment POSTs, since the business effect may already have occurred.
4. Ensuring a new flow never reuses sensitive models from a previous execution/session if the user logged out or switched accounts.

## 9. Securing Data in `flowScope`

`flowScope` helps organize multi-step state, but it **is not an authorization mechanism**. A client can alter form payloads, send `_eventId` manually, or replay a prior execution URL. Therefore:

- **Restrict binding:** allow only properties the user is permitted to edit; avoid direct binding of `ownerId`, `approved`, `unitPrice`, or `paid`.
- **Validate:** enforce types, lengths, allowed values, and business constraints on the server.
- **Authorization:** check the current account against the actual resource/draft before reading or writing, especially before running critical actions.
- **CSRF:** protect event-triggering POST forms according to the application's Spring Security/Spring MVC setup.
- **Avoid holding excessive secrets:** credentials, security tokens, and sensitive payment details should not sit in flow scope just to cross multiple views.
- **Avoid dumping entire scopes to logs:** log state IDs, outcomes, and safe error codes; never dump personal data or tokens.
- **Re-check at persistence time:** prices, inventory, access permissions, and order status may change after the review view was rendered.

For example, a client might submit a valid order ID that **does not belong to them**. Having an ID in `flowScope` does not grant the caller ownership of that order. The service must query and verify permissions against the current principal instead of trusting a client-modifiable `ownerId` field.

### 9.1. When Should a Draft Be Persisted to the Database?

Use `flowScope` when data only needs to live through a single wizard run. Use the database when you need:

- Users to pause and resume on another device or the next day.
- Journeys processed asynchronously, across multiple requests/services, or across login sessions.
- Auditing, recovery from server failures, or concurrent-edit conflict handling.
- Data that represents an officially accepted/recorded business object.

A balanced strategy: keep `flowScope.draftId` and editable fields in a small DTO; when saving a draft or submitting officially, the service re-checks permissions and persists transactionally.

## 10. Testing the Lifecycle of `flowScope`

Tests must observe **states, events, and scope values** after each step transition, while also confirming real requests work through Spring MVC. An HTTP 200 response alone does not prove the draft persisted or was saved in the right place.

| Case | Outcome to verify |
|---|---|
| Start `checkout` | `orderDraft` is created in flow scope |
| Submit valid form with event `next` | Binding updates model and state moves to `review` |
| Submit invalid data | Stays in `enterAddress` with validation errors |
| Event `back` from review | Returns to form, entered data remains intact |
| Event `cancel` when form lacks fields | Cancels cleanly if transition sets `bind="false"` |
| Start two executions in one HTTP session | Two drafts do not overwrite each other |
| Invoke shipping selection subflow | Child flow receives input and uses its own scope |
| Subflow returns `selected` | Parent flow receives outcome and handles mapped output |
| Action `verifyDraft` sees null model | Transitions to `restartRequired` per defined outcome |
| Send undeclared event | Does not trigger an unintended transition |
| Flow finished but old request replayed | Does not create an extra transaction |
| Session/execution expiration | Recovery path runs; scope is not assumed to survive |
| Service action throws exception | Handled as execution error, not silently treated as business outcome |
| Form spoofs `paid=true` | Data is not accepted as proof of payment |

### 10.1. Combining Flow, HTTP, and Service Tests

**Flow logic tests:** use SWF's test APIs/support for your version to start flows, send events, and inspect states and scope values. Fake services can deterministically drive different outcomes.

**MVC integration tests:** launch the flow via `DispatcherServlet`, extract the real execution URL from the rendered view, and retain cookies/session across subsequent form submissions. Verify binding, validation, rendering, and Back/refresh behavior.

**Service tests:** verify ownership, draft validity, transactions, and duplicate-submission protection at persistence time. This is also where you test business consistency when two executions modify the same record.

### 10.2. Common Pitfalls

| Symptom | Likely cause | Fix |
|---|---|---|
| Data disappears on next page | Model kept only in request/view scope | Put multi-step DTO in `flowScope` |
| `orderDraft` is null at start | Variable not initialized or service returned null | Declare `<var>`/`<on-start>`, handle initialization errors |
| POST does not update field | Wrong `model`, wrong field name, binding/validation failure | Check property paths, conversion, validators |
| Back loses contents | Data stored only in `viewScope` or reset | Use `flowScope` for fields needed across states |
| Child flow cannot see parent variable | Child flow has its own `flowScope` | Declare explicit inputs and outputs |
| Multiple tabs mix data | Global session attribute or shared execution | Separate execution keys, scopes, DB drafts |
| Server uses excessive RAM | Storing large collections/entities and many snapshots | Keep DTOs small, store IDs where possible |
| Restore/serialization error | Object holds proxies, streams, or incompatible fields | Restrict stored types, test real repository |
| Cannot resume old flow | Session timeout or execution key expired | Notify user, start fresh/restore valid draft |
| Duplicate order created | Replayed `confirm` event or two flows writing together | Idempotency, transactions, service state checks |

## 11. Hands-On Exercise: Data Across Four Steps

Build a booking flow consisting of `customerInfo`, `serviceChoice`, `review`, and `submit`, where `submit` is an `action-state` that persists data.

1. Create a `BookingDraft` DTO with `customerName`, `email`, `serviceCode`, and `appointmentDate`; initialize it in flow scope.
2. Bind/validate data from the first two views; when going Back then Next, valid fields remain preserved.
3. Write an `Action` using `RequestContext.getFlowScope()` to read the draft, check conditions, and return `valid`/`invalid` events.
4. Create a time-slot selection subflow, pass `serviceCode` in, return the selected slot to the parent flow via output, and update the draft.
5. Explain why `BookingDraft` existing in `flowScope` does not guarantee it has been saved in the database.
6. Write a test for two independent executions in one HTTP session, ensuring data is not shared automatically.
7. Resubmit the confirm event and verify the service does not create two appointments.
8. Simulate session timeout and test recovery from a durably saved draft (if implemented).

The exercise succeeds when the learner can pinpoint **which flow session a value belongs to, which states it survives across, where it is bound/validated, how it passes through subflows, and when durable persistence is required**. `flowScope` simplifies data management inside a multi-step flow, yet you must still distinguish it from HTTP session, enforce authorization, bound data size, and plan recovery when an execution ends.
