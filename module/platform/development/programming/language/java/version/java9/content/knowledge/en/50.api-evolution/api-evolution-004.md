# Scanning Dependencies on Deprecated Java SE APIs with `jdeprscan` (Java 9+)

## 1. Why Is `jdeprscan` Needed When Upgrading Java Versions?

An application may have been compiled into many `.class` files or JARs long ago. When moving to a newer JDK, that bytecode may still call Java SE APIs marked `@Deprecated`, or even `@Deprecated(forRemoval=true)`. Running `javac` only on newly edited sources can miss warnings originating from pre-built dependency JARs that are not recompiled.

**`jdeprscan`** is a static analysis tool in the JDK, introduced in Java 9 and **still shipped in modern JDKs**. It inspects compiled classes/JARs and reports **references to deprecated Java SE APIs** according to the selected Java SE release's API set. It is very useful when preparing a JDK upgrade, auditing binary libraries, or finding sites that should move to supported APIs.

Three things to understand before using it:

1. The tool analyzes **existing bytecode**; it does not run the application, is not a compiler, and does not modify source code.
2. It focuses on **deprecated Java SE APIs**, not all APIs inside third-party Maven/Gradle libraries, and it is not a security vulnerability scanner.
3. **A clean scan does not guarantee the application will run on the target JDK**: dependencies may already be removed, rely on reflection, have module incompatibilities, or exhibit runtime behavior changes. Consult migration docs, builds, and additional tests.

Although this topic belongs to Java 9 knowledge, using `jdeprscan` today is a **routine step in Java API evolution workflows**, not a retired historical tool.

## 2. Distinguishing Deprecated APIs, For-Removal APIs, and Removed APIs

| Status | What Does It Mean? | How to Handle |
| --- | --- | --- |
| Non-deprecated API | The API is not marked deprecated in the release being checked | Still check compatibility when changing JDKs |
| `@Deprecated` | The API is no longer recommended for new code; alternatives may exist | Evaluate replacement and test behavior |
| `@Deprecated(forRemoval=true)` | The API owner has announced intent for possible removal in a future release | Prioritize handling when planning a JDK upgrade |
| API **already removed** from target JDK | Bytecode/source using it can cause linkage or compilation errors | Read the target release's removed-APIs/migration guide, update code, and test |
| Unsupported JDK internal API | May be encapsulated or changed outside the Java SE standard | Use `jdeps --jdk-internals` and move to supported APIs |

`forRemoval=true` **does not specify a concrete removal version**. An API being deprecated in JDK A does not prove it is still present in JDK B. In particular, once an API **has been removed**, it no longer appears as a currently deprecated API in release B. Therefore, alongside scanning for deprecations, consult the **migration guide** and run compatibility tests on the target JDK.

Use **only current APIs** for new code. This lesson includes one deprecated call `java.util.Date.getYear()` **solely as test input for the scanner**; this is not a recommended programming practice. The `java.time` replacement is shown alongside the example.

## 3. Differences Among `jdeprscan`, `javac`, and `jdeps`

| Tool | What Does It Analyze? | Suitable Scenario |
| --- | --- | --- |
| `javac -Xlint:deprecation` | Deprecated calls while compiling source | Detecting issues in code being edited and compiled; warnings can be suppressed |
| **`jdeprscan`** | References to **Java SE deprecated APIs** in compiled `.class`/JAR files | Scanning build artifacts, binary libraries, preparing JDK upgrades |
| `jdeps` | Class/package/module dependencies; `--jdk-internals` checks JDK internal APIs | Analyzing module graphs, internal JDK dependencies, supporting JPMS migration |
| Dependency tree/SBOM scanner | Libraries and versions at build-artifact level, CVEs via advisory data | Building dependency inventories and tracking vulnerabilities |

For example, if code has `@SuppressWarnings("deprecation")`, the compiler does not warn at that spot. Yet the class file still contains the reference to the deprecated method, so `jdeprscan` **can detect it**. Conversely, if a non-Java-SE library marks its own method with `@Deprecated`, the JDK scanner **is not designed to report all such deprecations**.

`jdeprscan` also cannot inspect every dynamic call via reflection or class names generated at runtime; that is why integration tests must be run, especially when frameworks use custom class loading.

## 4. Syntax and Current Options

Standard command syntax:

```text
jdeprscan [options] {dir|jar|class} ...
```

