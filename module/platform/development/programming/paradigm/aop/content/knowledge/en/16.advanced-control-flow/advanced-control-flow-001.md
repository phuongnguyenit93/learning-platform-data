# Control-Flow Pointcuts and Dynamic Call Scope in Aspect/AOP

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects the **join points** where **advice** is applied. A pointcut condition based on method name or package is **static**: the same method can still match regardless of where it is called from. However, many requirements depend on the **active call path**. For example, measure data access **only while a checkout execution is running**, rather than measuring the same operation when run by an independent maintenance job.

That is a **dynamic control-flow pointcut**: it selects a point not only by type/signature, but also because **a selected root point is currently on the runtime call chain**. In AOP languages that support it, two familiar concepts are **`cflow(P)`** and **`cflowbelow(P)`**, where P is a pointcut selecting the **root join point**.

- `cflow(P)` typically includes the root join point P itself and the join points within the dynamic execution scope below the root.
- `cflowbelow(P)` typically selects the part **below** root P, excluding the point that opens that root itself.
- In **nested roots**, an inner root P can still belong to `cflowbelow(P)` of the **outer root P**. One must not infer that `cflowbelow` always excludes every method named root.
- A flow pointcut is only a **point-selection condition**: it **does not automatically create an aspect instance per flow**. A lifecycle policy such as `percflow`, if supported by the technology, is a different concept.

**Semantic boundary:** synchronous dynamic call flow differs from lexical scope, per-thread state, logical HTTP requests, and a correlation ID passed through an executor. The ability to select method calls, method executions, field accesses, constructors, or other points depends on the **AOP model and tooling**.

This article discusses **general basic and advanced Aspect/AOP** only. AspectJ syntax examples are explicitly noted as specific to that language, not code compiled with `javac`; the complete Java 17 example below **simulates** cflow for learning purposes without requiring an AOP weaver.

## 1. Learning Objectives

After this lesson, you will be able to explain how dynamic scope differs from static scope; determine which root/child points match `cflow` or `cflowbelow`; analyze nested/recursive calls and exceptions; combine flow conditions with join points accurately; distinguish binding, per-flow instances, and ThreadLocal; recognize proxy, weaving, and async limitations; measure performance; and design tests for both selected and non-selected paths.

## 2. Key Terms

| Concept | Role |
| --- | --- |
| **Join point** | A point in a program where the AOP model allows intervention |
| **Pointcut** | An expression or rule that selects join points |
| **Advice** | Additional behavior running before, after, or around selected points |
| **Aspect** | A unit encapsulating pointcuts, advice, and sometimes state |
| **Root pointcut P** | Selects the points that open the dynamic flow to track |
| **Dynamic scope** | The duration while the root remains present on the execution path |
| **Weaving/composition** | Combining policy with the program via compiler, bytecode, proxy, etc. |
| **`cflow(P)`** | Membership relation: currently in the flow of some P |
| **`cflowbelow(P)`** | Membership in the part below some P, excluding the corresponding root itself |
| **Binding** | Extracting data from the join point/root/context into advice if supported by the technology |
| **Instantiation policy** | Governs how many aspect instances exist; distinct from pointcut membership |

A pointcut can include a static part `execution(Repository.save(..))` and a dynamic condition `cflow(checkoutRoot)`. **The static part asks "which point?"; the dynamic part asks "within which execution path?"**.

## 3. Dynamic Call Paths Differ from Static Declaration Locations

```text
Path A:
main -> Checkout.checkout() -> Repository.reserve()
                              [in checkout flow]

Path B:
main -> MaintenanceJob.run() -> Repository.reserve()
                               [outside checkout flow]
```

In both A and B, the code `Repository.reserve` can be the exact same method, same package, and same signature. A static filter by name/package can select both, whereas the `cflow(checkoutRoot)` condition is normally **true only in A** while the root is active.

This is completely different from "a repository method located in the checkout package." A utility in another package can still be in the flow when called by checkout. Conversely, code in the checkout package can run outside the flow when called independently.

Conditions such as `within` and `withincode` in some AOP languages express **static/lexical** boundaries; they do not by themselves express the relation of a root existing on the call stack.

