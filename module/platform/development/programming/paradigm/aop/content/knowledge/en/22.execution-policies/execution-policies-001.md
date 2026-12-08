# Placing Transaction Boundaries with Advice Based on Platform Capabilities in AOP

## 1. The problem: transactions are a cross-cutting call policy

In Aspect-Oriented Programming (AOP), many business methods share the same policy: before executing a unit of work, a transaction must be opened or joined; when execution succeeds, it is committed; when an error covered by the rollback policy occurs, uncommitted changes are rolled back. Repeating this code in every method mixes business logic with transaction coordination, making it hard to test and easy to miss error paths.

**Transaction demarcation** is the exact definition of a transaction's **start**, **participation scope**, **completion**, and **completion owner**. An *around advice* can place that policy around a call to a target method (*join point*):

~~~text
Caller
   |
   v
[ Transaction advice ]
   | - select policy
   | - begin/join transaction
   v
[ Business method ]
   | - invoke participating resources
   v
[ Transaction advice ]
   | - commit, rollback, or leave transaction according to role
   v
Caller receives value / exception
~~~

However, **advice does not itself provide a transaction manager, isolation, rollback, or data recovery capability**. AOP is only a mechanism for applying a policy at a program boundary. Whether a transaction actually takes effect depends on the AOP platform's ability to intercept calls, the transaction manager, support from resources (databases, messaging systems, etc.), and the synchronous/asynchronous contract of the API.

This lesson focuses on general AOP, from conceptual foundations to advanced limitations when applying transaction policies with advice, independent of any specific application framework.

## 2. First, define what “transaction” means

A transaction is normally expected to provide ACID properties within the scope supported by the resource:

- **Atomicity:** changes within the same transaction succeed as a single unit or are rolled back according to contract.
- **Consistency:** data constraints remain preserved across valid state transitions; the application must still enforce business rules.
- **Isolation:** the degree to which concurrent transactions can observe each other's changes depends on the actual isolation level.
- **Durability:** after a successful commit, the resource guarantees durability according to its configuration and contract.

Not every operation can be rolled back: an HTTP call already sent, an email already dispatched, or a file already pushed to an external service **does not automatically reverse** just because the database rolls back.

Three layers of responsibility must be distinguished:

| Layer | Responsibility | Should not claim |
| --- | --- | --- |
| **AOP/advice** | Choose where to apply the policy, call begin/commit/rollback, classify outcomes, and preserve call semantics | Does not turn non-transactional operations into atomic ones |
| **Transaction manager / coordinator** | Create, bind, suspend, resume, commit/rollback transactions; manage state | Does not automatically enlist every external resource |
| **Resource/participant** | Perform data access and real transaction mechanics per connection/session/transaction | Does not share transactions with other resources without an appropriate protocol |

If a platform only has an AOP mechanism to intercept calls without a transaction manager or transaction-capable resource, advice can still log or block operations, but **cannot guarantee a real transaction** merely through simulated `begin()` and `commit()` calls.

## 3. Why is *around advice* the best fit?

Different types of advice have different capabilities:

| Advice type | Timing information | Suitable role |
| --- | --- | --- |
| Before | Before the target method | Policy checks, context initialization when supported by the platform |
| After returning | When the target method returns normally | Record return, potentially close scope if owning the transaction and lifecycle is clearly defined |
| After throwing | When the target method throws synchronously | Record exception, mark rollback according to policy |
| After/finally | After the call finishes regardless of outcome | Clean up context; do not assume every outcome commits |
| **Around** | Wraps calling `proceed()` and receives outcome | Full begin/participate → proceed → commit/rollback → cleanup |

Around advice is useful because it retains control over **whether to invoke the target**, **when to invoke it**, **what state to hold across the call**, and **how to handle both return and throw paths**. In a typical transaction design, advice should ensure:

1. Select the transaction policy before `proceed()`.
2. If a new transaction is needed, ask the manager to create one; if a transaction is already active, determine whether to join or separate it according to propagation policy.
3. Bind the transaction context to the right resource and execution scope.
4. Call `proceed()` **exactly once** on the normal path, unless the policy contract explicitly includes retry.
5. On success and if the advice owns the transaction: commit, and handle commit failure.
6. On exception: decide whether to rollback or commit according to policy and ownership level.
7. Unbind the transaction context, release or return the connection, restore any suspended transaction, and never mask the original error.

