# Not Calling Proceed and Contract-Preservation Responsibilities in Around Advice

**Around advice** is a form of interception in Aspect-Oriented Programming (**AOP**) that can run before, after, and around a join point. Unlike merely observing a single point in time, around advice in supporting mechanisms also has the authority to **decide whether to proceed with the wrapped execution**, and can shape the result or exception seen by the caller.

The difficulty does not lie in `proceed()` syntax. When an advice **does not proceed** and instead returns a result or throws an exception itself, it has altered the execution path. The author must prove that this substitution **preserves the observable contract of the original operation**, or changes the contract according to a clearly designed and documented policy.

For example, a read-only price lookup can return a cached result without calling the storage system. Conversely, you cannot arbitrarily skip a money transfer and return "success" merely to save time; the operation has side effects and business constraints that a fake result does not satisfy.

This article focuses on the general AOP model: the meaning of **not calling proceed**, return/rejection branches, type and exception contracts, side effects, ordering of multiple advice, safety, and verification. The function name `proceed` in pseudocode snippets is a conceptual term; exact names, capabilities, and semantics depend on the AOP tool.

## 1. Three control branches of around advice

A **pointcut** selects join points, **weaving/interception** connects advice to the execution path, and **around advice** can decide whether to transfer control inward. The continued portion may contain additional advice before reaching the target; hence `proceed()` does not inherently equate to a direct call to the original method.

This lesson focuses on cases where advice **does not proceed**. Three branches should be separated clearly:

~~~text
Around advice
  |-- proceed()  → continues inner chain; receives result or error
  |-- return R   → finishes normally without calling inner part
  |-- throw E    → finishes with error without calling inner part
~~~

The last two branches both **short-circuit**; they can bypass the target and all advice inside it. However, outer wrapping advice can still receive value `R` or error `E` and continue processing. If side effects already completed before short-circuiting, not calling proceed **does not undo** those effects.

Rights to call 0/1/many times, swap arguments, or return replacement values depend on the tool and join point kind. Evaluate short-circuiting against the **result, error, and side-effect contract** of the operation, rather than assuming that returning a plausible-looking value preserves business logic.

## 2. What does "not calling proceed" mean precisely?

Suppose multiple advice layers are nested:

~~~text
Caller
  |
  v
OuterAdvice
  |
  v
CacheAdvice
  |
  v
AuditAdvice
  |
  v
BusinessMethod
~~~

If `CacheAdvice` returns a cached result **without proceeding**:

- `BusinessMethod` **is not called through this chain**.
- `AuditAdvice` inside `CacheAdvice` **is not entered**, because flow never reached it.
- `OuterAdvice`, already entered, can still observe **the normal return value from CacheAdvice**, then run its own post-processing/finally.
- An **after returning** advice at an outer layer may see "success" even though the business body did not run this time.
- An inner advice gets no chance to log, measure timing, or check permissions on the shortened branch.

**Short-circuiting is positional within the nested chain.** Saying "business logic was skipped" is insufficient; you must determine which advice layers **were entered** and which advice layers **never executed**.

### 2.1 Not proceeding differs from proceeding and replacing the result

The two scenarios differ in side effects:

~~~text
A. Not proceeding:
    return substituteValue

B. Proceeding then replacing result:
    original = proceed()
    return transform(original)
~~~

In A, the inner part does not run. In B, the inner part ran and may have written data, emitted events, or opened a transaction. Identical final return values **do not prove** the two paths are equivalent.

Similarly, an around advice may proceed, catch an exception, and then return a fallback. In that case business logic **was attempted**; this is not a "did not proceed from the start" case.

## 3. What does a method's contract include?

A **contract** is the set of guarantees callers, implementers, and related components are entitled to expect regarding an operation's behavior. In AOP engineering, it is not just the return type.

