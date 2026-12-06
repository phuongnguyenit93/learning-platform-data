# FlowExecution, FlowSession, and the Parent–Child Flow Stack in Spring Web Flow

In a multi-step checkout workflow, a user entering shipping details may be routed into a child workflow to **verify an address**; once verified, they return to the exact step in the checkout workflow with all previously entered information intact. Spring Web Flow achieves this through a structured execution model: **a `FlowExecution` contains `FlowSession`s organized as a flow call stack**.

This lesson belongs to the **Execution Architecture** chapter of the `SPRING_WEB_FLOW` module. Rather than scattering navigation logic across multiple controllers, Web Flow describes the journey using **states, events, transitions, and subflows**, then manages the state of each run across multiple HTTP requests. Understanding the relationship between `FlowExecution`, `FlowSession`, and the parent–child stack helps you choose the right scopes, pass inputs/outputs, handle Back/Refresh, protect data, and test nested journeys.

After this lesson, you will be able to:

- Distinguish **Flow definition**, **FlowExecution**, **FlowSession**, and **flow execution repository**.
- Explain why **a single execution can have multiple flow sessions**, while only one session is active at the top of the stack at any given time.
- Trace the **push** mechanism when starting a subflow and **pop** when the subflow ends, returning results to the parent flow.
- Design inputs/outputs between parent and child flows without mistakenly sharing `flowScope`.
- Distinguish `flowScope`, `conversationScope`, `viewScope`, and HTTP session.
- Analyze execution restoration across requests, refreshes, multiple tabs, errors, and expiration.
- Write test cases verifying active state, scopes, and return sequences from subflows.

## 1. Four Foundational Concepts

Before examining nested flows, we need to pinpoint what each object is responsible for.

| Component | Answers the Question | Characteristics |
| --- | --- | --- |
| **Flow definition** | "How is the journey designed?" | Describes states, events, transitions, inputs/outputs; typically registered once in a flow registry |
| **FlowExecution** | "Which run of the journey is this?" | Represents a specific run; holds context and state that can continue across multiple requests |
| **FlowSession** | "Which flow is participating in this run?" | A session of one flow definition inside an execution; holds its corresponding state and flow scope |
| **FlowExecutionRepository** | "How is a running execution saved and retrieved?" | Manages keys/snapshots and saving/restoring per configuration |

For example, `checkout` is a **flow definition** that can be accessed by many users. If one user opens two tabs, each launching `checkout` independently, the system can have **two `FlowExecution`s** based on the same definition while keeping separate models and state. If the first execution calls `addressVerification`, it gains an additional **`FlowSession`** for the child flow; it does not create a separate HTTP execution for that child flow.

### Visualizing with Objects

```text
FlowDefinition: checkout   ────────────┐
                                      │
                           used to launch
                                      │
                         FlowExecution #A
                         ├─ execution key/snapshot
                         ├─ conversationScope
                         └─ flow-session stack
                            ├─ checkout session (parent)
                            └─ addressVerification session (child, active)

FlowDefinition: checkout   ────────────┐
                                      │
                         FlowExecution #B
                         └─ checkout session (active)
```

`#A` and `#B` are only diagram labels. They are **not class names or key formats** in Spring Web Flow. Both executions may belong to the same user and the same HTTP session, yet remain two independent journeys when launched separately.

## 2. `FlowExecution`: A Run Spanning Multiple Requests

A Web Flow execution is not a single HTTP request. A user might:

1. Send a GET to **launch** the `checkout` flow.
2. View the `contact` page and spend a few minutes filling in details.
3. POST the `next` event to enter `verifyAddress`.
4. POST the `confirm` event inside the child flow.
5. Return to the parent flow and POST the `placeOrder` event.

All of those requests serve one **logical run**. While waiting on the browser, Web Flow can pause the execution and store state according to the repository mechanism. The next request carries the appropriate execution identifier so the system restores this run instead of restarting from the first state.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant M as Spring MVC / Web Flow
    participant R as Execution repository
    participant E as FlowExecution
    U->>B: Open /checkout?orderId=42
    B->>M: GET launch URL
    M->>E: Create execution and start checkout
    E-->>M: Pause at view-state contact
    M->>R: Save execution / state
    M-->>B: Render or redirect to execution URL
    U->>B: Click Continue
    B->>M: POST execution URL + event next
    M->>R: Retrieve execution by key
    R-->>M: Appropriate execution / snapshot
    M->>E: Resume and process transition
    E-->>M: Next state or subflow
    M->>R: Update state
    M-->>B: Response for next screen
