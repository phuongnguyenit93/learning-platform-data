# Compile-Time Weaving and Build Pipeline Requirements in AOP

**Compile-time weaving** (CTW) is the approach of combining an **aspect** with a program during the executable code generation phase. The compiler tool or **weaver** uses the base program code, aspect definitions, pointcuts, advice, and type information to produce **bytecode that incorporates additional behavior** at supported interception points.

The most important takeaway of this lesson is: **weaving occurs at build time; advice runs later, when the program executes a matching join point**. An aspect declared in source code does not run by itself. A successful compilation does not prove that the deployed artifact contains the woven bytecode; the system builder must also control the build pipeline, testing, and packaging.

This lesson covers **general basic and advanced AOP**, without attributing the features of one specific tool to every AOP system. Capabilities such as field get/set, constructor, method call, method execution, binding, and advice ordering depend on the specific join point model and weaver tool.

## 1. What Should You Understand After This Lesson?

- What the inputs to compile-time weaving are; which information is required and which depends on the tool.
- What the weaver produces: class files, bytecode, artifacts; why modifying the original Java files is not strictly necessary.
- The differences among **compile-time**, **post-compile/binary**, **load-time**, and **runtime proxy composition**.
- How to design a pipeline so that only the **woven output** is used in integration tests, packaging, and deployment.
- How to configure class scope, dependencies, classpath/module path, aspect ordering, and target JDK level.
- How to manage incremental builds, caches, generated code, double weaving, runtime dependencies, and releases.
- How to prove that a pointcut matches the right locations and that advice actually triggers without altering the business contract.
- Common mistakes when a build reports success yet the program has no advice.

## 2. Weaving Architecture Map

```text
    Base source / bytecode        Aspect definitions
              |                   Pointcut + Advice
              |                          |
              +-------------+------------+
                            |
               Dependencies / type model
               Compiler, weaver, configuration
                            |
                            v
                   COMPILE + WEAVE
                            |
                            v
                     WOVEN CLASSES
                            |
                  Test -> Package -> Deploy
                            |
                            v
                        JVM RUNS
                            |
                 Matching join point?
                         /     \
                       No       Yes
                       |         |
                 No advice   Advice executes
```

This is a diagram of **logical responsibilities**, not a fixed algorithm of a single weaver. When a tool integrates directly into the compiler, compile and weave may sit in a single step. When processing bytecode after compilation, the compiler and weaver are two separate steps.

| Component | Responsibility |
| --- | --- |
| **Base program** | Code with business functionality whose contract must be preserved |
| **Aspect** | Module representing a cross-cutting concern/policy |
| **Pointcut** | Selects join points by kind, signature, type, scope, and context |
| **Advice** | Behavior before/after/around the selected points |
| **Join point model** | Defines which points can actually be intercepted |
| **Weaver** | Combines aspect behavior into the compilation result |
| **Weaving configuration** | Specifies inputs, include/exclude, ordering, and options |
| **Woven output** | Executable code that already has the mechanism to trigger advice |
| **Runtime** | Where calls occur and advice is actually executed |

A class can be successfully woven yet have no calls ever reach the join point. Therefore, **the number of woven classes differs from the number of times advice runs**.

## 3. Inputs to Compile-Time Weaving

### 3.1. Base Program

A typical Java class:

```java
package example.order;

public final class OrderService {
    public String submit(String id) {
        return "ORDER:" + id;
    }
}
```

This is a **standalone class file** located at `example/order/OrderService.java`, without a `main` method. One pointcut might want to select the execution of `submit(String)`; another pointcut might select **calls** to that method.

A **method execution** point is located at the target method, whereas a **method call** point may reside in the caller's code containing the invocation. If only one side is included in the set of woven code, the actual set of interception points may differ. The two kinds of points should not be treated as equivalent.

### 3.2. Aspect Definitions

An aspect typically contains pointcut filters, one or more pieces of advice, and sometimes state/precedence. Example of an architectural goal:

```text
Select: execution of example.order.OrderService.submit(String)
Before: record start timestamp
After returning: record success duration
After throwing: record exception type
Always clean up: restore opened measurement context
```

This is a **conceptual specification**, not direct AOP or Java syntax. A real tool must provide syntax capable of describing those points and how data is bound.

### 3.3. Type Information and Dependency Libraries

To determine whether a pointcut matches, the weaver may need:

- Class, superclass, interface definitions, and signatures;
- Modifiers, annotations, and parameter/return types;
- Code or libraries that the advice calls;
- Classpath or module path for type resolution;
- Compiler version, weaver version, and target bytecode/JVM level.

If the classpath is missing entries, the wrong dependency version is applied, or a weaver version is used that does not support the input bytecode level, the build may fail or produce an unsuitable artifact. Configuration flag names vary widely; **standard `javac` does not automatically understand a specialized pointcut language merely because an aspect file exists in the source directory**.

### 3.4. Include/Exclude Configuration and Precedence

A policy intended only for the order processing gateway should not affect all logging, serialization, or external library code. The build needs to know which set of classes/bytecode is within the tool's processing scope. The pointcut filter in turn decides **which join points within that scope are selected**.

If a class is not in the weave input set, a pointcut that names it correctly still has no effect. If a class has multiple matching aspects, ordering can change the meaning, for example:

```text
Timer(Retry(Operation))  -> measures the entire retry chain
Retry(Timer(Operation))  -> measures each attempt if Timer runs inside retry
```

Ordering should not be inferred from file names; technology-specific precedence rules/configuration and tests must be used.

## 4. Actual Output of Compile-Time Weaving

The output typically consists of `.class` files carrying the additional logic, which may be packaged into a `.jar` or another artifact. The business source code can remain **unmodified**, and how the weaver organizes bytecode does not necessarily resemble inserting `println` statements directly into the method body.

```text
Source + Aspect + Config
          |
          v
 AOP-aware compiler/weaver
          |
          +--> Woven .class files
                         |
                         v
                     Application JAR
                         |
                         v
                        JVM
```

Two concepts must be separated:

- **Intermediate output**: the class directory or bytecode immediately after the weaving step.
- **Deployment output**: the final JAR, image, or application bundle containing the classes that the JVM will load.

A project may run the weaving step successfully yet mistakenly package the original class directory. In that case, the application JAR still runs the business logic, but lacks the advice.

### 4.1. A Proxy Class Does Not Necessarily Exist

When CTW actually transforms bytecode at method execution, a call to the target object can flow through the woven logic right at that method according to the tool's model. This differs from a JDK dynamic proxy, where the caller must hold the proxy object rather than the original target object.

However, **CTW does not automatically guarantee every interception point**. The AOP model, input classes, and join point kinds still constrain the scope of effect.

### 4.2. Woven Does Not Mean Advice Invoked

The following can happen:

```text
Aspect defined:        YES
Pointcut resolved:     YES
Woven class generated: YES
Join point executed:   NO
Advice invoked:        NO
```

Or the join point occurred, yet a runtime condition in the pointcut was not satisfied. The fact that bytecode contains dynamic check logic does not mean advice must run on every execution.

## 5. Weaving Times Easily Confused with One Another

| Combination Type | Timing | Primary Input | Primary Output |
| --- | --- | --- | --- |
| **Compile-time weaving** | During the compiler/weaver step that understands source/aspects | Base source, aspects, type information | Woven classes/artifact |
| **Post-compile/binary weaving** | After standard compiler, before using the artifact | Compiled classes, aspects | Transformed binary |
| **Load-time weaving** | Before the JVM defines the class | Bytecode at load time, transformer/config | Transformed class definition in the JVM |
| **Runtime proxy/interceptor** | When creating/wiring the proxy | Target object, interfaces/class, interceptors | Wrapped proxy/call path |

What compile-time and binary weaving share is that **artifacts can be prepared before runtime**. The difference: binary weaving processes bytecode after a prior compilation step, whereas CTW integrates the weaving operation into the compilation process.

