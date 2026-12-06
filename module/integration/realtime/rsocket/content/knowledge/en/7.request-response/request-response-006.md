# Retrying on Lost Responses and the Risk of Duplicate Execution

## Context: a timeout does not tell you what the server did

RSocket request-response suits operations that send one request and receive one response, such as checking status, creating an order, confirming a payment, or updating device configuration. On real networks, connections can drop or responses can arrive late. Clients typically set a timeout and retry the request when no reply arrives in time.

The problem is that **a lost response does not mean the operation was not executed**. The server may have received the request and updated the database successfully, while the response was lost on the way back to the client. If the client sends a new request, the server may execute the same business logic a second time.

For example, a client sends a command to transfer 500,000 VND. The server debits the source account and credits the destination account successfully. Immediately after committing, the connection drops before the client receives the response. The client only sees a timeout. If the client creates a new request and the server processes it as a new transaction, the account could be charged twice.

This lesson explains how to recognize uncertain-outcome scenarios, distinguish safe retries from dangerous retries, and design idempotency so multiple deliveries of the same request produce only one business effect.

## 1. Lifecycle of a request-response when the response is lost

A request-response normally follows a simple flow:

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    participant DB as Database
    C->>S: REQUEST_RESPONSE: Transfer 500000
    S->>DB: Record transaction
    DB-->>S: Commit succeeded
    S-->>C: RESPONSE: Transfer completed
~~~

If the response is lost after the database commits, the client cannot distinguish between the server not processing the request and the server processing it but failing to deliver the result.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    participant DB as Database
    C->>S: REQUEST_RESPONSE: Transfer 500000
    S->>DB: Record transaction
    DB-->>S: Commit succeeded
    S--xC: RESPONSE lost
    Note over C: Timeout, unsure whether transaction completed
    C->>S: REQUEST_RESPONSE: Transfer 500000 (retry)
    S->>DB: Record transaction again?
    DB-->>S: May create a second transaction
    S-->>C: RESPONSE
~~~

In this situation, the client knows it has not received a response. It does not know for sure whether the server never received the request, is still processing it, already committed, or finished but lost the reply.

Observed situations can be divided into four cases:

| Actual state | What the client observes | What can a retry cause? |
|---|---|---|
| Request never reached the server | Timeout or connection error | Retrying can allow the operation to execute |
| Server received it but has not processed yet | Timeout or connection error | The retry may race with the first attempt |
| Server is currently processing | Timeout | Two executions may run concurrently |
| Server committed, response lost | Timeout | Risk of executing the side effect a second time |

The hard part is that the client usually lacks sufficient evidence to determine which row it is in. Therefore, every retry strategy for operations with side effects must account for the possibility that the prior request already ran.

## 2. Retries create new requests, not automatic recovery of old results

In RSocket, each request-response interaction is associated with a stream ID. When the client retries, it initiates a new interaction. The RSocket protocol provides transport for requests and responses; by itself, it does not know whether two requests share the same business intent.

For example, the two following requests have identical payloads:

~~~json
{
  "fromAccount": "A-100",
  "toAccount": "B-200",
  "amount": 500000
}
~~~

The server cannot conclude from the payload alone whether they are two deliveries of the same operation or two independent transfer requests. Two transactions could be valid if the user intentionally transfers the same amount twice.

The client needs to send a stable identifier for each business operation, commonly called an **idempotency key**. The server uses that key to recognize retries belonging to the same operation.

Distinguish between:

- **Stream ID:** identifies one interaction at the RSocket protocol level.
- **Request ID or trace ID:** helps trace a single send attempt or a trace across components.
- **Operation ID:** identifies a business job across its lifecycle.
- **Idempotency key:** identifies the same business intent across multiple deliveries, even when each delivery uses a different stream ID.

The stream ID may change across retries. The trace ID may also be regenerated per attempt or link attempts within the same trace. The idempotency key must stay identical across all retries of the same operation.

## 3. Distinguishing at-most-once, at-least-once, and effectively-once

