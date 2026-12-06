# `end-state` and When a Flow Session Terminates

## 1. `end-state` Marks the End of a Flow Session

In **Spring Web Flow (SWF)**, a flow definition describes the `state`, `event`, and `transition` elements that make up a multi-step journey. An execution moves from one state to another until it hits an **`end-state`**. This is the state type indicating that the current flow session has completed.

For example, an order placement journey might include:

```text
cart → shipping → review → completed
                           ↘ cancelled
```

Both `completed` and `cancelled` are end-states. They represent different outcomes, yet both terminate **the running flow session**. An `end-state` is not a screen waiting for the user to enter more data; it is the termination point of that session.

A minimal declaration:

```xml
<end-state id="completed" />
```

When an execution transitions into an end-state, the engine completes the corresponding flow session and publishes an outcome bearing the ID of that end-state. If it is the root session, the root flow execution also ends. If it is a subflow session, only the child session ends and the parent flow can continue.

**Point to remember:** an `end-state` terminates a **flow session**. It does not automatically end the HTTP session, log the user out, close the browser, or decide whether a business transaction commits or rolls back.

## 2. How Does a Flow Session Fit Inside a Flow Execution?

Three concepts must be distinguished before analyzing termination timing:

| Concept | Role | Example |
|---|---|---|
| `FlowDefinition` | Blueprint containing states, transitions, and end-states | Definition `checkout` |
| `FlowExecution` | One execution run of the entire journey | Customer A's checkout run |
| `FlowSession` | One entry into a flow definition within an execution | `checkout` session or `payment` session |

An execution starts with a root flow session. When the root flow invokes a subflow, Web Flow creates a child flow session within the same execution. Thus, a single execution can contain a chain of sessions in a parent/child relationship.

```mermaid
flowchart TD
    E["FlowExecution #A"] --> R["Root FlowSession: checkout"]
    R --> S["Subflow FlowSession: payment"]
    S --> SE["payment end-state: paid"]
    SE --> R2["Return to checkout session"]
    R2 --> RE["checkout end-state: completed"]
    RE --> X["Root execution terminates"]
```

In the diagram:

- When `payment` enters end-state `paid`, the `payment` session ends.
- The parent flow `checkout` receives outcome `paid` and can transition onward.
- Only when `checkout` reaches its own end-state does the root session end and the root execution complete.

Therefore, you cannot count every entered end-state as a finished user journey. A parent flow may invoke multiple subflows, and each subflow may end before the root flow does.

## 3. Declaring `end-state` and Outcomes

The `id` attribute of `<end-state>` is the **outcome** published when the flow session ends. The ID name is chosen by the application according to business meaning, such as:

```xml
<end-state id="completed" />
<end-state id="cancelled" />
<end-state id="rejected" />
<end-state id="expired" />
```

These IDs are not framework-mandated keywords. Web Flow does not inherently know that `cancelled` means cancelling an order in the database or `rejected` means a credit denial. They are simply outcomes that a caller or parent flow can use to select a handling branch.

A flow can enter an end-state via a transition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="review">

    <view-state id="review">
        <transition on="confirm" to="completed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

When the user emits the `confirm` event, the transition leads to `completed`. When emitting `cancel`, the transition leads to `cancelled`. Both are termination paths for the session, but with different outcomes.

In a real application, the `confirm` event usually needs to invoke an action/service to verify data, permissions, and order status and record the business transaction before the flow proceeds to `completed`. A successful state transition does not by itself prove the transaction succeeded.

## 4. Termination Timing: From Transition to Session Teardown

A flow session ends when the engine actually enters an end-state of that flow definition. You can visualize the milestones in sequence:

```text
1. The flow is at a non-terminal state (e.g., review).
2. An event or action produces a matching result.
3. The engine selects a transition targeting an end-state.
4. The engine enters the end-state and determines the outcome.
5. The flow session ends; outputs are published according to mappings.
6. If it is the root session, the root flow execution ends.
   If it is a subflow session, the parent flow receives the outcome/output and continues.
```

