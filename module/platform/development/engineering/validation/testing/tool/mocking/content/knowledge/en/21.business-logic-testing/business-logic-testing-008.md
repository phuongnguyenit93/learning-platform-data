# Testing Idempotency with Stateful Fakes or Appropriate Interactions

## Learning Objectives

In real applications, a request can be sent **multiple times**: a user clicks a button twice, an HTTP client retries on timeout, or a message broker redelivers an unacknowledged message. For operations like debiting funds, creating orders, or issuing invoices, re-executing an already processed request can cause severe side effects.

In the **Business Logic Testing** chapter of the test doubles and Mockito practice module, this lesson focuses on **idempotency**. You will:

- Express the contract precisely: repeating the **same request / same key** creates no extra side effects, while new requests are still processed.
- Distinguish **mocks** that merely return stubbed responses from **stateful fakes** that simulate part of persistence or balance behavior.
- Write JUnit 5 tests combining a fake repository, Mockito mocks for gateways, and `verify(..., times(1))` at side-effecting boundaries.
- Verify returned results, state after multiple calls, arguments, and **how many times** business execution occurred.
- Catch bugs when an idempotency key is reused with a **different payload**, or when two distinct keys are mistakenly conflated.
- Understand why sequential tests with fakes/mocks **do not prove** concurrency safety, storage durability, transactions, crash recovery, or external service side effects.
- Avoid over-verification that breaks tests during refactoring without changing the business contract.

## 1. What Does "Idempotent" Mean?

An operation is *idempotent* within a defined scope if repeating the same request makes no further change to business state after the first successful execution.

Example: an API deducting 20,000 VND with `requestKey="REQ-7"`.

| Call | Key | Payload | Expected behavior |
|---|---|---|---|
| First call | `REQ-7` | Debit 20,000 from `ACC-1` | Execute debit once, save result |
| Replay | `REQ-7` | Same account, same amount | Return saved result; **do not debit a second time** |
| Same key, different payload | `REQ-7` | Debit 30,000 from `ACC-1` | Reject conflict, do not debit again |
| New request | `REQ-8` | Debit 20,000 from `ACC-1` | Process once independently |

The definition should be strict enough without being rigid: idempotency primarily concerns **business effects**, not requiring every byte of an HTTP response or observed timestamp to be identical. In this example, the application's contract also requires **returning the stored receipt** for the same key and payload; that is a concrete rule we will test.

### Distinguishing closely related concepts

- **Retry** is the *act of trying again*. Retrying does not itself guarantee safety; it is only safe when the operation is designed to be idempotent or has corresponding duplicate controls.
- **Exactly once** system-wide is a strong claim, especially with networks, databases, and message brokers. Unit tests cannot prove it with `verify(times(1))` alone.
- **At-least-once delivery** may deliver the same message multiple times; consumers must guard against duplicate side effects using an appropriate key.
- **Deduplication** by key is often an implementation technique for idempotency, yet must account for key scope, payload matching, retention lifecycle, and concurrent contention.

> Checking "call twice and assert equal results" is **not enough**. A service could debit twice yet still return `"OK"` both times. Tests must observe whether **the underlying side effect actually occurred once**.

## 2. Choosing Test Doubles by Behavior to Observe

In Mockito, test doubles serve different purposes:

| Test double | Characteristic | Value when testing idempotency |
|---|---|---|
| **Mock** | Records calls; can be stubbed with `when(...)` | `verify(gateway, times(1)).debit(...)` catches duplicate debit commands |
| **Stub** | Supplies a predetermined response | Returns transaction ID; **does not count side effects by itself** |
| **Stateful fake** | Simplified implementation that stores data/mutates state | Checks balances, record counts, and remembered outcomes across calls |
| **Spy** | Wraps a real object, calling real logic by default | Use only when needed; risks running real I/O or real side effects |

For a service using a repository to store outcomes by key:

- **Fake repository** lets tests observe how many results were written after multiple calls.
- **Mock gateway** lets tests verify exactly how many debit commands were requested and with which arguments.
- **Mock publisher** lets tests catch duplicate event emissions on request replay.

