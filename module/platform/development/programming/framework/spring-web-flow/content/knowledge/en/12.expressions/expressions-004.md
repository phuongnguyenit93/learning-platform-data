# Referencing Spring Beans and Invoking Methods in Web Flow Expressions

> **Chapter:** Expressions  
> **Module:** SPRING_WEB_FLOW  
> **Objective:** Learn how to invoke Spring beans from flow definitions using expressions, pass data across scopes, receive results, handle events and exceptions; distinguish reading data from business write actions; configure, secure, and test expressions in multi-step web journeys.

## 1. The Problem: Flow Definitions Need to Call Java Code

Consider a **consultation booking** workflow:

1. The user selects a time slot at `chooseSlot`.
2. Web Flow checks eligibility to proceed to review.
3. The user confirms at `review`.
4. The service creates the booking, or returns the reason why it cannot be booked yet.

Flow XML is well suited for describing **states**, **events**, and **transitions**, but should not contain queries, transactions, or complex business rules. Those parts typically belong in Spring beans managed by the `ApplicationContext`.

Instead of embedding business logic in XML, we declare an expression:

~~~xml
<evaluate expression="bookingCatalog.findAvailableSlots()"
          result="viewScope.availableSlots"/>
~~~

The expression instructs Web Flow to look up the bean named `bookingCatalog`, call `findAvailableSlots()`, and assign the return value to `viewScope.availableSlots`. It serves as the **bridge between the flow definition and application logic**, not Java code written directly inside XML.

Points to remember:

- **Spring beans** provide the implementation and dependencies.
- **Expressions** specify the bean, method, arguments, and optionally where to store the result.
- **FlowExecutor** evaluates the expression at the declared lifecycle hook.
- **Events/transitions** determine the next step, rather than relying solely on method names.

## 2. How Do Bean-Referencing Expressions Work?

In a typical Spring Web Flow setup, expressions can access beans from the Spring `ApplicationContext` through Web Flow's variable and bean resolution mechanism.

~~~text
Spring ApplicationContext
  ├─ bookingCatalog
  ├─ bookingPolicy
  ├─ bookingService
  └─ bookingAction
           |
           v
Flow definition
  <evaluate expression="bookingAction.submit(requestContext)"/>
           |
           v
Web Flow expression evaluator
  -> resolves "bookingAction"
  -> selects method "submit"
  -> resolves parameter "requestContext"
  -> invokes method
  -> returns result to action-state/flow
~~~

Key concepts:

| Expression Part | Meaning | Example |
| --- | --- | --- |
| Bean name | Identifies a Spring-managed object | `bookingCatalog` |
| Property access | Reads a property of an object/scope | `flowScope.booking.slotId` |
| Method invocation | Executes a method with arguments | `bookingPolicy.canReview(flowScope.booking)` |
| Context variable | Execution/request data | `requestContext`, `flowScope` |
| Result | Value returned after evaluation | `List<SlotView>`, `boolean`, `Event` |

**Syntax note:** Spring Web Flow has different versions and expression mechanisms across the Spring ecosystem. Expressions like `bookingService.load(...)` in Web Flow documentation are resolved using **Web Flow's evaluation context**; do not automatically replace them with the `@bookingService` bean-reference syntax just because you saw that syntax in a standalone SpEL application. The expression parser configuration and library version determine the actual supported syntax.

### 2.1. Bean Name and Class Name Are Two Different Things

Suppose Spring has:

~~~java
import org.springframework.stereotype.Service;

@Service("bookingCatalog")
public class DefaultBookingCatalog {
    public java.util.List<SlotView> findAvailableSlots() {
        // Example: returns read-only data for display.
        return java.util.Collections.emptyList();
    }
}
~~~

In XML, the reference is `bookingCatalog`, **not** `DefaultBookingCatalog`. The class and method above are illustrative examples; `SlotView` is an application-defined type.

If using `@Component` without specifying a name, Spring typically derives the bean name using default naming rules. However, for long-lived flows, **explicit and consistent bean names** usually make expressions easier to read.

### 2.2. The Bean Must Reside in an ApplicationContext Visible to Web Flow

A Java class instantiated with `new`, or a bean that only exists in an `ApplicationContext` outside Web Flow's resolution scope, will not automatically be found by expressions.

When debugging a "bean not found" error, verify:

1. Was the bean registered via annotation scanning or Spring configuration?
2. Does the bean name match the name in the expression exactly?
3. Which `ApplicationContext` are `FlowBuilderServices`/`FlowExecutor`/the registry using?
4. Are parent/child application contexts hiding the bean from Web Flow's visibility?
5. Is there another bean or variable with the same name causing lookup ambiguity?

