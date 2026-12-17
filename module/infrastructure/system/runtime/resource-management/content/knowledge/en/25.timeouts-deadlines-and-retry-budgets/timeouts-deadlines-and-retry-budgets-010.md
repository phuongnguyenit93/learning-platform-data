# Idempotency and Safe Conditions for Retrying

## 1. Why can retries cause duplicate side effects?

In distributed systems, a caller may send a request and never receive a response. The connection may drop after the server committed; the response may be lost; the client may time out while the server continues processing; a broker may redeliver a message after a worker created a side effect before acknowledging.

The caller sees a timeout error, without knowing whether the operation failed or succeeded with a lost response. Resending as a brand-new request can execute the exact same intent twice.

Examples:
- A payment charge deducted funds, then the response was lost; the client retried and charged twice.
- A worker sent an email, then crashed before acknowledging; the broker redelivered the message and the email was sent again.
- An order-creation API committed, then the gateway timed out; the client resent and created a duplicate order.
- A VM provisioning job finished, yet the scheduler failed to record completion; retrying provisioned another VM.

Idempotency is the mechanism ensuring that sending the same intent multiple times produces only a single business effect under a defined contract. It is especially critical when combined with timeouts, deadlines, retry budgets, queues, executors, and finite resources.

Within the `RUNTIME_RESOURCE_MANAGEMENT` module, safe retries also prevent holding threads, connections, buffers, and request contexts across unnecessary attempts. This lesson covers operation identity, idempotency keys, request fingerprints, atomic deduplication, unknown outcomes, external side effects, retry eligibility, and essential tests.

## 2. What does idempotency mean?

An operation is considered idempotent when repeating the same intent causes no additional business effect beyond the first execution. The system may receive multiple requests, yet the final state and protected side effects occur only once per contract.

Examples:
- Setting a device's state to `OFF` can be idempotent: calling once or ten times leaves it `OFF`.
- Setting a shipping address to a specific value can be idempotent if tied to the same command/version.
- Creating a new payment charge is generally not inherently idempotent: each call can create a new charge.
- Incrementing a balance by 100 is non-idempotent: executing twice adds 200.

You can think of an idempotent state transition as setting a target value:

    set status = 'CANCELLED'

Repeating this statement still leaves status at `CANCELLED`, provided no extra side effects fire each time.

By contrast:

    balance = balance + 100

changes state further on every execution. To retry safely, you need an operation ID or idempotency record to recognize that the same command was already applied.

### 2.1. Idempotency does not require byte-for-byte identical responses

An API might return `201 Created` on the first call and replay the stored result or return `200` with the same resource ID on repeats. What matters is that the same logical operation creates no extra effects. The contract must define response replay semantics, status when an operation is still running, and handling for mismatched payloads.

### 2.2. Idempotency differs from simple deduplication

Deduplication drops duplicate messages or requests by a key. Idempotency goes further by defining the business outcome and behavior when the same operation is invoked again.

Merely recording "key seen" and dropping subsequent requests may be insufficient: callers need the prior result, whether the operation is still running or failed, and whether the key was reused with a different payload.

## 3. Retries, replays, and logical operations

- **Retry:** resending an operation because the previous attempt failed or returned no confirmation.
- **Replay:** re-emitting a request or message previously stored or received.
- **Logical operation:** the single business intent represented by all attempts.

One logical operation may involve multiple transport attempts:

    Operation ID: order-submit-7f...
        Attempt 1 -> timeout, outcome unknown
        Attempt 2 -> response lost, outcome unknown
        Attempt 3 -> returns stored result

All three attempts must share the same identity. If each attempt generates a new idempotency key, the server cannot tell they belong to the same intent.

### 3.1. Generate the key once per intent

The client generates a key when a user or workflow initiates an operation, stores the key alongside pending state, and reuses it across every retry of that operation.

Never generate a fresh key inside a retry loop. Never use a bare timestamp or fresh random value per attempt.

If a client process restarts while awaiting an outcome, persist the key durably long enough for the client to resume the same operation.

