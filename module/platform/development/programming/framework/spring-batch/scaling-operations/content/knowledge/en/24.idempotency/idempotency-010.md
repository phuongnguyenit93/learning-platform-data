# Testing Duplicate Delivery

## 1. Why must duplicate delivery be tested, not merely described?

In the **Idempotency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch to handle high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed architectures. When a manager dispatches work to multiple workers over a broker, receiving the same request **more than once** is a scenario you must plan for: a consumer crashes after writing data but before ACKing, the manager misses a reply and resends the request, the broker redelivers, or an operator restarts a job before verifying the previous attempt stopped.

**Duplicate delivery** means the same **logical request** reaches the processing system two or more times. It does **not necessarily** mean two messages share the same transport ID; when a producer republishes the same work, JMS/Kafka message IDs can differ. Nor does it automatically mean data was duplicated—verifying that is precisely what we must test.

For example, the manager dispatches `partition:orders-07` to Worker A. A commits 20 chunks and dies before sending its reply. Worker B receives an equivalent request. A solid test suite must prove that:

1. B does not re-apply the **business effect** of already-committed items.
2. B can still complete the uncommitted items.
3. The system does not mark the entire partition `DONE` when only partial data exists.
4. If A is still alive behind a network partition, A and B cannot both emit side effects violating the contract.
5. Stale replies, duplicate replies, and restarts never double-count aggregated results.

> **Key message:** Idempotency cannot be proven by a single unit test calling a processor twice. You must test **transactions, checkpoints, concurrent contention, broker acknowledgments, late replies, and actual target data**.

### Learning objectives

After this lesson, you will:

- Accurately separate **duplicate delivery**, **duplicate execution**, and **duplicate business effects**.
- Define measurable **invariants** instead of checking only exceptions or status codes.
- Build a fault-injection matrix around `COMMIT`, `ACK`, replies, leases, and restarts.
- Write JUnit 5 + PostgreSQL tests for an idempotency ledger and business effect within the same transaction.
- Test two workers concurrently receiving the same logical event, same key with different payloads, crashes, and rollbacks.
- Distinguish Spring Batch **remote partitioning** and **remote chunking** scenarios.
- Evaluate protection of `StepExecution`, `ExecutionContext`, and worker ownership across multiple JVMs.
- Design tests with real brokers, timeouts/redeliveries, DLQs, and controlled replays.
- Measure duplicate rates, business outcomes, lock contention, recovery latency, and throughput for safe operations.

## 2. Four concepts that must stay separate

| Concept | Question | Example | What cannot be inferred |
| --- | --- | --- | --- |
| **Duplicate delivery** | How many times was the same logical request delivered? | Chunk #42 reaches Worker A then B | Whether data was written twice |
| **Duplicate execution** | How many times did the handler/processor run? | Processor reruns after rollback | Which transaction committed |
| **Duplicate business effect** | Was the side effect applied multiple times? | Account credited twice | Must reconcile target data |
| **Duplicate reply** | Was completion sent/received multiple times? | Two `ChunkResponse`s with same correlation | Does not prove two business commits |

A system can see **2 deliveries, 2 handler invocations, and 1 business effect**—that is a valid idempotent outcome. Conversely, `WRITE_COUNT=1` does not guarantee an external HTTP POST happened only once if the POST sits outside the JDBC transaction.

### 2.1. At-least-once, at-most-once, and exactly-once

- **At-most-once delivery**: messages can be lost if ACK/offset commits before the business effect is durable.
- **At-least-once delivery**: messages may be replayed when completion is uncertain; duplicates are an expected case to handle by design.
- **Exactly-once delivery/processing**: a term that must be bounded to **specific systems and transactions**. A broker guarantee does not automatically extend to HTTP APIs, other databases, or file outputs.
- **Exactly-once business effect**: achievable through **idempotency contracts + atomic transactions/dedup**. Verify the final effective state rather than demanding a Java method execute literally once.

### 2.2. Four non-interchangeable identities

| ID / key | Stability scope | What is it used for? |
| --- | --- | --- |
| `JobInstance` / identifying `JobParameters` | One logical job recognized by Spring Batch | Restarting the right job |
| `JobExecutionId`, `StepExecutionId` | One execution attempt | Tracking Batch state; can change on restart |
| Logical `partitionKey` or `chunkRequestKey` | Same logical work unit across redeliveries | Correlation, controlling assignments/replies |
| **Business effect key** | Same domain side effect across attempts | Deduplication before side effects / payload checks |

A transport `messageId` or `deliveryTag` **should never** serve as a business effect key; brokers can assign fresh IDs when republishing the same work. Likewise, a random `attemptId` cannot prevent duplicates because **every retry looks brand new**.

**Key distinction:** `partitionKey` identifies partition-level work, yet one partition spans many chunks/commits. If a worker crashes mid-partition, committed items require **per-item/effect keys**, unless the entire partition truly commits atomically in a single transaction (usually impractical for large jobs).

## 3. Defining invariants before writing tests

Instead of asserting "the job reached `COMPLETED`", define invariants that must always hold.

Suppose a snapshot holds 100 payment events, each with a unique `eventId`, and each event may apply to a balance **at most once**.

| ID | Invariant | How to verify |
| --- | --- | --- |
| INV-01 | Each `effectKey` produces at most one committed business effect | Unique ledger + target data |
| INV-02 | Replaying the same key and payload leaves output unchanged | Compare pre/post-duplicate state |
| INV-03 | Same key with differing payload is rejected without silent overwrite | Conflict error test + unchanged DB |
| INV-04 | On transaction rollback, zero orphaned ledger rows remain | Assert neither ledger nor effect exists |
| INV-05 | At publication time, every valid event in the snapshot is present | Compare business key sets / source manifest |
| INV-06 | No two **authorized** writers concurrently execute the same partition | Claim/fencing assertions and sink rejections |
| INV-07 | Duplicate or late replies never double-count manager outcomes | Unique correlation/attempt checks |
| INV-08 | Restarting same `JobInstance` never alters partition plan/input snapshot | Compare manifest/keys/ranges |
| INV-09 | Poison messages undergo bounded retries and move to DLQ/quarantine per policy | Broker metrics + audit |
| INV-10 | Transient failures never cause infinite retries or silent data loss | Bounded retries, failure/reconciliation checks |

**A "no duplicate rows" assertion is insufficient** when the business action is `UPDATE balance = balance + amount`: only one `account_balance` row exists, yet the balance could be credited twice. Assert **against the actual side effect**, such as total balance, issued vouchers, sent notifications, or the effect ledger.

### 3.1. Turning test cases into measurable outcomes

For 100 events, let the test dataset's total amount be `S`. When sending each event once:

```text
expected:
  unique applied effect keys = 100
  balance delta              = S
  processed source IDs       = set of 100 event IDs
```

When intentionally sending 500 extra duplicate deliveries:

```text
expected after duplicate storm:
  deliveries                 >= 600
  unique applied effect keys = 100
  balance delta              = S, NOT 6*S
  business output checksum   = unchanged
  duplicate detection count  > 0
```

Here, deliveries counts **requests sent by the test**; actual broker deliveries can be higher due to redeliveries and must be measured separately. Never equate ACK counts with business records.

## 4. Duplicate-delivery test matrix

Design your suite around **failure windows**, **concurrency scope**, and **transport protocols**.

### 4.1. Matrix around commit/ACK/reply

| Test ID | Injection point | Scenario to create | Required outcome |
| --- | --- | --- | --- |
| D01 | Before handler begins | Send identical request twice | Only one logical effect |
| D02 | After claim, before business write | First worker crashes; request reassigned | New owner completes uncommitted work |
| D03 | After ledger INSERT, before business write | Throw exception to roll back | Zero ledger/effect rows remain after rollback |
| D04 | After business write, before DB commit | Crash / roll back transaction | No committed effect from failed attempt |
| D05 | **After DB commit, before broker ACK** | Consumer killed / ACK channel drops | Redelivery does not duplicate effect |
| D06 | **After DB commit, before reply** | Cut manager reply channel | Reply timeout is not assumed uncommitted |
| D07 | Two concurrent deliveries | Two workers process the same key | Unique ledger + tx block double effect |
| D08 | Duplicate reply | Resend an already-successful response | Aggregator counts only one logical completion |
| D09 | Late old reply | Owner generation already advanced | Stale response does not overwrite new owner |
| D10 | Same key, different payload | Deliberately modify amount | Conflict fails; data untouched |
| D11 | Worker crashes mid-chunks | Some chunks already committed | Replay fills in only missing effects |
| D12 | Manager crashes, remote worker alive | Manager restarts and sees uncertain request | Does not double-dispatch while old owner holds authority |
| D13 | Duplicate job launch | Two clients launch with same identifying params | Repository/contract prevents two jobs processing the same period |
| D14 | Broker poison message | Repeated parser failure | Bounded retries, DLQ, and alerting |
| D15 | Lease expired, old worker still reaches DB | Split-brain / zombie writer | Fencing rejects stale owner or workflow blocks failover |
| D16 | Manifest altered on restart | Same `partitionName` with shifted range | Plan mismatch rejected; stale checkpoint unused |

