# Calling Proceed Multiple Times and the Risk of Repeated Side Effects in Around Advice (AOP)

**Around advice** is a form of behavior wrapping an interception point (*join point*) in Aspect-Oriented Programming (**AOP**). It can perform work **before**, orchestrate **continuing the execution chain**, and handle the **result or error** afterward. In many AOP models, the continuation operation is called **`proceed`**. Its special capability — and also its source of risk — is that some mechanisms allow around advice **not to continue, to continue once, or to continue multiple times**.

For advice solely measuring timing or logging, **continuing exactly once** is usually the most natural way to preserve the contract. When deliberately continuing multiple times to *retry*, the program may **execute business logic multiple times**: send two emails, create two records, debit money twice, or publish two events. A first attempt failing with an error/timeout **does not prove** the first attempt did not already produce side effects.

This lesson focuses on the causes and mechanics of repeated side effects, differences among operation kinds, safe retries, idempotency, aspect ordering, and testing. Capabilities of `proceed` depend on the AOP model and weaver in use: **never assume every AOP system supports calling proceed multiple times, swapping arguments, or skipping join points**. The Java 17 example uses a JDK dynamic proxy to clearly simulate two continuations; it is **not** a general bytecode weaver.

## 1. Learning objectives

After this lesson, you will be able to:

- Clearly explain the meaning of `proceed` in an around advice chain and distinguish it from `return`, an ordinary method call, or an arbitrary loop.
- Identify scenarios of **0, 1, or multiple** continuations and their effects on results/exceptions.
- Distinguish **side effects**, **retry safety**, **idempotency**, **at-most-once**, **at-least-once**, and the goal of "one business effect."
- Analyze why timeouts/disconnections can arrive **after an external operation already completed**.
- Design retries with attempt limits, time budgets, error filters, backoff, and deduplication keys.
- Analyze the ordering of `Retry(Logging(Task))` versus `Logging(Retry(Task))`.
- Verify that advice does not accidentally duplicate the main operation, results, exceptions, resources, or audit records.
- Recognize the limitations of proxies/interceptors compared to true weaving at other interception points.

## 2. Proceed means "continuing the inner chain," not a guarantee of running once

Visualize a program after weaving aspects:

```text
Caller
   |
   v
Around A
   |
   +-- before A
   |
   +-- proceed() ------> Around B
   |                         |
   |                         +-- before B
   |                         +-- proceed() ---> Target
   |                         +-- after B
   |
   +-- after A
   |
   v
Caller receives result / exception
```

If A calls `proceed()`, it typically continues **the remaining chain** below A: possibly another advice B before reaching the target business code. Thus "calling `proceed` twice" does not just risk calling the target twice; it can also run **inner advice twice**.

In some technologies, repeated continuations are permitted. In others, the mechanism may restrict count, form, or `proceed` semantics. You must consult the contract of the concrete AOP system; never write a retry loop if the framework/weaver does not permit the corresponding continuation.

### 2.1. Three basic choices

| Around advice behavior | Execution flow | Common impacts |
| --- | --- | --- |
| **0 continuations** | Advice returns a result itself, blocks, or throws | Target may not run, e.g., cache hit or authorization denial |
| **1 continuation** | Advice forwards into the inner chain once | Easy to preserve old behavior when observing only, if data/errors remain unchanged |
| **Multiple continuations** | Advice re-runs the inner chain | Can repeat business logic, inner advice, logs, events, and transactions |

Even the **single** case does not strictly guarantee only one side effect: the target method itself might emit multiple events, call external services multiple times, or contain inner retries. Conversely, two continuations do not necessarily produce two effects if business logic is genuinely deduplicated. Continuation count and business effect count are **two different quantities**.

### 2.2. Around advice is not only for retry

Around advice is also used for timing, context management, caching, authorization, resource control, or replacing results when permitted by contract. Those policies have different characteristics:

- **Logging/metrics:** usually must preserve execution paths and proceed exactly once.
- **Cache:** may skip proceeding when valid data exists; must determine whether a cache hit is permitted to skip the original operation.
- **Authorization:** may block before proceeding when policy denies access.
- **Retry:** intentionally proceeds multiple times after specific errors/conditions.
- **Fallback:** may switch to another operation; does not automatically grant authority to replace errors with other results.
- **Transaction/context:** wraps a lifecycle, requiring clear knowledge of scope and cleanup timing.

Do not conclude from the fact that all cases use around advice that they share the same safety profile.

## 3. What is a side effect?

