# Interaction Flow Between Business Code and an Aspect in AOP

## 1. Goal: Understand What Really Happens When an Aspect Is Present

In **Aspect-Oriented Programming (AOP)**, business code carries out primary work such as order processing, pricing, or saving data. An **aspect** modularizes cross-cutting behavior such as operation recording, timing, error tracking, or applying a shared policy at many points in the program.

The most important point is: **business code does not necessarily call the aspect directly**. Instead, the AOP mechanism identifies execution points where intervention is possible (**join points**), selects appropriate points via **pointcuts**, and combines additional behavior (**advice**) into the execution flow through **weaving** or a corresponding call-interception mechanism.

Conceptual diagram for a synchronous operation:

```text
Caller
       |
       v
[AOP mechanism applies pointcut at join point]
       |
       v
[Pre-operation advice]
       |
       v
[Original business code runs]
       |
       v
[Result / error / completion advice]
       |
       v
Caller receives result or exception
```

This diagram describes **observable interaction order**; it does not assert that every AOP solution builds an intermediary object or creates runtime steps matching every box in the diagram. One tool may transform code at compile time or load time; another tool may intercept calls passing through a proxy. The essence to keep in mind is that aspect behavior is combined at **selected execution points**.

After this lesson, learners should be able to explain who calls whom, when advice runs, what returns to the caller, how exceptions pass through aspects, and why some call paths can fall outside interception scope.

## 2. Components Participating in the Interaction Flow

| Component | Responsibility | Must it know about the others? |
| --- | --- | --- |
| **Caller** | Calls the operation and receives result/exception | Knows the business call contract; usually needs no knowledge of aspects |
| **Business code (target)** | Performs core functionality | Does not need direct dependency on advice |
| **Join point** | Point in the execution model where intervention is possible | A concept of the AOP model, not itself a call |
| **Pointcut** | Rule selecting join points to affect | Must match exact point kind and conditions |
| **Advice** | Auxiliary behavior running at selected points | Can observe or influence execution flow |
| **Aspect** | Groups pointcuts/advice of a single concern | Can remain independent of business code when properly designed |
| **Weaver / interception mechanism** | Combines advice into the execution path | Depends on AOP technology and application time |
| **Join-point context** | Information about the point/execution | Available fields vary by tool |

For example, consider `OrderService.placeOrder(orderId)` and audit policy `OrderAudit`:

- `placeOrder` processes orders: validates data, calculates totals, and saves orders.
- `OrderAudit` records operation start, success, or failure.
- A pointcut selects `placeOrder` executions requiring audit.
- The AOP mechanism causes `OrderAudit` advice to run around the selected operation.

These components answer separate questions: **what the program does** (business logic), **where to intervene** (join point/pointcut), **what extra work to do** (advice/aspect), and **how combination occurs** (weaving/interception).

## 3. Two Distinct Phases: Composition Setup and Business Execution

Do not imagine pointcuts are freshly constructed for each business statement or that aspects only appear when a caller calls in. Two activity groups must be distinguished.

### 3.1. Before or During Execution Preparation

Depending on the tool, the system performs actions such as:

1. Identifying the supported join-point model: method execution, method call, field access, object construction, or other points.
2. Reading/compiling pointcut rules and recognizing potentially matching points.
3. Preparing how advice applies: transforming code at compile time, intervening at class-load time, or building runtime call-interception structures.
4. Establishing ordering among advice/aspects when multiple policies match the same point.

In some mechanisms, dynamic conditions must still be evaluated on every call. Therefore, "configured" does not mean every execution is handled by advice.

### 3.2. When an Operation Actually Runs

When a caller invokes an operation, the system may:

1. Pass through a point observed or intercepted by the AOP mechanism.
2. Check whether that execution satisfies the point-selection conditions.
3. Run appropriate advice in the determined order.
4. Proceed to the original operation if advice allows.
5. Handle the result or exception via corresponding advice.
6. Return the result/exception to the caller according to the post-intervention contract.

**Important distinction:** describing aspect structure and weaving is **behavior assembly**; each concrete invocation is **dynamic execution progression**. Do not conflate these two into a single step "caller calls aspect."

## 4. Successful Synchronous Flow: From Caller to Business Code and Back

