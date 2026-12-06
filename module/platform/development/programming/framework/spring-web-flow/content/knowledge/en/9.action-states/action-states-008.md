# AbstractAction and Result Helper Methods

> **Chapter:** Action-state  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys using states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate Spring Web Flow with Spring MVC; and test and recover flows when errors occur. In the **Action-state** chapter, an action performs server-side work and returns a result so the flow can decide the next step. **AbstractAction** provides a consistent template for writing such actions, while its result helper methods clearly express whether an action succeeded, failed, or made a business decision.

This lesson moves from the `Action` contract to implementing **doExecute(RequestContext)**, creating Events with helper methods, wiring events to transitions, passing data through scopes, and testing each outcome branch.

## Objectives

After this lesson, you will be able to:

- Explain the roles of `Action`, `AbstractAction`, `RequestContext`, and `Event`.
- Implement an action by extending `AbstractAction` and overriding `doExecute`.
- Choose appropriately among `success()`, `error()`, `yes()`, `no()`, or `result(String)` based on the meaning of the outcome.
- Map event IDs returned by an action to transitions in an `action-state`.
- Pass business data via flow scope or persistence services instead of confusing data with event IDs.
- Separate expected business outcomes from technical exceptions.
- Write tests for every outcome branch of an action.

## 1. Where does an Action sit in a flow?

Spring Web Flow uses an **Action** to execute a unit of work while orchestrating a flow. That work might check conditions, invoke a service, persist data, compute results, or prepare data for the next view.

An action is invoked within the context of the active flow. This context is represented by **RequestContext**, allowing the action to access request data, scopes, flow metadata, and the message context. After processing, the action returns an **Event**. The Event indicates which outcome the action just produced; the flow uses the event ID to pick the matching transition.

You can visualize the execution sequence as follows:

~~~mermaid
flowchart TD
    A[Action-state triggered] --> B[Spring Web Flow invokes Action]
    B --> C[AbstractAction.execute]
    C --> D[doExecute RequestContext]
    D --> E[Create Event]
    E --> F{Event id}
    F -->|success| G[Success transition]
    F -->|error| H[Error transition]
    F -->|yes / no| I[Decision branch]
    F -->|custom id| J[Custom business transition]
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| **Action** | Contract to execute an operation and return an Event. |
| **AbstractAction** | Base class providing the execution template and convenience Event factory methods. |
| **RequestContext** | Provides the context of the current execution, including scopes and request/flow information. |
| **Event** | Carries the outcome ID emitted by the action along with the event source. |
| **action-state** | Invokes the action and selects a transition based on the received event. |

Key point: an action does not decide the next view on its own. The action reports an outcome; the flow definition decides which state that outcome leads to.

## 2. The AbstractAction contract

An action can implement the `Action` interface directly, but when the logic benefits from a template base class, **AbstractAction** is a convenient choice.

When extending `AbstractAction`, subclasses focus on this method:

~~~java
protected Event doExecute(RequestContext context) throws Exception
~~~

Spring Web Flow invokes the action through the base class execution contract. The specific work lives inside `doExecute`. This method receives a `RequestContext` and must return an `Event` describing the execution result.

A minimal action class looks like:

~~~java
import org.springframework.webflow.action.AbstractAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class CheckAction extends AbstractAction {

    @Override
    protected Event doExecute(RequestContext context) throws Exception {
        // Read data from context, perform work,
        // then return an Event.
        return success();
    }
}
~~~

In this example, `success()` creates an event with ID **success**. When the action executes successfully, the `action-state` can follow a transition matching that event.

There is no need to reimplement the entire `Action` execution scaffold. Put business logic inside `doExecute` and let the base class handle the template mechanics it provides. This keeps actions across the module uniform, readable, and easy to test.

### RequestContext is a critical input

`RequestContext` represents the current execution turn's context. An action typically uses it to:

- Read flow data prepared in earlier steps.
- Write intermediate results into flow scope or another appropriate scope.
- Read request parameters when they genuinely serve as operation inputs.
- Access the message context to coordinate user notifications for views.
- Interact with flow and conversation metadata when needed.

For example, retrieving a `Booking` object from flow scope:

~~~java
Booking booking =
    (Booking) context.getFlowScope().get("booking");
~~~

If the action produces data needed in the next state, store it in the appropriate scope:

~~~java
context.getFlowScope().put("availabilityChecked", Boolean.TRUE);
~~~

Flow scope retains data for the duration of the current flow execution, making it suitable for intermediate data spanning multiple states. If data serves only a single view, consider view scope; if it must persist long-term or outside the flow lifecycle, save it through a service and business data store.

Never store per-execution data in mutable fields on the action bean. Actions are typically managed by Spring as shared singleton beans; multiple requests or flows may invoke the same instance. Keep per-execution data inside `RequestContext` and flow scopes so concurrent sessions never overwrite each other's data.

