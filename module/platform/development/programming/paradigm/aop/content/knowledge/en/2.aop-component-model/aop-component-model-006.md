# Base Program, Weaver, and Woven Result in AOP

## 1. Three Components Forming the Aspect Weaving Model

In **Aspect-Oriented Programming (AOP)**, a program can be described in terms of two groups of concerns: the primary application behavior and cross-cutting rules such as runtime observation, auditing, tracing, or certain execution policies. **Weaving (aspect weaving)** is the process of combining cross-cutting rules with selected execution points, so that the resulting behavior includes both the original logic and the added parts.

The three model components to understand are:

1. **Base program / target program:** existing classes, methods, and processing flows prior to applying a specific set of aspect rules.
2. **Weaver:** the mechanism using aspect definitions and execution-point selection rules to attach cross-cutting behavior in the right locations; how it attaches depends on timing and implementation technology.
3. **Woven program / woven behavior:** the program or execution structure with combined behavior. With bytecode weaving, this can be transformed class files. With proxy-based interception, original classes may remain unchanged on disk while combined behavior exists along the call path through the proxy.

Mental formula:

~~~text
Base program ─────────────────────────┐
                                      │
Aspect definition (pointcut + advice) ├──► Weaver / application mechanism
                                      │           │
Config, data types, and environment ──┘           ▼
                                            Woven result
                                                  │
                                                  ▼
                                      Combined execution behavior
~~~

The diagram above is a **conceptual model**. Not every AOP mechanism runs a standalone transformation step before the application starts; some mechanisms inject behavior at class-load time or dispatch calls right at runtime.

### Learning Objectives

After this lesson, you should be able to separate base code from aspect rules, explain how a weaver identifies join points and attaches advice, predict post-weaving behavior, and distinguish what is observable in compiled files versus what appears only at runtime.

## 2. Base Program: Describing Behavior Before Aspects

The **base program** is the code carrying functionality directly needed by application users. For example, a unit-price calculation service:

~~~java
final class PriceCalculator {
    int total(int basePrice) {
        return basePrice + 20;
    }
}
~~~

This is an **illustrative snippet**, not a standalone program with a `main` method. Without an aspect applied, calling **total(100)** returns **120**; the class contains no operations recording start or end markers.

Understand the scope of the term "base" accurately:

- **At the source level:** it can be the `.java` files written by developers.
- **At the compiled-code level:** it can be the bytecode produced from Java before the weaving step.
- **At the target-object level:** it can be the business-executing instance to which an interceptor delegates.

Therefore, the statement "the weaver modifies the base program" needs clarification. Some weavers modify bytecode; some mechanisms create representative objects; some add dispatch paths while leaving original class files untouched. You cannot deduce the shape of the result solely from the label "AOP."

The base program still needs proper responsibilities, sensible interfaces, and consistent business behavior. Weaving does not fix flawed domain design or supply missing invariants.

## 3. Aspect Definition as the Second Input to the Weaving Process

An aspect typically describes **where to apply** and **what behavior is applied**. Related concepts:

| Concept | Role |
|---|---|
| **Join point** | An execution point the AOP model supports recognizing: e.g., at method execution, at method call, or upon field access depending on the technology. |
| **Pointcut** | An expression or rule selecting join points within the scope to process. |
| **Advice** | Additional behavior running before, after, on failure, or around a join point. |
| **Aspect** | Unit encapsulating pointcuts, advice, and potentially configuration, state, or additional declarations. |
| **Target** | Original class/object/execution code affected. |
| **Weaver** | Processor combining aspect rules with the program at a stage supported by the mechanism. |

**Tool-neutral aspect pseudocode** example, not Java syntax that can be passed directly to `javac`:

~~~text
aspect TracePrice
    pointcut pricedOperation =
        execution of PriceCalculator.total(int)

    before pricedOperation:
        print("trace: start")

    after-finally pricedOperation:
        print("trace: end")
end
~~~

The meaning of the example is: select the **execution of PriceCalculator.total(int)**; run one behavior before running base code and a final behavior regardless of normal or exception exit, per hypothetical rules. If the chosen technology does not support that join-point or advice type, configuration must be adjusted or another mechanism selected.

Distinguish clearly:

- **Join point** is the set of locations the system *is capable of* affecting.
- **Pointcut** selects only *a subset* of that set.
- **Advice** specifies *what to do* at those selected locations.
- **Weaver** decides *how to realize* the rule on actual code or call paths.

