# Deduplicating Side Effects When Retrying After Timeouts

When a Kafka consumer calls an HTTP API or writes to an external system, a timeout does not prove the operation failed. The server may have executed the side effect while the response was lost on the network; if the consumer retries with a fresh request, the operation can run twice. This is common in payment processing, order creation, notifications, or updating external systems.

The core solution is generating a **stable idempotency key for a single business intent**, sending that exact key across every retry, and requiring the target system to persist and deduplicate the key atomically alongside the side effect. For application-owned databases, use an inbox table and a unique constraint. For HTTP providers, require an API supporting idempotency keys or operation lookup. Kafka offsets should only be committed after the side effect completes or a command is durably stored for a worker to finish.

## 1. Timeout Does Not Mean Operation Failure

Suppose a consumer reads `PaymentRequested` and calls a payment service. The client waits 3 seconds and receives no response. Several states are possible:

1. The request never left the client or never reached the server; no payment was created.
2. The server received the request and is still processing it.
3. The server created the payment successfully, yet the response was lost or arrived past timeout.
4. The server returned an error before executing side effects.
5. The server completed part of the work and hit an internal failure.

On the consumer side, many of these present identically as `SocketTimeoutException`, connection reset, or gateway timeout. A client cannot tell from a timeout alone whether the server executed the business action.

```mermaid
sequenceDiagram
    participant C as Kafka consumer
    participant H as HTTP service
    participant D as Target service database

    C->>H: POST /payments
    H->>D: Create payment
    D-->>H: COMMIT succeeded
    H--xC: Response lost / timeout
    Note over C: Consumer does not know if payment was created
    C->>H: Retry POST
    H->>D: May create a second payment
```

If the consumer treats a timeout as definite failure and issues a brand-new request, it can duplicate the side effect. If the consumer commits the offset immediately upon timeout to avoid retrying, the payment may never have been created. Therefore, treat timeout outcomes as **UNKNOWN** until verified.

## 2. Distinguishing Event Deduplication and HTTP Idempotency

Both mechanisms work together, yet protect different boundaries:

| Mechanism | Where Applied | Goal |
|---|---|---|
| Event deduplication / inbox | Consumer and application database | One event ID applies a business update once within a database transaction |
| HTTP idempotency key | Client and target HTTP API | Multiple submissions of one business intent cause only one server side effect |
| Kafka producer idempotence | Kafka producer and broker | Prevents duplicates from Produce request retries within a producer session/protocol |
| Consumer offset commit | Kafka consumer group | Persists next read position; does not deduplicate external side effects |

Producer idempotence does not protect HTTP requests. A consumer inbox does not automatically protect an external payment API. Place deduplication inside the system that owns the side effect.

For example, a consumer receives event `evt-901`:

- When updating a local database, the inbox can use `(consumer_name, event_id)` as a unique key.
- When calling a payment provider, the idempotency key can be `charge:evt-901`, persisted by the provider.
- If one event triggers two distinct actions, such as charging and sending a receipt, use two separate operation keys like `charge:evt-901` and `receipt:evt-901`.

## 3. Designing Stable Idempotency Keys

An idempotency key identifies **one business intent**, not one transmission attempt. Every retry of that operation must send the exact same key—even across consumer restarts, rebalances, or event replays.

Keys can be structured as:

```text
<operation>:<eventId>

charge:evt-901
reserve-inventory:evt-901
send-receipt:evt-901
```

If event IDs are not globally unique, prepend source or tenant namespaces:

```text
<tenantId>:<source>:<operation>:<eventId>
tenant-42:orders:charge:evt-901
```

Important principles:

- Generate the event ID at the origin and preserve it across retries/replays; never generate a fresh UUID per API call.
- Scope appropriately—such as tenant, API client, and operation type—so distinct workflows never collide on keys.
- Never embed retry attempt numbers or retry timestamps in the key; doing so turns every retry into a brand-new operation.
- Store a payload hash or request fingerprint to catch cases where the same key arrives with a different payload.
- Retain keys long enough to span retry windows, Kafka retention/replay windows, and reconciliation periods.
- Never treat an idempotency key as a credential or authorization check; the server must still authenticate and authorize every request.

