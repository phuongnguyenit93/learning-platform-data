# A Join Point Is an Interceptable Point in the AOP Execution Model

## 1. What Is a Join Point?

In **Aspect-Oriented Programming (AOP)**, a **join point** is **a defined point in the execution model of a program where the AOP mechanism allows attaching additional behavior**. This attached behavior is usually called **advice**; the set of points to affect can be expressed using a **pointcut**.

The definition should be understood in two layers:

1. **A meaningful point in the execution flow:** for example, before a method starts, at a method call, when a field is read, or when an exception is handled.
2. **A point belonging to the join-point model supported by the tool:** an event occurring at runtime is not necessarily a join point if the AOP mechanism being used cannot recognize or intervene at it.

For example, an application has methods `PaymentService.pay()` and `RefundService.refund()`. We want to measure the duration of each business execution:

```text
User calls pay()
        |
        v
[pay() execution point starts] <-- join point where start-timing advice can attach
        |
   payment processing
        |
        v
[execution point ends]         <-- advice can record result/duration
```

This diagram is **conceptual**. In an AOP model with *method execution* join points, entering the execution of `pay()` is a join point; `around` advice can wrap that execution. Not every arbitrary line of code or moment in time automatically supports placing advice.

**Important distinction:** join point tells you **which points can be intervened at**, pointcut answers **which points to select**, and advice describes **what to do at the selected points**.

## 2. Join Points Exist in the Execution Model, Not Only in Source Code

A program can be viewed in terms of **static structure** (classes, functions, statements) and **dynamic progression** (calls, branches, exceptions, execution flows). Join points relate to both:

- **An identifiable location or execution-point type:** for example, the call site `gateway.charge()` inside `checkout()`, or the start of executing `charge()`.
- **An occurrence when the program runs:** each pass through that location can carry different context such as parameters, target object, return value, or exception.
- **The tool's intervention capability:** some tools transform compiled code; some tools intercept calls through an intermediary object. They do not necessarily observe the same points.

Some AOP systems use the term **join-point shadow** for the static location in code corresponding to join points that can arise at runtime. For instance, a call written once inside a loop can produce multiple join-point occurrences:

```java
for (int i = 0; i < 3; i++) {
    payment.pay(i);
}
```

If the mechanism can select the call site `pay(i)`, **one call site** can produce **three executions at that point**, each with a different value of `i`. Do not equate "one line of code" with "one join-point execution."

When a pointcut contains conditions on runtime parameters or state, the fact that a static location can potentially match does not guarantee that **every dynamic occurrence** satisfies the condition. For example, intervening only when the payment amount exceeds a threshold; calls at the same site with different amounts can yield different match outcomes.

## 3. How Do Join Point, Pointcut, Advice, and Aspect Work Together?

| Concept | Role | Example |
| --- | --- | --- |
| **Join point** | An execution point/event in the model that can be intervened at | An execution entry of `pay()` |
| **Pointcut** | Condition/rule selecting a set of join points | Selecting executions of payment operations |
| **Advice** | Behavior attached to selected join points | Logging, timing, policy checks |
| **Aspect** | Unit modularizing a cross-cutting concern, typically holding pointcuts and advice | `AuditAspect` |
| **Weaving** | Mechanism combining advice with selected points in the program | Transforming code or intercepting calls at runtime |

A **generic AOP pseudocode** example (not directly compilable Java syntax):

```text
aspect AuditPayment:
    pointcut paidOperations =
        executionsOf(PaymentService.pay)
        OR executionsOf(RefundService.refund)

    before paidOperations(context):
        audit("start", context.operationName)

    afterFinally paidOperations(context):
        audit("end", context.operationName)
```

In this example:

1. Executing payment/refund operations produces corresponding execution points, **if this point type is supported by the tool**.
2. `paidOperations` is the pointcut selecting appropriate join points.
3. The two advice definitions record information before and upon completion of the operation.
4. The aspect packages the audit policy description; weaving makes the advice actually run at the selected points.

The syntax `executionsOf` and `afterFinally` in the example only conveys the idea; each AOP language/tool has different conventions and capabilities. **Declaring a pointcut alone does not create new join points outside the model supported by the tool.**

### 3.1. How Does a Join Point Differ from a Helper Call?

In regular code, a developer inserts explicit calls:

```text
logStart()
pay()
logEnd()
```

