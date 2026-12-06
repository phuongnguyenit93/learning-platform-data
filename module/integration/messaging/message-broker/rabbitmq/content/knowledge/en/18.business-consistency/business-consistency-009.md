# Calling External Services and the Limits of Local Database Transactions

> **Chapter:** Business Consistency  
> **Lesson:** Calling External Services and the Limits of Local Database Transactions  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — build asynchronous messaging systems with RabbitMQ, understand exchanges, queues, bindings, routing, and messaging via Java or Spring AMQP; practice publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load throttling, security, and cluster operations.

## 1. Problem Statement and Learning Objectives

Suppose the system receives a `shipment.requested` message from RabbitMQ. The consumer must persist the shipping request into PostgreSQL and then call a shipping partner's HTTP API to create a shipment. Both steps can succeed or fail **independently**. If the partner created the shipment yet the TCP connection drops before the client receives the HTTP response, the application might assume failure and create a second shipment on the next retry.

Core question: **Can a single local database transaction guarantee atomicity across RabbitMQ delivery, PostgreSQL records, and an external HTTP call?** The usual answer is **no**. We must design transaction boundaries, durable state, and reconciliation strategies rather than pretending all three participants commit together.

After this lesson, learners will be able to:

1. Explain the scope of a **local ACID transaction** and why `@Transactional` / JDBC `COMMIT` **cannot roll back an external HTTP API**.
2. Distinguish **publisher confirm**, **consumer ACK**, **database COMMIT**, **HTTP acknowledgement**, and **actual partner side effect**.
3. Identify failure windows when calling external APIs **before**, **inside**, or **after** a database transaction, especially when **the remote effect succeeded but its response was lost**.
4. Compare synchronous calls, ACK before/after network calls, **transactional inbox + outbox**, durable handoffs, and saga/compensation.
5. Design an inbox/outbox schema using unique event IDs and **stable operation IDs / idempotency keys**, committed in the same transaction as business state.
6. Build a dispatcher separating DB claim transactions from HTTP calls, using leases/recovery, budgeted backoff retries, and **`UNKNOWN`/`RECONCILE`** states.
7. Classify HTTP statuses `200/201/202/400/401/403/404/409/408/429/5xx` against **specific API contracts**, rather than guessing outcomes from status codes alone.
8. Combine **RabbitMQ manual ACK after durable handoff**, publisher confirms, deduplication/unique constraints, and proper DLX quarantine.
9. Practice **Java 17, RabbitMQ Java Client, an H2 file database, and a mock HTTP server**: persist local intent, simulate remote commit with a dropped response, then query status and finish without creating duplicate side effects.
10. Apply the pattern with **Spring AMQP** and `@Transactional`, monitor both backlogs, execute runbooks for unknown outcomes, and understand saga boundaries.

**Practice acceptance criteria:** After the consumer commits **inbox + local request + outbox** and ACKs RabbitMQ, a separate dispatcher process can run; the mock provider intentionally commits the first new operation and drops the HTTP response. The outbox must move to **`RECONCILE`**, not "definitely `FAILED`"; querying status confirms the remote effect exists and transitions to **`DONE`**. The provider creates only **one operation** even when retried with the same idempotency key.

> **Key takeaway:** **A local transaction only covers resources enlisted in that transaction.** RabbitMQ ACK and external HTTP side effects do not automatically belong to a PostgreSQL/JPA transaction. To avoid losing processing intent, **COMMIT durable intent first and then ACK**, and invoke external services using **stable idempotency keys + reconciliation**.

## 2. Three Systems, Three Distinct Confirmation Points

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| Q[("RabbitMQ work queue")]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"BEGIN/COMMIT"| DB[("Local database")]
    C -->|"HTTP POST"| EXT["External provider"]
    C -.->|"basicAck"| Q
    EXT -->|"HTTP response or timeout"| C
```

| Signal | What does it tell you? | What does it **NOT** tell you? |
|---|---|---|
| **Publisher confirm ACK** | The broker confirmed the publish per queue/routing semantics. | Consumer received it, DB committed, or external API executed. |
| **RabbitMQ delivery** | The broker sent the payload to a consumer. | Business effect completed or this is the sole delivery. |
| **Database COMMIT** | Changes inside the **local transaction** committed. | Broker received the consumer ACK or external API COMMITTED. |
| **Consumer `basicAck`** | Application asked broker to settle the delivery. | External API reached a terminal result if app ACKs right after handoff. |
| **HTTP 200/201** | Provider returned success per its contract. | Every downstream workflow at the provider finished if response is merely acceptance. |
| **HTTP 202** | Request accepted for asynchronous processing. | Side effect already completed; may need polling or webhooks. |
| **HTTP timeout / connection reset** | Caller **did not receive** a confirmation response. | Provider never received the request or side effect definitely failed. |
| **HTTP 409** | Conflict per provider rules. | Cannot be blindly assumed "duplicate success"; verify identity and contract. |

### 2.1 ACID scope of PostgreSQL/JPA

```text
BEGIN TRANSACTION
    INSERT local_request(...)
    INSERT outbox(...)
    UPDATE local_business_state(...)
COMMIT
```

These three SQL statements **can be atomic together** when sharing one database and transaction manager. However:

```text
BEGIN TRANSACTION
    INSERT local_request(...)
    HTTP POST https://partner.example/shipments
COMMIT
```

An HTTP POST **does not** turn into a transactional SQL statement merely by sitting between `BEGIN` and `COMMIT`. If HTTP POST succeeds and the local COMMIT fails, the partner **has no idea** the local transaction rolled back; the shipment still exists.

### 2.2 RabbitMQ is not a default DB transaction participant either

Spring `@Transactional` manages only resources enlisted with the transaction manager; RabbitMQ `basicAck`/`basicPublish` normally stay outside JDBC transactions. Even in specialized channel-synchronized setups, never assume an **atomic distributed commit** spanning external HTTP APIs.

The design question is therefore not "which annotation makes all three roll back together?" Instead, ask:

- **What minimum durable state** proves the work was accepted and will continue?
- **At which step is it safe to ACK RabbitMQ** without dropping work?
- **How do we retry an external call** when the outcome is unknown without duplicating effects?
- **Who monitors and reconciles** when an external service stops responding or workflows stall mid-flight?

## 3. Failure Windows When Calling External Services

### 3.1 Calling external service before local COMMIT

```mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as Local DB
    participant API as Partner API
    C->>DB: BEGIN
    C->>DB: INSERT request (uncommitted)
    C->>API: POST /shipments (operationId=O1)
    API-->>C: 201 Created
    Note over C,DB: Crash or DB ROLLBACK
    Note over API: Shipment may already exist
    Note over DB: Zero committed local records
```

**Outcome:** the local transaction rolls back while the shipment still exists remotely. On redelivery, the consumer finds no marker and may call shipment creation again. If the provider lacks idempotency, it can create **two shipments**.

### 3.2 Local COMMIT first, then external call, without durable intent

```text
DB COMMIT sets state ORDER_READY
process CRASHES before HTTP POST
RabbitMQ ACK already sent or redelivery no longer occurs
→ local record claims "ready" yet nothing guarantees provider gets called
```

**Outcome:** partial workflow loss despite the database not rolling back. Once RabbitMQ is ACKed without a durable outbox/sweeper watching pending work, external tasks can be **forgotten**.

### 3.3 HTTP executed remotely, response lost

```mermaid
sequenceDiagram
    participant D as Dispatcher
    participant P as Provider
    D->>P: POST operationId=O1, Idempotency-Key=O1
    P->>P: COMMIT external effect (shipment created)
    Note over P,D: Network drops before HTTP response
    D--xP: Timeout / IOException / connection reset
    Note over D: Outcome = UNKNOWN, not definite FAILED
    D->>P: GET /operations/O1
    P-->>D: 200, status=SUCCEEDED
    Note over D: Mark local outbox DONE
```

**Outcome:** if the caller retries with a **new operation ID**, the provider can create a duplicate effect. Retrying with the same key under an idempotency contract—or querying status before resending—prevents duplicates.

### 3.4 DB COMMIT succeeds, consumer ACK gets lost

```text
Consumer:
  BEGIN
  INSERT consumer_inbox(eventId=E1)
  INSERT external_outbox(operationId=O1, PENDING)
  COMMIT
  basicAck(deliveryTag)
  connection lost → ACK may not reach RabbitMQ

RabbitMQ:
  redelivers E1

Consumer:
  INSERT inbox E1 → duplicate
  Verify payload hash + outbox intent
  COMMIT no-op
  ACK new delivery
```

**Outcome:** two deliveries, yet only **one local intent O1**. This provides **effectively-once durable handoff inside the database**, without claiming global exactly-once external side effects across systems.

### 3.5 Failure-window matrix

| Failure point | Local database | External provider | Broker | Recovery |
|---|---|---|---|---|
| Crash before local COMMIT | Inbox/outbox roll back | Not called in sound designs | Redelivery | Retry local transaction. |
| Crash **after COMMIT, before ACK** | Intent durable | Not yet needed | May redeliver | Inbox dedupes and ACKs; dispatcher handles outbox. |
| Crash **after ACK, before dispatcher runs** | Outbox `PENDING` | Not yet called | Delivery settled | Dispatcher picks up `PENDING` and proceeds. |
| Crash while outbox claimed | `IN_FLIGHT` with lease | May not have been called | Unrelated to RabbitMQ delivery | Lease timeout → `RECONCILE` or safe retry. |
| Remote effect commits, response lost | Outbox not `DONE` | **Executed** | Consumer already ACKed handoff | Query provider with O1; mark `DONE` if confirmed. |
| Provider returns HTTP 202 | Outbox `RECONCILE`/`PENDING` | **Processing** | Consumer ACKed | Poll/webhook; mark `DONE` only on terminal success. |
| Provider rejects invalid request | Outbox `NEEDS_REVIEW` | Not executed per contract | Consumer ACKed handoff | Fix payload, audit, and approve redrive. |
| Dispatcher DB error marking `DONE` | Outbox not `DONE` | May have executed | Consumer ACKed | Reconcile/retry using the same O1. |
| Provider lacks idempotency/status | Outbox `UNKNOWN` | Cannot know with certainty | Consumer ACKed handoff | Manual review/saga; never promise exactly-once. |
| Outbox populated while dispatcher stopped | Outbox `PENDING` grows | Never called or unfinished | Broker Ready count may be 0 | Monitor outbox oldest age; restore worker. |

**Key point:** never look at RabbitMQ `Ready=0` and assume all shipments were created. Consumers may have **ACKed right after durable handoff**, while the outbox holds `PENDING`/`RECONCILE` items for hours.

## 4. Designs That Look Right Yet Still Leak Consistency

### 4.1 ACKing immediately on delivery

```java
channel.basicAck(tag, false);
partnerApi.createShipment(request); // crash = lost work
```

**Wrong for critical tasks:** ACKing relieves the broker of redelivery responsibility; crashing between ACK and HTTP or local persistence silently drops the work.

### 4.2 Calling HTTP first, then ACKing

```java
partnerApi.createShipment(request);
channel.basicAck(tag, false);
```

**Can produce duplicates:** if the partner completes the operation and the reply or ACK drops, the broker redelivers and the consumer calls again. Without stable idempotency keys and reconciliation, at-least-once delivery turns into at-least-once **side effects**—unacceptable for payments, shipments, or emails.

### 4.3 Placing HTTP inside `@Transactional`

```java
@Transactional
public void handle(Event event) {
    repository.save(event.toEntity());
    partnerClient.createShipment(event); // Cannot roll back the API!
}
```

**False atomicity:** the DB transaction can roll back while the remote shipment remains live. Holding transactions open across HTTP waits also ties up DB connections and locks, triggering timeouts, deadlocks, pool exhaustion, and cascading failures.

### 4.4 Local COMMIT without recording the external task

```java
repository.commitOrder();
channel.basicAck(tag, false);
partnerApi.createShipment(event);
```

**Broken durability:** crashing between ACK and the HTTP call vanishes the call from the pipeline unless an independent **durable scheduler/outbox** detects and resumes it.

### 4.5 Retrying the whole handler blindly

```text
POST /charge → request timeout
retry entire handler with NEW operationId
POST /charge → provider executes a second time
```

**Broken idempotency:** timeout means **unknown outcome**, never guaranteed failure. Stable keys and status queries/sagas are vital; deduping inbound events inside the local DB **does not stop** a dispatcher from calling an external API twice under different keys.

## 5. Comparing Patterns by Business Requirements

| Model | When appropriate | Risks / mandatory preconditions |
|---|---|---|
| **Sync HTTP + ACK after confirmed remote success** | Simple demos, idempotent effects, low latency, no dedicated queue needed, full durable retry mechanics. | Consumer holds deliveries Unacked longer; HTTP `UNKNOWN`/crashes still retry. Never use for non-idempotent APIs. |
| **Local DB COMMIT + HTTP then ACK** | Only if local state and provider retry/reconciliation contracts cover full workflow recovery. | Crash after COMMIT/HTTP before ACK triggers redelivery; must never treat each delivery as a new operation. |
| **Inbox + outbox + ACK after local COMMIT** | **Recommended** for event-driven workflows needing durability, independent retries, and provider-outage tolerance. | Must run dispatcher, monitoring, and cleanup; ACK proves **durable handoff**, not external completion. |
| **Saga orchestration / choreography** | Multi-service business steps requiring compensating actions/rejections. | Compensation is not atomic rollback; some actions are irreversible. |
| **Distributed transactions / 2PC** | Only when all resources support coordination protocols and teams accept the tradeoffs. | Typical HTTP APIs and RabbitMQ cannot co-participate; locks, coordinator failures, availability limits. |
| **Fire-and-forget HTTP** | Droppable telemetry and non-critical notifications. | Unacceptable for payments, shipping, inventory, or compliance. |

**Selection rule:** start from **business invariants and failure budgets**, not annotations. When requirements say "never drop a shipment" and "never create two shipments," enforce **durable intent**, **idempotency keys**, **status queries or reconciliation**, and alerts whenever outcomes cannot be resolved.

## 6. Transactional Inbox + Outbox: Proper COMMIT Boundaries

```mermaid
flowchart LR
    Q[("RabbitMQ shipment.requested")] --> C["Consumer"]
    C --> T[("One local DB transaction\ninbox + order_state + outbox intent")]
    T -->|"COMMIT"| A["ACK RabbitMQ"]
    T -->|"durable PENDING"| D["Outbox dispatcher"]
    D -->|"POST idempotency key O1"| P["Shipping provider"]
    P -->|"Confirmed/queried terminal result"| D
    D -->|"Mark DONE"| T
```

### 6.1 Role of each table

- **Consumer inbox:** unique `(handler_name,event_id)`, stopping the application from processing the same inbound logical event twice.
- **Local business state:** shipping request record in the local DB initialized as `PENDING_EXTERNAL`—**never** claiming the shipment already exists.
- **External outbox:** intent to invoke the provider carrying `operation_id` and validated payload in state `PENDING`, recoverable by dispatchers after restarts.
- **Provider operation:** remote system record/outcome deduplicated by **`operationId`** where supported.
- **Monitoring/audit:** tracks which events sit in `PENDING`/`RECONCILE`/`NEEDS_REVIEW` and who authorizes retries/compensations.

### 6.2 Local transaction must wrap all three writes

```text
BEGIN (local DB)
  INSERT consumer_inbox(handler,E1,payload_hash)
      ON CONFLICT DO NOTHING
  IF new event:
      INSERT shipping_requests(event_id=E1,...,status=PENDING_EXTERNAL)
      INSERT external_outbox(operation_id=O1,event_id=E1,...,status=PENDING)
  ELSE:
      VERIFY payload hash / expected intent
COMMIT

