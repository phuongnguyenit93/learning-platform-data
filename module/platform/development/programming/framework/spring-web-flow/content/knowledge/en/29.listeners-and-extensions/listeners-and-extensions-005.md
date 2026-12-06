# Recording Completion, Cancellation, and Error Outcomes in Spring Web Flow

## Learning Objectives

A flow in Spring Web Flow can end in several ways: the user completes registration, proactively cancels, business rules reject the request, or a technical error occurs during processing. Applications often need to record these outcomes for reporting, auditing, redirecting to a results page, or troubleshooting incidents.

The **Listeners and Extensions** chapter introduces how to observe flow lifecycles with `FlowExecutionListener`, how to read `end-state` outcomes, and how to distinguish a normal business outcome from an exception. After this lesson, you will be able to:

- Express `completed`, `cancelled`, and `rejected` as clearly named outcomes.
- Choose the right callbacks in `FlowExecutionListener` to record events, states, session termination, and exceptions.
- Distinguish `sessionEnding`, `sessionEnded`, and `exceptionThrown`.
- Register a listener on `FlowExecutor` and scope it by flow ID.
- Use `FlowHandler` to handle outcomes or exceptions at the Spring MVC layer.
- Design safe auditing when flows use subflows, requests are resumed, or users submit events multiple times.
- Test completion, cancellation, business rejection, technical exception, and child-flow termination paths.

## 1. Why Record the Flow Lifecycle?

Consider a reservation workflow:

```text
Choose slot → Enter details → Review → Confirm
                                      ├── Completed
                                      ├── Cancelled
                                      └── Rejected / conflict
```

Looking only at the final page is not enough to know what happened. The system may need to answer:

- Did the user complete the flow or cancel on their own?
- Was the request rejected due to lack of availability or a policy violation?
- Which state did an error occur in, and was it handled by a handler?
- Did an identity-verification subflow ending terminate the reservation flow?
- Has the flow ended, and what outcome was returned to Spring MVC?

Spring Web Flow provides two related extension points with distinct responsibilities:

1. **`FlowExecutionListener`** observes milestones in the flow execution/session lifecycle: receiving events, changing states, rendering views, pausing/resuming, ending, and exceptions.
2. **`FlowHandler`** handles outcomes or exceptions when a flow is invoked via Spring MVC—for example, redirecting the user to a receipt page after the flow ends.

```mermaid
flowchart TD
    A["HTTP request / FlowExecutor"] --> B["Flow execution"]
    B --> C["State + transition + action"]
    C --> D{"Outcome"}
    D -->|"completed"| E["end-state: completed"]
    D -->|"cancel"| F["end-state: cancelled"]
    D -->|"business rejected"| G["end-state: rejected"]
    D -->|"exception"| H["Exception handler / MVC"]
    E --> I["FlowExecutionListener: sessionEnding/sessionEnded"]
    F --> I
    G --> I
    H --> J["FlowExecutionListener: exceptionThrown"]
    I --> K["FlowHandler: outcome → redirect"]
    J --> L["FlowHandler / ExceptionResolver if unhandled"]
```

A listener helps **observe and record**. It does not turn an exception into a success outcome on its own, nor does it replace the transaction logic of a business service.

## 2. Flow Outcomes Are Represented by `end-state`

A flow typically defines distinct `end-state` elements to represent outcomes:

```xml
<end-state id="bookingConfirmed" />
<end-state id="cancelled" />
<end-state id="rejected" />
```

The `id` of the `end-state` becomes the outcome of the ending flow session. For example:

| End-state ID | Business Meaning | Next Handling |
| --- | --- | --- |
| `bookingConfirmed` | Booking was persisted successfully | Display receipt |
| `cancelled` | User actively cancelled | Return to list or previous page |
| `rejected` | Request rejected under business rules | Display rejection reason |
| `slotUnavailable` | No capacity left at confirmation time | Let the user choose another slot |

