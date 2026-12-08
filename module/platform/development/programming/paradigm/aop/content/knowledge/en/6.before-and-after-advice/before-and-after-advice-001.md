# Before Advice in AOP

## 1. What is before advice?

**Before advice** is a piece of behavior an aspect requests to run **before a join point selected by a pointcut**, according to the semantics of the Aspect-Oriented Programming (AOP) model in use. It is a way to place cross-cutting logic—such as logging, tracing, attempt auditing, or technical precondition checks—at a set of execution points without duplicating helper calls inside every business method.

There are four components to specify:

1. **Join point:** what event can be intercepted: method call, method execution, field access, constructor, or another kind supported by the tool.
2. **Pointcut:** what condition selects the join point, such as signature, type, annotation, caller location, or receiver type.
3. **Advice:** what must happen beforehand, and the consequence if the before behavior succeeds or fails.
4. **Weaving/interception:** how the tool attaches the behavior to the bytecode or actual call path.

General flow:

~~~text
Caller
  │
  ▼
Does join point match pointcut?
  ├─ No ──► Run original execution path
  └─ Yes
       │
       ▼
    Before advice
       │
       ├─ Completes normally ──► Continue join point
       │
       └─ Throws error ──► Exception path;
                           original body may not have executed
~~~

Before advice describes **when behavior is attached to the flow**, rather than guaranteeing that every join point exists or every call is intercepted. If the pointcut does not match, the class is not woven, or the caller bypasses the proxy, the before advice has no opportunity to run at that point.

## 2. Positioning before advice in the AOP model

| Term | Meaning | Role in this lesson |
|---|---|---|
| **Join point** | Point during execution that can be identified | Identifies which behavior is about to happen |
| **Pointcut** | Set of conditions selecting join points | Determines the scope where advice applies |
| **Before advice** | Behavior running before the selected point | Records or checks before the operation |
| **Target** | Object or code being affected | Provides context for observation/filtering |
| **Weaver** | Tool that combines aspects with the program | Executes attaching advice at the right points |
| **Aspect** | Unit organizing pointcuts, advice, and configuration | Groups cross-cutting responsibilities |

Pseudocode example (**not a compilable Java program**):

~~~text
aspect ExecutionTrace
    pointcut observedOperations =
        execution of methods marked @Observed

    before observedOperations:
        writeStartEvent()
end
~~~

Meaning: before a selected execution begins, run the marker-writing code. However, this is only a specification of intent. The weaver or interceptor must actually recognize the annotation and participate in the execution path.

A syntax example in **AspectJ**, a specific AOP language:

~~~java
// Illustrative AspectJ syntax snippet.
// Requires the corresponding compiler/weaver; does not run with plain javac.

aspect TraceAspect {
    before(): execution(* example.OrderService.submit(..)) {
        System.out.println("before submit");
    }
}
~~~

Do not assume every AOP engine supports the same designators or join points as AspectJ. The example merely helps recognize the **before + pointcut + body** structure.

## 3. Timing: before method call vs. before method execution

### 3.1. Before at a method-call join point

A **call join point** is located at the call site in the caller's code.

~~~java
final class Client {
    void submit(OrderService service) {
        service.create();
    }
}
~~~

This is an illustrative Java snippet without definitions for `OrderService` and `main`. If the weaver supports a method-call join point at the expression **service.create()**, the before-call advice runs at the **caller boundary** before the call is dispatched to the target method.

~~~text
Client.submit()
    │
    ▼
call join point for service.create()
    │
    ▼
before advice on caller side
    │
    ▼
invoke Service.create()
~~~

A call pointcut can distinguish **where the call originates**, and may combine caller conditions, lexical location, or runtime target depending on what the model supports.

### 3.2. Before at a method-execution join point

An **execution join point** represents the start of executing a method's body.

~~~text
Caller makes call
   │
   ▼
dispatch to Service.create() body
   │
   ▼
execution join point
   │
   ▼