### 3.1. Same Name but Different Overloads

```java
void checkout(String orderId);
void checkout(String orderId, boolean dryRun);
```

These are illustrative signatures, not a standalone program. A root pointcut selecting only `checkout(String)` does not automatically create a flow when the second overload is executed. If a wildcard is used to select all overloads, you must evaluate **whether that matches the business requirement**.

### 3.2. A Root Can Be Multiple Methods

P can select multiple join points across multiple classes. If the program is executing root P1 and then calls root P2 where both satisfy P, **two P activations can be active simultaneously**. This is why a single `boolean inRoot` variable is insufficient to represent the entire relation.

## 4. Understanding `cflow(P)` Through Entry and Exit

```text
Checkout.checkout() entered   <-- Root P begins
  Validation.check()          <-- inside cflow(P)
  Repository.reserve()        <-- inside cflow(P)
  Notification.prepare()      <-- inside cflow(P)
Checkout.checkout() returns   <-- Root P ends

Repository.reserve()          <-- outside cflow(P)
```

When a root is entered according to the **join point kind P defined**, execution points underneath it can be evaluated against the flow. The root ends when the corresponding execution/call leaves scope, whether by normal return or exception unwinding.

**It does not mean "there was a checkout in the last 5 seconds."** A repository call after checkout has finished no longer belongs to that dynamic call stack.

If the root returns an incomplete `CompletableFuture`, the synchronous execution of the root may have already ended while the async work is still running. Do not assume `cflow` must persist until the future completes.

### 4.1. Exceptions

A root can throw an error. When the method leaves the call stack due to an error, the flow of that activation is no longer active on subsequent execution paths. A manual mechanism trying to simulate this must clean up state in `finally` after successfully opening the scope.

If the flag is only cleared in an after-returning branch, the flow can leak into another call when an exception occurs.

### 4.2. Nested Roots and Recursion

```text
checkout(outer)         Root P1
   -> checkout(inner)   Root P2 (inside P1)
       -> reserve()     Inside P1 and P2
   -> reserve()         Still inside P1, P2 ended
```

In recursion, P1/P2 can even be executions of **the same method** at different depths. A flow is not just a method name, but consists of **distinct activations**.

## 5. How Does `cflow` Differ from `cflowbelow`?

For **a non-nested root**:

| Join point under consideration | `cflow(P)` | `cflowbelow(P)` |
| --- | --- | --- |
| Root P itself | Yes | No |
| Child method inside root | Yes | Yes |
| Deeply nested child | Yes | Yes |
| Same child method outside root | No | No |
| Another method after root returns | No | No |

However, for **nested roots**:

```text
P(outer)
   -> P(inner)
      -> child()
```

At the **execution of P(inner)**, this point is the root of inner, but it **lies below outer**. Therefore it can satisfy `cflowbelow(P)` because the **outer root** is active. This is an important exception to the oversimplified interpretation "cflowbelow always excludes every execution named P."

For a child inside inner, both outer and inner are active activations, and the child lies below both. Yet Boolean membership **does not mean advice must run twice**. Dispatch count and instances also depend on the tool's join point/advice/instantiation model.

### 5.1. Root Boundary Depends on Join Point Kind

If P selects a **method call**, the root is the call operation on the caller side. If P selects a **method execution**, the root is the event of executing the target method body. Do not equate those two boundaries when evaluating conditions at the exact root point.

You need to verify the join point kind, which classes were woven, and which pointcuts/around advice might intercept the call before the root actually starts.

## 6. Combining Static Filters with Flow Conditions

A concrete requirement: "Log `Inventory.reserve` only when checkout is running."

Model:

```text
execution of Inventory.reserve(...)
AND
cflow(execution of Checkout.checkout(...))
```

This is **pseudocode**, not standard Java. The `execution` part selects **the child point to measure**, and `cflow` confirms its runtime context. If only `cflow(checkout)` is used without a child filter, the matched points may be broader than desired.

AND, OR, NOT operators or named pointcuts can improve readability and reuse of conditions, depending on the AOP language. Parentheses must be placed explicitly to avoid changing meaning between "A AND (B OR C)" and "(A AND B) OR C".

