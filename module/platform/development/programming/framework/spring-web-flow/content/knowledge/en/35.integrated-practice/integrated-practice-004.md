# Reusing a Confirmation Subflow Across Multiple Journeys

## 1. Integrated Practice Problem

In **Spring Web Flow (SWF)**, we can model a multi-step web journey using `view-state`, `action-state`, `event`, and `transition` rather than scattering navigation logic across controllers. When an application has multiple workflows, certain interactive steps repeat. For example:

- Customers **placing an order**: review cart → ask for confirmation → create order.
- Customers **booking an appointment**: choose time slot → ask for confirmation → create booking.
- Employees **submitting an approval request**: review details → ask for confirmation → submit request.

All three need a "Are you sure you want to continue?" screen, while the business logic after confirmation differs completely. Copying the confirmation `view-state` into each flow causes UI, button handling, and navigation rules to drift out of sync during updates.

**Goal of this exercise:** build **one confirmation subflow** with a stable UI and input/outcome contract, then invoke it from **two independent root flows**: `checkout` and `booking`. Each root flow executes its own business service after the subflow returns the `approved` outcome.

Upon completion, you should be able to:

1. Distinguish between a **reusable subflow** and a **business-orchestrating root flow**.
2. Declare inputs for the subflow, pass data from two callers, and return outcomes via `end-state`s.
3. Handle both **approve** and **go back** paths in each caller without mixing data.
4. Render the confirmation form and submit events to the **continuation URL** of the right execution.
5. Test both flows, validation, sessions, service failures, and duplicate confirmation requests.

Examples use traditional Spring Web Flow XML syntax and Spring MVC/JSP for illustration. Bean names, view paths, security configuration, and library versions must be adapted to your real project. This exercise focuses on flow design; do not treat isolated configuration snippets as a fully deployed application.

## 2. Why Use a Subflow Instead of Copying a view-state?

Suppose each root flow has its own `confirm` state:

```text
checkout: reviewCart -> confirm -> orderComplete
booking:  reviewSlot -> confirm -> bookingComplete
```

Initially both screens look identical. Later, the design team needs to update the prompt text, detail formatting, the "No, go back" button, and event-handling rules. If copied, every change requires editing multiple flows and multiple views.

A **subflow** is a **flow definition that can be invoked from another flow** via `<subflow-state>`. It exposes an explicit input/output interface, has its own states and transitions, and returns an **outcome** to the caller via an `end-state`.

| Design | Advantage | Limitation |
| --- | --- | --- |
| Copy confirmation state in every flow | Quick at first; customized locally | Duplicated logic; hard to maintain and test consistently |
| Share only a single JSP | Reuses presentation | Events, states, and navigation branches must still be repeated |
| **Shared confirmation subflow** | Reuses both the interaction step and outcome contract | Input/output and scope boundaries must be designed carefully |
| Single shared service handling all domains | May reduce some boilerplate | Easily mixes ordering, booking, and authorization logic |

**Recommended design boundary:** the subflow only receives content to display in the prompt and returns **the user's decision**. The root flow decides which business action to execute once confirmed. Never place `orderService.placeOrder(...)` or `bookingService.reserve(...)` inside the shared subflow.

## 3. Designing the Contract Before Writing XML

A well-designed reusable subflow answers three questions: **what does the caller send, what does the subflow handle, and what result does the caller receive?**

### 3.1. Inputs

We design a shared flow with ID `sharedConfirmation` and two inputs:

| Input | Purpose | Checkout Passes | Booking Passes |
| --- | --- | --- | --- |
| `title` | Question/action needing confirmation | "Confirm order?" | "Confirm booking?" |
| `summary` | Summary details for the user to inspect | Prepared cart description | Selected time slot description |

These two values are **for display only**, not a trusted data source for committing transactions. If `summary` originates from user input or a service, the view must HTML-escape it. At the write step, the root service must re-query and verify the actual record rather than trusting that the summary string holds accurate data.

### 3.2. Events Inside the Subflow

The subflow accepts two standard HTTP events:

- `approve`: user agrees; transitions to end-state `approved`.
- `decline`: user disagrees; transitions to end-state `declined`.

Event names can differ from outcome names. For instance, `approve` is the action submitted by the user, while `approved` is the **outcome** the subflow returns to the caller. Distinguishing the two naming groups prevents readers from confusing inputs with outputs.

### 3.3. Outcomes Returned to the Caller

The subflow defines two end-states:

```text
approved  -> caller executes the validated business operation
declined  -> caller returns to its review/edit screen
```

In Spring Web Flow, **the ID of a subflow's end-state becomes the outcome event** matched by `<transition on="...">` on the caller's `<subflow-state>`. When only two branches are needed, an extra boolean result variable is unnecessary. If specific data must be returned, `<output>` can be declared on the end-state; this exercise requires no extra output data.

### 3.4. What *Not* to Pass into the Subflow

Never pass a `serviceClass`, target method name, arbitrary redirect URL, or client-supplied EL expression into the subflow to "execute after confirmation". That design turns the shared flow into an arbitrary business-command executor that is hard to authorize and hard to test.

Let **the parent flow retain the business ID and choose the concrete service**. The subflow only returns `approved` or `declined`; the caller reacts to the outcome through predeclared transitions.

## 4. Diagram of Two Journeys Calling One Shared Subflow

```mermaid
flowchart TD
    A["Checkout: reviewCart"] -->|"askConfirmation"| C["Subflow sharedConfirmation"]
    B["Booking: reviewSlot"] -->|"askConfirmation"| C
    C --> Q["View ask: title + summary"]
    Q -->|"approve"| YES["End-state approved"]
    Q -->|"decline"| NO["End-state declined"]
    YES --> AO["Checkout caller: orderService.placeOrder"]
    YES --> AB["Booking caller: bookingService.reserve"]
    NO --> AR["Checkout caller: reviewCart"]
    NO --> BR["Booking caller: reviewSlot"]
```

The diagram shows the **same definition** `sharedConfirmation` invoked from two different callers, while each invocation belongs to **the corresponding caller's root execution/conversation**. A shopper placing an order and a user booking an appointment never share a form or global scope variable just because they use the same subflow.

**Important execution point:** when a root flow invokes `<subflow-state>`, the subflow participates in that journey's execution. It does not require opening a new HTTP session, and calling a subflow does not create an independent root execution.

## 5. Building the Shared Subflow

Assume the shared flow definition is registered under ID `sharedConfirmation`. File `shared-confirmation-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Inputs passed by the caller when invoking the subflow. -->
    <input name="title" required="true" />
    <input name="summary" required="true" />

    <!-- Do not persist orders or bookings here. -->
    <view-state id="ask"
                view="shared/confirmation">
        <transition on="approve"
                    to="approved"
                    bind="false"
                    validate="false" />

        <transition on="decline"
                    to="declined"
                    bind="false"
                    validate="false" />
    </view-state>

    <!-- End-state ID becomes the outcome for the caller's subflow-state. -->
    <end-state id="approved" />
    <end-state id="declined" />
</flow>
```

### 5.1. Explaining the Key Lines

1. `<input name="title" .../>` and `<input name="summary" .../>` define the **input data contract** that callers must supply. With Web Flow configured to enforce required inputs, missing inputs are caught early.
2. `view="shared/confirmation"` is the logical view name resolved by the integrated view resolver. The physical JSP path may vary with configuration; the view name alone does not determine security or HTTP mappings.
3. The two `<transition>` elements handle `approve` and `decline` events from the form.
4. `bind="false" validate="false"` indicates this step only captures a decision and **does not bind a business form model**. It does not disable authorization or CSRF checks.
5. Both `end-state`s terminate the **subflow** and return an outcome to the caller. No persistence service is invoked here.

Subflow inputs live within the flow context of the current invocation, not as singleton variables shared across root flows. In a real application, you can add type/length validation for messages or replace raw strings with a `messageKey` and parameters for localization.

### 5.2. Why Not Use `confirm` as the Target State ID Too?

In Web Flow:

