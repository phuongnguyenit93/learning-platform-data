# Actions Returning Results to Allow or Block Step Transitions

In the **Events and Transitions** chapter, a flow does not transition solely based on buttons clicked by users. Some steps must invoke business logic to verify preconditions before allowing the journey to continue: verifying a booking, checking a quota, confirming an application is still valid, or checking whether a request qualifies for processing.

Spring Web Flow supports this model with an **action-state**. This state executes an action, receives the result as an event, and picks the corresponding transition. The action can return an outcome that allows, denies, or reports invalid input data. As a result, business rules decide the flow's route at a clear checkpoint rather than letting controllers handle navigation across multiple screens.

This lesson belongs to the **SPRING_WEB_FLOW** module, where we use states, events, transitions, and subflows to model multi-step web journeys. The focus here is how an action returns a result to allow or block a step transition, how that result connects to transitions, and how to test both branches.

## 1. Two Kinds of Events in the Same Journey

Imagine a user submitting a booking form. Upon receiving the form, the system must check booking policies before letting the user reach the confirmation screen.

In this situation there are two distinct events:

1. **Event from the user**: the user clicks Submit. For example, an event with ID `submit`.
2. **Event from the business action**: the system inspects the data and returns a result. For example, `allowed`, `blocked`, or `invalid`.

The first event moves the flow from the `view-state` into the `action-state`. The second event decides which state the `action-state` transitions to next.

| Component | Origin | Role |
|---|---|---|
| `submit` | User submitting form | Asks the flow to run the verification step |
| `allowed` | Business action | Permits advancing to the confirmation step |
| `blocked` | Business action | Routes to a screen explaining the rejection reason |
| `invalid` | Business action | Routes to a step handling invalid input data |

Do not treat the `submit` event as a verification outcome. Submitting the form only expresses intent to continue; it does not prove the request satisfies business conditions.

## 2. `action-state` Executes an Action and Selects a Transition by Result

An `action-state` is a state used to execute one or more actions without rendering a view at that state itself. After the action runs, its result is represented as an event. Spring Web Flow matches the event's ID against the `on` attribute of transitions declared in the `action-state`.

Example:

~~~xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityAction.check(flowScope.booking)" />

    <transition on="allowed" to="reviewBooking" />
    <transition on="blocked" to="notEligible" />
    <transition on="invalid" to="inputProblem" />
</action-state>
~~~

In this example:

- The flow calls the `check` method of the `eligibilityAction` bean.
- The booking object is retrieved from `flowScope.booking`.
- If the outcome has event ID `allowed`, the flow transitions to `reviewBooking`.
- If the outcome has event ID `blocked`, the flow transitions to `notEligible`.
- If the outcome has event ID `invalid`, the flow transitions to `inputProblem`.

The `on` value must match the exact event ID returned by the action. For example, if the action returns `blocked` while the flow only declares `on="denied"`, there is no matching transition to handle that outcome. When designing a flow, list the valid outcomes of an action upfront and declare complete paths for every outcome.

## 3. Writing an Action That Returns an `Event`

In Spring Web Flow, an action can return an `Event` object. An `Event` carries a source and an ID. The flow uses the ID to pick a transition.

For example, an eligibility-checking action can be written as follows:

~~~java
import org.springframework.webflow.execution.Event;

public class EligibilityAction {

    private final BookingPolicy bookingPolicy;

    public EligibilityAction(BookingPolicy bookingPolicy) {
        this.bookingPolicy = bookingPolicy;
    }

    public Event check(Booking booking) {
        if (booking == null) {
            return new Event(this, "invalid");
        }

        if (bookingPolicy.isEligible(booking)) {
            return new Event(this, "allowed");
        }

        return new Event(this, "blocked");
    }
}
~~~

In this example:

- `BookingPolicy` holds the business rules determining whether a booking is eligible.
- `booking == null` represents invalid input.
- If `isEligible` returns `true`, the action fires the `allowed` event.
- If the policy rejects the booking, the action fires the `blocked` event.

The bean can be declared in Spring configuration:

~~~xml
<bean id="eligibilityAction"
      class="com.example.flow.EligibilityAction">
    <constructor-arg ref="bookingPolicy" />
</bean>
~~~

The package, class, and bean names in the example should be replaced with your application's actual components. What matters is that the method invoked in the `evaluate` expression returns an `Event` whose ID corresponds to the transitions.

