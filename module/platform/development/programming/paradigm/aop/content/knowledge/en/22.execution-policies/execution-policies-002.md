# Ordering Between Transactions, Retries, and Result Recording in AOP

## 1. Why does advice ordering determine behavior?

In Aspect-Oriented Programming (AOP), multiple **aspects** can affect the same join point. For example, a business call may simultaneously need:

- **Transaction:** establish a commit or rollback boundary for transactional operations.
- **Retry:** re-execute when encountering errors classified as recoverable.
- **Result recording:** write logs, metrics, audits, or emit events about successes and failures.

Each concern has its own reason to exist, but the **wrapping order** of the advices changes visibility scope, resource lifecycles, the number of business executions, and the meaning of “success”.

Suppose the target behavior is **operation()**. The expression:

~~~text
Retry(Transaction(operation))
~~~

means: retry is on the outside, and each retry attempt enters a new transaction. Conversely:

~~~text
Transaction(Retry(operation))
~~~

means: open one transaction on the outside, then retry multiple times inside that transaction. The two expressions are not equivalent.

This is a notation for modeling wrapping order, **not the declaration syntax of any specific AOP library**. A given AOP tool may use precedence, priority, explicit ordering, or its own weaving rules. You must verify actual runtime order rather than guessing from aspect names or source-file declaration order.

**Learning objective:** given a set of advices and a join point, determine accurately which advice is outer and which is inner; when transactions begin and end; which errors trigger retries; which state is recorded per attempt; and which state is truly the final result.

## 2. Three policies must be defined independently

### 2.1. Transaction policy

A transaction provides a unified boundary for operations on resources participating in that transaction. Normally, success means the transaction **committed successfully**; failure requires handling **rollback** or an uncertain state depending on the system.

A transaction-wrapping advice typically follows the conceptual sequence:

~~~text
transaction advice:
    begin transaction
    try:
        value = proceed()
        commit transaction
        return value
    catch failure:
        rollback if still appropriate
        rethrow failure
    finally:
        release/restore transaction context and resources
~~~

This is a simplification for learning layering. When **commit fails**, some systems have already terminated the transaction, some leave the outcome state uncertain, and a subsequent rollback operation may no longer be valid. Real implementations must follow the contracts of the transaction manager, resource, and commit protocol. Never assume that catching a commit error guarantees no changes were persisted.

Additionally, a transaction covers only actually participating resources. An HTTP call or email sent from inside a database transaction is not automatically rolled back along with database data.

### 2.2. Retry policy

Retry decides **which errors** are retried, **maximum attempts**, wait intervals, deadlines, cancellation, and final error reporting. Retry must preserve the error cause for the caller when no further attempts are allowed.

Example:

~~~text
retry advice:
    for attempt in 1..maxAttempts:
        try:
            return proceed()
        catch failure:
            if failure not retryable:
                throw failure
            if attempt is last:
                throw failure
            wait according to backoff/deadline policy
~~~

Some errors may be transient such as lock contention, deadlocks documented as retryable, or brief connection glitches; syntax errors, invalid data, or violated business invariants usually cannot be fixed merely by calling again. Classification must rely on **the actual system contract and error semantics**, not arbitrarily on exception names.

Retry is not always safe. If the previous attempt already sent a payment or committed successfully but the response was lost, calling again can cause duplicate side effects. Therefore **idempotency** and commit state are a mandatory part of retry design.

### 2.3. Result recording policy

“Result recording” can carry multiple meanings:

- Recording **each attempt**: knowing the first attempt failed and the second succeeded.
- Recording the **final operation outcome**: whether the caller ultimately receives success or error across all attempts.
- Recording the **commit outcome**: confirming whether the transaction committed or failed.
- Recording a **durable audit**: storing required evidence in an appropriate persistent store.
- Emitting a **post-transaction event**: other systems must observe committed changes.

These outcomes are not interchangeable. A failed attempt can occur within a successful operation; a business function returning normally can precede a failed commit; a printed log line is not conclusive proof that a commit occurred.

To record accurately, define **what is being recorded**, **at what point in time**, **the definition of outcome**, **required durability**, and **who handles recording failures**.

## 3. How to read ordering when advices are nested

Each around advice can be pictured as a function taking an inner behavior:

~~~text
Outer(
    Middle(
        Inner(
            operation
        )
    )
)
~~~

Entry path: Outer → Middle → Inner → operation. Normal return path: operation → Inner → Middle → Outer. Exceptions propagate outward in reverse order unless a layer catches and handles or transforms them.

