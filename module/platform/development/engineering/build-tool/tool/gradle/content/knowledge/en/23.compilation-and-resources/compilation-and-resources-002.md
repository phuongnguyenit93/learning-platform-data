# Incremental Compilation, Compile Avoidance, and API Change Boundaries

**Topic:** Build Tool Gradle  
**Knowledge Group:** Compilation and Resources

## Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **incremental build**, **incremental Java compilation**, **Java compile avoidance**, **build cache**, and **configuration cache** — five related concepts that do not replace one another.
2. Understand what an **Application Binary Interface (ABI)** is, why changing a method body or private implementation usually does not force dependent modules to recompile, whereas API/ABI changes can require Gradle to analyze and recompile affected sources.
3. Explain how Gradle uses **compile classpath normalization, classpath snapshots**, and dependency analysis to decide whether to skip an entire JavaCompile task or recompile only a subset of source files.
4. Choose **api** and **implementation** properly with the Java Library Plugin to reduce leaked compile classpaths, create clean change boundaries, and limit cascading recompilation.
5. Recognize changes that require attention: public/protected signatures, superclass/interfaces, generic signatures, public compile-time constants, annotations/annotation processors, JPMS exports, generated sources, and JDK/compiler options.
6. Create and run a **Gradle Groovy DSL + Java 17** lab containing projects `:core` and `:app`; modify an implementation method body to verify compile avoidance, then change a public method signature to observe affected compilation.
7. Correctly read **UP-TO-DATE, FROM-CACHE, NO-SOURCE, SKIPPED**, and logs when running Gradle; avoid concluding "incremental compilation occurred" merely because a task shows UP-TO-DATE.
8. Build a troubleshooting checklist to find why a small code change causes many JavaCompile tasks to re-run, while understanding limitations with processors or external plugins.

**Key idea:** Gradle saves time at multiple layers. If task inputs/outputs have not changed, it can **skip the task**; for JavaCompile, if a dependency on the classpath changed only in ways that **do not affect the ABI**, Gradle can **avoid recompiling downstream projects**; if JavaCompile must run, the incremental compiler can **compile only the affected Java source files**. These layers differ from restoring outputs from the build cache.

## 1. Five Mechanisms Often Lumped Together as "Incremental Compilation"

| Mechanism | Question Gradle is answering | Typical outcome |
|---|---|---|
| **Incremental build / up-to-date check** | Have task inputs and outputs changed enough to require running the task? | The task can be marked **UP-TO-DATE**, skipping task actions |
| **Compile avoidance (Java)** | Did the dependency bytecode change, and did the **ABI on the compile classpath change**? | The consumer's JavaCompile task can stay **UP-TO-DATE** even when dependency implementation changed |
| **Incremental Java compilation** | When JavaCompile must run, **which source classes are affected**? | The compiler can compile **a subset** of Java sources |
| **Build cache** | Can task outputs be fetched from the cache using a compatible cache key? | The task can be **FROM-CACHE**; outputs are restored instead of running compilation |
| **Configuration cache** | Can the task/configuration model from a previous run be reused? | Avoids repeating part of the configuration phase; **does not guarantee** compileJava won't run |

Separate **incremental build** from **incremental compilation**:
- Incremental build is a general mechanism for tasks with modeled inputs/outputs.
- Incremental compilation is a specific capability of Java compiler integration when the task **actually has to execute**.
- Compile avoidance is how Gradle treats **non-ABI-affecting changes** on the compile classpath as not requiring consumer recompilation.
- Build cache can supply the result of a task that needed to run instead of invoking the compiler, provided the task/cache key matches.
- Configuration cache mainly shortens the time Gradle spends building the task graph, not ABI analysis.

**Example:** You modify the implementation of a method in `:core`. `:core:compileJava` may run with incremental compilation; `:app:compileJava` may stay UP-TO-DATE due to compile avoidance; `:app:run` still runs and prints the result of the new logic. If caching is enabled and the cache key matches a prior result, another task can also be FROM-CACHE. Do not collapse all three outcomes into a single statement "Gradle did incremental compilation".

## 2. Incremental Build: Has Anything Changed at the Task Level?

Gradle checks the inputs and outputs declared by each task. For JavaCompile, important inputs include Java source files, the compile classpath under appropriate normalization, compiler options/toolchain, and other inputs Gradle knows affect the result. Outputs include the generated `.class` files.

Conceptual flow:

~~~text
Task :core:compileJava
    |
    +-- Sources: Greeter.java, Prefix.java, Calculator.java
    +-- Compile classpath + Java toolchain/arguments
    +-- Compiler/task implementation
    |
    v
Compare with previous build state:
    |
    +-- No output-affecting changes + outputs still valid
    |       -> UP-TO-DATE
    |
    +-- Inputs/outputs changed
            -> Must handle task
               -> May be FROM-CACHE if cache key matches
               -> Or execute JavaCompile
                  -> May compile incrementally if eligible
~~~

A custom task that fails to declare inputs/outputs accurately makes it difficult for Gradle to optimize, or worse, falsely reports up-to-date. For the standard JavaCompile of the Java Plugin, Gradle already models inputs/outputs and supports compile avoidance and incremental compilation.

### 2.1. Common Outcome Labels

| Label | Meaning | What NOT to infer |
|---|---|---|
| **UP-TO-DATE** | Task actions did not run because input/output state is still considered valid | Does not prove the compiler just compiled a few sources |
| **FROM-CACHE** | Task result was restored from the build cache | Does not prove sources were just compiled on the current machine |
| **NO-SOURCE** | The task had no source files to process | Does not mean compile avoidance analyzed the ABI and succeeded |
| **SKIPPED** | The task was skipped due to a condition or other rule | Not synonymous with UP-TO-DATE |
| No special outcome label | The task executed normally | You cannot tell whether it compiled all or a subset of sources until checking logs/other details |
| **FAILED** | Task execution or input processing failed | Does not by itself state whether the error is in compile, repository, or configuration |

Use:

~~~bash
./gradlew :app:compileJava --console=plain --info
~~~

to view the lifecycle and relevant details. Across newer Gradle versions, output wording or log verbosity may vary; verify the actual task status rather than relying on a sample line from another version.

### 2.2. Why `clean` Changes the Experiment

~~~bash
./gradlew clean :app:compileJava
~~~

After `clean`, old outputs are deleted, so Gradle no longer has the conditions to remain UP-TO-DATE as in the immediately preceding build. If caching is enabled, the task might still be FROM-CACHE; if caching is disabled, the compiler must rebuild outputs. Therefore, to **measure incremental compilation / compile avoidance**, do not run `clean` between every trial; run a baseline, run again, change one file, and run again.

Similarly:
- **--rerun-tasks** forces tasks to run, unsuitable for proving they would otherwise be UP-TO-DATE.
- **--no-build-cache** temporarily prevents the cache from masking test results, useful when observing up-to-date/compilation behavior.
- **--refresh-dependencies** re-checks dependency metadata/artifacts, not a switch to enable incremental compilation.
- **--offline** only affects where dependencies are resolved from, and does not control ABI analysis.

## 3. Compile Avoidance: Avoiding Downstream Compilation When ABI Is Unchanged

Gradle JavaCompile handles the compile classpath differently from the runtime classpath. When a compiled library changes `.class` files, Gradle can compare the **ABI** of classes on the compile classpath rather than treating every byte as a sensitive input.

If the ABI has not changed, the compiler of a dependent module does not need to re-run merely because implementation bytes changed. That is **Java compile avoidance**.

### 3.1. Simple Example

**Library version A:**