## 3. Distinguishing Beans and Variables in Flow Scope

A flow execution has multiple scopes. For example:

~~~text
bookingService           -> Spring bean (business logic)
bookingCatalog           -> Spring bean (data reading)
flowScope.booking        -> draft for the current execution
viewScope.availableSlots -> data specific to the current view
requestParameters.slotId -> HTTP parameter string
requestContext           -> Web Flow execution context
~~~

| Component | Managed By | Lifecycle | Used For |
| --- | --- | --- | --- |
| Spring bean | Spring container | Follows bean scope, usually singleton | Holds services, policies, actions, converters |
| `flowScope` | Web Flow | Within a single flow execution | Holds DTOs/drafts across multiple states |
| `viewScope` | Web Flow | While a view-state is active | Screen-specific temporary data |
| `requestScope` | Web Flow | During a single request cycle | Short-lived data |
| `conversationScope` | Web Flow | Within a conversation, may span flow/subflows | Shared data by design |
| `requestParameters` | HTTP request | Single request | Receiving raw input from browser |

A **singleton bean** can be invoked concurrently by multiple flow executions. Therefore, never store per-user drafts in a mutable field on a singleton service.

**Wrong approach:**

~~~java
@Service("bookingService")
public class BookingServiceImpl {
    private BookingDraft currentBooking; // Unsafe when shared concurrently.
}
~~~

**Proper approach:** keep `BookingDraft` inside the flow execution and pass it into service methods when needed. Services should generally avoid holding per-browser temporary state in instance fields.

### 3.1. Why Reference Scopes Explicitly?

In examples and complex flows, `flowScope.booking` is clearer than a bare `booking` when disambiguating from a bean or variable of the same name. Depending on expression location and variable resolution rules, Web Flow may support short names; however, explicit scoping reduces ambiguity and makes the data's lifecycle immediately visible to readers.

## 4. Common Places Where Expressions Invoke Beans

Web Flow evaluates expressions when execution reaches the declared **hook point**. The same method may run a different number of times depending on where it is placed.

| Location | When Executed? | Suitable Tasks |
| --- | --- | --- |
| `on-start` | When the flow starts | Initializing drafts, request IDs |
| `on-entry` | When entering a state | Preparing data for that step |
| `on-render` | When the view is prepared to render per Web Flow's lifecycle | Loading display data that may change |
| `transition` | When a transition is accepted | Preparing summary or event-dependent data |
| `action-state` | When the flow enters an action execution state | Calling services and emitting an outcome |
| `decision-state` | When evaluating a branching condition | Calling a read-only policy, returning a boolean |
| `on-end` | When the flow ends | Cleaning up appropriate temporary resources |

Do not place an **order creation** operation inside `on-render`, because a view can be re-rendered multiple times due to page refreshes or navigating back. An action with side effects must be placed in a business step that manages outcomes and retries, such as `action-state reserve`.

### 4.1. Same Expression Pattern, Different Execution Hooks

~~~xml
<!-- Called when the flow starts. -->
<on-start>
    <evaluate expression="bookingService.newDraft()"
              result="flowScope.booking"/>
</on-start>
~~~

~~~xml
<!-- Called when preparing to render the view-state. -->
<on-render>
    <evaluate expression="bookingCatalog.findAvailableSlots()"
              result="viewScope.availableSlots"/>
</on-render>
~~~

~~~xml
<!-- Called when action-state reserve is triggered. -->
<action-state id="reserve">
    <evaluate expression="bookingAction.submit(requestContext)"/>
    <transition on="booked" to="completed"/>
</action-state>
~~~

**The execution hook is part of the business requirement.** Getting the bean and method names right is not enough if the expression is placed at the wrong lifecycle point.

## 5. Complete Example: Bean + Expression + State + Event

