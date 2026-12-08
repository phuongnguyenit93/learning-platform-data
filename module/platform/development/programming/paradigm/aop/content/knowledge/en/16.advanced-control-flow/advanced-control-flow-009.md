# Designing Examples to Accurately Verify Control Scope in AOP

An **advanced control-flow** example in Aspect-Oriented Programming (**AOP**) must not merely print a few log lines and conclude the pointcut works. You must design an **experiment with a hypothesis, a set of observable join points, independent expected results, counterexamples, and concrete verification criteria**. Especially when using concepts like **`cflow(P)`** and **`cflowbelow(P)`**, a test with only one entrypoint and one child call easily misses bugs at the root, in recursion, exceptions, proxy boundaries, and async execution.

**Goal:** construct a minimal example small enough to explain yet rigorous enough to check **the starting point P, points below P, points outside scope, nested P's, and paths producing no join points**; thereby distinguishing control-flow semantic bugs from tool interception capability bugs.

This article presents **general** AOP without mandating a specific weaver, framework, or DSL syntax. Two Java 17 programs use explicit instrumentation and JDK dynamic proxies to verify the **stated properties**, without **pretending** plain Java natively provides all control-flow pointcuts. Each example includes run commands, deterministic stdout, and clear explanation of what is proven and what is not.

## 1. Define Precisely the "Control Scope" to Verify

Foundational concepts:
- **Join point:** a program point where AOP can intervene, such as a method call or method execution when supported by the model.
- **Pointcut:** a condition selecting join points; can use structural info, runtime args/targets, or dynamic control flow.
- **Advice:** before, after, around, or other behavior executed at matching join points.
- **Weaving:** the process of integrating advice into code, bytecode, at class load time, or via proxy/interceptor.
- **Dynamic control flow:** the relationship of executions/calls that actually occurred during an operation; depends on the stack and runtime control path.
- **P:** pointcut used to select **occurrences capable of opening the scope**.
- **Root occurrence:** an actual join point occurrence matching P.
- **Descendant/below:** a join point occurrence happening while an outer root P **is still active**.

When P is a condition matching multiple times, you cannot simply label "this method is a root so it surely isn't below." Root/below properties are relationships **between occurrences on the execution path**, not static labels on method names.

Two common conceptual selectors:

- **`cflow(P)`**: true at join point j if there is a P occurrence encompassing j itself or enclosing an execution path containing j.
- **`cflowbelow(P)`**: true at j if there is a P occurrence **outside j**, meaning j lies **below** that P occurrence, rather than being the P occurrence itself starting that scope.

Simple example:

~~~text
entry()  <- P: outer root
   |
   +--> validate()   <- below P
   +--> persist()    <- below P

unrelated()            <- outside P's scope
~~~

| Occurrence | `cflow(P)` | `cflowbelow(P)` |
| --- | --- | --- |
| Outermost root `entry()` | Yes | No |
| `validate()` below entry | Yes | Yes |
| `persist()` below entry | Yes | Yes |
| `unrelated()` after entry finishes | No | No |

**Important trap:** when `entry()` calls `entry()` itself again, the **inner** root can belong to **`cflowbelow(P)`** because it lies below the **outer** root. An example that fails to test this case is not rigorous enough.

## 2. State the Contract Before Writing Code

A good test must define six components clearly:

1. **Join point kind:** does P select method **call**, method **execution**, or a simulated proxy boundary? Do not conflate them.
2. **Root location:** which P occurrence opens the scope? Can P be called nested or recursively?
3. **Universe of observed points:** root, child, sibling, outside root, error, async; **exclude** methods that never actually ran.
4. **Reference semantics:** is root included in `cflow`? What does "below" mean? When multiple P's exist, which root is picked?
5. **Observation signal:** an event line containing occurrence kind, active ancestor depth, match result, and correlation; not just `println("advice fired")`.
6. **Pass/fail criteria:** expected values and order independent of the code under test; non-selected points must also be verified.

An example experiment contract:

~~~text
P := execution occurrence of operation root()

cflow(P):
  true at P itself and at every observable join point
  dynamically nested inside any active P occurrence.

cflowbelow(P):
  true at a join point j when there exists an active
  P ancestor distinct from the occurrence j itself.

When no P is active and j is not P, both false.
~~~

