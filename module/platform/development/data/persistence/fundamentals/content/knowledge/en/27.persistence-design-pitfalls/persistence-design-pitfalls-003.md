# Keeping a Transaction Open While Calling External Services

A Java service receives an order payment request. It opens a transaction, updates the order status to **PROCESSING**, calls the payment gateway over HTTP, and only **COMMITs** after the payment gateway responds. In testing, the HTTP call takes 100 ms so everything appears fine. When the payment service slows down to 15 seconds, the connection pool saturates, other requests block on locks, transactions time out, and the system triggers cascading retries. Worse yet: if the payment gateway already charged the card while PostgreSQL rolls back, state between the two systems can diverge.

This is a common design pitfall: **holding a database transaction open while waiting on an external operation outside the database that does not share the same commit mechanism**. Invoking HTTP, RPC, message brokers, object storage, email systems, or third parties inside a transaction does not make the external operation automatically participate in database atomicity. It typically just extends resource hold times, raises failure probability, and makes recovery harder.

This lesson belongs to the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module teaches durable data storage principles in Java: from data models, schemas, queries, and indexes to transactions, isolation, concurrency control, connection failures, data evolution, security, backups, and performance. Examples use **PostgreSQL, JDBC, Spring `@Transactional`, `TransactionTemplate`, HTTP clients, and transactional outbox**; they illustrate how to design persistence boundaries and must be adapted and tested against the real system before deployment.

## 1. Learning Objectives

After this lesson, learners can:

- Explain **transaction boundaries** and why waiting on external services extends hold times for connections, row locks, or snapshots.
- Distinguish **database atomicity** from cross-system consistency between a database and an external service; understand why local rollback cannot undo a successful HTTP side effect.
- Diagnose **pool exhaustion, lock contention, `idle in transaction`, transaction timeouts, retry storms, and uncertain commit outcomes**.
- Analyze common mistakes in using **Spring `@Transactional`**, propagation, proxies, JPA flush, and asynchronous calls.
- Design a **short transaction -> out-of-transaction external call -> short transaction** flow with state machines, idempotency, and reconciliation.
- Know when to use **transactional outbox, durable commands, inbox, Saga, or compensating actions**, along with their limitations.
- Write tests for network failures, uncertain external outcomes, mid-step crashes, concurrent updates, and timeouts against a real database.
- Build a checklist to detect and fix long-running transaction designs in Java applications.

## 2. Identifying the Anti-Pattern in Source Code

A simple yet dangerous Spring example:

~~~java
@Service
public class CheckoutService {
    private final OrderRepository orders;
    private final PaymentGateway gateway;

    public CheckoutService(
            OrderRepository orders, PaymentGateway gateway) {
        this.orders = orders;
        this.gateway = gateway;
    }

    @Transactional
    public void pay(long orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.markProcessing();

        // HTTP call sits INSIDE the method's transaction scope.
        PaymentResult result = gateway.charge(
                order.getCustomerId(), order.getAmount());

        order.markPaid(result.providerReference());
        // Spring/JPA flush and COMMIT usually occur after the method body.
    }
}
~~~

This is **anti-pattern illustrative code**, not an implementation usable in a real payment system. Types **OrderRepository, Order, PaymentGateway, PaymentResult** are hypothetical abstractions; validation, idempotency, version checks, and security steps are omitted.

Problems:

1. **`@Transactional`** opens a logical transaction around method execution, including the HTTP wait time.
2. After reading/updating `order`, JPA or JDBC may already hold a connection, database locks, or related row versions.
3. While **`gateway.charge`** is slow, the transaction remains uncommitted.
4. If the gateway already charged the card and then the JVM or COMMIT fails, **DB rollback does not make the gateway refund**.
5. If the client retries the same operation without a stable idempotency key, the payment gateway can be invoked again.

Subtlety: **when the physical connection is acquired can be lazy**, depending on Spring, Hibernate, `DataSource`, and when the first SQL runs. One must not claim every `@Transactional` method immediately holds a connection from entry. However, **once SQL has executed** inside a transaction, extending the transaction across external calls is a clear risk that must be observed directly.

## 3. Timeline Showing Why the Design Degrades

~~~text
Client      Spring service       PostgreSQL           Payment API
   |              |                  |                    |
   |-- pay() ---->|                  |                    |
   |              |-- BEGIN / SELECT>|                    |
   |              |<-- order --------|                    |
   |              |-- UPDATE ------->|                    |
   |              |                  | holds some resources
   |              |-- POST /charge ----------------------->|
   |              |                  |        slow network or API...
   |              |                  |                    |
   |              |<----------------------- charge result |
   |              |-- UPDATE ------->|                    |
   |              |-- COMMIT ------->|                    |
   |<-- 200 ------|                  |                    |
~~~

While waiting on the external service, the transaction may sit open sending no new SQL to the database. If row locks are held, other transactions may have to wait. With a connection pool, that connection may remain unreturned to other requests.

A single slow request rarely causes an outage. Trouble emerges when **many concurrent requests all hold resources while waiting**.

## 4. Types of Resources That Can Be Held Too Long

| Resource | Consequence of Long Transaction | Notes |
| --- | --- | --- |
| **JDBC connection** | Fewer free connections for other requests; pool pending grows | Depends on when connection is actually borrowed |
| **Row locks** | Other transactions' UPDATE/DELETE wait, causing contention | Not every SELECT holds a row lock |
| **Transaction/snapshot** | Can pin old row versions, impacting VACUUM/MVCC | Impact depends on isolation, queries, and DB |
| **ORM persistence context** | Managed entities and dirty-checking state live longer | Heap/GC may increase when many entities are held |
| **Timeout budget** | Transaction, request, and external call all burn the deadline | Different timeouts carry different semantics |
| **Transaction log/WAL pressure** | Writes and commits may be affected under high concurrency | Long transactions do not always generate more WAL, yet complicate lifecycles |
| **Connection pool capacity** | Unrelated requests may fail acquiring connections | Measure active, idle, pending, and usage |
| **Operational recovery** | Hard to decide retries if local/remote states diverge | Requires state machine and reconciliation |

**A transaction can still cause problems even without many locks.** For example, reading data then waiting on an external service can hold connections, snapshots, or cause pool pressure. Conversely, a fast HTTP call outside any transaction does not inherently cause contention; root causes must be measured, not guessed from API names.

## 5. Estimating Connection Pool Pressure

By approximation from Little's Law:

~~~text
Concurrent active operations ≈ throughput × duration per operation

Example:
  40 requests/sec × 2 sec per transaction = roughly 80 concurrent transactions
~~~

