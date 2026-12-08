# Distinguishing Method Call Sites and Method Execution Sites in AOP

In Aspect-Oriented Programming (AOP), a **join point** is a point or event during execution where an AOP mechanism can attach additional behavior. Two method-related join point kinds are very easy to confuse:

- **Method call join point:** tied to **where a call is issued**, viewed from the calling code (*caller*).
- **Method execution join point:** tied to **the target method actually starting to run**, viewed from the called method (*callee*).

They are related because a normal call usually leads to a method execution, but they are **not the same boundary**. Different boundaries lead to different pointcut scopes, observable contexts, advice ordering, and covered calls.

> **Article scope:** Explains AOP in general, from basic intuition to advanced cases involving polymorphism, exceptions, recursion, and weaving techniques. The names `call` and `execution` below denote *join point kinds*; the exact pointcut syntax and supported set of join points depend on the AOP tool.

## 1. Intuition Through a Simple Call

Suppose we have two Java methods:

```java
class InvoiceService {
    void issueInvoice() {
        System.out.println("Issue invoice");
    }
}

class InvoiceController {
    void submit(InvoiceService service) {
        service.issueInvoice(); // [A] Call site
    }
}
```

This snippet is illustrative code, **not a standalone program with `main`**.

- **[A]** is in `InvoiceController.submit(...)`: this is the *call site*, where the expression `service.issueInvoice()` issues a method call request.
- When control transfers successfully, the JVM begins executing the body of `InvoiceService.issueInvoice()`: this is the *execution entry*, the entry boundary into the target method.
- When the method finishes, control returns to the calling expression at [A] (unless execution terminates abnormally at the runtime level).

If we place advice on the **call** side, we care about **a single pass through the location that issues the call**. If we place advice on the **execution** side, we care about **a single execution of the target method**.

### Visualizing Control Flow

```text
CALLER: InvoiceController.submit()       CALLEE: InvoiceService.issueInvoice()
----------------------------------       ------------------------------------
Before the call expression
    |
    +-- [method CALL join point]
    |             |
    |             +------------------> [method EXECUTION join point]
    |                                     |
    |                                     +--> issueInvoice() body
    |                                     |
    |             <------------------ exit execution (return/throw)
    |
    +-- exit call (return/throw)
    |
Continue in submit() or handle error
```

The diagram depicts a normal synchronous call. An **around advice at call** can wrap the entire transition to the target method; an **around advice at execution** wraps the target execution itself. Actual advice blocks are inserted via the tool's weaving/interception mechanism, so they do not necessarily correspond to a clearly named Java stack frame.

## 2. Comparison Table of the Two Join Point Kinds

| Perspective | Method call | Method execution |
| --- | --- | --- |
| Logical location | Expression/location issuing the call in the caller | Entry boundary into executing the target method |
| Context owner | Calling side; why and where the call is issued | Called side; which method actually runs |
| Number of static locations | The same target method can be called from multiple call sites | One method body can serve multiple callers |
| Polymorphism | A call site may be declared through an interface/supertype | The executed body depends on runtime dispatch |
| Selection criteria | Can target the call source or the invoked signature | Can target the executed method/type |
| Caller context | Often easy to relate to the call location | Does not inherently know a single static caller |
| Callee context | Can observe the called object, depending on the tool | Tied directly to the executing target |
| Internal calls | Each internal call expression can be a call join point if the tool can weave it | Method execution can occur even when the call comes from within the same object |
| Deployment strategy | Requires observation/insertion support at the call site | Requires observation/insertion support at execution entry |
| When to use | Policy tied to **where the call is issued** | Policy tied to **every run of the target** |
| Universality | Not every AOP engine supports it | Nor does every engine cover every execution |

**Important note:** "Having a call join point" does not necessarily mean the advice runs only once. A call site inside a loop can emit many call events at runtime. Likewise, "having one method body" does not mean it has only one execution event: each execution is a separate event.

