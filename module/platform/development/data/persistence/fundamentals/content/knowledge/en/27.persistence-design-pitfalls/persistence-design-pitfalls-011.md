# Testing Only the Happy Path and Ignoring Recoverability

In the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a serious mistake is considering a persistence workflow correct simply because **successful write -> successful response -> readback sees data** passed tests. That test is necessary, yet verifies only one favorable branch. Real Java applications also face network faults, aborted transactions, deadlocks, process crashes, full disks, database failovers, replication lag, duplicate job deliveries, failed schema migrations, and even entire region outages.

For instance, this order test usually passes:

```text
Given: inventory is 10
When:  client places an order for 2 units
Then:  receives HTTP 201; orders has 1 row; inventory is 8
```

Yet that test **never answers**: if the DB committed while the HTTP response got lost, does retrying create two orders? If `orders` committed yet the `OrderCreated` message never went out, can the system self-heal? If restoring the DB from an older backup, are orders confirmed after the backup timestamp identified as missing? A design missing those answers lacks a **recovery contract**, even if every unit test and happy-path integration test is green.

This lesson's goal is helping learners define **failure models**, **failure windows** between write steps, **rollback, retry, idempotency, outbox, reconciliation, and backup/restore** mechanics, and how to write tests strong enough to verify them. Examples use Java, JDBC, Spring, and PostgreSQL, though exact database, driver, transaction-manager, and infrastructure behavior must always be checked before generalizing.

> **Principle:** "Working when everything is healthy" and "never losing, duplicating, or corrupting data after failures" are **two distinct properties**. Tests must prove each property within the tested conditions rather than using happy paths as recovery guarantees.

## 1. What Does a Happy-Path Test Actually Prove?

A customer creation test:

```java
@Test
void createsCustomer() {
    Customer created = registrationService.register(
        "sample@example.invalid"
    );
    assertNotNull(created.id());
    assertEquals("sample@example.invalid", created.email());
}
```

With a mocked repository, the test proves only that the service returned a Java object. With real PostgreSQL and a fresh-transaction readback, it proves the record **committed and became visible on the primary** under test conditions. Neither proves any of the following:

- Does an error after the first write roll back the entire transaction?
- Can two concurrent requests violate uniqueness/stock/account invariants?
- Can a client hitting a timeout reliably determine whether the operation committed?
- Does a retry create an extra order, charge, event, or counter increment?
- Can a worker restarting after a crash locate unfinished work?
- Are read replicas, caches, and search indexes synced/repaired after an outage?
- Do confirmed writes survive database restarts, failovers, or restores?
- Can backups be decrypted, restored, and run alongside the current schema/application version?
- Does the system meet promised **RPO** and **RTO** under supported failures?

An end-to-end test crossing HTTP and a real database is **stronger than mock tests**, yet running a single healthy transaction still leaves most of those questions unverified.

### 1.1. Why This Flaw Slips Past Code Review

Happy-path tests are short, deterministic, and convincing: right status codes, right JSON, right row counts. Recovery tests are harder because they must control failure timing, distinguish multiple valid outcomes, and spin up real DBs/brokers/backups.

A flawed chain of reasoning:

```text
Controller test passes
  -> Service test passes
    -> Repository integration test passes
      -> "Persistence is crash-safe"  [FALSE CONCLUSION]
```

Each test layer verified its own slice, yet **no test ever killed a process right after commit or restored from backup**. You cannot infer properties never executed or observed.

### 1.2. Distinguishing Correctness, Durability, and Recoverability

| Property | Question to Answer | Example Test |
| --- | --- | --- |
| **Correctness** | Does post-operation data preserve business invariants? | No overselling under two concurrent updates |
| **Atomicity** | Do changes in one transaction commit/roll back together? | Fault between two SQL statements then read back |
| **Durability** | Do confirmed writes survive the promised failure class? | Controlled DB restart/crash and readback |
| **Idempotency** | Does resending the same intent avoid duplicate side effects? | Resend same request ID after lost ACK |
| **Recoverability** | After a crash, how does the system find and resume unfinished work? | Kill worker after each checkpoint, restart, reconcile |
| **Disaster recovery** | On node/volume/region loss, how does service resume? | Restore/failover drill measuring RPO/RTO |
| **Post-recovery consistency** | Do caches, replicas, search, and analytics return to valid state? | Replay/outbox/repair then verify source and sinks |

Never use "durable" merely to say a table currently returns the right `SELECT` rows. Never say "recovery ready" if backups exist on a dashboard yet **have never been test-restored**.

## 2. Sketch a Failure Model Before Writing Tests

A **failure model** defines which failures and scopes the system promises to handle. Example:

| Failure Type | Scope | Architectural Question |
| --- | --- | --- |
| Validation/constraint failure | One statement/transaction | Rolled back cleanly and returned stable business error? |
| Deadlock or serialization failure | Competing transactions | Is full-transaction retry allowed and idempotent? |
| Network timeout | Client <-> DB/provider | Can commit/side-effect outcome be unknown? |
| Application process crash | In-flight JVM | How is committed or uncommitted work recovered? |
| Worker/broker restart | Queues/outboxes/consumers | Can messages drop or process twice? |
| DB restart/failover | Primary/replica | How do ACK boundaries, replication lag, and connections behave? |
| Storage full/corruption | Disk/WAL/volumes | Are writes rejected cleanly; do backups/restores work? |
| Region outage | Entire deployment region | RPO/RTO, consistency, and cross-region failover readiness? |
| Operator mistake | Bad delete/drop/migration | How do PITR, rollback plans, and data recovery work? |
| Old data restore | DB restored so timeline rewound | Are missing previously confirmed orders/requests detected? |

**Not every application must survive every failure type**, yet every requirement must state its bounds. If a product promises single-node fault tolerance, test single-node failures; never document "survives full region loss" without cross-region replication/backups and tested restores.

### 2.1. Define Preconditions, Fault Timing, and Final Oracle

A structured recovery test case:

```text
GIVEN:
  initial schema/migrations and seed data
  transaction, queue, cache, and replica state
WHEN:
  a business action executes
AND:
  a fault is injected at an exact milestone (after write, before commit, after commit...)
THEN:
  app/worker recovers or terminates per policy
  DB and downstream states reconcile
  business invariants hold
  retried requests produce zero duplicate side effects
```

Without a **specific fault point** and **final data oracle**, a test saying "restarted server and webpage loaded" proves nothing about in-flight transactions.

### 2.2. Map of Failure Windows

```mermaid
flowchart TD
    A["Receive command/request ID"] --> B["Validate + check state"]
    B --> C["BEGIN transaction"]
    C --> D["UPDATE inventory + INSERT order"]
    D --> E["INSERT outbox + idempotency marker"]
    E --> F["COMMIT"]
    F --> G["HTTP response / ACK"]
    G --> H["Outbox publish"]
    H --> I["Consumer updates read model / side effect"]
    I --> J["Reconciliation"]
    B -. "Crash window" .-> X["Can abort between any two steps"]
    D -. "Crash window" .-> X
    F -. "ACK lost" .-> X
    H -. "Duplicate send" .-> X
```

Ask at **every milestone**:

1. What state is authoritative data in?
2. Which parts committed vs. exist only in RAM?
3. If the process vanishes permanently, which component discovers unfinished work?
4. When clients/workers retry, are operation IDs or CAS guarding against duplicates?
5. Post-recovery, what check proves the final state is right?

## 3. Transaction Failures: Rollbacks Must Be Verified After Transaction End

A transaction may group two writes needing atomicity, such as transferring 30 units between accounts:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 30
WHERE id = 101 AND balance >= 30;

UPDATE accounts
SET balance = balance + 30
WHERE id = 202;

COMMIT;
```

This is a **SQL outline**, not a complete safe implementation: verify affected row counts on both `UPDATE`s, enforce tenant/authorization boundaries, avoid crediting nonexistent accounts, and handle concurrency/isolation. If step two fails after step one and the service accidentally commits, business funds disappear.

### 3.1. Integration Tests Must Fault Mid-Way

```text
Setup, COMMIT:
    account A = 100
    account B = 50

Act:
    begin transaction
    debit A to 70
    inject failure before or during crediting B
    ensure transaction rolls back

Assert from a NEW connection/transaction:
    account A = 100
    account B = 50
    ledger/outbox has zero half-committed records
