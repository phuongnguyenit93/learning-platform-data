# Reading JDK Information from `java --version` (Java 10+)

## 1. Lesson objective

To find out **which Java installation the `java` command in a terminal points to**, the fastest way on modern JDKs is:

~~~bash
java --version
~~~

This command prints version information for the Java launcher/runtime found in the current command environment, then **exits without running an application program**. Commonly displayed details include the **version number**, **distributor**, **build release date**, **runtime environment**, **Java Virtual Machine (JVM)**, and **build number**.

However, you must not conclude that the machine has only one JDK installed, that your IDE uses the same JDK, or that the `javac` compiler is available simply from running `java --version` once.

After this lesson, you will be able to:

1. Run `java --version` and read each part of the output accurately.
2. Understand **the version-numbering model since Java 10**, with `FEATURE.INTERIM.UPDATE.PATCH` and pre-release/build details.
3. Distinguish `java --version`, `java -version`, `javac --version`, and the actual Java version an application runs on.
4. Explain why `PATH`, `JAVA_HOME`, an IDE, or a build tool may use different JDKs.
5. Check the version using the modern Java API: `Runtime.version()` and `Runtime.Version`.
6. Avoid parsing terminal output against a rigid, non-portable pattern.
7. Recognize boundaries: version info **does not prove** an installation has all modules, development tools, LTS support, or the latest security patches.

**Scope:** This lesson belongs to the **Version Model** group under **Java 10**, focusing on **reading JDK info from `java --version`**. The concepts below continue to be used in modern JDKs. The standalone demo program is written to compile and run on **Java 17 or newer**.

## 2. Running the command and recognizing the output

Open Terminal, Command Prompt, or PowerShell and enter:

~~~bash
java --version
~~~

**Illustrative** example, not mandatory output from your machine:

~~~text
openjdk 17.0.12 2024-07-16
OpenJDK Runtime Environment (build 17.0.12+7)
OpenJDK 64-Bit Server VM (build 17.0.12+7, mixed mode, sharing)
~~~

This is **one example of an OpenJDK build's output**, not a guarantee that every JDK always prints exactly three lines or these exact strings. Across Oracle JDK, Eclipse Temurin, Microsoft Build of OpenJDK, Amazon Corretto, GraalVM, or other distributors, product labels, VM names, builds, dates, and extra details may differ.

### How to read the example above

| Component | Example | How to interpret |
| --- | --- | --- |
| Product name | `openjdk` | Product/runtime label used by the distributor |
| Version | `17.0.12` | Feature 17, interim 0, update 12; no non-zero patch part |
| Date | `2024-07-16` | Date associated with the displayed release, not the current system date |
| Runtime | `OpenJDK Runtime Environment` | Execution environment description |
| Build | `17.0.12+7` | Version `17.0.12` and **build number 7**, not version `17.0.12.7` |
| VM | `OpenJDK 64-Bit Server VM` | Information about the JVM implementation |
| VM mode | `mixed mode, sharing` | Implementation-dependent JVM mode details |

**Key takeaway:** the displayed lines show **which runtime the invoked `java` program is using**. They do not list all JDKs installed on the machine, do not confirm `javac` exists, and do not indicate which Java version a particular project was compiled for.

### How might Java 10 output differ?

In the version line of a Java 10 release, **feature = 10**. Number patterns you may encounter under the Java 10 model:

~~~text
10
10.0.1
10.0.2
10.0.2+13
10-ea+3
~~~

These are **version string examples**, not five lines `java --version` is guaranteed to print. `-ea` denotes pre-release; `+13` denotes a build number in samples that include it.

Do not invent a concrete Java 10 output and expect every modern distributor to match it verbatim. Knowing how to read **the structure of the information** is far more useful than memorizing a sample line.

## 3. Version model since Java 10: JEP 322

Starting in **JDK 10**, JEP 322 (*Time-Based Release Versioning*) defines the primary meaning of the four version-number components:

~~~text
FEATURE.INTERIM.UPDATE.PATCH
~~~

| Component | Role | Example with `17.0.12` |
| --- | --- | --- |
| `FEATURE` | **Feature release** number; increments at each feature release cycle | `17` |
| `INTERIM` | Interim release number for compatible changes in the model | `0` |
| `UPDATE` | Update release number, typically containing bug fixes and patches | `12` |
| `PATCH` | Emergency patch release number if needed | Implicitly `0` when omitted |

**Not all components need to appear in the string.** Trailing `0` components are dropped:

~~~text
10           → feature=10, interim=0, update=0, patch=0
10.0.2       → feature=10, interim=0, update=2, patch=0
17.0.12      → feature=17, interim=0, update=12, patch=0
21.0.4       → feature=21, interim=0, update=4, patch=0
~~~

These strings illustrate **version-number semantics**, not a claim about what is running on the reader's machine.

### `10` is not `1.10`

In the modern model, **Java 10 has feature number `10`**, Java 17 has `17`, and Java 21 has `21`. Do not prepend a `1.` prefix before the feature number.

If you must support a legacy system with an older historical versioning format, handle that compatibility requirement separately. For this lesson and modern Java 10+ code, **use `feature()`** instead of inferring from old-style prefixes.

### `FEATURE` is not the minor/major change scale of SemVer

Despite having multiple dot-separated numbers, the JDK model is not simply **semantic versioning `major.minor.patch`** under common library conventions. The components' meanings are defined by JEP 322.

For example:
- `17.0.12`: **feature 17**, update 12.
- `21.0.4`: **feature 21**, update 4.
- Do not compare full strings lexicographically: the string `"9"` sorts after `"17"` alphabetically, even though numeric version `9` is lower than `17`.

In Java, use `Runtime.Version` to parse and compare **syntactically valid** versions instead of writing ad-hoc string comparisons.

## 4. Reading pre-release, build, and optional information

Besides the version number, a Java version string may carry **pre-release** and **build** details.

Abbreviated general pattern:

~~~text
VNUM[-PRE][+BUILD[-OPT]]
~~~

Valid forms may include optional metadata variations under the `Runtime.Version` specification. Do not treat the line above as a complete regex for every variation of the version-string grammar.

| Example | Breakdown | Note |
| --- | --- | --- |
| `10` | Version number with feature 10 only | Missing components equal 0 when queried via the API |
| `10.0.2+13` | Update 2, build 13 | `13` after `+` is the build, **not patch** |
| `17.0.12+7-LTS` | Feature 17, update 12, build 7, optional `LTS` | Optional label supplied by the release/distributor |
| `21-ea+3` | Feature 21, pre-release `ea`, build 3 | `ea` usually indicates early access, not a GA release |

**The `+` sign in a version string is not numeric addition.** It marks the build section under Java's grammar. Do not parse `17.0.12+7` into four numbers by replacing `+` with a dot.

### Meaning of the LTS label

Some distributors print `LTS` or related text in the output. That is **information about the support/distribution line**, and does not by itself prove user support rights, a maintenance contract, or the latest patches.

In practice:
- You need to know the **vendor/distribution**, full version, and build.
- You need to check the **vendor's support policy and security advisories** for the exact installation in use.
- Do not use the presence or absence of an `LTS` label as the sole security check.

### Build numbers are not uniform across distributors

Two runtimes with the same feature/update may still differ by **vendor**, JVM implementation, downstream patches, or build info. Therefore, `java --version` output has no single rigid template.

When logging incidents, save **the complete original output** and the launcher's actual path rather than copying only the feature number.

## 5. How does `java --version` differ from `java -version`?

On modern JDKs, both commands display version info and **exit**:

~~~bash
java --version
java -version
~~~

Important difference under the modern JDK `java` launcher specification:

| Command | Typical output stream | Meaning |
| --- | --- | --- |
| `java --version` | **stdout** | Print product/version info and exit |
| `java -version` | **stderr** | Print product/version info and exit |
| `java --show-version` | **stdout** | Print version then **continue running the program** if a main class/JAR is given |
| `java -showversion` | **stderr** | Print version then **continue running the program** if provided |

The difference between `stdout` and `stderr` matters when redirecting to files, piping, or automating. For terminal commands intended to capture the version, **`java --version` is usually easier to capture from stdout**.

Example on a POSIX shell (Linux/macOS), when no other messages intervene:

~~~bash
java --version > java-version.txt
~~~

This redirects **stdout** to `java-version.txt`. With `java -version`, because the version is normally printed to **stderr**, redirecting only `stdout` like this may leave the version lines out of the file.

If automation needs all output, read both stdout and stderr properly, and do not assume every runtime/vendor prints the exact same set of messages. The launcher may still write warnings or other notices to stderr even when the main version goes to stdout.

### The command does not execute `main`

~~~bash
java --version
~~~

This command **does not compile a `.java` file**, does not execute `main(String[] args)`, does not run unit tests, and does not validate all project dependencies. It is purely a **runtime/launcher identification** check.

If you want to print the version and run a program, use the corresponding show-version option and supply a main class or JAR. Do not confuse `--version` with `--show-version` in scripts.

## 6. `java` is not `javac`: knowing the runtime is not knowing the JDK

The two tools have distinct roles:

- **`java`**: launcher used to run Java applications on a suitable runtime/JVM.
- **`javac`**: compiler translating Java source code into bytecode.

Verify them independently:

~~~bash
java --version
javac --version
~~~

Example on a machine where both share the same feature line:

~~~text
$ java --version
openjdk 17.0.12 ...
...

$ javac --version
javac 17.0.12
~~~

**This is illustrative output only**; `...` denotes system-dependent parts, not a canonical output to copy into tests.

### Why check both?

- An environment may be able to run `java` yet **lack `javac` on PATH**, such as a minimal runtime image.
- `java` and `javac` may come from **two different installation directories** if PATH is configured inconsistently.
- An IDE may use one JDK for the project while the terminal uses another.
- Maven/Gradle may use a **Java toolchain** that differs from the shell's default Java.
- In containers, the build image and runtime image may differ.

Never claim that `java --version` succeeding means **a full development JDK is installed and ready**. To verify the compiler is available, run `javac --version`; if a project must be built, run an actual build task.

### Difference between the JDK running the compiler and the target bytecode version

A newer JDK can compile code targeting an older Java release with `--release` when supported by that JDK:

~~~bash
javac --release 17 Example.java
~~~

This is a **syntax example**, assuming `Example.java` exists. It does not mean `java --version` on the machine changes to 17; `--release 17` instructs the compiler to restrict APIs/language and class-file target to Java 17.

Conversely, `java --version` reports the launcher/runtime **being invoked**, not proof of which `--release` flag built your program.

## 7. `PATH`, `JAVA_HOME`, and why multiple JDKs are easily confused

When you type:

~~~bash
java --version
~~~

The shell uses executable lookup rules, typically relying on **PATH** or an equivalent command-resolution mechanism. The **`JAVA_HOME`** variable may be used by applications or build tools, but it **does not automatically guarantee** that a bare `java` command invokes `JAVA_HOME/bin/java`.

### Linux and macOS

~~~bash
command -v java
command -v javac
printf '%s\n' "$JAVA_HOME"
java --version
javac --version
~~~

These are inspection commands in POSIX shells. `command -v` shows the command found by the shell, which may be a symlink or shim/version manager rather than the final physical path.

To test the Java installation at configured `JAVA_HOME` directly, if that directory is valid:

~~~bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
~~~

If `JAVA_HOME` is unset or points to the wrong directory, those two commands may fail. This is an **inspection step**, not a configuration change.

### Windows PowerShell

