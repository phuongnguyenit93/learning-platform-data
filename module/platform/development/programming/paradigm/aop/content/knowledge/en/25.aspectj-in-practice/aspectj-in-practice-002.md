# Code-Style and Annotation-Style Aspects in AspectJ

## 1. Overview and Objectives

**Aspect-Oriented Programming (AOP)** makes it possible to describe behaviors that cut across multiple modules—such as call observation, auditing, policy enforcement, and timing—using **aspects**, **pointcuts**, and **advice**. **AspectJ** extends Java's AOP expressiveness and provides a compiler/weaver to attach these behaviors at appropriate program locations.

A key insight when learning AspectJ is that **the same aspect can be expressed in two styles**:

1. **Code-style**: dedicated AspectJ language syntax using `aspect`, `pointcut`, `before`, `after`, `around`, and `declare`. Files usually carry the `.aj` extension and must be processed by a tool that understands AspectJ syntax.
2. **Annotation-style (@AspectJ)**: an aspect is a Java class annotated with `@Aspect`; interception points are declared with `@Pointcut`; advice is declared with `@Before`, `@AfterReturning`, `@AfterThrowing`, `@After`, and `@Around`. The Java compiler can compile matching annotated classes, but advice takes effect only when AspectJ **weaves** the bytecode.

This lesson focuses on **general AOP with AspectJ**, covering both foundational concepts and advanced mechanisms. After studying it, you will be able to:

- Map the elements of the two syntaxes accurately against each other.
- Understand `execution`, `call`, `args` binding, receiving return values, and distinguishing advice kinds.
- Run two versions of an aspect with the same join point/advice on Java 17.
- Explain why simply having `@Aspect` and running `javac` is not enough to activate advice.
- Choose the right weaving time: compile-time, binary/post-compile, and load-time.
- Recognize when code-style offers richer expressiveness for inter-type declarations, `declare`, and privileged aspects.
- Avoid pitfalls around signatures, parameter name binding, overloading, advice ordering, aspect scope, and concurrency.

**Remember from the start:** choosing code-style or annotation-style is a choice about **how source is declared**. It is independent of whether compile-time or load-time weaving is used and does not by itself determine which join points will be active.

## 2. The AOP Elements Being Expressed

| Term | Meaning | Example |
|---|---|---|
| **Join point** | An execution point/event that AspectJ can observe | Execution of `TaskService.perform` |
| **Pointcut** | A rule selecting join points and, if needed, binding context | `execution(String TaskService.perform(String))` |
| **Advice** | Behavior running at selected join points | Printing `enter` before the method |
| **Aspect** | Unit encapsulating pointcuts, advice, state, and related declarations | `NativeTrace` or `AnnotationTrace` |
| **Weaving** | Integrating advice behavior into target bytecode | `ajc` compiles and weaves `TaskService` |
| **Target** | Class/method executing business logic | `TaskService.perform` |
| **Static crosscutting** | Affecting type structure or reporting architectural errors | Inter-type method, `declare warning` |

A call after weaving can be visualized as:

```text
App.main()
  |
  +--> TaskService.perform("A-7")
         |-- before advice: enter:A-7
         |-- method body: return "done:A-7"
         |-- after returning advice: exit:done:A-7
       App prints result: done:A-7
```

An aspect is not just a "function-call wrapper." With bytecode weaving, AspectJ can recognize many kinds of join points, including execution, call, and several other operations within the scope controlled by the weaver. Do not assume every AOP tool supports all of these join point kinds.

## 3. Code-Style Syntax: The AspectJ Language

A `.aj` file can contain declarations such as:

```java
// This is AspectJ syntax, not plain Java for javac.
public aspect ExampleAspect {
    pointcut selected():
        execution(* demo.Service.execute(..));

    before(): selected() {
        System.out.println("before");
    }

    after() returning: selected() {
        System.out.println("success");
    }
}
```

Meaning of the parts:

- `public aspect ExampleAspect` declares an **aspect type**. By default, it follows a singleton instance model unless a different per-clause is specified.
- `pointcut selected(): ...;` names a rule. The `:` separates the formal part from the pointcut expression.
- `execution(* demo.Service.execute(..))` matches the execution of method `execute` on the specified type; `*` is any return type and `..` in the parameter list represents any number and types of parameters.
- `before(): selected() { ... }` runs before the join point.
- `after() returning: selected() { ... }` runs when the join point finishes normally. If an exception is thrown, `returning` advice is not the error-recording branch.
- To capture the return result, a binding variable can be declared in `returning(...)`.

This is a **Java language extension**, so `javac` cannot compile files containing `aspect` or specialized advice syntax. Use `ajc` to compile these sources and weave the necessary target classes.

## 4. Annotation-Style Syntax: Java Classes with AspectJ Metadata

A corresponding example:

```java
import org.aspectj.lang.annotation.Aspect;
import org.aspectj.lang.annotation.Before;
import org.aspectj.lang.annotation.Pointcut;

@Aspect
public class ExampleAnnotationAspect {
    @Pointcut("execution(* demo.Service.execute(..))")
    public void selected() {}

    @Before("selected()")
    public void beforeSelected() {
        System.out.println("before");
    }
}
```

Characteristics:

- `@Aspect` belongs to the `org.aspectj.lang.annotation` namespace and marks a Java class as an aspect for the AspectJ weaver to process.
- `@Pointcut` is declared on a Java method with an **empty body**. It serves as a pointcut name, not a business method that must be called to trigger advice.
- `@Before` accepts a pointcut expression in a string; `"selected()"` references the named pointcut.
- Other advice kinds are represented by their own annotations; the advice body is a Java method.
- This class can be compiled by `javac` if the AspectJ runtime API is on the classpath and the code does not use extended language syntax.
- **Compilation and weaving are two separate tasks**: compiling a class with annotations does not by itself modify target bytecode.

Both styles can produce identical semantics when processed properly by the weaver. Annotation-style is useful when you want to use standard Java editing tools and separate source compilation from weaving compiled classes.

## 5. Structural Comparison Between the Two Styles

| Task | Code-style | Annotation-style |
|---|---|---|
| Aspect | `public aspect X { }` | `@Aspect public class X { }` |
| Named pointcut | `pointcut work(): expression;` | `@Pointcut("expression") void work() {}` |
| Before join point | `before(): work() { }` | `@Before("work()") void before() { }` |
| After success | `after() returning: work() { }` | `@AfterReturning("work()") void after() { }` |
| After error | `after() throwing: work() { }` | `@AfterThrowing("work()") void afterError() { }` |
| After join point in general | `after(): work() { }` | `@After("work()") void after() { }` |
| Around | `T around(...): work(...) { return proceed(...); }` | `@Around("work(...)") Object around(ProceedingJoinPoint p) throws Throwable` |
| Current join point | `thisJoinPoint` | `JoinPoint` / `ProceedingJoinPoint` parameter |
| Binding arguments | Formals in `pointcut`/advice and `args(...)` | Java method formals in `@Pointcut`/advice |
| Adding inter-type methods | Direct declaration syntax supported | Cannot be written directly with the same syntax in plain Java; annotation mechanisms support some forms |
| Architectural rules | AspectJ `declare` constructs | Certain `@Declare...`, depending on kind and version |
| Compiling source | Requires a compiler understanding AspectJ syntax | Can be compiled with `javac` given proper dependencies |
| Activating advice | Weaving | **Still requires weaving** |

Do not treat the table as a "replace keywords with annotations" translation for every feature. Code-style has static capabilities that Java annotations cannot fully express, while annotation-style metadata configuration and formal binding have their own requirements.

## 6. Runnable Example: Same Operation, Two Ways of Writing

For a fair comparison, use the **exact same two business files** and compile **the two aspects into two separate output directories**. That way both aspects will not print logs at the same time and trick us into thinking one aspect ran twice.

Create the following files in the same working directory.

### TaskService.java

```java
public class TaskService {
    public String perform(String id) {
        return "done:" + id;
    }
}
```

`TaskService.perform("A-7")` returns the string `done:A-7` and logs nothing itself. No edits to the business code are needed to add advice.

### App.java

```java
public class App {
    public static void main(String[] args) {
        System.out.println(new TaskService().perform("A-7"));
    }
}
```