If each transaction holds a DB connection for nearly that entire duration, connection demand vastly exceeds a 20-connection pool. Requests queue waiting on the pool, adding latency and potentially triggering timeouts/retries. This is a **steady-state capacity estimate**, not an exact formula for burst loads.

Comparing two hypothetical designs:

| Design | Connection Hold Time per Request | Average Demand at 40 Requests/Sec |
| --- | ---: | ---: |
| Hold transaction across slow HTTP | 2 seconds | ~80 concurrent connections |
| Hold connection only for two short DB segments | 40 ms total | ~1.6 busy connections on average |

The second number **does not mean pool size 2 is enough**: burst traffic, commit latency, DB capacity, and other workers still matter. What it illustrates is that **moving network wait times outside transactions drastically shifts resource demand**.

Do not treat increasing pool size as a universal cure. PostgreSQL also has session, CPU, I/O, and lock-contention limits; adding connections can shift the bottleneck from the JVM to the DB.

## 6. Database Atomicity Does Not Extend to HTTP

A PostgreSQL transaction only guarantees that changes **within the database's transaction scope** commit or roll back per its mechanics. It has no awareness of whether:

- The payment gateway transferred funds.
- The email service dispatched the email.
- An object was uploaded to object storage.
- A message broker accepted and delivered a message.
- A partner's HTTP API applied an update.

Example:

~~~text
BEGIN DB
  UPDATE orders SET status='PROCESSING'
  HTTP POST /charge  --> Provider executes payment SUCCEEDED
  UPDATE orders SET status='PAID'
  COMMIT DB          --> fails, DB ROLLBACK

Outcome:
  Provider: funds collected.
  PostgreSQL: order not marked PAID.
~~~

Moving the HTTP call before COMMIT **does not make it a transaction member**. A database ROLLBACK has no authority to undo external operations unless the system built a separate coordination/compensation protocol.

**Using `@Transactional` alone does not create a distributed transaction.** Truly coordinating multiple resources requires different mechanisms with their own constraints; for most HTTP APIs, a standard two-phase commit (2PC) protocol is not provided.

## 7. Failure Matrix: Where Can the System Stop?

| Failure Timing | Local Database | External Service | Risk |
| --- | --- | --- | --- |
| Before HTTP call | Can roll back | Not called | Easy local recovery |
| HTTP did not arrive, timeout | Incomplete | May not have received | Client struggles to conclude reliably from timeout |
| Provider processed, response lost | Local outcome unknown | **May have succeeded** | Retry can duplicate impact |
| Provider succeeded, DB COMMIT failed | DB rolled back or unknown | External effect applied | State divergence |
| DB COMMIT succeeded, HTTP response to client lost | DB committed | May have processed | Client retries even though business operation completed |
| JVM crashes between steps | Depends on commit point | Depends on API call point | Needs durable state to resume/reconcile |
| Provider explicitly declines | Can record FAILED status | Not executed | Handled if error classified accurately |

A timeout does not prove the external system **failed**. When an HTTP client loses connectivity after sending a request, the remote server may still process and commit the effect. Similarly, a JDBC timeout right at COMMIT can leave an **uncertain local outcome**.

In a sound design, there must be an **UNKNOWN/PENDING_RECONCILIATION** state or a status-query mechanism by known key, instead of always recording **FAILED** and sending a fresh request.

## 8. Adding Timeouts Does Not Fix the Wrong Transaction Boundary

Adding timeouts to an HTTP client is necessary:

~~~text
connect timeout: time to establish connection
read/response timeout: time waiting for data or response
request deadline: total operation time limit from caller perspective
DB statement timeout: SQL statement limit on database
transaction timeout: transaction execution limit per framework/DB
pool acquisition timeout: wait limit to borrow a connection
~~~

However, timeouts only **cap waiting time**; they do not roll back remote work, shorten the transaction optimally if HTTP remains inside it, nor guarantee a statement stopped short of completion.

An unsafe design often has settings like:

~~~text
HTTP timeout = 30 s
Transaction timeout = 10 s
Connection pool timeout = 2 s
~~~

When HTTP takes 20 seconds, the transaction may be marked rollback-only or canceled by the DB before the remote responds; the remote may still finish. **Setting every timeout to 30 seconds does not solve state divergence.** You must change transaction boundaries and reconciliation rules.

Do not rely on **`Thread.interrupt`**, request cancellation, or socket closure as a mechanism to undo a remote operation already processed.

## 9. Foundational Solution: Short Transactions, External Work Outside Transactions

For many business flows, you can split:

~~~text
PHASE A - short transaction
  validate request
  write PENDING state + stable request_id
  COMMIT

PHASE B - outside DB transaction
  call HTTP provider with idempotency key
  receive result or record uncertain state

PHASE C - short transaction
  verify current state/version
  conditionally update SUCCEEDED/FAILED/UNKNOWN
  write outbox event if needed
  COMMIT
~~~

Benefits:

- Does not hold row locks or DB connections just to wait on remote calls.
- Each local step uses a small transaction, easy to observe and retry within proper scope.
- Leaves a **durable trail** to resume upon JVM crash.
- Allows applying deadlines/backpressure and capping in-flight provider calls.

However, there is an important limitation: between **PHASE A** and **PHASE C**, DB data sits in an **unfinished state**. Applications and UIs must **accept eventual consistency** or explicit intermediate states; do not return final success before an outcome exists.

If the process can crash after PHASE A before PHASE B starts, simply calling HTTP inline on the request path **does not guarantee the task executes**. You need **durable work/outbox + workers** or a recovery job scanning PENDING items.

## 10. Do Not Move HTTP Outside and Forget Concurrency

A naive fix:

~~~java
// T1: read order, commit.
OrderSnapshot snapshot = orderService.load(orderId);

// Call external system, may take seconds.
PaymentResult result = gateway.charge(snapshot.amount());

// T2: write back status.
orderService.markPaid(orderId, result.reference());
~~~

If in between someone **cancels the order**, changes the amount, or another worker already paid, T2 can write **PAID** over a no-longer-valid state.

Therefore you must define:

1. **Which data is frozen** before the external call: amount, currency, merchant, order version?
2. Who is permitted to mutate the order while in `PROCESSING`?
3. Is there a unique **request ID and payment attempt** guarding against two callers?
4. Does the final update include **`WHERE state = expected_state`** or **`WHERE version = expected_version`**?
5. If state already changed, how will the remote outcome be **reconciled or compensated**?
6. If the response is lost, who is authorized to call the provider query API to determine the outcome?

**Short transactions are a necessary condition for resource safety, not sufficient for cross-system correctness.**

