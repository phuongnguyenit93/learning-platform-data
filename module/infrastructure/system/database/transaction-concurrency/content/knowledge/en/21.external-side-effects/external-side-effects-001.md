# Atomicity Boundaries When Combining Databases with HTTP, Email, or Files

## What Does a Database Transaction Protect?

A database transaction groups multiple read and write operations into a single unit with ACID properties. When the transaction commits, the changes belonging to that transaction are confirmed; when it rolls back, the database undoes the uncommitted changes. This mechanism operates within the scope of resources managed by the database and the transaction manager.

For example, a money transfer operation can update two accounts within the same transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE id = :source_account;

UPDATE accounts
SET balance = balance + 500000
WHERE id = :destination_account;

COMMIT;
```

If a statement fails before commit, the application rolls back and both changes are undone. The database can guarantee that no state exists where money is deducted from the source account without being credited to the destination account, provided the statements actually run within the same transaction.

That boundary changes when the operation also sends an HTTP request, sends an email, or writes a file. These external systems do not automatically participate in the database transaction. A `ROLLBACK` command cannot recall an HTTP request that another server has already processed, retract an email already accepted by a provider, or erase the effect of a file already written to the filesystem.

**Atomicity inside the database does not mean atomicity across the entire system.** Each system has its own state, commit mechanism, and failures. The application must design how to coordinate between them.

## Why Calling External Services Inside a Transaction Does Not Create Atomicity

Suppose an application creates an order and calls a shipping service to schedule delivery:

```java
@Transactional
public Order createOrder(CreateOrderRequest request) {
    Order order = orderRepository.save(Order.from(request));
    shippingClient.createShipment(order);
    return order;
}
```

The code looks like a single workflow, but `@Transactional` only controls the database transaction configured for the method. The HTTP client does not automatically join that transaction. There are two critical failure windows:

1. The shipping service creates the delivery schedule, and then the database transaction rolls back. The delivery schedule still exists even though the internal order was not committed.
2. The database commits successfully, but the HTTP call fails or the application crashes before sending the request. The order exists without a delivery schedule.

Reversing the order of the two operations does not solve the problem. If you call HTTP first and then write to the database, you can create an external side effect without internal data. If you commit the database first and then call HTTP, you can have internal data without the external side effect.

Even when the HTTP call is inside a `@Transactional` method, the database only knows the outcome of database operations. It cannot ask a remote server to undo already completed work. A timeout also does not prove the remote server has not processed the request: the server may have committed the work while the response was lost.

## Failure Windows When Coordinating Two Systems

Consider a two-step workflow: writing an order to the database and calling an external service.

| When the failure occurs | Database state | External service state | Risk |
| --- | --- | --- | --- |
| Before writing to the database | No order yet | No side effect yet | Can be retried from the beginning. |
| After writing but before commit | Uncommitted transaction | Service not yet called | Rollback can undo the database part. |
| External service succeeds, then database rolls back | No committed order | External side effect already exists | The two systems are inconsistent. |
| Database commits, process stops before calling service | Order exists | No external side effect yet | Requires a mechanism to resume committed work. |
| External service finishes processing but response is lost | Depends on internal commit timing | Side effect may already exist | Blind retries may create duplicate side effects. |
| External service rejects the business operation | Order may already exist | No desired side effect | Needs an error state, retry, or compensating action. |

These scenarios appear with payments, sending emails, calling partner APIs, uploading files to object storage, writing documents to a filesystem, and publishing messages. The common thread is that multiple places store state, yet there is no single shared transaction manager controlling all of them.

## Does Keeping the Transaction Open During an HTTP Call Help?

In general, you should not keep a database transaction open while waiting for an HTTP service. Doing so does not provide distributed rollback, while it prolongs the duration of holding connections, locks, and snapshots.

For example, if a partner service takes 8 seconds to respond, the transaction may hold locks for that entire time. Many other requests must wait; the connection pool gets exhausted; deadlocks and timeouts can increase. Even if the HTTP client returns an error, the application still does not know for certain that the remote server did not perform the operation.

Use a database transaction only for the database work that must be consistent. Commit early after persisting the state and the intent to execute, then use a worker or a recoverable process to communicate with the external system.

Some systems use distributed transactions or two-phase commit (2PC). That approach can only coordinate resource managers that participate in the proper protocol and are configured compatibly. Standard HTTP APIs, email providers, and filesystems are not XA participants that a database can ask to prepare/commit. 2PC also introduces operational dependencies, resource locking, and potential blocking if the coordinator fails. Therefore, you cannot assume that wrapping an HTTP call or email send in `@Transactional` gives you a distributed transaction.

## Transactional Outbox: Storing Send Intent Alongside Business Data

A common way to handle external side effects is the **transactional outbox**. Instead of calling the external service directly inside the transaction that creates the data, the application writes an outbox record describing the work to be performed. The business record and the outbox record are committed in the same database transaction.

After commit, a worker reads the outbox, sends the HTTP request or email, and updates the delivery status. If the worker stops, the work remains in the database so another worker can resume it.

```mermaid
flowchart TD
    A[Receive order creation request] --> B[Begin DB transaction]
    B --> C[Write order]
    C --> D[Write outbox event]
    D --> E[COMMIT both]
    E --> F[Worker reads outbox]
    F --> G[Call HTTP or email provider]
    G --> H{Outcome known?}
    H -- Success --> I[Mark SENT]
    H -- Transient error --> J[Schedule retry]
    H -- Unknown outcome --> K[Retry with same key or reconcile]
    J --> F
    K --> F