Do not turn every dependency into a fake: a fake for a complex system can accidentally reimplement production logic. Conversely, do not mock everything just to write `thenReturn(...)`; when you need to observe **state across multiple calls**, a simple fake usually states the contract more clearly.

## 3. SUT Design: Saving Receipts by Idempotency Key

The example below uses Java 17+, immutable `record` types, and three interfaces to isolate external systems. This is a simplified model for testing **sequential requests**, not a complete design for concurrency or crash recovery.

```java
record DebitRequest(String requestKey, String accountId, long cents) {}

record DebitReceipt(
    String requestKey, String accountId, long cents, String transactionId
) {}

interface LedgerGateway {
    // The key is forwarded so the real gateway can enforce
    // idempotency policies at its own boundary.
    String debit(String requestKey, String accountId, long cents);
}

interface ReceiptRepository {
    java.util.Optional<DebitReceipt> findByKey(String key);
    void save(DebitReceipt receipt);
}

interface DebitEventPublisher {
    void publish(DebitReceipt receipt);
}
```

The service follows the rule: **check the key first, perform the side effect only when no result exists, then save the receipt for replay**.

```java
import java.util.Objects;
import java.util.Optional;

final class DebitService {
    private final LedgerGateway ledger;
    private final ReceiptRepository receipts;
    private final DebitEventPublisher events;

    DebitService(
            LedgerGateway ledger,
            ReceiptRepository receipts,
            DebitEventPublisher events) {
        this.ledger = Objects.requireNonNull(ledger);
        this.receipts = Objects.requireNonNull(receipts);
        this.events = Objects.requireNonNull(events);
    }

    DebitReceipt debit(DebitRequest request) {
        if (request == null
                || request.requestKey() == null
                || request.requestKey().isBlank()
                || request.accountId() == null
                || request.accountId().isBlank()
                || request.cents() <= 0) {
            throw new IllegalArgumentException("Invalid debit request");
        }

        Optional<DebitReceipt> previous =
            receipts.findByKey(request.requestKey());

        if (previous.isPresent()) {
            DebitReceipt stored = previous.get();
            if (!stored.accountId().equals(request.accountId())
                    || stored.cents() != request.cents()) {
                throw new IllegalArgumentException(
                    "Idempotency key reused with different payload"
                );
            }
            return stored;
        }

        String transactionId = ledger.debit(
            request.requestKey(), request.accountId(), request.cents()
        );
        DebitReceipt result = new DebitReceipt(
            request.requestKey(),
            request.accountId(),
            request.cents(),
            transactionId
        );

        receipts.save(result);
        events.publish(result);
        return result;
    }
}
```

Look at the business decision point: if `findByKey` returns a matching receipt, the service **returns immediately** without calling `ledger.debit`, saving a new record, or publishing the event again. If the payload differs while reusing the key, it throws an error rather than silently returning an unrelated receipt.

**Intentionally accepted limitation:** this "read first → call gateway → save" algorithm is not safe against two **concurrent** requests or a crash after the gateway succeeded yet before the receipt was saved. Those scenarios require infrastructure design and separate integration tests later.

## 4. Stateful Fake Repository: One Record per Key

