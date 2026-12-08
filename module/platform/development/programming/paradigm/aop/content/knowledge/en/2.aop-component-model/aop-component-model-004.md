# Advice Is the Behavior Executed at the Selected Point

## 1. Advice in the Aspect-Oriented Programming Model

In **Aspect-Oriented Programming (AOP)**, **advice** is the additional behavior executed at a selected execution point. While a **pointcut** answers "which points are selected?", **advice** answers "what must be done at that point and when?". Advice is commonly used for logging, auditing, performance measurement, tracing, access control at technical boundaries, or resource management. It keeps cross-cutting policies from mixing into business algorithms.

For example, a `pay()` operation may need to record "begin", perform the payment, record "success" or "failure", and always update timing metrics. Calculating charges and checking balances remain business logic; the surrounding observation behaviors can be modeled with advice.

How the components relate to each other:

| Component | Role | Example |
| --- | --- | --- |
| **Join point** | An execution point where intervention is possible | An execution or call of the `pay()` method |
| **Pointcut** | Expression/condition selecting a set of join points | Selecting only payment operations |
| **Advice** | Behavior triggered at the selected point | Recording audit before/after payment |
| **Aspect** | Module holding a cross-cutting policy, typically containing pointcut and advice | Payment audit policy |
| **Target** | Original object or logic | Payment processor |
| **Weaving** | How the aspect is combined into the execution path | Proxy, code transformation at compile time or class-load time |

**Advice and pointcut are two distinct decisions.** Having a function named `beforeAudit` does not automatically cause it to be called on every operation. The AOP mechanism triggers it only when a join point occurs, is selected by the pointcut, and falls within the scope the technology can intercept.

## 2. Important Types of Advice

The following names represent the common conceptual AOP model. Specific capabilities and syntax depend on the execution mechanism, so do not assume every AOP engine has the exact same feature set.

| Advice type | When it runs | Observable data | Typical usage |
| --- | --- | --- | --- |
| **Before** | Before control transfers to original logic | Context, input arguments | Recording start, checking technical preconditions |
| **After returning** | After original logic completes normally | Return value, including `null` | Recording success, outcome statistics |
| **After throwing** | When original logic exits via an exception | Thrown exception | Failure audit, error statistics |
| **After / finally** | When the wrapped scope ends regardless of success/error | Termination status per mechanism contract | Resource cleanup, timing, counters |
| **Around** | Wraps the execution and decides forwarding | Inputs, result, exception, permission to proceed | Timing, caching, execution control, retry |

### Before

Before runs prior to entering the original operation. It suits behaviors like attaching a correlation ID or announcing that an operation has started. Advice may raise an error or use a mechanism to reject the operation, but how it prevents the target from running must conform to the AOP contract in use. **Do not confuse before with business rules**: checking "amount must be positive" usually belongs to domain logic, whereas checking an authenticated identity at a boundary can be a cross-cutting policy.

### After returning

After returning runs only when the operation finishes normally. Returning `null` is still a normal return; throwing an exception is not. If advice observes the return value, it must respect the return type and avoid inadvertently mutating a mutable object that the caller also uses.

### After throwing

After throwing runs along the exception path from the observed operation. This does not mean "the exception has been handled." Advice that only logs errors should rethrow/propagate the exception according to the contract. Turning a business error into a "success" response misleads the caller about execution status.

### After / finally

After/finally is meant for work that must execute on both success and failure paths, such as releasing resources or finalizing measurements. The word "finally" only applies **within the scope that was actually wrapped**: if a call does not cross the aspect/proxy boundary, advice does not run. Even with `finally`, advice code itself throwing an exception can affect the original exception.

### Around

Around holds control wrapping the execution: doing work before, **forwarding (`proceed`)**, doing work after, or deliberately deciding not to forward. An `around` advice can support policies like caching, retry, or timeout, yet requires particular care because it can alter execution count, return values, or exceptions.

## 3. What Happens at a Selected Join Point?

Suppose a pointcut selects `pay(int)` but does not select `health()`. A conceptual diagram:

~~~text
Caller
  |
  +-- health() ------------------------> Target.health()
  |                                      (does not match pointcut)
  |
  +-- pay(7) --> [Selected point]
                    |
                    v
                [Before]
                    |
                    v
              [Target.pay(7)]
                    |
            +-------+--------+
            |                |
       normal return    throws error
            |                |
            v                v
    [After returning]  [After throwing]
            |                |
            +--------+-------+
                     v
               [After/finally]
                     |
                     v
              Caller receives result
                 or exception
