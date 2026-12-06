# Designing Idempotency Keys for Commands with Side Effects

In an RSocket system, a client may send commands to create an order, debit funds, make a reservation, or control a device. The connection can drop after the server has received the command but before the client receives the result. On retry, the client is unsure whether the initial send was processed. If the server executes the side effect again, a business operation can occur twice.

An **idempotency key** is a stable identifier for a single logical business execution. The client generates the key once and sends that same key on every retry. The server persists the key alongside its processing status and result so it can recognize duplicate requests, prevent executing the side effect again, and return the stored result when appropriate.

Idempotency does not make the network exactly-once. It produces safe duplicate-handling behavior within a clearly designed scope, storage layer, and retention window. Reliability comes from combining a stable key, atomic recording, request content verification, result persistence, and retry rules.

## 1. Why Do RSocket Commands Need an Idempotency Key?

RSocket provides bidirectional communication and interaction models such as request-response, fire-and-forget, request-stream, and request-channel. These mechanisms do not automatically guarantee that a business command executes only once.

Consider a scenario where a client requests payment capture:

```text
Client                                      Server
  |                                           |
  | REQUEST_RESPONSE: capture payment        |
  |------------------------------------------>|
  |                                           | charge succeeded
  |                                           |
  X connection dropped before response        |
  |                                           |
  | unsure whether server processed it        |
  |                                           |
  | retry request                             |
  |------------------------------------------>|
  |                                           | may charge a second time
```

A timeout on the client only means the client did not receive a result within the deadline. It does not prove the server never received or finished the command. Connection resumption can restore an RSocket session that still holds sufficient state, but if the client opens a new request or establishes a new connection, the server still needs to recognize the previously sent business command.

An idempotency key solves this by binding every resend to the same identifier:

```text
Logical command: capture payment #P-42
Idempotency-Key: 7b7f...a91c

Attempt 1  ---- key=7b7f...a91c ----> server processes
Attempt 2  ---- key=7b7f...a91c ----> server returns stored result
Attempt 3  ---- key=7b7f...a91c ----> server returns stored result
```

The server only executes the side effect for the first claim of the key. Subsequent attempts are handled according to the persisted state.

## 2. An Idempotency Key Represents One Logical Command

The key must be generated for **one business intent**, not per network send attempt.

For example, a client wants to create a transfer command:

```java
UUID key = UUID.randomUUID();

TransferCommand command = new TransferCommand(
    key,
    sourceAccountId,
    destinationAccountId,
    new BigDecimal("125.00"),
    "USD");
```

If the request times out and needs a retry, the client resends the same `TransferCommand` with the same key. Do not generate a new UUID on each retry:

```java
Mono<TransferReceipt> sendTransfer(TransferCommand command) {
    return requester
        .route("accounts.transfer")
        .data(command)
        .retrieveMono(TransferReceipt.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200)));
}
```

In this example, `command.idempotencyKey()` stays unchanged across subscribe/retry attempts. If the client generates the key inside `defer` or a retry mapper, each attempt could get a new key and the server will treat them as distinct commands.

If retries can happen after the client application restarts, the client should persist the key and command in an outbox or local durable store before the first send. Keeping the key only in an in-RAM variable is not enough for safe retries across a process restart.

## 3. Key Uniqueness Scope

A key needs a clear uniqueness scope. Never assume a UUID alone solves all scoping, tenant, or operation-type concerns.

A storage key is typically identified by the combination:

```text
scope = tenant + authenticated actor (if needed) + operation + idempotency key
```

For example:

| Component | Example value | Purpose |
|---|---|---|
| Tenant | `tenant-17` | Isolate data across customers. |
| Actor | `user-42` or service identity | Distinguish the creating user/application if required by business logic. |
| Operation | `accounts.transfer:v1` | Avoid sharing keys across different command types. |
| Key | `7b7f...a91c` | Identify the logical execution. |

The exact scope depends on the API contract. If the key only needs to be unique within a tenant and operation, actor is unnecessary. If a tenant has multiple users who each have independent command creation rights, adding actor may be necessary. Whichever scope is chosen, every node handling that business flow must compute the scope using the exact same rules.

