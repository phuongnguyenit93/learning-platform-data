# Designing Small, Focused Advice with Minimal Side Effects

## 1. Why does advice design matter?

In **Aspect-Oriented Programming (AOP)**, *advice* is additional behavior injected at a **join point** (an interceptable execution point) selected by a **pointcut**. Advice is very useful for cross-cutting concerns such as metrics, auditing, tracing, policy checks, or resource cleanup: many places need the same rule, yet business code need not repeatedly call the same boilerplate helper.

The very trait that makes advice useful also makes it hazardous: **the extra code runs without appearing explicitly at the business call site**. An overly large advice with heavy side effects or arbitrary result modifications can impact hundreds of methods without maintainers noticing. Therefore, the core principle is:

> **An advice should have a single clear purpose, a small impact contract, and an appropriately scoped pointcut.** If designed purely for observation, it should preserve business results, exceptions, and execution counts.

For example, when calling `submitOrder()`:

- **Core business:** validate order rules, update order state, and return the result.
- **Audit advice:** record "started / completed / failed" events using permitted data.
- **Metric advice:** record completion counts and latency under stable labels.
- **Tracing advice:** attach or propagate correlation identifiers to the tracing system.

These behaviors may apply to the same join point, yet **should not necessarily be crammed into one single advice**. Splitting them makes it easier to read, test, change, and decide error policies for each concern independently without dragging along the rest.

## 2. Four boundaries to clarify before writing advice

Maintainable design starts with concrete questions, not with a massive `around` function.

| Boundary | Question | Contract example |
| --- | --- | --- |
| **Application point** | At which join points does advice run? | Only order-writing operations at the API boundary |
| **Timing** | Before, after success, after error, or around? | Audit success on normal return; failure on exceptional exit |
| **Data** | What does advice need to inspect and what may it store? | Operation name and exit kind; do not log customer payloads |
| **Impact** | What is advice allowed to change? | Observe only; do not modify parameters, results, or exceptions |

An advice **without a sensible pointcut** will not solve the right problem: if the pointcut is too broad, it logs excessively or slows unrelated paths; if too narrow, needed behavior is missing. Yet **pointcut and advice remain two separate responsibilities**. The pointcut expresses "where"; the advice expresses "what to do."

Designing "small" does not mean only a few lines of code. An advice can call an independent service to enforce a complex policy, as long as readers see **one clear purpose** and **an explicit contract** at the interception boundary.

## 3. Single-responsibility principle: each advice answers one question

An advice shows design smell when it simultaneously writes audits, mutates inputs, retries, manages caches, converts exceptions, and alters return values. Those responsibilities differ in requirements, risk, execution counts, and failure handling.

Comparison:

| Design pattern | Characteristics | Maintenance risk |
| --- | --- | --- |
| **"All-in-one" advice** | One `around` doing auth, logging, retry, cache, timing | Implicit ordering dependencies; hard to pinpoint which part failed |
| **Audit advice** | Only emits pre/post events with minimal data | Audit policy can be tested separately |
| **Metric advice** | Only measures/counts using bounded labels | Overhead can be measured and backends swapped independently |
| **Authorization advice** | Only enforces access decisions at defined boundaries | Clear rejection contract; does not obscure domain rules |
| **Retry advice** | Only manages forwarding attempts per safe policy | Controls idempotency and attempt limits |
| **Transformation advice** | Only alters results per a published requirement | Tests return types and caller contracts |

Separating into many aspects is not always mandatory: **separation of concerns** is the real goal. An engine can provide different advice types within the same aspect while implementation code is split into well-named functions/services. Conversely, splitting into many classes where each class still handles multiple policies does not improve design.

A helpful naming technique: advice names should indicate the **cross-cutting action** and **scope**—such as `recordOrderCompletion`, `countApiFailures`, `traceExternalCalls`. Avoid generic names like `handleEverything` or `doMoreWork` that prevent readers from predicting impact.

