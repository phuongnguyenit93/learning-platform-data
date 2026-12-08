# Inputs, Outputs, and Aspect Application Timing in Weaving Architecture (AOP)

In **Aspect-Oriented Programming (AOP)**, **weaving** is the process of combining a base program with **aspects** so that additional behavior (*advice*) takes effect at **interception points** (*join points*) matched by a **pointcut**. Understanding weaving architecture is not just memorizing terms: learners need to know **which inputs are processed, in what form the composed result exists, and at what time the composition happens**.

Two moments are very easy to confuse:

- **Aspect composition timing (weaving/composition):** a tool or mechanism prepares execution paths containing additional behavior, such as during build, class loading, or proxy creation.
- **Advice execution timing:** the running program actually reaches a selected join point, dynamic conditions are met, and advice is triggered.

An aspect may be woven at build time while advice runs thousands of times after deployment. A proxy may be created at startup yet advice runs zero times if nobody calls through the proxy. Therefore, **"an aspect has been composed" does not equal "advice has run."**

This lesson explains general AOP architecture. Different tools have different join point models and composition mechanisms; capabilities of one model should not be treated as a guarantee for every AOP system.

## 1. Objectives

After this lesson, you will be able to:

1. Identify the base program, aspect definitions, pointcuts, advice, configuration, weaving tools, and execution environment.
2. Describe **inputs** for compile-time, binary/post-compile, load-time, and runtime composition.
3. Recognize **outputs** as composed bytecode/artifacts, load-time class definitions, or proxies/interceptors, depending on the mechanism.
4. Distinguish **static point-match evaluation** from **dynamic condition checks** at runtime.
5. Explain why having an aspect class or a valid pointcut does not yet guarantee the actual call path is intercepted.
6. Compare aspect application milestones by join point coverage, build impact, class loading, deployment, and maintenance.
7. Test normal returns, thrown errors, nested advices, proxy bypass calls, and unwoven classes.
8. Read and run a Java 17 example simulating runtime composition without mistaking it for bytecode weaving.

## 2. Weaving Architecture Map

General mental diagram:

```text
BASE PROGRAM                         ASPECT DEFINITION
  Source code / bytecode              Pointcut + Advice
           |                                 |
           +-----------+   +-----------------+
                       |   |
                       v   v
                   [WEAVER / COMPOSER] <--- Config + type information
                           |
                           v
               APPROPRIATE COMPOSED RESULT
         Woven bytecode / class definition / proxy
                           |
                           v
                    PROGRAM RUNS
                           |
                           v
             Does join point actually occur?
                      /          \
                     No           Yes
                     |             |
                 No advice    Check conditions
                                   |
                              Advice runs
```

Some models do not have a weaver modifying class files and instead use interceptor chains. The diagram only describes logical responsibilities. Physical inputs/outputs depend on the mechanism.

### 2.1. Which Component Does What?

| Component | Function |
| --- | --- |
| **Base program** | Contains existing business logic, e.g., `OrderService.submit()` |
| **Join point model** | Defines interceptable point kinds: method execution, call, field get/set, constructor… if supported |
| **Pointcut** | Selects a set of join points by type, name, signature, context, or matching conditions |
| **Advice** | Specifies behavior before, after success, after error, or around |
| **Aspect** | Encapsulates pointcuts and advice policies |
| **Weaver/composer** | Combines aspects with the program's execution paths |
| **Configuration** | Selects processed classes/paths, exclusions, aspect ordering, application environment |
| **Runtime** | Executes the composed program and triggers advice at join points |

Interception points are defined by the **AOP model**, not solely by Java syntax. For example, a JDK dynamic proxy intercepts calls through interface methods, but does not automatically see every direct field access or constructor.

## 3. Inputs: What Is Needed to Weave?

### 3.1. Base Program

Depending on the mechanism, input may be:

- **Source code** at the compilation stage;
- **Bytecode** after compilation, such as `.class` files;
- **Artifacts** containing bytecode and metadata, e.g., JARs;
- **Bytecode right before the JVM defines the class**;
- **Objects and method/interface contracts** used to assemble proxies at runtime.

Each input form leads to different scopes and verification methods. A bytecode processor needs code containing join points; a runtime proxy must ensure callers use the representative object.

