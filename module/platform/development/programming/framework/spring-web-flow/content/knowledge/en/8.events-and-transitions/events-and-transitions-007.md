# Matching Criteria and Execution Criteria for Transitions in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a transition is a path from the current state to a target state. A transition must answer not only "which event can choose this path?" but also "once chosen, is it allowed to complete this path?". Those two questions correspond to **matching criteria** and **execution criteria**.

Distinguishing these two criteria makes it possible to accurately handle situations where a user sends a `confirm` event that business rules do not yet allow, a service rejects a booking, an exception needs to route to a handler screen, or any event needs to be caught for logging. This lesson in the **Events and Transitions** chapter explains how Web Flow locates transitions, how an action can block a matched transition, how to configure the XML, and how to test each branch.

## 1. Two Distinct Questions in a Transition

Suppose a booking flow has a `reviewBooking` state. When the user clicks **Confirm**, the UI fires a `confirm` event. The flow has a transition:

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="bookingConfirmed" />
</view-state>
```

Logically, two things occur:

1. **Matching:** Is the current event `confirm`? If yes, this transition becomes a candidate.
2. **Execution permission:** Do the transition's actions/execution conditions allow the operation? If yes, the flow leaves `reviewBooking` and enters `bookingConfirmed`; if not, the transition rolls back and the flow stays in the source state.

```mermaid
flowchart TD
    A["Current state receives an event"] --> B{"Matching criteria met?"}
    B -->|No| C["Transition is not selected"]
    B -->|Yes| D["Transition becomes a candidate"]
    D --> E["Run execution criteria / transition actions"]
    E --> F{"Execution criteria met?"}
    F -->|No| G["Rollback transition and stay in source state"]
    F -->|Yes| H["Execute transition"]
    H --> I["Enter target state"]
```

These two criteria are independent. An event can match a transition yet business logic still refuses execution. Conversely, an action guard returning `true` cannot make a transition run if the event does not match that transition.

## 2. Matching Criteria: Which Event Selects the Transition?

**Matching criteria** determine whether a transition matches the event emitted in the current state. In flow XML, the `on` attribute is the most common way to declare this.

Example:

```xml
<view-state id="editBooking" view="booking/edit">
    <transition on="continue" to="reviewBooking" />
    <transition on="cancel" to="bookingCancelled" />
</view-state>
```

If the current event ID is `continue`, the first transition matches. If the event ID is `cancel`, the second transition matches. If the event is `saveDraft` and the state has no matching transition, Web Flow does not guess a destination state.

Event IDs usually come from buttons, links, or view actions. For instance, HTML might submit `_eventId_continue` to fire the `continue` event. Event names must stay consistent across views, actions, and `on` attributes.

| Emitted Event | Transition `on` Attribute | Matches? |
| --- | --- | --- |
| `continue` | `on="continue"` | Yes |
| `cancel` | `on="continue"` | No |
| `confirm` | `on="confirm"` | Yes |
| `Confirm` | `on="confirm"` | Do not assume they are the same ID |
| `saveDraft` | `on="continue"` | No |

Treat event IDs as a contract between views/actions and the flow definition. When investigating why a transition did not run, capture the **actual event** from the request or `RequestContext.getCurrentEvent()` and compare it against `on`.

## 3. Matching Any Event with a Wildcard

Sometimes a state must handle events unrelated to normal forward navigation—for example logging, showing a general notice, or keeping the user in a safe step. A wildcard can be used:

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="bookingConfirmed" />
    <transition on="*" to="reviewBooking" />
</view-state>
```

`on="*"` is a matching criterion that matches every event ID. Wildcards are commonly used as a fallback branch when no specific event handler applies.

Never use a wildcard as an escape hatch to hide configuration bugs. If every event routes to the same state, misspelled event names may be silently treated as valid events. Use wildcards only when there is genuinely a common policy for remaining events.

If a state has both specific transitions and a wildcard, write tests to confirm specific events run as intended and the wildcard does not swallow business branches. Avoid designing transitions with overlapping matching criteria without clear selection rules.

## 4. Transitions Without an `on` Attribute

In Flow Definition Language, a transition can be configured without declaring `on`. In that case, the transition is not restricted to a particular event ID and can match regardless of which event occurs in the source state.

Illustrative example:

```xml
<view-state id="showNotice" view="notice">
    <transition to="finish" />
</view-state>
```

Use this style only when every event in that state must lead to the same outcome. For a form with multiple buttons like `continue`, `back`, and `cancel`, declare events explicitly so different user actions do not accidentally take the same path.

