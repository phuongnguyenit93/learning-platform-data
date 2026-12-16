# Coordinating Long-Running Workflows with a Process Manager or Saga Across Independent Steps

An order may require reserving inventory, confirming payment, creating a shipment, and sending notifications. Each step typically belongs to a separate service or transaction; it is impossible to keep a single database transaction open across multiple systems. If shipping fails after inventory has been reserved and payment has been authorized, the system must know where it stands, what to do next, and how to handle what has already completed.

A **Saga** breaks a long-running process into local transactions. Each step commits independently and emits an outcome; if the process cannot continue, the system runs appropriate compensating actions. A **Process Manager** persists workflow state and decides the next step upon receiving commands/events. A Process Manager can coordinate an orchestrated saga.

In Clean Architecture, the Domain and Application define policies, contracts, and coordination rules; adapters communicate with message brokers, databases, and external services. This lesson belongs to the **Events and Long-Running Workflows** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, aimed at separating business policies from UI, databases, and frameworks under the Dependency Rule. The focus is **"Coordinating long-running workflows with a process manager or saga across independent steps."**

Examples use a Checkout workflow covering inventory, payment, and shipping. The same principles apply to onboarding, loan origination, application processing, or resource provisioning.

## 1. Why Not Use One Transaction Across Multiple Services?

Suppose Checkout has three steps:

1. Reserve quantities in inventory.
2. Authorize the payment amount.
3. Create a shipping request.

Calling three systems in a single long transaction can hold connections and locks while waiting on the network; one service cannot roll back another service's transaction; and timeouts leave the caller unable to know whether the remote step committed.

A Saga uses **multiple local transactions**. Each service commits its own data and then emits an event or returns a result. The workflow has durable state so it can resume after a restart.

~~~mermaid
flowchart TD
    START["Order submitted"] --> RESERVE["Reserve inventory"]
    RESERVE -->|Reserved| PAY["Authorize payment"]
    RESERVE -->|Rejected| CANCEL["Reject order"]
    PAY -->|Authorized| SHIP["Create shipment"]
    PAY -->|Declined| RELEASE["Release inventory"]
    SHIP -->|Created| DONE["Order confirmed"]
    SHIP -->|Failed| VOID["Void payment authorization"]
    VOID --> RELEASE2["Release inventory"]
    RELEASE2 --> CANCELLED["Order cancelled"]
~~~

This is an orchestration example: a Process Manager knows the sequence of steps and reacts to outcomes. Each service retains ownership of its own transactions and data.

## 2. Distinguishing Saga, Process Manager, and Choreography

| Approach | Who Decides the Next Step? | Best Suited When |
| --- | --- | --- |
| Saga orchestration | Process Manager/Orchestrator | Clear ordering, progress observability, and centralized compensation handling are needed |
| Saga choreography | Services react to each other's events | Short flows with few branches and low ordering coupling |
| General Process Manager | A stateful process coordinating commands/events | Long-lived processes, timeouts, human/user waits, or complex branching |

A Process Manager is the coordinating component; a Saga is the pattern of organizing local transactions and compensations. A Process Manager can be used to execute a Saga.

In choreography, Order Service emits `OrderPlaced`; Inventory listens and emits `InventoryReserved`; Payment listens and emits `PaymentAuthorized`; Shipping listens and emits `ShipmentCreated`. This removes a central coordinator, but when branches, retries, and compensations multiply, the business flow becomes harder to observe.

Do not choose choreography merely to avoid writing an orchestrator. When you need to know "which step an order is waiting on, how many times it retried, and which compensations are still pending," a Process Manager typically makes state transparent.

## 3. Define the State Machine Before Writing Handlers

Do not coordinate via a chain of callbacks without durable state. Define valid states and events upfront.

Example states:

- `PENDING`: request received, inventory not yet reserved.
- `INVENTORY_RESERVED`: inventory reserved.
- `PAYMENT_AUTHORIZED`: payment authorized.
- `SHIPMENT_CREATED`: shipment created.
- `COMPLETED`: workflow finished.
- `COMPENSATING`: executing compensating actions.
- `CANCELLED`: cancelled and compensation finished.
- `MANUAL_REVIEW`: cannot safely recover automatically.

