# Distinguishing Source-Code Locations From Execution-Flow Points

## Lesson Objectives

When learning Aspect-Oriented Programming (**AOP**), it is easy to look at a line of code like `service.process()` and think that itself is "one join point". That phrasing misses a vital distinction: **the location written in the program** is a static description, whereas **an actual occurrence of the operation when the program runs** is a dynamic event. One location in code may execute zero times, once, or millions of times; one run may pass through multiple different join points.

After this lesson, you will be able to:

- Distinguish **source location / call site / static code location** from **runtime event / join point occurrence**.
- Understand the **join-point shadow** concept in AOP models that define that term, without assuming every tool uses the same terminology.
- Distinguish **method call** from **method execution**, even when source syntax makes them look identical.
- Predict how many times advice runs under loops, conditional branches, polymorphism, recursion, asynchrony, and calls bypassing proxies.
- Design pointcuts and tests around **actual execution paths**, avoiding counting lines of code or method declarations to infer intervention counts.
- Explain the boundary between what AOP selects at **the program-structure level** and what must still be verified at **runtime**.

This lesson discusses AOP **in general**. Which join points a specific language or tool supports can vary; do not generalize the capabilities of one proxy style to every AOP technique.

## 1. Two Different Questions: "Where?" and "When Did It Happen?"

Consider the code:

```java
for (int i = 0; i < 3; i++) {
    service.execute(i);   // one call expression in source code
}
```

There is **one call expression** `service.execute(i)` in the loop body, yet if the loop completes all three iterations without breaking before the call, **three calls occur at runtime**.

If you change the condition to `i < 0`, the exact same line of code remains while zero calls occur. If `execute` is called from several other places too, the number of source locations increases; the number of executions still depends on paths, data, and scheduling.

| Perspective | Point in source code | Point in execution flow |
| --- | --- | --- |
| Question | "Where is the operation written/represented?" | "When did a specific operation occur?" |
| Nature | Relatively static per program version or artifact. | Dynamic; depends on inputs, branches, loops, scheduling, exceptions. |
| Example | The expression `service.execute(i)` inside a loop body. | Actual occurrences `execute(0)`, `execute(1)`, `execute(2)`. |
| Count | One call site in the given snippet. | Can be 0, 1, 3, or very many turns. |
| Available data | Signature, static types, modifiers, metadata, code structure. | Real object, argument values, thread/context, timestamp, result/error. |
| Verification work | Analyze structure or bytecode to see which locations a pointcut is expected to select. | Run the program and observe exact events handled or not handled by advice. |

**Main idea:** A code location is a **candidate capable of emitting events**, not proof that an event occurred. This is the foundation for understanding join points in AOP.

## 2. What Is a Join Point Under This Distinction?

In many AOP models, a **join point** is a well-defined point or event in **the execution flow** where a tool can insert behavior or observe—for instance, "one execution of method `save`" or "one call to method `save`". A **pointcut** is a rule selecting join points of interest; **advice** is behavior applied at selected points; **weaving** is how advice is combined with the program.

Crucially, the word "point" does not have to mean "one line of source". A method execution can begin in compiled bytecode, traverse numerous statements, and end via return or throw. A join point modeled as an event by a tool can have **context**, a **lifespan**, or the ability to wrap an execution region. Exact representation is part of the tool's contract.

### 2.1. Join-Point Shadow Is a Useful Concept, Though Not Universal

In some AOP systems that separate static and dynamic layers, a **join-point shadow** is a location in code (typically viewed in source or bytecode) **that can produce join points when executed**.

Example with the `service.execute(i)` loop:

- **Potential shadow:** the location of the `execute` call operation recognized by the tool in code.
- **Join-point occurrences:** the times that operation actually takes place at runtime.
- **Pointcut match:** a rule may select shadows by static info, and may require extra checks against runtime context.
- **Advice executions:** the times advice actually runs after the interception mechanism triggers and all selection conditions hold.

Not every AOP tool publishes the *shadow* concept, and not every join point kind has a unique corresponding source line number. With pure runtime proxies, you can observe calls passing through the proxy without a source-location selector. Use the term shadow **when the model you are studying supports it**, not as a mandatory standard for all AOP.