The following XML snippet describes a simplified booking flow. `BookingDraft`, Java beans, views, validators, and Spring MVC/Web Flow configuration must be supplied by the application.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="chooseSlot">

    <!-- Each execution gets its own draft. -->
    <on-start>
        <evaluate expression="bookingService.newDraft()"
                  result="flowScope.booking"/>
    </on-start>

    <view-state id="chooseSlot"
                view="booking/choose-slot"
                model="booking">
        <on-render>
            <evaluate expression="bookingCatalog.findAvailableSlots()"
                      result="viewScope.availableSlots"/>
        </on-render>
        <binder>
            <binding property="slotId" required="true"/>
            <binding property="attendees" required="true"/>
        </binder>
        <transition on="next" to="checkReviewEligibility"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <decision-state id="checkReviewEligibility">
        <if test="bookingPolicy.canReview(flowScope.booking)"
            then="review"
            else="chooseSlot"/>
    </decision-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="confirm" to="reserve" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingAction.submit(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
        <transition on="statusUnknown" to="pending"/>
    </action-state>

    <view-state id="pending" view="booking/pending">
        <transition on="checkStatus" to="checkStatus" bind="false"/>
    </view-state>

    <action-state id="checkStatus">
        <evaluate expression="bookingAction.checkStatus(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="pending" to="pending"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

The flow illustrates three ways methods are used:

1. **Creating data:** `bookingService.newDraft()` returns an object assigned to `flowScope.booking`.
2. **Reading/checking data:** `bookingCatalog.findAvailableSlots()` returns a list, while `bookingPolicy.canReview(...)` returns a boolean to decide the branch.
3. **Executing business logic:** `bookingAction.submit(requestContext)` returns an `Event` whose ID matches a transition in the `action-state`.

The outcomes `booked`, `slotUnavailable`, and `statusUnknown` are simply application-defined events, **not exception types automatically generated by Web Flow**.

### 5.1. Request Journey from the Expression Perspective

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as FlowExecutor
    participant C as bookingCatalog
    participant P as bookingPolicy
    participant A as bookingAction
    participant S as bookingService

    U->>B: Open /booking
    B->>F: GET start flow
    F->>S: newDraft()
    S-->>F: BookingDraft
    F->>C: findAvailableSlots()
    C-->>F: List of slots
    F-->>B: chooseSlot page

    U->>B: Enter data and Next
    B->>F: POST event=next
    F->>F: Bind/validate model
    F->>P: canReview(booking)
    P-->>F: true
    F-->>B: review page

    U->>B: Click Confirm
    B->>F: POST event=confirm
    F->>A: submit(requestContext)
    A->>S: reserveOnce(booking)
    S-->>A: BookingOutcome
    A-->>F: Event booked/slotUnavailable/statusUnknown
    F-->>B: View or redirect per transition
~~~

The diagram depicts **logical ordering**, not every HTTP redirect detail, render count, or callback order. View rendering configuration, repositories, and Web Flow versions may introduce additional requests.

## 6. Java Example: Declaring Spring Beans Invoked from the Flow

For the XML above to resolve, the application must register beans under the names referenced by the expressions.

~~~java
import org.springframework.stereotype.Service;

@Service("bookingService")
public class BookingServiceImpl implements BookingService {

    @Override
    public BookingDraft newDraft() {
        BookingDraft draft = new BookingDraft();
        draft.setRequestId(java.util.UUID.randomUUID().toString());
        return draft;
    }

    @Override
    public BookingOutcome reserveOnce(BookingDraft draft) {
        // In practice: verify permissions, final validation,
        // transaction, and idempotency via requestId.
        throw new UnsupportedOperationException(
                "Example must be implemented by the application");
    }
}
~~~

~~~java
import org.springframework.stereotype.Component;

@Component("bookingPolicy")
public class BookingPolicy {

    public boolean canReview(BookingDraft draft) {
        return draft != null
                && draft.getSlotId() != null
                && draft.getAttendees() != null
                && draft.getAttendees() > 0;
    }
}
~~~

~~~java
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

@Component("bookingAction")
public class BookingAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event submit(RequestContext context) {
        BookingDraft draft =
                (BookingDraft) context.getFlowScope().get("booking");
        BookingOutcome outcome = bookingService.reserveOnce(draft);

        switch (outcome.getStatus()) {
            case CONFIRMED:
            case ALREADY_CONFIRMED:
                context.getFlowScope().put(
                        "bookingId", outcome.getBookingId());
                return new Event(this, "booked");
            case SLOT_UNAVAILABLE:
                return new Event(this, "slotUnavailable");
            case OUTCOME_UNKNOWN:
                return new Event(this, "statusUnknown");
            default:
                throw new IllegalStateException(
                        "Unhandled booking outcome");
        }
    }

    public Event checkStatus(RequestContext context) {
        // Example requiring application implementation: read/reconcile by requestId only.
        return new Event(this, "pending");
    }
}
~~~

`BookingDraft`, `BookingOutcome`, `BookingService`, `SlotView`, and `bookingCatalog` are illustrative application-defined components. For a runnable application, implement them and wire Spring/Web Flow according to your version.

### 6.1. Spring Dependency Injection Still Applies

Even though XML invokes `bookingAction.submit(...)`, `BookingAction` itself remains a Spring bean whose `BookingService` dependency is constructor-injected. Web Flow does not need to instantiate objects itself or manage database connections directly.