This is **semantic pseudocode**, not syntax for every AOP language. In the **method-execution** model of the self-instrumented example, we record P upon entering the body and then push the root onto the stack for child events.

**Do not jump straight from idea to code:** without agreeing on call vs. execution, a test with plausible-looking output can still verify the wrong actual condition.

## 3. Designing the Case Suite: Positive, Negative, and Boundary

A test suite should include both cases where **advice must appear** and where **advice must not appear**.

| ID | Execution path | Expectation to verify |
| --- | --- | --- |
| T0 | `outside()` with no active P | Both `cflow` and `cflowbelow` false |
| T1 | Enter outermost P | `cflow` true; `cflowbelow` false at root |
| T2 | Direct child inside P | Both true |
| T3 | Multi-level grandchild below P | Both true, even without direct call from P |
| T4 | Another P called inside outer P | Both true **at the inner P itself** |
| T5 | Child inside inner P | Both true; more than one P active |
| T6 | Return to outer P after inner P finishes | Both still true at outer P's child |
| T7 | Sibling/external path after P returns | Both false |
| T8 | Root P throws exception | Cleanup; events after root are not marked P |
| T9 | Root P short-circuits before child | No child occurrence to select |
| T10 | Unexecuted `if` branch | No event emitted for a point existing only on static diagram |
| T11 | Async worker scheduled inside P | Not automatically in caller's P call stack |
| T12 | Same method called both inside and outside P | Same signature, different membership result |
| T13 | Proxy intercepts outer, inner called on target | Advice may be missing on inner if proxy bypassed |
| T14 | Two threads running two independent flows | State P does not leak across flows |
| T15 | Advice/handler throws error | Distinguish matcher from advice kind and error path |
| T16 | Multi-level recursive root P | Inner P can still be below outer P |
| T17 | Helper/logging inside P | No accidental instrumentation causing recursion |

**Do not aim for 17 tests using 17 unconditional log lines.** Chosen cases must tie to an explicit hypothesis and independent expected result. If a join point does not exist because a branch did not run, **absence of the event is the expectation**.

## 4. What Is an Independent "Oracle"?

An **oracle** is the reference dataset/outcomes used to determine whether an implementation is correct. If a test verifies by **computing expected using the exact production function under test**, the test can fail identically alongside the code and still pass.

Error-prone example:

~~~java
// Illustrative counterexample snippet, not a standalone program.
boolean actual = matcher.isInControlFlow(event);
boolean expected = matcher.isInControlFlow(event);
assert actual == expected; // Proves nothing.
~~~

Better:
- Draw a **timeline** of P occurrences and child points.
- Construct an **expected table** before writing the matcher.
- Use **literal expectations** in tests or a separate descriptive stack oracle, rather than computing expected from the matcher.
- Verify every event by **location + expected result**, not merely total event count.
- Include **negative controls** (outside, no-execution, direct call, cross-thread).
- Verify both **order** and **invocation count** of advice when required by semantics.

In the full example below, each event receives expected booleans **written explicitly as literals at the call site**, and the test throws `AssertionError` on mismatch. This is more trustworthy than eyeing a log computed by the matcher itself and assuming it looks right.

## 5. Identifying Entry Point P and Which Children Are "Below"

An easy-to-cross-check diagram:

~~~text
Time -------------------------------------------------------->

T0       outside()                            outside -> false,false
T1       P outer enters                       outer   -> true,false
T2         child A                            child A -> true,true
T3         P inner enters                     inner   -> true,true
T4           child B                          child B -> true,true
T5         P inner exits
T6         child C                            child C -> true,true
T7       P outer exits
T8       outside()                            outside -> false,false
~~~

Two critical points:

**First:** `cflowbelow(P)` is a **relationship with an upper P occurrence**. Inner P (T3) itself is also a descendant of outer P (T1); hence `below=true` at inner root while outer P is active.

**Second:** a join point can have **multiple P ancestors**. If you want only "direct child of outer P" or "only outermost root," `cflowbelow(P)` is **insufficient**, because it also matches grandchildren and nested P's. You then need additional depth, kind, entrypoint identity, or other contract conditions.

### 5.1 Using Active Root Count Instead of a Naive Boolean

Manual state can use:
- Boolean `inRoot`: suffices for asking "is at least one P active" if cleaned up properly, yet fails to distinguish nested roots.
- Counter `activeRootDepth`: represents the number of active P occurrences.
- Stack of root IDs: preserves order and specific roots, useful when binding by nearest/outermost root is needed.

