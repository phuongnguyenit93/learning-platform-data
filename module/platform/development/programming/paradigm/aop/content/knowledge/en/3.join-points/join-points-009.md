# Operations Outside the Join Point Model of the Tool in Use

> **Objective:** Understand why an activity happening in a program is not necessarily a **join point** recognized by an Aspect-Oriented Programming (AOP) tool; distinguish boundaries of the **join point model**, **pointcuts**, **weaving**, and **execution paths**; determine for yourself what can and cannot be intercepted, as well as how to choose a suitable mechanism so important behavior is not missed.

## 1. A Real Behavior in a Program Is Not Necessarily a Join Point

A Java program can create objects, call methods, read/write fields, switch execution threads, throw and catch exceptions, synchronize, invoke native code, send network requests, or mutate data in external systems. All of these are real operations. Yet **not every operation is a join point of the AOP tool in use**.

In AOP, a **join point** is a point or event in the execution model that an AOP mechanism can identify and attach additional behavior (*advice*) to, when the relevant code lies within the mechanism's processing scope.

Key distinction:

- **Actual operation:** any work the system performs.
- **Model join point:** a kind of point/event that the AOP tool **defines as advisable**.
- **Pointcut-selected join point:** a point belonging to the model and satisfying the selection expression.
- **Weaving/execution-path covered join point:** a point that the aspect-combining mechanism **actually** can observe in the running program.
- **Executed advice:** the observed result when all requirements on model, selection, deployment, and execution flow are satisfied.

For example, a mechanism that only intercepts **method calls through an interface proxy** will not automatically turn a field assignment `order.status = "PAID"` into a join point seen by the proxy. Broadening a pointcut from "one method" to "every method" **does not turn field assignment into a method call through a proxy**.

Conversely, an AOP model supporting **field set** join points can intervene on field assignments given appropriate conditions and weaving scope. Therefore, we cannot generalize that "AOP cannot intercept field writes"; the accurate conclusion is **"does the specific mechanism under consideration support that join point kind?"**.

## 2. Four Layers Determining Interception Capability

An operation can be evaluated from outside in via four questions:

```text
Operation to observe
         |
         v
(1) Does the operation kind belong to the JOIN POINT MODEL?
         |
         v
(2) Does the POINTCUT select that exact point?
         |
         v
(3) Is the code/execution path within WEAVING SCOPE?
         |
         v
(4) At runtime, does the event cross the interception mechanism
    and satisfy dynamic conditions?
         |
         v
Advice can be triggered
```

This is a **conceptual analysis model**. A real tool may perform steps in a different order or optimize certain steps, yet the four questions remain useful for diagnostics.

| Layer | Question | Example reason advice did not run |
|---|---|---|
| **Join point model** | Does the tool support this *kind* of point? | Only supports method invocation via proxy, does not support field write |
| **Pointcut** | Does the point match selection criteria? | Pointcut selects `save*`, whereas the method is `commit()` |
| **Weaving scope** | Is the relevant code inside the mechanism's processing scope? | A library/module was excluded from weaving scope |
| **Runtime path / dynamic match** | Did the specific run cross the interception boundary and satisfy conditions? | Direct call to the target object instead of going through proxy; arguments did not match |

**Prerequisite:** If an operation **does not belong to the join point model**, no pointcut in **that same model** can select it. To cover the behavior, you may need to change design boundaries, use another weaving mechanism, use a different instrumentation tool, or observe events at a more appropriate level.

## 3. Join Points Differ From Individual Statements and Side Effects

A common mistake is inferring: "There are 15 lines of code in this method, so there must be 15 join points."

A join point is not synonymous with a **line of code**, **expression**, **JVM instruction**, or **business side effect**.

Example:

```java
total += price;
order.status = "PAID";
System.out.println("Paid");
```

This is an **isolated illustrative snippet**, not a standalone runnable program. In it:

- `total += price` performs reads/computation/assignment depending on variable form, yet is not necessarily a join point in every AOP system.
- `order.status = "PAID"` is a field write; it can only be a **field set** join point if the model and weaving scope support it.
- `System.out.println(...)` involves a method call. A mechanism supporting method call or method execution **may** select it, though where code is woven and pointcut conditions still apply.