### 3.2. Aspect Definitions

An aspect describes at least two ideas:

1. **Which points to select?** Pointcuts can filter by join point kind, declaring type, package, signature, annotations, or context.
2. **What to do at those points?** Advice can log, time, audit, or enforce a policy capable of altering behavior.

Some AOP systems also require declaring precedence when multiple aspects match together. Around advice can wrap inner chains, so `Timing(Retry(Operation))` differs from `Retry(Timing(Operation))`.

### 3.3. Type Information and Dependencies

To locate the right methods, a tool may require:

- Declaring classes, superclasses, and interfaces;
- Parameter type lists/order, return types, modifiers;
- Annotations or metadata;
- Classes referenced by advice;
- Classpath/module path and class loaders;
- Corresponding JDK, compiler, and weaving tool versions.

If type info or dependencies mismatch between build and runtime, interception points may be missed or class-loading errors may occur. Matching method names alone is not enough; overloads and inherited methods can change the matched set.

### 3.4. Scope Configuration

Configuration may include:

- Which classes, packages, modules, or artifacts may be processed;
- Excluded classes, including infrastructure code of the advice itself;
- Aspect ordering;
- When transformations activate;
- How proxies are created and distributed;
- Policy when a pointcut matches nothing or a tool does not support a join point.

Overly broad pointcuts can create duplicate logs, overhead, and unintended interception. A valid pointcut where the class lies outside weaving scope also produces no advice on the desired path.

## 4. Outputs: What Form Does the Composed Program Take?

A logical concept is:

```text
wovenProgram = weave(baseProgram, aspects, configuration)
```

This is **model notation**, not a Java API. Physical outputs take many forms:

| Mechanism | Typical output | What to verify |
| --- | --- | --- |
| Compile-time | Class files/artifacts integrating aspect logic during compilation | Is the exact compiler/weaver output used at runtime? |
| Binary/post-compile | Bytecode/artifacts transformed after compilation | Does the packaging step use the transformed version? |
| Load-time | Class definition containing bytecode transformed before the JVM defines the class | Did the transformer process the right classes at the right time? |
| Runtime proxy/interceptor | Assembled representative object or call chain | Do callers pass through the representative? |
| Runtime redefinition (if supported) | Certain live class definitions conditionally updated | Do the JVM and tool permit changes of that kind? |

**Output is not necessarily modified source files.** In load-time weaving, JAR files on disk can remain untouched. With proxies, business classes may have completely unaltered bytecode.

Do not equate four distinct numbers: **number of inspected classes**, **number of woven join points**, **number of created proxies**, and **number of advice executions**.

## 5. Compile-Time Weaving

**Compile-time weaving** combines aspects as part of the compilation step.

```text
Source code + Aspect definition + Config + Dependencies
                         |
                         v
                    Compiler/Weaver
                         |
                         v
                 Woven bytecode
                         |
                         v
                       Runtime
                         |
                  Join point occurs
                         |
                    Advice runs
```

### 5.1. Strengths

- Execution paths are prepared before the application starts.
- Certain type, pointcut, or binding errors can be caught at build time.
- The exact artifact to be deployed can be tested directly.
- Creating per-object proxies is not necessarily required when bytecode is already composed.

### 5.2. Checks Needed

- Did the build tool actually run the weaving step?
- Which set of classes is included in the compiled and woven scope?
- Do build caches/incremental builds produce inconsistent artifacts?
- Is the deployed artifact truly the **woven version**?
- Are code generated by other tools or third-party dependencies within scope?
- If an aspect changes, which parts must be rebuilt?

**Composing at compile time** does not mean advice runs inside the compiler. Advice still typically runs when join points occur in the deployed program.

## 6. Binary or Post-Compile Weaving

In this model, the Java compiler or another tool generates base bytecode **first**. The weaver takes that bytecode along with aspects and produces a new output.

```text
Java source -> javac -> ORIGINAL .class
                              |
                         Aspect/config
                              |
                           Weaver
                              |
                              v
                          WOVEN .class -> Package -> Runtime
```

### 6.1. Why Choose This Approach?

You may need to separate functional compilation from adding cross-cutting policies. It is useful when base code was compiled separately or the build has multiple steps, provided the tool is permitted to process that bytecode.

