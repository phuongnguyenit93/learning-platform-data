# Implementing an Action and Returning an Event

> **Chapter:** Action-state  
> **Module:** SPRING_WEB_FLOW  
> **Objective:** Learn how to write an Action in Spring Web Flow, invoke an Action from an action-state, return an Event to drive transitions, and choose among POJO actions, the Action interface, and MultiAction; categorize business outcomes, pass data via scopes/events, handle exceptions, and test behavior.

## 1. What does an Action do in a flow?

A flow describes a user's journey using states and transitions. However, a flow frequently needs to invoke application business logic: querying data, checking conditions, reserving slots, saving orders, or sending verification requests. An **Action** is the unit of behavior invoked by the flow at a specific point.

Appointment booking journey example:

~~~text
chooseSlot → contact → review → reserve → completed
                              ↘ slotUnavailable → chooseSlot
~~~

When the user confirms at the `review` state, the flow needs to call the booking service. Outcomes might include:

- Booking succeeded.
- The selected time slot is no longer available.
- The request requires additional verification.
- A technical error leaves the outcome undetermined.

The Action receives the active execution context, calls the appropriate service, and translates the result into an **Event**. The flow uses that Event to choose the next transition.

~~~mermaid
flowchart LR
    A["action-state: reserve"] --> B["Action"]
    B --> C["BookingService"]
    C --> D{"Result"}
    D -->|"Booked"| E["Event: booked"]
    D -->|"Unavailable"| F["Event: slotUnavailable"]
    E --> G["Transition → completed"]
    F --> H["Transition → chooseSlot"]
~~~

An Action focuses on executing a single behavior. The flow remains responsible for navigation and deciding the next state.

## 2. Distinguishing Action, Event, and action-state

These three concepts are related but serve different roles:

| Component | Responsibility | Example |
| --- | --- | --- |
| Action | Executes behavior or calls a service | Reserve a time slot |
| Event | Represents the logical outcome of an Action | `booked`, `slotUnavailable` |
| action-state | Invokes an Action and selects a transition by Event | `reserve` → `completed` |

**An Action is not a Spring MVC controller.** An Action does not pick a view to render. It returns an outcome so the flow can decide the next step.

### 2.1. An Action does not have to be a class implementing Action

Spring Web Flow supports several implementation approaches:

- Invoking a method on a POJO/Spring bean via an EL expression.
- Implementing `org.springframework.webflow.execution.Action`.
- Extending `MultiAction` to group multiple Action methods sharing the same convention.

POJO actions are usually the simplest when you just need to call a service and return a result. The `Action` interface is helpful when you need direct access to `RequestContext` and `Event`. `MultiAction` fits when several similarly structured behaviors belong to the same group.

## 3. Declaring an action-state in a flow definition

The `action-state` element invokes one or more actions and then moves to the next state based on the outcome.

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="reserve"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingAction.reserve(flowScope.booking, flowRequestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
    </action-state>

    <view-state id="chooseSlot" view="booking/choose-slot"/>
    <end-state id="completed" view="booking/completed"/>
</flow>
~~~

When the flow enters `reserve`:

1. Web Flow evaluates the expression inside `evaluate`.
2. The `bookingAction.reserve(...)` method is called.
3. The return value is mapped to an Event.
4. `action-state` matches the Event against its declared transitions.
5. The flow moves to the corresponding target state.

A transition's `on` must match the Event ID. If the Action returns `booked` while the flow only declares `on="success"`, the outcome fails to match the expected transition.

### 3.1. Action-state vs. decision-state

`decision-state` is appropriate when you only need to evaluate a condition to choose a branch:

~~~xml
<decision-state id="hasContact">
    <if test="flowScope.booking.contact != null"
        then="review" else="contact"/>
</decision-state>
~~~

`action-state` is appropriate when you need to invoke behavior, such as querying a service or recording an operation:

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(flowScope.booking)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

Do not call services with side effects inside a decision expression merely to take advantage of a boolean return value. Separating routing conditions from data-mutating behavior makes the flow easier to understand and test.

## 4. Invoking a POJO action via an EL expression

This is a common implementation style. A Spring bean exposes methods that can be called directly from the flow definition.

~~~java
public class BookingAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public String reserve(
            BookingDraft booking,
            RequestContext context) {

        try {
            BookingConfirmation confirmation =
                    bookingService.reserve(booking);

            context.getFlowScope().put(
                    "confirmation", confirmation);

            return "booked";
        } catch (SlotUnavailableException ex) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("slotId")
                            .code("booking.slot.unavailable")
                            .defaultText("The selected time slot is no longer available.")
                            .build());

            return "slotUnavailable";
        }
    }
}
~~~