Careful: do not share a `static boolean inRoot` across multiple threads; an independent task can be falsely marked inside P while another thread runs the root.

## 6. Complete Java 17: Test Suite with Expected Literals

The program below **simulates** method-execution join point P using an explicitly instrumented `root(...)`. A `ThreadLocal<Deque<String>>` stores only P occurrences active on the **current thread**. When observing an event:
- If the event **is a new P itself**: `cflow=true` even without an ancestor P; `below=true` only if an outer P root already exists.
- If the event **is not P**: both `cflow` and `below` are true when at least one P root is active.
- If not P and no root is active: both are false.

Intentional detail: **event P is inspected before pushing itself onto the stack**. If pushed first and then `below = depth>0` were computed, the outer root would be falsely judged below! Only after inspecting the root does the code push it so children see the active root.

Each event compares against **expected depth/cflow/below written as literals**, catching discrepancies at roots, inner roots, and cleanup. The async worker **only returns a string** to main so stdout does not depend on scheduler timing.

Save as **`ControlFlowScopeVerification.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ControlFlowScopeVerification {
    private static final ThreadLocal<Deque<String>> ACTIVE =
            new ThreadLocal<>();

    static int ancestorDepth() {
        Deque<String> stack = ACTIVE.get();
        return stack == null ? 0 : stack.size();
    }

    static String inspect(
            String label,
            boolean thisEventMatchesP,
            int expectedDepth,
            boolean expectedCflow,
            boolean expectedBelow) {
        int depth = ancestorDepth();

        boolean cflow = thisEventMatchesP || depth > 0;
        boolean below = depth > 0;

        if (depth != expectedDepth
                || cflow != expectedCflow
                || below != expectedBelow) {
            throw new AssertionError("scope mismatch at " + label);
        }

        return label
                + " depth=" + depth
                + " cflow=" + cflow
                + " below=" + below;
    }

    static void event(
            String label,
            int depth,
            boolean cflow,
            boolean below) {
        System.out.println(
                inspect(label, false, depth, cflow, below));
    }

    static void root(
            String name,
            int expectedAncestors,
            boolean expectedBelow,
            Runnable body) {
        // At P occurrence: P itself has not been pushed onto stack yet.
        System.out.println(
                inspect("P:" + name, true,
                        expectedAncestors, true, expectedBelow));

        Deque<String> stack = ACTIVE.get();
        if (stack == null) {
            stack = new ArrayDeque<>();
            ACTIVE.set(stack);
        }

        stack.push(name);
        try {
            body.run();
        } finally {
            stack.pop();
            if (stack.isEmpty()) {
                ACTIVE.remove();
            }
        }
    }

    static void workerProbe(ExecutorService pool) {
        try {
            Future<String> future = pool.submit(
                    () -> inspect("async-worker", false,
                            0, false, false));
            System.out.println(future.get());
        } catch (Exception error) {
            throw new IllegalStateException(error);
        }
    }

    public static void main(String[] args) {
        event("outside-before", 0, false, false);

        ExecutorService pool =
                Executors.newSingleThreadExecutor();

        try {
            root("outer", 0, false, () -> {
                event("child:first", 1, true, true);
                root("inner", 1, true, () ->
                        event("child:inside-inner",
                                2, true, true));
                event("child:after-inner", 1, true, true);
                workerProbe(pool);
            });
        } finally {
            pool.shutdown();
        }

        event("outside-after", 0, false, false);

        // Short-circuit: root opens scope without running any child.
        root("short", 0, false, () -> {});
        event("after-short", 0, false, false);

        try {
            root("error", 0, false, () -> {
                event("child:before-error", 1, true, true);
                throw new IllegalArgumentException("boom");
            });
        } catch (IllegalArgumentException error) {
            System.out.println("CAUGHT " + error.getMessage());
        }

        event("after-error", 0, false, false);
    }
}
~~~

Compile/run with **JDK 17+**:

~~~bash
javac ControlFlowScopeVerification.java
java ControlFlowScopeVerification
~~~

Deterministic stdout:

~~~text
outside-before depth=0 cflow=false below=false
P:outer depth=0 cflow=true below=false
child:first depth=1 cflow=true below=true
P:inner depth=1 cflow=true below=true
child:inside-inner depth=2 cflow=true below=true
child:after-inner depth=1 cflow=true below=true
async-worker depth=0 cflow=false below=false
outside-after depth=0 cflow=false below=false
P:short depth=0 cflow=true below=false
after-short depth=0 cflow=false below=false
P:error depth=0 cflow=true below=false
child:before-error depth=1 cflow=true below=true
CAUGHT boom
after-error depth=0 cflow=false below=false
~~~

### 6.1 Outermost Root Case: Avoiding Off-by-One

Right at event `P:outer`, depth **before pushing P** is 0. `cflow` is true because **the event itself matches P**, whereas `below` is false because there are no P ancestors yet.

If the root were accidentally pushed into ACTIVE before evaluation, the code could conclude `below=true` for outer P. A test checking only children would miss this bug; hence testing the root is **mandatory**.

### 6.2 Nested Root Case: Do Not Exclude All P Occurrences

At `P:inner`, the stack already holds `outer`, so `depth=1`. Inner is a **new** P occurrence, yet also lies below outer P. Expected: `cflow=true`, `below=true`.

This is a **semantic-distinguishing case**: a buggy matcher like `below = depth > 0 && !matchesP` will fail the inner root case, even while passing normal outer root/leaf tests.

### 6.3 Child Inside and After Nested Root

`child:inside-inner` sees two active roots: outer and inner. `child:after-inner` sees only outer remaining after inner finishes. Both are still selected by `cflow` and `below`.

This test catches the bug of **forgetting to pop the stack when inner root exits**: `child:after-inner` would have depth 2 instead of 1. Logging only booleans would leave both true and mask the depth bug.

### 6.4 Outside and Cleanup Cases

When `outer` ends, `ACTIVE.remove()` clears thread state. Event `outside-after` has `depth=0`. Likewise, when `root("error")` throws, `finally` still pops/removes; event `after-error` must be outside scope.

**Typical bug**: clearing the marker only on success, leading a later request on a thread pool to be wrongly tagged inside the previous request's control flow.

### 6.5 Short-Circuit Case

`root("short", ...)` has the **root event**, yet an empty body with no child occurrences. You cannot demand that a `cflowbelow(P)` advice emit an event for a method that never ran. Expectation is **no `child:short` line**, rather than a child line showing `below=false`.

### 6.6 Async Case: Another Thread Does Not Automatically Inherit Dynamic Stack

`workerProbe(pool)` is called **while outer root is still active on the caller thread**, yet the callable executes on another worker. The worker lacks the caller's ACTIVE stack, so `depth=0` and both booleans are false.

This is a **per-thread dynamic stack** model. It does not forbid the application from **actively passing trace/correlation context** across async boundaries. However, **logical context propagation** is not identical to whether a method execution belongs to the same **dynamic call-stack control flow**.

### 6.7 How Far Does This Code Prove Things?

It demonstrates the **oracle and verification rules** for scope P in self-written instrumentation. It **does not prove** that:
- Java natively has an implicit `cflow/cflowbelow` pointcut.
- Any advice in any tool observes every method execution.
- Every async task lies outside every logical operation definition (tracing frameworks may define extended flow concepts).
- A `ThreadLocal` containing a root stack can replace a security context.
- The demo automatically covers all join point kinds, annotations, generics, or bypass call paths.

Testing a **real AOP mechanism** must take this diagram as the **expected table**, then configure **real pointcuts**, issue real calls, and observe corresponding advice. Do not use a simulated implementation as proof that a platform has weaving capabilities it does not support.

## 7. Second Java 17 Example: Verifying Proxy Limits, Not `cflow`

An easily misdiagnosed situation: a child is **below the root on the call stack**, yet advice placed on a proxy **does not receive the child call**. Looking only at "advice did not run" and concluding child is outside `cflow` confuses **dynamic scope** with **interception capability**.

The following JDK dynamic proxy program demonstrates this exact boundary. `Real.outer()` calls `this.inner()` on the target itself; `InvocationHandler` sees only calls **going through the proxy**.

Create the file `ProxyBoundaryVerification.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ProxyBoundaryVerification {
    interface Work {
        void outer();
        void inner();
    }

    static final class Real implements Work {
        @Override
        public void outer() {
            System.out.println("TARGET outer");
            this.inner();
        }

        @Override
        public void inner() {
            System.out.println("TARGET inner");
        }
    }

    static Work wrap(Work target) {
        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] { Work.class },
                (proxy, method, args) -> {
                    System.out.println("HANDLER " + method.getName());
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Real original = new Real();
        Work proxy = wrap(original);

        System.out.println("CASE through-proxy-outer");
        proxy.outer();

        System.out.println("CASE through-proxy-inner");
        proxy.inner();

        System.out.println("CASE direct-inner");
        original.inner();
    }
}
~~~

