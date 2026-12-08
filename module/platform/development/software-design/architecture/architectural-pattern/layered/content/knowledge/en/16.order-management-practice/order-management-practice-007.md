# Designing Idempotency Against Duplicate Requests and Post-Transaction Notifications

*Chapter: Order Management Practice*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at **Learning to organize software using a layered architecture**. In an order system, clients may resend requests due to timeouts, dropped connections, users double-clicking buttons, or proxy retries. If every received request creates a new order and sends a new notification, a single purchase intent can produce multiple side effects.

The design must solve two related yet distinct problems:

- **Duplicate-processing protection:** the same business intent sent multiple times produces only a single business outcome.
- **Post-transaction notifications:** emails, webhooks, or messages are dispatched only after data changes have committed, with recovery if the application stops mid-way.

In a layered architecture, the controller accepts the HTTP contract; the application service orchestrates the use case; the domain model enforces order rules; and repository and outbox adapters persist state. Deduplication and notification delivery must be designed across these boundaries, using the database to enforce uniqueness and transactions as the local consistency boundary.

## 1. Why can a request be sent multiple times?

An HTTP request and response over a network do not form an atomic transaction between client and server. The server may process and commit an order while the response gets lost on the way back. The client sees only a timeout and cannot tell whether the order was created.

Common scenarios:

- A user clicks the "Place Order" button twice because the UI responds slowly.
- A mobile app resends a request while switching from Wi-Fi to cellular data.
- An API gateway or HTTP client retries on transient connection errors.
- The server commits successfully, but the connection drops before the client receives the response.
- A worker reprocesses a message because the broker delivers at-least-once or the consumer fails to acknowledge in time.

Not every identical request is a duplicate. Placing two orders for the same product can represent two separate purchase intents. The system needs an identifier for a **specific intent** to distinguish retries of the same operation from a new operation.

## 2. What is idempotency?

An operation is idempotent when repeating it with the same intent and same data does not alter the business outcome after the first execution. For instance, a request to "place an order with key K" sent multiple times should create only one order and return the outcome of the first execution.

Idempotency does not mean every request with an identical payload must be collapsed into one. Two identical orders can be two valid transactions. Therefore, write APIs commonly use a client-generated **Idempotency-Key** representing a specific intent.

Example:

~~~http
POST /api/orders
Idempotency-Key: 8d1b2f4c-...
Content-Type: application/json
~~~

The client must reuse the same key when retrying the same operation. When the user initiates a new order intent, the client generates a new key. If the client generates a fresh key on every retry, the server cannot recognize that those requests belong to the same intent.

Idempotency keys should have an explicit scope, typically tied to:

- The authenticated user or tenant.
- The operation/API name or business action type.
- The key value supplied by the client.

Do not use an unscoped global key, because two different clients might accidentally pick the same value.

## 3. Distinguish idempotency keys from duplicate-data checks

These mechanisms protect different invariants:

| Mechanism | Question answered | Example |
|---|---|---|
| Idempotency key | Is this a retry of the same previously submitted intent? | Client resends order creation request with the same key |
| Unique business constraint | Is this data allowed to exist multiple times? | An order number or payment reference may be used only once |
| UI debounce | Can repeated clicks within a short window be throttled? | Disabling the submit button while a request is in flight |

Debouncing improves UX, yet it does not protect the server against network retries or concurrent requests. Checking "does an order with a similar payload already exist?" also cannot replace an idempotency key, because two separate intents can have identical payloads.

Combine appropriate layers of protection: UI prevents accidental clicks, API accepts an idempotency key, database enforces a unique constraint on the scoped key, and domain rules enforce separate constraints on identifiers that must be unique.

## 4. Persist idempotency records durably

An idempotency table can store:

| Field | Purpose |
|---|---|
| `caller_id` or `tenant_id` | Authenticated caller scope |
| `operation` | Distinguish operations, e.g., `CREATE_ORDER` |
| `idempotency_key` | Client-supplied key |
| `request_hash` | Fingerprint of normalized request data |
| `state` | `IN_PROGRESS`, `COMPLETED`, or required processing state |
| `response_status` | HTTP status of the completed outcome |
| `response_body` | Result replayable on retries |
| `created_at`, `expires_at` | Creation timestamp and retention expiry |

The database must enforce uniqueness via a constraint:

~~~sql
create table idempotency_record (
    id                uuid primary key,
    caller_id         varchar(120) not null,
    operation         varchar(80) not null,
    idempotency_key   varchar(200) not null,
    request_hash      varchar(128) not null,
    state             varchar(24) not null,
    response_status   integer,
    response_body     text,
    created_at        timestamp not null,
    expires_at        timestamp not null,
    constraint uk_idempotency_scope_key
        unique (caller_id, operation, idempotency_key)
);
~~~

A database unique constraint is the final safeguard against two concurrent requests arriving simultaneously. A "check if key exists, then insert if absent" pattern without a unique constraint still suffers from a race condition: both requests can read that the key does not exist and both create orders.

`request_hash` detects key reuse with a different payload. The hash should be computed from a command normalized per API rules, rather than hashing raw JSON strings directly where field order, whitespace, or equivalent representations may vary. You can use SHA-256 over a canonical representation of the operation's meaningful data.

## 5. Processing flow for an idempotent request

A typical synchronous flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Controller
    participant A as Application Service
    participant DB as Database

    C->>API: POST + Idempotency-Key K
    API->>A: command + caller + K
    A->>DB: INSERT idempotency record (unique)
    A->>DB: Create Order + write Outbox
    A->>DB: Save response into idempotency record
    A->>DB: COMMIT
    DB-->>A: Commit succeeded
    A-->>API: Saved result
    API-->>C: Response

    C->>API: Retry with same key K
    API->>A: command + caller + K
    A->>DB: Read record by scope and key
    DB-->>A: COMPLETED + saved response
    A-->>API: Replay result
    API-->>C: Same business result
~~~

Key steps:

1. Authenticate caller and validate the request in the presentation layer.
2. Derive key scope from caller, operation, and header.
3. Compute a fingerprint from the normalized command.
4. Attempt to insert the idempotency record protected by the unique constraint.
5. In the same transaction, apply business changes, write the outbox record, and store the response payload.
6. Commit all local changes together.
7. When a duplicate request arrives later, read the record and replay the stored result instead of re-executing the use case.

For short synchronous flows, the record can be created, business work performed, and marked `COMPLETED` in a single transaction. Uncommitted records are not visible to other transactions. A concurrent request using the same key may wait on the unique index or receive a conflict error after the first transaction commits. If the first transaction rolls back, the other request can proceed as the request that executes the operation.

Because the record and the order commit together, there is no state where "marked completed while order was never created" within the same database transaction, provided all those operations genuinely share the same transaction manager and database.

## 6. Handling the same key with a different payload

The same key must represent the same intent and the same meaningful data. If key K was used to place an order with 2 items, another request reusing K with 5 items must be rejected.

Typical handling rules:

| Record state | Fingerprint | Behavior |
|---|---|---|
| Not found | Any valid | Accept new processing |
| `COMPLETED` | Match | Replay stored status/body |
| `COMPLETED` | Mismatch | Reject, typically with `409 Conflict` |
| `IN_PROGRESS` | Match | Return in-progress status, or polling/retry guidance |
| `IN_PROGRESS` | Mismatch | Reject because key is bound to a different request |

Never return the old response when a new payload has a different fingerprint. Doing so can trick the client into believing the new request was processed while the server actually returned the result of a different operation.

When the API stores responses for replay, decide which parts belong to the stable contract: HTTP status, body, and key headers such as `Location`. You do not necessarily need to store every transport header. Avoid storing tokens, credentials, or sensitive data inside response records if unnecessary; apply appropriate encryption, access control, and retention policies.

## 7. Java/Spring: placing transaction boundaries correctly