```

### Outbox Table Structure

The example below uses PostgreSQL:

```sql
CREATE TABLE outbox_events (
    id              UUID PRIMARY KEY,
    aggregate_type  VARCHAR(100) NOT NULL,
    aggregate_id    VARCHAR(100) NOT NULL,
    event_type      VARCHAR(150) NOT NULL,
    payload         JSONB NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts        INTEGER NOT NULL DEFAULT 0,
    available_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at         TIMESTAMPTZ,
    last_error      TEXT,
    CONSTRAINT ck_outbox_status
        CHECK (status IN ('PENDING', 'PROCESSING', 'SENT', 'FAILED'))
);

CREATE INDEX ix_outbox_pending
    ON outbox_events (available_at, created_at)
    WHERE status IN ('PENDING', 'PROCESSING');
```

`id` is the stable identifier of the event. `aggregate_type` and `aggregate_id` indicate which entity the event belongs to. `event_type` describes the action to perform; `payload` contains the data the worker needs to execute it. `status`, `attempts`, `available_at`, and `last_error` support retries and operations.

Not every system needs these exact columns. You can add `locked_until`, `worker_id`, `version`, `correlation_id`, `tenant_id`, or `deduplication_key` depending on requirements. What matters is that the outbox record must be written in the same transaction as the business change that requires it.

### Writing Business Data and Outbox in the Same Transaction

```java
@Service
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    public OrderApplicationService(
            OrderRepository orderRepository,
            OutboxRepository outboxRepository,
            ObjectMapper objectMapper) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Order createOrder(CreateOrderRequest request) {
        Order order = orderRepository.save(Order.from(request));

        OrderCreatedPayload payload = new OrderCreatedPayload(
                order.getId(),
                order.getCustomerEmail(),
                order.getTotalAmount());

        outboxRepository.save(new OutboxEvent(
                UUID.randomUUID(),
                "Order",
                order.getId().toString(),
                "ORDER_CREATED",
                writeJson(payload)));

        return order;
    }

    private String writeJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Cannot serialize outbox payload", e);
        }
    }
}
```

If saving the order succeeds but saving the outbox fails, the exception causes the transaction to roll back the order as well. If the transaction commits, both the order and the pending send task exist. A worker can continue processing even after an application restart.

In production code, the outbox entity may use JSON/JSONB instead of a JSON string, and the repository must participate in the same transaction manager as `orderRepository`. Do not send emails or make HTTP calls directly in this method; the transaction's job is to record the business data and the send intent.

### Worker Claiming and Dispatching Work

Workers must avoid having multiple instances process the same outbox record at the same time. PostgreSQL supports `FOR UPDATE SKIP LOCKED` so multiple workers can claim distinct rows:

```sql
BEGIN;