Do not trust a `tenantId` or `actorId` self-reported by the client in the payload to determine scope. Tenant and identity should come from the authenticated principal/security context; the server combines that information with operation and key to form the storage key.

## 4. Separate the Idempotency Key from the Request Fingerprint

The key answers: "Is this the same logical command?" The request fingerprint answers: "Is the content of the command identical to the first attempt?" Both must be checked together.

The server computes the fingerprint from a canonicalized representation of the business-meaningful fields, for example:

```text
fingerprint = SHA-256(
    canonical(operation, sourceAccount, destinationAccount, amount, currency)
)
```

Do not include fields that vary per send without altering command semantics, such as trace IDs, resend timestamps, transport metadata, or access tokens. Conversely, do not omit any business field that could alter the side effect.

When the server receives an already-existing key:

| Key | Fingerprint | Behavior |
|---|---|---|
| Does not exist yet | Any valid fingerprint | Claim key and begin processing. |
| Already exists | Matches previous fingerprint | Do not re-run side effect; return or report the status of the prior execution. |
| Already exists | Differs from previous fingerprint | Reject because the same key is being reused for two different commands. |

Never silently return an old result for a request with a different payload. For instance, if a client sends key `K1` to transfer 100 USD and later reuses `K1` to transfer 900 USD, the server must report a key/payload conflict instead of returning the 100 USD receipt and misleading the caller into thinking the 900 USD command succeeded.

## 5. Client-Side Key Generation

Keys should have low collision risk, not be easily guessable, and retain a stable format across transmissions. Random UUIDs are a common choice; ULIDs or server-issued IDs can also work if uniqueness is guaranteed within the chosen scope.

Principles:

1. Generate the key when the user or system initiates a new business intent.
2. Persist the key alongside the command before sending if recovery across restarts is needed.
3. Preserve the same key across retries, reconnects, or resends after timeouts.
4. Create a new key when the user genuinely creates a new business command, even if the payload is identical to an earlier one.
5. Do not use bare timestamps, collision-prone local sequence counters, or payload hashes as the default key.
6. Do not treat an idempotency key as a credential or proof of authentication.

Two identical transfers can be two valid, separate intents. If you used the payload hash as the key, the server could mistake the second transfer for a retry of the first and skip a legitimate transaction. Therefore, key and fingerprint must remain independent.

## 6. Passing the Key Over RSocket

There are two common places to pass the key:

- **Data payload:** the key is a field in the command DTO. This is explicit, easy to version, and requires no custom metadata extractor.
- **Custom metadata:** the key is cross-cutting metadata with its own MIME type, extracted into a header on the server.

For commands with side effects, placing the key in the command DTO often makes the contract easier to inspect:

```java
public record CapturePaymentCommand(
    UUID idempotencyKey,
    UUID orderId,
    BigDecimal amount,
    String currency
) {}
```

Client sends request-response:

```java
Mono<PaymentReceipt> capture(CapturePaymentCommand command) {
    return requester
        .route("payments.capture")
        .data(command)
        .retrieveMono(PaymentReceipt.class);
}
```

If using metadata, the client can attach the key as custom metadata:

```java
Mono<PaymentReceipt> capture(
        CapturePaymentCommand command, UUID key) {
    return requester
        .route("payments.capture")
        .metadata(key.toString(), IDEMPOTENCY_KEY_MIME_TYPE)
        .data(command)
        .retrieveMono(PaymentReceipt.class);
}
```

In that case, the server must configure `MetadataExtractor`/`metadataToExtract(...)` to place the key into message headers. Specify clearly whether the key lives in the payload or metadata; avoid allowing two different values to appear simultaneously without a precedence rule.

Routing metadata is only for selecting the handler. Do not confuse a route or stream ID with an idempotency key. Stream IDs change per interaction on a connection, whereas an idempotency key must stay stable across resends of the same business command.

## 7. Persisting Keys with a Unique Constraint