### 6.2. Critical Mistake

If a pipeline accidentally packages `ORIGINAL .class` instead of `WOVEN .class`, the program may still run yet **have no advice**. Likewise, accidentally weaving twice can cause duplicate application if the tool is not designed for repetition.

Verify the final classes, weaver input/output paths, bytecode validity, and JVM compatibility. Do not assume a tool can modify every library or platform class.

## 7. Load-Time Weaving

**Load-time weaving** performs transformations before or during JVM **class definition**, as bytecode passes through a configured class loader/transformer.

```text
Original bytecode -> Class loader / Transformer
                             |
                   Aspect + Config
                             |
                             v
                 Transformed class definition
                             |
                             v
                    JVM executes class
                             |
                        Advice runs
                       at join point
```

### 7.1. Inputs and Outputs

Inputs typically include class bytecode, aspects, class-selection config, class-loading environment info, and required dependencies. Output is **a transformed class definition inside the JVM**; a new `.class` file on disk is not required.

### 7.2. Why Class-Loading Timing Matters

If a class has already been defined by the JVM **before** the LTW mechanism activates, you cannot assume it will automatically be woven. Java Instrumentation provides redefinition/retransformation capabilities within certain limits, yet that is not an automatic feature of every LTW system.

Factors to check include class loaders, class-definition timing, class filters, bytecode/JVM limits, and module configs. Two same-named classes defined by different loaders can be two distinct runtime types with different interception scopes.

### 7.3. A Commonly Misunderstood Limit

Java module configurations have `requires`, `exports`, and `opens` with specific meanings. Those declarations **do not automatically weave aspects**. Access rights, reflection, class loaders, and bytecode transformation capability must be examined per specific tool and JVM.

## 8. Runtime Composition via Proxies/Interceptors

In another option, the runtime creates a **proxy** or **interceptor chain** to intercept when calls pass through that path.

```text
Target + Interface + Advice/Interceptor
                      |
                      v
                  Create proxy
                      |
                      v
              Caller holds proxy
                      |
                      v
                 Method call
                      |
               Before -> Target
                      |
               After/Throw/Finally
```

Inputs are the target object, matching interface or class contract, interception policy, and call-selection rules. Output is the **representative**. The target class can remain unmodified.

### 8.1. Advantages

- Policies can be assembled at runtime per object or configuration.
- Interception paths can be expressed explicitly as an interceptor chain.
- Does not necessarily modify business-class bytecode.
- Well suited for observing calls crossing APIs or interface ports, within the mechanism's supported scope.

### 8.2. Limitations to Remember

With **JDK dynamic proxies**, the handler receives calls through **the proxied interfaces**. It does not automatically intercept all constructors, private methods, internal `this.otherMethod()` calls inside the target object, or direct field accesses.

Even once a proxy is built, calls to the **original object** can bypass advice. An interface proxy also does not turn into a weaver supporting method-call join points across all source locations.

## 9. Comparing Composition Timing and Advice Execution Timing

| Case | When is structure composed? | When does advice run? |
| --- | --- | --- |
| Compile-time | During build/compilation | When a woven join point executes |
| Binary/post-compile | When processing bytecode post-compiler | When running transformed artifact and hitting join point |
| Load-time | When class is transformed before JVM defines it | When that class's code hits join point |
| Runtime proxy | When assembling representative/interceptor chain | When call passes through proxy and matches condition |
| Runtime retransform (if supported) | When tool is permitted to retransform class | When matching point of transformed definition executes |

Saying **"aspect applies at runtime"** is sometimes ambiguous: it could mean **runtime proxy assembly**, **transforming running classes**, or simply **advice triggering at runtime after build-time weaving**. Clarify which meaning applies in technical discussions.

### 9.1. Static Conditions and Dynamic Conditions

Part of a pointcut can be evaluated by **type name, package, signature, or annotation** early on. Conditions such as **argument values**, runtime object identity, or control-flow state may only be known when the call happens.

A weaver may insert dynamic-condition checks ahead of time; later, that condition decides whether advice runs on a **specific invocation**. Thus "the join point resides in woven code" does not guarantee advice runs on **every** traversal of that site.

## 10. Java 17 Example: Assemble Structure First, Invoke Advice Later