The flow invokes the method:

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(flowScope.booking, flowRequestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

In this example:

- `bookingService` owns the booking business logic and transactions.
- `BookingAction` coordinates the service, updates flow data as needed, and maps the outcome.
- The string `"booked"` or `"slotUnavailable"` becomes the Event ID.
- The flow selects a transition based on that Event ID.

A POJO action can receive arguments from EL expressions. If it needs `RequestContext`, pass `flowRequestContext` as an argument. If it does not need the context, keep the method signature clean with just business parameters.

### 4.1. The Spring bean must be registered

The expression `bookingAction.reserve(...)` only works if a `bookingAction` bean is registered in the ApplicationContext used by Web Flow.

Java configuration example:

~~~java
@Configuration
public class BookingActionConfiguration {

    @Bean
    public BookingAction bookingAction(BookingService bookingService) {
        return new BookingAction(bookingService);
    }
}
~~~

The default bean name in this example is `bookingAction`. If the bean has a different name, the flow expression must reference that exact name.

## 5. How Web Flow maps return values to Events

When calling a POJO method from an `action-state` or `decision-state`, the return value is mapped to an Event ID according to these rules:

| Method return type | Event ID |
| --- | --- |
| `String` | The returned string itself |
| `Boolean` | `yes` if true, `no` if false |
| `Enum` | Enum constant name, via `name()` |
| Other types | `success` |

For example, a method returning `Boolean.TRUE` produces outcome `yes`. A method returning enum `ReservationOutcome.BOOKED` produces Event ID `BOOKED`. Transitions must match the exact casing.

### 5.1. Returning String when there are multiple distinct outcomes

~~~java
public String checkEligibility(Customer customer) {
    if (customer.isEligible()) {
        return "eligible";
    }
    return "notEligible";
}
~~~

~~~xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityAction.checkEligibility(flowScope.customer)"/>
    <transition on="eligible" to="showOffer"/>
    <transition on="notEligible" to="showExplanation"/>
</action-state>
~~~

Outcome names form part of the contract between the Action and the flow definition. Choose business-meaningful names and keep them consistent across Java and XML.

### 5.2. Returning Boolean when there are only two branches

~~~java
public boolean hasMoreQuestions(Interview interview) {
    return interview.hasUnansweredQuestions();
}
~~~

~~~xml
<action-state id="checkQuestions">
    <evaluate expression="interviewAction.hasMoreQuestions(flowScope.interview)"/>
    <transition on="yes" to="answerQuestions"/>
    <transition on="no" to="finish"/>
</action-state>
~~~

Boolean fits binary conditions. If there are three or more outcomes, use a String, enum, or an Action returning explicit Events.

### 5.3. Returning an Enum to constrain the outcome set

~~~java
public enum ReservationOutcome {
    BOOKED,
    SLOT_UNAVAILABLE,
    REQUIRES_VERIFICATION
}
~~~

~~~java
public ReservationOutcome reserve(BookingDraft booking) {
    return bookingService.reserve(booking);
}
~~~

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(flowScope.booking)"/>
    <transition on="BOOKED" to="completed"/>
    <transition on="SLOT_UNAVAILABLE" to="chooseSlot"/>
    <transition on="REQUIRES_VERIFICATION" to="verifyContact"/>
</action-state>
~~~

The Event ID comes from the enum constant name, so transitions must match exactly. If you prefer camelCase event names, map the enum to a String inside the Action rather than returning the enum directly.

### 5.4. Returning an object normally produces a success Event

A method returning a domain object typically maps to the `success` Event:

~~~java
public BookingConfirmation reserve(BookingDraft booking) {
    return bookingService.reserve(booking);
}
~~~

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(flowScope.booking)"
              result="flowScope.confirmation"/>
    <transition on="success" to="completed"/>
</action-state>
~~~

Here two independent things happen:

- `result="flowScope.confirmation"` saves the return value into scope.
- The returned object type maps to Event ID `success`.

The `result` attribute does not change the Event ID to the attribute name. If you want to transition by specific outcomes, the method must return a suitable `String`/`Boolean`/`Enum` or return an `Event` directly via the `Action` interface.

## 6. Implementing the Action interface

When you need to work directly with the Web Flow API, implement:

`org.springframework.webflow.execution.Action`

Main contract:

~~~java
Event execute(RequestContext context) throws Exception;
~~~

Example:

~~~java
public class ReserveBookingAction implements Action {

    private final BookingService bookingService;

    public ReserveBookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @Override
    public Event execute(RequestContext context) {
        BookingDraft booking =
                (BookingDraft) context.getFlowScope().get("booking");

        try {
            BookingConfirmation confirmation =
                    bookingService.reserve(booking);

            context.getFlowScope().put(
                    "confirmation", confirmation);

            return new Event(this, "booked");
        } catch (SlotUnavailableException ex) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("slotId")
                            .code("booking.slot.unavailable")
                            .defaultText("The selected time slot is no longer available.")
                            .build());

            return new Event(this, "slotUnavailable");
        }
    }
}
~~~