~~~

The diagram does not prescribe the order across all AOP technologies. When multiple aspects match together, concrete ordering must be defined via the precedence mechanism. Furthermore, a **call join point** and an **execution join point** are not necessarily the same: where a call originates and where it executes can differ.

For advice to actually trigger, four conditions must be met: the join-point kind is supported, the pointcut matches, the execution path passes through the woven/proxied location, and advice is successfully composed in the declared order.

## 4. Context and Data Observable by Advice

Depending on the AOP engine, advice can obtain the method name/signature, type info, annotations, target, caller object, arguments, return value, exception, or contextual data such as correlation ID. Around advice is typically given a forwarding operation called `proceed`.

Not all advice types see all data. **Before** cannot yet observe a result that has not been computed; **after returning** has the normal result; **after throwing** has the failure cause; **around** can control forwarding and observe the exit path.

Input values may be mutable. If advice modifies a passed list, array, or object, it can alter business behavior. For audit, tracing, and metrics, prefer **observing** and processing the minimum required data. Do not log tokens, passwords, personal data, or full payment payloads just because the join point exposes them.

## 5. Java 17+ Example: One Selected Point, Multiple Advice Timing Phases

We use a **JDK dynamic proxy** to illustrate selecting a point and wrapping calls through an interface. This is a minimal setup for learning how advice works, **not a full AOP engine**. The selector is simply `method.getName().equals("pay")`; `Proceeding` is a forwarding interface defined by the example itself.