### 6.1. Excluding Advice Infrastructure

If advice logs events but the logger calls a method inside the pointcut, it can cause **reentrancy** and recursive logging. You should select narrow points and exclude infrastructure packages/methods that could self-trigger advice, when supported by the technology.

Do not assume `cflow` automatically protects you from advice calling back into the root/child.

### 6.2. Selecting the Right Overload, Annotation, and Access

A pointcut by the name `reserve` might match multiple overloads; an annotation condition might only match methods actually carrying that metadata; a `private` method or field access might not be a join point of the proxy mechanism in use. All of these must be verified against the **join point model**.

## 7. Illustrative AspectJ Syntax — Not Standard `javac` Java

An example **specific to the AspectJ language** (requires an AOP-aware compiler/weaver and appropriate target classes):

```java
package demo;

public aspect CheckoutFlowAspect {
    pointcut checkoutRoot():
        execution(* demo.CheckoutService.checkout(..));

    pointcut reservation():
        execution(* demo.InventoryRepository.reserve(..));

    before(): reservation() && cflow(checkoutRoot()) {
        System.out.println("reserve inside checkout");
    }
}
```

Meaning: the `before` advice is selected at `reserve` when a matching `checkout` execution is in the dynamic flow. A `reserve` call from an independent job does not satisfy the flow condition. The `..` syntax is pointcut language notation, not a Java parameter list in general contexts.

Example replacing the condition with `cflowbelow(checkoutRoot())`:

```java
package demo;

public aspect CheckoutBelowAspect {
    pointcut root():
        execution(* demo.CheckoutService.checkout(..));

    before(): execution(* demo.InventoryRepository.reserve(..))
              && cflowbelow(root()) {
        System.out.println("reserve below checkout");
    }
}
```

Because `reserve` is a join point below `checkout`, both examples can produce similar results in the simple case. To observe the difference, also test **the root itself** and a **nested root**. The two snippets above have no `main` and cannot be run directly with the `javac` command in the example below.

**There is no universal guarantee** that every AOP system accepts the syntax above or supports field/constructor/method call join points equally. Use these snippets to learn how to express the intent, not to copy verbatim into another technology without verification.

## 8. Flow-Based Filtering Does Not Mean Per-Flow Aspect Instance Creation

Suppose a singleton aspect has a field `int total` and its advice only runs under `cflow(P)`. Two different root invocations can still update **the same `total`**: `cflow` only filters advice execution.

A **per-control-flow aspect instantiation** mechanism like `percflow(P)` in supporting models can create/restore separate instances per root activation. That is **object lifecycle**, not merely Boolean membership.

| Goal to achieve | Mechanism to consider |
| --- | --- |
| Advice fires only while root is active | `cflow(P)` |
| Apply only at points below the root | `cflowbelow(P)` |
| An independent counter per root | Per-flow instance or separately managed scope |
| One total counter across all roots | Thread-safe shared counter |
| Value lives only within a single around advice call | Per-invocation local variable |
| Context across multiple threads for a logical request | Explicit propagation/lifecycle, not synchronous cflow alone |

If an outer root calls an inner root, there may be multiple instances per activation. The mechanism determining **which instance advice uses** depends on the language/tool, especially with flow-based binding; do not infer it solely from the name `cflow`.

## 9. Argument and Context Data Binding

A policy wants to know the **order ID of the checkout root** right when `reserve` runs. Concepts to separate:

- **Arguments of the current join point**: e.g., parameters passed to `reserve`.
- **Arguments of the root**: e.g., `orderId` of the `checkout` that started the flow.
- **Target/this**: object context at the join point being evaluated.
- **Flow membership**: whether a matching root is currently active.
- **Flow instance state**: state managed by an instantiation policy if supported by the technology.

Do not assume the arguments of `reserve` match `checkout`. With nested checkout, you also cannot assume a binding operation always returns the **outermost root** or **nearest root** without checking the technology's semantics.