If the goal is a fallback transition, `on="*"` communicates intent more clearly in the flow definition. During code reviews, ask whether a transition lacking `on` truly needs to apply to every event.

## 5. Matching by Exception Using `on-exception`

A transition can also trigger when a specific exception occurs while processing a state. Use the `on-exception` attribute with the fully qualified exception class name.

For example, a customer lookup service throws `CustomerNotFoundException`:

```xml
<action-state id="lookupCustomer">
    <evaluate expression="customerService.findByPhone(flowScope.phone)"
              result="flowScope.customer" />

    <transition on-exception="com.example.customer.CustomerNotFoundException"
                to="registerCustomer" />

    <transition on="success" to="reviewCustomer" />
</action-state>
```

When the thrown exception matches the declared type, the exception transition routes the flow to `registerCustomer`. This is **matching by exception**, distinct from matching by event ID.

Points to check:

- The class name in `on-exception` must match the exact package and class being thrown.
- Inspect the actual exception in the `Caused by` chain; services may wrap the root exception inside another exception.
- Use exception branches only for scenarios with a meaningful recovery path.
- Do not turn every technical exception into a generic business screen if the app needs dedicated logging, rollback, or infrastructure error reporting.

This example illustrates exception matching only. To use flow-level exception handlers or custom handlers, configure Web Flow's dedicated exception-handling mechanism.

## 6. Global Transitions: Sharing One Matching Rule Across Many `view-state`s

If multiple `view-state`s share a `cancel` event leading to an end-state, you can declare a global transition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <global-transitions>
        <transition on="cancel" to="bookingCancelled" />
    </global-transitions>

    <view-state id="enterBooking" view="booking/enter">
        <transition on="continue" to="reviewBooking" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="revise" to="enterBooking" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
```

Global transitions apply to view-states in the flow according to Web Flow's built-in scoping rules. They avoid repeating the same matching rule across many states.

Verify that the shared event truly means the same thing across all view-states. If `cancel` on one screen must save a draft while on another screen it discards the entire booking, use distinct events or local transitions to avoid applying the wrong behavior.

## 7. Execution Criteria: Is a Matched Transition Allowed to Complete?

**Execution criteria** determine whether a matched transition is allowed to complete or must roll back. Spring Web Flow's `Transition` API distinguishes clearly between:

- `getMatchingCriteria()` returns the criteria deciding whether the transition matches an event.
- `getExecutionCriteria()` returns the criteria deciding whether a matched transition completes or rolls back.
- `matches(RequestContext)` tests whether the transition matches.
- `canExecute(RequestContext)` checks whether the transition can complete or must roll back.

If execution criteria fail, the flow does not enter the target state. For a `view-state`, the typical behavior is re-rendering the current view so the user can address messages or fix data.

In Flow XML, the usual way to control execution conditions is placing **transition actions** inside `<transition>`. An action can verify authorization, business state, or service call outcomes before the flow leaves the state.

Example:

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="bookingConfirmed">
        <evaluate expression="bookingGuard.canConfirm(booking, currentUser, messageContext)" />
    </transition>
</view-state>
```

If `canConfirm(...)` returns a permissive value, the transition completes. If the action returns a rejecting result, the flow remains in `reviewBooking`. Thus, the `confirm` event matches properly, yet confirmation is not finalized.

**Do not confuse execution criteria with an XML `if` attribute on a transition.** Standard syntax expresses matching via `on`/`on-exception`, while view-transition execution conditions are expressed through transition action results. The `<if>` element belongs to `decision-state` and selects states based on conditional expressions.

## 8. Using a Boolean to Allow or Block a Transition

A POJO method invoked inside a transition can return `boolean`:

- `true`: allows the transition to proceed.
- `false`: prevents the transition from leaving the source state.

Java example:

```java
package com.example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class BookingGuard {

    private BookingService bookingService;

    public boolean canConfirm(
            Booking booking,
            User currentUser,
            MessageContext messages) {

        if (!bookingService.isOwnedBy(booking, currentUser)) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .defaultText("You do not have permission to confirm this booking.")
                    .build());
            return false;
        }

        if (!bookingService.isStillAvailable(booking)) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .defaultText("This room was just booked by another guest.")
                    .build());
            return false;
        }

        return true;
    }
}
```

Declaration in the flow:

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="bookingConfirmed">
        <evaluate expression="bookingGuard.canConfirm(booking, currentUser, messageContext)" />
    </transition>