## 4. Choose the least powerful advice kind sufficient for the requirement

Advice kinds carry different intervention powers. Use the **simplest kind that satisfies the requirement**, rather than always reaching for `around` because of its flexibility.

| Need | Usually suitable advice kind | Notes |
| --- | --- | --- |
| Record start event | **Before** | No return value available |
| Record only normal completion | **After returning** | Normal does not equal business success |
| Record exception escaping join point | **After throwing** | Observing errors differs from swallowing or replacing them |
| Cleanup/metrics on both branches | **After / finally** | Preserve root error cause and cleanup scope |
| Need direct execution control | **Around** | Must manage `proceed`, results, exceptions, and call count |

Suppose you only want to print when a method completes normally. `After returning` states that exact intent and does not require deciding whether to invoke the target. If you use `around`, a single mistake forgetting `proceed` can prevent business logic from **running**, or calling `proceed` twice can cause **duplicate side effects**.

However, **around** is completely reasonable when you need to wrap a call to measure accurate duration across both branches, apply caching, or coordinate retries. What matters is **exercising only the authority permitted by the contract**, rather than dogmatically avoiding any advice type.

## 5. What does a "minimal side effects" contract mean?

A *side effect* is an observable state change beyond a pure return value. Advice designed to write audits or metrics **still has valid side effects**—it records an event or increments a counter. "Minimal side effects" does not mean "forbidden to log"; it means **causing only the side effects required for the declared purpose, with minimal impact on business logic**.

For observational-only advice, use these invariants as design criteria:

1. **Do not change the business result:** the caller receives the exact same value and type as without advice.
2. **Do not change exception types or semantics:** the original exception propagates unless a published transformation policy exists.
3. **Do not arbitrarily alter target invocation count:** one call through an observational aspect leads to exact one business invocation if the path normally does so.
4. **Do not mutate input data or result object graphs:** avoid writing mutable data into shared places or mutating objects in ways the caller does not expect.
5. **Do not insert unboundedly slow calls on hot paths:** observation work must have reasonable cost and timeouts.
6. **Do not expose data beyond purpose:** log minimal information and restrict storage access.

Every rule has exceptions based on system needs. For instance, authorization advice may intentionally reject access, caching advice may skip calling the target, and retry advice may call multiple times. Yet those differences must appear in the **name, contract, documentation, and tests**, never hidden behind an advice named "logging."

## 6. Safe data observation: inputs, outputs, exceptions

An advice may receive method metadata, arguments, results, or exceptions. Having access to data **is not permission to log all of it**.

### 6.1. Parameters and results

Do not print `Arrays.toString(args)` or blindly serialize results across all join points, especially for accounts, payment details, tokens, passwords, or personal data. Instead, consider logging only:

- Normalized operation names or codes.
- Permitted result codes rather than full responses.
- Duration, counts, and normal/exceptional completion status.
- Correlation IDs generated for observation—never use auth tokens as trace IDs.

An object's `toString()` can also be slow, touch sensitive data, traverse huge structures, or throw errors itself. **Never assume `toString()` is always safe to observe.** If advice only needs to check `result == null` or result type, use minimal checks instead of dumping contents.

### 6.2. Mutable objects

If a method returns a mutable `List<Order>` and advice executes `result.clear()`, the caller sees an empty list even though the advice did not swap the reference. Likewise, advice mutating an input map can cause the target to process altered data. That is real business interference, no longer just event recording.

When intentional data transformation is needed, use a layer with an explicit contract—typically `around` or a corresponding transformation mechanism—and test before/after behavior explicitly. Observational advice should treat visible objects as **read-only by policy**, even when the Java type is not truly immutable.

### 6.3. Exceptions

Error-recording advice should distinguish **error class**, handling tags, and fields that might expose data. Not every exception message is safe to store, as it can contain emails, internal paths, or raw user inputs.

