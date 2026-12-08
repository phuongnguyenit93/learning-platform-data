# Operation Ordering and Partially Updated State

A piece of code can perform each individual calculation accurately yet still produce the wrong outcome when operations run **out of order**, or when the program fails **after only part of the state has been updated**. This defect class is especially critical for balances, inventory, orders, payments, and multi-step workflows with interdependent steps.

In the **Correctness** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this topic explains why reliable code must preserve business rules even when exceptions occur, concurrent requests arrive, connections drop, or operations are retried. Quality lies not only in the final return value, but also in the state and effects produced along the execution path.

## 1. How Operation Ordering Affects Correctness

Consider transferring 100,000 VND from account A to account B. If A starts with 300,000 VND and B starts with 50,000 VND, the valid result is:

| State | A | B | Total |
| --- | ---: | ---: | ---: |
| Before transfer | 300,000 | 50,000 | 350,000 |
| After successful transfer | 200,000 | 150,000 | 350,000 |

The rule **total balance remains constant** is an *invariant* of the transfer operation in this example. If the program debits A successfully yet fails before crediting B, the state can become:

| Failure State | A | B | Total |
| --- | ---: | ---: | ---: |
| Only A debited | 200,000 | 50,000 | 250,000 |

Even though the subtraction itself was computed properly, **the transfer operation as a whole is wrong**.

### 1.1. Before–After Relationships and Dependencies

Some tasks must happen in order:

- **Validate conditions** before mutating state, when those conditions govern whether the operation is allowed.
- **Create required data** before referencing it.
- **Persist the outcome durably** before publishing an event claiming the outcome is complete.
- **Verify validity of the entire change** before exposing the new state to others, when the contract requires an atomic operation.

Reordering two statements does not always alter the final result when every step succeeds. However, **the state after failure, externally observable ordering, and effects upon retry** can differ significantly.

For example, sending an “Order paid” email before durably recording payment success means a subsequent write error causes the user to receive a false notification. Reordering reduces the risk of premature notification, yet merely swapping statement order does not solve all failures: if persistence succeeds and email sending fails, another state emerges that must be handled.

### 1.2. What Is Partially Updated State?

**Partially updated state** occurs when a logical operation consists of multiple mutations yet only some succeed or persist. Common causes include:

1. A check or calculation throws an exception after data has already been mutated.
2. A second database statement fails after the first has already been committed.
3. Network connectivity drops after an external service already received the request.
4. A process terminates mid-way while updating multiple files or records.
5. Two concurrent requests both read stale data and overwrite each other.
6. A batch job processes a few items successfully and then stops.

Distinguish **controlled intermediate states** from **corrupted error states**. A long-running workflow like shipping may validly sit in “confirmed, in transit.” Problems arise when an intermediate state **violates the contract**, gets reported as complete, or lacks a way to resume and recover.

## 2. Invariants: The Basis for Spotting Wrong Outcomes

An invariant is a rule that must be maintained at observable boundaries or defined commit points.

Examples:

| Problem | Invariant or Condition to Preserve | Consequence if Violated |
| --- | --- | --- |
| Money transfer | Sum of both account balances is constant, barring specified fees | Money lost or created unexpectedly |
| Order placement | Reserved stock does not exceed sellable stock | Overselling inventory |
| Payment | A payment request ID must not charge twice if the contract specifies once | Duplicate charge |
| Account registration | Account transitions to active only when requirements are met | Premature access granted |
| Data import | Each confirmed entry has a deterministic outcome, not duplicated on retry | Duplicate or missing data |

When examining operation ordering, ask:

- Which states are allowed to exist?
- Which rules must never be broken at commit points?
- Who can read state between steps?
- If failure occurs after each step, is the resulting state still valid?
- Can the operation recover, compensate, or be safely retried?

A simple state diagram clarifies the risk:

~~~text
S0: Not started
  |
  v
S1: Change A completed
  |
  |  <-- Can fail here
  v
S2: Changes A and B completed
  |
  v
S3: Confirmed complete
~~~

If the business allows only S0 and S3 as stable states, then S1 and S2 must sit inside a transaction boundary or proper error-handling mechanism. If the business permits intermediate states, they must be modeled explicitly and never mistaken for completion.