before advice on method side
   │
   ▼
Service.create() body runs
~~~

An execution can be called from multiple callers; advice at the execution boundary can observe executions from different callers if the class and join point are actually woven.

Key differences:

| Criterion | Before at call | Before at execution |
|---|---|---|
| Where is it located? | Call expression on caller side | Entry point into target method body |
| Primary concern | Who makes the call and at which site | Which actual method begins running |
| Effect of polymorphism | Call signature/site may remain fixed | Executing implementation may vary |
| Common limitation | Must instrument the call site | Must instrument the method body or intercept the right path |
| Simple proxy scope | Does not automatically provide call join points at all source sites | Can intercept when called through proxy, depending on mechanism |

A single request may contain both call and execution join points. If a pointcut selects both, the advice may run **twice at two different points**, even though the business flow performs only one high-level operation.

### 3.3. Argument evaluation can fail before the join point

Java example:

~~~java
service.create(loadInput());
~~~

If **loadInput()** throws an exception, the program might never reach the call to `Service.create`. In that case, a before advice selecting **execution of `create`** certainly has no execution to observe. A before advice at call must also follow the tool's specific join-point semantics and should not be assumed to run before all subexpressions computing arguments.

Key takeaway: **before the join point** is a milestone in the AOP model, not **before all work related to the operation**.

## 4. How does before advice differ from other advice types?

| Type | Main timing / capability | What should not be assumed |
|---|---|---|
| **Before** | Before the matching join point | Does not implicitly know the final outcome |
| **After returning** | After the join point completes normally | Does not necessarily prove async/external transactions have committed |
| **After throwing** | When the join point ends with a matching exception | Does not replace all system-wide exception policies |
| **After/finally** | When leaving the join point per tool semantics | Does not automatically mean the operation succeeded |
| **Around** | Surrounds the selected point; can coordinate `proceed` in supporting models | Not identical to a simple before |

An ordinary **before advice** does not directly have the authority to call **proceed()** to decide how many times the target runs or replace the return value. That capability belongs to around advice in models that allow it. Nevertheless, before advice can still affect whether and how the target executes through **exceptions and side effects**.

In particular, before advice cannot directly read a return value that the target **has not produced yet**. To measure duration, record completion status, observe exceptions, or replace a return value, an appropriate after or around mechanism is needed.

## 5. If before advice completes normally

Suppose the advice only writes a log:

~~~text
before: request begins
core: business method starts
core: business method returns
~~~

This is an illustrative trace, not stdout from a standalone Java snippet.

If the advice ends normally, the original execution can continue at the join point. For a purely observational advice, the target's return value and exceptions are typically preserved according to the original contract. However, placing advice **does not automatically guarantee purity**: advice code can write data, mutate shared state, acquire locks, or call additional methods.

Therefore, when evaluating a before advice, ask:

- Does it mutate input data or target state?
- Can it throw a different exception?
- Can it call into a method that also matches the pointcut, causing reentrancy?
- Does it alter timing, lock ordering, or performance?

If a concern is described as logging, good design typically restricts it to necessary recording without unintentionally altering business behavior.

## 6. If before advice itself throws an exception

Suppose the advice checks for a required context:

~~~text
before join point:
    if context is missing:
        throw MissingContext

target:
    perform work
~~~

This is pseudocode. When the advice throws and no other coordination layer catches the error and continues, the original behavior at the join point may **never have run**. The caller receives the error from the advice, not from the original method.

This differs completely from the case where the target throws an error:

~~~text
before runs normally
    ↓
target starts
    ↓
target throws
    ↓
caller handles target error
~~~

When the target throws, before has already run beforehand. Thus, recording an "operation started" event in before can be valid, whereas recording "operation succeeded" is wrong because the future outcome has not yet been determined.

Moreover, even if the advice throws, any side effects it produced before throwing may still persist. AOP does not automatically roll back all side effects of an advice.

