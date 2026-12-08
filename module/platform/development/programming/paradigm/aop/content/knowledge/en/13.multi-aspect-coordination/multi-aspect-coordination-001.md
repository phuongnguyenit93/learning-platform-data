# A Join Point Simultaneously Matching Multiple Aspects in AOP

> **Objective:** Understand the phenomenon where multiple aspects simultaneously select **the same join point** in Aspect-Oriented Programming (AOP). Grasp the mechanisms of pointcut overlap, advice composition, precedence, around/proceed chains, short-circuiting, retries, return/exception handling, and side effects when multiple policies observe or modify the same operation. Learn how to design test cases that prove the exact number of times advice and the original target execute, without assuming all AOP tools share the same default semantics.

## 1. Scenario: one operation simultaneously requires three policies

A business method receives a payment request:

~~~text
PaymentService.pay(orderId, amount)
~~~

There are three cross-cutting concerns:

- **Tracing:** records start/end points to trace the request.
- **Validation:** checks an input condition when the operation is selected.
- **Audit:** emits observation events at significant moments.

If the pointcuts of all three aspects match the **method execution join point** of `pay`, all three can contribute advice at that point. This does not mean the three advices automatically run in parallel; how they are combined depends on the AOP model and precedence.

~~~text
                  pay(orderId, amount)
                           |
               +-----------+-----------+
               |           |           |
             Trace       Validate     Audit
               |           |           |
               +-----------+-----------+
                           |
                        Business
~~~

The diagram only shows **the set of policies interested in the same point**; it does not yet show ordering or control authority.

The right questions to ask are: **Which advices actually run, in what sequence, which boundary does each advice observe, and what happens if an advice does not call the next step?**

## 2. AOP components that must be distinguished

| Term | Meaning for this lesson |
|---|---|
| **Join point** | A point or event in the execution model where interception is possible |
| **Pointcut** | A condition selecting a set of join points |
| **Advice** | Additional behavior applied at a selected point |
| **Aspect** | An organizational unit for a cross-cutting concern, which may contain multiple advices |
| **Weaving / interception** | The mechanism combining aspect behavior into the execution path |
| **Precedence / ordering** | Rules deciding how advices are ordered when multiple declarations match |

An aspect can contain multiple advices; therefore **three matching aspects does not necessarily equal three advice invocations**. A pointcut may match, yet the inner advice does not run because an outer layer short-circuited.

Similarly, **a method name is not the unique identity of a join point**. You need to know the point kind (`call`/`execution`...), signature, location, and specific dynamic occurrence.

## 3. Intersection of multiple pointcuts

Let:

- **P_A:** the set of join points selected by Aspect A's pointcut.
- **P_B:** the set of join points selected by Aspect B's pointcut.
- **J:** a specific observed join point.

When J belongs to P_A and simultaneously belongs to P_B, J lies in **the intersection of P_A and P_B**.

~~~text
J ∈ P_A
J ∈ P_B
────────────
J ∈ P_A ∩ P_B
~~~

P_A and P_B do not need to be completely identical. For example:

~~~text
Aspect A: every method execution of PaymentService
Aspect B: only method executions named pay in PaymentService
~~~

An execution of `pay` can be selected by both, whereas `preview` may only be selected by A.

### 3.1. Overlap is not inherently a bug

An operation being traced, performance-measured, and audited at the same time is a normal requirement. What needs to be controlled is not eliminating every overlapping region, but **the meaning of each advice** and how they coordinate.

Overlap becomes a risk when two aspects emit indistinguishable audit events, mutate arguments in conflicting ways, both retry, or both own a resource without agreed ownership.

## 4. Static matching and dynamic conditions

A pointcut can use static conditions on method names, declaring types, or signatures. Some models also allow conditions depending on arguments, target, or runtime context.

For example:

~~~text
A: select every execution of pay(...)
B: select execution of pay(...) when amount > 100
~~~

With `amount=10`, A may be selected while B is not. With `amount=150`, both may match.

We must distinguish:

1. **Structural conditions** tell whether a point can be selected.
2. **Dynamic conditions** determine whether a specific occurrence satisfies the rule.
3. **Actual control flow** determines whether the advice is ever reached during execution.

If an outer around advice does not invoke the continuation, an inner advice may not be entered even though its pointcut matches.

## 5. Multiple aspects do not automatically mean multiple threads

A common misconception is thinking that aspects matching the same join point will run concurrently on different threads.

In a synchronous around chain, a generally useful mental model is **nested wrappers**:

~~~text
A enters
    B enters
        Original executes
    B exits
A exits
~~~