Flow calling the Action bean:

~~~xml
<action-state id="reserve">
    <evaluate expression="reserveBookingAction"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

Unlike POJO method return mapping, the `Action` interface returns an `Event` directly. Thus the code explicitly picks the Event ID and can attach payload attributes if the flow needs extra data.

### 6.1. An Event contains source and id

An Event has:

- **Source:** the object emitting the event, typically the Action.
- **ID:** a logical name describing the outcome, e.g., `booked`.
- **Attributes (optional):** extra payload accompanying the event.

The Event ID is the key the flow uses to match transitions:

~~~xml
<transition on="booked" to="completed"/>
~~~

Do not stuff entire domain objects or sensitive data into the Event ID string. To pass data, store the needed object in a scope or use event attributes deliberately.

### 6.2. Event payload and flow scope serve different purposes

Event attributes fit data tied directly to a single outcome, such as a reference code or result details a parent flow receives from a subflow. Flow scope fits data that must persist for the rest of the flow execution.

Do not use event payloads as long-term storage. An Event is the result of one Action execution; data needed for display in later states should go into an appropriate scope or be reloaded from a service.

## 7. Using MultiAction for multiple related behaviors

`MultiAction` is a base class that lets you group multiple Action methods in one class. Methods follow this signature convention:

~~~java
public Event methodName(RequestContext context) throws Exception;
~~~

Example:

~~~java
public class BookingMultiAction extends MultiAction {

    private final BookingService bookingService;

    public BookingMultiAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event loadSummary(RequestContext context) {
        BookingDraft booking =
                (BookingDraft) context.getFlowScope().get("booking");

        BookingSummary summary =
                bookingService.loadSummary(booking.getId());

        context.getFlowScope().put("summary", summary);
        return new Event(this, "success");
    }

    public Event reserve(RequestContext context) {
        BookingDraft booking =
                (BookingDraft) context.getFlowScope().get("booking");

        try {
            BookingConfirmation confirmation =
                    bookingService.reserve(booking);
            context.getFlowScope().put("confirmation", confirmation);
            return new Event(this, "booked");
        } catch (SlotUnavailableException ex) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .code("booking.slot.unavailable")
                            .defaultText("The selected time slot is no longer available.")
                            .build());
            return new Event(this, "slotUnavailable");
        }
    }
}
~~~

Invoking specific methods:

~~~xml
<action-state id="loadSummary">
    <evaluate expression="bookingMultiAction.loadSummary"/>
    <transition on="success" to="review"/>
</action-state>

<action-state id="reserve">
    <evaluate expression="bookingMultiAction.reserve"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

`MultiAction` groups commands sharing the same flow context. Avoid cramming the entire application's business logic into one giant `MultiAction`; split by flow or behavior group so classes stay readable.

## 8. Action names and events in a chain of multiple actions

An `action-state` can declare multiple `evaluate` elements. They execute in order. After each action, Web Flow checks whether the outcome matches a declared transition. Once an action produces a matching outcome, the flow transitions and the remaining actions in the chain do not execute.

Example:

~~~xml
<action-state id="prepareReview">
    <evaluate expression="bookingService.validateDraft(flowScope.booking)">
        <attribute name="name" value="validate"/>
    </evaluate>
    <evaluate expression="bookingService.loadPricing(flowScope.booking)"
              result="flowScope.pricing">
        <attribute name="name" value="pricing"/>
    </evaluate>
    <transition on="pricing.success" to="review"/>
</action-state>
~~~

The `name` attribute qualifies each action's outcome in the chain. Here, the second action's success event is qualified as `pricing.success`.

Suppose `validateDraft` returns an object, making its outcome `validate.success`. Since the action-state declares no transition for `validate.success`, execution continues to `loadPricing`. If the second action returns an object, its outcome is `pricing.success`, which triggers the declared transition.

### 8.1. Use chains intentionally

A chain fits when small steps execute sequentially and an outcome can short-circuit the chain. For example:

1. Validate the draft.
2. Load pricing.
3. Prepare review data.

If complex branching conditions are needed between steps, separate `action-state`s are usually easier to read than a long chain.

### 8.2. Never assume all subsequent actions will run

If the first action returns an Event matching a transition, the flow skips the remaining actions. Never put mandatory side effects after an action that can terminate the chain.

## 9. Where to place Actions in the lifecycle

Actions do not appear solely inside `action-state`. Web Flow provides other behavior execution points:

| Execution point | When does it run? | Example |
| --- | --- | --- |
| `on-start` | When the flow starts | Create booking draft |
| `on-entry` | When entering a state | Prepare model for the state |
| `on-render` | Before rendering a view | Load list of options |
| `transition` action | When handling a state-transition event | Record an answer |
| `on-exit` | When leaving a state | Release held resources |
| `on-end` | When the flow ends | Clean up resources per policy |

Example of an action inside a transition:

~~~xml
<view-state id="review" view="booking/review">
    <transition on="confirm" to="reserve">
        <evaluate expression="auditAction.recordConfirmation(flowScope.booking)"/>
    </transition>
</view-state>
~~~

A transition action runs when its corresponding event is processed. It differs from a standalone `action-state` because its purpose is executing behavior tied specifically to that transition.

### 9.1. Choose execution points by semantics

- Flow-wide initialization data: `on-start`.
- Preparing data when a state opens: `on-entry`.
- Data needing reload before every render: `on-render`.
- Recording a user action: transition action.
- Cleaning up resources when leaving a state: `on-exit`.
- Cleaning up resources when a flow ends: `on-end`.
- Executing behavior with multiple outcomes requiring routing: `action-state`.

Do not force all logic into `action-state`. Picking the right lifecycle point makes flow definitions readable and avoids unnecessary repeated service calls.

## 10. Returning data via scope and result

Actions often need to pass data to the next state. Several approaches exist:

### 10.1. Assigning an evaluate result to a scope

~~~xml
<action-state id="loadBooking">
    <evaluate expression="bookingService.find(flowScope.bookingId)"
              result="flowScope.booking"/>
    <transition on="success" to="review"/>
</action-state>
~~~

The return value is stored in flow scope; because the result is an object, its Event ID under default mapping is `success`.

### 10.2. Action writing directly to a scope

~~~java
context.getFlowScope().put("confirmation", confirmation);
~~~

