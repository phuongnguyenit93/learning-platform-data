# Communicating interim statuses

In an application that processes business workflows asynchronously, a user's request may be accepted before all work is finished. For example, a user submits an order creation request; the system records the request and then sequentially reserves stock, confirms payment, and creates a shipment. These steps may execute in different modules and take several seconds or longer. If the API immediately returns a result as though the order were already completed, the user sees a state that does not match actual data.

Communicating interim statuses lets the UI show ongoing progress: the request has been received, is being validated, is awaiting payment, is preparing shipment, or is running compensation. In Spring Modulith, application events let modules report the outcome of each step; a progress-tracking component updates durable state so the API, UI, and notification channels all read from one consistent source of truth.

## Objectives

After this lesson, you will be able to:

- Distinguish an accepted request from a completed business workflow.
- Design a lifecycle of interim statuses and terminal statuses.
- Persist progress state as a queryable data source across restarts.
- Use application events to update statuses across modules.
- Return `202 Accepted` with a tracking ID and provide a status query API.
- Push updates via polling, Server-Sent Events, or WebSocket without relying on a single open connection.
- Handle duplicate events, late events, update ordering, and notification failures.
- Test and observe consistency of displayed statuses.

## 1. Why communicate interim statuses?

In synchronous processing, a client typically waits for one request to finish and receives the final outcome. However, when work requires multiple steps or waits on external systems, keeping an HTTP request open too long increases timeouts, ties up connections, and makes it hard for clients to tell whether work is still running or failed.

A suitable approach is separating request acceptance from business completion. The API confirms the system has received and saved the request; processing steps continue asynchronously. The client receives an identifier to query progress. Meanwhile, the system can emit concise status updates.

Example order lifecycle:

| Status | Meaning to the user | Status kind |
|---|---|---|
| `RECEIVED` | System has received the request | Interim |
| `VALIDATING` | Validating order information | Interim |
| `RESERVING_INVENTORY` | Reserving product stock | Interim |
| `AWAITING_PAYMENT` | Waiting for payment confirmation | Interim |
| `PREPARING_SHIPMENT` | Preparing shipment | Interim |
| `COMPLETED` | Order has completed all required processing steps | Terminal success |
| `FAILED` | Request could not be completed | Terminal failure |
| `CANCELLED` | Workflow was canceled | Terminal by request or business rule |
| `COMPENSATING` | Executing compensating actions | Interim, recovery branch |
| `MANUAL_INTERVENTION_REQUIRED` | Operator intervention required | Intervention required |

Not every workflow needs to expose every technical state. Choose statuses meaningful to users and avoid UI flicker caused by too many tiny updates. Detailed technical states can live in history or logs; displayed statuses should convey what users need to know.

## 2. Distinguishing acceptance, processing, and completion

HTTP `202 Accepted` is appropriate when the server has accepted a request for processing while the business outcome is not yet ready. The response should include a tracking ID or URL for the client to fetch the current status:

```http
HTTP/1.1 202 Accepted
Location: /api/operations/8e039b9a-2b77-4d61-a2c9-bc7d23c9e4f0
Content-Type: application/json

{
  "operationId": "8e039b9a-2b77-4d61-a2c9-bc7d23c9e4f0",
  "status": "RECEIVED",
  "statusUrl": "/api/operations/8e039b9a-2b77-4d61-a2c9-bc7d23c9e4f0"
}
```

This response confirms the request was accepted. It does not confirm payment succeeded, stock was reserved, or a shipment was created. When the client queries `statusUrl`, the server returns the persisted status at query time.

A status contract should make clear:

- `operationId`: stable identifier for tracking one execution.
- `status`: current state per the defined state machine.
- `message`: concise description, localizable at the API or UI layer.
- `updatedAt`: timestamp when the status was updated.
- `version` or `sequence`: monotonically increasing sequence number to detect stale updates.
- `completedAt`: populated once the workflow reaches a terminal state.
- `failureCode`: safe error code for clients to handle or display.

Do not expose stack traces, credentials, personal data, or internal module details in status responses. Clients need an actionable description, not the full exception.