`dir` is a directory containing a package tree of `.class` files; `jar` is a JAR file; `class` can be a class file or a resolvable fully qualified class name. Run the command from a terminal using a JDK **that includes the `jdeprscan` tool**, not just a minimal JRE. On Windows/Linux/macOS, if multiple JDKs are installed, verify which JDK comes first on `PATH`.

| Option | Meaning |
| --- | --- |
| `--help` or `-h` | Prints syntax and the list of `--release` values supported by the **running scanner** |
| `--version` / `--full-version` | Prints the scanner version; record this in reports |
| `--release N` | Selects **the Java SE release N deprecated API set** to check bytecode against |
| `--for-removal` | Reports only deprecations marked as possibly slated for removal |
| `--class-path PATH` | Supplies paths to resolve dependent classes during scanning |
| `--list` or `-l` | Prints the list of deprecated APIs for the release; **does not scan classes**, so omit `dir`/JAR |
| `--verbose` / `-v` | Prints extra processing details for diagnostics |

Basic commands:

```bash
jdeprscan --help
jdeprscan --version
jdeprscan --release 24 out
jdeprscan --release 24 --for-removal out
jdeprscan --release 24 --list
jdeprscan --release 24 --for-removal --list
```

The number `24` is used because **the examples were verified on JDK 24**. It is **not the only release level**. If you want to evaluate JDK 26, use a `jdeprscan` version that supports `--release 26`, verified via `--help`; do not invoke that option with JDK 24 and assume it will accept it. The deprecated API set changes by release.

**Note:** `jdeprscan --release 24` does not recompile for Java 24 and does not emulate a Java 24 runtime. It only selects the **deprecation baseline**. `javac --release 17`, by contrast, sets the language/API/bytecode target when compiling source with a suitable `javac`.

## 5. Standalone Java 17+ Example with a Deprecated Call to Scan

Create a directory `jdeprscan-demo` and a file `DeprecationScanDemo.java`. This code **intentionally** includes a deprecated method to produce verifiable scanner output. New projects should not copy the `oldYear` method.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.util.Date;

/**
 * Only demonstrates bytecode to scan; do not use getYear in new code.
 */
public final class DeprecationScanDemo {
    @SuppressWarnings("deprecation")
    static int oldYear(Date date) {
        return date.getYear() + 1900;
    }

    static int modernYear(Date date) {
        return date.toInstant().atZone(ZoneId.systemDefault()).getYear();
    }

    public static void main(String[] args) {
        Date sample = Date.from(Instant.parse("2024-07-01T12:00:00Z"));
        System.out.println("Old year: " + oldYear(sample));
        System.out.println("Modern year: " + modernYear(sample));
    }
}
```

Explanation:

- `Date.getYear()` is a deprecated API (its legacy result equals `year - 1900` in the default timezone). This call serves as a **tool test fixture**.
- `@SuppressWarnings("deprecation")` hides the compiler warning on the method, **without removing the call from bytecode**. The scanner still finds the reference.
- `modernYear` is the current replacement approach: obtain an `Instant`, apply a `ZoneId`, and extract the year using `java.time`. In real applications, choose the timezone based on business rules rather than always relying on the machine's default timezone.
- A mid-2024 timestamp was chosen so output is easy to verify across common valid timezones; timestamps near year boundaries require explicit timezone checks.

### 5.1. Compile and Run

```bash
javac --release 17 -encoding UTF-8 -d out DeprecationScanDemo.java
java -cp out DeprecationScanDemo
```

Verified stdout:

```text
Old year: 2024
Modern year: 2024
```

### 5.2. Scanning a Class Directory

```bash
jdeprscan --release 24 out
```

Verified output on JDK 24:

```text
Directory out:
class DeprecationScanDemo uses deprecated method java/util/Date::getYear()I
```

Output explanation: `DeprecationScanDemo` is the **class containing the reference**; `java/util/Date::getYear()I` is the method name/signature in **JVM descriptor** form, where `I` is the `int` return type. Basic output does not include source file names or line numbers. If you need to locate the site, read the source or use `javap -c` to inspect the class disassembly.

### 5.3. Scanning Only for APIs Deprecated for Removal

```bash
jdeprscan --release 24 --for-removal out
```

With the exact fixture above, output:

```text
Directory out:
```

No `uses deprecated` line appears because `Date.getYear()` in the tested release **is not marked `forRemoval=true`**. This result reflects only the Java 24 milestone and does not mean the method will definitely exist forever.

**An important detail for CI:** both the scan that found `getYear` and the `--for-removal` filtered scan **returned exit code 0** in testing. Therefore, a successful exit status may only mean **the scanner ran cleanly**. If CI policy needs to block deprecations, inspect the **scan findings**, not merely `$?` or `$LASTEXITCODE`.

### 5.4. Scanning a JAR and a Class File

```bash
jar --create --file demo.jar -C out .
jdeprscan --release 24 demo.jar
jdeprscan --release 24 out/DeprecationScanDemo.class
```

Verified output for the JAR:

```text
Jar file demo.jar:
class DeprecationScanDemo uses deprecated method java/util/Date::getYear()I
```

And scanning the class file:

```text
class DeprecationScanDemo uses deprecated method java/util/Date::getYear()I
```

All commands in section 5 were tested on **JDK 24** with source compiled using `javac --release 17`. Because this is **bytecode** analysis, scanning does not depend on whether the program actually invokes `oldYear` in a runtime test: it only matters that the reference is present in a scanned class file.

## 6. Applying `jdeprscan` to Maven, Gradle, and Third-Party JARs

### 6.1. Scanning Application Code

For typical build directories:

```bash
# Maven, after compile:
jdeprscan --release 24 target/classes