When running `App` with an unwoven `TaskService`, stdout is only:

```text
done:A-7
```

### NativeTrace.aj — Code-style

```java
public aspect NativeTrace {
    pointcut operation(String id):
        execution(String TaskService.perform(String)) && args(id);

    before(String id): operation(id) {
        System.out.println("enter:" + id);
    }

    after(String id) returning(String result): operation(id) {
        System.out.println("exit:" + result);
    }
}
```

Analysis:

1. `pointcut operation(String id)` has formal `id` of type `String`.
2. `execution(String TaskService.perform(String))` matches the exact execution of the method taking one `String` and returning `String`.
3. `args(id)` binds the runtime argument to the pointcut's formal.
4. `before(String id): operation(id)` receives the bound value and prints `enter:A-7`.
5. `after(String id) returning(String result): operation(id)` runs after the method succeeds; binds the return value to `result`.
6. The business code returns `done:A-7` to `App`, and then `App` prints the final line.

If the body throws an exception, `after returning` does not execute; to record errors, use `after throwing` or around advice per contract.

### AnnotationTrace.java — Annotation-style

```java
import org.aspectj.lang.annotation.AfterReturning;
import org.aspectj.lang.annotation.Aspect;
import org.aspectj.lang.annotation.Before;
import org.aspectj.lang.annotation.Pointcut;

@Aspect
public class AnnotationTrace {
    @Pointcut("execution(String TaskService.perform(String)) && args(id)")
    public void operation(String id) {}

    @Before("operation(id)")
    public void before(String id) {
        System.out.println("enter:" + id);
    }

    @AfterReturning(pointcut = "operation(id)", returning = "result")
    public void after(String id, String result) {
        System.out.println("exit:" + result);
    }
}
```

Corresponding structure:

- `@Pointcut("... && args(id)")` declares the interception point and the formal name to bind.
- `@Before("operation(id)")` selects the same set of execution join points.
- `@AfterReturning(pointcut = "operation(id)", returning = "result")` captures the return value into the method parameter named `result`.
- The advice method is syntactically a regular Java method, but for it to be invoked automatically at the join point, the **weaver** must recognize the annotations and process the target class.
- The name `result` in the annotation must match the formal name; missing parameter name metadata in some separate-compilation workflows can cause binding to fail.

This is a case where both styles have **the same observable semantics**.

## 7. Tool Setup and Running on Java 17

The examples above were tested with **AspectJ 1.9.24** using `-17`, and run on a JVM supporting Java 17 or newer. `aspectjtools` (containing the `ajc` compiler) and `aspectjrt` are required at the appropriate stages.

Both dependencies can be downloaded with Maven:

```bash
mvn -B dependency:get -Dartifact=org.aspectj:aspectjtools:1.9.24 -Dtransitive=false
mvn -B dependency:get -Dartifact=org.aspectj:aspectjrt:1.9.24 -Dtransitive=false
```

The commands are written to use the default local Maven repository. If your environment configuration uses a different repository, adjust the JAR paths accordingly.

### 7.1. Windows PowerShell: Compiling and Running Code-Style

```powershell
$repo = Join-Path $HOME ".m2/repository/org/aspectj"
$tools = Join-Path $repo "aspectjtools/1.9.24/aspectjtools-1.9.24.jar"
$rt = Join-Path $repo "aspectjrt/1.9.24/aspectjrt-1.9.24.jar"

New-Item -ItemType Directory -Force out-native | Out-Null
java -cp $tools org.aspectj.tools.ajc.Main -17 -classpath $rt -d out-native App.java TaskService.java NativeTrace.aj
java -cp "out-native;$rt" App
```

### 7.2. Windows PowerShell: Compiling and Running Annotation-Style

```powershell
New-Item -ItemType Directory -Force out-annotation | Out-Null
java -cp $tools org.aspectj.tools.ajc.Main -17 -classpath $rt -d out-annotation App.java TaskService.java AnnotationTrace.java
java -cp "out-annotation;$rt" App
```

**Verified stdout output of both approaches:**

```text
enter:A-7
exit:done:A-7
done:A-7
```

Options:

- `-17`: selects Java 17 language level for `ajc`.
- `-classpath $rt`: provides the AspectJ runtime API during compilation/weaving.
- `-d out-native` or `-d out-annotation`: keeps outputs separate so **two equivalent aspects are not woven on top of each other**.
- `java -cp "out-native;$rt" App`: runs the woven classes with the runtime API on the classpath.

On Linux/macOS, the classpath uses `:` instead of `;`. Bash example:

```bash
REPO="$HOME/.m2/repository/org/aspectj"
TOOLS="$REPO/aspectjtools/1.9.24/aspectjtools-1.9.24.jar"
RT="$REPO/aspectjrt/1.9.24/aspectjrt-1.9.24.jar"

mkdir -p out-native out-annotation
java -cp "$TOOLS" org.aspectj.tools.ajc.Main -17 -classpath "$RT" -d out-native App.java TaskService.java NativeTrace.aj
java -cp "out-native:$RT" App

java -cp "$TOOLS" org.aspectj.tools.ajc.Main -17 -classpath "$RT" -d out-annotation App.java TaskService.java AnnotationTrace.java
java -cp "out-annotation:$RT" App
```

The commands must be run in the directory containing the four source files, yet **each compilation passes only the three needed files**.

## 8. Compiling Annotations with javac Does Not Mean Woven

To see this difference, you can compile all three Java files with `javac` first, then run the application:

```powershell
New-Item -ItemType Directory -Force out-javac, out-woven | Out-Null
javac --release 17 -g -parameters -cp $rt -d out-javac App.java TaskService.java AnnotationTrace.java
java -cp "out-javac;$rt" App
```

Stdout is:

```text
done:A-7
```

Neither `enter` nor `exit` appears because the classes were only **Java-compiled**, not woven. Next, use `ajc` to weave the bytecode:

```powershell
java -cp $tools org.aspectj.tools.ajc.Main -17 -classpath "out-javac;$rt" -inpath out-javac -aspectpath out-javac -d out-woven
java -cp "out-woven;$rt" App
```

Result after weaving:

```text
enter:A-7
exit:done:A-7
done:A-7
```

In this workflow:

- `-inpath out-javac` specifies the input classes to weave.
- `-aspectpath out-javac` locates compiled aspects to apply.
- `-d out-woven` writes the result to a new directory, making it easy to distinguish original classes from woven classes.
- `-g -parameters` preserves metadata useful for binding pointcut/advice formal names. It has been verified that omitting this metadata in the demo workflow can cause binding errors during weaving.

Do not confuse `-aspectpath` with all application dependencies; necessary classpath entries must still be managed. In multi-module builds, target classes and aspects may reside in separate outputs.

## 9. Three Weaving Times and How They Relate to Syntax

| Mechanism | How It Works | Notes |
|---|---|---|
| **Compile-time weaving (CTW)** | `ajc` reads Java/AspectJ source, compiles, and weaves into classes | Must supply all target/aspect sources to the build |
| **Binary/post-compile weaving** | `ajc` reads already-compiled `.class`/JAR files, inserts advice, and outputs new classes | Avoid mixing woven with unwoven classes or double-weaving |
| **Load-time weaving (LTW)** | Weaver intervenes as the JVM loads classes | Requires agent/config/classloader; having only the runtime JAR is not enough |

`aspectjweaver` is the standard component for LTW; deployment typically uses `-javaagent` and an aspect configuration file, such as `META-INF/aop.xml`. This is a separate mechanism from `javac`/`ajc` compilation at build time.

Diagram:

```text
Code-style .aj + Java target --ajc--> woven classes --> JVM

Annotation .java + Java target --ajc--> woven classes --> JVM

Annotation .java --javac--> plain classes --ajc(binary weave)--> woven classes --> JVM

Java/Aspect classes --> classloader + AspectJ weaving agent --> loaded woven classes
```

**Both code-style and annotation-style can be processed through appropriate weaving.** Do not conclude that code-style mandates compile-time or annotation-style mandates load-time.

## 10. Pointcuts: Common Syntax, Join Point Semantics

Both styles share the **same pointcut expression model**. Typical designators:

| Designator | Selects By |
|---|---|
| `execution(...)` | Execution of a method matching signature |
| `call(...)` | Call site of a method; requires weaving caller bytecode |
| `args(x)` | Runtime parameters and value binding |
| `this(x)` | Context of `this` object per join point |
| `target(x)` | Target object per join point |
| `within(TypePattern)` | Lexical type scope |
| `withincode(Signature)` | Lexical code body enclosing the join point |
| `@annotation(a)` | Annotation associated with the join point, optionally bound |
| `cflow(p)` / `cflowbelow(p)` | Dynamic control-flow context per AspectJ semantics |

**`execution` differs from `call`**: advice on a method's execution does not mean advice at every call site. An unwoven caller class may lack `call` advice, while a woven target class can still have `execution` advice.

Across join point kinds, `this` and `target` may differ. Do not use them interchangeably when checking permissions or extracting principal/target. For pointcuts relying on annotations, you must know whether the annotation sits on an interface, implementation, overridden method, or class; do not infer that Java automatically inherits method annotations along every override branch.

`args(id)` in the example receives data so advice prints `enter:A-7`. Real arguments may be tokens or sensitive content; render only allowlisted fields and limit size before logging.

## 11. Binding Arguments, Results, and Errors

In code-style:

```java
// AspectJ snippet; depends on matching pointcut/workspace.
after(String id) returning(String value): operation(id) {
    System.out.println(value);
}
```

In annotation-style:

```java
// Snippet inside an @Aspect class with pointcut operation(String).
@org.aspectj.lang.annotation.AfterReturning(
    pointcut = "operation(id)", returning = "value")
public void onSuccess(String id, String value) {
    System.out.println(value);
}
```

Pay attention to the name `value` in `returning` and the advice parameter name. If the pointcut matches a `void` method, you cannot treat the return value as a nonexistent `String`. In some environments, argument names in annotations may require `argNames` or debug/parameter metadata. Test with the exact toolchain used, rather than relying on the IDE to guess accurately.

Exit paths:

- **Before:** runs prior to the join point.
- **After returning:** runs only upon normal completion; can receive the result.
- **After throwing:** runs when an exception is thrown; can receive a matching Throwable.
- **After:** executes after the join point with cleanup/finally semantics.
- **Around:** wraps the call, can invoke `proceed`, measure time, wrap, or alter the return value if the contract allows.

These distinctions are AOP semantics and do not change simply because code is written with `@AfterReturning` or `after() returning`.

## 12. Around Advice in Both Styles

Code-style uses the special `proceed` operation:

```java
// .aj snippet; standalone only if a woven TaskService is present.
public aspect AroundNative {
    pointcut selected(): execution(String TaskService.perform(String));

    String around(): selected() {
        long start = System.nanoTime();
        try {
            return proceed();
        } finally {
            System.out.println("elapsed_ns=" + (System.nanoTime() - start));
        }
    }
}
```

Annotation-style uses a `ProceedingJoinPoint` object:

```java
// Snippet as a method inside an @Aspect class.
@org.aspectj.lang.annotation.Around(
    "execution(String TaskService.perform(String))")
public Object around(org.aspectj.lang.ProceedingJoinPoint joinPoint)
        throws Throwable {
    long start = System.nanoTime();
    try {
        return joinPoint.proceed();
    } finally {
        System.out.println("elapsed_ns=" + (System.nanoTime() - start));
    }
}
```

**These snippets are supplementary illustrations** and are not part of the two programs tested in section 6. The `elapsed_ns` value varies from run to run, so there is no fixed stdout.

Rules:

1. If around advice does not call `proceed`, the target body may not run; this may be intentional behavior (permission denial, cache hit) but must have an explicit contract.
2. Some retry policies may call `proceed` multiple times when supported by the tool; this requires the operation to be safe to repeat and inputs to be replayable.
3. Return type and exceptions must match the join point; wrong types, swallowed errors, or uncontrolled wrapping can break business logic.
4. `finally` around a method returning a future only encloses the time to **create/return the handle**, not automatically the entire completion time.
5. Binding args and passing new args into `proceed(..)` follows AspectJ rules; do not mutate business data just for telemetry.

## 13. Advanced Constructs and Annotation-Style Limitations

Code-style can use **static crosscutting** constructs that Java cannot write directly with standard syntax.