## 3. What Is a Call Site, and Why Does It Belong to the Caller Side?

A **call site** is a location in code where the program makes a call. For example:

```java
// Two different static call sites.
class Checkout {
    void confirm(Billing billing) {
        billing.charge("ORDER-1");     // call site #1
    }
}

class BatchJob {
    void bill(Billing billing) {
        billing.charge("ORDER-2");     // call site #2
    }
}

interface Billing {
    void charge(String orderId);
}
```

The code above is only meant to identify call sites and **does not compile standalone because there is no implementation/run configuration**.

The two `billing.charge(...)` expressions belong to two different callers. If an AOP policy selects **call sites from `Checkout`**, it can apply at call site #1 but not at #2, **even when both calls go to the same implementation**. Conversely, if the policy selects *every execution* of `BillingImpl.charge(...)`, it can observe both calls because the same target method ran.

### One Call Site, Multiple Invocations

```java
for (String id : orderIds) {
    billing.charge(id); // One static location, many dynamic call events
}
```

A call-site pointcut can match this location, and the advice executes every time the program passes through it. Do not equate **the number of locations in source** with **the number of times advice is triggered**.

### Multiple Call Sites, One Implementation

```text
Checkout.confirm() ---- call #1 -----+
                                     +--> BillingImpl.charge() execution
BatchJob.bill() ------- call #2 -----+
```

Two different static call sites can lead to two separate executions of the same method. If you want a policy attached to *every entry path into an implementation*, execution is usually the better perspective.

## 4. What Is Execution, and Why Does It Belong to the Callee Side?

A **method execution join point** represents an execution of a target method. When a call resolves to a specific implementation and enters that method's body, the method performs its work. Advice at execution is considered attached to the method's runtime boundary.

For example:

```java
class BillingImpl implements Billing {
    @Override
    public void charge(String orderId) {
        validate(orderId);
        debit(orderId);
    }

    private void validate(String orderId) {
        // Validate data.
    }

    private void debit(String orderId) {
        // Update payment status.
    }
}
```

This is **illustrative code**, not a standalone file; it assumes the `Billing` interface already exists.

If the tool supports the execution join point of `charge` and selects that exact method, the advice can run whenever `charge` is executed regardless of whether the caller comes from `Checkout`, `BatchJob`, or another class.

This is especially useful for concerns tied to a **method's behavioral contract**: measuring execution time of an API, tracking total processing counts, auditing business operations at the execution boundary, or enforcing a guard before the method body runs.

However, if the requirement is "audit only when called from `Checkout`", merely selecting the execution of `charge` is usually not enough because that execution can be triggered by many callers. Tracing the caller via the stack is a different technique with its own limitations and does not turn an execution into a call site.

## 5. Ordering When Both Call and Execution Are Advised

Suppose an AOP mechanism can weave advice for **both** the call site and the execution entry of the same synchronous call. If each advice wraps and proceeds exactly once, the conceptual ordering can be:

```text
call.before
    execution.before
        target.method() body
    execution.after-returning
call.after-returning
```

When the target throws an exception:

```text
call.before
    execution.before
        target.method() throws
    execution.after-throwing
call.after-throwing
```

With `finally`-style handling, cleanup steps on the execution side run when leaving execution, and the corresponding steps on the call side run when leaving the call. **This is an illustrative scenario following natural nesting**, not a guaranteed standard order for every AOP system. Multiple aspects matching the same join point also have their own precedence rules.

### Can Call Advice See Things Execution Advice Cannot?

In some call-site weaving models, advice wraps the call issuance, so it can observe errors occurring before the target is actually entered—for example, a call encountering a `null` receiver. However, **the exact timing of receiver evaluation, argument evaluation, and when the join point begins depends on language semantics and the weaving mechanism**; one cannot assert that every tool catches the exact same error at the exact same point.

If the method body is never entered, **there is no execution of that method body** for execution advice to observe. Therefore, you should not assume an error visible at the caller always proves the target ran.