Consider a call `placeOrder("A-01")` returning a confirmation code. Suppose the tool supports before, after-returning, and finally advice.

```text
Caller                  AOP mechanism / advice               OrderService
  |                            |                                   |
  |-- placeOrder("A-01") ----->|                                   |
  |                            |-- before: record start            |
  |                            |-- invoke original operation ----->|
  |                            |                                   |-- validate order
  |                            |                                   |-- business processing
  |                            |<----- return "OK:A-01" -----------|
  |                            |-- after returning: record success |
  |                            |-- finally: record finished        |
  |<------- "OK:A-01" ---------|                                   |
```

The steps above show an **illustrative sequence**, not a mandatory rule for absolute ordering across all advice types in all tools. Key points:

- The caller calls through an execution path supporting interception, without calling `before` directly.
- Pre-operation advice runs when a matching join point is selected.
- Business logic runs only if the advice/interception chain allows proceeding.
- Success-after advice is meaningful only when the operation completes normally.
- The result returns to the caller **after required advice**, so the caller may receive the result later than when the method body finished.

This example assumes advice only observes and does not alter results. Around advice can also alter results or prevent the original operation, when supported by the mechanism and permitted by design.

### 4.1. "Method Call" and "Method Execution" Can Be Two Join Points

Suppose inside `CheckoutService.checkout()` there is `gateway.charge()`:

```text
checkout():                              gateway.charge():
    gateway.charge() ----------------------> payment processing
       ^                                             ^
       |                                             |
   method call point                         method execution point
   (caller side)                             (callee side)
```

An aspect targeting **method call** can run on the caller side in `checkout()`; an aspect targeting **method execution** can run at the body of `charge()`. The two point kinds can have different context (caller object, executing object, source location, etc.).

A tool may support only one of the two kinds, or intercept only calls passing through an intermediary layer. Accordingly, interaction diagrams must state **which call path is being intercepted** before claiming where advice runs.

## 5. Advice Decides How Flow Continues

The common names below describe advice roles. Not every tool supports all of them or uses identical syntax.

| Advice kind | Timing | What to watch out for |
| --- | --- | --- |
| **Before** | Before the selected operation | Can record or check, though ability to halt the call depends on the mechanism |
| **After returning** | On normal completion | Can observe the return value if provided by the tool |
| **After throwing** | When the operation ends with an exception | Must specify whether the exception is preserved, replaced, or handled |
| **After/finally** | On exit regardless of success or error | Does not mean every abnormal process termination is handled |
| **Around** | Wraps the selected point | Can decide whether to proceed, how many times to proceed, and how to return results |

Tool-neutral AOP pseudocode:

```text
aspect OperationAudit:
    pointcut tracked = executionsOf(BusinessOperation)

    around tracked(context):
        audit("start", context.name)
        try:
            result = proceed(context)
            audit("success", context.name)
            return result
        catch error:
            audit("failure", context.name, error)
            throw error
        finally:
            audit("finished", context.name)
```

This is **pseudocode**, not compilable Java or a universal standard AOP language. `proceed` represents advancing to the next link in the chain or original business logic depending on advice structure. In this description, a successful run follows the order:

```text
audit(start)
    -> proceed -> business operation -> returns result
audit(success)
audit(finished)
return result
```

And a failing run:

```text
audit(start)
    -> proceed -> business operation -> throws error
audit(failure)
audit(finished)
throw error
```

Understand `finally` here as a termination mechanism under normal call control flow; do not infer it is guaranteed to run if the process is forcibly terminated or the runtime suffers an unrecoverable crash.

### 5.1. Wrapping Advice Can Alter Results

If `around` returns data different from the result of `proceed`, the caller receives the transformed data per the interception mechanism, provided type/value contracts hold. If advice **does not call `proceed`**, original business logic may be skipped. If advice **calls it multiple times**, business logic may execute multiple times.

This is a major difference between wrapping advice and a simple log statement. Operations with side effects like creating orders, transferring funds, or sending emails must be carefully reviewed if retry, skip, or error-swapping logic exists. Strong intervention power **does not equal license to alter business logic arbitrarily**.

## 6. Runnable Java 17 Example: Simulating Advice → Business → Advice Flow