# Gradle Java plugin, after classes:
jdeprscan --release 24 build/classes/java/main
```

The paths above are **common examples**, not a rule that every project uses the exact same layout. For multi-module projects or custom source sets, scan all bytecode intended for distribution. Always rebuild cleanly before scanning to avoid reporting stale `.class` files removed from source.

### 6.2. Scanning the Final JAR Artifact

```bash
jdeprscan --release 24 target/my-app.jar
jdeprscan --release 24 --for-removal lib/vendor-driver.jar
```

Both JAR paths are illustrative names; substitute the **actual artifact paths**. If using a thin JAR, dependencies usually live in separate JAR files. Scanning the application JAR **does not automatically scan all JARs on the classpath as scan targets**. Determine the runtime library set from your dependency tree/lockfile/packaging and scan each JAR (or the packaged artifact containing them).

A third-party JAR may contain deprecated Java SE calls even if your application code does not call them directly. Do not silently patch vendor binaries; usually you need to upgrade the vendor library version, check the support matrix, and run integration tests afterward.

### 6.3. Resolving Dependencies with `--class-path`

When the scanner cannot find classes an artifact depends on, provide the runtime classpath:

```bash
# Linux/macOS: colon separates entries
jdeprscan --release 24 --class-path "lib/a.jar:lib/b.jar" target/my-app.jar
```

```powershell
# Windows: semicolon separates entries
jdeprscan --release 24 --class-path "lib/a.jar;lib/b.jar" target/my-app.jar
```

`--class-path` is used to **resolve** classes referenced by bytecode; it does not turn every dependency listed there into a separate scan target to report on. To scan `lib/a.jar`, pass that JAR as a scan argument. If `error: cannot find class ...` appears, the results are incomplete; supply the missing dependencies and rerun.

For module paths, multi-release JARs, or custom class loaders, consider the exact runtime/artifact layout and the capabilities of the **scanner version in use**. The tool cannot simulate every dynamic class-loading behavior of an application.

## 7. `--release` Is a Comparison Baseline, Not a Compatibility Guarantee

Suppose an operations team plans to upgrade from JDK 17 to a newer JDK:

1. Pin the **target release**, the JDK used to run the scan, and the artifact versions to check.
2. Obtain a scanner supporting `--release <target>`, verified via `jdeprscan --help`.
3. Scan the application's directories/JARs **along with runtime dependencies**.
4. Run both the full scan and the `--for-removal` scan.
5. Use official documentation to replace APIs; retest on the target JDK.
6. Separately check **removed APIs** in the migration guide; the deprecation scanner does not provide a complete list of already-removed APIs.

Why step 6 matters: if a method was reported as deprecated in JDK 17 yet **was already removed in the target JDK**, it may no longer belong to the list of active deprecations in the target release. A clean scan against the new milestone does not prove old binaries can link against a vanished method. When needed, also check the release immediately **before removal** and test compiling/running on the target JDK.

### Replacing an API Can Change Behavior

Using the `Date.getYear()` fixture:

**Old snippet solely for recognizing deprecation:**

```java
@SuppressWarnings("deprecation")
int year = date.getYear() + 1900;
```

**Snippet using current API:**

```java
int year = date.toInstant()
        .atZone(ZoneId.systemDefault())
        .getYear();