~~~java
package demo.core;

public final class PriceService {
    public static int price() {
        return 100;
    }
}
~~~

**Version B:**

~~~java
package demo.core;

public final class PriceService {
    public static int price() {
        int base = 120;
        return base - 20;
    }
}
~~~

Both expose public method `price()` returning `int`, with no change to the public signature. The method body bytecode differs, yet the ABI needed by consumers **remains identical**. With a properly configured compile classpath and satisfied optimization conditions, a module calling `PriceService.price()` may **not need to recompile**. At runtime, the JVM still loads the newly built implementation of the library.

This is an **illustrative snippet**, not a standalone runnable example; the full lab in Section 7 demonstrates the task outcomes.

### 3.2. What Is an ABI?

**Application Binary Interface (ABI)** is the compiled class-level information that other code needs in order to compile/link against a library, such as:

- Names and accessibility of exposed classes, interfaces, or records.
- Inheritance hierarchy: superclass, implemented interfaces, and relevant type relationships.
- Public/protected method signatures: name, parameters, return type, static/instance, visibility, and related attributes.
- Public/protected fields: type, name, visibility, and relevant constant information.
- Generic type signatures used in the public API.
- Certain annotation/type metadata affecting the compiler and tooling.
- Compile-time constants that consumers may **inline**.
- Java module descriptors/exports per JPMS and toolchain rules.

**It is not as simple as "every public line is ABI, every private line is not".** Gradle extracts the ABI from bytecode using Java rules and classpath normalization; there are cases involving package-private/split packages, compiler-generated methods, annotations, or constants to watch out for. Use verified examples and Gradle tooling to confirm.

### 3.3. Changes That Usually Do Not Break ABI

| Change | Why downstream compilation is usually avoided |
|---|---|
| Changing a method body while keeping the signature | Consumer compiler still sees the same contract to compile against |
| Adding/modifying a private method or field | Private details are not part of the API needed by consumers |
| Changing local variables or control flow | Does not alter public/protected signatures |
| Editing comments/Javadoc in source | Does not necessarily alter the compiled public ABI |
| Renaming parameters | JVM method descriptors and most ABI checks do not depend on parameter names |
| Modifying a library resource | Resources usually do not change the Java compile ABI; they can still alter runtime behavior |
| Changing JAR name/path without changing ABI | Compile classpath normalization can treat it as ABI-equivalent, depending on metadata and input model |

These changes **do not guarantee every task in the build stays UP-TO-DATE**. `:core:compileJava` still executes because core's source changed; `:core:jar` and `:app:run` may need to run to reflect the new implementation. Compile avoidance primarily concerns **consumer JavaCompile**.

### 3.4. Changes That Can Affect ABI

| Change | Potential impact |
|---|---|
| Removing or renaming a public method | Existing callers may fail to compile; consumers must be rechecked |
| Changing parameter types or return type | Method descriptor/signature changes; callers/implementors are affected |
| Changing class/interface hierarchy | Consumer type assignability and method resolution can change |
| Changing public/protected visibility, static/final | Can change how other code accesses or inherits |
| Changing public generic signatures | Java compiler/IDE can be affected even when some erased descriptors match |
| Changing/removing a public field | Consumers using the field can fail to compile |
| Changing a public compile-time constant | Java code may inline the value and require recompilation to pick up the new value |
| Changing annotation/type metadata affecting compilation | Compiler or processor may need to re-examine sources |
| Changing `module-info` exports/`requires transitive` | JPMS compilation boundary can change |
| Adding/modifying public API types | ABI snapshot changes; Gradle re-evaluates dependent JavaCompile, though the incremental compiler may narrow which sources recompile |

**An API change does not always mean recompiling the entire downstream module.** Compile avoidance cannot skip an ABI change **as a whole unit**, but the incremental compiler can identify affected source files. For example, adding a public overload changes the ABI without breaking existing calls; how many files actually recompile depends on dependency analysis.

### 3.5. ABI-Compatible Does Not Mean Behavior-Compatible

If a method body changes tax calculation from 10% to 20%, the ABI can remain identical and consumer compilation can be skipped. Yet it is still a **behavior change** that can alter integration tests and runtime results.

Therefore, do not use compile avoidance as a SemVer criterion or a guarantee that API logic is unchanged. It only answers a narrower question: **does the consumer's Java compiler need to re-run due to this compile classpath change?**

## 4. Incremental Java Compilation: When the Task Runs, How Many Sources Are Compiled?

In modern Gradle, **incremental Java compilation is enabled by default** for JavaCompile under supported conditions. It analyzes the class dependency graph and compiles only changed sources or sources depending on significant changes.

### 4.1. Single-Module Example

~~~text
:core/src/main/java/
    demo/core/Greeter.java
    demo/core/Prefix.java
    demo/core/Calculator.java
~~~

Relationships:

~~~text
Greeter.java --> uses Prefix.text()
Calculator.java --> independent
~~~

If only the body of `Prefix.text()` changes without changing its ABI:
- **`:core:compileJava`** must run because source `Prefix.java` changed.
- The Java incremental compiler can recompile only `Prefix.java` instead of every file in `:core`.
- `Greeter.java` and `Calculator.java` do not necessarily need recompiling if the compiler has sufficient dependency data and the change does not affect the ABI.
- **`:app:compileJava`** can be skipped entirely via compile avoidance if `:core`'s ABI did not change.

This diagram clarifies **two layers**: narrowing source files inside the producer **and** skipping compilation in the consumer.

### 4.2. Enabling Configuration Explicitly If Desired

With the Java plugin and Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.incremental = true
    options.encoding = 'UTF-8'
}
~~~

In Gradle 4.10+ and modern releases, incremental Java compilation is already enabled by default. The line `options.incremental = true` in the lab is used to **express intent clearly**, not as a special requirement for compile avoidance to work.

**Do not mechanically apply the same conclusions to Kotlin, Groovy, Scala, or the Android Gradle Plugin.** Each plugin/compiler has its own incremental model and limitations; this lesson focuses on **JavaCompile** in the Gradle Java ecosystem.

### 4.3. When Might Gradle Have to Compile More Broadly?

- First build, after `clean`, or when compiler analysis history is missing.
- Changing compiler options/JDK/toolchain can affect many outputs.
- Sources depend on a class whose ABI changed.
- Non-incremental annotation processor or processor implementation changed.
- Source generation, public constants, dependency graph, or compiler tool behavior prevents safe narrowing.
- Classpath lacks metadata, or Kotlin/Groovy/Java mixed compilation cases handled differently by plugins.
- Custom build logic tampers with JavaCompile inputs/outputs, breaking reliable analysis.

Do not write "incremental compilation always compiles exactly one file" because `javac` has inter-class dependencies and Gradle has cases where it conservatively recompiles multiple classes.

### 4.4. Incremental Compilation After Compile Failure

If the previous compilation **failed**, Gradle might not retain the same valid state as after a successful compilation. Gradle versions provide `incrementalAfterFailure` with specific conditions/characteristics. When testing incremental compilation, start from a **successfully compiled baseline** and then make a small change; do not rely on a failed build as evidence of complete analysis cache state.

## 5. Java Library Plugin: `api`/`implementation` Creates Change Boundaries

A library module should apply:

~~~groovy
plugins {
    id 'java-library'
}
~~~

instead of using only `java` when it needs to express the boundary between **public API dependencies** and **implementation dependencies**.

### 5.1. How to Declare

~~~groovy
dependencies {
    api 'com.example:public-contracts:1.0'
    implementation 'com.example:internal-codec:1.0'
}
~~~