A simple fake uses a `HashMap` to store receipts by `requestKey`. It provides real in-memory behavior rather than returning a fixed list of stubbed values.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryReceiptRepository implements ReceiptRepository {
    private final Map<String, DebitReceipt> byKey = new HashMap<>();

    @Override
    public Optional<DebitReceipt> findByKey(String key) {
        return Optional.ofNullable(byKey.get(key));
    }

    @Override
    public void save(DebitReceipt receipt) {
        DebitReceipt previous =
            byKey.putIfAbsent(receipt.requestKey(), receipt);
        if (previous != null) {
            throw new IllegalStateException(
                "Receipt already exists for this key"
            );
        }
    }

    // Observation method for tests, not part of the production port.
    int recordCount() {
        return byKey.size();
    }
}
```

Key traits of this fake:

- `save` mutates the map; `findByKey` returns data **saved by an earlier call**.
- `putIfAbsent` refuses to silently overwrite an existing receipt; tests can detect duplicate saves in a single-threaded call sequence.
- `recordCount()` tells tests whether an extra record was actually created.
- Each test should instantiate **a fresh fake**, preventing leftover data from earlier tests.
- This `HashMap` and `findByKey`/`save` flow **is not thread-safe**. Do not use it to draw conclusions about database transactions or unique constraints.

This is a **fake**, not a mock: it holds state and part of real storage logic. Nor is it a database integration test: there are no transactions, commits, locks, I/O, or durable storage across process restarts.

## 5. Primary Test: Same Key and Payload Are Not Debited Twice

Combine the **fake repository** with two **Mockito mocks** at side-effecting boundaries. `DebitService` remains the real object.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DebitServiceIdempotencyTest {
    @Mock LedgerGateway ledger;
    @Mock DebitEventPublisher events;

    private InMemoryReceiptRepository receipts;
    private DebitService service;

    @BeforeEach
    void setUp() {
        receipts = new InMemoryReceiptRepository();
        service = new DebitService(ledger, receipts, events);
    }

    @Test
    void repeatsSameRequestWithoutRepeatingSideEffects() {
        // Given: a transaction accepted by the mocked gateway.
        when(ledger.debit("REQ-7", "ACC-1", 20_000L))
            .thenReturn("TX-91");
        DebitRequest request =
            new DebitRequest("REQ-7", "ACC-1", 20_000L);

        // When: the same request is sent first and then replayed.
        DebitReceipt first = service.debit(request);
        DebitReceipt replay = service.debit(request);

        // Then: the business outcome remains consistent.
        DebitReceipt expected =
            new DebitReceipt("REQ-7", "ACC-1", 20_000L, "TX-91");
        assertEquals(expected, first);
        assertEquals(expected, replay);

        // Then: the fake retains only one receipt for that key.
        assertEquals(1, receipts.recordCount());
        assertEquals(expected, receipts.findByKey("REQ-7").orElseThrow());

        // Then: gateway and event publisher each receive only one call.
        verify(ledger, times(1))
            .debit("REQ-7", "ACC-1", 20_000L);
        verify(events, times(1)).publish(expected);

        // No other side-effecting calls allowed, even with different args.
        verifyNoMoreInteractions(ledger, events);
    }
}
```

**Why is this test stronger than checking two equal results?**

1. `assertEquals(expected, replay)` protects the returned value on replay.
2. `recordCount()==1` protects the fake's **per-key storage**.
3. `verify(ledger, times(1))` protects the number of side-effecting commands sent to the gateway.
4. `verify(events, times(1))` protects against duplicate event emissions on the success branch.

`times(1)` is equivalent to `verify(ledger)`'s default mode; writing it explicitly emphasizes that **call count is part of the contract**, not an implementation detail. `times(1)` only counts calls **matching the verify expression**; because this problem forbids any additional debit/publish calls on these two ports, `verifyNoMoreInteractions(ledger, events)` is used **intentionally** to catch calls with different arguments too. In many other tests, counting or forbidding every internal interaction is unnecessary.

Note: `times(1)` on a mock only counts **matching calls on the test mock**; it does not prove a real gateway debits exactly once across networks, retries, and crashes.

## 6. Negative Scenarios and Key-Separation Scenarios

Testing only "twice with the same key" is incomplete. A buggy implementation might always return the first receipt even for a new key, or allow changing the amount on an old key. Test both **payload conflicts** and **distinct keys**.

### 6.1. Same key with different payload must be rejected

