# Limits of Internal Calls Not Passing Through the Proxy

## 1. Nature of the Problem

In **Aspect-Oriented Programming (AOP)**, a proxy is one way to implement cross-cutting behavior: the caller invokes a method on the **proxy**, the proxy selects matching advice, and then forwards the call to the **target**. While the target is running, it may call another method of its own using `this.inner()` or an unqualified `inner()` call without an explicit receiver. Under the **delegating proxy separated from the target** model, that internal call **does not automatically go through the proxy**.

Consequences to distinguish:

- **The internal method still actually executes.**
- **The proxy handler does not receive a separate invocation for the internal method.**
- **Advice attached to proxy invocations of the internal method may not run.**
- Advice on the **outer method** can still run if the caller invoked `outer` through the proxy.

This limitation is commonly called **self-invocation bypass**. It should not be interpreted as an absolute rule for all AOP tools: a mechanism weaving directly into method-execution bytecode can observe self-calls; some forms of class proxies also dispatch differently. You must clearly determine the **proxy type**, **actual receiver**, and **join-point model**.

### Learning Objectives

After this lesson you will be able to:

1. Distinguish target, proxy, caller, join point, pointcut, advice, and handler.
2. Trace a call path through the proxy and a call path through `this`.
3. Explain why metadata/annotations or broader pointcuts do not automatically fix proxy bypass.
4. Analyze consequences for tracing, metrics, retries, caching, transaction boundaries, security, and exceptions.
5. Compare JDK interface proxies, class-based proxies, decorators, and direct weaving.
6. Choose restructuring options: coordinator, wrapped collaborator, explicit boundary, or appropriate weaving.
7. Run a Java 17 program with deterministic output proving how self-calls, direct target calls, and external calls differ.
8. Design positive/negative tests proving **the target executes** while **inner advice does not execute** on the bypass path.

This lesson considers basic and advanced AOP **in general**, without using the syntax or default behavior of any specific framework.

## 2. Proxy Mechanics Layer by Layer

Consider a simple model:

~~~text
Caller
  |
  v
Proxy.outer(arguments)
  |
  v
Handler / interceptor chain
  |
  +-- check pointcut
  +-- before advice
  +-- forward to target
  |
  v
Target.outer(arguments)
  |
  v
Handler receives return / throwable
  |
  +-- after-returning / after-throwing
  |
  v
Caller receives result / throwable
~~~

Three independent decisions jointly determine the outcome:

| Layer | Question | Consequence if unsatisfied |
| --- | --- | --- |
| **Interception path** | Does the invocation pass through the proxy object? | The handler never receives the call. |
| **Pointcut matching** | Does the invocation received by the handler match the conditions? | Specific advice may not run, even though the target runs. |
| **Runtime occurrence** | Did the code path reach that call? | There is no event to observe. |

An `@Observed` annotation on a method is merely **metadata**. If the handler never sees an invocation of that method, the annotation has no opportunity to be inspected by the handler on that call path.

### 2.1. A Target and a Proxy Can Coexist

In a JDK dynamic proxy, the caller may hold a proxy object implementing an interface, while the handler holds a reference to the target:

~~~text
proxyRef  -> handler -> targetRef
                         |
                         +-- target method body
~~~

The target is an object with its own identity. When the target's body runs, `this` is the receiver of that body: usually the very target delegated to by the handler. Therefore `this.inner()` does not automatically turn into `proxyRef.inner()`.

This also explains another bypass: if a component holds **targetRef** and calls it directly, that call does not pass through the handler. That is a direct-target bypass, not self-invocation, yet it has the same effect on proxy advice.

### 2.2. Advice on `outer` Does Not Imply Advice on `inner`

Suppose the proxy's pointcut matches both `outer` and `inner`.

~~~text
Caller -> Proxy.outer()
              |
          ADVICE before outer
              |
          Target.outer()
              |
          this.inner()  --> Target.inner()
              |             (no Proxy.inner invocation)
              |
          ADVICE after outer
              |
          Caller
~~~

The `inner` method can still perform I/O, mutate state, or throw exceptions. Yet **there is no separate before/after for `inner` from the proxy handler** on that call path. Counting handler log lines is not a faithful count of every method execution.