### 3.2. Distinguishing a new request from a retry

Two payments of the same amount may be two separate intents. Do not deduplicate solely by payload fields like account ID and amount; a user might genuinely intend two identical payments.

The idempotency key identifies the intent, while the request fingerprint confirms that attempts sharing that key carry compatible contents.

## 4. Idempotency keys: scope, entropy, and lifecycle

An idempotency key is a stable identifier for one logical operation. Keys are typically generated by the client or gateway and passed via headers or body fields per the API contract.

A good key should:
- Be unpredictable with high entropy, commonly a UUID or random token.
- Remain stable across all retries of the same operation.
- Differ between two independent intents.
- Contain no passwords, tokens, emails, or sensitive data.
- Be clearly scoped by tenant, principal, operation type, or endpoint.
- Have retention longer than the retry/redelivery window.

Database keys are commonly composite:

    (tenant_id, operation_type, idempotency_key)

Avoid global unscoped keys if different tenants or operation types could collide on the same value.

### 4.1. Keys are not credentials

An idempotency key never replaces authentication or authorization. Every retry must still authenticate the caller and verify permission to view that operation's outcome.

Never allow another user who guesses or learns a key to read sensitive responses. When replaying results, verify ownership/tenant matching on the idempotency record.

### 4.2. Key retention must match the retry horizon

If idempotency records expire after 10 minutes while clients or brokers can retry 24 hours later, an old request can be reprocessed as a brand-new operation.

Retention must exceed:
- Client retry windows.
- API gateway/proxy retry windows.
- Broker retention/redelivery windows.
- Delayed retry/backoff windows.
- Time needed for workflows to recover after outages.
- Maximum delay before stale messages can resurface.

For financial actions or irreversible side effects, retain operation IDs or tombstones long-term per audit and business requirements.

## 5. Request fingerprints: same key must mean same intent

The server should store a fingerprint of the initial request. A fingerprint can be a hash of a canonical representation of meaningful business fields.

Example fingerprint inputs:
- Tenant/principal scope.
- Operation type and API version.
- Resource/account/order ID.
- Amount/currency or command data.
- Options that alter side effects.

Exclude unstable transport fields such as trace IDs, request timestamps, retry counts, or transport headers if they do not change business intent.

When a request arrives reusing a key:
- Matching fingerprint: likely a valid retry; return the stored result or current operation status.
- Different fingerprint: return a conflict/error per API contract; never execute a new side effect.

### 5.1. Canonicalization must be deterministic

Two JSON payloads with different key ordering can express identical semantics. Before hashing, canonicalize the representation: field order, decimal formatting, Unicode normalization, defaults, and null/omitted field representation per schema.

Do not hash raw request bytes if the API accepts equivalent representations with different byte layouts. Conversely, never omit fields that alter side effects.

### 5.2. Hashing does not replace validation

Fingerprints verify content identity, not content validity. Every request still requires schema validation, authorization, business validation, and resource version/state checks.

## 6. Storing idempotency records alongside side effects in one transaction

When side effects live in the same database, the strongest approach is protecting both the idempotency record and the business update inside a single transaction.

Conceptual table:

| Field | Role |
|---|---|
| `scope` | Tenant/principal/operation namespace |
| `idempotency_key` | Logical operation identity |
| `request_hash` | Payload fingerprint |
| `status` | `IN_PROGRESS` or terminal `SUCCEEDED`/`FAILED` |
| `result_ref` | Created ID/resource/result |
| `response_code` | API result to replay |
| `created_at`/`expires_at` | Retention and cleanup |

Enforce a unique constraint on `(scope, idempotency_key)`. The transaction performs:
1. Attempt to insert the idempotency record for the key.
2. If the key already exists, read the record and compare fingerprints.
3. If the record already succeeded, return the stored result.
4. If the new request is authorized to execute, apply the business update.
5. Store the result/resource ID and mark succeeded.
6. Commit both the record and the business update together.

