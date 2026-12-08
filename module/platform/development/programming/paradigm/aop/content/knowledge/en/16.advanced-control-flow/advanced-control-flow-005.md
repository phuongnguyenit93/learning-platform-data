# Binding Data Across Points Within the Same Context

## 1. From One Join Point to Multiple Related Join Points

In **Aspect-Oriented Programming (AOP)**, a **join point** is a point/event where the AOP model allows intervention, such as a method call or execution depending on the tool's capabilities. A **pointcut** selects matching join points; **advice** describes the behavior executed at those points.

Normally, advice processes data **of a single join point**: method name, receiver, arguments, return value, or exception. However, many cross-cutting requirements need to connect data captured at **point A** with behavior at **points B, C, D** occurring later within **the same logical context**.

For example:
- When starting to process an order, capture `orderId`.
- When calling steps `reserveInventory`, `chargePayment`, `publishEvent` beneath that flow, record traces/metrics with **the same orderId**.
- If processing order B is nested inside order A, B's join points must use ID B; after B finishes, subsequent join points of A must resume using ID A.
- When throwing an error or returning, flow state must be cleaned up so other tasks do not receive the wrong ID.

This is the topic of **binding data across points within the same context**: data at join points is no longer viewed as isolated pieces of information; it is linked by the **scope**, **identity**, and **lifetime** of a control flow.

> **Core idea:** For advice at B to use the exact data captured at A, you must determine **which context A and B belong to**, where data is **bound**, how it is **passed or looked up**, how nested and asynchronous flows are handled, and **when the data ceases to be valid**.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish binding **arguments/receiver/return/exception at one join point** from **binding across join points** in the same control flow.
2. Understand dynamic scope, control-flow pointcuts, common concepts such as `cflow`, `cflowbelow`, and per-control-flow association at a **conceptual** level, without treating one engine's syntax as universal.
3. Identify **root join point**, **descendant join points**, **context identity**, **binding key**, **scope entry/exit**, and **nested/reentrant call semantics**.
4. Design storing/looking up data using context objects, stacks, scoped advice state, or explicit propagation.
5. Understand why ThreadLocal binds only to a **thread**, not automatically representing a **logical request/async operation**.
6. Control context-mixing bugs during recursion, retries, callbacks, thread pools, cancellation, and short-circuits.
7. Avoid turning join-point-supplied data into an **authorization source** without a trusted boundary.
8. Run a **Java 17** example using JDK dynamic proxies and a context stack to demonstrate binding `flowId` across `reserve`, `charge`, nested flows, and error cleanup.
9. Build a test matrix covering scope, value binding, nested flows, errors/async, and concurrency.

This article discusses **general basic and advanced AOP**. Some techniques here are implemented in plain Java to illustrate semantics; that is not a claim that all AOP engines share the same pointcut DSL or runtime support.

## 2. "Data Binding" Has Two Levels

### 2.1. Level One: Binding of the Join Point Itself

Suppose a method:

~~~java
Receipt submit(String orderId, int quantity);
~~~

Advice at the corresponding join point might need:
- `orderId` from argument 0.
- `quantity` from argument 1.
- Method/receiver.
- `Receipt` after normal return.
- Exception if the method throws an error.

At this level, binding usually happens at **a single occurrence**. The AOP tool may expose those variables to advice via typed parameters, a context object, or reflection, depending on the tool.

Not every tool supplies full argument names, generic types, source locations, or return values at the same join point kind. **Do not confuse a tool's metadata reading capability with data guaranteed to be available in every execution model.**

### 2.2. Level Two: Binding Across Multiple Join Points

Suppose a workflow:

~~~text
Workflow.execute(orderId="ORD-7")  <-- root A
  |
  +-- Inventory.reserve(sku="SKU-2")   <-- descendant B
  |
  +-- Payment.charge(amount=100)       <-- descendant C
  |
  +-- Events.publish(type="PAID")      <-- descendant D
~~~

At B there is only `sku`, at C only `amount`, at D only `type`. All three still need `orderId="ORD-7"` from A.

If each advice only reads the arguments of the currently running join point, there is no reason B/C/D **automatically know** orderId. A linking mechanism is needed:
- Bind `orderId` on A's entry.
- Store it in the **currently active context**.
- Ensure B/C/D are associated with A only when inside the appropriate scope.
- Look up data by identity/scope.
- Exit scope and clean up when A finishes.

When designing, distinguish **business data that must flow through APIs** from **observability/correlation metadata**. If `orderId` determines transaction correctness, passing it explicitly in domain APIs can be more reliable than a hidden context.

## 3. What Are Control Flow and "Same Context"?

**Control flow** can be understood as the chain/graph of execution steps linked by starting an operation. In a synchronous call stack, this is usually close to "calls occurring while the root method is active." In callback/async systems, however, a **logical operation** may continue after the root method has returned or across different threads.

Concepts to separate:

| Concept | Meaning | Confusion risk |
| --- | --- | --- |
| **Root join point** | Event starting the scope to track. | Not every call to root creates a new context if policy differs. |
| **Descendant join point** | Point occurring in the flow linked to root. | Does not necessarily mean same thread in async systems. |
| **Dynamic scope** | Context effective during a specific execution interval. | Not lexical scope of source code. |
| **Flow identity** | ID identifying a logical operation. | One thread processes many sequential operations. |
| **Context frame** | Data tied to one flow entry, including ID and metadata. | Must be kept separate when nested/reentrant. |
| **Association rule** | Condition that B belongs to flow A. | Cannot be inferred solely from method or class names. |
| **Lifetime** | When entry creates, exit cleans up, task completes. | Method return differs from async completion. |
| **Propagation** | How context transfers across calls/threads/queues. | `ThreadLocal` does not cross async boundaries automatically. |

### 3.1. Dynamic Scope Differs from Lexical Scope

