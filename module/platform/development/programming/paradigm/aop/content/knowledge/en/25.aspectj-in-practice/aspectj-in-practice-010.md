# Configuring Weaving Scope and Reading Weaver Messages in AspectJ

## 1. Overview

In Aspect-Oriented Programming (AOP), writing an `aspect` and a `pointcut` does not guarantee advice takes effect on the intended methods. AspectJ must also perform **weaving**: connecting advice to the join points supported by the engine. Weaving can occur when compiling source, processing compiled bytecode, or when the JVM loads classes.

For a symptom like "advice did not run," distinguish at least three things:

- **Was the class eligible for weaving?** Were the source, `.class` file, JAR, or class loader inside the region inspected by the weaver?
- **Did the aspect and pointcut match?** Was the aspect registered and did the pointcut select matching join points?
- **Did runtime execution pass through the join point?** Woven code may not take that branch, or dynamic pointcut conditions may evaluate false.

Weaver messages help answer the first two questions; behavioral testing answers the third. This lesson dives into configuring and diagnosing **AspectJ specifically and AOP generally**, independent of application frameworks.

~~~text
Java / AspectJ source or binary classes
                   |
                   v
           Weaver input scope
                   |
                   v
       Eligible classes / class loader
                   |
                   v
            Available aspects
                   |
                   v
         Pointcut and join points
                   |
                   v
          Advice woven into code
                   |
                   v
        Runtime execution occurs?
                   |
                   v
           Advice is executed
~~~

**Central principle:** "a class is on the classpath" differs from "the class is woven"; "woven" differs from "advice executed"; "advice executed" differs from "every call path needing protection is controlled."

## 2. Key Concepts

| Concept | Meaning |
| --- | --- |
| **Aspect** | Unit encapsulating pointcuts, advice, and cross-cutting logic |
| **Join point** | A selectable point for intervention, such as method call or execution |
| **Pointcut** | Rule selecting specific join points |
| **Advice** | Logic before, after, or around join points |
| **Weaver** | Tool attaching advice into the program |
| **CTW** | Compile-time weaving: weaving during source compilation |
| **Binary weaving** | Weaving already-compiled `.class` files or JARs |
| **LTW** | Load-time weaving: weaving as classes are loaded/defined |
| **Weaving scope** | Set of classes/types the weaver is allowed to process |
| **Aspect selection** | Set of aspects active for the weaver |
| **Weave info** | Diagnostic messages reporting weaving at classes/join points |
| **Lint** | Diagnostics for potentially wrong cross-cutting configurations |

Pointcut/advice example:

~~~aspectj
before(): execution(void example.WorkService.run()) {
    System.out.println("[advice] before");
}
~~~

This is an illustrative AspectJ syntax snippet, **not a standalone `.aj` file**. It states that advice should be placed at execution of `WorkService.run()` if that join point is supported by the weaver and the class is placed in the right scope. The code itself does not specify binary inputs, class loaders, or weaving time.

## 3. Compile-Time Weaving (CTW)

In CTW, the `ajc` compiler takes Java and AspectJ sources, compiles, and inserts advice into the output bytecode.

~~~text
.java + .aj --> ajc --> woven .class --> JVM
~~~

Example command:

~~~bash
ajc -d build/ctw -showWeaveInfo -Xlint:warning \
    example/Main.java example/WorkService.java example/TraceAspect.aj
~~~

Meaning:

- `-d build/ctw`: separate output location.
- Passed `.java` files are sources to compile/weave.
- `.aj` contains the aspect to compile.
- `-showWeaveInfo` displays join points affected by the weaver.
- `-Xlint:warning` reports suspicious conditions.

**Note:** `ajc` must be given the required sources; it does not automatically discover all sources in a project simply because classes exist in another directory tree. If a business class is visible only as a dependency, its body is not woven by default.

CTW fits when scope should be decided at **build time**, compiler logs archived in CI, and woven artifacts controlled. Downsides include needing to configure the build pipeline properly, especially with multi-module sources and third-party JARs.

## 4. Binary/Post-Compile Weaving: Three Easily Confused Paths

