# Looking Up Deprecated or Removed APIs in the Target JDK

## 1. Learning objectives

When upgrading an application from Java 17 to Java 21, 24, 25, or a newer JDK, **code that still compiles** does not necessarily mean **every API is still recommended**. Conversely, an API marked `@Deprecated` has not necessarily been removed from the current runtime. To reach an accurate conclusion, you must check against the **target JDK version**, not just the JDK running on a developer workstation.

This lesson walks through a workflow that remains applicable to modern Java:

1. Distinguish **deprecated**, **deprecated for removal**, and **removed**.
2. Look up **Deprecated API** and **Removed APIs** Javadocs by version.
3. Use `javac -Xlint:deprecation,removal` to inspect **source code**.
4. Use `jdeprscan` to scan deprecated Java SE API calls in **compiled classes/JARs**.
5. Use `javac --release N` or the target JDK's `javac` to catch **APIs that no longer exist**; `jdeprscan` does not replace this step.
6. Use `jdeps` and target-runtime tests to verify dependencies, modules, reflection, and compatibility.
7. Triage warnings by priority and write replacements **without legacy APIs**, preserving business behavior.
8. Integrate these checks into CI/CD without unintentionally changing the release's minimum runtime.

**Principle:** JDK 17 documentation describes the state in Java 17; JDK 25 documentation describes the state in Java 25. Do not treat “deprecated since year X” as proof that an API still exists or has been removed in a different JDK.

## 2. Three completely different states

| Status | Meaning for source/runtime | Checked with | Engineering decision |
| --- | --- | --- | --- |
| **Ordinary deprecation** | API may still exist, but continued use is discouraged | Javadoc, `-Xlint:deprecation`, `jdeprscan` | Plan migration to the recommended API |
| **Deprecated for removal** | API is marked with **intent to remove** in a future release | `@Deprecated(forRemoval=true)`, `-Xlint:removal`, `jdeprscan --for-removal` | Prioritize removing dependency early; do not wait for broken builds |
| **Removed** | API is **no longer provided** in the target JDK; direct calls can fail compile or runtime link | Removed APIs guide, target Javadoc, compile/test with target JDK | Must fix code/dependencies or change target JDK |

**Remember:**

- `@Deprecated` **does not delete** a class/method/constructor.
- `forRemoval=true` is **intent**, **not a guaranteed removal schedule in the very next JDK**.
- An API removed in the target JDK is no longer a compilable member under modern APIs; therefore **do not assume absence from a deprecation list means safe**.
- From a compatibility perspective, distinguish failures from **JDK APIs** vs **third-party libraries**, JDK internal APIs, or runtime configuration changes.
- Legacy APIs in this lesson appear only inside **negative audit samples** to learn detection and migration; **they are not recommended APIs for new applications**.

### Real release examples

- `java.util.Date.getYear()` is ordinarily deprecated; new code should use `java.time` with an explicit timezone choice.
- Constructor `new Integer(int)` is deprecated **for removal** on tested JDKs; new code uses `Integer.valueOf(int)` or intentional autoboxing.
- `java.lang.Thread.resume()` was **removed in JDK 23**, so it cannot be used when targeting JDK 24; there is no “just rename it” replacement—synchronization/thread-control protocols must be redesigned.

These statuses were verified against JDK 24 and Oracle's Removed APIs documentation; when a project targets another JDK, always consult the **exact documentation for that target version**.

## 3. Understanding the @Deprecated annotation accurately

Since JDK 9, `java.lang.Deprecated` has two important elements:

~~~java
@Deprecated(since = "17", forRemoval = true)
~~~

This is an **annotation syntax example**, not advice to mark APIs deprecated arbitrarily.

- `since`: **the release in which the API was first marked deprecated**, **not** when it was added and **not a guaranteed removal date**.
- `forRemoval=false`: at the time of marking, the API is discouraged with **no specific intent to remove it yet**.
- `forRemoval=true`: the API is **subject to removal** in a future Java release; callers should avoid relying on it.
- There is no rule guaranteeing an API with `forRemoval=true` will be removed in the immediately following JDK.
- `@Deprecated` has runtime retention, yet source/binary analysis tools and **target-version Javadoc** are usually more practical than writing custom reflection scanners.

Javadoc also has a tag:

~~~java
/**
 * @deprecated Reason and migration path to replacement API.
 */
@Deprecated(since = "17", forRemoval = false)
public void oldMethod() {
    // Illustrative snippet of an application-defined API.
}
~~~

**Distinction:** `@Deprecated` is the annotation used by the compiler/tools; `@deprecated` in Javadoc explains **why** and **what to use instead**. The two complement each other.

### Not every deprecation has a direct 1:1 name swap

An API may be deprecated due to security flaws, performance, ambiguity, poor design, or changed operational semantics. Replacing an old method with a new one **can change semantics**: timezones, return values, null handling, ordering, exceptions, permissions, or concurrency.