This enables:

- Swapping service implementations in tests.
- Applying transaction and security interceptors at appropriate service boundaries.
- Sharing services across MVC controllers/APIs and flows without duplicating business logic.
- Keeping flow XML primarily as a **navigation map**.

### 6.2. Be Careful with @Transactional

If `reserveOnce` writes to a database, the transaction should be designed at the **service** boundary and invoked through a Spring-managed bean/proxy. Calling the same method internally on `this` can bypass Spring proxies in certain setups.

Do not open a database transaction in `on-start` to span through `review`; users may pause mid-form for a long time, and the flow pauses across multiple HTTP requests.

## 7. Passing Arguments to Methods

Expressions can pass literals, data from scopes, or the request context:

~~~xml
<!-- Pass data already bound to the model. -->
<evaluate expression="bookingPolicy.canReview(flowScope.booking)"/>

<!-- Pass a static string, solely to illustrate a non-mutating lookup method. -->
<evaluate expression="bookingCatalog.findByCategory('CONSULTING')"
          result="viewScope.categories"/>

<!-- Pass RequestContext itself when the action needs to coordinate messages/scopes. -->
<evaluate expression="bookingAction.submit(requestContext)"/>
~~~

Not every method needs the full `RequestContext`. If a method only needs `BookingDraft`, taking a strongly typed parameter in plain Java makes unit testing much easier.

### 7.1. Pass Converted Values Rather Than Raw Strings

Suppose a form submits:

~~~text
attendees=3&slotId=550e8400-e29b-41d4-a716-446655440000
~~~

Binding from HTTP into `BookingDraft` should occur in the `view-state`, with explicit converters/validators. The service then receives a typed DTO:

~~~java
public boolean canReview(BookingDraft draft) {
    return draft != null && draft.getAttendees() != null
            && draft.getAttendees() >= 1;
}
~~~

Avoid passing `requestParameters.attendees` directly to a sensitive service and assuming it is an already-validated number. `requestParameters` contains untrusted data belonging only to the current request.

### 7.2. Method Overloading and Nulls

If a bean has multiple overloads:

~~~java
public Quote estimate(Integer attendees) { /* ... */ }
public Quote estimate(String attendees)  { /* ... */ }
~~~

The expression evaluator must select a method based on runtime argument types; when a value is `null` or an unconverted string, resolution may behave unexpectedly. For APIs called from flows, prefer **distinct method names, minimal overloading, and typed parameters**.

A property such as `flowScope.booking.slotId` may be `null` if not yet initialized. Do not let expressions dereference deep null chains and expose stack traces to the UI. Enforce constraints at the binder/validator and provide an appropriate rejection path.

## 8. Receiving Return Values: result and Scopes

Methods can return data instead of an event. With `<evaluate>`, the `result` attribute specifies where to store the return value using framework syntax:

~~~xml
<on-start>
    <evaluate expression="bookingService.newDraft()"
              result="flowScope.booking"/>
</on-start>
~~~

~~~xml
<on-render>
    <evaluate expression="bookingCatalog.findAvailableSlots()"
              result="viewScope.availableSlots"/>
</on-render>
~~~

| Result Type | Typical Location | Why |
| --- | --- | --- |
| Flow draft | `flowScope.booking` | Needed across multiple states |
| Slot list for display | `viewScope.availableSlots` | Needed only while in the current view |
| Short-lived message/calculation | `requestScope` or message mechanism | Does not need long retention |
| Committed booking ID | Database; `flowScope` only holds the ID for display | Durable business result independent of execution |

**Not every result belongs in `flowScope`.** Large collections, connections, attached JPA entities, or network resources are unsuitable for storing in execution snapshots. Keep compact DTOs or IDs and re-query when necessary.

### 8.1. Distinguishing Data results from Navigation Events

Two examples:

~~~xml
<!-- Fetch data: store List in viewScope. -->
<evaluate expression="bookingCatalog.findAvailableSlots()"
          result="viewScope.availableSlots"/>
~~~

~~~xml
<!-- Obtain outcome: action-state uses Event to choose transition. -->
<action-state id="reserve">
    <evaluate expression="bookingAction.submit(requestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

If a method returns an `Event`, `action-state` can use the event ID to choose a transition. If a method returns a list of data, **that data does not automatically produce a meaningful destination state**. Place methods in the right hooks and understand their return contracts.

## 9. Methods in decision-state Should Be Read-Only Checks

`decision-state` is appropriate when the direction can be determined by a clear condition:

~~~xml
<decision-state id="checkReviewEligibility">
    <if test="bookingPolicy.canReview(flowScope.booking)"
        then="review"
        else="chooseSlot"/>
</decision-state>
~~~

The `canReview` method should **not create a booking, send an email, or modify balances**. It must reflect a condition that can be re-evaluated without side effects.

Why? A flow may be resumed from a snapshot, retried, or pass through the `decision-state` again. If `canReview` silently writes data, request replays could produce unintended consequences.

### 9.1. Decision-State Checks Do Not Replace Final Verification

Suppose `canReview` returned `true` because a slot was open. By the time the user clicks Confirm minutes later, someone else might have booked that slot.

Therefore:

- Decisions guide routing and user experience.
- The `reserveOnce` service must still check **current conditions** inside a proper transaction.
- When no space remains, the action emits `slotUnavailable` so the flow returns to `chooseSlot`.

**A true expression does not mean the transaction is safe.**

### 9.2. When Should a Method Return Boolean vs. Event?

| Need | Output to Consider | Mechanism |
| --- | --- | --- |
| "Is there enough data to review?" | Boolean | `decision-state` |
| "Can the booking be created or not?" | Meaningful outcome mapped to `Event` | `action-state` |
| "Fetch slot list to render" | Collection/DTO | `evaluate result=...` |
| "Prepare draft" | New DTO | `on-start` with `result` |

Avoid using a boolean "true/false" for a business operation with three or four distinct outcomes, as vital recovery information is lost.

## 10. Actions with Side Effects Only Run in Appropriate Places

A Java method invoked from an expression is **a real method call**, not an abstract description. It can write to a database, call external APIs, send emails, or throw exceptions.

| Location | Should Important Writes Run Here? | Reason |
| --- | --- | --- |
| `on-render` | No | View may re-render repeatedly |
| `decision-state` | No | Condition may be evaluated multiple times |
| Form `on-entry` | Usually no | Navigating back to the form may re-run it |
| Action on a Next transition | Only if intentional and replay-protected | Next is usually navigation |
| `action-state reserve` | Suitable if idempotency is protected | Has clear outcomes and recovery branches |
| `on-end` | Should not be the sole source of critical side effects | Flow completion is not a transaction/outbox |

Example of an error-prone write operation:

~~~xml
<!-- DO NOT: merely rendering review also creates a booking. -->
<view-state id="review" view="booking/review">
    <on-render>
        <evaluate expression="bookingService.reserveOnce(flowScope.booking)"/>
    </on-render>
</view-state>
~~~

Instead, have the `confirm` event lead to an `action-state` and call a **duplicate-protected** service.

### 10.1. Idempotency Independent of the Execution Key

If the response after a commit is lost, the user may resubmit from the old page. Web Flow's execution key is used for resuming flows/snapshots; **do not use it as a business idempotency key**.

A durable `requestId` for the booking attempt should be generated **once** in the draft, passed to `reserveOnce`, and protected by an appropriate unique constraint in the database.

When the service recognizes that a request already succeeded earlier, it should return the **existing booking ID**. When commit status cannot be confirmed, the action must return `statusUnknown` and support lookup/reconciliation instead of claiming failure.

## 11. Handling Exceptions When Expressions Fail to Run

Method calls via expressions can fail at multiple layers:

1. **Bean not found:** `bookingAction` is missing from `ApplicationContext`.
2. **Wrong method or signature:** typo, wrong argument count, unsuitable overload.
3. **Unable to convert parameter type:** method expects a typed ID but receives a malformed string.
4. **Null in property path:** `flowScope.booking` is not yet set.
5. **Exception from method:** service timeout, configuration error, constraint violation.
6. **Event/transition mismatch:** action returns an outcome with no matching path in XML.

Do not treat all of these as "user input error."

### 11.1. Classifying Errors for Proper Recovery

| Error | Responsible Layer | Resolution Approach |
| --- | --- | --- |
| Form field has wrong type | Binder/converter/validator | Stay in view-state, display field error |
| Time slot was just taken | Domain service | Outcome `SLOT_UNAVAILABLE`, action returns `slotUnavailable` |
| Bean does not exist | Wiring/config | Technical error; fix config, do not blindly retry |
| Method has no matching signature | Code/definition | Implementation bug; test and fix expression |
| Timeout before write, guaranteed no side effect | Service/adapter | Can route to controlled retry branch |
| Timeout after write command, result unknown | Service/adapter | `statusUnknown`, query by `requestId` |
| Unexpected programming error | Exception handler | Log/trace safely, do not fake a business event |