A **side effect** is an observable change outside the direct return value of a computation. Examples:

| Operation | Possible side effects | If executed twice |
| --- | --- | --- |
| Computing `price * quantity` on immutable data | Usually no external side effects | Usually only extra CPU cost |
| Reading a record | May record read counts, affect cache, or log | Can increase cost and skew statistics |
| `inventory.decrease(1)` | Decrements inventory | May decrement two units |
| `account.debit(amount)` | Debits balance | May debit twice |
| `email.send(message)` | Sends email | May dispatch two emails |
| `eventBus.publish(event)` | Publishes event | Consumers may process duplicates |
| `file.append(line)` | Appends line to file | May write duplicate lines |
| `insertOrder(request)` | Inserts a new record | May create two records without deduplication constraints |

A function named "read" is not guaranteed **pure**: it might increment view counts, refresh tokens, lazily initialize objects, or call tracking APIs. When deciding whether to allow multiple `proceed` calls, evaluate the entire **inner side-effect chain**, not just the method name.

### 3.1. Pure operations and impure operations

A *pure* computation with identical inputs typically returns identical results and has no observable side effects. Repeating that computation mainly adds cost.

Conversely, operations like "create order," "send money," or "mark shipped" can alter system state. Re-invoking with the same parameters does not prove the outcome and final state will equal a single call.

```text
Pure:          f(x) -> y                  (does not alter external state)
Side-effect:   g(x) -> y + change to S    (external state is affected)
```

This is an explanatory model; actual purity depends on implementation and called dependencies, not merely Java signatures.

## 4. When do two continuations cause business bugs?

Suppose an around advice retries at most twice:

```text
try:
    return proceed()
catch transientError:
    return proceed()
```

This is **pseudocode**, not the syntax of any specific AOP technology. If the first `proceed` actually created an order and then failed while building the response, the second attempt can create **an extra order**. Very short retry code hides two real business executions.

### 4.1. Four distinct failure timings

For an operation sending a request to an external system:

```text
T0: Request not yet sent
T1: Sent, receiver has not yet processed
T2: Receiver has executed the side effect
T3: Response reached the caller
```

A timeout can appear due to network loss between T1 and T2, or **after T2 but before T3**. In the latter situation, the caller sees a "timeout" while the receiver **already finished**. This is an **ambiguous outcome**.

If you retry immediately with a new request that cannot be recognized as duplicate, the receiving system may execute again. The issue is not a missing `catch`, but **not knowing whether the effect already occurred**.

### 4.2. Exceptions do not automatically prove rollback

An operation may:

1. Write data successfully.
2. Send an event successfully.
3. Fail while writing logs, closing a connection, or returning a response.
4. Throw an exception outward.

Around advice catches the exception at step 4 but cannot conclude steps 1–2 did not happen. A Java exception is a signal about **the control flow of the observed call**, not a status ledger of every external system.

Hence a retry policy must account for **operation safety**. Never blindly retry every `RuntimeException`, `IOException`, or timeout.

## 5. Idempotency: repeating calls without repeating committed effects

An operation **idempotent** in a business sense is designed so repeating the same **logical request** does not produce additional unwanted effects. Ideally, after processing the same request multiple times, the final business state matches a single proper execution.

```text
apply(request) time 1   -> creates one effect
apply(request) time 2   -> recognizes request already processed, creates no second effect
apply(request) time N   -> still creates no new out-of-contract effect
```

This concept does not mean every observable signal is identical: the system may record extra **attempt logs** while still having only **one payment**.

### 5.1. Idempotency key

A common approach uses a **unique request identifier** for one logical action:

- The first call uses key `REQ-700`.
- On network error, retries must use **the same key `REQ-700`**.
- The system responsible for business execution checks whether that key already completed.
- If completed, it returns the appropriate stored result without creating duplicate effects.
- If still processing, the system has a clear policy for *in-progress* state: waiting or returning status for reconciliation.

Stored keys must bind properly to identity/principal, operation type, and request payload. If the same key is reused with **different content**, the system should detect a conflict rather than silently returning an old result for a new transaction.

### 5.2. Keeping keys in memory alone is insufficient for real systems

A `HashMap` inside a single process does not survive restarts and is not shared across processes. Nor is it safe when concurrent threads process the same key without concurrency coordination.

Real systems often need:

- Unique constraints or atomic operations on durable storage;
- Recording processing state together with effects within appropriate transaction boundaries;
- Storing results or terminal states for queries/retries;
- Rules handling in-flight requests, permanent failures, and payload conflicts;
- Reconciliation mechanisms if effects live in external systems that cannot commit atomically with the key store;
- Key retention policies longer than the retry window and potential duplicate arrival window.

