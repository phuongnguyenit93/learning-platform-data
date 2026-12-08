# Weaving: The Process of Combining Aspects with a Program in AOP

In Aspect-Oriented Programming (**AOP**), we want to describe certain common behaviors — such as measuring duration, auditing, tracing, or enforcing policies — once and apply them at defined points in a program. **Weaving** is the process of **combining the behavior described in an aspect with target program code**, producing an execution in which, at matching points, the additional behavior and primary behavior run according to defined rules.

An important insight: defining an aspect and selecting application sites is only *intent*. Weaving is the step that turns that intent into a combination **that takes effect when the program executes**. Depending on the mechanism, this process happens at compile time, post-compile, at class-load time, or at runtime. There is no single weaving time, interception-point type, or code-modification method across all AOP technologies.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Accurately describe what inputs weaving takes, how it identifies application points, and what behavior it produces.
- Distinguish **aspect**, **advice**, **join point**, **pointcut**, **target**, and **weaver**, and explain their relationships.
- Distinguish **compile-time weaving**, **binary/post-compile weaving**, **load-time weaving**, and runtime combination forms.
- Understand the difference between **bytecode transformation** and **wrapping calls via proxy/interceptor**.
- Analyze advice ordering, impact on results/exceptions, interceptable scope, and scenarios easily missed.
- Verify that weaving actually occurred, choose an appropriate mechanism, and recognize risks when applying policies at many points.

## 2. Intuitive Model: Where Is an Aspect Combined?

Consider a ticketing application with `bookTicket()`. The method's core responsibility is checking seats and creating bookings. Responsibilities such as tracking latency or recording technical events may need to apply to many different operations.

Manually inserting the same timing snippet into dozens of methods easily causes tracking code to become **scattered (scattering)**. If one method reserves seats, writes logs, and formats trace information, responsibilities easily become **tangled (tangling)**.

AOP lets us express a policy along the lines of:

> For execution points matching the selection condition, run additional behavior before, after, or around the main behavior.

Weaving realizes that combination.

```text
Target code / program                  Aspect definition
- bookTicket()                         - Application-point selection rules
- cancelTicket()                       - Duration measurement behavior
- calculatePrice()                     - Success/error handling
           \                            /
            \                          /
             +----- Combiner (weaver)
                         |
                         v
               Effective program
               ┌─────────────────────────┐
Call --------->│ record start time       │
               │   bookTicket()          │
               │ record end / outcome    │
               └─────────────────────────┘
                         |
                         v
                  Result or error
```

The diagram is a **conceptual model**. One weaver may transform bytecode to create integrated code; another system may assemble call interceptors at runtime. In some technologies, the term weaving is used strictly for code transformation; in general presentations of AOP, it also includes wiring interception layers at runtime. Always state which mechanism is being discussed.

### 2.1. Weaving Is Not the Same as "Calling Another Function"

A direct `logger.log(...)` call inside each method is code manually placed by a developer. In AOP, **pointcuts determine where** and **advice determines what to do**; weaving makes them take effect at matching execution points. This work can generate new bytecode, instrument interception logic when classes are defined, or assemble wrapper chains.

However, not every shared behavior needs weaving. If business logic actively calls a shared pricing component, that is direct functional reuse, not naturally an aspect.

## 3. Components Participating in Weaving

| Component | Role | Question to answer |
| --- | --- | --- |
| **Aspect** | Encapsulates application-point rules and cross-cutting behavior | What shared policy is described? |
| **Join point** | A point in the execution flow or structure that can be intervened at per the AOP mechanism | At which points can behavior be inserted? |
| **Pointcut** | Selects matching join points; may combine static and dynamic conditions | Where does the policy take effect? |
| **Advice** | Code executed before, after, or around the selected point | What must be executed at that point? |
| **Target** | Component providing primary behavior, e.g., an object with the booking method | Which business behavior is affected? |
| **Weaver** | Mechanism merging pointcuts/advice with program application sites | How and when is the combination produced? |
| **Woven artifact / runtime composition** | Usable result after weaving | What extra steps will the program execute? |