Similarly, facts like "sent an email", "wrote to the database", or "completed a transaction" **are not join points by themselves**. They are events or outcomes with business meaning; a join point can only represent a suitable technical boundary if we define it and the tool can observe it.

## 4. Join Point Kinds That Differ Across AOP Models

There is no single list of join point kinds applicable to every mechanism. A code/bytecode-level AOP model can be richer than a mechanism based on routing calls through an intermediary object.

| Program operation | Capability across AOP models | Question to verify |
|---|---|---|
| **Method execution** | Supported differently by many models | Selected at the method body or at a proxy wrapping the call? |
| **Method call** | Some models treat it as a distinct join point; some do not | Can it intervene at the **call site**? |
| **Constructor call** | Supported only by some mechanisms | Does the mechanism handle instance creation expressions? |
| **Constructor execution** | Supported only by some mechanisms | Does it detect when a constructor actually runs? |
| **Object initialization** | Some models define this separately | What are initialization scope and advice order? |
| **Field read** (*field get*) | Not a default capability of every tool | Can it weave field accesses or only methods? |
| **Field write** (*field set*) | Same as field get | Are direct assignments, reflection, or special accesses covered? |
| **Exception handler** | Some models include this join point kind | Intervenes at the `catch` block or only around the failing method? |
| **Class initialization, synchronization ops, or lower-level events** | Depends on model and extensions | Is the event kind in the actual specification? |
| **Out-of-process events** (messages, DB rows, filesystem changes by another process) | Do not automatically become Java program join points | Should observation sit at the API, protocol, or owning system? |

**Do not memorize the table as rigid rules** like "field access can never be intercepted". The exact same operation can be a join point in one model and nonexistent in another.

### 4.1. Method Call Differs From Method Execution

- **Call:** the location where the program **issues the call**.
- **Execution:** the target method body **being executed**.

One method can be called from many places. With call-site weaving, caller-selection rules make sense; with execution weaving, the executed method itself is central. Do not assume a tool has both kinds just because it "intercepts methods".

### 4.2. Field Reads/Writes Differ From Getter/Setter Calls

```java
account.balance = 100;
int x = account.balance;
```

If the program replaces these with `account.setBalance(100)` and `account.getBalance()`, we have **changed the design boundary** to method calls. A tool intercepting methods can intervene on getters/setters when calls pass through its mechanism, yet **does not automatically** intervene on other direct field assignments/reads.

Nor do getters/setters automatically represent **every way** state changes: initialization in constructors, direct access, reflection, or other language/runtime mechanisms still exist.

### 4.3. Exception Handlers Differ From "After Throwing an Exception"

Advice running when **a method terminates with an exception** is behavior around a selected method join point. It is not synonymous with a join point at **an exception handling block**.

If a model has an *exception handler* join point, that is a separate point kind tied to where the exception is handled. "Intercepting every `throw` statement" is yet another requirement and does not follow automatically from supporting after-throwing advice.

## 5. Why Proxy Limitations Get Mistaken for AOP Limitations

In Java, one way to create interception points is routing calls through an **intermediary object**. Standard Java Dynamic Proxy lets you create an object implementing one or more interfaces and handle **interface method** calls via `InvocationHandler`.

If the caller calls via the proxy, the handler has a chance to intervene. If the caller holds a reference to the target object and calls it directly, the handler **does not automatically run**.

Boundary illustration:

```text
caller --> proxy(TaskService) --> handler --> target.execute()
                 |
                 +--> observation point via proxy

caller ------------------------> target.execute()
                                      |
                                      +--> bypasses proxy handler

target.execute() --> this.internal()
                         |
                         +--> not a new call through the proxy
```

This is a limitation of **routing through an intermediary object**, not the general definition of AOP.

A mechanism weaving directly into code can observe other join point kinds; at the same time, that mechanism itself can still be bounded by which classes are woven, class-loading timing, configuration, and the point kinds it defines.

## 6. Java 17 Example: What a Proxy Actually Observes

The following program uses Java Dynamic Proxy to **illustrate a limited set of join points**. It is not an AOP framework and does not implement advanced join point kinds.