The controller simply reads the key and turns the request into a command:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderFacade facade;

    public OrderController(PlaceOrderFacade facade) {
        this.facade = facade;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> place(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request,
            Principal principal) {

        PlaceOrderResponse response = facade.execute(
                principal.getName(),
                key,
                request
        );

        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
~~~

The facade does not open a transaction. It calls another bean with a transactional method so commit-time exceptions can be handled after the proxy finishes the transaction:

~~~java
@Service
public class PlaceOrderFacade {
    private final PlaceOrderTransaction transaction;
    private final IdempotencyReader reader;
    private final RequestFingerprint fingerprint;

    public PlaceOrderFacade(
            PlaceOrderTransaction transaction,
            IdempotencyReader reader,
            RequestFingerprint fingerprint) {
        this.transaction = transaction;
        this.reader = reader;
        this.fingerprint = fingerprint;
    }

    public PlaceOrderResponse execute(
            String callerId,
            String key,
            CreateOrderRequest request) {

        String hash = fingerprint.of(request);

        try {
            return transaction.execute(callerId, key, hash, request);
        } catch (DataIntegrityViolationException exception) {
            if (!isIdempotencyKeyConstraint(exception)) {
                throw exception;
            }

            return reader.replayOrReject(callerId, key, hash);
        }
    }

    private boolean isIdempotencyKeyConstraint(
            DataIntegrityViolationException exception) {
        // Check exact unique constraint name of the database/driver.
        return ConstraintErrors.isNamed(
                exception,
                "uk_idempotency_scope_key"
        );
    }
}
~~~

`ConstraintErrors` is an illustrative helper that must be implemented for your project's database and driver. Only route violations of the exact idempotency unique constraint to the replay flow; do not treat every `DataIntegrityViolationException` as a duplicate request, since it could reflect a different business constraint violation.

The bean executing the transaction:

~~~java
@Service
public class PlaceOrderTransaction {
    private final IdempotencyRepository idempotency;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderTransaction(
            IdempotencyRepository idempotency,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.idempotency = idempotency;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public PlaceOrderResponse execute(
            String callerId,
            String key,
            String requestHash,
            CreateOrderRequest request) {

        IdempotencyRecord record = idempotency.insertNew(
                callerId,
                "CREATE_ORDER",
                key,
                requestHash
        );

        Order order = Order.create(
                request.customerId(),
                request.items()
        );
        orders.save(order);

        OrderPlaced event = OrderPlaced.from(order);
        outbox.save(OutboxMessage.from(event));

        PlaceOrderResponse response =
                PlaceOrderResponse.from(order);

        record.complete(
                HttpStatus.CREATED.value(),
                response
        );

        return response;
    }
}
~~~

This is an illustrative structure; the repository must insert the idempotency record and persist the response properly. With JPA, unique constraint errors may surface only at flush or commit. Thus, the facade must wrap the call across the Spring proxy and handle the error after the transaction bean finishes. Do not catch the unique error and continue using a transaction already marked rollback-only.

`IdempotencyReader.replayOrReject` reads the record in a new transaction/read operation, compares fingerprints, and returns the saved result or throws a conflict error. If a concurrent request is waiting for the first transaction to commit, the reader may not see the record immediately; perform bounded read retries or return an in-progress status depending on design. Verify behavior under unique conflicts and concurrent commits for your specific DBMS and isolation level via integration tests.

## 8. When processing takes longer: IN_PROGRESS state and leases

For short operations touching only a local database, a single transaction can create and complete the record at once. However, if a workflow spans multiple steps or calls external systems, do not hold a database transaction open throughout the entire process.

In that case, use a two-phase approach:

1. A short transaction creates an `IN_PROGRESS` record, storing the fingerprint and work payload; commit.
2. A worker picks up the job, performs each step in short transactions, and updates the record to `COMPLETED` once a result is available.

Duplicate requests with the same key and fingerprint while processing is underway can receive `202 Accepted` with a status lookup URL, or `409 Conflict`/`Retry-After` per API contract. A key with a matching fingerprint must not launch a second concurrent job.

If a worker crashes mid-way, a lease or time-bounded claim mechanism is needed so another worker can resume after the lease expires. A lease should carry an owner/token and an expiration timestamp; an old worker must verify ownership before writing results to prevent a stalled worker from waking up and overwriting newer progress. Processing must be idempotent at every step with side effects.

Do not let `IN_PROGRESS` records remain indefinitely. Include timeouts, retry limits, recoverable failure states, and operational tooling to inspect or resolve stuck records manually.

## 9. Why must notifications be tied to commit outcomes?

Suppose the application creates an order and sends a confirmation email before the database transaction commits. The email can reach the customer even if the transaction later rolls back due to a storage error. The recipient receives notification for an order that does not exist.

If an email is sent after commit via a direct synchronous call, another risk emerges: the database commits successfully, yet the email service fails to respond or the process crashes before sending. The order exists, but the notification was never sent.

Compare the flow:

~~~mermaid
flowchart TD
    A["Application Service"] --> B["Database transaction"]
    B --> C["Save Order"]
    B --> D["Save intent to emit event"]
    C --> E["COMMIT"]
    D --> E
    E --> F["Post-commit processing"]
    F --> G["Email / Webhook / Message Broker"]
~~~

The key point is that business data and notification intent must be recorded consistently. Implementation depends on the required level of reliability.

## 10. AFTER_COMMIT events: suited for best-effort tasks

Spring supports `@TransactionalEventListener` to listen to events at a specific transaction phase:

~~~java
@Component
public class OrderNotificationListener {
    private final EmailClient emailClient;

    public OrderNotificationListener(EmailClient emailClient) {
        this.emailClient = emailClient;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        emailClient.sendOrderConfirmation(
                event.orderId(),
                event.customerEmail()
        );
    }
}
~~~

An `AFTER_COMMIT` listener runs only after the transaction has committed. If the transaction rolls back, the listener does not run under normal flow. This prevents sending notifications before business data is confirmed.

However, in-process events are not a durable queue. If the process stops after commit before the listener runs, the event can be lost. If the email call fails, the transaction has already committed so the order cannot be rolled back simply by throwing an exception from the listener. If the listener runs synchronously, a failure can cause the request to return an error even though the order was committed; client retries then rely on the idempotency key to avoid creating a second order.

You can annotate the listener with `@Async` to avoid blocking the request, yet in-memory async execution still does not guarantee recovery after a process restart. `AFTER_COMMIT` suits best-effort or reproducible tasks such as non-critical cache invalidation. For required notifications or durable retries, consider an Outbox.

## 11. Transactional Outbox for durable notifications

Transactional Outbox writes business changes and an event record in the same database transaction. A separate worker reads the outbox and sends notifications after commit.

For example, the order creation transaction saves both the order and the event:

~~~java
@Transactional
public PlaceOrderResponse createOrder(CreateOrderCommand command) {
    Order order = Order.create(command);
    orders.save(order);

    OrderPlaced event = OrderPlaced.from(order);
    outbox.save(OutboxMessage.pending(
            event.eventId(),
            "OrderPlaced",
            order.id(),
            event
    ));

    return PlaceOrderResponse.from(order);
}
~~~

If the transaction rolls back, both the order and the outbox record roll back. If it commits, both exist together. A worker can dispatch the notification afterward, even after the web application has finished handling the request.

An outbox record typically includes:

- `event_id`: unique, stable identifier.
- `event_type`: business event type.
- `aggregate_id`: identifier of the order or related object.
- `payload`: data required by consumers.
- `created_at`: timestamp when the event was recorded.
- `status`, `attempt_count`, `next_attempt_at`: status and retry schedule.
- `locked_until` or claim metadata: supports multiple workers processing concurrently.

Publisher flow:

~~~mermaid
sequenceDiagram
    participant W as Outbox Worker
    participant DB as Database
    participant N as Notification Provider

    W->>DB: Claim batch in short transaction
    DB-->>W: Event list + lease
    Note over W,DB: Commit claim transaction
    W->>N: Send notification (outside transaction)
    N-->>W: Success
    W->>DB: Mark SENT in a new transaction
    DB-->>W: Commit
~~~

Do not hold a database transaction open while waiting on an email provider or message broker. The worker should claim a batch in a short transaction, commit, execute the network call outside any transaction, and then update the result in a new transaction. With multiple workers, use row locking such as `FOR UPDATE SKIP LOCKED` if supported by the database, or an equivalent claim/lease mechanism.

## 12. Outbox does not produce exactly-once delivery

There is a failure window that an outbox alone cannot eliminate:

1. The worker sends the email successfully.
2. The email provider receives the request.
3. The worker crashes before marking the outbox record as `SENT`.
4. The lease expires, and another worker resends the same event.

As a result, the provider can receive the request twice. Therefore, an outbox typically provides **at-least-once delivery**: persisted events will be retried until completed per policy, meaning an event can be delivered more than once.

Design consumers and providers to be idempotent:

- Pass `event_id` as an idempotency key if supported by the provider.
- Consumers record processed events with a unique constraint on `event_id`.
- Record processing outcome and consumer data changes within the same local transaction.
- For email providers lacking idempotency support, maintain a notification ledger and reconcile delivery status; acknowledge that an uncertainty window still exists if the provider sent the message but the response was lost.
- Apply retries with exponential backoff, attempt limits, and dead-letter/manual review for persistent failures.

Do not claim a system sends emails "exactly once" solely because it has an outbox or consumer deduplication. You can achieve effectively-once processing within a consumer's database, while external side effects remain subject to provider contracts and idempotency support.

## 13. Combine idempotency and outbox to prevent duplicate delivery

Idempotency protects order creation from duplicate requests. Outbox protects notification intent from being lost between commit and dispatch. Both mechanisms should be joined in the same order creation transaction:

~~~mermaid
flowchart TD
    A["POST /orders + Idempotency-Key"] --> B["Application Service"]
    B --> C["Transaction"]
    C --> D["Insert idempotency record"]
    C --> E["Create Order"]
    C --> F["Insert Outbox event"]
    C --> G["Store response in idempotency record"]
    D --> H["COMMIT"]
    E --> H
    F --> H
    G --> H
    H --> I["Return response"]
    H --> J["Outbox publisher"]
    J --> K["Notification provider"]
~~~

If the client retries with the same key, the server replays the response without creating a new order or a new outbox event. If the publisher retries an event because it is uncertain whether the previous dispatch succeeded, `event_id` enables the consumer or provider to recognize the same notification.

Ensure the idempotency record, order, and outbox share the same transaction manager/database. If idempotency records live in a separate database, or if events are emitted before commit without durability, this local atomicity is no longer guaranteed.

## 14. Handle errors and retries intentionally

Not every error should be retried the same way:

| Situation | Suggested handling |
|---|---|
| Invalid request data | Return validation error; create no side effects |
| Same key, same fingerprint, already completed | Replay stored result |
| Same key, different payload | Return conflict error per contract |
| Same key currently in progress | Return in-progress status or retry/poll guidance |
| Database rollback before commit | No successful result; client may retry with same key |
| Timeout calling provider | Outcome may be undetermined; query/retry with same idempotency key |
| Provider temporarily unavailable | Retry with backoff and cap |
| Permanent error or invalid payload | Flag for intervention; do not retry infinitely |

Retries need caps, backoff, and jitter to avoid multiple workers hammering a struggling service simultaneously. Unrecoverable failures require a dead-letter queue or manual handling queue. Logs and metrics should include `orderId`, an appropriately masked/hashed idempotency key, `eventId`, attempt count, and correlation ID for end-to-end tracing.

## 15. Test concurrency and mid-flight failures

Unit tests can check fingerprint rules and state handling, yet integration tests against a real database or equivalent engine are required to verify unique constraints and transactions.

Recommended scenarios:

| Scenario | What to verify |
|---|---|
| Send same key twice sequentially | Only one order and one outbox event; response is replayed |
| Send same key concurrently | Unique constraint prevents two transactions from creating two orders |
| Same key with different payload | Second request is rejected |
| Order creation transaction rolls back | No committed order, idempotency completion, or outbox event |
| Commit succeeds but client times out | Retry with same key returns stored result |
| Publisher sends successfully then crashes before marking SENT | Event may be resent; consumer/provider handles idempotently |
| Provider temporarily down | Outbox remains and is retried on schedule |
| Key expires | Key reuse behavior follows published retention policy |

When testing concurrency, run two transactions or two requests genuinely in parallel. A sequential test does not prove the unique constraint holds under race conditions. Verify that the exact constraint name is recognized so unrelated data integrity errors are not mistaken for idempotency conflicts.

Also test real commit and rollback behavior. Tests that merely mock repositories can verify that a facade invokes a method, but they do not verify transaction boundaries, unique indexes, or outbox co-commits.

## 16. Design checklist for an order placement API

Before releasing an API with side effects, review:

- [ ] Client generates a stable key per intent and preserves it across retries.
- [ ] Key is scoped by caller/tenant and operation.
- [ ] Server normalizes requests and compares fingerprints when a key already exists.
- [ ] Database enforces a unique constraint on the scoped key.
- [ ] Idempotency record, business data, and outbox commit together when sharing a database.
- [ ] Completed responses can be replayed consistently.
- [ ] In-progress requests have clear status, timeouts, and polling/retry policies.
- [ ] Keys have a retention period matching retry and reconciliation windows.
- [ ] No email/webhook/message broker calls occur inside database transactions.
- [ ] Critical notifications use an outbox or an equivalent durable mechanism.
- [ ] Publisher has claim/lease, retry, backoff, and error observability.
- [ ] Consumers/providers have appropriate idempotency or deduplication mechanisms.
- [ ] No exactly-once claims are made for external side effects lacking provider guarantees.
- [ ] Integration tests cover concurrent requests, rollbacks, timeouts, and publisher crashes.

A sound design clearly separates three facts: clients may resend the same intent; database transactions guarantee atomicity only within managed resources; and network notifications need dedicated delivery, retry, and deduplication mechanisms. When the idempotency record, order, and outbox are written in the same transaction, the application can return consistent results for duplicate requests and continue dispatching notifications after commit without holding transactions open across network waits.