Conceptual example:

    BEGIN;

    INSERT INTO idempotency_request(
        scope, idempotency_key, request_hash, status
    )
    VALUES (?, ?, ?, 'IN_PROGRESS');

    UPDATE inventory
       SET reserved = reserved + ?
     WHERE sku = ?
       AND available >= ?;

    INSERT INTO reservation(...);

    UPDATE idempotency_request
       SET status = 'SUCCEEDED',
           result_ref = ?
     WHERE scope = ?
       AND idempotency_key = ?;

    COMMIT;

If the transaction rolls back, both the business update and the incomplete idempotency record roll back, allowing subsequent retries. If commit succeeds while the response is lost, retries observe `SUCCEEDED` and return `result_ref`.

This is pseudo-SQL; unique-conflict handling, locking, and isolation depend on the database engine.

### 6.1. Unique constraints are the concurrency guardrail

Two requests with the same key can arrive simultaneously. Both must never pass key reservation and execute side effects.

A unique constraint or atomic compare-and-set in the authoritative store is the ultimate guardrail. An in-memory map or two-step check-then-insert is insufficient across threads or replicas.

### 6.2. Do not arbitrarily commit IN_PROGRESS separately

For short operations inside one DB transaction, insert the key, apply side effects, and mark `SUCCEEDED` within that same transaction. Duplicate requests typically wait for the first transaction to commit/roll back or receive a conflict per database/API behavior.

If you commit `IN_PROGRESS` separately and the process crashes before applying business updates, the record can remain stuck forever. When using durable `IN_PROGRESS` states for long workflows, enforce lease owners, lease expiration, recovery, and fencing tokens.

## 7. Handling concurrent duplicate requests while in progress

When the same key arrives while the first operation is still running, the API must define clear behavior:

- Wait briefly for the first operation within a short cap, then replay the result.
- Return `202 Accepted` with an operation ID and status URL for polling.
- Return `409 Conflict` or a retryable response with `Retry-After`.
- Use `IN_PROGRESS` state with a lease so only one worker owns execution.

Never spin up a new execution merely because a second caller does not want to wait.

### 7.1. Avoid holding threads/connections just waiting on duplicates

If an operation can run long, avoid pinning JDBC connections or worker threads waiting for results solely to serve duplicate requests. Persist operation state durably, return an operation ID, and let callers poll or receive callbacks.

If waiting briefly in-memory, enforce a deadline and cap concurrent waiters per key so duplicate floods cannot amplify load.

### 7.2. Waiter timeout does not cancel the operation owner

A second caller may time out while waiting for the result, yet the first operation continues. A waiter timing out does not mean the operation was cancelled or side effects did not happen.

## 8. Unknown outcomes after timeouts

A dangerous failure mode is that client timeouts reveal nothing about how far the server progressed.

Three scenarios exist:
1. Request never reached the server: no side effect occurred.
2. Server received the request, then rolled back the transaction: safe to retry per contract.
3. Server committed, then the response was lost: retries must retrieve the prior outcome.

With network errors, callers usually cannot distinguish these three cases on their own. Therefore, for side-effecting operations, retries must carry the same idempotency key or call an operation-status lookup API.

### 8.1. Never infer failure from a missing response

HTTP timeouts, connection resets, or client cancellations reflect only what the caller observed. The server may still be running, the database may have committed, and downstream services may have received the command.

Before creating a new operation, query status by operation ID/key or resend with the exact same key per contract.

### 8.2. Server-side timeouts also require proper cancellation

A server can hit its deadline while downstream operations continue running. Cancelling the caller task without stopping JDBC queries, HTTP calls, or native I/O still lets side effects finish.

Never mark an idempotency record `FAILED` merely because the caller disconnected. State must reflect actual execution; when outcomes remain uncertain, hold a reconciliation/pending state rather than letting a fresh execution duplicate side effects.

## 9. Conditions for safe retries

A retry is generally safe when one of these holds:
- The operation is inherently idempotent by semantics.
- The operation uses an idempotency key stored and enforced atomically.
- The downstream service provides a guaranteed deduplication contract.
- The caller can verify the previous attempt caused no side effects.
- The operation is read-only and retrying causes no business side effects (though load must still be bounded).

