# Choosing a Supported JDK to Learn Finalized Java 16 Features

> **Chapter:** Java 16 Overview  
> **Scope:** Choose a JDK and distribution that still receive security updates, then use a modern environment to learn and practice features finalized in Java 16. Support milestones in this lesson were verified as of **November 27, 2026**; support schedules may change by vendor.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why Java 16 is no longer a suitable choice for regular development or deployment environments.
2. Choose a currently supported LTS JDK and distinguish support policies across vendors.
3. Install, verify, and configure a JDK so that IDEs and build tools use the intended version.
4. Compile Java 16 examples using a newer JDK with `--release 16` without installing JDK 16.
5. Distinguish API compatibility checking from real runtime verification.

## 1. You Do Not Need JDK 16 to Learn Finalized Java 16 Features

Java 16 was released in March 2021 and is a **non-LTS feature release**. Updates for the Java 16 line ended in 2021 under OpenJDK's release schedule and the support schedules referenced below. JDK 16 is therefore no longer appropriate as the default JDK for learning machines, CI, or new systems that require security patches.

What you should learn are the **features that stabilized in Java 16**, rather than keeping JDK 16 itself:

- `record` (JEP 395) became a finalized language feature in Java 16.
- Pattern matching for `instanceof` (JEP 394) became finalized in Java 16.
- `Stream.toList()` and `Stream.mapMulti()` have been available since Java 16.
- `jpackage` became an official packaging tool in Java 16.
- Several JVM and platform changes from Java 16 remain useful background for history, compatibility, and operations.

These finalized features continue to exist in newer JDKs. You can use a currently supported LTS JDK to compile examples at the Java 16 level using `javac --release 16`. This lets you practice Java 16 syntax and APIs without installing an end-of-life runtime.

## 2. Which JDK Version Should You Choose Today?

**Learning recommendation:** Use **JDK 25 LTS as your primary JDK** for learning and new development, then pass `--release 16` when you want to verify Java 16 source code and APIs. Java 25 is the latest LTS release as of November 27, 2026. JDK 27 is the latest feature release, but it is non-LTS and has a shorter support window.

| Version | Status as of 2026-11-27 | When to Choose It |
| --- | --- | --- |
| **JDK 25** | **Latest LTS** | Default choice for learning, development, and new projects needing a long support cycle |
| JDK 21 | Previous LTS | Choose when frameworks, deployment platforms, or your organization have not moved to 25 |
| JDK 17 | Earlier LTS | Use only when a project or vendor still requires a Java 17 platform baseline |
| JDK 27 | Latest feature release, non-LTS | Use for trying new platform features or tracking feature releases if you plan regular upgrades |
| JDK 16 | Older feature release, end of updates | Do not choose as a default JDK or for new production runtimes |

**LTS is not a different Java language.** It is how vendors designate releases maintained for a longer period. Support end dates, patches, commercial terms, and guarantees vary across Oracle JDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, Microsoft Build of OpenJDK, Red Hat build of OpenJDK, and others.

### Reference Vendor Support Milestones

| JDK Line | Published Support Schedule | What It Means When Choosing |
| --- | --- | --- |
| Oracle JDK 25 LTS | Premier Support through 09/2030; Extended Support through 09/2033 on current roadmap | Long support horizon for customers covered by Oracle support |
| Oracle JDK 27 | Non-LTS; current Premier support date through 03/2027 | Do not choose as a long-term baseline unless you plan frequent version upgrades |
| Eclipse Temurin 25 LTS | Adoptium plans maintenance at least through 09/2031 | Popular OpenJDK distribution for learning and development |
| Eclipse Temurin 21 LTS | Adoptium plans maintenance at least through 12/2029 | Alternative when a project needs a Java 21 baseline |
| Eclipse Temurin 16 | EOSL since 09/2021 | No longer receives Temurin updates |

These are schedules for **specific programs**, not blanket promises across every JDK distribution. Oracle Premier/Extended Support reflects Oracle service terms; Adoptium dates reflect Temurin's maintenance schedule. If your organization has a support contract with another vendor, follow that vendor's policy and SLA.

**Practical rule:** choose an LTS JDK still receiving updates from a vendor your team can download, patch, and get support from; always run the latest security patch within your chosen JDK line. Do not hardcode an outdated patch number in setup guides.

## 3. Choosing a Suitable JDK Distribution