Place this test inside `DebitServiceIdempotencyTest` from Section 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void rejectsKeyReusedForDifferentAmount() {
    when(ledger.debit("REQ-7", "ACC-1", 20_000L))
        .thenReturn("TX-91");

    DebitReceipt first = service.debit(
        new DebitRequest("REQ-7", "ACC-1", 20_000L)
    );

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.debit(
            new DebitRequest("REQ-7", "ACC-1", 30_000L)
        )
    );

    assertEquals(
        "Idempotency key reused with different payload",
        error.getMessage()
    );
    assertEquals(1, receipts.recordCount());
    assertEquals(first, receipts.findByKey("REQ-7").orElseThrow());
    verify(ledger).debit("REQ-7", "ACC-1", 20_000L);
    verify(events).publish(first);
}
```

This is an **additional test method** requiring the fields and extension from Section 5's class. To test account conflicts, add a case with the same `requestKey` and a different `accountId`. Real-world idempotency keys should also be **scoped by customer/tenant and operation type** to avoid accidentally merging requests from different principals.

### 6.2. Different keys must be processed independently

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void processesDifferentKeysIndependently() {
    when(ledger.debit("REQ-7", "ACC-1", 20_000L))
        .thenReturn("TX-91");
    when(ledger.debit("REQ-8", "ACC-1", 20_000L))
        .thenReturn("TX-92");

    DebitReceipt first = service.debit(
        new DebitRequest("REQ-7", "ACC-1", 20_000L)
    );
    DebitReceipt second = service.debit(
        new DebitRequest("REQ-8", "ACC-1", 20_000L)
    );

    assertNotEquals(first.transactionId(), second.transactionId());
    assertEquals(2, receipts.recordCount());
    verify(ledger).debit("REQ-7", "ACC-1", 20_000L);
    verify(ledger).debit("REQ-8", "ACC-1", 20_000L);
    verify(events).publish(first);
    verify(events).publish(second);
}
```

If a buggy service hardcodes one key when querying the repository, this test catches it because `REQ-8` lacks its own receipt, gets the wrong transaction ID, or fails to trigger the second gateway call.

### 6.3. Invalid input must produce zero side effects

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void rejectsInvalidRequestWithoutEffects() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.debit(new DebitRequest("REQ-7", "ACC-1", 0L))
    );

    assertEquals(0, receipts.recordCount());
    verifyNoInteractions(ledger, events);
}
```

Do not stub the gateway in the validation test: if placed in `@BeforeEach`, this test does not use it and `STRICT_STUBS` can raise `UnnecessaryStubbingException`. Shared setup should create objects/fixtures; scenario-specific stubbings belong inside each test.

## 7. A Stateful Fake Can Also Catch Double Balance Deduction

`InMemoryReceiptRepository` observes **outcomes per key**, while `verify(ledger, times(1))` checks how many commands went to the gateway. When you want to observe **actual balance changes within in-memory scope**, you can also write a fake for `LedgerGateway`:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryLedgerGateway implements LedgerGateway {
    private final Map<String, Long> balances = new HashMap<>();
    private int debitsPerformed;

    InMemoryLedgerGateway(String accountId, long initialCents) {
        balances.put(accountId, initialCents);
    }

    @Override
    public String debit(String requestKey, String accountId, long cents) {
        long current = balanceOf(accountId);
        if (cents <= 0 || current < cents) {
            throw new IllegalStateException("Insufficient balance");
        }
        balances.put(accountId, Math.subtractExact(current, cents));
        debitsPerformed++;
        return "TX-" + debitsPerformed;
    }

    long balanceOf(String accountId) {
        return balances.getOrDefault(accountId, 0L);
    }

    int debitsPerformed() {
        return debitsPerformed;
    }
}
```