This is an ordered chain of control. An advice may proactively spawn asynchronous work, but that is that advice's own behavior with a different completion/context contract, not an inevitable consequence of overlap.

### 5.1. Matching together does not mean executing at the same moment

A before advice observes upon entry; an after-returning advice only has normal completion data; an after-throwing advice observes errors crossing the corresponding boundary. Having the same pointcut does not mean every advice emits logs at the exact same moment.

## 6. Precedence is part of the semantics

If two aspects both have around advice, which one wraps on the outside versus inside can affect the result.

~~~text
Caller
  |
  A.before
    |
    B.before
      |
      Original
      |
    B.after
    |
  A.after
  |
Caller
~~~

With synchronous wrappers completing along the normal return path, the entry order is **A then B**, while the exit order is **B then A**.

There is no universal rule across all AOP tools that the aspect declared first in a file, named earlier alphabetically, or compiled first will always wrap on the outside. You must verify the **actual precedence semantics**.

### 6.1. Questions about precedence

- Which aspect must record the request **even if blocked**?
- Which aspect only needs to observe **the times the original actually runs**?
- Which policy is allowed to modify data or return a fallback?
- Can exceptions thrown by the original be transformed by another advice?
- Should retry sit **inside or outside** a transaction boundary?
- Do metrics need to measure cache hits as well or only real executions?

If the answers are unclear, changing the order until the logs look reasonable is not a solid design approach.

## 7. Advice types when multiple aspects match

| Advice type | Typical meaning | Easy to confuse |
|---|---|---|
| **Before** | Runs before the selected target | An outer around may block beforehand |
| **After-returning** | Observes normal completion | Not necessarily business success |
| **After-throwing** | Observes an error exiting the boundary | The error may have been transformed by an inner aspect |
| **After/finally** | Handles termination per contract | Not every exit has a return value |
| **Around** | Surrounds and controls the continuation | `Proceed` does not necessarily call the original directly |

Each tool may specify different ordering within and between groups of advice. This table is a **learning model**, not a mandatory syntax specification.

## 8. Around advice and the continuation chain

With three around advices A, B, and C, one possible ordering is:

~~~text
A.around
   |
   +-- proceed → B.around
                     |
                     +-- proceed → C.around
                                       |
                                       +-- proceed → Original
~~~

**Proceed** (or an equivalent continuation mechanism) represents transferring control to **the rest of the chain**, which may include several other advices before reaching the original target.

Consequences:

- A calling proceed once does not prove Original ran once.
- B may not continue, causing C and Original not to run.
- B may retry the inner part, causing C and Original to run multiple times if the tool allows it.
- C may transform the result or error before B/A observes it.

We must distinguish **the number of times an advice is entered**, **the number of times continuation is called**, and **the number of times Original executes**.

## 9. Short-circuit: inner aspects may not run

An around advice can reject a request before calling next:

~~~text
Guard:
    if amount < 0:
        reject, do not call next
    else:
        proceed
~~~

Suppose the chain is:

~~~text
Trace → Guard → Audit → Original
~~~

If Guard blocks, Trace and Guard have been entered, while Audit and Original **do not run**. Audit not appearing is not proof that the point is outside Audit's pointcut.

### 9.1. Impact on auditing

If Audit must record **all requests, including rejections**, placing Audit inside a short-circuiting Guard can miss rejection events.

If Audit only records **executions of the original**, placing it inside Guard may be right.

Do not call one order “better” without first defining whether the audit goal tracks **requests**, **approved attempts**, or **business executions**.

## 10. Aspects transforming the result together

Two transformations in different orders can produce different results.

~~~text
Original returns 5

AddOne(Double(5)) = 11
Double(AddOne(5)) = 12
~~~

In practice, A might normalize the result while B filters sensitive fields. If the order changes, B may receive data before or after A transforms it.

An observation-only policy should generally **preserve the return value**; if allowed to transform, it must explicitly declare:

- Valid return types.
- Responsibility for owning the transformation.
- Ordering relative to other aspects.
- Conditions when proceed is not called.
- Side effects and promises to the caller.

Do not assume advices from independent aspects will **commute** simply because they are placed in different classes.

## 11. Distinguishing original errors from advice errors

Suppose Original throws E. An inner advice can:

- Record E and rethrow E.
- Catch E and replace it with E2.
- Catch E and return a normal fallback.
- Throw a new error during cleanup.

Outer advice sees **what the inner layer propagates out**, not necessarily the original E.

~~~text
Outer A
    Inner B
        Original throws E
    B catches E and returns fallback
A sees normal return
~~~