**Lexical scope** relates to where code, blocks, and variables are written in source. **Dynamic scope** relates to the flow **actually executing** at runtime.

A helper method declared in an independent class can still run inside flow A and use A's correlation. Conversely, a method with the same name running outside A **must not automatically receive** A's context.

### 3.2. Same Thread Does Not Prove Same Flow

A worker thread processes request A, then is reused for request B. If A's context was not cleaned up, B can mistakenly pick up A's orderId. This is a **context bleed** bug. Hence flow cannot be defined as "everything occurring on the same thread forever."

### 3.3. Same Flow Can Span Multiple Threads

An operation calling `submitAsync` may run a task on an executor and a callback on another worker. Logical flow can preserve the same ID across stages, yet the caller's ThreadLocal is not automatically transferred to the worker. **Propagating context per task** is what preserves proper binding.

### 3.4. Call Paths Bypassing Proxies Can Drop Binding at Observed Points

If the engine only intercepts proxy invocations, a target calling `this.step()` may not generate an event for the handler. Even though the context remains active, the corresponding advice **does not run** at that step. Separate **scope existence** from **actually intercepted join points**.

## 4. Types of Control-Flow Pointcuts and Contextual Binding

Some advanced AOP models use the **control-flow pointcut** concept:
- Selecting points occurring **in the control flow** of a root point.
- In some languages/tools, distinguishing **including the root** from **only points below the root**.
- Binding data from the root into advice applied to join points appearing below.
- Some models offer **per-control-flow** instantiation scope so related occurrences share the same aspect state.

Names encountered in AOP literature are `cflow` and `cflowbelow`. **They are mentioned as concepts**, not universal syntax supported by all AOP tools. Exact semantics regarding root, call/execution join points, data binding, nested flows, precedence, and optimizations depend on the engine.

### 4.1. Why Distinguish Including Root vs. Descendants Only?

Suppose root is `execute(orderId)`:
- If scope binding includes the root, advice can apply right at `execute`.
- If applied only **below the root**, advice is selected at `reserve`, `charge`, etc., but does not select the root via that control-flow condition itself.

This distinction matters to avoid double-recording root metrics or running policies at the root when intended only for child steps.

### 4.2. Join Point Kind Still Determines Data Binding

A **method-call join point** may see caller/receiver per the call-site model. A **method-execution join point** occurs when the method body begins, observing target receiver and arguments at execution. Engines differ in join point kinds and `this`/`target` semantics.

Do not assume:
- `this` at a call point is always the target object.
- Root arguments are available to all descendants by magic.
- Root return value is available before the root finishes.
- A pointcut matched by method name suffices to infer flow identity.

### 4.3. Data at the Root Can Be Held in Aspect State

Conceptual model:

~~~text
Root enter (orderId)
    |
    +--> create FlowContext(orderId, id, startTime)
            |
            +--> Descendant B advice: currentContext.orderId
            +--> Descendant C advice: currentContext.orderId
            +--> Descendant D advice: currentContext.orderId
    |
Root exit (normal / throw)
    |
    +--> pop/close FlowContext
~~~

If the context object holds mutable fields, specify whether it is used on one thread, multiple threads, or multiple nested calls. Do not pick a shared singleton field `currentOrderId` to represent data for all concurrent flows.

## 5. Which Data Should Be Bound Across Join Points?

Not everything received should be propagated across the entire flow.

| Data kind | Example | Note |
| --- | --- | --- |
| **Correlation ID** | `operationId` or `traceId`. | Can cross boundaries; constrain length and format. |
| **Business identifier** | `orderId`, `customerId`. | Does not replace validation/authorization. |
| **Authenticated policy** | Tenant ID established by trusted entrypoint. | Must preserve trust boundary, prevent spoofing. |
| **Timestamp** | `startedNanos`, deadline. | Monotonic time for durations within the same JVM. |
| **Attempt number** | Current retry attempt. | Distinguish per-attempt from per-logical-operation. |
| **Result of previous step** | Status from reserve to annotate charge. | If affecting correctness, prefer explicit API/domain dataflow. |
| **Error context** | Failure type, stage name. | Avoid retaining Throwables/stacks/args long-term. |
| **Resource handle** | Transaction/lock/stream. | Requires very strict owner, scope, and concurrency contract. |
| **Baggage/metadata** | Locale, trace tags. | Bounded size, do not expose secrets. |

### 5.1. Correlation Differs from Access Rights

If a caller can choose `traceId="admin"`, that ID does not prove the caller is an admin. Similarly, `orderId` in logs does not prove permission to read/write that order.

An aspect binding data for observability **does not automatically create a trusted security context**. Principal/tenant must come from authentication/trusted boundaries, be verified, and propagate across controlled points.

### 5.2. Do Not Put Secrets in Global Context

If context holds access tokens, raw payment details, or large request objects, it can be logged, captured by callbacks, or retained in registries longer than intended. Use **safe IDs, minimal immutable snapshots, masking, and TTLs**.

### 5.3. Immutable Data Is a Good Default

A context such as `record FlowId(String value)` or a record storing a verified correlation ID/tenant helps reduce races. State that needs incrementing or mutation across join points should have clear ownership and synchronization. Avoid turning the entire context into an uncontrolled mutable `Map<String,Object>` when a typed schema can be designed.

## 6. Binding Model: Capture → Associate → Read → Close

A reliable workflow has four stages:

1. **Capture at A:** read data from the root occurrence, validate its form, and establish flow identity.
2. **Associate:** create a context frame or pick an existing context according to nested/reentrancy policy.
3. **Read at B/C/D:** verify the join point belongs to the right scope, look up the right context, and use data without reckless mutation.
4. **Close:** when the root scope ends per published semantics, pop/restore context and clean up resources, even on error.

An additional step often needed with async is **propagate** a context snapshot intentionally from parent task to child task, then close/restore at each worker boundary.

