# Controlling Side Effects, Idempotency, and Conditional Updates

## 1. Goal: APIs Must Stay Safe Under Errors and Retries

In **Data Oriented Programming (DOP)**, data and contracts are modeled explicitly, while computation is separated from reading and writing state. Once that logic is exposed via an API, we face unreliable networks, timeouts, client retries, concurrent editors, and processes crashing mid-flight.

An operation may succeed on the server while the response is lost in transit. The client sees only a timeout and cannot tell whether the action happened. Resending an order-creation request could create two orders. If two people edit the same record, the later write could silently erase the earlier change.

This lesson focuses on three complementary techniques:

1. **Controlling side effects:** explicitly identifying which APIs or components may read, write, emit messages, or call external systems.
2. **Idempotency:** resending the same intent does not trigger the business effect a second time.
3. **Conditional updates:** writing only if current state still matches the condition the caller observed.

After this lesson, you will be able to design data APIs with clear inputs/outputs, distinguish retries from new operations, and use idempotency keys, versions/ETags, compare-and-swap, and transactions to protect data under concurrent requests.

## 2. What Are Side Effects and Where Should They Live?

A pure calculation takes data and returns a result without altering the outside world. A side effect is any action affecting state beyond the calculation's return value, such as:

- Reading or writing a database, file, or cache.
- Sending emails, notifications, webhooks, or queue messages.
- Calling payment, inventory, or external service APIs.
- Reading the system clock, random numbers, or environment configuration.
- Mutating state shared with other components.

Real applications cannot exist without side effects. The goal is **giving them explicit locations, contracts, and execution order**.

~~~text
HTTP request / message
          |
          v
  Parse + validate data
          |
          v
  Pure business rules
  (input -> decision)
          |
          v
  Side-effect boundary
  - transaction
  - conditional write
  - event emission
          |
          v
  Result / API response
~~~

For example, a function calculating an order total does not need to connect to the database itself. The application loads line items and pricing policies, validates them, passes them to the calculation function, and persists the result inside a controlled write boundary. That allows testing pricing rules without mocking networks or databases.

### 2.1. Separating Decisions from Actions

~~~typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type OrderDraft = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

type PriceDecision =
  | Readonly<{ ok: true; totalCents: number }>
  | Readonly<{ ok: false; reason: "INVALID_LINE" | "TOTAL_OVERFLOW" }>;

function calculateTotal(order: OrderDraft): PriceDecision {
  let total = 0;
  for (const line of order.lines) {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceCents) ||
      line.unitPriceCents < 0
    ) {
      return { ok: false, reason: "INVALID_LINE" };
    }
    total += line.quantity * line.unitPriceCents;
    if (!Number.isSafeInteger(total)) {
      return { ok: false, reason: "TOTAL_OVERFLOW" };
    }
  }
  return { ok: true, totalCents: total };
}
~~~

This function merely decides the total from the supplied data. An orchestrator function can load the order, call the calculation, and save the outcome. If saving requires a version check, that condition must execute atomically at the storage layer.

### 2.2. Do Not Hide Side Effects Behind Function Names

A function named `getOrderTotal()` that secretly queries the database, calls an exchange-rate service, and writes a cache carries far more responsibilities than its name suggests. Callers struggle to predict latency, failures, I/O count, and execution order.

Make boundaries clear through names and signatures, such as `loadOrder()`, `calculateTotal(order, rates)`, and `saveQuoteIfVersionMatches(...)`. Names do not replace contracts, yet they help readers spot where I/O happens versus pure computation.

## 3. Retries Are Normal in Distributed Systems

An HTTP request crosses multiple steps: client sends, proxy forwards, server processes, database commits, server replies, and client receives. Timeouts can happen at any step.

~~~text
Client                 API                 Database
  |                      |                     |
  |------ request ------>|                     |
  |                      |------ write ------->|
  |                      |<------ commit -------|
  |       timeout        |                     |
  X                      |                     |
  |                      |                     |
  |------ retry -------->|                     |
  |                      |                     |
~~~

The client cannot conclude "timeout means the server did nothing". At least three cases exist:

1. The request never reached the server.
2. The server received it but has not committed.
3. The server committed, yet the response was lost or arrived too late.

When the client retries, the system must know whether this is **the same intent to resume** or a **new operation**. That is why idempotency matters.

## 4. Idempotency: Definition and Scope

An operation is idempotent if applying the same operation multiple times has the same effect as applying it once. For state s and operation f:

\[
f(f(s)) = f(s)
\]

Examples:

- Setting order status to `cancelled` can be idempotent: calling it again does not cancel a second time.
- Setting notification preference to `enabled = true` can be idempotent.
- Incrementing stock by 1 is not idempotent: calling twice adds 2.
- Creating a new order is normally not idempotent if each call generates a fresh ID.

**Idempotency concerns business effect**, not requiring byte-for-byte identical HTTP responses. For instance, the first cancellation might return `200` and the second `200` or `already_cancelled`; what matters is that state does not mutate further and the response contract is clear.

### 4.1. Distinguishing HTTP Methods from Business Idempotency

| Method / operation | Common semantics | Note |
|---|---|---|
| GET | Reads resource; should cause no business side effects | Internal logging/metrics may still change |
| PUT | Sets resource state to the provided representation | Typically idempotent if replacing state with identical meaning |
| DELETE | Deletes or marks resource gone | Repeating should not delete other resources; response may differ |
| POST | Performs action or creates resource | Not idempotent by default; can be designed with idempotency keys |
| PATCH | Partially modifies resource | May or may not be idempotent depending on the update |

For example, `PATCH /inventory/sku-1` with `{"available": 20}` can be idempotent if it sets the value to 20. A payload `{"increment": 1}` is not idempotent if each receipt adds one.

Never rely solely on HTTP method names to decide whether retries are safe. Read the operation's contract, its side effects, and how the server detects duplicate requests.

### 4.2. Idempotency Does Not Mean "Execute Exactly Once"

Clients may send multiple times; servers may receive multiple times; queues may redeliver messages. Systems typically aim for **at-least-once delivery** combined with idempotent handling/deduplication, rather than assuming networks guarantee single delivery.

"Exactly once" across the entire chain client → API → database → message broker → external service is a very hard promise. A transaction protects one storage boundary, yet does not create an atomic transaction across every external system. Explicitly define the guarantee scope: one request key on one API, one message ID in one consumer, or one database transaction.

## 5. Idempotency Keys for Resource Creation

For order creation, the client generates a unique **idempotency key** for a business intent and resends that same key on retries.

~~~http
POST /orders
Idempotency-Key: 7f3c9d2e-example
Content-Type: application/json

{
  "cartId": "cart-42",
  "shippingAddressId": "address-8"
}
~~~

The server stores the key along with enough info to identify the processed request. When the same key arrives again:

- If the prior request completed, return the recorded outcome per contract.
- If the request is still processing, wait, return an in-progress status, or provide a lookup mechanism.
- If the same key arrives with a different payload, reject because the key is being reused for a different intent.

### 5.1. What Should an Idempotency Record Store?

A record can contain:

| Field | Purpose |
|---|---|
| `scope` | Key scope, e.g., tenant, caller, and operation type |
| `key` | Client-supplied idempotency key |
| `request_hash` | Fingerprint of normalized payload to detect key reuse with different content |
| `status` | `processing`, `completed`, or retryable failure state per policy |
| `resource_id` | Created order/transaction ID |
| `response_snapshot` | Result to replay on retry, if required by contract |
| `created_at` / `expires_at` | Creation time and key retention policy |

Key scope must be narrow enough so two users never collide on the same key, yet stable across retries. In practice, composite keys like `(tenantId, clientId, operation, idempotencyKey)` are common. Never treat the key as an authentication or authorization mechanism.

### 5.2. Request Hashing Needs Canonicalization Rules

Do not hash raw JSON bytes directly if property order, number formatting, or irrelevant fields can vary. Define a **normalized payload** first: which fields constitute the business intent, how defaults apply, and how units and types are validated.

For example, two payloads with different key order yet identical business values should count as the same request. Conversely, changing `shippingAddressId` alters the intent and requires a new key.

