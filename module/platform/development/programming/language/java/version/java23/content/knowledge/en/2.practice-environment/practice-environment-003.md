# Choosing the Right --release for Target Language and APIs

> **Chapter:** Practice Environment — **JAVA_VERSION_JAVA23**. This lesson shows how to use **`javac --release`** to select the exact **language level, bytecode version, and Java platform APIs** a program is allowed to use. The focus is learning Java 23 on an appropriate JDK while writing code that can compile and run on current JDKs without accidentally calling APIs newer than your deployment environment.

**Updated through November 2026:** `--release` remains **Oracle's recommended way** to compile for Java versions older than the running compiler; both the JDK 23 and JDK 27 `javac` manuals describe this clearly. `--release 23` guards against accidentally calling post-Java 23 APIs. Conversely, **JDK 23 is neither the newest JDK nor the current LTS release**: Oracle now offers JDK 27, while JDK 25 is the latest LTS release. When choosing a production environment, verify vendor support policies; target `23` only when compatibility genuinely requires Java 23. If the minimum floor is JDK 21, compile with `--release 21`; if the application runs solely on JDK 25 or 27, set the matching target.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how `--release N` controls **three layers**: syntax rules, class-file version, and Java N's **platform APIs**.
2. Choose `N` based on the **minimum runtime JDK** your application must support, rather than merely whatever JDK happens to be installed locally.
3. Distinguish `--release 23` from `--source 23 --target 23`, and understand the risk of **`NoSuchMethodError`** even when the class file has a valid major version.
4. Know why an older `javac` **cannot target a future release**.
5. Use `javac --help` to inspect the supported release range instead of assuming every newer JDK supports every historical release.
6. Compile and run a Java 23 program using **stabilized APIs** and inspect it with `javap -verbose`.
7. Deliberately write a **negative test** proving `Process.waitFor(Duration)` introduced in JDK 24 is rejected when targeting Java 23.
8. Know the limits of `--release` regarding dependencies, reflection, native libraries, annotation processors, and runtime behaviors.
9. Distinguish **standard** Java 23 features, such as Markdown Javadoc from **JEP 467**, from **preview** features requiring dedicated toolchains and flags.
10. Configure `maven.compiler.release` or `options.release` in Gradle and verify CI across multiple JDKs.
11. Troubleshoot `invalid target release`, `release version not supported`, `UnsupportedClassVersionError`, and missing-API errors.
12. Design a compatibility matrix aligned with actual support lifecycles to avoid retaining an obsolete Java runtime just for a lab exercise.

**Prerequisites:** Access to `javac`, `java`, and `javap` from a JDK. To demonstrate `--release 23`, use **JDK 23 or a newer JDK supporting target 23**; JDK 25/27 are typically suitable choices for learning and testing today. No external libraries, Gradle, or Maven are needed for the core examples.

## 2. Four Versions That Are Frequently Confused

When developing Java, a single machine may involve **four** distinct versions:

| Concept | Example | Meaning |
|---|---|---|
| **Compiler JDK** | `javac 27` | Tool actually compiling the source; determines the set of `--release` values accepted |
| **Source/language level** | `23` | Java syntax rules accepted |
| **Platform API level** | `23` | Java SE and JDK classes/methods/constructors **published in release 23** that source code may call |
| **Runtime JDK** | `java 23`, `java 25`, or `java 27` | JVM actually executing bytecode and providing libraries at deployment time |

**Common pitfall:** Running `javac MyApp.java` on a machine with JDK 27 and assuming the result will run on Java 23. Without `--release`, the compiler typically defaults to the **current release**.

~~~mermaid
flowchart TD
    A["JDK used for compilation<br/>e.g. javac 27"] --> B["javac --release 23"]
    B --> C["Java <= 23 syntax"]
    B --> D["Platform APIs present in Java 23"]
    B --> E["Java 23 class-file target<br/>major version 67"]
    C --> F["Artifact"]
    D --> F
    E --> F
    F --> G["Test on minimum JDK 23"]
    G --> H["Test on current deployment JDK"]
~~~

This diagram illustrates selecting a **compilation compatibility level**; it does not mean a binary using Java 23 APIs will **automatically** work on every newer JDK without testing, especially when removed APIs, modules, native libraries, or dependencies are involved.

### When Should You Choose Release 23?

- You need to **support running on a JDK 23 runtime** and want to prevent source code from accidentally calling Java 24+ APIs.
- You are building documentation or a library describing **standardized Java 23 APIs** and do not want examples depending on newer JDKs.
- You want to **compare Java 23 and Java 24 lessons** using reproducible positive and negative compilation cases.

If your application must run on **JDK 21**, choose `--release 21` instead of `23`. If a new application deploys on JDK 25 LTS, do not force `--release 23` just because the project previously studied Java 23.

## 3. Contract of javac --release

Syntax:

~~~shell
javac --release 23 Example.java
~~~

Per the Oracle `javac` manual, `--release N` performs **three things together**:

1. Compiles according to the **Java language rules** of release N, disallowing syntax introduced after N.
2. Produces `.class` files targeting Java N's **class-file version**.
3. Checks source code against the **publicly exported Java SE and JDK APIs for release N**, rather than the compiler JDK's newer APIs.

This is the key difference from setting only `-source` and `-target`.

### Checking Supported Releases

~~~shell
java --version
javac --version
javac --help
~~~

The `javac` help output documents `--release` and the **target versions actually supported by that compiler**. A JDK 23 compiler **cannot** use `--release 24` or `--release 27`. Newer compilers support a range of earlier releases, **not every historical version indefinitely**: do not hardcode an assumption that `--release 8` will remain supported in all future JDKs.

**Do not combine `--release` with `--source` or `--target` in the same invocation**: the `javac` manual specifies that these two configuration styles cannot be used together.

### Platform APIs Do Not Guarantee All Dependencies

`--release 23` restricts the **Java platform APIs**, not third-party libraries on your `-classpath` or `--module-path`. A library JAR can still:

- Be compiled with an overly new class-file target.
- Call Java 24+ APIs inside its own implementation.
- Rely on native libraries or reflection absent from the target runtime.
- Depend on optional JDK modules omitted from a production `jlink` image.

Therefore, `--release` is a **necessary condition**, not complete runtime compatibility testing.

## 4. How --release Differs from --source and --target

| Option | Checks syntax | Sets class-file target | Constrains JDK APIs to exact release |
|---|---|---|---|
| **`--release 23`** | **Yes** | **Yes** | **Yes** |
| `--source 23` | Yes | Does not guarantee desired target on its own | **No** |
| `--target 23` | Does not restrict source as expected on its own | Yes | **No** |
| `--source 23 --target 23` | Yes | Yes | **No** |
| No flags | Current compiler JDK | Current compiler JDK | Uses current compiler JDK APIs |

Before `--release`, developers had to combine `-source`, `-target`, and a matching **bootclasspath/system modules** for the target JDK. Misconfiguration easily produced classes with older bytecode calling newer methods. On Java 23/25/27 today, the direct and reliable option is **`--release N`**.

### Example: Bug Masked by source/target

A **JDK 24 or newer** compiler knows about `Process.waitFor(Duration)`, which was added in **Java 24**. If you compile:

~~~shell
# Run with javac from JDK 24+:
javac --source 23 --target 23 ProcessApiTrap.java
~~~

the compiler can accept this new method because it **links against JDK 24+ APIs**, yet the `.class` file still targets major **67** (Java 23). When actually run on JDK 23 and invoking that method, the code can fail with **`NoSuchMethodError`**.

By contrast:

~~~shell
# Also run with javac from JDK 24+:
javac --release 23 ProcessApiTrap.java
~~~

must **reject it at compile time**, because JDK 23 lacks the `Process.waitFor(Duration)` overload. Section 7 presents the concrete source code for this exercise.

**Rule:** If deploying on JDK 23, use `--release 23`; **never** replace `--release` with `--source 23 --target 23` merely because the resulting class file has the right major version.

## 5. Decision Table by Minimum Runtime

| Minimum supported runtime | Recommended compiler | `--release` | Guidance |
|---|---|---|---|
| Java 17 | Current JDK supporting target 17 | `17` | Avoid APIs/features added after Java 17 |
| Java 21 | JDK 21/25/27 supporting target 21 | `21` | Use stable APIs available in 21, e.g. virtual threads |
| **Java 23** | **JDK 23+ supporting target 23** | **`23`** | Lock APIs/syntax to Java 23; avoid preview in products |
| Java 24 | JDK 24+ supporting target 24 | `24` | Use standard Stream Gatherers and `Process.waitFor(Duration)` |
| Java 25 | JDK 25+ supporting target 25 | `25` | Suitable for apps running only on Java 25 LTS |
| Java 27 | JDK 27 | `27` | Use latest APIs when the product accepts its support lifecycle |

These compiler JDK examples are **suggestions**, not an exhaustive list of toolchains. Check `javac --version` and `javac --help` before choosing.

### Practical Priority Rules

1. Identify the **lowest runtime that will actually be supported**.
2. Confirm that dependencies, frameworks, and build plugins run on that runtime.
3. Set `--release` to the **lowest supported runtime**, not the publication date of a tutorial.
4. Raise `--release` only when your organization **deliberately drops support for the older runtime** and updates testing/deployment.
5. If you only need to run on JDK 25 LTS and not 23, do not retain an artificial API floor of 23 indefinitely.

**JDK 23 is an important learning milestone**, especially for Markdown Javadoc; there is no security or operational reason to deploy an out-of-support JDK just to keep the number 23.