### 6.1. Validation at the Root

If the root receives `orderId=null`, decide:
- Reject the operation before opening context?
- Generate a separate internal correlation ID while keeping domain ID nullable?
- Return an explicit failure?

Do not silently turn `null` into `"unknown"` and let business policies treat it as a valid orderId.

### 6.2. Association Key

Do not use a plain string ID as proof that "two operations are one flow": two invocations can have the same orderId yet be two independent attempts. Often a **flow occurrence ID** distinct from the domain `orderId` is required.

### 6.3. Do Not Read Out-of-Scope Context

Advice at a descendant can:
- **Reject** if no context exists (when binding is mandatory).
- **Skip instrumentation** if context is optional observability.
- Create a new context if the contract permits (but avoid turning every helper into a root).

The policy must be explicit, testable, and never silently borrow context from a previous request.

## 7. Nested Flows, Recursion, and Context Stack

Flow A can open flow B before A finishes:

~~~text
A begin / context A
  A.step1             -> A
  B begin / context B
    B.step1           -> B
  B end / pop B
  A.step2             -> A (must restore)
A end / pop A
~~~

If using a global field `currentId`, B overwrites A. After B ends, A.step2 may be labeled B. If using a `ThreadLocal<String>` without saving the previous value before entering B, the same bug happens on the **same thread**.

### 7.1. Stack Instead of a Single Current Slot

A **stack of frames** enables:
- Pushing a new context when entering a nested scope.
- Reading the top frame for an "innermost wins" policy.
- Popping on exit and restoring the parent.
- Reading ancestors when a policy needs to observe the outer flow too.
- Cleaning up ThreadLocal when the stack is empty.

Not every use case needs a stack: if an API forbids nested operations, it can reject right at B's entry. However, a model supporting nesting must **specify clearly whether B is independent or inherits A**.

### 7.2. Innermost vs. Ancestor Semantics

When B is inside A:
- **Innermost binding:** B.step uses ID B, A.step after B uses A.
- **Ancestor binding:** a cross-cutting observer of A may still want to observe B.step as work belonging to top-level flow A.
- **All active flows:** advice may need both A and B for a tracing span tree.

These are different policies. There is no single universal "current context" right for every concern. You can store a parent pointer or a scoped stack snapshot as needed.

### 7.3. Recursion

If `process(id)` recursively calls `process(id)`, two occurrences can share the same **domain ID** yet be two distinct frames. Keying by string `id` will not distinguish recursion levels. A scope design can:
- Create a new frame per occurrence.
- Share the same logical frame when recursion is defined as one operation.
- Attach a child frame carrying parent ID and depth.

Specify this upfront before writing advice.

### 7.4. Exceptions Must Restore Parent Context

If B throws an exception, B's `finally` must still pop B. If A catches B's error and continues, A.step2 must read context A, not B. If A also throws outward, A's `finally` must pop A. This is why scope APIs typically require a `try/finally` boundary.

## 8. Reentrancy, Retry, and Scope Association

### 8.1. Advice Can Trigger Another Join Point

For example, advice records metrics by calling `MetricsExporter.record()`, and the pointcut also selects `record`. A correct context stack alone does not stop **instrumentation recursion**. Exclude instrumentation points or use a scoped guard with cleanup.

### 8.2. Retries Create Repeated Points Within One Flow

A `charge` operation may be retried three times:
- **Logical flow ID** stays the same.
- **Attempt ID** must differ if measuring individual attempts.
- Data from a previous attempt must not overwrite logical flow data out of scope.

A good design uses two layers:
- Flow context: `operationId`, `tenantId`, `deadline`.
- Attempt context: `attemptNumber`, `startedNanos`, `failureType`.

If a metrics aspect sits inside retry, it can run per attempt; if outside retry, it can measure one logical operation. Ordering must be explicit, not inferred from class names.

### 8.3. Do Not Call Continuation Multiple Times Unless Supported by Engine

Some around-advice models allow calling `proceed` multiple times, while others have restrictions. Do not assume every AOP engine implements retry by re-invoking the continuation like a free function.

Even when technically permitted, the business operation must have appropriate idempotency/attempt semantics.

## 9. Runnable Java 17: Binding Flow ID Between Reserve and Charge

The following example intentionally uses **plain Java** to illustrate control-flow data binding without relying on a specific AOP engine:

- `FlowScope.run(flowId, action)` represents **the root point opening context**.
- `FlowScope` uses `ThreadLocal<Deque<Frame>>` to manage the synchronous flow context stack.
- `Steps` is an interface for two steps: `reserve` and `charge`.
- A JDK dynamic proxy intercepts each call through the proxy, reads the **top context frame**, increments step count, and logs including `flowId`.
- `run("A")` opens flow A, then `run("B")` nests inside A: B uses ID B, and returning to A restores ID A.
- Flow C throws an error from target: `finally` still pops the context.
- Calling the proxy when no flow is active is rejected rather than borrowing leftover context.