## 11. State Machine as a Contract Between Two Systems

Example payment attempt lifecycle:

~~~text
                  +---------+
                  | PENDING |
                  +----+----+
                       |
                       v
                 +-----------+
                 | IN_FLIGHT |
                 +-----+-----+
                       |
            +----------+-----------+
            |          |           |
            v          v           v
       +---------+ +--------+ +----------+
       |SUCCEEDED| | FAILED | | UNKNOWN  |
       +---------+ +--------+ +-----+----+
                                     |
                              reconciliation
                                     |
                              +------+-------+
                              |              |
                              v              v
                         SUCCEEDED         FAILED
~~~

State **UNKNOWN** means **insufficient evidence to conclude**, not certainty that the provider never executed. If the provider acknowledged **accepting the request yet has not finished processing** (e.g. HTTP 202), a separate **PENDING_PROVIDER** branch from `IN_FLIGHT` can wait for callbacks/polling to transition to a terminal state. State names may differ in real systems; what matters is **defining transitions**, permitted effects, and recovery rules.

Key invariants:

- Each **(tenant_id, request_id)** represents one payment intent with a controlled payload.
- One charge attempt uses a **stable provider idempotency key** bound to the payment attempt.
- **SUCCEEDED** is written only when matching provider confirmation evidence exists.
- **FAILED** is used only for definitive failures per the provider contract; ambiguous timeouts do not suffice.
- A payment attempt already `SUCCEEDED` must not revert to `PENDING`/`FAILED` because of a late retry.
- Emitting **`PaymentSucceeded`** and recording local state happen atomically in the DB via outbox when business rules require it.

The design must also cover policies for **timeouts, expiry, cancellation, and refunds/compensation**. A `PROCESSING` state must never turn into an infinitely stuck state nobody monitors.

## 12. PostgreSQL Example: Persisting Intent and Durable State

Illustrative schema:

~~~sql
CREATE TABLE payment_attempts (
    attempt_id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    request_id TEXT NOT NULL,
    provider_idempotency_key TEXT NOT NULL UNIQUE,
    payload_fingerprint TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN (
            'PENDING', 'IN_FLIGHT', 'PENDING_PROVIDER',
            'SUCCEEDED', 'FAILED', 'UNKNOWN'
        )
    ),
    provider_reference TEXT,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, request_id)
);

CREATE INDEX idx_payment_attempts_recovery
ON payment_attempts(state, updated_at);
~~~

This schema omits full foreign keys, ownership, partial indexes, outbox, sensitive data handling, and retention policies. It assumes **amount_minor** uses the currency's smallest unit (e.g., cents); never use floating-point numbers to represent money when precision is required.

In the initialization transaction:

~~~sql
INSERT INTO payment_attempts (
    attempt_id, tenant_id, order_id, request_id,
    provider_idempotency_key, payload_fingerprint,
    amount_minor, currency, state
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
ON CONFLICT (tenant_id, request_id) DO NOTHING;
~~~

If INSERT is skipped due to duplicate request ID, the service must **read the existing record and compare `payload_fingerprint`, tenant, and outcome**, never blindly returning success for a different payload. **`provider_idempotency_key`** must be generated stably per attempt and satisfy provider API limits.

## 13. Claiming Work With Short Transactions

If multiple workers process `PENDING` rows, avoid having all of them call the provider simultaneously from reading the same row. One approach is **claiming** via conditional update:

~~~sql
UPDATE payment_attempts
SET state = 'IN_FLIGHT',
    version = version + 1,
    updated_at = now()
WHERE attempt_id = ?
  AND state = 'PENDING'
RETURNING attempt_id, tenant_id, order_id,
          provider_idempotency_key, amount_minor, currency, version;
~~~

If one row is returned, the worker succeeded in claiming; if none, the attempt is already in another state or nonexistent. The UPDATE is **COMMITted before the HTTP call**.

However, a one-time claim **does not solve crashes after claim**. The system needs **leases or recovery mechanisms**:

- Store **owner/lease_until/claim_token** when multiple workers or long processing exist.
- A job scanning overdue `IN_FLIGHT` attempts to move them to `UNKNOWN` for reconciliation, or reclaim per rules.
- Use a **fencing token/version** when writing results back to DB so a stale worker cannot overwrite newer state.
- The provider must support **idempotency or query by request key** to retry safely when an old attempt might already have been processed.

**Lease expiration does not mean the remote call stopped.** The old worker may still be on the network or the provider may be processing; thus local claims control local concurrency, while remote idempotency helps prevent duplicate external effects.

## 14. Conditional Result Recording to Prevent Stale Completion

A worker that called the provider successfully must record the outcome matching the appropriate **attempt_id, state, and version/claim token**:

~~~sql
UPDATE payment_attempts
SET state = 'SUCCEEDED',
    provider_reference = ?,
    version = version + 1,
    updated_at = now()
WHERE attempt_id = ?
  AND state IN ('IN_FLIGHT', 'PENDING_PROVIDER', 'UNKNOWN')
  AND version = ?;
~~~

If **`rows_updated = 0`**, do not silently treat as success. Read the latest state and inspect:

- Did another worker already succeed on the attempt with the **same provider reference**?
- Was the attempt canceled/version-bumped while the provider actually collected funds?
- Is a refund/compensation or manual handling needed?

Note: this example uses `version` to guard against stale updates, whereas a production implementation using leases/fencing tokens must specify exactly **which token is accepted when `state=UNKNOWN`**. Do not casually allow any incoming provider callback to mutate any version.

Notably, an HTTP **200** response does not always mean payment completed if the provider merely meant **accepted/processing**. Read the **external API's exact semantics** and update state accordingly.

## 15. Java Spring: Separating Orchestration From Local Transactions

A controllable structure:

~~~text
CheckoutOrchestrator (not @Transactional)
  |
  +-- PaymentAttemptService.createOrLoad(...)   @Transactional
  |       -> persist PENDING, COMMIT
  |
  +-- PaymentGateway.charge(...)                outside DB transaction
  |
  +-- PaymentAttemptService.complete(...)       @Transactional
          -> update state + outbox, COMMIT
~~~

Java skeleton example:

~~~java
import org.springframework.stereotype.Service;

@Service
public final class CheckoutOrchestrator {
    private final PaymentAttemptService attempts;
    private final PaymentGateway gateway;

    public CheckoutOrchestrator(
            PaymentAttemptService attempts, PaymentGateway gateway) {
        this.attempts = attempts;
        this.gateway = gateway;
    }

    // Do not mark orchestration with @Transactional.
    public CheckoutResult charge(CheckoutCommand command) {
        AttemptView attempt = attempts.createOrLoad(command);

        // Only the caller holding the attempt claim proceeds.
        if (!attempt.claimedByThisExecution()) {
            return CheckoutResult.pending(attempt.attemptId());
        }

        try {
            ProviderOutcome outcome = gateway.charge(
                    attempt.providerIdempotencyKey(),
                    attempt.amountMinor(),
                    attempt.currency());
            return attempts.complete(attempt, outcome);
        } catch (ProviderDefinitiveRejection ex) {
            return attempts.recordDefinitiveFailure(attempt, ex.code());
        } catch (ProviderAmbiguousFailure ex) {
            return attempts.markUnknown(attempt);
        }
    }
}
~~~

**This is architectural pseudocode**, not a standalone compilable class. **`CheckoutCommand`, `AttemptView`, `ProviderOutcome`, `CheckoutResult`, `PaymentAttemptService`**, and the exceptions are application-defined; this class does not yet handle every error arising from the DB, timeouts, or concurrent callbacks. **Exceptions must be classified per provider documentation**, rather than catching every `IOException` as a terminal failure.

Key design points:

- The orchestrator **does not open a transaction around the gateway call**.
- Each local method must **commit before returning** or before orchestration continues (via Spring proxy/`TransactionTemplate` properly).
- The **provider idempotency key** comes from the persisted attempt, not freshly generated on each retry.
- If **`attempts.complete`** fails after provider success, **reconciliation** must finalize local state later.
- Catch exceptions separately around the remote call; never accidentally convert a DB error during `complete` into provider `FAILED`.

## 16. Spring Proxies and Self-Invocation Can Break Transaction Separation

Incorrect example:

~~~java
@Service
public class CheckoutService {
    @Transactional
    public void createPending(...) {
        // writes PENDING
    }

    public void charge(...) {
        this.createPending(...);
        gateway.call(...);
    }
}
~~~

With **Spring proxy-based transaction management**, calling **`this.createPending(...)`** on the same instance can bypass the proxy's transaction advice. Annotating a method with **`@Transactional`** is not enough to guarantee a new transaction was created.

Conversely, placing **`@Transactional`** on public method `charge()` and calling an inner non-transactional private helper does not make the HTTP call escape the already-open outer transaction.

Practices:

1. Place short-transaction methods on a **separate bean/service**, invoked properly through the Spring proxy.
2. Or use **`TransactionTemplate`** to define explicit transaction boundaries.
3. Verify the corresponding transaction manager and `DataSource`; multiple databases may require distinct transaction managers.
4. Write integration tests proving **PENDING committed before the HTTP call began**.
5. Do not assume **`@Transactional(propagation=NOT_SUPPORTED)`** on an inner method will always work if self-invocation bypasses the proxy.

## 17. `TransactionTemplate` Example With Two Explicit Transactions

If proxy boundaries are hard to reason about, an orchestrator can explicitly separate:

~~~java
import org.springframework.transaction.support.TransactionTemplate;

public final class OrderPaymentFlow {
    private final TransactionTemplate tx;
    private final PaymentStore store;
    private final PaymentGateway gateway;

    public OrderPaymentFlow(
            TransactionTemplate tx,
            PaymentStore store,
            PaymentGateway gateway) {
        this.tx = tx;
        this.store = store;
        this.gateway = gateway;
    }

    public PaymentOutcome execute(PaymentRequest request) {
        // Transaction A commits before calling provider.
        PaymentAttempt attempt = tx.execute(status ->
                store.createOrClaim(request));

        if (attempt == null || !attempt.claimed()) {
            return PaymentOutcome.pending();
        }

        ProviderResult remote;
        try {
            // No DB transaction from TransactionTemplate on this line
            // provided caller holds no other outer transaction.
            remote = gateway.charge(
                    attempt.providerKey(), attempt.amountMinor());
        } catch (ProviderOutcomeUnknownException ex) {
            tx.executeWithoutResult(status ->
                    store.markUnknownIfOwned(attempt));
            return PaymentOutcome.pending();
        }

        // Transaction B: update result with version/claim check.
        return tx.execute(status ->
                store.completeIfOwned(attempt, remote));
    }
}
~~~

**Illustrative pseudocode:** Types and `PaymentStore` must be implemented per schema/state machine; they are not built-in Spring APIs. In real code, transaction manager, propagation, and rollback rules must be verified; **if the caller already opened an outer transaction, `TransactionTemplate` with default `REQUIRED` can join that transaction**, keeping HTTP inside the caller's large transaction.

For boundaries A and B to be truly independent, there must be a **clear contract of no outer transaction** or intentionally chosen propagation/architecture. Using **`REQUIRES_NEW`** can split out a new transaction but carries connection trade-offs, and is no cure when the outer transaction remains open while waiting.

## 18. Why `REQUIRES_NEW` Does Not Automatically Fix the Anti-Pattern

Suppose:

~~~java
@Transactional
public void checkout(...) {
    orderService.savePendingInNewTransaction(...); // REQUIRES_NEW
    gateway.charge(...);                            // still inside outer tx
}
~~~

**`REQUIRES_NEW`** creates an independent transaction for the inner call if the interceptor actually triggers, yet the **outer transaction still exists** around the entire `checkout` method. In some setups, the outer transaction already holds a connection/resources; when the inner transaction runs, the outer suspends and the inner may need an extra connection. Under high concurrency, **pool contention can become even worse**.

Do not sprinkle `REQUIRES_NEW` everywhere to force early commits. Examine the architecture:

- Should the orchestration method open a transaction at all?
- Before external calls, which transactions have committed?
- Are outer transaction resources still being held?
- Must local changes commit atomically together?
- If the inner commits and the outer rolls back, does the system remain consistent?

**Propagation is a boundary-implementation tool**, not a substitute for business consistency decisions.

## 19. Transactional Outbox: Persisting Intent and Delivering Work Durably

For external actions that can run **asynchronously**, transactional outbox closes the gap of **local data committed yet process crashes before sending the message**.

~~~text
Java API
   |
   +-- BEGIN DB
   |     INSERT payment_attempts(..., PENDING)
   |     INSERT outbox_events(type='PAYMENT_REQUESTED', ...)
   |   COMMIT
   |
   +-- HTTP 202 Accepted / PENDING state

Outbox dispatcher (after commit)
   |
   +-- claim an event in a short transaction
   +-- COMMIT claim
   +-- send message / call provider outside transaction
   +-- conditionally write dispatch/attempt state

Consumer / worker
   |
   +-- call provider with idempotency key
   +-- save result + outbox PaymentSucceeded in a short transaction
~~~

Benefits:

- **Intent and outbox event commit atomically in the same database transaction**.
- Crashing immediately after COMMIT does not lose intent because the dispatcher can read it back.
- API requests do not hold connections while the provider is slow.
- Enables throttling concurrency, retries, dead-lettering, and backlog observability.

**Outbox alone does not guarantee exactly-once delivery.** An event may be sent and then the dispatcher crashes before marking it sent; upon restart, the event is sent again. Consumers/providers must handle duplicates via **event ID, request key, inbox/unique constraint, or idempotency**.

### 19.1. Minimal Outbox Schema

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL DEFAULT 'READY',
    claim_token UUID,
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT outbox_state_check CHECK (
        state IN ('READY', 'CLAIMED', 'SENT')
    )
);