Save file `JoinPointCoverageDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class JoinPointCoverageDemo {
    interface TaskService {
        void execute(String task);
        void ping();
    }

    static final class TaskServiceImpl implements TaskService {
        private int completed;

        TaskServiceImpl() {
            System.out.println("target.constructor");
        }

        @Override
        public void execute(String task) {
            System.out.println("target.execute " + task);
            internal();
            completed++;
        }

        @Override
        public void ping() {
            System.out.println("target.ping");
        }

        private void internal() {
            System.out.println("target.internal");
        }

        static void staticCheck() {
            System.out.println("target.staticCheck");
        }
    }

    public static void main(String[] args) {
        TaskServiceImpl target = new TaskServiceImpl();

        TaskService proxy = (TaskService) Proxy.newProxyInstance(
                TaskService.class.getClassLoader(),
                new Class<?>[] {TaskService.class},
                (proxyObject, method, values) -> {
                    System.out.println("intercept " + method.getName());
                    try {
                        return method.invoke(target, values);
                    } catch (InvocationTargetException e) {
                        throw e.getCause();
                    }
                }
        );

        System.out.println("-- proxy path --");
        proxy.execute("A");
        proxy.ping();

        System.out.println("-- direct path --");
        target.execute("B");
        TaskServiceImpl.staticCheck();

        System.out.println("completed " + target.completed);
    }
}
```

Compile and run with Java 17 or newer:

```bash
javac JoinPointCoverageDemo.java
java JoinPointCoverageDemo
```

**Expected exact stdout:**

```text
target.constructor
-- proxy path --
intercept execute
target.execute A
target.internal
intercept ping
target.ping
-- direct path --
target.execute B
target.internal
target.staticCheck
completed 2
```

### 6.1. Analyzing Each Operation

| Operation | Handler `intercept` line present? | Reason |
|---|---|---|
| `new TaskServiceImpl()` | No | Java Dynamic Proxy is created **after** the target is constructed; it does not wrap the target's constructor |
| `proxy.execute("A")` | **Yes** | Interface method call passes through the proxy |
| `proxy.ping()` | **Yes** | Interface method call passes through the proxy |
| `internal()` called inside `execute()` | No new intercept | Internal call to a private method on target does not pass through the proxy |
| `target.execute("B")` | No | Caller directly uses the target reference |
| `TaskServiceImpl.staticCheck()` | No | Static call does not pass through the proxy's interface methods |

**Key point:** the absence of an `intercept` line for an operation in this example **only demonstrates the limits of the Java Dynamic Proxy mechanism deployed here**. It does not prove that no AOP tool can observe constructors, private methods, or static methods.

`completed` ending at `2` shows that both `execute("A")` and `execute("B")` **ran business logic**, even though the handler observed only one call path. Never infer from "advice did not run" that "the business operation did not occur".

### 6.2. Why Does the Example Have `InvocationTargetException`?

In `method.invoke(target, values)`, if the target method throws an error, the reflective call can wrap the cause in `InvocationTargetException`. The handler unwraps it with `e.getCause()` so outer callers receive the original error. This is a property of reflection in the **illustrative example**, not a general definition of advice.

To confirm whether a real mechanism preserves exceptions, return values, and business invocation counts, write tests against that contract, especially when `around` advice is involved.

## 7. Pointcut Conditions Cannot Expand the Set of Join Point Kinds

Suppose an AOP model has a supported set of join point kinds:

```text
SupportedTypes = {method execution}
```

We write a very broad pointcut:

```text
P = select every matching method
```

**Even if P selects every method, it does not conjure up new `field set` or `constructor call` kinds.** A pointcut expression selects over the domain supplied by the model, much like a filter can only pick elements present in the input set.

Separate two conclusions:

- **"There is no join point of that kind"**: cannot be selected by any pointcut in the current model.
- **"Join points of that kind exist, yet the pointcut did not select them"**: revisit the expression, condition config, or dynamic values.

A sensible diagnostic order checks the join point kind **first**, and only then examines selection expressions.

## 8. Weaving Scope: Supported Join Point Kind, Yet Code Remained Unprocessed

An AOP tool supporting method execution at the code level does not mean every class in the JVM has been woven.

Practical causes can include:

- The class belongs to a module/library **outside the configured weaving scope**.
- The class loaded before the proper interception mechanism became active; retransforming classes may not be supported.
- The runtime environment or packaging forbids transforming certain classes.
- The model applies only to objects created and managed across a predetermined boundary.
- An execution path goes straight to the target object instead of an intermediary layer.
- The point in question lies in native code or out of process, outside the representation handled by the mechanism.