**Idempotency must be enforced where business effects are controlled**, not solely in caller-side around advice.

## 6. Runnable Java 17 example: post-commit timeout and retrying twice

The example below illustrates something easily overlooked: the first pass **already created the effect**, yet before receiving the response, the caller encounters a simulated `ApparentTimeout`. The around interceptor retries.

Run two versions:

1. **UnsafeCheckout:** does not check duplicate requests, so every call increments recorded transactions.
2. **IdempotentCheckout:** recognizes the same `requestId`, creating no second transaction.

This is an **in-process simulation** with in-memory data to make control flow clear—**not a production-safe payment idempotency implementation**.

Save all code below as `ProceedTwiceDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

public class ProceedTwiceDemo {
    interface Checkout {
        String charge(String requestId, int cents);
        int actualCharges();
    }

    static final class ApparentTimeout extends RuntimeException {
        ApparentTimeout() {
            super("response lost after commit");
        }
    }

    static final class UnsafeCheckout implements Checkout {
        private int charges;

        @Override
        public String charge(String requestId, int cents) {
            charges++;
            System.out.println("CORE committed #" + charges);
            if (charges == 1) {
                throw new ApparentTimeout();
            }
            return "RECEIPT-" + charges;
        }

        @Override
        public int actualCharges() {
            return charges;
        }
    }

    static final class IdempotentCheckout implements Checkout {
        private final Map<String, String> receipts = new HashMap<>();
        private int charges;
        private boolean first = true;

        @Override
        public String charge(String requestId, int cents) {
            String known = receipts.get(requestId);
            if (known != null) {
                System.out.println("CORE deduplicated " + requestId);
                return known;
            }

            charges++;
            String receipt = "RECEIPT-" + charges;
            receipts.put(requestId, receipt);
            System.out.println("CORE committed #" + charges);

            if (first) {
                first = false;
                throw new ApparentTimeout();
            }
            return receipt;
        }

        @Override
        public int actualCharges() {
            return charges;
        }
    }

    private static Object invokeTarget(
            Method method, Object target, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static Checkout retryOnce(Checkout target) {
        return (Checkout) Proxy.newProxyInstance(
                Checkout.class.getClassLoader(),
                new Class<?>[]{Checkout.class},
                (proxy, method, args) -> {
                    if (!method.getName().equals("charge")) {
                        return invokeTarget(method, target, args);
                    }

                    for (int attempt = 1; attempt <= 2; attempt++) {
                        System.out.println("ADVICE attempt " + attempt);
                        try {
                            return invokeTarget(method, target, args);
                        } catch (ApparentTimeout error) {
                            if (attempt == 2) {
                                throw error;
                            }
                            System.out.println("ADVICE retry after timeout");
                        }
                    }
                    throw new AssertionError("unreachable");
                });
    }

    public static void main(String[] args) {
        System.out.println("UNSAFE");
        Checkout unsafe = retryOnce(new UnsafeCheckout());
        System.out.println("CALLER " + unsafe.charge("REQ-1", 500));
        System.out.println("CHARGES " + unsafe.actualCharges());

        System.out.println("IDEMPOTENT");
        Checkout safe = retryOnce(new IdempotentCheckout());
        System.out.println("CALLER " + safe.charge("REQ-1", 500));
        System.out.println("CHARGES " + safe.actualCharges());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 ProceedTwiceDemo.java
java ProceedTwiceDemo
```

Exact expected output:

```text
UNSAFE
ADVICE attempt 1
CORE committed #1
ADVICE retry after timeout
ADVICE attempt 2
CORE committed #2
CALLER RECEIPT-2
CHARGES 2
IDEMPOTENT
ADVICE attempt 1
CORE committed #1
ADVICE retry after timeout
ADVICE attempt 2
CORE deduplicated REQ-1
CALLER RECEIPT-1
CHARGES 1
```

### 6.1. Explaining each execution path

**Without deduplication:**

- Advice prints `ADVICE attempt 1` and forwards the first time.
- `UnsafeCheckout.charge` increments `charges` to 1 and prints `CORE committed #1`. Then it **intentionally throws a simulated timeout**: failure occurs after the "write" already took place.
- Advice catches specifically `ApparentTimeout`, prints the retry line, and forwards **a second time**.
- Target increments `charges` from 1 to 2: there are **two effects**, even though the caller invoked `unsafe.charge(...)` only once.
- Caller receives `RECEIPT-2`, yet this **does not mean there was only one transaction**; `CHARGES 2` exposes the risk.