| Current State | Received Outcome | Next Action | New State |
| --- | --- | --- | --- |
| PENDING | InventoryReserved | Authorize payment | INVENTORY_RESERVED |
| PENDING | InventoryRejected | Reject order | CANCELLED |
| INVENTORY_RESERVED | PaymentAuthorized | Create shipment | PAYMENT_AUTHORIZED |
| INVENTORY_RESERVED | PaymentDeclined | Release inventory | COMPENSATING |
| PAYMENT_AUTHORIZED | ShipmentCreated | Confirm order | COMPLETED |
| PAYMENT_AUTHORIZED | ShipmentFailed | Void authorization | COMPENSATING |
| COMPENSATING | CompensationSucceeded | Continue remaining compensation steps | CANCELLED when done |
| COMPENSATING | CompensationFailed | Retry or escalate | MANUAL_REVIEW when automation is exhausted |

Process state must be persisted after each significant transition. When the application restarts, handlers read back the state and continue rather than relying on in-memory process variables.

## 4. Compensation Is a New Business Action, Not a Rollback

A database rollback only undoes uncommitted changes within the same transaction. Compensation is a new command to bring the system to an acceptable state after prior steps have already committed.

| Succeeded Step | Possible Compensation |
| --- | --- |
| Reserve inventory | Release reservation |
| Authorize payment | Void authorization |
| Capture payment | Refund payment, potentially asynchronously |
| Create shipment | Cancel shipment if carrier allows |
| Send email | Cannot recall email; can send a correction notice |

Compensation does not necessarily restore the exact initial physical state. A refund may take time, incur fees, or require manual review. A sent email cannot be rolled back. Therefore, model compensation as part of the business domain with its own states and outcomes.

Compensations typically run in reverse order of completed steps: if shipment fails after payment authorization and inventory reservation, void authorization first and then release inventory. If voiding fails, the order must not be marked fully cancelled.

## 5. Inner Ports and Models

The Application defines commands for the Process Manager and the capabilities it requires. These types carry no broker topics, SDKs, or HTTP requests.

~~~java
// application/workflow/OrderWorkflowState.java
package com.acme.learning.application.workflow;

public enum OrderWorkflowState {
    PENDING,
    INVENTORY_RESERVED,
    PAYMENT_AUTHORIZED,
    SHIPMENT_CREATED,
    COMPENSATING,
    COMPLETED,
    CANCELLED,
    MANUAL_REVIEW
}
~~~

~~~java
// application/workflow/OrderProcess.java
package com.acme.learning.application.workflow;

public record OrderProcess(
        String processId,
        String orderId,
        OrderWorkflowState state,
        String reservationId,
        String authorizationId,
        String shipmentId,
        String failureCode,
        int version) {}
~~~

~~~java
// application/port/out/OrderProcessRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.workflow.OrderProcess;
import java.util.Optional;

public interface OrderProcessRepository {
    Optional<OrderProcess> findById(String processId);
    void save(OrderProcess process); // initialization/test support; transitions use the atomic port below
}
~~~

~~~java
// application/workflow/WorkflowCommand.java
package com.acme.learning.application.workflow;

public sealed interface WorkflowCommand
        permits WorkflowCommand.AuthorizePayment,
                WorkflowCommand.CreateShipment,
                WorkflowCommand.ReleaseInventory,
                WorkflowCommand.VoidAuthorization {
    record AuthorizePayment(String orderId, String processId)
            implements WorkflowCommand {}
    record CreateShipment(String orderId, String processId)
            implements WorkflowCommand {}
    record ReleaseInventory(String reservationId, String processId)
            implements WorkflowCommand {}
    record VoidAuthorization(String authorizationId, String processId)
            implements WorkflowCommand {}
}
~~~

~~~java
// application/port/out/OrderProcessTransitionPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.workflow.OrderProcess;
import com.acme.learning.application.workflow.WorkflowCommand;

public interface OrderProcessTransitionPort {
    // Atomically compare the previous version, persist the new state,
    // and append its durable outbox command; conflict publishes nothing.
    void saveAndEnqueue(OrderProcess process, WorkflowCommand command);
}
~~~

WorkflowCommand expresses intent. Adapters write to an outbox and publishers send messages, make HTTP calls, or invoke internal services. The Process Manager does not know the concrete broker or provider endpoint. The saveAndEnqueue contract requires using the previous version (new version minus one) as a compare-and-set condition; on conflict, neither the new state nor the outbox entry is written. State and outbox record commit in the same local transaction.

In real systems, each command should carry process ID, correlation ID, causation ID, and a stable idempotency key for tracing and duplicate protection.

## 6. Process Manager Coordinates via Events

Handlers receive events, load the process, verify current state, decide the next command, and persist the new state.

~~~java
// application/workflow/OrderProcessManager.java
package com.acme.learning.application.workflow;

import com.acme.learning.application.port.out.*;

public final class OrderProcessManager {
    private final OrderProcessRepository processes;
    private final OrderProcessTransitionPort transitions;

