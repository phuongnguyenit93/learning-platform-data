# AspectJ as a Concrete Example of a Weaving-Based AOP Model

## 1. Goal: Seeing AOP Work Through Bytecode

**Aspect-Oriented Programming (AOP)** is a way of organizing programs to modularize *cross-cutting concerns* such as timing observation, tracing, auditing, or technical policies applied consistently across multiple execution points. The core idea is to describe **where to intervene** and **what behavior to execute** without scattering the same code snippet across every business method.

**AspectJ** provides a concrete example of this model through the **weaving** mechanism: combining aspect code with program code at matching join points. As a result, an internal call or a selected method execution can be intercepted directly in bytecode, without depending on the caller holding a specific wrapper object.

This lesson uses AspectJ to understand **AOP from basic to advanced**. Concepts such as *join point*, *pointcut*, *advice*, *aspect*, and *composition* are general AOP knowledge; the syntax `aspect`, `execution(...)`, `call(...)`, `declare precedence`, and the `ajc` tool are how AspectJ implements them.

After this lesson, you will be able to:

1. Explain what weaving is and distinguish it from calling through a proxy/decorator.
2. Read pointcuts, advice, and the execution lifecycle of an AspectJ-style aspect.
3. Compile a Java 17+ example along with a `.aj` file, and verify output changes before/after weaving.
4. Distinguish compile-time, post-compile, and load-time weaving; recognize when a join point is matched or missed.
5. Design accurate pointcuts, choose aspect ordering, preserve exceptions/returns, and test weaving.
6. Understand limitations around class loaders, concurrency, async callbacks, overhead, and permissions when applying AOP.

## 2. Conceptual Model of AOP

### 2.1. Basic Terminology

| Concept | Role | Example |
| --- | --- | --- |
| **Concern** | A concern to be executed | Measuring the duration of a processing operation |
| **Cross-cutting concern** | A concern spanning multiple modules | Tracing across multiple services |
| **Join point** | A meaningful point during execution | Method execution, method call, constructor execution |
| **Pointcut** | An expression selecting join points | `execution(* demo..*(..))` |
| **Advice** | Code running before/after/around a join point | Counting invocations, logging errors |
| **Aspect** | A module containing pointcuts, advice, and related constructs | `LatencyAspect` |
| **Weaver** | The component combining advice with matching join points | Compiler/bytecode weaver |
| **Target / advised code** | Original code being affected | `GreetingService.greet()` |
| **Inter-type declaration** | Adding members or type relationships via AspectJ's mechanism | Adding a method to a class via an aspect |

**A join point is a meaningful event/location in the execution model**, whereas **a pointcut is a condition describing a set of join points**. Do not confuse a pointcut with a specific method call; a pointcut can match very many points across many classes.

**Advice** can observe or alter behavior: `around` advice can even prevent the original logic from running, re-execute it, or change its return value. Therefore, AOP requires serious contract design and equivalent testing, especially for operations with side effects.

### 2.2. Model of Change with Weaving

~~~text
Business source code   Aspect source code        Weaving tool
       |                      |                       |
       +----------------------+---------------------->|
                                                      |
                                              Woven bytecode
                                                      |
                                                      v
                      JVM runs method containing advice execution point
~~~

When a method is woven, a regular Java call to that method can trigger advice without the caller having to invoke it through a `Proxy` object. This is an important difference compared to some interception mechanisms based entirely on wrappers.

**Weaving should not be understood as a JVM system arbitrarily modifying any already-running class.** AspectJ processes bytecode at compile time, post-compile time, or when a class is defined by an eligible class loader. Load-time weaving occurs before the target class is defined; it does not mean arbitrarily modifying every class already loaded.

## 3. Weaving, Proxy, and Decorator: Similarities and Differences

| Aspect | Proxy/decorator at call boundaries | AspectJ-style weaving |
| --- | --- | --- |
| Mechanism of intervention | Caller must go through an appropriate wrapper/proxy | Bytecode at the join point is combined with advice |
| Scope | Usually based on interfaces, objects, or registration boundaries | Can select many kinds of join points in the AspectJ model |
| Self-invocation | Direct calls inside the target usually do not pass through the wrapper | `execution(...)` woven into the method can apply to self-calls as well |
| Method call vs. method execution | Usually leans toward calls through a proxy | Has two distinct join point kinds: `call(...)` and `execution(...)` |
| Constructor / field | Wrappers usually cannot intercept directly | AspectJ has corresponding designators, depending on capability and weaving scope |
| Integration | Touches build/class loader less | Requires compiler/weaver and appropriate build/load configuration |
| Transparency | Wrapper is easily visible when creating objects | Business source may not show that advice will run |