An abbreviated flow example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="saveBooking" bind="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="saveBooking">
        <evaluate expression="bookingService.confirm(bookingDraft)" />
        <transition on="saved" to="bookingConfirmed" />
        <transition on="unavailable" to="slotUnavailable" />
        <transition on="rejected" to="rejected" />
    </action-state>

    <view-state id="slotUnavailable" view="booking/unavailable">
        <transition on="chooseAnother" to="reviewBooking" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="bookingDraft.bookingId" />
    </end-state>
    <end-state id="cancelled" />
    <end-state id="rejected" />
</flow>
```

This illustrates the routing; `bookingService`, `bookingDraft`, views, and how `bookingId` is generated are application components you must implement. The service should return `saved` only after the write operation commits successfully per its contract. If the database fails, never return `saved` and allow the flow to finish as if it succeeded.

### Outcome Differs from Input Event

The user submits the `confirm` event, yet the flow can finish with outcome `bookingConfirmed`, `slotUnavailable`, or `rejected`. An event is **control input to the flow**; an outcome is **the result returned by the flow upon termination**.

Do not name outcomes after button labels:

```text
Event:   confirm
Outcome: bookingConfirmed
```

Outcome names should describe the business state achieved, not merely the UI action the user just clicked.

## 3. Distinguishing Business Outcomes from Exceptions

Not every failure situation is a technical exception.

| Situation | Appropriate Representation | Example |
| --- | --- | --- |
| User cancels before saving | Normal outcome | `cancelled` |
| Out of capacity upon confirmation | Business outcome | `slotUnavailable` |
| Email already registered | Business outcome | `duplicate` or `rejected` |
| Data modified concurrently by someone else | Business outcome if detected by service | `conflict` |
| Database timeout or unexpected failure | Exception | `DataAccessException`, infrastructure failure |
| Invalid flow definition or state | Flow exception | `FlowExecutionException` |

An action can catch **expected business exceptions** and return a meaningful event:

```java
@Component("bookingAction")
public class BookingAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public String confirm(BookingDraft draft) {
        try {
            bookingService.confirm(draft);
            return "saved";
        } catch (SlotUnavailableException ex) {
            return "unavailable";
        } catch (BookingRejectedException ex) {
            return "rejected";
        }
    }
}
```

`BookingService`, `BookingDraft`, `SlotUnavailableException`, and `BookingRejectedException` are application-defined types. The service must manage transactions and rollbacks properly. The action only translates known business cases into outcome events; infrastructure or unexpected errors must continue through the exception policy.

Corresponding flow XML:

```xml
<action-state id="saveBooking">
    <evaluate expression="bookingAction.confirm(bookingDraft)" />
    <transition on="saved" to="bookingConfirmed" />
    <transition on="unavailable" to="slotUnavailable" />
    <transition on="rejected" to="rejected" />