This suits the `Action` interface when updating multiple values or needing exact control over attribute names.

### 10.3. Choose the scope matching the lifecycle

| Scope | Typical lifecycle | Suitable data |
| --- | --- | --- |
| `requestScope` | Currently executing request | Temporary data for a single call |
| `flashScope` | Until the next view render completes | Messages or data across redirect/render |
| `viewScope` | Within a single `view-state` | Screen-specific model |
| `flowScope` | Within the flow execution | Booking draft, results needed across states |
| `conversationScope` | Shared across conversation by design | Data shared among related flows |

Do not store an object used for a single render in `flowScope` when `viewScope` suffices. Do not store unnecessarily large or sensitive data in execution snapshots.

## 11. Separating business outcomes from technical exceptions

An Action should translate **expected business outcomes** into meaningful Events:

| Service result | Event | Flow behavior |
| --- | --- | --- |
| Booking succeeded | `booked` | `completed` |
| Slot no longer available | `slotUnavailable` | `chooseSlot` |
| Contact verification needed | `requiresVerification` | `verifyContact` |
| Invalid draft | `invalidDraft` | `review` or edit form |

For example, a slot running out is a normal occurrence in a booking system. The service can throw a dedicated business exception; the Action catches it, adds a message, and returns the `slotUnavailable` Event.

Conversely, database connection failures, configuration errors, or programming bugs must not be turned into `slotUnavailable`. If an Action cannot determine a business outcome, let the exception propagate to Web Flow's exception-handling mechanism.

### 11.1. Catch specific exceptions

~~~java
try {
    BookingConfirmation confirmation = bookingService.reserve(booking);
    context.getFlowScope().put("confirmation", confirmation);
    return new Event(this, "booked");
} catch (SlotUnavailableException ex) {
    context.getMessageContext().addMessage(
            new MessageBuilder()
                    .error()
                    .code("booking.slot.unavailable")
                    .defaultText("The selected time slot is no longer available.")
                    .build());
    return new Event(this, "slotUnavailable");
}
~~~

Catch only exceptions the Action knows how to map to an accurate outcome. Never catch generic `Exception` and return a success Event or an arbitrary business error.

### 11.2. Exception handlers are an advanced option

Web Flow lets you configure an `exception-handler` on a state using a bean implementing `FlowExecutionExceptionHandler`. This is an advanced mechanism. If a handler transitions improperly, the execution can enter an invalid state.

For known business errors, the easier-to-control approach is catching in the Action, adding messages, and returning an Event for the flow to handle via normal transitions. For unexpected errors, use exception handling at the appropriate layer and preserve the root cause for investigation.

## 12. Actions must be safe under repeated calls

An Action executes within a request processing the flow. An action can be invoked again due to:

- User resubmitting.
- Browser Back/Refresh.
- Request retries after a timeout.
- A new flow started with the same data.
- System recovering an execution or replaying a request.

For read-only behaviors, re-invocation generally causes no major side effects. For write behaviors, design idempotency.

### 12.1. Use a request ID for write operations

~~~java
public Event reserve(RequestContext context) {
    BookingDraft booking =
            (BookingDraft) context.getFlowScope().get("booking");

    ReservationResult result =
            bookingService.reserveOnce(
                    booking.getRequestId(), booking);

    if (result.isBooked()) {
        context.getFlowScope().put(
                "confirmation", result.getConfirmation());
        return new Event(this, "booked");
    }

    return new Event(this, "slotUnavailable");
}
~~~

This is an illustrative example. The service/database must protect the request ID with a unique constraint or atomic idempotency mechanism; checking first and inserting afterward is insufficient under concurrent requests.

### 12.2. Never store request data in fields of a singleton Action

Spring beans are typically shared across multiple flow executions and requests. Never write:

~~~java
public class BookingAction {
    private BookingDraft currentBooking; // Unsafe
}
~~~

Two users can overwrite each other's data. Use local variables, `RequestContext`, and thread-safe services. Action beans should be stateless; per-user data belongs in execution scopes or business storage.

## 13. Event and transition naming conventions