For example, `service.internal()` calls `this.process()` on the target itself: an external proxy may not observe `process()`, whereas an **AspectJ execution join point** woven directly into `process()` can still run advice when that method is executed.

With a **call pointcut**, the code containing the *call site* must be woven; weaving only the target method definition without weaving the caller class may fail to catch the desired `call` location. This is an important distinction when deciding the deployment scope of an aspect.

The choice between proxy and weaving is not just about "which is more powerful"; one must evaluate join point scope, control over target code, overhead, transparency, class loaders, and testability.

## 4. Three Weaving Times

### 4.1. Compile-Time Weaving (CTW)

**Compile-time weaving** combines Java code and aspects right at compilation using `ajc`. Business source code and aspects (or compiled aspects) participate together in the build step. The output consists of woven `.class` files.

~~~text
.java + .aj --ajc--> woven .class --JVM--> advice + business logic
~~~

Characteristics:

- Easy to reproduce in a build pipeline; weaving results can be inspected right at build time.
- Can handle aspect constructs that need to be visible at compile time, such as a program referencing a member added by an inter-type declaration.
- Requires controlling compiler configuration, Java version, artifacts containing aspects, and participating source classes.
- If a class is not in the appropriate build input set, it may not be woven as expected.

### 4.2. Post-Compile / Binary Weaving

With **post-compile weaving**, the application is compiled into `.class` files or a JAR first, and then another `ajc` step applies aspects onto **existing bytecode**.

~~~text
.java --javac--> .class/JAR --ajc -inpath + aspect--> woven .class/JAR
~~~

This is suitable when you do not want to replace the compiler for the entire source tree, or need to intercept a library whose artifact you are permitted to process. However, you must ensure sufficient classpath/aspectpath, `-inpath` scope, and avoid feeding the output itself back as input for a subsequent weave pass. Attention must be paid to licensing and bytecode compatibility for third-party artifacts.

**Distinction:** CTW compiles source and then weaves; post-compile takes already-compiled bytecode and weaves. Both produce modified bytecode before the JVM normally loads the target class.

### 4.3. Load-Time Weaving (LTW)

With **load-time weaving**, the weaver intervenes when the class loader is about to define a class on the JVM. The common approach is to use the Java agent `aspectjweaver.jar` along with aspect/scope declarations in `META-INF/aop.xml`.

~~~text
JVM startup -javaagent:aspectjweaver.jar
               |
               v
     class loader reads original .class
               |
               v
       weaver applies matching aspect
               |
               v
        JVM defines woven class
~~~

Some limitations:

- The weaver must know about the aspects early enough **before the target class is defined**; classes loaded earlier may be skipped.
- Under the LTW model, a class loader can only weave classes that it directly defines; delegation to a parent loader can alter the scope.
- Class loaders, module boundaries, classpath, artifacts containing aspects, and `aop.xml` all affect availability.
- LTW introduces the need to control JVM startup/agent flags and test the runtime environment, not just the build.
- If a class needs to know about a member added by an aspect at compile time for code referencing that member, modifying bytecode only at LTW may not be sufficient; appropriate compilation ordering must be arranged.

AspectJ describes these three main stages in its development documentation. Do not use "runtime weaving" to imply that AspectJ by default modifies classes that have already been defined and are already running without a dedicated reload/instrumentation mechanism.

## 5. Core Syntax: Aspect, Pointcut, Advice

An AspectJ-style source aspect uses the `aspect` keyword and can contain pointcut and advice declarations. Example illustrating the syntax:

~~~java
// Suppose OrderService has public Receipt place(Order).
// This is an illustrative snippet in a .aj file, NOT standalone compilable.
public aspect OrderObservation {
    pointcut placing():
        execution(* OrderService.place(..));

    before(): placing() {
        System.out.println("starting order placement");
    }

    after() returning: placing() {
        System.out.println("method returned normally");
    }

    after() throwing(Throwable problem): placing() {
        System.out.println("method threw " + problem.getClass().getSimpleName());
    }
}
~~~

