# Checking Whether Code or a Module Is Within Weaving Scope

## 1. Goal and Real-World Scenario

In **Aspect-Oriented Programming (AOP)**, you can write a correct pointcut and still have the advice fail to run. For instance, an aspect selects `execution(void demo..*.run())`, while the application has two methods `demo.core.Core.run()` and `demo.extra.Extra.run()`. The pointcut matches the signature of **both**; however, if the weaver only processes `Core.class` bytecode, calls to `Extra.run()` will have no advice.

This is a common failure after:
- Moving a class to another package or build module.
- Extracting source code into a separately compiled JAR or dependency.
- Changing compile-time/binary/load-time weaving configuration.
- Packaging the application such that plain and woven classes with identical names coexist.
- Changing classloaders or using the module path.
- Configuring the aspect only in a test/build profile without including it in the actual runtime artifact.

After this lesson, you will know how to distinguish **pointcut matching** from **woven bytecode**, inspect compiler/weaver inputs, understand how AspectJ discovers aspects, how the runtime selects classes, and how to prove a join point was actually instrumented. The lesson includes a runnable Java 17 example covering three cases: weaving only `Core`, additionally weaving `Extra`, and using load-time weaving restricted to the `Core` package.

The scope covers general basic and advanced AOP concepts, using AspectJ as the example for bytecode weaving; it does not assume every AOP mechanism shares the same join point set or features.

## 2. Four Questions to Answer Before Editing a Pointcut

A diagnostic path:

```text
Is the aspect discovered and enabled?
   |
Are the target classes/JARs in the weaving input/scope?
   |
Has the bytecode been transformed and is the JVM loading the right version?
   |
Does the runtime join point satisfy the pointcut and runtime conditions?
   |
Advice runs
```

Each question checks an independent component:

| Layer | Function | Required Evidence |
|---|---|---|
| **Aspect discovery** | Compiler/weaver locates aspects and declarations | Compiled aspects, source inputs, aspect path, agent configuration |
| **Weaving scope** | Determines which bytecode can be transformed | Source list, `-inpath`, LTW include/exclude |
| **Class loading** | Program loads the exact transformed classes | Actual running artifact, classpath/module path, classloader, class loading log |
| **Pointcut / runtime matching** | Join point and call conditions satisfy rules | Weave-info and a test call that actually triggers the advice |

**Classpath is not synonymous with weaving input.** Having a JAR in the dependency list only proves the compiler can find types to resolve references; it does not prove every class inside that JAR is woven. Similarly, running with `aspectjrt` does not prove a load-time weaving agent is active.

If enabling verbose logging still shows no events, do not immediately broaden the selector to a wider wildcard. An overly broad pointcut like `execution(* *(..))` can instrument hot helpers, log sensitive data, or mistakenly apply transactions/retries.

## 3. Practical Weaving Modes Used in Practice

### Compile-Time Weaving (CTW)

The AspectJ compiler `ajc` takes Java sources and aspect sources, producing bytecode with advice at selected join points:

```text
Core.java + ScopeTrace.aj --ajc--> woven Core.class
Extra.java --javac--> unwoven Extra.class
```

If `Extra.java` is not processed by `ajc`, an `execution` advice on the body of `Extra.run()` will not magically appear just because the pointcut matches syntactically.

### Post-Compile / Binary Weaving

A class/JAR is compiled by a Java compiler and then passed to AspectJ:

```text
Extra.java --javac--> out-extra/Extra.class
out-extra --ajc -inpath + -aspectpath--> out-extra-woven/Extra.class
```

Distinguish `-inpath` (**targets to be woven**) from `-aspectpath` (**location of compiled aspects**). `-classpath` supplies dependencies needed for type resolution.

### Load-Time Weaving (LTW)

The weaver intervenes when the JVM loads classes. It requires an appropriate agent/loading mechanism, visible compiled aspects, include/exclude configuration, and classes not already loaded before the agent has a chance to transform them.

```text
plain class --classloader + weaving agent + config--> loaded transformed class
```

With AspectJ, `aspectjweaver` and `META-INF/aop.xml` are typically used to initialize LTW. **`aspectjrt` alone does not enable LTW.** Classloader/module boundaries can cause a config to work in one component and not another.