WITH candidates AS (
    SELECT id
    FROM outbox_events
    WHERE status = 'PENDING'
      AND available_at <= CURRENT_TIMESTAMP
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 20
)
UPDATE outbox_events AS event
SET status = 'PROCESSING',
    attempts = attempts + 1
FROM candidates
WHERE event.id = candidates.id
RETURNING event.*;

COMMIT;
```

After claiming, the worker commits its ownership of the work before calling the external service. Do not hold a transaction and row locks while waiting on an HTTP or email provider. Once the result is received, the worker opens another transaction to mark `SENT` or schedule a retry.

If a worker stops after claiming but before sending, the record may get stuck in `PROCESSING`. A practical design needs a lease such as `locked_until` or a mechanism to recover expired records back to `PENDING`. A worker may update a record only if it still owns the current lease or fencing token; this prevents a stale worker from overwriting state after a new worker has taken over.

### Why Can an Outbox Still Send Duplicates?

Consider this scenario:

1. The worker sends a request to the external service.
2. The external service completes the task.
3. The worker stops before marking the outbox record as `SENT`.
4. The lease expires, and another worker picks up the record and sends it again.

An outbox guarantees that the send intent is not lost once the business transaction commits. It does not by itself guarantee that the external call happens only once. The worker needs to send a stable identifier such as `outbox_events.id` as an idempotency key if the target service supports it. The receiving service should also store this identifier with a unique constraint to ignore duplicate deliveries.

If the external service does not support idempotency or status lookup by request ID, it is not always possible to distinguish "the provider has not processed it" from "the provider processed it but the response was lost." The system must adopt an explicit policy: retry and handle potential duplicates, perform manual/automated reconciliation, or route unknown outcomes to a separate handling queue. Do not mark `SENT` merely because the request was sent without sufficient evidence according to the provider's protocol.

## Combining Databases with HTTP APIs

HTTP is a request/response protocol, but the response is not absolute proof of business state. A timeout can occur before the server receives the request, during processing, after commit, or while sending the response. A client cannot deduce a single definitive state from a timeout.

### Using Idempotency Keys for Retryable Operations

If the target API supports idempotency keys, generate one stable key for a business intent and reuse that key on every retry:

```http
POST /v1/shipments
Idempotency-Key: 7d4f0d4a-9a8b-4c0e-9d9f-3e3e1b9a6a11
Content-Type: application/json

{
  "orderId": "ORD-1042",
  "addressId": "ADDR-88"
}
```

Do not generate a new key every time the HTTP client times out. If you generate a new key, the provider may treat the retry as a brand-new business request and create two shipments. The key should be bound to the outbox event or operation so that every retrying worker uses the same value.

If the target API does not support idempotency keys, look for another mechanism such as a unique client reference, a lookup API by request code, or an upsert endpoint. If there is no way to determine the outcome of an ambiguous request, you must design reconciliation and a verification-pending state.

### Classifying Errors Before Retrying

Not all HTTP errors share the same handling strategy:

| Outcome | Common handling approach |
| --- | --- |
| Timeout, connection drop, or reset after sending | Unknown outcome; retry with the same idempotency key or query status. |
| `429 Too Many Requests` | Honor `Retry-After` if present, apply backoff, and keep the same key. |
| `5xx` | May be a transient error or unknown outcome; bounded retries with the same key if the API supports it. |
| `400` due to invalid payload | Fix the data before resending; retrying the same payload usually does not help. |
| `401` or `403` | Fix authentication or permissions; do not loop indefinitely. |
| `404` | Depends on the API contract: a missing resource may be a final outcome or due to eventual consistency. |
| `409 Conflict` | Inspect conflict details and current state; do not arbitrarily change the key. |

The retry policy should enforce a limit on attempts or duration, exponential backoff, and jitter so multiple workers do not simultaneously flood a failing service. Permanent errors should transition to `FAILED` or a manual intervention queue instead of retrying forever.

### Storing Business State Instead of Pretending Every Step Commits Together

For workflows that users need to track, you can persist states such as:

```text
CREATED -> PENDING_EXTERNAL -> CONFIRMED
                         \-> RETRY_WAIT
                         \-> FAILED
                         \-> UNKNOWN