Run commands:

~~~bash
javac ProxyBoundaryVerification.java
java ProxyBoundaryVerification
~~~

Deterministic stdout:

~~~text
CASE through-proxy-outer
HANDLER outer
TARGET outer
TARGET inner
CASE through-proxy-inner
HANDLER inner
TARGET inner
CASE direct-inner
TARGET inner
~~~

### 7.1 Evidence of Coverage

- Via `proxy.outer()`: handler prints `HANDLER outer`, target runs outer and then **calls** inner on itself. There is no `HANDLER inner` for this call, because `this.inner()` stays on the `Real` target.
- Via `proxy.inner()`: handler sees inner.
- Via `original.inner()`: bypasses the proxy completely.

Hence: **"target inner was executed"** and **"advice in the invocation handler ran for inner"** are two different propositions.

### 7.2 Do Not Absolutize Across All Weaving Kinds

A **method-execution bytecode weaving** model can observe inner method execution even when called via `this`; a subclass proxy mechanism may have dispatch behavior different from the delegation model shown above. The example establishes only the capability of the **specific JDK interface proxy created in code**.

When designing a `cflowbelow(P)` test for an AOP tool, verify that the tool has the **capability to observe child join points** before using missing logs to infer control flow.

## 8. Call and Execution Boundaries Must Be Verified Separately