CREATE INDEX idx_outbox_ready
ON outbox_events(state, available_at);
~~~

This is an example schema, not production-complete: it needs failure states, attempt counts, lease expiration, retention, cleanup policies, version/sequence, and payload security. **`event_id`** must stay stable across retries; payloads should not store more sensitive data than necessary.

Writing payment attempt and outbox event in the same transaction:

~~~sql
BEGIN;

-- INSERT payment_attempts(...) VALUES (...);
-- INSERT outbox_events(event_id, aggregate_id, event_type, payload)
-- VALUES (?, ?, 'PAYMENT_REQUESTED', CAST(? AS jsonb));

COMMIT;
~~~

The snippet uses comments for the `INSERT` statements since parameter lists depend on actual schema and implementation; do not treat it as a standalone runnable script.

## 20. Avoid Holding Transactions While the Publisher Calls a Broker/Provider

An outbox implementation mistake:

~~~text
BEGIN DB
SELECT ... FROM outbox_events FOR UPDATE SKIP LOCKED
HTTP POST /provider            <-- still holding row lock and transaction
UPDATE outbox_events SET sent=true
COMMIT
~~~

This merely moves the anti-pattern into the worker. Even with **`SKIP LOCKED`**, the worker holds a transaction across HTTP, and other workers cannot process/reconcile the locked row until it finishes.

A better approach:

~~~text
Short Transaction A:
  SELECT/UPDATE event to CLAIMED with owner, lease_until, token
  COMMIT

Outside transaction:
  Publish/call provider

Short Transaction B:
  Mark SENT or UNKNOWN using claim_token/version
  COMMIT
~~~

This is an **at-least-once** pattern. If a crash happens after publishing and before Transaction B, the worker may republish. Therefore, downstream idempotency is a design requirement, not an optional optimization.

In PostgreSQL, **`FOR UPDATE SKIP LOCKED`** helps multiple workers claim outbox rows in a short transaction, yet does not solve expired claims, stale running workers, network faults, or event ordering guarantees. Version/fencing and duplicate handling remain necessary.

## 21. Does `AFTER_COMMIT` Transactional Event Listener Replace Outbox?

Spring supports post-commit event handling, such as:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onPaymentRequested(PaymentRequested event) {
    gateway.send(event);
}
~~~

This helps avoid calling the external service **before the local transaction commits**, yet has limitations:

- **If the JVM dies after DB commit but before the callback runs**, the event may never be emitted.
- If the callback fails, there is no durable record automatically available for retry.
- If the callback runs synchronously, the request can still wait on network after commit and hit HTTP-layer timeouts, even though the DB connection/transaction ended or is cleaning up.
- If the callback needs to write more data, you must know what state transaction resources are in at that moment and pick an appropriate new transaction; do not assume SQL inside the callback will auto-commit cleanly.

**`AFTER_COMMIT` does not equal durable delivery.** When post-commit work delivery must be reliable, a transactional outbox or equivalent durable work mechanism is more appropriate.

## 22. Saga: Multiple Steps Outside the Database and Compensating Actions

A use case may consist of multiple actions:

~~~text
1. Reserve inventory
2. Authorize payment
3. Create shipment
4. Capture payment
5. Mark order completed
~~~

The whole flow cannot be wrapped in a single PostgreSQL transaction if each step calls a different service. A **Saga** splits the use case into **local transactions** and orchestrated external steps, with **compensating actions** when continuing is impossible.

Examples:

| Completed Step | Subsequent Step Fails | Potential Compensating Action Needed |
| --- | --- | --- |
| Inventory reserved | Payment declined | Release reservation |
| Payment authorized | Shipment creation fails | Void authorization if provider supports |
| Payment captured | Cannot deliver | Refund per policy, possibly requiring manual handling |
| Email request emitted | Order canceled later | Send corrective notice; cannot recall an already-read email |

**Compensation is not an atomic ROLLBACK.** Refunds can incur fees, fail, or settle hours later; sent emails cannot be unsent. Therefore Sagas require:

- A state machine with explicit intermediate states.
- Idempotency for every step and every compensation.
- Durable records of progress/attempts/retries.
- Deadlines, backoff, manual escalation, and audit trails.
- Rules preventing advancing a step when business preconditions have changed.

Good designs generally strive to **defer irreversible effects** until preconditions are met—for instance, authorizing before capturing when provider and business rules permit.

## 23. Why Not Default to Distributed Transactions / 2PC?

**Two-phase commit (2PC)** can coordinate certain resources supporting the commit protocol, yet not every external service supports XA or prepare/commit/rollback under a transaction coordinator.

Even when available:

- Coordinators, participants, and logging require complex operations.
- Distributed transactions can hold locks/resources for extended durations.
- On coordinator or network failure, state resolution can be slow.
- Prolonged outages can cause blocking and reduce availability.
- Effects such as **sending emails** or **transferring funds via a non-XA HTTP API** cannot be turned into 2PC participants via annotations.

Do not conclude 2PC is always wrong; it can fit certain supported environments and resources. However, for **third-party HTTP APIs**, practical solutions are typically **idempotency, durable workflows, outbox/inbox, Sagas, and reconciliation**.

## 24. PostgreSQL: Signs Transactions Are Being Held Open

Inspect session states:

~~~sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       clock_timestamp() - xact_start AS transaction_age,
       clock_timestamp() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Seeing **`state = 'idle in transaction'`** with a large `transaction_age` indicates a connection has an open transaction currently executing no SQL. This is a warning sign to investigate; it can appear when the app is waiting on HTTP, running long computations, hung, or mismanaging transactions.

However:

- **Not every `idle in transaction` session is caused by HTTP.** Correlate with traces/logs and Java state.
- Connections that have not started a physical transaction or borrowed a connection need not appear as active sessions in the DB.
- Visibility into other sessions' activity depends on roles and DB policies.
- Output is a **point-in-time snapshot**, not a full history.
- An **`active`** transaction waiting on **`Lock`** can also reflect contention caused by another transaction holding locks too long.