    public OrderProcessManager(
            OrderProcessRepository processes,
            OrderProcessTransitionPort transitions) {
        this.processes = processes;
        this.transitions = transitions;
    }

    public void onInventoryReserved(
            String processId, String reservationId) {
        OrderProcess current = processes.findById(processId)
                .orElseThrow();

        if (current.state() != OrderWorkflowState.PENDING) {
            return; // duplicate or event no longer applicable
        }

        OrderProcess next = new OrderProcess(
                current.processId(), current.orderId(),
                OrderWorkflowState.INVENTORY_RESERVED,
                reservationId, null, null, null, current.version() + 1);

        transitions.saveAndEnqueue(next,
                new WorkflowCommand.AuthorizePayment(current.orderId(), processId));
    }

    public void onPaymentAuthorized(
            String processId, String authorizationId) {
        OrderProcess current = processes.findById(processId)
                .orElseThrow();

        if (current.state() != OrderWorkflowState.INVENTORY_RESERVED) {
            return;
        }

        OrderProcess next = new OrderProcess(
                current.processId(), current.orderId(),
                OrderWorkflowState.PAYMENT_AUTHORIZED,
                current.reservationId(), authorizationId,
                null, null, current.version() + 1);

        transitions.saveAndEnqueue(next,
                new WorkflowCommand.CreateShipment(current.orderId(), processId));
    }

    public void onPaymentDeclined(String processId, String reason) {
        OrderProcess current = processes.findById(processId).orElseThrow();
        if (current.state() != OrderWorkflowState.INVENTORY_RESERVED) return;

        OrderProcess next = new OrderProcess(
                current.processId(), current.orderId(),
                OrderWorkflowState.COMPENSATING, current.reservationId(),
                null, null, reason, current.version() + 1);
        transitions.saveAndEnqueue(next,
                new WorkflowCommand.ReleaseInventory(current.reservationId(), processId));
    }
}
~~~

This snippet illustrates successful transitions and the payment-declined branch. A handler for shipment failure would enqueue a void command; after void succeeds, the next handler enqueues releasing inventory. In a real implementation, the OrderProcessTransitionPort adapter saves state and the outbox command in the **same local transaction**. Publishers may resend messages after a crash; consumers must dedupe.

Do not save state and then call the broker directly as two uncoupled operations.

## 7. Outbox, Inbox, and Idempotency

Message brokers typically provide at-least-once delivery: the same message can arrive multiple times. The network can drop after a consumer commits but before ACK. Therefore, handlers must tolerate duplicates.

**Outbox:** within one database transaction, update state and write an outbox record. A separate publisher reads the outbox and sends messages; upon success, it marks them emitted. If the publisher crashes, unemitted messages remain to be sent again.

**Inbox/deduplication:** the consumer stores processed message IDs together with business changes in a single transaction. If the same ID arrives again, do not re-execute side effects.

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Idempotency keys for commands sent to external services must also be stable per workflow step, e.g., process ID combined with step name authorize-payment. Never generate a new key on each retry; otherwise, a timeout could result in duplicate charges.

The outbox guarantees database changes and publish intent are recorded together. It does not automatically provide exactly-once delivery; consumers still need idempotency.

## 8. Handling Timeouts, Retries, and Uncertain Outcomes

Not every timeout means a step failed. If the Payment Provider receives authorization but the response is lost, the Process Manager cannot know whether the payment was authorized.

| Scenario | Handling |
| --- | --- |
| Definite failure before sending request | Bounded retry with backoff |
| Provider returns explicit decline | Begin compensation per policy |
| Timeout after request may have been sent | Mark outcome unknown; query/reconcile using the same idempotency key |
| Message redelivered | Inbox/deduplication; do not re-run side effects |
| Dependency rate-limited | Backoff with jitter, respect retry-after |
| Retries exhausted | Dead-letter/manual review or compensation based on known state |

Each step can have its own deadline alongside an overall workflow deadline. Upon expiration, the Process Manager transitions to a timeout state or emits a status-check command. Never retry indefinitely; infinite retries amplify outages and hold reservations for too long.

If an external outcome is unknown, do not compensate blindly. First query status by reference/idempotency key; if unable to verify, transition to `MANUAL_REVIEW`.

## 9. Ensuring Safe State Transitions Under Concurrent Events

Two events can arrive simultaneously or out of order. If both read the same version and write, one transition can overwrite the other.

Use optimistic concurrency/versioning:

~~~sql
UPDATE order_processes
SET state = :new_state,
    version = version + 1