**D05 and D06 are the most critical tests**: failures often strike in the narrow window right after business commit before the manager/broker learns the result. Never interpret "ACK never arrived" as "DB definitely rolled back".

### 4.2. Placing failures at the exact layer

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    participant R as Reply channel
    M->>B: publish logical request K
    B->>W: delivery #1 of K
    W->>D: BEGIN + dedup INSERT + business write
    D-->>W: COMMIT OK
    Note over W: Inject crash before ACK/reply
    W-xB: No ACK
    W-xR: No reply
    B->>W: delivery #2 of same K
    W->>D: Dedup K, detects already applied
    D-->>W: No-op succeeds
    W->>B: ACK per policy
    W->>R: reply correlated to K
    R-->>M: Manager confirms one logical completion
```

This is a **test model**, not a guarantee that every broker redelivers to the exact same worker or in a fixed order. JMS, AMQP, and Kafka handle ACKs, offsets, and transactions differently. Tests must record **actual broker and consumer-container behavior**.

## 5. Multi-layered testing strategy

| Layer | Suggested tools | What it proves | What it does NOT prove |
| --- | --- | --- | --- |
| Unit | JUnit 5, mocks/stubs | Deterministic key generation, classification routing, duplicate/conflict branches | DB isolation/rollback, broker ACKs |
| DB integration | Real PostgreSQL/test DB, `JdbcTemplate`, `TransactionTemplate` | Unique constraints, ledger+effect atomicity, concurrent inserts | JMS redelivery / response routing |
| Spring Batch step integration | `@SpringBatchTest`, `JobLauncherTestUtils`, or real launcher | `StepExecution`/checkpoints/restarts and counters | Multi-JVM / real broker behavior unless configured |
| Messaging integration | Real broker / Testcontainers, real worker listeners | ACK/redelivery, DLQ, headers, reply correlation | Full process crash if only throwing exceptions |
| Multi-process fault injection | Manager plus at least two separate worker JVMs | `SIGKILL`, manager crash, stale owner, recovery | Dataset-wide accuracy without reconciliation |
| End-to-end reconciliation | Manifest + ledger + business DB + audit | Whether any side effects are missing or duplicated | Uncovered edge failure paths |

**Never declare "exactly once" just because a unit test called `writer.write()` twice and saw one row.** At minimum, test **independent transactions**, concurrent contention, and crashes around commit/ACK.

### 5.1. A repeatable test fixture

Set up a fixed dataset:

```text
datasetVersion : snapshot-test-v1
logicalJob     : apply-payments-v1
input          : event-0001 ... event-0100
partitionPlan  : P0 [1..25], P1 [26..50],
                 P2 [51..75], P3 [76..100]
chunkSize      : 10
manager        : 1 instance
workers        : 2 ... 4 instances
broker         : dedicated test destination
output         : PostgreSQL account_balance + dedup_ledger
```

Freeze datasets and identifying params per test run. Give each test its **own namespace** or controlled DB reset so cleanup never wipes data out from under concurrent tests.

### 5.2. Which idempotency keys does the fixture use?

```text
partitionKey = apply-payments-v1
             |snapshot-test-v1
             |range:0001-0025

effectKey    = snapshot-test-v1
             |event-0001
             |APPLY_PAYMENT_V1

attemptId    = random UUID / owner generation
              (identifies attempt only, never used as effectKey)
```

If an event is misrouted into P1, **the effect key stays unchanged**. That is why `partitionKey` is omitted from the business effect ledger's unique key: preventing a plan change from letting the same event apply twice.

## 6. PostgreSQL fixture: verifying ledger and business effects

To highlight the trap "one output row does not guarantee one effect", this example **credits an account balance**—a side effect that is **non-idempotent without a ledger**:

```sql
CREATE TABLE test_account_balance (
    account_id    VARCHAR(80) PRIMARY KEY,
    balance       NUMERIC(18, 2) NOT NULL DEFAULT 0
);

CREATE TABLE test_effect_ledger (
    dataset_version VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    operation       VARCHAR(60) NOT NULL,
    payload_sha256  CHAR(64) NOT NULL,
    first_partition VARCHAR(160) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dataset_version, event_id, operation)
);

INSERT INTO test_account_balance(account_id, balance)
VALUES ('acct-01', 0.00);
```

This is a **test-only schema**, not Spring Batch's default `BATCH_*` tables. In production, business logic must also enforce currency, expected balances, authorization, sequencing, and domain invariants; this example focuses solely on proving idempotency.

**Why exclude `partitionKey`, `JobExecutionId`, and message IDs from the key?** Because the same logical event can hit another partition or attempt. Deduplicate by **source business event + operation/version** within the proper dataset scope.

### 6.1. What to enforce when inserting into the ledger

```text
BEGIN;
  INSERT ledger(effectKey, hash)
    ON CONFLICT DO NOTHING;

  If insert succeeded:
      UPDATE balance = balance + amount;

  If key already exists:
      SELECT payloadHash for key;
      if hashes match: no-op, return ALREADY_APPLIED;
      if hashes differ: ROLLBACK/FAIL;
COMMIT;
```

Mandatory conditions:

- Ledger and account update must share **the same database transaction**.
- The database must enforce the unique constraint when two transactions concurrently insert the same key.
- Never place `REQUIRES_NEW` on the ledger.
- Never use `ON CONFLICT DO NOTHING` **without verifying the payload hash**; same key with differing amount must raise an error.
- Never treat the ledger as permanent truth if other processes are allowed to edit or delete business rows outside this mechanism.

### 6.2. A bug tests must catch

```text
Buggy implementation:
  commit ledger(event X) in transaction A
  JVM crashes
  update account balance in transaction B never runs

On redelivery:
  ledger X exists -> handler skips
  => effect X IS LOST
```

Many tests check only "no double charge" and miss **missing charges**. Invariants must therefore verify **both once-only effect and completeness**: never duplicated, **and never dropped**.

## 7. Java sample: transactional effect service with fault hooks

Java 17, Spring JDBC, and PostgreSQL example. This is a **domain service testable independently of any broker**, not mock `JobRepository` code. To test real concurrency and rollbacks, wire `DataSourceTransactionManager` and `TransactionTemplate`.

### 7.1. Event contract

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public record PaymentEvent(
    String datasetVersion,
    String eventId,
    String accountId,
    BigDecimal amount,
    String partitionKey
) {
    public PaymentEvent {
        if (datasetVersion == null || datasetVersion.isBlank()
                || eventId == null || eventId.isBlank()
                || accountId == null || accountId.isBlank()
                || partitionKey == null || partitionKey.isBlank()
                || amount == null) {
            throw new IllegalArgumentException("Missing event fields");
        }
    }

    public String payloadHash() {
        // Versioned canonical form; normalized scale prevents equivalent
        // amounts from producing different hashes.
        String canonical = "APPLY_PAYMENT_V1|"
            + accountId + "|"
            + amount.setScale(2).toPlainString();
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (java.security.NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

`amount.setScale(2)` intentionally expects inputs already scaled to at most two decimal places; finer scales throw `ArithmeticException` and should be validated/rejected beforehand. In production, canonical payloads must capture every factor affecting the business outcome (currency, tenant, operation version, authorization context where relevant), not merely account and amount.

### 7.2. Fault points and outcomes

```java
public enum FailurePoint {
    NONE,
    AFTER_LEDGER_INSERT,
    AFTER_BALANCE_UPDATE
}