```

`UNKNOWN` is meaningful when the request has been sent but the client has not determined the outcome. A worker or reconciliation job queries the provider using the external reference, then transitions the state to `CONFIRMED` or `FAILED`. Do not automatically transition `UNKNOWN` to `FAILED` solely because of a timeout; the external task may have completed.

If the business requires an immediate API response, the API can return `202 Accepted` along with an operation ID and a status lookup URL. If a synchronous response is required, the application can wait up to a bounded timeout, while still persisting resumable state and handling unknown outcomes. An HTTP request timeout should not dictate whether the business operation exists or not.

## Combining Databases with Email

Sending email is an external side effect. An SMTP server or email provider may accept a message while the application loses the connection before receiving the response. A database rollback cannot recall an email already accepted by the provider, and a success response from the provider does not prove the email reached the inbox: the message may still be delayed, bounced, or routed to spam.

### Do Not Send Email Before the Business Transaction Commits

Unsafe example:

```java
@Transactional
public void register(RegisterRequest request) {
    User user = userRepository.save(User.from(request));
    emailClient.sendWelcomeEmail(user.getEmail());
    auditRepository.save(AuditEvent.userRegistered(user.getId()));
}
```

If the email is sent and then `auditRepository.save` fails, the transaction rolls back while the welcome email has already gone out. The recipient gets a notification about an account that was never created in the database.

If you move sending the email after commit without an outbox, the application still has a failure window: the database commits, and the process stops before calling the email provider. There is no job record telling a worker that the email needs to be sent.

### Using an Email Outbox

Inside the transaction that creates the user, persist a `USER_REGISTERED` event or an email job. A worker picks up the job after commit and sends the email:

```java
@Transactional
public User register(RegisterRequest request) {
    User user = userRepository.save(User.from(request));

    emailOutboxRepository.save(EmailOutbox.pending(
            UUID.randomUUID(),
            "WELCOME_EMAIL",
            user.getId(),
            user.getEmail()));

    return user;
}
```

The worker reads the email job, renders the content from a template, and dispatches it to the provider. When the provider confirms it has accepted the send request, the worker updates the job to `SUBMITTED` or `SENT_TO_PROVIDER` matching the exact meaning of the provider's response. State names should reflect what the system actually knows; `DELIVERED` should only be used when there is a reliable delivery event from the provider.

Email also has a duplicate-send window: the provider accepts the email, but the worker times out before saving the status. If the provider supports idempotency or a message lookup API, use the stable identifier of the email job. Otherwise, retries may send duplicate emails. You can reduce impact with recognizable content, but you cannot promise exactly-once delivery based solely on a database outbox.

For important notification emails, record delivery history, provider status, attempt count, last error, and send timestamp. Do not write unnecessary sensitive content into logs. Emails containing authentication tokens or one-time links must be designed so that duplicate sends do not create conflicting security states.

## Combining Databases with Files on a Filesystem

A filesystem may support atomic operations within its own scope, but database transactions do not automatically manage file operations. If you write a file and write metadata across two separate systems, both orderings have failure windows.

### Writing the File First, Then Writing to the Database

```text
1. Write /uploads/report.pdf
2. INSERT metadata into the database
3. COMMIT
```

If step 2 or the commit fails, the file may exist while the database has no reference to it. This is an **orphan file**. If files are large, many orphans can fill up storage.

### Writing to the Database First, Then Writing the File

```text
1. INSERT metadata with path /uploads/report.pdf
2. COMMIT
3. Write file /uploads/report.pdf
```

If step 3 fails, the database points to a nonexistent or empty file. Users may see a created document but be unable to download its contents.

There is no way to order these two operations that automatically eliminates all failure windows if the filesystem does not participate in the same transaction. A state-based workflow and recovery process are required.

### Using a Staging Area and File States

A practical implementation writes the file to a temporary area first, then uses the database to control publishing the file:

1. Generate a stable `upload_id` and save metadata with status `UPLOADING` or `STAGED`.
2. Write the content to a temporary file or temporary object storage key containing `upload_id`.
3. Validate size, checksum, content type, and access permissions.
4. Move the file to its final location or mark the object as ready.
5. Update the database metadata to `AVAILABLE` and commit.
6. Allow the application to serve downloads only when metadata is in the `AVAILABLE` state.
7. Run a cleanup job for expired staging files and reconcile final files that have no corresponding metadata.

```mermaid
flowchart TD
    A[Receive uploaded file] --> B[Create STAGED metadata]
    B --> C[Write file to staging area]
    C --> D[Verify checksum and content]
    D --> E{Valid?}
    E -- No --> F[Mark FAILED and clean up temp file]
    E -- Yes --> G[Move file to final location]
    G --> H[Update metadata to AVAILABLE]
    H --> I[Allow file download]
    C --> J{Process fails?}
    J -- Yes --> K[Recovery or expired staging cleanup job]
