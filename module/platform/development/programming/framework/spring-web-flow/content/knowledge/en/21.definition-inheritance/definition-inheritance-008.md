# Sharing Global Transitions and Exception Handling

In the **Definition Inheritance** chapter, Spring Web Flow enables separating shared rules from individual flows. Two key mechanisms are `global-transitions` and `exception-handler`. Global transitions provide a navigation path usable from multiple states; exception handlers process errors raised during flow execution. Placing shared rules in a parent flow lets multiple child flows inherit consistent behavior without repeating the same configuration in every state.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys with states, events, transitions, and subflows; practicing form binding, validation, scope and session management; integrating Spring MVC; testing; and recovering flows when errors occur. Within that scope, definition inheritance helps share navigation behaviors and error policies across journeys with similar structure. You must clearly distinguish business events from technical exceptions, define the scope of shared rules, and ensure every child flow retains proper recovery paths.

## 1. Why Do We Need Global Transitions?

A multi-step flow typically contains states such as entering details, choosing options, reviewing, and confirming. Certain events can occur in multiple states—for example `cancel`, `help`, or `restart`. Declaring the same transition in every state lengthens the flow definition and invites inconsistency: one state might forget to handle the event, while another routes to a different target.

`global-transitions` lets you declare transitions at the flow level. That transition applies from states in the flow when the current state has no local transition matching the event. As a result, shared behavior is defined once.

For example, every step of a registration process can accept the `cancel` event to move to the `cancelled` end-state:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>

    <view-state id="enterDetails" view="registration/details">
        <transition on="continue" to="review" />
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="cancelled" view="registration/cancelled" />
    <end-state id="completed" view="registration/completed" />
</flow>
```

In this example, the `cancel` event has a shared target. Users can cancel from `enterDetails` or `review` without repeating the transition in each state. The `continue` and `confirm` events are still handled by each state's own transitions.

A global transition is an event-driven navigation rule. It does not automatically roll back data, delete drafts, reclaim resources, or cancel an already-committed transaction. If cancelling requires additional business work, invoke the appropriate service before ending or route to a dedicated cancellation-handling state.

## 2. Precedence Between Local Transitions and Global Transitions

When an event is sent to the current state, the flow first evaluates transitions attached directly to that state. If a local transition matches the event and its condition is satisfied, the flow takes the local transition. A global transition acts as a shared fallback when the current state provides no matching local transition.

For example, most states use `cancel` to end the journey, while the `payment` state must ask for confirmation before leaving the payment step:

```xml
<global-transitions>
    <transition on="cancel" to="cancelled" />
</global-transitions>

<view-state id="payment" view="checkout/payment">
    <transition on="cancel" to="confirmCancellation" />
    <transition on="pay" to="processingPayment" />
</view-state>

<view-state id="confirmCancellation" view="checkout/confirm-cancel">
    <transition on="yes" to="cancelled" />
    <transition on="no" to="payment" />
</view-state>
```

From the `payment` state, the local `cancel` transition takes the user to the confirmation screen. From other states lacking their own `cancel` transition, the global transition sends the flow to `cancelled`.

Do not declare a local transition for the same event merely to repeat the global transition's target. Override only in states needing different behavior. If guard conditions exist, test the case where the guard fails to confirm the flow falls back to the global transition as expected. Transition resolution and conditional expression rules should be verified against your Spring Web Flow version.

## 3. Placing Global Transitions in a Parent Flow

When multiple flows share common behavior, you can declare global transitions in a base flow definition and have child flows inherit them. A parent flow typically holds shared components such as a cancel end-state, global transitions, or exception-handling configuration.

Example parent flow `base-checkout-flow.xml`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">

    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>

    <end-state id="cancelled" view="checkout/cancelled" />
</flow>
```