</action-state>
```

**Do not catch every `Exception` and return `saved` or `success`.** Doing so causes listeners and navigation layers to record a false result while hiding bugs that need investigation.

## 4. Which Milestones Does `FlowExecutionListener` Observe?

`org.springframework.webflow.execution.FlowExecutionListener` is the interface for components reacting at defined points in the flow execution lifecycle. Listeners are attached to an execution when it is created or restored from the repository; you do not normally attach new listeners dynamically while an execution is already running.

In Spring Web Flow 3.x, the interface methods have default implementations. A listener only needs to override the callbacks the application cares about.

### Commonly Used Callbacks

| Callback | Timing | Suitable Purpose |
| --- | --- | --- |
| `requestSubmitted(context)` | Client request arrives to operate on the flow, before processing | Request counting, correlation |
| `requestProcessed(context)` | Request processing finishes | Duration measurement, ending trace |
| `sessionCreating(context, definition)` | About to create a new flow session | Check preconditions or reject startup |
| `sessionStarting(context, session, input)` | Session created but not yet started | Supplement input/attributes before the flow runs |
| `sessionStarted(context, session)` | Flow session has started | Record launch |
| `eventSignaled(context, event)` | Event signaled in the current state, before transition | Track `confirm`, `cancel`, `back` |
| `transitionExecuting(context, transition)` | Transition matched, before executing | Track selected transition |
| `stateEntering(context, state)` | Target state selected, before entering | Check/veto state entry |
| `stateEntered(context, previousState, state)` | After transitioning into the new state | Record navigation history |
| `viewRendering(context, view, viewState)` | View about to render, before render actions | Measure or monitor rendering |
| `viewRendered(context, view, viewState)` | View rendering finished | Track render completion |
| `paused(context)` | Execution paused, typically awaiting the user | Record waiting state |
| `resuming(context)` | Execution restored successfully before processing a new event | Track flow continuation |
| `sessionEnding(context, session, outcome, output)` | Session requested to end, before termination | Record impending outcome |
| `sessionEnded(context, session, outcome, output)` | Session has ended | Record final session result |
| `exceptionThrown(context, exception)` | Exception occurred in execution, before flow exception handlers | Logging/correlation and diagnostics |

### Do Not Confuse `FlowSession` with HTTP Session

`FlowSession` is the session of **one running flow definition** inside an execution. One flow execution can have a root flow session plus child sessions when calling subflows. It is not the Servlet `HttpSession`.

`sessionEnding` and `sessionEnded` are invoked per flow session lifecycle. If the ending session is the **root session**, the entire flow execution ends as well. If it is a subflow session, the parent flow can continue after receiving the subflow's outcome.

Therefore, listeners must consider `session.isRoot()` or parent/child relationships before recording an event as "the entire workflow has ended."

## 5. Distinguishing `sessionEnding`, `sessionEnded`, and `exceptionThrown`

These three callbacks are especially important when recording completion, cancellation, and errors.

### 5.1. `sessionEnding`: Knowing the Outcome Before the Session Ends

Signature:

```java
void sessionEnding(
        RequestContext context,
        FlowSession session,
        String outcome,
        MutableAttributeMap<?> output);
```

This callback is called when an active session is ending, **before termination actually completes**.

Parameters:

- `context`: the request context processing the flow.
- `session`: the flow session about to end.
- `outcome`: ID of the end-state, typically the ID of the `end-state` reached.
- `output`: session output data; this is a mutable map, so a listener can affect the returned output.

Example:

```java
@Override
public void sessionEnding(RequestContext context,
                          FlowSession session,
                          String outcome,
                          MutableAttributeMap<?> output) {
    if (!session.isRoot()) {
        return; // Subflow ended; parent flow may still continue.
    }

    if ("bookingConfirmed".equals(outcome)) {
        audit.recordCompletion(session.getDefinition().getId());
    } else if ("cancelled".equals(outcome)) {
        audit.recordCancellation(session.getDefinition().getId());
    }
}
```

`audit` is an application-provided collaborator. The example only illustrates distinguishing outcomes; in a real implementation, fetch correlation IDs, actors, and business data from reliable sources. Do not store the entire `output` or sensitive form data in audit logs.

### 5.2. `sessionEnded`: Confirming the Session Has Ended

Signature:

```java
void sessionEnded(
        RequestContext context,
        FlowSession session,
        String outcome,
        AttributeMap<?> output);
```

This callback runs **after the session has ended**. Here `output` is an `AttributeMap<?>`, no longer a mutable map for altering results.

Practical difference:

| Callback | Timing | Can Modify Output? | When to Use |
| --- | --- | --- | --- |
| `sessionEnding` | Before ending | Yes, per API | When observing or supplementing output before returning |
| `sessionEnded` | After ending | No | Recording that the session has truly ended |

If you only need to record an audit event, `sessionEnded` clearly marks post-termination. If you need to adjust output, the API permits it in `sessionEnding`, though only do so with a specific reason and a clear understanding of the impact on parent flows/handlers.

### 5.3. `exceptionThrown`: Exception Raised Before Handlers Run

Signature:

```java
void exceptionThrown(RequestContext context,
                     FlowExecutionException exception);
