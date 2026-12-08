# Side Effects and Atomicity of Operations

## 1. Goal: A Failed Call Does Not Mean All Changes Are Undone

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects *join points* supported by the tool's model, and **advice** adds behaviors such as auditing, logging, measurement, authorization, retry, or caching. An aspect can affect not only the return value, but also **side effects** before, during, and after the target's execution.

Example:

~~~text
Caller -> AuditBefore -> Target
           |              |
        logs event     increases balance
                          |
                          +-> throws exception
                  |
Caller receives exception, yet audit and balance have changed
~~~

**Java exceptions do not automatically roll back state.** A `catch` seeing an error does not prove the business logic performed no writes. An `after-returning` running also does not prove all changes committed durably, because a transaction may sit at an outer layer or asynchronous work may continue after the method returns.

This lesson focuses on three questions:

1. **Which side effects occurred?** DB updates, caches, files, network requests, event deliveries, metrics, mutable fields?
2. **Who is responsible for atomicity?** Advice, transactional resources, domain services, or multi-system coordination workflows?
3. **What is the caller actually promised?** Return value, thrown exception, post-failure state, retryability, idempotency, and observability?

There is no "default AOP atomicity". Around advice can establish a transaction boundary or orchestrate compensation, yet there must be a **real resource mechanism** guaranteeing the claimed property.

## 2. Core Terminology

| Term | Interpretation |
| --- | --- |
| **Side effect** | Observable change beyond a function's pure return value |
| **Join point** | Program location/event where the AOP model allows interception |
| **Advice** | Behavior running before, after, on error, or around a selected point |
| **Proceed** | Forwarding action from around advice to the inner layer/target, per engine API |
| **Atomicity** | A set of changes within a boundary applied as a single unit under a defined guarantee |
| **Commit** | Moment the storage/transaction mechanism confirms changes are recorded |
| **Rollback** | Discarding uncommitted changes within a supporting transaction's scope |
| **Compensation** | A new business action offsetting effects that already occurred |
| **Idempotency** | Repeating the same logical request does not duplicate its defined effect |
| **Unknown outcome** | Caller cannot determine whether a commit occurred or not |
| **Transactional outbox** | Recording event-publish intent in the same DB transaction as data changes |
| **Audit event** | Observation event with specific meaning such as attempted, committed, delivered |
| **Exception safety** | Level of state/invariant preservation when an operation throws |

**Side effects are not inherently harmful**: writing audits, updating transactions, and sending notifications are real needs. The risk comes from attaching the wrong **timing and scope** to an effect, and then interpreting `return/throw` as a guarantee that does not exist.

### 2.1. Typical Categories of Side Effects

- **In-heap:** incrementing counters, mutating fields, adding to collections, updating static caches.
- **Local resources:** writing files, opening/closing sockets, locks, threads, subscriptions.
- **Business storage:** inserting/updating/deleting records, changing balances, setting order states.
- **External systems:** HTTP calls, emails/SMS, payment gateways, message brokers.
- **Observability:** logs, audits, metrics, traces, notifications.
- **Control flow:** retries causing multiple target runs, caches skipping the target, fallbacks turning errors into success returns.

These final side effects can also be produced by the **advice itself**, not just the target.

## 3. Atomicity Is Not Isolation, Durability, or Idempotency

Do not lump all of the following properties under the word "atomic":

| Property | Contract | What It Does Not Prove |
| --- | --- | --- |
| **Atomicity** | Changes inside the commit scope succeed together or none apply per contract | Does not automatically include out-of-scope resources |
| **Consistency** | Domain invariants remain valid | Does not replace proper validation |
| **Isolation** | Concurrent operations do not expose observations violating the promised isolation level | Atomic commit is not necessarily serializable |
| **Durability** | Committed changes survive guaranteed failures | RAM state and Java locks are not durable |
| **Idempotency** | Repeating a logical request does not duplicate the defined result | Does not mean the operation physically ran only once |
| **Compensation** | Adding a business action that offsets state | Not equivalent to undoing atomically/invisibly |

A `synchronized` method coordinates multiple threads entering the same object, yet **does not create a database transaction, does not roll back prior writes on throw, and does not protect across multiple nodes**.

If someone claims "updating balance and audit is atomic", ask **which database transaction they share, which object snapshot they share, or whether they merely share a Java call stack?** Only an actual binding mechanism delivers a guarantee.

## 4. Exceptions Across Advice Do Not Undo Side Effects

Illustrative chain:

~~~text
Caller
  |
  +-> BEFORE: record "attempted"
       |
       +-> AROUND: open scope
             |
             +-> TARGET: mutate state
                   |
                   +-> throw error
             |
             +-> AFTER_THROWING: record failure
       |
  +-> FINALLY: close scope
