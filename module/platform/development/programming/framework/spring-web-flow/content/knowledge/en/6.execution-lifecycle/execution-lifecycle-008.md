# Transition Actions and State Exit Conditions

In the **SPRING_WEB_FLOW** module, we use states, events, transitions, and subflows to model a multi-step web journey. When a state receives an event, Spring Web Flow must decide whether to leave the current state, which state to move to next, and what work to perform during the transition. This lesson focuses on three areas that are often conflated: actions attached to transitions, state lifecycle actions, and conditions governing the next branch.

## 1. Events, Transitions, and Exiting a State

A state describes the current step of a flow—such as a `view-state` displaying a form, an `action-state` executing an operation, a `decision-state` branching, or a `subflow-state` invoking a child flow. When a user submits a form, clicks a button, or a child flow completes, the flow receives an **event**. Transitions define which events are accepted and which target state becomes active.

Example:

```xml
<view-state id="editBooking" view="booking/edit">
    <transition on="submit" to="reviewBooking" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

`on="submit"` matches an event with code `submit`; `to` is the target state's ID. In a Spring Web Flow form, a submit button can emit the corresponding event using a name like `name="_eventId_submit"`. Event codes must stay consistent between the UI and the flow definition. Without a matching transition, the flow cannot guess a target state; define all events the UI can submit and handle invalid cases cleanly.

A transition is taken only when an event matches its criteria and associated binding/validation steps complete. Therefore, distinguish:

- **Event matching** answers: which event did the user or subflow just signal?
- **Binding** moves submitted data into the flow's model.
- **Validation** verifies whether the data is valid to continue.
- **Transition action** performs work tied to the chosen transition branch.
- **State exit/entry action** performs work tied to the lifecycle of the source or target state.

## 2. Actions at Lifecycle Points

Spring Web Flow lets you declare actions at multiple points. Choosing the right point prevents running an operation too many times or on an unrelated branch.

| Location | When it runs | Suitable work |
|---|---|---|
| `<on-entry>` | When the state is entered | Initialize step data, fetch display data, acquire a short-lived edit lock |
| `<on-render>` | Each time the `view-state` renders | Prepare presentation data that must refresh on render |
| `<on-exit>` | When the flow actually leaves the state | Release state-bound resources, close editing sessions, record step completion time |
| Action inside `<transition>` | When that specific transition runs | Record submission, log branch trail, prepare data for the next step |

Example of state actions:

```xml
<view-state id="editBooking" view="booking/edit">
    <on-entry>
        <evaluate expression="bookingFlowAction.acquireEditLock(flowScope.booking.id)" />
    </on-entry>

    <on-exit>
        <evaluate expression="bookingFlowAction.releaseEditLock(flowScope.booking.id)" />
    </on-exit>
</view-state>
```

`on-entry` runs when the user enters the edit screen. `on-exit` runs when they leave this state through an accepted transition. Because `on-exit` belongs to the state, it applies to every exit path from `editBooking`, such as submitting for review or canceling. It is the appropriate place for shared state cleanup.

`on-render` can run multiple times when the same view re-renders, such as after a validation failure. Never place payments, order creation, notifications, or non-idempotent business writes here. For side effects that must happen only once when the user chooses a specific branch, put them on that transition or in a business service invoked from the transition.

## 3. Attaching Actions to Transitions

An action inside `<transition>` belongs strictly to that transition. When event `submit` takes the submission branch, the submission-recording action runs; when `cancel` takes the cancellation branch, the cancellation-recording action runs. One action does not get triggered for the other merely because both sit in the same state.

```xml
<view-state id="editBooking" view="booking/edit">
    <transition on="submit" to="routeBooking" bind="true" validate="true">
        <evaluate expression="bookingFlowAction.recordSubmission(flowScope.booking.id)" />
    </transition>

    <transition on="cancel" to="cancelled">
        <evaluate expression="bookingFlowAction.recordCancellation(flowScope.booking.id)" />
    </transition>
</view-state>
```

In this example, `bind="true"` requires binding form data for the submit transition; `validate="true"` requires validating data before continuing. When data is invalid, the flow keeps the user on the current view to display errors. The transition has not completed, so do not treat a submit-branch action as a replacement for form validation.

A transition action typically calls a Spring bean via expression. The bean can coordinate with services to carry out business logic, while domain rule checks, data updates, and transaction management belong in the service. The flow defines when calls occur and where navigation goes; the service ensures business operations remain accurate and consistent.

An action can return a result needed in the next state. Assign the result to a scope with an appropriate lifetime:

```xml
<transition on="submit" to="reviewBooking" bind="true" validate="true">
    <evaluate expression="bookingFlowAction.createQuote(flowScope.booking)"
              result="flowScope.quote" />