## 3. Java Example: Exceptions After Mutating State

Consider an in-memory Java object holding two balances. This is a simplified example focused on operation ordering; no database or external systems are involved yet.

### 3.1. Wrong Way: Mutate First, Validate Later

~~~java
public final class UnsafeTransfer {
    private long sourceCents = 300_00;
    private long targetCents = 50_00;

    public void transfer(long amountCents) {
        sourceCents -= amountCents; // State already mutated.

        if (amountCents <= 0 || sourceCents < 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        targetCents = Math.addExact(targetCents, amountCents);
    }

    public long sourceCents() {
        return sourceCents;
    }

    public long targetCents() {
        return targetCents;
    }
}
~~~

Calling **transfer(400_00)** when source holds only 300_00 cents throws an exception **after** the source balance has dropped below zero. If adding via **Math.addExact** overflows, source has also been debited while target was never credited. In neither case are mutated variables automatically reverted.

Having a **throw** statement does not mean Java rolls back prior mutations. Exceptions only alter control flow; they do not automatically create transactions.

### 3.2. Better Way: Validate and Compute First, Update Afterward

~~~java
public final class TwoAccountLedger {
    private long sourceCents;
    private long targetCents;

    public TwoAccountLedger(long sourceCents, long targetCents) {
        if (sourceCents < 0 || targetCents < 0) {
            throw new IllegalArgumentException("Negative initial balance");
        }
        this.sourceCents = sourceCents;
        this.targetCents = targetCents;
    }

    public synchronized void transfer(long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        if (sourceCents < amountCents) {
            throw new IllegalStateException("Insufficient funds");
        }

        long nextSource = Math.subtractExact(sourceCents, amountCents);
        long nextTarget = Math.addExact(targetCents, amountCents);

        sourceCents = nextSource;
        targetCents = nextTarget;
    }

    public synchronized long sourceCents() {
        return sourceCents;
    }

