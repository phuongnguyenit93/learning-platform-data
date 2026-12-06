# Distinguishing Listener Callbacks from Actions in Spring Web Flow Definitions

> **Chapter:** Listeners and Extensions  
> **Topic:** When to use **`FlowExecutionListener`** to observe a flow's lifecycle versus when to declare **actions** in a flow definition to handle business logic and navigation. This lesson uses a multi-step appointment booking workflow to connect states, events, transitions, scopes, exceptions, testing, and system observability.

## 1. One Journey, Two Completely Different Needs

Consider a consultation booking feature with these steps:

1. The user selects a time slot at `chooseSlot`.
2. They review the details at `review`.
3. They click **Confirm**, and the system calls a service to create the booking.
4. If space is available, the flow ends at `completed`; if the slot is full, the flow returns to `chooseSlot`.

At the same time, the operations team wants to know:

- How many times is a flow initialized?
- At which state do users most often drop off?
- How many times does the flow transition from `review` to `reserve`?
- When an exception occurs, what extra context should be added to the logs?

These two sets of needs can arise together while an execution runs, but they should not be mixed:

| Need | Appropriate Mechanism | Reason |
| --- | --- | --- |
| Check availability and create a booking | **Action** calling a domain service | A business step that determines the outcome and transition |
| Return event `booked` or `slotUnavailable` | Action in an `action-state` | The flow needs the result to move to the next state |
| Prepare data for the view | `on-entry` or `on-render` action | A declared part of the state's behavior |
| Measure how long a flow lasts | **FlowExecutionListener** | Observes lifecycle without driving business transitions |
| Count state transitions | Listener callback | Observes across many states/flows without modifying each definition |
| Record technical exceptions | Listener combined with logging/observability | Supplies diagnostic data; does not replace error handling |

**Core rule:** An **action** describes *what the flow must do*; a **listener callback** describes *what the system observes or extends when a lifecycle event occurs*. A listener must not become a place that hides important navigation logic from the flow definition.

## 2. The Big Picture: Definition, Execution, Action, and Listener

Spring Web Flow models multi-step web workflows using a **flow definition**, which contains **states**, **events**, and **transitions**. Each time a user starts the workflow, a **flow execution** is created with its own state and data.

~~~mermaid
flowchart TD
    D["Flow definition: booking"] --> S["States and transitions"]
    S --> A["Action: prepare / validate / save booking"]
    E["FlowExecutor: runs an execution"] --> S
    E --> L["FlowExecutionListener"]
    L --> O["Logs, metrics, traces"]
    A --> B["BookingService"]
    B --> DB[("Database")]
~~~

In the diagram:

- **FlowExecutor** coordinates the execution according to the flow definition.
- **Actions** are called by the flow at explicit places: on start, on state entry or exit, on transition, or when running an action-state.
- **Listeners** are registered with the flow runtime to receive lifecycle callbacks.
- **Services** execute business logic and enforce transactions, authorization, and consistency.

Key point: a callback can observe states/events just like an action, but **it does not share the same flow-control contract**. A listener method returning `void` is not interpreted by Web Flow as a `booked` event to pick a transition.

## 3. Direct Comparison Table

| Criterion | Action in Flow Definition | FlowExecutionListener Callback |
| --- | --- | --- |
| Where declared/attached | In flow XML: `on-start`, `on-entry`, `transition`, `action-state`, etc. | Registered on FlowExecutor/loader via configuration |
| What determines invocation time? | Action placement in the definition and current state executing | Execution lifecycle milestones the listener registers to observe |
| Scope | Usually bound to a specific state or flow | Can apply to many selected flows |
| Return value | Action can return an `Event`/result used by the flow | Callbacks do not return business events for transitions |
| Intended effect | Validate/persist business data, build model, decide outcome | Metrics, tracing, appropriate auditing, diagnostics |
| Workflow readability | Someone reading XML sees the steps and paths | Logic lives outside flow XML, hard to see if used for business logic |
| Testing | Unit test action + flow test transitions + service integration test | Unit test callback + integration test lifecycle/registration |
| Error recovery | Pick recovery event/transition or exception handler | Observe exception; does not fix business outcome itself |