## 6. Runnable Java 17+ Example: Two Call Sites, Two Implementations

This example intentionally places log statements on the **caller side** and at the **start/end of the target method body** to expose the two boundaries. The log lines prefixed with `CALL`/`EXEC` are **manual simulations of observation points**, not automatically woven advice. The example uses standard Java, so it runs standalone without any AOP library.

Save the file **`CallVsExecutionDemo.java`** as UTF-8:

```java
public class CallVsExecutionDemo {
    interface Formatter {
        String format(String text);
    }

    static final class UpperFormatter implements Formatter {
        @Override
        public String format(String text) {
            System.out.println("EXEC enter UpperFormatter.format");
            try {
                if ("fail".equals(text)) {
                    throw new IllegalArgumentException("invalid text");
                }
                String result = text.toUpperCase(java.util.Locale.ROOT);
                System.out.println("EXEC return UpperFormatter.format");
                return result;
            } catch (RuntimeException error) {
                System.out.println("EXEC throw UpperFormatter.format");
                throw error;
            } finally {
                System.out.println("EXEC finally UpperFormatter.format");
            }
        }
    }

    static final class BracketFormatter implements Formatter {
        @Override
        public String format(String text) {
            System.out.println("EXEC enter BracketFormatter.format");
            String result = "[" + text + "]";
            System.out.println("EXEC return BracketFormatter.format");
            return result;
        }
    }

    // Call site #1: issues a call from useInTitle().
    static String useInTitle(Formatter formatter) {
        System.out.println("CALL before useInTitle");
        try {
            String result = formatter.format("alpha");
            System.out.println("CALL return useInTitle");
            return result;
        } finally {
            System.out.println("CALL finally useInTitle");
        }
    }

    // Call site #2: a single call expression receiving multiple
    // different runtime implementations via the Formatter parameter.
    static String useInReport(Formatter formatter, String value) {
        System.out.println("CALL before useInReport");
        try {
            String result = formatter.format(value);
            System.out.println("CALL return useInReport");
            return result;
        } catch (RuntimeException error) {
            System.out.println("CALL throw useInReport");
            throw error;
        } finally {
            System.out.println("CALL finally useInReport");
        }
    }

    public static void main(String[] args) {
        Formatter upper = new UpperFormatter();
        Formatter bracket = new BracketFormatter();

        System.out.println("RESULT " + useInTitle(upper));
        System.out.println("RESULT " + useInReport(upper, "beta"));
        System.out.println("RESULT " + useInReport(bracket, "gamma"));

        try {
            useInReport(upper, "fail");
        } catch (IllegalArgumentException error) {
            System.out.println("HANDLED " + error.getMessage());
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 CallVsExecutionDemo.java
java CallVsExecutionDemo
```

**Exact output** (excluding terminal-specific messages):

```text
CALL before useInTitle
EXEC enter UpperFormatter.format
EXEC return UpperFormatter.format
EXEC finally UpperFormatter.format
CALL return useInTitle
CALL finally useInTitle
RESULT ALPHA
CALL before useInReport
EXEC enter UpperFormatter.format
EXEC return UpperFormatter.format
EXEC finally UpperFormatter.format
CALL return useInReport
CALL finally useInReport
RESULT BETA
CALL before useInReport
EXEC enter BracketFormatter.format
EXEC return BracketFormatter.format
CALL return useInReport
CALL finally useInReport
RESULT [gamma]
CALL before useInReport
EXEC enter UpperFormatter.format
EXEC throw UpperFormatter.format
EXEC finally UpperFormatter.format
CALL throw useInReport
CALL finally useInReport
HANDLED invalid text
```

### Result Analysis

**Run 1 — `useInTitle(upper)`:** the call occurs at call site #1. Dispatch takes the program to the `UpperFormatter.format` implementation. `EXEC enter` runs after `CALL before`.