basicAck(RabbitMQ deliveryTag)  // AFTER COMMIT
```

On transaction rollback, **leave no committed inbox marker** and never ACK as finished. If COMMIT succeeds and the ACK misses RabbitMQ, the unique inbox stops inserting a duplicate outbox intent.

### 6.3 ACK happens at durable handoff, not remote completion

In asynchronous architectures, **the consumer ACKs after committing the outbox** even before calling the partner. APIs, UIs, and business processes must therefore distinguish:

- **`RECEIVED` / `PENDING_EXTERNAL`:** system accepted and durably stored the work.
- **`EXTERNAL_IN_PROGRESS` / `RECONCILE`:** actively executing or awaiting outcome resolution.
- **`COMPLETED`:** provider confirmed terminal success and local state updated.
- **`NEEDS_REVIEW` / `FAILED_TERMINAL`:** cannot complete automatically; requires intervention or compensation.

**Never** mark an order `SHIPPED` merely because the RabbitMQ consumer ACKed—even when the transport layer dropped nothing, that is a domain-state bug.

### 6.4 One local transaction does not make external provider effects once-only

The same operation O1 can still be POSTed twice if a worker crashes between send and `DONE`. The outbox prevents **losing intent**, not duplicate remote attempts. Pair it with **provider-managed idempotency**, partner-side deduplication, status lookups, and domain guardrails.

## 7. Schema Design and Data Constraints

SQL below targets PostgreSQL compatibility; the Java lab uses **H2 with close SQL syntax**, keeping local and provider DBs as separate processes.

### 7.1 Consumer inbox

```sql
CREATE TABLE consumer_inbox (
    handler_name    varchar(100) NOT NULL,
    event_id        varchar(128) NOT NULL,
    body_sha256     char(64) NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);
```

Unique key scoped by handler: distinct subscribers can process E1 independently, while **one handler** never commits twice. When event IDs are unique only per tenant, include a verified tenant scope in the key—never trust unauthenticated tenant IDs from payloads.

### 7.2 Local shipping request and outbox

```sql
CREATE TABLE shipping_requests (
    event_id         varchar(128) PRIMARY KEY,
    order_id         varchar(128) NOT NULL,
    status           varchar(32) NOT NULL DEFAULT 'PENDING_EXTERNAL',
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN (
      'PENDING_EXTERNAL', 'EXTERNAL_IN_PROGRESS',
      'COMPLETED', 'NEEDS_REVIEW'
    ))
);

CREATE TABLE external_outbox (
    operation_id     varchar(150) PRIMARY KEY,
    event_id         varchar(128) NOT NULL UNIQUE,
    body_sha256      char(64) NOT NULL,
    request_json     jsonb NOT NULL,
    status           varchar(24) NOT NULL DEFAULT 'PENDING',
    attempt_count    integer NOT NULL DEFAULT 0,
    next_attempt_at  timestamptz NOT NULL DEFAULT now(),
    lease_until      timestamptz,
    last_error_code  varchar(64),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN (
      'PENDING', 'IN_FLIGHT', 'RECONCILE', 'DONE', 'NEEDS_REVIEW'
    ))
);

CREATE INDEX idx_external_outbox_due
    ON external_outbox(status, next_attempt_at);
```

**Never overload event IDs as routing paths or log secrets:** keep operation IDs safe and free of PII/passwords/tokens. Since `request_json` can contain sensitive data, apply encryption, retention, and RBAC.

### 7.3 Application keys and payload fingerprints

Assuming each logical event E1 maps to **one** external shipment:

```text
eventId      = evt-shipment-1001
operationId  = ship-evt-shipment-1001
handlerName  = shipment-external-handoff-v1
```

**Constraint:** `operationId` must stay identical across broker redeliveries, worker restarts, and HTTP retries. If the same operation ID appears with a different body, **forbid** executing it as the same request: raise `IDEMPOTENCY_KEY_PAYLOAD_MISMATCH` and trigger an incident.

`SHA-256(raw body)` is a simple fingerprint; JSON whitespace or key reordering alters digests despite identical semantics. Production can canonicalize schemas and compare immutable business fields and versions, yet must **never** silently permit one ID to carry two conflicting business meanings.

### 7.4 Strict state transitions for outbox rows

```mermaid
stateDiagram-v2
    [*] --> PENDING : Commit local intent
    PENDING --> IN_FLIGHT : Dispatcher claim
    IN_FLIGHT --> DONE : Confirmed terminal success
    IN_FLIGHT --> RECONCILE : Timeout / HTTP 202 / unknown
    IN_FLIGHT --> PENDING : Transient failure + backoff
    IN_FLIGHT --> NEEDS_REVIEW : Permanent/config/invalid
    IN_FLIGHT --> RECONCILE : Lease expired
    RECONCILE --> DONE : Status query confirms success
    RECONCILE --> PENDING : Provider confirms not found and safe to retry
    RECONCILE --> NEEDS_REVIEW : Ambiguous or budget exhausted
    NEEDS_REVIEW --> PENDING : Operator approved repair
    DONE --> [*]
```

`IN_FLIGHT` represents a **time-bounded lease**, not proof the worker is alive. Upon lease expiration, never assume "HTTP was never sent": the worker may have crashed right after the provider committed. **Transitioning expired leases to `RECONCILE` before re-POSTing** is safer whenever the provider exposes a status endpoint.

## 8. HTTP Outcomes: Success, Failure, or Uncertain?

| HTTP / client outcome | Suggested classification | Action |
|---|---|---|
| `200 OK` / `201 Created` | Success **only if provider contract guarantees terminal success**. | Verify operation ID/body, mark `DONE` + update local business state inside one DB TX. |
| `202 Accepted` | **Async / non-terminal** unless contract says otherwise. | Move to `RECONCILE`/`PENDING`, poll status or await webhook; do not mark completed. |
| `400 Bad Request` / `422 Unprocessable Entity` | Usually permanent validation fault. | `NEEDS_REVIEW`/quarantine, fix payload/schema; do not retry verbatim. |
| `401 Unauthorized` / `403 Forbidden` | Authentication / authorization / config error. | Alert, rotate secrets or fix permissions; recover afterward without hot-retrying. |
| `404 Not Found` on **GET status** | Either absent operation or eventual consistency lag. | Resend only if contract permits and idempotency key remains valid; otherwise `RECONCILE`. |
| `404` on **POST** | Wrong endpoint/route or missing domain entity. | Classify per API contract; usually requires a fix rather than instant retry. |
| `409 Conflict` | Key already used or business conflict; semantics vary by provider. | Query original operation and compare payload/key/status; never blindly mark `DONE`. |
| `408 Request Timeout` / `429 Too Many Requests` | Retryable, though **POST outcome may still be unknown**. | Honor `Retry-After` and query status before retrying side-effecting POSTs. |
| `500–599` | Server failure; **effect may have committed before returning 500**. | `RECONCILE`/status lookup/idempotent retry per contract. |
| TCP reset / TLS error / IOException / client timeout | **`UNKNOWN`** whenever bytes may have reached provider. | `RECONCILE`; never declare "failed/no effect"; never mint a new operation ID. |
| Pre-connect DNS failure | Likely never reached provider, still classify carefully. | Backoff + telemetry; keep durable intent. |
| Client cancellation / interruption | Outcome **`UNKNOWN`** if request may have dispatched. | Reconcile rather than mislabeling `DONE`/`FAILED`. |

### 8.1 Never rely solely on HTTP status codes

A provider can return `200` containing `{"status":"PROCESSING"}`, or return `409` on a replayed key while returning the original result. Study the **provider-specific response contract, state machine, idempotency guarantees, key TTLs, and consistency model**. The table above is a framework, not a universal API spec.

### 8.2 Retry rules and idempotency keys

When applying exponential backoff with jitter:

\[
d_n=\min(d_{\max}, d_0\cdot2^{n-1}) + \operatorname{jitter}
\]

Enforce hard bounds across **attempt counts, wall-clock deadlines, and business SLAs**. Respect `Retry-After` headers. Whenever a side-effecting outcome is uncertain, **prefer GET status lookup** before re-POSTing; if re-POSTing, **keep the exact same idempotency key** per provider contract.

Never assume providers keep idempotency keys forever. If key TTL is 24 hours while an outbox replays after 30 days, retrying spawns a brand-new operation; **halt automatic retries once past the key validity window** and route to `NEEDS_REVIEW`/reconciliation.

### 8.3 Difference between "request arrived" and "side effect committed"

A dropped TCP response hides where the request stopped:

```text
A. Client sent zero bytes → provider never saw it
B. Provider read request, validation failed → zero side effects
C. Provider started work, still pending
D. Provider COMMITTED effect, response dropped
E. Provider COMMITTED effect, returned 202/pending for downstream steps
```

**Only reconciliation against contract/provider state** supports marking `DONE`, resending, or escalating safely. Without proof, the honest state is **`UNKNOWN`**, never `FAILED`.

## 9. Outbox Dispatcher: Claim, Lease, Network Call, and Finalize

### 9.1 Why split into three phases?

Well-structured dispatchers separate:

1. **Quick claim in DB transaction:** pick one due `PENDING` operation, mark `IN_FLIGHT`, persist lease and attempt count, COMMIT.
2. **Network call outside any DB TX:** execute POST or GET status with bounded timeouts and stable operation ID.
3. **Finalize in a new transaction:** update `DONE`/`RECONCILE`/`PENDING`/`NEEDS_REVIEW`, update local business state, clear lease.

```mermaid
sequenceDiagram
    participant W as Outbox Worker
    participant DB as Local DB
    participant API as External Provider
    W->>DB: BEGIN, claim PENDING O1, lease 30s
    DB-->>W: COMMIT (no DB locks retained)
    W->>API: POST /operations Idempotency-Key=O1
    API-->>W: 201 or timeout/unknown
    W->>DB: BEGIN, update DONE or RECONCILE
    DB-->>W: COMMIT
```

**Never** run `HTTP POST` between `SELECT ... FOR UPDATE` and `COMMIT`. If the provider stalls for 30 seconds, held DB locks, transactions, and connection pools cascade-stall both RabbitMQ consumers and sibling dispatchers.

### 9.2 Picking due operations across multiple workers

PostgreSQL typically claims via `FOR UPDATE SKIP LOCKED`:

```sql
BEGIN;

SELECT operation_id, request_json, attempt_count
FROM external_outbox
WHERE status IN ('PENDING', 'RECONCILE')
  AND next_attempt_at <= now()
ORDER BY next_attempt_at, updated_at
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- For the selected operation:
UPDATE external_outbox
SET status = 'IN_FLIGHT',
    attempt_count = attempt_count + 1,
    lease_until = now() + interval '30 seconds',
    updated_at = now()
WHERE operation_id = :operationId;

COMMIT;

-- Run HTTP POST/GET only AFTER COMMIT.
```

`SKIP LOCKED` keeps workers from blocking on rows currently being claimed, yet **cannot replace** provider idempotency: worker A can crash right after POST succeeds and before marking `DONE`, forcing worker B to handle the operation again.

**Note:** `SELECT FOR UPDATE SKIP LOCKED` is PostgreSQL syntax; the H2 lab below uses a conditional `UPDATE` claim running sequentially rather than assuming identical locking across databases.

### 9.3 An expired lease does not prove the API wasn't called

```sql
-- PostgreSQL example: move orphaned claims to reconcile,
-- NEVER assume "flip to PENDING and blindly POST again."
UPDATE external_outbox
SET status = 'RECONCILE',
    lease_until = NULL,
    next_attempt_at = now(),
    last_error_code = 'LEASE_EXPIRED',
    updated_at = now()
WHERE status = 'IN_FLIGHT'
  AND lease_until < now();
```

If a worker crashes right after provider COMMIT, the outbox remains `IN_FLIGHT`; upon lease expiry, query the provider about O1 before re-POSTing. When GET returns `404`, check the API contract to confirm whether **read-after-write** consistency permits concluding "never executed."

### 9.4 Stop stale workers from finalizing after lease expiration

With multiple dispatchers, worker A can stall past its lease, worker B reclaims O1, and A later wakes up trying to write `DONE`/`PENDING` from an outdated attempt. Protect the state machine by:

- Incrementing **`lease_token`/`claim_version`** on every claim.
- Finalizing with `UPDATE ... WHERE operation_id=? AND status='IN_FLIGHT' AND claim_version=?`.
- If 0 rows update, **never overwrite** the newer worker's state; emit a stale-claim metric.
- Sizing leases comfortably above expected HTTP timeouts, with heartbeats or hard HTTP deadlines.
- Enforcing provider idempotency regardless of DB lease fencing—DB fencing guards local rows only, **never remote side effects**.

Example:

```sql
UPDATE external_outbox
SET status='DONE',
    lease_until=NULL,
    updated_at=now()
WHERE operation_id = :operationId
  AND status = 'IN_FLIGHT'
  AND claim_version = :myClaimVersion;
```

This is a **production extension**; the Section 7 sample schema omits `claim_version`. To adopt it, add `claim_version bigint NOT NULL DEFAULT 0` and increment it during claims. The simple lab below runs **one dispatcher command at a time**, so it does not demonstrate multi-worker fencing.

### 9.5 Retry budgets and queue pressure

- Bound attempt counts, wall-clock duration, and external call costs.
- Add jitter to backoff and honor `Retry-After` on rate limits.
- During sustained provider outages, trip **circuit breakers** or pause dispatchers to prevent thousands of concurrent POSTs.
- Never call multi-minute `Thread.sleep` inside RabbitMQ consumers: commit durable handoff and ACK; let dispatchers schedule delays.
- Alert on **oldest `PENDING`**, **`RECONCILE` age**, `NEEDS_REVIEW` count, and provider idempotency-key TTLs.
- During large backlogs, throttle concurrency per tenant/provider and drain gradually to avoid retry storms.

## 10. Provider-Side Idempotency: Contracts and Limits

### 10.1 Ideal contract

```http
POST /operations HTTP/1.1
Content-Type: application/json
Idempotency-Key: ship-evt-shipment-1001

{"operationId":"ship-evt-shipment-1001","orderId":"order-1001"}
```

Ideally the provider:

1. Persists **`operationId`** durably under a **unique constraint**.
2. On first key sighting: executes effect, stores result and status.
3. On repeated key with **identical valid payload**: returns original operation/result (or queryable status).
4. On repeated key with **altered payload**: returns conflict `409`/domain error.
5. Exposes `GET /operations/{operationId}` or equivalent lookup/reconciliation.
6. Documents key **retention TTL**, eventual consistency, and terminal vs. non-terminal states.
7. Ensures reported status reflects durable effects, not just in-memory HTTP worker state.

**Few providers offer all seven.** Email providers often lack reliable status lookups, payment gateways bound key TTLs, and logistics APIs return 202 and finish asynchronously. Provider documentation governs the safe integration design.

### 10.2 Scope idempotency keys to the **business operation**

One order often triggers multiple distinct external tasks:

```text
order-1001:
  ship-order-1001-fulfillment-v1
  notify-order-1001-fulfillment-v1
  invoice-order-1001-fulfillment-v1
```

Never reuse one key `order-1001` across **every** HTTP operation type, or the provider could collide email, shipping, and invoicing together. Conversely, never mint a new UUID on retries of the **same shipment creation**.

In the lab, mapping is 1 inbound event → 1 shipment operation; production scopes keys by action, partner, tenant, and logical operation version.

### 10.3 Local DB unique constraints cannot substitute for provider idempotency

A local inbox unique key `(handler,eventId)` stops consumers from creating **two outbox intents** per event, yet the dispatcher can still send **two HTTP POSTs** for that single intent (crash after send before `DONE`). Only provider deduplication, status contracts, or reconciliation workflows curb duplicate remote effects.

### 10.4 Providers lacking idempotency

When an API supports neither idempotency keys nor business-reference status queries:

- You **cannot** prove "HTTP POST timeout created zero remote effects."
- Consider **manual reconciliation** via invoices/waybills, partner portals, settlement reports, webhooks, or permitted business references.
- Use **sagas and compensations** for reversible steps such as shipment cancellation (which can itself fail).
- For **irreversible side effects** (sent emails, SMS, irreversible transfers), acknowledge the gap or negotiate a better API—never market it as exactly-once.

## 11. Sagas and Compensation Are Not ACID Rollbacks

### 11.1 Multi-step workflows

Example order fulfillment:

```mermaid
flowchart LR
    A["Order accepted"] --> B["Reserve inventory"]
    B --> C["Charge payment"]
    C --> D["Create shipment"]
    D --> E["Confirm order"]
    D -->|"Shipment fails"| X["Compensate charge\nrefund/release reservation"]
    C -->|"Payment fails"| Y["Release inventory"]