Do not read this table as "a listener can never affect the context." Some callbacks can access `RequestContext`, and an exception thrown from a callback can affect flow execution. **That is precisely why listeners should be kept to clear observation responsibilities**, rather than turned into an implicit orchestrator.

## 4. What Forms Do Actions Take in a Flow Definition?

Beyond `action-state`, Spring Web Flow lets you place actions at positions representing workflow milestones. Common groups:

| Position | General Meaning | Example |
| --- | --- | --- |
| Flow `on-start` | Runs when starting a flow session | Create a draft with a request ID |
| State `on-entry` | Runs when entering a state | Prepare the list of available slots |
| `on-render` in a view-state | Runs when the view is prepared/rendered as configured | Load fresh display data |
| `transition` action | Runs along a state transition | Prepare summary when clicking Next |
| State `on-exit` | Runs when leaving a state | Clean up temporary view data if needed |
| `action-state` | Runs an action and branches by outcome/event | Booking succeeded vs. slot unavailable |
| Flow `on-end` | Runs when the flow ends as configured | Clean up short-lived flow-owned resources |

Lifecycle actions are still **actions belonging to the flow definition**. They are not `FlowExecutionListener` callbacks, even though milestone names like `on-start` and `sessionStarted` sound similar.

### 4.1. XML Example: Business Behavior Declared Explicitly

Below is a streamlined flow; model classes, services, action beans, validators, views, and Spring MVC integration configuration are provided by the application:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="chooseSlot">

    <var name="booking" class="com.example.booking.BookingDraft"/>

    <on-start>
        <!-- Initialize once for a new flow. -->
        <evaluate expression="bookingDraftFactory.initialize(booking)"/>
    </on-start>

    <view-state id="chooseSlot"
                view="booking/choose-slot"
                model="booking">
        <on-entry>
            <evaluate expression="bookingPresenter.prepareSlots(requestContext)"/>
        </on-entry>
        <binder>
            <binding property="slotId" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="confirm" to="reserve" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingAction.reserve(requestContext)"/>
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

Looking at the XML, a reader sees that **confirm leads to reserve**, and `reserve` has three defined outcomes. This is business-meaningful information, so it belongs visibly in the flow map rather than hidden inside a listener.

### 4.2. Does Using `on-entry` Make Listener Callbacks Redundant?

No. Both can occur around state entry, but their goals differ:

- `on-entry` prepares data or performs work that **the state requires** to function properly.
- Listener `stateEntering` / `stateEntered` callbacks observe execution movement, measure duration, or record traces.

If you remove the metrics listener, the flow still needs to prepare the slot list for the user to choose from. If you remove the data-preparation action, a logging listener will not supply the slot list on its own.

## 5. Actions Can Return Events for Navigation

In SWF, an action method typically takes `RequestContext` and returns an `Event`, or returns a result converted by the framework into an outcome according to the action mechanism used.

~~~java
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class BookingAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event reserve(RequestContext context) {
        BookingDraft draft =
                (BookingDraft) context.getFlowScope().get("booking");

        BookingResult result = bookingService.reserveOnce(draft);

        switch (result.getStatus()) {
            case CONFIRMED:
            case ALREADY_CONFIRMED:
                context.getFlowScope().put(
                        "bookingId", result.getBookingId());
                return new Event(this, "booked");
            case SLOT_UNAVAILABLE:
                return new Event(this, "slotUnavailable");
            case OUTCOME_UNKNOWN:
                return new Event(this, "statusUnknown");
            default:
                throw new IllegalStateException(
                        "Unhandled booking status");
        }
    }
}
~~~

`BookingDraft`, `BookingService`, `BookingResult`, and the statuses are **illustrative domain types**, not built-in Web Flow APIs. The service must guarantee authorization, transactions, and idempotency. `OUTCOME_UNKNOWN` should only be used when it is genuinely unknown whether a write committed; never emit it to mask programming bugs.