**Do not equate “the advice ran” with “the transaction was applied by the resource.”** Whether the connection actually participates in the transaction determines whether rollback/commit affects data.

## 4. Call boundaries must match the intended business boundary

A transaction policy must clearly define the **unit of work**. For example, transferring money between two accounts in the same database:

~~~text
transfer(A, B, amount)
   ├── check that A has sufficient balance
   ├── debit A's balance
   ├── credit B's balance
   └── record change history
~~~

If this entire operation must succeed or fail together, a single transaction can wrap `transfer(...)` **if all three changes are executed through the same transaction-participating resource**. Conversely, if separate transactions are placed on `debit()` and `credit()` independently, the debit commit may already have happened when the credit step fails; two independent transactions do not automatically form one atomic unit.

When choosing a method join point, distinguish:

- **Method-level boundary:** before/after a method call. Easy to understand, but may be too small, too large, or bypass the interception mechanism.
- **Use-case boundary:** wraps an entire business operation requiring consistency. Usually the right point to select as a transactional method.
- **Resource boundary:** the actual connection/session/transaction. The resource lifecycle must match the wrapped method.
- **Cross-system boundary:** spanning multiple services/resources. A single method-level advice is insufficient to guarantee distributed atomicity.

A transaction spanning multiple target calls does not necessarily mean a new transaction for each call. If child calls need the same consistency unit, the transaction manager must support an appropriate context-joining/merging mechanism.

## 5. AOP platform capabilities determine effective scope

“AOP can attach advice” does not mean “every call path is intercepted.” Whether a method is actually instrumented depends on the technique:

| AOP mechanism | Where can it intercept? | Consequence for transaction boundary |
| --- | --- | --- |
| **Manual decorator** | Calls that actually go through the wrapper object | Calling the underlying object directly bypasses advice |
| **Interface-based dynamic proxy** | Calls through the proxy to supported interface methods | Methods outside the interface or direct internal calls are usually not intercepted |
| **Subclass-based proxy** | Overridable methods subject to language/runtime limits | `final`, `private` methods, constructors, visibility, and class design may restrict interception |
| **Bytecode weaving** | Join points supported by the weaver and configuration | Scope can be broader than proxies, but depends on build/load-time instrumentation and pointcuts |
| **Instrumentation/runtime agent** | Points the runtime allows transforming and hooking into | Subject to class loader, module access, instrumentation order, overhead, and compatibility constraints |

For example, with a proxy:

~~~java
class AccountOperations {
    public void outer() {
        inner(); // Direct call on this, does not go through the outer proxy
    }

    public void inner() {
        // Work requiring a transaction.
    }
}
~~~

This is an illustrative snippet, not a standalone program. If only `inner()` is proxy-instrumented and `outer()` calls `this.inner()`, that call usually **does not pass through the proxy**, so advice on the proxy path of `inner()` does not run. If weaving intercepts the corresponding execution join point, the result may differ. You must verify the exact mechanism in use rather than inferring from annotation or pointcut names.

You must also consider calls from constructors, static methods, non-overridable methods, reflection calls, and callbacks triggered by another runtime; a call should only be considered transactional when the AOP tool actually intercepts it and the resource participates in the right context.

## 6. Policy selection and propagation mechanisms

Before creating a transaction, advice must know the policy for the join point. Policy can come from external configuration, optional metadata/annotations, method naming conventions, or pointcuts. Metadata only matters if the pointcut selector and transaction executor **actually read and apply** it.

A typical policy set includes:

- **Propagation:** join an existing transaction, start a new one, require an existing one, or require none.
- **Isolation:** isolation level as supported by the resource/driver; it does not arise just because the policy names it.
- **Timeout:** transaction deadline enforceable by the coordinator/resource; different from caller wait timeout.
- **Read-only:** may be an optimization hint or an actual constraint depending on the system; does not automatically block every write statement.
- **Rollback rules:** which errors trigger rollback and which allow commit; both checked and unchecked cases must be specified.
- **Naming/correlation:** identify the transaction for debugging and tracing.
- **Owner:** whether the current call **owns** a new transaction or merely **participates** in an outer one.