**With deduplication within demonstration scope:**

- First attempt records the result for key `REQ-1` before throwing timeout.
- Second attempt keeps **the same key**, finds `REQ-1` already in `receipts`.
- Instead of incrementing `charges`, target prints `CORE deduplicated REQ-1` and returns `RECEIPT-1`.
- `CHARGES 1` illustrates "two invocations but one effect." This holds in **this sequential in-memory program**, not as proof of durable or concurrent-safe operation of a payment system.

### 6.2. Why is this example still considered an around advice illustration?

`retryOnce` wraps calls to `Checkout.charge` and decides **when and how many times** to forward into the target object. It parallels an around advice capable of calling `proceed` multiple times.

However, `invokeTarget` here uses reflection and a JDK dynamic proxy, **not the `proceed` keyword of a dedicated AOP technology**. The proxy intercepts only calls passing through the proxied interface; calling `new UnsafeCheckout().charge(...)` directly skips the proxy's retry logic.

### 6.3. What is the root cause versus the symptom?

- **Symptom:** `CHARGES 2` appears after a single caller request.
- **Immediate cause:** the interceptor forwarded to the target operation twice.
- **Risk cause:** the target creates non-idempotent effects when re-invoked with the same logical request.
- **Triggering factor:** timeout fails to distinguish already-completed effects from unexecuted effects.
- **Remedy:** conditional retry rules and idempotency mechanisms in the component truly owning the effect.

Merely logging "attempt=2" aids observation, but **does not eliminate** the business bug.

### 6.4. Intentional limitations of the sample code

- `ApparentTimeout` is a simulated error, not raised by a networking library.
- There is no database, transaction lock, payment gateway, or real I/O.
- `HashMap` does not deduplicate safely under two concurrent threads or multiple processes.
- `IdempotentCheckout` does not check different payloads sharing the same `requestId`; real systems must detect content conflicts.
- There is no handling for `IN_PROGRESS` status, key expiration, retry time budgets, or reconciliation strategies.
- Sample code catches **exclusively `ApparentTimeout`** to retry, rather than catching all errors. This illustrates intentional **error-class selection**.
- `actualCharges` is called through the proxy yet falls outside the retry condition, so no `ADVICE attempt` appears for this method.
- `cents` is not used to verify transaction correctness; the focus is analyzing **effect occurrence count**, not building a financial app.

## 7. Idempotent does not mean "safe to retry every error"

This is a common confusion. Idempotency addresses **repeatability of the same logical request**, yet retries still require conditions and bounds.

### 7.1. Classifying errors before retrying

| Situation type | Evaluation hint |
| --- | --- |
| Transient connection error before request is definitely sent | May consider retry if contract allows |
| Timeout without knowing whether server finished | Retry only with deduplication or appropriate reconciliation |
| Server reports temporary overload | May consider backoff/jitter and bounded budget |
| Malformed data, invariant violation | Retrying identical data usually does not help |
| Unauthorized | Never retry blindly to bypass policy |
| Idempotency key conflict with different payload | Must report conflict/reconcile, never create a new effect |
| Task confirmed completed | Should normally return old status/result instead of re-executing |
| Processing status unclear | May need status query or reconciliation mechanism |

A single Java exception can represent multiple real-world states; read the service and operation contracts rather than merely comparing exception class names.

### 7.2. Retries must be bounded

An unbounded retry loop can occupy threads, continuously hammer a struggling system, and increase duplicate-effect risk.

Parameters that typically require explicit definition:

- **Maximum attempt count** (whether counting includes the initial attempt must be defined consistently);
- **Total allowed duration** (deadline/budget), not attempt count alone;
- **Wait intervals**, possibly increasing (*exponential backoff*);
- **Jitter** to prevent synchronized client retry storms;
- **Stop conditions** on permanent errors, task cancellation, or exhausted budget;
- **Safety conditions when repeating side effects**, including idempotency keys;
- **Result recording rules** when effect status ultimately remains uncertain.

With `attempt <= 2` in the sample program, we perform **at most two attempts total**: the original attempt and one retry.

### 7.3. Retries can amplify load exponentially

Suppose an outer call tries up to 3 times and an inner operation also tries up to 3 times. When every layer retries matching failures, executions at the target **can reach 9**, not 3.