An `after throwing` advice that only logs and forwards differs from advice catching and **swallowing** exceptions. Swallowing errors can make the caller believe an operation succeeded. If requirements call for converting `SQLException` into `StorageUnavailableException` (conceptual example), that is a contract-changing policy needing separate tests, not something hidden inside audit advice.

## 7. Errors in advice itself: fail-open, fail-closed, and criticality

One of the hardest challenges is **the observer itself failing**. For example, the metrics backend is overloaded, the audit sink cannot write, a serializer fails, or an event-publishing API times out. We must answer:

> When the observation tool fails, should business logic continue operating or be rejected?

There are at least two policies:

| Policy | Meaning | When to consider | Risk |
| --- | --- | --- | --- |
| **Fail-open** | Let business proceed despite observation channel error | Non-mandatory technical metrics/logs | Lost observation data; needs separate monitoring signal |
| **Fail-closed** | Prevent business from proceeding when mandatory behavior fails | Contractual control or mandatory compliance audit | Reduced availability; infrastructure issues can block transactions |

**There is no single right choice for every advice.** If auditing is a mandatory compliance requirement, silently ignoring failure can violate requirements. If it is only an auxiliary latency chart, throwing an exception to the caller because the metrics system went down may be inappropriate. The policy must be agreed upon upfront, named, and tested by simulating backend failures.

Even with fail-open advice, do not blindly "swallow all `Throwable`": that can mask critical `Error`s or break system correctness. Limit caught errors to permitted infrastructure types, signal incidents, and avoid fallbacks creating recursive loops. With fail-closed, clarify when to reject, which error type to return, and when rollbacks or transaction side effects may already have occurred.

**Timing order matters:** if mandatory auditing must finish before a transaction is accepted, writing only in `after returning` may be too late to ensure atomicity. When transactional constraints exist, an outbox pattern or appropriately designed data synchronization may be needed. Advice does not automatically turn two independent systems into a single atomic transaction.

## 8. Runnable Java 17+ example: separating audit and metrics

The following example implements a **minimal AOP model using a JDK dynamic proxy**. The goal is not to supply a general pointcut engine, but to make the design clear:

- `OrderCore` holds only business logic and throws a contract error when quantity is invalid.
- `AuditAdvice` only logs start/success/failure events, without logging sensitive inputs or altering results.
- `MetricAdvice` only counts **completed calls**, including both successes and failures, using `AtomicInteger`.
- The `instrument()` adapter selects strictly the `submit` method and composes the two advices in a clear order. `health()` does not match, so both advices are skipped.
- `callTarget()` unwraps `InvocationTargetException` so the caller sees the original business cause.