A single event can cause multiple side effects, so reusing a bare `eventId` across every endpoint is often insufficient. Scope keys per operation: one payment event might reserve, charge, and send a receipt, each requiring its own stable key.

## 4. Target HTTP Systems Must Store Keys Alongside Outcomes

Sending an `Idempotency-Key` header only works if the target server implements an idempotency contract. The server must store the key, scope, request fingerprint, processing state, and cached response to return to clients.

Example PostgreSQL schema:

```sql
CREATE TABLE idempotency_requests (
    scope              VARCHAR(120) NOT NULL,
    idempotency_key    VARCHAR(200) NOT NULL,
    request_hash       VARCHAR(64) NOT NULL,
    state              VARCHAR(20) NOT NULL,
    response_status    INTEGER,
    response_body      JSONB,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, idempotency_key)
);
```

`scope` can include tenant/client and operation name. A unique constraint on `(scope, idempotency_key)` prevents two concurrent requests from creating the same operation. `request_hash` is computed from a canonicalized payload so mismatched bodies with the same key are rejected.

### Request Handling Flow

A server can enforce these rules:

1. Authenticate the client and authorize the operation.
2. Read the idempotency key and compute the request hash using deterministic canonicalization.
3. Attempt to claim the key via an insert protected by a unique constraint.
4. If the key is new, execute the side effect in the same local database transaction when possible, save the response, and mark state `COMPLETED`.
5. If the key already exists with a different hash, return a conflict error; do not execute the side effect.
6. If the key is `COMPLETED` with a matching hash, return the saved response instead of re-running the side effect.
7. If the key is `IN_PROGRESS`, return an in-progress status or operation reference for later polling.

```mermaid
flowchart TD
    A["HTTP request + Idempotency-Key"] --> B["Authenticate / authorize"]
    B --> C["Compute request fingerprint"]
    C --> D{"Key already exists?"}
    D -->|No| E["Claim key via unique constraint"]
    E --> F["Execute side effect"]
    F --> G["Save result + COMPLETED"]
    G --> H["Return response"]
    D -->|Yes, hash differs| I["409 Conflict"]
    D -->|Yes, COMPLETED| J["Return stored response"]
    D -->|Yes, IN_PROGRESS| K["Return in-progress status / Retry-After"]
```

When side effects reside in the same database, key claiming, business updates, and outcome storage should commit within one transaction. If the transaction rolls back, the key claim rolls back too so retries can proceed. If the side effect calls another service, a local transaction does not span that external call; the server needs a command state machine, downstream idempotency, or reconciliation just like the consumer.

### Same Key with Different Payload

Never silently return an earlier result if a client reuses a key for a different payload. For example, `charge:evt-901` first requested charging 100,000 VND and later requested 1,000,000 VND. The server should compare request hashes and return an observable conflict error.

Fingerprints must hash a normalized representation of every field impacting the side effect. Avoid hashing raw JSON bytes where field ordering or whitespace can shift without altering meaning. Likewise, never omit critical business fields such as currency, account, or amount.

## 5. Handling Concurrent Requests and `IN_PROGRESS` State

Two consumer instances may receive the same event during a rebalance window or replay and concurrently call the same API with the same idempotency key. Doing `SELECT` followed by `INSERT` is unsafe: both requests can read that no key exists.

The server must rely on a unique constraint, atomic insert, or equivalent lock so only one request claims the key. The other request must observe the claimed key's state.

Typical outcomes:

| Key State | Server Behavior |
|---|---|
| Does not exist | Claim key and start operation |
| `IN_PROGRESS` | Do not run operation twice; return operation ID, `202 Accepted`, `409 Conflict`, or retry hint per API contract |
| `COMPLETED` | Return stored status/body |
| `FAILED_RETRYABLE` | Allow continuation per defined retry rules |
| `FAILED_FINAL` | Return terminal failure; do not re-run side effect |
| Same key, different request hash | Reject with conflict |

For long-running operations, never hold an open SQL transaction across external network calls. Claim the key and persist a durable command in a short transaction, then have a worker execute the command and update state. Include leases/heartbeats or recovery rules for commands stuck `IN_PROGRESS` if a worker crashes.

With leases, only the worker holding the valid lease/version may write the final state. Use fencing tokens or optimistic versioning so stale workers cannot overwrite newer workers' outcomes after lease expiry.

## 6. Kafka Consumers Calling HTTP and Retrying with the Same Key

Consumers should derive the idempotency key once from the event ID and operation, then preserve it across all retries. Never include attempt numbers in the key.

Illustrative Java example:

```java
public PaymentResult charge(OrderPaymentRequested event) {
    String idempotencyKey = "charge:" + event.eventId();

    return paymentClient.charge(
            idempotencyKey,
            event.orderId(),
            event.amount(),
            event.currency());
}
```

The client interface can use `RestClient`, `WebClient`, or your project's HTTP client. What matters is sending the exact same key and business payload on every attempt for that event.

A simple synchronous processing loop:

```java
@KafkaListener(topics = "payment-requests", groupId = "payment-worker")
public void onMessage(PaymentRequested event) {
    String key = "charge:" + event.eventId();

    PaymentResult result = paymentClient.charge(
            key, event.orderId(), event.amount(), event.currency());

    paymentResultRepository.saveIfAbsent(event.eventId(), result);
    // Listener returns cleanly; container commits offset per ack mode.
}
```

This is a structural sketch. If `paymentClient.charge()` times out, the listener must throw or transition to an appropriate durable workflow so the event is not committed as complete. When Kafka redelivers the event, the same key is derived from `eventId`, enabling an idempotent provider to return the cached outcome.

If the HTTP call succeeded yet the process died before committing the offset, the record is redelivered. The second call sends the same key and avoids creating a second payment when the provider honors idempotency. Committing offsets before knowing payment status risks skipping an uncreated payment; never commit merely to bypass timeouts.

## 7. Database Consumers: Inbox Marker and Business Update in One Transaction

When the side effect updates a service-owned database, use an inbox table to deduplicate events. The event ID insert and business update must execute inside the same database transaction.

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name  VARCHAR(100) NOT NULL,
    event_id       VARCHAR(160) NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the transaction, apply the business update only if the inbox insert succeeds:

```sql
WITH newly_processed AS (
    INSERT INTO processed_events(consumer_name, event_id)
    VALUES ('order-projection', 'evt-901')
    ON CONFLICT (consumer_name, event_id) DO NOTHING
    RETURNING event_id
), updated_order AS (
    UPDATE orders
       SET status = 'PAID'
     WHERE order_id = 'order-42'
       AND EXISTS (SELECT 1 FROM newly_processed)
    RETURNING order_id
)
SELECT
    (SELECT count(*) FROM newly_processed) AS inserted_count,
    (SELECT count(*) FROM updated_order) AS updated_count;
```

If the event ID already exists, `inserted_count` is 0 and the business update does not run; this is a duplicate already processed. If `inserted_count` is 1 yet `updated_count` is 0, roll back the transaction (e.g., missing order) so the inbox marker does not falsely record completion. If the update fails, the transaction rolls back the inbox insert as well. This SQL uses PostgreSQL syntax; adapt insert-if-absent/upsert clauses for other databases.

Spring Java example:

```java
@Service
public class PaymentEventHandler {
    private final JdbcTemplate jdbc;

    public PaymentEventHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(PaymentSucceeded event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """, "order-projection", event.eventId());

        if (inserted == 0) {
            return; // Event was already applied previously.
        }

        int updated = jdbc.update("""
            UPDATE orders SET status = ? WHERE order_id = ?
            """, "PAID", event.orderId());

        if (updated != 1) {
            throw new IllegalStateException("Order not found for update");
        }
    }
}
```