An outer after-throwing advice **has no reason to see E** if E was handled inside and never escaped its boundary.

### 11.1. Logger error masking the original error

If Original throws E and then a finally advice calls a logger and the logger throws F, the caller may see F instead of E. Observation aspects need an explicit error policy. Best-effort logging usually wants to avoid breaking business logic; mandatory auditing may need a different policy rather than simply ignoring all errors.

## 12. Java 17 Example 1: three aspects on the same operation

The example below simulates three around aspects: **Trace**, **Guard**, **Audit**. The author assembles the chain manually with an explicit order, without using a weaver or pointcut parser. It helps observe accurately how multiple advices interested in the same operation are composed.

**This is plain Java demonstrating AOP composition, not the syntax of any specific AOP tool.**

Save **MultipleAspectsDemo.java**:

~~~java
import java.util.List;

public class MultipleAspectsDemo {
    @FunctionalInterface
    interface Next {
        String proceed();
    }

    interface Around {
        String invoke(String operation, int amount, Next next);
    }

    static final class TraceAspect implements Around {
        @Override
        public String invoke(String operation, int amount, Next next) {
            System.out.println("[trace] enter " + operation);
            try {
                String result = next.proceed();
                System.out.println("[trace] return " + result);
                return result;
            } catch (RuntimeException error) {
                System.out.println("[trace] throw "
                        + error.getClass().getSimpleName());
                throw error;
            }
        }
    }

    static final class GuardAspect implements Around {
        @Override
        public String invoke(String operation, int amount, Next next) {
            if (amount < 0) {
                System.out.println("[guard] blocked");
                throw new IllegalArgumentException("negative amount");
            }
            System.out.println("[guard] passed");
            return next.proceed();
        }
    }

    static final class AuditAspect implements Around {
        @Override
        public String invoke(String operation, int amount, Next next) {
            System.out.println("[audit] before");
            try {
                String result = next.proceed();
                System.out.println("[audit] success");
                return result;
            } catch (RuntimeException error) {
                System.out.println("[audit] failure "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("[audit] finally");
            }
        }
    }

    static String original(String operation, int amount) {
        System.out.println("[business] " + operation + " " + amount);
        if (amount == 0) {
            throw new IllegalStateException("zero amount");
        }
        return operation + ":" + amount;
    }

    static String runChain(
            List<Around> chain, int index,
            String operation, int amount) {
        if (index == chain.size()) {
            return original(operation, amount);
        }
        Around current = chain.get(index);
        return current.invoke(
                operation, amount,
                () -> runChain(chain, index + 1, operation, amount));
    }