In AOP models distinguishing **method call** and **method execution**, a source operation can have two join point kinds:

~~~text
Caller.doSomething()
   |
   | CALL of Target.handle(...)
   v
Target.handle(...)
   | EXECUTION of handle
   v
 business body
~~~

If P is `call(Target.handle)`, the root is **the point issuing the call**. If P is `execution(Target.handle)`, the root is **the point executing the body**. In a simple call, the two scopes may nearly coincide, yet:
- CALL can happen without target execution starting or succeeding due to dispatch.
- EXECUTION can start from a call path invisible to the current pointcut/mechanism.
- Caller-side `this` of a call can differ from target of an execution.
- A proxy handler can add a boundary without replacing all execution join points.

A sufficiently rigorous test should record:
1. Join point kind name.
2. Declaring/target source, exact overload/descriptor.
3. Exact moment the root event is observed.
4. Whether child events actually lie inside the instrumented body.
5. Expectation when a call fails before target body begins.
6. Expectation when calling the same method via another path.

**Do not treat methods sharing a name as the same occurrence.** If `handle()` is called twice, those are two distinct execution occurrences; P may be active in one and inactive in the other.

## 9. Nesting and Recursion: Tests Must Not Have Only One P

To test `cflowbelow(P)` thoroughly, create all of:
- An **outermost** P.
- An **inner** P, called while outer P remains active.
- A child **inside inner P**.
- A child **after inner P finishes yet before outer P finishes**.
- An invocation **outside all P**.

Example with P selecting execution of `calculate(int)`:

~~~text
P calculate(2)                 <- outer P: below false
   |
   +--> P calculate(1)         <- inner P: below true
   |      |
   |      +--> leaf()          <- below true
   |
   +--> finish()               <- below true; inner has exited
~~~

A faulty matcher might:
- Compute `below=false` at every occurrence also matching P.
- Forget to decrement depth when inner P exits.
- Store only a boolean and overwrite it during recursion.
- Check only one root ID while ignoring nested roots.
- Compute depth after pushing root and use that depth to conclude outer root is below.

These bugs usually **stay hidden in tests having only outer P + one leaf**.

### 9.1 Root ID and Binding

If P binds `requestId` or a parameter value, nested P's can create multiple contexts:

~~~text
P(request=A)
   |
   +--> P(request=B)
          |
          +--> child
~~~

Child lies below both P(A) and P(B). If advice needs the root's value, decide whether it uses the **nearest root**, **outermost root**, or other semantics specified by the AOP language. Do not assume a single global `currentRequest` variable answers every case properly.