```

Sagas coordinate **local transactions** and **compensating actions** following business semantics. A refund does not erase the original charge history, canceling a shipment doesn't un-deliver it if the carrier already dispatched, and an apology email cannot recall a sent email from an inbox.

### 11.2 Orchestration vs. choreography

| Option | Strengths | Risks |
|---|---|---|
| **Saga orchestrator** | Clear state machine, visible retry/compensation states, centralized control. | Coordinator must be durable/HA without turning into a SPOF. |
| **Event choreography** | Loose service coupling with no central coordinator. | Harder to track cyclic workflows, duplicates, ordering, and compensations. |
| **Temporal / workflow engine** (where adopted) | Durable execution, timers, retries, visibility. | Not automatically atomic with external APIs; still needs idempotency and sound activity boundaries. |
| **Manual review workflow** | Suits low-volume, high-risk, or non-idempotent partners. | Higher latency; needs clear audits and operational SLAs. |

Never treat `compensate()` as a guaranteed magic undo. Persist **compensation states (running, succeeded, failed, intervention needed)** and ensure compensation calls themselves are idempotent.

### 11.3 Separate `UNKNOWN` from `FAILED` inside Sagas

If charging times out, never blindly launch a refund **before verifying whether the charge succeeded**. Nor blindly retry charging with a fresh key "just to be safe." Sagas need an explicit **reconcile provider status** step before proceeding, compensating, or escalating.

## 12. Putting RabbitMQ ACK, DLX, Publisher Confirms, and Retries in the Right Places

### 12.1 Consumer ACK after durable handoff

In the async pattern:

```java
// Consumer receives shipment.requested
// service.persistInboxAndOutbox(...) COMMITS cleanly:
channel.basicAck(deliveryTag, false);
```

**ACK here means:** the consumer durably persisted the task for the **outbox dispatcher to continue**—it does **not** mean the shipment exists yet. Crashing right after COMMIT before ACK triggers redelivery, where the inbox dedupes `eventId` and ACKs the duplicate.

### 12.2 DB failures before COMMIT

When the local DB is down or rolls back, never ACK as succeeded. Pause consumers, NACK/requeue with backoff, or route through delayed retry flows. **Tight-loop `basicNack(tag,false,true)` is an anti-pattern**: with zero delay it burns CPU and broker capacity.

If SQL `COMMIT` times out, **outcome may be `UNKNOWN`** locally; unique inbox and outbox invariants allow redelivery to reconcile cleanly. Never generate a fresh operation ID on subsequent attempts.

### 12.3 Permanently invalid payloads

Malformed JSON, `eventId` mismatches, or outbox collisions belong in **DLX quarantine** via `basicReject(tag,false)` backed by valid broker topology. The source queue needs configured DLX exchange, binding, and monitored DLQ.

`basicReject(...,false)` does not guarantee DLQ persistence under all failures; classic dead-lettering defaults to at-most-once if DLX/target fails. When maximum message safety is needed, consider quorum source queues with at-least-once DLX rules alongside monitoring and idempotent redrives.

### 12.4 Publisher confirms vs. consumer ACKs

- **Publisher confirm ACK:** broker confirmed publish into queue/routing per configuration.
- **Consumer ACK:** consumer tells broker to settle that delivery.
- **DB COMMIT:** local state is durable.
- **Provider success:** external operation reached contract terminal success.

These are **four separate boundaries**. No single signal proves all four succeeded. Never treat an inbound publisher confirm ACK as proof the shipping partner created a shipment.

### 12.5 Prefetch, unacked messages, and slow HTTP

When consumers run synchronous HTTP inside listeners, a 30-second stall pins deliveries Unacked, saturating prefetch and risking consumer acknowledgement timeouts. Using an outbox handoff keeps listener DB transactions short, ACKs promptly upon durable intent, and decouples HTTP latency from RabbitMQ delivery flow.

**Never** crank prefetch up infinitely trying to hide network latency; bound downstream concurrency, DB pools, and retries via metrics.

### 12.6 Quorum delivery limits vs. retry budgets

On quorum queues, delivery limits dead-letter poison messages after repeated redelivery failures. Starting in RabbitMQ 4.0, default delivery limit is 20; 4.3 adjusted counting semantics for `basicNack(requeue=true)` compared to earlier versions. **Never mistake broker delivery count for application HTTP retry budgets**—since the dispatcher runs after the inbound RabbitMQ delivery was already ACKed, subsequent HTTP POST counts have no relation to RabbitMQ delivery counts.

### 12.7 Can the outbox dispatch via another RabbitMQ queue?

Yes. A two-stage pipeline works cleanly:

```text
RabbitMQ inbound event
   → local inbox + outbox COMMIT → ACK inbound
   → outbox worker publishes external-work event (publisher confirms)
   → dedicated external-worker consumer
   → HTTP provider + status/reconciliation
```

Yet passing through another RabbitMQ queue **does not eliminate unknown external outcomes**. External-worker/provider idempotency and claim/ACK boundaries remain mandatory. Never mistake "more queues" for distributed atomicity.

## 13. Hands-On Lab: RabbitMQ → Local DB → Independent HTTP Provider

### 13.1 Why two separate databases?

The lab runs **two isolated file-backed H2 databases**:

- `./external-009-local-db`: consumer inbox, shipping requests, and external outbox.
- `./external-009-provider-db`: provider shipments, accessed solely by the mock HTTP server.

The provider runs in a separate Java process; the consumer/dispatcher **cannot join transactions** with the provider DB. This faithfully demonstrates why **local COMMIT cannot roll back remote commits**.

```mermaid
flowchart LR
    Q[("RabbitMQ\nlab.external.009.work.q")] --> C["consume-once\ninbox + outbox"]
    C --> D[("H2 LOCAL\ninbox, request, outbox")]
    C -->|"ACK after COMMIT"| Q
    D --> W["dispatch-once\nclaim + POST"]
    W -->|"Idempotency-Key"| H["Mock HTTP provider"]
    H --> P[("H2 PROVIDER\nunique operation_id")]
    H -.->|"Response dropped after commit"| W
    W -->|"RECONCILE"| D
    D --> R["reconcile-once\nGET status"]
    R --> H
    R -->|"remote success"| D
```

### 13.2 Program commands

| Mode | Action |
|---|---|
| `setup` | Declares RabbitMQ source + DLX/DLQ and creates local H2 schema. |
| `publish <eventId> <orderId>` | Publishes persistent `shipment.requested` and awaits publisher confirm. |
| `publish-bad <eventId>` | Publishes malformed JSON to test reject/quarantine. |
| `consume-once` | Validates and writes inbox + shipping request + outbox in one transaction, ACKs after commit. |
| `consume-hold` | COMMITs then waits for Enter before ACK; press Ctrl+C to simulate crash. |
| `server` | Runs HTTP mock provider on `127.0.0.1:8787`; idempotent POST and status GET. |
| `server-drop-first` | Provider COMMITs the **first new operation** and closes connection before returning HTTP response. |
| `dispatch-once` | Claims one `PENDING` outbox row and POSTs to the provider. |
| `reconcile-once` | Claims one `RECONCILE` outbox row and GETs provider status. |
| `provider-status <operationId>` | Reads operation status from provider (HTTP GET). |
| `inspect` | Prints RabbitMQ Ready count, inbox, requests, and outbox states. |
| `inspect-dead` | Fetches one DLQ delivery, prints metadata, and NACKs with requeue=true to keep it. |

**Note:** `server` and `server-drop-first` run indefinitely in a separate terminal; never launch both on the same port simultaneously. When testing dropped responses, use a **fresh event ID not yet in the provider DB**, since an existing ID simply hits normal idempotency.

### 13.3 Prerequisites and limitations

- Java 17+, Maven 3.9+, test RabbitMQ at `127.0.0.1:5672` or reachable endpoint.
- Dedicated lab vhost/queues with sufficient configure/read/write permissions.
- Free port `127.0.0.1:8787`; mock server binds loopback only.
- Run **one dispatcher command at a time**—do not load-test concurrent workers with this minimal lab code.
- Never enter real customer payloads, real payment data, or production credentials.
- Local and provider H2 files persist across restarts to observe failure recovery.

**Security:** the mock server uses plain HTTP on loopback; production requires HTTPS, authentication, secret managers, egress allowlists, timeouts, rate limiting, and request signing where demanded. This guide **did not execute Maven/Java builds inside the content workspace**; code is provided for learners to assemble in their own lab workspace.

### 13.4 Maven structure

```text
external-boundary-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── ExternalBoundaryLab.java
```

### 13.5 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>external-boundary-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.19.2</version>
        </dependency>

        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency versions illustrate API usage rather than guaranteeing compliance with your production security policy. Update via your dependency BOM and scan for CVEs before production adoption.

## 14. Java 17 — Class Skeleton, Local Transaction, and RabbitMQ Handoff

**Assembly instructions:** concatenate **all Java blocks across Sections 14–16** in sequence into one file `src/main/java/demo/ExternalBoundaryLab.java`. Section 14.1 opens the class, and the final block of Section 16 closes it. Do not duplicate class names or insert extra `package` lines.

### 14.1 Imports, models, local and provider connections

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ExternalBoundaryLab {

    private static final String PREFIX = "lab.external.009.";
    private static final String WORK = PREFIX + "work.q";
    private static final String DLX = PREFIX + "dead.x";
    private static final String DLQ = PREFIX + "dead.q";
    private static final String DEAD_KEY = "invalid";
    private static final String HANDLER = "external-shipment-v1";

    // H2 files separate and durable across Java process restarts.
    private static final String LOCAL_DB =
            "jdbc:h2:file:./external-009-local-db";
    private static final String PROVIDER_DB =
            "jdbc:h2:file:./external-009-provider-db";

    private static final ObjectMapper JSON =
            new ObjectMapper();
    private static final HttpClient HTTP =
            HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();
    private static final int MAX_ATTEMPTS = 6;

    private record Event(
            String eventId, String orderId) {}

    private record Claim(
            String operationId,
            String eventId,
            String requestJson,
            String previousStatus,
            int attempt) {}

    private static final class InvalidEvent
            extends RuntimeException {
        InvalidEvent(String reason) {
            super(reason);
        }
    }

    private static String env(String key, String fallback) {
        String v = System.getenv(key);
        return v == null || v.isBlank() ? fallback : v;
    }

    private static ConnectionFactory rabbitFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static Connection local() throws SQLException {
        return DriverManager.getConnection(LOCAL_DB, "sa", "");
    }

    private static Connection provider() throws SQLException {
        return DriverManager.getConnection(PROVIDER_DB, "sa", "");
    }

    private static String baseUrl() {
        return env("LAB_PROVIDER_URL",
                "http://127.0.0.1:8787");
    }

    private static void validateId(
            String label, String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,120}")) {
            throw new InvalidEvent(
                    label + ": INVALID_IDENTIFIER");
        }
    }

    private static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(bytes));
        } catch (Exception e) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", e);
        }
    }

    private static String operationId(String eventId) {
        return "ship-" + eventId;
    }

    private static String requestJson(
            String opId, String orderId) {
        // IDs already validated; synthetic lab input only.
        return """
            {"operationId":"%s","orderId":"%s"}
            """.formatted(opId, orderId).trim();
    }
```

### 14.2 Setup RabbitMQ topology and local H2 schema

```java
    private static void setup(Channel ch)
            throws Exception {

        ch.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        ch.queueDeclare(
                DLQ, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueBind(DLQ, DLX, DEAD_KEY);

        ch.queueDeclare(
                WORK, true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY
                ));

        try (Connection db = local();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS consumer_inbox(
                    handler_name VARCHAR(100) NOT NULL,
                    event_id VARCHAR(128) NOT NULL,
                    body_sha256 VARCHAR(64) NOT NULL,
                    PRIMARY KEY(handler_name, event_id)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS shipping_requests(
                    event_id VARCHAR(128) PRIMARY KEY,
                    order_id VARCHAR(128) NOT NULL,
                    status VARCHAR(32) NOT NULL,
                    provider_ref VARCHAR(180)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS external_outbox(
                    operation_id VARCHAR(150) PRIMARY KEY,
                    event_id VARCHAR(128) NOT NULL UNIQUE,
                    request_json VARCHAR(2048) NOT NULL,
                    request_sha256 VARCHAR(64) NOT NULL,
                    status VARCHAR(24) NOT NULL,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    next_attempt_at TIMESTAMP NOT NULL,
                    lease_until TIMESTAMP,
                    last_error_code VARCHAR(80),
                    updated_at TIMESTAMP NOT NULL
                )
                """);
        }

        System.out.println(
                "RabbitMQ topology and LOCAL H2 schema ready.");
        System.out.println(
                "Provider schema created in server mode.");
    }

    private static Event parseEvent(
            byte[] body, String messageId) {

        final JsonNode root;
        try {
            root = JSON.readTree(body);
        } catch (JsonProcessingException e) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception e) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (root == null || !root.isObject()
                || !"shipment.requested".equals(
                    root.path("eventType").asText())
                || root.path("schemaVersion").asInt(-1) != 1) {
            throw new InvalidEvent(
                    "INVALID_EVENT_CONTRACT");
        }

        String eventId =
                root.path("eventId").asText("");
        String orderId =
                root.path("orderId").asText("");
        validateId("eventId", eventId);
        validateId("orderId", orderId);

        if (!eventId.equals(messageId)) {
            throw new InvalidEvent("MESSAGE_ID_MISMATCH");
        }
        return new Event(eventId, orderId);
    }

    private static void publish(
            com.rabbitmq.client.Connection broker,
            String eventId, String orderId,
            boolean malformed) throws Exception {

        validateId("eventId", eventId);
        validateId("orderId", orderId);

        String body = malformed
                ? "{\"eventId\":"
                : """
                  {"eventId":"%s","orderId":"%s",
                   "eventType":"shipment.requested",
                   "schemaVersion":1}
                  """.formatted(eventId, orderId).trim();

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .type("shipment.requested")
                        .build();

        try (Channel ch = broker.createChannel()) {
            ch.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            ch.addReturnListener(
                    (code, replyText, exchange, route, p, b) -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN " + replyText);
            });

            ch.basicPublish(
                    "", WORK, true, props,
                    body.getBytes(StandardCharsets.UTF_8));
            ch.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Unroutable publish.");
            }
            System.out.println(
                    "PUBLISH CONFIRMED eventId=" + eventId
                    + " malformed=" + malformed);
        }
    }
```

**Note:** the inbound message's publisher confirm ACK never proves the provider ran. The demo sends one message sequentially waiting for confirm; production needs a durable producer outbox, bounded in-flight confirms, mandatory/`basic.return`, and safe retries.

### 14.3 Atomic handoff: inbox + local request + outbox