Therefore, beyond finding a “replacement”, inspect the **new contract**, edge cases, and regression tests.

## 4. First step: identify the exact JDK version being analyzed

Before reading warnings or running scanners:

~~~bash
java -version
javac -version
jdeprscan --version
jdeprscan --help
~~~

These commands can come from **different JDKs** if PATH is configured inconsistently. On Windows PowerShell:

~~~powershell
(Get-Command java).Source
(Get-Command javac).Source
(Get-Command jdeprscan).Source
~~~

On Linux/macOS:

~~~bash
command -v java
command -v javac
command -v jdeprscan
~~~

If you need to scan **Java 25 APIs**, use a new enough `jdeprscan` and check its `--help` for `--release 25` support. A JDK 24 `jdeprscan` cannot magically inspect **Java 25** deprecation metadata just by forcing an unsupported option.

If a project uses Maven, Gradle, or CI toolchains, determine the JDK of the **actual build job and test job**, rather than relying on the JDK shown in one developer's IDE.

## 5. Looking up Javadoc Deprecated API by version

Oracle publishes a **Deprecated API list** per major JDK:

- JDK 17: https://docs.oracle.com/en/java/javase/17/docs/api/deprecated-list.html
- JDK 21: https://docs.oracle.com/en/java/javase/21/docs/api/deprecated-list.html
- JDK 24: https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html
- JDK 25: https://docs.oracle.com/en/java/javase/25/docs/api/deprecated-list.html
- JDK 26: https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html

The page usually separates **Terminally Deprecated Elements** (marked for removal) from other deprecated elements. For each entry, click through to check:

1. Which module/package/class the API belongs to.
2. Whether the annotation specifies `since` and `forRemoval`.
3. The deprecation rationale in Javadoc.
4. The recommended replacement API—if any.
5. Behavioral differences or constraints.
6. Method/constructor names and parameter types; avoid confusing overloads.

**Compare at least two versions:** your existing baseline and the target upgrade JDK. For example, migrating Java 17 → 25, read both the 17 **and** 25 deprecated-list pages. An API may have been deprecated after 17, so builds on Java 17 never saw a warning.

**Do not infer “API not in 25's deprecated-list = API is fine”.** It might already be **removed**, moved to another status, be JDK-specific/non-Java SE, or fall outside scanner support. When not found, inspect the **class API documentation**, the **Removed APIs** list, migration/release notes, and test with the target JDK compiler.

## 6. Checking Removed APIs and migration notes

The Oracle Migration Guide includes a **Removed APIs** page:

- JDK 25: https://docs.oracle.com/en/java/javase/25/migrate/removed-apis.html
- JDK 26: https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html

This is where to check **which Java SE APIs were actually deleted** by release. For example, JDK 25 documentation records:

- JDK 21: class `java.lang.Compiler` removed.
- JDK 22: method `Thread.countStackFrames()` removed.
- JDK 23: methods `Thread.resume()` and `Thread.suspend()` removed, along with corresponding thread group APIs.
- JDK 24: several legacy fields, such as `javax.naming.Context.APPLET`, removed.

These names exist only to recognize **incompatibilities when upgrading JDKs**. Never use removed APIs when writing new business code.

**Note:** a JDK's Removed APIs list typically focuses on Java SE APIs removed in the releases covered by that guide. For a specific JDK vendor, also read **vendor release notes, relevant JEPs, JVM option changes, module changes, and native behavior**. Those changes can cause runtime failures even if a Java SE API was never marked deprecated.

### Why check both Deprecated and Removed?

- Deprecated list answers: “**Which APIs are warned about** in this version?”
- Removed APIs answers: “**Which Java SE APIs are gone** in this version compared to before?”
- `javac --release <target>` or the target JDK compiler answers: “**Does my source still satisfy the target's compiler/type checker?**”
- Runtime tests answer: “**Does the artifact actually execute cleanly on the target runtime?**”

No single source answers everything completely.

## 7. Enabling warnings when compiling source

Use two distinct lint categories:

~~~bash
javac --release 17 -Xlint:deprecation,removal \
  -encoding UTF-8 -d out AuditOnly.java
~~~

Meaning:

- `--release 17`: Java 17 language, JDK API, and class format target.
- `-Xlint:deprecation`: reports calls to **ordinarily deprecated** APIs.
- `-Xlint:removal`: reports APIs **marked for removal**.
- `-encoding UTF-8`: reads the source file as UTF-8.
- `-d out`: writes class files into the output folder.

On modern JDKs, **removal** warnings are often enabled by default, whereas `-Xlint:deprecation` shows exact call sites rather than only a summary count.

### Turning warnings into errors with -Werror when ready

~~~bash
javac --release 17 -Xlint:deprecation,removal -Werror \
  -encoding UTF-8 -d out AuditOnly.java
~~~

`-Werror` turns **any emitted warning** into a build error, not just deprecation warnings. Use it only on clean codebases with clear CI policy.