The two `com.example` coordinates only illustrate classification and are **not guaranteed to exist** on Maven Central.

- **api**: dependency containing types that consumers need when compiling against the library API; typically exposed via `apiElements`.
- **implementation**: dependency used internally by the library; normal Java consumers do not receive it on their compile classpath via `apiElements`, though consumers need it at runtime via `runtimeElements`.
- **runtimeOnly**: dependency needed at runtime, excluded from the library's own compile classpath.
- **compileOnlyApi**: public compile-time contract visible to consumers at compile time without automatically propagating to runtime.
- **compileOnly**: for compiling the module itself, not exposed to compile or runtime consumers.

### 5.2. Why Does This Help Compile Avoidance?

Suppose:

~~~text
:app
  implementation project(':service')

:service (java-library)
  api project(':contracts')
  implementation project(':codec')
~~~

If `:codec` changes its implementation or version without changing **the public ABI of `:service`**:
- `:service` may need to recompile/retest/rerun depending on impact.
- `:app:compileClasspath` does not get exposed to `:codec` merely because `:service` uses it internally.
- Smaller compile classpath means fewer artifact metadata/ABI changes pulled into the consumer.
- `:app:compileJava` has a better chance of staying **UP-TO-DATE**.
- `:app runtimeClasspath` can still receive `:codec` via `runtimeElements`, because `:service`'s runtime code needs it.

**Do not turn every dependency into `api`** just to fix an import error. If `:app` actually uses a class from `:codec`, `:app` should declare the dependency directly or revisit the public API design; if a class from `:codec` is part of `:service`'s public contract, `:service` must declare `api` appropriately.

### 5.3. When Should `api` Be Considered Necessary?

If a public method of `:service` returns a type from another dependency:

~~~java
// Illustrative API example, not part of the main lab.
public com.example.contracts.Result load(String key) {
    // ...
}
~~~

A consumer compiling against such a method must see the `Result` type. If module `contracts` is only declared as `implementation` in `service`, the consumer may report a missing type. When the API contract truly exposes `Result`, **`api`** is the appropriate `java-library` choice.

Conversely, if `service` only uses an internal library inside the method body and the public API uses only `String`/`int`/JDK types, use **`implementation`** to reduce dependency leakage.

### 5.4. `apiElements` and `runtimeElements`

In the Java Library model:

~~~text
:app compileClasspath
    |
    +--> :service apiElements
            |
            +-- API types and api dependencies
            +-- Does not put implementation dependencies onto consumer compile
            
:app runtimeClasspath
    |
    +--> :service runtimeElements
            |
            +-- Runtime artifact/classes of :service
            +-- api + implementation + runtimeOnly per appropriate variant
~~~

Gradle selects variants via consumer and producer attributes. Do not claim a project dependency **always requires building a JAR** before `:app` compiles: Gradle may select classes output or artifact depending on capabilities and variants. What is true is that producer/consumer task dependencies are wired according to Gradle's model.

### 5.5. Switching `implementation` to `api` Can Be a Major Change

Even when Java code does not change, switching a dependency from `implementation` to `api` changes the **consumer compile classpath**:
- Consumers can see additional types, increasing coupling.
- Dependency graph/version conflicts on the consumer's compile classpath may change.
- Compile avoidance and up-to-date checks may be affected.
- Published Gradle Module Metadata/Maven POM scopes may change.

Therefore, review `api` vs `implementation` as **part of module architecture**, not merely as a speed optimization.

## 6. API Boundaries, Public Constants, and Subtle Cases

### 6.1. Public Method Body vs. Public Signature

**Version A:**

~~~java
public static String greet(String name) {
    return "Hello, " + name;
}
~~~

**Version B:**

~~~java
public static String greet(String name) {
    return "Hi, " + name;
}
~~~

The public signature is unchanged, so the compile ABI can remain unchanged. Downstream JavaCompile can be skipped, yet runtime output changes. This is a **strength of compile avoidance**, not a bug.

### 6.2. Changing Parameters/Return Type

~~~java
// Old:
public static String greet(String name)

// New:
public static String greet(String prefix, String name)
~~~

Already-compiled consumer source calling `greet("Lan")` must be recompiled to catch that no matching overload exists anymore. Gradle must treat a public signature change as an ABI change. If app source has not been updated, `:app:compileJava` will **FAILED** with a method mismatch error; this is build-protecting behavior.

**Do not conclude "compile avoidance is broken".** It is not allowed to ignore API changes.

### 6.3. Compile-Time Constants Can Be Inlined

~~~java
package demo.core;

public final class Constants {
    public static final int RETRY_LIMIT = 3;

    private Constants() {
    }
}
~~~

If consumer code has:

~~~java
int attempts = Constants.RETRY_LIMIT;
~~~

`javac` can **inline** the value `3` into the consumer bytecode. When `RETRY_LIMIT` changes from `3` to `4`, the field signature may still look the same, but the constant value affects the compiled result. Gradle has mechanisms to inspect constant values and dependencies to ensure affected sources are recompiled when needed.

**Design takeaway:** Do not expose public compile-time constants if you plan to change their values frequently while expecting consumers to pick up the new behavior without rebuilding. Consider an accessor method for values that may change:

~~~java
public static int retryLimit() {
    return 3;
}
~~~

Changing the method body may not force consumer recompilation; however, to receive the new value, the consumer must still **run with the new library version**.

### 6.4. Generics, Annotations, Records, and JPMS

An ABI is not just raw JVM method descriptors:
- Generic signatures in public APIs can matter to Java source compilation.
- Public annotations can affect the compiler, reflection, or processors; `RetentionPolicy` also determines runtime behavior.
- Record component changes affect constructors/accessors used by consumers.
- Sealed class `permits` hierarchies affect type restrictions.
- `module-info.java` `exports`/`requires transitive` alters accessibility on the module path.

However, the exact compile avoidance outcome of each change should be observed with your **specific Gradle + Java toolchain**. Do not turn a simple rule like "editing comments does not change ABI" into a claim that all metadata changes are ignored.

### 6.5. Source Compatibility, Binary Compatibility, and Behavioral Compatibility

| Compatibility type | Question |
|---|---|
| **Source compatibility** | Does existing consumer source compile against the new API? |
| **Binary compatibility** | Does previously compiled consumer bytecode link/run with the new library? |
| **Behavioral compatibility** | Do results/behavior still meet user expectations? |
| **Gradle compile avoidance** | Did the ABI input of JavaCompile change enough to require recompiling? |

These questions are related but **not identical**. A method body change can preserve ABI while breaking business rules. Adding a new public method may not break source compatibility yet still changes the ABI snapshot. Removing a method can cause old code to fail compilation and old consumer bytecode to throw `NoSuchMethodError` at runtime.

## 7. Complete Lab: Multi-Project Java 17 Gradle Build

The lab uses no external Java dependencies, so you can observe the build/task graph without library downloads getting in the way. Requires JDK 17, a Gradle version supporting Java 17 or a created/existing Gradle Wrapper. Uses **Groovy DSL**.

### 7.1. Directory Structure

~~~text
compile-boundary-lab/
├── settings.gradle
├── gradlew                       # after creating Gradle Wrapper
├── gradlew.bat
├── gradle/wrapper/...
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/
│       ├── Greeter.java
│       ├── Prefix.java
│       └── Calculator.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
~~~

**core** is a Java library. **app** is a Java application using only core's public API. Package-private `Prefix` is an implementation detail, while `Calculator` is independent to illustrate that not all sources are involved in a small change.

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'compile-boundary-lab'
include('core', 'app')
~~~