## 6. Lab A: Program Using Stable APIs from Java 23 and Earlier

Create **`ReleaseFloorDemo.java`**:

~~~java
import java.util.List;

/// Demonstrates choosing the Java API level at compile time.
///
/// Uses **Markdown Javadoc**: the JDK 23+ javadoc tool
/// supports documentation comments starting with three slashes.
public class ReleaseFloorDemo {

    record Job(String name, int priority) { }

    public static void main(String[] args) {
        List<Job> jobs = List.of(
                new Job("build", 2),
                new Job("test", 3),
                new Job("deploy", 1)
        );

        // List.getFirst() exists since Java 21.
        Job first = jobs.getFirst();

        // Switch expressions were standardized before Java 23.
        String priorityLabel = switch (first.priority()) {
            case 1 -> "low";
            case 2 -> "medium";
            default -> "high";
        };

        System.out.println("first=" + first.name());
        System.out.println("priority=" + priorityLabel);
        System.out.println("count=" + jobs.size());
    }
}
~~~

**Which elements are used?**

- `record` was standardized in Java 16.
- `switch` expressions were standardized in Java 14.
- `List.getFirst()` (via Sequenced Collections) appeared in Java 21.
- **`///` Markdown documentation comments** are supported by `javadoc` since **Java 23 (JEP 467)**. This is a **documentation tool** change, not a Java runtime API call.

### Compiling and Running with Release 23

~~~shell
java --version
javac --version
javac --release 23 -encoding UTF-8 ReleaseFloorDemo.java
java ReleaseFloorDemo
~~~

Expected output:

~~~text
first=build
priority=medium
count=3
~~~

**Why is preview not needed?** Every API and syntax construct used in `ReleaseFloorDemo` was already final by Java 23. The `///` comments are handled by the current Javadoc tool.

### Lowering the Target to 21

On a compiler supporting Java 21:

~~~shell
javac --release 21 -encoding UTF-8 ReleaseFloorDemo.java
java ReleaseFloorDemo
~~~

**This program is still valid on Java 21**, because `List.getFirst` was added in Java 21. This illustrates that **the chapter title "Java 23" does not force a program to target release 23** when its core features existed earlier.

Separate note: `///` is simply a **comment** to `javac`; rendering Markdown Javadoc as Markdown documentation is performed by the **JDK 23+ `javadoc` tool**, **and `--release 21` does not turn a newer doclet into a Java 21 doclet**. If your product must generate Javadoc identical to a specific JDK release, test with **the exact `javadoc` tool** used for publishing.

### Lowering to 17 to See API Enforcement

~~~shell
# Negative compile test:
javac --release 17 ReleaseFloorDemo.java
~~~

The source calls `List.getFirst()`—an API added in Java 21—so `--release 17` must report an error such as **cannot find symbol `getFirst()`**. This is the intended API enforcement, not a compiler bug.

To genuinely support Java 17, rewrite the logic—for instance using `jobs.get(0)` **after checking that the list is non-empty**. `getFirst` also throws an exception on an empty list, so any replacement must preserve the application's error contract.

## 7. Lab B: Catching a Java 24 API When Targeting Java 23

Now create **`ProcessApiTrap.java`**:

~~~java
import java.time.Duration;

public class ProcessApiTrap {

    // Used only for compile checking; no need to spawn an actual process.
    static boolean waitUpToOneSecond(Process process)
            throws InterruptedException {
        return process.waitFor(Duration.ofSeconds(1));
    }
}
~~~

The method `Process.waitFor(Duration)` was added **in Java 24** (JDK-8336479). `Duration` itself has existed much longer: **the presence of the parameter type does not mean the overload existed in Java 23**.

### Testing with JDK 24 or Newer javac

~~~shell
# Negative compile: API does not exist in target 23.
javac --release 23 ProcessApiTrap.java
~~~

Expected: the compiler **cannot find an overload** of `Process.waitFor` taking `Duration`. A typical message looks like:

~~~text
error: no suitable method found for waitFor(Duration)
~~~

Exact wording may vary across compiler releases. Tests should check for a **non-zero exit code** and an error on the method call, rather than matching exact diagnostic text.

### Testing Target 24

~~~shell
javac --release 24 ProcessApiTrap.java
~~~

Expected: **compiles cleanly** on a compiler supporting release 24. No preview flag is required because `Process.waitFor(Duration)` is a standard API.

### Testing source/target: The Trap

~~~shell
# Using JDK 24+ javac:
javac --source 23 --target 23 ProcessApiTrap.java
~~~

Expected: this snippet may **compile without error**, even though the overload is absent in JDK 23, because `--source`/`--target` do not restrict the library APIs of the running compiler.

If a method like `waitUpToOneSecond` runs on JDK 23, reaching that call can cause the JVM to throw **`NoSuchMethodError`**. Delaying a compile-time error until runtime is precisely why `--release` should be used.