## 3. Event and event ID determine which branch is taken

An **Event** is the result returned by an action. Within it, the **id** is the outcome name the flow uses to find a transition. For example:

- Event ID **success** indicates the action completed along its happy path.
- Event ID **error** indicates the action returned a modeled error branch.
- Event ID **yes** or **no** represents a binary decision.
- A custom event ID represents a specific business outcome, such as **available**, **unavailable**, or **requiresReview**.

The event ID must match the `on` attribute of a transition. If an action returns an event ID with no matching transition in the current state, the flow cannot follow the intended branch. Thus, event names are part of the contract between Java code and the flow definition.

Flow example:

~~~xml
<action-state id="check">
    <evaluate expression="checkAction"/>
    <transition on="success" to="review"/>
    <transition on="error" to="problem"/>
</action-state>
~~~

Here, the action may return `success` or `error`. Transitions are selected by the actual event ID. If Java code changes to return event ID **completed** while XML still only declares **success**, the two sides are out of sync.

Keep event names consistent between code and flow definitions. Event names should be concise, meaningful, consistently formatted, and describe the action's outcome rather than a UI action.

## 4. Convenience methods for creating results

`AbstractAction` provides convenience methods for creating Events. These avoid constructing `Event` objects manually for common outcomes.

| Method | Generated Event ID | When to use |
|---|---|---|
| **success()** | `success` | Work completed normally and the flow should take the success branch. |
| **error()** | `error` | Action wants to return an error branch modeled in the flow. |
| **yes()** | `yes` | Result is a true/affirmative decision. |
| **no()** | `no` | Result is a false/negative decision. |
| **result(String)** | The passed string | Need a custom event ID with business meaning. |

### success()

Use `success()` when the action has completed its task and wants the flow to proceed along the success branch.

~~~java
protected Event doExecute(RequestContext context) throws Exception {
    bookingService.save(booking);
    return success();
}
~~~

The flow can declare:

~~~xml
<transition on="success" to="confirmation"/>
~~~

`success()` only communicates the action's outcome. It does not save data on its own, transition states by itself, or replace service transactions. Data persistence must be handled by the service or business layer.

### error()

Use `error()` when an action encounters a failure outcome that the flow can handle through a defined branch.

~~~java
protected Event doExecute(RequestContext context) throws Exception {
    if (!bookingPolicy.canConfirm(booking)) {
        return error();
    }
    return success();
}
~~~

The flow can define:

~~~xml
<transition on="success" to="confirmation"/>
<transition on="error" to="cannotConfirm"/>
~~~

`error()` creates an event with ID **error**. This is a return value chosen by the action, not the same as Java throwing an exception. An unhandled exception still follows the flow and application's exception-handling mechanism.

Use `error()` when an action can deliberately represent failure via a modeled error branch. For unexpected technical failures such as lost database connections or programming bugs, allow exceptions to be logged and handled at the appropriate layer. Avoid silently catching all exceptions and returning `error()`, as doing so can mask the real root cause.

### yes() and no()

These two methods are useful when an action evaluates a binary condition. They create event IDs **yes** and **no**, respectively.

~~~java
protected Event doExecute(RequestContext context) throws Exception {
    boolean eligible = eligibilityService.isEligible(customer);
    return eligible ? yes() : no();
}
~~~

The flow defines two branches:

~~~xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityAction"/>
    <transition on="yes" to="continueApplication"/>
    <transition on="no" to="notEligible"/>
</action-state>
~~~

Use `yes`/`no` when the decision truly means yes or no. If the outcome has multiple statuses—such as incomplete documentation, rejected, or pending review—use distinct event IDs so the diagram accurately captures the domain.

### result(String)

When an outcome does not fit `success`, `error`, `yes`, or `no`, use `result(String)` to produce an event with a custom ID.

~~~java
protected Event doExecute(RequestContext context) throws Exception {
    if (inventoryService.isAvailable(booking)) {
        return result("available");
    }
    return result("unavailable");
}
~~~

The flow defines:

~~~xml
<action-state id="checkInventory">
    <evaluate expression="inventoryAction"/>
    <transition on="available" to="reviewBooking"/>
    <transition on="unavailable" to="chooseAnotherSlot"/>
</action-state>
~~~

Custom event IDs make diagrams easier to read when outcomes represent domain concepts. For an inventory check action, **available** and **unavailable** express the condition more clearly than generic `yes`/`no`.

If you need to instantiate an Event directly, you can use the `Event` constructor with the event source and outcome ID:

~~~java
return new Event(this, "requiresReview");
~~~

In most cases, `result(String)` is more readable because it clearly uses `AbstractAction`'s result factory method. Either way, the event ID must still match the transition expected by the flow.