In AOP, the business author may just call `pay()`; the pointcut and weaving mechanism cause logging to be applied at the selected execution point. The benefit lies in **modularizing a policy spread across many places**, though the actual flow must be documented and tested because advice may not appear inside the business method body.

### 3.2. How Does a Join Point Differ from a Business Event?

A **business event** such as `OrderPaid` is information actively emitted by the application to describe a domain occurrence. A **join point** is a location/event defined by the AOP execution model. They can relate, but they are not synonymous: returning from `pay()` does not by itself prove that an external system has confirmed payment, and an event may be emitted after multiple asynchronous steps.

## 4. Common Types of Join Points

**There is no mandatory list of join points shared across all AOP platforms.** One model may cover many types; a simple mechanism may only intercept method calls passing through an intermediary layer.

| Execution point type | Meaning | Use case |
| --- | --- | --- |
| **Method execution** | When the body of a method executes | Measuring processing time of a method |
| **Method call** | At the code site calling a method | Observing a call from the caller's side |
| **Constructor call/execution** | When calling or executing object construction logic | Tracking object creation activity |
| **Field get/set** | When reading or assigning a field's value | Observing state access |
| **Exception handler** | When control flow enters exception-handling code | Recording error-handling paths |
| **Initialization/static initialization** | Points in the initialization lifecycle (if supported) | Analyzing initialization phases |
| **Other tool-defined events** | Exist only if describable by the join-point model | Platform-specific interception points |

A few points to keep in mind:

- **Reading a field** and **calling a getter** can be two different kinds of operations; never treat them as always equivalent.
- **Calling a constructor** differs from **executing the constructor body**, and some models also distinguish initialization stages.
- **Throwing an exception** and **entering a catch handler** are two different events. A tool supporting only handler join points does not mean it can intervene at every `throw` statement.
- A tool supporting method execution does not necessarily support field access, native operations, specially optimized code, or every call in the runtime environment.

It is the **join-point model of the AOP solution** that defines the set of points where advice can apply. Do not infer from the names of common point types that a specific tool supports all of them.

## 5. Method Call vs. Method Execution: Two Different Perspectives

This is an essential distinction when studying join points at a deeper level.

Suppose we have Java code:

```java
class PaymentGateway {
    void charge() {
        System.out.println("charging");
    }
}

class CheckoutService {
    void checkout(PaymentGateway gateway) {
        gateway.charge();
    }
}
```

This is an **illustrative snippet** (not a standalone program with `main`).

- **Method-call join point** sits on the **caller side**, corresponding to the `gateway.charge()` expression inside `checkout()`. Context may involve the caller's location, type, and caller object.
- **Method-execution join point** sits on the **callee side**, corresponding to running the body of `charge()`. Different calls to the same method can enter the same execution join-point kind.

Diagram:

```text
CheckoutService.checkout()              PaymentGateway.charge()
    |                                           |
    |-- gateway.charge() ---------------------->|
    ^                                           ^
    |                                           |
  call join point                         execution join point
  (caller side)                           (callee side)
```

This distinction has practical consequences:

1. Multiple call sites can target the same executing method.
2. One call site can lead to different implementations via polymorphism or dynamic dispatch.
3. Library code, reflective calls, tool-generated calls, or special call paths may fall outside the configured weaving scope.
4. Advice attached on the call side may gather different context than advice attached on the execution side.

**Do not equate** a method name in a pointcut with "every path running through this method"; you must verify which kind of join point the pointcut selects.

### 5.1. Interaction with Polymorphism

For example, a variable has interface type `PaymentGateway` yet points to a concrete implementation at runtime. The declared type at the call site, the invoked method signature, the runtime object type, and dispatch to the actual execution body **can differ**. Depending on the language and tool, pointcut conditions based on static type versus runtime type can match differently.

When verifying, distinguish:

- The method type/signature seen from the **call site**.
- The type/signature of the **actual execution**.
- The **caller** object and the **target** object (if provided by the tool).
- The **actual argument values** at a specific call.

## 6. Runnable Java 17 Example: Interception Boundaries via Proxy

Standard Java has no built-in AOP syntax. To clearly observe the effect of an **interception mechanism**, we use `java.lang.reflect.Proxy` in the JDK to intercept **calls passing through an interface proxy**. This is an **interception technique example**, not a general AOP system and not proof that all join-point types are supported.