A crucial detail: **the outer layer sees the complete execution of the inner layer**. Thus, if Transaction wraps operation and commits before returning, a result-recording advice outside Transaction can evaluate the commit outcome too; an advice inside Transaction usually does not yet know whether the final commit succeeded.

Diagram:

~~~text
Record(
  Transaction(
    operation
  )
)

entry: Record -> begin -> operation
success exit: operation -> commit -> Record sees success
error exit: operation/commit -> transaction handling -> Record sees failure
~~~

Compared with:

~~~text
Transaction(
  Record(
    operation
  )
)

entry: begin -> Record -> operation
exit: operation -> Record records success -> commit
                                         ^ commit can still fail
~~~

Placing Record inside Transaction can also cause “success” to be logged or recorded before commit, while the transaction may later roll back. For diagnostic logs, this may be acceptable if the event is named “business-returned” or “attempt-finished-before-commit”; for **committed** reporting, that is the wrong boundary.

## 4. Ordering between retry and transaction: a foundational choice

### 4.1. Retry wrapping transaction: each attempt gets its own transaction

~~~text
Retry(
  Transaction(
    operation
  )
)
~~~

Timeline when the first attempt fails with a retryable error:

~~~text
Retry attempt #1
    Transaction T1: begin
        operation -> transient failure
    Transaction T1: rollback/close
Retry decides to try again

Retry attempt #2
    Transaction T2: begin
        operation -> returns
    Transaction T2: commit
Retry returns success
~~~

Meaning:

1. Each attempt gets a fresh transaction boundary, provided the transaction advice actually creates a new scope per contract.
2. Retried errors are observed **after** the transaction layer has handled the failure and returned control outward.
3. If commit executes inside the transaction layer, retry can also observe commit errors propagated outward.
4. A failed attempt does not leave the transaction used by the next attempt stuck in rollback-only or aborted state.
5. Non-transactional side effects must still be managed so retry does not create duplicate results.

This is usually the right structure for retrying **an entire transactional unit of work**, especially when an error renders the current transaction unusable. However, explicit retry conditions, idempotency, and handling uncertain commit outcomes are still needed.

**Key condition:** the Transaction layer must genuinely create an independent transaction for each attempt. If the transaction mechanism implicitly reuses an existing outer transaction, the formal expression above does not prove each attempt has a new transaction. You must check transaction join/create policy and runtime environment.

### 4.2. Transaction wrapping retry: all attempts in one transaction

~~~text
Transaction(
  Retry(
    operation
  )
)
~~~

Timeline:

~~~text
Transaction T1: begin
    Retry attempt #1
        operation -> failure
        Retry catches error
    Retry attempt #2
        operation -> returns
Transaction T1: commit?
~~~

The risk lies not in syntax, but in **transaction state after the first failure**:

- Some DBMSs mark a transaction as aborted after certain errors, so subsequent statements cannot succeed until rollback.
- A transaction manager may mark the transaction **rollback-only**, even when the Retry layer catches the exception. The final commit therefore still fails or rolls back.
- Intermediate state from an earlier attempt may still affect the next attempt if not rolled back to a valid boundary.
- Locks or resources may be held across attempts, increasing wait times and contention risk.

This structure is **not always wrong**: sometimes multiple attempts are designed to share one transaction, or an appropriate savepoint mechanism is used. But never assume “catching the exception leaves the transaction clean as before.” To use it, you must prove every retried error allows continuing the transaction per contract and have an exact rollback/savepoint strategy.

### 4.3. Savepoints and nested transactions

Savepoints can allow rolling back to a state inside the current transaction to retry a step without discarding the entire outer transaction. However:

- A savepoint is not equivalent to an independent top-level transaction.
- Error recovery depends on the error type and resource manager.
- Some errors render the entire transaction uncontinuable, regardless of intent to roll back to a savepoint.
- Side effects outside the transaction are not restored by savepoints.

Choose savepoints when you genuinely want to keep the outer transaction and have proof of runtime support; if the goal is retrying an entire transactional unit, creating a new transaction per attempt is usually the clearer model.

## 5. Where to place result-recording advice?

There is no single Record position right for every purpose. Distinguish **record final** and **record attempt**.

### 5.1. Recording final result after retry and commit

~~~text
RecordFinal(
  Retry(
    Transaction(
      operation
    )
  )
)
~~~

RecordFinal on the outside observes one complete logical processing flow. If Retry finishes successfully after the third attempt and the last transaction commits, RecordFinal records **one success**. If attempts are exhausted or a non-retryable error occurs, RecordFinal records **one failure**.