The consumer commits the offset after the database transaction finishes cleanly. Notice the updated-row check: if an order is missing or a business error occurs, throwing an exception rolls back both the business update and the inbox marker. If the database commits yet the Kafka offset does not, redelivery turns into a no-op thanks to the inbox unique constraint. If the database rolls back, the marker rolls back too so the event remains eligible for retry.

An inbox does not protect HTTP calls executed inside the same method if the external HTTP server lacks idempotency. Database rollbacks cannot undo requests already executed by external servers.

## 8. Classified Retries, Backoff, and Deadlines

Do not retry every failure identically. Classify by recoverability and side-effect safety.

| Outcome | Common Handling Approach |
|---|---|
| Connect timeout before confirmed transmission | Retry with the same key; still consider outcome ambiguous unless proven request never reached server |
| Read timeout after sending request | Treat as `UNKNOWN`; retry with the same key or query operation status |
| HTTP 429 | Honor `Retry-After` if present; bounded retry with the same key |
| HTTP 5xx | Retryable with the same key if API is idempotent; apply backoff/jitter |
| HTTP 400/422 due to invalid payload | Usually no automatic retry; route to data-error handling/DLT |
| HTTP 401/403 | Fix credentials/permissions; avoid tight retries |
| HTTP 409 key in progress | Poll status or wait per API contract; never mint a new key |
| HTTP 409 same key, different payload | Logic defect; do not retry that key with a new payload |

Exponential backoff with jitter can use:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Where `base` is the initial wait, `cap` is the maximum delay, and `n` is the retry count. Jitter spreads retries across multiple consumers once a service recovers.

Retry policies should bound:

- Retry count or total retry duration.
- Business deadline of the command.
- HTTP client connect and read timeouts.
- Maximum backoff and jitter.
- Retryable vs. non-retryable failures.
- Transitioning to `UNKNOWN`, `FAILED_FINAL`, or DLT upon budget exhaustion.

Never inflate timeouts endlessly or retry forever. A command can expire from a business perspective while a provider remains down; define terminal states and clear operational runbooks.

## 9. Never Block the Kafka Poll Loop with Long Retries

If a listener calls HTTP and blocks across many long retries, the consumer can miss `max.poll.interval.ms` and trigger a rebalance. Another consumer takes over the partition and can process the same event while the old request is still running.

Short, bounded synchronous retries can work if total duration stays inside poll intervals and SLAs. For long retries or ambiguous HTTP outcomes, consider:

- Writing the event and command to the database in one transaction, then committing the Kafka offset.
- Using a separate worker to poll pending commands and invoke HTTP.
- Tracking states `PENDING`, `IN_PROGRESS`, `UNKNOWN`, `SUCCEEDED`, and `FAILED_FINAL`.
- Using fixed idempotency keys and querying operation status before re-sending on ambiguous outcomes.
- Using delayed retry topics or container `pause`/`resume` policies; avoid long sleeps in the poll loop.

```mermaid
flowchart LR
    K["Kafka event"] --> C["Consumer"]
    C --> T["DB transaction: inbox + command"]
    T --> O["Commit Kafka offset"]
    T --> Q["Command PENDING"]
    Q --> W["HTTP worker"]
    W --> H["External API with stable key"]
    H -->|Success| S["SUCCEEDED"]
    H -->|Timeout| U["UNKNOWN"]
    U --> R["Query status / retry same key"]
    R --> W
```

Once the command is durably stored alongside the inbox marker, the consumer can safely commit the offset because processing responsibility has transferred to the command worker. Workers must implement command claiming, leases, retries, and crash recovery so commands are never orphaned.

## 10. Key TTL Must Cover Replay Windows

