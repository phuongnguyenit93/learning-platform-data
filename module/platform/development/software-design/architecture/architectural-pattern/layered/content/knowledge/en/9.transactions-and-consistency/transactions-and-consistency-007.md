# Designing Idempotent Operations for Retried Requests

In a layered system, a use case can be invoked multiple times even when the user performs only one action. A client may resend a request after a timeout, a browser may submit twice if a user clicks repeatedly, or a message broker may redeliver a message when a consumer has not yet acknowledged processing. If every receipt produces a new change, the system may create duplicate orders, charge accounts multiple times, or send repeated notifications.

An **idempotent** operation guarantees that executing the same intent multiple times has the same business effect as executing it once. This design lets an application tolerate retries and duplicate deliveries while protecting data state.

In the **Learning to organize software using layered architecture** module, the Presentation layer receives requests, Application coordinates use cases, Domain protects rules, and Infrastructure persists state or calls external systems. Idempotency must be designed across those boundaries: accurately identifying duplicate requests, coordinating transactions, and ensuring side effects are not executed multiple times.

## 1. Why Might a Request Be Sent Multiple Times?

Retries commonly occur in legitimate situations:

- A client sends a request and does not receive a response before its timeout expires.
- The server commits the transaction, but the connection drops before the response reaches the client.
- A proxy, gateway, or HTTP library automatically retries on transient network errors.
- A user clicks the pay or place-order button multiple times because the UI has not responded yet.
- A message broker redelivers a message when a consumer finished processing but crashed before acknowledging.
- A background job reruns after a worker terminates abruptly.

The tricky part is that the sender does not always know whether the previous attempt succeeded. For example, the server may have saved the order while the client only saw a timeout. If the client retries with a new `POST` and the server does not recognize it as the same intent, a second order may be created.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Presentation
    participant A as Application
    participant DB as Database
    C->>P: POST /orders (request K)
    P->>A: PlaceOrder(K)
    A->>DB: Create order and save result
    DB-->>A: COMMIT succeeds
    A-->>P: OrderCreated
    Note over P,C: Response lost on network
    C->>P: Retry POST /orders (request K)
    P->>A: PlaceOrder(K)
    A->>DB: Look up idempotency key K
    DB-->>A: Already completed, return old result
    A-->>P: OrderCreated (same orderId)
    P-->>C: Response of original order
~~~

The server cannot rely on whether the client received the response. It needs a stable identifier for a business intent and a place to store the processing result.

## 2. What Does Idempotency Mean?

An idempotent operation yields the same business effect whether executed once or multiple times with the same intent. Calling an operation to set delivery status to `DELIVERED` multiple times leaves the final state as `DELIVERED`. Conversely, an operation that adds 1 to a quantity on every call is not naturally idempotent: resending it twice increases the quantity twice.

| Operation | Property | Reason |
|---|---|---|
| Set order status to `CANCELLED` | Potentially idempotent | Repeated calls converge on the same state value |
| Get order details | Idempotent in state effects | Queries do not mutate business data |
| Create a new order with `POST` | Not naturally idempotent | Each request can create a new order |
| Add an amount to a balance | Not naturally idempotent | Each call can increase the balance further |
| Record payment with the same unique request code | Can be idempotent if properly protected | System recognizes and avoids recording the same intent twice |

Idempotency does not necessarily mean the response must be byte-for-byte identical on every call. Systems typically return the same business result, such as the same `orderId` and initial creation status. Timestamp headers or tracing metadata may differ. What matters is that no additional business effect occurs.

It is also important to distinguish idempotency from "exactly once." In distributed systems, networks and processes can fail at many points; guaranteeing end-to-end transmission and processing of a message strictly once is very difficult. Practical designs usually accept at-least-once delivery and use idempotency and deduplication so the final effect is not duplicated.

## 3. Identifying an Intent: Idempotency Key

For operations that are not naturally idempotent, such as creating an order or processing payment, the client can send an **Idempotency Key**. The key is a unique code representing a specific business intent. If the client retries that intent, it must reuse that same key. When the user starts a new action, the client generates a new key.

Example request:

~~~http
POST /api/orders
Idempotency-Key: 6a9d3b10-2ef5-4b76-8f3e-14dfe1a8c702
Content-Type: application/json

{
  "productId": "d9f0c19b-7b28-4c82-b6c5-5d0a10c4e300",
  "quantity": 2
}
~~~

Keys should be scoped appropriately, such as by tenant or customer, operation name, and key:

- `tenant`/`customer`: prevents one user from accidentally or intentionally colliding with another user's key.
- `operation`: the same key string for creating an order does not collide with issuing a refund.
- `idempotency key`: identifies the logical execution.

An identifier can be a random UUID generated by the client, or issued by an operation-initiation API. The key does not replace authentication and authorization. The server must still authenticate the caller and verify access rights to the resource.

Do not generate a new key on each retry. If the key changes, the server treats it as a new intent and may execute the business operation again.

## 4. Tracking Processing State and Results

The server needs to store key state to recognize already-processed requests. An idempotency table can contain:

| Field | Meaning |
|---|---|
| `tenant_id` / `customer_id` | Ownership scope of the key |
| `operation` | Operation name, e.g., `CREATE_ORDER` |
| `idempotency_key` | Intent identifier |
| `request_hash` | Fingerprint of request content |
| `status` | `PROCESSING`, `COMPLETED`, or a retryable error state |
| `resource_id` | ID of the created or modified resource |
| `response_status` | HTTP status code of original outcome if replay is needed |
| `response_body` | Stored response content if required by policy |
| `created_at` / `expires_at` | Creation timestamp and key retention expiration |

A unique constraint on the `(tenant, operation, idempotency_key)` tuple is essential so concurrent requests cannot claim the same key simultaneously.