A mnemonic: **join points are visitable locations, pointcuts are filters selecting locations, advice is the action at the location, aspect is the policy group, and weaver is the component performing the combination**.

Do not mix up concepts:

- **A pointcut is not advice.** A selection condition "all executions of order-processing tasks" does not yet describe the behavior to insert.
- **A join point is not a pointcut.** A join point is a concrete point in the execution model; a pointcut is a rule that can match multiple points.
- **An aspect is not always a once-created singleton object.** Aspect lifecycle/state depends on the language and implementation mechanism.
- **A weaver is not a business method.** It serves to combine separate descriptions; some mechanisms produce new code, others build intermediary layers.

### 3.1. The Mechanism Must Define a Join-Point Model

Examples of interception-point types a language or AOP tool may support include: method execution, method call, object creation, field access, exception handling, or other control points. **There is no guarantee all mechanisms support all these types.**

A **method call** point and a **method body execution** point are also not equivalent: a method can be called from many places; choosing the caller side versus the execution-body side creates different observability and scope of application. With mechanisms that only intercept calls going through a proxy, internal call paths bypassing the proxy will not be intercepted.

## 4. How Does the Weaving Process Work?

This is a conceptual workflow; actual details may differ across tools.

1. **Collect inputs.** The weaver receives target code/classes, aspect definitions, pointcuts, advice, and needed configuration or precedence information.
2. **Identify supported join points.** Based on the technology's model, determine points where behavior can be inserted or wrapped.
3. **Evaluate pointcut conditions.** Static conditions such as name, type, and signature can be resolved early; conditions depending on runtime data may require additional checking at runtime.
4. **Plan composition.** Decide which advice applies at which point, how arguments, results, and exceptions are passed, and the order among multiple advice.
5. **Perform composition.** Transform code/bytecode, configure a transformer at class-load time, or build a proxy/interceptor chain depending on the approach.
6. **Execute and observe.** Actual calls traverse the combined logic; verify running at the right time, in the right order, the right number of times, and preserving the primary task's contract.

```text
Aspect + Pointcut + Advice        Target program
            |                            |
            +------------+---------------+
                         |
                  Select join points
                         |
                  Attach behavior
                         |
        +----------------+----------------+
        |                                 |
  Generate/modify class code       Build interception chain
  or bytecode                      at runtime
        |                                 |
        +----------------+----------------+
                         |
                    Run program
                         |
               Observe result / error
```

The selection point **is not necessarily decided entirely before running**: signature types can match during code combination, while conditions based on argument values or dynamic state may have to be checked on every execution. Do not conclude from "pointcut matched during configuration" that advice certainly runs on every call.

## 5. Weaving Times: Four Common Groups

Grouping helps choose a solution and predict observability. Specific names sometimes differ across technologies.

| Option | Timing | Typical impact | Trade-offs |
| --- | --- | --- | --- |
| **Compile-time weaving (CTW)** | When compiling from source | Generates code or bytecode with aspect behavior integrated | Needs tool integration in the build pipeline; must manage sources and generated output |
| **Post-compile/binary weaving** | After bytecode exists, before running or packaging | Transforms compiled classes into new classes | Must control versioning and artifact compatibility |
| **Load-time weaving (LTW)** | When the JVM is about to define a class | Transforms bytecode along the class-loading path | Must configure loading/transformation mechanisms and control class scope |
| **Runtime composition** | When creating objects, building proxy/interceptor chains, or certain instrumentation forms | Behavior routes through an intermediary layer or dynamically intervened code | Depends on call paths, object types, transformation capability, and runtime state |

### 5.1. Compile-Time Weaving

At compile time, the weaver can read aspect descriptions and source code to produce output already carrying the additional behavior. Running the resulting artifact **does not necessarily require an equivalent point-lookup step on every call**; some dynamic conditions may still be checked at runtime.

Advantages: output can be verified as a build artifact, easily version-pinned, and avoids altering classes at load time.

Limitations: more complex build process; may require a special compiler or processing step. Editing an aspect or pointcut may require rebuilding. If generated code differs from source, debuggers or stack traces may contain extra locations/call frames.

