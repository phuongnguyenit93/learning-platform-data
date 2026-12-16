# Preventing Duplicate Job Executions or Duplicate Side Effects

## 1. The Real-World Problem: One Task, Two Executions

In the **Background and Scheduled Tasks** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we learn to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation keep test suites stable in CI.

Suppose an invoicing app has a periodic job finding newly issued invoices and calling a notification service:

```text
Invoice INV-42 issued
  -> job sends invoice notification
  -> HTTP POST /notifications to provider
  -> updates status SENT
```

On a developer's machine, an `@Scheduled` method appears to run once. When deployed across **three replicas** or when consumers retry, the same invoice can be processed multiple times:

```mermaid
sequenceDiagram
    participant A as App instance A
    participant B as App instance B
    participant DB as PostgreSQL
    participant P as Notification provider
    A->>DB: SELECT invoice WHERE notify_pending
    B->>DB: SELECT invoice WHERE notify_pending
    DB-->>A: INV-42
    DB-->>B: INV-42
    A->>P: POST notification for INV-42
    B->>P: POST notification for INV-42
    P-->>A: 202 Accepted
    P-->>B: 202 Accepted
    Note over P: Customer receives two notifications
```

Simply adding `synchronized` in Java does not solve it because two instances run in separate JVMs/processes. Relying solely on a distributed lock also **does not guarantee** the outside world never receives two POSTs if a worker crashes after the provider processes yet before saving completion state.

**Lesson goal:** distinguish duplicate detection, job locking/claiming, leases, fencing tokens, idempotency, and deduplication; design a multi-replica job scheduler backed by PostgreSQL; use JUnit, Spring TestContext, Testcontainers, a fake HTTP provider, and fault injection to verify **business side effects** never occur twice in critical scenarios.

After this lesson, learners should be able to:

1. Explain why `@Scheduled`/cron/retries can execute duplicates in a cluster.
2. Choose a **business identity** for a job and enforce a real unique constraint in the DB.
3. Write safe concurrent claiming using transactions with `FOR UPDATE SKIP LOCKED`.
4. Explain lease expiry, heartbeats, stale workers, and `fencing token`s.
5. Distinguish **one start of processing** from **one side effect accepted by a provider**.
6. Send stable idempotency keys whenever side effects sit outside the PostgreSQL transaction.
7. Test concurrency, crashes, retries, duplicate messages, and recovery with real data/config.
8. Design bounded wait conditions and CI isolation instead of replacing race conditions with `Thread.sleep`.

> **Principle:** job locks reduce parallel execution; **idempotency at the side-effect boundary** is what protects outcomes across retries/crashes. Always clarify whether "once" refers to **attempts**, **message deliveries**, **DB transitions**, or **business operations**.

## 2. Defining Exactly What Needs Deduplication

### 2.1. Four Different Kinds of Duplicates

| Phenomenon | Example | Boundary to Protect |
|---|---|---|
| Duplicate scheduler triggers | Two replicas fire cron at 09:00 | Distributed scheduling/claiming. |
| Workers processing same job concurrently | Two threads see the same `READY` row | Atomic claim/lease/row lock. |
| Job re-executed after failure | Provider accepted POST, worker crashed before marking `DONE` | Stable idempotency key + recoverable state. |
| Duplicate business commands/events created | API receives the same invoice-issue request twice | Unique business key/command idempotency before the scheduler. |

You cannot merely verify "`runJob()` was called once" and conclude the customer received one notification. A method can be called twice while the provider **deduplicates** by operation key; conversely, a method called once can send two HTTP requests via SDK retries, loop bugs, or repeated callbacks.

### 2.2. At-Most-Once, At-Least-Once, Effectively-Once

- **At-most-once execution:** avoids re-running; can lose work if a crash occurs before completion.
- **At-least-once execution:** retries when outcomes are uncertain; work may run across multiple attempts.
- **Effectively-once business effect:** despite multiple attempts, an operation is processed **idempotently** at the side-effect target per its identifying key and policy.
- **Exactly-once:** use this term only when naming the exact transaction/protocol scope; "end-to-end exactly-once between PostgreSQL and an HTTP provider" does not happen automatically by flipping a Kafka or Spring flag.

Resilient designs typically pick **at-least-once attempts + idempotent effects + observability/reconciliation**, because processes can crash at any line.

### 2.3. Two Independent Test Questions

**Question A – claim:** "Can two workers racing for one `READY` job both win?"

**Question B – business side effect:** "If worker A already sent the notification yet lost connection or crashed, and worker B retries, does the provider create a second notification?"

A requires database locking/atomic state transitions. B requires idempotency at the external provider, or another protocol/business model supporting reconciliation. **A passing does not imply B passes.**

## 3. Common Sources of Duplicate Execution

| Source | Scenario | Why Single-Thread Tests Miss It |
|---|---|---|
| Multiple replicas | Each JVM runs its own scheduler | Local runs only one instance. |
| Cron/DST/time zone | Cron fires unexpectedly across clock shifts/redeploys | Tests run at one timestamp. |
| Scheduler retry/misfire | Job runs too long, next tick arrives; misfires replay | Tests never inject slow execution. |
| Queue redelivery | Worker commits DB yet fails to ACK message | Broker test runs once without crashes. |
| Expired database lease | A is still working, B takes over the lease | Test method finishes faster than lease duration. |
| Network timeout | Provider executed yet response never returned | Mock service responds 200 immediately. |
| Application restart | Job `RUNNING` remains in DB while worker died | Tests do not restart processes/contexts. |
| Manual retry/admin rerun | Operator clicks "Retry" after job already succeeded | Missing double-trigger test. |
| Duplicate business request | Client retries same command after timeout | Scheduler key generated randomly per request. |

For `@Scheduled`:

```java
@Scheduled(cron = "0 */5 * * * *", zone = "UTC")
public void dispatchDueNotifications() {
    // ...
}
```

Spring typically schedules the method on **each application instance** carrying the scheduling bean. `fixedDelay` describes the pause between executions of one specific scheduler trigger; it **does not** create cluster-wide exclusion. `fixedRate`, cron, repeatable `@Scheduled` annotations, `@Async`, and executor configs all affect overlap potential; inspect actual configuration rather than asserting all Spring schedules run sequentially system-wide.

### 3.1. "Only One Instance Runs" Is Not a Safe Assumption

Even if today's deployment runs a single replica, rollouts run old and new pods side by side; restarts, blue-green deploys, failovers, or manual operator triggers create windows where two schedulers run together. Tests must protect **data invariants** against concurrency rather than relying on today's topology.

## 4. Architecture Diagram: Separating Trigger, Claim, Effect, and Completion

```mermaid
flowchart LR
    T["Cron / @Scheduled on each replica"] --> C["Atomic job claim in PostgreSQL"]
    C -->|One valid owner| W["Job worker"]
    W --> G["POST with Idempotency-Key"]
    G --> P["Idempotency-capable provider"]
    W --> D["Mark DONE with lease token + generation"]
    C -->|No job available| N["Return / no-op"]
    P --> R["Reconcile when outcome unclear"]
    R --> D
```

Four boundaries to observe with integration tests:

1. **Enqueue:** one logical business intent is represented by one `business_key` in the DB.
2. **Claim:** at any instant, only one worker holds a **valid lease** per row.
3. **Effect:** retries use the **same idempotency key** so the provider does not duplicate effects.
4. **Finalize:** only the currently valid owner writes `DONE` or updates state; stale workers cannot overwrite newer outcomes.

A job lifecycle might look like:

```mermaid
stateDiagram-v2
    [*] --> READY: Enqueue (unique business key)
    READY --> RUNNING: Claim token + lease
    RUNNING --> DONE: Effect confirmed + valid ownership
    RUNNING --> READY: Retryable failure + release
    RUNNING --> RUNNING: Lease expired, new owner claims
    RUNNING --> NEEDS_REVIEW: Outcome unknown / unsafe to retry
    READY --> DEAD: Max attempts / terminal validation failure
    NEEDS_REVIEW --> DONE: Reconciliation confirms effect
    NEEDS_REVIEW --> READY: Safe retry approved
```

State transitions must be explicitly designed: when to retry, when to fail fast, when operators intervene, and when business rules tolerate timeouts with unknown outcomes. Never write `DONE` merely because a Java method returned if the HTTP provider has not confirmed the operation per protocol.

## 5. Business Key Is the Foundation of Idempotency

### 5.1. Choosing a Stable Key per Operation

Suppose each issued invoice gets exactly one notification email:

```text
jobType:      INVOICE_ISSUED_NOTICE
invoiceId:    d92e1e8a-95f0-4d25-a6b9-427024ce8abf
businessKey:  invoice:d92e1e8a-95f0-4d25-a6b9-427024ce8abf:issued-email
```

The key must be:

- Stable across retried API requests.
- Stable across scheduler restarts and message redeliveries.
- Distinct when the **business genuinely intends** another operation (e.g., a second reminder carries a new `reminderCycleId`).
- Retained across a uniqueness horizon matching the contract, never relying on `UUID.randomUUID()` generated per attempt.
- Free of PII such as raw email addresses; use internal invoice UUIDs/operation types.

**Distinction:** `job_id` can be a UUID identifying the job record; `business_key` identifies the **business side effect**. If code inserts two job rows with different IDs yet the same business key without DB constraints, both can still send the email.

### 5.2. Unique Constraint in the Database, Not Check-Then-Insert

Avoid:

```java
if (!repository.existsByBusinessKey(key)) {
    repository.insert(newJob(key));
}
```

Two threads can both observe `false` and insert. Use DB constraints/atomic inserts:

```sql
CREATE TABLE delivery_jobs (
    job_id UUID PRIMARY KEY,
    job_type VARCHAR(64) NOT NULL,
    business_key VARCHAR(180) NOT NULL,
    invoice_id UUID NOT NULL,
    run_at TIMESTAMPTZ NOT NULL,
    state VARCHAR(24) NOT NULL
        CHECK (state IN (
            'READY', 'RUNNING', 'DONE',
            'NEEDS_REVIEW', 'DEAD')),
    attempt INTEGER NOT NULL DEFAULT 0,
    lease_token UUID,
    lease_generation BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ,
    last_error_category VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(job_type, business_key)
);

CREATE INDEX idx_delivery_jobs_due
    ON delivery_jobs (run_at, job_id)
    WHERE state IN ('READY', 'RUNNING');
```

Real PostgreSQL (via Testcontainers) must actually create this constraint via application migrations. An H2 test or Mockito repository can miss PostgreSQL row locking, SQL dialects, and isolation semantics.

Safe enqueueing:

```sql
INSERT INTO delivery_jobs (
    job_id, job_type, business_key, invoice_id,
    run_at, state)
VALUES (
    :jobId, 'INVOICE_ISSUED_NOTICE',
    :businessKey, :invoiceId, now(), 'READY')
ON CONFLICT (job_type, business_key) DO NOTHING;
```