Never log secrets or raw payment card data to debug hash mismatches. If payloads are stored for replay, enforce data protection and retention policies.

## 6. Handling Idempotency Safely in the Database

A common implementation stores the idempotency record and the created resource in the **same transaction**. Illustrative SQL:

~~~sql
CREATE TABLE idempotency_record (
  tenant_id VARCHAR(100) NOT NULL,
  operation VARCHAR(100) NOT NULL,
  idempotency_key VARCHAR(200) NOT NULL,
  request_hash VARCHAR(128) NOT NULL,
  status VARCHAR(20) NOT NULL,
  resource_id VARCHAR(100),
  response_json TEXT,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

Conceptual flow:

~~~text
BEGIN TRANSACTION
  |
  v
Try creating idempotency record for key
  |
  +-- key already exists?
  |      |
  |      +-- different hash -> reject KEY_REUSED
  |      |
  |      +-- already completed -> return stored result
  |      |
  |      '-- in progress -> handle per wait/status policy
  |
  '-- new key
         |
         v
     Check business conditions
         |
         v
     Create order
         |
         v
     Save resource_id + response + completed
         |
         v
     COMMIT
~~~

In real implementations, "try creating" must rely on unique constraints and database conflict handling. Never do a SELECT-then-INSERT without an atomic constraint: two concurrent requests can both pass the read check.

When the idempotency record and order live in the same database, a transaction commits or rolls back both together. If the server crashes before commit, neither exists and retries can run cleanly. If commit succeeds yet the response drops, retries see the completed record and return the stored outcome.

### 6.1. Handling Concurrent Requests with the Same Key

Two requests carrying the same key can arrive nearly simultaneously. The unique constraint lets only one request win record creation. The other must read the committed state or wait for the first transaction to finish, then:

- Return the stored response if the first request completed.
- Return an "in progress" status with retry guidance if still running.
- Reject if the payload hash does not match.

Row locking, isolation levels, and conflict behavior vary across databases. Choose a strategy verified on your target DBMS; never assume two requests run sequentially.

### 6.2. Which Errors Should Be Stored?

Not all errors follow the same policy:

- **Validation errors before accepting the operation:** may skip creating an idempotency record, or store the error per contract.
- **Deterministic business errors that cannot succeed with the same data:** may store the rejection so retries with the same key respond consistently.
- **Transient errors before commit:** transaction rolls back; retries may try again.
- **Errors after an external system already applied side effects:** never assume database rollback undoes the external system; use reconciliation or provider-side idempotency.

Keep this policy explicit so the same key never unpredictably returns an old result sometimes and runs a new operation other times.

## 7. External Side Effects and the Transactional Outbox

Suppose creating an order succeeds and then publishes a message to a broker. If the DB write commits but message sending fails, the order exists without other services knowing. If the message is sent first and the DB transaction rolls back, consumers receive an event for a nonexistent order.

A common solution is the **transactional outbox**:

~~~text
Single database transaction:
  - create Order
  - create OutboxEvent
  - finalize IdempotencyRecord
            |
            v
          COMMIT
            |
            v
Worker reads unpublished Outbox rows
            |
            v
Publish message with stable eventId
            |
            v
Mark Outbox row published
~~~

Example outbox table:

~~~sql
CREATE TABLE outbox_event (
  event_id VARCHAR(100) PRIMARY KEY,
  aggregate_id VARCHAR(100) NOT NULL,
  event_type VARCHAR(100) NOT NULL,
  payload_json TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  published_at TIMESTAMP WITH TIME ZONE
);
~~~

A worker may publish successfully and crash before updating `published_at`. On restart, it may republish the same event. Therefore, **consumers must also be idempotent**, typically using an inbox/dedup table keyed by `event_id` and updating consumer state inside the same transaction as internal side effects.

An outbox ensures events are recorded atomically alongside business state in one database transaction; it does not guarantee the broker receives a message only once. Idempotent consumers handle redeliveries without duplicating business effects.

### Do Not Call External Services Inside Long Transactions

Calling a payment API while holding a database transaction open holds locks longer, increases timeouts, and complicates rollbacks. An alternative:

1. Record a pending payment request alongside an outbox row.
2. Worker calls the provider using a stable idempotency key.
3. Receive the outcome and update state via conditional update.
4. If callbacks or messages are redelivered, handle by known payment ID / event ID.

This is a multi-step workflow with intermediate states. Define timeouts, retries, reconciliation, and compensating actions if business completion fails.

## 8. Conditional Updates: Write Only When State Still Matches

Suppose a document has a `version` field. A client reads version 7, edits it, and submits an update expecting the version is still 7.

~~~json
{
  "documentId": "doc-42",
  "expectedVersion": 7,
  "title": "Data Contract"
}
~~~

The server updates only if the current row has `version = 7`; if another writer already wrote version 8, the request is rejected to avoid overwriting newer changes.

### 8.1. Compare-and-Swap in SQL

~~~sql
UPDATE course
SET title = :new_title,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE course_id = :course_id
  AND version = :expected_version;
~~~

After executing, the application checks the affected row count:

- `1 row`: version matched and update succeeded.
- `0 rows`: record does not exist or version changed; an extra read may be needed to distinguish the two.

Compare and write occur in **one atomic statement**. Never run a SELECT for version followed by an unconditional UPDATE, because another request can modify the row in between.

### 8.2. Updates Conditioned on Business Rules

Conditional updates go beyond version numbers. Example reserving a final seat:

~~~sql
UPDATE session
SET registered_seats = registered_seats + 1
WHERE session_id = :session_id
  AND registered_seats < capacity;
~~~

Only a request that still satisfies capacity succeeds. This enforces the invariant at write time, preventing two concurrent reads seeing availability from overbooking.

For state transitions, conditions can likewise be used:

~~~sql
UPDATE order_record
SET status = 'cancelled',
    version = version + 1
WHERE order_id = :order_id
  AND status = 'pending'
  AND version = :expected_version;
~~~

Only pending orders at the expected version can be cancelled by this transition. If the order is already paid, the condition fails; the system returns a conflict or routes to a dedicated refund workflow.

## 9. ETags and HTTP Conditionals

An API can expose resource versions via **ETag**:

~~~http
GET /courses/course-42

HTTP/1.1 200 OK
ETag: "course-42-v7"
Content-Type: application/json
~~~

The client sends back the observed ETag when updating:

~~~http
PUT /courses/course-42
If-Match: "course-42-v7"
Content-Type: application/json

{
  "title": "Data Contract"
}
~~~

The server accepts only if the current representation still matches the validator in `If-Match`. Otherwise it returns `412 Precondition Failed`. If the precondition holds yet the transition violates a business rule, it can return `409 Conflict` with an appropriate domain error code.

Distinguish:

- **412 Precondition Failed:** an HTTP condition sent by the client (such as `If-Match`) no longer holds.
- **409 Conflict:** the operation conflicts with current state or business rules per API contract.
- **404 Not Found:** resource does not exist or is not visible within the caller's scope.

Not every API needs ETags; a version field inside the payload works too. ETags help when leveraging standard HTTP conditional requests without exposing internal storage layouts.

### 9.1. ETags Must Represent the Protected Version Accurately

If an ETag hashes only one field while related fields can change without changing the ETag, the server may accept an update based on a stale snapshot. ETags must reflect the **representation or state being guarded**. For aggregated data across multiple sources, explicitly define version scope and update rules.

Never treat an ETag as a secret or authorization token. Callers must still pass authentication and permission checks.

## 10. Distinguishing Errors, Conflicts, and Retries

Clients must not retry every error the same way. A basic policy table:

| Situation | Example response | Typical appropriate action |
|---|---|---|
| Syntax/validation error | `400` or `422` | Fix payload; do not retry verbatim |
| Unauthenticated / unauthorized | `401` / `403` | Handle login or permissions; do not loop retries |
| Resource not found | `404` | Verify ID or state; do not retry blindly |
| Version precondition mismatch | `412` | Reload data, merge, or ask user to resolve |
| Business conflict | `409` | Read current state and make a fresh decision |
| Rate limited | `429` | Honor `Retry-After` if present |
| Transient server failure | `502`, `503`, `504` | Bounded retry if operation is safe |
| Unknown timeout outcome | No response | Use same idempotency key or query state before creating new intent |

### Backoff and Retry Limits

Immediate continuous retries can worsen overload on an already struggling system. Typically:

- Use exponential backoff: wait times increase across attempts.
- Add random jitter so many clients do not retry in lockstep.
- Cap attempt counts, total elapsed time, and retry budgets.
- Respect `Retry-After` when provided by the server.
- Never retry validation, permission, or conflict errors as if they were network glitches.
- For non-idempotent operations, retry only with an idempotency key or equivalent safeguard.

Wait durations, attempt caps, and error codes should match system SLOs and capacity; no single set of constants fits all APIs.

## 11. API Orchestration Example: Creating a Seat Reservation

Suppose a learning session has limited capacity. The API receives reservation requests with an idempotency key. A contract can specify:

- One key within the same tenant and operation represents a single intent.
- Same key and same payload return the already-processed outcome.
- Same key with a different payload is rejected.
- Reserve a seat only if capacity remains.
- Creating the reservation and incrementing occupied seats must commit together.
- Emit notification via outbox after commit.

Conceptual orchestration flow:

~~~typescript
type ReserveRequest = Readonly<{
  sessionId: string;
  learnerId: string;
}>;

type ReserveResult =
  | Readonly<{ ok: true; reservationId: string }>
  | Readonly<{
      ok: false;
      reason: "SESSION_FULL" | "SESSION_NOT_FOUND" | "ALREADY_RESERVED";
    }>;

interface ReservationStore {
  reserveOnce(
    scope: string,
    idempotencyKey: string,
    requestHash: string,
    request: ReserveRequest
  ): Promise<ReserveResult>;
}

async function reserveSeat(
  input: unknown,
  idempotencyKey: string,
  store: ReservationStore
): Promise<ReserveResult> {
  const request = validateReserveRequest(input);
  if (!request.ok) {
    throw new Error("INVALID_REQUEST");
  }

  if (idempotencyKey.trim() === "") {
    throw new Error("IDEMPOTENCY_KEY_REQUIRED");
  }

  const requestHash = hashCanonicalRequest(request.data);
  return store.reserveOnce(
    "tenant-42:reserve-seat",
    idempotencyKey,
    requestHash,
    request.data
  );
}
~~~

`validateReserveRequest` and `hashCanonicalRequest` are illustrative helper names for validation and normalization, omitted in detail here. The critical decision lives in `store.reserveOnce`: the implementation must use transactions, unique keys, capacity-conditional updates, and outbox rows. Checking seat counts in TypeScript and writing afterward would still allow two concurrent requests to exceed capacity.

The interface signature exposes the side effect: it is an async call to the store. Payload validation can remain pure; persistence is the boundary requiring protection.

## 12. Testing Idempotency and Conditional Updates

A worthwhile test suite simulates both retries and contention:

### 12.1. Same Key, Same Payload

1. Send a reservation request with key K.
2. Resend the identical request with key K.
3. Verify only one reservation was created.
4. Both calls return the same reservation ID or contract-equivalent outcome.

### 12.2. Same Key, Different Payload

1. Send a request with key K and sessionId A.
2. Resend key K with sessionId B.
3. Verify the server rejects indicating the key was reused with a different payload.
4. No second reservation is created.

### 12.3. Two Requests Racing for the Last Seat

1. Set remaining capacity to 1.
2. Send two concurrent requests with different keys.
3. Verify at most one succeeds.
4. Occupied seats never exceed capacity.

### 12.4. Two Clients Updating the Same Version

1. Both read version 7.
2. Client A writes with `expectedVersion` 7 and succeeds, producing version 8.
3. Client B writes with `expectedVersion` 7 and fails with conflict.
4. Client B reloads, merges, or prompts the user to resolve.

### 12.5. Failure After Commit Before Response

Simulate a server commit succeeding followed by a dropped response. Retrying with the same key must return the stored outcome without repeating business side effects. This test is vital because it models the exact ambiguity timeouts create for clients.

Beyond pure unit tests, run integration tests against a real database/broker or equivalent environment to verify unique constraints, isolation, rollbacks, retries, and outbox delivery actually work.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming timeout means server did nothing | Client retries and duplicates side effects | Idempotency keys and outcome lookup |
| Generating a new key on every retry | Server treats every attempt as a new operation | Generate key once per intent, reuse across retries |
| Same key without checking payload | Key accidentally reused for a different action | Store normalized request hash |
| Checking key with SELECT then INSERT without unique constraint | Two requests both create records | Unique key and atomic conflict handling |
| Saving idempotency record in a separate transaction from resource | One commits while the other fails | Same transaction when in the same database |
| Calling external APIs before writing database | Unclear how to roll back when one fails | Outbox, workflows, and provider-side idempotency |
| Thinking outbox guarantees single publish | Worker may republish after crash | Idempotent consumers keyed by event ID |
| Reading version then writing unconditionally | Lost updates still happen | Atomic compare-and-swap in one statement/transaction |
| Using PATCH increments without idempotency | Retries increment multiple times | Conditional updates or command IDs |
| Retrying all errors | Amplifies load, repeats validation/conflict errors | Classify errors and enforce retry budgets |
| Using ETag as an access-control token | Bypasses authentication/authorization | ETags are validators only; still enforce auth |
| Reporting success prior to commit | Clients act on non-durable operations | Confirm only after commit or explicit workflow state |

## 14. Process for Designing a Data-Mutating API

**Step 1 — Identify business intent.** Does the request create, replace, transition state, increment/decrement, or record an event?

**Step 2 — List side effects.** Which databases, caches, queues, emails, payments, or external services are affected? Which component owns each side effect?

**Step 3 — Define idempotency.** What must resending the same intent return? Which side effects must never repeat? What are the key's scope and TTL?

**Step 4 — Define update conditions.** Must version match, current state match, capacity suffice, or relationship not yet exist? Where is the condition enforced atomically?

**Step 5 — Choose transaction boundaries.** Which writes must succeed/fail together? If external systems are involved, do you need an outbox, inbox, provider idempotency, or compensating workflows?

**Step 6 — Design errors and retries.** Distinguish validation, conflicts, precondition failures, rate limits, transient errors, and unknown timeouts.

**Step 7 — Test failure modes.** Simulate duplicate requests, crashes before/after commit, redelivered messages, concurrent editors, and expirations.

**Step 8 — Monitor operations.** Track retry rates, version conflicts, duplicate keys, request-hash mismatches, outbox backlog, and consumer deduplication counts; never log sensitive data.

## 15. Self-Assessment Checklist

- [ ] API signatures reveal inputs, outcomes, and key I/O dependencies.
- [ ] Pure business rules are separated from external reads/writes where appropriate.
- [ ] Which operations are idempotent and their guarantee scope are defined.
- [ ] Retries preserve the same idempotency key for the same intent.
- [ ] Same key with different payload is detected and rejected.
- [ ] Idempotency records and internal business effects share clear transaction boundaries.
- [ ] Conditional updates execute atomically via version or business predicates.
- [ ] ETag/`If-Match` are used properly; 409 and 412 have clear semantics.
- [ ] Side effects to external systems use outbox/workflows and idempotent consumers when needed.
- [ ] Retries use backoff, jitter, caps, and error classification.
- [ ] Tests cover duplicate requests, post-commit timeouts, races, and lost updates.
- [ ] Logs/metrics support reconciliation without exposing sensitive data.

## Conclusion

Reliable data APIs clarify **where side effects live, how repeated intents are handled, and what conditions permit state updates**. Separating pure calculations from I/O makes rules testable; idempotency keys stop retries from duplicating business effects; conditional updates and transactions protect data when state has changed or requests race.

For side effects spanning multiple systems, use outbox/inbox patterns, stable event IDs, idempotent consumers, and reconciliation workflows. Never assume networks deliver only once or that timeouts prove nothing happened. Design around real failure modes, test retries and concurrent writes, and only then optimize performance from measurements.