**Do not conclude compile-time weaving is always faster than every other approach.** Cost also depends on advice type, pointcut breadth, JVM optimizations, and work done inside the advice.

### 5.2. Binary/Post-Compile Weaving

The weaver receives previously built bytecode, inserts or edits needed parts, and outputs a woven bytecode version. This helps when compiled classes exist and you cannot or do not want to compile from source in the same step.

Note carefully: must preserve class loadability, valid bytecode structure, class-file version compatibility, bytecode verification, packaging, and artifact provenance. If classes are transformed multiple times unintentionally, advice may be applied twice or generated outputs may become inconsistent.

### 5.3. Load-Time Weaving

In Java, mechanisms hooked into class loading can receive bytecode **before a class is defined** and transform its contents according to rules. For instance, a class transformer can join the class-loading pipeline, though each tool decides which classes may be modified and how.

Key points to understand:

- Registration order of multiple transformers can affect the final output; one transformation must be compatible with the next.
- Classes loaded before configuration takes effect are generally not automatically processed like classes loaded afterward.
- Ability to affect library classes, classes in other modules, or special classes depends on permissions, configuration, and environment limits.
- Test tooling or packaging environments may have different class-loading paths from production; verify in the actual configuration.

Load-time weaving is a way of **performing composition at the class-loading stage**. It is not synonymous with every "dynamic AOP" scenario.

### 5.4. Runtime Composition: Proxies, Interceptors, and Instrumentation

A system can create a **proxy** or chain of **interceptors** wrapping a target object. Callers access through the representative; the representative executes advice and forwards the call. This is easy to visualize and flexible per object configuration, yet it only intercepts calls **that actually pass through the representative**.

Another branch of technology can intervene in code at runtime using instrumentation/class-transformation capabilities. Redefining an already-loaded class is subject to VM and tool constraints; never assume arbitrary class structure changes or all join points can be modified while a program is running.

Therefore:

- **A proxy does not directly edit the target class's bytecode**; it primarily changes the call path.
- **Instrumentation is not automatically a complete AOP system**; a join-point selection model, advice, ordering, and composition semantics are still required.
- **Weaving is not the same as re-running**; combining once and invoking many times are two distinct activities.

### 5.5. Timing Diagram

```text
Source code
   |
   |  [Compile-time weaving may occur]
   v
Initial bytecode
   |
   |  [Post-compile/binary weaving may occur]
   v
Bytecode for packaging/execution
   |
   |  [Load-time weaving may occur before class definition]
   v
Class loaded and defined by the JVM
   |
   |  [Proxy/interceptor may be built; some mechanisms support runtime intervention]
   v
Calls execute through the combined path
```

These are **selectable positions**, not a mandatory pipeline where every step must be used. A system may use one option or combine several if they are compatible and genuinely needed.

## 6. How Does Weaving Change the Execution Path?

Suppose a point has `before`, `after returning`, `after throwing`, `finally`, and `around` per the semantics supported by the tool.

### 6.1. Before/After Behavior

- **Before:** runs prior to the target task; if blocked by an error or special decision, the target may not execute.
- **After returning:** runs when the target completes along the success path; "return" does not include exceptions.
- **After throwing:** runs along the error path; does not run by default on success.
- **After/finally:** typically meant for final cleanup regardless of success or failure; check the exact tool's semantics.
- **Around:** wraps the selected point and can coordinate forwarding into the target operation; the most powerful and carries the greatest risk of altering primary behavior.

The concept **proceed** typically expresses the step "continue the inner execution chain" of around advice. When a policy is only for logging or timing, the safe choice is usually to forward **exactly once** and preserve the result/exception. Some mechanisms allow skipping, altering arguments, calling multiple times, or replacing the result; these are capabilities to use intentionally, not harmless defaults.

### 6.2. Aspect Ordering

Two aspects A and B both wrapping work T can compose as follows:

```text
A(
   B(
      T()
   )
)
```

If both A and B perform a before action, an after-success action, and a final action, the intuitive order is:

```text
A before
B before
T
B after returning
B finally
A after returning
A finally
```

This is an order **following the nested structure A(B(T))**, not a default priority rule across all technologies. Changing composition order to B(A(T)) changes the execution path as well.