An action can also directly implement `org.springframework.webflow.execution.Action` and receive `RequestContext` in its `execute` method. This approach is helpful when the action needs to read or write data in flow scope, request scope, or message context:

~~~java
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class EligibilityFlowAction implements Action {

    @Override
    public Event execute(RequestContext context) {
        Booking booking =
            (Booking) context.getFlowScope().get("booking");

        if (booking == null) {
            return new Event(this, "invalid");
        }

        boolean eligible = checkPolicy(booking);

        return eligible
            ? new Event(this, "allowed")
            : new Event(this, "blocked");
    }

    private boolean checkPolicy(Booking booking) {
        // Call the appropriate business service or policy.
        return booking.getAge() >= 18;
    }
}
~~~

When implementing `Action`, the action can be invoked via the flow executor or registered as a bean so a flow expression calls it. Ensure the bean is managed by Spring and available in the context used by the flow.

In either approach, return an explicit outcome for every anticipated business case. Never return `null` when ineligible, because the flow will lack a clear event ID to pick a transition.

## 4. Connecting a Form Event to an Action Outcome

Let us build a booking flow with a form, a check step, a confirmation screen, and feedback screens when continuation is not permitted.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="bookingForm">

    <var name="booking" class="com.example.Booking" />

    <view-state id="bookingForm" view="bookingForm">
        <transition on="submit" to="checkEligibility" />
    </view-state>

    <action-state id="checkEligibility">
        <evaluate expression="eligibilityAction.check(flowScope.booking)" />
        <transition on="allowed" to="reviewBooking" />
        <transition on="blocked" to="notEligible" />
        <transition on="invalid" to="inputProblem" />
    </action-state>

    <view-state id="reviewBooking" view="reviewBooking">
        <transition on="confirm" to="complete" />
        <transition on="edit" to="bookingForm" />
    </view-state>

    <view-state id="notEligible" view="notEligible">
        <transition on="edit" to="bookingForm" />
    </view-state>

    <view-state id="inputProblem" view="inputProblem">
        <transition on="edit" to="bookingForm" />
    </view-state>

    <end-state id="complete" view="complete" />
</flow>
~~~

To keep it easy to follow, this example assumes `bookingForm` binds user input into the `booking` object in flow scope. Binder, validator, and view resolver configurations should be added according to your application's view technology.

When the user submits the form, the view can fire the `submit` event with a button such as:

~~~html
<form method="post">
    <!-- Fields bound to booking -->
    <button type="submit" name="_eventId_submit">
        Check Eligibility
    </button>
</form>
~~~

The field name `_eventId_submit` fires the `submit` event. The flow leaves `bookingForm` and enters `checkEligibility`. At the action-state, the `evaluate` expression invokes the action. The event returned by the action then chooses one of the three transitions.

### Overall Processing Flow

~~~mermaid
flowchart TD
    A["bookingForm<br/>User submits form"] -->|"submit"| B["checkEligibility<br/>Run action"]
    B -->|"allowed"| C["reviewBooking<br/>Allow confirmation"]
    B -->|"blocked"| D["notEligible<br/>Denied per policy"]
    B -->|"invalid"| E["inputProblem<br/>Invalid data"]
    C -->|"confirm"| F["complete<br/>Finish"]
    C -->|"edit"| A
    D -->|"edit"| A
    E -->|"edit"| A
~~~

The diagram highlights that the action-state acts as a centralized checkpoint. A user cannot jump straight from the form to the confirmation step merely by sending `submit`; the flow must execute the action and receive `allowed` before entering `reviewBooking`.

## 5. Distinguishing Business Outcomes from Technical Errors

Not every situation where an action cannot proceed means the same thing. Separate normal business outcomes from execution errors.

| Situation | Appropriate Representation | Handling Approach |
|---|---|---|
| Booking meets policy | Event `allowed` | Proceed to confirmation step |
| Booking fails policy | Event `blocked` | Display reason or appropriate guidance |
| Missing object or invalid data | Event `invalid` | Return to entry or fix data |
| Business service unreachable | Appropriate exception | Route to technical error branch or exception handler |
| Unexpected programming bug | Exception | Log and hand over to application error handler |

A business rejection is not necessarily an exception. For example, a customer not meeting booking criteria is a normal outcome of checking policy. The action should return `blocked` so the flow routes to an explanatory screen.

