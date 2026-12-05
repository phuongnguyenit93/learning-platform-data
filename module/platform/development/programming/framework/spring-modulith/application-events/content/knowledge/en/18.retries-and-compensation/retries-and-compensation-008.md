# Manual handling

In a Spring Modulith system, an application event can be delivered to multiple listeners belonging to different modules. The Event Publication Registry stores publication state so the application can tell which listeners have completed and which publications remain unfinished. When a listener experiences prolonged failures, business data changes, or an external side effect has occurred partially, operations teams sometimes need manual intervention to restore the proper business state.

Manual handling is an intentional operational action on an identified publication or business workflow. The operator must find the right listener and event, understand what side effects already occurred, and then choose either a retry or a compensating action. The goal is to restore business consistency and preserve an audit trail of the decision.

## 1. When is manual handling needed?

Most transient errors should be handled by automatic retry mechanisms. For instance, a database or internal service briefly going down can recover without operator intervention. Manual handling is appropriate when automation cannot decide the next step on its own or when an authorized person must evaluate the business impact.

Common situations include:

- **Prolonged errors:** a listener keeps failing because a dependent service is down, out of quota, or misconfigured.
- **Data no longer valid:** an old event references changed data, a deactivated business code, or a new rule that no longer permits the original operation.
- **Payload compatibility error:** a newer listener cannot read payloads stored by a previous application version.
- **Partial side effects:** an external service received the request, but the application lost connection before getting the response or before the publication was marked completed.
- **Business decision required:** an order must be canceled, a payment must be refunded, or reserved stock must be released after another step could not proceed.

Not every incomplete publication requires human action. A newly created publication may simply be waiting for an asynchronous listener to process it. Use publication age, dependency health, and business time thresholds to distinguish normal latency from an incident needing investigation.

## 2. Distinguishing retry and compensation

Retry and compensation solve two different situations. Choosing the wrong action can create duplicate side effects or corrupt business state.

| Criterion | Retry | Compensation |
| --- | --- | --- |
| Purpose | Re-execute unfinished work. | Create a new business action to offset effects that already occurred. |
| Appropriate condition | Root cause is fixed and the operation can re-run safely. | Original workflow cannot or should not continue; business must return to an acceptable state. |
| Example | Resend a stock reservation request after the inventory service comes back up. | Release reserved stock when an order is canceled. |
| Result | Listener gets a chance to complete the unfinished publication. | A new transaction or event records the compensating action. |

Retry does not mean re-running the entire order-creation transaction. With the Event Publication Registry, publications are tracked per listener. When only the inventory listener failed, retrying targets that corresponding publication; the notification listener that already succeeded does not need to be called again just because another listener failed.

Compensation is also not rolling back a committed transaction. Once a payment has been collected or a shipment dispatched, the system cannot pretend the event never happened. It must record a new action, such as a refund request or a delivery cancellation request, with its own state and history.

## 3. Investigation process before acting

Before retrying or compensating, gather enough information to connect the publication to the current business state.

1. **Identify the publication:** obtain the publication ID, event type, target listener, and publication timestamp. With a relational registry, incomplete publications can be queried using authorized observability tools.
2. **Read the error cause:** correlate listener logs, trace/correlation IDs, downstream errors, and the application version processing the event.
3. **Check business state:** verify the current state of the order, payment, reservation, or shipment. Do not infer business state solely from a publication being incomplete.
4. **Check external side effects:** determine whether the API or broker received the request, which idempotency key was used, and whether a partner transaction ID exists.
5. **Choose an action:** retry if the work is still valid and safely repeatable; compensate if a new business transition is needed; continue investigating if side effects remain uncertain.
6. **Record the decision:** save the operator, reason, selected target, timestamp, reference ID, and verification outcome.

Payload data may contain personal information or business secrets. Display only fields needed for investigation, restrict access permissions, and avoid dumping full payloads into logs or alert messages.

## 4. Selective retry with the Event Publication Registry

Spring Modulith provides `IncompleteEventPublications` for the application to query and resubmit failed publications. In versions supporting this API, `resubmitFailedPublications(Predicate<EventPublication>)` allows selecting publications by condition instead of resubmitting the entire failure group.

The following example illustrates an internal service selecting only `OrderPlaced` publications belonging to a specific order:

```java
import java.util.UUID;

import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.stereotype.Service;

@Service
class PublicationRecoveryService {

    private final IncompleteEventPublications publications;

    PublicationRecoveryService(IncompleteEventPublications publications) {
        this.publications = publications;
    }

    public void retryOrder(UUID orderId) {
        publications.resubmitFailedPublications(publication ->
                publication.getEvent() instanceof OrderPlaced event
                        && event.orderId().equals(orderId));
    }
}
```

This is an example of filtering publications by event. In a real application, also filter by target listener if business rules require it, verify that the root cause has been fixed, and gate the operation behind operator authorization. Exact APIs and configuration must match the Spring Modulith version in use.

Before exposing a retry action in an admin UI or internal endpoint, provide a preview step listing matching publications. Operators should see the event type, listener ID, publication timestamp, and related business ID to confirm the exact targets. For bulk operations, cap batch sizes and allow splitting by listener or time window.

Never run raw SQL to modify `COMPLETION_DATE`, alter listener IDs, or delete incomplete rows to force the registry to change state. These columns belong to the framework's publication management mechanism; direct edits can cause events to be skipped, misdelivered, or lose recovery traces. Use the registry's public API and adapter-provided migrations/schemas.

## 5. Designing safe retry operations

Retries can invoke a listener multiple times for the same event. There is a critical window: the listener may complete its side effects, yet the process stops before the registry marks the publication completed. On resubmission, the listener runs again even though part or all of the work finished previously.

Therefore, listeners and downstream systems must support idempotency:

- Use the event ID or a stable business key as an idempotency key.
- Place unique constraints on creating reservations, payment captures, or notification deliveries where appropriate.
- When calling external APIs, send the same idempotency key across attempts for the same operation.
- Check state before transitioning and run checks/updates inside an appropriate transaction.
- Record partner transaction IDs to reconcile when a timeout leaves it unclear whether the request succeeded.

Do not generate a new event ID on each retry if doing so causes the target system to treat each attempt as a distinct business action. Distinguish the original event's identifier from the identifier of a new compensating action.

If the failure stems from an incompatible payload, fix or deploy support for reading the old payload before retrying. If the failure is invalid business data, resending the same payload usually just generates more error logs and system load. Instead, decide whether to fix data via a controlled process, emit an appropriate new event, or execute compensation.

## 6. Compensation as a new business operation

In a multi-step workflow, each module may have committed its own data and side effects. When a later step cannot continue, the system must issue compensating actions corresponding to the steps already completed.

Example of an order that reserved stock and captured payment, but cannot create a shipment:

```mermaid
flowchart TD
    A[OrderPlaced] --> B[InventoryReserved]
    B --> C[PaymentCaptured]
    C --> D{Create shipment succeeds?}
    D -->|Yes| E[Order fulfilled]
    D -->|No| F[Stop forward processing]
    F --> G[Release inventory]
    F --> H[Request payment refund]
    G --> I[Record compensation results]
    H --> I
    I --> J[Close or escalate the order case]
```

An orchestrating module can emit compensating events such as `InventoryReleaseRequested` and `PaymentRefundRequested`. The modules owning inventory and payments validate state on their own, perform their operations, and emit result events such as `InventoryReleased` or `PaymentRefunded`.

Example refund-request event:

```java
import java.time.Instant;
import java.util.UUID;

public record PaymentRefundRequested(
        UUID orderId,
        UUID paymentId,
        UUID compensationId,
        String reason,
        Instant requestedAt) {
}
```

`compensationId` uniquely identifies the compensating action. If the same request is delivered again, the payment module can detect that the action was already accepted or completed and avoid refunding twice. Result events should reference `compensationId` so the orchestrator knows exactly which step completed.

Compensation can fail just like a normal operation. For example, a refund request is rejected or the inventory service is down. In that case, the compensating event's own publication must also be tracked, retried, or handled manually. Never mark the entire workflow recovered merely because the compensation request event was published; wait for confirmation results and verify final state.

## 7. Recording and controlling administrative actions

A good operational tool clearly shows the target and consequences before executing an action. Depending on system scale, the tool can be an internal admin screen, an operator command, or an endpoint accessible only on a management network.

Recommended information and controls:

| Component | Purpose |
| --- | --- |
| Publication ID / Compensation ID | Pinpoints the exact job or compensating action. |
| Event type and listener ID | Shows the event type and receiving module handling it. |
| Business reference | Links to the order, payment, reservation, or shipment. |
| Failure reason and last attempt | Clarifies the cause and timestamp of the most recent failure. |
| Pre-action preview | Displays the count and list of targets that will be affected. |
| Operator and reason | Records who acted and why intervention was needed. |
| Result | Records whether it was resubmitted, completed, still failing, or escalated. |

Retry or compensation actions must be protected by authentication and authorization. Restrict permissions by role, require a reason for data-affecting actions, guard against duplicate submissions from repeated clicks, and keep an audit log independent of technical logs. For financial compensation or hard-to-reverse actions, enforce approval steps per organizational business policy.

Never expose a public endpoint allowing arbitrary retries of any publication. If an operational endpoint is needed, restrict by publication ID or controlled filters, validate input, apply rate limits, and log outcomes. Avoid letting callers pass arbitrary class names to select events or listeners.

## 8. Runbook for handling a failed publication

The workflow below can serve as a framework for on-call documentation. Time thresholds and approval roles must be defined by the business-owning team.

### Step 1: Identify scope

- Locate incomplete publications exceeding alert thresholds.
- Identify event type, listener ID, publication ID, and business reference.
- Inspect other publications of the same event to see which modules succeeded.

### Step 2: Determine root cause

- Correlate logs, traces, and errors from dependent services.
- Check application version, schema, and payload deserialization compatibility.
- Verify whether the target system already received side effects via idempotency key or transaction ID.

### Step 3: Choose recovery path

- Choose retry when the transient error is fixed and the listener can re-run safely.
- Choose compensation when the business step cannot proceed or already-completed effects must be reversed.
- Escalate when side effects cannot be determined or there is a risk of duplicate transactions.

### Step 4: Execute under control

- Preview the exact selected publications or business records.
- Record the reason, operator, and incident reference ID.
- Execute retry for matching publications or issue new compensation commands.
- For batches, split into small groups and verify results per group before continuing.

### Step 5: Verify and close the incident

- Confirm the publication is marked completed by the registry after the listener succeeds.
- Verify business state and side effects in the target system.
- Confirm all required compensation steps have reached final outcomes.
- Document root cause, decision, operator, and lessons to feed back into alerts or tests.

## 9. Testing manual operational capabilities

Beyond listener tests, test the incident-handling path to ensure operators can select the right targets without duplicating side effects.

- **Selecting the right publication:** filters by event type, business reference, and listener ID select only intended publications.
- **Retry after fixing error:** listener completes, registry updates state, and previously completed listeners are not unintentionally re-invoked.
- **Repeated retry:** the same event resubmitted multiple times creates only one business outcome thanks to the idempotency key.
- **Compensation:** compensating actions create a new transaction/event without erasing the original action's history.
- **Compensation failure:** state still indicates the compensating step is unfinished and can continue being processed.
- **Authorization and audit:** unauthorized users cannot perform actions; every valid intervention records operator and reason.
- **Timeout scenario:** when it is unclear whether an external system received the request, state reconciliation runs before resending.

Integration tests must establish real transaction boundaries for post-commit listeners. A test wrapped in a transaction that rolls back may fail to trigger after-commit flows as in production.

## 10. Mistakes to avoid

- Retrying in bulk without checking root causes, rapidly inflating backlogs and system load.
- Resending the source event to recover a single listener, causing other listeners to repeat already completed side effects.
- Editing or deleting incomplete publication rows directly in the database.
- Treating compensation as rollback and erasing original transaction history.
- Sending refund, stock-release, or shipment-cancellation requests without checking state and idempotency.
- Closing an incident immediately after issuing a compensation command without verifying final results.
- Logging full sensitive payloads into admin logs or granting unrestricted retry permissions.

## Operator checklist

- [ ] Identified the publication, event type, target listener, and related business record.
- [ ] Read the failure cause and verified side effects in external systems.
- [ ] Decided between retry and compensation based on business state.
- [ ] Confirmed the listener or target action has an idempotency mechanism.
- [ ] Previewed scope, verified authorization, and recorded the intervention reason.
- [ ] Monitored registry results and business state after the action.
- [ ] Saved the audit trail and closed the incident only once final state was verified.

Manual handling is part of reliability engineering for cross-module communication. When publications are targeted accurately, retries are controlled, and compensation is modeled as a new business operation, operations teams can recover the system while preserving history and each module's boundary of responsibility.