**Run 2 — `useInReport(upper, "beta")`:** call site #2 differs from #1 yet leads to the same `UpperFormatter.format` method. This demonstrates that one execution target can receive calls from multiple locations.

**Run 3 — `useInReport(bracket, "gamma")`:** still at call site #2, but the runtime target changes to `BracketFormatter.format`. This demonstrates that one call site can lead to multiple implementations depending on the object at runtime.

**Run 4 — `useInReport(upper, "fail")`:** the target throws `IllegalArgumentException`. Execution runs its error handling and `finally` before the caller receives the exception and runs its own `catch/finally`. Consequently, there is no `EXEC return` or `CALL return` line for this run.

**Limitation of the example:** manually inserting `System.out.println(...)` does not create real AOP join points. In AOP, pointcuts/advice reside outside the target method and are combined into appropriate locations by the tool. The example clarifies **observation boundaries and control-flow ordering**, after which we choose the right interception mechanism during implementation.

## 7. Polymorphism: The Call Signature and the Executed Method Do Not Always Match

This is one of the most important differences.

```java
interface Notifier {
    void send(String text);
}

class EmailNotifier implements Notifier {
    @Override
    public void send(String text) {
        System.out.println("email:" + text);
    }
}

class ConsoleNotifier implements Notifier {
    @Override
    public void send(String text) {
        System.out.println("console:" + text);
    }
}

void dispatch(Notifier notifier) {
    notifier.send("Hi");
}
```

This code is a **conceptual illustration** placed in a suitable scope, not a standalone Java file.

On the caller side, the expression `notifier.send("Hi")` is written against the declared type `Notifier`. The runtime decides which implementation executes based on the actual object. Therefore:

- A **method-call pointcut** can select the call as seen from the `Notifier` type/interface or the call-site information supported by the mechanism.
- A **method-execution pointcut** can select the execution of `EmailNotifier.send` and exclude `ConsoleNotifier.send`, if the mechanism supports identifying the corresponding execution.
- Matching conditions based on **static declared signature** and **runtime object type** can yield different results.

Do not equate "the method mentioned in source" with "the implementation that ran". With **overriding**, dynamic dispatch can choose an override; with **overloading**, the compiler selects the overload based on compile-time types/arguments, and then the corresponding dispatch rules apply. When writing a pointcut, you must know *which signature pattern* is being matched and whether the mechanism considers the runtime target.

### Inherited Methods and Interfaces

In object-oriented design, a caller may know an interface while the method body lives in an implementing class or superclass. Selecting execution only on a specific type may miss inherited/overridden methods or *default methods*, depending on how the tool maps signatures and bytecode. Do not infer pointcut behavior solely from names shown in an IDE; test the actual implementations and call paths.

## 8. Distinguishing When There Are Multiple Callers, Wrappers, and Call Chains

A synchronous flow can span multiple layers:

```text
UI.submit()
  -> Controller.placeOrder()    [call in UI]
       -> Service.reserve()     [call in Controller]
            -> Database.save()  [call in Service]
```

Here there are at least three distinct call sites and three observable executions, depending on the join point kind and weaving scope. An aspect selecting **calls from `Controller` into `Service`** means "a policy at this caller layer boundary". An aspect selecting **execution of `Service.reserve`** means "every time this service performs the business operation", regardless of who calls it.

If another client is added—for example, a batch job calling `Service.reserve` directly—a pointcut based on *calls from Controller* may miss the batch run. An execution pointcut on the service can still apply. Choosing the join point kind must stem from **policy semantics**, not merely from shorter expression syntax.

### Call-Side Concerns vs. Execution-Side Concerns

- **Call-side:** monitoring all calls from a component to an external API, collecting dependency statistics, throttling activity emitted by a caller, or applying a policy at a specific caller boundary.
- **Execution-side:** measuring total duration of a target method, auditing every execution of a behavior, attaching trace data for a group of implementations, or checking invariants at the method body boundary.