~~~sql
CREATE TABLE idempotency_record (
    tenant_id        UUID NOT NULL,
    operation        VARCHAR(80) NOT NULL,
    idempotency_key  VARCHAR(120) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    status           VARCHAR(20) NOT NULL,
    resource_id      UUID,
    response_status  INTEGER,
    response_body    TEXT,
    created_at       TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

This schema is illustrative. JSON, UUID, timestamp types, and response storage details should be adapted to your database. Storing the full response body is not always required; if the resource can be safely retrieved via `resource_id` and the result does not mutate, you can store the ID and necessary metadata and reconstruct the response.

### Verifying Request Fingerprints

If a key is reused with a different payload, the server should not return the old request's result for a new intent. For example, a client sends key `K` with `quantity = 2` and then accidentally reuses `K` with `quantity = 5`. The system must detect the difference and return a conflict error per the API contract.

The server can compute `request_hash` from a canonical representation of the fields meaningful to the intent: customer, product, quantity, currency, and business-affecting options. Do not hash raw JSON verbatim if property ordering or whitespace formatting can change without altering meaning. Nor should per-request headers like trace IDs be included in the fingerprint.

## 5. Processing Flow for Requests with an Idempotency Key

A synchronous flow can work as follows:

1. Presentation authenticates the request, validates the key format, and extracts caller identity.
2. Application builds the command and determines key scope and request fingerprint.
3. Infrastructure attempts to create the idempotency record protected by a unique constraint.
4. If the key is already completed and the fingerprint matches, Application returns the result from the prior execution.
5. If the key exists with a different fingerprint, return a conflict error.
6. If this is the first execution, enforce business rules and write changes along with the idempotency result in one transaction.
7. Commit the transaction and return the response.

The crucial point is that **claiming the key, applying business changes, and saving the result must be coordinated atomically when stored in the same database**. If the order commits without saving the idempotency record, a retry may create a second order. If the idempotency record shows `COMPLETED` while the business change rolled back, the client may receive a false success.

~~~mermaid
flowchart TD
    S[Receive request and key] --> V[Authenticate, validate, and compute fingerprint]
    V --> C{Key already exists?}
    C -->|No| R[Claim key with unique constraint]
    R --> B[Execute business logic]
    B --> T[Save changes and result in transaction]
    T --> O[Commit and return response]
    C -->|Yes| H{Fingerprint matches?}
    H -->|No| X[Return conflict error]
    H -->|Yes| D{Completed?}
    D -->|Yes| P[Replay previous result]
    D -->|Processing| W[Return processing status or retry guidance]
~~~

Never implement this as a "check if key exists, and if not, insert" sequence without concurrency protection. Two requests can both read that no row exists and both proceed. A database unique constraint or atomic claim/lock is the ultimate line of defense.

### Coordinating Transactions in a Spring Application

For operations modifying data in a single database, claiming the key, writing the order, and saving the result can share the same transaction:

~~~java
@Service
public class PlaceOrderService {
    private final IdempotencyRepository idempotency;
    private final OrderRepository orders;

    public PlaceOrderService(
            IdempotencyRepository idempotency,
            OrderRepository orders) {
        this.idempotency = idempotency;
        this.orders = orders;
    }

    @Transactional
    public PlaceOrderResult execute(
            PlaceOrderCommand command,
            IdempotencyScope scope,
            String key,
            String requestHash) {

        var existing = idempotency.find(scope, key);

        if (existing.isPresent()) {
            var record = existing.get();

            if (!record.matches(requestHash)) {
                throw new IdempotencyKeyConflictException();
            }

            if (record.isCompleted()) {
                return record.toResult();
            }

            throw new RequestAlreadyProcessingException();
        }

        // Must be performed via an insert/claim protected by a unique constraint.
        // If another request races to claim the key, only one wins.
        idempotency.claim(scope, key, requestHash);

        Order order = Order.place(
                command.customerId(),
                command.productId(),
                command.quantity()
        );
        orders.save(order);

        var result = new PlaceOrderResult(order.getId());
        idempotency.complete(scope, key, result);

        return result;
    }
}
~~~

This example illustrates the flow, not a complete implementation for every database. `claim` must rely on an atomic operation guarded by a database unique constraint. If another request wins the race, the losing request must re-read the record after the winning transaction commits, then replay the result or return a processing status. Handling unique violations and transaction rollbacks depends on the database and framework; do not catch a constraint error inside the same transaction and keep using a transaction already marked rollback-only.

In the synchronous example, the key record and order changes commit together. If business processing fails before commit, the transaction rolls back both. If commit succeeds but the response is lost, a retry sees the `COMPLETED` record and returns the same `orderId`.

## 6. Handling Concurrent Requests and In-Progress State

Two requests with the same key may arrive nearly simultaneously. The system must clearly determine which request owns execution:

- One request successfully claims the key and executes business logic.
- The other request encounters a unique conflict or reads a `PROCESSING` record.
- The second request does not re-execute business logic. It may wait briefly within a timeout, return an "in progress" status with retry guidance, or return 409/425 per the API contract.

If the operation is short and everything sits inside one transaction, the idempotency record might not be visible as `PROCESSING` to another transaction before commit. Competing requests are serialized or rejected by the database via the unique constraint; once the first transaction commits, the later request reads the completed result. This is often the simplest model.

For long tasks or asynchronous processing, you can commit the `PROCESSING` status first along with a `lease_until` or `owner_token`. A worker processes the task and updates it to `COMPLETED`. If the worker dies, a recovery process can reclaim the job after the lease expires. Use controlled claiming so two workers never process the same task concurrently.

Do not hold a database transaction open for minutes merely to represent an active job. Long transactions hold locks and connections, degrading availability. For async work, store the job intent and outbox in a short transaction, then execute outside.

## 7. Distinguishing Retryable Errors from Completed Results

Not every failure should be stored as a completed result:

- Validation errors prior to accepting the command can usually be returned immediately; depending on contract, the key may remain unclaimed.
- Deterministic business rejections such as a discontinued product may or may not be persisted as final results, provided the policy is clearly defined.
- Transient failures like database unavailability or pre-commit timeouts generally need to allow retries.
- Failures occurring after external side effects may have happened without receiving a response represent an indeterminate state; never simply delete the key and re-invoke as if nothing happened.

A common policy is marking `COMPLETED` only for decided and committed outcomes. For transient errors before side effects, the transaction rolls back so a retry can run. For asynchronous jobs, the record can transition to `FAILED_RETRYABLE` or `FAILED_FINAL` depending on cause.

What matters is defining retry states and behavior per error category. If every exception is saved as `COMPLETED`, clients cannot retry transient errors. If every error deletes the key, executed side effects may be repeated.

## 8. Protecting Side Effects Outside the Database

A database transaction does not automatically cover HTTP calls to a payment gateway, sending emails, or publishing messages. For instance, an application might charge a payment successfully and then time out before saving the order status. Retrying the entire use case could charge the customer a second time.

Several safeguards apply:

**Use provider-side idempotency keys.** If the payment gateway supports keys, pass the same key for the same payment intent. When the request is retried, the provider can return the result of the already-executed transaction. Verify the provider's key scoping and retention period.

**Use Transactional Outbox for event publishing.** In the same transaction as business changes and the idempotency record, save an outbox message. A worker reads the outbox and publishes to the broker. If the worker publishes successfully but crashes before marking it sent, the message may be resent; consumers still need to deduplicate by event ID or handle idempotently.

**Use state machines and reconciliation.** For payments or integrations lacking idempotency support, persist states like `PENDING`, `AUTHORIZED`, `CAPTURED`, or `UNKNOWN`. When outcomes are unclear, query the provider via merchant or transaction reference to reconcile before retrying. Compensating actions may be needed if steps cannot be rolled back.

~~~mermaid
flowchart LR
    A[Application transaction] --> B[(Order + Idempotency + Outbox)]
    B --> C[Outbox worker]
    C --> D[External provider / Broker]
    D --> E[Consumer]
    E --> F[(Deduplication record + Effect)]
~~~

This is multi-step coordination, not an automatic distributed transaction. An outbox prevents losing the intent to emit events on database commit, but it does not automatically ensure consumers receive messages only once. Consumers need their own idempotency.

## 9. Key Scope, Security, and Retention

Idempotency keys must be managed as transaction-control data:

- Scope keys by tenant or user and operation name to prevent unintended collisions.
- Before replaying a result, still authenticate the caller and verify resource access rights. Never allow a key to become a token that leaks another user's data.
- Do not log sensitive keys or payloads in a way that exposes data. Log a safe hash or correlation ID instead.
- Limit key length and format to prevent resource abuse.
- Set a retention window aligned with retry windows and reconciliation periods. Deleting keys too early can allow a late retry to reapply the effect.
- Define a clear expiration policy: reject expired keys, allow reuse after cleanup, or retain tombstones longer. Behavior must not depend unpredictably on cleanup job schedules.

If a response contains personal data or data subject to changing permissions, consider storing `resource_id` and reconstructing the response after checking authorization rather than replaying the verbatim cached response body.

## 10. API Design and Responses for Retried Requests

Presentation should clearly document key usage. For example, an order creation endpoint requires the `Idempotency-Key` header; API docs state that clients must keep the same key when retrying the same action.

Cases can be represented as follows:

| Situation | Suggested API Behavior |
|---|---|
| New key, valid request | Execute and return resource creation result |
| Completed key, matching fingerprint | Return the result from the prior execution |
| Key already used with a different payload | Return conflict error, such as `409 Conflict` |
| Key currently processing | Return processing status or allow client to retry later |
| Expired key | Apply published expiration policy |

Exact HTTP status codes depend on the API contract. You can use `202 Accepted` for accepted async work not yet finished, or `409 Conflict` (or another appropriate code) when a key is reused with a different payload. Replayed responses should preserve the semantics of the original outcome, such as the original resource ID and status code if promised by the API.

Do not treat every request with an identical body as the same intent. A user can legitimately place two identical orders. It is the stable key that tells you the client is retrying the same action; the fingerprint merely detects misuse of a key with altered content.

## 11. Testing Idempotency

Tests should prove that business effects occur only once across retry scenarios:

- Sending twice with the same key and payload: only one order is created, and both responses point to the same `orderId`.
- Sending the same key with a different payload: the subsequent request is rejected per contract.
- Sending two concurrent requests with the same key: only one request is permitted to execute the side effect.
- Transaction rollback before commit: a valid retry can execute again.
- Commit succeeds but response is lost: retry returns the stored result.
- Another user or tenant uses the same key string: cannot read results outside their scope.
- Consumer receives the same event again: business effect is not applied a second time.
- Key expires: behavior follows the defined retention policy.

With Spring, use integration tests running parallel requests via `ExecutorService` or `CountDownLatch` to test unique constraints and transactions. Tests must verify the count of business records, call counts on mock external providers, and the response returned to each request. A unit test mocking only repositories is insufficient to prove race conditions are blocked by the database.

## 12. Checklist for Designing Idempotent Operations

Before shipping a retryable endpoint or consumer, ask yourself:

1. What constitutes one business intent, and who generates its stable identifier?
2. How is the key scoped by tenant/user and operation?
3. Does the server verify a fingerprint to detect key reuse with a different payload?
4. Which unique constraint or atomic claim prevents two requests from executing concurrently?
5. Are business changes and idempotency results committed atomically?
6. If a request is currently processing, what response and retry guidance does the client receive?
7. Do external non-database side effects support provider keys, outbox, deduplication, or reconciliation?
8. How long are keys retained, and how is expiration handled?
9. Are retries, post-commit failures, concurrent races, and redelivered messages tested?

Designing idempotency is not just adding a header to a controller. It is a cross-layer contract for identifying an intent, coordinating state, and replaying results. When Presentation preserves keys, Application coordinates use cases, Domain enforces rules, and Infrastructure uses transactions, unique constraints, and deduplication mechanisms, the system can tolerate retries without duplicating business effects.