**A Java exception does not automatically become an `error` event** just because XML declares `<transition on="error">`. The action must emit an intentional event after classifying the outcome, or let Web Flow/MVC's exception handler handle technical errors.

### 11.2. Messaging via MessageContext

Once the service determines a business outcome, the action can add a message:

~~~java
context.getMessageContext().addMessage(
    new org.springframework.binding.message.MessageBuilder()
        .error()
        .source("slotId")
        .code("booking.slot.unavailable")
        .defaultText("That time slot is no longer available. Please choose another.")
        .build()
);
return new Event(this, "slotUnavailable");
~~~

`MessageContext` explains the situation to the user, while `Event` drives navigation. Verify message lifecycles when an `action-state` transitions to another `view-state`, especially across redirects, to ensure the message actually reaches the intended screen.

## 12. Beans, Expressions, and Security

Expressions can invoke methods, so they must be treated as **trusted application code**, not user-controlled string templates.

### 12.1. Never Concatenate HTTP Input into an Expression

**Unsafe:**

~~~text
expression = "bookingService." + requestParameters.methodName + "(...)"
~~~

The system must never let clients choose which bean or method name gets executed. **Expression text must be static inside developer-controlled flow definitions**, while user input is passed strictly as **values** through validated binders and models.

Good example:

~~~xml
<evaluate expression="bookingPolicy.canReview(flowScope.booking)"/>
~~~

The method name `canReview` is fixed. Users can modify `booking` fields via allowed bindings, but cannot dictate which method the framework calls simply via a request parameter.

### 12.2. Finding a Bean Does Not Mean the User Is Authorized to Call It

A service may be shared by both MVC APIs and Web Flow. Authorization to perform business actions must be checked at the **service/security boundary**, not merely assumed because the user navigated through the right state.

Before creating a booking:

- Verify the user is authenticated and authorized for the resource.
- Re-check prices, capacity, current conditions, and typed data.
- Execute within a transaction with duplicate protection.
- Do not trust `slotId` or `attendees` solely because they passed conversion.

A client can tamper with `_eventId` or submit requests from an old snapshot. **Well-structured transitions do not replace business authorization.**

### 12.3. Do Not Log Sensitive Parameters

When debugging expressions, log **flow ID, state ID, bean/method name, and controlled error codes**, rather than dumping all of `flowScope`, request parameters, or credentials. If logging an expression containing sensitive literals, mask them appropriately.

## 13. Performance: Methods May Be Invoked Multiple Times

An expression can execute several times within a single execution:

- User navigates back to an earlier state.
- View re-renders after a validation error.
- Browser refreshes or retries a request.
- Multiple tabs share an execution or valid snapshot.
- Flow calls a subflow and returns to the parent state.

Accordingly, differentiate designs:

| Method Type | Recommended Design |
| --- | --- |
| `findAvailableSlots()` | Read-only, bounded query; suitable for caching where appropriate |
| `canReview(draft)` | Lightweight, side-effect-free, deterministic within the same context |
| `newDraft()` | Initialized at a clear hook, not re-run on render |
| `reserveOnce(draft)` | Idempotent, short transaction, clear outcome |

### 13.1. Weighing on-entry vs. on-render

`on-entry` fits when data only needs loading upon **entering the state**. `on-render` fits when it must be recomputed on every render. However, if the slot list comes from a slow API, calling it in `on-render` can amplify queries during validation errors or refreshes.

Choose the hook based on desired UX, caching/timeouts, and data freshness. Even if the UI shows a slot as available, the service still needs to re-verify at commit time.

### 13.2. Do Not Keep Connections or Long-Lived Entities in Scopes

If `bookingCatalog.findAvailableSlots()` returns a set of attached JPA entities, storing them long-term in `flowScope` can cause serialization/snapshot failures and stale data. Return compact DTOs and retain only needed IDs.

## 14. Expressions in Parent Flows and Subflows

A main flow may invoke `verifyContact` to verify contact details:

~~~mermaid
flowchart TD
    P["Parent flow: review"] --> S["subflow-state verifyContact"]
    S --> V["Subflow: enterCode"]
    V -->|"verified"| R["Parent flow: reserve"]
    V -->|"cancelled"| C["Parent flow: review"]
~~~

Spring beans like `verificationService` can be used in the subflow, yet **parent and subflow scopes are not identical**. Do not assume `flowScope.booking` in a subflow refers directly to the parent flow's variable.

Design subflow **input/output** explicitly:

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="flowScope.booking.email"/>
    <transition on="verified" to="reserve"/>
    <transition on="cancelled" to="review"/>