## 4. Checking Scope According to Join Point Kind

Two interception points to distinguish:

```text
Caller method -- call join point --> Target.run()
                                      |
                                      +-- execution join point at Target.run() body
```

- `execution(void demo.core.Core.run())` selects method execution. For advice to run, **Core bytecode containing the execution** must be woven or transformed at load time.
- `call(void demo.core.Core.run())` selects the call site inside the **caller**. You must weave the bytecode where the call site exists, not necessarily just `Core`.
- A `this.inner()` call within the same object still enters a woven execution, whereas many **proxy interception** mechanisms only intercept calls passing through the proxy, so self-calls can bypass the proxy.

This explains why "which module must be woven?" has no single answer until you know whether you need `call`, `execution`, or proxy invocation.

## 5. Experimental Example: Source Layout

Four files:

```text
src/
├── demo/
│   ├── App.java
│   ├── core/Core.java
│   └── extra/Extra.java
└── ScopeTrace.aj
```

**src/demo/core/Core.java:**

```java
package demo.core;
public final class Core {
    public void run() {
        System.out.println("core-body");
    }
}
```

**src/demo/extra/Extra.java:**

```java
package demo.extra;
public final class Extra {
    public void run() {
        System.out.println("extra-body");
    }
}
```

**src/demo/App.java:**

```java
package demo;
import demo.core.Core;
import demo.extra.Extra;
public final class App {
    public static void main(String[] args) {
        new Core().run();
        new Extra().run();
    }
}
```

**src/ScopeTrace.aj:**

```java
public aspect ScopeTrace {
    pointcut selected(): execution(void demo..*.run());

    before(): selected() {
        System.out.println("weave:" +
                thisJoinPointStaticPart.getSignature()
                        .getDeclaringType().getSimpleName());
    }
}
```

The pointcut `execution(void demo..*.run())` is broad enough to match both `Core.run()` and `Extra.run()`. It remains unchanged across test runs. `ScopeTrace.aj` uses AspectJ code-style syntax and must be compiled by a suitable compiler such as `ajc`, not plain Java source for `javac`.

When the advice runs, it prints `weave:Core` or `weave:Extra` before the body line. Without advice, the body still prints `core-body` or `extra-body`. Thus, the output separates "did the method run?" from "did the advice run?".

## 6. Preparing Java 17 and AspectJ

The examples were tested with **AspectJ 1.9.24** and `ajc -17`. You need a JDK supporting Java 17, Maven, or a way to supply the corresponding JARs.

```bash
mvn -B dependency:get -Dartifact=org.aspectj:aspectjtools:1.9.24 -Dtransitive=false
mvn -B dependency:get -Dartifact=org.aspectj:aspectjrt:1.9.24 -Dtransitive=false
mvn -B dependency:get -Dartifact=org.aspectj:aspectjweaver:1.9.24 -Dtransitive=false
```

The commands below use **Windows PowerShell**, executed from the directory containing `src`. JARs are referenced via the default Maven local repository; if your repository is configured elsewhere, adjust the paths accordingly.

```powershell
$repo = Join-Path $HOME ".m2/repository/org/aspectj"
$tools = Join-Path $repo "aspectjtools/1.9.24/aspectjtools-1.9.24.jar"
$rt = Join-Path $repo "aspectjrt/1.9.24/aspectjrt-1.9.24.jar"
$weaver = Join-Path $repo "aspectjweaver/1.9.24/aspectjweaver-1.9.24.jar"
```

On Linux/macOS, multiple classpath entries are separated by colons `:` instead of semicolons `;`.

## 7. Case A: Only the Core Module Is Woven

Compile `Extra` with `javac`, and compile `Core.java` and `ScopeTrace.aj` with `ajc`. Then compile `App` to invoke both:

```powershell
New-Item -ItemType Directory -Force out-extra,out-core-woven,out-app | Out-Null

javac --release 17 -d out-extra src/demo/extra/Extra.java

java -cp $tools org.aspectj.tools.ajc.Main -17 -showWeaveInfo -classpath $rt -d out-core-woven src/demo/core/Core.java src/ScopeTrace.aj

javac --release 17 -classpath "out-extra;out-core-woven" -d out-app src/demo/App.java

java -cp "out-app;out-core-woven;out-extra;$rt" demo.App
```