**Do not run this demo on JDK 23 and conclude JDK 23 is broken:** This source is a **negative example** calling a future API. If your product genuinely targets 23, switch to the pre-existing overload:

~~~java
import java.util.concurrent.TimeUnit;

// Inside a method that has a Process process:
boolean exited = process.waitFor(1, TimeUnit.SECONDS);
~~~

`waitFor(long, TimeUnit)` is a standard API still supported across JDK 23–27. Do not call it removed legacy API.

## 8. Checking Class-File Version with javap

`--release` also determines the generated class-file version. Common major versions:

| Java target | Class-file major version |
|---|---:|
| Java 17 | **61** |
| Java 21 | **65** |
| **Java 23** | **67** |
| Java 24 | **68** |
| Java 25 | **69** |
| Java 27 | **71** |

On a JDK with `javap`:

~~~shell
javac --release 23 ReleaseFloorDemo.java
javap -verbose ReleaseFloorDemo
~~~

In the output, find:

~~~text
major version: 67
~~~

Similarly, compiling with `--release 21` generates class-file major **65** when sources and APIs are valid for 21.

### What Class Version Tells You—and What It Does Not

- **Yes:** The minimum bytecode format version a JVM must understand to load the class.
- **No:** Proof that every Java API called actually exists on the target runtime, **if** you used `--source/--target` instead of `--release`.
- **No:** Verification that dependencies have compatible class versions.
- **No:** Proof that module configuration, certificate providers, native libraries, serialization, or OS dependencies are compatible.

For non-preview target `23` classes, running on a Java **23 or newer** JVM follows the expected compatibility path, yet you must still test on the **lowest supported runtime** and on the exact production runtime.

### Bytecode Too New Error

If you compile with JDK 27 **without `--release`** and run that class on Java 23, you can encounter:

~~~text
java.lang.UnsupportedClassVersionError:
  ... has been compiled by a more recent version of the Java Runtime
~~~

That is **bytecode incompatibility**. It is **different** from `NoSuchMethodError` (where the class loads, but the called method is missing at runtime).

## 9. Special Rules for Java 23 Preview Features

Java 23 introduced or iterated on several non-final features. **Preview is not an independent `--release` target.**

On an actual **JDK 23**, if source code genuinely uses a **preview language/VM feature provided in release 23**, you must compile and run with:

~~~shell
# Only for sources using JDK 23's own previews:
javac --enable-preview --release 23 PreviewExample.java
java --enable-preview PreviewExample
~~~

`PreviewExample.java` here is a **placeholder**, not a file created in this lesson. Use this command only for preview features belonging to a **JDK 23 JEP** you intentionally want to test, not for `ReleaseFloorDemo` or finalized APIs.

### You Cannot "Re-enable Preview 23" on JDK 27

A command like the following **is not a supported upgrade path**:

~~~shell
# Misguided command on JDK 27:
javac --enable-preview --release 23 PreviewExample.java
~~~

`javac`'s `--enable-preview` flag **applies only to previews of the running compiler's own release**. To test **Java 23** previews, use a real **JDK 23** toolchain in an isolated, controlled environment; to upgrade a product to 25/27, read the newer JEPs and **migrate to the current APIs/syntax** rather than retaining old preview binaries.

### Preview Bytecode Is Strictly Release-Bound

Classes using a Java 23 preview may be marked:

~~~text
major version: 67
minor version: 65535
~~~

Per the JVM Specification, a Java 23 preview class file **cannot be loaded on any other JDK**, even when `--enable-preview` is enabled on that other JDK. This differs from **standard** Java 23 class files with minor version `0`, which are designed to run on newer runtimes under general compatibility rules.

**Long-term choice:** Do not ship a multi-JVM library containing JDK 23 preview class files. By 2026, prefer the **supported final version** of a feature—for example, Stream Gatherers finalized in **JDK 24 (JEP 485)**, instead of keeping JDK 23's preview `JEP 473`.

## 10. Separate Example for Java 23 Markdown Javadoc

**JEP 467 — Markdown Documentation Comments** was standardized in **JDK 23**. A class may look like:

~~~java
/// **Filter** used to normalize names.
///
/// - Accepts an input string.
/// - Returns the string without leading/trailing whitespace.
///
/// @param name the name to normalize
public record NormalizedName(String name) {

    public NormalizedName {
        name = name.strip();
    }
}
~~~

Create `NormalizedName.java` and generate docs with a **JDK 23+ Javadoc** tool:

~~~shell
javadoc -d docs NormalizedName.java
~~~

`///` is **Javadoc comment syntax** parsed as CommonMark by the newer doclet, requiring no `--enable-preview`. This example **uses no Java 24+ APIs**.

### Why --release Does Not Replace Choosing the Javadoc Tool