</view-state>
```

If the room is no longer available, the method adds an error to `MessageContext` and returns `false`. The flow does not transition to `bookingConfirmed`; the current view can display the message so the user can pick another option.

A guard should validate conditions and return a verdict. Creating the booking or charging payment belongs in a transactional service with an explicit contract. Never perform an irreversible write before knowing the transition will be permitted to complete.

## 9. Using a `String` Result to Allow or Block a Transition

For a POJO action returning `String`, Web Flow applies a result convention for transition actions. `"success"`, `"yes"`, or `"true"` permits the transition; any other string value blocks the transition.

Example:

```java
public String validateConfirmation(Booking booking) {
    if (booking.getGuestName() == null
            || booking.getGuestName().isBlank()) {
        return "missingGuest";
    }

    if (!bookingService.isStillAvailable(booking)) {
        return "unavailable";
    }

    return "success";
}
```

This snippet illustrates the allow/block convention of a **transition action**. If you want to show specific errors to the user, add messages to `MessageContext` or use a suitable action wrapper before returning the result.

Do not confuse this `String` rule with **action-state outcome mapping**. In an `action-state`, the `String` typically becomes the exact event ID used to select a transition—for instance `"unavailable"` matching `on="unavailable"`. Inside a `view-state`'s transition action, the result acts as a gate that allows or blocks the current transition.

## 10. Distinguishing `action-state` Outcomes from Transition Action Guards

The two XML snippets below look similar but mean different things:

**Case A — `action-state`:** the method returns an outcome to pick the next transition.

```xml
<action-state id="checkAvailability">
    <evaluate expression="bookingService.checkAvailability(booking)" />
    <transition on="yes" to="reviewBooking" />
    <transition on="no" to="chooseAnotherRoom" />
</action-state>
```

If the method returns `true`, Web Flow maps it to event `yes`; if it returns `false`, the event is `no`. That event is then matched against transitions in the `action-state`.

**Case B — transition action in `view-state`:** the method decides whether the current transition is allowed to finish.

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="bookingConfirmed">
        <evaluate expression="bookingGuard.canConfirm(booking)" />
    </transition>
</view-state>
```

Here, the `confirm` event has already chosen the transition. The result of `canConfirm` acts as an **execution gate**: permitting or blocking that transition.

| Criterion | `action-state` Outcome | `view-state` Transition Action |
| --- | --- | --- |
| Role | Selects a transition branch based on action outcome | Allows or blocks an already-matched transition |
| Event | Action's outcome is mapped into an event | Original event such as `confirm`, `continue` |
| Boolean | `true → yes`, `false → no` | `true` allows, `false` blocks |
| String | String becomes event ID | `success`/`yes`/`true` allows; other strings block |
| On failure | Can take an error branch if a matching transition is declared | Stays in source state / rolls back transition |

This is one of the most important distinctions when reading logs: if an `action-state` returns event `no`, look for `<transition on="no">`; if a transition action returns `false`, look for why the transition did not leave the source state.

## 11. Transition Actions Run Sequentially

A transition can contain multiple actions. Web Flow runs those actions in declaration order. If an action returns a result that blocks the transition, remaining actions do not run.

Example:

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="bookingConfirmed">
        <evaluate expression="bookingGuard.checkPermission(booking, currentUser, messageContext)" />
        <evaluate expression="bookingGuard.checkAvailability(booking, messageContext)" />
        <evaluate expression="bookingGuard.checkPrice(booking, messageContext)" />
    </transition>
</view-state>
```

This order is deliberate:

1. Check permissions first.
2. Check room availability.
3. Check pricing and final conditions.

If the permission check denies, the availability and price checks do not run. If availability fails, the price check does not run either.

Include only safely executable checks in this chain. If the first action already charged a payment or sent an external notification, a subsequent action can block the transition without automatically undoing that side effect. Critical write operations should be encapsulated in a service transaction or use a compensating mechanism.

## 12. Transitions Without a Target State Still Have Matching and Execution Criteria

A transition from a `view-state` may omit `to`. This acts as an event handler: actions execute, and then the current view re-renders or renders a fragment.

Example:

```xml
<view-state id="searchResults" view="search/results">
    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="resultsTable" />
    </transition>
</view-state>
```

The `nextPage` event still must match `on`. The pagination action must succeed for the fragment to update as intended.

If the transition action blocks execution, the state stays `searchResults` and action-driven rendering does not complete as on the success path. Therefore, when debugging Ajax events, check the event ID, action outcome, and fragment list.

## 13. Binding and Validation Are Not Matching Criteria

In a `view-state` with a model, Web Flow typically performs form binding and validation before producing an event that drives a transition. If binding fails, the view re-renders so the user can correct errors.

The `bind` and `validate` attributes on a transition adjust the binding/validation process for that event:

```xml
<view-state id="editBooking"
            view="booking/edit"
            model="booking">
    <transition on="continue"
                to="reviewBooking"
                bind="true"
                validate="true" />

    <transition on="cancel"
                to="bookingCancelled"
                bind="false" />