If root values must be stored in a manual scope, keep the data **small, immutable**, and bounded in lifetime, rather than retaining entire large request/session/payload objects. Calls that throw exceptions must clean up scope properly; calls in thread pools must not use stale data.

## 10. Runnable Java 17: Modeling Root, cflowbelow, Nested Flow, and Async

**This is a pure Java 17 program simulating membership**, not an AOP compiler or automatic native `cflow` example. It uses `ThreadLocal<Deque<String>>` to store roots **explicitly opened** by `enterRoot`, making the difference between the current root and parent roots clear. The `leaf` operation simulates a child join point.

Create the file `DynamicFlowPointcutDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class DynamicFlowPointcutDemo {
    private static final ThreadLocal<Deque<String>> ROOTS =
            new ThreadLocal<>();

    static List<String> names(Deque<String> stack) {
        if (stack == null || stack.isEmpty()) {
            return List.of();
        }
        ArrayList<String> result = new ArrayList<>(stack);
        Collections.reverse(result);
        return result;
    }

    static List<String> belowNewRoot(Deque<String> stack) {
        ArrayList<String> result = new ArrayList<>(stack);
        result.remove(0); // The new root is not below itself.
        Collections.reverse(result);
        return result;
    }

    static void leaf(String name) {
        List<String> active = names(ROOTS.get());
        System.out.println("LEAF " + name
                + " cflow=" + active + " below=" + active);
    }

    static <T> T enterRoot(String name, Callable<T> body)
            throws Exception {
        Deque<String> stack = ROOTS.get();
        if (stack == null) {
            stack = new ArrayDeque<>();
            ROOTS.set(stack);
        }

        stack.push(name);
        System.out.println("ENTER " + name + " depth=" + stack.size());
        System.out.println("ROOT " + name
                + " cflow=" + names(stack)
                + " below=" + belowNewRoot(stack));

        try {
            return body.call();
        } finally {
            String removed = stack.pop();
            if (!removed.equals(name)) {
                throw new IllegalStateException("flow stack corrupted");
            }
            if (stack.isEmpty()) {
                ROOTS.remove();
            }
            System.out.println("EXIT " + name + " depth=" + stack.size());
        }
    }

    public static void main(String[] args) throws Exception {
        leaf("outside");

        enterRoot("outer", () -> {
            leaf("A");
            enterRoot("inner", () -> {
                leaf("B");
                return null;
            });
            leaf("C");
            return null;
        });

        try {
            enterRoot("error", () -> {
                leaf("throw-path");
                throw new IllegalArgumentException("stop");
            });
        } catch (IllegalArgumentException error) {
            System.out.println("CAUGHT " + error.getMessage());
        }
        leaf("after-error");

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            enterRoot("parent", () -> {
                Future<?> one = pool.submit(
                        () -> leaf("async-default"));
                one.get();

                Future<?> two = pool.submit(() -> {
                    try {
                        enterRoot("child-async", () -> {
                            leaf("async-explicit");
                            return null;
                        });
                    } catch (Exception error) {
                        throw new RuntimeException(error);
                    }
                });
                two.get();

                leaf("after-task");
                return null;
            });
        } finally {
            pool.shutdown();
        }

        System.out.println("END");
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 DynamicFlowPointcutDemo.java
java DynamicFlowPointcutDemo
```

Exact expected stdout:

```text
LEAF outside cflow=[] below=[]
ENTER outer depth=1
ROOT outer cflow=[outer] below=[]
LEAF A cflow=[outer] below=[outer]
ENTER inner depth=2
ROOT inner cflow=[outer, inner] below=[outer]
LEAF B cflow=[outer, inner] below=[outer, inner]
EXIT inner depth=1
LEAF C cflow=[outer] below=[outer]
EXIT outer depth=0
ENTER error depth=1
ROOT error cflow=[error] below=[]
LEAF throw-path cflow=[error] below=[error]
EXIT error depth=0
CAUGHT stop
LEAF after-error cflow=[] below=[]
ENTER parent depth=1
ROOT parent cflow=[parent] below=[]
LEAF async-default cflow=[] below=[]
ENTER child-async depth=1
ROOT child-async cflow=[child-async] below=[]
LEAF async-explicit cflow=[child-async] below=[child-async]
EXIT child-async depth=0
LEAF after-task cflow=[parent] below=[parent]
EXIT parent depth=0
END
```