public enum ApplyResult {
    APPLIED,
    ALREADY_APPLIED
}
```

These two fault points sit **inside the JDBC transaction** to verify atomic rollback. Testing "DB committed before broker ACK" is a **separate test class**: it cannot be faithfully simulated merely by throwing inside the transaction.

### 7.3. Service using TransactionTemplate

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

public final class PaymentEffectService {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactions;

    public PaymentEffectService(
            JdbcTemplate jdbc,
            TransactionTemplate transactions) {
        this.jdbc = jdbc;
        this.transactions = transactions;
    }

    public ApplyResult apply(PaymentEvent event, FailurePoint failurePoint) {
        return transactions.execute(status -> {
            int inserted = jdbc.update("""
                INSERT INTO test_effect_ledger (
                    dataset_version, event_id, operation,
                    payload_sha256, first_partition
                ) VALUES (?, ?, 'APPLY_PAYMENT_V1', ?, ?)
                ON CONFLICT (dataset_version, event_id, operation)
                DO NOTHING
                """,
                event.datasetVersion(), event.eventId(),
                event.payloadHash(), event.partitionKey());

            if (inserted == 0) {
                String previousHash = jdbc.queryForObject("""
                    SELECT payload_sha256
                    FROM test_effect_ledger
                    WHERE dataset_version = ?
                      AND event_id = ?
                      AND operation = 'APPLY_PAYMENT_V1'
                    """, String.class,
                    event.datasetVersion(), event.eventId());

                if (!event.payloadHash().equals(previousHash.trim())) {
                    throw new IllegalStateException(
                        "Idempotency key reused with different payload");
                }
                return ApplyResult.ALREADY_APPLIED;
            }
            if (inserted != 1) {
                throw new IllegalStateException(
                    "Unexpected ledger insert count: " + inserted);
            }

            if (failurePoint == FailurePoint.AFTER_LEDGER_INSERT) {
                throw new SimulatedWorkerCrash(
                    "after ledger insert, before balance update");
            }

            int changed = jdbc.update("""
                UPDATE test_account_balance
                SET balance = balance + ?
                WHERE account_id = ?
                """, event.amount(), event.accountId());
            if (changed != 1) {
                throw new IllegalStateException("Unknown account");
            }

            if (failurePoint == FailurePoint.AFTER_BALANCE_UPDATE) {
                throw new SimulatedWorkerCrash(
                    "after balance update, before commit");
            }
            return ApplyResult.APPLIED;
        });
    }
}

class SimulatedWorkerCrash extends RuntimeException {
    SimulatedWorkerCrash(String message) {
        super(message);
    }
}
```

**Critical points to remember:**

- `TransactionTemplate.execute` manages one transaction per `apply` call when no outer transaction exists; `JdbcTemplate` must share the same `DataSource` and transaction manager.
- Throwing `SimulatedWorkerCrash` before commit causes the template to roll back; this is **transaction-level fault injection**, not a literal JVM kill.
- `UPDATE balance = balance + ?` is intentionally **non-idempotent**. The ledger ensures it executes at most once per effect key.
- Under two concurrent requests, PostgreSQL's unique constraint arbitrates the `INSERT` race; the trailing transaction may block until the first finishes.
- When the same key arrives with a different amount, the service **fails** rather than returning `ALREADY_APPLIED`.
- When processing multiple rows in a batch chunk, call the service within the chunk transaction—**never open a per-item independent transaction** if you intend the ledger and entire chunk to commit atomically. Using `TransactionTemplate` directly here is for **verifying invariants**.

### 7.4. Transaction configuration for the test suite

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Bean
JdbcTemplate paymentJdbc(DataSource dataSource) {
    return new JdbcTemplate(dataSource);
}

@Bean
TransactionTemplate paymentTransactions(DataSource dataSource) {
    return new TransactionTemplate(
        new DataSourceTransactionManager(dataSource));
}

@Bean
PaymentEffectService paymentEffectService(
        JdbcTemplate paymentJdbc,
        TransactionTemplate paymentTransactions) {
    return new PaymentEffectService(
        paymentJdbc, paymentTransactions);
}
```

In real tests, provision a **dedicated PostgreSQL database**, run the DDL from Section 6, and clean up test data between cases. **Never substitute an in-memory database for PostgreSQL** and claim unique-conflict locking or transaction behavior matches production.

## 8. JUnit 5: essential baseline tests

Initial tests do not need a broker yet. They validate **business-effect protection** and transactions—the foundation for all later redelivery scenarios.

### 8.1. Per-test fixture setup

A Spring Boot 3.x / JUnit 5 test class can wire a PostgreSQL test DB to Section 7's service. `JdbcTemplate`, `TransactionTemplate`, and `PaymentEffectService` beans live in the application/test context, with Testcontainers or a dedicated test PostgreSQL instance initializing the datasource and schema.

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = "spring.batch.job.enabled=false")
class PaymentEffectServiceIT {
    @Autowired PaymentEffectService effects;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetDatabase() {
        // Use a dedicated database; never run against production data.
        jdbc.update("DELETE FROM test_effect_ledger");
        jdbc.update("DELETE FROM test_account_balance");
        jdbc.update("""
            INSERT INTO test_account_balance (account_id, balance)
            VALUES ('acct-01', 0.00)
            """);
    }

    private PaymentEvent event(String eventId, String amount) {
        return new PaymentEvent(
            "snapshot-test-v1",
            eventId,
            "acct-01",
            new BigDecimal(amount),
            "apply-payments-v1|range:1-25");
    }

    private BigDecimal balance() {
        return jdbc.queryForObject("""
            SELECT balance
            FROM test_account_balance
            WHERE account_id = 'acct-01'
            """, BigDecimal.class);
    }

    private long appliedCount() {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM test_effect_ledger",
            Long.class);
    }

    // Place the following @Test methods inside this class.
}
```

**Important note:** This is the skeleton class for the examples; place the test methods below inside this exact class rather than creating duplicate `PaymentEffectServiceIT` classes. Never annotate the test methods with `@Transactional` for crash/concurrency tests: an outer test transaction hides commits and stops worker threads from observing committed data.

### 8.2. Test D01: sending the same event twice

```java
@Test
void repeatedDeliveryDoesNotDoubleApplyEffect() {
    PaymentEvent original = event("event-001", "100.00");

    assertEquals(ApplyResult.APPLIED,
        effects.apply(original, FailurePoint.NONE));
    assertEquals(ApplyResult.ALREADY_APPLIED,
        effects.apply(original, FailurePoint.NONE));

    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("100.00")));
}
```

This test proves business effects do not grow when **re-invoking the service after the first call committed**. It **does not yet prove** broker redelivery works or crashes after commit before ACK are handled. Keep boundaries explicit.

### 8.3. Test D03: rollback after ledger insert

```java
@Test
void crashAfterLedgerBeforeBusinessWriteRollsBackBoth() {
    PaymentEvent payment = event("event-002", "70.00");

    assertThrows(SimulatedWorkerCrash.class,
        () -> effects.apply(
            payment, FailurePoint.AFTER_LEDGER_INSERT));

    assertEquals(0L, appliedCount(),
        "Ledger must not commit before the effect is written");
    assertEquals(0, balance().compareTo(BigDecimal.ZERO));

    assertEquals(ApplyResult.APPLIED,
        effects.apply(payment, FailurePoint.NONE));
    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("70.00")));
}
```

If this test fails with the ledger row present while balance stays 0, your logic likely used two transactions or `REQUIRES_NEW` on the ledger—a severe bug causing **missing effects** after redelivery.

### 8.4. Test D04: rollback after business write

```java
@Test
void crashAfterBusinessUpdateBeforeCommitRollsBackBoth() {
    PaymentEvent payment = event("event-003", "90.00");

    assertThrows(SimulatedWorkerCrash.class,
        () -> effects.apply(
            payment, FailurePoint.AFTER_BALANCE_UPDATE));

    assertEquals(0L, appliedCount());
    assertEquals(0, balance().compareTo(BigDecimal.ZERO));

    assertEquals(ApplyResult.APPLIED,
        effects.apply(payment, FailurePoint.NONE));
    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("90.00")));
}
```

An exception thrown **before commit** triggers rollback and is not equivalent to a `SIGKILL` right after commit. Still, it verifies JDBC transaction atomicity works as designed.

### 8.5. Test D10: same key with different payload

```java
@Test
void sameKeyWithDifferentPayloadMustFail() {
    PaymentEvent first = event("event-004", "100.00");
    PaymentEvent changed = event("event-004", "101.00");

    assertEquals(ApplyResult.APPLIED,
        effects.apply(first, FailurePoint.NONE));

    IllegalStateException failure = assertThrows(
        IllegalStateException.class,
        () -> effects.apply(changed, FailurePoint.NONE));

    assertTrue(failure.getMessage()
        .contains("different payload"));
    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("100.00")));
}
```