Load-time weaving has its own concerns regarding class loaders, when classes are defined, and the ability to transform already-loaded classes. Runtime proxies have concerns regarding **who holds the proxy reference**. Do not use the limitations of proxies to conclude limitations for all forms of CTW.

## 6. Proper Build Pipeline: From Inputs to Deployment

A pipeline can be modeled as:

```text
1. Resolve toolchain/dependencies
2. Compile and weave the designated inputs
3. Verify woven output and run woven tests
4. Package ONLY the intended woven classes
5. Verify packaged artifact
6. Publish, deploy, run smoke tests
```

This is **process pseudocode**, not commands of a specific build system. If the tool uses a separate binary weaving step, step 2 becomes:

```text
compile base -> create original classes -> binary weave -> woven classes
```

With integrated CTW, the `compileAndWeave` step may be a single task. The critical condition is: **AOP test tasks and packaging tasks must depend on the woven output**, not depend in parallel on the original classes.

### 6.1. Broken Dependency Graph

A dangerous graph:

```text
compile -----+----> package
             |
             +----> weave
```

Here, `package` can run without waiting for `weave`. The desired structure:

```text
compile / weave ---> woven tests ---> package ---> artifact checks
```

Or in a two-step build:

```text
compile ---> weave ---> woven tests ---> package
```

A pure business-logic test step can run early; however, it cannot substitute for **integration tests on woven classes**.

### 6.2. Example Directory Layout, Not a Mandatory Convention

```text
project/
  src/main/java/
  src/main/aspects/
  build/classes-original/
  build/classes-woven/
  build/dist/application.jar
```

These paths only illustrate data flow. Not every tool uses a separate aspect file or two class directories. When both original and woven versions exist, **the exact tasks reading/writing each directory** must be clearly marked and packaging must be guaranteed to pull from the right source.

### 6.3. Where Should Tests Run?

A unit test layer can verify unwoven business logic to make diagnosis easier. However, there must be tests using the **post-weave classes** to verify advice; and once packaged, there should be smoke/integration tests running the **final artifact** in a compatible runtime environment.

Seeing unit tests on the base class pass does not mean a new around advice preserves results and exceptions.

## 7. Java 17 Example: Modeling Woven Output Behavior

**Note:** Standard JDK 17 `javac` does not provide a general-purpose pointcut compiler. The following example **hand-writes a model of the post-weaving logical result** to study preservation conditions and advice ordering. It does not perform CTW itself and does not prove that any real weaver generates the same wrapper structure.

Save the content as `CompileWeavingIllustration.java`:

```java
public class CompileWeavingIllustration {
    static final class OrderService {
        String submit(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("invalid id");
            }
            return "ORDER:" + id;
        }
    }

    // Models the behavior that the woven output may exhibit.
    static final class WovenOrderService {
        private final OrderService target = new OrderService();

        String submit(String id) {
            String shown = id == null ? "<null>"
                    : id.isBlank() ? "<blank>" : id;
            System.out.println("[BEFORE] " + shown);
            try {
                String result = target.submit(id);
                System.out.println("[RETURN] " + result);
                return result;
            } catch (RuntimeException error) {
                System.out.println("[THROW] "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("[FINALLY]");
            }
        }
    }

    public static void main(String[] args) {
        OrderService original = new OrderService();
        WovenOrderService woven = new WovenOrderService();

        System.out.println("BASE " + original.submit("A"));
        System.out.println("WOVEN " + woven.submit("B"));

        try {
            woven.submit(" ");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER_ERROR " + error.getMessage());
        }

        System.out.println("END");
    }
}
```

Run with Java 17+:

```bash
javac -encoding UTF-8 CompileWeavingIllustration.java
java CompileWeavingIllustration
```

Output:

```text
BASE ORDER:A
[BEFORE] B
[RETURN] ORDER:B
[FINALLY]
WOVEN ORDER:B
[BEFORE] <blank>
[THROW] IllegalArgumentException
[FINALLY]
CALLER_ERROR invalid id
END
```