Event IDs form a contract between code and flow definitions. Name them after outcomes:

~~~text
booked
slotUnavailable
requiresVerification
invalidDraft
success
error
~~~

`success` works for a generic successful action, whereas for key business operations, specific names like `booked` make flows easier to read.

### 13.1. Use consistent casing

If a POJO returns enum `SLOT_UNAVAILABLE`, the Event ID will be `SLOT_UNAVAILABLE`. If the XML says `on="slotUnavailable"`, it will not match.

Pick one convention:

- camelCase for String Event IDs.
- Uppercase enum names when relying directly on enum mapping.
- Convert enums to Strings inside the Action if the flow expects camelCase names.

### 13.2. Declare transitions for every possible outcome

If an Action can return `booked`, `slotUnavailable`, and `requiresVerification`, the `action-state` must define matching transitions or have an explicit handling policy for remaining outcomes.

Missing a transition can lead to an error when no matching transition is found. Never let an outcome occur at runtime without modeling it in the flow.

## 14. Unit testing an Action in isolation

Actions can be unit-tested by mocking `RequestContext` and services:

~~~java
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;

@Test
void returnsBookedWhenReservationSucceeds() {
    BookingService service = mock(BookingService.class);
    RequestContext context = mock(RequestContext.class);
    MutableAttributeMap<Object> flowScope = new LocalAttributeMap<>();
    BookingDraft draft = mock(BookingDraft.class);
    BookingConfirmation confirmation = mock(BookingConfirmation.class);

    when(context.getFlowScope()).thenReturn(flowScope);
    flowScope.put("booking", draft);
    when(service.reserve(draft)).thenReturn(confirmation);

    ReserveBookingAction action = new ReserveBookingAction(service);
    Event event = action.execute(context);

    assertEquals("booked", event.getId());
    assertSame(confirmation, flowScope.get("confirmation"));
}
~~~

This example follows Web Flow 2.x APIs; package names, imports, and fixture setup must match your actual version and test stack. You can also use `MockRequestContext` provided by Web Flow instead of mocking the entire `RequestContext` manually.

Cases to test:

- Successful service call returns Event `booked`.
- Unavailable slot returns Event `slotUnavailable`.
- `MessageContext` receives the expected message code and field source.
- Technical exceptions are not converted into business outcomes.
- Scopes receive only the required data.
- No request data is stored in Action fields.

## 15. Flow integration testing

Unit tests prove the Action returns the right Event. Integration tests prove the flow definition receives the Event and transitions to the right state.

~~~text
Start booking flow
Move to review
Submit event confirm
Configure BookingService to return booked

Assert:
  reserve action is invoked once
  event id is booked
  flow reaches completed
  confirmation is available in flowScope
~~~

Slot-unavailable scenario:

~~~text
Start booking flow
Move to review
Submit event confirm
Configure BookingService to throw SlotUnavailableException

Assert:
  action adds booking.slot.unavailable message
  event id is slotUnavailable
  flow returns to chooseSlot
  no success confirmation is stored
~~~

### 15.1. Testing outcomes without a transition

Have the Action return an undeclared Event ID. Verify the flow reports an error according to the configured exception handling. This test catches cases where code adds a new outcome but the XML has not been updated.

### 15.2. Testing multiple Actions in the same action-state

If an action-state uses a chain:

- Verify execution order.
- Verify an action returning an event matching a transition stops the chain.
- Verify subsequent actions do not execute once the chain transitions.
- Verify the `name` qualifier produces the Event ID the flow expects.

## 16. Troubleshooting common errors

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Bean not found | Bean unregistered or wrong name | ApplicationContext and expression |
| Method not called | Bad EL expression or inaccessible method | Check parameters, method name, scope |
| Flow takes wrong branch | Event ID does not match transition | Log Event ID and XML `on` |
| Always enters `success` | Method returns object so it maps to `success` | Check return type and `result` |
| Enum fails to match transition | Case mismatch | Use exact enum name or map to String |
| Data missing in next state | Wrong scope/result assignment | Check `result` expression and scope |
| Message not displayed | Wrong `MessageContext`/source/locale/view | Check message code and rendering |
| Duplicate bookings created | Non-idempotent Action/service | Request ID and unique constraint |
| Users' data mixed together | Singleton Action holds mutable state | Remove request data fields, use scopes |
| Exception halts flow | Unhandled technical error | Read cause and exception handler |