A sensible rollout:

1. Enable lint and gather the warning inventory first.
2. Triage real issues, priorities, and external libraries.
3. Migrate and run regression tests.
4. Once a module/repo is clean, enable `-Werror` in appropriate scope to prevent regressions.

**Do not silence all warnings with `@SuppressWarnings("deprecation")` or `@SuppressWarnings("removal")`** without documenting the reason and risk. Suppression hides diagnostics; **it does not restore a removed API**.

## 8. Negative audit example verified on JDK 24

This section **intentionally contains two calls that must not be used in new code** to prove tools detect different deprecation levels. Never reuse this class in production systems.

Create **`AuditOnly.java`**:

~~~java
import java.util.Date;

public class AuditOnly {
    static int oldYear(Date date) {
        return date.getYear();
    }

    static Integer obsoleteBoxing(int value) {
        return new Integer(value);
    }
}
~~~

Compile to observe warnings:

~~~bash
javac --release 17 -Xlint:deprecation,removal \
  -encoding UTF-8 -d out AuditOnly.java
~~~

On Azul OpenJDK 24.0.2, compilation **succeeds** yet emits two warnings:

~~~text
warning: [deprecation] getYear() in Date has been deprecated
warning: [removal] Integer(int) in Integer has been deprecated and marked for removal
2 warnings
~~~

These are the **three core lines of real output**. The compiler also prints file paths, caret positions, and source excerpts; formatting details vary by machine/JDK.

Why did compilation PASS? `@Deprecated` **does not forbid** calling an API that still exists. By default, warnings are not errors. Adding `-Werror` causes the build to fail while warnings remain.

### Reading the output accurately

- `Date.getYear()`: ordinary deprecation; do not assume it will be removed in the next release.
- `Integer(int)`: deprecated for removal; replace with `Integer.valueOf(value)` or autoboxing.
- Look at **actual calls in source**, not just class types. For example, `java.util.Date` is not removed, yet many methods on it are deprecated.
- If source belongs to a third-party dependency, do not edit files inside build caches; upgrade the dependency version or contact the maintainer.

**Keep audit samples separate from modern code:** Section 12 gives a modern program without deprecated APIs; Section 8 exists solely to teach reading lint/scanner diagnostics.

## 9. Scanning classes/JARs with jdeprscan

`jdeprscan` is a **bytecode** analysis tool, unlike `javac` which analyzes source. It is useful when:

- You have pre-compiled library JARs without owning their source.
- Source code spans modules while artifacts are packaged differently.
- You need to check which **deprecated Java SE APIs** a library calls.
- You want to distinguish ordinary deprecations from calls marked **for removal**.

### 9.1. Basic syntax

~~~bash
jdeprscan --version
jdeprscan --help
jdeprscan --release 17 out
~~~

Here `out` is the class directory produced by the `AuditOnly` example in Section 8. Results verified on `jdeprscan 24.0.2` using the Java 17 deprecation catalog:

~~~text
class AuditOnly uses deprecated method java/util/Date::getYear()I
class AuditOnly uses deprecated method java/lang/Integer::<init>(I)V (forRemoval=true)
~~~

These are the **two finding lines**; the tool also prints a header naming the scanned directory, which varies by machine path.

Notation `java/util/Date::getYear()I` uses JVM internal names and method descriptors. `I` here means return type `int`; `<init>` is a constructor. Do not mistake scanner output for Java source syntax.

### 9.2. Scanning only for-removal APIs

~~~bash
jdeprscan --release 17 --for-removal out
~~~

Verified output prints only:

~~~text
class AuditOnly uses deprecated method java/lang/Integer::<init>(I)V (forRemoval=true)
~~~

`--for-removal` **filters** findings to prioritize `forRemoval=true` APIs. It is not an option that “checks all removed APIs”!

### 9.3. Selecting the target JDK's deprecation catalog

~~~bash
jdeprscan --release 24 out
jdeprscan --release 24 --for-removal out
~~~

These commands consult the deprecation status catalog **for Java 24**, provided the running scanner JDK supports `--release 24`. When upgrading to JDK 25/26, use the corresponding installed scanner and check `jdeprscan --help` to choose a supported catalog target.

**Crucial distinction:** `--release 17` in `jdeprscan` only selects **Java 17's deprecated API catalog**. It is **not the same** as `javac --release 17`, which configures language/API/bytecode targets for compilation.

### 9.4. Scanning a packaged JAR

~~~bash
jdeprscan --release 24 application.jar
jdeprscan --release 24 --for-removal application.jar
~~~

These are **illustrative commands** requiring an actual `application.jar`. If the application depends on other JARs:

~~~bash
jdeprscan --release 24 --class-path "lib/*" application.jar
~~~

Depending on your shell, pass the class path so the JDK/tool actually resolves referenced classes; test wildcard expansion and quoting in your build environment. With multiple paths, the path separator is `;` on Windows and `:` on Linux/macOS.