Retries affect how many times an operation may be sent and executed.

| Approach | Characteristics | Risks |
|---|---|---|
| Single send from client (at-most-once attempt) | Client does not retry after the first send | Result may be unknown, or operation may not happen if request never reached server |
| Resend when needed (at-least-once attempts) | Client makes extra attempts when no response arrives | Server may receive and execute multiple times |
| Effectively-once business effect | Multiple deliveries possible, but server deduplicates by key | Requires persisting idempotency state and coordinating with transactions |

Not retrying does not guarantee an operation executes once. It only bounds how many times the client actively sends. If the connection breaks before the server receives the request, the operation may never happen.

Retrying improves resilience against transient failures, but increases the chance that a request reaches the server multiple times. This is a common property of distributed systems: resending may be necessary, yet you cannot infer that the previous attempt had no effect.

In business applications, the practical goal is usually **effectively-once**: allowing multiple deliveries of the same intent while producing only one business side effect. This is achieved through idempotency, transactions, and server-side deduplication. It does not mean the network transmits only once.

## 4. Determining which operations are safe to retry

Before adding retries, classify business operations by their effects.

### Read operations

A read-only query can usually be retried on connection errors or timeouts, provided reading creates no side effects and data changing over time is acceptable.

Examples:

- Reading device status.
- Looking up order details.
- Fetching current configuration.

The result of a retry may differ from the first attempt if data changed while waiting. If point-in-time consistent reads are required, use appropriate snapshots or data versions.

### State-setting operations

A command that sets state is often idempotent if repeating the same value creates no extra side effects.

Examples:

- Setting target temperature to 22°C.
- Setting device state to OFF.
- Updating shipping address to a specific value.

Resending a command with the same target value typically produces the same final state. However, if each update also sends a notification, charges a fee, or records a new event, those side effects can still duplicate. Evaluate the entire business flow, not just the data assignment.

### Incrementing, creating, or debiting operations

These operations are usually not idempotent without protection:

- Incrementing a balance or counter.
- Creating a new order.
- Transferring money or deducting inventory.
- Sending a one-time device activation command.
- Issuing a single-use ticket or voucher code.

If the same request is resent, each delivery can produce another outcome. These operations require an idempotency key or an equivalent business rule.

### The same request may need different handling by context

A temperature-setting command may be safely retried at the state-update layer. Yet if every received command sends a confirmation email, emails could be sent multiple times. Idempotency must be evaluated end-to-end, including databases, message brokers, external services, and notifications.

## 5. Idempotency key: identifying the same business intent

An idempotency key is an identifier generated by the client before the first send and bound to one business operation. When a timeout occurs and a retry is needed, the client resends that exact key.

Example:

~~~json
{
  "idempotencyKey": "6bce1f3e-0c73-4e6e-a420-3e6dff6a9d8a",
  "fromAccount": "A-100",
  "toAccount": "B-200",
  "amount": 500000
}
~~~

If the client resends the same operation, the payload continues using this key:

~~~json
{
  "idempotencyKey": "6bce1f3e-0c73-4e6e-a420-3e6dff6a9d8a",
  "fromAccount": "A-100",
  "toAccount": "B-200",
  "amount": 500000
}
~~~

The server can recognize this as a redelivery of the same intent and return the recorded result instead of creating a new transaction.

### Key design rules

An idempotency key should meet these requirements:

- Generated once per business operation, before the first send.
- Preserved across timeouts, reconnects, and all retries of that operation.
- Sufficiently unique within the user, tenant, or originating system scope.
- Bound to the specific operation type or route.
- Never reused for a payload with different content.
- Retained long enough to cover the retry window and potential client retries after restart.

Do not generate a new key on every retry attempt. If the client generates a UUID inside a publisher factory that re-executes on retry, each attempt will have a different key and the server cannot deduplicate.

### Idempotency key vs. trace ID

Trace IDs serve technical observability. A trace can span multiple spans and multiple calls. Idempotency keys protect business side effects. Do not use a trace ID as an idempotency key unless the system guarantees it stays unchanged across all retries of the same operation.