~~~powershell
Get-Command java
Get-Command javac
where.exe java
where.exe javac
$env:JAVA_HOME
java --version
javac --version
~~~

In PowerShell, bare **`where`** may be an alias for `Where-Object`; therefore use **`where.exe`** when invoking the Windows executable-locator utility.

If `JAVA_HOME` is configured properly:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version
~~~

The **`&`** character in PowerShell here is the *call operator* to invoke a path that may contain spaces. It does not chain two commands together.

### How to investigate unexpected results

If a project requires Java 17 but the terminal shows Java 21:
1. Check `java --version` and `javac --version`.
2. Inspect the actual selected executable via `command -v java` or `Get-Command java`/`where.exe java`.
3. Inspect `JAVA_HOME` and the `bin` directory of the intended JDK.
4. Check IDE settings, Maven/Gradle toolchains, and the runtime the application actually uses.
5. Change PATH/JAVA_HOME only with a clear operational requirement; a system may intentionally keep multiple JDKs for building and running different projects.

**Remember:** One `java --version` output tells you about **one command in one shell session**, not the machine's entire Java setup.

## 8. Reading the version from inside Java: `Runtime.version()`

For a running application, instead of spawning another `java` process from the shell and parsing vendor-specific output, use:

~~~java
Runtime.Version current = Runtime.version();
System.out.println(current);
System.out.println(current.feature());
~~~

This snippet belongs inside a Java method. `Runtime.version()` provides version information for the runtime **executing the current application itself**.

Specifically, since **Java 10**, `Runtime.Version` has modern accessors:
- `feature()` — feature release;
- `interim()` — interim release;
- `update()` — update release;
- `patch()` — emergency patch release;
- `version()` — list of version components;
- `pre()`, `build()`, `optional()` — supplementary `Optional` info.

Example:

~~~java
Runtime.Version v = Runtime.Version.parse("17.0.12+7-LTS");

System.out.println(v.feature());             // 17
System.out.println(v.interim());             // 0
System.out.println(v.update());              // 12
System.out.println(v.patch());               // 0
System.out.println(v.build().orElse(-1));    // 7
System.out.println(v.optional().orElse("")); // LTS
~~~

This snippet **parses a known sample string**, independent of the reader's JDK. `Runtime.Version.parse(...)` requires a syntactically valid version string; never pass **all three lines of `java --version` output** directly to `parse`.

### Why is `feature()` better than `major()`?

Since Java 10, `Runtime.Version.major()`, `minor()`, and `security()` have been **deprecated** because the old names no longer match JEP 322 version semantics. Modern Java code should use:
- `feature()` instead of `major()`;
- `interim()` instead of `minor()`;
- `update()` instead of `security()`.

This directly aligns with the module's Special Note: **use only practices that remain valid and recommended in modern Java**.

### Checking a minimum version

If an application requires running on **Java 17+**, check the feature number:

~~~java
int requiredFeature = 17;

if (Runtime.version().feature() < requiredFeature) {
    throw new IllegalStateException(
            "This application requires Java " + requiredFeature + " or newer");
}
~~~

This is a **snippet**, not a standalone program.

Note: if bytecode is built with a newer class-file version than the runtime can load, the JVM may throw `UnsupportedClassVersionError` **before the check in `main` runs**. Therefore, an in-Java check **does not replace** choosing the right runtime and compiler target.

For security requirements such as "must have at least update X of line Y," comparing `feature()` alone is insufficient. Define explicit update/vendor policies, required builds, and verify against the corresponding support source.

## 9. Complete Java 17+ program with deterministic stdout

The program below is divided into two parts:
- **Default, no arguments:** parses fixed sample version strings, yielding reproducible stdout.
- **With `--current` argument:** prints metadata of **the actually running** runtime, so that part depends on the host/JDK/vendor.

Create **`JdkVersionReaderDemo.java`**:

~~~java
public class JdkVersionReaderDemo {

    private static void showSamples() {
        Runtime.Version v10 = Runtime.Version.parse("10");
        Runtime.Version v10Update = Runtime.Version.parse("10.0.2+13");
        Runtime.Version v17 = Runtime.Version.parse("17.0.12+7-LTS");
        Runtime.Version v21Early = Runtime.Version.parse("21-ea+3");

        System.out.println("feature(10) = " + v10.feature());
        System.out.println("interim(10) = " + v10.interim());
        System.out.println("update(10) = " + v10.update());
        System.out.println("patch(10) = " + v10.patch());

        System.out.println("components(10.0.2) = "
                + v10Update.version());
        System.out.println("update(10.0.2) = "
                + v10Update.update());
        System.out.println("build(10.0.2+13) = "
                + v10Update.build().orElse(-1));

        System.out.println("feature(17) = " + v17.feature());
        System.out.println("update(17.0.12) = " + v17.update());
        System.out.println("optional(17) = "
                + v17.optional().orElse("-"));
        System.out.println("pre(21-ea) = "
                + v21Early.pre().orElse("-"));

        System.out.println("10 earlier than 17 = "
                + (v10.compareTo(v17) < 0));
        System.out.println("17 meets minimum 17 = "
                + (v17.feature() >= 17));
    }

    private static void showCurrentRuntime() {
        Runtime.Version current = Runtime.version();

        System.out.println("=== Current runtime (environment-dependent) ===");
        System.out.println("runtime version = " + current);
        System.out.println("runtime feature = " + current.feature());
        System.out.println("java.version = "
                + System.getProperty("java.version"));
        System.out.println("java.runtime.version = "
                + System.getProperty("java.runtime.version"));
        System.out.println("java.specification.version = "
                + System.getProperty("java.specification.version"));
        System.out.println("java.vendor = "
                + System.getProperty("java.vendor"));
        System.out.println("java.vm.name = "
                + System.getProperty("java.vm.name"));
        System.out.println("java.home = "
                + System.getProperty("java.home"));
    }

    public static void main(String[] args) {
        showSamples();

        if (args.length > 0 && "--current".equals(args[0])) {
            showCurrentRuntime();
        }
    }
}
~~~

Compile with JDK 17+:

~~~bash
javac --release 17 JdkVersionReaderDemo.java
java JdkVersionReaderDemo
~~~

**Exact output when run with no arguments:**

~~~text
feature(10) = 10
interim(10) = 0
update(10) = 0
patch(10) = 0
components(10.0.2) = [10, 0, 2]
update(10.0.2) = 2
build(10.0.2+13) = 13
feature(17) = 17
update(17.0.12) = 12
optional(17) = LTS
pre(21-ea) = ea
10 earlier than 17 = true
17 meets minimum 17 = true
~~~

To also print live runtime information:

~~~bash
java JdkVersionReaderDemo --current
~~~

With `--current`, the 13 sample lines above still appear, followed by:

~~~text
=== Current runtime (environment-dependent) ===
runtime version = ...
runtime feature = ...
java.version = ...
java.runtime.version = ...
java.specification.version = ...
java.vendor = ...
java.vm.name = ...
java.home = ...
~~~

Here `...` **merely denotes environment-dependent data, not fixed output values**. They will vary across Java releases, vendors, OSes, and installations.

### Why is this example more reliable than parsing three terminal lines with regex?

1. `Runtime.Version.parse` interprets **version structure** through an API contract instead of slicing strings arbitrarily.
2. `feature`, `update`, and `patch` return `int`, enabling numeric comparisons.
3. `pre()`, `build()`, and `optional()` return `Optional`, avoiding the assumption that every version string has those fields.
4. `Runtime.version()` reads the version of **the runtime executing the program itself**, without launching another executable on PATH.
5. `java.vendor`, `java.vm.name`, and `java.home` aid real-world environment diagnostics.
6. Only the `--current` section depends on the environment; output from fixed sample versions does not vary across machines.