Child flow `standard-checkout-flow.xml` inherits the base definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="base-checkout">

    <view-state id="enterAddress" view="checkout/address">
        <transition on="next" to="chooseDelivery" />
    </view-state>

    <view-state id="chooseDelivery" view="checkout/delivery">
        <transition on="next" to="reviewOrder" />
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
</flow>
```

The child flow inherits the global `cancel` transition and the `cancelled` end-state from the parent flow. Its own states and transitions describe the specific checkout journey. Other child flows can thus reuse the same cancellation policy.

This is an illustrative structure for flow inheritance. Flow names, how the parent flow is resolved in the registry, schemas, and merge details must match your project's Spring Web Flow version. Parent flows serving as base definitions are commonly marked `abstract="true"` so they are not launched directly. Ensure state IDs, flow IDs, and registry paths do not collide.

## 4. Global Transitions Do Not Replace Branch-Specific Actions

A global transition only describes the navigation path when an event occurs. If each flow must execute a different cancellation action, extract that action into an explicit extension point instead of assuming a global transition knows how to clean up data on its own.

For example, a checkout flow may need to release a temporary reservation before exiting. You can route `cancel` to a shared `action-state` if the action is genuinely identical:

```xml
<global-transitions>
    <transition on="cancel" to="cancelReservation" />
</global-transitions>

<action-state id="cancelReservation">
    <evaluate expression="reservationService.cancelDraft(reservation)" />
    <transition on="success" to="cancelled" />
    <transition on="alreadyCompleted" to="completed" />
    <transition on="error" to="cancelError" />
</action-state>
```

If a child flow has no `reservation` object or follows its own cancellation rules, do not force all flows to share this `action-state`. You can keep the same `cancel` event while routing to a flow-specific handling state, or provide a service/extension point with a clear contract. The aim of inheritance is sharing what is truly common without erasing business differences.

Operations with side effects—such as cancelling orders, refunding payments, or releasing resources—must be protected in the service/domain layer with transactions, state checks, and appropriate idempotency. Users may resubmit events, refresh the page, or encounter timeouts after an operation completes; a global transition does not guarantee side effects run only once.

## 5. Business Events and Exceptions Are Two Different Signals

Global transitions handle events received by the flow, such as `cancel`, `back`, `retry`, or `confirm`. Exception handlers handle errors thrown while the flow executes, such as an action throwing an exception, a repository error, or an unexpected error during state transitions.

| Situation | Appropriate Mechanism | Example |
|---|---|---|
| User chooses to cancel | Local or global transition | `cancel` event |
| User chooses to retry | Event-based transition | `retry` event |
| Service returns a predictable business outcome | Action result event and transition | `unavailable`, `alreadyCompleted` |
| Action throws an exception | Exception handler or application exception handling | `FlowExecutionException` caused by infrastructure error |
| Flow execution no longer exists or cannot be restored | Error handling at execution/repository and web app layer | Expired or invalid execution key |

Do not throw exceptions to represent normal business outcomes like user cancellation or incomplete data. Return meaningful events and let the flow choose a transition. Exceptions are reserved for execution failures or errors that must follow an error policy.

## 6. Declaring an Exception Handler for a Flow

Spring Web Flow allows registering a bean implementing `FlowExecutionExceptionHandler` to handle exceptions raised during flow execution. A flow definition can reference the handler bean:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <exception-handler bean="checkoutFlowExceptionHandler" />

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="completeOrder" />
    </view-state>

    <action-state id="completeOrder">
        <evaluate expression="orderService.complete(order)" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" view="checkout/completed" />
</flow>
```

The `checkoutFlowExceptionHandler` bean is responsible for classifying exceptions and deciding which errors can be handled within the flow and which must propagate to higher-level error handling. The handler's contract is the `FlowExecutionExceptionHandler` API; method signatures and how execution transitions into an error state must match your Spring Web Flow version.

A handler should do the following:

1. Identify the root exception and classify by error type, not solely by text message.
2. Handle only anticipated error types that have a clear recovery path.
3. Log with the necessary flow ID, state ID, and correlation ID, without logging sensitive data.
4. Put safe error details into context for displaying an appropriate message.
5. Transition to an error or recovery state when execution remains in a continuable state.
6. Defer handling back to the default mechanism if the exception falls outside the handler's scope.

Never catch every exception and route the flow to a success page or ignore the error. Doing so hides inconsistent state and can mislead users into thinking business processing succeeded.