**Never alter this test to "duplicate so return success".** Same key with differing payload signals a **collision, mutated input, broken canonicalization, or a contract-violating producer**. Fail/hold rather than silently overwriting or skipping.

### 8.6. Test D07: two worker threads racing on the same key

Sequential tests cannot prove unique constraints and transactions under concurrency. Run two transactions **concurrently**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void concurrentDuplicateRequestsApplyOnlyOnce() throws Exception {
    PaymentEvent payment = event("event-005", "55.00");
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        java.util.concurrent.Callable<ApplyResult> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start barrier timed out");
            }
            return effects.apply(payment, FailurePoint.NONE);
        };

        Future<ApplyResult> first = pool.submit(attempt);
        Future<ApplyResult> second = pool.submit(attempt);

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        ApplyResult a = first.get(15, TimeUnit.SECONDS);
        ApplyResult b = second.get(15, TimeUnit.SECONDS);

        assertTrue(
            (a == ApplyResult.APPLIED && b == ApplyResult.ALREADY_APPLIED)
            || (b == ApplyResult.APPLIED && a == ApplyResult.ALREADY_APPLIED));
    } finally {
        pool.shutdownNow();
    }

    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("55.00")));
}
```

This test uses `try/finally` to clean up `ExecutorService` and targets **Java 17**, the baseline for Spring Batch 5.x. `shutdownNow()` requests halting lingering tasks after the test (though blocking I/O may not interrupt instantaneously); bounded `Future.get` prevents hanging indefinitely.

**Preconditions for a trustworthy test:**

- The connection pool must allow at least two concurrent connections; a single-connection pool serializes both attempts instead of letting them race in the DB.
- Never annotate the test with `@Transactional`, which forces all calls into one shared outer transaction.
- Real PostgreSQL must enforce the unique constraint on the effect key.
- You may add a barrier/hook right before ledger insertion to raise contention probability; **never rely on `Thread.sleep` to guarantee a race**.
- Run multiple seeds/iterations to surface races, while still testing with real brokers and processes.

### 8.7. Critical test: cross-partition duplicate

With the same `eventId`, change `partitionKey` while keeping dataset, account, amount, and operation identical:

```java
@Test
void sameEventInDifferentPartitionsStillDeduplicates() {
    PaymentEvent p0 = event("event-006", "40.00");
    PaymentEvent p9 = new PaymentEvent(
        p0.datasetVersion(),
        p0.eventId(),
        p0.accountId(),
        p0.amount(),
        "apply-payments-v1|range:226-250");

    assertEquals(ApplyResult.APPLIED,
        effects.apply(p0, FailurePoint.NONE));
    assertEquals(ApplyResult.ALREADY_APPLIED,
        effects.apply(p9, FailurePoint.NONE));

    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("40.00")));
}
```

If this test produces two effects, your ledger key likely included `partitionKey` even though the effect must be unique per business event. **However**, if domain rules treat the same `eventId` across two datasets as distinct operations, scope the effect key accordingly.

## 9. D05/D06: testing after COMMIT before ACK or reply

This is the hardest boundary: **the business transaction has already committed**, yet the caller received no confirmation.

### 9.1. Why throwing an exception inside the transaction is insufficient

Throwing inside `ItemWriter.write()` or `TransactionTemplate.execute()` rolls back the JDBC transaction. In real failures:

```text
worker process:
    BEGIN DB TRANSACTION
    INSERT ledger
    UPDATE business
    COMMIT DB                 <-- data is now durable
    publish reply / ACK      <-- crash occurs right before this line
```

Post-commit crash tests must trigger **outside the business transaction boundary**, using a hook right after transaction completion or killing the process after observing the commit marker, before ACK/reply.

### 9.2. A broker-free logic test

```java
@Test
void duplicateAfterCommittedEffectIsNoOp() {
    PaymentEvent payment = event("event-007", "125.00");

    // Transaction 1 already COMMITTED successfully.
    assertEquals(ApplyResult.APPLIED,
        effects.apply(payment, FailurePoint.NONE));

    // Simulate manager missing ACK/reply: caller explicitly
    // resends the same logical request in Transaction 2.
    assertEquals(ApplyResult.ALREADY_APPLIED,
        effects.apply(payment, FailurePoint.NONE));

    assertEquals(1L, appliedCount());
    assertEquals(0, balance().compareTo(new BigDecimal("125.00")));
}
```

This proves **the effect layer resists post-commit replays**. Proving **the broker actually redelivers on lost ACKs** requires an integration test with a real broker and consumer container.

### 9.3. Designing a hook to crash at the right moment

A testable implementation can expose observation points:

```text
onMessage(request):
    validate logical key
    begin/commit DB business transaction
    signal TEST_HOOK: BUSINESS_COMMITTED
    wait at a controllable latch
    ACK message / publish reply

test controller:
    send request
    await BUSINESS_COMMITTED (bounded timeout)
    kill consumer JVM, or sever reply/ACK path
    start new worker / restore broker connection
    await redelivery / retry
    reconcile database and correlated result
```

Never let `TEST_HOOK` exist and block workers indefinitely in production. Enable test harnesses solely in test environments with bounded deadlines and isolated namespaces. In message-driven listeners, exact ACK timing belongs to the container; **never assume application code ACKs at the right instant** without checking container configuration.

### 9.4. Ambiguous outcome cases

| Post-failure state | What do we know? | Verification path |
| --- | --- | --- |
| DB committed with durable marker, reply lost | Business effect likely applied | Ledger + DB output; resend with same key |
| COMMIT command timed out | Client **does not know** whether committed or rolled back | Query DB/ledger by key; never replay blindly |
| Message ACKed before DB committed | Risk of **lost effect** | Fix transaction/ACK ordering |
| Broker redelivers while old worker still alive | Two potential owners | Claim/fencing + effect deduplication |
| Reply sent successfully, then manager crashes | Manager may have missed recording aggregate state | Durable replies/correlation and repository state |

**Testing must cover both missing data and duplicate writes.** An implementation avoiding duplicates by ACKing too early can pass "no double apply" tests while silently dropping items on worker crashes.

## 10. Testing Spring Batch 5.x: StepExecution and checkpoints

Unit-testing services alone does not test `ItemStream`, `JobRepository`, or `PartitionStep`. With Spring Batch 5.x, test at the **chunk step** level:

1. Fix identifying `JobParameters` and the input snapshot.
2. Use a stateful `@StepScope` reader such as `JdbcCursorItemReader` or `FlatFileItemReader`.
3. Build a worker step `.<I, O>chunk(n, transactionManager)` whose writer invokes business idempotency logic.
4. Inject a failure after several committed chunks so the step/job transitions to `FAILED` through its normal lifecycle.
5. Restart **the same `JobInstance`** once execution is in a valid restartable state.
6. Reconcile `StepExecution`, checkpoints, ledger, and outputs; never demand that `READ_COUNT` increment only once across attempts.

### 10.1. Worker step skeleton

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.transaction.PlatformTransactionManager;

// @StepScope reader/writer beans must be provided by the test context.
Step buildPaymentWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<PaymentEvent> reader,
        ItemWriter<PaymentEvent> writer) {

    return new StepBuilder("paymentWorker", jobRepository)
        .<PaymentEvent, PaymentEvent>chunk(10, transactionManager)
        .reader(reader)
        .writer(writer)
        .build();
}
```

This illustrates Spring Batch 5.x builder APIs, not a standalone runnable program. If the writer calls `apply` using `TransactionTemplate` inside a chunk transaction, configure propagation and connections **so ledger + business commit alongside checkpoints per test design**—avoid accidentally creating an inner independent transaction that commits an item while the chunk rolls back.

### 10.2. Restart test lifecycle

```mermaid
flowchart TD
    S["Launch job: fixed identifying params"] --> C1["Commit chunks 1, 2, 3"]
    C1 --> F["Inject failure at chunk 4"]
    F --> FAIL["JobExecution FAILED"]
    FAIL --> RESTART["Restart same JobInstance"]
    RESTART --> CP["Reader opens from ExecutionContext"]
    CP --> D["Ledger catches duplicate effects"]
    D --> COMPLETE["Step/Job completes"]
    COMPLETE --> VERIFY["Reconcile snapshot + ledger + output"]
```

**Never use `startNextInstance()` or inject random `run.id` values to fake restart tests:** that creates a brand-new `JobInstance` and skips testing checkpoints. If killing a process with `SIGKILL` leaves the repository `STARTED`, follow a **safe metadata recovery procedure** and confirm the old process stopped before restarting rather than editing `BATCH_*` tables arbitrarily with SQL.