Gradle project paths are `:core` and `:app`. Without `include`, `implementation project(':core')` in `app/build.gradle` will not resolve.

### 7.3. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    // Java incremental compilation is already enabled by default in recent Gradle.
    options.incremental = true
}
~~~

Maven Central is not needed for this source code because `core` declares no external dependencies. `java-library` lets `core` publish standard Java API/implementation variants.

### 7.4. `core/src/main/java/demo/core/Prefix.java`

~~~java
package demo.core;

final class Prefix {
    private Prefix() {
    }

    static String text() {
        return "Hello, ";
    }
}
~~~

`Prefix` is **not public**; consumer `app` cannot import it. Changing the method body of `Prefix` is an implementation change in `core`.

### 7.5. `core/src/main/java/demo/core/Greeter.java`

~~~java
package demo.core;

import java.util.Objects;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        String trimmed = Objects.requireNonNull(name, "name").strip();
        return Prefix.text() + trimmed;
    }
}
~~~

The public API of `core` includes:
- Class `Greeter`.
- Public static method `greet(String): String`.

It **does not expose the `Prefix` type** in its signature; `Prefix` is an internal detail. If `Prefix.text()` changes behavior without changing ABI, `Greeter`'s public method signature stays the same.

### 7.6. `core/src/main/java/demo/core/Calculator.java`

~~~java
package demo.core;

public final class Calculator {
    private Calculator() {
    }

    public static int twice(int value) {
        return value * 2;
    }
}
~~~

`Calculator` does not depend on `Prefix`/`Greeter`. When testing incremental compilation, this is the class used to explain why the compiler can avoid recompiling an unrelated source.

### 7.7. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.incremental = true
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':core')
}
~~~

The `application` plugin brings the Java model, `run` task, and `JavaCompile` for `app`. `app` uses a **project dependency** on `core`, and Gradle automatically wires producer outputs into the consumer compile/runtime classpaths; there is no need to copy core's JAR into `app/libs`.

### 7.8. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.core.Calculator;
import demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("Gradle"));
        System.out.println("twice=" + Calculator.twice(3));
    }
}
~~~

`app` sees only `Greeter` and `Calculator` public APIs. It cannot import `Prefix` because `Prefix` is package-private and `app` is in a different package.

### 7.9. Step A — Baseline Compile/Run

Assuming the Gradle Wrapper is present, from root:

~~~bash
./gradlew :app:run --console=plain --no-build-cache
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:run --console=plain --no-build-cache
~~~

**The two stdout lines from `Main.main`** are:

~~~text
Hello, Gradle
twice=6
~~~

Gradle task output (such as `:core:compileJava`, `:app:compileJava`, `:app:run`) may appear around Java stdout. Do not hardcode the first run's task status because it depends on existing build cache/output state.

**Explanation:** Gradle compiles `core`, compiles `app` against the `core` API, and then runs `app`. Both modules use the JDK 17 toolchain.

### 7.10. Step B — Re-run Without Changes

~~~bash
./gradlew :app:compileJava --console=plain --no-build-cache
~~~

Since no valid changes affect inputs/outputs and the previous run succeeded, you will typically see:

~~~text
> Task :core:compileJava UP-TO-DATE
> Task :app:compileJava UP-TO-DATE
~~~

Other tasks (`jar`/`processResources`/`classes`) may also appear and exact output ordering depends on the Gradle version; the two lines above illustrate the expected status of compiler tasks in a stable environment.

**This is an incremental build / up-to-date check**, not proof that the compiler just compiled individual files. When a task is UP-TO-DATE, the Java compiler **does not need to run**.

### 7.11. Step C — Change Only an Implementation Method Body

Edit only **core/src/main/java/demo/core/Prefix.java**:

~~~java
package demo.core;

final class Prefix {
    private Prefix() {
    }

    static String text() {
        return "Hi, ";
    }
}
~~~

**Do not modify** `Greeter.java`, `Calculator.java`, `app/Main.java`, or `build.gradle`.

Run:

~~~bash
./gradlew :app:run --console=plain --no-build-cache --info
~~~

Expected under default Gradle Java compilation conditions with existing build state and no other input-altering factors:
- `:core:compileJava` needs to process the updated `Prefix.java` source; the incremental compiler can narrow the source recompilation scope.
- `:app:compileJava` can show **UP-TO-DATE** thanks to compile avoidance: the compiled ABI of `core` visible to `app` did not change.
- `:app:run` still runs and uses the new runtime output of `core`.
- Tasks such as `:core:jar` or `processResources` may have different outcomes depending on whether classes or artifacts are used.

**Java stdout after the change:**

~~~text
Hi, Gradle
twice=6
~~~

Why does `app` use the new implementation even though `app` did not recompile? Because `Main.class` still calls `Greeter.greet(String)`, a method with an unchanged signature; at runtime, the class loader loads the new `Greeter`/`Prefix` classes of `core`. Compile avoidance **does not freeze runtime behavior**.

### 7.12. Step D — Testing the Public API Boundary

Now replace **core/src/main/java/demo/core/Greeter.java** with a version that **intentionally breaks the old signature**:

~~~java
package demo.core;

import java.util.Objects;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String prefix, String name) {
        String safePrefix = Objects.requireNonNull(prefix, "prefix");
        String safeName = Objects.requireNonNull(name, "name").strip();
        return safePrefix + safeName;
    }
}
~~~

The method `greet(String)` **has been removed**, replaced by `greet(String,String)`. `app/Main.java` **still calls `greet("Gradle")`**, so the consumer source is no longer valid against the new public API.

Run:

~~~bash
./gradlew :app:compileJava --console=plain --no-build-cache
~~~

Expected:
1. `:core:compileJava` processes the new `Greeter.java`.
2. Gradle detects that the `core` ABI changed; it cannot skip `app` compilation under "ABI is unchanged".
3. `:app:compileJava` runs/checks affected sources and **FAILED** because the call `greet(String)` does not match `greet(String,String)`.

The `javac` error format may say:

~~~text
method greet in class Greeter cannot be applied to given types;
  required: String,String
  found:    String
~~~

This is an **excerpt of the error information**, not a verbatim copy of the full `javac` log; line numbers/positions/messages vary by JDK and Gradle version. What is certain is a **source compilation** error when the single-parameter method no longer exists.

### 7.13. Step E — Updating Consumer to the New API

Edit **app/src/main/java/demo/app/Main.java**:

~~~java
package demo.app;

import demo.core.Calculator;
import demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("Hello, ", "Gradle"));
        System.out.println("twice=" + Calculator.twice(3));
    }
}
~~~

Then:

~~~bash
./gradlew :app:run --console=plain --no-build-cache
~~~

**Stdout from `Main.main`:**

~~~text
Hello, Gradle
twice=6
~~~

`app` recompiled because its source changed to match the new signature. A build using Java incremental compilation could compile only `Main.java` instead of all `app` source files if `app` had many files and dependency analysis allowed it; in this lab `app` has only one source file, so there is no basis to say "`app` compiled exactly one file thanks to incremental compilation".

### 7.14. Results to Observe at Each Step