Because RecordFinal wraps Transaction, “success” can include commit, assuming the transaction wrapper only returns after commit is confirmed.

RecordFinal **does not automatically have per-attempt details** if Retry does not expose attempt counts or there is no inner observer.

### 5.2. Recording each attempt, including transaction outcome

~~~text
Retry(
  RecordAttempt(
    Transaction(
      operation
    )
  )
)
~~~

Every Retry iteration passes through RecordAttempt. RecordAttempt sees that attempt's commit/rollback outcome per Transaction's contract. For instance, if attempt 1 fails and attempt 2 succeeds, there are two records.

If you only place a Recorder here and use total failure records to infer failed operations, the metric will be wrong: an operation can succeed after retry while having one or more failed attempts.

### 5.3. Combining both observation levels

~~~text
RecordFinal(
  Retry(
    RecordAttempt(
      Transaction(
        operation
      )
    )
  )
)
~~~

This is the reference model when **both overall outcome and per-attempt outcomes** are needed:

- RecordFinal records exactly one operation outcome at the end.
- RecordAttempt records each attempt's outcome after transaction handling.
- Transaction owns begin/commit/rollback of the attempt.
- Retry decides whether to issue another attempt or stop.

Example where attempt 1 fails and attempt 2 succeeds:

~~~text
attempt=1 outcome=failure   (transaction T1 rollback)
attempt=2 outcome=success   (transaction T2 commit)
operation outcome=success   (retry finished)
~~~

The **attempt=failure** record does not contradict **operation=success**, because they describe two different counting units.

If metrics separate the two levels, name them clearly such as `operation_attempts_total` and `operations_total` (illustrative names); do not sum them together as “failed requests”.

### 5.4. Recording inside a transaction: when is it valid?

~~~text
Transaction(
  Record(
    operation
  )
)
~~~

Record sees the operation return before seeing commit. This position makes sense if the purpose is diagnostic *business returned* logging, observing pre-commit events, or writing a business record **in the same transaction** so it rolls back together with the primary data.

However, an audit written in the same transaction will roll back if the transaction rolls back; it **cannot** serve as a durable record for all failures. If failure audits must survive even when the main transaction rolls back, you must use an independent durable storage mechanism and consider consistency/security, rather than just renaming the advice to audit.

## 6. Runnable Java 17+ example: complete recording order

The following code **simulates an around-advice chain using plain Java wrappers**, not a database transaction implementation or weaving mechanism. The Transaction wrapper only prints begin/commit/rollback to make ordering clear; the first attempt intentionally throws a transient error, and the second succeeds.

Create file **AdviceOrderDemo.java**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class AdviceOrderDemo {
    @FunctionalInterface
    interface Work {
        String run();
    }

    static final class TransientFailure extends RuntimeException {
        TransientFailure() {
            super("temporary problem");
        }
    }

    static final AtomicInteger TRANSACTIONS = new AtomicInteger();

    static Work transaction(Work next) {
        return () -> {
            int id = TRANSACTIONS.incrementAndGet();
            System.out.println("tx " + id + " begin");
            try {
                String result = next.run();
                System.out.println("tx " + id + " commit");
                return result;
            } catch (RuntimeException failure) {
                System.out.println("tx " + id + " rollback");
                throw failure;
            }
        };
    }

    static Work retry(Work next, int maxAttempts) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        return () -> {
            for (int attempt = 1; attempt <= maxAttempts; attempt++) {
                System.out.println("retry attempt=" + attempt);
                try {
                    return next.run();
                } catch (TransientFailure failure) {
                    if (attempt == maxAttempts) {
                        throw failure;
                    }
                }
            }
            throw new AssertionError("unreachable");
        };
    }

    static Work recordAttempt(Work next) {
        return () -> {
            try {
                String result = next.run();
                System.out.println("attempt outcome=success");
                return result;
            } catch (RuntimeException failure) {
                System.out.println("attempt outcome=failure");
                throw failure;
            }
        };
    }

    static Work recordFinal(Work next) {
        return () -> {
            try {
                String result = next.run();
                System.out.println("operation outcome=success");
                return result;
            } catch (RuntimeException failure) {
                System.out.println("operation outcome=failure");
                throw failure;
            }
        };
    }

    static Work flakyBusiness() {
        AtomicInteger calls = new AtomicInteger();
        return () -> {
            int call = calls.incrementAndGet();
            System.out.println("business invocation=" + call);
            if (call == 1) {
                throw new TransientFailure();
            }
            return "OK";
        };
    }

    public static void main(String[] args) {
        Work operation = recordFinal(
                retry(
                        recordAttempt(
                                transaction(flakyBusiness())),
                        3));

        String result = operation.run();
        System.out.println("caller result=" + result);
    }
}
~~~

