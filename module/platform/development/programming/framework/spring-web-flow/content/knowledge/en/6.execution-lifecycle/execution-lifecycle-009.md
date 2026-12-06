# `on-exit` and State Exit Actions

In the **Execution Lifecycle** chapter, `on-exit` is a hook tied to a state's lifecycle in Spring Web Flow. It lets you execute a group of actions when the flow actually leaves the current state—such as recording a step-completion milestone, releasing temporary resources, or finishing cleanup owned by that step. Because the hook belongs to the state, it applies across all exit transitions from that state; this is a key factor when deciding whether to put logic in `on-exit` or directly inside a specific transition.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys using states, events, transitions, and subflows, while practicing form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery. In that context, understanding `on-exit` accurately helps organize actions at the proper lifecycle moments. A state exit hook is not the right place for every business operation triggered by a button click; distinguish shared state actions, transition-specific actions, and business operations requiring durable guarantees.

## 1. What Is `on-exit`?

A state represents a point in a flow execution—such as an input screen, a review screen, or a processing step. When an event is delivered to a state, the flow evaluates applicable transitions. If a valid transition is selected and the execution leaves the current state, actions declared inside that state's `on-exit` execute as part of the state-exit lifecycle.

For example, the `enterDetails` state might have two exit paths:

- The user submits `continue` to advance to the review step.
- The user submits `cancel` to exit the entry process.

If you need to record that the user exited the details step regardless of which path they took, `on-exit` is the right spot. If you only want to record it when they chose `continue`, the action belongs inside the `continue` transition.

`on-exit` does not run merely because a view re-renders or the user sends a request that stays in the same state. For example, if a form fails validation and re-renders at the same `view-state`, the state has not been exited; do not rely on `on-exit` to handle every submit or every render. If you need an action for every render, consider the `on-render` hook or an event-appropriate mechanism.

## 2. Position of `on-exit` in the State Lifecycle

State hooks have distinct responsibilities. Telling them apart avoids running an action too early, too many times, or on the wrong branch.

| Hook or action | Timing and scope | Suitable examples |
|---|---|---|
| `on-entry` | When execution enters the state | Preparing data to display the current step |
| `on-render` | When a `view-state` is rendered | Computing presentation data that must refresh per render |
| Action in `transition` | When that specific transition runs | Checks or handling specific to the `confirm` event |
| `on-exit` | When execution leaves the current state | Recording step-exit milestones, cleaning up temporary state data |
| Action in `end-state` or flow-end hook | When the journey reaches an end point per configuration | Finalizing responses or flow completion handling |

A journey can be understood through this general sequence:

```mermaid
flowchart TD
    A[Execution enters input state] --> B[on-entry]
    B --> C[Render view]
    C --> D[User sends event]
    D --> E{Valid transition?}
    E -->|No, stay in state| C
    E -->|Yes, exit state| F[Transition actions]
    F --> G[Current state on-exit]
    G --> H[Enter next state]
    H --> I[Next state on-entry]
```

The diagram shows the responsibilities of each piece along a successful transition path. Specific request handling, validation, listeners, and exceptions can affect the concrete execution path; never use one hook to substitute for logic that belongs at a different lifecycle point.

Keep in mind that `on-exit` is tied to leaving the state, not to a particular event name. If a state has multiple transitions, the same `on-exit` action group applies to those exit paths. That is an advantage when shared behavior is needed, and also a reason for caution before placing side effects that depend on user choice.

## 3. Declaring `on-exit` in a Flow Definition

In an XML flow definition, `on-exit` sits inside the state declaration. Child actions can use `evaluate` to invoke beans or expressions in the flow context. The following example illustrates a booking details state with two exit paths:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.BookingDraft" />

    <view-state id="enterDetails"
                view="booking/details"
                model="booking">
        <transition on="continue" to="review">
            <evaluate expression="bookingActions.validateDetails(flowRequestContext)" />
        </transition>

        <transition on="cancel" to="cancelled" />

        <on-exit>
            <evaluate expression="bookingActions.recordDetailsExit(flowRequestContext)" />
        </on-exit>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="completed" />
        <transition on="back" to="enterDetails" />
    </view-state>

    <end-state id="cancelled" />
    <end-state id="completed" />
</flow>
```

In this example, `bookingActions` represents an application-provided action bean. `recordDetailsExit` is called when the execution leaves `enterDetails`, whether the chosen transition is `continue` or `cancel`. `validateDetails` sits inside the `continue` transition because that check belongs only to the forward path. Configure beans, expressions, and namespaces to match your project's Spring Web Flow version; this XML focuses on demonstrating the hook's placement and scope.

A controllable way to design actions is for methods to accept `RequestContext` or `flowRequestContext` per your project's API, then read needed data from flow scope or services. Illustrative Java example:

```java
public class BookingActions {