Standard Java does not automatically recognize pointcut and weaving syntax. To **observe interaction flow** in plain JDK 17, we use `java.lang.reflect.Proxy`: calls passing through the proxy route to an `InvocationHandler`, where pre/post logic runs and delegates to the original target.

The example **simulates a call-interception mechanism**, not an aspect declaration in a general AOP language. It has a concrete scope: interface methods invoked **through the proxy**.

Create file `AspectFlowDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AspectFlowDemo {

    public interface OrderService {
        String place(String orderId);
        String cancel(String orderId);
    }

    public static final class DefaultOrderService implements OrderService {
        @Override
        public String place(String orderId) {
            System.out.println("business:place " + orderId);
            return "placed:" + orderId;
        }

        @Override
        public String cancel(String orderId) {
            System.out.println("business:cancel " + orderId);
            if ("BAD".equals(orderId)) {
                throw new IllegalArgumentException("invalid order");
            }
            return "cancelled:" + orderId;
        }
    }

    public static void main(String[] args) {
        OrderService target = new DefaultOrderService();

        OrderService intercepted = (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[] { OrderService.class },
                (Object proxy, Method method, Object[] arguments) -> {
                    String operation = method.getName();
                    System.out.println("aspect:before " + operation);

                    try {
                        Object result = method.invoke(target, arguments);
                        System.out.println(
                                "aspect:afterReturning " + operation + " -> " + result
                        );
                        return result;
                    } catch (InvocationTargetException ex) {
                        Throwable cause = ex.getCause();
                        System.out.println(
                                "aspect:afterThrowing " + operation +
                                " -> " + cause.getClass().getSimpleName()
                        );
                        throw cause;
                    } finally {
                        System.out.println("aspect:finally " + operation);
                    }
                }
        );

        System.out.println("caller:begin");
        System.out.println("caller:result " + intercepted.place("A-01"));

        try {
            intercepted.cancel("BAD");
        } catch (IllegalArgumentException ex) {
            System.out.println("caller:error " + ex.getMessage());
        }

        System.out.println("caller:end");
    }
}
```

Compile/run:

```bash
javac AspectFlowDemo.java
java AspectFlowDemo
```

Output:

```text
caller:begin
aspect:before place
business:place A-01
aspect:afterReturning place -> placed:A-01
aspect:finally place
caller:result placed:A-01
aspect:before cancel
business:cancel BAD
aspect:afterThrowing cancel -> IllegalArgumentException
aspect:finally cancel
caller:error invalid order
caller:end
```

### 6.1. Reading Output by Role

- `caller:begin`: calling code begins the scenario.
- `aspect:before place`: call goes through proxy, interception logic runs before calling target.
- `business:place A-01`: business method body executes on `target`.
- `aspect:afterReturning ...`: target returned normally; handler logs before handing result back to caller.
- `aspect:finally place`: handler's cleanup/exit block runs.
- `caller:result placed:A-01`: caller sees the result only after the steps above.
- With `cancel("BAD")`, business logic throws `IllegalArgumentException`. Reflection wraps the target exception inside `InvocationTargetException`; handler extracts `getCause()`, logs the failure branch, and **rethrows the cause** so the caller catches `IllegalArgumentException`.

That is why we must distinguish **business-thrown exceptions** from technical wrappers added by reflective invocation. Real AOP mechanisms may expose/propagate exceptions under their own contracts; in this example, illustrative code actively preserves the business exception.

### 6.2. Similarities and Differences vs. Full AOP

The handler plays a role similar to `around advice`: it runs before, makes a forwarding call to `target`, then handles result, error, and `finally`. The interaction is clearly shown via stdout.

However, the example **lacks a general pointcut expression engine** and cannot automatically intervene at all join-point kinds. Business code called directly via `target` will not pass through the handler. If you add a method in `DefaultOrderService` that calls another method on the same object, internal calls do not automatically pass through the proxy either. Tools using other weaving methods can offer broader join-point scope.

## 7. Failure Flow: How Do Exceptions Pass Through Advice and Callers?

An important case is when a business operation throws an exception. Without handling advice, the exception unwinds up the call stack to an appropriate catch site. With an aspect, the path can include advice observing or acting on the exception:

```text
Caller                     Advice / AOP mechanism            Business code
  |                              |                                |
  |-- invoke operation --------->|                                |
  |                              |-- before                      |
  |                              |-- proceed -------------------->|
  |                              |                                |-- throws E
  |                              |<------- E ---------------------|
  |                              |-- after throwing(E)           |
  |                              |-- finally                     |
  |<------------- E -------------|                                |
  |-- catch E if handler exists  |
```

The diagram assumes advice **does not swallow or transform the exception**. Advice may be designed to translate an exception into another type or substitute a fallback result, yet that is a decision impacting the business contract, not a natural consequence of having a join point.

Do not confuse concepts:

- **After returning** does not run for an invocation that threw an exception from the observed section, unless an outer wrapper actually converts the situation into a normal return at the boundary observed by that advice.
- **After throwing** observes an exception exit from the selected point; it is not the same as placing a catch handler inside business code.
- **Finally** keeps termination behavior on both branches, in situations where the program still executes normally.
- If advice itself throws an error, that error can mask the original error or change what the caller receives. Logging and telemetry must therefore avoid accidentally breaking the primary operation's outcome.

### 7.1. Distinguishing Internally Caught Exceptions from Exceptions Escaping a Method

Consider the snippet:

```java
String calculate() {
    try {
        return parseExternalData();
    } catch (NumberFormatException ex) {
        return "default";
    }
}
```

This is an **illustrative snippet**, not a standalone Java program; `parseExternalData()` simply denotes another dependent method. If an exception occurs and is handled inside `calculate()`, advice observing **method execution of `calculate()`** may see the normal return value `"default"`, rather than seeing an exception escape that execution point. Observing the catch block itself requires a different join-point kind or observation technique actually supported by the tool.

## 8. Multiple Aspects Applying Together: Forming a Wrapping Chain

One operation may simultaneously be subject to authentication, auditing, and timing policies. When all advice apply at the same point, execution is typically understood as concentric wrapping layers:

```text
Caller
  |
  v
Audit.around
  |
  v
Permission.around
  |
  v
Timing.around
  |
  v
BusinessOperation
  |
  v
Timing completes
  |
  v
Permission completes
  |
  v
Audit completes
  |
  v
Caller
```

When layers are arranged as above, the mental expression is:

```text
Audit(Permission(Timing(BusinessOperation)))
```

A successful run can look like:

```text
audit before
permission before
timer start
business
timer end
permission after
audit after
```

These lines illustrate order only for **the configuration fixed in the diagram**. You cannot deduce order solely from aspect names or declaration order in source files: AOP systems can have dedicated precedence mechanisms; verify the supported ordering mechanism and test it on the program.

### 8.1. Ordering Affects Policy

Suppose `Permission` rejects a call before continuing:

- With `Audit(Permission(Timing(BusinessOperation)))`, outer audit can record denied access attempts as well; timer and business code do not run if authorization advice does not proceed.
- With `Permission(Audit(Timing(BusinessOperation)))`, inner audit may not observe calls rejected by the outer layer.

Similarly, placing a timer outside or inside retry advice determines whether the measured time covers **all attempts combined** or **each individual attempt**. Ordering is part of semantic design and should be documented alongside the policy.

### 8.2. Around Advice Decides Forwarding

Pseudocode:

```text
around operation:
    if not authorized:
        throw AccessDenied
    return proceed()
```

If the condition fails, `proceed()` does not run so business logic is blocked. Conversely, if retry advice calls `proceed()` twice, the target may run twice. For operations with side effects such as charging money, adding items, or updating inventory, this demands idempotency and correctness constraints; never add cross-cutting retries blindly without understanding the business contract.

### 8.3. Two Aspects Are Not Necessarily Completely Independent

Even though aspects are modularized, they can interact indirectly through ordering, exceptions, context info, thread-local state, or shared data. An aspect transforming an exception can cause outer aspects to observe a different error type; an aspect modifying parameters can alter matching conditions of downstream logic in models supporting dynamic conditions.

Therefore, beyond testing individual aspects, test **aspect combinations** at points at risk of behavioral interaction.

## 9. Difference Between Logical Flow and AOP Implementation Mechanism