Propagation requires special care:

| Conceptual policy | If a transaction already exists | If no transaction exists | Notes |
| --- | --- | --- | --- |
| **Join-or-create** | Join the existing one | Create a new transaction | Child methods usually must not commit a transaction owned by the caller |
| **Create-new** | Suspend existing transaction and create a new one if manager supports it | Create new | Child transaction is independent; its commit does not automatically roll back when outer rolls back |
| **Require-existing** | Join | Policy error | Do not silently create a transaction |
| **Run-without** | Execute outside transaction if possible, suspend if needed | Execute normally | Does not guarantee every resource is truly non-transactional |
| **Nested-savepoint** | Create a savepoint scope inside current transaction if supported | May create new by design | Rolling back to a savepoint is not equivalent to an independent transaction |

These are **policy concepts**, not enum names supported by every platform. If the manager cannot suspend/resume, lacks savepoints, or the resource does not support the requested isolation level, advice must handle it according to contract (typically rejecting or reporting unsupported), not pretend the transaction has full capabilities.

### Ownership: who has the right to commit?

For example, `placeOrder()` opens a transaction and calls `reserveInventory()`, which joins the same transaction. The advice of `reserveInventory()` can “leave the scope” but **must not commit** the transaction owned by `placeOrder()`. If the child method encounters an error requiring rollback, the manager may mark the whole transaction *rollback-only*; the outer method must not mistakenly commit. Conversely, for a new independent transaction under a create-new policy, the advice owns that transaction and must finish it itself.

This is the difference between **exiting an advice** and **ending a transaction that the advice owns**.

## 7. Java 17 example: simulating *around advice* with a dynamic proxy

The following example runs standalone on Java 17+, demonstrating how advice begins a context, calls business logic, commits on success, and rolls back on exception. It uses `java.lang.reflect.Proxy` (interface-level proxy AOP) and an in-memory ledger. **This is an educational transaction model**: it does not use a real database or transaction manager, and does not guarantee ACID under concurrent access or process crashes. In a real system, `begin/commit/rollback` calls must be replaced by a transaction-capable coordinator and resource.