Already-compiled classes can still serve as weaver input. When using `ajc`, three path groups have distinct roles.

| Option | Primary Function | Must Not Be Mistaken For |
| --- | --- | --- |
| `-inpath <path>` | Path to `.class`/JAR files fed as **bytecode input for weaving** | Regular dependency only for type resolution |
| `-aspectpath <path>` | Path to compiled **binary aspects** applied to input | List of business classes to weave |
| `-classpath <path>` | Path to libraries/classes for **resolving dependencies and types** | Instruction to weave every class on the classpath |
| `-d <dir>` | Compiled/woven output | Input source to be overwritten |
| `-showWeaveInfo` | Weaving log | Log proving methods actually ran in requests |

~~~text
compiled app .class/JAR -----> -inpath ------+
                                             |
compiled binary aspect -----> -aspectpath ---+--> ajc --> woven artifact
                                             |
other dependencies ----------> -classpath ---+
~~~

Illustrative command:

~~~bash
ajc -inpath build/original \
    -aspectpath build/aspects \
    -classpath lib/dependencies.jar \
    -d build/woven \
    -showWeaveInfo -Xlint:warning
~~~

Adjust paths to match real artifacts. Create a separate output and never accidentally feed the output back into `-inpath` in a subsequent build: double-weaving can cause duplicate behavior and make it hard to tell which version the JVM loaded.

When using binary aspects, ensure compatible compiler/runtime versions and include any runtime dependencies needed by the aspect.

### 4.1. `call` vs. `execution` Changes Which Class Needs Weaving

~~~text
Caller.method()
    |
    +-- CALL join point --> Target.method()
                                |
                                +-- EXECUTION join point
~~~

Pointcut `call(* Target.method(..))` selects the site **on the caller side**; `execution(* Target.method(..))` selects execution **on the callee side**. If only Caller's bytecode is woven, `call` advice can be inserted at the caller site without weaving Target's body. For `execution` advice, Target's body must lie within the weaving scope per the technique used.

Therefore, asking "is class Target on the classpath?" is insufficient; you must identify **which class's bytecode contains the join point**.

## 5. Load-Time Weaving (LTW)

LTW attaches advice when the JVM loads/defines classes. AspectJ can use `aspectjweaver.jar` as a Java agent and one or more `META-INF/aop.xml` files visible on the corresponding loader's class search path.

~~~text
java -javaagent:aspectjweaver.jar
                |
                v
      Class loader sees aop.xml
                |
                v
       Weaver loads aspects
                |
                v
  Eligible types filtered by config
                |
                v
      Matched join points woven
~~~

Configuration example in `META-INF/aop.xml`:

~~~xml
<aspectj>
  <aspects>
    <aspect name="lab.aspects.TraceAspect"/>
  </aspects>
  <weaver options="-verbose -showWeaveInfo -debug">
    <include within="lab.app..*"/>
    <exclude within="lab.internal..*"/>
  </weaver>
</aspectj>
~~~

Reading each part:

1. `<aspect name="..."/>` registers a fully qualified aspect; it is **not** a command to auto-discover every aspect on the classpath.
2. `<weaver>` sets diagnostic options and the scope of **types/classes eligible for weaving**.
3. `<include within="lab.app..*"/>` allows only classes in `lab.app` and its subpackages to be considered.
4. `<exclude within="lab.internal..*"/>` excludes internal classes. With an already-narrow include as in the example, this exclude is illustrative/defensive.
5. `-verbose` prints lifecycle logs; `-showWeaveInfo` prints weaving info; LTW `-debug` shows classes considered, skipped, or excluded.

**This file serves LTW.** Placing it in a build folder does not automatically change the source scope compiled by CTW `ajc`. LTW also depends on the Java agent activating on time and the class loader actually seeing the XML/aspects.

### 5.1. Two Different Places for `include/exclude`

~~~xml
<aspectj>
  <aspects>
    <aspect name="lab.aspects.TraceAspect"/>
    <include within="lab.aspects..*"/>
  </aspects>
  <weaver options="-showWeaveInfo">
    <include within="lab.app..*"/>
    <exclude within="lab.app.generated..*"/>
  </weaver>