**Analysis:** In this modeled snippet, `OrderService` is the original behavior, while `WovenOrderService` represents an outcome with before, after-returning, after-throwing, and finally behavior. When the operation succeeds, the caller still receives `ORDER:B`. When the input is whitespace, the caller still receives `IllegalArgumentException`; the `[RETURN]` branch does not run, yet `finally`-style cleanup still takes place.

A real CTW weaver may insert bytecode directly into the class rather than generating a `WovenOrderService` as in the example. **Use this program to study the output contract**, then verify a real tool using its own artifacts and integration tests.

### 7.1. Which Tests Prove Real CTW?

Not `javac` succeeding on the illustration code above. With a real weaver, you need to:

1. Verify it recognizes aspect definitions.
2. Verify the target execution points lie within the weaving scope.
3. Verify the post-weaving output classes/JAR are generated.
4. Run that output and assert that advice executes at the right points.
5. Negatively test points outside the pointcut.
6. Verify that business results and exceptions are preserved if advice is observation-only.

A bytecode disassembler such as `javap -c` can assist in inspecting a class, but the shape of transformed code depends on the tool and bytecode optimizations. A single instruction pattern should not be used as the success criterion for every weaver.

## 8. Incremental Builds and Caching

In large projects, builds often reuse old outputs. With CTW, **aspect definitions and weaving configuration must be treated as inputs to the class-producing task**.

For example: the source of `OrderService` is unchanged, but the pointcut changes from `submit(String)` to all overloads `submit(..)`. If the cache only tracks changes in business source files, the reused class might still contain the old advice logic.

Changes that can invalidate the output:

- Modifying an advice body;
- Adding, removing, or narrowing a pointcut;
- Changing include/exclude or precedence;
- Changing weaver version or bytecode level;
- Changing dependencies affecting type resolution;
- Adding new overloads or classes;
- Changing module/classpath structure.

### 8.1. Testing Clean Builds and Incremental Builds

A small matrix:

| Action | Expectation |
| --- | --- |
| Edit advice, do not edit business class | Build produces output containing the new advice |
| Delete aspect | New output no longer has the removed aspect's behavior |
| Add overload | Pointcut matches the right overloads per policy |
| Change exclude configuration | Set of woven classes updates |
| Clean build vs. incremental with same inputs | Equivalent observable behavior |
| Change dependency/bytecode target | Toolchain resolves compatibly again |

There is no need to disable caching entirely; the **inputs and outputs of the weave step** must be properly declared, along with verification tests.

## 9. Avoiding Double Weaving and Mixed Outputs

If an already-woven class is fed back through the same tool a second time, it may:

- Contain duplicated advice logic;
- Have unintended nested interception chains;
- Increase bytecode size or overhead;
- Or be detected/rejected by the tool.

The specific outcome depends on the tool; **do not assume every weaver is idempotent**. The build design should have **one clear path producing woven output**, without allowing both original and woven classes to compete in the classpath/packaging.

Another mistake is mixing classes from old and new builds in the same directory. Ensure that output cleaning or completeness checks do not accidentally delete out-of-scope data while also preventing stale class files from entering the artifact.

## 10. Runtime Dependencies and Compatibility

Woven output may reference aspect code, helpers, or the AOP technology's runtime library. A dependency present on the **compile/weaving classpath** is not guaranteed to be on the **runtime classpath**.

Failure symptoms:

- Both build and weaving succeed;
- The JAR is created;
- When the JVM loads the class or executes the join point, `NoClassDefFoundError`, linkage errors, or configuration errors appear.

The check is to distinguish:

- **Compiler/weaver tools** needed only at build time;
- **Runtime support classes** potentially needed when running woven output;
- **Test helpers** needed only in tests;
- **Advice dependencies**, which may differ from the base class's direct dependencies.

Additionally, ensure the bytecode matches the target JVM level. If bytecode is emitted for a higher level than the deployment JVM, the application may fail during class loading even though the weaving step succeeded.

### 10.1. Modules and Class Loaders