```

Reading back on the **same Java persistence context** or unfinished transaction can observe mutated RAM objects or uncommitted changes. Rollback proof must come from **authoritative state after the transaction boundary ended**.

### 3.2. With Spring `@Transactional`, Never Swallow Errors Wrongly

```java
@Service
public class TransferService {
    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(long from, long to, long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }

        int debited = accounts.debitIfEnough(from, amount);
        if (debited != 1) {
            throw new InsufficientFundsException();
        }

        int credited = accounts.creditExisting(to, amount);
        if (credited != 1) {
            throw new DestinationNotFoundException();
        }
    }
}
```

Repositories and exceptions here are application abstractions; the example assumes runtime exceptions and that both adapters share the **same transaction manager/connection**. Real DB tests catch bugs like an adapter opening its own `autoCommit=true` connection, committing half the work when the service throws.

Do not rely solely on unit tests:

```java
verify(repository).debitIfEnough(from, amount);
verify(repository).creditExisting(to, amount);
```

Two mock verifications prove nothing about whether the DB actually rolled back when step two failed.

### 3.3. Why Auto-Rollback Tests Create a False Sense of Security

Many test frameworks wrap tests in a transaction and auto-roll back for cleanup. That helps isolate test cases, yet **skips real commits**. Thus it fails to test:

- Deferred constraints or errors raised late at commit.
- `AFTER_COMMIT` callbacks and transactional event listeners.
- Visibility from another transaction after commit.
- Driver failures sending commit or receiving ACKs.

When testing commit behavior, let business transactions **actually finish**, then query via a fresh connection or framework-supported commit handling. Never treat `saveAndFlush()` or `EntityManager.flush()` as substitutes for `COMMIT`.

## 4. Most Frequently Missed Scenario: Lost ACK After Successful `COMMIT`

Suppose a client creates order `order-101`. The server commits cleanly and sends the response. The network drops right as the response travels back:

```mermaid
sequenceDiagram
    participant Client as Client
    participant App as Java API
    participant DB as PostgreSQL
    Client->>App: POST /orders, requestId=R1
    App->>DB: BEGIN; INSERT order; COMMIT
    DB-->>App: COMMIT OK
    App--xClient: HTTP 201 lost
    Note over Client: Client sees only a timeout
    Client->>App: Retry POST /orders, requestId=R1
    Note over App,DB: Must return prior result, never create a second order
```

If the client mints a fresh request ID per retry, or the service runs bare `INSERT orders` with auto-generated IDs, **two orders** get created for one intent. Happy-path tests running a single request never catch this.

### 4.1. Three Outcomes to Separate

| Client Observes | What Is Known | Safe Action |
| --- | --- | --- |
| Valid confirmed success | System reported meeting success preconditions per contract | Persist result / reconcile auxiliary systems per design |
| Confirmed rollback/rejection | No commit occurred for the operation per contract | Fix input or retry per error class and business preconditions |
| **Unknown outcome** | Timeout/disconnect may happen **before or after commit** | Look up request/operation ID; never assume rollback |

An `SQLException` or exception from `Connection.commit()` **does not always reveal final DB state**. Sending `COMMIT` successfully and losing the ACK cannot be fixed with a simple `catch` or blind auto-retry.

### 4.2. Tests Must Drop ACKs, Not Just Mock Pre-DB Failures

A test like:

```java
when(orderRepository.save(any()))
    .thenThrow(new TransientDataAccessException("timeout") {});
```

simulates the repository **failing before the service observes success**. It does not simulate a DB that already committed. Even if the service retries and passes, you still do not know whether production creates duplicate orders when failures hit **post-commit**.

A far stronger test case:

```text
Given:
  request_id=R1, no order R1 exists yet

When:
  send POST R1
  allow DB COMMIT to succeed
  drop response between API and client
  client resends the exact same R1

Then:
  only one business operation exists for R1
  retry response references the exact same order_id
  inventory decremented only once
  events/side effects may redeliver yet never apply twice
```

To control the exact failure window, use a fault proxy or a **test-environment-scoped hook** placed after commit and before response. Tests must inspect the real database; stubbing `save()` to return success/error is insufficient.

### 4.3. Idempotency Keys Need Scope and Durable Persistence

Reference design:

```sql
CREATE TABLE business_requests (
    tenant_id BIGINT NOT NULL,
    request_id UUID NOT NULL,
    command_type TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    status TEXT NOT NULL
           CHECK (status IN ('COMPLETED', 'REJECTED')),
    result_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, request_id)
);
```

This table is **illustrative only** and omits `PROCESSING` state; production implementations may need multi-phase models, constraints/checks, or transactions/locks managing concurrent in-flight requests. Essentials:

1. Bind request IDs to **exact tenant, command, and payload/fingerprint**.
2. Guard checking prior requests and creating new operations against **two concurrent requests** (unique constraints and appropriate transactions/locking).
3. Persist idempotency markers and internal side effects **atomically inside the same DB transaction** where possible.
4. If the same request ID arrives with differing content, **reject conflict** rather than replaying a different command's outcome.
5. Retain idempotency markers long enough relative to retry/replay windows; never purge early allowing duplicate creation.
6. For external side effects, know whether providers support idempotency keys plus their scope and TTL.

**Generating client UUIDs alone does not provide idempotency.** If the service fails to persist and enforce keys at an authoritative source, duplicate requests still execute twice.

### 4.4. Java Contract Example With Unknown Outcomes

```java
public record PlaceOrderCommand(
        UUID requestId,
        long tenantId,
        long productId,
        int quantity) {}

public sealed interface PlacementResult
        permits PlacementResult.Completed,
                PlacementResult.Rejected,
                PlacementResult.Unknown {
    record Completed(long orderId) implements PlacementResult {}
    record Rejected(String reasonCode) implements PlacementResult {}
    record Unknown(UUID requestId) implements PlacementResult {}
}
```

This illustrative Java snippet uses sealed interfaces, not built-in APIs. `Unknown` must expose a concrete **status lookup** or reconciliation path; never treat it as "definitively failed", nor auto-convert it into a fresh order command.

## 5. Retries: Retrying a Transaction Differs From Retrying a Side Effect

Retries fit well when a transaction hits a confirmed **deadlock** or **serialization failure**, provided you rerun the **entire transaction** on fresh data. Retries turn dangerous when side effects already escaped the transaction or commit outcomes are unknown.

### 5.1. Classify Errors Before Retrying

| Error Category | PostgreSQL Example | Reference Behavior |
| --- | --- | --- |
| Invalid input/constraint | `23502` NOT NULL, `23503` FK, `23514` CHECK | Reject or fix data; never infinitely retry identical input |
| Unique conflict | `23505` | Business contention or idempotency; read by key and handle in context |
| Deadlock | `40P01` | Roll back and retry **entire transaction** if safe |
| Serialization failure | `40001` | Retry fresh transaction, re-read data, re-evaluate business rules |
| Lock timeout | e.g., `55P03` | Bounded retry with backoff/budget, inspect contention policy |
| Connection acquisition failure | Pool out of connections | No SQL sent on that attempt; check load, backpressure, deadlines |
| Connection lost / commit timeout | Missing DB ACK | **Unknown whether committed**; reconcile first |
| Storage/DB unavailable | Server error, disk full, failover | Circuit breaker/budget, restore infra; avoid retry storms |

Exact SQLSTATEs depend on failure point and backend; drivers/frameworks wrap exceptions. Never write `if (ex instanceof DataAccessException) retry()` for everything. On an aborted transaction, roll back and start a fresh transaction before trying again.

### 5.2. Retries Need Bounds and Jitter

```text
Attempt 1: transaction hits confirmed serialization failure
Rollback
Short backoff + jitter
Attempt 2: fresh transaction, re-read fresh versions
If still failing:
  bounded backoff, stop at overall deadline