The `advice → business → advice` diagram describes **observable semantics**, without prescribing a proxy or new Java method. When tracing actual flow, distinguish:

| Mechanism | Execution path when a call occurs | What to verify |
| --- | --- | --- |
| Compile-time weaving / bytecode transform | Caller enters code with advice integrated at woven join points | Class/call site in woven set; internal calls **may** hit execution advice |
| Load-time weaving | JVM defines class with transformed code | Agent, config, and classloader active **before** target class loads |
| Proxy/interceptor | `caller → proxy → advice chain → target` | Does caller actually use proxy, or raw target / `this.inner()`? |

Flow via proxy triggers advice, while calls to the same method on the raw target do not. That difference lies at the **interception boundary**; execution-level weaving can also see internal calls. Proxy path diagram:

```text
caller --> proxy/interceptor --> target
              |                 ^
              +---- advice ------+
```

## 10. Conditional Flow: Which Points Does a Pointcut Select, and When?

An interceptable point does not mean a point always processed by advice. A pointcut can combine:

- **Static conditions:** join-point kind, method name/signature, class type, code scope.
- **Dynamic conditions:** arguments, actual object, state, or context info during the call, if supported by the tool.

For example, a rule selecting `transfer(amount)` operations when `amount` exceeds a threshold:

```text
Call 1: transfer(50)
  -> passes through potential join-point site
  -> dynamic condition does not match
  -> corresponding advice does not run

Call 2: transfer(5000)
  -> passes through same join-point kind
  -> dynamic condition matches
  -> corresponding advice runs
```

This is a **pseudocode** scenario and does not claim every tool has parameter-value selection expressions.

In some implementations, static selection is prepared ahead of time, while dynamic conditions are evaluated at runtime. If a pointcut is too broad, checking can add cost and aspects touch unintended operations; if too narrow, operations needing control may be missed.

### 10.1. Do Not Confuse Pointcut Matching with Advice Definitely Completing

Even when a point is selected, advice can throw an exception before continuing; outer advice can reject the operation; the runtime can be interrupted. Conversely, a valid call passes through multiple interception layers where each layer's selection condition may differ.

Thus, the complete logic chain includes **condition evaluation**, **continuation decision**, **original execution**, and **result/exception handling**, not merely a "code insertion" directive.

## 11. Nested Flows, Recursion, and Internal Calls

### 11.1. One Business Method Calling Another Business Method

Example:

```text
OrderService.placeOrder()
    -> InventoryService.reserve()
    -> PaymentService.charge()
```

If pointcuts select methods across all three services, nested advice sections can appear:

```text
before(placeOrder)
  business placeOrder
    before(reserve)
      business reserve
    after(reserve)
    before(charge)
      business charge
    after(charge)
after(placeOrder)
```

This sequence is **valid only when all corresponding calls actually pass through points supported by the AOP mechanism and match the pointcut**. It cannot be inferred solely from a method call graph.

### 11.2. Self-Invocation Can Alter the Path

If `placeOrder()` internally calls `validateInternal()` on the same object, a tool intercepting only at an outer proxy can record advice for `placeOrder()` while missing `validateInternal()`. Original code still runs `validateInternal()`; that call path simply **did not cross the interception point**.

With code-body weaving, the same situation may be handled differently. When testing AOP, verify direct, proxied, and internal object call paths if they affect requirements.

### 11.3. Recursion Creates Multiple Occurrences of the Same Point

A method calling itself multiple times produces nested join-point occurrences. If each occurrence is wrapped by advice, the order can be:

```text
before(factorial 3)
  before(factorial 2)
    before(factorial 1)
    after(factorial 1)
  after(factorial 2)
after(factorial 3)
```

Like a call stack, exit parts appear in reverse order of entry parts. Timing advice must not store a single shared `startTime` variable across recursive calls, because deeper calls will overwrite the outer call's timestamp.

## 12. Exceptions, Transactions, and Side Effects in Interaction Chains

With cross-cutting behavior, examine both business outcomes **and** advice effects.

### 12.1. Error-Handling Advice Can Introduce New Errors