Run:

~~~bash
javac AdviceOrderDemo.java
java AdviceOrderDemo
~~~

Exact stdout:

~~~text
retry attempt=1
tx 1 begin
business invocation=1
tx 1 rollback
attempt outcome=failure
retry attempt=2
tx 2 begin
business invocation=2
tx 2 commit
attempt outcome=success
operation outcome=success
caller result=OK
~~~

The output illustrates what to observe:

1. Retry is outside Transaction: attempt 1 uses T1, attempt 2 uses T2.
2. RecordAttempt sits outside Transaction: logs failure **after rollback** and success **after commit** of the wrapper.
3. RecordFinal sits outside Retry: logs only one final success, despite the earlier transient failure.
4. Retry catches `TransientFailure` specifically. Other `RuntimeException`s propagate immediately without unconditional retry.
5. RecordAttempt and RecordFinal rethrow errors without altering the target behavior's outcome.

In a real system, commit can throw exceptions, rollback-only or uncertain outcomes can occur; this simulated wrapper does not replace a transaction manager. Simple logging also does not guarantee durable auditing or “exactly once”.

## 7. Failure mechanics by origin

### 7.1. Error inside the business method

If operation throws before commit:

~~~text
RecordFinal -> Retry -> RecordAttempt -> Transaction -> operation throws
Transaction handles rollback
RecordAttempt records failed attempt
Retry classifies failure, either repeats or rethrows
RecordFinal records final outcome after Retry finishes
~~~

If the error is not retryable, no new attempt is created. If retryable and budget remains, Transaction repeats in a new attempt. Regardless of retry's decision, final result recording must reflect the state the caller actually receives from the entire composition.

### 7.2. Error at commit

Sometimes operation **has returned normally**, yet transaction commit fails. If Record sits inside Transaction, it already recorded success prematurely. If RecordAttempt sits outside Transaction, it sees the commit error propagated by the wrapper.

However, a **commit exception does not guarantee rollback**. For example, the confirmation response may be lost after the storage system already finished committing. Blindly retrying the entire operation here can create duplicate records or side effects.

Handling depends on the resource manager and commit protocol: use an idempotency key, unique business key, state lookup via a stable request ID, or reconciliation. In logs, the outcome may need an **unknown/in-doubt** status instead of forcing it into a definitely-rolled-back failure.

### 7.3. Error during rollback

Rollback can also fail. Information about both the **initial business error** and the rollback error must be preserved for diagnostics. Do not arbitrarily replace the original error with an error thrown during logging or cleanup.

In Java, when using standard resource-closing mechanisms, secondary exceptions can be recorded as suppressed exceptions; combining business and rollback exceptions depends on the transaction API. Advice must have an explicit policy preserving error causes.

### 7.4. Error in recording advice

If a recorder inside Retry throws an exception, Retry may accidentally treat a **telemetry** error as an operation error and trigger another attempt. Simply getting layer order right is not enough; the recorder must be defined as:

- **Best effort observation:** logging/metric failure does not change the business outcome; catch and handle observer errors per diagnostic policy.
- **Required durable write:** audit write failure is a real operation failure; design transaction placement, retry, and durability guarantees explicitly.

Do not leave an arbitrarily throwing recorder inside Retry without considering that throwing will re-invoke business logic.

### 7.5. Permanent errors, timeouts, and cancellation

An invalid-data error should normally stop immediately. A timeout may mean **waiting for the result expired**, not proof that the underlying operation stopped; cancellation may also merely cancel waiting. Before retrying, you must know whether the previous attempt might still be running, might commit, and might produce side effects.

If there is an overall deadline, all backoff intervals and attempt durations must fit within that budget; do not simply increase attempt counts and extend the operation indefinitely.

## 8. Retry is only safe when effects have anti-duplication mechanisms

The order `Retry(Transaction(operation))` isolates transactions per attempt **if the transaction manager genuinely creates a new scope**, yet **does not** automatically prevent side effects elsewhere. In particular, the first attempt may have committed a payment while the response was lost; the next attempt will create a second effect unless the backend recognizes the same **logical operation**.