</subflow-state>
~~~

The subflow must declare matching inputs and call the verification bean via its own expressions. When returning tokens/results, use declared output contracts and inspect them in the parent flow. Never store a user's "current email" inside a singleton bean.

## 15. Testing Bean Resolution and Method Invocation

**Service unit tests** are not enough to prove that flow XML invokes the right beans/methods. A test suite should verify wiring, events, and transitions together.

| Test Level | Scenario | Required Result |
| --- | --- | --- |
| Bean context test | `bookingAction`, `bookingPolicy`, `bookingCatalog` present | Beans resolve by exact name |
| Policy unit test | `canReview(validDraft)` | Returns true, no database writes |
| Action unit test | Service returns `SLOT_UNAVAILABLE` | Action returns Event `slotUnavailable` |
| Flow test | Start flow | `newDraft()` called, `flowScope.booking` populated |
| Flow test | Enter/render `chooseSlot` | `findAvailableSlots()` called at expected hook |
| Flow test | `next` with valid form | `canReview(...)` selects `review` state |
| Flow test | `next` with invalid data | Binding/validation keeps user in view-state |
| Flow test | `confirm` when slot available | `booked` leads to `completed` |
| Flow test | `confirm` when slot unavailable | `slotUnavailable` leads to `chooseSlot` |
| Flow test | Action returns undeclared event | Test catches XML/action contract mismatch |
| Integration | Call method through service proxy | Transactions/security active |
| Integration | Submit same request ID twice | No duplicate booking created |
| Security | Client alters event and non-whitelisted fields | No privilege escalation or mass assignment |

### 15.1. Business Expression Unit Tests Differ from Flow Tests

Pseudocode:

~~~text
given bookingService.reserveOnce(draft)
    returns BookingOutcome(SLOT_UNAVAILABLE)

event = bookingAction.submit(requestContextWith(draft))
assert event.id == "slotUnavailable"
~~~

This test only verifies that the action creates the right event. Next, test the flow:

~~~text
flow = start("booking")
assert state(flow) == "chooseSlot"
assert flowScope.booking != null

submit(flow, event="next", validSlotAndAttendees)
assert state(flow) == "review"

submit(flow, event="confirm", serviceOutcome=SLOT_UNAVAILABLE)
assert state(flow) == "chooseSlot"
~~~

This is **pseudocode**, not runnable Java API syntax. Real tests must use the testing harness compatible with your Web Flow version and configured Spring beans.

### 15.2. Testing Against Renamed Methods

A frequent bug occurs when refactoring Java from `findAvailableSlots()` to `listAvailableSlots()` without updating XML. Since expressions may only be resolved when a flow reaches a particular state, the application can start normally and only fail when a user opens that page.

Have integration tests traverse **all critical states**, including error branches and subflows, to catch:

- Wrong bean names.
- Wrong method names or parameter signatures.
- Wrong return types/outcomes.
- Null paths in scope.
- Events returned by Java that lack transitions in XML.

## 16. Diagnosing When Expressions Fail to Work

When seeing "expression evaluation failed" or a flow failing to transition, check in order:

1. **Did it reach the right state?** Validation may block transitioning before the expected method is called.
2. **Which hook holds the expression?** `on-start`, `on-entry`, `on-render`, transition, or `action-state`?
3. **Does the bean exist in the context used by Web Flow?** Is the name in XML spelled accurately?
4. **Is the method public with a matching signature?** Could typed parameters, overloads, or `null` cause resolution failure?
5. **Has scope data been created yet?** Does `flowScope.booking` still exist when resuming execution?
6. **Did converters/validators run properly?** Did HTTP input turn into a valid `BookingDraft`?
7. **What did the method return?** Collection, boolean, `Event`, or exception?
8. **Does the `action-state` declare a transition for that event?** Does `statusUnknown` have a path?
9. **Does the service have proper transaction and authorization setup?** Exceptions from Spring proxies/security can occur on invocation.
10. **Did the session/execution expire?** If an old key cannot be restored, the method may never have been called.

A useful trace (with private data masked):

~~~text
flow=booking
state=review
event=confirm
expressionBean=bookingAction
expressionMethod=submit
outcome=slotUnavailable
nextState=chooseSlot
~~~

This is an **illustrative log format**, not default output emitted by Spring Web Flow.

## 17. Common Design Mistakes

**Calling write methods in `on-render`.** A page refresh can trigger the side effect again. Place write operations in an `action-state` with idempotency.

**Using a singleton bean as form storage.** Concurrent flow executions can overwrite each other's data. Keep drafts in execution scopes.