A JDK is the development kit; **OpenJDK** is the open-source project underlying many distributions. Different distributions may share OpenJDK source code while differing in build pipelines, testing, update cadence, support, certifications, installers, and licensing terms.

| Distribution | When to Consider It | What to Check |
| --- | --- | --- |
| **Eclipse Temurin (Adoptium)** | Learning, development, and teams wanting a widely used OpenJDK build | Adoptium OS/architecture matrix and LTS maintenance schedule |
| **Oracle JDK** | Organizations using Oracle services, support, or governance | Licensing terms, update access, and applicable support milestones |
| **Amazon Corretto** | Workloads on AWS or teams wanting an Amazon-maintained distribution | Corretto support policy, platforms, and update cadence |
| **Azul Zulu** | Teams needing specific platform builds, commercial support, or certification | Package versions, certifications, SLA, and terms |
| **Microsoft Build of OpenJDK** | Teams on Microsoft platforms or wanting Microsoft-maintained builds | Offered LTS versions and support scope |
| **Red Hat build of OpenJDK** | Enterprise systems running on Red Hat platforms | Product lifecycle, OS support, and update policy |

For independent learners, **Eclipse Temurin 25 LTS** is an easy starting point. If your company has standardized on a specific JDK vendor, use that vendor's distribution to avoid discrepancies across laptops, CI, and production.

### Pre-Download Checklist

1. **Version:** prefer JDK 25 LTS; pick JDK 21 only if there is a specific compatibility requirement.
2. **OS and architecture:** Windows/macOS/Linux; x64 or ARM64 matching your machine and deployment target.
3. **Security updates:** know where patches are announced and how to apply updates periodically.
4. **Support:** distinguish community support from commercial SLAs, response times, and covered platforms.
5. **Terms:** verify usage, redistribution, and deployment terms with the vendor.
6. **Integrity:** download from official sites; verify checksums or signatures if published.

You do not need multiple distributions of the same version just to learn `record` or the Stream API. One LTS JDK suited to your OS is enough.

## 4. Installing and Verifying JDK 25

The examples below use Eclipse Temurin 25. If you choose a different vendor, adjust the installation path accordingly and follow that vendor's instructions.

### Step 1 — Download the JDK