A binding test should use **two distinct values** and assert the value delivered at child, rather than only asserting `true` for membership. When security context is involved, do not use bound pointcut values as authorization proof if the source is unauthenticated.

### 9.2 Verify Both Exit and Return-to-Outer Moments

Tests recording only **when root enters** fail to prove proper cleanup. After inner P ends, outer root must remain; after outer P ends, count must return to zero. Exception paths must yield the same cleanup result as normal return paths.

With self-written instrumentation, place pop/remove in `finally`, not only in the success branch.

## 10. Designing Tests for Exceptions, Short-Circuit, and Retry

### 10.1 Exceptions

Create a child throwing an exception:

~~~text
P enters
  child throws
P finally exits
outside executes
~~~

Requirements:
- Child is a real occurrence, so prior to throwing it can lie below P.
- After P exits via exception, outside is not inside P.
- An **after-returning** advice failing to fire when a join point throws **does not prove cflow failed**; distinguish advice kind and execution branch.
- An **after-throwing** or finally-like advice has its own conditions and must not substitute for a membership matcher.

### 10.2 Short-Circuit

If around advice at P **does not invoke the continuation**, expected children inside the target body may **never occur**:

~~~text
P/around before
  deny or cache hit
return without proceed

(no business child event)
~~~

A proper test must assert **the absence of the child event**. Do not emit a fake event with `membership=false` saying "child outside P": it was never a runtime join point.

### 10.3 Retry

If around advice calls the continuation multiple times per the tool's contract, one logical request can produce **multiple target/child occurrences**. Join point count is not automatically request count. Test design must distinguish:
- Request count.
- Attempt count.
- Execution/join-point occurrence count.
- Success/failure count.
- Retry limit and side effects.

Do not blindly retry side-effecting operations just to collect more logs; apply proper idempotency/deduplication and failure policies.

### 10.4 Advice Itself Creating Join Points

Logging advice can call a formatter, exporter, or sink inside the pointcut's set. Advice then generates extra join points beneath P, potentially causing recursion. Separate infrastructure from selection scope or use guards with explicit policies for concerns **permitted** to drop logging, without skipping mandatory authorization/auditing.

## 11. Concurrency and Async: Two Different Kinds of "Flow"

In synchronous examples, dynamic cflow is usually understood along one active execution path. When `P()` submits a task to an executor:

~~~text
Thread T1                       Thread T2
P execution starts
  executor.submit(task) ---------> task starts
P execution ends                    task may continue
~~~

If the task executes on T2, **T2's stack does not automatically hold T1's P occurrence**. A `ThreadLocal` on the caller does not automatically transfer to executor workers.

Distinguish:
- **Dynamic call flow:** active call/execution path; the basis of `cflow/cflowbelow` in the usual stack sense.
- **Logical operation:** request/tracing workflow that may outlive method return.
- **Causal relationship:** task scheduled due to P, without necessarily still lying on P's dynamic stack.
- **Explicit context propagation:** correlation/trace/tenant metadata snapshots intentionally carried across tasks/networks.

A trace ID passed to a worker **does not automatically prove `cflow(P)` is true** in a pointcut language. An AOP tool may have dedicated extensions for async flow, yet you must read that mechanism's official specification before using it.

### 11.1 Important Negative Test

Create an executor worker with no active P and submit a callable while the caller is inside P. Assert worker `depth=0` in the local stack model. If a shared `static boolean inP` is used, the worker can falsely read true; this test exposes cross-thread contamination.

### 11.2 If You Need to Test Logical Context Propagation

That is **a separate test**:
1. Caller captures a safe snapshot at submission.
2. Task wrapper installs the snapshot on the worker.
3. Task runs and reads correlation context.
4. Worker restores/removes in `finally`.
5. Subsequent task sees no old context.

Do not mix conclusions from a logical-propagation test into `cflowbelow(P)` expectations **if the tool does not publish identical semantics**.

## 12. Observed Points Must Be Classified

A test trace should use a minimal schema:

~~~text
operation=checkout
joinPointKind=execution
eventId=child-2
matchesRootP=false
activePAncestors=1
expectedCflow=true
expectedBelow=true
~~~