```

A retry policy should define:

- Which error classes retry vs. do not retry.
- Overall business operation deadline.
- Max attempts and exponential backoff with jitter.
- Whether driver, ORM, service, API gateway, and client also retry—preventing **multiplicative retries across layers**.
- Command idempotency and external side-effect handling.
- Abort/reconciliation rules when outcomes stay unknown.

Heavy retries under load trigger **retry storms**, worsening lock contention, pool exhaustion, and p99 latency. Never cite "retry test passed" as proof of resilience without measuring load and actual invocation counts.

### 5.3. Spring Transaction Proxy Caveat

Design pitfall:

```java
@Transactional
public void process() {
    try {
        doDatabaseWork();
    } catch (RuntimeException ex) {
        doDatabaseWork(); // retrying inside an already-errored transaction
    }
}
```

After a SQL error, the current transaction may be aborted or marked rollback-only. Retrying immediately **inside the same transaction** cannot safely proceed and can throw `UnexpectedRollbackException` or other errors at exit.

Place retry loops **outside transaction boundaries**, letting the transaction manager open and close a fresh transaction per attempt. With Spring AOP, avoid self-invocation bypassing `@Transactional`. Integration tests should verify real transaction counts and persisted state across attempts.

### 5.4. Do `PUT`, `DELETE`, and `INCREMENT` Share Idempotency?

- `PUT key=value` setting absolute values may be value-idempotent, yet not automatically idempotent for events, versions, timestamps, or audits.
- `DELETE key` can be safe to repeat when targets are stably identified, yet inspect generations, side effects, versions, and tombstones.
- `INCREMENT`, `DECREMENT`, "deduct stock", and "charge payment" are normally **non-idempotent** if rerun unconditionally.

That is why tests must assert **final domain invariants**, not merely verify repository or payment client invocation counts along one path.

## 6. Post-Commit Side Effects: If the JVM Crashes, Who Finishes?

Suppose ordering runs:

```text
BEGIN
  UPDATE inventory
  INSERT orders
COMMIT

Publish OrderCreated
Send confirmation email
Invalidate cache
```

The happy path looks neat, yet crashing **after COMMIT before Publish** leaves an order in the DB with zero downstream events. Flipping the order to publish before commit exposes consumers to ghost events when the DB rolls back.

### 6.1. Two Symmetric Failure Windows

| Ordering | Crash at Exact Window | Possible Outcome |
| --- | --- | --- |
| Publish event **before** DB commit | Event sent, then DB rolls back | **Ghost event**: consumers process nonexistent order |
| DB commit **before** publish | DB committed, then app crashes | **Lost event**: downstream never learns absent repair |
| Broker ACK, then crash before marking "sent" | Broker received event, publisher state unupdated | **Duplicate publish** on worker recovery |

`verify(publisher).publish(any())` only proves the service invoked the method; it tests neither **cross-resource outcomes** nor post-crash state.

### 6.2. Transactional Outbox Persists Intent Alongside Business State

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND available >= :quantity;

-- Application must verify affected row = 1 before proceeding.
INSERT INTO orders(tenant_id, request_id, product_id, quantity)
VALUES (:tenant_id, :request_id, :product_id, :quantity);

INSERT INTO outbox_events(event_id, aggregate_type, aggregate_id, payload)
VALUES (:event_id, 'ORDER', :order_id, :event_payload);

COMMIT;
```

This SQL illustrates **atomic write intent** only; running it requires valid schemas, `:order_id` generation, unique constraints, framework parameter binding, and affected-row checks. Plain JDBC uses `?` placeholders rather than `:name`.

Crucially, order and outbox **share the same DB transaction**, so if it rolls back, event intent rolls back too; if it commits, a restarting worker finds pending outbox rows.

```mermaid
sequenceDiagram
    participant App as OrderService
    participant DB as PostgreSQL
    participant Worker as Outbox worker
    participant Broker as Message broker
    App->>DB: BEGIN: order + inventory + outbox
    DB-->>App: COMMIT OK
    Note over App: Crash right after commit still preserves outbox
    Worker->>DB: SELECT pending outbox
    DB-->>Worker: Event E1
    Worker->>Broker: Publish E1
    Broker-->>Worker: ACK
    Worker->>DB: Mark E1 sent
```

Outbox provides **durable intent**, not "exactly-once delivery". Workers can republish if a crash hits between broker ACK and marking sent. Consumers must be **idempotent** or protect scoped effects equivalently.

### 6.3. Evidence Required at Two Layers

**Database integration test:**

```text
Rollback transaction -> no order, no outbox event.
Commit transaction   -> order and outbox event sharing request ID exist.
```

**Recovery/fault test:**

```text
Commit order+outbox.
Kill application before publish.
Restart outbox worker.
Event still publishes and consumer reaches expected state.
Kill worker after broker ACK before mark-sent.
Restart worker.
Event may redeliver yet business effect does not apply twice.
```

A single happy-path test checking "order created + email sent" tests none of those crash windows.

## 7. Consumer Crashes and Duplicate Handling: Recovery Does Not Mean Run-Once

With brokers and consumers, a classic flow:

```text
1. Consumer receives event E1.
2. Consumer updates read model in database.
3. Consumer commits database cleanly.
4. Consumer crashes before ACKing/committing offset to broker.
5. Broker redelivers E1.
```

If the consumer runs bare `UPDATE total = total + 1`, the read model increments **twice**. The broker honoring "at-least-once delivery" is working as contracted, yet **business side effects** still need deduplication.

### 7.1. Inbox Markers and State Updates in One Transaction

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Processing transaction:

```text
BEGIN
  INSERT processed_events(consumer_name,event_id)
    ON CONFLICT DO NOTHING

  If 1 new row inserted:
      update projection inside same transaction
  If marker already existed:
      skip side effect this run
COMMIT

After DB commit:
  ACK/commit broker offset
```

This is a **logical pattern**; implementations must check update counts on `INSERT ... ON CONFLICT DO NOTHING`, use a real transaction, and share the same DB/resource as the projection. Updating projections in another DB or calling external HTTP escapes local inbox atomicity.

### 7.2. Tests Must Crash Right After Side Effects

```text
Given:
  event E1 not yet in processed_events
  projection.count = 0

When:
  consumer receives E1, DB commits marker and count=1
  kill consumer before broker ACK
  broker redelivers E1, consumer restarts

Then:
  projection.count = 1
  processed_events holds exactly one marker (consumer, E1)
  offset/ACK eventually advances without getting stuck forever
```

A unit test asserting `verify(projectionRepository).increment()` ran once **cannot simulate broker redelivery** post-crash. Recovery tests need a broker/harness or realistic redelivery simulation paired with a real DB proving marker–projection atomicity.

### 7.3. Old Events Arriving After Newer Events

Deduplicating by event ID alone fails on **out-of-order delivery**:

```text
OrderUpdated(version=8, status=CONFIRMED)
OrderUpdated(version=7, status=PENDING)   <-- late retry
```

Unconditional overwrites let state **regress backward**. Recovery tests must inject duplicate, reordered, and delayed events to verify version/generation barriers. Strict-ordering flows need defined partition/aggregate keys and ordering protocols; never assume cluster-wide brokers preserve global order.

### 7.4. Deletes and Tombstones Must Also Survive Replays

If `CustomerDeleted(v9)` was processed and an archived `CustomerUpdated(v8)` replays, consumers must never resurrect the deleted record. Retain tombstones/version markers longer than event retention/replay windows and rebuild policies.

This is not merely eventual-UI polish: resurrecting deleted records can violate data-deletion obligations. Happy-path "DELETE then GET returns 404" never catches this.

## 8. Multi-System Workflows: No Automatic Cross-Resource Rollback

An e-commerce transaction can span:

```text
Order DB -> Inventory DB -> Payment provider -> Shipping provider
```

Spring `@Transactional` manages only resources bound to its transaction manager. It **never turns** four independent systems into one ACID transaction. If payment succeeds yet shipping fails, the application must surface and recover **partially completed** states.

### 8.1. Sagas/Workflows Are Not Mechanical Rollbacks

A workflow can persist:

```text
ORDER_CREATED
  v reserve inventory
INVENTORY_RESERVED
  v request payment with stable idempotency key
PAYMENT_PENDING
  v payment confirmed
PAID
  v prepare shipping
READY_TO_SHIP
```

When a step fails, the workflow can:

- Retry incomplete steps with stable idempotency keys.
- Reconcile state from authoritative systems.
- Run **compensation** steps (e.g., releasing reserved stock).
- Escalate to manual review when payment state is inconclusive.

**Compensation is not distributed transaction rollback.** Refunds are brand-new transactions that can lag or fail; they do not erase the initial charge from history. Workflow proof includes **durable state and post-crash resumability**.