This fake **intentionally does not deduplicate keys itself**: `DebitService`'s responsibility in this lesson is to avoid calling the gateway twice on sequential replays. If the service calls `debit` again, the fake deducts money again; that is precisely the bug we want the test to surface.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class DebitServiceWithStatefulFakeTest {
    @Test
    void replayDoesNotReduceBalanceTwice() {
        InMemoryLedgerGateway ledger =
            new InMemoryLedgerGateway("ACC-1", 100_000L);
        InMemoryReceiptRepository receipts =
            new InMemoryReceiptRepository();
        DebitEventPublisher events = mock(DebitEventPublisher.class);
        DebitService service = new DebitService(ledger, receipts, events);

        DebitRequest request =
            new DebitRequest("REQ-7", "ACC-1", 20_000L);

        DebitReceipt first = service.debit(request);
        DebitReceipt replay = service.debit(request);

        assertEquals(first, replay);
        assertEquals(80_000L, ledger.balanceOf("ACC-1"));
        assertEquals(1, ledger.debitsPerformed());
        assertEquals(1, receipts.recordCount());
        verify(events).publish(first);
    }
}
```

Asserting **80,000 remaining balance** and **only one debit performed** catches real bugs that a mock always returning `"TX-1"` could hide. In this scenario, the fake is small and deterministic enough for reliable testing, without trying to mimic production ledger transactions, locks, or SQL.

### Do not equate a fake with real infrastructure

Even when a fake test shows the right balance, you cannot conclude two requests running on two separate JVMs will not debit twice. An in-process fake lacks production **durability, atomicity, transaction isolation, or distributed locking**.

## 8. When Mock and `verify` Alone Are Enough

Not every idempotency check requires writing a stateful fake. If the SUT has a clear duplicate rule and the task to protect is **not resending a side-effecting command**, interaction verification can be the shortest expression.

Example illustrating a service receiving a lookup store already stubbed with a receipt:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class DebitReplayFromStoreTest {
    @Test
    void returnsStoredResultWithoutCallingExternalPorts() {
        ReceiptRepository receipts = mock(ReceiptRepository.class);
        LedgerGateway ledger = mock(LedgerGateway.class);
        DebitEventPublisher events = mock(DebitEventPublisher.class);
        DebitReceipt saved =
            new DebitReceipt("REQ-7", "ACC-1", 20_000L, "TX-91");

        when(receipts.findByKey("REQ-7"))
            .thenReturn(Optional.of(saved));

        DebitReceipt actual = new DebitService(ledger, receipts, events)
            .debit(new DebitRequest("REQ-7", "ACC-1", 20_000L));

        assertEquals(saved, actual);
        verifyNoInteractions(ledger, events);
    }
}
```

This test focuses directly on the **replay branch where a receipt already exists**. However, because the repository is only stubbed with one fixed response, it **does not prove "save on first call, find on second call."** To test the whole sequence across shared state, use a fake as in Section 5; to test the existing-receipt branch, a mock like this suffices.

| Test goal | Appropriate test double and assertion |
|---|---|
| After two calls, only one result record exists | Fake repository, check `recordCount()` and receipt |
| Do not resend debit command | Mockito mock ledger, `verify(..., times(1))` |
| Replay from existing record calls no external ports | Stub repository returning receipt, `verifyNoInteractions` on ports |
| Exactly one success event | `verify(events).publish(expected)` |
| Balance is not deducted twice | Stateful fake ledger, assert balance and execution count |
| Unique constraint/transaction blocks duplicates under concurrency | Integration test with real DB/infrastructure |

## 9. `ArgumentCaptor` When Dynamic Data Is Part of the Contract

Since `DebitReceipt` is a `record`, `verify(events).publish(expected)` already suffices via value-based `equals`. If an event is large or contains dynamically generated fields, you can capture it to check specific business fields:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After service.debit(request) has run once:
ArgumentCaptor<DebitReceipt> eventCaptor =
    ArgumentCaptor.forClass(DebitReceipt.class);
verify(events).publish(eventCaptor.capture());

assertEquals("REQ-7", eventCaptor.getValue().requestKey());
assertEquals("ACC-1", eventCaptor.getValue().accountId());
assertEquals(20_000L, eventCaptor.getValue().cents());
```

This snippet is an **optional pattern** inside a test with an appropriate `events`/SUT fixture. The captor observes data received by the mock; it does not prove a real message broker persisted the event. If `verify(events).publish(expected)` is shorter and accurately expresses the contract, do not add a captor just for extra lines.

## 10. Intentionally Breaking Code to Verify Tests Catch Bugs

One way to evaluate test quality is *manual mutation*: temporarily replace part of SUT logic with broken behavior, verify the test FAILS, then restore the correct code.

### Mutation A: remove idempotency key lookup

```diff
- Optional<DebitReceipt> previous =
-     receipts.findByKey(request.requestKey());
+ Optional<DebitReceipt> previous = Optional.empty();
```

With `REQ-7` replayed twice, the broken SUT keeps calling `ledger.debit`; Section 5's test FAILS on gateway call count, and Section 7's fake ledger test sees an extra 20,000 deducted.

### Mutation B: remove payload check for an existing key

```diff
  if (previous.isPresent()) {
      DebitReceipt stored = previous.get();
-     if (!stored.accountId().equals(request.accountId())
-             || stored.cents() != request.cents()) {
-         throw new IllegalArgumentException(
-             "Idempotency key reused with different payload"
-         );
-     }
      return stored;
  }