| Contract element | Example | Question when not proceeding |
| --- | --- | --- |
| Preconditions | ID must be positive; caller must be authorized | Does the advice enforce or reject conditions accurately? |
| Result type and meaning | `int` represents price in cents | Does the replacement value have the right type, unit, and meaning? |
| Postconditions | Result reflects current data | Is the cached result sufficiently fresh and valid? |
| Exceptions | Invalid input rejected; infra errors reported | Does the advice throw the right error type and keep necessary info? |
| Side effects | Write record, debit funds, send notification | Does skipping the operation violate required side-effect obligations? |
| System invariants | Non-negative balance; consistent state | Does short-circuiting break any invariants? |
| Access control | Return data only to authorized principals | Does it bypass an access barrier located inside? |
| Timing and lifecycle | Resources must close; operation has timeout | Does the shortened branch clean up and respect timeouts? |
| Repeatability / concurrency | No double counting; no stale/wrong data under races | Are cache, idempotency, and shared state properly synchronized? |
| Observability and tracing | Every request has a final status | Do logs/metrics distinguish "cache hit" from "backend executed"? |

Depending on the method, other constraints such as transactions, security, idempotency, distributed consistency, or cache policies may apply. **Returning the right Java type is necessary, but not sufficient.**

### 3.1 When is returning a replacement value reasonable?

An around advice that does not proceed can be valid if it provides an **equivalent implementation or an authorized substitution under the contract**. Common cases:

- **Cache hit on a read-only query:** cached data is valid in key, version, authorization, and freshness bounds.
- **Memoization:** a pure operation where identical valid inputs yield identical results with no external side effects.
- **Idempotency/deduplication:** the same request was already processed under a reliable result-storage protocol; returning the recorded result obeys the contract.
- **Circuit breaker / fallback:** the contract explicitly publishes rejection modes or degraded results when a dependency is unavailable.
- **Validation/authorization:** detecting an invalid request and throwing a policy denial exception instead of executing further.
- **Test double:** in controlled tests, substituting a real operation to test another component; never infer that fake behavior fits production.

Do not equate "having a value to return" with "being allowed to return that value." Stale caches, different accounts, different tenants, or mismatched versions can violate contracts without causing type errors.

### 3.2 When skipping arbitrarily is forbidden

The following operations require special caution:

- **Transactional writes:** if the contract requires durable state change, returning "success" without writing is normally wrong.
- **Sending notifications/events:** if delivery or dispatch logging is promised, skipping can break downstream flows.
- **Sequence/ID allocation:** returning an old result can cause duplicates or violate uniqueness.
- **Mandatory auditing:** an outer cache layer can prevent inner audit advice from running.
- **Security:** an outer cache returning data before permission checks can leak data to unauthorized callers.
- **Resources:** a replacement result does not automatically perform cleanup that the original execution owns.

Skipping behavior is only valid when **designed as part of the contract**, not merely convenient for the advice author.

## 4. Preserving return types

Around advice must generally return a value compatible with the **result type and semantics** of the join point.

### 4.1 Primitives and boxing

A Java method returning `int` is typically represented via `Integer` in a Reflection-based wrapper. If the handler returns `null` for a primitive result, the proxy call's unboxing step can cause `NullPointerException`. If it returns an incompatible boxed type, casting can cause runtime errors.

Example:

~~~java
int countItems();   // Primitive int contract
String itemName();  // May allow or forbid null depending on contract
void refresh();     // Contract returns no value
~~~

These are **illustrative declaration snippets**, not a standalone program.

Do not think "around advice returns `Object`, so I can return anything." The type at the interception layer may be broad, yet the caller is compiled against the actual contract.

### 4.2 `null`, optionals, and collections

For reference types, `null` is valid only if the contract permits it. A method promising a non-null list must not be replaced by `null` even though Java allows the assignment. If the contract returns `Optional<T>`, the substitute should be a meaningful `Optional`, never `null` or a bare `T`.

Lists returned from a cache must also account for **mutability**: returning the same list instance allows the caller to mutate it, corrupting the cache or leaking changes to others. Immutable copies, snapshots, and data ownership policies must be considered.

### 4.3 Generics and runtime types

For `List<Order> listOrders()`, Java runtime may check only `List` due to type erasure; a list containing wrong element types might escape detection at the interception boundary and fail only when the caller reads elements. Preserving generic contracts requires inner elements to match the declared type too.

### 4.4 Void and completion protocols

For `void`, "returning successfully without proceeding" means the caller observes a normal completion even though the original operation did not run. That can still be **severely wrong** if the `void` method is responsible for emitting events, saving data, or releasing resources. `void` only states **there is no return value**, not that **there is no postcondition contract**.

## 5. Exception and error contracts

Instead of returning a value, around advice can reject by throwing an appropriate exception:

~~~text
around(context, proceed):
    if invalidInput(context):
        throw InvalidRequestException()
    return proceed()
~~~

This can be a valid branch of the contract if the original behavior requires rejecting invalid input.

Distinguish among:

- **Input/policy errors:** e.g., `IllegalArgumentException`, authorization exceptions, or domain error types.
- **Infrastructure errors:** timeouts, connection failures, unavailable dependencies.
- **Exceptions from business logic:** raised after calling proceed.
- **Exceptions caused by the advice itself:** `NullPointerException` from misusing context, formatting bugs, logging/cleanup errors.

Around advice must not mask the original error with an unrelated secondary error. When changing error types is needed, clarify the meaning and preserve `cause`. In Java, Reflection-based APIs may wrap target method errors in `InvocationTargetException`; when forwarding, know how to unwrap so the caller sees the contracted exception.

### 5.1 Checked exceptions

A Java interface declares only specific checked exceptions. A dynamic proxy throwing a checked exception incompatible with the declared contract may cause the caller to receive `UndeclaredThrowableException`. Do not assume that `throws Throwable` on a proxy handler allows every checked exception to pass cleanly outward.

Around advice must stay within the **valid exception domain** of the intercepted method, or intentionally translate into an exception type allowed by the contract.

### 5.2 Not proceeding and asynchronous methods

If a method returns `CompletionStage<T>`, `Future<T>`, or a task handle type, there are two distinct events:

1. **The method returns the handle object**.
2. **The async work completes**, fails, or is cancelled.

Short-circuiting with an **already-completed** result may be valid under some contracts, but is not equivalent to "having launched the task." You must preserve rules for completion, cancellation, timeouts, context propagation, and error reporting. Returning `null` just to skip work is usually wrong if the caller is promised a valid completion handle.

## 6. Side effects and obligations that cannot be replaced by a value

To prove a short-circuit branch valid, answer:

1. Does the original method perform **state changes** that this call is required to execute?
2. Are there mandatory **event dispatches** or external interactions?
3. Are there **permission checks or audits** in inner layers?
4. Are **resources opened and closed** in outer layers?
5. Is there an **exactly-once, at-least-once, or idempotency commitment** for this task?
6. Are there **data freshness** or consistency requirements that caches/fallbacks must uphold?

From the caller's perspective, two executions returning `200` look alike. For the system, one that placed an order and one that merely returned a constant differ completely.

### 6.1 Idempotency does not mean arbitrary skipping

A request carrying an idempotency key may return a stored result on duplicate arrival. However, the system must verify that the key belongs to the right principal/scope, the request payload matches, processing has completed, and the result is reusable. Simply checking "key exists" and returning success can skip an in-flight process or return another transaction's result.

### 6.2 Cache hits also need contracts

A valid cached result typically requires checking:

- **Complete key:** inputs, tenant, user, or permission scope when the result depends on them.
- **Freshness:** TTL, version, invalidation, acceptable consistency level.
- **Special results:** are caching errors, caching nulls, or "not found" permitted?
- **Data mutation:** returning immutable snapshots or copies to prevent unsafe sharing of mutable objects.
- **Concurrency:** concurrent cache misses may invoke business logic together; a plain `HashMap` is unsafe under unsynchronized concurrent reads/writes.

## 7. Standalone Java 17 example: cache hit and rejection before `proceed`

The program below uses a **Java dynamic proxy** to create an interface interception point. The `around` function has three branches:

1. **Invalid input:** throws `IllegalArgumentException`, does not proceed.
2. **Cache hit:** returns stored result, does not proceed.
3. **Cache miss:** proceeds exactly once and stores the result on success.

The original method `price(id)` is assumed to be a **read-only lookup deterministic by ID**, requiring no side effects beyond querying. The example includes a counter to prove **how many times the real method body ran**; this counter is solely for observation, not a business responsibility of price lookup.

