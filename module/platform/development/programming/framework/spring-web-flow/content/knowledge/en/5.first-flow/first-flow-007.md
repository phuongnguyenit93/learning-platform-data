# Adding End-States for Success and Cancellation Outcomes

A booking flow typically has two clear ways to end: the user confirms and completes the booking, or the user cancels the journey. With only `view-state`s and transitions moving back and forth between screens, the flow still lacks formal endpoints. **`<end-state>`** adds those endpoints and names the outcome returned by the flow.

In Spring Web Flow, each `end-state` represents a **flow outcome**. When a transition takes the flow to an end-state, the flow execution terminates and the outcome is returned using the end-state's ID. Therefore, we can declare two end-states, `bookingConfirmed` and `bookingCancelled`, so the caller knows whether the journey completed or was cancelled.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the role of `<end-state>` in the flow lifecycle.
2. Distinguish `view-state`, `transition`, and `end-state`.
3. Declare two end-states for success and cancellation outcomes.
4. Connect transitions from view-states to the right end-states.
5. Understand how an end-state's ID becomes the returned outcome name.
6. Emit events from forms using `_eventId_*` parameters.
7. Allow users to cancel even when form data is invalid.
8. Distinguish the flow reaching a success outcome from the service actually completing the business operation.
9. Test both termination paths as well as paths returning to earlier screens.

## 2. Reviewing the three core elements

A simple XML flow is normally built from three elements:

| Element | Role | Example |
| --- | --- | --- |
| `<view-state>` | A step that renders a view and waits for an event | `enterBookingDetails` |
| `<transition>` | Handles an event and moves to another state | `on="submit" to="reviewBooking"` |
| `<end-state>` | Ends the flow and returns an outcome | `bookingConfirmed` |

`view-state` describes the step the user is performing. `transition` describes the action or event that advances the flow. `end-state` marks the point where the flow goes no further.

```mermaid
flowchart TD
    A["enterBookingDetails"] -->|"submit"| B["reviewBooking"]
    A -->|"cancel"| C["bookingCancelled"]
    B -->|"revise"| A
    B -->|"confirm"| D["bookingConfirmed"]
    B -->|"cancel"| C
    C(["End-state: outcome bookingCancelled"])
    D(["End-state: outcome bookingConfirmed"])
```

In the diagram, rectangular states are journey steps. The two terminal nodes are two distinct outcomes. Once the flow enters an end-state, that flow execution is finished.

## 3. End-state defines a flow outcome

Minimal syntax:

```xml
<end-state id="bookingConfirmed" />
<end-state id="bookingCancelled" />
```

The `id` attribute serves two roles:

- It is the identifier of the end-state inside the flow definition.
- It is the outcome name returned when the flow terminates at that end-state.

Example:

| End-state ID | Business meaning | Returned outcome |
| --- | --- | --- |
| `bookingConfirmed` | The user confirmed the booking | `bookingConfirmed` |
| `bookingCancelled` | The user cancelled the booking | `bookingCancelled` |

An outcome name is a meaningful business string. Callers can use that name to decide where to navigate next, show a notification, or handle the result when the flow is invoked as a subflow.

### 3.1. End-state is an endpoint, not a screen

`<end-state>` is not the same as `<view-state>`. A view-state displays a view to the user; an end-state ends the flow and returns an outcome. Simply declaring:

```xml
<end-state id="bookingConfirmed" />
```

does not automatically make the browser display a page titled "Booking Successful". The application must handle the outcome at the flow-calling layer, or show a confirmation view-state before transitioning to the end-state.

### 3.2. End-state has no outgoing transitions

An end-state is a final state of the flow. Do not declare transitions like `<transition on="back" .../>` inside an end-state to continue the journey. If the user needs to go back and edit, place a `revise` transition on the view-state prior to termination.

## 4. Adding success and cancellation end-states to the first flow

The example below models a two-screen booking journey: entering details and reviewing. The user can go back to edit, confirm, or cancel.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterBookingDetails">
        <transition on="submit" to="reviewBooking" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <view-state id="reviewBooking">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="revise" to="enterBookingDetails" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