You should also store a request fingerprint—a hash of the normalized business content. The fingerprint lets the server detect when a client accidentally reuses a key for a different request.

For example, the same key is used first to transfer 500,000 VND and later to transfer 5,000,000 VND. The server must reject it because the key is already bound to different content, rather than returning the old result or executing a new transaction.

## 6. Storing idempotency state on the server

The server must persist operation records so different instances can still recognize retries. Storing keys only in a single process's memory is unreliable: a retry may hit another instance, or the server may restart.

An idempotency table might include:

| Column | Purpose |
|---|---|
| client_id or tenant_id | Scope of the principal owning the key |
| operation | Business operation name or route |
| idempotency_key | Key generated by the client |
| request_hash | Fingerprint of the normalized payload |
| status | IN_PROGRESS, SUCCEEDED, or terminal failure state |
| response_payload | Generated result to return on retry |
| created_at | Start timestamp |
| expires_at | Key retention expiration timestamp |

Create a unique constraint on the combination of client/tenant, operation, and idempotency key. A unique constraint is a vital safeguard when two identical requests arrive concurrently at different instances.

### Server-side processing flow

~~~mermaid
flowchart TD
    A["Receive request and authenticate caller"] --> B["Compute request fingerprint"]
    B --> C["Look up or register idempotency key"]
    C --> D{"Key already exists?"}
    D -->|No| E["Register IN_PROGRESS"]
    E --> F["Execute business logic and store result"]
    F --> G["Commit SUCCEEDED state"]
    G --> H["Return response"]
    D -->|Yes| I{"Fingerprint matches?"}
    I -->|No| J["Reject: key used for a different request"]
    I -->|Yes, succeeded| K["Return stored response"]
    I -->|Yes, in progress| L["Wait, or return in-progress status"]
    I -->|Yes, terminal error| M["Return stored error result per policy"]
~~~

A practical processing sequence should follow these steps:

1. Authenticate the caller and derive the tenant/client scope from the authenticated identity.
2. Normalize the request and compute its fingerprint.
3. Register the key with a unique constraint or appropriate transaction lock.
4. If the key is already completed and the fingerprint matches, return the stored response.
5. If the key is in progress, apply the wait policy, return an in-progress status, or let the client poll operation status.
6. If the key exists with a different fingerprint, return a conflict error.
7. If this is a new request, execute the business logic and save the response with the completed status.
8. Commit changes within an appropriate transaction boundary.

### Results must be stored atomically with side effects

For operations updating only a single database, the safe pattern is usually storing the idempotency record, the business changes, and the response in the same transaction. When the transaction commits, both the side effect and the idempotency result exist together. If the transaction rolls back, the server leaves no false success state behind.

For example, a money transfer must ensure recording the ledger entry and marking the key succeeded occur within a consistent boundary. If `SUCCEEDED` is recorded before updating the balance, the server could return success even though the side effect never happened. If the balance is updated first without saving the key, a retry could debit the money again.

### Handling concurrent requests with the same key

Two retry requests may reach two instances nearly simultaneously. If you only check the key and then insert without a unique constraint or proper locking, both instances could see the key as absent and both execute the business logic.

Unique constraints, transaction isolation, and locking ensure only one request wins the right to execute. The other request must read the created state and act according to that state.

If the state is `IN_PROGRESS`, do not automatically treat it as a terminal failure. Depending on processing time, the server can wait for the result, return a business response like `PROCESSING` with an operation ID, or ask the client to query again later. Have timeouts and recovery rules in place if the processing worker terminates midway.

### Do not leave IN_PROGRESS forever

If the system commits `IN_PROGRESS` in a separate transaction so other requests can see the operation running, a server crash could leave a stale `IN_PROGRESS` record. With a design that bundles the idempotency record, side effects, and `SUCCEEDED` state into one transaction, an uncommitted transaction normally rolls back everything and no incomplete record remains. The system must explicitly choose one approach and define recovery:

- Verify whether the transaction committed.
- Use a lease or expiration on execution ownership.
- Allow a worker to recover an abandoned operation when safely determinable.
- Never blindly re-run side effects without knowing how far the previous attempt progressed.

An `IN_PROGRESS` state needs a start time, worker or lease info, and expiration rules. Simply deleting old records by TTL without checking state can reopen the risk of duplicate execution.

Only persist a terminal error when the contract defines that error as a stable outcome, such as an invalid request. For transient failures occurring before side effects, execution ownership can be released so the same key can be retried. If it is unknown whether side effects occurred, reconcile or query dependent systems before permitting re-execution.

## 7. Coordinating idempotency with external systems

A database transaction cannot automatically span an external payment API, email provider, or IoT device. For example, the server records a transfer request in the database and then calls a payment gateway. If the payment gateway collects the money but the response is lost, rolling back the database cannot reverse the transaction in the external system.

For external side effects, combine these patterns:

- **Outbox:** write events to be sent into an outbox table within the same transaction as the business changes.
- **Idempotent consumer/inbox:** the receiver persists the message ID or idempotency key and deduplicates.
- **Downstream idempotency key:** forward the same operation key to the provider if the external API supports it.
- **Reconciliation:** reconcile status when external outcomes are uncertain.
- **Compensation:** create a compensating action if the business supports it and the side effect already occurred.

An outbox prevents losing the intent to send once the local transaction commits, though a worker may still resend the message if no acknowledgement arrives. The consumer still needs deduplication. For physical systems—for example, a device unlocks a door but the reply is lost—you need a command ID and device state to query before deciding to resend.

You cannot achieve universal exactly-once guarantees simply by adding an idempotency table to one service. Every boundary with side effects needs its own operation identification or reconciliation mechanism.

## 8. Controlled retries with Reactor and RSocketRequester

In Spring applications, `RSocketRequester` can return a `Mono` for request-response. Reactor provides `retryWhen` to resubscribe to the publisher when matching errors occur.

Example of a client sending a transfer command:

~~~java
record TransferCommand(
    String idempotencyKey,
    String fromAccount,
    String toAccount,
    BigDecimal amount
) {}

Mono<TransferResult> transfer(TransferCommand command) {
    return requester
        .route("payments.transfer")
        .data(command)
        .retrieveMono(TransferResult.class)
        .timeout(Duration.ofSeconds(2))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isTransientFailure)
        )
        .timeout(Duration.ofSeconds(8));
}
~~~

This example illustrates three layers of protection:

- A 2-second timeout bounds the wait time of each attempt.
- Retry backoff retries up to three times, increasing delay and adding jitter so multiple clients do not retry in lockstep.
- An 8-second timeout at the end of the pipeline bounds the total time the caller waits across all attempts.

The `command` object is created before calling `transfer` and keeps the same idempotency key across all retries. The server must deduplicate by this key. If a new key were generated on each subscription, the protection mechanism would fail.

In a real application, add the necessary imports, `RSocketRequester` configuration, DTOs, and error-classification logic. Exact exception class names depend on the Spring/RSocket version and how the application maps protocol errors to domain errors.

### Retry only likely transient errors

The `isTransientFailure` function must be built around the actual error types emitted by the system. Consider retrying for:

- Timeouts or temporary connection losses.
- Transport errors recoverable after reconnect.
- Server overload conditions if the server explicitly marks them as transient.
- Certain dependent-service errors that are safe to retry.

Do not automatically retry for:

- Invalid request data.
- Authentication or authorization errors.
- Resource not found in business semantics.
- Conflicts caused by an idempotency key reused with a different payload.
- Deserialization errors or incompatible MIME types.
- Business errors that cannot be resolved by resending the same request.

Do not treat every RSocket error as transient. Retrying validation or authorization errors only creates extra load and delays surfacing the real error.

### Backoff, jitter, and retry limits

If many clients time out together due to a server outage, all of them could retry immediately. This causes a retry storm: load spikes right when the system is weakest.