WHERE process_id = :process_id
  AND version = :expected_version;
~~~

If the updated row count is 0, the process has changed; reload the state and decide how to handle the event against the new state. Row locks on a single process may be used under high contention, provided transactions remain short.

Beyond version checks, validate allowed transitions. For instance, `ShipmentCreated` cannot move a `CANCELLED` process backward to `COMPLETED`. Late events must be ignored, archived for audit, or routed to reconciliation depending on the contract.

## 10. Testing the Process Manager with Fake Ports

Testing Use Cases/Process Managers does not require a real broker. Fake repositories and command ports verify state transitions, emitted commands, and compensation.

~~~java
package com.acme.learning.application.workflow;

import com.acme.learning.application.port.out.OrderProcessRepository;
import com.acme.learning.application.port.out.OrderProcessTransitionPort;
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderProcessManagerTest {
    static final class RecordingTransition
            implements OrderProcessTransitionPort {
        private final OrderProcessRepository repository;
        private final List<WorkflowCommand> commands = new ArrayList<>();

        RecordingTransition(OrderProcessRepository repository) {
            this.repository = repository;
        }

        @Override
        public void saveAndEnqueue(OrderProcess process, WorkflowCommand command) {
            repository.save(process); // test fake; production adapter uses one DB transaction
            commands.add(command);
        }
    }

    @Test
    void inventoryReservationTriggersPaymentAuthorization() {
        var repository = new InMemoryOrderProcessRepository();
        var transitions = new RecordingTransition(repository);

        repository.save(new OrderProcess(
                "proc-1", "order-1", OrderWorkflowState.PENDING,
                null, null, null, null, 0));

        var manager = new OrderProcessManager(repository, transitions);
        manager.onInventoryReserved("proc-1", "reservation-1");

        var saved = repository.findById("proc-1").orElseThrow();
        assertEquals(OrderWorkflowState.INVENTORY_RESERVED, saved.state());
        assertEquals("reservation-1", saved.reservationId());
        assertEquals(1, transitions.commands.size());
        assertInstanceOf(WorkflowCommand.AuthorizePayment.class,
                transitions.commands.get(0));
    }

    @Test
    void duplicateInventoryEventDoesNotAuthorizePaymentTwice() {
        var repository = new InMemoryOrderProcessRepository();
        var transitions = new RecordingTransition(repository);
        repository.save(new OrderProcess(
                "proc-1", "order-1", OrderWorkflowState.INVENTORY_RESERVED,
                "reservation-1", null, null, null, 1));

        var manager = new OrderProcessManager(repository, transitions);
        manager.onInventoryReserved("proc-1", "reservation-1");

        assertTrue(transitions.commands.isEmpty());
    }
}
~~~

Testing compensation when payment is declined:

~~~java
package com.acme.learning.application.workflow;

import com.acme.learning.application.port.out.OrderProcessRepository;
import com.acme.learning.application.port.out.OrderProcessTransitionPort;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PaymentDeclineCompensationTest {
@Test
void paymentDeclineStartsInventoryCompensation() {
    var repository = new InMemoryOrderProcessRepository();
    repository.save(new OrderProcess(
            "proc-1", "order-1", OrderWorkflowState.INVENTORY_RESERVED,
            "reservation-1", null, null, null, 1));
    var transitions = new OrderProcessManagerTest.RecordingTransition(repository);

    var manager = new OrderProcessManager(repository, transitions);
    manager.onPaymentDeclined("proc-1", "INSUFFICIENT_FUNDS");

    var saved = repository.findById("proc-1").orElseThrow();
    assertEquals(OrderWorkflowState.COMPENSATING, saved.state());
    assertEquals(1, transitions.commands.size());
    assertInstanceOf(WorkflowCommand.ReleaseInventory.class,
            transitions.commands.get(0));
}
}
~~~

Test compensation failure separately: the process must remain in an incomplete state or move to manual review, never marked `CANCELLED`. Fake transitions only check orchestration decisions; atomicity between state and outbox must be verified with integration tests.

## 11. Integration Tests for Outbox, Inbox, and Restart Recovery

Fake ports prove orchestration decisions, but do not prove transactions/outboxes work properly. Integration tests with appropriate database and broker adapters are needed:

- Save state and outbox in one transaction; if the transaction rolls back, no outbox message exists.
- Commit succeeds but publisher crashes; the message is still sent on the next run.
- Consumer processes message then crashes before ACK; redelivery does not create a second side effect.
- Application restarts while process is `PAYMENT_AUTHORIZED`; handler resumes shipment creation from persisted state.
- Two events update the same process concurrently; optimistic versioning prevents overwrites.
- Payment timeout with unknown outcome; reconciliation uses the same idempotency key.
- Compensation retries multiple times; each compensating step does not repeat side effects.