If `auditFailure()` inside advice throws a new exception, the caller may receive the audit system's error instead of the original business error. Error-reporting policy must be designed clearly: try recording errors in a way that preserves original info, or deliberately treat audit failure as grounds to block the operation if system requirements dictate.

When advice transforms an error, preserve a way to record the root cause for diagnostics; never accidentally mask errors with empty `catch` blocks.

### 12.2. Advice Side Effects May Not Roll Back

An advice emits an external event or writes an audit to another system before business logic finishes. If business logic fails, the emitted event may still persist. Even though both parts ran in the same flow, **there is no automatic atomicity or shared transaction** without explicitly designing coordination mechanisms.

Similarly, `after returning` advice recording call-level success does not necessarily mean an entire distributed process has durably committed. Define "success" at the exact boundary that has business meaning.

### 12.3. Retry Advice Is a Major Flow Change

Pseudocode:

```text
around operation:
    try:
        return proceed()
    catch TemporaryFailure:
        return proceed()
```

Here the original part **can run twice**. If the operation is unsafe to repeat, retrying can duplicate side effects. Never treat retry like a harmless logging aspect. Attempt limits, retry predicates, idempotency mechanisms, and error policies are required before applying to real business logic.

## 13. Asynchrony and Multithreading: Method Return Is Not Work Completion

For synchronous functions, method return time is typically the direct boundary between business logic and caller. Yet an asynchronous operation can return immediately with an object representing in-flight work:

```text
Caller
  |
  |-- startTask() --------> before advice
  |                        -> create / schedule work
  |<-- Future/handle ------ advice after method return
  |
  |                  ... actual work continues at another time ...
  |
  |<------------------- completion signal later
```

**The method execution point of `startTask()` ends when the method returns**, not automatically extending until the future completes. Measuring between before-advice and method-return after-advice may measure only **scheduling time**, not **total task execution time**.

To measure until task completion, design must identify an additional boundary: completion callback, completion stage, result handler, or another interceptable point. Propagating trace/audit context to another execution thread must also be intentional.

### 13.1. Advice State in Concurrent Environments

When multiple calls run concurrently, timing state, retry counts, or correlation IDs must be bound to each appropriate **invocation or task**. Unsynchronized shared mutable variables can produce corrupt logs or broken data.

Suppose two concurrent runs:

```text
Call A: before(A) ----------- business(A) -------- after(A)
Call B:      before(B) ---- business(B) ---------------- after(B)
```

Inter-thread log order can interleave; that is **not necessarily wrong internal order** for each invocation. Distinguish global log order from per-invocation causal ordering; record correlation IDs to group records belonging to the same execution.

## 14. Observing and Debugging Interaction Flows

Because calls to advice may not appear directly inside business method bodies, debugging AOP is often harder than tracing explicit calls. A useful approach:

1. Identify **caller**, call site, and path to target.
2. Check the **exact join-point kind** to intervene at: call, execution, or another kind.
3. Determine **which locations/runs the pointcut matches**.
4. Inspect **weaving timing and scope**: which code was compiled, loaded, or routed through proxies.
5. List **active advice in effective order**, especially `around` advice.
6. Track `proceed`, results, and exceptions: did business logic run once, multiple times, or zero times?
7. Cross-check **stdout, traces, or tests** to verify observed order matches the contract.

For example, when `before charge` logs are missing, possible causes include: pointcut mismatch, unsupported call/execution point, unwoven class, direct call to target, or outer advice rejecting before inner layers proceed.

You cannot determine the cause merely by looking at the method name. Compare the implementation mechanism against the actual call path.

### 14.1. Testing via Execution Traces

A good test suite checks not only business outputs but also execution sequence at necessary boundaries:

| Test case | What to verify |
| --- | --- |
| Successful call | Start advice, business logic, end advice, caller receives result in right order |
| Business throws error | Error-path advice, cleanup, and exception to caller match contract |
| Pointcut does not match | No unintended advice |
| Outer aspect rejects | Business logic does not run; permitted advice still handles properly |
| Two aspects match together | Ordering and wrapping relationship right |
| Internal call | Interception/weaving scope matches design |
| Two concurrent calls | Per-invocation context independent |
| Asynchronous operation | Measurement boundary and completion signal right |
| Retry | Business execution count and side effects match expectations |