```

The exact ordering depends on the storage backend. If the final file is created before the `AVAILABLE` metadata commits, users still cannot access the file through the application because the application checks metadata. If updating metadata fails, orphaned final files can be cleaned up by a reconciliation job. If `AVAILABLE` metadata commits before the final file is truly ready, the application may return broken links; therefore, publish the state only after storage confirms completion according to its contract.

### Writing a Temporary File and Renaming

On a local filesystem, a common pattern is to write completely to a temporary file, flush the necessary data, and then rename to the final name. A rename within the same filesystem is typically atomic with respect to filename visibility: readers see either the old file or the new file rather than a partially written final file. Behavior and durability after power loss depend on the filesystem, operating system, and data/metadata syncing.

```java
Path temporary = uploadDirectory.resolve(uploadId + ".part");
Path destination = uploadDirectory.resolve(uploadId + ".bin");

try (FileChannel channel = FileChannel.open(
        temporary,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    ByteBuffer buffer = ByteBuffer.wrap(content);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}

Files.move(
        temporary,
        destination,
        StandardCopyOption.ATOMIC_MOVE);
```

`ATOMIC_MOVE` may not be supported if the source and destination reside on different filesystems or if the provider does not support atomic moves; the application must handle `AtomicMoveNotSupportedException` with a clear policy. Renaming a file is atomic only within that filesystem. It does not commit database metadata simultaneously and does not turn the two operations into a single transaction.

Do not overwrite a destination file without clearly defined semantics. You can generate immutable filenames using `upload_id` or a content hash to avoid two concurrent uploads writing to the same path. You should also validate user-supplied paths to prevent path traversal; prefer generating storage filenames internally and storing the original filename as separate metadata.

### Object Storage and Large Files

With object storage, it is usually best to use a temporary key or upload session, complete the multipart upload, verify the checksum, and then update database metadata to `AVAILABLE`. Do not assume object storage and the database share a transaction. Store a stable object key, version, or checksum for reconciliation.

For large files, you do not necessarily need to put the entire content into the database just to have transactions. Storing blobs in the database can be useful when sizes are small, unified backup/restore is required, or strict relational constraints are needed; however, it increases database size, backup size, and I/O load. Choose storage based on access and operational characteristics, then design the appropriate coordination state.

## When to Use Sagas and Compensating Actions

The transactional outbox ensures send intent is not lost. It does not automatically undo side effects that have already occurred in external systems. For multi-step workflows, you need a **saga**: modeling each step as a local transaction and defining compensating actions when the workflow cannot proceed.

For example, a trip booking might include:

1. Creating a booking in the internal system.
2. Reserving a seat with a transport provider.
3. Booking a room with an accommodation provider.
4. Charging payment with a payment provider.

If room booking fails after the transport reservation succeeds, the saga can request cancellation of the transport reservation. If payment capture fails after the room is booked, the saga can cancel the room according to policy or transition to a state requiring intervention. Compensating actions are new business operations that can themselves fail or be delayed; they are not physical rollbacks that erase the history of prior steps.

| Completed step | Possible compensating action |
| --- | --- |
| Seat reservation | Cancel reservation. |
| Room booking | Cancel booking if terms allow. |
| Payment capture | Refund or create a refund request. |
| Send email | Usually cannot be recalled; send a correction notice if necessary. |
| Publish file | Revoke access permissions or mark the file as no longer valid. |

Not every side effect can be fully compensated. A sent email cannot be pulled back from the recipient's inbox; a user may have already downloaded a file; a partner may have already begun fulfilling an order. Therefore, a saga must define intermediate states, timeouts, retries, compensating actions, and manual handling procedures for each step.

## Designing a State Machine for Out-of-Transaction Work

An integration job should have states expressing the progress and outcomes known to the system:

| State | Meaning | Next action |
| --- | --- | --- |
| `PENDING` | The job has been committed and is waiting for a worker. | Claim for processing. |
| `PROCESSING` | A worker holds a processing lease. | Complete, renew lease, or let lease expire. |
| `RETRY_WAIT` | Encountered a retryable error. | Wait for `available_at`, then retry. |
| `UNKNOWN` | The request may have been processed by the provider, but the outcome is undetermined. | Look up status, retry with idempotency key, or reconcile. |
| `SUCCEEDED` | The provider confirmed success according to contract. | Record completion and emit follow-up events if needed. |
| `FAILED` | Final error or retry policy exceeded. | Surface error, compensate, or handle manually. |
| `CANCELLED` | The job was cancelled per business rules. | Clean up resources or run compensation if needed. |

Not every integration needs all of these states. Use enough states to distinguish not yet sent, currently sending, unknown outcome, succeeded, and failed. Avoid using a single `sent` boolean flag if the system needs to recover from timeouts or multiple retries.

Every state transition should have explicit guards. For example, a worker should only mark `SUCCEEDED` if it still holds the current lease; a stale worker must not overwrite a result confirmed by a newer worker. Use optimistic locking with a `version` column, or monotonically increasing fencing tokens, to protect updates when multiple workers can take over the same job.

## Idempotency on Both Sides

When coordinating a database and an external service, there are typically two layers of idempotency:

- **Sender side:** the outbox event has a stable ID; the worker uses that same ID as the idempotency key across all retries.
- **Receiver side:** the external service stores processed IDs or enforces a unique business key so it does not apply the side effect twice.

If you also manage the receiving system, you can create an inbox table:

```sql
CREATE TABLE inbox_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    UUID NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_inbox_messages
        PRIMARY KEY (consumer_name, message_id)
);
```

The consumer inserts the inbox record and updates business data in the same transaction. If the message is redelivered, the unique constraint indicates the message was already received; the consumer skips the duplicate side effect and acknowledges the message per the broker protocol. This achieves an idempotent effect on the receiving side, even though the transport may deliver messages multiple times.

If the target service is a third party, you cannot add an inbox table to their system. You must rely on the idempotency API, client reference, status query, or reconciliation workflow provided by the provider. Do not assume that sending the same body twice will automatically be treated by the provider as the same operation.

## Ordering When There Are Multiple External Side Effects

A single order may generate multiple events: `ORDER_CREATED`, `PAYMENT_REQUESTED`, `ORDER_CONFIRMED`. Workers running in parallel could deliver a later event before an earlier one if there are no ordering rules. If the receiving service depends on order, ordering must be defined per aggregate or business key.

Some common approaches:

- Record an incrementing `aggregate_version` in the event so the receiving service rejects or defers out-of-order versions.
- Allow only one worker at a time to process events for the same aggregate, while different aggregates still run in parallel.
- Use a partition key based on `aggregate_id` when publishing events through a broker that guarantees per-partition ordering.
- Have the consumer inspect the current state and handle stale events idempotently.

Do not rely on record creation timestamps for ordering when multiple transactions commit concurrently or machine clocks drift. Business ordering should be represented by a database-assigned version or sequence scoped to the aggregate.

## Retries, Backoff, and Error Queues

Retries help recover from transient failures, but unbounded retries can worsen the condition of a target service. A well-behaved worker should:

1. Classify retryable errors versus final errors.
2. Use exponential backoff, such as increasing wait intervals with attempt count.
3. Add jitter so multiple workers do not retry at the exact same instant.
4. Respect `Retry-After` headers or provider quotas.
5. Limit the number of attempts or total job lifetime.
6. Route exhausted jobs to a dead-letter queue or an attention-required state.
7. Record the last error, correlation ID, and provider reference code for reconciliation.

When a worker does not know whether the provider processed the request, the error must be classified as `UNKNOWN` rather than always treated as a definite failure. Retrying with the same idempotency key can resolve cases where the provider supports it. Otherwise, look up status before resending or escalate to a reconciliation workflow.

## Ensuring Recovery and Reconciliation

An integration workflow is incomplete if it only covers the happy path. You must be able to answer: what happens if a worker dies after claiming, if the provider times out, if a temporary file is left behind, and who detects when database state diverges from the provider?

Common operational mechanisms include:

- Leases or timeouts to take over jobs stuck in `PROCESSING`.
- Cleanup jobs for expired outbox/inbox records per retention policy.
- Cleanup jobs for staging files and orphan files after a safety window.
- Periodic reconciliation between external references in the database and provider state.
- Dashboards tracking counts of `PENDING`, `RETRY_WAIT`, `UNKNOWN`, `FAILED`, age of the oldest job, and error rates.
- Alerts when jobs breach SLAs or fail repeatedly.
- Controlled manual retry tooling that preserves the idempotency key and writes an audit log.

Do not delete an `UNKNOWN` record just to clean up the table. It represents an undetermined outcome; you must reconcile before concluding that the external side effect did not occur.

## Choosing a Design Pattern by External Side Effect Type

| External side effect | Common suitable pattern | Key considerations |
| --- | --- | --- |
| HTTP to partner API | Transactional outbox + idempotency key + status query | A timeout does not determine the outcome; retain the external reference. |
| Email | Email outbox + bounded retry + provider history | Sent emails cannot be recalled; accepted status differs from delivered. |
| Local file | Staging file + atomic rename on the same filesystem + metadata state | Rename does not commit the database; orphan cleanup and path validation are needed. |
| Object storage | Temporary upload key + checksum + `AVAILABLE` metadata + cleanup | Object storage and the database have independent lifecycles. |
| Multiple business services | Saga + outbox/inbox + compensating actions | Compensation is a new operation and can fail. |

If data must be committed synchronously with metadata and is of an appropriate size, storing the content directly in the database can place it inside the same transaction. This is an architectural trade-off, not the default solution for every file or external service.

## Comprehensive Example: Creating an Order, Sending Email, and Creating a Shipment

Suppose an order creation API needs to persist data, send a confirmation email, and request a partner to create a shipment. A design might consist of:

1. The API checks the idempotency key to detect client retries.
2. In a single database transaction, create the order in `PENDING_CONFIRMATION` state, and persist an email outbox event and a shipment outbox event.
3. Commit. From this point on, the order and both send intents are durably stored.
4. The email worker sends the confirmation email and records the provider's returned status. On timeout, the worker keeps an unknown state and retries according to policy.
5. The shipment worker calls the partner API with a stable external reference. If the partner supports idempotency keys, use the outbox event ID.
6. When the partner confirms the shipment, the worker updates the shipment reference and order status inside a database transaction.
7. If the partner permanently rejects it, transition the order to an error state or route it for staff handling per business rules.
8. A reconciliation job detects stuck tasks, shipments created without internal confirmation, or emails lacking a final outcome.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant DB as Database
    participant EW as Email Worker
    participant SW as Shipment Worker
    participant P as Partner API
    C->>A: POST /orders + Idempotency-Key
    A->>DB: BEGIN
    A->>DB: INSERT order + email outbox + shipment outbox
    A->>DB: COMMIT
    A-->>C: 202 Accepted + orderId
    EW->>DB: Claim email event
    EW->>P: Send email
    EW->>DB: Save provider result
    SW->>DB: Claim shipment event
    SW->>P: Create shipment + stable key
    P-->>SW: Shipment reference
    SW->>DB: Save shipment reference and order state
```