### 2.2. Do Not Equate Shadow Counts, Join Points, and Advice Runs

These counts can differ:

```text
01 call location in code
       |
       | loop runs 10 times
       v
10 calls at runtime
       |
       | only 6 satisfy the pointcut's dynamic condition
       v
06 advice triggers
```

The diagram is illustrative: a tool may select at method execution rather than call sites, or have no dynamic condition. It emphasizes **three distinct counts**. Never use source line counts to estimate log volume, overhead, or advice execution counts.

## 3. Method Call and Method Execution Are Two Different Join Point Kinds

Consider a snippet:

```java
class ReportService {
    void generate() {
        save("Q4");       // call site
    }

    void save(String name) {
        System.out.println(name); // executed body
    }
}
```

If an AOP model supports distinguishing the following two kinds:

- **Method-call join point:** an event on the side of the operation **calling** `save("Q4")` from `generate()`. The associated location is on the caller side.
- **Method-execution join point:** an event when **the execution of `save`** begins/runs as defined by the model. The associated location is on the callee side.

Schematic:

```text
generate()
    |
    |  call-site: save("Q4")  <-- method-call join point (if supported)
    v
save(name)
    |                     <-- method-execution join point (if supported)
    v
print "Q4"
```

A normal call can involve both a call event and an execution event in models supporting both. However, they are **not the same join point**. If `save` is called from three distinct call sites, three static call locations can lead to executions of the same method body. One call site inside a loop can produce many calls and executions.

In particular, techniques that only intercept calls via **proxies** do not necessarily implement a join-point model separating call/execution by source structure. There, a more accurate description is **a handler runs when a call passes through the proxy**, rather than inferring the tool supports every call site or every method execution in the program.

### 3.1. Polymorphism Separates "Call Line" From "Running Code Body" Even Further

Consider:

```java
interface Operation {
    void run();
}

class FastOperation implements Operation {
    public void run() {
        System.out.println("fast");
    }
}

class SafeOperation implements Operation {
    public void run() {
        System.out.println("safe");
    }
}
```

The expression `operation.run()` at a call site has static type `Operation`, yet the runtime object can be `FastOperation` or `SafeOperation`. Therefore:

- One static call location **does not uniquely determine** which implementation body will run.
- A pointcut based on **static signature** can select differently from a pointcut depending on **runtime target type**.
- Method-execution advice may attach to a specific implementation, while a call site can dispatch to multiple different implementations.
- Observed results are affected by overloading, overriding, dynamic dispatch, bridge methods, and limits of the specific AOP mechanism.

Avoid arguing "this line calls interface X, so advice on implementation Y will definitely run"; verify the actual receiver and interception path at runtime.

### 3.2. Static Dispatch and Dynamic Dispatch Are Two Separate Axes

A `static` call lacks virtual dispatch like an instance method, yet it can still have a **call location** and **runtime occurrences**. Whether a tool can intercept it depends on the join-point model and implementation approach. Likewise, `private`, `final`, or constructors cannot be intercepted by every subclass-proxy style, yet may belong to the point set supported by certain weaving mechanisms.

Therefore, always separate two questions: "Which points occur under execution semantics?" and "Which points does the current AOP mechanism **observe**?".

## 4. Four Situations That Change Runtime Point Counts

### 4.1. Conditionals: A Location May Not Execute

```java
if (enabled) {
    service.save();
}
```

If `enabled == false`, the expression still exists in source code yet **produces no call**. Advice cannot "log that the event occurred" for a call that never happened. Other advice might run around the `if` or at the caller if the tool supports such points, but that is a different join point.

### 4.2. Loops: One Location Emits Multiple Passes

```java
for (int i = 0; i < 100; i++) {
    service.save();
}
```

There is one call site in the code, yet there can be 100 calls. If advice measures runtime per pass, data volume and overhead scale with **100 runtime events**, not one source line.

### 4.3. Recursion: One Method Body Activates Multiple Times

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

With `factorial(4)`, the body is entered for `n = 4, 3, 2, 1`: **four executions** of the same method. There is one recursive call expression in the body, evaluated **three times** on turns `n = 4, 3, 2`; the initial call to `factorial(4)` comes from another location. Thus the *call* count at the recursive site alone differs from the *execution* count of the method.