An important distinction is that **transition selected** and **session ended** are not the same event. A listener can observe `transitionExecuting` before the transition completes. If an action or another handler throws an exception, the flow may not reach the end-state as expected.

Likewise, the state preceding an end-state does not have to be a `view-state`. A flow can pass through an `action-state` or `decision-state` and terminate without rendering another screen.

### 4.1. Session Termination Does Not Wait for the HTTP Response

An `end-state` is an **engine** state, not an HTTP status code. Once the engine finishes the session, the MVC integration layer produces the result/response appropriate for the application. The HTTP response might be a redirect, a rendered result, or another configured response.

Conversely, an HTTP request returning `200 OK` does not prove the root flow has ended: the request may have merely rendered a `view-state`, pausing the execution to wait for the next interaction.

## 5. Root Flow Termination vs. Subflow Termination

This is the most critical distinction when working with `end-state`.

### 5.1. End-State of a Root Flow

If the root flow `checkout` enters `completed`:

- The root `FlowSession` ends.
- The root `FlowExecution` is no longer active.
- There is no parent flow in the current execution to receive the outcome.
- The repository manages removing the execution/snapshot according to its mechanism and policy.
- The old continuation key is no longer a valid way to resume a terminated execution; a request using the old key may be rejected or handled by the application's expired/stale execution handling.

The final result can be used by the `FlowExecutor` caller or MVC adapter to return a response to the user. Do not confuse terminating a flow execution with destroying the authenticated HTTP session.

### 5.2. End-State of a Subflow

Suppose `checkout` invokes the `payment` flow via a `subflow-state`. When `payment` enters `paid`:

- Only the `FlowSession` of `payment` ends.
- The `paid` outcome is returned to the parent flow's `subflow-state`.
- The parent flow selects a transition based on the outcome.
- The root execution remains active, unless the parent flow subsequently enters an end-state of its own.

```mermaid
sequenceDiagram
    participant C as checkout (root session)
    participant P as payment (subflow session)
    C->>P: Invoke subflow payment
    P->>P: authorize
    P->>P: end-state paid
    P-->>C: Outcome paid (+ output if any)
    C->>C: Transition on=paid
    C->>C: reviewReceipt
    C->>C: end-state completed
    Note over C: Root execution terminates here
```

A parent flow can continue after a subflow ends with `paid`, `declined`, or `cancelled`. A subflow returning an outcome does not automatically dictate that the parent flow must terminate.

## 6. Passing Outcomes and Outputs from Subflow to Parent Flow

**Outcome** and **output data** are related yet distinct concepts:

- Outcome is the ID of the end-state where the subflow terminated, e.g., `paid`.
- Output consists of values published by the end-state for the parent flow to use, e.g., `paymentReference` or `approvedAmount`.

In the child flow, outputs can be declared on an end-state:

```xml
<end-state id="paid">
    <output name="paymentReference"
            value="flowScope.paymentReference" />
    <output name="approvedAmount"
            value="flowScope.approvedAmount" />
</end-state>

<end-state id="declined" />
```

In the parent flow:

```xml
<subflow-state id="takePayment" subflow="payment">
    <input name="orderId" value="flowScope.orderId" />

    <transition on="paid" to="receipt">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference" />
        <set name="flowScope.approvedAmount"
             value="currentEvent.attributes.approvedAmount" />
    </transition>

    <transition on="declined" to="paymentDeclined" />
</subflow-state>

<view-state id="receipt">
    <transition on="finish" to="completed" />
</view-state>

<end-state id="paymentDeclined" />
<end-state id="completed" />
```

In the parent flow, the event corresponds to the subflow's outcome. Output values are placed into the event's attributes so transitions can read them via `currentEvent.attributes`. The contract must match names and types between `<output>` in the child and the reader in the parent.

If the subflow terminates with `declined` without declaring outputs, the parent flow can still handle the `declined` outcome without accessing nonexistent attributes.

**Do not pass entire entity/payment objects if only a reference and status are needed.** Outputs should be concise and free of unnecessary sensitive data.

## 7. Listeners Observing Session Termination Timing