Save as **`TransactionAdviceDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.LinkedHashMap;

public class TransactionAdviceDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface TxBoundary {}

    interface TransferService {
        @TxBoundary
        void transfer(String from, String to, int amount, boolean fail);
    }

    static final class Ledger {
        private final LinkedHashMap<String, Integer> committed =
                new LinkedHashMap<>();

        // Only to illustrate a single-thread transaction context.
        private final ThreadLocal<LinkedHashMap<String, Integer>> draft =
                new ThreadLocal<>();

        Ledger() {
            committed.put("Alice", 100);
            committed.put("Bob", 50);
        }

        void begin() {
            if (draft.get() != null) {
                throw new IllegalStateException("Nested transaction unsupported");
            }
            draft.set(new LinkedHashMap<>(committed));
            System.out.println("[tx] begin");
        }

        void move(String from, String to, int amount) {
            LinkedHashMap<String, Integer> data = draft.get();
            if (data == null) {
                throw new IllegalStateException("No active transaction");
            }
            if (amount <= 0 || data.get(from) < amount) {
                throw new IllegalArgumentException("Invalid transfer");
            }
            data.put(from, data.get(from) - amount);
            data.put(to, data.get(to) + amount);
        }

        void commit() {
            LinkedHashMap<String, Integer> data = draft.get();
            if (data == null) {
                throw new IllegalStateException("No active transaction");
            }
            committed.clear();
            committed.putAll(data);
            draft.remove();
            System.out.println("[tx] commit");
        }

        void rollback() {
            draft.remove();
            System.out.println("[tx] rollback");
        }

        String snapshot() {
            return "Alice=" + committed.get("Alice")
                    + ", Bob=" + committed.get("Bob");
        }
    }

    static final class TransferServiceImpl implements TransferService {
        private final Ledger ledger;

        TransferServiceImpl(Ledger ledger) {
            this.ledger = ledger;
        }

        @Override
        public void transfer(
                String from, String to, int amount, boolean fail) {
            System.out.println("[service] moving " + amount);
            ledger.move(from, to, amount);
            if (fail) {
                throw new IllegalStateException("Simulated failure");
            }
        }
    }

    static TransferService withAdvice(
            TransferService target, Ledger ledger) {

        return (TransferService) Proxy.newProxyInstance(
                TransferService.class.getClassLoader(),
                new Class<?>[] { TransferService.class },
                (proxy, method, args) -> {
                    if (!method.isAnnotationPresent(TxBoundary.class)) {
                        try {
                            return method.invoke(target, args);
                        } catch (InvocationTargetException ex) {
                            throw ex.getCause();
                        }
                    }

                    ledger.begin();
                    try {
                        Object result = method.invoke(target, args);
                        ledger.commit();
                        return result;
                    } catch (InvocationTargetException ex) {
                        ledger.rollback();
                        throw ex.getCause();
                    } catch (Throwable ex) {
                        ledger.rollback();
                        throw ex;
                    }
                });
    }

    public static void main(String[] args) {
        Ledger ledger = new Ledger();
        TransferService service =
                withAdvice(new TransferServiceImpl(ledger), ledger);

        System.out.println("initial: " + ledger.snapshot());

        service.transfer("Alice", "Bob", 30, false);
        System.out.println("after success: " + ledger.snapshot());

        try {
            service.transfer("Alice", "Bob", 10, true);
        } catch (IllegalStateException ex) {
            System.out.println("caught: " + ex.getMessage());
        }

        System.out.println("after failure: " + ledger.snapshot());
    }
}
~~~

Run:

~~~bash
javac TransactionAdviceDemo.java
java TransactionAdviceDemo
~~~

Output:

~~~text
initial: Alice=100, Bob=50
[tx] begin
[service] moving 30
[tx] commit
after success: Alice=70, Bob=80
[tx] begin
[service] moving 10
[tx] rollback
caught: Simulated failure
after failure: Alice=70, Bob=80
~~~

**Why is this result correct?**

- `withAdvice(...)` returns a dynamic proxy implementing `TransferService`. Every external call to `transfer(...)` goes through `InvocationHandler`.
- The advice detects `@TxBoundary` metadata on the **interface** method, starts a state copy with `ledger.begin()`, and invokes the target once via reflection.
- On the first call, the target reduces Alice from 100 to 70 and increases Bob from 50 to 80 in the draft. Because no exception occurs, the advice commits the draft into the official state.
- On the next call, the target modifies the draft and intentionally throws `IllegalStateException`. Reflection wraps the exception in `InvocationTargetException`; the advice **unwraps the cause**, rolls back by discarding the draft, and rethrows the original cause. Official state remains `Alice=70, Bob=80`.
- `ThreadLocal` only illustrates binding context to the calling thread; **it is not a safe mechanism for propagating transactions across executors or distributed systems**. The demo also does not support nested transactions, retries, connection pooling, concurrency, crash recovery, or real isolation.
- For methods without `@TxBoundary`, the illustrative proxy simply forwards. If a method on the target object calls another method on itself, that direct path may go through `this` and bypass the proxy.
- The exception in the example is unchecked, matching the declared interface method signature. For checked exceptions, the method/proxy contract must declare or wrap errors according to language rules; the rollback policy must be defined separately.

**Notes when bringing this idea to a real application:** you need a transaction manager coordinating resources, handling commit/rollback failures, ownership, and cleanup even on exceptions; do not use full-map copying as the basis for production transactions. The single-threaded sequential example serves only to show the *advice* placement and the difference between commit and rollback.

## 8. A production error-handling skeleton to consider

The following pseudocode describes coordination steps; it is not a built-in Java API and not a standalone program:

~~~text
policy = resolvePolicy(joinPoint)
scope  = transactionManager.enter(policy)

try:
    value = proceedExactlyOnce()
    transactionManager.finishNormally(scope)
    return value
catch failure:
    transactionManager.finishWithFailure(scope, failure, policy.rollbackRules)
    rethrow original failure
finally:
    transactionManager.leaveScopeAndRestorePreviousContext(scope)
~~~

`finishNormally` **is not necessarily a commit**: if merely participating in a transaction owned by an outer caller, it can simply return control and let the outer caller commit. Similarly, `finishWithFailure` may rollback a transaction owned by the call, or mark an outer participating transaction as rollback-only.

To avoid losing error information, the system must clearly define priority and how errors are combined:

- **Business error** thrown by `proceed()`.
- **Rollback error** raised while handling a business error.
- **Commit error** after business logic completes.
- **Cleanup/resume error** when restoring context or closing resources.

Do not let a secondary rollback error silently mask the original business error. Keep the first error as the primary cause and attach secondary errors via `Throwable.addSuppressed(...)` where appropriate. A commit failure in particular may leave an **uncertain** outcome depending on the protocol/resource; never declare that the transaction definitely rolled back just because `commit()` threw.

If the manager has already marked the transaction rollback-only, outer advice must not treat normal return from `proceed()` as sufficient to commit. The final decision depends on coordinator state.

## 9. Rollback policy does not mean “roll back on any error”

AOP lets you apply a uniform policy, but the policy must be strictly defined:

1. **Exceptions thrown from the method:** may be business errors or programming errors. Explicitly configure rollback for all errors or specific types.
2. **Exceptions caught and handled inside the method:** outer advice does not see that error if the method returns normally. If business logic wants a rollback, it must mark rollback-only or signal failure through a contract understood by the advice.
3. **Checked and unchecked exceptions:** some platforms distinguish them by default, others do not; general AOP imposes no universal rule across all engines.
4. **Commit failure:** happens after `proceed()` returns normally. Do not equate “business logic returned” with “transaction committed.”
5. **Rollback-only when participating in a transaction:** a child method may not own commit rights yet can prevent the larger transaction from committing.
6. **Failures not signaled by exception:** a method returning `Result.failure(...)` still returns normally. Advice must be designed to understand value-based outcomes if that is the desired policy.

Example with a method returning an error code instead of throwing:

~~~java
Result transfer(...) {
    if (insufficientFunds) {
        return Result.failure("Insufficient funds");
    }
    // ...
    return Result.success();
}
~~~

This is illustrative code, not a standalone Java program. Advice that only checks “did the method throw an exception?” will treat any `return` as normal, regardless of `Result.failure`. If the business contract requires value-based failures to trigger rollback, the policy must include a predicate inspecting the result or the method must use the manager's rollback-only marking mechanism.

Do not use rollback as a general mechanism to reverse side effects already emitted outside transaction-participating resources.

## 10. Transactions and asynchronous calls: return boundaries are easy to get wrong

A method returning `CompletionStage<T>` might only schedule a task and return a handle:

~~~text
advice begin
    method returns CompletionStage<T>
advice commit
    ... worker still running ...
    worker writes data / fails
    stage completes
~~~

If advice commits **as soon as the method returns the handle**, the transaction may end before the worker actually accesses the resource. A transaction context bound to the calling thread via `ThreadLocal` is not automatically present on the worker thread; even if a context reference is passed to another thread, the manager/resource may forbid concurrent use or use after the transaction ends.

Do not solve this by blocking on `stage.join()` inside the advice without examining the contract: doing so breaks non-blocking behavior, may hold connections/locks too long, and risks deadlock or resource exhaustion.

**Valid options must be based on platform capabilities:**

- **Transaction inside the worker:** open/close the transaction around the actual execution on the worker, wrapping resource operations. This is usually the clearest boundary when the transaction framework is primarily synchronous and thread-bound.
- **Truly supported asynchronous transaction scope:** only if the coordinator and resources provide APIs to manage transactions across callbacks/continuations/threads can advice be tied to completion signals. You must verify context propagation, thread safety, ownership, timeout, and cancellation.
- **Split into short transactions:** if a task has long-running stages, each data-writing stage uses an independent transaction and coordinates results using an appropriate business mechanism.
- **Caller receiving a handle does not represent commit:** record `method.returned` separately from `transaction.committed` and `operation.completed`. Do not assume the three events coincide.

Simply attaching `whenComplete(...)` to commit later **is not safe** unless the transaction manager supports keeping an active transaction open across time and callback threads. Indefinitely long transactions can also hold locks/connections and cause system bottlenecks. For publishers, returning the publisher can happen before subscription; transactions must be tied to subscription and resource lifecycles if supported by the platform, avoiding subscribing inside the aspect and triggering extra work.

## 11. When does a transaction span multiple resources?

An advice can ask one coordinator to finish a transaction, but if the work touches **multiple independent resources**, the coordinator needs an actual coordination mechanism. Common scenarios:

| Scenario | Limitation | Design direction |
| --- | --- | --- |
| Multiple tables on the same database/connection participating in transaction | Usually atomic if resource/contract supports it | Use one transaction manager and participating connection |
| Two independent databases/resources | Commits on A and B are not automatically atomic | Appropriate distributed transaction protocol if truly needed and supported |
| Database write + send email | Email does not roll back with database transaction | Outbox, async processing, and idempotency |
| Database write + call another service API | HTTP call does not automatically join local transaction | Saga/compensating action or explicit coordination protocol |
| Publish message after database commit | Gap exists between commit and publish | Transactional outbox or truly atomic integration if platform supports it |

**Two-phase commit** or similar protocols can coordinate supported and properly configured resources, but increase complexity, availability dependencies, and heuristic failure handling. **Saga/compensation** only creates multi-step business consistency; it is not the same as system-wide ACID rollback.

Therefore, transaction advice is a good **policy enforcement point**, but not a tool to turn arbitrary side effects into a distributed atomic unit.

## 12. Ordering with other aspects

Multiple aspects may apply to the same join point: authorization, validation, retry, cache, tracing, metrics, transaction. Nesting order changes outcomes:

~~~text
A. Retry outside transaction:
retry {
    transaction {
        call business
    }
}

B. Transaction outside retry:
transaction {
    retry {
        call business
    }
}
~~~

In configuration A, each retry can have an independent transaction: a failed attempt rolls back before a new attempt starts. In configuration B, multiple attempts share one transaction; if the first attempt marks rollback-only or leaves a resource in an unusable state, retrying within that transaction may fail to achieve the intended behavior. Choosing A or B must derive from business policy, error retryability, and resource rollback/restore capabilities.

Other ordering points:

- **Authorization** should usually happen before the business operation; this can avoid opening a transaction when unauthorized.
- **Validation** before a transaction can reduce lock hold time, though validation based on concurrent data sometimes needs re-checking inside the transaction.
- **Cache** can skip the target call; if the transaction aspect sits inside cache, a cache hit does not start a transaction.
- **Logging/metrics** outside the transaction measure end-to-end including commit; inside the transaction they may miss commit cost.
- **Audit/outbox** must decide whether audit data should commit/rollback with the business action or independently.
- **Locking** if participating in a resource transaction is usually released according to commit/rollback state; overly broad transactions easily cause contention.

Do not just ask “does the advice run?”; explicitly map out **nesting order, owner, and when resources are released**.

## 13. Transaction context, threads, and resources

Synchronous transaction managers typically bind context to a thread or a scoped context structure. This has consequences:

- **Self-invocation:** call paths bypassing the proxy may fail to create or change policy.
- **Thread switch:** switching to another executor can lose context without a valid propagation mechanism.
- **Thread pool reuse:** cleanup must run on all paths; leftover `ThreadLocal` state can affect subsequent work on the same worker thread.
- **Connection ownership:** begin/commit must match the real connection/session; mistakenly using a non-participating connection can auto-commit unintentionally.
- **Context suspension:** create-new or run-without propagation may need to suspend and restore the previous transaction, not just overwrite a state variable.
- **Cancellation/interruption:** interrupting a thread does not automatically roll back all resources; deterministic cleanup paths are required.
- **Transaction timeout:** can be enforced by the manager/resource, whereas a caller's wait timeout does not necessarily stop the underlying work.

When advice owns a new transaction, it must release resources after commit/rollback. When only participating in an existing transaction, advice must avoid closing context/connections owned by the outer caller. Incorrect context restoration can be more dangerous than the original exception itself.

## 14. Testing more thoroughly than just checking logs

For a transaction aspect, certain tests are far more valuable than checking “the begin log was printed”:

| Test | What must be proven |
| --- | --- |
| Success | All changes belonging to the transaction commit exactly once |
| Synchronous exception mid-work | No partial commit; original error cause is preserved |
| Caught exception returning error code | Commit/rollback outcome matches policy for value-based errors |
| Child method joining transaction | Child method does not prematurely end outer-owned transaction |
| Self-invocation through proxy | Behavior matches actual interception limits of the platform |
| Commit or rollback failure | Outcome and secondary errors are accurately reflected; cleanup still runs if possible |
| Concurrent calls | Isolation/ownership and context separation work according to resource capabilities |
| Running from executor/async callback | Transaction applies to actual execution point, not terminated prematurely |
| Retry + transaction | Each attempt gets a transaction per policy, not keeping a rollback-only transaction |
| Non-transactional resources | Side effects are not falsely advertised as atomically rolled back |

**Verifying data after rollback** must go through the real resource if the goal is validating production transactions. Mocked advice or logs showing `rollback()` was called are insufficient to prove the database had no partial write. Also check lock/connection hold times, timeouts, and pool behavior under realistic load.

## 15. Common design mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Thinking annotations/pointcuts create transactions by themselves | Metadata has no effect without an interceptor/manager/resource | Verify the entire actual support chain |
| Committing inside a child method participating in outer tx | Breaks ownership and use-case atomicity | Commit at the scope that owns the transaction |
| Opening a transaction on a call not going through proxy | Advice does not execute at that point | Choose a boundary passing through the proxy or supported weaving |
| Wrapping overly broad transactions around long I/O | Holds locks/connections long, increases contention | Narrow the part needing consistency, use multi-step coordination if needed |
| Using rollback to “recall” emails/HTTP | Side effects outside non-participating resources remain | Outbox/compensation/idempotency |
| Committing as soon as an async method returns a stage | Worker may not have run yet or runs on another thread | Place transaction around actual execution or use true async manager |
| Assuming every exception rolls back | Rollback rules vary by configuration | Specify checked/unchecked, rollback-only, and value-based failures |
| Swallowing exceptions in advice | Caller receives false success; transaction may already be wrong | Propagate original cause, preserve secondary errors |
| Creating a new transaction for every nested method | Fragments one business unit into multiple commits | Choose clear propagation/ownership |
| Retrying inside an unusable transaction | Rollback-only context or broken resource | Order retry and transaction appropriately |
| Believing `readOnly` always forbids writes | Many resources treat it only as a hint | Check enforcement at the resource level |
| Testing only that advice was called | Does not prove data rolled back | Test real resource state and failure modes |

## 16. Implementation checklist

Before placing a transaction with advice, answer:

1. **Which business unit needs atomicity?** Is it suitable for a single local transaction?
2. **Is the join point truly intercepted?** Via interface proxy, subclass proxy, or weaving? Are internal calls bypassed?
3. **Who provides the transaction manager and resources?** Are there real begin/commit/rollback mechanics?
4. **Which method owns the transaction?** When nested, how are propagation, rollback-only, and savepoints handled?
5. **When does the transaction end?** Upon synchronous return, or upon a completion signal with a genuinely async-capable coordinator?
6. **Which outcomes are in the rollback policy?** Checked/unchecked exceptions, error result values, cancellation, timeout?
7. **Are there non-transactional side effects?** If so, do they need outbox, compensation, or another mechanism?
8. **Do other aspects intervene?** How does ordering with retry, cache, validation, audit, and tracing affect commit?
9. **Is context safe across threads and requests?** Are resources closed and context restored on every path?
10. **What is the test evidence?** Are real rollback, concurrent isolation, commit failure, and async paths tested?

## 17. Technical conclusion

**Around advice** is a natural tool for applying a transaction policy around a call, but correctness lies in the alignment between the **business boundary**, **join points supported by the AOP platform**, **the transaction manager owning the scope**, **actually participating resources**, and **when the work completes**. Advice can coordinate begin/commit/rollback; it cannot create atomicity beyond platform capabilities or turn an already-returned async call into committed work.

A sound design must clarify ownership, propagation, rollback policy, error handling, ordering with other aspects, and cross-thread/cross-system boundaries. Only after those conditions are satisfied can a transaction boundary placed by advice be considered effective according to contract.