In the case of an exception, the "after success" action does not run. "After error" and "finally" behaviors follow each advice's contract; user code inside advice can also throw new exceptions. When multiple aspects exist, clearly define ordering and how error control is intended.

### 6.3. What Must Be Preserved in the Program Contract

A pure observation policy should not accidentally:

- Alter the business `return` value.
- Swallow exceptions, convert errors into success results, or cause new errors solely from log formatting.
- Call the primary work an extra time.
- Modify observable data without permission.
- Write secrets from parameters or results into log records.

Weaving increases reuse, yet **does not repeal the contract** between callers and business components.

## 7. Java 17 Example: Combining Two Behaviors Around One Method

The example uses a **JDK dynamic proxy** to place two wrapping layers around the same object. The goal is to clearly see **composition order** and the effect on success/error paths. A proxy is a form of **runtime call composition**, not an illustration of bytecode modification; nor does it represent every join point that other weavers may support.

Save the program as `WeavingDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Locale;

public class WeavingDemo {
    interface Task {
        String run(String input);
    }

    static final class CoreTask implements Task {
        @Override
        public String run(String input) {
            if (input == null || input.isBlank()) {
                throw new IllegalArgumentException("Dữ liệu rỗng");
            }
            return input.trim().toUpperCase(Locale.ROOT);
        }
    }

    private static Object invokeTarget(
            Method method, Object target, Object[] arguments) throws Throwable {
        try {
            return method.invoke(target, arguments);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Task weave(String name, Task target) {
        return (Task) Proxy.newProxyInstance(
            Task.class.getClassLoader(),
            new Class<?>[] { Task.class },
            (proxy, method, arguments) -> {
                if (!method.getName().equals("run")) {
                    return invokeTarget(method, target, arguments);
                }

                System.out.println(name + " before");
                try {
                    Object result = invokeTarget(method, target, arguments);
                    System.out.println(name + " after returning");
                    return result;
                } catch (Throwable ex) {
                    System.out.println(name + " after throwing");
                    throw ex;
                } finally {
                    System.out.println(name + " finally");
                }
            }
        );
    }

    public static void main(String[] args) {
        Task task = weave("A", weave("B", new CoreTask()));

        System.out.println("Kết quả: " + task.run("  aop  "));

        try {
            task.run(" ");
        } catch (IllegalArgumentException ex) {
            System.out.println("Bắt lỗi: " + ex.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac WeavingDemo.java
java WeavingDemo
```

Exact expected output:

```text
A before
B before
B after returning
B finally
A after returning
A finally
Kết quả: AOP
A before
B before
B after throwing
B finally
A after throwing
A finally
Bắt lỗi: Dữ liệu rỗng
```

**Explanation:**

1. `CoreTask` is the core business logic: rejects blank strings; for valid strings, trims whitespace at both ends and converts to uppercase.
2. `weave("B", new CoreTask())` creates proxy B around the target. `weave("A", ...)` then places A outside B. Thus calls flow A → B → target, and post-behaviors unwind from B back out to A.
3. `method.getName().equals("run")` is an **illustrative filter** for the interception site. It suffices for a single-method `run` example; a real pointcut engine may inspect signatures, target types, annotations, dynamic conditions, and many other criteria.
4. `invokeTarget` unwraps `InvocationTargetException` generated by reflection to forward the real cause. Consequently, the original `IllegalArgumentException` travels out through B then A to the caller.
5. Every proxy only intercepts **calls made through the proxy**. Calling `new CoreTask().run(...)` directly will not run A/B. An internal call on `this` inside the target object also does not automatically loop back through the proxy chain.
6. In the illustrative code, `Throwable` is caught to log the error branch and rethrown; this helps observe errors but **does not mean every error should be handled, recovered from, or logged in full** in a real program.

Limitations of the example:

- This JDK proxy is based on the `Task` **interface**, intercepting method calls through the proxy; it does not automatically intercept `private`, `static`, constructors, or field accesses of `CoreTask`.
- The example only selects the name `run`, not a full pointcut language.
- Chaining A/B via `weave` calls is explicit configuration; an AOP system may compute configuration and ordering from other rules.
- `invokeTarget` only unwraps the reflection wrapper exception. If another proxy mechanism had to propagate a checked exception not in the method declaration, forwarding behavior could be constrained by the interface contract.
- Logging to `System.out` illustrates order; a real observability system must consider latency, reliability, and sensitive data.

## 8. Differences Between Bytecode Transformation and Proxy

This is particularly important when explaining weaving mechanisms.

| Question | Code/bytecode transformation | Proxy/interceptor |
| --- | --- | --- |
| Unit modified | Code content or class definition within supported scope | Call path through a representative object / interceptor chain |
| Direct call on target | Sees combined behavior if corresponding point was actually transformed | Bypassing the proxy usually bypasses proxy logic |
| Internal call via `this` | Can be intercepted if the join point lies in transformed code and is supported | Usually does not pass through the outer proxy |
| Constructors/fields | Depends on tool and supported join-point kinds | Typical JDK dynamic proxies do not intercept these points on the target class |
| Setup time | Compile time, post-compile, load time, or sometimes runtime | When creating proxy/chain and placing representative into usage path |
| Costs, limits | Bytecode transform/verification, JVM compatibility, debug mapping | Intermediary layer cost, call routing, proxy identity, interface/type scope |
| How to verify | Inspect transformed artifact/class and runtime behavior | Ensure callers receive the right proxy and observe calls going through it |

Therefore, you cannot rely on the word "weaving" to conclude "every method call has advice." Actual capability depends on **join-point kind, composition mechanism, and execution path**.

### 8.1. Proxies and Object Identity

A proxy may differ from the target object in `getClass()`, reference comparison `==`, `equals`, `hashCode`, or `toString`, depending on design. Programs relying specifically on object identity/type must evaluate this before introducing proxies. Do not use simplistic method-name criteria to unintentionally apply policies to those foundational methods.

### 8.2. Class Loading and Modules

A bytecode transformer in the JVM must obey class-file format, type verification, access permissions, and transformation-mechanism limits. Even when an aspect matches a pointcut, the runtime environment may disallow accessing or modifying a certain class. In modularized systems, access rules/module exports can also affect instrumentation and reflection.

The ability to **retransform/redefine** an already-loaded class, when provided, also has its own constraints; you cannot deduce that every structural class change is valid. Each mechanism must be checked against the specific tool's documentation and experiments.

## 9. Advanced Weaving: Multiple Aspects, Dynamic Conditions, and Correctness

### 9.1. Conflicts and Composability

Suppose the same operation is wrapped by authorization, transaction opening, auditing, and timing. If authorization sits **inside** transaction creation, a transaction might be opened for an invalid request; if timing sits **outside** a retry loop, the measurement includes all attempts; if timing sits **inside**, each attempt gets its own measurement.

Policies do not always commute:

```text
Timing(Retry(Operation))   -> measures entire retry loop
Retry(Timing(Operation))   -> measures each individual attempt
```

Similar ordering affects whether audit events are written before or after transaction completion. Define **precedence order**, units of work, error paths, and when a result is considered successful.

### 9.2. Dynamic Pointcuts and Control Scope

A signature-based condition can be decided early; conditions depending on arguments, object state, or execution path may be checked at runtime. Dynamic filters expand expressiveness yet can add per-call overhead and complicate reasoning.

Application-point conditions should be clear, narrowly scoped, and use minimal data. A matching method name does not guarantee the policy fits every version or business semantics of the method.

### 9.3. Stateful Aspects and Concurrency

A tracker with shared state can be invoked simultaneously by many threads. If advice updates counters, total duration, or "current request" context, you must understand what scope the aspect is instantiated under and use corresponding synchronization/state-isolation mechanisms.

Do not store a request identifier in a shared instance variable and assume it belongs to the right invocation. With asynchronous tasks, thread-bound context can also be lost when work switches threads. Weaving only defines behavior applied at matching points; **it does not automatically solve context propagation and concurrency safety**.

### 9.4. Idempotency and Advice Around Side-Effecting Operations