Nor can you assume a pure runtime proxy intercepts internal recursive calls. With common wrappers/proxies, calls on `this` or direct intra-target calls can go **around** the wrapper. Weaving and other mechanisms have different interception capabilities. Verify the real call path.

### 4.4. Threads and Asynchrony: Events Also Depend on Scheduling

A call site submitting a task may run once, while the task executes later on another thread, or never finishes due to cancellation. A method returning a `Future` or handle does not mean the work has completed.

```text
Thread A                         Worker thread B
    |                                  |
    | submit(task)                      |
    |---- call happens ----> queue ------+--> task.run() starts
    |                                  |
    +-- submit returns handle           +--> task.run() ends
```

If advice selects `submit`, it observes the **submission phase**. If it selects `task.run` or completion, it observes the **execution/completion phase** (provided the tool sees those points). Do not conflate the three timestamps. Event order across threads can vary, so logs require correlation info and suitable clocks; never infer chronological order merely from source line order across threads.

## 5. Pointcuts Can Check Statically, Dynamically, or Both

A pointcut selects **which kinds of events** using several pieces of information:

| Information | Usually determinable from program structure | May require runtime data |
| --- | --- | --- |
| Method name, signature, modifiers | Yes. | Usually no, barring specialized mechanisms. |
| Package, class, declared inheritance | Statically analyzable if all types are available. | Some type/receiver relationships require extra checks. |
| Annotations in the artifact | Determinable at build/weaving time or via metadata reads. | If selected at runtime, requires corresponding lookup. |
| Actual receiver type | Not necessarily known from declared type at call site. | May need to inspect the actual object. |
| Specific argument values | Not fully known during source analysis. | Must observe each invocation. |
| Thread ID, request context, control flow | Not fixed to a source location. | Needs runtime event context. |
| Result/exception | Does not exist prior to execution. | Known only after the relevant point returns or throws. |

Not every tool supports all matcher types. An engine may **statically filter** candidate locations and insert dynamic checks for each execution pass. A simple runtime proxy can select by `Method` and args inside its handler. Another system may combine conditions right at compile/weaving time.

Pseudocode describing a pointcut, **not syntax of a specific library**:

```text
select:
    methodExecution belongsTo("operations")
    AND methodHasMarker("Observed")
    AND runtimeArgument("enabled") == true
```

Suppose code has **one** method execution location matching the name/marker, yet it runs 10 times and only 4 runs have `enabled = true`. If the engine truly supports checking arguments like that and advice is installed properly, advice can run **4 times**. You cannot multiply the number of static points by an arbitrary constant to infer interception counts.

### 5.1. Four Questions to Answer When Reading a Pointcut Expression

1. **Which join point kind does it select?** Call, execution, field access, constructor, or a wrapper-provided event?
2. **Which part is fixed in the program?** Signature, package, metadata, or bytecode location?
3. **Which part is evaluated per occurrence?** Object, arguments, context, return/throw?
4. **Does the call actually pass through the AOP mechanism?** Has proxy, weaving, instrumenter, or compile transform been applied to the running artifact?

Skipping question 4 is a common cause of the mistaken claim "the pointcut looks like it matches, so advice must definitely run".

## 6. Java 17 Practice: One Call Site, Many Runtime Passes, Many Implementations

The example below uses **pure Java**, with no AOP engine installed, so you clearly see the difference between a call expression in source and individual executions. The `CALL` and `EXECUTE` lines are logs we place explicitly, **not automatic advice**.

Create file `SourceVsRuntimeDemo.java`:

```java
public class SourceVsRuntimeDemo {
    interface Handler {
        String handle(int value);
    }

    static final class DoubleHandler implements Handler {
        @Override
        public String handle(int value) {
            System.out.println("EXECUTE DoubleHandler.handle " + value);
            return "double=" + (value * 2);
        }
    }

    static final class SquareHandler implements Handler {
        @Override
        public String handle(int value) {
            System.out.println("EXECUTE SquareHandler.handle " + value);
            return "square=" + (value * value);
        }
    }

    static void dispatch(Handler handler, int count) {
        for (int i = 1; i <= count; i++) {
            System.out.println("CALL dispatch site value=" + i);
            String result = handler.handle(i);
            System.out.println("RESULT " + result);
        }
    }

    public static void main(String[] args) {
        dispatch(new DoubleHandler(), 2);
        dispatch(new SquareHandler(), 1);
        dispatch(new DoubleHandler(), 0);
    }
}
```