</aspectj>
~~~

| Placement | Filtered Target |
| --- | --- |
| `<aspects><include/exclude>` | **Declared aspects**, deciding which aspects are used |
| `<weaver><include/exclude>` | **Target classes/types**, deciding which classes are eligible for weaving |
| Pointcut in aspect code | **Join points**, deciding where advice applies |

A class eligible under `<weaver>` still may receive no advice if no pointcut matches. A declared aspect filtered out by `<aspects>` also does not participate in weaving.

When multiple `META-INF/aop.xml` files exist on the class search path, the weaver can merge their contents per AspectJ rules. Therefore read `using configuration` logs to know **which XML files the loader is actually using**, not just one file in the source tree.

### 5.2. Class Loaders and Timing

LTW happens at the class-loading boundary; a class already loaded by the JVM before the weaver is active is **not automatically** re-transformed retroactively. An application with multiple loaders can use multiple different configurations. The class-loader prefix in logs is a key clue for why module A was woven while module B was not.

## 6. Options for Reading Weaver Messages

| Option | When to Use | Right Way to Interpret |
| --- | --- | --- |
| `-verbose` | Need compilation/lifecycle info | Shows processing steps or aspect/config registration; does not guarantee join points received advice |
| `-showWeaveInfo` | Need to inspect actual weaving | Logs affected locations/classes; does not prove the method ran |
| `-debug` (LTW) | Classes skipped or excluded unclearly | Logs details of classes inspected by weaver; not `javac -g` |
| `-Xlint` / `-Xlint:warning` | Check signs of misconfiguration | Suspicious warnings; analyze by category |
| `-Xlint:error` | Strict CI policy | Promotes certain lint categories to errors |
| `-Xlintfile <file>` | Customize lint groups | Properties configuring severity per kind |
| `-log <file>` | Save compiler messages | Collects auditable build evidence |
| `ajc -version` | Environment diagnosis | Identifies actual compiler running |
| `ajc -help` | Verify options | Checks flags supported by the AspectJ release |

For LTW, two useful system properties:

~~~text
-Daj.weaving.verbose=true
-Dorg.aspectj.weaver.showWeaveInfo=true
~~~

These are **JVM options**, placed on the actual `java` command; they do not run standalone in a terminal.

Sample messages **illustrating structure, not exact output of any particular version**:

~~~text
[AppClassLoader@...] info AspectJ Weaver Version ...
[AppClassLoader@...] info using configuration .../META-INF/aop.xml
[AppClassLoader@...] info register aspect lab.aspects.TraceAspect
[AppClassLoader@...] weaveinfo ... WorkService.run() ...
[AppClassLoader@...] debug ... SkipService ... excluded/ignored ...
~~~

Read in order:

- **Loader**: is it the expected module's class loader?
- **Configuration**: is it the expected `aop.xml`?
- **Register aspect**: was the expected aspect recognized?
- **Weave information**: was advice attached to the target method?
- **Debug**: was the class excluded, unweaveable, or simply not loaded yet?
- **Warning/error**: pointcut, bytecode, dependency, scope, or version errors?

Never write tests asserting verbatim line counts or exact compiler log formatting from illustrations; log format, source lines, and order can change across versions.

## 7. `Xlint` and Unmatched Messages

A typical warning is `adviceDidNotMatch`, indicating advice found no matching join points among the classes known to the compiler/weaver. Causes may be:

- Signature mismatch: method name, package, return type, overload, annotation, or `call`/`execution`.
- Target source/bytecode absent from weaving input.
- Aspect written for another module not yet present in this compilation.
- Under LTW, relevant classes may only load later.

**Important difference:** CTW has a fixed input set at build time so it can warn when advice fails to match. LTW does not know all classes loaded later in advance; `adviceDidNotMatch` handling may differ, e.g., not promoted to a warning the same way as at compile time. Absence of warnings **does not mean** calls are protected.

Avoid silencing all warnings with `-Xlint:ignore` just to get a clean build output. Identify what category each warning belongs to and whether it signals missing weave coverage. When strict CI is desired, configure specific rules intentionally instead of turning every message into an uncategorized error.