An around advice can be designed to retry an operation upon transient failure. Yet if the target already sent a payment command and failed while receiving the response, retrying can create duplicate transactions. The retry mechanism is a shared responsibility; **deciding whether an operation is safe to retry** is a business/external-integration contract.

Do not design retry advice based solely on exception type while ignoring whether side effects may have already occurred. Where needed, use idempotency keys, duplicate detection, transaction boundaries, and uncertain-state handling.

### 9.5. Double Weaving or Missing Weaving

Two opposite errors frequently happen:

- **Not applied:** pointcut too narrow, class already loaded, call path goes straight to target, or mechanism does not support the join-point kind.
- **Repeated application:** two mechanisms intercept the same point, calls pass through multiple proxies, or an already-transformed artifact gets transformed again unexpectedly.

The result can be missing audits, duplicate logs, skewed timings, or repeated side effects. To verify, inspect **how many times advice executes on an actual call**, rather than just checking that a configuration line exists.

### 9.6. Security and Hidden Behavior

A system should not rely solely on a bypassable interception layer to guard critical invariants. If a call path skips a proxy or a class goes unwoven, sensitive operations can still execute. Place protection rules at trustworthy boundaries and test every supported access path.

Additionally, logging/auditing advice must not blindly record passwords, secret keys, access tokens, or private content. A broad system-wide pointcut can make data collection scope very large.

## 10. Testing and Diagnosing When Weaving Does Not Run as Expected

Inspect in the following order:

1. **Is the intended point supported?** Verify the join-point model: method execution, call, constructor, field, or another point.
2. **Does the pointcut match the actual point?** Check signature, type, inheritance structure, dynamic conditions, and exclusion rules.
3. **Did the weaver participate at the right stage?** For compile-time/binary weaving, check the artifact used; for load-time weaving, check class-load timing; for proxies, check the object callers actually hold.
4. **Do advice run in the right order and count?** Test success, error, nested calls, multithreading, and asynchronous tasks.
5. **Is the contract preserved?** Compare return values, original exceptions, state, and side effects of the target task.
6. **Is there operational impact?** Measure actual latency, log volume, and tracing overhead, and check sensitive-data redaction.

With code-transforming mechanisms, debuggers and stack traces may show extra call frames or source info. With proxies, know which representative chain actually receives calls. Reading a business method **is not enough to know full behavior**, because advice may be defined elsewhere.

### 10.1. A Small Yet Meaningful Test Matrix

| Scenario | Expectation to verify |
| --- | --- |
| Call inside pointcut, succeeds | Advice runs exact count, exact order, return unchanged |
| Call inside pointcut, target throws | Error/finally branches right, exception not swallowed |
| Call outside pointcut | No out-of-scope advice |
| Internal call or bypass path | Document exact limit of mechanism in use |
| Two aspects apply together | Composition order matches predefined rules |
| Concurrent/async calls | Context and measurements do not mix |
| Restart/reload/new artifact | Composition method still effective and not duplicated |

Tests running only directly on the target class usually **do not prove** a proxy mechanism was wired correctly. Likewise, tests inspecting only configuration do not prove code was transformed properly. Verify at the actual usage boundary.

## 11. When to Choose Each Composition Option?

Base decisions on concrete questions:

- **Interception-point scope:** only need to intercept interface calls, or need in-class points like constructors/field access?
- **Code control:** can you recompile source, or do you only have compiled artifacts?
- **Policy-change timing:** can you repackage and redeploy, or is dynamic adjustment needed?
- **Runtime environment:** can you configure class loading or instrumentation? What are module and access constraints?
- **Observability:** can maintainers trace applicability rules, ordering, and where behavior is injected?
- **Contract preservation:** have side effects, transaction boundaries, exceptions, concurrency, and data safety been reviewed?

**Directional examples:**

- A static analysis tool may use compile-time/binary weaving when it wants build artifacts to be self-contained with tracking.
- An environment needing intervention as classes load may consider load-time weaving, provided configuration and controlled class scope are verified.
- An application with clear interfaces that only needs to intercept calls via representative objects may use proxies/interceptors, when all usage sites can be supplied the proxy.

These are **selection criteria**, not a guarantee that every option is available on every platform.

