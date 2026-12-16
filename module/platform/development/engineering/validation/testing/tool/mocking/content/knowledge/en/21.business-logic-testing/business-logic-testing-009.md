# Limitations of Unit Tests When Evaluating Data Consistency

## 1. The Problem: A Mock Returning Right Values Does Not Mean Data Is Persisted Consistently

In Java unit tests, Mockito isolates repositories, database clients, message brokers, or HTTP gateways to test the logic of the **real service**. Tests can configure `when(repository.findById(...)).thenReturn(...)`, verify `save(...)`, and check returned data. These checks are highly valuable, yet **they do not by themselves prove data consistency in the real system**.

For example, an account-to-account transfer workflow performs:

~~~text
Read balances of A and B
       |
       v
Check A has enough funds
       |
       v
Save debited A ----------> Save credited B
                                   |
                                   v
                             Record event
~~~

Suppose a unit test confirms both `repository.save(...)` calls occurred. That **does not prove** both rows committed in **the same transaction**, does not prove rollback happened if the second save failed, and does not prove two concurrent requests will not spend the same stale balance.

In the **Business Logic Testing** chapter, this lesson clearly delineates **what unit tests with test doubles can assert and what they cannot assert** when evaluating data consistency. From there, learners know how to choose among mocks, stubs, fakes, spies, unit tests, integration tests, and concurrency tests, rather than placing misplaced trust in a green test suite.

**Boundary summary:** unit tests verify the rule **if a dependency returns result X, the service reacts Y**; testing against real storage is what verifies transactions, constraints, locking, and durability under real conditions.

## 2. Defining "Data Consistency" Before Writing Tests

The word "consistency" can describe very different requirements. Do not collapse all of them into a single balance assertion.

| Requirement | Example in money transfer | What mock unit tests prove | Where else to verify |
| --- | --- | --- | --- |
| **Business invariant** | Forbid non-positive transfers or exceeding visible balance. | Tests validation branches against staged inputs. | Concurrency tests if multiple requests share one balance. |
| **Atomicity** | Either both debit and credit succeed, or neither is committed. | Tests that the service calls APIs under given conditions; does **not** prove rollback. | Integration tests with a real transaction manager and database. |
| **Constraint consistency** | Total money is conserved; foreign keys and unique constraints hold. | Checks calculations/intended values sent outward. | DB constraints, integration tests, schema/migration tests. |
| **Isolation** | Two concurrent transactions do not update based on stale snapshots improperly. | Simple mocks cannot simulate real isolation levels. | Concurrent integration tests with DB, sessions, and controlled schedules. |
| **Durability** | Committed data survives connection drops or process restarts. | No; mocks do not persist data durably. | Persistence/recovery tests per system requirements. |
| **Cross-service consistency** | After DB commit, events are emitted and processed properly. | Checks calls to publisher and simulated retry logic. | Integration/contract tests for outbox, broker, consumers, and recovery. |

In ACID, *consistency* in the database sense ties to **constraints always valid before and after a transaction**; it does not replace defining business invariants. A test reading one balance from a mock does not prove constraints across related rows.

### Asking the right questions

Before picking tools, write invariants in business terms:

- For a successful transfer, the sum of both accounts' balances must be conserved, absent fees or other rules.
- For a transfer failing before commit, neither account has durable changes from that transfer.
- No account may persist a negative balance if the contract forbids overdrafts.
- Two concurrent transfers must not pass balance checks using the same stale snapshot.
- A resent request must not create **two** transactions if the API promises idempotency.

Each requirement demands a different verification strategy. **Never use mock call counts as a proxy for committed state.**

## 3. Why Do Mocks, Stubs, and Fakes Have Different Limits?

| Test double | Typical behavior | What easily gets missed |
| --- | --- | --- |
| **Mock** | Mockito returns stubbed values and records calls for `verify`. | No transactions, constraints, or database locks. |
| **Stub** | Supplies predetermined answers for dependencies. | Answers do not automatically update after a `save` call. |
| **Fake** | A simplified implementation, usually storing state in memory. | Even if state mutates in the fake, isolation/rollback mechanics can **differ** from production DBs. |
| **Spy** | Runs many real methods while overriding select behavior. | Unstubbed methods may hit real I/O; also does not create real transactions by itself. |