## 3. When Does Self-Invocation Bypass Occur?

Necessary conditions in the delegating proxy model:

1. Caller enters the proxy for `outer` (or the target body is invoked another way).
2. Execution actually reaches the **target's body**, where `this` points to the target.
3. The body calls another method on that same receiver.
4. That call is not routed through the proxy/interceptor chain.
5. Advice meant for `inner` invocations sits **at the proxy boundary**, rather than directly inside a woven `inner` body.

If one of these conditions changes, re-evaluate the outcome. For example, an engine may weave hooks at the entry of `inner` rather than only at proxy invocations.

### 3.1. Calls Without Writing `this` Can Still Be Self-Calls

~~~java
class JobService {
    void outer() {
        inner();
    }

    void inner() {
        // processing
    }
}
~~~

This is an **illustrative snippet**, not a standalone program. In a normal instance method context, `inner()` is a call on the current receiver. Omitting the word `this` does not route the call through a proxy.

### 3.2. Virtual Dispatch Is Not Proxy Dispatch

Java can dispatch a call to an overridden method in a subclass. That is **runtime polymorphism**. If the receiver is still the real target, selecting an override does not mean the handler of a separate proxy object ran.

### 3.3. Method References and Lambdas Also Have a Receiver

A callback registered with `this::inner` inside the target usually captures a reference to **the target**. Later, when the callback runs, the call still follows the captured receiver. Another caller registering `proxy::inner` will have a different call path. Call paths must be checked at the time the callback executes, not only where the method is defined.

### 3.4. Self-Calls Can Happen Many Times

An `outer` method calling `this.inner` in a loop 100 times can produce **100 executions of `inner`** yet only **1 proxy invocation of `outer`**. If instrumentation sits only on the `inner` proxy, `inner` proxy metrics can be 0 in that scenario. The issue has nothing to do with how many methods are written in source code.

## 4. A Correct Pointcut Can Still Yield No Advice

A pointcut describes **selection criteria**. A proxy describes **where interception occurs**. They are two distinct layers.

Suppose the predicate is:

~~~text
methodName == "inner"
AND methodHasAnnotation("Tracked")
~~~

That condition may hold for `inner` declared on the interface, yet when the target calls `this.inner()`, the handler receives no event on which to evaluate the predicate.

The following changes **do not fix it by themselves**:

- Widening the predicate to all methods.
- Adding the annotation onto the implementation.
- Changing `private` to `public`.
- Renaming the method to match a wildcard.
- Changing the order of advice that only runs **after** the proxy receives an event.

In particular, annotations on an interface method versus an implementation method can be looked up by reflection on two different declarations. That is a separate **metadata lookup** issue; even if metadata lookup is fixed, if the call path still bypasses, the `inner` handler still will not run.

### 4.1. Diagnostic Signs

If logs show:

~~~text
ADVICE before outer
TARGET outer
TARGET inner
ADVICE returning outer
~~~

then the conclusion holds **only with evidence from code/tests** that `inner` was called directly by the target: `inner` ran, yet `inner` advice was unseen by the handler. Do not infer “no log = method did not run,” because the logger could be disabled or the pointcut might not match.

## 5. Runnable Java 17 Example: Self-Call, Proxy-Call, External-Call

The following program uses a **JDK dynamic proxy** implementing interface `Operations`, and a target `Service` containing two methods `outer` and `inner`.

- `outer` calls `this.inner` inside the target.
- The handler logs advice for every method it receives.
- `Coordinator` is a component external to the target, holding the proxy to call `inner`.
- `inner("BAD")` throws an exception; the handler logs the error under **the method that went through the proxy**.
- The caller invokes `target.inner("DIRECT")` to demonstrate direct-target bypass.