    public void recordDetailsExit(RequestContext context) {
        BookingDraft booking = (BookingDraft) context.getFlowScope().get("booking");
        if (booking == null) {
            return;
        }

        // Record step exit milestone; avoid logging sensitive data.
        auditService.recordStepExit(booking.getReference(), "enterDetails");
    }
}
```

This sketches how an action reads data from the flow context; constructor injection, return types, bean registration, and exact APIs must match your real configuration. Avoid putting long expressions full of business rules in flow definitions. Putting work into clearly named methods enables independent unit testing and keeps XML focused on flow structure.

## 4. Choosing `on-exit` vs. Transition Actions

This is the most important decision when designing exit hooks.

### Use `on-exit` for Behavior Shared Across All Exits

Choose `on-exit` when the action has the same meaning regardless of which transition exits the state. For example:

- Recording the timestamp when a user leaves the entry step.
- Releasing a temporary resource tied strictly to the current step.
- Closing a tracker or metrics collector opened upon entering the state.
- Removing temporary presentation data owned by that state if it does not expire automatically by scope.

The action must genuinely belong to the state's lifecycle. If a state has multiple exits with differing business semantics, confirm the same action still makes sense across all of them.

### Use Transition Actions for Event- or Branch-Dependent Behavior

Actions inside transitions fit when the outcome depends on the event and destination. For example:

- Only on `confirm`, create a confirmation command.
- Only on `cancel`, record the cancellation reason.
- On `continue`, validate data and prepare the draft for the review step.
- When a special branch is chosen, invoke a service applying rules specific to that branch.

Placing these in `on-exit` can cause them to execute even when the user takes a different exit path. With multiple branches, this is a logic bug easily missed in testing.

### Use the Service/Domain Layer for Operations Requiring Guarantees

Creating an order, charging money, confirming a booking, or changing an application status are side-effecting business operations. Put rules and transaction boundaries in the service/domain layer. A flow can invoke services from a transition or appropriate action, yet `on-exit` neither turns an operation into a durable transaction nor guarantees it executes only once.

A brief decision table:

| Question | Where to consider placing it |
|---|---|
| Must the action run when leaving the state via any valid transition? | `on-exit` |
| Is the action valid only for one event or transition path? | Action inside that transition |
| Is the action a business rule needing transactions, authorization, or duplicate protection? | Service/domain layer, called from an appropriate flow point |
| Must the action run every time the view renders, including after errors? | `on-render` or an appropriate render handler |
| Does the action only need to run upon entering the state? | `on-entry` |

## 5. Using `on-exit` With Flow Scopes and Data

When a state exits, an action may need to read form-bound data or shared data within the flow execution. Understand scope lifetimes to avoid retaining data too long or deleting data the next state still needs.

| Scope | Considerations when exiting a state |
|---|---|
| `requestScope` | Suitable only for the current request's data; do not use for information needed across steps |
| `viewScope` | Data belonging to the `view-state`; check whether processing is needed before the state ends or let lifecycle manage cleanup naturally |
| `flashScope` | Suitable for brief messages carried to the next render; avoid as long-term draft storage |
| `flowScope` | Data that may be needed by subsequent states; delete only when certain no path needs it |
| `conversationScope` | May be shared by parent flow and subflows; do not clear shared data merely because one child state ended |

For example, `enterDetails` may store `booking` in `flowScope`. Upon leaving to `review`, that data is still required. If `on-exit` wipes the entire `booking`, the review state will have nothing to display. Instead, the hook should clean up only properties strictly private to the input step, or let the scope end naturally per its lifecycle.

Safety guidelines:

- Clearly identify which state owns which data and whether the next state still needs it.
- Never broadly wipe `flowScope` or `conversationScope` inside a single state's hook.
- Never keep large entities, open resources, or request-bound objects in scopes longer than their valid lifetime.
- Never treat scoped data as already verified or authorized for mutation; enforce permissions in the service layer.
- Avoid writing sensitive data such as tokens, payment details, or full personal data to audit logs.

## 6. Common Design Mistakes

### Placing Single-Branch Business Logic in `on-exit`

A state has both `confirm` and `cancel`, yet `on-exit` invokes the confirmation service. A user choosing cancel can still trigger confirmation logic because the hook applies to every state exit. Fix this by moving confirmation logic into the `confirm` transition, leaving only shared behavior in `on-exit`.

### Assuming `on-exit` Runs After Every Submit

A user submits an invalid form and the flow returns the same `view-state`. The state was not exited, so `on-exit` is not the place to log every failed submit. Use validation/actions tied to the request or transition depending on the goal.

### Treating `on-exit` Like a Guaranteed `finally` Block

The hook participates in the lifecycle only when the execution leaves the state through Spring Web Flow's runtime path. Do not assume it will run if the JVM terminates abruptly, power fails, sessions are cleared, executions expire, or state cannot be restored. If guaranteed resource release is required, use resource management owned by the resource's layer; if durable business records are needed, persist them in services/repositories with dedicated recovery mechanisms.

### Calling Synchronous External Services Inside the Hook

A state-exit request can be prolonged by HTTP calls or I/O. If an external service is slow or times out, transitioning can fail or stall. Keep hooks short, set explicit timeouts, and handle errors intentionally. Long-running background work belongs in an appropriate background processing mechanism.

### Assuming the Action Runs Exactly Once

Requests can be re-sent, users can refresh, or clients may miss a response even after the server partially processed it. Never use `on-exit` to enforce uniqueness of an operation. For audits or repeatable side effects, use idempotency keys, unique constraints, or proper persistence guards in the data/business layer.

### Deleting Data That the Next State Still Needs

Cleanup in `on-exit` can erase a shared draft. Before deleting anything, check its scope, possible transitions, and states/subflows using that data. Clean up only data with clear ownership and lifetime.

## 7. Handling Errors Raised Inside `on-exit`

Actions in `on-exit` are part of flow execution. If an action throws an exception, the state transition may not complete as expected and the error enters flow or application exception handling. Therefore, do not treat the hook as an "extra" step that cannot affect navigation outcomes.

When designing, classify errors:

- **Non-business-altering errors:** for example, failing to record a secondary metric. Log controllably and allow the flow to continue if business requirements allow.
- **Resource cleanup errors:** determine whether another owning mechanism will release the resource, and how to retry or reclaim when the hook fails.
- **Business errors:** for example, failing to save mandatory state. Handle in the service/domain layer and return an appropriate outcome; never swallow exceptions and pretend the step succeeded.
- **External system errors:** timeouts or dropped connections need timeouts, bounded retries, and reconciliation; avoid blindly retrying non-idempotent actions.

Never catch all exceptions and ignore them. Continuing a flow after an important operation failed can leave UI state and persisted data inconsistent. Conversely, a secondary audit log should not block a user from leaving a screen unless business rules require that audit to be synchronous. Base policies on the criticality of the action.

If recovery from an interrupted execution is needed, store enough business trail to tell whether the operation completed. Flow state can expire or become unrecoverable; durable data must let the application resume or reconcile independently of the web session.

## 8. Testing `on-exit`

Testing hooks must verify both call timing and call counts along each path. Checking merely that an action method can execute is not enough; what matters is whether it runs at the right moment, on the right branch, without losing needed data.

For an `enterDetails` state with `continue` and `cancel`, cover at least these scenarios:

| Scenario | What to verify |
|---|---|
| First entry into state | `on-entry` runs as expected; `on-exit` has not run |
| Initial render and re-render | `on-render` runs expected count; `on-exit` does not run while state remains active |
| Invalid form submit | Flow stays in state; data and validation errors preserved; no spurious exit recorded |
| `continue` transition succeeds | `continue`-specific action and `on-exit` both fulfill their roles |
| `cancel` transition succeeds | `on-exit` runs; confirmation actions are not called |
| Exiting state when action errors | Exception handled per policy; state and data do not end up unrecoverable |
| Hook re-triggered by repeated request | Side effects do not create duplicate records or unintended business actions |
| Flow expires or session lost | Do not assume `on-exit` ran; durable data can still reconcile |

Spring Web Flow provides flow execution test utilities to launch flows, signal events, and assert current state. Test support APIs depend on version. You can combine integration tests of the flow definition with unit tests for action beans and services. Use mocks or spies to verify `recordDetailsExit` is invoked on exit paths while verifying actions exclusive to `confirm` are not invoked when the user chooses `cancel`.

An example of assertions to include in a test (pseudocode, independent of a specific test API):

```java
// Continue path: input state is exited.
assertThat(flow.currentState()).isEqualTo("review");
verify(bookingActions).recordDetailsExit(any());
verify(bookingActions).validateDetails(any());