```

Test 6.1 must FAIL: the same key with a new amount is mistakenly accepted as a valid replay.

### Mutation C: omit side effect on first call

```diff
- events.publish(result);
  return result;
```

Section 5's test must FAIL because `publish(expected)` is no longer called. However, that only protects **calls to the mock publisher**; it does not check whether the production broker received the event.

**After each mutation, restore the correct code.** If tests still PASS after a change that clearly violates the contract, review assertions and matchers. For instance, using `anyString()` and `any(DebitReceipt.class)` everywhere can let tests ignore critical idempotency keys or amounts.

## 11. Critical Limitations: Concurrency, Crashes, and Distributed Failures

The tests above intentionally run **sequentially**. In production, two identical requests may arrive simultaneously:

```text
Request A                Request B
findByKey -> empty       findByKey -> empty
ledger.debit(...)        ledger.debit(...)   <-- may double-debit
save(receipt)            save(receipt)       <-- one insert may be rejected
```

Even when the database has a unique constraint on `requestKey`, a transaction failing at `save` **does not automatically undo an external gateway side effect** that already happened earlier. Consider both request claiming order and the target system's own idempotency capabilities.

Issues requiring dedicated design:

- **Atomically claiming a key:** use unique constraints, transactions, compare-and-set, `IN_PROGRESS`/`SUCCEEDED`/`FAILED` states, or appropriate locking so two workers do not process simultaneously.
- **Retrying unknown outcomes:** if the gateway debited yet the response timed out, never assume the transaction did not occur. Query status by key or use gateway-supported idempotency keys.
- **Durable results:** receipt/transaction IDs must be persisted in line with retention, restarts, and multiple instances.
- **Key and payload scope:** scope by tenant/user/operation type, verify payload hashes or stable fields; same key + different payload must have a clear conflict policy.
- **Event publishing:** if `save(result)` succeeds yet `events.publish(result)` fails, a retry finds the old receipt and the early `return` branch might **never resend the event**, losing the notification. A transactional outbox or deduplicated/acked queue is worth considering.
- **Key expiration:** if idempotency outcomes are purged after a TTL, an old request replayed past TTL may become a new request. The contract must specify this.

### Why are integration tests needed?

To prove real mechanisms, create a scenario where two requests race on the same key using a **real database and transactions**, then inspect row counts, transaction states, and boundary effects. For real gateways, run sandbox/contract tests following the provider's idempotency API. Never treat a `HashMap` test or `verify(times(1))` as proof against race conditions and crashes.

## 12. Common Mistakes

| Mistake | Why the test can mislead | How to improve |
|---|---|---|
| Only `assertEquals("OK", first)` and `assertEquals("OK", second)` | Could still debit twice | Assert state/balance or verify single side effect |
| Stubbing gateway to always return `"TX-91"` and only comparing receipts | Mock returns identical value even if called repeatedly | Add `verify(gateway, times(1))` or a fake ledger |
| `verifyNoMoreInteractions` on all mocks | Locks internal read calls not part of the contract | Verify side-effect boundaries; use no-more only with clear reason |
| Reusing the same `HashMap` fake across multiple tests | Tests depend on execution order and leftover state | Create a fresh fake in `@BeforeEach` or per test |
| Testing only duplicate same-key calls, not new keys | SUT could conflate all requests into one | Test two independent valid keys too |
| Not comparing payloads on key reuse | Could accept a 30,000 request as replay of 20,000 | Test conflict on amount/account |
| Treating `putIfAbsent` on `HashMap` as concurrency proof | Fake and read–write flow are not atomic across workers | Test on real DB/transactions |
| Assuming saving a receipt means the event definitely published | Publisher failure after save can lose events on replay | Design outbox/retry/dedup and integration tests |
| Mocking SUT `DebitService` instead of dependencies | Real idempotency logic never runs | Keep SUT real; mock/fake injected ports |

## 13. Checklist for Designing Idempotency Tests

1. **Specify request identity:** which key identifies the operation, what is the tenant/endpoint scope, and which payload fields must stay immutable?
2. **Choose business observations:** stable receipt, single saved record, single balance deduction, single event emission?
3. **Instantiate the real SUT:** keep production deduplication logic on the test execution path.
4. **Use stateful fakes when needed:** simple in-memory repository/map or ledger to observe state across calls.
5. **Use mocks at side-effect boundaries:** gateway, publisher; verify exact counts and important values.
6. **Invoke twice with same key and payload**, asserting outcomes, state, and zero extra side effects.
7. **Invoke same key with different payload**, requiring a conflict error and zero new side effects.
8. **Invoke a new key**, confirming valid new requests are not skipped.
9. **Test invalid inputs and dependency failures**, ensuring tests do not pass solely via mock defaults.
10. **Separate unit vs. integration limits:** concurrency, durability, rollback, crashes, and delivery need tests against appropriate infrastructure.

## 14. Knowledge Self-Check

**Question 1.** Two calls to `debit("REQ-7", "ACC-1", 20_000)` both return `"OK"`. Can we conclude the operation is idempotent?

**Answer:** No. You must verify state/balance did not change a second time or that the gateway was only asked to debit once. Two identical return strings do not prove side effects were not repeated.

**Question 2.** When should you use a fake repository instead of just mocking `findByKey` and `save`?

**Answer:** When the test needs to observe state actually persisted across multiple calls (first call saves, second call finds the receipt via `findByKey`). For a single branch where a receipt already exists, a mock returning `Optional.of(saved)` suffices.

**Question 3.** Which check detects the SUT sending two debit commands to the mock gateway?

**Answer:** `verify(ledger, times(1)).debit("REQ-7", "ACC-1", 20_000L)`. Meaningful only within the scope of interactions recorded by that mock.

**Question 4.** Why test the same key with a different amount?

**Answer:** Reusing an idempotency key for a different operation must not silently return an old receipt or execute a new transaction. Tests must protect the payload-conflict policy.

**Question 5.** A fake ledger deducts money in a `HashMap` and a test observes only one deduction. Does that prove safety for two concurrent requests?

**Answer:** No. A sequential fake does not prove atomicity, transactions/unique constraints, or real gateway behavior when two workers run concurrently.

**Question 6.** If `receipts.save(result)` succeeds yet `events.publish(result)` fails, what risk does the example logic face on retry?

**Answer:** The retry sees the saved receipt and returns immediately without re-emitting the event; the message can be lost. Consider a transactional outbox, retry/idempotent delivery mechanisms, and appropriate integration tests.

**Question 7.** Is `ArgumentCaptor` required for every event when testing idempotency?

**Answer:** No. For records with suitable `equals`, `verify(events).publish(expected)` usually suffices. Captors are useful when inspecting dynamically constructed objects or specific individual fields.

### Remember

- **Idempotency** protects **business effects** when the same request is repeated; identical return values alone are not enough.
- **Stateful fakes** help check balances/records across multiple calls; **Mockito mocks** help `verify` counts and arguments at side-effecting boundaries.
- Minimal test coverage needs **same key / same payload**, **same key / different payload**, and **different keys** to avoid missing broken implementations.
- Do not merely stub responses: assert outcomes and verify **zero duplicate side effects** with proper observations.
- Sequential tests with fakes/mocks **do not prove** atomicity, transactions, durability, or cross-system exactly-once semantics; separate designs and integration tests are required.
- Keep the SUT real, isolate dependencies just enough, and verify only contract interactions so tests stay resilient to refactoring.