These are design-guiding examples, not a claim that every AOP tool supports all corresponding pointcut criteria.

## 9. Calls Within the Same Object (*Self-Invocation*)

Suppose:

```java
class PriceCalculator {
    void calculate() {
        normalize();
    }

    void normalize() {
        // Internal work.
    }
}
```

There is a call expression `normalize()` inside `calculate()`; entering the body of `normalize()` is an execution event. If a tool can **directly weave both the internal call site and the execution entry** in bytecode, in principle both join point kinds can be recognized.

However, if the program uses a **proxy sitting outside the object**, a call to `calculate()` going through the proxy does not automatically make `this.normalize()` inside the target go back out through the proxy. In that case, the internal call may **not be intercepted**, even though `normalize()` still executes normally.

We must distinguish:

1. **Nature of the join point:** internal code still has a call and an execution.
2. **Tool observability:** proxies, compile-time weaving, and bytecode weaving have different interception scopes.
3. **Runtime path:** whether the call actually passes through the intermediary determines whether the interceptor's advice runs.

Concluding that "self-invocation always bypasses AOP" is too broad. It is true for interception strategies that *rely entirely on calls passing through a proxy*; it is not a universal law for every AOP technique.

## 10. Recursion and Dynamic Join Point Counts

With a recursive method:

```java
static int factorial(int n) {
    return n <= 1 ? 1 : n * factorial(n - 1);
}
```

There is one **self-calling call site** inside the method body, yet when running `factorial(4)`, the program enters the body of `factorial` with `n = 4, 3, 2, 1`: four executions. The recursive call site inside the method is evaluated only on turns `n = 4, 3, 2`, i.e., three recursive call issuances; in addition, there is the initial call from wherever `factorial(4)` started.

Two consequences:

- Advice at the **execution** of `factorial` can trigger for each body entry if the mechanism covers all four runs.
- Advice at the **recursive call site** can trigger for the three self-calls; the first call to `factorial(4)` belongs to a different call site.

If an advice uses `around` and **proceeds multiple times**, the number of executions can increase relative to the original logic. If advice on a join point itself makes a call matching the same pointcut, there is a risk of unintended reentrancy/recursion; scope limits and guards are needed.

### Note on Counts

The rule "one call event equals exactly one execution event" does not always hold. Advice at a call join point may block calling the target, replace the result, or retry according to policy; errors can also occur before entering the method body. Similarly, an execution join point may originate from reflection or invocation mechanisms without a conventional Java call site that your source code readily points to. **Actual advice counts must be verified according to the semantics of the mechanism in use.**

## 11. What If an Exception Occurs Before Entering the Method Body?

When reading logs, it is easy to mistakenly infer "the caller made the call" as "the callee started running".

Consider:

```java
InvoiceService service = null;
service.issueInvoice();
```

The statement in the caller is syntactically a **call expression**, but execution will throw a `NullPointerException` because the receiver is null, **without running the body of `InvoiceService.issueInvoice()`**. A mechanism woven at the call site may have a different observation point than one woven at execution entry; evaluation order and advice insertion determine what gets observed.

Another situation:

```java
service.issueInvoice(buildInvoiceData());
```

If `buildInvoiceData()` throws an exception while evaluating arguments, the call to `issueInvoice(...)` does not finish preparing and its body does not start running. If you need to distinguish accurately between "attempted to call the API" and "the API was actually entered", you must clearly define the measurement boundary and test exceptions occurring on each side.

Cases such as class access errors, linkage errors, reflection, or native calls also need to be analyzed according to JVM and specific AOP mechanism semantics; do not treat every error around a call expression as an exception thrown by the target body.

## 12. When Using a Proxy/Interceptor, Which Boundary Are We Observing?

A **runtime proxy** receives calls from callers on behalf of a target, runs additional logic, and then forwards the call. It typically observes **calls passing through the proxy** and can establish a useful interception boundary. However, that should not be automatically equated with *every method call join point everywhere* or *every execution join point in the target bytecode*.