```

This callback is invoked when an exception occurs during flow execution, **before the exception is dispatched to registered handlers**.

This means:

- The exception may still be handled by a handler after the callback.
- The flow may recover and continue, depending on the handler.
- A single `exceptionThrown` callback does not automatically mean the flow ended with a `failed` outcome.
- If the exception is not handled inside the flow, it may propagate up to the Spring MVC integration layer.

Listeners should record exceptions in a controlled manner and never swallow exceptions to let the flow continue as if nothing went wrong. If the exception represents an expected business error, convert it to an event/outcome in the action/service; if it is a technical error, let the exception handling mechanism deal with it.

## 6. Writing a Listener That Records Completion, Cancellation, and Errors

The example below implements `FlowExecutionListener` directly:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.webflow.definition.FlowDefinition;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.FlowExecutionException;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;

@Component
public class LifecycleAuditListener implements FlowExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(LifecycleAuditListener.class);

    @Override
    public void sessionStarted(RequestContext context, FlowSession session) {
        log.info("flow_session_started flow={} root={}",
                session.getDefinition().getId(),
                session.isRoot());
    }

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        FlowDefinition flow = context.getActiveFlow();
        log.info("flow_event flow={} event={}",
                flow.getId(),
                event.getId());
    }

    @Override
    public void stateEntered(RequestContext context,
                             StateDefinition previousState,
                             StateDefinition state) {
        log.info("flow_state_changed flow={} from={} to={}",
                context.getActiveFlow().getId(),
                previousState == null ? null : previousState.getId(),
                state.getId());
    }

    @Override
    public void sessionEnded(RequestContext context,
                             FlowSession session,
                             String outcome,
                             org.springframework.webflow.core.collection.AttributeMap<?> output) {
        if (!session.isRoot()) {
            log.info("subflow_session_ended flow={} outcome={}",
                    session.getDefinition().getId(),
                    outcome);
            return;
        }

        log.info("root_flow_ended flow={} outcome={}",
                session.getDefinition().getId(),
                outcome);
    }

    @Override
    public void exceptionThrown(RequestContext context,
                                FlowExecutionException exception) {
        log.error("flow_exception flow={} state={} type={}",
                context.getActiveFlow().getId(),
                exception.getStateId(),
                exception.getClass().getSimpleName());
    }
}
```

`FlowDefinition`, `StateDefinition`, `Event`, `FlowExecutionException`, `FlowSession`, and `RequestContext` belong to the Spring Web Flow API. The example uses SLF4J and Spring component scanning; the application must have the corresponding dependencies and configuration.

The listener above demonstrates observation callbacks. In a real application:

- Use a dedicated correlation ID to link multiple requests belonging to the same execution.
- Obtain the actor from the server-side authentication context when auditing who performed the action.
- Never log full flow execution keys, tokens, passwords, payment data, or the entire output map.
- Never call non-idempotent business write services from `eventSignaled` or `stateEntered`, as callbacks can run across multiple requests.
- Consider durable audit storage via an outbox/event mechanism if audit requirements forbid data loss during application failures.

### Why Doesn't the Listener Record "Order Created" Solely From `bookingConfirmed`?

The `bookingConfirmed` outcome is a flow result. To prove a booking truly exists, the data must be written by the service and business transaction. A listener can record **the event that the flow ended with outcome bookingConfirmed**, but if auditing must strictly match database commits, create the audit/outbox record inside the same transaction as the business write, and use the listener for navigation observation.

## 7. Registering the Listener in `FlowExecutor`

The listener must be configured so `FlowExecutor` uses it. With the XML namespace:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="lifecycleAuditListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="lifecycleAuditListener"
      class="com.example.flow.LifecycleAuditListener" />