### 10.1. Outer Root: Why Is `below` Empty?

`outer` has just started, so it belongs to its own `cflow`. However, a root is not "below itself"; there is no parent root, so `below=[]`. The point `leaf A` is called after entering outer, so it is below outer: both lists contain `outer`.

### 10.2. Inner Root: An Easily Confused Checkpoint

`ROOT inner cflow=[outer, inner] below=[outer]` means **inner is the root of the inner flow** yet still **lies below the outer flow**. `leaf B` is below both roots. After inner finishes, `leaf C` has only outer again; that is the property of restoring the outer scope.

### 10.3. When the Root Throws an Exception

`enterRoot("error")` has a `finally` block. Even though the body throws an error, it pops the root and then calls `ROOTS.remove()` when the stack is empty. Then the caller catches `stop`, and `leaf after-error` has no active flow. There is no need to wait for GC to verify this logic.

### 10.4. Different Thread and Explicit Child Root

`ExecutorService` runs `async-default` on a worker with its own ThreadLocal, so it prints `cflow=[]` even while parent on the calling thread is still active. The second task explicitly opens a **new** root `child-async` on the worker. That root **is not an automatic extension of the parent's call stack**. `Future.get()` makes the stdout order deterministic.

### 10.5. Model Limitations

The model uses explicit `enterRoot()` and manual `leaf()`; it does not weave method execution/call join points. `ThreadLocal` supports synchronous per-thread data, but does not automatically define pointcuts, does not guarantee logical request lifetime across async, and does not guarantee data is passed to an executor. Stack state is not accessed concurrently by multiple threads in this example.

## 11. Recursion and Number of Root Activations

When `checkout(3)` calls `checkout(2)`, then `checkout(1)`, three P executions can be active. A child point below level 1 can lie in the flow of all three.

That does not mean a `before` advice with condition `cflow(P)` must run **three times** at the same join point. Boolean membership is **whether a matching root exists**. How many times advice runs, how many instances it applies to, and precedence are defined by the technology.

A manual implementation using only a Boolean:

```text
enter P: inFlow = true
exit P:  inFlow = false
```

will be wrong when inner exits while outer is still active. If only membership is needed, a depth counter with `try/finally` can suffice; if names/arguments/state of each root are needed, an activation stack is more appropriate.

## 12. Limitations with Proxies, Weaving, and Self-Invocation

A **JDK dynamic proxy** typically intercepts only calls going through the **proxy object** and methods of the proxied interface. A target calling `this.inner()` can bypass interception of inner. A caller holding a reference to the raw target and calling it directly can also bypass the proxy.

This is **different** from whether a method itself lies in the dynamic call stack of the root. A helper on the same thread can read manual context, yet have no advice of its own if the proxy mechanism does not intercept it.

A weaver may select execution join points in the target's bytecode or call join points on the caller side, depending on supported point kinds and woven classes. Processing only the target's code does not automatically process all call-sites in external callers.

Three separate verification questions:

1. Does the call belong to **flow P** along the execution path?
2. Is the join point needing intervention actually **intercepted by the AOP mechanism**?
3. Is per-flow aspect data/instance **created and cleaned up properly**?

A "yes" to the first **does not automatically prove** the other two.

## 13. `ThreadLocal`, Thread Pools, and Asynchronous Propagation

A worker pool typically reuses threads. If manual code sets a `ThreadLocal` upon entering a root but forgets `remove()`, a subsequent task may read **stale** flow/context from the previous task. This is a data bug and a memory retention risk, especially when state references a request/session/payload.

Do not equate `ThreadLocal` with native `cflow`. If manually managing a per-call scope:

```text
previous = currentContext
install(newContext)
try:
    executeTask()
finally:
    restore(previous) or remove()
```

With nested scopes, you must **restore the parent**, not remove all outer state. If a task runs on another thread, capture minimal, immutable metadata (such as a correlation ID) at submission time and install a new scope on the worker when it runs; then restore/clean up afterward.