```

Both snippets are **illustrative fragments** requiring a `Date date` variable and corresponding imports. If business logic handles local calendar dates in a specific timezone, use the `ZoneId.of("...")` prescribed by the system; if handling timestamps, work with `Instant` and convert to local dates only when needed. Key takeaway: **replacing a deprecated API must preserve exact semantics and test edge-case data**, not mechanically swap method names.

## 8. Reading Output and Handling Scan Errors

| Symptom | Common Meaning | Action |
| --- | --- | --- |
| `class X uses deprecated method Y` | Class X references deprecated Java SE method Y | Inspect source, check current docs, evaluate replacement |
| Findings in normal scan, empty with `--for-removal` | API is deprecated but not marked for-removal in the checked release | Plan remediation, monitor target release |
| `error: cannot find class ...` | Missing class needed by the scanner to resolve references | Add appropriate `--class-path`/module dependencies and rescan |
| Scanner rejects `--release N` | The current JDK does not support release N | Run the scanner from a newer JDK; check `--help` |
| Findings present yet exit code = 0 | Command ran successfully even though deprecated APIs were found | CI must parse the report, not rely solely on exit code |
| App JAR scans clean, other dependencies still fail | Not all runtime artifacts were scanned, or the error is outside deprecation scope | Scan the full dependency set and run integration tests |
| Method called via reflection is not reported | Dynamic dependencies cannot be fully determined by static bytecode scanning | Review configuration/reflection and test |
| Deprecated methods in third-party libraries are not listed | The tool focuses on Java SE deprecated APIs | Use compiler/linter/vendor documentation for those libraries |
| Previously deprecated method has been removed | The API is no longer an existing deprecated element in the new release | Read the migration guide, locate removed APIs, test compile/run |

Do not confuse `--list` with "list the deprecated methods my application uses": `--list` prints **Java SE APIs marked deprecated in the release**, without scanning targets. To find which classes/JARs actually use them, omit `--list` and pass the target.

## 9. Integrating into CI in a Controlled Manner

A useful CI workflow **records deprecation findings** alongside environment metadata; enforce blocking based on risk:

- **Observation phase:** save reports on every build to establish a baseline. Do not fail on every deprecated API in a large project without a migration plan.
- **Prioritization phase:** fail when new **for-removal** findings appear, or when a JDK upgrade shifts risk levels.
- **Improvement phase:** burn down the old baseline; upgrade vendor libraries and ensure builds/tests stay green on the target JDK.

An **illustrative** Bash script enforcing a "zero `uses deprecated` findings" policy (assuming `out` exists and the scanner supports milestone 24):

```bash
set -euo pipefail
jdeprscan --release 24 out > jdeprscan-report.txt 2>&1

# Example policy only, reading the tested scanner output format.
if grep -q "uses deprecated" jdeprscan-report.txt; then
  echo "Deprecated Java SE API detected"
  cat jdeprscan-report.txt
  exit 1