A pointcut is not a statement inside the base function body; nor does merely having a method name appear in an expression guarantee every call to that method will be intercepted. Coverage depends on join-point kind, matching rules, and the weaving mechanism.

## 4. What Tasks Does a Weaver Perform?

Conceptually, a weaver addresses five concerns.

### 4.1. Receive Inputs and Build Context

The weaver needs to know which classes/code can be affected, which aspect definitions are active, and which rules apply. Depending on the tool, inputs may be source code, compiled files, libraries on the classpath/module path, annotations, class-loading configuration, or type metadata.

For example, a pointcut selecting annotated methods needs an appropriate way to read annotations. A pointcut selecting method signatures needs information about names, parameters, and types. Conditions depending on runtime context may need checking later than the code-reading phase.

### 4.2. Locate and Check Applicable Join Points

The weaver or interceptor mechanism identifies execution points matching the supported model. Distinguish:

- **Method execution:** point where a method's body begins executing.
- **Method call:** site in code calling another method.
- **Field access:** reading/writing a field, if supported by the technology.
- **Other points:** object instantiation, constructor execution, or exception handlers depending on model and technology.

One method invocation can involve both a **call join point** on the caller side and an **execution join point** on the callee side. Those two choices differ in location and number of affected points. Tools that only support interception via interfaces/proxies usually cannot observe all of the points listed above.

### 4.3. Attach Advice to the Execution Path

When a point matches, the weaver selects how to attach **before**, **after**, **around**, or other supported advice types. A simple pattern looks like:

~~~text
Caller
   │
   ▼
Before advice
   │
   ▼
Base behavior
   │
   ▼
After advice
   │
   ▼
Caller receives result
~~~

This diagram is intentionally simplified: exceptions, around advice, early returns, or multiple aspects can make the actual flow more complex. With **around advice**, base behavior does not have to be invoked strictly once if the technology lets advice control **proceed**. Skipping `proceed` can skip the base work entirely; invoking it multiple times can repeat side effects. This is both a powerful capability and a semantic risk.

### 4.4. Preserve the Call Contract or Make Intentional Changes

Weaving must generally preserve callable signatures, valid return types, exception propagation capability, and compiled-code validity. Yet **preserving signatures does not mean preserving behavior**: an aspect can alter the return value, throw a new error, perform I/O, delay the call, or refuse to invoke the base method.

Design policy must state explicitly what may change. For example, timing-only advice should not silently change the return value or swallow exceptions. Advice performing retry must account for idempotency of the base behavior.

### 4.5. Produce Output Artifacts or Set Up Execution Mechanisms

Outputs can be:

- Woven bytecode saved as class files / JARs.
- Bytecode transformed when classes load into the JVM.
- Proxies/interceptors along with a combined call chain at runtime.

Thus, the "woven result" should be described at two levels: **physical artifact** (files/classes/proxies/configuration) and **observable behavior** (whether advice runs, when it runs, and whether it alters outcomes).

## 5. From Base Program to Woven Program: A Step-by-Step Example

Suppose we have the **PriceCalculator** class from section 2, along with hypothetical execution rules:

- Before each execution of **total(int)**, print **trace: start**.
- When the method finishes, even if it throws an exception, print **trace: end**.
- Preserve price calculation and return the result to the caller.

### 5.1. Before Weaving

~~~java
final class PriceCalculator {
    int total(int basePrice) {
        return basePrice + 20;
    }
}
~~~

Execution flow:

~~~text
Call total(100) → add 20 → return 120
~~~

### 5.2. Weaver Processes It

The weaver confirms a join point exists corresponding to the execution point of **total(int)**, the pointcut selects that join point, and advice is applied in the defined sequence.

### 5.3. Post-Weaving Code as a Readable Simulation

~~~java
// SIMULATION of post-weaving logic; not necessarily exact source generated by a weaver.
final class PriceCalculatorWovenSketch {
    int total(int basePrice) {
        System.out.println("trace: start");
        try {
            return basePrice + 20;
        } finally {
            System.out.println("trace: end");
        }
    }
}
~~~

When calling **total(100)**, expected behavior:

~~~text
trace: start
trace: end
~~~

Then the caller receives the value **120**. If `System.out.println(result)` is added at the caller, the line **120** appears on stdout. The method itself only returns an integer and does not print the result itself.