Conversely, if the policy service cannot reach the database, that is a technical error. Never turn every exception into `blocked`, because users would be misled into thinking their request violated business policy when the system never actually checked it.

For anticipated exceptions, a flow can declare an appropriate exception transition:

~~~xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityAction.check(flowScope.booking)" />

    <transition on="allowed" to="reviewBooking" />
    <transition on="blocked" to="notEligible" />
    <transition on="invalid" to="inputProblem" />
    <transition
        on-exception="com.example.ServiceUnavailableException"
        to="serviceUnavailable" />
</action-state>
~~~

The `serviceUnavailable` state must be defined in the flow—typically a `view-state` displaying a message and advising the user to retry later. Only declare exception types that this flow genuinely intends to handle. Unexpected failures should still be caught by the application's general error-handling mechanism.

If an action intentionally catches a recoverable exception and wants to return an outcome to the flow, translate that exception into a clearly meaningful event such as `temporarilyUnavailable`. Never catch all exceptions and return one generic event, as that hides root causes and complicates debugging.

## 6. When to Use `action-state` vs. `decision-state`?

Both `action-state` and `decision-state` can branch a flow down multiple paths, yet they address two different needs.

- Use **action-state** when you need to execute an action: call a service, check policy through a domain component, look up data, or run a processing step and receive an outcome event.
- Use **decision-state** when you only need to evaluate a condition already present in the flow context to pick the next branch.

Example of `decision-state`:

~~~xml
<decision-state id="routeByAmount">
    <if test="flowScope.booking.total <= 1000"
        then="automaticReview"
        else="manualReview" />
</decision-state>
~~~

`decision-state` evaluates a conditional expression and picks a state based on the result. It fits simple, readable conditions that do not require invoking a separate business action.

If the condition needs to query multiple data sources, apply complex policies, or record verification results, encapsulate the logic inside a service/action and use an `action-state`. Do not cram a long expression into `test` solely to avoid creating an action.

| Criterion | `action-state` | `decision-state` |
|---|---|---|
| Purpose | Execute an action and receive an outcome event | Evaluate a condition to pick a branch |
| Inputs | Flow data and invoked services | Conditional expression |
| Output | Event ID such as `allowed`, `blocked` | `then` or `else` branch |
| Example | Check booking policy via a service | Compare total amount against an existing threshold |

## 7. Action Results Do Not Replace Validation and Authorization

An `action-state` orchestrates business outcomes inside a flow. Still, each kind of check belongs in its proper layer.

**Form data validation** verifies that user-submitted values have valid formats and meet field constraints—for example, age must be a valid number or end date cannot precede start date. Validation is normally tied to `view-state` binding and submission.

**Business rule checks** determine whether the request is permitted to proceed under current policies—for instance, whether the booking falls within the open window or the account has sufficient quota. This belongs in an `action-state` when calling a service and returning an outcome to select a transition.

**Access control (authorization)** determines whether the current user has permission to perform the operation or access the resource. Never treat an `allowed` event as proof of authentication or data authorization. Business services and security layers must still enforce permissions at the proper boundaries, even if a user invokes endpoints outside the flow or replays an older request.

Separating these three layers keeps the flow clear: `view-state` collects input, validation checks data shape, `action-state` evaluates business eligibility, and the security layer enforces access control.

## 8. Managing Data and Action Side Effects

An action can read from flow scope, call services, and write results back into the context. For instance, it can store a rejection reason for the `notEligible` view to display:

~~~java
public Event check(RequestContext context) {
    Booking booking =
        (Booking) context.getFlowScope().get("booking");

    if (booking == null) {
        context.getFlowScope().put(
            "eligibilityMessage",
            "Booking details could not be found."
        );
        return new Event(this, "invalid");
    }

    EligibilityResult result = bookingPolicy.evaluate(booking);

    context.getFlowScope().put(
        "eligibilityMessage",
        result.getMessage()
    );

    return result.isAllowed()
        ? new Event(this, "allowed")
        : new Event(this, "blocked");
}
~~~

This example illustrates using `RequestContext` to access flow scope. When implementing the `Action` interface, `execute` receives the context directly. When invoking a bean method via an EL expression, match the method signature to the arguments passed by the flow.

Data needed across the multi-step journey is typically placed in flow scope. Data needed for a single request belongs in request scope. Avoid storing huge objects or sensitive information in scope solely because an action reads them; keep only necessary data and follow the application's data protection policies.