</view-state>
```

| Attribute | Effect | Does Not Mean |
| --- | --- | --- |
| `on` | Selects transition by event ID | Does not inspect model data |
| `bind` | Enables or skips model binding | Does not pick the event |
| `validate` | Enables or skips model validation | Does not replace matching criteria |
| Transition action | Checks transition execution conditions | Does not change the event ID itself |
| `to` | Specifies the target state | Does not decide which event matches |

For example, `validate="false"` can help on a Back button when the user has not completed the form; data can still be bound while model validation is skipped. `bind="false"` skips binding altogether for that event.

Never rely on `bind="false"` or `validate="false"` as security controls. Authorization and domain invariants must be enforced server-side, typically inside transition actions or domain services.

## 14. `decision-state` Is a Separate Navigation Construct

If the goal is solely evaluating a Boolean expression to choose a destination state, a `decision-state` is often clearer than an `action-state` with two yes/no transitions.

```xml
<decision-state id="checkEligibility">
    <if test="bookingService.isEligible(booking)"
        then="reviewBooking"
        else="manualReview" />
</decision-state>
```

In this example:

- `test` is the deciding expression.
- `then` is the target state when true.
- `else` is the target state when false.

A `decision-state` is not a transition with event matching followed by an execution guard. It is a state dedicated to evaluating conditions and routing. Do not guess and add an `if` attribute onto `<transition>`; whenever a Boolean condition must pick a state, use a `decision-state` or a transition action guard as appropriate.

## 15. API: `TransitionCriteria`, `matchingCriteria`, and `executionCriteria`

At the Java API layer, Spring Web Flow represents transition conditions with `org.springframework.webflow.engine.TransitionCriteria`. This interface has a `test(RequestContext)` method returning `boolean`.

The `org.springframework.webflow.engine.Transition` class stores two separate criteria:

| API | Meaning |
| --- | --- |
| `getMatchingCriteria()` | Gets the event/exception matching criteria |
| `setMatchingCriteria(...)` | Sets the matching criteria |
| `getExecutionCriteria()` | Gets the completion vs. rollback criteria |
| `setExecutionCriteria(...)` | Sets the execution criteria |
| `matches(RequestContext)` | Checks whether the transition matches the request context |
| `canExecute(RequestContext)` | Checks whether the transition is allowed to complete |
| `getTargetStateResolver()` | Gets the mechanism resolving the target state |

Built-in criteria implementations in the framework:

- `DefaultTransitionCriteria`: evaluates an expression in the request context.
- `WildcardTransitionCriteria`: always matches; wildcard event ID is `*`.
- `NotTransitionCriteria`: negates another criteria's result.
- `TransitionCriteriaChain`: executes a chain of criteria in sequence, equivalent to logical AND.
- `ActionTransitionCriteria`: executes an `Action` and compares the event result against a list of event IDs treated as true.

These APIs are useful when building flows programmatically in Java, writing custom builders, or integrating specialized conditional logic. Most ordinary XML flows only need `on`, `on-exception`, and transition actions; there is no need to author custom `TransitionCriteria` implementations.

## 16. Diagnosing When a Transition Fails to Run

Categorize failures by stage rather than just observing that the target state was never reached.

| Symptom | Likely Stage at Fault | How to Inspect |
| --- | --- | --- |
| Button clicked, flow reports no matching transition | Matching | Actual event ID, `on` attribute, wildcards, and global transitions |
| Right event, but exception branch never runs | Exception matching | Exception class, package, and `Caused by` chain |
| Transition selected, yet remains in source state | Execution criteria | Transition action result, Boolean/String guard |
| View shows validation messages and stays put | Pre-event binding/validation | Binding errors, validators, and `validate` |
| Cancel button cannot leave an incomplete form | Binding/validation on Cancel | `bind="false"` or `validate="false"` per UX |
| Transitions to the wrong state | Target state | `to` value, flow definition, and custom target resolver |
| Second action does not execute | Transition action chain | Return value of the preceding action |
| Ajax event updates the wrong fragment | Event handler/render | Event ID, execution gate, and fragment ID |
| Cancel works in one state but not another | Global/local transition | Check which states inherit global transitions vs. define local ones |
| Random event routed into fallback branch | Wildcard matching | Check `on="*"` and specific event handlers |

Enable Web Flow logging in development when needed:

```properties
logging.level.org.springframework.webflow=DEBUG
```

When reading logs, note:

1. Flow ID and source state.
2. Event ID or exception class.
3. Which transition matched.
4. Which transition actions ran.
5. Return values of action guards.
6. Whether the flow entered the target state or rolled back to the source state.

Do not write payloads containing personal data, tokens, or payment details into shared logs.

## 17. Testing Matching and Execution Criteria Separately

A strong integration test should prove both criteria with independent test cases.

| Test Case | Event / Exception | Guard Result | Expected Outcome |
| --- | --- | --- | --- |
| Valid confirm | `confirm` matches `on="confirm"` | `true` | Advances to `bookingConfirmed` |
| Other event | `cancel` when only `on="confirm"` exists | Guard not invoked | Does not select the confirm transition |
| Confirm denied | `confirm` matches | `false` | Remains in `reviewBooking` |
| Guard returns success String | `confirm` matches | `"success"` | Transition allowed to complete |
| Guard returns error String | `confirm` matches | `"unavailable"` | Transition blocked; displays error per design |
| Wildcard | Event with no specific transition | Guard allows | Follows fallback branch |
| Specific exception | Exception matches `on-exception` | Regular event guard not applied | Routes to exception-handling state |
| Validation fails | Submit event from form with model | Never reaches transition action | Stays on view with validation errors |
| Cancel invalid form | `cancel` event | Binding skipped per config | Moves to Cancel state |

With the Web Flow test framework, verify the final state using assertions like `assertCurrentStateEquals(...)` and check the outcome if the flow ended. Unit tests on a guard method do not replace integration tests because they do not verify the framework's event matching and transition rollback.

## 18. Hands-On Exercise: `confirm` Event Matches Yet the Flow Never Leaves the State

Flow:

```xml
<view-state id="reviewOrder" view="order/review">
    <transition on="confirm" to="orderConfirmed">
        <evaluate expression="orderGuard.canConfirm(order, messageContext)" />
    </transition>
    <transition on="cancel" to="orderCancelled" />