### 8.2. Testing Lost ACKs From Payment Providers

```text
Given:
  payment operation ID=P1
When:
  provider accepted/charged P1
  API call times out before app gets response
  worker restarts and retries same P1
Then:
  zero duplicate business charges
  payment state reconciled
  order ends in right state (PAID/NEEDS_REVIEW...)
```

This test requires a **provider sandbox honoring idempotency contracts** or a faithful fault stub, paired with checking authoritative app state. Mocking `thenReturn(success)` checks only sunny days.

If a provider supports neither idempotency keys nor status queries, document that limit and build manual reconciliation; a client-generated UUID cannot enforce exactly-once charging alone.

### 8.3. Batch Checkpoints and Resumability

A 10,000-record batch import can crash after 6,000 rows. Restarting from 0 without idempotency duplicates 6,000 records. Continuing from 6,001 using only an in-RAM counter loses progress on process crash.

Sound design requires:

1. Stable **batch and per-item identifiers**.
2. Durable checkpoints storing offset/last-success ID and input generation.
3. Atomicity rules pairing item work with marking the item done.
4. Policy-driven retries/skips for bad items, never silently dropping data.
5. Reconciliation of input counts, successes, errors, duplicates, and business totals.

**Never equate `processed_count=6000` with "the first 6,000 items committed"** when workers process concurrently/out of order. Checkpoints must capture exact processed sets or a reliable linear order.

## 9. Backup vs. Restore: Having Backup Files Is Not Recovery Proof

A system can log `backup_job_status=SUCCESS` every night yet fail restoration because:

- Missing part of an **incremental backup chain** or WAL archive.
- Backups live in the same failure domain and died alongside the primary.
- Decryption keys vanished, or credentials/IAM policies deny read access.
- Backups contain old schemas incompatible with current migrations/applications.
- Snapshot covers one DB while business state spans brokers/object stores.
- Files are corrupt or only partly checksummed, never test-restored.
- Restore duration blows past business SLOs.

Always separate **backup creation success** from **restore verification success**.

### 9.1. RPO and RTO Are Contracts, Not Slogans

**Recovery Point Objective (RPO)**: maximum acceptable data loss measured in time or approved operation scope when recovering from a defined incident.

**Recovery Time Objective (RTO)**: target elapsed time to restore service to acceptable operational levels after an incident, including correctness and readiness checks.

Hypothetical example:

```text
RPO = max 5 minutes for eventual reporting.
RTO = max 60 minutes for read API availability.
```

These illustrative numbers **never apply by default** to payments or zero-data-loss systems. One app can assign different RPO/RTO values to orders, payment ledgers, reports, and caches.

Specifically, **RPO=0 holds only within the designed failure model and commit acknowledgment protocol**. Never claim zero data loss with one primary and a daily backup merely because unit tests passed.

### 9.2. Experiments Must Measure RPO/RTO From Simulated Failures

```text
T0: commit test records carrying sequence numbers and timestamps.
T1: record which writes received application ACKs.
T2: simulate losing primary/volume/region per failure model.
T3: initiate restore or failover.
T4: system recovers, passes health checks and correctness checks.

Observed RTO: elapsed time from failure until service qualifies to serve.
Observed RPO: set of ACKed writes missing post-recovery,
              converted into loss window per definition.
```

Measure more than the database process coming back up. If the API serves stale caches/replicas, missed outbox replays, or fails on schema mismatches, the service **has not reached acceptable recovery**.

### 9.3. PostgreSQL WAL, Base Backups, and PITR

In PostgreSQL, the **Write-Ahead Log (WAL)** records changes supporting durability/recovery and physical replication. **Point-in-Time Recovery (PITR)** requires combining base backups with matching WAL segments, recovery config, and target timelines/points.

Happy-path row insert/read tests never verify:

- Is the WAL archive complete and accessible?
- Is the backup chain unbroken?
- Can recovery stop just before an accidental deletion?
- Are tables, indexes, constraints, and data consistent post-restore?
- Could restore overwrite newer data or drop ACKed transactions?

**Never delete WAL or drop replication slots recklessly to clear full disks**, as that breaks recovery and replication chains. Investigate root causes—lagging slots/replicas, failing archives, retention configs—and resolve per runbook.

### 9.4. Testing Restore From Before a Data Deletion

If personal data was deleted at T2 and you restore from a T1 backup, pre-T2 data can **resurrect**. Maintain a deletion ledger or replay log independent of restore points, isolate restored environments, and reapply deletion requests before opening traffic.

Restore tests must assert not only "expected row count present", but also **no purged data reappeared**, plus intact permissions, encryption, and retention compliance.

## 10. Recovering From Database Failover and Replication Lag

Systems with read replicas or multi-region deployments can reroute traffic after primary loss. Yet **failover does not automatically preserve every ACKed write** if replication includes asynchronous gaps and contracts did not require waiting for durable remote confirmation.

### 10.1. Distinguish Write Milestones

```text
Client                  Primary                 Replica
   | INSERT               |                       |
   |--------------------->|                       |
   |                      | WAL/local commit      |
   |<--- COMMIT ACK ------|                       |
   |                      |-- WAL streaming ----->|
   |                      |                       | replay/apply
```

If the primary ACKs before the replica receives/replays the change, an early failover can promote a replica missing that write, depending on product, replication mode, and promotion rules. **Never assume having a replica guarantees ACKed writes exist on replicas.**

Stages to distinguish:

- **Sent:** primary transmitted the change.
- **Written/flushed:** replica received/persisted up to a WAL position per protocol.
- **Replayed/applied:** replica applied the change and can serve results per snapshot rules.
- **Client-visible:** applications reading that node observe it under their consistency requirements.

Exact metric names and ACK modes depend on PostgreSQL or other DB setups; no single lag number represents all milestones.

### 10.2. Testing Read-Your-Writes and Failover

Controlled test case:

```text
Given:
  key K has value=v1 on primary and replica
When:
  client writes K=v2, receives ACK
  deliberately induce replica lag or failover per test setup
  client reads K via post-failover read routing
Then:
  result honors published read consistency / RPO contract
  if unable to satisfy, API returns appropriate error/temporary status
  never silently claims latest read while returning v1
```

For products promising read-your-writes, use version/LSN tokens or authoritative primary reads. For eventual-consistency systems, measure **convergence time** and stale bounds rather than expecting instant replica visibility.

### 10.3. Fencing to Prevent Two Primaries Accepting Writes

Failover tests must verify defense against **split-brain** or stale leaders accepting writes across network partitions. Checking "new primary returns 200" is nowhere near enough:

- Was the old primary rejected/fenced?
- Did client and worker routing update consistently?
- Can two nodes both acknowledge writes during the switchover window?
- Once connectivity heals, how do logs/transactions and split branches resolve?

Split-brain prevention depends on DB/HA orchestration and the failure model. Never invent leader election by caching `is_primary=true` without proper consensus/fencing and ownership rules.

### 10.4. Backups Differ From Replication

Replication propagates **logic errors** like `DELETE FROM orders` or bad migrations onto replicas very fast. Replicas never replace **historical backups** or PITR for rolling back mistakes. Conversely, daily backups never replace fast failover on primary hardware death.

Recovery strategies must independently test **high availability** (minimizing downtime), **durability** (bounded data loss), and **backup/restore** (returning to valid past points). Never assume having one covers the other two.

## 11. Broken Schema Migrations: App Rollback May Not Suffice

Happy-path CI typically tests migrations on empty databases. Production holds millions of rows, live queries, and concurrent app versions.

Suppose changing `full_name` to `given_name`/`family_name`. Direct migration:

```sql
ALTER TABLE customers DROP COLUMN full_name;
```

breaks remaining old app pods querying the old column and can lose unbackfilled data. **Rolling back the app by redeploying the older binary does not recreate dropped columns or revert transformed data.**

### 11.1. Expand–Migrate–Contract

Phased risk-reduction strategy:

```text
Phase A — EXPAND
  Add new columns/schemas compatible with legacy apps.
  Deploy code capable of reading/writing across transition boundaries.

Phase B — MIGRATE
  Backfill in checkpointed batches.
  Monitor errors, progress, and reconcile data.
  Switch read paths/ownership per version.

Phase C — CONTRACT
  Drop legacy structures only once all writers/readers have migrated.
  Prepare backups and recovery paths as needed.
```