```xml
<transition on="approve" to="approved" />
```

`approve` is the **event name** sent by the view. `approved` is the **end-state ID** that becomes the outcome handled by the caller. The two names do not have to match. What matters is **matching the contract**: if the caller listens for `on="confirmed"` while the subflow only defines `approved`, the transition will not match.

### 5.3. This Is Not Yet a Trusted Business Decision

A client can manually send `_eventId=approve` without clicking the button. Thus, the `approved` outcome only proves the execution traversed that Web Flow branch; the caller's service must still verify permissions, target entity state, data validity, and duplicate protection.

## 6. First Caller: checkout

The root flow `checkout` has an order review screen and a `subflow-state` calling `sharedConfirmation`. Only upon receiving `approved` does **the caller** invoke `orderService.placeOrder(...)`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <set name="flowScope.cartId"
             value="requestParameters.cartId" />
        <evaluate
            expression="cartService.describeForCheckout(flowScope.cartId)"
            result="flowScope.cartSummary" />
    </on-start>

    <view-state id="reviewCart" view="checkout/review">
        <transition on="askConfirmation"
                    to="confirmOrder" />
    </view-state>

    <subflow-state id="confirmOrder"
                   subflow="sharedConfirmation">
        <input name="title"
               value="'Confirm order?'" />
        <input name="summary"
               value="flowScope.cartSummary" />

        <transition on="approved" to="completed">
            <evaluate
                expression="orderService.placeOrder(flowScope.cartId)"
                result="flowScope.orderId" />
        </transition>

        <transition on="declined"
                    to="reviewCart" />
    </subflow-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/checkout/success" />
</flow>
```

The example assumes the flow registry contains `checkout`, the `cartService`/`orderService` beans exist, view `checkout/review` exists, and route `/checkout/success` is mapped. To build a production application, add handling for invalid inputs, service error states, authentication, CSRF, error views, and business-ID result lookup. Never trust `cartId` from a query string; the service must verify the cart belongs to the current user.

### 6.1. Steps When the User Confirms an Order

1. A request launches `checkout`. The flow captures `cartId` and prepares `cartSummary` for the review screen.
2. On `reviewCart`, the user submits the `askConfirmation` event.
3. The caller enters `confirmOrder`, passing `title` and `summary` to `sharedConfirmation`.
4. The subflow renders view `ask` and waits for an event.
5. The user submits `approve`; the subflow transitions to `approved` and returns the **approved** outcome to the caller.
6. The caller's `on="approved"` transition runs `orderService.placeOrder(...)` and proceeds to `completed`.
7. The caller redirects to the business confirmation page.

If the user submits `decline` at step 5, the caller receives `declined` and returns to `reviewCart`; `orderService.placeOrder(...)` is **never called**.

### 6.2. Side Effects Belong to the Caller, Not the Shared Subflow

This is the central rule of the exercise:

```text
sharedConfirmation:
  Display prompt -> capture decision -> return approved/declined

checkout:
  Receive approved -> validate data/permissions -> place order

booking:
  Receive approved -> validate data/permissions -> reserve slot
```

Do not let the subflow prompt the user and then read `cartId`, `slotId`, or conditionally call services itself. Doing so couples the subflow to callers, breaks reusability boundaries, and makes tests unclear about where side effects occur.

## 7. Second Caller: booking

The booking root flow reuses **the exact same subflow ID and input/outcome names** while executing different business logic:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <set name="flowScope.slotId"
             value="requestParameters.slotId" />
        <evaluate
            expression="bookingService.describeSlot(flowScope.slotId)"
            result="flowScope.slotSummary" />
    </on-start>

    <view-state id="reviewSlot" view="booking/review">
        <transition on="askConfirmation"
                    to="confirmBooking" />
    </view-state>

    <subflow-state id="confirmBooking"
                   subflow="sharedConfirmation">
        <input name="title"
               value="'Confirm booking?'" />
        <input name="summary"
               value="flowScope.slotSummary" />

        <transition on="approved" to="booked">
            <evaluate
                expression="bookingService.reserve(flowScope.slotId)"
                result="flowScope.bookingId" />
        </transition>

        <transition on="declined"
                    to="reviewSlot" />
    </subflow-state>

    <end-state id="booked"
               view="externalRedirect:contextRelative:/booking/success" />
</flow>
```