Before retrying, ask:
1. Is the error transient?
2. Could the previous attempt have committed or triggered side effects?
3. Does the logical operation keep the exact same key?
4. Does the request payload have the exact same fingerprint?
5. Do deadline and retry budget still suffice?
6. Is the dependency currently overloaded?
7. Can resources be released before backoff?

If you cannot prove repeating the operation is safe, never resend a non-idempotent command with a new key. Query status or defer to reconciliation.

## 10. HTTP methods and API idempotency

HTTP defines certain methods as idempotent in intended effect:
- `GET`, `HEAD`, `OPTIONS`: safe/read-only by semantics; servers still should not trigger business side effects.
- `PUT`: replaces resource state with the supplied representation; repeating the same request keeps the same state.
- `DELETE`: deletes a resource; repeating does not delete it twice semantically.
- `POST`: not idempotent by default; each call can create a new resource or command.
- `PATCH`: idempotency depends on patch contents; setting a field may be idempotent, whereas incrementing is usually not.

These are HTTP-layer semantics. Implementations can violate them if `GET` sends emails or `PUT` fires side effects every call. APIs must ensure actual behavior matches the contract.

### 10.1. POST can support idempotency keys

A payment or order-creation API can require an `Idempotency-Key`. The server records the key, fingerprint, and outcome; retries with the same key return the same operation/resource.

API documentation must specify:
- Which header or field carries the key.
- Scope and retention window.
- Behavior while a key is in progress.
- Behavior on payload mismatch.
- How responses are replayed.
- Status/lookup endpoints for uncertain outcomes.

### 10.2. Idempotent PUT does not solve all races

`PUT` with the same payload can be idempotent, yet two distinct callers can still overwrite each other. Use `ETag`/`If-Match`, versions, or optimistic concurrency control to protect read-modify-write updates.

Idempotency prevents repeating the same intent; concurrency control prevents conflicting overwrites across different intents.

## 11. Operations that are not inherently idempotent

| Operation | Why repeating is dangerous | Protection |
|---|---|---|
| Charge payment | Each call creates a charge | Provider idempotency key + ledger/operation ID |
| Increment counter | Adds extra increments | Deduplicate command ID or log deltas with unique IDs |
| Create order | Creates multiple orders | Unique business operation ID |
| Send email/SMS | Sends duplicates | Provider dedup if supported; outbox + delivery state |
| Provision resource | Spawns extra VMs/containers | Desired-state reconciliation + resource key |
| Append audit/event | Writes duplicate records | Unique event ID and consumer dedup |
| Reserve inventory | Double-reserves stock | Unique reservation ID + transaction |

### 11.1. Prefer set-state over apply-delta where possible

If the intent is "set configuration to 8," a set-state command repeats far more safely than blindly retrying "increment configuration by 1."

Not every delta can be rewritten as set-state. When each delta represents a distinct event, use unique event IDs and a ledger so each delta applies once.

### 11.2. Desired state and reconciliation

For provisioning, persist desired state such as "resource X must exist with config Y." Workers read desired state, look up the resource by stable external ID, and create or update as needed.

When retrying after a timeout, the worker queries the provider by resource ID before creating again. Desired-state reconciliation is generally safer than blindly repeating `create` commands.

## 12. External side effects and database transaction limits

A database transaction cannot be atomic with an external email provider, payment gateway, cloud API, or message broker unless they participate in a shared distributed transaction protocol.

Example:
1. DB commits an order.
2. Payment gateway call succeeds.
3. Process crashes before recording the payment result.

Upon retry, the application cannot tell whether the gateway already charged. A local DB transaction alone cannot resolve gateway ambiguity.

Options:
- Forward a stable idempotency key to the provider.
- Query the provider by merchant reference/operation ID.
- Use a transactional outbox so downstream call intent is never lost.
- Use an inbox/dedup store on consumers.
- Run reconciliation jobs comparing both systems' states.
- Use sagas/compensation for multi-step workflows.