**Limitation:** `java.home` is the path of the runtime in use; it does not prove another terminal has an identical PATH, nor is it proof on its own of where a `javac` compiler resides.

## 10. Reading and comparing versions via the API instead of string slicing

### Do not compare lexicographically

~~~java
String left = "9";
String right = "17";

System.out.println(left.compareTo(right) > 0); // true
~~~

In **character-string** comparison, `'9'` sorts after `'1'`, yet **Java feature 9** is clearly lower than **feature 17**.

For syntactically valid versions:

~~~java
Runtime.Version v9 = Runtime.Version.parse("9");
Runtime.Version v17 = Runtime.Version.parse("17");

System.out.println(v9.compareTo(v17) < 0); // true
~~~

Although this lesson focuses on Java 10+, using `"9"` here is simply **a numeric example illustrating string-comparison errors**, not a recommendation to use JDK 9 in modern environments.

### Choosing the right comparison criterion

Two distinct questions exist:

- **"Does the app need at least Java 17?"** You can check `Runtime.version().feature() >= 17`.
- **"Does the app need a specific vendor security update?"** You must evaluate the full version line, update/build/vendor, and system policies; checking feature alone is insufficient.

`Runtime.Version.compareTo` compares version components and related metadata per its contract, yet **it is not a vulnerability scanner or validator for every support policy**.

### `Runtime.Version.parse` does not accept full CLI output

An example first line of launcher output might be:

~~~text
openjdk 17.0.12 2024-07-16
~~~

Do not call:

~~~java
Runtime.Version.parse("openjdk 17.0.12 2024-07-16");
~~~

That **does not match the syntax of a version string**, because it also contains a product label and date. If you must collect versions from an external tool:
- First clarify whether you need **feature**, **full version**, **vendor**, or also build.
- If code is already running in Java, **prefer `Runtime.version()`**.
- If an orchestration system needs to inspect an external Java executable, invoke the exact executable directly and handle output per that tool/distributor's contract; avoid assuming all vendors share a fixed string layout.

## 11. Additional commands for environment diagnostics

| What you need | Command/API | Note |
| --- | --- | --- |
| Runtime version invoked by terminal | `java --version` | Usually stdout; exits after printing |
| Runtime version via legacy launcher flag | `java -version` | Supported; usually stderr |
| Compiler version invoked by terminal | `javac --version` | Does not prove `java` points to the same directory |
| `java` path in POSIX shell | `command -v java` | May point to a shim/symlink |
| `java` path on Windows | `where.exe java` or `Get-Command java` | Depends on PATH/PATHEXT and command resolution |
| Runtime version **inside running process** | `Runtime.version()` | More reliable than external shell for identifying the process |
| Runtime vendor | `System.getProperty("java.vendor")` | May differ from the product name printed in terminal |
| Runtime home | `System.getProperty("java.home")` | Not necessarily equal to terminal `JAVA_HOME` |
| Java specification version | `System.getProperty("java.specification.version")` | Indicates Java spec, not the full build string |
| Detailed JVM settings | `java -XshowSettings:properties -version` | Verbose output; formatting depends on launcher/JDK |

`-XshowSettings:properties` is helpful for inspecting system properties during diagnostics. It **does not replace** `java --version` for the simple question "what is the current Java runtime?"

### Having multiple versions installed is normal

One machine may intentionally use:
- A newer JDK to **compile** with `javac --release 17`.
- A Java 17 runtime to **run** applications in production.
- Another JDK chosen by an IDE or test runner.

Therefore, if tests fail only in the IDE while `java --version` in the terminal looks right, check **the runtime configured for the actual task** rather than reflexively changing PATH.

## 12. Real-world failure scenarios and how to check

### Scenario 1 — Terminal reports `java: command not found`