The action returns the `slotUnavailable` event and `FlowExecutor` picks the `on="slotUnavailable"` transition back to `chooseSlot`. A listener callback can observe the corresponding event/state change, but **does not replace the action's role of returning events**.

### 5.1. Why Is Handling Business Logic via a Listener the Wrong Direction?

Example of poor design:

~~~java
// ANTI-PATTERN: do not do this.
// Inside stateEntered(review):
//   call bookingService.reserveOnce(...) directly
//   mutate flow variables to force reaching completed
~~~

When the user merely navigates to the review page, the listener can run even though they have not confirmed. Thus **viewing the review page** risks creating a booking. Moreover, someone reading the XML cannot see where data writes happen, and testing becomes difficult. `reserveOnce` should only be called in the `reserve` action-state triggered by the `confirm` event.

## 6. Which Milestones Does FlowExecutionListener Observe?

Web Flow provides the `org.springframework.webflow.execution.FlowExecutionListener` interface and `FlowExecutionListenerAdapter` for handling specific callbacks. Common milestone groups:

| Lifecycle Group | Typical Callbacks | When Observed? |
| --- | --- | --- |
| Creating and starting a flow session | `sessionCreating`, `sessionStarting`, `sessionStarted` | When preparing/starting a flow session |
| Signaling an event | `eventSignaled` | When the execution processes an event |
| State transition | `transitionExecuting`, `transitionExecuted` | Around transition execution |
| Entering a state | `stateEntering`, `stateEntered` | Around entering a state |
| View rendering | `viewRendering`, `viewRendered` | Around rendering a view in Web Flow |
| Pausing and resuming | `paused`, `resumed` | When execution waits for the next request or resumes |
| Ending a flow session | `sessionEnding`, `sessionEnded` | When a flow session ends |
| Exception detected in execution | `exceptionThrown` | When execution notifies listeners of an exception |

This list is a conceptual map of common SWF APIs; **exact method signatures and invocation conditions must be checked against your project's library version**. For example, a flow with a subflow has nested session lifecycles, and not every callback corresponds to a separate HTTP request.

### 6.1. Do Not Confuse Callback Names with Action Names

`sessionStarted` is a callback observing that **a flow session has started**. `<on-start>` is an action slot declared in the flow definition. The two occurrences are close in time, but that does not make them interchangeable:

- Generating a business request ID required by the flow: use a declared startup action.
- Counting flow launches: use a listener and metrics.
- Enforcing authorization before sensitive operations: use security and services; a dedicated security listener can assist, but does not replace business-layer checks.

### 6.2. Do Not Guess Callback Ordering

A request moving from `review` to `reserve` typically involves **resuming the execution → receiving the confirm event → processing the transition → running the action-state → moving to an end/view-state → responding**. Listeners can receive multiple interleaved callbacks.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser
    participant Executor as FlowExecutor
    participant Listener as FlowExecutionListener
    participant Action as BookingAction
    participant Service as BookingService
    User->>Browser: Click Confirm
    Browser->>Executor: POST execution key, event confirm
    Executor-->>Listener: Lifecycle / event / transition callbacks
    Executor->>Action: reserve(requestContext)
    Action->>Service: reserveOnce(draft)
    Service-->>Action: BookingResult CONFIRMED
    Action-->>Executor: Event booked
    Executor-->>Listener: State change / end callbacks
    Executor-->>Browser: Result page
~~~

**The diagram illustrates logical flow only**, not a guarantee of exact before/after callback ordering. To verify exactly when listeners fire around actions/transitions and when exceptions occur, write integration tests against the actual Web Flow version.

## 7. Writing an Observing Listener Without Altering Business Logic

An implementation using `FlowExecutionListenerAdapter` overrides only the needed callbacks. Example tracking events, states, and exceptions:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.webflow.definition.State;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.FlowExecutionException;
import org.springframework.webflow.execution.FlowExecutionListenerAdapter;
import org.springframework.webflow.execution.RequestContext;