If a provider supports neither idempotency nor status lookup, caller retry logic alone cannot claim exactly-once side effects.

## 13. Transactional outbox and inbox

An outbox records business updates and event-publishing intent inside the same database transaction. Publishers may resend events if unsure the broker received them; consumers must be idempotent.

An inbox/processed-message table records processed message IDs inside the same transaction as the business effect.

Consumer pattern:
1. Receive message with event ID.
2. Start transaction.
3. Insert event ID into inbox with a unique constraint.
4. If already present, skip business effects and commit.
5. If new, apply business updates.
6. Commit.
7. Acknowledge the broker after commit.

If the process crashes after commit but before ack, the broker redelivers; the inbox unique constraint prevents reapplying DB side effects.

### 13.1. Outbox publishers can also send duplicates

A publisher may send a message successfully and crash before marking the outbox row sent. After restart, the publisher resends. Therefore consumers must deduplicate by event ID.

An outbox guarantees publish intent is not lost across DB commit and process crashes; it does not automatically make broker delivery exactly-once.

### 13.2. External consumer side effects

If a consumer invokes email, payment, or cloud APIs, the inbox transaction is not atomic with those external APIs. Derive a downstream idempotency key from the event ID, or persist operation state and reconcile according to provider capabilities.

## 14. State machine for idempotency records

A state machine might look like:

    NEW
      |
      | reserve key
      v
    IN_PROGRESS
      |
      +---- success + durable result ----> SUCCEEDED
      |
      +---- known rollback/transient ----> RETRYABLE
      |
      +---- permanent failure ----------> FAILED
      |
      +---- outcome unknown ------------> RECONCILIATION_REQUIRED

Meanings:
- `NEW`: no operation record yet.
- `IN_PROGRESS`: one owner is actively executing.
- `SUCCEEDED`: side effects committed and result can be replayed.
- `RETRYABLE`: previous attempt definitely did not commit side effects; retry allowed within budget.
- `FAILED`: terminal failure per contract.
- `RECONCILIATION_REQUIRED`: uncertain whether side effects occurred.

Never arbitrarily transition an unknown outcome to `RETRYABLE`. If the prior attempt may have succeeded, retries must use the same downstream idempotency key or enter reconciliation.

### 14.1. Leases and fencing for long operations

For long workflows, `IN_PROGRESS` records can store `owner`, `leaseUntil`, and `generation`. Active workers renew leases. Once a lease expires, a new worker claims execution with an incremented generation.

A stalled old worker can wake up after a long pause. Every commit must check the fencing token/version so old workers cannot overwrite results after a new owner took over.

Leases restore liveness; fencing protects correctness.

## 15. Retry budgets, deadlines, and backoff

Idempotency tells you an operation can repeat without duplicating effects; retry budgets decide whether to keep trying.

A policy should cap:
- Maximum attempts.
- Total retry time.
- Remaining end-to-end deadline.
- Per-dependency retry budget.
- Service-wide global retry budget.
- Retry concurrency.
- Exponential backoff and jitter.
- `Retry-After` if provided by the dependency.

Do not retry solely because an operation is idempotent. An overloaded dependency may need circuit breaking or fail-fast protection.

### 15.1. Capped exponential backoff

Illustrative formula:

    delay = min(baseDelay * 2^attempt, maxDelay)
    delay = applyJitter(delay)

Cap the attempt exponent before computing powers to avoid overflow. Jitter prevents clients from retrying synchronously after outages.

### 15.2. Do not multiply retries across layers

If the client retries 3 times, the gateway retries 3 times, and the service retries downstream 3 times, a single logical operation can trigger up to 27 attempts at the leaf dependency.

Designate a single retry owner per dependency, propagate deadlines and remaining budgets, and avoid uncontrolled nested retries.

### 15.3. Retry only appropriate failures

Validation, authorization, or business conflicts rarely resolve on retry. Rate-limit/overload errors may require waiting for `Retry-After`. Network resets and timeouts have unknown outcomes and should only retry with the same key or after verifying state.