This example uses **JDK dynamic proxies** to show runtime composition inputs/outputs and the ordering of two advice layers. It does **not** pretend to be a compile-time or load-time weaving example. All code runs standalone on JDK 17.

Save to file `WeavingLifecycleDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class WeavingLifecycleDemo {
    interface WorkPort {
        String execute(String id);
        String lookup(String id);
    }

    static final class WorkService implements WorkPort {
        @Override public String execute(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("id blank");
            }
            return "OK:" + id;
        }

        @Override public String lookup(String id) {
            return "FOUND:" + id;
        }
    }

    static Object invokeTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static WorkPort withAdvice(String label, WorkPort target) {
        return (WorkPort) Proxy.newProxyInstance(
                WorkPort.class.getClassLoader(),
                new Class<?>[] { WorkPort.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("execute")) {
                        return invokeTarget(method, target, args);
                    }

                    String id = (String) args[0];
                    String value = id == null ? "<null>"
                            : id.isBlank() ? "<blank>" : id;

                    System.out.println("[" + label + "] before " + value);
                    try {
                        Object result = invokeTarget(method, target, args);
                        System.out.println("[" + label + "] after " + result);
                        return result;
                    } catch (Throwable error) {
                        System.out.println("[" + label + "] throw "
                                + error.getClass().getSimpleName());
                        throw error;
                    } finally {
                        System.out.println("[" + label + "] finally");
                    }
                });
    }

    public static void main(String[] args) {
        WorkPort original = new WorkService();
        WorkPort inner = withAdvice("INNER", original);
        WorkPort outer = withAdvice("OUTER", inner);

        System.out.println("ASSEMBLED");
        System.out.println("CALLER " + outer.execute("R-1"));

        try {
            outer.execute(" ");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER_ERROR " + error.getMessage());
        }

        System.out.println("LOOKUP " + outer.lookup("R-2"));
        System.out.println("DIRECT " + original.execute("R-3"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 WeavingLifecycleDemo.java
java WeavingLifecycleDemo
```

Output:

```text
ASSEMBLED
[OUTER] before R-1
[INNER] before R-1
[INNER] after OK:R-1
[INNER] finally
[OUTER] after OK:R-1
[OUTER] finally
CALLER OK:R-1
[OUTER] before <blank>
[INNER] before <blank>
[INNER] throw IllegalArgumentException
[INNER] finally
[OUTER] throw IllegalArgumentException
[OUTER] finally
CALLER_ERROR id blank
LOOKUP FOUND:R-2
DIRECT OK:R-3
```

### 10.1. What Are the Inputs, What Is the Output?

`withAdvice(label, target)` takes an observation-layer label, an object implementing `WorkPort`, interface information, and interception logic. It returns a **`WorkPort` proxy**. `inner` wraps the original object; `outer` wraps `inner`.

After the two `withAdvice` calls, the program prints `ASSEMBLED`: the structure has been assembled. No `execute` has been called yet, so **no advice lines appear yet**.

### 10.2. When Does Advice Execute?

`outer.execute("R-1")` passes through the outer proxy, then the inner proxy. OUTER prints `before`, INNER prints `before`, the target runs, then INNER finishes and OUTER finishes. The order is the result of nesting `OUTER(INNER(Target))`.

The call with `" "` throws `IllegalArgumentException`. Both proxy layers log the error branch and `finally`; `invokeTarget` unwraps `InvocationTargetException` to preserve the original target error.

### 10.3. Which Calls Are Not Observed?

`outer.lookup("R-2")` passes through the proxy but does not match the `execute` condition. `original.execute("R-3")` **matches by name** yet goes straight to the original object without passing through the proxy. Neither prints advice lines.

This is proof: **mechanism assembled** differs from **advice executed on every call path**.

### 10.4. Scope of Illustration

The code uses JDK proxies rather than transforming bytecode. The condition `method.getName().equals("execute")` is a simple Java filter; with overloads in practice, signatures must also be checked. It does not simulate field get/set, constructors, or other join point kinds. Logged data is solely pedagogical; avoid logging sensitive information in real systems.

## 11. Two Inputs That Look Similar Yet Produce Different Scopes

Suppose `OrderService` calls `PaymentGateway.charge()`:

- **Method call join point** can attach to the **call site written** inside `OrderService` code.
- **Method execution join point** can attach to the **executing method** of `PaymentGateway`.
- A proxy around `PaymentGateway` can only observe call paths routed through the issued representative.

If a requirement selects "all calls issued from the order package," that can be a different set of points from "all methods declared in the order package." A tool supporting only method interception does not automatically observe all method-call join points in bytecode.

Similarly, to select **direct field reads/writes**, a proxy intercepting only getters/setters is **insufficient**. You need a technology with field-access join points and suitable weaving scope, or redesign explicit access boundaries.

## 12. Aspect Ordering Is Part of the Input

Two aspects can match the same join point. Assembling as:

```text
Timer(Retry(Target))
```

may measure the entire retry chain, whereas:

```text
Retry(Timer(Target))
```

may cause the timer to run per attempt. Likewise, ordering among authorization checks, caching, transactions, and tracing can change policy semantics.

Do not infer ordering from filenames or declaration order when the technology does not promise that. You need verified precedence rules or interceptor-chain configurations.

## 13. Advanced Topics

### 13.1. Already-Loaded Classes

Adding a transformer to the JVM **after** a class has been defined does not by default modify that class. If the technology permits retransformation/redefinition, it must follow conditions and limits; do not treat it as an innate property of every weaving mechanism.

### 13.2. Objects Already Handed Out

Creating a new proxy does not replace every previous reference to the original object. If callers still hold the original, a bypass path remains. Choose carefully when proxies are created and where objects are managed/handed out to the program.

### 13.3. Multiple Class Loaders and Modules

Two same-named classes loaded by different loaders can be two distinct runtime types. A transformer or weaving scope for one loader does not necessarily cover another. JPMS and Java access rules must also be considered per JVM/technology rather than assuming package names suffice.

### 13.4. Asynchronous Completion

A method may return a `CompletableFuture` immediately while internal work still runs. After-returning advice around the future-creating call observes **the method returning a future**, not necessarily **the task completing successfully**. Suitable completion-tracking mechanisms are required if targeting asynchronous outcomes.

### 13.5. Advice Causing Errors Itself

Logging advice that throws can turn an otherwise successful call into an error. Around advice calling proceed twice can repeat side effects. Cleanup in `finally` can mask the original exception if it throws a new error. Weaving architecture must govern both **ordering** and **behavior-preservation contracts**, not just application sites.

## 14. Verifying Success Across Four Levels

| Level | Question | Evidence |
| --- | --- | --- |
| **Defined** | Do the aspect/pointcut exist? | Recognized by build or configuration |
| **Selected** | Does the pointcut select the intended points? | Tests for signature, point kind, scope, conditions |
| **Woven/Composed** | Was the output created and used? | Transformed classes or properly issued proxies |
| **Executed** | Does advice actually run on valid paths? | Integration tests on real invocations and outcomes |

A system can PASS levels 1–3 yet FAIL level 4 if nobody calls through the proxy, dynamic conditions are false, or the wrong artifact runs. Conversely, seeing one log line run does not prove **all** critical business paths enforce the policy.

### 14.1. Suggested Test Matrix

| Test case | What to prove |
| --- | --- |
| Join point matching name/signature | Advice runs the right number of times |
| Different overload | No unintended match |
| Normal return path | Result preserved if observing only |
| Exception-throwing path | Original exception preserved and context cleaned up properly |
| Direct call vs. proxy | Bypass limits clearly understood |
| Self-invocation | Know whether mechanism passes through advice |
| Unwoven class / different loader | Missed points detected |
| Compile-time output | Deployed artifact is the composed version |
| Binary output | Original classes not mistakenly packaged |
| Load-time | Transformer runs before class definition |
| Two matching aspects | Ordering and effects correct |
| Asynchronous task | Return distinguished from completion |
| Multiple retries | No duplicate side effects outside contract |