`InheritableThreadLocal` can inherit values at **thread creation time**, not provide automatic per-submit propagation for thread pools. A callback/future may complete after the synchronous root method has already returned. Copying an ID **does not mean native `cflow` extends across threads**.

If you need "the entire logical checkout including async tasks," you must define a separate lifecycle and propagation mechanism, rather than inferring it from synchronous stack relations.

## 14. Aspect Ordering and Control Flow

The position of flow-root advice relative to Cache, Authorization, and Retry can change the observed scope:

```text
FlowScope(Retry(Target))    -- one flow can span multiple attempts
Retry(FlowScope(Target))    -- can have a separate flow per attempt
```

In an around-advice model, `proceed` can run the rest of the chain. If Cache returns early **before** the root-opening point, the flow has not been formed. If the root is opened outside Cache, a logical call can still have a flow even though the target is not executed.

With retry, what matters is **whether each attempt actually passes through the root join point again**. AOP mechanisms may differ in their ability to invoke `proceed` multiple times.

Distinguish the types of metrics:

- **Logical requests**: how many requests were received;
- **Attempts**: how many attempts were made to call the target;
- **Target executions**: how many executions actually occurred;
- **Effects committed**: how many side effects the business operation produced;
- **Advice invocations**: how many times matching advice was called.

Flow pointcuts do not automatically collapse all of these into a single quantity.

## 15. Performance Optimization and Coverage

`cflow` is a runtime-dependent condition; tools can optimize the static part and then check flow state at the remaining points. Do not assume every weaver inspects a stack trace at every join point.

A good policy needs:

- A narrow root pointcut with exact signature and overload;
- An accurate child join point filter, e.g., only `Repository.reserve`;
- Avoiding accidental selection of logging/trace infrastructure that advice will call back into;
- Testing both matching and non-matching paths;
- Checking nested/recursive calls and exception cleanup;
- Benchmarking on the hot path with realistic logging/serialization;
- Verifying that the toolchain wove the intended classes/artifacts.

If `cflow(P)` stands alone and selects too many points, the cost can be larger than necessary. If the root is missed due to configuration/overload/bypassing a proxy, advice may **not run** even though the developer thinks the entire operation is guarded.

**Security note:** a guard that only runs under `cflow(checkout)` will not protect an independent path calling the effect outside checkout. Mandatory security policies need trustworthy boundaries and tests for every bypass path; do not use cflow as the sole access-control guarantee.

## 16. Testing Matrix

| Case | What must be verified |
| --- | --- |
| Child point with matching signature inside root | `cflow` condition matches |
| Same child point outside root | Does not match |
| Non-nested root P itself | `cflow` matches, `cflowbelow` does not |
| Multi-level child point under P | Both flow conditions match according to semantics |
| Root P inside another root P | Inner root can satisfy below of outer root |
| Multi-level recursion of P | Depth/activation accurate, no spurious advice multiplication |
| Root returns normally | Root scope ends |
| Root throws | Scope cleaned up, original error preserved |
| Different overload of P | Matches/does not match according to signature |
| Method call vs execution | Correct join point kind and woven code |
| Advice calls code matching pointcut | No unintended recursion or extra application |
| Proxy self-invocation / direct target | Bypass paths understood and controlled |
| Thread A submits to worker B | B does not inherit call flow from A by default |
| Thread pool reuse | No stale state remains |
| Singleton aspect using cflow | Does not falsely claim independent instance per root |
| Per-flow instantiation if supported | Per-root state separated and cleaned up properly |
| Woven artifact | Tested on actual deployment output |
| Observational advice | Preserves return/exception and effect count |

Beyond testing pointcut correctness, test **business impact**: an around advice can proceed multiple times, alter exceptions, or return a fallback, changing the number of effects from what was expected.

