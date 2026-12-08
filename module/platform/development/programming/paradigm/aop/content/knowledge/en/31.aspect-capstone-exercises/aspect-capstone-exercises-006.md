# Designing Two Ordered Aspects and Verifying Execution Chains

## Capstone exercise objectives

When a join point matches multiple aspects in **Aspect-Oriented Programming (AOP)**, **advice execution order determines observable behavior order**. Two aspects that are individually correct can still produce different logs, metrics, or semantics when combined. In particular, with **around advice**, entry and exit form a **nested structure**: the outer advice runs its “before” part first yet runs its “after” part last.

In this lesson, you will design **two aspects with distinct responsibilities**, specify wrapping order, manually calculate the expected event sequence, run a Java 17+ program to verify both success and failure paths, and then reverse the order to observe the difference. This is a hands-on exercise with a worked solution and self-check criteria, not just a double-logging snippet.

Upon completion, you should be able to:

1. Distinguish **aspect**, **join point**, **pointcut**, **before/after/around advice**, and **weaving**.
2. Predict the `before → proceed → afterReturning/afterThrowing → finally` sequence when two advice wrap one another.
3. Design two aspects with separated duties, no duplicate recording, and unchanged original return values/exceptions.
4. State application order via an explicit policy rather than relying on accidental classpath, reflection, or initialization order.
5. Write checks verifying event ordering, including reversed ordering and business exceptions.
6. Extend testing to overlapping pointcuts, nested calls, async flows, multiple threads, and failures inside advice itself.

**Scope:** general foundational and advanced AOP knowledge. There is no single ordering syntax shared by all AOP tools; the program below uses JDK dynamic proxies to **accurately simulate nesting two around advice in a specified order**, illustrating ordering principles without tying you to a specific AOP library.

## 1. Reviewing the exact concepts needed

| Concept | Role in this exercise |
| --- | --- |
| **Aspect** | Component encapsulating one cross-cutting responsibility, such as tracing or auditing |
| **Join point** | Interceptable point, here calls to `Service.execute(...)` through a proxy |
| **Pointcut** | Condition determining which join points receive advice |
| **Advice** | Additional behavior at a join point, running before, after, or around |
| **Around advice** | Wraps the target operation; can continue (`proceed`), inspect results, and handle errors |
| **Weaving / interception** | Mechanism attaching advice to execution: bytecode transformation or proxy interception, depending on technology |
| **Precedence / order** | Rule determining which aspect is outer and which is inner when multiple aspects share a join point |

Note: **aspect registration order, advice execution order, join point order, and record arrival order at an asynchronous sink are distinct issues**. This example verifies **execution order within a synchronous call** by appending events to a list on the same thread. It makes no claim that logs passing through an async queue arrive at storage in that exact order.

Across AOP mechanisms, advice precedence may be configured via annotations, precedence declarations, wrapper order, or weaving rules. Never assume “the aspect written first in a file runs first”. Learn your specific mechanism and verify it on a real program.

## 2. Problem statement: two aspects, one business method

Suppose there is a business interface:

```java
// Problem interface.
interface Service {
    String execute(String input);
}
```

Business behavior:

- When input is not `"fail"`: returns `"ok:" + input`.
- When input equals `"fail"`: throws `IllegalStateException("rejected")`.
- Business logic itself records only one “executing” trace and adds one return or throw trace.

Design:

**Aspect 1 — TraceAspect**

- Before entering the next layer: add `Trace.before`.
- When the next layer completes normally: add `Trace.afterReturning`.
- When the next layer throws an exception: add `Trace.afterThrowing:<ExceptionType>`.
- On every exit path: add `Trace.finally`.
- Never alter business results or swallow exceptions.

**Aspect 2 — AuditAspect**

- Before entering the next layer: add `Audit.before`.
- When the next layer completes normally: add `Audit.afterReturning`.
- When the next layer throws an exception: add `Audit.afterThrowing:<ExceptionType>`.
- On every exit path: add `Audit.finally`.
- Never arbitrarily alter results/exceptions, and never log sensitive arguments.