Possible causes: executable not installed, PATH lacks the `bin` directory, shell has not refreshed its environment, or broken installation. `JAVA_HOME` may be set properly while PATH still does not point to `bin`.

**How to handle:** locate the desired Java path, test the executable using its full path, then fix shell configuration. Never assume Java is uninstalled simply because the bare command is not found.

### Scenario 2 — `java --version` and `javac --version` show different features

For instance, output shows runtime feature 17 and compiler feature 21. The setup may be valid if using compiler 21 to build for target 17 with `--release 17`, or it could indicate a misconfigured PATH.

**How to check:** verify the project's build/runtime targets, inspect each executable's path, and run an actual build instead of guessing.

### Scenario 3 — IDE uses a different JDK than the terminal

This is common in multi-JDK environments. `java --version` checks only the terminal, whereas IDEs have separate project SDKs, run configurations, and build toolchains.

**How to check:** print `Runtime.version()` and `java.home` from **the process launched by the IDE**. Compare against terminal results if needed.

### Scenario 4 — Seeing `LTS` and assuming all patches are present

A support label **is not a security certification**. An LTS line spans many update releases; vendors and support scopes also differ.

**How to handle:** record the **full version**, build, and vendor; check update advisories from the corresponding provider.

### Scenario 5 — Build/run reports `UnsupportedClassVersionError`

This usually indicates the runtime is attempting to load a class-file version it does not support. Either the compiler or dependencies were built targeting a higher release than the current runtime.

**How to check:** cross-check `java --version` of **the actual executing runtime**, `javac --version`, `--release`/toolchain settings, and artifact class-file targets. Changing an environment variable printed in the terminal may not fix the running task.

### Scenario 6 — `java -version > file.txt` creates an empty file

Because `-version` can write version info to **stderr** under the modern JDK spec, whereas `>` redirects only stdout in typical shells.

**How to handle:** use `java --version > file.txt` when capturing version stdout, or redirect stderr as needed; preserve error info and exit codes in scripts.

### Scenario 7 — Script checks feature 17 and misses a wrong build

Checking `feature() >= 17` confirms only the minimum feature requirement. It does not confirm that a specific update/build contains a required patch.

**How to handle:** separate **feature compatibility policy** from **security/vendor patch-level policy**. The latter may require data outside `Runtime.Version`.

### Scenario 8 — Parsing the first output line with a rigid regex

Distributions may add or omit `java`/`openjdk` prefixes, `LTS` labels, dates, or metadata. A regex tailored to one example can break on another vendor.

**How to handle:** use standard Java APIs when inspecting the current process; in external JDK management scripts, pin executables/toolchains or use version detection managed by the build system.

## 13. Checklist for checking JDK versions in a project

Before concluding "the machine has the right Java," answer in order:

1. **In which environment is the command running?** Host terminal, container, CI, VM, IDE, or application runtime?
2. **Which feature is `java --version` reporting?** Read the first number of the version number accurately.
3. **Have build and vendor been recorded?** Needed if bugs vary by release.
4. **Has `javac --version` been checked when compiling is needed?** Runtime presence does not prove compiler presence.
5. **Has the real executable on PATH been located?** Avoid picking up a launcher from another JDK.
6. **Do `JAVA_HOME` and the running Java path share the same installation?** Never assume they match.
7. **Does the build tool have its own toolchain?** If so, verify the exact JDK selected by the toolchain.
8. **Which target was the artifact built for?** `--release`/class-file version cannot be inferred from the runtime.
9. **Which runtime is the application actually running on?** Print `Runtime.version()` and `java.home` from the process.
10. **Does the version output show pre-release `ea` or a special build?** Do not use unstable builds where GA is required unless permitted.
11. **Is a specific security update required?** Check vendor/support/patch policies, not only `FEATURE`.
12. **Does any script assume stdout vs. stderr?** `java --version` and `java -version` differ under the modern launcher contract.

## 14. Self-check questions