**Verified application output:**

```text
weave:Core
core-body
extra-body
```

Explanation:

1. `Core.run()` is woven, so `weave:Core` appears.
2. `Extra.run()` ran, proven by `extra-body`.
3. `weave:Extra` does not appear, even though the pointcut describes that method's signature.
4. Because `Extra` was compiled separately with `javac` and not supplied to `ajc` as target input, its execution bytecode remains plain.

With `-showWeaveInfo`, `ajc` reports that the `demo.core.Core.run()` execution join point received advice from `ScopeTrace`. Diagnostic messages may contain machine-specific file paths/line numbers and are separate from the fixed application stdout above.

This is **direct proof that pointcut scope and weaving scope are different**.

## 8. Case B: Extending Weaving Input to Extra

Keep `ScopeTrace.aj` and Core's woven bytecode unchanged. This time use `-inpath` to weave the already-compiled `Extra` class:

```powershell
New-Item -ItemType Directory -Force out-extra-woven | Out-Null

java -cp $tools org.aspectj.tools.ajc.Main -17 -showWeaveInfo -classpath "out-extra;out-core-woven;$rt" -inpath out-extra -aspectpath out-core-woven -d out-extra-woven

java -cp "out-app;out-core-woven;out-extra-woven;$rt" demo.App
```

**Verified output:**

```text
weave:Core
core-body
weave:Extra
extra-body
```

The result changes because:

- `-inpath out-extra` specifies the class bytecode to weave.
- `-aspectpath out-core-woven` lets the tool find the compiled `ScopeTrace` aspect.
- `-d out-extra-woven` produces a new transformed output.
- The run command uses `out-extra-woven` **instead of** `out-extra`, so the JVM loads the woven version of the class.

In Case B, `-showWeaveInfo` also reports that the `demo.extra.Extra.run()` join point received advice. Combining **build diagnostics** and **runtime events** is stronger verification than merely observing that the compiler returned exit code 0.

If binary weaving fails, do not continue running stale classes and treat that as the new result. In automated builds, fail immediately when `ajc` returns a non-zero exit code.

## 9. Distinguishing JAR/Classpath from Woven Artifacts

Another common cause: `out-extra-woven/Extra.class` exists, yet runtime loads the plain version from `out-extra` because two classes with the same binary name exist on the classpath.

Example:

```text
Intended:
  out-app;out-core-woven;out-extra-woven;aspectjrt

Risk:
  out-app;out-core-woven;out-extra;out-extra-woven;aspectjrt
```

With standard classloaders, class lookup is ordered and can pick the plain version first. Custom classloaders may also have their own parent/child delegation preferences. **Do not assume the JVM merges two class versions.**

Valuable checks:

- Print the exact command-line/startup classpath or module path in use.
- Inspect the final JAR contents to confirm no duplicate classes exist from shading/assembly.
- Observe class loading via appropriate JVM options, such as `-Xlog:class+load=info` on JVMs supporting Unified Logging.
- Inspect `Class.getProtectionDomain().getCodeSource()` in debug environments when class sources are populated; do not rely on it absolutely when loaders supply `null` sources.
- Distinguish a single type with the same binary name loaded by **two classloaders** into two distinct runtime definitions.

**Key takeaway:** a build producing a woven version does not mean deployment selects the woven version.

## 10. Case C: Load-Time Weaving with Include Scope

To observe the same phenomenon at load time, produce a **plain** `Core.class` and use the AspectJ weaver agent configured to include only package `demo.core`. `ScopeTrace.class` is taken from the compiled output in Case A.

**Create plain Core:**

```powershell
New-Item -ItemType Directory -Force out-core-plain,out-config/META-INF | Out-Null
javac --release 17 -d out-core-plain src/demo/core/Core.java
```

Save **out-config/META-INF/aop.xml**:

```xml
<aspectj>
    <aspects>
        <aspect name="ScopeTrace"/>
    </aspects>
    <weaver options="-showWeaveInfo">
        <include within="demo.core.*"/>
    </weaver>
</aspectj>
```