public final class FlowDiagnosticsListener
        extends FlowExecutionListenerAdapter {

    private static final Logger log =
            LoggerFactory.getLogger(FlowDiagnosticsListener.class);

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        log.debug("flow={} event={}",
                context.getActiveFlow().getId(),
                event.getId());
    }

    @Override
    public void stateEntered(
            RequestContext context, State previousState, State state) {
        log.debug("flow={} state={}",
                context.getActiveFlow().getId(),
                state.getId());
    }

    @Override
    public void exceptionThrown(
            RequestContext context, FlowExecutionException exception) {
        log.warn("flow={} exceptionType={}",
                context.getActiveFlow().getId(),
                exception.getClass().getSimpleName());
    }
}
~~~

The example does not print contact details, form contents, payment parameters, or full execution keys. In a real system, apply log and trace security rules according to policy.

### 7.1. Why Not Store Per-User Info in a Listener Field?

A listener registered as a Spring bean can be shared across many executions, requests, and threads. Never assume a fresh instance is created per user.

Wrong:

~~~java
// ANTI-PATTERN, not thread-safe and mixes data across executions:
private String currentBookingId;

public void eventSignaled(RequestContext context, Event event) {
    currentBookingId = "...";
}
~~~

Instead:

- Use `RequestContext` to access the current context when needed.
- Store execution-owned business data in the appropriate scope, not in a singleton listener field.
- Use thread-safe metric instruments such as counters/timers, recording only low-cardinality labels.
- Use a trace/correlation context with an explicit lifecycle and cleanup so requests do not bleed into each other.

### 7.2. Callbacks Can Propagate Errors Back into the Flow

A listener performing synchronous I/O to an observability backend can slow down the flow; if it throws an exception, the execution may be affected depending on the callback position and framework handling.

For **non-critical** metrics and logs, prefer fault-tolerant observability mechanisms that do not prevent users from booking simply because the metrics backend is down. If the goal is genuinely mandatory auditing, see the transaction boundaries section to design durable persistence in the right place.

## 8. Registering a Listener Differs from Declaring an Action in XML

Actions belong to the **flow definition**; listeners are attached to the **flow execution runtime**. In Web Flow 2.x-style Spring XML configuration, listener registration can look like:

~~~xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <bean id="flowDiagnosticsListener"
          class="com.example.webflow.FlowDiagnosticsListener"/>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry">
        <webflow:flow-execution-listeners>
            <webflow:listener ref="flowDiagnosticsListener"/>
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>
</beans>
~~~

This is an **illustrative configuration sample** and omits `flowRegistry` definition and Spring MVC integration. Some versions allow scoping listeners by flow ID/criteria or programmatic configuration via listener loader components. **Always use the exact schema and API of the Web Flow version your project runs**.

If you want to observe all flows, the listener can be registered at the executor level with the appropriate scope. If you want only one flow, use the supported flow-selection mechanism instead of writing chains of `if` statements checking state/ID inside every callback.

### 8.1. `@Component` Alone Does Not Make a Bean a Listener

Registering a class as a Spring bean only creates an object eligible for dependency injection. For Web Flow to send lifecycle callbacks to it, the bean must be **wired into the executor/listener loader via configuration**. This is a different kind of wiring than flow XML invoking `bookingAction.reserve(...)`.

## 9. Which Callback Corresponds to Which Action?

An effective way to learn is to place similarly named milestones side by side:

| Action Position | Nearest Callback | Key Difference to Remember |
| --- | --- | --- |
| `<on-start>` | `sessionStarting` / `sessionStarted` | Action initializes data; callback observes session lifecycle |
| `<on-entry>` | `stateEntering` / `stateEntered` | State's own action; callback observes entering the state |
| `<on-render>` | `viewRendering` / `viewRendered` | Action prepares the view; callback can track the render process |
| Action on `<transition>` | `transitionExecuting` / `transitionExecuted` | Action belongs to the transition path; callback observes the path |
| `<action-state>` | Related event/transition/state callbacks | Action returns an outcome; listener does not return an event |
| `<on-end>` | `sessionEnding` / `sessionEnded` | Flow cleanup action; callback notifies termination |