## 5. Complete example: checking reservation availability

Suppose a reservation flow has an input state. After the user submits the form, an action checks whether the time slot still has capacity. If capacity remains, the flow moves to the review screen; if full, the flow asks the user to choose another slot.

Business service:

~~~java
public interface InventoryService {
    boolean isAvailable(Booking booking);
}
~~~

Action:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.webflow.action.AbstractAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

@Component("inventoryAction")
public class InventoryAction extends AbstractAction {

    private final InventoryService inventoryService;

    public InventoryAction(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Override
    protected Event doExecute(RequestContext context) throws Exception {
        Booking booking =
            (Booking) context.getFlowScope().get("booking");

        if (booking == null) {
            return result("invalidBooking");
        }

        boolean available = inventoryService.isAvailable(booking);

        context.getFlowScope().put("availabilityChecked", Boolean.TRUE);
        context.getFlowScope().put("bookingAvailable", available);

        return available ? result("available") : result("unavailable");
    }
}
~~~

The code uses constructor injection to receive `InventoryService`. The action reads `Booking` from flow scope, calls the service to check availability, stores results needed by subsequent states, and returns the matching event.

Flow definition:

~~~xml
<action-state id="checkInventory">
    <evaluate expression="inventoryAction"/>
    <transition on="available" to="reviewBooking"/>
    <transition on="unavailable" to="chooseAnotherSlot"/>
    <transition on="invalidBooking" to="repairBooking"/>
</action-state>
~~~

Reading the execution sequence:

1. The user submits the form and the flow moves to `action-state` **checkInventory**.
2. Spring Web Flow invokes `inventoryAction` within the current `RequestContext`.
3. The action retrieves `Booking` from flow scope and calls `InventoryService`.
4. The action saves needed intermediate data into flow scope.
5. The action returns an Event with ID **available**, **unavailable**, or **invalidBooking**.
6. The flow selects the transition whose `on` attribute matches the event ID and moves to the corresponding state.

This example also illustrates that events and data are separate concepts. The event ID drives navigation. The `bookingAvailable` and `availabilityChecked` values are saved in flow scope so later states can read them. Never try to cram entire business objects into an event name.

## 6. Choosing outcomes by business meaning

An action should return an outcome reflecting the decision the flow needs to make. Choosing overly generic events makes diagrams hard to understand; creating too many events for tiny technical details makes flows needlessly complex.

Guidelines for choosing outcomes:

- Use **success** when an operation completes and the flow has a single clear happy path.
- Use **error** when the action deliberately signals a failure outcome that the flow can handle.
- Use **yes/no** for simple binary decisions.
- Use **result(String)** when business logic has multiple outcomes or needs specific event names.
- Use exceptions for technical errors or abnormal states requiring proper exception handling, logging, and recovery.

For example, checking reservation availability can use `yes`/`no` if the flow only needs to know whether spots remain. If the flow must distinguish **available**, **soldOut**, **temporarilyUnavailable**, and **invalidRequest**, dedicated event IDs let transitions express the domain fully.

Never use event IDs as detailed error codes or user-facing display messages. An event is an internal control signal. Notification text belongs in the message context, message bundles, or appropriate view data.

## 7. Passing data alongside action outcomes

An action often both returns a control outcome and produces data for the next state. Decide explicitly where that data will be stored.

### Use flow scope for data spanning the flow lifecycle

~~~java
AvailabilityResult availability =
    inventoryService.check(booking);

context.getFlowScope().put("availabilityResult", availability);

return availability.isAvailable()
    ? result("available")
    : result("unavailable");
~~~

The next state can read `availabilityResult` from flow scope. The data persists throughout the current flow execution and across multiple states.

### Use view scope for data tied to one screen

If a result serves only one `view-state`, use view scope. Once the user leaves that `view-state`, such data should not be treated as shared across the entire journey.

### Use services and data stores for durable business data

If an action saves a booking, processes payment, or updates a profile, do so through a service and proper transaction. Flow scopes only manage navigation-time state; they do not replace persistent storage.

### Do not treat Event as storage for the whole model

Returned Events primarily inform the flow of an outcome. When downstream states need business data, put that data in the right scope or query it again from a service. This keeps the action-to-flow contract clean and avoids coupling to unnecessary details of `Event` objects.

## 8. Distinguishing business outcomes from exceptions

Not every unsuccessful case is an exception.

| Situation | Appropriate representation |
|---|---|
| Time slot is full | Business event such as **unavailable** or **no**. |
| User does not meet eligibility criteria | Business event such as **notEligible** or **no**. |
| Input data missing per flow rules | Meaningful event such as **invalidBooking**, or let validation handle it at the form step. |
| External service temporarily unavailable | May throw an exception; handle via application technical error mechanism or translate into a controlled outcome if specified by the business contract. |
| Programming bug or impossible state | Let the error be logged and handled as an exception; do not disguise it with a success event. |

For instance, running out of slots is a normal business outcome. The action returns `unavailable` so the flow prompts the user to pick another time. Conversely, an unreachable database is a technical error; the application needs logging, retry policies, or an appropriate error page.

If you catch exceptions, catch only types the action knows how to handle deliberately. Log the cause and preserve diagnostic details. Never return `success()` after a persistence failure, and never use `error()` as a blanket cover for unclassified errors.

## 9. Common mistakes when creating results

| Symptom | Possible cause | How to fix |
|---|---|---|
| Action runs but flow takes the wrong branch | Event ID does not match transition | Compare Java event ID string with XML `on` attribute. |
| Always takes the success branch | Code always returns `success()` regardless of business decision | Return events reflecting actual service outcomes or business rules. |
| Transition cannot find event | `result(String)` uses a different name from the flow definition | Standardize event names on both sides. |
| Next state does not see data | Action returned an event without writing data to scope | Write data to flow/view scope or persist via service. |
| Data leaks between two sessions | Action bean stores request data in shared fields | Move per-run data into `RequestContext` and scopes. |
| Technical errors collapse into generic business branch | Catching overly broad exception and returning `error()` | Translate only categorized errors; keep logging and exception handling for unexpected failures. |
| Action runs multiple times | Page refresh, duplicate submit, or flow resume | Review request behavior and make write operations idempotent when needed. |
| Flow reports error after partial action side effects | Service updated data before action failed | Design transactions and recovery mechanisms in the business layer. |

When debugging, verify in order: did the action run, were the inputs right, what did the service return, what was the actual event ID, and which transition was selected. Never look only at the final screen and assume the action returned the wrong outcome.

## 10. Testing result helper methods

Action tests should verify both the event ID and side effects on the context. For the availability-check action, you can use `MockRequestContext` from Spring Web Flow's test utilities alongside a mocked `InventoryService`.

Example testing the in-stock branch:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.test.MockRequestContext;

class InventoryActionTest {