```

The diagram describes the roles of components rather than dictating a specific internal method call order across all versions. How executions, snapshots, redirects, and execution keys are stored depends on runtime configuration.

### How Does `FlowExecutor` Differ from `FlowExecution`?

- `FlowExecutor` is the component used to **launch**, **resume**, and drive flows.
- `FlowExecution` is **a specific run** controlled by the executor.
- `FlowExecutionRepository` manages saving/restoring runs by key.
- `FlowHandlerAdapter` and Spring MVC integration components receive HTTP requests, connect to the flow executor, and produce the appropriate response/redirect.

Do not confuse an application-wide `flowExecutor` bean with a user's execution: one executor can handle many executions.

## 3. `FlowSession`: Dedicated State of Each Flow Inside an Execution

When an execution starts running the `checkout` flow, it has a **root `FlowSession`** for `checkout`. If the parent flow calls `addressVerification`, Web Flow starts an additional **`FlowSession`** for the child flow. While the child flow is active, it has its own current state and `flowScope`.

| Conceptual Property | Parent Flow Session `checkout` | Child Flow Session `addressVerification` |
| --- | --- | --- |
| Definition being run | `checkout` | `addressVerification` |
| State while child is running | `subflow-state verifyAddress` | `view-state confirmAddress` |
| `flowScope` | `orderDraft`, `checkoutForm`, `orderId` | `address`, `suggestions`, `verified` |
| Activity status | Paused waiting for subflow to finish | Active at the top of the stack |
| What advances progress? | Outcome returned from the subflow | Events fired by the user in the child flow |

**`FlowSession` is not synonymous with `HttpSession`.** One HTTP session can be associated with multiple executions, and each execution can contain multiple nested flow sessions. How an execution is stored may use the HTTP session or another repository mechanism, yet the logical model of `FlowSession` remains independent of HTTP session.

### Active Session and Waiting Parent Session

When the child flow is active, events from the browser are resolved in the context of the running child flow. The parent flow **does not simultaneously process its own transitions** as if it were still at the `contact` view-state. It is waiting for a result from `subflow-state`.

A `FlowExecution` typically exposes a way to retrieve the **active `FlowSession`** in Web Flow's Java API; when debugging, inspect the flow definition ID and state ID of the active session rather than looking only at the URL. Different flows can use the same state name `review` with different meanings.

## 4. The Parent–Child Flow Stack Operates on LIFO Principles

The flow session stack operates on **Last In, First Out (LIFO)** principles: the most recently invoked child flow sits on top and must finish before returning to the flow that called it.

```mermaid
flowchart TD
    A["Stack: [checkout] — active checkout"] -->|Enter subflow-state verifyAddress| B["Stack: [checkout, addressVerification]"]
    B -->|Child flow calls subflow confirmIdentity| C["Stack: [checkout, addressVerification, identityCheck]"]
    C -->|identityCheck ends| D["Stack: [checkout, addressVerification]"]
    D -->|addressVerification ends| E["Stack: [checkout] — active checkout"]
    E -->|Parent flow ends| F["Execution ends"]