```java
    private static boolean handoffOnce(
            Event event, byte[] raw) throws SQLException {

        String bodyHash = sha256(raw);
        String opId = operationId(event.eventId());
        String request = requestJson(opId, event.orderId());
        String requestHash = sha256(
                request.getBytes(StandardCharsets.UTF_8));

        try (Connection db = local()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement in = db.prepareStatement("""
                        INSERT INTO consumer_inbox(
                            handler_name, event_id, body_sha256
                        ) VALUES (?, ?, ?)
                        """)) {

                    in.setString(1, HANDLER);
                    in.setString(2, event.eventId());
                    in.setString(3, bodyHash);
                    in.executeUpdate();
                }

                try (PreparedStatement localRequest =
                        db.prepareStatement("""
                        INSERT INTO shipping_requests(
                            event_id, order_id, status
                        ) VALUES (?, ?, 'PENDING_EXTERNAL')
                        """)) {

                    localRequest.setString(1, event.eventId());
                    localRequest.setString(2, event.orderId());
                    localRequest.executeUpdate();
                }

                try (PreparedStatement out =
                        db.prepareStatement("""
                        INSERT INTO external_outbox(
                            operation_id, event_id,
                            request_json, request_sha256,
                            status, next_attempt_at, updated_at
                        ) VALUES (?,?,?,?,'PENDING',?,?)
                        """)) {

                    Timestamp now =
                            Timestamp.from(Instant.now());

                    out.setString(1, opId);
                    out.setString(2, event.eventId());
                    out.setString(3, request);
                    out.setString(4, requestHash);
                    out.setTimestamp(5, now);
                    out.setTimestamp(6, now);
                    out.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException sql) {
                try {
                    db.rollback();
                } catch (SQLException rollbackError) {
                    sql.addSuppressed(rollbackError);
                }

                if ("23505".equals(sql.getSQLState())) {
                    // Unique violation from inbox or another table.
                    // Verify COMMITTED state before ACKing.
                    return verifyHandoff(
                            event, bodyHash, opId, requestHash);
                }
                throw sql;

            } catch (RuntimeException failure) {
                db.rollback();
                throw failure;
            }
        }
    }

    private static boolean verifyHandoff(
            Event event, String bodyHash,
            String opId, String requestHash)
            throws SQLException {

        try (Connection db = local()) {
            String oldHash;

            try (PreparedStatement ps = db.prepareStatement("""
                    SELECT body_sha256
                    FROM consumer_inbox
                    WHERE handler_name=? AND event_id=?
                    """)) {

                ps.setString(1, HANDLER);
                ps.setString(2, event.eventId());

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        // Conflict on another table, or broken state.
                        // NOT a normal benign duplicate.
                        throw new SQLException(
                                "Conflict without inbox marker",
                                "40001");
                    }
                    oldHash = rs.getString(1);
                }
            }

            if (!bodyHash.equals(oldHash)) {
                throw new InvalidEvent(
                        "EVENT_ID_COLLISION");
            }

            try (PreparedStatement ps = db.prepareStatement("""
                    SELECT r.order_id, o.request_sha256
                    FROM shipping_requests r
                    JOIN external_outbox o
                      ON o.event_id=r.event_id
                    WHERE r.event_id=? AND o.operation_id=?
                    """)) {

                ps.setString(1, event.eventId());
                ps.setString(2, opId);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException(
                                "Inbox marker but no durable intent",
                                "40001");
                    }

                    if (!event.orderId().equals(rs.getString(1))
                            || !requestHash.equals(
                                rs.getString(2))) {
                        throw new InvalidEvent(
                                "OUTBOX_INTENT_COLLISION");
                    }
                }
            }

            // Marker, request, and outbox are all COMMITTED.
            return false; // duplicate inbound.
        }
    }
```

**Guarantees within lab scope:** for a new event, all three inserts share one transaction; any SQL fault rolls back all three. On redelivery of the same `eventId`, the duplicate path checks both payload hash **and** outbox intent before ACKing without generating another operation. A unique violation on another table does not automatically mean duplicate; without a committed inbox marker, retry or investigate instead of ACKing.

### 14.4 Consume: ACK after COMMIT, never call HTTP inside listener

```java
    private static void consumeOne(
            Channel ch, boolean holdBeforeAck)
            throws Exception {

        GetResponse d = ch.basicGet(WORK, false);

        if (d == null) {
            System.out.println(
                    "No Ready message in work queue.");
            return;
        }

        long tag = d.getEnvelope().getDeliveryTag();
        String messageId = d.getProps().getMessageId();

        System.out.println(
                "RECEIVED messageId=" + messageId
                + " redelivered="
                + d.getEnvelope().isRedeliver());

        try {
            Event event = parseEvent(
                    d.getBody(), messageId);

            boolean created = handoffOnce(
                    event, d.getBody());

            System.out.println(
                    "LOCAL COMMIT: outbox created=" + created
                    + " operationId=" + operationId(event.eventId()));

            if (holdBeforeAck) {
                System.out.println(
                    "AFTER LOCAL COMMIT, BEFORE RabbitMQ ACK.");
                System.out.println(
                    "Ctrl+C to simulate crash; "
                    + "Enter to ACK normally.");

                int input = System.in.read();

                if (input < 0) {
                    throw new IOException(
                            "Noninteractive stdin; leave unacked");
                }
            }

            ch.basicAck(tag, false);
            System.out.println(
                    "ACK after durable handoff.");

        } catch (InvalidEvent invalid) {
            System.err.println(
                    "PERMANENT messageId=" + messageId
                    + " code=" + invalid.getMessage());

            ch.basicReject(tag, false);

        } catch (SQLException transientDb) {
            System.err.println(
                    "LOCAL DB failed/COMMIT outcome unknown: "
                    + transientDb.getSQLState());

            // Single command invocation; no hot loop.
            ch.basicNack(tag, false, true);

            System.err.println(
                    "Requeued once; production requires "
                    + "bounded delayed retry/backoff.");
        }
    }
```

**Post-COMMIT crash explanation:** killing the process while paused in `consume-hold` leaves `consumer_inbox` and `external_outbox` committed in the local DB. The broker requeues once it detects the closed channel/connection; on the next delivery, `handoffOnce` returns `created=false`, while the dispatcher still has exactly one operation to process.

**Practice note:** `System.in.read()` requires an interactive terminal. When executed under an IDE/CI with closed stdin, it throws `IOException` and closes the channel before ACK, causing redelivery—do not misinterpret that as broken duplicate detection. If local DB `COMMIT` reports `UNKNOWN`, the code refuses to ACK; the next delivery verifies unique keys and local intent before any external POST runs.

## 15. Java 17 — HTTP Mock with Separate Provider Database

The mock provider lets us test "**shipment created yet HTTP response dropped**." It maintains `provider_shipments` inside a **provider database**, completely outside the local database transaction.

### 15.1 HTTP response helper and provider schema

```java
    private static void sendJson(
            HttpExchange ex, int status, String json)
            throws IOException {

        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        ex.sendResponseHeaders(status, bytes.length);

        try (var out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static void providerSchema()
            throws SQLException {

        try (Connection db = provider();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS provider_shipments(
                    operation_id VARCHAR(150) PRIMARY KEY,
                    payload_sha256 VARCHAR(64) NOT NULL,
                    provider_ref VARCHAR(180) NOT NULL,
                    status VARCHAR(24) NOT NULL
                )
                """);
        }
    }

    private static String successJson(
            String opId, String providerRef) {

        return """
            {"operationId":"%s","providerRef":"%s",
             "status":"SUCCEEDED"}
            """.formatted(opId, providerRef).trim();
    }
```

### 15.2 `POST /operations`: unique key and deliberate response drop

```java
    private static void handlePost(
            HttpExchange ex,
            AtomicBoolean dropFirstNewResponse)
            throws Exception {

        String idempotencyKey = ex.getRequestHeaders()
                .getFirst("Idempotency-Key");

        if (idempotencyKey == null
                || !idempotencyKey.matches(
                    "[A-Za-z0-9._-]{1,150}")) {

            sendJson(ex, 400,
                    "{\"error\":\"INVALID_IDEMPOTENCY_KEY\"}");
            return;
        }

        byte[] bytes = ex.getRequestBody().readAllBytes();
        JsonNode root;

        try {
            root = JSON.readTree(bytes);
        } catch (JsonProcessingException invalid) {
            sendJson(ex, 422,
                    "{\"error\":\"INVALID_JSON\"}");
            return;
        }

        if (root == null || !root.isObject()
                || !idempotencyKey.equals(
                        root.path("operationId").asText(""))
                || !root.path("orderId").asText("")
                        .matches("[A-Za-z0-9._-]{1,120}")) {

            sendJson(ex, 422,
                    "{\"error\":\"CONTRACT_MISMATCH\"}");
            return;
        }

        String fingerprint = sha256(bytes);
        String providerRef = "tracking-" + idempotencyKey;
        boolean created = false;

        try (Connection db = provider()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement insert =
                        db.prepareStatement("""
                        INSERT INTO provider_shipments(
                            operation_id, payload_sha256,
                            provider_ref, status
                        ) VALUES (?,?,?,'SUCCEEDED')
                        """)) {

                    insert.setString(1, idempotencyKey);
                    insert.setString(2, fingerprint);
                    insert.setString(3, providerRef);
                    insert.executeUpdate();
                }

                db.commit();
                created = true;

            } catch (SQLException duplicateOrError) {
                db.rollback();

                if (!"23505".equals(
                        duplicateOrError.getSQLState())) {
                    throw duplicateOrError;
                }

                // Unique key already exists:
                // only an idempotent duplicate if payload matches identically.
                try (PreparedStatement query =
                        db.prepareStatement("""
                        SELECT payload_sha256
                        FROM provider_shipments
                        WHERE operation_id=?
                        """)) {

                    query.setString(1, idempotencyKey);

                    try (ResultSet rs = query.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                    "Provider unique state missing");
                        }

                        if (!fingerprint.equals(
                                rs.getString(1))) {
                            sendJson(ex, 409,
                                    "{\"error\":\"KEY_PAYLOAD_MISMATCH\"}");
                            return;
                        }
                    }
                }
            }
        }

        if (created
                && dropFirstNewResponse.compareAndSet(
                    true, false)) {

            // Core of the lab:
            // provider COMMITs cleanly then kills the response.
            System.out.println(
                    "REMOTE EFFECT COMMITTED operationId="
                    + idempotencyKey
                    + " then HTTP RESPONSE DROPPED");

            ex.close(); // Caller receives IOException/timeout.
            return;
        }

        sendJson(ex, created ? 201 : 200,
                successJson(idempotencyKey, providerRef));
    }
```

This demonstrates genuine **provider-side idempotency**: `PRIMARY KEY(operation_id)` guards the effect while the payload hash stops key reuse across distinct requests. Re-POSTing key O1 with the exact same request returns `200` without creating a second shipment. Same key with a mismatched payload returns `409` for investigation.

### 15.3 `GET /operations/{operationId}`: reconciliation

```java
    private static void handleGet(
            HttpExchange ex,
            String opId) throws Exception {

        if (!opId.matches("[A-Za-z0-9._-]{1,150}")) {
            sendJson(ex, 400,
                    "{\"error\":\"BAD_OPERATION_ID\"}");
            return;
        }

        try (Connection db = provider();
             PreparedStatement ps = db.prepareStatement("""
                 SELECT provider_ref, status
                 FROM provider_shipments
                 WHERE operation_id=?
                 """)) {

            ps.setString(1, opId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    sendJson(ex, 404,
                            "{\"status\":\"NOT_FOUND\"}");
                    return;
                }

                String providerRef = rs.getString(1);
                String status = rs.getString(2);

                if (!"SUCCEEDED".equals(status)) {
                    sendJson(ex, 202,
                            "{\"status\":\"PROCESSING\"}");
                    return;
                }

                sendJson(ex, 200,
                        successJson(opId, providerRef));
            }
        }
    }

    private static void runServer(boolean dropFirst)
            throws Exception {

        providerSchema();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8787), 0);

        AtomicBoolean drop =
                new AtomicBoolean(dropFirst);

        server.createContext("/operations", ex -> {
            try {
                String method = ex.getRequestMethod();
                String path = ex.getRequestURI().getPath();

                if ("POST".equals(method)
                        && "/operations".equals(path)) {
                    handlePost(ex, drop);

                } else if ("GET".equals(method)
                        && path.startsWith("/operations/")) {
                    handleGet(
                            ex,
                            path.substring(
                                    "/operations/".length()));

                } else {
                    sendJson(ex, 404,
                            "{\"error\":\"NOT_FOUND\"}");
                }

            } catch (Exception error) {
                System.err.println(
                        "PROVIDER INTERNAL ERROR "
                        + error.getClass().getSimpleName());

                try {
                    sendJson(ex, 500,
                            "{\"error\":\"INTERNAL\"}");
                } catch (IOException ignored) {
                    // Client closed connection; outcome may be UNKNOWN.
                }

            } finally {
                ex.close();
            }
        });

        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> server.stop(0)));

        server.start();

        System.out.println(
                "Mock provider listening on 127.0.0.1:8787");
        System.out.println(
                "drop first NEW operation response=" + dropFirst);
        System.out.println(
                "Ctrl+C to stop this server.");

        new CountDownLatch(1).await();
    }
```

### 15.4 Limitations of the mock provider

- GET queries a local DB, providing near **read-after-write consistency**. Real providers may exhibit eventual consistency or slow 202 async workflows.
- Dedupe keys persist for the lifetime of the lab DB; real providers enforce **idempotency-key TTLs** potentially shorter than DLQ replay horizons.
- Mock performs no auth, signing, quotas, tenant/partner checks, or request size limits—mandatory in production.
- `server-drop-first` drops **only the first new operation's response** per server start. If the HTTP client auto-retries POST with the same key, the provider returns idempotent `200`, leading the outbox straight to one `DONE`.
- The mock inserts a single provider record; it does **not** simulate multi-step workflows, external settlements, shipment cancellations, or real irreversible side effects.

## 16. Java 17 — Outbox Dispatcher, Reconciler, and CLI

### 16.1 Claim operation with lease and COMMIT before HTTP

```java
    private static Claim claimOne(String expectedStatus)
            throws SQLException {

        Timestamp now = Timestamp.from(Instant.now());
        Timestamp lease = Timestamp.from(
                Instant.now().plusSeconds(30));

        try (Connection db = local()) {
            db.setAutoCommit(false);

            try {
                // Previous worker may have sent HTTP and crashed.
                // LEASE_EXPIRED -> RECONCILE instead of immediate POST.
                try (PreparedStatement expired =
                        db.prepareStatement("""
                        UPDATE external_outbox
                        SET status='RECONCILE',
                            lease_until=NULL,
                            next_attempt_at=?,
                            last_error_code='LEASE_EXPIRED',
                            updated_at=?
                        WHERE status='IN_FLIGHT'
                          AND lease_until < ?
                        """)) {

                    expired.setTimestamp(1, now);
                    expired.setTimestamp(2, now);
                    expired.setTimestamp(3, now);
                    expired.executeUpdate();
                }

                String operationId;
                String eventId;
                String request;
                int previousAttempts;

                try (PreparedStatement find =
                        db.prepareStatement("""
                        SELECT operation_id, event_id,
                               request_json, attempt_count
                        FROM external_outbox
                        WHERE status=?
                          AND next_attempt_at <= ?
                        ORDER BY next_attempt_at, updated_at
                        LIMIT 1
                        """)) {

                    find.setString(1, expectedStatus);
                    find.setTimestamp(2, now);

                    try (ResultSet rs = find.executeQuery()) {
                        if (!rs.next()) {
                            db.commit();
                            return null;
                        }

                        operationId = rs.getString(1);
                        eventId = rs.getString(2);
                        request = rs.getString(3);
                        previousAttempts = rs.getInt(4);
                    }
                }

                // Conditional UPDATE acts as atomic lab claim.
                // Concurrent production workers need fencing.
                try (PreparedStatement update =
                        db.prepareStatement("""
                        UPDATE external_outbox
                        SET status='IN_FLIGHT',
                            attempt_count=attempt_count+1,
                            lease_until=?,
                            updated_at=?
                        WHERE operation_id=?
                          AND status=?
                        """)) {

                    update.setTimestamp(1, lease);
                    update.setTimestamp(2, now);
                    update.setString(3, operationId);
                    update.setString(4, expectedStatus);

                    if (update.executeUpdate() != 1) {
                        db.rollback();
                        return null;
                    }
                }

                db.commit();
                return new Claim(
                        operationId, eventId,
                        request, expectedStatus,
                        previousAttempts + 1);

            } catch (SQLException | RuntimeException failure) {
                db.rollback();
                throw failure;
            }
        }
    }

    private static long backoffSeconds(Claim claim) {
        // Deterministic lab backoff; production adds jitter.
        long delay = 1L << Math.min(claim.attempt(), 5);
        return Math.min(30L, delay);
    }
```

**Note:** the lab claim runs one command at a time; conditional update guards simple transitions from the same status. It **lacks** `claim_version` fencing or heartbeats blocking stale workers after lease expiration. Production pairs `FOR UPDATE SKIP LOCKED` + fencing tokens with lock/lease metrics and provider idempotency.

### 16.2 Separate finalize transaction updating business state