Components:

- `execution(* OrderService.place(..))` selects a **method execution** matching any return type and any parameter list.
- `before()` runs before the join point.
- `after() returning` runs only when the join point finishes normally.
- `after() throwing(...)` runs only when the join point terminates with a matching exception.
- `after()` without returning/throwing qualifiers is a finally-like advice, running when the join point exits along either path.

The example above illustrates the structure. When measuring timing or ensuring cleanup, **around advice with `try/finally`** usually helps attach clear start/end markers within a single policy. With `after returning`, the return value can be bound for observation if the pointcut/advice is declared appropriately.

### 5.1. Common Designators

| Designator | Selects by | Notes |
| --- | --- | --- |
| `execution(SignaturePattern)` | Method execution | Weaves the code of the selected method |
| `call(SignaturePattern)` | Method call site | Weaves the *caller code* containing the call |
| `within(TypePattern)` | Code location within a type | Adds a lexical filter |
| `withincode(SignaturePattern)` | Join point inside the body of a matching method/constructor | Lexical filtering by the code enclosing the join point |
| `this(TypeOrId)` | The `this` object at the join point | At some join points may differ from `target` |
| `target(TypeOrId)` | The target object being invoked | Requires understanding the actual instance |
| `args(TypeOrId, ..)` | Arguments and optional value binding | Does not equate to capturing an entire object graph |
| `@annotation(AnnotationTypeOrVar)` | Annotation associated with the join point | Applies only where the annotation is retained and matches per rules |
| `cflow(Pointcut)` | Join point in the control flow of a pointcut | Has dynamic cost/semantics; must be measured |
| `if(BooleanExpression)` | Dynamic condition | Avoid putting heavy business logic into pointcut checks |

Example of a combined pointcut:

~~~java
// Suppose package demo.billing exists.
// Syntax illustration, not a standalone program.
pointcut measuredCalls():
    execution(public * demo.billing..*(..))
    && !within(demo.billing.observability..*);
~~~

Logical operators `&&`, `||`, `!` can combine selection conditions. Base pointcuts on the **contract of the operation**, rather than scanning an overly broad method name and then adding countless exceptions. With `@annotation`, the meaning and retention of the annotation must also be verified; do not assume every annotation appears at runtime in the same way.

### 5.2. How `execution` Differs from `call` in Self-Calls

Suppose:

~~~java
class Processor {
    void first() {
        second();
    }
    void second() {
        // business logic
    }
}
~~~

The Java snippet is illustrative only. If `execution(void Processor.second())` is woven into the `second` method, the advice runs when `second` executes, even when invoked via `this.second()` inside `first`. If `call(void Processor.second())` is used, the call site in `first` must be woven. A call site in an unwoven class may not receive this advice.

Understanding these two distinct join points prevents false conclusions like "weaving catches every call everywhere" or "self-calls always bypass like a proxy."

## 6. Complete Java 17+ Example: Adding Advice Without Modifying Business Code

This example uses **compile-time weaving** to show the same Java code producing different output when an aspect file is included. All three files are in the same directory and in the default package so the compilation commands remain short and self-contained.

### 6.1. Business Code: `Greeter.java`

~~~java
public class Greeter {
    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("empty name");
        }
        System.out.println("domain: greet");
        return "Hello " + name;
    }
}
~~~

The method cares only about its contract: rejecting blank names and returning a valid greeting. It **does not call the aspect** and contains no tracing.

### 6.2. Calling Program: `Demo.java`

~~~java
public class Demo {
    public static void main(String[] args) {
        Greeter greeter = new Greeter();
        System.out.println("main: " + greeter.greet("An"));

        try {
            greeter.greet("   ");
        } catch (IllegalArgumentException e) {
            System.out.println("main: rejected " + e.getMessage());
        }
    }
}
~~~

### 6.3. Aspect: `CallTrace.aj`

~~~java
public aspect CallTrace {
    pointcut greeting(String name):
        execution(String Greeter.greet(String))
        && args(name);

    String around(String name): greeting(name) {
        System.out.println("trace: before");
        try {
            String result = proceed(name);
            System.out.println("trace: after");
            return result;
        } catch (RuntimeException failure) {
            System.out.println("trace: error");
            throw failure;
        }
    }
}
~~~