Example declaring an inter-type method and an architectural warning:

```java
// .aj syntax snippet; requires the types below to exist in the build.
public aspect AddCapabilities {
    public String TaskService.auditCategory() {
        return "task";
    }

    declare warning:
        call(* java.lang.System.exit(..)):
        "Do not terminate an application from business code";
}
```

**Inter-type declarations (ITDs)** can add methods, fields, or constructors to target types when woven. `declare parents` alters supertype/interface relationships in supported declaration forms. `declare warning` and `declare error` enforce architectural constraints. `declare precedence` defines aspect ordering.

Annotation-style offers tools such as `@DeclareParents`, `@DeclareMixin`, `@DeclareWarning`, `@DeclareError`, and `@DeclarePrecedence`. **This does not mean all code-style syntax translates 1:1 into annotations**:

- Inside a Java class with `@Aspect`, you cannot directly write code-style syntax like `public String TaskService.auditCategory()`.
- Annotation-style lacks a full equivalent of `privileged aspect` declarations.
- Certain constructs such as `declare soft`, `declare parents extends`, or adding annotations have limitations depending on version/compiler; consult the documentation for the AspectJ release in use.
- All inter-type declarations still require permission to weave the target bytecode. Merely writing an annotation cannot modify any arbitrary class, especially already-loaded classes or library classes outside weaver scope.

Therefore, when **changing type structure** or expressing very specific static rules is required, code-style is often more direct. When only pointcuts/advice are needed, annotation-style is a clear and Java-toolchain-friendly way to express them.

## 14. Aspect Instances and State

Aspects follow the singleton model by default, yet AspectJ also supports instance models tied to objects or control flows, such as `perthis`, `pertarget`, `percflow`, and `pertypewithin`, subject to weaver constraints.

Code-style illustration:

```java
// AspectJ snippet requiring demo.Service to exist.
public aspect PerObjectTrace
    perthis(execution(* demo.Service.perform(..))) {
}
```

Annotation-style can specify some per-clauses via the `@Aspect` attribute:

```java
// Java annotation snippet depending on demo.Service.
@org.aspectj.lang.annotation.Aspect(
    "perthis(execution(* demo.Service.perform(..)))")
public class PerObjectTrace {
}
```

**Do not store request data in mutable fields of a singleton aspect** without scoping/synchronization mechanisms, because multiple threads can run advice concurrently. `percflow` relates to control flow; do not assume context automatically propagates to tasks submitted to another executor. For asynchronous contexts, explicit capture/install/restore policies are required.

A per-clause cannot create all aspect instances if the necessary target bytecode lies outside the scope the weaver is allowed to process.

## 15. Advice Ordering and Multi-Aspect Coordination

When multiple aspects match the same join point, ordering affects the outcome:

```text
Authorization -> Transaction -> Retry -> Business
```

Differs from:

```text
Retry -> Transaction -> Authorization -> Business
```

You must determine who runs first, who measures the duration of a logical operation, whether retry repeats the entire transaction, and how many audit events are emitted. AspectJ provides appropriate precedence declarations; code-style has `declare precedence`, and annotation-style has `@DeclarePrecedence` within supported scope.

**Do not guess ordering** based on file names, import order, or annotation placement. Establish explicit ordering when order matters, then verify with integration tests. If compiling both `NativeTrace` and `AnnotationTrace` into the same output and weaving both, a single call can emit duplicate log lines; that is not evidence that one style is naturally "called twice."

## 16. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| `@Aspect` present but logs do not run | Only compiled Java without weaving | Check `ajc`/agent step and woven classes |
| `ajc` reports missing formal binding | Missing parameter names/debug metadata when using `javac` first | Compile with `-g -parameters` or configure supported binding and test |
| `javac` errors on `aspect` | `.aj` file uses extended language syntax | Use `ajc` |
| Duplicate logs | Two aspects match or double weaving occurred | Separate outputs and check aspect configuration |
| Advice does not match | Wrong `execution`/`call`, type, or overload | Check join point and woven classes |
| Renaming method drops advice | Pointcut uses old exact name/signature | Review pointcut contract during refactoring |
| Method on interface misses annotation | Annotation placement differs between interface and implementation | Verify lookup/weaver semantics |
| Advice fails to log errors | Using `after returning` for exception path | Use `after throwing` per contract |
| Around causes return type error | `proceed`/return incompatible with signature | Preserve return and Throwable |
| LTW does not work | Runtime JAR present but agent/config missing | Configure weaving properly for deployment |
| Measured duration too short | Method only returns an incomplete future | Measure up to completion if that is the observation contract |
| Concurrency bug | Singleton aspect stores per-request state | Isolate state by scope or synchronize properly |