Comparing the two callers:

| Shared Aspect | Checkout | Booking |
| --- | --- | --- |
| Invoked subflow | `sharedConfirmation` | `sharedConfirmation` |
| Input `title` | "Confirm order?" | "Confirm booking?" |
| Input `summary` | `flowScope.cartSummary` | `flowScope.slotSummary` |
| Approval outcome | `approved` | `approved` |
| Service after approval | `orderService.placeOrder(cartId)` | `bookingService.reserve(slotId)` |
| Decline outcome | `declined` | `declined` |
| State on decline | `reviewCart` | `reviewSlot` |

The two root flows **do not need to know** how many view-states the subflow contains or which JSP it renders for confirmation. They depend solely on the designed input/outcome contract. If the confirmation UI changes its button label from "Confirm" to "Proceed", you can edit the shared view without touching either root flow, provided the event ID remains `approve`.

## 8. Registering All Three Flows in the Same Registry

For `<subflow-state subflow="sharedConfirmation">` to work, the subflow ID must be registered in the registry. XML namespace integration example with Spring MVC/Web Flow:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="sharedConfirmation"
        path="/WEB-INF/flows/shared-confirmation-flow.xml" />

    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout-flow.xml" />

    <webflow:flow-location
        id="booking"
        path="/WEB-INF/flows/booking-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />
```

Traditional XML applications also need `FlowHandlerMapping`, `FlowHandlerAdapter`, and an appropriate view resolver. Declare those components according to your project's Spring MVC/SWF version and XML namespaces.

**Route security note:** the registry knows about `sharedConfirmation`, so never assume that simply being a subflow prevents users from attempting to hit it directly by URL. Design routing/`FlowHandler` and access controls properly, and declare required inputs so the flow cannot launch without context.

### 8.1. Common Mistake When Registering a Subflow

If a caller writes:

```xml
<subflow-state id="confirmOrder" subflow="confirmCommon">
```

while the registry only defines flow ID `sharedConfirmation`, the framework cannot guess a differently named definition. Keep them aligned:

```text
Flow registry ID: sharedConfirmation
Caller subflow:   sharedConfirmation
Input contract:   title, summary
Outcomes:         approved, declined
```

Physical filenames and flow IDs may differ, but the configuration must map them accurately. Never assume an ID solely from a filename when the registry declares IDs explicitly.

## 9. Writing the Shared Confirmation JSP

In Web Flow + Spring MVC + JSP integration, the subflow's view can access inputs `title` and `summary` in the flow's model/scope depending on view resolver setup. Illustrative JSP:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<section aria-labelledby="confirmation-title">
    <h1 id="confirmation-title">
        <c:out value="${title}" />
    </h1>

    <p>
        <c:out value="${summary}" />
    </p>

    <form method="post" action="${flowExecutionUrl}">
        <!-- Add a CSRF token if Spring Security is enabled. -->
        <button type="submit"
                name="_eventId_decline"
                value="decline">
            No, go back
        </button>

        <button type="submit"
                name="_eventId_approve"
                value="approve">
            Approve
        </button>
    </form>
</section>
```

In this example:

- `c:out` escapes text when writing into HTML elements, preventing untrusted content from rendering as active markup.
- `flowExecutionUrl` is the **execution continuation URL** supplied by Web Flow in a properly integrated view context. Never point this form at start URLs like `/checkout` or `/booking`.
- Button names `_eventId_approve` and `_eventId_decline` send events to the **subflow's `ask` state**.
- The subflow returns an outcome; the JSP never decides which service to call or which final URL to redirect to.

Depending on your view integration, input variables may need to be explicitly exposed in the model or accessed via the appropriate scope. If `title` or `summary` fails to appear in the JSP, check whether the input entered flow scope and check your view resolver configuration instead of copying data into a shared HTTP session attribute.