```

This snippet goes in the Spring application context declaring the Web Flow namespace and `flowRegistry` bean. If the listener uses `@Component`, configure component scanning on the right package; do not simultaneously declare a manual `<bean>` with a conflicting bean ID.

### Applying the Listener Only to Specific Flows

You can restrict scope using `criteria`:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="lifecycleAuditListener"
                          criteria="registration,booking" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

This example attaches the listener only to flows with IDs `registration` and `booking`. Restricting scope reduces unnecessary logging and avoids applying specialized audit logic to unrelated flows.

### Java Configuration

In an application using Java configuration, you can add the listener to the builder:

```java
@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .addFlowExecutionListener(lifecycleAuditListener(),
                    "registration,booking")
            .build();
}
```

The snippet assumes the configuration class extends the appropriate Web Flow configuration class and already defines `flowRegistry()` and the `lifecycleAuditListener()` bean. The builder API accepts criteria to restrict which flows are observed.

## 8. `FlowHandler`: Handling Outcomes When a Flow Ends in Spring MVC

`FlowExecutionListener` runs inside the execution lifecycle. When a flow is invoked via Spring MVC, **`FlowHandler`** is the extension point for:

- Determining which flow ID to invoke.
- Creating input for a new execution.
- Handling the outcome when the flow ends.
- Handling exceptions thrown out of the flow.

A handler can redirect the user to different pages based on the outcome:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            Object bookingId = outcome.getOutput().get("bookingId");
            return "/booking/receipt?bookingId=" + bookingId;
        }

        if ("cancelled".equals(outcome.getId())) {
            return "/booking";
        }

        if ("rejected".equals(outcome.getId())) {
            return "/booking/rejected";
        }

        return "/booking/result";
    }

    @Override
    public String handleException(
            FlowException exception,
            HttpServletRequest request,
            HttpServletResponse response) {
        return "/error/flow";
    }
}
```

`jakarta.servlet` is used in the example for modern Servlet environments; if the application runs on an older stack with `javax.servlet`, use the namespace matching your Spring/Servlet version. `bookingId` must be an output declared by the flow and generated by the service after a successful write.

Register the handler as a bean whose **name matches the flow ID**:

```xml
<bean name="booking"
      class="com.example.flow.BookingFlowHandler" />
```

This example assumes the flow ID is `booking`. When the flow finishes, the handler picks the redirect URL matching the outcome.

### Default Behavior vs. Custom Behavior

If you do not override `handleExecutionOutcome`, `AbstractFlowHandler`'s default behavior redirects to the URL of the ended flow to start a new execution. If you do not override `handleException`, unhandled exceptions propagate according to Spring MVC's default handling; errors accessing an expired/ended execution can recover by restarting the flow under default configuration.

When the application needs to distinguish `bookingConfirmed`, `cancelled`, and `rejected`, override `handleExecutionOutcome`. When you need to map unhandled exceptions to an appropriate error page, override `handleException` or use a Spring MVC `HandlerExceptionResolver` per your application's architecture.

## 9. Error Handling: Listeners Observe, Handlers Decide

There are multiple error-handling layers, each with its own role:

| Component | Role | Example |
| --- | --- | --- |
| Action/service | Distinguish expected business outcomes from technical errors | `slotUnavailable` is an outcome; database timeout is an exception |
| `exceptionThrown` listener | Observe exceptions before handlers run | Log flow ID, state ID, and exception type |
| `FlowExecutionExceptionHandler` | Handle exceptions inside a flow/state per configuration | Route an expected error to a recovery state |
| `FlowHandler.handleException` | Handle exceptions escaping to Spring MVC | Redirect to an error page |
| Spring MVC `HandlerExceptionResolver` | Handle exceptions received by `DispatcherServlet` | Render a general error page or API response |

### 9.1. Expected Business Failures Should Become Outcomes

Example:

```text
Service checks capacity
  ├── available      → "reserved"
  ├── full           → "unavailable"
  └── unauthorized   → "forbidden"
```

The flow can map these events to `confirmed`, `slotUnavailable`, or `accessDenied`. Users understand them and have a clear path forward.

### 9.2. Technical Exceptions Must Be Handled Properly

An error such as a lost database connection should not be turned into `unavailable` if that misleads the user into thinking the slot is full. Let the exception pass through the proper exception-handling mechanism, record it with a listener, and return an accurate system message.

### 9.3. Listeners Must Not Swallow Exceptions

Incorrect example:

```java
@Override
public void exceptionThrown(RequestContext context,
                            FlowExecutionException exception) {
    log.error("Flow failed", exception);
    // Not rethrowing, and no explicit handling mechanism.
}
```