// Cancel path: input state is also exited,
// but logic exclusive to continue is not invoked.
assertThat(flow.currentState()).isEqualTo("cancelled");
verify(bookingActions).recordDetailsExit(any());
verify(bookingActions, never()).validateDetails(any());
```

This example aims to show what to verify. In actual tests, create executions and fire events using your Spring Web Flow version's API; do not copy mocked calls verbatim if your project lacks a matching abstraction.

## 9. Checklist Before Adding the Hook to a Flow

Before adding `on-exit`, answer these questions:

1. Which exit paths does this state have? Does this action hold true for every valid exit?
2. If the action holds true for only one event, why isn't it inside that transition?
3. Does the action produce side effects or write data? Does it need transactions, idempotency, or authorization in the service layer?
4. Which scope holds the data read by the action? Does the next state still need that data?
5. If the action fails, should the flow stop, proceed, or switch to an error state? Who handles recovery?
6. If requests replay or the flow expires, can the system reconcile and avoid duplicate processing?
7. Are there tests for every exit path, validation-failure case, and hook exception case?

If you cannot answer these yet, do not put major side effects inside `on-exit`. Clarify the action's lifecycle and responsibilities first.

## Conclusion

`on-exit` is the hook for running shared actions when Spring Web Flow leaves a state. It is useful for auditing, cleanup, or tasks tied to a state's lifecycle—especially when a state has multiple transitions that all need the same behavior. Transition actions fit event- or branch-dependent logic better; business operations requiring transactions, authorization, and duplicate protection must be guarded in the service/domain layer.

Good design starts by clarifying who owns the data and actions, when hooks run, and what happens when an action fails or a flow is interrupted. Testing every exit path, invalid submits, repeated requests, and expired-session scenarios ensures the state's lifecycle aligns with real application behavior.