`FlowExecutionListener` provides two relevant callbacks:

```java
void sessionEnding(
    RequestContext context,
    FlowSession session,
    String outcome,
    MutableAttributeMap<?> output);

void sessionEnded(
    RequestContext context,
    FlowSession session,
    String outcome,
    AttributeMap<?> output);
```

Meaning:

- `sessionEnding` is called when the session is about to end. The `outcome` parameter indicates which end-state/outcome is terminating; the output map is provided as mutable per the API.
- `sessionEnded` is called after the session has ended. The output map in this callback is provided via the read-only `AttributeMap` interface.
- Both callbacks apply to flow sessions, so subflows also generate their own callbacks.
- Use `session.isRoot()` to distinguish a root session from a child session when gathering metrics.

Example listener recording metadata only:

```java
package com.example.checkout.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.webflow.execution.FlowExecutionListenerAdapter;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.binding.collection.AttributeMap;
import org.springframework.binding.collection.MutableAttributeMap;

public final class SessionEndListener extends FlowExecutionListenerAdapter {

    private static final Logger log =
            LoggerFactory.getLogger(SessionEndListener.class);

    @Override
    public void sessionEnding(
            RequestContext context,
            FlowSession session,
            String outcome,
            MutableAttributeMap<?> output) {

        log.info("flow session ending: flow={}, root={}, outcome={}",
                session.getDefinition().getId(),
                session.isRoot(),
                outcome);
    }

    @Override
    public void sessionEnded(
            RequestContext context,
            FlowSession session,
            String outcome,
            AttributeMap<?> output) {

        log.info("flow session ended: flow={}, root={}, outcome={}, outputKeys={}",
                session.getDefinition().getId(),
                session.isRoot(),
                outcome,
                output == null ? 0 : output.size());
    }
}
```

The example above uses a Web Flow 2.x style API with `FlowExecutionListenerAdapter`. If your project version uses an interface with default methods or a different adapter, check the actual dependency/Javadoc.

Listeners should observe quickly with minimal side effects. Do not use callbacks to submit payments, delete business data, commit transactions, or call slow network APIs. If reliable auditing is needed, write it in the business service/transaction; listeners support telemetry and diagnostics.

## 8. Registering a Listener with `FlowExecutor`

A listener is not invoked automatically just because a bean exists. It must be registered with the `FlowExecutor` that the application actually uses.

XML configuration example:

```xml
<bean id="sessionEndListener"
      class="com.example.checkout.observability.SessionEndListener" />

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="sessionEndListener"
                          criteria="checkout,payment" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

`criteria` specifies which flow definitions the listener applies to per the configuration. If you want to observe both the root flow and subflows, ensure the listener is attached with the right scope and verify child session callbacks within the execution. A listener attached to the `checkout` execution can observe the subflow session lifecycle of that execution; if the subflow is also run as a root flow elsewhere, register matching criteria for that case.

With Java configuration in the `AbstractFlowConfiguration` style of Web Flow 2.x, listeners can be configured via a builder:

```java
@Bean
public SessionEndListener sessionEndListener() {
    return new SessionEndListener();
}

@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .addFlowExecutionListener(sessionEndListener(), "checkout,payment")
            .build();
}
```

This is an excerpt assuming the configuration class already defines `flowRegistry()` and the MVC beans use this same executor. Exact builder syntax may vary across versions; consult the Javadoc of the version in use.

## 9. `end-state` Does Not Mean Business Cleanup

An `end-state` closes the flow session from a control perspective. It **does not automatically do** any of the following:

- Roll back a committed database transaction.
- Cancel an order, release tickets, or restore inventory.
- Void a payment gateway authorization/hold.
- Delete uploaded files or temporary resources in object storage.
- Send notification emails or publish events to other systems.
- Invalidate the HTTP session, log out, or delete data belonging to other flows.

If a user clicks `cancel` before confirming, the application may need an action that calls a service to release a reservation or void a hold before transitioning to end-state `cancelled`. If payment has already been committed, you cannot "roll it back" simply by entering a different end-state; a business refund/compensation workflow is required.

A common design:

```xml
<action-state id="releaseReservation">
    <evaluate expression="reservationService.release(flowScope.reservationId)" />
    <transition on="success" to="cancelled" />
    <transition on="error" to="cancellationFailed" />