This is a **purpose mapping**, not an exact per-method invocation schedule. With view rendering/redirects, callbacks may fire across different requests depending on configuration. A single flow can traverse multiple action-states/decision-states within one request.

### 9.1. Does Before/After Order Matter?

Yes, especially when timing or logging:

- `stateEntering` differs from `stateEntered`: one is around the start of entering the state, the other after the state is entered per the callback contract.
- `transitionExecuting` differs from `transitionExecuted`: they observe two points around executing the transition.
- `sessionEnding` differs from `sessionEnded`: especially important if reading data that still exists versus recording completion status.

Never design a business invariant relying on callback order without verifying the API contract. If you need to create a booking **before** the end-state, declare the corresponding action prior to transitioning to `completed`; do not rely on `sessionEnded`.

## 10. Action Events and the `eventSignaled` Callback Are Not the Same

When a user submits:

~~~http
POST /booking?execution=e1s3 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId=confirm
~~~

The flow at `review` has transition `on="confirm" to="reserve"`. When `BookingAction.reserve(...)` returns `Event("booked")`, the action-state can take the transition to `completed`.

A listener's `eventSignaled` can observe events associated with the execution per the framework contract. However:

1. The callback does not generate a **new navigation event** simply because it saw `confirm`.
2. The callback is not responsible for calling `bookingService.reserveOnce(...)`.
3. The callback should not assume every event named `booked` means a transaction committed if the service has a bug; business confirmation belongs in the service.
4. If you want to record a `booking_completed` metric, avoid double-counting from replays/snapshots/retries and choose a milestone that reflects true completion.

In general:

~~~text
Event + current state -> selects transition
Action -> can produce a business event for a transition
Listener callback -> observes those milestones, does not invent business branches
~~~

## 11. Do Not Put Critical Side Effects in a Listener

A listener seeing `stateEntered(completed)` or `sessionEnded` looks convenient for sending emails, updating databases, issuing invoices, or charging cards. However, that design easily breaks under retries, exceptions, failover, or executions restored from snapshots.

| Task | Should It Live in a Listener? | Better Solution |
| --- | --- | --- |
| Record state-entry metric | Yes, if thread-safe and fault-tolerant | Listener + metrics |
| Log selected technical events | Yes | Listener + structured logs |
| Analyze flow duration | Yes, with tested timers and boundaries | Listener + tracing |
| Create a new booking | Should not | Action-state calling a transactional service |
| Charge payment | Should not | Payment service with proper idempotency and transactions |
| Send mandatory confirmation email | Should not rely solely on a callback | Domain event/outbox or worker consuming committed events |
| Check authorization before every write | Should not rely solely on a listener | Spring Security + domain service |
| Cancel a committed booking | Should not treat a `cancelled` callback as a rollback | Dedicated cancellation workflow with authorization and transaction |

### 11.1. Dangerous Example: Sending Email in `sessionEnded`

~~~java
// ANTI-PATTERN: callbacks do not carry an exactly-once contract.
// @Override
// public void sessionEnded(RequestContext ctx, FlowSession session,
//                          String outcome) {
//     if ("completed".equals(outcome)) {
//         emailService.sendConfirmation(...);
//     }
// }
~~~

If the email succeeds and the response is lost, or the callback runs again in a recovery context, the user can receive duplicate emails. If the email is a business requirement tied to a committed booking, persist the **intent to send** inside the appropriate transaction (e.g., an outbox) and process it idempotently. A listener can record metrics on flow completion without guaranteeing exactly-once notifications.

### 11.2. Do Not Hold Transactions Across a `view-state`

A flow can wait several minutes for the user between pages. Do not hold a database transaction or connection open across that wait. Actions call services that execute short transactions at write time; listeners only observe the execution and do not hold infrastructure resources long-term.

## 12. Exceptions in Actions vs. Listener `exceptionThrown`

Distinguish these cases:

| Case | What Does the Action/Flow Do? | What Role Does the Listener Play? |
| --- | --- | --- |
| Malformed email | View-state validation reports a field error | Can collect input-error metrics if designed to do so |
| Slot already full | Service returns a business outcome; action returns `slotUnavailable` | Observes the event/state transition |
| Write timeout with unknown result | Action/service returns a meaningful recovery state or handler handles it | Records technical info without assuming failure |
| Bug throws `NullPointerException` | Appropriate exception handler takes over | `exceptionThrown` can log diagnostic info |

**There is no rule that "every exception automatically becomes an error event."** `FlowExecutionListener` receives error callbacks per its API, but it does not automatically supply an `on="error"` transition, nor does it guarantee that every exception caught inside an action reaches `exceptionThrown`.

### 12.1. A Listener Exception Handler Is Not a Business Exception Handler

Observing example:

~~~java
@Override
public void exceptionThrown(
        RequestContext context, FlowExecutionException exception) {
    log.warn("Flow execution failure: type={}",
            exception.getClass().getSimpleName());
}
~~~

This logs the failure. It **does not choose a recovery state**. If you want to let the user retry when a lookup service fails, the action/service must classify the error properly and return an intentional recovery event. If a write outcome is unknown, query by request ID and protect idempotency.

Unexpected exceptions must be handled safely at the Web Flow/MVC layer according to your version; never write only listener logging and assume recovery UX is complete.

## 13. Listeners and Subflows: Easy to Miscount Events

A booking flow might invoke a `verifyPhone` subflow:

~~~mermaid
flowchart TD
    A["booking: review"] --> B["subflow-state verifyPhone"]
    B --> C["verifyPhone: enterCode"]
    C -->|"verified"| D["verifyPhone: end verified"]
    D --> E["booking: reserve"]
    E --> F["booking: completed"]
~~~

At the **flow execution** level, a single conversation can contain both a parent flow session and a child flow session. Depending on scope, a registered listener can observe start/end milestones of each session.

Consequently:

- Counting `sessionStarted` **does not necessarily** equal the number of users starting a booking.
- Counting `sessionEnded` **does not necessarily** equal the number of successful bookings.
- Ending the subflow with `verified` is the outcome of the verification task, **not** a completed booking.
- A `cancelled` event in the child flow might merely send the parent flow back to another screen; it does not necessarily end the main conversation.

To measure **successful bookings**, rely on durable results from the service or a committed domain event. Listeners are useful for **navigation behavior** and can tag metrics cleanly with flow ID/state ID.

## 14. Concurrency, Snapshots, and Browser Back/Forward

When the user clicks **Browser Back**, the browser may render the page from history/cache **without sending a request to the server**. When no request reaches Web Flow, the listener receives no new callback to observe that view.

When the user submits an old form with a still-valid execution key/snapshot, the framework may restore an earlier state per the repository configuration. Subsequent callbacks reflect **the execution actually being processed**, not "the user is definitely on the latest page."

Consequences for metrics:

1. One user can enter the same state multiple times via Back/Edit.
2. Two tabs can run two separate executions or share the same execution key.
3. HTTP retries can cause a processing-milestone callback to fire an extra time.
4. Old snapshots may no longer be accepted by the repository.

Do not use callback counts to assert **exactly one** successful transaction. Business data requires idempotency keys, unique constraints, and proper transactions at the service/database layer.

## 15. Security and Privacy in Listeners

`RequestContext` can lead to scoped data, form objects, and execution details. Those data are usually far more sensitive than state/event names. A logging listener applied across many flows must restrict what it records.

**Do:**

- Record only allow-listed flow IDs, state IDs, event IDs, and processing durations.
- Mask or omit session IDs, execution keys, business request IDs, tokens, emails, and form contents.
- Separate expected business errors from technical errors; avoid logging a validation error as a critical infrastructure failure.
- Keep metric labels to low-cardinality values.
- Apply appropriate retention and access controls to logs and traces.

**Do not:**