fi
echo "No deprecated API lines reported by scanner"
```

This script is not a substitute for a robust parser covering all scanner output variations across JDKs. When integrating into CI:

1. Test your parser against a **pinned `jdeprscan` version**; message formatting can change.
2. Record **stdout/stderr**, exit status, `--release`, `--for-removal`, and the tool version in logs/artifacts.
3. **Do not ignore resolution errors.** If the scanner reports `cannot find class` or throws an exception, treat the scan as incomplete rather than "no findings."
4. Separate findings in **team-owned code** from **vendor JARs**; prioritize upgrading vendor-supported libraries.
5. Do not replace integration tests with scans: run tests on the target JDK, paying attention to module exports, reflection, class loaders, and native dependencies.
6. Do not use `System.exit(0)` or log suppression to turn a finding into "PASS"; if an exception is accepted, record an owner and justification.

In PowerShell, `$LASTEXITCODE` indicates the process exit code; as shown in the experiment above, exit code `0` with findings does not mean the project uses no deprecated APIs. For specific CI policies, use a tested script that parses finding lines rather than assuming exit codes alone suffice.

## 10. Review Workflow After Findings Appear

A report should capture at least:

| Field | Content |
| --- | --- |
| `Scanner JDK` | E.g., JDK 24 and output of `jdeprscan --version` |
| `Target release` | Java SE release chosen via `--release` |
| `Artifact` | Directory/JAR scanned, build hash/version if applicable |
| `Classpath` | Dependency JARs needed to resolve classes |
| `Finding` | Calling class and deprecated Java SE API signature |
| `Risk` | Ordinary / for-removal / already removed in target JDK |
| `Ownership` | Team-owned source or vendor JAR |
| `Plan` | Replacement API, library upgrade version, required tests |
| `Verification` | Rebuild, rescan, unit/integration tests on target JDK |

When a finding is discovered, proceed in order:

1. Identify the bytecode source: your own class, an external dependency, or a repackaged binary.
2. Read the **Javadoc** of the reported API and the release notes/migration guide of the target JDK.
3. Identify the **actual behavior the application needs**: inputs/outputs, checked exceptions, timezone, concurrency, security, etc.
4. Choose a **currently supported** replacement; avoid trading a deprecated API for an internal JDK API.
5. Update source or upgrade the dependency, rebuild artifacts cleanly, and rescan the **new artifact**.
6. Write regression tests for the behavior, test on the target JDK, and save the updated report.

If the scanner identifies a class with a reference but does not show the source line, read the package source or run:

```bash
javap -c -classpath out DeprecationScanDemo
```

`javap -c` displays bytecode to locate `invokevirtual java/util/Date.getYear`. It is a supplementary analysis tool; compiled bytecode can include synthetic methods, so always cross-check with source code and the actual call semantics.

## 11. Important Limitations and Common Misconceptions

- **"The scan reported nothing, so upgrading the JDK is guaranteed to succeed."** False: deprecation is only one class of issue. Removed APIs, linkage errors, module access, native code, and behavioral changes must be verified separately.
- **"Adding `@SuppressWarnings` solves it."** False: the annotation only changes compiler warnings; bytecode still depends on the deprecated API.
- **"Scanning the application JAR automatically scans all dependencies."** Not true for thin JARs; identify and scan each relevant artifact.
- **"Putting vendor JARs on `--class-path` makes the scanner report all deprecated usage inside those JARs."** Classpath primarily aids resolution; to scan vendor bytecode, pass the JAR as a **scan target**.
- **"Empty `--for-removal` output means zero technical debt."** It only filters out findings not marked for removal; a normal scan may still find deprecations.
- **"`jdeprscan` detects third-party annotations, all removed APIs, and CVEs."** Wrong scope; use the right tool for each problem.
- **"`jdeprscan --release` is equivalent to `javac --release`."** Two flags share a name with different meanings; one chooses the deprecation list, the other constrains compilation.
- **"Only check the JDK version currently running the application."** For JDK upgrade plans, run a scanner that knows the deprecated APIs of the **target release**.
- **"Just swap the deprecated method to the new name."** Check semantic compatibility; for example, year/time calculations require choosing business timezones.
- **"An API marked for-removal will definitely be deleted in the very next JDK."** No such rule exists; follow official announcements.

## 12. Checklist for a JDK Upgrade

1. Lock down source JDK, target JDK, dependency versions, and release artifacts.
2. Run `jdeprscan --help` and `--version`; choose a scanner supporting the target release.
3. Compile/package the application; scan the right class directories and each runtime JAR needing inspection.
4. Supply `--class-path` to resolve missing classes; never treat a broken scan as clean.
5. Run both full deprecation and `--for-removal` scans; archive full reports.
6. Read the target JDK migration guide to catch **removed** APIs and non-deprecation changes.
7. Triage findings by risk and owner; prioritize code marked for removal.
8. Select a supported replacement or upgrade vendor dependencies; verify behavior.
9. Rebuild/rescan new bytecode; run unit, integration, and compatibility tests on the target JDK.
10. Tie any accepted risk to a tracked baseline and explicit owner in CI.

## 13. Authoritative References Still Applicable

- Oracle JDK: [The jdeprscan Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html) — syntax, input forms, `--class-path`, `--release`, `--for-removal`, and Java SE API scope.
- Oracle JDK Migration Guide: [Running jdeprscan](https://docs.oracle.com/en/java/javase/22/core/running-jdeprscan.html) — rationale for scanning binary dependencies and risks of removed APIs.
- Oracle Java SE 26: [Deprecated API List](https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html) — deprecations by release.
- Oracle JDK 26 Migration Guide: [Removed APIs](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html) — removed APIs and JDK upgrade notes.
- Oracle Java SE 25: [java.util.Date](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Date.html) — deprecated `getYear()`, used solely as a fixture in this lesson.
- Oracle JDK Tool Specifications: [jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html) — analyzing class/package/module dependencies and JDK internal APIs.