## 17. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Treating lexical package scope as dynamic call flow | Selects wrong call paths | Use an accurate condition on active root |
| Treating `cflowbelow` as always excluding all P executions | Overlooks nested roots | Account for outer activations |
| Using a global Boolean `inFlow` | Wrong across threads / nested roots | Depth/scope with ownership |
| Cleaning up only in after-returning | Flow leaks after exceptions | `finally` and nested restore |
| Treating `cflow` as automatically creating per-request state | Singleton state is shared | Per-flow policy or scoped state |
| Treating ThreadLocal as request scope | Worker pool retains old values | Per-task scope, `remove`/restore |
| Passing a correlation ID and claiming cflow was extended | Misinterprets call stack semantics | Separate propagation/lifecycle |
| Making the root pointcut too broad | Increases overhead, applies superfluous advice | Narrow root kind/signature |
| Not filtering child points | Can select many unintended join points | Combine with `execution`/appropriate filter |
| Confusing method call with execution | Wrong weaving on caller/target side | Check the join point model |
| Assuming proxy handles self-invocation | Missing advice on internal path | Verify call paths and references |
| Assuming cflow guards all effects | Paths outside root bypass guard | Guard trustworthy boundaries |

## 18. Exercises and Answers

**Exercise 1.** `Repository.load` runs from checkout A and a maintenance job B. The pointcut is `execution(load) AND cflow(execution(checkout))`. Which invocation matches?

**Answer:** A matches while the checkout root is active and the points are supported by the weaver; B does not because there is no checkout root on the call path.

**Exercise 2.** A non-nested root P itself is running. Compare `cflow(P)` and `cflowbelow(P)`.

**Answer:** `cflow` usually includes the root; `cflowbelow` usually excludes that root itself.

**Exercise 3.** `P(outer) -> P(inner) -> child`. At the execution of P(inner), can `cflowbelow(P)` be true?

**Answer:** Yes, because P(inner) lies below root P(outer), even though it does not lie below itself.

**Exercise 4.** Three recursive calls to P are active. Must advice `before(): child && cflow(P)` run three times on a single child execution?

**Answer:** Do not infer that. Having multiple root activations does not automatically mean multiple advice dispatches at the same join point.

**Exercise 5.** A singleton aspect has `int counter` and its advice only runs in `cflow(P)`. Does it automatically count separately per root?

**Answer:** No. A flow condition does not create separate instances. Scoped instantiation/state is needed if separate data is desired.

**Exercise 6.** Worker B executes a task submitted from a root on thread A. Is it automatically in the synchronous `cflow(P)` of A?

**Answer:** No. The task on B has its own call stack. Passing a trace ID does not automatically extend a cflow pointcut.

**Exercise 7.** Target calls `this.inner()` from an outer method intercepted by a proxy. Is separate advice on inner guaranteed to run?

**Answer:** No. Self-invocation through the target can bypass the proxy; that is a coverage issue distinct from dynamic membership on the call stack.

**Exercise 8.** To measure only `Repository.save` in the checkout flow, should you use only `cflow(checkout)` or add a save execution filter?

**Answer:** Combine both. A flow condition alone can select many more points than intended, increasing overhead.

**Exercise 9.** Root exits due to an exception, and manual context is cleaned up only in after-returning. What is the risk?

**Answer:** Stale state can persist after the error and leak into other calls. Clean up in `finally` and handle nested scopes.

**Exercise 10.** To block all side effects of a sensitive method, can you rely solely on a guard inside `cflow(checkout)`?

**Answer:** No if there are paths calling the effect outside checkout. Controls must sit at trustworthy boundaries, verified by coverage tests.

## 19. Summary

- **Dynamic control-flow pointcuts** depend on an active root on the call stack; they do not select solely by source code location.
- **`cflow(P)`** usually includes the root and child points; **`cflowbelow(P)`** selects the part below a root, though a **nested P** can lie below an outer P.
- Combine flow conditions with **exact** join point filters; distinguish method call from method execution.
- **Flow-based filtering differs from per-flow aspect instantiation**; data binding, lifecycle, and context propagation are separate contracts.
- **Nested/recursive flows** require depth/stack management and cleanup on both return and throw.
- **Executors, thread pools, and async** do not automatically continue the synchronous call stack; ThreadLocal is not request scope, and ID propagation is not native cflow.
- Test positive, negative, nested, exception, bypass, and woven-artifact cases; do not rely on cflow as the sole security guard.