If the client does not receive the `202` response, it resends the request with the same idempotency key. The API returns the already created order or the in-progress operation status. Workers continue from the outbox even if the API process has restarted. If the shipment provider created the shipment but the worker stopped before saving the result, the worker uses the same key or queries by external reference so it does not create a second shipment.

Email and shipment may complete at different times. The database must represent partial states instead of assuming the entire workflow finished as soon as the API returned a response. If the business requires confirming the order only after the shipment is created, the state machine transitions `PENDING_CONFIRMATION` to `CONFIRMED` once confirmation is received; on failure, it follows the defined error branch.

## Error-Prone Practices

| Practice | Problem | Improvement |
| --- | --- | --- |
| Calling HTTP or sending email inside `@Transactional` and expecting rollback to undo side effects | External side effects do not belong to the database transaction. | Write to an outbox inside the transaction and process after commit. |
| Writing to the database and then calling an API without saving the pending task | The process can stop between commit and the call. | Write the outbox alongside business data. |
| Retrying HTTP with a new idempotency key | The provider may create a new side effect each time. | Keep the key stable per business intent. |
| Marking the outbox `SENT` before calling the provider | If the process stops before sending, the task is lost. | Mark it only after an appropriate outcome from the provider. |
| Calling the provider successfully and marking `SENT`, without deduplication support | The process can stop between the two steps and send duplicates on retry. | Use receiver-side idempotency or reconciliation. |
| Holding a DB transaction open while waiting on HTTP | Holds locks and connections for a long time without enabling distributed rollback. | Claim the task in a short transaction and call outside the transaction. |
| Writing DB metadata before the file is ready | Users may see a file that does not yet exist. | Use staging and publish `AVAILABLE` only after the file is ready. |
| Writing the final file before saving metadata and skipping cleanup | Orphan files accumulate. | Maintain an upload ID, state, and an orphan cleanup job. |
| Treating timeouts as definite failures | The provider may have already completed the operation. | Use `UNKNOWN`, query status, or retry with the same key. |
| Retrying all errors indefinitely | Creates heavy load and repeats permanent failures. | Apply backoff, retry limits, dead-lettering, and manual handling. |