| Run | Change | `:core:compileJava` | `:app:compileJava` | Program |
|---|---|---|---|---|
| A | Initial build | Runs if no valid outputs exist | Runs if no valid outputs exist | Hello, Gradle / twice=6 |
| B | No changes | Usually UP-TO-DATE | Usually UP-TO-DATE | Main does not run if only `compileJava` is invoked |
| C | `Prefix.text()` body: Hello → Hi | Processes changed source; may be incremental | **Usually UP-TO-DATE** if ABI snapshot is unchanged | Hi, Gradle / twice=6 |
| D | Change `Greeter.greet(String)` to `greet(String,String)` | Processes source with new ABI | Recompiles caller and **FAILED** | Does not run due to compile failure |
| E | Change `app` call to `greet("Hello, ", "Gradle")` | Usually UP-TO-DATE | Runs due to new `app` source | Hello, Gradle / twice=6 |

**Do not claim every machine always prints the exact same task graph.** Task outcomes depend on available outputs, build cache, Java/Gradle configuration, annotation processors, and plugin inputs. The experiment uses `--no-build-cache`, no `clean`, a successful baseline, and files edited exactly as described to make these outcomes easy to observe.

### 7.15. Checking Java Sources Directly with `javac`/`java` (Optional)

The main lab measures Gradle behavior; you can use JDK 17 to confirm the code compiles/runs **independently of Gradle**, in state **A** (before changing the signature):

Linux/macOS:

~~~bash
mkdir -p build/manual-core build/manual-app
javac -encoding UTF-8 -d build/manual-core \
  core/src/main/java/demo/core/Prefix.java \
  core/src/main/java/demo/core/Greeter.java \
  core/src/main/java/demo/core/Calculator.java
javac -encoding UTF-8 -cp build/manual-core \
  -d build/manual-app \
  app/src/main/java/demo/app/Main.java
java -cp "build/manual-core:build/manual-app" demo.app.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build\manual-core, build\manual-app | Out-Null
javac -encoding UTF-8 -d build\manual-core core\src\main\java\demo\core\Prefix.java core\src\main\java\demo\core\Greeter.java core\src\main\java\demo\core\Calculator.java
javac -encoding UTF-8 -cp build\manual-core -d build\manual-app app\src\main\java\demo\app\Main.java
java -cp "build\manual-core;build\manual-app" demo.app.Main
~~~

**Stdout in state A:**

~~~text
Hello, Gradle
twice=6
~~~

**Important:** Manual `javac` commands **do not measure Gradle's incremental compilation**; they only verify Java sources/classpath logic. After performing steps D/E, you must use `Main.java` matching the current `Greeter` signature and recompile with the appropriate commands.

## 8. Annotation Processors: Special Inputs to the Compiler

The Java compiler can run **annotation processors** to generate code or analyze sources. A processor implementation can react to method body contents, annotations, and source code — many things outside the pure ABI of a dependency.

Gradle must treat the **annotation processor classpath** as an implementation-sensitive input, rather than comparing only the ABI as with a normal compile classpath.

### 8.1. Declaring the Configuration Properly

In a Java project:

~~~groovy
dependencies {
    // Types/annotations Java sources need to see at compile time.
    compileOnly 'com.example:annotations:1.0'

    // Processor run by javac; not an app runtime dependency.
    annotationProcessor 'com.example:processor:1.0'
}
~~~

The `com.example` modules only illustrate the DSL and are not verified coordinates on Maven Central. When using real libraries like Lombok, MapStruct, or Dagger, consult that version's exact documentation and declare API/processor in the appropriate configurations.

**Do not lump processors into `implementation` just so the compiler "finds everything"**. Doing so pollutes the compile classpath and reduces compile avoidance effectiveness. The modern Gradle Java Plugin requires processors to be declared explicitly on the `annotationProcessor` path when needed; do not expect a processor to run automatically just because its JAR is on the compile classpath.

### 8.2. Conditional Incremental Annotation Processing

Annotation processors can support incremental strategies such as **isolating** or **aggregating** if they declare metadata/behavior per Gradle's contract. Recompilation scope depends on the processor:
- **Isolating:** outputs are tied strictly to specific input elements; capable of narrowing scope.
- **Aggregating:** outputs depend on a broader set of elements; changing one source may affect many generated outputs.
- **Non-incremental processor:** may force broader recompilation.

**Do not claim "having any `annotationProcessor` disables incremental compilation completely".** Gradle supports incremental processors, provided compatible implementations and metadata are present. Check the release notes/documentation of the actual processor.

### 8.3. Changing a Processor Can Trigger Recompilation Even When Dependency ABI Is Unchanged

Even if a library on `compileClasspath` only changes a method body and keeps its ABI unchanged, **changing code inside an annotation processor JAR** can change the generated Java files. Therefore, Gradle must treat the processor implementation classpath as a more sensitive input than the standard Java compile classpath.

This is why compile avoidance analysis cannot look solely at application library classpaths while ignoring the processor path.

### 8.4. Generated Sources and Task Dependencies

If a custom Gradle task generates `.java` files before `compileJava`, wire the producer's output using the proper Provider/task output model, adding the generated folder to the appropriate source set/compile task. Do not point straight at a `build/generated/` folder via a string path and assume Gradle will always infer that the producer task must run.

Changes in generated sources can cause the compiler to recompile dependent classes, even if handwritten sources did not change.

## 9. Do Resource Changes Affect Compile Avoidance?

Source files and resources usually belong to different tasks:
- **`compileJava`** processes `.java` into `.class`.
- **`processResources`** copies/processes files from `src/main/resources` per plugin configuration.
- **`classes`** depends on compilation/resource outputs.
- **`jar`** packages compiled classes and resources.
- **`run`** uses the runtime classpath containing app classes/resources and dependencies.

If you change a properties, JSON, YAML, or template file in `src/main/resources` of `:core`, it can:
- Cause `processResources` or `jar` to become out-of-date.
- Change the app's runtime behavior.
- Leave `:core`'s Java compile ABI unchanged, so `:app:compileJava` can remain UP-TO-DATE.

**However, there are exceptions:** If an annotation processor or code generator reads a resource file as input, that resource **can affect Java output**. Similarly, a custom task that fails to declare inputs accurately may produce wrong results; examine how plugins actually model inputs.

### 9.1. Runtime Resource Example

If `Greeter` loads text from a properties file instead of hardcoding `Prefix.text`, changing the properties file can change runtime output without changing the signature of `Greeter.greet(String)`. That is still a behavior change, not an ABI change. When distributing the library, the new resource file must travel with the binary/runtime artifact.

**Conclusion:** Do not require Java consumers to recompile solely because a dependency's resource file changed, unless a specific compiler/generator rule depends on it.

## 10. Build Cache and Compile Avoidance: Mutually Beneficial

The Gradle build cache uses fingerprints of task inputs, task implementation, and corresponding outputs to restore previously computed results.

Suppose:
1. CI already compiled `:app` against one version of `:core`.
2. A developer changes only a method body in `:core`, changing `core` `.class` bytes without changing the ABI.
3. Gradle normalization for the Java compile classpath considers `:core`'s ABI equivalent.

When `:app:compileJava` does not need to re-execute, it can be UP-TO-DATE if previous outputs remain. If outputs are not present locally yet the build cache holds a valid result for a compatible cache key, Gradle can use **FROM-CACHE**. These are two different outcomes with a shared goal: avoiding invoking the consumer's compiler when unnecessary.

### 10.1. Do Not Misread FROM-CACHE as Incremental Compilation

~~~text
> Task :app:compileJava FROM-CACHE
~~~

means Gradle **restored outputs**. It does not mean the Java incremental compiler just compiled 10% of sources. To measure incremental compilation, use an actual task execution and read detailed logs; avoid cache interference with `--no-build-cache` during tests.

### 10.2. Task Inputs/Outputs Must Be Trustworthy

A custom generator that omits accurate source/template/version inputs can return a stale cached result or report UP-TO-DATE when output should actually change. Do not "optimize" a build by removing inputs from a task; the right approach is proper input/output modeling.