- Use a listener as the sole authorization check for write operations.
- Trust that because the client sent the `confirm` event, they are permitted to make the booking.
- Dump all of `flowScope` or `requestParameters` for "faster debugging."
- Assume that because `sessionStarted` fired, the user still holds the same permissions on a subsequent request.

Even if the application uses `SecurityFlowExecutionListener` or another security extension, still enforce authorization in the domain service at write time, especially since a user might revisit an old snapshot or have permissions change between steps.

## 16. Choosing the Right Extension Tool

Not every Web Flow customization needs a listener. Decision table:

| What Do You Want to Do? | Prefer |
| --- | --- |
| Run business logic when the user clicks a button | Action in transition / `action-state` |
| Validate form data and report field errors | Binding/validation in `view-state` |
| Prepare data whenever entering a view | `on-entry` / `on-render` action |
| Measure the lifecycle of multiple flows | `FlowExecutionListener` |
| Create traces/spans or metrics | Listener and observability tooling |
| Share a multi-screen verification step | Subflow with explicit input/output |
| Decide permission to create/modify a resource | Domain service + Spring Security |
| Handle exceptions with no expected outcome | Flow/web-layer exception handling |
| Publish business events after commit | Service / domain event / outbox |

### 16.1. When Should You Create a Custom Listener?

Create a custom listener only when there is a **cross-cutting concern across multiple flows** and lifecycle callbacks are genuinely the right hook. If the code applies only to the `review` state of one flow, an action in the flow definition is usually clearer and easier to review.

Before creating a listener, ask yourself:

1. If the listener is removed, does the business logic still behave correctly?
2. Does the listener need to decide transitions or call a write service?
3. Would it break anything if a callback runs multiple times or is skipped after an error?
4. Can it be tested with a stub/spy listener and an executor integration test?

If question 1 is **no**, or question 2 is **yes**, that logic is likely in the wrong layer.

## 17. Testing Actions and Listeners Separately

A good test suite has three layers: **action unit tests**, **flow tests**, and **listener integration tests**.

### 17.1. Action Unit Test

~~~text
Given BookingService.reserveOnce(draft)
      returns SLOT_UNAVAILABLE
When BookingAction.reserve(context) executes
Then Event.id == "slotUnavailable"
And no completed booking is assumed
~~~

This test proves the action maps the service result into the right event. It does not need a listener.

### 17.2. Flow Test

~~~text
start booking -> chooseSlot
send next with valid slotId -> review
send confirm, mocked result SLOT_UNAVAILABLE -> chooseSlot
send next then confirm, mocked result CONFIRMED -> completed
~~~

This test proves **the flow definition has transitions** matching the action's outcomes. It should also verify form binding/validation and invalid events.

### 17.3. Listener Unit Test

~~~text
Given FlowDiagnosticsListener
When eventSignaled(context, event("confirm"))
Then diagnostic event is recorded with flowId and eventId
And no BookingService.reserveOnce call occurs
And no flow state is manually changed
~~~

This is **pseudocode**, not runnable Java test API code. For a metrics listener, also test low-cardinality labels, no PII logging, thread safety, and behavior when the metrics backend fails.

### 17.4. Integration Test Attaching the Listener to FlowExecutor

| Scenario | What to Verify |
| --- | --- |
| Start a new flow | The registered listener actually receives the appropriate start/session callbacks |
| Transition `chooseSlot → review` | Event/state/transition callbacks appear per the API |
| Call action returning `slotUnavailable` | Transition works properly; listener does not alter the outcome |
| Pause at view-state then POST again | Pause/resume callbacks reflect the actual lifecycle |
| Action throws unexpected exception | Error is handled at the proper layer; listener does not pretend success |
| Subflow `verifyPhone` | Child session count is not confused with completed bookings |
| Submit twice or from an old snapshot | Metrics may increment multiple times; database still has no duplicate booking |
| Metrics backend failure | Flow still serves the user per fault-tolerance policy |

### 17.5. Record Callback Order Instead of Guessing

In an integration test, you can use a test listener that records callback names into a thread-safe collection, then verify:

- Which callbacks actually occur on start, resume, render, and end.
- That the `reserve` action runs between the corresponding milestones.
- When an exception is caught by an action and turned into an event, whether the error callback fires or not.
- When a subflow starts/ends, how many times session callbacks are emitted.

Avoid asserting an order not guaranteed by the API; when exact guarantees are needed, rely on your version's contract and integration tests.

## 18. Diagnosing Why a Callback Is Not Called

If you see the action running but the listener receives no callbacks, check:

1. Was the listener bean actually created and wired into the running `FlowExecutor`?
2. Are there multiple `FlowExecutor` instances and did the request hit a different executor?
3. Does the listener's flow filter exclude the current flow?
4. Do the overridden callbacks match the exact signatures of your Web Flow version?
5. Did the request actually reach the server, or did Browser Back just display a cached page?
6. Did the flow actually reach that state/milestone, or did validation block the transition?
7. Was the exception caught by an action and converted into an event before the error callback fired?
8. In multi-node deployments, are logs/metrics being read from the right node with valid correlation?

If the listener receives callbacks yet the flow still fails to transition, inspect **the event returned by the action, transitions in XML, validation, and exceptions**. Adding listener logging will not fix a broken flow definition.

## 19. Hands-On Exercise: Extracting Business Logic Out of a Listener

A project is implementing a `checkout` flow. A developer wrote a listener doing three things:

- On `stateEntered(review)`, call the service to create the order.
- On `sessionEnded`, send a confirmation email.
- On `exceptionThrown`, increment an error counter.

As a result, merely visiting the review page can create an order, and emails are sometimes sent twice.

**Redesign requirements:**

1. Sketch the flow `cart → review → submitOrder → completed`, with an `outOfStock` branch back to the cart and a `statusUnknown` branch for reconciliation.
2. Move order creation to an **action-state** triggered by the `confirm` event.
3. Design `OrderService.submitOnce(requestId, draft)` with an idempotency key and unique constraint.
4. Use a domain event/outbox to send the email after the transaction commits, instead of relying on `sessionEnded` as the sole trigger.
5. Keep the listener observing only states, events, durations, and exceptions with safe labels.
6. Write the XML action/transition and a minimal Java listener snippet.
7. Write an action unit test, a flow test for the `outOfStock` branch, and an integration test submitting duplicate `confirm` requests; verify both actual order count and email count.
8. Describe what happens when a user closes the tab before the flow ends or resubmits a form from an old snapshot.

**Evaluation criteria:** Only the business action/service is allowed to persist orders; the listener can be disabled and bookings/orders still behave correctly; every outcome has a valid transition and tested recovery capability.

## 20. Summary and Review Questions

In Spring Web Flow, **actions live in the flow definition** and execute as part of the journey, typically producing results or events for the engine to choose transitions. **`FlowExecutionListener`** is an extension point observing execution/session lifecycles, events, transitions, states, rendering, and exceptions. Both mechanisms can run around the same moment in time, but they are not interchangeable.

Prefer actions for **data, decisions, and business side effects**. Prefer listeners for **cross-cutting observation** such as tracing and metrics. Never turn callbacks into hidden transactions or secret retry loops. Critical writes still require services with authorization checks, idempotency, and transactions; recoverable exceptions must be classified and handled along explicit paths.

**Self-check questions:**

1. Why might `<on-entry>` and the `stateEntered` callback happen close together, yet not be arbitrarily interchangeable?
2. Can the `eventSignaled` callback return a `booked` event to make `FlowExecutor` transition to `completed`?
3. When is using a listener for metrics preferable to adding actions to every `view-state`?
4. Why should you not create an order in `stateEntered(review)`?
5. Does `sessionEnded` guarantee a confirmation email is sent exactly once? What design is more reliable?
6. When subflows exist, why does counting `sessionStarted` not necessarily equal the number of bookings?
7. If a browser displays an old page from bfcache, is the listener guaranteed to receive a new callback?
8. What kinds of tests are needed to verify actions, transitions, listener registration, and idempotency separately?