If the scanner reports:

~~~text
error: cannot find class ...
~~~

then **do not treat the scan as having full coverage**. Supply missing dependencies via `--class-path` or an appropriate scan layout.

### 9.5. Listing catalog entries without an artifact

~~~bash
jdeprscan --release 24 --list
jdeprscan --release 24 --for-removal --list
~~~

`--list` only prints deprecated APIs from the catalog **without scanning project code**. When using `--list`, do not pass a folder/JAR/class to scan.

## 10. Critical limitations of jdeprscan

### 10.1. Does not automatically report every removed API

The tool primarily finds **references to Java SE APIs marked deprecated in the selected catalog**. Once an API has been removed from the target JDK, **there is no guarantee the scanner will report references to it**. An empty scan output **is not** certification that code runs on the target JDK.

In JDK 24 testing, a class calling `Thread.resume()` compiled against the Java 17 API (with a warning). Yet running `jdeprscan --release 17` and `jdeprscan --release 24` on the compiled artifact **printed no findings for this case**. This test-environment observation shows why **compiling/testing on the target JDK** is required alongside scanning.

### 10.2. Does not cover all third-party libraries

Per current `jdeprscan` documentation, the API scope recognized by the scanner is **Java SE**, **not deprecated APIs in third-party libraries**. To check external library deprecations:

- Enable `javac -Xlint:deprecation,removal` when compiling sources calling that library.
- Read Javadoc/API docs, migration guides, and release notes for **the exact library and version**.
- Check static analysis tools supporting that dependency, if any.
- Run integration tests on the libraries and JDK to be deployed.

**Do not confuse JDK-specific APIs with Java SE**; when using publicly exported `com.sun.*` APIs, consult the relevant module/vendor documentation. For internal `sun.*` usage, `jdeps --jdk-internals` is a separate investigative step.

### 10.3. Misses dynamic invocations

Reflection, `Class.forName`, method handles, `ServiceLoader`, JNI, generated bytecode, dynamic plugins, or config-driven class names can cause APIs to be referenced only **at runtime**. Static scanners cannot prove every branch is compatible.

### 10.4. Catalog support depends on the scanning JDK version

A scanner JDK knows only the releases listed by `jdeprscan --help`. Never run an older JDK than your target, type `--release 26`, and assume it knows JDK 26's deprecation state.

### 10.5. Does not automatically turn findings into build failures

`jdeprscan` can print findings yet exit with code **0**. In our experiment with two deprecated APIs, `scan-exit=0`. Therefore CI needs a **policy for processing reports**, rather than treating exit code 0 as “no deprecated APIs”.

## 11. Catching removed APIs using the target JDK compiler

This is a **mandatory extra step** when upgrading the target runtime: verify whether used APIs **still exist** in the target JDK.

Oracle's Removed APIs guide confirms `Thread.resume()` was removed in Java 23. This method must never be called in applications; the sample below is **strictly for compile checking** and must never be executed.

Create **`RemovedApiProbe.java`**:

~~~java
public class RemovedApiProbe {
    static void legacy(Thread thread) {
        thread.resume();
    }
}
~~~

### 11.1. Compiling against the Java 17 baseline API

On JDK 24 `javac`:

~~~bash
javac --release 17 -Xlint:removal \
  -encoding UTF-8 -d out17 RemovedApiProbe.java
~~~

Test result:

~~~text
warning: [removal] resume() in Thread has been deprecated and marked for removal
1 warning
~~~

**This warning does not mean the API still exists on JDK 24.** It only states that `javac --release 17` compiled against **Java 17 APIs**, where `resume()` was still present though deprecated for removal.

### 11.2. Compiling specifically to check JDK 24

~~~bash
javac --release 24 -encoding UTF-8 -d out24 RemovedApiProbe.java
~~~

Verified result on JDK 24:

~~~text
error: cannot find symbol
  symbol:   method resume()
  location: variable thread of type Thread
1 error
~~~

The variable name on the `location` line and file paths depend on source code. **Key takeaway:** `Thread.resume()` **is absent from the Java 24 API**, so the source fails to compile when targeting Java 24.

### 11.3. Preserving the production baseline while running migration checks

If the product **still needs to support Java 17**, do not accidentally replace the release artifact with a `--release 24` build just to scan. Separate them:

- **Release build:** `--release 17`, generating major 61 classes.
- **Separate migration-check build:** compile/test against JDK 24 APIs to uncover invalid calls.
- **Runtime test:** run the **major 61 production artifact** on both Java 17 and Java 24 to catch linkage/compatibility issues.

Raising minimum runtime from 17 to 24 is a **product contract change** requiring updates to docs, dependencies, and test matrices. Never use a compiler flag as a substitute for that decision.

## 12. Modern replacement code: standalone Java 17+ program

Earlier examples illustrated code **needing migration**. The program below uses stable modern APIs without calling deprecated APIs.