If two requests enqueue the same operation, the DB retains **one** row. Write concurrency tests **driving simultaneous inserts**, not just calling enqueue twice sequentially. Seeing `ON CONFLICT DO NOTHING` return without error does not validate mismatched parameters: if the same key arrives with a different invoice ID/payload, check conflict semantics and surface mismatches rather than silently discarding wrong data.

### 5.3. Idempotency Key Retention

If `DONE` rows are deleted immediately during cleanup, a late business request can re-enqueue and send a second notification. Define the **dedup key retention window** per business lifecycle and retry/replay horizon (e.g., days/weeks if contract allows), distinct from distributed lock TTLs measured in seconds.

Keeping a dedup ledger or domain unique constraint longer than job runtime may be needed. Replay tests after cleanup expose overly short retention policies.

## 6. Why a Distributed Lock Alone Does Not Guarantee an Exactly-Once Effect?

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Job DB / lease
    participant P as External provider
    participant B as Worker B
    A->>DB: Claim lease (token A, generation 1)
    DB-->>A: Owner A
    A->>P: POST invoice notice, key K
    P-->>P: Effect applied
    Note over A,P: Response lost / A crashes before DONE
    Note over DB: Lease expires
    B->>DB: Claim lease (token B, generation 2)
    DB-->>B: Owner B
    B->>P: Retry POST, same key K
    P-->>B: Cached result if provider supports idempotency
    B->>DB: DONE if token/generation still valid