## 8. Java 17 and AspectJ Example: Comparing CTW and LTW

A self-contained example suite with **three Java files** and **one aspect file**. We will run the same program while changing weaving scope:

- CTW: pass both services as source inputs, so both executions get advice.
- LTW: filter to allow only `lab.app..*`, so only `WorkService` gets advice.
- No weaving: only messages from the two method bodies appear.

Structure:

~~~text
lab/
  app/
    Main.java
    WorkService.java
  internal/
    SkipService.java
  aspects/
    TraceAspect.aj
~~~

### 8.1. `lab/app/Main.java`

~~~java
package lab.app;

import lab.internal.SkipService;

public class Main {
    public static void main(String[] args) {
        new WorkService().run();
        new SkipService().run();
    }
}
~~~

### 8.2. `lab/app/WorkService.java`

~~~java
package lab.app;

public class WorkService {
    public void run() {
        System.out.println("[target] work");
    }
}
~~~

### 8.3. `lab/internal/SkipService.java`

~~~java
package lab.internal;

public class SkipService {
    public void run() {
        System.out.println("[target] skip");
    }
}
~~~

### 8.4. `lab/aspects/TraceAspect.aj`

~~~aspectj
package lab.aspects;

public aspect TraceAspect {
    before():
        execution(void lab.app.WorkService.run())
        || execution(void lab.internal.SkipService.run()) {

        String name = thisJoinPointStaticPart
                .getSignature()
                .getDeclaringType()
                .getSimpleName();

        System.out.println("[advice] " + name + ".run");
    }
}
~~~

Requires `ajc` to compile `.aj`; do not use `javac TraceAspect.aj`. `thisJoinPointStaticPart` retrieves static metadata to identify the advised method.

### 8.5. Compile-Time Weaving: Result Has Both Advice

Point `ASPECTJ_HOME` to a distribution with compatible JARs, using an `ajc` suitable for JDK 17+.

~~~bash
mkdir -p build/ctw
ajc -d build/ctw \
    -classpath "$ASPECTJ_HOME/lib/aspectjrt.jar" \
    -showWeaveInfo -Xlint:warning \
    lab/app/Main.java \
    lab/app/WorkService.java \
    lab/internal/SkipService.java \
    lab/aspects/TraceAspect.aj

java -cp "build/ctw:$ASPECTJ_HOME/lib/aspectjrt.jar" lab.app.Main
~~~

**Program stdout** (excluding `ajc` logs):

~~~text
[advice] WorkService.run
[target] work
[advice] SkipService.run
[target] skip
~~~

Explanation: both `lab.app.WorkService` and `lab.internal.SkipService` are in `ajc` inputs. The pointcut selects both `run()` executions, so advice prints before each method body. `-showWeaveInfo` lets you verify both woven locations; do not predict exact compiler log formatting.

### 8.6. Load-Time Weaving: Only `WorkService` Has Advice

**Step 1:** Compile plain Java, creating **unwoven classes**:

~~~bash
mkdir -p build/ltw-classes build/ltw-aspects build/ltw-config/META-INF

javac -d build/ltw-classes \
    lab/app/Main.java \
    lab/app/WorkService.java \
    lab/internal/SkipService.java
~~~

**Step 2:** Compile the aspect separately into a binary (using Java classes only for type resolution):

~~~bash
ajc -d build/ltw-aspects \
    -classpath "build/ltw-classes:$ASPECTJ_HOME/lib/aspectjrt.jar" \
    lab/aspects/TraceAspect.aj
~~~

**Step 3:** Save the following content into `build/ltw-config/META-INF/aop.xml`:

~~~xml
<aspectj>
  <aspects>
    <aspect name="lab.aspects.TraceAspect"/>
  </aspects>
  <weaver options="-verbose -showWeaveInfo -debug">
    <include within="lab.app..*"/>
    <exclude within="lab.internal..*"/>
  </weaver>
</aspectj>
~~~

**Step 4:** Run with the agent and a classpath pointing only to the original Java classes, binary aspect, and config:

~~~bash
java -javaagent:"$ASPECTJ_HOME/lib/aspectjweaver.jar" \
    -cp "build/ltw-classes:build/ltw-aspects:build/ltw-config:$ASPECTJ_HOME/lib/aspectjrt.jar" \
    lab.app.Main
~~~

Ignoring LTW diagnostic lines, **program stdout** has the order:

~~~text
[advice] WorkService.run
[target] work
[target] skip
~~~

Why? `lab.app.WorkService` matches `<include>` so its `run()` execution is woven. `lab.internal.SkipService` is outside `<include>` and explicitly `<exclude>`d, so the method still runs while advice does not appear.

If you see four lines like CTW, you may have accidentally run already-woven classes from `build/ctw`, another config widened scope, or another class loader intervened. If no advice runs at all, check `-javaagent`, classpath, `META-INF/aop.xml`, aspect name, and logs.

**Unwoven control run:**

~~~bash
java -cp build/ltw-classes lab.app.Main
~~~

Stdout:

~~~text
[target] work
[target] skip
~~~

On **Windows**, use `;` as classpath separator instead of `:` and point `-javaagent` to the exact `aspectjweaver.jar` file; in PowerShell, put the entire `java` command on one line to avoid line-continuation issues.

### 8.7. Why Separate Outputs?

CTW output already contains advice; initial LTW output does not contain advice. If `build/ctw` accidentally lands on the classpath in the LTW scenario, the experiment no longer proves the agent wove the original classes. A reliable build explicitly tracks **input**, **output**, **`ajc` version**, **runtime JAR**, **XML config**, and **classpath**.

## 9. Reading Logs in Practice: Diagnostic Table

| Symptom | Possibilities to Check |
| --- | --- |
| No LTW logs at all | Agent not enabled, options not enabled, config not visible |
| Sees `using configuration` yet no registered aspect | Wrong aspect name, missing binary, filtered out by `<aspects>` |
| Sees `register aspect` yet no `weaveinfo` for expected class | Class not loaded yet, excluded, wrong pointcut, or missing bytecode input |
| Sees class `ignored/excluded` in debug | Inspect type pattern, class loader, and restrictions |
| Sees `weaveinfo` yet advice prints nothing | Method branch didn't run, runtime condition false, different class version ran |
| `adviceDidNotMatch` during CTW | Build input missing class or pointcut mismatch |
| LTW messages differ from CTW | Set of classes known upfront differs; check load timing |
| Only one overload has advice | Check signature/return/args in pointcut |
| Advice runs twice | Look for double weaving, multiple aspects, both `call`/`execution` matching |
| XML not read from packaged JAR | Verify `META-INF/aop.xml` sits properly on class loader path |
| JVM runs yet critical policy skipped | Positive/negative tests and entry paths, not just reading logs |

Never simply grep for `register aspect` and declare PASS: registering an aspect **does not prove** the necessary join points were woven. Likewise, a woven-class message **does not prove** runtime executed that branch.

## 10. Safe Scope Filtering and Performance

**Overly broad scope** can weave unrelated classes, slow down build/class loading, inflate bytecode size, and add runtime overhead. A logging aspect accidentally matching logging infrastructure itself can cause infinite recursion. **Overly narrow scope** can miss methods needing auditing, transactions, or access control.

A sound design approach:

1. Identify the list of operations needing intervention.
2. Pick `call` or `execution` appropriately.
3. Restrict weaveable classes via build inputs, `-inpath`, or LTW include/exclude.
4. Write specific pointcuts; never use a pattern matching the entire application just to make warnings disappear.
5. Enable diagnostics in build/test; measure overhead with realistic workloads.
6. Test **positive** (methods must get advice) and **negative** (methods must not get advice).
7. When using `cflow`, `args`, or dynamic conditions, additionally test runtime state.

Also note: a security aspect at a few join points **does not by itself protect every direct path to a resource**; transaction advice does not by itself supply a transaction manager/rollback for external side effects. Weaving evidence is part of architectural QA, not a substitute for business safety testing.