```text
caller -> proxy (interception) -> target.method()   [passes through intermediary]
caller -----------------------> target.method()   [direct call]
target.method() -> this.helper()                    [internal call]
```

Only the first path definitely passes through the proxy itself in the diagram. The other two paths can bypass proxy interception. If you want to select **static call sites** from a specific caller, a shared proxy in front of the target generally cannot distinguish each individual source call site by itself. If you want every **execution** including self-invocation, a different weaving technique is sometimes required.

In Java, `java.lang.reflect.Proxy` is interface-based and dispatches calls on the proxy to an `InvocationHandler`. This is a standard interceptor mechanism for learning about advice chains, but **it is not proof that Java SE natively supports full `call`/`execution` pointcuts**. Those two join point kinds belong to an AOP model and exist as weaveable points only when a tool provides corresponding support.

## 13. How Weaving Affects Call/Execution Observation

| Mechanism | Practical perspective | Capabilities/limitations to note |
| --- | --- | --- |
| **Compile-time weaving** | Transforms the program during compilation | Can advise call sites or execution entries if the tool supports it and the code to weave is within the build scope. |
| **Post-compile weaving** | Transforms already-compiled bytecode | Must ensure the right artifacts are transformed; call sites in callers may require weaving the callers as well. |
| **Load-time weaving** | Transforms classes as they are loaded by the JVM | Class loaders, load order, and the list of woven classes affect interception scope. |
| **Runtime proxy/interception** | Observes calls through an intermediary object | Does not automatically cover every call site or internal calls. |

A particularly important point is **which code owns the interception location**:

- To advise a **call site**, the system may have to instrument/weave the caller code containing the call instruction.
- To advise an **execution entry**, the system may need to instrument/weave the class defining the method body.
- If you control only one side (e.g., caller or target library), the feasibility of the join point can differ greatly.

For instance, an application that does not own the bytecode of certain callers may face limitations when trying to weave call sites in those callers. On the other hand, instrumenting the execution of an API you own can be easier to manage because it is centralized at the implementation. This is a consequence of **where code needs to be inserted**, not a promise that a given technique always supports every kind of pointcut.

## 14. `this`, `target`, and Caller/Callee Context

Some AOP models provide ways to bind the *current* object and the *target* object of a join point. Names like `this` and `target` may appear in a pointcut language, though their exact meaning depends on the join point kind and the tool.

In the classic object-oriented call/execution model:

- At a **method call**, the *caller-side this* can be the object executing the code that issues the call (if the call site is inside an instance method); *target* is the receiver toward which the call is directed.
- At a **method execution**, the object executing the method body and the target receiver are normally the same callee instance in a regular instance call.
- For **static methods**, there is no receiver instance in the sense of an instance call. Do not assume `this`/`target` always exist or always hold objects of the same type.
- With **proxies**, the concepts of proxy object, actual target, and runtime receiver must be checked against the specific API; do not impose a single universal mapping across all tools.

These differences explain why pointcuts based on **caller type** often need call sites, while pointcuts based on **implementation type** are often more natural at execution. Still, many systems offer additional ways to infer/constrain via runtime context, so this is a selection guideline rather than an immutable rule.

## 15. Reflection, Method Handles, and Indirect Calls

A method can execute without caller source code containing a direct `target.method()` expression.

Reflection example:

```java
java.lang.reflect.Method method =
        InvoiceService.class.getDeclaredMethod("issueInvoice");
method.invoke(service);
```

This is an **illustrative snippet placed in a scope with a `service` variable, and it can throw checked exceptions**.

The direct Java expression written here is `method.invoke(service)`. Inside the reflection mechanism, the runtime can cause the `InvoiceService.issueInvoice` body to actually run. An **execution weaving** mechanism on the body of `issueInvoice` can observe that execution. A **call** pointcut on the original `service.issueInvoice()` source expression cannot be assumed to match because that expression does not exist at the reflection site above.