If a service chain retries at multiple layers, load multiplies precisely when infrastructure is weakest. Decide which layer owns retries and share an overall budget; never put retries everywhere merely because around advice makes it easy.

## 8. Aspect ordering alters measurement counts and logs

Suppose we combine a retry policy and an observability policy:

```text
Retry(Logging(Target))
```

If `Retry` proceeds twice, `Logging` sitting **inside** can run **twice**. Logs then show two **attempts**; useful for diagnosing individual attempts.

Conversely:

```text
Logging(Retry(Target))
```

`Logging` outside wraps **one logical call** and may log **once** for the final outcome, while inner `Retry` performs two attempts itself.

### 8.1. Illustrating the ordering

```text
Retry(Logging(Target)):
    Retry begins
        Logging attempt 1
        Target attempt 1 -> timeout
        Logging attempt 1 failed
        Logging attempt 2
        Target attempt 2 -> success
        Logging attempt 2 succeeded
    Retry returns success

Logging(Retry(Target)):
    Logging request begins
        Retry attempt 1 -> timeout
        Retry attempt 2 -> success
    Logging request succeeded
```

This is a **structural model**, not a default precedence rule across all AOP technologies. If inner advice alters results, swallows errors, or has a pointcut not matching every pass, execution may differ. Always verify actual ordering and execution counts.

### 8.2. Counting logical requests, attempts, and side effects separately

Three metrics should be kept distinct:

- **Logical request:** a business intent submitted by user/system, e.g., `REQ-1`.
- **Attempt:** how many times the chain proceeded to execute the target or inner layers.
- **Committed side effect:** the number of business effects actually confirmed.

One request can involve 2 attempts yet only 1 effect, or 2 effects without deduplication. Looking only at an outer advice's "success=1" metric can miss extra side effects. Log correlation/request IDs and attempt IDs separately, within data-retention rules.

## 9. Interaction with transactions

An around advice can establish a transaction boundary. When combined with retry, ordering is critical:

```text
Transaction(Retry(Target))
Retry(Transaction(Target))
```

In the first structure, multiple attempts may occur within **the same transaction scope** if the mechanism works that way. In the second structure, each attempt may open **a separate transaction** if the transaction advice re-executes.

Do not declare one always right. Suitability depends on the errors handled, transaction state after failure, rollback/commit semantics, and storage engine. Some errors leave the current transaction unfit to continue; retrying inside that same transaction can fail or behave incorrectly.

In particular, **database transactions do not automatically roll back effects in external systems** such as email, HTTP, or payments. If an external effect completed and then the DB transaction rolled back, re-invoking the whole method can still duplicate the external effect.

### 9.1. Outbox and duplicate handling at receivers

When needing to emit events alongside data updates, a **transactional outbox** helps store event-emission intent in the same database transaction. Yet re-delivery of outbox records can still occur after network errors; receivers must still handle idempotency/deduplication to avoid applying effects twice.

The focus here is not outbox implementation, but remembering that **retry and event delivery are two distinct guarantee layers**. Around advice cannot turn an entire distributed network into an atomic transaction merely through repeated `proceed` calls.

## 10. At-most-once, at-least-once, and "exactly once"

These delivery concepts help explain the consequences:

| Concept | Intuitive meaning | Trade-off |
| --- | --- | --- |
| **At-most-once execution/attempt** | Never arbitrarily repeat executing the same operation within controlled scope | May miss completion if outcome is uncertain |
| **At-least-once attempts/delivery** | May repeat to increase chance the request is processed | Can produce duplicate operations if not deduplicated |
| **Effectively-once effect** | May involve multiple attempts while the system works to guarantee one business effect per logical request | Requires identity, state storage, consistent coordination, and clear limits |
| **Exactly-once** | A very strong guarantee meaningful only when operation scope, failures, and system model are tightly defined | Cannot be inferred merely from `proceed` or a simple idempotency key |

In distributed systems, achieving end-to-end "exactly once" across all effects is difficult and usually must be stated within provable bounds. Using **"one business effect per request key"** is clearer than claiming "everything runs exactly once."

Even when an effect is recorded only once, **attempt** logs may appear multiple times — which is not necessarily a bug.

## 11. Cancellation, timeouts, and asynchronous execution

Around advice running inside a synchronous call may hit a timeout or receive an object representing an async task. That does not always mean underlying work has stopped.

### 11.1. Cancel does not mean rollback

If a thread sends a network request, hits a timeout, and cancels the task, the remote server **may still continue processing**. Calling `Future.cancel(...)` or interrupting the client-side thread does not prove external effects were undone.