Use test containers or a production-equivalent integration environment when verifying database/broker semantics. Do not infer durability from an in-memory unit test.

## 12. Observability and Operating Long-Running Workflows

A workflow can live from seconds to days. You must be able to observe:

- process ID, order ID, correlation ID, and current step.
- Start time, last update, deadline, and retry count.
- Latest command/event and message ID.
- Whether compensation is pending or has failed.
- Reason for moving to MANUAL_REVIEW.
- Completion duration and rate of stuck processes.

Log per event with correlation ID; never log tokens, payment credentials, or sensitive data. Metrics should track process counts per state, age of the oldest process, retry rates, compensation failures, and dead-letter counts.

There should be a job detecting processes past their deadline or stuck in intermediate states for too long. That job does not arbitrarily mark them successful; it emits check/reconcile commands or moves them to manual review per policy.

## 13. When to Use Choreography vs. Process Manager?

Choose **choreography** when each service can react independently to events, there are few steps, few failure branches, and no need for a single place holding overall progress.

Choose a **Process Manager/orchestrated Saga** when:

- Multiple steps have ordering or conditional dependencies.
- Reverse-order compensation is required.
- There are timeouts, retries, human waits, or uncertain outcomes.
- State visibility and operational intervention are needed.
- Workflows must evolve without scattering coordination logic across many consumers.

Avoid building a monolithic Process Manager that owns every policy across bounded contexts. Each service retains its Domain and data; the orchestrator coordinates public capabilities only, without directly accessing internal databases of other services.

## 14. Anti-Patterns to Avoid

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Keeping DB transactions open across multiple HTTP calls | Long locks, timeouts, hard to roll back | Local transaction per step |
| Treating compensation as automatic rollback | Cannot reverse side effects | Model explicit compensating commands |
| Keeping state only in memory | Restarts lose the workflow | Persist process state |
| Sending messages after commit without an outbox | State changes while messages are lost | Transactional outbox |
| Consumers not deduplicating | Duplicate events cause repeated side effects | Inbox/idempotency |
| Retrying timeouts with a new key | Creates duplicate transactions | Stable idempotency key and reconciliation |
| Late events regressing state | Workflow completes erroneously | Version and transition guards |
| Marking CANCELLED when compensation fails | Masks unrecovered data | COMPENSATING/MANUAL_REVIEW |
| Orchestrator reading another service's DB | Violates boundaries | Call public ports/APIs/events |
| Choreography with excessive branches | Overall flow is hard to follow | Process Manager with a state machine |

## 15. Review Checklist

- [ ] Each step is a local transaction with clear boundaries.
- [ ] The Process Manager persists versioned state durably.
- [ ] Valid transitions are defined upfront; out-of-order events are handled explicitly.
- [ ] Each command carries proper correlation, causation, and idempotency identity.
- [ ] Outbox writes share the same transaction as process state.
- [ ] Consumers have inbox/deduplication.
- [ ] Compensation is an explicit business action with retries and status tracking.
- [ ] Timeouts distinguish pre-send failures from unknown outcomes.
- [ ] Unsafe write commands are never retried blindly or with new keys.
- [ ] Compensation failures are never marked successful.
- [ ] Unit tests cover success, rejection, duplicates, timeouts, and compensation.
- [ ] Integration tests cover outbox/inbox, restarts, and concurrency.
- [ ] Deadlines, dead-letter/manual review, and stuck-process metrics are in place.
- [ ] Domain/Application do not depend on specific brokers, HTTP clients, or frameworks.

## 16. Summary

When a Use Case spans multiple independent transactions, **a Saga divides the workflow into recoverable steps; a Process Manager stores state and coordinates the next step**.

- Each service commits its own data; never hold long-lived distributed transactions.
- Compensation is a new business action, not a magical rollback.
- Outbox/inbox and idempotency handle duplicated or interrupted message delivery.
- Timeouts can leave unknown outcomes; query/reconcile before compensating.
- Versioning and transition guards protect state when events arrive concurrently or out of order.
- Contract/unit tests verify coordination decisions; integration tests verify database/broker durability and restart recovery.

Final review question: **"If the payment service times out after receiving a command, and then the application restarts and the event is redelivered twice, can the Process Manager determine the state, avoid duplicate authorization, and run compensation only when it knows for certain it is needed?"** A sound design must answer this with durable state, idempotency, reconciliation, and repeatable tests.