Caller <- exception
~~~

In this chain, at least **three side effects** may exist: `attempted` audit, target mutation, and `failure` event. When the target throws, they **do not vanish automatically**.

**After-throwing** can learn of exceptional completion at a boundary, yet has no magic mechanism to reverse DB writes, external HTTP calls, or sent emails.

**Finally** is generally suited for releasing locks, restoring `ThreadLocal`, or closing resources. It is also **not automatically a rollback**. If `close()` itself throws, the caller may see the cleanup error instead of the business root cause.

### 4.1. Before Advice Producing Side Effects

If `before` records `ORDER_SUCCESS` before the target runs, the event is false when the target throws. If it records `ORDER_ATTEMPTED`, the meaning may be accurate. **Event names and phases must reflect when the event occurs**, not assume a predicted outcome.

### 4.2. After-Returning Is Not Necessarily Post-Commit

A target returns a normal result while an outer transaction wrapper has not committed yet. If an after-returning advice logs `BUSINESS_COMMITTED` before the outer commit, the event will be false if the commit fails.

Conversely, an advice **outside** the transaction wrapper runs after commit; if it sends an external audit and fails, the caller sees an exception **after business state has committed**.

### 4.3. After-Throwing Is Not Guaranteed to Be Reached

An inner around advice can catch the target's exception and return a fallback, making outer advice see a normal return. Thus an outer after-throwing does not necessarily run even though the target failed; this depends on the **observation boundary**.

### 4.4. `return` Inside `finally` Is Very Dangerous

~~~java
try {
    throw new IllegalStateException("business failed");
} finally {
    // Do not return a result here: returning will mask the earlier error.
}
~~~

This is an illustrative fragment, not a standalone program. If `finally` executes a `return` or throws a new exception, the result the caller receives can diverge completely from the original error.

## 5. Exception-Safety Guarantee Levels

Four levels can be described:

1. **No guarantee:** on error, state may be invalid or what happened may be unknown.
2. **Basic guarantee:** minimal invariants and ownership remain valid; state may have changed.
3. **Strong guarantee:** within a defined scope, a failed operation leaves no observable state changes; like an "all or nothing" within that scope.
4. **No-throw guarantee:** the operation does not let exceptions escape per its contract.

Never ascribe any of these levels automatically to an AOP engine. Every advice must be designed:

- A metrics observer may aim **not to affect the business outcome** when the metrics sink fails.
- An authorization advice may choose **fail-closed** when permissions cannot be verified.
- A transaction advice can provide rollback for properly **enlisted** resources, not for all non-transactional side effects.
- A retry around advice can run the target multiple times: a per-attempt strong guarantee is **not enough** if retries repeat external side effects.

A baseline invariant for observation-only advice is: **caller result/exception and business execution count still follow the contract**, aside from intentional observational side effects.

## 6. Looking by Where the Failure Occurs

| Failure Point | Could Target Have Run? | Could Side Effects Exist? |
| --- | --- | --- |
| Before `proceed` | Not yet, if around has not forwarded | Possibly from before advice |
| Inside target before mutation | Yes | Possibly from outer advice |
| Inside target after mutation | Yes | Very likely including business mutation |
| Inner around throws after target return | Already ran successfully | Target may have committed |
| Outer audit sink throws after commit | May have committed | Business effect and audit intent may exist |
| `finally` close throws | Depends on prior path | Cleanup exception may mask outcome |
| Network timeout on commit | Caller uncertain | May or may not have committed |
| Future completes exceptionally after method return | Method already returned | Async side effects may have partially occurred |

You cannot safely write `catch (Exception e) { retry(); }` without classifying **the error and the commit point**.

## 7. Around Advice and `proceed()` Alter Side-Effect Counts

An around advice can:

- Call `proceed` **once**: normally the target runs once unless an inner wrapper controls otherwise.
- **Skip calling it**: cache hit, authorization deny, or circuit-breaker short-circuit; the target may not run.
- Call **multiple times**: retry/fan-out or bugs can repeat side effects.
- Catch and return a fallback: caller appears to succeed even though the target may have mutated state before throwing.
- Transform exception/result: changes the contract observed by the caller.

Example:

~~~text
RETRY around
  attempt #1 -> TARGET commits -> response timeout
  attempt #2 -> TARGET commits again?
~~~

If the operation is not idempotent, calling `proceed` multiple times can cause duplicate charges or duplicate records. Retry is not "just adding logging"; it alters execution flow and requires checking idempotency.

### 7.1. Hypothetical Transaction Wrapper

~~~text
beginTransaction
try:
    result = proceed
    commitTransaction
    return result
catch originalError:
    rollbackTransactionIfPossible
    rethrow originalError
finally:
    releaseResources
~~~