In real practice, tracing typically ties to correlation/spans while auditing produces structured events on actions/outcomes. To keep focus on **execution order**, this demo records short, easily compared event strings. Both aspects may share similar skeleton code because both act as around advice; **their purpose, data policies, and reliability guarantees remain distinct** in real deployments.

### Verification requirements

Execute at least four scenarios:

1. **Trace outer, Audit inner — success.**
2. **Trace outer, Audit inner — business throws exception.**
3. **Audit outer, Trace inner — success.**
4. **Audit outer, Trace inner — business throws exception.**

For each scenario, capture the event sequence in an ordered list, compare against the expected list, and print `CHECK=PASS` only if **every element, its order, and its count match exactly**. If mismatched, the program must report a verification failure.

## 3. Analysis before coding: the nesting rule

Call the two aspects A and B. If **A is the outer layer**, **B is the inner layer**, and J is the business join point, synchronous flow takes the shape:

```text
Caller
  |
  v
A.before
  |
  v
B.before
  |
  v
J: business execution
  |
  v
B.afterReturning / B.afterThrowing
  |
  v
B.finally
  |
  v
A.afterReturning / A.afterThrowing
  |
  v
A.finally
  |
  v
Caller receives result / exception
```

`afterReturning` and `afterThrowing` are mutually exclusive for **each advice within one execution** under the demo's contract: normal return takes the returning branch, failure takes the throwing branch. `finally` runs in both cases. This does not imply every AOP framework defines separate named advice with identical precedence rules; it reflects the semantics of the two `try/catch/finally` blocks used here.

A more exact view of one around advice:

```java
// Pseudocode: proceed() represents calling the next layer.
Object around() throws Throwable {
    events.add("A.before");
    try {
        Object result = proceed();
        events.add("A.afterReturning");
        return result;
    } catch (Throwable error) {
        events.add("A.afterThrowing");
        throw error;
    } finally {
        events.add("A.finally");
    }
}
```

Pay attention: `A.afterReturning` runs **after the entire inner layer has returned normally**. Because B uses `finally`, `B.finally` must execute before A sees the inner layer finish. Conversely, if J throws, B handles or rethrows first; A sees the error only if B propagates it.

### 3.1. A quick mental check

Suppose A wraps B and J returns normally:

```text
A.before
B.before
J
B.afterReturning
B.finally
A.afterReturning
A.finally
```

If A and B are swapped:

```text
B.before
A.before
J
A.afterReturning
A.finally
B.afterReturning
B.finally
```

Before and after event order **reverses in a nested manner**, rather than all `before` hooks running in one order followed by all `after` hooks running in that same direction. This is the core idea to grasp before writing code.

### 3.2. How can errors alter the sequence?

If J throws `IllegalStateException`, with A outside B:

```text
A.before
B.before
J.execute
J.throw
B.afterThrowing:IllegalStateException
B.finally
A.afterThrowing:IllegalStateException
A.finally
```

Yet if B **catches the error and returns a fallback**, A runs `afterReturning` because **from A's perspective, layer B returned normally**. That is why you cannot deduce the sequence solely from “business threw an error” without knowing each advice's behavior.

In the main solution, both aspects rethrow errors untouched, making the sequence clean to verify.

## 4. Design before implementation

Each aspect in the demo is a **wrapper** around an object implementing the same interface. A wrapper invokes the next layer and appends events based on outcome; the innermost layer is the business object.

When configured as **Trace outer, Audit inner**:

```text
Client
  |
  +--> TraceProxy
         |
         +--> AuditProxy
                |
                +--> BusinessService
```

Construction snippet:

```java
// Illustrative code; functions are defined in the full program.
Service traceOutsideAudit = trace(audit(business, events), events);
```

Read from inside out: `audit(business, events)` builds an Audit proxy wrapping `business`; then `trace(...)` builds a Trace proxy wrapping the Audit proxy. **The outermost wrapper is applied last**.

Reversed configuration:

```java
Service auditOutsideTrace = audit(trace(business, events), events);
```

In an AOP framework configured declaratively, the equivalent step is declaring **explicit precedence** between the two aspects rather than manually nesting wrapper calls. Proxy wrapping in this example makes ordering visible and easy to verify.

### Invariants to preserve