These causes must be verified **on the running program**. Looking solely at a pointcut and declaring "every call is intercepted" is insufficient.

### 8.1. Static Join Point Exists in the Program, Yet Does Not Occur at Runtime

Some pointcuts select a valid code location, yet the branch containing that location **is not executed** in a specific test case. Advice not running then is the right behavior.

For example, `if (false)` in a hypothetical snippet prevents the call from happening; do not blame weaving. Separate **defined points** from **dynamic occurrences of points**.

### 8.2. Not Every "Same-Named Call" Is the Same Point Kind

A call made via reflection, method handles, generated code, or special runtime techniques can follow a different execution path from a direct source call. A mechanism weaving at **constructor/method execution** can observe the woven code body even when the caller uses reflection; a mechanism placed at **static call sites** may have different coverage. Do not assign identical conclusions to two mechanisms simply because both "do AOP".

## 9. `private`, `static`, `final`: There Is No Universal Negative Rule

The three Java keywords `private`, `static`, and `final` often appear in statements like "AOP cannot intercept...", yet the technical reasons must be understood.

### 9.1. Private Methods

Private methods **cannot be overridden by subclasses** via normal polymorphism. Thus a mechanism that intercepts solely by overriding methods in a subclass has limits on private methods. A mechanism weaving directly at the code execution point can have different capabilities.

### 9.2. Static Methods

Static methods belong to classes and are not polymorphically dispatched via instance references like interface methods. An interface method proxy cannot automatically represent all static calls. Tools weaving at call sites or method executions can offer different capabilities depending on the model.

### 9.3. Final Methods and Final Classes

If an interception approach requires creating a subclass and overriding a method, **final methods cannot be overridden**, and **final classes cannot be subclassed**. This is a limitation of subclass-based mechanisms.

**Do not conclude that final methods can never be observed.** An interface proxy can intercept a call at the proxy layer **before delegating to the implementation method** even when the implementation carries the `final` modifier; a bytecode weaving mechanism has yet another boundary.

### 9.4. Self-Invocation

A method called via `this.otherMethod()` or implicit `otherMethod()` from inside the object can bypass an outer proxy. Yet this is a consequence of **call routing through a proxy**, not a universal property asserting AOP cannot observe internal calls.

When encountering a restriction, always ask: **"Is this a limitation of the Java language, of the join point model, or merely of one interception strategy?"**

## 10. Constructors, Allocation, and Object Initialization

The requirement "track every new object" is often interpreted too broadly.

```java
Invoice invoice = new Invoice();
```

This snippet can involve:

- An allocation / instance-creation expression.
- The **constructor call** site in an AOP model supporting that point kind.
- Execution of one or more constructors in the initialization chain.
- Field initialization and object state setup.
- The case where a constructor throws an exception so the creation expression does not complete normally.

A model supporting only regular method execution **does not necessarily** support constructor call or constructor execution. Nor does a mechanism supporting constructor execution **automatically become a counter of every JVM allocation**.

Some object creation paths can also differ from direct `new`: factories returning cached objects, reflection, object cloning, or state-restoration mechanisms. Constructor-based interception scope must be stated in terms of **supported join point kinds** and **specific creation paths**.

### 10.1. Example of Non-Equivalent Boundaries

Suppose `OrderFactory.getOrCreate(id)` returns an instance stored in cache. One factory call **does not equal** one constructor run. If you want to measure "how many requests to fetch an order", choosing the factory boundary may fit better. If you want to measure "how many new instances were created", observe the actual creation boundary.

A pointcut named `*create*` on methods is merely a name-based rule; it does not prove that the method actually creates objects.

## 11. Field Access: Difference Between Mutating State and Calling a Method

A program can mutate state along multiple paths:

```java
record.count++;
record.count = 10;
record.updateCount(10);
```

This is an **isolated illustrative snippet**. The first two lines access the field directly (under valid contextual access rules); the last line is a method call. With an AOP mechanism supporting only method invocation via proxy, **only the last line** can pass through the proxy interception point if the object is called via proxy and the method belongs to the wrapped interface.

A model supporting `get`/`set` join points can select field accesses. Yet you must still account for differences between normal field-access bytecode and reflection or other memory-access mechanisms. Do not infer from field-set support along one path that every memory change is observed.