Compile and run (JDK 17 or newer):

```bash
javac SourceVsRuntimeDemo.java
java SourceVsRuntimeDemo
```

Standard output:

```text
CALL dispatch site value=1
EXECUTE DoubleHandler.handle 1
RESULT double=2
CALL dispatch site value=2
EXECUTE DoubleHandler.handle 2
RESULT double=4
CALL dispatch site value=1
EXECUTE SquareHandler.handle 1
RESULT square=1
```

Analyze each count precisely:

- In `dispatch`, there is **one expression** `handler.handle(i)` acting as the source call site.
- `dispatch(DoubleHandler, 2)` produces two passes, `dispatch(SquareHandler, 1)` produces one pass, and `dispatch(DoubleHandler, 0)` produces zero passes. In total there are **three runtime calls** from that exact call site.
- Runtime dispatch selects the `DoubleHandler.handle` body **twice** and `SquareHandler.handle` **once**; same call site, different target implementations.
- You cannot infer "one `handle` line = one advice run" or "interface `Handler` = one single body".
- If an AOP model has **method-call** join points, the caller-side point can have three occurrences from one `handler.handle(i)` site. If it has **method-execution**, we have two occurrences executing `DoubleHandler.handle` and one executing `SquareHandler.handle`. This is a conceptual interpretation **if both join point kinds are supported**; the Java example above does not create AOP on its own.

**Try it yourself:** Change `dispatch(new SquareHandler(), 1)` to `dispatch(new SquareHandler(), 3)`. The call-site location does not change, yet two extra calls occur; predict the entire stdout before running.

## 7. Example of a Partial AOP Mechanism: Proxy Observes Calls Rather Than "Owning Source Lines"

The JDK provides **interface-based dynamic proxies**. A handler can run whenever a caller invokes a method through the proxy object. This technique illustrates a crucial point: **an interception mechanism can receive runtime events without having a selector for source call-site addresses**.

For simplicity, the demo uses one `Gateway` interface, one real target, and one proxy. The handler only logs events for `send`. This is an **illustration of one mechanism following AOP thinking**, not a full AOP engine; it does not define the pointcut set or join-point shadows of every technology.

Create file `RuntimeInterceptionDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class RuntimeInterceptionDemo {
    interface Gateway {
        String send(String message);
    }

    static final class RealGateway implements Gateway {
        @Override
        public String send(String message) {
            if (message.isBlank()) {
                throw new IllegalArgumentException("empty message");
            }
            System.out.println("TARGET send " + message);
            return "ACK " + message;
        }
    }

    static Gateway observing(Gateway target) {
        return (Gateway) Proxy.newProxyInstance(
                Gateway.class.getClassLoader(),
                new Class<?>[] { Gateway.class },
                (proxy, method, methodArgs) -> {
                    if (!method.getName().equals("send")) {
                        return method.invoke(target, methodArgs);
                    }
                    System.out.println("ADVICE before send");
                    try {
                        Object result = method.invoke(target, methodArgs);
                        System.out.println("ADVICE returning send");
                        return result;
                    } catch (InvocationTargetException ex) {
                        System.out.println("ADVICE throwing send");
                        throw ex.getCause();
                    }
                }
        );
    }

    public static void main(String[] args) {
        Gateway target = new RealGateway();
        Gateway proxy = observing(target);

        for (int i = 1; i <= 2; i++) {
            System.out.println("CALL through proxy " + i);
            System.out.println("RESULT " + proxy.send("M" + i));
        }

        System.out.println("CALL direct");
        System.out.println("RESULT " + target.send("M3"));

        try {
            proxy.send("");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }
    }
}
```

Run:

```bash
javac RuntimeInterceptionDemo.java
java RuntimeInterceptionDemo
```

Expected stdout:

```text
CALL through proxy 1
ADVICE before send
TARGET send M1
ADVICE returning send
RESULT ACK M1
CALL through proxy 2
ADVICE before send
TARGET send M2
ADVICE returning send
RESULT ACK M2
CALL direct
TARGET send M3
RESULT ACK M3
ADVICE before send
ADVICE throwing send
CALLER caught empty message
```

### 7.1. Counting Events Correctly

- The expression `proxy.send("M" + i)` has **one source location**, executed twice; the handler observes **two** passes.
- The expression `target.send("M3")` is another location, yet **does not go through the proxy**, so no advice line prints.
- The expression `proxy.send("")` is yet another location and produces **one** more handler activation on the exception path.
- Total times `RealGateway.send` ran: **four**; total times handler logged `ADVICE before send`: **three**. The difference comes from the **call path**, not from `send`'s source code changing.
- `Method.invoke` wraps exceptions thrown by the target in `InvocationTargetException`; the handler forwards `ex.getCause()` so the caller receives the original `IllegalArgumentException`.

### 7.2. What Happens on Self-Invocation?

If `RealGateway.send` calls another method on `this`, that call **does not automatically pass through the proxy** in this example. Some weaving mechanisms can advise points inside the target; do not generalize limits of the proxy example to all AOP technologies.

### 7.3. Why Is a Handler Not Enough to Find "Which Source Line Called"?

The handler receives `Method`, args, and whatever target reference design gives it. It **is not automatically supplied an exact mapping** from the event to the caller's source line. Stack traces or instrumentation tools can assist retrieval, yet line numbers may not exist or remain 1:1 after compilation, code generation, inlining, or optimization. An AOP weaver supporting method-call join points at source/bytecode may know locations differently, depending on design.

## 8. From Source to Bytecode: Do Not Assume a One-to-One Mapping

In practice, code is compiled or transformed:

```text
Source code
  -> compiler representation / bytecode / generated code
  -> linking, class loading, instrumentation, JIT (if applicable)
  -> observed execution events
```

Depending on language and tool:

- One source expression can produce **multiple instructions or helper methods**. Lambdas, generic bridges, coroutine state machines, synthetic accessors, and code generation can make runtime structure differ from source.
- One source method may lose recognizable structure after inlining/optimization. Weaving tools or profilers have their own ways to preserve/interpret semantics; do not infer event counts arbitrarily from bytecode.
- One bytecode location can execute many times. A dynamic event may lack source line info if the artifact has no debug symbols.
- Source weaving and bytecode weaving mechanisms can describe "static locations" at different layers; pure runtime proxies observe through **intermediary objects**.

Hence the phrase "a point in source code" in explanations is a learner-friendly shorthand for **an identifiable static location**, whereas in real engineering you must specify the layer under discussion: source syntax, AST, bytecode, instruction, method descriptor, or runtime proxy entry.

### Distinguishing Where a Hook Is Placed From Where Outcomes Happen

An around advice can wrap an entire method execution; the pointcut selects from a static signature while advice measures a **runtime span**. If the method throws an exception deep inside its body, that same execution join point terminates via the throwing path. Do not think each return/throw branch requires a "new source line" for advice to observe it, unless the tool models them as separate join points.

## 9. From One Static Location to Many Events When Applying a Pointcut

Suppose a pointcut describes:

```text
execution method whose name is "send"
AND runtime argument message is nonempty
```

This is **pseudocode**, not universally valid syntax. In a tool supporting this condition set:

1. Name/signature rules narrow down the candidate set **by program structure**.
2. Checking nonempty arguments requires using values at **each runtime call**.
3. Advice applies to runs satisfying **all conditions**, via the enabled weaving/proxy mechanism.
4. Two executions of the same method can yield different matching outcomes because args differ.

Comparison table:

| Situation | Same static location? | Runtime event occurs? | Does advice necessarily run? |
| --- | --- | --- | --- |
| Method is never called | Potential location exists. | No. | No corresponding event exists to advise. |
| Call site in a loop running 5 times | One call site. | Possibly 5 calls. | Depends on pointcut kind, conditions, and interception path. |
| Method called twice with different args | Can be same call site/method. | Two events. | May select one, both, or neither. |
| Target called directly, bypassing proxy | Source method still exists. | Real execution occurs. | Proxy handler does not run for that call path. |
| Method woven into bytecode | Location in artifact transformed. | Each execution can trigger hook. | Still depends on pointcut, conditions, and real deployment. |
| Async task submitted, not yet executed | Submit call site may have occurred. | Submit event exists; task execution may not yet. | Depends on selecting submit vs. task execution/completion. |