If around advice wants to retry after timeout, idempotency and reconciliation rules still apply even though the client thinks it "cancelled" the prior attempt.

### 11.2. Returning a Future is not task completion

A method can quickly return a pending `CompletableFuture<Result>`. At the synchronous method boundary, around advice proceeds once and receives the **future** as a normal return. To retry when the future later fails, design at **the future completion boundary**, rather than merely catching synchronous exceptions around the future-returning call.

Also decide whether each retry creates a new future or merely awaits the same future again; awaiting the same failed future does not constitute a new attempt. Similarly, resource lifecycles and trace contexts must align with real processing time rather than closing prematurely.

### 11.3. Concurrent retries can duplicate effects

Two requests carrying the same idempotency key may arrive **nearly simultaneously**. If both check "key does not exist yet" and then both create the effect before marking completion, they still duplicate side effects.

A correct implementation typically needs atomic operations/unique constraints or a coordinated `IN_PROGRESS` state model. Checking `containsKey` and then calling `put` in a `HashMap` is insufficient, even if the code passes sequential tests.

## 12. When around advice transforms arguments or results

Some AOP models permit calling `proceed` with replacement arguments. This complicates retries:

- If **the second attempt uses a different idempotency key**, the target may treat it as a new request and create a second effect.
- If the second attempt **changes the amount or product**, the old key must not mask a payload conflict.
- If advice returns a **fallback** after the first attempt already committed and timed out, the caller may assume the operation never happened and issue a new request.
- If advice **swallows errors** after exhausting retries, outer telemetry may record success even though success is uncertain.
- If advice repeats around an **aspect chain** containing authorization checks, conditions or state might change between attempts.

In short, multiple continuations require a clear contract for **which arguments stay identical, stop conditions, error types, and final return value**.

### 12.1. Overloads do not re-resolve just from changing runtime arguments

In Java, a method resolved by overloading at a call site does not automatically become a different overload simply because around advice supplies a runtime object of another type. Argument replacement via `proceed` must respect the type/signature and semantics of the AOP mechanism. If another operation is needed, design it explicitly as a **different fallback/delegation**, rather than assuming retry re-resolves overloads.

## 13. Cleaning up resources across multiple attempts

When retrying, each attempt may:

- Open a connection;
- Acquire a lock;
- Create a trace span;
- Attach context to a thread;
- Open or join a transaction;
- Register callbacks.

Those resources must be released in the **correct scope**.

```text
RetryScope
    Attempt 1: acquire -> proceed -> fail -> cleanup attempt 1
    Attempt 2: acquire -> proceed -> success -> cleanup attempt 2
    RetryScope cleanup
```

If resource advice sits **inside retry**, each attempt is usually created and cleaned up separately. If resource advice sits **outside retry**, one shared scope spans all attempts. Both can be valid depending on resource type; picking the wrong scope can cause double-opening with single-closing, premature closing, or reusing a broken transaction.

`finally` guarantees execution on normal/exceptional exits once the scope is entered, **not automatically cleaning up resources acquired before entering that scope**. If cleanup itself throws an error, it can mask the original error. Test acquire errors, proceed errors, and close errors alike.

## 14. Interception points, self-invocation, and proxies

A proxy-based retry wrapper operates only when calls **pass through the proxy**. If an internal target method directly calls `this.charge(...)`, it may bypass the outer retry layer. Conversely, if multiple proxies wrap the same object or one method calls another proxy, retries can become **nested**.

With direct code/bytecode weaving, join point kinds and coverage can differ. Never generalize a proxy example's success to assume all AOP mechanisms supporting method call, method execution, constructor, or field access behave identically.

**A matching pointcut** is insufficient to prove operation counts: trace actual call paths and advice ordering in the real program.

### 14.1. Avoiding advice calling itself

If inside around advice, instead of continuing the inner chain, you call the same method **through the very proxy currently executing**, the call can re-trigger the advice and create unbounded recursion:

```text
proxy.charge()
  -> aroundAdvice
       -> proxy.charge()
            -> aroundAdvice
                 -> ...
```

This is not controlled retry. Use the official continuation mechanism or a non-reentrant delegation path, with explicit attempt limits.

## 15. Designing a retry policy inside around advice

A practical workflow should follow this order:

1. **Write the target operation's business contract.** Does the task have side effects? Where do side effects live? Can post-commit failures occur?
2. **Specify sufficient conditions to retry.** Which error types count as transient? Is there confirmation of definite failure versus uncertain status?
3. **Establish deduplication boundaries.** Which key identifies a logical request? Who controls atomicity and key retention?
4. **Define budgets.** Maximum attempts, deadline, backoff/jitter, cancellation conditions?
5. **Choose position in the aspect chain.** Does retry sit inside or outside transaction, audit, tracing, metrics, and resource scopes?
6. **Keep arguments consistent.** The same logical request must preserve idempotency key and compatible payload, or raise a conflict error.
7. **Preserve errors and results.** When retries exhaust, which error exits? Can uncertain-state results be returned? Do not alter results accidentally.
8. **Observe all three metrics.** Logical requests, attempt count, real effect count; never use success metrics as proof against duplicate effects.
9. **Test bypass paths and multithreading.** Selected pointcut, active proxy/weaving, no nested retries or race conditions.
10. **Provide reconciliation.** For uncertain external status, support querying status/transactions instead of always sending another mutating request.

### 15.1. Retry pseudocode with explicit budget

```text
around request:
    key = stableIdentityOfLogicalRequest(request)
    for attempt in 1..maxAttempts:
        if deadlineExpired():
            return/throw according to operation contract
        try:
            return proceedWithSameRequestAndKey()
        catch error:
            if not retryable(error):
                throw error
            if attempt == maxAttempts:
                throw error
            if outcomeAmbiguous(error) and not safelyDeduplicated(key):
                return/throw unknown-outcome state for reconciliation
            backoffWithinDeadline(attempt)
```

This is **design pseudocode**, not a standalone runnable snippet or a guarantee that an AOP tool supports `proceedWithSameRequestAndKey`. `safelyDeduplicated(key)` denotes a **well-founded safety contract**, not merely checking a client-side boolean flag.

If retry safety cannot be proven, **not retrying automatically** is usually better than hiding uncertainty.

## 16. Essential test matrix

| Scenario | Expectation to verify |
| --- | --- |
| First-attempt success | One continuation, one effect, result preserved |
| Definite error before effect | Retry if contract permits, no stale effect produced |
| Timeout after effect committed | No second effect created for the same logical request |
| Permanent error | No pointless retries |
| Retries exhausted | Stops within budget, propagates appropriate error/status |
| Two distinct requests | Allowed to produce two effects as genuinely two requests |
| Same key, same payload | Effect not duplicated and consistent result/status |
| Same key, different payload | Rejected/handled per conflict rules |
| Two concurrent calls with same key | Only one effect if that is the idempotency promise |
| Retry outside / inside metrics | Logical request count and attempt count accurate |
| Retry inside / outside transaction | Each scope created, ended, or rolled back properly |
| Cancelled/timed out while receiver still runs | Reconciliation exists; cancel not treated as rollback |
| Async future fails after method returns | Retried at completion boundary, not only method return |
| Call path bypassing proxy | Detects interceptor skipped instead of assuming no retry needed |
| Multiple around advice | Ordering and execution counts of inner advice accurate |
| Cleanup throws error | Does not accidentally mask primary error if contract requires keeping it |

### 16.1. Testing only return values misses duplicate effects

A test like `assertEquals("RECEIPT-2", charge(...))` can **pass** without deduplication while still creating two charges. Verify effect counters, record counts, actual event counts, or storage state as well.

For payments, test against **confirmed transaction records** in the test environment, not merely a client-side success message.

## 17. Common mistakes

| Mistake | Why dangerous | Fix |
| --- | --- | --- |
| Calling `proceed` twice to measure stability | May re-execute entire business logic | Use a single continuation for normal monitoring |
| Retrying every `Exception` | Retries permanent/invariant errors too | Select only errors with explicit retry contracts |
| Assuming timeout means unexecuted | Effect may have committed before timeout | Use idempotency/reconciliation |
| Generating a new key per attempt | Receiver treats it as a new request | Keep the same key per logical request |
| Deduplicating only in client memory | Fails across restarts/multiple instances | Deduplicate where effects are owned with durable coordination |
| Non-atomic check-key-then-write-effect | Two threads both see key absent | Unique constraints/atomic state or equivalent protocol |
| Believing DB transaction rolls back email/HTTP | External side effects are not undone | Design outbox/reconciliation/dedup at appropriate boundaries |
| Unbounded retries | Amplifies load, hangs requests, repeats effects | Max attempts, deadline, backoff/jitter |
| Two layers retrying independently | Attempt counts multiply | Align owning layer and shared budget |
| Putting metrics outside retry and calling once per request an attempt | Misses inner attempts | Separate request and attempt metrics |
| Catching and swallowing error on final attempt | Caller receives wrong status | Preserve error/unknown state per contract |
| Wrong `finally` lifecycle | Leaks or closes resources prematurely | Clean up per scope by ownership, including error paths |
| Calling proxy from advice instead of continuing chain | Easily causes unbounded recursion | Use proper proceed/delegation mechanisms |
| Catching synchronous errors on a future and thinking async errors are caught | Future can fail after method returns | Attach handling to actual completion |
| Watching only API call counts instead of effects | Fails to detect double charges | Inspect confirmed business state |