    public synchronized long targetCents() {
        return targetCents;
    }
}
~~~

Key differences:

1. **Validate first:** amount must be positive and source account must hold sufficient funds.
2. **Compute first:** both new balances are computed in local variables; **Math.addExact** throws on overflow before any state field is reassigned.
3. **Update afterward:** only once calculations succeed are the two fields updated.
4. **Synchronized access:** in this single-object example, **synchronized** prevents callers sharing the same lock from observing state between the two assignments.

This example only protects state **in memory within one object and one process**, provided all relevant reads and writes pass through that synchronization. It does not guarantee durable persistence, span multiple processes or databases, or replace storage-layer locks/transactions.

### 3.3. Testing Failure Points

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class TwoAccountLedgerTest {
    @Test
    void transfersWithoutChangingTotal() {
        TwoAccountLedger ledger = new TwoAccountLedger(300_00, 50_00);

        ledger.transfer(100_00);

        assertEquals(200_00, ledger.sourceCents());
        assertEquals(150_00, ledger.targetCents());
    }

    @Test
    void keepsBalancesWhenSourceHasInsufficientFunds() {
        TwoAccountLedger ledger = new TwoAccountLedger(300_00, 50_00);

        assertThrows(IllegalStateException.class,
                () -> ledger.transfer(400_00));

        assertEquals(300_00, ledger.sourceCents());
        assertEquals(50_00, ledger.targetCents());
    }

    @Test
    void keepsBalancesWhenTargetWouldOverflow() {
        TwoAccountLedger ledger =
                new TwoAccountLedger(300_00, Long.MAX_VALUE);

        assertThrows(ArithmeticException.class,
                () -> ledger.transfer(100_00));

        assertEquals(300_00, ledger.sourceCents());
        assertEquals(Long.MAX_VALUE, ledger.targetCents());
    }
}
~~~

These tests matter because they check **post-exception state**, rather than merely confirming an exception was thrown. Code that throws the right error type yet leaves data corrupted still fails requirements.

## 4. Database Transactions and Atomicity

For durable data, validating before updating is still insufficient: execution can stop **between writes**. A database transaction is the standard mechanism for handling a group of changes that must commit together.

**Atomicity** in a transaction means changes belonging to that transaction commit as a single unit: either all commit, or uncommitted changes are rolled back according to the DBMS's guarantees.

Example transfer flow in a transactional database:

~~~text
BEGIN TRANSACTION
  Read and lock relevant account rows
  Check balances and constraints
  Debit source account
  Credit target account
  Record transaction log
COMMIT

If error before COMMIT -> ROLLBACK
~~~

As a result, “source debit committed while target credit did not commit” cannot occur when both changes truly execute within **the same transaction** supported by the DBMS.

### 4.1. Transactions Do Not Appear Automatically Across Multiple Java Statements

Suppose a service executes:

~~~java
debitRepository.save(debitAccount);
creditRepository.save(creditAccount);
~~~

If each call commits independently, a failure on the second leaves the first write persisted. Thus you must define explicit **transaction boundaries**, rather than relying on the calls simply sitting in the same method.

With Spring and an appropriate transactional data source, a service method can use **@Transactional**. Structural illustration:

~~~java
@Transactional
public void transfer(long sourceId, long targetId, long amountCents) {
    if (sourceId == targetId || amountCents <= 0) {
        throw new IllegalArgumentException("Invalid transfer");
    }

    // lockById is assumed to run a query with an appropriate write lock.
    long firstId = Math.min(sourceId, targetId);
    long secondId = Math.max(sourceId, targetId);
    Account first = accounts.lockById(firstId);
    Account second = accounts.lockById(secondId);

    Account source = sourceId == firstId ? first : second;
    Account target = targetId == secondId ? second : first;
    if (source.getBalanceCents() < amountCents) {
        throw new IllegalStateException("Insufficient funds");
    }

    long newSource =
            Math.subtractExact(source.getBalanceCents(), amountCents);
    long newTarget =
            Math.addExact(target.getBalanceCents(), amountCents);

    source.setBalanceCents(newSource);
    target.setBalanceCents(newTarget);
}
~~~

This is **illustrative code**, where **Account**, **accounts**, and **lockById** belong to the application's data-access layer. The example assumes entities are managed within the same JPA transaction, field mutations flush to the database on commit, locks behave as designed, and calls pass through Spring's transaction proxy. Ordering IDs before acquiring locks ensures transfer requests lock in a consistent order, reducing deadlock risk without eliminating every possible deadlock.

In standard Spring configurations, **@Transactional** rolls back by default on **RuntimeException** and **Error**, but not on all checked exceptions. Also watch for pitfalls like self-invocation within the same object bypassing the transaction proxy. Specific usage must match the transaction manager and application setup.

### 4.2. Atomicity Is Not Isolation

A transaction can commit all its operations atomically and still suffer logic errors under concurrency if **isolation** and locking are inadequate.

For example, two requests both read stock = 1, both verify “in stock,” and both record selling one unit. An individual transaction does not prevent **overselling inventory** unless concurrent transactions are coordinated appropriately.

Options depend on the problem:

- **Pessimistic locking:** lock rows on read to prevent concurrent conflicting updates within transaction scope.
- **Optimistic locking:** use a version column; write only if the version still matches what was read, and handle conflicts on mismatch.
- **Conditional updates:** e.g., decrement stock only if current quantity suffices; inspect the updated row count.
- **Database constraints:** use constraints to block invalid states enforceable by the DB.

Each option trades off throughput, lock wait latency, conflict rates, and complexity. No single default isolation level guarantees every business invariant across every database engine.

## 5. Operations Outside Data Transactions

A regular database transaction **does not automatically fold into the same commit** effects such as sending emails, calling payment gateways, writing external files, or publishing messages to other systems.

Compare two orderings:

| Order | Failure Point | Possible Consequence |
| --- | --- | --- |
| Send message first, then commit DB | DB commit fails | Consumer sees an event for a change that never existed |
| Commit DB first, then send message | Application stops after commit | Change persisted, yet message never sent |

Merely swapping order does not eliminate both failure windows. When emitted events must stay tied to persisted data, a common option is the **transactional outbox**.

### 5.1. The Transactional Outbox Idea

~~~text
Within ONE DB transaction:
  1. Update order
  2. Insert event record into outbox table
  3. Commit both

After commit:
  4. Worker reads outbox and publishes message
  5. Record delivery result / retry as needed
~~~

Because steps 1 and 2 share a transaction, order data and the intent to publish an event cannot diverge due to a pre-commit failure. However, the worker can still publish successfully and crash before marking the record sent, leading to redelivery. Consequently, the outbox pattern typically pairs with **idempotent consumers** and stable event IDs.

An outbox does not put the network, downstream receiver, and database into a single atomic transaction. It provides a recovery mechanism and delivery guarantees when implemented properly.

### 5.2. Compensation When Atomic Undo Is Impossible

In workflows spanning multiple services, some steps commit independently. When a later step fails, the system may execute **compensating actions**, such as releasing held inventory or issuing a refund per policy.

Key insight: compensation **does not turn back time**. Users may already have seen intermediate state or received notifications. Compensation itself can also fail and require retries or manual intervention. Workflows must define intermediate states, transition conditions, and tracking for incomplete steps.

## 6. Retrying Operations and Idempotency

A common failure mode is **the caller not knowing whether a request succeeded**. For example, a payment API processes a charge successfully yet the network drops before returning the response. The client retries; if every retry creates a new payment, the user gets charged twice.

**Idempotency** means executing the same operation multiple times, per its defined contract, produces no further business changes beyond the first valid execution.

One design approach:

1. Caller supplies an **idempotency key** for a business intent, such as a payment request ID.
2. Server checks and stores the key alongside its outcome or in-progress status.
3. If a request arrives with the same key, the server returns a consistent outcome or reports in-progress status; it does not create a second business action.
4. If the same key arrives with a different request payload, the system needs a clear rejection or handling rule.

Checking the key and recording the transaction must be guarded against **concurrent requests**; a two-step “check existence then insert” still permits duplicates. Unique constraints, transactions, conditional updates, or reliable coordination enforce this rule.

An idempotent operation need not return byte-for-byte identical responses on every call; what matters is the contract for **business state and effects**.

## 7. Partial Updates Are Sometimes an Intentional Requirement

Not every multi-step job should roll back completely when one step fails. For instance, importing one million records can be designed to:

- Commit each validated batch successfully.
- Record clearly which batches failed and why.
- Allow resuming from a checkpoint without creating duplicates.
- Report status as **running**, **completed**, or **partially completed** accurately reflecting reality.

Here, partial updates are **valid when defined in the contract**, auditable, and resumable. Conversely, silently reporting “success” after importing only 70% of data is wrong.

A state model for a batch job might look like:

~~~text
PENDING -> RUNNING -> COMPLETED
                 |
                 +----> PARTIALLY_COMPLETED
                 |                 |
                 |                 +----> RUNNING (resume)
                 |
                 +----> FAILED
~~~

Clarify especially what happens after an abrupt process crash. A job stuck in **RUNNING** does not by itself prove it is still alive; lease timeouts, heartbeats, or stale-job detection may be needed. Checkpoints must reflect what actually committed, and resume logic must be safe with side effects.

## 8. Designing Tests for Mid-Step Failures

Testing the happy path is insufficient for multi-step code. Inspect **failure points** and compare against valid states.

| Simulated Failure Point | What to Verify |
| --- | --- |
| Invalid input before operation | State remains unchanged |
| Error after the first update step | Rollback, compensation, or valid intermediate state |
| Error during commit | Do not report success when outcome is unknown; reconciliation exists if needed |
| Error right after commit, before response | Caller retry produces no unintended extra effects |
| Two concurrent requests on the same data | Invariants remain intact; conflicts handled properly |
| Worker publishes event then crashes before marking sent | Redelivery produces no duplicate side effects |
| Process halts mid-batch | Can resume or identify completed portion |

Useful techniques include:

**Post-exception state testing.** After simulating a failure, re-read all related data to verify invariants. Simply asserting that the method threw an exception is insufficient.

**Controlled fault injection.** Use test doubles in unit tests to throw errors at targeted points; use integration environments to test DB errors, dropped connections, and retried calls. Avoid treating unit mocks as full proof of database rollback or durable persistence.

**Concurrency testing.** Issue two or more contending calls and verify final outcomes. Such tests require timing coordination to surface race conditions and must pair with lock/isolation analysis; one green run does not prove concurrency bugs are absent.

**Interface contract testing.** Verify returned statuses match committed state and observable effects, especially after timeouts and retries.

**Data reconciliation.** For money, inventory, or multi-service workflows, checking aggregate invariants and detecting stuck tasks provides an essential extra line of defense.

## 9. Common Misconceptions

**“Having validation checks is enough.”** If checks run after mutating state, failures can still leave corrupted data. Even with upfront checks, two concurrent requests can break outcomes without coordination.

**“Throwing an exception reverts earlier Java statements.”** Java does not automatically undo variable assignments, file writes, or external service calls. Rollback requires transactions and appropriate boundaries.

**“Having `@Transactional` makes the whole system atomic.”** The annotation governs only resources participating in the configured transaction. Email, HTTP calls, and message brokers typically fall outside it.

**“Sending the message after commit guarantees no lost events.”** The process can crash between commit and send. Outbox or reliable messaging patterns close that gap under specific assumptions.

**“Retries always fix failures.”** If the previous attempt actually executed its effect yet the caller missed the response, retrying without idempotency duplicates the effect and worsens the problem.

**“Intermediate states are always bugs.”** Many multi-stage workflows intentionally expose intermediate states. The requirement is modeling, tracking, and interpreting them accurately.

## 10. Checklist for Reviewing Multi-Step Operations

When reviewing code that performs multiple mutations, follow this sequence:

1. **Identify the unit of business work:** e.g., a single transfer, an order placement, or an import batch.
2. **Write down invariants:** rules that must hold before and after the operation is confirmed complete.
3. **List every step with side effects:** variable mutations, DB writes, API calls, messages, cache updates.
4. **Place a failure point after each step:** if execution stops right here, what state remains and what can external observers see?
5. **Set commit boundaries:** use transactions for changes that commit together; design explicit states for long-running work.
6. **Control contention:** identify shared resources and pick appropriate locks, versions, constraints, or conditional updates.
7. **Design recovery:** specify retries, idempotency, outbox, compensation, or reconciliation as needed.
8. **Test failure paths:** verify final state, side effects, error messages, and resumability.

This process turns the vague question “is the code right?” into verifiable conditions: **right on success, right on failure, and right under concurrency or retries**.

## 11. Practice Scenario

A ticket-booking API runs in this order:

~~~text
1. Decrement available seats
2. Call payment gateway
3. Save booking record
4. Return HTTP 200
~~~

Suppose the payment gateway already charged the card, yet saving the booking fails. The user sees HTTP 500 and clicks “Pay again.”

Answer these yourself:

1. Which partially updated states could the system be in?
2. Why does merely swapping saving the booking and charging payment fail to solve the whole problem?
3. Which invariants and contracts must be defined clearly?
4. Which mechanisms prevent double-holding seats or double-charging when the user retries?
5. Which tests uncover this bug?

**Reference hint:** Seats may be decremented and money charged without a saved booking. Swapping the order still leaves a failure gap between the DB and payment gateway. You must specify timed seat holds, order statuses, overselling limits, one-charge-per-booking-intent rules, and handling for uncertain payment outcomes. A viable design persists a pending booking in a transaction, uses an idempotency key for payment, updates state upon confirmation, and applies compensation or reconciliation when needed. Tests must simulate timeouts, DB write failures, retries, and two concurrent requests for the same seats.

## 12. Key Takeaways

- **Operation ordering** affects correctness because failure can strike after any step, even when every individual step computes properly.
- **Partially updated states** must be prevented via atomicity or modeled as valid states with recovery mechanisms.
- **Validate first and compute first** reduces risk within a single object; **transactions** handle durable groups of changes within supported resource boundaries.
- **Isolation, idempotency, outbox, and compensation** address distinct risks of contention, retries, and cross-system communication.
- To evaluate code reliability, verify **invariants, post-failure states, side effects, and recoverability**, not just the happy path.