API providers typically retain idempotency keys only for a limited window. If a key expires while Kafka still retains older events for replay, replaying can trigger a fresh side effect.

Example:

- Provider retains keys for 24 hours.
- Kafka topic retains events for 14 days.
- Operator resets consumer group to `earliest` after 5 days.

Here, the provider has already evicted keys for older events. Replays will no longer be deduplicated by the provider.

Size TTLs to exceed the longest retry/replay window allowed by business rules, covering:

- Automatic retry duration.
- Potential service outage duration.
- Kafka retention and potential operator offset resets.
- DLT retention before replay.
- Reconciliation or manual handling windows.

If a provider cannot retain keys long enough, store operation IDs and outcomes in a local database to block stale replays, or rely on a long-lived status lookup API. Never purge inbox/idempotency records on short TTLs while old events remain replayable.

## 11. When an API Lacks Idempotency Key Support

If a target API does not support idempotency, the client alone cannot guarantee side effects will not repeat after timeouts. Mitigate risk by:

1. Requesting the target API to add client-supplied operation IDs with a server-side unique constraint.
2. Requesting a lookup endpoint queried by business reference or command ID.
3. Persisting commands in the database and marking timeouts as `UNKNOWN`; never auto-resend until reconciled.
4. Using provider reconciliation reports to check whether operations occurred.
5. Designing compensating actions if duplicates cannot be strictly prevented.
6. Using naturally idempotent operations where business semantics permit—such as `PUT`ting desired state or upserting by business key—rather than unkeyed create commands.

Never arbitrarily convert timeouts into `FAILED`. When outcomes are uncertain, stay in `UNKNOWN` and alert or queue for manual review. Re-sending with a new key can duplicate side effects.

## 12. Failure Matrix and Expected Behavior

| Scenario | Kafka Offset | Target System | Desired Behavior |
|---|---|---|---|
| Consumer crashes before HTTP call | Uncommitted | No side effect | Kafka redelivers event; sends same key |
| HTTP succeeds, response lost | Uncommitted | Side effect occurred | Retry same key or query operation; receive cached result |
| HTTP times out, server never processed | Uncommitted | No side effect | Retry same key; server claims key and executes |
| HTTP succeeds, consumer crashes before commit | Uncommitted | Side effect occurred | Replays same event/key; deduplicated at server |
| Offset committed before HTTP call | Committed | Unknown or no side effect | Risks lost business work; avoid this order |
| Two consumers call with same key concurrently | Uncommitted on one/both | May race to claim | Unique constraint permits one operation; other reads status |
| Provider key TTL expires before replay | Uncommitted/reset | Provider lost key history | Risks new side effect; needs local ledger/long lookup |
| DB inbox commits, Kafka offset uncommitted | Uncommitted | Business update persisted | Replay blocked by unique constraint in same DB transaction |

## 13. Testing Idempotency and Retries

Do not test only happy-path requests. Simulate real production failures:

1. Execute a successful server request while intentionally dropping the response before client receipt.
2. Send two concurrent requests with identical keys and payloads.
3. Send requests with the same key yet different payloads.
4. Kill the consumer after HTTP server commit yet before Kafka offset commit.
5. Restart the consumer and confirm retries reuse the exact same key.
6. Kill a worker while a command is `IN_PROGRESS`, then verify lease recovery.
7. Replay an event near or past provider idempotency key TTL.
8. Verify API handling for `202`, `409`, `429`, `5xx`, and `Retry-After` per contract.
9. Confirm one event creates exactly one business operation on the target system.
10. Verify logs and metrics trace event ID, idempotency key, and operation ID without leaking sensitive payloads.

Key assertions:

- Same key + same payload creates no second side effect.
- Same key + different payload is explicitly rejected.
- Retry responses return stored outcomes or current operation status.
- Consumers never commit offsets before side effects are confirmed or commands are durably saved.
- Uncertain outcomes move to `UNKNOWN` for reconciliation instead of retrying with a fresh key.