**Letting clients pick bean/method names.** Concatenating request parameters into expressions creates unintended execution risks. Expressions must be trusted and static.

**Treating a `decision-state` check as permanently immutable.** Business conditions change over time; the service must re-verify at commit time.

**Using a single boolean-returning method for all outcomes.** Cannot distinguish success, sold-out slots, and unknown write outcomes. Use meaningful outcomes/`Event`s.

**Registering a bean in the MVC context while forgetting Web Flow's context.** Code compiles fine, yet expressions fail to find the bean at runtime. Test actual wiring.

**Inspecting raw URL strings while skipping validation.** `requestParameters` is neither typed nor trusted data. Bind and validate forms before calling services.

**Confusing messages with events.** Messages display feedback to users; `Event`s select transitions.

**Catching every exception and returning a retry event.** A timeout may happen after the write committed. Classify errors and guard transactions/idempotency.

**Storing huge collections or entities in `flowScope`.** Increases snapshot size and risks stale state. Keep data compact.

## 18. Practice Exercise: Invoking Beans at the Right Time in a Checkout Flow

Design a `checkout` flow consisting of `cart → delivery → review → submit → completed`. Spring provides the beans `checkoutDraftFactory`, `shippingCatalog`, `checkoutPolicy`, `checkoutAction`, and `checkoutService`.

Requirements:

1. When the flow starts, call `checkoutDraftFactory.create()` and store the result in `flowScope.checkout`.
2. At the `delivery` step, call `shippingCatalog.availableMethods(...)` to get shipping options and store them in `viewScope`.
3. At `review`, use a boolean-returning policy method to check eligibility to proceed to confirmation; do not create an order merely by rendering the view.
4. On `submit`, invoke `checkoutAction.submit(requestContext)`; emit events `placed`, `outOfStock`, and `statusUnknown`.
5. On `outOfStock`, transition back to `cart` to adjust quantities. On `statusUnknown`, let the user query status by request ID rather than blindly creating a new order.
6. Register the beans with Spring and ensure XML references exact bean names.
7. Write an integration test that intentionally renames a method to catch the expression error.
8. Write a test sending two concurrent `confirm` requests to prove the database does not create duplicate orders.

**XML Skeleton Hint:**

~~~xml
<on-start>
    <evaluate expression="checkoutDraftFactory.create()"
              result="flowScope.checkout"/>
</on-start>

<!-- Place inside view-state delivery -->
<on-render>
    <evaluate expression="shippingCatalog.availableMethods(flowScope.checkout)"
              result="viewScope.shippingMethods"/>
</on-render>

<action-state id="submit">
    <evaluate expression="checkoutAction.submit(requestContext)"/>
    <transition on="placed" to="completed"/>
    <transition on="outOfStock" to="cart"/>
    <transition on="statusUnknown" to="pending"/>
</action-state>
~~~

These are **illustrative XML fragments**, not a complete flow; place them appropriately in a flow definition and declare full states, beans, converters, validation, security, and recovery paths.

**Evaluation criteria:** only methods matching each responsibility are invoked at the right hooks; a flow can resume across multiple requests without losing its draft; every event has a transition; authorization and transactions live in the service; expressions never take method names from user-submitted data.

## 19. Summary and Self-Check Questions

In Spring Web Flow, expressions **reference Spring beans and invoke methods** at defined flow hooks. Return values can be **data** stored into scope, a **boolean** for a `decision-state`, or an **Event** helping an `action-state` pick a transition. Beans are managed by Spring; user data belongs to the flow execution; HTTP requests carry untrusted strings requiring binding/validation before reaching services.

Use **static, readable expressions**, place methods at the right lifecycle hooks, keep business logic and transactions in services, and test bean lookup, parameter types, outcomes, and recovery. Avoid treating expressions as a shortcut to bypass authorization, idempotency, or form validation.

**Self-check questions:**

1. In `bookingCatalog.findAvailableSlots()`, which part is the Spring bean name and which part is the method name?
2. Why is referencing `flowScope.booking` different from referencing `bookingService`?
3. When can an `on-render` invocation re-run, and which operations must not be placed there?
4. What does `result="viewScope.availableSlots"` do? When should `flowScope` be used instead of `viewScope`?
5. Why is `bookingPolicy.canReview(...)` more suitable for a `decision-state` than a booking-creation method?
6. When an action returns the `statusUnknown` event but XML lacks that transition, what needs to be fixed?
7. Why is passing user data as a **method argument** different in security terms from concatenating user data into a **method name**?
8. Which tests prove bean resolution is correct, and which tests prove write operations are not duplicated?