Create file `JoinPointDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class JoinPointDemo {
    interface TaskService {
        void outer();
        void inner();
    }

    static final class TaskServiceImpl implements TaskService {
        @Override
        public void outer() {
            System.out.println("body:outer");
            inner();
        }

        @Override
        public void inner() {
            System.out.println("body:inner");
        }
    }

    public static void main(String[] args) {
        TaskService target = new TaskServiceImpl();
        TaskService proxy = (TaskService) Proxy.newProxyInstance(
                TaskService.class.getClassLoader(),
                new Class<?>[] { TaskService.class },
                (ignoredProxy, method, arguments) -> {
                    System.out.println("before:" + method.getName());
                    try {
                        return method.invoke(target, arguments);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    } finally {
                        System.out.println("after:" + method.getName());
                    }
                }
        );

        proxy.outer();
        proxy.inner();
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac JoinPointDemo.java
java JoinPointDemo
```

Exact expected output:

```text
before:outer
body:outer
body:inner
after:outer
before:inner
body:inner
after:inner
```

**Detailed explanation:**

- `proxy.outer()` goes through the proxy so the handler is invoked and prints `before:outer`; it then forwards to `target.outer()`.
- Inside `target.outer()`, the call `inner()` is a call on the target object itself; it **does not go back through the proxy**, so there is no `before:inner` or `after:inner` for this internal call.
- `proxy.inner()` at the end of the program is a call **through the proxy**, so the handler prints both `before:inner` and `after:inner`.

The example helps distinguish **"a method was executed"** from **"a call passed through a specific interception mechanism."** In this proxy-based interception model, the interceptable point is a call passing through the proxy; direct execution on the target object is not automatically intercepted. An AOP solution that weaves into program code may observe other execution points. This is a **limitation of the implementation mechanism**, not a universal law that all AOP skips internal calls.

## 7. What Happens When Advice Intervenes at a Join Point?

Once a pointcut selects a join point and weaving has applied advice, auxiliary behavior can run at different times relative to the original operation:

```text
Single operation execution
  |
  +--> before advice
  |
  +--> original processing
  |       |
  |       +--> normal return --------> after returning
  |       |
  |       +--> throws exception -----> after throwing
  |
  +--> exit/finally advice (if supported)
```

**Around advice** can wrap the entire sequence, depending on the tool's semantics. Pseudocode:

```text
around selectedExecution(joinPointContext):
    startedAt = monotonicClock()
    try:
        result = proceed(joinPointContext)
        recordSuccess(joinPointContext, monotonicClock() - startedAt)
        return result
    catch error:
        recordFailure(joinPointContext, error)
        throw error
```

This is **pseudocode**, not standalone Java. `proceed` denotes continuing into the wrapped operation. Using a monotonic clock calculates duration; rethrowing the error preserves the failure signal, within the semantics of the advice mechanism.

Advice types have different meanings:

- **Before:** occurs before the selected processing, though it does not necessarily have permission to alter the result.
- **After returning:** applies only on normal completion.
- **After throwing:** handles paths exiting with an exception.
- **After/finally:** runs for all exit paths if provided by the tool.
- **Around:** can decide whether to proceed, ordering, and result/exception handling; requires special care.

Not every system has all of these advice types; boundaries and application order must be determined according to the actual AOP model.

### 7.1. A Join Point Does Not Decide Error Policy

A join point only specifies **where intervention can occur**. It does not by itself decide:

- Whether to continue the original operation.
- Whether to transform the return value.
- Whether to catch, replace, or rethrow an exception.
- Whether to retry the original operation on failure.

Those decisions belong to the advice and the application contract. An around advice that accidentally calls `proceed` twice can cause an operation with side effects to execute twice; this is dangerous for payments, notifications, or data updates.

## 8. Context Available at a Join Point

A join point can carry **context** for advice. The amount of information depends on the join-point type and tool:

| Context element | What is it for? | Notes |
| --- | --- | --- |
| Join-point kind | Distinguish call, execution, field access… | Set of point kinds varies by tool |
| Method/member signature | Identify the operation | Static and actual target signatures may differ |
| Source location | Trace origin point | May be absent in compiled code without debug info |
| Caller/target object | Track object context | Some join-point types lack one or both |
| Actual arguments | Classify, measure, or check rules | Beware sensitive data and mutable data |
| Return value | Observe successful outcome | Available only after normal completion if supported |
| Exception | Record failure path | Available only at appropriate moments/advice types |