In particular, **string-based pointcut expressions** in annotation-style can still retain old names/signatures even after an IDE refactors a Java method. Code-style also requires testing match scope, though many specialized declarations are checked by `ajc` during the build. Neither style automatically guarantees the right join point set after every refactor.

## 17. How to Test That an Aspect Is Effective

At least three types of checks should be used:

1. **Compile/metadata check:** pointcut expression is valid, annotations are in the right place, output contains the expected aspect, and runtime/weaver versions are compatible.
2. **Weaving verification:** target code is passed to the right `-inpath`/source compile or transformed by LTW at load time; unwoven classes are not accidentally run from the classpath.
3. **Behavior test:** invoke via the application's real entry point, asserting exact `before`, success/error advice, side effects, and result.

For the demo, the positive test is that both versions print:

```text
enter:A-7
exit:done:A-7
done:A-7
```

The negative test is that unwoven Java classes print only:

```text
done:A-7
```

Advanced tests should cover:

- Method throws an exception: `after returning` does not run, `after throwing` handles the error path properly.
- Changing `perform(String)` to an overload or renaming it: does the pointcut miss or mis-intercept?
- Unwoven caller class when the pointcut uses `call`.
- Aspect on interface vs. implementation; overrides, generic bridge methods, synthetic methods, varargs.
- Multiple aspects on the same target: precedence and potential duplicate recording.
- Actors/context across multiple threads or early-returning futures: accurate observation timing.
- Build/deployment differing from local dev environment: Java/AspectJ version and agent/classloader compatibility.

**Having an aspect class in the JAR is not sufficient proof that advice ran.** At least one test must invoke the target method through a real execution path and verify the effect.

## 18. Choosing the Right Style

Choose **code-style** when:

- You want full use of AspectJ-specific syntax such as inter-type methods/fields and advanced `declare` constructs.
- The build already integrates `ajc` and the team prefers centralized crosscutting declarations in the AspectJ language.
- You need to directly describe type structure changes that Java annotations cannot express verbatim.

Choose **annotation-style** when:

- Most concerns are pointcuts and advice, along with supported `@Declare...` forms.
- You prefer writing ordinary Java classes/methods, using Java IDEs, unit test helpers, and passing source through `javac` before weaving if needed.
- The toolchain has a clearly defined and verified weaving step.

Whichever you choose:

- Pointcuts must align with **business boundaries** or reviewed contracts, avoiding overly broad wildcards.
- Do not log sensitive parameters, do not call `proceed` outside the contract, and do not retry unsafe side effects.
- Manage precedence, concurrency, and asynchronous observation lifecycles.
- Pin compiler/runtime/weaver versions and verify build reproducibility.
- Test the **selected join point set and actual runtime behavior** rather than just inspecting syntax.

## 19. Takeaways

**AspectJ's code-style and annotation-style syntaxes are two ways of expressing AOP**, not two independent models. `aspect`/`pointcut`/`before` in `.aj` correspond to `@Aspect`/`@Pointcut`/`@Before` in Java in many cases, and they can produce identical results when woven properly. Distinguish **declaration syntax, weaving time, static crosscutting capabilities, and metadata binding**. A Java class containing `@Aspect` is only the description; for advice to run, you must ensure the target has been woven.

### Technical References

- [AspectJ — An Annotation Based Development Style](https://eclipse.dev/aspectj/doc/latest/adk15notebook/ataspectj.html): annotation syntax, equivalence with code-style, and limitations.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): join points, pointcuts, advice, aspect instantiation, and static crosscutting.
- [AspectJ ajc compiler/weaver](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html): compiler options, binary weaving, `-inpath`, and `-aspectpath`.