Compile avoidance relies on specifics of `JavaCompile` and compile classpath normalization; you **cannot** assume every custom task consuming JARs has the same ABI logic as `JavaCompile`.

### 10.3. Configuration Cache Does Not Replace JavaCompile Analysis

If you see:

~~~text
Reusing configuration cache.
~~~

that refers to the **configuration phase**. `JavaCompile` may still execute, be UP-TO-DATE, or be FROM-CACHE depending on other state. Do not use this line as proof that compile avoidance applied.

## 11. Reasons Consumer `compileJava` Still Re-runs

### 11.1. The API/ABI Actually Changed

- Public method signature changed.
- Generic/API type/visibility changed.
- Public compile-time constant value changed.
- Superclass/interface/module exports changed.
- Published library contains a new API dependency or version change affecting `compileClasspath`.

**How to handle:** This may be **correct and necessary** recompilation. Do not disable compile avoidance or force UP-TO-DATE to hide API changes; fix the code or design the boundary.

### 11.2. Consumer Source Changed

If `app/Main.java` was edited, `:app:compileJava` has reason to run even if `:core` ABI is unchanged. Incremental compilation can narrow the set of sources inside `app`, but you cannot expect the entire task to be UP-TO-DATE when its input source changed.

### 11.3. Compiler Options or Toolchain Changed

Changing Java toolchain 17 → 21, `options.release`, `compilerArgs`, debug info, `annotationProcessor` path, or JVM compilation settings can affect bytecode and invalidate prior state.

**Tip:** Pin the Gradle Wrapper and Java toolchain; avoid mixing JDKs across machines and comparing task outcomes as if all inputs were identical.

### 11.4. Dependency Scope Leaked Too Broadly

If `:service` uses `codec` internally yet declares **`api`** instead of **`implementation`**, `:app compileClasspath` receives `codec`, creating more opportunities for invalidation.

**How to handle:** Use `java-library` and move internal dependencies to `implementation`, keeping `api` only when the public contract requires types from that dependency.

### 11.5. Annotation Processor Changed

A processor may inspect more source/metadata than the public ABI, or may not support incremental mode. Check:
- `annotationProcessor` configuration,
- Gradle `--info` logs,
- processor version/metadata,
- generated sources and task wiring.

Do not move a processor to `compileOnly` if code needs the processor to run; use the right scope rather than disabling required work.

### 11.6. A Custom Task Interfered with Outputs

A custom build script may delete `build/classes`, write directly into `compileJava`'s output, read source/generated files without declaring a dependency, or force `tasks.dependsOn` logic with changing inputs. This makes up-to-date checks unstable.

**How to handle:** Use the Provider API, task output properties, and clear dependencies; avoid multiple tasks writing to the same output folder.

### 11.7. Duplicate Classes or Unstable Classpath

If `fileTree(dir: 'libs', include: ['*.jar'])` picks up a new JAR, the classpath changes. If two JARs contain the same class, resolution/version conflicts are not resolved automatically as with external module metadata. The build might compile against a different class in classpath order, causing runtime errors.

Keep classpaths versioned with consistent metadata; use `dependencyInsight` and archive inspection when needed.

### 11.8. Running `clean`, `--rerun-tasks`, or Changing Environment

These are usually **experimental factors**, not compile avoidance "bugs". Verify there are no flags forcing tasks to run, no changes in Gradle/JDK/project paths, and preserve outputs/state across measurement runs.

## 12. Observing Changes at Class and API Boundaries

### 12.1. Inspecting Public API with `javap`

After building `core`:

~~~bash
./gradlew :core:classes
javap -public -classpath core/build/classes/java/main demo.core.Greeter
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat :core:classes
javap -public -classpath core\build\classes\java\main demo.core.Greeter
~~~

In the baseline state, the notable public method is:

~~~text
public static java.lang.String greet(java.lang.String);
~~~

After changing the API in Step D:

~~~text
public static java.lang.String greet(java.lang.String, java.lang.String);
~~~

**Actual `javap` output** may include version, header, constructors, or other lines. The two signatures above are the part to compare. As for package-private `Prefix`, it does not appear in `Greeter`'s public API; use `javap -c` if you need to inspect method body bytecode, but do not equate disassembly with Gradle's ABI fingerprint.

### 12.2. Mapping the Producer–Consumer Boundary

~~~text
Before:
  :core Prefix.text(): "Hello, "    [implementation]
          |
          v
  :core Greeter.greet(String)        [public ABI preserved]
          |
          v
  :app Main.greet("Gradle")          [compile avoidance possible]

After body change:
  :core Prefix.text(): "Hi, "       [implementation changed]
          |
          v
  :core Greeter.greet(String)        [public ABI still the same]
          |
          v
  :app compileJava UP-TO-DATE?      [usually yes, if other inputs unchanged]

After API change:
  :core Greeter.greet(String,String) [public ABI changed]
          |
          v
  :app Main.greet("Gradle")          [source no longer compatible]
          |
          v
  :app compileJava FAILED           [caller must be updated]
~~~

The question mark on UP-TO-DATE reminds us that build environment and other inputs still determine the final outcome. **Do not promise that a single action always yields the exact same performance across all Gradle versions.**

### 12.3. Commands to Inspect Dependency Boundaries

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

In the lab, `app compileClasspath` contains `project :core`; `app runtimeClasspath` also contains `:core`. With a `java-library` model having external `api`/`implementation` dependencies, the two reports can differ substantially.

Remember that the `dependencies` report describes the **resolved dependency graph**, not which sources `JavaCompile` actually recompiled.

## 13. API Design Principles for Fast Yet Correct Builds

### 13.1. Prefer Small, Stable APIs

If a library module exposes too many unnecessary classes/fields/methods, an "accidentally public" change easily alters the ABI and impacts downstream compilation.

Recommendations:
- Expose the minimum types/methods needed by consumers.
- Keep implementation classes package-private/private where appropriate.
- Use stable interfaces/contracts to prevent codec/DB/library details from leaking into the API.
- Use `java-library` to separate `api` and `implementation`.
- Review Javadoc/public API docs in code reviews, not just functionality.

### 13.2. Do Not Optimize by Hiding Necessary APIs

If a public API genuinely returns a type from an external dependency, declaring `implementation` instead of `api` can break consumer compilation. **Correctness and API usability matter more than a single recompilation.** Dependency scope must reflect the actual contract.

### 13.3. Use Accessors for Values That May Change

Avoid public compile-time constants for values that change frequently or need runtime configuration. If you need a value to change behavior without forcing consumer recompilation, a getter method or runtime configuration may be better.

### 13.4. Separate Resource/Runtime Behavior from Compile Boundaries

A changed message template, localization file, or feature flag usually only requires a runtime update, not a Java signature change. Proper module structure avoids unnecessary recompilation, though runtime behavior must still be tested.

### 13.5. Do Not Break APIs Just to "Trigger the Compiler"

Do not add dummy public methods or alter method signatures solely to force downstream `compileJava` to run. If a build needs integration tests, invoke the proper test/run task; if there are generated outputs, declare task inputs/outputs properly. Artificial API changes cause breaking changes without fixing the root cause.

## 14. Symptom-Based Troubleshooting

### Issue 1 — Edited a private method yet `:app:compileJava` still ran

**Possible causes:** `:app` source/compile options/toolchain changed; build had `clean`/`--rerun-tasks`; annotation processor path changed; compile classpath leaked implementation dependencies; task outputs were deleted or cache behavior differed.