Explanation:

- `pointcut greeting(String name)` names a set of join points and **binds** the argument `name` via `args(name)`.
- `execution(String Greeter.greet(String))` selects the method execution of `greet`, with return type `String` and one `String` parameter.
- `around` receives the bound value and runs before and after the original logic; `proceed(name)` continues to the inner join point/advice chain with that argument.
- When the method throws `IllegalArgumentException`, `catch (RuntimeException)` logs and then **rethrows the same exception**, without turning the error into a default value.
- If the advice adds a second `proceed()` call or modifies `name` on its own, it will alter business semantics. The example intentionally calls it exactly once.
- Only the advice is added via weaving; `Greeter.java` and `Demo.java` have no direct dependency on the name `CallTrace`.

### 6.4. Running Plain Java Before Weaving

Place `Greeter.java` and `Demo.java` in the current directory and run:

~~~bash
javac --release 17 Greeter.java Demo.java
java Demo
~~~

**Stdout without the aspect:**

~~~text
domain: greet
main: Hello An
main: rejected empty name
~~~

This serves as verification that the business code stands independently, and running `java` with unwoven classes does not automatically activate a `.aj` file merely sitting on disk.

### 6.5. Compiling/Weaving with `ajc`

Prepare two artifacts of the same AspectJ version:

- `aspectjtools.jar`: contains the compiler/weaver `org.aspectj.tools.ajc.Main`.
- `aspectjrt.jar`: the runtime library that woven classes may require at execution time.

Use an AspectJ release that supports Java 17 and the JDK being used. The example below places both JARs in the `lib` directory with names shortened to `aspectjtools.jar` and `aspectjrt.jar`. Create a `woven` directory and run on **Windows PowerShell**:

~~~powershell
New-Item -ItemType Directory -Force woven | Out-Null
java -cp "lib\aspectjtools.jar" org.aspectj.tools.ajc.Main -17 -classpath "lib\aspectjrt.jar" -d woven Greeter.java Demo.java CallTrace.aj
java -cp "woven;lib\aspectjrt.jar" Demo
~~~

On macOS/Linux, the runtime classpath uses `:` as the separator:

~~~bash
mkdir -p woven
java -cp "lib/aspectjtools.jar" org.aspectj.tools.ajc.Main -17 -classpath "lib/aspectjrt.jar" -d woven Greeter.java Demo.java CallTrace.aj
java -cp "woven:lib/aspectjrt.jar" Demo
~~~

**Stdout after weaving:**

~~~text
trace: before
domain: greet
trace: after
main: Hello An
trace: before
trace: error
main: rejected empty name
~~~

There is no call to `CallTrace` in `Demo`. The output difference comes from the bytecode of the `Greeter.greet` method woven by `ajc`: each method execution matching the pointcut triggers the advice. The successful call goes through `before -> proceed -> after`; the invalid call goes through `before -> proceed -> exception -> error`, and then the caller catches the original exception.

**Watch out for classpath order:** the `woven` output must be placed ahead of any directories/JARs containing the unwoven version of `Greeter.class` on the classpath. If the JVM loads the original class from the current directory first, you might think weaving "didn't work" even though compilation succeeded. The examples use an explicit classpath containing only `woven` and the runtime.

## 7. Analyzing Exactly What Happens in the Example

### 7.1. A Join Point Is Not a Proxy Object

`new Greeter()` creates a regular Java object. Aspect advice is not registered via `new Wrapper(greeter)`, and `Demo` calls no reflection/proxy API. The weaver inserts the advice into the bytecode corresponding to method execution.

This explains why valid calls to a woven method can be observed regardless of whether the caller directly constructs the object or calls internally. Do not infer that the bytecode of every dependency is woven: the scope of classes fed into the build or loaded via a weaving loader still decides.

### 7.2. Success and Error Paths

- When `greet("An")` runs, the advice prints `trace: before`.
- `proceed(name)` lets the original logic run: prints `domain: greet` and returns `Hello An`.
- The advice prints `trace: after` and returns that exact value.
- `Demo` prints the result.
- With `greet("   ")`, the advice prints `trace: before`, and the original logic throws `IllegalArgumentException` before printing the domain line.
- The advice prints `trace: error` and rethrows the error; `Demo` catches it and prints `main: rejected empty name`.