~~~text
attempt=1  charge(key=PAY-104) → committed; response lost
attempt=2  charge(key=PAY-104) → return prior receipt; NO new charge
~~~

Safety requires an **idempotency key preserved across attempts**, proper tenant/operation scoping, payload fingerprint checking when reusing a key, and sufficiently **atomic, durable** state storage where the effect is owned. Trace correlation IDs and observation attempt IDs are **not automatically** deduplication keys.

The core lesson here is **advice ordering and result-recording points**: the recorder must distinguish attempt from operation, and uncertain commit errors must be reconciled before retrying. For HTTP/email/messaging outside the DB transaction, apply deduplication, outbox, or contractual coordination; DB rollback does not automatically revoke those effects.

## 9. Durable result recording after commit

A console log line, a metric counter, and a database audit record have **different guarantees**:

| Recording type | Where can it be recorded? | What must be understood |
| --- | --- | --- |
| Per-attempt diagnostic log | After Transaction in RecordAttempt | Records transient errors too; logs can be lost or duplicated depending on pipeline |
| Final outcome metric | After Retry in RecordFinal | One operation has one outcome; do not treat attempt failure as operation failure |
| Audit as mandatory business data | Inside appropriate transaction or designed durable mechanism | Durability and rollback follow the data contract |
| Post-commit published event | After commit confirmation or via outbox | Cannot guarantee single publication merely by calling a callback after commit |
| Failure audit that must survive rollback | Durable channel independent of the rolled-back transaction | Must define reliability, access control, and failure handling of this channel |

### 9.1. Why does “write after commit” still have a gap?

Consider:

~~~text
commit database -> process crash -> publish event
~~~

The database committed, but the event was not sent. Reversing the order:

~~~text
publish event -> process crash -> database rollback
~~~

The event reached elsewhere even though the transaction did not commit. Merely reordering the two calls **does not create atomicity** across two independent systems.

### 9.2. Transactional outbox

If committed data must eventually produce a message, a transactional outbox can be used:

~~~text
Within the same database transaction:
    update business data
    save outbox record with unique event ID
    commit together

After commit:
    publisher reads outbox
    sends message
    marks sent status reliably
    retries sending when needed

Consumer:
    process idempotently / deduplicate by event ID
~~~

Outbox narrows the gap between business data and event emission intent, though the publisher may send **multiple times** if it crashes between sending and marking sent. Hence the consumer needs deduplication or an equivalent protocol. “Exactly once” does not appear automatically just by having an aspect and an outbox.

**Note:** outbox is an infrastructure-business strategy, not an inherent feature of every advice. An aspect can enforce policy, while outbox writes need the right transaction, schema, and delivery mechanism.

## 10. Observing attempts and operations for accurate statistics

Suppose 100 operations arrive at the system. 20 operations have to retry once; of those 20, 18 eventually succeed and 2 fail.

Then the metrics can be:

| Metric | Interpretation |
| --- | --- |
| operations_total | 100 original operations |
| operations_failed_total | 2 ultimately failed operations if the remaining 80 all succeeded |
| attempts_total | 120 attempts |
| attempts_failed_total | At least 20 first attempts failed; exact total also depends on retry attempt outcomes |
| retries_total | 20 additional attempts |

These hypothetical numbers distinguish counting units. Do not use `attempts_failed_total` as the user-facing final error rate. Retry rate can be computed from operations with attempts > 1, while final error rate comes from RecordFinal.

Latency also has two definitions:

- **Attempt duration:** duration of one Transaction + operation, possibly including commit/rollback.
- **Operation duration:** time from entering RecordFinal until all retries finish, including backoff if the policy has backoff.

The same operation can have fast attempts yet a long total operation. Metrics should use stable labels such as operation, outcome, and normalized `error_class`; do not use high-cardinality correlation IDs or idempotency keys as metric labels.

A log record should reflect scope, for example:

~~~text
event=attempt.finished operation=placeOrder attempt=2 outcome=success tx=committed
event=operation.finished operation=placeOrder attempts=2 outcome=success
~~~

Avoid logging sensitive data just for correlation; use controlled IDs and data.

## 11. Interaction with timing and retry limits

A retry policy needs more than `maxAttempts`:

1. **Backoff:** pause between attempts, possibly growing exponentially; add jitter when many clients risk retrying together.
2. **Total deadline:** time limit for the whole operation, not just each attempt.
3. **Per-attempt timeout:** prevents a single attempt from hanging; resource behavior after timeout must be understood.
4. **Error classification:** retry only with evidence of transient error and safe repeatability.
5. **Cancellation:** stop issuing new attempts if the operation was cancelled or the thread was interrupted per contract.
6. **Retry budget:** cap extra work to avoid overloading a failing downstream service.