### 10.3. Asserting metadata and business outputs

Suggested SQL queries:

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

In partitioning, the manager has its own `StepExecution` and may **aggregate** worker counters. Never add manager counts to worker counts as "unique records processed". Across restarts, historical executions may have read/written the same items. **Source/business keys and the ledger** remain the authoritative measure of unique effects.

### 10.4. Adding controlled fault injection

An `ItemWriteListener` or test writer decorator can fail at a defined boundary:

```text
plan:
  chunks 1..3 -> commit normally
  chunk 4     -> before commit: throw exception
  job         -> FAILED, do not edit metadata manually
  restart     -> same identifying params
  assert      -> all input accounted for, zero double business effects
```

To test **post-commit** failures, attach hooks to transaction synchronization, test controllers, or process-level orchestration; throwing inside `ItemWriter.write()` does not represent post-commit failures.

## 11. Remote partitioning: duplicate StepExecutionRequest

In remote partitioning, the manager creates worker `StepExecution`s and sends `StepExecutionRequest`s over a broker. Workers receive requests, run `StepExecutionRequestHandler`/worker steps, update `JobRepository`, and reply per the configured `PartitionHandler`/transport.

```mermaid
flowchart LR
    M["Manager PartitionStep"] --> Q[("Broker request queue")]
    Q --> A["Worker A"]
    Q --> B["Worker B"]
    A --> R[("Shared JobRepository")]
    B --> R
    A --> D[("Ledger + business DB")]
    B --> D
    A --> REP[("Reply/status")]
    B --> REP
    REP --> M
```

### 11.1. Tests to run

| Test | How to inject fault | Assertion |
| --- | --- | --- |
| Same `StepExecutionRequest` published twice | Send 2 equivalent messages from test producer | Never two business effects per item |
| Worker A commits several chunks then crashes | Kill Worker A JVM | Checkpoints and ledger recover remaining work |
| Request redelivered while Worker B is running | Re-dispatch same logical partition | Claims/fencing or policy prevent two conflicting owners |
| Manager times out while worker stays alive | Drop reply or throttle network | Timeout is not treated as worker death |
| Reply from owner A arrives after owner B | Delay reply A then advance generation | Stale response never overwrites newer state |
| Manager restarts while remote worker runs | Kill manager JVM | Does not blindly re-dispatch partitions owned by active workers |
| Partition mapping mismatches on restart | Change `gridSize` or input file | Plan mismatch rejected; stale checkpoints not reused |

### 11.2. Do not confuse broker duplicates with Batch restarts

A redelivered `StepExecutionRequest` message **does not automatically turn into a valid `JobExecution` restart**. Worker handlers may reject it based on execution state, or the manager may need another recovery path; exact behavior depends on your Spring Batch Integration version and broker/handler configuration.

Tests must record:

- Logical `partitionKey` and worker `StepExecution` name.
- `JobInstanceId`, `JobExecutionId`, and `StepExecutionId` of each request/attempt.
- Broker delivery/redelivery counts, ACK/nack events, and reply ID/correlation.
- Owner `generation`, process ID, heartbeats, and commit timestamps.
- Committed effect keys and business data state.

The test conclusion must not be "the framework always replays partitions automatically on duplicate messages". **What must be proven** is "even under repeated requests or worker crashes, no contract-violating side effects occur, and recovery follows a deterministic path".

### 11.3. Ownership and idempotency are two separate assertions

Suppose two workers run partition P simultaneously. A unique ledger may keep the balance accurate, yet two concurrent workers still:

- Open two cursors scanning the same source, wasting resources.
- Write to the same output file, potentially corrupting it.
- Call non-idempotent APIs **before** inserting into the ledger.
- Update the same `StepExecution`, causing optimistic locking conflicts.

Therefore add two test groups:

1. **Ownership tests:** only one worker holds a valid claim/generation; on transfer, the old generation is blocked at the sink.
2. **Business effect tests:** even under duplicate execution, side effects are guarded by unique effect keys.

**A stale heartbeat does not prove the old worker died.** To test zombie workers, sever A's connection to the lease store while keeping A connected to the business DB; after B claims ownership, let A attempt a write and verify the sink **rejects the stale generation**. If a sink lacks fencing support, document that limitation and do not enable automatic failover based on lease expiry alone.

## 12. Remote chunking: duplicate ChunkRequest and ChunkResponse

In remote chunking, **the manager owns the reader** and uses a messaging writer to send `ChunkRequest<T>`s to workers. Workers process/write chunks and emit `ChunkResponse`s. Individual chunks **do not get their own `StepExecution`s** as in remote partitioning.

### 12.1. Testing at the right unit

```text
Manager:
  read items [#101, #102, #103]
  send ChunkRequest logical key = jobE:stepE:chunk-42

Worker A:
  receive chunk-42
  commit business effects for #101..#103
  crash before sending ChunkResponse

Broker/manager:
  resend or redeliver chunk-42

Worker B:
  receives same logical chunk
  business ledger blocks already-committed #101..#103 effects
  returns ChunkResponse correlated to chunk

Manager:
  records one logical outcome for chunk-42
```

**Note:** `jobE:stepE:chunk-42` is **an illustrative logical test identifier**, not a claim that Spring Batch Integration serializes a header with that exact name. Use the correlation/sequence metadata actually supported by your framework version and message adapters, verified against a real broker.

### 12.2. Remote-chunking-specific test cases

| Test | What to verify |
| --- | --- |
| Same `ChunkRequest` sent twice | Per-item business effects commit only once |
| Chunks 41, 42, 43 sent, replies arrive out of order | Manager aggregates properly by correlation |
| Two `ChunkResponse`s received for chunk 42 | Chunk 42 is not counted twice |
| Worker commits then crashes before replying | Resend/replay never duplicates item effects |
| One item fails validation inside a chunk | Skip/retry policy works cleanly without losing sibling items |
| Quarantine stale response from previous job | Never applied to a newer `JobExecution` |
| Broker redelivers after manager restarted | Correlation never confuses executions |
| Header mapper drops `sequenceNumber` or correlation | Test fails explicitly instead of faking success |
| Oversized chunk payload | Enforces size limits/backpressure and bounded retries |

**Never use `StepExecutionRequestHandler` to handle `ChunkRequest`.** Partitioning and remote chunking are distinct protocols. In remote chunking, manager reader/parsing errors occur before sending chunks; worker processor/writer errors must surface through the corresponding protocol.

### 12.3. Test duplicate and lost replies

An implementation that deduplicates `ChunkRequest`s well yet **aggregates replies incorrectly** can still hang the manager indefinitely or corrupt progress counts. Alongside business ledger assertions, verify:

- Request/chunk correlation stays unchanged across retries for the same logical work.
- Each logical chunk is counted completed by the manager at most once.
- Late replies from an old `JobExecution` never apply to another execution.
- Never derive `READ_COUNT + WRITE_COUNT` from raw message delivery counts.
- On lost replies, the manager never assumes the DB transaction rolled back.

## 13. Real-broker testing: observing ACK/redelivery directly

Unit tests and JDBC integration tests answer "is business code idempotent?". They **do not automatically prove** the consumer container ACKs properly, headers/correlation survive serialization, or DLQs work. Add an integration layer using a **real broker** in an isolated environment.

### 13.1. Suggested integration topology

```mermaid
flowchart LR
    T["JUnit / test controller"] --> P["Request producer"]
    P --> MQ[("JMS / RabbitMQ / Kafka test broker")]
    MQ --> A["Worker JVM A"]
    MQ --> B["Worker JVM B"]
    A --> DB[("PostgreSQL test DB<br/>ledger + effect")]
    B --> DB
    A --> RR[("Reply destination")]
    B --> RR
    RR --> M["Manager / reply aggregator"]
    DB --> V["Reconciliation assertions"]
    M --> V
    T --> V
```

For Spring Batch 5.x and compatible Spring Integration versions, consider:

- **JMS (e.g., ActiveMQ/Artemis)**: test listener transactions/acknowledgments, reply destinations, redelivery policies, and DLQs.
- **AMQP (e.g., RabbitMQ)**: test consumer ACK/nack/requeue, prefetch, listener concurrency, dead-letter routing, and reply correlation.
- **Kafka**: test offset commits, retry topics/DLQs if used, consumer group rebalances, and JDBC transaction interactions.