## 7. Classifying Exceptions and Choosing Recovery Strategies

Not every error should be handled the same way. Some errors are predictable business outcomes; some are transient failures; others indicate the flow cannot safely continue.

| Error Category | Example | Handling Approach |
|---|---|---|
| Anticipated business error | Reservation already cancelled or expired | Prefer returning a business event and transitioning to an informative state |
| Transient error | Pricing service or external system timeout | Bounded retry if the operation is safe; otherwise show a waiting or retryable error state |
| Data error | Record not found or inconsistent data | Reload trusted data, report the error, and ask the user to restart if needed |
| Security error | User lacks permission to access resource | Reject the operation, log a security event, and do not leak data |
| Programming or unexpected error | Null pointer, misconfiguration, invariant violation | Log thoroughly in protected logs, propagate to higher-level error handling, and never fake success |
| Execution/repository failure | Flow expired or execution cannot be restored | Handle at the flow executor/repository layer or appropriate web exception mapping |

For transient errors, retry only when you know the operation can safely repeat. If a request times out after sending a payment command, the external system may already have processed it. Resending immediately could double-charge. Use idempotency keys, status queries, or reconciliation before retrying.

## 8. Organizing Error States and Recovery Paths

A flow can declare states dedicated to recoverable errors, such as `serviceUnavailable`, `dataConflict`, or `restartRequired`. These states inform the user and offer appropriate next actions.

```xml
<view-state id="serviceUnavailable" view="common/service-unavailable">
    <transition on="retry" to="retryOperation" />
    <transition on="restart" to="restartFlow" />
</view-state>

<action-state id="retryOperation">
    <evaluate expression="checkoutService.retryPendingOperation(order)" />
    <transition on="success" to="completed" />
    <transition on="unavailable" to="serviceUnavailable" />
    <transition on="permanentFailure" to="supportRequired" />
</action-state>
```

This example illustrates a recovery path with explicit events. `retryPendingOperation` must check current state and idempotency before re-executing. If the error is unrecoverable, the flow should move the user to a state explaining how to proceed or terminate safely.

Not every exception can route back to a flow error state. If the execution is corrupted, the session expired, or the repository cannot restore state, an in-flow handler may lack enough context to continue. Such cases must be handled at the web/execution-repository integration layer—for instance, displaying a flow-expired notice and guiding the user to start a fresh journey.

## 9. Combining Global Transitions and Exception Handlers in a Parent Flow

A parent flow can supply rules shared across child flows: a cancel event, shared end-states, error notification states, or an exception handler for common failures. Child flows add transitions specific to their business logic.

An overarching structure:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">

    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>

    <exception-handler bean="commonFlowExceptionHandler" />

    <end-state id="cancelled" view="common/cancelled" />