If retry advice uses `Thread.sleep` for backoff in a synchronous API, handle `InterruptedException` properly (usually restoring the interrupt flag and terminating retry or propagating the signal per contract), instead of swallowing the interrupt. In asynchronous APIs, use a corresponding non-blocking scheduler.

**Specifically avoid keeping a transaction open during backoff** just because Transaction sits outside Retry. Long transactions hold locks and resources, worsening the original cause of failure.

## 12. Return values, exceptions, and business states

Advice often relies on return/throw, yet not every business failure is represented by an exception:

~~~text
operation() -> Result(status = DECLINED)
~~~

If Transaction treats normal return as commit condition and Recorder treats return as success, the system may both commit and log “success”, even though the business outcome was declined.

The contract must be aligned:

- **Technical success:** the method or transaction completes per protocol without technical error.
- **Business outcome:** APPROVED, DECLINED, NOT_FOUND, PARTIAL… depending on domain.
- **Final delivery outcome:** whether the caller receives a result or error, which may differ from underlying system state in timeout/lost-response cases.

If a `DECLINED` result requires rollback, the business/transaction adapter must have an explicit policy. If `DECLINED` is a valid state to persist, committing may be right. Do not assume every “false” value must roll back or every return is business success.

The same applies to retry: retry a business result only when the contract explicitly allows it; do not default to retrying all exceptions or all non-success status codes.

## 13. Transaction propagation, outer transactions, and actual order

Even when a design looks like `Retry(Transaction(operation))`, the outcome also depends on transaction policy when an outer transaction already exists:

~~~text
External transaction T0
    -> RecordFinal
       -> Retry
          -> Transaction wrapper
             -> operation
~~~

If the Transaction wrapper simply joins T0, every attempt may remain in T0. To start a new transaction per attempt, you must configure/implement the appropriate policy with the transaction manager and evaluate the consequences of separating transactions.

Also distinguish:

- **Nested transactions** may use savepoints and still belong to one top-level transaction.
- **Independent/new transactions** can commit separately and do not automatically roll back with the outer transaction.
- **Distributed transactions** or multiple resources may have differing commit states.
- **Non-transactional resources** are not covered merely because code runs between begin and commit.

Do not treat advice names, annotations, or source-file ordering as proof of real boundaries. Verify scope and outcomes at runtime.

## 14. What happens when many aspects stack together?

A pointcut may simultaneously be affected by retry, transaction, cache, authorization, correlation, timeout, and result recording. Their order must then be determined together.

Example:

~~~text
CorrelationScope(
  RecordFinal(
    Authorization(
      Retry(
        RecordAttempt(
          Transaction(
            operation
          )
        )
      )
    )
  )
)
~~~

This example only illustrates how to read ordering, **not a single prescribed order** for authorization. Some systems check authorization once, others re-check per attempt; the choice affects semantics, cost, and safety.

Similarly, if Cache sits outside Transaction, a cache hit may prevent Transaction from running; that may be right when no update is needed, but wrong if auditing or invariants require passing through a transaction. If timeout sits outside Retry, it usually acts as an operation-wide deadline; if inside, timeout may apply per attempt. If correlation sits inside Retry, each attempt might accidentally get a new correlation ID; if outside, it can keep a shared ID and create per-attempt IDs.

**Lesson:** draw the complete wrapping chain for the actual join point rather than evaluating each aspect in isolation.

Additionally, in some AOP styles, advice applies only to join points actually woven or dispatched through the interception mechanism. Self-calls within the same object, methods outside pointcut scope, or calls bypassing interception may not trigger advice depending on the tool. Verify actual call paths before trusting that transaction/retry/record are active.

## 15. Asynchrony changes the “completion” boundary

If a method returns a `CompletableFuture` or an async handle, around advice based on **method execution** may finish as soon as the method returns the handle while work is still running.

~~~text
RecordFinal(
  Retry(
    Transaction(
      methodReturningFuture
    )
  )
)
~~~

That expression **does not prove** the transaction stays alive until the future completes, does not prove retry observes errors occurring later, and does not prove RecordFinal sees the final outcome. If `methodReturningFuture` returns a future normally and the future later completes exceptionally, advices keyed to synchronous return/throw may have already reported “success” prematurely.

To apply policies to genuinely asynchronous tasks, define:

- **Operation boundary:** future completion, final callback, or terminal signal published by the API.
- **Transaction boundary:** which resource and thread execute the work; when the transaction opens/closes, and who owns it.
- **Retry boundary:** whether each new attempt creates new work and resources or merely retrieves an old handle.
- **Recorder boundary:** record final outcome after contractual completion, not just after returning the future.
- **Context propagation:** correlation, cancellation, and transaction context must have appropriate propagation; never assume `ThreadLocal` transfers automatically to another executor.

A thread-bound transaction cannot arbitrarily be kept open across callbacks on arbitrary threads merely by delaying return. The design needs a transaction mechanism that genuinely supports the execution model in use, or must place the transaction around the work executing on the worker.

## 16. Conditions to guarantee each result is recorded once

Even with RecordFinal outside Retry, a call may be retried by a client or queue system, causing the entire composition to run again. Thus “one RecordFinal per invocation” **differs** from “one durable record per global business action”.

There are at least three guarantee levels:

1. **One callback per advice invocation:** code the scope properly so callbacks/observers do not fire twice unintentionally.
2. **One logical outcome per execution:** the outermost recorder records only after Retry finishes; avoid recording final inside each attempt.
3. **One durable business record across retries/restarts:** use a business identifier key, transaction, unique constraint, durable state, and corresponding deduplication workflow.

If the system needs failure auditing **and** success auditing even across process crashes, a log statement in `finally` does not guarantee it. You need a storage and confirmation mechanism verifiable after crashes.

## 17. Testing order: verify events, not just the return value

A final “OK” result is not enough to prove advices are ordered properly. You must verify the **event sequence** and transaction state.

| Test scenario | Expectation of the reference model |
| --- | --- |
| Succeeds on attempt 1 | One transaction commit, one attempt success, one final success |
| Attempt 1 retryable error; attempt 2 succeeds | T1 rollback, T2 begin/commit; two attempt records, one final success |
| Non-retryable error | No next attempt; appropriate rollback, one final failure |
| Exhausts maxAttempts | Call count does not exceed budget, final failure recorded once |
| Error at commit | Attempt reflects commit failure/uncertain; no false committed success |
| Best-effort recorder error | Does not accidentally trigger business retry |
| Mandatory recorder fails | Error handled per durability and transaction contract |
| Retry after lost commit response | No duplicate side effects thanks to idempotency/reconciliation |
| Pre-existing outer transaction | Verify whether new transaction or joined existing transaction actually occurred |
| Call returning a future | Do not equate returning the handle with logical completion |

A useful technique is injecting a fake/stub capable of recording event order:

~~~text
events = [
  "retry-1",
  "tx-begin-1",
  "business-fail",
  "tx-rollback-1",
  "attempt-fail",
  "retry-2",
  "tx-begin-2",
  "business-ok",
  "tx-commit-2",
  "attempt-success",
  "operation-success"
]
~~~

What matters here is **ordering relations and occurrence counts**. In practice, add integration tests with the real transaction manager and database to confirm rollback-only, locking, commit failures, and propagation settings. A log-printing fake cannot prove real database transaction behavior.

## 18. How to make decisions when designing execution policies

When preparing multiple advices for an operation, answer in order:

1. **What is the unit of retry?** A single statement, a business operation, or an entire transaction?
2. **Does each attempt need a new transaction?** If yes, ensure the transaction boundary is actually re-created.
3. **Which errors are retryable?** Classify by contract, recoverability, and idempotency.
4. **What is the success condition?** Normal return, valid business result, confirmed commit, or downstream confirmation?
5. **Record per attempt or only final?** If both, use recorders at two layers with distinct event names.
6. **How durable must records be?** Diagnostic logs/metrics, mandatory audits, and post-commit events require different designs.
7. **Are there non-transactional side effects?** Payments/emails/messages need idempotency or dedicated mechanisms.
8. **Is there an outer transaction?** Examine propagation, nested transactions, savepoints, and rollback-only state.
9. **Is the join point truly instrumented?** Verify precedence, weaving, call paths, and async boundaries.
10. **How are in-doubt commits handled?** Avoid blind retry; use reconciliation when outcomes are unknown.
11. **What if an observer fails?** Define best effort vs. mandatory, avoiding turning log errors into unintended business retries.
12. **Can the event sequence be observed directly?** Use tests verifying attempt count, commit count, final record count, and durations.

## 19. Common mistakes and fixes

**Mistake 1: Transaction wrapping Retry while expecting a new transaction per attempt.** This is a boundary error. Place Retry outside the transaction-creating wrapper, or use an explicit per-attempt transaction mechanism with an equivalent contract, then verify in integration tests.