The callback's job is observation. Not rethrowing here does not "handle" the exception for the flow. Let Web Flow's exception handler or the MVC layer handle it by design. If a listener needs to block entering a state, use a veto-capable callback such as `stateEntering` with `EnterStateVetoException`, rather than misusing `exceptionThrown`.

## 10. Parent Flows, Subflows, and the Meaning of Termination Callbacks

A flow execution can contain multiple flow sessions when calling subflows:

```xml
<subflow-state id="verifyIdentity" subflow="identityVerification">
    <transition on="verified" to="reviewBooking" />
    <transition on="verificationCancelled" to="cancelled" />
</subflow-state>
```

The `identityVerification` flow can end with outcome `verified` or `verificationCancelled`. When the child session ends:

- `sessionEnding` and `sessionEnded` are invoked for the **child flow session**.
- The parent flow receives the outcome from the subflow and can continue or end.
- If the parent flow reaches an `end-state`, termination callbacks run for the **root session** and the entire execution ends.

Example:

```text
Root flow: booking
  └── Subflow: identityVerification
        ├── verified → returns outcome to booking
        └── verificationCancelled → returns outcome to booking

Booking:
  ├── verified → reviewBooking → bookingConfirmed
  └── verificationCancelled → cancelled
```

If the listener logs "entire booking flow completed" whenever any session ends, a normal subflow can generate false audit entries. Distinguish root sessions from subflows:

```java
if (session.isRoot()) {
    // This is the root session; ending it ends the execution.
} else {
    // This is a subflow session; the parent flow may still be active.
}
```

## 11. Designing Auditing Without Corrupting Business Logic

Listeners are a convenient place to observe navigation milestones, but business auditing requires reliable data and clear storage policies.

### Distinguishing Flow Audit from Business Audit

| Record Type | Appropriate Source | Contents |
| --- | --- | --- |
| **Flow audit** | `FlowExecutionListener` | Flow ID, state, event, outcome, timestamp |
| **Business audit** | Business service / transaction | Booking ID, actor, before/after state, business decision |
| **Technical error log** | Listener + exception infrastructure | Failing state, exception type, correlation ID |
| **HTTP navigation** | `FlowHandler` or controller | Redirect URL based on outcome |

For example, a listener logging `bookingConfirmed` shows the flow ended with that outcome. If you need proof that a booking committed, write the business audit in the same transaction as the booking or through a durable outbox.

### Core Principles

1. **Do not log entire form data.** Record only necessary, permitted fields.
2. **Do not log full flow execution keys.** A key can allow resuming an active execution; mask or omit it.
3. **Do not treat listener callbacks as exactly-once.** Requests can be retried, executions restored, and actions replayed.
4. **Do not perform heavy side effects inside callbacks.** Calling external APIs or sending emails synchronously can prolong requests and introduce a new failure point.
5. **Do not replace transactional services with listeners.** A listener should never be where bookings are created, inventory deducted, or payments captured.
6. **Set a stable correlation ID.** Link flows, HTTP requests, and business operations without relying on sensitive keys.
7. **Design idempotency at the write layer.** A resent `confirm` event must never create two business records.

### Auditing via Outbox When High Reliability Is Required

If business requirements demand audit records stay strictly consistent with primary data, one pattern writes the booking and an outbox event in the same database transaction:

```text
@Transactional confirmBooking(...)
  ├── INSERT booking
  ├── INSERT outbox_event(type=BOOKING_CONFIRMED, bookingId=...)
  └── COMMIT

Outbox publisher
  └── sends event to audit system / message broker
```

The listener can still record `sessionEnded` to track the flow, while the outbox serves as the reliable source for syncing committed business events. This is a complementary architectural pattern, not an automatic feature of `FlowExecutionListener`.

## 12. Testing Completion, Cancellation, and Errors

Testing should cover **flow outcomes**, **listener callbacks**, and **`FlowHandler` navigation behavior**.

