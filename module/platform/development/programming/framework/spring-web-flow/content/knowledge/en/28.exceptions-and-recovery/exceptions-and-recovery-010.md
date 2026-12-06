# Deciding Whether to Retry, Go Back, or End the Journey

A multi-step flow does not always travel straight from start to finish. When calling a service, the user may enter invalid data, a resource may have changed, an external system may become temporarily unresponsive, or an unrecoverable error may occur. Good flow design must decide clearly in each scenario: allow retrying the operation, take the user back to a step that needs editing, or end the execution.

Spring Web Flow provides states, events, transitions, and exception handlers to model these decisions. The flow orchestrates the journey and user feedback; the service handles business rule verification, transactions, safe retries, and side effects. Not every exception should be treated as a reason to retry, nor should navigating back to a state be treated as rolling back committed data.

## 1. Three Recovery Directions and Their Purposes

| Handling Direction | When Appropriate | Behavior in Flow |
|---|---|---|
| **Retry** | Transient error, operation can safely repeat, and attempts remain | Re-run action or re-call service per retry policy |
| **Back** | User can fix data, choose another option, or reconfirm updated details | Transition to an appropriate `view-state` and reload necessary data |
| **End** | User cancels, request cannot proceed, or terminal state reached | Transition to an `end-state` and finish the flow execution |

Decisions should rest on error type and business status. For example, a shipping service timeout may permit retry; an address outside the delivery zone should return to address selection; a cancelled order or a user lacking permissions requires stopping the journey.

```mermaid
flowchart TD
    A[Execute action] --> B{Classify outcome}
    B -->|Success| C[Proceed to next state]
    B -->|Transient error, safely repeatable| D{Attempts remaining?}
    D -->|Yes| E[Retry action]
    E --> A
    D -->|No| F[Show recovery choices or end]
    B -->|Data needs editing| G[Return to appropriate view-state]
    B -->|Cannot proceed / cancel| H[Transition to end-state]
    B -->|Unexpected technical error| I[Flow exception handler or error boundary]
```

## 2. Classify Errors Before Choosing a Direction

Never base a retry decision solely on whether an exception was thrown. Classify by cause, recoverability, and whether the operation may already have caused side effects.

| Situation Group | Examples | Usually Appropriate Direction |
|---|---|---|
| Input validation | Missing email, end date before start date | Stay on view or return to input step |
| Business rule unsatisfied | Order expired, promo code invalid | Go back to choose another option or end |
| Transient infrastructure error | Timeout, temporary external error, dropped connection | Bounded retry if operation is safe |
| Concurrency conflict | Optimistic lock failed, stock just taken by someone else | Reload data, return to review step, and require reconfirmation |
| Permission or auth error | User lost permission, login session expired | Route to appropriate auth step or end |
| Programming/config error | Null pointer, wrong flow ID, missing bean | Log error, handle via exception handler/error boundary; never blindly retry |

One error can span multiple layers. For instance, a timeout while sending a payment request does not tell you for sure whether the provider received the transaction. Before retrying, the service must query transaction status or use an idempotency key to prevent duplicate charges.

## 3. Model Business Outcomes as Events

Anticipated cases should be represented as meaningful events so the flow picks transitions. For example, an order-submission action can return `success`, `rejected`, or `retryableFailure`.

```xml
<action-state id="submitOrder">
    <evaluate expression="submissionAction.execute(flowRequestContext)" />
    <transition on="success" to="confirmation" />
    <transition on="rejected" to="reviewOrder" />
    <transition on="retryableFailure" to="retryDecision" />
    <transition on="retryLimitReached" to="failed" />
</action-state>

<view-state id="retryDecision" view="retryDecision">
    <transition on="retry" to="submitOrder" />
    <transition on="back" to="reviewOrder" />
    <transition on="cancel" to="cancelled" />
</view-state>

<end-state id="confirmation" />
<end-state id="cancelled" />
<end-state id="failed" />
```

This example illustrates the flow structure. `submissionAction` returns an event based on classified outcomes; the flow explicitly defines destinations for each event. The `retryDecision` view can show a message, attempt count, and options to continue, go back, or cancel.

Never let a view submit an arbitrary target state name for navigation. Users only pick events belonging to the `view-state` contract, and the flow definition governs whether that event has a valid transition.

## 4. Handle Anticipated Errors Inside Actions