```

No default transaction spans a PostgreSQL job table and an HTTP provider. If a worker sends successfully, the provider commits the side effect, and the app crashes before writing `DONE`, the next worker **cannot deduce from the DB that the side effect did not occur**.

Three mechanisms to scope accurately:

| Technique | Prevents | Does Not Prevent |
|---|---|---|
| DB atomic claim/row lock | Two concurrent workers grabbing the same `READY` row in one claim | Crash/retry after external effect. |
| Lease + fencing token | Stale owner overwriting DB state or hitting fencing-aware resources | HTTP providers ignorant of fencing tokens can still execute effects. |
| Provider idempotency key | Provider deduplicates retries of the same business operation | Unsupported providers, differing keys, expired dedup TTLs, or conflicting payloads. |
| Transactional outbox | Commits DB business state and publish intent in one local tx | Does not make Kafka/provider atomic with DB. |
| Reconciliation/ledger | Discovers outcomes post-timeout/crash when provider offers query APIs/receipts | Cannot prevent duplicates when provider lacks idempotency and lookup. |

**Never claim end-to-end exactly-once** when tests only observe a scheduler firing once on a happy path.

## 7. Atomic Claim on PostgreSQL with `FOR UPDATE SKIP LOCKED`

Goal: concurrent workers **must not grab the same `READY` row**. Never `SELECT` and then `UPDATE` in two separate transactions:

```java
// WRONG under multiple replicas:
Job row = findFirstReadyJob(); // A and B read the same row
markRunning(row.id());         // Both A and B proceed
sendNotification(row);         // Duplicate side effects
```

With PostgreSQL, a short transaction can:

1. Find a due row and **lock it**.
2. Skip rows locked by other workers via `SKIP LOCKED`.
3. Set `RUNNING`, issue a **lease token**, and increment generation.
4. Commit the transaction **before making the HTTP call**.

### 7.1. Atomic Claim Query

```sql
WITH candidate AS (
    SELECT job_id
    FROM delivery_jobs
    WHERE (
        state = 'READY'
        AND run_at <= clock_timestamp()
    ) OR (
        state = 'RUNNING'
        AND lease_until < clock_timestamp()
    )
    ORDER BY run_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE delivery_jobs AS job
SET state = 'RUNNING',
    lease_token = :newToken,
    lease_generation = job.lease_generation + 1,
    lease_until = clock_timestamp() + INTERVAL '30 seconds',
    attempt = job.attempt + 1,
    updated_at = clock_timestamp()
FROM candidate
WHERE job.job_id = candidate.job_id
RETURNING
    job.job_id,
    job.invoice_id,
    job.business_key,
    job.lease_token,
    job.lease_generation,
    job.attempt;
```

This is a PostgreSQL-specific pattern for work queues across multiple workers. `SKIP LOCKED` suits job queues and **should not** be used to read business datasets requiring full snapshots. `ORDER BY run_at` hints priority without guaranteeing strict fairness under lock/transaction contention.

**Key points:**

- Claim **must run in a real transaction**, committing before effects. Keep the transaction short rather than holding row locks for tens of seconds waiting on a provider.
- The query claims only due `READY` jobs or `RUNNING` jobs with **expired** leases.
- Random `lease_token` identifies the claim attempt; `lease_generation` increments monotonically on each ownership change.
- If no row is claimed, return `Optional.empty()`, and the scheduler does nothing.
- Reference time comes from **PostgreSQL**, avoiding clock drift across JVMs when comparing lease expiry. Still account for clock adjustments and pick realistic lease budgets.
- 30-second `lease_until` is an example; if HTTP timeouts/retries can exceed it, use heartbeats/lease renewal or adjust limits. Do not treat 30 seconds as a permanent lock.

### 7.2. Real Repository with Spring JDBC

Java 17+, Spring JDBC, PostgreSQL example; methods must be called **through a Spring bean** so `@Transactional` applies:

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

public record ClaimedJob(
        UUID jobId,
        UUID invoiceId,
        String businessKey,
        UUID leaseToken,
        long leaseGeneration,
        int attempt) {
}

@Repository
public class JobLeaseRepository {

    private final JdbcTemplate jdbc;

    public JobLeaseRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Optional<ClaimedJob> claimOne() {
        UUID token = UUID.randomUUID();

        List<ClaimedJob> claims = jdbc.query("""
                WITH candidate AS (
                    SELECT job_id
                    FROM delivery_jobs
                    WHERE (state = 'READY'
                           AND run_at <= clock_timestamp())
                       OR (state = 'RUNNING'
                           AND lease_until < clock_timestamp())
                    ORDER BY run_at, job_id
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                )
                UPDATE delivery_jobs AS j
                SET state = 'RUNNING',
                    lease_token = ?,
                    lease_generation = j.lease_generation + 1,
                    lease_until =
                        clock_timestamp() + INTERVAL '30 seconds',
                    attempt = j.attempt + 1,
                    updated_at = clock_timestamp()
                FROM candidate
                WHERE j.job_id = candidate.job_id
                RETURNING j.job_id, j.invoice_id,
                          j.business_key, j.lease_token,
                          j.lease_generation, j.attempt
                """,
                (rs, index) -> new ClaimedJob(
                        rs.getObject("job_id", UUID.class),
                        rs.getObject("invoice_id", UUID.class),
                        rs.getString("business_key"),
                        rs.getObject("lease_token", UUID.class),
                        rs.getLong("lease_generation"),
                        rs.getInt("attempt")),
                token);

        return claims.stream().findFirst();
    }

    @Transactional
    public boolean markDone(ClaimedJob claim) {
        int updated = jdbc.update("""
                UPDATE delivery_jobs
                SET state = 'DONE',
                    lease_token = NULL,
                    lease_until = NULL,
                    updated_at = clock_timestamp()
                WHERE job_id = ?
                  AND state = 'RUNNING'
                  AND lease_token = ?
                  AND lease_generation = ?
                  AND lease_until > clock_timestamp()
                """,
                claim.jobId(),
                claim.leaseToken(),
                claim.leaseGeneration());

        return updated == 1;
    }
}
```

Per Java rules, `public record ClaimedJob` and `public class JobLeaseRepository` belong in **separate source files** (or the record can be a nested/package-private type). They are shown together here for readability, not to suggest pasting both into one `.java` file.

**Crucial detail in `markDone`:** it checks not only `WHERE job_id = ?`, but also matching `lease_token`, `lease_generation`, and an active lease. If A's lease expired and B claimed a new generation, A cannot mark `DONE` under the stale claim. This provides **fencing on database writes**, though it does not stop A from sending an HTTP request if the provider ignores fencing.

### 7.3. Do Not Wrap HTTP in a Long Transaction

Wrong:

```java
@Transactional
public void run() {
    ClaimedJob claim = repository.claimOne().orElseThrow();
    notificationHttpClient.send(...); // Waiting on network inside DB transaction.
    repository.markDone(claim);
}
```

If `run` has an outer `@Transactional`, `claimOne` and `markDone` join **one transaction**, holding row locks and connections across the HTTP call. That causes blocking, deadlocks/timeouts, and leaves `RUNNING` uncommitted until the provider replies. In this design:

```text
Transaction A: claim + commit (short)
Outside transaction: HTTP POST / notification
Transaction B: mark DONE + commit (short)
```

Two local transactions cannot create an atomic commit with an HTTP provider, hence the need for stable idempotency keys and mid-crash recovery. If updating many rows, batch in small units to avoid long transactions and lock contention.

## 8. Leases and Fencing: What Happens When a Worker Slows Down?

Suppose a lease lasts 30 seconds, yet worker A pauses for 45 seconds:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as PostgreSQL lease
    participant B as Worker B
    participant P as Provider
    A->>DB: Claim token A, generation 1
    DB-->>A: Lease until t+30s
    Note over A: Pause 45s
    B->>DB: Claim expired lease
    DB-->>B: Token B, generation 2
    B->>P: POST key K
    P-->>B: Success
    B->>DB: Mark DONE (token B, gen 2)
    Note over A: A resumes
    A->>P: POST key K (stale worker!)
    P-->>A: Duplicate response / same logical result
    A->>DB: Mark DONE (token A, gen 1)
    DB-->>A: 0 rows updated
```

Even though A's `markDone` fails as intended, A still hit the provider after losing its lease. That is why **fencing tokens suffice only if the target resource enforces ordering/fencing, or the HTTP provider enforces idempotency**.

### 8.1. Heartbeat / Renew Lease

To reduce reclaims on longer jobs, renew conditionally:

```sql
UPDATE delivery_jobs
SET lease_until =
        clock_timestamp() + INTERVAL '30 seconds',
    updated_at = clock_timestamp()
WHERE job_id = :jobId
  AND state = 'RUNNING'
  AND lease_token = :token
  AND lease_generation = :generation
  AND lease_until > clock_timestamp();
```

The worker treats renewal as successful only when **affected row count = 1**. If 0, ownership is lost; the worker must stop any cancellable work and record uncertainty for effects already emitted.

Never renew indefinitely if a worker has hung permanently; enforce health checks, max runtime, cancellation, and max attempts. For an outbound HTTP call whose timeout exceeds the lease TTL, heartbeats need an explicit lifecycle rather than clinging to ownership while a thread blocks forever on a socket.

### 8.2. Random Token and Monotonic Generation Serve Two Roles

- **Lease token UUID:** distinguishes current owner from previous owners in SQL equality checks.
- **Lease generation BIGINT:** increments on each reclaim, useful as a fencing number when target resources reject operations with lower generations than already seen.

Never use a millisecond timestamp as a fencing token assuming processes have perfectly synchronized clocks. Atomic DB sequence/generation increments are far stronger for ownership in PostgreSQL.

### 8.3. Differences Between Lock, Lease, and "Completed"

A `RUNNING` row does not prove a healthy active job; the worker may be dead. An expired lease does not prove the old worker stopped; it might still be awaiting a response. A `DONE` row does not prove the user **received only one email**, unless provider/idempotency semantics and state updates were tested at the exact boundaries.

Therefore monitor `RUNNING count`, `expired lease age`, `attempt count`, `external effect receipt`, and `DONE` separately. A dashboard counting only `DONE` jobs can hide double side effects.

## 9. Idempotency Keys at the HTTP Provider

Suppose the partner exposes an API contract:

```http
POST /v1/notifications HTTP/1.1
Content-Type: application/json
Idempotency-Key: invoice:d92e...:issued-email

{"invoiceId":"d92e...","template":"INVOICE_ISSUED"}
```

Under this **assumed contract**, the provider records one logical operation per `Idempotency-Key`; retries with the **same key and payload** return the prior result or defined response without sending a second notification.

**Not every HTTP API supports an idempotency header.** Verify the provider's documentation on key namespaces, dedup retention windows, responses on mismatched payloads, concurrency behavior, and error codes. Adding `Idempotency-Key` to a provider lacking those semantics **does not make requests idempotent**.

### 9.1. Real HTTP Adapter Using Spring RestClient

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class NotificationHttpClient {

    private final RestClient http;

    public NotificationHttpClient(
            RestClient.Builder builder,
            URI endpoint) {
        this.http = builder
                .baseUrl(endpoint.toString())
                .build();
    }

    public void sendInvoiceIssued(
            UUID invoiceId,
            String businessKey) {

        http.post()
                .uri("/v1/notifications")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", businessKey)
                .body(Map.of(
                        "invoiceId", invoiceId.toString(),
                        "template", "INVOICE_ISSUED"))
                .retrieve()
                .toBodilessEntity();
    }
}
```

`RestClient` requires Spring Framework 6.1+, Spring Web/Jackson converters, and appropriate client/timeout config. This example omits explicit retry/backoff. `retrieve()` throws exceptions on 4xx/5xx by default; if the provider returns 202/200 per contract, you may consider the call accepted at the protocol level—**without assuming the user received the email**.

To test external effects, use MockWebServer or WireMock with a request journal. Never mock `NotificationHttpClient` itself when verifying HTTP method, JSON body, and stable keys across attempts.

### 9.2. One Worker Attempt and Two Local Transactions

```java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class InvoiceNotificationWorker {

    private final JobLeaseRepository leases;
    private final NotificationHttpClient provider;

    public InvoiceNotificationWorker(
            JobLeaseRepository leases,
            NotificationHttpClient provider) {
        this.leases = leases;
        this.provider = provider;
    }

    public boolean runOne() {
        Optional<ClaimedJob> optional = leases.claimOne();
        if (optional.isEmpty()) {
            return false;
        }

        ClaimedJob claim = optional.get();

        // Do NOT put @Transactional on runOne():
        // HTTP effect happens between two DB transactions.
        provider.sendInvoiceIssued(
                claim.invoiceId(), claim.businessKey());

        if (!leases.markDone(claim)) {
            // Lease may have been reclaimed by another worker.
            // Provider may already have executed the effect;
            // never assume the side effect did not occur.
            throw new IllegalStateException(
                    "Lost lease after external effect; reconcile job "
                            + claim.jobId());
        }
        return true;
    }
}
```

This is a **core happy-path illustration of boundaries**, not a full production retry engine. If HTTP throws, the row stays `RUNNING` until lease expiry and can be reclaimed. For faster retries, add a **token+generation-guarded release/reschedule transaction** after classifying errors. For ambiguous errors against non-idempotent providers, move to `NEEDS_REVIEW`/reconcile rather than blindly re-sending.

**Never** catch exceptions and mark `DONE` to suppress retries: that loses notifications. Nor retry with a fresh business key, which can double-notify if the first succeeded.

### 9.3. Rules When the Provider Errors

| Scenario | Could Provider Have Applied Effect? | Handling |
|---|---|---|
| Client-side validation fails pre-HTTP | Request never sent | Mark terminal input failure; do not retry fruitlessly. |
| HTTP 400/422 with clear business error | Provider rejected per contract | Typically `DEAD`/fix payload; do not infinitely retry identically. |
| HTTP 409 key conflict/payload mismatch | Operation exists with different content | Investigate/reconcile; never swap keys to "force success". |
| Transient HTTP 429/503 | Request may have been accepted or rejected | Retry per provider policy/backoff with same business key. |
| Connection refused pre-send | Usually no HTTP response | Bounded retry; still avoid claiming 100% unseen on generic exceptions. |
| Read timeout after POST | **Outcome unknown** | Query provider by operation key/receipt if available; retry same key if contract allows. |
| Provider 200/202 yet DB `markDone` fails | Provider accepted operation | Never generate a new key; reconciliation/lease recovery. |

Note that `202 Accepted` may only mean the provider **queued it for async processing**. If business rules require "email delivered", wait for callbacks/status polls or provider receipts rather than treating 202 as final delivery.

## 10. Keep Scheduler Triggers Thin, Test Workers Independently

```java
import org.springframework.boot.autoconfigure.condition
        .ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        name = "invoice.jobs.scheduler-enabled",
        havingValue = "true")
public class InvoiceNotificationPoller {

    private final InvoiceNotificationWorker worker;

    public InvoiceNotificationPoller(
            InvoiceNotificationWorker worker) {
        this.worker = worker;
    }

    @Scheduled(
            fixedDelayString =
                "${invoice.jobs.poll-delay-ms:1000}")
    public void tick() {
        worker.runOne();
    }
}
```

For `@Scheduled` to activate, the app needs `@EnableScheduling` or equivalent Spring config. This example uses a property to **disable automatic scheduling in integration tests** and call `worker.runOne()` deliberately, keeping random scheduler ticks out of fault-injection/concurrency tests.

Disabling the poller in claim tests **does not prove production cron triggers fire**. Keep a separate scheduler trigger test using appropriate clock/scheduler testing if risk warrants it, while claim/effect tests stay deterministic via active worker invocation.

### 10.1. Cron, Time Zones, Misfires, and Repeat Fires

For a cron expressing "09:00 local time", DST transitions can shift 09:00 unexpectedly or repeat/skip hours depending on time zone. In multi-instance systems, deploys/restarts can replay or skip missed triggers per scheduler semantics. Regardless of trigger policy, **unique business key enqueueing** must govern whether a business period gets one valid job or more.

Daily report example:

```text
businessKey = daily-report:<tenantId>:<business-date>
```

Avoid:

```text
businessKey = daily-report:<tenantId>:<Instant.now()>
```

because two replicas can enqueue different keys for **the same report date**. If business needs require sending an updated revision, include a meaningful `reportRevision`/`deliveryCycle` and re-test uniqueness policies.

## 11. Test Harness: Spring TestContext + PostgreSQL Testcontainers

To prove two threads/instances cannot both claim one job, you need **real PostgreSQL**. Mocking `JobLeaseRepository.claimOne()` to return `Optional.empty()` for the second worker writes your own answer instead of testing SQL atomicity.

The following examples use:

- PostgreSQL Testcontainers: real unique constraints, row locking, and transaction isolation.
- Spring TestContext/`@SpringBootTest`: repository `@Transactional` active via Spring proxies.
- JUnit Jupiter/AssertJ: running concurrent tasks and verifying DB state.
- MockWebServer: simulating the notification provider over localhost HTTP with a request journal.
- Real Spring `RestClient`: sending HTTP POSTs with stable `Idempotency-Key`s.

### 11.1. Initializing Context and Infrastructure

```java
import java.io.IOException;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import org.springframework.web.client.RestClient;

@SpringBootTest(properties = {
        "invoice.jobs.scheduler-enabled=false"
})
@Testcontainers
class InvoiceJobIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username",
                postgres::getUsername);
        registry.add(
                "spring.datasource.password",
                postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired JobLeaseRepository leases;

    MockWebServer provider;
    InvoiceNotificationWorker worker;
    List<UUID> jobIds = new ArrayList<>();

    @BeforeEach
    void setUpProvider() throws IOException {
        provider = new MockWebServer();
        provider.start();

        var httpClient = new NotificationHttpClient(
                RestClient.builder(),
                provider.url("/").uri());
        worker = new InvoiceNotificationWorker(
                leases, httpClient);
    }

    @AfterEach
    void cleanup() throws IOException {
        // Each test deletes only rows it created.
        for (UUID jobId : jobIds) {
            jdbc.update(
                    "DELETE FROM delivery_jobs WHERE job_id = ?",
                    jobId);
        }
        provider.shutdown();
    }

    void insertReadyJob(
            UUID jobId, UUID invoiceId, String businessKey) {
        int rows = jdbc.update("""
                INSERT INTO delivery_jobs(
                    job_id, job_type, business_key,
                    invoice_id, run_at, state)
                VALUES (
                    ?, 'INVOICE_ISSUED_NOTICE', ?,
                    ?, clock_timestamp(), 'READY')
                ON CONFLICT (job_type, business_key)
                DO NOTHING
                """, jobId, businessKey, invoiceId);

        if (rows == 1) {
            jobIds.add(jobId);
        }
    }

    // @Test methods from Sections 12 to 15 belong to this class.
}
```

**Execution prerequisites:** the project has a Spring Boot application context scanning/importing `JobLeaseRepository`; Flyway/Liquibase migrations create `delivery_jobs` per Section 5; JUnit/Testcontainers/AssertJ/Spring Web/MockWebServer 4.x and PostgreSQL driver are present. Here `NotificationHttpClient` and `InvoiceNotificationWorker` are constructed **real** per test to bind directly to the local HTTP stub; only the external HTTP provider is stubbed.

To also verify Spring wiring of `NotificationHttpClient`/`InvoiceNotificationWorker`, register them as real beans using `@DynamicPropertySource` for the provider base URL, managing lifecycles and **Spring context caching** if dynamic URLs change per class. That is a complementary wiring test, separate from concurrent claim testing.

**Important note:** this class must **not** carry `@Transactional` because:

- Tests prepare jobs in committed transactions so other worker threads see them.
- `claimOne` and `markDone` use their own Spring-managed transactions.
- A test-managed transaction holding `READY` rows uncommitted prevents workers from claiming them.

In real suites, structure cleanup with `try/finally` or resource-owning extensions so `@AfterEach` always shuts down the server even if the DB DELETE fails. When tests run in parallel, assign separate databases/schemas or scope scheduling so `claimOne()` does not steal another test's jobs.

### 11.2. Do Not Share `MockWebServer` Request Queues Across Tests

A fresh server per JUnit method on a dynamic port avoids leftover requests from earlier tests. Within a test having two concurrent workers, **share that single server** to observe both attempts. `takeRequest(timeout)` returns the `RecordedRequest` received, letting you assert real headers/bodies rather than `verify(mockClient).send()`.

### 11.3. How to Tell If a Test Actually Used Real Transactions and SQL?

Before running concurrency tests, you can assert:

```java
UUID jobId = UUID.randomUUID();
UUID invoiceId = UUID.randomUUID();
String key = "invoice:" + invoiceId + ":issued-email";

insertReadyJob(jobId, invoiceId, key);

Long count = jdbc.queryForObject("""
        SELECT count(*)
        FROM delivery_jobs
        WHERE job_id = ? AND state = 'READY'
        """, Long.class, jobId);
assertThat(count).isEqualTo(1L);
```

This writes to real PostgreSQL Testcontainers, not a Mockito stub. If the context boots against another datasource or migrations fail to run, the test fails clearly instead of passing on an "almost-right" in-memory DB that skips production SQL locking.

## 12. Integration Test A: Two Workers Compete for One Job

The following test uses two threads synchronized on a start gate rather than `Thread.sleep` hoping two requests overlap.

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void twoWorkersCannotClaimSameReadyJob()
        throws Exception {

    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    String businessKey =
            "invoice:" + invoiceId + ":issued-email";
    insertReadyJob(jobId, invoiceId, businessKey);

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Optional<ClaimedJob>> attempt = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Test start gate timed out");
        }
        return leases.claimOne();
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Optional<ClaimedJob>> first =
                pool.submit(attempt);
        Future<Optional<ClaimedJob>> second =
                pool.submit(attempt);

        assertThat(ready.await(5, TimeUnit.SECONDS))
                .isTrue();
        start.countDown();

        Optional<ClaimedJob> a =
                first.get(10, TimeUnit.SECONDS);
        Optional<ClaimedJob> b =
                second.get(10, TimeUnit.SECONDS);

        assertThat(
                (a.isPresent() ? 1 : 0)
                        + (b.isPresent() ? 1 : 0))
                .isEqualTo(1);

        ClaimedJob winner = a.orElseGet(b::get);
        assertThat(winner.jobId()).isEqualTo(jobId);
        assertThat(winner.leaseGeneration())
                .isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                5, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Meaning:** both threads run `claimOne` against the same PostgreSQL instance. Row locking + conditional updates ensure only one gets valid ownership; the other returns empty. Deadlines on latches/futures prevent infinite hangs, and `finally` releases threads even on assertion failure.

**Limitations:** on fast hardware, two attempts may not hit "the exact same nanosecond"; still, both release from the same start gate and verify ownership against the real DB. To force deeper lock contention, hold one test transaction on the row lock via a test-harness hook/latch or inspect PostgreSQL lock diagnostics rather than sleeping randomly.

**Never conclude** "the provider was called once" from Test A, because the provider was not called here. This proves **atomic claim**, a necessary but insufficient condition to prevent duplicate business effects.

### 12.1. Two Enqueue Calls with the Same Business Key

Concurrently run two API calls or enqueue service calls sharing `(job_type, business_key)`. Expected DB state:

```sql
SELECT count(*)
FROM delivery_jobs
WHERE job_type = 'INVOICE_ISSUED_NOTICE'
  AND business_key = :businessKey;
-- Expect exactly 1 row.
```

To catch check-then-insert races, use a start latch like the claim test running **two `INSERT ... ON CONFLICT DO NOTHING`** calls. Assert summed affected row counts = 1 and DB row count = 1. Also test retries with the same key yet different payload/invoice ID to ensure conflict policies catch discrepancies instead of treating conflicting data as valid duplicates.

## 13. Integration Test B: Worker with Expired Lease Cannot Write DONE

Do not wait 30 real seconds for lease expiry in CI. Tests can **inject an expired lease directly in the DB fixture** and re-claim, because what is being proved is the **SQL ownership condition**.

```java
@Test
void staleWorkerCannotFinalizeAfterAnotherClaim()
        throws Exception {

    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    insertReadyJob(
            jobId, invoiceId,
            "invoice:" + invoiceId + ":issued-email");

    ClaimedJob oldOwner = leases.claimOne().orElseThrow();

    // Intentional fault injection: simulate worker A's
    // lease expiring without sleeping 30 seconds.
    jdbc.update("""
            UPDATE delivery_jobs
            SET lease_until =
                clock_timestamp() - INTERVAL '1 second'
            WHERE job_id = ?
            """, jobId);

    ClaimedJob newOwner = leases.claimOne().orElseThrow();

    assertThat(newOwner.jobId()).isEqualTo(jobId);
    assertThat(newOwner.leaseToken())
            .isNotEqualTo(oldOwner.leaseToken());
    assertThat(newOwner.leaseGeneration())
            .isEqualTo(oldOwner.leaseGeneration() + 1);

    assertThat(leases.markDone(oldOwner))
            .isFalse();
    assertThat(leases.markDone(newOwner))
            .isTrue();

    String state = jdbc.queryForObject("""
            SELECT state
            FROM delivery_jobs
            WHERE job_id = ?
            """, String.class, jobId);
    assertThat(state).isEqualTo("DONE");
}
```

Conclusion: the stale generation/token cannot finalize the row once reclaimed; the new owner can finalize. **Not yet proven:** that the stale owner was blocked from sending HTTP. If worker A already fired POST before or after lease expiry, the provider can still receive that attempt; idempotency/fencing at the target must be tested separately.

### 13.1. Testing Lease Renewal

If the application provides `renewLease`:

```text
Given valid token A, generation 1:
  renewLease(A, 1) -> affected rows = 1.
After B reclaims and generation = 2:
  renewLease(A, 1) -> affected rows = 0.
  renewLease(B, 2) -> affected rows = 1.
```

Do not only assert "the lease timestamp increased" without checking **the right owner**. Use SQL/DB-clock-controlled fixtures instead of real-time waiting. When measuring real wall timeouts, isolate a dedicated test with a small controlled deadline on an unloaded runner.

## 14. Integration Test C: Real HTTP Request and Stable Idempotency Key

`MockWebServer` returns 202 and records the request. Worker `runOne` must claim, send HTTP, and mark `DONE`.

```java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

@Test
void singleJobSendsOneCorrectHttpAttempt()
        throws Exception {
    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    String key = "invoice:" + invoiceId + ":issued-email";

    insertReadyJob(jobId, invoiceId, key);
    provider.enqueue(new MockResponse()
            .setResponseCode(202));

    assertThat(worker.runOne()).isTrue();
    assertThat(worker.runOne()).isFalse();

    RecordedRequest request =
            provider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("POST");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/notifications");
    assertThat(request.getHeader("Idempotency-Key"))
            .isEqualTo(key);
    assertThat(request.getHeader("Content-Type"))
            .startsWith("application/json");

    var json = new com.fasterxml.jackson.databind
            .ObjectMapper()
            .readTree(request.getBody().readUtf8());
    assertThat(json.path("invoiceId").asText())
            .isEqualTo(invoiceId.toString());
    assertThat(json.path("template").asText())
            .isEqualTo("INVOICE_ISSUED");

    assertThat(provider.getRequestCount()).isEqualTo(1);

    String finalState = jdbc.queryForObject("""
            SELECT state FROM delivery_jobs
            WHERE job_id = ?
            """, String.class, jobId);
    assertThat(finalState).isEqualTo("DONE");
}
```

This tests the **real SDK/`RestClient` HTTP adapter**, key, body, attempt count, and DB finalization. It does not prove the real cloud provider deduplicates by that header: `MockWebServer` defaults to queued responses and **does not enforce idempotency on its own**. To test business results under replay, build a stateful fake provider with idempotency semantics, or run contract/sandbox tests against the real provider.

### 14.1. Concurrent `runOne` Has Two Kinds of Evidence

You can run two `worker.runOne()` calls concurrently behind a start latch with the stub returning `202` to every request, then assert:

```text
Two worker attempts
  -> Exactly one claim succeeds
  -> At most one HTTP request for the unexpired job
  -> DB row DONE with one business key
```

If the fake provider only enqueues **one** response, an unexpected duplicate request will hang on an empty queue. In concurrency/failure tests, use a `Dispatcher` returning finite responses for every attempt and **count actual requests**, avoiding tests failing due to stub starvation instead of reporting duplicates cleanly.

## 15. Integration Test D: Provider Created Effect, First Call Errored, Job Retries

This is the most critical failure mode: **attempt A created the effect, yet the worker failed to learn or persist the result**. On retry, the system must not create a second effect if the contract mandates a single notification.

### 15.1. Stateful Fake Provider with Idempotency Semantics

`MockWebServer` alone just logs requests; it does not enforce idempotency. Create a **stateful** `Dispatcher`:

- Every POST carries `Idempotency-Key`.
- The fake provider increments `businessEffects` only the first time it sees a key.
- On the first call, it deliberately returns 503 **after simulating effect creation**.
- Subsequent calls with the same key return 202 without incrementing effects.

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.springframework.web.client.RestClientResponseException;

import static org.assertj.core.api.Assertions.*;

@Test
void retryAfterAmbiguousFailureDoesNotRepeatBusinessEffect()
        throws Exception {

    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    String businessKey =
            "invoice:" + invoiceId + ":issued-email";
    insertReadyJob(jobId, invoiceId, businessKey);

    Set<String> seenKeys =
            ConcurrentHashMap.newKeySet();
    AtomicInteger httpAttempts = new AtomicInteger();
    AtomicInteger businessEffects = new AtomicInteger();

    provider.setDispatcher(new Dispatcher() {
        @Override
        public MockResponse dispatch(RecordedRequest request) {
            String key =
                    request.getHeader("Idempotency-Key");
            if (key != null && seenKeys.add(key)) {
                businessEffects.incrementAndGet();
            }

            int attempt = httpAttempts.incrementAndGet();
            return new MockResponse()
                    .setResponseCode(attempt == 1 ? 503 : 202);
        }
    });

    // Effect recorded by simulated provider yet request returns 503.
    assertThatThrownBy(() -> worker.runOne())
            .isInstanceOf(RestClientResponseException.class);
    assertThat(businessEffects.get()).isEqualTo(1);

    // Crash/recovery fixture: DB still RUNNING and lease expired.
    jdbc.update("""
            UPDATE delivery_jobs
            SET lease_until =
                clock_timestamp() - INTERVAL '1 second'
            WHERE job_id = ?
            """, jobId);

    assertThat(worker.runOne()).isTrue();

    RecordedRequest first =
            provider.takeRequest(3, TimeUnit.SECONDS);
    RecordedRequest second =
            provider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(first).isNotNull();
    assertThat(second).isNotNull();

    assertThat(first.getHeader("Idempotency-Key"))
            .isEqualTo(businessKey);
    assertThat(second.getHeader("Idempotency-Key"))
            .isEqualTo(businessKey);
    assertThat(first.getMethod()).isEqualTo("POST");
    assertThat(second.getMethod()).isEqualTo("POST");

    var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
    assertThat(mapper.readTree(first.getBody().readUtf8()))
            .isEqualTo(
                    mapper.readTree(second.getBody().readUtf8()));

    assertThat(httpAttempts.get()).isEqualTo(2);
    assertThat(provider.getRequestCount()).isEqualTo(2);
    assertThat(businessEffects.get()).isEqualTo(1);

    String state = jdbc.queryForObject("""
            SELECT state FROM delivery_jobs WHERE job_id = ?
            """, String.class, jobId);
    assertThat(state).isEqualTo("DONE");
}
```

**What this test proves:**

1. Worker attempt A sent a real HTTP request to the mock provider.
2. The simulated provider recorded a business effect per key even while returning 503.
3. Lease expiry let attempt B reclaim the exact same job.
4. Both requests carried the same key and equivalent JSON payloads.
5. The fake provider applied the effect once via key; the DB finished `DONE`.

**What remains unproven:** whether the live provider honors the same idempotency contract, dedup TTL, and 503 behavior. Verify provider/sandbox contracts and handle production errors per official documentation. If the provider **does not support** idempotency, switch tests to reconciliation/`UNKNOWN` outcome designs rather than treating a fake as safety proof.

### 15.2. Testing Different Keys to Expose the Risk

A negative test on the **fake provider** can send two requests for the same invoice using two keys:

```text
Attempt A: Idempotency-Key = invoice:INV-42:notice:try-1
Attempt B: Idempotency-Key = invoice:INV-42:notice:try-2
```

The fake provider treats them as two operations: `businessEffects = 2`. That is why you must never generate `UUID.randomUUID()` as an idempotency key **right before each HTTP call**. Business keys must originate from the command/job and be durably persisted.

### 15.3. "Exactly One Request" vs. "Exactly One Effect"

| Scenario | HTTP Requests | Desired Provider Effects |
| --- | ---: | ---: |
| Single attempt succeeds | 1 | 1 |
| First executes then response times out, retried with same key | 2 | 1 |
| Multiple workers race, only one claim succeeds | 1 (while lease valid) | 1 |
| Stale worker A sends after worker B | Possibly 2 | 1 if provider dedups/fences properly |
| Retry uses fresh key, provider treats as new operation | 2 | **Possibly 2 — bug** |
| No provider-side idempotency, unknown effect outcome | 2 | **Cannot be guaranteed** |

When contracts permit retries, demanding **`HTTP request count = 1` in all scenarios** is overly strict and encourages dropping retries at the cost of lost work. Assert the **logical effect count** and key rules instead.

## 16. When Provider Idempotency Is Absent: Reconcile Instead of Blindly Re-Sending

Some external systems—legacy email gateways, fax services, or APIs lacking idempotency keys—cannot guarantee single effects through simple retries.

Scenario:

```text
Worker: POST /send-email -> socket read timeout
Provider: may have sent email
Database: job RUNNING, not DONE
```

At this point we **do not know the outcome**. Options:

1. **Query receipt/status** by `clientReference` if supported by the provider.
2. Transition the job to `NEEDS_REVIEW` for reconciliation/human review when duplicates are unacceptable.
3. Maintain a **business ledger**/outbound operation ID and handle confirmation callbacks.
4. Accept duplicates in business policy when explicitly agreed (e.g., informational reminders may tolerate repeats), while measuring, alerting, and documenting.
5. Select providers supporting idempotency whenever side effects carry high risk (charges, refunds, entitlements, transactions).

Wrapping an HTTP call in a PostgreSQL transaction cannot solve two independent systems. Never assume "timeout = provider did nothing", and never alter an idempotency key to retry past a 409 conflict.

### 16.1. Reconciliation Tests Must Verify Business Decisions

```text
Given: HTTP provider times out, receipt unknown.
When:  Job retry policy evaluates state.
Then:  Do not generate a new key and blindly resend;
       job records unknown/`NEEDS_REVIEW` outcome;
       system queries receipt or routes to review queue;
       never reports DONE without sufficient evidence.
```

If the provider reports "already processed" for `clientReference`, the job can mark `DONE` without re-sending; if the provider confirms "definitely not processed", it can resend with **the same business key** or per allowed protocol. If the provider offers no lookup/receipt endpoint, the test proves only uncertainty-handling policy, **not exactly-once delivery**.

### 16.2. Payment Jobs Require Extra Care

Do not copy a simple email model directly to payments. Payments require reconciliation by transaction ID, idempotency windows/receipts, ledgers, and compensation/refund rules; duplicate charges carry direct financial consequences. Tests creating real financial side effects must run only in controlled sandboxes, never with production cards/accounts.

## 17. Kafka Messages, Outboxes, and Job Queues Can Duplicate at Multiple Layers

A system might look like:

```mermaid
flowchart LR
    API["API / Invoice issue"] --> DB[("PostgreSQL invoice + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> KAF[("Kafka: invoice.issued")]
    KAF --> CON["Consumer: enqueue notification job"]
    CON --> JOB[("delivery_jobs unique business key")]
    JOB --> W["Scheduled worker"]
    W --> HTTP["HTTP provider + idempotency key"]
```

Each segment has its own duplicate source:

- API may issue duplicate commands due to client timeouts.
- Outbox may republish after Kafka ACK before writing `published_at`.
- Kafka may redeliver when DB commits yet consumer offsets do not.
- Consumer may re-enqueue the job.
- Multi-replica schedulers compete for jobs.
- Workers may retry after lease expiry.
- HTTP SDKs or orchestration layers may retry requests.

**Every boundary needs an explicit invariant**, never hoping "Kafka exactly-once config" covers everything.

### 17.1. Consumer Enqueue Must Be Idempotent

A consumer receiving:

```json
{
  "eventId": "a194...-event",
  "invoiceId": "d92e...-invoice",
  "eventType": "INVOICE_ISSUED"
}
```

can derive `businessKey = "invoice:" + invoiceId + ":issued-email"` and run `INSERT ... ON CONFLICT DO NOTHING`. If the same event is redelivered, the job table holds one row. Even if different `eventId`s represent **the same business operation**, the unique business key still deduplicates; unique `eventId` alone is sometimes insufficient.

Conversely, a monthly reminder email is a distinct operation: its key must include month/cycle/rule version. **Do not accidentally deduplicate** distinct valid tasks with an overly broad key.

### 17.2. Transactional Outbox and Markers Must Match Boundaries

Writing `ISSUED` invoice and `INVOICE_ISSUED` event in one DB transaction ensures invoices never commit without publish intent, assuming proper schema/service setup. Yet outbox does **not create an atomic commit** between PostgreSQL and Kafka. Redelivery must still be handled via consumer idempotency/unique business keys.

When testing:

1. Use PostgreSQL Testcontainers, call services via Spring proxies, and commit command transactions.
2. Verify invoice + outbox coexist.
3. Use Kafka Testcontainers when proving real producer/broker/consumer paths.
4. Re-send the same event/payload via a test-controlled producer or fault injection.
5. Verify **job row count = 1** by business key, not just consumer offset.
6. Run the worker and verify provider logical effect count = 1 by idempotency key.

Do not spin up Kafka Testcontainers solely to test PostgreSQL `FOR UPDATE SKIP LOCKED`; scope tests to target boundaries to keep CI fast and reliable.

### 17.3. Do Not Mark Processed Events Before Side Effects and Call It Safe

If a consumer/job writes:

```text
processed_events[eventId] = true (commit)
  -> call HTTP provider
  -> crash
```

redelivery sees the marker and skips the event even though the provider may **never have executed** the effect. Conversely, recording the marker after the effect leaves a crash window that repeats the call. Local DB dedup alone cannot solve external effects; outbox/receipts/idempotency or reconciliation at the exact boundary is needed.

When the side effect is purely a DB update **inside the same PostgreSQL transaction** as `processed_events`, putting the dedup marker and update in one transaction stops double application. Never assume that carries over unchanged to HTTP/email/payments.

## 18. Comparing Tools: Database Claims, ShedLock, Quartz, and CronJobs

| Technique | Best Suited For | Key Limitations |
|---|---|---|
| `synchronized`/`ReentrantLock` | Single thread inside one JVM | No locking across replicas/JVMs. |
| PostgreSQL `FOR UPDATE SKIP LOCKED` + lease | Distributing job rows across workers, crash recovery | Needs tokens/generations, heartbeats, retries; does not make HTTP idempotent. |
| PostgreSQL advisory locks | Keyed locking with DB session/tx semantics | Must manage connection/lock ownership; provides no durable job state itself. |
| ShedLock with shared store | Limiting instances running **one scheduled method** at a time | Does not guarantee single item execution or exactly-once side effects; lease/`lockAtMostFor` must be sized right. |
| Quartz JDBC clustered `JobStore` | Complex calendars, persisted triggers, cluster coordination | Cluster/misfire/recovery configs must be right; effect idempotency still required. |
| Kubernetes CronJob `concurrencyPolicy: Forbid` | Avoiding overlapping active Jobs for **that CronJob** per controller rules | Not a distributed lock across CronJobs/apps; missed/retried Jobs can still occur. |
| Kafka consumer groups | Partition assignment across consumers in a group | Redelivery/offset commits vs. DB/HTTP effects are not automatically atomic. |
| Redis leases/locks | Coordination when built with ownership/timeouts | Lease expiry, stale owners, clock/failover, and fencing still require handling. |

### 18.1. ShedLock Protects Triggers, Not Replacing Business Unique Constraints

Some projects use `@SchedulerLock` to keep two replicas from running the same scheduled callback concurrently. That works when wanting **only one instance scanning the job table at a time**. However:

```text
T0: instance A holds lock, calls provider successfully
T1: A crashes before marking DONE
T2: lock expires, B runs callback
T3: B calls provider again
```

Even with ShedLock, business idempotency on effects remains mandatory. Tests must measure both lock concurrency and retry-after-crash—not just assert A's `@Scheduled` callback appeared once in logs.

### 18.2. Quartz Clustering Is Not "Zero Duplicates Guaranteed"

Quartz JDBC job stores offer persistence, triggers, misfires, and recovery, yet callbacks emitting external side effects still face unknown outcomes if a process dies after the effect before recording job state. Tests must cover scheduler-specific semantics plus business-key/dedup guards at effect boundaries.

### 18.3. Kubernetes CronJobs and Two Levels of Duplication

`concurrencyPolicy: Forbid` on a CronJob does not mean the whole system has only one worker: another deployment, another CronJob, a manual Job, or retries sharing a business ID can still run. Per Kubernetes CronJob design, triggers can still miss or spawn multiple Jobs under certain conditions; job logic should stay idempotent.

**Architectural choice:** having schedules only emit "ticks/scans" while DB constraints enforce business uniqueness is usually easier to verify than relying entirely on scheduler pod counts. Under high concurrency, leases/`SKIP LOCKED` also distribute work instead of locking a global callback for too long.

## 19. Retry Policies: Beyond Just READY and DONE

A job can hit many failure types, and not every failure should retry:

| Error Type | Examples | Usually Appropriate Handling |
|---|---|---|
| Permanent validation | Nonexistent invoice ID, schema mismatch | `DEAD`/operator review; stop retrying identical payload. |
| Permanent provider rejection | 400/422 business rule rejection | Record error category/receipt, fix data before retry. |
| Rate limit/transient | 429, 503, brief disconnect | Bounded retry with backoff/jitter; keep key unchanged. |
| Unknown HTTP outcome | Read timeout or crash post-POST | Reconcile by operation key; retry only if provider idempotent. |
| Lost lease | Another worker reclaimed generation | Never mark `DONE` with stale token; avoid emitting new work. |
| Poison job after max tries | Always fails on same bug/schema version | `DEAD` or `NEEDS_REVIEW` + alert; avoid hot loops. |
| Database unavailable | Claim/`markDone` fails to commit | Never report completed; infrastructure retry and monitor DB health. |

### 19.1. Conditional Job Release and Delay

When the provider supports idempotency and an error is retryable, release/reschedule the active claim. PostgreSQL example:

```sql
UPDATE delivery_jobs
SET state = 'READY',
    run_at = clock_timestamp() + INTERVAL '5 seconds',
    lease_token = NULL,
    lease_until = NULL,
    last_error_category = 'PROVIDER_TRANSIENT',
    updated_at = clock_timestamp()
WHERE job_id = :jobId
  AND state = 'RUNNING'
  AND lease_token = :token
  AND lease_generation = :generation
  AND lease_until > clock_timestamp();
```

**Crucial:** treat release as successful only when affected rows = 1. If the old worker lost its lease, it must never reset a job owned by a newer worker back to `READY`. Once `attempt >= max`, update to `DEAD` or `NEEDS_REVIEW` per business rules (using the same ownership guards).

In production, never hardcode every retry to 5 seconds. Use bounded exponential backoff, jitter to prevent thundering herds, and honor `Retry-After` when providers supply it; persist `next_attempt_at`/`run_at` in the DB. **Backoff delays attempts**, without replacing duplicate protection.

### 19.2. Stable Payloads Matter Just as Much as Stable Keys

Providers may reject `Idempotency-Key: K` if a new request alters content from the prior attempt. Never re-read the "current" live invoice on each retry and generate altered email content under key K without an explicit policy:

```text
Attempt 1: key K, invoice total = 100
Attempt 2: key K, invoice total = 200
```

Typically persist an **outbound payload snapshot/hash** at job creation or pin an explicit invoice **version**, retrying the exact operation with identical content. If an invoice changes and needs a fresh notice, create a new business operation with a new revision/idempotency key.

Tests should intentionally mutate the invoice in the DB between attempts and assert the worker sends the approved snapshot payload—or **rejects/reconciles** per contract. Fake providers should return 409 on same key with differing payload to catch bugs instead of silently deduplicating everything.

### 19.3. Retry Counts and Terminal Conditions

Never increment `attempt` while letting a job be claimed endlessly. Example:

```text
Max attempts: 5
Attempt 1: 503 -> READY after 1s
Attempt 2: 503 -> READY after 2s
Attempt 3: timeout unknown -> reconcile first
Attempt 4: 429 -> READY after Retry-After/backoff
Attempt 5: permanent failure -> NEEDS_REVIEW / DEAD + alert
```

This is an example table, not a universal policy for every service. For sensitive side effects, do not automatically burn all five attempts after an **unknown outcome** unless the provider guarantees idempotency. Certain failures must branch straight to reconciliation instead of retrying.

### 19.4. Isolating Job Errors from Scheduler Errors

A validation error on one job must not permanently halt the whole scheduler. Conversely, bad DB schemas or wrong provider credentials failing **every** job are infrastructure/config failures requiring alerts and rate-limited retries rather than storms of tens of thousands of requests. `@Scheduled` methods also need proper exception handling/observability; depending on scheduler/error handlers, uncaught callback exceptions may log and keep firing on schedule—verify actual behavior rather than assuming unverified defaults.

## 20. Setting Bounded Wait Conditions for Async Jobs

Background job integration tests typically wait for states to converge:

```text
Enqueue -> scheduled scan -> claim -> HTTP -> mark DONE
```

**Avoid:**

```java
enqueueJob(invoiceId);
Thread.sleep(3_000);
assertThat(jobState(invoiceId)).isEqualTo("DONE");
```

If the job finishes in 20 ms, you waste 3 seconds; if CI slows to 3.1 seconds, the test flakes; if the provider hangs, you get zero diagnostics about intermediate state before timeout.

### 20.1. Awaitility with Specific Business Conditions

```java
import java.time.Duration;
import static org.awaitility.Awaitility.await;

await("invoice notification " + businessKey)
        .atMost(Duration.ofSeconds(15))
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            String state = jdbc.queryForObject("""
                    SELECT state
                    FROM delivery_jobs
                    WHERE job_type = 'INVOICE_ISSUED_NOTICE'
                      AND business_key = ?
                    """, String.class, businessKey);

            assertThat(state).isEqualTo("DONE");
            assertThat(providerEffects.get()).isEqualTo(1);
        });
```

This assumes the scheduler/worker genuinely runs in the background, `providerEffects` is a **test probe** counting logical effects in the fake provider, and imports/beans are wired. `untilAsserted` reads real PostgreSQL state and counts business effects rather than callback counts alone.

**Caution:** `DONE && effects=1` passing at one instant does not prove a second effect will not arrive **later** if a stale worker is still running. For duplicate-race tests, **confirm both attempts completed/were rejected** before asserting final counts, or check invariants over a controlled window backed by provider/DB dedup constraints. Never treat a single snapshot of `count=1` as permanent proof.

### 20.2. Never Poll with Side-Effecting Actions

Wrong:

```java
await().untilAsserted(() -> {
    worker.runOne(); // Might send HTTP on every poll!
    assertThat(jobState(invoiceId)).isEqualTo("DONE");
});
```

Right: **trigger once**, then the polling condition only reads:

```java
enqueueJobOnce(invoiceId);
triggerWorkerOnceOrStartScheduler();

await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
                assertThat(jobState(invoiceId))
                        .isEqualTo("DONE"));