```

This is a minimal navigation flow. Two view-states are declared first; the first state in the flow definition is the start point, so the user enters `enterBookingDetails` first. The two end-states are declared at the bottom and referenced via the `to` attribute of transitions.

When the `view` attribute is omitted, Web Flow defaults to using the view-state's ID as the view ID relative to the flow directory. For instance, `enterBookingDetails` typically maps to a correspondingly named template in the flow's view directory. The application still must supply those templates and configure a matching view resolver.

## 5. Walking through the flow path by path

### 5.1. Success path

1. The flow begins at `enterBookingDetails`.
2. The user enters details and emits the `submit` event.
3. The transition `submit → reviewBooking` moves the flow to the review screen.
4. The user verifies details and emits the `confirm` event.
5. The transition `confirm → bookingConfirmed` takes the flow to the success end-state.
6. The flow execution ends and the returned outcome is `bookingConfirmed`.

### 5.2. Cancellation path from the first screen

1. The flow is in `enterBookingDetails`.
2. The user chooses Cancel and emits the `cancel` event.
3. The transition `cancel → bookingCancelled` is selected.
4. The flow ends with outcome `bookingCancelled`.

### 5.3. Cancellation path from the review screen

1. The flow is in `reviewBooking`.
2. The user chooses Cancel.
3. The transition `cancel → bookingCancelled` is selected.
4. The flow ends with the same outcome `bookingCancelled`.

### 5.4. Back-to-edit path

If the user is not ready to confirm, they emit the `revise` event. The transition takes the flow back to `enterBookingDetails`. This is still an active flow; no end-state has been reached.

## 6. View events must match transitions

The event name in `on` must match the event emitted by the view. With Spring MVC, an HTML button can send an event by naming its parameter according to the `_eventId_<eventId>` pattern.

Example with a Thymeleaf template:

```html
<form method="post" th:action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_submit">
        Submit Details
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

On the review screen:

```html
<form method="post" th:action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_confirm">
        Confirm Booking
    </button>

    <button type="submit" name="_eventId_revise">
        Edit
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

`flowExecutionUrl` is the current execution's URL supplied to the view by Web Flow. The expression syntax in the example is Thymeleaf; with JSP or JSF, URL binding and event emission follow the respective view technology.

| Button parameter name | Sent event ID | Matching transition |
| --- | --- | --- |
| `_eventId_submit` | `submit` | `on="submit"` |
| `_eventId_confirm` | `confirm` | `on="confirm"` |
| `_eventId_revise` | `revise` | `on="revise"` |
| `_eventId_cancel` | `cancel` | `on="cancel"` |

If the view sends `_eventId_cancel` while the flow only declares `on="abort"`, the cancel transition will not match. When troubleshooting, compare the event ID in the request against each `on` attribute.

## 7. Cancelling a form when data is invalid

Suppose `enterBookingDetails` has a model and the user enters a check-in date in an invalid format. When they click Cancel, we usually want to leave the flow immediately rather than forcing the user to fix the data first.

You can configure the cancel transition to skip binding and validation:

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="submit" to="reviewBooking" />

    <transition on="cancel"
                to="bookingCancelled"
                bind="false"
                validate="false" />
</view-state>
```

Meaning of the two attributes:

- `bind="false"`: skip binding the model from request data for this transition.
- `validate="false"`: skip running model validation for this transition.

As a result, the user can cancel even when the form currently has input errors. The `submit` transition keeps default binding/validation so data must be valid before advancing to the review step.

Apply this setting only to cancellation or similar actions that do not need form data. For confirmation or save transitions, keep binding and validation enabled as business rules require.

## 8. Distinguishing a success outcome from successful business persistence

In the minimal flow in Section 4, the `confirm` transition goes straight to `bookingConfirmed`. That is an example for learning how to end a flow; it does not prove booking data was saved to a database.

In a real application, the business operation must run before reaching the success end-state. You can add an `action-state`:

The XML snippet below is a **variant** of the flow in Section 4: replace the `confirm` transition going straight to `bookingConfirmed` with a transition to `confirmBooking`. Do not keep both transitions for the same `confirm` event inside the same `view-state`.

```xml
<view-state id="reviewBooking">
    <transition on="confirm" to="confirmBooking" />
    <transition on="revise" to="enterBookingDetails" />
    <transition on="cancel" to="bookingCancelled" />
</view-state>

<action-state id="confirmBooking">
    <evaluate expression="bookingAction.confirm(booking)" />
    <transition on="success" to="bookingConfirmed" />
    <transition on="unavailable" to="bookingUnavailable" />
</action-state>

<end-state id="bookingConfirmed" />
<end-state id="bookingUnavailable" />
<end-state id="bookingCancelled" />
```

The action is invoked at `confirmBooking`. The action result selects the next transition. For example, a POJO action can return an event string:

```java
public String confirm(Booking booking) {
    try {
        bookingService.confirm(booking);
        return "success";
    } catch (RoomNotAvailableException ex) {
        return "unavailable";
    }
}
```

Spring Web Flow maps the returned string value to an event ID. Thus `success` matches `on="success"` and `unavailable` matches `on="unavailable"`.

Key points to remember:

- `bookingConfirmed` is the final outcome of the flow.
- `success` is the outcome event of the action.
- These two names can differ and serve two different levels of control.