For production advice, ensure that errors from an emitter/tracing call do not accidentally change the business outcome if telemetry is only responsible for observation. The example deliberately uses `System.out.println` for illustration; real logging must handle overload and data privacy.

### 7.3. Why Does `proceed` Need a Contract?

`around` advice can:

- Not call `proceed`, for example due to a cache hit, permission denial, or circuit breaker.
- Call it once (simple observation).
- Call it multiple times (retry if the operation is retryable and idempotent).
- Alter arguments or the result (only when the contract permits).

These capabilities are **powers**, not default recommendations. Using AspectJ does not grant permission to arbitrarily swallow exceptions, bypass business validation, alter monetary amounts, reverse side effects, or fabricate fake successes.

## 8. Annotation-Style Aspects and Code-Style Aspects

AspectJ supports **code style** via `.aj` files (such as `CallTrace.aj`) and **annotation style** via Java classes annotated with `@Aspect`, `@Pointcut`, `@Before`, and `@Around`. Both styles can participate in weaving if configured properly.

Brief annotation-style example:

~~~java
// Illustrates the AspectJ API: requires the aspectjrt dependency and weaving configuration.
// This is NOT a standalone file runnable with javac alone.
import org.aspectj.lang.annotation.Aspect;
import org.aspectj.lang.annotation.Before;

@Aspect
public class BasicTrace {
    @Before("execution(* Greeter.greet(..))")
    public void beforeGreeting() {
        System.out.println("trace: entering greet");
    }
}
~~~

**Writing a class with `@Aspect` does not cause weaving to happen automatically when merely running `javac` and then `java`.** An appropriate compiler/weaver or LTW is still required. This is the difference between **describing advice** and **activating interception**.

Code-style `.aj` provides AspectJ language syntax directly and can express additional constructs such as inter-type declarations. Annotation style is useful when you want to declare aspects using regular Java syntax, though syntax capabilities are not completely identical; check specific features in the tool documentation.

## 9. Post-Compile Weaving: When Java Code Is Already Compiled

If you want to keep the Java compilation step using `javac`, you can compile the app first and then use `ajc` to weave the existing bytecode.

Assuming `Greeter.java`, `Demo.java`, and `CallTrace.aj` as in the example, with `lib/aspectjtools.jar` and `lib/aspectjrt.jar` of the same version. Sample commands on Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force plain, woven | Out-Null
javac --release 17 -d plain Greeter.java Demo.java
java -cp "lib\aspectjtools.jar" org.aspectj.tools.ajc.Main -17 -classpath "lib\aspectjrt.jar" -inpath plain -d woven CallTrace.aj
java -cp "woven;lib\aspectjrt.jar" Demo
~~~

`-inpath plain` is where `ajc` receives **input bytecode** to weave. `CallTrace.aj` is still AspectJ source that needs to be compiled in this step. In real projects, you must distinguish source path, classpath, aspectpath, inpath, and output so you do not inadvertently double-weave or miss classes.

To be certain of the result, compare behavior against the `plain` build, enable join point reporting during compilation, and package only the `woven` artifact when running woven code. When both original and woven classes exist on the classpath, class-loading order can invalidate tests.

## 10. Load-Time Weaving: Configuration and Limitations

When weaving is needed at the time classes are defined, `aspectjweaver.jar` can be used as a Java agent. This is **an alternative to CTW**, and there is no need to combine both on the same classes just to make a demo work.

Minimal `META-INF/aop.xml` example:

~~~xml
<aspectj>
  <aspects>
    <aspect name="CallTrace"/>
  </aspects>
  <weaver options="-showWeaveInfo">
    <include within="Greeter"/>
  </weaver>
</aspectj>
~~~

This is an illustrative configuration for an aspect that has already been **compiled and placed on the classpath**. The `META-INF/aop.xml` file must also appear properly on the classpath for LTW to read it. `<include within="Greeter"/>` restricts which classes are woven; in projects with packages, choose an appropriate package/class pattern instead of leaving the default scope overly broad.

A startup command takes the form:

~~~powershell
java -javaagent:lib\aspectjweaver.jar -cp "classes;lib\aspectjrt.jar;aspects" Demo
~~~

Here `classes` contains the original classes, `aspects` contains the compiled aspect and `META-INF/aop.xml`, and `lib` contains compatible AspectJ JARs. The command alone does not create those directories: all components must be built and packaged properly beforehand. **Do not reuse CTW-woven output in this LTW example** if the goal is to verify pure LTW.

LTW considerations to know:

1. The JVM must be started with the agent as appropriate, before the classes to be woven are defined.
2. The scope of woven types is affected by class loader delegation and include/exclude filters.
3. Aspects must be present to the loader/weaver at the required stage, and artifact versions must be compatible.
4. Some application environments use multiple class loaders, modules, instrumentation, or other bytecode transformers; ordering and compatibility must be verified separately.
5. Enabling LTW across all dependencies without restriction can increase startup overhead and match unintended join points.
6. "The agent started" does not prove every pointcut matched; you must check weave info and test actual behavior.

When deploying, consult the AspectJ development documentation matching your version, especially requirements for the JDK, class loaders, and packaging model. **The CTW demo in section 6 is the main self-contained example**; the LTW configuration in this section illustrates the mechanism and must be adapted for a specific system.

## 11. Going Deeper: Binding, Context, and Advice Kinds

### 11.1. Binding Arguments and Retrieving Metadata

In the example, `args(name)` binds the method argument to the advice parameter for use in `proceed(name)`. AspectJ also provides join point metadata, such as `thisJoinPointStaticPart`, which is useful for obtaining static signatures for logs/metrics.

Illustration:

~~~java
// Snippet inside code-style advice, not a standalone program:
String signature = thisJoinPointStaticPart.getSignature().toShortString();
~~~

Do not automatically push `name`, `args`, or `toString()` of entire objects into telemetry. Advice may sit at a spot that sees sensitive data, so allowlists, size limits, and trusted contexts are necessary. Reading the static signature is usually enough to generate an operation label; full stack traces and deep reflection can be expensive.

### 11.2. Before/After Advice and Error Cases

| Advice | Timing | Guidance |
| --- | --- | --- |
| `before` | Before the join point | Check preconditions, mark start |
| `after returning` | Only upon normal return | Record success outcome per contract |
| `after throwing` | When terminating with a matching exception | Record error count, do not swallow errors |
| `after` | Upon exit regardless of normal/error path | Cleanup/summary |
| `around` | Wraps the join point | Measure duration, control `proceed`/retry/fallback when allowed |

If a method returns a `Future` or `CompletionStage` immediately, `after returning` on method execution observes only the **handle**, not necessarily the final result of the computation. Measuring an asynchronous operation requires instrumentation at the proper completion/callback boundary, with once-only completion logic that preserves cancellation/error semantics.

### 11.3. Aspect Instance Scope/Lifecycle

In AOP in general, aspect instances can follow shared, per-object, or per-control-flow policies. AspectJ provides mechanisms such as `perthis`, `pertarget`, `percflow`, and `pertypewithin` in appropriate contexts. Do not assume each method invocation gets a fresh aspect object.

Shared field state in a singleton aspect must be thread-safe; principals, start times, and request-local context should not be stored in shared fields when multiple threads are present. `ThreadLocal` also does not automatically propagate to another executor and must be restored/cleared on time to prevent data leaks between requests.

## 12. Inter-Type Declarations: An Advanced Weaving Capability

Beyond advice, AspectJ has **inter-type declarations (ITD)** allowing members or type relationships to be introduced into selected classes. Code-style illustration:

~~~java
// Suppose class Account exists.
// Illustrative .aj snippet; requires class Account and ajc to compile.
public aspect AccountTag {
    public String Account.describe() {
        return "account";
    }
}
~~~

After the aspect is combined by the compiler/weaver under appropriate conditions, the target class can gain behavior not originally declared in `Account`'s source code. This is a very clear example that weaving can **affect type structure**, not just intercept method calls.

However, ITDs increase implicit coupling: readers of the original class may not see the added member, the IDE/compile pipeline must understand the aspect source, and binary compatibility or member name collisions must be tested. If Java code needs to call `account.describe()` at compile time, the compiler must see that member introduction at the right step; letting LTW run too late will not make regular `javac` accept a member that does not yet exist.