To prevent two concurrent requests from claiming the same key, the server needs an atomic mechanism in shared storage. An idempotency table can be structured as:

```sql
CREATE TABLE idempotency_record (
    tenant_id       UUID         NOT NULL,
    operation       VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash    CHAR(64)     NOT NULL,
    state           VARCHAR(20)  NOT NULL,
    response_json   JSONB,
    created_at      TIMESTAMPTZ  NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL,
    expires_at      TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
```

This is a PostgreSQL schema example; JSON, UUID, and timestamp syntax may vary by database. If the scope requires actor, add actor to the unique key. The `PRIMARY KEY` or `UNIQUE` constraint is essential: two nodes receiving the same key concurrently cannot both create a successful claim record.

Do not use an in-memory `Map` on a single instance as the primary idempotency store in a multi-node system. Two instances could both receive requests and each see the key as absent. On restart, in-RAM data is also lost. Use a database or distributed store with atomic conditional writes and appropriate retention.

## 8. Claiming Keys Atomically

The processing flow must have a single claim step. The idea is to attempt inserting the record by unique key; only the request whose insert succeeds gains the right to execute the side effect.

```text
Request A, key=K ----\
                      +--> atomic INSERT/claim(K)
Request B, key=K ----/             |
                                   +--> A wins: allowed to process
                                   +--> B loses: reads A's state
```

Repository-layer pseudocode:

```java
Mono<Boolean> tryClaim(IdempotencyScope scope,
                       String key,
                       String requestHash);
```

The repository must execute an insert-if-absent operation backed by the datastore's unique constraint or conditional write. Do not implement it as two non-atomic steps like "SELECT to check if present, then INSERT if missing"; two requests can both execute the SELECT before either executes the INSERT.

A `true` result means this request created the claim successfully. `false` means the key already exists, and the caller must read the existing record to decide whether to replay, wait, or report conflict. Database errors must not be interpreted as "new key"; if the claim cannot be verified, halt processing to avoid executing an unprotected side effect.

## 9. Processing States of an Idempotency Record

A simple state model:

```text
                  claim succeeded
        NEW ----------------------------> IN_PROGRESS
                                            |
                    processing succeeded    |     terminal failure
                          +-----------------+---------------+
                          v                                 v
                     COMPLETED                           FAILED
```

| State | Meaning | What should a duplicate request do? |
|---|---|---|
| `IN_PROGRESS` | One request claimed the key and is executing. | Wait within bounds for the result, return an in-progress status, or ask the caller to query later. Do not run the side effect again. |
| `COMPLETED` | Side effect finished and result was stored. | Return the stored result if the fingerprint matches. |
| `FAILED_FINAL` | Command failed with a recorded terminal outcome. | Return the stored error/final result per contract. |
| `RETRYABLE` | Prior attempt failed in a retryable manner. | Re-claim under controlled lease/owner/version rules. |

Not every system needs all states. What matters is distinguishing "currently processing", "final result available", and "retryable". Avoid deleting the record immediately when a request fails, because a later retry might re-execute the side effect while the true state remains uncertain.

## 10. Handling New Requests, Duplicates, and Key Conflicts

A service can follow these rules:

```java
Mono<PaymentReceipt> handle(
        IdempotencyScope scope,
        CapturePaymentCommand command) {

    String hash = fingerprint(command);

    return repository.tryClaim(scope, command.idempotencyKey(), hash)
        .flatMap(claimed -> {
            if (claimed) {
                return executeAndStore(scope, command, hash);
            }
            return repository.find(scope, command.idempotencyKey())
                .flatMap(record -> replayOrReject(record, hash));
        });
}
```

The `replayOrReject(...)` function must check both fingerprint and state:

```java
Mono<PaymentReceipt> replayOrReject(
        IdempotencyRecord record, String incomingHash) {

    if (!record.requestHash().equals(incomingHash)) {
        return Mono.error(new IdempotencyKeyConflictException());
    }

    return switch (record.state()) {
        case COMPLETED -> Mono.just(record.receipt());
        case IN_PROGRESS -> Mono.error(new CommandInProgressException());
        case FAILED_FINAL -> Mono.error(record.failure());
        case RETRYABLE -> retryClaimAccordingToPolicy(record);
    };
}
```