```

The notation `[checkout, addressVerification]` represents the stack from **bottom to top**. At the moment there are two entries, `addressVerification` is the active session; `checkout` still exists, paused at the state calling the subflow.

### Concrete Push/Pop Steps

1. **Launch root flow**: create the execution and root session `checkout`. The stack has one item.
2. **Enter `subflow-state`**: the parent flow prepares inputs for `addressVerification`; the child session is pushed onto the top of the stack.
3. **Run child flow**: the active session is `addressVerification`. Its states, `flowScope`, and actions run in the child context.
4. **Child flow enters `end-state`**: Web Flow collects the child's outputs and produces the corresponding end outcome.
5. **Pop child session**: the `addressVerification` session ends, and the parent flow becomes active again.
6. **Resume parent flow**: the parent's `subflow-state` receives the outcome/event; the matching transition moves the parent flow to its next state.
7. **Parent flow ends**: when the root session reaches an `end-state`, the entire execution completes.

**Important:** Ending a **subflow** does not necessarily end the **entire `FlowExecution`**. Only when the root flow completes (and no flow sessions remain to run) does the execution finish. Conversely, if a subflow throws an error, the stack may not simply pop and return normally to the parent; the application needs an explicit error-handling strategy.

## 5. XML Example: Parent Flow Calling a Child Flow and Receiving Output

Suppose `checkout` has an address entry step; `addressVerification` is a child flow used to verify the address and return a result. We will describe two flows that are **independent in definition** yet participate in the same execution when invoked via `subflow-state`.

### 5.1. Parent Flow `checkout`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="orderId" type="java.lang.Long" required="true" />
    <var name="checkoutForm" class="com.example.checkout.CheckoutForm" />

    <on-start>
        <evaluate expression="orderService.loadAccessibleDraft(orderId)"
                  result="flowScope.orderDraft" />
    </on-start>

    <view-state id="contact" view="checkout/contact" model="checkoutForm">
        <transition on="next" to="verifyAddress" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <subflow-state id="verifyAddress" subflow="addressVerification">
        <input name="address" value="checkoutForm.shippingAddress" />

        <transition on="verified" to="review">
            <set name="flowScope.verifiedAddress"
                 value="currentEvent.attributes.verifiedAddress" />
        </transition>

        <transition on="cancelled" to="contact" />
    </subflow-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="contact" />
        <transition on="confirm" to="placeOrder" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="orderService.placeOrder(orderId, checkoutForm, verifiedAddress)" />
        <transition on="success" to="completed" />
        <transition on="rejected" to="review" />
    </action-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" view="checkout/cancelled" />
</flow>
```

`CheckoutForm`, `orderService`, `loadAccessibleDraft`, and `placeOrder` are **application-implemented** components, not built-in Spring Web Flow APIs. The example assumes `checkoutForm.shippingAddress` exists and has enough data to verify. If validation is needed, configure it before entering the subflow. The `placeOrder` method must return an outcome matching `success`/`rejected`; real errors must be handled explicitly.

Points to observe:

- `<subflow-state subflow="addressVerification">` identifies the child flow to invoke.
- `<input name="address" value="checkoutForm.shippingAddress" />` creates the input passed to the child flow; this is **not** a new HTTP request to the child flow's URL.
- The `on="verified"` transition waits for the outcome from the child flow's `end-state id="verified"`.
- `currentEvent.attributes.verifiedAddress` reads the output published by the child flow when returning its result.
- The value is copied into the **parent flow's** `flowScope.verifiedAddress` right inside the return transition.

### 5.2. Child Flow `addressVerification`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="address"
           type="com.example.checkout.AddressDraft"
           required="true" />

    <on-start>
        <evaluate expression="addressService.findSuggestions(address)"
                  result="flowScope.suggestions" />
    </on-start>

    <view-state id="confirmAddress" view="address/confirm">
        <transition on="confirm" to="verified" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="verified">
        <output name="verifiedAddress"
                value="addressService.normalizeAndValidate(address)" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

`AddressDraft`, `addressService.findSuggestions(...)`, and `normalizeAndValidate(...)` are all illustrative application components. The normalization method should validate data and permissions appropriately; if the operation can fail on business rules, design an outcome/error path instead of assuming the service call always succeeds.

In the child flow:

- `<input name="address" ... />` declares the input contract of the **child session**.
- `<on-start>` initializes data for the child flow each time a new child session starts.
- `confirmAddress` is the current state in the child session, not a state of the parent flow.
- `<end-state id="verified">` supplies the `verified` outcome.
- `<output name="verifiedAddress" ... />` publishes return data. The parent flow retrieves it from the attributes of the event produced when the subflow ends.

To use this XML, the application must **register both flow definitions** and configure resolution of `subflow="addressVerification"` in the flow registry. Simply placing two XML files next to each other does not guarantee every configuration will resolve the flow ID.

### 5.3. Sequence Diagram When the Subflow Ends