    @Test
    void returnsAvailableWhenInventoryExists() throws Exception {
        InventoryService inventoryService = mockInventoryService();
        Booking booking = sampleBooking();

        when(inventoryService.isAvailable(booking)).thenReturn(true);

        InventoryAction action = new InventoryAction(inventoryService);
        MockRequestContext context = new MockRequestContext();
        context.getFlowScope().put("booking", booking);

        Event event = action.execute(context);

        assertEquals("available", event.getId());
        assertEquals(Boolean.TRUE,
            context.getFlowScope().get("availabilityChecked"));
        assertEquals(Boolean.TRUE,
            context.getFlowScope().get("bookingAvailable"));
    }
}
~~~

In real tests, replace `mockInventoryService()` and `sampleBooking()` with your project's fixtures or mocks and add the needed Mockito imports. You can write similar tests for the `unavailable` and `invalidBooking` branches.

Beyond unit-testing individual actions, write flow integration tests to verify event IDs actually select the right transitions. Testing that an action returns **available** does not yet prove the `action-state` transitions to **reviewBooking**; that also depends on the flow definition.

Cases to cover:

- Valid input and service returns success.
- Business condition not met.
- Missing or invalid input.
- Service throws a technical error.
- Data is stored in scope and read properly by downstream states.
- Event ID has a matching transition in the flow.
- Repeated action invocations cause no unintended side effects.

## 11. Checklist when building an AbstractAction

Before wiring an action into a flow, review:

- [ ] Action extends `AbstractAction` properly and overrides `doExecute`.
- [ ] `doExecute` always returns a meaningful `Event` for every expected outcome.
- [ ] Event IDs align with transitions in the `action-state`.
- [ ] `success`/`error`/`yes`/`no`/`result(String)` are chosen according to business meaning.
- [ ] Intermediate data is placed in the appropriate scope.
- [ ] Persistent business data is handled through services and transactions.
- [ ] Action bean keeps no per-request data in shared fields.
- [ ] Business outcomes and technical exceptions are cleanly separated.
- [ ] Main branches and error branches have tests.
- [ ] Flow integration has been verified to ensure events route to the right states.

## Conclusion

`AbstractAction` provides a clean template for implementing actions in Spring Web Flow: subclasses perform business logic in `doExecute(RequestContext)` and return an `Event`. The `success()`, `error()`, `yes()`, `no()`, and `result(String)` methods express outcomes clearly; the event ID is used by `action-state` to choose transitions. By combining events with proper scopes, intentional exception handling, and tests for both actions and flows, you can build processing steps that are easy to understand, resilient, and consistent across multi-step web journeys.