This is **pseudocode**, not a valid API or recipe for every transaction engine. Consider these cases:

- Whether the target uses the **same connection/transaction**.
- Commit failure leaves state unknown.
- Rollback itself can also fail.
- Semantics of nested transactions or savepoints.
- Whether non-transactional side effects already happened.
- Whether advice ordering puts audit inside or outside the transaction.

Code looking like `begin/proceed/commit` does not prove atomicity exists.

## 8. Java 17 Example: Demonstrating Exceptions Do Not Auto-Rollback

The example below is a **standalone Java 17** program with no external libraries and **does not pretend to perform bytecode weaving**. It tests three different levels:

1. **Unsafe mutation:** state mutates and then the target throws an exception; the caller sees an error yet side effects remain.
2. **In-memory snapshot publication:** prepares new state and publishes `balance`, `idempotency keys`, and `audit events` of one object together under a lock; errors prior to publication do not alter state.
3. **External side effect outside commit:** an external audit sink fails after `Ledger` updated internally; the caller receives an error while business data remains committed **in RAM**.

**Exact boundary:** heap snapshots and `synchronized` demonstrate atomic publication to observers reading through the `Ledger` object; they do **not** guarantee **durability across process crashes**, **distributed atomicity** with remote sinks, or database transactions.

Create the file `AdviceAtomicityDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class AdviceAtomicityDemo {
    static void equal(Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError("expected=" + expected + ", actual=" + actual);
        }
    }

    static final class UnsafeState {
        int balance;
        final List<String> audit = new ArrayList<>();

        void runThenFail() {
            audit.add("AUDIT begin U-1");
            balance += 10;
            throw new IllegalStateException("target failed");
        }
    }

    record Snapshot(int balance, Map<String, Integer> applied,
                    List<String> events) {}

    static final class Ledger {
        private Snapshot state = new Snapshot(0, Map.of(), List.of());

        synchronized String submit(String id, int amount, boolean failBeforeCommit) {
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            Integer previous = state.applied().get(id);
            if (previous != null) {
                if (previous != amount) {
                    throw new IllegalArgumentException("idempotency key conflict");
                }
                return "duplicate:" + id;
            }
            if (failBeforeCommit) {
                throw new IllegalStateException("planned failure");
            }
            Map<String, Integer> applied = new HashMap<>(state.applied());
            applied.put(id, amount);
            List<String> events = new ArrayList<>(state.events());
            events.add("AUDIT committed " + id);
            state = new Snapshot(state.balance() + amount,
                    Map.copyOf(applied), List.copyOf(events));
            return "accepted:" + id;
        }

        synchronized Snapshot view() {
            return state;
        }
    }

    static void sendToExternalAudit(String id) {
        throw new IllegalStateException("external sink unavailable for " + id);
    }

    public static void main(String[] args) {
        UnsafeState unsafe = new UnsafeState();
        try {
            unsafe.runThenFail();
            throw new AssertionError("expected failure");
        } catch (IllegalStateException error) {
            equal("target failed", error.getMessage());
        }
        equal(10, unsafe.balance);
        equal(List.of("AUDIT begin U-1"), unsafe.audit);
        System.out.println("UNSAFE balance=10 audit=1 after exception");

        Ledger ledger = new Ledger();
        try {
            ledger.submit("A-1", 10, true);
            throw new AssertionError("expected failure");
        } catch (IllegalStateException error) {
            equal("planned failure", error.getMessage());
        }
        equal(0, ledger.view().balance());
        equal(0, ledger.view().events().size());
        System.out.println("PRECOMMIT failure balance=0 audit=0");

        equal("accepted:A-1", ledger.submit("A-1", 10, false));
        equal(10, ledger.view().balance());
        equal(List.of("AUDIT committed A-1"), ledger.view().events());
        System.out.println("COMMIT accepted:A-1 balance=10 audit=1");

        equal("duplicate:A-1", ledger.submit("A-1", 10, false));
        equal(10, ledger.view().balance());
        equal(1, ledger.view().events().size());
        System.out.println("RETRY duplicate:A-1 balance=10 audit=1");

        try {
            ledger.submit("A-1", 11, false);
            throw new AssertionError("expected conflict");
        } catch (IllegalArgumentException error) {
            equal("idempotency key conflict", error.getMessage());
        }
        System.out.println("CONFLICT rejected balance=10 audit=1");

        try {
            equal("accepted:B-2", ledger.submit("B-2", 5, false));
            sendToExternalAudit("B-2");
        } catch (IllegalStateException error) {
            equal("external sink unavailable for B-2", error.getMessage());
            System.out.println("EXTERNAL ERROR " + error.getMessage());
        }
        equal(15, ledger.view().balance());
        equal(2, ledger.view().events().size());
        System.out.println("AFTER EXTERNAL failure balance=15 internalAudit=2");
        equal("duplicate:B-2", ledger.submit("B-2", 5, false));
        equal(15, ledger.view().balance());
        System.out.println("RETRY duplicate:B-2 balance=15 internalAudit=2");
        System.out.println("ALL ASSERTIONS PASSED");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 AdviceAtomicityDemo.java
java AdviceAtomicityDemo
~~~

Output **verified by compiling and running**:

~~~text
UNSAFE balance=10 audit=1 after exception
PRECOMMIT failure balance=0 audit=0
COMMIT accepted:A-1 balance=10 audit=1
RETRY duplicate:A-1 balance=10 audit=1
CONFLICT rejected balance=10 audit=1
EXTERNAL ERROR external sink unavailable for B-2
AFTER EXTERNAL failure balance=15 internalAudit=2
RETRY duplicate:B-2 balance=15 internalAudit=2
ALL ASSERTIONS PASSED
~~~

### 8.1. Unsafe Branch: Exception Yet State Changed

`UnsafeState.runThenFail()` records the audit and increases `balance` before throwing `IllegalStateException`. The caller catches the expected error, yet `balance` remains `10`. This is concrete proof that **throwing does not auto-rollback**.

### 8.2. Simulated Pre-Commit Failure

`Ledger.submit("A-1",10,true)` checks validation, then throws `planned failure` **before building and publishing the new snapshot**. Therefore `balance=0` and audit events are empty.

This is a strong guarantee **within `Ledger`'s state scope** for the tested scenario. If code had made a network call or modified another resource beforehand, the snapshot commit would not undo those.

### 8.3. Publishing `balance` and Audit in One Snapshot

`Ledger.submit` creates copies of `Map` and `List`, then places them along with `balance` into a single `Snapshot`. Assigning `state = new Snapshot(...)` happens **once under the `synchronized` monitor**; `view()` uses the same monitor.

Consequently, callers reading via `Ledger.view()` see either the entire prior snapshot or the entire subsequent snapshot, never a new balance paired with an old audit list on the same object. This illustrates **in-memory atomic publication**, not disk durability or DB ACID transactions.

### 8.4. Simple Idempotency

When `A-1` is submitted a second time with amount `10`, `Ledger` returns `duplicate:A-1`, does not increment `balance`, and adds no audit entry. With the same key `A-1` yet amount `11`, `Ledger` throws `idempotency key conflict`.

In real systems, keys must be scoped to **logical operation, tenant/actor scope, request fingerprint, and key retention lifetime**. A single-process in-memory map does not suffice across restarts or multiple nodes.

### 8.5. External Audit Failure After Commit

`Ledger.submit("B-2",5,false)` already updated internal state; next `sendToExternalAudit` intentionally throws `IllegalStateException`. The caller sees the external sink error **after `balance` is already 15**.

Retrying `B-2` with the same key does not add to `balance` again, yet the external event still has not been delivered. Reliability requires an independent delivery mechanism such as **durable outbox + publisher + consumer idempotency**, not merely protecting the business operation.

### 8.6. Example Limitations to Remember

- In-RAM data **is lost on process crash**; `Snapshot` does not replace a database.
- `synchronized` protects only calls through the same object and monitor; it does not cover external sinks.
- `Map.copyOf`/`List.copyOf` create collections unmodifiable at this level; a `record` does not guarantee every object graph is deeply immutable.
- `int` balances are for illustration only; production needs domain money types, overflow checks, and exact formatting.
- The test is single-threaded and does not test throughput or multi-node races.
- The remote sink function in the demo intentionally always fails to show post-commit failures; it is not a real client.

## 9. Why Is Placing Transaction-Related Advice Hard?

Compare two orderings:

~~~text
A: TRANSACTION( AUDIT( TARGET ) )
B: AUDIT( TRANSACTION( TARGET ) )
~~~

In A, audit sits **inside the transaction wrapper on the call stack**, yet participates in the transaction only if it uses the same resource/session/connection or a supported enlistment mechanism. In B, audit wraps the transaction; audit's after code can run after the inner transaction has committed.

Hence **nested precedence** matters but is not enough. You must answer:

- Where is the real transaction opened?
- Where does the real commit happen?
- Does audit write to the same database or send a separate HTTP request?
- If audit is inside the transaction wrapper, does it use the right transaction context?
- If audit sends a message before commit, might consumers see an uncommitted event?
- If audit runs after commit and fails, what outcome does the caller receive?
- If retry wraps transaction, does each attempt get its own transaction?
- If transaction wraps retry, do attempts share a transaction marked rollback-only?

Do not apply a single diagram to every backend. The AOP engine decides only interception paths; transaction semantics live in the actual resources.

### 9.1. A Conceptual Lifecycle Loop

~~~text
begin unit of work
  validate
  mutate business rows
  insert audit/outbox row in same transaction
commit
  |
  +-> publisher sends event post-commit
~~~

This is an **architectural pattern**, not syntax of any specific technology. If business rows and the outbox row share a real transaction, they can commit/roll back together under the DB's guarantees. Still, delivery to a broker or email **is outside the DB transaction** without a dedicated coordination mechanism.

## 10. What Does the Transactional Outbox Solve?

The **dual-write problem** occurs when an operation must both update a database and emit an event to another system:

~~~text
write DB
publish message
~~~

If the DB commits and publishing fails, the DB changed while the message is missing. If publishing occurs before commit, consumers may observe events for data that ultimately rolls back. Simply using `try/catch` eliminates neither risk.

One approach is:

~~~text
BEGIN DB TRANSACTION
   update business data
   insert outbox(eventId, payload, status)
COMMIT

INDEPENDENT PUBLISHER:
   read committed outbox
   publish event
   record/ack delivery progress
~~~

Strength: **business data and publishing intent commit in the same DB transaction**, if truly within the same scope. However:

- The publisher may crash after sending yet before recording ACK; it will **re-send**.
- Consumers must handle idempotency by event ID or appropriate business key.
- An event stored in the outbox does not mean the remote effect has occurred yet.
- Backlogs, retry policies, dead letters, ordering, and poison messages must be monitored.
- Do not claim end-to-end exactly-once merely because an outbox exists.
- Transactions can have an **unknown commit outcome**, requiring key/state verification before retrying.
- A sent notification cannot easily be "undone" merely via a DB rollback.

If an audit is a mandatory condition of commit, persisting **audit intent** in the same transaction is worth considering. Actual external audit delivery can be **eventual delivery**, with designed latency and recovery paths.

## 11. Compensation Differs from Rollback

Normal rollback cancels/discards **uncommitted changes within a supporting transaction**. **Compensation** is a new business action designed to offset consequences **that already happened**.

Example:

~~~text
reserve inventory  -> succeeded
charge account     -> failed
release inventory  -> compensation
~~~

In between the two steps, inventory may have been held. `release inventory` itself can fail, requiring retries or reconciliation. It is not "rewinding time": audits/logs and external effects may already have occurred.

An `after-throwing` advice can trigger compensation, yet must manage:

- Knowing which steps actually committed.
- Idempotency of both actions and compensations.
- Retry counts, counters, and timeouts.
- States like `PENDING_COMPENSATION` or `MANUAL_REVIEW` when compensation fails.
- Preserving the causal chain of the original exception and compensation errors.
- Avoiding claiming the whole workflow was atomic merely by calling an `undo` function.

Especially in payments, a "refund" can be a separate transaction with its own settlement timing and fees, not equivalent to the original transaction never having occurred.

## 12. Retries and "Unknown Whether Committed" Errors

A remote request can commit while the client times out **before receiving the ACK**:

~~~text
Client          Remote service
   |  request       |
   |--------------->|
   |             COMMIT
   |                 |
   |      response lost
   |<--- timeout -----|
~~~

If an around advice retries blindly, the remote service may execute the same logical operation **twice**.

Strategies:

1. Generate a consistent **idempotency key** before all attempts of the same logical operation.
2. At the commit point, store the key and outcome in a sufficiently strong transaction using uniqueness/concurrency controls.
3. If the ACK is lost, query status/outcome by key or retry idempotently.
4. Distinguish same key **same payload** from same key **different payload**.
5. Do not retry validation/authorization failures as transient server errors.
6. Enforce attempt limits, backoff, and deadlines.
7. For external audit delivery, retry delivery **independently of the business operation** when appropriate.

### 12.1. Scope the Key Properly

For instance, a simple key `request-123` can collide between two tenants unless properly namespaced. In production, consider `tenant`, `actor/authority`, `operationType`, payload fingerprint/hash, pending/committed state, and key retention duration.

With two concurrent requests sharing the same key, checking a per-JVM `HashMap` is insufficient if the application runs across multiple nodes. A database unique constraint, compare-and-set, or coordination mechanism with an explicit contract may be required.

### 12.2. Do Not Confuse Retry with Double Weaving

An around advice can be entered once and call `proceed` multiple times; the target executes multiple attempts. This is not necessarily double instrumentation. Maintain separate counters: `logicalRequests`, `attempts`, `businessExecutions`, `businessCommits`, `adviceEntries`.

## 13. Short-Circuiting, Caching, and Side Effects

A cache advice may return **without calling `proceed`**. Thus the target does not run on that path, yet advices outside the cache can still record audits/metrics.

Define events precisely:

| Event Name | Accurate Meaning |
| --- | --- |
| `REQUEST_ATTEMPTED` | Caller attempted the operation |
| `REQUEST_DENIED` | Policy rejected it |
| `CACHE_HIT` | Served from cache, target not necessarily invoked |
| `TARGET_RETURNED` | Target method completed normally |
| `BUSINESS_COMMITTED` | Business effect committed at the defined boundary |
| `DELIVERY_ENQUEUED` | Delivery intent saved; remote receipt not yet promised |
| `DELIVERY_CONFIRMED` | ACK received per receiver contract; insufficient alone to prove exactly-once side effects |

If auditing must record **every API request**, place it so cache hits are observed. If auditing must record **every business commit**, do not emit a commit event just because the cache returned stale/cached data.

Similarly, authorization must cover every critical data-access path: a cache hit must not bypass permissions simply because the cache sits outside the authorization guard.

## 14. Async: Method Return Does Not Equal Task Completion

A Java method can return an incomplete `CompletableFuture`. An `after-returning` advice at the method boundary may execute **before** the task commits or throws.

~~~java
CompletableFuture<String> future = startAsync();
return future;
~~~

This snippet is non-standalone because `startAsync()` is undefined.

If auditing needs **task completion**, attach to the lifecycle of the Future/task:

~~~java
future.whenComplete((value, error) -> {
    if (error == null) recordCompletion(value);
    else recordFailure(error);
});
~~~

`recordCompletion` and `recordFailure` are undefined pseudocode functions. Account for callback semantics, cancellation, exceptional completion, thread switching, and errors thrown by the callback itself.

**In particular:** the task may already have issued external side effects before the caller cancels the Future, because cancellation does not undo all network operations. Using `finally` in advice upon method return also **does not** automatically extend a transaction until the task truly completes.

## 15. Concurrency and Isolation Scopes

A `synchronized` block around reads/updates on **one object** can properly synchronize threads invoking that same object. However:

- It does not synchronize across other JVMs/processes.
- It does not provide crash durability.
- It does not protect network calls or database transactions on other resources.
- A `ThreadLocal` transaction context **does not automatically propagate across all executors/async callbacks**.
- If the target uses another non-enlisted connection, an outer transaction may not encompass the target's writes.

Concurrency bugs to test for:

- **Lost updates** during read-modify-write on shared state.
- **Duplicate key races** when two requests with the same idempotency key arrive concurrently.
- **Cache stampedes** when many threads miss a key simultaneously and invoke the target repeatedly.
- **Write skew** if data constraints span multiple rows under insufficient isolation.
- **Deadlocks** if two advices lock resources in opposite order.
- **Duplicate event delivery** if a publisher retries after a lost ACK.
- **Context leaks** when `ThreadLocal` is not restored/removed in `finally`.

Never conclude a system is safe under concurrent load from single-threaded tests alone.

## 16. Exception Propagation and Advice Errors Masking Root Errors

If the target throws `E1` and an inner advice catches it and throws `E2`, outer advices/callers may see `E2`. If `E2` is an unrelated metrics sink error, that substitution can drop critical rollback/retry signals.

Principles:

1. Observation-only advice should prefer **not altering business errors or results** unless policy requires it.
2. If translating exceptions, preserve the causal chain when appropriate.
3. If cleanup also fails, ensure primary/suppressed exception semantics are understood.
4. Never `return` from `finally`, as it can mask errors or results.
5. Never catch all `Throwable` and silently ignore severe failures.
6. Do not record `BUSINESS_FAILED` simply because a metrics sink failed post-commit; separate **target outcome** from **observation outcome**.
7. If transaction commit fails with an uncertain outcome, record **unknown/pending reconciliation** rather than claiming rollback.

### 16.1. Fail-Open or Fail-Closed?

| Concern | Potentially Suitable Approach | Conditions |
| --- | --- | --- |
| Best-effort metrics/tracing | Sink failure does not break business logic | Requires buffer/drop policy and monitoring |
| Mandatory authorization | Verification failure may deny | Do not let target run when policy cannot be verified |
| Mandatory compliance audit | Write audit intent in transaction or block before mutation | Define durability and commit state properly |
| Email notification | Queue to send post-commit | Accept eventual delivery and retries |
| Cache | Cache failure can fall back to target | Must preserve auth/consistency |
| Retry | Retry only permitted errors | Idempotency and attempt limits |

There is no single choice for every system. If mandatory auditing is supposed to fail-closed, yet code only throws **after the target already committed**, it is not "blocking the entire transaction".

## 17. Integration Testing Side Effects and Atomicity

A unit test on `AuditAdvice.afterThrowing()` can prove the function writes the right log when invoked directly. Yet it does not prove the **real call path**, advice ordering, transaction boundary, or what the caller observes.

### 17.1. Scenario Matrix

| Scenario | What to Verify |
| --- | --- |
| Validation error before mutate | No business commit |
| Error after mutation yet before commit | Rollback/strong guarantee per contract |
| Successful commit | Business state and audit/outbox intent are consistent |
| Before advice throws | Target does not run; before's effects accounted for |
| After advice throws | Caller outcome and committed state may differ |
| Cleanup throws | Primary exception and suppressed errors are right |
| Retry same key/payload | Does not duplicate committed business effect |
| Retry same key, different payload | Rejects conflict |
| Unknown commit outcome | Reconcile/idempotency, no blind retry |
| Cache hit | Target does not run; audit counts accurately |
| Short-circuit deny | Target does not run and no unauthorized side effects occur |
| Multiple retry attempts | Target, commit, and audit counts separated |
| Concurrent same key | Prevents duplicate commit per contract |
| Publisher crashes post-publish pre-ACK | Consumer idempotent or deduplicates |
| Async task fails after method return | Not logged as committed merely on Future return |
| Multi-resource workflow | Compensation/recovery when resources lack a shared transaction |
| Agent/proxy bypass | Verify advice runs at real join points |
| Restart/redeploy | Test durability and recovery with real infrastructure |

### 17.2. Fault Injection at Exact Timing Points

Strong tests intentionally inject faults:

~~~text
before any business effect
after first stage, before commit
during commit
after commit, before response ACK
before external publish
after publish, before delivery ACK
during rollback
during compensation
during resource cleanup
~~~

For each point, state the expected **caller outcome, persisted state, audit/outbox, remote side effects, and retryability**. Asserting only the exception type is insufficient.

### 17.3. Multi-Layer Counting

Distinguish:

- `adviceEntries`: how many times an advice was entered.
- `businessExecutions`: how many times the target ran.
- `businessCommits`: how many times the business effect committed.
- `outboxInsertions`: how many event intents were persisted.
- `deliveryAttempts`: how many times event delivery was attempted.
- `consumerEffects`: how many side effects occurred at the consumer.

One request might have two delivery attempts yet one business commit; or two advice entries while the target ran once. Do not lump them into a single ambiguous `count` metric.

## 18. Real Testing Through Proxies/Weaving

In AOP, there is another prerequisite before examining transaction correctness: **was the advice actually attached to the right join point?**

- For **interface proxies**, callers must hold the proxy. Calling the raw target directly can bypass advice.
- For **subclass proxies**, `final`/`private` methods cannot be overridden like ordinary methods.
- For **bytecode weaving**, verify classes/pointcuts were woven into the actual artifact.
- For **load-time weaving**, the agent/transformer must start at the right time with the right classloader scope; do not assume already-loaded classes are instrumented.
- For **multiple aspects**, precedence determines whether transaction wraps outside or inside audit/retry.

A test directly invoking `advice.handle()` and passing **is not an AOP integration test**. Test the real caller path, negative coverage, return/exception outcomes, and side-effect counts.

**Connection to the Java example in section 8:** that program illustrates state/commit principles and retry; it **does not perform bytecode weaving or dynamic proxying**, so it cannot by itself prove a real pointcut or transaction aspect was applied.

## 19. Practical Design Workflow

1. **List side effects** of every target and advice: heap, DB, network, audit, cache, messages.
2. **Define atomicity boundaries**: which effects must commit/roll back together?
3. **Draw the outer -> inner chain**: where do auth, retry, transaction, cache, audit, and business sit?
4. **Identify the real commit point**: do before/after-returning fire before or after commit?
5. **Choose failure policies**: metrics fail-open, auth fail-closed, audit durable or eventual?
6. **Select resource mechanisms**: DB transaction, staged state, outbox, compensation.
7. **Assign idempotency keys** per logical request; handle same-key/different-payload and concurrency.
8. **Distinguish attempts from commits**; do not infer success solely from normal method return.
9. **Plan for unknown outcomes** on remote timeouts and lost responses.
10. **Design separate retries for event delivery** once business state has committed.
11. **Handle cleanup/`finally`** without masking root errors.
12. **For async**, manage completion and context propagation, not just method return.
13. **Write fault-injection tests** pre/post-commit, publish/ACK, rollback, and compensation.
14. **Integration-test on the real artifact**, verifying proxy/weaver, pointcut scope, and precedence.
15. **Monitor operations**: outbox backlog, duplicate keys, failed compensations, unknown commits, and event delivery lag.

## 20. Common Mistakes

1. **"Target threw, so all side effects were rolled back."** False without an actual mechanism.
2. **"An around advice makes everything atomic by itself."** False: a transaction/resource boundary is required.
3. **"`synchronized` = ACID database transaction."** No; locks are scoped to a JVM/object.
4. **"Logging success in before advice is good enough."** False if the target can fail.
5. **"After-returning is guaranteed to be post-commit."** Not if commit sits in an outer layer.
6. **"After-throwing automatically compensates every change."** Not for external side effects already executed.
7. **"`finally` can roll back a sent email."** No.
8. **"Publishing an event inside a DB transaction rolls back with the DB."** Not if the broker is not in the same transaction.
9. **"Commit timeout = definitely not committed."** No; the ACK may have been lost.
10. **"Retrying every exception is safe."** No: business side effects can repeat.
11. **"Same key with different payload can just be treated as duplicate."** Conflicts must be detected.
12. **"An in-RAM idempotency map works across multiple nodes."** No.
13. **"Outbox automatically guarantees consumers run exactly-once."** No; downstream dedup/idempotency is required.
14. **"Compensation equals atomic undo."** No; it is a new business effect.
15. **"Testing the return value alone suffices."** No; committed state and side effects must be tested.
16. **"Advice running on the same call stack means resources share one transaction."** No.
17. **"Same exception means state did not change."** No.
18. **"Cache hit counts as a target commit."** The target did not necessarily run.
19. **"A Future returning normally proves the task succeeded."** No.
20. **"Catching every `Throwable` increases stability."** It can hide critical errors.
21. **"Logging/metrics are completely side-effect-free."** They perform I/O, can block, throw, or leak data.
22. **"Changing aspect order only changes log order."** It can alter transaction scopes and security.
23. **"`ThreadLocal` transactions automatically follow every async thread."** No.
24. **"A Java lock protects a distributed system."** No.
25. **"Audit failure post-commit means business failed."** Not necessarily; outcomes must be distinguished.
26. **"Rollback or cleanup never throws."** Secondary failures must be tested too.
27. **"`after-returning` is the default spot to log `BUSINESS_COMMITTED`."** Only true if the contract actually places it post-commit.

## 21. Self-Check Questions

**Q1.** The target mutates `balance` and then throws. The caller catches the exception. Does `balance` revert automatically?  
**A:** No. An actual rollback, undo, or transaction must enclose that mutation.

**Q2.** What does `synchronized` around `Ledger` guarantee, and what does it not guarantee?  
**A:** It protects accesses passing through the same monitor within one process; it does not guarantee durability, database atomicity, or multi-node consistency.

**Q3.** Why is an external audit failure after commit dangerous?  
**A:** The caller may receive an exception despite business state having committed and retry, causing duplicate side effects if not idempotent.

**Q4.** Why store a business row together with an outbox record in one DB transaction?  
**A:** To commit both business state and publish intent at the same boundary, without by itself guaranteeing downstream exactly-once delivery.

**Q5.** When a publisher sends an event yet the ACK is lost, what can happen?  
**A:** The publisher may resend; the consumer needs appropriate deduplication/idempotency.

**Q6.** How does compensation differ from rollback?  
**A:** Compensation is a new business operation offsetting consequences that already occurred, which can itself fail and require retries; rollback discards changes within a supporting transaction's scope.

**Q7.** Why might `after-returning` not be post-business-commit?  
**A:** Because an outer wrapper may control the transaction, or async work may still be pending.

**Q8.** What should happen on a retry with the same idempotency key yet a different amount?  
**A:** Reject the conflict per contract rather than silently treating it as the same request.

**Q9.** How can a `finally` block throwing affect the caller?  
**A:** It can mask the preceding exception/result, so a policy is needed to preserve the primary error.

**Q10.** In the demo, why does `PRECOMMIT failure` leave `balance` unchanged whereas `UNSAFE` changes it?  
**A:** The safe demo prepares state and publishes the snapshot only after conditions pass; unsafe mutates state before throwing.

**Q11.** When a task returns a pending `CompletableFuture`, should `BUSINESS_COMMITTED` be logged right when the method returns?  
**A:** No; evidence of actual commit/completion per contract is required.

**Q12.** Does testing an advice method in isolation prove the real transaction pointcut works?  
**A:** No; integration tests through the actual proxy/weaver and real transactional resources are needed.

## 22. Summary

**Side effects and atomicity are part of the overall contract when AOP intercepts an application.** Advice can log audits before the target, retry and re-run the target, catch and return fallbacks, or throw after business state has committed. **Exceptions do not automatically erase side effects**, and an `around` advice does not automatically create an atomic transaction.

Reliable design defines concrete **atomicity scopes**, orders transactions and advice properly, applies idempotency to retries, uses outboxes or coordination mechanisms when emitting external events, and uses compensation/reconciliation when side effects span independent resources. Distinguish **attempt, method return, business commit, and event delivery**, and verify with fault-injection pre/post-commit testing checking both caller outcomes and actual persisted state. Only then do aspects add cross-cutting behavior without unintentionally distorting business results and guarantees.