```mermaid
sequenceDiagram
    participant P as Checkout session (parent)
    participant S as Flow-session stack
    participant C as AddressVerification session (child)
    P->>S: Enter subflow-state verifyAddress
    S->>C: Push child session, pass address
    C->>C: on-start and confirmAddress state
    C->>C: User fires confirm event
    C-->>S: End-state verified + output verifiedAddress
    S->>S: Pop child session
    S-->>P: Trigger verified outcome
    P->>P: Write output into flowScope.verifiedAddress
    P->>P: Transition to view-state review
```

**It is not the case that the parent flow runs continuously in parallel with the child flow.** Within the same execution under this subflow model, the parent flow is paused at `subflow-state` waiting for a result; the child flow at the top of the stack receives the relevant events.

## 6. Inputs and Outputs Form the Contract Between Parent and Child

From a modular architecture perspective, a subflow resembles a component with **inputs**, **outcomes**, and its own set of internal states.

| Boundary | XML Mechanism | Scope of Meaning |
| --- | --- | --- |
| Parent → child | `<input>` inside `<subflow-state>` | Selects values the parent sends to the child session |
| Receiving input in child | Flow-level `<input>` in child | Declares the name, type, and whether the input is required |
| Outcome in child | `<end-state id="...">` | Defines the ending outcome/result |
| Return data in child | `<output name="..." value="..." />` | Publishes data for the calling flow to receive |
| Child → parent | Transitions of `<subflow-state>` | Picks the next path by outcome and reads output via event attributes |

This contract frees the parent flow from knowing all internal states of the child flow. Tomorrow the `addressVerification` flow could add a suggestion-picker step or verification code step; as long as the contract of `address` in and `verifiedAddress` out stays compatible, the parent flow is minimally affected.

### Do Not Equate Passing Inputs with Sharing Scope

If the parent flow stores `flowScope.orderDraft`, that variable **does not automatically appear** in the child's `flowScope`. Even if both flows declare the same name `flowScope.orderDraft`, they are still scopes belonging to **two different `FlowSession`s**.

A safe way to pass data is to pass a small DTO or meaningful ID and reload needed information in the child flow's service. If you pass a reference to a **mutable Java object**, parent and child may point to the same object by reference; mutating that object inside the child can affect the parent's data before the `end-state` returns output. Therefore:

- Prefer immutable values, IDs, or copies of data when mutation isolation is required.
- Do not assume separate `flowScope`s mean every passed object is deep-copied.
- When business logic needs to return data, declare `<output>` explicitly instead of relying on side effects from shared references.
- Verify permissions and validity of incoming IDs/DTOs inside the child flow/service; do not trust input solely because it came from the parent flow.

## 7. Distinguishing Scopes in the Execution Architecture

Scopes are the easiest place to get confused when a run has multiple `FlowSession`s.

| Scope | Attached To | When to Use |
| --- | --- | --- |
| `requestScope` | Current request | Temporary data for a single processing pass |
| `flashScope` | Short-lived context across framework-managed interaction/render boundaries | Notifications or short-lived display data |
| `viewScope` | Active view-state | Selection lists/previews needed only at that view |
| `flowScope` | **Current `FlowSession`** | Form model/context used across multiple states **of that flow** |
| `conversationScope` | Conversation associated with the execution/flow stack | Data truly shared across parent flow and subflows |
| HTTP session | User's HTTP session in the web container | Data managed at the web/security layer, not a replacement for flow scope |

Suppose `checkout` is calling `addressVerification`:

```text
FlowExecution #A
  conversationScope
    └─ checkoutCorrelationId = "req-123"   (shared example)

  checkout FlowSession
    flowScope
      ├─ orderDraft
      ├─ checkoutForm
      └─ verifiedAddress   (after child returns output)

  addressVerification FlowSession  ← active
    flowScope
      ├─ address
      └─ suggestions
    viewScope of confirmAddress
      └─ temporary display data
```

`conversationScope` can be shared across flow sessions within one conversation, but **do not turn it into a dumping ground for all data**. Use explicit inputs/outputs for parent–child communication; choose conversation scope only when there is a genuine need to share data across multiple flow boundaries.

### Scope Is Not a Database Transaction

An execution can live across dozens of HTTP requests, whereas a database transaction typically wraps only a brief service operation. Having `checkoutForm` still in `flowScope` does not mean that data has been committed, or that a JPA entity remains managed in a persistence context.