## 15. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Thinking "having an aspect file runs automatically" | No advice | Verify weaving/composition mechanism |
| Thinking build-time weave means advice runs at build time | Misunderstood lifecycle | Separate composition timing and trigger timing |
| Forgetting to use post-binary-weave artifact | Missing advice despite green build | Inspect final output |
| Enabling load-time transformer too late | Target classes already loaded | Check class-loading timeline |
| Creating proxy while still handing out raw object | Call paths skip advice | Control reference distribution |
| Choosing overly broad pointcut | Duplicate logs, performance impact | Restrict signature, point kind, and scope |
| Assuming proxies intercept field access | Direct accesses missed | Use mechanism supporting suitable point kinds |
| Ignoring multi-aspect ordering | Wrong retry, logging, transaction scope | Verify precedence |
| Ignoring results/exceptions | Advice may alter business behavior | Test both return and throw |
| Not tracking class loaders | Some classes go unprocessed | Check class source and loaders |
| Treating created proxy count as advice execution count | Wrong metrics | Count invocations separately |
| Not testing bypass paths | Critical policies skipped | Also test paths without advice |

## 16. Practice Exercises with Answers

### Exercise 1: Timing and Output

A compile-time weaver produces aspect-composed classes at 10:00. The program first invokes a matching method at 10:30. When did weaving and advice execution occur?

**Answer:** Weaving occurred during the 10:00 build. Advice ran at the 10:30 join point when the program executed and applicability conditions held. Two distinct milestones.

### Exercise 2: Wrong Artifact

After running a binary weaver, the deployment pipeline picks up pre-transformation bytecode instead. What can happen?

**Answer:** The deployed artifact lacks advice logic even though individual build/weaving steps may have reported success. Package and test the **exact woven output**.

### Exercise 3: Late-Registered Transformer

A `Service` class was already defined before the load-time weaver became active. Can you assume the running class is modified immediately?

**Answer:** No. LTW normally processes during class loading/definition. Modifying already-loaded classes requires dedicated mechanisms with their own conditions and limits, not by default.

### Exercise 4: Proxy

A proxy for `OrderPort` was created, yet component A calls `original.execute()` while component B calls `proxy.execute()`. Why does A have no advice?

**Answer:** A uses the raw object and bypasses the proxy. Creating a representative does not automatically replace all references. This is a **composed call path** issue, not necessarily a wrong pointcut.

### Exercise 5: One Class, Many Calls

A class is woven once at build time and a matching method is called 100 times. Must advice run exactly once?

**Answer:** No. Advice can run on each join point occurrence, subject to dynamic conditions and aspect-chain structure. Weave count and invocation count are different.

### Exercise 6: Join Point Kind

Requirement: intercept direct field reads. Does a JDK dynamic proxy wrapping getters guarantee this?

**Answer:** No. Direct field access does not necessarily call getters through the proxy. You need an AOP model supporting field-read join points and a suitable composition mechanism, or a different API boundary.

### Exercise 7: Runtime Composition

In the Java 17 example, why does `ASSEMBLED` print before the `[OUTER]` and `[INNER]` lines?

**Answer:** The proxies were **created and assembled** before `execute` was called. Handlers/advice only run when calls pass through proxies and match conditions.

### Exercise 8: Two Aspects

If ordering is `Timer(Retry(Target))`, what does Timer typically measure? What if `Retry(Timer(Target))`?

**Answer:** Outer Timer spans the entire retry sequence; inner Timer may measure each attempt. Verify the actual ordering established by the technology.

### Exercise 9: Asynchronous Completion

A method immediately returns an incomplete future. After-returning advice logs `SUCCESS`. Is it certain the async task succeeded?

**Answer:** No. Returning from the future-creating method differs from future completion. Track actual completion and result contracts.

## 17. Key Takeaways

- **Inputs:** base code/bytecode or objects, aspect/pointcut/advice definitions, type info, configuration, and composition mechanism.
- **Outputs:** transformed artifact/class, load-time class definition, or proxy/interceptor depending on architecture; source files are not always modified.
- **Application timings:** compile time, post-compile, class load time, or runtime chain assembly; each has distinct scope and limits.
- **Weaving occurs structurally earlier; advice executes when matching join points occur.** Configuring an aspect does not prove it ran.
- **Point selection** (pointcut), **composition** (weaving), and **execution** (advice invocation) must be tested independently.
- With multiple aspects, **nesting order** affects results, errors, timing measurements, and side effects.
- When using AOP for critical policies, verify **artifacts, class loading, proxy references, bypass paths, and contract preservation**, rather than inspecting only aspect source.