**This is a standalone Java program**, not syntax of a dedicated AOP engine. Create file `SmallAdviceDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public final class SmallAdviceDemo {
    interface OrderService {
        String submit(int quantity);
        String health();
    }

    static final class OrderCore implements OrderService {
        @Override
        public String submit(int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            System.out.println("BUSINESS submit");
            return "accepted:" + quantity;
        }

        @Override
        public String health() {
            return "READY";
        }
    }

    @FunctionalInterface
    interface Proceeding {
        Object proceed() throws Throwable;
    }

    static final class AuditAdvice {
        Object apply(String operation, Proceeding next) throws Throwable {
            System.out.println("AUDIT begin " + operation);
            try {
                Object result = next.proceed();
                System.out.println("AUDIT success " + operation);
                return result;
            } catch (Throwable error) {
                System.out.println("AUDIT failure " + operation + " "
                        + error.getClass().getSimpleName());
                throw error;
            }
        }
    }

    static final class MetricAdvice {
        private final AtomicInteger completed = new AtomicInteger();

        Object apply(Proceeding next) throws Throwable {
            try {
                return next.proceed();
            } finally {
                completed.incrementAndGet();
            }
        }

        int completedCalls() {
            return completed.get();
        }
    }

    static Object callTarget(OrderService target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static OrderService instrument(OrderService target, AuditAdvice audit,
                                   MetricAdvice metrics) {
        return (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[] { OrderService.class },
                (proxy, method, args) -> {
                    Proceeding original = () -> callTarget(target, method, args);
                    if (!method.getName().equals("submit")) {
                        return original.proceed();
                    }
                    return metrics.apply(
                            () -> audit.apply("submit", original));
                });
    }

    public static void main(String[] args) {
        AuditAdvice audit = new AuditAdvice();
        MetricAdvice metrics = new MetricAdvice();
        OrderService service = instrument(new OrderCore(), audit, metrics);

        System.out.println("STATUS " + service.health());
        System.out.println("RESULT " + service.submit(2));
        try {
            service.submit(0);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
        System.out.println("METRIC completed=" + metrics.completedCalls());
    }
}
~~~

Compile/run on JDK 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 SmallAdviceDemo.java
java SmallAdviceDemo
~~~

Verified output:

~~~text
STATUS READY
AUDIT begin submit
BUSINESS submit
AUDIT success submit
RESULT accepted:2
AUDIT begin submit
AUDIT failure submit IllegalArgumentException
CALLER quantity must be positive
METRIC completed=2
~~~

### 8.1. Reading the success flow

`health()` does not match; it simply returns `READY` and **produces neither audit nor metrics**. For `submit(2)`, the adapter applies `MetricAdvice` wrapping outside `AuditAdvice`:

~~~text
MetricAdvice.enter
  AuditAdvice.begin
    OrderCore.submit(2) -> "accepted:2"
  AuditAdvice.success
MetricAdvice.finally increments completed
Caller receives "accepted:2"
~~~

`AuditAdvice` does not modify `"accepted:2"`, and `MetricAdvice` returns the exact result of the inner layer. The caller's result is preserved. `MetricAdvice` only counts after the inner layer finishes, without needing to know what data type was returned.

### 8.2. Reading the failure flow

For `submit(0)`, business logic throws `IllegalArgumentException` right before the `BUSINESS submit` statement. `AuditAdvice` records the exception type and rethrows that exact object. `MetricAdvice` increments the counter in `finally` and lets the exception continue to the caller. There is no `AUDIT success` or `RESULT` for the failing call.

**The counter `completed=2` is not the count of successes.** It counts two `submit` completions (one normal, one exceptional). If you want separate success and failure counts, define **two clearly named metrics** or a status classification mechanism, rather than ambiguously naming a `finally` counter `successes`.

### 8.3. Design limitations of the example

- `System.out.println` is only an illustrative sink, not production audit infrastructure with storage guarantees; if the sink fails, the outcome can be impacted. The example **does not implement fail-open/fail-closed**; decide the policy before real use.
- The selector `method.getName().equals("submit")` is kept simple for readability. When overloads exist, filter additionally by signature/annotation to avoid unintended application.
- JDK proxies only intercept calls **through the interface proxy**. Calling `new OrderCore().submit(2)` directly skips advice; self-invocation inside the target can also bypass the proxy.
- `AtomicInteger` handles concurrent counter increments yet does not automatically solve context sharing, security, or audit atomicity.
- Both advices use a form of **around wrapper** to clearly illustrate forwarding contracts. In an AOP engine with separate `before`, `after returning`, `after throwing`, and `finally` types, place execution at the spot matching each advice's purpose.

## 9. Separating the observation point from the event-writing mechanism

Well-written advice can act as an **adapter**: reading minimal context and calling a dedicated service. For example, audit advice does not need to know HTTP shipping logic, JSON formatting, connection lifecycles, message broker retries, or storage destinations. Those details belong to the **audit sink/transport**; pointcuts and advice decide only **when to emit an event and which data to emit**.

Diagram:

~~~text
selected join point
      |
      v
  AuditAdvice
      |
      +--> AuditEvent {operation, outcome, correlationId}
                   |
                   v
              AuditSink
                |
         +------+------+
         |             |
      Storage       Queue/Stream
~~~

This diagram is not advice to use a queue in every situation. The key point is **separating event decision from how it is recorded**. If auditing has durability or transactional consistency requirements, choose the sink and guarantee mechanism according to requirements; pushing an event onto a queue does not automatically guarantee "zero data loss."

Small interfaces are easy to fake in tests:

~~~java
interface AuditSink {
    void record(AuditEvent event);
}

record AuditEvent(String operation, String outcome) {}
~~~

This is an **illustrative contract snippet**, not a standalone runnable program. Advice can supply a small `AuditEvent`, while a fake sink in unit tests captures exact events and simulates errors. You do not need to mock the entire AOP engine to test serialization or storage decisions.

## 10. Advice ordering and indirect side effects

Two small advices combined in the wrong order can still cause unexpected behavior. Suppose we have auditing, authorization, retry, and metrics:

~~~text
Timing
  Audit
    Authorization
      Retry
        Business
~~~

If authorization rejects before business runs, auditing outside authorization can see the rejection event; auditing inside authorization may **never run at all**. If retry sits inside metrics, one metric may cover all attempts combined; if metrics sit inside retry, each attempt can be measured separately. Metric names must reflect what they actually count.

There is no single "standard" order for every application. Specify upfront:

1. Who has authority to block the target?
2. Who needs to see authorization rejections as well?
3. Does target invocation count change when retrying?
4. Which advice starts and stops measurements?
5. When an advice throws, how will outer layers perceive it?
6. Does an inner advice alter the result before an outer advice sees it?

**Precedence belongs to the concrete AOP contract**, never guessed from file names, method order, or class declaration order. Write integration tests with the chosen order rather than only unit-testing each advice alone.

### 10.1. Distinguishing target errors from advice errors

Suppose an after-returning advice itself throws `IllegalStateException` while serializing the result. The target completed normally, yet an outer wrapper may observe **exceptional completion**. If it mechanically logs "business failed," metrics will be wrong.

Distinguish at least three sources: business errors, intentional policy rejections, and infrastructure errors caused by advice itself. Do not collapse every exception in an advice chain under the same `"business_failure"` label.

### 10.2. Avoiding recursion when advice logs

If a pointcut selects every service call and the audit sink also uses a service within that set, an audit event can trigger the audit advice again, continuing infinitely. Ways to reduce risk:

- Exclude logging or audit sink classes/contracts from the pointcut.
- Maintain a clear technical boundary between observation and event emission.
- If reentrancy blocking is needed, manage a per-call scoped guard, clean up in `finally`, and test nested invocations.

Never use a naive global `static boolean` as a guard: it can wrongly block across threads, fails with nesting, and easily gets stuck after exceptions.

## 11. Shared state and thread-safety

A single advice can be reused across thousands of concurrent calls. That makes mutable fields worth scrutinizing:

- **Do not store per-call data in fields of a singleton advice** without isolation. For example, a `currentUserId` field can be overwritten by another thread.
- **Immutable configuration** such as service names or policy IDs is safer when initialized once.
- **Shared counters** can use `AtomicInteger`, `AtomicLong`, `LongAdder`, or a metrics system depending on precision/load needs.
- **Per-request context** can be provided via advice arguments, engine-managed context, or appropriate propagation; never assume `ThreadLocal` follows `CompletableFuture` across threads.

In the example, `AuditAdvice` holds no per-call state. `MetricAdvice` holds only a shared `AtomicInteger`, suitable for illustration and simple concurrent updates. In production, measure overhead and avoid high-cardinality metric labels like every order ID or user ID, as they can blow up cardinality and memory.

## 12. Asynchrony and return values

A method `CompletableFuture<Result> start()` can return a Future immediately while internal work is not yet finished. `After returning` advice observes normal return of the **method**, not necessarily **task completion**. If auditing only counts "request accepted," that can be the right point. If you want to count "order ultimately completed successfully," observe Future completion or the corresponding business event.

Do not force every async call to block a thread or call `join()` inside advice merely to obtain the result: that can alter latency, deadlocks, timeouts, and exception handling. Instead, use callbacks or appropriate instrumentation when needed, with contracts for cancellation and exceptional completion.

Practical tip: **name metrics/events after the actual moment measured**. `requestAccepted` differs from `taskCompleted`; `methodReturnedNormally` differs from `businessSucceeded`. Accurate naming prevents confusion even when advice logic is small.

## 13. Tool interception capability is part of the contract

Good advice running in the wrong places still yields an unpredictable system. With AOP, confirm the technology in use can observe the chosen join point kinds:

| Mechanism / call path | What can differ |
| --- | --- |
| Interface-based proxy | Typically sees only calls through the interface proxy |
| Subclass-overriding proxy | Has limits on `final`/`private`, depending on technique |
| Bytecode weaving | Can inject deeper if engine supports point kind and classes are woven |
| Self-invocation `this.method()` | Can bypass proxy on internal calls |
| Constructors, field access, exception handlers | Not every engine supports these join points |
| Async tasks | No automatic guarantee of thread/task context propagation |
| Method call vs. method execution | Can be two different join points with different scopes |

Do not claim "declaring a pointcut guarantees applying to every method" or "every engine shares the same advice syntax." Test **real call paths** across proxy/weaving boundaries and non-matching cases. This matters especially when using advice for authorization or mandatory auditing, because a bypass path can defeat the protective policy.

## 14. Process for refactoring an overly large advice

When you encounter a long advice with many concerns, improve it step by step:

1. **List all existing side effects:** logger calls, DB writes, input mutations, output replacements, retries, exception conversions, timing, cache updates.
2. **Trace the current order of behavior:** before target, after normal return, after exception, in finally. Note `proceed` counts and conditions where target is skipped.
3. **Split policies by purpose:** auditing, metrics, authorization, retry, transformation. Name contracts clearly.
4. **Move infrastructure logic to dedicated services:** e.g., extract serialization and transport out of audit advice.
5. **Define failure policies for each part:** mandatory auditing differs from auxiliary metrics.
6. **Pick the advice kind with minimum control power:** do not keep everything inside `around` if simpler options exist.
7. **Fix component precedence** and run error/return/cancellation cases.
8. **Compare behavior before and after refactoring:** return values, exception types, target invocation counts, audit events, metrics, and durations.
9. **Test paths bypassing advice:** direct target calls, self-invocation, overloads, and async tasks.
10. **Measure overhead** under representative load, not only correctness in unit tests.

Good refactoring does not necessarily mean fewer total lines. The goal is **reducing coupling and risk**, so changing a logging policy does not alter retry logic or business API contracts.

## 15. Test matrix for a small, safe advice

| Test case | Purpose | Expectation |
| --- | --- | --- |
| Selected call, normal return | Preserve result | Caller receives original result |
| Selected call, throws exception | Preserve error | Caller receives same cause/error type per contract |
| Unselected point | Verify pointcut | No advice side effects produced |
| Selected call run a second time | Invocation count | Does not duplicate target outside policy |
| `null` result | Safe observation | Does not raise `NullPointerException` |
| `void` or primitive method | Correct data types | No invalid casts |
| Audit sink fails | Error policy | Fail-open/closed per contract, appropriate alert |
| Two advices apply together | Verify order | Events and metrics match exact scope |
| Concurrent calls | Shared state | No races or data leaks across calls |
| `CompletableFuture` case | Distinguish timing | Does not label method return as task completion |
| Direct target call | Verify interception | Do not assume proxy advice runs automatically |
| Recursive/looping logging point | Verify reentrancy | Does not create an infinite call chain |

**Do not only call the advice function directly in a unit test.** That checks the advice algorithm yet fails to verify pointcuts, weaving, proxies, and actual ordering. Include at least one integration test traversing the application's real interception path.

A very useful criterion is a **behavior-preserving test** for observational advice:

~~~text
runWithoutAdvice(input) -> (result, exceptionType, businessCallCount)
runWithAdvice(input)    -> (result, exceptionType, businessCallCount)

Expectation:
  result and exceptionType equivalent per contract
  businessCallCount does not increase unintentionally
  only permitted observations appear additionally
~~~

This is pseudocode describing a test, not standalone runnable code. If advice intentionally alters behavior, replace the corresponding assertions with the **published transformation contract**, rather than silently dropping tests.

## 16. Common design mistakes

1. **One advice managing every responsibility:** combining auditing, caching, retry, auth, result mutation, and exception conversion; hard to isolate bugs and implicit dependencies.
2. **Using `around` when only single-point observation is needed:** needlessly expands flow-control power.
3. **Forgetting `proceed` or calling it twice:** skips business execution or duplicates side effects.
4. **Logging raw payloads or sensitive exception messages:** security risk and high cost.
5. **Mutating mutable results/args when advice is described as "observe only":** caller and target receive out-of-contract data.
6. **Swallowing all logger errors:** can lose mandatory audits or hide severe infrastructure errors.
7. **Letting metrics errors throw and break business results:** if policy defines fail-open metrics, this breaks the contract.
8. **Non-thread-safe counters in shared advice:** unstable counts under concurrent load.
9. **Not checking precedence:** auditing may miss auth rejections; metrics may measure the wrong region or miscount retries.
10. **Not excluding logger from pointcut:** creates reentrancy and infinite call loops.
11. **Treating normal return as business success:** `Result.failure` or `false` can be normal results.
12. **Assuming proxies see every call:** self-invocation, direct target calls, and unsupported join point kinds can bypass.
13. **Adding slow network calls to every hot path:** increases tail latency even though business logic didn't change.
14. **Hiding business invariants inside technical advice:** hides critical conditions from domain code readers and makes bypasses dangerous.

## 17. Self-check questions

**Question 1.** Can logging advice still have side effects?  
**Answer:** Yes. It writes data somewhere else; the goal is **permitted, minimal, and predictable** side effects, not strictly zero side effects.

**Question 2.** Why might metrics and auditing be better as two separate advices?  
**Answer:** They have different purposes, data, infrastructure, and error-handling policies; separating responsibilities allows independent testing and evolution.

**Question 3.** If auditing fails and lets the logger exception replace the business exception, has an "observe-only" advice preserved its contract?  
**Answer:** No. The caller may see a different error type; decide fail-open/fail-closed explicitly and test it.

**Question 4.** `MetricAdvice` increments `completed` in `finally`. Can this be called the count of successful transactions?  
**Answer:** No; the counter includes both normal and exceptional completions within the enclosed scope.

**Question 5.** Why test that `health()` does not match the pointcut?  
**Answer:** Testing **non-selected** cases catches overmatching, preventing advice from running unnecessarily.

**Question 6.** If an advice needs to retry `submitOrder()`, is keeping one `proceed` the right contract?  
**Answer:** Retry may intentionally call multiple times; therefore specify max attempts, retryable errors, and protect business idempotency/side effects.

**Question 7.** Can after-returning on a Future-returning method be used to conclude the task succeeded?  
**Answer:** No. It may only show that the method returned the Future normally; the task might not have completed yet.

## 18. Summary

**Good advice not only "runs at the right time" but also "does only what it was assigned to do."** Restrict each advice to one clear purpose, select the least-privileged advice kind that fits, design safe data observation, and specify a separate policy for when the advice itself fails. For observational advice, prioritize **preserving return values, exceptions, and target invocation counts**; intentional changes must be published, tested contracts. Finally, check multi-advice ordering, shared state, proxy/weaving coverage, and async paths so cross-cutting behaviors genuinely improve maintainability instead of creating hard-to-trace side effects.