**How to handle:** Compare `:app:compileJava` inputs, read `--info` logs, drop `--rerun-tasks`/`clean`, inspect dependency graph and build state. Do not declare Gradle broken from a single task outcome.

### Issue 2 — Edited a method body yet app runtime does not reflect new behavior

**Possible causes:** App is running an old binary JAR, resolving a published external dependency instead of `project(':core')`, duplicate JAR on classpath, un-updated custom launcher, or `JavaExec` using a different classpath.

**How to handle:** Inspect `:app:dependencies --configuration runtimeClasspath`, project dependencies, and actual loaded artifacts; verify the classpath of `run`. **Compile avoidance does not mean runtime classes are not updated.**

### Issue 3 — Switched `implementation` to `api` and now the whole project chain recompiles

**Cause:** Consumer `compileClasspath` received new dependencies and ABI/classpath snapshots changed.

**How to handle:** Only expose `api` dependencies when the public contract requires them; keep `implementation` for internal libraries, and review Gradle Module Metadata and `dependencies` reports.

### Issue 4 — Changed a public method signature yet Gradle did not fail immediately

**Possible causes:** Consumer's task was not executed, old source did not call that method, consumer did not resolve the new project/library, or build process used another cached compiled binary.

**How to handle:** Run `:consumer:compileJava` directly, verify dependency project/version, use `javap -public` and inspect `compileClasspath`. Do not assume every consumer will fail when a public method merely adds an overload.

### Issue 5 — `NoSuchMethodError` at JVM runtime although source build previously succeeded

**Cause:** Runtime classpath has a different version from the classpath the app compiled against, or the library public API changed without rebuilding consumer bytecode.

**How to handle:** Compare `runtimeClasspath` vs `compileClasspath`, check versions and module variants, avoid stale JARs or incompatible forced downgrades. This is a binary compatibility issue, distinct from whether the compiler ran in a fresh build.

### Issue 6 — Changed a `public static final` constant yet output still has the old value

**Cause:** The constant may have been inlined by `javac` into consumer bytecode.

**How to handle:** Ensure consumers recompile against the new library version and Gradle observes the constant value change; consider an accessor method instead of a constant field if the value may change.

### Issue 7 — Processor triggers full recompilation

**Cause:** Processor is non-incremental / lacks proper metadata, processor path changed, or generated files have broad dependencies.

**How to handle:** Check processor documentation and `--info`, declare `annotationProcessor` properly, verify isolating/aggregating support, try upgrading the processor, and separate scopes.

### Issue 8 — Task reports FROM-CACHE yet user thinks incremental compiler ran

**Cause:** Build cache returned outputs from another run.

**How to handle:** Understand FROM-CACHE differs from UP-TO-DATE/EXECUTED. When testing incremental compilation principles, use `--no-build-cache` and run multiple builds without `clean`.

### Issue 9 — Task reports NO-SOURCE in a Java project

**Cause:** Source files are not in the expected `sourceSet`/path, or the corresponding `sourceSet` has no Java files.

**How to handle:** Check `src/main/java`, `src/test/java`, `sourceSets` configuration, Java plugin, and project path. NO-SOURCE is not compile avoidance.

### Issue 10 — Adding a resource rebuilds the JAR while the app compiler stays idle

**Cause:** Resources affect `processResources`/`jar`/runtime artifact without necessarily changing compiled ABI.

**How to handle:** This is usually the right behavior; test runtime/package contents rather than forcing `compileJava` to run.

### Issue 11 — Changing JDK 17 to another JDK makes many tasks out-of-date

**Cause:** Java toolchain/compiler options are compile inputs and can produce different bytecode.

**How to handle:** Pin toolchain and Gradle Wrapper, review compatibility, and avoid comparing performance across non-equivalent environments.

### Issue 12 — Module uses `java` instead of `java-library` and dependencies leak to consumers

**Cause:** The Java Plugin lacks clear API/implementation separation like the Java Library Plugin; Gradle may expose dependencies via metadata/variants according to the plugin model.

**How to handle:** For reusable libraries, use `java-library` and declare `api`/`implementation` accurately. Do not expect Gradle to infer your API contract from source by auto-classifying undeclared dependencies.

### Issue 13 — Custom task writes directly to `build/classes/java/main`

**Cause:** Multiple producers writing to the same output folder make it hard for Gradle to track inputs/outputs accurately, breaking caching and task dependency modeling.

**How to handle:** Each task should have its own output, wired via Provider and appropriate source set/classpath; do not mutate `.class` files post-compilation without declaring a transform step.

### Issue 14 — Configuration cache is active yet `compileJava` still runs

**Cause:** Configuration cache only reuses **the configuration/task graph model**; task compilation still depends on inputs, ABI, and outputs.

**How to handle:** Analyze task outcomes and classpath snapshots separately; do not take configuration cache status as evidence of compile avoidance.

### Issue 15 — Incremental compiler compiles more files than expected

**Cause:** Inter-class dependency graph, constant usage, generated files, or broad-scope processors; Gradle may choose a safer broader recompile.

**How to handle:** Use `--info` and appropriate diagnostics, identify real ABI changes, and optimize module boundaries/processors. Do not expect a fixed file count for every build.

## 15. Reliable Gradle Performance Measurement Process

A small benchmark is easily skewed by cache, daemon warm-up, I/O, differing JDKs, and small class counts. To measure how much time compile avoidance actually saves:

1. Use the same Gradle Wrapper, JDK/toolchain, and plugin versions.
2. Build a successful baseline; save logs and task outcomes.
3. Re-run unchanged to confirm UP-TO-DATE behavior.
4. Edit **only one method body** in the dependency producer.
5. Run consumer `compileJava` with `--console=plain --info --no-build-cache`.
6. Record whether producer `JavaCompile` executed/was incremental and whether consumer `JavaCompile` stayed UP-TO-DATE.
7. Revert, change **only one public API signature**, and run again.
8. Record the ABI change and which consumers actually had to compile.
9. Repeat several times with sufficiently large sources, not just a single run subject to JIT/OS cache variance.
10. For larger investigations, use **Gradle Build Scan / Develocity** (if available and metadata sharing is allowed) to inspect task performance and invalidation causes.
11. Separate timings for configuration phase, dependency resolution, code generation, `JavaCompile`, and packaging.
12. Avoid generalizing results from a Java-only project to Kotlin/Android/Groovy builds.

**Important:** In a small lab, millisecond gains can be masked by startup overhead. What matters is learning **the right mechanism and the right outcome**, not an invented speed number.

## 16. Checklist for Reviewing Source or Dependency Changes

| Question | What to check |
|---|---|
| Did public/protected signatures change? | `javap`, source diff, API binary compatibility checker |
| Did compile-time constants change? | Public `static final` fields/consumer usage |
| Did API exposure change via `api`/`implementation`? | `:consumer:dependencies --configuration compileClasspath` |
| Did code only change method body/private implementation? | Gradle `JavaCompile` task outcomes, ABI snapshot behavior |
| Is there a new processor/generator? | `annotationProcessor` path and incremental metadata |
| Which task owns the source/resources? | `compileJava`, `processResources`, `jar`, `run` |
| Is the new `core` output used at runtime? | Runtime classpath, actual project dependency |
| Is the build cache masking results? | UP-TO-DATE vs FROM-CACHE, `--no-build-cache` |
| Are `clean`/`--rerun-tasks` present in the experiment? | Remove flags affecting up-to-date checks |
| Did compiler/JDK/Gradle change? | Wrapper, toolchain, and compiler arguments |
| Does CI test behavior changes? | Unit/integration tests, not just compilation |
| Does old consumer compile against new public API? | Source compatibility and ABI compatibility tests |
| Are there duplicate-class JARs or uncontrolled `fileTree`? | Runtime/compile classpath and JAR inspection |
| Do generated outputs have proper producer wiring? | Task outputs/Provider/`sourceSets` |
| Is tooling outside the Java Plugin verified? | Kotlin/Groovy/AGP-specific incremental model |