**Design consequence:** If correctness or safety relies on intercepting every mutation of an invariant, place the policy at the state-owning boundary and write tests proving coverage, rather than relying only on pointcuts over a few setters.

## 12. Exceptions: Throwing, Propagating, Catching, and Handling Are Different Milestones

Example:

```java
try {
    service.perform();
} catch (IllegalStateException error) {
    recover(error);
}
```

An AOP mechanism can observe `perform()` exiting with an exception via advice attached to method execution. Yet that **is not automatically** a join point for the `throw` statement causing the exception, nor a join point at `catch`.

Separate:

1. **Where the exception originates** (a `throw` statement or runtime throw).
2. **Propagation path** across methods.
3. **Where it is caught/handled**.
4. **Method outcome** (normal exit or throwing error).

If you need to observe "every exception handler", verify the model has the corresponding join point kind. If you only need to know a business operation failed, observing the method boundary with after-throwing advice (if supported) may be a better choice.

Error-catching advice also does not guarantee handling errors outside its applied region—such as before entering the observed method or in another process.

## 13. Asynchrony, Callbacks, and Execution Threads

Suppose a method `startJob()` returns right after putting a task in a queue, while actual work runs later on another thread.

If a pointcut selects **execution of `startJob()`**, around advice on that method usually observes only the time from entry until returning or throwing. It **does not automatically measure until task completion**.

Likewise, meaningful events on another thread, callbacks, event loops, or out-of-process work can be operations **outside the join point kind** of the initially selected point.

To observe an asynchronous lifecycle, clearly define:

- **Scheduling start** milestone.
- **Work execution start** milestone.
- **Work completion/failure** milestone.
- How context is linked, such as correlation IDs across threads/processes.
- Which boundaries can be advised by AOP and which require other observability mechanisms.

Do not interpret "intercepted the Future-returning method" as "intercepted the Future completion event", unless a corresponding observation mechanism exists.

## 14. Out-of-Process Activities and Limits of Internal Join Points

A `sendMessage()` call can be observed by an aspect, yet another system **receiving**, **processing**, or **persisting data** is an event across a different boundary.

Example:

```text
Application A:
  method sendMessage()       ← can be a method join point in A
         |
         v
   Network / broker
         |
         v
Application B:
  process message            ← not automatically a join point of A
         |
         v
      Database
```

Advice before/after `sendMessage()` only gives us a signal inside **the observable region of program A**. It does not prove system B processed the transaction successfully. To verify final outcomes, design events, acknowledgements, distributed tracing, or suitable observability mechanisms.

This also applies to behavior executed by the OS, database triggers, native routines, or other processes: those events do not automatically enter a Java AOP tool's join point model merely because Java called a related API.

## 15. Pointcuts Cannot Select Point Kinds Not Defined by the Model

There are two very different situations:

**Situation A:** The tool has method execution join points; the pointcut selects only `saveOrder`, so it misses `cancelOrder`.

- This is a **selection-condition issue**.
- You can update the pointcut if the requirement adds `cancelOrder`.

**Situation B:** The tool only has method invocation via proxy; a new requirement asks to intercept direct `order.status = "DONE"` assignments.

- This is a **point-kind / interception-boundary issue**.
- It cannot be solved simply by using a broader wildcard in the pointcut.

A third group must also be distinguished: the tool **has** the needed join point kind and the pointcut is **right**, yet the class or execution path **is not woven / does not cross the boundary**. In that case inspect deployment scope and runtime paths.

## 16. Signals That Easily Lead to Wrong Conclusions

### 16.1. "Advice Printed No Log" Does Not Prove the Pointcut Is Wrong

The tracked point may not have occurred in the test run, logs may be filtered, advice may have thrown before logging, code may run outside weaving scope, or the boundary may be unsupported. Check each layer.

### 16.2. "Methods With the Same Name" Does Not Prove the Same Join Point

Overloads, receivers, parameter types, metadata, class loaders, and dispatch paths can differ. Pointcuts select on specific criteria, not on two names looking alike to a human reader.

### 16.3. "One Operation Was Audited" Does Not Prove Every Path Was Audited

A call through a proxy is logged, whereas a direct call may not be. The same business action can be triggered from APIs, batches, callbacks, or internal calls crossing different boundaries.