Many AOP frameworks define a join-point context object, but API names and property sets are not uniform. Avoid designing advice around data that the join-point type or execution mechanism does not guarantee to provide.

**Privacy and security concern:** automatically logging all arguments/results can expose passwords, access tokens, or personal data. When using join points for observability, choose required metadata selectively, mask sensitive data, and define an appropriate retention policy.

## 9. Weaving Decides Which Points Actually Take Effect

Conceptually, a join point lives in the execution model; for advice to run at that point, the system needs a **weaving/interception** mechanism.

Common implementation approaches:

1. **Compile-time weaving:** combines behavior into code during compilation.
2. **Load-time weaving:** combines or transforms code when components are loaded into the runtime environment.
3. **Runtime interception/weaving:** uses runtime mechanisms, which may include proxies or other transformation/interception techniques.

These three approaches do not have the same join-point selection capability. For instance, a proxy only sees calls going through that proxy; a bytecode transformation mechanism can affect execution points inside class bodies that a proxy cannot see, if designed and configured accordingly.

**Do not deduce that merely writing a pointcut selecting `execute()` means every call path is intercepted.** Verify:

- **Join-point kind:** call or execution, or another kind?
- **Woven code scope:** your own application, library code, dynamically loaded code?
- **Call paths:** external, internal, via proxy, reflective, or native?
- **Tool capability:** does it support the exact point kind and target object?
- **Application order:** if multiple advice match, which runs before/after?

A call untouched by advice may be because **that point lies outside the model or interception scope**, not necessarily because the pointcut expression was written wrong.

## 10. Advanced Scenarios to Understand Accurately

### 10.1. One Static Site, Many Runtime Occurrences

A method can be called many times, concurrently across multiple threads and with different arguments. Each pass through a join point is a **dynamic occurrence**. Timing advice must not share a single timestamp variable that can be overwritten across calls; state should be kept per corresponding execution.

In programs with recursion, the same method execution site can appear multiple times nested. Advice around recursive operations must preserve nested call relationships and avoid assuming only one active start/end exists at a time.

### 10.2. One Join Point Matches Multiple Pointcuts

A single execution of `pay()` can simultaneously be selected by audit, timing, and authorization pointcuts. The wrapping order around the operation can change semantics:

```text
Audit(Authorization(Timing(pay)))
```

In this illustrative order, audit can see a call rejected for lack of permission, while the inner timer only measures calls that pass the check. If reversed to `Authorization(Audit(Timing(pay)))`, an early rejection may not be audited by the inner advice. How tools choose default ordering varies: **explicitly specify the order, then test both success and failure paths**.

### 10.3. Dynamic Condition Checks

A pointcut can select join points based on both structural conditions (method kind, object type) and runtime conditions (argument values, state). In that case:

- The static site belongs to the **potentially matching set**.
- A specific occurrence is **actually handled by advice** only when the dynamic condition holds.
- Dynamic conditions can increase checking overhead; conditions relying on mutable state can make observability unpredictable.

Selecting points with overly broad rules causes unintended effects; overly narrow rules miss points that need protection.

### 10.4. Asynchrony and Timing Boundaries

Suppose `startPaymentAsync()` returns a task object or future immediately, and the actual work completes later. Advice around **the method execution returning** may measure task-creation time, **not necessarily the time until payment completes**.

To track an entire asynchronous job, the design must choose the real completion boundary (such as callback/completion) and manage context across threads/tasks. Do not treat every method return as business completion.

### 10.5. Effects of Optimization and Unmanaged Code

JIT, native code, separately loaded libraries, reflection, or compilers can alter execution. Join-point visibility and advice preservation depend on the AOP tool's guarantees and where weaving is installed. Whether a method is inlined or optimized should not be guessed as always losing or always keeping join points across all systems.

### 10.6. Join Points Are Technical Boundaries, Not Automatic Security Guarantees

If using advice at join points for access control, prove that **every entry path needing protection** passes through the interception point. If a direct call path bypasses the proxy or an unwoven call exists, the policy can be bypassed. Critical safety invariants must be designed with clear trust boundaries and thorough verification.

## 11. How to Design and Verify a Set of Join Points