Valuable fields:
- **eventId:** distinguishes occurrences, especially in recursion/same method names.
- **joinPointKind:** call/execution/proxy boundary.
- **matchesRootP:** whether the current occurrence satisfies P.
- **activePAncestors:** outer P occurrences still active.
- **expectedCflow/expectedBelow:** independently authored oracle.
- **actual advice hits:** when running in a real tool, which advice was entered.
- **execution thread/flow ID:** used solely to tell paths apart, never treating thread ID as user identity.

Avoid:
- Logging full `args` or payloads.
- Printing `target.toString()` without vetting data.
- Storing access tokens/credentials.
- Passing raw exception messages into audits when secrets might appear.
- Using a global mutable `currentUser` to tag events.

A root-identification test does not need PII. Use short dummy IDs and fixed event labels; results must be verifiable from plain text.

## 13. How to Run Verification Against a Real AOP Tool

Once you have a **plain Java oracle model**, to verify a real AOP system:
1. **Declare P precisely**, including call/execution kind, method signature, and scope boundary.
2. Write **controlled observational** advice without modifying args/results or policies on the first test run.
3. Build a fixture with **fixed call paths**, matching table T0–T17.
4. Record events per join point with distinct names, rather than blind counts.
5. Run and compare **both values and absent events**.
6. Verify nesting/recursion and exception cleanup.
7. Test points the mechanism cannot instrument (direct/proxy/self-call, private/static where applicable).
8. On mismatch, identify whether **matcher, weaving coverage, advice kind, runtime condition, or telemetry** caused the discrepancy.
9. Pin weaver/runtime versions when stable regression testing is needed.
10. For critical security policies, test **all entry paths** rather than relying solely on control-flow pointcuts.

**Do not pretend missing logs always mean pointcut false.** A call may bypass a proxy; an outer before advice may throw; around advice may short-circuit; a logger may be filtered or an async exporter not yet flushed.

### 13.1 Evidence-Based Diagnostic Flow

~~~text
Observed event missing
     |
     +--> Join point really executed?
     |      |
     |      +-- No: branch/short-circuit; no event expected.
     |      +-- Yes
     |           |
     |           +--> Mechanism intercepts this kind of join point?
     |                  |
     |                  +-- No: instrumentation coverage issue.
     |                  +-- Yes
     |                       |
     |                       +--> P ancestor active for this occurrence?
     |                              |
     |                              +-- No: cflow condition false.
     |                              +-- Yes
     |                                   |
     |                                   +--> cflow vs cflowbelow?
     |                                   +--> advice type/runtime filter?
     |                                   +--> logging/telemetry visible?
~~~

This is a **diagnostic flowchart**, not a default API or algorithm. The goal is avoiding editing pointcuts before knowing why an event is missing.

## 14. Misconceptions the Test Suite Must Refute

1. **"`cflow(P)` and `cflowbelow(P)` differ at every child."** False: for children below P, both are usually true; the clear difference is at the outer root.
2. **"`cflowbelow(P)` excludes every point also matching P."** False when P is nested below another P.
3. **"One root and one child suffice for verification."** False: misses nested/recursive P, exceptions, and outside cases.
4. **"Deriving expected from the exact matcher under test is fine."** The test can get both expected and actual wrong together.
5. **"No advice log means outside the flow."** Could be proxy bypass, wrong advice type, or log filter.
6. **"A method in the same class as P is in `cflow(P)`."** Dynamic flow is not lexical scope.
7. **"Static call graph edge P→child means child always runs."** Only when the call path actually executes.
8. **"One `static boolean` suffices to simulate active P JVM-wide."** Causes races and cross-thread contamination.
9. **"An inner root in recursion must be excluded from below because it matches P."** No: it is a descendant of outer P.
10. **"After an exception, the root marker stays active for the next request."** Must clean up in `finally`.
11. **"Tasks submitted inside P automatically retain `cflow(P)`."** Not by default across other workers.
12. **"Propagating trace context makes a worker a child of P on the dynamic stack."** Two different kinds of relationships.
13. **"Proxy sees outer so it surely sees self-invocation inner."** Not in every delegation model.
14. **"After-returning not running is a control-flow bug."** It may be an exception path.
15. **"Around advice did not proceed yet child must still match."** Child has no occurrence if body did not run.
16. **"Adding all child durations always equals root latency."** Double-counting occurs from nesting.
17. **"Join points with the same name are the same occurrence."** Recursion and loops create distinct occurrences.
18. **"Every AOP tool supports call and execution identically."** Actual capabilities must be checked.
19. **"A test producing right stdout once proves there are no races."** Concurrency requires dedicated testing.
20. **"Observing the root suffices to prove complete audit/security."** Entry paths bypassing the root can exist.