### 6.1. When should before be used to block?

A cross-cutting technical check can reject an operation with an exception. However, when a check relates to **security** or **business invariants**, you must ensure all paths requiring protection pass through the proper pointcut/interception mechanism. A bypassed proxy, a subclass outside the weaving scope, or an internal self-call can cause the policy not to be enforced as expected.

Do not simply add a before advice and assume system-wide safety guarantees are automatically established.

## 7. Runnable Java 17 example: before via proxy interceptor

The following program demonstrates three cases: a successful call through an interceptor, a target throwing an exception after before runs, and a direct call to the target bypassing the interceptor. This is a **JDK dynamic proxy**, a concrete example of runtime interception; **not general bytecode weaving**.

Create file **BeforeAdviceDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.Locale;

public class BeforeAdviceDemo {
    interface Work {
        String process(String input);
        void fail();
    }

    static final class Core implements Work {
        public String process(String input) {
            System.out.println("core: process " + input);
            return input.toUpperCase(Locale.ROOT);
        }

        public void fail() {
            System.out.println("core: fail");
            throw new IllegalStateException("boom");
        }
    }

    static Work withBefore(Work target) {
        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] {Work.class},
                (proxy, method, arguments) -> {
                    System.out.println("before: " + method.getName());
                    try {
                        return method.invoke(target, arguments);
                    } catch (InvocationTargetException exception) {
                        throw exception.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Work original = new Core();
        Work observed = withBefore(original);

        System.out.println("result=" + observed.process("alpha"));

        try {
            observed.fail();
        } catch (IllegalStateException exception) {
            System.out.println("caught: " + exception.getMessage());
        }

        System.out.println("direct=" + original.process("beta"));
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac --release 17 BeforeAdviceDemo.java
java BeforeAdviceDemo
~~~

Stdout:

~~~text
before: process
core: process alpha
result=ALPHA
before: fail
core: fail
caught: boom
core: process beta
direct=BETA
~~~

**Detailed explanation:**

1. **observed.process("alpha")** goes through the proxy, so the handler prints **before: process**, then the target executes and returns **ALPHA**.
2. **observed.fail()** also goes through the proxy. Before runs first, then the target throws **IllegalStateException**; this illustrates "before recorded the start attempt, but the operation failed."
3. When the reflection call produces an **InvocationTargetException**, the handler uses **getCause()** to forward the error caused by the target; the caller catches the exact **IllegalStateException** with the message **boom**.
4. **original.process("beta")** calls the target directly without going through the proxy; hence there is no before line. This demonstrates that the interception point must be present on the actual execution path.
5. The handler in the example does not implement a full pointcut language. It only intercepts calls to methods belonging to the **Work** interface on that proxy reference.

### 7.1. What does the example prove?

It proves the mechanism of **executing behavior before an intercepted call** and the effect of direct vs. proxy paths. It does not prove that all join point types such as constructors, field access, private methods, or direct bytecode execution can be intercepted by a JDK proxy.

For an AOP language with compile-time or load-time weaving, you must run a real integration example with the specific weaver to verify the set of join points and advice ordering on other join point types.

## 8. Information readable inside before advice

Information that may be provided or bound into the advice by the tool:

- Name and kind of **join point**.
- Method/constructor/field signature if the point kind permits.
- Currently executing object and **target** for join point kinds that have those objects.
- Evaluated arguments of the call; matching type/annotation/metadata.
- Trace ID, context, or start timestamp if already supplied by the application.

However, the **return value does not yet exist** at the time of before advice. A method may return a future representing still-running work, so before advice has even less information about whether that task completes.

In an AOP language supporting binding, for example illustrative AspectJ syntax:

~~~java
// Illustrative AspectJ syntax, not a standalone Java class.
before(String id):
        execution(* example.OrderService.submit(String))
        && args(id) {
    System.out.println("submit begins: " + id);
}
~~~

The **args(id)** condition demonstrates parameter binding. It does not mean every local variable inside the target is accessible. If the result or exception from the target is needed, the design must use an appropriate after or around advice.

### 8.1. Mutable arguments and side effects

A before advice holding a reference to a mutable list can modify that list, affecting the target body later. Illustrative Java snippet:

~~~java
static void audit(java.util.List<String> values) {
    values.add("marker");  // Modifies contents of the same list.
    values = new java.util.ArrayList<>(); // Only reassigns local variable.
}
~~~

This is not a standalone program yet. Reassigning a local parameter of the advice does not automatically change the parameter passed by the caller to the target. However, mutating a shared object can alter business behavior. Therefore, a before advice used for observation should by default **not modify inputs**.

## 9. Ordering of multiple before advices

Two aspects can have before advice matching the same join point:

~~~text
join point matches
    ├─ before from Aspect A
    ├─ before from Aspect B
    └─ target method
~~~

The diagram above illustrates only one possible order. Whether **A runs before B** or **B runs before A** depends on the tool's precedence/ordering rules and configuration. Never assume order based on file name, package, or when the source was written.

If ordering affects behavior, clearly state the required order and write integration tests—for example:

- Validating context information before logging data that uses that context.
- Enforcing access control before an operation with side effects.
- Identifying whether one or more advices can throw errors, preventing subsequent steps.

### 9.1. When before sits beneath around

In some AOP mechanisms, an **around advice** can block or forward execution via an equivalent of **proceed**. If around does not proceed to the join point where the before advice is attached, some before advices along that path may not run. Therefore, do not conclude "every before on a matching point always runs" without considering coordination layers and precedence.

### 9.2. Before does not replace cleanup

An operation that must guarantee resource release after the target cannot rely solely on before. It needs after/finally or a surrounding layer with an appropriate finally block. Similarly, a duration metric needs the **actual completion time**, and cannot be computed from a start event alone.

## 10. How many times does before run per business operation?

The number of times an advice runs depends on **how many join points actually match**, not necessarily the number of business requests.

Common cases:

- **Both call and execution selected:** a single call can lead to two distinct points.
- **Nested calls:** method A calls B then C; before advice may run at A, B, and C.
- **Recursion:** the same method executes across multiple recursive invocations; advice can run on each invocation.
- **Retry:** one request can result in multiple attempts to the target; before inside a retry loop may run multiple times.
- **Polymorphism:** the call site stays the same while the runtime target changes; a target condition may match in one call and not another.
- **Dynamic pointcut:** the static signature matches, but runtime conditions on arguments, receiver, or control flow are not satisfied, so the advice does not run.

If you want a metric for **external request count**, choose a stable request boundary. If you want a metric for **method execution count**, an appropriate execution pointcut expresses that goal better. Do not count one event and label it with the meaning of another.

## 11. Inheritance, overriding, and self-invocation

### 11.1. Overriding can change the executing method

With **Base ref = new Child()** and `Child` overriding **work()**, Java dispatches to **Child.work()**. A pointcut selecting specifically the execution of `Base.work`'s body does not mean it automatically applies to every call to `work` through a `Base` reference. You must clarify whether selection is by call signature, declaring type, runtime type, or subtype pattern.

### 11.2. Self-invocation when using proxies

Example:

~~~java
class Service {
    void outer() {
        inner();
    }

    void inner() {
        // Behavior to observe
    }
}
~~~

If an external proxy around `Service` only intercepts calls from callers through the proxy, then **outer()** calling **inner()** directly on the target may not trigger the proxy handler a second time. However, a bytecode weaver can insert advice into the execution of `inner` and still observe the internal call if the class/method is within the weaving scope.

Therefore, **path through a proxy** and **woven execution point** are two mechanisms that must be distinguished, without imposing one mechanism's limits onto all of AOP.

### 11.3. Special method kinds

| Case | What to verify |
|---|---|
| **Static** | No receiver instance; `this`/`target` conditions do not automatically equate to the class name. |
| **Private** | Not present on a JDK interface proxy; a bytecode weaver may support execution if the model allows. |
| **Final** | Cannot be overridden by a typical subclass proxy, though weaving technologies have different constraints. |
| **Constructor** | The object may not yet satisfy its invariants; before constructor is not the same as before every object-creation step. |
| **Class initializer** | Typically tied to class lifecycle rather than each instance. |

Selecting before at early lifecycle points can cause the advice to read invalid state or leak a partially initialized reference. Do not access objects unsafely merely to log extra information.

## 12. Choosing suitable concerns

### 12.1. Start trace

Before advice is suitable for logging the **start** of an operation at a chosen technical boundary. It does not provide a conclusion about success. A complete tracing system requires a correlation ID and a corresponding end point.

### 12.2. Attempt audit

Recording an **attempted action** before an operation can be meaningful, even if the target fails. However, recording **succeeded** inside before is inaccurate. Mandatory auditing requires contracts for durability, failure handling, and atomicity; AOP does not solve those automatically.

### 12.3. Technical checks

A general policy regarding context, configuration, or execution preconditions can be checked before many methods. However, you must verify coverage, failure handling, and bypass possibilities. Critical domain rules should still have explicit contracts where the business logic resides.

### 12.4. Entry count metrics

A counter incremented in before measures how many times execution **entered the selected join point**. If the target throws, the entry is still counted. If you need to distinguish success/failure, you must observe completion as well.

### 12.5. When is it not suitable?

| Need | Standalone before? | Better fit |
|---|---|---|
| Record start attempt | Yes | Before |
| Observe return value | No | After returning / around |
| Record target exception | No | After throwing / around |
| Measure accurate latency | No | Before + after with context, or around |
| Mandatory cleanup | No | After/finally or around with finally |
| Multi-attempt retry | No | Around/Decorator or retry coordinator |
| Cache returning result without calling target | No | Around or component with coordination control |
| Replace return result | Not under normal semantics | Around or defined output processing |

## 13. Common mistakes and how to avoid them

**Mistake 1: Confusing "before" with "succeeded".** Before only proves entry at the point; the target has not finished yet. Use accurate event labels.

**Mistake 2: Overly broad pointcut.** Every method triggers logging, including logging helpers, creating reentrancy or log spam. Choose clear boundaries and exclude advice infrastructure when needed.

**Mistake 3: Advice unintentionally throws.** Logging I/O errors prevent the target from running. Define a clear policy: fail-open or fail-closed based on actual requirements, rather than hiding that choice.

**Mistake 4: Thinking before can directly replace the return value.** Before does not have the target's result yet and does not manage `proceed` like around.

**Mistake 5: Forgetting direct call paths to the target.** When using proxies, a caller can bypass interception if it holds the original object.

**Mistake 6: Confusing call with execution.** One business action has multiple join points; placement determines which events are counted.

**Mistake 7: Ignoring aspect ordering.** Two before advices may depend on each other while order is not defined according to the author's assumptions. Specify precedence and write tests.

**Mistake 8: Reading sensitive data.** Logging entire arguments/targets can expose tokens and personal data. Only log necessary fields.

**Mistake 9: Using unsynchronized global state.** Advice runs concurrently; an unsafe mutable counter or context causes wrong metrics.

**Mistake 10: Testing by calling the advice method manually.** Such a test only checks the function body and does not prove weaving/pointcuts actually work.

## 14. Process for designing and testing before advice

1. **Identify the event to observe:** for example, "every execution of a public operation" or "every call from caller group A". Express it concretely; avoid "every request" without a defined request boundary.
2. **Choose the join point kind:** call or execution, or another point if supported by the engine.
3. **Write a pointcut with a stable scope:** combine signature/type/annotation/context as needed, avoiding unintended broad matches.
4. **Keep before small and predict side effects:** determine whether it can throw, mutate state, or what data it needs.
5. **Verify the weaving mechanism:** right artifact, class loader, proxy reference, or agent; check the real call path.
6. **Test matching and non-matching cases:** ensure events appear in the right places and do not appear out of scope.
7. **Test exceptions:** before throwing and target throwing are two distinct cases; verify whether the original body ran.
8. **Test nested/retry/self-invocation:** confirm exact counts and any bypass paths.
9. **Test multiple aspects:** verify precedence and logging sequence.
10. **Measure under realistic workload:** the cost of logging, reflection, locks, allocations, and network I/O can take a large share.
11. **Ensure data security:** do not arbitrarily store secrets/PII, and do not hold target references for long.
12. **Keep regression tests:** after adding subclasses, renaming methods, splitting classes, or changing weave configuration, join points still behave as expected.

### Suggested test matrix

| Scenario | What to prove |
|---|---|
| Pointcut matches | Before runs prior to the selected body |
| Pointcut does not match | Advice does not run |
| Before throws error | Target does not automatically continue along that error path |
| Target throws error | Before already ran; error propagates per contract |
| Caller bypasses proxy | Interceptor does not appear on the bypass path |
| Internal method call | May bypass proxy; verify according to actual mechanism |
| Two aspects both match | Stable precedence and invocation count |
| Recursion or retry | Each event accurately reflects the chosen boundary |
| Subclass override | Selected set of executions remains accurate |
| Multithreaded execution | Advice manages state safely |

## 15. Self-check

**Question 1.** Before advice runs before the `save` method and then `save` throws. Can we say the before advice did not run because `save` failed?

**Answer:** No. Before already ran prior to the target throwing.

**Question 2.** Is logging "payment completed" inside before accurate?

**Answer:** No. That is an assertion about a future that has not happened yet.

**Question 3.** If before advice itself throws, is the target guaranteed to still run?

**Answer:** No; on an exception path not caught and resumed by another layer, the target may not execute.

**Question 4.** Why can call and execution cause a single request to produce two before records?

**Answer:** Because they are two different join points, both selected by the pointcut.

**Question 5.** Why didn't `original.process` in the Java demo print before?

**Answer:** Because it bypassed the dynamic proxy reference and went directly to `Core`.

**Question 6.** Can before read the target's return value at start time?

**Answer:** No. It must wait for the target to finish and use an appropriate advice.

**Question 7.** When the target is retried three times, what does a before metric measure?

**Answer:** Depends on placement: it can be the number of attempts if inside the retry, or the number of external requests if before sits at the outer boundary of the retry.

**Question 8.** Can a unit test calling the logging method manually be trusted as proof that the advice was woven correctly?

**Answer:** No. Integration tests along the real path and checks on pointcut matching results are required.

## 16. Summary diagram

~~~text
                 POINTCUT (selects join point)
                           │
                           ▼
                       Matches?
                    ┌──────┴──────┐
                   No            Yes
                    │             │
                    ▼             ▼
               Run original   BEFORE ADVICE
                                  │
                             ┌────┴────┐
                         Completes    Throws
                         normally       │
                             │          ▼
                             ▼      Error before
                       JOIN POINT    target may
                       CONTINUES     not run
                             │
                         ┌───┴───┐
                         ▼       ▼
                      Returns  Target throws
~~~

**Principle:** before advice applies behavior **before a join point that is actually selected and intercepted**, can inspect existing metadata/context, yet lacks the target's future outcome. Correctness depends on **join point kind, pointcut scope, weaving/interception path, advice ordering, exceptions, and side effects**. If completion, results, cleanup, retry, or return replacement are needed, use an advice model or coordination mechanism with the corresponding capability.

## Further reading

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): before/after/around, join points, and precedence in a concrete AOP language.
- [Java Language Specification, Java SE 17, §15.12](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12): Java method invocation, argument evaluation, and dynamic method lookup.
- [JDK 17 InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): the JDK proxy mechanism used in the runnable example.