</view-state>

<end-state id="orderConfirmed" />
<end-state id="orderCancelled" />
```

Guard:

```java
public boolean canConfirm(Order order, MessageContext messages) {
    if (!orderService.isStillAvailable(order)) {
        messages.addMessage(new MessageBuilder()
                .error()
                .defaultText("An item is out of stock.")
                .build());
        return false;
    }
    return true;
}
```

The user clicks **Confirm**. Network inspection shows the `confirm` event was sent properly, yet the flow continues displaying `order/review`.

**Questions:**

1. Did the `confirm` event match the transition?
2. If the guard returns `false`, what happens to the transition?
3. Why was `orderConfirmed` never entered?
4. Where should you place breakpoints or assertions?
5. If you want to handle `InventoryUnavailableException` in a dedicated state, how should the matching criteria be declared?

**Suggested Solution:**

- `confirm` matched `on="confirm"`, making the transition a candidate.
- The guard returned `false`, so execution criteria prevented the transition from completing; the flow rolled back and stayed in the source state.
- `orderConfirmed` was not entered because the transition was blocked before changing state.
- Inspect `canConfirm`, inventory availability, the message context, and the final state in an integration test.
- If the exception is thrown and needs its own route, declare `on-exception` with the fully qualified name of `InventoryUnavailableException` and the corresponding handler state; verify the exact thrown or wrapped exception.

**Key takeaway:** A transition has two stages: **matching criteria** determine which event/exception selects it; **execution criteria** determine whether the matched transition is allowed to complete or must roll back. In flow XML, `on`, `on-exception`, and `on="*"` express matching; actions nested inside a transition can verify permissions or business rules and block the transition with a rejecting result. Separating these two stages makes it straightforward to diagnose why a valid event leaves the flow in its existing state.

## Official References

- [Spring Web Flow 2.5.1 Reference Guide — Transition actions](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html)
- [Spring Web Flow 2.5.1 API — Transition](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/engine/Transition.html)
- [Spring Web Flow 2.5.x API — TransitionCriteria](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/TransitionCriteria.html)
- [Spring Web Flow 2.5.x API — WildcardTransitionCriteria](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/WildcardTransitionCriteria.html)
- [Spring Web Flow 2.5.x API — DefaultTransitionCriteria](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/support/DefaultTransitionCriteria.html)
- [Spring Web Flow 2.5.x API — ActionTransitionCriteria](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/support/ActionTransitionCriteria.html)

Consult the documentation and APIs matching your exact version, especially if the application customizes transition criteria, flow builders, or exception handling.