## 12. Common Mistakes

| Misconception | Fact to remember |
| --- | --- |
| "Writing an aspect makes the program automatically run advice." | Requires an active composition mechanism and an actual matching point. |
| "Weaving only happens at compile time." | There are multiple composition times, including post-compile, class-load time, or runtime intermediaries. |
| "A proxy intercepts every call to a class." | Only call paths passing through the proxy, within supported methods, are intercepted. |
| "Every join point is supported by every weaver." | Each tool has its own join-point model. |
| "Before/after advice cannot alter primary behavior." | Advice can raise errors or mutate state; around can also affect continuation/results. |
| "When two aspects apply together, order does not matter." | Order decides transactions, permissions, timing, auditing, and retry. |
| "Pointcut matching already verifies weaving." | Must verify artifact/call paths and actual behavior, including error branches. |
| "Broader weaving is always easier to maintain." | Overly broad scope increases hidden behavior, cost, and misapplication risk. |

## 13. Applied Exercises

### Exercise 1 — Identify Components

Given the rule: "On every execution of order-processing features, record start and end timestamps, even when an error occurs."

Identify: what are the candidate join points, what is the pointcut, what is the advice, what is the target, and what must the weaver produce?

**Suggested answer:** Candidate join points are execution points of order-processing methods *if the technology supports this point kind*; the pointcut filters the right group of methods; advice performs timing and recording; target is the business methods; weaving attaches that behavior to matching points so both success and error paths are tracked. Timing and composition technique depend on the chosen mechanism.

### Exercise 2 — Check Ordering

Given the structure `Audit(Timeout(Operation))`, where each wrapping layer logs "before" and "finally". Write the order when the task finishes normally, then compare with `Timeout(Audit(Operation))`.

**Suggested answer:** For the first structure: `Audit before → Timeout before → Operation → Timeout finally → Audit finally`. For the second structure: `Timeout before → Audit before → Operation → Audit finally → Timeout finally`. Concrete timeout behavior can vary by tool; this order only describes nesting the two layers.

### Exercise 3 — Diagnose Missing Advice

An application instantiates `Task original = new CoreTask()`, then creates `Task wrapped = weave("Trace", original)`. Calling `wrapped.run(...)` produces logs, whereas `original.run(...)` does not. Is there a bug in the pointcut?

**Suggested answer:** Not necessarily. If using a proxy-wrapping mechanism as in the example, this is expected behavior for the interception scope. Calls to `original` bypass the proxy. You must adjust dependency wiring or choose a mechanism with suitable interception scope if all call paths are required to be tracked.

### Exercise 4 — Compare Timings

You only possess compiled `.class` files, yet need to apply a new policy before putting the application into production. Can you use conventional source-based compile-time weaving? Which options are worth considering and what must be verified?

**Suggested answer:** Without source code, you cannot assume conventional compilation from source. Binary weaving or load-time weaving can be considered if tools, permissions, and bytecode permit. Verify class-file compatibility, list of intervened classes, error/exception behavior, and the artifact actually executed.

### Exercise 5 — Identify Business Impact

An advice automatically retries `chargeCard()` three times if a timeout occurs. Does the weaving mechanism guarantee business correctness?

**Suggested answer:** No. The mechanism only applies the retry policy at the selected point. A timeout does not prove the previous payment attempt failed; safe retry conditions, idempotency, request IDs, and uncertain-state handling rules are needed. This is why technical composition must respect the business contract.

## 14. Key Takeaways

- **Weaving is the process of combining aspects with a program** so advice executes at join points matching the pointcut.
- Aspects describe policy; pointcuts select where to apply; advice describes behavior; **the weaver turns those descriptions into effective composition**.
- **Composition timing** can be compile time, post-compile, class-load time, or runtime. Options differ in interception capability, call paths, and required tooling.
- **Proxies wrap calls; bytecode transformation intervenes in class code.** Never extrapolate one option's capabilities onto another.
- **Ordering, dynamic conditions, error branches, concurrency, and side effects** determine whether weaving preserves the program's contract.
- Always verify **actual application points, actual call paths, and actual results**, instead of looking only at aspect names or configuration.