If the goal is **counting processed items**, define clearly whether you count **invocation attempted**, **execution entered**, **completed successfully**, **thrown**, or **logical operation**. They differ on retries, cancellation, timeouts, pre-target errors, or when the return value is an asynchronous handle.

## 10. Design Consequences: Choosing a Pointcut at the Wrong Layer Creates Subtle Bugs

### 10.1. Wanting to Advise a Group of Methods Yet Selecting by Call Site

A timing policy for `save` may need to cover every execution of the method. If the pointcut selects only a few **call** sites in module A while calls from module B are missed, counts can be incomplete. Conversely, a policy tied to a specific caller may need a method-call join point to know caller-side context.

**Ask the engineering/business question:** Do you want to intercept "the method behavior being executed" or "a caller at a specific place issuing the call"? Only then choose the join point kind.

### 10.2. Logging and Overhead Depend on Event Counts, Not Line Counts

A pointcut matching one call site in a hot loop can trigger millions of advice executions per second. One log line per pass can cause massive I/O pressure. Benchmark against **runtime frequency**, sampling, and real workloads. Counting how many source lines are woven helps understand **location scope**, not total overhead.

### 10.3. Static Point Looks Like It Matches, Yet Advice Does Not Run

Causes to check:

- The code branch was not taken; the event did not occur.
- Runtime data failed pointcut conditions.
- The call went directly to the target instead of through the proxy.
- The pointcut was placed on the wrong join point kind (call instead of execution, or vice versa).
- Actual runtime object/overload/implementation differed from expectations.
- The aspect was not registered, the class was not woven, or the running artifact differed from the inspected artifact.
- Language/tool limitations: `final`, `private`, constructors, modules, classloaders, or unsupported join point kinds.

Verify each cause with controlled observation; never conclude solely from a pointcut expression "looking right".

### 10.4. Advice Runs More Times Than Expected

Causes:

- A call site is looped or re-entered via recursion.
- Operations are retried by another system or by around advice itself proceeding multiple times.
- Multiple callers reach the same method execution.
- Multiple advice/aspect instances match the same event.
- Nested wrappers or double instrumentation send one logical operation through multiple layers.
- Tasks are re-run after errors, timeouts, or at-least-once delivery.

When investigating, attach a correlation ID for the **logical operation** and distinguish it from an invocation ID for **each run**. Do not merge them into one number if the domain needs them separated.

## 11. How to Test the Source/Runtime Boundary

A good test suite must demonstrate both **positive matching** and **negative matching**, while verifying actual occurrence counts.

| Test case | Setup | Expectation to confirm |
| --- | --- | --- |
| Zero occurrence | Branch skips call site or 0-iteration loop. | No advice triggered by that event. |
| One occurrence | Call once through intercepted path. | Advice runs the exact designed count and order. |
| Many occurrences | Call same call site N times. | Advice count scales with occurrences meeting the rule, not line count. |
| Polymorphic target | Same call site with two implementations. | Selection by static signature/runtime type matches contract. |
| Direct target vs. proxy | Call through proxy and directly. | Confirms proxy interception boundary limits. |
| Method-call vs. execution | Use a tool supporting both kinds. | Observes right caller/callee place without mixing kinds. |
| Recursion/nested call | Call recursive method or another method on target. | Counts and order are clear; specifically test self-invocation. |
| Dynamic filter | Change args/context values at same call site. | Only occurrences satisfying predicate are selected. |
| Exception path | Target throws error. | After-throwing/finally advice act per contract; caller gets right error. |
| Async | Submit task then complete later. | Separate submit event, execute event, completion event. |
| Weaving/config mismatch | Run actual production artifact. | Confirms hooks are genuinely installed, not only matching in a demo. |