Create the file `AroundShortCircuitDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

public class AroundShortCircuitDemo {
    public interface Catalog {
        int price(int productId);
    }

    public static final class CatalogImpl implements Catalog {
        private int executions;

        @Override
        public int price(int productId) {
            executions++;
            System.out.println("BUSINESS call=" + executions);
            if (productId == 5) {
                throw new IllegalStateException("backend down");
            }
            return productId * 100;
        }

        int executions() {
            return executions;
        }
    }

    @FunctionalInterface
    interface Proceed {
        Object call() throws Throwable;
    }

    static Object around(
            int productId, Map<Integer, Integer> cache, Proceed proceed)
            throws Throwable {
        if (productId <= 0) {
            System.out.println("REJECT " + productId);
            throw new IllegalArgumentException(
                    "productId must be positive");
        }

        Integer cached = cache.get(productId);
        if (cached != null) {
            System.out.println("CACHE HIT " + productId);
            return cached; // Do not proceed.
        }

        System.out.println("PROCEED " + productId);
        try {
            Object value = proceed.call(); // Proceed exactly once.
            int price = (Integer) value;
            cache.put(productId, price);
            System.out.println("CACHE STORE " + productId);
            return price;
        } catch (Throwable error) {
            System.out.println("AROUND ERROR "
                    + error.getClass().getSimpleName());
            throw error;
        }
    }

    static Object invokeTarget(
            Catalog target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Catalog wrap(Catalog target) {
        Map<Integer, Integer> cache = new HashMap<>();

        return (Catalog) Proxy.newProxyInstance(
                Catalog.class.getClassLoader(),
                new Class<?>[] { Catalog.class },
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return invokeTarget(target, method, args);
                    }
                    Object[] callArgs =
                            args == null ? new Object[0] : args.clone();

                    if (!method.getName().equals("price")) {
                        return invokeTarget(target, method, callArgs);
                    }
                    int productId = (Integer) callArgs[0];
                    return around(productId, cache,
                            () -> invokeTarget(target, method, callArgs));
                });
    }

    public static void main(String[] args) {
        CatalogImpl implementation = new CatalogImpl();
        Catalog catalog = wrap(implementation);

        System.out.println("RESULT " + catalog.price(2));
        System.out.println("RESULT " + catalog.price(2));

        try {
            catalog.price(-1);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        try {
            catalog.price(5);
        } catch (IllegalStateException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        System.out.println("RESULT " + catalog.price(3));
        System.out.println("EXECUTIONS " + implementation.executions());
    }
}
~~~

Compile and run using JDK 17 or newer:

~~~bash
javac AroundShortCircuitDemo.java
java AroundShortCircuitDemo
~~~

Stdout:

~~~text
PROCEED 2
BUSINESS call=1
CACHE STORE 2
RESULT 200
CACHE HIT 2
RESULT 200
REJECT -1
CALLER productId must be positive
PROCEED 5
BUSINESS call=2
AROUND ERROR IllegalStateException
CALLER backend down
PROCEED 3
BUSINESS call=3
CACHE STORE 3
RESULT 300
EXECUTIONS 3
~~~

### 7.1 Branch-by-branch analysis

| Call | Around advice decision | Proceeded? | `CatalogImpl.price` body ran? | Caller observes |
| --- | --- | --- | --- | --- |
| `price(2)` first time | Cache miss | Yes, once | Yes | `200` |
| `price(2)` second time | Cache hit | **No** | **No** | `200` from cache |
| `price(-1)` | Precondition rejection | **No** | **No** | `IllegalArgumentException` |
| `price(5)` | Cache miss, business error | Yes, once | Yes | `IllegalStateException` |
| `price(3)` | Cache miss | Yes, once | Yes | `300` |

The final `executions` counter equals **3** because only the first lookup for ID 2, ID 5, and ID 3 ran the business body. Cache hits and rejected inputs did not increment the counter.

The fact that `price(5)` threw an error prevented the advice from caching the result, since `cache.put` only runs after `proceed.call()` returns normally. `invokeTarget` unwraps `InvocationTargetException` to forward the original exception from the method body.

### 7.2 What is preserved in the example?

- **Return type:** the interface promises `int`, and advice returns an `Integer` that unboxes to `int`.
- **Value:** the same valid ID returns a stable price within the example's assumptions.
- **Input error:** non-positive IDs are rejected with the chosen exception without running business logic.
- **Backend error:** errors from the method body are propagated; they are not turned into arbitrary cached prices.
- **Scope:** advice covers only calls passing through the `catalog` proxy.

The example uses a plain `HashMap` and counter, **solely to illustrate single-threaded flow**. Under concurrent access, proper synchronization/caching strategies, data freshness, authorization context, stampede protection, and performance requirements are needed. The example also **does not** represent a real user authentication policy.

### 7.3 Why you must not overgeneralize?

This is a Java wrapper simulating around advice. It is **not the syntax of a universal AOP language**, does not weave bytecode, and does not see direct calls like `implementation.price(2)`. In another AOP system, join point timing and how continuations are provided may differ. What can be concluded with certainty is: **if an execution path returns or throws before invoking the continuation, everything beyond the continuation is not called along that path**.

## 8. Multiple nested advice: which layers get skipped?

Suppose the nesting order is:

~~~text
Metrics(
    Cache(
        Authorization(
            Audit(
                Business
            )
        )
    )
)
~~~

If `Cache` returns a result without proceeding, `Authorization`, `Audit`, and `Business` **are skipped**, while `Metrics` outside may record a normal-return branch. This creates a **serious authorization risk**, even if `Authorization` itself is written correctly.

Two safer expressions must be verified against the contract:

1. Place **unbypassable permission checks** in an outer layer before the cache branch, so every request is authorized before retrieving data.
2. Or ensure the cache layer **enforces reliable authorization policies itself** when returning data and partitions cache keys properly; security cannot be proven merely by naming something "cache."

A suggested structure—not the default order of any tool:

~~~text
Authorization(
    Metrics(
        Cache(
            Business
        )
    )
)
~~~

In this example, every request enters `Authorization` first. Still, verify that no outermost advice **returns early before the permission check**, and that every path requiring protection is intercepted. Security contracts are **whole-flow invariants**, not isolated properties of an aspect's name.

### 8.1 Advice inside and outside are not the same

When `Cache` sits outside `Metrics`:

~~~text
Cache(Metrics(Business))
~~~

a cache hit prevents `Metrics` from running; measurements see only cache misses. When `Metrics` sits outside `Cache`:

~~~text
Metrics(Cache(Business))
~~~

every call through the wrapper is measured, including cache hits. Both designs can be right if the measurements are named clearly: **processing time inside cache** versus **full-request latency**.

Similarly, if auditing must count **every user request**, it cannot reside solely inside a layer that caching skips. Define measurement boundaries and event boundaries before configuring advice order.

## 9. Contract of `proceed`: zero times, once, multiple times

### 9.1 Zero times — short-circuit

~~~text
if validCacheHit:
    return cachedValue
if forbidden:
    throw policyError
~~~

Must prove the replacement behavior obeys the contract; inner advice and business logic may not run.

### 9.2 Once — standard wrapping

~~~text
before()
try:
    return proceed()
finally:
    after()
~~~

Here the inner part is requested to execute once. However, another inner advice can still short-circuit, so "calling `proceed`" alone does not prove the real business body ran.

### 9.3 Multiple times — intentional retry or repetition

~~~text
for attempt in allowedAttempts:
    try:
        return proceed()
    catch retryable:
        continue
throw lastFailure
~~~

This is **pseudocode**, applicable only when the AOP mechanism allows re-invoking the continuation appropriately. Re-invoking can repeat side effects, send duplicate requests, or corrupt transaction states. If business logic is not idempotent, a misplaced retry advice can cause severe consequences.

**Distinguish counting units:** one logical request may execute multiple attempts, whereas a cache hit may execute zero attempts. Metrics and audits must reflect the proper unit.

## 10. Responsibilities toward transactions, locks, and resources

If around advice opens a resource before choosing to short-circuit, it still must close the opened resource. For example:

~~~text
resource = open()
try:
    if cacheHit:
        return cachedResult
    return proceed()
finally:
    close(resource)
~~~

Here `finally` runs upon exiting the scope even if the cache branch executes `return`. If the author returns outside or before the resource-management block, check where the resource was opened.

However, an outer short-circuit before a transaction can leave **an inner transaction advice uninvoked**. That can be fine if no transaction is needed for a cache hit, yet wrong if the contract requires recording transactions or specific consistency guarantees.

With locks and synchronization, an advice must not carelessly hold a lock across async handoffs, skip `unlock`, or alter lock ordering. If advice intervenes inside a lock-held region, calling logging or accessing caches can increase contention or cause deadlocks; keep work fast with proper concurrency strategies.

## 11. Fallbacks, circuit breakers, and transparency

### 11.1 A fallback is not automatically success

An around advice can return a fallback when a service is unavailable, but the contract must clarify: is the fallback a **valid final value**, **explicitly marked degraded data**, or **a transformed failure**?

For instance, a price-reading API may allow returning cached prices marked "stale" if the contract explicitly permits it. A financial API requiring current quotes may **not** be allowed to do so. Returning wrong data silently gives the caller a "false success."

### 11.2 Circuit breakers can reject before proceeding

When a circuit is open, advice can throw a "service temporarily unavailable" error before hitting the backend. This is a valid short-circuit if allowed. You must specify exact error types, retry hints, timeouts, open-circuit duration, and recovery rules.

### 11.3 Do not swallow exceptions just to keep the path green

Catching all exceptions and returning `null`, `0`, an empty string, or a default result usually **breaks the contract** when those values carry valid domain meanings. Classify recoverable errors, rejection cases, programming bugs, and states where no safe result can be inferred.

## 12. Observing and tracing accurately when business logic does not execute

If you only count executions of the method body, cache hits are not "backend executions." If you count user-facing requests, a cache hit **is still** a request.

Metrics should have clear names and scopes:

| Metric | Counts cache hit? | Explanation |
| --- | --- | --- |
| `requests` | Yes | Number of requests entering the outermost boundary |
| `backend_attempts` | No | Only executions actually proceeding toward backend per observation point |
| `cache_hits` | Yes | Requests served from cache |
| `policy_rejections` | Yes | Times advice rejected according to policy |
| `backend_errors` | No for cache hits | Errors only from actual backend calls |
| `end_to_end_latency` | Yes | If instrumentation wraps outside the short-circuit branch |
| `backend_latency` | No | If measuring only the backend invocation region |

"Yes/No" in the table depends on the stated instrumentation locations, not a platform default.

Traces should clearly indicate **cache hit, policy reject, fallback, attempted backend** so operators do not assume business code ran when it did not. When an outer around advice short-circuits, inner spans/audits may not appear; that is why overall request instrumentation usually belongs outside layers that can short-circuit.

## 13. Pitfalls when choosing interception points

An around advice is meaningful only at **join points actually woven**. Suppose a mechanism uses interface proxies:

- Calls through the proxy can be intercepted by advice.
- Direct calls to the target object can bypass the proxy.
- Internal calls from one method to another on the target object may not route through the proxy.
- If only method calls are intercepted without supporting method execution, some entry paths to the body may sit outside observation scope.
- Inheritance, overloads, bridge/synthetic methods, or generated classes can affect signatures/call paths; verify per platform.

For security systems, never place all protection inside an around advice that sees only part of the call paths. Establish trusted boundaries **covering every protected access point**, combined with business invariants where appropriate. A "syntactically valid" pointcut does not prove full protection coverage.

## 14. Common mistakes

1. **"Not calling `proceed` is always a bug."** False. Cache hits, valid rejections, or defined fallbacks may intentionally skip continuing.
2. **"When not proceeding, returning the right type is enough."** False. Postconditions, exceptions, side effects, consistency, security, and observability still apply.
3. **"A cache hit means business ran successfully this time."** False. There may have been zero backend executions for the current request.
4. **"Returning `null` works for any method."** False for primitives, `Optional`, non-null contracts, and completion handles.
5. **"Returning from advice stops all other advice immediately."** False. Outer layers already entered can still run after/finally; only inner layers are skipped.
6. **"An advice calling `proceed` guarantees the business body runs."** False if an inner advice has authority to short-circuit.
7. **"All backend errors should be converted to a default result."** False unless fallback is part of the contract.
8. **"`void` has no side effects."** False. Many void methods exist primarily to produce side effects.
9. **"Keying a cache by input arguments alone is safe."** False if results also depend on permissions, user, tenant, version, or time.
10. **"Authorization advice inside cache still always runs."** False if cache returns early without proceeding.
11. **"Skipping the backend guarantees idempotency."** False without a protocol recording request state and corresponding results.
12. **"One around-advice model works identically in every framework."** False; verify how each mechanism supports continuations, result replacement, and exceptions.

## 15. Design checklist for a short-circuit branch

Before implementing an around advice that may skip calling proceed, answer:

1. **Selection point:** does the pointcut apply to method call or method execution? Does it cover every desired entry path?
2. **Context:** where does advice get data? Which runtime data are trusted? Need to distinguish target, caller, and parameters?
3. **Short-circuit reason:** cache hit, validation reject, authorization deny, circuit open, fallback, or dedup?
4. **Type contract:** does the replacement result match type/unit/nullability/generics and completion state?
5. **Error contract:** does the exception type or failure signal suit callers? Is cause preserved without masking critical errors?
6. **Postconditions:** does the caller receive valid state even though the body did not execute?
7. **Side effects:** what must happen? What is allowed to be skipped?
8. **Security:** could permission checks be skipped by an outer layer? Could cache be improperly shared across users/tenants?
9. **Advice order:** which outer/inner layers are skipped, and which still clean up or audit?
10. **Resources:** are locks, transactions, connections, and temporary contexts cleaned up on every path?
11. **Concurrency:** are there race conditions, cache stampedes, in-flight requests, or duplicate retries?
12. **Observability:** do logs/metrics accurately report `cache-hit`, `rejected`, `fallback`, `attempted`?
13. **Asynchronous behavior:** does it return a valid completion handle reporting completion/failure/cancellation per contract?
14. **Feasibility:** does the AOP platform truly support the join point kind, around advice, and continuation the design needs?

If you cannot answer a critical item, **do not treat a single `return` statement as sufficient to replace original execution**.

## 16. Self-assessment exercises

### Exercise 1: Cache before authorization check

Given the model:

~~~text
Cache(Authorization(Business))
~~~

Cache finds a result for an ID and returns directly without proceeding. What happens?

**Answer:** `Authorization` and `Business` inside do not run. If permission checking is mandatory on every read, the design risks a security breach. Place the authorization barrier outside the short-circuit path or integrate reliable access control at the cache return branch with properly partitioned cache keys.

### Exercise 2: Returning the wrong type

The original method returns `int`, yet a proxy handler returns `null` to "skip" the original part. Is this a valid substitution?

**Answer:** no. Unboxing `null` to `int` can throw `NullPointerException`. Even if returning `0`, you must prove `0` is a valid result according to business semantics.

### Exercise 3: Caching a write method

A method `void submitOrder(Order)` is responsible for creating an order. Can a cache hit skip proceeding and return normally?

**Answer:** you cannot assume so. Supporting repeated requests requires a reliable idempotency/dedup protocol proving the equivalent request completed and state is preserved. Arbitrarily skipping a write operation breaks the contract.

### Exercise 4: Exception after proceeding

Advice calls `proceed`, business logic throws an error, and advice catches it and returns a fallback. Is this a case of "not proceeding"?

**Answer:** no. It already called the inner part and **converted the failure path** into a result; partial side effects may still have occurred. You must inspect rollback policies and fallback semantics.

### Exercise 5: Metrics inside cache

~~~text
Cache(Metrics(Business))
~~~

On a cache hit, do metrics record anything?

**Answer:** if cache returns early without proceeding, inner `Metrics` does not execute. If every request must be measured, place measurement outside the short-circuit scope.

### Exercise 6: Early return inside `try/finally`

An around advice opens a resource and returns a cached value inside the `try` block. What must be guaranteed?

**Answer:** the `finally` of that scope must still run to clean up the resource. Cleanup code must also not accidentally drop the result or mask an original exception.

### Exercise 7: Asynchronous methods

A method promises to return `CompletionStage<Result>`. Is returning `null` immediately on a cache hit equivalent to returning the cached result?

**Answer:** no. The caller expects an object representing completion. If short-circuiting is valid, return an appropriate completion handle per contract, preserving error, cancellation, and context rules.

## 17. Summary

**Not calling proceed in around advice** can be a valid and effective design technique: returning cached results, rejecting requests, or providing fallbacks. Yet that holds only when policy allows shortening the execution path and observable results **still satisfy the contract**.

Always separate three tasks:

- **Control decision:** call the continuation or short-circuit?
- **Contract preservation:** are return type, value, errors, side effects, security, consistency, and resource lifecycles still intact?
- **Interception scope:** do join points/pointcuts and multi-advice ordering ensure all mandatory behaviors still occur?

Core takeaway: **around advice has the power to replace execution paths, but that power carries the responsibility to prove the replacement behavior is valid**. When in doubt about postconditions or security, never skip `proceed` merely because a return value looks plausible.