Inspect blockers:

~~~sql
SELECT a.pid AS waiting_pid,
       pg_blocking_pids(a.pid) AS blocking_pids,
       a.wait_event_type,
       a.wait_event,
       clock_timestamp() - a.query_start AS waiting_age
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.wait_event_type = 'Lock';
~~~

Do not automatically terminate a PID just because `transaction_age` is high; assess impact, permissions, and incident procedures first.

## 25. Metrics and Tracing to Confirm Root Cause

A useful dashboard combines:

| Component | Metrics or Signals | Question |
| --- | --- | --- |
| **HTTP/API** | p95/p99 latency, timeouts, 5xx, in-flight requests | Did slowdown coincide with traffic/errors? |
| **Remote provider** | latency, success/decline/unknown, rate limits | How large is external wait time? |
| **HikariCP** | active, idle, pending, acquisition latency, usage | Which requests hold the pool and for how long? |
| **PostgreSQL** | transaction age, `idle in transaction`, blockers, waits | Are locks/snapshots held too long? |
| **Transactions** | commit/rollback counts, duration, timeouts | Do transactions span HTTP calls? |
| **Outbox/workers** | backlog, age, claims, retries, unknown states | Are PENDING jobs being stranded? |
| **Idempotency** | duplicates detected, fingerprint mismatches | Are retries causing duplicate effects or business errors? |
| **JVM** | active threads, queue depth, GC, memory | Are network-blocked threads exhausting resources? |

An ideal trace:

~~~text
POST /checkout                          1800 ms
  |
  +-- transaction createPending          35 ms
  +-- HTTP payment-provider            1610 ms
  +-- transaction complete               55 ms
  +-- other                              ...
~~~

The old design might look like:

~~~text
POST /checkout                          1800 ms
  |
  +-- transaction checkout             1770 ms
       +-- UPDATE order                 20 ms
       +-- HTTP payment-provider      1610 ms
       +-- COMMIT                       55 ms
~~~

At the same HTTP latency, the new design can hold connections/locks vastly shorter. **Seeing an HTTP span inside a transaction span does not prove row locks are held**; inspect actual SQL and transaction behavior.

## 26. Timeouts, Retries, and Circuit Breakers Must Tie to the State Machine

When a provider is slow or unavailable, the application can apply:

- **Connect/read/overall deadlines** aligned with provider SLAs.
- **Circuit breakers** to limit sending new requests when the provider is failing.
- **Rate limiting/bulkheads** so one external dependency cannot exhaust all worker threads.
- **Bounded retries + exponential backoff + jitter** for retryable errors.
- **Fixed idempotency keys** and query-status policies before repeating impactful operations.
- **UNKNOWN/PENDING** plus reconciliation jobs when remote execution is uncertain.

A decision table:

| Provider Outcome | What Can Be Concluded? | Typically Appropriate Action |
| --- | --- | --- |
| Definitive success confirmation | Provider accepted effect per contract | Write `SUCCEEDED` in a short transaction |
| Definitive final rejection | Not executed per verified contract | Write `FAILED`, optionally notify customer |
| Timeout/disconnect after send | **Unknown** whether executed | Write `UNKNOWN`, query/reconcile by key |
| HTTP 202/processing | Received, not guaranteed finished | Write `PENDING_PROVIDER`, track via callback/query |
| Rate limit/503 | Possibly temporary | Backoff per `Retry-After`/provider policy |
| Local DB fails to update after remote success | Provider may have succeeded | Recovery job reconciles and writes local state |

**A circuit breaker does not cancel a remote transaction already started.** Likewise, a Java-side timeout does not reliably stop work already running at the provider. All retries must respect the state machine and actual API contract.

## 27. Exception Case: Calling Externally to Decide What to Write

Sometimes an application must fetch external data to decide how to update the database—for example:

- Looking up valid exchange or tax rates.
- Checking anti-fraud rules.
- Validating a shipping address.
- Fetching inventory info from another system.

That does not mean you must hold a DB transaction open during the external call. A generally sound path:

~~~text
1. Read required inputs or capture a short snapshot/version.
2. Call external system outside any transaction.
3. Start a new DB transaction.
4. Re-check whether data changed (version/state/preconditions).
5. Conditionally write the result and COMMIT.
~~~

If external responses expire, **store version/time/fingerprint** and validate upon use. This is a **time-of-check vs. time-of-use** problem: data can change between external validation and local write. When strong consistency is mandatory, adjust the business model (reservations/leases/coordination) instead of trying to lock the world with a long DB transaction.

## 28. Commonly Overlooked Cases in Java

### 28.1. Sending Emails Inside `@Transactional`

~~~java
@Transactional
public void register(...) {
    users.save(...);
    emailSender.sendWelcome(...); // wrong boundary
}
~~~

If the email goes out and the user transaction rolls back, the user receives a welcome email for a nonexistent account. Fix: save **user + email outbox event** in the same transaction; a post-commit worker sends the email, handling duplicates per event ID and provider capabilities.

### 28.2. Uploading to File/Object Storage

~~~text
BEGIN DB -> INSERT metadata -> upload file to object storage -> COMMIT
~~~

If the upload succeeds and COMMIT fails, an **orphan object** may remain. If DB COMMIT happens before upload, metadata can point to a nonexistent file. Use **`UPLOADING/READY`** states, temporary object keys, finalization, and cleanup/reconciliation; object storage does not automatically roll back with PostgreSQL.

### 28.3. Calling a Broker Directly

~~~text
BEGIN -> INSERT order -> publish Kafka/RabbitMQ -> COMMIT
~~~

Messages can reach consumers while the order is still uncommitted, or the DB rolls back after publishing. Use an outbox when messages must represent only committed data and require durable retries.

### 28.4. Open Session in View and Lazy Loading

Some JPA **Open Session/EntityManager in View** setups keep the persistence context open for the entire HTTP request. This **does not mean a single DB transaction spans the entire request**, yet lazy loading outside the service boundary can trigger extra queries, hold/acquire connections, or obscure data boundaries. Distinguish session scope from transaction scope; toggling this setting alone does not fix calling providers inside `@Transactional`.

### 28.5. Streaming and Very Large Exports

A streaming query may require an open transaction/cursor to read in batches. Calling HTTP per record inside that loop can hold connections/transactions open for hours. Consider **keyset pagination, checkpoints, out-of-transaction batch enrichment**, and ensure data consistency across pages.

### 28.6. Reactive or Async Code