### 9.1. Using `_eventId` by Value Is Also Possible

Instead of button name suffixes:

```html
<button type="submit" name="_eventId" value="decline">
    No, go back
</button>
<button type="submit" name="_eventId" value="approve">
    Approve
</button>
```

In Web Flow HTTP integrations supporting this convention, the framework reads the event ID from `value`. Both styles are valid when configured accordingly, but **do not mix** conflicting event markers in the same request.

### 9.2. Access Control and CSRF Checks

A CSRF token must be included in the form using the appropriate Spring Security and view-engine mechanism. A form with valid event buttons but missing a CSRF token will receive HTTP 403 before reaching Web Flow.

The text in `summary` must also never replace authorization checks. When the user approves an order, the service must still verify that `cartId` belongs to the current user and that prices/inventory have not changed; when approving a booking, the service must verify the slot is still valid and unclaimed.

## 10. Scopes, Execution, and Input/Output When Calling a Subflow

A subflow is part of a multi-step journey. Scopes keep data from colliding:

| Scope | Usage in This Example | Risk If Misunderstood |
| --- | --- | --- |
| `requestScope` | Transient data for one request/event | Does not survive across steps if left only in request scope |
| `viewScope` | Data supporting the currently displayed view-state | Leaving the view-state drops the data |
| Caller's `flowScope` | `cartId`/`slotId` and summary per root flow | Does not automatically become the subflow's `flowScope` |
| Subflow's `flowScope` | `title`, `summary` declared as inputs | Not shared globally between checkout and booking |
| `conversationScope` | Shared context across root flow and subflows in one conversation | Not a global HTTP session scope across all root flows |
| HTTP session | May hold multiple executions for one browser | Forms stored directly in session can be overwritten across tabs |

A declaration such as:

```xml
<input name="summary" value="flowScope.cartSummary" />
```

inside the caller's `<subflow-state>` **reads from the caller** and binds the value to the subflow's input. Inside the subflow, `summary` belongs to that specific invocation's context.

### 10.1. When Is `<output>` Needed?

In the current design, only the `approved` or `declined` outcome is needed because the root flow already holds `cartId`/`slotId` and picks the right service. If the subflow also lets the user select an option—such as a decline reason—you can return extra data via `<output>` on the end-state:

```xml
<!-- Illustrative extension: if the subflow captures a valid declineReason. -->
<end-state id="declined">
    <output name="declineReason"
            value="flowScope.declineReason" />
</end-state>
```

The caller receives outputs via the subflow input/output contract (for example, accessing outcome event attributes during transition handling). Only add outputs when the caller truly needs them; do not turn a simple confirmation prompt into a large object graph.

### 10.2. Contracts Prevent Hidden Coupling

Bad design:

```text
Subflow sharedConfirmation directly reads:
  conversationScope.cartId
  conversationScope.bookingSlot
  sessionScope.currentUserOrder

And infers whether the caller is checkout or booking.
```

Good design:

```text
Caller passes title + summary.
Subflow returns approved / declined.
Caller handles its own business ID and service.
```

The good design is easy to unit-test in isolation and prevents the subflow from depending on variables absent in other journeys.

## 11. Notes on Error Handling and Business Operations

### 11.1. Confirming Does Not Automatically Authorize Data Writes

The `approve` event is a client signal; a user can manually POST `_eventId=approve`. The flow is only the navigation layer. **Authorization and business validation must live in the service** invoked by the caller.

For example, `orderService.placeOrder(cartId)` must:

- Verify the cart belongs to the currently authenticated user.
- Re-read current prices, inventory, payment status, and eligibility rules.
- Persist a valid transaction within an appropriate transaction boundary.
- Return a result containing the business ID for subsequent user lookup.

Similarly, `bookingService.reserve(slotId)` must verify the slot has not been claimed by a concurrent transaction and enforce double-booking constraints.

### 11.2. Handling Duplicate Requests

A confirmation form can be submitted twice due to double-clicks, network retries, or two tabs duplicating the same continuation URL. Even though the repository manages execution keys, **do not rely on it as the sole guard against duplicate database writes**.