For example, `when(repository.findById("A")).thenReturn(Optional.of(accountA))` called twice may **return the exact same initial snapshot of A** both times. Mockito does not automatically deduct balance simply because the service previously called `repository.save(updatedA)`.

An in-memory fake can improve consistency **within the fake's own simplified model**, yet if the fake uses a `HashMap` without locks, unique constraints, transactions, or rollback, a green fake test still **does not prove** the real database is safe.

**Selection yardstick:** use mocks/stubs to isolate logic branches, fakes when meaningful simulated state is needed, and database/integration tests when the question involves **real persistence mechanics**.

## 4. Self-Contained Example: Money Transfer Service Unit Tests

We have three components:

- `TransferService`: the **real object** executing validation, sufficient-funds checks, computing new balances, and requesting writes.
- `AccountRepository`: port for reading/saving accounts, mocked in unit tests.
- `TransferEvents`: port for appending transfer events, also mocked.

To illustrate the boundary, `TransferService` **declares no transaction manager** and contains no commit/rollback orchestration code. This helps learners see precisely how far `verify(save)` goes; never silently assume two `save` calls share one transaction.

### 4.1. Test dependencies

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**; a Maven project with compatible JUnit Platform/Surefire can use:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Versions are pinned for illustration, not implying they are the latest. The code needs no Spring, JPA, broker, or real database.

### 4.2. Complete test file

Create `src/test/java/demo/TransferConsistencyBoundaryTest.java`:

~~~java
package demo;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class TransferConsistencyBoundaryTest {

    record Account(String id, long balanceCents, long version) {}

    record TransferEvent(String from, String to, long amountCents) {}

    record TransferReceipt(String from, String to, long amountCents) {}

    interface AccountRepository {
        Optional<Account> findById(String id);
        Account save(Account account);
    }

    interface TransferEvents {
        void append(TransferEvent event);
    }

    static final class TransferService {
        private final AccountRepository accounts;
        private final TransferEvents events;

        TransferService(AccountRepository accounts, TransferEvents events) {
            this.accounts = accounts;
            this.events = events;
        }

        TransferReceipt transfer(
                String fromId, String toId, long amountCents) {

            if (fromId == null || fromId.isBlank()
                    || toId == null || toId.isBlank()
                    || fromId.equals(toId)
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Invalid transfer request");
            }

            Account from = accounts.findById(fromId)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Source account not found"));
            Account to = accounts.findById(toId)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Destination account not found"));

            if (from.balanceCents() < amountCents) {
                throw new IllegalStateException("Insufficient balance");
            }

            Account debit = new Account(
                from.id(),
                Math.subtractExact(from.balanceCents(), amountCents),
                from.version());
            Account credit = new Account(
                to.id(),
                Math.addExact(to.balanceCents(), amountCents),
                to.version());

            // NO transaction boundary in this example.
            accounts.save(debit);
            accounts.save(credit);
            events.append(
                new TransferEvent(fromId, toId, amountCents));

            return new TransferReceipt(fromId, toId, amountCents);
        }
    }

    @Mock
    AccountRepository accounts;

    @Mock
    TransferEvents events;

    TransferService service;

    @BeforeEach
    void setUp() {
        // Do not declare shared stubs: each scenario prepares its own.
        service = new TransferService(accounts, events);
    }

    @Test
    void validTransferRequestsTwoCorrectAccountUpdates() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));
        when(accounts.save(any(Account.class)))
            .thenAnswer(invocation ->
                invocation.getArgument(0, Account.class));

        TransferReceipt result =
            service.transfer("A", "B", 20_000L);

        assertEquals(
            new TransferReceipt("A", "B", 20_000L), result);

        Account expectedDebit = new Account("A", 80_000L, 1L);
        Account expectedCredit = new Account("B", 70_000L, 4L);

        ArgumentCaptor<Account> saved =
            ArgumentCaptor.forClass(Account.class);
        verify(accounts, times(2)).save(saved.capture());

        List<Account> requestedWrites = saved.getAllValues();
        assertEquals(2, requestedWrites.size());
        assertTrue(requestedWrites.contains(expectedDebit));
        assertTrue(requestedWrites.contains(expectedCredit));
        verify(events).append(
            new TransferEvent("A", "B", 20_000L));

        // Only proves the service REQUESTED two right updates.
        // Does NOT prove the database committed both.
    }

    @Test
    void invalidAmountDoesNotAccessDependencies() {
        assertThrows(IllegalArgumentException.class,
            () -> service.transfer("A", "B", 0L));

        verifyNoInteractions(accounts, events);
    }

    @Test
    void insufficientBalanceDoesNotRequestWrites() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 10_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));

        assertThrows(IllegalStateException.class,
            () -> service.transfer("A", "B", 20_000L));

        verify(accounts, never()).save(any(Account.class));
        verifyNoInteractions(events);
    }

    @Test
    void missingSourceDoesNotRequestWrites() {
        when(accounts.findById("UNKNOWN"))
            .thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class,
            () -> service.transfer("UNKNOWN", "B", 1_000L));

        verify(accounts, never()).save(any(Account.class));
        verifyNoInteractions(events);
    }

    @Test
    void secondSaveFailureShowsCallsNotDatabaseRollback() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));

        when(accounts.save(any(Account.class)))
            .thenAnswer(invocation -> {
                Account input =
                    invocation.getArgument(0, Account.class);
                if ("B".equals(input.id())) {
                    throw new IllegalStateException("save B failed");
                }
                return input;
            });

        IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.transfer("A", "B", 20_000L));
        assertEquals("save B failed", failure.getMessage());

        ArgumentCaptor<Account> requested =
            ArgumentCaptor.forClass(Account.class);
        verify(accounts, times(2)).save(requested.capture());
        assertEquals(
            List.of(new Account("A", 80_000L, 1L),
                    new Account("B", 70_000L, 4L)),
            requested.getAllValues());
        verifyNoInteractions(events);

        // Two calls existed; there is no evidence whether
        // saving A committed, rolled back, or remained pending.
    }

    @Test
    void repeatedCallsWithStaleStubDoNotProveNoDoubleSpend() {
        // Mock repository always returns the old snapshot on each read.
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 0L, 1L)));
        when(accounts.save(any(Account.class)))
            .thenAnswer(invocation ->
                invocation.getArgument(0, Account.class));

        TransferReceipt first =
            service.transfer("A", "B", 80L);
        TransferReceipt second =
            service.transfer("A", "B", 80L);

        assertEquals(first, second);
        verify(accounts, times(4)).save(any(Account.class));
        verify(events, times(2)).append(
            new TransferEvent("A", "B", 80L));

        // Total "transferred" across both results is 160 > balance 100,
        // because the stub did not update data after the first transfer.
        // This is NOT a concurrency test.
    }

    @Test
    void eventFailureAfterRequestedWritesIsNotRollbackEvidence() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));
        doThrow(new IllegalStateException("event store offline"))
            .when(events)
            .append(new TransferEvent("A", "B", 20_000L));

        assertThrows(IllegalStateException.class,
            () -> service.transfer("A", "B", 20_000L));

        verify(accounts, times(2)).save(any(Account.class));
        verify(events).append(
            new TransferEvent("A", "B", 20_000L));

        // The test does not know whether saved data committed or rolled back.
    }
}
~~~

The example comprises **seven independent tests**: success, invalid input, insufficient balance, missing source, failure on second save, repeated calls with stale data, and failure after save requests when appending the event. `@BeforeEach` only creates the service; each test configures only the mocks needed for its branch, avoiding extra stubbing.

Run in a Maven project with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=TransferConsistencyBoundaryTest test
~~~

The **expected** result is `7 tests, 0 failures, 0 errors` if placed in a compatible environment. This is not a claim that the tests were actually executed.

## 5. Interpreting Each Assertion in the Example Properly