With reactive transactions, boundaries may attach to the **reactive context** rather than thread-local like traditional JDBC. Do not assume `@Transactional` in reactive code behaves identically to imperative JDBC, or that spawning a **`CompletableFuture`** inside a `@Transactional` method automatically carries the transaction to worker threads. Verify the actual framework, transaction manager, and pipeline.

## 29. Distinguishing Read-Only Transactions From Write Transactions

Just because no writes occur does not make holding a transaction across HTTP harmless:

~~~text
BEGIN READ ONLY
SELECT a set of rows
Slow HTTP call
COMMIT
~~~

Even without holding write row locks, read-only transactions can still hold **connections, snapshots, or transaction state**; depending on isolation and queries, they can contribute to long-running MVCC snapshots. Especially with open cursors or `REPEATABLE READ`, examine the costs.

However, do not claim every read-only transaction holds a snapshot until the end across all DBs/drivers. Verify **transaction isolation, when snapshots are established, connection acquisition, and PostgreSQL wait/transaction state**.

Usually the solution is reading just enough data and ending the transaction, calling the external service, and then **re-checking preconditions** if external results must drive a write based on earlier data.

## 30. Concurrency and Failure-Injection Testing

Do not write only happy-path tests where the provider replies in 10 ms. A matrix:

| Scenario | How to Simulate in Tests | Invariant to Verify |
| --- | --- | --- |
| Fast provider response | Fake server returns success | Local `SUCCEEDED`, one payment attempt |
| 10-second slow provider | Fake server blocks response on latch | No transaction/row locks held while waiting |
| Timeout after provider accepted request | Fake server records request then drops connection | Attempt `UNKNOWN`; retry does not double-charge |
| JVM crash after PENDING commit | Stop worker before publish/external call | Durable work can resume |
| JVM crash after provider success before local update | Skip completion step | Reconciliation updates accurately from provider |
| Two workers claim same attempt | Start simultaneously via barrier | Only one valid claim at a time |
| Lease expires, stale worker returns | Worker A slow, B reclaims | Stale completion rejected by version/fencing |
| Provider returns 202 processing | Return async outcome | Not marked `SUCCEEDED` before confirmation |
| DB COMMIT response lost | Connection fault injection | Operation not repeated under new key |
| Outbox publish then crash | Skip marking delivered | Redeliverable; consumer is idempotent |
| Provider definitively rejects | Fake returns valid rejection | `FAILED` and no infinite auto-retry |
| Small connection pool under load | Restrict pool in integration test | New design lowers pending and keeps transactions short |

For concurrency tests, use **two independent connections/transactions**, **`CountDownLatch`/`CyclicBarrier` with timeouts**, and real PostgreSQL or compatible Testcontainers. Avoid **`Thread.sleep()`** to guess schedules; it breeds flaky tests.

Never run destructive fault injection on production. Tests must use synthetic data, sandbox/fake payment gateways, and isolated environments.

## 31. Test Example Proving No Transaction Is Held Across HTTP

A test can be structured as:

~~~text
Worker A:
  call checkout()
  phase A: write PENDING and COMMIT
  HTTP fake provider: block on latch, hold response

Test thread B:
  open separate transaction
  SELECT/UPDATE test row per appropriate rules
  verify connection acquisition and operation progress
  observe DB has no transaction from A holding locks from phase A

Coordinator:
  release provider latch
  await worker A completion
  verify state and idempotency
~~~

Before concluding, separate two facts:

1. **No DB transaction from request A remains open while the provider is blocked**.
2. **An independent task B can still proceed**.

Fact (2) alone does not prove (1): under `READ COMMITTED`, another `SELECT` can still read even if transaction A holds a write lock; or B could use another connection. Combine **transaction-boundary instrumentation, `pg_stat_activity`**, and a test attempting to update the exact contended row if A were holding a row lock.

Put deadlines on every latch/Future, clean up workers in `finally`, and assert zero leaked connections after the test.

## 32. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Putting entire HTTP flow inside `@Transactional` | Long connection/lock holds, no cross-HTTP atomicity | Short transactions around SQL, HTTP outside |
| Thinking DB rollback undoes payment/email | Two systems diverge | Idempotency, state machine, reconciliation/Saga |
| Only increasing connection pool when slow | Shifts load/locks onto PostgreSQL | Measure usage/acquire, shorten transactions |
| Only adding HTTP timeouts | Remote outcome can still be uncertain | `UNKNOWN` state + query/reconcile |
| Retrying payment with new key after timeout | Duplicate charge | Keep provider idempotency key stable |
| Calling gateway after tx A without persisting task | Crash before HTTP drops work | Durable command/outbox + recovery |
| Using `AFTER_COMMIT` listener as durable queue | Crash after commit can drop event | Transactional outbox |
| Worker holds `FOR UPDATE` while publishing | Long locks, low throughput | Claim/commit, publish, finalize/commit |
| Relying only on lease, omitting provider idempotency | Stale worker can still call after lease expiry | Local fencing + remote idempotency |
| Using `REQUIRES_NEW` on inner method while outer tx stays open | Outer still holds resources; may need extra connection | Remove outer transaction or redesign orchestration |
| `@Transactional` self-invocation | Advice may be skipped | Separate bean/proxy or `TransactionTemplate` |
| Treating HTTP 202 as paid | Wrong business state | Await confirmation or use pending state |
| Writing `FAILED` for every timeout | Provider may have succeeded | Separate definitive failures from unknown |
| Writing provider result without version check | Stale worker overwrites cancellation/newer attempt | CAS/version/claim token |
| Sending broker message inside tx expecting rollback together | Consumer sees uncommitted data | Outbox |
| Testing only with instant fake providers | Hides pool saturation/failure windows | Test slow, timeout, crash, and concurrency |
| No job handling `UNKNOWN` | Transactions stuck forever | Reconciliation with deadlines/escalation |

## 33. Practice Exercises

### Exercise 1. Identify the Wrong Boundary

A **`@Transactional`** method executes an inventory `UPDATE`, calls shipping HTTP for 8 seconds, then `COMMIT`s. Which resources may be held? Why does rollback not cancel an already-accepted shipping request?

**Hint:** Connections, row locks, transactions/snapshots may exist; HTTP shipping is not a participant in the PostgreSQL transaction.

### Exercise 2. Connection Pool

A system handles 40 requests/sec, each holding a connection across HTTP for ~2 seconds. Estimate average busy connections in steady state. What risk faces a 20-connection pool?

**Hint:** Roughly **80** concurrent connections by estimation. A 20-connection pool easily suffers pending/timeouts unless another bottleneck drops throughput earlier.