### 16.4. "Cannot Intercept `final`/`private`/`static`" Is Not a Universal Conclusion

Specify whether the tool uses interface proxies, subclass proxies, code weaving, or another mechanism; supported point kinds differ. Do not extrapolate beyond the mechanism.

### 16.5. "Supported" Does Not Equal "Enabled by Default"

A tool may support a join point kind, yet current weaving config, class transformation permissions, scope filters, or packaging may not enable it. Theoretical support must be verified with real test cases.

## 17. Diagnostic Procedure When an Operation Is Not Intercepted

Use the following systematic investigation flow:

1. **Describe the exact operation:** method call or execution, constructor, field access, exception handler, object allocation, async activity, or external event?
2. **Confirm the join point model:** read the list of join point kinds the tool/configuration actually supports; avoid guessing from generic AOP names.
3. **Confirm candidate points:** which code locations/components/call sites should produce join points?
4. **Check the pointcut:** does the expression match the exact signature, type, metadata, and dynamic conditions of that event?
5. **Check weaving:** is the code within processing scope? Were classes loaded or transformed properly? Which call paths are covered?
6. **Check the runtime path:** did the call go through the proxy/interceptor if required? Is there self-invocation or a raw target reference? Was the branch actually executed?
7. **Check advice behavior:** did it run while logs were suppressed or an error occurred? Did other advice affect ordering/control flow?
8. **Compare positive and negative cases:** prepare at least one event that **must match** and one that **must not match**; verify business behavior remains correct.
9. **Decide the solution:** fix the pointcut, expand weaving, move the policy boundary, or choose a more suitable observation mechanism.

You can keep a short support table like this for **an actually verified mechanism**, never from assumptions:

| Required operation | Supported by model? | Selected by pointcut? | Covered by weaving? | Observed at runtime? |
|---|---|---|---|---|
| Method `submit()` across managed boundary | Needs verification | Needs checking | Needs checking | Needs testing |
| `this.submit()` inside target | Needs verification | Needs checking | Needs checking | Needs testing |
| `new Order()` | Needs verification | Needs checking | Needs checking | Needs testing |
| Direct field write | Needs verification | Needs checking | Needs checking | Needs testing |
| Event processed in another process | Not automatically an internal join point | Depends on new boundary | Depends on other tool | Needs cross-process observability |

The table does not treat "unverified" as "unsupported". Assert a negative only with specifications, technical evidence, or adequately scoped test cases.

## 18. Designing Solutions When Observed Behavior Lies Outside the Model

Several options exist depending on system responsibilities and boundaries.

### 18.1. Use an Explicit Method Boundary

If direct state mutation lacks a corresponding join point, you can **reorganize the design** so state transitions pass through a named API with a clear contract, such as `order.markPaid()`. Method-supporting AOP mechanisms can then apply at the chosen boundary.

The condition is that **every valid write path** must honor that boundary. If other places still assign fields directly, you cannot claim complete coverage.

### 18.2. Place the Policy at a Factory or Decorator

If you need to control object creation when the tool does not support constructor join points, a factory or decorator can serve as a centralized boundary. It organizes responsibilities cleanly, though it still covers only places that **choose to use** the factory/decorator.

### 18.3. Choose a Weaving Mechanism Supporting the Right Point Kinds

When field get/set, constructor call/execution, exception handlers, or lower-level events are needed, you may need an AOP tool or instrumentation with a broader join point model. Evaluate cost, deployability, runtime constraints, maintainability, and interaction with debugging tools.

Do not assume switching tools is enough: still verify actual points in the running environment.

### 18.4. Observe at a More Semantically Appropriate Level

Requirements to measure **each message actually processed**, **each transaction commit**, or **each runtime object allocated** sometimes fit tracing, infrastructure hooks, events, runtime agents, or dedicated telemetry better. Method-level AOP can be part of the solution without replacing every source of evidence.

## 19. Important Limits Regarding Safety and Correctness

### 19.1. Do Not Place Absolute Security Guarantees on Unproven Coverage

If a **mandatory** access-control or audit policy is attached solely via a pointcut capable of missing call paths, the system can create **policy gaps**.

Place checks at **trusted boundaries** and write positive/negative tests for every relevant entry point. AOP helps reduce duplication but does not replace security contract design and responsibility partitioning.

### 19.2. Advice Ordering and Multiple Executions