- `javac --release 23` controls the **language, classfile, and APIs** of compiled sources.
- `javadoc` is a **documentation generator**: rendering `///` depends on the doclet version.
- `--release` does not install JDK 23, nor does it force every build tool to run the `javadoc` version you assume.
- When publishing documentation in a multi-JDK project, verify the **JDK toolchain for the Javadoc task** separately.

This is a distinction between a **stabilized JDK 23 tool** and **Java 23 runtime APIs** that learners often overlook.

## 11. Reading java and javac Versions Correctly

Multiple JDKs can be installed on the same machine. A very common pitfall is `java --version` printing one release while `javac --version` prints another.

~~~shell
java --version
javac --version
javac --help
~~~

On Bash/Linux/macOS:

~~~bash
command -v java
command -v javac
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
~~~

On Windows PowerShell:

~~~powershell
Get-Command java
Get-Command javac
Write-Output "JAVA_HOME=$env:JAVA_HOME"
~~~

**Do not assume `JAVA_HOME` always determines both `java` and `javac`**: `PATH` ordering, IDEs, build daemons, wrappers, and containers can pick different toolchains.

### Verification Principles

| Question | How to verify |
|---|---|
| Which compiler version is this? | `javac --version` |
| Which runtime version is this? | `java --version` |
| Does the compiler support target N? | `javac --help` |
| What major version does the class file have? | `javap -verbose MyClass` |
| Which compiler does the build tool use? | Build tool toolchain report / build logs |
| Which JDK runs the production container? | Run `java --version` **inside that exact image/container** |
| Does it run on the lowest supported JDK? | Execute the artifact/integration suite on that exact runtime |

**Do not rely on folder names or generic Docker image tags** when strict reproducibility is required: record the vendor, full version, architecture, and image digest when needed.

## 12. Maven: Configuring the Supported API Floor

When using the Maven Compiler Plugin, projects typically declare the target using **`maven.compiler.release`**.

Example partial `pom.xml`:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>release-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
~~~

**This is a configuration template**, not a complete tested Maven project. Depending on your Maven and plugin versions, you may also need dependency/plugin versions and a JDK toolchain configuration.

### Why Not Set Only source and target?

~~~xml
<!-- Not preferred for projects that must lock Java 23 APIs: -->
<maven.compiler.source>23</maven.compiler.source>
<maven.compiler.target>23</maven.compiler.target>
~~~

These two properties map to `--source`/`--target`, **which do not lock Java platform APIs** like `maven.compiler.release`. With a JDK 27 compiler, the project could accidentally compile calls to Java 24+ APIs into class version 23.

### Two Factors You Must Verify

1. Which JDK's `javac` is Maven / Compiler Plugin actually using? `JAVA_HOME`, `toolchains.xml`, Maven daemon, or the IDE can affect it.
2. Which **JDK runs the test runner**? Tests passing on JDK 27 do not prove the artifact works on JDK 23.

**Do not treat Maven compiler release as a runtime switch**: it neither downgrades the JVM running Maven nor downloads runtimes for tests.

## 13. Gradle: Toolchain and options.release Are Separate Concepts

Example `build.gradle.kts` for a Java project:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.encoding = "UTF-8"
}
~~~

This illustrates a **JDK 27 compiler toolchain**, while targeting **Java 23 source/API/class files**. There is no conflict: a newer compiler can use `--release` to produce artifacts for an older runtime if that compiler supports the target.

**Do not confuse:**

- `java.toolchain.languageVersion`: selects the **JDK used for compilation and configured build tools**.
- `options.release`: selects the **source/API/bytecode level** of the `JavaCompile` task.
- The JVM running the Gradle daemon, the JVM running tests, and the production JVM are **distinct settings** that must be verified separately.

If you only support JDK 25 LTS, set `options.release.set(25)`; if you must support Java 21, set `21`. Do not keep `23` merely from copying an example.

### Do Not Rely Only on a Green Build

A Gradle build passing with toolchain 27 and release 23 **does not prove** third-party dependencies support Java 23. Run `test` and integration suites on the minimum runtime, or configure a test matrix covering the corresponding JDKs.

## 14. Testing on Both the Minimum Runtime and Newer Runtimes

A solid build distinguishes:

- **Compile floor**: source code cannot call APIs newer than the target.
- **Runtime floor**: the artifact and dependencies actually run on the minimum JVM.
- **Runtime current**: the same artifact works on the JVM used in active deployment/operations.
- **Preview policy**: production artifacts contain no class files tied to old previews.

~~~mermaid
flowchart TD
    A["Define minimum supported Java"] --> B["Select current javac"]
    B --> C["javac --release N"]
    C --> D{"Compile succeeded?"}
    D -->|"No"| E["Fix syntax/APIs newer than N<br/>or intentionally raise minimum runtime"]
    D -->|"Yes"| F["Verify classfile major / dependencies"]
    F --> G["Run tests on lowest runtime"]
    G --> H{"Functional/integration tests pass?"}
    H -->|"No"| I["Fix dependency, module, native,<br/>or runtime assumptions"]
    H -->|"Yes"| J["Run next on current deployment JDK"]
    J --> K["Record CI results and release"]