```

Polling suppliers must never enqueue jobs, retry HTTP, publish Kafka messages, or bump counters. Repeatedly calling actions inside polls makes the test itself generate duplicates that then look like scheduler bugs.

### 20.3. Fail-Fast on Terminal Failures

If a job already moved to `DEAD`/`NEEDS_REVIEW`, waiting the full 15 seconds for `DONE` just slows debugging. With Awaitility supporting `failFast`:

```java
await("notification job " + jobId)
        .atMost(Duration.ofSeconds(15))
        .failFast("terminal job state", () -> {
            String state = readJobState(jobId);
            return state.equals("DEAD")
                    || state.equals("NEEDS_REVIEW");
        })
        .untilAsserted(() ->
                assertThat(readJobState(jobId))
                        .isEqualTo("DONE"));
```

This assumes a `readJobState` helper and an Awaitility version with `failFast(String, Callable<Boolean>)`. Do not treat a retrying 503 state as terminal if recovery is still permitted; classify states before fail-fasting.

### 20.4. Test Timeouts Do Not Prove Permanent Job Loss

If `atMost(15s)` expires, all we know for certain is **the predicate was not observed true within 15 seconds**. The worker might finish at second 16, or the job became `DEAD`, HTTP timed out, leases stalled, or the scheduler never ran. A timeout is a **test/CI failure**, not automatic proof that exactly-once broke or jobs vanished forever.

When validating performance/SLOs, measure many samples under defined load; one test converging under 15 seconds does not prove production p99 is under 15 seconds. Keep functional correctness and latency SLOs as separate gates.

## 21. Deterministic Fault Simulation Instead of Timing Dependence

| Fault to Reproduce | Controlled Injection | Meaningful Assertion |
|---|---|---|
| Two workers claim simultaneously | `CountDownLatch` start gate and two-thread pool | Exactly one claim succeeds. |
| Expired lease | SQL sets `lease_until` into the past on test row | New generation wins; stale owner cannot mark `DONE`. |
| Provider applied effect yet errored response | `MockWebServer` `Dispatcher` updates effect ledger then returns 503 | Two attempts, same key, one business effect. |
| Crash post-HTTP pre-DB finalization | Test hook/exception after provider call before `markDone` | Reclaim/retry adds no duplicate effect and final state reconciles. |
| Job outlasts lease duration | Gate holds worker A, force lease expiry, let B claim, release A | Old token fails DB write; provider dedup/fencing controls effect. |
| DB `markDone` fails | Fault in transaction B, no fault in HTTP | Job never falsely marked `DONE`; same-key retry is safe. |
| Duplicate Kafka message | Publish same `eventId`/operation twice via real broker | One job row, one logical external effect. |
| Scheduler disabled in test | Property `invoice.jobs.scheduler-enabled=false` | Test invokes worker intentionally without stray triggers. |
| Transient provider 429/503 | Stub HTTP responses by attempt + backoff clock/hook | Bounded retries, unchanging key/payload. |
| Permanent provider 400/422 | Stub returns permanent rejection | Job enters terminal state, no hot retry loop. |

### 21.1. Testing Crashes After Side Effects

Scenario:

```text
Given: job READY; mock provider records effects by key K.
When:  A claims, sends HTTP; provider records effect;
       test fault hook throws before A calls markDone.