Create file `AdviceDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class AdviceDemo {
    interface Payment {
        String pay(int amount);
        String health();
    }

    static final class PaymentCore implements Payment {
        @Override
        public String pay(int amount) {
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            System.out.println("BUSINESS pay " + amount);
            return "receipt:" + amount;
        }

        @Override
        public String health() {
            return "OK";
        }
    }

    @FunctionalInterface
    interface Proceeding {
        Object proceed() throws Throwable;
    }

    static final class AuditAdvice {
        int finishedCalls;

        Object around(Method method, Proceeding next) throws Throwable {
            System.out.println("AROUND enter");
            try {
                System.out.println("BEFORE " + method.getName());
                Object result;
                try {
                    result = next.proceed();
                } catch (Throwable failure) {
                    System.out.println("AFTER_THROWING "
                            + failure.getClass().getSimpleName());
                    throw failure;
                }
                System.out.println("AFTER_RETURNING " + result);
                return result;
            } finally {
                finishedCalls++;
                System.out.println("AFTER_FINALLY");
                System.out.println("AROUND exit");
            }
        }
    }

    static Object callTarget(Object target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static Payment withAdvice(Payment target, AuditAdvice advice) {
        return (Payment) Proxy.newProxyInstance(
                Payment.class.getClassLoader(),
                new Class<?>[] { Payment.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("pay")) {
                        return callTarget(target, method, args);
                    }
                    return advice.around(
                            method, () -> callTarget(target, method, args));
                });
    }

    public static void main(String[] args) {
        AuditAdvice advice = new AuditAdvice();
        Payment payment = withAdvice(new PaymentCore(), advice);
        System.out.println("HEALTH " + payment.health());
        System.out.println("RESULT " + payment.pay(7));
        try {
            payment.pay(0);
        } catch (IllegalArgumentException failure) {
            System.out.println("CALLER " + failure.getMessage());
        }
        System.out.println("FINALLY_COUNT " + advice.finishedCalls);
    }
}
~~~

Compile/run:

~~~bash
javac -encoding UTF-8 AdviceDemo.java
java AdviceDemo
~~~

Exact output (verified on JDK with `javac --release 17`):

~~~text
HEALTH OK
AROUND enter
BEFORE pay
BUSINESS pay 7
AFTER_RETURNING receipt:7
AFTER_FINALLY
AROUND exit
RESULT receipt:7
AROUND enter
BEFORE pay
AFTER_THROWING IllegalArgumentException
AFTER_FINALLY
AROUND exit
CALLER amount must be positive
FINALLY_COUNT 2
~~~

Interpretation:

1. `health()` does not match the pointcut, so no audit lines appear.
2. `pay(7)` matches: around enter → before → business → after returning → finally → around exit → caller receives `receipt:7`.
3. `pay(0)` matches: around enter → before → business throws `IllegalArgumentException` → after throwing → finally → around exit → caller receives the original error. There is no `AFTER_RETURNING` on the error branch.
4. `finishedCalls` equals `2` because only the two `pay()` calls went through `AuditAdvice`; `health()` was not counted.

`callTarget()` unwraps the `InvocationTargetException` produced by reflection. That way advice sees the actual exception type instead of the reflection API's wrapper. `PaymentCore` code does not need to know advice or a proxy exists: that class stays focused on business logic.

## 6. Around and `proceed`: Power Comes with Responsibility

Around does not just "run before and after." It can decide how many times the target executes. The table below clarifies the impact:

| Decision inside around | Consequence | Design condition |
| --- | --- | --- |
| Call `proceed` once | Target can run once | Preserves result, exception, and contract |
| Do not call `proceed` | Target does not run | Cache hit or intentional, permitted rejection |
| Call `proceed` multiple times | Target can execute multiple times | Bounded retry, error classification, and idempotency |
| Catch and swallow exception | Caller is unaware original operation failed | Only if API specification permits |
| Transform result or exception | Caller sees a different contract than original | Must be clearly documented and tested |

A conceptual illustration of timing around (not a standalone runnable program):

~~~java
Object measure(Proceeding next) throws Throwable {
    long started = System.nanoTime();
    try {
        return next.proceed();
    } finally {
        long nanos = System.nanoTime() - started;
        recordDuration(nanos); // Hypothetical metrics service.
    }
}
~~~

`System.nanoTime()` is suitable for measuring elapsed duration, not wall-clock time. If `recordDuration()` throws an exception in `finally`, that error can mask the original exception escaping; metrics-recording failures must have their own handling policy. Do not arbitrarily choose "swallow all errors" or "always throw metrics errors" without defining requirements.

**Retry is especially sensitive.** Calling `proceed` again can charge money twice or create two orders. Retry only when transient failures are identified, attempts are bounded, permanent errors are not retried, and duplicate-prevention safeguards exist for operations with side effects.

## 7. Multiple Advice Matching the Same Point: Execution Order

A method can simultaneously match timing, audit, and authorization advice. If they wrap in outer-to-inner order:

~~~text
Timing.enter
  Audit.enter
    Authorization.enter
      Business
    Authorization.exit
  Audit.exit
Timing.exit
~~~

On the normal path, the outer wrapper starts first and finishes after the inner wrapper. With `finally`, entered layers unwind in reverse order when an inner layer throws an error. However, **aspect ordering is not guaranteed by class name or position in a file**; define order explicitly via the AOP mechanism's precedence rules or configuration.

Ordering changes the meaning of measurements:

- Timing wrapping authorization measures total request-handling time; timing inside the authorization step excludes authorization time.
- Audit sitting after authorization may miss logging calls rejected before business logic runs. If rejections must be recorded, place audit outside or add an explicit logging path.
- If retry sits outside metrics, each attempt can generate one measurement; if metrics sits outside retry, one measurement can capture total time across attempts.
- If outer advice replaces an exception with a default value, the caller does not receive the error observed by inner advice.

Therefore, design must specify precedence policy, error paths, target execution count, and start/end conditions for each advice.

## 8. Execution Scope and Advanced Edge Cases

### 8.1. Direct Calls, Self-Invocation, and Proxies

The JDK dynamic proxy in the example only intercepts calls **through the proxy**, on the declared interface. Calling `new PaymentCore().pay(7)` directly does not run `AuditAdvice`. When the target calls another method on itself via `this`, the internal call may not pass through the proxy; this phenomenon is commonly called **self-invocation**.

Do not assume a proxy engine intercepts constructors, `private` methods, field accesses, `final` methods, or arbitrary execution points. A bytecode-level weaving approach may have a different join-point set. Supported scope must be checked against the actual mechanism applied.

### 8.2. Exceptions Originating from Advice Itself

Errors do not only come from the target. `before`, `after returning`, `after throwing`, `finally`, or the forwarding mechanism can throw exceptions themselves. In the example, `AFTER_THROWING` wraps only the `next.proceed()` call, so it represents errors from the next layer rather than treating subsequent logging failures as business errors. Define when audit infrastructure failures fail the operation, when they are reported separately, and how the root cause is preserved.

### 8.3. Asynchrony: Returning Does Not Mean Completed

A method may return a `CompletableFuture` before background work completes. `After returning` at the moment the method returns only knows a Future was received, **with no guarantee the underlying work succeeded**. To measure total duration or audit the final outcome, observe the Future's completion event using an appropriate mechanism. Tracing context may also need explicit propagation across thread boundaries.

### 8.4. Shared State and Concurrency

Advice may share one instance across many calls. The `int finishedCalls` variable in the example is a sequential illustration; if multiple threads update it concurrently, `++` is not thread-safe. For shared counters, use `AtomicLong`, `LongAdder`, or an appropriate metrics system. Never store arguments or sensitive data of the current invocation in shared fields without isolation mechanisms.

### 8.5. Cost and Observability

Advice runs at selected points; overly broad pointcuts can raise reflection cost, logging volume, metric cost, or event explosion. Measure overhead under representative load and write sufficiently specific pointcuts. A policy hidden in AOP also needs documentation: where pointcuts live, advice order, which methods are affected, and how to trace errors.

## 9. Testing Advice as an Execution Contract

| Scenario | Call path | Result to verify |
| --- | --- | --- |
| Target succeeds | `pay(7)` via proxy | Before → target → after returning → finally; return value preserved |
| Target throws error | `pay(0)` via proxy | Before → after throwing → finally; original exception intact |
| Pointcut does not match | `health()` via proxy | No audit, counter not incremented |
| Unintercepted path | `PaymentCore.pay()` directly | Does not trigger proxy advice |
| Multiple advice | Two wrappers both match | Correct order, correct business execution count |
| Advice throws error | Audit writer fails | Handled per documented policy, does not accidentally mask original error |
| Async | Target returns `CompletableFuture` | Distinguish returning Future from task completion |

Unit testing the `around()` method directly tests internal logic; it is **not enough** to prove the pointcut selects properly or that weaving/proxying applies properly. You must invoke across the real integration boundary, testing both matching and non-matching cases.

A baseline standard for observation-only advice: **return value, exception, and business execution count must remain unchanged**. If advice intentionally alters any of those three (such as caching, retry, rejection), treat that as a functional contract with dedicated tests.

## 10. Common Mistakes

1. **Confusing advice with pointcut:** advice is behavior; pointcut determines application points.
2. **Calling every reusable behavior advice:** calculation rules and business invariants still belong in domain logic.
3. **Assuming after returning runs even on error:** it runs only on normal completion.
4. **Assuming after throwing completely handles exceptions:** logging an error differs from deciding to swallow, replace, or rethrow it.
5. **Using around for everything:** if only before/after observation is needed, prefer simpler behavior with fewer intervention powers.
6. **Forgetting `proceed` or accidentally calling it multiple times:** drops or duplicates side effects.
7. **Assuming advice runs on every call path:** verify proxy, weaving, join-point kind, and self-invocation.
8. **Leaving multi-aspect order unspecified:** can miss auditing rejections or measure the wrong scope.
9. **Letting observation errors mask business errors:** design error handling inside advice.
10. **Logging sensitive data and storing per-call state in shared fields:** risks data leaks or race conditions.

## 11. Self-Check Questions

**Q1.** A pointcut only matches `pay()`. Does `health()` trigger the advice?  
**Answer:** No, if `health()` is not accepted by the selector.

**Q2.** `pay()` throws `IllegalArgumentException`. Which branches can run?  
**Answer:** `after throwing` observes the exception; `finally` within the wrapped scope still runs. `after returning` has no normal result to observe.

**Q3.** Why can around cause severe bugs?  
**Answer:** It decides whether to proceed, how many times to proceed, and what to return to the caller; if uncontrolled, it can duplicate operations or hide exceptions.

**Q4.** Once a Future has been returned, is that enough to conclude the task succeeded?  
**Answer:** Not yet. Completing the method that returns a Future differs from completing the asynchronous work inside.

**Q5.** Why is testing advice logic alone not enough?  
**Answer:** Because you must also verify join-point selection, routing through proxy/weaving, execution order, and output contracts.

## 12. Conclusion

**Advice is the behavior executed at a selected join point**, while a pointcut identifies the set of points where the policy applies. Distinguishing `before`, `after returning`, `after throwing`, `after/finally`, and `around` makes it possible to accurately predict what happens when the target succeeds, fails, or is skipped. When designing advice, specify **the selected points, observable context, execution timing, forwarding authority, ordering relative to other advice, and return/error contracts**. That way cross-cutting behavior is reusable while business logic remains clear and testable.