~~~

### Example Matrix

| Build/Runtime | Expected | Meaning |
|---|---|---|
| JDK 27 compiler, `--release 23`, stable source | Compiles successfully | Language/platform APIs locked to 23 |
| JDK 23 runtime, stable target 23 artifact | Runs if dependencies and config are compatible | Verifies runtime floor |
| JDK 27 runtime, target 23 artifact | Usually runs; still must test | Catches regressions on VM upgrade |
| JDK 27 compiler, `--release 21`, code uses `List.getFirst` | Compiles successfully | API available since Java 21 |
| JDK 27 compiler, `--release 17`, code uses `List.getFirst` | Compile fails | API absent in 17 |
| JDK 27 compiler, `--release 23`, code calls `Process.waitFor(Duration)` | Compile fails | API added in 24 |
| JDK 27 compiler, `--release 24`, code calls `Process.waitFor(Duration)` | Compiles successfully | Platform API present in 24 |
| JDK 23 compiler, `--release 24` | Compile fails | Compiler unaware of future release |

**Support source note:** JDK 23 is a past release; if no vendor-supported JDK 23 runtime is available, use an appropriate test environment or consider **raising the minimum runtime**. Never deploy an unpatched JDK into production just to tick a box in a table.

## 15. Command-Line Testing in Bash and PowerShell

### 15.1. Bash (Linux/macOS)

Place the example Java files in a practice directory:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

java --version
javac --version

# Positive test.
javac --release 23 -encoding UTF-8 ReleaseFloorDemo.java
java ReleaseFloorDemo

# Negative test: JDK 24+ must reject an API added in Java 24
# when targeting 23.
if javac --release 23 ProcessApiTrap.java; then
    echo "ERROR: release 23 accepted API introduced in Java 24"
    exit 1
else
    echo "PASS: newer API rejected by --release 23"
fi
~~~

**Precondition:** This script uses a **JDK 24 or newer compiler supporting release 23**. With a JDK 23 compiler, the negative test also fails because the API does not exist in the compiler, though it will not demonstrate the `--source/--target` difference of a newer compiler.

If you have separate tests running on JDK 23, execute them in an **isolated test job/container** per support policy without mixing legacy runtimes onto production hosts.

### 15.2. Windows PowerShell

~~~powershell
java --version
javac --version

javac --release 23 -encoding UTF-8 ReleaseFloorDemo.java
if ($LASTEXITCODE -ne 0) {
    throw "Expected release 23 compilation to succeed"
}

java ReleaseFloorDemo
if ($LASTEXITCODE -ne 0) {
    throw "ReleaseFloorDemo failed"
}

javac --release 23 ProcessApiTrap.java
if ($LASTEXITCODE -eq 0) {
    throw "Unexpected: Java 24 API accepted for release 23"
}

Write-Output "PASS: Java 24 API rejected for target 23"
~~~

**The negative command intentionally produces a non-zero exit status**; never attach it to production startup scripts. Across PowerShell versions, check `$LASTEXITCODE` for external programs rather than relying solely on `$?`.

## 16. Rules for Handling Previews When Upgrading Java 23 → 25/27

### Features by Version

| Example | Status in Java 23 | Current Status to Know |
|---|---|---|
| **Markdown Javadoc `///` (JEP 467)** | **Final/standard** since JDK 23 | Still supported on JDK 25–27, no preview needed |
| **Stream Gatherers** | **Second Preview — JEP 473** | **Final in JDK 24 — JEP 485** |
| **Other JDK 23 preview features** | Usable only with JDK 23 and `--enable-preview` for matching JEPs | Consult current JEP/release notes; may have changed or been withdrawn |
| **Records, pattern matching for switch, virtual threads** | Standardized before JDK 23 | Usable without preview if `--release` is high enough |

### Version Selection Rules

1. Use **finalized APIs** when building new applications.
2. Do not leave `--enable-preview` JVM/compiler flags in releases merely because an older Java 23 guide required them.
3. If you have JDK 23 preview code, **migrate the source** to the supported API status of the target JDK and recompile.
4. Confirm `javadoc`, IDE language levels, and annotation processors match, not just `javac`.
5. Never rely on running preview class files cross-release: they are strictly bound to the Java release that compiled them.

**Do not extrapolate from `--release 23` that every preview ever present in Java 23 can be enabled automatically.** For production work in 2026, stick to stable APIs and maintained toolchains.

## 17. What --release Does NOT Guarantee