```java
    private static void finishClaim(
            Claim claim,
            String state,
            String errorCode,
            String providerRef,
            long delaySeconds) throws SQLException {

        Timestamp now = Timestamp.from(Instant.now());
        Timestamp next = Timestamp.from(
                Instant.now().plusSeconds(delaySeconds));

        try (Connection db = local()) {
            db.setAutoCommit(false);

            try {
                int updated;

                try (PreparedStatement out =
                        db.prepareStatement("""
                        UPDATE external_outbox
                        SET status=?,
                            lease_until=NULL,
                            next_attempt_at=?,
                            last_error_code=?,
                            updated_at=?
                        WHERE operation_id=?
                          AND status='IN_FLIGHT'
                        """)) {

                    out.setString(1, state);
                    out.setTimestamp(2, next);
                    out.setString(3, errorCode);
                    out.setTimestamp(4, now);
                    out.setString(5, claim.operationId());
                    updated = out.executeUpdate();
                }

                if (updated != 1) {
                    throw new SQLException(
                            "Stale claim or missing operation",
                            "40001");
                }

                if ("DONE".equals(state)) {
                    // ONLY when provider confirmed terminal success:
                    try (PreparedStatement req =
                            db.prepareStatement("""
                            UPDATE shipping_requests
                            SET status='COMPLETED',
                                provider_ref=?
                            WHERE event_id=?
                            """)) {

                        req.setString(1, providerRef);
                        req.setString(2, claim.eventId());
                        if (req.executeUpdate() != 1) {
                            throw new SQLException(
                                    "Local shipping request missing",
                                    "40001");
                        }
                    }

                } else if ("NEEDS_REVIEW".equals(state)) {
                    try (PreparedStatement req =
                            db.prepareStatement("""
                            UPDATE shipping_requests
                            SET status='NEEDS_REVIEW'
                            WHERE event_id=?
                            """)) {

                        req.setString(1, claim.eventId());
                        req.executeUpdate();
                    }
                }

                db.commit();

                System.out.println(
                        "OUTBOX operationId=" + claim.operationId()
                        + " state=" + state
                        + " errorCode=" + errorCode);

            } catch (SQLException | RuntimeException failure) {
                db.rollback();
                throw failure;
            }
        }
    }

    private static void nextState(
            Claim claim, String state,
            String code, long delaySeconds)
            throws SQLException {

        finishClaim(
                claim, state, code, null, delaySeconds);
    }
```

If local DB fails while recording `DONE` after remote success, the row stays `IN_FLIGHT`. When the lease expires, `claimOne` transitions it to `RECONCILE` so a worker GETs status. **Never** treat a finalize failure as proof the provider did not COMMIT.

### 16.3 HTTP client and verifying provider responses

```java
    private static HttpResponse<String> postOperation(
            Claim claim)
            throws IOException, InterruptedException {

        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(baseUrl() + "/operations"))
                .timeout(Duration.ofSeconds(4))
                .header("Content-Type", "application/json")
                .header(
                        "Idempotency-Key",
                        claim.operationId())
                .POST(HttpRequest.BodyPublishers.ofString(
                        claim.requestJson(),
                        StandardCharsets.UTF_8))
                .build();

        return HTTP.send(
                req, HttpResponse.BodyHandlers.ofString());
    }

    private static HttpResponse<String> queryOperation(
            String operationId)
            throws IOException, InterruptedException {

        if (operationId == null || !operationId.matches(
                "[A-Za-z0-9._-]{1,150}")) {
            throw new InvalidEvent("INVALID_OPERATION_ID");
        }

        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(
                        baseUrl() + "/operations/" + operationId))
                .timeout(Duration.ofSeconds(4))
                .GET()
                .build();

        return HTTP.send(
                req, HttpResponse.BodyHandlers.ofString());
    }

    private static String verifiedProviderRef(
            String expectedOp,
            HttpResponse<String> response) {

        try {
            JsonNode result = JSON.readTree(response.body());

            if (result == null
                    || !expectedOp.equals(
                            result.path("operationId").asText(""))
                    || !"SUCCEEDED".equals(
                            result.path("status").asText(""))) {
                return null;
            }

            String ref =
                    result.path("providerRef").asText("");

            return ref.isBlank() ? null : ref;

        } catch (Exception malformedResponse) {
            return null;
        }
    }
```

**Never check status=200 alone:** verify the response body carries matching `operationId` and terminal status. On unparseable or mismatched bodies, **never** mark `DONE`. Real providers also require validating authentication/signatures, amount/currency/tenant/partner accounts, and full body contract fields.

### 16.4 Dispatching one `PENDING` outbox row

```java
    private static void dispatchOnce()
            throws SQLException {

        Claim claim = claimOne("PENDING");

        if (claim == null) {
            System.out.println(
                    "No due PENDING operation.");
            return;
        }

        if (claim.attempt() > MAX_ATTEMPTS) {
            nextState(
                    claim, "NEEDS_REVIEW",
                    "POST_ATTEMPT_BUDGET", 0);
            return;
        }

        System.out.println(
                "POST operationId=" + claim.operationId()
                + " attempt=" + claim.attempt());

        try {
            HttpResponse<String> response =
                    postOperation(claim);

            int status = response.statusCode();

            if (status == 200 || status == 201) {
                String ref = verifiedProviderRef(
                        claim.operationId(), response);

                if (ref != null) {
                    finishClaim(
                            claim, "DONE", null, ref, 0);
                    return;
                }

                // HTTP 200/201 lacking confirmed terminal success
                // in body is insufficient for DONE.
                nextState(
                        claim, "RECONCILE",
                        "NONTERMINAL_OR_INVALID_SUCCESS_BODY",
                        backoffSeconds(claim));
                return;
            }

            if (status == 202 || status == 408
                    || status == 429 || status >= 500) {

                // Provider may have received/COMMITTED request.
                nextState(
                        claim, "RECONCILE",
                        "HTTP_" + status,
                        backoffSeconds(claim));
                return;
            }

            if (status == 409) {
                // Provider key collision or business conflict:
                // DO NOT assume identical-payload success.
                nextState(
                        claim, "NEEDS_REVIEW",
                        "HTTP_409_CONFLICT", 0);
                return;
            }

            // 400/401/403/404/422: avoid hot retries;
            // admins/contracts must investigate.
            nextState(
                    claim, "NEEDS_REVIEW",
                    "HTTP_" + status, 0);

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();

            // HTTP request may have reached provider.
            nextState(
                    claim, "RECONCILE",
                    "HTTP_INTERRUPTED_UNKNOWN",
                    backoffSeconds(claim));

        } catch (IOException network) {
            // server-drop-first case:
            // remote COMMIT succeeded while HTTP response dropped.
            System.err.println(
                    "HTTP outcome UNKNOWN: "
                    + network.getClass().getSimpleName());

            nextState(
                    claim, "RECONCILE",
                    "HTTP_IO_UNKNOWN",
                    backoffSeconds(claim));
        }
    }
```

In the lab, any post-POST `IOException` safely classifies as **`UNKNOWN`**. While `IOException` covers pre-send DNS/connect failures too, conservative classification avoids false negatives assuming "the remote never ran." Re-enabling retries relies on **querying by operation ID or provider idempotency contracts**.

### 16.5 Reconciling uncertain HTTP responses

```java
    private static void reconcileOnce()
            throws SQLException {

        Claim claim = claimOne("RECONCILE");

        if (claim == null) {
            System.out.println(
                    "No due RECONCILE operation.");
            return;
        }

        System.out.println(
                "GET provider status for "
                + claim.operationId());

        try {
            HttpResponse<String> response =
                    queryOperation(claim.operationId());

            int status = response.statusCode();

            if (status == 200) {
                String ref = verifiedProviderRef(
                        claim.operationId(), response);

                if (ref != null) {
                    finishClaim(
                            claim, "DONE", null, ref, 0);
                    return;
                }
            }

            if (status == 404) {
                // ONLY under mock provider (GET strong consistency):
                // 404 implies absent operation, safe to re-POST
                // WITH THE SAME idempotency key.
                if (claim.attempt() >= MAX_ATTEMPTS) {
                    nextState(
                            claim, "NEEDS_REVIEW",
                            "NOT_FOUND_BUDGET_EXHAUSTED", 0);
                } else {
                    nextState(
                            claim, "PENDING",
                            "NOT_FOUND_SAFE_TO_RETRY",
                            backoffSeconds(claim));
                }
                return;
            }

            // 202/nonterminal, 5xx, or bad response:
            // insufficient evidence to mark DONE or resend.
            String next = claim.attempt() >= MAX_ATTEMPTS
                    ? "NEEDS_REVIEW" : "RECONCILE";

            nextState(
                    claim, next,
                    "STATUS_" + status,
                    backoffSeconds(claim));

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();

            nextState(
                    claim, "RECONCILE",
                    "STATUS_QUERY_INTERRUPTED",
                    backoffSeconds(claim));

        } catch (IOException network) {
            String next = claim.attempt() >= MAX_ATTEMPTS
                    ? "NEEDS_REVIEW" : "RECONCILE";

            nextState(
                    claim, next,
                    "STATUS_QUERY_IO",
                    backoffSeconds(claim));
        }
    }
```

**Correctness caveat:** only strong status contracts (like the mock: durable writes and read-consistent GETs) permit treating `404` as grounds to resend. Against eventual-consistency APIs, an immediate post-timeout `404` is **insufficient**—stay in `RECONCILE` or wait past documented consistency/settlement lags. `NEEDS_REVIEW` does not mean the operation failed; it indicates automatic decisions are no longer safe.

### 16.6 Inspecting local state and provider status

```java
    private static void inspect(
            Channel ch) throws Exception {

        for (String queue : new String[] {WORK, DLQ}) {
            AMQP.Queue.DeclareOk info =
                    ch.queueDeclarePassive(queue);

            System.out.printf(
                    "%s Ready=%d consumers=%d%n",
                    queue,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (Connection db = local();
             Statement st = db.createStatement()) {

            try (ResultSet rs = st.executeQuery("""
                    SELECT handler_name, event_id, body_sha256
                    FROM consumer_inbox ORDER BY event_id
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                        "INBOX %s eventId=%s hash=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getString(3));
                }
            }

            try (ResultSet rs = st.executeQuery("""
                    SELECT event_id, order_id, status,
                           provider_ref
                    FROM shipping_requests
                    ORDER BY event_id
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                        "LOCAL REQUEST eventId=%s orderId=%s "
                        + "status=%s providerRef=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getString(3),
                        rs.getString(4));
                }
            }

            try (ResultSet rs = st.executeQuery("""
                    SELECT operation_id, event_id, status,
                           attempt_count, last_error_code,
                           next_attempt_at, lease_until
                    FROM external_outbox
                    ORDER BY operation_id
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                        "OUTBOX op=%s eventId=%s status=%s "
                        + "attempt=%d error=%s next=%s lease=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getString(3),
                        rs.getInt(4),
                        rs.getString(5),
                        rs.getTimestamp(6),
                        rs.getTimestamp(7));
                }
            }
        }

        System.out.println(
                "RabbitMQ passive count means Ready only; "
                + "Unacked via Management UI/CLI.");
    }

    private static void providerStatus(
            String opId) throws Exception {

        HttpResponse<String> response =
                queryOperation(opId);

        System.out.println(
                "PROVIDER GET statusCode="
                + response.statusCode());
        System.out.println(
                "PROVIDER body=" + response.body());
    }

    private static void inspectDead(Channel ch)
            throws Exception {

        // NOT read-only: pulls one delivery from DLQ.
        GetResponse d = ch.basicGet(DLQ, false);

        if (d == null) {
            System.out.println(
                    "DLQ has no Ready message.");
            return;
        }

        long tag = d.getEnvelope().getDeliveryTag();

        try {
            System.out.println(
                    "DLQ messageId=" + d.getProps().getMessageId());

            // Print body ONLY on synthetic lab data.
            System.out.println(
                    "Synthetic body="
                    + new String(
                        d.getBody(), StandardCharsets.UTF_8));

            Map<String, Object> headers =
                    d.getProps().getHeaders();

            if (headers != null) {
                System.out.println(
                        "x-death=" + headers.get("x-death"));
                System.out.println(
                        "x-first-death-reason="
                        + headers.get("x-first-death-reason"));
            }

        } finally {
            // Retain message for investigation,
            // though redelivery state still changes.
            ch.basicNack(tag, false, true);
        }
    }
```

### 16.7 Main: selecting mode from the CLI

```java
    private static void usage() {
        System.out.println("""
            Usage:
              ExternalBoundaryLab setup
              ExternalBoundaryLab publish <eventId> <orderId>
              ExternalBoundaryLab publish-bad <eventId>
              ExternalBoundaryLab consume-once
              ExternalBoundaryLab consume-hold
              ExternalBoundaryLab server
              ExternalBoundaryLab server-drop-first
              ExternalBoundaryLab dispatch-once
              ExternalBoundaryLab reconcile-once
              ExternalBoundaryLab provider-status <operationId>
              ExternalBoundaryLab inspect
              ExternalBoundaryLab inspect-dead
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 0 || args.length > 3) {
            usage();
            return;
        }

        String mode = args[0];

        if ((mode.equals("publish") && args.length != 3)
                || ((mode.equals("publish-bad")
                     || mode.equals("provider-status"))
                    && args.length != 2)
                || (!mode.equals("publish")
                    && !mode.equals("publish-bad")
                    && !mode.equals("provider-status")
                    && args.length != 1)) {
            usage();
            return;
        }

        switch (mode) {
            case "server" -> runServer(false);
            case "server-drop-first" -> runServer(true);
            case "dispatch-once" -> dispatchOnce();
            case "reconcile-once" -> reconcileOnce();
            case "provider-status" ->
                    providerStatus(args[1]);

            default -> {
                try (com.rabbitmq.client.Connection broker =
                            rabbitFactory().newConnection();
                     Channel ch = broker.createChannel()) {

                    switch (mode) {
                        case "setup" -> setup(ch);

                        case "publish" ->
                                publish(
                                    broker, args[1], args[2],
                                    false);

                        case "publish-bad" ->
                                publish(
                                    broker, args[1],
                                    "synthetic-order", true);

                        case "consume-once" ->
                                consumeOne(ch, false);

                        case "consume-hold" ->
                                consumeOne(ch, true);

                        case "inspect" -> inspect(ch);
                        case "inspect-dead" -> inspectDead(ch);

                        default -> usage();
                    }
                }
            }
        }
    }
}
```

### 16.8 Known limitations of the lab code

- **Single dispatcher at a time**: omits production-grade fencing tokens, heartbeats, worker pools, and multi-node recovery.
- `MAX_ATTEMPTS` counts **total claims** (including reconcile queries), not just side-effecting POSTs. Production separates POST attempts, GET polls, and overall deadlines.
- Backoff uses deterministic delays for repeatable tests; production adds jitter, `Retry-After`, rate limiting, circuit breakers, and provider-specific budgets.
- `GET 404 → PENDING` is valid solely because the **mock provider enforces strong consistency** and durable keys; real providers may be eventually consistent.
- Local H2 and provider H2 are two separate transaction domains—no distributed commit, no system-wide exactly-once.
- `finishClaim` omits `claim_version`; an old worker could overwrite state after lease expiry. Production adds fencing/conditional versions per Section 9.4.
- Omits external auth/signing/PII handling, event schema migrations, and full saga compensation.
- Classic source queue uses at-most-once DLX, and `basicGet` inspection mutates delivery state.
- No full build/run was executed when writing this guide; learners compile and run in their own lab setup.

## 17. Running the Lab Across Failure Scenarios

### 17.1 Test RabbitMQ connection settings

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ test password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ test password"
```

When using default `guest/guest` on localhost RabbitMQ, you may omit `USER`/`PASS` env vars to use lab defaults; default RabbitMQ configurations allow `guest` over loopback only. Never use default passwords or commit credentials to Git in production.

### 17.2 Setup topology and local schema

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=setup

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect
```

Expected on fresh databases/queues:

```text
RabbitMQ topology and LOCAL H2 schema ready.
Provider schema created in server mode.
lab.external.009.work.q Ready=0 consumers=0
lab.external.009.dead.q Ready=0 consumers=0
```

If queues already exist with mismatched arguments, the broker throws `406 PRECONDITION_FAILED`; **never delete queues carrying production data to resolve this**—use an isolated lab vhost or prefix.