</flow>
```

A child flow can declare a local transition for `cancel` if it needs confirmation, or rely on the global transition when shared behavior suffices. A shared handler should handle only exceptions with the same meaning and recovery policy. Flow-specific errors may require dedicated handlers or services.

When using inheritance, verify the post-merge configuration: which global transitions are inherited, whether target states exist in the merged child flow, which handlers are actually registered, and whether the child flow replaces or augments parent settings according to your version's rules. Avoid relying on assumptions about merge order when definitions share duplicate IDs.

## 10. Notes on Scope and Ordering in Inheritance

Global transitions in a parent flow help child flows share events, but you should not turn the parent flow into a dumping ground for every business rule.

- Define global transitions only for events that genuinely share the same meaning across all child flows.
- Ensure the target state of a global transition is inherited or defined in the merged flow.
- Use local transitions when a state needs different behavior; verify precedence carefully.
- Do not use a generic event like `error` to represent every exception if each error requires a different policy.
- Keep shared handlers focused on classifying and routing errors; do not cram full business processing into a handler.
- Avoid making a shared handler depend on a variable that exists in only one child flow.
- Do not let the parent flow depend on views or models specific to one child flow.
- Whenever changing event IDs, state IDs, or handler beans in the parent flow, verify all dependent child flows via integration tests.

An overly broad global transition can allow an event to be accepted in a state the designer never intended. Therefore, choose specific event names, document their meaning clearly, and test from each major group of states.

## 11. Testing Global Transitions and Exception Handling

Tests must verify that shared behavior actually works after flow definitions are inherited, while ensuring child flows can still customize where needed.

| Scenario | What to Verify |
|---|---|
| Firing an event with a global transition from state A | Flow transitions to the shared target state |
| Firing the same event from state B | Shared behavior applies when the state has no local transition |
| State has a local transition for the same event | Local transition takes precedence per configuration |
| Guard on local transition fails | Global fallback triggers per configured resolution rules |
| Child flow inherits parent flow | Shared global transitions and end-states exist in the merged flow |
| Child flow has custom behavior | Specific transitions or handlers apply in the intended scope |
| Action throws a known exception | Handler classifies it and routes execution to the right error path |
| Action throws an unknown exception | Error propagates to higher-level handling; never fakes success |
| Exception occurs during repository/session failure | Integration layer handles unrecoverable execution |
| Retry after timeout | No duplicate side effects; state is reconciled |

Spring Web Flow includes test support to launch flows, fire events, and assert current state. Exact APIs depend on the version. Test the parent flow and each child flow through a real registry to verify inheritance/merging, rather than only unit-testing an isolated action.

For exception handlers, write tests that have mocked actions/services throw representative exceptions, verify the handler catches the expected error type, and assert the final outcome. Include a case where the handler does not recognize the exception to ensure errors are not swallowed. Test calls can use mock services that throw exceptions or intentionally return error events.

## 12. Common Design Pitfalls

### Using a Global Transition for Behavior That Is Not Truly Shared

A `cancel` event is available in all states, yet some steps have already performed non-cancellable business actions. If a global transition ends the flow immediately, users might skip reconciliation or resource release. Use local transitions in states needing special handling and rely on global fallback only when safe.

### Assuming a Global Transition Automatically Rolls Back

Transitioning to an end-state does not undo database transactions or side effects already executed. You must invoke a controlled cancellation/compensation service, check business state, and support idempotency.

### Using Exceptions for Normal Outcomes

A user clicking Cancel or an unmet business condition is not necessarily an exception. Use clearly named events so flow routing stays understandable and avoids spurious error logs.

### Catching Every Exception and Continuing

Swallowing errors can cause the flow to show a success screen even though data was never saved. Handle only known exceptions that have recovery paths; let remaining errors propagate to the appropriate layer.

### Routing Every Error to the Same State

Data errors, security errors, and infrastructure errors need different responses. Classify by exception type/cause and business policy; never expose internal technical details to users.

### Assuming a Flow Handler Can Recover a Lost Execution

If the repository cannot restore the execution or the session has expired, the flow may no longer have a context in which to run a handler. Handle execution lifecycle failures at the web/repository layer and guide users to restart safely.

## 13. Checklist Before Sharing Global Transitions or Exception Handlers

Before placing a rule in a parent flow, answer:

1. Does this event share the exact same meaning and behavior across all child flows?
2. Does the global transition's target state exist in the flow after inheritance?
3. Which states need a local transition override, and is that behavior tested?
4. Does the event require a cancellation or business compensation action before ending?
5. Which exceptions are handled by the shared handler, and which must propagate?
6. Does the handler depend on variables, views, or services existing in only one child flow?
7. Can errors be recovered by retrying, and is the operation idempotent?
8. At which layer are expired executions or repository failures handled?
9. Do integration tests load both parent and child flows via the registry to verify the merged configuration?

## Conclusion

`global-transitions` defines shared navigation paths across multiple states in a flow; child flows can inherit those rules from a parent flow to avoid repeating configuration. Local transitions remain the place for state-specific behavior and take precedence when matching an event. `exception-handler` processes errors thrown during flow execution, classifying exceptions and selecting safe recovery paths.

Use global transitions for genuinely shared events, exception handlers for classified execution failures, and the service/domain layer for operations with side effects. Test each major state, post-inheritance flow definitions, both known and unknown exceptions, and expired-execution scenarios. This structure gives multiple Spring Web Flow journeys consistent behavior while preserving customization and reliable error recovery.