Create **`ModernReplacement.java`**:

~~~java
import java.time.LocalDate;
import java.util.TimeZone;

public class ModernReplacement {
    public static void main(String[] args) {
        System.out.println("year=" +
                LocalDate.of(2025, 11, 7).getYear());
        System.out.println("boxed=" +
                Integer.valueOf(42));
        System.out.println("zone=" +
                TimeZone.getTimeZone("UTC").getID());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 \
  -d modern ModernReplacement.java
java -cp modern ModernReplacement
~~~

**Verified stdout on OpenJDK 24:**

~~~text
year=2025
boxed=42
zone=UTC
~~~

Analysis:

- `LocalDate.of(...).getYear()` returns the actual calendar year of a specific date. `LocalDate` comes from the Java Time API, recommended for new date code.
- `Integer.valueOf(42)` can leverage caching and avoids the deprecated `new Integer(int)` constructor.
- `TimeZone.getTimeZone("UTC")` in this example only demonstrates a fixed timezone, not advice to replace every `ZoneId` with `TimeZone`.

**Important when migrating `Date.getYear()`:** the old method returns **`year - 1900` in the local timezone**, whereas `LocalDate.getYear()` returns the **full calendar year**. To convert an instant-holding `Date` to a year in an application-chosen timezone, use:

~~~java
int year = date.toInstant()
        .atZone(zoneId)
        .getYear();
~~~

This is an **integration snippet**: `date` is `java.util.Date` and `zoneId` is `java.time.ZoneId`. The timezone must be chosen per contract rather than assuming equivalence with legacy behavior. If the legacy system stored years as 1900-offsets, plan data migration separately.

**Never attempt a direct 1:1 replacement for `Thread.resume()`.** Controlling threads via suspend/resume is synchronization-unsafe; redesign around `interrupt`, `ExecutorService`, `Lock`/`Condition`, or event queues for the specific problem. Not every case has a single-statement swap.

## 13. Combining javac, jdeprscan, jdeps, and runtime tests

Four tools/steps answer **four different questions**:

| Tool | Primary question | Cannot do on its own |
| --- | --- | --- |
| `javac -Xlint:deprecation,removal` | Does source call deprecated/forRemoval APIs? | Does not scan prebuilt JARs or reflection |
| `jdeprscan --release N` | Which Java SE deprecated APIs **in catalog N** does bytecode reference? | Cannot guarantee catching removed APIs or all external library deprecations |
| `javac --release N` | Is source valid for N's syntax/bytecode/JDK APIs? | Does not prove all runtime behavior/dependencies |
| `jdeps` | Which static dependencies, JDK internals, and module graphs may apply? | Does not cover dynamic loading/`ServiceLoader` |
| **Run on runtime N** | Does the artifact execute properly on tested flows? | Does not prove untested branches or other platforms |

Example:

~~~bash
jdeps --recursive --summary application.jar
jdeps --jdk-internals application.jar
~~~

`jdeps --jdk-internals` is an additional step to detect dependencies on JDK internal APIs that may be encapsulated or altered; it is **not the same** as scanning deprecated Java SE APIs.

**An empty scan does not prove compatibility.** Source compiled with `--release 17` might depend on a Java 21 library that the build neither bundled nor ran during tests, or contain a plugin only loaded when a specific feature is enabled.

## 14. JDK-specific APIs, external libraries, and internal classes

Not every API inside a JDK shares the same support contract:

### 14.1. Java SE public API

For example, `java.util.Date`, `java.util.List`, `java.time`. Consult Java SE/JDK API docs by release and compiler `--release`.

### 14.2. JDK-specific documented API

For example, `com.sun.management.OperatingSystemMXBean` in module `jdk.management` is a publicly exported and documented JDK-specific API. Check the specific **module/version/vendor documentation**; do not assume every non-JDK Java runtime includes identical extensions.

### 14.3. Internal APIs and encapsulation

`sun.*` classes or unexported internal packages can be strongly encapsulated by the module system or changed. An `InaccessibleObjectException` stems from an access restriction **distinct from deprecation**.

Never “fix” everything with `--add-opens` or `--add-exports` without understanding module and security policies. Whenever a public API replacement exists, prefer the public API.

### 14.4. Third-party deprecated APIs

A library can apply `@Deprecated` per its own release versioning; its deprecation policy is **not** part of `jdeprscan`'s Java SE catalog. Track:

- Changelogs and migration guides.
- Minimum supported Java and semantic versioning of the library.
- Deprecation warnings when compiling source.
- API docs of the exact dependency version.
- Tests on the real dependency artifact.

If a library lacks a replacement, never swap to another library purely by feature name; compare semantics, licenses, security, compatibility, and migration cost.

## 15. Configuring checks in CI/CD

The CI goal is to **prevent adding new deprecated dependencies**, while catching removed APIs before upgrading production JDKs.

Suggested workflow:

### Step 1 — Identify the exact JDKs

~~~bash
java -version
javac -version
jdeprscan --version
jdeprscan --help
~~~

Log vendor, version, OS, architecture, and executable paths on the build runner.

### Step 2 — Build source at the committed minimum runtime

If the product still supports Java 17:

~~~bash
javac --release 17 -Xlint:deprecation,removal \
  -encoding UTF-8 -d out AuditOnly.java
~~~

The command in Step 2 illustrates auditing a test source; in real projects, run your Maven/Gradle build command with matching lint options over **all valid sources**.

### Step 3 — Scan built artifacts

~~~bash
jdeprscan --release 17 --for-removal application.jar
~~~

Replace `application.jar` with the final JAR. Scan **dependency classes too** within your scope of responsibility, not just the main class. If dependencies are missing during analysis, supply the class path.

### Step 4 — Scan the catalog of the target upgrade JDK

For example, preparing to upgrade to JDK 24:

~~~bash
jdeprscan --release 24 application.jar
jdeprscan --release 24 --for-removal application.jar
~~~

Use `jdeprscan` from JDK 24 or newer **that supports `--release 24`**. Do not claim this list catches every removed API.

### Step 5 — Check Removed APIs separately

Read the target JDK's Removed APIs guide, run an **independent migration build** targeting that JDK, log compilation failures, and inspect sources/dependencies/known hotspots.

### Step 6 — Runtime test matrix

Run the production artifact on both the **committed minimum runtime** and the **target upgrade runtime**:

| Job | Compile target | Test runtime Java | Goal |
| --- | --- | --- | --- |
| Baseline | `--release 17` | Java 17 | Do not break minimum runtime |
| Target upgrade | Same baseline artifact | Java 24 | Catch removed APIs, behavior, and module changes |
| Migration compilation | Temporarily target Java 24 APIs | JDK 24 compiler | Check source compatibility with target platform APIs |
| Packaged smoke | Artifact JAR/container/app image | Actual bundled runtime | Check class loading, modules/native libraries |

For Java 25/26, update versions in the corresponding rows per your chosen target JDK. Never bump the **production class major version** merely to perform a target compatibility check.

### Step 7 — Report-handling policy

Each finding should record:

- API name/signature/module.
- Status at baseline and target.
- `forRemoval`, `since`, or removed version.
- Javadoc/JEP/migration-guide reference.
- Location in source/dependency.
- Whether a replacement exists and any semantic differences.
- Owner, priority, required tests, and completion criteria.

**Never treat scanner exit code 0 as “no problems”.** In testing, `jdeprscan` printed deprecations while still exiting with code 0.

## 16. Relationship with Maven and Gradle

### Maven

In `pom.xml` you can set the baseline:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This is a **configuration snippet**, requiring an appropriate Maven Compiler Plugin version and a JDK toolchain supporting the target. Add compiler lint arguments via plugin configuration in real projects; **do not confuse** `maven.compiler.release=17` with guaranteeing runtime tests run on JVM 17.

### Gradle (Kotlin DSL)

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.compilerArgs.addAll(
        listOf("-Xlint:deprecation", "-Xlint:removal")
    )
}
~~~

This is a **`build.gradle.kts` snippet**, assuming the Java plugin is applied. Identify the JVM toolchain selected by Gradle and run separate tests on the baseline and target JDKs.

### Warning-management rules

1. Start by enabling lint and reporting.
2. Fix `forRemoval=true` APIs and APIs removed in the target.
3. Schedule ordinary deprecations by risk.
4. Add gates preventing new introductions.
5. Consider `-Werror` once warnings are cleanly managed.

Do not rush to plaster `@SuppressWarnings("removal")` across source files just to force a fake green CI.

## 17. Regression testing for API replacements

When migrating away from deprecated or removed APIs, **passing compilation is not enough**. Test:

### Semantics and data

- Date/time: full year, timezone, DST, calendar systems, and historical data.
- Boxed numbers: null, identity/equality, and caching if old logic improperly relied on identity.
- Concurrency: deadlocks, interruption/cancellation, lost notifications, and shutdown.
- I/O: encoding, paths, permissions, resource cleanup, and exceptions.
- Serialization: can data written by old versions still be read by the new version?

### Structural compatibility

- Compile against baseline and target APIs.
- Run on the lowest runtime and the new target.
- Verify required modules in `jlink/jpackage` images.
- Verify dependency versions, generated code, and plugin loading.
- If a public library, test binary/source compatibility for consumers.

### Dynamic paths

Reflection, `MethodHandles`, `ServiceLoader`, JNI, and plugin discovery require dedicated tests. An old class unexercised in smoke tests can still fail when a rare feature is triggered.

**Minimum bar:** migration tests must prove the replacement **preserves the business contract**, not just silence warnings.

## 18. Categorizing errors during a JDK upgrade

| Symptom | Possible meaning | Action |
| --- | --- | --- |
| `warning: [deprecation]` | Ordinarily deprecated API still present at compile time | Check Javadoc and plan migration |
| `warning: [removal]` | API still exists but marked for removal in compile catalog | Prioritize fixing; do not assume removal date |
| `cannot find symbol` when compiling on target JDK | API was removed, wrong name/overload, or missing classpath | Check target Javadoc, Removed APIs, and imports |
| `NoSuchMethodError` running on newer JDK | Method existed at compile time but absent at runtime or library mismatch | Separate Java SE vs dependency; check signature |
| `NoClassDefFoundError` | Class missing, module/library absent, or initialization failed | Check class loading, `Caused by`, runtime image |
| `UnsupportedClassVersionError` | Class major exceeds runtime support | Check `javap -verbose` and release target |
| `InaccessibleObjectException` | Strong encapsulation/reflection, not necessarily deprecation | Use public APIs or design proper access |
| `jdeprscan` prints nothing | No findings in scanned catalog/bytecode scope; **does not prove compatibility** | Run target compiler, API diff, and runtime tests |
| `jdeprscan` reports `cannot find class` | Dependency missing in scan environment | Add classpath and re-scan properly |
| `jdeprscan` prints warnings yet exits 0 | Tool reports findings without auto-failing builds | Add CI policy and parse report |

**Do not blame every error on deprecation.** A JVM upgrade can expose runtime issues from file permissions, TLS providers, GC settings, native libraries, or behavioral changes. Only conclude after matching evidence.

## 19. Common misconceptions

| Misconception | Reality |
| --- | --- |
| “Deprecated means the method was deleted.” | No. An API can keep working across many JDK releases. |
| “forRemoval=true means definitely deleted in the next release.” | Expresses intent only; no mandatory deadline. |
| “Not in deprecated-list means the API is safe.” | Could already be removed, or outside the Java SE catalog scope. |
| “jdeprscan finds all removed APIs.” | No; it mainly scans deprecated APIs in its catalog. |
| “jdeprscan printing nothing guarantees the code runs.” | No; misses dynamic loading, third-party APIs, and removed APIs. |
| “jdeprscan exit 0 means no deprecated calls.” | The scanner can exit 0 even after printing findings. |
| “--release in jdeprscan and javac mean the same thing.” | One picks a deprecated catalog; the other sets source/API/bytecode target. |
| “javac --release 17 proves code runs on JDK 24.” | Must test runtime 24 because an API could be removed after 17. |
| “-Werror blocks only deprecation.” | It blocks **every warning emitted** during that compilation. |
| “SuppressWarnings makes an API safe.” | No; only affects diagnostics, not runtime behavior. |
| “Changing Date.getYear to LocalDate.getYear returns the same number.” | `Date.getYear` returns year-1900; account for timezone and data contract. |
| “Integer.valueOf() always allocates a new object like the constructor.” | May cache instances; avoid improper identity reliance. |
| “Thread.resume() has a one-line equivalent.” | Lifecycle/concurrency must be redesigned. |
| “jdeps replaces jdeprscan.” | The two tools serve different analysis purposes. |
| “Only test the main class after upgrading JDK.” | Dependencies, plugins, reflection, and other branches can still fail. |
| “Can compile target 24 and ship as Java 17.” | Java 24 class major is incompatible with JVM 17. |
| “An old warning is risk-free because it wasn't removed for years.” | Removal policies and target runtimes can still change. |

## 20. Checklist before approving a target JDK upgrade

1. **Are target JDK and minimum runtime identified separately?**
2. **Are CI paths and versions of `javac`/`jdeprscan`/runtime confirmed?**
3. **Have Deprecated API lists of both baseline and target been reviewed?**
4. **Has the target's Removed APIs guide been reviewed?**
5. **Have ordinary deprecation, `forRemoval`, and removed APIs been distinguished?**
6. **Is `-Xlint:deprecation,removal` enabled on source builds?**
7. **Has `jdeprscan --release <supported target>` scanned the artifact?**
8. **Did the scanner report any missing dependencies?**
9. **Was `--for-removal` used to prioritize APIs slated for removal?**
10. **Were removed APIs compile-checked with the target JDK?**
11. **Were third-party libraries, JDK internals, and plugins checked separately?**
12. **Is production compiler release kept at the minimum-runtime policy?**
13. **Has the real artifact run on both baseline and target JVMs?**
14. **Were reflection/JNI/ServiceLoader and rarely used branches tested?**
15. **Have replacements been verified to preserve semantics, data, and errors?**
16. **Are owner, priority, replacement API, and test evidence recorded per finding?**
17. **Were warnings resolved by fixing root causes rather than blanket suppression?**
18. **Were the real deployment app image/container and runtime modules verified?**

## 21. Practice exercises and answers

### Exercise 1 — Deprecated is not removed

**Prompt:** `javac` prints `warning: [deprecation]` yet compilation PASSES. Does this mean the API was removed?

**Answer:** No. The compiler still found the API in the release being compiled, though its use is discouraged. Check Javadoc for rationale/replacement and test on the target JDK.

### Exercise 2 — forRemoval has no fixed deadline

**Prompt:** A method has `@Deprecated(since="17", forRemoval=true)`. Is Java 18 required to delete it?

**Answer:** No. The annotation records **intent** for future removal, not a guaranteed removal release. Check the exact JDK version.

### Exercise 3 — jdeprscan results

**Prompt:** Scanning `AuditOnly.class` returns two findings, while scanning with `--for-removal` returns only `Integer(int)`. Why?

**Answer:** `Date.getYear()` is only ordinarily deprecated, whereas constructor `Integer(int)` carries `forRemoval=true` in the selected catalog.

### Exercise 4 — Removed API not flagged by scanner

**Prompt:** Scanning an artifact does not report `Thread.resume()`, yet compiling with `--release 24` fails.

**Answer:** The scanner searches the deprecated catalog rather than checking every removed API. Consult the Removed APIs guide (removed in JDK 23), compile/test against the target, and redesign concurrency.

### Exercise 5 — Difference between the two --release flags

**Prompt:** Do `jdeprscan --release 17` and `javac --release 17` do the same thing?

**Answer:** No. For `jdeprscan`, the flag selects Java 17's deprecation catalog; for `javac`, it constrains syntax, JDK APIs, and class-file target 17.

### Exercise 6 — Minimum runtime must not change unintentionally

**Prompt:** The product still supports Java 17, and you run `javac --release 24` to check removed APIs. Should you ship the resulting class files immediately?

**Answer:** No. That is a **separate migration-check build**; the released build must still compile at baseline 17 and run tests on runtime 17 until minimum-runtime policy is intentionally changed.

### Exercise 7 — Date API migration

**Prompt:** Old code calls `Date.getYear()`; a developer replaces it with `LocalDate.getYear()` expecting identical values.

**Answer:** Wrong, because the old method returns **year minus 1900** and depends on local timezone. Clarify the instant, zone, legacy storage format, and output contract. Modern calendar year is typically obtained via `date.toInstant().atZone(zoneId).getYear()`.

### Exercise 8 — Third-party libraries

**Prompt:** A library marks its own API `@Deprecated`, yet `jdeprscan` prints nothing. Can you conclude it is not deprecated?

**Answer:** No. `jdeprscan` primarily detects deprecated **Java SE APIs**; for third-party libraries, use compiler lint, the dependency's own docs/changelogs, and tests.

### Exercise 9 — Hands-on verification

Run three steps on a supported JDK:

1. Compile `AuditOnly.java` with `-Xlint:deprecation,removal`.
2. Scan classes with `jdeprscan --release 17` and `--for-removal`.
3. Compile `RemovedApiProbe.java` with `--release 17` and then `--release 24`.

Record tool versions, warnings, findings, and compile exit codes. **Do not execute** the class calling `Thread.resume()`; it is negative-audit code.

### Exercise 10 — Designing a CI gate

**Prompt:** `jdeprscan` prints warnings while returning exit code 0. Design a gate that avoids false confidence.

**Suggestion:** Save machine-readable or text reports, diff against an owner-tracked baseline of findings, and block new findings per policy; in parallel run `javac` lint, target-JDK compile checks, and runtime tests. Never check only `$LASTEXITCODE == 0` on `jdeprscan`.

## 22. Currently applicable official documentation

- [Oracle JDK 26 — Deprecated API List](https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html): deprecated APIs and terminally deprecated elements in JDK 26.
- [Oracle JDK 25 — Deprecated API List](https://docs.oracle.com/en/java/javase/25/docs/api/deprecated-list.html): deprecated list and per-release filters.
- [Oracle JDK 17 — Deprecated API List](https://docs.oracle.com/en/java/javase/17/docs/api/deprecated-list.html): use when baseline is Java 17.
- [Oracle JDK 25 — Removed APIs](https://docs.oracle.com/en/java/javase/25/migrate/removed-apis.html): history of Java SE APIs actually removed, including `Thread.resume` in JDK 23.
- [Oracle JDK 26 — Removed APIs](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html): check when targeting newer versions.
- [Oracle JDK 25 — jdeprscan Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html): syntax, Java SE scope, classpath, `--list`, `--release`, `--for-removal`.
- [Oracle JDK 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `-Xlint:deprecation`, `-Xlint:removal`, `-Werror`.
- [Oracle JDK 25 — @Deprecated](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): semantics of `since` and `forRemoval`.
- [Oracle JDK 25 — Notifications and Warnings](https://docs.oracle.com/en/java/javase/25/core/notifications-and-warnings.html): deprecation and removal warning levels.
- [Oracle JDK 25 — jdeps Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): dependency and JDK internal API analysis.
- [OpenJDK JEP 277 — Enhanced Deprecation](https://openjdk.org/jeps/277): rationale for separating ordinary deprecation from terminal deprecation.