Dual-writing, when used, must handle ordering, idempotency, and drift—it does not guarantee columns stay synced if one write fails. **Phasing does not replace backward/forward compatibility tests** across live app versions.

### 11.2. Migration Scenarios to Test

| Scenario | Test Action | Invariant to Verify |
| --- | --- | --- |
| Migration starts then fails | Inject failure mid-step or mid-batch | Schema/data remain safely retryable/recoverable |
| Old and new apps coexist | Run both versions during rolling deploy | Zero read/write errors from missing columns |
| Backfill restart | Kill worker after checkpoint | Zero lost/duplicated rows; progress resumes |
| DDL waiting on lock | Hold active lock while starting migration | Times out/aborts per runbook without hanging traffic |
| Application rollback | Redeploy old binary on expanded schema | Old code works cleanly during promised rollback window |
| Dropping legacy structure | Run contract while old reader remains (test) | Dependency detected; never dropped prematurely |
| Restore old backup | Restore schema/data then run compatible migrations | Data returns to healthy servable state |

Not all DDL statements share identical transactional behavior across DBs; PostgreSQL supports transactional DDL for many operations, while specific commands/modes or migration tools require separate workflows. Verify tool versions and transaction behavior; **never assume every migration auto-rolls back**.

### 11.3. Recovering From Bad Data Backfills

If a migration script corrupts `tenant_id` or mangles emails across millions of rows, rolling back app binaries changes no data. You need:

- Checkpoints and validation on representative datasets.
- Backups/PITR or reconciliation sources sufficient to repair.
- Before/after row-count, aggregate, and invariant queries.
- Idempotent batch stop/retry controls.
- Repair plans for partially committed batches.

Running migrations on an empty DB proves none of these. Recovery drills should seed **deliberately tricky test data**, run the migration, and verify state after each phase.

## 12. Caches, Search, and Read Models: System Recovers Yet Data Stays Wrong

The primary DB may recover cleanly while caches or search indexes still serve pre-incident snapshots. Routing clients there exposes stale or wrong states.

### 12.1. Stale Cache-Fill After Commit

```text
Reader A: cache MISS, SELECT DB gets order version=7.
Writer B: COMMIT order version=8 and invalidates cache.
Reader A: cache PUT version=7 AFTER invalidation.
Reader C: cache HIT version=7.
```

Happy-path "UPDATE then GET sees v8" passes unless tests force this exact interleaving. Put a barrier after Reader A's `SELECT` and before `PUT`, run Writer B, and verify **version barriers, CAS caches, or TTL/repair contracts** block unbounded staleness.

### 12.2. Rebuilding Search From an Old Snapshot

A recovery job may rebuild search from DB snapshot T1 while primary already moved to T2:

```text
T1: orders snapshot holds order-101 status=PENDING
T2: DB status=SHIPPED, event v8
T3: Reindex from T1
T4: Search returns PENDING unless v8 changes replay
```

Tests must verify:

- Which **offset/LSN** synchronizes snapshot and CDC/event log?
- Does the reindexer replay mutations arriving after the snapshot?
- Are events idempotent and version-checked?
- Does the new index take traffic only after catching up to the required mark?
- If offsets/cursors are lost in a crash, can it replay/reconcile cleanly?

An HTTP 200 from reindexing or matching "document counts" never proves field states and versions are accurate.

### 12.3. Recovery Creating Duplicate Data

An outbox or CDC consumer restarting from an old checkpoint can replay thousands of events. If read models run unguarded `UPDATE count=count+1`, metrics inflate even when the primary DB stayed accurate.

Post-recovery tests must compare **projections against authoritative sources** using reconciliation or quantitative invariants, not merely checking that queue backlogs hit zero.

### 12.4. Systems at Mismatched Restore Points

Primary DB at T2, object storage at T1, and search index at T3 yield inconsistent states. If an invoice record exists yet its PDF file was not restored, the API cannot pretend everything is healthy.

For multi-resource recovery:

1. Maintain a manifest of dependent resources to restore.
2. Track restore timestamps/generations of authoritative sources.
3. Define rebuild/repair rules per read model.
4. Define API states while dependencies lag (degraded/read-only/blocked).
5. Enforce acceptance criteria before opening full traffic.

**"DB health check green" never means all business data recovered properly** when dependent systems are missing or out of sync.

## 13. Building a Test Pyramid With a Dedicated Recovery Layer

Not every unit test needs a real database and network fault injection. Place **each property at the layer able to observe it**.

| Layer | Tools / Sources | Suitable Evidence | Limitations |
| --- | --- | --- | --- |
| Unit w/ mocks/fakes | JUnit, Mockito, fake clocks/repos | Business rules, retry policies, error mapping, state transitions | No real commits, locks, storage, or drivers |
| Repository integration | Test PostgreSQL, JDBC/JPA, migrations | Constraints, SQL, mappings, rollback/commit, generated values | Does not test whole-system crashes/failovers |
| Concurrency integration | Multiple connections/txs, barriers | Lost updates, unique races, deadlocks, isolation, CAS | Covers only tested interleavings |
| Component fault tests | Real DB + workers/brokers/caches or faithful doubles | Lost ACKs, crash windows, outbox replays, idempotency | May miss regional topologies/faults |
| Recovery/DR drills | Backups, WAL/archives, restore targets, failover rehearsals | Observed RPO/RTO, restore correctness, deletion replays | Expensive; cannot prove every failure mode |
| Production canary/monitoring | Metrics, logs, traces, synthetic probes | Detects drift and real recovery times in ops | Never run destructive fault tests in prod |

Pragmatic cadence:

```text
Every commit:
  unit tests + fast repository integration tests.

Every transaction/adapter change:
  concurrency and commit/retry-boundary fault tests.

Every outbox/worker/migration change:
  fault-injection & resume/replay tests.

Periodically and before high-risk releases:
  backup restore drills + failover + reconciliation.
```

Adjust cadence to risk and CI capacity. What matters is not raw test count, but that **every high-consequence failure mode has matching tests or operational verification**.

### 13.1. Minimum Fault Matrix for Order Creation

| Fault Location | Expected Effect | Verification Oracle |
| --- | --- | --- |
| Before `BEGIN` | Nothing written | No new order or request marker |
| After `UPDATE inventory`, before `INSERT order` | Whole transaction rolls back | Inventory unchanged; no order/outbox |
| After `INSERT order`, before `COMMIT` | Rolls back on disconnect/crash | Zero partial state committed |
| After `COMMIT`, before HTTP ACK | Retry returns identical outcome | One order and one stock decrement |
| After `COMMIT`, before outbox publish | Worker resumes sending intent | Zero lost events |
| After broker ACK, before mark sent | May republish | Consumer prevents duplicate side effects |
| After consumer DB commit, before broker ACK | Broker redelivers | Projection/ledger reflects one logical op |
| After cache invalidation, before stale load `PUT` | Stale fill attempted | Version barrier or freshness contract holds |
| During DB failover | Connections fail/switch nodes | Outcome & RPO match contract, no split-brain |
| During old snapshot restore | State rewinds | Allowed loss reconciled properly |

A test checking only **"HTTP 201, SELECT orders returns row"** covers exactly one cell of this matrix. Not every cell must run on every commit, yet **every cell needs a clear owner and verification path**.

## 14. Testcontainers and Real Databases: Designing Rollback Tests

These Java snippets illustrate JUnit 5, JDBC, and a PostgreSQL container for integration tests; imports, dependencies, container runtime setup, and migration wiring depend on your project.

```java
@Testcontainers
class TransactionRecoveryIT {
    @Container
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine");

    Connection connect() throws SQLException {
        return DriverManager.getConnection(
            db.getJdbcUrl(), db.getUsername(), db.getPassword()
        );
    }
}
```

The container runs real PostgreSQL, yet **has no schema** in this snippet. Real apps should apply production migrations, constraints/triggers, and fixtures. Never mistake an empty container with two handwritten tables for production topology.

### 14.1. Intentional Errors to Observe Real Rollbacks

Assume `accounts(id PRIMARY KEY, balance NUMERIC(18,2) NOT NULL CHECK(balance >= 0))`. Test transaction:

```java
void transferThenFail(Connection c) throws SQLException {
    try (PreparedStatement debit = c.prepareStatement(
            "UPDATE accounts SET balance = balance - ? " +
            "WHERE id = ? AND balance >= ?")) {
        debit.setBigDecimal(1, new BigDecimal("30.00"));
        debit.setLong(2, 101L);
        debit.setBigDecimal(3, new BigDecimal("30.00"));
        if (debit.executeUpdate() != 1) {
            throw new SQLException("Account cannot be debited");
        }
    }
    throw new IllegalStateException("Injected failure before credit");
}

@Test
void rollsBackAfterFirstWrite() throws Exception {
    // Fixture: A=100, B=50 previously COMMITted.
    try (Connection c = connect()) {
        c.setAutoCommit(false);
        try {
            transferThenFail(c);
            fail("Expected injected exception");
        } catch (IllegalStateException injected) {
            c.rollback();
        }
    }

    // A NEW connection reads A=100, B=50 and ledger/outbox.
    // Assertions belong here, not on uncommitted Java objects.
}
```

This **incomplete test skeleton** omits setup/assertions/DDL; it shows where fault hooks and rollbacks sit. Run against real repositories/services when testing transaction managers and connection ownership; raw JDBC tests alone do not prove Spring methods share the right connection.

### 14.2. Inject at Multiple Points, Not Just Method Entry

Suppose the app provides test-scoped hooks:

```java
public interface FailurePoint {
    void hit(String checkpoint);
}

public final class NoFailure implements FailurePoint {
    @Override
    public void hit(String checkpoint) { }
}
```

Inside business/test-harness code:

```text
checkpoint "after-inventory-update"
checkpoint "after-order-insert"
checkpoint "before-commit"
checkpoint "after-commit-before-response"
checkpoint "after-publish-before-mark-sent"
```

Well-placed **failure points** reproduce rare schedules random kills miss. Yet distinguish **throwing in-JVM exceptions** from **real process crashes**:

- `throw` can be caught and cleanly rolled back by transaction managers.
- `System.exit`/SIGKILL denies `finally` blocks, callbacks, and cleanup.
- Network drops do not kill the DB; the DB can finish committing.
- Disk/node/region loss is fundamentally different from thread or network errors.

Different tests complement each other; **a single fake exception never represents all failures**.

### 14.3. Use Multiple Connections for Concurrency Invariants

"Never oversell" tests need two independent connections/transactions:

```text
Setup: inventory.available = 10, COMMIT.

Worker A: reads available=10; barrier before write.
Worker B: reads available=10; barrier before write.

Barrier opens:
  both A and B attempt reserve quantity=6.

Assert after all transactions complete:
  only one reserve succeeds.
  inventory.available = 4.
  never two orders both in RESERVED state.
```

In PostgreSQL, conditional `UPDATE ... SET available=available-6 WHERE available>=6` with affected-row checks guards that row invariant. Tests must run the real adapter rather than mocking `reserve` to return success.

**Barrier caveat:** placing a barrier before a SQL call that can block risks deadlocking the test if one worker waits on a row lock **before reaching the barrier**. Add timeouts and cleanup on every future/barrier/statement instead of unbounded `Thread.sleep()`.

### 14.4. Use Testcontainers Within Its Limits

Testcontainers validates JDBC/schemas/commits/rollbacks against real PostgreSQL and some lifecycle faults. Yet it **does not reproduce**:

- Multi-region storage with real replication lag.
- Production managed-DB durability/failover parameters.
- Long-term backup restores across cloud environments.
- Production network latency, topology, and real load.
- Disk corruption or split-brain scenarios.

Those require **isolated recovery drills/chaos tests**, or verified evidence from provider configuration. Never call a container restart "DR tested" if the requirement covers losing a region.

## 15. Chaos / Fault Injection: Verify Outcomes, Not Mere Restarts

A worthwhile chaos test answers: **which fault was injected**, **what work was in-flight**, **was post-recovery state accurate**, and **did duration/data loss stay within bounds**.

### 15.1. Controlled Experiment Procedure

1. Use an **isolated test/staging environment** with reconcilable synthetic data—never run destructive faults on production DBs.
2. State the failure model: app loss, broker loss, primary loss, or timed network partition.
3. Run a **write probe** using monotonic request IDs/sequences, recording ACKed operations.
4. Inject faults at deterministic milestones rather than random kills alone.
5. Trigger the fault under live workload and log the timeline.
6. Recover strictly per real runbooks, **no manual ad-hoc DB fixes** unless testing manual recovery.
7. Query authoritative DB, reconcile outbox/broker/consumers and domain invariants.
8. Measure RPO/RTO, duplicates, lost events, stuck states, and manual interventions.
9. Repeat across distinct fault windows, documenting results and untested gaps.

### 15.2. General Fault-Injection Matrix

| Fault | How to Simulate in Test | Evidence to Collect |
| --- | --- | --- |
| JVM kill before commit | Kill service after uncommitted `UPDATE` | Transaction rolled back/recovered cleanly, no partial commit |
| JVM kill after commit | Kill before HTTP response or publish | Idempotency marker/outbox intact, retry creates no duplicate |
| DB connection cut | Proxy/network drop during execution/commit | Result classified unknown and reconciled |
| Broker ACK lost | Broker processes, drops response to producer | Publish retry causes no double business effect |
| Consumer restart | Stop after projection commit, before broker ACK | Inbox/dedup and replay work cleanly |
| Pool exhaustion | Hold pool connections briefly in test | Timeouts/backpressure engage, zero leaked connections |
| Lock contention | Concurrent transactions updating hot row | Invariants and retry budgets hold, no infinite deadlocks |
| Primary restart/failover | Restart/kill instance per test topology | Contracted RPO/RTO and zero split-brain |
| Replica lag | Pause replication/apply | Read paths honor consistency contract |
| Disk full | Simulate on quota-bounded test volume | DB/app reject writes cleanly; no fake commit success |
| Backup restore | Deliberate restore from base backup/PITR | Schema/data intact, service serves, loss bounded |
| Interrupted schema migration | Kill backfill/migration mid-phase | Resume/rollback plan and backward compatibility |

Never trigger all faults at once before establishing baselines. Losing DB, broker, and inter-region networking simultaneously obscures root causes. Start with **one fault at one window**, then combine once observability and oracles mature.

### 15.3. Required Test Report Details

```text
Test ID: crash-after-commit-before-http-ack
Backend/version: PostgreSQL test version X
Code/schema version: build & migration id
Input command: request_id=R1, quantity=2
Fault point: after commit, before HTTP response
Observed client: timeout
DB result: one order + one inventory decrement
Retry result: returned same order id
Outbox result: one logical event, delivery may repeat
Consumer result: zero duplicate side effects
Recovery time: measured from crash to verified serving
Status: PASS/FAIL + evidence traces/queries
```

Printing `"Application restarted successfully"` is insufficient. Log **post-failure invariants**, timelines, schema versions, and checkpoints; never imply one test proved immunity against all hardware failures.

## 16. Recovery Observability: Can You Spot Unfinished Work After Restart?

A system can auto-recover cleanly yet lack telemetry, leaving operators blind to stuck work. Recovery design must pair with **post-failure state visibility**.

### 16.1. Signals to Measure

| Group | Metrics / Logs / Traces Needed | Risk If Unmeasured |
| --- | --- | --- |
| Transactions | Commit success/failure, rollbacks, deadlocks, serialization conflicts, unknown outcomes | Cannot tell transient errors apart from committed writes |
| Idempotency | Request ID conflicts, duplicate retries, unreconciled operations | Silent duplicate orders/charges |
| Outbox | Pending count, oldest pending age, publish attempts, error counts | DB committed while downstream missed events |
| Consumers/inbox | Lag, retry counts, poison messages, dedup hits, dead-letter queues | Stale read models or stalled processing |
| Workflows/Sagas | State age, stuck transitions, pending compensations, manual reviews | Unfinished business flows stranded forever |
| DB replication | Lag, role changes, failover counts, apply positions | Stale reads or unknown lost data |
| Backups/archives | Backup job/chain age, WAL archive gaps, key accessibility | Believing backups exist while restores fail |
| Restores/DR | Drill timestamps, observed RPO/RTO, correctness pass rates | Recovery promises with zero proof |
| Reconciliation | Drift counts, repaired items, reconciliation backlog | Service runs while business states stay out of sync |