Exponential backoff increases the delay after each failure. Jitter adds randomness so clients do not synchronize retry timing. Bounding retry attempts and setting an overall deadline keep requests from holding resources indefinitely.

In addition, the system should have:

- A retry budget per client or service.
- A circuit breaker to temporarily halt calls to a persistently failing dependency.
- Concurrency limits and rate limits.
- Metrics for attempt counts, errors, timeouts, and retry exhaustion.
- Rules against retrying at multiple layers simultaneously when total attempts could multiply unexpectedly.

If the client retries three times, the gateway retries three times, and a dependent service retries three times, one operation can generate far more requests than each team thinks it allows. Define clearly which layer owns the retry policy or establish a shared budget.

## 9. Handling timeout, CANCEL, and uncertain outcomes

When the client sets a timeout on a `Mono`, Reactor can cancel the upstream subscription. For an active RSocket interaction, the runtime can propagate a cancellation signal to the peer. However, a cancellation signal is not a rollback.

The server may have already committed the business logic before receiving `CANCEL`, or server-side work may not stop immediately if upstream sources do not support cancellation. Therefore:

- Timeout only states that the client did not receive a result within the allotted time.
- Cancellation requests stopping the interaction and any stoppable work.
- Neither signal automatically undoes committed side effects.
- The client needs an idempotency key or operation-status query to determine the outcome.

For high-value or long-running operations, a request-response reply can return an operation ID once the server accepts the work. The client uses the operation ID to poll status via another request-response or subscribe to an update stream. This decouples accepting work from business completion time.

Example accepted response:

~~~json
{
  "operationId": "op-2026-000184",
  "status": "ACCEPTED"
}
~~~

The client can call the `payments.operation-status` route with `operationId`. If the response is lost on the first try, the client can still query using the idempotency key or known operation ID instead of creating a new operation.

## 10. Example of handling idempotency in Spring RSocket

A controller can delegate the request to a service responsible for enforcing idempotency:

~~~java
@Controller
class PaymentController {

    private final IdempotentPaymentService paymentService;

    PaymentController(IdempotentPaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @MessageMapping("payments.transfer")
    Mono<TransferResult> transfer(TransferCommand command) {
        return paymentService.execute(
            authenticatedClientId(),
            "payments.transfer",
            command.idempotencyKey(),
            fingerprint(command),
            () -> performTransfer(command)
        );
    }
}
~~~

This is an architectural sketch. `IdempotentPaymentService` must handle key registration, fingerprint checking, concurrent request handling, and saving the response within an appropriate transaction boundary. `authenticatedClientId` must come from the connection's authenticated identity or security context—never trust a `clientId` self-declared by the client in the payload.

An API service can apply these rules:

| Key status | Fingerprint | Server behavior |
|---|---|---|
| Does not exist | Any | Register and execute business logic |
| SUCCEEDED | Matches | Return stored response |
| IN_PROGRESS | Matches | Wait or return operation in progress |
| FAILED_FINAL | Matches | Return stored terminal error result per contract |
| Exists | Mismatch | Reject with conflict error |

When the server stores the completed response, a retry can receive the exact same business result even if current system data has since changed. This helps the client learn the outcome of the original operation rather than accidentally receiving the result of a new action.

## 11. Key retention duration and data protection

Idempotency keys must be stored longer than the window in which clients or intermediaries might retry. If a key is purged too early, an old request resent later could be treated as a brand-new operation.

When choosing a TTL, consider:

- Client timeouts and retry counts.
- How long a client might stay offline before resending.
- Reconnect durations or retry queues at gateways.
- Processing and reconciliation times with external systems.
- Business audit trails and data retention regulations.

Keys should be scoped by authenticated caller and operation. Do not allow one tenant to use another tenant's key to read back a stored response. If the response contains sensitive data, enforce the same authorization policies when returning the stored response.

Do not write full sensitive payloads to logs solely for deduplication. Store the normalized fingerprint, status, operation ID, and required response per data-protection policies. Consider encryption, access control, and retention periods.

## 12. Testing retries and duplicate execution

Unit tests for a retry function only verify that the publisher is resubscribed. They do not prove the server deduplicates properly when a response is lost after commit. You need to test the client, server, and idempotency store together.

Important scenarios:

| Scenario | Expected outcome |
|---|---|
| Request never reached server, then client retries | Operation executes once |
| Server commits, but response is dropped | Retry returns the old result without creating a second side effect |
| Two requests with the same key arrive concurrently | Only one request executes the business logic |
| Same key with different payload | Server returns conflict |
| Server restarts after commit | Retry still finds the stored result |
| Key is IN_PROGRESS | Client receives in-progress status or waits per policy |
| Validation error | No automatic retry |
| Overall timeout expires | Caller receives timeout error; operation may still need a status query |
| Key TTL expires, then old request is resent | Behavior follows the published expiration policy |

### Testing retries with StepVerifier

Example of a publisher failing twice with transient errors before succeeding:

~~~java
@Test
void retriesTransientFailure() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        int current = attempts.incrementAndGet();