</action-state>

<end-state id="cancelled" />
<end-state id="cancellationFailed" />
```

This is a simplified example: in a real application, handle retries/idempotency and prevent the cancellation action from running repeatedly and causing inconsistencies. An end-state should only be entered once the business action yields a result matching the outcome the flow announces.

## 10. `end-state` and Other States

| Element | Ends Flow Session? | Meaning |
|---|---|---|
| `view-state` | No | Displays a view, typically pauses waiting for an event |
| `action-state` | Not by itself | Runs an action and transitions based on the outcome event |
| `decision-state` | Not by itself | Branches based on a condition |
| `subflow-state` | Does not end root session | Invokes a child flow; when child ends, parent flow continues |
| `end-state` | **Yes** | Terminates the current flow session |

`subflow-state` is not an end-state: it is a control state that temporarily transfers the parent flow to a child flow. When the subflow returns a result, the parent transition runs. Conversely, a root flow's end-state terminates the current journey.

Also distinguish `end-state` from `paused`: paused means the execution is waiting for the next request/event; ended means the session is finished. A response rendering a view does not terminate the session.

## 11. Termination Timing Across Typical Scenarios

| Scenario | Which Flow Session Ends? | Root Execution |
|---|---|---|
| Root `checkout` enters `completed` | Root `checkout` | Terminates |
| Root `checkout` enters `cancelled` | Root `checkout` | Terminates |
| Subflow `payment` enters `paid` | `payment` session | Still active; `checkout` receives outcome |
| Subflow `payment` enters `declined` | `payment` session | Still active; `checkout` can allow retry |
| User is at a `view-state` | No session ended yet | Paused / waiting to continue |
| Action throws exception before `end-state` | Cannot conclude session ended cleanly | Depends on exception handler / recovery |
| HTTP session expires | Does not mean the engine entered an `end-state` | Execution may no longer be recoverable |
| Browser tab closed | Does not automatically enter an `end-state` | May persist until repository/session expires |

This helps classify metrics and logs accurately: the count of `sessionEnded` does not necessarily equal completed root executions, and expired HTTP sessions do not necessarily equal flows ending with a business outcome.

## 12. Testing Termination Timing

Use a parent flow `checkout` and subflow `payment` like in section 6. Test both the outcomes and which session terminates.

| Scenario | Expectation |
|---|---|
| `checkout` enters `completed` | Root session ends, outcome `completed` |
| `checkout` enters `cancelled` | Root session ends, outcome `cancelled` |
| `payment` enters `paid` | `payment` session ends; `checkout` receives `paid` and continues |
| `payment` enters `declined` | `payment` session ends; `checkout` can return to review |
| `paymentReference` output declared | Parent receives attribute with exact name and type |
| Output missing | Parent must not assume the key exists |
| Exception before `end-state` | Listener does not falsely record outcome as `completed` |
| Browser refresh on a `view-state` | Session does not end merely due to refresh |
| HTTP session timeout | Does not report `cancelled` outcome without a corresponding flow `end-state` |

In listener tests, you can record tuples:

```text
(session.isRoot(), session.getDefinition().getId(), outcome)
(true,  "checkout", "completed")
(false, "payment",  "paid")
```

These tuples illustrate the difference between root and subflow sessions. In real tests, launch the execution, send events, and assert outcomes/states; do not just invoke the listener directly without the flow runtime if your goal is to verify lifecycle behavior.

Key testing checkpoints:

1. Root `end-state` actually terminates the execution.
2. Subflow `end-state` terminates only the child session.
3. Parent transitions receive the right outcome.
4. Output mappings supply only declared data.
5. `sessionEnding` occurs before `sessionEnded` per the lifecycle contract.
6. No business side effects execute repeatedly on retry.
7. Continuation keys from a terminated root execution cannot be reused as an active execution.

## 13. Common Design Mistakes

**Mistake 1 — Thinking every `end-state` ends the entire execution.** Only the root session's `end-state` ends the root execution. A subflow's `end-state` returns an outcome to the parent flow.

**Mistake 2 — Using `completed` as a catch-all state for every outcome.** Outcomes should distinguish success, cancellation, and rejection so the parent flow/caller can act properly.

**Mistake 3 — Reading attributes in the parent without declaring `<output>`.** Outcomes and outputs are separate; only read keys that the `end-state` actually publishes.

**Mistake 4 — Assuming `end-state` rolls back the database automatically.** Transactions belong to services/transaction managers; `end-state` only closes the flow session.

**Mistake 5 — Counting `sessionEnded` as root completions without checking `isRoot()`.** Subflows also terminate sessions and trigger their own callbacks.

**Mistake 6 — Calling payment APIs inside a `sessionEnding` listener.** Lifecycle callbacks are not a substitute for business actions with transactions, retries, and idempotency.

**Mistake 7 — Treating HTTP session timeout as a `cancelled` flow outcome.** Infrastructure expiration and `end-state` termination are two different events.

**Mistake 8 — Clearing scoped data too early.** Output expressions may need data before the session closes; test mappings and the order of actions/teardown.

**Mistake 9 — Ending the parent flow immediately when a subflow returns.** Only do so if the business journey is complete; if a receipt/confirmation step remains, let the parent continue.

## 14. Hands-on Exercise

Build a `checkout` flow with `review`, calling a `payment` subflow. The subflow has two end-states `paid` and `declined`. The root flow has two end-states `completed` and `cancelled`.

Implement:

1. When the user confirms, enter the `payment` subflow.
2. If `payment` returns `paid`, receive `paymentReference` and transition to the `receipt` view.
3. From `receipt`, the user clicks `finish` so the root flow enters `completed`.
4. If `payment` returns `declined`, return to `review` to choose another method.
5. If the user cancels on `review`, run an action to release the reservation before entering `cancelled`.
6. Attach a listener recording `sessionEnding`/`sessionEnded`, distinguishing `session.isRoot()`.
7. Verify that after `paid`, the `payment` session has ended while the `checkout` execution remains active; only after `completed` does the root execution terminate.

Self-check questions:

- How many flow definitions are there?
- How many flow sessions are created when `checkout` invokes `payment` once?
- Does outcome `paid` mean the root execution is complete?
- Is the authenticated HTTP session terminated when `checkout` enters `completed`?
- Which callbacks are appropriate for recording when a session is about to end and when it has ended?

**Hint:** there are two definitions (`checkout` and `payment`); when `payment` is invoked, there is a root session `checkout` and a child session `payment`; `paid` ends only the child; the authenticated HTTP session is independent; use `sessionEnding` and `sessionEnded` according to their purpose.

## 15. Key Takeaways

`end-state` is the termination point of an **active flow session**, and its ID becomes the outcome. If the session is the root, the flow execution ends; if it is a subflow, the parent flow receives the outcome/output and continues along the declared transition. Listeners can observe before and after session termination via `sessionEnding` and `sessionEnded`.

When designing, keep four things distinct: **ending a flow session**, **ending a flow execution**, **ending an HTTP session**, and **completing a business transaction**. They may relate within a journey, but they are never automatically synonymous. Clear outcomes, minimal output mappings, and root/subflow testing help applications terminate at the right time while preserving the parent flow's ability to continue.

### References

- [Spring Web Flow 2.5.x — Defining flows: End states](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html) — declaring `end-state` and output mappings.
- [Spring Web Flow 2.5.x — FlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecutionListener.html) — `sessionEnding` and `sessionEnded` callbacks.
- [Spring Web Flow 2.5.x — FlowSession API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowSession.html) — root/subflow sessions and session state.
- [Spring Web Flow 2.5.x — FlowExecution API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecution.html) — state of an execution run.
- [Spring Web Flow 2.5.x — Subflow state](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html) — passing input, receiving subflow outcome and output.