| Scenario | Path | What to Verify |
| --- | --- | --- |
| Completion | `review` → `confirm` → `bookingConfirmed` | Listener records completion outcome; output booking ID is correct |
| User cancellation | `edit` or `review` → `cancelled` | Listener records cancellation; booking write service is never called |
| Out of capacity | `confirm` → service returns `unavailable` → `slotUnavailable` | Treated as a business outcome, not a technical exception |
| Rejected | `confirm` → `rejected` | Rejection outcome recorded accurately |
| Exception in action | Action throws exception | `exceptionThrown` runs before handler; success is not recorded |
| Exception handled by handler | Handler recovers or transitions state | Listener saw the exception yet the flow can continue |
| Subflow completes | Child flow returns `verified` | Listener observes child session end without marking root flow ended |
| Root flow ends | Root reaches `end-state` | Root `sessionEnded` is recognized |
| Redirect after outcome | Flow ends at `bookingConfirmed` | `FlowHandler` redirects to receipt |
| Redirect on cancel | Flow ends at `cancelled` | `FlowHandler` redirects to the appropriate page |
| Unhandled exception | Exception propagates to MVC | `handleException` or `HandlerExceptionResolver` handles per configuration |
| Repeated Confirm | Client retries event | Does not create two bookings; listener logs do not trigger duplicate writes |

### 12.1. Unit-Testing the Listener Independently

You can use Mockito to invoke callbacks with fixtures/mocks:

```java
@Test
void recordsRootCancellation() {
    FlowSession session = mock(FlowSession.class);
    FlowDefinition definition = mock(FlowDefinition.class);
    RequestContext context = mock(RequestContext.class);

    when(session.isRoot()).thenReturn(true);
    when(session.getDefinition()).thenReturn(definition);
    when(definition.getId()).thenReturn("booking");

    listener.sessionEnded(context, session, "cancelled", null);

    // Verify audit collaborator recorded flow=booking, outcome=cancelled.
}
```

This is a unit test sketch; `listener` and the audit collaborator are application fixtures. When testing that a listener records audit entries, assert on the collaborator or a log appender instead of merely checking that the method does not throw.

### 12.2. Flow Integration Testing

Using Spring Web Flow's flow testing utilities, verify:

1. Start the flow and assert the initial state.
2. Send the `confirm` event with valid data.
3. Assert the flow ended and `FlowExecutionOutcome.getId()` is `bookingConfirmed`.
4. Assert the output contains `bookingId`.
5. Run another execution with the `cancel` event and verify outcome `cancelled`.
6. Have the service throw an exception and verify the listener receives `exceptionThrown` and the handler runs.
7. Invoke a subflow and confirm that child session termination is not mistaken for root flow termination.

`FlowExecutionOutcome` provides `getId()` and `getOutput()`. `FlowExecutionResult` indicates whether the request caused the flow to be **ended** or **paused**, and the outcome is only meaningful when the flow has ended. That is how you distinguish a terminating request from one that merely pauses waiting for the user.

### 12.3. Testing the Spring MVC Handler

In addition to flow tests, verify the handler:

- Handler bean name matches the flow ID.
- `handleExecutionOutcome` receives the expected outcome and output.
- Redirect URLs do not accept unvalidated data.
- `handleException` handles exceptions according to policy and never turns technical errors into a success confirmation page.

## 13. Common Mistakes

### 13.1. Recording Cancellation in `eventSignaled` and Assuming the Flow Cancelled

`eventSignaled` runs when the event is signaled **before transitions**. A `cancel` event may fail to match a transition or the transition may fail. If you need to record that a flow session actually ended with outcome `cancelled`, observe `sessionEnding`/`sessionEnded`.

### 13.2. Treating `exceptionThrown` as a `failed` Outcome

An exception may be handled by a handler. If the flow recovers and continues, no `failed` end-state was reached. Recording exceptions and recording final outcomes are two different kinds of events.

### 13.3. Treating Subflow Termination as Root Execution Termination

Every flow session has its own lifecycle. Check `session.isRoot()` or parent relationships before recording an event saying "the entire flow has ended."

### 13.4. Registering a Listener Yet Seeing No Callbacks