**There is no single universal ACK configuration.** Depending on provider, listener container, transaction manager, and middleware, exceptions may requeue, route to DLQ, get swallowed by error handlers, or even ACK per policy. Record **actual configuration and observed behavior** rather than guessing from annotation names.

### 13.2. Example Testcontainers harness

A JUnit 5 / Spring Boot 3.x environment can spin up PostgreSQL and RabbitMQ like this:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(properties = "spring.batch.job.enabled=false")
class BrokerRedeliveryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void destinations(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
        props.add("spring.rabbitmq.host", rabbit::getHost);
        props.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        props.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        props.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Test
    void duplicateDeliveryAcrossBrokerMustNotDuplicateEffects() {
        // A complete test needs to:
        // 1. initialize dedicated schema and fixtures;
        // 2. wire real queue + producer/consumer;
        // 3. send logical request;
        // 4. inject failure after business COMMIT, before ACK;
        // 5. wait for bounded broker redelivery per policy;
        // 6. assert ledger, balance, reply correlation, and DLQ.
    }
}
```

This is an **environment integration skeleton**, not a completed redelivery proof: implement the `@Test` body for your real flow and broker. Testcontainers and Spring Boot APIs vary by dependency version; in plain Spring Framework without Boot, configure `DataSource` and broker properties analogously.

### 13.3. Conditions to configure and document

| Category | Test condition to verify |
| --- | --- |
| Message durability | Are queues/topics durable and messages persistent? |
| Ack mode | Auto, manual, client-transacted, or offset commit per framework? |
| Listener transaction | Does broker receive share a transaction with business DB (e.g., XA)? |
| Prefetch/concurrency | Can consumers receive multiple concurrent requests? |
| Requeue/retry | Do exceptions requeue or route to DLQ? What is max retry count? |
| Dead-letter | Destination, TTL, routing key, and DLQ inspection access |
| Reply correlation | Which headers/sequences survive the adapter? |
| Visibility/timeout | How long does the manager wait and how does it handle duplicate requests? |
| Process lifecycle | Can the test kill the **exact worker JVM**, not just interrupt a thread? |
| Data persistence | Do DB volumes/schemas survive worker restarts? |

### 13.4. Two ways to induce duplicate delivery

**Approach A — send two identical logical messages:** producer sends the same `businessEffectKey` in two messages with different `messageId`s. This tests **application-level deduplication** cleanly and deterministically, yet **does not test consumer-crash redelivery**.

**Approach B — force real broker redelivery:** consumer receives the message, commits the business DB, and fails to ACK; the broker redelivers per policy. This tests **transport-level redelivery**. Verify delivery headers, broker metrics, or consumer logs to confirm real redelivery happened.

Use **both**. Approach A catches bad keys; Approach B catches ACK bugs, transaction boundaries, listener error handlers, DLQs, and timing issues.

### 13.5. Illustrative consumer failing after DB commit

The following Java snippet represents a **domain message-receiving adapter**, not Spring Batch's remote chunking builder. It uses a test-only hook to fail after `effects.apply`:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaymentRequestConsumer {
    private final PaymentEffectService effects;
    private final AtomicBoolean failFirstDelivery = new AtomicBoolean(true);

    PaymentRequestConsumer(PaymentEffectService effects) {
        this.effects = effects;
    }

    @RabbitListener(queues = "batch.test.payments")
    void receive(PaymentEvent event) {
        effects.apply(event, FailurePoint.NONE);
        // Service method already COMMITTED the JDBC transaction before returning.

        if (failFirstDelivery.compareAndSet(true, false)) {
            throw new SimulatedWorkerCrash(
                "simulate failure after DB commit before normal ACK");
        }
        // Container sees normal return; ACKs per listener configuration.
    }
}
```

**Caution:** This example **does not kill the process**; it throws an exception after service commit. Whether the broker requeues depends on listener settings; defaults change across Boot/AMQP versions, retry advices, and error handlers. Never throw a mock exception and claim you tested `SIGKILL`. Furthermore, `AtomicBoolean` here serves a single isolated test, **not production distributed deduplication**; multi-consumer tests need a test controller coordinating hooks per message/attempt.

To confirm redelivery:

1. Configure bounded listener retries/requeueing for the test.
2. Send one `PaymentEvent` with a stable business effect key.
3. Wait for the first consumer commit; confirm the ledger/effect exists.
4. Confirm broker redelivery (delivery count/logs or consumer invocation counter).
5. Confirm the subsequent consumer call receives `ALREADY_APPLIED` and balance stays unchanged.
6. Confirm the message eventually ACKs or moves to DLQ cleanly without infinite looping.

### 13.6. Testing DLQ is not the same as testing business correctness

Routing a poison message to a DLQ is **transport-level fault isolation**, not necessarily business success. If a message already wrote partial data before hitting the DLQ, replaying from the DLQ can cause duplicates. Verify:

- DLQ captures enough source/correlation metadata without leaking PII/secrets.
- Replays preserve the **logical effect key** rather than minting a new one from a new message ID.
- DLQ replays pass through identical idempotency validation.
- Poison messages hit bounded retries and trigger alerts without backing up the main queue.
- Operators replay only after root causes (schema, auth, DB outage...) are resolved.

## 14. Testing real process crashes, not just simulated exceptions

To observe what truly happens when a process vanishes mid-I/O, run **at least two separate worker JVMs** in your integration environment rather than threads inside one JVM.

### 14.1. Suggested orchestration

```text
Test controller JVM
   |
   +-- manager JVM (Spring Batch / Spring Integration)
   +-- worker-A JVM
   +-- worker-B JVM
   +-- real broker
   +-- PostgreSQL test DB (persistent across worker restart)

Test controller:
   dispatch -> await durable checkpoint/commit marker
   -> kill worker-A process
   -> restart/wake worker-B
   -> let broker redeliver or run documented recovery path
   -> reconcile JobRepository + ledger + business output
```

In Linux containers, stop the worker **ungracefully** to simulate `SIGKILL`. On Windows process supervisors or Testcontainers, perform the equivalent hard kill on the worker JVM. **Never shut down production pipelines**; run all fault injection against isolated test resources.

### 14.2. Four test-controller checkpoints

Record these timestamps/events:

- `T1: REQUEST_DELIVERED` — broker delivered message to worker.
- `T2: BUSINESS_COMMITTED` — observed durably in DB/ledger, not just logs.
- `T3: ACK_RECORDED` — broker confirmed consumer ACK/offset per policy.
- `T4: REPLY_ACCEPTED` — manager recorded response for that logical work.

Inject crashes across these windows:

| Window | Example | What to verify |
| --- | --- | --- |
| Before T1 | Kill worker before receipt | Message remains queued / recoverable |
| T1 → T2 | Kill mid-transaction | Rollback/partial commit obeys contract |
| **T2 → T3** | Kill after DB commit before ACK | Broker redelivery **never doubles effects** |
| T3 → T4 | ACKed, reply lost | Manager never misstates progress; recovery path works |
| After T4 | Duplicate reply reaches manager | Idempotent aggregation |

Not every broker shares identical ACK/REPLY paths. Kafka commits offsets; remote chunking managers await `ChunkResponse`; remote partitioning handlers may inspect repositories and replies. **Define T3/T4 per your actual protocol** rather than forcing every system onto one assumed API.

### 14.3. Keep tests deterministic; avoid arbitrary sleeps

Never write:

```java
Thread.sleep(1000);
killWorker();
```

assuming the worker already committed. On busy CI machines or slow DBs, one second can land anywhere. Instead:

- Poll for a **durable commit marker** written inside the same transaction as ledger/effects, or query DB committed state.
- Use bounded test-only hooks/barriers **outside** business transactions.
- Wait for broker redelivery using condition polling with deadlines, never indefinitely.
- Log timestamps and correlations so failures are reproducible.
- For timing-sensitive races, run multiple iterations/seeds asserting invariants rather than forcing a single scheduler order.

### 14.4. Verify the old worker actually stopped

Merely severing worker-A's link to the manager or heartbeat store lets A keep writing to the DB. That tests a **network partition / zombie worker**, **not a process crash**. Both tests are essential under distinct names:

- **Crash test:** process-A terminates; verify container/process exit.
- **Network partition test:** A keeps running with a severed network link; requires fencing/sink guards.

During failover tests, never manually set `BATCH_STEP_EXECUTION.STATUS='FAILED'` or tweak `VERSION` via SQL to force restarts. `JobRepository` owns lifecycle and optimistic locking; a job may remain `STARTED` after `SIGKILL`. Use your version's supported recovery procedure and confirm no old owner remains before restarting.