Do not use ITDs merely for "convenient helper addition"; consider whether an interface, adapter, or method in the domain model itself expresses the contract more clearly.

## 13. Ordering Multiple Aspects: Composition and Precedence

A single join point can match multiple aspects, such as tracing, metrics, and access control. Advice ordering strongly affects semantics:

~~~text
Metrics -> Authorization -> Domain
         deny: metrics sees denial

Authorization -> Metrics -> Domain
         deny: inner metrics does not run
~~~

If caching is placed **outside** an authorization check aspect and returns on a cache hit, calls may bypass authorization. If retry sits outside a transaction, each attempt can get its own transaction; if retry sits inside a transaction, multiple attempts may inappropriately share transaction state.

AspectJ provides a way to describe precedence between aspects. Syntax example:

~~~java
// Example declaration in a .aj aspect.
// Aspects in the example must exist; this snippet is not standalone.
declare precedence: SecurityAspect, MonitoringAspect, *;
~~~

This declaration expresses giving priority to `SecurityAspect` before `MonitoringAspect` and the remaining aspects; **the order around a join point** must be checked according to the before/after/around semantics of each advice. For a higher-precedence aspect, the entry portion of advice may run earlier, while exit behavior may occur in reverse order. Do not reason purely by looking at aspect names; write integration tests demonstrating the execution chain.

If multiple pointcuts overlap unexpectedly, an operation may be logged twice or retried across multiple layers. Define an explicit ordering policy, avoid relying on accidental load order, and keep pointcuts sufficiently narrow.

## 14. Performance and Reliability of Weaving

Weaving adds bytecode at selected locations. Therefore overhead depends on the **number of join points actually intercepted**, advice contents, class-loading dynamics, and telemetry work; one cannot claim weaving automatically has zero overhead.

Common pitfalls:

- **Overly broad pointcuts:** unconstrained `execution(* *(..))` can match unrelated methods, or even telemetry code, creating recursion. Restrict by package, type, annotation, or method contract.
- **Heavy advice:** serializing all arguments, logging stack traces on every call, synchronous network queries on hot paths.
- **Overlapping aspects:** the same call emits multiple events, creates two transactions, or causes unintended retries.
- **Non-thread-safe state:** a singleton aspect stores `startNanos`/principal in a shared mutable field.
- **Hiding exceptions:** the original call throws an error, but advice returns a fake success fallback, altering the business contract.
- **Wrong classpath:** running unwoven classes or putting two versions of the same class name on the classpath; results differ from the verified build.
- **Wrong loader/LTW scope:** class was already loaded earlier, resides in a parent loader, or fails to match filters.
- **Uncontrolled re-weaving:** the pipeline feeds already-woven classes as input, causing unwanted structures or conflicting messages.
- **Unmonitored weaving failures:** deployment still runs, but observation/protection depending on advice stops working.

An observation aspect should have log-reduction mechanisms (sampling/quota), measure overhead, exclude its own infrastructure packages when needed, and avoid collecting sensitive data via default reflection.

## 15. How to Confirm an Aspect Has Been Woven

Do not conclude success just because running `ajc` reported no errors. A sound verification process:

1. **Read the selected pointcut:** does the signature match return type, visibility, static/instance, package, and parameter count?
2. **Enable weaver info:** use `-showWeaveInfo` at build time or `-showWeaveInfo` in weaver options for LTW.
3. **Run a control comparison before and after weaving:** identical business code, output with/without advice in the right places.
4. **Test all paths:** success, exception, self-call, overloads, subclass methods, async completion, and cache hits if policies apply.
5. **Check the runtime classpath:** right woven classes, right runtime version, and right class loader.
6. **Check boundaries:** unwoven target method, unwoven caller with `call`, classes loaded before the agent, or APIs outside the pattern.
7. **Focus on the observable contract:** return values, error types, side-effect counts, proceed counts, and transaction state must be right.
8. **Monitor build/deployment:** weaving output should be clear enough to detect when JDK upgrades, package renames, or dependency updates stop a pointcut from matching.

Options usable in an appropriate environment:

~~~bash
# Example options added to the ajc command in section 6:
# -showWeaveInfo: shows woven join points.
# -Xlint: adds related configuration/weaving warnings.
~~~

This is an option annotation, not a standalone runnable command. Verify exact syntax/version from `ajc -help` and the documentation of the AspectJ version in use.

### 15.1. Behavior-Oriented Test Suite

| Scenario | What Must Be Proven |
| --- | --- |
| Valid method with CTW | Advice runs exactly once, result unchanged |
| Method throws exception | Advice records error, caller receives original exception |
| Method outside pointcut | Not intercepted |
| Overloaded methods | Pattern selects only the intended overload to observe |
| Self-call | Woven `execution` of the method still runs |
| Unwoven caller + `call` | Do not falsely assume the call site was intercepted |
| Two advice on same join point | Order/precedence matches contract |
| LTW missing aspect/aop.xml | Test detects when classes are not woven |
| Different classloader | Weaving scope verified per loader topology |
| Async returning a handle | Do not report "business success" before actual completion |
| Retry or cache hit | No duplicate side effects or policy bypass |
| High load | Overhead, memory, and telemetry loss measured and bounded |

## 16. Common Misconceptions

**"Just adding an aspect file makes it run automatically at runtime."** False. Proper compilation/weaving is required; annotations or `.aj` files only express policy, not replace the integration step.

**"Weaving is a transparent proxy."** Mechanistically false. Weaving modifies bytecode at join points, whereas proxies typically intercept only calls passing through a delegate object.

**"`call` and `execution` are the same."** False. Call join points sit at the call site; execution sits in the method body. This affects which classes need weaving and how self-invocation behaves.

**"LTW replaces all running classes."** False. LTW works when classes are defined within the class loader/weaver scope; already-loaded classes may not be affected.

**"Advice is technical, so it is allowed to alter business results."** False. Around advice can alter behavior but should only do so if the public contract permits. Even logging must not leak information or raise new errors that mask the original error.

**"Broad pointcuts guarantee nothing is missed."** Not necessarily. Overly broad pointcuts risk recursion, overhead, wrong domain interception, and poor maintainability. Proper coverage is a testing requirement, not a matter of maximizing join point count.

**"Once the method returns, the operation is finished."** With async APIs, only a handle is returned; physical and logical completion may arrive later.

**"Compiler success means weaving definitely matched correctly."** Insufficient. A mismatched pattern or wrong classpath can cause the program to run without advice; weaver reports and control tests are needed.

## 17. Weaving-Based AOP Architecture Checklist

Before introducing an aspect into a project, document:

1. **Policy:** which concern is being modularized? Is the advice contract allowed to block, retry, mutate, or fall back?
2. **Join point:** `execution` or `call`, constructor/field, or another kind? Why was that kind chosen?
3. **Pointcut scope:** which packages, classes, methods, annotations, and exclusions are selected? Could new methods or overloads match by mistake?
4. **Weaving stage:** CTW, binary weaving, or LTW? Which inputs/outputs and which loader is responsible?
5. **Dependencies:** are compiler/weaver/runtime versions compatible with the JDK and each other?
6. **Advice contract:** how many times does `proceed` run; how are exceptions, returns, side effects, and async completion preserved?
7. **State/thread-safety:** is the aspect instance shared, where is per-invocation state stored, and how is context restored across threads?
8. **Composition:** what is the ordering among multiple aspects, and could a cache hit bypass authorization or cause double retry?
9. **Observability and security:** which logs/metrics are permitted, and how are overhead and sensitive data controlled?
10. **Validation:** have before/after weaving comparisons, showWeaveInfo, self-call/exception/async tests, and startup/classpath checks been performed?

### References

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/index.html) — AOP terminology, pointcuts, advice, join points, and language features.
- [AspectJ Development Guide: ajc](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html) — compilation, inpath, warnings, and weaver options.
- [AspectJ Development Guide: Load-Time Weaving](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html) — CTW, binary weaving, LTW, agent, class loaders, and configuration.

**Key takeaway:** AspectJ clearly illustrates weaving-based AOP because the concept of "selecting join points and combining advice" manifests directly as executable bytecode, not merely wrapping an object. Mastering **join point kinds, weaving times, woven class scope, advice ordering, and business contracts** is the foundation for using AOP safely, effectively, and verifiably.