**Note on illustration scope:** a real weaver may insert instructions, generate helper methods, rewrite call sites, add wrappers, or use other forms; it does not necessarily generate exact Java source like the sketch class. What matters here is **runtime behavior**, not claims about bytecode layout.

### 5.4. Output Code Can Differ While Observation Looks Identical

Two different implementations can both print start/end lines and return 120:

1. Directly transforming the bytecode of **PriceCalculator**.
2. Leaving **PriceCalculator** intact, while callers use a wrapper object or proxy intercepting calls.

Observable output along the chosen call path is identical, yet **coverage capability** differs. If a caller holds a direct reference to the original object and invokes without going through the proxy, the second option may bypass advice.

That is why you must not conclude from stdout alone that the system performed compile-time weaving.

## 6. Distinguishing Weaving Time and Output Types

Here the key question is not only *when weaving happens*, but **which artifact is produced and which version callers execute**. The same aspect can produce different physical results:

| Mechanism | Primary inputs | Output to verify | Easily overlooked pitfalls |
| --- | --- | --- | --- |
| **Compile-time weaving** | Source, aspects, supporting compiler | Post-compile class/JAR containing advice | Accidentally running output from a plain compiler |
| **Post-compile/binary weaving** | Original class/JAR, aspects, and weaver | **New binary**, kept separate from original | Packaging an unwoven JAR or reusing output as input |
| **Load-time weaving** | Bytecode, agent/transformer, and configuration | Transformed class definition in the JVM; files on disk may stay unchanged | Class loaded early, wrong classloader, or agent disabled |
| **Runtime proxy/interception** | Target, proxy/interceptor chain | Intermediary object and call path through it; target class may stay unchanged | Caller holds raw target or self-invocation bypasses delegating proxy |

**Artifact check exercise:** suppose `PriceCalculator.java` produces `out/plain/PriceCalculator.class`, and then a binary-weaving step produces `out/woven/PriceCalculator.class`. Tests must **load the version in `out/woven`** to observe advice. With proxies, verify the receiver is a proxy; with load-time weaving, verify the **class definition** was transformed rather than merely checking that the agent JAR sits on the classpath.

Compile-time weaving is convenient when wanting to verify artifacts before release, but requires a suitable toolchain and may require rebuilding. Binary weaving demands managing both pre- and post-artifacts. Load-time weaving depends on class-loading timing, configuration, and classloaders. Proxies are easy to plug in at API boundaries, yet do not automatically intercept paths bypassing them. This is **output analysis of the weaving process**, without equating proxies with bytecode transformation.

## 7. Runnable Java 17 Example: Before and After Adding an Interception Layer

To observe the difference without installing a separate AOP tool, the program below builds three call paths:

1. Calling **BasePriceService** directly, representing the base program's path.
2. Calling through **WrappedPriceService**, simulating behavior after a weaver inserts before/finally around the call.
3. Calling through a **JDK dynamic proxy**, illustrating a runtime interception mechanism.

Distinguish accurately: the latter two call paths **only illustrate behavior-combination effects and wrapper/proxy limits**; the demo program does not perform real bytecode weaving.