When applying an AOP policy across multiple operations, proceed step by step:

1. **Identify the concern:** e.g., timing payment operations; do not mix with price-calculation algorithms.
2. **Identify the desired boundary:** do you want to measure *the external call* or *the method execution*, before creation or after completion?
3. **Choose a tool-supported join-point kind:** method call, execution, field access, or another type; verify actual implementation capabilities.
4. **Express a minimal pointcut:** select intended points; avoid overly broad wildcards or accidental name dependencies.
5. **Define advice and ordering:** results, exceptions, single vs. multiple runs, and prevention of execution.
6. **Test behavior:** a path that must be intercepted; a path that must not be intercepted; internal/polymorphic calls if relevant; errors, concurrency, and asynchrony.
7. **Check overhead and observability:** performance impact, recorded data, traceability, and data-sensitivity policies.

Example test-case table for a system wanting to time every execution of a group of operations:

| Scenario | Expected outcome | What to verify |
| --- | --- | --- |
| Call `pay()` on standard path | Measured once | Point matches pointcut and advice runs |
| Call `pay()` via another path | Per designed policy | Whether that path is inside weaving scope |
| Internal call within the same object | Per tool's actual guarantees | Whether bypassed due to proxy |
| Method throws error | Measured and error state recorded if required | Advice does not swallow exception |
| Multiple concurrent threads | Per-call data does not collide | Timestamps/context scoped per invocation |
| Call asynchronous task | Measures declared boundary | Method return vs. task completion |
| Method outside the list | Unaffected | Pointcut is not overly broad |

Testing **non-matching** cases is essential, because an overly broad pointcut can cause bugs even when all cases needing intervention work.

## 12. Common Misconceptions

**Confusing "anywhere a statement can be placed" with a join point.** Join points only include points defined and supported by a specific AOP model. Not every line of code, addition operation, or runtime event has an independent join point.

**Confusing join point with pointcut.** A join point is an execution point/event; a pointcut is a rule selecting many points. One pointcut can match many points and one point can match many pointcuts.

**Confusing method call with method execution.** Method call views from the call site; method execution views from the executed body. This affects where advice runs and what context is observable.

**Confusing calls through a proxy with all executions of the target.** A proxy only sees calls passing through it. Other weaving mechanisms may have a broader point set or different limits.

**Assuming advice cannot affect business logic.** Around advice can skip, re-invoke, or transform results if the mechanism allows. The original operation's contract must be explicitly controlled.

**Assuming seeing a method return means asynchronous work is done.** A method returning a future or handle may finish before the actual work.

**Assuming observing a join point guarantees every call path is protected.** An important policy must verify weaving scope and alternate access paths, not just pointcut syntax.

## 13. Self-Check Questions

**1. A call site `pay()` sits inside a loop that runs five times. How many join points are there?**

There can be **one static site** corresponding to multiple runtime occurrences — usually five times, if each iteration passes through that site. Whether the tool actually selects/intervenes depends on the pointcut and weaving mechanism.

**2. Why did advice for `inner()` not run during the `outer() -> inner()` call in the Java example?**

Because the internal call is made directly on `target`, not through `proxy`. The separate `proxy.inner()` call afterward goes through the proxy and is intercepted. This is a characteristic of the proxy-based interception example.

**3. When do you need to distinguish call and execution join points?**

When caring about the caller side vs. callee side, multiple call sites to the same method, polymorphism, woven code scope, or metadata only available on one side.

**4. If a join point is selected by two aspects, are the two advice guaranteed to run in the order written in code?**

No general conclusion can be drawn. You must verify the priority/ordering rules of the AOP mechanism in use and test advice composition, especially when advice can reject operations or alter exceptions.

**5. Should you use join points to measure completion time of an async task solely via advice around the initiating method?**

Insufficient in many cases. That advice may only measure the method creating/returning the task; you must identify the work-completion point and bind context properly.

## 14. Key Takeaways

**A join point is an interceptable point in the execution model supported by the AOP solution.** Only at points selected by a **pointcut** can **advice** be combined via **weaving/interception**. Understanding and using AOP safely requires distinguishing *static site* from *dynamic occurrence*, *call* from *execution*, and *intended point of intervention* from *point the tool actually intercepts*. This is the foundation for designing, explaining, and verifying aspects without obscuring program execution flow.