## 3. Persisting interim statuses durably

Progress state must exist independently of HTTP requests and application instances. Never store the sole copy of state in an in-memory variable, a single server's session, or an open `SseEmitter`. Users may close the browser, lose network connectivity, or hit a different instance; the application may also restart mid-processing.

An operation tracking table can include:

```text
OperationStatus
  operationId       UNIQUE
  businessId
  operationType
  status
  version
  progressCode
  safeMessage
  createdAt
  updatedAt
  completedAt
  failureCode
```

If auditing or reconstructing progress is needed, also store transition history:

```text
OperationStatusHistory
  operationId
  sequence
  previousStatus
  newStatus
  eventId
  occurredAt
  recordedAt
```

`OperationStatus` serves fast queries for current status. `OperationStatusHistory` preserves a trail of accepted transitions. You can use a projection updated from events rather than updating business tables directly, provided you explicitly account for the projection's eventual consistency lag and recovery mechanism.

If operation status and business data reside in the same database, update them inside an appropriate transaction. If status is built from asynchronous events, accept that it may briefly lag behind source data; the UI should show `updatedAt` or a pending state so users are not misled.

## 4. Using application events to update progress

The request-accepting module can publish an event after persisting the request. The event should carry the operation identifier and minimal data for consumers to continue processing:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderSubmissionReceived(
    UUID operationId,
    UUID orderId,
    Instant occurredAt
) {}
```

Request-accepting service:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderSubmissionService {

    private final OrderRepository orders;
    private final OperationStatusRepository statuses;
    private final ApplicationEventPublisher events;

    OrderSubmissionService(
            OrderRepository orders,
            OperationStatusRepository statuses,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.statuses = statuses;
        this.events = events;
    }

    @Transactional
    UUID submit(CreateOrderRequest request) {
        var order = orders.createPending(request);
        var operationId = UUID.randomUUID();

        statuses.create(
            operationId,
            order.id(),
            "RECEIVED"
        );

        events.publishEvent(new OrderSubmissionReceived(
            operationId,
            order.id(),
            Instant.now()
        ));

        return operationId;
    }
}
```

In this example, the pending order, operation status, and event publication are created within the same transaction. If the transaction rolls back, neither the accepted record nor its publication is treated as committed. When the Event Publication Registry is configured with suitable persistence, the publication is recorded in the same transaction to support recovery of incomplete listeners.

The controller returns `202 Accepted` after the service commits successfully:

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderSubmissionService submissions;

    OrderController(OrderSubmissionService submissions) {
        this.submissions = submissions;
    }

    @PostMapping("/api/orders")
    ResponseEntity<AcceptedOperation> submit(
            @RequestBody CreateOrderRequest request) {
        var operationId = submissions.submit(request);
        var location = URI.create("/api/operations/" + operationId);

        return ResponseEntity.accepted()
            .location(location)
            .body(new AcceptedOperation(operationId, "RECEIVED", location.toString()));
    }
}
```

`CreateOrderRequest`, `AcceptedOperation`, and the repositories in this example are application-defined types. For systems where clients might resend POST requests on timeout, support an idempotency key so duplicate requests do not create multiple operations or orders.

## 5. Updating status from listeners and process managers

Modules emit events when completing their assigned step. For example:

```java
public record InventoryReserved(
    UUID eventId,
    UUID operationId,
    UUID orderId,
    UUID reservationId,
    long sequence,
    Instant occurredAt
) {}

public record PaymentAuthorizationCompleted(
    UUID eventId,
    UUID operationId,
    UUID orderId,
    String paymentReference,
    long sequence,
    Instant occurredAt
) {}
```

A process manager or status projector receives events and transitions the operation status:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
class OrderProgressProjector {

    private final OperationStatusRepository statuses;

    OrderProgressProjector(OperationStatusRepository statuses) {
        this.statuses = statuses;
    }

    @ApplicationModuleListener
    @Transactional
    void on(InventoryReserved event) {
        statuses.transition(
            event.operationId(),
            event.eventId(),
            event.sequence(),
            "RESERVING_INVENTORY",
            "AWAITING_PAYMENT"
        );
    }
}
```