Create file **WeavingModelDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class WeavingModelDemo {
    interface PriceService {
        int quote(int base);
    }

    static final class BasePriceService implements PriceService {
        public int quote(int base) {
            System.out.println("core: quote");
            return base + 20;
        }
    }

    static final class WrappedPriceService implements PriceService {
        private final PriceService target;

        WrappedPriceService(PriceService target) {
            this.target = target;
        }

        public int quote(int base) {
            System.out.println("advice: before");
            try {
                return target.quote(base);
            } finally {
                System.out.println("advice: after");
            }
        }
    }

    static PriceService intercepted(PriceService target) {
        return (PriceService) Proxy.newProxyInstance(
                PriceService.class.getClassLoader(),
                new Class<?>[] {PriceService.class},
                (proxy, method, args) -> {
                    System.out.println("advice: before");
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException exception) {
                        throw exception.getCause();
                    } finally {
                        System.out.println("advice: after");
                    }
                });
    }

    public static void main(String[] args) {
        PriceService original = new BasePriceService();
        System.out.println("original = " + original.quote(100));

        PriceService wrapped = new WrappedPriceService(original);
        System.out.println("wrapped = " + wrapped.quote(100));

        PriceService proxy = intercepted(original);
        System.out.println("proxy = " + proxy.quote(100));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 WeavingModelDemo.java
java WeavingModelDemo
~~~

Exact stdout:

~~~text
core: quote
original = 120
advice: before
core: quote
advice: after
wrapped = 120
advice: before
core: quote
advice: after
proxy = 120
~~~

Reading the output:

- **original:** only core code runs, because the original object is not wrapped by an interceptor on that call path.
- **wrapped:** before and finally parts wrap the core execution, while result 120 remains unchanged.
- **proxy:** calling through the JDK dynamic proxy triggers the handler; the handler invokes the original method via reflection, and then the finally block runs.

Catching **InvocationTargetException** and rethrowing **getCause()** preserves the exception raised by the target method, instead of forcing callers to receive a reflection wrapper. The example focuses on the **quote** method and does not prove that every Java method can be intercepted by a proxy in every environment.

### Why Do the Three Paths Differ from Three Differently Woven Programs?

Because all three run inside **a single illustrative program** with three objects. The second step is a developer-written Decorator; the third step is a JDK proxy. A real bytecode weaver can produce a similar execution path, yet artifacts, join-point semantics, and method-selection rules must be verified on the real tool. The demo only helps visualize what to expect when learning the weaving model.

## 8. Shape of the Woven Result: Physical and Semantic

To avoid confusion, evaluate the result along two questions.

### 8.1. How Do Physical Artifacts Change?

Possibilities include:

- **Modified class files:** VM bytecode gains calls to advice, method structures, metadata, or helper members.
- **Woven JAR:** artifact packaged from output classes that passed through binary/compile-time weaving.
- **Modified class definitions in the JVM:** a transformer supplies woven bytecode upon class loading, while files on disk may remain unwoven.
- **New proxy objects:** original class stays unchanged; changes reside in representative objects and wired call paths.

Not every weaver outputs **.java** files. Decompiling a class can help visualize flow, yet decompiled code does not necessarily match original source structure or debug line ordering.

### 8.2. How Does Semantic Behavior Change?

This is the primary evaluation criterion when writing technical Knowledge:

- Which join points actually have advice running?
- Does advice run before, after, on exception, or around?
- How many times does it run per invocation?
- Are return values, exceptions, and side effects preserved?
- Is there an alternate path that bypasses advice?
- When multiple aspects apply together, what is the ordering?

A class with transformed bytecode **does not guarantee** the desired rule applied correctly. Conversely, a proxy changes behavior without any original `.class` file being modified.

## 9. Weaving-Time Matching and Runtime Decision Conditions

Not every pointcut can be resolved completely from static code.

For example:

- **Static conditions:** a method has a specific signature or carries a marker annotation, if the weaver can inspect that metadata.
- **Dynamic conditions:** record only if an argument at call time meets a criterion or task context holds a specific value.

A weaver may identify potential locations at compile/load time, then leave runtime checks to execute when the program runs. Other technologies evaluate selectors when an interceptor receives a call.

Therefore, distinguish three sets:

1. **Join points supported by the AOP model**.
2. **Join points potentially matching the pointcut based on known information**.
3. **Join points that actually trigger advice in a specific run**.

Statistics for "how many methods matched at compile time" and "how many times advice ran" answer two different questions. Conditional paths, lazy loading, exceptions, or asynchronous calls can make actual executions fewer or greater than static sites.

## 10. Ordering When Multiple Aspects Apply Together

Suppose an operation is wrapped by both **Tracing** and **Retry**.

~~~text
Tracing(Retry(Core))
  → Tracing sees one cycle containing all attempts.

Retry(Tracing(Core))
  → Tracing may see each attempt separately.
~~~

The difference holds only when wrappers/advice implement the behaviors shown in the diagram, yet it demonstrates that composition order affects **output meaning**, not merely appearance. When before/after exist from multiple aspects, "which runs first" must be specified via the tool's precedence/order mechanism and verified in practice.

Another example:

~~~text
Before A
    Before B
        Core
    After B
After A
~~~

This is **one valid nesting order**, not a universal default across all tools. If two aspects lack stable ordering, depending on log ordering or state mutation is a design bug.

An **around advice** can skip the core call if it does not forward, or repeat the call if it retries; post-weaving output can therefore differ noticeably from the base program. If core logic sends money or publishes messages, repeated invocation requires duplicate-prevention guarantees.

## 11. Easily Misunderstood Boundaries of Weaving Scope

### 11.1. Self-Invocation Through a Proxy

Consider conceptual code:

~~~java
void outer() {
    inner();
}

void inner() {
    // Processing needing tracking
}
~~~

If the object executing **outer** is the raw target and the **inner()** call happens internally, an interceptor relying entirely on an external proxy may not see that call. With a bytecode-weaving mechanism supporting the **execution of inner** join point, advice can still apply. To predict accurately, know **the join-point kind and actual call path**.

### 11.2. Method Calls Do Not Equal Field Accesses

A method-call proxy does not automatically become a field read/write interceptor. If an aspect needs to track field access or constructors, verify the tool has those join-point types. Do not claim all annotations or all class members are treated identically.

### 11.3. Multiple Loaders for a Class or Classes Outside Weaving Scope

In systems using class loaders, the same class name can be loaded under multiple distinct class identities. Weaving configuration must cover the exact class scope in use. A class loaded before a transformer is installed may not automatically be modified afterward, unless the technology supports and performs appropriate retransformation/redefinition.

### 11.4. Unchanged Source Does Not Prove Advice Is Inactive

Compile-time or load-time weaving can change execution paths even when reading a `.java` file shows only business code. Hence, when investigating bugs, you cannot merely text-search a method body for helper calls; check the weaver, selection points, and artifact/runtime.

### 11.5. Exiting via Exception Differs from Returning Normally

**After-returning** and **after-throwing** express different outcomes; **after-finally** can ensure exit logic runs on both success and error paths, depending on tool semantics. Do not log "operation succeeded" in advice that only proves the method ended. In particular, a method returning an object representing async work does not mean that work has finished.

## 12. The Weaver and Program Correctness Contracts

Good weaving analysis goes beyond "did it print extra logs?" to examine **execution contracts**.

### 12.1. Return Value

If the target returns **120**, pure observation advice should let the caller continue receiving **120**. For **around advice** allowed to alter results, changes must be an intentional part of policy and compatible with the method contract.

### 12.2. Exceptions

If the target throws an error, interceptors should have a clear policy on forwarding, transforming, or recording it. Swallowing exceptions inside advice accidentally turns failures into successes and can break caller invariants. An exception thrown by advice itself can also replace the original exception; decide precedence and error recording explicitly.

### 12.3. Side Effects

Logging or metrics recording can encounter I/O errors. In some systems, observation errors must not break business logic; in mandatory audit systems, recording failures may need to block the operation. That is a policy decision, not default behavior of an advice keyword.

### 12.4. Concurrency and Aspect State

If an aspect stores state shared across multiple calls, evaluate thread safety and reentrancy. If storing context per thread, asynchronous work may run on another thread; an appropriate context-propagation strategy is needed. Weaving does not solve concurrency issues on its own.

### 12.5. Security and Data

Advice recording arguments or return values can accidentally store sensitive information. The weaver only attaches behavior at the right places; it does not decide what data may be collected. Broadly applied pointcuts must have controlled scope and output data.

## 13. How to Verify a Post-Weaving Result

A verification procedure should distinguish **weaver loaded/configured** from **advice actually executed**.

### Step 1 — Define the Expected Contract

Document which classes/methods must match, join-point kind, which advice applies, expected exceptions, and ordering requirements. For example: every call to **PriceService.quote** via the specific interception path records begin/end exactly once and still returns the same result.

### Step 2 — Inspect Configuration and Artifacts

Depending on the mechanism:

- With compile-time/binary weaving, check that the deployed artifact is the woven one.
- With load-time weaving, check that the transformer/agent and class-loading scope are active.
- With proxies, check that callers hold proxy references rather than direct targets.

Appropriate class/bytecode inspection tools or weaver diagnostics can be used, while avoiding treating a single observed instruction as complete proof for all runs.

### Step 3 — Test Behavior on Real Paths

Create cases matching the pointcut and cases not matching it. For matching cases, verify advice execution count, return value, and order. For non-matching cases, ensure advice does not misfire.

### Step 4 — Test Edge Cases

Include exceptions, multiple aspects matching together, nested calls, self-invocation when using proxies, direct calls to target, concurrent execution, and asynchrony where relevant. Especially test dynamic pointcut conditions at runtime.

### Step 5 — Compare Old and New Behavior

Split the comparison into:

| Property | Before weaving | After weaving | Verification question |
|---|---|---|---|
| Business result | Returns **120** | Usually still **120** with pure observation advice | Was the value altered? |
| Technical side effects | No trace | Trace before/after present | Right positions, right count? |
| Exceptions | Propagates original error | May add error logging | Unintentionally swallowed or replaced? |
| Call path | Caller to target | May go through proxy or transformed code | Any paths bypassing advice? |
| Artifact | Unwoven class/program | Woven class, transformed loaded class, or runtime proxy | What did the weaver actually modify? |

## 14. Common Mistakes

**Mistake 1 — Treating an aspect as self-executing code just because it was declared.** An aspect declaration must be recognized and applied by an AOP mechanism. If the weaver is not enabled or the pointcut does not match, expected behavior may not appear.

**Mistake 2 — Thinking the woven result is always a new Java file.** Most practical analysis looks at bytecode, class loading, or call-interception paths; Java source may not change.

**Mistake 3 — Confusing static weaving with proxies.** Weaving can directly affect chosen execution locations, whereas proxies usually depend on calls passing through a representative. You cannot generalize one tool's limits into universal limits of AOP.

**Mistake 4 — Testing only a single happy path.** Behavior may look right on normal paths while advice is skipped on internal calls, duplicated during retries, or mishandled on exceptions.

**Mistake 5 — Treating pointcuts as immune to refactoring.** Renaming packages, annotations, methods, or reorganizing classes can change the matched set. Test scope and adopt stable naming.

**Mistake 6 — Assuming after always implies success.** Advice running when a method finishes does not guarantee a business operation committed or an async task finished.

**Mistake 7 — Ignoring aspect ordering.** Nested advice can change the meaning of metrics, transactions, retries, or caching. When ordering is a correctness condition, specify and verify it.

**Mistake 8 — Assuming woven artifacts are identical across every machine.** Classpath inputs, compiler/weaver versions, class loaders, and configuration can affect results. Builds and runtimes must be reproducible and observable.

## 15. Reasoning Exercises from the Three Components

### Exercise 1: Does the Weaver Create a New File?

An application uses a proxy to wrap **PriceService**. **BasePriceService.class** on disk does not change, yet advice logs appear when calling through the interface.

**Question:** Can that be viewed as a program with combined behavior? Can you conclude **BasePriceService** bytecode was modified?

**Hint:** Combined behavior exists on the proxy path; there is no basis to say the original class was modified.

### Exercise 2: Same Source, Different Result

Two deployments from the same source: environment A enables load-time weaving, environment B omits the transformer configuration. Does B definitely run the advice?

**Hint:** No; you must inspect the actual weaver and applied classes. Identical source code is not enough to assert identical behavior.

### Exercise 3: Selecting the Right Join Point

You want to mark **every execution** of method X, yet the pointcut selects sites **calling X** in only one group of callers.

**Question:** Can invocations be missed when X is called from elsewhere?

**Hint:** Yes. Call join points from one set of callers are not the same as execution join points at X itself.

### Exercise 4: Around Advice Skipping Base Behavior

An advice intercepts a call and returns a default value without forwarding to base behavior.

**Question:** Does the woven program still definitely preserve original functionality?

**Hint:** No. Without clear guarantees around this rule, the weaver or advice has altered business semantics.

### Exercise 5: Equivalence Testing

The unwoven program returns 120. The woven program also returns 120, yet records the same metric twice. Is asserting result 120 alone enough?

**Hint:** Not yet; you must check additional effects, advice execution count and order, and also verify error paths and out-of-scope call paths.

## 16. Reference Diagram for Reading Any AOP System

~~~text
(1) BASE PROGRAM
    Source / bytecode / target object
    "What is the original behavior?"
                │
                ├─────────────────┐
                │                 │
(2) ASPECT SPECIFICATION          │
    Pointcut: where?              │
    Advice: what to do?           │
    Precedence: what order?       │
                │                 │
                ▼                 ▼
(3) WEAVER / INTERCEPTOR MECHANISM
    Compile / post-compile / load / runtime
    "Which join-point kinds are actually supported?"
                │
                ▼
(4) WOVEN RESULT
    Transformed bytecode or call path via proxy
    "Which artifact changed?"
                │
                ▼
(5) OBSERVED EXECUTION
    Which advice ran, when, how many times?
    Was target called? What were the result and error?
~~~

When encountering a new AOP technology, first identify **base code, aspect definitions, weaving mechanism, and actual application points**. Then distinguish **post-weaving artifacts** from **runtime-observed behavior**. These two steps let you read and diagnose an aspect-based system technically accurately, even when the base program contains no direct calls to cross-cutting logic.