**Q1.** Which command quickly displays the version of the Java launcher/runtime found by the current shell?

**Answer:** `java --version`.

**Q2.** Does `java --version` prove that `javac` exists and has the same version?

**Answer:** No. You must check independently with `javac --version` and the path of each executable.

**Q3.** How is the string `17.0.12` interpreted?

**Answer:** `FEATURE=17`, `INTERIM=0`, `UPDATE=12`, `PATCH=0` (omitted because its trailing value is 0).

**Q4.** In `10.0.2+13`, is `13` the patch number?

**Answer:** No. It is the **build number**. Update is `2`; patch is omitted, meaning 0.

**Q5.** What does `21-ea+3` indicate?

**Answer:** Feature 21; pre-release identifier `ea` (typically early access); build 3. This is a version-string example and does not confirm it is installed on the machine.

**Q6.** Why is `java --version` insufficient to confirm an app launched from an IDE uses the right JDK?

**Answer:** The IDE or build tool may configure a launcher/toolchain different from the terminal's PATH. You must inspect from inside the IDE-launched process.

**Q7.** Which command prints version info and **exits** via stdout on the modern JDK launcher?

**Answer:** `java --version`. `java -version` also exits, but prints version info to stderr under the modern specification.

**Q8.** Which API retrieves the feature number of **the runtime executing inside an application**?

**Answer:** `Runtime.version().feature()`.

**Q9.** Why shouldn't you use `String.compareTo` to order `"9"` and `"17"`?

**Answer:** String comparison uses lexicographical order, not numeric order. Use `Runtime.Version` to compare syntactically valid versions.

**Q10.** Does `java --version` verify that the machine has the latest security patches?

**Answer:** No. The command only reports the invoked version; evaluating patches requires checking vendor, build, and active support/security advisories.

**Q11.** Does `javac --release 17` make `java --version` on the machine become 17?

**Answer:** No. The compiler flag controls the compilation target; it does not change the Java launcher found by the terminal.

**Q12.** Why might code containing `Runtime.version().feature() < 17` fail to run on a much older Java?

**Answer:** If the application's class-file version exceeds what the runtime supports, the JVM may fail to load the class and throw `UnsupportedClassVersionError` before the check in `main` executes.

## 15. End-of-lesson takeaways

1. **`java --version`** is the standard, current command to read info about **the Java launcher/runtime invoked by the terminal**, then exit.
2. Output can include **version, distributor, date, runtime/JVM, and build**; do not assume all vendors share a fixed three-line layout.
3. Since **Java 10, JEP 322** defines `FEATURE.INTERIM.UPDATE.PATCH`; trailing `0`s are omitted, while `+BUILD` and `-PRE` play distinct roles.
4. **`java --version` normally uses stdout**, while `java -version` uses stderr on modern launchers; this matters when redirecting or logging.
5. **`java` is the launcher; `javac` is the compiler**. To verify a development JDK is available, also check `javac --version`.
6. Results depend on **PATH/command resolution**; `JAVA_HOME`, IDEs, Maven/Gradle, and applications may use different JDKs.
7. For Java code checking **the current process's** version, prefer **`Runtime.version()`**, `feature()`, `update()`, `patch()`, and appropriate system properties instead of parsing full terminal output with rigid regexes.
8. **Reading a version number does not prove compatibility, LTS support, or security patch status.** Those requirements must be verified via build/runtime configuration and vendor policies.

**Official, still-applicable references:**
- [Oracle Java SE 17 — `java` launcher, `--version`, `-version`, `--show-version`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html).
- [Oracle Java SE 17 — `javac` command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html).
- [Oracle Java SE 17 — `Runtime.Version`, `feature()`, `update()`, `patch()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html).
- [Oracle Java SE 17 — `Runtime.version()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html).
- [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322).
- [Oracle JDK Installation Guide — Version-String Format](https://docs.oracle.com/en/java/javase/17/install/version-string-format.html).