## 11. A Woven Class Might Still Not Execute Advice

There are several reasons:

- The method was not called in that test case.
- Another `around` advice short-circuited without calling `proceed()`.
- Pointcuts with `if()`, `args()`, or `cflow()` hold only under certain runtime contexts.
- Execution happened on a different class/loader than the inspected artifact.
- Actual work ran on an asynchronous worker; the initial method merely returned a `CompletionStage`/future.
- Advice logging was disabled or directed to a different sink.

Returning an asynchronous handle does not mean work finished. `-showWeaveInfo` does not report completion outcomes. Measuring an entire asynchronous operation requires hooking into proper completion signals, not merely method return.

## 12. Checklist When Configuring Production Systems

- [ ] Decided between **CTW, binary weaving, or LTW**?
- [ ] Target classes genuinely present in source input/`-inpath` or eligible class loader?
- [ ] `-aspectpath` contains binary aspects, not confused with target classes?
- [ ] `-classpath` provides required dependencies?
- [ ] Woven output separated from input with clean builds?
- [ ] For LTW, `-javaagent` enabled and `aop.xml` placed properly under `META-INF`?
- [ ] Aspects explicitly declared and registration logged?
- [ ] `<aspects>` filters the right aspects, and `<weaver>` filters the right classes?
- [ ] `include`/`exclude` use proper subpackage type patterns?
- [ ] Aligned `call`/`execution` with bytecode locations that can be woven?
- [ ] `-showWeaveInfo` confirms critical join points received advice?
- [ ] LTW `-debug` explains why any classes were ignored/excluded?
- [ ] `Xlint` warnings triaged rather than ignored?
- [ ] Runtime tests prove right behavior, including non-matching cases?
- [ ] No stale class outputs or mismatched dependency JAR versions loaded?
- [ ] Separate verification for async, security, transactions, and exceptions where relevant?

## 13. Common Configuration Mistakes

| Mistake | Fix |
| --- | --- |
| Assuming class on classpath means woven | Confirm source inputs or `-inpath`/LTW class eligibility |
| Assuming binary aspect alone suffices | Need recognized aspect, matching pointcut, and in-scope target class |
| Confusing filters in `<aspects>` vs. `<weaver>` | Distinguish filtering aspects from filtering classes |
| Looking only at `-verbose` | Use `weaveinfo`/`debug` and proper runtime tests |
| Thinking LTW `-debug` means debug symbols | Distinguish `-debug` from `-g` |
| Using `aop.xml` to restrict CTW without configuring compiler | CTW requires build source/inputs and pointcuts |
| Editing XML on disk and expecting loaded classes to update | Restart a new JVM to verify LTW scope |
| Enabling agent without XML/aspects | Check classpath, loader, and registered aspects |
| Disabling all lint warnings | Categorize root causes and keep useful warnings |
| Weaving logging classes to fix missing matches | Narrow pointcuts/scope to avoid recursion |
| Running LTW tests against CTW outputs | Keep original and woven classes separate |
| Using `weaveinfo` in place of behavioral tests | Verify actual calls and business contracts |

## 14. Conclusion

Proper AspectJ configuration coordinates **weaving inputs**, **aspect availability**, **class/type filters**, **pointcut matching**, and **runtime invocation**. Messages from `-verbose`, `-showWeaveInfo`, `-debug`, and `Xlint` help diagnose each layer, yet do not replace behavioral testing. The reliable practice is inspecting both **methods that must receive advice** and **methods that must stay out of scope**, then verifying on the exact artifacts, JVM, and class loaders the system will deploy.

Remember three distinctions: **classpath differs from weaving input; registering an aspect differs from advising a join point; weave info differs from advice actually executing**.

## 15. Official References

- [AspectJ Development Environment Guide — ajc](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html)
- [AspectJ Development Environment Guide — Load-Time Weaving](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html)
- [AspectJ Problem Diagnosis Guide — Messages](https://eclipse.dev/aspectj/doc/latest/pdguide/messages.html)

Run `ajc -version` and `ajc -help` in your own environment to verify actual flags, as message formatting and support levels can change between AspectJ releases.