One join point can match multiple aspects. Outer/inner ordering changes measured quantities or whether one advice observes exceptions thrown by another. With around advice, skipping or re-executing the original logic can make the business execution count differ from the join point count a reader expects.

Check **observed outcomes** and **how many times original behavior executed**, not merely whether a log line appeared.

### 19.3. Dynamic Conditions and Execution Context

A pointcut may support predicates on arguments or thread context. A condition evaluating false on one run does not mean the join point kind is unsupported. In async processing, context data may not transfer automatically across threads; specify the exact timing and data source evaluated by the pointcut.

### 19.4. The Cost of Trying to Cover Everything

Broad weaving, logging every field access, or tracing every high-frequency operation can impose substantial overhead and reduce log readability. Define measurement goals before expanding point kinds; never assume more join points are automatically better.

## 20. Self-Check Exercises

**Exercise 1 — Direct field assignment.** A tool only supports method invocation via proxy. A developer writes an "all methods" pointcut yet still sees no log when `object.flag = true`.

**Answer:** direct field assignment is not a method call through a proxy. That is a **model/boundary limitation**, not a wildcard bug. To intercept it, change the application point or mechanism.

**Exercise 2 — Two ways to invoke the same logic.** `proxy.execute("A")` triggers advice; `target.execute("A")` does not. Can we conclude the pointcut for `execute` is wrong?

**Answer:** no. Same method but different call paths; only one path goes through the proxy. This is an **execution-path issue**.

**Exercise 3 — Constructors.** Can we add a pointcut named "all new objects" to a mechanism supporting only method invocation and guarantee counting every object allocation?

**Answer:** no. You must verify whether suitable constructor/object-allocation join points exist; moreover, not all object creation paths go through a single constructor-call join point.

**Exercise 4 — Caught errors.** Advice runs when `calculate()` exits with an exception. Does that mean every `catch` block in the program is intercepted?

**Answer:** no. Method-level after-throwing advice and exception-handler join points (if supported) are two different concepts.

**Exercise 5 — Asynchronous work.** Advice around `enqueueJob()` logs "completed" when the method returns, yet the task can still run for an hour. Where is the mistake?

**Answer:** **wrong semantic boundary**. When the method returns only reflects that enqueueing finished (per the method's contract), not the job lifecycle. Observe the job completion point.

**Exercise 6 — Final methods.** Someone says "AOP cannot intercept final methods." What should you ask first?

**Answer:** "Does the tool use subclass overriding, interface proxies, code weaving, or another mechanism?" Subclass limits are not a universal rule across all AOP models.

**Exercise 7 — Class outside weaving scope.** The tool supports method execution and the pointcut has the exact signature, yet the target class was not woven. Which layer does this belong to?

**Answer:** **weaving scope**. Check code-processing scope, class-loading timing, and how the tool applies transformations, rather than blindly broadening the pointcut.

## 21. Checklist Before Claiming an Operation Is Covered by AOP

1. Have I defined **the exact operation kind** that needs observing?
2. Does that kind belong to the **join point model** of the mechanism in use?
3. Does the **pointcut** select it with the right signature and dynamic conditions?
4. Does **weaving scope** include the relevant code/classes?
5. Do all required execution paths cross the **interception boundary**?
6. Have I separated **call**, **execution**, **normal completion**, and **final business event**?
7. Do I have test cases for paths that **must be intercepted** and paths that **must not be intercepted**?
8. When advice runs, are business results, exceptions, and original execution counts preserved per contract?
9. If the operation lacks a suitable join point, have I chosen **another boundary or tool** rather than just renaming the pointcut?

## 22. Takeaways

**The join point model sets the domain of selectable events. Pointcuts merely filter points within that domain. Weaving determines which code the mechanism actually processes, while execution paths and dynamic conditions determine which events are observed at runtime.**

A method call, a `new` expression, a field assignment, a `catch` block, an async callback, and an out-of-process event **are not automatically the same join point kind**. Seeing no advice can be proper behavior, a model limitation, an unmatched condition, missing weaving, or a call path going outside the boundary.

When addressing an AOP requirement, start from **the actual operation needing observation**, then verify the tool's capabilities. If the operation kind lies outside the join point model, changing pointcuts will not create new point kinds; adjust how boundaries are structured or use a suitable mechanism.