## 15. Scenarios that produce misleading green tests

| "Green" test that falls short | Why it fails to prove correctness | Additional test needed |
| --- | --- | --- |
| Sending the same request twice **sequentially** | No transaction contention | Two concurrent consumers, real DB unique key |
| Checking only that one row exists | One balance row can be credited twice | Assert balances, sums, and effect checksums |
| Mocking `JdbcTemplate` to return update count 0 | Misses DB unique locks and rollbacks | PostgreSQL integration test |
| Throwing inside writer before commit | Does not simulate "committed, lost ACK" | Post-commit hook + broker redelivery |
| Testing producer sending two messages | Does not prove broker redelivers | Kill worker / drop ACK per ack mode |
| Using H2 instead of PostgreSQL | Conflict/isolation/locking semantics differ | Test on actual target DB engine |
| Stopping worker gracefully | Listeners clean up neatly | Test `SIGKILL` / hard process crash |
| Checking only `JobExecution.COMPLETED` | Items may be skipped, filtered, double-counted, or missing | Reconcile input keys and business effects |
| Treating `WRITE_COUNT` as unique business rows | Replays/skips and manager aggregation diverge | Query ledger + business output set |
| Returning success on same key, different payload | Masks conflicts | Assert hash mismatches fail |
| Deduplicating by `StepExecutionId` | Restarts mint new IDs, leaking duplicates | Replay same logical key across new `JobExecution` |
| Deduplicating whole chunks by `partitionKey` | Incomplete partitions leave partial commits | Test crashes mid-chunks |
| Ledger exists while two workers write same file | DB dedup does not guard file writers | Isolated staging + publish fencing |
| Letting B run on lease expiry with A "suspect" | A can still write side effects | Network partition + fenced sink test |
| Running once on a laptop | Races are probabilistic | CI stress/soak runs with multiple seeds |

## 16. What should test reports output?

A good report separates **delivery**, **execution**, and **business effects**, for example:

```text
Test ID: D05-after-commit-before-ack
Run ID: unique-test-20261126-001
Dataset: snapshot-test-v1
Logical request: event-007, APPLY_PAYMENT_V1

Producer sends:              1
Broker deliveries observed:  2
Handler invocations:         2
Ledger rows for effect key:  1
Committed balance delta:     125.00
Expected balance delta:      125.00
Payload conflicts:           0
Duplicate effects:           0
Completion logical results:  1
Outcome: PASS
```

Values are **illustrative**. Some brokers do not expose exact per-message delivery counts or apps cannot observe every attempt; mark unknown fields `UNKNOWN` instead of guessing. However, any test claiming **real redelivery testing** must show concrete proof that consumers received the request multiple times.

### 16.1. Reconciliation SQL

Count ledger rows for a dataset/operation:

```sql
SELECT
    dataset_version, operation,
    COUNT(*) AS committed_effect_keys
FROM test_effect_ledger
WHERE dataset_version = :datasetVersion
GROUP BY dataset_version, operation;
```

Inspect final balances:

```sql
SELECT account_id, balance
FROM test_account_balance
ORDER BY account_id;
```

Detect the same source event routed to multiple partitions (monitoring data stored separately):

```sql
-- If a dedicated test audit table exists:
SELECT dataset_version, event_id,
       COUNT(DISTINCT partition_key) AS partition_count
FROM test_delivery_audit
WHERE dataset_version = :datasetVersion
GROUP BY dataset_version, event_id
HAVING COUNT(DISTINCT partition_key) > 1;
```

`test_delivery_audit` is a **suggested test-harness table**, absent from Section 6's DDL and not part of Spring Batch's schema. Without it, reconcile assignments via structured logs/traces or fixture manifests.

**Never query only for "duplicate key rows"** on the ledger: the primary key already blocks duplicate rows while another code path might still mis-update balances. Always reconcile **business totals** against independent source inputs.

### 16.2. Key metrics

| Group | Metric | What it detects |
| --- | --- | --- |
| Transport | Redelivery/ACK failures, queue age, DLQ | How heavily the broker is redelivering |
| Handler | Invocation counts, processing latency, failures | Retry storms or poison requests |
| Ledger | `APPLIED`/`ALREADY_APPLIED` counts, payload conflicts | Whether duplicate effects are blocked |
| Ownership | Duplicate claims, failed lease renewals, stale token rejects | Zombie workers and partition races |
| Repository | `JobExecution`/`StepExecution` status/counters | Checkpoints and Batch lifecycle |
| Database | Unique index waits, deadlocks, P95/P99 commit latency | Whether idempotency creates bottlenecks |
| Business | Balance deltas, unique IDs, reconciliation checksums | Correctness vs. missing/duplicate effects |
| Recovery | Time-to-detect, time-to-replay, time-to-complete | Whether recovery meets SLAs |

Never attach high-cardinality `eventId`, `partitionKey`, or `messageId` values directly as Prometheus labels. Put them in access-controlled structured logs/traces with retention, keeping metric labels bounded to operation, result, pool, and exception class.

## 17. Performance under heavy duplicate testing

Run correctness tests first; then measure **idempotency overhead** as load scales.

### 17.1. Three load profiles to separate

| Workload | Characteristic | Why it matters |
| --- | --- | --- |
| **Normal** | Nearly every effect key arrives for the first time | Measures ledger insert + business write cost |
| **Replay-heavy** | 20–80% of requests already in ledger | Measures unique lookup, DB waits, correlation cost |
| **Conflict-heavy** | Same keys arrive with differing payloads | Exercises failure/alert paths and data-integrity safety |

Replay-heavy runs can be faster when business writes are skipped, **or slower** if many workers contend on hot keys, unique indexes, or transaction locks. Never guess solely from duplicate percentage.

### 17.2. Benchmark matrix

| Test | Worker concurrency | Chunk size | Duplicate rate | Objective |
| --- | ---: | ---: | ---: | --- |
| P1 | 1 | 100 | 0% | Baseline correctness/latency |
| P2 | 4 | 100 | 0% | Scalability with disjoint keys |
| P3 | 8 | 250 | 5% | Normal retry load |
| P4 | 8 | 250 | 50% | Ledger contention / replay-heavy |
| P5 | 16 | 500 | 5% | DB connection / WAL saturation |
| P6 | 16 | 250 | 100% on 1 hot key | Worst-case hot-key locking |
| P7 | 8 | 250 | 5% with 2% payload conflicts | Fail/alert behavior |

Measure `items/s`, `business effects/s`, median/P95/P99 commit latency, pending connections, lock waits, broker queue age, redelivery counts, and **incorrect business effects**. High throughput with dropped or duplicated data is a **FAIL**, never a successful optimization.

### 17.3. Partition-level vs. item-level trade-offs

With 1 million items at chunk size 500, one partition processes roughly 2,000 data chunks (excluding skips/filters/EOF/retries). If a crash hits after 1,500 chunks:

- Valid checkpoints help read/write only the remainder.
- If checkpoints lag behind, the ledger **blocks duplicate effects** on already-committed items.
- If a partition `DONE` flag was written early, 500 unprocessed chunks risk being **dropped**.
- If the manager counts requests/replies instead of business effects, totals can be wrong even when the broker works fine.

You cannot replace Spring Batch's entire restart mechanism with a single `partitionDone=true` key.

## 18. Diagnostic workflow when duplicate-delivery tests fail

```mermaid
flowchart TD
    E["Duplicate-delivery test FAIL"] --> Q{"Primary symptom?"}
    Q -->|"Effect duplicated"| D["Inspect business key,<br/>dedup atomicity, side effects"]
    Q -->|"Effect missing"| L["Inspect early ACK,<br/>orphaned ledger, wrong checkpoint"]
    Q -->|"Manager never finishes"| R["Inspect reply correlation,<br/>timeouts, DLQ, stuck StepExecution"]
    Q -->|"Two owners write concurrently"| O["Inspect leases/fencing,<br/>stale worker and generation"]
    Q -->|"Does not redeliver as expected"| B["Inspect broker ACK/retries,<br/>listener error handler"]
    D --> V["Reconcile source, ledger,<br/>business DB, and traces"]
    L --> V
    R --> V
    O --> V
    B --> V
    V --> FIX["Fix the right layer,<br/>repeat fault injection + reconciliation"]
```

### 18.1. If a business effect was duplicated