APIs such as method handles, proxies, or callbacks have their own call paths. When you must ensure collecting all runs of an implementation, verify that execution weaving covers the indirect invocation mechanisms in use. Do not infer that every `Method.invoke` call is treated like a static call join point of the target method under the same rules.

## 16. Asynchronous Execution: Returning From a Call Does Not Necessarily Mean Work Is Done

Conceptual example:

```java
java.util.concurrent.CompletableFuture<String> result =
        java.util.concurrent.CompletableFuture.supplyAsync(
                () -> expensiveCalculation()
        );
```

This is **illustrative code**, assuming `expensiveCalculation()` returns a `String`.

The `supplyAsync(...)` call on the caller side can return a `CompletableFuture` before the actual computation finishes. The work running on another thread is a different execution, with a different call/execution boundary. Therefore:

- Timing around the **call to the task-launching API** usually measures **submission/scheduling time**, not the full asynchronous processing time.
- Observing the **execution of the task** can measure task run time, if the mechanism can advise that exact execution.
- To measure **end-to-end latency**, you usually need to correlate context between request receipt/submission and task completion.
- Do not assume a caller's `ThreadLocal` automatically propagates intact across executors or asynchronous callbacks.

This shows that distinguishing call/execution is not just about two code locations: it prevents placing metrics, timeouts, or tracing on the **wrong time boundary**.

## 17. Choosing the Right Pointcut for Real Requirements

Ask about the **responsible party** and the **policy scope**.

| Requirement | More suitable direction | Why |
| --- | --- | --- |
| "Log all calls sent by `Checkout` to the payment API" | Call join point at the corresponding caller | Cares about the origin issuing the call. |
| "Measure every time `ChargeService.charge` actually executes" | Execution join point on the callee | Cares about every run of the target. |
| "Track every time a module calls an external library" | Call join point if the caller can be woven | Call origin is the primary factor of the policy. |
| "Apply auditing to every execution of the data-publishing function" | Execution join point if fully supported | Policy is tied to the target behavior. |
| "Measure only how long it takes to enqueue an async task" | Call around the submit/schedule API | Goal is task submission latency. |
| "Measure the actual processing time of an async task" | Task execution or completion observation | Goal is completed work. |
| "Intercept every entry path into an operation, including internal calls" | Verify execution weaving or a guard mechanism on the target itself | A proxy at one entry point can miss internal calls. |

The table indicates **semantic selection direction**, which is not enough by itself to conclude feasibility; the specific tool must provide the join points and required context binding.

### Three Questions Before Writing a Pointcut

1. **Which side does the policy belong to?** Where the caller decides to call, or the behavior the callee must perform?
2. **Which paths need coverage?** Other callers, reflection, internal calls, polymorphism, callbacks, async?
3. **Where does the interception mechanism live?** Can callers be woven, can implementations be woven, or is there only a proxy?

Without answering these three questions, a pointcut that matches cleanly in a demo can still miss real-world cases.

## 18. Testing to Avoid Confusing the Two Join Point Kinds

A quality AOP test suite must include both **matching cases** and **non-matching cases**, as well as distinguish call/execution event counts.

### Key Test Matrix

| Scenario | What must be proven |
| --- | --- |
| Two different callers calling the same implementation | Caller-scoped call advice matches only the defined site; target execution advice can match both. |
| One call site receiving two implementations | Actual execution types can differ due to dynamic dispatch. |
| Caller calling target directly vs. through a proxy | Are proxy-bypassing paths covered? |
| Method calling another method on `this` | Does the system support internal interception or execution weaving? |
| Target throws an exception | Return/throw/finally advice stay on the right boundary and do not alter errors against contract. |
| Null receiver or argument evaluation failure | Was the target body entered; which phase does call instrumentation measure? |
| Reflection/callback | Is execution observed even without a corresponding direct source call? |
| Multithreading and async | Do metrics/context follow the right run? |
| Recursion | Advice applies per *dynamic event*, not per source line. |
| Multiple aspects matching together | Are advice ordering and precedence deterministic and tested? |