Check whether the listener is attached to `FlowExecutor`, whether `criteria` matches the flow ID, and whether the flow uses the right executor/registry. Having a bean exist in the Spring context does not mean it is invoked automatically.

### 13.5. Using `FlowExecutionListenerAdapter` From Old Examples

In Spring Web Flow 3.x, `FlowExecutionListener` methods have default implementations. `FlowExecutionListenerAdapter` is marked deprecated in the API; in new code, implement the interface directly and override only the needed callbacks.

### 13.6. Logging Output Maps or Exception Messages Verbatim

Outputs can contain personal data or tokens. Exception messages can expose SQL, file paths, or input values. Log only necessary metadata, mask sensitive data, and keep stack traces in access-controlled logging systems.

### 13.7. Letting Listener Audit Failures Break the Flow

If a listener calls an external audit system and that call throws an exception, it can disrupt the flow request. Decide whether auditing is mandatory to proceed. For critical audits, use transactions/outboxes; for non-essential telemetry, prevent telemetry outages from breaking the user journey.

### 13.8. Thinking `FlowHandler` and Listeners Replace Each Other

Listeners observe lifecycles inside the engine. `FlowHandler` decides the HTTP response/redirect when a flow ends or an exception exits to MVC. An application can need both, without duplicating the same audit logic in both places unless there is a clear reason.

## 14. Practice Exercise

Design an event registration flow with the outcomes:

```text
registered
cancelled
duplicate
registrationClosed
```

Requirements:

1. A form lets users enter details and review them.
2. `confirm` calls a service; the service can return `created`, `duplicate`, or `closed`.
3. Users can cancel before saving.
4. A listener records events, state changes, root session termination, and exceptions.
5. `FlowHandler` redirects `registered` to a receipt page, `cancelled` back to the event list, and other outcomes to an informational page.

**Tasks:**

- Write the appropriate `end-state` definitions.
- Write a class implementing `FlowExecutionListener`, overriding at least `eventSignaled`, `sessionEnded`, and `exceptionThrown`.
- Register the listener in `flow-execution-listeners`.
- Write a `FlowHandler` handling `FlowExecutionOutcome`.
- Test one completion path, one cancellation path, one duplicate path, and one technical exception.
- Explain why a "registered" audit record must not be created solely from the `confirm` event.

## 15. Takeaways

- **The `end-state` ID is the outcome** of an ending flow session; use result-describing names such as `bookingConfirmed`, `cancelled`, and `rejected`.
- **`eventSignaled`** runs before transitions; it records intent/events, not proof that a transition succeeded.
- **`sessionEnding`** runs before the session ends and receives the outcome plus a mutable output map.
- **`sessionEnded`** runs after the session ends; if the session is root, the entire flow execution ends.
- **`exceptionThrown`** runs before exception handlers; the exception can still be handled and the flow may continue.
- **`FlowExecutionListener`** is a lifecycle observer, must be registered on `FlowExecutor`, and can be scoped with `criteria`.
- **`FlowHandler`** handles outcomes/exceptions at the Spring MVC layer and can redirect to the appropriate page.
- Listeners should log controlled metadata without storing sensitive data or executing non-idempotent business side effects.
- Transactions, business auditing, and idempotency must be designed at the service/database layer; listener callbacks do not replace them.

### References

- [Spring Web Flow 3.0.0 API — `FlowExecutionListener`](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/FlowExecutionListener.html): callbacks for requests, events, states, sessions, views, and exceptions.
- [Spring Web Flow 3.0.1 API — `FlowExecutionOutcome`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionOutcome.html): outcome ID and flow output upon completion.
- [Spring Web Flow 3.0.1 API — `FlowSession`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowSession.html): flow session, root/subflow, and current state.
- [Spring Web Flow Reference Guide 3.0.0 — Attaching Flow Execution Listeners](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#attaching-flow-execution-listeners): registering listeners in `FlowExecutor` and criteria.
- [Spring Web Flow Reference Guide 3.0.0 — Implementing Custom Flow Handlers](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#implementing-custom-flow-handlers): handling outcomes and exceptions in Spring MVC.