Open [Eclipse Temurin Releases](https://adoptium.net/temurin/releases/) or your vendor's official download page. Select:

- Version: **25 - LTS**.
- Package: **JDK**, not JRE/runtime only.
- Operating System: your OS.
- Architecture: x64 or aarch64/ARM64 as appropriate.
- Installer/package: the appropriate format for your OS.

After installing, note the JDK directory. On Windows, the path may look like `C:\Program Files\Eclipse Adoptium\jdk-25...`; the exact folder name depends on the update version. On Linux/macOS, the path depends on your package manager or install location.

### Step 2 — Set `JAVA_HOME` and `PATH`

```powershell
# Replace the path with the actual JDK 25 directory on your machine.
$env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-25"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java --version
javac --version
where.exe java
where.exe javac
```

In PowerShell, these commands update only the current terminal window. For persistent configuration, use Windows Environment Variables or your vendor's installer instructions, then open a new terminal to verify.

On Linux/macOS, once you know the exact installation directory:

```bash
export JAVA_HOME="/path/to/jdk-25"
export PATH="$JAVA_HOME/bin:$PATH"

java --version
javac --version
which -a java javac
```

`JAVA_HOME` should point to the **JDK root directory**, while `PATH` includes the `bin` subdirectory. Do not point `JAVA_HOME` directly at `bin`.

### Step 3 — Verify Both Compiler and Runtime Point to the Intended JDK

Run:

```bash
java --version
javac --version
jpackage --version
```

If using Maven or Gradle, also check which JDK the build tool uses:

```bash
mvn -version
gradle --version
```

These commands may reveal a different JDK from your terminal or IDE if `JAVA_HOME`, `PATH`, Gradle daemon, Maven toolchain, or Project SDK are out of sync. Fix the configuration so the intended compiler and runtime are invoked; do not rely solely on the version number shown in your IDE.

## 5. Compiling Java 16 Code on JDK 25 with `--release 16`

This is the key step for practicing Java 16 features on a still-supported JDK.

`--release 16` instructs `javac` to validate code against:

- Java 16 language rules.
- The Java SE APIs provided in Java 16.
- The class file format corresponding to Java 16.

Thus, code using `record`, pattern matching for `instanceof`, `Stream.toList()`, and `Stream.mapMulti()` can be checked on JDK 25 with this option. Because those features were finalized in Java 16, **you do not need `--enable-preview`**.

### Hands-On Example

Create `Java16FeaturesDemo.java`:

```java
import java.util.List;
import java.util.stream.Stream;

public class Java16FeaturesDemo {
    record OrderLine(String sku, int quantity) {}

    static List<Integer> positiveQuantities(List<OrderLine> lines) {
        return lines.stream()
                .<Integer>mapMulti((line, downstream) -> {
                    if (line.quantity() > 0) {
                        downstream.accept(line.quantity());
                    }
                })
                .toList();
    }

    static String describe(Object value) {
        if (value instanceof OrderLine line) {
            return line.sku() + " x " + line.quantity();
        }
        return "Unknown value";
    }

    public static void main(String[] args) {
        var lines = List.of(
                new OrderLine("BOOK", 2),
                new OrderLine("PEN", 0),
                new OrderLine("BAG", 3)
        );

        System.out.println(positiveQuantities(lines)); // [2, 3]
        System.out.println(describe(lines.get(0)));    // BOOK x 2
    }
}
```

Compile with the JDK 25 compiler:

```bash
javac --release 16 -d out Java16FeaturesDemo.java
```

Run on the JDK 25 runtime:

```bash
java -cp out Java16FeaturesDemo
```

Expected output:

```text
[2, 3]
BOOK x 2
```

Inspect the bytecode:

```bash
javap -verbose -classpath out Java16FeaturesDemo
```

Look for `major version: 60`, which is the class file version for Java 16. The JDK 25 runtime can execute older class files as long as the required APIs and dependencies exist and the application does not depend on implementation-specific behavior of an older runtime.

### Proving Newer APIs Do Not Leak into an Older Baseline

Try compiling again:

```bash
javac --release 11 -d out11 Java16FeaturesDemo.java
```

This compilation must fail because the example uses record/pattern-matching syntax and Stream APIs added after Java 11. This demonstrates that `--release` locks both the language and the platform APIs. When diagnosing a specific cause, read the first compiler error and check the corresponding syntax or API.

**Limitation:** `--release 16` verifies compiler-level compatibility with Java SE 16; it does not emulate the entire Java 16 JVM, GC, OS, native libraries, reflection behavior, or vendor-specific quirks. Do not use it to claim an application has been tested on a Java 16 runtime.

## 6. Configuring IDEs and Build Systems Properly

A machine can use JDK 25 as the compiler while keeping a Java 16 baseline for exercises or compatibility-constrained projects. Configuration must agree across IDEs, Maven/Gradle, CI, and the terminal.

### Maven

With a `maven-compiler-plugin` version that supports the `maven.compiler.release` property, configure:

```xml
<properties>
    <maven.compiler.release>16</maven.compiler.release>
</properties>
```

Use JDK 25 for the Maven toolchain or the environment running Maven. The `release` property controls the target Java level; the toolchain controls which JDK compiler actually runs. Check your plugin version and current build docs if the project defines custom compiler configuration.

### Gradle (Kotlin DSL)

You can select JDK 25 as the toolchain and Java 16 as the release target:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 16
}
```

The toolchain selects the JDK used to compile; `options.release` sets the target language, APIs, and bytecode. Use a Gradle version that supports JDK 25 and check the DSL syntax against your project's Gradle plugin version.

### IDE

In IntelliJ IDEA, Eclipse, or VS Code with Java extensions:

1. Select **Project SDK / JDK 25**.
2. Set the language level or compiler release to match the project target (e.g., Java 16 for this exercise).
3. Check Maven/Gradle import and toolchain settings so the IDE does not silently pick another JDK.
4. Sync the project and run examples using the chosen runtime.

If the IDE flags syntax as invalid while the terminal compiles cleanly, inspect the Project SDK and language level. If the IDE succeeds while CI fails, inspect the JDK and `--release` flags in the pipeline.

## 7. When Should You Use JDK 25, JDK 21, or JDK 27?

| Scenario | Reasonable Choice | How to Configure |
| --- | --- | --- |
| Learning finalized Java 16 features on a modern machine | JDK 25 LTS | `javac --release 16` |
| Enterprise project standardized on Java 21 | JDK 21 LTS | `--release 21` for new apps; `--release 16` if checking an older baseline |
| Trying the newest platform features | JDK 27 feature release | Use a separate branch/lab; track updates and preview status |
| Production app needing a long support lifecycle | Vendor-supported LTS JDK | Follow vendor policy, apply patches, and test regularly |
| Legacy project forced to run on a Java 16 runtime | Plan a runtime upgrade | Do not treat `--release 16` as a substitute for upgrading an unsupported runtime |

JDK 27 is useful if you need to test the very latest Java improvements, though it offers no special advantage for Java 16 lessons. A feature release is superseded quickly; if you do not plan to upgrade every release cycle, choose an LTS.

If a framework or application server does not yet support JDK 25, use JDK 21 LTS according to the framework's official compatibility matrix. Do not force a version bump just to follow an example; plan the JDK upgrade once the dependency ecosystem is ready.

## 8. Organizing Multiple JDKs Without Confusing Versions

You can install multiple LTS JDKs side by side to work across different projects. Each project should declare its own JDK toolchain and `--release` level; avoid constantly changing the global `JAVA_HOME` without recording project configuration.

A manageable convention:

| Component | Suggested Setup |
| --- | --- |
| Default JDK for learning / new projects | JDK 25 LTS |
| JDK for older project compatibility | JDK 21 LTS when needed |
| Baseline for Java 16 exercises | `--release 16` |
| Runtime for executing examples | JDK 25 |
| CI | Provision JDK via toolchain; print `java --version` and `javac --version` before building |

Do not download archived old JDK builds for everyday use. If you ever need to reproduce a historical bug on a Java 16 runtime, isolate it to a controlled test environment—never put an unsupported runtime in production or set it as your machine's default JDK.

## 9. Choices to Avoid When Learning and Deploying

- **Do not use JDK 16 as your default environment:** that line is past its update lifecycle. Choose a currently supported LTS JDK.
- **Do not pass `--enable-preview` for features finalized in Java 16:** records and pattern matching for `instanceof` do not need this flag.
- **Do not learn Java 16 Sealed Classes as a finalized feature:** in Java 16 it was still preview; it was finalized in Java 17 (JEP 409).
- **Do not treat Java 16's incubator Vector API or Foreign-Memory Access API as stable:** if you need them today, check their status in your target JDK; the Foreign Function & Memory API was finalized in Java 22 (JEP 454).
- **Do not confuse `jlink` as a new Java 16 feature:** `jlink` has existed since Java 9; `jpackage` is the tool finalized in Java 16.
- **Do not rely solely on `--source` and `--target` to lock APIs:** use `--release` to prevent calling APIs newer than your baseline.
- **Do not assume a successful build equals runtime verification:** still verify integration tests, third-party libraries, modules, reflection, native libraries, and packaging on the deployment environment.

## 10. Checklist for Choosing a Project JDK

Before starting or upgrading a project, verify:

1. Does the chosen JDK still receive security updates from its vendor?
2. Is it an LTS release under the vendor's policy, and when does support end?
3. Is the JDK version supported by your framework, build tools, IDE, and production environment?
4. Is the actual compiler the chosen JDK (`javac --version`)?
5. Is the Java/API baseline locked with `--release`?
6. Do the CI and production runtimes satisfy the baseline and all dependencies?
7. Are patch update and security testing processes defined?

## Official Documentation

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — Oracle JDK support schedule, LTS/non-LTS status, and support dates by line.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/) — confirm the newest JDK and newest LTS release.
- [OpenJDK JDK Releases](https://ops.java/releases/?lang=en) — release schedules and lifecycles for JDK lines.
- [Eclipse Temurin Support](https://adoptium.net/support) — maintenance dates and EOSL for Temurin builds.
- [Eclipse Temurin Downloads](https://adoptium.net/temurin/releases/) — pick a JDK by version, OS, and architecture.
- [JEP 395 — Records](https://openjdk.org/jeps/395) and [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394) — finalized Java 16 language features.
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392) — `jpackage` becomes an official tool.
- [Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/index.html) — inspect APIs on a modern LTS JDK.
- [The javac Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — syntax and behavior of `--release`.
- [JEP 397 — Sealed Classes (Second Preview)](https://openjdk.org/jeps/397) and [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409) — distinguish Java 16 preview from Java 17 finalization.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — finalization milestone for the modern native access API.

**Rule of thumb:** Pick a vendor-supported LTS JDK as your learning and development environment. As of November 27, 2026, JDK 25 LTS is a sound default; use `--release 16` to practice finalized Java 16 features. Check support timelines, patch cadence, and framework requirements before adopting a JDK in production projects.