Never attach raw emails, payment cards, tokens, or unbounded per-order IDs as metric labels. Use **operation types, targets, regions/shards, error categories, and build versions**; keep request IDs in access-controlled, retention-bounded traces/logs.

### 16.2. Reconciliation Is a Recovery Mechanism, Not Just a Report

A reconciliation job can compare:

```text
orders(PAID)             <-> confirmed payment operations
orders(RESERVED)         <-> inventory reservations
orders(status)           <-> search/read model versions
outbox(event_id)         <-> consumer applied/inbox markers
deletion requests        <-> cache/search/analytics/object versions
```

Upon mismatch, follow policy:

1. Identify the **authoritative source** for each state type.
2. Trace related commands/events/transactions via stable IDs.
3. Distinguish merely **lagging** data from lost/corrupt data.
4. Repair idempotently using versions/generations to avoid clobbering newer writes.
5. Flag states for review when automatic resolution is unsafe.
6. Re-verify invariants post-repair and keep minimal audit evidence.

An automated worker blindly overwriting discrepancies from an arbitrary source can cause a worse secondary outage. **Reconciliation must obey data ownership and business rules**, never mere row-count matching.

### 16.3. Recovery Readiness Needs an Owned Dashboard

Periodic operational dashboards should display:

```text
Last successful backup: ...
Last verified restore drill: ...
Last known good restore point: ...
RPO measured vs target: ...
RTO measured vs target: ...
Outbox max pending age: ...
Saga max stuck age: ...
Unresolved unknown commits: ...
Schema migration rollback/recovery plan tested: yes/no
```

If any line lacks data, display **unverified** rather than defaulting to `PASS`. Notably, nightly backups never test-restored must display as **backup exists, restore unverified**.

## 17. Recovery Runbook: Before, During, and After Incidents

### 17.1. Before Incident — Prepare Recovery Conditions

- Define RPO/RTO per data class and failure model, approved by owners.
- Set up backups, WAL/archives, replication, and recovery access/decryption keys.
- Maintain inventory of DBs/schemas/regions/brokers/object stores/caches and dependencies.
- Preserve migration history, DB configs, and ability to deploy binaries matching backups.
- Design operation IDs, idempotency, outbox/inbox, and workflow checkpoints.
- Collect metrics/traces and build reconciliation dashboards.
- Run restore drills in **isolated** environments, recording actual timings and outcomes.
- Designate who holds authority to trigger failovers, restores, read-only modes, and traffic cutovers.

An unpracticed runbook is just a document. Ensure on-call engineers have **real permissions and tools** to retrieve backups and decryption keys when authorized—never testing by pasting secrets into chats or logs.

### 17.2. When Incident Hits — Contain Further Damage

1. Scope the failure: JVM loss, DB primary loss, storage loss, broker loss, or network partition?
2. Assess potentially **unknown** in-flight transactions/side effects.
3. Protect data: never simultaneously fail over and restore multiple sides before confirming roles/fencing.
4. If needed, shift risky write paths to **read-only/degraded mode** per contract.
5. Contain retry storms via bounded queues, circuit breakers, and backoff.
6. Capture evidence: timelines, last ACKed request IDs, WAL/replica positions, outbox lag, error logs.
7. Execute rehearsed failover/restore steps under clear ownership.

Never run `pg_terminate_backend` or drop replication slots rashly just because queries slowed down. Those actions can break transactions, replication/backup chains, and forensic trails needed for recovery.

### 17.3. After DB Returns — Do Not Rush Opening Full Traffic

Verify:

```text
Database:
  schemas/migrations valid?
  ACKed data within RPO bounds?
  constraints/indexes/permissions intact?

Application:
  operation idempotency markers intact?
  retries creating zero duplicates?
  partial transactions rolled back/cleaned?

Downstream:
  outbox/inbox/backlogs drained?
  cache/search projections version-synced?
  linked files/objects available?

Safety:
  post-restore deletion ledger replayed?
  tenant isolation and privileges unaltered?
  APIs blocked from serving unverified data?
```

Route full traffic only after passing **approved acceptance criteria**. If only partially recovered, clearly expose degraded/partial status rather than declaring full recovery simply because health checks return 200.

### 17.4. Post-Incident — Add Regression Tests

Postmortems should separate:

- **Trigger:** e.g., DB disconnect during commit phase.
- **Root cause/fragile design:** missing idempotency, retrying every timeout.
- **Detection gap:** not measuring unknown commits or duplicate operations.
- **Recovery gap:** missing reconciliation or outbox lag alerts.
- **Regression test:** inject fault post-commit before ACK, retry same request ID, assert final state.
- **Runbook improvement:** owners, SLAs, permissions, and decision gates.

Do not "fix" solely by raising timeouts; if commit succeeded and ACK dropped, larger timeouts never eliminate post-commit network drops.

## 18. Common Misconceptions When Testing Only the Happy Path

### 18.1. "`@Transactional` Rolls Back Everything Together"

No. `@Transactional` covers only resources properly managed by its transaction manager through appropriate proxies/boundaries. HTTP providers, brokers, Redis, or secondary DBs do not auto-roll back with JDBC transactions. Outboxes, idempotency, or dedicated workflows and tests are needed.

### 18.2. "Timeout Means the Operation Never Ran"

No. The ACK may have dropped post-commit, or the provider already charged. Tests must produce **unknown outcomes** and reconcile via operation IDs rather than retrying with fresh IDs.

### 18.3. "Retries Automatically Heal Every Transient Error"

Retries help when transient failures are classified accurately, yet can spark retry storms or duplicate side effects. Require backoff, budgets, fresh transactions, idempotency, and stop conditions.

### 18.4. "Worker Restarting Cleanly Means Work Recovered"

No. Workers can lose in-RAM offsets/checkpoints, process duplicates, or drop half-batches. Test crashes after each commit/ACK milestone and inspect final output.

### 18.5. "Replicas Eliminate the Need for Backups"

False. Replication propagates logic bugs and accidental deletions to replicas. Backups/PITR restore past states; replication typically serves HA/read scaling under distinct contracts.

### 18.6. "Backup Job Succeeded, So RTO Is Met"

No. RTO must be measured end-to-end via restore/failover drills until the system **serves accurately**, including schemas, dependencies, decryption keys, reconciliation, and health/correctness checks.

### 18.7. "Losing an ACKed Transaction After Failover Is Impossible"

You cannot conclude that without knowing the replication/durability contract. With async replication and failover to a lagging replica, recent commits can be missing on the promoted node. Tests must verify RPO, ACK policies, and primary-loss cases.

### 18.8. "Rolling Back Java Version Restores Data After a Bad Migration"

No. Schemas and data may already be altered/dropped. You need expand–migrate–contract, checkpoints, rollback/repair plans, backups, and representative migration tests.

### 18.9. "Rebuilt Caches/Search Indexes Are Guaranteed Correct"

No. Rebuilding from stale snapshots misses recent updates/deletes; replaying old events can regress versions. Enforce CDC/LSN marks, version barriers, and reconciliation.

### 18.10. "One Green Chaos Test Proves Every Failure Mode"

No. It proves behavior for **the tested config, fault point, and schedule**. Different concurrency, hardware faults, latencies, and loads behave differently. Define clear failure models and diversify tests by risk.

### 18.11. "An Order Row in DB Means the Whole Workflow Finished"

No. Payments, inventory reservations, shipping, notifications, and projections may remain incomplete or duplicated. Check workflow state and reconciliation criteria, not merely `orders` row count.

### 18.12. "Auto-Rollback Test Cleanup Tested Commit Behavior"

No. Auto-rolling-back Spring tests can skip `AFTER_COMMIT` listeners and commit-time errors. When verifying durability/commits, let transactions actually finish and read from fresh transactions.

## 19. Checklist: Is the Persistence Design Truly Recoverable?

When reviewing a new feature or storage boundary change, check sequentially:

1. **Failure model defined?** App crash, lost ACK, DB failover, broker restart, operator mistake, region loss—what is supported vs. unsupported?
2. **Business invariants documented?** Uniqueness, balances, stock, no duplicate orders, no projection regressions.
3. **Which layer do happy-path tests hit?** Mocks, fakes, real DB, end-to-end, or distributed topology?
4. **Multi-point rollback tests?** Faults after first SQL, after `flush`, before commit, at commit.
5. **Readback after transaction ends?** Never use in-RAM objects or same persistence context as commit proof.
6. **Concurrent transaction tests?** Lost updates, unique violations, write skew, version conflicts per protected invariants.
7. **Rejections/rollbacks separated from unknown commits?** Never retry blindly on timeouts.
8. **Stable operation/request IDs?** Persist idempotency markers scoped by tenant/command/payload.
9. **DB unique/conditional constraints?** Service-level `exists` then `insert` does not guard races.
10. **Bounded retry budgets?** Error classes, backoff/jitter, overall deadlines, retry layers, fresh transactions.
11. **External side effects?** Payments, emails, brokers, caches, object storage—which transaction truly coordinates them?
12. **Durable intent/outbox?** If crashing right after commit, what resumes pending work?
13. **Consumer inbox/dedup and version guards?** Do broker redeliveries or out-of-order events corrupt state?
14. **Durable batch/worker checkpoints?** Mid-run restarts neither drop nor double-process items.
15. **Restores actually drilled?** Base backups, incremental chains, WAL, keys, IAM, and schema versions intact?
16. **RPO/RTO defined per data class and failure type?** Backed by measured evidence?
17. **Failover fencing and role control?** No two primaries accepting conflicting writes.
18. **Staleness in replicas/caches/search?** Which read paths demand freshness, and how do versions/lag/rebuilds work?
19. **Migration recovery plans?** Expand–migrate–contract, backfill checkpoints, compatibility, and restores.
20. **Deleted data resurfacing post-restore?** Durable deletion ledgers and pre-go-live replays tested?
21. **Reconciliation implemented?** Row counts alone are insufficient; verify states/amounts/versions against authoritative sources.
22. **Recovery telemetry?** Unknown commits, outbox age, stuck sagas, backup age, restore drills, duplicate retries.
23. **Safe test hygiene?** Synthetic data, isolation, and cleanups; never run chaos or deletes on production.
24. **Claims match evidence bounds?** "Passed JVM kill" differs from "survives region loss"; "backup exists" differs from "restore verified."
25. **Operational ownership?** Runbooks, credentials/permissions, rollback plans, on-call/escalation, and drill schedules.

### 19.1. Quick Reality Check Before Declaring a Feature Done

| Evidence Currently Available | Status You Can Claim | What Remains Unproven |
| --- | --- | --- |
| Mockito happy-path passes | Service handles mocked outcomes on tested branch | Database transactions/durability |
| Integration test commit + readback | Reads/writes match on tested DB, schema, and setup | Retry safety after lost ACK |
| Fault test: kill pre-commit + readback | Pre-commit rollback/recovery works in tested scenario | Post-commit crash preserves events |
| Fault test: crash post-commit + outbox replay | Intent survives in tested window | Consumers avoid duplicate effects if untested |
| Consumer redelivery + inbox test | Side effects deduplicated in tested case | All off-DB effects are exactly-once |
| Backup job succeeded | Backup artifact created/logged | Restore or RTO verified |
| PITR restore drill passes + consistency checks | Restored to tested point and service passes checks | Every storage/region fault is recoverable |
| Multi-region failover drill passes | Tolerated simulated fault under tested config/load | Zero risk under other failure modes |

## 20. Self-Check Questions

**Question 1.** A `POST /orders` test returns `201` and `SELECT COUNT(*)=1`. Is that enough to conclude retries after timeout are safe?

**Hint:** No. Simulate lost ACK post-commit, retry with the same request ID, and verify only one logical order/stock decrement persisted.

**Question 2.** Why doesn't an `SQLException` from `commit()` always mean rollback?

**Hint:** The DB may have committed while the client lost connectivity before receiving ACK. The outcome is **unknown**, requiring reconciliation by operation ID or authoritative state.

**Question 3.** A mocked repository throws `DeadlockException` and the service retry passes. What did the test prove?

**Hint:** The service handles a simulated exception per policy. It proves neither real DB deadlock behavior, rollback of the failed transaction, nor fresh transactions on retry.

**Question 4.** Why must idempotency markers commit in the same transaction as business updates?

**Hint:** Separate commits let crashes persist "already processed" without the business update, or commit the business update without the marker—causing missed or duplicated work on retries.

**Question 5.** Does an outbox completely eliminate duplicate messages?

**Hint:** No. Workers can publish successfully and crash before marking sent. Consumers must handle redelivery/idempotency appropriately.

**Question 6.** A consumer updated its projection and committed DB, yet crashed before ACKing the broker. How should recovery handle it?

**Hint:** The event may redeliver. Use atomic inbox markers/deduplication paired with the projection—or equivalent idempotency—to avoid double-applying side effects.

**Question 7.** A payment REST call times out after the provider charged. Should we retry with a fresh charge ID?

**Hint:** Not before reconciling. Use a stable provider idempotency key, status lookup, and workflows handling unknown states.

**Question 8.** Why doesn't wrapping three different repositories in `@Transactional` guarantee atomicity?

**Hint:** If repositories use distinct datasources/transaction managers or external calls, one local transaction may not span them. Verify resource ownership and add distributed/workflow coordination.

**Question 9.** Nightly backups succeed every night, yet nobody ever ran a restore. Can you claim sub-hour RTO?

**Hint:** Not yet. RTO measures elapsed time from failure until full service readiness post-restore, including decryption, schemas, replays, and data correctness.

**Question 10.** A system has one read replica. Are ACKed primary writes guaranteed to survive failover?

**Hint:** No, if replication/failover setup permits promoting a replica that has not yet received/flushed/replayed ACKed writes. Verify ACK policies, RPO, and leader selection.

**Question 11.** Why don't read replicas replace backups?

**Hint:** Replicas receive and apply accidental deletions and broken migrations from primary. Backups/PITR restore past points—provided restores are tested.

**Question 12.** When rolling back an app version after a column-dropping migration, does data automatically recover?

**Hint:** No. Binary rollbacks do not undo DDL/data migrations. You need phased compatibility, recovery plans, checkpoints, or backups/repairs.

**Question 13.** How can rebuilding a search index from an old snapshot produce corrupt state even when the job reports success?

**Hint:** It can miss post-snapshot updates/deletes and replay older events causing state regressions. Require CDC/LSN marks, version barriers, and real query checks.

**Question 14.** During a chaos test, is verifying the service restarts and HTTP health returns 200 enough?

**Hint:** No. Reconcile ACKed data, invariants, idempotency, outboxes/consumers, RPO/RTO, and functional correctness.

**Question 15.** Where should a money-transfer test check state after failing mid-transfer following account A's debit?

**Hint:** After rollback and from a fresh transaction/connection, verify A, B, ledger, and outbox hold zero partial state; never trust in-RAM entities.

**Question 16.** Why can multi-layer retries worsen outages?

**Hint:** Drivers, services, gateways, and clients multiply attempts, causing retry storms and lock contention; set overall deadlines, retry budgets, and backoff with jitter.

**Question 17.** Why do encryption keys and IAM permissions belong in restore drills?

**Hint:** Having backup bytes without decryption keys or read rights makes restores unusable. Drills must verify valid access across the whole dependency chain.

**Question 18.** Deleted personal data reappears after restoring an old snapshot. What is missing from the design?

**Hint:** A durable deletion ledger stored outside restore points, replayed before go-live, alongside cache/search checks and data-policy compliance.

**Question 19.** Why is comparing `COUNT(*)` between primary and projections insufficient to detect drift?

**Hint:** Row counts can match while statuses, versions, amounts, tenants, or object IDs differ. Reconcile against authoritative business invariants.

**Question 20.** When can you accurately declare "recovery tested"?

**Hint:** Once failure models, configurations, and versions are documented, target fault windows/restores executed, elapsed times and data loss measured, business state verified, evidence archived, and untested gaps stated explicitly.

**Key takeaway:** **Testing only the happy path is a persistence-testing design pitfall because it skips the riskiest states: partial writes, unknown commits, duplicate retries, lost events, and divergent recovered data.** Define your failure model, inject faults at transaction/ACK/crash boundaries, build idempotency and durable workflows, drill restores and failovers measuring RPO/RTO, verify authoritative data alongside copies, and **claim recoverability strictly within the bounds of collected evidence**.