### What does the success test prove?

In `validTransferRequestsTwoCorrectAccountUpdates`, the test sets up a snapshot:

| Account | Before command | Write requested after command |
| --- | ---: | ---: |
| A | 100,000 cents | 80,000 cents |
| B | 50,000 cents | 70,000 cents |
| **Total** | **150,000 cents** | **150,000 cents** |

`ArgumentCaptor<Account>` captures the exact data passed by the service into `save(...)`. Assertions protect **business arithmetic** and the payload of the write requests. The test also confirms the right event was sent to `TransferEvents`.

Yet `verify(accounts, times(2)).save(...)` only proves **the mock received two calls**. Mockito has no disk or transaction log to prove both rows committed, no isolation level to detect *lost updates*, and no rollback mechanism.

### What does the second-save-failure test prove?

In `secondSaveFailureShowsCallsNotDatabaseRollback`, the debit save on A gets a simulated success, while the credit save on B throws an exception. The test confirms the service propagates the exception outward and **has not emitted an event**. It cannot assert "A rolled back" or "A committed" from mock calls.

That depends on the real implementation:

- If both statements execute in **the same database transaction** with proper rollback rules, the failure can roll back both.
- If each `save` auto-commits independently, A may have been deducted while B was never credited.
- If transactions are managed by another layer/proxy, a unit test instantiating the service with `new` never activates those container mechanisms.

Therefore, **never add a fabricated assertion claiming "DB balance stayed intact" when no DB was used**.

### Why does the repeated-call test with a stale snapshot stay green?

`repeatedCallsWithStaleStubDoNotProveNoDoubleSpend` makes the repository return **the same 100 balance** on both calls. Both `80` transfers pass the check independently because the mock does not update `findById` answers after `save`.

Both calls in this test run **sequentially**, with no concurrent threads. It does not reproduce a database race bug; it merely illustrates that **stubs do not model state mutations**. A green test like this cannot confirm the real system handles double spending, retries, or read-your-writes properly.

## 6. Atomicity: Testing `save` Calls Differs from Testing Transactions

Suppose production uses Spring:

~~~java
@Transactional
public TransferReceipt transfer(
        String fromId, String toId, long amountCents) {
    // ... read A/B, compute balances, save A/B, record transaction data ...
}
~~~

`@Transactional` is an example **dependent on Spring transaction mechanics**, not part of the plain Java file in Section 4. If a unit test runs `new TransferService(mockRepository, mockEvents)`, an annotation on a method **does not open a transaction by itself**: there is no Spring proxy/transaction interceptor and no real resource manager.

Even when `TransferService` is a Spring bean in a test context with active transactions, repositories **replaced by Mockito mocks** do not participate in persistence transactions either. Thus, inspecting call counts on mocked repositories **cannot prove database rollback**.

### What must be verified against a real database

An atomicity integration test should include:

1. **Two rows with known initial balances** in a test database.
2. A real transaction boundary triggered exactly as in production code.
3. A reliable way to trigger failure **after the first write yet before commit**, such as a constraint or a controlled collaborator within the test context.
4. Once the transaction ends under rollback policy, open an **appropriate read context** to verify both balances remain as before.
5. Assert no partial transfer/outbox row was committed if the business requirement forbids it.

**Common trap:** putting `@Transactional` on **the test method itself** can cause all changes to roll back at test end, masking a broken service transaction. For rollback tests, design transaction boundaries and post-service state reads explicitly; never treat the test framework's default rollback as proof the service rolled back properly.

Furthermore, rollback rules for **checked/unchecked** exceptions, caught/swallowed exceptions, Spring proxy self-invocation, and transaction propagation can all affect outcomes. These must be tested in an environment with a real transaction manager, rather than simulated with `thenThrow(...)` to draw broad conclusions.

## 7. Isolation and Concurrency: Sequential Unit Tests Do Not Catch Lost Updates

Imagine A's initial balance is 100. Two concurrent requests each try to deduct 80:

~~~text
Transaction T1                  Transaction T2
--------------                  --------------
Read A = 100                    Read A = 100
Check 100 >= 80                 Check 100 >= 80
Build row A = 20                Build row A = 20
Write A = 20                    Write A = 20
Commit                          Commit
~~~

Without proper concurrency controls, both requests could report success even though the balance was only deducted once or another invariant broke. This class of issues involves **lost updates**, stale reads, or *write skew* depending on data structure and transaction schedule.

**Mockito mocks do not simulate transaction isolation levels** like `READ_COMMITTED`, `REPEATABLE_READ`, or `SERIALIZABLE`. Having two threads invoke the service while both interact with the same mock repository does not create database semantics.

### What needs to be verified?

| Production mechanism | Appropriate test | Outcome to verify |
| --- | --- | --- |
| Optimistic locking via version column/`@Version` | Integration test with DB and two transactions reading the same version. | One write succeeds; conflicting write fails/retries per rule. |
| Pessimistic locking (`SELECT ... FOR UPDATE` or equivalent API) | Concurrent integration test on a supported DB. | Contending transactions are serialized/coordinated without violating invariants. |
| Conditional update (`UPDATE ... WHERE balance >= amount`) | Integration test checking updated row count and concurrent results. | Prevents two requests from overspending the balance. |
| Unique constraint or idempotency key | Integration test with duplicate-key requests. | Only one result commits per contract. |
| Retry on conflict | Unit test for error classification and **bounded** retry count, plus integration test. | Retries cause no duplicate side effects and respect policy. |

An `Account.version()` field placed in the example record is merely a **data value**. If a mocked repository accepts every `save`, no optimistic locking is enforced. Proving `@Version` works requires the persistence provider and database at an appropriate test level.

**Do not write concurrency tests using `Thread.sleep(...)` hoping to trigger a race.** Use synchronization primitives like `CountDownLatch` or `CyclicBarrier` to coordinate execution schedules, then verify invariants against committed data. Concurrency tests must still be designed to avoid deadlocks and include sensible timeouts.

## 8. Consistency Also Lives in Schema and Data Outside the Service

A service can check `amountCents > 0` in Java, yet the database enforces constraints a mocked repository knows nothing about:

- **`UNIQUE`**: no two records share the same business key, such as `transfer_id`.
- **`FOREIGN KEY`**: transfers must reference valid accounts.
- **`CHECK`**: non-negative balance if the data model and DB enforce this constraint.
- **`NOT NULL`** and column type limits: invalid values cannot be written.
- **Transaction isolation and locking**: concurrent requests must not lose updates.
- **Migrations/schema**: the application and database actually use matching column names, types, and constraints.

Illustrative SQL example:

~~~sql
-- Illustrative only: exact syntax varies by DBMS.
CREATE TABLE account (
    id VARCHAR(64) PRIMARY KEY,
    balance_cents BIGINT NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT non_negative_balance CHECK (balance_cents >= 0)
);

CREATE TABLE transfer_request (
    transfer_id VARCHAR(64) PRIMARY KEY,
    from_account VARCHAR(64) NOT NULL,
    to_account VARCHAR(64) NOT NULL,
    amount_cents BIGINT NOT NULL
);
~~~

No Mockito stub can verify by itself that both real tables actually possess these constraints. **Integration tests against schema/migrations and a production-compatible DB** are what catch discrepancies between intended and live configurations.

### Do not confuse checking arithmetic with checking commits

A unit test can assert:

~~~java
assertEquals(150_000L, 80_000L + 70_000L);
~~~

The math is correct, yet says **nothing** about database state. To verify total money conservation at the storage layer, read **committed balances** of the involved accounts under conditions where other transactions do not mutate the observed set, or use a ledger/invariant check suited to the design.

## 9. Post-DB Events: Consistency Between Repository and Message Broker

In the example, the service calls `accounts.save(...)` twice and then `events.append(...)`. When `events` is a mock, `verify(events).append(...)` only proves the call occurred; it **does not prove** the message broker received it, stored it durably, or consumers processed it accurately.

Three failure modes can happen in real systems:

1. **DB commit succeeds yet event publish fails:** data changed, yet downstream systems remain unaware.
2. **Event is published yet DB rolls back:** consumers receive notification of a nonexistent transaction.
3. **Event is redelivered or consumer reprocesses:** the same effect can happen multiple times without idempotency.

A common design is the **transactional outbox**: instead of publishing directly to the broker inline, the service writes an outbox record **inside the same database transaction** as the business mutation; a separate publisher reads and sends it later. Even then, the outbox needs tests for duplicate sends, retry failures, and ordering issues.

| Goal | Unit test with mocks | Other tests needed |
| --- | --- | --- |
| Service constructs the right event payload | Assert `TransferEvent` or use a captor. | No broker needed for this check. |
| Service writes outbox under right conditions | Verify outbox port, unit test builder. | DB integration test proving outbox and business data commit/roll back together. |
| Publisher sends and retries | Test retry logic with controlled stubs/`Answer`. | Broker integration/contract test confirming serialization, acks, and delivery. |
| Consumer avoids duplicate processing | Unit test handling by idempotency key. | Integration test with inbox/idempotency store and repeated delivery. |

Do not say "exactly once" just because `verify(mock, times(1))` passes. Verification counts calls **in one staged test run**; it does not prove distributed exactly-once semantics.

## 10. A Layered Testing Strategy

Instead of forcing one Mockito unit test suite to answer every question, build **multiple verification layers protecting the same invariants**:

| Test layer | Real unit running | What it checks | What it does not claim |
| --- | --- | --- | --- |
| **Logic unit test** | `TransferService` with mocked repo/events | Validation, debit/credit math, data sent to dependencies, exception handling. | Real commits, rollback, isolation, or delivery. |
| **Pure math unit test** | Real balance/invariant functions | Addition/subtraction, amount limits, overflow. | Persistence. |
| **Fake/in-memory test** | Service and stateful fake repository | Consistent in-RAM read–write model, multi-step business flows. | Real DB transaction/locking behavior. |
| **Repository integration test** | Repository/JPA + test DB | Mappings, unique/foreign-key/check constraints, generated IDs, versions. | Full business orchestration if service is absent. |
| **Transaction integration test** | Service via container/proxy + DB | Co-commit/rollback, propagation, post-failure data state. | Whole distributed system. |
| **Concurrency integration test** | Multiple real transactions against DB | Races, lost updates, locks, conflicts, idempotency. | Every possible production scenario. |
| **Messaging/contract test** | Real outbox/publisher/consumer in test env | Serialization, delivery, retries, downstream effects. | Does not replace production operational verification. |

### How should a real rollback integration test be designed?

A reliable integration-level scenario:

~~~text
Arrange
  - Seed A = 100, B = 50 in the test DB.
  - Ensure the service is invoked through the real transaction boundary.
  - Arrange a controlled failure after writing A.

Act
  - Call transfer(A, B, 20); expect the transaction to fail.

Assert (after transaction ends)
  - Re-read DB using an appropriate independent context/transaction.
  - A is still 100, B is still 50.
  - No partial transfer or outbox row was committed.
~~~

The above is a **test plan**, not a claim that `@Transactional` automatically solves everything. Account for the DBMS, transaction propagation, rollback rules, how exceptions are thrown, persistence context caching, and post-commit observation boundaries.

### Risks of using a fake DB that differs from production

An embedded/in-memory database can be fast for tests, yet its SQL dialect, constraints, transaction isolation, and locking may differ from production. If consistency depends on DBMS features, test against a **same-engine and compatible-version** database, such as via test-managed containers.

## 11. Making Unit Tests Better Without Overpromising

Mockito remains very useful for testing business logic. What needs adjustment is **how you state what the test proves**.