### 17.3 Scenario A — Local handoff succeeds, external not yet called

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-001 order-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect
```

Example output:

```text
PUBLISH CONFIRMED eventId=evt-ship-001 malformed=false
RECEIVED messageId=evt-ship-001 redelivered=false
LOCAL COMMIT: outbox created=true operationId=ship-evt-ship-001
ACK after durable handoff.
LOCAL REQUEST eventId=evt-ship-001 orderId=order-001 status=PENDING_EXTERNAL
OUTBOX op=ship-evt-ship-001 status=PENDING attempt=0
```

**PASS:** RabbitMQ Ready count dropped, yet **local request is NOT `COMPLETED`** and outbox stays `PENDING`. That is the core takeaway: **ACK after durable intent never equals partner shipment creation**.

### 17.4 Scenario B — Normal provider operation

Open **separate terminal 1** in the Maven project folder and run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=server
```

Keep the server terminal running. In **terminal 2**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=dispatch-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="provider-status ship-evt-ship-001"
```

Expected:

```text
POST operationId=ship-evt-ship-001 attempt=1
OUTBOX operationId=ship-evt-ship-001 state=DONE errorCode=null
LOCAL REQUEST ... status=COMPLETED providerRef=tracking-ship-evt-ship-001
PROVIDER GET statusCode=200
PROVIDER body={"operationId":"ship-evt-ship-001",...,"status":"SUCCEEDED"}
```

**PASS:** local outbox becomes `DONE` only after confirmed remote terminal success, never prematurely during `consume-once`.

### 17.5 Scenario C — Provider COMMITs, HTTP response drops

Stop the regular server with Ctrl+C in the **server terminal**. Restart in **drop-first** mode:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=server-drop-first
```

**Terminal 2:** use a **fresh event ID** so the provider hasn't seen this operation before:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-lost-001 order-lost-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=dispatch-once
```

In the **server terminal**, expect:

```text
REMOTE EFFECT COMMITTED operationId=ship-evt-ship-lost-001
then HTTP RESPONSE DROPPED
```

In the **dispatcher terminal**, expect:

```text
POST operationId=ship-evt-ship-lost-001 attempt=1
HTTP outcome UNKNOWN: IOException
OUTBOX operationId=ship-evt-ship-lost-001 state=RECONCILE
```

**If the Java HTTP client or network stack transparently retries POST inside that single call**, the provider returns `200` for the identical idempotency key and the dispatcher can land straight in `DONE`. That still **creates zero duplicate side effects**. Observing the `RECONCILE` branch specifically requires disabling transparent retries or dropping the socket cleanly—never mutate operation IDs just to force a "second call."

While the outbox sits in `RECONCILE`, run:

```bash
sleep 3

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=reconcile-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="provider-status ship-evt-ship-lost-001"
```

Expected:

```text
GET provider status for ship-evt-ship-lost-001
OUTBOX operationId=ship-evt-ship-lost-001 state=DONE
LOCAL REQUEST ... status=COMPLETED
PROVIDER GET statusCode=200
```

**PASS:** the remote effect persisted despite the lost POST response; local state switched to `DONE` strictly after **GET reconciliation confirmed it**. Provider DB holds **one row** for that operation ID via unique constraint. No new operation ID was ever created on timeout.

### 17.6 Scenario D — ACK lost after local COMMIT creates no extra outbox

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-ack-001 order-ack-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-hold
```

After console prints `LOCAL COMMIT` and `AFTER LOCAL COMMIT, BEFORE RabbitMQ ACK`, press **Ctrl+C** instead of Enter. Once RabbitMQ detects channel/connection closure, the delivery requeues.

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect
```

Expected:

```text
RECEIVED messageId=evt-ship-ack-001 redelivered=true
LOCAL COMMIT: outbox created=false operationId=ship-evt-ship-ack-001
ACK after durable handoff.
```

**PASS:** despite RabbitMQ redelivery, local inbox and outbox hold only one record each for the event, leaving one `PENDING` item for dispatch. On non-interactive stdin terminals, hold mode exits at EOF prior to ACK; inspect Ready/Unacked to verify queue state.

### 17.7 Scenario E — Malformed inbound message moves to quarantine

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish-bad evt-ship-bad-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect-dead
```

Expected log:

```text
PERMANENT messageId=evt-ship-bad-001 code=INVALID_JSON
DLQ messageId=evt-ship-bad-001
x-first-death-reason=rejected
```

**Zero outbox intents exist for invalid messages.** `inspect-dead` requeues the DLQ message rather than ACKing/deleting it, yet it is not read-only—**never run it against production quarantine queues**.

### 17.8 Scenario F — Provider unavailable from the start

Stop the mock provider, publish a fresh event, consume, and dispatch:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-down-001 order-down-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=dispatch-once
```

When connecting fails, the lab conservatively classifies the POST outcome as **`UNKNOWN`** and moves the outbox row to `RECONCILE`. Once the server starts again, `reconcile-once` typically receives `404` (strongly consistent mock) and transitions back to `PENDING` with delay. Run `dispatch-once` again with the same operation ID once due.

**Never drop outbox records** when a provider is down, and never hand-edit `RECONCILE` straight to `DONE` merely because the RabbitMQ queue looks empty.

### 17.9 Running PowerShell on Windows

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=publish evt-ship-001 order-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=consume-once"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=inspect"

# Separate server terminal:
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=server-drop-first"

# Separate dispatcher terminal:
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=dispatch-once"

Start-Sleep -Seconds 3

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=reconcile-once"
```

In `cmd.exe` or PowerShell, line continuation and quoting differ from Bash. These PowerShell examples keep **one command per line** and quote `-Dexec.args=...` so Maven parses spaces cleanly.

### 17.10 Acceptance table

| Scenario | RabbitMQ | Local H2 | Provider H2 | PASS criteria |
|---|---|---|---|---|
| New inbound event | ACK after COMMIT | Inbox + request + outbox `PENDING` | Absent | Preserves intent and never marks `COMPLETED` prematurely. |
| Normal dispatch | Unchanged | Outbox `DONE`, request `COMPLETED` | One `SUCCEEDED` operation | Provider confirmed terminal result. |
| Remote commit, lost response | Inbound ACKed | `RECONCILE` then `DONE` | One `SUCCEEDED` operation | GET lookup confirms without creating duplicates. |
| Lost ACK, broker redelivery | Re-delivers E1, new ACK | Single inbox/outbox record | Not necessarily present yet | Duplicate reports `outbox created=false`. |
| Malformed event | `Reject(false)` via DLX | No inbox/outbox | Absent | DLQ carries reason `rejected`. |
| Provider down | Inbound ACKed durable handoff | `PENDING`/`RECONCILE` preserved | Absent | Can retry cleanly after recovery without losing intent. |
| Repeated POST of same operation | Unrelated inbound | Still one outbox | One row via unique `operationId` | Provider returns original idempotent result. |

**Multiple runs:** both H2 files and queues are persistent, so absolute record/Ready counts accumulate across runs. Use fresh event IDs and inspect per operation. Never wipe shared queues or DBs unless certain you own them exclusively.

## 18. Spring AMQP: Consumer Commits Only Durable Intent

Spring AMQP manages consumer connections, listener containers, `RabbitTemplate`, and exception handling. Yet **Spring `@Transactional` never wraps HTTP calls or RabbitMQ ACKs into one database transaction**. Keep `@Transactional` strictly around local DB writes and separate the external dispatcher.

### 18.1 Topology with broker DLX quarantine

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ShipmentTopologyConfig {

    @Bean
    DirectExchange shipmentDeadExchange() {
        return new DirectExchange(
                "lab.external.009.spring.dead.x",
                true, false);
    }

    @Bean
    Queue shipmentDeadQueue() {
        return QueueBuilder.durable(
                "lab.external.009.spring.dead.q").build();
    }

    @Bean
    Binding shipmentDeadBinding(
            Queue shipmentDeadQueue,
            DirectExchange shipmentDeadExchange) {

        return BindingBuilder.bind(shipmentDeadQueue)
                .to(shipmentDeadExchange)
                .with("invalid");
    }

    @Bean
    Queue shipmentWorkQueue() {
        return QueueBuilder.durable(
                "lab.external.009.spring.work.q")
                .deadLetterExchange(
                    "lab.external.009.spring.dead.x")
                .deadLetterRoutingKey("invalid")
                .build();
    }
}
```

These names stay **isolated** from the plain-Java lab topology. `RabbitAdmin`/`AmqpAdmin` auto-declare when configured with sufficient permissions. Production typically favors RabbitMQ **policies** for flexible DLX governance, because `x-dead-letter-*` queue arguments are immutable once declared (`406 PRECONDITION_FAILED` on incompatible redeclare).

### 18.2 MANUAL listener ACKing after service transaction

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Configuration
class ShipmentListenerConfig {

    @Bean("shipmentManualFactory")
    SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(5);
        f.setConcurrentConsumers(2);
        return f;
    }
}

@Component
class ShipmentInboundListener {

    private final ShipmentDecoder decoder;
    private final ShipmentHandoffService service;

    ShipmentInboundListener(
            ShipmentDecoder decoder,
            ShipmentHandoffService service) {

        this.decoder = decoder;
        this.service = service;
    }

    @RabbitListener(
            queues="lab.external.009.spring.work.q",
            containerFactory="shipmentManualFactory")
    public void onMessage(Message msg, Channel channel)
            throws IOException {

        long tag = msg.getMessageProperties()
                .getDeliveryTag();

        try {
            ShipmentRequested event =
                    decoder.validate(msg.getBody(),
                        msg.getMessageProperties().getMessageId());

            String fingerprint =
                    decoder.fingerprint(msg.getBody());

            // Service in SEPARATE BEAN: @Transactional COMMITs
            // before this call returns cleanly.
            service.acceptOnce(event, fingerprint);

            // Durable intent exists in DB;
            // remote shipment may not exist yet.
            channel.basicAck(tag, false);

        } catch (PermanentShipmentException permanent) {
            channel.basicReject(tag, false);

        } catch (DataAccessException transientDb) {
            // Illustrative: requeue once; production needs
            // delayed retry, backoff, budget, and circuit breaker.
            channel.basicNack(tag, false, true);
        }
    }
}
```

**`ShipmentDecoder`, `ShipmentRequested`, `ShipmentHandoffService`, and `PermanentShipmentException` are illustrative application contracts**, not a complete runnable Spring Boot project. Real systems need exhaustive exception handling so failing MANUAL deliveries never sit Unacked forever, plus container behavior tests for exceptions outside those two catch blocks.

### 18.3 `@Transactional` service executing inbox + outbox

PostgreSQL example via `JdbcTemplate`:

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ShipmentRequested(
        String eventId, String orderId) {}

class PermanentShipmentException extends RuntimeException {
    PermanentShipmentException(String message) {
        super(message);
    }
}

@Service
public class ShipmentHandoffService {

    private static final String HANDLER =
            "shipment-external-handoff-v1";

    private final JdbcTemplate jdbc;

    ShipmentHandoffService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean acceptOnce(
            ShipmentRequested event,
            String payloadHash) {

        String opId = "ship-" + event.eventId();
        String requestJson = """
            {"operationId":"%s","orderId":"%s"}
            """.formatted(opId, event.orderId()).trim();

        // IDs were already validated by decoder;
        // production uses a JSON serializer + prepared parameters.
        int inserted = jdbc.update("""
                INSERT INTO consumer_inbox(
                    handler_name, event_id, body_sha256
                ) VALUES (?,?,?)
                ON CONFLICT (handler_name,event_id)
                DO NOTHING
                """,
                HANDLER, event.eventId(), payloadHash);

        if (inserted == 0) {
            List<String> hashes = jdbc.query("""
                    SELECT body_sha256 FROM consumer_inbox
                    WHERE handler_name=? AND event_id=?
                    """,
                    (rs, row) -> rs.getString(1).trim(),
                    HANDLER, event.eventId());

            if (hashes.size() != 1) {
                throw new IllegalStateException(
                        "Inbox row not visible");
            }

            if (!payloadHash.equals(hashes.get(0))) {
                throw new PermanentShipmentException(
                        "EVENT_ID_COLLISION");
            }

            // Production: verify matching outbox intent
            // also exists before accepting dedupe.
            return false;
        }

        jdbc.update("""
                INSERT INTO shipping_requests(
                    event_id,order_id,status
                ) VALUES (?,?,'PENDING_EXTERNAL')
                """,
                event.eventId(), event.orderId());

        jdbc.update("""
                INSERT INTO external_outbox(
                    operation_id,event_id,
                    body_sha256,request_json,
                    status,next_attempt_at
                ) VALUES (?,?,?,CAST(? AS jsonb),'PENDING',now())
                """,
                opId, event.eventId(),
                payloadHash, requestJson);

        // No HTTP call here. Transaction COMMITs
        // upon return via the Spring proxy.
        return true;
    }
}
```

This Spring snippet aligns with the **PostgreSQL DDL in Section 7**, where the outbox stores `body_sha256` and `request_json jsonb`, whereas the **Section 14 H2 lab uses `request_sha256`** storing the outgoing provider-request fingerprint. Align schema columns and hashing target (inbound event vs. outbound request) consistently when building real code. `CAST(? AS jsonb)` is PostgreSQL-specific and does not run verbatim on H2.

**Critical transaction note:** `@Transactional` must target the **right `PlatformTransactionManager`** managing the inbox/business/outbox database and be invoked across a Spring proxy—never via `this.acceptOnce(...)` self-invocation. Unchecked exceptions roll back by default; verify checked-exception and custom rollback configuration explicitly.

**Snippet caveat:** on duplicate detection, production should verify **both the durable outbox intent and the local request** just like `verifyHandoff` in the Java lab, rather than relying solely on the hash.

### 18.4 Scheduled dispatcher separating claim transactions from HTTP

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ShipmentOutboxPoller {

    private final OutboxClaimService claimService;
    private final ShippingProviderClient provider;
    private final OutboxFinalizer finalizer;

    ShipmentOutboxPoller(
            OutboxClaimService claimService,
            ShippingProviderClient provider,
            OutboxFinalizer finalizer) {

        this.claimService = claimService;
        this.provider = provider;
        this.finalizer = finalizer;
    }

    @Scheduled(fixedDelay = 1000)
    public void pollOnce() {
        // claimDue() is @Transactional in ANOTHER BEAN:
        // claims row + lease + COMMITs prior to HTTP.
        OutboxClaim claim = claimService.claimDue();

        if (claim == null) {
            return;
        }

        try {
            // Zero open DB transactions across network I/O.
            ProviderOutcome outcome =
                    provider.postOrQueryByOperationId(claim);

            // finalizer invoked via Spring proxy, @Transactional
            // updates outbox + local status atomically.
            finalizer.recordOutcome(claim, outcome);

        } catch (ProviderOutcomeUnknownException unknown) {
            finalizer.markForReconciliation(claim);

        } catch (RuntimeException unexpected) {
            finalizer.markForReviewOrRetry(claim, unexpected);
        }
    }
}
```

`OutboxClaimService`, `ShippingProviderClient`, `OutboxFinalizer`, `OutboxClaim`, `ProviderOutcome`, and exceptions are application types to implement. Enable scheduling per Spring Boot setup, and add distributed locks/claim versions/lease expiration handling in multi-instance setups so two scheduled pollers never contend over the same operation unfenced.

### 18.5 Spring transactions cannot roll back remote side effects

Even with `ShipmentHandoffService.acceptOnce` marked `@Transactional`, the provider HTTP call runs later in a different phase after COMMIT. If the provider response vanishes, `OutboxFinalizer` cannot roll back the provider's DB—it marks the local outbox `RECONCILE` and queries provider status.

**Spring `AcknowledgeMode.AUTO` vs. Java Client `autoAck=true`:** Spring AUTO typically ACKs after the listener completes cleanly, whereas Java Client `autoAck=true` settles on broker dispatch without waiting. In MANUAL listeners, settle explicitly after transaction completion—never assume a DB rollback settles RabbitMQ.

## 19. Observing Across RabbitMQ, Databases, and Provider

### 19.1 Management UI

