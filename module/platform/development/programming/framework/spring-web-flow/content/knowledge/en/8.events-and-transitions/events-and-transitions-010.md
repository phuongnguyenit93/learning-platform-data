# Transition Evaluation Order and Unmatched Events

## 1. How Is a Transition Selected?

In Spring Web Flow, a state can receive multiple events, and each event can lead to a different next state. For example, an order review screen might accept `confirm`, `edit`, or `cancel`. Each transition specifies the condition for responding to an event and the flow's target destination.

When an event occurs in the current state, Web Flow evaluates the transitions declared for that state. For regular event transitions, **the first transition whose criteria match is selected**. Any transitions appearing after the matched one are not evaluated further for that event.

Therefore, declaration order directly affects behavior. Specific transitions must be placed before general transitions. Placing the `on="*"` wildcard too early can capture every event and shadow specific transitions declared after it.

This lesson belongs to the **Events and Transitions** chapter of the **SPRING_WEB_FLOW** module. In a multi-step journey modeled with states, events, transitions, and subflows, transition selection rules keep navigation predictable, prevent events from being misrouted, and ensure the flow responds safely when receiving unexpected events. This rule is also essential when integrating form binding, validation, and error handling in Spring MVC.

## 2. Events and Transition Criteria

An event represents something that just happened in the flow. An event has an ID that the flow uses when matching transitions. Events can originate from view actions—such as a user clicking `continue`—or from an action inside the flow returning an outcome like `success` or `error`.

For example, an order review form might produce these events:

| Event ID | Business Meaning | Desired Behavior |
| --- | --- | --- |
| `confirm` | User confirms the order | Move to the completion step |
| `edit` | User wants to edit shipping details | Return to the shipping screen |
| `cancel` | User cancels the workflow | Go to the cancelled end state |
| `help` | User requests assistance | Display help guidance |
| An unexpected ID | View or action emits an unforeseen event | Route to an unexpected-event handler or report a controlled error |

Transitions typically use the `on` attribute to specify the event ID to match and `to` to specify the target state:

~~~xml
<transition on="confirm" to="complete"/>
~~~

In this example, the transition matches only when the current event has ID `confirm`. Matching the event ID does not by itself validate business data. Permission checks, order state checks, and validation must still run in the appropriate actions or services.

A transition can use a wildcard:

~~~xml
<transition on="*" to="unexpectedEvent"/>
~~~

`on="*"` is a catch-all criterion capable of matching any event ID. Consequently, it is normally placed as a fallback branch at the end of the list. A wildcard does not mean "ignore the event"; it still executes the transition to the declared target state.

## 3. The First-Match Rule and Declaration Order

Suppose the `review` state has three valid events and a fallback branch. The declaration order should be:

1. Specific events, such as `confirm`, `edit`, and `cancel`.
2. Other specific criteria if the state uses any.
3. The `on="*"` wildcard at the end to catch remaining events.

Example:

~~~xml
<view-state id="review" view="checkout/review">
    <transition on="confirm" to="complete"/>
    <transition on="edit" to="shipping"/>
    <transition on="cancel" to="cancelled"/>
    <transition on="*" to="unexpectedEvent"/>
</view-state>
~~~

When `confirm` arrives, the first transition matches and the flow goes to `complete`. `edit` matches the second transition and returns to `shipping`. `cancel` matches the third. Any other events route to `unexpectedEvent`.

Transition selection can be visualized as follows:

~~~mermaid
flowchart TD
    A["Current state receives event"] --> B["Evaluate transitions in declaration order"]
    B --> C{"Do criteria match?"}
    C -- "No" --> D{"More transitions?"}
    D -- "Yes" --> E["Advance to next transition"]
    E --> B
    C -- "Yes" --> F["Pick the first matching transition"]
    F --> G["Execute transition and move to target state"]
    D -- "No" --> H["No matching transition"]
~~~

This diagram illustrates the first-match principle: if criteria do not match, keep checking; the first matching criteria determine the path. If no transitions match, the flow has no route for that event.

### 3.1. Misplaced Wildcard

The snippet below has an ordering bug:

~~~xml
<view-state id="review" view="checkout/review">
    <transition on="*" to="unexpectedEvent"/>
    <transition on="confirm" to="complete"/>
    <transition on="edit" to="shipping"/>
</view-state>
~~~

Because the wildcard comes first, even `confirm` matches the first transition. The transition to `complete` is never chosen. As a result, confirming an order routes into the unexpected-event branch.

Fix it by moving the wildcard to the end:

~~~xml
<view-state id="review" view="checkout/review">
    <transition on="confirm" to="complete"/>
    <transition on="edit" to="shipping"/>
    <transition on="*" to="unexpectedEvent"/>