`transition` must verify the current state and version inside the same transaction, allowing only valid transitions. Never update status with a blind overwrite if older events might arrive after newer ones.

`@ApplicationModuleListener` fits when you want Spring Modulith's listener semantics, including asynchronous processing and an independent transaction. A listener updating a status projection can fail and be recovered via the Event Publication Registry if configured appropriately. When multiple independent listeners exist, each publication has its own state; projector success does not prove that a notification gateway or another module has completed.

## 6. Designing a state machine to prevent invalid states

Never allow arbitrary transitions from any state to any other state. An explicit state machine prevents late events from regressing an operation from `COMPLETED` back to `PROCESSING`, or from `FAILED` back to `AWAITING_PAYMENT` without a fresh retry workflow.

Example allowed transitions:

| Current status | Event/outcome | Next status |
|---|---|---|
| `RECEIVED` | Validation started | `VALIDATING` |
| `VALIDATING` | Valid | `RESERVING_INVENTORY` |
| `VALIDATING` | Invalid data | `FAILED` |
| `RESERVING_INVENTORY` | Reservation succeeded | `AWAITING_PAYMENT` |
| `RESERVING_INVENTORY` | Insufficient stock | `FAILED` or another business branch |
| `AWAITING_PAYMENT` | Payment succeeded | `PREPARING_SHIPMENT` |
| `AWAITING_PAYMENT` | Payment failed after prior side effects | `COMPENSATING` |
| `PREPARING_SHIPMENT` | Shipment created | `COMPLETED` |
| `COMPENSATING` | Compensation steps completed | `CANCELLED` or corresponding terminal status |

Display statuses and internal statuses can differ. For instance, internal steps such as fraud checks or tax calculation can be grouped under "Processing". Keep the detailed state machine in the backend and map it to display labels at the API boundary so you can evolve the UI without breaking event contracts.

For concurrent updates, use optimistic locking or a conditional update statement:

```sql
UPDATE operation_status
SET status = :next_status,
    version = version + 1,
    updated_at = :updated_at
WHERE operation_id = :operation_id
  AND version = :expected_version
  AND status = :expected_status;
```

If zero rows are updated, the status has already changed or the event is no longer applicable. The consumer must re-read the record, classify duplicate/late events, and decide whether to ignore them or run compensation. Never retry a permanent state conflict indefinitely.

## 7. Providing a status query API

A GET endpoint should return the current status from durable storage:

```java
@RestController
class OperationStatusController {

    private final OperationStatusRepository statuses;

    OperationStatusController(OperationStatusRepository statuses) {
        this.statuses = statuses;
    }

    @GetMapping("/api/operations/{operationId}")
    OperationStatusResponse get(@PathVariable UUID operationId) {
        var status = statuses.findVisibleToCurrentUser(operationId)
            .orElseThrow(OperationNotFoundException::new);

        return OperationStatusResponse.from(status);
    }
}
```

The endpoint must verify the caller is authorized to view the operation. Knowing an `operationId` must not grant access to another user's data. For nonexistent operations or those not owned by the caller, choose the response consistent with your API's security policy.

Clients can poll the endpoint with increasing intervals, such as every 1–2 seconds initially and backing off if the workflow runs longer. Stop polling upon reaching a terminal status. Use `ETag`, `If-None-Match`, or version checks to shrink payloads when status has not changed. Cap total polling duration and allow users to leave the page and return later to query again.

## 8. Pushing updates with SSE or WebSocket

Polling is simple and resilient to connection drops, but can generate excessive requests at high operation volumes. Server-Sent Events (SSE) fit when the server only needs one-way updates pushed to the browser. WebSocket fits when client and server need continuous bidirectional communication.

An SSE stream can emit status events:

```text
id: 12
event: operation-status
data: {"operationId":"8e039b9a-2b77-4d61-a2c9-bc7d23c9e4f0","status":"AWAITING_PAYMENT","version":12}

```