Then:  DB is not DONE yet, and effect count is already 1.
When:  Lease expires; B reclaims and retries with same K.
Then:  Provider effect count stays 1, DB finishes DONE
       or NEEDS_REVIEW per policy.
```

**Difference from mocking status 503:** a fault hook post-HTTP-success simulates DB outages or process death at that exact spot. Not every PR needs a real JVM kill; deterministic fault hooks handle frequent integration tests, while process-level recovery runs in dedicated resilience pipelines.

### 21.2. Proving Both Attempts Reached the Boundary

If a test checks provider effect count = 1 immediately after dispatching a second attempt, async HTTP/consumers might not have processed it yet. In fake providers, await **both request journal entries** or a `CountDownLatch(2)` inside the dispatcher confirming both attempts ran through the handler before asserting effect count. Never `Thread.sleep(100)` "hoping it's enough".

### 21.3. Injecting SQL Errors at the Right Spot

To test transaction rollbacks:

- Use real PostgreSQL and constraints/test triggers capable of failing `markDone`.
- Verify the claim transaction committed while finalization did not.
- Verify recovery respects leases/tokens rather than letting stale owners update.
- If using fault-throwing hooks, place hooks **between clear boundaries**, never inadvertently skipping production code under test.

Never wrap a JUnit test in an outer `@Transactional` and treat end-of-test rollback as equivalent to a production crash; that alters transaction topology and visibility across worker threads.

## 22. Isolating Fixtures and Preventing CI Flakiness

Multi-threaded suites using PostgreSQL, Kafka, and HTTP fakes flake easily when sharing uncontrolled state.

### 22.1. State Categories Requiring Isolation

| State | Isolation Strategy | Contamination Symptom |
|---|---|---|
| `delivery_jobs` rows | Unique UUID `job_id` and `business_key` per test | `claimOne` grabs another test's job. |
| Mock provider | Fresh server per test, dynamic port | Request count > 0 before test starts. |
| Provider idempotency ledger | Fresh `ConcurrentHashMap.newKeySet` per test | Another test's key treated as duplicate. |
| Lease/clock state | PostgreSQL clock and SQL fault injection scoped by `jobId` | Test expires leases unexpectedly. |
| Scheduler bean | Auto-disabled in deterministic tests | Background callback claims before test takes control. |
| Kafka topics/consumer groups | Dedicated groups/topics/IDs or container per suite | Stale offsets/events cause duplicate enqueues. |
| Spring context cache | Ensure beans/clients do not cache stopped stub endpoints | Connection refused to stale port. |
| `ExecutorService`/test threads | Shut down, await termination, release latches in `finally` | Old workers disrupt later tests. |

### 22.2. Do Not Depend on Test Execution Order

Test B must never assume test A already moved a job to `DONE`. Each test creates independent jobs/business keys and cleans up **test-owned IDs**. Because `claimOne()` intentionally filters without test IDs, tests sharing a database should run sequentially or use separate schemas/databases so they cannot claim each other's jobs.

In production, workers intentionally claim any due job. **Do not alter production SQL just to filter by test `jobId`** unnecessarily; isolation belongs in the test harness/database ownership. Conversely, if production requires work-type/shard filtering, make it part of the contract and test it.

### 22.3. Never Use `Thread.sleep` to Manufacture Races

`Thread.sleep(20)` before launching the second worker **never guarantees** the first worker already claimed the row. Use:

- Latches/barriers signaling the worker reached a specific point.
- DB state queries if checkpoints committed.
- Test-only hooks placed before/between steps under contention.
- SQL fault injection on `lease_until` for expiry cases.
- Finite deadlines on every wait.

When holding a row lock open in a transaction to verify `SKIP LOCKED`, use a dedicated test transaction/session with latches and `try/finally` release so locks never linger across the suite.

### 22.4. Never Use Real Credentials or Real Side Effects

Sending real emails/SMS/payments to test deduplication endangers user data and is nearly impossible to clean up. In PRs, use a local fake provider speaking HTTP with an effect ledger. In cloud sandboxes, use synthetic accounts/recipients, rate/quota caps, vaulted secrets, and never print bodies/tokens into CI logs.

## 23. Observability and Operations: Detecting Stuck Jobs

A system can "never double-send" by **sending nothing at all** when `RUNNING` jobs stall. Invariants require both safety and liveness:

- **Safety:** one business key never generates unauthorized duplicate side effects.
- **Liveness:** valid jobs eventually reach `DONE` or an actionable terminal/review state.

Monitor:

| Signal | Meaning |
|---|---|
| `ready_jobs_count` | Due jobs waiting to run. |
| `oldest_ready_age_seconds` | Scheduler backlog/lateness. |
| `expired_running_leases_count` | Dead/slow workers or failing heartbeats. |
| `claim_conflict/empty_claim` | Contention vs. idle queue, interpreted against traffic. |
| `attempts_per_business_key` | Abnormal retries indicating provider/network issues. |
| `jobs_done / dead / needs_review` | Operational outcomes, terminal failures. |
| `provider_retry_statuses` | 429/503/timeout trends and backoff effectiveness. |
| `duplicate_requests_deduplicated` | Provider saw multiple attempts yet applied one logical effect. |
| `lease_lost_after_effect` | Stale worker window needing reconciliation/TTL tuning. |
| `job_duration_seconds` | Processing time guiding lease/timeout and SLO choices. |

Never place raw invoice IDs or customer emails into metric labels due to high cardinality and data leakage. Use job types/error categories in labels, and correlation/job IDs in access-controlled logs/traces.

### 23.1. Evidence to Preserve When Tests Fail

```text
Test:             InvoiceJobIntegrationIT.retryAfterAmbiguousFailure...
Business key:     invoice:<test-uuid>:issued-email
Job state:        RUNNING / DONE / DEAD
Attempt count:    2
Lease generation: 2
Lease token:      <masked>
DB updated rows:  <claim/finalize counts>
HTTP attempts:    2
Provider effects: 1 (test fake ledger)
Last response:    503 then 202
Elapsed wait:     <observed time>
Infrastructure:   PostgreSQLContainer, MockWebServer, Spring/JUnit version
```

This is a **log template**, not output from an executed CI run. Never log bearer tokens, provider API keys, payment details, raw customer addresses, or full PII HTTP payloads. When comparing requests, use synthetic fixtures, request IDs, and digests/hashes.

### 23.2. Self-Recovery Must Also Be Verified

If a worker dies after claiming, lease expiry enables reclaim, subject to max attempts. If `NEEDS_REVIEW` climbs, teams need dashboards/operator workflows. If jobs mark `DONE` without delivery receipts, dedicated audit/reconciliation jobs may be necessary. Include these in test matrices and alerting rather than treating `DONE` as proof of end-user delivery.

## 24. Diagnostic Matrix When Job Integration Tests Fail

| Symptom | High-Probability Cause | Evidence to Collect |
|---|---|---|
| Two workers claim one `READY` row | Separate SELECT/UPDATE transactions; missing row lock; missing SQL filter | Claimed `jobId`s/tokens, PostgreSQL locks/transactions, SQL/row counts. |
| Claim test finds no job | Uncommitted test-managed transaction; future `run_at`; active poller stole it | DB state/`run_at`, transaction boundaries, scheduler-enabled flag. |
| Worker A marks `DONE` after B reclaims | Finalize filtered by `jobId` only; missing token/generation checks | Row count of stale `markDone` and actual generation. |
| Job stays `RUNNING` forever | Worker crash/HTTP timeout, unexpiring lease, or faulty renewal | `lease_until`, heartbeats, attempts, worker health. |
| Lease reclaimed while A still runs | TTL too short vs. p99 duration, GC/network pauses | Event timeline, lease generations, HTTP attempt latencies. |
| Two HTTP requests, provider effect count 1 | At-least-once attempts + working idempotency | Stable key, equivalent payloads, fake ledger. |
| One HTTP request yet effect count 2 | Fake provider/app created multiple effects per call | Provider business journal, callback/server behavior. |
| Two effects for one invoice | Retry used new key; provider lacks dedup; dedup TTL expired | **Masked** headers, key correlation, provider receipts. |
| Infinite job retries | Missing max attempts/backoff/terminal state | Attempt count, `run_at`, `last_error_category`. |
| `DONE` yet no side effect occurred | Marked `DONE` pre-effect; provider queued only; early dedup marker | HTTP/receipt boundaries, state order, callbacks. |
| Fails only in full suite | Shared jobs/consumer groups/context cache/`MockWebServer` queues | Unique IDs, DB isolation, ports/lifecycles, timing. |
| Postgres lock timeout/deadlock | Long transactions holding locks over HTTP; inconsistent lock order | Transaction durations, lock graphs, call stacks. |
| "No duplicates" test passes before worker B runs | Effect count asserted too early | Worker B completion probe/journal, latches, finite waits. |
| 503 retry hangs in test | Mock server lacks response for second attempt | Dispatcher response policy, request counts, client timeouts. |
| Same key with altered payload accepted | Dedup checked key only, ignoring payload | Payload hash/version, conflict policy. |
| 0 tests run yet green build | JUnit/Gradle discovery/filter skips `*IT` | Executed test count report, CI task config. |

### 24.1. Timeouts Must Answer Five Diagnostic Questions

When Awaitility fails to observe `DONE`:

1. Was the job row **committed**, and is `run_at` due?
2. Who holds the lease, what are token/generation, and is it active or expired?
3. How many real HTTP attempts fired, and what did the provider return (receipt vs. network timeout)?
4. Did retries preserve the **same business key + same payload**?
5. Are scheduler/workers still running, or did the job move to `DEAD`/`NEEDS_REVIEW`?

Never just bump `atMost(15s)` to 120 seconds: if `@Scheduled` is disabled, SQL mismatches schema, or the provider rejected permanently, longer timeouts only stall an unrecoverable failure.

## 25. Anti-Patterns Producing False-Green Suites

1. **Using `synchronized` assuming cluster-wide locking.** Two JVMs still run in parallel.
2. **`SELECT READY` then `UPDATE RUNNING` without atomic claim.** Races across workers.
3. **Omitting unique business keys.** Different `job_id`s can represent the same effect.
4. **Generating a fresh random UUID idempotency key on every retry.** Providers treat each as a brand-new operation.
5. **Marking `DONE` before calling HTTP.** Crashes lose effects while the DB claims success.
6. **Calling providers inside transactions holding long PostgreSQL row locks.** Creates contention without distributed atomicity.
7. **Relying solely on distributed locks without post-effect crash handling.** Retries can still duplicate.
8. **Assuming stale workers stopped once leases expire.** Workers can resume and send HTTP.
9. **Updating `DONE` with `WHERE job_id` only.** Old owners overwrite newer generations.
10. **Missing lease renewal/timeouts sized to long jobs.** Leases expire mid-flight.
11. **Mocking repositories with Mockito to test SQL concurrency.** Zero real DB locking tested.
12. **Putting `@Transactional` on tests expecting another worker thread to read uncommitted jobs.** Workers miss fixtures.
13. **Using `Thread.sleep` to stage races or await jobs.** Nondeterministic, flaky, slow.
14. **Polling using methods that send HTTP or enqueue work.** Tests create their own duplicates.
15. **Asserting `request count = 1` as sole proof of business idempotency.** Valid retries can send two attempts.
16. **Asserting effect count before all attempts finish.** Misses late duplicates.
17. **Putting one queued response on `MockWebServer` in concurrency tests so duplicate requests hang.** Tests fail on stub exhaustion without duplicate diagnostics.
18. **Assuming Kafka exactly-once configs cover HTTP providers.** Transaction boundaries differ.
19. **Equating `202 Accepted` with delivered notifications.** Providers may only enqueue.
20. **Treating every exception as retryable.** Poison jobs trigger storms and backlogs.
21. **Deleting dedup ledgers as soon as jobs hit `DONE`.** Late replays trigger fresh effects.
22. **Disabling all concurrency tests to hide flakiness.** Loses evidence for the highest-risk races.
23. **Setting infinite lock TTLs to avoid duplicates.** Dead workers freeze jobs forever.
24. **Leaking secrets and user data in test logs.** Adds security risk to CI.
25. **Changing expected statuses to make tests green without separating DB owners from provider outcomes.** Masks root causes.

## 26. Practice Exercises and Reference Answers

### Scenario A — Two Replicas Running Cron Together

Replicas A and B both execute `@Scheduled(cron="0 0 9 * * *")`, both `SELECT` an unnotified invoice, and the customer gets two emails.

**Remediation:** Persist jobs under unique business key `invoice:<id>:issued-email`; use PostgreSQL atomic claims or proper scheduler coordination; send stable idempotency keys to the HTTP provider. Test two concurrent threads/instances and assert **one DB ownership** and exact logical effect count.

### Scenario B — `synchronized` Yet Still Duplicating

`sendDailyReport` is `synchronized` and passes locally. Scaled to three pods, every pod sends the report.

**Remediation:** In-JVM locks coordinate threads within one process only. Use shared state (DB unique keys/leases, cluster schedulers) and deterministic operation keys per tenant/report date. Test across independent workers sharing a DB, not just threads in one instance.

### Scenario C — Crash After Email Already Sent

HTTP POST was processed by the provider, and the worker died before writing `DONE`. After lease expiry, a new worker resends.

**Remediation:** Do not drop retries—that loses work on pre-HTTP crashes. Send a stable idempotency key per invoice/operation against a provider honoring dedup/receipts. Test a fake provider applying the effect and returning 503/no-response (or faulting post-HTTP), retry, and assert **two attempts, one effect**.

### Scenario D — 30-Second Lease, 45-Second Request

Worker A waits on the response while B claims the job at second 31; both send HTTP.

**Remediation:** Measure job durations, align API timeouts/lease TTLs, and add heartbeats if needed. Tokens/generations guard DB completion; provider idempotency/fencing guards effects. Test gating A, expiring its lease, letting B claim, releasing A, and confirming stale updates affect 0 rows; with a dedup-aware fake provider, logical effect = 1.

### Scenario E — `@Transactional` Test Leaves Workers Blind to Jobs

JUnit inserts a `READY` row and starts a worker on another thread; `claimOne()` returns empty until timeout.

**Remediation:** Job fixtures must commit before workers read in independent transactions. Drop the outer test transaction or commit via `TestTransaction`, then clean up committed IDs explicitly.

### Scenario F — Two Requests with Different IDs for One Business Operation

The API receives duplicate commands with distinct request IDs and enqueues two jobs with different `job_id`s for the same invoice.

**Remediation:** Enforce a unique constraint on `(job_type, business_key)`; event IDs and job IDs **do not replace** business keys. Test concurrent enqueueing expecting 1 DB row; if duplicate commands carry conflicting payloads, detect the conflict.

### Scenario G — Stale Worker `markDone` Overwrites Newer Outcome

A's lease expired, B reclaimed, then A finished late and executed `UPDATE delivery_jobs SET state='DONE' WHERE job_id=?`.

**Remediation:** Conditional updates must enforce matching token, generation, and active lease. Fault-inject lease expiry via SQL and assert A updates 0 rows while B updates 1. Provider-side idempotency remains necessary.

### Scenario H — Provider Lacks Idempotency Keys

The provider returns a read timeout with no lookup API. The team wants 10 auto-retries to boost delivery odds.

**Remediation:** Zero-duplicate delivery cannot be guaranteed with available data. Record `NEEDS_REVIEW`/unknown outcome, use reconciliation/manual workflows, or accept duplicate risk per policy. Never advertise "exactly-once" on top of DB locks alone.

### Scenario I — `@Scheduled` Steals Fixtures in Integration Tests

JUnit inserts a `READY` job and prepares a two-thread start gate; the background poller claims the row before the test starts.

**Remediation:** Disable the poller via property in deterministic claim tests and invoke workers directly; test scheduler wiring separately. Never use sleep guessing when the poller runs.

### Scenario J — Two HTTP Attempts Yet Test Fails Expecting One

The fake provider receives two POSTs with the same key and records one effect. The test asserts request count = 1 and fails.

**Remediation:** In timeout-recovery scenarios, **two attempts are valid**; assert stable key/payload and effect count = 1. Keep `request count = 1` for normal single-attempt tests because the verification goal differs.

### Scenario K — Daily Report Sent Twice on DST Change

The app uses `Instant.now()` in job business keys; two nearby triggers or two instances produce distinct keys.

**Remediation:** Derive **business date** in the defined time zone, key by tenant/date/revision, and test DST transitions and duplicate triggers rather than testing only uneventful days.

### Scenario L — Retry Keeps Key While Payload Changes

Attempt 1 sends a 100-unit invoice notice; the invoice updates to 200 before retry. The worker reads the live invoice and reuses the same key with the new payload.

**Remediation:** Snapshot/version content per operation at enqueue time, keep requests stable, or route conflicts to review. Fake providers should reject same-key/different-payload calls to catch bugs rather than masking them.

### Scenario M — Duplicate Kafka Events Create Two Jobs

Consumer writes `delivery_jobs` on `INVOICE_ISSUED`. Events redeliver after DB commit before Kafka offset commit.

**Remediation:** Enforce unique business keys with `ON CONFLICT DO NOTHING` inside the processing transaction; test real Kafka Testcontainers redelivery or send the same `eventId` twice and assert 1 job row. Then verify worker/provider effects, not just consumer offsets.

### Scenario N — Test Passes Yet Jobs Hang in Production

An integration test only verifies `markDone` returns false for stale owners; no test covers lease expiry/recovery.

**Remediation:** Add a test where a fresh worker reclaims an expired lease, runs the provider effect, and marks `DONE` or moves to terminal/review. Test both safety and **liveness**.

### Capstone Exercise: Building a Per-Boundary Dedup Suite

Using Spring Boot + PostgreSQL Testcontainers + a local HTTP fake provider:

1. **Enqueue:** send two concurrent commands with the same business key; verify unique constraint, single job row, and payload consistency.
2. **Atomic claim:** run two `claimOne()` calls with a start latch; assert only one gets `ClaimedJob`.
3. **Finalization:** valid token/generation owner can mark `DONE`; stale owner fails after lease reclaim.
4. **Normal effect:** one job, one HTTP request, accurate idempotency header/payload, DB `DONE`.
5. **Ambiguous outcome:** fake provider records effect yet returns 503; SQL-expire lease, retry same key; assert two requests and one effect.
6. **No idempotency:** demonstrate why exactly-once fails when the fake treats two keys as two operations; transition to `NEEDS_REVIEW` on unclear responses.
7. **Lease shorter than work:** gate paused worker A, let B reclaim, prove A cannot finalize; verify effect dedup if A still fires HTTP.
8. **Retry classification:** permanent 400/422, transient 429/503, unknown timeout; assert retry/backoff/terminal policy and max attempts.
9. **Kafka redelivery:** where needed, send duplicate events via Kafka Testcontainers and confirm job enqueueing does not duplicate.
10. **Scheduler integration:** enable `@Scheduled` in one dedicated test, await real conditions with a deadline, avoid fixed sleeps.
11. **CI concurrency:** repeat across multiple seeds/cases with isolated fixtures, preserving secret-free failure diagnostics.
12. **Production gaps:** document what remains unproven regarding multi-node scheduling, live provider idempotency TTLs, network partitions, and process-level crashes.

For each test, specify **Given – When – Then**, state/transaction boundaries, worker count, uniqueness source, provider contract, deadlines, negative assertions, cleanup, and **unproven limits**. Tests meant to catch races must use hooks/gates to trigger races deterministically rather than depending on machine speed.

## 27. Pre-CI Checklist for Job-Dedup Integration Tests

- [ ] Distinguishes duplicate scheduler triggers, concurrent claims, retry attempts, and duplicate business effects.
- [ ] Business operations carry **stable keys**; job/event IDs are not swapped in arbitrarily.
- [ ] DB enforces unique constraints or dedup ledgers on `(job_type, business_key)` retained past retry/replay horizons.
- [ ] Concurrent enqueueing is tested on real PostgreSQL, not mocked check-then-insert.
- [ ] Workers claim jobs via atomic SQL/transactions, never `SELECT READY` then `UPDATE` across two transactions.
- [ ] `FOR UPDATE SKIP LOCKED`, lease tokens/generations, and affected row counts are verified.
- [ ] Claim/`markDone` transactions are short, never holding DB row locks across network calls.
- [ ] Lease TTL/heartbeats fit work durations with recovery when workers die.
- [ ] Stale owners cannot mark `DONE` or renew leases once a new generation claims.
- [ ] If external resources support fencing, test stale generations rejected at the **target**; otherwise enforce idempotency/reconciliation.
- [ ] HTTP effects preserve **stable idempotency keys and payloads** across retries of one operation.
- [ ] Tests cover provider applying effects yet dropping/erroring responses; retries do not increment logical effect counts.
- [ ] Verified whether live/sandbox providers genuinely honor idempotency, key TTLs, and same-key/different-payload rules.
- [ ] For non-idempotent providers, `NEEDS_REVIEW`/unknown-outcome policies exist and are tested.
- [ ] HTTP tests use real adapters + `MockWebServer`/WireMock request journals instead of mocking the client when checking wire contracts.
- [ ] Both happy paths (one request) and fault paths (multiple attempts, one logical effect) are tested.
- [ ] Confirmed **all inspected attempts actually completed or were rejected** before asserting effect counts.
- [ ] With Kafka/outbox, consumer enqueueing is idempotent; producer ACKs are not equated with completed HTTP effects.
- [ ] Retry classification, max attempts, bounded backoff, and terminal/dead-letter paths exist.
- [ ] Auto-schedulers are disabled in deterministic worker tests, with dedicated scheduler wiring tests when needed.
- [ ] Never put outer `@Transactional` on tests expecting other threads to read committed jobs.
- [ ] PostgreSQL Testcontainers runs real migrations/schemas rather than assuming H2/Mockito simulates row locking.
- [ ] Mock providers and job data use isolated UUID namespaces; tests are order-independent.
- [ ] Concurrency gates have timeouts and `finally` releases; thread pools shut down after tests.
- [ ] Never use `Thread.sleep` to stage races or wait for states; use latches/bounded `await` predicates.
- [ ] Never poll with side-effecting actions; conditions only read known DB/probe state.
- [ ] CI logs record job type, masked business key, attempt, generation, state, request count, and logical effect count on failure.
- [ ] Never put secrets, real user emails, payment tokens, raw auth headers, or PII in fixtures/logs.
- [ ] Observability covers `READY` backlogs, expired leases, retry storms, `DEAD`/`NEEDS_REVIEW`, and reconciliation.
- [ ] CI reports executed test counts; green builds running 0 `*IT` tests count for nothing.
- [ ] Reports scope verification layers explicitly: local PostgreSQL + HTTP fake, production cluster schedulers, and live providers are distinct verification levels.

## Conclusion

Preventing duplicate job runs is **not** simply slapping a lock on `@Scheduled`. With multiple replicas, crashes, timeouts, Kafka redeliveries, or expired leases, one task can run across many attempts. Reliable designs pair **PostgreSQL-enforced unique business keys**, **short atomic claims**, **lease tokens/generations** blocking stale overrides, and **idempotency or reconciliation right at the side-effect boundary**. In particular, an HTTP POST applied by a provider whose response drops creates a window no distributed transaction automatically closes.

Using **JUnit 5, Spring TestContext, PostgreSQL Testcontainers, and `MockWebServer`**, you can verify real worker contention, post-crash retries, stable idempotency keys, HTTP attempt counts, and logical provider effects. Tests must use deterministic fault injection, bounded waits, isolated data, and diagnostic logs rather than sleeps or mocking the very boundary you aim to prove. The central takeaway: **"a job was claimed" does not equal "one side effect occurred"; assert zero duplicates only after verifying target-side protections and real failure scenarios.**