Keep DTOs/form models friendly to saving/restoring executions. Avoid placing objects like `EntityManager`, JDBC connections, streams, huge object graphs, or unnecessary sensitive information into scopes. When executing the final decision, the service should load the latest data, check permissions/versions, and commit inside an appropriate transaction.

## 8. From HTTP Request to Active Session

When integrating with Spring MVC, a launch request and a resume request differ fundamentally.

### 8.1. Launching a New Execution

```http
GET /checkout?orderId=42
```

The flow executor starts an execution for `checkout`, creates the root `FlowSession`, passes inputs into the flow context, and proceeds to the start state. If the flow has `<on-start>`, initialization actions run for the root session. Rendering or redirecting depends on the adapter and flow URL handler configuration.

### 8.2. Resuming an Existing Execution

```http
POST /checkout?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId=next&recipient=Lan
```

In a common Web Flow URL setup, `execution=e1s1` identifies the execution/snapshot to resume, and `_eventId=next` is the event to handle. `e1s1` is just an **example**, not a fixed format. The flow executor restores the execution and handles the event **in the currently active `FlowSession`**, not necessarily the root session.

If the active session at this moment is the child flow `addressVerification`, a `confirm` event belonging to the child flow's state will be handled inside the child flow. A parent event cannot be sent arbitrarily to bypass the child's states.

### 8.3. Refresh and Browser History

Refresh means the browser re-sends a request to the current URL; it **does not automatically** trigger a `back` or `next` event. After Post/Redirect/Get, Refresh usually sends a GET to the execution URL. With an HTML response returned directly from a POST, the browser may prompt to resubmit the POST. Execution/snapshot keys in older history entries may have expired or become invalid. All of these affect whether the stack can be restored when the user acts.

Browser Back differs from a `back` event inside the flow: the browser navigates between history entries, whereas `on="back"` transitions are handled by the state machine. A URL in history does not guarantee the server still retains that snapshot.

## 9. Errors in Child Flows and Recovery

A child flow may encounter bad data, revoked permissions, unavailable services, or an expired execution. You must identify **where the error occurred** and whether it can return to the parent via an outcome.

| Scenario | Appropriate Mechanism | What to Avoid |
| --- | --- | --- |
| User intentionally cancels child flow | `end-state cancelled` and `on="cancelled"` transition in parent | Treating child cancellation as ending the entire execution by default |
| Address verification fails business rules | Return a clear outcome such as `invalid`, or stay on state to edit data | Treating every business failure as an unrecoverable exception |
| Technical error in a child flow action | Appropriate exception handling in Web Flow/MVC, or a controlled handler branch | Assuming exceptions automatically become an `error` event |
| Parent passed missing/wrong-typed input | Check input contract and service | Continuing the flow with `null` objects or guessed data |
| User lacks permission on child's object | Secure flow/state/transition and enforce object-level checks in service | Trusting that because the parent checked, the child needs no check |
| Execution key expired | Inform user and offer path to restart/restore separately saved draft | Assuming you can pop the stack of an unrecoverable execution |

For example, if the child flow lets users edit the address until valid, it can keep them at `confirmAddress` and display validation errors. If the child intentionally returns outcome `cancelled`, the parent can transition back to `contact`. However, if a service throws an unhandled exception, the parent's `on="cancelled"` transition **does not run by default**.

### Transactional Safety When a Child Flow Ends

Ending a child flow only relates to the child flow session lifecycle and its output contract. **It does not mean a database transaction committed.** If a subflow saves a draft to the database, that is a separate business action requiring clear transaction/rollback boundaries. If verification only modifies a DTO inside the execution, a user cancelling the parent flow can discard that uncommitted state.

## 10. State Durability, Multiple Tabs, and Scalability

An execution may be stored as state/snapshots and may require serialization depending on repository configuration. This directly affects parent–child flow architecture:

- **Do not keep excessive data on the stack.** The root session and unfinished subflows together hold their forms/contexts, enlarging the stored execution.
- **Do not hold live resources across requests.** Connections, transactions, or ORM sessions should not be treated as long-lived storable state.
- **Design compact form models compatible with the storage mechanism.** Some repositories require serializable objects; verify real restoration behavior.
- **Do not assume an execution key stays valid forever.** Repositories have expiration policies, snapshot limits, and state eviction.
- **Isolate independent executions.** Two tabs launched separately should have separate forms and stacks; never store an entire wizard's model in a single shared HTTP session variable.
- **Recognize when two tabs share the same execution key.** Copying a URL to another tab can create snapshot/state conflicts; test repository policy and behavior when events arrive from an older page.

Example:

```text
Tab A: Checkout execution #A
  stack = [checkout, addressVerification]
  active = addressVerification.confirmAddress

Tab B: Checkout execution #B
  stack = [checkout]
  active = checkout.contact
```

If two tabs launch independently, executions #A and #B do not share a flow session stack by design. If both tabs copy **the same URL of execution #A**, they are no longer two independent executions; they are two clients interacting with one run/snapshot, which can cause state contention.

## 11. Security in a Multi-Session Architecture

A parent flow being allowed to run does not implicitly grant permission for every child flow or every operation.

| Defense Layer | Role |
| --- | --- |
| Spring Security HTTP filters | Request authentication, CSRF, and session policy |
| `<secured>` on flow/state/transition | Declare permissions when starting a flow, entering a state, or taking a transition |
| `SecurityFlowExecutionListener` | Enforce Web Flow security rules when integrated properly |
| Input/output contracts | Pass only necessary data between parent and child |
| Binder allowlist and validation | Restrict accepted request fields and validate data |
| Service/domain authorization | Verify whether the user has permission on `orderId`, address, and the specific operation |

An execution key identifies a run, **not proof of authorization**. Services in the child flow must verify permissions on data received from the parent; services at the parent's final step must re-verify validity, state, and permissions at write time. If a user's permissions are revoked mid-wizard, never rely on the UI having previously rendered an allowed button.

## 12. Testing the Parent–Child Flow Stack

To test the architecture properly, do not only check that the user sees the final page. Track **active flow/session, state, inputs/outputs, and scopes**, plus database changes when write actions execute.

| Test Case | Action | Expectation |
| --- | --- | --- |
| Launch root flow | Open `checkout` with `orderId=42` | New execution, root session `checkout`, active state `contact` |
| Enter subflow | Fire `next` from `contact` | Parent at `verifyAddress`; active session is `addressVerification` |
| Parent → child input | Pass `shippingAddress` | Child flow receives `address` per contract |
| Initialize child flow | Enter `addressVerification` | Child's `on-start` runs for the new session |
| Event in child flow | Fire `confirm` at `confirmAddress` | Event is handled in the active child session |
| Return success | Child ends at `verified` | Child is popped; parent receives `verifiedAddress`, moves to `review` |
| Return cancel | Child ends at `cancelled` | Child is popped; parent returns to `contact` per transition |
| Child calls grandchild | Child calls `identityCheck` | Top of stack is grandchild session; unwinds in LIFO order |
| Scope isolation | Child sets `flowScope.suggestions` | Does not automatically appear in parent's `flowScope` |
| Passed data is mutable | Child mutates input object | Test detects shared reference if isolation is required |
| Go back in parent flow | Fire `back` from `review` | Returns to `contact`; parent form preserves data per scope |
| Service error in child | Service throws exception | Do not assume an outcome; handled per exception policy |
| Execution expired | Submit event with old key | Cannot resume or handled per recovery policy |
| Two independent executions | Launch two separate tabs | Scopes and stacks do not mix |
| Insufficient permission for subflow | User lacks role/permission on ID | Denied; no unauthorized data read or write |
| Complete root flow | After valid save, go to `completed` | Execution ends, no active session remains to process |

### How to Observe During Debugging

1. Record the flow ID/state ID of the **active session** when the request starts and after transitions.
2. On first entering `subflow-state`, verify the parent flow still exists on the stack while the active session has switched to the child.
3. Before the child ends, inspect outputs declared with `<output>`, attribute names, and the `end-state` outcome.
4. After returning, verify the parent flow is active again, the parent's state transitioned appropriately, and the parent's scope received the output.
5. Watch execution URLs and request history during Back/Refresh; do not infer state solely from the URL path.
6. Check the service/database at the final commit step to confirm no side effects occurred just from entering a subflow or refreshing.