## 18. Practice exercises and answers

### Exercise 1 — Repeated side effects

A `sendWelcomeEmail(userId)` operation is wrapped by an around advice retrying up to three times on timeout. On the first try, the email was sent, yet the confirmation response was lost. What can happen?

**Answer:** Retries can send additional identical emails. A timeout does not prove the email was not sent. You need a request key or deduplicated sending mechanism, distinguishing **one** logical email request from technical attempts.

### Exercise 2 — Choosing aspect order

You want to measure **total duration** of the entire retry chain while still knowing **each attempt's latency**. Where should the two measurement layers go?

**Answer:** Place total timing outside `Retry`, and per-attempt timing inside: `TotalTimer(Retry(AttemptTimer(Target)))`. Verify actual ordering/precedence in your technology and avoid assuming this is the default order.

### Exercise 3 — Timeout after commit

A request with idempotency key `K1` created a charge, yet the client lost connection. Does retrying with key `K2` guarantee avoiding a duplicate charge?

**Answer:** No. If the server treats `K2` as a new logical request, it may create a second charge. Keep `K1` for the same business intent and enforce key handling where the effect is owned.

### Exercise 4 — Two threads with the same key

Two threads both check `!map.containsKey(key)`, both receive `true`, and both call the order-creation API before `put(key,...)`. Is idempotency achieved?

**Answer:** Not yet. Non-atomic check-then-act creates a race condition. You need an atomic unique-key/state registration step before or within the effect-processing boundary plus a policy for in-flight requests.

### Exercise 5 — Retry and business errors

A function rejects negative quantities with `IllegalArgumentException`. Around advice catches every `RuntimeException` and calls `proceed` again. Is this useful?

**Answer:** Usually no: negative input will not become valid on re-execution. Retries add load and may obscure the root cause. Retry only transient errors under appropriate conditions and safety contracts.

### Exercise 6 — Advice execution counts

Given `A(Retry(B(Target)))`. Retry attempts twice. Assume A and B both apply to the right point and B wraps each attempt. How many times does each advice run?

**Answer:** A wraps the whole request so it usually triggers **once**; B lies inside Retry so it triggers **twice** if each attempt continues through B. That follows from **the assumed nesting structure**, not a universal tool default.

### Exercise 7 — Future and retry

A synchronous around advice calls `proceed` and receives a `CompletableFuture`. The future completes exceptionally a few seconds later. Does a `catch` block around `proceed` automatically catch that completion error?

**Answer:** No. The method already returned the future normally; the error surfaces later in the async task. Handle it at the completion boundary and clarify whether to start a new task or merely inspect the old future, while preserving side-effect safety.

### Exercise 8 — Proving one effect

A test observes around advice logging one `SUCCESS` line after the second retry. Can it assert only one effect occurred?

**Answer:** No. The Java example in this lesson shows the caller can receive a success result after two writes. You must verify confirmed business state, effect counts, deduplication keys, and pre/post-commit error paths.

## 19. Takeaways

- **Around advice can orchestrate continuation**, yet the ability to call `proceed` 0/1/multiple times **depends on the AOP mechanism**.
- **Each continuation can re-run the entire inner advice chain and target operation**, potentially repeating logs, transactions, and side effects.
- **Timeouts/exceptions do not prove an operation produced no effect.** Post-commit failures make blind retries very dangerous.
- **Idempotency** keeps one logical effect despite multiple attempts; reusing the same key alone is insufficient without atomic/durable enforcement where the effect is owned.
- **Retries must be bounded and conditional**: allowed error classes, budget, deadline, backoff/jitter, deduplication safety, and reconciliation.
- **Aspect order determines advice execution counts and resource/transaction scopes**; measuring requests and attempts are two distinct tasks.
- For async and distributed systems, consider **when the effect truly completes**, not only when the method or newly created future returns.
- For observational-only advice, the safe default is **proceeding once**, preserving results, exceptions, and business execution counts.