Open the RabbitMQ Management UI (typically `http://127.0.0.1:15672` on local test brokers) → **Queues and Streams**, pick the right vhost, and inspect `lab.external.009.work.q`.

| Observation | Interpretation |
|---|---|
| Source Ready drops after `consume-once` | Delivery ACKed after local durable handoff. **Does not** imply HTTP provider succeeded. |
| Source Unacked climbs | Consumers busy, crashed, or slow to ACK; inspect channels/connections. |
| DLQ Ready climbs | Invalid payloads/collisions rejected or other dead-letter triggers fired. |
| Publish/Deliver/Ack rates | Reflect broker message flow, **not** outbox completion. |
| Publisher confirm latency | Broker publish confirmation time, unrelated to HTTP response latency. |
| Quorum delivery limit (when using quorum queues) | Dead-letters repeated delivery failures; does not reflect dispatcher HTTP POST counts. |
| Dead-letter exchange/binding | Check if rejected permanent messages vanish without raising DLQ counts. |

### 19.2 RabbitMQ CLI

```bash
rabbitmqctl version

rabbitmqctl list_queues -p / \
  name type arguments policy \
  messages_ready messages_unacknowledged messages consumers

rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

If RabbitMQ runs in a Docker container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages
```

Column/flag names vary across RabbitMQ versions; consult `rabbitmqctl help list_queues` if needed. Never run commands altering production queues or policies while merely inspecting.

### 19.3 Management HTTP API

Vhost `/` URL-encodes as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.external.009.work.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.external.009.dead.q"
```

Truncated example JSON:

```json
{
  "name": "lab.external.009.work.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 0,
  "messages_unacknowledged": 0,
  "consumers": 0
}
```

Numbers above are illustrative, not a live snapshot. Management API access requires appropriate credentials. **Never call `/api/queues/.../get` as a harmless "peek" in production**: it consumes a delivery and alters queue state depending on ACK parameters.

### 19.4 Watching two separate backlogs

```text
RabbitMQ source backlog:
  messages_ready
  messages_unacknowledged
  oldest ready age / redeliveries

Local outbox backlog:
  PENDING count / oldest age
  IN_FLIGHT count / expired leases
  RECONCILE count / oldest unknown duration
  NEEDS_REVIEW count / incident owner
  DONE count / provider terminal result

Provider:
  operation status by stable ID
  duplicate/idempotency hit rate
  HTTP p95/p99
  429/5xx/timeouts
  consistency lag, idempotency-key TTL
```

**Zero in one backlog never proves the other is zero.** Fast consumers can empty RabbitMQ within minutes while a provider outage piles up `PENDING` or `RECONCILE` rows in the outbox for hours.

### 19.5 Recommended metrics and alerts

| Suggested metric | What it catches |
|---|---|
| `inbound_consumer_handoff_commits_total` | Events durably persisted locally. |
| `inbound_consumer_duplicate_total` | Broker redeliveries or producer retries suppressed by inbox. |
| `inbound_consumer_event_collision_total` | Identical event IDs carrying differing bodies; integrity fault. |
| `inbound_consumer_ack_failure_total` | Lost ACKs / channel failures causing likely redelivery. |
| `external_outbox_pending_total` | Backlog awaiting provider calls. |
| `external_outbox_pending_oldest_age_seconds` | Stopped workers or insufficient throughput. |
| `external_outbox_reconcile_total` | Operations in `UNKNOWN`/non-terminal states. |
| `external_outbox_reconcile_oldest_age_seconds` | External ambiguity exceeding SLO; incident trigger. |
| `external_outbox_inflight_lease_expired_total` | Crashed workers or abnormal network/lease timeouts. |
| `external_outbox_needs_review_total` | Operations blocked from automated decision-making. |
| `external_post_attempts_total` | Actual HTTP POST counts (distinct from RabbitMQ deliveries). |
| `external_http_timeout_total` / `external_http_5xx_total` | Provider or network instability. |
| `external_provider_status_query_total` | Reconciliation query overhead. |
| `external_provider_idempotency_replay_total` | Repeated POSTs sharing a key deduplicated by the provider. |
| `external_outbox_done_latency_seconds` | End-to-end duration from local handoff to provider terminal success. |
| `external_state_mismatch_total` | Local `DONE` lacking remote effect, or vice versa. |
| `provider_idempotency_key_expiry_risk_total` | Unfinished outbox rows approaching/exceeding provider TTL. |
| `outbox_stale_claim_finalize_total` | Stale workers attempting updates after losing claims. |

Metric names are **illustrative suggestions**, not guaranteed built-ins from RabbitMQ/exporters/SDKs. Keep `eventId`, `orderId`, and `operationId` out of Prometheus labels to avoid high cardinality and privacy leaks; record them in access-controlled structured logs and traces.

### 19.6 Correlating across all four boundaries

Example structured log entry:

```json
{
  "eventId": "evt-ship-001",
  "operationId": "ship-evt-ship-001",
  "handler": "external-shipment-v1",
  "phase": "RECONCILE",
  "localOutboxStatus": "RECONCILE",
  "httpStatus": null,
  "errorCode": "HTTP_IO_UNKNOWN",
  "providerStatus": "SUCCEEDED",
  "retryAttempt": 1,
  "outcome": "REMOTE_CONFIRMED_AFTER_QUERY"
}
```

Example only. Keep bearer tokens, raw sensitive payloads, and provider customer details out of logs. `eventId` provides stable correlation, though it never replaces producer authentication where spoofing is possible.

## 20. Runbooks for Uncertain HTTP Outcomes

### 20.1 When `RECONCILE` alerts climb

1. Identify the **provider**, endpoint, operation type, vhost/queue, and incident time window.
2. Inspect local `external_outbox`: `operationId`, original payload fingerprint, status, attempt count, lease expiry, next attempt, and last error code.
3. Query provider APIs, status endpoints, partner portals, or settlement logs by **the same operation ID / business reference**.
4. Classify failures: network timeouts, 202 pending, 409 conflicts, 429 rate limits, 5xx errors, provider auth/config faults, or local DB finalize failures.
5. **Never rotate the operation ID** while uncertain whether the provider already acted.
6. If provider shows terminal success matching operation and payload: mark `DONE` + update local business state inside **one DB transaction**.
7. If provider shows pending: keep polling or awaiting webhooks per SLA; do not mark `DONE`.
8. On `404`: verify consistency semantics. With eventual-consistency APIs, respect safe delay windows rather than concluding zero side effects from an early `404`.
9. On ID collisions or status mismatches: move to `NEEDS_REVIEW` and raise an incident; never silently ACK/complete.
10. If budgets/key TTLs expire or no status query exists: **escalate to manual review**, reconciling accounting/partner portals/sagas without unbounded automated POSTs.

### 20.2 When the local outbox stays `PENDING` too long

- Check whether dispatchers are running or paused/broken by deploys.
- Check if `next_attempt_at` sits in the future due to backoff or clock skew.
- Inspect worker claim leases, DB locks, and connection pool usage.
- Inspect partner/tenant quotas, rate limiters, and circuit breakers.
- Check local DB disk/alarms, H2 file locks in labs, or PostgreSQL HA in production.
- Never assume an empty ACKed inbound queue means zero pending business work remains.

### 20.3 When the provider is `DONE` yet local DB is not `DONE`

Often caused by worker crash between remote success and local finalization, or a local DB update error. Never re-call with a new key; use status lookups on the existing operation ID to sync local `DONE`. If the local DB is temporarily unavailable, retain `IN_FLIGHT`/`RECONCILE` and finalize locally once recovered.

### 20.4 When the provider executed twice

Investigate:

- Did operation IDs diverge for the same logical event?
- Did the producer mint a new `eventId` on retries?
- Did the provider's idempotency TTL expire?
- Did POSTs hit **two partner accounts/tenants**, splitting key scope?
- Does the provider persist keys **atomically inside the same transaction** as its effect?
- Did the dispatcher implement leases/fencing while forgetting provider idempotency?
- Did an un-audited manual redrive or patched payload mint a new operation?

Remediate at the business layer (shipment cancellation, refunds, reconciliation)—never delete local records to sweep duplicates under the rug.

### 20.5 On repeated RabbitMQ redeliveries

If `basicAck` dropped after local handoff, the consumer's duplicate branch validates inbox/outbox and ACKs without generating another intent. If local DB `COMMIT` hit an `UNKNOWN` timeout, never guess-ACK; let redelivery reconcile via unique keys. If DB outages trigger tight redelivery loops, pause consumers and add retry backoff rather than raising prefetch.

### 20.6 Periodic data reconciliation queries

Read-only PostgreSQL examples:

```sql
-- Inbox marked processed yet local outbox intent is missing:
SELECT i.handler_name, i.event_id
FROM consumer_inbox i
LEFT JOIN external_outbox o
  ON o.event_id=i.event_id
WHERE i.handler_name='shipment-external-handoff-v1'
  AND o.event_id IS NULL;

-- Local request marked COMPLETED while outbox is not DONE:
SELECT r.event_id, r.status, o.status AS outbox_status
FROM shipping_requests r
JOIN external_outbox o ON o.event_id=r.event_id
WHERE r.status='COMPLETED'
  AND o.status <> 'DONE';

-- Expired leases indicating possible worker crashes:
SELECT operation_id, status, lease_until
FROM external_outbox
WHERE status='IN_FLIGHT' AND lease_until < now();

-- Oldest unfinished operations:
SELECT operation_id, status, next_attempt_at, updated_at
FROM external_outbox
WHERE status IN ('PENDING','IN_FLIGHT','RECONCILE',
                 'NEEDS_REVIEW')
ORDER BY updated_at
LIMIT 100;
```

When a single event fans out into multiple outbox operations, extend the join condition on `event_id` with **operation type/scope**. Never apply this one-to-one reconciliation query verbatim to multi-action sagas without matching schema changes.

## 21. Security, Resources, and Retention

### 21.1 Never hold DB transactions across network calls

Keeping a transaction open across slow HTTP calls pins:

- PostgreSQL connections, row locks, and unique-index locks.
- Application worker threads and Unacked RabbitMQ deliveries.
- Contending sibling transactions waiting behind locks.
- Memory buffers, circuit-breaker slots, retry queues, and HTTP pool slots.

Splitting claim/COMMIT before HTTP and finalize/COMMIT afterward keeps DB transactions brief. With multiple dispatchers, pair fencing/leases and bounded concurrency rather than splitting methods carelessly while leaving a Spring transaction active across HTTP.

### 21.2 Security boundaries

- Enforce TLS, authentication, and authorization on HTTP calls—`Idempotency-Key` is **not** a security credential.
- Allowlist egress URLs; never let untrusted message payloads choose outbound URLs (SSRF risk).
- Restrict RabbitMQ vhost roles (publisher vs. consumer vs. administrator).
- Grant runtime DB roles only needed SELECT/INSERT/UPDATE rights—no broad production DELETE/DDL privileges.
- Outbox `request_json` may carry addresses, phone numbers, or payment metadata; encrypt and enforce retention policies.
- Use secret managers, key rotation, and request signing where required; keep bearer tokens out of DLQs and logs.
- Validate tenant/account/order IDs from trusted identities rather than blindly trusting client fields.
- Audit every manual redrive and compensation with operator, rationale, and before/after states.

### 21.3 Retention across inbox, outbox, and provider keys

| Dataset | Minimum retention considerations |
|---|---|
| Consumer inbox dedupe keys | Must span all broker redeliveries, DLQ replays, producer retries, and DR horizons. |
| Outbox `PENDING`/`RECONCILE`/`NEEDS_REVIEW` | Retain until resolved/reconciled with evidence; never drop simply for age without audit. |
| Outbox `DONE` | Driven by business audit/retention; preserve idempotency protections if replays occur. |
| Provider idempotency keys | Provider TTLs may be shorter than local retention; never assume providers remember forever. |
| Provider operation/status records | Governed by provider contract, settlements/audits, and lookup windows. |
| Raw request/error logs | Privacy/security retention, minimization, and strict RBAC. |

A dangerous mismatch: **`PENDING` outbox rows survive 90 days while provider dedupe keys expire after 24 hours**. Auto-POSTing at day 90 can create duplicate effects even with identical local operation IDs. Enforce cutoff policies, alerts, and manual reconciliation past key expiry horizons.

### 21.4 Rate limits and fairness

Suppose a shipping partner caps throughput at 100 RPS. Dispatchers must cap concurrency/in-flight requests and back off on `429` rather than dumping an entire post-outage backlog at once. In multi-tenant integrations, enforce per-tenant fairness/quotas so one tenant cannot starve all dispatch slots.

### 21.5 Clock skew, leases, and failover

- Rely on DB-generated timestamps during claims when app hosts experience clock skew.
- Size leases above HTTP deadlines with safety margins, plus heartbeats/fencing for long calls.
- Worker failovers after POST still cause retries; provider idempotency remains vital.
- Moving `IN_FLIGHT` → `RECONCILE` must keep `eventId` and `operationId` intact.
- Aggressive DB failovers can drop recently committed data unless synchronous/durable replication meets SLOs.
- Never treat local RAM caches as the sole outbox source of truth.

## 22. Common Mistakes and Diagnostics

| Symptom / misconception | Root cause | Fix |
|---|---|---|
| `@Transactional` rolled back yet partner created shipment | Remote HTTP does not participate in local DB transactions. | Inbox + outbox + idempotency/status lookups; compensate if needed. |
| RabbitMQ ACKed yet no shipment exists | ACKed after durable handoff; outbox still `PENDING`/`RECONCILE`. | Inspect outbox oldest age / dispatcher rather than assuming completion. |
| Provider created 2 shipments after POST timeout | Retry minted a new operation ID or provider lacks dedupe. | Stable keys, provider idempotency contract, reconcile/switch partners. |
| Outbox `DONE` yet remote lacks operation | Marked `DONE` solely from HTTP 200 without verifying body/status, or spoofed reply. | Verify operation ID, terminal status, tenant, provider ref, and audits. |
| Treated HTTP 202 as final completion | 202 typically means async acceptance only. | Poll or await webhook terminal success before marking `DONE`. |
| Treated HTTP 409 as duplicate success | May signal payload collision or business conflict. | Query provider key + verify payload/operation; `NEEDS_REVIEW` on mismatch. |
| Marked HTTP timeout as definite `FAILED` | Timeout does not prove zero remote side effects. | `RECONCILE` / status query; never mint a new key. |
| HTTP 500 returned after provider COMMIT | Remote backend committed then failed building response. | Treat as `UNKNOWN`, query by original operation ID. |
| Resent POST after GET `404` and created duplicate | Provider eventual consistency or expired key TTL. | Honor consistency windows, provider status rules, or manual review. |
| Consumer wrote two outbox intents on lost ACK | Inbox marker outside TX, un-unique, or producer minted new event ID. | Unified DB TX + unique event ID + stable operation mapping. |
| Inbox has marker yet outbox row missing | Marker committed separately before outbox, or data corruption/cleanup. | Integrity reconciliation; never ACK as benign duplicate. |
| Local order marked `COMPLETED` pre-HTTP | State machine equated handoff ACK with remote completion. | Separate `PENDING_EXTERNAL`, `RECONCILE`, and `COMPLETED`. |
| Outbox stuck `PENDING` while RabbitMQ `Ready=0` | Consumers already ACKed; dispatcher stalled or provider down. | Monitor both outbox and RabbitMQ. |
| Outbox stuck `IN_FLIGHT` forever post-crash | Lacks lease expiry / recovery sweeper. | Transition expired leases → `RECONCILE`, query provider. |
| Old Worker A flips to `PENDING` after B marked `DONE` | Missing `claim_version` fencing. | Finalize with `WHERE claim_version=?`, guard state transitions. |
| Dozens of workers all POST O1 | Un-atomic claim or tight lease-reclaim race. | DB locking/conditional UPDATE, provider idempotency, and fencing. |
| Repeated `429` feedback loop | Ignored `Retry-After`, missing rate limits/backoff. | Quotas/concurrency caps, circuit breakers, jitter. |
| DB pool starved during partner slowdown | Held `@Transactional` open across HTTP calls. | Claim/COMMIT before HTTP, separate TX to finalize. |
| Tight-loop `NACK requeue=true` during local DB outage | Missing delayed retry / consumer pause. | Bounded retries, breakers, source backpressure—no hot loops. |
| Confused publisher confirm ACK with external done | Blurred four confirmation boundaries. | Keep boundaries distinct; rely on outbox `DONE`. |
| Provider key TTL expired while outbox keeps retrying | Dedupe window mismatched replay horizon. | Enforce key-expiry cutoff, reconcile/manual review. |
| Outbox `DONE` yet local business state stays stale | Split finalize into two transactions or failed mid-write. | Update `DONE` and `COMPLETED` inside one DB transaction. |
| Consumer ACKed after local DB COMMIT timeout | Guessed outcome, risking lost intent. | Leave un-ACKed for redelivery; reconcile via unique inbox/outbox. |
| Duplicate `eventId` with altered payload got ACKed | Skipped fingerprint/contract checks. | Raise `EVENT_ID_COLLISION` → quarantine/incident. |
| Quarantine DLQ empty despite `reject(false)` | Missing DLX/binding, rogue consumer draining, or at-most-once drop. | Check source queue args/policies, routing, logs, DLQ Unacked. |
| Provider status API itself is unavailable | Lacks data to determine remote outcome safely. | `NEEDS_REVIEW`, reconcile offline/portal/billing; block blind replay. |
| Side effect survives after compensation | Compensation is not a DB rollback. | Saga audits, compensation states, manual intervention. |
| Two emails sent despite unique inbox | Dispatcher retries without provider idempotency. | Stable operation IDs, status lookups if offered, explicit risk mitigation. |
| Spring service transaction failed to COMMIT atomically | Self-invocation, wrong tx manager, async work outside TX. | Proxied bean calls, integration tests, matching datasource. |
| Restarting mock provider wipes state | Used in-memory DB instead of file DB or wrong working dir. | Fixed working directory with file H2 URL; retain DB files during recovery tests. |
| `server-drop-first` didn't land in `RECONCILE` | Operation already existed, or HTTP client transparently retried and got `200`. | Use fresh event ID, check provider logs & outbox; never mutate keys just to duplicate. |

### 22.1 Single diagnostic decision flow

```mermaid
flowchart TD
    A["Business shipment incomplete"] --> B{"Inbox/outbox COMMITTED?"}
    B -->|"No"| C["Inspect RabbitMQ Ready/Unacked,\nDB rollbacks, DLQ, retries"]
    B -->|"Yes"| D{"Outbox status?"}
    D -->|"PENDING"| E["Worker health, leases, next_attempt,\nprovider capacity"]
    D -->|"IN_FLIGHT"| F["Lease expired? Claim fencing?\nWorker/network logs"]
    D -->|"RECONCILE"| G["GET provider status by operationId"]
    D -->|"NEEDS_REVIEW"| H["Owner/incident/manual approval"]
    D -->|"DONE"| I["Verify local COMPLETED,\nprovider ref/ledger"]
    G -->|"SUCCEEDED"| J["Atomic finalize DONE"]
    G -->|"PENDING"| K["Continue status polling"]
    G -->|"NOT_FOUND / unknown"| L["Check consistency/TTL;\nsafe resend or manual review"]