1. **Run the real service:** mock only repositories, gateways, or publishers needing isolation. Never mock `transfer(...)` itself and treat stubbed outcomes as business proof.
2. **Stub the right branch:** invalid input needs no repository stubs; insufficient funds needs no `save` or event stubs.
3. **Assert outputs and data passed to dependencies:** use `ArgumentCaptor` to inspect intended balances, not just `verify(save)`.
4. **Do not call `verifyNoMoreInteractions(...)` mechanically:** constrain order/counts only when part of the contract. Call order of saving two accounts does not substitute for a transaction.
5. **Separate dependency exceptions from committed state:** `thenThrow(...)` only creates an error for the service to handle; do not use it to simulate rollback when no transaction manager exists.
6. **Keep stubbing consistent:** avoid broad matchers returning the same object for every ID; for critical records, use `eq(...)` or concrete IDs.
7. **Do not hide concurrency conflicts:** when stale versioned data is read twice, tests must recognize mocks do not keep state; add integration tests with real locks/versions.
8. **Name tests accurately for what they prove:** `requestsTwoCorrectAccountUpdates` is better than `commitsAtomicallyAcrossAccounts` when only running Mockito.

If validation/calculation logic grows complex, extract **pure Java** functions or domain services with no DB dependencies; unit test them thoroughly with diverse datasets, edge cases, and property-based tests. Then test persistence/transactions separately, giving each layer a clear goal.

### When to use a fake instead of a mock?

When you need to run a multi-action sequence in memory—creating, updating, querying, and totaling—a stateful fake repository can express the test more faithfully than static stubbings. However, the fake should explicitly state **which rules it models**. A plain `Map<String, Account>` fake does not inherently provide optimistic locking, rollback, or isolation; never label it a "transactional database" without implementing those mechanisms.

## 12. Practice Exercises

With `TransferConsistencyBoundaryTest`, perform each experiment separately:

1. **Protect arithmetic invariants:** temporarily change `debit` to add instead of subtract, and observe the success test fail on captured data. Restore the right formula.
2. **Understand verification boundaries:** in the success test, explain why `times(2)` on `save` does not prove both rows committed in one transaction.
3. **Validate inputs:** add tests for identical source and destination, negative amount, and blank destination ID. Assert zero interactions with repository or publisher.
4. **Simulate failure after debit:** use `thenAnswer` to throw an exception when the mock receives entity B; verify the service emits no event, yet **do not** assert rollback occurred since no DB is present.
5. **Observe stale snapshots:** examine the test running two `80` transfers from a `100` balance; explain why both succeed on the stub and why that is not a concurrency test.
6. **Try a stateful fake:** build an in-memory fake repository updating a `Map` on `save`; execute two transfers and observe how it differs from static stubs. List at least three real DB mechanisms the fake lacks.
7. **Design a rollback integration test:** list initial data, failure injection point, transaction boundary, how data is read after rollback, and which rows to assert.
8. **Design a concurrency test:** have two transactions read the same snapshot, coordinate with a barrier, and verify both outcomes and real DB invariants. Choose `@Version`, conditional update, or locking per design.
9. **Events and idempotency:** add `transferId` to the contract (in an experimental copy), and identify the unique key or outbox/inbox needed to handle duplicate requests/events.

### Checklist before claiming "data consistency"

- Is the test running a **mock**, a **fake**, or a real database?
- Is the invariant being protected arithmetic, DB constraints, rollback, isolation, or cross-service consistency?
- Is a real transaction manager/proxy actually active in the test?
- Is the asserted state **the argument sent to `save`** or **committed data re-read afterward**?
- Is there a failure scenario mid-write with an independent rollback check?
- Are concurrent requests or retries against stale snapshots addressed?
- Are unique constraints, optimistic locking, idempotency, and event/outbox behavior verified per contract?
- Are test names and conclusions bounded strictly to the evidence the test actually gathers?

**Completion criteria:** the learner can write Mockito unit tests verifying a service's data orchestration, clearly explain why `verify(repository.save(...))` **does not prove commit or rollback**, point out the gap when stubs always return stale snapshots, and design integration/concurrency tests to verify real data invariants.

**Remember:** a green unit test proves **service logic under staged mock conditions**, not database or distributed-system consistency. Use Mockito to verify validation, calculations, and meaningful write requests; use appropriate persistence, transaction, concurrency, and messaging tests to verify atomicity, isolation, constraints, idempotency, and consistency under real failures.