## 14. Observability and Operations

To debug duplicates, correlate each event across all attempts and external operations:

| Field/Metric | Purpose |
|---|---|
| `eventId` | Identifies source event across replays |
| `idempotencyKey` | Identifies business intent at target API |
| `operationId` | Looks up operation created by target system |
| `attempt` | Attempt counter for telemetry only; never put in idempotency key |
| `requestHash` | Detects same key with altered payload |
| `outcome` | `SUCCEEDED`, `FAILED`, `UNKNOWN`, `IN_PROGRESS` |
| HTTP timeout/rate | Detects slow or failing providers |
| Duplicate hit/conflict rate | Measures deduplicated requests and misused keys |
| Command age/backlog | Spots stuck pending or unknown commands |
| Kafka consumer lag/commit failures | Separates processing issues from consumer progress issues |

Logs should record event ID, masked key if sensitive, operation ID, HTTP status, attempt, and outcome. Never log API secrets, authorization headers, card details, or sensitive payloads.

When duplicates spike, audit retry policies, timeouts, rebalances, key derivation, key scoping, TTLs, and provider behavior. When `UNKNOWN` counts climb, check operation lookup endpoints and reconciliation jobs.

## 15. Common Misconceptions

- **"An HTTP timeout means the server did nothing."** The server may have committed the side effect and simply dropped the response.
- **"Retrying with a fresh request is fine."** Retries must preserve the exact same idempotency key and business payload.
- **"Kafka producer idempotence prevents HTTP duplicates."** It only applies to Kafka write retries within its supported scope.
- **"A consumer inbox protects every external API."** An inbox only protects side effects inside the inbox's database transaction.
- **"Same key with a different payload should still return the cached result."** Servers must detect hash mismatches and reject them.
- **"A unique key alone handles long operations."** You also need `IN_PROGRESS` states, leases/recovery, and concurrent worker rules.
- **"When retry budget runs out, mint a new key."** A new key can duplicate side effects; query/reconcile or escalate manually.
- **"Idempotency keys can expire after a few hours."** TTLs must span replay and reconciliation windows.
- **"Committing offsets to stop Kafka retries is safe."** If side effects aren't confirmed or commands aren't persisted, committing risks losing business work.

## 16. Production Checklist

- [ ] Every side effect has a stable operation ID / idempotency key derived from event and operation type.
- [ ] Retries never alter keys or business payloads.
- [ ] Target APIs persist keys, request fingerprints, states, and results atomically via unique constraints.
- [ ] Same key with altered payload is rejected.
- [ ] Concurrent requests sharing one key never run side effects twice.
- [ ] Long operations implement `IN_PROGRESS`, leases/recovery, or status lookup endpoints.
- [ ] Key TTL covers retries, outages, Kafka retention, DLT replays, and reconciliation windows.
- [ ] Ambiguous HTTP timeouts classify as `UNKNOWN`.
- [ ] Retries apply backoff, jitter, deadlines, retry budgets, and honor `Retry-After`.
- [ ] Consumers commit offsets only after confirmed side effects or durable command persistence.
- [ ] Database inbox markers and business updates share the same DB transaction.
- [ ] Poll loops never block on long retries; use command workers or retry topics when needed.
- [ ] Operation lookup/reconciliation exists if providers lack complete idempotency support.
- [ ] Logs/metrics track event ID, idempotency key, operation ID, and outcome.
- [ ] Fault injection has tested crashes after side effects, before responses, and before Kafka offset commits.

Deduplicating side effects on timeout retries must be designed in the system owning the side effect. Consumers preserve the same idempotency key across all attempts; target servers persist keys and results atomically, serialize concurrent requests, and return cached outcomes. When outcomes are uncertain, query or reconcile instead of minting new keys. Combining this with database inboxes, durable command state for long HTTP calls, and offset commits after responsibility is safely persisted makes Kafka consumers resilient to retries, crashes, and replays without duplicating side effects.