Only when the action confirms the business operation succeeded does the flow move to the `bookingConfirmed` end-state. If the action returns `unavailable`, the flow ends with outcome `bookingUnavailable` or can route to a view-state allowing retry.

## 9. End-state does not create a result page automatically

A top-level flow ending at `bookingConfirmed` returns its outcome to the flow-handling layer. If you want the user to see a confirmation page, two design patterns are common:

**Approach 1: end the flow and redirect at the flow-calling layer.** A custom `FlowHandler` or application navigation configuration uses the outcome to send the user to a booking details page.

**Approach 2: display a final view-state before terminating.** For example:

```xml
<view-state id="showBookingConfirmation">
    <transition on="finish" to="bookingConfirmed" />
</view-state>

<end-state id="bookingConfirmed" />
```

Once the booking action succeeds, the flow can go to `showBookingConfirmation`. The user reads the details and clicks Finish; only then does the `finish` event move the flow to the end-state. This works well when you want the confirmation screen inside the flow journey itself.

Never name a `view-state` `bookingConfirmed` while also declaring `<end-state id="bookingConfirmed"/>` in the same flow. State IDs must be unique within a flow definition.

## 10. Flow outcomes when invoked as a subflow

When a flow is a top-level flow, its outcome is returned to the flow/MVC handler layer. When a flow is called as a subflow, the child flow's outcome becomes an event handled by the parent flow at `subflow-state`.

Parent flow example:

```xml
<subflow-state id="bookHotel" subflow="booking">
    <transition on="bookingConfirmed" to="showReceipt" />
    <transition on="bookingCancelled" to="chooseHotel" />
</subflow-state>
```

The child flow terminates at `bookingConfirmed` or `bookingCancelled`; the parent flow chooses the transition with the matching event name. This allows the parent flow to decide how to proceed based on the child flow's outcome.

At the introductory level, remember that an end-state ID is an outcome recognizable by the caller. Passing extra data such as `bookingId` belongs to output mapping covered separately.

## 11. Naming outcomes meaningfully

An end-state ID is part of the flow's contract. Name it after the business outcome:

| Recommended name | Reason |
| --- | --- |
| `bookingConfirmed` | Clearly states the booking was confirmed |
| `bookingCancelled` | Clearly states the user cancelled |
| `paymentDeclined` | Clearly states payment was declined |
| `applicationSubmitted` | Clearly states the application was submitted |

Avoid overly generic names like `end`, `finish2`, or `done` if callers need to distinguish multiple results. When a flow has multiple terminal branches, outcome IDs should be clear enough that callers do not have to infer what happened from earlier state.

Every state ID in a flow must be unique. Never reuse the same ID for two end-states or for an end-state and a view-state.

## 12. Common mistakes

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Flow fails to start | First state references a non-existent view or wrong view config | Check view ID and view resolver |
| Clicking Confirm does not finish | Missing `on="confirm"` transition or wrong target | Check event ID and `to` |
| Transition points to missing end-state | Typo in `to` ID | Compare `to` with the end-state's `id` |
| Cancel does not work | View sends an event other than `cancel` | Check the `_eventId_cancel` parameter |
| Clicking Cancel still shows validation errors | Cancel transition still binds/validates the model | Use `bind="false" validate="false"` if appropriate |
| Flow finishes without showing a success page | Confusing `end-state` with `view-state` | Redirect in caller or add a confirmation `view-state` |
| Returned outcome is unexpected | Flow terminated at a different end-state | Trace the actual transition path |
| Flow reports success without saving data | Transition jumped straight to end-state before calling service | Insert an `action-state` and enter success end-state only when action succeeds |
| Action returns event not matching transition | POJO return value differs from `on` string | Verify return value → event ID mapping |
| Cannot go back to input screen | Missing `revise` transition | Add a transition back to the earlier `view-state` |

## 13. Testing both termination outcomes

Spring Web Flow provides `AbstractXmlFlowExecutionTests` for testing XML flows. For this lesson, the key assertions are:

- `assertCurrentStateEquals(...)`: verifies the flow is in the expected state.
- `assertFlowExecutionEnded()`: verifies the flow has terminated.
- `assertFlowExecutionOutcomeEquals(...)`: verifies the returned outcome.

### 13.1. Minimal test setup

```java
public class BookingFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
                "src/main/webapp/WEB-INF/flows/booking/booking.xml");
    }
}
```

The path is an example; replace it with the actual location of the flow XML in your application. If the flow calls external beans, register stubs/mocks in `configureFlowBuilderContext` so tests do not depend on real services.

### 13.2. Testing the success outcome