In tests, use Web Flow testing utilities to launch executions, fire events, and inspect states/scopes; in Spring MVC integration tests, verify URLs, execution keys, form binding/validation, and CSRF. Avoid logging sensitive information, tokens, or still-valid execution keys.

## 13. Common Pitfalls and How to Fix Them

| Misconception | Consequence | Correct View |
| --- | --- | --- |
| "A `FlowExecution` always has only one `FlowSession`" | Misunderstands subflows and parent–child data | An execution can hold a stack of multiple flow sessions |
| "`FlowSession` is the HTTP session" | Wizard data across tabs gets mixed up | `FlowSession` is a flow session inside an execution, not an HTTP session |
| "A child flow requires a new HTTP request" | Over-engineers input/output through URLs unnecessarily | Subflows are called inside the state machine, not automatically a new HTTP request |
| "The parent flow keeps running while the child flow is active" | Events handled in the wrong state | The parent pauses waiting for the outcome of `subflow-state` |
| "The child sees the parent's entire `flowScope`" | Null variables or accessing data outside the contract | Pass explicit inputs/outputs; use `conversationScope` when sharing is genuinely needed |
| "Child outputs automatically write to parent `flowScope`" | Parent misses needed values | Declare `<output>` and capture via the parent's event/transition |
| "Ending a subflow ends the execution" | Loses subsequent parent steps | It only pops the child session so the parent continues |
| "Data in `flowScope` is already committed to the database" | Cancelling wizard leaves bad data persisted | Business transactions belong to services, not scopes |
| "Having a key means having permission" | Risk of unauthorized access | Check authentication, authorization, and inputs in services |
| "Browser Back is the `back` event" | Hard-to-recover history/snapshot errors | Distinguish browser history from execution states/transitions |

## 14. Practice Exercise: Appointment Flow with Two Levels of Subflows

Design an `appointment` journey consisting of `chooseService`, `enterContact`, and `confirmBooking`; at `enterContact`, invoke the `verifyContact` subflow, and let that subflow optionally call `verifyOtp`.

1. Draw the stack at four moments: right after root launch, upon entering `verifyContact`, upon entering `verifyOtp`, and after both subflows end.
2. Declare `<subflow-state>` from parent to `verifyContact`, passing `contact` via `<input>`; do not read the parent's form directly from the child's `flowScope`.
3. In `verifyContact`, declare required inputs and `<on-start>` to initialize the verification context.
4. In `verifyOtp`, finish with outcome `verified` or `cancelled` and output an appropriate non-sensitive verification code/token; avoid putting raw OTPs into URLs or logs.
5. Use `on="verified"` transitions on `subflow-state` to capture output and return to the calling flow's target state.
6. Preserve user-entered data in the root flow when returning to `enterContact`; verify the scopes of each flow session.
7. Test scenarios: verification succeeds, mid-flow cancel, missing input, expired OTP, subflow throws exception, two parallel executions, same execution key in two tabs.
8. Only when the user fires the final confirm event should you call a transactional booking service that checks permissions, slot availability, and duplicate booking prevention.

**Self-Assessment Questions:**

- Why can one execution have three `FlowSession`s when only a single browser request is being processed?
- When `verifyOtp` is active, in which flow are events resolved and at which state is the parent standing?
- When `verifyOtp` ends, which session is popped before the root continues?
- Does the child's `flowScope` automatically contain the parent's form? What is the proper data-passing mechanism?
- If the child flow returns outcome `cancelled`, why can the parent flow still continue?
- If the browser refreshes on a child's `view-state`, does Web Flow push another child session?
- When two tabs launch two independent executions, are their stacks and flow scopes shared?

## Key Takeaways

**`FlowExecution`** is a run that can span multiple requests. Inside it, each participating flow is represented by a **`FlowSession`** with its own state and flow scope. `FlowSession`s form a **parent–child stack**: calling a subflow pushes a new session, and ending a subflow pops the session and returns an outcome/output to the caller in LIFO order. At any given time, events are processed in the active session at the top of the stack. To keep multi-step journeys reliable, pass inputs/outputs explicitly, choose the right scopes, restore executions via the repository mechanism, handle errors/Refreshes in context, and enforce permissions and transactions at the service layer.