- Each call to the target business logic executes **exactly once**, unless a retry requirement is explicitly designed (no retries here).
- Each aspect's `before` runs once per interception.
- If the next layer completes normally: only `afterReturning` runs.
- If the next layer throws: only `afterThrowing` runs, rethrowing the original error.
- `finally` always runs after its corresponding return or throw branch.
- Avoid overly verbose event recording that skews timing or relies on async state.
- The sequence ends with the caller observing a result or exception consistent with business logic.

## 5. Java 17+ solution: two aspects with explicit ordering

Use JDK dynamic proxies to model two around advice. The entire program fits in one file with no external libraries.

Create **`AspectOrderExercise.java`** with the complete contents below:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class AspectOrderExercise {

    public interface Service {
        String execute(String input);
    }

    static final class BusinessService implements Service {
        private final List<String> events;

        BusinessService(List<String> events) {
            this.events = events;
        }

        @Override
        public String execute(String input) {
            events.add("Business.execute");

            if ("fail".equals(input)) {
                events.add("Business.throw");
                throw new IllegalStateException("rejected");
            }

            events.add("Business.return");
            return "ok:" + input;
        }
    }

    // Call the next layer, unwrapping reflection wrapper on error.
    private static Object callNext(
            Service next, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(next, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static final class TraceAspect implements InvocationHandler {
        private final Service next;
        private final List<String> events;

        TraceAspect(Service next, List<String> events) {
            this.next = next;
            this.events = events;
        }

        @Override
        public Object invoke(
                Object proxy, Method method, Object[] args) throws Throwable {
            events.add("Trace.before");

            try {
                Object result = callNext(next, method, args);
                events.add("Trace.afterReturning");
                return result;
            } catch (Throwable error) {
                events.add("Trace.afterThrowing:"
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                events.add("Trace.finally");
            }
        }
    }

    static final class AuditAspect implements InvocationHandler {
        private final Service next;
        private final List<String> events;

        AuditAspect(Service next, List<String> events) {
            this.next = next;
            this.events = events;
        }

        @Override
        public Object invoke(
                Object proxy, Method method, Object[] args) throws Throwable {
            events.add("Audit.before");

            try {
                Object result = callNext(next, method, args);
                events.add("Audit.afterReturning");
                return result;
            } catch (Throwable error) {
                events.add("Audit.afterThrowing:"
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                events.add("Audit.finally");
            }
        }
    }

    private static Service wrap(
            InvocationHandler advice) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] {Service.class},
                advice
        );
    }

    private static Service trace(
            Service next, List<String> events) {
        return wrap(new TraceAspect(next, events));
    }

    private static Service audit(
            Service next, List<String> events) {
        return wrap(new AuditAspect(next, events));
    }

    private static void verify(
            String label,
            Service service,
            String input,
            List<String> events,
            List<String> expected) {

        events.clear();
        System.out.println("== " + label + " ==");

        String outcome;
        try {
            outcome = "result=" + service.execute(input);
        } catch (IllegalStateException error) {
            outcome = "error="
                    + error.getClass().getSimpleName()
                    + ":" + error.getMessage();
        }

        for (String event : events) {
            System.out.println(event);
        }
        System.out.println(outcome);

        if (!events.equals(expected)) {
            throw new AssertionError(
                    "Expected: " + expected + ", actual: " + events);
        }
        System.out.println("CHECK=PASS");
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        Service business = new BusinessService(events);

        // Trace is outer layer, Audit is inner layer.
        Service traceOutsideAudit =
                trace(audit(business, events), events);

        verify(
                "trace > audit, success",
                traceOutsideAudit, "good", events,
                List.of(
                        "Trace.before",
                        "Audit.before",
                        "Business.execute",
                        "Business.return",
                        "Audit.afterReturning",
                        "Audit.finally",
                        "Trace.afterReturning",
                        "Trace.finally"
                )
        );

        verify(
                "trace > audit, failure",
                traceOutsideAudit, "fail", events,
                List.of(
                        "Trace.before",
                        "Audit.before",
                        "Business.execute",
                        "Business.throw",
                        "Audit.afterThrowing:IllegalStateException",
                        "Audit.finally",
                        "Trace.afterThrowing:IllegalStateException",
                        "Trace.finally"
                )
        );

        // Reverse order: Audit is outer layer, Trace is inner layer.
        Service auditOutsideTrace =
                audit(trace(business, events), events);

        verify(
                "audit > trace, success",
                auditOutsideTrace, "good", events,
                List.of(
                        "Audit.before",
                        "Trace.before",
                        "Business.execute",
                        "Business.return",
                        "Trace.afterReturning",
                        "Trace.finally",
                        "Audit.afterReturning",
                        "Audit.finally"
                )
        );

        verify(
                "audit > trace, failure",
                auditOutsideTrace, "fail", events,
                List.of(
                        "Audit.before",
                        "Trace.before",
                        "Business.execute",
                        "Business.throw",
                        "Trace.afterThrowing:IllegalStateException",
                        "Trace.finally",
                        "Audit.afterThrowing:IllegalStateException",
                        "Audit.finally"
                )
        );
    }
}
```

### 5.1. Compiling and running

With JDK 17 or later, in the file's directory:

```bash
javac AspectOrderExercise.java
java AspectOrderExercise
```

Expected output:

```text
== trace > audit, success ==
Trace.before
Audit.before
Business.execute
Business.return
Audit.afterReturning
Audit.finally
Trace.afterReturning
Trace.finally
result=ok:good
CHECK=PASS
== trace > audit, failure ==
Trace.before
Audit.before
Business.execute
Business.throw
Audit.afterThrowing:IllegalStateException
Audit.finally
Trace.afterThrowing:IllegalStateException
Trace.finally
error=IllegalStateException:rejected
CHECK=PASS
== audit > trace, success ==
Audit.before
Trace.before
Business.execute
Business.return
Trace.afterReturning
Trace.finally
Audit.afterReturning
Audit.finally
result=ok:good
CHECK=PASS
== audit > trace, failure ==
Audit.before
Trace.before
Business.execute
Business.throw
Trace.afterThrowing:IllegalStateException
Trace.finally
Audit.afterThrowing:IllegalStateException
Audit.finally
error=IllegalStateException:rejected
CHECK=PASS
```

The demo uses a plain `ArrayList` because each scenario runs **sequentially on a single thread**, without sharing the list across concurrent writers. When applying event collection in a concurrent program, attach events per invocation or use a collector with explicit synchronization contracts; never merely swap `ArrayList` for a shared synchronized list and expect events from different requests to form a useful linear sequence.

### 5.2. Why use reflection and unwrap exceptions?

`Proxy.newProxyInstance(...)` creates an object implementing `Service`; calling a method on the proxy dispatches to `InvocationHandler.invoke(...)`, which receives `Method` and the argument array and explicitly forwards to the next layer. With `method.invoke(next, args)`, exceptions thrown by the target method are wrapped in `InvocationTargetException`.

`callNext(...)` extracts `wrapper.getCause()` so both aspects observe **the real business exception**, rather than a reflection wrapper unrelated to business semantics. In the demo, `Service.execute` throws `IllegalStateException` (unchecked), making the behavior straightforward.

With methods declaring checked exceptions or AOP APIs having different error rules, exception forwarding must honor the contract. Dynamic proxies wrap undeclared checked throwables into `UndeclaredThrowableException`; do not generalize the demo's behavior to arbitrary method signatures without checking.

### 5.3. Why does wrapping determine order?

The expression:

```java
Service traceOutsideAudit =
        trace(audit(business, events), events);
```

is constructed from inside out:

1. `audit(business, events)` returns an Audit proxy that delegates to `business`.
2. `trace(innerProxy, events)` returns a Trace proxy that delegates to the Audit proxy.
3. The caller invokes `traceOutsideAudit.execute("good")`, so Trace is entered first.
4. Trace calls Audit; Audit calls business logic.
5. When business returns normally, Audit records `afterReturning` then `finally`, returning to Trace; Trace records `afterReturning` then `finally`.
6. The caller finally receives `"ok:good"`.

Reversing proxy creation reverses entry and exit order accordingly. Merely renaming `traceOutsideAudit` to `auditOutsideTrace` **does not change order**; you must change the wrapping structure or declared precedence in a real AOP system.

### 5.4. Limitations of the proxy model

This is an exercise in **around-style interception** using Java proxies, not a general aspect library. Differences when applying these concepts to real weaving mechanisms:

- JDK proxies operate through interfaces; they do not automatically intercept constructors, field accesses, or arbitrary method calls in bytecode.
- Calls bypassing the proxy may skip interception; for instance, internal calls on the target itself behave differently depending on AOP technology.
- An AOP framework may control precedence via metadata or declarations rather than manual `trace(audit(...))` calls.
- With distinct advice kinds (`before`/`after`/`around`), composition and precedence rules depend on the framework; read its exact contract.
- The demo proves the semantics of **the two wrappers constructed**, not that every AOP system uses the same proxy mechanism.

## 6. Layer-by-layer trace reading: the success sequence

In scenario `trace > audit, success`:

| Step | Component | Event | What happens? |
| --- | --- | --- | --- |
| 1 | Trace | `Trace.before` | Caller enters outer wrapper |
| 2 | Audit | `Audit.before` | Trace forwards to inner wrapper |
| 3 | Business | `Business.execute` | Business logic starts |
| 4 | Business | `Business.return` | Business logic prepares to return result |
| 5 | Audit | `Audit.afterReturning` | Call to business returned normally |
| 6 | Audit | `Audit.finally` | Audit exits scope |
| 7 | Trace | `Trace.afterReturning` | Entire Audit layer completed |
| 8 | Trace | `Trace.finally` | Trace exits scope |

**General rule:** Given \(n\) nested around advice ordered outer-to-inner as \(A_1, A_2, \ldots, A_n\), where each advice invokes `proceed()` once without short-circuiting or throwing new exceptions, the entry sequence is:

\[
A_1.\text{before} \to A_2.\text{before} \to \cdots \to A_n.\text{before} \to J
\]

After J completes normally, layers unwind in **reverse** order:

\[
A_n.\text{after} \to A_{n-1}.\text{after} \to \cdots \to A_1.\text{after}
\]

When each layer also has `finally`, insert `A_i.finally` immediately **after its corresponding after branch and before returning to the outer layer**. Thus listing all `afterReturning` events before all `finally` events is wrong.

You can double-check by thinking of each layer as matching parentheses:

```text
Trace.before (
    Audit.before (
        Business
    ) Audit.afterReturning, Audit.finally
) Trace.afterReturning, Trace.finally
```

If a trace shows `Trace.afterReturning` before `Audit.finally` in this code pattern, your ordering model or event recording is wrong.

## 7. Layer-by-layer trace reading: the exception sequence

In scenario `trace > audit, failure`:

1. Trace records `Trace.before`.
2. Audit records `Audit.before`.
3. Business records `Business.execute` and `Business.throw`, then throws `IllegalStateException("rejected")`.
4. Reflection inside Audit unwraps the exception back to `IllegalStateException`.
5. Audit catches `Throwable`, records `Audit.afterThrowing:IllegalStateException`, and rethrows the original error.
6. Audit's `finally` block runs, recording `Audit.finally`.
7. Trace catches the same exception, records `Trace.afterThrowing:IllegalStateException`, and rethrows.
8. Trace's `finally` block records `Trace.finally`.
9. Caller catches `IllegalStateException` and prints `error=IllegalStateException:rejected`.

No `afterReturning` event appears on this error path because every `callNext` call exited via exception. `finally` blocks still execute.

Reasoning check: **If Audit swallows `IllegalStateException` and returns `"fallback"`, which branch does Trace execute?** Answer: if Audit returns a normal value without throwing again, Trace observes a normal return and records `Trace.afterReturning`. Thus “business threw an error” differs from “what an outer advice observes”.

Another question: **If Audit writes an event in `finally` and that write throws an exception, what happens?** In Java, an exception thrown from `finally` **replaces** the return value or exception currently propagating out. The solution uses simple list appends to isolate the ordering problem; in production systems, define explicit failure policies for logging/tracing/audit writes, especially when mandatory.

## 8. Role of ordering when two aspects have different jobs

It is not true that “any outer aspect works” as long as the event trace looks neat. Precedence determines what gets measured or observed.

Suppose Trace measures duration while Audit performs an audit write:

- **Trace outside Audit:** if the timer starts before `proceed()` and stops after Audit returns, measured duration **includes the overhead of Audit running inside**.
- **Audit outside Trace:** Trace's measurement **excludes** Audit's outer pre/post logic, because Trace spans only the wrapped inner call.
- If Audit validates a condition and decides not to forward to business logic, whether Trace runs depends on whether Trace sits outside or inside Audit.
- If one aspect alters arguments or wraps exceptions, outer aspects see the modified values rather than the originals.

Conceptual illustration:

```text
Trace( Audit( Business ) )

Trace.start
  Audit.before + audit overhead
    Business
  Audit.after + audit overhead
Trace.stop

=> Trace duration may include inner Audit overhead.
```

Conversely:

```text
Audit( Trace( Business ) )

Audit.before + audit overhead
  Trace.start
    Business
  Trace.stop
Audit.after + audit overhead

=> Trace duration excludes the two outer Audit segments.
```

In real systems, startup/JIT, scheduling, GC, buffering, and async logging affect measurements; diagrams depict **synchronous logic boundaries**, not exact numeric predictions.

### 8.1. Choosing order based on goals

| Goal | Design rule to consider |
| --- | --- |
| Measure total latency of call stack including inner advice | Place timing/tracing at the corresponding outer layer |
| Measure business execution after outer checks finish | Place timing closer to business logic |
| Audit every **attempt**, even if blocked by an inner aspect | Audit may need to wrap aspects that can short-circuit |
| Audit only when the operation actually ran | Place audit at a boundary that verifies target execution |
| Supply context to all inner advice | Context-establishing aspect must wrap advice consuming that context |
| Control telemetry errors | Specify which aspects catch/forward or may transform exceptions |

These are **selection criteria**, not a mandatory precedence for all applications. When audits carry legal or business significance, never reorder aspects solely for performance without reviewing required recorded events.

## 9. Verifying execution chains: reliable practices

The program uses an event list and `List.of(...)` for the expected sequence. The check:

```java
if (!events.equals(expected)) {
    throw new AssertionError(...);
}
```

checks **both order and content**. If any event is missing, extra, duplicated, or out of order, `List.equals(...)` returns false. This is far stronger evidence than grepping for `Trace.before` or counting total log lines.

When writing real tests:

1. Keep one event list per invocation; attach an ID when multiple calls exist.
2. Derive the expected trace **before running**, from advice contracts and configured order.
3. Run both a known-good call and a known-error call.
4. Compare expected vs. actual and report the first mismatch clearly.
5. Verify return values and exception identity, not only event sequences.
6. Repeat after swapping order, altering pointcuts, or adding a third aspect.
7. Test calls not matched by the pointcut: events from both aspects **must not appear**.
8. In concurrent environments, never compare one global list mixing multiple requests against a single-request sequence; filter by correlation ID or isolate collectors.

### 9.1. Summary expected-trace table

| Wrapping order | Success | Exception |
| --- | --- | --- |
| Trace outer → Audit inner | Trace.before → Audit.before → Business → Audit.afterReturning/finally → Trace.afterReturning/finally | Trace.before → Audit.before → Business.throw → Audit.afterThrowing/finally → Trace.afterThrowing/finally |
| Audit outer → Trace inner | Audit.before → Trace.before → Business → Trace.afterReturning/finally → Audit.afterReturning/finally | Audit.before → Trace.before → Business.throw → Trace.afterThrowing/finally → Audit.afterThrowing/finally |

The table abbreviates with “/finally” for readability; the Java verification above still asserts **each individual event** in exact order rather than merging two events into one.

### 9.2. Three distinct levels of evidence

- **Configuration evidence:** precedence of both aspects is explicitly declared and properly built/deployed.
- **Behavioral evidence:** actual events on success and failure match predicted sequences at the right join points.
- **Business evidence:** results, exceptions, and business side effects remain unaltered beyond the contract.

Seeing `CHECK=PASS` from the example alone does not prove the first level for another AOP technology. Verify versions, weaving rules, pointcuts, and real application calls under that technology.

## 10. Advanced practice variants

After running the base solution successfully, implement each variant on **a copy of the program**, derive the expected trace first, and then update assertions.

### Task 1 — Audit decides not to proceed

Requirement: when `input` equals `"blocked"`, Audit returns `"denied"` **without calling `callNext(...)`**. Place Trace outside Audit and compare with Audit outside Trace.

Reasoning hints:

- With Trace outside Audit, Trace is entered first; Audit short-circuits, so Trace still sees a normal return from Audit.
- With Audit outside Trace, if Audit short-circuits before calling Trace, **Trace never runs**.
- If Audit enforces mandatory permissions, design the exact chain and ensure sensitive requests never reach unauthorized processing.

**Do not treat short-circuiting as a universal rule for all aspects.** Observational aspects must always proceed; control-flow aspects like caching, retries, or enforcement alter execution intentionally.

### Task 2 — One aspect transforms the exception

Requirement: have Audit catch `IllegalStateException`, wrap or convert it to `IllegalArgumentException`, and rethrow. Check whether outer Trace sees **the new error type** or the original type.

Answer: outer Trace catches the error thrown out of Audit, so it sees the type emitted by Audit. When reversed, inner Trace sees the original error before outer Audit transforms it. This proves precedence affects not just log aesthetics, but the **error contract**.

In real applications, exception translation must be justified, preserve causes when appropriate, and avoid hiding diagnostic details.

### Task 3 — Trace measures duration with a local variable

Requirement: add `long start = System.nanoTime();` inside `TraceAspect.invoke`, compute `elapsedNanos` in `finally`, and record into a metric collector. Compare measurement bounds when Trace sits outside vs. inside Audit.

Do not print raw nanoseconds and assert exact numbers, since they depend on environment jitter. Instead, verify **exactly one timing sample** is recorded per invocation upon advice exit, and never store `startTime` in a shared field across requests.

### Task 4 — Pointcut selects only one method

Add `Service.health()` and specify that both aspects apply only to `execute(...)`. Verify:

- `execute(...)` passes through both aspects.
- `health()` returns normally with zero advice events.
- Other method names, overloads, and interface methods do not match accidentally due to string prefix checks.

In the dynamic proxy demo, filter on `method.getName()` and signature; in real AOP, prefer supported pointcut matchers/configurations. Never assume wrappers intercept internal object calls merely because they see interface methods.

### Task 5 — Advice throws an error itself

Requirement: force `Audit.afterReturning` to throw an exception simulating sink failure. Predict which Trace branch runs. Trace observes **a failure from Audit**, even though business logic succeeded—a semantic change requiring deliberate handling.

Also explore `Audit.finally` throwing, or telemetry failure coinciding with business failure. Define policies to preserve original errors, safely log secondary errors, and prevent `logger → advice → logger` loops.

### Task 6 — Concurrent multi-threaded calls

Run two requests concurrently. Each request needs its own **trace** and context. Never store `currentRequestId` on a shared aspect instance, and never share an unsynchronized global `ArrayList` across threads. Use per-invocation collectors or immutable events tagged with correlation IDs, grouping by ID during verification.

If work returns a `CompletionStage` or future, synchronous around advice can exit **before the task completes**. Separate “when the method returned the stage” from “when the stage completed”; completion callbacks need not run on the original thread. Interpret cross-task ordering via actual **happens-before** relationships rather than inventing one global linear sequence.

## 11. Typical mistakes when solving the exercise

### Mistake 1 — Confusing outer and inner

`trace(audit(business))` means **Trace outer, Audit inner**. Renaming variables changes nothing structurally. Track the exact wrapper reference held by callers.

### Mistake 2 — Thinking `after` runs in the same order as `before`

In around advice, exit runs in the reverse direction of entry because of nesting. With Audit inside Trace, Audit must finish its entire execution—including `finally`—before Trace finishes `callNext`.

### Mistake 3 — Forgetting error handling

Testing only success is insufficient. A logging aspect that looks “properly ordered” might silently swallow exceptions, turn failures into returns, or let logger errors mask business exceptions.

### Mistake 4 — Calling `proceed()` the wrong number of times

Around advice controls continuation. Skipping it bypasses business logic; calling it twice duplicates side effects. In this demo, the target is **one call to the next layer** per advice on both success and failure. Retries belong to an explicit policy, never an accidental catch loop.

### Mistake 5 — Relying on unguaranteed registration order

Some systems have default orders without stability guarantees; others require explicit precedence declarations. To stay reliable across builds or upgrades, verify your technology's ordering contract and back it with tests.

### Mistake 6 — Using async collection as proof of synchronous order

Events may be enqueued as A → B yet arrive in a centralized store in another order due to workers, retries, or batching. To verify **advice invocation order**, use a synchronous per-invocation collector in tests; verifying **observability pipeline delivery order** is a separate problem.

### Mistake 7 — Using shared state for a single invocation

A shared `startTime` or `currentRequestId` field on an aspect instance gets overwritten by concurrent or nested calls. Keep per-invocation state in local variables or dedicated scopes; for async propagation, manage context per logical task.

### Mistake 8 — Focusing on event sequences while ignoring business impact

Tests must also check return values/exceptions, business invocation counts, and logging safety. A program with a “pretty” event sequence that returns wrong values or runs business logic twice is still broken.

## 12. Testing checklist when moving to a real AOP tool

Before considering work complete in a system using real pointcuts/weaving, verify:

- [ ] Located the exact business join point that **both aspects actually match**.
- [ ] Declared precedence between the two aspects explicitly per the technology's documentation.
- [ ] Verified success: outer.before → inner.before → business → inner.after/finally → outer.after/finally.
- [ ] Verified exceptions: each layer catches and propagates the right error, and `finally` still runs.
- [ ] Reversed precedence: expected traces reverse accordingly while business outcomes stay intact.
- [ ] No unintended third advice joins the same join point and alters the trace.
- [ ] Pointcuts do not intercept loggers, metric recorders, proxy helpers, or observability code causing recursion.
- [ ] Constraints around internal calls, proxies, class loaders, bridge methods, or weaving time are verified for the actual technology.
- [ ] Negative tests exist for methods **excluded** by the pointcut.
- [ ] Under concurrency, events and context are isolated per invocation.
- [ ] For async workflows, completion order is not conflated with synchronous return order.
- [ ] Advice exposes no sensitive data, masks no original errors, and stays within overhead budgets.
- [ ] Verification results include artifacts, Java/tool versions, and precedence config for reproducibility.

## 13. Self-grading rubric

| Criterion | Suggested points | Evidence |
| --- | ---: | --- |
| Accurate description of pointcut, join point, and both responsibilities | 15 | Concise design distinguishing Trace and Audit |
| Clear identification of outer/inner aspects | 15 | Nesting diagram or precedence configuration |
| Accurate success sequence | 15 | Full expected event sequence match |
| Accurate failure sequence and preserved original exception | 15 | Exception and `finally` tests |
| Reversed order and verified difference | 15 | Both Trace/Audit and Audit/Trace pairs |
| Runnable Java 17+ code with clear assertions | 15 | Compile/run commands, `CHECK=PASS` |
| Explanation of limitations, common pitfalls, and real-world context | 10 | Analysis of tooling, concurrency, and logging |

**Maximum score: 100.** Scoring serves for self-assessment; far more important is explaining why exit events appear in reverse order and why catching or translating errors in an inner layer alters what outer layers observe.

## 14. Knowledge summary

With two synchronous around advice wrapped as **A outer, B inner**, the success path follows:

```text
A.before
  B.before
    Business
  B.afterReturning
  B.finally
A.afterReturning
A.finally
```

The failure path (when both advice propagate the error) has the same structure, replacing `afterReturning` with `afterThrowing` while keeping `finally`.

Reversing wrapping order flips entry and exit order accordingly. Whenever an advice short-circuits, retries, transforms exceptions, throws a new error, or runs async work, re-derive the sequence from **actual contracts**. A sound solution verifies **order, execution counts, return values, and exceptions**, without assuming a universal precedence syntax or join point model across all AOP technologies.