```java
public void testConfirmEndsWithBookingConfirmed() {
    setCurrentState("reviewBooking");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("confirm");
    resumeFlow(context);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("bookingConfirmed");
}
```

This test assumes the `confirm` transition goes straight to the end-state. If the flow includes an `action-state`, register the action bean and test the action's result events as well.

### 13.3. Testing cancellation from the first screen

```java
public void testCancelFromBookingDetails() {
    setCurrentState("enterBookingDetails");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("cancel");
    resumeFlow(context);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("bookingCancelled");
}
```

### 13.4. Testing cancellation from the review screen

```java
public void testCancelFromReview() {
    setCurrentState("reviewBooking");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("cancel");
    resumeFlow(context);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("bookingCancelled");
}
```

Beyond those three cases, also test the `revise` event to verify the flow returns to `enterBookingDetails` and has not ended.

### 13.5. Test matrix

| Initial state | Event | Expected state / outcome |
| --- | --- | --- |
| `enterBookingDetails` | `submit` | `reviewBooking` |
| `enterBookingDetails` | `cancel` | Ends with `bookingCancelled` |
| `reviewBooking` | `confirm` | Ends with `bookingConfirmed` |
| `reviewBooking` | `revise` | `enterBookingDetails` |
| `reviewBooking` | `cancel` | Ends with `bookingCancelled` |
| `confirmBooking` | Action returns `success` | Ends with `bookingConfirmed` |
| `confirmBooking` | Action returns `unavailable` | Declared error outcome or view |

## 14. Hands-on exercise

Create a `profile-update` flow for users updating their personal profile. The flow has:

- `editProfile`: enter information.
- `reviewProfile`: review data.
- `profileUpdated`: end-state when saving succeeds.
- `profileCancelled`: end-state when the user cancels.

Requirements:

1. Set `editProfile` as the first state.
2. Event `review` transitions from `editProfile` to `reviewProfile`.
3. Event `revise` takes the user from `reviewProfile` back to `editProfile`.
4. Event `confirm` invokes a profile-saving action before transitioning to `profileUpdated`.
5. Event `cancel` from both view-states sends the flow to `profileCancelled`.
6. Configure the cancel transition on `editProfile` to skip binding/validation when the form has a model.
7. Write tests covering both outcomes and the back-to-edit path.

**Self-check questions:**

- Once the flow moves to `<end-state id="profileUpdated"/>`, does it continue processing events?
- Why is `profileUpdated` both a state ID and an outcome name?
- If a button sends `_eventId_cancel` while the transition declares `on="abort"`, what happens?
- Why should the save operation run before entering the success end-state?
- If you want the user to see a confirmation page inside the flow, which kind of state must be added?

## 15. Pre-completion checklist

- [ ] The flow has a valid first state to begin.
- [ ] Each view-state has a matching view template or valid `view` attribute.
- [ ] Separate end-states exist for success and cancellation outcomes.
- [ ] Every transition has a valid event ID and target state.
- [ ] State IDs within the flow do not collide.
- [ ] Views emit the exact event names matching `on` attributes.
- [ ] Cancel transitions are not blocked by binding/validation when immediate cancellation is required.
- [ ] Business operations actually finish before entering the success end-state.
- [ ] Callers know how to handle the flow outcomes.
- [ ] Tests verify the flow terminated and returned the expected outcome.

## 16. Takeaways

- `<end-state>` defines a flow outcome. When the flow transitions to an end-state, execution terminates and returns the outcome.
- The end-state's ID is the outcome name itself, such as `bookingConfirmed` or `bookingCancelled`.
- `view-state` renders a view and waits for events; `end-state` is not a screen displayed to the user.
- Transitions use `on` to match events and `to` to specify the target state.
- The first state declared in a flow definition is the start state unless configured otherwise.
- HTML buttons can emit events via `_eventId_<eventId>` parameters.
- For forms with a model, cancel transitions can use `bind="false"` and `validate="false"` to bypass binding/validation.
- If data must be saved before ending, use an action or `action-state` and transition to the success end-state only when the action returns a success event.
- Test both the success outcome, the cancellation outcome, and transitions back to earlier screens.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Essential Language Elements](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_essential_language_elements)
- [Spring Web Flow 3.0.2 Reference Guide — The end-state Element](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_the_end_state_element)
- [Spring Web Flow 3.0.2 Reference Guide — Signaling an Event from a View](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_signaling_an_event_from_a_view)
- [Spring Web Flow 3.0.2 Reference Guide — Suppressing Binding and Validation](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_suppressing_binding)
- [Spring Web Flow 3.0.2 Reference Guide — Action States and Action Outcome Event Mappings](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_defining_action_states)
- [Spring Web Flow 3.0.2 Reference Guide — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_testing_flows)