An action can catch known business or transient errors to translate them into events. Catch only exception types the application knows how to handle properly; unexpected errors should proceed to the exception handler.

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class SubmissionAction implements Action {
    private static final int MAX_ATTEMPTS = 3;

    private final SubmissionService submissionService;

    public SubmissionAction(SubmissionService submissionService) {
        this.submissionService = submissionService;
    }

    @Override
    public Event execute(RequestContext context) {
        Integer previous = (Integer) context.getFlowScope().get("submitAttempts");
        int attempt = previous == null ? 0 : previous;
        attempt++;
        context.getFlowScope().put("submitAttempts", attempt);

        SubmitCommand command = (SubmitCommand)
                context.getFlowScope().get("submitCommand");
        String idempotencyKey = (String)
                context.getFlowScope().get("submissionIdempotencyKey");

        try {
            submissionService.submit(command, idempotencyKey);
            return new Event(this, "success");
        } catch (TemporaryGatewayException ex) {
            if (attempt < MAX_ATTEMPTS) {
                context.getFlowScope().put("retryMessageCode", "submission.temporarilyUnavailable");
                return new Event(this, "retryableFailure");
            }
            return new Event(this, "retryLimitReached");
        } catch (BusinessRuleViolationException ex) {
            context.getMessageContext().addMessage(new MessageBuilder()
                    .error()
                    .code(ex.getMessageCode())
                    .defaultText("The order cannot be submitted with the current information.")
                    .build());
            return new Event(this, "rejected");
        }
    }
}
```

`SubmissionService`, `SubmitCommand`, `TemporaryGatewayException`, and `BusinessRuleViolationException` are illustrative types to define per application. The example caps total attempts at three, including the first attempt. `submissionIdempotencyKey` must be generated for one business operation and kept stable across retries of that same operation; never create a new key on each resubmission.

The action does not catch `Exception` or `Throwable` generically. If the database fails due to misconfiguration, code hits a programming bug, or the system hits an unrecoverable case, the error must be logged and handed to the exception handler. Swallowing exceptions and returning `success` or `rejected` hides the real cause.

## 5. Retries Must Be Bounded and Safe to Repeat

Retrying can help a transient outage recover, but it can also double side effects or worsen overload. Before permitting a retry, answer three questions:

1. **Is the error transient?** Timeouts or temporary service outages may recover; invalid data, missing permissions, or violated business rules usually will not vanish by calling again.
2. **Is the prior call's outcome known?** If the request reached the target system yet the response dropped, the operation may already have succeeded. Query status or use an idempotency key.
3. **Is retry budget left?** Cap attempt counts, total elapsed time, and intervals between attempts to prevent infinite loops.

A retry policy should specify:

- Maximum attempts, clearly stating whether the initial call counts or only retries.
- Which exception groups or response codes allow retrying.
- Per-call timeouts and total journey deadlines.
- Exponential backoff intervals, optionally with jitter so concurrent requests do not retry simultaneously.
- Early exit conditions when errors become permanent or the user cancels.
- How to log and display status to the user.

For user-triggered retries, you can wait for the next request instead of holding the HTTP request open. For automatic retries, use bounded retry mechanisms in a service or background processor. Never call `Thread.sleep` inside a flow action to wait between retries; that blocks server threads while the user receives no feedback.

### Idempotency and Duplicate Execution Prevention

Idempotency means resending the same logical request creates no extra side effects beyond the first execution's result. For example, sending the same idempotency key for a payment operation must return the known result or in-progress status rather than charging again.

The service should verify keys in consistent storage, typically via a request record with a unique constraint or provider-supported idempotency mechanism. Keeping the key only in flow scope does not stop duplicates if the session expires or a request hits another node. Protection must live in the business/data layer.

If an operation creates a new resource, use a unique request ID and store the outcome under that ID. On retry, the service looks up the request ID before creating a new resource. When calling external systems, understand the provider's idempotency policies and key retention windows.

## 6. When Should You Go Back to a Previous State?

Going back is appropriate when the user can adjust inputs or pick another option to continue. Examples:

- Delivery address falls outside service area: go back to address selection.
- Promo code expired: go back to review to remove or swap the code.
- Data changed due to someone else's update: reload fresh data, show differences, and ask for reconfirmation.
- Form missing field or invalid format: keep the user at the current `view-state` and show field-level messages.

Never go back to a state just to disguise a technical error. If the database is unreachable, re-showing the form as if input were wrong confuses users. Report the temporary disruption, allow safe retry when appropriate, or move to a proper error state.

### Back Transitions vs. Browser Back Button

A transition with a `back` event is an explicit navigation step defined in the flow:

```xml
<view-state id="reviewOrder" view="reviewOrder">
    <transition on="back" to="editOrder" />
    <transition on="confirm" to="submitOrder" />