If an action only reads and evaluates policy, re-running it is generally low-risk. If an action causes side effects—such as reserving inventory, charging money, sending notifications, or creating orders—consider double clicks, page refreshes, and replayed requests. Use business-layer transactions and duplicate-prevention mechanisms such as unique request keys or idempotent operations. Flow execution alone does not guarantee a business side effect runs only once.

## 9. Testing Outcomes and Transitions

Test both the standalone action and the integrated flow. Action tests verify each business scenario returns the right event ID. Flow tests verify each event leads to the right state.

For `EligibilityAction`, minimum test cases include:

| Input Data | Expected Action Result |
|---|---|
| Booking satisfies policy | Event `allowed` |
| Booking violates policy | Event `blocked` |
| Booking object is `null` | Event `invalid` |
| Policy service throws anticipated service error | Well-defined exception or error event |

At the flow level, verify these paths:

1. Submit `submit` from `bookingForm`; action returns `allowed`; flow must reach `reviewBooking`.
2. Submit `submit`; action returns `blocked`; flow must reach `notEligible`.
3. Submit `submit`; action returns `invalid`; flow must reach `inputProblem`.
4. Action throws the declared service exception; flow must reach the corresponding error-handling state.
5. From the rejection screen, event `edit` returns the user to the form per the defined transition.

In flow tests, assert the current state after each event rather than merely confirming the action was called. The goal is proving that business outcomes genuinely drive navigation.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Event ID returned by action does not match `on` | Flow cannot find a matching transition | Align event ID lists between Java and flow XML |
| Handling only the happy path | Rejections or invalid data lack clear routes | Declare transitions for every expected business outcome |
| Using exceptions for every rejection case | Logs fill with false errors and flow becomes hard to follow | Return events for normal business outcomes |
| Catching all exceptions and returning `blocked` | Hides system failures; users see misleading policy messages | Separate business rejections from technical failures |
| Putting entire policies inside EL expressions | Flow XML becomes hard to read and test | Encapsulate rules in services/actions |
| Treating the `allowed` event as a security check | Authorization gaps if services are invoked via another path | Enforce authentication and authorization at security/business layers |
| Action with side effects lacks duplicate protection | Refresh or request replay triggers repeated operations | Use transactions and idempotency at the business layer |

When a state fails to transition, check in order: was the action actually called, did it return a valid `Event`, what was the event ID, does a transition have a matching `on`, and is the target state defined? If the action threw an exception, inspect the exception type and error path.

## 11. Practice: Blocking an Ineligible Request

Create a booking-check flow with three outcomes: `allowed`, `blocked`, and `invalid`.

1. Declare a `booking` object in flow scope.
2. Create an `eligibilityAction` bean taking a `Booking` and returning an `Event`.
3. Declare an `action-state` `checkEligibility` with the three corresponding transitions.
4. Create `view-state`s `reviewBooking`, `notEligible`, and `inputProblem`.
5. From the form, fire the `submit` event to enter the `action-state`.
6. Test a booking that satisfies policy and confirm the flow reaches `reviewBooking`.
7. Test a booking that violates policy and confirm the flow reaches `notEligible`.
8. Test a missing object (`null`) and confirm the flow reaches `inputProblem`.
9. Temporarily change the action's event ID to an undeclared value, observe the no-matching-transition error, and then restore the proper value.

After practicing, answer these questions for yourself:

- How does the `submit` event differ from the `allowed` event?
- Which component decides the transition after the action finishes?
- Why should a business rejection usually be an `Event` rather than an exception?
- When should you use `decision-state` instead of `action-state`?
- Why does an `action-state` not replace authorization checks?

## 12. Takeaways

An `action-state` lets Spring Web Flow run an action and pick a transition based on the resulting event. User events like `submit` bring the flow to the processing step; action-returned events like `allowed`, `blocked`, or `invalid` decide the next state. Every event ID needs a matching transition, and every anticipated business outcome needs a clear route.

Use `action-state` when you need to invoke a service or perform a business step that yields an outcome. Use `decision-state` for simple branching conditions already present in context. Keep business outcomes separate from technical exceptions, keep validation and authorization in their proper layers, and test both returned events and destination states. This structure keeps multi-step journeys in **SPRING_WEB_FLOW** clear, testable, and resilient when a step is not allowed to proceed.