Common business safeguards include:

1. An idempotency key tied to the intended operation, persisted and checked in the service.
2. Unique constraints or single-transition status checks in the database.
3. Appropriate transaction isolation/locking when two requests contend for the same slot or order.
4. Returning the same business result on valid retries instead of inserting a second record.

The shared subflow should never contain order- or booking-specific deduplication logic; **each service** enforces its own invariants.

### 11.3. What If the Service Throws an Exception?

In the caller XML, `<evaluate>` inside the `approved` transition can throw an exception if the service fails. Never let an exception fall back into a `declined` outcome, because `declined` means **the user said no**, not that the service failed.

Distinguish clearly:

| Situation | Meaning | Handling |
| --- | --- | --- |
| `declined` | User did not agree | Return to previous screen, no business write occurred |
| `approved`, service succeeds | Confirmed and saved successfully | Navigate to result page |
| `approved`, business validation error | User agreed, but data changed/became invalid | Show message and let user re-select or edit |
| `approved`, infrastructure failure | DB/API failure or timeout | Handle exception, retry safely, and recover per policy |

Design explicit action/error states, exception handlers, or structured service-result handling in the caller. Never mask system errors under a "Declined" label.

### 11.4. When Should You *Not* Use a Subflow?

If two steps merely share colors/buttons while having very different semantics (one requires an electronic signature, another requires OTP verification or multi-level approval), **do not force them into a simple two-button subflow**. When business rules introduce distinct form binding, validation, identity verification, or deadlines, design separate contracts and state machines or abstract at the right level.

## 12. Testing the Subflow in Isolation

Before testing both callers, verify the contract of `sharedConfirmation`:

| Test Case | Input | Event | Expected Result |
| --- | --- | --- | --- |
| Display confirmation | Valid `title` and `summary` | None yet | Enters view-state `ask`, renders expected data |
| Approve | Both inputs valid | `approve` | Ends subflow with outcome `approved` |
| Decline | Both inputs valid | `decline` | Ends subflow with outcome `declined` |
| Missing required input | Missing `title` or `summary` | — | Input error caught per input configuration |
| Invalid event | Valid inputs | `unknown` | Does not illegally transition to `approved` |
| Input containing HTML | `summary` contains `<script>` string (illustrative) | None yet | View escapes it; HTML/JS is not executed |
| Multiple launches | Data from two distinct callers | Two independent events | No cross-talk between executions |

### 12.1. Flow-Level Test Pseudocode

```text
launchFlow("sharedConfirmation", {
    title: "Confirm order?",
    summary: "2 items, delivery in Hanoi"
})
assertCurrentState("ask")
assertRenderedTitle("Confirm order?")

signalEvent("approve")
assertFlowEndedWith("approved")

launchFlow("sharedConfirmation", {
    title: "Confirm booking?",
    summary: "Dec 15, 09:00"
})
signalEvent("decline")
assertFlowEndedWith("declined")
```

This is **pseudocode describing test goals**, not a runnable API verbatim. With an appropriate Spring Web Flow version, use its flow execution test support and mock external contexts, adapting class and method names to the actual library.

## 13. Integration Testing Both Callers

Testing the subflow alone **does not prove the callers invoke the right services**. Add scenarios starting from the `checkout` and `booking` entry URLs, preserving **HTTP session and execution keys** across requests, and asserting outcomes.

### 13.1. Caller Test Matrix

| Scenario | Checkout | Booking |
| --- | --- | --- |
| Start flow | Accepts valid `cartId` | Accepts valid `slotId` |
| Enter subflow | Passes cart title/summary | Passes slot title/summary |
| User declines | Returns to `reviewCart` | Returns to `reviewSlot` |
| After decline | `orderService.placeOrder` **not called** | `bookingService.reserve` **not called** |
| User approves | Calls `orderService.placeOrder` per contract | Calls `bookingService.reserve` per contract |
| Outcome | Creates one `orderId` | Creates one `bookingId` |
| Service error | Displays/recovers checkout per design | Displays/recovers booking per design |
| Duplicate submit | Does not create two unintended orders | Does not reserve twice unintentionally |