| What `--release` does | What requires separate testing |
|---|---|
| Restricts Java syntax | Runtime behavior, performance, GC, CPU quotas |
| Constrains class-file target | Whether third-party JARs contain newer bytecode |
| Constrains platform Java APIs | Reflection, JNI/FFM, native libs, and providers |
| Prevents code from calling post-target APIs at compile time | Whether runtime libraries use newer APIs internally |
| Supplies target API signatures | Whether a `jlink` runtime image contains all needed modules |
| Helps catch Java 24-only methods under target 23 | Whether container/OS has required files, network, charsets, certificates |
| Sets the target for compiled sources | Whether plugins/annotation processors run on the compiler JDK |
| Prevents new code from using future syntax | Security support status of an end-of-life JDK release |

### Specifically for Dependencies

A JAR with classfile major `67` can still:

- Use reflection to look up a method that exists only in Java 24.
- Depend on a native library missing from the target machine.
- Use a JDK-specific module absent from a custom runtime.
- Attempt to load an implementation class built for a newer JDK.
- Sign/encrypt using a provider or algorithm unsupported by a JDK 23 runtime.

**Never treat `--release` as certification that an entire application is compatible; it verifies only the compiler side under published contracts.**

## 18. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `error: release version 23 not supported` | `javac` from an older JDK than 23 or compiler does not support target 23 | Check `javac --version`/`--help`; select an appropriate JDK toolchain |
| `invalid target release: 23` | Toolchain/plugin invokes too old a compiler or misconfigured build | Choose a compiler supporting the target; check Maven/Gradle JVM |
| `no suitable method found for waitFor(Duration)` with `--release 23` | Expected: method exists only since JDK 24 | Use `waitFor(long, TimeUnit)` or raise the minimum target |
| `--release 23` combined with `--source 23` fails | The two options cannot be combined | Keep only `--release 23` |
| `UnsupportedClassVersionError` on Java 23 | Class compiled for a target newer than 23 | Recompile with `--release 23`; inspect dependencies |
| `NoSuchMethodError` on Java 23 despite major 67 bytecode | `--source/--target` did not lock Java platform APIs, or dependency mismatch | Use `--release` and test the runtime floor |
| `NoClassDefFoundError` on smaller JDK | Missing dependency/module, custom runtime | Check classpath/module path and `jlink` image |
| `package sun.* is not visible` | Calling JDK internals outside contract | Refactor to public APIs; do not bypass `--release` with `--add-exports` |
| JDK 23 preview code fails to compile on JDK 27 | Preview changed/removed and old previews cannot be enabled | Migrate source to final features on the newer JDK |
| `UnsupportedClassVersionError` despite `--enable-preview` | Preview class file belongs to another release | Recompile on the target JDK; do not reuse binaries |
| Markdown Javadoc fails to render | `javadoc` too old or build task uses a different doclet | Use JDK 23+ `javadoc`; inspect configuration |
| `List.getFirst()` fails with `--release 17` | API added in JDK 21 | Use a Java 17-compatible API or raise the floor |
| Maven/Gradle build passes, production fails | Tests ran on a higher JDK than minimum, or incompatible dependencies | Configure CI matrix to run on the minimum runtime |
| `javap` reports major 67 yet runtime still fails | Major checks bytecode format only, not all methods/dependencies | Check Java API links, runtime logs, and JARs |
| `java --version` and `javac --version` disagree | Different PATH/JAVA_HOME/toolchains | Specify JDK tools and runtime image explicitly |
| `--release 23` fails on a future JDK | Compiler dropped support for older target release | Use a maintained toolchain supporting the target or raise runtime floor |

## 19. Release Selection Checklist for Real Projects

### Before Compiling

- [ ] Confirmed the **actual minimum runtime** that must be supported.
- [ ] Checked **JDK vendor/build** of `javac`, not only `java`.
- [ ] Ran `javac --help` to confirm the compiler accepts the target release.
- [ ] Chose **`--release N`** instead of only `--source N --target N`.
- [ ] Did not enable preview unless the app uses an active preview feature.
- [ ] Checked dependency versions, bytecode levels, and plugin requirements.
- [ ] For `javadoc`, selected a tool supporting `///` Markdown when documentation uses that feature.

### After Compiling

- [ ] Used `javap -verbose` to verify major version on representative modules/classes.
- [ ] Ran **unit/integration tests on the lowest runtime** required by support policy.
- [ ] Also ran tests on the current deployment JDK to catch regressions.
- [ ] Verified reflection, native libs, JDK-specific modules, and security providers.
- [ ] Ran negative compile tests for APIs newer than the floor (e.g., `Process.waitFor(Duration)`).
- [ ] For previews, verified no preview class files exist in multi-runtime artifacts.
- [ ] Recorded CI results including **vendor/full JDK build**, classfile target, and test matrix.

### Before Releasing