```

## 23. Hands-On Exercises and Design Scenarios

### Exercise A — Three distinct boundaries

Draw a timeline for one event spanning publisher confirm, RabbitMQ delivery, PostgreSQL COMMIT, consumer ACK, HTTP POST, provider COMMIT, and HTTP response. Highlight **which steps are atomic together**.

**PASS:** never lump RabbitMQ ACK or external HTTP into the local DB transaction; identify at least two crash windows.

### Exercise B — Avoiding premature ACK

Given:

```java
channel.basicAck(tag, false);
partner.createShipment(orderId);
localDatabase.insertShipment(orderId);
```

List the work-loss windows, explain why simply moving ACK to the bottom isn't enough, and redesign using inbox + outbox.

**PASS:** COMMIT local intent before ACK; isolate external calls via stable operation IDs and reconciliation.

### Exercise C — Provider commits while response drops

1. Start `server-drop-first`.
2. Publish `evt-homework-lost-001`, then run `consume-once`.
3. Run `dispatch-once`, inspecting provider logs and local state.
4. Once outbox shows `RECONCILE`, run `reconcile-once` after backoff.
5. Check `provider-status ship-evt-homework-lost-001`.
6. Verify local `DONE` paired with exactly one provider operation.

**PASS:** zero new operation IDs minted; GET confirms remote success; inbound ACK happened right after local handoff without waiting on GET.

### Exercise D — Lost ACK after DB COMMIT

1. Publish `evt-homework-ack-001`.
2. Run `consume-hold`; press Ctrl+C right after COMMIT.
3. Wait for broker requeue and run `consume-once`.
4. Verify local inbox and outbox each hold one record.
5. Explain why `redelivered=true` is not a unique ID.

**PASS:** duplicate inbound delivery creates zero extra outbox intents.

### Exercise E — Provider lacking idempotency

A partner offers only `POST /shipments`, with neither GET status nor idempotency keys. HTTP times out after POST.

Answer: can you guarantee zero duplicate shipments while infinitely auto-retrying? Design business references, portal reconciliation, manual approvals, saga compensation where possible, and cutoff thresholds stopping auto-retries.

**PASS:** explicitly recognizes the hard limit and defines escalation to manual review or contract upgrades.

### Exercise F — HTTP 202 and eventual consistency

A provider returns `202`, then `GET status` returns `404` for the first 2 seconds before the shipment materializes at second 10.

1. Why must 202 never count as terminal success?
2. Why isn't an immediate GET `404` safe grounds to re-POST?
3. How should `RECONCILE` polling intervals, backoff, and timeouts be configured?
4. If still pending at 10 minutes, when do you escalate?
5. If provider idempotency TTL is 1 hour while the outbox replays after 2 days, what breaks?

**PASS:** never rotates keys; applies consistency windows and hard business deadlines.

### Exercise G — Concurrent dispatchers and stale leases

Worker A claims operation O1 with a 30s lease while HTTP stalls for 40s. Worker B reclaims O1 at second 31 and reconciles to `DONE`. At second 40, A receives HTTP `503` and attempts to write `PENDING`.

Add `claim_version` to the table, write finalization SQL `UPDATE ... WHERE claim_version=?`, and explain why **provider idempotency remains mandatory** even after DB fencing blocks stale writes.

**PASS:** stale worker cannot overwrite `DONE`, and provider keys block remote duplicates.

### Exercise H — Saga fails at shipment step

Workflow: reserve inventory → charge payment → create shipment. The shipping provider times out with an unknown outcome. Design saga states, status lookup, conditional refunds/inventory release, and handling failures during compensation itself.

**PASS:** never triggers refunds or re-charges solely from a timeout; recognizes compensation is not ACID rollback.

### Exercise I — Outbox and inbox retention

RabbitMQ DLQ replays may happen after 90 days; provider idempotency keys expire after 24 hours; inbox rows purge after 7 days.

1. Identify all three incompatible retention horizons.
2. Design safeguards preventing duplicates after replays.
3. Explain why "purge all `DONE`/`PENDING` after 7 days" is unsafe.
4. Define alerts for operations nearing key expiry.
5. Propose archived unique dedupe ledgers or manual reconciliation gates.

**PASS:** retention aligns across the **full replay horizon**, not queue TTLs alone.

### Exercise J — Spring service boundaries

A `@RabbitListener` carries `@Transactional`, calls `WebClient` inside the transaction, and ACKs immediately after initiating the async client call (before any response).

Tasks: identify both flaws (non-atomic external call; non-durable async handoff), refactor into a transactional service bean committing inbox+outbox, ACK after COMMIT, separate out-of-TX scheduled dispatcher, and separate transactional finalizer.

**PASS:** correctly leverages Spring proxy/transaction manager boundaries without confusing async subscription with remote completion.

### Exercise K — Operational dashboard

Design a dashboard tracking:

- RabbitMQ Ready/Unacked, ACK/redelivery/DLX rates.
- Local inbox duplicates and collisions.
- Outbox `PENDING`/`IN_FLIGHT`/`RECONCILE`/`NEEDS_REVIEW` counts and oldest ages.
- Provider POST p95/p99, `429`/`5xx`/timeouts, GET latency, and idempotency hit rates.
- Key TTL expiry risks, stale lease finalizations, pending compensations.
- Correlated `eventId`/`operationId` **in logs**, never as metric labels.

**PASS:** cleanly exposes **"RabbitMQ queues empty yet external work incomplete."**

### Lab report template

```text
Date/time:
RabbitMQ node/version/vhost/source queue:
Local DB path/schema:
Provider URL + provider DB path:
Event ID / operation ID:
Payload hash and contract version:
Publisher confirm ACK/NACK/UNKNOWN:
Consumer delivery tag/redelivered:
Local inbox present?:
Shipping request local status:
Outbox initial state:
Outbox claim/attempt/lease:
Provider POST status or IOException:
Provider side effect exists?:
Provider GET status / consistency model:
Outbox final state:
Any duplicate effect?:
Provider idempotency key TTL:
Retry budget / next_attempt_at:
DLQ x-death (if any):
SLA/incident owner:
Logs/DB/HTTP/Management evidence:
PASS/FAIL/uncertainty:
```

## 24. Self-Check Questions

1. Can a PostgreSQL transaction roll back an HTTP POST already executed at a provider?
2. Are RabbitMQ `basicAck` and PostgreSQL `COMMIT` atomic by default?
3. What does a publisher confirm ACK guarantee?
4. Does an HTTP timeout after a side-effecting POST prove the provider didn't COMMIT?
5. Why doesn't `@Transactional` around an HTTP call form a distributed transaction?
6. What is the risk of ACKing before local COMMIT?
7. What is the risk of calling HTTP before local COMMIT?
8. What is the risk of local COMMIT then ACK without storing external intent?
9. What unique key does the consumer inbox use?
10. What does an outbox guarantee, and what does it NOT guarantee?
11. Why must the inbox marker and outbox intent share the same DB transaction?
12. Where does RabbitMQ ACK occur in the durable-handoff model?
13. Does ACK after durable handoff mean the provider already created the shipment?
14. Which local state fits before provider terminal success arrives?
15. Why must `operationId` stay identical across retries?
16. Should one `operationId` be shared across shipping, email, and invoicing?
17. Is a dedupe key solely in the local DB enough to stop remote duplicates?
18. What conditions must a provider satisfy to return idempotent results?
19. How should the same idempotency key with a different payload be handled?
20. Why does provider idempotency TTL matter?
21. Does HTTP 202 prove the remote effect completed?
22. Does HTTP 409 always signify duplicate success?
23. Can HTTP 500 be returned after the remote side actually COMMITTED?
24. When `GET operation` returns 404, under what condition is resending safe?
25. Why can a 404 from an eventually consistent status API trigger duplicates?
26. When a POST outcome is `UNKNOWN`, what is the safe next step?
27. Does an expired lease prove the provider never received the POST?
28. Why must DB claims COMMIT before running HTTP calls?
29. What problem does `FOR UPDATE SKIP LOCKED` solve?
30. Why do multi-worker dispatchers need `claim_version`/fencing?
31. What happens if a stale worker finalizes after its lease expired?
32. What should happen when updating local `DONE` fails right after provider success?
33. Why do retries require backoff and jitter?
34. Is tight-loop `basicNack(requeue=true)` appropriate when the provider is down?
35. Should `x-death.count` represent dispatcher HTTP POST attempt counts?
36. Is saga compensation equivalent to a database `ROLLBACK`?
37. Does issuing a refund erase the original charge as though it never happened?
38. When a remote charge outcome is unknown, should you compensate immediately?
39. Is RabbitMQ `Ready=0` enough to prove external work finished?
40. Which two separate backlogs must operations monitor?
41. How does `RECONCILE` differ from `NEEDS_REVIEW`?
42. Why can self-invoking Spring `@Transactional` methods fail to start transactions?
43. How does Spring `AcknowledgeMode.AUTO` differ from Java Client `autoAck=true`?
44. If a provider lacks status lookup and idempotency, can you promise exactly-once effects?
45. What risk arises when provider key TTL is 24h while the outbox retries after 90 days?
46. When is a saga preferable to inbox/outbox alone?
47. Why verify the response `operationId`/body rather than HTTP status alone?
48. What happens if a source queue rejects malformed messages while missing a DLX binding?
49. Does raising RabbitMQ prefetch resolve a provider outage?
50. What is the single biggest lesson about local DB transactions and external HTTP side effects?

**Suggested answers:** (1) No. (2) No. (3) Broker accepted publish per queue/routing semantics. (4) No, outcome is `UNKNOWN`. (5) HTTP is not an enlisted transactional DB resource. (6) Crashes silently drop work. (7) Remote effect can survive despite DB rollback. (8) Crashes lose the external call. (9) Composite handler + `eventId` or appropriate domain scope. (10) Guarantees durable intent, not remote exactly-once. (11) Avoids committed marker with missing intent. (12) Right after local COMMIT. (13) No. (14) `PENDING_EXTERNAL`. (15) To dedupe/reconcile the same logical operation. (16) No, scope by action type. (17) No. (18) Durable unique key + payload/result verification. (19) Conflict/incident, never blind success. (20) Retries past TTL can spawn duplicate effects. (21) No. (22) No. (23) Yes. (24) Strong read-after-write status contract plus unexpired key. (25) Effect may already be committed yet unindexed. (26) Query provider by stable ID or reconcile manually. (27) No. (28) Prevents holding DB locks/connections across slow networks. (29) Lets concurrent workers claim distinct rows without blocking. (30) Blocks stale workers from overwriting newer state. (31) Stale `PENDING` could overwrite `DONE`. (32) Move to `RECONCILE` and re-finalize once DB recovers. (33) Controls load and prevents retry storms. (34) No, use bounded delays/pauses. (35) No, broker deliveries differ from HTTP attempts. (36) No, business-level compensation. (37) No, leaves history, fees, and latency. (38) No, reconcile status first. (39) No. (40) RabbitMQ queue and local outbox. (41) Unknown awaiting query vs. human review / exhausted budget. (42) Bypasses Spring AOP proxy. (43) Post-listener container ACK vs. broker no-ack dispatch. (44) No. (45) Provider forgets key and creates a second effect. (46) Multi-step distributed workflows needing compensation. (47) Status 200 may carry non-terminal state or mismatched ID. (48) At-most-once dead-lettering drops the message. (49) No, merely expands in-flight backlog. (50) Local COMMIT cannot wrap HTTP; pair durable outbox + stable idempotency + reconciliation.

## 25. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — distinguishing publisher confirms from consumer ACKs; redeliveries and unknown outcomes.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — broker/network faults and delivery guarantees.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — reject without requeue, DLX routing, and failure handling.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — quorum delivery limits and at-least-once DLX conditions.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — Unacked/in-flight limits and capacity.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publish, consume, ACK, and channels.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener containers, `RabbitTemplate`, acknowledgements.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — local `@Transactional`, Spring proxies, and transaction managers.
- [Spring Framework — JDBC Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/jdbc/transactions.html) — JDBC local transaction boundaries.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — concurrency and visibility.
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique dedupe and claim patterns.
- [PostgreSQL — SELECT / FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html) — multi-worker row locking and claims.
- [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — HTTP status codes, `202 Accepted`, and `409 Conflict`.
- [Java 17 HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — timeouts and HTTP response handling.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — atomic local state + outbound intent and eventual relay.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — consumer redelivery deduplication.
- [Microservices.io — Saga](https://microservices.io/patterns/data/saga.html) — chains of local transactions and compensating actions.

> **Remember:** **A local database transaction cannot roll back an external HTTP side effect, and RabbitMQ ACK is not automatically atomic with database COMMIT.** Place **inbox + business state + outbox intent inside one transaction**, ACK RabbitMQ **after COMMIT** for a durable handoff, and have a dispatcher invoke providers **outside the transaction** using **stable operation IDs / idempotency keys**. Whenever responses are lost, treat outcomes as **`UNKNOWN`** and **reconcile** before resending; only mark `DONE` after confirming remote terminal success. For multi-service workflows, apply audited sagas/compensations without promising global exactly-once or cross-system rollbacks unsupported by provider contracts.