The client receives the event and updates the UI. If the connection drops, the browser can send `Last-Event-ID` upon reconnecting; the server must be able to query updates after that ID or send the current state. Avoid storing events only in a single instance's memory because clients may reconnect to another instance.

SSE/WebSocket is a notification delivery channel, not the authoritative data source. Persist the status first, then signal the client. If a signal is lost, the client can still GET the current status. If individual updates must be replayed, store status event history or use a broker/stream with appropriate retention.

Do not open an unbounded SSE/WebSocket connection per internal system event. Use a notification gateway that multiplexes updates by user or operation and manages connection limits, heartbeats, timeouts, and authorization.

## 9. Ensuring ordering, idempotency, and duplicate handling

Application events may be processed asynchronously. A listener can receive a publication again during recovery; distinct events may arrive out of expected order when processed concurrently or over multiple transports. Status projectors must guard state against duplicate updates or version regressions.

Key principles:

- Give every event a unique event ID and a stable operation ID.
- Give every state transition a monotonically increasing version or sequence.
- Store applied event IDs or use a unique constraint to deduplicate.
- Accept only valid transitions per the state machine.
- Older events must never overwrite newer states.
- If an event is skipped because it was already applied, the listener should complete normally so the publication is not retried needlessly.
- If an event indicates a late-arriving business effect, the process manager must handle it according to business rules rather than blindly ignoring it due to an older sequence.

For example, `InventoryReserved` with sequence 4 arrives after `PaymentAuthorizationCompleted` sequence 5. The projector should not regress status from `PREPARING_SHIPMENT` back to `AWAITING_PAYMENT`. You can record the late event in history and check whether it reflects a real side effect needing compensation or merely a duplicate notification.

## 10. Event Publication Registry and consistency boundaries

The Event Publication Registry tracks application event publications to listeners within the application. With a durable store, the registry helps identify incomplete publications and recover processing after restarts. It is helpful for protecting status-projection or process-manager steps against forgotten events after the source transaction commits.

The registry does not guarantee that users have seen notifications. A notification listener may finish as soon as it hands a request to a gateway while the browser is offline. If you need to know whether a client received or acknowledged a notification, that is a separate delivery state and must be modeled independently; normally business transactions should not depend on whether the user is online.

A flow can be structured as follows:

1. The acceptance transaction persists the operation and event publication.
2. Business listeners process steps, update data, and emit outcome events.
3. The status projector updates current status and history.
4. The notification adapter sends SSE/WebSocket signals or push notifications.
5. The client receives the signal or queries the status API.

If the notification gateway is an external system, define retries and idempotency for sending notifications. You can use an outbox for notification delivery if you must guarantee status publication and notification send intent are recorded in the same transaction. Never treat the Event Publication Registry as end-to-end proof that a user's device displayed the notification.

## 11. Designing safe and helpful notification content

Status messages should be concise, clear, and free of internal details. For example:

| Status code | Displayed message |
|---|---|
| `RECEIVED` | Request received |
| `VALIDATING` | Validating details |
| `RESERVING_INVENTORY` | Confirming product availability |
| `AWAITING_PAYMENT` | Awaiting payment confirmation |
| `PREPARING_SHIPMENT` | Preparing shipment |
| `COMPENSATING` | Processing adjustment for request |
| `COMPLETED` | Request completed |
| `FAILED` | Unable to complete request. Please try again or contact support |

The API can return a stable `statusCode` and `messageKey` for client localization. Avoid forwarding raw exception messages, as they may leak table names, internal addresses, user data, or security details.

Show progress percentages only when they can be calculated meaningfully. If steps vary widely in duration, a figure like 80% can create false expectations. In such cases, status labels and the last-updated timestamp are usually more honest.

If an operation waits on an external system longer than expected, show "Awaiting confirmation" and optionally the last update time. Avoid repeatedly pushing identical notifications when status has not changed; check version or compare values before sending notifications.

## 12. Testing interim status communication

Tests should verify both durable state and client experience. Important scenarios include:

| Scenario | What to verify |
|---|---|
| POST accepted successfully | Returns `202`, operation ID, and status URL |
| Acceptance transaction rolls back | No committed operation or corresponding publication exists |
| Listener starts processing | Status transitions to a valid interim state |
| Modules finish each step | Status updates per state machine and version increments |
| Event redelivered | No duplicate notifications or duplicate side effects |
| Out-of-order event | Status does not regress to an older version |
| Client polling | GET returns latest persisted state and enforces authorization |
| Client loses SSE connection | Can reconnect and retrieve current status or missed events |
| Notification gateway fails | Business state stays persisted; notifications can retry independently |
| Operation finishes | Client stops polling and renders final outcome |
| Another user queries operation ID | Cannot read data they do not own |
| Application restarts | Pending operations and incomplete publications recover |

In unit tests, test the state machine and status-to-message-key mapping. In integration tests, start the application context, publish events, and verify both the status repository and the Event Publication Registry. For SSE/WebSocket, test reconnection, authorization, and fetching current state after missed events. Never use fixed `Thread.sleep` calls to wait for listeners; use timeout-bounded wait conditions.

## 13. Observability and operations

Interim statuses become an operational hazard if operations get stuck unnoticed. Monitor at minimum:

- Operation counts by status.
- Age of the oldest operation in each interim status.
- Duration from `RECEIVED` to terminal status.
- Rates of completed, failed, canceled, and intervention-required operations.
- Incomplete publication counts per listener.
- Lag from business event to status projection.
- Failed, retried, or stale-version-skipped notifications.
- Connected SSE/WebSocket client counts and reconnect rates.

Logs and traces should include operation ID, business ID, event ID, listener, prior/next status, version, and correlation ID. Avoid using operation ID as a high-cardinality metric label; keep it in logs/traces and group metrics by operation type, status, module, and outcome.

Set alerts when an interim status exceeds expected duration, the publication registry backlog grows, or the notification gateway fails repeatedly. Provide operational tooling to look up an operation, inspect transition history, and identify which step is pending. When manual intervention is needed, record the operator, reason, and outcome to preserve an audit trail.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `200 OK` as though work is done upon request receipt | Client misunderstands state | Use `202 Accepted` and a status URL for async processing |
| Storing status only in memory | Restarts or instance switches lose progress | Persist operation status durably |
| Treating SSE/WebSocket as primary data source | Offline clients miss updates | Persist status first; push is only a signal |
| Allowing old events to overwrite newer status | UI shows backward progress | Use versions, sequences, and a state machine |
| Emitting notifications for every technical step | Noisy UI and notification spam | Map to user-meaningful statuses |
| Equating listener completion with user notification receipt | Inaccurate delivery reporting | Track notification delivery separately if required |
| Missing authorization checks on status queries | Exposes other users' statuses | Enforce ownership checks on operations |
| No threshold for interim statuses | Stuck operations go undetected | Monitor status age and alert |

## 15. End-to-end flow

```mermaid
flowchart TD
    A[Client submits request] --> B[API saves operation and RECEIVED status]
    B --> C[Commit transaction and record publication]
    C --> D[Return 202 with operation ID]
    C --> E[Application event handled by listener]
    E --> F[Module updates step outcome]
    F --> G[Status projector checks state machine/version]
    G --> H[Persist new status]
    H --> I[Notification gateway emits signal]
    I --> J[Client updates UI or GETs status]
    J --> K{In terminal status?}
    K -->|No| L[Continue waiting/polling/reconnecting]
    L --> J
    K -->|Yes| M[Display final outcome]
```

Communicating interim statuses is part of the consistency contract between backend and users. Confirm acceptance first, persist operation IDs and statuses durably, use application events to update step progress, guard transitions with a state machine and versioning, and expose a query API as the primary source of truth. Polling, SSE, or WebSocket help users see progress sooner; they do not replace persisted state, the Event Publication Registry, or recovery workflows when listeners and notification gateways fail.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [MDN — 202 Accepted](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/202)
- [MDN — Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