### 16.1. Check the return type before editing XML

If a method returns an object, the default Event ID is typically `success`. Adding `<transition on="booked" .../>` will not magically make the method emit a `booked` event.

Choose one of these options:

- Change the method to return String `"booked"`.
- Return an enum with the corresponding constant name.
- Implement `Action` and return `new Event(this, "booked")`.

### 16.2. Do not use null as an implicit outcome

Never rely on `null` to signify failure or completion. Return an explicit Event ID or let exceptions be handled according to policy. Every outcome should be meaningful and have a matching transition.

## 17. Practice exercise: building a booking Action

Create a flow:

~~~text
review → reserve → completed
             ↘ slotUnavailable → chooseSlot
             ↘ requiresVerification → verifyContact
~~~

**Requirements:**

1. Create a `BookingService` with a booking operation.
2. Create a POJO action `BookingAction` receiving the service via constructor injection.
3. Write a `reserve` method returning a String outcome.
4. Handle `SlotUnavailableException` with a message code and Event ID `slotUnavailable`.
5. Write another version implementing the `Action` interface and returning an `Event` directly.
6. Store `BookingConfirmation` in `flowScope` upon success.
7. Declare the `action-state` and transitions for every outcome.
8. Experiment with returning an object, a Boolean, and an Enum to observe Event ID mapping.
9. Write tests for `booked` and `slotUnavailable`.
10. Write an integration test proving the target state is reached.
11. Send the same request ID twice and verify only one booking is created.
12. Verify the Action bean stores no request data in instance fields.

**Acceptance criteria:** The Action calls the service properly, returns consistently named Events, the flow transitions accurately per outcome, messages display in the right state, technical exceptions preserve their semantics, and write operations do not create duplicate records.

## 18. Summary and self-check questions

An Action is the unit of behavior invoked by a flow; `action-state` executes Actions and selects transitions based on Events. For POJO actions, Web Flow maps return values to Event IDs: `String` uses the string itself, `Boolean` maps to `yes`/`no`, `Enum` maps to the enum constant name, and regular objects map to `success`. With the `Action` interface, `execute(RequestContext)` returns an `Event` directly; `MultiAction` groups multiple methods with the signature `Event method(RequestContext)`.

Let services own business logic and transactions, while Actions coordinate, update required scopes, translate outcomes into Events, and build appropriate messages. Catch specific business exceptions when they map to planned flow branches; let technical failures go through exception handling. Every outcome must match a declared transition, Action beans must be stateless, and write operations require idempotency.

**Self-check questions:**

1. How does an Action differ in role from a Spring MVC controller?
2. What does an `action-state` do after an Action returns an Event?
3. What Event ID does a POJO method returning Boolean `true` produce?
4. Why does a method returning a domain object typically lead to the `success` Event?
5. When should you implement the `Action` interface instead of calling a POJO method?
6. What information does an Event contain, and how is the Event ID used?
7. What method signature does `MultiAction` require?
8. Why can an `action-state` with multiple `evaluate` elements stop before running the whole chain?
9. Why should you not catch every `Exception` and return the `slotUnavailable` Event?
10. What kinds of data fit flow scope, view scope, and event attributes?
11. Why should a singleton Action bean never store `BookingDraft` in a field?
12. What must you test to prove Events and transitions work properly?

## References

- [Spring Web Flow 2.5.x Reference Guide — Executing Actions](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/actions.html)
- [Spring Web Flow 2.5.x API — Action](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/Action.html)
- [Spring Web Flow 2.5.1 API — Event](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/execution/Event.html)
- [Spring Web Flow 2.5.1 API — MultiAction](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/action/MultiAction.html)