JPMS defines `requires`, `exports`, and `opens` relationships, but does not perform weaving itself. Reflection restrictions, access/module permissions, class loaders, and bytecode transformations must be verified against the actual JVM/tool.

Two classes with the same name defined by two different loaders can be two distinct runtime types, so the set of woven classes and the set of running classes may differ from what the designer infers from file names.

## 11. Static Pointcuts, Dynamic Conditions, and Execution Coverage

A weaver can analyze signatures, packages, and types at build time. However, argument values, target instances, and execution context exist only at runtime. The tool may insert dynamic condition checks before advice runs.

```text
Build:   identifies matching method execution points
         -> inserts required logic into woven output

Runtime: method is called
         -> checks runtime condition (if any)
         -> advice runs if true
```

Do not conclude "class is woven" means advice always runs on every call. A point might:

- Never be executed;
- Have a runtime condition evaluate to false;
- Belong to a join point kind not actually supported by the tool;
- Not be inside the deployed artifact;
- Or be selected by a static type different from what was expected.

**Matched scope, woven output, and effective advice invocation** are three separate things that must each be verified.

### 11.1. Inheritance and Overloads

If a class has `submit(String)` and `submit(String,int)`, a pointcut matching by general name may match both depending on syntax. Choose a narrow signature when the policy applies to only one overload.

With subclasses, compiler-generated bridge methods, or generic erasure, names/types visible in source may differ from the set of methods at the bytecode level. Use the tool's diagnostics and test on real execution paths rather than concluding from a single wildcard expression.

## 12. Post-Weaving QA: Contract Preservation

A weaver may generate valid bytecode while the advice still breaks the program. For observation-only aspects, verify:

- **Return:** return values and `void`/`null`/primitives are not erroneously altered.
- **Throw:** original business errors reach the caller; logging/cleanup does not accidentally mask errors.
- **Count:** proceeds once if there is no retry; does not duplicate side effects.
- **Order:** before/after/around, precedence, and finally are correct.
- **Scope:** intended points are covered, out-of-scope points are not affected.
- **Concurrency:** per-invocation advice data is not stored in unsafe shared state.
- **Async:** a method returning a future does not mean the future has completed.
- **Security:** paths requiring permission checks are not bypassed simply because a class was not woven.

These are **product quality** requirements, not merely AOP syntax checks.

## 13. Pipeline Test Matrix

| Scenario | What Must Be Proven |
| --- | --- |
| Clean build with valid aspect | Produces correct woven output |
| Build missing required aspect | Verification step fails clearly |
| Packaging after weave | Artifact contains expected bytecode |
| Final artifact at runtime | Advice is invoked at matching points |
| Non-matching method | Advice does not run |
| Similar overloads | Matches accurately according to policy |
| Normal return | Does not change result if observation-only |
| Exception thrown | Does not swallow/mask the error |
| Two aspects both apply | Correct ordering |
| Source unchanged, aspect changed | Correct cache invalidation |
| Unintended double weaving | Detects or prevents misconfiguration |
| Missing runtime dependency | Smoke test catches the failure |
| Toolchain/JDK change | Bytecode compatibility checked |
| Class outside weaving scope | Not claimed to have been intercepted |
| Transaction or retry | Does not produce repeated out-of-contract side effects |

## 14. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Thinking having an aspect file is enough | No woven bytecode produced | Invoke the proper compiler/weaver |
| Treating build success as advice success | Unknown whether advice actually runs | Test on the final artifact |
| Packaging original classes instead of woven ones | Runs without policies | Constrain input/output paths |
| Pre-weaving unit tests replacing integration tests | Advice goes untested | Add woven integration tests |
| Cache not tracking aspects/config | Stale behavior after edits | Declare full task inputs |
| Unintentionally re-weaving output | May cause duplicate advice | Control a single source of woven output |
| Forgetting advice runtime libraries | Class loading/linkage errors | Audit runtime dependencies |
| Broad name-based pointcut | Accidentally matches overloads/internals | Filter signatures and scope |
| Ignoring aspect ordering | Broken timing/retry/transaction behavior | Verify precedence |
| Equating CTW with proxies | Misunderstands bypass paths | Distinguish technologies and join points |
| Testing only happy paths | Masked exceptions go unnoticed | Test throw, finally, and retry |
| Using CTW for security policy without coverage measurement | Access paths may be missed | Check mandatory points and bypass paths |