</view-state>
~~~

When reading flow XML, inspect transitions from top to bottom, especially when wildcards or broad criteria are present. Never glance at `confirm` existing somewhere in the block and assume `confirm` will definitely reach its target state.

### 3.2. Duplicate Transition Criteria

If two transitions match the same event ID, the earlier transition wins under the first-match rule. The later transition becomes unreachable for that event whenever their criteria overlap.

Example:

~~~xml
<transition on="confirm" to="complete"/>
<transition on="confirm" to="manualReview"/>
~~~

For the `confirm` event, the transition to `complete` is always chosen. If you want to route to `manualReview` under certain business conditions, model that condition explicitly—for example using an action or a `decision-state` to determine the branch before firing the event or routing. Never place two transitions with the same event ID and expect Web Flow to guess business intent.

## 4. When No Transition Matches

A state may receive an event accepted by none of its transitions. For instance, the state declares only `confirm` and `cancel`, yet a view or action emits `retry`.

~~~xml
<view-state id="review" view="checkout/review">
    <transition on="confirm" to="complete"/>
    <transition on="cancel" to="cancelled"/>
</view-state>
~~~

If `retry` is sent to this state, no event criteria match. Web Flow neither guesses a target state nor silently ignores the event as if it succeeded. When an event requires routing and no matching transition exists, flow processing can throw `NoMatchingTransitionException`.

As a result, the request does not advance along a normal transition. The exception may be handled by the application's error-handling mechanism or integration layer; without proper handling, the user may see an error page instead of a sensible screen.

Distinguish two cases:

- **No matching transition:** the flow found no route for the current event.
- **Matching transition exists, but processing failed:** the transition was chosen, yet an action, binding, validation, or business logic step failed during execution.

These two cases demand different investigations. For an unmatched event, inspect the event ID, current state, and transition list. For post-match failures, inspect actions, validation, services, and thrown exceptions.

## 5. Designing a Fallback Branch for Unexpected Events

If a state needs to accept unforeseen events gracefully, you can place a wildcard at the end to route the flow to an appropriate handler state:

~~~xml
<view-state id="review" view="checkout/review">
    <transition on="confirm" to="complete"/>
    <transition on="edit" to="shipping"/>
    <transition on="cancel" to="cancelled"/>
    <transition on="*" to="unexpectedEvent"/>
</view-state>

<view-state id="unexpectedEvent" view="common/unexpected-event">
    <transition on="back" to="review"/>
    <transition on="restart" to="start"/>
</view-state>
~~~

`unexpectedEvent` can show a clear message and offer choices to go back or restart. Depending on requirements, this branch may also route through an `action-state` to record the anomalous event before deciding whether recovery is possible or the flow should terminate.

A solid fallback branch should satisfy these criteria:

- Never execute critical business operations simply because an event was unrecognized.
- Never treat an unknown event as confirmation, payment, or approval.
- Display a message that does not leak internal implementation details.
- Log enough context for diagnostics—such as flow ID, current state, and event ID—while avoiding unnecessary personal data or secrets.
- Let the user return to a safe step or restart when appropriate.

Not every state needs a wildcard. If a state has a small, well-defined set of events, letting out-of-contract events fail loudly can be helpful during development. For user-facing production flows, decide explicitly whether the application returns a controlled error or provides a fallback branch, and keep that policy consistent across the journey.

## 6. Wildcard Events Do Not Replace Exception Handling

The `on="*"` wildcard matches event IDs. It is not a mechanism for catching arbitrary Java exceptions. If an action throws an exception, that is an execution error, not simply an undeclared event ID.

Spring Web Flow supports exception-based transition criteria via the `on-exception` attribute where appropriate. Illustrative example:

~~~xml
<transition
    on-exception="com.example.order.InvalidOrderException"
    to="invalidOrder"/>
~~~

This transition defines a branch for a specific exception type. Its semantics differ from:

~~~xml
<transition on="*" to="unexpectedEvent"/>
~~~

Do not rely on an event wildcard expecting it to catch exceptions. Design exception handling around error types, recoverability, and application policy. Recoverable business errors should be presented as helpful messages; infrastructure or programming bugs should be logged and handled by general error policies.

## 7. Relationship with Validation and Form Binding

In a `view-state`, a user can submit a form and raise an event such as `submit`. A transition may exist and match `submit`, yet binding or validation can still stop the flow from advancing if the data is invalid.

Abbreviated example:

~~~xml
<view-state id="shipping" view="checkout/shipping">
    <transition on="continue" to="review" validate="true"/>
</view-state>
~~~

This example assumes the `view-state` has a suitable validator configured in the application. When `continue` matches the transition, Web Flow performs binding and validation per configuration; if data is invalid, the flow keeps the user on the form step to fix inputs. That is not a "no matching transition" case.