## Verifying Failure Windows

When building an integration, simulate failures at the handoff points between the two systems. Key scenarios include:

1. Business write succeeds, but outbox write fails: the transaction must roll back both.
2. Outbox commits, then the API stops before returning a response: a client retry with the same key must receive the already created operation.
3. Worker claims an event and stops before sending: the lease expires and another worker can take over.
4. Provider executes the task, but the response is lost: retrying with the same key or reconciling does not create a second side effect.
5. Provider returns a transient error: the job transitions to `RETRY_WAIT` with an appropriate retry timestamp.
6. Provider returns a final error: the job transitions to `FAILED` and triggers the corresponding business workflow.
7. File is written, but metadata update fails: the file is identified as an orphan and can be safely cleaned up.
8. Metadata transitions to `AVAILABLE`, but the file is no longer accessible: reconciliation detects and corrects the state or restores the file.
9. A stale worker whose lease expired keeps running: fencing tokens or optimistic locking prevent the stale worker from overwriting newer results.
10. Two workers receive the same event: atomic claiming and receiver-side idempotency protect against duplicate side effects.

Testing should use a real database or an integration environment with real transactions and locks. For HTTP, you can use a mock server capable of completing the task and intentionally dropping the response. For the filesystem, test stopping the process between writing the file and updating metadata. The goal is to verify that the system recovers properly from every committed state, not merely to verify the happy path.

## Practice Exercise

An endpoint `POST /invoices` creates an invoice in the database, uploads the PDF to object storage, and sends an email with a download link attached. Design a workflow that answers the following questions:

1. If the database commits but the upload fails, what state is the invoice in? Should the user be allowed to download the file?
2. If the upload succeeds but the metadata update fails, how do you identify and clean up the orphaned object?
3. If the email provider accepts the email but the application times out before saving the result, how is the retry performed?
4. Why can't a single `@Transactional` roll back the invoice, object storage, and email together?
5. What states are needed to distinguish uploading, sending email, unknown outcome, and completed?

A sound design can create the invoice in `PENDING_DOCUMENT` state, write the upload job to the outbox in the same transaction, and then have a worker upload to a temporary key and verify the checksum. Once the object is ready, the worker updates metadata and transitions the invoice to a downloadable state. The email job is created or triggered only after the document is ready if the email needs the download link. The email worker uses a stable job identifier, records the provider response, and treats timeouts as unknown outcomes. Reconciliation jobs handle orphaned uploads, metadata missing an object, and emails with undetermined outcomes.

Such a design does not turn the database, object storage, and email provider into a single shared transaction. Instead, it establishes a workflow with durable state that can be retried, reconciled, and recovered when individual systems fail.