## 15. Project Adoption Checklist

1. Identify the **join point** kinds to intercept and verify tool support.
2. Place **aspects, pointcuts, and advice** in the official input set of the CTW task.
3. Pin compiler/weaver versions, target JVM, and critical dependencies.
4. Explicitly state the **scope of woven classes**, include/exclude rules, and precedence.
5. Declare build dependencies so woven output is a prerequisite for testing/packaging.
6. Do not mix original and woven classes inside the artifact.
7. Ensure aspect/config changes cause incremental builds to update output.
8. Run positive/negative, normal/throw, ordering, and side-effect tests.
9. Run smoke tests on the exact JAR/image intended for deployment.
10. Verify runtime libraries required by the woven bytecode.
11. Record artifact identifiers and build configuration for reproducibility/diagnosis.
12. Have a deployment/rollback path ready if new advice causes failures.

## 16. Self-Check Exercises

**Exercise 1.** A weaver runs at 10:00 in CI, and a method matching the pointcut runs at 10:30. When do weaving and advice occur?

**Answer:** Weaving occurs at build time at 10:00; advice executes at 10:30 when the join point occurs and conditions are satisfied.

**Exercise 2.** The compiler produces `classes-original`, the weaver produces `classes-woven`, but packaging takes the original version. Why is no advice seen?

**Answer:** The deployed artifact does not contain the woven output. The packaging task must be bound to take woven classes and the final artifact must be tested.

**Exercise 3.** Business code stays the same and the pointcut is broadened; incremental build keeps the old output. What is the cause?

**Answer:** The weaving step may be missing aspect/config definitions in the input set used for cache invalidation. Dependencies must be properly declared.

**Exercise 4.** The unit test suite on the base class passes before weaving. Can we assert that advice does not alter exceptions?

**Answer:** No. Testing must run on the woven output, including return paths, thrown errors, and points outside the pointcut.

**Exercise 5.** Why is a method call join point inside `OrderService` code not synonymous with a method execution join point in `PaymentService`?

**Answer:** The two points are at different locations and operation types. The weaver must process the code containing the desired point kind; the method name alone is not enough.

**Exercise 6.** Why can `Timer(Retry(Operation))` yield a different result from `Retry(Timer(Operation))`?

**Answer:** With Timer on the outside, it can measure the whole retry chain; with Timer inside, it can measure each attempt. Actual aspect ordering must be verified.

**Exercise 7.** A class is woven, yet advice has not run. Is the build necessarily wrong?

**Answer:** Not necessarily. The join point may not have been executed or a runtime condition may not have been met. Test the proper call path before concluding.

**Exercise 8.** Does CTW guarantee automatically intercepting every direct field write?

**Answer:** No. That capability depends on the field-set join point model, the scope of processed code, and the actual weaver tool.

## 17. Key Takeaways

- **Compile-time weaving** combines aspects when producing bytecode; **advice executes when a join point occurs at runtime**.
- Inputs include **base code, aspects, pointcuts/advice, type information, dependencies, compiler/weaver, and configuration**.
- Output is **woven classes/artifacts**, without necessarily modifying Java source.
- **Compile-time** differs from **post-compile/binary**, **load-time**, and **runtime proxies**; each mechanism has its own inputs, outputs, and scope.
- The pipeline must guarantee that **the exact woven output is tested, packaged, and deployed**.
- Cache/incremental builds must depend on aspects/config, not only base code; avoid double weaving and missing runtime dependencies.
- Never assume AOP works properly just because the build is green: verify **defined -> selected -> woven -> executed**, including positive/negative tests and business contract preservation.