Here `<aspects>` declares the aspect; `<include within="demo.core.*"/>` restricts LTW scope to types in `demo.core`. This condition is separate from the `execution(void demo..*.run())` pointcut in the aspect source.

**Run with agent:**

```powershell
java "-javaagent:$weaver" -cp "out-config;out-app;out-core-plain;out-extra;out-core-woven;$rt" demo.App
```

Because `out-core-plain` is listed before `out-core-woven`, the JVM finds `Core` from the plain directory; the agent transforms it at load time. `out-core-woven` still supplies the **compiled aspect**. In real projects, package aspects separately so target class names do not accidentally collide.

**Verified application stdout:**

```text
weave:Core
core-body
extra-body
```

In LTW experiments on newer JVMs, additional weaver warnings/diagnostics may appear on stderr. `-showWeaveInfo` also reports successful weaving for `Core.run()`. Those messages depend on versions and environments and are not part of the three fixed stdout lines.

What is proved: the LTW agent is active, yet **Extra remains unwoven** because the `include` config restricts target types. Properly recognized aspects and pointcuts do not mean all classloaders/types are instrumented.

## 11. Debugging Load-Time Weaving Layer by Layer

When LTW does not run, follow this order:

1. **Agent**: Was the JVM actually launched with `-javaagent:path/to/aspectjweaver.jar`? The runtime JAR differs from the weaver JAR.
2. **Config**: Is `META-INF/aop.xml` on the resource path visible to the loader/weaver? Did fat JAR assembly, shading, or packaging drop the file?
3. **Aspect**: Is the aspect name exact, is the class compiled, and can required dependencies be loaded?
4. **Include/exclude**: Is the target class excluded by `within` filters? Weaver include patterns are not advice pointcuts.
5. **Classloader**: Which loader defines the target class? Does the agent operate on that loader?
6. **Timing**: Was the target class loaded before configuration/weaver took effect?
7. **Target class**: Did the loader actually load the class intended for instrumentation, or a duplicate from another artifact?
8. **Join point**: Once the class is in scope, does the pointcut match the method/annotation/args and dynamic conditions?
9. **Runtime path**: Is the method actually called? Are there overloads, callbacks, interface implementations, or different conditional branches?

Only when you have evidence that weaving inputs are right and the class loaded properly while advice still does not run should you modify the pointcut. Do not change the agent, pointcut, packaging, and API simultaneously, or you lose the ability to isolate the root cause.

## 12. Build Modules Differ from Java Modules (JPMS)

The word "module" can refer to:

- **Build/architectural module**: source set, subproject, JAR, package, library.
- **JPMS module**: a module defined with `module-info.java`, module path, exports/opens, and dependency graph.

For build modules, locate the output classes/JARs and check whether they belong to source inputs, `-inpath`, or LTW scope.

For JPMS, weaving can also be affected by module readability, runtime encapsulation, classloaders, and JVM/AspectJ compatibility. Do not blindly add a barrage of `--add-opens` options: identify which specific package actually needs opening and which mechanism requires it. A command that works on the classpath is not proof it will work identically when moved completely onto the module path.

Do not infer "module X depends on the aspect library" means "every class in module X is woven." Those are two completely different relationships.

## 13. Join Point Kind Determines Where Weaving Must Occur

Suppose `App.main` calls `Core.run`:

```text
App.class: bytecode containing the call instruction -> call join point
Core.class: bytecode containing the method body    -> execution join point
```

For `execution`, the weaving target is the code **containing the method body**. For `call`, the weaving target is the **caller's** code containing the call site. A common misconfiguration is weaving only the target while trying to intercept `call` in another caller module; or weaving only the caller while trying to apply `execution` to the target method.

With proxy interception, the proxy layer and the call path through the proxy are critical. Self-invocation inside an implementation may bypass the proxy. With AspectJ `execution` weaving, a self-call still enters the transformed method body. Do not conflate these mechanisms when writing scope tests.

## 14. Woven Yet No Events: Non-Scope Causes

Even when weave-info confirms a shadow/join point was instrumented, a concrete test case may still see no advice:

- The method was never called.
- A different overload or implementation was called than selected.
- `args`, `this`, `target`, or runtime pointcut conditions did not hold.
- The annotation is on the interface while the pointcut checks metadata on the implementation (or vice versa).
- The compiler generated generic bridge/synthetic methods and the matcher selected an unexpected signature.
- The advice filters events, samples, or drops data in the sink.
- The method returns a future early while the actual side effect happens in another task outside scope.

Distinguish **static match at a bytecode location** from **dynamic match on a concrete run**. Use a simple fixture with an `execution` pointcut free of runtime conditions to verify weaving scope, then test dynamic pointcuts and application logic.

## 15. Asynchronous Modules and Callbacks

A method in the core module might only submit work to a queue/executor while the real side effect occurs in another worker module:

```text
core.submit() -> returns future
                    |
                    +--> worker.execute() -> actual side effect
```

If you only weave the execution of `core.submit`, around advice on it typically finishes at the point **the future handle is returned**. It does not automatically intercept execution of `worker.execute` if the worker class is outside weaving scope.

When tracing/authorization/transactions are needed where effects actually happen:

- Identify the real method containing the side effect and the module/JAR owning it.
- Bring the right bytecode into scope if AOP policy requires it.
- Separate `submitted` and `completed` events, observing future completion independently.
- Propagate and restore trace/security context across executors when needed; do not assume `ThreadLocal` propagates across threads automatically.
- Test success, failure, and retry paths inside the worker.

This avoids a false sense of security: the API wrapper aspect still prints logs while the actual operation at the processing layer goes unmonitored.

## 16. Pre-Release Verification Checklist

- [ ] Know whether compile-time, binary, load-time weaving, or proxy interception is used.
- [ ] Distinguish pointcut scope from weaving input scope.
- [ ] List the exact classes/JARs/modules requiring instrumentation.
- [ ] Know which sources go to `ajc` and which classes go to `-inpath`.
- [ ] Compiled aspects are on the right `-aspectpath` or LTW config.
- [ ] Have `-showWeaveInfo` or appropriate diagnostics for expected join points.
- [ ] Runtime loads the woven classes, not plain duplicates with the same binary name.
- [ ] For LTW, verify `-javaagent`, `aop.xml`, include/exclude, and appropriate loaders.
- [ ] Have positive tests for classes that must be woven and negative tests for out-of-scope classes.
- [ ] Tests cover package moves, module/JAR splits, shading/packaging, and build profiles.
- [ ] Distinguish `call` and `execution` when deciding whether to weave caller or target.
- [ ] Check overloads, overrides, annotations, bridge methods, and runtime conditions if advice is missing.
- [ ] Check async tasks/consumers/callbacks if side effects run outside the initial module.
- [ ] Never log tokens/secrets in weave diagnostics or issue reports.

## 17. Concise Diagnostic Workflow

**Step 1:** Write a minimal test case calling the target method directly and confirm the body runs.

**Step 2:** Determine the join point kind and check whether the target lies on the caller, callee, or proxy boundary.

**Step 3:** Inspect the build command or agent configuration, listing concrete inputs and scope.

**Step 4:** Enable weave-info and verify whether the join point received advice in bytecode.

**Step 5:** Inspect the classes/JARs actually loaded by the JVM, classloaders, and duplicate classpath entries.

**Step 6:** Compare runtime events against expectations with full-sequence assertions, not just grepping for a random log line.

**Step 7:** If the class is woven yet events are missing, check static/dynamic pointcut conditions, overloads, annotations, and call paths.

**Step 8:** Add positive/negative tests to CI so future build or module changes cannot silently drop advice.

## 18. Summary

**A syntactically matching pointcut does not prove advice will run.** You need recognized aspects, targets inside weaving scope, transformed bytecode, and a runtime that actually loads the right class version. When debugging, separate **"not woven"** from **"pointcut mismatch"** and **"actual call path misses the join point"**.

The three Core/Extra cases prove the difference using the exact same pointcut: initially only `Core` is woven; adding `Extra` to `-inpath` enables advice on `Extra`; while LTW including only `Core` leaves `Extra` plain. Combining **weave-info + runtime behavior + artifact/classloader inspection** verifies precisely which modules are truly within weaving scope.