Create the file **`FlowDataBindingDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.ArrayDeque;
import java.util.Deque;

public class FlowDataBindingDemo {
    interface Steps {
        void reserve(String sku);
        void charge(int amount);
    }

    static final class Target implements Steps {
        @Override
        public void reserve(String sku) {
            System.out.println("TARGET reserve " + sku);
            if ("FAIL".equals(sku)) {
                throw new IllegalArgumentException("reservation failed");
            }
        }

        @Override
        public void charge(int amount) {
            System.out.println("TARGET charge " + amount);
        }
    }

    static final class FlowScope {
        static final class Frame {
            final String flowId;
            int steps;

            Frame(String flowId) {
                this.flowId = flowId;
            }
        }

        private static final ThreadLocal<Deque<Frame>> ACTIVE =
                new ThreadLocal<>();

        static Frame requireCurrent() {
            Deque<Frame> stack = ACTIVE.get();
            if (stack == null || stack.isEmpty()) {
                throw new IllegalStateException("no active flow");
            }
            return stack.peek();
        }

        static void run(String flowId, Runnable action) {
            if (flowId == null || flowId.isBlank()) {
                throw new IllegalArgumentException("invalid flow ID");
            }
            Deque<Frame> stack = ACTIVE.get();
            if (stack == null) {
                stack = new ArrayDeque<>();
                ACTIVE.set(stack);
            }

            Frame frame = new Frame(flowId);
            stack.push(frame);
            System.out.println("BEGIN " + flowId);
            try {
                action.run();
            } finally {
                Frame popped = stack.pop();
                System.out.println("END " + popped.flowId
                        + " steps=" + popped.steps);
                if (stack.isEmpty()) {
                    ACTIVE.remove();
                }
            }
        }
    }

    static Steps observed(Steps target) {
        return (Steps) Proxy.newProxyInstance(
                Steps.class.getClassLoader(),
                new Class<?>[] { Steps.class },
                (proxy, method, args) -> {
                    FlowScope.Frame frame = FlowScope.requireCurrent();
                    int step = ++frame.steps;
                    System.out.println("BIND " + frame.flowId + " "
                            + method.getName() + " arg=" + args[0]
                            + " step=" + step);
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException wrapped) {
                        throw wrapped.getCause();
                    }
                }
        );
    }

    public static void main(String[] args) {
        Steps steps = observed(new Target());

        FlowScope.run("A", () -> {
            steps.reserve("SKU-A");
            FlowScope.run("B", () -> steps.charge(20));
            steps.charge(10);
        });

        try {
            FlowScope.run("C", () -> steps.reserve("FAIL"));
        } catch (IllegalArgumentException failure) {
            System.out.println("FLOW failed " + failure.getMessage());
        }

        try {
            steps.charge(5);
        } catch (IllegalStateException failure) {
            System.out.println("OUTSIDE blocked " + failure.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac FlowDataBindingDemo.java
java FlowDataBindingDemo
~~~

**Expected stdout, exact in order for this sequential example:**

~~~text
BEGIN A
BIND A reserve arg=SKU-A step=1
TARGET reserve SKU-A
BEGIN B
BIND B charge arg=20 step=1
TARGET charge 20
END B steps=1
BIND A charge arg=10 step=2
TARGET charge 10
END A steps=2
BEGIN C
BIND C reserve arg=FAIL step=1
TARGET reserve FAIL
END C steps=1
FLOW failed reservation failed
OUTSIDE blocked no active flow
~~~

### 9.1. What Is Bound at Root A?

`FlowScope.run("A")` creates `Frame(flowId="A", steps=0)` and pushes it onto the thread's stack. Root is an **explicit scope-creating API** in the demo. A control-flow AOP engine can play a similar role via advice at the root join point if supported.

At `steps.reserve("SKU-A")`, target receives only SKU-A; the proxy advice looks up `Frame` and binds ID A into the log. `reserve` never magically receives a `flowId` parameter in its signature.

### 9.2. Why Does Nested B Not Cause A to Lose Its ID?

Upon entering `FlowScope.run("B")`, the stack currently holds A. Pushing B makes B the top frame; `charge(20)` uses B and B's step increments to 1. When B exits, `finally` pops B; A returns to top, so `charge(10)` uses A and A's step increments from 1 to 2.

**The key value is not just the ID**, but a **context occurrence** with an independent lifecycle.

### 9.3. Why Do Errors Not Leak Context C Outside?

`reserve("FAIL")` executes the target and throws `IllegalArgumentException`. Reflective invocation wraps the error in `InvocationTargetException`; the proxy handler unwraps the cause and rethrows it. `FlowScope.run` still enters `finally`, pops C, and calls `ACTIVE.remove()` when the stack becomes empty. The caller prints `FLOW failed reservation failed`.

Without cleanup, a call after flow C could mistakenly receive ID C; the example shows that once the flow closes, the proxy rejects `charge(5)` with `no active flow`.

### 9.4. Step Count Is Per-Frame State, Not a Global Counter

A has two steps, B has one, C has one. The `steps` field belongs to the **Frame** of the current flow, not a shared static field `currentSteps`. Thus a nested flow does not overwrite the parent's counter.

**Limitation:** mutable Frame is safe only under the assumption the demo runs synchronously on a single thread. If the same logical frame is shared across multiple threads, `++frame.steps` is not thread-safe; appropriate synchronization or aggregation is needed.

### 9.5. What Does the Demo Prove and What Does It Not Prove?

**Can conclude:**
- A root scope can supply data to advice of other join points.
- A context stack supports nested flows and parent restoration.
- `finally` is needed for cleanup on errors.
- A proxy can enrich logs with flow ID even when the target method does not take that ID.
- Without an active flow, policy can reject rather than using a stale ID.

**Cannot conclude:**
- Every AOP engine has `cflow` pointcut syntax.
- ThreadLocal automatically propagates across executors, HTTP clients, or message brokers.
- Direct target calls and self-invocations are always visible to a proxy handler.
- Flow ID is a principal/security authorization token.
- A mutable Frame can be unconditionally shared across multiple threads.
- Context binding automatically resolves target transaction/rollback.
- The JDK proxy in the example automatically weaves method bodies.

## 10. Ways to Carry Context from A to B

### 10.1. Passing Explicitly via Parameters

~~~java
// Illustrative code, not a standalone program.
void reserve(String orderId, String sku);
void charge(String orderId, int amount);
~~~

Advantages:
- Data dependencies are visible in the API.
- Compiler and tests see required arguments.
- Easy to pass across threads, queues, and remote boundaries via controlled serialization.
- Avoids hidden ambient state.

Trade-offs:
- Many methods must pass parameters they do not use in business logic.
- Some observability metadata can bloat domain APIs unnecessarily.

**Recommendation:** For data determining correctness or security, usually prefer explicit API/message contracts or a trusted context service with a clear contract, rather than relying solely on hidden interception.

### 10.2. Per-Control-Flow Aspect State

An engine supporting flow-scoped instantiation/association can hold `orderId` in an aspect object dedicated to the flow occurrence. Descendant advice looks up the corresponding aspect instance.

Advantage: directly models "one context per flow." However:
- Support depends on the engine.
- Needs clear cleanup/association identity.
- Nested flows can create multiple instances.
- Async propagation is not free automatically.
- Memory retention if the lifecycle owner retains state unexpectedly.

### 10.3. ThreadLocal Scope Stack

As in the demo: good for synchronous stack-scoped context on the same thread. Requires:
- `try/finally` on both success/failure.
- Proper push/pop or save/restore when nested.
- Removing on root exit to avoid thread pool bleed.
- Not using as long-lived storage for pending tasks.
- Not treating IDs from untrusted input as principals.

### 10.4. Scoped Contextual API

Some environments offer scoped context abstractions or dedicated context propagation. The idea is creating a scope for a callback/task and restoring the previous scope without adding parameters to every method. **Exact capabilities and lifetimes depend on the platform**; do not assume a synchronous lexical scope context follows arbitrary async callbacks automatically.

### 10.5. Message Headers / Trace Propagation

Across queue or RPC boundaries, a correlation ID and small metadata set can be sent via headers/payloads. The receiver must:
- Validate format and trust level.
- Decide whether to accept/create a flow ID.
- Avoid transmitting secrets arbitrarily.
- Install scope during consumer execution.
- Clean up after message handling.
- Account for retries and message redelivery.

That is propagation **by data**, distinct from in-process `ThreadLocal`.

## 11. Asynchronous Execution: A Logical Flow May No Longer Be on the Call Stack

Scenario:

~~~text
Thread T1: Root A enters
           creates future/task
           root method returns
Thread T2: task executes B
Thread T3: callback executes C
~~~

If a control-flow pointcut is defined strictly by the synchronous call stack, B/C may **no longer lie in the dynamic scope** of root A at runtime. To keep using the same correlation, there must be **rules connecting logical tasks**.

### 11.1. Capture/Restore Per Task

Pattern:
1. At task creation, capture an immutable snapshot of verified ID/tenant/trace metadata.
2. Carry the snapshot via a task wrapper or message.
3. When the worker starts, open a context scope with the snapshot.
4. Run the task.
5. In `finally`, restore/remove the worker's previous context.
6. If the task spawns further tasks, decide whether to propagate or create a child span/flow.

Do not copy the live mutable stack used by the parent thread and share it across threads without concurrency analysis. Use an **immutable parent snapshot** plus separate child frames, or a thread-safe mechanism designed for logical-flow semantics.

### 11.2. Context Is Not Equivalent to a ThreadLocal Snapshot

`ThreadLocal` is a mechanism to access state from the **current thread**. A context snapshot is standalone data that can be explicitly passed. Confusing the two leads to:
- Async callbacks not seeing the data.
- Reused workers keeping stale data.
- Concurrent tasks mutating the same mutable frame.
- Cleanup on another thread failing to clear the original thread's ThreadLocal.

### 11.3. Returning a Handle Differs from Completion

If the root method returns `CompletionStage<T>`, the **method invocation scope** ends when returning the handle, whereas the **logical operation** may continue until completion. To record duration through task completion, an immutable snapshot and callback observer can live until the stage becomes terminal. Do not hold the caller's ThreadLocal open indefinitely waiting on the stage.

### 11.4. Cancellation, Timeout, and Context Cleanup

A cancelled/timed-out task does not mean remote side effects stopped. If a registry holds flow states for pending tasks, it needs owners, deadlines, cleanup on terminal events, and bounded entry counts. A timeout observer does not automatically guarantee context isn't still retained by another reachable callback/worker.

## 12. Thread Pools, Nested Scope, and Avoiding Context Bleed

A thread pool can run A then B on the same worker:

~~~text
T1 starts A -> context=A
T1 ends A   -> context removed
T1 starts B -> context=B (not A)
~~~

If advice only sets context without restoring/removing it, B may log under A. This is not merely telemetry inaccuracy, but can **leak tenant/user data** if a policy mistakenly makes decisions from that context.

### 12.1. Restore Previous Context, Do Not Unconditionally Remove

In a nested scope, after B closes, A is still active. If B always calls `ThreadLocal.remove()` without restoring A, advice in A after B loses its association. A stack or save-previous semantics is required.

### 12.2. Testing with a Single-Thread Executor

To detect bleed, use a single-thread executor and two sequential tasks:
- Task A opens context then intentionally throws an error.
- Task B checks at its start that it does not see A's context.
- If B has its own context, verify B receives ID B properly.

Using two random threads can hide the bug because task B might not land on worker T1.

### 12.3. Context Propagation Must Be Bounded

Do not propagate entire request objects, access tokens, Throwables, and mutable object graphs just to log a correlation ID. The more data carried along, the greater the risk of memory retention and privacy leakage.

## 13. By Which Criteria Are Join Points Identified as Sharing a Flow?

Do not rely solely on **method name** or **target object**:
- The same method can be called by multiple flows.
- The same singleton target serves multiple users concurrently.
- One flow can call multiple targets.
- One target can logically belong to both parent flow and child flow.
- One operation ID can repeat across retries/redelivery.
- One thread can be reused across many operations.

Criteria that typically must work together:
- **Flow occurrence identity** created by the root.
- **Scope entry/exit** defining lifetime.
- **Parent-child relationship** on nesting or async task forking.
- **Receiver/arguments** of the current join point.
- **Pointcut matching** defining which event kinds are intercepted.
- **Trust boundary** for security-sensitive fields.
- **Explicit propagation** across async/network.

### 13.1. "Same Context" Does Not Mean Every Advice Shares Every Field

Tracing wants parent/child span IDs; metrics want aggregation by logical operation; authorization needs verified principals; transaction management needs its own resource ownership and propagation semantics. Do not build one untyped context object with every field and let every aspect mutate it freely.

### 13.2. Key Collision and Nested Identity

Two flows sharing `orderId` should not automatically merge into the same state map. To associate by **logical operation**, use a distinct unique occurrence/correlation ID; `orderId` is a **domain attribute**. Aggregating metrics by orderId is a different grouping operation and requires cardinality bounds.

## 14. Data Binding with Returns and Exceptions Occurs at Different Times

Root arguments and receiver are usually available before the body runs. The return value appears only when the method returns normally; an exception can appear on throw. Descendant B occurs **before the root completes**, so advice at B cannot assume access to A's final return value.

### 14.1. Early Data Binding

If B needs `orderId` from root args, capture it on entry and store it in the flow frame. Do not wait for root after-returning hoping B inside the body already got that value.

### 14.2. Binding Data from a Previous Step

If `reserve` returns `reservationId` and then `charge` needs that ID, there are two options:
- **Pass `reservationId` explicitly** through the domain API.
- Attach it to a typed, owned flow context, if policy allows.

Because this is a **business dependency**, explicit passing usually benefits correctness, transaction tests, and running across threads. Hidden context is better suited for correlation metadata or cross-cutting concerns.

### 14.3. After-Throwing and Internally Caught Errors

If B throws an error that root A catches and recovers with a fallback, A's after-throwing advice may never see B's error. To record attempt failures, observe at B or in a scope receiving the exception before it is caught.

A flow context can hold failure metadata, yet an old exception must not cause the rest of A that succeeds afterward to be falsely tagged "failed." Separate **attempt-level** from **final logical outcome**.

## 15. Preserving Data Types and Binding Meaning

### 15.1. Identifiers Must Be Typed/Validated

A shared `Map<String,Object>` using `"id"` easily confuses orderId with traceId or tenantId. Use typed context fields or value objects to prevent accidental casting or overwriting.

### 15.2. Do Not Turn Absence into Success

If no context exists, returning `"unknown"` may suit a logger, yet must not carry the meaning of a verified business ID. If an ID is mandatory, reject with a clear error. If optional, record absence transparently.

### 15.3. Advice Results Must Not Alter Behavior Unintentionally

Advice that only enriches logs with flowId should return the target's exact result, propagate the original exception, and avoid mutating arguments, unless a transformation policy is explicitly declared. If advice short-circuits or retries, target execution counts can change and must be tested.

### 15.4. Do Not Turn Exceptions into Fake Values

A method returning `int` may validly return `0`. If advice loses context and returns 0 instead of reporting an error, the caller may believe the operation succeeded with result 0. Binding failure differs from a business result.

### 15.5. Mutable Context and Concurrent Data

If multiple threads update a shared counter in a flow context, `count++` is not atomic. Local per-thread frames isolate state yet do not automatically aggregate correctly when a logical flow branches. Explicit merge contracts and synchronization primitives are required.

## 16. Security Boundaries and Context Trustworthiness

### 16.1. Correlation Metadata Is Not Authorization

A `tenantId` sent via a client header can be forged. If an aspect extracts tenantId from a header and lets all descendant advice use it as verified truth, the app risks cross-tenant access.

Proper design requires:
1. Authenticating at a trusted entrypoint.
2. Determining authorized principal/tenant.
3. Creating a trusted context snapshot.
4. Propagating only minimal necessary fields.
5. Preventing untrusted data from overwriting trusted fields in descendants.
6. Enforcing security invariants at appropriate boundaries, including proxy-bypass paths.

### 16.2. Do Not Let Aspects "Replace" Domain Validation

Log advice having `orderId` does not prove `charge` or `ship` steps are permitted to operate on that order. Domain/service layers must still enforce ownership, state, and transaction invariants.

### 16.3. Do Not Log Secrets

When binding arguments at join points, it is easy to accidentally log tokens, passwords, card numbers, or sensitive payloads. Select controlled fields, apply masking, and enforce bounded sizes. Avoid turning context into a table storing all invocation arguments/results.

### 16.4. Context Injection from External Systems

Over messaging/RPC, if accepting trace headers from callers, separate **external correlation** from **internal authoritative identity**. Not every format-valid trace ID is proof of authenticity; trust policies must be independent of observability.

## 17. Multiple Aspects Sharing Context: Designing Ownership and Precedence

Suppose there are:
- Root binder creating context.
- Trace advice reading flowId.
- Metrics advice reading attemptId.
- Security advice reading trusted principal.
- Error advice recording outcome.

If advice ordering is unclear or scope ownership is undefined, you can run into:
- Trace running before binder creates the frame.
- Metrics reading attemptId after retry already popped attempt context.
- Security reading an untrusted field overwritten later.
- Error observer closing scope before outer advice reads final outcome.
- Cleanup running twice causing stack underflow.

### 17.1. Define the Lifecycle Owner

One component should bear explicit responsibility for opening/closing the root scope. Descendants primarily **read** or create child contexts under policy coordination, rather than arbitrarily popping the root frame.

### 17.2. Precedence Matching Actual Requirements

If the binder is the outer advice wrapping descendants, it must create context **before** descendants run and close **after** they finish synchronous scope.

~~~text
FlowBinder.before
  -> Trace.before
     -> Step target
     <- Trace.after
FlowBinder.finally: close
~~~

This is a semantic diagram, not universal ordering syntax across every AOP engine. With async tasks, the binder needs a separate completion/propagation plan.

### 17.3. Do Not Rely on Accidental Classpath/Order

Registration order, classloader discovery, or class names are not universal precedence contracts. If the engine offers ordering primitives, declare them explicitly and integration-test the effective order.

## 18. Cost and Limitations of Control-Flow Matching

Selecting join points based on call stack/dynamic flow can incur extra cost compared to static method signature checks:
- Tracking root entry/exit.
- Looking up scope/current frame at descendants.
- Managing nested stacks or associations.
- Carrying context across async.
- Creating labels and recording metadata for many events.
- Combining with other pointcuts in large advisor chains.

Do not guess a single overhead number across all engines. Benchmark on real artifacts/runtimes and choose the right granularity:
- Bind only join points needing correlation.
- Carry only minimal fields.
- Avoid deep stack walks or repeated reflection when metadata can be cached safely.
- Avoid logging per item if cardinality/throughput is unsuitable.
- Do not capture large Throwables/arguments in long-lived contexts.

### 18.1. When Are Explicit Arguments Better?

If `orderId` is needed by only two domain methods, passing a parameter can be clearer, faster, and easier to test than hidden flow context. If a concern cuts across dozens of services needing trace correlation without polluting business methods solely for logging, a scoped context can make sense.

Do not pick AOP just to avoid writing a parameter; pick it when there is a **cross-cutting boundary** and an explicit propagation contract.

## 19. Cross-Join-Point Data Binding Test Matrix

| Case | Execution | Expectation |
| --- | --- | --- |
| **Basic flow** | A → B → C. | B/C obtain exact data from A. |
| **Outside flow** | Call B without root. | Reject/skip per policy; do not use stale context. |
| **Nested flow** | A → B(scope) → A. | B uses B, A is restored after B. |
| **Nested failure** | B throws, A catches and continues. | B cleans up; A retains correct ID. |
| **Recursive root** | Root calls root itself. | Frames/occurrences are not mixed. |
| **Concurrent flows** | Thread T1=A, T2=B. | A/B do not leak data to each other. |
| **Thread reuse** | Worker A then worker B. | B sees no stale context from A. |
| **Async child** | A spawns task on another worker. | Context propagated intentionally, not relying on automatic ThreadLocal. |
| **Async failure** | Child completes exceptionally. | Proper cleanup/metrics for terminal outcome. |
| **Cancellation** | Task cancelled mid-flight. | Lifecycle handled cleanly, no unbounded entry retention. |
| **Retry** | B runs multiple attempts. | Logical ID stable, attempt ID distinct. |
| **Short-circuit** | Cache advice returns early. | Do not assume descendant ran; scope still closes. |
| **Proxy bypass** | Target calls helper on itself. | Do not infer handler received unproxied invocation. |
| **Trust** | External user spoofs tenantId. | Trusted identity is not overwritten. |
| **Data type** | Root has null/invalid ID. | Does not create false-valid binding. |
| **Resource** | Context holds handle. | Owner closes properly and no use-after-close. |
| **Leak** | Many sequential flows. | Stack/registry returns to clean state. |
| **Multi-aspect** | Binder+Trace+Metrics. | Correct precedence; no double-pop. |

### 19.1. Unit Tests for the Stack

If using a model like the Java demo, assert:
- Root entry has one top frame.
- Nested entry has two frames, top is nested.
- Nested exit restores top parent.
- Exceptions still reduce stack depth.
- Root exit leaves `ThreadLocal` empty.
- Outside scope, `requireCurrent()` throws the right error.

### 19.2. Integration Tests for Real Engines

A JDK proxy demo does not prove control-flow pointcuts in another engine work identically. With a real AOP tool, check:
- Supported join-point kinds.
- Scope of root and descendants.
- Including/excluding root.
- Nested scope semantics.
- Data binding from arguments/root.
- Classloader/weaving/proxy coverage.
- Ordering and error handling.
- Concurrent and async behavior.

### 19.3. Testing with Intentional Failure States

Inject exceptions:
- Immediately after creating the frame.
- Inside descendant advice.
- Inside the target.
- Inside a nested root.
- Inside a callback/completion observer.

After each case, verify context is still restored/closed and does not mask the original error if the observation policy is best-effort.

## 20. Common Mistakes

**"Methods in the same class share the same flow ID."** No. Being in the same class does not define a dynamic operation.

**"Same thread means same request."** Not with thread pools and thread reuse.

**"ThreadLocal automatically follows the request across CompletableFuture."** No. Must propagate explicitly or through supporting abstractions.

**"A `currentOrderId` field on a shared aspect is enough."** Not for concurrent/nested invocations.

**"If ThreadLocal is used, nested calls automatically restore parent."** Not if you just set a new value and remove without saving/stacking previous context.

**"Per-target aspect instance means per-flow."** No. One target can serve multiple concurrent flows.

**"`cflow` and `cflowbelow` are standard syntax in all AOP engines."** No. These are conceptual names used by some models/tools; check the specific engine.

**"Data bound at root is automatically available at every descendant method."** No. Association and propagation are needed; events must be intercepted.

**"Having a correlation ID means the principal is authenticated."** No. Correlation and authorization are two separate contracts.

**"Same orderId means same invocation."** No. Retries/recursion and multiple operations can share a domain ID.

**"Root returning means all async children have completed."** No. Returning a handle differs from logical task completion.

**"If context exists, every step should be allowed to write to it."** No. Fields need owners, types, and mutability policies.

**"Storing the entire request object helps debugging."** It can cause privacy leaks and memory retention; keep minimal snapshots.

**"Catching every exception and returning a default helps cleanup."** No. Cleanup uses `finally`; swallowing errors changes the contract.

**"Putting a lock around the entire flow is always safer."** It can serialize too broadly, deadlock, or miss async; choose synchronization per invariants.

**"Seeing no descendant log means the descendant didn't run."** No. It could be proxy bypass or a non-matching pointcut.

**"Testing only happy-path flows is enough."** No. Nested/failure/async/cancel/concurrency cases are where context bugs surface.

## 21. Applied Exercises with Answers

### Exercise 1 — Root A and Step B

`execute("O-1")` calls `reserve("SKU-9")`. Step advice needs the order ID. Can it read it from reserve's argument?

**Answer:** No if `reserve` only receives SKU. The root must bind the ID into context and descendant advice must look up the proper scope, or orderId must be passed explicitly in the API.

### Exercise 2 — Nested B

Flow A opens B, and after B finishes, A continues. If a single ThreadLocal String is kept and B overwrites it without restoring A, what happens?

**Answer:** A's next step may carry ID B or lose context; use a stack or save-and-restore in `finally`.

### Exercise 3 — One orderId, Two Attempts

A charge is retried, same orderId but different attempts. Which data should stay constant and which should change?

**Answer:** Logical flow/order ID can stay constant; attempt number/attempt ID, start time, and failure state need to be separated per attempt.

### Exercise 4 — After Exception

Flow C throws an error from the target. A subsequent rootless call still sees ID C. What bug is this?

**Answer:** Improper scope cleanup, causing context bleed. `finally` must pop/remove/restore.

### Exercise 5 — Async Worker

Root on T1 creates a future running on T2. T2 reads `ThreadLocal` and sees null. Is ThreadLocal broken?

**Answer:** No. ThreadLocal belongs to T1; you must explicitly propagate an immutable snapshot and open scope on T2.

### Exercise 6 — Parent and Child

An observer of A needs to see all steps inside nested B, yet B's business steps must get B. Can only top context be used?

**Answer:** Not if both viewpoints are needed at once. You need a parent chain/active stack and distinct lookup rules per concern.

### Exercise 7 — Caller-Sent Tenant

A user sends header `tenantId="other"`. Advice attaches this tenant to context and uses it for authorization. What is wrong?

**Answer:** Trusted identity was taken from unverified data; authentication/authorization must occur at a trusted boundary.

### Exercise 8 — Root Return Value

Descendant B occurs inside root A before A returns. Can it depend on A's final return value?

**Answer:** Not by default: A's return value does not exist yet. If data is needed early, capture it at root entry or from an already completed step.

### Exercise 9 — Binding and Self-Invocation

Target calls `this.inner()`, and the proxy handler intercepts only calls through the proxy. Why does inner advice not log flowId even though ThreadLocal is still active?

**Answer:** The proxy handler never receives the inner invocation; context existence and interception coverage are two separate conditions.

### Exercise 10 — Verifying Flow ID

There is `orderId="O-1"` in two concurrent requests. Is using `orderId` as the sole key in a context map safe?

**Answer:** Not if the two occurrences need separate state. Use a flow occurrence identity and treat orderId as a domain attribute.

### Exercise 11 — Shared Async Counter

A flow forks three workers all updating `frame.steps++`. Is the code safe?

**Answer:** No, incrementing a shared mutable frame has a race. Use thread-safe counters/aggregation and a merge contract or separate child frames.

### Exercise 12 — Context Leak in Executor

A throws on a worker, and B runs next on the same worker. B receives ID A. Which test reliably catches this bug?

**Answer:** A single-thread executor running A then B sequentially, asserting B does not receive A's context; verify cleanup on error paths.

## 22. Cross-Join-Point Binding Design Checklist

1. **Root:** Which point creates flow context, and which mechanism intercepts it?
2. **Join-point types:** Choose call or execution; are root/descendants supported?
3. **Scope semantics:** Is the root itself counted as a selected point?
4. **Data source:** Which root arguments/metadata are authoritative?
5. **Identity:** Is flow occurrence ID separated from domain ID?
6. **Binding key:** Are there typed keys/records to avoid field confusion?
7. **Owner:** Who creates, writes, reads, and closes context?
8. **Nested policy:** Top frame, parent frame, or all ancestors?
9. **Reentrancy:** Does recursion create a new frame or share the logical flow?
10. **Concurrent flows:** Do two threads and two targets have isolation?
11. **Thread reuse:** Is there restore/remove on every exit path?
12. **Async:** How is the context snapshot propagated across tasks/queues/RPC?
13. **Error:** Do errors in root/descendants clean up without masking the original exception?
14. **Retry:** Are logical ID and attempt ID distinguished?
15. **Completion:** Does scope run until method return or async task completion?
16. **Security:** Do tenant/principal come from a trusted boundary without spoofing?
17. **Privacy:** Minimal metadata, no logging of secrets/raw args?
18. **State mutation:** Is there synchronization if multiple workers edit the same context?
19. **Memory:** Do registries/contexts/task references have TTLs and cleanup?
20. **Coverage:** Could proxy bypass or weaving scope omit descendant events?
21. **Order:** Does the binder open scope before reader advice and close at the right exit point?
22. **Testing:** Are nested, throw, async, cancel, concurrent, and outside-flow cases all tested?
23. **Portability:** Which semantics depend on a specific AOP engine?
24. **Performance:** Have binding lookup, stack tracking, context propagation, and metrics overhead been measured?

## Conclusion

**Binding data across points within the same context** connects individual join points into an observable or coordinated flow sharing a common identity. The root captures data, an association mechanism places it into the proper dynamic scope, descendant advice looks it up via that scope, and cleanup/restoration ends the context lifecycle across all success/failure branches.

The most critical thing is not picking a storage structure, but **accurately defining "the same context."** Nested flows need stacks or parent relationships; concurrent flows need isolation; async tasks need explicit propagation; retries need logical-operation data separated from attempt data; security context needs trusted sources; mutable context data needs clear ownership and synchronization. With proxies, context may exist while a join point goes unobserved if the call path bypasses the proxy. With weaving, scope and join point kind determine coverage. A sound AOP solution makes data "follow the flow" **only when scope, trust, and lifecycle are genuinely valid**, never letting stale data or another flow's data leak into subsequent calls.