</transition>
```

Here, `quote` must survive after leaving the `view-state`, so it is stored in `flowScope`. If data serves only a single view, consider `viewScope`; data in that scope is tied to the current `view-state` and should not be treated as durable after leaving the state.

## 4. State Exit Conditions: Events, Validation, and Business Decisions

Not every condition should be expressed with the same mechanism. Choose based on the question the flow needs to answer.

### 4.1. Choosing a Transition by Event

If the user has explicit actions like `submit`, `cancel`, or `back`, declare matching transitions with `on`. This is the natural choice for user-driven navigation:

```xml
<view-state id="confirmBooking" view="booking/confirm">
    <transition on="confirm" to="completeBooking" />
    <transition on="back" to="editBooking" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

### 4.2. Using Binding and Validation to Block Invalid Data

For forms, `bind` and `validate` on transitions control populating the model and validating before the flow advances. For example, `submit` can require both:

```xml
<transition on="submit" to="reviewBooking" bind="true" validate="true">
    <evaluate expression="bookingFlowAction.prepareReview(flowScope.booking)" />
</transition>
```

When validation finds errors, display messages through Spring Web Flow's messaging mechanism and stay in the state for the user to fix. Never use `on-exit` as a validity gate: `on-exit` describes cleanup when a state exits, not the condition granting permission to exit.

### 4.3. Using `decision-state` for Boolean Conditions

When branching depends on data or business rules, use `decision-state` and `<if>`. The condition is evaluated when the flow enters the `decision-state`:

```xml
<decision-state id="routeBooking">
    <if test="flowScope.booking.total >= 10000000"
        then="manualReview"
        else="confirmBooking" />
</decision-state>
```

This example routes bookings whose total meets or exceeds the threshold to `manualReview`; others go to `confirmBooking`. Conditions should rely on already-bound, validated data. When rules are complex, invoke a service first to compute a result and test that result in the `decision-state`, rather than cramming full rules into EL expressions.

### 4.4. Using `action-state` When an Action Returns an Event

If deciding the branch requires running an operation—such as checking inventory—and routing based on its outcome, use `action-state`. The action returns an event whose ID matches the transitions:

```xml
<action-state id="checkAvailability">
    <evaluate expression="availabilityAction.check(flowScope.booking)" />
    <transition on="available" to="reviewBooking" />
    <transition on="soldOut" to="editBooking" />
</action-state>
```

Simplified Java example for the action:

```java
import org.springframework.webflow.execution.Event;

public class AvailabilityAction {
    private final BookingService bookingService;

    public AvailabilityAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event check(Booking booking) {
        String eventId = bookingService.isAvailable(booking)
                ? "available"
                : "soldOut";
        return new Event(this, eventId);
    }
}
```

The event name returned by the action must match the `on` attributes of the `action-state`'s transitions. If the action can also return results like `serviceUnavailable`, define how to handle that outcome or handle exceptions at the appropriate layer; never leave an unhandled outcome to crash the flow with an obscure error.

## 5. Combining Mechanisms in One Journey

The flow snippet below combines state actions, transition actions, and a `decision-state`. Assume `flowScope.booking` was initialized in an earlier step and the beans are registered in the Spring context.

```xml
<view-state id="editBooking" view="booking/edit">
    <on-entry>
        <evaluate expression="bookingFlowAction.acquireEditLock(flowScope.booking.id)" />
    </on-entry>

    <transition on="submit" to="routeBooking" bind="true" validate="true">
        <evaluate expression="bookingFlowAction.recordSubmission(flowScope.booking.id)" />
    </transition>

    <transition on="cancel" to="cancelled">
        <evaluate expression="bookingFlowAction.recordCancellation(flowScope.booking.id)" />
    </transition>

    <on-exit>
        <evaluate expression="bookingFlowAction.releaseEditLock(flowScope.booking.id)" />
    </on-exit>
</view-state>

<decision-state id="routeBooking">
    <if test="flowScope.booking.total >= 10000000"
        then="manualReview"
        else="confirmBooking" />
</decision-state>

<view-state id="manualReview" view="booking/manual-review" />
<view-state id="confirmBooking" view="booking/confirm" />
<end-state id="cancelled" />
```

When the user submits the form, Web Flow binds and validates per the transition configuration. If valid, the `submit` branch is chosen; the submission action runs and the source state's `on-exit` action executes during the transition. After leaving `editBooking`, the flow enters `routeBooking`, evaluates the total amount, and selects the target state. On the `cancel` branch, the cancellation action runs and `on-exit` still releases the lock because it is also an exit from `editBooking`.

Crucially, `releaseEditLock` is shared work of the source state, whereas `recordSubmission` and `recordCancellation` are branch-specific work. If only one branch needs a side effect, place the action on that branch's transition. If every exit path from a state must clean up the same resource, place that work in `on-exit`.

## 6. Choosing Scopes for Data Used by Actions

Actions can read or write data in the scopes provided by Spring Web Flow. Choose a scope based on how long the data must live:

| Scope | Typical lifetime | Example |
|---|---|---|
| `requestScope` | Within a single request | Temporary value used only while processing one submit |
| `viewScope` | Lifetime of the current `view-state` | Filters or UI state of one screen |
| `flowScope` | Throughout one flow execution | Booking being edited, data needed across multiple states |
| `conversationScope` | Within the conversation containing the flow, shareable across subflows | Data that must span a multi-flow journey |
| `flashScope` | Temporary data carried forward to the next render | Status message after completing an operation |

For example, the booking is needed on the edit, decision, and confirmation screens, so `flowScope` fits. Screen-only UI state belongs in `viewScope`. Avoid storing large object graphs or sensitive data in session/conversation scope merely to keep them longer; store identifiers and reload data from services when appropriate. Upon leaving a state, `viewScope` ends with that view's lifecycle; therefore, an `on-exit` action should read data from scopes that remain valid during cleanup.

## 7. Error Handling and Safe Side Effects

Flow actions can call databases or external services. Design them so failures do not leave the journey in an unrecoverable state:

1. **Validate before side effects.** Check form data and business rules before creating transactions, reserving inventory, or charging payments.
2. **Keep transactions in business services.** A flow action should call a service operation with clear transaction boundaries instead of splitting data updates across multiple XML actions.
3. **Design operations to be safe on replay.** Users can resend requests, refresh pages, or restore flows. Operations such as creating orders, reserving slots, and sending notifications require idempotency keys or duplicate-handling safeguards.
4. **Clean up defensively.** `on-exit` actions should release only the acquired resource, tolerate already-expired or already-released resources, and not depend on a single transition path.
5. **Handle exceptions intentionally.** Log sufficient context, map business errors to appropriate states or messages, and preserve user data needed to retry. Never expose stack traces or internal details to users.

In particular, never assume declaring a transition guarantees its action always succeeds. An action can throw an exception or a service can fail. For irreversible operations, guarantee consistency in the business layer and plan how the flow recovers after an error.

## 8. Testing Transitions and State Exits

Tests should verify both the target state and which actions actually ran. Checking only the final page can miss cleanup bugs or side effects triggered on the wrong branch.

- **Valid submit:** fire `submit`, verify data bound, validation passed, submission action ran, and flow reached the next branch.
- **Validation failure:** submit invalid data, verify flow remains on the current `view-state`, error messages appear, and the success transition action did not run.
- **Cancel:** fire `cancel`, verify cancellation action ran, source state exited, and resources were released.
- **Both decision branches:** test values below and above the threshold to ensure both `then` and `else` route to the right state.
- **`action-state` outcomes:** stub the action to return every declared event and verify the matching transition runs; test service failures too.
- **Lifecycle ordering:** use mocks or event recorders to verify entry, exit, and transition actions execute in the right order; confirm `on-exit` does not run when validation keeps the user in the current state.
- **Duplicate submits:** replay an event or simulate duplicate requests to verify side effects do not create duplicate records, orders, or notifications.

You can use Spring Web Flow's testing support to launch flows, send events via `MockExternalContext`, replace business beans with mocks, and inspect current state and scoped data. For Spring MVC integration, add real HTTP request tests to confirm forms emit the expected event IDs and flow executions resume properly.

## 9. Common Design Mistakes

| Error-prone practice | Consequence | Fix |
|---|---|---|
| Putting all side effects in `on-entry` | Re-entering the state may re-run the operation | Keep `on-entry` for setup/loading; move branch-specific side effects to matching transitions |
| Using `on-render` to save or create transactions | Re-rendering after validation may repeat operations | Keep `on-render` display-only; put mutations in controlled actions/services |
| Using `on-exit` to decide if the user may leave | Cleanup gets mixed with navigation guards | Use validation, `decision-state`, or `action-state` before reaching target states |
| Putting long domain rules in EL | Hard to test and reuse | Move rules into services; let the flow branch on outcomes |
| Using `viewScope` for data needed in the next state | Data vanishes when the `view-state` exits | Move persistent step data to `flowScope` or an appropriate scope |
| Omitting transitions for an event/action result | Flow fails with an unhandled-event error | Enumerate possible events and test every outcome |

## 10. Process for Choosing the Right Mechanism

When designing a state, answer these questions in order:

1. Which events can the user or child flow emit? Declare transitions for each event with `on`.
2. Does submitted data need binding and validation? Configure `bind` and `validate` on the respective transition.
3. Does the work belong to a single branch or every state exit? Put branch-specific work in transition actions, and shared cleanup in `on-exit`.
4. Should the flow branch on a boolean expression or an action's outcome? Use `decision-state` for conditions, and `action-state` for actions returning events.
5. How long must the data survive? Pick `viewScope`, `flowScope`, or another scope matching actual lifetime.
6. If an action fails or a request is replayed, can the flow recover safely? Check exception paths, transactions, and idempotency.

When these answers are clearly reflected in the flow definition, transitions form readable boundaries between steps. State actions manage step lifecycles, transition actions handle branch-specific tasks, and decision/action states express business rules so the journey stays on track.