### Exercise 3. Remote Succeeds, DB Rolls Back

The payment provider charged, yet PostgreSQL `COMMIT` fails. Should you retry charging with a new idempotency key?

**Hint:** No. Reconcile the payment by its stable key, complete local state, or run controlled compensation.

### Exercise 4. Timeout

The HTTP client times out after 5 seconds and records `FAILED`. Why can this conclusion be wrong?

**Hint:** The provider may have received and executed it. Record `UNKNOWN`/`PENDING`, query status, or wait for callback per contract.

### Exercise 5. Splitting Transactions

Sketch phases A/B/C to process a payment attempt without holding DB connections while the provider is slow.

**Hint:** A saves `PENDING`/claim and commits; B calls provider outside transaction; C writes outcome with version check and commits.

### Exercise 6. Lost Work

The application writes `PENDING` and commits, then the JVM crashes before sending HTTP. Can a design relying solely on the request thread continue?

**Hint:** Not reliably. Use an outbox/durable job or recovery scanner to resume unprocessed intents.

### Exercise 7. Outbox and Duplicates

The dispatcher publishes an event successfully but crashes before marking `SENT`. Can it publish twice?

**Hint:** Yes. Outboxes typically provide at-least-once delivery; consumers/providers need idempotency by event/request ID.

### Exercise 8. `REQUIRES_NEW`

A `@Transactional` `checkout()` method calls `savePending()` (`REQUIRES_NEW`), then waits 20 seconds on HTTP. Has this boundary fixed the issue?

**Hint:** Not necessarily; the outer transaction remains open, potentially holding resources, and the inner even needs an additional connection.

### Exercise 9. Stale Callback

Worker A calls a slow provider, its lease expires, and Worker B picks up the task. A returns and updates `SUCCEEDED` without checking the claim token. What can happen?

**Hint:** A stale write can overwrite newer state. Require version/fencing tokens, provider idempotency, and reconciliation rules.

### Exercise 10. Email Inside Transaction

A user registration method INSERTs into the DB and sends an email before `COMMIT`. Email sends successfully, yet DB rolls back. How should the architecture change?

**Hint:** Atomically commit user and email outbox event in DB, then have a worker send with proper retries/idempotency.

### Exercise 11. Long-Running Read

An export job opens a PostgreSQL cursor and calls an external API per row. Why might heap stay fine while operations still fail?

**Hint:** Long-open connections/transactions/snapshots starve pools and hinder resuming. Use keyset/chunks/out-of-transaction enrichment with checkpoints.

### Exercise 12. Test Criteria

A test verifies a `SELECT` from Thread B succeeds while Thread A waits on the provider. Is that sufficient proof A is not holding a row lock?

**Hint:** Not yet. `READ COMMITTED` can still read old committed versions. Inspect transaction boundaries, DB waits/locks, or an actual contending `UPDATE`.

### Exercise 13. HTTP 202

The provider returns **202 Accepted** for a charge command, not yet reporting transaction success. Should the app mark the order `PAID` immediately?

**Hint:** No. Use `PENDING_PROVIDER` and confirm via callback/query API before transitioning to `SUCCEEDED`.

### Exercise 14. Consistency Across Two Systems

An order was canceled while the provider was processing payment. A worker gets success and updates `PAID` with no `WHERE state/version`. State the risk and prevention.

**Hint:** Overwrites the cancellation decision. Use a state machine, conditional updates, and compensation/refund when the remote result no longer fits local state.

## 34. Pre-Deployment Checklist for Use Cases With External Calls

1. **Inventory:** list every HTTP/RPC/email/broker/storage call inside or near a `@Transactional` method.
2. **Transaction boundary:** does any external call occur while a DB transaction or row lock remains open?
3. **Connections:** have pool active/usage/pending and transaction age been measured under realistic load?
4. **Atomicity:** which steps commit only in DB, and which belong to the provider? Is anything assuming cross-system rollback?
5. **State machine:** are `PENDING`/`IN_FLIGHT`/`SUCCEEDED`/`FAILED`/`UNKNOWN` present with clear transition rules?
6. **Idempotency:** are request IDs and provider keys stable across retries; are unique constraints and fingerprint checks in place?
7. **Concurrent writers:** are claims/versions/fencing tokens and stale-completion handling implemented?
8. **Durability:** is there an outbox/durable command or recovery job for crashes after local commit?
9. **Delivery:** is it understood events/provider calls may repeat; are consumers idempotent?
10. **Timeouts:** are definitive failures separated from ambiguous outcomes, with deadlines/reconciliation?
11. **Retries:** bounded attempts, backoff, jitter, never retrying non-idempotent operations with new keys?
12. **Spring:** are there `@Transactional` self-calls via `this`, nested `REQUIRES_NEW`, or unintended outer transactions?
13. **JPA:** is flush vs. commit understood, persistence context lifetime bounded, and commit-exception layer known?
14. **Saga:** are irreversible steps, compensations, and escalations defined?
15. **PostgreSQL:** are `idle in transaction`, blockers, transaction age, and relevant WAL/replication lag monitored?
16. **Observability:** do traces separate DB phases from network calls, and do metrics track pool and `UNKNOWN` states?
17. **Failure tests:** have slow providers, post-processing timeouts, DB COMMIT errors, crashes before/after remote calls, and lease expiries been tested?
18. **Security:** are provider/DB credentials protected; do logs exclude tokens, payment payloads, or PII?
19. **Business contract:** how does the API return 200/202/409 when operations are pending or inconclusive?
20. **Operations:** is there a runbook for reconciling and handling stuck transactions, clear ownership, and backlog alerts?

## 35. Summary

**Keeping a transaction open while calling external services** is a design pitfall easily hidden behind the **`@Transactional`** annotation: external calls do not gain database atomicity, yet prolong hold times on **connections, row locks, snapshots, and transaction state**. When providers slow down or networks drop, systems suffer pool exhaustion, lock contention, timeouts, and retry storms; when remote work succeeds while the DB rolls back, the two systems diverge.

The solution is placing **short transaction boundaries around database operations**, calling external services **after commit and outside local transactions**, and finalizing state in another short transaction. To ensure work resumes after crashes and handles retries properly, add **state machines, idempotency keys, optimistic checks/fencing, durable outbox/workflows, reconciliation, and compensation/Sagas where appropriate**. In Java, verify actual boundaries of **Spring proxies, `TransactionTemplate`, propagation, and JPA flush/commit**, while measuring **connection pools, PostgreSQL waits, traces, and failure scenarios**. A sound design is not merely faster—most importantly, it is **recoverable and data-correct when systems do not succeed or fail together**.