Testing **unintercepted paths** is as essential as testing paths that must be intercepted. An overly broad pointcut can accidentally apply the same policy to out-of-scope operations.

## 15. Common Misconceptions

**"A business method automatically calls the aspect."** Not the general model. Usually advice is combined by the AOP mechanism at selected points; the business body may contain zero references to aspects.

**"Aspects always run before business logic."** True only for the before portion of certain advice kinds. Some advice runs after returning, after throwing, or wraps the entire operation.

**"Aspects only observe; they cannot change results."** False in models supporting `around` with powers to skip, re-invoke, or transform results or exceptions. Whether to exercise those powers is a separate design question.

**"If a method name matches, every call passes through the aspect."** Not guaranteed. Check join-point kind, pointcut conditions, and weaving/interception scope.

**"Once the business body finishes, the caller receives the result immediately."** With post-operation advice, the caller receives the result only after necessary steps complete, unless a special implementation differs. With async tasks, you must also separate handle return from work completion.

**"Multiple aspects have an obvious order."** No. Ordering can alter results, logs, authorization, and metrics. Configure and test according to the specific mechanism.

**"Writing audit inside advice guarantees the same transaction as business logic."** Not automatically. Atomicity depends on transaction boundaries and actual data stores.

**"With a proxy, every call to the target goes through the proxy."** False. Direct target calls or internal calls can bypass the proxy; other weaving mechanisms have different capabilities.

## 16. Flow-Reading Exercises

### Exercise 1. Success and Failure

Suppose an `around advice` logs `start`, calls `proceed`, logs `success` on normal return, logs `failure` if an exception escapes, and always logs `finish` in `finally`.

- If the operation returns `42`, the expected sequence is: `start → business → success → finish → caller receives 42`.
- If the operation throws `IllegalStateException` and advice rethrows the original error, the sequence is: `start → business → failure → finish → caller receives error`.

Be careful to distinguish `success` from an exception that was **caught and handled internally** inside business logic before the method returned normally.

### Exercise 2. Two Advice Layers

Given chain `Logging(Authorization(Operation))`. If `Authorization` rejects without proceeding, which parts can run?

Outer `Logging` can still log start and finish; `Operation` does not run; the post-part of `Authorization` depends on how that advice is written. If reversed to `Authorization(Logging(Operation))`, rejecting before forwarding may prevent `Logging` from executing at all.

### Exercise 3. Internal Calls

A `Target` object has `outer()` calling `inner()`. Caller calls `proxy.outer()` and the proxy only intercepts interface calls passing through it. Is advice for `inner()` guaranteed to run?

**No.** If `outer()` runs on the target and calls `inner()` directly, that call may not go through the proxy. You must check the specific AOP mechanism to know the interception level.

### Exercise 4. Measuring an Async Task

Advice around `startExport()` stops the clock as soon as the method returns `Future`. Does it measure total export duration?

**Not necessarily.** It may measure only task creation/scheduling time. Measuring until data export completes requires observing the appropriate completion point and propagating measurement context across the task lifecycle.

### Exercise 5. Call Point vs. Execution Point

`checkout()` calls `gateway.pay()`; the same `pay()` is also called from `retryPayment()`. If you want to log per **call site**, think in terms of **method call join points**. If you want to log **every actual execution of the `pay()` body within weaving scope**, think in terms of **method execution join points**. Whether the actual tool supports both must be verified separately.

## 17. Mental-Model Summary

Every time you trace interaction between business code and an aspect, answer in order:

1. **Who initiates?** Caller invokes an operation per the business contract.
2. **Which point is intervened at?** A join point supported by the AOP system.
3. **Why was that point selected?** Pointcut matched the necessary conditions.
4. **What behavior runs?** Advice defined by the aspect, in the specified order.
5. **Does business logic execute?** Depends on the advice chain and forwarding.
6. **What returns to the caller?** Result or exception after advice handling.
7. **Which paths are out of scope?** Depends on join-point kind, weaving, and concrete call paths.

**An AOP flow is a controlled combination of business processing and cross-cutting policies at selected execution points.** Good design keeps business responsibilities clear, makes intervention conditions verifiable, preserves results/exceptions when needed, and states clearly the ordering and limits of each aspect.