You can add **counters** for call and execution advice and run the test paths above. However, interpret counters accurately: an `around` advice may skip or re-invoke `proceed`, so observed counts can legitimately differ according to contract. In pure observation systems, ensure advice does not unintentionally repeat operations.

### Two-Way Verification

- **False negative:** calls/executions that should be monitored but fail to trigger advice.
- **False positive:** calls/executions outside the policy that still trigger advice.

Tests that only verify "the aspect ran" often fail to catch these two bugs. Check both the **selected** set and the **excluded** set of points.

## 19. Common Conceptual Mistakes

1. **"One call site equals one execution."** One call site can execute many times; a call may fail to enter the target body; advice may block/retry depending on contract.
2. **"Call and execution differ only in name."** They belong to two sides of the control-transfer boundary, so their context and interception sets differ.
3. **"Selecting the call on an interface is the same as selecting the execution of the implementation."** Polymorphism allows one call site to lead to multiple implementations.
4. **"One implementation has only one caller."** Multiple classes and multiple locations can call the same method.
5. **"Self-invocation does not create join points."** Model-wise it still has a call and an execution; the limitation lies in the interception mechanism being used.
6. **"Proxies automatically support every kind of pointcut."** A proxy sees calls passing through it; method-call weaving at every call site and method-execution weaving are two different capabilities.
7. **"Having the caller stack trace makes execution equivalent to call."** The stack can be affected by reflection, tail behavior, inlining, async, and runtime infrastructure; stack inspection does not change join point nature.
8. **"The call returning means the async work is done."** Task-submission APIs can return before the task actually completes.
9. **"Every exception seen at a call was thrown by the target."** A null receiver or argument evaluation error can prevent the target body from ever being entered.
10. **"A pointcut that looks right at build time is enough."** You must verify runtime call paths, the actual set of woven classes, and advice ordering.

## 20. Reinforcement Exercises

1. **Swap implementation:** In `CallVsExecutionDemo`, change the argument to `useInTitle` from `upper` to `bracket`. Which call site stays the same, and which execution target changes?
2. **Add a new caller:** Write a third function that calls `Formatter.format`. If you select only the call site in `useInReport`, is the new call in scope? What if you select execution of `UpperFormatter.format`?
3. **Check internal call:** Add `UpperFormatter.normalize` and call it inside `format`. Distinguish the existence of the join point from the ability to intercept that call with a proxy.
4. **Test exception:** Use `useInReport(upper, "fail")` to list the exact sequence of events at both boundaries; explain why there is no "return".
5. **Analyze recursion:** For `factorial(4)`, count how many times execution enters the body and how many times execution passes through the recursive call site, excluding the initial call site.
6. **Design metrics:** If you want to measure the actual execution time of async work, why is measuring only around the `supplyAsync(...)` call insufficient?
7. **Design pointcuts:** Give one realistic policy that requires caller context and another that only needs to know the callee; explain why the same join point kind should not be used for both.

**Self-check:** If two callers invoke the same method, is the call join point the same? If one caller invokes through an interface and runtime selects two implementations, is the execution the same? Can a method run via reflection without a direct call expression in source? Does an error occurring before method entry count as an execution of the target?

## Conclusion

**Method call** answers **"where did the call originate?"**, while **method execution** answers **"which method actually ran?"**. They follow one another in a simple synchronous call, yet diverge clearly with multiple callers, dynamic dispatch, internal calls, reflection, pre-entry errors, and asynchronous execution. Choosing the join point kind according to policy intent—and then verifying real weaving/interception boundaries—helps an aspect take effect **at the right place, with sufficient scope, and with accurate semantics**.