## 15. Checklist for Building Quality Lab Exercises

- [ ] Write a short sentence specifying **which join point kind P selects**.
- [ ] State clearly **`cflow` includes root; `cflowbelow` requires a P ancestor**.
- [ ] Build an expected table for root/child/outside before coding.
- [ ] Add **a nested/recursive P** with expected `below=true`.
- [ ] Check a child after inner P exits while outer P stays active.
- [ ] Check the same method running outside P.
- [ ] Add an unexecuted branch to confirm **no spurious events**.
- [ ] Add short-circuiting to distinguish missing join points from false pointcuts.
- [ ] Add exceptions and verify cleanup via post-root events.
- [ ] Add an async task and separate dynamic stack from logical trace.
- [ ] If using proxies, test direct-call/self-invocation boundaries.
- [ ] Assign distinct occurrence names for multiple calls to the same method.
- [ ] Write expected values independently without calling the matcher to generate expected.
- [ ] Compare **event values, sequence, hit counts, and absences** thoroughly.
- [ ] Separate **matcher problems** from **instrumentation coverage**.
- [ ] Do not treat missing after-returning on an exception as false cflow.
- [ ] Use dummy data; do not log raw args, secrets, or principals.
- [ ] Ensure Java examples have matching source/class filenames, `javac`/`java` commands, and stdout.
- [ ] Document model/weaver-dependent semantics as **limitations**, without inventing universal guarantees.
- [ ] Add bug-exposing cases into the regression suite.

## 16. Self-Check Questions

**Question 1.** An outermost P has just occurred. What are expected `cflow(P)` and `cflowbelow(P)` at that occurrence?

**Answer:** `cflow=true`, `below=false` if no other P is enclosing it.

**Question 2.** A child method runs inside P. Can both be true?

**Answer:** yes. Child lies below active root P.

**Question 3.** P recursively calls P itself. At inner P, can below be true?

**Answer:** yes. Inner P lies below outer P, even though it matches P itself.

**Question 4.** Child is called from a path outside P yet shares the same signature as a child inside P. Is it automatically in cflow?

**Answer:** no. Membership depends on execution path and active P, not method signature alone.

**Question 5.** Root exits via an exception; which test proves cleanup?

**Answer:** invoke an outside event after catching and assert `depth=0`, `cflow=false`, `below=false`.

**Question 6.** Advice is missing a log for inner in proxy delegation. Can that result prove inner is outside P?

**Answer:** no. Inner may lie below P on the call stack yet bypass the proxy via self-invocation; verify coverage.

**Question 7.** How do you test that P short-circuits properly?

**Answer:** root event is present, yet **no child occurrence** exists. Do not fabricate a dummy child event.

**Question 8.** Why must expected values be written before running the matcher?

**Answer:** to avoid the test recomputing the same buggy logic and self-confirming; the oracle must be independent.

**Question 9.** If an executor task runs on another thread while the caller is still in P, does the task automatically belong to `cflow(P)`?

**Answer:** not by default under dynamic stack semantics; passing trace context is a separate mechanism.

**Question 10.** In the Java example, why does `P:inner` have `depth=1` yet `child:inside-inner` has `depth=2`?

**Answer:** depth in events measures **the number of active P ancestors prior to the current occurrence**. Inner P has outer P as one ancestor; the child inside has both P's active.

## 17. Methodology Summary

A good example verifying **control scope** must answer three groups of questions:

1. **Semantics:** which root P is active, is the current occurrence P itself or below a P ancestor, and how do `cflow(P)` and `cflowbelow(P)` differ?
2. **Observability:** did the join point actually occur, is it supported by the weaver/proxy, and was the appropriate advice entered?
3. **Evidence:** does the independent expected table cover positive/negative/boundary cases, and do tests check exception cleanup, recursion, short-circuits, and async?

**Easy-to-remember rule:** design the **expected table first**, build a small fixture with **root–child–nested P–outside**, then add scenarios capable of **refuting faulty solutions**. An example showing only that advice fires on the happy path is never enough to prove control-flow scope is right.