This is an illustrative skeleton; the return type for `FAILED_FINAL` and how `IN_PROGRESS` waits are handled must be designed to match the specific API. Some systems return a status DTO instead of emitting a protocol error so callers can distinguish `COMPLETED`, `IN_PROGRESS`, and `CONFLICT`.

Never let a duplicate `IN_PROGRESS` request run the same service method again automatically. If waiting is desired, use notifications, backed-off polling, or a future/result store keyed to the idempotency key.

## 11. Recording Claim, Side Effect, and Result in the Same Transaction

If the side effect resides in the same database, the strongest approach is usually performing the claim, updating the business data, and storing the idempotency result within a single transaction.

```text
BEGIN
  INSERT idempotency_record (scope, key, hash, state=IN_PROGRESS)
  -- insert succeeds only if key does not exist yet

  UPDATE account / INSERT payment / ...

  UPDATE idempotency_record
     SET state=COMPLETED, response_json=<receipt>
COMMIT
```

If the transaction commits, both the side effect and the idempotency result coexist. If the transaction rolls back, both the claim and business changes roll back; a retry can claim again. The unique constraint still protects against two concurrent transactions.

Service-layer example using `TransactionalOperator`:

```java
Mono<PaymentReceipt> capture(CapturePaymentCommand command,
                             IdempotencyScope scope) {
    String hash = fingerprint(command);

    Mono<PaymentReceipt> work = repository.tryInsert(scope, command, hash)
        .flatMap(inserted -> {
            if (!inserted) {
                return repository.find(scope, command.idempotencyKey())
                    .flatMap(record -> replayOrReject(record, hash));
            }

            return paymentRepository.capture(command)
                .flatMap(receipt -> repository.markCompleted(
                    scope, command.idempotencyKey(), receipt)
                    .thenReturn(receipt));
        });

    return transactionalOperator.transactional(work);
}
```

This code assumes `tryInsert`, the payment operation, and `markCompleted` share the same transaction manager and database. `tryInsert` should use an atomic insert-if-absent rather than SELECT then INSERT. If the database marks a transaction rollback-only on a unique violation, use a conflict-safe statement such as `INSERT ... ON CONFLICT DO NOTHING` to handle duplicates without continuing inside a broken transaction.

Do not hold a database transaction open for a long time to call external services or wait for a device to respond. For side effects in external systems, a separate processing model is needed.

## 12. External Side Effects: Use Outbox and Downstream Idempotency

A local transaction cannot by itself atomically commit a database and an external payment API without an appropriate distributed transaction. The dangerous scenario:

1. Server records `IN_PROGRESS`.
2. Server calls the payment gateway; the gateway charges the card.
3. Connection or process fails before the server saves `COMPLETED`.
4. A retry arrives and the server does not know whether the gateway executed the charge.

To handle this, you can use a transactional outbox:

```text
Database transaction:
  - claim idempotency key
  - write business command / pending payment
  - write outbox event with stable eventId
  - commit

Outbox publisher:
  - send event to downstream with the same idempotency key
  - retry while outcome is uncertain

Downstream:
  - deduplicate by key
  - return stored result when receiving the same key again

Consumer:
  - store result and update state to COMPLETED
```

If downstream supports an idempotency key, propagate the same key across service boundaries. If downstream does not support deduplication and the side effect cannot be reconciled, a local table alone cannot guarantee no duplicate processing; you need reconciliation, status queries, or a compensation workflow.

For event consumers, the inbox pattern is also helpful: store the processed event ID together with the business change in one transaction so redelivery of the same event does not apply the side effect a second time.

## 13. Fire-and-Forget and Acknowledgement Limits

`RSocketRequester.send()` performs fire-and-forget and returns `Mono<Void>`. When the publisher completes, that signals completion of the client-side send operation per the runtime, not confirmation that the server processed the command.

If using FNF for commands with side effects:

- Send the idempotency key with the command so the server can deduplicate.
- Have the server persist the command durably before considering it accepted.
- Do not infer business state from `send()` completing.
- If you need to know the outcome, use request-response or a dedicated route/status stream to look it up by key.

Example API separating command submission and status lookup:

```java
Mono<Void> submit(CapturePaymentCommand command) {
    return requester.route("payments.submit")
        .data(command)
        .send();
}

Mono<PaymentStatus> status(UUID idempotencyKey) {
    return requester.route("payments.status")
        .data(new PaymentStatusQuery(idempotencyKey))
        .retrieveMono(PaymentStatus.class);
}
```

The client can send the command and then query status by the same key. The server must check access permissions before returning status; an idempotency key is not a secret or authorization token.

## 14. Request-Response Timeouts and Retrying with the Same Key

With request-response, the client usually receives a response or an error. But if a timeout occurs after the server committed the side effect and the response was lost, the client still does not know the outcome. The safe way to retry is keeping the same key:

```java
Mono<PaymentReceipt> captureWithRetry(CapturePaymentCommand command) {
    return requester
        .route("payments.capture")
        .data(command) // command keeps the same idempotencyKey
        .retrieveMono(PaymentReceipt.class)
        .timeout(Duration.ofSeconds(2))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(300)));
}
```

Do not create a new command/key inside the retry function. If the retry creates a new key, the server treats each attempt as a distinct command and could charge multiple times.

The retry policy needs bounded attempts, backoff, and jitter. Do not retry validation or authorization errors as if they were network errors. If the returned error is `IN_PROGRESS`, the client can wait and query status using the same key instead of sending a new command.

## 15. Idempotency in Request-Stream and Request-Channel

If a stream or channel carries multiple commands with side effects, each logical command needs its own key. The stream ID only identifies the interaction; it does not replace keys for individual business items.

Example channel sending multiple commands:

```java
Flux<CommandResult> results = requester
    .route("devices.{deviceId}.control", deviceId)
    .data(commands.map(command -> new DeviceCommand(
        command.idempotencyKey(),
        command.action(),
        command.parameters())))
    .retrieveFlux(CommandResult.class);
```

Each `DeviceCommand` has a stable key. If the channel reconnects or the caller resends part of the commands, the server can deduplicate each command independently.

For command streams that must preserve ordering, `concatMap` can be used on the processing side to serialize inner publishers. Idempotency handles duplicate sends; `concatMap` handles processing order within the pipeline. Both mechanisms complement each other and do not replace one another.

## 16. Handling Duplicate Requests While `IN_PROGRESS`

Two requests with the same key can arrive nearly simultaneously. The request that wins the claim starts processing; the other sees an `IN_PROGRESS` record. Several policies exist:

| Policy | When suitable | Trade-off |
|---|---|---|
| Wait for first result | Short tasks where the server has a result notification mechanism. | Duplicate request holds resources longer. |
| Return `IN_PROGRESS` status | Callers can poll or subscribe to status. | Caller needs an extra query step. |
| Return retryable error | Client can retry after `Retry-After` or backoff. | Must distinguish transient errors from terminal errors. |
| Reject with conflict | API disallows two concurrent requests with the same key. | Caller must understand the error semantics. |

Do not return a speculative success receipt while the record is still `IN_PROGRESS`. Nor should you delete the record simply because the second request does not want to wait; the first request may still be executing the side effect.

If using a lease/lock for worker processing, include an owner token or fencing/version so an old worker cannot overwrite a new worker's result after a lease expires. Lease expiration does not prove the old worker stopped executing.

## 17. Error Handling and Deciding Whether to Allow Retry

Not all errors share the same semantics:

- **Validation failure:** invalid request; may store a terminal failure result for the key or reject prior to claim, depending on contract.
- **Authorization failure:** not permitted to execute; do not allow retrying with the same credentials as if it were a transient error.
- **Business rejection:** e.g., insufficient account balance; decide whether to store a terminal failure result or allow retrying after state changes.
- **Transient infrastructure failure:** database timeout or downstream unavailable; determine whether the side effect occurred before marking retryable.
- **Unknown outcome:** timeout after calling an external provider; do not simply delete the key and re-run from scratch. Reconcile with the provider or retry with the same key at the provider.