</view-state>
```

This is an explicit user choice in the UI. It differs from the browser's Back button, which can reload an older URL or execution snapshot. Never rely on browser history as a business rollback mechanism.

When returning to an earlier state, consider what data must be reloaded. If database state may have changed, call services for fresh data instead of reusing an old entity or DTO unchecked. If the user edits the command so it becomes a new business operation, reset retry counters and generate a new idempotency key for the new operation.

## 7. End the Flow When You Cannot or Need Not Continue

`end-state` marks flow completion. Appropriate cases include:

- The user explicitly cancels the journey.
- The operation completed and the final result is confirmed.
- The request is no longer valid and no suitable recovery choice exists.
- Security policy requires halting processing.
- Retry attempts are exhausted and the application cannot safely proceed.

Example:

```xml
<end-state id="completed" />
<end-state id="cancelled" />
<end-state id="failed" />
```

The flow can transition to `completed` after the service confirms success, `cancelled` when the user cancels, or `failed` when the journey cannot recover. Depending on the app, an end state can expose outputs so the caller receives a result code or necessary business identifier.

Ending a flow only terminates Spring Web Flow's execution. It does not automatically roll back committed transactions, delete created records, or refund successful payments. If an earlier step already produced side effects, cancelling later requires an explicit compensating operation in the service/domain layer.

For instance, if the system already reserved a seat and the user cancels payment, the service may need to release the seat. If a payment was captured, a refund workflow is needed. Never assume transitioning to `end-state cancelled` automatically reverses those actions.

## 8. Use `FlowExecutionExceptionHandler` for Unexpected Errors

Expected business outcomes should become events. Exceptions unhandleable in an action can be delegated to a flow-level exception handler. Spring Web Flow supports `FlowExecutionExceptionHandler`; an implementation such as `TransitionExecutingFlowExecutionExceptionHandler` can map exception types to states in the flow.

Example handler bean configuration:

```xml
<bean id="flowExceptionHandler"
      class="org.springframework.webflow.engine.support.TransitionExecutingFlowExecutionExceptionHandler">
    <property name="exceptionMappings">
        <props>
            <prop key="com.example.SessionExpiredException">restartRequired</prop>
            <prop key="com.example.OrderNotFoundException">failed</prop>
        </props>
    </property>
</bean>
```

Attaching the handler to a flow definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="reviewOrder">
    <exception-handler bean="flowExceptionHandler" />

    <view-state id="reviewOrder" view="reviewOrder">
        <transition on="confirm" to="submitOrder" />
    </view-state>

    <view-state id="restartRequired" view="restartRequired" />
    <end-state id="failed" />
</flow>
```

Exception classes and state IDs in the example are illustrative. Target states must exist in the flow. Configuration and package APIs must match your Spring Web Flow version. You can write a custom handler when more complex classification, logging, correlation IDs, or specialized recovery policies are needed.

Never map all exceptions to the same `retry` state. Session expiration, order not found, authorization failures, and programming bugs require different handling. If a handler cannot handle an exception, let the error propagate to the appropriate error boundary rather than turning it into a fake outcome.

## 9. Transaction Rollback and Recovery

Retrying is safe only when the transaction state of the prior attempt was handled properly. With Spring `@Transactional`, transactions typically roll back by default when a method exits via an unchecked exception (`RuntimeException` or `Error`); checked exceptions do not roll back automatically unless `rollbackFor` or a matching rule is configured.

Example:

```java
@Transactional(rollbackFor = ExternalServiceException.class)
public SubmissionResult submit(SubmitCommand command) throws ExternalServiceException {
    // Perform database changes and integration calls per business design.
}
```

If a service catches an exception and does not rethrow it, the transaction can still commit unless marked rollback-only. Thus, never swallow exceptions merely so the action can return a generic event. Define clearly which exceptions are business results, which must roll back, and which allow retrying.

Never hold a database transaction open while waiting for a user to decide retry/back. Each service call should be a short unit of work. If a process spans multiple separate commits and requires recovery when a later step fails, design business states and compensating actions (saga/compensation) rather than expecting one transaction to span multiple `view-state`s.

## 10. Handling Errors When Data Has Changed

A common multi-step flow error occurs when data changes between displaying the form and user confirmation. For example, another user updates an order or stock runs out. Usually this cannot be solved by resubmitting the exact same request.

With optimistic locking, the service can detect a version mismatch. When that happens:

1. The update transaction fails and rolls back per configuration.
2. The action recognizes the known conflict error or the service returns a conflict result.
3. The flow returns to the review state or a conflict notification state.
4. The service loads current data for the user to inspect again.
5. The user reconfirms or alters their selection before trying a new operation.

Never blindly retry the exact same stale command after an optimistic lock conflict. Input data may no longer fit the new state. Refresh and ask the user to decide.

## 11. Messages, Logs, and Data for Recovery

Users need messages clear enough to know the next step, while logs need enough information for operations teams to diagnose issues. Do not serve the same raw content for both purposes.

- Display friendly messages, e.g., "The service is busy; you can try again in a few minutes."
- Store stable error codes in flow scope or message context if the view formats by locale.
- Log exception type, flow ID, state ID, execution/correlation ID, attempt count, and needed business IDs.
- Never log passwords, access tokens, secret session identifiers, payment details, or full sensitive form contents.
- Keep detailed technical diagnostics in controlled logs; never expose stack traces or internal details to users.

If attempt counts must stay in the flow, use `flowScope.submitAttempts`. This is execution orchestration data, not a durable deduplication counter. For operations risking duplicate side effects, idempotency state must be enforced in the service/database or target system.

## 12. Testing Recovery Branches

Tests should verify more than the happy path. Cover every outcome group and transaction boundary:

1. **Success:** action returns `success`; flow reaches the proper end or confirmation state.
2. **First transient failure:** action returns `retryableFailure`; flow displays retry option.
3. **Successful retry:** next attempt completes; flow produces no duplicate side effects.
4. **Retries exhausted:** action returns `retryLimitReached`; flow moves to error or end state per policy.
5. **Business error:** action returns `rejected`; message renders and user can edit data.
6. **Go back:** `back` event routes to the right `view-state` and required data reloads.
7. **Cancel:** `cancel` event ends flow; already committed side effects undergo compensation if required.
8. **Unexpected exception:** exception handler maps configured error types to target states; unmapped errors reach the proper error boundary.
9. **Repeated request:** resubmitting the same idempotency key creates no duplicate transactions or records.
10. **Rollback:** verify unchecked and checked exceptions against declared rollback policies.
11. **Concurrency conflict:** optimistic locking routes the user back to review rather than retrying stale data.
12. **Session or execution expired:** user receives appropriate restart guidance; no transactions or resources remain open.

Have unit tests for service retry/idempotency, event-classifying actions, and integration tests for flow transitions/exception handlers. Tests that only mock actions without running the flow will miss absent transitions or wrong target states.

## 13. Common Design Mistakes

- **Retrying every exception:** data, authorization, or programming bugs do not fix themselves on retry. Retry only identified transient errors.
- **Unbounded retries:** can create loops and overload systems. Set attempt caps, timeouts, and total deadlines.
- **Retrying non-idempotent operations:** can create orders or charge payments multiple times. Use idempotency keys and check status before re-executing.
- **Using Back as a rollback:** transitions only change navigation. Committed data requires compensation if business rules demand it.
- **Ending the flow while ignoring side effects:** `end-state` does not automatically refund money, release reservations, or delete saved records.
- **Catching and swallowing exceptions:** transactions may commit unexpectedly and root causes vanish. Classify errors and define clear rollback rules.
- **Mapping every exception to one state:** users receive misleading guidance and operational failures stay hidden. Map by error class.
- **Holding transactions while waiting for user input:** holds locks and connections far too long. Keep each business action in a short transaction.
- **Keeping retry counts only in the UI:** requests can be tampered with or executions restored. Retry limits must be checked on the server.
- **Retrying stale data after a conflict:** the old command may no longer be valid. Reload data and require confirmation.

## 14. Guiding Principles

1. Classify errors into validation, business, transient, conflict, authorization, and unexpected failures.
2. Use events for expected business outcomes; use flow exception handlers for exceptions needing flow-level mapping.
3. Retry only transient errors and idempotent operations; cap attempts and duration.
4. Use explicit `back` transitions when users need to edit or reconfirm data.
5. Use `end-state` for completed, cancelled, or uncontinuable journeys.
6. Do not treat back/end as rollback; design compensation for committed side effects.
7. Keep transactions short and configure rollback rules appropriate to exception types.
8. Log with correlation IDs without leaking sensitive data.
9. Test retry, back, end, exception mapping, idempotency, rollback, and data conflicts.

Spring Web Flow lets you model recovery using explicit events and transitions. When retries are reserved for safely repeatable transient errors, back sends users to the right step to fix inputs, and `end-state` closes uncontinuable journeys, the application handles errors under control while protecting business and data consistency.