Collect evidence from outputs, metrics, traces, or counters in **an environment with the real AOP mechanism active**, not just unit tests calling the target directly. With tools that report join-point matching or inspect bytecode, combine that info with runtime tests to confirm both "where it can apply" and "where events actually fired".

### A Numerical Verification Check

Suppose there are two methods:

- `A.save()` is called 10 times and matches the pointcut on all 10.
- `B.save()` is called 7 times, yet 3 runs have args failing the dynamic condition.
- Both methods are called via a fully intercepting AOP path, each selected occurrence runs one advice only, and there are no retries.

Then the expected advice count is **10 + (7 − 3) = 14**, even though the number of method declarations is only 2. The result 14 rests on explicit path and condition assumptions; change data, scheduling, retries, or configuration and the count must be recalculated.

## 12. Common Conceptual Mistakes

**"There is one call in source, so there will be one join point."** Incomplete. Specify the join point kind and recognize one location can emit 0, 1, or many occurrences.

**"A join point is just a line number."** No. Line numbers are location metadata for readers/debuggers; multiple statements can share a line, one statement can span lines, and compilers can generate code or strip debug info.

**"Method-call and method-execution are equivalent."** No. One attaches to the calling side, the other to executing the body; selected points and contexts differ.

**"If a pointcut matches the signature, advice is guaranteed to run."** False if runtime never reaches that point, dynamic conditions fail, or interception is inactive/does not cover the call path.

**"Every execution of a method passes through an interface proxy."** False: direct calls to the target and internal calls also exist. Scope depends on the specific AOP model.

**"Count aspect advice by counting annotated methods."** False: that gives at most candidate counts, whereas advice execution counts depend on each execution pass and conditions.

**"Once an async method returns, the task is done."** False for APIs returning a handle before completion. Place hooks at the exact event kind you intend to measure.

**"One business outcome equals one invocation."** Not necessarily: retries, idempotency, distributed calls, batching, and cancellation can produce many-to-one or zero-outcome relationships.

## 13. Self-Assessment Exercises

### Question 1 — Loops and Conditions

```java
for (int i = 0; i < 6; i++) {
    if (i % 2 == 0) {
        task.run(i);
    }
}
```

How many `task.run(i)` call expressions are in the snippet, and how many calls actually happen if the loop runs normally? **Answer:** one code location; three calls for `i = 0, 2, 4`.

### Question 2 — Polymorphism

A variable of type `Processor` receives `SafeProcessor` and `FastProcessor` objects across two loops. The same `processor.process()` expression is called 5 times on each object. How many call-site locations and how many occurrences? **Answer:** one call site assuming the snippet writes that expression once; 10 occurrences; executed body is determined by the runtime target.

### Question 3 — Recursion

For `factorial(4)`, how many times does execution enter `factorial`'s body and how many times does it evaluate the recursive call expression `factorial(n - 1)`? **Answer:** four body executions, three recursive-call evaluations. The initial call comes from the caller.

### Question 4 — Proxy

A call `proxy.save()` is recorded by the handler, whereas `target.save()` is not recorded. Does this contradict both running the same business method? **Answer:** no. The handler is attached to **the call path through the proxy**, not automatically intercepting every execution of the target.

### Question 5 — Placement for Timing

You need to measure the full completion time of an async job, yet `after-returning` advice only observes when the job-submitting method returns a `Future`. What should you do? **Answer:** identify and additionally instrument the completion event of the future/task; separate submit latency from end-to-end latency and handle exceptions/cancellation.

### Question 6 — Pointcut Verification

A marker appears on a method yet no advice is seen. List at least three distinct possibilities. **Suggested answer:** marker placed on metadata not read by the matcher; call path bypassed the proxy; method never ran; runtime condition unsatisfied; engine not activated or artifact not woven.

## Conclusion

In AOP, **static code locations** answer "where can the program produce join points?", while **runtime events** answer "what actually happened during this run?". In models supporting the *join-point shadow* concept, shadows bridge the two views; with proxies or other techniques, observation boundaries are determined by call paths and implementation contracts. A single source call site can produce countless runtime passes, select multiple implementations, or be skipped altogether. Therefore, before counting advice runs or writing pointcuts, identify **the join point kind, code layer under consideration, dynamic conditions, and the actual path the program executes**.