When diagnosing why a form does not advance screens, check in order:

1. Does the submit button fire the exact event ID declared in the flow?
2. Did the event reach the right flow execution and the right `view-state`?
3. Is the intended transition shadowed by an earlier, broader criteria?
4. Did binding populate the model correctly?
5. Did validation errors prevent the transition?
6. Did an action or service throw an exception?

This checklist separates event-routing issues from form-data errors or business failures.

## 8. Action-Emitted Events and `decision-state`

Not every event comes from user interaction. An action inside a flow can return event IDs such as `success`, `notFound`, or `failed`. The state holding that action can route based on those events. Transition ordering still matters if multiple criteria could match.

~~~xml
<action-state id="loadOrder">
    <evaluate expression="orderService.load(orderId)" result="flowScope.order"/>
    <transition on="success" to="review"/>
    <transition on="notFound" to="orderNotFound"/>
    <transition on="*" to="loadError"/>
</action-state>
~~~

In this example, `success` and `notFound` have dedicated paths; any other event routes to `loadError`. The wildcard sits at the end so it does not shadow the two known events.

`decision-state` addresses a different need: choosing a branch from a conditional expression rather than waiting for an event ID from a user or an action. Example:

~~~xml
<decision-state id="checkEligibility">
    <if test="flowScope.order.total > 1000"
        then="manualReview"
        else="automaticApproval"/>
</decision-state>
~~~

Use `decision-state` when branching on data or business conditions. Use transitions when responding to events in a state. Separating these two intents keeps flows readable and avoids inventing artificial events just to represent a comparison.

## 9. Testing Ordering and Unmatched Cases

Transition tests should verify observable results: which event was sent, which state was entered, and what data was preserved—not just that the XML contains the desired lines.

A test matrix for the `review` state might look like this:

| Sent Event | Expected Transition | Target State |
| --- | --- | --- |
| `confirm` | Specific `confirm` transition | `complete` |
| `edit` | Specific `edit` transition | `shipping` |
| `cancel` | Specific `cancel` transition | `cancelled` |
| `help` | Wildcard fallback | `unexpectedEvent` |
| `retry` without wildcard | No matching transition | Verify unmatched-event error |

Also cover these cases:

- Place a wildcard before a specific transition in a test fixture to confirm the specific event gets captured by the wildcard first; then fix the order and verify the proper target state.
- Declare two transitions with the same event ID and verify the first one wins.
- Send an undeclared event without a wildcard and confirm the unmatched-transition error mechanism is observed.
- Send an undeclared event with a wildcard present and confirm the flow routes to the fallback state.
- Send a valid event with invalid form data to prove validation failure differs from a missing transition.
- Have an action emit `success`, `notFound`, and an unexpected event to verify each branch.

You can use Spring Web Flow's testing utilities to launch flows, fire events, and assert the current state. In Spring MVC integration tests, verify that the event name actually submitted by the form matches the ID declared in the flow.

## 10. Investigation Workflow When a Flow Takes the Wrong Branch

When users report that clicking "Confirm" lands on an error screen, or that the flow fails to advance, investigate in order:

1. **Identify the current state.** Check which state the flow execution is actually in when the request arrives.
2. **Identify the actual event ID.** Compare the ID emitted by the view or action against `on` in XML, checking spelling and letter case.
3. **List transitions in order.** Read top to bottom to find the first criteria that could match.
4. **Look for broad criteria.** Check for `on="*"` or wide criteria declared ahead of specific transitions.
5. **Verify the target state.** Ensure the chosen transition points to an existing state valid within the flow.
6. **Classify post-match failures.** If the transition matched, inspect binding, validation, actions, services, and exceptions.
7. **Inspect recovery branches.** Confirm unexpected events or business errors route to appropriate notices, retries, or termination states.

A helpful diagnostic log records flow ID, state ID, event ID, and request correlation ID. Never dump full form payloads or credentials into logs just to trace routing bugs.

## 11. Maintainable Design Principles

- Place specific transitions before general transitions.
- Use wildcards only when unexpected-event handling is deliberately designed.
- Avoid two transitions with identical criteria unless intentional; the first transition governs.
- Name events after business actions or outcomes, consistently across views, actions, and flow XML.
- Use `decision-state` for condition-based branching; use transitions to react to events.
- Distinguish unmatched events, validation failures, and action exceptions.
- Test both valid paths and unexpected events.
- Whenever transition ordering changes, re-test specific events and wildcard branches because order alters runtime results.

In Spring Web Flow, transitions are central to journey control. When you understand the first-match rule and intentionally design unmatched-event handling, flows route more predictably, are easier to test, and respond safely to unforeseen events.