    static void runCase(
            List<Around> chain, String operation, int amount) {
        System.out.println("== amount " + amount + " ==");
        try {
            String result = runChain(chain, 0, operation, amount);
            System.out.println("[caller] result " + result);
        } catch (RuntimeException error) {
            System.out.println("[caller] caught "
                    + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        }
    }

    public static void main(String[] args) {
        List<Around> chain = List.of(
                new TraceAspect(),
                new GuardAspect(),
                new AuditAspect());

        runCase(chain, "pay", 2);
        runCase(chain, "pay", -1);
        runCase(chain, "pay", 0);
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac MultipleAspectsDemo.java
java MultipleAspectsDemo
~~~

**Exact stdout:**

~~~text
== amount 2 ==
[trace] enter pay
[guard] passed
[audit] before
[business] pay 2
[audit] success
[audit] finally
[trace] return pay:2
[caller] result pay:2
== amount -1 ==
[trace] enter pay
[guard] blocked
[trace] throw IllegalArgumentException
[caller] caught IllegalArgumentException: negative amount
== amount 0 ==
[trace] enter pay
[guard] passed
[audit] before
[business] pay 0
[audit] failure IllegalStateException
[audit] finally
[trace] throw IllegalStateException
[caller] caught IllegalStateException: zero amount
~~~

### 12.1. Success path

With `amount=2`, the order is Trace enter → Guard passed → Audit before → Original → Audit success/finally → Trace return → Caller.

Trace **enters before**, yet Trace **exits after** Audit because it wraps the outside of the chain.

### 12.2. Guard-blocked path

With `amount=-1`, Guard throws `IllegalArgumentException` before calling `next`. There are no Audit lines and no Business line. Trace still records the error because Trace is the layer outside Guard.

If Guard is swapped to be outside Trace, the rejection branch may have no Trace output. That is an **observational semantics difference**, not merely a decorative ordering difference.

### 12.3. Original-throwing path

With `amount=0`, Original is called and throws `IllegalStateException`. Audit records failure and finally, then Trace sees the same propagated error and Caller catches it. Both aspects observe the error at their respective boundaries.

### 12.4. Why is this not yet an AOP engine?

The `runChain` function is invoked manually with an already-ordered list. There is no weaving into method code, no pointcut language, and no engine selecting join points. The program only illustrates **continuation composition** so learners can clearly see nested effects.

In a real AOP system, you must check how the engine selects advices and precedence per its specification, rather than assuming this List assembly is a universal rule.

## 13. Changing order changes event counts

Compare two chains:

~~~text
Chain X: Trace → Guard → Audit → Original
Chain Y: Guard → Trace → Audit → Original
~~~

When Guard blocks:

- In X, Trace has been entered and can record a rejection event.
- In Y, Trace has not been entered, so that event does not exist.

This determines **which events are guaranteed to be recorded**. When observability or auditing of every request is required, the observation boundary must wrap around the rejection branch as well.

When only measuring the cost of runs where the original executed, placing the metric inside an early-blocking policy may make more sense.

## 14. Retry can cause inner aspects to run multiple times

An around advice may be allowed to call the continuation multiple times. If A is outside Retry and B is inside Retry:

~~~text
A
  Retry
     → B → Original attempt 1: error
     → B → Original attempt 2: success
~~~

A may run once, while B and Original run twice.

This is the most important reason to distinguish:

- **One call from the caller**.
- **One invocation of the outer advice**.
- **One invocation of the Retry advice**.
- **One inner attempt**.
- **One actual execution of Original**.

These counts do not necessarily equal one another.

### 14.1. Retry is not automatically safe

If attempt 1 already sent a transfer command and then hit a network error, attempt 2 may send the command again. A retry policy must constrain which error types are retried, idempotency, transaction semantics, and maximum attempts.

A retry around advice can repeat inner audit/logging/metrics. That may be right if each attempt must have its own event, yet wrong if one event must only be emitted per request on the outside.

## 15. Java 17 Example 2: Retry between two other aspects

This program demonstrates **Trace on the outside**, **RetryOnce in the middle**, and **Observer on the inside**. Original intentionally fails on the first attempt and succeeds on the second attempt.

Save **NestedRetryAspectsDemo.java**:

~~~java
import java.util.List;

public class NestedRetryAspectsDemo {
    @FunctionalInterface
    interface Next {
        String proceed();
    }

    interface Around {
        String invoke(Next next);
    }

    static final class Trace implements Around {
        @Override
        public String invoke(Next next) {
            System.out.println("[trace] enter");
            String result = next.proceed();
            System.out.println("[trace] return " + result);
            return result;
        }
    }

    static final class RetryOnce implements Around {
        @Override
        public String invoke(Next next) {
            System.out.println("[retry] attempt 1");
            try {
                return next.proceed();
            } catch (IllegalStateException failure) {
                System.out.println("[retry] caught "
                        + failure.getClass().getSimpleName());
            }
            System.out.println("[retry] attempt 2");
            return next.proceed();
        }
    }

    static final class Observer implements Around {
        @Override
        public String invoke(Next next) {
            System.out.println("[observer] enter");
            try {
                String result = next.proceed();
                System.out.println("[observer] return " + result);
                return result;
            } catch (RuntimeException failure) {
                System.out.println("[observer] throw "
                        + failure.getClass().getSimpleName());
                throw failure;
            } finally {
                System.out.println("[observer] finally");
            }
        }
    }

    static final class Business {
        private int calls;

        String execute() {
            int n = ++calls;
            System.out.println("[business] attempt " + n);
            if (n == 1) {
                throw new IllegalStateException("temporary");
            }
            return "ok-" + n;
        }

        int calls() {
            return calls;
        }
    }

    static String run(List<Around> chain, int index, Next original) {
        if (index == chain.size()) {
            return original.proceed();
        }
        return chain.get(index).invoke(
                () -> run(chain, index + 1, original));
    }

    public static void main(String[] args) {
        Business business = new Business();
        List<Around> chain = List.of(
                new Trace(),
                new RetryOnce(),
                new Observer());

        String result = run(chain, 0, business::execute);
        System.out.println("[caller] " + result);
        System.out.println("[count] original=" + business.calls());
    }
}
~~~

Compile and run:

~~~bash
javac NestedRetryAspectsDemo.java
java NestedRetryAspectsDemo
~~~

**Exact stdout:**

~~~text
[trace] enter
[retry] attempt 1
[observer] enter
[business] attempt 1
[observer] throw IllegalStateException
[observer] finally
[retry] caught IllegalStateException
[retry] attempt 2
[observer] enter
[business] attempt 2
[observer] return ok-2
[observer] finally
[trace] return ok-2
[caller] ok-2
[count] original=2
~~~

### 15.1. Execution counts of each component

| Component | Entry count |
|---|---:|
| Trace | 1 |
| RetryOnce | 1 |
| Observer | 2 |
| Original | 2 |

RetryOnce is entered once, yet calls the continuation across **two attempts**. Observer sits inside the continuation and is therefore entered twice.

### 15.2. Moving Retry changes what is observed

If Retry is moved **outside Trace**, retrying can cause Trace to be entered twice. When Trace is outside Retry, it records a single entry for the whole request.

This difference must accurately reflect the **unit of observation**: one request or one attempt.

### 15.3. Do not equate continuation with calling Original directly

In the program, RetryOnce calls `next`, not `business.execute` directly. `next` passes through Observer before reaching Original. That is the core point when multiple around advices select the same point: intermediate layers can be re-executed.

## 16. What order do two aspects' before advices have?

If A-before and B-before both match J, both can run before the original when control actually reaches them. However, whether the order is A then B or B then A depends on **the engine's rules**.

You should not write B-before assuming A-before has always already set a correlation ID, unless the tool has clear precedence rules and tests guarantee that relationship.

If aspects depend tightly on one another, consider a single context owner providing data via an explicit interface, avoiding independent aspects competing to initialize state.

## 17. Two aspects' after advices: observe the exit properly

With a nested around chain:

~~~text
A before
  B before
    Original
  B after
A after
~~~

The after order can be the **reverse** of the before order. Yet different tools have distinct semantics for after-returning, after-throwing, finally, and advice ordering within the same aspect.

When testing, verify:

- Which advice actually wraps on the outside?
- Who sees the return value before it is transformed?
- Which exceptions cross whose boundary?
- Can failing cleanup overwrite the original error?
- Is there an advice that only runs on normal return while the test uses an exceptional exit?

Do not infer exit order solely from advice type names.

## 18. Normal return does not equal business success

A method can return a normal result indicating `DECLINED` or `INVALID`. An after-returning advice may record “returned normally”, while business policy classifies the status as “failed”.

The two descriptions do not contradict each other if their boundaries differ.

Similarly, a method returning `Future`/`CompletionStage` may have completed **the Java call** while asynchronous work is still running. If tracing wants to measure the end-to-end task, it must observe the completion event, not only method return.

An aspect should not infer business success merely from method name or the absence of an exception.

## 19. One method can involve multiple join points

Some AOP models distinguish:

- **Method call join point:** operates at the call site on the caller side.
- **Method execution join point:** operates when the method body executes.

Two aspects printing the same method name are not necessarily matching the exact same join point. One aspect may select the call site, the other execution.

~~~text
Caller call site ----> Target method execution
     Aspect A                    Aspect B
~~~

These are **two kinds of points** related to the same operation, not by default a single point.

To analyze overlap, you must identify the join point kind, full signature, declaring type, timing, and appropriate runtime context—not just a log line containing the name `pay`.

## 20. One aspect can have multiple advices matching the same J

Suppose Aspect A has:

- A before advice on `pay`.
- An after-returning advice on `pay`.
- An around advice on `pay`.

Aspect B also has an around advice on `pay`. In total there are **four advice declarations** involved, not just two because there are two aspects.

Questions to check:

1. What are the rules between advices of the **same aspect**?
2. What are the precedence rules **between aspects**?
3. Are any advices skipped on an exceptional exit?
4. Is there short-circuiting or multiple proceeds?
5. Does a policy select only certain calls due to dynamic conditions?

Do not build a diagram with just A then B if A still has multiple advices requiring ordering.

## 21. Two aspects modifying arguments

If Aspect A normalizes numbers and Aspect B verifies the signature of input data, ordering can affect the outcome.

~~~text
Original input
    |
    A normalizes
    |
    B validates transformed input
    |
    Original
~~~

This differs from B validating the **raw input** before A normalizes it.

If an engine allows passing modified arguments down to the continuation, clearly specify:

- Which aspect sees the raw input?
- Which aspect sees the transformed input?
- Does validation occur before or after transformation?
- Who is responsible for preserving type contracts?
- Is there sensitive data that should not be passed down to an observation policy?

Not every engine allows replacing parameters in the same way; adhere to the corresponding API and join point model.

## 22. Both logging does not necessarily mean duplicate events

If tracing logs `ENTER` while audit logs `APPROVED`, those are two events with different semantics. If two aspects both emit **the same** indistinguishable `AUDIT_COMPLETED` event, consumers may double-count.

Causes of “two logs for one operation” can include:

- Two aspects emitting the same event type.
- Two advices within one aspect.
- Two nested proxy layers.
- A retry outside logging.
- A nested or recursive business call.
- A logger/sink emitting duplicate records.

You cannot conclude Original ran twice solely by looking at log count.

### 22.1. Defining event ownership

A good coordination practice is assigning **one owner responsible for emitting each event type**. Other aspects may supply metadata or emit distinct event types. When request-level deduplication is needed, there must be a correlation key and suitable uniqueness contract, not based on short method names.

## 23. Shared context between aspects

Multiple aspects may need a shared correlation ID, operation descriptor, or context snapshot. However, using a **mutable static variable `currentRequest`** risks mixing data across threads.

Specify:

- Which state is **per-invocation**.
- Which state is **per-object** if supported by the tool.
- Which state is **per-control-flow**.
- Which state is **singleton**.
- Which context must propagate across async boundaries.

For nested calls, a simple `ThreadLocal` must have a **save and restore** protocol in `finally` to avoid losing the outer call's context. With async, `ThreadLocal` does not automatically guarantee propagation to another thread.

Do not pass the entire raw join point or mutable argument array to multiple aspects when only normalized fields with sensitive data masked are needed.

## 24. Transactions, resources, and policy ordering

Two around aspects controlling transactions/resources can form the structure:

~~~text
Transaction A starts
    Transaction B starts
        Original executes
    Transaction B ends
Transaction A ends
~~~

The diagram alone is insufficient to infer whether there are two real transactions or how rollback/commit behaves. It depends on the transaction manager, propagation semantics, and policies.

Clarify:

- Who truly owns the transaction boundary?
- Does retry sit inside or outside the transaction?
- Does an aspect merely join an existing transaction?
- If the inner layer errors and the outer catches it, is the transaction state still valid?
- When must cleanup of each resource run?

Do not assume around nesting order equals atomicity or isolation.

## 25. Commutativity: does changing order change the result?

Two independent policies **may commute** under narrow conditions, such as both only incrementing independent counters, never throwing, never short-circuiting, and never altering return values.

However, a retry, cache, transformation, or exception conversion policy often makes order significant.

Analyze:

~~~text
A(B(J))  versus  B(A(J))
~~~

Compare across:

- Return value and exception seen by caller.
- Number of times Original actually runs.
- Side effects.
- Audit/metrics/tracing events.
- Resource/transaction scope.
- Data seen by each policy.
- Execution cost.

If the two orders differ on an important requirement, **declare and test the order** or redesign to remove the dependency.

## 26. Risk of recursion when aspects call across each other

An audit advice calls `AuditSink.write`, yet the logging pointcut also selects `AuditSink.write`. A cycle can arise:

~~~text
Audit advice
   → AuditSink.write
       → Audit advice
           → AuditSink.write
               → ...
~~~

Another aspect can make the loop more complex, e.g., metrics calling a logger while the logger is wrapped by a tracing advice.

Measures:

- Exclude aspect infrastructure code from pointcuts when appropriate.
- Avoid re-invoking the intercepted call itself instead of the continuation.
- If using a reentrancy guard, define a clear scope and clean up in `finally`.
- Never use a single global boolean across all threads.
- Test both exception-throwing paths and nested calls.

A recursion loop is not necessarily a weaving bug; it can be an effect that is **correct per the pointcut yet wrong for the observed business design**.

## 27. Advice errors can break the original business logic

An aspect used for logging throws an exception while formatting arguments. If the advice runs before Original, the business logic may **never be called**. If the logger throws in `finally`, the original error may be masked.

Therefore, define policies:

- Should **best-effort** logging/metrics failures be allowed to affect the caller?
- Under what conditions should mandatory auditing fail-open or fail-closed?
- Who owns the decision **not to call proceed**?
- Is exception conversion permitted?
- Should sink failures be recorded through a separate channel?

A catch-all that swallows all errors is unsuitable for all aspects, especially mandatory enforcement policies. Yet a pure observer should also not arbitrarily turn an operation into a failure merely because a logger ran out of resources.

## 28. Performance when multiple aspects match

Each advice can add:

1. Dynamic pointcut checks.
2. Dispatch through proxy/bytecode hooks.
3. Reading signatures or runtime arguments.
4. Creating context snapshots.
5. Logging or metrics I/O.
6. Locks or synchronized state.
7. Allocations and GC.
8. Unintended retries or recursive invocations.

Total cost **does not always simply equal the sum of individual costs**. Aspects can contend on locks, multiply attempts, repeat serialization, or increase GC pressure.

To evaluate accurately, measure on the **full composition with real precedence**, realistic workloads, and actual instrumentation boundaries. Do not benchmark each aspect in isolation and assume the sum is accurate in every situation.

### 28.1. Do not capture every argument for logging

When multiple aspects access raw arguments, the risk of leaking tokens, account IDs, or personal data increases. Use allowlists, masking, size limits, and avoid calling `toString` on arbitrary objects.

Having join point metadata does not mean permission to store unlimited observed runtime data.

## 29. Test matrix for multi-aspect coordination

| Case | What to verify |
|---|---|
| J matches both A and B | Both can run when the chain is unblocked |
| J matches only A | B does not run |
| B's dynamic condition is false | Not mistaken for a weaving bug |
| A wraps B | Enter/exit matches precedence |
| Outer Guard blocks | Inner does not run unintentionally |
| Original returns normally | Return value preserved if observer-only |
| Original throws | Each layer sees errors per its boundary |
| Inner catches and returns fallback | Outer may see a normal return |
| Inner converts exception | Outer sees the converted exception |
| Inner transforms result | Outer receives the new value |
| Retry calls next twice | Inner advice and Original counts match |
| Audit requires one event per request | Not multiplied by attempt count |
| Direct call to target | Coverage matches proxy/weaving mechanism |
| Nested calls | Context is not overwritten |
| Concurrent threads | No mixing of state or correlation |
| Async return | Correct completion milestone measured |
| Logger in finally fails | Policy preserving original error holds |
| Adding a third aspect | Does not break order/side-effect assumptions |

Unit tests of individual advices **do not replace** an integration test of the entire chain. Both **positive and negative pointcut tests** are needed along with checks on original execution counts.

## 30. Diagnostic procedure when advices are missing or duplicated

1. Identify the exact **join point kind**.
2. Confirm the actual operation and signature.
3. List all pointcuts that structurally match.
4. Check dynamic conditions on the specific call.
5. Check weaving scope or proxy path.
6. List every advice, not just aspect names.
7. Record actual precedence/ordering.
8. Check for short-circuiting.
9. Check for multiple proceeds/retries.
10. Check for exception conversion or fallback.
11. Distinguish original count from advice count.
12. Check whether the log sink filters, errors, or duplicates records.
13. Check for recursion and internal calls.
14. Check shared state, concurrency, and async behavior.
15. Reduce to a minimal reproduction case, changing one variable at a time.

Do not change pointcut, ordering, and error handling simultaneously: when multiple variables change, it is very hard to identify the true root cause.

## 31. Common pitfalls

**Pitfall 1: Two aspects match, so both definitely run.** An outer around can short-circuit before reaching the inner one.

**Pitfall 2: Order depends on file names or class declaration order.** Not a universal AOP rule; check the precedence guaranteed by the engine.

**Pitfall 3: Proceed called once means Original runs once.** An inner layer may skip or retry.

**Pitfall 4: Every after runs in the same order as before.** Nested wrappers typically unwind in reverse order, and different after advice types have distinct semantics.

**Pitfall 5: Same method name means same join point.** Call and execution are different kinds; overloads and call sites also differ.

**Pitfall 6: Two audit lines mean two business executions.** It could be two aspects or one advice emitting two events.

**Pitfall 7: Placing audit inside guard while still expecting to record every rejected request.** Guard can block before audit is entered.

**Pitfall 8: Measuring latency inside cache and calling it client latency.** That measurement boundary excludes cache hits.

**Pitfall 9: Retry is always safe.** Side effects may have occurred before the error was thrown; retrying can duplicate transactions.

**Pitfall 10: Not seeing an advice means a pointcut bug.** It could be proxy bypass, class outside weaving scope, outer short-circuit, or filtered logs.

**Pitfall 11: Letting every aspect read raw args.** Increases privacy risk and cost.

**Pitfall 12: Using static `currentRequest` across multiple aspects.** Concurrent calls can mix data.

**Pitfall 13: Testing each aspect in isolation is enough.** Order and count dependencies only surface when combined.

**Pitfall 14: Observation aspects cannot cause business errors.** Advice/cleanup throwing exceptions can alter the behavior the caller observes.

## 32. Design checklist before adding a new aspect

1. Which join points are selected and of what kind?
2. Which aspects already select that point?
3. Which pointcuts does the new aspect's pointcut overlap with?
4. Are there dynamic conditions changing how many aspects match based on input?
5. Is precedence guaranteed by the tool or relying on defaults?
6. Which around advices can short-circuit?
7. Which advices are allowed to call the continuation multiple times?
8. Is the return value modified?
9. Are exceptions caught, converted, or masked?
10. Does audit track **requests**, **attempts**, or **executions**?
11. Do metrics measure total outer duration or inner duration?
12. Is any event emitted redundantly by two aspects?
13. In what scope is context created and propagated?
14. Is there risk of self-invocation, recursion, or a logging loop?
15. Is there data that must not be exposed to other aspects?
16. Are there integration tests for the whole chain, error paths, and success paths?
17. Are there short-circuit and retry tests checking exact Original counts?
18. Have concurrency and async been tested where applicable?
19. Has overhead been measured with all aspects enabled?
20. Can each log/metric be explained from the exact observation boundary?

## 33. Self-check questions

### Question 1 — Pointcut intersection

A selects all executions on `PaymentService`, B selects execution of `pay`. Can a single `pay` execution be selected by both?

**Answer:** yes. However, if an outer advice blocks first, one of the inner advices might not run.

### Question 2 — Enter/exit order

A wraps outside B as around wrappers. Original succeeds. What is the typical order?

**Answer:** A enter, B enter, Original, B exit, A exit.

### Question 3 — Guard before Audit

Guard rejects without calling continuation, and Audit sits inside. Is there an Audit event?

**Answer:** typically no. To audit rejected requests, an appropriate outer boundary must be used.

### Question 4 — Retry inside Trace

Trace outside, Retry middle, Observer inside. Retry calls the inner part twice. How many times are Trace/Observer entered in the example?

**Answer:** Trace once, Observer twice, Original twice.

### Question 5 — Return transformation

Original returns 5; AddOne adds one, Double multiplies by two. Can changing order change the result?

**Answer:** yes: `AddOne(Double(5))=11`, `Double(AddOne(5))=12`.

### Question 6 — Exception conversion

Original throws E, Inner catches and returns a fallback. Will outer after-throwing definitely see E?

**Answer:** no. Outer may only see Inner's normal return.

### Question 7 — Two log lines

One request produces two logs. Did Original definitely run twice?

**Answer:** no. Two different aspects or multiple advices might have recorded events for the same execution.

### Question 8 — Call vs execution

A selects method call; B selects method execution of the same name `pay`. Are they definitely selecting the exact same join point?

**Answer:** no when the model distinguishes point kinds. These can be two related yet distinct join points.

### Question 9 — Default precedence

A is named earlier alphabetically than B. Does A definitely run before B?

**Answer:** no. Ordering must be defined by the AOP engine and tested.

### Question 10 — Retry and idempotency

An around retry calls `next` twice, and the first attempt already caused a side effect before erroring. What is the risk?

**Answer:** the side effect may be duplicated; appropriate retry, transaction, and idempotency policies are required.

### Question 11 — Timing and cache

Timing is outside Cache, and Cache returns early. Timing still records duration while Original did not run. Is this wrong?

**Answer:** no if the metric represents outer-boundary latency. If the metric is promised as Original's execution time, the measurement scope is wrong.

### Question 12 — Shared static context

A writes `currentUser` into a static variable, B reads it; two threads run concurrently. What is the risk?

**Answer:** invocation data can mix; context must have an appropriate scope with clear propagation/cleanup rules.

## 34. Conclusion

**A join point simultaneously matching multiple aspects** means multiple pointcuts select the same point in the AOP model's join point domain. To understand final behavior, you must also analyze **advice ordering, wrapper structure, dynamic conditions, continuation authority, exceptions, and permitted transformations**.

Key principles:

- **Pointcut overlap is normal**, but policies need distinct responsibilities and coordination contracts.
- **Matching does not guarantee every advice executes**, due to short-circuiting and runtime scope.
- **Precedence affects both entry and exit**, sometimes impacting results, errors, and observation scope.
- **Proceed does not automatically call Original directly**; it may traverse inner advices.
- **Retry can multiply invocations of inner advices and Original** while outer advice still runs once.
- **Exceptions and return values can be transformed across multiple layers**; each aspect observes data at its own boundary.
- **Request, attempt, advice invocation, and business execution** are units that must be distinguished when recording metrics and audit logs.
- **Do not rely on unguaranteed ordering** as a correctness condition; test the entire chain in the actual environment and mechanism.
- **Protecting data and preserving business behavior** remain responsibilities when multiple aspects interact.

**Decisive question before adding an aspect:** *If this aspect is inserted into the chain, can it block, repeat, transform, or alter what other aspects and the caller observe?*