## 17. Practice Exercises

**Exercise 1.** `:core` changes `return "Hello"` to `return "Hi"` inside the method body of public `greet(String)`. `app` does not change source. Must `:app:compileJava` necessarily re-run?

**Exercise 2.** Why can `:core:compileJava` run while `:app:compileJava` stays UP-TO-DATE after the same change?

**Exercise 3.** What is the difference between **compile avoidance** and **incremental Java compilation**?

**Exercise 4.** Gradle prints `:app:compileJava FROM-CACHE`. Can you conclude the Java incremental compiler ran locally?

**Exercise 5.** Remove `:core:Greeter.greet(String)` leaving only `greet(String,String)`. Old `app` calls `greet("Lan")`. What is the expected compilation result?

**Exercise 6.** Why can editing a comment in Java source still cause producer `JavaCompile` to be considered for execution, even when the downstream compiler does not need to run?

**Exercise 7.** A library uses an external codec internally, and its public API returns only `String`. Should the codec dependency be declared `api` or `implementation` to minimize the consumer compile classpath?

**Exercise 8.** If a public method returns `com.example.contracts.Result` from dependency `contracts`, how should `contracts` be declared in `java-library`?

**Exercise 9.** Changing `public static final int VERSION=1` to `VERSION=2`; why might consumers need recompilation even though field type/name are unchanged?

**Exercise 10.** `app.run` prints new output even though `app.compileJava` was UP-TO-DATE. Why is there no contradiction?

**Exercise 11.** Processor code changes while library API/ABI is unchanged. Can the compiler still need to re-run? Why?

**Exercise 12.** A custom task changes resources and `jar` runs again. Must app `JavaCompile` necessarily run?

**Exercise 13.** Running `./gradlew clean --no-build-cache :app:compileJava` to measure compile avoidance across two change runs. What is the drawback of this method?

**Exercise 14.** When Gradle selects classes output from a project dependency instead of a JAR, can the downstream compiler still benefit from classpath ABI normalization?

**Exercise 15.** `:app` uses `java-library` library `:service` with `implementation project(':codec')`. When `:codec` changes an internal method body, must `app compileClasspath` always contain `:codec`?

**Exercise 16.** A Java module switches toolchain from 17 to 21. Why is it hard to use this run to evaluate compile avoidance for a method-body change?

**Exercise 17.** Changing a public generic signature while the erased descriptor stays similar. Should this always be treated as an implementation-only change?

**Exercise 18.** Distinguish source compatibility, binary compatibility, and behavioral compatibility using an example of an API or logic change.

**Exercise 19.** When seeing `NO-SOURCE` or `SKIPPED`, can you record "compile avoidance confirmed"?

**Exercise 20.** Propose a 5-step checklist proving a compile avoidance improvement using Gradle `--info` without cache.

### Suggested Answers

1. **Not necessarily.** If the ABI is unchanged, Gradle can avoid downstream compilation.
2. Producer source changed so its task has work; the consumer only inspects the ABI of dependencies on its compile classpath, so it may not need the compiler.
3. **Compile avoidance** can skip the entire downstream `JavaCompile` task; **incremental Java compilation** compiles only affected sources **when the task must run**.
4. **No.** FROM-CACHE means existing outputs were fetched from the cache.
5. **Compile error** because the single-parameter method no longer exists; this is an ABI-breaking change.
6. The producer's source input changed, so the producer task may process it; Javadoc/comments generally do not change the compiled public ABI, so downstream can remain UP-TO-DATE.
7. **`implementation`** if no codec types are exposed in the API.
8. **`api`** if `Result` is genuinely part of the public contract consumers need to compile against.
9. The Java compiler may inline compile-time constants in caller bytecode; changing the value can require recompilation.
10. The new runtime classes of `core` are used when the app runs; old `Main.class` still calls a valid public method signature.
11. **Yes.** Processor implementation affects generated code, which Gradle treats as a more sensitive input than ABI.
12. **No.** Resources typically affect `processResources`/`jar`/runtime, not necessarily the compile ABI.
13. `clean` deletes outputs/state; tasks must do more work, masking UP-TO-DATE capability. Use a successful baseline and retain build outputs when measuring.
14. **Possibly**, if Gradle JavaCompile handles classpath snapshots/normalization of producer outputs properly and no other factors interfere.
15. **No** under the standard `java-library` compile variant; `implementation` dependencies do not automatically leak into consumer `compileClasspath`.
16. JDK/toolchain/bytecode are different compiler inputs; the test fails to isolate a method-body change.
17. **No.** Generic/public API metadata can affect the Java compiler and Gradle ABI extraction.
18. Example of removing a method: consumer source fails to compile (source incompatibility), old bytecode may throw `NoSuchMethodError` (binary incompatibility); changing a method body while keeping the signature yet altering the result can be behavioral incompatibility.
19. **No.** `NO-SOURCE` means there are no sources; `SKIPPED` may result from a task condition, not necessarily ABI.
20. Pin Gradle/JDK, build a baseline, re-run unchanged, edit one method body, inspect `:core`/`:app:compileJava` outcomes with `--info --no-build-cache`; contrast with changing a public API signature.

## Official References

- [Gradle User Manual — The Java Plugin, Compilation Avoidance](https://docs.gradle.org/current/userguide/java_plugin.html): Java compile avoidance, ABI-compatible changes, annotation processor classpath.
- [Gradle User Manual — Improve the Performance of Gradle Builds](https://docs.gradle.org/current/userguide/performance.html): default incremental Java compilation and compile avoidance across Gradle versions.
- [Gradle User Manual — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, up-to-date checks, snapshot/fingerprint, and task validation.
- [Gradle User Manual — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): compile classpath ABI normalization and reusing JavaCompile results.
- [Gradle User Manual — Caching Java Projects](https://docs.gradle.org/current/userguide/caching_java_projects.html): compile avoidance, annotation processors, and build cache interaction.
- [Gradle User Manual — Gradle Optimizations](https://docs.gradle.org/current/userguide/gradle_optimizations.html): UP-TO-DATE/FROM-CACHE/NO-SOURCE task outcomes.
- [Gradle User Manual — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation`, ABI boundary, consumer compile/runtime classpaths.
- [Gradle User Manual — Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): compiler options, toolchains, and JavaCompile tasks.
- [Gradle DSL — CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html): `options.incremental`, encoding, `compilerArguments`, and annotation processing.
- [Gradle User Manual — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): inspecting `compileClasspath`/`runtimeClasspath` and `dependencyInsight` when needed.
- [Oracle JDK 17 — javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): Java compiler, classpath, source/bytecode, and options.

**Takeaway:** **Incremental Java compilation** reduces the number of source files the compiler must compile **when JavaCompile runs**. **Compile avoidance** uses the compile classpath's ABI to **skip consumer JavaCompile altogether** after implementation-only changes. **`java-library` `api`/`implementation`** keeps the compile API boundary clear, preventing cascading invalidation. **UP-TO-DATE** differs from **FROM-CACHE** and from incremental compilation. Measure the right project, right compiler inputs, and right task outcomes, and always test runtime behavior after changes.