        if (current < 3) {
            return Mono.error(new TemporaryServiceException());
        }

        return Mono.just("completed");
    });

    StepVerifier.withVirtualTime(() ->
        source.retryWhen(
            Retry.backoff(2, Duration.ofSeconds(1))
                .jitter(0)
        )
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext("completed")
    .verifyComplete();

    assertEquals(3, attempts.get());
}
~~~

This test verifies that the publisher is retried according to policy. For idempotency, you need integration tests using a real database or test container, sending the same key multiple times and verifying only one business record is created.

### Testing response loss after commit

A crucial test should simulate:

1. The server receives the request and runs the transaction.
2. The database commits successfully.
3. The test drops the response before the client receives it.
4. The client resends with the same idempotency key.
5. The server returns the stored response.
6. The database contains only one business side effect.

This scenario proves that the idempotency mechanism works at the exact boundary that needs protection.

## 13. Common mistakes when implementing retries

| Practice | Risk | Fix |
|---|---|---|
| Retrying all errors | Increases load and repeats unrecoverable failures | Classify errors before retrying |
| Generating a new idempotency key per attempt | Server treats retries as new operations | Generate the key once and preserve it |
| Using stream ID as idempotency key | Every retry gets a new stream ID | Use a stable business key |
| Storing keys only in memory | Deduplication breaks on restart or instance switch | Persist shared, durable state |
| Checking key then inserting without locking | Two concurrent requests both execute | Use unique constraints and transactions |
| Storing key without fingerprint | Same key with different payload may be accepted | Compare request fingerprints |
| Saving SUCCEEDED outside the business transaction | Key state and side effect become inconsistent | Bind them to the same commit boundary |
| Treating timeout as business failure | Client creates a new operation while the old one finished | Query status or retry with the same key |
| Treating CANCEL as rollback | Committed side effects are not undone | Use idempotency and compensation if needed |
| Infinite retries | Holds resources and causes retry storms | Use backoff, jitter, retry budgets, and deadlines |
| Purging keys too early | Old requests may execute again | Base TTL on retry and reconciliation windows |
| Ignoring external side effects | Database deduplicates, but emails/payments still duplicate | Use outbox, inbox, and downstream idempotency |

## Conclusion

When an RSocket client times out, the only certainty is that it did not receive a response in time. The server may never have received the request, may still be processing it, or may have committed the business logic and lost the reply. Therefore, retrying a request with side effects always requires evaluating the risk of duplicate execution.

Classify errors, set sensible timeouts and retry budgets, use backoff with jitter, and keep one stable idempotency key per business intent. The server should durably store the key, fingerprint, status, and response; use transactions and unique constraints to handle concurrent retries too. For external side effects, add outbox, inbox, downstream idempotency, and reconciliation.

RSocket provides request-response and data transport. Guaranteeing that a business side effect happens only once must be designed at the application layer and across dependent systems.