### 13.2. HTTP Test Request Sequence

```text
1. GET /checkout?cartId=...
   -> start root flow, retain session/cookie.

2. Extract continuation URL from reviewCart view.
   POST that URL + _eventId=askConfirmation.

3. Extract continuation URL from shared/confirmation view.
   Verify title/summary match the cart.

4a. POST that URL + _eventId=decline.
    -> reviewCart; orderService has not been called.

4b. In an independent execution/test, POST that URL + _eventId=approve.
    -> checkout completed; orderService called exactly once.
```

Repeat for `/booking?slotId=...` and verify the booking service. **Never hardcode** keys like `e1s1`; actual continuation URLs can change across pauses depending on repository and redirect policies.

When using `MockMvc`, reuse `MockHttpSession` across requests. With a browser/Playwright, retain the cookie jar within the same `BrowserContext`. When Spring Security is enabled, tests must provide valid CSRF tokens and authentication; if a request is blocked before reaching the flow, that is not a subflow bug.

### 13.3. Verifying Data Isolation Between Flows

Within a single HTTP session, test:

1. Open the two separate **start URLs** for `checkout` and `booking`.
2. Advance `checkout` to confirmation with an order question.
3. Advance `booking` to confirmation with an appointment question.
4. Return to `checkout`: its prompt must still describe the order, unaffected by `booking`.
5. Decline `booking` and approve `checkout`: only the order service executes.

If results mix, check for accidental storage of `title`/`summary` in a shared HTTP session attribute, a singleton bean with mutable state, or reusing the same **execution key** via duplicated tabs. Subflow data must belong to each execution/conversation, never a global variable cache.

## 14. Common Mistakes and Diagnostics

| Symptom | Possible Cause | Diagnostic Step |
| --- | --- | --- |
| Caller never enters confirmation | `subflow="..."` ID does not match registry | Check flow ID and definition path |
| Confirmation view has blank title/summary | Caller missing `<input>`, mismatched input name, or scope not exposed | Inspect input contract and view model |
| Approve clicked but caller never proceeds | Subflow end-state `approved` does not match caller's `on` | Match outcome event names exactly |
| Decline still creates an order | Side effect placed inside subflow or before outcome handling | Move write call into caller's `approved` branch |
| Button click restarts the flow | Form action points to start URL, missing execution key | Use `flowExecutionUrl` of the active view-state |
| Event not recognized | Button name doesn't match `_eventId_approve` / `_eventId_decline` | Inspect HTTP form payload |
| Submit returns 403 | Invalid CSRF token or auth context | Check Spring Security filters and form |
| Service executes twice | Double-click, retry, or stale execution/snapshot | Add idempotency/database constraints |
| Checkout and booking mix prompts | Global mutable state or shared HTTP session key | Scope inputs to each subflow call |
| Approved, yet service failed | Missing exception or business-error branch | Design explicit recovery state in caller |
| Browser Back shows stale prompt | Snapshot/history and old URL still accepted | Review retention, back events, and business checks |
| Subflow opened directly unexpectedly | Routing/authorization does not restrict entry points | Verify mappings, security, and required inputs |

### 14.1. Layered Debugging Procedure

When troubleshooting, check in order:

```text
1. Are the root route and flow ID correct?
2. Does the caller reach the subflow-state?
3. Can the registry locate sharedConfirmation?
4. Are title/summary passed via input mappings?
5. Does the view render the right prompt and continuation URL?
6. Does the POST carry approve/decline and a valid session/execution key?
7. Which subflow end-state (approved/declined) is reached?
8. Does the caller have a transition matching that outcome?
9. Does the caller's service run, validate, and return a result?
```

Avoid logging raw session cookies, execution keys, customer details, or payment data. Use correlation IDs and non-sensitive state/event names for tracing.

## 15. Extended Exercises

### Exercise 1 — Add a Third Caller

Create a `submitApplication` flow where users review an application and confirm submission. Reuse `sharedConfirmation`:

```xml
<subflow-state id="confirmSubmit"
               subflow="sharedConfirmation">
    <input name="title"
           value="'Confirm application submission?'" />
    <input name="summary"
           value="flowScope.applicationSummary" />

    <transition on="approved" to="submitted">
        <evaluate
            expression="applicationService.submit(flowScope.draftId)"
            result="flowScope.applicationId" />
    </transition>

    <transition on="declined"
                to="reviewApplication" />
</subflow-state>
```

**Question:** Do you need to modify the shared subflow? **Answer:** No, as long as the third caller only needs `title`/`summary` inputs and the `approved`/`declined` outcomes. You only register the `submitApplication` root flow and prepare the caller's data and service.

### Exercise 2 — Mismatched Outcome

The subflow defines:

```xml
<end-state id="approved" />
```

Yet the caller writes:

```xml
<transition on="confirm" to="completed" />
```

**Question:** Why doesn't the transition match? **Answer:** The event delivered to the caller is determined by the `end-state` ID `approved`, not by the internal `approve` button event nor a developer-invented `"confirm"` label. The caller needs `on="approved"`.

### Exercise 3 — Where to Put Database Writes

A developer proposes passing `operation="placeOrder"` into the subflow and letting the subflow pick `orderService` or `bookingService`.

**Task:** Explain why this is a poor extension for a simple confirmation subflow. **Guidance:** It increases coupling, ties the subflow to domain logic, complicates authorization and testing, and exposes an operation selector that clients might tamper with if poorly guarded. Keep services in callers and return outcomes only.

### Exercise 4 — Back/Refresh and Stale Data

A user opens the confirmation page and leaves it idle; meanwhile, someone else books the appointment slot. Then the first user clicks Approve.

**Question:** Do the cached snapshot and old summary guarantee booking success? **Answer:** No. `bookingService.reserve(...)` must verify slot availability at execution time using proper transactions/constraints. On failure, the caller must report a business error and guide the user to choose another slot.

### Exercise 5 — Designing a Deduplication Test

During checkout, two `approve` POST requests arrive nearly simultaneously from two tabs sharing the same continuation URL.

**Task:** Verify that two orders are never created from one checkout intent. **Hint:** Test service idempotency/unique constraints under race conditions, and verify repository concurrency policy. Never treat a single test showing the subflow `end-state` reached once as proof of deduplication.

## 16. Practice Completion Criteria

Consider the exercise complete when:

- [ ] The registry resolves all three flows: `sharedConfirmation`, `checkout`, and `booking`.
- [ ] The subflow accepts `title` and `summary` inputs with agreed names/types.
- [ ] The confirmation view renders accurate content and escapes user data.
- [ ] The form uses a valid continuation URL and sends `approve` or `decline`.
- [ ] `approved`/`declined` end-states map cleanly to transitions in both callers.
- [ ] The `declined` branch never invokes order or booking services.
- [ ] The `approved` branch invokes only **the service matching that caller**.
- [ ] Services enforce authorization, business rules, and duplicate-request protection.
- [ ] Tests cover sessions/keys, two root flows in one session, validation errors, and service failures.
- [ ] Data needed after the flow ends is stored under a business ID rather than tied to continuation URLs.

## 17. Key Takeaways

- A **subflow** is a reusable flow definition invoked via `<subflow-state>`, not merely a shared JSP.
- A clean contract consists of **`title`/`summary` inputs** and **`approved`/`declined` outcomes**. Callers do not need to know the subflow's internal states.
- **The `end-state` ID** inside the subflow determines the outcome event received by the caller. Internal button events are a separate concept.
- Creating orders, reserving slots, and checking permissions **belong to each caller's root flow/service**, never inside the shared confirmation subflow.
- Each subflow invocation participates in the **active journey's execution**; data scopes must ensure multiple tabs or flows never collide.
- Test not only the Approve/Decline buttons, but also **continuation URLs, sessions, events, business errors, retries, and idempotency**.
- **Good reuse shares only genuine commonality** while preserving boundaries between navigation and each journey's domain logic.