**Mistake 2: Recording business success before commit.** A result-recording advice inside Transaction sees the operation return before knowing commit outcome. Log “returned” if only measuring invocation; if “committed” is needed, place the observer where it sees commit or use a reliable post-commit mechanism.

**Mistake 3: Recording final failure on every failed attempt.** The user might still receive success after retry. Separate RecordAttempt and RecordFinal, recording final outcome only after Retry.

**Mistake 4: Retrying every RuntimeException.** This can retry data errors, business violations, and errors from the logging system itself. Restrict error types, max attempts, backoff, deadline, and idempotency.

**Mistake 5: Assuming database rollback recalls non-database side effects.** Emails or payments from attempt 1 can persist after rollback; attempt 2 may duplicate effects. Use outbox, idempotency keys, deduplication, or proper orchestration.

**Mistake 6: Assuming a commit error proves the operation never committed.** Commit responses can be lost. Distinguish certain failure from unknown state and use status checks/reconciliation.

**Mistake 7: Placing a throwing recorder inside Retry without separating error sources.** A telemetry error can re-execute the operation. Define best-effort recorders or catch recorder errors separately; if mandatory, design its transaction and retry independently.

**Mistake 8: Using attempt failure metrics as operation failure rate.** Measure both levels and keep denominators consistent.

**Mistake 9: Retrying inside a transaction while waiting through long backoff.** Transactions can hold resources/locks and amplify load. Prefer releasing the transaction after each attempt when policy calls for a new transaction.

**Mistake 10: Ignoring asynchronous contracts.** A method returning a future does not mean the task finished. Apply transaction, retry, and recorder to the task's actual logical lifecycle and execution unit.

## 20. Self-check scenarios

**Scenario A.** An operation throws a transient error on the first attempt, then returns success on the second. With `RecordFinal(Retry(RecordAttempt(Transaction(operation))))`, how many records are produced?

**Answer:** two attempt-level records (one failure, one success) and one operation-level record (success). There are two separate transactions if the wrapper genuinely creates a new one each time. Final success appears only after the successful attempt's commit is confirmed.

**Scenario B.** `Transaction(Retry(operation))` receives an error causing the database to mark the transaction aborted. Retry catches the error and immediately calls again in the same transaction. Is the next call guaranteed to run successfully?

**Answer:** no. Retry swallowed the exception without restoring the transaction to a valid state. Roll back the transaction and create a new one, or use a recovery/savepoint mechanism truly supported by the resource.

**Scenario C.** Operation updates the database and sends an email before commit. Attempt 1 sends the email successfully, then a DB error rolls back; the next attempt retries. What is the risk?

**Answer:** the email may be sent twice because email does not participate in DB rollback. Design idempotency, transactional outbox, or a strategy separating side effects per contract.

**Scenario D.** The business method returns normally, but commit throws an error. A recorder right inside the transaction wrapper already logged “committed”. Is that right?

**Answer:** wrong. An inner recorder only knows the business method returned, not that it committed. Observe transaction outcome on the outside or log an event accurately described as “business returned”.

**Scenario E.** A log exporter becomes temporarily unreachable, RecordAttempt throws, and Retry re-invokes business logic. Where is the design flaw?

**Answer:** telemetry error sources were mixed with business error sources for retry. Define explicit best-effort/mandatory policy and prevent log errors from triggering unexpected business repetition.

**Scenario F.** Attempt 1 committed, but the client timed out and resent the same idempotency key. What does safe retry require?

**Answer:** idempotent handling on the execution side, such as a durable unique key returning the existing result; timeout is not proof of rollback. Reconciliation may be needed if the outcome is undetermined.

## 21. Technical conclusion

Aspect ordering is part of the **execution contract**. For synchronous business logic with full-transaction retry, a clear reference structure is:

~~~text
RecordFinal(
  Retry(
    RecordAttempt(
      Transaction(
        operation
      )
    )
  )
)
~~~

This structure lets each attempt pass through a transaction according to the transaction-creation policy; the recorder inside retry logs each attempt **after transaction handling**, and the outermost recorder logs the **final** outcome after all retries. Correctness still depends on which errors are retried, commit status, idempotency, recording durability, transaction propagation, and asynchronous execution boundaries.

When designing, always state clearly **what is repeated**, **what is committed**, **when something counts as success**, and **whether each record represents an attempt or an operation**. Then verify the event sequence on the real implementation.