- [ ] Do not promise "Java 23 support" without the ability to test and maintain that runtime.
- [ ] Have a plan to raise the minimum JDK when older releases go out of support.
- [ ] Distinguish the **JDK used to build** from the **JDK running the product**.
- [ ] Never use `--release` to mask an incompatible runtime dependency.
- [ ] Evaluate SLOs and security on the final deployment runtime.

## 20. Practice Exercises

1. **Three control layers:** Explain in your own words why `--release 23` is stricter than `--source 23 --target 23`.
2. **Baseline:** Run `ReleaseFloorDemo.java` with `--release 23`. Record the output.
3. **Target 21:** Compile the same code with `--release 21`. Why is it still valid?
4. **Target 17:** Run a negative compile with `--release 17`. Identify the rejected method and the Java version that introduced it.
5. **API trap:** Compile `ProcessApiTrap.java` with `--release 23` on JDK 24+. Explain the cause of the error.
6. **Switching target:** Run `--release 24` on `ProcessApiTrap.java`. Which API milestone changed?
7. **Source/target trap:** Use `--source 23 --target 23` on `ProcessApiTrap.java`. Why can successful compilation cause a runtime error on JDK 23?
8. **Classfile:** Use `javap -verbose` to compare majors 65 and 67 for the same source valid on both targets.
9. **Preview:** Explain why `--enable-preview --release 23` is valid only on JDK 23 and why binaries should not be carried directly to JDK 27.
10. **Javadoc:** Generate HTML docs from `///` using JDK 23+ `javadoc`; distinguish a tool change from a Java platform API.
11. **Toolchain:** On a machine with multiple JDKs, inspect `java`, `javac`, `JAVA_HOME`, and PATH. Why might they disagree?
12. **Maven:** Configure `maven.compiler.release=23` and verify whether the test JVM matches the lowest target.
13. **Gradle:** Configure a JDK 27 toolchain with `options.release=23`. Explain what each setting controls.
14. **Dependency:** A library has bytecode major 71. Can a target 23 app use it on JDK 23? How must the library be changed?
15. **Reflection:** A library uses `Class.forName` to invoke a Java 24 API. Why might `--release 23` miss it?
16. **CI:** Design a build matrix with one newer compiler JDK and at least two valid runtime JDKs. Include a negative compile test.
17. **Raising the floor:** A product no longer supports Java 23 runtime and has moved to JDK 25. Should you keep `--release 23`? List pros and cons.
18. **Currency review:** Classify `///` Javadoc, Stream Gatherers, and Java 23 previews according to their status in 2026.

**Completion criteria:** You can select **`--release` based on the minimum runtime JDK**, explain syntax/classfile/API constraints, prove `--release 23` blocks `Process.waitFor(Duration)` (a Java 24 API), distinguish Java 23 previews from standard APIs, and set up **compile + runtime** verification.

## 21. Official and Valid References

1. Oracle, [`javac` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `--source`, `--target`, API restrictions, and supported target range.
2. Oracle, [`javac` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release` still recommended; current compiler interface.
3. Oracle, [Preparing for Migration — JDK 23](https://docs.oracle.com/en/java/javase/23/migrate/preparing-migration.html) — preferring `--release` over `-source/-target`.
4. Oracle, [Preparing for Migration — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — choosing toolchains and auditing upgrades.
5. OpenJDK, [JEP 247: Compile for Older Platform Versions](https://openjdk.org/jeps/247) — technical basis of `--release`.
6. Oracle, [Preview Features — Java 23](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html) — previews require matching JDK at compile and runtime.
7. Oracle, [Preview Features — Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — current preview rules.
8. Oracle, [Java Virtual Machine Specification §1.5.1 — Java 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html) — preview classfile minor 65535 and runtime release binding.
9. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — Markdown Javadoc finalized in JDK 23.
10. Oracle, [Markdown in Documentation Comments — JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — `///` syntax and Markdown Javadoc.
11. Oracle, [`Process` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Process.html) — `waitFor(Duration)` marked `Since: 24`.
12. OpenJDK, [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — gatherers API finalized in JDK 24, no preview needed.
13. Oracle, [Java Downloads](https://www.oracle.com/java/technologies/downloads/) — verifying current JDKs and available LTS releases.
14. Oracle, [`javap` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javap.html) — inspecting class-file metadata with `-verbose`.
15. Oracle, [`List` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html) — `getFirst()` in `SequencedCollection` since Java 21.
16. Oracle, [`java` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — running classes, source-file mode, and preview.

> **Remember:** `javac --release N` enforces **Java N syntax + Java N classfile target + Java N platform APIs**, making it safer than `--source N --target N` when building artifacts for older JVMs. For Java 23 lessons, **`--release 23`** catches Java 24-only APIs at compile time; however, if your product only needs Java 21 at minimum or has already moved to Java 25, set that exact floor. **Markdown Javadoc from Java 23 is a standard feature; Java 23 preview binaries cannot be carried unchanged to newer JDKs.**