1. Inspect the exact effect keys used by both attempts. Were they identical?
2. Check whether keys accidentally included `attemptId`, `JobExecutionId`, or a mis-scoped partition key.
3. Verify the target DB enforces the unique constraint rather than relying on an `exists()` check before insert.
4. Confirm ledger + business write share one transaction with no ledger-bypassing code paths.
5. For HTTP/file/Kafka side effects, verify the sink enforces contract-level idempotency or fencing.
6. Compare payload hashes and operation versions to catch same-key differing-meaning payloads.

### 18.2. If data is missing

1. Was ACK/offset committed **before** the business transaction?
2. Did the ledger commit in a separate transaction while the effect failed?
3. Was the partition marked `COMPLETED` before all chunks finished?
4. Did the reader checkpoint jump past uncommitted records?
5. Did identifying `JobParameters`, manifests, or source versions shift across restart?
6. Were filters/skips enabled unintentionally, or did poison messages land in a DLQ unreconciled?

### 18.3. If redelivery fails to reproduce

1. Did the test **send two messages** or force the **broker itself to redeliver**?
2. What are the listener's ACK mode and transaction/requeue policies?
3. Was the exception thrown before or after business commit? Did global XA transactions change behavior?
4. Did retry advice swallow the exception, move to DLQ, or ACK instead of requeueing?
5. Did the broker deliver to a second consumer while the test watched only one?
6. Did connection caching or prefetch delay test observation?

Whenever real redelivery cannot be observed, mark the test **INCONCLUSIVE** instead of PASS.

### 18.4. If tests fail only under concurrency

1. Measure connection pools and DB unique-key lock waits; distinguish timeouts from duplicate effects.
2. Check whether threads share mutable readers, writers, or `ExecutionContext`s; `@StepScope` is not thread scope.
3. Check whether a test fixture resets/truncates tables while another worker is still running.
4. Check whether effect keys collide due to nondeterministic canonicalization.
5. Verify listeners/aggregators do not use non-thread-safe maps or counters.
6. Re-run across varied worker counts and data distributions with full correlation logs for reproducibility.

## 19. Pre-deployment acceptance checklist

| Area | Minimum requirement |
| --- | --- |
| Identity | Logical partition/chunk keys and business effect keys defined stably |
| Input | Snapshots/manifests and identifying job params remain unchanged on restart |
| Transactions | Ledger and business DB writes are atomic wherever possible |
| Conflicts | Same key, differing payload **fails explicitly** |
| Concurrency | Two transactions racing on one key never double-apply |
| Restarts | Mid-chunk crashes followed by restarts lose/duplicate zero outputs |
| Broker | Observed **real redelivery**, not merely producer resends |
| Replies | Duplicate/stale replies handled by correlation/attempt |
| Ownership | Leases never mistaken for fencing; sinks reject stale owners under auto-failover |
| External effects | HTTP/messaging/files enforce dedicated idempotency contracts |
| Poison | Bounded retries, DLQ/quarantine, and controlled replays |
| Observability | Metrics, correlation logs, business reconciliation, and runbooks in place |
| Performance | Ledger/lock overhead benchmarked under realistic load, not functional tests alone |

### Example release criterion

Require running suite **D01–D16** in CI/integration environments, including at least one `T2→T3` process crash run and one network-partition/zombie-worker run. Outcomes must show zero missing or duplicated business effects, zero swallowed key/payload conflicts, and alerts/quarantine for every unrecoverable state. This is an **example team release criterion**, not a mandatory Spring Batch standard.

## 20. Capstone practice exercise

**Context:** A system processes 3 million invoice events nightly. The manager splits work into 24 partitions; workers use chunk size 250, write to PostgreSQL, and publish notifications via a message broker. Four worker JVMs run against an at-least-once broker. Requirements: never re-apply payment effects, lose zero invoices, and recover cleanly after JVM crashes.

1. **Design identities:** define `datasetVersion`, `partitionKey`, `attemptGeneration`, and `effectKey`. Explain why they are not interchangeable.
2. **Prepare fixture:** snapshot the first 1,000 events across shared accounts with distinct event IDs and a known total amount.
3. **Ensure transactions:** implement ledger and business updates in one PostgreSQL transaction with a unique key on `datasetVersion + eventId + operation`.
4. **Unit test:** verify canonical payload hashes are deterministic and distinguish differing payloads.
5. **DB test:** invoke the same event twice sequentially; assert balance increases once.
6. **Rollback test:** inject exceptions after ledger insert and after business update; assert both roll back cleanly.
7. **Concurrency test:** race two connections/transactions inserting the same key concurrently; assert one `APPLIED` and one `ALREADY_APPLIED`.
8. **Cross-partition test:** send the same event from two different partitions; assert the business ledger key ignores partition boundaries.
9. **Conflict test:** reuse `eventId` with a different amount; assert failure and unchanged balance.
10. **Chunk test:** commit three chunks, fail the fourth, restart the same `JobInstance`, and verify completeness without duplicates.
11. **Broker test:** send the same logical request in two transport messages with different IDs; verify two deliveries yield one effect.
12. **Real redelivery:** kill a worker after business commit before ACK/reply; observe broker redelivery and reconcile.
13. **Manager crash:** kill the manager JVM while remote workers remain active; verify a restarted manager does not double-assign owned partitions.
14. **Zombie test:** sever Worker A's heartbeat/lease network while keeping its DB path open; if B claims, verify sink fencing rejects stale A or auto-reassignment is disabled.
15. **Reply test:** send duplicate replies and stale-attempt replies; assert the aggregator never publishes twice.
16. **External notifications:** combine an outbox with consumer idempotency to prove restarts do not emit duplicate notification side effects.
17. **Poison/DLQ:** feed malformed schemas; verify bounded retries, full auditing, and stable effect keys on replay.
18. **Benchmark:** test 4/8/16 workers at 0/5/50% duplicate rates; measure throughput, P99 latency, deadlocks, and DB lock waits.
19. **Reconcile:** compare source event ID sets, unique ledger keys, balance totals, and notification outcomes.
20. **Runbook:** write procedures for redelivery storms, lost ACKs, stuck `StepExecution.STARTED`, payload conflicts, and insufficient fencing.

### Self-check questions

1. How does duplicate delivery differ from a duplicate business effect?
2. Why does a test calling a processor twice fail to prove broker redelivery safety?
3. How do you test the **DB committed, ACK unsent** scenario?
4. Why does checking that only one account row exists fail to prove the balance was not credited twice?
5. What transactional relationship must hold between the idempotency ledger and business writes?
6. What happens if the ledger commits before the business effect is written?
7. What outcome must occur when the same effect key arrives with a differing payload?
8. Why should `partitionKey` stay out of the unique key for a partition-independent business effect?
9. Why do concurrency tests require two real DB transactions/connections?
10. In remote partitioning, does redelivering the same `StepExecutionRequest` automatically create a new Batch restart?
11. In remote chunking, why is a `ChunkRequest` not its own `StepExecution`?
12. How do late replies from an old worker affect the manager?
13. Why is a stale heartbeat insufficient to transfer ownership safely?
14. Where must fencing tokens be checked to genuinely stop zombie workers?
15. Why must you never add manager `READ_COUNT` to all worker and historical attempt counts?
16. Which assertion is missing from a test that checks only "no duplicate rows"?
17. How do you distinguish pre-commit failures from post-commit failures?
18. Why must tests verify both **no duplicates** and **no missing effects**?
19. When a broker fails to redeliver as expected, which settings should you inspect?
20. How do you measure deduplication performance overhead while keeping correctness mandatory?

## 21. References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 — Spring Batch Test](https://docs.spring.io/spring-batch/reference/5.2/testing.html).
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).
- [Spring Integration — AMQP Support](https://docs.spring.io/spring-integration/reference/amqp.html).
- [Spring AMQP — Listener Container and Acknowledgment](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html).
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).
- [Testcontainers — Java](https://java.testcontainers.org/).

> **Takeaway:** Duplicate-delivery testing must prove **the same logical request can arrive multiple times while business effects remain accurate and complete**. Test keys/logic with JUnit, transactions/unique constraints with real PostgreSQL, checkpoints/restarts with Spring Batch, ACKs/redeliveries with a real broker, and crashes/fencing across multiple JVMs. Testing post-commit before ACK/reply, two concurrent owners, same-key/differing-payload conflicts, and full dataset reconciliation is mandatory for high-risk workloads. **Success does not mean every handler ran once—it means zero missing effects, zero duplicates, and fully explainable final outcomes.**