Whether failures are stored is part of the API contract. If a key receives a terminal result `INSUFFICIENT_FUNDS`, resending the same key after adding funds may still return the stored failure. If the user wants to create a new payment intent after a business state change, a new key is required.

## 18. Key Retention Window

Idempotency records do not necessarily need to be kept forever, but they must not be deleted before all valid possible retries have ended.

Retention should be greater than or equal to:

- The duration over which the client can automatically retry.
- The duration a client may stay offline and then resend commands from a durable outbox.
- The replay/redelivery window of any related broker or event system.
- The operational window allowing manual user retries.

For example, if clients can retry for 24 hours and offline queues hold commands up to 7 days, server retention must cover at least the 7-day window plus an appropriate buffer. Exact numbers depend on the system's SLA and data policy.

If records are purged too early, a late retry will be treated as a new command and side effects can repeat. For financial transactions or irreversible actions, consider retaining a tombstone/key hash longer than the full response to prevent old keys from being reused.

Cleanup must be safe when requests are actively processing. Do not purge `IN_PROGRESS` records based on age alone without leases, owner/fencing, and a recovery workflow.

## 19. Multiple Instances and Consistency

In production, the same key can arrive at different instances due to load balancers, reconnects, or retries. Deduplication must therefore rely on shared storage and atomic uniqueness:

```text
RSocket connection A -> Instance 1 --\
                                      +--> shared idempotency store
RSocket connection B -> Instance 2 --/       unique(scope, operation, key)
```

Do not use a local cache as the sole source of truth. A cache may assist fast reads, but claim decisions must be protected by a database or coordination store with atomic writes.

If using Redis, pick appropriate atomic primitives, set TTL deliberately, and understand failover/persistence. If using a relational database, unique constraints combined with transactions usually provide an easily testable foundation. Regardless of technology, all instances must agree on the canonical scope and fingerprint algorithm.

## 20. Security and Privacy

An idempotency key is an identifier, not a credential. Knowing a key must not automatically grant permission to view receipts or query command status.

Principles:

1. Authenticate callers independently of the idempotency key.
2. Verify the caller has permissions on the record's tenant/resource before replaying a response.
3. Scope keys by tenant and operation to limit cross-domain collisions.
4. Do not put personal data or secrets into the key; use opaque values.
5. Avoid storing full requests/responses if they contain sensitive data; consider storing minimal responses or references to results.
6. Protect the idempotency store with appropriate access controls, encryption, and retention policies.
7. Log keys in masked or hashed form if needed for correlation; avoid logging payment payloads/secrets.

## 21. Observability and Operations

Useful metrics:

| Metric | Meaning |
|---|---|
| `idempotency.claim.created` | Number of new keys claimed successfully. |
| `idempotency.replay.hit` | Number of duplicate requests served stored results. |
| `idempotency.in_progress` | Number of duplicate requests hitting an in-progress command. |
| `idempotency.payload_conflict` | Number of times the same key arrived with a different fingerprint. |
| `idempotency.processing.failure` | Number of commands ending in error. |
| `idempotency.record.expired` | Number of records/tombstones past retention. |

Also monitor processing latency, records stuck in `IN_PROGRESS` too long, oldest record age, retry rates, and downstream errors. If conflicts spike, clients may be generating keys incorrectly or accidentally reusing keys across commands.

Logs should include operation, loggable scope, correlation ID, and processing state. Never log raw authentication metadata, payment details, or full requests just to investigate retries.

## 22. Testing Idempotency and Race Conditions

A good test must verify both the returned result and how many times the side effect actually executed.

Key scenarios:

1. Send a command with a new key; verify the side effect executes once and the record transitions to `COMPLETED`.
2. Resend the same key and payload; verify the same receipt is returned and the side effect does not re-run.
3. Send the same key with a different payload; verify conflict is returned and no second side effect happens.
4. Send two concurrent requests with the same key over two connections; verify only one request wins the claim.
5. Send a duplicate request while `IN_PROGRESS`; verify the configured wait/status/retry policy.
6. Simulate a timeout after server commit but before client receives response; retry with same key and verify the stored receipt is returned.
7. Simulate process crashes before/after commit to verify transactions and recovery.
8. Test retention: retries within the protected window succeed, expired keys follow published policy.
9. Run multiple instances to verify the shared store and unique constraint coordinate properly.
10. Verify a caller from a different tenant or without permissions cannot use a key to read someone else's result.

Service-layer test example:

```java
StepVerifier.create(paymentService.capture(scope, command))
    .expectNextMatches(receipt -> receipt.paymentId() != null)
    .verifyComplete();

StepVerifier.create(paymentService.capture(scope, command))
    .expectNextMatches(receipt -> receipt.paymentId() != null)
    .verifyComplete();

verify(paymentGateway, times(1)).capture(any());
```

The test invokes the service twice with the same scope, key, and fingerprint; the gateway is called only once. Add parallel tests using `Mono.when(...)` or multiple client connections to test race conditions at the repository/database layer, rather than mocking the repository alone.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Generating a new key on each retry | Server treats retries as new commands and repeats side effects. | Create the key once per logical command and keep it unchanged. |
| Using stream ID as idempotency key | Stream ID only has meaning within one connection and interaction. | Use an independent business key stable across connections. |
| Using payload hash as key | Two legitimate intents with identical payloads get merged. | Separate client-generated key from request fingerprint. |
| Doing SELECT then INSERT | Two concurrent requests can both see the key as missing. | Use a unique constraint / atomic insert-if-absent. |
| Storing keys only in single-node RAM | Requests hitting other nodes or surviving restarts are not deduplicated. | Use a shared durable store. |
| Returning stored result despite different fingerprint | Caller may mistakenly think the new command succeeded. | Reject with key conflict. |
| Deleting record right after processing | Late retries can repeat side effects. | Size retention to cover retry/replay windows. |
| Marking COMPLETED before side effect commits | Client receives success while side effect is not durable. | Persist result and side effect in one transaction or use workflow/outbox. |
| Keeping IN_PROGRESS indefinitely | Duplicate requests cannot make progress after a crash. | Define explicit lease, timeout, owner/fencing, and recovery. |
| Assuming FNF `send()` complete means server processed | No business acknowledgement in fire-and-forget. | Use request-response or a dedicated status query/event. |
| Treating keys as access tokens | Anyone knowing the key may gain unintended access. | Enforce independent authorization before replaying or returning status. |
| Calling external side effect without reconciling on timeout | Uncertain whether the provider executed it. | Pass key to provider, query status, or reconcile. |

## 24. Process for Designing Idempotency for a Command

Before implementation, clearly define:

1. Which commands have side effects and require idempotency?
2. Who generates the key, when, and is it durably persisted on the client?
3. Which tenant, actor, and operation comprise the uniqueness scope?
4. Which fields participate in the request fingerprint?
5. Which datastore performs atomic claims and stores results?
6. Is the side effect in the same transaction? If not, how do downstream/outbox/inbox handle deduplication?
7. What behavior do duplicate `IN_PROGRESS`, `COMPLETED`, `FAILED`, and payload conflict requests receive?
8. How long must retention cover retries, offline queues, and replay windows?
9. Does the client receive a receipt via request-response or query status after fire-and-forget?
10. Have concurrent duplicates, timeout-after-commit, and multi-instance cases been tested?

## Conclusion

Idempotency keys allow commands with side effects to be recognized across resends. The client generates the key once per logical command and preserves it on retry; the server uses scope, unique constraints, and request fingerprints to claim atomically, detect payload conflicts, and return stored results. For side effects in the same database, the claim, business update, and receipt should share one transaction. For external systems, outbox/inbox, downstream idempotency, or reconciliation are needed. In RSocket, timeouts, reconnects, and fire-and-forget can all produce uncertain states; stable keys combined with durable state make retries safe within the defined retention window.