Retry policies must consider both operation semantics and error categories.

## 16. Idempotency and resource ownership across attempts

Each attempt should have its own lifecycle:
- Acquire connections, sockets, and buffers as needed.
- Execute a single attempt within the deadline.
- Record the outcome.
- Close response bodies, statements, files, and return leases.
- Only then back off or schedule the next attempt.

Never hold connections, buffer leases, or threads during backoff. Delayed retries should hold minimal metadata: operation ID, key, attempt count, next-attempt time, and payload reference.

When cancelling an operation:
- Stop issuing new attempts.
- Propagate cancellation to active attempts if supported by the API.
- Wait for the operation to actually stop or resolve its outcome.
- Never release resources still used by an attempt.
- Retain idempotency records so late retries or reconciliation cannot create duplicate operations.

## 17. Retention, expiration, and key reuse

Idempotency record retention must outlast the longest window in which an old request can reappear. Once a record is deleted, the same key is treated as brand new.

Distinguish between:
- Key expiration window for accepting replays.
- Archiving/pruning bulky result payloads.
- Retaining tombstones proving an operation already happened.
- Retention of business records/ledgers.

For critical side effects, you can prune large response bodies while retaining the operation ID, fingerprint, and terminal state to reject dangerous replays.

### 17.1. Never reuse keys for different intents

Clients must never reuse an old key for a new operation after a successful response. If the server record has expired, key reuse can silently cause hard-to-trace duplicates.

Generate a fresh key for each new logical operation and record its relationship to business entities/command IDs.

### 17.2. Clocks and expiry

TTL/expiration should be evaluated against an authoritative server/database clock. Clock skew between clients and servers must never cause records to expire before retry windows close.

Run cleanup in batches and never purge `IN_PROGRESS` or `RECONCILIATION_REQUIRED` records while operations remain unresolved.

## 18. Multi-instance and multi-region deployments

Idempotency holds only if all attempts of an operation consult a single shared authority for key uniqueness.

In multi-replica deployments, a local `ConcurrentHashMap` is insufficient: retries can route to another replica. You need a database, cache, or broker store offering atomic uniqueness or routing guaranteeing one authority.

In active-active multi-region setups, two regions can receive the same key concurrently before asynchronous replication finishes. Eventually consistent per-region unique constraints do not prevent cross-region duplicates.

Strategies:
- Route operation keys to a designated home region.
- Use a globally consistent store/unique reservation.
- Partition keys by tenant/operation with single-writer guarantees.
- Forward provider idempotency keys across regions.
- Run reconciliation across failover events.

Never claim global idempotency if uniqueness is enforced only within a single region.

## 19. Observing idempotency and retries

Useful metrics:
- Idempotency request count and unique operation count.
- Duplicate/replay hit rate.
- Same-key/different-payload conflict count.
- `IN_PROGRESS` age and expired lease count.
- `SUCCEEDED` replay count.
- `RECONCILIATION_REQUIRED` count/age.
- Idempotency record storage size and cleanup rate.
- Retry attempts by dependency and error class.
- Retry success-after-retry rate.
- Retry exhausted and retry budget rejections.
- Ambiguous timeout/network outcome count.
- Downstream duplicate suppression count.
- Outbox/inbox backlog and oldest age.

Logs/traces should correlate operation ID, attempt number, key hash or redacted key, dependency, and outcome. Never log raw secrets, payment details, or full sensitive payloads.

### 19.1. Cardinality and privacy

Never use full idempotency keys as metric labels because every operation has a unique key, causing cardinality explosions. Emit counters by endpoint/dependency/status; record hashed keys in traces/logs under appropriate retention and access controls.

## 20. Common mistakes