Create **`ProxySelfCallDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ProxySelfCallDemo {
    interface Operations {
        String outer(String id);
        String inner(String id);
    }

    static final class Service implements Operations {
        @Override
        public String outer(String id) {
            System.out.println("TARGET outer " + id);
            String value = this.inner(id);
            System.out.println("TARGET outer completed " + value);
            return "OUT:" + value;
        }

        @Override
        public String inner(String id) {
            System.out.println("TARGET inner " + id);
            if ("BAD".equals(id)) {
                throw new IllegalStateException("inner failed");
            }
            return "OK:" + id;
        }
    }

    static Operations instrument(Operations target) {
        return (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                (proxy, method, args) -> {
                    System.out.println("ADVICE before " + method.getName());
                    try {
                        Object result = method.invoke(target, args);
                        System.out.println("ADVICE returning "
                                + method.getName());
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable original = wrapped.getCause();
                        System.out.println("ADVICE throwing "
                                + method.getName() + " "
                                + original.getClass().getSimpleName());
                        throw original;
                    }
                }
        );
    }

    static final class Coordinator {
        private final Operations operations;

        Coordinator(Operations operations) {
            this.operations = operations;
        }

        String executeInner(String id) {
            System.out.println("COORDINATOR invoke " + id);
            return operations.inner(id);
        }
    }

    public static void main(String[] args) {
        Service target = new Service();
        Operations proxy = instrument(target);

        System.out.println("CALLER " + proxy.outer("A"));
        System.out.println("CALLER " + proxy.inner("B"));

        Coordinator coordinator = new Coordinator(proxy);
        System.out.println("CALLER " + coordinator.executeInner("C"));

        try {
            proxy.outer("BAD");
        } catch (IllegalStateException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }

        try {
            proxy.inner("BAD");
        } catch (IllegalStateException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }

        System.out.println("CALLER " + target.inner("DIRECT"));
    }
}
~~~

Compile/run with JDK 17 or newer:

~~~bash
javac ProxySelfCallDemo.java
java ProxySelfCallDemo
~~~

**Ordered stdout:**

~~~text
ADVICE before outer
TARGET outer A
TARGET inner A
TARGET outer completed OK:A
ADVICE returning outer
CALLER OUT:OK:A
ADVICE before inner
TARGET inner B
ADVICE returning inner
CALLER OK:B
COORDINATOR invoke C
ADVICE before inner
TARGET inner C
ADVICE returning inner
CALLER OK:C
ADVICE before outer
TARGET outer BAD
TARGET inner BAD
ADVICE throwing outer IllegalStateException
CALLER caught inner failed
ADVICE before inner
TARGET inner BAD
ADVICE throwing inner IllegalStateException
CALLER caught inner failed
TARGET inner DIRECT
CALLER OK:DIRECT
~~~

### 5.1. Why Does `outer` Have Advice While Self-Called `inner` Does Not?

The call `proxy.outer("A")` enters the handler, printing `ADVICE before outer`. The handler calls `method.invoke(target, args)`, running `Service.outer`'s body on the target receiver. Inside the body, `this.inner("A")` is another call that **never reaches the handler**. The target prints `TARGET inner A`, finishes `outer`, and then the handler prints `ADVICE returning outer`.

If `inner` had not run, `TARGET inner A` would not appear and `outer`'s result could not be produced as coded. The lesson is to distinguish **execution** from **interception**.

### 5.2. Why Does `proxy.inner` Differ From `target.inner`?

`proxy.inner("B")` calls handler → target.inner, producing `ADVICE before inner` and `ADVICE returning inner`. `target.inner("DIRECT")` calls the body directly without passing through the handler. **One implementation method**, yet two call paths with different interception.

### 5.3. `Coordinator` Illustrates a Clear External Boundary

`Coordinator` receives an `Operations` whose actual object is the proxy. When it invokes `operations.inner("C")`, the invocation goes through the handler. The target does not need to know it is proxied.

If the coordinator were mistakenly given `target` instead of `proxy`, advice would still be bypassed. Therefore structural solutions must be accompanied by accurate **wiring/ownership**.

### 5.4. Exceptions From `inner` Through `outer` Are Labeled `outer`

`proxy.outer("BAD")` calls `target.outer`; `inner` throws `IllegalStateException`, and the exception escapes through `outer`. `Method.invoke` on `outer` wraps the exception in `InvocationTargetException`. The handler unwraps `getCause()`, logs **`ADVICE throwing outer IllegalStateException`**, and rethrows the cause. The handler has no separate `inner` event, so no `ADVICE throwing inner` appears on this path.

`proxy.inner("BAD")` makes a proxy invocation for `inner`, so the handler logs **`ADVICE throwing inner IllegalStateException`**.

### 5.5. What Does This Example NOT Prove?

- Not all class-based proxies dispatch the same way.
- It does not prove bytecode of `inner` was woven.
- It does not intercept private methods, constructors, static methods, or field accesses.
- It does not prove every caller is forced to hold the proxy.
- It does not define pointcut DSLs across engines.
- It does not implement real transactions/caching/retries; it only simulates an observing interceptor.

## 6. Impact on Logging and Tracing

With proxy-boundary tracing, an `outer` call through the proxy creates a span/metric for `outer`. Internal calls to `inner` do not automatically create separate spans.

For example, a workflow sending 20 items:

~~~text
proxy.processBatch()
  -> target.processBatch()
       -> this.processOne(item1)
       -> this.processOne(item2)
       ...
       -> this.processOne(item20)
~~~

Advice on `processBatch` can record **one operation**, while proxy advice for `processOne` is not invoked for the 20 internal calls. If the goal is measuring total batch duration, this may be the **right granularity**. If per-item timing is needed, a hook at each guaranteed item boundary is required—such as a separate collaborator or explicit instrumentation.

**Do not inflate span counts just to “have logs.”** A trace collector may need sampling/cardinality limits and must avoid logging raw arguments, results, or sensitive data.

## 7. Impact on Caching

If proxy advice on `inner` implements caching:

~~~text
Proxy.inner(key)
  -> if cache hit: return cached value, skip target
  -> if miss: call target.inner(key), possibly store result
~~~

then a self-call `this.inner(key)` inside the target will **skip that proxy's lookup and store**. The target may repeat I/O, causing performance differences and consistency discrepancies depending on state.

Before extracting a method into a proxied collaborator, determine:

- Is `inner` a pure read operation or does it have side effects?
- Does the cache key include every factor affecting the result?
- Are there multiple tenants/users, versions, locales, or data permissions?
- Should internal calls **actually** use the cache or intentionally take an uncached path?
- Could an architectural change introduce recursion because a cache loader calls back into the proxy?

If caching is critical for correctness or mandatory performance, make the cache boundary explicit/guaranteed rather than assuming an annotation applies on all paths.

## 8. Impact on Retries

Retry advice around `inner` invoked through the proxy can retry when the method throws an eligible error. Yet when `outer` calls `this.inner()`, that standalone retry advice may not run.

An unthinking “fix” is placing retry on `outer`. That can change the retry unit from **one inner operation** to **the entire outer workflow**.

For example:
- `outer` has already persisted partial data when the third `inner` fails.
- Retrying `outer` re-runs the two steps that already succeeded.
- If the task is not idempotent, data or side effects can be duplicated.

A proper solution must define **attempt boundaries, idempotency, total timeout, backoff, and error classification**. Self-invocation bypass is a signal to revisit retry design, not a reason to automatically move an annotation onto `outer`.

## 9. Impact on Transactions

This case must be stated carefully. If `outer` is already running inside a transaction context, a self-called `inner` **may still participate in the existing transaction** even though advice opening a separate boundary for `inner` does not run.

Do not conclude:

> “Self-invocation always causes inner to run outside a transaction.”

A more accurate statement:

> “If `inner`'s own transaction policy is installed via proxy invocation and `inner` is called directly on the target, **the interceptor specific to `inner` is not triggered on that path**.”

This matters when `inner` is expected to:
- Open a new unit of work.
- Have its own timeout/isolation or propagation.
- Commit/roll back at a boundary distinct from `outer`.
- Record separate transaction metrics.
- Clean up resources scoped to `inner`.

Even so, real transactions also depend on the storage mechanism, active context, and propagation rules. When refactoring, test **commit/rollback semantics**, not merely counts of invoked advice.

## 10. Impact on Errors and Cleanup

Suppose `inner` throws an error:

~~~text
target.outer()
    -> this.inner()
        -> throw X
    -> X escapes outer
~~~

If `outer` is running inside a proxy invocation, `outer`'s after-throwing/around advice can receive X as **the exception of the `outer` call**. That does not mean advice for `inner` ran.

If `outer` catches X itself and returns a fallback:

~~~text
target.outer():
    try:
        return this.inner()
    catch X:
        return fallback
~~~

`outer` returns normally. `outer`'s after-returning advice can run; `outer`'s after-throwing will not see X since it was caught. If cleanup/metrics must record every `inner` failure, place them in a reliable scope rather than depending on a bypassed `inner` proxy.

For resources such as locks, streams, or transaction handles, do not rely on proxy advice as the **sole release mechanism** when direct call paths exist. The resource owner needs proper lifecycle management and `try/finally` per contract.

## 11. Security and Mandatory Invariants

An interceptor checking access permissions before calling a method can be useful at an API boundary. However, if the target is called via a bypass path, the check may not occur.

Therefore do not treat **proxy advice as the sole proof** that all data-access paths are protected. Instead:

1. Choose a **trusted boundary** through which every request must pass.
2. Enforce invariants at the necessary domain/service/data boundaries.
3. Determine whether target objects can be accessed directly.
4. Test both external calls and internal calls.
5. Enforce logging/audit policies that avoid leaking secrets from arguments.
6. If a policy requires strict enforcement, design so no bypass path can corrupt state.

Solving self-invocation by trying to obtain a proxy reference from inside the target may let a specific advice run, yet **does not replace a threat model** and does not prove all entry points are protected.

## 12. Structural Options to Avoid Bypass

### 12.1. Keep Policy on `outer` When Only an Overall Boundary Is Needed

If the goal is solely recording a single trace of the whole workflow, advice on `outer` may suffice. There is no need to force an internal helper into an independent service merely to get more log lines.

Pros: fewer layers, less dispatch, readable business contracts. Trade-off: no separate per-`inner` metrics/advice during self-calls.

### 12.2. Extract `inner` Into a Wrapped Collaborator

~~~text
Caller -> WorkflowService
             |
             +--> ProxiedItemWriter -> ItemWriterTarget.writeOne()
~~~

Now the workflow invokes the method through an **independent dependency** injected as a proxy. Pros:

- Orchestration and operation responsibilities are separated.
- Callers get a clear policy boundary.
- Mocks/spies and integration tests are easy to assert.
- The target is not forced to know about its own proxy.

Risk: if elsewhere code still holds the original `ItemWriterTarget`, bypass still occurs. Splitting classes must be paired with construction/wiring rules.

### 12.3. Use an External Coordinator

As in the Java example: the coordinator receives `Operations proxy` and calls `inner`, so `inner` advice is triggered. This fits when workflow orchestration is independent of the operation itself.

Do not apply a coordinator to every private helper; split only when logic boundaries and policies warrant it.

### 12.4. Use an Explicit Decorator or Boundary Interceptor

A decorator implements the same interface and forwards to the target. It makes explicit that callers must use the wrapper. However, a decorator **can also be bypassed** if callers hold the original target, and self-calls inside the target do not automatically loop back to the decorator.

How the object graph and reference ownership are organized matters more than the label “proxy” or “decorator.”

### 12.5. Use Direct Method-Execution Weaving When Truly Needed

If the requirement is “observe every execution of `inner` regardless of caller,” a source/bytecode/load-time transformation mechanism capable of weaving hooks into method bodies may fit better.

Yet verify:
- Which method-execution join points does the engine support?
- Is the class actually within the woven scope?
- Do classloaders/artifacts contain the transformed code?
- Is the point excluded by pointcuts or visibility/bytecode constraints?
- Are there conflicts between multiple transformers or recursion inside loggers?
- Do tests verify direct calls and self-calls behave as intended?

Do not claim weaving automatically captures every point merely because it is more powerful than JDK interface proxies.

### 12.6. Self-Referencing Proxy Inside the Target: A Costly Option

A target can be designed to receive a proxy reference to itself, then call `proxy.inner()` instead of `this.inner()`. However, this can introduce:
- Circular initialization dependencies.
- Unready proxies or proxies bound to the wrong target.
- Coupling business code to AOP infrastructure.
- Issues with multiple instances or differing proxy scopes.
- Hard-to-trace reentrancy, recursion, and lifecycle behavior.
- Tests needing to construct more complex object graphs.

Thus treat this as an **option requiring careful evaluation**, not a default trick. An explicit orchestrator/collaborator is usually easier to explain and maintain.

## 13. Comparing Proxy Styles and Weaving

| Mechanism | Receiver / Interception Path | Do internal calls automatically get separate advice? |
| --- | --- | --- |
| **Delegating JDK interface proxy** | Proxy receives interface invocation; handler calls separate target. | **No** when target directly calls `this.inner()`. |
| **Explicit decorator** | Wrapper forwards to target. | **No** if target calls itself outside the wrapper. |
| **Class proxy / subclass proxy** | May override/dispatch by implementation. | **Depends on engine, method kind, and how receiver is used**; must be tested. |
| **Source/bytecode execution-hook weaving** | Hook can be woven at method execution. | **Possibly**, if the method is woven and pointcut matches. |
| **Call-site weaving** | Hook woven at method call sites. | **Possibly**, if internal call sites fall within processed scope. |
| **Runtime instrumentation** | Depends on transformer and hooks it emits. | Cannot generalize; inspect actual hooks. |

The table does not rank tools. If only a public service boundary is needed, a proxy can be sufficient and simple. If applying to **all method executions** is required, choose a fitting model and accept configuration/QA costs.

### 13.1. Private, Final, Static, and Constructors Are Distinct Cases

**Private:** JDK interface proxies do not directly intercept private target methods because they are not public interface invocations through the proxy. Bytecode weaving can have different capabilities.

**Final:** Subclass/override-based proxies can be blocked by final classes/final methods; a delegating interface proxy can still intercept the interface call and delegate to a final implementation. Do not state a rule that “final always forbids AOP.”

**Static:** Static methods are not dispatched through an interface proxy instance like instance methods. Observing them requires a different hook.

**Constructor:** Target constructors usually run before a separate proxy is created to wrap the target. JDK interface proxies do not automatically intercept target constructor execution.

**Default interface methods:** When called through a proxy, the handler may receive the default method invocation; how it proceeds to the default body and how calls from within it are dispatched must be tested per specific Java API/tool rather than applying the separate-target diagram blindly.

## 14. Self-Invocation in Async and Callbacks

An outer method may schedule work:

~~~java
Runnable task = this::innerTask;
executor.execute(task);
~~~

This is **non-standalone illustrative code**: it assumes `innerTask` and `executor` exist. The method reference captures **target `this`**, so when the task executes on a worker thread, it still does not turn into a proxy invocation.

If a callback elsewhere captures `proxy::innerTask`, the call path can go through the proxy. Yet keep in mind:

- The task may run **after `outer` has returned**.
- Around advice on `outer` measuring until method return may not cover the whole task.
- Caller `ThreadLocal` values do not automatically propagate across worker threads.
- Callbacks can retain large request/target objects too long if captured.
- Task exceptions may surface in a `CompletionStage` instead of being thrown synchronously.
- Future cancellation/timeout does not prove a remote operation stopped.

These are **two independent dimensions**: interception boundary (proxy vs. target) and time boundary (method return vs. task completion). Both must be addressed for end-to-end monitoring.

## 15. Designing Tests That Accurately Prove Bypass

### 15.1. Call-Path Matrix

| Case | Call Path | Does `Target.inner` run? | Does `inner` proxy advice run? |
| --- | --- | --- | --- |
| A | Caller → proxy.inner | Yes if handler proceeds. | Yes if pointcut matches. |
| B | Caller → proxy.outer → target.this.inner | Yes if outer calls it. | No in the delegating proxy demo. |
| C | Caller → target.inner | Yes. | No. |
| D | Coordinator(proxy) → proxy.inner | Yes. | Yes if pointcut matches. |
| E | proxy.outer without outer calling inner | No. | No. |
| F | proxy.outer where before advice throws | May not have run. | No if inner was never called. |
| G | proxy.inner where pointcut does not match | May run. | No specific advice. |
| H | proxy.inner served as hit by cache advice | Target may not run. | Cache advice may have run. |

The table describes a separate-target proxy mechanism like the demo. For another engine, rewrite the matrix based on actual receivers/call paths.

### 15.2. Counters in Both Target and Handler

Do not assert only log line counts. In tests, use three counters:

~~~text
outerAdviceInvocations
innerAdviceInvocations
innerTargetExecutions
~~~

After one `proxy.outer()` that calls `inner` once, demo expectations are:
- `outerAdviceInvocations = 1`
- `innerAdviceInvocations = 0`
- `innerTargetExecutions = 1`

Then calling `proxy.inner()` once with a matching pointcut yields:
- `innerAdviceInvocations = 1`
- `innerTargetExecutions = 2`

Target counters distinguish **“advice did not run”** from **“body did not run.”** If retries, recursion, or loops exist, adjust expected counts accordingly.

### 15.3. Error and Fallback Cases

Test both branches:
1. `inner` throws an error escaping through `outer`: `outer`'s throwing advice may run, `inner` advice still does not.
2. `outer` catches it and returns a fallback: `outer`'s returning advice may run, `inner` advice still does not.

Testing only the success path can miss discrepancies in error metrics or transactions.

### 15.4. Annotation Cases

When pointcuts select by annotation, verify whether the annotation is on the **interface method** or **implementation method**, what retention is set, and where the matcher reads metadata. This is tested separately from proxy/self-call paths.

### 15.5. Non-Proxy Weaving Cases

If production uses class-based proxies or bytecode weaving, write integration tests with the **exact engine, loader, artifact, and configuration**; do not use JDK proxy demo results to claim another product behaves the same.

### 15.6. Concurrency Cases

If advice stores `lastMethod`, `lastArgs`, or `startTime` in a shared field, concurrent callers can overwrite each other and create observation bugs unrelated to self-invocation. Scope state locally per invocation, avoid retaining full args/targets longer than needed, and clean up context properly on error paths.

## 16. Diagnostic Procedure When Advice Is Missing in Production

1. **Confirm the symptom:** which log/metric is missing? Did the target action happen?
2. **Confirm the object:** is the caller holding a proxy or the target? Do not rely only on interface names.
3. **Trace the receiver:** with what `this` is the body running? Are there `this.inner`, `this::inner` callbacks, or direct target references?
4. **Confirm the pointcut:** does the actual method match the matcher, including annotations/overloads/overrides?
5. **Check class scope:** was a proxy created for that object; in weaving, was the class transformed?
6. **Check caller paths:** do direct targets, self-calls, injected collaborators, and async callbacks go through the wrapper?
7. **Check exceptions:** did `inner` throw outward or did `outer` catch into a fallback? Which advice should see the error?
8. **Choose the minimal fix:** adjust wiring, extract collaborator, change policy boundary, or adopt needed weaving.
9. **Verify backward compatibility:** did retry counts, transaction context, log volume, privacy, or latency change unintentionally?
10. **Record evidence:** positive/negative tests, target/advice counters, and before/after call-path diagrams.

### 16.1. Missing Advice Does Not Imply a Single Root Cause

Missing advice can also stem from:
- The method was never called.
- The pointcut did not match.
- The handler was disabled.
- The caller mistakenly received the target.
- Interface vs. implementation metadata differed in location.
- The method is not on the JDK proxy's interface.
- The class/loader fell outside weaving scope.
- The logging sink failed or sampling dropped events.
- An exception from earlier advice blocked the target before running.

Distinguish causes with evidence rather than flipping every configuration flag hoping logs appear.

## 17. Common Misconceptions

**“Having `@Observed` means every execution runs advice.”** No: metadata does not create interception by itself.

**“Public methods are definitely proxied when called from the same class.”** Not with a delegating proxy separate from the target.

**“Widening the pointcut to all methods fixes self-call bypass.”** Not if the event never enters the handler.

**“No `ADVICE inner` means `inner` did not run.”** False; the body may have run on the target.

**“If `outer` has advice, `inner` has advice because they are in the same class.”** No; each invocation must cross the corresponding boundary.

**“No transaction interceptor on `inner` means it always runs outside a transaction.”** No; it may run inside the transaction already opened by `outer`.

**“Class proxies and JDK dynamic proxies always behave identically on self-invocation.”** No; dispatch and object models can differ.

**“Weaving always intercepts every method.”** No; join-point model, pointcuts, scope, classloaders, and binaries all matter.

**“Just injecting the proxy into a field of the target itself solves it.”** Can introduce circular dependencies and tight coupling; not necessarily good design.

**“Decorators cannot be bypassed because they are explicit.”** The target can still call itself internally; callers may still hold the original target.

**“Reordering advice fixes a handler not being called.”** No; ordering only affects advice inside a chain that actually received the invocation.

**“Moving retry from `inner` to `outer` is equivalent.”** No; retry scope changes, risking repeated side effects.

**“Proxy advice guarantees all security checks.”** Only on guaranteed entry paths; domain invariants need trusted enforcement.

## 18. Applied Questions

**Question 1.** Caller calls `proxy.outer()`, `target.outer` calls `this.inner()`; the pointcut matches both. Which methods does the handler receive on that path?

**Answer:** The delegating proxy's handler receives the `outer` invocation; it does not receive a separate `inner` invocation.

**Question 2.** Why is printing `TARGET inner` without printing `ADVICE before inner` not a contradiction?

**Answer:** The target body ran; the proxy handler did not receive the internal call.

**Question 3.** Does making `inner` public and adding an annotation fix the bypass?

**Answer:** It does not by itself change the receiver or call path. Calls must be routed to the proxy or a different hook mechanism used.

**Question 4.** `outer` catches `IOException` from `inner` and returns `"fallback"`. Does `outer`'s after-throwing advice run for that `IOException`?

**Answer:** Not if `outer` completes normally with the fallback; the exception does not escape the `outer` invocation.

**Question 5.** `inner` needs an independent retry policy. Why can moving retry up to `outer` be dangerous?

**Answer:** Retrying all of `outer` can repeat side effects that already succeeded before `inner`. Attempt and idempotency boundaries must be established.

**Question 6.** A `Coordinator` outside the target receives `Operations proxy` and calls `inner()`. Does the handler receive it?

**Answer:** Yes if the caller uses the real proxy and the method passes through the interceptor path; the pointcut then decides specific advice.

**Question 7.** If the target is already inside `outer`'s transaction context and a self-called `inner` bypasses a separate interceptor, which conclusion is right?

**Answer:** You cannot claim `inner` ran outside a transaction; you can only say `inner`'s own interceptor did not run on that path.

**Question 8.** Why can an engine weaving directly into `inner` execution still observe self-calls?

**Answer:** Because `inner` execution still occurs, and hooks can be placed at `inner`'s entry/body rather than requiring callers to go through a proxy.

**Question 9.** Target registers a callback via `this::inner`, invoked after `outer` returns. Which two boundaries must be examined?

**Answer:** Whether the receiver/call path bypasses the proxy; and whether task completion occurs after method return.

**Question 10.** To prove a self-invocation bypass bug in a test, what two things must be demonstrated?

**Answer:** `Target.inner` actually ran and `inner`'s handler/advice did not receive the corresponding invocation, while ruling out pointcut/logging misconfiguration.

## Conclusion

**Internal calls not passing through the proxy** are an issue of **receiver and interception path**, not merely pointcut conditions. In the delegating proxy model, when a caller invokes `proxy.outer()`, `outer` advice can run; yet `target.outer` calling `this.inner()` on the target executes `inner` without creating a proxy invocation for `inner`.

The right fix depends on requirements: sometimes overall advice on `outer` is enough; sometimes `inner` should be extracted into a proxied collaborator or called via an external coordinator through the proxy; sometimes direct method-execution weaving is needed. For transactions, retries, caching, and security, distinguish policies at the **outer boundary** from policies specific to the **inner boundary** to avoid unintended semantic changes. Prove behavior using **call paths, counters, and negative tests**, not just annotations or the absence of logs.