1. Generating a new idempotency key on every retry attempt.
2. Using payload hashes as keys, accidentally merging two distinct intents.
3. Failing to scope keys by tenant and operation type.
4. Accepting mismatched payloads under the same key.
5. Non-atomic check-then-insert across threads or replicas.
6. Committing business effects without committing operation identity/results in the same transaction.
7. Persisting `IN_PROGRESS` separately and leaving records stranded after crashes without leases/recovery.
8. Marking records `FAILED` when outcomes are actually unknown.
9. Retrying `POST`/payment/create requests with fresh keys after timeouts.
10. Acknowledging broker messages before committing business effects.
11. Assuming an outbox automatically guarantees consumer exactly-once processing.
12. Omitting consumer/inbox deduplication.
13. Holding connections, buffers, or threads during backoff.
14. Retrying permanent errors or retrying unboundedly.
15. Nesting retries across multiple layers, multiplying attempts.
16. Purging idempotency records before retry/redelivery windows close.
17. Relying on local process memory as authority in multi-replica deployments.
18. Ignoring races when two regions receive the same key simultaneously.
19. Using idempotency instead of optimistic concurrency control across distinct intents.
20. Lacking reconciliation for external provider side effects.

## 21. Testing safe retry conditions

Critical test cases:

- Send the same key and payload multiple times; verify only one business effect occurs.
- Send the same key concurrently from multiple threads/replicas; verify only one owner executes.
- Send the same key with a different payload; verify conflict rejection and zero side effects.
- Server commits while the response drops; retry returns the stored result/resource ID.
- Client times out before server receipt; retry with the same key executes the operation.
- Transaction rolls back; retry is permitted to run again per policy.
- Process crashes between commit and response.
- Worker commits DB and crashes before ack; redelivery does not reapply effects.
- Publisher sends outbox message and crashes before marking delivered; consumer deduplicates.
- Downstream times out after provider received request; retry carries same provider key.
- Lease expires while old worker keeps running; fencing blocks the stale commit.
- Idempotency record expires and an old message reappears; verify protective policies.
- Multi-region failover and concurrent duplicate key arrivals.
- Retry budget or deadline exhausted; zero new attempts dispatched.
- Cancellation mid-operation; resources cleaned up only after operation stops.

### 21.1. Verify side effects, not just HTTP responses

A test returning HTTP 200 twice does not prove idempotency. Count actual ledger entries, orders, reservations, email provider calls, or created resources. Verify one logical operation produces only the contracted number of side effects.

### 21.2. Fault injection at dangerous boundaries

Intentionally drop responses right after commit, kill workers after side effects before ack, trigger network timeouts after downstream receipt, and race concurrent duplicates. These pinpoint the exact failure windows where retries cause corruption.

## 22. API and worker design checklist

Before enabling automatic retries, confirm:
- Every logical operation has a stable ID.
- All retries of the same intent reuse the same idempotency key.
- Keys have clear scope, entropy, fingerprints, and retention.
- Same-key/different-payload requests are rejected.
- Unique constraints or atomic reservations protect concurrency.
- Idempotency records and DB side effects commit in the same transaction where possible.
- In-progress duplicate requests follow a clear response/status contract.
- Timeouts are never mistaken for guaranteed operation failure.
- Unknown outcomes have status lookup/reconciliation or downstream keys.
- External side effects use provider idempotency or compensating workflows.
- Outbox/inbox patterns match boundaries and consumers deduplicate.
- Retries target only transient errors and safe operations.
- Retries enforce attempt/time/global budgets, deadlines, backoff, and jitter.
- Connections, buffers, and threads are never held during backoff.
- Retention outlasts every retry/redelivery horizon.
- Multi-instance/multi-region setups share an authoritative key uniqueness store.
- Metrics track duplicates, conflicts, in-progress age, ambiguous outcomes, and retry exhaustion.
- Tests cover concurrent duplicates, timeout-after-commit, crash-before-ack, expiry, and failover.

Retries are safe only when the system identifies attempts belonging to the same logical operation and protects side effects at an authoritative store. Create the idempotency key once, carry it through every retry, verify fingerprints, commit deduplication state atomically with business updates wherever possible, and resolve unknown outcomes via lookup or reconciliation. Combining retry budgets with deadlines, backoff, and resource cleanup ensures transient glitches do not escalate into duplicate charges, duplicate jobs, or cascading overload.
